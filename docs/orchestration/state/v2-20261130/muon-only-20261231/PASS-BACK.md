# The new muon-only OmniFold result, passed back through the detector
science, 31 December 2026. PRELIMINARY. One run, all controls passed; the second calculation agrees. Limits and definitions are those of 23 December.

**In short: the new result misses the measured counts as the earlier one did.** No sentence of the note that rests on the earlier numbers changes its meaning; the numbers change a little.

| 205 bins | earlier | new |
|---|---|---|
| missed by more than 2 statistical errors: bins (share of the counts) | 36 (19.4%) | **39 (20.0%)** |
| more than 3 | 12 (5.6%) | 13 (6.6%) |
| more than half of the five-observable uncertainty, with / without the scaling | 34 / 35 | 34 / 35 |
| more than the whole of it, with / without | 14 / 15 | 14 / 14 |
| G, mean squared miss in units of its statistical error (a fit: up to 1.30; a misfit: from 2) | 3.4 (3.389) | 3.4 (3.421) |
| counts over prediction at p∥ 40-60 GeV/c | +14.8% (14.76) | **+14.5% (14.48)** |
| the same at 20-40 GeV/c | -1.8% (-1.83) | -1.9% (-1.85) |
| smooth part of the miss, Q (fits up to 18.2) | 13.2 | 11.9 |
| smooth distance from our IBU (told apart from 36.4) | 12.4 | 11.2 |
| smooth distance from the summed result | 168.4 | 169.1 |

- **By chance alone,** a correct result misses about 9 bins by more than 2 errors, and up to 16 in 97.5% of cases.
- **For comparison, unchanged:** our binned IBU 2 bins, G 0.5; the summed five-observable result, passed back event by event, 97 bins, G 9.0.

## For the note
- Replace: 36 -> 39 bins, 14.8% -> 14.5%, and the row in the table of the passed-back results. G stays 3.4.
- The size rows use the uncertainty of the **five-observable** result, as in the earlier row, not the new result's own.
- **What it means:** the earlier inputs weren't the reason for the misses, because with the new inputs and settings they stay. The cause isn't known.
- **Not to be written:** that the new result is worse because 39 is more than 36 (the bins are close to a limit, and nothing here tests that difference); which result is closer to the truth; that the misses show that its uncertainty is too small.

## Files (this folder)
- `pass-back.json.txt`: all numbers, earlier and new (science's result.json).
- `pass-back-bins.tsv`: the 205 bins. In the data package, columns 6 to 8 are the columns `separate2D_...` of `table205-others.tsv`, in the same order of bins.
- Programs: again2d.py aa47fd07 and, for the second calculation, second.py 7132b5c3. Input: two.side.npz 273309fe. They aren't in this folder.
