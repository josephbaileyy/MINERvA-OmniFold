# Version 2's result file `R.npz`, `nd-unfolding/v2_result.py` (infra-247, 2026-12-22)

`fd_gencmp139.py` (`defs`, `native`, `ch`) and `fd_g_predictions139.py` take version 2's result as one file: `f`, and the covariance with and
without the run-period block. No program wrote it. **Not run on version 2's files:** they don't exist yet, and the director's go-ahead for the
first number comes before that.

It has to exist before `first-without`, because that run makes Stage G on the predictions, and the predictions need `defs`. But the block it
needs was only made inside `cpl-chain`, which comes after `first-without`. So there are two parts:

1. **The run-period block alone.** `fd_chain_profile.py run … cpl-block -- …` starts the unchanged tool's own `block` step with the profile's pins and
   all its controls. Its control L prints the audit's period offsets and chi2 values. `cpl-chain` later makes the block again from the same
   files; the two `cpl_block.npz` must be the same bytes. Nothing compares them yet: the program that puts each step's output in its place will.
   **Keep this run's directory outside version 2's folder.** Its `cpl_block.json` names its own arguments, so it isn't the chain's file.
2. **`v2_result.py`** copies `f` and the matrix with the block from `cpl_block.npz`, and the one without it from `cresp.npz`. It computes nothing
   for the file. It refuses unless the driver's record says that this directory is one `cpl-block` run of profile v2 that ended with 0, no input
   of the block is version 1's, the block's readout names this block and this C_resp and passed every control, the two matrices differ by the
   block to 1e-12, and `fd_gencmp139.py` accepts the file. It prints only the sha256.

**On version 1's files** (this machine, OPENBLAS_CORETYPE=Zen, one thread; run before the program refused version 1's files):
- `cpl-block` gives version 1's `cpl_block.npz` byte for byte: d9aa32fdb64357760348c9ccbc32fbea81d517f0f0786eedf17ab4946eaca59f.
- The three arrays of the `R.npz` made from it equal those that `fd_gencmp.py` itself uses for version 1, to the last bit.

**Tests:** `python3 nd-unfolding/tests/test_v2_result.py`, 9 tests, one of them a `cpl-block` run on made-up inputs with other digests than version 1's; 22 broken copies, all caught (`mutants-v2-result.txt`). The driver's new command
and its notes: 4 tests, 14 broken copies, all caught (`mutants-driver-153-166.txt`).

A fresh reader found no wrong number and four gaps: a block from a failed run or of version 1 was accepted; a shortened `--out-d` could name
another directory; no test ran `cpl-block` to its end; and nothing compares the two blocks. The first three are closed here.

LR's comparison takes the same file; LR gets its sha256 once it exists.
