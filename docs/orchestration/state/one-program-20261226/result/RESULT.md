# The three unfolding programs on the same simulated data: result of 26 December 2026

**By:** ibu-chi. Rules: `../RULES.md`, sha256 abbb157899e60c2f90b0dc42093ddd5be1902a2cf63281d3b5081fb887561ab6, bound by the director on 26 December. Programs: commit 3d881be6a67430f7a058c57008d2f5ad8807dee3. Each step ran once, 08:43Z to 09:50Z, on omni-fleet.
**Simulation only. CITABLE FOR:** what `../RULES.md` allows. **NOT CITABLE FOR:** a physics result.

| question | result | row of the outcome table |
|---|---|---|
| Controls | same seed: 1.5e-14 at most; another seed: 5% at most, so the comparison sees a difference | both as required |
| 1. General program against October's 2D driver | central 1.3e-13, weights 5.2e-15, momentum 5.0e-15 at most | within 1e-8 in every bin |
| 3. Changed `s5c_unfold.py`, five variables | same bytes in all three cases, both controls right | all bytes agree |
| 2. 5D program with two variables against October's 2D driver | table below | all four: like another seed, but not small against the statistical uncertainty. **The director decided: yes** (below) |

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
- **The size of the refinement matters more than the choice of program.** October's program with 400 trees of 31 leaves against itself with 100 trees of 8, same seed: 0.58% on average and at most −10.3% (pT bin 1, p∥ bin 1); over the statistical uncertainty 0.63 on average and at most 6.0 (pT bin 9, p∥ bin 2). The rules set no limit on it. October's result and version 2 both use 400 of 31, and question 1 was asked at 100 of 8, because the general program can do no other.

## Events without a true value: the share is too large
`make_sim.py` finds 2,801 such events in the whole file: 1,327 have no true q3 and 1,474 no true W. 1,755 of the 2,801 are selected. They are 0.01% of all, but they crowd into a few bins (`events-without-a-true-value.json.txt`):

| bin | share of the true events | over the statistical uncertainty |
|---|---|---|
| pT bin 1, p∥ bins 13, 14, 15, 16 | 18%, 29%, 32%, 22% | 7.7, 8.6, 12.4, 1.2 |
| pT bin 2, p∥ bins 14, 15, 16 | 1.5%, 7.1%, 5.8% | 0.6, 4.2, 1.1 |

The limit was 0.01; 36 of the 205 bins are above it. So the rules' second case holds: before the 2D run the missing events are added to the shifted files, and the director decided about the weight variations (below).

**Two corrections to the rules' text.** It calls them events without a true W, but nearly half of them lack q3 instead. And it says that all event-weight variations keep the central weight for these events. By the code that is true only for the detector variations (`s5p_input_dumps.py`). The files with version 2's other weight variations have a row for each of these events (`s5p_universe.py`, `check_alignment`). Whether the weights in those rows are right has not been checked.

## What the director decided on 26 December 2026
1. **The five-variable program may make the 2D result.** This comparison doesn't show that its difference from October's program is small against the statistical uncertainty: with 3 million simulated events it couldn't, and October's program with another seed doesn't pass that test either. It shows only that the difference looks like that of another seed.
2. **The input files of the shifted and the detector-response versions, the run periods and the detector weights are made again** with only pT and p∥, so that the 2,801 events are in them with the right values.
3. **The model spread's generators have no weight for these events.** They get the average ratio of the other events in the same bin of pT and p∥. That is an assumption, and the record and the text of the 2D result have to call it one.

`s5c_unfold.py` with the change goes to main only after the director has been asked again.
