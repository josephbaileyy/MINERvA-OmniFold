# Version 2's result file `R.npz`, `nd-unfolding/v2_result.py` (infra-247, 2026-12-22)

`fd_gencmp139.py` (`defs`, `native`, `ch`) and `fd_g_predictions139.py` take version 2's result as one file: `f`, and the covariance with and
without the run-period block. No program wrote it. **Not run on version 2's files:** they don't exist yet, and the director's go-ahead for the
first number comes before that.

It has to exist before `first-without`, because that run makes Stage G on the predictions, and the predictions need `defs`. But the block it
needs was only made inside `cpl-chain`, which comes after `first-without`. So there are two parts:

1. **The run-period block alone.** `fd_chain_profile.py run … cpl-block -- …` starts the unchanged tool's own `block` step with the profile's pins and
   all its controls. `cpl-chain` later makes the block again from the same files; the two `cpl_block.npz` must be the same bytes.
2. **`v2_result.py`** copies `f` and the matrix with the block from `cpl_block.npz`, and the one without it from `cresp.npz`. It computes nothing
   for the file. It refuses unless the block's readout names this block and this C_resp and passed every control, the two matrices differ by the
   block to 1e-12, and `fd_gencmp139.py` accepts the file. It prints only the sha256.

**On version 1's files** (this machine, OPENBLAS_CORETYPE=Zen, one thread):
- `cpl-block` gives version 1's `cpl_block.npz` byte for byte: d9aa32fdb64357760348c9ccbc32fbea81d517f0f0786eedf17ab4946eaca59f.
- The three arrays of the `R.npz` made from it equal those that `fd_gencmp.py` itself uses for version 1, to the last bit.

**Tests:** `python3 nd-unfolding/tests/test_v2_result.py`, 6 tests; 15 broken copies, all caught (`mutants-v2-result.txt`). The driver's new command: 2 tests,
4 broken copies, all caught (`mutants-driver-153-156.txt`).

LR's comparison takes the same file; LR gets its sha256 once it exists.
