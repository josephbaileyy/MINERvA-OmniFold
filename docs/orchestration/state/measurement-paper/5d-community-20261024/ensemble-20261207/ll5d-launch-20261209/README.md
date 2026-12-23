# ENSEMBLE (B), the ll5d_b launch package (limitation-resolver, 2026-12-09)

The `ll5d_b` class of ENSEMBLE (B) is 1,662 reruns of LL5D products (C-RERUN against their tape references) plus
A2's 3,900 new stat ids (51–2000). This directory holds the class table's generator, the job driver, its member
step, the bound plan, the job script, the login, the fetch, the laptop launcher and the tests. **It authorizes no
run.** Each set runs under its own GOs (the smoke, then the submit; see "The launch sequence").

## Files

| file | what |
|---|---|
| `make_launch_tables.py` | the class table, generated from committed files at two pinned commits (`git show`; no digest typed) |
| `tables/SHA256SUMS` | the sha256 of the generated `ll5d-launch.json`, `rerun-manifest.tsv`, `fix-files.json`, `new-inputs.json` and `new-roster.tsv` |
| `tables/new-inputs.json`, `tables/new-roster.tsv` | set `new`'s frozen `ensemble-inputs/1` (749 inputs) and `ensemble-roster/1` (3,900 rows, class `LL5D null roles`), the generator's output, committed and bound |
| `tables/fix-files.json` | the KNOWN_ISSUES 113 fix's declared files (`ensemble-fix-files/1`), derived from #2116's merge; committed and bound |
| `sparse-paths.txt` | the deploy's sparse set (non-cone patterns), for the wrapper clone and the producer worktree |
| `sparse-wrapper.txt` | every wrapper file the driver's gates open (generated with `sparse-required.txt`) |
| `sparse-required.txt`, `make_sparse_required.py` | every producer file a job opens at run time (import closure, RS4's loaded modules, the repo files they name); generated at the producer, `--check` fails on drift |
| `tables/rerun-manifest.tsv` | C-RERUN's manifest (product, saved sha256), the generator's output, committed |
| `run_ll5d_launch.py` | the job driver: passes `preflight`, `first`, `main`, `repeat`, `debug`; every gate in code |
| `ll5d_step.py` | one member step: `cv.npz` re-hashed, then, in the deploy root, exec of `fixval/ens_ll5d_cbind.py run` or `fixval/ens_ll5d_fix.py run` (nothing else) |
| `plan.json` | the bound plan: every null is an UNBOUND parameter or gate, and the driver refuses while one is null |
| `sbatch_ll5d.sh` | the job script, ONE for every pass (`debug`, `first`, `main`, `repeat`); refuses `ENS_DRY_RUN` in its environment |
| `ll5d_login.sh` | the login step: `<M> debug <set>` (the smoke) or `<M> submit <set> <receipt>` (the arrays) |
| `ll5d_refs.py` | the set's tape references (`hsi get` + Python tarfile), each by size and sha256 |
| `ll5d_fetch.sh` | read-only fetch of a PW's records, logs and manifest (no npz); for a member that is not PASS, also the first 8000 bytes of its .err |
| `connect_ll5d.sh` | the laptop launcher: one attached connect per call, modes `debug`, `submit`, `fetch` |
| `fill_ll5d_pins.py` | writes the login's BOUND block and the launcher's script pins; `--check` fails on drift |
| `test_ll5d_launch.py` | the driver's gates on its run path, the --gres=none launcher, the packing check, and the re-pin's routes, sparse refusal and validation/purge gates (86 tests) |
| `test_ll5d_scripts.py` | the job script, login (its sparse deploy included), launcher, fetch, reference fetcher and pins |
| `test_ll5d_sparse.py` | a REAL sparse checkout of HEAD and of the PRODUCER, made the login's way: every BOUND file, every `sparse-required.txt` file and every `nd-unfolding/*.py` is in it, and it stays sparse (5 tests) |
| `verify_ll5d_class.py` | the class verdict (`ensemble-ll5d-class/1`) of a production PW of set `validation` or `rerun`, read from its committed fetch: the gates `validation_pass` and `rerun_class_pass` bind it |
| `test_verify_ll5d_class.py` | a fake RS5 PW fetched by the REAL `ll5d_fetch.sh`, verified, and the verdict accepted by the REAL `validation_gate` with its purge check; each failure and refusal; a log cannot forge a record, even under the real file's sha256; each `--supplement` arm; set new's argv check (37 tests) |
| `mutants_verify.py`, `mutants-verify.txt` | mutants of the verifier, run on a copy |
| `mutants_debug.py`, `mutants-debug.txt` | mutants of the debug pass and its gates, run on a copy |
| `mutants_scripts.py`, `mutants-scripts.txt` | mutants of the shell side and the reference fetcher, run on a copy |
| `check_packing.py` | the fetch's packing check: no member step holds `gres/gpu`, and each wave's steps start within 5 s (the section below) |
| `gresfix-20261210/` | the --gres=none fix's receipts: `red-at-main.txt`, `mutants-gres-run1.txt`, `mutants-gres-run2.txt`, `gpu_free_ll5d.py` and `gpu-free-ll5d.txt` |
| `launcher-vs-repilot.diff` | the committed whole-file diff of `connect_repilot.sh` against `connect_ll5d.sh` (script pins normalized) |
| `a3-comparator/` | A3's comparator (af09d830a) against HEAD's: AST closure, committed `expected/*.diff`, a differential matrix, `DELTA.md` (the four files' sha256 at A3 and at M `8cb1cc15`, re-measured by `test_a3_comparator.Delta`; 7 tests), and `mutants_a3.py`, `mutants-a3.txt` |
| `read-codex-school-1/` | the codex-school read of the drivers, committed unread, and `DISPOSITIONS.txt` |
| `read-codex-school-2/` | the delta read (B1, B2, M4, M5; the last read), committed unread, and `DISPOSITIONS.txt` with the residuals |

## The class table is regenerated, not committed

`ll5d-launch.json` (1.7 MB) names all 5,562 member products by file name. The receipt-artifact gate
(`verify_receipt_artifacts.py`) reads each one as a bare citation of a missing file (measured: `5562 missing` with
the file staged). Per-token exemptions cannot cover that.

The generator is deterministic: two runs gave identical bytes. So only the table's sha256 is committed
(`tables/SHA256SUMS`, line 1), and the login regenerates it and refuses any other bytes:

    python3 -I make_launch_tables.py --repo <checkout> \
        --commit e77865b43cd7e83240116ea1078e79eaa4c8567a \
        --producer a4fde1d9cae498d39161dd0478de95258db36c69 --out <PW>/tables

- `--commit` is the commit at which the sources were read: the KNOWN_ISSUES 113 re-pin's `member-sets.tsv`
  (`../ll5d-repin-fixed-20261212/`), whose routes the table carries. It was #1900's merge before the re-pin.
- `--producer` is the class's deploy: M' `a4fde1d9`, #2116's merge (the KNOWN_ISSUES 113 fix). Before the re-pin it
  was `a08982da`, where the 21 writer blobs are byte-identical to the references'. At M' four producer files differ
  from the v1 references (`tables/fix-files.json`, derived from the merge), so every member the fix reaches runs
  tier3's fix validation instead of C-BIND (the director's route ruling, 2026-12-12; "Sets and routes" below).
- At those two commits it prints `{"tables": "PASS", "members": 5562, "rerun_rows": 1662, "new_rows": 3900,
  "validation": 5, "rerun": 1657, "new": 3900, ...}` with the pins pair old `5adcd576…`, new `0eff51c0…` (A3 §6).
- `tables/fix-files.json` (`ensemble-fix-files/1`: #2116's number, head and the four declared files' sha256) is
  committed and bound; the table names its sha256 and the login's regeneration must reproduce it.

`rerun-manifest.tsv` is committed: its rows name products in TSV, which the gate does not read as citations. The
table pins it (`rerun_manifest_sha256`), and the driver refuses a manifest with other bytes before any pass.

## Sets and routes (the KNOWN_ISSUES 113 re-pin; the director, 2026-12-12)

The table's sets and each member's route come from `../ll5d-repin-fixed-20261212/member-sets.tsv` (`split_sets.py`).
The driver refuses a member whose route its set does not allow (`make_launch_tables.SET_ROUTES`).

| set | members | route | step | check |
|---|---|---|---|---|
| `validation` (RS5) | 5 | 3 `validation` (one toy, stat 1, control `setA_b1`), 2 `cbind` (central at T, clipmean all) | fix: `fixval/ens_ll5d_fix.py run --fix-validation --class C --fix-files F --expect-fix-files-sha256 H` against the member's OWN v1 product; cbind: tier3's `fixval/ens_ll5d_cbind.py run --class C` (CBindMode at M', the three-file code delta) | fix: tier3's `fixval-check`; cbind: tier3's `cbind-check` |
| `rerun` | 1,657 | 1,298 `fixval` (toy 1,199, stat 99), 359 `cbind` | as above | as above |
| `new` | 3,900 | `refree` | `fixval/ens_ll5d_fix.py run --reference-free` (FixFreeMode): the frozen roster and input manifest, the array's directory census, C-SAMECODE from RS5's stat-1 fix validation; the writer argv names `--pins`/`--manifest` repo-relative and the step runs in the deploy root | the product's `pins_sha256` |

- `--class` is the member's ONE class in the 135 release manifest that `ens_capture.py` pins (`RELEASE_SHA`, checked
  by the generator): toy `LL5D toys`, stat `LL5D null roles`, control `LL5D extras`; the 361 cbind members get theirs
  the same way (354 `LL5D null roles`, 7 `LL5D extras`).
- Route cbind (the director's option A, 2026-12-12): every pass first checks that the producer worktree's HEAD is the
  table's producer commit (M'), with no tracked change, and that M'^1 is in the clone (`check_producer_commit`).
  For a set with a cbind member it then runs the deploy's own `ens_ll5d_cbind.deploy_delta` on the producer in an
  isolated child python (`check_deploy_delta`; ll5d-repin-r2 MAJOR, parity: the assume-unchanged and allowance-file
  checks too), so the launch refuses before any member on whatever every cbind member's `run` would refuse on.
- Route cbind's module is NOT a `CODE_FILES` digest (the director's ruling (B), 2026-12-12: tier3's control fix
  changes it). Instead `plan.json`'s `cbind_allow` lists the allowed `ens_ll5d_cbind.py` digests, each row with its
  PR, merge commit and read (a committed `{path, sha256}`): #2131's `cd5ff629` and tier3's control fix #2140's
  `4b5dc7a6` (merge `acb34a82`, read `cbind-control-read-1`; folded into this package by the director, 2026-12-13,
  because #2140 merged first, so RS5 runs on it). A set with a cbind member refuses unless the deploy's copy is a row
  (`cbind_gate`; the debug pass, which binds no plan, reads the deploy's committed `plan.json`). Each cbind attempt
  row records the digest re-hashed at its launch (`cbind_sha256`), and a member whose digest is not the gate's
  fails (`checks.cbind_sha256`). The verifier refuses a cbind member whose recorded digest is not a `cbind_allow`
  row of the run's plan. `cbind-check` gets the member's ONE row of `tables/rerun-manifest.tsv`, which must be
  the pinned 135 release manifest's own (each of the 1,662 rows is: content `fine-grid unfold`, same sha256), and
  credits a product only with its run's evidence in the member's own `--out` (the done chain, `.cbind-after.json`).
- `fixval-check` takes the A3 relocation verdict and checker files with their sha256 (tier3's code binds them to
  A3's), the fix files, the producer, and the two pinned inputs (`--npz`, `--bkg` with the receipted sha256).
- Set `new` (the director's set-new scope ruling, 2026-12-12: in this package, before RS5 runs, so RS5's C-SAMECODE
  code is the code set new runs). Its array's `first` step makes the directory census (`ens_capture.dir_census`
  over `--bank`, `--detector-dir`, `--prep` against the input manifest); `main` and `repeat` refuse before any member
  if that census is missing, failed, at another path or changed (D03 b). Each member cites the census, the roster,
  the input manifest and RS5's stat-1 done marker and fixval-check record, each with its sha256 (the plan's
  `validation_pass` gate names the last two). The roster's argv sha is the same in every deploy (D03 a: the writer
  argv names `--pins`/`--manifest` repo-relative; `ll5d_step.py` chdirs to the deploy root). The debug pass of set
  `new` makes its own census first and takes RS5's verdict from the deploy's committed `plan.json`.
- `repeat_time_limit` (plan.json, per set): the repeat array's own `-t`; the reservation floor is
  n_tasks × (`time_limit` + `repeat_time_limit`) + `first_time_limit` (the director, 2026-12-12).
- `validation_pass` (sets `rerun` and `new`): set `validation`'s verdict (`ensemble-ll5d-class/1`) is PASS on this
  table, producer and code, with one main and one repeat record per member, each with its path and sha256, and the
  stat-1 fix validation's done marker and fixval-check record (`fix_validation`, set `new`'s C-SAMECODE). At the
  submit's preflight, the PURGE gate re-hashes the five adopted products and the ten records, in an
  `ensemble-ll5d-validation-<UTC>` PW directly under scratch, with no symlink. Each path must be the canonical one
  in the verdict's ONE PW (`main/task-K/<member>/<product>`, `{main,repeat}/task-K/launch-run.json`, K the member's
  place in the table).
- `verify_ll5d_class.py` (the verdict) reads the fetch's verified blocks: the preflight and first records are PASS
  records of this set and TABLE; each member's checker output (`<pass>/task-K/rerun/<member>.json`) is a PASS of one
  row whose `remade_sha256` is the product the fetch's MANIFEST hashes; C-REPEAT's witness row passed, on two distinct
  jobs and nodes; every array task is `COMPLETED 0:0` in the fetch's sacct.
- A wave's member checks run up to the plan's `check_concurrency` at once (1 for RS5, whose waves hold one member;
  a rerun plan binds more only from RS5's measured checker time and MaxRSS). A check that raises is that member's
  failed check, recorded with the wave's other rows; the task then FAILs.

The reference-free options and `--dir-census` belong to `--reference-free`; the reproduction and fix-validation
parses refuse them (`ens_capture.split_run_args`). So this package passes neither.

## squeue sees hidden partitions (director-bailey D01, 2026-12-12)

`squeue` without `--all` hides jobs in hidden partitions (the cron xfer partition; fs4's read 4). The login's
occupancy gate (no ensll5d job queued) and its cancel readback (nothing left after scancel) both pass `--all`;
the test's fake `squeue` lists a hidden-partition job only under `--all`, and both must trip on it (mutants
L-squeue-gate-no-all, L-cancel-readback-no-all). The `squeue -j <ids> --start` lines only report a start
estimate and gate nothing.

Recorded, NOT edited (frozen): `../ll5d-pilot-part-20261210/login_part.sh:59`, the RS4 pilot part's enspilot*
occupancy gate, has `squeue --me` without `--all`. Owner ens-build; recorded 2026-12-12. The pilot part has run
(RS4) and does not launch again; a relaunch would first take `--all`.

## The sparse deploy (the director, 2026-12-12, (d))

The login clones with `--filter=blob:none --no-checkout` (no `--depth`), and sets the sparse set (non-cone):
`sparse-paths.txt`'s patterns plus every line of `sparse-required.txt` and of `sparse-wrapper.txt` as an exact path.
Then it checks out M. The producer worktree is added with `--no-checkout`, takes the same set, and is reset to
PRODUCER. All three lists are BOUND; the login refuses if the set it used is not theirs. `test_ll5d_sparse.py` makes
both checkouts, runs the driver's own `check_sources` and `check_sparse` on them, and counts them.

- `sparse-required.txt` is the static import closure of `ll5d_b.py` and the fix's modules over the producer's import
  roots, every module re-smoke 4 loaded (its run record's `module_origins`), and every tracked repo path those
  loaded modules name in a string literal (145 files at M').
- `sparse-wrapper.txt` is every file the driver's gates open from the WRAPPER: the launch table's 17 sources
  (`check_sources`), its rerun manifest and fix files, the world's pins and manifest, and every `{path, sha256}`
  `plan.json` binds, and set `new`'s two frozen tables (25 files). The HIGH read ll5d-repin-r1 found 18 of them outside the first sparse set (BLOCKER):
  RS5 would have stopped at its first pass. Several exist only at the deploy commit, so they are checked in the
  wrapper. A `plan.json` that binds a new file (the RS5 verdict) must regenerate it (`--check` fails until then).
- Every pass (`gates()`) refuses at its start if any `sparse-required.txt` file is not a regular file in the producer
  worktree, or any `sparse-wrapper.txt` file in the wrapper (`check_sparse`), so a missing file stops the pass before
  any member, never late inside one.
- Known limit (the same read, MAJOR): the producer list is a static closure plus RS4's observed imports. A lazy import
  or a runtime-assembled path on a role RS4 never ran can still be missed; the debug smoke runs every route's real
  entrypoint before any production submit.

## The debug pass

Joseph's rule via the director (2026-12-09): before a production submit, run the job's actual entrypoint with its
real argv on real inputs, and record rc 0 in a receipt.
- The director approved the "first-unfold stop". On ens-build's trace it moved to the FIRST ESTIMATOR STEP, because
  every path fits a negative-weight refinement before its unfold.
- `--pass debug` runs only in a debug PW: a directory named `ensemble-debug-*` that holds `ENS-DEBUG-PW.json`
  (`ensemble-debug-pw/1`).
- It runs the first member of each role of the set through the same `step_cmd` as `main`, with `ENS_DRY_RUN=1`. The
  wrapper runs everything up to the first estimator step for real, then stops.
- A member passes only if all three hold:
  - rc is 0;
  - its stdout holds exactly one `DRY-RUN` line, `DRY-RUN PASS reached-estimator writer=ll5d_b role=<role>
    product=<product> step=<measured_side|refine|unfold|omnifold_loop>`;
  - its out directory holds no file.
- The receipt is `debug/debug-run.json` (`ensemble-ll5d-debug/1`).
- The director's conditions, each tested and mutant-checked:
  1. Production never sees it. Every other pass refuses `ENS_DRY_RUN` in its environment (any value) and refuses a
     debug PW.
  2. The stop's code is in the wrappers, which are in C-SAMECODE (ens-build's PR).
  3. The submit GO names a committed receipt (the director's wording, 2026-12-09). Every production pass takes it
     as `--debug-receipt <debug PW>/debug/debug-run.json:<sha256>`. It must be a PASS of THIS set on THIS table,
     producer commit, code digests and deploy merge commit, covering every role. The driver refuses a path that is
     not, after symlinks, `debug/debug-run.json` of a debug PW, and a file that does not re-hash to the sha.
- **The deploy merge commit:** every record carries `deploy_commit`, the wrapper checkout's HEAD, and `deploy_head`
  refuses a checkout with a tracked change. The gate requires the receipt's commit to equal the submit's. This is
  the declaration's "at the SAME merge commit as the submit" (revision 4.6, §6).
- **Why the receipt is an argument, not a plan field.** The plan is fixed at the merge commit M, and the smoke
  must run at that same M (§6). So its receipt cannot be committed into M. It is committed afterward, on main, and
  the submit GO names its sha. The director ruled this on 2026-12-09, and the plan has no `debug_run` gate:
  `check_plan` refuses a plan whose gates are not exactly `ll5d_pilot_part`, `a3_binding`, `a2_binding`,
  `rerun_class_pass` and (the re-pin, RS5) `validation_pass`.
- Mutants: all killed after a passing baseline, each by the test meant for it: `mutants-debug.txt` 119 (the full
  table on the hub VM at `9feb82d3`, after the read ll5d-repin-r1's fixes: 116 killed; its 3 survivors, which a
  refusal test that took any Refused let through, killed in run 3 at `099fdf8a` with the purge gate's other mutants,
  6 of 6), `mutants-verify.txt` 30 of 30 (the verifier, VM at `9feb82d3`), `mutants-scripts.txt` 77 of 77 before the re-pin, then the re-pin's 26 on the laptop
  (the suite is macOS-only): 23 killed at `728ad63e`, the 3 survivors killed at `87b05ea6` once cased; the squeue `--all` pair 2 of 2 at `e1f87e2a`, `a3-comparator/mutants-a3.txt` 12 of 12.

**Against the declaration's smoke (revision 4.6, §6):** "the real sbatch script with the real argv, running the
table step and one member per wrapper kind, with a time limit of at most 30 min, in a fresh namespace, at the SAME
merge commit as the submit". For this package:
- **The real sbatch script:** `sbatch_ll5d.sh` takes the pass as an argument. The smoke submits the SAME script
  bytes (the bound blob) under the debug QOS, with pass `debug`. No second script exists to drift.
- **The real argv:** each smoke member's argv is built by `step_cmd`, the function `main` uses, and its sha256 is in
  the receipt.
- **The table step:** ll5d_b has no kinematics table step. Its analogs are the class table's regeneration at the
  login, checked against `tables/SHA256SUMS`, and the gates every pass runs: sources, pins pair, producer clone,
  fence, receipted reads and A3's relocation verdict. The smoke runs both. The `first` pass (A3 §5) is read-only
  and runs before the array in production. The smoke does not run it (the director, 2026-12-09).
- **One member per wrapper kind:** stricter here: one member per ROLE of the set.
- **The time limit:** `DEBUG_TL=00:30:00`. The login refuses a value above 30 min before it submits.
- **Fresh namespace:** each login makes a new PW named by its UTC second, `ensemble-debug-ll5d-<set>-<UTC>`. It
  reserves the PW by exclusive mkdir and writes `ENS-DEBUG-PW.json`. The pass refuses an existing `debug/` directory.
- **The SAME merge commit:** both logins take M. The driver checks the receipt's `deploy_commit` against the
  submit's clean HEAD.

## The launch sequence (per set)

1. The package merges at M. The plan's fields and gates are filled and committed BEFORE M.
2. **Smoke GO** (the launcher's sha, mode `debug`, M, set): `connect_ll5d.sh <sha> <token> debug <M> <set>`.
   - The login: no `ensll5d` job queued, and no cov2d job unended.
   - A fresh debug PW, then a clone at M with the bound blobs checked.
   - The producer worktree, then the class table regenerated and checked against `tables/SHA256SUMS`.
   - iris (0.5 node-h at most half the balance) and lfs (20 GiB).
   - The set's references.
   - ONE job under `-q debug -t 00:30:00`, then `squeue --start`.
3. Commit the OUT unread. Then `fetch <PW name>` and commit that OUT unread too.
4. The receipt `debug/debug-run.json` is in the fetch's OUT, with its sha256. It lands on main.
5. **Submit GO** (mode `submit`, the SAME M, set, and `<debug PW>/debug/debug-run.json:<sha256>`).
   - The login repeats step 2's checks, in a fresh production PW.
   - Then the PREFLIGHT (every gate, the plan and the receipt). It prints the plan's tasks, limits, concurrency,
     reservation and scratch need.
   - iris on the plan's reservation, lfs on the plan's `scratch_need_kib`, then the references.
   - The `first` job is submitted HELD. The `main` array follows it (afterok) and the `repeat` array follows the
     main array element by element (aftercorr). Both arrays use `--kill-on-invalid-dep=yes`.
   - Every id is written at once, every job is read back (one record each; a SPARSE array's records may instead
     partition its ids, see KNOWN_ISSUES 162 below), then the first job is released and `squeue --start` runs.
6. A status check at the start plus 10 minutes (§6).

Not exercised before production: the smoke runs ONE job, so the array path is tested only with fakes. That covers
the array spec, the `aftercorr` dependency, and the per-element `ExcNodeList` update on `<repeat>_<K>`. If an update
fails, the driver refuses a witness on the main element's node (a STOP, never a false PASS).

## Commands

    python3 -B test_ll5d_launch.py
    python3 -B test_ll5d_scripts.py                      # the login test regenerates the table (about 10 s)
    python3 -B fill_ll5d_pins.py --check                 # after any change to a bound file, the login or the fetch
    python3 -B test_verify_ll5d_class.py
    python3 -B mutants_debug.py <this directory in a clone of the commit> > mutants-debug.txt
    python3 -B mutants_verify.py <this directory in a clone of the commit> > mutants-verify.txt
    python3 -B mutants_scripts.py <this directory in a DETACHED checkout of the commit> > mutants-scripts.txt
    python3 -B a3-comparator/test_a3_comparator.py       # needs commit af09d830a's objects: FAILS without them
    (cd a3-comparator && python3 -B mutants_a3.py <the root of a clone of the commit> > mutants-a3.txt)

**Linux parity of `test_ll5d_scripts.py` (power-predicate, 2026-12-15; KI 127 fix by ens-build, PR #2210).**
On omni-fleet (Linux) the suite is 52 of 52 OK with 0 skipped, and `fill_ll5d_pins.py --check` is OK. `Launcher` and
`Fetch` have been green on Linux since #2170. `Login.test_a_TERM_after_SUBMITTED_leaves_the_jobs_and_says_so` TERMs the
whole process group, as the remote `timeout` does. Before KI 127's fix the login's console tee died with the group, the
login's next write raised SIGPIPE, and on Linux the PIPE trap ran first, so the STOP said `SIGPIPE (the log tee or the
connection is gone)` (#2201 accepted that label on Linux only). The tee now ignores TERM (`>(trap '' TERM; exec tee -a
...)`): on every platform the STOP is `signal TERM`, and the living tee records it in `login.log`; the test requires
both. Mutant `L-tee-dies-on-TERM` restores the old tee line (`mutants-ki127-20261215.txt`: killed). The state never
differed: rc 2, no scancel, `AFTER SUBMITTED: ids=[...] stay queued`; before SUBMITTED, every path cancels every job.

**The fetch prints the head of a failed member's stderr (the director, 2026-12-16; ens-build, PR #2223).** The rerun's main
task 169 failed on one member's exit code 129 although every check passed. The fetch's 60-line tail of its .err held only
the bottom of a native backtrace (an atexit callback during Python shutdown); the fault itself is at the top of the
156 KB file. `ll5d_fetch.sh` now also prints `== HEAD <path> (the first 8000 of N bytes)` before the tail, for the .err of
every member whose row is not PASS and of every member of a task with no record. A PASS member gets none (a smoke's
members keep their tails). Test `Fetch.test_a_non_pass_member_gets_the_head_of_its_stderr`; mutants `F-no-err-head` and
`F-err-head-on-pass`. The fetch pin and the launcher's sha moved (`fill_ll5d_pins.py`), so a fetch with this launcher
needs its own GO; the rerun's END fetch uses the bound 4a9dcb66.

**A subset rerun of a set's failed tasks (the director's ruling (A), 2026-12-16; ens-build, PR draft on
`lane/ll5d-subset-rerun-20261216`).** The rerun set's END fetch (`ll5d-launch-run-20261215/end-acceptance.txt`)
verified FAIL on tasks 169 and 224 only (KNOWN_ISSUES 132). They are rerun in a FRESH PW, not resubmitted into the
old one:
- **The login** takes an optional fifth submit argument `tasks=K[,K...]`: 1 to 8 task numbers, strictly increasing,
  each below the preflight's `n_tasks` (a STOP otherwise, before any sbatch). The main and repeat arrays get exactly
  `--array=<list>%<the plan's throttle>`; the read-back expects exactly that list, in scontrol's form (a consecutive
  run as `a-b`); the first job still runs; the reservation gate still charges the WHOLE plan (the director: the
  m3246_g balance, about 12,800 node-h, is far above the 1,600 at which a subset-aware gate would be needed). The
  driver needs no change: a main or repeat task runs the members of its `SLURM_ARRAY_TASK_ID`.
- **The launcher** passes `tasks=` through (`submit <M> <set> <receipt> [tasks=K,...] [--check-only]`) and refuses
  any other form before it connects.
- **The class verdict** takes `--supplement S2.OUT:SHA --supplement-tasks K[,K...]` (sets rerun and new, never
  validation). The listed tasks must EQUAL the main fetch's failed tasks; the supplement must be another production
  PW of the set, hold no file of an unlisted task, and pass its own end rc, sacct, preflight (same plan and sizes) and
  first checks. Each listed task is then checked from the supplement by the same per-task code and replaces the main
  fetch's task whole; every set-wide check (each member once, ONE code digest map across both fetches) runs on the
  result. The verdict records `supplement` (PW, fetch, tasks, the main fetch's replaced failures); the launcher's
  `rerun_class_pass` reads only the fields it read before.
- **The HIGH launch read (codex-school gpt-6.2-sol high, `read-subset-r1/`) found five items, all fixed:** (1) each PW's
  records name ITS deploy's plan copy, so the supplement is checked against its own preflight's plan reference, whose
  sha256 must be `--plan`'s (the r0 code failed every genuine supplement); (2) a task's files are also its array logs
  and SKIPPED symlinks: every path a fetch header or MANIFEST row names, every array log and every Slurm array row of
  the supplement must be a listed task's; (3) the supplement's preflight, first and records must carry the MAIN
  fetch's preflight code map and the table's producer, even when every task is replaced; (4) each record's Slurm row
  must be its own role's array (`JobName` `ensll5d_<set>_<role>`; main path too: the real END fetch's verdict is
  byte-identical apart from its fetch path), and the supplement's first job must be a COMPLETED 0:0
  `ensll5d_<set>_first`; (5) STOP cases and mutants for the supplement's sacct, preflight binding and sizes. The PW
  check also refuses the main PW's basename.
- **The one delta read (`read-subset-r2/`) closed (1) and found five more, all fixed:** pending-range sacct rows and
  setup logs (`logs/env-<pass>-<jobid>.log`, which must be a listed task's or the first job's) name tasks too; the
  main preflight's code map must be the main first record's and every main record's; the supplement's sacct and
  first job id come from the fetch's own header region (before its first FILE block), and its first job must be the
  allocation id the fetch printed, not a step; a non-object JSON record is a FAIL, not a traceback. Not fixed, stated:
  a symlinked `.err` directly under `logs/` is printed by no fetch glob and listed by no MANIFEST row, so the verdict
  can neither see nor be changed by it (an `ll5d_fetch.sh` change, its own GO).
- **Order (the director):** a debug smoke at the merge commit M' first (the smoke and the submit of a set run at the
  same M), its fetch, then the `tasks=169,224` submit, then one fetch, then `verify_ll5d_class.py --set rerun` on the
  END fetch with the subset fetch as its supplement. If 169 or 224 fails the same way again, it becomes a fix item
  before any third attempt.
- Tests: `test_verify_ll5d_class.py` (20 supplement tests and 2 main-path tests: job names, non-object records),
  `test_ll5d_scripts.Login` (5 `tasks=` tests), `Launcher.test_gates` and
  `test_sends_the_pinned_scripts_with_the_pinned_commands`. Mutants: `V-sup-*` (45), `V-jobname-unchecked` and `V-nondict-preflight-crashes` in
  `mutants_verify.py`, `L-tasks-*` (10) and `C-tasks-*` (3) in `mutants_scripts.py` (and `F-tails-unplain`
  retargeted: PR #2223 had split the line it matched).
- **Mutant campaign at ea7f8055 (ops GO, split; receipt `mutants-subset-ea7f8055.txt`).** The VM cannot run Launcher
  tests (the power predicate skips them off the one `fleet-hosts.txt` host), so the 3 `C-tasks-*` mutants and the 10
  power-skipped suite tests ran on omni-fleet: all killed, 0 skips. On the VM: c6 11/11, scripts 11/11, verify 48/50.
  The 2 survivors: `V-sup-first-step-ok` is EQUIVALENT (`sfirst_id` holds only `[0-9]+` matches, so the id binding
  already refuses a step id: B `sfirst_id == [fid]` implies D, `verify_ll5d_class.py` :291, :338, :340-343; ACCEPTED by
  the director 12-16) and is retired; `V-sup-skipped-unscanned` survived because the shared find shim
  (`test_ll5d_scripts.FIND_SHIM`) listed symlinks, which GNU `find -type f` never does, so the fixture's MANIFEST named
  the symlinked record the real fetch prints only as SKIPPED. The shim now skips symlinks, and the mutant is killed
  (checked on a copy). Rerun `mutants-subset-rerun-e35744c1.txt`: it and the 9 `F-*` Fetch mutants (the shim's users)
  killed on the VM, suites OK; `test_ll5d_scripts.py -v` on omni-fleet 58 OK, 0 skips.

- **Test items (ens-build, 2026-12-16, PR #2247).** `Login.setUpClass` fails fast, naming the cause, on a python without numpy.
  On Linux, `Login.test_a_dead_log_before_SUBMITTED_cancels_everything` asserts that `logs/cancel.txt` holds the SIGPIPE line, so
  `L2-pipe-no-redirect` and `L2-pipe-no-flush` (which survived on Linux) are KILLED (`mutants-test-items-d4f60fff.txt`).

## A sparse array may read back as several records (KNOWN_ISSUES 162; the director, 2026-12-19)

- **What happened.** The set-new supplement submit (`tasks=320,364,751`, launcher ace86a90, login 9a5c3d92) failed
  closed: Slurm showed the pending repeat array 63469035 (aftercorr on a sparse index list) as 3 records, one per
  element, and `jobcheck` refused any count but 1. The launcher cancelled all three jobs; no task ran
  (`ll5d-launch-run-20261219/submit-20261219T061056Z/s.out`). The 12-17 rerun supplement (169,224, the same shape)
  read back as ONE record, so the split is a race: Slurm may break a pending array into per-element records whenever
  it evaluates them.
- **The rule (`jobparts`, `ll5d_login.sh`).** For an array whose requested index list is SPARSE (it has a comma), a
  readback of more than one record passes only as a PARTITION of the requested ids. Every record must have
  `ArrayJobId` = the job id, `JobState=PENDING`, the job's name, account, QOS, time limit and throttle (`%N` and/or
  `ArrayTaskThrottle`), and an `ArrayTaskId` made of `n` and `a-b` tokens only. Their id sets must be pairwise disjoint,
  and their union must equal the requested set. One record still goes through the old exact check (the scontrol run
  form, e.g. `3-4,9`). The first job, the debug job and a contiguous array (the whole range, or a subset like `7,8`
  that scontrol prints as `7-8`) keep the ONE-record rule.
- **Tests** (`test_ll5d_scripts.Login`). The pass cases are three records one per id (63469035's shape), the main
  array split too, a partial split with the rest as one meta record (`30` + `7,33%8`), and a partial split in run form
  (`7` + `30-31%8`). The 12-17 one-record shape and the old whole-range shape stay covered by
  `test_a_tasks_submit_reads_back_scontrols_run_form` and the submit tests. The STOP cases are an overlap, a missing
  id, an extra id, a non-PENDING element, an element of another array, a throttle mismatch, a record with no throttle,
  another name, time limit or QOS on one record, and an index list that is not one. A contiguous subset split, the
  whole range split and the first job shown twice still STOP. The fake `scontrol` prints `parts.<id>` records in
  scontrol's multi-line form.
- **Mutants.** `L-parts-*` (12) in `mutants_scripts.py`, one per check (`L-parts-off` restores the old refusal: the
  RED check of the pass cases). At 0f19d9eb on a detached copy (ops FLEET slot 2): BASELINE PASS, killed 12 of 12,
  each by the Login test meant for it (`mutants-parts-0f19d9eb.txt`). The director read the fix in full at
  d86e929c (DIR-OK-KI162-FIX).
- **Re-pin.** `fill_ll5d_pins.py`: login `f09aeccd…`, launcher `connect_ll5d.sh` `b7c50dfc…` (its `SL_SHA` line only).
  The fetch is unchanged (`7dba11ab…`). `arrays-a-20261210/scripts-vs-ll5d.diff` is regenerated (its test compares it
  byte for byte). A new launcher sha needs a new GO, and cov2d's fence re-run against it.
- **D01, the siblings.** Only this login can submit a sparse subset (`tasks=`). `arrays-a-20261210/login_arrays_a.sh`
  has the same one-record `jobcheck`, but its arrays are always `0-(NT-1)` (no subset), so it keeps the rule.
  `f0-20261213/launch/login_f0.sh`, `verify-arrays-20261211/login_verify.sh`, `laterals139-rebind-20261215/login_rebind.sh`
  and `v2-20261130/eavail139/potread-20261214/login_potread.sh` submit single (non-array) jobs, which are always one
  record. `model-spread-b-20261211/login_ms.sh` and `fix-study-20261209/step4/e-witness/login_e_witness.sh` submit
  single jobs and do not count records.
- **Residual, stated.** A contiguous array could in principle split the same way. The committed contiguous readbacks are all one record
  (`ll5d-launch-run-20261213/submit-20261213T194258Z`, 0-4; `ll5d-launch-run-20261215/submit-20261215T162851Z`,
  0-414); if one splits, it fails closed like this one did.

## Still owed

- **Before the submit GO (the director, 2026-12-09, residual R8):** re-check the preflight's `SubmitLine` form and
  the array throttle's form against the smoke's OWN sacct row (`sacct -X -n -P -j <debug job> -o` the driver's
  `SACCT_FIELDS`) and the submit's `scontrol show job` readback, and paste that sacct row into the GO request.
- **The plan's fields:** set after the pilot (ENSEMBLE §4), `scratch_need_kib` included (the pscratch the arrays
  write, from the pilot's measured sizes).
- **Sets `rerun` and `new` BOUND (ens-build, 2026-12-14; the plan-fields PR).** Both at 4 members per node (one wave
  of `LANES`; 415 and 975 tasks), 64 tasks at once, `check_concurrency` 4, every field derived from RS5's sacct in
  `ll5d-launch-run-20261213/plan-basis-rerun.md` and `plan-basis-new.md` (each bound by sha in its set's `basis`). Each
  basis also gives the 1/node fallback (two fields: `members_per_task` 1 and its reservation, one commit named in the
  GO, no new basis), the node-h against the committed balance, and the route-A key line for the GO (fetch connects
  after 2026-12-14T19:30Z need Joseph's renewal). The 4/node wall and g18 members are UNMEASURED; the limits leave
  room (3.4x RS5's slowest step).
  <!-- absence-ok: scoping of which walls RS5 measured, not a claim that a result does not exist -->
- **The plan's gates:**
  - `ll5d_pilot_part`, which needs the LL5D pilot part (members 8–9) to PASS;
  - `a3_binding` and `a2_binding`.
- **The receipt:** the smoke's, at M (`--debug-receipt`, named in the submit GO).
- **`rerun_class_pass`** (set `new`) and **`validation_pass`** (sets `rerun`, `new`): both stay UNBOUND, and refuse,
  until a verdict exists. The verifier is written: after RS5's fetch is committed (unread),
- **`validation_pass` BOUND (ens-build, 2026-12-14; RS5 PASSED).** `verify_ll5d_class.py` on RS5's committed fetch
  (`ll5d-launch-run-20261213/fetch-20261213T203715Z/s.out`, 74acedc3), the table regenerated at the login's COMMIT
  `e77865b4` and PRODUCER `a4fde1d9` (2d2492da, = `tables/SHA256SUMS`; at M itself it is NOT the run's table) and the plan
  the run used (a7090100): `{"verdict": "PASS", "failed": 0}`. The verdict is
  `ll5d-launch-run-20261213/class-verdict.json` (646450be); `plan.json`'s `validation_pass` names it and carries its
  `fix_validation` (stat-1's done marker 65b99164 and fixval-check record c8d28f56, in RS5's PW), copied by script:
  set new's main and repeat passes read the plan's copy (KNOWN_ISSUES 121) as returned by `validation_gate`, which the
  preflight record keeps in its `gates`; the argv check reads it there ("Set new's argv check", read 1 BLOCKER 1). Commands, env and shas:
  `ll5d-launch-run-20261213/table-regen-receipt.txt`. `make_sparse_required.py` drops only that `fix_validation`
  subtree from the wrapper walk (scratch files, re-hashed by the purge gate; the director's sha GO 4cbcef21).
  `rerun_class_pass` stayed UNBOUND until the bullet below.
- **`rerun_class_pass` BOUND (ens-build, 2026-12-18; DIR-GO-LL5D-SETNEW-BIND-20261217 step 1).** Set rerun's class
  verdict, `verify_ll5d_class.py --set rerun` on its committed fetch (`ll5d-launch-run-20261215/fetch-20261216T034144Z/s.out`,
  eab1bbf0) with the rerun of its two failed tasks as the supplement (`--supplement
  ll5d-launch-run-20261217/fetch-20261217T182611Z/s.out:a6a5d9a9… --supplement-tasks 169,224`), the same generated
  table (2d2492da) and the plan that run used (7620d6e8): `{"verdict": "PASS", "failed": 0}`, 415 tasks, 1,657
  members. The verdict is `ll5d-launch-run-20261217/class-verdict.json` (a2bfeb1f); `plan.json`'s `rerun_class_pass`
  names it. The same commit adds plan-basis-new.md's "Measured 2026-12-17" section (sets.new.basis 675afa35 ->
  ae837eaf; no plan field changes) and re-pins the login. No gate is null now; set `new` still needs its debug
  receipt (`--debug-receipt`, the smoke at the new M).

      python3 -I -B verify_ll5d_class.py --set validation --fetch <fetch>/s.out:<sha256> \
          --table <the generated ll5d-launch.json>:<its tables/SHA256SUMS sha256> \
          --plan plan.json:<the preflight record's plan sha256> --out <the RS5 run dir>/class-verdict.json

  (the table is generated, not committed: `make_launch_tables.py` at the login's COMMIT and PRODUCER), and its PASS verdict, committed, is what `plan.json`'s `validation_pass` names (path and sha256). It reads only
  the fetch's verified record blocks: a block counts when its printed bytes re-hash to the sha256 in its header
  AND in the fetch's trailing MANIFEST, so a printed log cannot stand in for a record. The validation verdict names
  each member's main product and each role's record, at their PW paths, with the MANIFEST's sha256: what the purge
  gate re-hashes at submit.

- ~~ens-build's ENS_DRY_RUN wrapper change~~: merged (#1917, `6b35a257`), and in this branch.

## --gres=none on every member step (ens-build, 2026-12-10)

**Defect.** The member steps launched through `run_pilot.SRUN` and `run_pilot.launch`, from the FROZEN first pilot (`pilot-20261208/run_pilot.py:58`, `:233`). That launcher has no GRES option. A step with no GRES option takes all four of the job's GPUs (sacct AllocTRES `gres/gpu=4`), so srun runs a wave's steps one at a time. This happened in pilot-c's smoke 62927881, which pilot-c fixed in its own package, and again in §8's run 2 (62951480; `lateral-redump-20261209/README.md`). ens-build's sibling sweep found that this package had the same pattern: `--srun-json` defaulted to `rp.SRUN`, `sbatch_ll5d.sh` passes none, and `ll5d_login.sh:212` submits `-C gpu --gpus-per-node=4 --exclusive`. The director RULED (2026-12-10) that there is no LL5D GO until it is fixed and re-pinned. The fix is made inside this package; FROZEN `pilot-20261208` is untouched.

**Fix.**
- `run_ll5d_launch.SRUN` is `run_pilot.SRUN` plus `--gres=none`.
- `launch()` wraps `run_pilot.launch` and refuses a step launcher without `--gres=none`, the empty one included, as `run_pilot_c.py:238` does. `run_members` and `run_debug` both launch through it.
- `parse()` refuses an `--srun-json` without it.
- No member uses a GPU: pilot-c's `gpu_free.py`, run unchanged over the login's PRODUCER `a08982da` and the `ll5d_b` and `ll5d` modules by `gresfix-20261210/gpu_free_ll5d.py`, gives GPU-FREE PASS with 0 unallowed findings. `writer_argv` passes no `--device`, `--kind` or `--estimator`.
- `--input-root` does not apply: `ens_ll5d_b.py` and `ens_capture.py` never call `ensemble_data.check_reads_within` or `ess_capture.install_guard`.

**`check_packing.py`** checks every member job of a fetch: the debug job, and each task `A_K` of the main and repeat arrays.
- No numbered step holds `gres/gpu`.
- The steps, in step-id order, form the waves, LANES at a time; a wave starts only when the one before it has ended. When the fetch holds the job's run record, each attempt's wave must be its members LANES at a time, and each wave's steps must be named by that wave's members. Otherwise the member count comes from the fetched `preflight.json`: task K of main runs min(n, N − K·n), and a repeat task runs one.
- A wave is absent or complete. A partial wave in a live job whose steps are each ≤ 5 s old is reported as starting; any other partial wave is a FAIL.
- A missing wave FAILs in an ended job, and an ended job must have its record.
- The starts within a complete wave spread ≤ 5 s.
- A live debug job with no record yet leaves its short last wave open; the end-of-job fetch decides it.

Run it on every fetch OUT:

    python3 -I -B check_packing.py <fetch>/s.out      # 0 PASS, 1 FAIL, 2 unreadable or nothing checked

A FAIL is a STOP to the director.

**Tests.** The new tests are `GresNone` (5) and `Packing` (12). RED at origin/main's driver: 4 of the 5 `GresNone` tests fail (`gresfix-20261210/red-at-main.txt`). The job-script test also passes at main, because main's script passes no launcher either. `mutants_debug.py` now takes optional mutant names. Its new GN1–GN6 (driver, job script) and PK1–PK15 (check) gave:
- run 1: 20 of 21 killed; PK13 (a repeat task counted like main) SURVIVED;
- `test_a_repeat_task_runs_its_one_witness` was then added;
- run 2: PK13 and PK8 both killed.

**Re-pin.** `fill_ll5d_pins.py` re-pinned the login's BOUND block (which binds `run_ll5d_launch.py`) and the launcher's SL_SHA. `CODE_FILES` holds `run_ll5d_launch.py`, so a debug receipt made before this change no longer matches the code. The debug smoke runs after this PR.

## Known deviation: PYTHONPATH=/opt/nersc/pymon is not cleared (the director, 2026-12-13)
NERSC's login environment sets `PYTHONPATH=/opt/nersc/pymon`. The 12-11 rule says a launch clears it at login (never
allowlists it). This package does not: `ll5d_login.sh` and `sbatch_ll5d.sh` leave it set, so pymon's sitecustomize runs
in the member steps and checks (`run_ll5d_launch.py` runs them as `python -B`; the gates run `-I`). cov2d's RS5 debug
fence (c5df9210) NOTED it. The director's ruling (2026-12-13): keep it as is for RS5, the rerun and set new, for
environment parity with RS4, which ran with it and passed C-REPEAT bitwise; pymon is usage monitoring with no numeric
role. A post-v2 item (hub/post-v2-cleanup.md, owner ens-build) clears it in every LL5D launcher together. New
packages follow the 12-11 rule.

## The deploy leaves out arrays-a's fixval/ens_data_fix.py (DIR-RULING-SETNEW-FIX-C-1218; ens-build, KI 156)
The set-new debug smoke 63407255 (2026-12-18, at M `bd5c5d4e`) STOPPED: its member refused C-SAMECODE, "the
validation's fix-validation code is not this run's". `fixval_core.fixval_code_digests()` (nd-unfolding/ensemble/fixval/
fixval_core.py:64-67) hashes every non-test `*.py` in the DEPLOYED `fixval/`, and `:427` requires that map to equal the
map RS5's validation recorded at its deploy `0f3aa74f` (4 files). arrays-a's `fixval/ens_data_fix.py` (#2143, merged
2026-12-13) came later, so the deploy at M held 5. Only set new compares the map (FixFreeMode, `ens_ll5d_fix.py:118`).
- **The fix, package bytes only (ZERO under nd-unfolding/):** `sparse-paths.txt` negates
  `/nd-unfolding/ensemble/fixval/ens_data_fix.py` after `/nd-unfolding/ensemble/`; `fill_ll5d_pins.NOT_DEPLOYED` leaves it
  out of the BOUND glob, and `bound_files()` exits unless sparse-paths.txt negates exactly the NOT_DEPLOYED files. The
  deployed fixval code is then exactly the validated code: the guard is met, not bypassed. Nothing on set new's path
  imports the file; arrays-a's own deploy still holds and binds it.
- **The guard:** `test_ll5d_sparse.test_the_deployed_fixval_code_is_the_validations` runs the real
  `fixval_code_digests()` in the wrapper checkout made the login's way and requires the map in RS5's committed record,
  read through the pins (plan.json `validation_pass` -> `class-verdict.json` -> its fetch `s.out` -> the gate's pinned
  fixval-check record `c8d28f56`; the run record itself is listed in that fetch only by sha256). RED at `bd5c5d4e`
  (`ll5d-launch-run-20261218/setnew-fixc/red-at-M-bd5c5d4e.txt`: the smoke's exact mismatch), green after. Any LATER file
  under `fixval/` turns it RED before a launch. `test_ll5d_sparse.NotDeployed` pins the NOT_DEPLOYED/negation pair.
- **Mutants:** `mutants_fixc.py`, receipt `mutants-fixc-3c8b7739.txt`: 8 of 8 killed after a passing baseline (the
  negation removed, mistyped, re-included by the wrapper list; the BOUND filter dropped; check_not_deployed uncalled or
  inverted; NOT_DEPLOYED emptied; one recorded digest flipped). `FC-negation-before-the-dir` is EQUIVALENT and retired:
  git's non-cone match lets the pattern naming the file decide whatever the order (both sets deploy the same 987 files).
- **D01** (glob/listdir digests compared at run time, all of nd-unfolding/): `setnew-fixc/d01-glob-digests.txt` and KI 156.

## Set new's argv check (DIR-RULING-LL5D-ARGV-1219; ens-build, 2026-12-19)

The director's D01 question (12-19) found a gap. The fetch verifier never read an attempt row's `argv`, and the
records carry no per-member definition or code sha (the code digest map is per task). So a member launched under
another definition, seed or class would have been caught only indirectly, through its node-side checks. The ruling
says the FINAL set-new class verdict, after the supplement of tasks 320, 364 and 751, must include this check, in
both fetches. It does not block the supplement GO; it blocks declaring set new PASS.

- **What it checks.** For set `new` only, every attempt row of every main and repeat record must satisfy two things.
  Its `member` is the row's key, and its `argv` EQUALS the argv the driver built for that member:
  `run_pilot.launch`'s `[*SRUN, --job-name, <member>, <python>, -B, *cmd]`, around `run_ll5d_launch.step_cmd` of the
  member's TABLE row. The verifier imports and calls the driver's own `step_cmd` and `SRUN`, never a copy.
- **Where the inputs come from.** The deploy is each fetch's own PW: `<PW>/deploy/wrapper`,
  `<PW>/deploy/producer-<the table's producer_commit>` (sbatch_ll5d.sh's one producer worktree, checked against the
  table by the preflight) and `<PW>/<role>/task-K/<member>`. The stat reference is
  `<PW>/<role>/task-K/stat-reference/<the row's stat_reference>.json`. The census is
  `<PW>/first/dir-census.json`, at the sha256 that fetch's first record's passing `first.dir_census` names. The fix
  validation is the EFFECTIVE one: the fetch's preflight record's `gates.validation_pass.fix_validation`, which is
  validation_gate's return from the plan-bound RS5 verdict. That is what the driver passes (run_ll5d_launch.py:1292)
  and the preflight records (:1268). The plan's embedded copy is not used (read 1, BLOCKER 1). `<python>` is
  `sbatch_ll5d.sh`'s one `PY=` line.
- **What fails.** A row naming another definition, class route, truth, seed/item, member, roster, census, fix
  validation, PW, role directory, interpreter or step launcher, a dry run, or a missing argv fails by name:
  `<rel>: <member> did not run the argv the driver's step_cmd builds ...`. A first record with no passing census
  at that path, or a preflight record with no `fix_validation` in its gates, also fails once at set level (`set new's argv check: ...`), and
  every row with it. A record whose `attempts` are not exactly its `members` fails (read 1, MAJOR 2). A
  `--supplement`'s rows are checked against the supplement's OWN PW, first record, census and preflight (failures
  prefixed `supplement:`).
- **The derivation code is the code that ran (the director, 12-19 (a)).** The re-derivation imports this
  checkout's run_ll5d_launch.py (step_cmd, SRUN), make_launch_tables.py (writer_argv) and run_pilot.py (launch's
  argv form). Each of the three must have the sha256 that the fetch's code digest map (`code_digests(wrapper)`,
  run_ll5d_launch.py's CODE_FILES) names for it, in every set-new record and in that fetch's first and preflight records. A record
  naming other bytes fails (`<rel>: its code digest map does not name this verifier's [...]`), and so do its rows'
  argv. A first record naming other bytes fails at set level, and so does every row. So, within limit (3), the check shows
  "launched as the step_cmd whose bytes the run's records name builds it", not merely "as this checkout builds it".
- **Limits, stated.** (1) A step_cmd bug that was present at run time is not caught here: the check re-derives with
  the very code that ran. The driver's own tests and its launch reads cover that code. (2) `sbatch_ll5d.sh` is not
  in the code digest map. Its `PY` (the interpreter the argv names) is read from this checkout's copy. The job checks
  its own bytes at start against the login's BOUND pins (`bound.sha256`, sbatch_ll5d.sh:46), but no fetch record
  carries them. A changed `PY` would show as every row failing, never as a silent pass. (3) The derivation files are
  hashed after they are imported, so the check binds the bytes on disk, not the code objects already loaded. The
  verifier runs as `python3 -I -B` from a clean checkout, where those are the same.
- **Scope.** Sets `validation` and `rerun` are not argv-checked. Their verdicts are bound in the plan
  (`validation_pass`, `rerun_class_pass`) and carry the reference check per member.
- **Real input (the premise, not just fixtures).** The revised verifier on the committed set-new END fetch
  (`ll5d-launch-run-20261218/fetch-20261219T012157Z/s.out`, 85288f91), with the run's table (2d2492da) and plan
  (9a920854), gives the same `FAIL` with 12 checks, all of tasks 320, 364 and 751, and NO argv failure. It covers all
  4873 attempt rows (3900 main plus 973 repeat). With `DEFINITION` patched to 139, or another interpreter, all 4873
  rows fail. So the check is not vacuous on the real records.
- **Tests:** `test_verify_ll5d_class.py` adds 6 tests (the fifth: a record's, the first record's or the preflight's code map naming other bytes for each derivation file; the sixth: the step python is sbatch's one `PY=` line). The fixture's set-new rows record the argv the REAL driver
  launches, from `step_cmd` and `run_pilot.launch` with Popen stubbed. There are 15 RED cases on one row, a row
  naming another member, census and fix-validation refusals, and a set-new supplement that passes on its own PW and
  fails when its rows name the main PW, or when its first record has no census. Every new case FAILS on the
  verifier at main `bd871069` (21 failures, 1 error). Mutants: `mutants_verify.py` adds 25 `A-*` mutants (114 in all) and
  re-anchors `V-sup-records-on-main-plan`. Results: the VM campaign at fbfabc60 (21 `A-*`, 110 mutants), BASELINE PASS,
  killed 110 of 110 (`mutants-verify-argv-fbfabc60.txt`). The delta at 721b8b08 (the 4 `A-*` added after read 1 plus
  the re-anchored `A-code-first-unbound`), BASELINE PASS, killed 5 of 5 (`mutants-verify-argv-delta-721b8b08.txt`).
  `A-fixv-from-plan-copy` (the BLOCKER-1 revert) is also killed by the stale-copy RED subtest alone, checked on a copy.
- **Argv read 1 (codex-school gpt-6.2-sol high, via outside_read.sh, `read-argv1/`), at fbfabc60: VERDICT FAIL.**
  The packet withheld make_launch_tables.py and run_pilot.py whole (the P01 filter; director option (1)), with their
  argv forms stated as premises. Dispositions:
  1. BLOCKER, the fix validation came from the plan's embedded copy, not the driver's effective gate: **fixed.** It
     is now read from the fetch's preflight record's gates. The fixture's plan copy is deliberately stale, so every
     set-new PASS shows that copy is ignored. A row built from the stale copy fails, as does a preflight with no
     fix_validation.
  2. MAJOR, extra attempt keys were unchecked: **fixed.** The attempts must be exactly the record's members (test).
  3. MAJOR, the interpreter spelling (sys.executable vs sbatch's realpath check) and lexical vs resolved PW paths
     could falsely reject: **not changed, fails closed.** A mismatch fails the verdict and never passes a wrong row.
     On the real END fetch every one of the 4873 rows matches (PY as spelled in sbatch, canonical /pscratch paths).
  4. MAJOR, preflight digests were unbound, and source is hashed after import: **fixed in part.** The preflight
     record's code map is now also required to name the derivation files (test). Hashing after import stays a stated
     limit (3): the verifier runs as `python3 -I -B` from a clean checkout, and Python revalidates a .pyc against its
     source.
  5. MINOR, confirmation of the main path: no action.
  6. MINOR, coverage: added a supplement whose census sha and fix validation differ from the main fetch's (PASS).
     The reader expected no A-* survivor: none survived (110 of 110 at fbfabc60; the delta's A-code-pre-unbound,
     A-extra-attempts-ok, A-sup-main-preflight, A-fixv-from-plan-copy and re-anchored A-code-first-unbound, 5 of 5
     at 721b8b08).
  7. MINOR, sets validation/rerun now read sbatch: **fixed.** Only set new reads sbatch_ll5d.sh and hashes code. The
     module-level driver import stays: the driver sits beside the verifier in the package.
- **Argv read 2, the one delta read under the cap (codex-school gpt-6.2-sol high, via outside_read.sh, `read-argv2/`),
  at c47b6d9e: VERDICT PASS (no BLOCKER/MAJOR).** It verified dispositions 1, 2, 4, 6 and 7 and every delta mutant
  kill, and found no delta-induced refusal of a genuine row or acceptance of a wrong one. Its five MINORs:
  1. A truthy but malformed preflight `gates`/`validation_pass` raises `AttributeError`: **not changed.** The verdict
     aborts with no PASS (fails closed); the driver writes that record itself.
  2, 3. Confirmations (attempts, code maps, the supplement's own preflight; the differing supplement gate is synthetic).
  4. No test pins that sets `validation`/`rerun` skip the sbatch read and code hashing: **not changed** (no verdict
     depends on it; a set-new-only read that ran for them could only refuse).
  5. README: the 12-14 `validation_pass` bullet and "What fails" still named the plan's copy, the code-binding
     paragraph overstated what hashing after import shows, and the test summary said 5 tests for 6: **fixed** (this
     revision; limit (3) added). No further read: the cap (1 full + 1 delta) is used.

