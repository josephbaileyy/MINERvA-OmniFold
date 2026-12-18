# Mutant run 2 at 41beef8b — BASELINE STOP (0 of 97 run)

- Command: `python3 -I -B mutants_s3_fetch.py <scratch>/mutants.json` at 41beef8bcdc391480cfc4daf5c6cba63ee4946bd (nice 19,
  threads 1, `timeout 900`). This is the FC2 re-run after run 1. ops gave its OK at e99b35d2 and again at 41beef8b. The gate
  (cov2d's heavy pid gone) opened at 23:49:50Z. The run started at 2026-12-17T23:50:03Z.
- Result: rc 3 at 2026-12-17T23:50:17Z. One baseline test failed, `test_the_port_diff_is_current`, so no mutant ran:
  `mutants.txt` (the runner's JSON record, kept as text) and `log.txt`.
- Cause: 41beef8b added the mutant G_MODE_WORLD_WRITE (asked for by the director) to `mutants_s3_fetch.py`, which is ported
  file 5 in `port-vs-f1copy.diff`. The committed diff was not regenerated, and the test suite was not run before the
  commit because a heavy slot run was live (FC1: no overlap). The test caught the stale diff, as designed.
  <!-- absence-ok: a record of this lane's own skipped step before a commit, not a claim that a result does not exist -->
- Fix (same commit as this record): `make_s3_fetch.py --diff` regenerated (+1 line, 2 hunk headers). Tests: 86 OK
  (2026-12-17T23:50:34Z–23:50:48Z); `make_s3_fetch.py --check` OK. No fetch, unpack, launcher or generator byte changed.
