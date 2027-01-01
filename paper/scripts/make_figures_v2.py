#!/usr/bin/env python3
"""Every data figure of combined.tex, from the records of both studies.

    python3 -B paper/scripts/make_figures_v2.py [name ...]     # writes paper/figures/v2_*.pdf and .png
    python3 -B paper/scripts/make_figures_v2.py --ebook        # the same figures for the EPUB: larger type, panels
                                                               # stacked, in paper/ebook/figures/*.png

Reads data/runs.ndjson (study 1), v2/data/phase2/runs.ndjson, v2/data/home/phase3.ndjson, v2/phase*/cells.csv,
v2/phase2/REPORT.md, v2/data/testbed/d*.json and paper/data/explore_v2.json (made by explore_v2.py).
No number in a figure is typed by hand. Figures whose name starts with x_ are exploratory.
Widths are the page's own, so nothing is scaled in LaTeX. Colour: blue zhen, orange root nmap, violet user nmap;
identity is never carried by colour alone.
"""
import collections
import csv
import json
import re
import statistics as st
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[2]
V2, OUT = ROOT / "v2", ROOT / "paper" / "figures"
COL, FULL = 3.5, 7.16
DS = (1, 5, 50, 500)
BLUE, ORANGE, VIOLET, AQUA, RED = "#2a78d6", "#eb6834", "#4a3aa7", "#1baf7a", "#d03b3b"
INK, INK2, MUTED, GRID, PALE = "#0b0b0b", "#52514e", "#8a8a85", "#e4e4e0", "#f1f1ee"
BLUES = LinearSegmentedColormap.from_list("b", ["#f4f8fd", "#9ec5f4", "#2a78d6", "#0d366b"])
plt.rcParams.update({
    "pdf.fonttype": 42, "font.family": "sans-serif", "font.sans-serif": ["Carlito", "Helvetica", "DejaVu Sans"],
    "mathtext.fontset": "dejavusans", "font.size": 7.4, "axes.labelsize": 7.4, "axes.titlesize": 7.8,
    "xtick.labelsize": 6.9, "ytick.labelsize": 6.9, "legend.fontsize": 6.9, "axes.edgecolor": INK2,
    "axes.labelcolor": INK2, "text.color": INK, "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": .5,
    "xtick.major.width": .5, "ytick.major.width": .5, "xtick.major.size": 2.2, "ytick.major.size": 2.2,
    "xtick.minor.size": 1.2, "xtick.minor.width": .4, "legend.frameon": False, "figure.dpi": 220,
    "axes.titlelocation": "left", "axes.titlepad": 3.5, "legend.handletextpad": .4, "legend.borderaxespad": 0})


def bare(ax, keep=("bottom",), x=True):
    for s in ("top", "right", "left", "bottom"):
        ax.spines[s].set_visible(s in keep)
    if x:
        ax.grid(axis="x", color=GRID, lw=.5)
    ax.set_axisbelow(True)


EBOOK = "--ebook" in sys.argv
if EBOOK:
    OUT = ROOT / "paper" / "ebook" / "figures"
    _subplots = plt.subplots

    def _stacked(nrows=1, ncols=1, figsize=None, **k):
        """Side-by-side panels become a column one phone wide; every figure gains height for its larger type."""
        if nrows == 1 and ncols > 1:
            k["gridspec_kw"] = dict(hspace=.5)
            return _subplots(ncols, 1, figsize=(COL, figsize[1] * ncols * 1.12), **k)
        return _subplots(nrows, ncols, figsize=(COL, figsize[1] * 1.15), **k)
    plt.subplots = _stacked


def save(fig, name):
    if EBOOK:
        for t in fig.findobj(matplotlib.text.Text):
            t.set_fontsize(t.get_fontsize() * 1.2)
        fig.savefig(OUT / f"{name}.png", bbox_inches="tight", pad_inches=.04, dpi=400)
        plt.close(fig)
        print(" ", name)
        return
    fig.savefig(OUT / f"v2_{name}.pdf", bbox_inches="tight", pad_inches=.01)
    fig.savefig(OUT / f"v2_{name}.png", bbox_inches="tight", pad_inches=.03)
    plt.close(fig)
    print(" ", name)


def dot(c, m="o", ms=3.4, **k):
    return Line2D([], [], color=c, marker=m, ls="none", ms=ms, **k)


_c = {}
def explore():
    if "x" not in _c:
        _c["x"] = json.loads((ROOT / "paper/data/explore_v2.json").read_text())
    return _c["x"]


def phase2():
    if "p" not in _c:
        _c["p"] = [r for r in map(json.loads, open(V2 / "data/phase2/runs.ndjson", encoding="utf-8"))
                   if r.get("kind") == "run" and not r.get("exclusion")]
    return _c["p"]


def study1():
    if "1" not in _c:
        sys.path.insert(0, str(ROOT / "analysis"))
        import collection
        _c["1"] = (collection.admissible(collection.load(collection.DEFAULT_RUNS, collection.DEFAULT_SIDECAR)), collection)
    return _c["1"]


def manifest(d):
    return sorted(json.loads((V2 / f"data/testbed/d{d}.json").read_text())["responders"], key=lambda r: r["name"])


def cells(p):
    return list(csv.DictReader(open(V2 / f"phase{p}/cells.csv", newline="")))


def first(x, kind):
    return next((t for t, k in x["r10"] if k == kind), None)


def arp_lost(x):
    a = first(x, "arp_reply")
    return a is None or a - first(x, "arp_request") > 600


def pick(run):
    return next(x for x in explore() if x["c"] == "default" and x["b"] == f"p2-d500-run-{run}")


# ---------------------------------------------------------------------------------- one scan, responder by responder
def x_packets():
    fig, axes = plt.subplots(1, 2, figsize=(FULL, 2.3), sharey=True, gridspec_kw=dict(wspace=.04))
    names = {int(r["address"].rsplit(".", 1)[1]): r for r in manifest(500)}
    for ax, run, title in zip(axes, ("020", "025"), ("(a) A scan that finds all eight", "(b) A scan that misses r10")):
        x = pick(run)
        pk = collections.defaultdict(list)
        for t, k, a in x["all_packets"]:
            pk[a, k].append(t)
        ax.axvspan(x["elapsed"], 1385, color=PALE, lw=0)
        ax.axvline(x["elapsed"], color=INK, lw=1)
        for a, r in names.items():
            y = -int(r["name"][1:])
            q, p, e, o = (sorted(pk[a, k]) for k in ("arp_request", "arp_reply", "echo_request", "echo_reply"))
            ax.plot([q[0], p[0]], [y, y], color=VIOLET, lw=4.2, alpha=.4, solid_capstyle="butt", zorder=2)
            ax.scatter(q, [y] * len(q), marker="|", s=22, color=INK2, lw=.8, zorder=3)
            ax.scatter(p[:1], [y], marker="D", s=10, color=VIOLET, lw=0, zorder=4)
            if r["answers_icmp"]:
                late = o[0] > x["elapsed"]
                ax.plot([p[0], o[0]], [y, y], color=RED if late else BLUE, lw=4.2, alpha=.4, solid_capstyle="butt", zorder=2)
                ax.scatter(o[:1], [y], marker="o", s=17, facecolor="white" if late else BLUE, edgecolor=RED if late else BLUE, lw=1, zorder=5)
                if late:
                    ax.text(x["elapsed"] - 12, y + 1, f"{o[0] - x['elapsed']:.0f} ms late", color=RED, fontsize=6.9, ha="right", va="center")
            else:
                ax.text(p[0] + 18, y, "no echo reply, so not seen without root", fontsize=6.4, color=MUTED, va="center")
        empty = [t for (a, k), ts in pk.items() if k == "arp_request" and a not in names for t in ts]
        ax.scatter(empty, -11.3 + np.random.default_rng(2).uniform(-.33, .33, len(empty)), s=1.2, color=MUTED, lw=0)
        sent = len({a for (a, k) in pk if k == "arp_request" and a not in names})
        ax.text(max(empty) + 18, -11.3, f"{len(empty)} ARP requests for {sent} empty addresses", fontsize=6.4, color=MUTED, va="center")
        ax.text(x["elapsed"] + 10, -.35, f"ends {x['elapsed']:,.0f} ms", fontsize=6.9, weight="bold", va="center", ha="left" if x["elapsed"] < 1200 else "right",
                **({} if x["elapsed"] < 1200 else dict(position=(x["elapsed"] - 10, -.35))))
        ax.set_title(title, weight="bold")
        ax.set_xlim(-12, 1385)
        ax.set_ylim(-11.9, .1)
        ax.set_xlabel("ms since the first packet")
        ax.tick_params(axis="y", length=0)
        bare(ax)
    rs = sorted(names.values(), key=lambda r: r["name"])
    axes[0].set_yticks([-i for i in range(1, 11)] + [-11.3], [f"{r['name']}  {r['designed_rtt_ms']:g} ms" for r in rs] + ["the rest"])
    fig.legend(handles=[dot(INK2, "|", 5, mew=.9, label="ARP request"), dot(VIOLET, "D", 3.2, label="ARP reply"), dot(BLUE, "o", 4, label="echo reply"),
                        dot(RED, "o", 4, mfc="white", mew=1, label="echo reply after the scan ended")], loc="lower center", ncol=2 if EBOOK else 4, bbox_to_anchor=(.5, .92 if EBOOK else .955), columnspacing=1.4)
    save(fig, "x_packets")


# ------------------------------------------------------------------------------------ r10's conversation, hit and miss
def x_conversation():
    fig, axes = plt.subplots(2, 1, figsize=(COL, 2.75), sharex=True, gridspec_kw=dict(hspace=.42))
    for ax, run, title in zip(axes, ("020", "025"), ("(a) Found: ARP reply arrives", "(b) Missed: first ARP reply lost")):
        x = pick(run)
        ev = x["r10"]
        ax.plot([0, x["elapsed"]], [1, 1], color=BLUE, lw=4.5, solid_capstyle="butt", zorder=2)
        ax.plot([x["elapsed"], 1500], [1, 1], color=GRID, lw=4.5, solid_capstyle="butt", zorder=1)
        ax.plot([0, 1500], [0, 0], color=GRID, lw=4.5, solid_capstyle="butt", zorder=1)
        ax.text(x["elapsed"], 1.2, f"stops at {x['elapsed']:,.0f}", fontsize=6.9, ha="center", weight="bold")
        ar, ap = [t for t, k in ev if k == "arp_request"], [t for t, k in ev if k == "arp_reply"]
        er, ep = sorted({t for t, k in ev if k == "echo_request"}), sorted({t for t, k in ev if k == "echo_reply"})
        def req(t, c):
            ax.annotate("", (t, .06), (t, .94), arrowprops=dict(arrowstyle="-|>", color=c, lw=.9, mutation_scale=5, shrinkA=0, shrinkB=0))
        def rep(t, c):
            ax.annotate("", (t, .94), (t, .06), arrowprops=dict(arrowstyle="-|>", color=c, lw=.9, mutation_scale=5, shrinkA=0, shrinkB=0))
        for t in ar:
            req(t, VIOLET)
            if any(abs(p - t - 500) < 5 for p in ap):
                ax.plot([t, t + 500], [0, 0], color=VIOLET, lw=2.2, alpha=.45, solid_capstyle="butt", zorder=3)
            else:
                ax.plot([t, t + 500], [0, 0], color=VIOLET, lw=1, ls=(0, (2, 2)), zorder=3)
                ax.plot([t + 500], [.28], marker="x", color=RED, ms=5, mew=1.5, zorder=5)
                ax.text(t + 478, .28, "lost", color=RED, fontsize=6.9, ha="right", va="center")
        for t in ap:
            rep(t, VIOLET)
        t = er[0]
        req(t + 9, BLUE)
        ax.plot([t, t + 500], [0, 0], color=BLUE, lw=2.2, alpha=.6, solid_capstyle="butt", zorder=3)
        rep(ep[0], RED if ep[0] > x["elapsed"] else BLUE)
        ax.text(ar[0] + 18, .5, "ARP\nrequest", fontsize=6.9, va="center", linespacing=.95)
        ax.text(ap[0] - 14, .62, "ARP\nreply", fontsize=6.9, va="center", ha="right", linespacing=.95)
        ax.text(t + 26, .5, "echo\nrequest", fontsize=6.9, va="center", linespacing=.95)
        ax.text(ep[0] + 16, .5, f"echo reply\n{ep[0]:,.0f}", fontsize=6.9, va="center", color=RED if ep[0] > x["elapsed"] else INK, linespacing=.95)
        ax.set_title(title, weight="bold", pad=10)
        ax.set_ylim(-.15, 1.15)
        ax.set_yticks([0, 1], ["r10", "zhen"])
        ax.tick_params(axis="y", length=0)
        bare(ax, ())
        ax.set_xlim(-15, 1500)
    axes[1].set_xlabel("ms since the first packet")
    save(fig, "x_conversation")


# ----------------------------------------------------------------------------------------------- 30 runs, one by one
def x_runs():
    xs = sorted((x for x in explore() if x["c"] == "default" and x["d"] == 500), key=lambda x: (x["elapsed"], x["b"]))
    fig, ax = plt.subplots(figsize=(COL, 3.35))
    for i, x in enumerate(xs):
        c = RED if x["missed_r10"] else BLUE
        ax.plot([0, x["elapsed"]], [i, i], color=c, lw=2.3, alpha=.28, solid_capstyle="butt")
        ax.plot([x["elapsed"]] * 2, [i - .36, i + .36], color=c, lw=1.3)
        a, e = first(x, "arp_reply"), first(x, "echo_reply")
        if a is not None:
            ax.plot(a, i, marker="D", ms=2.7, color=VIOLET, mec="white", mew=.3, ls="none", zorder=4)
        if e is not None:
            late = e > x["elapsed"]
            ax.plot(e, i, marker="o", ms=3.3, mfc="white" if late else c, mec=c, mew=.9, ls="none", zorder=5)
        elif x["missed_r10"]:
            ax.text(x["elapsed"] + 25, i, "no ARP reply at all", fontsize=6.4, va="center", color=RED)
    miss = [i for i, x in enumerate(xs) if x["missed_r10"]]
    late = [i for i, x in enumerate(xs) if x["elapsed"] > 1400]
    ax.text(1720, np.mean(miss), f"{len(miss)} runs miss r10:\nits own wait ran out", fontsize=7.2, color=RED, va="center")
    n = miss[0]
    ax.text(1080, n / 2 - .5, f"{n} runs stop at about 1 s,\nas soon as everyone expected\nhas answered", fontsize=7.2, color=INK2, va="center")
    ax.text(1060, np.mean(late) + 1, f"{len(late)} runs read the tail late", fontsize=7.2, color=INK2, va="center",
            bbox=dict(fc="white", ec="none", pad=1, alpha=.8))
    ax.set_ylim(-.9, len(xs) + .1)
    ax.set_xlim(0, 2400)
    ax.set_yticks([])
    ax.set_ylabel("30 scans, by end time")
    ax.set_xlabel("ms since the scan began")
    bare(ax)
    ax.legend(handles=[dot(VIOLET, "D", 3.2, label="r10's ARP reply"), dot(BLUE, "o", 3.6, label="echo reply, heard"),
                       dot(RED, "o", 3.6, mfc="white", mew=.9, label="echo reply, too late"), dot(INK2, "|", 6, mew=1.3, label="scan ends")],
              loc="lower center", bbox_to_anchor=(.48, 1.0), ncol=2 if EBOOK else 4, columnspacing=.8, fontsize=6.6)
    save(fig, "x_runs")


# ------------------------------------------------------------------------------------------- all 360: reply v. scan end
def x_escape():
    xs = explore()
    fig, ax = plt.subplots(figsize=(COL, 2.75))
    lo, hi, nv = 940, 2290, 2420
    ax.fill_between([lo, hi], [lo, hi], lo, color=RED, alpha=.07, lw=0)
    ax.plot([lo, hi], [lo, hi], color=INK2, lw=.8)
    ax.axvspan(nv - 65, nv + 65, color=RED, alpha=.07, lw=0)
    rng = np.random.default_rng(1)
    for lost, miss, kw in ((False, False, dict(c="#9ec5f4", s=5, marker="o", lw=0, alpha=.8)),
                           (True, False, dict(c=BLUE, s=15, marker="o", edgecolor="white", lw=.4)),
                           (True, True, dict(c=RED, s=17, marker="X", edgecolor="white", lw=.4))):
        q = [x for x in xs if arp_lost(x) == lost and x["missed_r10"] == miss]
        ex = [first(x, "echo_reply") if first(x, "echo_reply") is not None else nv + rng.uniform(-38, 38) for x in q]
        ax.scatter(ex, [min(x["elapsed"], hi + 15) for x in q], zorder=3, **kw)
    n = collections.Counter((arp_lost(x), x["missed_r10"]) for x in xs)
    ax.text(1100, 1690, f"first ARP reply arrived:\n{n[False, False]} scans, {n[False, True]} missed", fontsize=7.2, color=INK2)
    ax.text(1100, 1900, f"ARP reply lost, still found: {n[True, False]}", fontsize=7.2, color=BLUE)
    ax.text(1690, 1100, f"ARP reply lost,\nr10 missed: {n[True, True]}", fontsize=7.2, color=RED)
    ax.set_xlim(lo, nv + 65)
    ax.set_ylim(lo, hi + 30)
    ax.set_xticks([1000, 1250, 1500, 1750, 2000, nv], ["1,000", "1,250", "1,500", "1,750", "2,000", "never"])
    ax.set_yticks([1000, 1250, 1500, 1750, 2000, 2250], ["1,000", "1,250", "1,500", "1,750", "2,000", "2,250"])
    ax.set_xlabel("r10's first echo reply on the wire (ms)")
    ax.set_ylabel("scan ends (ms)")
    bare(ax, ("bottom", "left"), x=False)
    save(fig, "x_escape")


# ------------------------------------------------------------------------------------------ the estimator, replayed
def x_tail():
    fig, axes = plt.subplots(1, 2, figsize=(FULL, 2.0), sharey=True, gridspec_kw=dict(wspace=.06))
    for ax, d in zip(axes, (50, 500)):
        xs = [x for x in explore() if x["c"] == "default" and x["d"] == d]
        for x in xs:
            t = [a for a, _ in x["replies"]]
            ax.step(t + [1900], x["replayed_tail"] + [x["replayed_tail"][-1]], where="post", color=BLUE, lw=.6, alpha=.22)
        early = [x for x in xs if x["tail"] < 300]
        for q, c, m in ((early, RED, "v"), ([x for x in xs if x["tail"] >= 300], INK, "^")):
            if q:
                # the value the run recorded, drawn at the reply after which the replay equals it
                ax.scatter([x["replies"][x["nearest"]][0] for x in q], [x["tail"] for x in q], marker=m, s=17, color=c, zorder=4, edgecolor="white", lw=.4)
        r = st.median(x["retransmit"] for x in xs)
        ax.set_title(f"({'a' if d == 50 else 'b'}) {d}×: resends every {r:.0f} ms", weight="bold")
        ax.axhline(2000, color=MUTED, lw=.6, ls=(0, (3, 2)))
        ax.axhline(250, color=MUTED, lw=.6, ls=(0, (3, 2)))
        ax.set_xlim(-30, 1700)
        ax.set_xlabel("ms since the scan began")
        bare(ax, ("bottom", "left"))
        if d == 50:
            ax.text(20, 2030, "ceiling, 2 s", fontsize=6.6, color=MUTED)
            ax.text(1690, 265, "floor, 250 ms", fontsize=6.6, color=MUTED, ha="right")
            ax.annotate("read after the 1,000 ms\nreplies: " + f"{len(xs)} of {len(xs)} runs,\nmedian {st.median(x['tail'] for x in xs):,.0f} ms", (990, 1960), (40 if EBOOK else 280, 1130), fontsize=7.2,
                        arrowprops=dict(arrowstyle="-", color=INK2, lw=.6))
        else:
            late = [x for x in xs if x["tail"] >= 300]
            ax.annotate(f"read before them: {len(early)} runs,\nmedian {st.median(x['tail'] for x in early):.0f} ms", (205, 290), (60 if EBOOK else 250, 640), fontsize=7.2, color=RED,
                        arrowprops=dict(arrowstyle="-", color=RED, lw=.6))
            ax.text(1030 if EBOOK else 1060, 1560 if EBOOK else 1620, f"read after: {len(late)} runs" if EBOOK else f"read after them: {len(late)} runs", fontsize=7.2)
    axes[0].set_ylim(0, 2200)
    axes[0].set_ylabel("tail estimate (ms)")
    axes[0].set_yticks([0, 500, 1000, 1500, 2000], ["0", "500", "1,000", "1,500", "2,000"])
    save(fig, "x_tail")


# ---------------------------------------------------------------------------------------------------- the testbed
def testbed():
    fig, ax = plt.subplots(figsize=(COL, 1.75))
    for row, d in enumerate(DS):
        m = manifest(d)
        y = 3 - row
        ax.plot([min(r["designed_rtt_ms"] for r in m), 500], [y, y], color=GRID, lw=5, solid_capstyle="round", zorder=1)
        groups = collections.defaultdict(list)
        for r in m:
            groups[r["designed_rtt_ms"]].append(r)
        for rtt, g in groups.items():
            k = len(g)
            for i, r in enumerate(g):
                dy = (i - (k - 1) / 2) * .2 if k <= 2 else (i // 2 - 2) * .17
                dx = 1 if k <= 2 else (.93, 1.075)[i % 2]
                ic = r["answers_icmp"]
                c = RED if r["loss_percent"] else BLUE
                ax.plot(rtt * dx, y + dy, marker="X" if r["loss_percent"] else "o", ms=4.4 if k <= 2 else 3.6, mfc=c if ic else "white", mec=c if ic else MUTED,
                        mew=.8 if not ic else 0, ls="none", zorder=3 + (r["loss_percent"] > 0))
            if rtt != 500:
                ax.text(rtt * ({230.2: .95, 329.6: 1.06, 100: .95}.get(rtt, 1) if EBOOK and d == 5 else 1), y - .36, f"{rtt:.3g}", fontsize=6.2, ha="center", va="center", color=INK2)
    ax.set_xscale("log")
    ax.set_xlim(.75, 760)
    ax.set_ylim(-.55, 3.5)
    ax.set_xticks([1, 10, 100, 500], ["1 ms", "10 ms", "100 ms", "500 ms"])
    ax.set_yticks([3, 2, 1, 0], [f"{d}×" for d in DS])
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("designed round-trip time (log scale)")
    bare(ax)
    ax.legend(handles=[dot(BLUE, label="answers ICMP"), dot(MUTED, mfc="white", mew=.8, label="TCP or ARP only"),
                       dot(RED, "X", 4.2, label="r10: also loses 15%")], loc="lower center", bbox_to_anchor=(.45, 1.0), ncol=3, columnspacing=1)
    save(fig, "testbed")


# ------------------------------------------------------------------------------------------------- every cold run
CONDS = (("p2.zhen.default", "zhen, default", BLUE), ("p2.zhen.first", "zhen, first scan", BLUE), ("p2.zhen.root", "zhen, root", BLUE),
         ("p2.nmap.root.T5", "nmap -T5, root", ORANGE), ("p2.nmap.root.T4", "nmap -T4, root", ORANGE), ("p2.nmap.root.T3", "nmap -T3, root", ORANGE),
         ("p2.nmap.root.T2", "nmap -T2, root", ORANGE), ("p2.nmap.user.T5", "nmap -T5, user", VIOLET), ("p2.nmap.user.T4", "nmap -T4, user", VIOLET),
         ("p2.nmap.user.T3", "nmap -T3, user", VIOLET), ("p2.nmap.user.T2", "nmap -T2, user", VIOLET))


def cold(ds=DS, name="cold"):
    runs = collections.defaultdict(list)
    for r in phase2():
        if r["flush_policy"] == "run":
            runs[r["dispersion"], r["condition"]["id"]].append(
                (r["wall_clock_seconds"], len(set(r["parsed"]["addresses"]) & set(r["manifest_addresses"]))))
    fig, axes = plt.subplots(1, len(ds), figsize=(FULL, 2.6), sharey=True, gridspec_kw=dict(wspace=.07))
    rng = np.random.default_rng(7)
    for ax, d in zip(axes, ds):
        for i, (cid, _, c) in enumerate(CONDS):
            q = runs[d, cid]
            y = -i - (i > 2) * .4 - (i > 6) * .4
            hit = st.mean(f for _, f in q)
            ax.axhline(y, color=GRID, lw=.5, zorder=0)
            ax.scatter([w for w, _ in q], y + rng.uniform(-.24, .24, len(q)), s=5.5, color=c, alpha=.5, lw=0, zorder=2)
            m = st.median(w for w, _ in q)
            ax.plot([m, m], [y - .38, y + .38], color=INK, lw=1, zorder=3)
            ax.text(1.0, y, f"{hit:.1f}", transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=7.2,
                    weight="bold" if hit > 7.5 else "normal", color=INK if hit > 7.5 else MUTED)
        ax.set_xscale("log")
        ax.set_xlim(.6, 4e4)
        ax.set_xticks([1, 10, 100, 1000], ["1 s", "10 s", "100 s", "1,000 s"])
        ax.set_title(f"{d}×", weight="bold")
        ax.text(1.0, 1.015, "found", transform=ax.transAxes, ha="right", fontsize=6.9, color=INK2)
        bare(ax)
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks([-i - (i > 2) * .4 - (i > 6) * .4 for i in range(len(CONDS))], [l for _, l, _ in CONDS])
    axes[0].set_ylim(-11.5, .65)
    fig.supxlabel("time per scan (log scale)", fontsize=7.4, color=INK2, y=.045 if EBOOK else -.035)
    save(fig, name)


# ------------------------------------------------------------------------------------------ who finds whom, cold
def grid():
    sel = [(c, l) for c, l, _ in CONDS if c in ("p2.zhen.default", "p2.zhen.first", "p2.zhen.root", "p2.nmap.root.T5", "p2.nmap.user.T4")]
    hit, n = collections.Counter(), collections.Counter()
    for r in phase2():
        if r["flush_policy"] == "run":
            k = r["dispersion"], r["condition"]["id"]
            n[k] += 1
            for a in set(r["parsed"]["addresses"]):
                hit[k, a] += 1
    fig, axes = plt.subplots(1, 4, figsize=(FULL, 1.28), sharey=True, gridspec_kw=dict(wspace=.05))
    for ax, d in zip(axes, DS):
        m = manifest(d)
        z = np.array([[hit[(d, c), r["address"]] / n[d, c] for r in m] for c, _ in sel])
        ax.pcolormesh(np.arange(z.shape[1] + 1) - .5, np.arange(z.shape[0] + 1) - .5, z, cmap=BLUES, vmin=0, vmax=1, edgecolors="white", linewidth=1.5)
        ax.set_ylim(z.shape[0] - .5, -.5)
        for i in range(z.shape[0]):
            for j in range(z.shape[1]):
                if 0 < z[i, j] < 1:
                    ax.text(j, i, f"{round(z[i, j] * 100)}", ha="center", va="center", fontsize=6.3, color="white" if z[i, j] > .5 else INK)
        ax.tick_params(which="both", length=0)
        ax.set_xticks(range(10), [str(int(r["name"][1:])) for r in m])
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(f"{d}×", weight="bold")
    axes[0].set_yticks(range(len(sel)), [l for _, l in sel])
    fig.supxlabel("responder, r01 to r10", fontsize=7.4, color=INK2, y=.05 if EBOOK else -.13)
    save(fig, "grid")


# --------------------------------------------------------------------------------------------- H2, the advantage
def advantage():
    rows = re.findall(r"^\| (\d+)× \| (\S+) \| ([\d.]+) \| \[([\d.]+), ([\d.]+)\]", (V2 / "phase2/REPORT.md").read_text(), re.M)
    assert len(rows) == 4
    med = {(int(c["dispersion"]), c["condition"]): float(c["median_wall"]) for c in cells(2) if c["arm"] == "cold"}
    fig, ax = plt.subplots(figsize=(COL, 1.45))
    ax.axvline(1, color=INK2, lw=.8)
    for i, (d, tpl, a, lo, hi) in enumerate(rows):
        y = 3 - i
        ax.plot([float(lo), float(hi)], [y, y], color="#9ec5f4", lw=5, solid_capstyle="round")
        ax.plot(float(a), y, "o", color=BLUE, ms=5.5, mec="white", mew=.7)
        ax.text(float(a), y + .32, f"{float(a):.1f}×", ha="center", fontsize=7.2, weight="bold")
        ax.text(1.0, y, f"{med[int(d), 'p2.zhen.default']:.2f} s against {med[int(d), 'p2.' + tpl]:.2f} s", transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=6.9, color=INK2)
    ax.text(1.06, -.62, "equal", fontsize=6.6, color=MUTED, va="center")
    ax.set_yticks([3, 2, 1, 0], [f"{d}×" for d, *_ in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-.8, 3.65)
    ax.set_xlim(.8, 9.9)
    ax.set_xticks([1, 2, 4, 6, 8])
    ax.set_xlabel("nmap's time divided by zhen's")
    bare(ax)
    save(fig, "advantage")


# ------------------------------------------------------------------------------------------------- calibration
def calibration():
    c = {(int(r["dispersion"]), r["reach"], r["history"]): r for r in cells(1)}
    reach = (("learned", "study 1's\nlearned tail"), ("fixed0.5s", "0.5 s"), ("fixed1s", "1 s"), ("fixed1.5s", "1.5 s"), ("fixed2s", "2 s"), ("fixed3s", "3 s"))
    z = np.array([[(float(c[d, k, "empty"]["mean_found"]) + float(c[d, k, "primed"]["mean_found"])) / 2 for k, _ in reach] for d in DS])
    a = np.array([[(float(c[d, k, "empty"]["all_reachable"]) + float(c[d, k, "primed"]["all_reachable"])) / 2 for k, _ in reach] for d in DS])
    assert all(int(c[d, k, h]["runs"]) == int(c[d, k, "empty"]["runs"]) for d in DS for k, _ in reach for h in ("empty", "primed"))
    fig, ax = plt.subplots(figsize=(COL, 1.62))
    ax.pcolormesh(np.arange(z.shape[1] + 1) - .5, np.arange(z.shape[0] + 1) - .5, z, cmap=BLUES, vmin=0, vmax=8, edgecolors="white", linewidth=1.5)
    ax.set_ylim(z.shape[0] - .5, -.5)
    for i in range(4):
        for j in range(len(reach)):
            w = "white" if z[i, j] > 4.6 else INK
            ax.text(j, i - .13, f"{z[i, j]:.1f}", ha="center", va="center", fontsize=8.2, weight="bold", color=w)
            ax.text(j, i + .27, f"{a[i, j]:.0%} full", ha="center", va="center", fontsize=6.2, color=w)
    ax.tick_params(which="both", length=0)
    ax.xaxis.tick_top()
    ax.set_xticks(range(len(reach)), [l for _, l in reach])
    ax.set_yticks(range(4), [f"{d}×" for d in DS])
    for s in ax.spines.values():
        s.set_visible(False)
    save(fig, "calibration")


# ------------------------------------------------------------------------------------------------------ study 1
S1 = (("ns.fixed.timeout", "zhen, fixed 50 ms", BLUE), ("ns.disc.unpriv", "zhen, default", BLUE), ("ns.budget.shared", "zhen, shared wait", BLUE),
      ("nmap.sn.priv.T5", "nmap -T5, root", ORANGE), ("nmap.sn.priv.T4", "nmap -T4, root", ORANGE), ("nmap.sn.priv.T3", "nmap -T3, root", ORANGE),
      ("nmap.sn.priv.T2", "nmap -T2, root", ORANGE), ("nmap.sn.unpriv.T5", "nmap -T5, user", VIOLET), ("nmap.sn.unpriv.T4", "nmap -T4, user", VIOLET),
      ("nmap.sn.unpriv.T3", "nmap -T3, user", VIOLET), ("nmap.sn.unpriv.T2", "nmap -T2, user", VIOLET))


def s1_runs():
    runs, _ = study1()
    fig, ax = plt.subplots(figsize=(COL, 2.75))
    rng = np.random.default_rng(3)
    for i, (cid, _, c) in enumerate(S1):
        y = -i - (i > 2) * .4 - (i > 6) * .4
        ax.axhline(y, color=GRID, lw=.5, zorder=0)
        for state, x, dy in (("warm", .88, .17), ("cold", 1.0, -.2)):
            q = [r for r in runs if r.condition_id == cid and r.cache_state == state]
            w = [r.wall_clock for r in q]
            if state == "warm":
                ax.scatter(w, y + dy + rng.uniform(-.14, .14, len(w)), s=3, color=c, alpha=.35, lw=0, zorder=2)
            else:
                ax.scatter(w, y + dy + rng.uniform(-.08, .08, len(w)), s=8, facecolor="white", edgecolor=c, lw=.7, zorder=3)
            rec = st.median(len(r.found & r.truth) / len(r.truth) for r in q)
            ax.text(x, y, f"{rec:.2f}", transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=7.2,
                    weight="bold" if rec > .99 else "normal", color=INK if rec > .99 else (RED if c == BLUE else MUTED))
    ax.set_xscale("log")
    ax.set_xlim(.22, 9e4)
    ax.set_xticks([1, 10, 100, 1000], ["1 s", "10 s", "100 s", "1,000 s"])
    ax.set_yticks([-i - (i > 2) * .4 - (i > 6) * .4 for i in range(len(S1))], [l for _, l, _ in S1])
    ax.set_ylim(-11.5, .6)
    ax.tick_params(axis="y", length=0)
    ax.text(.88, 1.01, "warm", transform=ax.transAxes, ha="right", fontsize=6.9, color=INK2)
    ax.text(1.0, 1.01, "cold", transform=ax.transAxes, ha="right", fontsize=6.9, color=INK2)
    ax.text(.94, 1.055, "median recall", transform=ax.transAxes, ha="center", fontsize=6.9, color=INK2)
    ax.set_xlabel("time per scan (log scale)")
    bare(ax)
    ax.legend(handles=[dot(INK2, "o", 2.4, label="warm run"), dot(INK2, "o", 3.4, mfc="white", mew=.7, label="cold run")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, columnspacing=.9)
    save(fig, "s1_runs")


def s1_window():
    runs, _ = study1()
    rows = [(c, l) for c, l, _ in S1[:3]]
    fig, ax = plt.subplots(figsize=(COL, 1.45))
    for i, (cid, _) in enumerate(rows):
        v = st.median(r.elapsed for r in S1ROWS(runs, cid))
        ax.barh(-i, v, height=.5, color=BLUE, lw=0, zorder=2)
        ax.text(v - 10, -i, f"{v:,.0f} ms" if EBOOK else f"stops at {v:,.0f} ms", va="center", ha="right", fontsize=7.2, zorder=4, color="white", weight="bold")
    slow = st.median(r.slow for r in S1ROWS(runs, rows[1][0]))
    ax.plot([slow, slow], [-2.45, .62], color=RED, lw=1.2, ls=(0, (3, 1.6)), zorder=3)
    ax.text(slow, .78, f"one round trip to the slowest pair: {slow:.0f} ms", fontsize=7.2, color=RED, ha="center")
    ax.set_yticks([0, -1, -2], [l for _, l in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-2.5, 1.05)
    ax.set_xlim(0, 1250)
    ax.set_xticks([0, 250, 500, 750, 1000, 1250], ["0", "250", "500", "750", "1,000", "1,250"])
    ax.set_xlabel("ms since the sweep began, cold")
    bare(ax)
    save(fig, "s1_window")


def S1ROWS(runs, cid):
    """The cold runs of one condition: how long discovery lasted, and the slowest pair's calibrated round trip."""
    Row = collections.namedtuple("Row", "elapsed slow")
    slow = max(json.loads((ROOT / "testbed/manifest.json").read_text())["responders"], key=lambda r: r["achieved"]["p50"])["achieved"]["p50"]
    return [Row(r.raw["parse"]["discovery"]["elapsed_millis"], slow) for r in runs if r.condition_id == cid and r.cache_state == "cold"]


# --------------------------------------------------------------------------------------------------------- home
def home():
    rs = [r for r in map(json.loads, open(V2 / "data/home/phase3.ndjson", encoding="utf-8")) if r["kind"] == "home_run" and not r["exclusion"]]
    rec = {c["condition"]: c for c in cells(3) if c["cache"] == "all"}
    conds = (("p3.zhen.default", "zhen, default", BLUE), ("p3.zhen.root", "zhen, root", BLUE), ("p3.nmap.root.T5", "nmap -T5, root", ORANGE), ("p3.nmap.user.T4", "nmap -T4, user", VIOLET))
    fig, ax = plt.subplots(figsize=(COL, 1.35))
    rng = np.random.default_rng(5)
    for i, (cid, _, c) in enumerate(conds):
        w = [r["wall_clock_seconds"] for r in rs if r["condition"]["id"] == cid]
        assert len(w) == int(rec[cid]["runs"])
        ax.axhline(-i, color=GRID, lw=.5, zorder=0)
        ax.scatter(w, -i + rng.uniform(-.25, .25, len(w)), s=8, color=c, alpha=.55, lw=0, zorder=2)
        m = st.median(w)
        ax.plot([m, m], [-i - .36, -i + .36], color=INK, lw=1, zorder=3)
        ax.text(1.0, -i, f"{float(rec[cid]['recall_of_pseudo_ground_truth']):.2f}", transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=7.4, weight="bold")
        ax.text(.86, -i, f"{m:.2f} s", transform=ax.get_yaxis_transform(), fontsize=7.2, ha="right", va="center")
    ax.text(.86, 1.0, "median", transform=ax.transAxes, ha="right", fontsize=6.9, color=INK2)
    ax.text(1.0, 1.0, "recall", transform=ax.transAxes, ha="right", fontsize=6.9, color=INK2)
    ax.set_xscale("log")
    ax.set_xlim(.37, 900)
    ax.set_xticks([1, 10, 100], ["1 s", "10 s", "100 s"])
    ax.set_yticks([0, -1, -2, -3], [l for _, l, _ in conds])
    ax.set_ylim(-3.5, .5)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("time per scan (log scale)")
    bare(ax)
    save(fig, "home")


ALL = (x_packets, x_conversation, x_runs, x_escape, x_tail, testbed, cold, grid, advantage, calibration, s1_runs, s1_window, home)
if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    for f in ALL:
        if names and f.__name__ not in names:
            continue
        if EBOOK and f is cold:
            cold((1, 5), "cold_a")
            cold((50, 500), "cold_b")
        else:
            f()
