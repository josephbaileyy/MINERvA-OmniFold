# Combined re-pilot package (ibu-chi, 2026-12-09)

The ENSEMBLE pilot (`../pilot-20261208/`) failed at its table step: `ensemble_data.py` refused its own argv JSON
under the read guard (rc 8, jobs 62899491/62899492). #1913 fixed the guard (merged 2026-12-09, main 301d61e9). This
package runs the pilot's members 1–7 again, main pass and repeat pass, at one M. A debug-QOS smoke at the SAME M comes
first. It replaces the LR re-pilot package (`../repilot-lr-20261209/`) for launching.

Everything that runs on the node is the pilot's own code, unchanged: `../pilot-20261208/run_pilot.py`,
`sbatch_pilot.sh` (the real entrypoint, for the smoke too) and `pilot_refs.py`, plus limitation-resolver's member rows
`../pilot-20261208/tables/lr-members.json`. `make_pilot_c.py` generates the five files that differ from the pilot's.
Each is derived by exact substitutions whose counts it asserts:

| file | from | what differs |
|---|---|---|
| `tables/pilot-members.json` | the pilot's | the four stage `--input-root` pairs, inserted before `--producer-repo` in the table step and in m1–m4 (5 attempts); a `note` |
| `tables/smoke-members.json` | the above | the same table step and fence, with attempt m1-float32 only |
| `login_c.sh` | `pilot_login.sh` | modes `submit` and `smoke` (below); the `--input-root` check before the preflight; the squeue gate refuses any queued `enspilot*` job; the bound heredoc at this checkout; the start estimate after the release |
| `fetch_c.sh` | `pilot_fetch.sh` | `fetch submit\|smoke` selects the PW |
| `connect_c.sh` | `connect_pilot.sh` | the modes; both cert gates fail closed; the inner-pin check at M before any connect; `submit` needs a committed `smoke-pass.txt` naming the same M; the blinding scan covers `tables/` here |

| mode | roster | QOS, TL | jobs | PW under `/pscratch/sd/j/josephrb/` |
|---|---|---|---|---|
| `smoke` | m1-float32, m5, m6, m7: the table step and one member per wrapper kind | debug, 0:30 | `enspilotcs_main` (held, then released), `enspilotcs_repeat` (afterany) | `ensemble-pilot-c-smoke-20261209` |
| `submit` | m1-float32, m1-float64, m2-float32, m3-float32, m4-float32, m5, m6, m7 | regular, 1:30 | `enspilotc_main`, `enspilotc_repeat` | `ensemble-pilot-c-20261209` |

The smoke has a repeat job too. `sbatch_pilot.sh`'s main pass STOPs without `repeat.jobid` (it excludes its own node
from the repeat), and the smoke runs that script unchanged.

## The director's binding list (2026-12-09), item by item

1. **`--input-root` in the table step AND every member invocation, with a login-time refusal** (codex lane B, REPORT-11).
   - The four roots are the stage namespace: `ensemble-stage-20261208/{inputs,bank,bank_detector,inputs-flux}`.
   - `check_input_roots.py` runs in the login on the deploy's committed tables, after their digests and before the
     preflight. It refuses an ensemble_data entry unless it carries exactly those roots, in order, as separate pairs.
     It also refuses any path the entry's producer argv (inline and the committed `--argv-json` file), relocation
     targets or read-pins keys name outside them, and a relative value of any of ensemble_data's file options
     (`ensemble_data.py:234`). A command that runs ensemble_data in another spelling (`./`, `//`,
     `-m ensemble_data`) is refused, so no ensemble_data entry escapes the check (read 1 B1).
   - It refuses the failed pilot's committed table (test `test_the_pilots_committed_tables_are_refused`).
   - m5–m7 carry no `--input-root`. `ensemble_data.py:1287-1288` (inside `main`) is the only install of the ESS guard and
     the fence. The LR wrappers import `ensemble_data` only for `check_union_published` (`ens_capture.py:96`), and the
     test `test_the_lr_wrappers_install_no_read_guard` pins this. The check refuses `--input-root` on their commands.
2. **A fresh login at M, with an inner-pin == blob-at-M test** (codex lane B, REPORT-12).
   - The bound heredoc is generated at this checkout: 29 files, the pilot's `fill_pins.bound_files()` plus the two
     tables and the check.
   - `test_every_inner_pin_is_the_blob_at_head` compares each row with `git cat-file blob HEAD:<path>`.
   - `connect_c.sh` compares each row with `git cat-file blob M:<path>` in the laptop checkout BEFORE any connect.
     It refuses with exit 7 if `git cat-file -t M` is not `commit` (an annotated tag is refused) or any blob differs.
     Each blob goes to a file in the snapshot directory and is hashed by its own command, whose status is checked
     (read 1 B4). So a main merge that changes a bound file cannot reach the login.
   - At 965106d5, both old logins pin 7 stale wrapper blobs: `pilot_login.sh` 7 of 26 and `repilot_login.sh` 7 of 27
     (ens_capture, ens_ll5d_b, ens_pvl_unfold, ens_s5n_pseudo, ens_s5p_nullexp, ensemble_common, ensemble_data).
     `login_c.sh` has 0 of 29.
3. **The cert gate fails closed on "" and "abc".**
   - The pilot's `step()` ran ssh when `certleft` printed a non-number, because `[ "$lft" -lt N ]` errors and the `if`
     is then false. Its first gate already refused, because `[ x -ge N ] || refuse` takes the `||`.
   - Both gates now pass only 1–9 digits that compare as enough. `step()` passes only when that positive test
     succeeds, so a number that overflows bash's test (read 1 B3: 9223372036854775808) also stops.
   - Tests stub `certleft` to print "", "abc", "12x", "100", "9223372036854775808" and "1234567890" at step(), and
     "", "abc", "-1", "1000" and the same two at the first gate. Each refuses with exit 4 and no ssh call.
4. **The debug-QOS smoke**, whose job script is the real entrypoint, at the same M, in cov2d's rev 11 window, with the
   status check at start+10. The mode is above. cov2d runs the windows and the start+10 status check
   (`~/cov2d-ops/rev11-installed/`). It needs the job ids, the `--qos debug` need, the expected start, and the
   FENCE_OUT path and sha.
   - **Submit only after a passing smoke at the same M** (read 1 B2). `connect_c.sh … submit <M>` refuses with exit
     8 unless `smoke-pass.txt` here is tracked, unchanged, and its first line is exactly `smoke PASS M=<M>`. It is
     written and committed after the smoke's fetch is read, on the director's ruling. It is not bound in the login,
     so committing it changes no pin and no launcher sha.
5. **Shas to the director before any GO.**
6. **Power** (the director, 2026-12-09: a connect must not be refused only because Joseph is between outlets). The
   launcher takes AC, or battery at 25% or more, read from `pmset -g batt`. An unreadable source or percentage refuses
   (exit 3). `caffeinate -is` still wraps the ssh: `-i` holds off idle sleep on battery too, and `-s` applies on AC.
   A closed lid can still sleep the laptop. Test `test_power_ac_or_battery_at_25_percent`; mutants MS and MT.

## Gates before a submit

1. This package is merged. M is that merge commit, pasted from `git rev-parse`, never typed.
2. `make_pilot_c.py --check` OK and `test_pilot_c.py` OK at M. `connect_c.sh … smoke <M> --check-only` passes the
   pins and blinding gates.
3. A cov2d window for the smoke, and the director's GO for the smoke at the launcher's sha. Then the smoke's fetch,
   committed before it is read.
4. Only after a passing smoke: the committed `smoke-pass.txt` (above), a cov2d window and the director's GO for
   `submit` at the SAME M.

The login then runs the pilot's gates unchanged: no queued `enspilot*` job and no unended cov2d job; iris; lfs; an
exclusive PW; the deploy at M; the `--input-root` check; the preflight; the flux file (submit only); the refs; then the
main job HELD, the repeat `afterany`, the TimeLimits read back, and the release.

## Commands

    python3 -I -B make_pilot_c.py [--check]
    python3 -B test_pilot_c.py
    python3 -B mutants_pilot_c.py <mirror worktree> <out>            # the new logic only (the director, 2026-12-09)
    connect_c.sh <its sha256> <cov2d token> smoke|submit <M> [--check-only]
    connect_c.sh <its sha256> <cov2d token> fetch smoke|submit [--check-only]

## Cost (EST)

- **Smoke:** 2 jobs × 1 GPU node × 0.5 h reserved = 1.0 GPU node-h at most. No time is measured for this roster;
  only the main job builds the table. A packed G2 × 4 step took 507–528 s (`docs/orchestration/state/gpu-timing-20261023/REPORT.md:70`, cited by read 1), so
  two waves fit the 30 min with about 12 min for the table step and overhead.
- **Submit:** the pilot's 3.0 node-h reserved, about 0.8 expected.
- If the smoke's members need more than 30 min, it ends in TIMEOUT. That shows the debug window is too short, not that
  the code is wrong: report it, and do not resubmit without the director.

## Evidence

- `test_pilot_c.py`: all tests OK at the fix (`read-1/DISPOSITIONS.txt` names the head).
- `mutants-pilot-c.txt`: MA–MT on a mirror, rerun at the fix. A mutant counts as killed only if a test other than
  the HEAD-pin test fails. MH is the pilot's own `step()` gate, and ML–MR restore each defect read 1 found.
- `red-at-291c100c.txt`: the fix's tests run against the read's head: the new STOP tests fail there.
- The red at the old tables for item 1 is `test_the_pilots_committed_tables_are_refused`; the old logins' 7 stale
  pins are above.
- `read-1/`: the read's report, command, prompt and runner, and `DISPOSITIONS.txt` (4 BLOCKING fixed; NB1 declared;
  NB2, NB3 fixed).

## Open (for the director)

- ens-build's #1905/#1907 change `ensemble_data.py`, which is bound here. If either merges first, this branch is
  re-pinned (`make_pilot_c.py`) after a merge of main, and `test_every_inner_pin_is_the_blob_at_head` fails until it
  is. If this package merges first, M stays this merge, and the login clones exactly M.
- The debug QOS's per-user job limits for a held main plus an `afterany` repeat are not read yet, and the repeat
  needs a second eligible node (read 1 NB1). The `sacctmgr` read rides the next window on a status-only GO.
- Not here: the final same-code pilot's members (`../repilot-lr-20261209/tables/final-members.json`, m7b/m7g).
