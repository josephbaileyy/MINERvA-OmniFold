# C2's development runs K1: the launch (c2-dev-20261223)

**State: K1 is complete, and no setting of C2 passes it: the verdict is STOP (see "The result of K1"). The director has ended C2's route (C2-STOP-1223).** estimators, 2026-12-23.

200 pseudo-experiment runs choose C2's setting: nine settings and B0, 20 seeds each (`smooth_dev.py`, K1). The first of them is C2's first counted run.

## Stages
Each stage has its own launcher, form and GO, and so has each fetch.

| Stage | What | Shape | At most |
|---|---|---|---|
| `smoke` | 4 of the 200 rows (D 64, 128, 256 at c 0.001, and B0) | 1 GPU node in CPU mode, debug, 4 lanes | 0.5 node-hours |
| `main` | the other 196 | 10 nodes, regular, 1 hour, up to 8 lanes | 10 node-hours |
| `redo1` to `redo9` | only rows that time or memory cut off, unchanged | chosen then | what the budget leaves |
| `products` | brings the 200 results home; no job | login node | 0 |

Account m3246_g. K1 is priced at 7.6 node-hours (200 x 0.0379). All jobs together stay at or under 11.4; above that it goes to the director first.

## The smoke
Job 63747484 on 23 December: 418 s on one node, 0.12 node-hours. Four rows of 363 to 380 s, all ended with 0, no refusal, no STOP. Peaks: 16.8 GiB for D 256, 10.3 to 10.5 GiB for the others.
The three fits of C2 took the subsample overlap test. The nine configurations made there are the sent ones, bit for bit. Log: `receipts/fetch-20261223T100145Z/` on branch `receipts/c2-smoke-20261223`.
So `main` runs 8 lanes, and its last row starts 760 s before the limit. `records.py plan` gives a price of 5.0 node-hours, and all 196 rows can start even if they take twice as long.

## The result of K1
`smooth_select.py k1`, run on 23 December at main's 48121ab4585de30eb0a4570595c007b9dd11ac9a on the 200 results. **No setting passes, so its verdict is STOP.** By the declaration the director rules on every STOP.

The criterion (s5e's C3): over the 20 pseudo-experiments, none of the 153 reported numbers has a mean residual above 3.6 standard errors, and none has |mean pull| > 0.5 together with |t| > 3.

| Setting | Numbers with abs(t) > 3.6, of 153 | Largest abs(t) | Median abs(mean residual), 42 EW cells | Largest, 42 EW cells | K1 |
|---|---|---|---|---|---|
| D 64, c 0.01 | 150 | 405.3 | 2.07% | 24.26% | fail |
| D 64, c 0.001 | 146 | 199.7 | 1.00% | 11.78% | fail |
| D 64, c 0.0001 | 145 | 100.1 | 0.56% | 5.03% | fail |
| D 128, c 0.01 | 149 | 378.5 | 2.28% | 24.17% | fail |
| D 128, c 0.001 | 150 | 191.9 | 1.14% | 11.51% | fail |
| D 128, c 0.0001 | 145 | 102.3 | 0.47% | 4.55% | fail |
| D 256, c 0.01 | 149 | 397.9 | 2.15% | 24.00% | fail |
| D 256, c 0.001 | 148 | 181.0 | 1.07% | 11.37% | fail |
| D 256, c 0.0001 | 125 | 91.9 | 0.31% | 4.18% | fail |
| B0, for comparison | 56 | 8.6 | 0.11% | 0.28% | fail; decides nothing |

- **B0 reproduces its earlier run:** the five numbers match `s5e/cand/dev_receipt.json`, so its committed numbers stay the reference.
- **A second calculation,** written separately from the results and the committed functionals, gives the same counts, medians and maxima for all ten.
- **No coverage of C2:** in `table.json` all pulls, and with them `cov68`, `cov95` and their pooled values, are formed with B0's sigma, not with a setting's own. The mean pulls serve K1's rule; the coverages decide nothing. The results index lists them as "coverage68" and "coverage95" all the same.
- **Within the grid** the residuals are smallest at the smallest c and the largest D. Both are the grid's edge. The settings were fixed before any result was seen; this is an observation, not a proposal.
- **The runs:** 200 of 200 rows with a result, all with exit code 0, no refusal, no redo. Smoke and `main` (job 63752872, 43 minutes on 10 nodes) used 7.27 node-hours. A row of `main` took 919 s on average, 2.5 times as long as in the smoke: 8 rows shared a node instead of 4.

`k1/` holds `table.json`, `selection.json`, both job records (`records-smoke.json`, `records-main.json`) and the sha256 of the 200 results (`SHA256SUMS.txt`). None holds a configuration value.
Logs: `receipts/fetch-20261223T140139Z/` on `receipts/c2-main-20261223`, and `receipts/fetch-20261223T140545Z/` on `receipts/c2-products-20261223`.

## Rules it follows
tier3-design's clarification 7 (#2749, on main as 064c3a791cf64ee26addbecfe1fe1d1494a85376):
- **Threads:** 8 lanes with 32 threads each. A lane that may use fewer than 32 CPUs stops everything.
- **Lanes in `main`:** 192 GiB divided by the smoke's largest peak, at most 8. Above 48 GiB: director.
- **Price check:** twice the smoke's time for each row's class, summed, divided by the lanes, plus the smoke's own hours. Above 11.4: director. `records.py plan` computes both, and says how many rows can start in time.
- **Lanes in a redo:** from the largest peak of any stage so far. After a STOP a redo needs a clearance: if memory ran out although the rule was kept, that is the director's and tier3-design's.
- **What may be read before K1 is complete:** exit code, time, peak memory, refusal, which overlap test. `records.py` takes nothing else, and a run's stdout stays at NERSC unread.
- **A row that has a product, but whose exit code isn't 0, or is missing:** the product isn't used until tier3-design and the director have seen the row's error output (the director, 23 December). `exit_codes.py` lists these rows; see below.
- **A max_iter refusal is a result** and isn't run again. If the smoke takes the full overlap test, tier3-design hears it.
- **From the smoke's first row on, no program changes.** If one has to, no row counts, and it goes to the director.

The director:
- **Configurations are private** (CONFIG-PRIVATE-1223). `smooth_dev.py manifests` made them here (C2-GRID-LOCAL-1223; the command is below). The smoke makes them again from the staged inputs and compares them bit for bit. A difference stops the job and goes to the director.
- **The freeze gate comes first** and has to pass for C2.
- **The 200 results are private too:** a folder outside every checkout with a second copy, and their sha256 list here. After the selection `table.json`, `selection.json` and the
  job records are committed, once it is checked that they hold no configuration value.

## How a job works
1. It checks every sent file, the environment (python, numpy, scipy, lightgbm), and that B0's refinement loads (it needs ROOT).
2. It lists the rows without a result, heaviest first. Each lane takes the next free row by making its folder, so no row starts twice with GNU's `mkdir`. The submit script of `main` stops if the login node has another one; that the compute nodes have the same is an assumption. If a row did run twice, the second run would end with an error and stop the job.
3. A row ends with a product or a recorded max_iter refusal. Anything else writes STOP, and no new row starts.
4. No row starts in the last part of the job: twice the slowest time so far, at least four minutes. Two minutes before the limit it ends what still runs, so the records are always written. What is left goes to a redo.
5. It prints the largest peak, and says if that is above the smoke's.
6. Once all 200 rows have a result, it writes `k1/SHA256SUMS`, which `smooth_select.py` takes. If only this list is missing, a redo writes it and runs nothing.

## Before the results are read
- `smooth_select.py` (#2743) is on main.
- **`exit_codes.py` lists the rows that have to be cleared,** from what the fetch of every stage printed, smoke and redos included:

      python3 -I -B exit_codes.py <s.out of smoke> <s.out of main> [<s.out of redo1> ...]

  A row is listed if it has a product and its exit code isn't 0, or is missing. Neither "no STOP" nor "K1 COMPLETE" shows such a row: `job.sh` writes no STOP for a row that ends in the last 120 s, `records.py` counts every
  product, and a redo leaves out a row that has one. Also listed: a refusal whose exit code isn't 1, a row with results in two stages, and a row without a result.
  The list goes into the form for `products`. That form isn't signed, and `smooth_select.py` doesn't run, until the list is empty or the director and tier3-design have cleared each row.
- Every refused row is compared with sacct: its job ran and ended as the record says (tier3-design).

## Files
`mk_c2dev.py` writes the queue, the launchers and the submit scripts, and `--check` compares them. The smoke's submit script carried the programs as main had them at 0faa9491bf51175779d9a0075f0901e4d2b445b4. They may change
now that C2 has ended (C2-STOP-1223), so `--check` for the smoke gives OK only on a checkout of a commit that still has them; the test of the sent files compares with that commit. The launchers are purity139's with other names and pins. `main` is generated after the smoke, from its `records.json` (d23a8c757d3798a20f97ff9b76720b1a4035bc2297836e5d3ec929c42024c79a), which its fetch printed. `ROOT` names the one folder on scratch: at most 2,500 files and 1 GiB.

**Tests:** `tests/test_c2dev.py` runs all stages at the real paths in a closed box: 16 pass. Real there: the submit scripts, the job, `smooth_dev.py`, and in the smoke both programs. Made up: the inputs. Stand-ins: Slurm, conda, LightGBM, ROOT, the number of CPUs, and in `main` the two programs.

`tests/test_exit_codes.py` (8 tests) checks `exit_codes.py`, among others on what the real `records.py` writes. 26 faults planted by hand, one at a time, were all caught.

`tests/test_records.py` (20 tests) and `tests/faults_records.py` (82 planted faults, all caught; it first runs an unchanged copy) check `records.py`. A Codex task wrote them.

## A row that ran twice on GitHub
On 23 December the rehearsal failed four times on GitHub: "row D256_c0.001_k1_s700000 ended with 1 and no result", although its product was there. In the failure whose error output was kept, both lanes had
taken the row, and the second run found the product of the first (`FileExistsError`).
- **Cause:** a lane takes a row by `mkdir`. Measured on GitHub's Ubuntu 26.04 (#2785, run 51301912551): of 1,500 pairs of calls at the same time, both succeeded 69 times with its `mkdir` (uutils 0.10.0), and never with GNU's (9.7).
- **After the test used GNU's there:** 542 rehearsed smokes in that run, no failure. Before, the same repeats had failed.
- **Ruled out:** a full `/dev/shm` (at least 6.2 GiB free in all repeats).
- **For the real jobs:** see "How a job works", point 2.

## The nine configurations
Made on 23 December at 07:14Z in one call, on a checkout of main at 9034f66a932726e7db9b5b79509c68d7129e42fb, with `smooth_dev.py`
56ee13d0f3def649ef01cfee0453daaefde0d9421a7816f7ddd6657dc7c9258c, Python 3.11.14, numpy 1.26.4 and one thread:

    bash make_configs.sh <stage0>/of_inputs_5d.npz 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f \
      <stage0>/bkg_dump.npz 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 <private folder>/prep

`C2-CONFIGS.sha256` holds their sha256; `prep.json` is 5cdbaa43471ebe8fa4dd7815d052234c63047c4c81ee845bb9bafa0d5d81849f. The one with D 64 and c 0.001 is the same file as the freeze gate's C2 configuration,
which another program made.
