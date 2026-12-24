# 2k job root cleanup (DIR-RULING-2K-ROOT-CLEANUP-1218)

**Retired 2026-12-23 (the director, STOP-FILE-1223): `k2-root-cleanup.sh` refuses on line 2 and must not be started again.**
Hashes and test results below are those of the script that ran, without that line; `cleanup_tests.py` needs those bytes.

The 2k connect's job root is fixed (`eav139_2k_prep_connect.sh:40`, `ROOT=/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215`),
and its submit deploy step (`:390`) refuses if that root exists. Failed job 63390091 (FAILED 3:0 on 2026-12-18, C-DEF
refused before any prep step) left the root in place: the deploy clone at e32cf894, `out/` with 7 entries, and the slurm
logs. `k2-root-cleanup.sh` removes that one literal path, so the job-2 submit after #2290 can deploy.

The director's ruling (2026-12-18): (A) accepted, gated like order3's `cleanup-r7`; (B) adding it to ops' delete list is
NO; (C) changing ROOT is NO. The director gets the sha and the diff before it runs.

## Gates
- **Local:** `CLEANUP_GO=DIR-GO-2KROOTCLEAN-YYYYMMDD`; `EAV139_COV2D_ACK=ACK-COV2D-…T……Z` (cov2d's window for this
  connect); the fleet power predicate. Exactly two args.
- **Remote, before any removal:**
  - squeue shows no `eav139_` job.
  - sacct for 63390091 is exactly `63390091|eav139_pvl139|FAILED`.
  - The root, `deploy/` and `out/` are directories, not symlinks.
  - The top-level entries are only deploy, out, job-63390091.out/.err and binding-files.sha256.
  - deploy HEAD is e32cf894.
  - The sorted `out/` listing has the sha256 (9ba4926a…) of the fetch receipt's `out-listing.txt` sorted the same way.
    That receipt is at 7c144022 on receipts/2k-prep-job-20261218 (PR #2286).
- **After:** `rm -rf --` of the literal root, then a check that it is absent.

Usage: `plan`, `dry OUT`, or `run OUT`. Exit codes: 0 OK, 2 usage, 3 local gate, 6 connect, 7 remote refusal.

## Tests
`python3 -I -B cleanup_tests.py k2-root-cleanup.sh <new dir>` makes no NERSC contact.
- **Remote half:** the plan body run against a fake root, with squeue and sacct stubbed. The `out/` pin is kept real.
  - Pass cases: dry and run (the run case checks that a symlink target outside the root survives).
  - 17 refusal cases, each in both modes, checking the exit code and that nothing was removed.
- **Local half:** a stub `ssh` first on PATH.
  - 10 refusal cases: usage, the GO token (including order3's token), the ack, OUT exists; each checks that ssh was never called.
  - One dry run checking the single ssh argv and that stdin equals the plan body.
  - The remote rc mapping 7→7 and 255→6.
- **Results:** `tests-ea2fe9b9.txt`, 55/55. `hand-mutants-ea2fe9b9.txt`: 8/8 hand mutants of the remote checks were killed
  by their behavioural cases (driver: `hand-mutants.py.txt`).

## Receipts
`receipts/<dry|run>-<UTC>/` holds the OUTs, committed as they come.
