# The three unfolding programs on the same simulated data: result of 26 December 2026

**By:** ibu-chi. Rules: `../RULES.md`, sha256 abbb157899e60c2f90b0dc42093ddd5be1902a2cf63281d3b5081fb887561ab6, bound by the director on 26 December. Programs: commit 3d881be6a67430f7a058c57008d2f5ad8807dee3. Each step ran once, 08:43Z to 09:50Z, on omni-fleet.
**Simulation only. CITABLE FOR:** what `../RULES.md` allows. **NOT CITABLE FOR:** a physics result.

| question | result | row of the outcome table |
|---|---|---|
| Controls | same seed: 1.5e-14 at most; another seed: 5% at most, so the comparison sees a difference | both as required |
| 1. General program against October's 2D driver | central 1.3e-13, weights 5.2e-15, momentum 5.0e-15 at most | within 1e-8 in every bin |
| 3. Changed `s5c_unfold.py`, five variables | same bytes in all three cases, both controls right | all bytes agree |
| 2. 5D program with two variables against October's 2D driver | table below | all four: like another seed, but not small against the statistical uncertainty. **The director decides** |

**Question 2 in numbers** (relative differences; in brackets the limit)

| comparison | mean absolute difference | common shift | over the statistical uncertainty: mean (0.1) | largest (0.5) | largest difference |
|---|---|---|---|---|---|
| central, 16 pairs | 0.34% (0.53%) | −0.05% (0.11%) | 0.22 | 0.91 | −2.9%, pT bin 1, p∥ bin 1 |
| two replicas | 0.60% (0.81%) | +0.13% (0.23%) | 0.39 | 1.46 | +4.6%, pT bin 1, p∥ bin 14 |
| event weights | 0.35% (0.53%) | +0.01% (0.22%) | 0.43 | 2.91 | +4.9%, pT bin 1, p∥ bin 1 |
| muon momentum | 0.31% (0.53%) | −0.04% (0.22%) | 0.31 | 1.28 | +4.8%, pT bin 1, p∥ bin 1 |
| *two seeds of October's program, six pairs* | *0.35%* | *0.07%* | *0.34 to 0.43* | *1.29 to 2.32* | *+7.3%, pT bin 1, p∥ bin 1* |

- October's program misses 0.1 and 0.5 against itself, with another seed. With 3 million simulated events the training scatter is that large, so this comparison couldn't show that a difference is small.
- No reported bin was empty, and none was left out.

## Events without a true value: the share is too large
`make_sim.py` finds 2,801 such events in the whole file, 1,755 of them selected. They are 0.01% of all, but they crowd into a few bins (`events-without-a-true-value.json.txt`):

| bin | share of the true events | over the statistical uncertainty |
|---|---|---|
| pT bin 1, p∥ bins 13, 14, 15, 16 | 18%, 29%, 32%, 22% | 7.7, 8.6, 12.4, 1.2 |
| pT bin 2, p∥ bins 14, 15, 16 | 1.5%, 7.1%, 5.8% | 0.6, 4.2, 1.1 |

The limit was 0.01; 36 of the 205 bins are above it. So the rules' second case holds: before the 2D run the missing events are added to the shifted files, and the director decides about the weight variations.

**A correction to the rules' text:** it says that all event-weight variations keep the central weight for these events. By the code that is true only for the detector variations (`s5p_input_dumps.py`). The files with version 2's other weight variations have a row for each of these events (`s5p_universe.py`, `check_alignment`). Whether the weights in those rows are right has not been checked.
