#!/usr/bin/env python3
"""phase3.py's rules, on fixed synthetic records that pass `record.validate`. The statistics are phase 2's and are
tested in `test_phase2.py`; here only that they are the same objects.

    .venv/bin/python -m unittest v2/analysis/test_phase3.py
"""

from __future__ import annotations

import filecmp
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2 as P2  # noqa: E402
import phase3 as P  # noqa: E402
import conditions as CONDS  # noqa: E402  (v2/harness, on the path through phase2)

SALT_ID = "0badc0de"
PROV = {"repo_commit": "abc1234", "repo_dirty": False, "binary_sha256": P.FROZEN, "binary_matches_freeze": True,
        "freeze_tag": "0.8.1", "nmap_version": ["Nmap", "7.95"], "python_version": "3.9", "sw_vers": "27.2.1",
        "build": "26B131", "model": "Mac18,5", "zone": "CST", "utc_offset": "-0600", "user": "zhenstudy"}


def h(i):
    return f"h-{i:016x}"


SCANNER = h(0xFFFF)


def common(kind, bid, dry):
    return {"schema_version": P.R.SCHEMA_VERSION, "study": 2, "kind": kind, "phase": 3, "block_id": bid, "job": "j",
            "dry_run": dry, "written_at": "t", "salt_id": SALT_ID}


def block(bid, order=P.CONDITIONS, dry=False, dirty=False, slot=0):
    return {**common("home_block", bid, dry), "seed": 1, "night": "2026-12-16", "slot": slot, "flush_policy": "block",
            "order": list(order), "provenance": dict(PROV, repo_dirty=dirty), "scanner": SCANNER,
            "ntp_offset_seconds": 0.004, "store": {"sha256": "x", "lines": 30}, "flush_at_start": {}}


def run(bid, cid, index, found, wall, *, probe=None, nt_only=(), senders=(), arp=900, dry=False, warnings=(),
        exclusion=None, sha=None, wifi=None):
    """One committed home_run record. zhen: every found address via probe_reply unless `probe` names the subset;
    `nt_only` adds hosts seen through the neighbour table alone. nmap: found with syn-ack."""
    cond = CONDS.BY_ID[cid].as_record()
    found = [h(i) if isinstance(i, int) else i for i in found]
    if cond["tool"] == "zhen":
        probe = set(found) if probe is None else {h(i) for i in probe}
        hosts = [{"addresses": [a], "discovered_via": ["probe_reply"] if a in probe else ["arp_reply"]} for a in found]
        hosts += [{"addresses": [h(i)], "discovered_via": ["neighbor_table"]} for i in nt_only]
        parsed = {"ok": True, "found": sorted(set(found) | {h(i) for i in nt_only}), "hosts": hosts}
    else:
        parsed = {"ok": True, "found": sorted(set(found)), "reasons": {a: "syn-ack" for a in found}}
    return {**common("home_run", bid, dry), "run_id": f"{bid}-{index}", "index": index, "night": "2026-12-16",
            "slot": 0, "condition": cond, "argv": [], "cache_state": "cold" if index == 0 else "warm",
            "history": {}, "thermal": {"level": 0}, "wifi": wifi or {"status": "not_applicable"}, "exit_status": 0,
            "wall_clock_seconds": float(wall), "wall_clock_source": "harness_monotonic", "started_at_unix": 1.0,
            "finished_at_unix": 1.0 + wall,
            "binary_sha256": (sha or P.FROZEN) if cond["tool"] == "zhen" else None, "parsed": parsed,
            "capture": {"status": "ok", "senders": None if senders is None else sorted(h(i) for i in senders),
                        "scanner_arp_requests": arp if cid == P.ROOT else 0},
            "warnings": list(warnings), "exclusion": exclusion}


def write(path, records):
    for r in records:
        assert not P.R.validate(r), P.R.validate(r)
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records))
    return path


def design(n_blocks, spec, dry=False, prefix="p3"):
    """n_blocks blocks; spec(cid, b) → (found, wall, extra kwargs). Order rotates so each condition is cold in turn."""
    out = []
    for b in range(n_blocks):
        bid = f"{prefix}-b{b:02d}"
        order = P.CONDITIONS[b % 4:] + P.CONDITIONS[:b % 4]
        out.append(block(bid, order, dry=dry))
        for i, cid in enumerate(order):
            found, wall, kw = spec(cid, b)
            out.append(run(bid, cid, i, found, wall + b / 1000, dry=dry, **kw))
    return out


ALL6 = range(1, 7)


class Shared(unittest.TestCase):
    def test_statistics_are_phase2s(self):
        for name in ("mcnemar", "mann_whitney", "cliffs_delta", "holm", "quantiles", "boot_mean"):
            self.assertIs(getattr(P, name), getattr(P2, name))
        self.assertEqual((P.ALPHA, P.SEED, P.RESAMPLES), (0.05 / 6, 20261202, 10_000))

    def test_conditions_are_phase3s(self):
        self.assertEqual(set(P.CONDITIONS), {c.id for c in CONDS.PHASE3})


class Analysis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def analyse(self, records, include_dry=False):
        blocks, runs, excluded = P.load(write(self.dir / "phase3.ndjson", records), include_dry)
        return blocks, runs, excluded, P.by_block(runs)

    def test_pseudo_ground_truth_is_the_union(self):
        recs = [block("b1"),
                run("b1", P.DEFAULT, 0, [1, 2], 1.0, senders=[1, 2]),
                run("b1", P.ROOT, 1, [1, 2, 3], 1.0, senders=[8]),
                run("b1", P.NMAP_ROOT, 2, [1, 2, 3, 4, SCANNER], 4.0, senders=[5]),           # nmap lists the scanner
                run("b1", P.NMAP_USER, 3, [6], 9.0, senders=[7], warnings=["x"])]             # excluded: finds out
        _, runs, _, B = self.analyse(recs)
        self.assertEqual(B["b1"]["pgt"], frozenset(h(i) for i in (1, 2, 3, 4, 5, 7, 8)))  # its capture still counts
        self.assertEqual(B["b1"]["capture_only"], frozenset(h(i) for i in (5, 7, 8)))
        self.assertNotIn(SCANNER, B["b1"]["pgt"])
        self.assertAlmostEqual(B["b1"]["runs"][P.DEFAULT]["recall"], 2 / 7)
        self.assertNotIn(P.NMAP_USER, B["b1"]["runs"])
        # an unreadable capture excludes the run and gives no senders; a capture-excluded run's senders never count
        recs[1] = run("b1", P.DEFAULT, 0, [1, 2], 1.0, senders=None)
        _, runs, _, B = self.analyse(recs)
        self.assertEqual({r["cid"]: r["why"] for r in runs}[P.DEFAULT], "capture_unreadable")
        cap_excl = [dict(r, why="capture_failed", senders=frozenset({h(99)})) if r["cid"] == P.ROOT else r
                    for r in runs]
        self.assertNotIn(h(99), P.pseudo_truth(cap_excl)[0])

    def test_exclusion_rules(self):
        b = block("b1")
        ok = run("b1", P.ROOT, 0, [1], 1.0)
        self.assertIsNone(P.exclusion_of(ok, b, True))
        self.assertEqual(P.exclusion_of(ok, b, False), "block_stopped")
        self.assertEqual(P.exclusion_of(dict(ok, exclusion="timeout"), b, True), "timeout")
        self.assertEqual(P.exclusion_of(dict(ok, warnings=["w"]), b, True), "check_warning")
        self.assertEqual(P.exclusion_of(dict(ok, binary_sha256="0" * 64), b, True), "binary_not_frozen")
        self.assertEqual(P.exclusion_of(ok, block("b1", dirty=True), True), "repo_dirty")
        self.assertIsNone(P.exclusion_of(ok, block("b1", dirty=True, dry=True), True))    # dry runs may be dirty
        self.assertEqual(P.exclusion_of(dict(ok, capture={"status": "failed"}), b, True), "capture_failed")
        nmap = run("b1", P.NMAP_ROOT, 1, [1], 1.0)
        self.assertIsNone(P.exclusion_of(dict(nmap, binary_sha256=None), b, True))       # nmap carries no zhen hash

    def test_root_needs_arp_from_the_scanner(self):
        b = block("b1")
        self.assertEqual(P.exclusion_of(run("b1", P.ROOT, 0, [1], 1.0, arp=0), b, True), "no_arp_from_scanner")
        missing = run("b1", P.ROOT, 0, [1], 1.0)
        missing["capture"] = {"status": "ok", "senders": []}
        self.assertEqual(P.exclusion_of(missing, b, True), "no_arp_from_scanner")
        self.assertIsNone(P.exclusion_of(run("b1", P.DEFAULT, 0, [1], 1.0, arp=0), b, True))

    def test_a_stopped_block_excludes_all_its_runs(self):
        recs = [block("b1"), run("b1", P.DEFAULT, 0, [1], 1.0), run("b1", P.ROOT, 1, [1], 1.0),
                run("b1", P.NMAP_ROOT, 2, [1], 4.0)]                                          # 3 of 4: stopped
        _, runs, excluded, B = self.analyse(recs)
        self.assertEqual({r["why"] for r in runs}, {"block_stopped"})
        self.assertEqual(B["b1"]["runs"], {})
        self.assertEqual(B["b1"]["pgt"], frozenset())                                       # no included finds
        self.assertEqual(excluded[P.DEFAULT], ["block_stopped"])

    def test_dry_runs_ignored_by_default(self):
        spec = lambda cid, b: (ALL6, 1.0, {"senders": ALL6})  # noqa: E731
        recs = design(2, spec) + design(2, spec, dry=True, prefix="dry")
        blocks, runs, _, _ = self.analyse(recs)
        self.assertEqual(sorted(blocks), ["p3-b00", "p3-b01"])
        self.assertEqual(len(runs), 8)
        blocks, runs, _, _ = self.analyse(recs, include_dry=True)
        self.assertEqual(len(blocks), 4)
        self.assertEqual(len(runs), 16)

    def test_r1_match_and_refute(self):
        def spec(cid, b, nmap_root_wall=5.0):
            return {P.DEFAULT: (ALL6, 1.0, {"senders": ALL6}), P.ROOT: (ALL6, 1.2, {}),
                    P.NMAP_ROOT: (ALL6, nmap_root_wall, {}), P.NMAP_USER: ([1], 30.0, {})}[cid]
        *_, B = self.analyse(design(20, spec))
        match, time_rows, kept = P.r1(B)
        by = {m["condition"]: m for m in match}
        self.assertTrue(by[P.NMAP_ROOT]["matches"])
        self.assertFalse(by[P.NMAP_USER]["matches"])                          # 1 of 6: significantly below
        self.assertEqual((by[P.NMAP_USER]["zhen_only"], by[P.NMAP_USER]["nmap_only"]), (100, 0))
        self.assertEqual([t["condition"] for t in time_rows], [P.NMAP_ROOT])
        self.assertTrue(kept)
        *_, B = self.analyse(design(20, lambda c, b: spec(c, b, nmap_root_wall=0.5)))
        self.assertFalse(P.r1(B)[2])                                          # a matching nmap that is faster
        *_, B = self.analyse(design(20, lambda c, b: spec(c, b, nmap_root_wall=1.0)))
        self.assertFalse(P.r1(B)[2])                                          # not significantly longer

    def test_r3_kept_and_refuted(self):
        def kept_spec(cid, b):
            return {P.DEFAULT: (ALL6, 1.0, {"senders": ALL6}), P.ROOT: (ALL6, 1.2, {"nt_only": (40, 41)}),
                    P.NMAP_ROOT: (ALL6, 5.0, {}), P.NMAP_USER: ([1, 2], 30.0, {})}[cid]
        *_, B = self.analyse(design(20, kept_spec))
        rows, kept, nt = P.r3(B)
        self.assertTrue(kept)                                    # root's two neighbour-table finds are outside U
        self.assertEqual((rows[0]["root_only"], rows[0]["user_only"]), (0, 0))
        self.assertEqual((nt["addresses"], nt["runs_with_any"], nt["in_u"]), (40, 20, 0))

        def refuted_spec(cid, b):
            return {P.DEFAULT: ([1, 2], 1.0, {"senders": ALL6}), P.ROOT: (ALL6, 1.2, {}),
                    P.NMAP_ROOT: (ALL6, 5.0, {}), P.NMAP_USER: (ALL6, 30.0, {})}[cid]
        *_, B = self.analyse(design(20, refuted_spec))
        rows, kept, _ = P.r3(B)
        self.assertFalse(kept)                                   # U = 6 by unprivileged nmap; root finds 4 more
        self.assertEqual((rows[0]["root_only"], rows[0]["user_only"]), (80, 0))

    def test_reachable_uses_probe_replies_only(self):
        recs = [block("b1"), run("b1", P.DEFAULT, 0, [1, 2, 3], 1.0, probe=[1], senders=[]),
                run("b1", P.ROOT, 1, [1, 2, 3], 1.0), run("b1", P.NMAP_ROOT, 2, [], 4.0),
                run("b1", P.NMAP_USER, 3, [4], 9.0)]
        *_, B = self.analyse(recs)
        self.assertEqual(B["b1"]["u"], frozenset({h(1), h(4)}))

    def test_byte_identical_twice(self):
        def spec(cid, b):
            return {P.DEFAULT: (ALL6, 1.0, {"senders": range(1, 9)}),
                    P.ROOT: (ALL6, 1.2, {"nt_only": (7,)}),
                    P.NMAP_ROOT: (ALL6 if b % 3 else [1, 2, 3, 4, 5], 5.0, {}),
                    P.NMAP_USER: ([1, 2, 3], 30.0, {"wifi": {"status": "ok", "channel_utilisation_percent": 20.0}})}[cid]
        data = write(self.dir / "phase3.ndjson", design(12, spec))
        outs = [self.dir / "one", self.dir / "two"]
        with redirect_stdout(StringIO()):
            for o in outs:
                self.assertEqual(P.main(["--data", str(data), "--out", str(o)]), 0)
            self.assertEqual(P.main(["--data", str(data), "--out", str(outs[0]), "--check"]), 0)
        names = ["REPORT.md", "cells.csv", "tests.csv", "figures/fig1_speed_recall.pdf",
                 "figures/fig1_speed_recall.png"]
        for n in names[1:]:
            self.assertTrue(filecmp.cmp(outs[0] / n, outs[1] / n, shallow=False), n)
        # the report names its own figure folder; apart from that path it is the same bytes
        one, two = ((o / "REPORT.md").read_text().replace(str(o.resolve()), "<out>") for o in outs)
        self.assertEqual(one, two)
        report = (outs[0] / "REPORT.md").read_text()
        self.assertIn("pseudo-ground truth", report)
        header = (outs[0] / "cells.csv").read_text().splitlines()[0]
        self.assertIn("recall_of_pseudo_ground_truth", header)


if __name__ == "__main__":
    unittest.main()
