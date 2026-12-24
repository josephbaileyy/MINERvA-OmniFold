# C4's development runs K1: the launch (c4-dev-20261224)

**State: K1 is complete, and no network of C4 passes it: the verdict is STOP (see "The result of K1"). The director has ended C4.** estimators, 24 December. Smoke: job 63800632; `main`: job 63808121.

**`main` as it ran:** 136 of 136 rows with exit code 0, no refusal, 4.87 node-hours, with the smoke 5.08 of 12.0. The rows took 0.95 times as long as in the smoke on average and 1.15 times at most. Largest peak 10.62 GiB. Until all of this was known, nobody had read a loss or a result.

**The limit is now 12.0 node-hours, not 8.0** (the director, ruling C4-LIMIT-1224, 24 December, before the smoke). Where the text below says 8.0, 12.0 holds.
- **The smoke:** four rows, all with exit code 0, 0.21 node-hours (`k1/records-smoke.json`, as fetched). Seconds: 569 for 3 × 128, 549 for 2 × 128, 482 for 3 × 32, 427 for B0. Largest peak 10.48 GiB. torch used 32 threads without `MKL_DYNAMIC`.
- **`main`:** 3 nodes for at most 3 hours 15 minutes, 4 lanes on each, as in the smoke (the director, ruling C4-ROWS4-1224, 24 December). That is at most 9.75, or 9.96 with the smoke. A redo has what is left of the 12.0.
- **Why 4 lanes and not 8:** 4 rows of 32 threads are 128 threads on a node with 128 hardware threads. With 8, C2's own rows took 2.6 times as long as with 4 (3.4 at most), so a node got less done per hour. For torch 8 aren't measured. The memory rule below would give 8.
- **Limit and price:** the 12.0 hold for what is charged. Three times the smoke's time, the price below, comes to 14.9 with 4 lanes; that factor was made for 8 and doesn't count here.
- **Room in time:** all 136 rows can start if they take up to 1.7 times as long as in the smoke. At 2 times, 16 rows of B0 are left for a redo.
- **Memory:** 4 rows of 10.48 GiB are 41.9 GiB on a node.
- **What is sent:** nothing. The job runs the 50 files that the smoke sent, compared with `SENT.sha256` before the submit, at the start of the job and at its end.
- **If time runs out:** a row that didn't start is in `main/records.json` as not started. A product gets its name only once it is written in full, and a network's row counts only with its loss file.
- **How its files were made:** `mk_c4dev.py --private <private folder> main --records k1/records-smoke.json --nodes 3 --time 03:15:00 --lanes 4 --budget 12 --ruled "the director, C4-ROWS4-1224, 2026-12-24T05:40:51Z"`

140 pseudo-experiment runs decide which networks of C4 pass K1: 2 or 3 hidden layers of width 32, 64 or 128, and B0, 20 seeds each. The first of them is C4's first counted run.

**To be known when reading this:**
- I had read C2's K1 results before I wrote this package. The six networks and all settings were fixed before that (amendment 2, `../fix-study-20261209/FIX-STUDY-DECLARATION-AMENDMENT-2.md`).
- Epochs (20) and batch size (4096) can only be changed before the first row, and only by an amendment. The timing fit led to none.
- B0 runs again here, as clarification 8 asks: 20 rows, about 0.8 node-hours. Its runs for C2 and C3′ aren't pooled with these.

## The result of K1
`smooth_rest.py --candidate C4 select k1`, run on 24 December on the 140 results. **No network passes, so its verdict is STOP.** The director ended C4 the same day: no other setting, no second look, no K2, K3 or gate.

The criterion (s5e's C3): over the 20 pseudo-experiments, none of the 153 reported numbers has a mean residual above 3.6 standard errors, and none has |mean pull| > 0.5 together with |t| > 3.

| Network | Numbers with abs(t) > 3.6, of 153 | Largest abs(t) | Median abs(mean residual), 42 EW cells | Largest, 42 EW cells | K1 |
|---|---|---|---|---|---|
| 3 layers of 128 | 14 | 10.1 | 0.12% | 0.81% | fail |
| 3 layers of 64 | 19 | 10.8 | 0.15% | 0.88% | fail |
| 3 layers of 32 | 26 | 11.2 | 0.12% | 0.94% | fail |
| 2 layers of 128 | 14 | 9.0 | 0.07% | 0.71% | fail |
| 2 layers of 64 | 27 | 10.8 | 0.08% | 0.85% | fail |
| 2 layers of 32 | 29 | 11.6 | 0.06% | 0.88% | fail |
| B0, for comparison | 56 | 8.6 | 0.11% | 0.28% | fail; decides nothing |

- **B0 is the older refinement** (100 trees, 8 leaves), run again for comparison. It isn't today's refinement (R: 400 trees, 31 leaves), which didn't run here. B0's five numbers match `s5e/cand/dev_receipt.json`, so its committed numbers stay the reference.
- **An independent check:** `review` recomputed pass or fail for every class with its own program and agrees on all of them. It didn't know this verdict.
- **A second calculation** by `estimators` of the counts, medians and maxima gives the same values. It uses `review`'s `functionals()`, so it isn't independent of `review`'s program.
- **No coverage of C4:** in `table.json` all pulls, and with them `cov68`, `cov95` and their pooled values, are formed with B0's sigma, not with a network's own. The mean pulls serve K1's rule; the coverages decide nothing. The results index lists them as "coverage68" and "coverage95" all the same. For the same reason B0's pooled 68% value is 0.649 here and 0.613 in `s5e/cand/dev_receipt.json`, which used R's sigma.
- **The loss per epoch** was a readout and decided nothing. It is in `table.json` under each network's `loss_per_epoch` (mean, smallest and largest of the 20 runs). Nobody had read it when the verdict was made.
- **Two sums:** `k1_products_sha256sums` in `selection.json` (ebb6708e…) is that of the list with the 140 results only. `k1/SHA256SUMS.txt` (1f763917…) also lists the 120 loss files.
- **The runs:** 140 of 140 rows with a result, all with exit code 0, no refusal, no redo. Smoke and `main` used 5.08 of 12.0 node-hours.

`k1/` holds `table.json`, `selection.json`, both job records and the sha256 of the 140 results and 120 loss files (`SHA256SUMS.txt`). None holds a configuration value.
Logs: `receipts/c4-smoke-20261224`, `receipts/c4-main-20261224` and `receipts/c4-products-20261224` (branches).

## Stages
Each stage has its own launcher, form and GO, and so has each fetch.

| Stage | What | Shape | At most |
|---|---|---|---|
| `smoke` | 4 of the 140 rows: 3 × 128, 2 × 128, 3 × 32 and B0 | 1 GPU node in CPU mode, regular, 1 hour, 4 lanes | 1 node-hour |
| `main` | the other 136 | chosen after the smoke: nodes, time limit, up to 8 lanes | what the smoke leaves of 8.0 |
| `redo1` to `redo9` | only rows that time or memory cut off, unchanged | chosen then | what is left |
| `products` | brings the 140 results and the loss files home; no job | login node | 0 |

Account m3246_g. **All jobs together stay at or under 8.0 node-hours** (clarification 8). `mk_c4dev.py` refuses a job whose nodes times time limit could go above that. Another limit needs the director's ruling, which then stands in the submit script.

**The expected price is 7.6 of the 8.0 node-hours.** The timing fit (`../c4-timing-20261223/`, job 63793495) took 173 s for 3 × 128, alone on a node. The estimate prices all six networks like that one, on top of a whole B0 row of C2's smoke (364 s), at three times the time. If the largest fit takes more than about 203 s in the smoke, the same estimate is above 8.0.

## What differs from C3′'s launch
The files are those of `../c3p-dev-20261223/` with other names and numbers, and these changes:
1. **torch.** The job compares the torch folder with its pinned list, checks the versions and torch's number of threads, and writes them into `records.json`. If torch doesn't use 32 threads, it is asked again with `MKL_DYNAMIC=FALSE`; if that doesn't help, the job stops (C4-THREADS-1222). At NERSC it used 32 at once in the timing fit. Only the networks' rows see the torch folder. B0's rows run as in C2's and C3′'s jobs.
2. **A network's result is two files:** the product and its loss per epoch (`….npz.loss.json`, mode 0600). `k1/SHA256SUMS` lists both.
3. **A product without its loss file** can be left behind if a row is ended between the two. It is no result, and no further job starts while there is one. The director and tier3-design decide, before anybody reads a loss or a result. If they allow it, `mk_c4dev.py --aside` makes a redo whose submit moves the product and the unfinished loss file to `aside/<stage>/<row>/`, unread. Nothing is deleted. The row then runs again, unchanged.
4. **Classes without a smoke row** take the time of the smallest smoke row that has at least as many layers and at least the same width (clarification 8): 2 × 32 that of 3 × 32, 2 × 64 that of 2 × 128, 3 × 64 that of 3 × 128. The slowest go first.
5. **No product is opened by the job.** C3′'s read one word from each, about its overlap test. C4 has no such test. <!-- absence-ok: a scoping statement about the method; the overlap test belongs to the spline fit of C2 and C3′ -->

## Rules it follows
tier3-design's clarifications 7, 8 and 9:
- **Threads:** 32 per lane. A lane that may use fewer than 32 CPUs stops everything.
- **Lanes in `main`:** 192 GiB divided by the smoke's largest peak, at most 8. Above 48 GiB: director.
- **Price check:** three times the smoke's time for each class, summed over the rows, divided by the lanes, plus the smoke's own hours. Above 8.0: director, before `main`. The factor doesn't change after the smoke.
- **The loss per epoch is a readout.** Nobody reads it before all of K1 is complete, and it decides nothing.
- **What may be read before K1 is complete:** exit code, time, peak memory and refusal. `records.py` takes nothing else, and a run's stdout stays at NERSC unread.
- **A refusal is a result:** "Non-finite minibatch loss" or "Non-finite evaluation logits". The network is then ineligible, and the row isn't run again.
- **A smoke row cut off by time or memory** has no result. Its class then has no measured time, and `mk_c4dev.py` refuses to plan `main`. The director and tier3-design decide how to go on, from exit codes, times and memory only.
- **A row that has a product, but whose exit code isn't 0, or is missing:** its product isn't used until tier3-design and the director have seen the row's error output. `exit_codes.py` lists these rows, and the list goes into the form for `products`.
- **If `main` runs out of time,** the readout waits for the missing rows. That says nothing about C4.
- **From the smoke's first row on, no program of C4 changes.** If one has to, no row counts, and it goes to the director.

The director:
- **Configurations are private** (CONFIG-PRIVATE-1223). They were made here on 23 December with one call of `make_configs.sh`, from main at 7fe19715 with `smooth_rest.py` f59a3634… (C3P-C4-GRID-LOCAL-1223). `C4-CONFIGS.sha256` holds their sha256; `prep.json`, made with them, is `05e52bba5dff3fdf9d6bc93733004f5674bdb00b3725309abd3bf3976f36d35c`.
- **The smoke makes them again** from the staged inputs and compares them bit for bit. A difference stops the job and goes to the director. The rebuilt files never replace these.
- **After the smoke** the director gets its exit codes, times and memory, the price at factor 3, and what `main` would cost at its largest (nodes times time limit). Nobody reads a result of the smoke's rows before the director has answered.
- **The 140 results are private too,** in a folder outside every checkout with a second copy.

**C4's freeze gate** runs after a network is selected and before its first G3 or G4 row, with the selected network (tier3-design, 24 December). It has its own job and GO, and it can't change the selection.

**`main` may slow torch down more than it did C2.** Four lanes of 32 threads just fill a node's 128 hardware threads, eight need twice as many. C2's rows took 2.48 times as long that way, on average. With six lanes, in C3′'s smoke, B0's row took 713 s instead of 364 s. C4's rows aren't measured.

## How a job works
As C3′'s and C2's (`../c2-dev-20261223/README.md`, "How a job works"), except for the points above. Once all 140 rows have a result, the job writes `k1/SHA256SUMS`, which `smooth_rest.py --candidate C4 select k1` takes. The form for K2 and K3 names the full sha256 of that file. The K1 pass record has another one, of the list without the loss files.

## Tests
- **`tests/test_c4dev.py`** runs all stages at the real paths in a closed box. Real there: the submit scripts, the job, `smooth_rest.py`, and in the smoke both programs, with torch if the test's Python has it. Made up: the inputs. Stand-ins: Slurm, conda, LightGBM, ROOT, the number of CPUs, the torch folder, and in `main` the two programs.
- **`tests/test_result_sums.py`** tests `result_sums.py`, which hashed the results of C3′ and C4 again and wrote both `k1/SHA256SUMS.txt`.
- **`tests/test_ends.py`** has the rehearsals that end badly: a failed row, a lost loss file, the end of the time, another torch, a changed file. It uses the box of `test_c4dev.py`.
- **`tests/test_programs.py`** runs `test_smooth_rest.py`, `test_smooth_dev.py`, `test_smooth_select.py` and `test_smooth_c4_timing.py`, which no other check on GitHub names.
- 22 faults planted by hand in the changed parts were all caught.
- **Not shown by them:** real Slurm, and how long a row takes with others on the node.
