# Mutant run at 9f6089fd (eav139, 2026-12-16): the GPU re-bind

- Head: 9f6089fdd581e922308ee245c3fe4b8dd08c11a7 (lane/eav139-potread-gpu-20261216, pushed): the GPU re-bind of the
  login (m3246_g, exact gpu_debug / Features=gpu / gres/gpu:4 read-back), its tests and mutants. The tree was clean
  before the run and after it (`slot-log.txt`).
- Authority: ops GO, FLEET slot 1, serial, nice 19, BLAS=1, mirror only, timeout 5400 s; D17 exempt
  (DIR-RULING-D17-POWERPRED-EXEMPT-20261216); self-gated on another lane's slot-1 process, which ended at 19:16:23Z.
  `chain.sh.txt` is the chain that ran (gate loop, head and clean-tree checks, runner, peak-process sampler).
- Result: `MUTANTS killed=117/117 survivors=-`, rc 0. Wall time 19:16:24Z to 20:27:43Z. 117 KILLED lines, none
  SURVIVED or SKIPS-CHANGED. Peak processes in the runner's session 8; no files left under TMPDIR.
- Gates: LIVE and BASELINE both rc 0. Ran counts live/copy: 27/27, 53/53, 29/29. Skips 0 and 0 by reason, so 0
  power-predicate skips.
- The re-bind's mutants are all KILLED: L10, L24 and L26 (re-anchored) and G1-iris-cpu-balance through
  G9-features-prefix (new). The new G1 shares its prefix with the older G1-fill-validate-skipped; the full names are
  distinct, which is what the runner requires.
- Ops noted another lane's one-process job overlapped about 19:16:51Z to 19:18Z. In that window only the LIVE and
  BASELINE suite runs were going, and both passed. No kill in the run is a timeout: each is a named failing suite, and
  G1-fill-validate-skipped fails on the fill DRIFT check, as in the ac587067 receipt.
