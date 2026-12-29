# Why the unfolding misses the added E_avail feature

**State:** program and tests, not run, and it can't run yet: three sums are still missing (below). Simulation only.
**Rules:** `hub/loop-tests-20261224/eavail-feature/PLAN-draft-2.md`, sha256 b0cec8fdca878c39186bb18b19915d8ba6e22fc17e64158441e347a338da653b. review has said yes; the director binds it after the release.

Sec. 4.4 adds an invented feature to the true E_avail, and most of it is missing in five joint cells of the result. The program changes one thing at a time and asks which change brings it back.

| run | what changes | iterations |
|---|---|---|
| `today` | nothing | 5 |
| `larger` | 400 trees with 31 leaves in all three fits | 5 |
| `more` | the number of iterations; results after 5, 10 and 20 | 20 |
| `first_step` | every detected event gets its true weight (`met_arms.py`, arm OD) | 5 |
| `all_exact` | every event gets it (arm OP) | 2 |
| `repeat` | coordinates moved by at most half their last digit | 5 |
| `ibu` | binned unfolding in the same fine bins, no training | 5, 20, 100, 1,000 |

**`run`** makes them in four lanes side by side, then checks the plan's controls. It writes `numbers.json` only if all passed, and prints no number of the result.
**`read`** applies the plan's limits, once. The products, `numbers.json` and `readout.json` hold results: whoever runs the job doesn't open them.

## Before a run
| still missing in the program | from |
|---|---|
| `PLAN` | the director's binding |
| `RECORD`, the sha256 of the `numbers.json` in Sec. 4.4's committed result | its owner; only the sum is needed |
| `CODE`, the sums of six more files | set together with the launch package |

It needs the event file 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f, that `numbers.json`, and one CPU node with at least 128 CPUs. Python, numpy and LightGBM as in `features139/README.md`.
Time: about 1.1 node-hours expected, 2.25 at most.

## Tests
`python3 -B test_eavail_feature_139.py`: 10 tests on made-up events, with a small model in place of LightGBM. They run the whole job and the read, and try each limit of the plan on both sides. 36 faults planted in copies of the program: each makes a test fail.
**Not tested:** the real LightGBM, the real event file, the memory that larger trees need.
