#!/usr/bin/env python3
"""Phase 3's analysis: PROTOCOL-v2 §4 and §5, fixed in advance. R1 and R3 on the home network, then what §4 says
is reported. Final 2026-12-15, before phase 3's first block (§5); choices 2 and 4 confirmed by JC on 2026-12-11 (LEDGER).

    .venv/bin/python v2/analysis/phase3.py            # v2/data/home/phase3.ndjson → v2/phase3/, v2/figures/phase3/
    .venv/bin/python v2/analysis/phase3.py --check    # regenerates into a temp dir, compares bytes (S10's gate)
    .venv/bin/python v2/analysis/phase3.py --data v2/data/dryrun/home/phase3.ndjson --include-dry --out /tmp/p3
                                                      # the home dry run's records, which never enter the analysis

Environment: `v2/analysis/requirements.txt` (exact pins; numpy and matplotlib only), Python 3.12. The statistics
are phase 2's (`phase2.py`: exact McNemar, asymptotic Mann–Whitney U, Cliff's delta, Holm, bootstrap quantiles),
imported, not copied, so one paper uses one method (§5).

Phase 3 has no manifest. Every recall below is against the **pseudo-ground truth** (§4) or against the addresses
unprivileged zhen can reach, and says which. Where the protocol leaves a choice open, it is made here, before any
phase 3 data exists:

  1. Exclusions (§7). A run is excluded when: the harness recorded an exclusion (`nonzero_exit`, `timeout`,
     `unparseable`, `no_arp_from_scanner`); it carries any warning (`check_warning`: §7's check.py problem); it is
     zhen and its binary is not the frozen one (`binary_not_frozen`, sha256 from `frozen-binary-v2.json`); its
     block's repo was dirty (`repo_dirty`; not applied to dry-run blocks, which may be dirty by design, so that
     `--include-dry` still shows the rest); its capture is not `ok` (`capture_failed`); its capture could not be
     read back (`capture.senders` is null: `capture_unreadable`, a failed capture in §7's sense, since the
     pseudo-ground truth needs it); it is root zhen and its capture shows no ARP request from the scanner
     (`capture.scanner_arp_requests` 0 or missing: `no_arp_from_scanner`, read from the capture, never the
     artifact); or its block stopped (`block_stopped`: fewer run records than the block's `order`, whatever stopped
     it: the thermal pause, the window closing, the home address changing; every run of that block is excluded).
     The first reason in that order is the one recorded. Records with `dry_run` true are not phase 3 records and are
     ignored unless `--include-dry`. The exclusion rate is per condition, over the runs recorded; above 5% for any
     condition the report says the study is redesigned (§7), and nothing below it is read as a result.
  2. Pseudo-ground truth, per block = (the union of `parsed.found` over the block's **included** runs) ∪ (the union
     of `capture.senders` over the block's runs **not excluded for a capture reason**, `capture_failed` or
     `capture_unreadable`). A run excluded for any other reason (its tool failed, a warning, the wrong binary, no
     ARP from the scanner, its block stopped) still contributes what its capture saw: who sent on the wire does not
     depend on the tool's output. The scanner's own address (`home_block.scanner`) is removed from every run's finds
     and from the pseudo-ground truth (nmap lists the scanning host; `senders` already leaves it out). Addresses are
     opaque salted hashes throughout. A run's recall = |found ∩ pseudo-ground truth| / |pseudo-ground truth|; a
     block whose pseudo-ground truth is empty gives no recall and no pairs.
  3. R1 (H1 on real devices). Match: for each nmap condition, McNemar on paired per-address outcomes (found or not)
     between `p3.zhen.default` and that condition over the block's pseudo-ground truth, pooled over the blocks
     where both runs are included. Holm across the two nmap conditions at α (family R1-match). A condition is
     *below* when rejected AND zhen-only > nmap-only; otherwise it *matches* (Holm makes "below" harder to reach, so
     more conditions match: the side that makes R1 harder to keep, as in phase 2). Time: for each matching
     condition, Mann–Whitney U on `wall_clock_seconds`, every included run of each condition, warm and cold pooled
     (§4), not restricted to paired blocks. Holm across the matching conditions (family R1-time). Refuted if a
     matching condition's time is not significantly longer (rejected AND Cliff's delta > 0) or its median is lower.
     If no nmap condition matches, R1 is reported as not tested. Cold runs alone (one per block, index 0, so about
     a quarter of each condition's runs) are reported with medians and Cliff's delta, no p-value.
  4. R3 (H3 on real devices). §4's "the addresses unprivileged zhen can reach (those that answered any probe it
     sent, in any condition of the block)" is read as: per block, U = the addresses the included
     `p3.zhen.default` run found with `probe_reply` in their `discovered_via`, ∪ the addresses the included
     `p3.nmap.user.T4` run found (unprivileged nmap's finds are answers to probes: syn-ack, conn-refused). Then one
     exact McNemar, root vs default, on U, pooled over the blocks where both zhen runs are included; refuted if
     rejected at α AND root-only > default-only. Root zhen's finds through the neighbour table alone
     (`discovered_via` exactly `neighbor_table`) are reported by count only.
  5. Descriptive, no test: the share of blocks where `p3.zhen.default` found the whole pseudo-ground truth (H7's
     quantity, no threshold claimed); per condition and cache state (all, cold, warm): mean recall of the
     pseudo-ground truth, P(all of it), mean recall of U, median time with IQR; H2's quantity as one number, A =
     the fastest matching nmap condition's median time / zhen default's, warm and cold pooled; the covariates
     (Wi-Fi status and channel utilisation, thermal level, zone and UTC offset, NTP offset).
  6. Intervals: bootstrap over blocks, 10,000 resamples, percentile, seed 20261202, at the corrected level
     1 − 0.05/6 (§5), every interval in the report. Each condition runs once per block, so resampling its runs is
     resampling blocks. Recall denominators are named in every table header and every `cells.csv` column: "of
     pseudo-ground truth" or "of U (reachable unprivileged)". Precision is not reported: found ⊆ pseudo-ground truth
     by construction.
"""

from __future__ import annotations

import argparse
import csv
import filecmp
import hashlib
import io
import platform
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import phase2 as P2  # noqa: E402  (also sets the figure style and puts v2/harness on the path)

import matplotlib  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

R = P2.R
V2 = P2.V2
FROZEN = P2.FROZEN
SEED, RESAMPLES, ALPHA = P2.SEED, P2.RESAMPLES, P2.ALPHA
LEVEL = 1 - ALPHA
TESTED = P2.TESTED
EXCLUSION_LIMIT = P2.EXCLUSION_LIMIT
mcnemar, mann_whitney, cliffs_delta, holm, quantiles, boot_mean = (
    P2.mcnemar, P2.mann_whitney, P2.cliffs_delta, P2.holm, P2.quantiles, P2.boot_mean)
fmt, verdict, tidy, save = P2.fmt, P2.verdict, P2.tidy, P2.save

DATA = V2 / "data" / "home" / "phase3.ndjson"
DEFAULT, ROOT = "p3.zhen.default", "p3.zhen.root"
NMAP_ROOT, NMAP_USER = "p3.nmap.root.T5", "p3.nmap.user.T4"
NMAP = (NMAP_ROOT, NMAP_USER)
CONDITIONS = (DEFAULT, ROOT, NMAP_ROOT, NMAP_USER)
CACHES = ("all", "cold", "warm")
CAPTURE_REASONS = ("capture_failed", "capture_unreadable")
PGT = "pseudo-ground truth"
U_LABEL = "U (reachable unprivileged)"
MARK = {DEFAULT: ("o", "0.00", "0.00"), ROOT: ("D", "0.00", "0.00"),
        NMAP_ROOT: (">", "0.45", "0.45"), NMAP_USER: ("<", "0.45", "white")}


def short(cid):
    return cid[len("p3."):]


# ── Loading and exclusions (decision 1) ───────────────────────────────────────────────────────────────────

def exclusion_of(r, block, finished):
    """The §7 reason this run is excluded, or None. The first that applies, in the docstring's order."""
    if r.get("exclusion"):
        return r["exclusion"]
    if r.get("warnings"):
        return "check_warning"
    if r["condition"]["tool"] == "zhen" and r.get("binary_sha256") != FROZEN:
        return "binary_not_frozen"
    if (block.get("provenance") or {}).get("repo_dirty") and not block.get("dry_run"):
        return "repo_dirty"
    cap = r.get("capture") or {}
    if cap.get("status") != "ok":
        return "capture_failed"
    if cap.get("senders") is None:
        return "capture_unreadable"
    if r["condition"]["id"] == ROOT and not cap.get("scanner_arp_requests"):
        return "no_arp_from_scanner"
    if not finished:
        return "block_stopped"
    return None


def via(r, pred):
    """Addresses of the run's zhen hosts whose `discovered_via` satisfies pred (empty for nmap)."""
    out = set()
    for h in (r.get("parsed") or {}).get("hosts") or []:
        if pred(set(h.get("discovered_via") or [])):
            out |= set(h.get("addresses") or [])
    return out


def load(path, include_dry=False):
    """Blocks, every recorded run (with its exclusion), and each condition's exclusions."""
    problems, rows = [], []
    for n, r, probs in R.read(path):
        problems += [f"{path}:{n}: {p}" for p in probs]
        if r:
            rows.append(r)
    if problems:
        raise SystemExit("\n".join(problems))
    keep = (lambda r: True) if include_dry else (lambda r: not r.get("dry_run"))
    blocks = {r["block_id"]: r for r in rows if r["kind"] == "home_block" and keep(r)}
    recorded = defaultdict(list)
    for r in rows:
        if r["kind"] == "home_run" and r["block_id"] in blocks and keep(r):
            recorded[r["block_id"]].append(r)
    runs, excluded = [], defaultdict(list)
    for bid in sorted(blocks):
        b = blocks[bid]
        finished = len(recorded[bid]) >= len(b["order"])
        scanner = b.get("scanner")
        for r in sorted(recorded[bid], key=lambda x: x["index"]):
            cid = r["condition"]["id"]
            why = exclusion_of(r, b, finished)
            excluded[cid].append(why)
            cap = r.get("capture") or {}
            senders = cap.get("senders")
            runs.append({
                "block": bid, "cid": cid, "index": r["index"], "cache": r["cache_state"], "why": why,
                "wall": float(r["wall_clock_seconds"]),
                "found": frozenset(set((r.get("parsed") or {}).get("found") or []) - {scanner}),
                "probe": frozenset(via(r, lambda v: "probe_reply" in v) - {scanner}),
                "nt_only": frozenset(via(r, lambda v: v == {"neighbor_table"}) - {scanner}),
                "senders": None if senders is None else frozenset(set(senders) - {scanner}),
                "wifi": r.get("wifi") or {}, "thermal": r.get("thermal") or {},
            })
    return blocks, runs, excluded


# ── Pseudo-ground truth and U (decisions 2, 4) ────────────────────────────────────────────────────────────

def pseudo_truth(block_runs):
    """(pseudo-ground truth, the part of it only the capture saw) for one block's recorded runs."""
    finds = set().union(*[r["found"] for r in block_runs if r["why"] is None])
    wire = set().union(*[r["senders"] for r in block_runs
                         if r["why"] not in CAPTURE_REASONS and r["senders"] is not None])
    return frozenset(finds | wire), frozenset(wire - finds)


def reachable(included):
    """U for one block: default's probe answers ∪ unprivileged nmap's finds (included runs only)."""
    u = set()
    if DEFAULT in included:
        u |= included[DEFAULT]["probe"]
    if NMAP_USER in included:
        u |= included[NMAP_USER]["found"]
    return frozenset(u)


def by_block(runs):
    """block → {pgt, capture_only, u, runs: condition → included run}. Each included run gets its recalls."""
    grouped = defaultdict(list)
    for r in runs:
        grouped[r["block"]].append(r)
    out = {}
    for bid in sorted(grouped):
        rs = grouped[bid]
        pgt, cap_only = pseudo_truth(rs)
        inc = {r["cid"]: r for r in rs if r["why"] is None}
        u = reachable(inc)
        for r in inc.values():
            r["recall"] = len(r["found"] & pgt) / len(pgt) if pgt else None
            r["all"] = (pgt <= r["found"]) if pgt else None
            r["recall_u"] = len(r["found"] & u) / len(u) if u else None
        out[bid] = {"pgt": pgt, "capture_only": cap_only, "u": u, "runs": inc}
    return out


def discordant(B, a, b, over):
    """Pooled discordant pairs between conditions a and b on each block's `over` set ("pgt" or "u")."""
    only_a = only_b = paired = 0
    for bid in sorted(B):
        inc, hosts = B[bid]["runs"], B[bid][over]
        if a in inc and b in inc and hosts:
            fa, fb = inc[a]["found"] & hosts, inc[b]["found"] & hosts
            only_a += len(fa - fb)
            only_b += len(fb - fa)
            paired += 1
    return only_a, only_b, paired


def walls(B, cid, cache="all"):
    return [B[bid]["runs"][cid]["wall"] for bid in sorted(B)
            if cid in B[bid]["runs"] and cache in ("all", B[bid]["runs"][cid]["cache"])]


# ── The hypotheses (§4) ───────────────────────────────────────────────────────────────────────────────────

def r1(B):
    """Match per nmap condition, then time for each matching one. Rows for tests.csv, and the verdict."""
    match_rows = []
    for t in NMAP:
        z_only, t_only, paired = discordant(B, DEFAULT, t, "pgt")
        if paired:
            match_rows.append({"condition": t, "zhen_only": z_only, "nmap_only": t_only, "blocks": paired,
                               "p": mcnemar(z_only, t_only)})
    for row, (rej, thr) in zip(match_rows, holm([r["p"] for r in match_rows])):
        row["threshold"] = thr
        row["below"] = rej and row["zhen_only"] > row["nmap_only"]
        row["matches"] = not row["below"]
    time_rows = []
    for m in match_rows:
        if not m["matches"]:
            continue
        x, y = walls(B, m["condition"]), walls(B, DEFAULT)
        u, p = mann_whitney(x, y)
        if p is None:
            continue
        xc, yc = walls(B, m["condition"], "cold"), walls(B, DEFAULT, "cold")
        time_rows.append({"condition": m["condition"], "u": u, "p": p, "delta": cliffs_delta(x, y),
                          "median_nmap": float(np.median(x)), "median_zhen": float(np.median(y)),
                          "n_nmap": len(x), "n_zhen": len(y),
                          "cold_median_nmap": float(np.median(xc)) if xc else None,
                          "cold_median_zhen": float(np.median(yc)) if yc else None,
                          "cold_n_nmap": len(xc), "cold_n_zhen": len(yc), "cold_delta": cliffs_delta(xc, yc)})
    for row, (rej, thr) in zip(time_rows, holm([r["p"] for r in time_rows])):
        row["threshold"] = thr
        row["longer"] = rej and (row["delta"] or 0) > 0
        row["refutes"] = (not row["longer"]) or row["median_nmap"] < row["median_zhen"]
    return match_rows, time_rows, (None if not time_rows else not any(r["refutes"] for r in time_rows))


def r3(B):
    """Root vs default on U: one McNemar at α. Rows, verdict, and root's neighbour-table-only finds."""
    root_only, user_only, paired = discordant(B, ROOT, DEFAULT, "u")
    rows = []
    if paired:
        rows.append({"root_only": root_only, "user_only": user_only, "blocks": paired,
                     "u_total": sum(len(B[b]["u"]) for b in B if ROOT in B[b]["runs"] and DEFAULT in B[b]["runs"]),
                     "p": mcnemar(root_only, user_only)})
    for row, (rej, thr) in zip(rows, holm([r["p"] for r in rows])):
        row["threshold"] = thr
        row["refutes"] = rej and row["root_only"] > row["user_only"]
    nt = [(bid, B[bid]["runs"][ROOT]["nt_only"], B[bid]["u"]) for bid in sorted(B) if ROOT in B[bid]["runs"]]
    neighbour = {"root_runs": len(nt), "addresses": sum(len(s) for _, s, _ in nt),
                 "runs_with_any": sum(1 for _, s, _ in nt if s), "in_u": sum(len(s & u) for _, s, u in nt),
                 "per_run": [len(s) for _, s, _ in nt]}
    return rows, (None if not rows else not any(r["refutes"] for r in rows)), neighbour


# ── Descriptive (decision 5) ──────────────────────────────────────────────────────────────────────────────

def boot_median(values, rng):
    v = np.asarray(values, dtype=float)
    if not v.size:
        return None, None, None
    meds = np.median(v[rng.integers(0, v.size, size=(RESAMPLES, v.size))], axis=1)
    lo, hi = quantiles(meds)
    return float(np.median(v)), lo, hi


def describe(B, rng):
    out = {}
    for cid in CONDITIONS:
        for cache in CACHES:
            rs = [B[b]["runs"][cid] for b in sorted(B) if cid in B[b]["runs"]
                  and cache in ("all", B[b]["runs"][cid]["cache"])]
            if not rs:
                out[(cid, cache)] = {"runs": 0}
                continue
            rec = [r["recall"] for r in rs if r["recall"] is not None]
            alls = [r["all"] for r in rs if r["all"] is not None]
            ru = [r["recall_u"] for r in rs if r["recall_u"] is not None]
            w = [r["wall"] for r in rs]
            m, lo, hi = boot_mean(rec, rng)
            pa, plo, phi = boot_mean(alls, rng)
            med, mlo, mhi = boot_median(w, rng)
            out[(cid, cache)] = {
                "runs": len(rs), "recall_pgt": m, "recall_pgt_lo": lo, "recall_pgt_hi": hi,
                "p_all_pgt": pa, "p_all_pgt_lo": plo, "p_all_pgt_hi": phi,
                "recall_u": float(np.mean(ru)) if ru else None,
                "median_wall": med, "median_wall_lo": mlo, "median_wall_hi": mhi,
                "q1_wall": float(np.percentile(w, 25)), "q3_wall": float(np.percentile(w, 75)),
            }
    return out


def advantage(B, matching, rng):
    """H2's quantity, descriptive: fastest matching nmap median / zhen default's median, pooled, with interval."""
    def ratio(sel):
        def med(cid):
            v = [B[b]["runs"][cid]["wall"] for b in sel if cid in B[b]["runs"]]
            return float(np.median(v)) if v else None
        z = med(DEFAULT)
        cands = [(m, t) for m, t in ((med(t), t) for t in matching) if m is not None]
        if not z or not cands:
            return None, None
        m, t = min(cands)
        return m / z, t
    blocks = sorted(b for b in B if any(c in B[b]["runs"] for c in (DEFAULT, *matching)))
    a, fastest = ratio(blocks) if matching else (None, None)
    if a is None:
        return {"a": None, "fastest": None, "lo": None, "hi": None}
    reps = [v for v, _ in (ratio([blocks[i] for i in row])
                           for row in rng.integers(0, len(blocks), size=(RESAMPLES, len(blocks)))) if v is not None]
    lo, hi = quantiles(reps) if reps else (None, None)
    return {"a": a, "fastest": fastest, "lo": lo, "hi": hi}


# ── Figure ────────────────────────────────────────────────────────────────────────────────────────────────

def fig_speed_recall(C, out):
    """Every condition's mean recall of the pseudo-ground truth against its median time, warm and cold pooled."""
    fig, ax = plt.subplots(figsize=(3.4, 2.6))
    xs = []
    for cid in CONDITIONS:
        c = C[(cid, "all")]
        if not c["runs"] or c["recall_pgt"] is None:
            continue
        mk, col, face = MARK[cid]
        x, y = c["median_wall"], c["recall_pgt"]
        xs += [c["median_wall_lo"], c["median_wall_hi"]]
        ax.errorbar([x], [y], xerr=[[max(0.0, x - c["median_wall_lo"])], [max(0.0, c["median_wall_hi"] - x)]],
                    yerr=[[max(0.0, y - c["recall_pgt_lo"])], [max(0.0, c["recall_pgt_hi"] - y)]],
                    linestyle="none", marker=mk,
                    color=col, markerfacecolor=face, markeredgecolor=col, markeredgewidth=0.8, elinewidth=0.6,
                    capsize=0, markersize=5 if cid == DEFAULT else 4, label=short(cid))
    ax.set_xscale("log")
    if xs and min(xs) > 0:
        ax.set_xlim(min(xs) / 1.6, max(xs) * 1.6)
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlabel("time per scan, median (s, log)")
    ax.set_ylabel("recall of pseudo-ground truth, mean")
    tidy(ax)
    if ax.get_legend_handles_labels()[0]:
        ax.legend(loc="lower right")
    return save(fig, out, "fig1_speed_recall")


# ── Report ────────────────────────────────────────────────────────────────────────────────────────────────

def f4(x):
    return "" if x is None else f"{x:.4f}"


def write(data, out_report, out_fig, include_dry, fig_label):
    blocks, runs, excluded = load(data, include_dry)
    B = by_block(runs)
    C = describe(B, np.random.default_rng(SEED))
    m1, t1, v1 = r1(B)
    rows3, v3, neighbour = r3(B)
    matching = [m["condition"] for m in m1 if m["matches"]]
    adv = advantage(B, matching, np.random.default_rng(SEED + 1))
    dry = include_dry and any(b.get("dry_run") for b in blocks.values())

    rates = {cid: (sum(1 for w in excluded[cid] if w), len(excluded[cid])) for cid in CONDITIONS}
    over = sorted(cid for cid, (e, n) in rates.items() if n and e / n > EXCLUSION_LIMIT)
    reasons = Counter(w for cid in CONDITIONS for w in excluded[cid] if w)
    stopped = sorted(b for b in blocks if any(r["block"] == b and r["why"] == "block_stopped" for r in runs)
                     or not any(r["block"] == b for r in runs))

    figs = fig_speed_recall(C, out_fig)

    out_report.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    cols = ["runs", "recall_pgt", "recall_pgt_lo", "recall_pgt_hi", "p_all_pgt", "p_all_pgt_lo", "p_all_pgt_hi",
            "recall_u", "median_wall", "median_wall_lo", "median_wall_hi", "q1_wall", "q3_wall"]
    heads = ["runs", "recall_of_pseudo_ground_truth", "recall_of_pseudo_ground_truth_lo",
             "recall_of_pseudo_ground_truth_hi", "p_all_of_pseudo_ground_truth", "p_all_of_pseudo_ground_truth_lo",
             "p_all_of_pseudo_ground_truth_hi", "recall_of_u_reachable_unprivileged", "median_wall",
             "median_wall_lo", "median_wall_hi", "q1_wall", "q3_wall"]
    w.writerow(["condition", "cache"] + heads)
    for (cid, cache), c in C.items():
        w.writerow([cid, cache] + [("" if c.get(k) is None else (c[k] if k == "runs" else f"{c[k]:.4f}"))
                                   for k in cols])
    (out_report / "cells.csv").write_text(buf.getvalue())

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["hypothesis", "family", "denominator", "comparison", "a_only", "b_only", "blocks", "u", "delta",
                "median_a", "median_b", "n_a", "n_b", "p", "holm_threshold", "outcome"])
    for r in m1:
        w.writerow(["R1", "match", PGT, f"{DEFAULT} vs {r['condition']}", r["zhen_only"], r["nmap_only"],
                    r["blocks"], "", "", "", "", "", "", f"{r['p']:.6g}", f"{r['threshold']:.6g}",
                    "matches" if r["matches"] else "below"])
    for r in t1:
        w.writerow(["R1", "time", "", f"{r['condition']} vs {DEFAULT}", "", "", "", f"{r['u']:.1f}",
                    fmt(r["delta"], ".4f", ""), f"{r['median_nmap']:.4f}", f"{r['median_zhen']:.4f}", r["n_nmap"],
                    r["n_zhen"], f"{r['p']:.6g}", f"{r['threshold']:.6g}", "refutes" if r["refutes"] else "supports"])
    for r in rows3:
        w.writerow(["R3", "recall_u", U_LABEL, f"{ROOT} vs {DEFAULT}", r["root_only"], r["user_only"], r["blocks"],
                    "", "", "", "", "", "", f"{r['p']:.6g}", f"{r['threshold']:.6g}",
                    "refutes" if r["refutes"] else "supports"])
    (out_report / "tests.csv").write_text(buf.getvalue())

    data_sha = hashlib.sha256(data.read_bytes()).hexdigest()
    provs = [b.get("provenance") or {} for b in blocks.values()]
    commits = sorted({(p.get("repo_commit") or "?")[:7] for p in provs})
    nmap_v = sorted({" ".join(p.get("nmap_version") or []) for p in provs})
    pct = f"{LEVEL:.2%}"
    included = [r for r in runs if r["why"] is None]
    L = []
    a = L.append
    a("# Phase 3 report" + (" — includes dry-run records, never evidence" if dry else ""))
    a("")
    a(f"Generated by `v2/analysis/phase3.py` from `{data.relative_to(V2.parent) if data.is_relative_to(V2.parent) else data}`;"
      " do not edit by hand. The analysis is PROTOCOL-v2 §4 and §5, fixed in advance; its open choices are in the "
      "script's docstring. Every recall is of the **pseudo-ground truth** or of **U**, and says which.")
    if dry:
        a("")
        a("**These records include the home dry run's.** This report shows that the analysis runs; its verdicts are "
          "not results.")
    a("")
    a("## Data")
    a("")
    nights = sorted({b.get("night") for b in blocks.values()})
    a(f"- `{data.name}` sha256 `{data_sha}`: {len(blocks)} blocks recorded over {len(nights)} night{'' if len(nights) == 1 else 's'}, "
      f"{len(stopped)} stopped; {sum(n for _, n in rates.values())} runs recorded, {len(included)} included.")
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
    if stopped:
        a(f"Stopped blocks: {', '.join(f'`{b}`' for b in stopped)}.")
    a("")
    if over:
        a(f"**The exclusion rate is above {EXCLUSION_LIMIT:.0%} for {', '.join(short(c) for c in over)}. By §7 "
          "the study is redesigned, not patched: nothing below is a result.**")
        a("")
    a("## Pseudo-ground truth")
    a("")
    live = [b for b in sorted(B) if B[b]["runs"]]          # blocks with at least one included run
    sizes = [len(B[b]["pgt"]) for b in live]
    caponly = [len(B[b]["capture_only"]) for b in live]
    usz = [len(B[b]["u"]) for b in live]
    def spread(v):
        return "—" if not v else f"median {np.median(v):g} (range {min(v)}–{max(v)})"
    a("Per block: every included run's finds ∪ every address that sent on the wire in a run not excluded for a "
      "capture reason (docstring, decision 2). It can miss a device that nothing found and that sent nothing (§8).")
    a("")
    a(f"| per block ({len(live)} with an included run) | addresses |")
    a("|---|---|")
    a(f"| pseudo-ground truth | {spread(sizes)} |")
    a(f"| of which seen only on the wire | {spread(caponly)} |")
    a(f"| U (reachable unprivileged: default's probe answers ∪ unprivileged nmap's finds) | {spread(usz)} |")
    a("")
    a("## Verdicts")
    a("")
    a("| hypothesis | verdict |")
    a("|---|---|")
    a(f"| R1 speed at matched recall (of pseudo-ground truth) | "
      f"{verdict(v1) if m1 and matching else ('not tested (no nmap condition matches)' if m1 else verdict(None))} |")
    a(f"| R3 privilege, on U | {verdict(v3)} |")
    a("")
    a("## R1 · speed at matched recall")
    a("")
    a("An nmap condition matches when its recall of the pseudo-ground truth is not significantly below zhen "
      "default's (McNemar, paired by block and address, Holm over both conditions). Every matching condition must "
      "be significantly slower (Mann–Whitney U, warm and cold pooled) with a higher median.")
    a("")
    a("| condition | matches | zhen only / nmap only (of pseudo-ground truth) | blocks | p | Holm threshold | "
      "median nmap / zhen (s) | n nmap / zhen | δ | p | Holm threshold | outcome |")
    a("|---|---|---|---|---|---|---|---|---|---|---|---|")
    tix = {r["condition"]: r for r in t1}
    for m in m1:
        t = tix.get(m["condition"])
        a(f"| {short(m['condition'])} | {'yes' if m['matches'] else 'no'} | {m['zhen_only']} / {m['nmap_only']} | "
          f"{m['blocks']} | {m['p']:.3g} | {m['threshold']:.3g} | "
          + (f"{t['median_nmap']:.3f} / {t['median_zhen']:.3f} | {t['n_nmap']} / {t['n_zhen']} | "
             f"{fmt(t['delta'], '+.2f')} | {t['p']:.3g} | {t['threshold']:.3g} | "
             f"{'**refutes**' if t['refutes'] else 'supports'} |" if t else "— | — | — | — | — | — |"))
    a("")
    a("Cold runs alone (the first run of each block; descriptive, no test):")
    a("")
    a("| condition | median nmap / zhen, cold (s) | n nmap / zhen | δ |")
    a("|---|---|---|---|")
    for t in t1:
        a(f"| {short(t['condition'])} | {fmt(t['cold_median_nmap'], '.3f')} / {fmt(t['cold_median_zhen'], '.3f')} | "
          f"{t['cold_n_nmap']} / {t['cold_n_zhen']} | {fmt(t['cold_delta'], '+.2f')} |")
    a("")
    a("## R3 · privilege, on U")
    a("")
    a("U per block: the addresses that answered a probe unprivileged zhen could send: `p3.zhen.default`'s finds with "
      "`probe_reply`, and `p3.nmap.user.T4`'s finds (docstring, decision 4). Refuted if root zhen's recall of U is "
      "significantly higher (McNemar at α).")
    a("")
    a("| root only / default only (of U) | blocks | addresses in U, paired blocks | p | threshold | outcome |")
    a("|---|---|---|---|---|---|")
    for r in rows3:
        a(f"| {r['root_only']} / {r['user_only']} | {r['blocks']} | {r['u_total']} | {r['p']:.3g} | "
          f"{r['threshold']:.3g} | {'**refutes**' if r['refutes'] else 'supports'} |")
    a("")
    pr = neighbour["per_run"]
    a(f"Reported by count only: root zhen's finds through the neighbour table alone (`discovered_via` = "
      f"`neighbor_table`): {neighbour['addresses']} addresses over {neighbour['root_runs']} included root runs, "
      f"in {neighbour['runs_with_any']} of them (per run {spread(pr)}); {neighbour['in_u']} of them in U.")
    a("")
    a("## Every condition (descriptive)")
    a("")
    a(f"Recall of pseudo-ground truth, mean [{pct} interval] · P(all of pseudo-ground truth) [interval] · recall of "
      f"U, mean · median time [interval] (IQR).")
    a("")
    a("| condition | cache | runs | recall of pseudo-ground truth | P(all of pseudo-ground truth) | recall of U | "
      "median time (s) |")
    a("|---|---|---|---|---|---|---|")
    for cid in CONDITIONS:
        for cache in CACHES:
            c = C[(cid, cache)]
            if not c["runs"]:
                a(f"| {short(cid)} | {cache} | 0 | — | — | — | — |")
                continue
            a(f"| {short(cid)} | {cache} | {c['runs']} | {fmt(c['recall_pgt'])} [{fmt(c['recall_pgt_lo'])}, "
              f"{fmt(c['recall_pgt_hi'])}] | {fmt(c['p_all_pgt'])} [{fmt(c['p_all_pgt_lo'])}, "
              f"{fmt(c['p_all_pgt_hi'])}] | {fmt(c['recall_u'])} | {c['median_wall']:.3f} "
              f"[{c['median_wall_lo']:.3f}, {c['median_wall_hi']:.3f}] ({c['q1_wall']:.3f}–{c['q3_wall']:.3f}) |")
    a("")
    d = C[(DEFAULT, "all")]
    a(f"H7's quantity, no threshold claimed: `p3.zhen.default` found the whole pseudo-ground truth in "
      f"{fmt(d.get('p_all_pgt'), '.3f')} of its blocks [{fmt(d.get('p_all_pgt_lo'), '.3f')}, "
      f"{fmt(d.get('p_all_pgt_hi'), '.3f')}] (n {d['runs']}).")
    a("")
    a(f"H2's quantity, descriptive: A = fastest matching nmap condition's median time / zhen default's, warm and "
      f"cold pooled = {fmt(adv['a'])} [{fmt(adv['lo'])}, {fmt(adv['hi'])}]"
      + (f" ({short(adv['fastest'])})." if adv["fastest"] else " (no matching condition)."))
    a("")
    a("## Covariates (§4)")
    a("")
    a("| condition | Wi-Fi status (runs) | channel utilisation % (median, range) | thermal level (runs) |")
    a("|---|---|---|---|")
    for cid in CONDITIONS:
        rs = [r for r in included if r["cid"] == cid]
        st = Counter(str(r["wifi"].get("status")) for r in rs)
        cu = [float(r["wifi"]["channel_utilisation_percent"]) for r in rs
              if r["wifi"].get("status") == "ok" and r["wifi"].get("channel_utilisation_percent") is not None]
        th = Counter(str(r["thermal"].get("level")) for r in rs)
        a(f"| {short(cid)} | {', '.join(f'{k} {v}' for k, v in sorted(st.items())) or '—'} | "
          + (f"{np.median(cu):.1f} ({min(cu):.1f}–{max(cu):.1f})" if cu else "—")
          + f" | {', '.join(f'{k} {v}' for k, v in sorted(th.items())) or '—'} |")
    a("")
    zones = sorted({f"{p.get('zone')} {p.get('utc_offset')}" for p in provs})
    ntp = [abs(b["ntp_offset_seconds"]) for b in blocks.values() if isinstance(b.get("ntp_offset_seconds"), (int, float))]
    slots = Counter(b.get("slot") for b in blocks.values())
    a(f"Zone and UTC offset: {'; '.join(zones) or '—'}. Blocks per slot: "
      f"{', '.join(f'{k}: {v}' for k, v in sorted(slots.items(), key=lambda kv: str(kv[0]))) or '—'}. "
      f"NTP offset at block start, largest |offset|: {fmt(max(ntp) if ntp else None, '.3f')} s.")
    a("")
    a(f"## Figure (`{fig_label}/`)")
    a("")
    a("1. `fig1_speed_recall`: every condition's mean recall of the pseudo-ground truth against its median time, warm "
      f"and cold pooled, with {pct} intervals on both.")
    a("")
    a("Every number above is in `cells.csv` (one row per condition × cache state) or `tests.csv` (one row per test).")
    (out_report / "REPORT.md").write_text("\n".join(L) + "\n")
    return ["REPORT.md", "cells.csv", "tests.csv"], figs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=Path, default=DATA, help="phase3.ndjson to read (default: v2/data/home/)")
    ap.add_argument("--out", type=Path, help="report directory; figures go to its figures/ (default: v2/phase3/ "
                                             "and v2/figures/phase3/)")
    ap.add_argument("--include-dry", action="store_true", help="read dry-run records too (the home dry run)")
    ap.add_argument("--check", action="store_true", help="regenerate into a temp dir and compare bytes")
    args = ap.parse_args(argv)
    data = args.data.resolve()
    if not data.exists():
        raise SystemExit(f"no records at {data}")
    report_dir = args.out.resolve() if args.out else V2 / "phase3"
    fig_dir = report_dir / "figures" if args.out else V2 / "figures" / "phase3"
    fig_label = fig_dir.relative_to(V2.parent) if fig_dir.is_relative_to(V2.parent) else fig_dir
    if not args.check:
        reps, figs = write(data, report_dir, fig_dir, args.include_dry, fig_label)
        print(f"wrote {', '.join(reps)} to {report_dir}/ and {len(figs)} figure files to {fig_dir}/")
        return 0
    with tempfile.TemporaryDirectory() as t:
        tr, tf = Path(t) / "report", Path(t) / "figures"
        reps, figs = write(data, tr, tf, args.include_dry, fig_label)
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
