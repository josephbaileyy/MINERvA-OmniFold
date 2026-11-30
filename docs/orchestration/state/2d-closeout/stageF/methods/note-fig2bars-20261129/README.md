# note-fig2bars-20261129: Fig. 2 (fig:xsec) with covariance bars, log p∥ and a legend strip

Fig. 2 shows the two muon-momentum projections (`MEFHC_5iter_xsec_proj_pt`, `_proj_pz`). Until now its upper panels
carried the statistical bars of the reweighted simulated events, and its ratio panels carried bars as well. This record
replaces them with the covariance bars, sets out the two series side by side, puts p∥ on a log axis, and moves the
legend into its own file. Every plotted marker, step and ratio point keeps its value; only bars, styles, the p∥ axis
scale and the legend change.

Installed (`make_figures.sh`, the block "2026-11-29 (Fig. 2, fig:xsec ...)"; `figs/SHA256SUMS`):

| file | sha256 | in the note |
|---|---|---|
| `MEFHC_5iter_xsec_proj_pt.pdf` | 8f3c7445e7adcfb881c8dc4d8e69144f3e0c1d0eb164d058f81db5d85d07badd | width=0.49\textwidth |
| `MEFHC_5iter_xsec_proj_pz.pdf` | bc2a3230b63b8e6f07ef81243fb2641a4321c7376e0f228268ab08113d16775a | width=0.49\textwidth |
| `MEFHC_5iter_xsec_proj_legend.pdf` | 81b874b65e3c98a8d710f0d01d64dc3d3e802e75c75133a4c3135b02faba37ce | width=\textwidth, above the two panels |

The legend file is new. Its `\includegraphics` row and the caption changes (the upper panels have no bin-width bars;
p∥ is on a log axis; the bars are now the covariances') are journal-editor's caption PR, which stacks on this one.

## Decisions (Joseph's, via the director, 2026-11-29)

1. **Option (A), plain ratio panels.** Upper panels: this work's bars are sqrt(diag(J V(2D) Jᵀ)), with V(2D) the
   2D result's covariance (`fd/receipts-cov2d/g2r/re2shapes/run2/g2r/outA/cov2d_Q_205.npz`, its Q, byte-equal to the
   deposit's `result_2d.npz` Q_R) projected with the plotted widths; p∥ is exact; in pT the six bins with a moved
   edge (0, 1, 3, 4, 5, 6) take V(2D)'s fractional σ on our grid times the plotted value. The published bars are the
   published TotalCovariance projected the same way on the published grid. Ratio panels: central values only.
2. **Headroom (director's ruling 2):** the upper top is the producer's own rule, 1.05 x the largest plotted value,
   now with the bar ends included (pT 3.82974e-38 → 4.01847e-38; p∥ 6.52950e-39 → 6.84745e-39).
3. **Presentation (codex-school2's suggestions, then its sizing for option (ii)):** the two series side by side by a
   fixed display offset of ±1.5 pt (published left, this work right; the data x stay the bin centres); this work as
   open circles 4.0 pt, the published squares 3.5 pt; no upper bin-width bars; the blue prior 1.6 pt under the 0.9 pt
   dashed published prediction; the ratio panels' unity line grey; the legend strings "Tune v1 (OmniFold prior)" and
   "Tune v1 (published prediction)".
4. **Log p∥ ("lets try log for both fig 2 and fig 12"):** the p∥ figure's upper and ratio panels share one log x axis
   with Fig. 19's range (1.5, 60) and major ticks (2, 5, 10, 20, 50), read from `note-fig18-20261121/tools/compose_fig18.py`;
   no minor ticks (measured).
5. **Legend, option (ii):** on the log axis every in-axes legend position covers plotted points, so the legend is a
   frameless 2x2 strip on its own page, exactly \textwidth (468 pt) wide, set at width=\textwidth above the two panels.
   Its font is the panels' legend size times the p∥ page's print scale (0.49 x 468 pt over the saved p∥ PDF's MediaBox,
   228.350 pt): 7.8279 x 1.00425 = 7.8612 pt, the size the panels' text prints at.
6. **Page rule (director):** the pT page is unchanged; the p∥ page keeps x0, y0 and height, and its width changes
   (3.1768 → 3.1079 in), because the linear axis's "60" tick label hung past the right spine.

## Recipe

`tools/run_fig2.sh <worktree> 1 <tier1/units/e/er.root> <FR>` runs `capture_palette.py` over `remap_anc.py` over
`tools/compose_fig2_r4.py`, which runs the installed recipe (`note-figround3-20261121/tools/compose_fig2_r3.py`)
unchanged with one more wrapper at each projection's first save (arm 1). Arm 0 is the installed recipe itself.
`tools/fig2bars_lib.py` holds the projection arithmetic. Every input of r4 is pinned by sha256: E's `er.root`
(5171c7b8…), our grid's `units/old/er.root` (13cf436d…), V(2D) (ff66b91d…) and the published covariance file
(6c6dce72…). `tools/compose_fig2_preview.py` draws `fig2_note_layout.png`, the page as the note prints it (not
committed, as a PNG; its sha256 is in `runs/final2.sha256`).

Installed render: `runs/steps.txt` (W = 0b3c57f2, 2026-11-29T21:02:01Z). After merging main (2ed0113e1) the merged
tree re-ran and reproduced it: PNGs byte-equal, PDFs equal with the creation date masked
(`runs/post-merge-vs-final2.txt`).

## Checks

- **r4's own (each failure stops the run):** markers equal to J_E x_E and J_pub x_pub at the bin centres to 1e-12;
  positive controls `\uqIntegral` 4.7591% (prints 4.76) and `\uqPaperIntegral` 4.6094% (prints 4.61); full/diag > 1
  in every bin; the top rule; every artist keeps its data except the named bar artists; the offsets as drawn; no
  overlapping texts; no new glyph off the canvas; every glyph on the page; the page rule; the log axis; no minor ticks;
  the legend file's MediaBox.
- **`tools/checks_fig2.py` (arm 1 against arm 0 and the installed figures): `runs/CHECKS.txt`, CHECKS PASS, 37 ok.**
  Arm 0 equals the installed figure (date masked); the data missing and new in arm 1 are exactly the named bar
  artists; the presentation values; the log axis against Fig. 19's source, read independently; the texts (y labels
  may only be added, pT's x labels unchanged, p∥'s exactly 2, 5, 10, 20, 50, the four old legend strings out of the
  axes); the page rule against arm 0's MediaBox; the legend file (468 pt, its four strings, 2 columns, its font from
  arm 1's p∥ MediaBox); the drawn bar segments equal to the record's numbers; the ratio points unchanged.
- **`tools/negctl_checks_fig2.py`: `runs/negctl.txt`, 17 of 17 caught.** Each control breaks one recorded or written
  fact in a copy of arm 1 and must be caught by the named check.
- **Tests: `runs/tests.txt`.** `test_fig2bars.py` 12 OK (projection arithmetic, the moved-edge rule, refusals);
  `test_fig2bars_page.py` 10 OK (the page check, the page rule, both Fig. 19 readers, drawn ticks, the legend writer).

## Independent read

Grok (grok-4.7, high reasoning effort, read-only sandbox, from a directory of copied inputs only) read the tools and
outputs at 5910e0f9 against decisions 1-6 and reported three minor findings, all confirmed and fixed in 0b3c57f2:
the legend font had been scaled by Agg's tight page rather than the saved PDF's (7.920 pt, 0.75% larger than the
panels' printed text); the checks let any digit tick label on p∥ come or go; the no-minor-ticks record was a literal,
not a measurement. Each fix has a negative control.

## What Joseph saw, and the difference from it

Joseph chose option (ii) from `preview_ii_strip.png` (1c4309ef…) and approved the final. The installed layout
(`fig2_note_layout.png`, 94942dd2…, `runs/final2.sha256`) differs from that preview only inside the legend strip: anti-aliasing, because
the final legend is a 468 pt (\textwidth) page with the legend centred in it where the preview used a tight 305.3 pt
page centred by the mock-up, and its font, 7.920 → 7.861 pt (0.75% smaller, the size the panels' text prints at;
Grok's read, approved by Joseph). The panel PDFs differ only in creation metadata and the panel PNGs are byte-identical;
there is no data or layout change otherwise.
