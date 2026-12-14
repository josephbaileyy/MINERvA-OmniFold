# Skip gate at d41b7282: baselines and the no-.git plant (2026-12-14, omni-fleet)

These runs answer DIR-RULING-POWER-SKIP-20261214, rule 1. They are baseline-only runs and run no mutant. Head:
d41b728276b51c59265dc0f7b369133fcdcb4356, tree clean.

- Interpreter: /usr/bin/python3 3.12.3.
- Settings: nice 19, OMP/OPENBLAS/MKL threads 1, TMPDIR=/home/agent/.t-eav139.
- Each runner first runs the live tree's suite, which sets the skip bar.

| file | command | start / end (UTC) | rc | result |
|---|---|---|---|---|
| `launch-baseline.txt` | `tests/mutants_f0_launch.py --only __baseline_only__` | 11:05:51 / 11:07:13 | 0 | live 0 skips; mirror 0 skips; OK |
| `launch-plant.txt` | `tests/mutants_f0_launch.py --plant-no-git` | 11:07:13 / 11:08:14 | 2 | the mirror without .git FAILS: the pin filler refuses a base without one, so `test_fill_check_is_clean` and one more fail (2 failures); nothing run |
| `connect-baseline.txt` | `tests/mutants_f0_connect.py --only __baseline_only__` | 11:08:14 / 11:08:46 | 0 | live 0 skips; mirror (a real git repository) 0 skips; OK |
| `connect-plant.txt` | `tests/mutants_f0_connect.py --plant-no-git` | 11:08:46 / 11:09:06 | 2 | BAD: 11 power-predicate skips (the reason quoted in full), against 0 in the live tree; nothing run |
<!-- absence-ok: 'nothing run' scopes a baseline-only run (no mutant selected), not a claim that a result does not exist -->

The login suite (`test_f0_launch.py`) never runs the launcher, and it calls no fleet_test_support function, so it
cannot take a power-predicate skip. The launcher suite does take them: the plant shows the gate catching all 11.
