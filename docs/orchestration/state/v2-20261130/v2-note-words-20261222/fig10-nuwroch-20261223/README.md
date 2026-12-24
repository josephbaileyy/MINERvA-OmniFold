# Fig. 10 with NuWro on hydrocarbon, at 139.57 MeV: PRELIMINARY (2026-12-23)

Takes the place of `../fig10-20261223`. NuWro is now the sample run directly on hydrocarbon (`docs/orchestration/state/v2-5d-20261222/fd/nuwro-ch-20261223`),
drawn with a filled marker and named "NuWro". GiBUU stays on carbon, with open markers.

Drawn by `nd-unfolding/v2_fived16_figure.py` from two committed files, given by their sha256:

    python -I nd-unfolding/v2_fived16_figure.py \
      --data-product docs/orchestration/state/v2-5d-20261222/fd/with-vf/data-product/fd_data_product_vf.json \
      --data-product-sha256 c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2 \
      --stage-g docs/orchestration/state/v2-5d-20261222/fd/nuwro-ch-20261223/fd_g_readout.json \
      --stage-g-sha256 1cc374c64b601f7132002cef2137b853d1a25b67c746ad835be720c165d5b9d8 --out NEW_DIR

- `fived16_combined.pdf`: the figure, for `docs/analysis-note/make_figures.sh` to install.
- `fived16_combined_values.json`: the drawn numbers and the figure's sha256, as the program wrote them.

Compared with `../fig10-20261223`: the sixteen integrals, their uncertainties and the other four predictions are the same numbers; the page size and the fonts are the same.
In the picture, only NuWro's points and the legend differ (parts of the legend moved by about a pixel, because "NuWro" is shorter than "NuWro (C)").
NuWro's sixteen differences are those of `nuwro_ch_values.json` (to 4e-15 of a percentage point). The program before this change still draws the earlier figure byte for byte.
