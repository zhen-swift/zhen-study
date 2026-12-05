#!/usr/bin/env python3
"""phase2.py's statistics and rules, on fixed numbers. Reference values from scipy 1.x (binomtest, mannwhitneyu
asymptotic with continuity), computed once on 2026-12-04; scipy is not a dependency.

    .venv/bin/python -m unittest v2/analysis/test_phase2.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2 as P  # noqa: E402


class Statistics(unittest.TestCase):
    def test_mcnemar_exact(self):
        self.assertAlmostEqual(P.mcnemar(2, 13), 0.00738525390625, places=15)
        self.assertAlmostEqual(P.mcnemar(0, 8), 2 / 256, places=15)
        self.assertEqual(P.mcnemar(3, 3), 1.0)
        self.assertEqual(P.mcnemar(0, 0), 1.0)
        self.assertEqual(P.mcnemar(5, 1), P.mcnemar(1, 5))

    def test_mann_whitney_asymptotic(self):
        zhen = [2.16, 2.17, 2.14, 2.16, 2.20, 2.15]
        nmap = [6.12, 6.13, 4.19, 7.27, 6.12, 2.15, 6.0]
        u, p = P.mann_whitney(nmap, zhen)
        self.assertEqual(u, 37.5)
        self.assertAlmostEqual(p, 0.02172211982051229, places=12)
        self.assertEqual(P.mann_whitney([1.0, 1.0], [1.0, 1.0])[1], 1.0)  # all tied
        self.assertEqual(P.mann_whitney([], [1.0]), (None, None))

    def test_cliffs_delta(self):
        self.assertEqual(P.cliffs_delta([3, 4], [1, 2]), 1.0)
        self.assertEqual(P.cliffs_delta([1, 2], [3, 4]), -1.0)
        self.assertEqual(P.cliffs_delta([1, 2], [1, 2]), 0.0)

    def test_holm(self):
        out = P.holm([0.01, 0.04, 0.03, 0.005], alpha=0.05)
        self.assertEqual([r for r, _ in out], [True, False, False, True])
        self.assertEqual([t for _, t in out], [0.05 / 3, 0.05 / 1, 0.05 / 2, 0.05 / 4])
        self.assertEqual(P.holm([]), [])

    def test_levels(self):
        self.assertAlmostEqual(P.ALPHA, 0.05 / 6)
        self.assertEqual(P.RESAMPLES, 10_000)
        self.assertEqual(P.SEED, 20261202)


def run(cid, block, d=500, arm="cold", found=(), wall=2.0):
    r8 = frozenset(f"r{i:02d}" for i in (1, 2, 3, 4, 5, 7, 9, 10))
    found = frozenset(found)
    return {"block": block, "d": d, "arm": arm, "cid": cid, "found": found, "r8": r8, "n": len(found),
            "n_r8": len(found & r8), "all_r8": r8 <= found, "precision": 1.0, "wall": wall}


R8 = ("r01", "r02", "r03", "r04", "r05", "r07", "r09", "r10")
ALL = R8 + ("r06", "r08")


class Hypotheses(unittest.TestCase):
    def test_h3_refuted_only_when_root_finds_more_on_r8(self):
        runs = []
        for b in range(30):
            runs.append(run(P.ROOT, f"b{b}", found=ALL))           # r06, r08: outside R8, never counted
            runs.append(run(P.DEFAULT, f"b{b}", found=R8))
        rows, kept = P.h3(P.index(runs))
        self.assertTrue(kept)
        self.assertEqual((rows[0]["root_only"], rows[0]["user_only"]), (0, 0))
        runs = [r if r["cid"] != P.DEFAULT else run(P.DEFAULT, r["block"], found=R8[:5]) for r in runs]
        rows, kept = P.h3(P.index(runs))
        self.assertFalse(kept)

    def test_h1_and_h8_directions(self):
        runs = []
        for b in range(30):
            runs.append(run(P.DEFAULT, f"b{b}", found=R8, wall=2.0 + b / 1000))
            runs.append(run(P.FIRST, f"b{b}", found=R8, wall=2.5 + b / 1000))
            runs.append(run("p2.nmap.root.T5", f"b{b}", found=ALL, wall=4.0 + b / 1000))
            runs.append(run("p2.nmap.user.T5", f"b{b}", found=(), wall=1.0))
        ix = P.index(runs)
        match, time_rows, kept = P.h1(ix)
        by = {m["template"]: m for m in match}
        self.assertTrue(by["p2.nmap.root.T5"]["matches"])      # finds more: matches
        self.assertFalse(by["p2.nmap.user.T5"]["matches"])     # finds nothing: significantly below, not compared
        self.assertTrue(kept)
        rec, tim, kept8 = P.h8(ix)
        self.assertTrue(kept8)                                  # primed found as much, and faster
        slow = [r if r["cid"] != P.DEFAULT else dict(r, wall=3.0) for r in runs]
        self.assertFalse(P.h8(P.index(slow))[2])

    def test_h7_threshold_on_the_point_estimate(self):
        import numpy as np
        runs = [run(P.DEFAULT, f"b{b}", found=R8 if b < 28 else R8[:7]) for b in range(30)]  # 28/30 = 0.933
        C = P.describe(P.index(runs), np.random.default_rng(0))
        rows, kept = P.h7(C)
        self.assertFalse(kept)
        self.assertAlmostEqual(rows[0]["p_all_r8"], 28 / 30)


class Exclusions(unittest.TestCase):
    block = {"provenance": {"repo_dirty": False, "scanner_address": "192.168.64.1"}}

    def rec(self, cid="p2.zhen.root", tool="zhen", **over):
        r = {"condition": {"id": cid, "tool": tool}, "exclusion": None, "warnings": [], "binary_sha256": P.FROZEN,
             "capture": {"status": "ok", "scanner_address": "192.168.64.1",
                         "wire": {"arp_requests_by_sender": {"192.168.64.1": 1004}}}}
        r.update(over)
        return r

    def test_rules(self):
        self.assertIsNone(P.exclusion_of(self.rec(), self.block, True))
        self.assertEqual(P.exclusion_of(self.rec(), self.block, False), "block_stopped")
        self.assertEqual(P.exclusion_of(self.rec(exclusion="timeout"), self.block, True), "timeout")
        self.assertEqual(P.exclusion_of(self.rec(warnings=["x"]), self.block, True), "flags_and_artifact_disagree")
        self.assertEqual(P.exclusion_of(self.rec(binary_sha256="0" * 64), self.block, True), "binary_not_frozen")
        self.assertEqual(P.exclusion_of(self.rec(), {"provenance": {"repo_dirty": True}}, True), "repo_dirty")
        self.assertEqual(P.exclusion_of(self.rec(capture={"status": "failed"}), self.block, True), "capture_failed")

    def test_root_needs_arp_from_the_scanner(self):
        vm_only = self.rec(capture={"status": "ok", "scanner_address": "192.168.64.1",
                                    "wire": {"arp_requests_by_sender": {"192.168.64.7": 3}}})
        no_count = self.rec(capture={"status": "ok", "wire": {"arp_requests": 1004}})  # the pilot's records
        self.assertEqual(P.exclusion_of(vm_only, self.block, True), "no_arp_from_scanner")
        self.assertEqual(P.exclusion_of(no_count, self.block, True), "no_arp_from_scanner")
        user = self.rec(cid=P.DEFAULT, capture={"status": "ok", "wire": {}})
        nmap = self.rec(cid="p2.nmap.root.T4", tool="nmap", binary_sha256=None, capture={"status": "ok", "wire": {}})
        self.assertIsNone(P.exclusion_of(user, self.block, True))
        self.assertIsNone(P.exclusion_of(nmap, self.block, True))


if __name__ == "__main__":
    unittest.main()
