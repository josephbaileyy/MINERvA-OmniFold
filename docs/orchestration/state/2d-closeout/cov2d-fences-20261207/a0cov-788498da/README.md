# cov2d fence and windows for LR's A0 coverage job (fdb_a0cov), 2026-12-07

<!-- absence-ok: this README records fence verdicts and the director's account of a refused launch, each with its source file -->

These are cov2d's records for limitation-resolver's A0 coverage connects at M `788498da18e6db105d3befa68043701c6df342b8`
(launcher `connect-a0cov.sh` sha256 `13d618e844697a5b2f8d1180cd923a514a896625d2083e8147096a834a98f491`). The director asked
for them to be committed "in your lane's receipts with the next commit".

## Fence
- `fence_a0cov.py` (sha256 `4ce3a0af…`) is the full read-set fence at M. It checks LR's 206-row read set against the 36
  cov2d-protected paths, their ancestors, `cov2d_protected_paths`, and the atime-named tracked files.
- `fence-out-788498da.txt` (sha256 `26e73885…`) is its output, with verdict CLEAR. The director accepted it.
- The R2 GOs changed only one launch input: the submission log, written from the git object
  `a0n/job-run-1/submit/FDB_A0N_LOG.txt` at M (sha256 `61263aec…`). That log is a local file. The launcher reads it at
  :112-115 and :212 and appends to it at :188 and :323, so it adds no NERSC read, and the fence stands unchanged.

## Windows
Every guard run has its output (`guard-*.txt`) and its wrapper log (`wrapper-*.log.txt`). The guard is rev 9
(guard-main `b9e72cd3…`); it refuses on any unended row unless that row is an exempt pair.

| token | GO | guard | released | use |
|---|---|---|---|---|
| ACK-COV2D-FDBA0COV-20261207T055556Z | …-FDB-A0COV-13d618e8 | CLEAR login39 05:56:00Z | 05:59:02Z | LR's launcher refused rc 5 ("unlogged fdb_a0 jobs": the log pointed at an empty file); no job |
| ACK-COV2D-FDBA0COVR2-20261207T055916Z | …-13d618e8-R2 | CLEAR login34 05:59:22Z | 06:22:05Z | submit rc 0, job 62792852 |
| ACK-COV2D-FDBA0COVFETCHR2-20261207T062205Z | …-FETCH-13d618e8-R2 | CLEAR login23 06:22:09Z (job terminal) | 07:41:26Z, unused | LR stalled at a session limit; the window expired at 07:22:05Z |
| ACK-COV2D-FDBA0COVFETCHR2B-20261207T074126Z | …-FETCH-13d618e8-R2 | CLEAR login33 07:41:30Z | 07:43:13Z | fetch rc 0 |

The submit and fetch results are LR's, and LR committed them unread in its own lane.
