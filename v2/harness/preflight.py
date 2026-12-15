#!/usr/bin/env python3
"""Everything a block touches on the mini, checked without scanning. Run as a job (so as `zhenstudy`, with its
grants), queued first by every pin (LEDGER 2026-12-07: the first three phase 2 blocks stopped on a helper that had
never run on the mini).

    python3 v2/harness/preflight.py              testbed and home checks; exit 1 if any fails
    python3 v2/harness/preflight.py --home-only  without the testbed's two checks (its address and `netbed2 status`):
                                                 phase 3's pins, once phase 2 no longer needs the VMs (LEDGER 2026-12-11)

Prints one line per check and a JSON summary. Reads the home network's address and the Wi-Fi state but sends
nothing on any network.
"""

from __future__ import annotations

import ipaddress
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

import conditions as C  # noqa: E402
import home as H  # noqa: E402
import run_block as B  # noqa: E402
import run_home as RH  # noqa: E402


def checks(home_only=False):
    out = []

    def check(name, ok, detail=""):
        out.append({"check": name, "ok": bool(ok), "detail": str(detail)[:300]})

    prov = B.provenance()
    check("frozen binary", prov["binary_matches_freeze"], (prov["binary_sha256"] or "")[:16])
    check("repo clean", not prov["repo_dirty"], (prov["repo_commit"] or "")[:7])
    # /usr/bin/python3 is Apple's shim: it runs the Command Line Tools' (or Xcode's) interpreter, which is what
    # sys.executable names. The point is "not Homebrew's" (runner.sh: Python.app loses hardware addresses).
    apple = sys.executable.startswith(("/usr/bin/", "/Library/Developer/CommandLineTools/", "/Applications/Xcode"))
    check("python is Apple's, not Homebrew's", apple, sys.executable)
    for binary in sorted({C.ZHEN, C.NMAP, "/usr/sbin/tcpdump", B.ARP, "/usr/bin/wdutil"}):
        code = subprocess.run(["sudo", "-n", "-l", binary], capture_output=True).returncode
        check(f"sudo -n {Path(binary).name}", code == 0, binary)
    check("thermal readable", B.thermal_level() is not None, B.thermal_level())
    check("neighbour table readable", B.text([B.ARP, "-an"]) is not None)
    for d in (B.DATA, B.CAPTURES):
        check(f"writable {d}", os.access(d, os.W_OK), d)

    # testbed
    if not home_only:
        scanner = B.scanner_address()
        check(f"testbed address on {C.IFACE}", bool(scanner), scanner)
        p = subprocess.run([sys.executable, str(B.NETBED2), "status"], capture_output=True, text=True)
        check("netbed2 status", p.returncode == 0,
              (p.stdout or p.stderr).strip().splitlines()[-1:] if p.returncode else "")

    # home network
    address = RH.home_address()
    inside = bool(address) and ipaddress.ip_address(address) in ipaddress.ip_network(C.HOME_CIDR)
    check(f"home address on {C.HOME_IFACE} in home.cidr", inside, "yes" if inside else (address or "none"))
    runner_view = B.text(["ipconfig", "getifaddr", C.HOME_IFACE])
    check("the runner's own home check sees the same address", runner_view == address,
          "same" if runner_view == address else f"ipconfig says {runner_view!r}")
    priv = H.PRIVATE
    try:
        st = priv.stat()
        check("private folder mode 700, writable", stat.S_IMODE(st.st_mode) == 0o700 and os.access(priv, os.W_OK),
              oct(stat.S_IMODE(st.st_mode)))
        salt = H.ensure_salt()
        check("salt", len(salt) == 64, f"salt_id {H.salt_id(salt)}")
    except OSError as error:
        check("private folder", False, error)
    wifi, _ = H.wifi_covariate()
    check("wdutil runs", wifi["status"] in ("ok", "not_applicable"), f"{wifi['status']}: {wifi.get('reason')}")
    ntp = RH.ntp_offset()
    check("NTP offset known", ntp is not None, ntp)
    code = subprocess.run(["tcpdump", "--version"], capture_output=True).returncode
    check("tcpdump present", code == 0)
    return out, wifi


def main():
    home_only = "--home-only" in sys.argv[1:]
    out, wifi = checks(home_only)
    for c in out:
        print(f"{'ok  ' if c['ok'] else 'FAIL'} {c['check']}{': ' + c['detail'] if c['detail'] else ''}", flush=True)
    failed = [c["check"] for c in out if not c["ok"]]
    print(json.dumps({"preflight": "passed" if not failed else "failed", "failed": failed, "home_only": home_only,
                      "wifi": wifi}), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
