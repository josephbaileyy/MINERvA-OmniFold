# Does Ref. [7] count inverse muon decay as signal? (2026-12-10)

**By** the `ibu-chi` lane (Claude Opus 5.5), on the director's request of 2026-12-10 (Joseph handed the call to the
director, and the lane settles the evidence). It decides (a′) or (a) for the 1,327 q3-undefined rows in
`../COSTING-v2-undefined-truth.md`.

## VERDICT

**IMD counts as signal under Ref. [7]'s stated definitions, though Ref. [7] never names it.**
- Its signal is every ν_μ charged-current event in the muon phase space.
- Its backgrounds are listed, and IMD (ν_μ CC with a μ⁻) is not among them.
- Its "other CC" category is signal.
- Its simulation (GENIE 2.12.6 + MINERvA Tune v1) is the one our MC is built on, and our MC holds the 1,327 IMD events
  in its truth signal.
- The sources are silent on IMD by name. No IMD or ν-e subtraction is described.

This is an inference from definitions, not a quoted statement. Whether Ref. [7]'s own MC files held IMD events is not
visible from its paper or data release.

## Evidence

Ref. [7] is MINERvA:2021owq, arXiv:2106.16210 v4, the version `register-prd-study` read. Its source was fetched today.
`ref7-excerpts.txt` holds the quoted lines, the e-print, main.tex and README sha256s, and the term greps.

1. **Signal definition: ν_μ CC, muon phase space only, with no restriction on target process.**
   - main.tex:69 (title) and :272 (abstract): "inclusive charged-current neutrino interactions on a hydrocarbon target".
   - main.tex:328: "we only report results for charged-current cross section where the muon angle with respect to the
     neutrino direction is less than 20°, the muon pT is less than 4.5 GeV, and the muon pz is between 1.5 GeV and 60 GeV".
2. **Backgrounds: other flavours, ν̄_μ and NC only.**
   - main.tex:339: "The background category contains charged-current events from other neutrino flavors and anti-muon
     type neutrinos as well as neutral-current interactions."
   - main.tex:343: "The predicted background contributions are subtracted".
   - ν_μ e⁻ → μ⁻ ν_e is a ν_μ CC event with a μ⁻, so it is in no listed background.
   - Normalization is per nucleon (main.tex:362: "divided by … the number of nucleons in the fiducial volume"). That
     sets units; it does not veto events on atomic electrons.
3. **"Other CC" is a signal category.** main.tex:331: "A final category is 'other CC', which contains CC events not
   belonging to the other categories, such as coherent charged pion production." An IMD event in the simulation would
   fall here.
4. **IMD is never named.**
   - In main.tex: 0 matches each for "inverse", "muon decay", "IMD", "nu-e" and "lepton scattering".
   - The 3 matches of "electron" are the in-situ ν-e flux constraint (:314, :376) and "electronics" (:324). None is a
     signal or background statement.
   - The data release `anc/README` has 0 matches for signal, background, inverse and electron. It describes file formats
     only.
5. **Generator: GENIE 2.12.6 with MINERvA Tune v1.**
   - main.tex:316: "GENIE … version 2.12.6".
   - main.tex:322: the modifications "referred to as \tune".
   - The paper does not say which GENIE channels are switched on. It is SILENT on whether IMD is generated.
6. **Our MC: same generator and tune, IMD present in the truth signal.**
   - The note says the unfolding's starting simulation is "MINERvA's tuned simulation (Tune v1, built on GENIE 2.12.6)"
     (`docs/analysis-note/primer_body.tex:158`).
   - In that MC, 1,327 truth-signal rows are IMD, with `mc_intType` 6, `mc_current` 1 and final state {ν_e, μ⁻}
     (`../imd-query/run-20261210/VERDICT.md`; rows and fields in that directory's committed `s.out.txt`, verifier
     console `verify.txt`).
   - They pass this event loop's signal, `truth::IsNeutrino` + `truth::IsCC`
     (`MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp:1717-1718`), and its muon phase space (`../README.md`
     finding 3).
   - So the GENIE 2.12.6 + Tune v1 configuration MINERvA ships does generate IMD.
   - Whether Ref. [7]'s production is the same files is not shown by any source cited here.

**What would settle it beyond inference:** a MINERvA statement or code for Ref. [7]'s signal cut, for example its MAT
`truth::IsCC` and any IMD veto. MAT's source is not in this repository. Asking MINERvA would be outside contact, which
is Joseph's act.

## Consequence for the costing

By Joseph's rule and this verdict, the comparison with Ref. [7] should carry the IMD term: (a′) of
`../COSTING-v2-undefined-truth.md`. Excluding IMD makes the 5D-projected muon cross section a different signal from
Ref. [7]'s in the pT < 0.075 GeV/c bins at high p∥ (−17.6 % to −28.4 % of their unfolded weight, `../README.md` §6).
The choice is the director's.

## Second read

Copilot CLI, `--model auto`, which ran `mai-code-2-flash` (from `read-r1/usage.json`; 0.86 AI credits, 1 premium
request). Verdict AGREE-WITH-CHANGES. `read-r1/report.txt` is the report, `read-r1/DISPOSITIONS.md` the answers.

## DIRECTOR RULING 2026-12-10T20:51:58Z

The director accepted the verdict after spot-checking `ref7-excerpts.txt` at 6a7dee83 (main.tex:339, :331). Ruled for v2:
- **The 1,327 q3-undefined rows (IMD, `mc_intType` 6): option (a′).** They are excluded from the cell integrals,
  because q3 is undefined. An IMD readout term is restored in the pT/p∥ comparison with Ref. [7], because Ref. [7]'s
  definitions count IMD as signal.
- **The 1,474 W-undefined rows: option (a).** Excluded, with the App. A.1 disclosure.
- **This is an INFERENCE from Ref. [7]'s definitions.** Ref. [7] never names IMD, and whether its simulation generates
  IMD is unshown.
- **Asking MINERvA** would be outside contact, so it is Joseph's to choose. Default: not asked.
