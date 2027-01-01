# Study 2 — Results

S10: the analysis `PROTOCOL-v2.md` §5 fixed in advance, run unchanged on phase 2's and phase 3's records, then what
the data shows that the hypotheses did not ask, **labelled exploratory** wherever it appears. Phase 2 ran on the
testbed from 2026-12-07 11:28 to 2026-12-09 16:45 (240 blocks, 2,768 runs). Phase 3 ran on the home network from
2026-12-17 00:01 to 2026-12-31 04:01 (30 blocks, 120 runs, over 10 nights).

Every tested number below is recomputable, byte for byte:

```bash
.venv/bin/python v2/analysis/phase2.py --check   # v2/phase2/REPORT.md, cells.csv, tests.csv, v2/figures/phase2/
.venv/bin/python v2/analysis/phase3.py --check   # v2/phase3/REPORT.md, cells.csv, tests.csv, v2/figures/phase3/
```

Both scripts were committed before the data they judge (phase 2's on 2026-12-04, before its first block;
phase 3's final on 2026-12-15, before its first block) and are unchanged since. The environment is
`v2/analysis/requirements.txt` (exact pins), Python 3.12. The reports are the record; this document reads them.
Where it and a report disagree, the report is right and this document is wrong.

The paper is written against this document, with a person. Nothing below is a draft of the paper.

**Changed 2027-01-01 (JC).** Section 4's explanation of the cold misses was incomplete: it put them down to the short
tail alone. The packet captures, read while the paper was written, show a lost ARP reply behind every one. Section 4
now says so, and the sentences elsewhere that leaned on the old explanation follow it. **No tested number, verdict or
figure changed.** The earlier text is in git: `git show afbbf86:v2/RESULTS.md`.

---

## Summary, at the level of an abstract

On a programmable /24 of ten responders at four round-trip dispersions (1× to 500×, slowest responder 500 ms),
unprivileged zhen 0.8.1 with history completes discovery in a median **1.0 to 2.2 s, cold**, against **4.1 to
9.4 s** for the fastest `nmap -sn` template that matches its recall. Every one of the 38 matched comparisons, cold
and warm, separates completely (Cliff's δ = +1.00). **H1 is kept.** On a home network over ten nights, the
same ordering holds: zhen's default in **0.70 s** against privileged nmap `-T5`'s **3.37 s** at matched recall of
the pseudo-ground truth. **R1 is kept.**

**H7 is refuted, and the abstract must say so.** Cold, unprivileged zhen's default found all eight reachable
responders in only **83% of runs at 500×** (25 of 30; bar 95%). Every miss is the same host, `r10`, one of the
two 500 ms responders and the only one that loses packets (15%), in a run that lost its first ARP reply and ended at
about 1.3 s, before the retry paid off (exploratory, section 4). Phase 1 predicted this refutation at 50× and
500×; it held at 50× (97%). zhen's **first scan** (empty history) passes H7 at every dispersion.

**H8 is refuted at 1×–50×, as phase 1 predicted:** primed history makes the scan *slower* there, by about 130 ms
(2.17 s against 2.03 s at 1×, δ = −1.00). At 500× history makes it faster (1.04 s against 2.04 s).

**H2 is kept, narrowly, and its survival is the result most open to challenge.** The advantage ratio
A(500×)/A(1×) is 1.39 with a 99.17% interval of [1.01, 1.41]. A(d) is not monotone (2.84, 4.34, 2.01, 3.95), and
the high value at 500× comes from zhen's default being fast there, because its tail is short. The same short tail
leaves `r10` with only its own wait, which is too short for a retry, and that is what refutes H7 at 500× (exploratory
analysis, section 4). Measured against the first scan, which is complete at
500×, the ratio would be below 1.

**H3 and R3 are kept:** on what an unprivileged scan can reach, root zhen finds nothing more, on the testbed (R8)
or at home. Root finds the two testbed responders unprivileged zhen cannot (`r06` tcp-only, `r08` silent) in
every run, through the neighbour table that **macOS 27 withholds from an unprivileged non-Apple binary.** That gap
is the operating system's, it shapes every unprivileged result here, and it belongs in the abstract.

Scope, which the abstract must carry: one Mac mini (Mac18,5), one macOS (27.2.1), one zhen binary (0.8.1, sha256
`e10ac616…`), a testbed tuned and tested on the same four manifests, and a home network that at night showed a
median of **2 devices per block (range 1 to 3)**, with the scanner on Ethernet and no Wi-Fi measured.

---

## 1. What was measured, and whether the record holds

| | Phase 2 (testbed) | Phase 3 (home) |
|---|---|---|
| Blocks | 240 of 240 (30 per cell, 8 cells) | 30 of 30 (10 per slot, 3 slots) |
| Runs | 2,768 | 120 |
| Excluded (§7) | **1** (0.04%) | **0** |
| Highest per-condition exclusion rate | 0.4% (`zhen.root`), against the 5% rule | 0% |
| Binary | one sha256 on every zhen run | the same |
| Data | `v2/data/phase2/runs.ndjson`, sha256 `d6ea80fa…` | `v2/data/home/phase3.ndjson`, sha256 `5c2aaadd…` |

The one excluded run is root zhen's in `p2-d1-block-007`, the first phase 2 block. It carries the warning
"discovery stage.late_replies missing": 0.8.1's root engine never writes that field on a warm cache, and the
harness was corrected to treat it as optional for root after this run (LEDGER 2026-12-07; a harness correction,
not a protocol change, since the field is absent by construction in the frozen binary). The frozen rule excludes
a warned run, so it is excluded. `phase2.py` files every check warning under the label
`flags_and_artifact_disagree`, which is the label the report shows.

Phase 3's validity conditions hold on every run: every root zhen run's capture shows ARP from the scanner; thermal
level 0 throughout; zone America/Mexico_City at −0600 throughout; NTP offset at block start never above 3 ms.

### Departures from the plan, none of them a protocol amendment

`PROTOCOL-v2.md` §10 records no amendment. These are the operational events between the freeze and the last
block, each in the ledger on the day it happened:

| | What | Effect on the analysis |
|---|---|---|
| 2026-12-02 to 12-04 | The pilot's blocks stopped on thermal pressure; the cause was the mini's fan, which had stopped. Restarted; the pilot rerun and its gate met | none: the pilot never enters the analysis |
| 2026-12-04 | The testbed's CPU spinners run continuously through every phase 2 block, as in phase 1 (JC) | phase 2's testbed matches phase 1's |
| 2026-12-07 | Harness correction: `late_replies` optional for root zhen's discovery stage | one run recorded before it is excluded (above) |
| 2026-12-07 | The mini's Wi-Fi turned off before phase 3; the scanner is on Ethernet only | **the Wi-Fi covariate is `not_applicable` on every phase 3 run**: channel utilisation was not measured (section 5) |
| 2026-12-11 | Power cuts: priming night 11 Dec lost; one make-up night, 16 Dec (JC) | priming reached its 7 nights (9, 10, 12–16 Dec) |
| 2026-12-18 to 12-23 | Power cuts: phase 3 nights 18 and 20–23 Dec refused by the window check, never run; rescheduled to 27–31 Dec under new block ids with the same seeds and slots (JC) | 30 of 30 blocks, over 10 nights in 15 days; no block was interrupted, so none is excluded |

---

## 2. Phase 2: the five hypotheses

Denominators, as §5 requires: **recall of 10** is against the whole manifest; **R8** is the eight responders that
answer an ICMP echo, the most an unprivileged scan on macOS 27 can find. α = 0.05/6 per tested hypothesis, Holm
within it; intervals are bootstrap over blocks at 99.17%. Cold and warm are separate results, never pooled.

| Hypothesis | Verdict | One line |
|---|---|---|
| H1 speed at matched recall | **kept** | 38 of 38 matched comparisons favour zhen, every one with δ = +1.00 |
| H2 the advantage grows with dispersion | **kept** | A(500×)/A(1×) = 1.39 [1.01, 1.41]; A(d) not monotone |
| H3 privilege, on R8 | **kept** | root and unprivileged zhen are never significantly different on R8 |
| H7 complete on R8, cold | **refuted** | default: P(all R8) 0.833 at 500× |
| H8 history makes a scan faster | **refuted** | slower at 1×–50×; faster at 500× |

### H1 · speed at matched recall — kept

| arm | d | zhen default, median | fastest matching template | its median | ratio |
|---|---|---|---|---|---|
| cold | 1× | 2.166 s | `nmap.root.T5` | 6.146 s | 2.84 |
| cold | 5× | 2.160 s | `nmap.root.T5` | 9.365 s | 4.34 |
| cold | 50× | 2.139 s | `nmap.root.T5` | 4.295 s | 2.01 |
| cold | 500× | 1.040 s | `nmap.root.T5` | 4.112 s | 3.95 |
| warm | 1× | 1.497 s | `nmap.root.T5` | 6.147 s | 4.11 |
| warm | 5× | 1.289 s | `nmap.root.T4` | 16.899 s | 13.1 |
| warm | 50× | 1.169 s | `nmap.root.T5` | 4.303 s | 3.68 |
| warm | 500× | 1.112 s | `nmap.root.T5` | 4.116 s | 3.70 |

Matching is decided per template by McNemar on recall of 10. Every privileged template (`-T2` to `-T5`) matches
in every cell. Unprivileged nmap matches only at `-T2`, at 1×, 5× and 500× (not 50×), and takes 24 to 42 minutes a
scan when it does. Unprivileged `-T3` to `-T5` never match: their recall of 10 is between 0.00 and 0.41 in every
cell: without root, `nmap -sn` detects a host only by a TCP connection attempt to port 80 or 443, which most of
the manifest's hosts do not answer. Every Mann–Whitney comparison of a matching template against zhen
has p ≤ 0.00021, under its Holm threshold, and δ = +1.00: no nmap run in any matched comparison was faster than
any zhen default run in the same cell.

### H2 · the advantage grows with dispersion — kept

| d | A(d), cold | 99.17% interval |
|---|---|---|
| 1× | 2.84 | [2.83, 3.11] |
| 5× | 4.34 | [3.36, 9.44] |
| 50× | 2.01 | [2.00, 2.06] |
| 500× | 3.95 | [2.98, 3.99] |

**A(500×)/A(1×) = 1.39 [1.01, 1.41].** The refutation condition, an interval containing 1 or lying below it, is
not met, by 0.01. The protocol tests the two ends only, and the two ends say *grows*. The curve between them does
not: A(5×) is high because privileged nmap is slow and variable there (`-T5`'s median 9.37 s, IQR 7.26–79.47 s),
and A(50×) is low because nmap is fast there (4.30 s). Read as a claim about a trend, H2 has two points for it and
the middle of the curve against it. What carries A(500×) is section 4's first finding.

### H3 · privilege, on R8 — kept

Across the 8 cells, root zhen and unprivileged zhen default disagree on an R8 host at most 5 times in a cell (cold,
500×: root 5, default 0; p = 0.0625 against a Holm threshold of 0.00104). Nowhere is root significantly higher.

Reported, not tested (§3): **root zhen's recall of 10 is 1.000 in every cell**, finding `r06` (tcp-only) and `r08`
(silent) in every run. Unprivileged zhen's recall of 10 is 0.78 to 0.80. Those two hosts resolve on the wire in
every run (phase 1: ARP replies from both in 100% of 1,440 runs); macOS 27 does not let an unprivileged non-Apple
process read the neighbour table that holds them (LEDGER 2026-11-19). The privilege gap on this testbed is two
hosts out of ten, it is the operating system's, and zhen's unprivileged path has no way to close it.

### H7 · complete on what it can reach — refuted

P(all R8): the fraction of cold runs that found all eight. Bar: 0.95. No test; a threshold claim.

| | 1× | 5× | 50× | 500× |
|---|---|---|---|---|
| `zhen.default` (primed) | 0.967 | 1.000 | 0.967 | **0.833** [0.633, 1.000] |
| `zhen.first` (empty) | 0.967 | 0.967 | 1.000 | 1.000 |

**The default is refuted at 500×.** Phase 1 predicted, and the protocol wrote down before phase 2's first block,
that the default would be refuted at 50× and 500×. It was refuted at 500× and held at 50× (29 of 30). The first
scan, which uses the 2 s first-scan wait phase 1 chose, is complete in at least 29 of 30 runs at every dispersion.
In words the abstract can use: **zhen's first scan of a network finds everything it can reach; once it has
history, it can miss a slow host that loses a packet, on a network whose round trips span 500×.** (The loss is
section 4's finding, and exploratory. `r09`, as slow and without loss, was never missed.)

### H8 · history makes a scan faster — refuted

| d | median time, primed / empty | δ | p | outcome |
|---|---|---|---|---|
| 1× | 2.166 / 2.033 s | −1.00 | 3.0e−11 | **refutes** |
| 5× | 2.160 / 2.030 s | −1.00 | 3.0e−11 | **refutes** |
| 50× | 2.139 / 2.032 s | −0.73 | 1.1e−06 | **refutes** |
| 500× | 1.040 / 2.035 s | +0.53 | 0.0004 | supports |

Recall on R8 is never significantly different (largest disagreement: 500×, primed misses 5, empty 0, p = 0.0625).
This is the prediction phase 1 made (primed cost 130–280 ms at 1×–50× and saved ~600 ms at 500×), confirmed in
direction and close in size.

### Descriptive conditions

`p2.zhen.learned`, study 1's mechanism (`--reach learned --no-neighbor-watch`) inside 0.8.1, reaches a recall of
10 of 0.00, 0.40, 0.58 and 0.60 at 1×, 5×, 50× and 500×, in 0.39–0.40 s, cold. At 500×, the bridge to study 1, it misses `r06`, `r08`, `r09`
and `r10` in every one of its 30 cold runs (section 4). `p2.zhen.product`, the binary as shipped (IPv6 window on,
shipped defaults), matches the default's recall within 0.02 and is about 0.5 s slower: 2.64–2.67 s cold at 1×–50× and 1.60 s at 500×.

---

## 3. Phase 3: the home network

**Recall here is never against a manifest.** It is against the **pseudo-ground truth** (every included run's finds
in the block, plus every address seen sending in the block's capture) or against **U**, the addresses an
unprivileged scan can reach (default zhen's probe answers plus unprivileged nmap's finds). Both are declared in
`PROTOCOL-v2.md` §4 and `phase3.py`'s docstring, and both can miss a device that nothing found and that sent
nothing.

| per block | addresses |
|---|---|
| pseudo-ground truth | median **2**, range 1–3 |
| of which only seen on the wire, found by no scan | 0 in every block |
| U | median 2, range 1–3 |

| condition | runs | recall of pseudo-ground truth | P(all of it) | recall of U | median time |
|---|---|---|---|---|---|
| `zhen.default` | 30 | 0.89 [0.79, 0.97] | 0.73 [0.50, 0.93] | 1.00 | **0.701 s** |
| `zhen.root` | 30 | 1.00 | 1.00 | 1.00 | 0.718 s |
| `nmap.root.T5` | 30 | 1.00 | 1.00 | 1.00 | 3.372 s |
| `nmap.user.T4` | 30 | 0.62 [0.51, 0.74] | 0.30 [0.10, 0.53] | 0.71 | 22.896 s |

### R1 · speed at matched recall — kept

Privileged `-T5` matches zhen default's recall of the pseudo-ground truth (it finds 8 address-blocks zhen does not,
zhen none that it does not; McNemar p = 0.0078, so `-T5` is significantly *higher*, which is a match). It is
slower in every pairing: 3.372 s against 0.701 s, δ = +1.00, p = 3.0e−11. Cold runs alone (descriptive): 3.686 s
against 0.701 s. Unprivileged `-T4` does not match (zhen 18, nmap 0; p = 7.6e−06) and is not compared on time.

The home dry run (2026-12-08) had raised the possibility that R1 against unprivileged `-T4` might genuinely fail on
a near-empty /24, with zhen at 2.04–2.06 s and `-T4` at 1.72–1.76 s. With seven nights of priming, zhen's default
took 0.70 s, and `-T4` took 22.9 s, so the question did not arise.

### R3 · privilege, on U — kept

On U, root zhen and default zhen disagree on no address in any of the 30 blocks (0 / 0, 48 address-blocks). Root
zhen found 6 addresses through the neighbour table alone, one in each of 6 runs, one of them in U. Default zhen's
shortfall against the pseudo-ground truth (0.89) is therefore entirely devices that answered no probe an
unprivileged scan can send: the same kind of gap as the testbed's `r06` and `r08`, on real devices.

### H2 and H7, descriptive only (§4)

A, the fastest matching nmap condition's median over zhen default's, pooled: **4.81 [3.83, 6.09]**, larger than any
cold testbed value. Default zhen found the whole pseudo-ground truth in 0.73 of blocks; no threshold is claimed,
because the pseudo-ground truth includes what root alone can see.

---

## 4. What the measurements say that the hypotheses did not ask — exploratory

Everything in this section was computed after the pre-registered runs, from the same records, and carries no test.
Its numbers are printed by two scripts:

- `.venv/bin/python v2/analysis/s10_exploratory.py`, from `v2/data/phase2/runs.ndjson` and the four manifests.
- `python3 paper/scripts/explore_v2.py --print`, for everything about ARP, `r10`'s own wait and when the tail is read.
  It reads `paper/data/explore_v2.json`, taken from the 360 cold captures of unprivileged zhen with history policy
  (`zhen.default`, `zhen.first`, `zhen.product`). Each capture's SHA-256 matched its run's record. The captures are
  not in git.

### Every cold miss begins with a lost ARP reply

Cold, the Mac must hear `r10`'s ARP reply before it can send `r10` an echo request, so a first contact takes two round
trips, about 1,000 ms. `r10` drops 15% of its packets; `r09`, its twin at 500 ms, drops none.

| 360 cold runs | `r10` found | `r10` missed |
|---|---|---|
| first ARP reply arrived | 314 | **0** |
| first ARP reply lost | 28 | **18** |

All 18 misses of a reachable host, in the three conditions together, are `r10` in a run that lost its first ARP reply.
`r09` was never missed. In 11 of the 18, `r10`'s echo reply did reach the wire, 3 to 612 ms after the scan had ended; in
the other 7 no ARP reply from `r10` was captured at all.

### What ends the scan: a device's own wait, or the tail

zhen 0.8.1 listens to a device it knows for the longer of two waits (zhen-core `b6636fa`):

- **The device's own wait** (`ReachPlan`): the 97th percentile of that device's past cold first contacts, or their
  maximum while there are fewer than five, × 1.25 and at least 50 ms more. For `r10` that was usually 1,250 ms. It is not
  the network-wide `reach.expected_wait_millis` in the table below.
- **The tail** (`SweepClock.tailBudget`): an RTT estimator's smoothed round trip plus four times its variation, fed only
  by unambiguous replies and clamped to between 250 ms and 2 s.

Once the tail has run out, the scan can end as soon as every known device has answered. Read from every cold default
run's artifact:

| d | tail, median | network-wide wait from history (`reach.expected_wait_millis`), median | sweep elapsed, median |
|---|---|---|---|
| 1× | 2,000 ms (the ceiling) | 1,000 ms | 2,147 ms |
| 5× | 2,000 ms (the ceiling) | 1,000 ms | 2,142 ms |
| 50× | 2,000 ms (the ceiling) | 1,000 ms | 2,120 ms |
| 500× | **268 ms** | 1,000 ms | 1,022 ms |

**H8, at 1×–50×.** The tail sits at its 2 s ceiling, so the primed scan waits at least as long as the empty-history scan
(whose first-scan wait is also 2 s), and ends about 130 ms later (2,147 against 2,020 ms elapsed, median, at 1×): **H8
is refuted there.**

**H2, at 500×.** The tail is short, so the scan usually ends at about 1 s, when the last known device answers: **H8 holds
there, A(500×) is high, and H2 survives.**

**H7, at 500×.** With a short tail, `r10` has only its own wait. All five default misses ended between 1,302 and 1,313 ms,
after that 1,250 ms had run out (the last 50 ms or so were not traced). The margin of 1.25 leaves no room for a retry:
with four transmissions spread over the wait, the first retry leaves at about 0.31 of a normal first contact, so the
answer comes at about 1.31 at the earliest. In `p2-d500-run-025` it came at 1,314 ms and the scan had ended at 1,302. At
1×–50× the 2 s tail hides how small the margin is, and the default has two `r10` misses in 90 runs.

**Why the tail is 2 s on three networks and 268 ms on the fourth.** It is read once, after the last transmission has gone
unanswered for one resend interval. The last transmission to a 500 ms host leaves at about 0.91 s and the first 500 ms
replies arrive at 1.00 s. At 1×–50× the resend interval is 110 to 150 ms, so the tail is read just after those replies,
which drive it to its ceiling or near it. At 500× the interval is 25 ms, so the tail is usually read just before them. Replaying
the estimator on each run's recorded round trips gives the recorded tail within 4 ms in all 360 runs.

What is established: H2's pass and H7's failure at 500× both follow from the short tail, so they are not independent.
What is not: that a longer margin would fix H7. That needs a new test, and it is a question for zhen-core.

Counterfactual, stated so it cannot be read as a result: measured against the first scan (complete at 500×), A
would be 6.146/2.033 = 3.02 at 1× and 4.112/2.035 = 2.02 at 500×, a ratio of 0.67. **H2's survival depends on
the configuration that fails H7.**

### The bridge to study 1 reproduces study 1's failure exactly

Study 1's cold misses were always the same two addresses, the two 500 ms responders, because its declaration
budget (~370 ms) was shorter than the slowest host (`RESULTS.md`, "The declaration budget is shorter than the
slowest host"). Study 1's mechanism inside 0.8.1 (`p2.zhen.learned`, cold, 500×, study 1's exact manifest) misses
**`r09` and `r10`, the two 500 ms responders, in all 30 runs**, with a sweep of 381 ms (tail 267 ms). It also
misses `r06` and `r08` in every run, which the neighbour table supplied in study 1 and macOS 27 withholds here.
Study 1's 0.80 becomes 0.60: the 0.20 is the operating system, and the rest is the same mechanism on a different
binary and machine, as `PLAN.md` said this bridge would have to be read. 0.8.1's history-based wait finds `r09`
every time and `r10` in 25 of 30 cold runs at 500×: most of study 1's defect is fixed, and the remainder is H7.

### The home network is small at night

Phase 3's verdicts rest on a median of 2 devices per block. They are verdicts about real devices (one to three of
them) under the window's conditions, and they are not evidence about a busy network.
The dry run had already shown 2 devices at night; the protocol's window was chosen before that was known.

---

## 5. What the data will not support

- **Anything about Wi-Fi.** The Wi-Fi covariate was `not_applicable` on all 120 phase 3 runs (the mini on
  Ethernet, its radio off since 2026-12-07). Phase 3's question named "sleeping phones, Wi-Fi power save"; the
  scanner was wired, and what sleeping devices did on the far side of the access point is not separated from
  anything else.
- **Daytime.** The home window is 00:00–06:00. Day was not sampled (§8).
- **A trend in H2.** Two points pass the test; the middle of the curve does not rise.
- **A busy network.** See section 4.
- **Another machine or OS.** Every unprivileged result depends on macOS 27 withholding the neighbour table, and
  every time on one Mac mini.
- **Unprivileged nmap at `-T3` to `-T5` as a fair speed comparator.** It never matches recall, on the testbed or
  at home, and is compared on time nowhere.

---

## 6. Figures

| file | what |
|---|---|
| `figures/phase2/fig1_speed_recall_cold.{pdf,png}` | every condition's recall of 10 against its median time, per dispersion, cold arm: **the central figure** (§3) |
| `figures/phase2/fig2_speed_recall_warm.{pdf,png}` | the same, warm arm |
| `figures/phase2/fig3_advantage.{pdf,png}` | A(d) per dispersion, with its interval |
| `figures/phase3/fig1_speed_recall.{pdf,png}` | phase 3's four conditions: recall of the pseudo-ground truth against median time, with intervals |

---

## 7. The result a reviewer will attack first

**H2.** It passes its frozen test by 0.01 at the lower end of the interval, its curve is not monotone, and section 4
shows that its high point at 500× is bought by the same short tail that leaves the default no time to recover a lost
packet from the slowest host there. The defensible statement is narrower than "the advantage grows with dispersion":
**zhen's default is two to four times faster than the fastest matching nmap at every dispersion, cold, and at 500× part of that margin is
paid for in completeness.** The paper should state H2 as kept under its frozen condition, and give section 4's
mechanism and counterfactual beside it, not in a limitations section.
