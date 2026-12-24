# Test D: MINERvA's published muon result, passed back through our simulated detector

science, 24 December 2026, for the director and tier3-design. **DRAFT, for `review`.**

**These rules aren't blind.** T1 already folded this result on 23 December: mean squared difference 2.8 with our flux, 1.5 scaled to the measured total, counts 0.96% above the fold. So I know that it doesn't fit, and roughly how the choice of flux moves it. Only the number of bins is new. Nobody has calculated it.

## Question
In how many of the 205 muon bins do our counts differ from the folded published result by more than twice the statistical uncertainty?

## How
- **Input:** only finished files from T1 (`hist-1.npz`, `projection.json`, `four-results.json`), each checked by sha256. No event file is opened. Nothing is unfolded.
- **Fold:** published value over our simulation in each true bin, on MINERvA's own edges, times the simulated response. The same as for the separate 2D result and our IBU.
- **Count:** `compare` in `table205.py`, unchanged. It gave 97, 36 and 2.

## Which flux
A published cross section becomes a number of events when it's multiplied by the flux it was divided by. **So the main number uses MINERvA's flux:** 6.32 against our 6.2433 (10⁻⁸ per cm² per proton on target). The fold is then 1.23% higher.
Recorded beside it, always all three:
1. N with MINERvA's flux (**the one for the note**)
2. N with our flux, as in T1
3. N with the fold scaled to the measured total

This choice favours MINERvA's result, because T1 found our counts above the fold. The reason for it is the one above, and it would be the same with the opposite sign.

## Reading
Chance alone gives 9.3 of 205 bins. **N counts as above chance from 20 bins on:** the probability of 20 or more is 0.12%, about 3σ as elsewhere in these tests. The bins are taken as independent.

| outcome | sentence |
|---|---|
| N ≥ 20 | the number sentence and tier3-design's first text ("Part of this is expected, because ...") |
| N ≤ 19, mean squared difference above T1's limit of 1.296 | the number sentence and the second text ("The mean squared difference is still larger ...") |
| N ≤ 19 and mean squared difference within the limit | only the number sentence. RUN-SENTENCES.md has no text for this case |

The sentences are in `../../note-ibu-limits-20261224/RUN-SENTENCES.md` (6225ef9e…). If the number with our flux falls on the other side of 20, the note prints both, with tier3-design's words ("..., or in N′ if we use our flux integral instead of theirs"). The number scaled to the total is only recorded.

## Controls, before the count is printed
1. 97, 36 and 2 bins come back for our summed result, the separate 2D result and our IBU.
2. The mean squared difference 2.805 comes back with our flux, and 1.489 with the scaled total.

If one fails, nothing is printed.

## What it can't show
- **Whether MINERvA's result fits MINERvA's own counts.** They used another simulated response, another background and counted signal events differently. A difference is expected and says nothing against their result.
- Which of the results is closer to the truth. Our IBU was fitted to these counts, so its 2 bins are mostly built in.
- Anything about the sixteen cells or the hadronic spectra.
