# Do the note's sentences rest on bins with a large model error? Rules

tier3-design, 24 December 2026, for the director's three questions. **Written before the calculation.** It adds to RULES.md and RULES-SPECTRA.md and changes nothing there.

**Seen before:** all results of the counts, including which bins are missed and by how many σ. **Not seen:** any error compared with an effect that the note describes, the size of these effects in the two-dimensional spectra at 139.57 MeV, and the parts of the uncertainty in (E_avail, q3).

## A. The sentences
All in Sec. 5.2, about version 2's result over the starting simulation ("ratio"). The program works them out by the same definitions as `make_values_projection.py`.

| | what the note says | the effect |
|---|---|---|
| **A1** | at E_avail 0.4 to 0.8 GeV, the trend of the ratio toward larger q3, from the first bin that isn't hatched to the last | last ratio − first ratio |
| **A2** | the same row: the ratio at the first bin | ratio − 1 |
| **A3** | below E_avail = 0.4 GeV, our result is above or below the simulation, all W | that region's ratio − 1 |
| **A4** | the W interval that holds most of the difference below 0.4 GeV | the difference there, over the simulation in that interval |
| **A5** | above E_avail = 1.5 GeV, the largest ratio in (E_avail, W) | ratio − 1 |
| **A6** | the share of the cross section with E_avail above 1.5 and W above 1.8 GeV | our share − the simulation's |
| **A7** | the shares with E_avail below 0.4 GeV and q3 from 0.4 to 0.6 and from 0.6 to 1.2 GeV/c | the same |

## B. The comparison
For each truth, the same quantity is formed from the unfolded result and from the truth, both over the same simulation. **The model error of the sentence is unfolded − truth.** Its size is compared with the size A of the effect in our data.

| over the nine changed truths (four generators, four shapes, the tilt) | reading |
|---|---|
| the error is at most A/2 for all | **stands** |
| above A/2 for some, never as large as A | **weakened** |
| at least A for some | **not safe:** in that test, the unfolding alone is off by as much as the effect |

- **Printed for each truth,** and the reading also without GiBUU's two truths, because they are farther from the simulation than our data. No other truth is left out.
- **The trend (A1) gets a second look:** by the note's own rule (every step goes the same way, and last − first is more than twice its uncertainty), does the unfolded result show a trend where the truth has none or the opposite one, or lose one that the truth has?
- **The place (A4, A5):** in how many truths does the unfolded result name another bin than the truth does?
- A6 and A7: the note claims no difference there, only values with uncertainties. So the error is compared with the uncertainty of the share: at most half of it "stands", up to all of it "weakened", more "not safe".
- **"Not safe" doesn't mean wrong.** The tests show what the unfolding can do, not what it did to our data.

## C. Why GENIE is missed in (E_avail, q3)
For both GENIE truths, the bins above σ are compared with all bins of E_avail × W:
- **the error is large** if its median there is more than 1.5 times the median in E_avail × W;
- **the uncertainty is small** if its median there is less than 2/3 of the median in E_avail × W;
- both, or neither, can hold. For each part of σ (`sigma_by_block`), the two medians are printed side by side. The part that is missing is the one with the largest drop in squared size.

## D. Which bins
For each full generator: the missed bins with their edges, error, σ, share of the true cross section and simulated events; the counts with and without the three hatched bins.

**Versions:** the errors come from the 135 MeV version, the effects from version 2. **Prints** ratios of version 2 to the simulation where the note prints them too, no cross section.
