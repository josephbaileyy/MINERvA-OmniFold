# #1806 second agy read (gemini-4-hydrogen-high): dispositions

Report: `report-agy.txt`, a read of the non-test diff db063cec..57e73985, committed unread at 015e8f05. **VERDICT:
BLOCKER FOUND.** There is 1 BLOCKER and 1 MINOR. Q1: read 1's findings 1-4 are all CLOSED. Q3: condition (a) is met.
Grandfathering is an entry field with no job-id test, and the legacy_preflight basis text matches a0n_coverage.py:84-85,
run 2's preflight and connect-a0cov.sh:76. Q4: no other new fail-open path, swallowed error or weakened check.

| # | kind | checked | change |
|---|---|---|---|
| 1 | BLOCKER (i), (ii) | Yes. `posixpath.normpath("//foo") == "//foo"`, so a root of `//<component>` passed `isabs` and the filesystem-root test, and excluded no single-slash row. The job's own `abspath` and its Fence keep `//` too. Not reachable for run 2, whose roots are single-slash and in normal form. **cov2d found the same defect in its review of 57e73985, and the director ruled it in before this report was read.** | Already fixed at 1d11fb89, which this read did not see. A root must equal its normpath and start with exactly one `/` ("is not in normal form"). Rows are compared in canonical form (`_canon`: normpath, then one leading `/`), so a `//a/b` row is `/a/b`. Tests: the 7 root cases, and the `//` spelling case. Mutants: `cov-roots-normal-form-dropped` and `cov-canon-is-normpath`. A third read checks this delta. |
| 2 | MINOR | Yes. The comment above SELF_RECORDS (make_readset.py:68-69 at 57e73985) named only the deploy and job roots. | The comment now names deploy and ns, here and the Python prefixes (unless legacy_preflight is stated), canonical rows, and the root rules (absolute, normal form, not `/`). This is a comment-only change, but it moves make_readset.py's sha, so it is now 6bdd1239…. Refilled (check rc 0): connect-a0cov.sh 949e6e40…, connect-a0n-job.sh 9d2913a2…, FILES_SHA line only. |
