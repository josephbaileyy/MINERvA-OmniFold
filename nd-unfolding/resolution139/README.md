# What a wrong muon resolution does to the 205 muon bins

**State:** program and tests, not run, and it can't run yet: two sums are still missing (below). Simulation only.
**Rules:** `hub/loop-tests-20261224/resolution/PLAN-draft-4.md`, sha256 364f97cd4309a902634937f2db54ba59a997af48be6aeb06074149c128af9db7. review has said yes to draft 3; draft 4 adds what happens to a momentum at or below zero, as review asked; the director binds it after the release.

Each detected event's measurement error of the muon is made larger or smaller in the simulated data, and nothing else changes. No event gets more weight.

| run | momentum error | angle error |
|---|---|---|
| `nothing`, `repeat` | as it is; `repeat` with coordinates moved by at most half their last digit | as it is |
| `angle_minus`, `angle_plus` | as it is | 2% smaller, 2% larger |
| `momentum_minus`, `momentum_plus` | 0.4% smaller, 0.4% larger | as it is |
| `both_minus`, `both_plus` | 10% smaller, 10% larger | 10% smaller, 10% larger |

**`run`** first checks the changed events of all runs without training. Then it makes four unfoldings, with `nothing` among them. That one must have the bytes of Sec. 4.4's own control, or the job stops there. Then come the other four. It writes `numbers.json` only if all controls passed, and prints no number of the result.
**`read`** applies the plan's limits, once, with version 2's uncertainty from `A.npz` of the 205-bin rule. The products, `numbers.json` and `readout.json` hold results: whoever runs the job doesn't open them.

An event whose changed momentum would be zero or negative leaves the simulated data, as an event beyond the grid does. The checks count these events.

## Before a run
| still missing in the program | from |
|---|---|
| `PLAN` | the director's binding |
| `CONTROL_XSEC`, the sha256 of `xsec_flat` in Sec. 4.4's `control2` | its owner; only the sum is needed |

It needs the event file 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f and one CPU node with at least 128 CPUs. Python, numpy and LightGBM as in `features139/README.md`.
Time: about 0.6 node-hours expected, 1.25 at most.

## Tests
`python3 -B test_resolution_139.py`: 22 tests on made-up events, with a small model in place of LightGBM. The changed kinematics are compared with the plain formulas. 37 faults planted in copies of the program: 36 make a test fail. The last one changes nothing: without a change, q3 calculated again equals the stored one.
**Not tested:** the real LightGBM and the real event file.
