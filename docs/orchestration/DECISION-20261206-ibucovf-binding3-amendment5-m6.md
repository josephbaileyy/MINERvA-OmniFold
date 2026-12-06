# DECISION 2026-12-06: IBUCOV-F binding 3, amendment 5 rev 4.3 (the submission-log cap) is bound; M6 replaces M5

**Signed** by the director, 2026-12-06. Joseph may veto it at any time.

**Builds on:** DECISION-20261130c, which makes this the director's; and DECISION-20261205-ibucovf-binding3-amendment5-bound
(M5), which this amends.

## Why

The smoke's local `--check-only` at M5 refused before any contact (21:16:49Z, launcher be91d26b):
`REFUSED: the submission log: REFUSED: ValueError: job 62306686: limit 86400 is outside 1..43200`.
- At M5, `ibucovf_bulk.py` capped every logged row at MAX_LIMIT_S = 43200. Its comment assumed that no logged job asks
  for more than 12 h.
- The real ledger `~/ibucov-data/ibucovf-submissions.log` (sha256 6a21c96b…, 5 lines) holds two COMPLETED 86400 s CPU
  jobs, 62306686 and 62342870.
- Every test log had been invented, so the suites never saw this.
- The defect fails closed: it blocks every connect and cannot accept a wrong result.
- The ledger itself is not edited or filtered.

## What is bound

PR #1752, merge **M6 = `6eff18d03b2749779cb8c8da7e7108c4598f3003`**, on `origin/main`. The director re-hashed these files
at M6 from git objects (sha256 prefixes), all under `fd/ibu-coverage-f-20261128/gpu-bulk/`:
- `ibucovf_bulk.py` `eb006ca0` (was f24548fe);
- the filled `ibucovf_bulk_connect.sh` `1eadc334` (was 79192d7b; only BULK_SHA changed);
- `test_ibucovf_bulk.py` `7141f877` (was 0235151c);
- `mutants_ibucovf_bulk.py` `f2565daa` (was 46945df3; CLASSES adds BulkRev43).

Unchanged from M5: `ibucovf_bulk_connect.template.sh` `3061f85a`, `ibucovf_gpu.py` `e03fc849`, `ibucovf_gpu_connect.sh`
`87d7f8f7`, `make_bulk_driver.py` `4d350d3b`, and both plans. Where the amendment-5 text names the M5 shas, this record
supersedes them.

**The change:**
- `parse_log` caps rows already logged at LOG_MAX_LIMIT_S = 172800, a sanity bound above every recorded row.
- MAX_LIMIT_S = 43200 still bounds the plan and every row `log_append` writes, so nothing submitted can ask for more
  than 12 h.

## Evidence, and the director's ruling on it

- **The director's closure review** of the non-test diff (`5ba6a4f7..2c08c137`) found it CLEAN. Under the stop rule it
  stands in for a read round.
- **Tests.** The bulk suite ran 86 tests, OK, and the GPU suite 93, OK. New tests:
  - the real log's 5 lines, verbatim and marked RECORDED, with their sha checked; log-check gives rc 0;
  - a 172801 s row is refused;
  - log_append refuses 43260 and 86400 s and leaves the file unchanged.
- **Targeted mutants** (`receipts/targeted-a5r43-20261205/`): b-log-limit-off, a43-log-cap and a43-append-cap, 3/3
  KILLED.
  - The first attempt refused on the runner's CLASS-LIST check, before any mutant ran. The runner fix was accepted
    after the fact, with a process note: a changed byte's sha reaches the director before it runs.
- **The pre-submit gate (gate option A1).** Its M5 results stand: GPU 15/15, and bulk 21/51 so far, all KILLED. The
  condition was that all 66 gate mutants' anchors still occur exactly once at M6, with the same (file, anchor,
  replacement). `anchor_check_m6.py` gave 66/66 OK, and its negative control (b-log-limit-off, re-anchored by rev 4.3)
  was flagged RERUN as expected.
- **The gate's remaining 30 bulk mutants** run either at M5 on the laptop, or on NCSA Delta with Joseph's 12-06 OK.
  Delta kills count only if:
  - Delta's baseline is clean on the same suite, with the same classes and test count and none skipped;
  - three mutants already killed on the laptop are KILLED again on Delta, as a cross-platform control;
  - the runner sha and tree are re-hashed on Delta.
  The gate still gates the BULK SUBMIT only.

## Order (unchanged except that M6 replaces M5)

1. The M6 redeploy: launcher sha to the director, cov2d's fence and ack, on AC.
2. Before the smoke launcher is built, its `--check-only` runs against the REAL log at M6, and the output goes to the
   director. Then the smoke, with its fence and ack, and fetch-smoke.
3. The gate finishes with 0 survivors or BROKEN.
4. The bulk submit, with the director's GO and cov2d's fence and ack; then guard rev 7. The NERSC order continues: P,
   rev 7.1, U-A, rev 7.2.

The NERSC cert is valid until 2026-12-07T00:43:43Z (checked locally with `ssh-keygen -L`).

Binding authorizes nothing by itself.

## Disclosure rule

As in BINDING-3, cov2d's condition 3 applies.
