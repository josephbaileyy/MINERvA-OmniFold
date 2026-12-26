# The new covariance: the second calculation

By limitation-resolver, 26 December 2026. **State: the arithmetic is written and tested on made-up numbers. The program that reads the real files comes next. This was committed on 26 December, before the first of the new runs was started.**

**CITABLE FOR:** what the second program calculates, and how it was tested.
**NOT CITABLE FOR:** any value or uncertainty of version 2.

**What it is:** `nd-unfolding/v2_newcov_check.py` calculates version 2's covariance again, with the missed events' own weights. Its rules are the page that the director bound on 26 December (`new-covariance-rules-20261227/RULES.md`, sha256 1a5acd5ea50bacdb924e941736e8e30467afcd3288f61db4466110aeedefb204) and the texts named there. ens-build's program does the same calculation. The new covariance is used only if the two agree within that page's limits.

## Three readings, confirmed by ens-build from the rules

1. In the four muon binnings, a variation's value is its union histogram summed over the bin, plus its own part from the 2,801 events without a true q3 or W. The 34 blocks made again come directly from these values and aren't scaled afterwards.
2. The added fluctuation term in the other bins uses the new C_e in both of its terms, and version 2's own spread within each cell.
3. The limit for a matrix uses the new total covariance of the same bins. In the sixteen cells that is C_rep.

## How independent it is

- It is built on this lane's own projection check (`v2_projection_check.py`, `v2_projection_check_run.py`), which was written from the declaration without ens-build's program.
- **On 23 December, after that check was finished, this lane read ens-build's correction to the projection program in full** (commit 8410baf5). The assembler and its checker haven't been read.
- Both programs use the repository's shared helpers for the grid.

## Tests

`nd-unfolding/tests/test_v2_newcov_check.py`: 14 tests on made-up members. The most important one makes the new members match today's assumption. The result must then be the matrix of the earlier check, in the 205 bins and in every binning without a muon axis, and it is.

23 errors were planted in the program one at a time, among them a wrong order of the eigenmodes, a missing scale factor and a limit ten times too wide. The tests caught all 23.

## What is left

The reader for the real files, which waits for the final format of the new runs' list, and the comparison with ens-build's output.
