# Readability changes to Secs. 4, 6 and App. A.4 (tier3-design, 24 December 2026)

Base: #2844 at a5e510b4e0bf4f01de8c2cd48879c0c368f126e9. 15 changes. Each old text occurs exactly once there (build.py checks it). No label and no value macro is lost. The note builds with them alone: 34 pages, no undefined reference or citation.

**Fourth version.** The director has said yes to the third (216eefb6). Since then only the caption of the second table in change 9 differs: it gives the units of the last column.

**3a, 3b and 3c correct facts, and 9 prints new numbers** (read-1.json). The other changes move, split or explain what was there. **Unchanged on purpose:** the coverage paragraph of Sec. 4.1, the uncertainty paragraph of Sec. 5.1 and the limitations paragraph of Sec. 6.

## Change 1, sec4_closure.tex

**Why:** The three answers "yes, mostly, and no" don't say which unfolding, which truth and which uncertainty. The new paragraph does, in prose. The two questions about bias and coverage are told apart.

**Old**

```tex
\phantomsection\label{sec:summed-closure} Closure tests use simulated data to quantify how well the unfolding recovers the truth. They answer three questions. Can the unfolding recover its own prior, MINERvA Tune~v1? Can it recover a truth that differs from its prior? Do the reported intervals have correct coverage? We tested two unfoldings: one of the two muon momenta alone, and one of all five observables. For both, the answers are yes, mostly, and no, because a small bias remains when the truth differs from the prior. \fvval{vp-PASSAGE-summed-closure}
```

**New**

```tex
\phantomsection\label{sec:summed-closure} Closure tests unfold simulated data, for which the truth is known. We ask three questions. Can the unfolding recover its own prior, MINERvA Tune~v1? Can it recover a truth that differs from the prior? Does the joint uncertainty region contain the truth as often as it should? The last two are different questions. A bias that is small in every bin but follows a common pattern hardly changes a spectrum, but it can move the whole joint region away from the truth.

In the spectra, features added to the prior are recovered, both when we unfold the two muon momenta alone and when we add hadronic observables with the \estPurity{} (Sec.~\ref{sec:estimator-uses}). Single joint cells are recovered less well, and so are the muon spectra when the $p_T$ resolution changes. The sixteen cells recover the prior, and for the other truths that we tested their bias stays within our criteria, except for GiBUU and, with one of two covariances, a change in $q_3$. At two GENIE v3 tunes that the analysis does not use (the held-out tunes), the joint uncertainty region never contains the truth for the separate 2D unfolding or for the muon cross section summed from the five observables, and too rarely for the sixteen cells.

\fvval{vp-PASSAGE-summed-closure}
```

## Change 2, sec4_closure.tex

**Why:** The statement on the earlier version stood in the middle of Sec. 4.2. It applies to most of the section, so it gets its own paragraph before the results. Shorter sentences on how the truth is changed.

**Old**

```tex
For the first two questions, we unfold reconstructed simulated events and compare the result with their known truth. To move the truth away from the prior, we reweight each simulated event by a function of its true kinematics, either an injected feature or the ratio of another generator's cross section to the prior's in each fine bin. To test coverage, we unfold pseudo-experiments whose truth is one of two held-out GENIE v3 tunes (Sec.~\ref{sec:particle-level-simulations}).
```

**New**

```tex
To move the truth away from the prior, we give each simulated event a weight that depends on its true kinematics. The weight either adds a feature to the prior (an injected feature), or it is the ratio of another generator's cross section to the prior's in the event's fine bin. To test coverage, we unfold pseudo-experiments whose truth is one of the two held-out tunes (Sec.~\ref{sec:particle-level-simulations}).

We ran the tests of the summed muon cross section, of the hadronic observables and of the sixteen cells on an earlier version of the analysis, which subtracted \SI{135}{MeV} rather than the charged-pion mass of \SI{139.57}{MeV} in the true available energy. The one exception is the test of the sixteen cells with the prior as the truth. We have not repeated the others, and the covariance they test is that version's, not the one reported here.
```

## Change 3, sec4_closure.tex

**Why:** Its first three sentences moved to change 2.

**Old**

```tex
The tests in the rest of this section were run on an earlier version of the analysis, which subtracted \SI{135}{MeV} rather than the charged-pion mass of \SI{139.57}{MeV} in the true available energy. The one exception is the closure test of the sixteen cells with the prior as the truth. We have not repeated the others, and the covariance they test is that version's, not the one reported here. The hadronic observables add a new risk.
```

**New**

```tex
The hadronic observables add a new risk.
```

## Change 3a, sec4_closure.tex

**Why:** ACCURACY. The records list the tests with an added feature and with a changed resolution under the purity baseline, on signal without background (records_noteapp_statmethods.tex, validation inventory; the two programs, read by `review`). Without background this is the same method as the separate 2D unfolding, so the results stand. Wording by `review`.

**Old**

```tex
These tests were made on the separate unfolding of the two muon momenta, which we compare with the five-observable result in Sec.~\ref{sec:results-xsec}. When the truth
```

**New**

```tex
These tests unfold the two muon momenta alone. The coverage test below was made on the separate 2D unfolding, which we compare with the five-observable result in Sec.~\ref{sec:results-xsec}. The other tests were made on simulated signal without background. Without background, the \estPurity{} and the separate 2D unfolding are the same method (Sec.~\ref{sec:estimator-uses}). When the truth
```

## Change 3c, sec4_closure.tex

**Why:** ACCURACY. The same inventory says that this threshold 'was not recorded as set in advance'. The note reads as if it was. The two residuals speak for themselves.

**Old**

```tex
are $0.046\%$ and $0.013\%$, well inside the $1.5\%$ threshold.
```

**New**

```tex
are $0.046\%$ and $0.013\%$.
```

## Change 3b, sec4_closure.tex

**Why:** ACCURACY. Says which unfolding these tests used (same inventory: '3D and 4D purity baseline, signal only', '5D purity baseline, signal only'). It is not the one that gives our results.

**Old**

```tex
With smooth injected features, the added marginals leave small residuals,
```

**New**

```tex
We tested this with the \estPurity{}, on simulated signal without background. With smooth injected features, the added marginals leave small residuals,
```

## Change 4, sec4_closure.tex

**Why:** "GiBUU hybrid", "tilt" and "uninflated covariance" are explained where they are first needed. "Keeps part of its prior" is said as a movement from the prior to the truth.

**Old**

```tex
With the GiBUU hybrid as the truth, the estimator exceeds the bias criteria (a $\chi^2$ probability below $\fvval{trig-p}$ or any $|z|>\fvval{trig-z}$) in R02 and R06, the two low-$p_T$ cells with high available energy, low momentum transfer, and low mass. A tilt of the momentum transfer at fixed $(E_{\mathrm{avail}},W)$ exceeds them too when compared with the uninflated covariance. In both cases the unfolded result matches the reconstructed pseudo-data but misses the truth, because the unfolding keeps part of its prior. We measure this with $\rho$, the fraction of the prior-to-truth shift still missing, which is \fvval{prr-rho-e-gibuu} for GiBUU and \fvval{prr-rho-e-q3} for the tilt.
```

**New**

```tex
When the truth differs from the prior, the bias exceeds our criteria (a $\chi^2$ probability below $\fvval{trig-p}$ or any $|z|>\fvval{trig-z}$) in two tests. In the first, the truth has GiBUU's cross section in each fine bin and the prior's events inside the bins. We call it the GiBUU hybrid. The limit on $|z|$ is exceeded in R02 and R06, the two low-$p_T$ cells with high available energy, low momentum transfer, and low mass. In the second, the $q_3$ tilt, we change the momentum transfer at fixed $(E_{\mathrm{avail}},W)$. It exceeds the criteria only with the uninflated covariance, the one before we enlarged it to match the spread of pseudo-experiments. In both tests, the unfolded result matches the simulated detector-level data but moves only part of the way from the prior to the truth. The fraction still missing, $\rho$, is \fvval{prr-rho-e-gibuu} for GiBUU and \fvval{prr-rho-e-q3} for the tilt.
```

## Change 5, sec4_closure.tex

**Why:** Says first what the test was for.

**Old**

```tex
Replacing one step at a time with the true weights, known only in simulation, points to a different loss for each. For GiBUU it is the weights given to events that fail the selection, and for the tilt it is the truth-level step. No tested change to the inputs, classifier capacity, training statistics, or iterations removes either.
```

**New**

```tex
To find where the rest of the shift is lost, we replaced one step of the unfolding at a time with the true weights, which are known only in simulation. For GiBUU, this points to the weights given to events that fail the selection. For the tilt, it points to the second classifier, which learns the event weights at truth level. No change that we tested in the inputs, classifier capacity, training statistics, or iterations removes either loss.
```

## Change 6, sec4_closure.tex

**Why:** "Clears the tilt but not GiBUU" was shorthand.

**Old**

```tex
IBU misses differently. Where OmniFold keeps part of the prior, IBU overshoots the shift, which clears the tilt but not GiBUU, and IBU fails at other truths that OmniFold passes. On data, the two sixteen-cell results
```

**New**

```tex
Binned iterative Bayesian unfolding (IBU) errs in the other direction. In these two tests, OmniFold moves too little from the prior toward the truth, and IBU moves too far. With IBU, the tilt no longer exceeds the criteria, but GiBUU still does, and so do other truths for which OmniFold stays within them. On data, the two sixteen-cell results
```

## Change 7, sec4_closure.tex

**Why:** The bias term gets short sentences. The last sentence ended in "it to cover them", and after the change of 23 December "them" could be read as the limits.

**Old**

```tex
As for the muons, bias is part of the cause. Inflating the covariance to match the spread of the pseudo-experiments leaves the mean offset clearly nonzero at both tunes. A bias term fit to the closure biases at nominal truth and at the GENIE-with-MEC, NuWro and GiBUU hybrid truths places the mean deviations at the held-out tunes far outside its own spread, in a descriptive comparison rather than a coverage test, so we leave it out. The central values therefore support comparisons with models, within the limits that Sec.~\ref{sec:sixteen-cell-refold} gives, but a fit that relies on the covariance would first need it to cover them.
```

**New**

```tex
As for the muons, bias is part of the cause. Inflating the covariance to match the spread of the pseudo-experiments leaves the mean offset clearly nonzero at both tunes. We also tried a bias term, fit to the closure biases with the prior, GENIE with MEC, NuWro and the GiBUU hybrid as the truth. The mean offsets at the held-out tunes lie far outside the spread of this term, so we leave it out. That comparison is descriptive and not a coverage test. The central values therefore support comparisons with models, within the limits that Sec.~\ref{sec:sixteen-cell-refold} gives, but a fit that relies on the covariance would first need a covariance that covers these offsets.
```

## Change 8, appD_reproducibility.tex

**Why:** A table for the three muon results instead of eight numbers in a row. Same numbers.

**Old**

```tex
The uncertainties are the statistical ones of the data and the simulation. The mean of the squared differences, each divided by its squared uncertainty, is $9.0$ for our result. For the separate 2D unfolding and our binned IBU, passed bin by bin through the simulated response, it is $3.4$ and $0.5$. Passed through in the same way, our result gives $9.4$, and $87$ bins instead of $97$. We had set $2$ in advance as the value from which a result does not fit. All three were fitted to these counts, so a small value does not show that a result is closer to the truth. Part of our result's misfit
```

**New**

```tex
The uncertainties are the statistical ones of the data and the simulation. We passed the separate 2D unfolding and our binned IBU through the simulated response bin by bin instead, and our result in both ways (Table~\ref{tab:refold-muon}). All three were fitted to these counts, so a small value does not show that a result is closer to the truth.

\begin{table}[!tbp]
  \centering
  \caption{The measured muon counts compared with three results passed back through the simulated detector, in 205 bins. The mean squared difference is the mean of the squared differences, each divided by its squared statistical uncertainty. We had set 2 in advance as the value from which a result does not fit.}
  \label{tab:refold-muon}
  \small
  \begin{tabular}{@{}llcc@{}}
    \toprule
    Result & Passed through & Mean squared & Bins that differ by more than \\
     & & difference & twice the statistical uncertainty \\
    \midrule
    Our result & event by event & $9.0$ & $97$ \\
    Our result & bin by bin & $9.4$ & $87$ \\
    Separate 2D unfolding & bin by bin & $3.4$ & $36$ \\
    Our binned IBU & bin by bin & $0.5$ & $2$ \\
    \bottomrule
  \end{tabular}
\end{table}

Part of our result's misfit
```

## Change 9, appD_reproducibility.tex

**Why:** A table for the five sets of bins instead of 14 sentences. NEW numbers, from the committed read-1.json: chi2 for four sets, the largest difference in E_avail, q3 and W with its two uncertainties, and the reported uncertainty of R11.

**Old**

```tex
We also compared the counts in the sixteen reported cells and in the spectra of $E_{\mathrm{avail}}$, $q_3$, $W$ and $(E_{\mathrm{avail}},W)$, with limits fixed in advance. In $(E_{\mathrm{avail}},W)$, one bin with fewer than 1000 counts is left out. In the sixteen cells, our result does not reproduce the counts ($\chi^2=2774$ for 16 bins). In R10 and R11, the difference is larger than the uncertainty that we report, and in three more cells it is larger than half of it. The largest is $14.7\%$, in R11, with a statistical uncertainty of $0.7\%$. The counts there are above our result. Our result does not reproduce the counts in $E_{\mathrm{avail}}$, $q_3$, $W$ and $(E_{\mathrm{avail}},W)$ either. The largest difference there is $16.8\%$, at $1.5\le E_{\mathrm{avail}}<\SI{3}{GeV}$ and $1.4\le W<\SI{1.8}{GeV}$, with a statistical uncertainty of $0.9\%$ and a reported one of $25.0\%$. In two bins of $(E_{\mathrm{avail}},W)$, with $3.7\%$ of the counts, the difference is larger than the uncertainty that we report, and in 12 more it is larger than half of it. In one bin of $E_{\mathrm{avail}}$, above \SI{3}{GeV}, it is larger than half of the uncertainty that we report, and in none larger than the whole. In every bin of $q_3$ and of $W$, it is less than half of the uncertainty that we report. The possible causes are the same as for the muon counts. The sixteen cells also divide the muon variables, so their misfit can include the one in the muon counts.
```

**New**

```tex
We made the same comparison in the sixteen reported cells and in the hadronic spectra, with limits fixed in advance (Table~\ref{tab:refold-hadronic}). Our result does not reproduce the counts in any of them. In the sixteen cells, the difference is larger than the reported uncertainty in R10 and R11, and larger than half of it in R02, R03 and R07. The two bins of $(E_{\mathrm{avail}},W)$ in which it is larger than the reported uncertainty hold $3.7\%$ of the counts. The possible causes are the same as for the muon counts. The sixteen cells also divide the muon variables, so their misfit can include the one in the muon counts.

\begin{table}[!tbp]
  \centering
  \caption{The measured counts compared with the five-observable result passed back through the simulated detector. $\sigma$ is the uncertainty that we report for the true bin with the same edges. The largest difference is given in percent of our result, positive where the counts are above it, with its statistical uncertainty and $\sigma$. The last column gives $E_{\mathrm{avail}}$ and $W$ in GeV and $q_3$ in GeV/$c$. In $(E_{\mathrm{avail}},W)$, one bin with fewer than 1000 counts is left out.}
  \label{tab:refold-hadronic}
  \small
  \begin{tabular}{@{}lccccrccl@{}}
    \toprule
     & & & \multicolumn{2}{c}{Bins that differ by} & \multicolumn{4}{c}{Largest difference [\%]} \\
    \cmidrule(lr){4-5}\cmidrule(l){6-9}
    Compared in & Bins & $\chi^2$ & $\sigma/2$ to $\sigma$ & over $\sigma$ & & stat. & $\sigma$ & where \\
    \midrule
    Sixteen cells & 16 & 2774 & 3 & 2 & $+14.7$ & 0.7 & 13.5 & R11 \\
    $(E_{\mathrm{avail}},W)$ & 41 & 10790 & 12 & 2 & $+16.8$ & 0.9 & 25.0 & $E_{\mathrm{avail}}$ 1.5--3, $W$ 1.4--1.8 \\
    $E_{\mathrm{avail}}$ & 7 & 1224 & 1 & 0 & $+4.4$ & 0.2 & 7.2 & above 3 \\
    $q_3$ & 7 & 462 & 0 & 0 & $-3.7$ & 0.7 & 8.2 & below 0.2 \\
    $W$ & 6 & 1019 & 0 & 0 & $+3.1$ & 0.1 & 7.7 & 1.1--1.4 \\
    \bottomrule
  \end{tabular}
\end{table}
```

## Change 10a, sec6_conclusions.tex

**Why:** The check against the counts gets a paragraph of its own (10b), so the first paragraph no longer mixes three subjects.

**Old**

```tex
 Passed back through the simulated detector, the five-observable result does not reproduce our measured muon counts: the differences are larger than the statistical uncertainties allow. We do not know why (Sec.~\ref{sec:results-refold}). In R10 and R11 of the sixteen cells, it misses the counts by more than the reported uncertainty. In two bins of the $(E_{\mathrm{avail}},W)$ spectrum it does so too, and in 12 more bins of that spectrum and one of the $E_{\mathrm{avail}}$ spectrum by more than half of it. At nominal truth,
```

**New**

```tex
 At nominal truth,
```

## Change 10b, sec6_conclusions.tex

**Why:** The new paragraph, directly after the first one. It joins the findings with what they mean for a reader. R02, R03 and R07 are named with the misfit.

**Old**

```tex
\fvval{vp-PASSAGE-r16-below-conclusions} (Sec.~\ref{sec:sixteen-cell-generator-comparison}).
```

**New**

```tex
\fvval{vp-PASSAGE-r16-below-conclusions} (Sec.~\ref{sec:sixteen-cell-generator-comparison}).

One check limits how the central values can be used. Passed back through the simulated detector, the five-observable result does not reproduce our measured muon counts: the differences are larger than the statistical uncertainties allow. We do not know why (Sec.~\ref{sec:results-refold}). It misses the counts by more than the reported uncertainty in R10 and R11 of the sixteen cells and in two bins of the $(E_{\mathrm{avail}},W)$ spectrum. It misses them by more than half of that uncertainty in R02, R03 and R07, in 12 more bins of the $(E_{\mathrm{avail}},W)$ spectrum and in one of the $E_{\mathrm{avail}}$ spectrum. Small differences in the muon spectra should therefore not be read as evidence for or against a model. In R02, R03, R07, R10 and R11, neither should a difference that is no larger than the misfit (Sec.~\ref{sec:sixteen-cell-refold}).
```

## Change 10c, sec6_conclusions.tex

**Why:** These two sentences are now in the new paragraph.

**Old**

```tex
The central values support comparisons with generator predictions and the integral benchmark. In the muon spectra, small differences should not be read as evidence for or against a model, because the five-observable result does not reproduce the measured counts. In R02, R03, R07, R10 and R11, a difference no larger than the misfit to the counts should not be read as such evidence either (Sec.~\ref{sec:sixteen-cell-refold}).
```

**New**

```tex
The central values support comparisons with generator predictions and the integral benchmark, within the limits set by the misfit to the measured counts.
```
