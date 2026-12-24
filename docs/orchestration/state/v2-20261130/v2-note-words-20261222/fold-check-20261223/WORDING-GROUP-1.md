# Wording group 1 (Codex suggestions 5, 6 and 10), drafted by director-note 24 December 2026

## Sec. 3.1.1, configurations

**Old**

```tex

The muon cross section is the five-observable result of the \estMultiD{}, summed over $E_{\mathrm{avail}}$, $q_3$ and $W$ on the bin edges of Ref.~\cite{MINERvA:2021owq}. The \estTwoD{}, a separate unfolding of the two muon momenta alone, is a comparison (Sec.~\ref{sec:results-xsec}). The same sums give the spectra in $E_{\mathrm{avail}}$, $q_3$ and $W$ and their pairs. On merged regions, the \estMultiD{} gives the \resSixteen{} with the reported covariance $\CrepFiveD$, which includes $V_{\mathrm{prior}}$. The \estMultiD{} uses deterministic LightGBM and the \estTwoD{} seeded LightGBM with central seed 42, both with refined negative weights. The covariance of the \estTwoD{}, $\CrepTwoD$, exists on our own \lrval{q-ncells}-bin grid, where three $p_T$ edges differ by \SI{0.005}{GeV/c}, and is accompanied by a separate prior-shape term. A variant of the \estMultiD{} gives the \resJoint{}, shrinkage-based quadratic distances on \jtNcells{} supported coarse cells (\jtNcellsGiBUU{} for GiBUU). Both reported refined estimators use a 400-tree, 31-leaf background refinement classifier.

Three further estimators give diagnostics and checks. The \estPurity{}, seeded nominal LightGBM in 2D--5D (seed 42 in 2D) with binned purity weights, gives the injected-feature closures, the classifier-family cross-check, and the \resFiveAxis{} on the five-axis grid and its $E_{\mathrm{avail}}$--$W$ projection. Its covariance $V_Z$ is used only as a scale, since it was not validated for statistical tests. The \estDetPurity{}, deterministic LightGBM with binned purity weights, is used for the background-subtraction bias (Sec.~\ref{sec:val-negweight}) and for an end-to-end statistical coverage test of 5D integrals, which it fails. The \estExact{}, scikit-learn gradient-boosted trees with exact splits and binned purity weights, gives a 2D cross-check on our muon grid.
<!-- absence-ok: quotes the text of the note; the source line there carries the search (comment line added to this copy) -->

```

**New**

```tex

Our reported cross sections and spectra come from one unfolding of all five observables, the \estMultiD{}. We obtain the muon cross section by summing this result over $E_{\mathrm{avail}}$, $q_3$ and $W$ on the bin edges of Ref.~\cite{MINERvA:2021owq}. The same sums give the spectra in $E_{\mathrm{avail}}$, $q_3$ and $W$ and their pairs. Summing over merged regions gives the \resSixteen{} with the reported covariance $\CrepFiveD$, which includes $V_{\mathrm{prior}}$. A variant of the \estMultiD{} gives the \resJoint{}, shrinkage-based quadratic distances on \jtNcells{} supported coarse cells (\jtNcellsGiBUU{} for GiBUU).

We also unfold the two muon momenta alone. This separate 2D unfolding, the \estTwoD{}, is a comparison (Sec.~\ref{sec:results-xsec}). Its covariance, $\CrepTwoD$, exists on our own \lrval{q-ncells}-bin grid, where three $p_T$ edges differ by \SI{0.005}{GeV/c}, and is accompanied by a separate prior-shape term. Both unfoldings use LightGBM and refined negative weights. The five-observable one runs deterministically, and the 2D one with a fixed seed (42 for its central value).

Three further configurations serve only for tests and checks, and all three subtract the background with binned purity weights. The \estPurity{} uses seeded LightGBM in 2D--5D (seed 42 in 2D). It gives the injected-feature closures, the classifier-family cross-check, and the \resFiveAxis{} on the five-axis grid with its $E_{\mathrm{avail}}$--$W$ projection. Its covariance $V_Z$ is used only as a scale, since it was not validated for statistical tests. The \estDetPurity{} uses deterministic LightGBM. It is used for the background-subtraction bias (Sec.~\ref{sec:val-negweight}) and for an end-to-end statistical coverage test of 5D integrals, which it fails. The \estExact{} uses scikit-learn gradient-boosted trees with exact splits and gives a 2D cross-check on our muon grid.
<!-- absence-ok: quotes the text of the note; the source line there carries the search (comment line added to this copy) -->

```

## Sec. 3.1.1, the settings paragraph that follows (the refinement classifier moves here from the text above)

**Old**

```tex

The nominal boosted-tree learners use 100 trees, at most eight leaves, and learning rate 0.1. Deterministic LightGBM

```

**New**

```tex

The nominal boosted-tree learners use 100 trees, at most eight leaves, and learning rate 0.1. The classifier that refines the negative weights uses 400 trees and 31 leaves. Deterministic LightGBM

```

## Sec. 3.2, background subtraction

**Old**

```tex

The selected data contain background, and an unbinned unfolding has to remove it without bringing bins back in. The usual method, binned purity subtraction, downweights every data event in a reconstructed bin by the bin's estimated signal fraction. Because it treats every event in a bin equally, it gets the bin's total right but not the shape inside the bin. If a bin's background sits mostly near one edge, purity weighting removes the same fraction of events everywhere in the bin instead.

Negative-weight subtraction, an unbinned method, avoids this by subtracting background event by event, where it actually sits. Simulated background events are added to the data with negative weights, while each data event keeps unit weight. Because the first OmniFold classifier needs nonnegative weights, a separate classifier first converts the signed weights into nonnegative ones~\cite{Nachman:2025staypositive}. Where background would exceed data, the weight becomes zero.

```

**New**

```tex

The selected data contain background. The usual way to remove it, binned purity subtraction, downweights every data event in a reconstructed bin by the bin's estimated signal fraction. It gets the bin's total right but not the shape inside the bin: if the background sits mostly near one edge, it still removes the same fraction of events everywhere in the bin.

Negative-weight subtraction is unbinned and avoids this by subtracting the background event by event, where it actually sits. Simulated background events are added to the data with negative weights, while each data event keeps unit weight. A separate classifier then converts the signed weights into the nonnegative ones that OmniFold needs~\cite{Nachman:2025staypositive}. Where background would exceed data, the weight becomes zero.

```

## Sec. 5.3, generator tests

**Old**

```tex

In tests on the \SI{135}{MeV} version of this analysis, all \jtNtests{} tested hybrid hypotheses are rejected, but the joint tests add no rejection beyond the coarse projections. In each test, a generator supplies the truth in each fine cell, and the prior supplies the event mixture and detector response. Under their simulation calibration, all \jtNtests{} are rejected at familywise level $\jtAlpha$. These tests set their own thresholds with simulated pseudo-experiments, so their decisions do not rely on the coverage of the released covariance. The \SI{139.57}{MeV} result does not reproduce the measured counts (Sec.~\ref{sec:sixteen-cell-refold}), for a reason that we do not know. We did not make this check for the \SI{135}{MeV} version. If it has the same misfit, the cause could affect these tests, and could have contributed to the rejections. Every rejection also appears in at least one matched coarse projection, so whether the joint information can separate more similar models remains open.

```

**New**

```tex

We also tested generator predictions jointly in all five observables, on the \SI{135}{MeV} version of this analysis. In each test, a generator supplies the truth in each fine cell, and the prior supplies the event mixture and detector response. All \jtNtests{} tested hybrid hypotheses are rejected at familywise level $\jtAlpha$ under their simulation calibration. Every rejection also appears in at least one matched coarse projection. The joint tests therefore add no rejection beyond the coarse projections, and whether the joint information can separate more similar models remains open. These tests set their own thresholds with simulated pseudo-experiments, so their decisions do not rely on the coverage of the released covariance. The \SI{139.57}{MeV} result does not reproduce the measured counts (Sec.~\ref{sec:sixteen-cell-refold}), for a reason that we do not know. We did not make this check for the \SI{135}{MeV} version. If it has the same misfit, the cause could affect these tests, and could have contributed to the rejections.

```
