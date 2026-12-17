# Targeted mutant run at ace54bde (eav139, 2026-12-17): the D01 Features fix

- Head: ace54bdecf1549e53a523c229c4aec922a6ef5c4 (lane/eav139-potread-features-20261217, pushed). It is the D01 fix:
  the read-back accepts Features exactly `gpu` or `gpu&a100` (Perlmutter's real form, receipt 3a52e673), with its tests
  and mutants. The tree was clean before and after the run.
- Authority: ops GO, FLEET slot 1, FC1 light, targeted. Ops judged targeting fine for a Features-only change. It was
  a PRE-READ run: it counts as the FC3 run only with the director's waiver.
- Command, in this package, detached, nice 19, OMP/OPENBLAS/MKL threads 1, `timeout -k 30 1200`:
  `python3 -I tests/mutants_potread.py --only G1-iris-cpu-balance,G2-iris-cpu-row-printed,G3-argv-cpu-account,`
  `G4-argv-cpu-constraint,G5-argv-no-gpus,G6-features-unchecked,G7-tres-unchecked,G8-qos-debug-accepted,`
  `G9-features-prefix,G10-features-real-form-refused,G11-features-any-gpu-compound,G12-features-a100-prefix`
  (one line, no spaces). pid 303205.
- Result: `MUTANTS killed=12/12 survivors=-` (`targeted-run.txt`). Wall time 13:37:25Z to at most 13:46:03Z (a
  `kill -0` waiter on the recorded pid saw it exit). No timeout kill. The runner's own exit code was not captured;
  its last line is the verdict.
- Gates: LIVE and BASELINE both rc 0. Ran counts live/copy: 27/27, 54/54, 29/29. Skips 0 and 0 by reason.
- Scope: all 12 GPU re-bind mutants. G6 and G9 are re-anchored on the new gate; G10, G11 and G12 are new. The other
  108 mutants were not re-run here. Their anchors are unchanged (all 120 are unique), and the change touches only the
  Features gate, the fake's Features value and the Features refusal test.
