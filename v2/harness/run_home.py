#!/usr/bin/env python3
"""The home network: one priming scan (S8) or one phase 3 block (S9). One job each, inside `home.window` only.

    python3 v2/harness/run_home.py priming --night 2026-12-09 --slot 0 [--dry-run]
    python3 v2/harness/run_home.py block --block p3-n01-s0 --seed 123 --night 2026-12-16 --slot 0 [--dry-run]

PROTOCOL-v2 §4. Priming: `p3.zhen.default`'s argv once, into the live store, no flush (history built by use; LEDGER
2026-12-07, JC: three a night, one per slot). A block:

    check the window, the home address, NTP; copy one snapshot of the store priming built
    flush the neighbour table once (flush per block: the first run is cold, the rest warm, each recorded)
    for condition in shuffled(PHASE3):
        cooldown; wait out thermal pressure; the window still open and the address still home, or the block stops
        the Wi-Fi covariate (`wdutil`); start the capture on en0; run, timed here; stop the capture
        who sent on the wire (the pseudo-ground truth's capture half); parse; check
        the full record to the private folder; the allow-listed, hashed record to data/

Everything that names a household device stays in the private folder (`home.PRIVATE`): artifacts, nmap's output,
pcaps, the stores, the full records. `data/` gets only what `home.py` builds and `home.assert_clean` passes.
`--dry-run` (the home dry run) writes under `data/dryrun/home/` and the private `dryrun/`, never analysed, with its
own store. Runs under Apple's `/usr/bin/python3`, as the runner starts it.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import random
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
REPO = V2.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(V2 / "runner"))

import conditions as C  # noqa: E402
import home as H  # noqa: E402
import record as R  # noqa: E402
import run_block as B  # noqa: E402  the testbed block's helpers: provenance, flush, thermal, store lines
import window as W  # noqa: E402
import zhen as Z  # noqa: E402
from harness import capture as study1_capture  # noqa: E402
from harness import runners as study1_runners  # noqa: E402

CIDR, IFACE = C.HOME_CIDR, C.HOME_IFACE
#: Minutes a run may take, for the in-block window check: a run that could not finish inside the window
#: does not start (§7: "the window check refused or interrupted it").
RUN_MINUTES = 5


def home_address():
    """The mini's address on `home.interface`, from `ifconfig` (as `run_block.scanner_address`)."""
    m = B.INET_LINE.search(B.text(["ifconfig", IFACE]) or "")
    return m.group(1) if m else None


def parse_sntp(out):
    """The offset in seconds from `sntp`'s last line ("-0.015979 +/- 0.044703 time.apple.com 17.253.12.37"), as
    runner.sh reads it; None if there is none."""
    lines = [l for l in (out or "").splitlines() if l.strip()]
    try:
        return float(lines[-1].split()[0]) if lines else None
    except ValueError:
        return None


def ntp_offset(tries=3):
    """`sntp`, up to three tries: one failed answer (seen 2026-12-07, the preflight) must not stop a home block."""
    for attempt in range(tries):
        try:
            p = subprocess.run(["sntp", "-t", "3", "time.apple.com"], capture_output=True, text=True, timeout=15)
            offset = parse_sntp(p.stdout)
        except (OSError, subprocess.TimeoutExpired):
            offset = None
        if offset is not None:
            return offset
        time.sleep(2)
    return None


def check_window(minutes, ntp):
    code, verdict = W.decide("home", minutes, ntp)
    return code == 0, verdict


def paths(dry):
    """(committed data dir, private dir) for this kind of job."""
    if dry:
        return B.DATA / "dryrun" / "home", H.PRIVATE / "dryrun"
    return B.DATA / "home", H.PRIVATE / "home"


def require_home(salt):
    address = home_address()
    if not address or ipaddress.ip_address(address) not in ipaddress.ip_network(CIDR):
        raise SystemExit(f"{IFACE} is {address or 'down'}, not in {CIDR}: not the home network")
    return address, H.hashed(salt, address)


def common(kind, block_id, dry, salt):
    return {"schema_version": R.SCHEMA_VERSION, "study": 2, "kind": kind, "phase": 3, "block_id": block_id,
            "job": os.environ.get("ZHEN_STUDY2_JOB"), "dry_run": dry, "written_at": B.now_iso(),
            "salt_id": H.salt_id(salt)}


def write_both(private_out, data_out, full, committed):
    """The full record to the private folder; the committed one to data/, only once it is clean."""
    H.assert_clean(committed, CIDR)
    problems = R.validate(committed)
    if problems:
        raise SystemExit(f"invalid committed record: {problems}")
    private_out.parent.mkdir(parents=True, exist_ok=True)
    with open(private_out, "a") as f:
        f.write(json.dumps(full, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    R.append(data_out, committed)


def scan_zhen(cond, store, raw_dir, run_id):
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": os.environ.get("HOME", "/var/empty"), "LANG": "C",
           "ZHEN_HISTORY": str(store)}
    argv = cond.argv()
    code, out, err, secs, t0, t1 = Z.run(argv, env=env)
    if Z.sudo_refused(code, err):
        raise SystemExit(f"`sudo -n` refused zhen for {run_id}: {err.strip()[:200]}")
    (raw_dir / f"{run_id}.zhen.json").write_text(out)
    (raw_dir / f"{run_id}.zhen.err").write_text(err)
    parsed, warnings = Z.parse(out, privilege=cond.privilege, flags=cond.flags)
    return argv, code, secs, t0, t1, parsed, warnings


# ── priming ───────────────────────────────────────────────────────────────────────────────────────────────────

def priming(args):
    salt = H.ensure_salt()
    data_dir, private = paths(args.dry_run)
    raw = private / "priming" / args.night
    raw.mkdir(parents=True, exist_ok=True)
    store = private / "history.ndjson"
    ntp = ntp_offset()
    ok, verdict = check_window(RUN_MINUTES, ntp)
    if not ok:
        raise SystemExit(f"the window refused the priming scan: {verdict['why']}")
    _, scanner_h = require_home(salt)
    prov = B.provenance()
    if not prov["binary_matches_freeze"]:
        raise SystemExit(f"{C.ZHEN} is not the frozen binary ({prov['binary_sha256']})")
    if prov["repo_dirty"] and not args.dry_run:
        raise SystemExit("the repo has uncommitted changes")
    cond = C.BY_ID["p3.zhen.default"]
    block_id = f"priming-{args.night}-s{args.slot}"
    run_id = f"{block_id}-{uuid.uuid4().hex[:8]}"
    lines_before = B.store_lines(store)
    thermal = B.wait_cool()
    argv, code, secs, t0, t1, parsed, warnings = scan_zhen(cond, store, raw, run_id)
    reach = parsed.get("reach") or {}
    base = common("priming_scan", block_id, args.dry_run, salt)
    committed = {**base, "run_id": run_id, "night": args.night, "slot": args.slot,
                 "condition": cond.as_record(), "argv": H.committed_argv(argv, CIDR, private),
                 "exit_status": code, "wall_clock_seconds": float(secs), "started_at_unix": float(t0),
                 "finished_at_unix": float(t1), "thermal": thermal, "ntp_offset_seconds": ntp,
                 "zone": prov["zone"], "utc_offset": prov["utc_offset"], "scanner": scanner_h,
                 "binary_sha256": prov["binary_sha256"], "repo_commit": prov["repo_commit"],
                 "store": {"lines_before": lines_before, "lines_after": B.store_lines(store),
                           "history_samples_read": reach.get("history_samples")},
                 "parsed": H.project_zhen(salt, parsed, CIDR),
                 "warnings": [H.scrub_text(salt, w, CIDR) for w in warnings]}
    full = {**committed, "argv": argv, "raw_parsed": parsed, "store_path": str(store)}
    write_both(private / "priming.ndjson", data_dir / "priming.ndjson", full, committed)
    print(f"priming {block_id}: exit {code}, {len(parsed.get('addresses') or [])} hosts, {secs:.2f}s, store "
          f"{lines_before} -> {B.store_lines(store)} lines"
          f"{' warnings: ' + '; '.join(committed['warnings']) if warnings else ''}", flush=True)
    return 0 if code == 0 and parsed.get("ok") else 1


# ── a phase 3 block ───────────────────────────────────────────────────────────────────────────────────────────

def block(args):
    salt = H.ensure_salt()
    data_dir, private = paths(args.dry_run)
    raw, stores, caps = (private / d / args.block for d in ("raw", "stores", "captures"))
    for d in (raw, stores, caps):
        d.mkdir(parents=True, exist_ok=True)
    out_data, out_private = data_dir / "phase3.ndjson", private / "phase3.ndjson"
    if B.block_already_recorded(out_data, args.block):
        raise SystemExit(f"block {args.block} already has records: a re-run takes a new block id")

    ntp_start = ntp_offset()
    ok, verdict = check_window(RUN_MINUTES * len(C.PHASE3), ntp_start)
    if not ok:
        raise SystemExit(f"the window refused the block: {verdict['why']}")
    scanner, scanner_h = require_home(salt)
    prov = B.provenance()
    if not prov["binary_matches_freeze"]:
        raise SystemExit(f"{C.ZHEN} is not the frozen binary ({prov['binary_sha256']})")
    if prov["repo_dirty"] and not args.dry_run:
        raise SystemExit("the repo has uncommitted changes: what ran could not be reproduced")
    order = list(C.for_phase(3))
    random.Random(args.seed).shuffle(order)
    B.require_root(order, False)

    live = private / "history.ndjson"
    if not B.store_lines(live):
        raise SystemExit(f"no primed store at {live}: priming has not run")
    snapshot = stores / "snapshot.ndjson"
    shutil.copyfile(live, snapshot)
    first_flush = B.flush()
    base = common("home_block", args.block, args.dry_run, salt)
    committed_prov = {k: prov.get(k) for k in ("repo_commit", "repo_dirty", "binary_sha256", "binary_matches_freeze",
                                               "freeze_tag", "nmap_version", "python_version", "sw_vers", "build",
                                               "model", "zone", "utc_offset", "user")}
    block_rec = {**base, "seed": args.seed, "night": args.night, "slot": args.slot, "flush_policy": "block",
                 "order": [c.id for c in order], "provenance": committed_prov, "scanner": scanner_h,
                 "ntp_offset_seconds": ntp_start, "window": verdict,
                 "store": {"sha256": B.sha256(snapshot), "lines": B.store_lines(snapshot)},
                 "flush_at_start": first_flush}
    write_both(out_private, out_data, {**block_rec, "scanner_address": scanner, "provenance_full": prov},
               block_rec)
    print(f"block {args.block}: night {args.night} slot {args.slot}, seed {args.seed}"
          f"{' (dry run)' if args.dry_run else ''}\n  order: {' '.join(c.id for c in order)}", flush=True)

    for index, cond in enumerate(order):
        if index:
            time.sleep(args.cooldown)
        thermal = B.wait_cool()
        ok, verdict = check_window(RUN_MINUTES, ntp_start)
        if not ok:
            raise SystemExit(f"the window closed before run {index} ({cond.id}): {verdict['why']}")
        if home_address() != scanner:
            raise SystemExit(f"{IFACE}'s address changed before run {index}: the block stops")
        run_id = f"{args.block}-{index:02d}-{uuid.uuid4().hex[:8]}"
        cache_state = "cold" if index == 0 else "warm"
        table = B.neighbour_table()
        wifi, wifi_raw = H.wifi_covariate()
        (raw / f"{run_id}.wdutil.txt").write_text(wifi_raw or "")

        history = {"state": cond.history}
        if cond.tool == "zhen":
            store = stores / f"{run_id}.history.ndjson"
            shutil.copyfile(snapshot, store)
            history.update(lines_before=B.store_lines(store))
        xml = raw / f"{run_id}.nmap.xml"
        cap = study1_capture.Capture(interface=IFACE, pcap_path=caps / f"{run_id}.pcap", filter_expr=f"net {CIDR}")
        try:
            cap.start()
        except study1_capture.CaptureFailed as error:
            raise SystemExit(f"capture failed to start for {run_id}: {H.scrub_text(salt, error, CIDR)}")
        try:
            if cond.tool == "zhen":
                argv, code, secs, t0, t1, parsed, warnings = scan_zhen(cond, store, raw, run_id)
            else:
                argv = cond.argv(nmap_xml=xml)
                nm = study1_runners.run_nmap(argv, raw_dir=raw, run_id=run_id, xml_path=xml)
        finally:
            capture_full = cap.stop()
        if capture_full["status"] != "ok":
            raise SystemExit(f"capture failed for {run_id}: {H.scrub_text(salt, capture_full.get('error'), CIDR)}")
        if cond.tool == "zhen":
            history.update(lines_after=B.store_lines(store))
            warnings += B.run_checks(cond, parsed)
            projected = H.project_zhen(salt, parsed, CIDR)
        else:
            code, secs, t0, t1 = nm["exit_status"], nm["wall_clock_seconds"], nm["started_at_unix"], nm["finished_at_unix"]
            parsed, warnings = dict(nm["parsed"]), []
            projected = H.project_nmap(salt, parsed, CIDR)
        sent = H.read_senders(capture_full["path"], CIDR, scanner)
        capture = {"status": "ok", "bytes": capture_full.get("bytes"), "sha256": B.sha256(capture_full["path"]),
                   "wire": H.project_wire(salt, capture_full.get("wire")),
                   "senders": sorted(H.hashed(salt, a) for a in sent[0]) if sent else None,
                   "scanner_arp_requests": sent[1] if sent else None}

        exclusion = None
        if code != 0:
            exclusion = "timeout" if code == -9 else "nonzero_exit"
        elif not parsed.get("ok"):
            exclusion = "unparseable"
        elif cond.tool == "zhen" and cond.root and not capture["scanner_arp_requests"]:
            exclusion = "no_arp_from_scanner"
        rec = {**common("home_run", args.block, args.dry_run, salt), "run_id": run_id, "index": index,
               "night": args.night, "slot": args.slot, "flush_policy": "block", "condition": cond.as_record(),
               "argv": H.committed_argv(argv, CIDR, private), "cache_state": cache_state,
               "neighbour_table": {"entries": table["entries"]}, "history": history, "thermal": thermal, "wifi": wifi, "exit_status": code, "wall_clock_seconds": float(secs),
               "wall_clock_source": "harness_monotonic", "started_at_unix": float(t0), "finished_at_unix": float(t1),
               "binary_sha256": B.sha256(C.ZHEN) if cond.tool == "zhen" else None, "parsed": projected,
               "capture": capture, "warnings": [H.scrub_text(salt, w, CIDR) for w in warnings],
               "exclusion": exclusion}
        full = {**rec, "argv": argv, "raw_parsed": parsed, "capture_full": capture_full,
                "senders_raw": sorted(sent[0]) if sent else None}
        write_both(out_private, out_data, full, rec)
        print(f"  {index} {cond.id:18s} {cache_state:4s} {secs:7.2f}s  {len(projected.get('found') or [])} found, "
              f"{len(capture['senders'] or [])} senders, wifi {wifi['status']}"
              f"{' EXCLUDED ' + exclusion if exclusion else ''}"
              f"{' warnings: ' + '; '.join(rec['warnings']) if warnings else ''}", flush=True)

    ntp_end = ntp_offset()
    print(f"block {args.block} done: {len(order)} runs; NTP {ntp_start} -> {ntp_end}", flush=True)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("priming")
    p.add_argument("--night", required=True)
    p.add_argument("--slot", type=int, required=True)
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("block")
    p.add_argument("--block", required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--night", required=True)
    p.add_argument("--slot", type=int, required=True)
    p.add_argument("--cooldown", type=float, default=5.0)
    p.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    return priming(args) if args.what == "priming" else block(args)


if __name__ == "__main__":
    sys.exit(main())
