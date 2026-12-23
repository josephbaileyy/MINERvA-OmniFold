# Wording fixed before the final read of the missed-event test
By bias-plan, 2026-12-23, before any result was opened. AGREED: by the director (2026-12-23T14:49Z) for the sentences on the substitute; by tier3-design (2026-12-23) with the check and the added sentence below, which are now in. It changes no rule and no verdict of the declaration; it says what is written beside Part B's verdict.

## Why
In each of the 67 variations, some fine cells use the declared substitute error sum (declaration, section 3, "Part B's error bar"): 41 to 3,264 cells, 1,621 on average, of the grid's 65,856.
- The substitute is never smaller than the sum it replaces. It counts squares over all true events, not only over the missed ones.
- So Part B's error bar h can only be too wide.
- **But the noise that is subtracted from B_tot can then only be too large, so the reading b can only be too low.** This can favour "works". With made-up numbers, one case that is "doesn't" with the right noise becomes "works" with a noise that is far too large.
- I told the director on 2026-12-23 that the substitute "can only make Part B's error bars larger". That is true of h, but it left out b.

## What can be said without a new calculation
The reader already prints b, h and b_raw (the total before the subtraction) for each of the 16 cells. The substitute doesn't change b_raw. With the right noise, b would lie between the printed b and b_raw, and h would be at most the printed h. So, whatever the substitute did:
- a cell that says "doesn't" stays "doesn't" (b - h is above 1%);
- a cell that says "works" stays "works" if b_raw + h is under 1%.
Checked on 20,000 made-up sets of numbers, no exception.

## The sentences, beside Part B's verdict
> In every variation, some fine cells (41 to 3,264 of 65,856) use the declared substitute error sum, because the missed events' own sum came out negative. The substitute is too large, never too small. It can make a reading b too low and its error bar h too wide.

Then exactly one of these:
- if every cell that says "works" has b_raw + h under 1%, or no cell says "works":
> This doesn't affect any cell's "works" or "doesn't": they hold for any smaller noise too. It may have turned other cells into "can't tell".
- otherwise:
> For [the cells], "works" depends on the subtracted noise: without the subtraction, b_raw + h is [values], not under 1%. For these cells the substitute may have decided the word.

**In both cases this follows** (tier3-design's check, next section):
> The missed events' sums are differences of two larger sums that agree only to 4.3e-4. In other fine cells the sum may therefore be too small, and the error bar too narrow. This test did not measure by how much.

The verdict of the declaration is reported unchanged in both cases.

## tier3-design's check: could other sums be too small?
Whatever made the missed sum negative in some cells could make it too small in others without making it negative. Those cells aren't counted. The argument above doesn't cover them.
- **Few missed events in a cell:** harmless. tier3-design's estimate is at most about 0.5% of the variance.
- **Slightly different weights of a detected event in the two files:** could matter. tier3-design set the limit 1e-5 without knowing the values: if one of three controls is larger, the sentence above is added.

| Control in Part B's log | Largest deviation |
|---|---|
| completeness_max (event completeness) | 0.000433280733 |
| proxy_weight_max (central proxy event weights) | 5.95639818e-08 |
| proxy_fine_max (central proxy fine totals) | 0.000433281447 |

**Result: two of the three are above 1e-5, so the sentence is added.** The largest is 4.3e-4. All three are inside the declaration's own limits. They test only the central weights; a mismatch in one variation alone would not show.
Source: receipt 1aac70ffeda9e981bb3b8f00ffae54242b1c12e1, partb.log.

## CA's missed events
The controls' log counts 116,803 missed events left to the regressor, summed over CA's 8 runs. The declaration asks for their weight. That is in the products, and the reader prints it by cell.
