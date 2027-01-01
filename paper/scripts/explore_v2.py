#!/usr/bin/env python3
"""EXPLORATORY. Why study 2's cold scans ended when they did. No test, no verdict.

    python3 paper/scripts/explore_v2.py [--captures DIR]     # a few seconds; needs tcpdump
    python3 paper/scripts/explore_v2.py --print              # reprints the numbers from the derived file

Done after the pre-specified analysis, over the 360 cold runs of unprivileged zhen (three conditions, four
spreads, 30 blocks). For each run it
  1. checks the packet capture's SHA-256 against runs.ndjson;
  2. reads from it when r10's ARP and echo packets crossed the wire;
  3. replays zhen 0.8.1's estimator (RTTEstimator.swift at b6636fa) over the round trips of first
     transmissions, in order of arrival, and asks after which reply it equals the tail the run recorded;
  4. reads r10's own past cold contacts from the history the run was given.
Testbed captures live outside git (../zhen-study2-raw/captures/phase2 beside InfinityCastle). The derived
file, paper/data/explore_v2.json, holds times and testbed addresses only: no MAC address, no home data.
"""
import argparse
import collections
import concurrent.futures as cf
import hashlib
import json
import statistics as st
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P2 = ROOT / "v2" / "data" / "phase2"
OUT = ROOT / "paper" / "data" / "explore_v2.json"
CONDS = {"p2.zhen.default": "default", "p2.zhen.first": "first", "p2.zhen.product": "product"}
NET, R10 = "192.168.64.", "192.168.64.11"
FULL = {("default", "p2-d500-run-020"), ("default", "p2-d500-run-025")}     # every packet kept, for the timeline


def replay(samples):
    """The tail after each reply: clamp(srtt + 4 rttvar, 250 ms, 2 s)."""
    s = v = None
    out = []
    for r in samples:
        if s is None:
            s, v = r, r / 2
        else:
            e = r - s
            v += 0.25 * (abs(e) - v)
            s += 0.125 * e
        out.append(min(max(s + 4 * v, 250.0), 2000.0))
    return out


def packets(path, flt=()):
    """(ms since the capture's first packet, kind, last octet of the address being looked for)"""
    lines = subprocess.run(["tcpdump", "-n", "-tt", "-r", str(path), *flt], capture_output=True, text=True).stdout.splitlines()
    first = subprocess.run(["tcpdump", "-n", "-tt", "-c", "1", "-r", str(path)], capture_output=True, text=True).stdout.split()
    t0, ev = float(first[0]), []
    for l in lines:
        w = l.split()
        t = round((float(w[0]) - t0) * 1000, 1)
        if "who-has" in l:
            a, k = w[w.index("who-has") + 1], "arp_request"
        elif "Reply" in w and "is-at" in l:
            a, k = w[w.index("Reply") + 1], "arp_reply"
        elif "echo request" in l:
            a, k = w[w.index(">") + 1].rstrip(":"), "echo_request"
        elif "echo reply" in l:
            a, k = w[w.index(">") - 1], "echo_reply"
        else:
            continue
        a = a.rstrip(",")
        if a.startswith(NET):
            ev.append((t, k, int(a.rsplit(".", 1)[1])))
    return ev


def one(job):
    r, caps = job
    b, c = r["block_id"], CONDS[r["condition"]["id"]]
    raw = json.loads((P2 / "raw" / b / Path(r["parsed"]["artifact_path"]).name).read_text())
    D = r["parsed"]["discovery"]
    obs = sorted((h["found_after_millis"], h["rtt"]["millis"]) for h in raw["devices"]
                 if (h.get("rtt") or {}).get("samples") == 1 and h.get("found_after_millis") is not None)
    tails = replay([o[1] for o in obs])
    pick = min(range(len(tails)), key=lambda i: abs(tails[i] - D["tail_budget_millis"])) if tails else None
    hist = []
    if r["history"]["lines_before"]:
        for l in (P2 / "stores" / b / Path(r["history"]["store"]).name).read_text().splitlines()[:r["history"]["lines_before"]]:
            j = json.loads(l)
            if j["type"] == "first_contact" and j["first_contact"]["key"].split("@")[-1] == R10:
                hist = [q["millis"] for q in j["first_contact"]["first_contact_samples"] if q["cold"]]
    f = caps / b / Path(r["capture"]["path"]).name
    ok = hashlib.sha256(f.read_bytes()).hexdigest() == r["capture"]["sha256"]
    ev = [(t, k) for t, k, _ in packets(f, ("host", R10))]
    out = dict(c=c, d=r["dispersion"], b=b, missed_r10=R10 not in r["parsed"]["addresses"], sha_ok=ok,
               elapsed=round(D["elapsed_millis"], 1), tail=round(D["tail_budget_millis"], 2),
               retransmit=round(D["retransmit_budget_millis"], 2),
               replies=[(round(a, 1), round(x, 3)) for a, x in obs], replayed_tail=[round(x, 2) for x in tails],
               nearest=pick, nearest_error=None if pick is None else round(abs(tails[pick] - D["tail_budget_millis"]), 2),
               r10_history=[round(x, 1) for x in hist], r10=ev)
    if (c, b) in FULL:
        out["all_packets"] = packets(f)
    return out


def first(x, kind):
    return next((t for t, k in x["r10"] if k == kind), None)


def arp_lost(x):
    """r10's first ARP reply takes 500 ms. Later than 600 ms, or never: the first one was lost."""
    a, q = first(x, "arp_reply"), first(x, "arp_request")
    return a is None or a - q > 600


def report(rs):
    print(len(rs), "cold runs; captures matching their recorded SHA-256:", sum(x["sha_ok"] for x in rs))
    print("first ARP reply lost x r10 missed:", dict(collections.Counter((arp_lost(x), x["missed_r10"]) for x in rs)))
    for c in ("default", "first", "product"):
        for d in (1, 5, 50, 500):
            q = [x for x in rs if x["c"] == c and x["d"] == d]
            e = [x["nearest_error"] for x in q]
            last = [x["replies"][x["nearest"]][0] for x in q if x["nearest_error"] < .5]
            print(f"{c:8}{d:4}x n={len(q)} replay within 0.5 ms {sum(i < .5 for i in e)}, 5 ms {sum(i < 5 for i in e)}, worst {max(e):.1f};"
                  f" tail {st.median(x['tail'] for x in q):.0f} elapsed {st.median(x['elapsed'] for x in q):.0f}"
                  f" retransmit {st.median(x['retransmit'] for x in q):.0f}; reads tail after a reply >=900 ms: {sum(i >= 900 for i in last)}/{len(last)}"
                  f"; lost ARP {sum(map(arp_lost, q))}, missed {sum(x['missed_r10'] for x in q)}")
    for x in rs:
        if x["missed_r10"] or (x["c"], x["d"]) == ("default", 500):
            h = x["r10_history"]
            w = max(max(h) * 1.25, max(h) + 50) if h else None
            print(x["c"], x["b"], "MISSED" if x["missed_r10"] else "found", "end", x["elapsed"], "arp", first(x, "arp_reply"),
                  "echo", first(x, "echo_reply"), "tail", x["tail"], "err", x["nearest_error"], "r10 own wait", w and round(w), "from", len(h))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--captures", type=Path, default=ROOT.parents[1] / "zhen-study2-raw" / "captures" / "phase2")
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args()
    if not a.print:
        runs = [json.loads(l) for l in open(P2 / "runs.ndjson", encoding="utf-8")]
        jobs = [(r, a.captures) for r in runs if r.get("kind") == "run" and not r.get("exclusion")
                and r["condition"]["id"] in CONDS and r["flush_policy"] == "run"]
        with cf.ThreadPoolExecutor(8) as ex:
            rs = list(ex.map(one, jobs))
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text("[\n" + ",\n".join(json.dumps(x, separators=(",", ":")) for x in rs) + "\n]\n")
    report([x for x in json.loads(OUT.read_text())])
