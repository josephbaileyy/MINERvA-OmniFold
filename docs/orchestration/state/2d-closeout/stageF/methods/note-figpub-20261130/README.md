# Figs. 4, 16 and 17: MINERvA's result no longer called "published" in the legends (2026-11-30)

**By** the limitation-resolver lane. Joseph decided to stop calling Ref. [7] "published" (relayed by rewrite-helper and the director). The director bound every script by sha256 before it ran. This is a label-only redraw; the plotted values are unchanged.

| Figure (note) | Installed file | Legend before | Legend after |
|---|---|---|---|
| Fig. 4 | c2_corr_spectra.pdf | MINERvA published statistical covariance | MINERvA statistical covariance |
| Fig. 16 | MEFHC_5iter_xsec_paper_pt_slices.pdf | Published (PRD 104, 092007) | MINERvA (PRD 104, 092007) |
| Fig. 17 | MEFHC_5iter_xsec_paper_pz_slices.pdf | Published (PRD 104, 092007) | MINERvA (PRD 104, 092007) |

Fig. 2 is minerva-lib's separate job. JE's caption PR follows these installs.

## Code (sha256, each bound by the director before it ran)

- `fd/c2-efficiency-20261127/c2_corr_figure.py` c43c8ffb: SERIES' StatOnly legend string. Its test, `test_c2_corr_figure.py` bc7ddaca, expects the new string.
- `note-figpass-20261119/tools/compose_slices_markers.py` 43e67fde: the final legend's rename map gains `ct.PUB → "MINERvA (PRD 104, 092007)"`.
  - `compose_tier2.PUB` ("Published (PRD 104, 092007)") is also the key the composer uses to find the source figures' artists. It is therefore left as it is upstream, and only the legend text changes.
  - The recorded recipes are not changed: `regenA4_run.sh` and `note-figfonts-20261128/tools/run_ptslices.sh`.
- [`tools/run_pub.sh`](tools/run_pub.sh) c2f910a6 runs each figure's installed recipe from a worktree W:
  - a4: `regenA4_run.sh` → pz slices;
  - pts: `run_ptslices.sh` → pt slices;
  - c2: `c2_corr_figure.py`, here under `capture_palette.py` so that its drawn arrays can be compared.

  Arm 0 has W = a detached worktree at origin/main 1a2e8a5a7. Arm 1 has W = this branch, with the bound edits not yet committed (hence `dirty=4` in [runs/arm1-steps.txt](runs/arm1-steps.txt)).
- [`tools/checks_pub.py`](tools/checks_pub.py) 600a5212 (the third and final version; see below).

## The expected rename set, from the pipeline's structure

- **Slices:** the slice rename is made in one place, the legend step of `compose_slices_markers.py`. That step runs in both a4 and pts and draws both slice figures, as .pdf and .png, into its capture layer `FR/<step>/cap/sl/`. So the rename is expected in exactly {a4, pts} × {pt, pz slices} × {pdf, png}: 8 captures.
- **The earlier layer:** regenA4's fig2 step also draws the slice figures, as an earlier layer under `cap/fig2/`. The markers step does not touch that layer, so it must be unchanged.
- **Fig. 4:** the rename comes from the c2 producer's own SERIES string, so it is expected in `c2/cap/` only.
- **Everything else** has no changed producer and must be identical outright: fig2, fig3, tension and the projections.

The total is 9 renamed captures and 24 identical ones. Checker run 3 confirms this set.

## Checks ([runs/CHECKS-run3-600a5212-PASS.txt](runs/CHECKS-run3-600a5212-PASS.txt): CHECKS :: PASS, 41 OK)

1. Arm 0 reproduces each installed file: c2_corr_spectra (c2320c58) and the pt slices (f2cba70a) byte-equal, the pz slices (df8c59e9) equal once the date is masked.
2. Data: every one of the 33 captures has equal drawn arrays and an artist index equal apart from labels.
   - The 9 captures named above differ in labels and strings by exactly their one rename: each slices capture removes {"Published (PRD 104, 092007)": 1} and adds {"MINERvA (PRD 104, 092007)": 1}; c2 has the same pattern ×2 with its own strings.
   - The other 24 are identical outright.
3. No overlapping words beyond arm 0's, and no glyph off the page (pdfminer).

Also: pdftotext finds "published" 0 times in each new file, against once in each old one.

**Earlier checker runs (kept as evidence; both failed on checker defects, with the data unchanged):**
- **Run 1** ([runs/CHECKS-run1-ac32e3d2-FAIL.txt](runs/CHECKS-run1-ac32e3d2-FAIL.txt)): the rename was keyed to the one installed capture per step, so the sibling slice figure and the .png copies in each `sl/` layer were wrongly required to be identical. 6 FAIL lines, each with equal arrays and the intended rename only.
- **Run 2** ([runs/CHECKS-run2-4f160202-FAIL.txt](runs/CHECKS-run2-4f160202-FAIL.txt)): the rename was keyed by figure name alone, so fig2's earlier slice layer was wrongly required to carry it. 4 FAIL lines, each with equal arrays and no change.
- **Run 3** keys the rename by (capture directory, figure name), which is the structure stated above. The director bound each version before it ran and froze the checker after run 3.

## Installed

[figs/](figs/) holds the three files ([figs/SHA256SUMS](figs/SHA256SUMS)): c2_corr_spectra 071c9efa, MEFHC_5iter_xsec_paper_pt_slices 2695647a, MEFHC_5iter_xsec_paper_pz_slices 5ca16fde. `docs/analysis-note/make_figures.sh` installs them from here; the label audit's lines for these three files carry a layered comment.
