# A0 ratio-coverage check, run 2 (job 62792852), and the refused submit 1

Launcher `../connect-a0cov.sh` (sha256 13d618e844697a5b2f8d1180cd923a514a896625d2083e8147096a834a98f491) at M
788498da18e6db105d3befa68043701c6df342b8, run from a clean checkout at M by limitation-resolver on 2026-12-07.

## Submit 1: refused (`../cov-run-1/submit/`)

GO DIRECTOR-GO-20261207-FDB-A0COV-13d618e8, cov2d ack ACK-COV2D-FDBA0COV-20261207T055556Z. rc 5 at 05:57:21Z, last line
verbatim:

    REFUSED: the fence: unlogged fdb_a0 jobs: [['62751622', 'fdb_a0n', 'COMPLETED']]

Cause: FDB_A0N_LOG was a new empty file instead of the family's log, so A0-N run 1's job 62751622 counted as unlogged.
Only remote reads ran; there was no job root and no sbatch. The refusal ended that GO. The director's R2 GO
(DIRECTOR-GO-20261207-FDB-A0COV-13d618e8-R2 and its FETCH-...-R2) replaced it. Under R2, the log was written from the
git object `a0n/job-run-1/submit/FDB_A0N_LOG.txt` at M (sha256 61263aec..., checked by command before the launch). It
is the family's one running log.

## Run 2

- Submit (`submit/`): cov2d ack ACK-COV2D-FDBA0COVR2-20261207T055916Z. rc 0, 06:01:11Z to 06:03:26Z, job 62792852.
- Fetch (`fetch/`): cov2d window B ACK-COV2D-FDBA0COVFETCHR2B-20261207T074126Z. rc 0, 07:42:10Z to 07:42:34Z, "RESULT
  EVIDENCE OK (4 verified)". Window A (…FETCHR2-20261207T062205Z) expired unused after a session limit stalled the
  lane; its check-only is kept as `fetch/check-only-window-a-unused.txt`.
- sacct: `62792852|fdb_a0cov|COMPLETED|0:0|78|...|debug|m3246|`. job.err, STOP-LINES.txt and out/fence-trips.log are
  0 bytes.
- `fetch/OUT-fetch/out/coverage.jsonl`, summary row: result fail, truths 11, verdicts PASS 10, FAIL 1, ERROR 0.
  - FAIL: A7_nuwro: 4 required rows with r <= 0 (required_r_min 0.0, none non-finite), first row indices 3507725,
    9226331, 12393683, 18551873, of 32849103 rows.
  - PASS: A7_genie_cv (required_r_min 1.73e-11), A7_genie_mec, A7_gibuu, A7_mnvtune, W1, W2, W3, closure_nuwro,
    nominal, stage0c_gibuu.
  - Under rev 2 §7's failure rule, the FAIL is reported as measured, with no approximation. The ruling is the
    director's.

## The atime records and their closure (director's ruling C, 2026-12-07)

`submit/OUT-submit/atime.txt` (206 rows) and `fetch/OUT-fetch/out/atime.json` (5 rows) are this run's atime records.
Before the entry below, the fence refused at any later M: `job_fence_check.py` rc 3, "atime hits (211)": 206 in the
submit file plus 5 in the fetch file (union 206 paths), protected hits 0.

`../make_readset.py` SELF_RECORDS now names this run ("A0 coverage run 2"), with every sha computed by command. The
5 rows the job opens (the inputs and the four fine-ρ files) close as job-run-1's do: a before-read in the submit file
and an after-read in the fetch file. The 201 product rows have no after-read, because the coverage job never opens
them. They close under the coverage rule only, which holds only for an entry with a `coverage` block and only when:
- the binding file, the preflight, fence-trips.log and STOP-LINES.txt match their pins, and the last two are 0 bytes;
- the fetch record's `moved_undeclared` is `[]`, and sacct says COMPLETED;
- the block pins both `a0n_coverage.py` and `a0n_job.py` and names `readset-job.tsv`; each, read with `git show` at
  launch M (an ancestor of HEAD), matches its pin, and the binding file binds each of them;
- the preflight names this job and its roots: `deploy` and `ns`, plus `here`, `sys_prefix`, `sys_base_prefix` and
  `sys_exec_prefix` unless the entry states a `legacy_preflight` basis (this entry does; see below). Even then, any
  of the four that the preflight records is a root. Every root must be an absolute path in normal form (equal to its
  normpath, with exactly one leading `/`) other than `/`. A relative, empty, `//`-led, trailing-slash or `..` value
  refuses, because it would exclude nothing;
- the row is a product row, is not an inputs or fine-ρ path, and sits under no root. Paths are compared in canonical
  form (normpath, then one leading `/`), so another spelling of a path (a//b, a/./b, //a/b) is the same path.
The basis is the job's audit-hook allow-list: exactly the inputs and fine-ρ rows and `/dev/null`
(`a0n_coverage.py:76-77`), plus the deploy, HERE, sys.prefix, sys.base_prefix, sys.exec_prefix and tmp prefixes
(`:78`); the shared Fence class is `a0n_job.py:68-110`, and any other read trips it into fence-trips.log.

What the Fence sees, and the condition for any later coverage entry (the agy read of #1806, finding 1). The Fence
hooks Python's `open`, `os.listdir` and `os.scandir` audit events. It does not see a child process, C-level I/O, an
open relative to a `dir_fd`, or a symlink inside an allowed prefix (it tests `abspath`, not `realpath`). The pinned
`a0n_coverage.py` and `a0n_job.py` contain none of these (the read's Q3). The rule excludes the preflight's `deploy`
and `ns` roots. HERE lies inside deploy, the job's out and tmp lie inside ns, and the Python prefixes
(`/global/homes/...`, `connect-a0cov.sh:76`) hold no product row. This job's preflight does not record HERE or the Python
prefixes. **For any later coverage entry this is enforced in code** (the director's ruling, 2026-12-07, on cov2d's
condition (a)): `_coverage_closable` refuses unless the preflight records `here`, `sys_prefix`, `sys_base_prefix` and
`sys_exec_prefix`, and excludes them as roots. The only exception is an entry that states a `legacy_preflight` basis.
This run's entry does, by name, with the basis above.

Measured on this branch (`job_fence_check.py` at db063cec, rc 0): rows 206, atime files 324, hits 0, self-exempt records 4, hits per
self-record file: this run's submit 206 and fetch 5, job-run-1's 206 and 206. The coverage rule closes exactly the 201
product rows, the before/after pairs close the other 5, and no row is left open.

A later fdb_a0* submit that records these rows checks the claim again: `../compare_submit_atimes.py` compares its
atime.txt with this run's on the 201 product rows of readset-job.tsv at M. It prints `equal`, or each product path that
moved, changed size or is missing from either record; a malformed input refuses with rc 2.
