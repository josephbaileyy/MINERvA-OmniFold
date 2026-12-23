# Fig. 2 of the note at 139.57 MeV (`paper_fig_bkg_residual.pdf`)

PRELIMINARY. Drawn by note-exec on 2026-12-23 at the director's request, to replace the 135 MeV figure in the note together with its text and caption.

- **Figure:** `figs/paper_fig_bkg_residual.pdf` (`figs/SHA256SUMS`). The plotted numbers are in `fig2_heatmaps_data.json`.
- **(a) Binned purity subtraction:** the nine fits with background of `purity139-20261222/bias-139.json`, from -4.03% to +1.47%.
- **(b) Negative-weight subtraction:** the 42 cells of `closure139-20261222/nominal-153-result-20261223/result.json`, 40 pseudo-experiments, from -0.15% to +0.06%. No cell is beyond 3.6 standard errors, so
  none is bold.
- **Program:** `tools/make_fig2_139.py` imports the 135 MeV figure's program (`2d-closeout/stageF/methods/note-q12-fig2-20261212/tools/make_fig2_final.py`) unchanged and replaces only its numbers. The
  layout, the titles and the one color scale, -4.5% to +4.5%, are the same.
- **Checks:** `bash tools/run.sh <checkout>` writes `runs/CHECKS.txt`. The old program still gives today's 135 MeV figure byte for byte. Two runs of the new one agree byte for byte.
  `tools/check_values.py` reads the 84 printed numbers from the PDF by their position and compares each with its JSON value. No texts overlap, and every capital is at least 2.0 mm high.
- **One cell of (b) prints "−0.00"** (E_avail below 0.1 GeV, W above 3 GeV): the value is -0.0004%. The program for the 135 MeV figure prints small negative values this way, and it was kept.
