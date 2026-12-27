# The new covariance: the second calculation

By limitation-resolver, 26 December 2026, changed on 27 December. **State: written and tested on made-up numbers, and tried on version 2's own members, whose answer is known. It has read no new run, and none had been started when this was committed.**

**CITABLE FOR:** what the second program calculates, and how it was tested.
**NOT CITABLE FOR:** any value or uncertainty of version 2.

**What it is:** `nd-unfolding/v2_newcov_check.py` calculates version 2's covariance again, with the missed events' own weights. Its rules are the page that the director bound on 26 December (`new-covariance-rules-20261227/RULES.md`, sha256 1a5acd5ea50bacdb924e941736e8e30467afcd3288f61db4466110aeedefb204) and the texts named there. ens-build's program does the same calculation. The new covariance is used only if the two agree within that page's limits.

## The two files

- `v2_newcov_check.py` holds the arithmetic and opens no file.
- `v2_newcov_check_read.py` reads version 2's members and the 180 new runs, and compares this program's matrices with ens-build's. It prints names, counts, sums, and pass or fail, never a value.

## What the reader checks

Everything is held to its sha256, and any of these stops it:
1. **The lists,** before any result is opened: the 180 runs with their classes, each once; the job's own table says the same as the list; every step's check passed; no two of the 167 share a file.
2. **The 13 known answers,** before any of the 167 is opened: their cross sections equal version 2's own products bit for bit. Tune v1's sums for the 2,801 events without a true q3 or W are the central ones, in three comparisons per muon bin: the same bins are filled; the sums of the stored weights, the run's and version 2's, equal the central sums to 1e-12; the sum of the unrounded weights equals that of the stored ones to 6.0e-8, the most that rounding to single precision can do (2^-24).
3. **Each file belongs to its run.** The file with the 2,801 events' sums names its run, its product, the two weight files and its flux universe. All five must fit the list and the product's header. The side file must name this product. Two swapped files therefore stop it.
4. **Each flux is the right one:** its mean ratio to the central flux is the one in version 2's own header for that universe, and the 100 fluxes all differ.
5. **No old result under a new name.** The match's report says in which variations the missed events' own weights change nothing. It was made before the runs, and its sum is in the code. There are eight: `EtaNCEL`, `MaNCEL`, `NormDISCC`, `NormNCRES`, both variations of each. Their truth weights and cross sections must be version 2's, bit for bit. In the other 159 both must differ. The number and the names of the equal ones are printed.
6. **The same settings as version 2** in each variation's header: events, background, estimator, iterations, and all weight files except the truth weights.

`make` then writes this program's matrices into a closed folder. Each block that is taken over is first calculated again and held to version 2's within the limit; after that version 2's own bits are used.

`compare` holds ens-build's files against them, at the rules' limits. Every block that is taken over must be version 2's bit for bit, the response and the run periods included. The run periods are compared as the stored fraction of f, before the multiplication. All 34 blocks made again must be there in all four muon binnings.

## The result of 27 December 2026

`members` accepted the 180 runs, with all 13 known answers. `make` wrote the matrices, and `compare` ran once against ens-build's files: **248 arrays compared, none over a limit** (`compare.txt`, `compare-sums.txt`). The director accepted the new covariance on that day. No value had been opened by then.

**What this can't show:** both programs read the same 180 runs and the same inputs, so a fault in those would be in both. One more check of the weights' swap doesn't depend on the comparison: in every cell of the 167 runs, the unfolding's sum of truth weights equals the denominator's, which comes from the other list (`check_runs.py`: the largest |c − 1| is 0).

## The set without the scaling

`nd-unfolding/v2_newcov_check_plain.py` makes the same covariance without the added fluctuation term: the full sum in the sixteen cells, and every other binning. This is the second set that ADDITION-2-main-uncertainty.md asks for; the set with the scaling stays the main one. It reads and checks the members as above. All that the scaling doesn't touch must have the same bits as in the first set, and no uncertainty may be larger than there. `compare` then holds it once against the other program's second projection file, at the same limits. Five tests on made-up members; 20 errors planted one at a time, all caught (`faults_plain.py`, `faults-plain.txt`). **Run once on 27 December 2026: 42 arrays compared, 0 over a limit** (`plain-make.txt`, `plain-compare.txt`). Both programs read the same members, so this can't show a fault in the runs themselves.

## What it doesn't check

- **That the swap of the weights itself was right.** Item 5 shows which weights a run read and that they changed where they should, not that each event got the right one. ens-build's `test_fv_five.py` tests the swap on made-up events.
- **The limit on the correction factor c** (1e-3 in each fine cell, with the one pair of cells) and **the detector variations' event weights,** bit for bit. The runs themselves check both at NERSC (`fv_member.py`), and ens-build's `check_runs.py` checks those verdicts at home.
- **That the runs used the map of this very match.** `check_runs.py` does that.
- **Section 5 of the rules,** the comparison with today's covariance, and with it the `assumed/` matrices in `muon_blocks.npz`.
- The uncertainties by block in the other bins aren't compared one by one, only their total covariance and, in the muon binnings, the 34 blocks.

## Three readings, confirmed by ens-build from the rules

1. In the four muon binnings, a variation's value is its union histogram summed over the bin, plus its own part from the 2,801 events without a true q3 or W. The 34 blocks made again come directly from these values and aren't scaled afterwards.
2. The added fluctuation term in the other bins uses the new C_e in both of its terms, and version 2's own spread within each cell.
3. The limit for a matrix uses the new total covariance of the same bins. In the sixteen cells that is C_rep.

## How independent it is

- It is built on this lane's own projection check (`v2_projection_check.py`, `v2_projection_check_run.py`), which was written from the declaration without ens-build's program.
- **On 23 December, after that check was finished, this lane read ens-build's correction to the projection program in full** (commit 8410baf5). The assembler and its checker haven't been read. What that commit could have influenced: only `projections`, the step to the other bins. The correction itself changes how the share of left-out events is summed, which this program doesn't calculate. The sixteen cells, the scale factors, and the function that adds the missed events were written from the rules alone.
- **On 27 December it read the package of the new runs** (#3004 at ea5c568b), for the files' format: `check_runs.py`, `unpack.py`, `README.md`, and parts of `fv_member.py`. That package makes and checks the runs and calculates no covariance. ens-build's covariance programs for the new runs haven't been opened, only the names of their files and keys are known.
- Both programs use the repository's shared helpers for the grid.

## Tests

In `nd-unfolding/tests/`: 14 tests of the arithmetic (`test_v2_newcov_check.py`) and 20 of the reader and the comparison (`test_v2_newcov_check_read.py`), all on made-up members. The most important one makes the new members match today's assumption. The result must then be the matrix of the earlier check, in the 205 bins and in every binning without a muon axis, and it is.

On 26 December, 46 errors were planted one at a time in the two programs, among them a wrong order of the eigenmodes, a missing scale factor, the central flux in a flux variation, and a limit ten times too wide. The tests caught 45. The last one changes nothing. For the reader as it is now, 70 errors were planted on 27 December (`faults_read.py`, `faults-read.txt`), at least one for each of the checks above. The tests caught 68. One of the other two showed a missing test, a file of a foreign run in an archive; with that test it is caught as well. The last changes nothing: a comparison never returns NaN, it returns infinity.

**A comparison that was wrong, 27 December.** The first real start of `members` stopped at the known answers, before any of the 167 was opened: "Tune v1's sums aren't the central's". The program had compared the run's sums of unrounded weights with sums of version 2's weights, which are stored in single precision, and asked for 1e-12. The made-up runs had no rounded weights, so no test showed it. On the director's word, a small program (`tune_sums.py`, `tune-sums.txt`) then opened only this one file of the new runs. All three comparisons above hold: the stored weights' sums agree to 8.2e-16, and the unrounded ones to 3.5e-8. Their limits were fixed before it ran. The reader now makes these three comparisons, the made-up runs have rounded weights, and 11 errors planted in the new lines are all caught (`faults-tune.txt`). All 80 errors were then planted in the reader as it is now: 79 are caught (`faults-read-tune.txt`). The last is again the one that changes nothing.

## The trial on version 2's own files

**These trials ran on 26 December.** The arithmetic hasn't changed since. The reader has, and its new parts were tried on version 2's own 180 products (`trial_headers.py`, `trial-headers.txt`): the header fields that they need are all there, the 13 known cross sections have the sums that ens-build lists, and the 100 mean flux ratios lie more than 1,000 limits apart.

`trial_old.py` puts version 2's 2,266 members through the new program (`trial-old-members.txt`). All 49 blocks and sums of the assembly come back within the limit of 1e-13 |f_i f_j|: 43 bit for bit, the others within 1.6% of the limit.

`trial_all.py` is the trial of everything else: the response, the run periods, the total in the sixteen cells, and all nine other binnings with every part of their uncertainty (`trial-all-runs.txt`). **All 199 comparisons pass.** The largest difference is 8% of its limit.

- **Scaling:** version 2 scaled the 34 blocks by f/g in the four muon binnings, and the new rule doesn't. The trial scales them only for this comparison. The events that the new rule adds are checked for the central value only: histogram plus events gives f, to 8% or less of a limit of 1e-3.
- **It ran four times.** Two runs stopped before the comparison, because a list led to closed files that the director hadn't yet allowed. The third had one comparison over its limit. That was a mistake in the trial: version 2 stores the run-period matrix as a fraction of f, and the trial took it as absolute. `why_periods.py` shows this from public files, on the diagonal. The fourth run has that one line corrected. No limit and neither covariance program changed.
- **Closed files:** the trial reads six, each at the sum that the director allowed. `try_look_ahead.py` tests that it stops at any other.
- **Before the first run,** the checks were tried with a made-up response and made-up run periods (`trial_all_dry.py`, `trial-all-dry.txt`): the 33 comparisons that contain them all failed, as they must, and the other 166 passed.

## What is left

- `review` and the director read the change.
- The real run reads the same six closed files: two lists, the inflation file and the exposure readout with the members, and version 2's response and run periods in `make`. The public files that the lists name in a closed checkout are given to it from the public repository through `--places`.
- ens-build's covariance program isn't reviewed yet. If a name in its files changes, `compare` changes too, and nothing else.
