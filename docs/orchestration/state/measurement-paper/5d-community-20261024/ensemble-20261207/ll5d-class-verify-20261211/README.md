# LL5D rerun set: the class verdict `rerun_class_pass` (limitation-resolver, 2026-12-11)

`verify_ll5d_class.py` writes the verdict that `ll5d-launch-20261209/run_ll5d_launch.py`'s gate `rerun_class_pass`
reads before any set `new` run (`class_gate`, C-SAMECODE). The director confirmed its scope on 2026-12-11, with three
additions, all in this package: a real-input test once smoke 2's fetch is committed; the task count read from the
committed plan (a null field refuses, it is never guessed); and the scope-limit line in the verdict file.

    python3 -I -B verify_ll5d_class.py --pw PW --expect-plan-sha256 SHA --out DIR
    python3 -I -B test_verify_ll5d_class.py            # 56 tests
    python3 -I -B mutants_verify_ll5d_class.py         # 50 mutants, each on a temporary mirror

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
| RECORDS | preflight, first, every main and repeat `launch-run.json` (`ensemble-ll5d-run/1`): one table, plan, preflight, producer commit, deploy commit, code set, relocation verdict PASS; each main task's `members` its slice of the table, in order | 1 + 1 + 2 × n_tasks records |
| C-COMPLETE | `ensemble_class_verify.py`, per class, every file a manifest names hashed, C-LINK recomputed | 1,200 + 454 + 8 |
| C-RERUN | each `main/task-K/rerun/<name>.json`, hashed and read: `ensemble-rerun/1`, pass, one product, no missing or extra member, saved sha256 = the reference, remade sha256 = the product. Its digest is the manifest's `rerun_sha256` (the class verifier checks only that it is 64 hex) | 1,662 |
| driver-attested | each attempt: rc 0, PASS, `checks.pass`, `exact_products`, `zip_members`, the driver's rerun check, and the side controls | 1,662; result controls on all, truth controls on the 1,558 XTRUE-role members, none on the 104 stat and control members |
| C-REPEAT | `repeat/task-K`: a passing `c_repeat` of the task's first member, checked by the class verifier on another node, bit for bit | n_tasks witnesses |
| C-SAMECODE | one launch code set; each class report `code_uniform` with one side-file code set; on the `nd-unfolding/ensemble/` files both name (at least `ens_capture.py`, `ensemble_common.py`), equal | |

n_tasks is `ceil(1,662 / members_per_task)` from the committed plan. The plan's field is null today, so the tool
refuses until the plan is filled. It must also equal the preflight's own `plan_summary.n_tasks`.

**Verdicts.** PASS only if every check passes. INCOMPLETE if members are missing (a main task with no record) and
nothing failed. FAIL otherwise. A member whose driver check, C-RERUN or layout fails is left out of its class
manifest. Its C-REPEAT witness, if it has one, is dropped (the class verifier refuses a witness outside its manifest),
and that alone fails the class.

## What a PASS covers, and what it cannot

`SCOPE_LIMIT`, printed and written into `ll5d-class.json` verbatim:

> SCOPE: C-UNION (a)/(b) and C-IDX are writer- and driver-attested, not re-derived ((B) stores no rows column); C-LINK
> is recomputed by the class verifier; C-RERUN results are re-read and bound here.

A (B) member stores no rows column, so no reader of the stored files can re-derive C-UNION (b) (declaration §7 item
2, erratum 4.7). The summary line prints a clause only when it applies.

## Files

| file | role |
|---|---|
| `verify_ll5d_class.py` | the tool |
| `test_verify_ll5d_class.py` | tests on a PW fixture written as `run_ll5d_launch` and `ens_capture.finish_run` write it |
| `mutants_verify_ll5d_class.py` | the mutation harness |
