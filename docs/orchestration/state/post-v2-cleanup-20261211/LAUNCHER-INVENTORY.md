# Launcher inventory (post-v2 cleanup, input 1)

The director's pull-forward of 2026-12-11 for tier3-design. This is read-only design: no code, no PR to main.
Inventoried at origin/main `c9ca7116622ee52d2f40a3545766e91deacb5ede`. Every cite is `file:line` at that commit.
Greps exclude ibu-coverage-*, receipts-cov2d, t2a, g2r, regrade, COV2D-* and cov2d-*.

Abbreviations: `E/` = `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/`,
`V/` = `docs/orchestration/state/v2-20261130/eavail139/`, `nd/` = `nd-unfolding/`.

## 0. Size of the problem

- 217 connect/login scripts (`*connect*.sh|py`, `*login*.sh|py`; templates, tests, mutants and receipts excluded) sit
  in 136 package directories. By last commit: 3 in October, 98 in November, 35 in December.
- §1 hand-verifies the 14 packages that are live, or that the live ones were generated from (December, NERSC jobs).
  §4 lists every directory from a grep, unverified.
- What each fix means here:
  - **gres**: every `srun` step on a `-C gpu` node carries `--gres=none`, and the driver refuses a launcher without it.
    It applies to GPU nodes only; on `-C cpu` it is N/A.
  - **input-root (a)**: every staged read of an `ensemble_data` row lies inside its declared roots. It applies only to
    callers of `nd/ensemble/ensemble_data.py`, whose guard is `allowed_roots` `:258` and `check_reads_within` `:339`.
    `nd/ensemble/ens_ll5d_b.py` has no such guard (a grep for `allowed_roots|input-root|check_reads_within` is empty).
  - **fetch (c)**: the fetch tails every `logs/*.err` by glob, so an attempt that never made its own directory is
    still read. The defective shape loops over attempt directories (`for d in "$PW/$pass"/*/`) and tails only
    `logs/$a.err` for each.
  - **rerun (b)**: `ens_ll5d_b.py rerun-check` gets the member's own one-row manifest, not the class manifest.
  - **pins**: the login writes `bound.sha256` and runs `sha256sum -c`, plus a generated-pins `--check` script.
  - **fresh+census**: the login refuses an existing output root, and the fetch prints a MANIFEST of every file.
  - **plants**: a planted-defect runner that exits nonzero if any plant survives.

## 1. Package table (hand-verified)

| # | Package | Node | gres | input-root (a) | fetch tails every err (c) | rerun row (b) | pins / bound blobs | fresh + census | plants |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `E/pilot-20261208` (superseded by pilot-c) | GPU `pilot_login.sh:125` | **NO**: `sbatch_pilot.sh:5` (no `--gres`) | **NO**: `E/pilot-c-20261209/check_input_roots.py:5` says so | **NO**: `pilot_fetch.sh:33` | N/A | `pilot_login.sh:97`; `fill_pins.py` | `pilot_login.sh:43`; `pilot_fetch.sh:38` | none |
| 2 | `E/pilot-c-20261209` (template for 7, 9) | GPU `login_c.sh:141` | YES `run_pilot_c.py:62`, refuses `:238` | YES `check_input_roots.py:1`, bound `login_c.sh:93` | **NO**: `fetch_c.sh:38` | N/A | `login_c.sh:112` | `login_c.sh:52`; `fetch_c.sh:43` | none |
| 3 | `E/repilot-lr-20261209` | GPU `repilot_login.sh:128` | **NO**: runs pilot's `run_pilot.py` (`repilot_login.sh:117`) | **NO** (same driver) | **NO**: `repilot_fetch.sh:34` | N/A | `repilot_login.sh:100` | `repilot_login.sh:45`; `repilot_fetch.sh:39` | none |
| 4 | `E/copy-20261209` | xfer QOS `copy_login.sh:116` | N/A | N/A (not ensemble_data) | YES, one job, named list `copy_fetch.sh:48` | N/A | `copy_login.sh:104`; `fill_pins.py` | `copy_login.sh:56`; `copy_fetch.sh:54` | YES: `mutants_ensemble_copy.py` (corrected 2026-12-11: this row said none) |
| 5 | `E/lateral-redump-20261209` (§8) | CPU+GPU `latredump_login.sh:115-116` | YES `run_latredump.py:77` | YES `run_latredump.py:547-555`; sweep `inputroot-fix-20261210/sweep_real_roots.py:51` | **PARTIAL**: dump glob `latredump_fetch.sh:32`; main/repeat per-dir `:40` | in-process `check_rerun` `run_latredump.py:728` (N/A) | `latredump_login.sh:101`; `fill_pins.py` | `latredump_login.sh:48`; `latredump_fetch.sh:45` | none |
| 6 | `E/ll5d-launch-20261209` | GPU `ll5d_login.sh:212` | YES `run_ll5d_launch.py:136`, refuses `:836` | N/A today (ens_ll5d_b has no guard) | YES for roots with no run record: `ll5d_fetch.sh:63-68` globs `logs/*.err` | **NO on main**: class manifest `run_ll5d_launch.py:737`; fix `proposal/ll5d-member-rerun-manifest-20261211` @40ee46f2 (open) | `ll5d_login.sh:158,167`; `fill_ll5d_pins.py` | `ll5d_login.sh:109`; `ll5d_fetch.sh:9` | none |
| 7 | `E/ll5d-pilot-part-20261210` | GPU `login_part.sh:198` | YES `run_pilot_part.py:89`, refuses `:586` | **NO on main** for `{REF}` (stage pairs only, `login_part.sh:172`); fix ec4d28f0 on `lane/ll5d-pilotpart-fix-20261211` @768c31ed (open) | **NO on main**: `fetch_part.sh:35-41`; same fix branch | **NO**: inherits row 6's `member_checks` (LR pending) | `login_part.sh:153,156,158` | `login_part.sh:55-56`; `fetch_part.sh:46` | none |
| 8 | `E/arrays-a-20261210` | GPU `login_arrays_a.sh:246` | YES `run_arrays_a.py:105`, refuses `:829` | YES `make_arrays_a_tables.py:159,177` | YES (row 6's shape) `fetch_arrays_a.sh:85` | C-REPEAT by `check_rerun` `make_arrays_a_tables.py:168`; not row 6's CLI | `login_arrays_a.sh:175`; `fill_arrays_a_pins.py` | `login_arrays_a.sh:105`; `fetch_arrays_a.sh:9` | none |
| 9 | `E/final-members-20261210` (v2 R3) | GPU `login_f.sh:164` | YES via pilot-c's driver (`login_f.sh:113` pins, `:152` runs `run_pilot_c.py`) | YES `check_input_roots_f.py:1` | **NO: LIVE GAP**, `fetch_f.sh:35-41` (row 7's pre-fix loop) | N/A | `login_f.sh:132` | `login_f.sh:63`; `fetch_f.sh:46` | `period-stage-20261210/plants_period.py:48` exit 1 |
| 10 | `E/fix-study-20261209/step4/t0-run/stage-nullsF-20261210` (T0 stager) | login | N/A | N/A | N/A (stager) | N/A | `fs4_stage_connect.sh` | — | `plants_stage_nullsF.py:37` exit 0 only if all killed |
| 11 | `nd/sbatch_fs4_t0.sh` (T0) | CPU `:3` | N/A | N/A (audit-hook roots, `fs4_t0_entry`) | no package fetch on main (cov2d runs it) | N/A | queue `sha256sum -c` `:57-58` | refuses an existing log `:68` | (T0 fix receipts, 87 mutants) |
| 12 | `nd/sbatch_fs2.sh` + `E/fix-study-20261209/step2/connect/fs2_submit.sh` | CPU `sbatch_fs2.sh:3` | N/A | N/A | end-count census `sbatch_fs2.sh:61-62` | N/A | `fs2_submit.sh:14` | `sbatch_fs2.sh:34-36`; `fs2_submit.sh:50` | none |
| 13 | `nd/sbatch_pfb_s.sh` + `nd/pfb_s_copy_launch.sh` | CPU `sbatch_pfb_s.sh:3` | N/A | N/A | N/A | N/A | captured-script sha `pfb_s_copy_launch.sh:26` | `sbatch_pfb_s.sh:189`; `pfb_s_copy_launch.sh:17` | none |
| 14 | `nd/sbatch_fs4_t1_prep_probe.sh` + `nd/fs4_p1_launch.sh` | CPU `:3` | N/A | N/A | N/A | N/A | captured-script sha `fs4_p1_launch.sh:21` | `sbatch_fs4_t1_prep_probe.sh:39`; `fs4_p1_launch.sh:14` | none |

The connect side is common to rows 1-9. Each connect script checks its own sha256 against the GO
(`connect_part.sh:61-62`, `connect_c.sh:61`, `connect_f.sh:63`, `connect_ll5d.sh:70`, `connect_arrays_a.sh:71`), the
cov2d token form (`connect_part.sh:60`) and `window.lock` (`connect_part.sh:30`). It also makes a noclobber snapshot
(`connect_part.sh:24,86-92`) and lays out the OUT directory (`connect_part.sh:21`). Rows 1-9 come from one template,
and their line numbers differ only by the size of the constants block.

**Findings to act on now (outside this design):**
- **F1:** row 9, final-members (a v2 package), still carries fetch defect (c) at `fetch_f.sh:35-41`. It is the same
  loop that row 7 fixed on its branch. Rows 2-3 carry it too, but they are spent.
- **F2:** defect (b) is open on main for rows 6 and 7, pending LR's read of the proposal branch.
- **F3:** row 6 has no input-root work only because `ens_ll5d_b.py` has no allowed-roots guard. If that module gains
  one, as `ensemble_data` did at 177549ab2, row 6 breaks the way §8 did.

## 2. Tests: real callee or fake wrapper

"Real" means the test runs the generated argv or shell through the production callee: the real `ensemble_data` root
check, the real fetch in bash, the real gate.

| # | Test file | Verdict | Evidence |
|---|---|---|---|
| 1 | `E/pilot-20261208/test_pilot.py` | FAKE | 45 fake/stub markers, from `:7` |
| 2 | `E/pilot-c-20261209/test_pilot_c.py` | FAKE wrapper; the roots check is static | `fake_bin` `:40`; `InputRoots` `:96` checks table pairs, not `ensemble_data` |
| 3 | `E/repilot-lr-20261209/test_repilot.py` | FAKE | from `:7` |
| 4 | `E/copy-20261209/test_ensemble_copy_launch.py` | FAKE | from `:7` |
| 5 | `E/lateral-redump-20261209/test_latredump.py` | FAKE world | `:8`: "fake dumper, guard and wrapper; srun replaced by nothing". The real-root sweep is a separate script, `inputroot-fix-20261210/sweep_real_roots.py`, not a test |
| 6 | `E/ll5d-launch-20261209/test_ll5d_launch.py`, `test_ll5d_scripts.py` | FAKE | `FAKE_CHECKER` `test_ll5d_launch.py:119`; no real-callee marker |
| 7 | `E/ll5d-pilot-part-20261210/test_pilot_part.py` | FAKE on main (gates faked, `:5-7`); REAL on the fix branch | ec4d28f0 adds `RealDataRoots` (real `parse_cli`/`allowed_roots`/`check_reads_within`) and `FetchTails` (the generated fetch in bash) |
| 8 | `E/arrays-a-20261210/tests/test_run_arrays_a.py`, `test_arrays_a_scripts.py` | MODEL of `ensemble_data`; no real root check | `test_run_arrays_a.py:62` models the attempt dir; 35 fakes in scripts from `:6` |
| 9 | `E/final-members-20261210/test_final_c.py` | PARTIAL REAL | runs the login's own lines in bash (`:466`); no fake markers; the fetch loop is not exercised (F1) |
| 10 | `E/.../stage-nullsF-20261210/test_stage_nullsF.py` | MIXED | 1 fake `:234`; real `:258` |
| 11 | `nd/tests/test_fs4_t0_queue_opens.py` | REAL | header `:1-25`: every row's opens go through the bound `fs4_t0_entry.audit_hook`; real `fs4_manifest` and `fs4_readout` |
| — | `V/binding2/test_connect_b2.py`, `test_sbatch_b2.py`; `V/binding3/test_sbatch_b3p.py`; `V/binding-u1/test_connect_uc.py` | MIXED (grep only) | fake from `:4` / `:2` / `:2` / `:12`; `V/binding2/realchain_b2.py` exists as a real-chain check |

**Pattern:** fake-wrapper tests prove the launcher's own logic, but they cannot see a callee's CLI or guard changing
under it (§8 on 12-10; LL5D (a) on 12-11). They also cannot see the node: gres packing, never-started attempts (c),
and the set -u probe. Only rows 7 (on its branch) and 11 run the real callee.

## 3. Proposed shape of a shared launcher library

**Truly common** (byte-identical or template-identical in rows 1-9; one implementation, one pin):

| Piece | Today, duplicated at | Library form |
|---|---|---|
| **C1 Laptop connect** | `connect_*.sh` in every row (see the note under §1) | `launchlib/connect.sh <spec>`: self-sha vs GO, token, window.lock, power/cert gates, noclobber snapshot, OUT layout, ssh hop. A package gives a spec file (scripts, modes, exit codes), not a copy |
| **C2 Login preamble** | `*_login.sh`: M 40-hex, fresh root (`login_part.sh:52-56`), deploy at M, `bound.sha256` heredoc + `sha256sum -c` (`:83,153`), held private job copy whose sha is the bound one (`:196-197`), scancel-on-STOP (`:43`) | `launchlib/login_lib.sh`, sourced; `bound.sha256` generated from the spec (the generated-pins cleanup item) |
| **C3 Step launcher** | `SRUN` + `--gres=none` refusal ×5: `run_pilot_c.py:62/238`, `run_pilot_part.py:89/586`, `run_latredump.py:77`, `run_ll5d_launch.py:136/836`, `run_arrays_a.py:105/829` | `launchlib/steps.py`: one `SRUN`, one `require_gres_none()`, a wave runner, `.err` opened `x` (`run_pilot_c.py:243`) |
| **C4 Wrapper argv + roots** | `check_input_roots.py` (pilot-c), `check_input_roots_f.py` (generated copy), `run_latredump.input_roots` `:547`, `make_arrays_a_tables.py:159` | `launchlib/roots.py`: derive `--input-root` from the row's declared reads, then judge the row with the REAL `ensemble_data.parse_cli`/`allowed_roots`/`check_reads_within` (row 7's `RealDataRoots`) |
| **C5 Fetch** | `*_fetch.sh`: sacct block, `show()`, per-pass tails, MANIFEST (`fetch_part.sh:28-46`) | `launchlib/fetch_lib.sh`: tail EVERY `logs/*.err` by glob (fixes (c) once, F1 included), then the run-record files a spec lists, then the MANIFEST with sha256 under a size cap (`ll5d_fetch.sh:74`) |
| **C6 Test kit** | each package's fakes | `launchlib/testkit.py`: (i) every generated row through the real callee's argv/root check; (ii) generated shell run in bash with a recording `srun` shim that asserts `--gres=none`; (iii) a planted never-started attempt the fetch must tail; (iv) the one production-like pre-submit probe per package from the test-environment scope |

**Approved items for the library, by piece** (added 2026-12-11; each names its ruling):

- **C2 Login preamble**
  - C2-a (eav139, director RULED 2026-12-11 08:11Z): a preflight refuses a non-empty `LD_PRELOAD`, and the env's
    `activate.d` scripts are hashed into the env sha.
  - C2-b, copy_login N1 (copy parity review, director 2026-12-11): the Slurm input-variable gate.
    `SBATCH_*`/`SALLOC_*`/`SRUN_*`/`SLURM_JOB_ID` (and verify's `SLURM_CLUSTERS`/`SLURM_CONF`/`SLURM_CONF_SERVER`)
    STOP, as `login_arrays_a.sh:94-95` and `login_verify.sh:98` do. `copy_login.sh` (ba073892, at b48ac6c1) has none.
  - C2-c, copy_login N3: the job record readback. Compare JobName/QOS/Account/NumNodes/TimeLimit, not only TimeLimit
    (`copy_login.sh:120-122`), as verify's `jobcheck` does (`login_verify.sh:260-310`). Submit held, check, then
    release, where the QOS allows it.
  - C2-d, copy_login N4: the cancel path. `timeout 20 scancel`, plus a name-based `scancel -u josephrb -n` fallback
    and a TERM/PIPE trap (`login_verify.sh:42-78`). Refuse or flag a cluster-routed `<id>;<cluster>` rather than
    strip it (`copy_login.sh:118` strips it, as arrays-a does; `login_verify.sh:318-322` refuses it).
  - Until the next copy_login revision, cov2d's start+10 sacct check compensates (director 2026-12-11).

**Must stay per-package:**
- the roster and table generators (`make_*_tables.py`) and the member semantics;
- the C-REPEAT and rerun rule: row 5 checks in process (`run_latredump.py:728`), row 6 uses the `rerun-check` CLI
  (`run_ll5d_launch.py:737`), and row 8 checks through the table (`make_arrays_a_tables.py:168`). Which manifest row
  a member gets is (b), a per-package fact;
- verdict gates (`run_ll5d_launch.py:611`), budgets and time limits, QOS and constraints (`-C gpu` vs `-C cpu` vs
  xfer);
- the input families each fence covers, the stagers' fences and plants (rows 9-10), the DESIGN/declaration text, and
  each package's planted defects;
- the T0-style CPU jobs (rows 11-14). These are single-sbatch packages with no per-attempt directories. They need
  only C1, C2, C5 and C6, not C3 or C4.

**Constraints on the design:**
1. **Version by directory** (`launchlib/v1/`, `v2/`, ...), never edit in place. A live package pins one version's
   blobs. Changing a shared blob under a reviewed caller is exactly the 12-10/11 failure class, and
   `check_login_pins` would break every live login at once.
2. **The library emits no defaults a package cannot see.** A spec names every read root and every bound file, and
   the library refuses an undeclared one, keeping the fail-closed behaviour of today's gates.
3. **Migrate no live package before v2's fetches** (Joseph 12-11). New packages adopt `v1`; rows 6-9 stay on their
   pins until they are spent.
4. **The C6 test kit comes first.** It catches the current failure class even before C1-C5 exist, and it can be
   applied to today's packages as is.

## 4. Appendix: every package directory, grep only (unverified)

The first matching `file:line` per feature in the directory's own files (receipts, logs, run-*, tables and tests
excluded). This is presence, not correctness. The test column is fake/real markers in the directory's test files.
The `nd-unfolding` and `docs/orchestration` rows are shared-code directories, covered in §1.

| Last commit | Dir | gres | input-root | err glob | rerun | pins | plant | tests |
|---|---|---|---|---|---|---|---|---|
| 2026-12-10 | `v2-20261130/eavail139/binding2` | — | — | — | — | `eavail139_b2.sbatch.template:39` | — | fake+real-marker |
| 2026-12-10 | `sentinel-trace-20261210/imd-query` | — | — | — | — | `imd_pins.py:6` | — | fake |
| 2026-12-10 | `MP/ensemble-20261207/ll5d-pilot-part-20261210` | `run_pilot_part.py:22` | `login_part.sh:18` | `fetch_part.sh:31` | `login_part.sh:94` | `fetch_part.sh:10` | — | fake+real-marker |
| 2026-12-10 | `MP/ensemble-20261207/ll5d-launch-20261209` | `check_packing.py:6` | — | `ll5d_fetch.sh:43` | `fill_ll5d_pins.py:10` | `fill_ll5d_pins.py:10` | — | fake |
| 2026-12-10 | `MP/ensemble-20261207/lateral-redump-20261209` | `check_packing.py:5` | `inputroot-fix-20261210/sweep_real_roots.py:51` | `latredump_fetch.sh:28` | — | `inputroot-fix-20261210/sweep_real_roots.py:42` | — | fake+real-marker |
| 2026-12-10 | `MP/ensemble-20261207/fix-study-20261209/step4/t0-run/stage-nullsF-20261210` | — | — | — | — | — | — | fake |
| 2026-12-10 | `MP/ensemble-20261207/final-members-20261210/period-stage-20261210` | — | — | — | — | — | `plants_period.py:2` | fake |
| 2026-12-10 | `MP/ensemble-20261207/final-members-20261210` | — | `check_input_roots_f.py:1` | `fetch_f.sh:32` | — | `fetch_f.sh:8` | `period-stage-20261210/plants_period.py:2` | fake |
| 2026-12-10 | `MP/ensemble-20261207/arrays-a-20261210` | `check_packing_arrays_a.py:6` | `make_arrays_a_tables.py:59` | `fetch_arrays_a.sh:49` | — | `fill_arrays_a_pins.py:15` | — | fake+real-marker |
| 2026-12-09 | `v2-20261130/eavail139/binding3` | — | — | — | — | `cvread/eavail139_cvread.py:53` | — | fake+real-marker |
| 2026-12-09 | `v2-20261130/eavail139/binding-u1` | — | — | — | `make_config_u1.py:373` | `eavail139_u1.sbatch.template:47` | — | fake+real-marker |
| 2026-12-09 | `MP/ensemble-20261207/repilot-lr-20261209` | — | — | `repilot_fetch.sh:25` | — | `make_final_tables.py:17` | — | fake |
| 2026-12-09 | `MP/ensemble-20261207/pilot-readout-20261209` | — | — | — | `connect_rerun.sh:5` | `pilot_rerun.sh:54` | — | fake+real-marker |
| 2026-12-09 | `MP/ensemble-20261207/pilot-c-20261209` | `check_packing.py:5` | `check_input_roots.py:1` | `fetch_c.sh:29` | — | `fetch_c.sh:8` | — | fake |
| 2026-12-09 | `MP/ensemble-20261207/fix-study-20261209/step2/connect` | — | — | — | — | `fs2_submit.sh:12` | — | no tests in dir |
| 2026-12-09 | `MP/ensemble-20261207/copy-20261209` | — | — | `copy_fetch.sh:47` | — | `copy_fetch.sh:7` | — | fake+real-marker |
| 2026-12-08 | `v2-20261130/eavail139/defratio-20261208` | — | — | — | — | `asc_defratio.py:48` | — | fake |
| 2026-12-08 | `MP/ensemble-20261207/staging-20261208/tape-removal-20261208` | — | — | — | — | — | — | fake |
| 2026-12-08 | `MP/ensemble-20261207/staging-20261208/flux-addendum-20261208` | — | — | — | — | — | — | fake |
| 2026-12-08 | `MP/ensemble-20261207/staging-20261208` | — | — | — | — | `make_stage_tables.py:10` | — | fake |
| 2026-12-08 | `MP/ensemble-20261207/pilot-20261208` | — | — | `pilot_fetch.sh:24` | — | `make_pilot_tables.py:25` | — | fake |
| 2026-12-07 | `MP/fd/fdbias-v2-20261130/amendA/a1/crep-probe` | — | — | — | — | `connect-crep-probe.sh:146` | — | no tests in dir |
| 2026-12-07 | `MP/fd/fdbias-v2-20261130/amendA/a0n` | — | — | — | — | `a0n_coverage.py:17` | `recompute_test.py:12` | fake+real-marker |
| 2026-12-05 | `MP/fd/regcov-20261205/fetch` | — | — | `connect-rcf.sh:34` | — | `connect-rcf.sh:13` | — | fake |
| 2026-12-05 | `flux-diff-20261205/fetch` | — | — | — | — | `connect.sh:7` | — | no tests in dir |
| 2026-12-04 | `MP/fd/fdbias-v2-20261130/v3e/card-read` | — | — | `connect-crd.sh:31` | — | `connect-crd.sh:11` | `step0/harness-extract.py:1` | no tests in dir |
| 2026-12-04 | `MP/fd/fdbias-v2-20261130/amendA/closure-fetch` | — | — | `connect-cnf.sh:33` | — | `cnf-remote.py:25` | — | no tests in dir |
| 2026-12-03 | `v2-20261130/eavail139/binding1` | — | — | — | — | `eavail139_b1.sbatch.template:28` | — | fake+real-marker |
| 2026-12-03 | `MP/fd/fdbias-v2-20261130/v3e/tuneid-check` | — | — | `connect-tid.sh:30` | — | `connect-tid.sh:10` | — | no tests in dir |
| 2026-12-02 | `MP/fd/fdbias-v2-20261130/v3e/card-probe` | — | — | — | — | `card-remote.sh:160` | `harness-card.sh:7` | no tests in dir |
| 2026-12-02 | `MP/fd/fdbias-v2-20261130/balance-20261202` | — | — | — | — | `connect-balance.sh:53` | — | no tests in dir |
| 2026-12-01 | `MP/fd/fdbias-v2-20261130/nuwro17/n2` | — | — | `fetch-remote-n2b.sh:21` | — | `connect-n2-fetch.sh:30` | `harness-n2c.sh:62` | no tests in dir |
| 2026-12-01 | `MP/fd/fdbias-v2-20261130/nuwro17` | — | — | `n2/fetch-remote-n2b.sh:21` | — | `connect-n1.sh:30` | `n2/harness-n2c.sh:62` | no tests in dir |
| 2026-11-30 | `nd-unfolding/rdx` | — | — | — | — | `rdx_connect.sh:21` | `rdx_mutation.py:4` | fake |
| 2026-11-30 | `MP/fd/fdbias-v2-20261130/probe-c` | — | — | — | — | `connect-cfg.sh:30` | `harness.sh:60` | no tests in dir |
| 2026-11-30 | `MP/fd/fdbias-v2-20261130/probe-b` | — | — | — | — | `connect-probe.sh:30` | — | no tests in dir |
| 2026-11-28 | `geanttw-20261124/code` | — | — | — | — | `geanttw_p3.sbatch:206` | `mutation.py:2` | fake |
| 2026-11-26 | `MP/fd/rpd-reco/p0e1-20261126` | — | — | — | — | `rpd_p0_connect.sh:99` | — | fake |
| 2026-11-26 | `MP/fd/rpd-reco/flux4-20261126` | — | — | `rpd_flux4_fetch.sh:168` | — | `rpd_flux4_connect.sh:71` | — | fake+real-marker |
| 2026-11-26 | `MP/fd/rpd-reco/d2s0e1-20261127` | — | — | — | — | `rpd_d2s0_connect.sh:11` | — | fake |
| 2026-11-26 | `2d-closeout/evw2d-20261124/launch` | — | — | `bound/evw2d_post.sh:66` | — | `bound-deposit/evw2d_deposit.sh:4` | — | no tests in dir |
| 2026-11-25 | `MP/fd/receipts-vf/p1` | — | — | — | — | — | — | fake |
| 2026-11-25 | `MP/fd/receipts-ibub/connect` | — | — | — | — | `ibub_readout_connect.sh:16` | `ibub_run_connect.sh:206` | no tests in dir |
| 2026-11-25 | `MP/fd/evw5d-20261125/launch/bound` | — | — | `evw5d_post.sh:37` | — | `evw5d_connect.sh:73` | — | no tests in dir |
| 2026-11-25 | `MP/fd/evw5d-20261125/launch` | — | — | `bound/evw5d_post.sh:37` | — | `bound/evw5d_connect.sh:73` | — | no tests in dir |
| 2026-11-25 | `2d-closeout/evw2d-20261124/launch/bound` | — | — | `evw2d_post.sh:66` | — | `evw2d_cleanup.sh:4` | — | no tests in dir |
| 2026-11-24 | `q0-study-20261124/connect` | — | — | — | — | `q0_connect.sh:273` | — | no tests in dir |
| 2026-11-24 | `MP/fd/rpd-reco/d2s0-20261124` | — | — | — | — | `rpd_d2s0_connect.sh:11` | — | fake |
| 2026-11-23 | `MP/fd/rpd-reco/p0-20261123` | — | — | — | — | `rpd_p0_connect.sh:97` | — | fake |
| 2026-11-23 | `MP/fd/rpd-reco/flux3-20261123` | — | — | `rpd_flux3_fetch.sh:142` | — | `rpd_flux3_connect.sh:70` | — | fake+real-marker |
| 2026-11-22 | `MP/fd/rpd-reco/flux2-20261122` | — | — | `rpd_flux2_fetch.sh:113` | — | `rpd_flux2_connect.sh:70` | — | fake |
| 2026-11-22 | `measurability-20261122/connect` | — | — | — | — | `msr_build_connect.sh:12` | — | no tests in dir |
| 2026-11-21 | `MP/fd/tier3-20261110/connect` | — | — | — | — | `read-checks/standin.sh:51` | `read-checks/guarded_fixture_read.py:1` | no tests in dir |
| 2026-11-21 | `MP/fd/rpd-reco/flux1-20261111` | — | — | `rpd_flux1_fetch.sh:113` | — | `archive-20261121/hpss_flux1.sh:8` | — | fake+real-marker |
| 2026-11-20 | `2d-closeout/stageF/methods/note-figfix-20261120/runs/eavailw` | — | — | — | — | — | — | no tests in dir |
| 2026-11-19 | `2d-unfolding/ibukt` | — | — | — | — | `connect.py:70` | — | fake |
| 2026-11-17 | `2d-closeout/stageF/methods/pull-sd-relabel-20261117/connect` | — | — | — | — | `connect-sd.sh:84` | — | no tests in dir |
| 2026-11-17 | `2d-closeout/stageF/methods/pull-sd-relabel-20261117` | — | — | — | — | `connect-sd.template.sh:84` | — | real-marker |
| 2026-11-16 | `MP/fd/receipts-ll5d/mumax` | — | — | — | — | — | — | fake+real-marker |
| 2026-11-14 | `MP/fd/receipts-ll5d/readout/package` | — | — | `fetch_readout.py:12` | — | `connect-readout.sh:106` | — | no tests in dir |
| 2026-11-14 | `MP/fd/receipts-ll5d/null/package` | — | — | `fetch_null.py:12` | — | `connect-null.sh:12` | — | no tests in dir |
| 2026-11-14 | `MP/fd/receipts-ll5d/bulk/rerun129/package` | — | — | `fetch_pair.py:24` | — | `connect-rerun129.sh:10` | — | no tests in dir |
| 2026-11-14 | `MP/fd/receipts-ll5d/bulk/package` | — | — | — | — | `connect-bulk.sh:90` | — | no tests in dir |
| 2026-11-12 | `MP/fd/referee-sensitivity-20261111/connect-post` | — | — | — | — | `rsn_connect_post.sh:153` | — | no tests in dir |
| 2026-11-12 | `MP/fd/referee-sensitivity-20261111/connect-j23` | — | — | — | — | `rsn_connect_j23.sh:9` | — | no tests in dir |
| 2026-11-12 | `MP/fd/referee-sensitivity-20261111/connect-j1` | — | — | — | — | `smoke_connect_j1.sh:4` | — | no tests in dir |
| 2026-11-12 | `MP/fd/receipts-ll5d/pilot-r2` | — | — | — | — | `atime-post-2.sh:5` | — | no tests in dir |
| 2026-11-12 | `MP/fd/receipts-ll5d/pilot-r1` | — | — | — | — | `atime-post-2.sh:5` | — | no tests in dir |
| 2026-11-12 | `MP/fd/receipts-ll5d/gate-2-g18` | — | — | — | — | `atime-post-2.sh:5` | — | no tests in dir |
| 2026-11-12 | `MP/fd/receipts-ll5d/gate-2-ar23` | — | — | — | — | `atime-post-2.sh:5` | — | no tests in dir |
| 2026-11-11 | `MP/fd/rpd-reco/real-mnv-check2-20261111` | — | — | — | — | — | — | no tests in dir |
| 2026-11-11 | `MP/fd/referee-sensitivity-20261111/connect1` | — | — | — | — | `rsn_connect1.sh:14` | — | no tests in dir |
| 2026-11-10 | `2d-closeout/valid-region-20261107/v-half-r/code` | — | — | — | — | — | — | no tests in dir |
| 2026-11-09 | `MP/fd/rounding-stability-20261106/ensemble/bias-variance/power/connect` | — | — | — | — | `bv96_power_read_login.sh:4` | — | no tests in dir |
| 2026-11-09 | `MP/fd/receipts-ll5d/vicheck` | — | — | — | — | `connect-vicheck.sh:54` | — | no tests in dir |
| 2026-11-09 | `MP/fd/receipts-ll5d/gate-g18` | — | — | — | — | `connect-gate.sh:60` | — | no tests in dir |
| 2026-11-09 | `MP/fd/receipts-ll5d/gate-ar23` | — | — | — | — | `connect-gate.sh:60` | — | no tests in dir |
| 2026-11-09 | `MP/fd/receipts-ll5d/calib-3` | — | — | — | — | `calibration.time:1` | — | no tests in dir |
| 2026-11-09 | `MP/fd/receipts-ll5d/calib-2` | — | — | — | — | `calibration.time:1` | — | no tests in dir |
| 2026-11-08 | `MP/fd/rpd-reco/prologue5-20261108/tools` | — | — | — | — | — | — | no tests in dir |
| 2026-11-08 | `MP/fd/rpd-reco/prologue5-20261108` | — | — | — | — | — | — | no tests in dir |
| 2026-11-08 | `MP/fd/rpd-reco/prologue4-20261108` | — | — | — | — | — | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-ll5d/ovl` | — | — | — | — | `connect-ovl.sh:12` | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-ll5d/calib-1-invalid` | — | — | — | — | `calibration.time:24` | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-1b/precheck-fd/p4` | — | — | — | — | — | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-1b/precheck-fd/p3` | — | — | `pfd_p3_post_login.sh:74` | — | `pfd_p3_login.sh:107` | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-1b/band-diag/p4` | — | — | — | — | — | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-1b/band-diag/p3` | `tools/pfd_p2_wrapper.sh:7` | — | — | — | `tools/make_bdg_p3_table.py:18` | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-1b/band-diag/p2` | `tools/bdg_p2_wrapper.sh:7` | — | — | — | `tools/make_bdg_p2_tables.py:16` | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-1b/band-diag/p1` | — | — | — | — | `bdg_p1_login.sh:11` | — | no tests in dir |
| 2026-11-08 | `MP/fd/receipts-1b/band-diag/p0` | — | — | — | — | `bdg_p0_login.sh:48` | — | no tests in dir |
| 2026-11-07 | `MP/fd/rpd-reco/pymon-fetch-20261107` | — | — | — | — | — | — | no tests in dir |
| 2026-11-07 | `MP/fd/rpd-reco/prologue3-20261108` | — | — | — | — | — | — | no tests in dir |
| 2026-11-07 | `MP/fd/receipts-1b/precheck-fd/p2` | `tools/pfd_p2_wrapper.sh:7` | — | `pfd_p2_post_login.sh:39` | — | `pfd_p2_login.sh:95` | — | no tests in dir |
| 2026-11-07 | `MP/fd/receipts-1b/precheck-fd/p1r` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/rpd-reco/timing-20261106` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/rpd-reco/real-mnv-check-20261106` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/rpd-reco/prologue2-20261107` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/rpd-reco/prologue-20261107` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/step2/units-replicas/timeout/timeout-record` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/step2/units-replicas/completion-attempt-1/rename-ledger` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/step2/stage4-delete` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/step2/read/logs-read` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/step2/read-connect-2` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/step2/read-connect` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/step2/read-2/logs-read` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-ref-c2c1/code-cluster/attempt-5` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-1b/precheck-fd/p1` | — | — | — | — | — | — | no tests in dir |
| 2026-11-06 | `MP/fd/receipts-1b/precheck-fd/p0` | — | — | — | — | `pfd_p0_login.sh:42` | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-g1/read` | — | — | — | — | `read.log:4` | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-g1/diag-gibu1` | — | — | — | — | — | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-g1/bars` | — | — | — | — | `bars.log:4` | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-g1/a1-read` | — | — | — | — | `read.log:5` | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-c2c1/step2/cells` | — | — | — | — | — | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-c2c1/preconditions` | — | — | — | — | `refc2c1_pre_login.sh:9` | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-c2c1/code-cluster/attempt-4` | — | — | — | — | — | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-c2c1/code-cluster/attempt-3` | — | — | — | — | — | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-c2c1/code-cluster/attempt-1` | — | — | — | — | — | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-c2c1/cdraw/run` | — | — | — | — | `cdraw_stage_dtn.sh:7` | — | no tests in dir |
| 2026-11-05 | `MP/fd/receipts-ref-c2c1/cdraw` | — | — | — | — | `cdraw_stage_dtn.sh:7` | — | no tests in dir |
| 2026-11-04 | `MP/fd/receipts-rpd/run/readout` | — | — | — | — | — | — | no tests in dir |
| 2026-11-04 | `MP/fd/receipts-rpd/run/mwdiag` | — | — | — | — | — | — | no tests in dir |
| 2026-11-04 | `MP/fd/receipts-rpd/run/jobB` | — | — | — | — | — | — | no tests in dir |
| 2026-11-04 | `MP/fd/receipts-rpd/run/jobA` | — | — | — | — | — | — | no tests in dir |
| 2026-11-04 | `MP/fd/receipts-rpd/run/controls` | — | — | — | — | — | — | no tests in dir |
| 2026-11-04 | `MP/fd/receipts-rpd/run` | — | — | — | — | — | — | no tests in dir |
| 2026-11-04 | `MP/fd/receipts-rpd` | — | — | — | — | — | `root_tests_login.log:90` | no tests in dir |
| 2026-11-02 | `MP/fd/receipts-1b/staged/stage1` | — | — | `connect33-post-stop.sh:17` | — | `connect32-s1-0.sh:10` | — | no tests in dir |
| 2026-11-02 | `MP/fd/receipts-1b/staged/stage0` | — | — | `connect27-post-d0.sh:9` | — | `connect25-stat.sh:21` | — | no tests in dir |
| 2026-11-01 | `MP/fd/receipts-1b/inv/i2` | — | — | `connect22-post-i2-0.sh:8` | — | `SHA256SUMS:20` | — | no tests in dir |
| 2026-11-01 | `MP/fd/receipts-1b/inv/i0` | — | — | — | — | `connect18-stat.sh:34` | — | no tests in dir |
| 2026-10-28 | `MP/fd/receipts-deposit` | — | — | — | — | `mutants.py:19` | — | no tests in dir |
| 2026-10-27 | `MP/fd/receipts-flux-boot/amendment-1` | — | — | — | — | — | — | no tests in dir |
| 2026-10-11 | `next-preparation-20261009/xr-linux/xr/tests` | — | — | — | — | — | — | fake |
