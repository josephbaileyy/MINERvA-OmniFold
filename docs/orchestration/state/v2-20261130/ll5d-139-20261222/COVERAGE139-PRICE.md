# Testing v2's coverage at 139 MeV with pseudo-experiments: price

**By** limitation-resolver, 2026-12-22, for the director. From committed records only; nothing was run, and no protected or result file was opened. <!-- absence-ok: says how this price was made, not that a result is missing -->
EST = my estimate. `P` = `docs/orchestration/state/measurement-paper/5d-community-20261024`; `L` = `P/fd/receipts-ll5d`; `E` = `P/ensemble-20261207`.

**Added at commit, 2026-12-22:** the plan is now bound (`DECLARATION.md` beside this file, sha256 `a362b254a72d4a14cc29178b649ab27cc26f45e5514c4e919261aa0734d25bfd`). It takes the
recommended version: `all` only, 300 pseudo-experiments per tune, 1,060 unfolds. It runs the repeat checks four to a node, so the lower GPU price applies: about 119 node-hours expected, 333 held. No number below was changed.
The plan approves no run: each NERSC step needs its own GO, after version 2's own jobs.

## The answer
- **Price the redesigned test, not the stopped one.** The 73.0 node-hour plan (1B) never ran a pseudo-experiment. Its successor, LL5D, ran to the end at 135 on the same two held-out tunes (G18 and AR23), and the note already reports it. So v2's text should say "tested at 135, not yet at 139", not "untested".
  Search: LL5D, pseudo-experiment or coverage near 139 or 139.57, in the prose of state/v2-20261130, measurement-paper and the note @ 39656d737bbf91bafa0adf2a13f0b7f2a3b4f337
- **Recommended version:** 2 tunes, 300 pseudo-experiments each, covariance rebuilt at each tune, one reading: **1,060 unfolds**.
- **Cost:** about **186 GPU + 23 CPU node-hours** expected; 465 GPU + 67 CPU held. Running the repeat checks four to a node cuts the GPU part to about 119 expected, 333 held.
- **Earliest realistic result: 12-27 to 12-29 (EST).** It cannot make v2's date and does not hold it.

## 1. What changes at 139

| input | at 139 | cost to make |
|---|---|---|
| data file, background, universe and detector banks, flux | exist; universes139 ran on them | 0 |
| central value, model spread, 10 lateral endpoints | exist (class checks still pending) | 0 |
| the two tunes' truth ratios | **must be made.** The event files were archived to tape with checksums (1.2 GB, `P/FD-F1-REPORT.md` §4); whether the scratch copies are still there is not checked. No new events; the converter already uses 139 | under 1 node-hour; half a day of lane work (EST) |
| input list and pins, job tables, clipping calibration and gates | **must be made**; the present ones are bound to 135 files | 1–2 days of code, tests and reads (EST); gates in §2 |
| reference products for the 4 procedure controls | 3 exist (universes139); the statistical one comes with setA139 | 0 |

## 2. Cost of the recommended version

| step | expected node-h | held | basis |
|---|---|---|---|
| calibration and one gate per tune (CPU, project m5425) | 23 | 67 | 1.17 + 10.90 + 10.46 at 135 (`L/calib-3`, `L/gate-2-*`). They need 272 GiB; a GPU node has 224 |
| 1,060 unfolds, 4 per GPU node | 95 | 465 with the row below | 147.7 for 1,657 members, 12-15 (`E/ll5d-launch-run-20261215`) |
| repeat checks, 1 per job, alone on a node | 91 | – | 142.3 for 413 repeats, same run |
| pilot and debug | about 1 | 1–2 | 0.51 at 135 |

- **Wall time:** gates about 11 h, both at once; unfolds about 7 h at 64 nodes, scaled from the 12-15 run. Queue time is extra: the 135 gates waited about 40 h, across a maintenance.
- **Storage:** about 3 GB of products and 1 GB of gate files; the job form asks for about 27 GB free.
- **Files (inodes):** about 19,000 (EST), or 49,000 with the 30,000 margin. About 60,000 are free under the 90% line now, but setA139's batches come first. The raised 92% line does not cover this run.

## 3. Earliest start

| when (EST) | step | waits on |
|---|---|---|
| 12-22 to 12-23 | declaration written and bound | tier3-design, director |
| 12-23 to 12-25 | tune ratios, pins, tables, tests, reads | Joseph's next NERSC key (this one ends 12-22 23:15Z) |
| 12-25 to 12-26 | calibration, then gates | CPU only, so no conflict with setA139, cresp139 or periods139 |
| 12-26 to 12-28 | pilot, then unfolds | those three finished, and file room |
| 12-27 to 12-29 | grading and its read | – |

## 4. Smaller versions

| version | unfolds | GPU node-h expected | 1σ on a 68% coverage | chance to flag a bin that truly covers 58% / a joint region that covers 60% |
|---|---|---|---|---|
| as at 135: 300 per tune, two readings | 1,662 | 292 | 2.7 points | 78% / 84% |
| **recommended: 300 per tune, one reading** | 1,060 | 186 | 2.7 | 78% / 84% |
| 150 per tune | 760 | 133 | 3.8 | 34% / 53% |
| 100 per tune | 660 | 116 | 4.7 | 18% / 38% |
| one tune, 300 | 532 | 93 | 2.7 | 78% / 84%, at that tune only |

- **Dropping the second reading loses little.** It left out two detector bands (GEANT neutron and proton); v2's covariance includes them.
- **Going below 300 saves little,** because 454 unfolds rebuild the two covariances whatever the number. 150 would still catch a joint region that covers 50% or less (99%), but not a modest shortfall in one bin.
- **Statistical part:** this rebuilds it from 50 replicas per tune, while v2 uses 2,000. Fifty give about 10% on each statistical error. Matching 2,000 adds 3,900 unfolds, about 454 GPU node-hours at the 12-18 run's cost. I would not, unless the bins chosen are many more than 16.

## 5. Why the old test stopped, and would it recur?

| stop | cause | at 139 |
|---|---|---|
| 1B, 11-02 | multiplying about 38 variations gave some events weights over 10 times the largest single one | not in LL5D: variations are added, not multiplied |
| 1B, 11-06 | 892 of 900 draws had a truth cell with zero or negative total; a second stop ended 1B by its own rule | LL5D sets negative event weights to zero row by row; its gates passed for both tunes on 11-12 |
| LL5D gates, 11-10 | a code fault: the same weights compared at two precisions | fixed, then passed |

**It could still stop:** event positions and the tune ratios change at 139, so the gates must run again. I expect them to pass, because the construction is the same and 139 moves only the available energy, but that is not measured.
Search: LL5D, pseudo-experiment or coverage near 139 or 139.57, in the prose of state/v2-20261130, measurement-paper and the note @ 39656d737bbf91bafa0adf2a13f0b7f2a3b4f337

## For the declaration
1. **The added fluctuation term is not independent of this test.** Its three factors (1.09, 1.29, 2.98) were measured from LL5D's 135 pseudo-experiments at these same two tunes. Grading a covariance that contains it there is partly circular. Grade it separately and say so, or use another truth.
2. **Not tested, as before:** detector response, run periods, and the lateral part, which is carried over rather than rebuilt.
3. **Bins can be chosen without extra unfolds** if every member writes its fine-grid side file, as the 12-15 run did. That covers the 2D view too.
