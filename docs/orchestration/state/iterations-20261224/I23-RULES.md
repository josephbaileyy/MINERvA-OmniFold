# Tests I2 and I3: does our OmniFold stop early when the truth is known?

science, 24 December 2026. **DRAFT, for `review`.** Simulated data and the present estimator's settings only. No conclusion about the choice of the estimator. The director has approved both.
**Known beforehand:** I1 ("partly"); from the note's records, the median errors of the I2 runs against iterations (some truths get better, W3 and part of q3 worse); from OUTCOME-20261119-ibukt-a2, the numbers of bins within 2% for I3. Neither X (I2) nor ρ (I3) has been calculated.
**An older result on main answers part of I2** (gbdt/REPORT.md, E6; found on 24 December, after the first draft of these rules, whose limits are unchanged). With the present settings, two other known truths were folded with weights per event in 10,499 fine reconstructed cells, after 5, 15 and 30 iterations. For a change in E_avail the misfit keeps falling (χ² 368, 238, 164). For the change in q3 it stalls (1260, 1031, 987). So "depends on the truth" is what I expect, and `q3` is one of my four. New in I2: `w3`, `gibuu` and `w1`, and the two sets in which our own data misfit.

## I2. Five observables: the misfit to the counts against iterations
- **Files:** `operands.npz` (61c32477…, on main): results after each iteration for four known truths (`w3` up to 200, `gibuu` and `w1` 40, `q3` 30) and for the unchanged simulation (200). They have no noise, but they include the background and the correction for missed events (gbdt/REPORT.md, line 214). The simulated events of the 135 MeV event file give the response; measured events aren't used.
- **Fold:** each simulated event gets the factor of its true cell, result over simulation. The truth is folded in the same way. Two sets: the sixteen reported cells from the 32 true cells (H2), and E_avail × W from its 42 true cells. Inside a cell the simulation's shape stays. Events outside the five observables' range keep factor 1, in both sets.
- **X(k)** = Σ (fold of the result after k iterations − fold of the truth)² / e², with T1h's relative statistical uncertainty per bin. X is the **misfit from the cells:** what the wide true cells can show for as many counts as ours. The truth's own shape inside a cell is left out, so X is a lower estimate of what the counts would show.
- **Reading, for each set:** the four truths' change from X(5) to X(20).
  | outcome | reading |
  |---|---|
  | X(20) at most half of X(5) for at least 3 of 4 truths | **for these truths, five iterations stop early** |
  | X(20) at least 80% of X(5) for at least 3 of 4 | **more iterations don't help for these truths** |
  | otherwise | **depends on the truth** |
  Half of X means only 30% less misfit, because X is a square. Beside it stands whether X(20) is at most L, so whether the result then fits.
- **A truth with X(5) at most L** (36.2 and 72.0, T1h's limits) already fits after five iterations. It counts for neither row, and with fewer than 3 truths left the reading is "too few truths miss".
- **Beside it, without a reading:** X after 0, 1, 2, 5, 10, 20, 30, 40 and 200 iterations, as far as they exist, and X(5)/X(0). For our data that share is 25% in E_avail × W, but with weights per event instead of factors per cell. The two aren't directly comparable, so they aren't put side by side in a result.
- **Controls:** (a) the fold of the unchanged simulation gives T1h's selected signal in every box; (b) the unchanged simulation, unfolded, stays at X ≤ L after 5 iterations; (c) every truth has X(0) ≥ 2 L, otherwise it's left out and named. If (a) or (b) fails: stop.

## I3. Muon bins: OmniFold against IBU for the same truths
- **File:** `ibukt-readout.json` (dfae50f5…, on main): the errors in 205 bins, five draws each, for OmniFold after 5 iterations and IBU after 5 and 10.
- **Truths:** `genie_mec`, `nuwro`, `bump`, `tilt`. Not `nominal` (nothing to recover) and not `within_plus`, `within_minus` (they change the shape inside the bins).
- **Share left over, ρ:** a result that has gone only part of the way from the simulation to the truth has the error ρ · (simulation/truth − 1). ρ is fitted over the 205 bins; ρ = 0 means fully recovered. Each bin is weighted with the inverse spread² of the five draws, averaged over the three results. The uncertainty of ρ comes from the five draws.
- **Reading:** "OmniFold lags" for a truth if ρ(OmniFold, 5) − ρ(IBU, 5) is at least 0.05 and at least 3 times its uncertainty, with the draws paired. "IBU lags" the other way round.
  | outcome | reading |
  |---|---|
  | OmniFold lags for at least 3 of 4 truths | **with a known truth, OmniFold gets less far than IBU in the same five iterations** |
  | IBU lags for at least 3 of 4 | **with a known truth, IBU gets less far than OmniFold in the same five iterations** |
  | one of the two lags for one or two truths, or they differ in direction | **depends on the truth** |
  | neither lags anywhere, and the difference plus 3 uncertainties is below 0.05 for all four | **no sign that OmniFold lags** |
  | neither lags anywhere, but the uncertainties are larger | **can't tell** |
- **The 3 uncertainties are weaker than they sound:** with five draws, chance alone exceeds them in about 5% of cases (review). The limit of 0.05 and "3 of 4 truths" make up for it.
- **Beside it:** ρ for all three results, each with the share of the errors that it describes. ρ sees only errors that point back to the simulation.
- **Control:** IBU after 10 iterations has ρ no larger than IBU after 5, within 3 uncertainties, for all four truths. If not, ρ doesn't measure what I think: stop.

## What neither can show
- What happens with our own data. That waits for the choice.
- **Whether fewer missed counts means being closer to the truth.** The note's records show truths for which more iterations make the result worse.
- **What more iterations cost in noise:** the runs of I2 have none.
- Why OmniFold lags, if it does: few iterations, small trees, or the correction for missed events. That's I4's question.
- In I3 the inputs differ a little: OmniFold had cleaned counts, IBU a plain subtraction.
