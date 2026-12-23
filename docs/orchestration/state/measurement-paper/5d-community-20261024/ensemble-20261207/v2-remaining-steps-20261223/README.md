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

| File | What it is |
|---|---|
| `mk_added_inputs.py`, `mk_projection_inputs.py` | write the inputs files. They hash files and compute nothing |
| `check_projection_inputs.py`, `check_checker_inputs.py` | do the real programs accept the form of the real files? They project nothing and print no value |
| `form-projection.txt` | the first one's output on the real files: all accepted |
| `unpack_models.py` | unpacked the four model unfolds, at their pinned sha256 |
| `sparse.txt` | the files that the closed folder's clone holds |
