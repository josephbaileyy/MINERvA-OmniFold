# Cut map: Secs. 2, 3.2, 3.3 + knock-on edits (director-note, 2026-12-08). For Joseph's approval. NOT applied.
# Texts: sec2-DRAFT-prose-v2.md, sec3-DRAFT-combined-v2.md. Every cut sentence moves to the records companion with a RECORDS-MOVE ledger row;
# check_sec4 rows bound to cut text are re-bound to the records copy (fact unchanged, no row removed). Labels: every label keeps its name;
# a label whose text leaves sits on the surviving paragraph, or moves with its equation/float to the records companion (refs checked: only records cite them).

## Sec. 2 (about 1,980 -> 1,200 words)
OUT -> records: Tune v1 predictions come from the reference truth events; full NuWro/GiBUU channel lists, Fermi motion, collision term;
  "enter the calibrated joint tests"; the toolkit name; the control-plot records pointer; "last term is Q^2 with the muon mass neglected";
  the E_nu algebra; the 0.16% (q3 < pT) and 1.5% (W_reco = 0) edge cases; "to first order without retraining"; negative E_avail retained;
  the caption's mass-interval detail.
MOVE within note: control-plot result caption -> body; "NuWro on hydrocarbon for regional shares" -> where the shares are reported (location to verify);
  flux "integrates to 0.4% above ours" Sec. 5 -> Sec. 2.2 (Sec. 5 keeps a short mention).
NEW: App. D table "Analysis choices informed by earlier results" gains a row: choice = set the sixteen-cell merge rule after earlier data unfoldings
  and uncertainty diagnostics had been examined, using only simulation; result = sixteen-cell regions; status = "The rule was committed before its
  single application" (the note's own words).
REWORDED: Tune v1 description (Joseph OK), 2.2 opener (two detectors), GENIE v3 names after the physics.

## Sec. 3.2 (about 2,000 -> 450 words)
OUT -> records: estimator and binned-limit equations and derivation (eq:negweight-continuous, -purity, -rb, eq:purity-weight, eq:background-binned-loss/-ratio);
  table tab:negweight and figure fig:negweight-ratio with their learner caveat; covariance propagation and mean-centering; the 5D spot check;
  median 0.44% / max 10.1% bin shifts and the 5.45 sigma maximum; the score >= 0.53 / no-clip 2D fact; the long 5D caption detail.
KEPT: 5D residual figure (fig:bkg-residual-note).
OPEN: OmniFold-HI (Falcao) and generative unfolding (Butter) are cited only here; default KEEP as one clause unless Joseph drops them.

## Sec. 3.3 (about 1,800 -> 560 words)
OUT -> records: the 43 bands and the next-largest bands (2.36/1.50/1.44%), flux 4.01% comparison, MINOS energy-scale note; sqrt-trace 0.407, IBU 1.02,
  eigenvalue/correlation detail; figure fig:c2-stat-spectra; five seed settings; the late group (+1.26%, 5-6% above unity) and window definitions;
  the 9.9% integral effect; V_prior 84th percentile, maximum, 59% / 52 bins; the projection and integral formulas and the inversion pointer;
  equations eq:muon-covariance-block-sum and eq:sixteen-cell-covariance (cited only from records); 5D scale-factor derivation detail;
  R02/R03/R11 prior cells; energy-response +19%; per-playlist step detail; records pointers.
KEPT: Table 3 (budget), Fig. runperiod-steps.
NEW CLAIM: IBU vs OmniFold median absolute bias 0.45-0.60% vs 0.67-0.85% (from records_noteapp_supplementary.tex) -> new check_sec4 row.

## Knock-on edits
Sec. 4.1: the purity-vs-negative-weight paired-test sentences leave (they now live in 3.2). Sec. 4.2: "negative-weight refinement removes most of the
  high-W bias" leaves. Sec. 6: the purity-bias sentence cites Sec. 3.2 instead of Secs. 4.1 and 4.2.
