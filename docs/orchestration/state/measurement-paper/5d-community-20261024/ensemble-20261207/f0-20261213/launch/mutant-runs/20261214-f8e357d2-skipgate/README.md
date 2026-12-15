# Skip gate at f8e357d2: baselines and the no-.git plants (2026-12-14, omni-fleet)

These are baseline-only runs (no mutant) at f8e357d269f24eb6095646da496507fa2a73e3c6, tree clean. That head is the read-2 fixes (33c377db) merged with
origin/main; the merge changed no BOUND file and nothing under fleet-power/ (fill --check OK; LOGIN-PINS OK).

- Interpreter: /usr/bin/python3 3.12.3.
- Settings: nice 19, OMP/OPENBLAS/MKL threads 1, TMPDIR=/home/agent/.t-eav139.
- Each runner first runs the live tree's suite, which sets the skip bar: the reasons, not only the total.

| file | command | start / end (UTC) | rc | result |
|---|---|---|---|---|
| `launch-baseline.txt` | `tests/mutants_f0_launch.py --only __baseline_only__` | 15:40:57 / 15:41:46 | 0 | live 0 skips; mirror 0 skips; OK |
| `launch-plant.txt` | `tests/mutants_f0_launch.py --plant-no-git` | 15:41:46 / 15:42:35 | 2 | the mirror without .git FAILS (the pin filler refuses; 2 failures) and stops |
| `connect-baseline.txt` | `tests/mutants_f0_connect.py --only __baseline_only__` | 15:42:35 / 15:43:08 | 0 | live 0 skips; mirror (a real git repository) 0 skips; OK |
| `connect-plant.txt` | `tests/mutants_f0_connect.py --plant-no-git` | 15:43:08 / 15:43:28 | 2 | BAD: 12 power-predicate skips (all launcher tests), against 0 in the live tree, and stops |
<!-- absence-ok: 'no mutant' scopes a baseline-only run, not a claim that a result does not exist -->
