# Test I1: does OmniFold's muon misfit look like that of an IBU stopped early, bin by bin?

science, 24 December 2026, asked by the director. Written before the calculation.
**Known already:** T1's summed numbers (mean squared difference 7.9, 2.8 and 0.5 for my own IBU after 1, 2 and 10 iterations; 3.39 for the separate 2D OmniFold result, 8.98 for the summed one) and review's cosines between the misfit patterns (0.75 for summed, 0.73 to 0.87 for separate 2D). So this isn't blind.

- **Input:** T1's finished sums only. No event file, no unfolding of anything new: T1 already calculated this IBU for 1 to 20 iterations.
- **Compared:** the folded separate 2D OmniFold result with the folded IBU after k iterations, k from 1 to 10 in steps of 0.1 (between two iterations the folds are mixed linearly).
- **D(k)** = mean over the 205 bins of (OmniFold's fold − IBU's fold)² / e², with T1's e of the separate 2D result. Data noise cancels, because both used the same counts.
- **Reading,** with G = OmniFold's own mean squared difference from the counts (3.39):
  | smallest D(k) | reading |
  |---|---|
  | at most 20% of G | **holds bin by bin:** OmniFold's result is close to an IBU stopped at that k |
  | at least 50% of G | **doesn't hold bin by bin:** only the summed number lies between |
  | between | **partly** |
- **Beside it, without a reading:** the cosine of the two misfit patterns at that k, and the same for the summed result.
- **Can't show:** why, and nothing about more iterations of OmniFold or other settings.
