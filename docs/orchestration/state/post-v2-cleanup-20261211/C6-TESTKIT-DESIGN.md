# C6 testkit: design (post-v2 cleanup, input 2)

The director's pull-forward of 2026-12-11 for tier3-design. It is design only: no code, no PR to main. The director
adopted the four constraints in LAUNCHER-INVENTORY.md §3: launchlib versioned by directory, no hidden defaults, no
live migration before the v2 fetches, and C6 first. Cites are `file:line` at origin/main
`02e258e48d7224f94d821ae1f20efb40425e7d9a`. Abbreviations are as in LAUNCHER-INVENTORY.md (`E/`, `nd/`).

## 0. What C6 must catch

C6 targets the failures of 12-10/11 that every package test passed:

<!-- absence-ok: the rows describe launcher incidents of 12-10/11 (what a job did not do), not a claim that a physics result does not exist -->
| Failure | Why the tests passed | C6 piece |
|---|---|---|
| §8 run 1, ensemble_data allowed-roots stop (rc 8) | fake wrapper, so the real guard never ran | **K3** real-callee harness |
| §8 run 2 and pilot-c smoke 62927881, steps serialised (gres/gpu=4) | `srun` replaced by nothing | **K1** recording srun shim |
| LL5D (a), `{REF}` outside the roots | fake gates | **K3** |
| LL5D (b), class manifest passed to a one-member `rerun-check` | fake wrapper | **K3** (the subprocess path) |
| LL5D (c), the err of an attempt that never started was not fetched | fetch never run against such a PW | **K2** never-started plant |
| set -u probe under `env -i`; T0 staging miss | tests ran on the laptop with the setup stubbed | **K4** pre-submit probe |
| refree smoke STOP 10:42Z, NERSC login `PYTHONPATH=/opt/nersc/pymon` (register L05) | tests ran in a clean env | **K6** env snapshot (§4) |
| refree 10:42Z and LL5D re-smoke 11:19Z, login gates on committed files (register L06) | the login gate itself never ran locally | **K5** login-gate replay (§4) |

## 1. The four pieces

### K1 Recording srun shim

- **What it is:** an executable named `srun`, written into a temporary `bin/` that the test puts first on `PATH`. Each
  call appends one JSON line to `$SHIM_LOG`: argv, cwd, start and end monotonic times, and the pid.
- **Option grammar (fail closed):** the shim parses its options against the grammar the drivers use: `--exact`,
  `-n1`, `-c N`, `--mem X`, `--gres=none`, `--job-name NAME`, and, for sbatch_fs4_t0-style steps, `--nodes`,
  `--ntasks`, `--cpus-per-task`, `--cpu-bind`, `--exclusive`, `--nodelist`. An unknown option exits 97. On a
  `SHIM_GPU_NODE=1` run, a step without `--gres=none` exits 98; this is the gres rule as the node enforces it, not as
  the driver claims it.
- **Payload:** by default the shim does not run the command after `--`/the options. It sleeps `SHIM_SLEEP`, 0.5 s by
  default, then exits `SHIM_RC`. `SHIM_EXEC=1` runs the payload for tests that need the product.
- **What a test asserts from the log:**
  - every step carries the package's SRUN, compared with the driver's own constant, never a literal in the test;
  - a wave of `LANES` steps overlaps in time. The steps must be launched concurrently, which is the property 62927881
    lacked: a driver that waits on each step serially shows no overlap;
  - the number of steps equals the table's attempt count.
- **Why a shim and not a mock:** the driver builds argv and starts a real process (`run_pilot_c.py:237`
  `launch(cmd, log, srun, python, name)`, `run_ll5d_launch.py:417`). A `subprocess` mock stands in for the very
  process boundary where the defect lives, so it cannot catch it; a shim on `PATH` leaves that boundary in place.
- **What it cannot catch:** Slurm's own packing. The shim proves the request, not the grant. The grant is K4's.

### K2 Never-started-attempt plant

- **Fixture:** a local PW in which a table attempt has a `logs/<attempt>.err`, with a recognisable line, and **no**
  attempt directory. Beside it sits a normal attempt with its own directory and err.
- **Run:** the package's real fetch, in `bash -s fetch <kind>`, with only the PW case line rewritten to the
  fixture. The test asserts that the line rewrite matched exactly once, as row 7's branch test does
  (`FetchTails`, ec4d28f0).
- **Asserts:**
  - the planted line appears once in stdout;
  - the normal attempt's err is tailed exactly once, not twice;
  - the fetch exits 0;
  - no file under the fixture changed (the fetch is read-only).
- **Second plant:** an `.err` that is a symlink must be reported and not followed (`ll5d_fetch.sh:69-71` behaviour).
- **Generic form:** the fixture builder reads the attempt names from the package's committed table, never from a
  literal.

### K3 Real-callee harness

For every row a package's driver would launch, the harness calls the **real** callee's entry on the argv the driver
builds, on a local fixture:

1. **Fill.** Placeholders (`{W}`, `{REF}`, `{OUT}`, `{ROOT}`, `{TABLE}`, `{PROD}`) and the staging root go under a
   temporary dir, re-rooted the same way on both sides (row 7's `RealDataRoots.argv`). The argv is taken from the
   driver's own builder where one exists (`run_ll5d_launch.step_cmd` `:514`), and otherwise from the committed table.
2. **Route by callee:**
   - `ensemble_data.py` rows: `parse_cli` `:1193`, `cli_paths` `:249`, then `allowed_roots` `:258` (with the table
     directory added, as main does) and `check_reads_within` `:339`. The harness expects no `Stop`.
   - Wrapper rows (`ens_*.py`): the module's own `parse_writer_argv` (`ens_s5p_nullexp.py:51`,
     `ens_s5n_pseudo.py:61`, `ens_pvl_unfold.py:47`, `ens_ll5d_b.py:61`). The harness expects no `SystemExit`.
     These modules have no roots guard today (F3), so the harness also records, as a ratchet, that the module has no
     `allowed_roots`. When one appears, this test goes red and forces a K3 roots check for that callee.
   - Post-run CLIs (`rerun-check`, `verify-verdict`): the driver's own call. The harness lets the driver's
     `subprocess.run` actually run against the real wrapper on a fixture out dir, and records it with a pass-through
     spy, never a stand-in. For (b), it asserts that `rerun-check` checks exactly one product for a one-member dir
     (`n_checked == 1`, as `run_ll5d_launch.py:744` already demands).
3. **The negative twin.** Each positive case has a mutated twin that must fail in the real callee: drop one
   `--input-root`, or pass the class manifest. That proves the harness reaches the guard, the lesson of row 7's
   `test_without_ref_as_a_root_the_real_check_stops_as_the_smoke_did`.
4. **The import rule.** The callee is imported from the tree under test (`nd/ensemble/`), and the harness asserts
   that the imported file's sha256 equals the package login's SUMS pin for that path. The test then exercises the
   bytes the job will run, not merely whatever is on main.

### K4 Per-package pre-submit probe (NERSC; needs a GO)

- **What it is:** one production-like probe per package. On the NERSC login node, from the deploy at M, under the
  job's own environment, it runs the job script's preamble and K3 against the **real staged paths**: `env -i` plus
  `setup_salloc_env.sh`, with the job's `set` flags. It writes nothing outside a new `<probe-root>/`, and runs no
  wrapper payload.
- **Checks:**
  - (i) the preamble runs clean under the job's flags, which is the set -u probe;
  - (ii) every row's declared reads exist and are inside the real callee's roots, which is the T0 staging miss
    and (a) on real paths;
  - (iii) `sha256sum -c` of the login's SUMS at the deploy;
  - (iv) a 1-step `srun` with the package's SRUN on a debug GPU node prints its AllocTRES, which is the grant K1
    cannot see. This step is optional and costs at most 0.05 node-h.
- **What it is not:** a smoke. It runs no member. The existing debug passes (ll5d-launch's debug pass,
  `sbatch_ll5d.sh:31,37`) stay where they are.
- **Gating:** it is NERSC contact, so it needs a GO, cov2d's window, and a fence notice for its job name (step iv).
  It is listed here for completeness and is **not** in the minimal set below.

## 2. Placement and the "no bound file" rule

A file is **bound** for a live package if any of the following holds:

- the GO pins it: the connect script;
- the connect pins it: `SL`/`SF` (login, fetch);
- the login's SUMS heredoc lists it (`ll5d_login.sh` and `login_f.sh` blocks; 22 and 40 paths at `02e258e4`);
- a generator's `--check` regenerates it (`make_final_c.py`, `make_launch_tables.py`, `fill_*pins.py`);
- `check_login_pins.py` would cover it: any tracked `*.sh` holding an `SL_SHA=` line or a `<<'SUMS'` block.

C6 files follow these rules:

- **R1. Python only.** Make no `.sh` file. The shim is written by the test into a temporary dir at run time, so no
  tracked shim exists and `check_login_pins`' coverage rule cannot be tripped.
- **R2. A new subdirectory, `<package>/c6/`.** No generator or pins script in either package enumerates the package
  directory. A grep of both packages' non-test `*.py` for `glob(|rglob|iterdir|os.walk|ls-files|ls-tree` finds:
  - `make_final_c.py:335`, the producer tree;
  - `make_final_c.py:486,511,515`, `smoke-pass.txt` only;
  - `make_launch_tables.py:104`, `nd-unfolding/` at a commit;
  - `run_ll5d_launch.py:442,715,731`, a job out dir;
  - `run_ll5d_launch.py:562` and `fill_ll5d_pins.py:34`, see R6.

  Every bound path is exact (`check_login_pins.py:13-16`).
- **R6. Never add a file under `nd-unfolding/` or `nd-unfolding/ensemble/`.** `fill_ll5d_pins.py:34` globs
  `nd-unfolding/ensemble/*.py` into the pins, and `run_ll5d_launch.py:562` compares `nd-unfolding/*.py` on disk. A
  helper module placed there would change ll5d-launch's pins or trip its producer check. Shared C6 code waits for
  `launchlib/v1/`; until then, each package's `c6/` holds its own copy.
- **R3. The tests read the bound files and never write them.** Each C6 test opens with a guard: the sha256 of every
  file it reads equals the login's SUMS pin, and otherwise it stops. A C6 run therefore also proves that it tested
  the bound bytes.
- **R4. Local package tests are not in hosted CI** (no `.github` reference to `test_final_c`/`test_ll5d_*`). The C6
  tests run like the existing ones (`python3 -I -B c6/test_c6.py`), with a receipt under `c6/receipts/`.
  Adding them changes no CI and no ratchet.
- **R5. No LL5D seed tokens.** `test_ll5d` Seeds hard-fails on `47[5-7]xxxx` in docs.

## 3. The minimal set for the two live v2 packages

The two live v2 packages are the ACTIVE ones in `docs/orchestration/login-pins.txt:12-13`: `E/ll5d-launch-20261209`
and `E/final-members-20261210`. The copy package (`:11`) is not a member-running package.

| # | File (test-only, new) | Piece | Asserts | Expected at `02e258e4` |
|---|---|---|---|---|
| M1 | `E/final-members-20261210/c6/test_c6_fetch.py` | K2 | the planted never-started err is tailed, via `fetch_f.sh` in bash, attempt names from `tables/*.json` | **RED** (F1, `fetch_f.sh:35-41`). This is LR's red-before for the F1 fix, green after it |
| M2 | `E/final-members-20261210/c6/test_c6_roots.py` | K3 | `tables/period-members.json` mP (`ensemble_data` writer `s5p_numerics`) through the real `parse_cli`/`cli_paths`/`allowed_roots`/`check_reads_within` with `check_input_roots_f.py`'s five roots, plus its negative twin (drop the `inputs-periods` root); `tables/smoke-final.json` m5/m6/m7g through each wrapper's `parse_writer_argv`, plus the no-guard ratchet | green expected; if red, a live defect |
| M3 | `E/final-members-20261210/c6/test_c6_srun.py` | K1 | `run_pilot_c.run_waves` (`:286`) with the shim on PATH and `SHIM_GPU_NODE=1`: every step carries `run_pilot_c.SRUN` (`:62`), a wave of `LANES` (`:61`) overlaps, the step count equals the table's | green expected |
| M4 | `E/ll5d-launch-20261209/c6/test_c6_fetch.py` | K2 | `ll5d_fetch.sh` in bash: a `main/task-*` root with no run record and a planted err is tailed (`:62-68`); the symlinked err is SKIPPED (`:69-71`) | green expected |
| M5 | `E/ll5d-launch-20261209/c6/test_c6_rerun.py` | K3 | `run_ll5d_launch.member_checks` (`:729`) on a one-member fixture out dir, with the REAL `ens_ll5d_b.py rerun-check` (`:298`) run through the pass-through spy: `n_checked == 1` and rc 0; the negative twin passes the class manifest and must fail | **RED** at `02e258e4` (`:737` passes `table["rerun_manifest"]`, the class manifest). This is #2027's red-before, green after it |
| M6 | `E/ll5d-launch-20261209/c6/test_c6_srun.py` | K1 | `run_ll5d_launch` wave launch (`launch` `:417`) with the shim: every step carries `SRUN` (`:138`), the waves overlap, and the parser's refusal (`:836`) is reached by the shim-negative twin | green expected |

**Not in the minimal set:**
- K3 for ll5d-launch's roots: none exist (F3); M2's ratchet covers the day one appears.
- K4: it needs NERSC.
- Any change to `make_*`, `fill_*`, tests or mutants that are already committed.

**Order and cost:**
1. M1 and M5 first. They are the red-before receipts that the F1 fix (LR) and #2027 need, and they give those
   re-pins a real-callee test instead of a fake.
2. Then M2, M3, M4 and M6.
3. Estimate: about 4-6 lane-h to build, plus one mutant run per file (each assert gets a planted defect that must
   turn it red). Runs are laptop-local, `--jobs 1`, nice 19.

**Open items to measure before building:**
- **M5's fixture:** the smallest out dir and saved dir that the real `ens_ll5d_b rerun-check` accepts.
  `run_ll5d_launch.py:733-741` names `--remade`/`--saved`/`--manifest`/`--pins-old`/`--pins-new`/`--relocation-verdict`,
  so the fixture must satisfy all six. If it needs blinded or staged inputs, M5 shrinks to an argv-level assert on the
  manifest row, which is weaker, and says so.
- **M3 and M6 at their default LANES:** the shim's overlap assertion needs the wave runner to run on a laptop
  without the producers. Measure whether `run_waves` can be entered with the preflight satisfied by the fixture,
  without faking the gates. If it cannot, test the `launch` function alone and say that the wave logic is not
  covered.

## 4. Register rows L05, L06 and E06 (update of 2026-12-11 ~16Z)

K5 and K6 were built on 12-11 ahead of the rest of C6, as the L06 replay kit: branch
`lane/l06-replay-kit-20261211`, head `1c43d3d9` (kit code `cdbd7fb3`), under
`docs/orchestration/state/post-v2-cleanup-20261211/l06-replay/`. The kit is advisory, and the NERSC login's own gates
remain the authority. It follows R1 (Python only, stubs generated at run time) and R6 (nothing under `nd-unfolding/`).

### K5 Login-gate replay (L06)

- **What it is:** `replay_login.py` runs a package's real login, from the committed bytes at M, under `bash -x` in a
  re-rooted private world. The run uses a stub NERSC env, recording stubs, an emulated Slurm and a local mirror of
  the advertised heads.
- **Gate classes:** every `stop`/`STOP` line found by the scan gets a class in `specs/<pkg>.json`: C (committed
  bytes), S (live logic on a stub answer), L (live, answered wholesale) or N (false hit). An unclassified line or a
  changed login sha256 refuses.
- **Cases:** one positive case per mode, and one plant per gate family.
- **Receipts:** 4 live packages, ALL-CASES PASS on the laptop and the VM (latest: VM regression at `cdbd7fb3`, 42/42). The VM runs `vm_campaign.sh` and is the
  receipt host.
- **Pre-fence runs of 12-11:**
  - refree SUBMIT;
  - ll5d-part at #2051's merge (9/9);
  - copy at #2056's head (13/13, pre-merge). The binding copy run is at the merge M.
- **Requirements for launchlib logins:**
  - **R7.** A login must scan with no unclassified gate. One `stop` per command keeps the classes reviewable.
    Since `cdbd7fb3`, a multi-line quoted command (a `python -c '...'` body) is spanned back to its first line,
    which is the line xtrace reports.
  - **R8.** Every login change re-pins its spec. The re-pin remaps the gate lines by text, re-classifies the new
    lines and runs one case locally, then the VM run follows. A launchlib version directory carries its own specs.
  - **R9.** The emulated Slurm records must match what NERSC prints. Each record shape is cited to a committed OUT:
    xfer records carry `Partition=cron`, `u2:1,hpss:1` and an `AdminComment` line. A parser that is stricter than
    the emulator must be met by the emulator, never loosened to fit it.

### K6 Env snapshot (L05)

- **The snapshot:** `env-stub-nersc-login.json` holds the login env that K5 runs under. Every value is cited to a
  committed OUT, including `PYTHONPATH=/opt/nersc/pymon`. `L05-ENV-SNAPSHOT.md` lists what is known (K1-K11) and the
  unknowns (U1-U9).
- **Open:** `l05_env_dump.sh` (`bf3894a7`) was accepted into cov2d's status script after its fences and a director
  GO. Its first output closes U1-U9. A set `BASH_ENV` goes to the director first; BASH_ENV is a ruled residual.
- **Rule for packages:** a package's env gates are tested against this snapshot, never a clean env. A new variable
  seen in a NERSC OUT updates the snapshot with its cite.

### E06 (read-loop stopping rule) applied to C1-C6

- C1-C6 changes follow E06. After a defect-finding read, a scoped HIGH read is the last read for that PR.
- The kit is advisory local tooling, so a finding in it is class (ii): it goes to KNOWN_ISSUES or a follow-up and never
  blocks a launch.
- A finding in a login that the kit reveals is judged under (i) or (ii) on the login's own terms.
- A re-pin of a pinned parser is the only thing that reopens reads.

### Open

- verify-arrays' login changed on main (`88190fc9` -> `4947dca3`, the second-reader mode, #2052/#2054). Its spec
  needs a re-pin before the next verify pre-fence.
- The copy cancel path's `squeue -o '%i|%j|%T|%Z'` answer is not modelled: no positive case reaches it.
