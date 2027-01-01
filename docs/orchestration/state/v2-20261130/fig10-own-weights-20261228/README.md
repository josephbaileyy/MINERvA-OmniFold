# Fig. 10 with the missed events' own weights in our uncertainties, at 139.57 MeV: PRELIMINARY (2026-12-28)

Takes the place of `../v2-note-words-20261222/fig10-nuwroch-20261223`. Drawn by `nd-unfolding/v2_fived16_figure.py`, whose only change is the label of panel (a): "cross section" instead of "cell integral".

    python -I nd-unfolding/v2_fived16_figure.py --data-product docs/orchestration/state/v2-5d-own-weights-20261227/fd/with-vf/data-product/fd_data_product_vf.json --data-product-sha256 a72401959aec3d5e81586671235e4acb650c6cc29ab48d624895a2cadd4b690e --stage-g docs/orchestration/state/v2-5d-own-weights-20261227/fd/nuwro-ch-20261223/fd_g_readout.json --stage-g-sha256 1fe1594e796e73a64367b05ef59d519eb961b22cb8434a51c0f1d7c8d768aec1 --out NEW_DIR

Compared with the earlier figure's values file, the sixteen integrals and the five predictions are the same numbers. Only our uncertainties differ.
