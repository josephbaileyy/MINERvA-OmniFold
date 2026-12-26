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

`trial_all.py` is the trial of everything else: the response, the run periods, the total in the sixteen cells, and all nine other binnings with every part of their uncertainty (`trial-all-runs.txt`). **All 199 comparisons pass.** The largest difference is 8% of its limit.

- **Scaling:** version 2 scaled the 34 blocks by f/g in the four muon binnings, and the new rule doesn't. The trial scales them only for this comparison. The events that the new rule adds are checked for the central value only: histogram plus events gives f, to 8% or less of a limit of 1e-3.
- **It ran four times.** Two runs stopped before the comparison, because a list led to closed files that the director hadn't yet allowed. The third had one comparison over its limit. That was a mistake in the trial: version 2 stores the run-period matrix as a fraction of f, and the trial took it as absolute. `why_periods.py` shows this from public files, on the diagonal. The fourth run has that one line corrected. No limit and neither covariance program changed.
- **Closed files:** the trial reads six, each at the sum that the director allowed. `try_look_ahead.py` tests that it stops at any other.
- **Before the first run,** the checks were tried with a made-up response and made-up run periods (`trial_all_dry.py`, `trial-all-dry.txt`): the 33 comparisons that contain them all failed, as they must, and the other 166 passed.

## What is left

- The columns of the new runs' list aren't final. Only the function `rows` knows them.
- The real run reads the same six closed files. The public files that the lists name in a closed checkout are then given to it from the public repository through `--places`.
