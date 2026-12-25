# Is anything lost if measured W is left out of the first fit?

Rules: `NOTE-2-w-first-fit.md` in `docs/orchestration/state/measurement-paper/5d-community-20261024/loop-tests-20261224/`, sha256 `bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579`, bound by the director on 25 December 2026. Simulated truths only. This test stands beside the four loop tests (`../loop_tests/`), whose declaration, runs and packages stay unchanged.

| file | what it does |
|---|---|
| `wf_design.py` | the sixteen runs, the six reference runs, the job's limit |
| `wf_probe.py` | one run, the queue, the controls, the time check |
| `sbatch_wf.sh` | the job script, derived from `../loop_tests/sbatch_lp.sh` |
| `wf_rules.py`, `wf_read.py` | the three outcomes, and the one read |

**A run** is `lp_probe.py`'s "today" with one change around it:
- **without W:** `prr_probe.column_mask("O4r")`, the wrapper that FD-PRR used
- **rounding repeat:** `s5p_numerics.jittered`; the loop then gets float64, because float32 would round the shifts away again
- **control run:** the same program with all five quantities

**Order of the steps,** in an empty run folder `RUN` with `fence.txt`, after `loop_first` and `loop_trees` have ended with their controls passed:
1. `wf_probe.py manifest --run-dir RUN --loop LOOP`, with `LOOP` the loop tests' run folder; then `tasks` and `preflight`
2. the job `loop_w`: it checks the two jobs' receipts and the six sums again, copies the six reference runs, makes the sixteen runs, checks the controls
3. `wf_read.py --run-dir RUN --uncertainty FILE --loop-read RESULT --out DIR`, once, and only after the one read of the loop tests, whose `result.json` is `RESULT`

**Two things that the controls don't show**
- **Control 4 is direct for one pair only.** The reference runs keep sums of the fake data's weights, not the weights. So for each run without W everything that the background fit recorded has to agree exactly, apart from its time. The weights' own digest is compared only between the run without W and the control run at GiBUU, first split. The control run equals its reference bit for bit.
- **`lp_probe.py` loads `lt_shapes.py` without checking its digest itself.** This program checks it. For the loop tests it is no gap in practice: their job refuses a checkout that isn't clean at the pinned commit, and `code.sha256` lists the file.

**Tests:** `python3 -B test_<name>.py`, one file each, on made-up events. They need neither LightGBM nor a real file.
