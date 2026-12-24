# Test D: result

science, 24 December 2026. PRELIMINARY. **`review` got the same numbers with their own program.** Rules: D-RULES.md (71a8c88b…). One run, both controls passed: d-1.json (57e1e597…). The test is closed.

## Answer
**Passed back through our simulated detector, MINERvA's published muon result misses our counts by more than twice the statistical uncertainty in 16 of 205 bins. With our flux integral instead of theirs, it's 36.** So the 1.2% between the two flux integrals decides on which side of the limit (20 bins) the result falls, and the note prints both numbers.

| fold | bins beyond 2 statistical uncertainties | mean squared difference | against the limits (20 bins; 1.296) |
|---|---|---|---|
| **MINERvA's flux (main number)** | **16** | 1.62 | bins: within our limit of 20; squared difference: above |
| our flux | 36 | 2.81 | both above |
| scaled to the measured total (recorded only) | 14 | 1.49 | bins: within our limit of 20; squared difference: above |

Chance alone gives about 9 bins, and 16 or more in 2.6% of cases. So 16 is within our limit, but still somewhat more than expected. For comparison, from T1: our summed result 97, the separate 2D result 36, our binned IBU 2.

## Which sentences
From RUN-SENTENCES.md (6225ef9e…): the number sentence with **N = 16 and N′ = 36 with our flux integral**, then the text for "N is not above the limit": "The mean squared difference is still larger than chance would give."

## What it doesn't show
- **Whether MINERvA's result fits MINERvA's own counts.** They used another simulated response and background, and counted signal events differently.
- **Which result is closer to the truth.** The 2 bins of our IBU are mostly built in, because it was fitted to these counts.
- The main choice favours MINERvA's result. It was fixed before the count, but at a time when I knew that our counts lie 0.96% above the fold.
- Nothing about the sixteen cells or the hadronic spectra.
