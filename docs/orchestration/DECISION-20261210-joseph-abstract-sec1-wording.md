# DECISION 2026-12-10: Joseph's wording for three abstract sentences and the Sec. 1 beam citation

Joseph's decision, relayed by the desk session (which verified his words) through the laptop director: "yes lets do the
wording I did in the message I sent if its okay and fold them into teh overnight overleaf pushes". He had sent the
wording to the co-author; the co-author had not yet replied, and Joseph decided anyway. Recorded by the note director
(director-note). The title, the abstract and Sec. 1 are Ben's frozen span (DECISION-20261205); this is Joseph's own edit
of it, so `check_sec4_receipts.py`'s BEN-FREEZE pins move (sec_intro.tex and main_note.tex; sec2_datasets.tex unchanged).

1. **Validation sentence.** Was: "As part of our validation, we marginalize over the hadronic observables to reproduce
   MINERvA's published muon-only two-dimensional cross section to about $1\%$ across the full phase space." Now:
   "Summed over the hadronic observables, the five-dimensional result agrees with MINERvA's published muon-only
   two-dimensional cross section to within $2.5\%$ in each muon quadrant." (The about-1% agreement is the separate
   muon-only unfolding's integral; the largest quadrant difference from Ref. [7] is 2.43%, printed 2.4% in Sec. 5.3,
   check_sec4 S5R-P9. Joseph chose 2.5% as the bound.)
2. **Deficit and DIS sentences.** Was: "We recover the established MINERvA deficit of low-momentum-transfer multinucleon
   interactions and localize a residual high-$\Eavail$ excess to the deep-inelastic region, where all four tested Monte
   Carlo generators underpredict the data." Now: "Adding the Valencia 2p2h contribution to GENIE 2.12.10 closes about
   half of the gap to the data at low available energy, and all three hydrocarbon generator predictions lie below the
   unfolded integrals in every high-transverse-momentum cell." (Shape-only, the low-recoil share is 0.181 against Tune
   v1's 0.183; the high-energy, high-mass share is 0.380 against 0.361, z = 1.95, uncalibrated: Sec. 5.3. Both new
   claims are Sec. 1, 5.2, 5.3 and 6 statements.)
3. **Release sentence.** Was: "In addition to presenting the five-dimensional cross-section in a discrete set of
   phase-space voxels, we also release the full unbinned data and accompanying software." Now: "In addition to presenting
   the five-dimensional cross section in sixteen phase-space voxels, we also release their covariances, per-event
   weights on the simulated events, and accompanying software." (No data events are released; App. A.1.)
4. **Sec. 1 beam citation.** "Fermilab's medium-energy NuMI beam" now cites Adamson et al., "The NuMI Neutrino Beam",
   Nucl. Instrum. Meth. A 806 (2016) 279-306 (`Adamson:NuMI2016` in technote.bib; checked against INSPIRE record 1384774,
   the arXiv abs page and OSTI 1221319). `MINERvA:2016iqn` (Aliaga et al.) stays in Sec. 2.2 for PPFX.

The note director suggested 2.4%, "their covariance" and "regions" for consistency with the body; Joseph's wording is
used exactly as sent (both suggestions are consistency, not correctness). Carried in App. A round 2's push.
