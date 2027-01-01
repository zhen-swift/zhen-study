# Study 2 — ledger

Append-only. Format in `BRIEF.md`. Times are the mini's local time, with its UTC offset.

## 2026-11-02 · setup · plan written
What: run contract (`RUN.md`), brief (`BRIEF.md`), mini setup (`mini/SETUP.md`), review-PR layout (`REVIEW-PR.md`),
agent wrapper and permissions (`agent/`). Decided with JC 2026-10-31 and 2026-11-02; every decision is in `RUN.md`.

## 2026-11-06 · setup · the repository starts itself
What: `START.md` replaces `mini/SETUP.md`. One prompt on a fresh mini clones this repository and follows it; the
frozen binary comes from the release `study2-binary` by checksum; no SSH and no copying by hand. The agent and the
collection run as LaunchDaemons under `zhenstudy`, so nobody has to be logged in. Decided with JC; `RUN.md` dated.

## 2026-11-06 · setup · build from source, 0.8.1
What: the binary is built on the mini from zhen-core 0.8.1 (`b6636fa63d5e906a727139a2547490a30fbf0bda`) by `START.md`, not carried over from the
MacBook. Decision (JC): a hand-carried build can't be traced to its source; a public commit, a recorded recipe and
a checksum taken before phase 1 can. 0.8.1 over 0.8.0: the published release, same scan behaviour, carries the
compiler fix the mini's newer Swift may need. G9's flag checks re-run on the testbed in S2.

## 2026-11-18 · setup · the Mac mini's network and clock
What: the home LAN is now `home.cidr` (renumbered from `10.10.20.0/24`); the mini's address is fixed by a
DHCP reservation on the router. The mini's zone is `America/Mexico_City`, which has no daylight-saving
time, so the DST-night skip is gone. `PLAN.md`, `RUN.md`, `BRIEF.md`, `START.md`, the hub rule and
`run_block.py`'s `--cidr` default now say so. Decision (JC): the plans follow the machine. Study 1's records keep
`10.10.20.0/24`, where they were measured.

## 2026-11-19 · setup · Claude off the mini; settings in config.json
What: Claude runs only on the MacBook and reaches the mini over SSH (`Mini/scripts/mini`). The mini runs a plain job
runner (`runner/`, LaunchDaemon `dev.zhen.study2.runner`) with no Claude, no tokens and no GitHub sign-in; data
comes back with `/study-sync`. `config.json` now holds the home network, the window, slot and block counts: the
window is on the mini's own clock, whatever its zone, and daylight-saving nights are skipped by checking the UTC
offset, not by date. `STEPS.md` replaces `BRIEF.md`, `SETUP.md` replaces `START.md`, `agent/` is removed, and the
freeze is a merge, not a comment. Decision (JC): Claude stays on the machine with the Touch ID key; the plans
follow the machine instead of naming it.

## 2026-11-19 · setup · leftovers from the 2026-11-18 run
What: `SETUP.md` now opens with every item the old-design `/study-start` run may have left on the mini, each with
exactly one outcome: keep (`zhenstudy`, its grant, the built binary if its record checks out), move (`build.json`),
or remove (Claude Code, the token folder, the old clone, `gh`, MacTeX, any old daemons). Anything not named is
listed, not acted on. Decision (JC): no ambiguity for the setup to resolve by itself.

## 2026-11-18 · S0 · gate passed
What: `/study-setup` made the mini match `SETUP.md` (20:50–21:00 `-0600`). Every 2026-11-18 leftover has its
outcome in `v2/mini/MACHINE.md`; the old run's binary was kept, its `build.json` checking out. `frozen-binary-v2.json`
is now the record of zhen-core 0.8.1 (`b6636fa`), sha256 `e10ac616…94b1`, equal to the installed file's, and
supersedes the 2026-10-17 record of 0.8.0. Setup grant removed, `sudo -n true` fails; runner `running`, queue
empty.  ·  Evidence: `v2/mini/MACHINE.md`, `v2/frozen-binary-v2.json`, hub `Mini/.run/2026-11-18-2050…2059-*.sh`
·  Decision (JC): Homebrew `zhen` 0.9.0 (tap `zhen-swift/zhen`), which `SETUP.md` does not name, stays on the
mini; the harness calls the frozen binary by its full path.

## 2026-11-18 · S0 · runner reads its repo's commit
What: as `zhenstudy`, git refused `repo/` (owned by the admin account: "dubious ownership"), so `runner.sh` would log
`"repo":"none"` and `harness/provenance.py` would fail every job on `git status`. `runner.sh` now exports
`safe.directory` for `repo/` as command-scope git config, which jobs inherit. Tested on the mini against a repo
owned by another user.  ·  Evidence: `v2/runner/runner.sh`  ·  Decision (JC): fix it now, before any job runs;
the mini gets it when `/study-run` pins the repo.

## 2026-11-18 · S1 · the ladder, the image, the code
What: `v2/testbed/` builds study 2's four segments by importing study 1's `testbed/` (unchanged). Ladder per
dispersion d ∈ {1, 5, 50, 500}: study 1's delays scaled in log space, `500 · (s/500)^(ln d / ln 500)`, 0.1 ms;
500× is study 1's exactly, 1× is 500 ms everywhere. Composition is study 1's. Image pinned: Ubuntu 24.04 arm64
`release-20261017`, `sha256:50e24e1f…348e`. The machines are built and measured by runner jobs as `zhenstudy`;
records go to the runner's `data/testbed/`, and `applied.json` names what is on the segment now.  ·  Evidence:
`v2/testbed/README.md`, `v2/testbed/test_ladder.py` (16 pass)  ·  Decision (JC): the slowest host stays at 500 ms
and only the spread changes, so dispersion is not confounded with the slowest round trip; the testbed is built
through the runner.

## 2026-11-19 · S1 · gate failed, twice for the host, not the design
What: calibration put all four manifests inside 2%, but after the rebuild all four verify runs failed (08:09–08:26
`-0600`). (1) Some responders came back late by min(half the netem delay, ~10 ms): +0.48 ms at 1 ms, +4.9 at 10,
+10.1 at 25 and above. It came and went per responder, so calibration had absorbed it and the rebuild moved it. The
runner's plist said `ProcessType Background`; the job and lima's host agents ran at priority 4 (darwinbg), whose
timer wake-ups macOS coalesces late by that rule. (2) The neighbour table read empty: Homebrew's `python3` runs as
`Python.app`, and macOS hides hardware addresses from an app without Local Network permission and from everything
it starts (`arp -an` and `netstat -rnl` from it show none, from a shell all of them).  ·  Evidence:
`v2/testbed/manifests/2026-11-19-attempt-1-background/`, `v2/testbed/README.md` (Attempt 1)  ·  Decision (JC,
"fix what you need"): the runner runs `ProcessType Interactive`, since a study that measures timing must not run its
instruments, or the scanners under test, in background policy. `netbed2.py` refuses to build or measure from
background policy, records `host_conditions` with every result, fails a calibration that corrects more than 1 ms,
and reads the neighbour table as root (`arp` is in `zhenstudy`'s grant). For S2: the harness reads the neighbour
table the same way and needs the same fix. Every `netbed2.py` job also leaves background policy itself at start (`setpriority(PRIO_DARWIN_PROCESS)`, checked, recorded as `host_conditions.at_start`), so the testbed does not wait on the plist being reinstalled, which needs root. Rebuild, recalibrate, re-verify.

## 2026-11-19 · S1 · a job cannot leave launchd's background policy
What: `netbed2.py` now calls `setpriority(PRIO_DARWIN_PROCESS, 0, 0)` at start. It clears `taskpolicy -b`, but under
the runner (plist still `ProcessType Background`) the status job of 11:31 `-0600` stayed at priority 4 (rc 0), with the
five host agents at 4. So the plist must be reinstalled as root before any testbed job; the jobs refuse until then.
Also fixed: `status` lost its `machines` and `bridge100` keys to a misplaced comment, and now compares the
neighbour table as root and from Python over the whole segment.  ·  Evidence: the mini's
`data/testbed/status-20261119-113138.json`  ·  Decision: none new; JC's root step `Mini/.run/2026-11-19-1100-runner-interactive.sh`
in the hub.

## 2026-11-19 · S1 · background was not the cause; the sleeping CPU is
What: with the runner `Interactive` (JC reinstalled the plist, 11:4x `-0600`) and every job and host agent at priority
31, all four calibrations (s1b-03…06, 11:44–12:12) still met the extra delay, now on more responders, and the 1 ms guard
failed all four. The cleaner law: the delivered delay is netem's plus min(half of netem's, ~10 ms), following netem
down through calibration (16.18 ms set gives +8.1). The virtualization processes had been at 31 in attempt 1 too, so
background policy was never the mechanism; the 2026-11-19 entries above that say so are wrong about the cause. What
fits: each machine has two virtual CPUs and study 1's spinner keeps one busy; the other sleeps, and a sleeping VZ
virtual CPU is woken by a host timer that fires late by that rule. Responders whose packets land on it are late. The
neighbour-table fix is confirmed (as root: hardware addresses; from Python: none).  ·  Evidence: the mini's
`failed/s1b-03…06-configure-*.log`, `data/testbed/status-20261119-114409.json`  ·  Decision ("fix what you need"):
one virtual CPU per machine (`lima-responder.yaml` `cpus: 1`), and study 1's spinner at `SCHED_IDLE` so the CPU never
sleeps and the spinner yields to all real work; same host cost (one busy core per machine). `Interactive` stays: a
timing study should not run its scanners in background policy either. Rebuild, recalibrate, re-verify.

## 2026-11-19 · S1 · gate passed
What: one virtual CPU per machine (`a18772b`). Rebuild, then calibration of all four ladders (s1c, 12:15–12:39 `-0600`):
every responder within 0.4% of design, the largest correction 0.135 ms (the 1 ms guard never tripped), cold first
contact 2.00× the round trip. Then a second full rebuild and apply + verify of each (s1d, 12:39–12:55): **all four
passed**, worst error 0.6% (500×), 0.19% (50×), 0.014% (5×), 0.007% (1×), against 10%; 10/10 hardware addresses in
the host's neighbour table (read as root), distinct, agreeing with the guests; every job at priority 31, machines
`cpus: 1`, spinner `SCHED_IDLE`.  ·  Evidence: `v2/data/testbed/d{1,5,50,500}.json`,
`v2/data/testbed/verify-d*-20261119-12*.json`, `v2/runs/s1c-*`, `v2/runs/s1d-*`  ·  Decision: none new. S1 → S2.

## 2026-11-19 · sync · S1's records
What: `/study-sync` copied the runner's `data/` (26 testbed records: 9 current, 11 of attempt 1, 6 of attempt 2) and
`logs/runner.ndjson`, 28 done and 14 failed job records with logs, to `v2/data/` and `v2/runs/`. Failures: attempt 1's
four verifies (08:09–08:26, extra delay); attempt 2's status (11:31, a `status` bug since fixed) and five jobs refused as
background policy (11:32–11:34, the guard working); attempt 2's four calibrations (11:50–12:12, the 1 ms guard). Privacy
check: the first scan found the MacBook's LAN address (attempt 1's `who`) and the mini's bridge hardware address in
attempt 2's status; both redacted in the copies, the VMs' lima addresses rewritten as hashes; rescan clean. Also: the
mini's bridge address had been used as a fixture in `test_ladder.py` (`173a7ab`, pushed); replaced, though it stays in
history. `v2/testbed/manifests/2026-11-19-attempt-1-background/` (committed in `173a7ab`, VM addresses unhashed) stays as
written; from here `v2/data/testbed/` is where testbed records live.

## 2026-11-19 · S2 · jobs run under Apple's python3; zhen cannot read the neighbour table on macOS 27
What: (1) `runner.sh` now starts jobs with `/usr/bin/python3` (3.9.6; all study code parses and its tests pass under
3.9): under it, a job reads the full neighbour table without root (s2-00-status, 13:13 `-0600`: 11 entries, equal to
root's). (2) The study-contract job (`v2/harness/contract.py`, a port of zhen-core 0.8.1's `verify-reach-testbed.sh
g9`, s2-01-contract, 13:19) found zhen blind to it anyway: every device `mac: null`, the neighbour watch's dump 0 bytes
(`largest_dump_bytes: 0`, 44 polls, `resolved: 0`), every host `probe_reply` only, r06 (tcp-only) and r08 (silent)
not found. Row 5 (`neighbor_resolved`) fails. (3) Isolated with `v2/harness/diag/llinfo.c`, zhen's exact read
(`sysctl NET_RT_FLAGS/RTF_LLINFO`) and nothing else, built with `cc` (ad hoc signed, like zhen): **a 0-byte dump on
macOS 27.2.1 in every context tried** (mini over SSH, mini under Apple's python3, MacBook from Claude's shell), while
Apple's `/usr/sbin/arp -an` beside it lists 14 (mini) and 4 (MacBook) entries with hardware addresses. macOS 27
appears to withhold the link-layer table from non-Apple binaries. zhen-core's own comment
(`NeighborTable.swift`) says the cache "is readable even when the Local Network permission has been denied"; on this
macOS it is not. Not changed since 0.8.1 on zhen-core `main` (0.9.0 included). Untested: whether root, or a process
with Local Network permission, gets the table.  ·  Evidence: the mini's `data/contract/g9-20261119-131949/`,
`data/testbed/status-20261119-131312.json`, `v2/harness/diag/llinfo.c`  ·  Decision: none. Changing zhen-core or the
frozen binary is outside this step (`STEPS.md`, *Never*); the study's options go to JC.

## 2026-11-19 · S2 · the core fix JC chose does not work; nothing a non-Apple binary starts sees the table
What: JC chose "fix core, re-freeze". The fix (zhen-core branch `fix/arp-tool-fallback`, `2145e8c`, on
`release/0.8.x` cut at 0.8.1; pushed, no PR, not released): when the sysctl comes back empty, read the table through
`/usr/sbin/arp -an`. Built on the mini and run once on the testbed as `jc-mini` (14:30 `-0600`, outside the study):
the fallback ran (`table_source: arp_tool`) and `arp`, started by zhen, printed **0 bytes**; every device still had
no MAC. On the MacBook, `arp` spawned by zhen's test binary also printed 0 bytes while `arp` from the shell listed 4.
Further: a Developer ID–signed build of `llinfo.c` also gets a 0-byte dump (signing is not the key); from Homebrew's
python, `arp` behind one or two Apple shells (`sh -c '…; true'`, forced fork) still prints nothing. What fits every
observation: on macOS 27 a non-Apple executable is the responsible process for itself and everything it starts, and
the link-layer table is withheld unless that process holds Local Network permission, which a command-line tool in a
launchd job cannot be granted. Apple binaries under Apple parents (a shell, `/usr/bin/python3`, the runner) see it.
Untested: root.  ·  Evidence: `Mini/.run/2026-11-19-1430-zhen-0.8.2-precheck.sh` (hub), zhen-core `2145e8c`
·  Decision: none; back to JC. No zhen-core release is made from this branch.

## 2026-11-19 · S2 · root reads the neighbour table; unprivileged zhen is measured as macOS 27 leaves it
What: JC ran `llinfo.c` (zhen's exact read) on the mini, as `jc-mini` and with `sudo`: unprivileged, a 0-byte dump;
as root, 716 bytes, 5 entries, all 5 with a hardware address, equal to `arp`'s 5. So on macOS 27 the link-layer
table is withheld from a non-Apple binary unless it runs as root. zhen's root conditions (phase 2's H3 root run,
phase 3's zhen root) keep their neighbour evidence; every unprivileged zhen condition loses it, whatever zhen does.
·  Evidence: `v2/harness/diag/2026-11-19-llinfo-as-root.txt`, `v2/harness/diag/llinfo.c`
·  Decision (Claude, as announced to JC before the test, JC to overrule): (1) The unprivileged conditions are measured
as they behave on macOS 27, not worked around; the withheld table is a finding of the study, stated wherever an
unprivileged result appears. (2) G9 row 5 (`neighbor_resolved`) cannot pass unprivileged on this OS. S2's gate takes
rows 1–4, 6 and 8 on the testbed, and records row 5's unprivileged failure with this cause; row 5 is re-run **as
root** with the frozen binary once JC adds the root line (S5), and must pass before the pilot (S6). The gate is
moved, not dropped. (3) Carried to the freeze (S5), because the protocol is not frozen yet: H7 (the default reaches
recall 1.00 cold) and phase 1's recall ceiling were written for a zhen that sees the table. Without it, the
tcp-only and silent responders (r06, r08) were not found in the contract run, so the unprivileged default's
ceiling on the testbed is 8 of 10. Phase 1 measures that ceiling; `PROTOCOL-v2.md` restates H7 against it or as a
root-run hypothesis, and says why, before the freeze.

## 2026-11-19 · S2 · the harness, and phase 1's block count
What: the harness port in `v2/harness/` (`conditions.py`, `zhen.py`, `record.py`, `run_block.py`, `generate.py`,
`check.py`; decisions in `v2/harness/README.md`), 22 tests passing under `/usr/bin/python3` 3.9 against three
artifacts the frozen binary wrote (`fixtures/`). `config.json` gains `phase1.blocks_per_cell: 20` (it had none;
the generator needs it): 80 phase 1 blocks, ~18 conditions each. `contract.py` now leaves row 5 out of `passed`
with the reason recorded in every contract file (decision of the entry above). Dry-run jobs generated with seed
20261119 (`v2/jobs/dryrun-20261119/`): one phase 1 block, two phase 2 blocks (flush per run with -T2, flush per
block), every condition once, zhen as root stubbed.  ·  Evidence: this commit
·  Decision (Claude, JC to overrule before the freeze): 20 blocks per phase 1 cell, because phase 1 never enters a
hypothesis test and 20 blocks × 10 responders gives 200 host trials per condition and dispersion, enough to tell
P97 from P99 near recall 1 at ~6 h of machine time. pcaps stay on the mini outside `data/`.

## 2026-11-19 · S2 · dry run, first pass: one false warning, fixed; dry run re-generated
What: the first dry-run blocks on `73dc547` ran end to end on the mini (phase 2 d50 flush per block, 11 runs; phase 1
d500, 18 runs): testbed applied, five priming scans, flushes, a capture per run, nmap as root and as user, zhen as
root stubbed. One warning, from the harness's own check, not from zhen: it expected an empty store to give
`first_scan: true` under every reach policy, and 0.8.1 reports it only under `history` (learned and fixed runs
report false). Fixed in `run_block.run_checks`, with tests. These blocks do not count for the gate, which needs a
dry run with no warning on the code that will collect; `v2/jobs/dryrun-2026111902/` re-runs all three (dry-run
block ids now carry the seed).  ·  Evidence: the mini's `data/dryrun/`, jobs `dryrun-0001…`, `dryrun-0002…`

## 2026-11-19 · sync · S2's dry runs and contract runs
What: `/study-sync` copied the runner's `data/` (both dry-run passes: phase 1 1 + 1 blocks, phase 2 2 + 2 blocks, 18 + 24
runs per pass, with raw zhen artifacts, nmap XML and stderr; the two contract runs `g9-20261119-131949` and
`g9-20261119-164343`; testbed `applied.json` and one status) and `logs/runner.ndjson` (102 lines), with every `done/`
and `failed/` job record and log, to `v2/data/` and `v2/runs/`. No failed job in S2. Privacy check: the rsync first
overwrote the committed, hashed testbed copies with the mini's raw VM addresses; the write-once ones were restored
from git and `applied.json` rewritten. The VMs' lima addresses in nmap's root XML (the phase 2 raw folders) and the
testbed files were rewritten as `vm-` hashes, and the mini's bridge address in `status-20261119-131312.json` as
`redacted-host-mac`. Rescan of every synced and every tracked file under `v2/data/` and `v2/runs/`: no hardware
address, no address in the home network. The rewritten raw copies differ from the mini's bytes; no record hashes
them (records hash pcaps, stores and manifests only).

## 2026-11-19 · S2 · gate passed
What: the S2 gate. (1) The dry run `v2/jobs/dryrun-2026111902/` on `a7202ea`, every condition through the runner on the
mini: phase 1 d500 flush per run (18 conditions), phase 2 d50 flush per block (11) and d500 flush per run with -T2
(13), 31 conditions, 42 runs, all three jobs in `done/`. `check.py --blocks dry2026111902` on the synced records: 0
problems and warnings, 0 exclusions. (2) `test_harness.py`: 25 tests pass under `/usr/bin/python3` 3.9. (3) zhen-core's
study contract on the testbed against the frozen binary (`data/contract/g9-20261119-164343/`): rows 1, 1w, 1u, 1i, 2,
3, 4, 6 and 8 met; row 5 fails and is deferred to the root run after S5, before S6 (entry "root reads the table").
Seen in the dry run, single runs and not results: unprivileged nmap at -T2 took 1,538 s and 2,275 s for 10 of 10
hosts, and nmap root at -T2 447 s; a phase 2 block with -T2 therefore runs about 50 min, without it about 3 min.
·  Evidence: `v2/data/dryrun/`, `v2/runs/dryrun-000{1,2,3}-*-dry2026111902.*`, `v2/data/contract/`
·  Next: S3, phase 1 collection (`/study-run phase1`).

## 2026-11-19 · S3 · phase 1 queued
What: phase 1's 80 jobs (20 blocks per dispersion × 4, flush per run, 18 conditions each), generated by
`v2/harness/generate.py phase1 --seed 348798216` (seed drawn with `secrets`), committed in `v2/jobs/phase1-348798216/`
with `design.json`, and queued on the mini from `repo/` pinned to `17f9320` (hub script `Mini/.run/2026-11-19-1900-s3-phase1.sh`,
output in the mini's `~/admin-runs/`). Testbed jobs, so they start now; the generator's estimate is ~9.3 h. The first
job (`phase1-0001-p1-d1-run-014`) was running 20 s after queuing, zone CST, offset -0600.  ·  Evidence: `v2/jobs/phase1-348798216/`, commit 17f9320

## 2026-11-20 · sync · phase 1
What: `/study-sync` copied the runner's `data/` (new: `data/phase1/`, 1,520 rows in `runs.ndjson` = 80 block and
1,440 run records; 1,440 raw zhen artifacts with stderr; the history store each run used, 87 MB uncompressed, ~7 MB
gzipped) and `logs/runner.ndjson` (+160 lines), with the 80 phase 1 job records and logs, to `v2/data/` and
`v2/runs/`. No failed job. Privacy check: the rsync again overwrote the committed, hashed copies of earlier records
(testbed and the dry runs' nmap XML) with the mini's raw ones; restored from git, and `testbed/applied.json`'s VM
addresses hashed. Phase 1's files hold no hardware address (unprivileged zhen sees none on macOS 27). Rescan of every
synced and every tracked file under `v2/data/` and `v2/runs/`: no hardware address, no address in the home network.
·  Evidence: `v2/data/phase1/`, `v2/runs/phase1-*`

## 2026-11-20 · S3 · gate passed
What: phase 1 complete. 80 jobs from `v2/jobs/phase1-348798216/`, all in `done/`, none failed or skipped, run
2026-11-19 17:46–22:18 (mini's clock, -0600; ~4.5 h against the generator's 9.3 h estimate). 72 cells (4 dispersions ×
18 conditions), 20 runs each. `check.py v2/data/phase1/runs.ndjson`: 0 problems and warnings, 0 exclusions. Every
block at repo `17f9320`, clean, binary matching the freeze; no dry or stubbed run; every run cold (flush per run).
·  Evidence: `v2/data/phase1/runs.ndjson`  ·  Next: S4, phase 1 analysis.

## 2026-11-21 · S4 · gate passed
What: phase 1's analysis. `v2/analysis/phase1.py` (numpy and matplotlib only, exact pins in
`v2/analysis/requirements.txt`, Python 3.12; study 1 never pinned its stack and its `.venv` is gone) writes
`v2/phase1/REPORT.md`, `v2/phase1/cells.csv` and four figures (PDF and PNG) in `v2/figures/phase1/`, in study 1's
greyscale style. `phase1.py --check` regenerates into a temp dir and compares bytes: byte-identical on three
consecutive runs. REPORT.md sha256 `ecc9a1bf…`, cells.csv `cc191ae8…`. Four cells recomputed by hand from the raw
records with independent code match `cells.csv`. Privacy: no hardware or home address in the outputs, the PDFs'
decompressed streams included.
Findings (exploratory; nothing here is a hypothesis test):
- Unprivileged zhen finds 8 of 10 responders at most. r06 (tcp-only) and r08 (silent) were never found in 1,440
  runs, though their ARP replies were on the wire in every run: macOS 27's withheld neighbour table, as measured.
- P90, P97 and P99 cannot be told apart on the testbed: every paired difference in hosts found has a 95% interval
  containing 0, and median times are within 8 ms. All three derive the same ~1.0 s expected wait, and the scan
  ends at the sweep's own reply tail (srtt + 4·rttvar, capped at 2 s), not at the percentile's wait.
- A fixed 2 s is the smallest wait that found every reachable responder in ≥ 95% of first scans at every
  dispersion; 1.5 s falls short at 1× (0.80), and every miss is r10, the 15%-loss responder.
- Primed history makes no difference to hosts found. It costs 130–280 ms at 1×–50× and saves ~600 ms at 500×.
Proposal for the freeze, JC's to decide: keep P97; `--first-scan-wait 2s`, a flag phase 1 never ran, so the pilot
checks it; restate H7 against the 8 reachable responders, or as a root-run hypothesis.
Decision (Claude, disclosed): the decision rules are in `phase1.py`'s docstring, written after a first look at the
cell means and before any interval was computed. The first percentile rule compared the spread of the means with
the smallest per-cell interval half-width; that half-width is 0 whenever a percentile found every host in every
run, so the rule called a one-host-in-twenty difference distinct and picked P90 on noise. Replaced, before
anything was committed, with paired per-block intervals, which is what the rule's wording meant. Both versions
are described in the docstring.  ·  Evidence: `v2/phase1/`, `v2/figures/phase1/`, `v2/analysis/`
·  Next: S5, the freeze (`PROTOCOL-v2.md`).

## 2026-12-02 · S5 · the freeze drafted
What: `v2/PROTOCOL-v2.md`, on branch `study2`, for the freeze PR. Phase 2 and 3's history-policy zhen conditions pass
`--reach-percentile 0.97 --first-scan-wait 2s` (`FROZEN_REACH` in `v2/harness/conditions.py`); `zhen.py` now warns
when a run's `run.reach.first_scan_wait_millis` disagrees with `--first-scan-wait`, and the stub echoes both flags
(26 tests pass under `/usr/bin/python3`). `p2.zhen.product` and `p2.zhen.learned` take neither. The root line in
`REVIEW-PR.md` gains `Defaults:zhenstudy env_keep += "ZHEN_HISTORY"`, which the harness README already required and
the template's command lacked (`visudo -c` parses it).  ·  Evidence: this commit
·  Decision (JC, 2026-12-02, on phase 1's proposal): (1) keep P97; 0.90 and 0.99 stay reachable from the CLI as
`--reach-percentile` (already in 0.8.1, no zhen change). (2) First-scan wait 2 s, as `--first-scan-wait 2s`, which
takes any duration. (3) H7 restated against the eight responders that answer ICMP echo (R8), not made a root-run
hypothesis.
·  Decision (Claude, JC to overrule in the PR): H3 restated the same way, as parity on R8 with root's finds of r06
and r08 reported, not tested; H7's threshold is phase 1's own sufficiency rule, P(all R8) ≥ 0.95; the predictions
that H7 fails for the primed default at 50× and 500× and H8 fails at 1×–50× are written into the protocol before
phase 2; one α family of six (H1, H2, H3, H8, R1, R3), Holm within each; phase 2's analysis script is committed
before its first block.

## 2026-12-02 · S5 · the freeze
What: JC merged the freeze PR (zhen-swift/zhen-study#2) at 10:40 `-0600`, squashed to `2636356`; tagged
`study2/protocol-frozen` (annotated, on `2636356`, pushed). `PROTOCOL-v2.md` is frozen from here; a change is an
amendment in its section 10. A tested zhen-root-against-nmap-root claim was offered before the merge and not added; zhen root's times
and recall are measured in every block and reported.  ·  Evidence: tag `study2/protocol-frozen`
·  Next: JC adds zhen's root line (the PR's command); then the study contract's row 5 as root, and the pilot
(`/study-run pilot`).

## 2026-12-02 · S6 · pilot queued
What: zhen's root line is on the mini (`/etc/sudoers.d/zhen-study2-zhen`, root:wheel 0440, 105 bytes, JC 10:42
`-0600`). The harness gains the pilot: `generate.py pilot` (the study contract with `--root` first, then one real
phase 2 block of every condition per dispersion, flush per run, block index 0 so -T2 runs), `run_block.py --pilot`
(writes under `data/pilot/`, never analysed), and `contract.py --root` (g9's row 7, zhen as root through `sudo -n`
with its own store, cold, after row 4; judges **5r**, row 5 on the root scan, as `neighbor_resolved` exactly as the
frozen protocol names it, and **7**: not the unprivileged engine, `ZHEN_HISTORY` kept through sudo). 27 tests pass.
Five jobs from `v2/jobs/pilot-675842771/` (seed drawn with `secrets`), ~4.2 h by the generator's estimate.
·  Evidence: `v2/jobs/pilot-675842771/`, this commit
·  Note, before any result: 0.8.1 as root sweeps ARP itself (`BPFSweep`), so the silent host may be reported as
`arp_reply` rather than `neighbor_resolved`. If 5r fails that way, it goes to JC; the check is not reworded.

## 2026-12-02 · S6 · root contract: the scans ran, the script fell over judging them
What: `pilot-0000-contract-root` (10:45–10:47 `-0600`, repo `86e1d7a`) ran all ten scans, the root one included, then
failed on `KeyError: 'passed'`: `judge_root` built its rows without the `passed` field. Fixed here, with a test
(28 pass). The saved artifacts (`data/contract/g9-20261202-104547/`) judged read-only on the mini with the
pinned code's `judge` and 5r/7 computed inline: rows 1, 1w, 1u, 1i, 2, 3, 4, 6, 8 ok (row 3's store-unchanged check
could not be recomputed afterwards and was taken as true); row 5 unprivileged fails as deferred; **5r ok**: as root
every one of the 10 responders is found and `neighbor_resolved` is present (r06 and r08); **7 ok**: engine
`composite` (`darwin-composite`, capabilities arp_sweep, icmp_sweep, neighbor_table), the root store written
where `ZHEN_HISTORY` named it (16,336 bytes), so the root line's `env_keep` works.
Seen, not judged: as root, r06 (tcp-only) and r08 (silent) also carry `probe_reply`, though neither answers an ICMP
echo, and r09/r10 carry no `arp_reply`. To be read against the pilot's captures before anything reports
`discovered_via` for root runs; H3 is judged on addresses found, not on how.
·  Evidence: the mini's `failed/pilot-0000-contract-root.log`, `data/contract/g9-20261202-104547/`
·  Next: the contract re-runs with this commit as its own job once the pilot's four blocks are done (the repo is
not re-pinned under a running block), so the gate's record is written by the script, not by hand.

## 2026-12-02 · S6 · root contract re-run queued now
What: on JC's word ("better to have all at hand"), the repo is re-pinned to this commit while the pilot's first block
runs, instead of waiting for the four blocks. Safe: from `86e1d7a` only `contract.py`, its test and this ledger
change; no block imports them and `runner.sh` is unchanged. `pilot-0000r-contract-root` (added by hand beside the
generated jobs, same argv as `pilot-0000`; `design.json` unchanged) sorts before the remaining blocks, so it runs
next. The running block keeps `86e1d7a` in its record; the blocks after it record this commit.

## 2026-12-02 · S6 · root contract passes; two pilot blocks stopped by thermal pressure; spinners idle between blocks
What: `pilot-0000r-contract-root` (11:03–11:05 `-0600`, repo `8f1249c`) ended clean, written by the script:
G9 rows 1, 1w, 1u, 1i, 2, 3, 4, 6, 8, 5r, 7 met (`data/contract/g9-20261202-110333/contract.json`).
`pilot-0001` (d5) and `pilot-0002` (d50, ended 11:21) each primed, then stopped on the harness's own rule: macOS
thermal pressure 2 ("heavy") for 900 s, so no timed run was taken. Phase 1 read 0 in all 1440 runs. At 13:24 the
level was still 2, load 5.9: the five testbed machines at 98–100 % of a core each, their spinners left on since
about 2026-11-23 with the queue mostly empty, plus the console session `jc-mini` (logged in since 2026-11-24,
against RUN.md's "nobody logged in") playing the Aerial wallpaper (~20 % of a core with WindowServer and the video
decoder). Screen sharing is on but idle. The runner was paused at 11:05. The thermal rule is unchanged.
·  Change (JC: "then do it"): `netbed2.py idle` stops each machine's spinner unit (`netbed-spin.service`); the
machines, their namespaces and shaping stay. `run_block.py` calls it when a block ends, however it ends. Every block
already begins with `apply`, which restarts the spinner (`prepare_machine`, as in phase 1), so what a block measures
is unchanged; between blocks the guest CPUs may sleep, which nothing measures. Tests 22 + 28 pass.
·  Jobs: `pilot-0000s-testbed-idle` now, to cool the mini; then `pilot-0001r` and `pilot-0002r`, same argv and seeds,
block ids suffixed `r1` so they do not reuse the failed attempts' priming stores. The failed attempts' block records
and stores stay in `data/pilot/` and are never analysed. The pilot resumes once thermal pressure reads 0.
·  JC: set the mini's wallpaper to a still picture (a scripted switch timed out, likely on an Automation prompt at
the console), AC on.

## 2026-12-02 · S6 · the pilot's four blocks stopped by thermal pressure again
What: the mini read thermal 0 from 15:02 to 15:12 with the spinners idle; the four blocks were queued at 15:13
(repo `0ac9c61`). `pilot-0001r` (d5) primed and took 9 timed runs at level 0 (15:14:22–15:18:41), then waited 900 s
and stopped at **level 4**; `pilot-0002r` (d50), `pilot-0003` (d500) and `pilot-0004` (d1) each primed and stopped
at level 2 (ended 15:50, 16:06, 16:22). After each, `netbed2.py idle` ran; at 21:15 the level was 0, load 0.8.
From level 0 to heavy within ~5 minutes of five busy guest CPUs plus scans; phase 1 took 1440 runs at level 0 with
the same machines and spinners, on the same macOS (27.2.1, installed 2026-11-18). The mini last booted ~2026-11-23.
·  Found: `wait_cool` waits with the spinners still running, so a block cannot cool while it waits. Not changed yet.
·  The 9 runs of `p2-d5-run-000-pilot675842771r1` are in `data/pilot/` and are never analysed.
·  Watcher error (mine): the poll meant to stop at the first failure read nothing under zsh (no word splitting) and
ran to its 6-hour limit; the failures were seen at 21:15, not 15:33.
·  Next: JC checks the mini physically (fan audible under load, vents, enclosure, anything on top or beside it).

## 2026-12-03 · S6 · code audit; the testbed's spinners run only around timed runs ("chunks")
Audit (JC: "I really don't think this is physical"): no code path adds host load beyond the design. Each testbed
machine has one virtual CPU, so the five can never take more than five host cores; captures stop in a `finally`;
nmap and zhen are waited child processes with timeouts; `apply` replaces the spinner and listeners rather than
adding to them. Phase 1 ran the same five spinners for 4.5 h (2026-11-19 17:46–22:18, 80 blocks, 1440 runs) with no
thermal wait at all; it ran only unprivileged zhen (1–3 s scans). Phase 2's blocks add nmap T2–T5 and zhen as root:
longer blocks, the same five cores. Found: `wait_cool` waited with the spinners on, so a block could not cool while
it waited.
Change (JC: "go for chunks first"): `netbed2.py spin` starts every machine's spinner (IDLE_INHIBITOR, as `apply`
does, nothing else touched), `idle` stops it, both on all machines at once. `run_block.py`: spinners on from
`apply` through priming, then off; per run: wait for thermal 0 (spinners off), `spin`, 10 s warm-up
(`SPIN_WARMUP`), flush, capture, run, `idle`. Each run record carries `spinner` (on, warm-up, off); `record.py`
rejects a run whose spinner did not start. Phase 1 ran with the spinners on throughout; phase 2 runs with them on
for each run plus 10 s: a difference in the apparatus between phases, to be named in the paper.
Check before the pilot: `netbed2.py verify --fresh-spinner 10` on d500 (it holds the 1 ms responder, the one a
late-waking CPU moves most): spinners off 60 s so every guest CPU sleeps, on, 10 s, then S1's gate unchanged
(±10 %). Pass: the four blocks are queued as `pilot-0020`–`0023` (block ids suffixed `c1`, same seeds). Fail: the
warm-up is not enough, and that goes to JC before anything else.
·  Tests: 23 testbed + 30 harness pass.

## 2026-12-04 · S6 · the cause: the mini's fan was not running; restarted, the testbed verifies, the pilot is queued
What: a read-only SMC reader (fan, power, temperatures; `~/thermdiag/` in the admin account, not part of the study)
sampled every 10 s. Before the restart (up since ~2026-11-23): fan 0 RPM with target 0 under load, while the
spinners ran at 500 % and the hottest sensor rose 47 → 68 °C in two minutes; system power only ~12 W, so the chip was
being held down. `verify --fresh-spinner 10` on d500 (07:01) then failed S1's gate: every responder +0.08 to +0.12 ms
against S1's ~0 (2026-11-19), so the 1 ms responders were 10–12 % off. A constant offset on every delay, the same in
all three rounds: the host, not the warm-up.
JC power-cycled the mini (~07:06; no one logged in at the console since). After it: fan 1000 RPM at idle, 1579 →
2595 RPM under the spinners, system power 34–36 W, thermal 0 throughout. The machines were started
(`pilot-0013-testbed-up`, queued under the name `pilot-0009-testbed-up.json` so it ran first), d500 applied, and
`verify --fresh-spinner 10` **met S1's gate**: r01/r02 1.001/0.992 ms, every responder within 0.4 % at p50 in the
last round, worst 4.5 % (`data/testbed/verify-d500-*.json`, 07:12).
So phase 1 (2026-11-19, before that boot) ran on a working fan; everything stopped by thermal pressure since ran on
one that was not turning. The spinners-per-run change stays (JC chose it; less heat, and the wait now cools).
·  Queued 07:13: `pilot-0020`–`0023` (d5, d50, d500, d1; block ids suffixed `c1`; repo `78a1a1c`).
·  Watch: whether the fan stays controlled through a whole block. A fan that stops again is a hardware fault.

## 2026-12-04 · sync · S6 pilot
What: `/study-sync` copied the runner's `data/` (new: `data/pilot/phase2/`, 71 rows in `runs.ndjson`; the root
contract's two runs `data/contract/g9-20261202-104547/` and `-110333/`; three testbed verifies, 2026-11-23 d1 and
2026-12-04 d500 ×2) and `logs/runner.ndjson` (+50 lines), with every job record and log since 2026-11-23, to `v2/data/`
and `v2/runs/`.
Rows: the four finished blocks (`pilot-0020`–`0023`, block ids `…c1`; d5, d50, d500, d1) have 14 rows each, a
block record and 13 runs. The other 15 rows come from the blocks stopped by thermal pressure on 2026-12-02 (`…r1`
d5: 10; the first d5, d50 ×2, d500, d1: 1 each). They stay in the file (records are write-once) and are not pilot
evidence: the gate is judged on the `c1` blocks only.
Failed, now in `v2/runs/failed/`: `pilot-0000-contract-root` (KeyError `passed` in the contract script; re-run as
`pilot-0000r`, passed); `pilot-0001`, `0002`, `0003`, `0004`, `0001r`, `0002r` (thermal pressure 2 or 4 for 900 s,
the stopped fan); `pilot-0011-testbed-verify-d500-fresh` (07:01, +0.1 ms on every responder before the restart).
`pilot-0011` exists in both `done/` and `failed/` on the mini (re-queued under the same name after the restart): the
passing copy is `v2/runs/`, the failing one `v2/runs/failed/`. A first copy had put the failed jobs in `v2/runs/`
beside the done ones and overwrote the passing `pilot-0011`; moved and recopied.
Privacy: the rsync again overwrote the committed, hashed copies of earlier records (testbed and the dry runs' nmap
output); restored from git. 56 new files held hardware addresses (the VMs', and the host's in zhen's JSON and
history stores): `privacy.py --rewrite` hashed the VMs' and redacted the host's. Rescan of all 307 new or changed
files: no hardware address, no address in the home network.
·  Evidence: `v2/data/pilot/`, `v2/runs/pilot-*`, `v2/runs/failed/pilot-*`

## 2026-12-04 · S6 · the pilot's gate is met
What: PROTOCOL-v2 §6, judged on the four finished blocks (`…c1`: d1, d5, d50, d500, flush per run; 52 runs, 13
conditions × 4). The stopped `…r1` and first-attempt rows are not used.
1. Root contract, row 5 (`neighbor_resolved`) as root: passed, `pilot-0000r-contract-root` (2026-12-02).
2. The pilot:
   - **ARP from the scanner, from the capture:** every request in the four `p2.zhen.root` pcaps (read with tcpdump
     on the mini, not from the artifact) has sender 192.168.64.1, the mini on bridge100: 1012, 1004, 1000, 996.
     The unprivileged default sends 253 (the kernel resolving what zhen pings), so root's own sweep is the other ~750.
   - **Primed root read its store:** `history_samples` 45, 44, 44, 44; `ZHEN_HISTORY` reached it through `sudo`.
   - **Flags honoured:** every `FROZEN_REACH` run (default, first, root at all four) reports `percentile` 0.97 and
     `first_scan_wait_millis` 2000; `p2.zhen.first` reports `first_scan: true` (history 0) at all four.
     `p2.zhen.product` reports 1500, the shipped default, as it should.
   - **`check.py --blocks c1`:** 4 blocks, 52 runs, 0 excluded, 0 problems and warnings.
**Gate met.** The pilot's records never enter the analysis.
Also checked (open since 2026-12-02): root's `discovered_via` for r06 and r08 is `arp_reply`, `neighbor_resolved`,
`neighbor_table` at all four, never `probe_reply`, and the captures agree: no ICMP echo reply from .7 or .9, ARP
replies from both.
Seen, not a gate item: `p2.zhen.learned` found 0 at 1×. Not a fault. netem delays ARP as well as ICMP: the first ARP
reply in every pilot capture came 500.0–500.2 ms after the first request at 1× (all ten at 500 ms), 100, 10 and 1 ms
at 5×, 50×, 500× (nmap T2 root a little later at three). Learned mode with empty history stops at ~370 ms, before
any reply exists at 1×. It is descriptive and its bridge to study 1 is at 500×, where it found 6.
·  Evidence: `v2/data/pilot/phase2/runs.ndjson` (`…c1`), captures on the mini under `captures/phase2/*c1/`
·  Before phase 2 (JC): spinners per run (the pilot, decided while the fan was stopped) or continuous (phase 1).
   Then `v2/analysis/phase2.py` on these records, committed before phase 2's first block.

## 2026-12-04 · S6 · phase 2 runs the testbed's spinners continuously, as phase 1 did
What: JC's decision. The spinners-per-run change (2026-12-03) worked around heat whose cause was the mini's stopped
fan, and it would have made phase 2's testbed differ from phase 1's. `run_block` now confirms the spinners are on
after priming (`netbed2.py spin`, which stops the block if one will not start) and leaves them on through every run;
the block record says `spinners: {policy: continuous}`, run records carry no `spinner`. They are still stopped when a
block ends, however it ends (2026-12-02), and the next block's `apply` starts them. `wait_cool` is unchanged and
still stops a block after 900 s of thermal pressure. `netbed2.py spin`/`idle` and `verify --fresh-spinner` stay.
The pilot's gate does not depend on the spinner policy (ARP on the wire, history read, flags, check.py), so the pilot
is not repeated. Its records stay as they ran, per run, and never enter the analysis.
·  Tests: harness 30, testbed 23, all pass.

## 2026-12-04 · S6 · `v2/analysis/phase2.py`, written and run on the pilot's records
What: PROTOCOL-v2 §5's analysis, committed before phase 2's first block as §5 requires; S10 runs it unchanged. H1,
H2, H3, H8 tested, H7 against its threshold, every condition described per arm × dispersion, the central
speed/recall figure per arm, A(d). Every choice the protocol leaves open is numbered in its docstring (exclusion
rules, arms, pairing, the exact McNemar and asymptotic Mann–Whitney forms, Holm families, H2's bootstrap,
intervals at 1 − 0.05/6, recall and precision denominators).
Checked: McNemar, Mann–Whitney U and Cliff's delta agree with scipy to ~1e-16 on 300 random cases each (scipy in a
scratch venv; not a dependency); `test_phase2.py`, 10 tests, pins reference values and each hypothesis's direction.
On the pilot's records (`v2/pilot/phase2/`, `--check` byte-identical): it runs in ~4 s. Its verdicts mean nothing
(one block per cell, no warm arm) and the report says so. Exclusions there: the 2026-12-02 blocks stopped by thermal
pressure (`block_stopped`), and every root zhen run (`no_arp_from_scanner`), because the pilot's records predate
the count below.
Harness change, same commit: §3/§7's "ARP from the scanner, read from the capture" was checked by hand for the
pilot (tcpdump on the mini, LEDGER above); phase 2 has ~240 root runs and its pcaps stay on the mini. `run_block`
now records the mini's address on the bridge (`provenance.scanner_address`; the block stops if it has none) and,
per run, `capture.wire.arp_requests_by_sender`, and excludes a root zhen run with no request from the scanner
(`no_arp_from_scanner`). The analysis applies the same rule again from the record. Harness tests 33, testbed 23.
·  Before `/study-run phase2`: JC reviews the docstring's choices; this commit pushed; the mini pinned to it.

## 2026-12-07 · S7 · phase 2 queued
What: JC accepted `phase2.py`'s choices ("GOOOO", 2026-12-07) as committed in `408f0b3`: matching in H1 is
Holm-corrected; a stopped block excludes all its runs; every interval at 1 − 0.05/6, H7's included; H2's matching
set is fixed from the full data and the bootstrap re-picks the fastest within it. 240 jobs (4 dispersions × 2 cache
policies × 30 blocks; -T2 in blocks 0, 4, …, 28 of each cell, 64 blocks), generated by
`v2/harness/generate.py phase2 --seed 493084570` (seed drawn with `secrets`), committed in
`v2/jobs/phase2-493084570/` with `design.json`, and queued on the mini from `repo/` pinned to this commit. Testbed
jobs, so they start now. The generator's estimate is ~82 h; from the pilot's blocks (~6 min without -T2, ~45 min
with it) ~70 h.
·  Before leaving it to run: the first block's records synced and checked (`check.py`; root zhen runs carry
`capture.wire.arp_requests_by_sender` with the mini's address and are not excluded).
·  Evidence: `v2/jobs/phase2-493084570/`, this commit

## 2026-12-07 · S7 · the first three blocks stopped before any run; the bridge's address now read from `ifconfig`
What: `phase2-0001`–`0003` (11:25–11:26 `-0600`) each applied the testbed and stopped with "no address on bridge100":
`scanner_address()` (added in `408f0b3`, never run on the mini before phase 2) asked `ipconfig getifaddr`, which
knows only interfaces IPConfiguration manages; vmnet configures the bridge (`ifconfig bridge100`: `inet
192.168.64.1`, the sender the pilot's captures showed). No run record was written; their `data/phase2/raw/` and
`stores/` folders are empty. `PAUSE` was set at 11:26; the three were the only jobs to start.
Fix: `scanner_address()` reads `inet` from `ifconfig bridge100`; a test pins the mini's output. Harness tests 34.
The repo is re-pinned to this commit, the three jobs re-queued under their own names (they sort first, so the order
is the design's), `PAUSE` removed. Their failed copies stay in the mini's `failed/`.
·  Evidence: the three logs in the mini's `failed/`, this commit

## 2026-12-07 · S7 · first block checked; root zhen's warm runs warned for a field 0.8.1 never writes there
What: `phase2-0001-p2-d1-block-007` (flush per block, repo `e0fe4a0`): 11 runs, none excluded, thermal 0 throughout,
spinners confirmed on, `provenance.scanner_address` 192.168.64.1, every run's `capture.wire.arp_requests_by_sender`
filled; root zhen 1,002 requests from the scanner, 10 hosts in 0.66 s. One warning, on root zhen: "discovery
stage.late_replies missing". With a warm cache root found every host by ARP and reported the root engine's stage,
which 0.8.1 builds without the field (`BPFSweep.finished`, zhen-core tag 0.8.1; the ICMP sweep's stage has it). The
pilot's root runs were all flush per run, so cold, and never took that path. Under §7 a warning is a check.py problem,
so every warm root run (~110) would be excluded, far past the 5% limit.
Fix: `zhen.parse` treats `late_replies` as optional in a root run's discovery stage, as it already treats `paths`
outside history mode; the unprivileged engine is still held to it. §7 and `phase2.py` unchanged. Harness tests 35.
Records written before the re-pin keep the warning and are excluded as the frozen rule says.
·  Decision: a harness correction, not a rule change, because the field is absent by construction in the frozen
binary, not a disagreement between flags and artifact. JC to confirm.
·  Evidence: the mini's `data/phase2/runs.ndjson` (first block), this commit

## 2026-12-07 · S7–S9 · hardening after the first blocks; the home arm built; the home dry run queued for tonight
What JC decided ("go", 2026-12-07, on the plan's recommendations): **priming** is three scans a night, one per slot,
`p3.zhen.default`'s argv into the live store, no flush; **phase 3's store**: each block copies one snapshot of the
live store, one copy per zhen condition (default and root read the same history), discarded after; **Wi-Fi**: the
mini scans over Ethernet, so `wdutil` is recorded as it reports and `not_applicable` when the radio is off or not
associated, stated as a limitation; **a home dry run tonight**.
Hardening (phase 2 keeps running; it takes effect from the next block after the pin):
- `preflight.py`: every helper a block touches, run as `zhenstudy` without scanning, queued first by every pin.
- `runner.sh`: `logs/HALTED` after two failed jobs in a row or two jobs in a row with run warnings (the runner
  cannot write the admin's `PAUSE`). Tested in a sandbox copy of the runner on the MacBook.
- An independent audit of phase 2's paths the pilot never took (an agent given the code, not these conclusions):
  (1) a block re-run under its own id primes on top of its first attempt's store and `phase2.py` then excludes both
  attempts as `block_stopped`: `run_block` now refuses an id that already has a block record or a primed store, and
  re-runs take a new id (the three re-queued this morning had written nothing; safe). (2) `cache_state` is set by
  index alone; the mini's ARP entries live `net.link.ether.inet.max_age` = 1200 s, so in a flush-per-block block
  with a user -T2 run (31–47 min in the pilot) later "warm" runs may be cold: each run record now carries
  `neighbour_table` (complete entries, and how many of the manifest), read before the run. `phase2.py` is unchanged
  and still defines the warm arm by `cache_state`; any use of the new field is exploratory unless JC decides
  otherwise. (3) -T2 conditions have 64 runs each, so 4 exclusions break §7's 5%; watched, no change. (4) zhen.py's
  schema checked against 0.8.1's source for every phase 2 condition: no other legitimately absent field. (5)
  `phase2.py` runs on simulated warm-arm data without error.
Home arm (S8, S9), all new: phase 3's four conditions in `conditions.py` (phase 2's argv unchanged, pinned by a
test); `home.py` (salted hashes, allow-listed projections, `assert_clean`, the capture's senders, `wdutil`);
`run_home.py` (`priming`, `block`); home record kinds in `record.py`; `window.py` holds a job to its `night` and
`slot`; `generate.py` designs `homedry`, `priming`, `phase3`. Tests: harness 39, home 15, window 17, phase 2's 10,
testbed 23.
Definitional choice, JC to confirm: §4's "every address in home.cidr seen in that block's capture" is read as
addresses that **sent** a packet (an IPv4 source, an ARP request's sender or an ARP reply's sender), not addresses
asked for, which a sweep makes every address.
Home dry run: `v2/jobs/homedry-212982686/` (4 jobs, seed 212982686, night 2026-12-08): priming and a block in
slot 0 (00:00–02:00), priming in slot 1, a block in slot 2. Writes `data/dryrun/home/` and the private `dryrun/`,
never analysed. Priming (21 jobs, nights 2026-12-09 to 15) is queued after the dry run is read.
·  Evidence: this commit

## 2026-12-07 · S9 · `v2/analysis/phase3.py`, first draft
What: R1 and R3 (§4), with phase 2's statistics imported, not copied; exclusions as §7 plus `capture_unreadable`;
pseudo-ground truth = included runs' finds plus the senders of every run not excluded for a capture reason, the
scanner removed; R3's reachable set = zhen default's `probe_reply` finds plus unprivileged nmap's finds; intervals
at 1 − 0.05/6; recall headers name "of pseudo-ground truth". 11 tests. Written by an agent from PROTOCOL-v2 and the
home record schema; a draft until JC reviews its decisions, and run on the home dry run's records first. To be
final and committed before phase 3's first block (night of 2026-12-16).
Open for JC: R3's set includes zhen default's own probe answers, so on those addresses default cannot lose; root
can only exceed it on what unprivileged nmap found. That is one reading of "those that answered any probe it sent,
in any condition of the block"; the stricter alternative counts only probes zhen sent.
·  Evidence: this commit

## 2026-12-07 · S8 · preflight passes on the third try; first phase 2 blocks under the hardening are clean
What: the first preflight (`334045b`) failed one check of its own making: `/usr/bin/python3` is Apple's shim and
`sys.executable` names the Command Line Tools' interpreter; the check now asks "not Homebrew's" (`cbfec92`, which
also records no utilisation when Wi-Fi is off: the radio reports "CCA 0 %"). The second failed on one `sntp` that
answered nothing (five in a row answered at once afterwards); `run_home` would have failed a whole home block on
it, so NTP is now read with up to three tries and parsed as the runner parses it (`1786fea`). The third passed all
21 checks: grants, bridge and home addresses, private folder 700, salt `0f2863ab`, Wi-Fi off (`not_applicable`),
NTP −10 ms. The two failed preflights never reached a scan.
Phase 2 since the hardening: `p2-d1-block-025` (flush per block, `334045b`) and `p2-d50-run-013`: 24 runs, no
warning (root zhen warm included), none excluded. `neighbour_table` before each run: the block's cold first run
saw 0 of the 10 manifest addresses, each warm run 10 of 10.
·  Evidence: the mini's `done/0000-preflight-20261207-1231.log`, `data/phase2/runs.ndjson`

## 2026-12-07 · Wi-Fi on the mini, on JC's word
What: JC asked for the mini's Wi-Fi to be on and to auto-connect, toward a Wi-Fi arm after phase 3 (not yet
registered). `networksetup -setairportpower en1 on` as the admin account, no sudo (hub script
`Mini/.run/2026-12-07-1330-wifi-on.sh`). It auto-joined its one saved network within ~6 s: 802.11ax, 5 GHz
channel 132 at 80 MHz, −74 dBm, MCS 4, 143 Mbps, WPA2. Its address is **10.10.20.71, the old subnet, not
`home.cidr`**. Ethernet `en0` stays first in the service order and keeps the default route and the route to
`home.cidr`, so every home scan still leaves by `en0`; the two networks share no subnet. Until decided otherwise,
`wdutil` will report this radio's channel as `ok`: a channel of the other network's access point, not the scanned
network's.
·  Open: a Wi-Fi arm needs an SSID that serves `home.cidr`, and needs Wi-Fi off during phase 3's Ethernet blocks
if it is on the same subnet.

## 2026-12-07 · Wi-Fi on the study subnet, then off until the Wi-Fi arm
What: JC joined the mini to "JC's Network", now first among its saved networks: a second address by DHCP, 802.11be,
5 GHz channel 100 at 80 MHz, −34 dBm / −96 dBm, MCS 11, 1200 Mbps. On the same subnet as `en0`, `en0` kept the
default route and the route to `home.cidr`, but the mini then held a second address in `home.cidr` (its broadcasts
bridged onto the wire would put it in the pseudo-ground truth, and nmap would report it) and a neighbour table with
per-interface duplicates (the router on both `en0` and `en1`), a path 0.8.1 was never tested on. So the radio is off
again (`Mini/.run/2026-12-07-1400-wifi-off-keep-saved.sh`, no sudo), both networks kept, before tonight's home dry
run. The Wi-Fi arm turns it on, with Ethernet unplugged, and `home.interface` set to `en1` in a dated `config.json`
commit. Suggested to JC: a DHCP reservation for that address, as `en0` has for its own.

## 2026-12-08 · S7–S8 · sync: phase 2 at 113 of 240; the home dry run passed; priming generated
What: /study-sync at 09:55 CST. Copied `data/` (phase 2's `runs.ndjson`, 1,460 rows: 117 block records and 1,343
runs, from 116 job files: 113 done, 3 failed on 2026-12-07 and re-run under the hardening; their blocks were
recorded once, by the re-run), `logs/runner.ndjson`, and the job files and logs in `done/` and `failed/` (the
pilot's included, never committed before). Every done phase 2 job has its rows; no failure since the 12:27
preflight on 2026-12-07. One run carries a warning (`p2-d1-block-007`, `p2.zhen.root`: `discovery
stage.late_replies missing`), the known 0.8.1 field, recorded before the harness made it optional for root; it did not trip the
streak. No exclusions. Privacy: no address in `home.cidr`, no binary file; lima VM hardware addresses rewritten to
`vm-` hashes and the host bridge's (and broadcast) to `redacted-host-mac` by `privacy.py --rewrite`; recheck 0
hits.
Home dry run, night 2026-12-08 (`v2/jobs/homedry-212982686/`): all four jobs ran in their own slot (00:05, 00:06,
02:01, 04:03 CST) and exited 0; store 0 → 7 → 14 lines; NTP within 1 ms; Wi-Fi `not_applicable`. Committed records
in `v2/data/dryrun/home/` carry only `h-` hashes (10 rows, 2 priming). The home LAN had **2 devices** that answered
or sent anything at night. nmap reports a third address, the mini itself (the block's `scanner` hash); `phase3.py`
already removes it from every run's finds. `v2/analysis/phase3.py --include-dry` runs end to end on these records
(its verdicts on 2 dry blocks are not evidence). Observed, not tested: zhen default took 2.04–2.06 s, warm or cold,
against nmap user T4's 1.72–1.76 s; on a near-empty /24, R1 against T4 may genuinely fail.
Priming: `v2/jobs/priming-23173870/` (21 jobs, seed 23173870, nights 2026-12-09 to 2026-12-15, one zhen default
scan per slot, `p3.zhen.default`'s argv, into the private live store `private/home`, separate from the dry run's).

## 2026-12-11 · S7 · gate passed: phase 2 complete, 240 of 240 blocks
What: phase 2's last block ended 2026-12-09 16:45 CST. /study-sync 2026-12-11: `v2/data/phase2/runs.ndjson` holds
240 block records (240 distinct ids) and 2,768 runs (176 blocks of 11 runs, 64 of 13), every cell
(dispersion 1/5/50/500 × flush block/run) at exactly `phase2.blocks_per_cell` = 30. No exclusions; one run warning
(the 2026-12-08 entry). Every phase 2 job file has its rows. Privacy: no address in `home.cidr`; lima VM hardware
addresses rewritten to `vm-` hashes, the host bridge's and broadcast to `redacted-host-mac`; recheck 0 hits.
The three jobs re-run on 2026-12-07 share their names with their failed first attempts, so `done/` and `failed/`
on the mini each hold a `phase2-000{1,2,3}-….log`; in `v2/runs/` the re-run keeps the job's name and the first
attempt is `….attempt1-failed.log`.
Not done yet, on purpose: `v2/analysis/phase2.py` is not run until S10. `phase3.py`'s open choices (the
2026-12-07 entry) are settled first, so phase 2's verdicts cannot inform them.

## 2026-12-11 · S8 · power cuts; priming night 3 lost
What: the mini lost power three times: rebooted 2026-12-10 15:50, 2026-12-11 10:03 and 14:56 CST. FileVault held it
at the unlock prompt each time until JC unlocked it (11:12, ~15:00). No job was running at any cut (`running/`
empty; the last job ended 2026-12-10 04:00), so no record or store was cut mid-write. Night 2026-12-11's three
priming slots passed while it was locked; at 11:12 the runner refused all three ("missed, never run on a later
night") into `failed/`, as `window.py` is built to. Priming so far: nights 9 and 10 Dec, 6 of 6 scans, exit 0,
2 hosts each, store 0 → 42 lines (`v2/data/home/priming.ndjson`). Nights 12–15 Dec are queued, so as scheduled
priming ends at **6 nights, not `home.priming_nights` = 7**. Put to JC: one make-up night (16 Dec, phase 3
starting 17 Dec), or 6 nights recorded as the shortfall.
Also: in the boot window, before the network was up, `sntp` printed a line whose first field is `}` and
`window.py` raised on it (42 tracebacks in `runner.launchd.err`, none after). The runner reads that exit as
"wait", so the effect was a delay, not a wrong run; NTP read cleanly three times at 15:30. The lima testbed VMs did
not restart with the mini; phase 2 no longer needs them, but the preflight's `netbed2 status` check will fail until
they are started or that check is limited to testbed pins.

## 2026-12-11 · S8–S9 · JC's decisions: a make-up priming night; phase 3's open choices
What: JC decided, before any phase 3 data and before `phase2.py` has been run on phase 2's data:
1. **Make-up priming night 2026-12-16** (`v2/jobs/priming-makeup-20261216/`, 3 jobs `home-priming-n08-s0..s2`,
   the same argv as `priming-23173870`, written by hand since one night needs no shuffle). Priming then has
   `home.priming_nights` = 7 nights (9, 10, 12–16 Dec). Phase 3 moves one night: nights 17–26 Dec.
2. Pseudo-ground truth's capture half stays as drafted (`phase3.py` choice 2): every address in `home.cidr` that
   sent an IPv4 packet or an ARP request or reply during the block, the scanner left out.
3. R3's reachable set U stays as drafted (`phase3.py` choice 4): default zhen's `probe_reply` finds ∪ unprivileged
   nmap's finds, per block.
4. `late_replies` made optional for root zhen (2026-12-07) is a **harness fix, not an amendment**: zhen 0.8.1's
   root path never writes that field, and the change alters no test, condition or exclusion, only a false warning.
   The paper's method notes it.
`phase3.py` stays DRAFT until its remaining choices are read once more before phase 3's first block.
The mini's repo stays pinned at `cfcbc60` (no code change); the make-up jobs are copied from this commit.

## 2026-12-15 · S9 · phase 3 ready: `phase3.py` final, jobs generated, two runner fixes
What: before phase 3's first block (night 2026-12-17) and before `phase2.py` has been run on phase 2's data:
- `v2/analysis/phase3.py` is **final** (§5: committed before phase 3's first block). Read once more against §4,
  §5 and §7: α = 0.05/6, Holm over the two nmap conditions (R1) and one McNemar (R3); R1 pools warm and cold
  (§4); exclusions cover §7, with an interrupted block's runs excluded; the 5% rule reported. Checked on the dry
  run's records that home runs keep `parsed.hosts[].discovered_via` with hashed addresses, so U and root's
  neighbour-table-only count are computed from real fields (U = 2 in both dry blocks).
- Phase 3 jobs: `v2/jobs/phase3-934105665/` (30 jobs, seed 934105665, nights 2026-12-17 to 2026-12-26, one
  block per slot, 10 per slot). Queued after the make-up priming night 2026-12-16 is read (S9's gate: priming done).
- `window.py`: the runner's NTP argument goes through `parse_ntp`; anything that is not a number is *unknown*
  (which already waits), not a traceback. Behaviour is unchanged: a missed slot is still refused first (102
  tracebacks in `runner.launchd.err` by 2026-12-15; every priming scan still started in its slot's first minute).
- `preflight.py --home-only` leaves out the testbed's two checks (its address, `netbed2 status`): the lima VMs did
  not restart after 2026-12-11's power cuts and phase 3 does not use them. Every other check is unchanged.
Priming by 2026-12-15: nights 9, 10, 12, 13, 14, 15 Dec, 18 of 18 scans exit 0, store 0 → 126 lines; zhen
default 2.02–2.04 s until the store had history, then 0.37–0.41 s from 2026-12-12 slot 1 on (observed, not
tested).

## 2026-12-16 · S9 · priming done; phase 3 queued
What: the make-up priming night 2026-12-16 ran in its slots: `home-priming-n08-s0..s2` exit 0 (00:00, 02:00,
04:00 local), 1, 1 and 2 hosts, zhen 0.41, 0.48 and 0.72 s, store 126 → 134 → 141 → 149 lines. **S9's gate:
priming done**, `home.priming_nights` = 7 nights (9, 10, 12, 13, 14, 15, 16 Dec), 21 of 21 scans exit 0.
Phase 3 queued on the mini from `436bfe1` (repo/ already pinned there; home-only preflight
`0000-preflight-20261215-0820` passed 19/19): **30 jobs** `home-p3-n01-s0` … `home-p3-n10-s2` from
`v2/jobs/phase3-934105665/`, seed **934105665**, nights 2026-12-17 to 2026-12-26, slots 00:00, 02:00, 04:00 local
(America/Mexico_City). The runner's next home job: 2026-12-17 slot 0, `home-p3-n01-s0`.
Also: on 2026-12-15 the mini was unreachable from the MacBook from about 13:50 to 19:49 local while its uptime
ran on (no reboot, no power cut on the mini); no job was due, and the night's three scans ran in their slots.

## 2026-12-23 · S9 · sync: phase 3's first 6 blocks; nights 18 and 20–23 Dec lost to power cuts
What: synced from the mini on 2026-12-23 at 18:45 local (`/study-sync`, read-only on the mini).
- **Copied:** `v2/data/home/phase3.ndjson` (new, **30 rows**: blocks `p3-n01-s0..s2` (night 17 Dec) and
  `p3-n03-s0..s2` (night 19 Dec), 5 rows each); `v2/data/home/priming.ndjson` 6 → **21 rows**, one per priming
  job, nights 9, 10, 12–16 Dec (append-only: the first 6 lines are byte-identical to the committed ones);
  `v2/runs/runner.ndjson` +59 lines; `v2/runs/`: done records and logs for priming n04–n08 (15 jobs), phase 3
  n01 and n03 (6 jobs, all exit 0) and `0000-preflight-20261215-0820`; failed records for phase 3 n02 and n04–n07
  (15 jobs).
- **Restore step:** the copy overwrote 2,165 tracked files with their unhashed copies on the mini; all were
  restored with `git checkout --`. `priming.ndjson` was one of them, because it grows by appends, which the sync's
  restore exception list (`runner.ndjson`, `testbed/applied.json`) does not cover; it was copied again on its own,
  checked append-only and privacy-checked, then kept. The exception list should name `v2/data/home/*.ndjson`.
- **Privacy:** `privacy.py` on all 62 new or changed files: 0 hits. `testbed/applied.json`'s 10 VM hardware
  addresses were hashed with `--rewrite`, after which it matched the committed copy byte for byte.
- **Failures (15, all phase 3):** the window check refused nights **18 Dec** (n02) and **20, 21, 22, 23 Dec**
  (n04–n07), all "missed, never run on a later night". The mini lost power after the 19 Dec 04:01 scan and on or
  before 18 Dec 00:00; it rebooted 2026-12-18 11:27 and 2026-12-23 08:45, held each time by FileVault until
  unlocked. No job was running at either cut (`running/` empty; last job ended 2026-12-17 04:01 and 2026-12-19
  04:01). The runner restarted by itself both times.
- **Phase 3 now:** 6 of 30 blocks (nights 17 and 19 Dec). Queued: 9 jobs, nights 24–26 Dec; as queued, phase 3
  ends 26 Dec with at most **15 of 30 blocks**.
- **Open, for JC:** make-up nights for the 15 lost blocks (5 nights, 27–31 Dec, under new block ids, finishing
  31 Dec), or the shortfall recorded. PROTOCOL-v2's exclusions list "for phase 3, the window check refused …
  it", and an exclusion rate over 5% means "redesigned, not patched"; whether a never-run, refused block counts
  toward that rate, or is a shortfall to make up as priming's was (2026-12-11), is to be decided before any
  phase 3 analysis.
Also: `study-status.sh` shows a refused job's "when" as its job file's mtime (16 Dec) and its reason as "see
log", since refusal lines in `runner.ndjson` carry `arm`, not `job`.

## 2026-12-23 · S9 · JC's decision: the 15 refused blocks rescheduled to 27–31 Dec
What: JC, 2026-12-23: reschedule the phase 3 blocks lost to the power cuts, rather than record a shortfall.
- `v2/jobs/phase3-makeup-20261227/`: **15 jobs** `home-p3-n11-s0` … `home-p3-n15-s2`, nights **27, 28, 29, 30,
  31 Dec**, written by hand from the refused jobs (`design.json` maps each to the job it replaces): n02 → n11,
  n04 → n12, n05 → n13, n06 → n14, n07 → n15. Each keeps its block's **seed** (so its condition order) and its
  **slot**; it takes a new block id (`p3-n11-s0` …), as a re-run must; one block per slot, as in the design.
- Not packed into the window's idle time on nights already queued: two blocks in one slot would scan minutes
  apart, and the first would wake the sleeping devices phase 3 measures; daytime is outside `home.window`.
- `window.py` checked on the MacBook for each job's night and slot: all "wait", no offset change on any night.
- Queued on the mini at 19:05 local (15 files added to `queue/`, nothing else touched; no code change, so no
  re-pin and no preflight: the repo stays at `436bfe1`). Queue: 24 jobs, `home-p3-n08-s0` (24 Dec) first.
- The refused blocks never ran and have no records; they are reported as rescheduled, not as excluded runs
  (PROTOCOL-v2's 5% rule counts runs). The paper's method names the lost nights and the make-up nights.
Phase 3 now ends **2026-12-31, slot 2 (04:00 local)**, with 30 of 30 blocks if no more nights are lost.

## 2026-12-28 · S9 · sync: phase 3 at 21 of 30 blocks; make-up nights running
What: synced from the mini on 2026-12-28 at 17:40 local (`/study-sync`, read-only on the mini).
- **Copied:** `v2/data/home/phase3.ndjson` 30 → **105 rows** (append-only: the committed 30 lines are a
  byte-identical prefix): blocks `p3-n08` (24 Dec), `p3-n09` (25 Dec), `p3-n10` (26 Dec) and the first make-up
  nights `p3-n11` (27 Dec) and `p3-n12` (28 Dec), 3 blocks each, 5 rows per block. `v2/runs/`: done records and
  logs for those 15 jobs, all exit 0, none warned; `runner.ndjson` appended.
- **Restore step:** 2,164 tracked files overwritten by the copy were restored with `git checkout --`;
  `v2/data/home/*.ndjson` was left out of the restore (checked append-only first), as the 2026-12-23 entry asked.
- **Privacy:** `privacy.py` on all 32 new or changed files: 0 hits. `testbed/applied.json` hashed with
  `--rewrite`, after which it matched the committed copy.
- **Failures:** none new (40 in `failed/`, all already recorded; the 15 phase 3 refusals are rescheduled).
- **Phase 3 now:** 21 of 30 blocks recorded, nights 17, 19, 24–28 Dec, every block 5 rows. Queued: 9 jobs,
  `p3-n13`–`p3-n15`, nights 29–31 Dec; phase 3 ends 2026-12-31 04:00 local.
Also: on 2026-12-26 the mini was unreachable from the MacBook for some hours; its uptime ran on (5 days at this
sync) and night 26 Dec's three blocks ran in their slots. The MacBook was on 10.10.20.0/24 then, not `home.cidr`.

## 2026-12-31 · S9 · gate passed: phase 3 complete, 30 of 30 blocks
What: synced from the mini on 2026-12-31 (`/study-sync`, read-only on the mini). `v2/data/home/phase3.ndjson`
105 → **150 rows** (append-only, committed lines a byte-identical prefix): blocks `p3-n13` (29 Dec), `p3-n14`
(30 Dec), `p3-n15` (31 Dec). Phase 3 in full: **30 blocks, 120 runs** (4 conditions × 30), nights 17, 19 and
24–31 Dec, slots 00:00/02:00/04:00 local, 10 blocks per slot; every job exit 0, none warned, none dry. 15 blocks
ran on make-up nights 27–31 Dec (2026-12-23). Failures: none new (40 in `failed/`, all recorded before).
Privacy: `privacy.py` on every new or changed file: 0 hits.
Gate, second half (nothing naming a household device in git): JC, 2026-12-31: remove the home addresses from the
ledger, no history rewrite. The entries of 2026-11-18 and 2026-12-07 (two) named the subnet, the router, the mini's
Ethernet address and the mini's own Wi-Fi address; they now say `home.cidr`, "the router" and "its address"
instead (meaning unchanged). Those addresses remain in commits up to `4410483` (on origin from `74c35a6`), by JC's
choice. Left as they are, since none names a household device: `config.json` and the job designs (`home.cidr`
itself), `harness/provenance.py` (the router, a default argument), `v2/mini/MACHINE.md` (the mini and its route),
and the test fixtures (made-up addresses and MACs), plus study 1's testbed VM MACs (study 1 evidence).
Next: S10, `phase2.py` and `phase3.py` as committed, then `v2/RESULTS.md`.

## 2026-12-31 · S10 · pre-registered analysis run: phases 2 and 3, byte-identical
What: `v2/analysis/phase2.py` and `phase3.py` run as committed (unchanged since 2026-12-15), in `.venv` (Python
3.12.14; `uv pip freeze` equals `requirements.txt` exactly); `test_phase2.py` and `test_phase3.py`: 21 tests OK.
Both `--check` runs regenerate **byte-identical** (S10's gate for these outputs).
- **Phase 2** (`v2/phase2/`, `v2/figures/phase2/`; `runs.ndjson` sha256 `d6ea80fa…`): 240 blocks, 2768 runs,
  1 excluded (`zhen.root`, `flags_and_artifact_disagree`; 0.4%). Verdicts: **H1 kept**, **H2 kept**
  (A(500×)/A(1×) = 1.39 [1.01, 1.41]; A(d) is not monotone: 2.84, 4.34, 2.01, 3.95), **H3 kept**, **H7 refuted**
  (zhen default, cold, 500×: P(all R8) 0.833 [0.633, 1.000]; phase 1 predicted 50× and 500×; 50× held at 0.967),
  **H8 refuted** at 1×–50× (as phase 1 predicted), supported at 500×.
- **Phase 3** (`v2/phase3/`, `v2/figures/phase3/`; `phase3.ndjson` sha256 `5c2aaadd…`): 30 blocks over 10
  nights, 120 runs, 0 excluded. Pseudo-ground truth per block: median 2 addresses (range 1–3), none seen only
  on the wire. Verdicts: **R1 kept** (root nmap T5 matches recall, median 3.37 s against zhen default's 0.70 s,
  δ +1.00), **R3 kept** (root and default zhen equal on U, 0 / 0 discordant). Wi-Fi covariate not applicable on
  every run (the mini on Ethernet, Wi-Fi off since 2026-12-07); thermal level 0 throughout.
Not yet: `v2/RESULTS.md` (the write-up across both phases, then anything exploratory, labelled as such).

## 2026-12-31 · S10 · gate passed: `v2/RESULTS.md` written; the analysis regenerates byte-identical
What: `v2/RESULTS.md` reads phase 2's and phase 3's reports (both `--check` byte-identical, unchanged since this
morning's entry) and adds one labelled exploratory section, from `v2/analysis/s10_exploratory.py` (new; no test, no
verdict). Exploratory findings, for the paper: (1) zhen 0.8.1's end-of-sweep tail (RTT estimator, clamped
250 ms–2 s; `SweepClock.tailBudget` at `b6636fa`) sits at its 2 s ceiling on the cold default's runs at 1×–50× and
at ~268 ms at 500×; that one fact accounts for H8's refutation at 1×–50×, the default's speed at 500×, and H7's
refutation at 500× (all five misses are `r10`, 500 ms, in runs ending at 1,302–1,313 ms). (2) H2 passes its frozen
test by 0.01, and against the first scan (complete at 500×) the ratio would be 0.67: H2's pass depends on the
configuration that fails H7. RESULTS.md says so in its summary and its closing section. (3) The bridge: study 1's
mechanism inside 0.8.1 misses `r09` and `r10` (the 500 ms pair) in all 30 cold runs at 500×, study 1's own
failure, plus `r06` and `r08`, which macOS 27 withholds. Why the estimator settles where it does is left to
zhen-core, not this study.
Also recorded in RESULTS.md: no protocol amendment; the Wi-Fi covariate `not_applicable` on all 120 phase 3 runs;
the home network's median of 2 devices per block at night.
Next: S11, the paper (`paper/`), against RESULTS.md, with JC.

## 2026-12-31 · S10 · the mini's runner paused: collection is over
What: JC's call ("leave the mac mini empty"; the rest is analysis on the MacBook). Checked first: queue empty,
nothing running, 429 job records in `done/`, 40 in `failed/` (all synced and accounted for in earlier entries);
the last job was `home-p3-n15-s2` (31 Dec 04:00, exit 0), already in `v2/runs/`. `PAUSE` written by
`Mini/.run/2026-12-31-1500-s10-pause.sh` (as `jc-mini`, no root): nothing new can start. Nothing on the mini was
deleted; its data stays as the record until the teardown. No `logs/HALTED`.
Still on the mini, for JC: zhen's root line (`/etc/sudoers.d/zhen-study2-zhen`; PLAN.md: off when phase 3 ends),
then at S11's merge the study grant, `zhenstudy` and the runner (`dev.zhen.study2.runner`).

## 2026-12-31 · S10 · zhen's root line removed from the mini
What: JC ran `Mini/.run/2026-12-31-1530-remove-zhen-root-line.sh` at 14:10 (PLAN.md: off when phase 3 ends).
`/etc/sudoers.d/zhen-study2-zhen` (root:wheel 0440, 105 bytes, since 2 Dec; sha256 `9882d47b…`) removed, a copy
kept in `jc-mini`'s `~/admin-runs/`. `visudo -c` OK. `zhenstudy` may now run as root only nmap, tcpdump, arp and
wdutil (the study grant). Left for S11's merge: that grant, `zhenstudy`, the binary and the runner (paused).

## 2026-12-31 · S10 · last records off the mini: `failed/attempt-2-background/`
What: before the mini's teardown, a check of every file on the mini against `v2/` (rsync dry run, existing files
skipped) found one folder `/study-sync` never copied, because it sits one level down: `failed/attempt-2-background/`,
the six S1 jobs of 2026-11-19 11:31 (`s1b-01`…`06`, the background-priority attempt, LEDGER 2026-11-19) with their
logs. Copied as they are to `v2/runs/attempt-2-background/`; privacy check 0 hits. Nothing else on the mini is
missing from `v2/data/` or `v2/runs/` (runner.ndjson 936 lines, phase3 150, priming 21 on both sides).

## 2026-12-31 · S10 · the mini torn down (JC), ahead of S11
What: JC's decision: the study needs no more of the mini (S11 is the paper, on the MacBook), so the teardown that
STEPS.md puts at S11's merge ran now. JC ran `Mini/.run/2026-12-31-1800-teardown.sh` on the MacBook, 18:29–18:30:
(0) zhen-study clean and pushed, and nothing on the mini missing from `v2/data/` or `v2/runs/`; (1) the runner booted
out, `zhenstudy`'s private folder zipped on the mini (919 files); (2)–(3) copied to the MacBook and verified: the zip
(sha256 matched, `unzip -t` clean), the testbed captures of phases 1 and 2 (8,706 files, 173 MB, rsync checksums
matched), `build.json` (identical), the runner's launchd logs; (4) on the mini, removed: user `zhenstudy` and its home
(the private folder with the salt, the testbed VMs), `/etc/sudoers.d/zhen-study2`, the runner's LaunchDaemon,
`/usr/local/zhen-study2`, `/Users/Shared/zhen-study2`, and JC's zhen leftovers (`~/zhen-runs`, `~/Dev/zhen-core`,
Homebrew `zhen` and its tap, `lima`; Homebrew also autoremoved 35 orphaned dependencies). Every item checked gone;
`visudo -c` OK; users left: `jc-mini`.
Departure from RUN.md "Private data", JC's decision: phase 3's raw captures and artifacts, and the salt, were
copied off the mini (one zip, mode 600, in `~/Dev/zhen-study2-raw/` on JC's MacBook, outside this repository). They
name household devices and are still never committed or pushed. The raw copies live outside git and are not part of
the public record; the committed hashed data and every analysis regenerate without them.
Evidence: `Mini/admin-runs/2026-12-31-1800-teardown.out` (hub, not in git). The `/study-*` commands no longer have a
runner to talk to.

## 2027-01-01 · S11 · the paper, draft 2, on main (JC)
What: `paper/combined.tex` covers both studies (9 pages, PDF and EPUB), with its tables, figures and scripts; layout in
`paper/README.md`. Study 1's earlier draft is unchanged.  ·  Evidence: `paper/`; `make_tables_v2.py` and
`make_figures_v2.py` read the committed records.
Exploratory, after the analysis (`paper/scripts/explore_v2.py`, 360 cold runs, every capture's SHA-256 matched): all 18
cold misses of a reachable host are runs where r10's first ARP reply was lost; at 500× r10's own wait (1.25 × its past
contacts) ran out, not the tail; and the 2 s tail at 1× to 50× is read just after the 1,000 ms replies, the 268 ms one at
500× just before them. This goes beyond RESULTS.md section 4, which stays as written.
Decision: committed straight to `main` at JC's word, without the final PR that STEPS.md describes. Next: JC reads draft 2.

## 2027-01-01 · S11 · RESULTS.md's exploratory explanation corrected (JC)
What: `v2/RESULTS.md` section 4 put the cold misses down to the short tail alone. It now gives the paper's account (the
entry above): a lost ARP reply, then, at 500×, a device wait with no room for a retry; and why the tail is 2 s at 1× to 50× and
268 ms at 500×. The summary, H7 and section 7 follow. No tested number, verdict or figure changed. The READMEs match.
·  Evidence: `paper/scripts/explore_v2.py --print`; the earlier text at `afbbf86`.
Decision (JC): edit RESULTS.md in place, dated, as an exception to STEPS.md's rule on study 2 evidence once written.
