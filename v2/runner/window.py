#!/usr/bin/env python3
"""May a job of this arm start now?  Exit 0 = go, 1 = not now (try later), 2 = refused (the job is wrong).

    python3 v2/runner/window.py <home|testbed> <minutes> [<ntp-offset-seconds> [<night> [<slot>]]]

A home job may name its `night` (YYYY-MM-DD, the local date its window opens) and its `slot` (0-based, the window
split into `home.slots_per_night` equal parts). Before them it waits; once its slot (or, with no slot, its window)
has closed it is refused, so a missed night is never run on a later one. Reads v2/config.json. The clock is the mini's own local zone, whatever it is set to. Prints one JSON line with
the decision, the zone and the UTC offset, which the runner appends to its log. Standard library only.
"""
import json, sys, time
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text())


def _minutes(hhmm):
    return sum(int(x) * m for x, m in zip(hhmm.split(":"), (60, 1)))


def slot_bounds(night, slot, cfg=CFG):
    """The epoch instants a job's night (and slot) open and close, in the local zone."""
    w = cfg["home"]["window"]
    start, stop = _minutes(w["start"]), _minutes(w["end"])
    length = stop - start if stop > start else stop + 24 * 60 - start
    y, mo, d = (int(x) for x in night.split("-"))
    opens = time.mktime((y, mo, d, start // 60, start % 60, 0, 0, 0, -1))
    if slot is None:
        return opens, opens + length * 60
    n = cfg["home"]["slots_per_night"]
    if not 0 <= slot < n:
        raise ValueError(f"slot {slot} is not in 0..{n - 1}")
    each = length * 60 / n
    return opens + slot * each, opens + (slot + 1) * each


def decide(arm, minutes, ntp, ts=None, cfg=CFG, night=None, slot=None):
    ts = time.time() if ts is None else ts
    lt, lt_end = time.localtime(ts), time.localtime(ts + minutes * 60)
    out = {"arm": arm, "now": time.strftime("%Y-%m-%dT%H:%M:%S%z", lt), "zone": lt.tm_zone,
           "utc_offset": time.strftime("%z", lt), "minutes": minutes, "ntp_offset_s": ntp}

    def done(code, why):
        out.update(decision={0: "go", 1: "wait", 2: "refused"}[code], why=why)
        return code, out

    if arm == "testbed":
        return done(0, "testbed runs at any time")
    if arm != "home":
        return done(2, f"unknown arm {arm!r}")
    if minutes <= 0 or minutes > 24 * 60:
        return done(2, f"job length {minutes} min is not plausible")

    if night:
        out.update(night=night, slot=slot)
        try:
            opens, closes = slot_bounds(night, slot, cfg)
        except ValueError as error:
            return done(2, f"night {night!r} slot {slot!r}: {error}")
        what = f"night {night}" + (f" slot {slot}" if slot is not None else "")
        if ts < opens:
            return done(1, f"{what} opens at {time.strftime('%Y-%m-%dT%H:%M%z', time.localtime(opens))}")
        if ts >= closes:
            return done(2, f"{what} closed at {time.strftime('%Y-%m-%dT%H:%M%z', time.localtime(closes))}: missed, "
                           f"never run on a later night")

    limit = cfg["clock"]["max_ntp_offset_seconds"]
    if ntp is None or abs(ntp) > limit:
        return done(1, f"NTP offset {ntp} s is unknown or over {limit} s")
    if lt.tm_gmtoff != lt_end.tm_gmtoff:
        return done(1, "the UTC offset changes during this job (daylight saving); not tonight")

    w = cfg["home"]["window"]
    start = sum(int(x) * m for x, m in zip(w["start"].split(":"), (60, 1)))
    stop = sum(int(x) * m for x, m in zip(w["end"].split(":"), (60, 1)))
    now = lt.tm_hour * 60 + lt.tm_min + lt.tm_sec / 60
    if stop <= start:                       # crosses midnight, e.g. 22:00-04:00
        stop += 24 * 60
        if now < start:
            now += 24 * 60
    if start <= now and now + minutes <= stop:
        return done(0, f"inside {w['start']}-{w['end']} local")
    return done(1, f"outside {w['start']}-{w['end']} local, or would end after it")


def parse_ntp(text):
    """The runner's NTP offset argument: a number, or None (unknown) for anything else. `sntp` now and then prints
    a line that is not an offset (one starting `}`, LEDGER 2026-12-11); unknown waits, as an empty reading does."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return None if value != value else value


if __name__ == "__main__":
    arm, minutes = sys.argv[1], float(sys.argv[2])
    ntp = parse_ntp(sys.argv[3]) if len(sys.argv) > 3 else None
    night = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] not in ("", "null") else None
    slot = int(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] not in ("", "null") else None
    code, out = decide(arm, minutes, ntp, night=night, slot=slot)
    print(json.dumps(out))
    sys.exit(code)
