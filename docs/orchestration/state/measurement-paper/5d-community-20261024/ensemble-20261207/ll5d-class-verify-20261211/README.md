# LL5D rerun set: the class verdict `rerun_class_pass` (limitation-resolver, 2026-12-11)

`verify_ll5d_class.py` writes the verdict that `ll5d-launch-20261209/run_ll5d_launch.py`'s gate `rerun_class_pass`
reads before any set `new` run (`class_gate`, C-SAMECODE). The director confirmed its scope on 2026-12-11, with three
additions, all in this package: a real-input test once smoke 2's fetch is committed; the task count read from the
committed plan (a null field refuses, it is never guessed); and the scope-limit line in the verdict file.

    python3 -I -B verify_ll5d_class.py --pw PW --expect-plan-sha256 SHA --out DIR
    python3 -I -B test_verify_ll5d_class.py            # 87 tests
    python3 -I -B mutants_verify_ll5d_class.py         # 74 mutants, each on a temporary mirror

Exit 0 PASS; 3 INCOMPLETE or FAIL; 2 refused. It runs on NERSC through the verify-arrays package's `ll5d-rerun` mode
(the director's choice (a), 2026-12-11), with its own fence and GO. Its verdict file is committed, and then named in
the plan's `rerun_class_pass` gate.

## The set and the roster

Set `rerun` spans three roster classes. The roster is `release-finegrid-20261207/RELEASE-MANIFEST.tsv` at
`c4b08f33…`, its `fine-grid unfold` rows:

| roster class | members | roles |
|---|---|---|
| LL5D toys | 1,200 | toy 1,200 |
| LL5D null roles | 454 | block 350, stat 100, central 2, seed 2 |
| LL5D extras | 8 | clipmean 4, control 4 |
| total | 1,662 | |

The (product, sha256) pairs of `ll5d-launch-20261209/tables/rerun-manifest.tsv` (`04cd289e…`) are exactly the
roster's LL5D rows. `ensemble_class_verify.KIND` marks all three classes (B).

## The checks

| check | what is read | counts on the real set |
|---|---|---|
| RECORDS | preflight, first, every main and repeat `launch-run.json` (`ensemble-ll5d-run/1`): one table, plan, preflight, producer commit, deploy commit, code set, relocation verdict PASS; each main task's `members` its slice of the table, in order, its attempts exactly those members and `pass_all` exactly their rc 0 and PASS; the first record's `slurm_job` and each main and repeat record's `array_job` the PW's `first`/`main`/`repeat.jobid`. Every record, table, plan, job id, C-RERUN result and done marker this tool reads is inside the PW, with no `..` and no symlink below the PW root, opened O_NOFOLLOW and O_NONBLOCK, and must be regular (the files a manifest names are the class verifier's to hash) | 1 + 1 + 2 × n_tasks records, 3 job ids |
| C-COMPLETE | `ensemble_class_verify.py`, per class, every file a manifest names hashed, C-LINK recomputed | 1,200 + 454 + 8 |
| C-RERUN | each `main/task-K/rerun/<name>.json`, hashed and read: one of `ensemble-rerun/1`, `ensemble-fixval/1`, `ensemble-cbind/1` (KI 157), pass, n_checked the integer 1, one product, no missing or extra member, saved sha256 = the reference, remade sha256 = the product. Its digest is the manifest's `rerun_sha256` (the class verifier checks only that it is 64 hex) | 1,662 |
| driver-attested | each attempt: rc 0, PASS, `checks.pass`, `exact_products`, `zip_members`, the driver's rerun check, and the side controls | 1,662; result controls on all, truth controls on the 1,558 XTRUE-role members, none on the 104 stat and control members |
| C-REPEAT | `repeat/task-K`: `pass_all` and a passing `c_repeat` of the task's first member (its attempt and `c_repeat.attempts` exactly that member, that row passing with `jobs` the main and repeat records' own `slurm_job`, the attempt driver-attested), checked by the class verifier on another node, bit for bit | n_tasks witnesses |
| C-SAMECODE | one launch code set; each class report `code_uniform` with one side-file code set holding every SIDE_REQUIRED file (the six ens_capture keys); on the `nd-unfolding/ensemble/` files both name, which must include SHARED_REQUIRED (`ens_capture.py`, `ensemble_common.py`, `ensemble_data.py`, `ens_ll5d_b.py`), equal. An omission fails, not only a mismatch | |

n_tasks is `ceil(1,662 / members_per_task)` from the committed plan. The plan's field is null today, so the tool
refuses until the plan is filled. It must also equal the preflight's own `plan_summary.n_tasks`.

**Verdicts.** PASS only if every check passes. INCOMPLETE if members are missing (a main task with no record) and
nothing failed; with no member in any class there is no side code, and that is INCOMPLETE too, not a C-SAMECODE
failure. FAIL otherwise. A member whose driver check, C-RERUN or layout fails is left out of its class
manifest. Its C-REPEAT witness, if it has one, is dropped (the class verifier refuses a witness outside its manifest),
and that alone fails the class.

## What a PASS covers, and what it cannot

`SCOPE_LIMIT`, printed and written into `ll5d-class.json` verbatim:

> SCOPE: C-UNION (a)/(b) and C-IDX are writer- and driver-attested, not re-derived ((B) stores no rows column); C-LINK
> is recomputed by the class verifier; C-RERUN results are re-read and bound here.

A (B) member stores no rows column, so no reader of the stored files can re-derive C-UNION (b) (declaration §7 item
2, erratum 4.7). The summary line prints a clause only when it applies.

## The release verifier's (B) input table, KI 157 and the ReadOne fix (ens-build, 2026-12-18)

DIR-RULING-RELEASE-B-GAP-1218 makes `ensemble_class_verify.py`'s (B) branch (fs4, lane/release-b-gap-20261218)
require `--input-table` + `--expect-input-table-sha256`. Without them every class here refuses. This tool now writes,
per class, `<slug>/class-inputs.tsv` (`ensemble-class-inputs/1`, LF only):
- exactly the class manifest's members, in its order;
- for each one, `INPUT_NPZ_SHA256` (`07fccc1a...`) and its `main/task-K/rerun/<name>.json`.

It passes that file to the verifier and records its sha256 as the class's `inputs_sha256`. `verify_guard.py` re-hashes
the file with the others (`LL5D_FILES`).

Where the digest comes from:
- Every LL5D product's `input_npz_sha256` is the one `--npz`: the producer refuses any other (fd_1b_mc's world loader
  against `s1_assemble.INPUT_NPZ_SHA256`).
- The committed input manifest `ll5d-launch-20261209/tables/new-inputs.json` holds the same digest for
  `inputs/of_inputs_5d.npz`. A test pins all three.
- At run time, the PW's own launch table must have receipted its `--npz` at that digest, or the tool refuses.

The verifier then checks each member's run record: definition 135, its class, and one of the LL5D modes
(fix-validation, cbind-code-delta, reproduction). It also checks the side meta's input digest and the rerun result at
the table's path. The production verify run is the first to read real run records
(DIR-RULING-LL5D-RUNREC-FIELDS-1218): a missing field FAILS, exit 3.

**KI 157.** Since the 2026-12-12 route switch, the rerun set's checkers write `ensemble-fixval/1` and
`ensemble-cbind/1`. The old schema pin failed every real member at C-RERUN. `real-input-20261218/check_real_input_1217.py`
runs `rerun_result` on the 8 real rerun-check results in the 12-17 production fetch:
- with this fix: 8 of 8 pass, and each one's 3 planted mutants are caught;
- with main `11feec92`'s tool: every member fails.

The 12-11 check (`real-input-20261211/`) predates the switch and still passes.

**ReadOne.** `test_the_required_sets_are_the_drivers_and_the_wrappers` was red on main from `5f512095` (2026-12-12).
That re-pin added the driver's `fixval/` files to `run_ll5d_launch.CODE_FILES`, and the test took base names at any
depth. The side files' code keys are SIDE_REQUIRED on every route (`ens_ll5d_b.run`'s `extra`). So C-SAMECODE, and
now the test, compare only the files directly in `nd-unfolding/ensemble/`. A `fixval/` file of the same name never
stands in for the top-level one, and that has its own test and mutant.

## Files

| file | role |
|---|---|
| `verify_ll5d_class.py` | the tool |
| `test_verify_ll5d_class.py` | tests on a PW fixture written as `run_ll5d_launch` and `ens_capture.finish_run` write it |
| `mutants_verify_ll5d_class.py` | the mutation harness |
| `real-input-20261218/check_real_input_1217.py` | C-RERUN on the 12-17 production fetch's real rerun-check results (KI 157) |
| `verify_ll5d_class_new.py` | set `new`'s class verdict through fs4-readout's FixFree (B) verifier (below) |
| `test_verify_ll5d_class_new.py` | its tests (94; a fake FixFree verifier; fs4's real module parses the caller's argv; the committed-chain test runs the caller's helpers on the committed records) |
| `mutants_verify_ll5d_class_new.py` | its mutation harness (49 mutants) |

## ll5d-rerun read 1 (2026-12-11)

The read of the whole ll5d-rerun change (both packages) is committed verbatim, with its dispositions, in
`../verify-arrays-20261211/` under `read-l5r1/` and its README's "ll5d-rerun read 1" section. This tool took the
fixes for findings 1, 2, 4, 5, 7 and 8 above. Read 2 (`read-l5r2/` there, section "ll5d-rerun read 2") added: the
c_repeat row check, the `WRITTEN` record of the bytes `run` writes (verify_guard.py compares it), the PW
canonicalized once in `main` (run_ll5d_launch records resolved paths), and the required lists pinned exactly. Read 3 (`read-l5r3/`, GO-READY) added the refusal of a `--pw` that is itself a
symlink. The receipts at 6a8c899f (`tests-at-6a8c899f.txt`,
`mutation-at-6a8c899f.txt`) are of the first revision. The receipts of the final head are `tests-at-fe3f0fa9.txt` (every
suite of both packages, clean tree) and `mutation-at-fe3f0fa9.txt` (74 of 74 killed); the verify-arrays sets' TSVs at
that head are in `../verify-arrays-20261211/tests/*-results-20261211-fe3f0fa9.tsv`.

## Set `new`: the (B) caller `verify_ll5d_class_new.py` (ens-build, 2026-12-18)

Set new's members are reference-free (ens_ll5d_fix.FixFreeMode), so the rerun caller's C-RERUN cannot apply. Its
class verdict goes through fs4-readout's `../class-verifier-20261209/class_verify_fixfree.py` (DEF-135 FixFree roster
mode; on main by #2332, sha256 d54d32cc4c2b39628779ad51d97aaf5dd6689ecc6c22c80ee032192aa1e1bb5a), run in this process
and imported BY NAME from its own directory. That way verify_guard --mode ll5d-new, which loads it in its load window,
sees the same instance (DIR-RULING-LL5DNEW-GUARD-GIT-1218).

    python3 -I -B verify_ll5d_class_new.py --pw PW --expect-plan-sha256 SHA --out DIR

**Records and pins.** The caller reads the driver's records and the members' done markers with the rerun caller's
PW-confined reads. It derives the pins the verifier binds every member to:
- the new_set roster and input manifest, from the table;
- the fix validation's done marker and fixval-check record, from the plan's validation_pass gate, through the committed
  chain (the class verdict, its fetch, and one FILE block, each at its sha256);
- RS5's recorded fixval code map;
- the validation run record's code_sha256.

**Writes and verdict.** It writes the (B) manifest and repeats tables, exclusively, through its own `write_x`, which
leaves no partial file. It runs the verifier with absolute paths (`--report` DIR/null-roles/class-verify.json;
the CLI makes a relative `--out` absolute; `run()` itself refuses a relative one). It writes `ll5d-class.json` (`ensemble-ll5d-class/1`). The
verdict is PASS, INCOMPLETE or FAIL; exit 0, 3 or 2 (refused).

**Receipts.** At b824468b (the code head: read 1's fixes plus the code-map re-hash after read 2), clean tree, fleet:
- `tests-new-at-b824468b.txt`: 94 OK, no skip. The real-verifier argv test runs against fs4's module on main.
- `mutation-new-at-b824468b.txt`: 49 of 49 killed, baseline first.

The receipts at c4da3a6c (`tests-new-at-c4da3a6c.txt`: 91 OK; `mutation-new-at-c4da3a6c.txt`: 46 of 46) are the
ones caller read 2 checked.

The first revision's receipts at a08897d4 (`tests-new-at-a08897d4.txt`: 79 OK; `mutation-new-at-a08897d4.txt`: 36 of 36)
are the ones caller read 1 checked.

### Caller read 1 (2026-12-18, `read-bc1/`)

codex-school, gpt-6.2-sol, effort high, read-only, on a git-archive packet of 578ea81b. The record is in `read-bc1/`:
`reader.txt` (account, model, effort, argv, rc 0, times), `prompt.txt`, `report.txt` (verbatim), and
`packet-FILES.sha256.txt`. **VERDICT: FAIL** (2 MAJOR, no BLOCKER). Dispositions, all at c4da3a6c:
1. MAJOR, code_error with missing members gave INCOMPLETE: **fixed.** `verdict_of` gives FAIL when the report has
   `code_error` and at least one member verified. With none verified it stays INCOMPLETE, since there is no side code to
   compare. Two tests and two mutants cover it.
2. MAJOR, the input-manifest path bypassed `repo_file`: **fixed.** The new_set input manifest is read through
   `repo_file` at its pinned sha256. An absolute path, `..` or a wrong digest refuses. Three tests and one mutant cover it.
3. MINOR, FixFree trusts the code-map JSONs' contents and does not re-check their write-time digests: **closed in the
   caller** after read 2, as fs4-readout recommended (their module's interface and the d54d32cc pin are unchanged).
   After `class_verify_fixfree.main` returns, the caller re-hashes `code-sha256.json` and `fixval-code-sha256.json`
   and refuses (2) unless both equal the digests `write_x` returned. The result goes into
   `ll5d-class.json` as `class.code_maps_after_verifier`. The check shows the bytes are equal at write time and after
   FixFree returns. It cannot see a change that was restored before the re-read. That FixFree read those bytes rests on
   the run's shape: one guarded process, and a single writer per out dir that writes each map once. Three tests and
   three mutants cover it. The caller's
   roster digest check overlaps FixFree's own; the read found no conflict.
4. MINOR, a contradictory rc-0 report could PASS: **fixed.** PASS also needs no `tasks_missing` and
   `n_verified == n_members`. Two tests and two mutants cover it.
5. MINOR, path checks: **fixed** for the `file_block` declared length past EOF, the header-only roster (now refusal 2,
   not IndexError), `..` in the validation marker, and a `--pw` that is a symlink (refused, as the rerun CLI does).
   Not changed: `repo_file` follows parent symlinks inside the checkout (the checkout is trusted), and the fixval PW
   check is a string prefix. The validation-marker check also follows parent symlinks and accepts a marker under any
   correctly named validation PW. All of these bind digest-pinned bytes (the marker and the run record through the
   committed chain), so a wrong file still fails its sha256.
6. MINOR: **fixed** for `sys.path`. The verifier's directory is moved to the front even if it was already later on the
   path, so a competing earlier module cannot run first. Not changed: a failure after the first write leaves the
   `--out` directory, and a retry with the same `--out` refuses ("exists"). That is the intended fail-closed behavior.
   Rerun with a fresh `--out`.
7. MINOR, coverage: the new tests above cover missing members plus code_error, the caller's refusal of an absolute or `..`
   input path (the fixture paths resolve inside the checkout; no out-of-checkout file is tested) and the verifier
   directory behind a competing entry. Not added: a close-time write failure (write_x's unlink is covered
   for write errors) and a roster-only omission (the real verifier derives missing members from the roster itself).

### Caller read 2 (closure, 2026-12-18, `read-bc2/`)

codex-school, gpt-6.2-sol, effort high, read-only. The packet is a git archive of c45ab3d5 plus the 578ea81b..c4da3a6c
code diff. The record layout is the same as `read-bc1/`. **VERDICT: PASS** (no BLOCKER or MAJOR). The read confirmed
read-1 #1, #2, #4, #5 and #6 fixed, each with a test that its mutant breaks, and #3 and #7 as stated. It found no delta
regression. Its three MINORs were about README wording, corrected in this README with no code change:
1. The input-path tests use an absolute path and a `..` path that resolve inside the fixture checkout. They test the
   caller's refusal of those path forms, not an out-of-checkout file. Item 7 above now says so.
2. Finding 5's residual limits now include the validation marker's.
3. The Files row and "Writes and verdict" now say which test uses fs4's real module, and how a relative `--out` is
   handled.

### Caller read 3 (delta, 2026-12-18, `read-bc3/`)

codex-school, gpt-6.2-sol, effort high, read-only. The packet is a git archive of e903b473 plus the c4da3a6c..b824468b
code diff (the code-map re-hash). **VERDICT: PASS** (no BLOCKER or MAJOR). Each new mutant breaks a test, and the
FakeVerifier tamper knob changes the bytes only after reading them. Its two MINORs:
1. "Binds the bytes FixFree read" overstated what the check proves. Item 3 above now separates what the check proves
   from what rests on the single-writer run.
2. The mutant labelled "code maps not re-hashed after the verifier" still re-hashes both files; it disables the
   mismatch refusal. Both tamper tests kill it. Only the label is loose. The mutants file is left unchanged, so the
   receipts at b824468b stay valid.
