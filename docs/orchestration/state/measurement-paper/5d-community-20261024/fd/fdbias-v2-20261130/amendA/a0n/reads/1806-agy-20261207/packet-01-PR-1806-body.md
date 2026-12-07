Records of the A0 ratio-coverage check, plus the fence entry that closes run 2's atime records (director's ruling C,
2026-12-07). Each OUT was committed unread before it was read.

## The records

The launcher was connect-a0cov.sh 13d618e8, at M 788498da.
- `a0n/cov-run-1/submit/`: submit 1, under GO …-13d618e8. It was REFUSED with rc 5: "unlogged fdb_a0 jobs:
  [['62751622', 'fdb_a0n', 'COMPLETED']]". FDB_A0N_LOG was an empty file. No job was created.
- `a0n/cov-run-2/`: run 2, under the R2 GOs.
  - Submit: job 62792852, rc 0.
  - Fetch: rc 0, "RESULT EVIDENCE OK (4 verified)", sacct COMPLETED 0:0 in 78 s.
- The result (`coverage.jsonl`): 11 truths, PASS 10, **FAIL 1: A7_nuwro**. It has 4 required rows with r <= 0
  (r_min 0.0). This is reported under rev 2 §7's failure rule. The director's rulings A and B on it are in #1807's
  thread.

## The fence entry and the coverage rule (`a0n/make_readset.py`)

**Why an entry is needed.** Without it, `job_fence_check.py` gives rc 3 with "atime hits (211)". By file:
- `cov-run-2/submit/OUT-submit/atime.txt`: 206 hits, the whole read set. It is the before-read.
- `cov-run-2/fetch/OUT-fetch/out/atime.json`: 5 hits, the inputs row and the four fine-ρ rows. It is the after-read.
- The union is 206 paths. None of them is protected.

**The entry.** SELF_RECORDS["A0 coverage run 2"] pins job 62792852, the fetch commit, sacct, both atime records, and a
`coverage` block. Every sha was computed by command. The block holds:
- launch M 788498da;
- readset-job.tsv, a0n_coverage.py and a0n_job.py at their pins;
- binding-files.sha256;
- the preflight;
- fence-trips.log and STOP-LINES.txt, each pinned to the empty-file sha.

**The 5 rows the job opens** close by the run-1 rule, unchanged: a before-value and an after-value.

**The 201 product rows close only under a separate, named rule (`_coverage_closable`).** It applies only to an entry
with a `coverage` block. A row closes with no after-value only if every one of these holds:
- each evidence file matches its pin;
- fence-trips and STOP-LINES are 0 bytes;
- atime.json has `moved_undeclared == []`;
- sacct says COMPLETED;
- launch M is an ancestor of HEAD;
- `git show M:` of the code and the readset matches their pins;
- the binding file binds each of those pins;
- the preflight names this job;
- the row is a product row of readset-job.tsv at M, it is not an inputs or fine-ρ path, and it is under neither the
  job's deploy root nor its ns root.

**Why the job cannot open a product row.** The basis is its audit-hook allow-list.
- `a0n_coverage.py:76-77`: the exact paths are the inputs and fine-ρ rows and `/dev/null`. The comment reads "product
  rows are never opened".
- `:78`: the read prefixes are deploy, HERE, sys.prefix, sys.base_prefix, sys.exec_prefix and tmp.
- The shared Fence class is `a0n_job.py:68-110`. Any other read raises, and is written to fence-trips.log. That file is
  pinned empty.

**Measured at this branch** (db063cec, after merging main 652b5564). `job_fence_check.py` gives rc 0: rows 206, atime
files 324, hits 0, self-exempt records 4.
- Hits per self-record file: run 2's submit 206 and fetch 5; job-run-1's 206 and 206.
- The coverage rule closes exactly 201 rows. The before/after pairs close the other 5. The two sets do not overlap, and
  no row is left uncovered.

**A later measured check, at no connect cost.** `compare_submit_atimes.py` compares any later fdb_a0* submit's
atime.txt with run 2's, on the 201 product rows of readset-job.tsv at M. It prints `equal`, or each path that moved.
- It has 4 synthetic tests.
- A self-compare on run 2 gives 201 rows, equal.
- A difference is an incident to the director and cov2d.

## Also on this branch (follow-ups F1-F3, F5)

- **F1:** `fence()` takes no table. It always reads SELF_RECORDS.
- **F2:** an unreadable self record refuses, and names the record.
- **F3:** every self-record refusal names its file. "Fetch commit does not hold" and "differs from the fetch commit"
  are now separate messages.
- **F5:** both connect templates print the submission log's path, its non-empty line count and its sha256 before any
  connect, also under `--check-only`.
  - Refilled: connect-a0cov.sh 1c57d291, connect-a0n-job.sh 6faaea5e. Fill and check both gave rc 0.
  - Only make_readset.py's FILES_SHA line and the F5 block changed.

## Tests

- test_fence_self.py has 15 new tests (main had 10; now 25): one per term, plus
  test_cov_opened_row_listed_as_product_stays_unclosable. mutants_fence_self.py has 14 new mutants (main had 12; now
  26), each with its own target test. A kill counts only if the target test FAILs.
  - `tests-fence-self-5` (at 8b735834): 25 OK.
  - `mutants-fence-self-6` (at b3a7cf2e): **26 of 26 killed by a target FAIL**. The baseline parsed 25 of the 25
    tests that ran.
  - History:
    - Receipt 4 scored 19/26: five mutants had gone stale and two tests were weak. Fixed at 8b735834.
    - Receipt 5 scored 25/26. Its one "survivor" was a runner bug: the target test has a docstring, which under
      verbosity=2 prints on its own line, so the runner's one-line parse never saw the test. Its baseline parsed 24 of
      25 and passed anyway.
    - b3a7cf2e fixes the parse. It also makes the baseline refuse unless the parsed count equals "Ran N", and prints
      UNPARSED for a target missing from the parse. The mutant list is unchanged.
- `tests-compare-submit-atimes-1`: 4 OK.
- Connect harnesses, at 542cd750: `connect-harness-a0cov-3` 25 OK, and `connect-harness-a0n-job-4` 25 OK. Since
  542cd750, only test_fence_self.py and mutants_fence_self.py changed outside receipts and MANIFEST.
- Local CI at db063cec: rc 0, 48 steps, fail=0, from 16:32:57Z to 17:07Z. The head was unchanged and the checkout
  clean after. Main has not moved since 652b5564.

Before merge: cov2d sees the entry and the rule; the director reads it; one second-family read of the non-test diff.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
