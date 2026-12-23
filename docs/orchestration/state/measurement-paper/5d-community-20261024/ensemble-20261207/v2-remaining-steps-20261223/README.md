# The version 2 steps after the assembly: the programs that launch them (2026-12-23)

**Status (2026-12-23): parts 1 and 2 have run on the real files, once each, and ended with 0. Part 3 ran once and stopped at its independent check.**
The cause is found and fixed (below). Part 3 runs again, as a whole, only after a new GO from the director. All outputs are closed until the director's
V2-OPEN, and this folder holds no value of them.

| Part | Ended with | Log |
|---|---|---|
| `cresp` | converter 0, C_resp 0 | `real-part1.txt` |
| `periods` | 0 | `real-part2.txt` |
| `projection` | measure 0, **check 3**; the comparisons, their check and the figure did not run | `real-part3.txt` |

## Why part 3 stopped, and the fix

Of 193 arrays compared, 190 were within their limits, central values and covariances included. Three were over, by 1.4 to 2.4 times: `P-pz/added_share`,
`TOT/added_share` and `left_out_share`. They are shares of the events that have no true q3 or no true W: 2,801 of 32,849,103. (The director read only the names
and ratios.)

`v2_projection.py` computed them as 1 - on_grid / all, which loses digits when the share is this small. It now sums those events directly, as the checker
does. No limit and no other number changed.

The first rehearsal missed this because its event table had 74,094 rows. It was full size in the replicas only.

`added_steps.py` holds the order of the steps and their command lines. The real run (`run_added.py`) and the rehearsal (`rehearse_added.py`) both
call it, so what is rehearsed is what runs. Every step is a committed program in a closed folder (`nd-unfolding/v2_closed.py`): its own words go
to a file, and the screen gets names, exit codes, times and sha256.

| Part of `run_added.py` | Steps | It waits for |
|---|---|---|
| `cresp` | the assembly in version 1's layout, then C_resp | the director's GO |
| `periods` | the run-period block | the 5A readout, made from this C_resp |
| `projection` | measure, its independent check, the comparisons, their check, the figure | V_F, and the line "V2-PROJ FIRST NUMBER GO" on main |

The commits that `v2_closed.py` makes inside the closed folder carry the name in that program's fixed settings, not this lane's.

**The closed folder must be `/home/agent/ens-build-closed`.** The assembly's inputs file names its files by relative paths, from three folders below
`/home/agent`. `measure` reads a committed copy of it, so the copy must lie at the same depth. `mk_projection_inputs.py` refuses a copy from
which a file can't be reached at its sha256. The rehearsal uses relative paths too.

**Part 3 alone** is launched by `run_projection.py`, in a second closed folder at the same depth, `/home/agent/ens-build-closed-2`. It reads the outputs of
parts 1 and 2 at their sha256 and changes nothing there. After the figure, `compare_measures.py` compares the new `measure` with the stopped run's: only the
shares may differ, and every other array must be the same bit for bit. It prints names and PASS or FAIL, and no value.

## What was rehearsed

**The second rehearsal has the real event count:** 32,849,103 made-up events, 2,801 of them left out, with 2,000 replicas and the 205 muon bins about 5 % from
MINERvA's values. At commit 8410baf5bdbb64da9b1b4ee4f3d3b38c3263d49b every step ended with 0 (`rehearsal-events.txt`; 719 s, 5.7 GB of memory). On its events the old
formula puts all five shares over the limit, by 1.3 to 19 times; with the new one the largest is at 0.1 of it (`old_formula.py`; first lines of `closeness.txt`).

`closeness.py` then moves the 205 bins to 5, 1 and 0.1 % from MINERvA's values and adds rounding differences to one side, to see where a limit of the comparison
step would fail. Results, in units of each number's limit:

| Rounding difference between the two programs' central values | Numbers over their limit, at 5, 1 and 0.1 % |
|---|---|
| as the two programs really gave it (none: the 205 values were bit-identical) | none; the largest is 0.1 |
| 2.2e-16 relative added in every bin, random sign | none; the largest is 0.1 |
| 1e-14 | none; the largest is `M205/pull`, 0.22 |
| 1e-13 | `M205/pull`, 2.2 to 2.3, and at 0.1 % also `M205/pull_spread` |

The four numbers from matrix solves get closer to their limits as the results get closer, but stay far below them: at most 0.17 (`distance_per_bin`, at 0.1 % with
1e-13). So closeness to MINERvA's result doesn't make a limit fail; only a rounding difference near 1e-13 in the central values would.

`test_run_projection.py` tests part 3's own launch script as `test_run_added.py` does the first (`test-run-projection.txt`: pass).

**The first rehearsal:** `rehearse_added.py` ran every step at full size (2,000 replicas) at commit 2920cdf60fde55d98980eea49e147a49bcc938eb, with the real replay of version 1
inside: every step ended with 0 (`rehearsal-full.txt`; 208 s, 3.9 GB of memory). The members, truths, models and the central are made up there, so the
clone's pins of those files are edited first. The figure was drawn and looked at. Its made-up values say nothing about the real figure's scale.

`test_run_added.py` runs the real launch script through its three parts with the real makers and the real given files. Only the step programs are
replaced, by copies of the rehearsal's outputs (`test-run-added.txt`: pass). It also shows that a wrong processor setting, another assembly, a
wrong sha256, a missing GO file and a GO file without the bare line each stop it.

**Never run in any rehearsal:** the step programs on the real numbers. In particular the converter hasn't read the accepted assembly, which is closed.
V_F's block came from the real `build_block` on a made-up inflation, not from its whole chain.
<!-- absence-ok: it states what this folder's rehearsal covered, not that a result is missing -->

| File | What it is |
|---|---|
| `mk_added_inputs.py`, `mk_projection_inputs.py` | write the inputs files. They hash files and compute nothing |
| `check_projection_inputs.py`, `check_checker_inputs.py` | do the real programs accept the form of the real files? They project nothing and print no value |
| `check_added_inputs.py` | the same question for C_resp's program and the run-period program |
| `form-projection.txt`, `form-checker.txt`, `form-added.txt` | their outputs on the real files: all accepted |
| `test_run_added.py`, `test-run-added.txt` | the launch script's test and its output |
| `rehearsal-full.txt` | the first rehearsal's log (2,000 replicas, few events) |
| `rehearsal-events.txt` | the second rehearsal's log, at the real event count |
| `closeness.py`, `closeness.txt` | the test near MINERvA's values and its output, after that of `old_formula.py` |
| `old_formula.py` | the old and the new formula of the shares on the rehearsal's events, as it was run once |
| `run_projection.py`, `test_run_projection.py`, `test-run-projection.txt` | part 3 alone: the launch script, its test and the output |
| `compare_measures.py`, `test_compare_measures.py`, `test-compare-measures.txt` | compares two runs of `measure`, names only; its test (pass) |
| `real-part1.txt`, `real-part2.txt`, `real-part3.txt` | the logs of the real runs: names, exit codes, times and sha256 |
| `unpack_models.py` | unpacked the four model unfolds, at their pinned sha256 |
| `sparse.txt` | the files that the closed folder's clone holds |
