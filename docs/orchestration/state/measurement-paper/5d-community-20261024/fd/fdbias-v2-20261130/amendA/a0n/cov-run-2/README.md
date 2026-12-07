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

## Open records

`submit/OUT-submit/atime.txt` and `fetch/OUT-fetch/out/atime.json` are this run's atime records. They are not in
`../make_readset.py`'s SELF_RECORDS, which names job-run-1 only, so the fence refuses at any later M until an entry
for run 2 is added. Measured on this branch with both records tracked: `job_fence_check.py` rc 3, "atime hits
(211)", every hit in these two files, protected hits 0. This branch must not merge to main before that entry lands.
