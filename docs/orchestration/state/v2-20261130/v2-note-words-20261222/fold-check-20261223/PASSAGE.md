# Words for version 2's note: our result doesn't reproduce our own muon counts
By tier3-design, 23 December 2026, for the director (T1-V2-1223). Proposal. `director-note` (placement) and `review` (numbers and facts) read it; their changes are in. `review` has nothing open (hub/review-lane-20261223/REVIEW-t1-passage.md). Science's pages: `hub/science/t1/T1-RESULT.md` 421c7c5c, `TABLE205.md` fbb77e60. I recomputed 97, 59, 27, 13, 2%, the medians and 9.0 from `table205.tsv` 4387b195.

## 1. New paragraph in Sec. 5.1, directly after the one with the separate 2D unfolding and our binned IBU
> \phantomsection\label{sec:results-refold} Our result does not reproduce the muon counts that we measured. We passed it back through the simulated detector and compared it with the counts after background subtraction. They differ by more than twice the statistical uncertainty in $97$ of the 205 bins, where chance alone would give about 9. For the separate 2D unfolding this happens in $36$ bins, and for our binned IBU in $2$. In the median bin, the difference is $2.0\%$ for our result, with a statistical uncertainty of $1.0\%$. We do not know the cause. None of the terms in the reported uncertainties was made for this misfit, and we do not know whether the uncertainties are large enough to cover it (Appendix~\ref{app:muon-comparison-details}).

## 2. New last paragraph in App. A.4
> Section~\ref{sec:results-refold} compares our result with the measured muon counts. For this we gave the selected simulated events the weights of our result and compared their sum with the counts after background subtraction, in the 205 reconstructed bins with the same edges as the reported ones. The uncertainties are the statistical ones of the data and the simulation. The mean of the squared differences, each divided by its squared uncertainty, is $9.0$ for our result. For the separate 2D unfolding and our binned IBU, passed bin by bin through the simulated response, it is $3.4$ and $0.5$. Passed through in the same way, our result gives $9.4$, and $87$ bins instead of $97$. We had set $2$ in advance as the value from which a result does not fit. All three were fitted to these counts, so a small value does not show that a result is closer to the truth. Part of our result's misfit changes smoothly across the bins, and for the separate 2D unfolding we see no clear misfit of this kind. At least half of the smooth part of the difference between these two results goes with our result's misfit. In 27 bins, with $2\%$ of the counts, our result's misfit is larger than the total uncertainty that we report for the true bin with the same edges. Of these, 13 lie at $40\le p_\parallel<\SI{60}{GeV/c}$, where the counts are $15.6\%$ above those from our result and $14.8\%$ above those from the separate 2D unfolding.
>
> This comparison does not test the reported uncertainties. Events move between bins, so a misfit in a reconstructed bin is not the error of the true bin with the same edges. The unfolding and the way back also use the same flux, detector simulation and background, so errors in these need not show up as a misfit. The cause may lie in the classifiers, the background subtraction with five observables, the correction for missed events or the simulated hadron response. We compared only the muon counts, not the hadronic observables.

## 3. Sentences already in the note
| # | where | now | proposed |
|---|---|---|---|
| 1 | 5.1, generated (`agreement_passage`, "agrees" branch) | Our result agrees with the separate 2D unfolding within limits we set in advance. | Our result differs from the separate 2D unfolding by less than the limits we set in advance. (director-note's words) |
| 2 | 6, first paragraph, after "and we give it no significance." | – | Passed back through the simulated detector, the five-observable result does not reproduce our measured muon counts: the differences are larger than the statistical uncertainties allow. We do not know why (Sec.~\ref{sec:results-refold}). |
| 3 | 3.3, "What the results support" | The 2D muon cross section supports a benchmark of the integral with propagated uncertainties, and shape comparisons. | The 2D muon cross section supports a benchmark of the integral with propagated uncertainties. Comparisons of its shape are limited by its misfit to the measured muon counts (Sec.~\ref{sec:results-refold}). |
| 4 | 4.3, end of that paragraph, after the sentence with $\rho$ ("We measure this with ..." must stay next to "keeps part of its prior") | – | On the real data, the five-observable result does not match the measured muon counts (Sec.~\ref{sec:results-refold}). |
| 5a | 6, third paragraph, last sentence | The central values support comparisons with generator predictions and the integral benchmark. | The central values support comparisons with generator predictions and the integral benchmark. In the muon spectra, small differences should not be read as evidence for or against a model, because the five-observable result does not reproduce the measured counts. |
| 5b | 4.3, last sentence | The central values therefore support comparisons with models, but ... | stays: it is about the sixteen cells, and sentence 4 stands in the same section |
| 6 | 5.1, "less accurate ... in 2 of the 198 bins" | | stays; the new paragraph follows it |
| 7 | A.4, "The test does not show which result is closer to the truth in the data." | | stays; the new paragraph is in the same appendix |
| 8 | abstract and introduction | | stay, as director-note says: nothing here says how much of the difference from MINERvA's result is ours |
| 9 | 5.1, generated, "differ" branch (not printed) | "The two unfoldings use the same data, flux and detector model, so the difference comes from how the unfolding is done." | if it is ever printed: "..., so the difference comes from how the unfolding is done, including which observables it uses." Five observables also use the simulated hadron response, and two don't. |

## 4. On coverage
- **No sentence says that the misfit is or isn't covered.** Our coverage tests used pseudo-experiments of the 135 MeV version. None of science's tests says whether those show the same misfit.
- **`projection.json`'s note** ("coverage has not been tested at these binnings") is already in the text: Sec. 4 says it for the hadronic spectra, and for the muon bins it gives the 135 MeV test, in which the joint region never covers the truth. Nothing there becomes wrong.
  <!-- absence-ok: quotes the note inside projection.json; not a claim that a result does not exist (comment line added by director-note) -->
- **Not said:** that the uncertainties are too small because of this. A misfit above the reported uncertainty in a reconstructed bin doesn't show that.

## 5. Two runs that could replace a sentence (Joseph would rather have a run than a caveat)
1. **The same comparison in E_avail, q3 and W.** It would replace "We compared only the muon counts, not the hadronic observables." The program and the event file are here, so it needs no NERSC time if the counts in these observables are in the same file. science has listed it as T1h: rules first, then `review`, no promise of a result before the release. So the sentence stays in for now.
2. **The same comparison for a pseudo-experiment.** It would show whether our coverage tests contain this misfit. science calls it T1g (the director's log: SCIENCE T1f-1223); it runs after version 2 is out.

## 6. Where the numbers are
| number | file and name |
|---|---|
| 97, 36, 2 | `table205.log`: "counts of 205 ..." and "the same for the other two results, 2D response", "\|misfit\| > 2 stat" |
| 27 and 2% | the same, "\|misfit\| > reported" (summed) |
| 13 of the 27 | `table205.tsv`: rows with ppar_lo = 40 and \|misfit_pct\| > reported_uncertainty_pct |
| 2.0% and 1.0% | `table205.log`: "median \|misfit\|, stat, reported in %", first and second value (1.99, 1.03) |
| 9.4 | `fold-2.json`: folds / summed / G |
| 87; also 36 and 2 bin by bin | `table205-others.tsv` 58bdbad2 (science, confirmed on 23 December) |
| at least half | `fold-2.json`: "T1e, smooth patterns" / "alpha_s, its error" / "summed, own weights" (0.894, 0.092), and the rule in `T1e-RULES.md` |
| about 9 | 205 × 4.55% = 9.3 |
| 9.0; 3.4; 0.5 | `fold-2.json`: folds / "summed, own weights" / G (8.979); "separate 2D" / G (3.389); IBU / G (0.511) |
| 2 | `T1-RULES.md`, "Limits" |
| 15.6%, 14.8% | `fold-2.json`: folds / (result) / "regions, counts over fold - 1 in %" / "p\|\| 40-60" ("summed, own weights"; "separate 2D": 14.76) |
| smooth part | `fold-2.json`: "T1e, smooth patterns" / Q: summed, own weights 106 (doesn't fit), separate 2D 13.2 (fits, only just) |

## 7. What I had seen
I have seen 139.57 MeV values of some of the sixteen cells and am off changes to their rules and to the projections' rules. These are words only; no limit and no rule changes. Sentence 1 changes a passage that was fixed before the result was known, and does so because of this result. The record next to it should say that.
