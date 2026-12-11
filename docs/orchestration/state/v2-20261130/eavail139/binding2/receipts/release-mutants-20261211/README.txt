Binding 2 release mutants, run 2026-12-11 by eav139, with mutants_eavail139_b2.py's own main and the table filtered
by name (subset.py.txt, run as: python3 -B subset.py BINDING_DIR TARGET OUT.json NAME,NAME,...).
- subset1 (harness at ef6a8da8): ratio 6/11 killed, make 9/15 killed. Every miss was a harness or test defect:
  - the wrapper did not record subTest outcomes;
  - a test-name collision;
  - two crash-shaped cases.
  All are fixed at 235aac85.
- subset2 (at 235aac85): the 11 that subset1 did not kill: ratio 5/5, make 6/6 killed.
- The fill subset (24) follows in fill.json when it completes.
