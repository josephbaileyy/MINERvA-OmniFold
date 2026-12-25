# DECISION 2026-12-23: Joseph approves the shorter text of the note

**Recorded by** director-note, from Joseph's own message in director-note's session.

## What was asked and answered
- **Shown:** eleven cuts, old text beside new, as a PDF made from `state/v2-20261130/v2-note-words-20261222/shorter-text-20261223/BEFORE-AFTER.md`. They shorten Secs. 3.1.1, 3.3, 5.1 and 6 and move details to a new subsection of Appendix A.
- **Joseph, 2026-12-23T16:43:42Z:** "yes all of the cuts look good. A few comments I have on the other ones."

| Joseph's comment | What was done |
|---|---|
| "3.1.1., are these not limitations we can solve with compute?" | answered; the text stays as approved |
| "3.3 135 I think this sentence can be simplified" | simpler sentence |
| "3.3, limitations good" | as approved |
| "5.1, comparison: this feels too long and procedural, again, which of these limitations can we solve with compute" | shorter paragraph, tier3-design's words; details in App. A.4 |
| "5.1 cross checks, we need to be consistent with how we refer to these different measurements" | four names in Sec. 5.1, App. A, the captions and the figure's legend: our result, the separate 2D unfolding, our binned IBU, Ref. [7] |
| "5.1 figure, I thought we only have 1 appendix?" | still one: the figure is in App. A.4 |
| "6, second paragraph, is it an issue that we don't say what the recovery criterion area?" | the result and its limit are given |
| "6, third paragraph: how goes rerunning this with 139?" | answered; the text stays as approved |

## Not in what Joseph was shown
- **Sec. 4.2:** it said that the shift of the cells "averages out in the $W$ projection". The record shows the W spectrum 4.2% low in the peak bin, with 4.6% allowed. tier3-design found and corrected it, and the director put it in this round. Joseph is told when they next see the pages.
- **Sec. 5.1, the paragraph on both covariances:** two sentences are new since then, because the first version hid the lower edges of one correlation model.
- **The records document** (`records_r12_sec4.tex`) keeps its old sentence, with a dated correction after it.

## The rule for all cuts (the director)
"a result that is unfavorable to us may get shorter in the main text, but it doesn't disappear from it."

# The final text and the guard rows
The director read and approved these on 2026-12-23. After that, `review` found that a sentence of Sec. 5.1 ("only for $\rho$ above about 0.6") held for both correlation models together but not for one of them alone. tier3-design reworded it, and App. A.4 now also gives where one model alone starts (0.361 and 0.426). The peak bin's range, the pointer in Sec. 6 and the words that say what "our result" is came in at the same time. The coverage and closure sentences are tier3-design's.

## Sec. 3.1.1, last paragraph (tier3-design)
As Joseph approved it. The two shorter copies above it are cut.

> The covariances give no calibrated significance for comparisons with the prior or with generators. In pseudo-experiments, the joint region of the muon cross section never covers the truth, and that of the sixteen cells covers it too rarely (Secs.~\ref{sec:summed-closure} and~\ref{sec:sixteen-cell-closure-tunes}). The coverage of the hadronic spectra has not been tested (Sec.~\ref{sec:3d-anchor}).
<!-- absence-ok: quotes the text of the note; the source line there carries the search -->

## Sec. 3.3, the 135 MeV version
Joseph: "I think this sentence can be simplified."

> pseudo-experiments from an earlier version of this analysis, which used \SI{135}{MeV} instead of \SI{139.57}{MeV} for the charged-pion mass in the available energy (the \SI{135}{MeV} version)

## Sec. 3.3, limitations (tier3-design)
As approved ("good").

> In pseudo-experiments at two GENIE tunes, the joint region of the muon cross section never covers the truth, and that of the sixteen cells covers it too rarely (Secs.~\ref{sec:summed-closure} and~\ref{sec:sixteen-cell-closure-tunes}).

## Sec. 4.2, the W injection (tier3-design; new, the director's decision)
Not in what Joseph approved: it corrects the claim that the shift averages out.

> Single joint cells can be further off than the marginal. In the peak bin, $W$ from 1.1 to $1.4~\mathrm{GeV}$, which the injection raised by $23\%$, the $W$ spectrum stays $4.2\%$ low, with $4.6\%$ allowed. Its $(E_{\mathrm{avail}},W)$ cells stay $2.2\%$ to $9.4\%$ low, and no limit was set for them.

## Sec. 5.1, both covariances (tier3-design)
Joseph: "too long and procedural".

> With both covariances, the answer depends on the correlation $\rho$ between the two results, which is not known and which we modeled in two ways, and on how the covariances are converted from cross sections to shapes (Appendix~\ref{app:muon-comparison-details}). With the conversion we had fixed in advance, the shapes differ by more than the $95\%$ limit for every $\rho$ from 0 to 1 in both models. With two others, added after seeing this, they do so from about $\rho=0.4$ up in one model and from about $0.6$ up in both. The total rates stay within their limit for every $\rho$. We have not tested the two covariances together, so this comparison shows neither that the results disagree nor that they agree.
<!-- absence-ok: quotes the text of the note; the source line there carries the search -->

## Sec. 5.1, cross-checks
Joseph: consistent names. The middle part is the generated passage; only its names change, no number.

> We compare our result, the muon cross section summed from the five-observable result, with two other unfoldings of the same data, the separate 2D unfolding and our binned IBU. \fvval{vp-PASSAGE-agreement} In pseudo-experiments made with the \SI{135}{MeV} version at two GENIE tunes, our result is less accurate than the separate 2D unfolding in 2 of the 198 bins tested, by up to $3.3\%$ of the cross section, and more accurate in none. Our binned IBU is closer to Ref.~\cite{MINERvA:2021owq} than our result and the separate 2D unfolding are. Appendix~\ref{app:muon-comparison-details} compares all four bin by bin.

> where \fvval{vp-PASSAGE-agreement} is: Our result agrees with the separate 2D unfolding within limits we set in advance. The integrals differ by $0.10\%$ (limit $0.5\%$), $10$ of the 205 bins differ by more than our result's uncertainty (limit 10), and none by more than twice it. This uncertainty includes the flux and normalization, which the two unfoldings share, so these limits are easier to meet than limits on the independent parts alone. We set them before computing this result, but after seeing how the two compared in the \SI{135}{MeV} version. There, $22$ of the 205 bins differed by more than the uncertainty of Ref.~\cite{MINERvA:2021owq}, which is not the scale we use here. Our result in that version also left out events with no defined $q_3$ or $W$, which it now includes. They made up as much as $28\%$ of a bin below $p_T=0.075~\mathrm{GeV}/c$, up to $5.7\%$ from $0.075$ to $0.15~\mathrm{GeV}/c$, and at most $0.3\%$ above that; these three ranges hold $7$, $1$ and $14$ of the $22$ bins.

## Sec. 5.3, shares, last sentence (tier3-design, sentence A)
Only while Sec. 3.1.1 has its sentence; a guard row checks that.

> The uncertainty on each share comes from the reported covariance and has no coverage test of its own.
<!-- absence-ok: quotes the text of the note; the source line there carries the search -->

## Sec. 6, second paragraph
The W sentences are tier3-design's: they name the limit, as Joseph asked.

> Agreement in the total rate, the quadrant sums and the marginal projections does not show that the unfolding recovers a signal in the joint cells. In the five-axis $W$ injection test, run on the \SI{135}{MeV} version of this analysis, the $W$ spectrum stayed $4.2\%$ low in the peak bin, within the $4.6\%$ allowed (Sec.~\ref{sec:higher-dimensional-closure}). The joint $(E_{\mathrm{avail}},W)$ cells there stayed $2.2\%$ to $9.4\%$ low, and no limit was set for them. In the GiBUU hybrid and $q_3$ tilt tests on the same version, the sixteen-cell estimates retain part of the starting distribution (Sec.~\ref{sec:fived16-prr}), and they differ from binned iterative Bayesian unfolding on the same data by more than their shared variations explain (Sec.~\ref{sec:fived16-ibu}). The uncertainties include a starting-shape term, but not the part of the starting distribution that the unfolding keeps, or the dependence on the unfolding algorithm.

## Sec. 6, third paragraph (tier3-design)
As approved.

> The covariances propagate the specified variations. In pseudo-experiments made with the \SI{135}{MeV} version at two GENIE tunes and with one simulated sample, however, the joint region of the muon cross section never covers the truth, and that of the sixteen cells covers it too rarely (Secs.~\ref{sec:summed-closure} and~\ref{sec:closure-interval-diagnostics}). The coverage of the hadronic spectra has not been tested. The central values support comparisons with generator predictions and the integral benchmark.
<!-- absence-ok: quotes the text of the note; the source line there carries the search -->

## Appendix A.4, new
The first sentence of each paragraph and the numbers for one model alone are new. The rest is moved, with the new names.

> Section~\ref{sec:results-compare} compares the shapes of our result, the muon cross section summed from the five-observable result, and of Ref.~\cite{MINERvA:2021owq} with both covariances, for assumed correlations $\rho$ from 0 to 1. We modeled the correlation in two ways. Comparing shapes means dividing each result by its own total, and the covariances have to be converted accordingly, at the values of one result or the other. With each covariance converted at its own result, the choice we had fixed in advance, the shapes differ by more than the $95\%$ limit of the test for every $\rho$ in both models. After seeing this, we also converted both covariances at the values of Ref.~\cite{MINERvA:2021owq}, and both at ours. The shapes then differ by more than the limit up to $\rho=1$, in both models from $0.560$ and from $0.608$, and in one of them already from $0.361$ and from $0.426$. So with any of the three conversions and either model, they do for $\rho$ from $0.608$ to 1. For smaller $\rho$, the answer depends on the conversion, and from $0.361$ on also on the model. This range does not say which $\rho$ is true, and a distance below the limit does not show agreement.
> 
> Figure~\ref{fig:muon-four-way} compares our result with the separate 2D unfolding and our binned IBU. \fvval{vp-PASSAGE-closer-to-truth} Our binned IBU, with ten iterations as in Ref.~\cite{MINERvA:2021owq} and run on the inputs of the separate 2D unfolding, has a distance per bin of $\fvval{c2c1-dibu}$ from Ref.~\cite{MINERvA:2021owq} under its full covariance. The separate 2D unfolding has $\fvval{c2c1-der}$ and our result $\fvval{vp-dist-pub}$. These distances describe the differences and are not tests. Our efficiency agrees with Fig.~5 of Ref.~\cite{MINERvA:2021owq} in all but one bin when we count every selected $\nu_\mu$ charged-current event wherever its muon is reconstructed, including events outside the phase space (for example, with a true vertex outside the fiducial volume or a true muon angle above $20^\circ$). The published measurement therefore appears to count events this way. Our results instead subtract events outside the phase space as background. Counting the out-of-phase-space events as signal brings our binned IBU closer still but moves the separate 2D unfolding further away, so that choice does not explain the difference between them.

> where \fvval{vp-PASSAGE-closer-to-truth} is: We tested whether our result or the separate 2D unfolding is closer to the truth with pseudo-experiments made with the \SI{135}{MeV} version of this analysis, at two GENIE tunes that the analysis does not use. We call one result less accurate in a bin if, at both tunes, the size of its mean bias exceeds the other's by more than a quarter of our result's uncertainty and by more than three standard errors. Our result is less accurate in 2 of the 198 bins tested ($p_T$ $0.15$--$0.25~\mathrm{GeV}/c$ with $p_\parallel$ $20$--$40$ and $40$--$60~\mathrm{GeV}/c$), by up to $3.3\%$ of the cross section. It is more accurate in none. The other seven bins are not judged, because these pseudo-experiments leave out events with no defined $q_3$ or $W$, which matter there. All the pseudo-experiments share one simulated sample, and we have not bounded the bias this adds. The test does not show which result is closer to the truth in the data.
<!-- absence-ok: quotes the text of the note; the source line there carries the search -->

> Figure caption: \caption{Our result (bars: its uncertainty), the separate 2D unfolding and our binned IBU (ten iterations), as ratios to Ref.~\cite{MINERvA:2021owq} (band: its uncertainty). The last two are central values only; Fig.~\ref{fig:muon-separate-2d} shows the separate 2D unfolding's uncertainty on our $p_T$ edges. All four use MINERvA data, and ours share one simulation, so their differences are not independent and give no significance. The hatched bin has under 100 simulated events, so ours there are poorly determined. Open triangles mark where our result is less accurate than the separate 2D unfolding in \SI{135}{MeV} pseudo-experiments.}

## Smaller changes, all for the names
- Caption of the two muon projections (Sec. 5.1): "of our result, the five-observable result summed over the other observables".
- App. A.3: "we rebuilt the separate 2D unfolding" (was "the 2D result").
- Legend of the figure with the four results: limitation-resolver's ca56fea5e3758d22c84127e6c2f057eafa435511388c6636ed538e275f814f1b, only three names differ. The figure stands at the head of A.4.
- Records document: one pointer, from Sec. 5.1 to App. A.4.

## Guard rows: 396 (was 392)
| Row | What happens |
|---|---|
| S5R-5, 6, 61, 7, 47, 29, 49, P12, P13 | move to App. A.4 with their sentences |
| S5R-28, S5R-50 | stay in Sec. 5.1, on tier3-design's new sentences |
| S5R-58 | sentence A; fails if Sec. 3.1.1 loses its sentence |
| R7-S1c, S5R-46 | the one sentence of Sec. 3.1.1 that replaces three |
| "the 135 MeV version" | moves from Sec. 3.1.1 to Sec. 3.3; now also checks that this is the note's first use |
| S6-2D | the shorter sentence; no longer asks for the two references that are cut |
| batch 3 C.1 lead-in 1 | points to App. A.4 |
| **new** S5R-64, 65, 68 | every rho with the first conversion; with the other two, model B's edges round to 0.4 and the joint ones to 0.6; two models |
| **new** S5R-66, 67 | 2 of 198 bins, as A.4's passage says; our binned IBU is the closest |
| **new** Sec. 4.2 (W peak), Sec. 6 (W peak) | 23%, 4.2%, 4.6%, 2.2% to 9.4% from closure_5d_w_bottom_line.json; fail if a cell is above 1 or "averages out in the W projection" returns |
| the five pinned rows on Sec. 6's coverage | two rows now, by tier3-design's patch (9d23afeedea12f1799e0d16cffe7242a1856d911e428970e9edf5cf2db909ee4), because three of the sentences are cut |

Manifest: items 01, 12, 17, 29, 52, 55, 56 move with their sentences, 63 is new; 281 rows, 2539 sites.

## Later on 23 December: the generated passage of Sec. 5.1 was changed because of a result
This passage was fixed before the comparison with the separate 2D unfolding was known. Its first sentence was "Our result agrees with the separate 2D unfolding within limits we set in advance." It is now "Our result differs from the separate 2D unfolding by less than the limits we set in advance." The numbers and limits after it are the same. The reason is a later check of our result (`docs/orchestration/state/muon-fold-20261223/`). The words are tier3-design's and director-note's; the director approved them on 23 December. All changed sentences are in `docs/orchestration/state/v2-20261130/v2-note-words-20261222/fold-check-20261223/` (PASSAGE.md and FILLED-T1h.md). Joseph sees them before the release.
