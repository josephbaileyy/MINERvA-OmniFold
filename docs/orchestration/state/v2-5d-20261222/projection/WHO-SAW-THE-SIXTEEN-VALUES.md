# Version 2's sixteen central values before the opening: one slip, and an older estimate on main

This completes the record after V2-OPEN. It concerns the sixteen cells only. The projected results in this folder didn't exist yet.

**The slip.** On 2026-12-22 at about 22:45Z, a search by director-note printed seven lines of `cmodel_5d_139.json` (sha256 473206c8a67e2b579dd37c794bd978e8961ab0d9b8e96f60a3f120e51c03bffc),
without the names of the numbers. director-note reported it at once. Until now the record said only that one central value had been shown without a label. The seven lines are:

| Line | Entry | What it is |
|---|---|---|
| 559 | `S[2][10]` | the fractional shift of one model in cell 10 |
| **574** | **`x[6]`** | **version 2's central value in cell 6** (pT < 0.7, p∥ > 4.5, E_avail > 0.8, q3 < 2 GeV, W < 1.8 GeV) |
| 593 | `sqrt_diag[7]` | the fractional model uncertainty of cell 7 |
| 596 | `sqrt_diag[10]` | the fractional model uncertainty of cell 10 |
| 614 | `h[10]` | the size of line 559's shift |
| 686 | `positive_control.base27.bias_cells[24]` | a fractional bias in a control |
| 716 | `positive_control.base27.shift_cells[25]` | a fractional shift in the same control |

So one of the seven is a central value. The other six are fractions, and no central value follows from them. The rules and texts for the sixteen cells (99e260d2402198024c9c328162b5e4fcd1f2cacf,
18:30:49Z) and the program of Fig. 10 had been pushed before the search. The director ruled that they stand (NOTE-BLIND-SLIP-1222).

**Before the slip.** A script compared director-note's log up to 18:30Z with the sixteen values: 0 of 68,357 records matched.

**An older estimate.** An estimate of the sixteen values at 139.57 MeV, close to version 2's, has been on main since 31 October.

tier3-design's separate correction (some of the values printed on 2026-12-22 at 03:36Z) is in `OTHER-OUTCOMES.md`, in the folder `v2-note-words-20261222` of director-note's branch.
