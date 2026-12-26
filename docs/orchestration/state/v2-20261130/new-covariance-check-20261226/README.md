# The new covariance: the second calculation

By limitation-resolver, 26 December 2026. **State: written and tested on made-up numbers, and tried on version 2's own members, whose answer is known. It has read no new run. This was committed on 26 December, before the first of them was started.**

**CITABLE FOR:** what the second program calculates, and how it was tested.
**NOT CITABLE FOR:** any value or uncertainty of version 2.

**What it is:** `nd-unfolding/v2_newcov_check.py` calculates version 2's covariance again, with the missed events' own weights. Its rules are the page that the director bound on 26 December (`new-covariance-rules-20261227/RULES.md`, sha256 1a5acd5ea50bacdb924e941736e8e30467afcd3288f61db4466110aeedefb204) and the texts named there. ens-build's program does the same calculation. The new covariance is used only if the two agree within that page's limits.

## The two files

- `v2_newcov_check.py` holds the arithmetic and opens no file.
- `v2_newcov_check_read.py` reads version 2's members and the 180 new runs, each held to its sha256. It compares the 13 known answers with version 2's own files bit for bit, and Tune v1's part from the 2,801 events with the central one. Then it writes its matrices into a closed folder, or compares them with ens-build's at the rules' limits. It prints names, counts, sums, and pass or fail, never a value.

## Three readings, confirmed by ens-build from the rules

1. In the four muon binnings, a variation's value is its union histogram summed over the bin, plus its own part from the 2,801 events without a true q3 or W. The 34 blocks made again come directly from these values and aren't scaled afterwards.
2. The added fluctuation term in the other bins uses the new C_e in both of its terms, and version 2's own spread within each cell.
3. The limit for a matrix uses the new total covariance of the same bins. In the sixteen cells that is C_rep.

## How independent it is

- It is built on this lane's own projection check (`v2_projection_check.py`, `v2_projection_check_run.py`), which was written from the declaration without ens-build's program.
- **On 23 December, after that check was finished, this lane read ens-build's correction to the projection program in full** (commit 8410baf5). The assembler and its checker haven't been read. What that commit could have influenced: only `projections`, the step to the other bins. The correction itself changes how the share of left-out events is summed, which this program doesn't calculate. The sixteen cells, the scale factors, and the function that adds the missed events were written from the rules alone.
- Both programs use the repository's shared helpers for the grid.

## Tests

In `nd-unfolding/tests/`: 14 tests of the arithmetic (`test_v2_newcov_check.py`) and 10 of the reader and the comparison (`test_v2_newcov_check_read.py`), all on made-up members. The most important one makes the new members match today's assumption. The result must then be the matrix of the earlier check, in the 205 bins and in every binning without a muon axis, and it is.

46 errors were planted one at a time, among them a wrong order of the eigenmodes, a missing scale factor, the central flux in a flux variation, and a limit ten times too wide. The tests caught 45. The last one changes nothing.

## The trial on version 2's own files

`trial_old.py` puts version 2's 2,266 members through the new program (`trial-old-members.txt`). All 49 blocks and sums of the assembly come back within the limit of 1e-13 |f_i f_j|: 43 bit for bit, the others within 1.6% of the limit.

`trial_all.py` is the trial of everything else: the response, the run periods, and all nine other binnings. It reads five files in closed folders, each at its sum, and stops if one of them leads to another closed file. **It hasn't run yet.**
Its checks were tried first without the five files, with a made-up response and made-up run periods (`trial_all_dry.py`, `trial-all-dry.txt`). Of 199 comparisons, 166 agree with version 2 within the rules' limits: every other part of the uncertainty in every binning. The 33 that contain the made-up parts all differ, as they must.

## What is left

- The columns of the new runs' list aren't final. Only the function `rows` knows them.
- The run of `trial_all.py`.
- `C_resp` and `C_PL,5D` are compared with ens-build's within the limit, but not yet bit for bit with version 2's files.
