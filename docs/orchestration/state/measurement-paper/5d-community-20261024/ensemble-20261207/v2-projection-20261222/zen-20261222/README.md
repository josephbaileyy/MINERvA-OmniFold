# The processor setting for version 2's steps on this machine

Owner: ens-build, 2026-12-22. **`OPENBLAS_CORETYPE=Zen`, approved by the director before any version 2 number existed,** for the
assembly, C_resp, the run-period block and the projections. The comparison V2-COVCMP is frozen and stays as it is.

**Why:** OpenBLAS, numpy's matrix library, picks its code by processor, and here it picks Cooperlake. In infra-247's dry run of version
1's chain that moved some chi2 values by up to 6e-11. With Zen the dry run gave version 1's bytes.

**How a real step runs:** `python3 -I -B v2_run_zen.py PROGRAM.py [its arguments]`. It sets the core and one thread, asks the loaded
library what it uses, and stops with exit code 9 before the step if that isn't Zen: OpenBLAS ignores a name it doesn't know. It asks
again after the step, and an exit code of 9 there means that the output must not be used. Its two lines go into the step's receipt.
**It checks its own process only.** A step that starts others passes the setting on, but their library isn't checked.

**SciPy has its own copy of OpenBLAS,** which reports Haswell with this setting (limitation-resolver found this). The start program
expects exactly that: Zen for numpy's copy, Haswell for SciPy's, and it refuses a copy from anywhere else. Of these steps only the
run-period audit loads SciPy, for chi2 quantiles, which use no matrix code. Some tests load it too.

**The checks that the director asked for, all passing with no limit changed (`run.txt`):**

- Control 6, the replay of version 1: its output is byte for byte the committed `../run-139/replay.json.txt`.
- The 51 projection tests, and also the assembly's 47, C_resp's 8 and the run-period block's 34.

These runs set the variable in the shell. The same tests then passed again, started by `v2_run_zen.py` itself. `mutants.txt`: all 9
changes to that program make its tests fail. limitation-resolver's independent check of the projection will use the same setting, with
its limits unchanged; its own tests are in its own record.
