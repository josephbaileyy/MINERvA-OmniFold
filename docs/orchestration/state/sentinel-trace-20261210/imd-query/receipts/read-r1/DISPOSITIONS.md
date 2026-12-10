# Read r1 (Copilot CLI, `--model auto` → gpt-6-luna, at 484fd3fd): dispositions

The read's text is `report.txt` (verbatim) and its run is `header.txt` and `usage.json` (0.83 AI credits, 1 premium
request, 63 s). Fixes are in the commit after 484fd3fd. Each fix has a test and a mutant (`../mutants.txt`).

| # | finding | disposition |
|---|---|---|
| 1 | MAJOR: symlinks in parent directories are followed (lstat and O_NOFOLLOW cover only the last component) | **FIXED.** Q1 refuses unless `os.path.realpath(path) == path`. Tests: `test_Q1_symlinked_parent` (the S1 directory a symlink), `test_Q1_symlink` (now caught by the same check), and `test_Q1_not_regular` (a directory at the file's name, so the S_ISREG gate is still exercised on its own). Mutant m00-series includes the realpath line. Premise on a login node: cov2d's remote.py makes the same realpath test, and it read pscratch from login nodes in the 12-01 probe; it refused only on the DTN, which mounts `/global/pscratch` |
| 2 | no defect found (row alignment, gather, assembly, null conversion) | — |
| 3 | MAJOR: the snapshot is hashed by path, then reopened for ssh stdin; a same-user process could swap it in between | **NOT CHANGED, recorded.** The snapshot lives in a fresh 0700 `mktemp -d` dir. A process running as this user can just as well edit `connect_imd.sh` itself, whose sha the GO names, so the gate does not protect against this threat. `connect_c.sh`, the pilot-c launcher, has the same design and passed its reads. `test_connect_imd.py` now checks that ssh's stdin is the snapshot's inode, not the reader's |
| 4 | MAJOR: the verifier never checks the reader's JSON digest line, so an edited `s.out` passes | **FIXED.** V1 requires the stderr line before `IMD-DONE` to equal `json bytes <len> sha256 <digest>` of `s.out` exactly. Test: an `s.out` with `mc_incoming` 14 → 12 is refused (V1); the other V3 cases re-digest so they still reach V3 |
| 4b | MINOR: the IMD balance skips null FS energies, so a row with a missing energy can pass | **FIXED.** A row with any null FS energy (or a null E_ν) gets no balance (NaN). The rule does not count it, and R5 prints how many such rows there are. Test: a row whose μ energy is null and whose ν_e carries the total is not counted (23 of 24), and a mutant that restores the skipping sum is killed |
