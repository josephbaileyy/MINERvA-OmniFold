# C3′'s development runs K1: the launch (c3p-dev-20261223)

**State: K1 is complete, and no setting of C3′ passes it: the verdict is STOP (see "The result of K1"). The director has ended C3′.** estimators, 24 December. In the code C3′ is called `C3P`.

**The limit is now 11.0 node-hours, not 6.8** (the director, ruling C3P-LIMIT-1224, 24 December). Where the text below says 6.8, 11.0 holds. It was decided from the smoke's exit codes, times and memory only; nobody had read a result then.
- **The smoke:** six rows, all with exit code 0, 0.34 node-hours (`k1/records-smoke.json`, as fetched). Seconds: 1193, 918, 936, 817, 802 from the smallest c to the largest, and 713 for B0. Largest peak 14.9 GiB.
- **Price at factor 3:** 10.99 node-hours with the smoke.
- **`main`:** 3 nodes for at most 3.5 hours, 8 lanes on each. That is at most 10.5, or 10.84 with the smoke. All 114 rows can start if they take 2.5 times as long as in the smoke; at 3.5 times, 77 can.
- **Memory:** 8 rows of 14.9 GiB are 119.2 GiB on a node. The rule allows 192.
- **How its files were made:** `mk_c3pdev.py --private <private folder> main --records k1/records-smoke.json --nodes 3 --time 03:30:00 --budget 11 --ruled "the director, C3P-LIMIT-1224, 2026-12-24T01:33:54Z"`

120 pseudo-experiment runs decide which settings of C3′ (cubic splines) pass K1: five values of c (0.01, 0.001, 0.0001, 0.00001, 0.000001) and B0, 20 seeds each. The first of them is C3′'s first counted run.

**To be known when reading this:**
- The five values come from amendment 3 (`../fix-study-20261209/FIX-STUDY-DECLARATION-AMENDMENT-3.md`). It was written after C2's K1 had been read, and because of it. I had read C2's K1 too before I wrote this package.
- No further value is added after the first row, whatever it shows.
- B0 runs again here, as clarification 8 asks: 20 rows, about 0.8 node-hours. B0's runs for C2 aren't pooled with these.
- Whether a fit that stops early shifts the result was tested for C2's fits only, not for C3′'s.

## The result of K1
`smooth_rest.py --candidate C3P select k1`, run on 24 December on the 120 results. **No setting passes, so its verdict is STOP.** The director ended C3′ the same day: no further value of c, no second look, no gate. (The form for the results names `smooth_select.py`. What was called is `smooth_rest.py`, which loads the pinned `smooth_select.py`.)

The criterion (s5e's C3): over the 20 pseudo-experiments, none of the 153 reported numbers has a mean residual above 3.6 standard errors, and none has |mean pull| > 0.5 together with |t| > 3.

| Setting | Numbers with abs(t) > 3.6, of 153 | Largest abs(t) | Median abs(mean residual), 42 EW cells | Largest, 42 EW cells | K1 |
|---|---|---|---|---|---|
| c 0.01 | 147 | 226.0 | 1.06% | 13.81% | fail |
| c 0.001 | 114 | 65.0 | 0.30% | 3.11% | fail |
| c 0.0001 | 71 | 18.0 | 0.16% | 0.55% | fail |
| c 0.00001 | 57 | 11.9 | 0.15% | 0.56% | fail |
| c 0.000001 | 41 | 10.1 | 0.10% | 0.49% | fail |
| B0, for comparison | 56 | 8.6 | 0.11% | 0.28% | fail; decides nothing |

- **B0 is the older refinement** (100 trees, 8 leaves), run again for comparison. It isn't today's refinement (R: 400 trees, 31 leaves), which didn't run here. B0's five numbers match `s5e/cand/dev_receipt.json`, so its committed numbers stay the reference.
- **An independent check:** `review` recomputed pass or fail for every class with its own program and agrees on all of them.
- **A second calculation** by `estimators` of the counts, medians and maxima gives the same values. It uses `review`'s `functionals()`, so it isn't independent of `review`'s program.
- **No coverage of C3′:** in `table.json` all pulls, and with them `cov68`, `cov95` and their pooled values, are formed with B0's sigma, not with C3′'s own. The mean pulls serve K1's rule; the coverages decide nothing. The results index lists them as "coverage68" and "coverage95" all the same. For the same reason B0's pooled 68% value is 0.649 here and 0.613 in `s5e/cand/dev_receipt.json`, which used R's sigma.
- **Not tested:** whether C3′'s fits had converged where they stopped. That was looked at for two of C2's fits and for none of C3′'s.
- **The runs:** 120 of 120 rows with a result, all with exit code 0, no refusal, no redo. Smoke and `main` (job 63797011) used 6.04 of 11.0 node-hours.

`k1/` holds `table.json`, `selection.json`, both job records and the sha256 of the 120 results (`SHA256SUMS.txt`). None holds a configuration value.
Logs: `receipts/c3p-main-20261224` and `receipts/c3p-products-20261224` (branches).

## Stages
Each stage has its own launcher, form and GO, and so has each fetch.

| Stage | What | Shape | At most |
|---|---|---|---|
| `smoke` | 6 of the 120 rows: each setting and B0 | 1 GPU node in CPU mode, regular, 2 hours, 6 lanes | 2 node-hours |
| `main` | the other 114 | chosen after the smoke: nodes, time limit, up to 8 lanes | what the smoke leaves of 6.8 |
| `redo1` to `redo9` | only rows that time or memory cut off, unchanged | chosen then | what is left |
| `products` | brings the 120 results home; no job | login node | 0 |

Account m3246_g. **All jobs together stay at or under 6.8 node-hours** (amendment 3). `mk_c3pdev.py` refuses a job whose nodes times time limit could go above that. Another limit needs the director's ruling, which then stands in the submit script.

**Why the smoke may take two hours:** a small c needs many more iterations. On made-up data it was about 50 to 60 at 0.001 and 730 to 1,005 at 0.000001. How long a row takes on the real inputs isn't known; that is what the smoke measures.

## What differs from C2's launch
The files are those of `../c2-dev-20261223/` with other names and numbers, and these changes:
1. **Every row goes through `smooth_rest.py --candidate C3P`.** It runs C2's `smooth_dev.py`, pinned by its sha256, with C3′'s settings.
2. **Each class of rows has its own last start.** C2's job started no row in the last part of the job, twice the slowest row's time. Here the times differ too much for one number. A row starts only if 3.5 times its class's time in the smoke is left, and at least four minutes; in a redo also twice the class's longest time in the stages since. A lane that finds a row too long goes on to a shorter one.
3. **Nodes and time limit of `main` are chosen after the smoke,** within the limit. `mk_c3pdev.py` refuses a job in which not all rows can start if they take 2.5 times as long as in the smoke. Then another shape is needed, or the director's ruling.

**Where 2.5 and 3.5 come from:** the recorded times of C2's rows, no results. With 8 lanes on a node, C2's 196 rows in `main` took 2.48 times as long as their class in the smoke with 4 lanes, on average; 3.40 times at most. C3′'s smoke has 6 lanes, and its slowest row will be alone on the node at the end. So its time says little about `main`.

## Rules it follows
tier3-design's clarification 7 (#2749) and amendment 3:
- **Threads:** 32 per lane. A lane that may use fewer than 32 CPUs stops everything.
- **Lanes in `main`:** 192 GiB divided by the smoke's largest peak, at most 8. Above 48 GiB: director.
- **Price check:** three times the smoke's time for each class (clarification 9), summed over the rows, divided by the lanes, plus the smoke's own hours. Above 6.8: director, before `main`. `records.py plan` computes it. C2's check took twice the time; it gave 5.16 node-hours and C2 used 7.27.
- **What may be read before K1 is complete:** exit code, time, peak memory, refusal, and which overlap test. `records.py` takes nothing else, and a run's stdout stays at NERSC unread.
- **A smoke row cut off by time or memory** has no result. The finished rows count, and it runs again unchanged with the others (clarification 7, section 3). But then its class has no measured time, and `mk_c3pdev.py` refuses to plan `main`. The director and tier3-design decide how to go on, from exit codes, times and memory only.
- **A stop at max_iter is a result.** The setting is then ineligible, and the row isn't run again.
- **A row that has a product, but whose exit code isn't 0, or is missing:** its product isn't used until tier3-design and the director have seen the row's error output. `exit_codes.py` lists these rows, and the list goes into the form for `products`.
- **From the smoke's first row on, no program of C3′ changes.** If one has to, no row counts, and it goes to the director.

The director:
- **Configurations are private** (CONFIG-PRIVATE-1223). They were made here on 23 December with one call of `make_configs.sh`, from main at 7fe19715 with `smooth_rest.py` f59a3634… (ruling C3P-C4-GRID-LOCAL-1223). `C3P-CONFIGS.sha256` holds their sha256; `prep.json`, made with them, is `aedf3a380c84d5c749113348ba158abed43f10ed8c23bb7716933c954619fd39`. The file for c = 0.001 is the one the freeze gate used, bit for bit.
- **The smoke makes them again** from the staged inputs and compares them bit for bit. A difference stops the job and goes to the director. The rebuilt files never replace these.
- **After the smoke** the director gets its exit codes, times and memory, the price at factor 3, and what `main` would cost at its largest (nodes times time limit). Nobody reads a result of the smoke's rows before the director has answered. If the price is above 6.8 node-hours, the choice is a higher limit or stopping C3′. Leaving out settings isn't possible, because the grid is bound.
- **The freeze gate** passed for C3′ on 23 December (job 63742593). It doesn't run again before the smoke; it does before C3′'s first G3 or G4 row (amendment 3, section 4).
- **The 120 results are private too,** in a folder outside every checkout with a second copy.

## How a job works
As C2's, point by point (`../c2-dev-20261223/README.md`, "How a job works"), except for the last start above. Once all 120 rows have a result, the job writes `k1/SHA256SUMS`, which `smooth_rest.py --candidate C3P select k1` takes.

## Tests
- **`tests/test_c3pdev.py`** runs all stages at the real paths in a closed box. Real there: the submit scripts, the job, `smooth_rest.py`, and in the smoke both programs. Made up: the inputs. Stand-ins: Slurm, conda, LightGBM, ROOT, the number of CPUs, and in `main` the two programs.
- **`tests/test_programs.py`** runs `test_smooth_rest.py`, `test_smooth_dev.py` and `test_smooth_select.py`, which no other check on GitHub names.
- 21 faults planted by hand in the changed parts were all caught.

## The five configurations
Made on 23 December at 19:29Z in one call, on a checkout of main at 7fe19715798015d3518fafab70e4fd6ee2db76be, with `smooth_rest.py`
f59a36347feb4c22a4266e8a772dee174c0cb588fe205854c234194dd8f2f092 and one thread:

    bash make_configs.sh <stage0>/of_inputs_5d.npz 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f \
      <stage0>/bkg_dump.npz 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 <private folder>/prep
