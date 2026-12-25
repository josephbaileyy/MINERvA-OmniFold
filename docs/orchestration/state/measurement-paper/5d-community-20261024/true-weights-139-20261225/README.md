# Tier 3's test with true weights, at 139.57 MeV (truew139)

**State, 2026-12-25: the program and its tests. Nothing has run at NERSC, and this folder starts nothing.** The launch scripts come in a pull request of their own.

- **Question:** which part of the unfolding causes the loss of a true difference? Six variants replace one learned part each, some of them by the true weights. It is the test of `fd/tier3-20261110/` (135 MeV), repeated for the energy definition of version 2.
- **Rules:** `docs/orchestration/state/v2-20261130/true-weights-139-20261225/TRUE-WEIGHTS-139.md`, sha256 `8a0cdad327095a4ccf69fa505b03819e15e9d3a5ba71b1f79566b3799a5e166d`, and its clarification 1,
  `docs/orchestration/state/v2-20261130/true-weights-139-20261225/TRUE-WEIGHTS-139-CLARIFICATION-1.md`, sha256 `3b9d7bf8052f7a48e5773092d7843e7f940e58132dc4cc169b4ab60e028fe42a`. Both are on `main`. The director bound both on 2026-12-25. They keep
  sections 2 to 8 of `fd/tier3-20261110/T3-PIPELINE-TESTS-DECLARATION.md` except for a list of changes.
- **CANNOT AUTHORIZE:** a job, the opening of a product, a reading, or a change to the unfolding method.

## Files

| file | what it is |
|---|---|
| `nd-unfolding/tier3/t3p139_probe.py` | the new program: `tasks`, `run`, `compare` |
| `nd-unfolding/tier3/test_t3p139.py` | 38 tests on made-up data, about 30 seconds |
| `nd-unfolding/tier3/t3p139_mutation.py` | 40 planted faults that the tests must find |
| `tasks-truew139.tsv` (here) | the 36 unfoldings: name, job, variant, truth, split |

Tier 3's own programs, `t3p_probe.py` and `t3p_arms.py`, aren't changed. The new program calls them.

## Commands

From the top folder of the repository, with Python 3.11, numpy 1.26 and scipy:

```
nice -n 19 python3 -B nd-unfolding/tier3/test_t3p139.py
OMP_THREAD_LIMIT=4 T3P139_LIGHTGBM=1 nice -n 19 python3 -B nd-unfolding/tier3/test_t3p139.py RealLightGBM     # also needs lightgbm 4.6.0 and scikit-learn; 15 seconds. Without the limit, 32 threads: many minutes on a small, busy computer
nice -n 19 python3 -B nd-unfolding/tier3/t3p139_mutation.py --lanes 3                       # several minutes
```

## What is different from the 135 MeV test, and why

| | 135 MeV | here |
|---|---|---|
| events, background, `cv.npz` | copied once into the run folder | read where they lie, each with its pinned sha256, and without moving an access time |
| GiBUU truth | the hybrid of 135 MeV | `F-gibuu_cv-139.json`. `ratios139.read_ratio` reads it, because the 135 MeV programs refuse its format on purpose |
| tilt | a formula of the event's own variables, amplitude 0.3, on top of a base file, `null-mnvtune_v1-J.json` | the same formula and amplitude, computed from the new events. The same base file, from 135 MeV: its 243 ratios are all exactly 1, so it changes no weight (tested) |
| splits | 991000, 994001 to 994004 | 2170400 to 2170404 |
| events with true weight 0 | none; the tracer refuses them | the tracer gets 1e-4 for them, everything else keeps the 0 (clarification 1) |
| jobs | 6, 6 and 24 unfoldings | 8, 8 and 20: the first job has B0 on all five splits, so C-PAIR is complete before anything else starts |
| time limits | 2:15, 2:00, 5:45 (10 node-hours) | 2:15, 2:00, 4:00 (8.25 node-hours), by the same rule: 6,000 s for 50 iterations, 600 s for 2, at most 0.9 of the limit |
| a program that projects the running time before each start | yes | no: Slurm's limits hold the total, and the rules don't take over that section |

**That the change alters nothing is a test** (`SameAs135`): the same made-up events, ratios and splits go through the 135 MeV program and through the new one. For all six variants and both truths, every array of the products is the same, bit for bit.

## Controls that a job decides

`compare` prints one line for each file and control, with a name and an answer. For C-ZERO, the line also has a number of events. Nothing else is printed. Each control can fail; the tests show it for each.

- **C-PAIR** (first job, five files): B0 after five iterations, and its truth, are bit for bit the arrays of the joint test's half-simulation file.
- **C-X:** the truth of every variant is B0's on the same split and truth, bit for bit.
- **C-ZERO:** if the events with true weight 0 had 1e-4, no cell's true cross section would change by more than 1e-5. Counted and computed on the half of the simulation that is unfolded, the only one in which a weight is replaced. The line has the number of these events and "C-ZERO ok" or "C-ZERO above limit". The changes themselves are in the product.
- A file that is missing, cut or not the pinned one counts as "not equal" or "unreadable". No reason is printed, because a message could carry a value.
- Inside each unfolding, Tier 3's own checks run as before (C-TRACE, C-ARM) and stop it.

## The code against version 2's

Version 2's files were made at commit `1a08792570e688c0ff428a5d0c57848559b49531`. That commit doesn't have Tier 3's programs, so the test has to run from a later one. `CODE_PINS` in the program lists every file that a run uses; a test compares the list with
the files that a run really loads. Of the files that take part in an unfolding:

| file | against version 2's commit | can it change a number? | does the first job's C-PAIR catch it? |
|---|---|---|---|
| `omnifold_nn_core.py`, `s5c_unfold.py`, `s5c_pseudo.py`, `s5e_candidate.py`, `s5e_deform.py`, `s5e_trace.py`, `xsec_nd.py`, `s5p_stage1_inspect.py` | the same bytes | no | – |
| `2d-unfolding/unfold_2d_omnifold_unbinned.py` | differs. The only function used here, `refine_stay_positive`, and the ones it calls are the same. New are functions for reading ROOT files, and `main` | no | no, see below |
| `s5n_pseudo.py` | differs in `write_product`: another name for the temporary file | no | no, see below |
| `s5p_numerics.py` | differs in one import and one line in `main`, which isn't called | no | no, see below |
| `s5p_nullexp.py`, `s5p_truths.py`, `s5p_universe.py`, `writer_temp.py`, `estimator_stability_probe.py`, `estimator_stability_analyze.py`, `s1_assemble.py`, `s5p_alt_ratios.py`, `ratios139.py`, `noatime139.py`, `ratio_guard139.py`, `pvl_lib.py`, `prr_probe.py`, `t3p_probe.py`, `t3p_arms.py` | not there | they make the simulated experiment, follow the unfolding and write the file | see below |

**What C-PAIR shows here, and what it doesn't.** The five comparison files were made on 24 December at commit `a4ba72c59a2325fd1d84ead58841fd7a81b491d9`, where every file of the list has the same bytes. So C-PAIR shows that following the unfolding step by step, and everything Tier 3 adds, changes nothing up to
the fifth iteration. It can't show a difference between main and version 2's commit. That there is none in the unfolding rests on the comparison of the code above.

**Against Tier 3's own list of 16 pinned files** (`t3p_probe.CODE_PINS`), four have changed since:

- `s5c_unfold.py`: the completeness of bootstrap replicas (known issue 113). Used here, without replicas; same bytes as in version 2.
- `s5n_pseudo.py`: the same, and the temporary file's name.
- `s5c_pseudo.py`: only `run_bootstrap`, which isn't used here.
- `estimator_stability_probe.py`: only `gate`, which isn't used here.

The new list has 32 entries: these 16 files, `t3p_probe.py` and `t3p_arms.py`, and 14 further files that a run loads or reads.
