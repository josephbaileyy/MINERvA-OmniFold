# The version 2 assembly at definition 139: the real runs (2026-12-23)

**Accepted: `real-2`.** The assembler and the independent checker both ended with 0. The checker passed all 56 arrays. The director gave
one GO for each run. The result itself is closed until the director's V2-OPEN: nobody has opened it, and this folder holds no value of it.

| Run | Main | Assembler | Checker | assembly.npz |
|---|---|---|---|---|
| `real-1` | 7d186e55974abdf0a672978c6c8ba77d85333844 | 0 | **1** | fcebc01f2cbb02d2cdd35cc063afd59c71adaa230da80ef699e580e77cd49ecb |
| `real-1-check` (checker alone, on `real-1`) | the same | | **1** | the same |
| `real-2` | 5293bc715bf9e6a294e8376b78751a0a20f84897 | 0 | 0 | 6a47fe0df2efba7bbb402601e718bccdb4cac2d4f43ec035bd76a7002d295c88 |

`real-2`'s other files: assembly.json 42e1e9d44edf9f40df238252a0f5a726484a108a2dd0bda538acf2da945c5609, inputs file
b9434f1a0c42c5abdfe0419046085194d5d02f4b69d80e72b5529e2bc658b6b5 (the same bytes as `real-1`'s). It has 2,266 members: 2,000 replicas, 80 seeds,
175 universes, 10 laterals and the central. Every step ran on OpenBLAS's Zen kernels with one thread (the `v2_run_zen` lines).

## The two failed checks

1. **`real-1`'s own check failed because of the launch script.** Lines 37 and 39 of `run_assembly.real-1.sh`
   (sha256 d97c51d7b9fc66018862972683bfc6e47770c27946f4e4ec23afce1e594ae5b6) gave the checker assembly.json where it wants assembly.npz. It
   stopped before it compared anything. The rehearsal had missed it, because a rehearsal's assembly is the .json. The fixed script had sha256
   d52f12966bd6e9bd74f2212b81a6f18fc1196f79cc847ce438690fc17e84f00c, and `test_checker_call.py` tests the call.
2. **`real-1-check` then failed on two arrays,** C_e and C_total: they were not exactly symmetric. The assembler's general matrix product left
   a difference in the last digits. PR #2714 writes each block's lower triangle over its upper one. No tolerance changed.

`real-2` is the whole assembly again with that change (`run_assembly.real-2.sh`, sha256
33f8fd8706bec310affaa2ccc6592db04a679b240f7bb204ffbc9e9d70e4b3ca). `comparison.txt` compares it with `real-1`, array by array, against a
limit of 1e-13 set beforehand: pass. Three arrays differ, by at most 1.3e-16 (the Flux block, C_e and C_total). The others are equal.
`real-1` and `real-1-check` are kept unchanged.

## Files

| File | What it is |
|---|---|
| `real-1-run.txt`, `real-1-check-run.txt`, `real-2-run.txt` | exit codes, start and end (UTC), the processor lines, time and memory |
| `real-1-SHA256SUMS.txt`, `real-1-check-SHA256SUMS.txt`, `real-2-SHA256SUMS.txt` | the sha256 of every file of each run |
| `mk_assembly_inputs.py` | wrote the inputs file, for both runs |
| `run_assembly.real-1.sh`, `recheck_assembly.sh`, `run_assembly.real-2.sh` | the launch scripts, as they ran |
| `compare_assemblies.py`, `comparison.txt` | the comparison of the two assemblies |
| `test_checker_call.py`, `test_launch_joint.py` | the launch scripts' tests |
