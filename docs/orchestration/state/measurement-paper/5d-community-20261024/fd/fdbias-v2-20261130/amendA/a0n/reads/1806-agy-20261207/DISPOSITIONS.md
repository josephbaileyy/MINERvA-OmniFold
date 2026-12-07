# #1806 second-family read (agy, gemini-4-hydrogen-high): dispositions

Report: `report-agy.txt`, read of the non-test diff at db063cec, committed unread at 41022a2d. **VERDICT: NO BLOCKER.**
There are 4 findings: 2 MAJOR and 2 MINOR. Q1-Q6 found every term of `_coverage_closable` matching the PR body for
run 2, every refusal failing closed, no read route to a product row in the pinned job code, `compare_submit_atimes`
unable to print `equal` for a moved or missing row, and the F5 blocks and refills as described.

Each finding was checked against the code. All four are taken. Per the standing rule (fix now and re-pin with a
record, rather than defer a fix to spare a pin), the code fixes went in, and both connect scripts were refilled for the
new `make_readset.py` sha.

| # | kind | checked | change |
|---|---|---|---|
| 1 | MAJOR | Yes. The Fence hooks only `open`, `os.listdir` and `os.scandir`, and tests `abspath`. The preflight records `deploy` and `ns` but not HERE or the Python prefixes. For run 2: HERE is inside deploy, out and tmp are inside ns, and `PYTHON=/global/homes/...` (`connect-a0cov.sh:76`) holds no product row. The read's Q3 found no other read route in the pinned job code. | **Not fixable for run 2 in code.** The preflight comes from the bound, already-run `a0n_coverage.py`. `cov-run-2/README.md` now has a section, "What the Fence sees". It states the Fence's scope and a condition: before any later entry uses the coverage rule, that job's preflight must record HERE and the three Python prefixes, and `_coverage_closable` must exclude them. The a0n README row points to it, and the PR body's basis paragraph says the same. |
| 2 | MAJOR | Yes, as hardening. Opened paths were compared raw. A root of `/` would have tested `startswith("//")`, which fails open. `cov["code"]` keys and the readset name were not asserted. None of these is reachable for run 2: 206 canonical, distinct paths; roots under /pscratch; both files pinned. | `make_readset.py`: opened paths are normalized, and the check is `q not in opened`. Roots are `normpath(r).rstrip("/") + "/"`, so `/` covers every path. The block must pin both `a0n_coverage.py` and `a0n_job.py` and name `readset-job.tsv`. The preflight must name non-empty `deploy` and `ns`. 6 new tests, each FAILing on the old code, and 6 own-target mutants. |
| 3 | MINOR | Yes. "self record unreadable" named the run but not the file, for a JSON, decode or OS error. | `_sha`, `_read` and `_json` helpers: every read failure says "self record unreadable: <run>: <file>: <error>". Other errors, such as a malformed table entry, still refuse and name the run. test_f2 now asserts the file for a bad JSON and for a tracked file gone from the tree. Its new mutant is `f3-read-unnamed`. The PR body's two quoted refusals now match the code verbatim. |
| 4 | MINOR | Yes. An empty readset blob (`head, *body`) and a non-ASCII digit (`int`) raised ValueError, so exit 1, not a refusal with rc 2. Both failed closed. | `compare_submit_atimes.py`: an empty readset refuses ("header absent (empty file)"); digits must be ASCII; `main` also catches ValueError, which covers UnicodeDecodeError. 1 new test, which ERRORs on the old code. The PR body and both READMEs now say it prints each product path that moved, changed size or is missing. |

Non-test bytes changed: `make_readset.py` (cfdeb553… -> a14bf96a…), `compare_submit_atimes.py`, `connect-a0cov.sh`
(1c57d291… -> 0c346b5b…) and `connect-a0n-job.sh` (6faaea5e… -> 55675e86…). In each connect script only the
`make_readset.py` FILES_SHA line changed (fill, then check: rc 0 for both). Also changed: the a0n README and
`cov-run-2/README.md`. Neither connect script runs again without a new binding and GO (the director, 2026-12-07).
