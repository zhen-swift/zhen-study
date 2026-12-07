#!/usr/bin/env python3
"""Turns a phase's design into runner jobs: one job per block, in an order shuffled by a recorded seed.

    python3 v2/harness/generate.py phase1 --seed 20261119       → v2/jobs/phase1-20261119/
    python3 v2/harness/generate.py phase2 --seed …
    python3 v2/harness/generate.py dryrun --seed …              (S2's gate: one block of every condition)
    python3 v2/harness/generate.py pilot --seed …               (S6: the root contract, then one phase 2 block
                                                                 of every condition per dispersion)

The jobs are committed with the code that runs them; `/study-run` copies a folder into the runner's `queue/`,
where they run in name order. `design.json` beside them records the seed, the design and every job, so the order
can be regenerated and checked.

Phase 1: every dispersion × `config.json` → `phase1.blocks_per_cell` blocks, flush per run.
Phase 2: dispersion × cache (flush per run, flush per block) × `phase2.blocks_per_cell`, randomised across blocks,
never batched; nmap -T2 in every fourth block of a cell.

The home network (`arm: home`; each job names its `night` and `slot`, which `runner/window.py` holds it to):

    python3 v2/harness/generate.py homedry --seed … --start 2026-12-08    the home dry run: priming and a block in
                                                                         slot 0, priming in slot 1, a block in slot 2
    python3 v2/harness/generate.py priming --seed … --start 2026-12-09    S8: `home.priming_nights` nights, one scan
                                                                         per slot (LEDGER 2026-12-07, JC)
    python3 v2/harness/generate.py phase3 --seed … --start 2026-12-16     S9: `home.blocks` blocks, one per slot,
                                                                         `home.slots_per_night` a night
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
sys.path.insert(0, str(HERE))

import conditions as C  # noqa: E402

DISPERSIONS = (1, 5, 50, 500)
#: Seconds around each run that are not the tool: cooldown, flush, capture settles, the record. Sizing only.
OVERHEAD_SECONDS = 10.0
APPLY_SECONDS = 60.0
PHASES = {"phase1": (1,), "phase2": (2,), "dryrun": (1, 2), "pilot": (2,), "homedry": (3,), "priming": (3,),
          "phase3": (3,)}
HOME_DESIGNS = ("homedry", "priming", "phase3")
#: Minutes a home job may take, for the window check (window.py refuses a job that would end after the window).
PRIMING_MINUTES, HOME_BLOCK_MINUTES = 5, 20


def minutes(phase, block_index):
    runs = C.for_phase(phase, block_index=block_index)
    seconds = APPLY_SECONDS + sum(c.expected_seconds + OVERHEAD_SECONDS for c in runs)
    if any(c.history == C.PRIMED for c in runs):
        seconds += C.PRIMING_SCANS * (4.0 + OVERHEAD_SECONDS)
    return int(seconds // 60) + 1


def blocks(design, config):
    """The design's blocks as (phase, dispersion, flush, block_index, extra flags), before shuffling. Pure."""
    if design == "phase1":
        n = config["phase1"]["blocks_per_cell"]
        return [(1, d, "run", i, ()) for d in DISPERSIONS for i in range(n)]
    if design == "phase2":
        n = config["phase2"]["blocks_per_cell"]
        return [(2, d, f, i, ()) for d in DISPERSIONS for f in ("run", "block") for i in range(n)]
    if design == "dryrun":
        # Every condition once, real tools; zhen as root stubbed until its line exists (S5). -T2 included.
        # The second phase 2 block takes the other cache policy, so the warm path runs too.
        return [(1, 500, "run", 0, ("--dry-run",)), (2, 500, "run", 0, ("--dry-run", "--stub-root")),
                (2, 50, "block", 1, ("--dry-run", "--stub-root"))]
    if design == "pilot":
        # PROTOCOL-v2.md section 6: one block of every phase 2 condition at each dispersion, flush per run, index 0
        # so -T2 runs too. Real tools and zhen's real root line; records go to data/pilot/, never into the analysis.
        return [(2, d, "run", 0, ("--pilot",)) for d in DISPERSIONS]
    raise ValueError(design)


def jobs(design, seed, config):
    rng = random.Random(seed)
    todo = blocks(design, config)
    rng.shuffle(todo)
    out = []
    for n, (phase, d, flush, index, extra) in enumerate(todo, 1):
        # Dry-run blocks carry the seed, so a re-run's records are told apart from an earlier one's.
        block = f"p{phase}-d{d}-{flush}-{index:03d}" + (f"-dry{seed}" if "--dry-run" in extra else "") + \
            (f"-pilot{seed}" if "--pilot" in extra else "")
        job_id = f"{design}-{n:04d}-{block}"
        out.append({
            "id": job_id, "arm": "testbed", "minutes": minutes(phase, index),
            "argv": ["v2/harness/run_block.py", "--phase", str(phase), "--block", block, "--dispersion", str(d),
                     "--flush", flush, "--seed", str(rng.randrange(2 ** 31)), "--block-index", str(index), *extra],
            "env": {"ZHEN_STUDY2_JOB": job_id},
        })
    if design == "pilot":
        # Before any block: the study contract with zhen as root (row 5 on the root scan, row 7). Name order puts
        # it first; the runner runs jobs in name order.
        out.insert(0, {"id": f"{design}-0000-contract-root", "arm": "testbed", "minutes": 20,
                       "argv": ["v2/harness/contract.py", "--root"],
                       "env": {"ZHEN_STUDY2_JOB": f"{design}-0000-contract-root"}})
    return out


def night_after(start, n):
    import datetime
    return (datetime.date.fromisoformat(start) + datetime.timedelta(days=n)).isoformat()


def home_jobs(design, seed, config, start):
    """The home designs' jobs, each pinned to its night and slot. Pure."""
    rng = random.Random(seed)
    slots = config["home"]["slots_per_night"]
    run_home = "v2/harness/run_home.py"

    def priming_job(job_id, night, slot, dry):
        return {"id": job_id, "arm": "home", "minutes": PRIMING_MINUTES, "night": night, "slot": slot,
                "argv": [run_home, "priming", "--night", night, "--slot", str(slot), *(["--dry-run"] if dry else [])],
                "env": {"ZHEN_STUDY2_JOB": job_id}}

    def block_job(job_id, block, night, slot, dry):
        return {"id": job_id, "arm": "home", "minutes": HOME_BLOCK_MINUTES, "night": night, "slot": slot,
                "argv": [run_home, "block", "--block", block, "--seed", str(rng.randrange(2 ** 31)), "--night", night,
                         "--slot", str(slot), *(["--dry-run"] if dry else [])],
                "env": {"ZHEN_STUDY2_JOB": job_id}}

    if design == "homedry":
        return [priming_job("home-dry-0-priming", start, 0, True),
                block_job("home-dry-1-block", f"p3-dry{seed}-s0", start, 0, True),
                priming_job("home-dry-2-priming", start, 1, True),
                block_job("home-dry-3-block", f"p3-dry{seed}-s2", start, 2, True)]
    if design == "priming":
        return [priming_job(f"home-priming-n{n + 1:02d}-s{s}", night_after(start, n), s, False)
                for n in range(config["home"]["priming_nights"]) for s in range(slots)]
    if design == "phase3":
        blocks = config["home"]["blocks"]
        if blocks % slots:
            raise ValueError(f"home.blocks {blocks} is not a whole number of nights of {slots} slots")
        return [block_job(f"home-p3-n{n + 1:02d}-s{s}", f"p3-n{n + 1:02d}-s{s}", night_after(start, n), s, False)
                for n in range(blocks // slots) for s in range(slots)]
    raise ValueError(design)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("design", choices=("phase1", "phase2", "dryrun", "pilot", *HOME_DESIGNS))
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--start", help="home designs: the first night, YYYY-MM-DD (the local date its window opens)")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    if (args.design in HOME_DESIGNS) != bool(args.start):
        ap.error("--start is for the home designs, and they need it")
    config = json.loads((V2 / "config.json").read_text())
    out = args.out or V2 / "jobs" / f"{args.design}-{args.seed}"
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} exists: a generated design is never overwritten")
    out.mkdir(parents=True)
    js = home_jobs(args.design, args.seed, config, args.start) if args.start else jobs(args.design, args.seed, config)
    for j in js:
        (out / f"{j['id']}.json").write_text(json.dumps(j, indent=1) + "\n")
    (out / "design.json").write_text(json.dumps({
        "design": args.design, "seed": args.seed, "generator": "v2/harness/generate.py",
        "config": {k: config.get(k) for k in ("phase1", "phase2", "testbed", "home")}, "start": args.start,
        "conditions": [c.id for c in C.CONDITIONS if c.phase in PHASES[args.design]],
        "jobs": len(js), "minutes": sum(j["minutes"] for j in js),
        "order": [j["id"] for j in js]}, indent=1) + "\n")
    print(f"{len(js)} jobs, ~{sum(j['minutes'] for j in js) / 60:.1f} h, in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
