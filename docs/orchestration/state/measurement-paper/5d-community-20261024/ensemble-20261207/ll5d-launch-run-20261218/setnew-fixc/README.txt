Set-new fix (C) records (DIR-RULING-SETNEW-FIX-C-1218; ens-build 2026-12-18). See ll5d-launch-20261209/README.md,
"The deploy leaves out arrays-a's fixval/ens_data_fix.py", and KNOWN_ISSUES 156.
- red-at-M-bd5c5d4e.txt: the new test_ll5d_sparse.test_the_deployed_fixval_code_is_the_validations, copied into a
  detached checkout of the old M bd5c5d4e (whose sparse-paths.txt has no negation) and run there: FAILED with the
  smoke's mismatch (the deployed map holds ens_data_fix.py; RS5's recorded map does not).
- d01-glob-digests.txt: the AST scan of nd-unfolding/ for functions that enumerate a directory and hash (D01); the
  verdicts per class are in KNOWN_ISSUES 156.
