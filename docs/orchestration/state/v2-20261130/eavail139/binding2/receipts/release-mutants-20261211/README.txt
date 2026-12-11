Binding 2 release mutants, run 2026-12-11 by eav139, with mutants_eavail139_b2.py's own main and the table filtered
by name (subset.py.txt, run as: python3 -B subset.py BINDING_DIR TARGET OUT.json NAME,NAME,...).
- subset1 (harness at ef6a8da8): ratio 6/11 killed, make 9/15 killed. Every miss was a harness or test defect:
  - the wrapper did not record subTest outcomes;
  - a test-name collision;
  - two crash-shaped cases.
  All are fixed at 235aac85.
- subset2 (at 235aac85): the 11 that subset1 did not kill: ratio 5/5, make 6/6 killed.
- subset3 (at 96a56b18): fill, 24 (the 18 release mutants and the 6 diag anchors moved by the release edit): 22/24
  killed. Both misses were test defects, fixed at the next commit:
  - RL_TOOL_UNPINNED survived because the test looped over RELEASE_FIXED, the list the mutant edits; the test now
    names the ratio tool;
  - RL_SPENT_DROPS_DIAG errored because the rig copied the diag row only through the mutated list.
- subset4: those 2, both killed.
Totals: ratio 11/11, make 15/15, fill 24/24 killed.
- subset5 (at cdf90b55574f203b2fffb79dde1b39b7d66bdbcb, 2026-12-11T08:14:27Z to 2026-12-11T08:47:15Z, ops-director slot, serial, nice 19, BLAS 1):
  the 17 mutants for reads 1-4's fixes (RL1-RL4): ratio 3/3, make 3/3, fill 11/11 killed. The tree was clean after
  the run. bc105e83's commit message said "two more are equivalent"; that was withdrawn at 050744cc. No RL mutant
  is equivalent.
Totals: the 42 release mutants and 17 read-fix mutants are all killed (ratio 14, make 18, fill 35).
