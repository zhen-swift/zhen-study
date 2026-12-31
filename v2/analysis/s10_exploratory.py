#!/usr/bin/env python3
"""S10, EXPLORATORY: computed after the pre-registered runs; no test, no verdict. `v2/RESULTS.md` section 4.

Why zhen default's time and completeness move with dispersion (the tail, H7 at 500x, H8), and what study 1's
mechanism inside 0.8.1 misses at 500x (the bridge). Reads v2/data/phase2/runs.ndjson and v2/data/testbed/d*.json.

    .venv/bin/python v2/analysis/s10_exploratory.py
"""
import json, statistics as st, collections, sys

runs = [json.loads(l) for l in open("v2/data/phase2/runs.ndjson")]
runs = [r for r in runs if r.get("kind") == "run" and not r.get("exclusion") and not r.get("dry_run")]
man = {d: {x["address"]: x for x in json.load(open(f"v2/data/testbed/d{d}.json"))["responders"]} for d in (1, 5, 50, 500)}

def arm(r):
    if r["flush_policy"] == "run":
        return "cold"
    return "warm" if r["cache_state"] == "warm" else None   # first run of a flush-per-block block: in neither arm

def med(xs):
    return st.median(xs) if xs else float("nan")

print("== zhen default and first, cold arm: wait, paths, time, per dispersion")
for cid in ("p2.zhen.default", "p2.zhen.first"):
    for d in (1, 5, 50, 500):
        rs = [r for r in runs if r["condition"]["id"] == cid and r["dispersion"] == d and arm(r) == "cold"]
        rc = [r["parsed"]["reach"] for r in rs]
        paths = collections.Counter()
        for x in rc:
            for k, v in x["paths"].items():
                if v: paths[k] += v
        el = [r["parsed"]["discovery"]["elapsed_millis"] for r in rs]
        tail = [r["parsed"]["discovery"]["tail_budget_millis"] for r in rs]
        print(f"{cid:16} {d:>3}x n={len(rs):2} expected_wait_ms med {med([x.get('expected_wait_millis', float('nan')) for x in rc]):7.1f}"
              f"  tail_budget_ms med {med(tail):7.1f}  elapsed_ms med {med(el):7.1f}"
              f"  samples med {med([x['history_samples'] for x in rc])}"
              f"  paths/run {dict((k, round(v / len(rs), 1)) for k, v in paths.items())}")

print("\n== zhen default, cold arm, 500x: which R8 responders were missed, and when the slow ones answered")
r8 = lambda d: {a for a, x in man[d].items() if x["role"] in ("icmp+web", "icmp-only")}
for d in (1, 5, 50, 500):
    rs = [r for r in runs if r["condition"]["id"] == "p2.zhen.default" and r["dispersion"] == d and arm(r) == "cold"]
    miss = collections.Counter()
    for r in rs:
        for a in r8(d) - set(r["parsed"]["addresses"]):
            miss[(man[d][a]["name"], man[d][a]["designed_rtt_ms"])] += 1
    print(f"{d:>3}x  runs missing an R8 host: {sum(1 for r in rs if r8(d) - set(r['parsed']['addresses']))}/{len(rs)}  misses {dict(miss)}")

d = 500
rs = [r for r in runs if r["condition"]["id"] == "p2.zhen.default" and r["dispersion"] == d and arm(r) == "cold"]
slow = sorted((x["designed_rtt_ms"], a) for a, x in man[d].items() if a in r8(d))[-3:]
print("slowest R8 at 500x:", [(man[d][a]["name"], ms) for ms, a in slow])
for ms, a in slow:
    fa = []
    for r in rs:
        for h in r["parsed"]["hosts"]:
            if a in h["addresses"]:
                fa.append(h["found_after_millis"])
    print(f"  {man[d][a]['name']} ({ms} ms): found in {len(fa)}/{len(rs)} runs; found_after_ms med {med(fa):.0f}, max {max(fa) if fa else float('nan'):.0f}")
el = sorted(r["parsed"]["discovery"]["elapsed_millis"] for r in rs)
print("  elapsed_ms, all 30 cold runs:", [round(x) for x in el])
for r in rs:
    m = r8(d) - set(r["parsed"]["addresses"])
    if m:
        x = r["parsed"]["reach"]
        print(f"  miss {[man[d][a]['name'] for a in m]}: elapsed {r['parsed']['discovery']['elapsed_millis']:.0f} ms,"
              f" expected_wait {x.get('expected_wait_millis', float('nan')):.0f} ms, tail {r['parsed']['discovery']['tail_budget_millis']:.0f} ms,"
              f" samples {x['history_samples']}, paths { {k: v for k, v in x['paths'].items() if v} }")

print("\n== the bridge: p2.zhen.learned, cold, 500x (study 1's exact manifest)")
rs = [r for r in runs if r["condition"]["id"] == "p2.zhen.learned" and r["dispersion"] == 500 and arm(r) == "cold"]
miss = collections.Counter()
for r in rs:
    for a in set(man[500]) - set(r["parsed"]["addresses"]):
        x = man[500][a]
        miss[(x["name"], x["role"], x["designed_rtt_ms"])] += 1
print(f"{len(rs)} runs; misses {sorted(miss.items())}")
print(f"tail_ms med {med([r['parsed']['discovery']['tail_budget_millis'] for r in rs]):.0f}, "
      f"elapsed_ms med {med([r['parsed']['discovery']['elapsed_millis'] for r in rs]):.0f}")
