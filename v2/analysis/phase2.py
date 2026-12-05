#!/usr/bin/env python3
"""Phase 2's analysis: PROTOCOL-v2 §5, fixed in advance. H1, H2, H3, H7, H8, then what §3 says is reported.

    .venv/bin/python v2/analysis/phase2.py            # v2/data/phase2/runs.ndjson → v2/phase2/, v2/figures/phase2/
    .venv/bin/python v2/analysis/phase2.py --check    # regenerates into a temp dir, compares bytes (S10's gate)
    .venv/bin/python v2/analysis/phase2.py --data v2/data/pilot/phase2/runs.ndjson --out v2/pilot/phase2
                                                      # S6: the pilot's records, which never enter the analysis

Environment: `v2/analysis/requirements.txt` (exact pins; numpy and matplotlib only), Python 3.12.

Written on the pilot's records (S6) and committed before phase 2's first block (§5). S10 runs it unchanged; anything
computed afterwards is labelled exploratory. Where the protocol leaves a choice open, it is made here, before any
phase 2 data exists:

  1. Exclusions (§7). A run is excluded when: the harness recorded an exclusion (`nonzero_exit`, `timeout`,
     `unparseable`, `no_arp_from_scanner`); it carries a warning (its flags and its artifact disagree); its binary
     is not the frozen one; its block's repo was dirty; its capture is not `ok`; it is root zhen and its capture
     shows no ARP request from the scanner (`wire.arp_requests_by_sender[scanner_address]`; a record without that
     count is excluded too: the rule is read from the capture, never from the artifact); or its block did not
     finish (fewer runs than its order: the thermal pause, or any other stop the job log names). Dry-run and
     stubbed runs are not phase 2 runs at all. The exclusion rate is per condition, over the runs recorded; above
     5% for any condition the report says the study is redesigned (§7), and nothing below is read as a result.
  2. Arms. Cold: every run of a flush-per-run block. Warm: the runs of a flush-per-block block recorded `warm`
     (all but its first). Never pooled.
  3. Pairs. McNemar pairs two conditions' runs from the same block in the same arm, host by host over the named
     denominator (the manifest's 10, or R8), pooled over the cell's blocks. A block where either run is excluded
     or absent (T2 runs in every fourth block; the warm arm loses the condition that ran first) gives no pairs.
  4. McNemar: exact, two-sided, p = min(1, 2·P(X ≤ min(b, c))), X ~ Binomial(b + c, ½); p = 1 when b + c = 0.
     "Significantly below/higher" means rejected under its family's Holm step AND the discordance in that direction.
  5. Mann–Whitney U: two-sided, normal approximation with the tie correction and a 0.5 continuity correction (no
     exact small-sample table: every phase 2 cell has about 30 runs). Cliff's delta = P(x > y) − P(x < y), x the
     comparator's times, y zhen's. "Significantly longer" means rejected under Holm AND delta > 0.
  6. Multiplicity. α = 0.05 / 6 per tested hypothesis (§5), Holm within it. A hypothesis whose refutation comes
     from significance in one test and from its absence in another keeps them in separate Holm families:
     H1-match (every cell × template), H1-time (every cell × matching template), H3 (every cell), H8-recall and
     H8-time (every dispersion). For H1-match, Holm makes "significantly below" harder to reach, so more templates
     match: the side that makes H1 harder to keep.
  7. H2. Matching is H1's, in the cold arm, fixed from the full data. A(d) = median time of the fastest (lowest
     median) matching template / zhen default's median time. Bootstrap: blocks resampled with replacement within
     each dispersion's cold cell, independently; in each resample the fastest is re-chosen among the matching
     templates. If no template matches at 1× or 500×, H2 is not computable and is reported as such.
  8. Intervals: bootstrap over blocks, 10,000 resamples, percentile, seed 20261202, at the corrected level
     1 − 0.05/6 (§5), for every interval in the report, H7's included. H7 compares the point estimate with 0.95.
  9. Recall: found = the run's addresses ∩ the block manifest's ten. Precision: found / every address reported
     other than the scanner's own (nmap lists the scanning host). R8 = the manifest's `icmp+web` and `icmp-only`
     responders, by role (§2). Time = `wall_clock_seconds`, the harness's clock (§2).
"""

from __future__ import annotations

import argparse
import csv
import filecmp
import hashlib
import io
import json
import math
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

DATA = V2 / "data" / "phase2" / "runs.ndjson"
FROZEN = json.loads((V2 / "frozen-binary-v2.json").read_text())["sha256"]
SEED = 20261202
RESAMPLES = 10_000
TESTED = 6                      # H1, H2, H3, H8, R1, R3 (§5)
ALPHA = 0.05 / TESTED
LEVEL = 1 - ALPHA               # every interval (§5)
H7_THRESHOLD = 0.95
EXCLUSION_LIMIT = 0.05          # §7
DISPERSIONS = (1, 5, 50, 500)
ARMS = ("cold", "warm")
R8_ROLES = ("icmp+web", "icmp-only")
ZHEN = ("p2.zhen.default", "p2.zhen.first", "p2.zhen.root", "p2.zhen.learned", "p2.zhen.product")
NMAP = tuple(f"p2.nmap.{p}.T{t}" for p in ("root", "user") for t in (2, 3, 4, 5))
CONDITIONS = ZHEN + NMAP
DEFAULT, FIRST, ROOT = "p2.zhen.default", "p2.zhen.first", "p2.zhen.root"

# ── Presentation: phase 1's (study 1's), restated so this file stands alone ─────────────────────────────────

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans"], "font.size": 8,
    "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "legend.frameon": False, "axes.linewidth": 0.6, "grid.linewidth": 0.4,
    "lines.linewidth": 1.1, "lines.markersize": 3.6, "xtick.direction": "out", "ytick.direction": "out",
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "figure.dpi": 110, "savefig.dpi": 400,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42, "ps.fonttype": 42,
})
WIDE = (7.0, 2.6)
#: one marker per condition, distinct in greyscale: zhen filled black, nmap root grey, nmap user open
MARK = {
    "p2.zhen.default": ("o", "0.00", "0.00"), "p2.zhen.first": ("s", "0.00", "0.00"),
    "p2.zhen.root": ("D", "0.00", "0.00"), "p2.zhen.learned": ("x", "0.00", "0.00"),
    "p2.zhen.product": ("P", "0.00", "white"),
    **{f"p2.nmap.root.T{t}": (m, "0.45", "0.45") for t, m in zip((2, 3, 4, 5), ("v", "^", "<", ">"))},
    **{f"p2.nmap.user.T{t}": (m, "0.45", "white") for t, m in zip((2, 3, 4, 5), ("v", "^", "<", ">"))},
}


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


def short(cid):
    return cid[len("p2."):]


# ── Loading and exclusions (decision 1) ───────────────────────────────────────────────────────────────────

def exclusion_of(r, block, finished):
    """The §7 reason this run is excluded, or None."""
    if r.get("exclusion"):
        return r["exclusion"]
    if r.get("warnings"):
        return "flags_and_artifact_disagree"
    if r["condition"]["tool"] == "zhen" and r.get("binary_sha256") != FROZEN:
        return "binary_not_frozen"
    if block["provenance"].get("repo_dirty"):
        return "repo_dirty"
    cap = r.get("capture") or {}
    if cap.get("status") != "ok":
        return "capture_failed"
    if r["condition"]["id"] == ROOT:
        by_sender = (cap.get("wire") or {}).get("arp_requests_by_sender")
        scanner = cap.get("scanner_address") or block["provenance"].get("scanner_address")
        if not by_sender or not scanner or by_sender.get(scanner, 0) == 0:
            return "no_arp_from_scanner"
    if not finished:
        return "block_stopped"
    return None


def load(path):
    """Blocks, the runs kept (one dict each), and every recorded run's exclusion, by condition."""
    problems, rows = [], []
    for n, r, probs in R.read(path):
        problems += [f"{path}:{n}: {p}" for p in probs]
        if r:
            rows.append(r)
    if problems:
        raise SystemExit("\n".join(problems))
    blocks = {r["block_id"]: r for r in rows if r["kind"] == "block" and not r.get("dry_run")}
    recorded = defaultdict(list)
    for r in rows:
        if r["kind"] == "run" and r["block_id"] in blocks and not r.get("dry_run") and not r.get("stubbed"):
            recorded[r["block_id"]].append(r)
    runs, excluded = [], defaultdict(list)
    for bid, b in blocks.items():
        finished = len(recorded[bid]) == len(b["order"])
        resp = b["manifest"]["responders"]
        manifest = {x["address"]: x["name"] for x in resp}
        r8 = frozenset(x["name"] for x in resp if x["role"] in R8_ROLES)
        scanner = b["provenance"].get("scanner_address")
        for r in recorded[bid]:
            cid = r["condition"]["id"]
            why = exclusion_of(r, b, finished)
            excluded[cid].append(why)
            if why:
                continue
            addrs = set(r["parsed"].get("addresses") or [])
            local = set((r["parsed"].get("local") or [])) | ({scanner} if scanner else set())
            local |= {r["capture"].get("scanner_address")} - {None}
            reported = addrs - local
            found = {manifest[a] for a in addrs if a in manifest}
            arm = "cold" if b["flush_policy"] == "run" else ("warm" if r["cache_state"] == "warm" else None)
            if arm is None:
                continue        # the first run of a flush-per-block block: neither arm (§2)
            runs.append({
                "block": bid, "d": b["dispersion"], "arm": arm, "cid": cid, "found": frozenset(found),
                "r8": r8, "n": len(found), "n_r8": len(found & r8), "all_r8": r8 <= found,
                "precision": (len(found) / len(reported)) if reported else None,
                "wall": float(r["wall_clock_seconds"]),
            })
    return blocks, runs, excluded


# ── Statistics (decisions 4, 5, 6, 8) ──────────────────────────────────────────────────────────────────────

def mcnemar(b, c):
    """Exact two-sided McNemar on the discordant counts: b = first condition only, c = second only."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1))
    return min(1.0, 2 * tail / 2 ** n)


def mann_whitney(x, y):
    """Two-sided Mann–Whitney U, normal approximation with tie and continuity corrections; (U for x, p)."""
    x, y = list(x), list(y)
    n1, n2 = len(x), len(y)
    if not n1 or not n2:
        return None, None
    allv = sorted((v, i) for i, v in enumerate(x + y))
    ranks = [0.0] * (n1 + n2)
    ties = 0.0
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[allv[k][1]] = avg
        t = j - i + 1
        ties += t ** 3 - t
        i = j + 1
    u1 = sum(ranks[:n1]) - n1 * (n1 + 1) / 2
    n = n1 + n2
    var = n1 * n2 / 12 * ((n + 1) - ties / (n * (n - 1))) if n > 1 else 0.0
    if var <= 0:
        return u1, 1.0
    z = (abs(u1 - n1 * n2 / 2) - 0.5) / math.sqrt(var)
    return u1, min(1.0, math.erfc(max(z, 0.0) / math.sqrt(2)))


def cliffs_delta(x, y):
    if not len(x) or not len(y):
        return None
    xa, ya = np.asarray(x, dtype=float)[:, None], np.asarray(y, dtype=float)[None, :]
    return float(((xa > ya).sum() - (xa < ya).sum()) / (xa.size * ya.size))


def holm(pvalues, alpha=ALPHA):
    """Holm's step-down at alpha. Returns, per input, (rejected, the threshold it was compared with)."""
    order = sorted(range(len(pvalues)), key=lambda i: (pvalues[i], i))
    out, going = [None] * len(pvalues), True
    m = len(pvalues)
    for rank, i in enumerate(order):
        thr = alpha / (m - rank)
        going = going and pvalues[i] < thr
        out[i] = (going, thr)
    return out


def quantiles(values):
    v = np.asarray(values, dtype=float)
    return float(np.quantile(v, ALPHA / 2)), float(np.quantile(v, 1 - ALPHA / 2))


def boot_mean(values, rng):
    """Mean of per-block values and its bootstrap interval over blocks at the corrected level. Within a cell each
    block contributes one run per condition, so resampling the runs is resampling the blocks."""
    v = np.asarray(values, dtype=float)
    if not v.size:
        return None, None, None
    means = v[rng.integers(0, v.size, size=(RESAMPLES, v.size))].mean(axis=1)
    lo, hi = quantiles(means)
    return float(v.mean()), lo, hi


# ── Cells ─────────────────────────────────────────────────────────────────────────────────────────────────

def index(runs):
    """(arm, d) → condition → block → run."""
    ix = defaultdict(lambda: defaultdict(dict))
    for r in runs:
        ix[(r["arm"], r["d"])][r["cid"]][r["block"]] = r
    return ix


def describe(ix, rng):
    out = {}
    for arm in ARMS:
        for d in DISPERSIONS:
            for cid in CONDITIONS:
                by_block = ix[(arm, d)][cid]
                rs = [by_block[b] for b in sorted(by_block)]
                if not rs:
                    out[(arm, d, cid)] = {"runs": 0}
                    continue
                walls = np.array([r["wall"] for r in rs])
                mean, lo, hi = boot_mean([r["n"] for r in rs], rng)
                pall, plo, phi = boot_mean([r["all_r8"] for r in rs], rng)
                precs = [r["precision"] for r in rs if r["precision"] is not None]
                out[(arm, d, cid)] = {
                    "runs": len(rs), "recall10": mean / 10, "recall10_lo": lo / 10, "recall10_hi": hi / 10,
                    "recall_r8": float(np.mean([r["n_r8"] / len(r["r8"]) for r in rs])),
                    "p_all_r8": pall, "p_all_r8_lo": plo, "p_all_r8_hi": phi,
                    "precision": float(np.mean(precs)) if precs else None,
                    "median_wall": float(np.median(walls)), "q1_wall": float(np.percentile(walls, 25)),
                    "q3_wall": float(np.percentile(walls, 75)),
                    "found_r06": float(np.mean(["r06" in r["found"] for r in rs])),
                    "found_r08": float(np.mean(["r08" in r["found"] for r in rs])),
                }
    return out


def discordant(ix, arm, d, a, b, r8):
    """Pooled discordant pairs between conditions a and b: (only a, only b, blocks paired)."""
    ra, rb = ix[(arm, d)][a], ix[(arm, d)][b]
    only_a = only_b = 0
    common = sorted(set(ra) & set(rb))
    for blk in common:
        hosts = ra[blk]["r8"] if r8 else None
        fa, fb = ra[blk]["found"], rb[blk]["found"]
        if hosts is not None:
            fa, fb = fa & hosts, fb & hosts
        only_a += len(fa - fb)
        only_b += len(fb - fa)
    return only_a, only_b, len(common)


def times(ix, arm, d, cid):
    return [r["wall"] for _, r in sorted(ix[(arm, d)][cid].items())]


# ── The hypotheses (§3) ───────────────────────────────────────────────────────────────────────────────────

def h1(ix):
    """Matching per cell and template, then time for every matching template. Rows for tests.csv, and the verdict."""
    match_rows = []
    for arm in ARMS:
        for d in DISPERSIONS:
            if not ix[(arm, d)][DEFAULT]:
                continue
            for t in NMAP:
                z_only, t_only, paired = discordant(ix, arm, d, DEFAULT, t, r8=False)
                if not paired:
                    continue
                match_rows.append({"arm": arm, "d": d, "template": t, "zhen_only": z_only, "template_only": t_only,
                                   "blocks": paired, "p": mcnemar(z_only, t_only)})
    for row, (rej, thr) in zip(match_rows, holm([r["p"] for r in match_rows])):
        row["threshold"] = thr
        row["below"] = rej and row["zhen_only"] > row["template_only"]
        row["matches"] = not row["below"]
    time_rows = []
    for m in match_rows:
        if not m["matches"]:
            continue
        x, y = times(ix, m["arm"], m["d"], m["template"]), times(ix, m["arm"], m["d"], DEFAULT)
        u, p = mann_whitney(x, y)
        time_rows.append({"arm": m["arm"], "d": m["d"], "template": m["template"], "u": u, "p": p,
                          "delta": cliffs_delta(x, y), "median_template": float(np.median(x)),
                          "median_zhen": float(np.median(y)), "n_template": len(x), "n_zhen": len(y)})
    for row, (rej, thr) in zip(time_rows, holm([r["p"] for r in time_rows])):
        row["threshold"] = thr
        row["longer"] = rej and (row["delta"] or 0) > 0
        row["refutes"] = (not row["longer"]) or row["median_template"] < row["median_zhen"]
    tested = bool(time_rows)
    return match_rows, time_rows, (None if not tested else not any(r["refutes"] for r in time_rows))


def advantage(ix, matching, d, blocks_sel=None):
    """A(d) on the given blocks of the cold cell at d (all of them by default)."""
    cell = ix[("cold", d)]
    def med(cid):
        rs = cell[cid]
        vals = [rs[b]["wall"] for b in (blocks_sel if blocks_sel is not None else sorted(rs)) if b in rs]
        return float(np.median(vals)) if vals else None
    z = med(DEFAULT)
    cands = [(med(t), t) for t in matching]
    cands = [(m, t) for m, t in cands if m is not None]
    if z is None or not cands or z == 0:
        return None, None
    m, t = min(cands)
    return m / z, t


def h2(ix, match_rows, rng):
    matching = {d: sorted(r["template"] for r in match_rows if r["arm"] == "cold" and r["d"] == d and r["matches"])
                for d in DISPERSIONS}
    per_d = {}
    for d in DISPERSIONS:
        a, fastest = advantage(ix, matching[d], d)
        blocks = sorted(set().union(*[set(ix[("cold", d)][c]) for c in (DEFAULT, *matching[d])])) if matching[d] else []
        if a is None:
            per_d[d] = {"a": None, "fastest": None, "lo": None, "hi": None, "matching": matching[d]}
            continue
        reps = []
        for row in rng.integers(0, len(blocks), size=(RESAMPLES, len(blocks))):
            v, _ = advantage(ix, matching[d], d, [blocks[i] for i in row])
            if v is not None:
                reps.append(v)
        lo, hi = quantiles(reps) if reps else (None, None)
        per_d[d] = {"a": a, "fastest": fastest, "lo": lo, "hi": hi, "matching": matching[d], "_blocks": blocks}
    if per_d[1]["a"] is None or per_d[500]["a"] is None:
        return per_d, {"ratio": None, "lo": None, "hi": None, "kept": None}
    b1, b500 = per_d[1]["_blocks"], per_d[500]["_blocks"]
    reps = []
    i1 = rng.integers(0, len(b1), size=(RESAMPLES, len(b1)))
    i500 = rng.integers(0, len(b500), size=(RESAMPLES, len(b500)))
    for r1, r5 in zip(i1, i500):
        a1, _ = advantage(ix, matching[1], 1, [b1[i] for i in r1])
        a5, _ = advantage(ix, matching[500], 500, [b500[i] for i in r5])
        if a1 is not None and a5 is not None:
            reps.append(a5 / a1)
    ratio = per_d[500]["a"] / per_d[1]["a"]
    lo, hi = quantiles(reps) if reps else (None, None)
    return per_d, {"ratio": ratio, "lo": lo, "hi": hi, "kept": (lo is not None and lo > 1)}


def h3(ix):
    rows = []
    for arm in ARMS:
        for d in DISPERSIONS:
            root_only, user_only, paired = discordant(ix, arm, d, ROOT, DEFAULT, r8=True)
            if paired:
                rows.append({"arm": arm, "d": d, "root_only": root_only, "user_only": user_only, "blocks": paired,
                             "p": mcnemar(root_only, user_only)})
    for row, (rej, thr) in zip(rows, holm([r["p"] for r in rows])):
        row["threshold"] = thr
        row["refutes"] = rej and row["root_only"] > row["user_only"]
    return rows, (None if not rows else not any(r["refutes"] for r in rows))


def h7(C):
    rows = []
    for cid in (DEFAULT, FIRST):
        for d in DISPERSIONS:
            c = C[("cold", d, cid)]
            if c["runs"]:
                rows.append({"condition": cid, "d": d, "runs": c["runs"], "p_all_r8": c["p_all_r8"],
                             "lo": c["p_all_r8_lo"], "hi": c["p_all_r8_hi"],
                             "refutes": c["p_all_r8"] < H7_THRESHOLD})
    return rows, (None if not rows else not any(r["refutes"] for r in rows))


def h8(ix):
    rec, tim = [], []
    for d in DISPERSIONS:
        def_only, first_only, paired = discordant(ix, "cold", d, DEFAULT, FIRST, r8=True)
        if paired:
            rec.append({"d": d, "default_only": def_only, "first_only": first_only, "blocks": paired,
                        "p": mcnemar(def_only, first_only)})
        x, y = times(ix, "cold", d, FIRST), times(ix, "cold", d, DEFAULT)
        if x and y:
            u, p = mann_whitney(x, y)
            tim.append({"d": d, "u": u, "p": p, "delta": cliffs_delta(x, y), "median_first": float(np.median(x)),
                        "median_default": float(np.median(y))})
    for row, (rej, thr) in zip(rec, holm([r["p"] for r in rec])):
        row["threshold"] = thr
        row["refutes"] = rej and row["first_only"] > row["default_only"]
    for row, (rej, thr) in zip(tim, holm([r["p"] for r in tim])):
        row["threshold"] = thr
        row["shorter"] = rej and (row["delta"] or 0) > 0
        row["refutes"] = (not row["shorter"]) or row["median_default"] > row["median_first"]
    tested = bool(rec or tim)
    return rec, tim, (None if not tested else not any(r["refutes"] for r in rec + tim))


# ── Figures ───────────────────────────────────────────────────────────────────────────────────────────────

def fig_speed_recall(C, arm, out, name):
    """§3, H2: the speed/recall plot of every condition per dispersion, the paper's central figure."""
    fig, axes = plt.subplots(1, 4, figsize=WIDE, sharey=True)
    xs = [C[(arm, d, c)]["median_wall"] for d in DISPERSIONS for c in CONDITIONS if C[(arm, d, c)]["runs"]]
    for ax, d in zip(axes, DISPERSIONS):
        for cid in CONDITIONS:
            c = C[(arm, d, cid)]
            if not c["runs"]:
                continue
            mk, col, face = MARK[cid]
            ax.plot([c["median_wall"]], [c["recall10"]], linestyle="none", marker=mk, color=col,
                    markerfacecolor=face, markeredgecolor=col, markeredgewidth=0.8,
                    markersize=5 if cid == DEFAULT else 4, label=short(cid))
        ax.axhline(0.8, color="0.35", linestyle=":", linewidth=0.8, zorder=1)
        ax.set_xscale("log")
        if xs:
            ax.set_xlim(min(xs) / 1.6, max(xs) * 1.6)
        ax.set_ylim(-0.03, 1.03)
        ax.set_title(f"{d}× dispersion")
        tidy(ax)
    axes[0].set_ylabel("recall of the manifest's 10, mean")
    fig.supxlabel(f"time per scan, median (s, log) · {arm} arm · dotted: R8 (8 of 10)", fontsize=8, y=-0.04)
    handles, labels = axes[0].get_legend_handles_labels()
    for ax in axes[1:]:
        h, l = ax.get_legend_handles_labels()
        for hh, ll in zip(h, l):
            if ll not in labels:
                handles.append(hh)
                labels.append(ll)
    fig.legend(handles, labels, loc="lower center", ncol=7, bbox_to_anchor=(0.5, -0.32))
    return save(fig, out, name)


def fig_advantage(per_d, out):
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    pts = [(d, per_d[d]) for d in DISPERSIONS if per_d[d]["a"] is not None]
    if pts:
        ds = [d for d, _ in pts]
        a = [p["a"] for _, p in pts]
        lo = [p["lo"] if p["lo"] is not None else p["a"] for _, p in pts]
        hi = [p["hi"] if p["hi"] is not None else p["a"] for _, p in pts]
        ax.errorbar(ds, a, yerr=[np.subtract(a, lo), np.subtract(hi, a)], color="0.0", marker="o",
                    capsize=0, elinewidth=0.6)
    ax.axhline(1, color="0.35", linestyle=":", linewidth=0.8)
    ax.set_xscale("log")
    ax.set_xticks(DISPERSIONS, [f"{d}×" for d in DISPERSIONS])
    ax.set_xlabel("dispersion")
    ax.set_ylabel("A(d): fastest matching nmap / zhen")
    tidy(ax)
    return save(fig, out, "fig3_advantage")


# ── Report ────────────────────────────────────────────────────────────────────────────────────────────────

def fmt(x, spec=".2f", none="—"):
    return none if x is None else format(x, spec)


def verdict(v, kept="kept", refuted="**refuted**"):
    return "not tested (no data)" if v is None else (kept if v else refuted)


def write(data, out_report, out_fig, pilot, fig_label):
    blocks, runs, excluded = load(data)
    ix = index(runs)
    C = describe(ix, np.random.default_rng(SEED))
    m1, t1, v1 = h1(ix)
    per_d, v2 = h2(ix, m1, np.random.default_rng(SEED + 1))
    r3, v3 = h3(ix)
    r7, v7 = h7(C)
    r8r, r8t, v8 = h8(ix)

    rates = {cid: (sum(1 for w in excluded[cid] if w), len(excluded[cid])) for cid in CONDITIONS}
    over = sorted(cid for cid, (e, n) in rates.items() if n and e / n > EXCLUSION_LIMIT)
    reasons = defaultdict(int)
    for cid in CONDITIONS:
        for w in excluded[cid]:
            if w:
                reasons[w] += 1

    figs = fig_speed_recall(C, "cold", out_fig, "fig1_speed_recall_cold") \
        + fig_speed_recall(C, "warm", out_fig, "fig2_speed_recall_warm") + fig_advantage(per_d, out_fig)

    out_report.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    cols = ["runs", "recall10", "recall10_lo", "recall10_hi", "recall_r8", "p_all_r8", "p_all_r8_lo", "p_all_r8_hi",
            "precision", "median_wall", "q1_wall", "q3_wall", "found_r06", "found_r08"]
    w.writerow(["arm", "dispersion", "condition"] + cols)
    for (arm, d, cid), c in C.items():
        w.writerow([arm, d, cid] + [("" if c.get(k) is None else (c[k] if k == "runs" else f"{c[k]:.4f}"))
                                    for k in cols])
    (out_report / "cells.csv").write_text(buf.getvalue())

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["hypothesis", "family", "arm", "dispersion", "comparison", "a_only", "b_only", "blocks", "u", "delta",
                "median_a", "median_b", "p", "holm_threshold", "outcome"])
    for r in m1:
        w.writerow(["H1", "match", r["arm"], r["d"], f"{DEFAULT} vs {r['template']}", r["zhen_only"],
                    r["template_only"], r["blocks"], "", "", "", "", f"{r['p']:.6g}", f"{r['threshold']:.6g}",
                    "matches" if r["matches"] else "below"])
    for r in t1:
        w.writerow(["H1", "time", r["arm"], r["d"], f"{r['template']} vs {DEFAULT}", "", "", "", f"{r['u']:.1f}",
                    fmt(r["delta"], ".4f", ""), f"{r['median_template']:.4f}", f"{r['median_zhen']:.4f}",
                    f"{r['p']:.6g}", f"{r['threshold']:.6g}", "refutes" if r["refutes"] else "supports"])
    for r in r3:
        w.writerow(["H3", "recall_r8", r["arm"], r["d"], f"{ROOT} vs {DEFAULT}", r["root_only"], r["user_only"],
                    r["blocks"], "", "", "", "", f"{r['p']:.6g}", f"{r['threshold']:.6g}",
                    "refutes" if r["refutes"] else "supports"])
    for r in r8r:
        w.writerow(["H8", "recall_r8", "cold", r["d"], f"{DEFAULT} vs {FIRST}", r["default_only"], r["first_only"],
                    r["blocks"], "", "", "", "", f"{r['p']:.6g}", f"{r['threshold']:.6g}",
                    "refutes" if r["refutes"] else "supports"])
    for r in r8t:
        w.writerow(["H8", "time", "cold", r["d"], f"{FIRST} vs {DEFAULT}", "", "", "", f"{r['u']:.1f}",
                    fmt(r["delta"], ".4f", ""), f"{r['median_first']:.4f}", f"{r['median_default']:.4f}",
                    f"{r['p']:.6g}", f"{r['threshold']:.6g}", "refutes" if r["refutes"] else "supports"])
    (out_report / "tests.csv").write_text(buf.getvalue())

    data_sha = hashlib.sha256(data.read_bytes()).hexdigest()
    provs = [b["provenance"] for b in blocks.values()]
    commits = sorted({p["repo_commit"][:7] for p in provs})
    nmap_v = sorted({" ".join(p.get("nmap_version") or []) for p in provs})
    pct = f"{LEVEL:.2%}"
    L = []
    a = L.append
    a("# Phase 2 report" + (" — the pilot's records (S6), never evidence" if pilot else ""))
    a("")
    a(f"Generated by `v2/analysis/phase2.py` from `{data.relative_to(V2.parent) if data.is_relative_to(V2.parent) else data}`;"
      " do not edit by hand. The analysis is PROTOCOL-v2 §5, fixed in advance; its open choices are in the "
      "script's docstring.")
    if pilot:
        a("")
        a("**These are the pilot's records.** One block per dispersion, flush per run: no warm arm and too few "
          "blocks for any test to mean anything. This report shows that the analysis runs; its verdicts are not "
          "results (§6: the pilot's records never enter the analysis).")
    a("")
    a("## Data")
    a("")
    kept_blocks = sorted({r["block"] for r in runs})
    a(f"- `runs.ndjson` sha256 `{data_sha}`: {len(blocks)} blocks recorded, {len(kept_blocks)} with runs kept; "
      f"{sum(n for _, n in rates.values())} runs recorded, {len(runs)} kept in an arm.")
    if provs:
        p0 = provs[0]
        a(f"- zhen {p0.get('freeze_tag')} (sha256 `{FROZEN[:16]}…`); nmap: {'; '.join(nmap_v)}; macOS "
          f"{p0.get('sw_vers')} ({p0.get('build')}), {p0.get('model')}; harness at {', '.join(commits)}.")
    a(f"- Analysis: Python {platform.python_version()}, numpy {np.__version__}, matplotlib {matplotlib.__version__}; "
      f"bootstrap over blocks, {RESAMPLES:,} resamples, seed {SEED}; intervals at {pct} (1 − 0.05/{TESTED}); "
      f"α = 0.05/{TESTED} = {ALPHA:.5f} per tested hypothesis, Holm within it.")
    a("")
    a("## Exclusions (§7)")
    a("")
    a("| condition | excluded | recorded | rate |")
    a("|---|---|---|---|")
    for cid in CONDITIONS:
        e, n = rates[cid]
        a(f"| {short(cid)} | {e} | {n} | {fmt(e / n if n else None, '.1%')} |")
    a("")
    a("Reasons: " + (", ".join(f"`{k}` {v}" for k, v in sorted(reasons.items())) or "none") + ".")
    a("")
    if over:
        a(f"**The exclusion rate is above {EXCLUSION_LIMIT:.0%} for {', '.join(short(c) for c in over)}. By §7 "
          "the study is redesigned, not patched: nothing below is a result.**")
        a("")
    a("## Verdicts")
    a("")
    a("| hypothesis | verdict |")
    a("|---|---|")
    a(f"| H1 speed at matched recall | {verdict(v1)} |")
    a(f"| H2 the advantage grows with dispersion | {verdict(v2['kept']) if v2['ratio'] is not None else 'not computable (no matching template at 1× or 500×)'} |")
    a(f"| H3 privilege, on R8 | {verdict(v3)} |")
    a(f"| H7 complete on R8, cold (threshold, no test) | {verdict(v7)} |")
    a(f"| H8 history makes a scan faster | {verdict(v8)} |")
    a("")
    a("## H1 · speed at matched recall")
    a("")
    a("A template matches when its recall of the manifest's 10 is not significantly below zhen default's (McNemar, "
      "paired by block and host). Every matching template must be significantly slower (Mann–Whitney U) with a "
      "higher median. Every test is in `tests.csv`.")
    a("")
    a("| arm | d | template | matches | zhen only / template only | median template / zhen (s) | δ | p | Holm threshold | outcome |")
    a("|---|---|---|---|---|---|---|---|---|---|")
    tix = {(r["arm"], r["d"], r["template"]): r for r in t1}
    for m in m1:
        t = tix.get((m["arm"], m["d"], m["template"]))
        a(f"| {m['arm']} | {m['d']}× | {short(m['template'])} | {'yes' if m['matches'] else 'no'} | "
          f"{m['zhen_only']} / {m['template_only']} | "
          + (f"{t['median_template']:.3f} / {t['median_zhen']:.3f} | {fmt(t['delta'], '+.2f')} | {t['p']:.3g} | "
             f"{t['threshold']:.3g} | {'**refutes**' if t['refutes'] else 'supports'} |" if t else "— | — | — | — | — |"))
    a("")
    a("## H2 · the advantage grows with dispersion (cold arm)")
    a("")
    a(f"A(d) = the fastest matching template's median time / zhen default's, with its {pct} interval.")
    a("")
    a("| d | fastest matching | A(d) | interval | matching templates |")
    a("|---|---|---|---|---|")
    for d in DISPERSIONS:
        p = per_d[d]
        a(f"| {d}× | {short(p['fastest']) if p['fastest'] else '—'} | {fmt(p['a'])} | "
          f"[{fmt(p['lo'])}, {fmt(p['hi'])}] | {', '.join(short(t) for t in p['matching']) or 'none'} |")
    a("")
    a(f"A(500×) / A(1×) = {fmt(v2['ratio'])} [{fmt(v2['lo'])}, {fmt(v2['hi'])}]. Refuted if the interval contains 1 "
      "or lies below it.")
    a("")
    a("## H3 · privilege, restated for macOS 27 (recall on R8)")
    a("")
    a("| arm | d | root only / user only | blocks | p | Holm threshold | outcome |")
    a("|---|---|---|---|---|---|---|")
    for r in r3:
        a(f"| {r['arm']} | {r['d']}× | {r['root_only']} / {r['user_only']} | {r['blocks']} | {r['p']:.3g} | "
          f"{r['threshold']:.3g} | {'**refutes**' if r['refutes'] else 'supports'} |")
    a("")
    a("Reported, not tested: root zhen's recall of all ten, and how often it finds r06 (tcp-only) and r08 (silent), "
      "visible to root only through the neighbour table that macOS 27 withholds from the unprivileged run.")
    a("")
    a("| arm | d | root: recall of 10 | r06 | r08 | user default: recall of 10 |")
    a("|---|---|---|---|---|---|")
    for arm in ARMS:
        for d in DISPERSIONS:
            c, u = C[(arm, d, ROOT)], C[(arm, d, DEFAULT)]
            if c["runs"]:
                a(f"| {arm} | {d}× | {c['recall10']:.3f} | {c['found_r06']:.2f} | {c['found_r08']:.2f} | "
                  f"{fmt(u.get('recall10'), '.3f')} |")
    a("")
    a("## H7 · complete on what it can reach (cold arm)")
    a("")
    a(f"P(all R8): the fraction of runs that found all eight, with its {pct} interval. Refuted below "
      f"{H7_THRESHOLD}. Phase 1 predicted the default's refutation at 50× and 500× (§3).")
    a("")
    a("| condition | d | runs | P(all R8) | interval | outcome |")
    a("|---|---|---|---|---|---|")
    for r in r7:
        a(f"| {short(r['condition'])} | {r['d']}× | {r['runs']} | {r['p_all_r8']:.3f} | [{fmt(r['lo'], '.3f')}, "
          f"{fmt(r['hi'], '.3f')}] | {'**refutes**' if r['refutes'] else 'supports'} |")
    a("")
    a("## H8 · history makes a scan faster (cold arm)")
    a("")
    a("| d | default only / first only (R8) | p | Holm threshold | median first / default (s) | δ | p | Holm threshold | outcome |")
    a("|---|---|---|---|---|---|---|---|---|")
    tim = {r["d"]: r for r in r8t}
    for r in r8r:
        t = tim.get(r["d"])
        out = r["refutes"] or (t and t["refutes"])
        a(f"| {r['d']}× | {r['default_only']} / {r['first_only']} | {r['p']:.3g} | {r['threshold']:.3g} | "
          + (f"{t['median_first']:.3f} / {t['median_default']:.3f} | {fmt(t['delta'], '+.2f')} | {t['p']:.3g} | "
             f"{t['threshold']:.3g} |" if t else "— | — | — | — |")
          + f" {'**refutes**' if out else 'supports'} |")
    a("")
    a("Phase 1 predicted H8's refutation at 1×–50× (§3).")
    a("")
    a("## Every condition, per cell")
    a("")
    for arm in ARMS:
        a(f"**{arm.capitalize()} arm.** Recall of 10 [interval] · recall on R8 · P(all R8) · precision · median time "
          "(IQR).")
        a("")
        a("| condition | " + " | ".join(f"{d}×" for d in DISPERSIONS) + " |")
        a("|---|" + "---|" * len(DISPERSIONS))
        for cid in CONDITIONS:
            cells = []
            for d in DISPERSIONS:
                c = C[(arm, d, cid)]
                cells.append("—" if not c["runs"] else
                             f"{c['recall10']:.2f} [{c['recall10_lo']:.2f}, {c['recall10_hi']:.2f}] · "
                             f"{c['recall_r8']:.2f} · {c['p_all_r8']:.2f} · {fmt(c['precision'])} · "
                             f"{c['median_wall']:.2f} s ({c['q1_wall']:.2f}–{c['q3_wall']:.2f}), n {c['runs']}")
            a(f"| {short(cid)} | " + " | ".join(cells) + " |")
        a("")
    a("`p2.zhen.learned` (study 1's mechanism in 0.8.1, the bridge at 500×) and `p2.zhen.product` (the binary as "
      "shipped, outside the nmap comparison) are descriptive.")
    a("")
    a(f"## Figures (`{fig_label}/`)")
    a("")
    a("1. `fig1_speed_recall_cold`: every condition's recall of 10 against its median time, per dispersion, cold arm "
      "(§3, H2: the central figure).")
    a("2. `fig2_speed_recall_warm`: the same, warm arm.")
    a("3. `fig3_advantage`: A(d) per dispersion with its interval.")
    a("")
    a("Every number above is in `cells.csv` (one row per arm × dispersion × condition) or `tests.csv` (one row per "
      "test).")
    (out_report / "REPORT.md").write_text("\n".join(L) + "\n")
    return ["REPORT.md", "cells.csv", "tests.csv"], figs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=Path, default=DATA, help="runs.ndjson to read (default: phase 2's)")
    ap.add_argument("--out", type=Path, help="report directory; figures go to its figures/ (default: v2/phase2/ "
                                             "and v2/figures/phase2/)")
    ap.add_argument("--check", action="store_true", help="regenerate into a temp dir and compare bytes")
    args = ap.parse_args(argv)
    data = args.data.resolve()
    pilot = "pilot" in data.parts
    report_dir = args.out.resolve() if args.out else V2 / "phase2"
    fig_dir = report_dir / "figures" if args.out else V2 / "figures" / "phase2"
    fig_label = fig_dir.relative_to(V2.parent) if fig_dir.is_relative_to(V2.parent) else fig_dir
    if not args.check:
        reps, figs = write(data, report_dir, fig_dir, pilot, fig_label)
        print(f"wrote {', '.join(reps)} to {report_dir}/ and {len(figs)} figure files to {fig_dir}/")
        return 0
    with tempfile.TemporaryDirectory() as t:
        tr, tf = Path(t) / "report", Path(t) / "figures"
        reps, figs = write(data, tr, tf, pilot, fig_label)
        bad = [n for n in reps if not (report_dir / n).exists() or not filecmp.cmp(tr / n, report_dir / n, shallow=False)]
        bad += [f"figures/{n}" for n in figs
                if not (fig_dir / n).exists() or not filecmp.cmp(tf / n, fig_dir / n, shallow=False)]
        for n in reps:
            print(f"{hashlib.sha256((tr / n).read_bytes()).hexdigest()}  {n}")
        for n in figs:
            print(f"{hashlib.sha256((tf / n).read_bytes()).hexdigest()}  figures/{n}")
    print("byte-identical" if not bad else "DIFFERS: " + ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
