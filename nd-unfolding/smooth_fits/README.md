# Smooth fits with one best solution (candidate 10)

The method that section 1 of `RULES-candidate-10.md` (`1e17ab85…`) defines, with the five places that `blind-answer-7.md` (`33d41078…`) settles. Both lie in `docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/second-round/`. Works on arrays, for simulated data only. It authorizes no run and holds no result.

| file | what it does |
|---|---|
| `smooth_fits.py` | the knots, the 681 functions, the three fits, the loop |
| `test_smooth_fits.py` | 19 tests on made-up events: `python3 -B test_smooth_fits.py`, a few seconds |

**Who wrote it:** Codex, on 28 December 2026. bias-plan put in the answers to question 7 on 29 December. So neither may write the control that computes the fits' gradients again.

**The five places.** Only the fifth is settled by the rules' own text; 1 to 4 are the reader's choices.

| | what the program does | test |
|---|---|---|
| **1** | a percentage point is the smallest value at which the summed weight reaches the share | `test_answer_1_…` |
| **2** | undefined q3 or W is left out of the points; in a fit such an event has the functions' values at the lower end | `test_answer_2_…` |
| **3** | every single value with more than 5% of the weight of the events with a defined value is left out, found once and before rounding. "Equal" is always checked after rounding | `test_answer_3_…` (two) |
| **4** | without missed events the missed-event fit runs and its result isn't used. A fit that doesn't converge still stops the run. No weight depends on this choice | `test_answer_4_…` |
| **5** | a step may raise the loss by 10⁻¹² of its size, whatever its sign | `test_halving_margin_and_30_halving_stop` |

**Two more stops,** added on 29 December after Codex had read the merged program. The rules don't name them, and they change no result of a fit that has a solution. A fit stops with an error if one of its sides has no weight (then no finite solution exists), or if a factor comes out as zero or infinite.

**For the caller:** undefined means NaN here. The event file writes -9999 instead, so the program of the runs must convert it first.

## The first test

Section 2 of the rules, with `blind-answer-10.md` for the two extra fits. Simulated truths only. A run needs its own signed form.

| file | what it does |
|---|---|
| `sf_design.py` | the 11 runs, the two extra fits, the limits |
| `sf_probe.py` | the job: checks, knots, runs, controls. It prints only status, never a result |
| `sf_read.py` | the one reading, on a copy of the run folder |
| `sbatch_sf.sh` | the job on one node, at most two hours, no repeat |
| `test_sf_probe.py`, `test_sf_read.py` | 28 tests on made-up events, about ten seconds |

**The order:** the made-up fits first and alone, with 32 threads under the same `srun` line as every run. Then the first run, timed alone, then the rest, four at once. Each run stops before it loads anything if it may use fewer than 64 logical CPUs (32 cores), because SciPy 1.15.2 crashes when a fit asks for more threads than there are cores.

**The job** needs the run folder of the loop tests, whose test D holds the reference, and checks it first. It writes nothing there. Its runs end by 95% of the time limit; the rest is for the controls and checksums.

**The gradients:** after `DONE` the job starts `../smooth_gradient/gradient_control.py`, which loop-tests wrote independently, if enough time is left. It needs the audit files, and those stay at NERSC. If it fails or runs out of time, the job's result stands, and the control can be repeated by itself.

**The login step** calls `sf_probe.py preflight`: it checks D's products and records before anything is submitted.

**The reading** needs neither the event file nor the audit files: the job has hashed both, and `SHA256SUMS` lists the audit files. A wrong path, or a copy that lacks a file or has a changed one, refuses and writes nothing. "No result" is written only if the job itself stopped or a control failed.

**Who wrote it:** Codex, on 28 and 29 December 2026. After reading it, bias-plan changed three things. The reading asked for the inputs under the job's paths, so on any other machine it would have written "no result". One test failed beside the real modules, because its made-up file lacks the real one's column names. An event without true q3 or W is now also tested in the extra fits' cross sections.

**Not tested:** real Slurm, the real event file, D's real products, 32 threads.
