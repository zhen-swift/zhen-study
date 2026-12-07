"""Study 2's harness: the parser, the records, the conditions and the generator. Stdlib only, Python 3.9.

    /usr/bin/python3 -m unittest v2/harness/test_harness.py

The fixtures are three artifacts the frozen binary wrote on the testbed (the S2 contract job, 2026-11-19): scan 4
(the default, cold, history read), scan 2 (`--reach learned --no-neighbor-watch`) and scan 1i0 (`--ipv6-window
0`). Testbed addresses only; no hardware address in any of them (unprivileged zhen on macOS 27).
"""

from __future__ import annotations

import json
import random
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import conditions as C  # noqa: E402
import generate as G  # noqa: E402
import record as R  # noqa: E402
import zhen as Z  # noqa: E402

FIX = HERE / "fixtures"


def fixture(name):
    return (FIX / f"g9-{name}.json").read_text()


class Parser(unittest.TestCase):
    def test_default_artifact_parses_without_warnings(self):
        p, w = Z.parse(fixture("4"))
        self.assertTrue(p["ok"])
        self.assertEqual(w, [])
        self.assertEqual(p["local"], ["192.168.64.1"])
        self.assertNotIn("192.168.64.1", p["addresses"])
        self.assertEqual(len(p["addresses"]), 7)
        self.assertEqual(p["reach"]["policy"], "history")
        self.assertEqual(p["discovery"]["stage"], "discovery")

    def test_learned_without_watch_matches_its_flags(self):
        flags = ("--reach", "learned", "--no-neighbor-watch")
        p, w = Z.parse(fixture("2"), flags=flags)
        self.assertEqual(w, [])
        self.assertFalse(p["neighbor_watch"]["enabled"])

    def test_ipv6_window_zero_matches(self):
        p, w = Z.parse(fixture("1i0"), flags=C.MATCHED)
        self.assertEqual(w, [])
        self.assertEqual(p["ipv6_window"]["policy"], "off")

    def test_flags_the_artifact_contradicts_are_warnings(self):
        _, w = Z.parse(fixture("4"), flags=C.MATCHED)        # scan 4 ran with the default window
        self.assertTrue(any("--ipv6-window 0" in x for x in w))
        _, w = Z.parse(fixture("4"), flags=("--reach", "learned"))
        self.assertTrue(any("--reach learned" in x for x in w))
        _, w = Z.parse(fixture("4"), flags=("--reach", "history", "--reach-percentile", "0.99"))
        self.assertTrue(any("--reach-percentile" in x for x in w))
        _, w = Z.parse(fixture("4"), flags=("--no-neighbor-watch",))
        self.assertTrue(any("watch" in x for x in w))
        _, w = Z.parse(fixture("4"), flags=("--first-scan-wait", "2s"))   # scan 4 ran with 1.5 s
        self.assertTrue(any("--first-scan-wait" in x for x in w))
        _, w = Z.parse(fixture("4"), flags=("--first-scan-wait", "1500ms"))
        self.assertEqual(w, [])

    def test_schema_and_version_drift_are_warnings(self):
        a = json.loads(fixture("4"))
        a["schema"] = 5
        a["run"]["tool"]["version"] = "0.9.0"
        del a["run"]["reach"]["history_samples"]
        _, w = Z.parse(json.dumps(a))
        self.assertIn("schema is 5, not 4", w)
        self.assertIn("run.tool.version is '0.9.0'", w)
        self.assertIn("run.reach.history_samples missing", w)

    def test_root_run_on_the_unprivileged_engine_is_a_warning(self):
        _, w = Z.parse(fixture("4"), privilege="root")
        self.assertIn("a root run reports the unprivileged engine", w)

    def test_unknown_discovery_source_is_a_warning(self):
        a = json.loads(fixture("4"))
        a["devices"][1]["discovered_via"] = ["telepathy"]
        _, w = Z.parse(json.dumps(a))
        self.assertTrue(any("telepathy" in x for x in w))

    def test_root_discovery_stage_may_lack_late_replies(self):
        # phase2-0001 (2026-12-07): root zhen, warm cache, the BPF sweep's stage, which 0.8.1 builds without it
        a = json.loads(fixture("4"))
        stage = next(s for s in a["run"]["timing"]["stages"] if s["stage"] == "discovery")
        del stage["late_replies"]
        _, w = Z.parse(json.dumps(a))
        self.assertIn("discovery stage.late_replies missing", w)    # the unprivileged engine always reports it
        _, w = Z.parse(json.dumps(a), privilege="root")
        self.assertNotIn("discovery stage.late_replies missing", w)

    def test_unparseable_is_not_an_empty_set(self):
        p, w = Z.parse("zhen: something went wrong\n")
        self.assertFalse(p["ok"])
        self.assertTrue(p["error"])
        p, _ = Z.parse("{}")
        self.assertFalse(p["ok"])

    def test_stub_goes_through_the_real_parser(self):
        flags = C.BY_ID["p2.zhen.root"].flags
        p, w = Z.parse(Z.stub_artifact(["192.168.64.2"], privilege="root", flags=flags), privilege="root", flags=flags)
        self.assertTrue(p["ok"])
        self.assertEqual(w, [])
        self.assertEqual(p["addresses"], ["192.168.64.2"])

    def test_sudo_refusal_is_recognised(self):
        self.assertTrue(Z.sudo_refused(1, "sudo: a password is required\n"))
        self.assertFalse(Z.sudo_refused(0, "sudo: a password is required\n"))
        self.assertFalse(Z.sudo_refused(1, "zhen: bad flag\n"))


class Conditions(unittest.TestCase):
    def test_every_zhen_condition_has_its_own_store_and_is_discovery_only(self):
        for c in C.CONDITIONS:
            if c.tool == "zhen":
                self.assertIn(c.history, (C.EMPTY, C.PRIMED), c.id)
                self.assertIn("--discovery-only", c.argv())

    def test_every_nmap_matched_zhen_condition_closes_the_ipv6_window(self):
        for c in C.PHASE2:
            if c.tool == "zhen" and c.id != "p2.zhen.product":
                self.assertEqual(c.flags[-2:], C.MATCHED, c.id)
        self.assertNotIn("--ipv6-window", C.BY_ID["p2.zhen.product"].flags)

    def test_phase2_history_conditions_pass_the_frozen_values(self):
        for cid in ("p2.zhen.default", "p2.zhen.first", "p2.zhen.root"):
            flags = C.BY_ID[cid].flags
            self.assertEqual(flags[flags.index("--reach-percentile") + 1], "0.97", cid)
            self.assertEqual(flags[flags.index("--first-scan-wait") + 1], "2s", cid)
        for cid in ("p2.zhen.learned", "p2.zhen.product"):
            self.assertNotIn("--first-scan-wait", C.BY_ID[cid].flags, cid)
            self.assertNotIn("--reach-percentile", C.BY_ID[cid].flags, cid)

    def test_phase1_is_reach_by_history_unprivileged(self):
        self.assertEqual(len(C.PHASE1), 9 * 2)
        self.assertTrue(all(c.privilege == "user" and c.tool == "zhen" for c in C.PHASE1))

    def test_root_runs_through_sudo_n(self):
        self.assertEqual(C.BY_ID["p2.zhen.root"].argv()[:3], ["sudo", "-n", C.ZHEN])
        self.assertEqual(C.BY_ID["p2.nmap.root.T4"].argv(nmap_xml="x.xml")[:3], ["sudo", "-n", C.NMAP])
        self.assertEqual(C.BY_ID["p2.nmap.user.T4"].argv(nmap_xml="x.xml")[0], C.NMAP)

    def test_t2_every_fourth_block(self):
        ids = lambda i: {c.id for c in C.for_phase(2, block_index=i)}
        self.assertIn("p2.nmap.user.T2", ids(0))
        self.assertNotIn("p2.nmap.user.T2", ids(1))
        self.assertIn("p2.nmap.root.T2", ids(8))


class RootContract(unittest.TestCase):
    def test_root_rows_are_judged_and_carry_passed(self):
        import contract as K
        a = json.loads(fixture("4"))                     # an unprivileged scan: both root rows must fail
        rows = K.judge_root(a, True)
        self.assertEqual([r["row"] for r in rows], ["5r", "7"])
        self.assertTrue(all(r["passed"] is False for r in rows))
        a["run"]["engine"]["kind"] = "composite"
        a["devices"][-1]["discovered_via"] = ["probe_reply", "arp_reply", "neighbor_resolved"]
        self.assertTrue(all(r["passed"] for r in K.judge_root(a, True)))
        self.assertFalse(K.judge_root(a, False)[1]["passed"])


class Pilot(unittest.TestCase):
    def test_pilot_is_the_root_contract_then_one_block_per_dispersion(self):
        import generate as G
        config = json.loads((G.V2 / "config.json").read_text())
        js = G.jobs("pilot", 7, config)
        self.assertEqual(js[0]["argv"], ["v2/harness/contract.py", "--root"])
        self.assertEqual(sorted(j["id"] for j in js)[0], js[0]["id"])     # runs first, in name order
        blocks = js[1:]
        self.assertEqual(len(blocks), 4)
        self.assertEqual(sorted(int(j["argv"][j["argv"].index("--dispersion") + 1]) for j in blocks), [1, 5, 50, 500])
        for j in blocks:
            a = j["argv"]
            self.assertIn("--pilot", a)
            self.assertEqual(a[a.index("--flush") + 1], "run")
            self.assertEqual(a[a.index("--block-index") + 1], "0")             # -T2 included
            self.assertTrue(a[a.index("--block") + 1].endswith("-pilot7"))


class Records(unittest.TestCase):
    def run_record(self, **over):
        c = C.BY_ID["p2.zhen.default"]
        p, w = Z.parse(fixture("4"))
        r = {"schema_version": 1, "study": 2, "kind": "run", "phase": 2, "block_id": "b", "job": None,
             "dry_run": False, "written_at": "t", "run_id": "r", "index": 0, "condition": c.as_record(),
             "argv": c.argv(), "env": {"ZHEN_HISTORY": "/x"}, "cache_state": "cold", "history": {},
             "thermal": {}, "flush": None, "exit_status": 0, "wall_clock_seconds": 1.0,
             "wall_clock_source": "harness_monotonic", "started_at_unix": 0.0, "finished_at_unix": 1.0,
             "binary_sha256": "x", "parsed": p, "capture": {"status": "ok"}, "warnings": w, "stubbed": False,
             "exclusion": None}
        r.update(over)
        return r

    def test_valid_run(self):
        self.assertEqual(R.validate(self.run_record()), [])

    def test_invalid_runs(self):
        self.assertIn("a stubbed run outside a dry run", R.validate(self.run_record(stubbed=True)))
        self.assertIn("a zhen run without its own ZHEN_HISTORY", R.validate(self.run_record(env={})))
        self.assertIn("unparseable output without an exclusion",
                      R.validate(self.run_record(parsed={"ok": False})))
        self.assertIn("capture 'failed'", R.validate(self.run_record(capture={"status": "failed"})))
        self.assertIn("wall_clock_seconds is int", R.validate(self.run_record(wall_clock_seconds=1)))

    def test_spinner_record(self):
        ok = {"on": {"on": True, "exit_status": 0}, "warmup_seconds": 10.0, "off": {"on": False, "exit_status": 0}}
        self.assertEqual(R.validate(self.run_record(spinner=ok)), [])
        self.assertIn("the testbed's spinners were not started for this run",
                      R.validate(self.run_record(spinner=dict(ok, on={"on": True, "exit_status": 1}))))
        self.assertIn("no spinner warm-up before this run", R.validate(self.run_record(spinner=dict(ok, warmup_seconds=0))))

    def test_spinners_stay_on_through_the_block(self):
        import inspect
        import run_block
        main = inspect.getsource(run_block.main)
        # confirmed on once, after priming and before the first run; never stopped inside the block
        self.assertEqual(main.count("spinners(True)"), 1)
        self.assertNotIn("spinners(False)", main)
        self.assertLess(main.index("running = spinners(True)"), main.index("for index, cond in enumerate(order)"))
        self.assertIn('"policy": "continuous"', main)
        # stopped when the block ends, however it ends
        self.assertIn("idle_testbed()", inspect.getsource(run_block).split('if __name__ == "__main__":')[1])

    def test_append_refuses_invalid(self):
        with self.assertRaises(ValueError):
            R.append(Path("/nonexistent/never-written.ndjson"), self.run_record(kind="nonsense"))


def inspect_source(f):
    import inspect
    return inspect.getsource(f)


class ArpFromScanner(unittest.TestCase):
    """PROTOCOL-v2 §3 (H3), §7: a root zhen run counts only with ARP from the scanner in its capture."""

    def test_request_line_gives_its_sender(self):
        import run_block
        # as `tcpdump -nn -r` printed it on the pilot's captures (2026-12-04)
        line = "09:16:51.154388 ARP, Request who-has 192.168.64.2 tell 192.168.64.1, length 28"
        self.assertEqual(run_block.ARP_REQUEST_LINE.search(line).group(1), "192.168.64.1")
        self.assertIsNone(run_block.ARP_REQUEST_LINE.search("ARP, Reply 192.168.64.2 is-at 52:55:55:ab:97:99"))

    def test_root_zhen_without_scanner_arp_is_excluded(self):
        import run_block
        root, user, nmap = C.BY_ID["p2.zhen.root"], C.BY_ID["p2.zhen.default"], C.BY_ID["p2.nmap.root.T4"]
        def cap(by_sender):
            return {"scanner_address": "192.168.64.1", "wire": {"arp_requests_by_sender": by_sender}}
        self.assertFalse(run_block.no_arp_from_scanner(root, cap({"192.168.64.1": 1004}), False))
        self.assertTrue(run_block.no_arp_from_scanner(root, cap({"192.168.64.7": 2}), False))  # a VM asking
        self.assertTrue(run_block.no_arp_from_scanner(root, cap({}), False))
        self.assertTrue(run_block.no_arp_from_scanner(root, cap(None), False))  # capture unreadable
        self.assertFalse(run_block.no_arp_from_scanner(root, cap({}), True))  # stubbed (dry runs only)
        self.assertFalse(run_block.no_arp_from_scanner(user, cap({}), False))  # only root zhen is held to it
        self.assertFalse(run_block.no_arp_from_scanner(nmap, cap({}), False))

    def test_scanner_address_from_ifconfig(self):
        import run_block
        # `ifconfig bridge100` on the mini, 2026-12-07; `ipconfig getifaddr bridge100` printed nothing there
        out = ("bridge100: flags=8a63<UP,BROADCAST,SMART,RUNNING,ALLMULTI,SIMPLEX,MULTICAST> mtu 1500\n"
               "\tinet 192.168.64.1 netmask 0xffffff00 broadcast 192.168.64.255\n"
               "\tinet6 fe80::1%bridge100 prefixlen 64 scopeid 0x13\n\tstatus: active\n")
        self.assertEqual(run_block.INET_LINE.search(out).group(1), "192.168.64.1")
        self.assertIsNone(run_block.INET_LINE.search("bridge100: flags=8822\n\tstatus: inactive\n"))
        self.assertNotIn('"ipconfig"', inspect_source(run_block.scanner_address))

    def test_main_records_and_applies_it(self):
        import inspect
        import run_block
        main = inspect.getsource(run_block.main)
        self.assertIn('prov["scanner_address"] = scanner', main)
        self.assertIn('["arp_requests_by_sender"] = arp_requests_by_sender(', main)
        self.assertIn('exclusion = "no_arp_from_scanner"', main)


class ReRunsAndTable(unittest.TestCase):
    def test_a_block_id_runs_once(self):
        import tempfile
        import run_block
        with tempfile.TemporaryDirectory() as d:
            runs = Path(d) / "runs.ndjson"
            self.assertFalse(run_block.block_already_recorded(runs, "p2-d1-run-020"))       # no file yet
            runs.write_text(json.dumps({"kind": "block", "block_id": "p2-d1-run-020"}, sort_keys=True) + "\n" +
                            json.dumps({"kind": "run", "block_id": "p2-d5-run-001"}, sort_keys=True) + "\n" +
                            json.dumps({"kind": "home_block", "block_id": "p3-n01-s0"}, sort_keys=True) + "\n")
            self.assertTrue(run_block.block_already_recorded(runs, "p2-d1-run-020"))
            self.assertFalse(run_block.block_already_recorded(runs, "p2-d5-run-001"))       # a run record only
            self.assertFalse(run_block.block_already_recorded(runs, "p2-d1-run-02"))        # a prefix is not the id
            self.assertTrue(run_block.block_already_recorded(runs, "p3-n01-s0"))

    def test_main_refuses_a_recorded_block(self):
        import inspect
        import run_block
        self.assertIn("block_already_recorded(out, args.block)", inspect.getsource(run_block.main))

    def test_neighbour_table_counts_complete_entries(self):
        from unittest import mock
        import run_block
        arp = ("? (192.168.64.2) at 52:55:55:ab:cd:ef on bridge100 ifscope [bridge]\n"
               "? (192.168.64.3) at (incomplete) on bridge100 ifscope [bridge]\n"
               "? (10.10.30.1) at 0:11:22:33:44:55 on en0 ifscope [ethernet]\n")
        with mock.patch.object(run_block, "text", return_value=arp):
            t = run_block.neighbour_table(["192.168.64.2", "192.168.64.3", "192.168.64.4"])
        self.assertEqual((t["entries"], t["of_manifest"]), (2, 1))


class RunChecks(unittest.TestCase):
    def checks(self, cid, **reach):
        import run_block
        return run_block.run_checks(C.BY_ID[cid], {"ok": True, "reach": reach})

    def test_learned_on_an_empty_store_is_not_a_first_scan(self):
        # What 0.8.1 reports (S2 dry run, 2026-11-19): first_scan belongs to the history policy.
        self.assertEqual(self.checks("p2.zhen.learned", policy="learned", first_scan=False, history_samples=0), [])

    def test_history_on_an_empty_store_must_be_a_first_scan(self):
        self.assertEqual(self.checks("p2.zhen.first", policy="history", first_scan=True, history_samples=0), [])
        self.assertTrue(self.checks("p2.zhen.first", policy="history", first_scan=False, history_samples=0))

    def test_primed_run_that_read_no_samples_is_flagged(self):
        self.assertTrue(self.checks("p2.zhen.root", policy="history", history_read=True, history_samples=0))
        self.assertEqual(self.checks("p2.zhen.root", policy="history", history_read=True, history_samples=40), [])


class Generator(unittest.TestCase):
    config = {"phase1": {"blocks_per_cell": 20}, "phase2": {"blocks_per_cell": 30}}

    def test_phase2_cells_are_full_and_shuffled(self):
        js = G.jobs("phase2", 7, self.config)
        self.assertEqual(len(js), 4 * 2 * 30)
        cells = {}
        for j in js:
            a = j["argv"]
            key = (a[a.index("--dispersion") + 1], a[a.index("--flush") + 1])
            cells[key] = cells.get(key, 0) + 1
        self.assertEqual(set(cells.values()), {30})
        firsts = [j["argv"][j["argv"].index("--dispersion") + 1] for j in js[:16]]
        self.assertGreater(len(set(firsts)), 1, "dispersion batched")

    def test_same_seed_same_jobs(self):
        self.assertEqual(G.jobs("phase1", 3, self.config), G.jobs("phase1", 3, self.config))
        self.assertNotEqual(G.jobs("phase1", 3, self.config), G.jobs("phase1", 4, self.config))

    def test_jobs_are_runner_jobs_with_unique_blocks(self):
        js = G.jobs("phase1", 1, self.config)
        self.assertEqual(len(js), 4 * 20)
        self.assertEqual(len({j["argv"][j["argv"].index("--block") + 1] for j in js}), len(js))
        for j in js:
            self.assertEqual(set(j), {"id", "arm", "minutes", "argv", "env"})
            self.assertEqual(j["arm"], "testbed")
            self.assertEqual(j["argv"][0], "v2/harness/run_block.py")

    def test_dryrun_covers_every_condition(self):
        js = G.jobs("dryrun", 1, self.config)
        covered = set()
        for j in js:
            a = j["argv"]
            covered |= {c.id for c in C.for_phase(int(a[a.index("--phase") + 1]),
                                                   block_index=int(a[a.index("--block-index") + 1]))}
            self.assertIn("--dry-run", a)
        self.assertEqual(covered, {c.id for c in C.CONDITIONS if c.phase in (1, 2)})   # phase 3: the home dry run

    def test_phase2_argv_unchanged_by_the_home_network(self):
        # the argv phase 2's first blocks ran with (2026-12-07), before phase 3's conditions existed
        root, nmap = C.BY_ID["p2.zhen.root"], C.BY_ID["p2.nmap.user.T4"]
        self.assertEqual(root.argv(), ["sudo", "-n", C.ZHEN, "scan", "--cidr", "192.168.64.0/24", "--iface",
                                       "bridge100", "--discovery-only", "--json", "--quiet", "--no-color",
                                       "--reach-percentile", "0.97", "--first-scan-wait", "2s", "--ipv6-window", "0"])
        self.assertEqual(nmap.argv(nmap_xml="x.xml"), [C.NMAP, "-sn", "192.168.64.0/24", "-oX", "x.xml", "--reason",
                                                       "-T4"])
        self.assertEqual(C.BY_ID["p3.zhen.default"].argv()[2:6], ["--cidr", "10.10.30.0/24", "--iface", "en0"])
        self.assertEqual(C.BY_ID["p3.nmap.root.T5"].argv(nmap_xml="x")[:4], ["sudo", "-n", C.NMAP, "-sn"])
        self.assertEqual(C.BY_ID["p3.nmap.root.T5"].argv(nmap_xml="x")[4], "10.10.30.0/24")


if __name__ == "__main__":
    unittest.main()
