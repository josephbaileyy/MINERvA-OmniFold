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
| `smoke` | m1-float32, m5, m6, m7: the table step and one member per wrapper kind | debug, 0:30 | `enspilotcs_main` (held, then released), `enspilotcs_repeat` (afterany) | `ensemble-pilot-c-resmoke-20261210` |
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

## The `--gres=none` fix (after smoke 62927881, 2026-12-09)

The first smoke (M 34f11696; jobs 62927881 main, 62927882 repeat) FAILED: main hit its 30-min limit (TIMEOUT, 1823 s)
and the repeat STOPped in 28 s on the missing `main/pilot-run.json`. Its fetch (receipts/pilot-c-smoke-20261209 @
2c663f18, `pilot-c-run-20261209/fetch-smoke-20261209T205425Z/s.out`) shows why. run_pilot.py:58's step launcher,
`srun --exact -n1 -c 32 --mem 56G`, names no GRES, so every step took the job's four GPUs: sacct AllocTRES is
`gres/gpu=4` on steps .0–.4. srun then held each wave-2 step until the previous one ended ("step creation temporarily
disabled ... Requested nodes are busy" in m6.err and m7.err). The steps ran: make-table 19 s; m1-float32 782 s; m5
468 s, from 12:01:31; m6 377 s, from 12:09:19, when m5 ended; m7 cancelled after 131 s, started 12:15:36, when m6
ended. The timing study that measured the 4 × 32 packing passed `--gres=none` to each step
(`docs/orchestration/state/gpu-timing-20261023/tools/sbatch_timing_packed.sh`); its steps carry no gres and started
together. The pilot's own main job (62899491) ended in its table step: its sacct has one step, make-table, FAILED
8:0 (receipts/ensemble-pilot-rerun-20261209 @ e5b60bd8, `pilot-run-20261208/fetch-20261209T101112Z/s.out`). So
smoke 62927881 was the first job to reach a wave.

The fix, ruled by the director (2026-12-09), is generated like the rest of this package:

- `run_pilot_c.py` (from `run_pilot.py`): SRUN ends in `--gres=none`, and `launch()` raises Refused (STOP, rc 2) for a
  launcher without it. Every step, the table step included, goes through `launch()`.
- `sbatch_c.sh` (from `sbatch_pilot.sh`): RUN is `run_pilot_c.py`. The login preflights with `run_pilot_c.py`, and
  copies and binds `sbatch_c.sh`.
- `tables/smoke-lr-members.json`: the smoke's waves are {m1-float32, m7} then {m5, m6}. m7 (pvl_unfold), the one
  member with no measured time, is off the critical path. The submit keeps the pilot's `lr-members.json`.
- `gpu_free.py` → `gpu-free.txt`: no member's code uses a GPU. It is an import closure from git blobs at the wrapper
  head and at each producer commit, judged by ast. There is no GPU-capable import at module level. The lazy tensorflow
  imports (omnifold_nn_core's Keras MLP, kind "nn"), the CLI mains' `--device`/`--estimator`/`--kind` (defaults
  cpu/lgbm) and nothing else are allowed, each with its verified reason. The members call kind="lgbm" or
  device="cpu", and their stderr shows LightGBM only.
- `check_packing.py`: the post-run check on a fetch. Every scheduled attempt is a step of each pass job, and one
  wave's steps start within 5 s of one another. No numbered step holds a GPU. `packing-red-62927881.txt` is its FAIL
  on the failed smoke (wave 2 spread 845 s; gres/gpu=4 on every step). A smoke passes only if `check_packing.py` passes
  on its fetch.

**Why GPU nodes at all, if nothing uses a GPU?** (The director's question, for after the pilot; nothing is changed
here.)
- The node is used as a 128-CPU host. On a GPU node, 4 × 32 packing costs 0.028559 GPU node-h per unfold
  (gpu-timing REPORT.md:70, G2 × 4). The CPU node's 8 × 32 costs 0.018509 CPU node-h (C0).
- The allocation decides it. cov2d's smoke-window message gave "Balance: cpu 52.9, gpu 18081.4"; the GPU figure is
  the login's iris balance_node_h for m3246_g.
  The CPU allocation cannot carry the ensemble. The GPU one can.
- Whether a CPU allocation, or packing 8 × 16 on a GPU node, is cheaper is a cost question for after the pilot.

## The re-smoke's work dir (2026-12-10)

The failed smoke 62927881 created `/pscratch/sd/j/josephrb/ensemble-pilot-c-smoke-20261209` (its fetch, receipts branch
receipts/pilot-c-smoke-20261209 @ 2c663f18, lists its logs), and `login_c.sh` STOPs on an existing work dir. The re-smoke
uses `ensemble-pilot-c-smoke-20261210`. That dir is left untouched as the failed run's evidence (the director: no NERSC
`mv`). `make_pilot_c.py`'s `USED_PW` lists every work dir a pilot-c login has created, and `build()` refuses any mode
that names one, or both modes sharing one; class WorkDirs tests both, and `red-pw-at-e6ffe2ca.txt` is that class run
against the package at e6ffe2ca. The submit's `ensemble-pilot-c-20261209` was never created: no submit has run.

The re-smoke 62939309/62939311 then created `ensemble-pilot-c-smoke-20261210`; it joins `USED_PW`, and the next re-smoke
uses `ensemble-pilot-c-resmoke-20261210`.

Re-smoke 2 (62944610 main, 62944612 repeat, M 66426a73, after #1952 and #1957) PASSED: both jobs COMPLETED 0:0 in
1336/1342 s of 1800, every member rc 0 PASS in both passes, `module_origins_after` passes on all 6 wrapper records
(m7 included), C-REPEAT bit-identical across two nodes, `check_packing.py` PACKING PASS, 0.744 GPU node-h. Verdict:
receipts/pilot-c-smoke-20261209 @ ca91685d (`resmoke2-verdict-20261210.txt`); the director ruled PASS on 2026-12-10, and
`smoke-pass.txt` names that M. It created `ensemble-pilot-c-resmoke-20261210`: another smoke would first add it to
`USED_PW` and pick a new name (a change to `login_c.sh`, so a new M and a new smoke-pass).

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
    python3 -B mutants_pilot_c.py <mirror worktree> <out> [--only MU,MV,MW,MX,MY,MZ]   # the new logic only
    python3 -I -B gpu_free.py > gpu-free.txt                       # exit 0 only if every finding is allowed
    python3 -I -B check_packing.py <fetch s.out> tables/smoke-members.json tables/smoke-lr-members.json
    connect_c.sh <its sha256> <cov2d token> smoke|submit <M> [--check-only]
    connect_c.sh <its sha256> <cov2d token> fetch smoke|submit [--check-only]

## Cost (EST)

- **Smoke:** 2 jobs × 1 GPU node × 0.5 h reserved = 1.0 GPU node-h at most.
  - Measured in smoke 62927881: 47 s from job start to the table step, table 19 s, m1-float32 782 s, m5 468 s, m6
    377 s.
  - m7's task, L-5D-PV_e_closure_nuwro, ran in pv-ladder job J5 (60206336): 811 s of job wall, with 5 steps started
    together on a CPU node (`docs/orchestration/state/measurement-scoping/pv-ladder/LEDGER.tsv`; REPORT.md §8). So
    its step took at most ~811 s there. In smoke 62927881 it was cancelled after 131 s.
  - Packed, the main pass takes ≈ 66 + max(782, ≤811) + max(468, 377) ≈ 1345 s. It fits the 1800 s if m7 ≤ ~1250 s.
  - The repeat pass has no table step: ≈ 47 + 782 + 468 ≈ 1300 s.
  - The first smoke's estimate came from G2 × 4 (507–528 s) and assumed packing that the launcher did not have.
- **Submit (projection, packing fixed):** waves {m1-float32, m2, m3, m4} and {m1-float64, m5, m6, m7}, TL 1:30 = 5400 s.
  - Main pass ≈ 66 s + max(wave 1) + max(wave 2). The basis is m1-float32 782 s, m5 468 s and m6 377 s from smoke
    62927881, and m7 ≤ ~811 s from pv-ladder J5.
  - ASSUMPTION: m2–m4 (s5p_universe) and m1-float64 each take ≤ 1.5 × 782 ≈ 1200 s. Then the main pass is
    ≈ 2470 s ≈ 0.7 h, under half the limit.
    <!-- absence-ok: a projection's stated assumption about members this package has not timed; not a claim about the record -->
  - It overruns only if the two waves' slowest members together exceed ~5330 s.
  - Serialized, as the first smoke ran, the 8 attempts at ~400–1200 s each could take ~1.3–2.4 h, so the submit too
    needed this fix.
  - Reserve: the pilot's 3.0 node-h (2 jobs × 1.5 h).
  - The re-smoke times m7 on this launcher. The projection is restated from its fetch before the submit GO.
- If the smoke's members need more than 30 min, it ends in TIMEOUT. That shows the debug window is too short, not that
  the code is wrong: report it, and do not resubmit without the director.

## Evidence

- `test_pilot_c.py`: all tests OK at the fix (`read-1/DISPOSITIONS.txt` names the head). The `--gres=none` fix
  adds the classes Packing, PackingCheck and GpuFree, and points the Login tests at `sbatch_c.sh`, `run_pilot_c.py`
  and the smoke's waves.
- `mutants-gres-none.txt`: MU1–MZ2 (the fix's new logic) on a mirror. Each drops the flag, drops the guard, keeps the
  pilot's driver or job script, keeps m7 in wave 2, or disables one rule of `check_packing.py` or `gpu_free.py`.
- `wrapper-delta.txt` (`wrapper_delta_check.py OLD NEW`, the director's check after #1905/#1907/#1917 moved 7 bound
  wrapper blobs): every member's wrapper (m1-float32 via test_ensemble_data's World, m5, m6, m7 closure and data via
  the stand-in writers of nd-unfolding/tests) runs at OLD and at this branch, into the same out path. The committed
  record is OLD = 5b3316d5 (the re-smoke's M) after #1952: all 106 numeric arrays in 23 npz files bit-identical,
  only `code_sha256` changes, plus ORIGINS (below). Its first version (OLD = the first M 34f11696, before #1905/#1907/
  #1917; in git history at 6c9a81d7) found the same 106 arrays bit-identical. The meta only gains keys (`normalization`,
  `input_npz_sha256`), and `code_sha256` changes. Each side file's `product_identity_sha256` that changed is
  re-derived from its product in both trees. It changed because the NEW fixtures' stand-in products record
  `input_npz_sha256` in their meta, as the real writers do (s5p_nullexp.py:349 @4f5a613f, s5n_pseudo.py:415
  @abdc88c5, pvl_unfold.py:194 @ee299e10), and the capture now requires it. m1's fixture is unchanged, and so is
  its identity. Class WrapperDelta tests the comparison and the record; `mutants-wrapper-delta.txt`: W1-W6 killed.
- ORIGINS (`wrapper_delta_check.py --origins TREE`, also run by the full check): re-smoke 62939309/62939311 FAILED
  only on m7. Its after-run origins check (`ens_capture.py` `origins_after`) derived the producer root from the first
  producer dir, which for ens_pvl_unfold is `nd-unfolding/pv-ladder`, and refused "not its own git top level"
  (receipts/pilot-c-smoke-20261209, `resmoke-verdict-20261210.txt`). The stand-in worlds never reach that path. The
  check runs each producer_first wrapper's REAL `load_modules` on a stub producer checkout with the producer's layout
  and evaluates the wrapper's own `module_origins_after` expression, with an untracked-file control.
  `origins-red-at-5b3316d5.txt`: FAIL on ens_pvl_unfold only, at the re-smoke's M. ens-build's #1952 (explicit
  producer root, M 40cd9479) turns it green: `wrapper-delta.txt` is now OLD 5b3316d5 vs this branch, delta PASS
  (106 numeric arrays bit-identical, only code_sha256 changes) and ORIGINS PASS. Class Origins tests the verdict
  and the record; `mutants-origins.txt`: O1-O6 killed. The fix is ens-build's (the director, 2026-12-10).
- `mutants-pilot-c.txt`: MA–MT on a mirror, rerun at the fix. A mutant counts as killed only if a test other than
  the HEAD-pin test fails. MH is the pilot's own `step()` gate, and ML–MR restore each defect read 1 found.
- `red-at-291c100c.txt`: the fix's tests run against the read's head: the new STOP tests fail there.
- The red at the old tables for item 1 is `test_the_pilots_committed_tables_are_refused`; the old logins' 7 stale
  pins are above.
- `read-1/`: the read's report, command, prompt and runner, and `DISPOSITIONS.txt` (4 BLOCKING fixed; NB1 declared;
  NB2, NB3 fixed).

## Open (for the director)

- ens-build's #1905 (normalization), #1907 (identity meta field) and #1917 (ENS_DRY_RUN, unset by the job script, so
  a full run) merged after the first M. The bound wrapper files at the next M include all three (ens_capture,
  ensemble_common, ensemble_data and the four ens_* wrappers), and the re-smoke runs that code (`wrapper-delta.txt`:
  numeric outputs unchanged). Any later change to a bound file before the next M needs a merge of main and
  `make_pilot_c.py`. `Pins.test_every_inner_pin_is_the_blob_at_head` fails until then, but hosted record-checks
  does not run `test_pilot_c.py`, which is how three merges left main's login_c.sh stale. Wiring it into
  record-checks is the director's call: it would redden every PR that changes a bound file until this package is
  re-pinned.
- The debug QOS's per-user job limits for a held main plus an `afterany` repeat are not read yet, and the repeat
  needs a second eligible node (read 1 NB1). The `sacctmgr` read rides the next window on a status-only GO.
- Not here: the final same-code pilot's members (`../repilot-lr-20261209/tables/final-members.json`, m7b/m7g).
