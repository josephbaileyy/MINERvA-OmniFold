# launch_suites.py: per-suite TMPDIR peak and a disk budget (infra-247, 2026-12-21)

## Why

The director's pull-forward came after #2465. That PR's record-checks run died twice of ENOSPC on the hosted runner
(run 50695536889, attempts 1 and 2). Two test classes kept real deploys until `tearDownClass`. ibu-chi's receipt
(`ensemble-20261207/sparse-deploy-20261220/receipts/ci-enospc-tmp-peaks-fa58cbc6…txt` on #2465) measured
3918M (`test_final_c.py` SparseDeploy) and 5717M (`test_sparse_deploy.py`). With `--jobs 4` they ran beside the
other suites and filled the disk. Nothing called it a disk problem until the runner died. #2465's fa58cbc6
removes each deploy per test, and the same suites then peak at 894M and 1239M.

## What changed in `docs/orchestration/launch_suites.py`

- Each suite runs in its own process group (`process_group=0`). Its output goes to a file beside its TMPDIR, not
  inside it. The runner samples the suite's private TMPDIR every `SAMPLE_S` (1 s). It counts allocated bytes like
  du, each inode once, and does not follow symlinks. It also reads `statvfs` free space on TMPDIR's filesystem.
- One `DISK` line per suite gives the TMPDIR peak, what the suite left at exit, and free space before, after and
  lowest while the suite ran. A `DISK-PLAN` line comes before the suites: budget × jobs, and free space at start.
  A `WARN` follows it when free space is below budget × jobs. A `LAUNCH-SUITES DISK ::` summary names the largest
  peak and gives free space at start, lowest and end.
- **Fail loud:** at the first sample over `DISK_BUDGET_MB` (2048), the runner SIGKILLs the suite's whole process
  group. The suite fails with `TMPDIR peak <N>M over the 2048M disk budget (suite killed at that sample)`, so other
  suites keep their disk. A peak seen only at the final sample after exit also fails, without "killed". The timeout
  now kills the whole group as well. Before, it killed only the suite's python, so a deploy it started kept running.
- **Where the TMPDIRs live** (second commit, after this PR's first CI run): the private runtime dir is used only when it
  is private and has budget × jobs free; otherwise `~/.lst` on the real disk. A `DISK-BASE` line names the choice and
  the reason. Run 50753608542 (`receipts/ci-50753608542-disk-lines.txt`) showed the runner's `/run/user/1001` is a
  RAM-backed tmpfs with 1.56G free. `test_final_c.py` alone peaked at 906M, and free space fell to 0.67G. The 2048M
  budget could never fire there, and #2465's ENOSPC was most likely this tmpfs filling, not the runner's disk. On
  omni-fleet, `/run/user/1000` is 3.2G, so a default local run also uses `~/.lst` on `/`.
- `--disk-budget-mb`, `--sample-s` and `--suite-timeout` exist for local use and the planted self-tests. CI uses the
  defaults.

## Budget: 2048M per suite

| source | largest TMPDIR peak |
|---|---|
| every suite at main 1854d47f (60 suites, two runs, `receipts/measure-1854d47f…txt`) | 67M (`ll5d-launch-20261209/test_ll5d_sparse.py`) |
| #2465 after fa58cbc6 (ibu-chi) | 894M `test_final_c.py`, 1239M `test_sparse_deploy.py` |
| #2465 before the fix (the ENOSPC) | 3918M, 5717M |

2048M is 1.65× the largest legitimate peak and below both offenders. At `--jobs 4` it bounds the suites' TMPDIRs to
8G together. A suite that needs more raises `DISK_BUDGET_MB` in its own PR and cites its measured peak. The hosted
runner's free space shows in this PR's own CI log (`DISK-PLAN`), and the WARN fires if it is ever below 8G.

## What it cannot see

- files a suite writes outside its TMPDIR (only the free-space columns show those, and on a shared host other work
  moves them too);
- files deleted while still held open;
- a spike that rises and falls between two 1 s samples.

## Found on the way

`start_new_session=True` (a new session) makes `copy-20261209/test_ensemble_copy_launch.py`
`Job.test_a_failed_archive_is_the_jobs_rc` fail on omni-fleet. Plain and `process_group=0` both pass:
`receipts/measure-run1-start-new-session-…txt`. The runner uses `process_group=0`, and a comment at `kill_group`
records why. The cause inside that test was not chased.

## Tests

`launch_suites.py --self-test`: 42 planted cases (33 before), 9 of them new. The new cases cover tree_bytes (hard
link counted once, symlink target not counted, descent; a missing dir is 0), the DISK line format, peak and leftover on a planted suite that keeps or
removes its file, and the default budget in DISK-PLAN. The rest are end to end:
- an over-budget suite is killed and named with its peak while a green suite beside it stays OK;
- the kill reaches a child process the test started;
- the timeout still kills and fails.

Hand mutants, `receipts/mutants-d007269a…txt`: 12 of 12 killed by the self-test at the file's sha256 d007269a.
They are: kill removed, process group removed, in-loop budget check off, final budget check off, peak not a max,
leftover set to peak, symlinks followed, no inode dedupe, no descent, DISK line removed, timeout off, and the CLI
budget ignored.
The second commit's file (sha256 d3966486) adds the DISK-BASE choice and 5 planted cases (47 in all). Its
hand mutants (the 12 above plus 3 on the base choice) ran in a slot after the push, because ops sequenced it that way
for disk. That first output was deleted before any commit held it, so the same 15 mutants were rerun at origin/main
7a0cfc02 (file unchanged): `receipts/mutants-round2-d3966486…txt`, 15 of 15 killed (slot 2, 2026-12-21, ended 17:41:27Z).
