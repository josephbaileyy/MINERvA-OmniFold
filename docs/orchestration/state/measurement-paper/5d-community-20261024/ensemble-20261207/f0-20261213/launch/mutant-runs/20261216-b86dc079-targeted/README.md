# F0 step-4 FC2 targeted rerun at b86dc079 (2026-12-16, fleet): the four d0ed0b84 survivors, fixed

- **Head:** b86dc07992b6294debe04dd61fd0f73e0a229827 (pushed; lane/eav139-f0-step4-20261215), tree clean before each runner and after the run. The head moved from d0ed0b84 after the GO: survivor fixes (8446e686a), a merge of main (9a92fe7a3), KI-137 (b86dc079). Ops was told the new sha and the diff's relevance before this ran.
- **Authority:** FC2 (a targeted rerun of a survivor fix is pre-authorized inside its GO), within the ops slot GO of 2026-12-16 (D17), fleet slot 2, serial. START/END to ops.
- **Run:** `chain.sh.txt` (chain pid 2764732), 08:37:27Z–08:49:27Z, the full run's chain with only the runner lines, caps and output names changed. Its third comment line still lists the full run's counts (a leftover of that edit; the runner lines are what ran). Each runner: `TMPDIR=/home/agent/.t-eav139 OMP/OPENBLAS/MKL_NUM_THREADS=1 timeout <cap> nice -n 19 ~/miniconda3/bin/python3 -I <runner>`, mirrors only. `slot-log.txt` holds the START, END and census lines (each census found only the launching shell, whose own command line matched the pattern: no runner).
- **gates** (`../../gates/mutant-runs/20261216-b86dc079-targeted/gates-targeted-run.txt`): `--only P1-pack-unbounded`. BASELINE rc=0, **P1 KILLED, 1/1**.
- **launch** (`launch-targeted-run.txt`): `--only S9-mode-name,U1-quota-nine-fields`. LIVE and BASELINE rc=0, skips=0, **S9 and U1 KILLED, 2/2**.
- **connect** (`connect-targeted-run.txt`): `--only __baseline_only__` (no mutant: F7-newline-walk was dropped as equivalent, so the list is 53). LIVE and BASELINE rc=0, skips=0.

With the full run at d0ed0b84 (`../20261216-d0ed0b84/README.md`: gates 134/135, launch 88/90, connect 53/54), every mutant in the three lists is now KILLED: gates 135/135, launch 90/90, connect 53/53.
