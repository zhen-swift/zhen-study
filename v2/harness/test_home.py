#!/usr/bin/env python3
"""The home network's helpers: the salted hash, the leak guard, the projections, the pseudo-ground truth's capture
half, the Wi-Fi covariate, the home designs. No network, no clock.

    .venv/bin/python -m unittest v2/harness/test_home.py
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "runner"))
sys.path.insert(0, str(HERE.parents[1]))

import conditions as C  # noqa: E402
import generate as G  # noqa: E402
import home as H  # noqa: E402
import record as R  # noqa: E402
import zhen as Z  # noqa: E402

CIDR = "10.10.30.0/24"
SALT = b"0" * 64
CONFIG = json.loads((HERE.parent / "config.json").read_text())


def home_artifact():
    """g9's scan 4 (a real 0.8.1 artifact), moved onto the home subnet, with a MAC and an address in free text."""
    a = json.loads((HERE / "fixtures" / "g9-4.json").read_text().replace("192.168.64.", "10.10.30."))
    a["degradations"] = [{"stage": "discovery", "recoverable": True,
                          "reason": "10.10.30.7 (52:55:55:ab:cd:ef) answered late"}]
    return json.dumps(a)


class Hash(unittest.TestCase):
    def test_one_spelling_one_hash(self):
        self.assertEqual(H.hashed(SALT, "aa:b:cc:d:ee:f"), H.hashed(SALT, "AA:0B:CC:0D:EE:0F"))
        self.assertEqual(H.hashed(SALT, "10.10.30.7"), H.hashed(SALT, "10.10.30.7"))
        self.assertNotEqual(H.hashed(SALT, "10.10.30.7"), H.hashed(b"1" * 64, "10.10.30.7"))
        self.assertRegex(H.hashed(SALT, "10.10.30.7"), r"^h-[0-9a-f]{16}$")

    def test_salt_made_once(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = H.ensure_salt(d), H.ensure_salt(d)
            self.assertEqual(a, b)
            self.assertEqual(len(a), 64)
            self.assertEqual((Path(d) / "salt").stat().st_mode & 0o777, 0o600)


class Guard(unittest.TestCase):
    def test_leaks_found_anywhere(self):
        self.assertTrue(H.leaks({"a": ["x", {"10.10.30.4": 1}]}, CIDR))           # a key
        self.assertTrue(H.leaks({"e": "host 10.10.30.4 is up"}, CIDR))             # free text
        self.assertTrue(H.leaks({"m": "52:55:55:ab:cd:ef"}, CIDR))
        self.assertEqual(H.leaks({"t": "192.168.64.4", "v": "1.2.3.4", "c": "<home.cidr>"}, CIDR), [])
        with self.assertRaises(SystemExit):
            H.assert_clean({"x": "10.10.30.9"}, CIDR)

    def test_scrub_text(self):
        out = H.scrub_text(SALT, "10.10.30.7 (52:55:55:ab:cd:ef) via 8.8.8.8", CIDR)
        self.assertEqual(H.leaks(out, CIDR), [])
        self.assertIn("8.8.8.8", out)
        self.assertIn(H.hashed(SALT, "10.10.30.7"), out)

    def test_committed_argv(self):
        argv = C.BY_ID["p3.nmap.root.T5"].argv(nmap_xml="/p/x.xml")
        self.assertEqual(H.leaks(H.committed_argv(argv, CIDR, "/p"), CIDR), [])
        self.assertIn("<home.cidr>", H.committed_argv(argv, CIDR, "/p"))


class Projection(unittest.TestCase):
    def test_zhen_projection_is_clean_and_valid(self):
        cond = C.BY_ID["p3.zhen.default"]
        parsed, warnings = Z.parse(home_artifact(), flags=())
        self.assertTrue(parsed["ok"])
        p = H.project_zhen(SALT, parsed, CIDR)
        self.assertEqual(H.leaks(p, CIDR), [])
        self.assertEqual(len(p["found"]), len(parsed["addresses"]))
        self.assertEqual(p["found"], sorted(H.hashed(SALT, a) for a in parsed["addresses"]))
        rec = {"schema_version": R.SCHEMA_VERSION, "study": 2, "kind": "home_run", "phase": 3, "block_id": "p3-n01-s0",
               "job": "j", "dry_run": False, "written_at": "t", "salt_id": H.salt_id(SALT), "run_id": "r", "index": 0,
               "night": "2026-12-16", "slot": 0, "condition": cond.as_record(),
               "argv": H.committed_argv(cond.argv(), CIDR, "/p"), "cache_state": "cold", "history": {},
               "thermal": {}, "wifi": {"status": "not_applicable"}, "exit_status": 0, "wall_clock_seconds": 2.0,
               "wall_clock_source": "harness_monotonic", "started_at_unix": 1.0, "finished_at_unix": 3.0,
               "binary_sha256": "x", "parsed": p, "capture": {"status": "ok"}, "warnings": [], "exclusion": None}
        self.assertEqual(R.validate(rec), [])
        self.assertIs(H.assert_clean(rec, CIDR), rec)
        rec["parsed"] = dict(p, found=["10.10.30.4"])
        self.assertTrue(R.validate(rec))                                          # raw address in found: invalid

    def test_nmap_projection(self):
        parsed = {"ok": True, "addresses": ["10.10.30.1", "10.10.30.20"],
                  "reasons": {"10.10.30.1": "arp-response", "10.10.30.20": "arp-response"},
                  "tool_self_reported_seconds": 2.1}
        p = H.project_nmap(SALT, parsed, CIDR)
        self.assertEqual(H.leaks(p, CIDR), [])
        self.assertEqual(set(p["reasons"]), set(p["found"]))

    def test_wire_projection_hashes_tables(self):
        w = H.project_wire(SALT, {"status": "ok", "arp_requests": 3, "arp_replies_by_sender": {"10.10.30.1": 2}})
        self.assertEqual(H.leaks(w, CIDR), [])
        self.assertEqual(w["arp_requests"], 3)


class Senders(unittest.TestCase):
    LINES = [
        "00:00:01.0 ARP, Request who-has 10.10.30.9 tell 10.10.30.100, length 28",          # the scanner asks
        "00:00:01.1 ARP, Reply 10.10.30.9 is-at 52:55:55:ab:cd:ef, length 46",            # .9 answers
        "00:00:01.2 IP 10.10.30.12.5353 > 224.0.0.251.5353: 0 PTR (QM)?",                 # mDNS from .12
        "00:00:01.3 IP 10.10.30.100 > 10.10.30.44: ICMP echo request, id 1, seq 1",       # the scanner probes .44
        "00:00:01.4 ARP, Request who-has 10.10.30.100 tell 10.10.30.1, length 46",         # the router asks
        "00:00:01.5 IP 192.168.1.5.80 > 10.10.30.100.5000: Flags [S.]",                     # outside the network
    ]

    def test_senders_not_targets(self):
        seen, scanner_arp = H.senders(self.LINES, CIDR, "10.10.30.100")
        self.assertEqual(seen, {"10.10.30.9", "10.10.30.12", "10.10.30.1"})
        self.assertEqual(scanner_arp, 1)


class Wifi(unittest.TestCase):
    ASSOCIATED = """
————————————————————————————————————————————————————————————————————
NETWORK
    Primary IPv4         : en0 (Ethernet / 0A1B2C3D)
————————————————————————————————————————————————————————————————————
WIFI
    MAC Address          : 52:55:55:ab:cd:ef (hw=52:55:55:ab:cd:ef)
    Interface Name       : en1
    Power                : On [On]
    Op Mode              : STA
    SSID                 : HomeNet
    BSSID                : 52:55:55:00:11:22
    RSSI                 : -52 dBm
    CCA                  : 23 %
    Noise                : -94 dBm
    Tx Rate              : 573.0 Mbps
    Security             : WPA3 Personal
    PHY Mode             : 11ax
    Channel              : 5g149/80
————————————————————————————————————————————————————————————————————
BLUETOOTH
    Power                : On
"""
    OFF = """WIFI
    Interface Name       : en1
    Power                : Off [Off]
    Op Mode              : None
    SSID                 : None
    Channel              : None
BLUETOOTH
"""

    def test_associated(self):
        w = H.parse_wdutil(self.ASSOCIATED)
        self.assertEqual(w["status"], "ok")
        self.assertEqual(w["channel_utilisation_percent"], 23.0)
        self.assertEqual(H.leaks(w, CIDR), [])
        self.assertNotIn("ssid", w)
        self.assertNotIn("HomeNet", json.dumps(w))

    def test_off_is_not_applicable(self):
        w = H.parse_wdutil(self.OFF)
        self.assertEqual(w["status"], "not_applicable")
        self.assertIn("off", w["reason"].lower())
        w = H.parse_wdutil(self.OFF.replace("Channel              : None", "CCA                  : 0 %\n    Channel              : None"))
        self.assertIsNone(w["channel_utilisation_percent"])                        # the mini, 2026-12-07


class Ntp(unittest.TestCase):
    def test_parse_sntp(self):
        import run_home
        self.assertEqual(run_home.parse_sntp("-0.015979 +/- 0.044703 time.apple.com 17.253.12.37\n"), -0.015979)
        self.assertEqual(run_home.parse_sntp("sntp: noise\n+0.002 +/- 0.01 time.apple.com 1.2.3.4\n"), 0.002)
        self.assertIsNone(run_home.parse_sntp(""))
        self.assertIsNone(run_home.parse_sntp("sntp: Exchange failed: timed out\n"))


class Designs(unittest.TestCase):
    def test_priming_one_per_slot_per_night(self):
        js = G.home_jobs("priming", 1, CONFIG, "2026-12-09")
        self.assertEqual(len(js), CONFIG["home"]["priming_nights"] * CONFIG["home"]["slots_per_night"])
        self.assertEqual(len({(j["night"], j["slot"]) for j in js}), len(js))
        self.assertEqual(js[-1]["night"], "2026-12-15")
        self.assertTrue(all(j["arm"] == "home" and "--dry-run" not in j["argv"] for j in js))

    def test_phase3_blocks_spread_over_slots(self):
        js = G.home_jobs("phase3", 1, CONFIG, "2026-12-16")
        self.assertEqual(len(js), CONFIG["home"]["blocks"])
        self.assertEqual(len({(j["night"], j["slot"]) for j in js}), len(js))
        self.assertEqual({j["slot"] for j in js}, set(range(CONFIG["home"]["slots_per_night"])))
        self.assertEqual(js[-1]["night"], "2026-12-25")

    def test_homedry_is_dry_and_runs_priming_before_its_first_block(self):
        js = G.home_jobs("homedry", 1, CONFIG, "2026-12-08")
        self.assertTrue(all("--dry-run" in j["argv"] for j in js))
        self.assertEqual(sorted(j["id"] for j in js), [j["id"] for j in js])      # name order is run order
        self.assertEqual(js[0]["argv"][1], "priming")
        self.assertEqual([j["slot"] for j in js], [0, 0, 1, 2])

    def test_home_jobs_sort_before_testbed_jobs(self):
        # the runner takes the first job that may run now, in name order: home jobs first inside the window
        self.assertLess("home-p3-n01-s0", "phase2-0001-p2-d1-block-007")
        self.assertLess("0000-preflight", "home-dry-0-priming")


if __name__ == "__main__":
    unittest.main()
