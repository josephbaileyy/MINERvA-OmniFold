# NEUT for a MINERvA medium-energy prediction: scoping (ens-build, 2026-12-19)

This is a scoping note only. No job was run, no NERSC contact was made and no one was contacted. It was asked for by the director on 2026-12-19, as pull-forward work. Joseph's words, as relayed by desk: "open note items we wanted to start investigations for like neut". It builds on eav139's cost record [S2] and does not repeat its costing.

## What already exists

- **The comparison paper used two NEUT configurations, but not a stated version.** The 2D reference, MINERvA arXiv:2106.16210 [P], compares "NEUT with Spectral Function" and "NEUT with Local Fermi Gas" (Table I, PDF p. 13).
  - Their standard χ² over 205 d.o.f. is 9151 and 6251; the log-normal χ² is 10020 and 7452.
  - Footnote 2, PDF p. 10: "Predictions for NuWro and NEUT were produced using NUISANCE [76]".
  - Its only NEUT citation is [75], Hayato, Acta Phys. Polon. B 40, 2477 (2009). **No NEUT version number appears in the paper.** This was checked against the full text: all 8 lines that mention NEUT were read.
  - The data are normalized to the flux integral over "neutrino energies between 0 and 100 GeV" (PDF p. 5).
  - Its arXiv ancillary files hold both predictions on the published 205-bin grid (`..._NEUT_SF.txt`, `..._NEUT_LFG.txt`; sha256 in [S2] §2).
- **Other MINERvA comparisons that name a version.**
  - The MINERvA SIS paper, Lozano et al., arXiv:2503.20043 (PRD 114, 072001), compares "NEUT 5.4.1" ([L] lines 435, 455).
  - Sajjad Athar & Morfín (arXiv:2006.08603), Fig. 27, shows NEUT 5.4.0 at 6 GeV on Fe ([L] line 250).
- **A public NEUT 5.8.0 build.**
  - `github.com/neut-devel/neut-quickstart` has no licence file and no citation section.
  - Its README gives the image `picker24/neut580_quickstart:alma9` and the options `-n`, `-t|--target <C|O|CH|H2O|Fe>` and `-f|--flux <file.root><,histname>`, so a CH run with our flux is `neut-quickstart -n N -t CH -f flux.root,hist -o out.hepmc3`. That command is assembled from the option list, not quoted. The README also says "Flux histogram should be binned in GeV". This README was fetched on 2026-12-19.
  - Its contact line names Luke Pickering ("… or raise an issue"; the address is not repeated here). For "equivalent images with other version of NEUT", the README says to contact him.
  - The base image is `picker24/neut_580:alma9` [S2] l.12. Its default card is named `neut_5.4.0_1GeV_C.card` [S2] l.32.
- **CVMFS.**
  - There is no `neut` product on larsoft: `ls` rc 2 [C] l.470-472.
  - A `neut` directory exists in NOvA's externals [C] l.532, l.687. Its versions were not listed. The listing was taken on the 2026-11-30 probe, from a login node.
  - No NERSC install of NEUT is recorded in this repo.
- **What our pipeline already provides.**
  - GENIE, NuWro and GiBUU samples, plus a "one reader each" design for a further generator ([R] l.10).
  - The ME FHC νμ flux histogram, which NuWro already uses [S2] l.38.
  - NEUT does not join C_model [S2] l.50.
  - On the note side, the records print "These exclude NEUT" ([N4] l.92) and the outlook names "a fifth external generator, NEUT" ([N6] l.114).

## Which version and configuration would give our ME prediction

- **Default proposal:** NEUT 5.8.0 from the public image, on CH with the ME FHC νμ flux, in two samples, SF and LFG, to mirror the paper's pair [S2] §3.
  - Validate by reproducing the two anc files on the paper's published grid [S2] l.51. A mismatch would mean our 5.8.0 configuration is not the paper's, and the paper does not say what its configuration was.
- **Unknowns only the NEUT side can settle:**
  - whether a 5.4.x image matches the paper's predictions better;
  - which card values give SF and LFG;
  - which defaults hold for 2p2h, pion production, DIS and FSI.
  The card values are to be read from the image in a pilot, never typed from memory [S2] §3.
- **Energy range.** The data convention runs to 100 GeV [P] PDF p. 5. The analysis flux histogram is cut to [0.5, 50] GeV [S2] l.38.
- **Cost.** Use eav139's estimate as is [S2] §4:
  - pilot: ≤ 0.5 CPU node-h;
  - full SF + LFG: ≤ 2 CPU node-h;
  - effort: ~20 lane-h + ~4 gate-h, then 2–3 days after a GO.

## Asks for Luke Pickering (for Joseph's email; he sends it)

Desk says a 12-16 draft to Luke already covers ask 1. Desk does not know whether it was sent.

1. **Terms.** May predictions made with `picker24/neut580_quickstart:alma9` / `neut_580:alma9` be published? What should be cited: the NEUT version, a paper, a DOI?
2. **The paper's predictions.** Which NEUT version and card produced the NEUT SF and LFG predictions in arXiv:2106.16210 (made with NUISANCE)? Can those cards be shared?
   - In particular, the NEUT version and the card values of each curve, such as `NEUT-MDLQE` and `NEUT-MAQE`. The paper names only the nuclear model ("NEUT with Spectral Function", "NEUT with Local Fermi Gas", Table I, [P] l.970–971) and cites NEUT generically ([75], [P] l.1533–1534). The anc files and their README give no settings either (searched 2026-12-20). <!-- absence-ok: grepped pdftotext -layout of the pinned PDF [P] for MAQE, MDLQE, M_A, axial, "NEUT 5", version, NEUT (the axial/version hits are GENIE 2.12.6 and GEANT4, l.177-199, 256), and the three anc files (NEUT_SF.txt, NEUT_LFG.txt, README.txt) for the same: 0 hits -->
3. **An older image.** Is an image with that version (e.g. 5.4.x) available? The README says to ask.
4. **Recommended configuration** for an inclusive νμ CC prediction on CH at ~6 GeV mean energy with a 0–100 GeV flux. Is NEUT's DIS/hadronization valid above 20 GeV? Which SF and LFG settings are current?
5. **Output and normalization.**
   - Does the NuHepMC output carry every final-state particle that E_avail needs (π⁰, γ, nucleon kinetic energy)?
   - What units does neutvect-converter give the flux-averaged cross section in?
   - How is the free proton handled in the CH preset ([S2] l.41)?
6. **Acknowledgement.** Does he expect authorship, or only an acknowledgement, if NEUT curves appear in the paper?
7. **Angle cut in the anc files.** Do `NEUT_SF.txt` and `NEUT_LFG.txt` apply the signal definition's θμ < 20° ([P] l.163–166, p.2), or only p∥ > 1.5 GeV/c? The anc README does not say. <!-- absence-ok: read the anc README.txt in full and grepped it for theta, angle, 20, deg -->(Added 2026-12-20, director.)
8. **Flux.** Were the NEUT curves made with the paper's reweighted, ν-e-constrained flux ([P] l.181–191, p.3, refs [15] and [19])? Which integrated flux normalizes them? The paper gives 6.32 × 10⁻⁸ ± 3.9% per cm² per POT, averaged over the fiducial volume ([P] l.417–419). Our committed analysis flux integral (0–100 GeV) is 6.24 × 10⁻⁸ ν/cm²/POT (`Phi_t_0_100_m2_per_POT` in `docs/orchestration/state/v2-20261130/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/out/gen5d_fluxfix/phi_t.json.txt`, given there in m⁻²), 1.2% lower: inside the paper's 3.9%, but it would show if the curves were normalized to one and compared with the other. The paper does not use the word "PPFX". <!-- absence-ok: grepped pdftotext -layout of [P] for PPFX, case-insensitive -->(Added 2026-12-20, director.)

## Sources

- [P] arXiv:2106.16210, https://arxiv.org/pdf/2106.16210, fetched 2026-12-19. PDF sha256 `39b6b8f1e6a59007ce31f4da4ab1af50dd07b491f537a3bbd898d57e2271ef69`, read with `pdftotext -layout`; the PDF is not committed.
- [S2] `docs/orchestration/state/v2-20261130/eavail139/records-20261214/S2-NEUT-ESTIMATE.md`
- [C] `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/probe-b/out-cvmfs-20261130/listing.out`
- [L] `docs/orchestration/state/inelastic-high-region-20261011/literature/LIT-REPORT.md`
- [R] `3d-unfolding/genie/README.md`
- [N4] `docs/analysis-note/records_r04_higherdim.tex`
- [N6] `docs/analysis-note/records_r06_limitations.tex`
- README: https://github.com/neut-devel/neut-quickstart (fetched 2026-12-19)
