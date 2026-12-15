# Stage mutant runner: the fleet-power mirror (DIR-RULING-MIRROR-FLEETPOWER-20261214)

These are baseline-only runs (`--only __baseline_only__` selects no mutant), on omni-fleet (Linux), at main
8dddd1e057835d1b092cffc4fa487af0c3576c09. The stage directory is identical to main's. Interpreter /usr/bin/python3 3.12.3, nice 19,
BLAS threads 1.

| file | runner | result |
|---|---|---|
| `baseline-before-fix.txt` | main's runner (its mirror copies only this directory) | CRASH before any suite: `fill_embeds.py` cannot load `../../../../../../../../docs/orchestration/fleet-power/render_power.py` from the temp copy. Fails closed: an exception, rc 1, nothing counted. |
| `baseline-after-fix-all-suites.txt` | fixed runner, all five suites | rc 2, BASELINE rc=1 (10 errors). All 10 are the Launcher suite calling macOS `getconf DARWIN_USER_TEMP_DIR`; the same 10 fail in the live tree on Linux. That is the row-11 port in power-predicate's portability PR, not the mirror. |
| `baseline-after-fix-nonlauncher.txt` | fixed runner, `--suites Tape,PutTable,Lstat,Generator` | **BASELINE rc=0 OK** |

**The fix.** `copy_dir()` now puts this directory at its repo-relative path inside the temp base and copies
`docs/orchestration/fleet-power/` WHOLE beside it.

**Counting.** An anchor that does not apply prints `ANCHOR-MISSING` and counts as a SURVIVOR, never as killed.

**The gates runner** (`../../gates/mutants_f0_gates.py`) does not load render_power. Its baseline passes on the fleet
with `~/miniconda3/bin/python3` (3.12.16, numpy 1.26.4; /usr/bin/python3 has no numpy): `--only G1-seed-not-cut`
gave BASELINE rc=0 and 1/1 killed.
