# Figure label audit, 2026-11-29: the figure job

**By** the limitation-resolver lane. The audit (2026-11-28) read every legend, axis and colour-bar label in the note
built from origin/main and listed each problem with a proposed label. Joseph picked from that table on 2026-11-29; the
director relayed his final list and bound every script below by sha256 before it ran. Presentation only: every drawn
array is equal to its installed recipe's.

Figures are named by label here: journal-editor's batch 2 removes `fig:eavailWband`, so the printed numbers shift.

## What changed

| label (file) | change |
|---|---|
| `fig:control` (`control_plots`) | p_T and p_∥ axes in GeV/$c$ with an italic c (q3 already was) |
| `fig:pull` (`MEFHC_5iter_pull_full`) | map axes in GeV/$c$ |
| `fig:c2-stat-spectra` (`c2_corr_spectra`) | eigenvalue unit gains /nucleon: [(cm²/(GeV/c)²/nucleon)²] |
| `fig:modedecomp` (`mode_decomp_mec_eavail_central`) | "refined 3D (this work)", "refined 3D − GENIE", "GENIE QE/RES/DIS/COH"; unit (10⁻³⁸ cm²/GeV/nucleon). "+ Valencia MEC (2p2h)" stays: a contribution, not a generator |
| `fig:q3excess` (`q3_excess_projection`) | lower y labels "4D purity-subtracted / MINERvA Tune v1 prior"; the map's colour bar, unlabelled before, the same; tick ranges with an en dash |
| `fig:eavailWexcess` (`paper_fig2_joint`) | "purity diagnostic / MINERvA Tune v1 prior", "purity diagnostic − MINERvA Tune v1 prior per cell (10⁻⁴⁰ cm²/nucleon)"; cell values with the minus sign U+2212 |
| `fig:fived16-headline` (`fived16_headline`) | row label "available energy" (was "hadronic energy") |
| `fig:sixteen-cell-generator-residuals` (`fived16_genresidual`) | legend "GENIE", "GENIE + MEC", "NuWro", "GiBUU", "MINERvA Tune v1" (versions and targets in the caption); "±√(V^(5D))_ii/f_i" (was √C_ii) |
| `fig:negweight-ratio` (`negweight_ratio_2d`) | colour bar "negative-weight / binned purity" |
| `fig:bkg-residual-note` (`paper_fig_bkg_residual`) | "low-capacity refinement control (60 pseudo-experiments)" (\estLowCap) |
| `fig:tension` (`tension_chi2_map`) | colour bar "signed χ² contribution" |
| `fig:tensionmodes` (`tension_mode_maps`) | each colour bar "eigenvector component" |
| `fig:ptslices`, `fig:pzslices` | the per-panel "×10ⁿ" removed (each panel is divided by its own maximum, so the power of ten misstated the factor by up to 10); y label "d²σ/dp_T dp_∥ / ÷ panel maximum" (two lines) |
| `fig:control-corner` (`control_corner`) | GeV/$c$; legend "MC signal + background (MINERvA Tune v1)"; r values with U+2212 |
| `fig:3dmodels` (`generators_vs_unfolded_band_central`) | "refined 3D (this work)", "GENIE", ratio "prediction / refined 3D"; GeV/$c$; the power of ten inside each (two-line) y label |
| `fig:eavail-marg` (`eavail_marginal_vs_paper_pull_full`) | box "mean = 0.16", "SD = 0.83" (the producer's --sd-label; it computes `pull.std()`, the SD about the mean), "distance per bin = 4.98" (appC's words); "Standardized difference", "Bins" as Fig. 3 prints them; GeV/$c$; the box moved to the histogram's upper right |
| `fig:gbdt-bias-spread` (`gbdt_bias_spread`) | panel titles "nominal truth", "GENIE + MEC reweighting (W2)", "NuWro reweighting (W3)"; legend "109 joint cells (J)", "27 joint cells (H2)", below the shared x label; "fractional residual" |
| `fig:gbdt-prior` (`gbdt_prior_response`) | titles "109 joint cells (J):", "27 joint cells (H2):", "(E_avail, W) projection (EW):"; y "Shift of the unfolded result under W3 (%)" |
| (records target) `migration_resolution` | GeV/$c$ (make_control_plots.py's shared labels) |

Captions, each paired with its figure: `fig:modedecomp` ("refined 3D projection", "the refined 3D result"),
`fig:eavailWexcess` (\resFiveAxis), `fig:fived16-headline` ("available energy"), `fig:sixteen-cell-generator-residuals`
(GENIE 2.12.10 without and with Valencia MEC, NuWro 21.09, GiBUU 2019), `fig:bkg-residual-note` (\estLowCap),
`fig:3dmodels` (GENIE 2.12.10, NuWro 21.09, GiBUU 2019; the versions as sec5_multidim.tex:131 cites them).
`limitations-export.tsv` row n40 is re-anchored to the new `fig:modedecomp` caption sentence (`--check` PASS).

**Not here.** `fd_g_fig_modes.pdf` (`fig:fived16-modes`): pinned to the V_F chain's NERSC render through
make_values_fived16.py FIGURES, which a laptop cannot reproduce; the director's ruling (b), its own job. The body text
at appB_negweight.tex:101 still says "low-capacity negative-weight refinement"; only the caption was in scope.

## Producers and tools changed (sha256, all bound by the director before running)

`2d-unfolding/compare_to_paper_fullcov.py` 3bf0f14c, `2d-unfolding/diagnose_tension.py` f1ff26b1,
`2d-unfolding/plot_2d_paper_comparison.py` 988194c1, `2d-unfolding/plot_negweight_ratio.py` 9eb128c9,
`note-fig18-20261121/tools/compose_fig18.py` 63a9dee0, `note-figfonts-20261128/tools/housefont_run.py` 700dc0f3,
`note-figfonts-20261128/tools/run_eavail.sh` 929f793b, `note-figpass-20261119/tools/compose_family4.py` c1367e86,
`note-figredraw-20261123/tools/fig_m3_background.py` 7429df69, `note-figround-20261121/tools/compose_fig3_round.py`
380ac2b3 (Fig. 3's inset remover also matches "distance per bin"), `note-q3fig-20261121/tools/compose_q3_labels.py`
db07d4ed, `note-vffigs-20261126/tools/make_fig_fived16_genresidual.py` d65da659, `.../make_fig_fived16_headline.py`
13d21d91, `fd/c2-efficiency-20261127/c2_corr_figure.py` d5f4acb9, `nd-unfolding/gbdt_model_dependence/analyze.py`
de589bf5, `nd-unfolding/make_control_plots.py` e1445f7a, `nd-unfolding/plot_control_corner.py` 6a34927d,
`nd-unfolding/q3_excess_projection.py` b5fa064f, `publication/release/figs/make_figs.py` fd138d37.
The record tools are edited in place, as #1473 did: the earlier records' committed runs stay as their history.

## Recipes

[`tools/run_labels.sh`](tools/run_labels.sh) (a6dd9f23) `<W> <negweight inputs> <FR>` runs each figure's installed
recipe from W's own scripts: run_q3.sh, regenA4_run.sh, run_tension_c.sh, run_ptslices.sh, run_eavail.sh,
run_negweight.sh unchanged, and the tune-v1, FIGS-REPORT, c2, vffigs, figredraw and gbdt arm commands as written (its
header lists each). It refuses unless the 3D root (0dd94830), RC7 fig_arrays (72394a2b) and the two negweight files
match their pins. Laptop, figenv (matplotlib 3.10.8 / 3.11.2, ROOT 6.40.04), miniconda3 for the two that ran there,
BLAS threads 1, SOURCE_DATE_EPOCH=0, 0 node-h.

- **Arm 0:** W = a detached worktree at origin/main 6acfe7377. **Arm 1:** W = this branch.
- **After merging origin/main 71ac6151f** (batch 2: Fig. 20 removed, appC/appD/sec5 text): both arms re-run on the
  merged trees (arm 0 at 71ac6151f). The run files in [`runs/`](runs/) are these. Arm 1 reproduces the 21 files
  installed before the merge (14 byte-equal, 7 equal with the date masked; [`runs/post-merge-vs-installed.txt`](runs/post-merge-vs-installed.txt)).

## Checks ([`runs/CHECKS.txt`](runs/CHECKS.txt), `tools/checks_labels.py` dfeda4d8: CHECKS :: PASS)

1. **Arm 0 reproduces every installed file:** 14 byte-equal, 7 equal with the date masked (equal_mod_date.py).
2. **The data are unchanged:** for every capture, the drawn arrays are equal (members, order, dtype, shape, bytes)
   and the artist index is equal but for labels; every label and string change is listed in CHECKS.txt. The three
   steps without captures (joint, c2, gres) list their pdftotext word changes; their producers check their plotted
   values against their records.
3. **Arm 1's files:** no glyph off the page (pdfminer, which does not clip: pdftotext silently drops clipped text,
   which is how a clipped third line of `fig:eavailWexcess`'s colour-bar label first escaped), and no overlapping
   words beyond the pairs arm 0 has. The five LOOK lines are lines of one multi-line label touching in pdftotext's
   ascent/descent boxes, each checked on the render.
4. **Every arm-1 render inspected.** Two text-over-data defects no text check sees were found and fixed:
   `fig:eavail-marg`'s wider box over the central bars (now upper right, with an assertion that it covers no bar or
   line) and `fig:gbdt-bias-spread`'s legend over error bars (a probe showed every inside location covers data).
5. **The note** (main_note, built from this branch after the merge and from origin/main 71ac6151f): 69 pages each, no
   undefined reference, no overfull box, and all 234 figure, table, section and appendix labels on the same pages.
   (Before the merge, against 6acfe7377, section starts from p. 24 to p. 36 had moved one page; batch 2's text
   changes absorb it.) `gbdt_bias_spread` is 22.4 pt taller (476.3 × 261.7 pt, was 476.3 × 239.3); it prints at
   \linewidth, so its width is unchanged, and it floats on the same page. check_body_pointers PASS; limitations_export --check PASS; check_sec4_receipts PASS (109/109).

**Layout rounds** ([`runs/rounds.txt`](runs/rounds.txt)): `fig:3dmodels` three (two-line labels; margin 0.118 and
wspace 0.56; tick labels paired by tick with a label × 10^expo = location assertion and a span-relative in-view
tolerance, the first form having paired by list position and kept an out-of-view tick); `fig:gbdt-bias-spread` four
(the fourth approved by the director); `fig:eavail-marg` one; slices, `fig:eavailWexcess`, `fig:gbdt-prior` one each.

**Known looseness.** compose_fig18.py's own `check_texts` filters ticks with an absolute 1e-12, which on 1e-38-scale
axes keeps every tick; it can only over-refuse (fails closed). Left as is (the director, 2026-11-29).
The c2 record's README still quotes c2_corr_figure.py a8dfd306 and the figure f7ac9a0e as of 2026-11-27; this record
supersedes both (d5f4acb9, figs/SHA256SUMS).
