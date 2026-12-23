# The version 2 steps after the assembly: the programs that launch them (2026-12-23)

**Status: rehearsed on made-up files. None of these steps has run on the real files.** Each part waits for the director's GO.

`added_steps.py` holds the order of the steps and their command lines. The real run (`run_added.py`) and the rehearsal (`rehearse_added.py`) both
call it, so what is rehearsed is what runs. Every step is a committed program in a closed folder (`nd-unfolding/v2_closed.py`): its own words go
to a file, and the screen gets names, exit codes, times and sha256.

| Part of `run_added.py` | Steps | It waits for |
|---|---|---|
| `cresp` | the assembly in version 1's layout, then C_resp | the director's GO |
| `periods` | the run-period block | the 5A readout, made from this C_resp |
| `projection` | measure, its independent check, the comparisons, their check, the figure | V_F, and the line "V2-PROJ FIRST NUMBER GO" on main |

The commits that `v2_closed.py` makes inside the closed folder carry the name in that program's fixed settings, not this lane's.

**The closed folder must be `/home/agent/ens-build-closed`.** The assembly's inputs file names its files by relative paths, from three folders below
`/home/agent`. `measure` reads a committed copy of it, so the copy must lie at the same depth. `mk_projection_inputs.py` refuses a copy from
which a file can't be reached at its sha256. The rehearsal uses relative paths too.

## What was rehearsed

`rehearse_added.py` ran every step at full size (2,000 replicas) at commit 2920cdf60fde55d98980eea49e147a49bcc938eb, with the real replay of version 1
inside: every step ended with 0 (`rehearsal-full.txt`; 208 s, 3.9 GB of memory). The members, truths, models and the central are made up there, so the
clone's pins of those files are edited first. The figure was drawn and looked at. Its made-up values say nothing about the real figure's scale.

`test_run_added.py` runs the real launch script through its three parts with the real makers and the real given files. Only the step programs are
replaced, by copies of the rehearsal's outputs (`test-run-added.txt`: pass). It also shows that a wrong processor setting, another assembly, a
wrong sha256, a missing GO file and a GO file without the bare line each stop it.

**Never run in any rehearsal:** the step programs on the real numbers. In particular the converter hasn't read the accepted assembly, which is closed.
V_F's block came from the real `build_block` on a made-up inflation, not from its whole chain.
<!-- absence-ok: it states what this folder's rehearsal covered, not that a result is missing -->

| File | What it is |
|---|---|
| `mk_added_inputs.py`, `mk_projection_inputs.py` | write the inputs files. They hash files and compute nothing |
| `check_projection_inputs.py`, `check_checker_inputs.py` | do the real programs accept the form of the real files? They project nothing and print no value |
| `check_added_inputs.py` | the same question for C_resp's program and the run-period program |
| `form-projection.txt`, `form-checker.txt`, `form-added.txt` | their outputs on the real files: all accepted |
| `test_run_added.py`, `test-run-added.txt` | the launch script's test and its output |
| `rehearsal-full.txt` | the full-size rehearsal's log |
| `unpack_models.py` | unpacked the four model unfolds, at their pinned sha256 |
| `sparse.txt` | the files that the closed folder's clone holds |
