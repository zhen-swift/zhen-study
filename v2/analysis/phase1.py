#!/usr/bin/env python3
"""Phase 1's analysis: recall and time against the wait, per dispersion, empty against primed history.

    .venv/bin/python v2/analysis/phase1.py            # writes v2/phase1/ and v2/figures/phase1/
    .venv/bin/python v2/analysis/phase1.py --check    # regenerates into a temp dir, compares bytes (S4's gate)

Environment: `v2/analysis/requirements.txt` (exact pins; numpy and matplotlib only), Python 3.12. The figures are
byte-identical only under those pins.

Phase 1 is exploratory (PLAN.md): it answers three questions and never enters a hypothesis test.
  1. the recall-against-wait curve per dispersion;
  2. whether P97 is the right percentile;
  3. whether the 1.5 s first-scan wait should move.
The proposal at the end of the report is computed by the rules stated here, so that it is the data's and not an
author's reading of it. Stated honestly: they were written (2026-11-21) after a first look at the mean hosts found
and median time per cell, and before any interval, P(all) or per-responder figure was computed:
  - "reachable": the responders found at least once in phase 1. The others are reported, not averaged in.
  - A wait is *sufficient* at a dispersion when, with an empty history (a first scan), every reachable responder
    was found in at least 95% of its runs (P(all reachable found) >= 0.95).
  - First-scan wait: the smallest fixed wait sufficient at every dispersion. If that is 1.5 s, keep it.
  - Percentile: the percentiles are *indistinguishable* when, at every dispersion and history state, the paired
    (per-block) difference in hosts found between every two of them has a 95% interval containing 0, and their
    median times are within 50 ms. Then keep P97, the shipped default; otherwise name the one with the highest
    P(all reachable found), ties to the faster.
    Corrected 2026-11-21, before anything was committed: the first version compared the spread of the means with
    the smallest per-cell interval half-width, which is 0 whenever one percentile found every reachable host in
    every run. It called a difference of one host in twenty runs distinct and picked P90 on noise. The paired
    interval is what "differ by less than the interval" means (LEDGER, S4).
  - The first-scan proposal is evidence from *fixed* waits. `--first-scan-wait` under the history policy was not
    a phase 1 condition, so a moved value is checked in the pilot (S6) before phase 2 relies on it.
Recall is computed here, never in the harness: hosts found = the run's addresses inside the block manifest's ten.
Intervals: bootstrap over blocks (each block runs every condition once), 2,000 resamples, fixed seed.
"""

from __future__ import annotations

import argparse
import csv
import filecmp
import hashlib
import io
import json
import platform
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
sys.path.insert(0, str(V2 / "harness"))
import record as R  # noqa: E402

DATA = V2 / "data" / "phase1" / "runs.ndjson"
SEED = 20261121
RESAMPLES = 2000
DISPERSIONS = (1, 5, 50, 500)
REACH = ("learned", "fixed0.5s", "fixed1s", "fixed1.5s", "fixed2s", "fixed3s",
         "history0.90", "history0.97", "history0.99")
FIXED = {"fixed0.5s": 0.5, "fixed1s": 1.0, "fixed1.5s": 1.5, "fixed2s": 2.0, "fixed3s": 3.0}
PERCENTILES = ("history0.90", "history0.97", "history0.99")
HISTORY = ("empty", "primed")
SUFFICIENT = 0.95
SAME_TIME_S = 0.050

# ── Presentation: study 1's (analysis/figures.py), restated so this file stands alone ───────────────────────

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans"], "font.size": 8,
    "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "legend.frameon": False, "axes.linewidth": 0.6, "grid.linewidth": 0.4,
    "lines.linewidth": 1.1, "lines.markersize": 3.6, "xtick.direction": "out", "ytick.direction": "out",
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "figure.dpi": 110, "savefig.dpi": 400,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42, "ps.fonttype": 42,
})
WIDE = (7.0, 2.6)
# Distinct in greyscale by marker, dash and fill at once.
SERIES = [
    {"color": "0.00", "marker": "o", "linestyle": "-", "markerfacecolor": "0.00"},
    {"color": "0.42", "marker": "s", "linestyle": "--", "markerfacecolor": "white"},
    {"color": "0.62", "marker": "^", "linestyle": "-.", "markerfacecolor": "0.62"},
    {"color": "0.30", "marker": "D", "linestyle": ":", "markerfacecolor": "white"},
]


def style(i, **over):
    s = dict(SERIES[i % len(SERIES)])
    s.update(markeredgecolor=s["color"], markeredgewidth=0.8)
    s.update(over)
    return s


def tidy(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="0.88", linewidth=0.4)
    ax.set_axisbelow(True)


def save(fig, out, name):
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None, "Producer": None,
                                                "Creator": None})
    fig.savefig(out / f"{name}.png", metadata={"Software": None})
    plt.close(fig)
    return [f"{name}.pdf", f"{name}.png"]


# ── Loading ───────────────────────────────────────────────────────────────────────────────────────────────

def load(path=DATA):
    blocks, runs, problems = {}, [], []
    for n, r, probs in R.read(path):
        problems += [f"{path}:{n}: {p}" for p in probs]
        if r and r["kind"] == "block":
            blocks[r["block_id"]] = r
    if problems:
        raise SystemExit("\n".join(problems))
    for n, r, _ in R.read(path):
        if not r or r["kind"] != "run" or r.get("exclusion") or r.get("dry_run") or r.get("stubbed"):
            continue
        b = blocks[r["block_id"]]
        names = {x["address"]: x["name"] for x in b["manifest"]["responders"]}
        found = set(r["parsed"]["addresses"]) & set(r["manifest_addresses"])
        wire = (r.get("capture") or {}).get("wire") or {}
        cid = r["condition"]["id"]
        reach, history = cid[len("p1."):].rsplit(".", 1)
        rc, disc = r["parsed"]["reach"], r["parsed"]["discovery"]
        runs.append({
            "block": r["block_id"], "d": r["dispersion"], "reach": reach, "history": history,
            "found": {names[a] for a in found}, "n": len(found),
            "arp_on_wire": {names[a] for a in (wire.get("arp_replies_by_sender") or {}) if a in names},
            "wall": r["wall_clock_seconds"], "self": r["parsed"]["tool_self_reported_millis"] / 1000,
            "expected_wait": (rc.get("expected_wait_millis") or 0) / 1000 or None,
            "tail": (disc.get("tail_budget_millis") or 0) / 1000 or None,
        })
    responders = {x["name"]: x for x in next(iter(blocks.values()))["manifest"]["responders"]}
    return blocks, runs, responders


# ── Statistics ────────────────────────────────────────────────────────────────────────────────────────────

def boot(values, rng):
    v = np.asarray(values, dtype=float)
    idx = rng.integers(0, len(v), size=(RESAMPLES, len(v)))
    means = v[idx].mean(axis=1)
    return float(v.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def cells(runs, reachable):
    rng = np.random.default_rng(SEED)
    by = defaultdict(list)
    for r in runs:
        by[(r["d"], r["reach"], r["history"])].append(r)
    out = {}
    for d in DISPERSIONS:
        for reach in REACH:
            for h in HISTORY:
                rs = sorted(by[(d, reach, h)], key=lambda r: r["block"])
                mean, lo, hi = boot([r["n"] for r in rs], rng)
                walls = np.array([r["wall"] for r in rs])
                out[(d, reach, h)] = {
                    "runs": len(rs), "mean_found": mean, "ci_lo": lo, "ci_hi": hi,
                    "all_reachable": float(np.mean([reachable <= r["found"] for r in rs])),
                    "median_wall": float(np.median(walls)), "p90_wall": float(np.percentile(walls, 90)),
                    "median_self": float(np.median([r["self"] for r in rs])),
                    "median_overhead": float(np.median([r["wall"] - r["self"] for r in rs])),
                    "median_expected_wait": median_or_none([r["expected_wait"] for r in rs]),
                    "median_tail": median_or_none([r["tail"] for r in rs]),
                    "by_responder": {n: float(np.mean([n in r["found"] for r in rs])) for n in sorted(RESP)},
                    "_rs": rs,
                }
    return out


def median_or_none(xs):
    xs = [x for x in xs if x is not None]
    return float(np.median(xs)) if xs else None


def paired(cell_e, cell_p, key, rng):
    e = {r["block"]: r[key] for r in cell_e["_rs"]}
    p = {r["block"]: r[key] for r in cell_p["_rs"]}
    common = sorted(set(e) & set(p))
    return boot([p[b] - e[b] for b in common], rng)


# ── The three questions, by the docstring's rules ─────────────────────────────────────────────────────────

def first_scan_wait(C):
    ok = {w: all(C[(d, w, "empty")]["all_reachable"] >= SUFFICIENT for d in DISPERSIONS) for w in FIXED}
    smallest = min((FIXED[w] for w in FIXED if ok[w]), default=None)
    return ok, smallest


def percentile_verdict(C, rng):
    pairs = [(a, b) for i, a in enumerate(PERCENTILES) for b in PERCENTILES[i + 1:]]
    rows, indistinct = [], True
    for d in DISPERSIONS:
        for h in HISTORY:
            diffs = {(a, b): paired(C[(d, a, h)], C[(d, b, h)], "n", rng) for a, b in pairs}
            worst = max(diffs, key=lambda k: abs(diffs[k][0]))
            cs = [C[(d, p, h)] for p in PERCENTILES]
            tspread = max(c["median_wall"] for c in cs) - min(c["median_wall"] for c in cs)
            same = all(lo <= 0 <= hi for _, lo, hi in diffs.values()) and tspread < SAME_TIME_S
            indistinct &= same
            rows.append((d, h, worst, diffs[worst], tspread, same))
    if indistinct:
        return rows, "history0.97", True
    score = {p: (sum(C[(d, p, h)]["all_reachable"] for d in DISPERSIONS for h in HISTORY),
                 -sum(C[(d, p, h)]["median_wall"] for d in DISPERSIONS for h in HISTORY)) for p in PERCENTILES}
    return rows, max(PERCENTILES, key=lambda p: score[p]), False


# ── Figures ───────────────────────────────────────────────────────────────────────────────────────────────

def fig_recall(C, out, n_reach):
    fig, axes = plt.subplots(1, 4, figsize=WIDE, sharey=True)
    for ax, d in zip(axes, DISPERSIONS):
        for i, h in enumerate(HISTORY):
            xs = [C[(d, w, h)]["median_wall"] for w in FIXED]
            ys = [C[(d, w, h)]["mean_found"] for w in FIXED]
            ax.plot(xs, ys, label=f"fixed wait, {h}", **style(i))
        for j, (reach, mk) in enumerate((("learned", "x"), ("history0.97", "*"))):
            for i, h in enumerate(HISTORY):
                c = C[(d, reach, h)]
                ax.plot([c["median_wall"]], [c["mean_found"]],
                        label=f"{reach.replace('0.97', ' P97')}, {h}",
                        **style(i, linestyle="none", marker=mk, markersize=6 if mk == "*" else 4.5,
                                markerfacecolor=SERIES[i]["color"] if h == "empty" else "white"))
        ax.axhline(n_reach, color="0.35", linestyle=":", linewidth=0.8, zorder=1)
        ax.set_title(f"{d}× dispersion")
        ax.set_xlim(0, 3.3)
        ax.set_ylim(-0.3, 10.3)
        tidy(ax)
    axes[0].set_ylabel("hosts found (of 10), mean")
    fig.supxlabel("time per scan, median (s)", fontsize=8, y=-0.04)
    axes[0].annotate(f"reachable ({n_reach})", (3.25, n_reach), xytext=(0, 3), textcoords="offset points",
                     ha="right", va="bottom", fontsize=6.5, color="0.15")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=6, bbox_to_anchor=(0.5, -0.2))
    return save(fig, out, "fig1_recall_vs_wait")


def fig_time(C, out):
    fig, axes = plt.subplots(1, 2, figsize=WIDE, sharey=True)
    x = np.arange(len(REACH))
    for ax, h in zip(axes, HISTORY):
        for i, d in enumerate(DISPERSIONS):
            off = (i - 1.5) * 0.12
            med = [C[(d, w, h)]["median_wall"] for w in REACH]
            p90 = [C[(d, w, h)]["p90_wall"] for w in REACH]
            ax.errorbar(x + off, med, yerr=[np.zeros(len(REACH)), np.subtract(p90, med)],
                        capsize=0, elinewidth=0.6, label=f"{d}×", **style(i, linestyle="none"))
        ax.set_xticks(x, [w.replace("history", "hist ") for w in REACH], rotation=40, ha="right")
        ax.set_title(f"{h} history")
        tidy(ax)
    axes[0].set_ylabel("time per scan (s): median, bar to P90")
    axes[1].legend(title="dispersion", loc="upper left")
    return save(fig, out, "fig2_time_by_reach")


def fig_primed(D, out):
    fig, axes = plt.subplots(1, 2, figsize=WIDE)
    x = np.arange(len(REACH))
    for ax, key, label in ((axes[0], "n", "hosts found, primed − empty"),
                           (axes[1], "wall", "time per scan (s), primed − empty")):
        for i, d in enumerate(DISPERSIONS):
            m = [D[(d, w, key)] for w in REACH]
            ax.errorbar(x + (i - 1.5) * 0.12, [v[0] for v in m],
                        yerr=[[v[0] - v[1] for v in m], [v[2] - v[0] for v in m]],
                        capsize=0, elinewidth=0.6, label=f"{d}×", **style(i, linestyle="none"))
        ax.axhline(0, color="0.35", linewidth=0.7, zorder=1)
        ax.set_xticks(x, [w.replace("history", "hist ") for w in REACH], rotation=40, ha="right")
        ax.set_ylabel(label)
        tidy(ax)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, title="dispersion", loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.98))
    return save(fig, out, "fig3_primed_minus_empty")


def fig_responders(C, out):
    names = sorted(RESP)
    cols = [(w, h) for w in REACH for h in HISTORY]
    fig, axes = plt.subplots(4, 1, figsize=(7.0, 6.4), sharex=True)
    for ax, d in zip(axes, DISPERSIONS):
        m = np.array([[C[(d, w, h)]["by_responder"][n] for (w, h) in cols] for n in names])
        im = ax.imshow(m, cmap="Greys", vmin=0, vmax=1, aspect="auto", interpolation="nearest")
        ax.set_yticks(range(len(names)), [f"{n} {RESP[n]['role']} {RESP_RTT[d][n]:g} ms" for n in names],
                      fontsize=5.5)
        ax.set_title(f"{d}× dispersion", loc="left")
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(left=False, bottom=ax is axes[-1])
    axes[-1].set_xticks(range(len(cols)), [f"{w.replace('history', 'hist ')} {h[0]}" for (w, h) in cols],
                        rotation=60, ha="right", fontsize=5.5)
    fig.colorbar(im, ax=axes, shrink=0.5, label="fraction of runs that found it")
    return save(fig, out, "fig4_detection_by_responder")


# ── Report ────────────────────────────────────────────────────────────────────────────────────────────────

def f1(x):
    return "—" if x is None else f"{x:.1f}"


def f2(x):
    return "—" if x is None else f"{x:.2f}"


def write(out_report, out_fig):
    global RESP, RESP_RTT
    blocks, runs, RESP = load()
    RESP_RTT = {d: {x["name"]: x["designed_rtt_ms"] for x in
                    next(b for b in blocks.values() if b["dispersion"] == d)["manifest"]["responders"]}
                for d in DISPERSIONS}
    seen = set().union(*(r["found"] for r in runs))
    reachable = frozenset(seen)
    never = sorted(set(RESP) - seen)
    C = cells(runs, reachable)
    rng = np.random.default_rng(SEED + 1)
    D = {(d, w, key): paired(C[(d, w, "empty")], C[(d, w, "primed")], key, rng)
         for d in DISPERSIONS for w in REACH for key in ("n", "wall")}
    ok, smallest = first_scan_wait(C)
    prow, pchoice, pindistinct = percentile_verdict(C, np.random.default_rng(SEED + 2))

    figs = fig_recall(C, out_fig, len(reachable)) + fig_time(C, out_fig) + fig_primed(D, out_fig) \
        + fig_responders(C, out_fig)

    # cells.csv: every number the report quotes, one row per cell
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    cols = ["dispersion", "reach", "history", "runs", "mean_found", "ci_lo", "ci_hi", "all_reachable",
            "median_wall", "p90_wall", "median_self", "median_overhead", "median_expected_wait", "median_tail"]
    w.writerow(cols + [f"found_{n}" for n in sorted(RESP)])
    for (d, reach, h), c in C.items():
        w.writerow([d, reach, h, c["runs"]] + [("" if c[k] is None else f"{c[k]:.4f}") for k in cols[4:]]
                   + [f"{c['by_responder'][n]:.4f}" for n in sorted(RESP)])
    out_report.mkdir(parents=True, exist_ok=True)
    (out_report / "cells.csv").write_text(buf.getvalue())

    wire_never = {n: np.mean([n in r["arp_on_wire"] for r in runs]) for n in never}
    data_sha = hashlib.sha256(DATA.read_bytes()).hexdigest()
    b0 = next(iter(blocks.values()))["provenance"]
    commits = sorted({b["provenance"]["repo_commit"][:7] for b in blocks.values()})
    L = []
    a = L.append
    a("# Phase 1 report")
    a("")
    a("Generated by `v2/analysis/phase1.py` from `v2/data/phase1/runs.ndjson`; do not edit by hand. Phase 1 is "
      "exploratory (PLAN.md): nothing here is a hypothesis test, and its use is to set the flags phase 2 passes, "
      "which `PROTOCOL-v2.md` records at the freeze (S5).")
    a("")
    a("## Data")
    a("")
    a(f"- `runs.ndjson` sha256 `{data_sha}`: {len(blocks)} blocks, {len(runs)} runs, "
      f"{len(C)} cells (4 dispersions × {len(REACH)} reach levels × 2 history states), "
      f"{min(c['runs'] for c in C.values())}–{max(c['runs'] for c in C.values())} runs per cell.")
    a(f"- zhen {b0['freeze_tag']} (sha256 `{b0['binary_sha256'][:16]}…`, matches the freeze in every block), "
      f"unprivileged, `--discovery-only --ipv6-window 0`; ARP table flushed before every run; macOS "
      f"{b0['sw_vers']} ({b0['build']}), {b0['model']}; harness at {', '.join(commits)}.")
    a(f"- Analysis: Python {platform.python_version()}, numpy {np.__version__}, matplotlib "
      f"{matplotlib.__version__}; bootstrap over blocks, {RESAMPLES} resamples, seed {SEED}.")
    a("")
    a("## What unprivileged zhen can see on macOS 27")
    a("")
    a(f"{len(reachable)} of the 10 responders were found at least once; "
      + (", ".join(f"**{n}** ({RESP[n]['role']})" for n in never) or "none") + " never were, in any of the "
      f"{len(runs)} runs. "
      + " ".join(f"{n}'s ARP reply was on the wire in {wire_never[n]:.0%} of runs." for n in never)
      + " The kernel resolved them, and macOS 27 withholds the neighbour table from an unprivileged non-Apple "
      "binary (LEDGER 2026-11-19), so zhen never learns of them. Below, **reachable** means the "
      f"{len(reachable)} it can find, and *P(all)* the fraction of runs that found every one of them.")
    a("")
    a("## 1 · Recall against the wait (figure 1)")
    a("")
    a("Mean hosts found of 10 [95% interval], and P(all), per reach level and dispersion. Time is the median "
      "wall clock per scan, taken by the harness.")
    a("")
    for h in HISTORY:
        a(f"**{h.capitalize()} history**")
        a("")
        a("| reach | " + " | ".join(f"{d}×" for d in DISPERSIONS) + " |")
        a("|---|" + "---|" * len(DISPERSIONS))
        for reach in REACH:
            a(f"| {reach} | " + " | ".join(
                f"{C[(d, reach, h)]['mean_found']:.2f} [{C[(d, reach, h)]['ci_lo']:.2f}, "
                f"{C[(d, reach, h)]['ci_hi']:.2f}] · {C[(d, reach, h)]['all_reachable']:.2f} · "
                f"{C[(d, reach, h)]['median_wall']:.2f} s" for d in DISPERSIONS) + " |")
        a("")
    a("## 2 · Is P97 the right percentile?")
    a("")
    a("Per dispersion and history state: the largest paired (per-block) difference in hosts found between two "
      "percentiles, its 95% interval, and the spread of median time across all three.")
    a("")
    a("| dispersion | history | largest difference | hosts [95% interval] | spread, time | indistinguishable |")
    a("|---|---|---|---|---|---|")
    for d, h, (pa, pb), (m, lo, hi), ts, same in prow:
        a(f"| {d}× | {h} | {pb[len('history'):]} − {pa[len('history'):]} | {m:+.2f} [{lo:+.2f}, {hi:+.2f}] | "
          f"{ts * 1000:.0f} ms | {'yes' if same else 'no'} |")
    a("")
    a("Why: with primed history, the wait zhen derived (`expected_wait_millis`, median) was")
    a("")
    a("| percentile | " + " | ".join(f"{d}×" for d in DISPERSIONS) + " |")
    a("|---|" + "---|" * len(DISPERSIONS))
    for p in PERCENTILES:
        a(f"| {p[len('history'):]} | " + " | ".join(f"{f2(C[(d, p, 'primed')]['median_expected_wait'])} s"
                                                 for d in DISPERSIONS) + " |")
    a("")
    exp = {d: C[(d, "history0.97", "primed")] for d in DISPERSIONS}
    a("and the scan did not end there: it ran until the sweep's own tail (srtt + 4·rttvar after the last "
      "probe, capped at 2 s, `SweepClock.tailBudget` in 0.8.1) ran out. At P97 that tail was "
      + ", ".join(f"{f2(exp[d]['median_tail'])} s" for d in DISPERSIONS) + " and the scan took "
      + ", ".join(f"{f2(exp[d]['median_wall'])} s" for d in DISPERSIONS) + " at "
      + ", ".join(f"{d}×" for d in DISPERSIONS) + ".")
    a("")
    a(("**The percentiles are indistinguishable on this testbed**; by the rule, phase 2 keeps P97, the shipped "
       "default. The testbed cannot tell them apart because the percentile is not what ends the scan.")
      if pindistinct else f"**The percentiles differ**; by the rule, phase 2 uses **{pchoice}**.")
    a("")
    a("## 3 · Should the 1.5 s first-scan wait move?")
    a("")
    a(f"A fixed wait is sufficient when P(all) ≥ {SUFFICIENT} with an empty history at every dispersion.")
    a("")
    a("| fixed wait | " + " | ".join(f"P(all), {d}×" for d in DISPERSIONS) + " | sufficient |")
    a("|---|" + "---|" * (len(DISPERSIONS) + 1))
    for wname, secs in FIXED.items():
        a(f"| {secs:g} s | " + " | ".join(f"{C[(d, wname, 'empty')]['all_reachable']:.2f}" for d in DISPERSIONS)
          + f" | {'yes' if ok[wname] else 'no'} |")
    a("")
    he = [C[(d, "history0.97", "empty")] for d in DISPERSIONS]
    a("The history policy on an empty store (its first scan, nominally 1.5 s) found "
      + ", ".join(f"{c['mean_found']:.2f} (P(all) {c['all_reachable']:.2f}, {c['median_wall']:.2f} s)" for c in he)
      + " at " + ", ".join(f"{d}×" for d in DISPERSIONS) + ". Its scan runs past 1.5 s to the sweep's tail "
      "where that is longer, but listening longer after the last probe is not the same as waiting longer: "
      "compare its P(all) with the fixed 2 s row above.")
    a("")
    misses = sorted(((n, C[(d, "fixed1.5s", "empty")]["by_responder"][n]) for d in DISPERSIONS for n in reachable
                     if C[(d, "fixed1.5s", "empty")]["by_responder"][n] < 1), key=lambda t: t[1])
    if misses:
        names_missed = sorted({n for n, _ in misses})
        a("At a fixed 1.5 s the misses were " + ", ".join(
            f"{n} ({RESP[n]['role']}, {RESP[n]['loss_percent']:g}% loss)" for n in names_missed)
          + " (figure 4).")
        a("")
    if smallest is None:
        a("**No fixed wait up to 3 s is sufficient at every dispersion.**")
    elif smallest == 1.5:
        a("**The 1.5 s first-scan wait is the smallest sufficient fixed wait; by the rule it stays.**")
    else:
        a(f"**The smallest sufficient fixed wait is {smallest:g} s; by the rule the first-scan wait "
          f"{'moves to' if smallest > 1.5 else 'could drop to'} {smallest:g} s**, passed as "
          f"`--first-scan-wait {smallest:g}s` with the history policy (the shipped default changes only in a "
          "release after the study). The evidence is from fixed waits: `--first-scan-wait` was not a phase 1 "
          "condition, so the pilot (S6) checks it before phase 2 relies on it.")
    a("")
    a("## Primed against empty history (figure 3)")
    a("")
    a("Paired by block (both states run in every block): primed − empty, mean [95% interval].")
    a("")
    a("| reach | " + " | ".join(f"hosts, {d}×" for d in DISPERSIONS) + " | "
      + " | ".join(f"time, {d}×" for d in DISPERSIONS) + " |")
    a("|---|" + "---|" * (2 * len(DISPERSIONS)))
    for reach in REACH:
        a(f"| {reach} | " + " | ".join(f"{D[(d, reach, 'n')][0]:+.2f} [{D[(d, reach, 'n')][1]:+.2f}, "
                                       f"{D[(d, reach, 'n')][2]:+.2f}]" for d in DISPERSIONS) + " | "
          + " | ".join(f"{D[(d, reach, 'wall')][0] * 1000:+.0f} ms" for d in DISPERSIONS) + " |")
    a("")
    a("## Time spent outside the scan")
    a("")
    ov = [c["median_overhead"] for c in C.values()]
    a(f"Harness wall clock minus zhen's self-reported time, median per cell: {min(ov) * 1000:.0f}–"
      f"{max(ov) * 1000:.0f} ms. Process start and artifact write; the harness's clock is the one reported.")
    a("")
    a("## Proposal for the freeze (S5)")
    a("")
    a(f"- Percentile: **{pchoice.replace('history', 'P').replace('0.', '')}** "
      f"(`--reach-percentile {pchoice[len('history'):]}`)"
      + (", the shipped default; phase 1 gives no reason to move it." if pindistinct and pchoice == "history0.97"
         else "."))
    a("- First-scan wait: " + ("keep 1.5 s." if smallest == 1.5 else
                               f"**{smallest:g} s** (`--first-scan-wait {smallest:g}s`), checked in the pilot."
                               if smallest else "no fixed wait sufficed; see section 3."))
    a(f"- Hypotheses that assume zhen sees every responder must be restated against the {len(reachable)} "
      "reachable ones, or run as root (H7; LEDGER 2026-11-19).")
    a("- These are proposals from exploratory data. JC decides them in the freeze PR.")
    a("")
    a("## Figures (`v2/figures/phase1/`)")
    a("")
    a("1. `fig1_recall_vs_wait`: hosts found against time per scan, one panel per dispersion; fixed waits as "
      "curves, learned and history P97 as points; dotted line, the reachable count.")
    a("2. `fig2_time_by_reach`: time per scan by reach level, median and P90, empty and primed.")
    a("3. `fig3_primed_minus_empty`: the paired differences above, with intervals.")
    a("4. `fig4_detection_by_responder`: fraction of runs that found each responder, per condition "
      "(e = empty, p = primed) and dispersion.")
    a("")
    a("Every number above is in `cells.csv`, one row per cell.")
    (out_report / "REPORT.md").write_text("\n".join(L) + "\n")
    return ["REPORT.md", "cells.csv"], figs


RESP: dict = {}
RESP_RTT: dict = {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="regenerate into a temp dir and compare bytes")
    args = ap.parse_args(argv)
    report_dir, fig_dir = V2 / "phase1", V2 / "figures" / "phase1"
    if not args.check:
        reps, figs = write(report_dir, fig_dir)
        print(f"wrote {', '.join(reps)} to {report_dir.relative_to(V2.parent)}/ and {len(figs)} figure files "
              f"to {fig_dir.relative_to(V2.parent)}/")
        return 0
    with tempfile.TemporaryDirectory() as t:
        tr, tf = Path(t) / "phase1", Path(t) / "figures"
        reps, figs = write(tr, tf)
        bad = [f"phase1/{n}" for n in reps if not filecmp.cmp(tr / n, report_dir / n, shallow=False)] \
            if report_dir.exists() else ["phase1/ missing"]
        bad += [f"figures/phase1/{n}" for n in figs
                if not (fig_dir / n).exists() or not filecmp.cmp(tf / n, fig_dir / n, shallow=False)]
        for n in reps:
            print(f"{hashlib.sha256((tr / n).read_bytes()).hexdigest()}  v2/phase1/{n}")
        for n in figs:
            print(f"{hashlib.sha256((tf / n).read_bytes()).hexdigest()}  v2/figures/phase1/{n}")
    print("byte-identical" if not bad else "DIFFERS: " + ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
