# What a wrong muon resolution does to the 205 muon bins

**State:** program and tests, not run, and it can't run yet: one sum is still missing (below). Simulation only.
**Rules:** `hub/loop-tests-20261224/resolution/PLAN-draft-5.md`, sha256 673b13afb247b2a1b2d04acd76dd967f65d00be5f25afd9b85c0b3a880ede036. review said yes to draft 4, science to its design; draft 5 holds science's changes to the reading. The director binds it.

Each detected event's measurement error of the muon is made larger or smaller in the simulated data, and nothing else changes. No event gets more weight.

| run | momentum error | angle error |
|---|---|---|
| `nothing`, `repeat` | as it is; `repeat` with coordinates moved by at most half their last digit | as it is |
| `angle_minus`, `angle_plus` | as it is | 2% smaller, 2% larger |
| `momentum_minus`, `momentum_plus` | 0.4% smaller, 0.4% larger | as it is |
| `both_minus`, `both_plus` | 10% smaller, 10% larger | 10% smaller, 10% larger |

**`run`** first checks the changed events of all runs without training. Then it makes four unfoldings, with `nothing` among them. That one must have the bytes of Sec. 4.4's own control, or the job stops there. Then come the other four. It writes `numbers.json` only if all controls passed, and prints no number of the result.
**`read`** applies the plan's limits, once, with version 2's uncertainty: `A.npz` of the 205-bin rule for the muon bins, `../larger_trees/spectra_sigma.json` for the E_avail, q3 and W bins. The products, `numbers.json` and `readout.json` hold results: whoever runs the job doesn't open them.

An event whose changed momentum would be zero or negative leaves the simulated data, as an event beyond the grid does. The checks count these events.

## Before a run
| still missing in the program | from |
|---|---|
| `PLAN` | the director's binding |

It needs the event file 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f, `control2.npz` of Sec. 4.4's run (beb14f84e1741bd64e8509a5934e3faf90874f44ac7b52122278c9dabb834388), and one CPU node with at least 128 CPUs. Python, numpy and LightGBM as in `features139/README.md`.
Time: about 0.6 node-hours expected, 1.25 at most.

## Tests
`python3 -B test_resolution_139.py`: 25 tests on made-up events, with a small model in place of LightGBM. The changed kinematics are compared with the plain formulas. 37 faults planted in copies of the program: 36 make a test fail. The last one changes nothing: without a change, q3 calculated again equals the stored one.
**Not tested:** the real LightGBM and the real event file.
