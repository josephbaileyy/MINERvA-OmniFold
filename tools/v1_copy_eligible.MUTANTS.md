# v1_copy_eligible.py — mutant record

Run 2026-12-10 by director-note on the hub VM (git 2.39.5, Python 3.12.16).
Script sha256 at this run: `c285d63f6cb5d4bbd1efe5ad1c00cd217992ef0987b0accd37bcceed9ebe399b` (tools/v1_copy_eligible.py).

Each mutant removes one rule from the script's source (the MUTANTS tuple in the script); it must flip at least one
fixture case's verdict. tools/test_v1_copy_eligible.py re-runs every mutant in CI.

```
$ python3 tools/v1_copy_eligible.py --self-test
  ok    10 cases give the expected verdict (eligible, extra-file, resolver-touched, not-a-copy, conflicting, v1-diverged, conflict-markers-committed, merged-no-base, merged-explicit-base, bad-explicit-base)
  caught      mutant 'conflict check skipped' (conflict-markers-committed)
  caught      mutant 'merged-blob check skipped' (resolver-touched)
  caught      mutant 'copy rule ignores main-head' (extra-file)
  caught      mutant 'copy rule ignores v1-base' (v1-diverged)
  caught      mutant 'explicit base not ancestry-checked' (bad-explicit-base)
  caught      mutant 'unlisted file passes' (extra-file)
V1-COPY SELF-TEST :: PASS
```

No mutant for the "B == H" guard (main-base equals main-head): on that input the copy and 3-way rules always reject
too, so the guard only names the cause ("pass --main-base").

First real use: v1 copy dn/v1-aidisc-records-20261210 b36b9a6bbc2262a23e8570517d7984b82ba36064 of main PR #1943 head
bc4d3bf759082f1d10cabf61e38ebffc59dd0fed onto note/v1 07a3c633471b230d266e20f8834ad106ce3f0089:
```
V1-COPY :: FULL-GATES main-base equals main-head bc4d3bf7 (already merged into origin/main?): pass --main-base
V1-COPY :: ELIGIBLE 6 path(s), main-base 4dbc2439: COPY docs/analysis-note/appD_reproducibility.tex, 3WAY docs/analysis-note/check_sec4_receipts.py, COPY docs/analysis-note/main_note.tex, COPY docs/analysis-note/records-move-ledger-20261122.md, COPY docs/analysis-note/sec3_strategy.tex, COPY docs/analysis-note/sec5_xsec.tex
```
