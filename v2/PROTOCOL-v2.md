# Study 2 — pre-registered protocol

**Status:** draft for the freeze, 2026-12-02. It is frozen when JC merges the freeze PR and tags
`study2/protocol-frozen`. That happens before any phase 2 block. From then on a change is an amendment (section 10),
dated and with a reason, and it is disclosed in the paper. Study 1's `PROTOCOL.md` is not changed by anything here.

`PLAN.md` says what study 2 measures, `RUN.md` how it runs and `STEPS.md` in what order. This file fixes what phases
2 and 3 test, what would refute each claim, and how the data will be analysed. Phase 1 is exploratory and set the
values below (`v2/phase1/REPORT.md`). None of its data enters a test.

---

## 1. The system under test, and the values phase 1 set

zhen-core **0.8.1** (`b6636fa`), the one binary in `frozen-binary-v2.json`, sha256 `e10ac616…94b1`, installed at
`/usr/local/zhen-study2/zhen` and not rebuilt until the study ends. nmap is the comparator, at the version and path
in `SETUP.md` (`/opt/homebrew/bin/nmap`), with its version recorded in every block.

Phase 1 moves no default. The values are **passed as flags** to every zhen condition that uses the history policy,
in phases 2 and 3 (`v2/harness/conditions.py`, `FROZEN_REACH`):

| Setting | Shipped default | Phase 2 and 3 pass | Why (phase 1) |
|---|---|---|---|
| Wait percentile | 0.97 | `--reach-percentile 0.97` | 0.90, 0.97 and 0.99 cannot be told apart on the testbed: every paired difference in hosts found has a 95% interval containing 0, and times are within 8 ms. Nothing justifies a move |
| First-scan wait | 1.5 s | `--first-scan-wait 2s` | the smallest fixed wait that found every reachable responder in ≥ 95% of empty-history runs at every dispersion. 1.5 s reached 0.80 at 1× |
| IPv6 window | sweep | `--ipv6-window 0` | matched to `nmap -sn`, which sends nothing over IPv6 on an IPv4 /24 (PLAN.md). Not a phase 1 value |

Both flags exist in 0.8.1 and are echoed in the artifact (`run.reach.percentile`, `run.reach.first_scan_wait_millis`).
The harness warns when a run's artifact disagrees with its flags. A shipped default moves only in a zhen-core
release after the study, citing phase 1. The CLI already takes any percentile in (0, 1] and any first-scan wait, so
P90, P99 or a custom wait need no change to zhen.

`--first-scan-wait` was not itself a phase 1 condition: phase 1's evidence comes from fixed waits. The pilot checks
that it is honoured (section 6) before phase 2 relies on it.

---

## 2. Definitions

| Term | Meaning |
|---|---|
| **Manifest** | the testbed's ten responders r01–r10 at the block's dispersion (`v2/data/testbed/d{1,5,50,500}.json`): three `icmp+web`, five `icmp-only`, one `tcp-only` (r06), one `silent` (r08). Ground truth for phase 2 |
| **Reachable (R8)** | the eight responders that answer an ICMP echo: every `icmp+web` and `icmp-only` responder. Declared from the manifest's roles, not from the data. On macOS 27 an unprivileged non-Apple binary cannot read the neighbour table (LEDGER 2026-11-19), so unprivileged zhen can only learn of a host from its reply. r06 and r08 are outside R8 |
| **Recall** | found ∩ manifest / 10. **Recall on R8**: found ∩ R8 / 8. Precision is reported beside both |
| **P(all R8)** | the fraction of runs in a cell that found all eight R8 responders |
| **Time** | the harness's wall clock around the process (monotonic, start to exit). zhen's self-reported time is recorded and never used |
| **Block** | one run of every phase 2 condition on one dispersion, in an order shuffled by the job's seed |
| **Cold / warm** | cold: the neighbour table was flushed immediately before the run. In a *flush per run* block every run is cold. In a *flush per block* block the first run is cold and the rest are warm |
| **Cold arm / warm arm** | cold arm: the flush-per-run blocks. Warm arm: the flush-per-block blocks, without their first run |
| **Cell** | dispersion × cache policy |

---

## 3. Phase 2 — confirm (testbed)

### Conditions

| Id | Tool, privilege | History | Flags | Serves |
|---|---|---|---|---|
| `p2.zhen.default` | zhen, user | primed | `FROZEN_REACH`, `--ipv6-window 0` | H1, H2, H3, H7, H8 |
| `p2.zhen.first` | zhen, user | empty | `FROZEN_REACH`, `--ipv6-window 0` | H7, H8 |
| `p2.zhen.root` | zhen, root | primed | `FROZEN_REACH`, `--ipv6-window 0` | H3 |
| `p2.zhen.learned` | zhen, user | empty | `--reach learned --no-neighbor-watch --ipv6-window 0` | study 1's mechanism inside 0.8.1: the bridge (PLAN.md), descriptive |
| `p2.zhen.product` | zhen, user | primed | none: the binary as shipped | the product's wall clock, descriptive, outside the nmap comparison |
| `p2.nmap.{root,user}.T{3,4,5}` | nmap `-sn`, root and user | — | `-T3`, `-T4`, `-T5` | H1, H2 |
| `p2.nmap.{root,user}.T2` | nmap `-sn`, root and user | — | `-T2` | H1, H2, in blocks whose index in the cell is a multiple of 4 |

Every zhen condition is `--discovery-only` and reads and writes its own store through `ZHEN_HISTORY`. *Primed* is a
copy of the block's store, made by five scans of the testbed with the table flushed before each. *Empty* is a path
that does not exist yet (`v2/harness/README.md`).

### Design

4 dispersions (1×, 5×, 50×, 500×) × 2 cache policies (flush per run, flush per block) = 8 cells, at
`config.json` → `phase2.blocks_per_cell` = **30 blocks per cell, 240 blocks**. The job generator shuffles the blocks
across cells and the conditions within each block with a seed drawn at queuing (`secrets`), recorded in
`design.json`. Dispersion is never batched. At the dry run's measured durations that is ~3 min per block, or ~50 min
with -T2, about 60 hours of machine time.

### Hypotheses

Each hypothesis names its refutation condition. Section 5 says how each one is computed.

**H1 (speed at matched recall).** In every cell, zhen's default is faster than every nmap template that matches its
recall.
A template *matches* in a cell when its recall over the cell's runs is not significantly below zhen default's
(McNemar on paired per-host outcomes within blocks, against all ten manifest responders).
*Refuted if* in any cell, cold arm or warm arm, a matching template's time is not significantly longer than zhen
default's (Mann–Whitney U, section 5), or its median time is lower.

**H2 (the advantage grows with dispersion).** Let *A(d)* be the median time of the fastest nmap template that
matches zhen default's recall at dispersion *d*, divided by zhen default's median time, in the cold arm.
*Refuted if* the bootstrap interval (section 5) of A(500×) / A(1×) contains 1 or lies below it. A(d) is reported
at all four dispersions, with the speed/recall plot of every condition per dispersion. That plot is the paper's
central figure, as in study 1.

**H3 (privilege, restated for macOS 27).** On the reachable responders, unprivileged zhen's default finds what root
zhen finds.
*Refuted if* in any cell, root zhen's recall on R8 is significantly higher than unprivileged zhen default's
(McNemar on paired per-host outcomes within blocks).
Not tested, reported: root zhen's recall over all ten, and how often it finds r06 and r08. They are visible to
root only through the neighbour table, which the OS withholds from the unprivileged run. That gap is the OS's, it is
measured, and the paper states it as a finding, not as a property of zhen.
*Validity condition, not a result:* every root zhen run must show ARP from the scanner on the wire, read from that
run's capture, not from its artifact. A run without it is excluded (section 7).

**H7 (complete on what it can reach).** Cold, unprivileged zhen finds every reachable responder at every
dispersion: both its default (primed) and its first scan (empty history).
*Refuted if* for `p2.zhen.default` or `p2.zhen.first`, at any dispersion, P(all R8) over the cold arm's runs is
**below 0.95**. That is the rule phase 1 used to choose the 2 s first-scan wait, applied to the point estimate and
reported with its bootstrap interval. H7 is a threshold claim and carries no p-value.
*Restated from PLAN.md* ("recall 1.00 cold at every dispersion"), which was written for a zhen that reads the
neighbour table. Unprivileged, on macOS 27, r06 and r08 cannot be found at all, so H7 against all ten would be
refuted by the OS before any block ran. Decided by JC at the freeze (LEDGER 2026-12-02).
*What phase 1 predicts, stated before phase 2 so it cannot be explained away afterwards:* with primed history, P97
gave P(all R8) of 0.95, 1.00, 0.80 and 0.85 at 1×, 5×, 50× and 500×. A primed store holds enough cold samples that
the first-scan wait is not used, so the 2 s value does not reach the default. **H7 is expected to be refuted for
the default at 50× and 500×.** If it is, the paper says so in the abstract.

**H8 (history makes a scan faster).** Primed history is faster than empty history at equal recall.
*Refuted if* at any dispersion, in the cold arm, `p2.zhen.default`'s recall on R8 is significantly below
`p2.zhen.first`'s (McNemar), or its time is not significantly shorter (Mann–Whitney U), or its median time is
longer.
*What phase 1 predicts:* primed history cost 130–280 ms at 1×–50× and saved ~600 ms at 500×, at a 1.5 s first-scan
wait. **H8 is expected to be refuted at 1×–50×.**

H5 is retired and H6 is answered by study 1 (PLAN.md). The numbers H1–H8 keep their meaning across both studies.

---

## 4. Phase 3 — replicate (home network)

**Question:** does phase 2's ordering hold on real devices?

| | |
|---|---|
| Network | `config.json` → `home.cidr` only, inside `home.window` on the mini's own clock. The runner refuses anything else (`RUN.md`) |
| Conditions | zhen default (user, primed by priming, `FROZEN_REACH`, `--ipv6-window 0`), zhen root (the same, as root), nmap `-sn` root `-T5`, nmap `-sn` user `-T4`. Shuffled within each block |
| Priming | zhen default with the same flags, a few scans per night inside the window, for `home.priming_nights` nights, before the first phase 3 block, into the store phase 3 reads |
| Schedule | `home.blocks` blocks, spread evenly across `home.slots_per_night` equal slots of the window |
| Cache | flush per block. Each run's `cold`/`warm` is recorded |
| Ground truth | **pseudo-ground truth**: the union of every condition's finds in the block and every address in `home.cidr` seen in that block's capture. Declared now and labelled as pseudo-ground truth wherever it is used |
| Covariates | Wi-Fi channel utilisation per run (`wdutil`), thermal state, zone and UTC offset |
| Privacy | raw captures and artifacts stay in the mini's private folder. Committed records carry salted hashes of hardware and network addresses, never names (`RUN.md`) |

**R1 (H1 on real devices).** zhen's default is faster than each nmap condition that matches its recall against
the pseudo-ground truth, warm and cold runs pooled (flush per block leaves one cold run per block; the cold runs are also reported alone).
*Refuted if* a matching nmap condition's time is not significantly longer (the H1 rule, section 5).

**R3 (H3 on real devices).** On the addresses unprivileged zhen can reach (those that answered any probe it sent,
in any condition of the block), root zhen finds nothing more.
*Refuted if* root zhen's recall on those addresses is significantly higher (McNemar). What root zhen finds through
the neighbour table alone is reported, by count only.

Phase 3's runs have no manifest, so H2, H7 and H8 are not tested there. Their quantities are reported
descriptively against the pseudo-ground truth.

---

## 5. Analysis plan, fixed in advance

Study 1's analysis plan, kept so that one paper uses one method:

- **Times:** medians and interquartile ranges, never a mean alone. Between conditions: **Mann–Whitney U**,
  two-sided, with **Cliff's delta** as the effect size.
- **Recall:** **McNemar's test** (exact, binomial on the discordant pairs) on paired per-host outcomes within a
  block, pooled over the cell's blocks.
- **Intervals:** bootstrap over blocks, **10,000 resamples**, percentile intervals, seed `20261202`, at the
  corrected level.
- **Multiplicity:** the hypotheses that carry a test are H1, H2, H3 and H8 in phase 2, and R1 and R3 in phase 3.
  That is six. Each gets α = 0.05 / 6 (Bonferroni). Within a hypothesis, its comparisons across cells and templates
  are corrected by Holm at that α. H2's interval is taken at the same corrected level. H7 is a threshold claim and
  carries no test.
- **Cold and warm are two results,** never pooled in phase 2. Study 1's 2026-09-13 amendment rule.
- **Recall denominators** are named wherever a recall appears: manifest (10), R8, or pseudo-ground truth.

The analysis is `v2/analysis/phase2.py`. It is written and run on the pilot's records, and committed **before
phase 2's first block**. S10 runs it unchanged. Anything else computed afterwards is labelled exploratory.

---

## 6. Before phase 2: the pilot's gate

After the merge, JC adds zhen's root line, which also keeps `ZHEN_HISTORY` through `sudo`. Then:

1. The study contract's row 5 (`neighbor_resolved`) **as root**, with the frozen binary, on the testbed. It must
   pass (LEDGER 2026-11-19, "root reads the neighbour table").
2. **The pilot:** one block of every phase 2 condition at each dispersion, flush per run. Its gate:
   - every root zhen run shows ARP from the scanner on the wire, read from its capture;
   - every primed root run read a store with samples (`history_samples > 0`), so `ZHEN_HISTORY` reached it;
   - every `FROZEN_REACH` run reports `first_scan_wait_millis` 2000 and `percentile` 0.97, and
     `p2.zhen.first` reports `first_scan: true`;
   - `check.py` reports no problem and no warning.

The pilot's records never enter the analysis.

---

## 7. Exclusions, fixed in advance

A run is excluded, with its reason recorded, when:

- `check.py` reports a problem: the artifact did not parse, the binary's hash differs from the freeze, the repo was
  dirty, or the run's flags and artifact disagree;
- its capture failed, or, for root zhen, its capture shows no ARP from the scanner;
- the thermal pause stopped its block;
- for phase 3, the window check refused or interrupted it.

A block whose testbed did not apply is not run (the job fails, nothing is recorded as data). The exclusion rate is
reported per condition. **If it exceeds 5%, the study is redesigned, not patched** (study 1's rule). Excluded runs
stay in `runs.ndjson`.

---

## 8. Threats to validity

- **One machine and one OS.** Mac mini (Mac18,5), macOS 27. The neighbour table being withheld from unprivileged
  non-Apple binaries is specific to this OS and shapes every unprivileged result. The paper says so where each one
  appears, and in the abstract.
- **Tuned and tested on one testbed.** Phase 1 set the values on the same four manifests phase 2 tests them on.
  The data is different but the network is the same. Phase 3 is the check against that.
- **The first-scan wait was chosen from fixed waits,** not from runs of the flag itself. The pilot checks that the
  flag is honoured, not that it performs like the fixed wait.
- **The day is not sampled** on the home network: its window is night only (`RUN.md`).
- **Pseudo-ground truth** in phase 3 can miss a device that nothing found and that sent nothing during the block.
- **Conflict of interest.** The authors built zhen and chose its defaults. The refutation conditions above, the
  predictions stated with H7 and H8, and the published data and analysis are the commitment that makes that
  declaration mean something.
- **The bridge** to study 1 (`p2.zhen.learned` at 500×) measures study 1's mechanism in a different binary on a
  different machine. Its difference from study 1 covers both, and the paper says so.

---

## 9. Deliverables

`v2/data/` (every run, excluded ones included), `v2/analysis/` (phase 1 and phase 2, runnable from the raw
records), `v2/RESULTS.md` and `v2/figures/` (S10), and the one paper covering both studies, in `paper/` (S11).

---

## 10. Amendments

None.
