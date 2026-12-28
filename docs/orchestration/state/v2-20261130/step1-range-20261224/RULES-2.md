# Simulated events outside the window: the whole effect, direct and indirect. Rules, before the runs

science, 24 December 2026. 135 MeV simulation only, no measured event. Limit of 0.1 and the first two controls: the director, 24 December, before any run. The eight further controls: `review`'s proposal; **the director's yes is needed before the runs.** Nothing here enters the choice of the estimator.

## Question
RULES.md counts what the selected simulated events outside the window can lose themselves. They can also act on others: step 1's trees put them into the same leaf as events inside, and the missed events are predicted from them. How much does our result change if these events are treated as missed?

## Runs
Truth GiBUU, split of its first closure seed: one half of the simulation is unfolded, the other half with GiBUU's weights is the "measured" sample, cut to the window, with expected values (no noise, no background). Present learner settings, 5 iterations. Four runs that differ only in which selected simulated events count as missed:
- **S:** none, as in our programs.
- **S′:** those outside the window.
- **K1, K2 (controls), and only if S′ is above the limit somewhere K3 to K10:** as many events from inside the window, chosen at random (generator seeds 1 to 10), with the same total weight within 2%.

The controls are needed because our trees react to tiny changes of the input, so S and S′ differ even if the window doesn't matter.

## Reading
For every printed bin of version 2 that has an uncertainty: x = (run − S)/S, divided by the bin's relative total uncertainty σ. The bins and σ come from the same table as in RULES.md (bins.tsv, 102fd6cc…). The runs are summed over the unfolding's grid; three pT edges there differ slightly from the printed ones (0.07, 0.33, 0.47 instead of 0.075, 0.325, 0.475), so a printed bin takes the grid cells whose centre lies in it. x holds the direct loss too: it is the whole effect.
- **|x(S′)| ≤ 0.1 in every bin:** "the whole effect, direct and indirect, is below the limit". No further run.
- **|x(S′)| > 0.1 in any bin:** "above the limit somewhere", and before anything else is read the eight further controls K3 to K10 run. Then one number per run is compared, M = the largest |x| over all printed bins:
  - **M(S′) larger than M of all ten controls:** "above the limit and above the controls": the release waits; the director hears it at once. If the window had no effect, this would happen by chance in 1 of 11 cases.
  - **otherwise:** "above the limit, within the controls": the trees' known sensitivity; the numbers go to the director, who decides.

**Why not two controls, spectrum by spectrum** (my first version): with no effect at all S′ would be the largest of three in every third spectrum, so in one of eleven spectra almost surely.

Beside it, without a reading: the bins above the limit; the largest and the rms of |x| per run and spectrum; every iteration.

## What it can't say
- It is one truth, one split and the 135 MeV simulation. Version 2 has another energy scale and its own events, with noise and background.
- The controls show how much our trees react to a change of this size, not whether that reaction is acceptable.
- The learner here is run in its repeatable mode and uses all events for its bin edges; our programs don't. That changes the result by about as much as the controls do, not the question.

## Controls (each stops the program)
1. Input files, bias2's and CAUSE2's programs by sha256.
2. With r = 1 and the same half as "measured" sample, one iteration of S gives unfolded / truth = 1 within 10⁻² in every (E_avail, W) and (E_avail, q3) bin with at least 10⁻⁴ of the cross section.
3. Weights finite and not negative; predicted factors at or below zero are set to zero and counted, more than 1% of the missed events stops the program.
4. S′ and the controls leave out the same number of events, at least one, and the total weights agree within 2%.

## Price
About 12 minutes per run with 5 threads, about 55 minutes for the four, about 100 minutes for the eight further controls, at most 12 GB. Needs ops' slot. No further run starts if it would end later than 80 (150) minutes after the start; `timeout` at 90 (165). An incomplete output gets no reading.

**Output:** cross section per fine cell. A cell can hold a single event, so the file stays in the hub.
