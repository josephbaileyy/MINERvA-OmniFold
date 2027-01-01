#!/usr/bin/env bash
# ============================================================================
# make_figures.sh -- regenerate every figure used by the analysis note.
#
# All plotting scripts import ../technote_style.py, which (1) strips plot
# titles (information lives in the LaTeX caption) and (2) pins one sequential
# colormap (viridis), one diverging colormap (RdBu_r) and a fixed per-generator
# palette.  This manifest records the exact invocation for each figure so the
# set can be rebuilt reproducibly; run it from anywhere after sourcing the
# project environment.
#
#   source setup_salloc_env.sh   # root_6_28 conda env + MINERVA_PREFIX
#   bash docs/analysis-note/make_figures.sh
# ============================================================================
set -u
REPO="/pscratch/sd/j/josephrb/MINERvA-OmniFold"
PASS=(); FAIL=()

run () {  # run "<png>" <workdir> <command...>
  local png="$1"; local dir="$2"; shift 2
  ( cd "$REPO/$dir" && "$@" ) >/tmp/fig_$$.log 2>&1
  if [ $? -eq 0 ] && [ -e "$REPO/$dir/$png" ]; then
    PASS+=("$png"); printf '  OK    %s\n' "$png"
  else
    FAIL+=("$png"); printf '  FAIL  %s  (see log below)\n' "$png"; tail -4 /tmp/fig_$$.log | sed 's/^/        /'
  fi
}

echo "== 2D reproduction =="
# 2026-10-11 (docs/publication/DECISION-20261011-joseph-2d-central-lightgbm-seed42.md): the quoted 2D
# central value is the LightGBM seed-42 matched universe CV; the exact-split file is a cross-check. The
# figures below that show the central value read CV42 explicitly (the producers' defaults still name the
# exact-split file). The efficiency figure does not depend on the central value.
CV42=uq/2d_xsec_MEFHC_5iter_lgbm_uni_full_CV.root
# RE-2 integration: CV42 is E_U, no longer the quoted central value. The installed figures of these lines are E_R's,
# from RE-2 part C ("2D figures from RE-2 part C", below); these lines would draw the purity versions.
run MEFHC_5iter_fig13.png            2d-unfolding  python plot_2d_threeway_fig13.py --infile "$CV42"
run MEFHC_5iter_eff_fig5.png         2d-unfolding  python plot_efficiency_fig5_style.py
run MEFHC_5iter_xsec_paper_pt_slices.png 2d-unfolding python plot_2d_paper_comparison.py --infile "$CV42"
run MEFHC_5iter_xsec_proj_pt.png     2d-unfolding  python plot_2d_cross_section.py --infile "$CV42" --prefix MEFHC_5iter_xsec
run MEFHC_5iter_pull_full.png        2d-unfolding  python compare_to_paper_fullcov.py --ours "$CV42"
# 2026-11-28 (note-figfonts-20261128): --print-style, the note's print style; the installed file is that record's copy,
# installed below after the sync loop (install_current_fig negweight_ratio_2d.pdf).
run ../docs/analysis-note/figures/negweight_ratio_2d.pdf 2d-unfolding python plot_negweight_ratio.py --print-style --logx --pt-max 2.5 --grey-unreported --label-outlier --label-at below-axes
run model_comp_projections.png       2d-unfolding  python compare_to_models.py --ours "$CV42"
run tension_spectrum.png             2d-unfolding  python diagnose_tension.py --ours "$CV42"

echo "== 2D uncertainty =="
# 2026-10-18 (Stage F rebuild phase 2): the quoted 2D covariance is Q = S5 total + C_PL
# (docs/orchestration/DECISION-20261017-joseph-2d-adopt-s5-plus-playlist.md). Its Fig. 6/7 and statistical-block
# figures (and the article's Fig. 1) are NOT drawn here: they were drawn on the cluster by
# docs/orchestration/state/2d-closeout/stageF/rebuild/scripts/run_rebuild.sh (Fig. 1 locally by make_fig1_q.py),
# and are installed below, after the sync loop, by a digest-checked copy from rebuild/outputs/. That is the
# regeneration recipe; rerunning this script cannot reinstall the VL170/VL172-era figures. The VL172 recipe lines
# that stood here (plot_uncertainty_fig6_7_style.py on the *_vl170 rollup, plot_bootstrap_figs.py on
# bootstrap_MEFHC_300_vl170) were removed.
run nn_vs_gbdt_full.png  nd-unfolding  python plot_nn_vs_gbdt_full.py --gbdt res_lgbm_3d.npz --nn res_nn_3d.npz --out nn_vs_gbdt_full.png
# The ten-seed scan figure (fig:seedscan) left the note on 2026-10-18 (PHASE2 Q6); its producer line is kept,
# commented out:
# run seedscan_lgbm/seedscan_spread_2d.png  2d-unfolding  python seedscan/analyze_seedscan.py --glob "$REPO/2d-unfolding/seedscan_lgbm/2d_xsec_MEFHC_5iter_lgbm_seed*.root" --outdir "$REPO/2d-unfolding/seedscan_lgbm"

echo "== 3D generators =="
# 2026-10-03: fig:3dmodels, fig:modedecomp, fig:mec (and fig:ascencio, below) drew uncertainties from
# superseded covariances. Until a 3D/4D covariance is adopted the body shows them as central values
# only, drawn by the note-owned redraw_central_only.py on the Stage-7 flux-repaired inputs (it refuses
# other bytes) and written straight to figures/<name>_central.pdf. The superseded versions stay at
# figures/<name>.pdf for App. H (reproduction/s5p/scope.py pins three of them) and are no longer
# regenerated; their producer lines are kept, commented out. Their default inputs are pre-repair.
S7G="/pscratch/sd/j/josephrb/s5p-20260926/stage7/genfig/3d-unfolding"
# RE-1 integration (DECISION-20261023 item 3; DECISION-20261020 item 1): the 3D/4D central values are configuration
# (e). This figure is drawn from P3/P4 by docs/orchestration/state/2d-closeout/stageF/methods/re1/run2/launch/re1_f2.sbatch
# (the regeneration recipe) and installed below, after the sync loop, by a digest-checked copy from re1/run2/f/new/.
# The configuration-(a) run that stood here is kept, commented out; rerunning it would overwrite the (e) figure.
# run figures/generators_vs_unfolded_band_central.png docs/analysis-note  python redraw_central_only.py --genfig "$S7G" --outdir figures --only generators
# run figures/mode_decomp_eavail_central.png          docs/analysis-note  python redraw_central_only.py --genfig "$S7G" --outdir figures --only modedecomp
# run figures/compare_mec_eavail_central.png          docs/analysis-note  python redraw_central_only.py --genfig "$S7G" --outdir figures --only mec
# run generators_vs_unfolded_band.png  3d-unfolding/genie  python overlay_generators_band.py --unfolded ../xsec_3d_MEFHC_5iter_lgbm.root --cov uq_3d/universe_stage2_3d/uq_universe_3d_covariance.root:hCov_combined3d_total --syst-cov uq_3d/universe_stage2_3d/uq_universe_3d_covariance.root:hCov_universe3d_total --band uq_3d/stat_band_3d.root --generator GENIE-CV:genie_cv_xsec3d.root --generator Tune-v1:model_tunev1_xsec3d.root --generator NuWro:nuwro_cv_xsec3d.root --generator GiBUU:gibuu_cv_xsec3d.root --out generators_vs_unfolded_band
run compare_3d_fullcov.png           3d-unfolding/genie  python compare_3d_fullcov.py --data ../xsec_3d_MEFHC_5iter_lgbm.root --cov uq_3d/universe_stage2_3d/uq_universe_3d_covariance.root:hCov_combined3d_total --generator GENIE-CV:genie_cv_xsec3d.root --generator Tune-v1:model_tunev1_xsec3d.root --generator NuWro:nuwro_cv_xsec3d.root --generator GiBUU:gibuu_cv_xsec3d.root --out compare_3d_fullcov
# run compare_mec_eavail.png           3d-unfolding/genie  python compare_mec_eavail.py --plot compare_mec_eavail.png
# run mode_decomp_eavail.png           3d-unfolding/genie  python mode_decomp_eavail.py --gst genie_mefhc_cv_ALL.gst.root --plot mode_decomp_eavail.png

echo "== (Eavail,W) + q3 =="
run products/5d/excess_eavail_W.png  nd-unfolding  python excess_eavail_W.py
run eavailW_band.png                 3d-unfolding/genie  python overlay_eavailW_band.py --data ../../nd-unfolding/products/5d/excess_eavail_W.root --gen GENIE-CV:genie_cv_xsec_eavailW.root --gen GENIE+MEC:genie_mec_xsec_eavailW.root --gen NuWro:nuwro_cv_xsec_eavailW.root --gen GiBUU:gibuu_cv_xsec_eavailW.root --png eavailW_band.png --out eavailW_band.root
run q3_excess_projection.png         nd-unfolding  python q3_excess_projection.py

echo "== PET =="
# PET point-cloud INPUT figures (former KNOWN_ISSUES #18, RESOLVED 2026-07-10 and
# dropped from the index at 1f714b7f; its text survives at
# evidence/prepublication-2026-08-20-0b329e8a:KNOWN_ISSUES-ARCHIVE-2026-08.md:23): one invocation writes
# pet_event_displays + the muon-bearing pet_event_displays_energy_angle +
# pet_cardinality_{real,withremnant} + pet_truncation_retention.
# Reads the coverage-FIXED of_inputs_pc_fullcloud.npz (the pre-06-28 of_inputs_pc.npz
# left truth clouds empty on miss rows -> spurious cardinality-0 spike). TECHNOTE_DARK=1
# regenerates the deck versions. The end-of-file sync distributes the .pdf twins.
run products/pet/pet_event_displays_energy_angle.png nd-unfolding \
  python pet/plot_event_displays.py --npz of_inputs_pc_fullcloud.npz \
  --outdir products/pet --energy-angle --with-muon
run products/pet/pet_vs_gbdt.png          nd-unfolding  python pet/pet_vs_gbdt.py --pet products/pet/pet_weights.npz --pc of_inputs_pc.npz --gbdt products/4d/xsec_4d_MEFHC_5iter_lgbm.root --out products/pet/pet_vs_gbdt.png
run products/pet/pet_vs_gbdt_absolute.png nd-unfolding  python pet/pet_vs_gbdt.py --absolute --pet products/pet/pet_weights.npz --pc of_inputs_pc.npz --gbdt products/4d/xsec_4d_MEFHC_5iter_lgbm.root --out products/pet/pet_vs_gbdt_absolute.png
# PET vs GBDT per-bin uncertainty comparison -> pet_vs_gbdt_uncertainty_{overlay,ratiomap,ratiohist}.png
# (method-comparison figures: no MINERvA sample tag, existing PET/GBDT labels kept)
run products/pet/pet_vs_gbdt_uncertainty_overlay.png nd-unfolding  python pet/pet_vs_gbdt_uncertainty.py
# PET truth point-cloud reweight-then-project demo ->
# products/pet/fullcloud/pet_cloud_projection_{validation,xsec}.png.
# Use the coverage-fixed full-cloud sample and its matched weights/ROOT; the
# defaults are the pre-fix diagnostic inputs whose miss rows lack truth clouds.
# (validation panel is MC-only -> untagged; xsec panels are data-bearing -> minerva_tag)
run products/pet/fullcloud/pet_cloud_projection_xsec.png nd-unfolding env \
  PCPROJ_PC="$REPO/nd-unfolding/of_inputs_pc_fullcloud.npz" \
  PCPROJ_WEIGHTS="$REPO/nd-unfolding/products/pet/pet_weights_fullcloud.npz" \
  PCPROJ_OMNI="$REPO/nd-unfolding/runEventLoopOmniFold_PC_MEFHC_fullcloud.root" \
  PCPROJ_OUTDIR="$REPO/nd-unfolding/products/pet/fullcloud" \
  python pet/pointcloud_projection.py

echo "== full phase space =="
run products/5d/fps_pilot_compare_MEFHC.png  nd-unfolding  python fps_pilot_compare.py --fps-tune products/5d/xsec_2d_FPS_MEFHC_tune.root --fps-genie products/5d/xsec_2d_FPS_MEFHC_genie.root --ctrl products/5d/xsec_2d_CTRL_MEFHC.root --omnifile runEventLoopOmniFold_5D_FPS_MEFHC.root --out-png products/5d/fps_pilot_compare_MEFHC.png
run products/5d/fps_acceptance_MEFHC.png     nd-unfolding  python fps_acceptance.py --omnifile runEventLoopOmniFold_5D_FPS_MEFHC.root --out-png products/5d/fps_acceptance_MEFHC.png
run products/5d/fps_prior_envelope_MEFHC.png nd-unfolding  python fps_prior_envelope.py

echo "== 3D sec figures (from saved products; raw banks were cleaned up) =="
# RE-1 integration (DECISION-20261023 item 3; DECISION-20261020 item 1): the 3D/4D central values are configuration
# (e). This figure is drawn from P3/P4 by docs/orchestration/state/2d-closeout/stageF/methods/re1/run2/launch/re1_f2.sbatch
# (the regeneration recipe) and installed below, after the sync loop, by a digest-checked copy from re1/run2/f/new/.
# The configuration-(a) run that stood here is kept, commented out; rerunning it would overwrite the (e) figure.
# (This (a) run also wrote 3d-unfolding/eavail_spectrum.pdf, which the sync loop below would copy over the (e) figure.)
# run eavail_spectrum.png  3d-unfolding  python plot_eavail_spectrum.py --infile xsec_3d_MEFHC_5iter_lgbm.root --out eavail_spectrum.png
run ../3d-unfolding/eavail_marginal_vs_paper_pull_full.png  2d-unfolding  python compare_to_paper_fullcov.py --ours ../3d-unfolding/xsec_3d_MEFHC_5iter_lgbm.root --out-prefix "$REPO/3d-unfolding/eavail_marginal_vs_paper"
run universe_stage2_3d/uq_universe_3d_band_eavail.png  3d-unfolding/uq_3d  python plot_universe_3d_bands.py --cv ../xsec_3d_MEFHC_5iter_lgbm.root --cov universe_stage2_3d/uq_universe_3d_covariance.root --outdir universe_stage2_3d

echo "== control / migration / ascencio / landscape =="
run products/5d/control_plots.png        nd-unfolding  python make_control_plots.py
run products/5d/control_corner.png       nd-unfolding  python plot_control_corner.py
# 2026-10-03: central values only, as for the 3D generators above (our bars and the chi^2 came from
# the superseded unified-throw 4D covariance; the published points keep the published covariance).
# RE-1 integration (DECISION-20261023 item 3; DECISION-20261020 item 1): the 3D/4D central values are configuration
# (e). This figure is drawn from P3/P4 by docs/orchestration/state/2d-closeout/stageF/methods/re1/run2/launch/re1_f2.sbatch
# (the regeneration recipe) and installed below, after the sync loop, by a digest-checked copy from re1/run2/f/new/.
# The configuration-(a) run that stood here is kept, commented out; rerunning it would overwrite the (e) figure.
# run figures/ascencio_fullcov_compare_central.png docs/analysis-note  python redraw_central_only.py --xsec4d "$REPO/nd-unfolding/products/4d/xsec_4d_MEFHC_5iter_lgbm.root" --supplemental "$REPO/3d-unfolding/genie/ascencio_2110.13372_supplemental.txt" --outdir figures --only ascencio
# run products/4d/ascencio_fullcov_compare.png nd-unfolding  python compare_ascencio_fullcov.py
# 2026-11-13: --print-style draws the note's print style (note_print_style.py); the installed PDF is the committed
# note-figstyle-20261113 copy (below, after the sync loop).
run minerva_unfolding_landscape.png      3d-unfolding  python plot_minerva_landscape.py --print-style

echo
echo "==================== SUMMARY ===================="
echo "PASS: ${#PASS[@]}    FAIL: ${#FAIL[@]}"
[ ${#FAIL[@]} -gt 0 ] && printf 'FAILED: %s\n' "${FAIL[@]}"
rm -f /tmp/fig_$$.log

echo
echo "== sync into docs/analysis-note/figures/ =="
# The note is PDF-only (preamble.tex \DeclareGraphicsExtensions{.pdf}); every
# plotting script writes a .pdf next to its .png via technote_style's savefig
# twin, so we sync the vector .pdf by basename.  A figure must already exist in
# figures/ to be refreshed (this is an update-in-place sync, not an installer).
FIGDIR="$REPO/docs/analysis-note/figures"
for fig in "$FIGDIR"/*.pdf; do
  base=$(basename "$fig")
  src=$(find "$REPO/2d-unfolding" "$REPO/3d-unfolding" "$REPO/nd-unfolding" \
        -name "$base" -newer "$fig" 2>/dev/null | head -1)
  if [ -n "$src" ]; then
    cp "$src" "$fig"; echo "  synced $base"
  fi
done

echo
echo "== Q figures from the Stage F rebuild receipts (digest-checked copy) =="
# Runs after the sync loop so that no older product under $REPO/2d-unfolding can overwrite them. Each source is
# a committed phase-1 output; the digests are those of rebuild/outputs/SHA256SUMS.cfs (Fig. 1: RUN-fig1.txt).
RB="$REPO/docs/orchestration/state/2d-closeout/stageF/rebuild/outputs"
sha256_of() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
install_receipt_fig() {  # install_receipt_fig <source under $RB> <figure basename> <sha256>
  local src="$RB/$1" dst="$FIGDIR/$2" want="$3"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $2 ($want)"
}
# RE-2 integration: the four Q figures that stood here (Figs. 6/7 and the statistical-block figures, drawn from E_U and
# Q) are no longer installed; their E_R and Q_R versions are installed below from RE-2 part C. The superseded lines:
# install_receipt_fig fig67/MEFHC_fig6_7_uncertainty_pt.pdf MEFHC_fig6_7_uncertainty_pt.pdf c12f37d5d8a39dfc16f38897ce708ff24f4428257a1fbdb644791a7020222d46
# install_receipt_fig fig67/MEFHC_fig6_7_uncertainty_pz.pdf MEFHC_fig6_7_uncertainty_pz.pdf e3bfb7273609d0c9399c28591da0fc01e706ce3769b11ea722fceb2541d5f323
# install_receipt_fig stat/uq_spread_2d.pdf               uq_spread_2d.pdf                79d6b35fe81fe71c71738996090b27c2fded2d990bb9bbae670927fbf253a7cb
# install_receipt_fig stat/uq_corr_2d.pdf                 uq_corr_2d.pdf                  42ea035f77b767b3d2d0dc3d2cbd57c9537f957e2ae39aef936a9eb373fc0d97
# Fig. 1 is no longer installed from the rebuild (82665808..., drawn from E_U and Q): RE-2 integration installs the
# refined redraw below.

# The short paper's Fig. 1 (figures/paper_fig1_validation.pdf) was installed here until the short paper was retired on
# 2026-11-21 (docs/POST_PUBLICATION_REORG_PLAN.md, family "short paper"): on the rewrite branch #1168's route-A redraw
# fig1_validation.pdf 1ead58a2..., on main RE-2 part C amendment 3's redraw fig1_validation.pdf 71a2ea48.... No
# remaining build includes it.

echo
echo "== 2D figures from RE-2 part C (E_R and Q_R; digest-checked copy) =="
# Every 2D figure the note, paper or primer includes whose producer reads the central value or its covariance
# (RE2-DECLARATION-C.md sec. 7). Drawn on Perlmutter by 2d-unfolding/re2/partc/re2c_run.sh with --ours E_R and Q_R
# (re2/run/partc_r2/partc-r2/logs/steps.tsv: fig67, stat_figs, fig13, paper_slices, xsec_proj, pull_full, models,
# tension), fetched read-only from /pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partc-r2 and committed beside the records; each digest is that file's line in
# re2/run/partc_r2/partc-r2/SHA256SUMS. The efficiency heat map is xsec_proj's, drawn from E_R (hEff2D equals E_U's:
# RE2-PARTB-REPORT.md PB-ER-eff). These installs run after the sync loop and after the E_U run lines above, which they
# override; rerunning those lines does not reproduce these files.
RE2G="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/re2-integration/figs"
install_re2_fig() {  # install_re2_fig <basename under $RE2G and in $FIGDIR> <sha256>
  local src="$RE2G/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# install_re2_fig MEFHC_fig6_7_uncertainty_pt.pdf        6055be9534cfaa1e149d59ec54cde0be7bc28272cbe584bafb5aab9751b97cd3   # G2R (2026-11-15): replaced by the print-style install below, drawn from RE-2-shapes run 2
# install_re2_fig MEFHC_fig6_7_uncertainty_pz.pdf        ef0de3504fcbfb49d83073f0cf59ef7af5abf00ce1bda22fe5943a49bb0e6f62   # G2R (2026-11-15): replaced by the print-style install below, drawn from RE-2-shapes run 2
# layered (2026-11-22): overridden later in this run by install_printstyle_fig uq_spread_2d.pdf (41347061d6064aaa...), the committed figure; the RE-2 record's install; its ledger G row is retired, so no row requires it
install_re2_fig uq_spread_2d.pdf                       a51bc4ee186a2c3bba942f6de6cd4bed74b8de7508e763e0b0bc698a0a78e9de
# layered (2026-11-22): overridden later in this run by install_printstyle_fig uq_corr_2d.pdf (f202c729700676096...), the committed figure; the RE-2 record's install; its ledger G row is retired, so no row requires it
install_re2_fig uq_corr_2d.pdf                         fea063cc6eeba9925bef2ac7c096118fdd23a7f443aea8afde4392de214c75b1
# install_re2_fig MEFHC_5iter_fig13.pdf                  4924917e903b5e4ee6133f5e37b91aa11f301d7ea7242561680ea1ba10a4fb3b
# install_re2_fig MEFHC_5iter_pull_full.pdf              3d108335117afd57b14f4bf1661ac8e06ffdbfdfb1ceb17903fa00724b40396f
# install_re2_fig MEFHC_5iter_xsec_eff_heatmap.pdf       1008a7e9e0832c1607bfce9bd38ee52b5af86baed4fb868171fdc56ab5df24ab   (note palette, 2026-11-18: installed below with its ledger row)
# install_re2_fig MEFHC_5iter_xsec_paper_pt_slices.pdf   8836d7b56b75131c6affa81a2a752655208c40e01ff53270ebd7acfd306f04a8
# install_re2_fig MEFHC_5iter_xsec_paper_pz_slices.pdf   6f7a11aff1da1c84c8c7cd211dc8e5714fa15334eafbd83ae0ef4c45f0a84d8f
# install_re2_fig MEFHC_5iter_xsec_proj_pt.pdf           ea2c1dce31ba543d059dab3c5a844990928a45c03bd3675d3b094ae441626249
# install_re2_fig MEFHC_5iter_xsec_proj_pz.pdf           e728d02ecb66077dc0b7de68c9d8bf32b87c7e844bf5d6d8e1ccfe70bdf61db8
# install_re2_fig model_comp_projections.pdf             2c39fe21ed16fc31d5c08d7012cf6248a3aae575f5dc162081b1e79929ebf8d8
# install_re2_fig model_comp_ratio_maps.pdf              266c856435e8944cf5cbf654e9dfe455d6318c6a6000acc89e25c3bd6fafc343
# install_re2_fig tension_chi2_map.pdf                   30a3598db8b99ebacc41dd8d2b48ec6861e5d80524ab48ad551b4e56e869155a
# install_re2_fig tension_mode_maps.pdf                  adf5bf3feb8732553c64dfc9aa795eeee91f07dbe2d096fc725b9f9a8492667d
# install_re2_fig tension_spectrum.pdf                   295b17cd6c26cb741e23baec3cfd8d5a930b76246cec200e69fb60fc53e3c5d3
# 2026-11-01: the eleven figures above that the 2D figure restyle redrew (fig-restyle-20261031/DECLARATION.md section 5;
# BINDING.md, BINDING-A1.md, BINDING-A2.md; Joseph's "Install them" after his third look) are no longer installed from
# RE-2 part C; their lines above stay as comments. They are installed below from fig-restyle-20261031/figs-a2/, the
# bound rerun's "after" PDFs (run-a2/after/SHA256SUMS); DIGESTS.tsv there gives each figure's RE-2 and restyled
# digests. The figure data are RE-2's, bit for bit (compare.py's data-only hash, run-a2/CHECKS.txt).
RSG="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/fig-restyle-20261031/figs-a2"
install_restyle_fig() {  # install_restyle_fig <basename under $RSG and in $FIGDIR> <sha256>
  local src="$RSG/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# install_restyle_fig MEFHC_5iter_fig13.pdf                 a5530bfc0c3220a0a522dfcaa52f143752dd67465c525237acb0ad8cf722237f   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig MEFHC_5iter_xsec_proj_pt.pdf          bfff6d0b8034436f6bd46d92a9d67e029812fb545f38a36eeb30ca5cbad157c2   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig MEFHC_5iter_xsec_proj_pz.pdf          ff27c7d477af3c4099631c39e462972842b9fe805264c507876b8b40570f9e58   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig MEFHC_5iter_pull_full.pdf             fd84d992f3b212be3be6da06badbe3dfb5123f160f34f10e81d7f65cc80afd3d   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig MEFHC_5iter_xsec_paper_pt_slices.pdf  ed6fb4162bdf84f6c57fedde39912fff13d0f387e5e5bc6d7a028af3ecdb2cdd   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig MEFHC_5iter_xsec_paper_pz_slices.pdf  18252c59b3a0572d490c63770df1ec2e38b8989bf3be8165985cbac799d6daf4   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig tension_spectrum.pdf                  5de8157fb9831a9b6b895f231ac771488e1eef1334c0bef7e19885e676b83c5d   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig tension_chi2_map.pdf                  7161ded1a2a6666de6c04d55652c00bf2435a72a38e8ef0e422a6105c002ef08   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig tension_mode_maps.pdf                 7ea2d004150d1633b7e92b655d9664f7d183444a46fd48830b43f7592cfc2c71   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig model_comp_projections.pdf            44f2a7b7800b5c59821e0bda87e12c137237f1bed89fe9fae87a2a4aa15294c0   (font-only pass, 2026-11-14: installed below)
# install_restyle_fig model_comp_ratio_maps.pdf             838e5fc4669cf4d58b20f81dbda29f5131c1a57a9d34202948b9830ab51648bd   (font-only pass, 2026-11-14: installed below)
# main's 2026-11-17 relabel install (#1207, c228493b3), superseded by the 2026-11-21 redraw (note-figround3-20261121,
# 434fc800b; installed sha256 9335a3e3...), which has no statistics box; relabel intent carried by the caption
# ("standard deviation"). Kept as a comment; the pull-sd-relabel-20261117 records stay in the tree:
# # 2026-11-17: MEFHC_5iter_pull_full.pdf prints the spread of its standardized differences as "SD", their standard
# # deviation (numpy.std), not "rms" (DECISION-20261116-joseph-paper-batch.md item 16; pull-sd-relabel-20261117/
# # README.md). It is installed from that package's figs/, the "after" arm of its login-node run (run/SHA256SUMS),
# # whose data artists are run-a2's bit for bit (check_sd.py K3); its fig-restyle line above stays as a comment.
# RSG="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/pull-sd-relabel-20261117/figs"
# install_restyle_fig MEFHC_5iter_pull_full.pdf             b01c1b6c9a0b0cfdc811e21d180ec8aaafc5a8f055ea0834844ae6905e27a029

echo
echo "== 3D/4D configuration-(e) figures from RE-1 run 2 F2 (digest-checked copy) =="
# Also after the sync loop, so that an older (a) product under $REPO/3d-unfolding (eavail_spectrum.pdf) cannot
# overwrite them. Sources: the committed F2 outputs; digests: re1/run2/f/SHA256SUMS.f2 and RE1-REPORT-2.md sec. 4.
# Recipe: re1/run2/launch/re1_f2.sbatch. The F2 PDFs are installed as they are; F2 wrote no .png beside them here.
RE1F="${RE1F:-$REPO/docs/orchestration/state/2d-closeout/stageF/methods/re1/run2/f/new}"
install_re1_fig() {  # install_re1_fig <basename under $RE1F and in $FIGDIR> <sha256>
  local src="$RE1F/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# layered (2026-11-22): overridden later in this run by install_palette_fig eavail_spectrum.pdf (457fa20edec3de65...), the committed figure; RE-1's ledger row F01 requires this line
install_re1_fig eavail_spectrum.pdf                     d2ae66c4149c8f33a7cc5e3635cc86e4e839e20045c3752c8bf87ff4e3aadf49
# install_re1_fig generators_vs_unfolded_band_central.pdf 48210da26e8e84bd8cae0d83df1de85a5996c005d78f2a959225efd24e44e3b1   (figure pass, 2026-11-19: installed below)
# layered (2026-11-22): overridden later in this run by install_palette_fig mode_decomp_eavail_central.pdf (270237928effabf3...), the committed figure; RE-1's ledger row F03 requires this line
install_re1_fig mode_decomp_eavail_central.pdf          009a26be4dc3b1a8ec7bfc51ee1e038c74b6a62e6490e027ece08b63f4febc12
# layered (2026-11-22): overridden later in this run by install_palette_fig compare_mec_eavail_central.pdf (2e81a44506e958fd...), the committed figure; RE-1's ledger row F04 requires this line
install_re1_fig compare_mec_eavail_central.pdf          09e2b824cfa10671f3bbab33764778424493011081e40ea507073e3307fd63f4
# install_re1_fig ascencio_fullcov_compare_central.pdf    9bd4316e8bd94ecd6b0681ef955579fbf0e867847a6f43274fda64349584d2a5   (figure pass, 2026-11-19: installed below)

echo
echo "== note print style (2026-11-13; digest-checked copy) =="
# The methods paper's figure style for the note's figures (director, 2026-11-13; note_print_style.py): serif CM text at
# the paper's sizes, each canvas at its printed width. Producers run with --print-style; the plotted data are the
# committed outputs', bit for bit (note-figstyle-20261113/README.md: three arms, capture_any.py / compare_any.py).
# Recipes: nd-unfolding/gbdt_model_dependence/analyze.py --print-style --out <dir> (its package results/ stay in the
# default style), and plot_minerva_landscape.py --print-style (run above). Also after the sync loop.
NPS="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figstyle-20261113/figs"
install_printstyle_fig() {  # install_printstyle_fig <basename under $NPS and in $FIGDIR> <sha256>
  local src="$NPS/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# install_printstyle_fig gbdt_recovery.pdf                62bf4a8337115ffa4ca4227bf15d2883c6a74771583f672122ca5b14dcf69e11   (note palette, 2026-11-17: installed below)
# install_printstyle_fig gbdt_bias_spread.pdf             f1786f4862eea1a3439b79ef7af2132969e95f7fb087bddcf9661802cf6310c2   (note palette, 2026-11-17: installed below)
# install_printstyle_fig gbdt_coverage.pdf                422ef3f7c8e53b47d371cbeee68742a869ec372394c81a8324a121c18a10fd54   (note palette, 2026-11-17: installed below)
# install_printstyle_fig gbdt_prior_response.pdf          445374318044846a72b8a71da3a474d3d63820e8f5491ac6d5eb06a42745a2d3   (note palette, 2026-11-17: installed below)
# install_printstyle_fig minerva_unfolding_landscape.pdf  bf1f14eae609fdf06f01a248674a175a1df72bd0ed1b4c8f269b860e66b78372   (figure pass, 2026-11-19: installed below)
# Group C, family 1 (2026-11-14): drawn locally with --from-arrays --print-style from the dumps of one cluster pass
# (note-figstyle-20261113/runs/family1/dumps/; recipe: make_control_plots.py / plot_control_corner.py --from-arrays <dump> --print-style).
# layered (2026-11-28): overridden later in this run by install_current_fig migration_resolution.pdf (728d8cd70513a197...), q3 labelled in GeV/c (note-q3units-20261128)
install_printstyle_fig migration_resolution.pdf         7ea7fd45dd7276b193f2ca4554a8247c6ee528a2e59acace4666e9486af8cc9b
# install_printstyle_fig control_corner.pdf               09f291027d63f4f018e651d66be1e6e53aa95ee3ba8c028905621fd2ff0aa477   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# Family 1b (2026-11-14): Fig. 1 from the extended-display dump of one cluster pass (runs/family1b/dumps/), with
# --from-arrays <dump> --extended-display --print-style.
# install_printstyle_fig control_plots.pdf                dcea96fa289c03a4c204804c2852242d4236ff96330d28877bbd0ac1e3a94602   (note palette, 2026-11-17: installed below)
# Family 2, group R (2026-11-14): the eleven 2D figures of 10-31 in the paper fonts (restyle_2026_10 --print-font,
# font family and mathtext only), from one login-node pass (note-figstyle-20261113/runs/family2/). Data, colours and
# styles bit-equal to the restyle (compare.py COMPARE :: PASS); the restyle install lines above are now comments.
# install_printstyle_fig MEFHC_5iter_fig13.pdf                 d9bb9a951ef13b6d6a6146f7de2a7b83ef07c425a9c2572d1069a3ec1056551e   (note palette, 2026-11-17: installed below)
# install_printstyle_fig MEFHC_5iter_xsec_proj_pt.pdf          a770d7477cad9aabe25faf1f0694654a67606a7977028898ca7bed8c1332bacc   (note palette, 2026-11-17: installed below)
# install_printstyle_fig MEFHC_5iter_xsec_proj_pz.pdf          52a0724ee3e9d25d007c116d92969e6641ca2e2a73a32a21db7818b1414654dd   (note palette, 2026-11-17: installed below)
# install_printstyle_fig MEFHC_5iter_pull_full.pdf             a9510fb997ba90577a95b6bead042781bbc882abee0c34baa736516619793add   (note palette, 2026-11-17: installed below)
# install_printstyle_fig MEFHC_5iter_xsec_paper_pt_slices.pdf  c97195af5d71d1401782446bf9ac1260d4f07bf081b344052dafc4c47661713f   (note palette, 2026-11-17: installed below)
# install_printstyle_fig MEFHC_5iter_xsec_paper_pz_slices.pdf  9c18ea23b4525375b76eca054d4db6db4e64c902326607e313b3c41e60ed73a9   (note palette, 2026-11-17: installed below)
# install_printstyle_fig tension_spectrum.pdf                  d358068b707b8b677cbe2c1f0304427621df76d2da03c9f051822cb38371fdd7   (note palette, 2026-11-17: installed below)
# install_printstyle_fig tension_chi2_map.pdf                  dfc675ac425b90c94890e386b2630482e48d55867839100bc242bcbc64381ed5   (note palette, 2026-11-17: installed below)
# install_printstyle_fig tension_mode_maps.pdf                 049647417c6aaaf889a885a573f311b61d2e6819cdf4bbe174894a5e1e376996   (note palette, 2026-11-17: installed below)
# install_printstyle_fig model_comp_projections.pdf            ae7f5a54efd234e80388c9f6990721d022dc5df0278637d190b78b2f4938ec19   (note palette, 2026-11-17: installed below)
# install_printstyle_fig model_comp_ratio_maps.pdf             49f0d76c0eb17dc9e22522a472baa28fd5e436d9b2863bb9be3a6e59135b7307   (note palette, 2026-11-17: installed below)
# Families 3-6, group C (2026-11-15): drawn locally with --print-style from the dumps of one cluster pass per family
# (note-figstyle-20261113/runs/family3..family6/); the four RE-1 central redraws by tools/restyle_family4.py from their
# pinned figure pickles; eavailW_band is a new matplotlib rendering of the ROOT figure (numerical check, runs/family5/).
# Each one's drawn data equal its cluster off arm's (the README gives the checks and their one environmental exception).
install_printstyle_fig uq_spread_2d.pdf                      41347061d6064aaae142895cbfeaf5d5c2449cdd9c72f8a4b6f153cd9fbf5031
install_printstyle_fig uq_corr_2d.pdf                        f202c729700676096b4274be73ab5d30ffa31d94823c070c3d3491b4784d0b02
# install_printstyle_fig eavail_spectrum.pdf                   906a6473311775703dc4ff92ee52bdd61deb7b1173b7998c41331fbe1723723e   (note palette, 2026-11-17: installed below)
# install_printstyle_fig generators_vs_unfolded_band_central.pdf9ee744b3a36761ae2e854e7ddce23aa35633f636a532fd751c798bebea459884   (note palette, 2026-11-17: installed below)
# install_printstyle_fig mode_decomp_eavail_central.pdf        35498b2d0e92d61ac056bbef1e0d432716546bf627a7fee662f7770631961568   (note palette, 2026-11-17: installed below)
# install_printstyle_fig compare_mec_eavail_central.pdf        a43a2499d84c1c95c096fa0edd4d941ed088c664489cb28304503a50de896005   (note palette, 2026-11-17: installed below)
# install_printstyle_fig ascencio_fullcov_compare_central.pdf  ae1e5e59d641c3457a0db11c826c1a064fd1f1ae96e282657750a6b49aa50a4a   (note palette, 2026-11-17: installed below)
# install_printstyle_fig q3_excess_projection.pdf              1b86a31b2fc2ae2000e451c22253be5d207146a66cf8663f09e0e80ae02fd85b   (note palette, 2026-11-17: installed below)
install_printstyle_fig fps_acceptance_MEFHC.pdf              ab63256c62c14945aa111333fca73edefcca57b2d3a9a98283d7cfe26b1219c8
install_printstyle_fig fps_pilot_compare_MEFHC.pdf           a910ccca6084b5f652df0840e65a0d95117a154b22f22a87d519d85f26e5181f
install_printstyle_fig fps_prior_envelope_MEFHC.pdf          55b3aeeb06e3fffcdcbfd7b0d30450378cee91fdc1e885095f677a6e873e68de
# install_printstyle_fig eavailW_band.pdf                      c9e7fcdbefa35e609272ec56616a449c85896cadc6e18b7b2f6366384722144a   (note palette, 2026-11-17: installed below)
install_printstyle_fig paper_joint_nulls.pdf                 66888ffc0f3e8e9d41b78e4962063cbc67f2649af6cdef82532c26313d5865bb
# fig6/7 (family 7; the director's approval of 2026-11-15): plot_uncertainty_fig6_7_style.py --from-projections on RE-2-shapes
# run 2's fig67_projections.json (main d58d0d18, #1167) --print-style; identity: note-figstyle-20261113/runs/family7/
install_printstyle_fig MEFHC_fig6_7_uncertainty_pt.pdf      031b12a1c0c52f59baf8c14360d652c87b000232a3294a131c11f71068f8624f
install_printstyle_fig MEFHC_fig6_7_uncertainty_pz.pdf      b1cfd7ccf1ca2f563f1c684422aefc915c011db041cd09d9deb03dd2164ba9f4

echo "== note palette (2026-11-17; digest-checked copy) =="
# The note's figure palette (Joseph, 2026-11-17; COMBINED-PLAN.md section 5; note_palette.py and its test): the paper's
# colours, #CC79A7 for GENIE CV, this work in red in every figure. Each figure is drawn locally by its recipe in
# note-figstyle-20261117/README.md; its arm 0 reproduces the installed print-style file (bytes apart from the creation
# date), and its arm 1's data artists equal arm 0's, with each colour as recolour.tsv and palette.tsv map it
# (fig-restyle-20261031/tools/compare.py --recolour --palette --styles --restyle). The print-style lines above stay
# as comments. Also after the sync loop.
NPAL="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figstyle-20261117/figs"
install_palette_fig() {  # install_palette_fig <basename under $NPAL and in $FIGDIR> <sha256>
  local src="$NPAL/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# Family 4 (Figs. 19-22): tools/palette_family4.py on the pinned pickles (matplotlib 3.10.8); runs/family4/.
# install_palette_fig generators_vs_unfolded_band_central.pdf  1563f52b347938593bc4033fcaff22fa32cd33eb463f23d8b1ff9533e5252b7d   (figure pass, 2026-11-19: installed below)
install_palette_fig mode_decomp_eavail_central.pdf           270237928effabf36fa59be7de86d6a8c4023bc9187b8a7c8978ee2b6090cf31
install_palette_fig compare_mec_eavail_central.pdf           2e81a44506e958fda4f063c5b88350a4d3eb6f00d4d02c4906c34bb94e39a2aa
# install_palette_fig ascencio_fullcov_compare_central.pdf     0d65baa9b139a7b45da54e54042b6b18c3a08b2d3c82fd05d64629d86452a1ab   (figure pass, 2026-11-19: installed below)
# install_palette_fig eavailW_band.pdf                         ded40ea27702a8654d99d96d53336d037292424c718fa4427fb9ef8764408584   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# install_palette_fig q3_excess_projection.pdf                 8a3a5bb5d44156432b249d7165e56cbcfed464b6c7ff69d0bd37ee2e94df3d88   (figure pass, 2026-11-19: installed below)
install_palette_fig eavail_spectrum.pdf                      457fa20edec3de6520de49e99b04f4c989e7cc175289edc4b96d62383807dac1
# install_palette_fig control_plots.pdf                        9bfd50652a470a7f2edf5d6bd7fd30b20983b3f0264dfe44444c4768088af4ab   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
install_palette_fig gbdt_recovery.pdf                        215f740a4b25a46519cc7b2bad5240730aa90aec4cb0d4cc7f1d0f3e3f8c191e
# layered (2026-11-29): overridden later in this run by install_current_fig gbdt_bias_spread.pdf (51505aad4ffb3f94...), the label audit (note-figlabels-20261129)
install_palette_fig gbdt_bias_spread.pdf                     625b9452d4c28299c4a6a38eda3e14fa40670ffeccde9fa67ab154cbedff033e
install_palette_fig gbdt_coverage.pdf                        511817bdc1e17211141c812f56057ab5f04bbd8ede171978010c1a75a82a87fe
# install_palette_fig gbdt_prior_response.pdf                  aa0b997e73a7babc002b6c4ca4bca23d7c004004f317c9d52e5eb8428c6bfb7e   (figure pass, 2026-11-19: installed below)
# install_palette_fig paper_fig_coverage.pdf                   247239f0fec1ca9446195a6a11c2457a66c3041d20d35e4710e678fc05dd088e   (figure pass, 2026-11-19: installed below)
# install_palette_fig paper_fig_bkg_residual.pdf               3cac32b105aa9617706bf38d4398fb2ddc9e1d24c5cab65690d726ddfbf72c4d   (2026-11-18: the W-edge label fixed, installed below)
install_palette_fig model_comp_projections.pdf               2b60883a3fab04edba0fb36a7bd61ca7d59317028c4863486da6a1440af35029
install_palette_fig model_comp_ratio_maps.pdf                0c10ff269536b2aa3bd7bead06fc17af1c6d8a9d380c24afd5c7d0ce39ff90e0
# layered (2026-11-25): overridden later in this run by install_regena4_fig tension_spectrum.pdf (f25ee7d28384cfac...), the figure on the paper's pT edges
install_palette_fig tension_spectrum.pdf                     98d7ce2c9765275be579ef8345fde17f50a8b24b0e2f26846475d6998a163661
# layered (2026-11-25): overridden later in this run by install_regena4_fig tension_chi2_map.pdf (affa1fefae38443f...), the figure on the paper's pT edges
install_palette_fig tension_chi2_map.pdf                     4f18c35be762355f16410bb8798ceae8f303e640e33bda985c90dbfdee23236a
# layered (2026-11-25): overridden later in this run by install_regena4_fig tension_mode_maps.pdf (fe405d2fcab8f55e...), the figure on the paper's pT edges
install_palette_fig tension_mode_maps.pdf                    f4d8a4197aa0318fd9704ab7c0d0011c9a85425e12398966bb552a1b79c80412

echo "== note-newfigs-20261118 (digest-checked copy) =="
# Two figures from committed records (cov2d, the director's request of 2026-11-18; the readability read's additions,
# approved by Joseph): the sixteen-cell headline figure and the run-period graphic. Recipe and checks:
# note-newfigs-20261118/README.md (python3 -I make_fig_fived16_headline.py; python3 -I make_fig_runperiod_steps.py; each
# pins its records' sha256 and asserts the plotted numbers equal them). Also after the sync loop.
NNF="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-newfigs-20261118"
install_newfig() {  # install_newfig <basename under $NNF and in $FIGDIR> <sha256>
  local src="$NNF/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# install_newfig fived16_headline.pdf   69833f108f946b9b51c6795b10f1bdce941971ebf683482623735728e3059e6f   (figure pass, 2026-11-19: installed below)
# install_newfig runperiod_steps.pdf    1088ae36889bffeea33182c3940bbf1ace4032dab1ff06e91000443618c12606   (figure pass, 2026-11-19: installed below)
install_palette_fig MEFHC_5iter_fig13.pdf                    0c451b833ce7fff455cb526ff172c27b9e8ed8fa9ff8a422d097116d28691aef
# install_palette_fig MEFHC_5iter_xsec_paper_pt_slices.pdf     180b87866305bf9ededbb94a7ba8aa796a49b3a629bdc219910fb077b1bc4233   (figure pass, 2026-11-19: installed below)
# install_palette_fig MEFHC_5iter_xsec_paper_pz_slices.pdf     e64b65ffbf6bae236cc7ee7c1f65f434497b0a8dc5ca0214039a7e4dd1aa941e   (figure pass, 2026-11-19: installed below)
# install_palette_fig MEFHC_5iter_xsec_proj_pt.pdf             9f6911d470fe7044c9c7801e59a1d55389960d6e246b423727a9115b78234a75   (figure pass, 2026-11-19: installed below)
# install_palette_fig MEFHC_5iter_xsec_proj_pz.pdf             56e1e99de5cfe08684a7b8288c04ecb830b14b79ffa8c10500f1815b86ca2a5d   (figure pass, 2026-11-19: installed below)
# install_palette_fig MEFHC_5iter_pull_full.pdf                35c31c49a9311920b57d45d716417d468d1de857d316f22e4a7a3f3a5055ec00   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# Fig. 6 (2026-11-18): the efficiency map in the paper's fonts (tier 2, runs/xsec_proj/). Its re2-integration ledger G row
# is re-pointed to this record (fig-restyle ruling 1: re-point, do not replace), and check_ledger.py requires that row's
# figure to be installed as "install_restyle_fig <basename> <sha256>" from the row's copy directory, so RSG names it.
RSG="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figstyle-20261117/figs"
install_restyle_fig MEFHC_5iter_xsec_eff_heatmap.pdf       049fbf9096da5382d0fc3572849ed29636836d6390f71cd1cdb909f651b1d082
# Fig. 34 (2026-11-18): its x label ends the W edges at the 100 GeV catch-bin edge, as m3_common.W_EDGES and the note's
# binning (sec_method.tex:207) do (it printed infinity; text_fixes.tsv; runs/bkg5d/). figs/ is immutable once
# committed, so the corrected file is in figs-r2/.
RSG="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figstyle-20261117/figs-r2"
# install_restyle_fig paper_fig_bkg_residual.pdf             193cc23653aaed3c86af3cdd405a2a82ca12eea29810749bc86dd6bf4f7e4e83   (figure pass, 2026-11-19: installed below)

echo "== note-figpass-20261119 (digest-checked copy) =="
# The figure pass (cov2d, the director's request of 2026-11-19): figures drawn at their printed size and laid out again,
# presentation only. Recipe and checks: note-figpass-20261119/README.md (tools/arms_layout.sh; arm 0 reproduces the
# installed file, arm 1's data, colours, styles and drawn strings equal arm 0's). Also after the sync loop.
NFP="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figpass-20261119/figs"
install_layout_fig() {  # install_layout_fig <basename under $NFP and in $FIGDIR> <sha256>
  local src="$NFP/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# install_layout_fig q3_excess_projection.pdf                 32084e6044ae80181b5f627d499012b16197b67f762d02a8a7c6ac9ee1ca47ef   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# install_layout_fig paper_fig_coverage.pdf                   e1c3a18072270c99d89de22f2d56f08ae2992d44ed03bba9f325b3b27d2e6b59   (superseded by the figure redraw of 2026-11-23; installed below by install_redraw_fig)
# install_layout_fig paper_fig_bkg_residual.pdf               1c6732728aecb53930d26be5f93480d821fd451c3cf868cf054c4c4b993decc1   (superseded by the figure redraw of 2026-11-23; installed below by install_redraw_fig)
# install_layout_fig fived16_headline.pdf                     97766f5c52470b8bdc1f46b982fdbdae97d7c67aef9fde4faf9f27e680ee0f3e   (superseded by the figure redraw of 2026-11-23; installed below by install_redraw_fig)
# install_layout_fig runperiod_steps.pdf                    4496bcf824d56393e50991b1b6f70068df15ffd73eb5f7add26f738c7e1d95fb   (updated legend in note-figscales-20261125 below)
# install_layout_fig mode_decomp_mec_eavail_central.pdf       0b30b46b0456039d499e4bd399f9160d49ea1da42fa8d171c901099bfadadb7f   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# install_layout_fig MEFHC_5iter_xsec_proj_pt.pdf             f401ad1c3de18a34305f59d03fc3d4fb1a00360d9f68f8212c7b5fc564744b2c   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# install_layout_fig MEFHC_5iter_xsec_proj_pz.pdf             506e13cdc6eabe08a564323605bb1ed7b07fbd0327d2d1602cacc784b046b8ff   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# install_layout_fig MEFHC_5iter_xsec_paper_pt_slices.pdf     b4cec2839a2b5f44d9a17bfa1093cfbe3bb6ac5afde179bf99962375284d31ca   (figure pass, 2026-11-19: installed below)
# install_layout_fig MEFHC_5iter_xsec_paper_pz_slices.pdf     693ea449dbfc3514b2af9ae10039793476c1764e560c5b5ee9e59774f65ce072   (figure pass, 2026-11-19: installed below)
# install_layout_fig generators_vs_unfolded_band_central.pdf  719a53b2ed01ceb90955f0e2da74db6c087b2aabfc7d76bcae848e1a28238a8e   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
install_layout_fig ascencio_fullcov_compare_central.pdf     b84137b9ce240accd0e533b5f535a35d9b12ef1d7a5268bed7e37204e6187804
install_layout_fig minerva_unfolding_landscape.pdf          936ed2515cace3398a12c709511033a527aed86ee314ee61325081d68871a486
# install_layout_fig eavail_marginal_vs_paper_pull_full.pdf   2560812e76ed9e6fc2df5c1fd86f10146a09a2f6a510c9976d091d6c4ae150aa   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# layered (2026-11-29): overridden later in this run by install_current_fig gbdt_prior_response.pdf (1c90e037035053e0...), the label audit (note-figlabels-20261129)
install_layout_fig gbdt_prior_response.pdf                  add7161d72612f6916103524fa6e3c761dac75f65161dbb75d4bad452c10b5d3
NFP="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figpass-20261119/figs-r2"
# install_layout_fig MEFHC_5iter_xsec_paper_pt_slices.pdf     a71c3853afa683ad4f12945eda39e6c2f1118c27b7f21ffaf57c452b2e13faca   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)
# install_layout_fig MEFHC_5iter_xsec_paper_pz_slices.pdf     0a50c6eeb7ca63250bd2627d4b5ff047b655602130cfbd5806e76fcea23f5725   (superseded by the figure rounds of 2026-11-20/21; installed below by install_current_fig)

# 2026-11-22 (rewrite into main, the build_all rewiring): the figure rounds of 2026-11-20/21 (note-figround-20261121,
# note-figround3-20261121, note-fig18-20261121) installed their outputs straight into $FIGDIR, each recorded as
# "installed <name> sha256 <sha>" in the round's runs/*/CHECKS.txt, without updating this script. Byte-identical copies
# of those 12 files, with the record of each, are in note-figpins-20261122 (README.md, figs/SHA256SUMS). They are
# installed here, after every earlier install line, so a rerun reproduces the figures the note prints; each superseded
# earlier line above is a comment that points here.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figpins-20261122/figs"
install_current_fig() {  # install_current_fig <basename under $NFR and in $FIGDIR> <sha256>
  local src="$NFR/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# layered (2026-11-25): overridden later in this run by install_regena4_fig MEFHC_5iter_pull_full.pdf (8787db1e91688b4f...), the figure on the paper's pT edges
install_current_fig MEFHC_5iter_pull_full.pdf                9335a3e3037320c6bb5a0e3d0ad61ac7709c693633ba9c5a1265e61c38c2501e
# layered (2026-11-25): overridden later in this run by install_regena4_fig MEFHC_5iter_xsec_proj_pt.pdf (82c0d63fc612b196...), the figure on the paper's pT edges
install_current_fig MEFHC_5iter_xsec_proj_pt.pdf             d27075c220081054caf51fb6130fe3a671e9dc0dacfb1a97469b3d07829f63af
# layered (2026-11-25): overridden later in this run by install_regena4_fig MEFHC_5iter_xsec_proj_pz.pdf (4d73ab9210fabf56...), the figure on the paper's pT edges
install_current_fig MEFHC_5iter_xsec_proj_pz.pdf             caa9286bfec8e7f2b6d6dd06fda6d5fc9f0b8f1c7c95d4bacc290048726b4745
install_current_fig generators_vs_unfolded_band_central.pdf  d030980eeba9ce29dfa40c03baf426e41b9fb489cdb559651202cce94788e62c
# layered (2026-11-25): overridden later in this run by install_regena4_fig MEFHC_5iter_xsec_paper_pt_slices.pdf (9fca64a7779ce4f9...), the figure on the paper's pT edges
install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf     58e4d16ad6bc68f7bd17bae8d315b99ece6d66b821715d403120e0d6548357a2
# layered (2026-11-25): overridden later in this run by install_regena4_fig MEFHC_5iter_xsec_paper_pz_slices.pdf (4d56eb9b5033b855...), the figure on the paper's pT edges
install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf     4216003cfe47d376b97a3a32575e5fa00342e7528bfb1d2e8e647e9ea9f620b0
# layered (2026-11-28): overridden later in this run by install_current_fig control_corner.pdf (e12db8142596e49f...), q3 labelled in GeV/c (note-q3units-20261128)
install_current_fig control_corner.pdf                       f077a7a9cb052cdc02df0195d6c62c821471ab52490c36673939508b8d88d89d
install_current_fig control_plots.pdf                        8910181e147c32515159f477e7e6864870c5c1f46aa64638c55d2bcd447f098c
install_current_fig eavailW_band.pdf                         9e71e493612596634584adf57993d0bd2649373c25028141882a740359655d52
# layered (2026-11-28): overridden later in this run by install_current_fig eavail_marginal_vs_paper_pull_full.pdf (e0de179e4cfc4e05...), the figure in the note's serif fonts, with Fig. 3's GeV/c axis labels
install_current_fig eavail_marginal_vs_paper_pull_full.pdf   7f272d2639db72b2cecec5ada11d4bf4e0da470703f2729189bed86c880f0cb9
# layered (2026-11-28): overridden later in this run by install_current_fig mode_decomp_mec_eavail_central.pdf (fd05d1f082cb215e...), the file 430b42db2 installed (legend "Unfolded − GENIE CV"), pinned
install_current_fig mode_decomp_mec_eavail_central.pdf       b56f4d90b1047b8aa8842bf47534d457848208d97c201f3fd3e60ca2f32d2f0c
# install_current_fig q3_excess_projection.pdf               2c836ace97c0c36d811f698d9aa6652ff8f8b38867abb6ec6d149841029f8222   (symmetric ratio scale in note-figscales-20261125 below)

# Presentation-only redraws from the pinned inputs. See note-figscales-20261125/README.md for the producers and checks.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figscales-20261125/figs"
# layered (2026-11-28): overridden later in this run by install_current_fig runperiod_steps.pdf (21ae56bb225d315c...), the redesign Joseph approved (note-fig5-rfinal-20261128)
install_current_fig runperiod_steps.pdf                    79ebaf091fd82fc9fd384437fb0dfae6b02d50aa64dce91d9744eca0e954a821
install_current_fig q3_excess_projection.pdf                29ec1e63c6673acf3dffbac64fb436c777e6c5850ac668148e6d089d50d2d57d

# 2026-11-23 (rh/figs-b4-s3-20261123; Joseph approved each figure and caption): Figs. fig:bkg-residual-note,
# fig:coverage-5d-paper and fig:fived16-headline redrawn, presentation only. Record: note-figredraw-20261123/README.md
# (rounds 1-4 and the final R07 label; tools/run_arms.sh <wt> <bkg|cov|f16> P). Arm 0 reproduces each file installed
# above byte-equal but the date; every plotted value is bit-equal by name (tools/check_data.py). Fig. 7's heatmaps do
# not draw panel (a)'s 84 standard errors (kept in the data dump and checked). Installed after every earlier line.
NRD="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figredraw-20261123/figs"
install_redraw_fig() {  # install_redraw_fig <basename under $NRD and in $FIGDIR> <sha256>
  local src="$NRD/$1" dst="$FIGDIR/$1" want="$2"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# layered (2026-11-29): overridden later in this run by install_current_fig paper_fig_bkg_residual.pdf (11ce6129dc20e8b4...), the label audit (note-figlabels-20261129)
install_redraw_fig paper_fig_bkg_residual.pdf               4ce60395d4136cd21959665e6ee5d65fbd746fb99795e675a8d99c0af84180aa
install_redraw_fig paper_fig_coverage.pdf                   3d035311565d1e08f9226bf13d7553574cb178d7d6eb34be54ff0bf6f3ea826f
# layered (2026-11-26): overridden later in this run by install_current_fig fived16_headline.pdf (7700c4d474b3857d...), the figure on C_e^infl (V_F)
# install_redraw_fig fived16_headline.pdf                     1002e7056bfe457f1f932a10b886d4a7b2996fcfb8507dee380f2bb9f5826bf6   (retired 2026-12-11, Q10: merged into fived16_combined.pdf, installed below)

# 2026-11-25 (pT-edge option (i), Joseph 2026-11-24): the eight figures that compare with the published result, redrawn
# on the published pT edges 0.075/0.325/0.475 (A4; Fig. 2 under A4b, which also places the published points on the
# release axis's own bins, #1318). Record: docs/orchestration/state/ibu-chi2-20261123/regenA4/README.md (merged in #1329,
# 91d18499); each digest is that README's table and the file's line in regenA4/SHA256SUMS. Each OLD rerun reproduces the
# file installed above byte-equal but the date. Installed after every earlier line; the superseded lines above carry a
# "layered (2026-11-25)" comment. eavail_marginal_vs_paper_pull_full.pdf stays on our edges (regenA/README.md,
# Deferred tidy-up; KNOWN_ISSUES 103).
RA4="$REPO/docs/orchestration/state/ibu-chi2-20261123/regenA4/out"
install_regena4_fig() {  # install_regena4_fig <basename in $FIGDIR> <dir under $RA4> <sha256>
  local src="$RA4/$2/$1" dst="$FIGDIR/$1" want="$3"
  if [[ "$(sha256_of "$src")" != "$want" ]]; then
    echo "REFUSE install: $src does not have sha256 $want" >&2; exit 1
  fi
  cp "$src" "$dst"
  if [[ "$(sha256_of "$dst")" != "$want" ]]; then
    echo "REFUSE install: $dst differs from $src after the copy" >&2; exit 1
  fi
  echo "  installed $1 ($want)"
}
# layered (2026-11-28): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pt.pdf (711e2e439f0ca8e7...), the figure with TrueType fonts
install_regena4_fig MEFHC_5iter_xsec_proj_pt.pdf           a4b/e  82c0d63fc612b196d5a1abb0a187a0392f2ea791ac49011f7558ea94826cdf00
install_regena4_fig MEFHC_5iter_xsec_proj_pz.pdf           a4b/e  4d73ab9210fabf569d126d196ef205b7030257f66996a349657f5615d0a34a1d
# layered (2026-11-28): overridden later in this run by install_current_fig MEFHC_5iter_pull_full.pdf (2625646d5392a848...), 430b42db2's GeV/c-labelled figure with TrueType fonts
install_regena4_fig MEFHC_5iter_pull_full.pdf              e      8787db1e91688b4faa53088e0ef1f304fead8ff6d4de907e368efbab49bd884c
install_regena4_fig MEFHC_5iter_xsec_paper_pt_slices.pdf   e      9fca64a7779ce4f913325b3e551a2b3653fa09e47748ac9bb5608dcb0a0eee8b
install_regena4_fig MEFHC_5iter_xsec_paper_pz_slices.pdf   e      4d56eb9b5033b855a9c9ea0f83a8829bffccd5ae6f0f6def563b04bfe6ab3bb1
# layered (2026-11-28): overridden later in this run by install_current_fig tension_spectrum.pdf (dd195ec57b8038d9...), the figure at about 8 pt, with TrueType fonts
install_regena4_fig tension_spectrum.pdf                   e      f25ee7d28384cfac6f77dd35844db86ffa7ad31d5b99ab1586d48fdb3aa9772f
# layered (2026-11-28): overridden later in this run by install_current_fig tension_chi2_map.pdf (7d4b3d24fee983bf...), the figure at about 8 pt, with TrueType fonts
install_regena4_fig tension_chi2_map.pdf                   e      affa1fefae38443f12d28ea938149d57943a83f309210e20810a448966808427
# layered (2026-11-28): overridden later in this run by install_current_fig tension_mode_maps.pdf (d302f68cda4acf29...), the figure with TrueType fonts
install_regena4_fig tension_mode_maps.pdf                  e      fe405d2fcab8f55e74c2ab37ff42dd83421fc0352f58db77d9c9ba1805b1869d

# MINERvA Tune v1 labels on the current figure recipes. See note-tune-v1-legends-20261126/README.md.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-tune-v1-legends-20261126/figs"
# layered (2026-11-28): overridden later in this run by install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf (046b39db39f4de3a...), the readability pass's four-column figure (#1448), with TrueType fonts
install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf     846be3bd1647c14b5cb525626e129aa6753c03547681f432842c8b55afdadc5f
# layered (2026-11-28): overridden later in this run by install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf (c7c160407ba36202...), the figure with TrueType fonts
install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf     4e9560615d51839562cdf65e1399467110db220435cebe5c4fd1256a8cee8cf2
# layered (2026-11-28): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pz.pdf (44c6ee4e61a14552...), the figure with TrueType fonts
install_current_fig MEFHC_5iter_xsec_proj_pz.pdf             f50545b425446f4dc3b762a14f3714af8574c80778b5faf310437843bc2962ae
# layered (2026-11-28): overridden later in this run by install_current_fig control_plots.pdf (2c2ae1cc41b90f1d...), the file 430b42db2 installed (Fig. 1 overflow labels), pinned
install_current_fig control_plots.pdf                       65353e3acff2b22db326dd85dc766d9d981e5450d19edc2b4270d93e91be59f3
# layered (2026-11-29): overridden later in this run by install_current_fig generators_vs_unfolded_band_central.pdf (9f1f32cf6340875e...), the label audit (note-figlabels-20261129)
install_current_fig generators_vs_unfolded_band_central.pdf 5757bd67f2ce7a37e53479a6c41daf9c280c96fa4e5ecf160a514ca5cee32378
# layered (2026-11-29): overridden later in this run by install_current_fig paper_fig2_joint.pdf (2d599deacca87a8a...), the label audit (note-figlabels-20261129)
install_current_fig paper_fig2_joint.pdf                    9023625a876bd5ca6071fbc1f0b55de672f8a5b2609ff3e56a573f8e91d45fd5
# layered (2026-11-28): overridden later in this run by install_current_fig q3_excess_projection.pdf (e5d16df91c12e27b...), q3 labelled in GeV/c (note-q3units-20261128)
install_current_fig q3_excess_projection.pdf                c36d48dd624b3bf268cf7a19a50e0f5d4d67b74c6508f009956755dce3efb443

# 2026-11-26 (C_e^infl, V_F option C, readings #1368; the director's request): the sixteen-cell headline and generator-
# residual figures drawn from the V_F data product and readouts by input-only copies of their producers. Record:
# note-vffigs-20261126/README.md (tools/run.sh; each unchanged producer on the OLD records reproduces the file installed
# before byte for byte). fived16_genresidual.pdf was committed straight to figures/ on 2026-11-20 (note-genresid-20261120)
# and had no install line; it has one now. Installed after every earlier line.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-vffigs-20261126/figs"
# layered (2026-11-29): overridden later in this run by install_current_fig fived16_headline.pdf (fe465d240d8a3fde...), the label audit (note-figlabels-20261129)
# install_current_fig fived16_headline.pdf                    7700c4d474b3857d4485699803cbe50c1c7b23483624c1b58072797f6035e297   (retired 2026-12-11, Q10: merged into fived16_combined.pdf, installed below)
# layered (2026-11-29): overridden later in this run by install_current_fig fived16_genresidual.pdf (5acb1a61f9fc44ee...), the label audit (note-figlabels-20261129)
# install_current_fig fived16_genresidual.pdf                 4400bd70a3454b23d28e4b1c1f3885a60d2e48cdc6472f5722c5db59abb12b35   (retired 2026-12-11, Q10: merged into fived16_combined.pdf, installed below)

# 2026-11-28 (the figure-consistency pass; Joseph's go via the director): TrueType fonts for the 2D figures drawn in the
# paper fonts (restyle_2026_10.PRINT_FONT gains "pdf.fonttype": 42), the two tension figures at about 8 pt, and the
# last two sans-serif figures (eavail marginal, negative-weight ratio) in the note's serif fonts. Presentation only:
# every plotted array is equal to its unchanged recipe's. Also pins control_plots and mode_decomp_mec_eavail_central
# as 430b42db2 installed them, which no line here did. Record: note-figfonts-20261128/README.md (recipes, checks).
# MEFHC_5iter_xsec_paper_pt_slices.pdf: the readability pass's four-column figure (#1448, 3955936fd installed it as
# 9f1004b7 with no line here, so this script put the three-column 846be3bd back), from that pass's own command
# (tools/run_ptslices.sh), with TrueType fonts.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figfonts-20261128/figs"
# layered (2026-11-29): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pt.pdf (8f3c7445e7adcfb8...), Fig. 2 with covariance bars and the legend strip (note-fig2bars-20261129)
install_current_fig MEFHC_5iter_xsec_proj_pt.pdf            711e2e439f0ca8e753819ba3ee23436c7f7b4b8ad9a44606898b876d02df412f
# layered (2026-11-29): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pz.pdf (bc2a3230b63b8e6f...), Fig. 2 with covariance bars, log p∥ and the legend strip (note-fig2bars-20261129)
install_current_fig MEFHC_5iter_xsec_proj_pz.pdf            44c6ee4e61a1455212dca13effea56578ffa4241c80abf17960d34ff9e4e0aac
# layered (2026-11-29): overridden later in this run by install_current_fig MEFHC_5iter_pull_full.pdf (d8ad96d2621d8a33...), the label audit (note-figlabels-20261129)
install_current_fig MEFHC_5iter_pull_full.pdf               2625646d5392a84830b51a4964c7dc0f89df17cd3c3ccc36c2da752e9faaf5a7
# layered (2026-11-29): overridden later in this run by install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf (df8c59e9a22014fa...), the label audit (note-figlabels-20261129)
install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf    c7c160407ba36202152d40b6171ad5f23b4fb65df33b3cf5621c88bfed4089ff
# layered (2026-11-29): overridden later in this run by install_current_fig tension_spectrum.pdf (f608d7af36315ea0...), the label audit (note-figlabels-20261129)
install_current_fig tension_spectrum.pdf                    dd195ec57b8038d972f5d3dff7530309cef2d4fa5e14fb7ef7b9322892debdc0
# layered (2026-11-29): overridden later in this run by install_current_fig tension_chi2_map.pdf (deaca19311c74603...), the label audit (note-figlabels-20261129)
install_current_fig tension_chi2_map.pdf                    7d4b3d24fee983bff0ef5236fb09d05784d6717adbd29b65678a16e267164d73
# layered (2026-11-29): overridden later in this run by install_current_fig tension_mode_maps.pdf (bf118623cb17cfb8...), the label audit (note-figlabels-20261129)
install_current_fig tension_mode_maps.pdf                   d302f68cda4acf2919c37f3a5f5055bcb5da030b64a420cd7360d76d77b00219
# layered (2026-11-29): overridden later in this run by install_current_fig eavail_marginal_vs_paper_pull_full.pdf (785ae27d57d102d4...), the label audit (note-figlabels-20261129)
install_current_fig eavail_marginal_vs_paper_pull_full.pdf  e0de179e4cfc4e057e640f22989c404fde50c1a13cb645a88ba0b8ca92acc199
# layered (2026-11-29): overridden later in this run by install_current_fig negweight_ratio_2d.pdf (aacd20a242a83696...), the label audit (note-figlabels-20261129)
install_current_fig negweight_ratio_2d.pdf                  32e9d2bd599e7200ccf0ae339918906f104b4fccd2743af92f23776b7e07c8c1
# layered (2026-11-28): overridden later in this run by install_current_fig control_plots.pdf (3d575892ce065b1b...), q3 labelled in GeV/c (note-q3units-20261128)
install_current_fig control_plots.pdf                       2c2ae1cc41b90f1d188039ed0d4312e0a37b0f712803dfb07023495a6c89cc1c
# layered (2026-11-29): overridden later in this run by install_current_fig mode_decomp_mec_eavail_central.pdf (474e918bbdf8b6ab...), the label audit (note-figlabels-20261129)
install_current_fig mode_decomp_mec_eavail_central.pdf      fd05d1f082cb215e2c5a7e16da271a5adc8c561f6d783dfe022f7b6c3eb3caaa
# layered (2026-11-29): overridden later in this run by install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf (f2cba70af0f884db...), the label audit (note-figlabels-20261129)
install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf    046b39db39f4de3a34027cf7d27d90a042a0bcd4054a01ca8017d951b1025653

# 2026-11-28 (Fig. 5, fig:runperiod-steps): the redesign Joseph approved (Design R with the unanchored Codex session's
# changes; colours: before unfolding reco_data black, after unfolding this_work red). Drawn from committed records only:
# G4's runperiod_values.json, work_proxy.npz and fd_rpd.json (R1). Record: note-fig5-rfinal-20261128/README.md
# (tools/run_fig5.sh, tools/make_fig5_rfinal.py, fig5_values.json, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-fig5-rfinal-20261128/figs"
# layered (2026-12-12): overridden later in this run by install_current_fig runperiod_steps.pdf (000cdf024db83050...), the column-width redraw with panel letters (note-q11a-panels-20261212)
install_current_fig runperiod_steps.pdf                    21ae56bb225d315cb14d0b06c00eda2c8115dc823ed664231793c15c70d7b4ad

# 2026-11-28 (readability item 5, figure side; Joseph's go via the director): q3 is a momentum, so every printed q3 axis
# reads GeV/c (W and E_avail stay in GeV). Each file is its installed recipe re-run with only the label changed
# (make_control_plots.py, plot_control_corner.py, compose_q3_steps.py XLAB, text_fixes.tsv's q3 rows); every plotted
# array is unchanged. Record: note-q3units-20261128/README.md (tools/run_q3.sh, tools/checks_q3.py, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-q3units-20261128/figs"
# layered (2026-11-29): overridden later in this run by install_current_fig control_plots.pdf (2f90b1a23b542609...), the label audit (note-figlabels-20261129)
install_current_fig control_plots.pdf                     3d575892ce065b1b313ee801dfb1deaa74193ada9bd68bf34edfec050f9da9a1
# layered (2026-11-29): overridden later in this run by install_current_fig q3_excess_projection.pdf (ca8bca9c520defe4...), the label audit (note-figlabels-20261129)
install_current_fig q3_excess_projection.pdf              e5d16df91c12e27b6f5cb2a09f54079ee7017961629486038bae721d0265cecd
# layered (2026-11-29): overridden later in this run by install_current_fig control_corner.pdf (8cf766e689be2bfd...), the label audit (note-figlabels-20261129)
install_current_fig control_corner.pdf                    e12db8142596e49f58ed2be3c5d4a5ac272420805e5832a284355452c210a7e1
# layered (2026-11-29): overridden later in this run by install_current_fig migration_resolution.pdf (63d7073a377e6e58...), the label audit (note-figlabels-20261129)
install_current_fig migration_resolution.pdf              728d8cd70513a197fb0e80ffc1f508fe0eea22bcae25e3cd32ad5d68014c67e1

# 2026-11-29 (the figure label audit, Joseph's picks via the director): product names (refined 3D, 4D purity-subtracted,
# purity diagnostic), generator short names, GeV/$c$ with an italic c, inline units, the slices' y label without the
# misleading 10^n multiplier, colour-bar labels that match their captions, minus signs and range dashes, Fig. 23's box in
# the text's words. Each file is its installed recipe re-run from this tree; arm 0 (origin/main) reproduced every file
# installed above, and every drawn array is equal between the arms. Record: note-figlabels-20261129/README.md
# (tools/run_labels.sh, tools/checks_labels.py, runs/CHECKS.txt). fd_g_fig_modes.pdf is not here (its own job).
# c2_corr_spectra.pdf had no install line before (committed straight to figures/); it has one now.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figlabels-20261129/figs"
# layered (2026-11-30): overridden later in this run by install_current_fig c2_corr_spectra.pdf (071c9efa4ddb41e9...), the legend without "published" (note-figpub-20261130)
install_current_fig c2_corr_spectra.pdf                      c2320c58a74fac5df59bf2dba12d179e78c0541db446fe71047ebe7d1e0a3de7
install_current_fig control_corner.pdf                       8cf766e689be2bfdaf157286947bc47d39896c9d3686c4bdc969bf233cfcad9d
install_current_fig control_plots.pdf                        2f90b1a23b5426097223f730848c7adc6e3a65e2e2fbf2ca4728580d59ec1bb9
install_current_fig eavail_marginal_vs_paper_pull_full.pdf   785ae27d57d102d4bd4e0646ade828f1256d63be19c690f735f52ba4cdfcae3c
# install_current_fig fived16_genresidual.pdf                  5acb1a61f9fc44ee694063ded79c0495486db99d9f707bb1c3166882e3f9f8d6   (retired 2026-12-11, Q10: merged into fived16_combined.pdf, installed below)
# install_current_fig fived16_headline.pdf                     fe465d240d8a3fde066f24afb1f2e027f73c2f3e88501932f6a381640486f9d6   (retired 2026-12-11, Q10: merged into fived16_combined.pdf, installed below)
install_current_fig gbdt_bias_spread.pdf                     51505aad4ffb3f940ff0bde29b5b6cbfcd1c35cf477ac5f84b3722480800a75d
install_current_fig gbdt_prior_response.pdf                  1c90e037035053e0dcaf12ff605d49898276f8a6a3231c485bda5a83af86432b
install_current_fig generators_vs_unfolded_band_central.pdf  9f1f32cf6340875e189d55ac0927628ded5713b673a42783127436b6ab36679e
# layered (2026-12-23): overridden later in this run by install_current_fig MEFHC_5iter_pull_full.pdf (cda0d443c6000209...), version 2
install_current_fig MEFHC_5iter_pull_full.pdf                d8ad96d2621d8a3334f8f4f01568914200ba4cf739e2b3b088908ce9bc0fb623
# layered (2026-11-30): overridden later in this run by install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf (2695647ace4f2d18...), the legend without "published" (note-figpub-20261130)
install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf     f2cba70af0f884db82c63561f066ff446449722c6b66de869eac814663329341
# layered (2026-11-30): overridden later in this run by install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf (5ca16fdee4237a6b...), the legend without "published" (note-figpub-20261130)
install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf     df8c59e9a22014fae02724d9cadaeb92e47c81e004a7186ed391b0139ee8cf19
install_current_fig migration_resolution.pdf                 63d7073a377e6e583f94885193f8c98e34f41cb46d3d091a6e0625a40b4bf205
# layered (2026-12-17): overridden later in this run by install_current_fig mode_decomp_mec_eavail_central.pdf (cfbbfd7543f45cad...), the ratio panel (note-q13-fig8-20261216)
install_current_fig mode_decomp_mec_eavail_central.pdf       474e918bbdf8b6ab14f754142d3d9a12fda0838d1383cb2b3d12cbfe260be14e
# layered (2026-11-29): overridden later in this run by install_current_fig negweight_ratio_2d.pdf (612376f80a1a2de2...), the log-p_parallel redesign (note-fig12-logpz-20261129)
install_current_fig negweight_ratio_2d.pdf                   aacd20a242a836960bfbc001c4682805740d088bd2b7c5aa304d46d165a63a6e
# layered (2026-12-23): overridden later in this run by install_current_fig paper_fig2_joint.pdf (9e6b11d8d8db0a75...), version 2
install_current_fig paper_fig2_joint.pdf                     2d599deacca87a8ad08ec2828f017088c5483e1c5e39d2d62e79e81e0ba2879e
# layered (2026-12-12): overridden later in this run by install_current_fig paper_fig_bkg_residual.pdf (588a9eb2ee2a5642...), Fig. 2 on the final estimator (note-q12-fig2-20261212)
install_current_fig paper_fig_bkg_residual.pdf               11ce6129dc20e8b4666e97a2ba1949c38f5461674aeb1451eab6cfc6d9f29f50
# layered (2026-12-12): overridden later in this run by install_current_fig q3_excess_projection.pdf (f487bd52811b8cad...), panel letters and 2 mm capitals (note-q11a-panels-20261212)
install_current_fig q3_excess_projection.pdf                 ca8bca9c520defe4f113f3d9dbd0d2372528969b445343973a879607fa51f7f7
install_current_fig tension_chi2_map.pdf                     deaca19311c7460302e21cce7a8fa154f4a28135bd43e389e7988aac6a0817ab
install_current_fig tension_mode_maps.pdf                    bf118623cb17cfb868cf14c1d60f830a2c28a65a61bccc1c908c068f3390711a
install_current_fig tension_spectrum.pdf                     f608d7af36315ea0b5a35fb9c8723ac9f02afce9d6f25b2659b35f0c5186d4f9

# 2026-11-29 (the label audit, its split-out Fig. 22 job; Joseph's picks via the director): fd_g_fig_modes.pdf, the
# modes figure with the note's short generator names and U+2212, drawn locally through fd_gencmp_e's BOOT from the
# committed V_F readouts. It had no install line (it was installed as the V_F chain committed it, 889e175b);
# make_values_fived16.py FIGURES pins it. Record: fd/fig22-labels-20261129/README.md (tools/run_fig22.py, compare_fig22.py).
NFR="$REPO/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fig22-labels-20261129/figures"
install_current_fig fd_g_fig_modes.pdf                  6bd800cb0f34e8980edc3de7420442a9f39eb9cd51b0817f8e0605c64fdeb4cc

# 2026-11-29 (fig:negweight-ratio; Joseph's design, via the director): a log p_parallel axis, p_T shown to 2.5 GeV/c (the
# 2.5-4.5 row lies wholly below the purity floor), the cells the producer blanks drawn grey, and the most extreme bin
# outlined in white with its value printed beneath the axes. The ratio mesh is unchanged. Record:
# note-fig12-logpz-20261129/README.md (tools/run_fig12.sh, tools/checks_fig12.py, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-fig12-logpz-20261129/figs"
install_current_fig negweight_ratio_2d.pdf                   612376f80a1a2de2a110b9fefedfee42c027459c361a8edb73fc38f3bbf1cf3f

# 2026-11-29 (Fig. 2, fig:xsec; Joseph's option (A) with plain ratio panels, then option (ii), via the director): the
# upper panels' bars are V(2D)'s projected sigma (this work) and the published TotalCovariance's (MINERvA), the two
# series side by side; p∥ on a log axis with Fig. 19's range and ticks; codex-school2's sizing; no legend in the axes:
# the legend is its own file, MEFHC_5iter_xsec_proj_legend.pdf, a 2x2 strip on a \textwidth page that the note sets at
# width=\textwidth above the two panels. Every marker, step and ratio point is unchanged. Record:
# note-fig2bars-20261129/README.md (tools/run_fig2.sh, tools/compose_fig2_r4.py, tools/checks_fig2.py, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-fig2bars-20261129/figs"
# layered (2026-11-30): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pt.pdf (8d5a934f1a4c08da...), Fig. 2's labels without "published" (note-fig2labels-20261130)
install_current_fig MEFHC_5iter_xsec_proj_pt.pdf            8f3c7445e7adcfb881c8dc4d8e69144f3e0c1d0eb164d058f81db5d85d07badd
# layered (2026-11-30): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pz.pdf (89e0e56de465bb2d...), Fig. 2's labels without "published" (note-fig2labels-20261130)
install_current_fig MEFHC_5iter_xsec_proj_pz.pdf            bc2a3230b63b8e6f07ef81243fb2641a4321c7376e0f228268ab08113d16775a
# layered (2026-11-30): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_legend.pdf (3147a8e996ff9946...), Fig. 2's labels without "published" (note-fig2labels-20261130)
install_current_fig MEFHC_5iter_xsec_proj_legend.pdf        81b874b65e3c98a8d710f0d01d64dc3d3e802e75c75133a4c3135b02faba37ce

# 2026-11-30 (Joseph: Ref. [7] is no longer called "published", via rewrite-helper and the director): label-only redraws.
# Fig. 4's legend reads "MINERvA statistical covariance"; Figs. 16 and 17's read "MINERvA (PRD 104, 092007)". Each file
# is its installed recipe re-run from this tree; arm 0 (origin/main) reproduced the three files installed above, and every
# drawn array is equal between the arms. Record: note-figpub-20261130/README.md (tools/run_pub.sh, tools/checks_pub.py,
# runs/CHECKS-run3-600a5212-PASS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-figpub-20261130/figs"
install_current_fig c2_corr_spectra.pdf                      071c9efa4ddb41e90f10250eef0593970f5f2a2d36f0f3f7cc492ec8d8451ac5
install_current_fig MEFHC_5iter_xsec_paper_pt_slices.pdf     2695647ace4f2d18d92956906a402892d1ac8fd2dacc48a915a0e289d476489d
install_current_fig MEFHC_5iter_xsec_paper_pz_slices.pdf     5ca16fdee4237a6b038e09554b1eacb81f1d7e1131759919d902950a3642ea90

# 2026-11-30 (Fig. 2, fig:xsec; Joseph, via rewrite-helper and the director: Ref. [7] is no longer called
# "published"): labels only. The legend strip reads "MINERvA (PRD 104, 092007)" and "Tune v1 (PRD 104, 092007)";
# the ratio panels' y label reads "This work / MINERvA". Every drawing operation, marker and page is unchanged, and
# the strip keeps its \textwidth page, 2 columns and font. Record: note-fig2labels-20261130/README.md
# (tools/run_fig2labels.sh, tools/compose_fig2_r5.py, tools/checks_fig2labels.py, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-fig2labels-20261130/figs"
# layered (2026-12-23): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pt.pdf (fdc56a37a409cc36...), version 2
install_current_fig MEFHC_5iter_xsec_proj_pt.pdf            8d5a934f1a4c08da8675801d36a40170d75e5d26b082120c09923eb21da17b49
# layered (2026-12-23): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_pz.pdf (1bd1d0ae109fefd4...), version 2
install_current_fig MEFHC_5iter_xsec_proj_pz.pdf            89e0e56de465bb2d160c2772677da9c28f9c870bd9f37c0782900223766a571c
# layered (2026-12-23): overridden later in this run by install_current_fig MEFHC_5iter_xsec_proj_legend.pdf (bcfddaf20e57bd8d...), version 2
install_current_fig MEFHC_5iter_xsec_proj_legend.pdf        3147a8e996ff9946a82c3d04d58dec30062de9067500f9d7cfc3ed9f070cd1b1

# 2026-12-11 (Q10; Joseph's go via director-note): Figs. fived16-headline and sixteen-cell-generator-residuals merged into
# one full-width figure on a shared cell axis, fived16_combined.pdf: (a) the sixteen integrals, (b) the generators'
# fractional differences (FIG-910 variant B2, drawn at PRD's 7.0 in with every capital at least 2 mm there). The two
# figures it replaces are retired above: their install lines are commented out. Their files stay in figures/, unused by
# any build, because records still cite them by path (note-fig910-20261211/README.md lists the referrers). Record:
# note-fig910-20261211/README.md (tools/run.sh, tools/make_fig_fived16_combined.py, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-fig910-20261211/figs"
# layered (2026-12-23): overridden later in this run by install_current_fig fived16_combined.pdf (f50103b151c8c985...), version 2
install_current_fig fived16_combined.pdf                     d5054dba92ebb851a9f7bc9190010bc2cdf2d2afbba1bd9be254582c0cdb682b

# 2026-12-12 (Q11a, director-note's work order): panel letters, and every capital at least 2.0 mm at the PRD width
# (tools/measure_caps.py of note-fig910-20261211). Fig. runperiod-steps is redrawn for one PRD column (3.4 in) with its
# panels stacked, (a) above (b), by make_fig3_col.py, whose computation is make_fig5_rfinal.py's byte for byte; it is
# included at that natural width. Fig. q3-excess-projection is its installed recipe with one more layer,
# compose_q3_panels.py: fonts raised to the 2 mm floor, letters (a)-(c) ((b) and (c) directly above their own axes, one
# line clear of (a)'s x label), the lower panels' bottom raised 0.063 in and their top lowered 0.243 in. Arm 0
# renders each installed file pixel-identically; every drawn array and value is equal between the arms (one
# summation-order float, 3.7e-11, against the committed fig5_values.json). Record: note-q11a-panels-20261212/README.md
# (tools/run.sh, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-q11a-panels-20261212/figs"
# layered (2026-12-21): overridden later in this run by install_current_fig runperiod_steps.pdf (60f1f8edd6490b44...), the KI-113 item 2 redraw (note-ki113-fig3b-20261221)
install_current_fig runperiod_steps.pdf                      000cdf024db83050ae3ccd7e353c276b1a36ce38071f21ea3e8e6ad8c6a20fcc
# layered (2026-12-23): overridden later in this run by install_current_fig q3_excess_projection.pdf (bc5f6def3f740425...), version 2
install_current_fig q3_excess_projection.pdf                 f487bd52811b8cad60078da3c2fa63ba4e530a689cb1eeac8b9fe1b8e0379320

# 2026-12-12 (Q12; Joseph's design via director-note's work order): Fig. bkg-residual-note shows the multidimensional
# refined estimator's nominal closure (s5e assess_receipt.json 84266e30 points.nominal, 40 experiments) beside the
# deterministic purity control, as two heatmaps; the joint-cell strip moves to the appendix figure bkg-residual-cells
# with three arms (purity 9, low-capacity refinement 60, final 40). Every capital at least 2 mm at 6.5 and 7.0 in.
# Record: note-q12-fig2-20261212/README.md (tools/run.sh, tools/make_fig2_final.py, tools/checks_q12.py, runs/CHECKS.txt).
# 2026-12-13 (Q12b): the appendix and its figure bkg-residual-cells are withdrawn (one-appendix structure); the record
# keeps the figure and its producer.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-q12-fig2-20261212/figs"
# layered (2026-12-23): overridden later in this run by install_current_fig paper_fig_bkg_residual.pdf (d8fd723c21a2d23b...), version 2
install_current_fig paper_fig_bkg_residual.pdf               588a9eb2ee2a56429e767888b220042a7a23f2c1f7cf0ff815bbfba2763ca222
# 2026-12-18 (Ben's review, Joseph-approved; integrated from Overleaf cbc965cf by director-note): Fig. control
# relabels the data series "MINERvA open data" and drops the grey in-figure note "Wide final intervals are compressed".
# The text layer differs from 2f90b1a2 in exactly those two strings; page size unchanged. The producer change is
# nd-unfolding/make_control_plots.py (record make_control_plots.patch). Record: note-fig1-ben-20261218/README.md.
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-fig1-ben-20261218/figs"
# layered (2026-12-18): overridden later in this run by install_current_fig control_plots.pdf (a49b70b83b577b89...), "Events / bin" and the dashed unity line (note-q14b-fig1-20261218)
install_current_fig control_plots.pdf                        7977a8face36935bf30ceb0dcca0022e8ba07b53e1377428be062ed3150b473f

# 2026-12-17 (Q13; director-note's work order, labels B): Fig. modedecomp gains a lower panel, the refined 3D result
# divided by GENIE and by GENIE + Valencia MEC (the plotted bar tops), points only, from compose_family4's own arrays
# checked against f_redraw3d.log. Plain 9.3 pt axis labels (the Fig. 2 convention); the caption carries the unit. The
# figure before Q13 renders pixel-identical from its committed recipe (arm 0). Every text span at least 2 mm at 6.5 and
# 7.0 in. Record: note-q13-fig8-20261216/README.md (tools/run.sh, tools/make_fig8_ratio.py, tools/checks_q13.py,
# runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-q13-fig8-20261216/figs"
# layered (2026-12-23): overridden later in this run by install_current_fig mode_decomp_mec_eavail_central.pdf (a1c872059930ff78...), version 2
install_current_fig mode_decomp_mec_eavail_central.pdf       cfbbfd7543f45cad7d7e7e86fd1eefe17d806ac34f697e252d531e2890a0e669
# 2026-12-18 (Q14b; director-note's Q14 work order, Fig. 1 part): Fig. control's spectrum panels read "Events / bin"
# (the caption already states the normalization to the data exposure) and the ratio panels' unity line is dashed. The
# figure before Q14b (7977a8fa) renders byte for byte from its committed recipe with the round-12 producer (arm 0); the
# text layer differs only in the two y labels. Record: note-q14b-fig1-20261218/README.md (tools/run.sh,
# tools/checks_q14b.py, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-q14b-fig1-20261218/figs"
install_current_fig control_plots.pdf                        a49b70b83b577b8983efe60bc078d0c997d208b63c00671be722c28155ae0a79

# 2026-12-21 (KI-113 item 2; the director's request after #2484): Fig. runperiod-steps panel (b)'s after-unfolding bars
# are item2_rpd.json readings.sigma_fixed (the KI-113-fixed replicas) in place of fd_rpd.json R1 sigma; the points and
# panel (a) are unchanged. make_fig3b_ki113.py = make_fig3_col.py with that one plotted change; its fig5_values.json equals
# note-q11a-panels-20261212's at every leaf but the bars, code_sha256 and the added input pin. Record:
# note-ki113-fig3b-20261221/README.md (tools/run.sh, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-ki113-fig3b-20261221/figs"
install_current_fig runperiod_steps.pdf                      60f1f8edd6490b441deafe018a40fae30a14eb552bbe9044551f8d00cbe3d25c

# 2026-12-22 (tier3-design's ruling 4, V2-GROUPD-1222): Fig. runperiod-steps panel (b) shows the before-unfolding points
# only, because the after-unfolding ones are five-observable results of the 135 MeV version. Layered on the pin above;
# every value that stays is equal to note-ki113-fig3b-20261221's. Record: note-fig3b-recoonly-20261222/README.md
# (tools/run.sh, runs/CHECKS.txt).
NFR="$REPO/docs/orchestration/state/2d-closeout/stageF/methods/note-fig3b-recoonly-20261222/figs"
install_current_fig runperiod_steps.pdf                      9e9c0a1fcdf9cf9ac7034641ef9c1870a82632b12d7a74d519cfb19ef3b770bb

# 2026-12-23 (version 2, 139.57 MeV; PRELIMINARY): the five-observable result summed over the other observables, and the
# sixteen integrals. Records: v2-5d-20261222/projection/note-figures/README.md and v2-note-words-20261222/fig10-20261223/README.md.
NFR="$REPO/docs/orchestration/state/v2-5d-20261222/projection/note-figures"
install_current_fig MEFHC_5iter_pull_full.pdf                   cda0d443c600020924a52aba0619eafb32fa96b3af3ac0c447f0cd81377f508a
install_current_fig MEFHC_5iter_xsec_proj_pt.pdf                fdc56a37a409cc362b0d0dade4f3c7976a7ab245c935ee17790c20f2599934c7
install_current_fig MEFHC_5iter_xsec_proj_pz.pdf                1bd1d0ae109fefd44cab9890799985b8532845db746241769bc5365ae1d6881d
install_current_fig MEFHC_5iter_xsec_proj_legend.pdf            bcfddaf20e57bd8d0fd34d79cf236fab840737acd04bf5d53f34b94e6472ed95
install_current_fig mode_decomp_mec_eavail_central.pdf          a1c872059930ff78689995e456dcde8b01c512b4a35f44d4c08884e14405cfb5
install_current_fig paper_fig2_joint.pdf                        9e6b11d8d8db0a75a135f5728cb491fb72746a8ee238889d109537aff830874e
install_current_fig q3_excess_projection.pdf                    bc5f6def3f7404252095e1f527c23cbe52d6b277e2c6f441feb1da03628d2ed5
NFR="$REPO/docs/orchestration/state/v2-20261130/v2-note-words-20261222/fig10-nuwroch-20261223"  # NuWro on hydrocarbon (Joseph, 2026-12-23)
install_current_fig fived16_combined.pdf                        f50103b151c8c9856b3a610bd8c089ca488f46f5cb378b9602159c3567b25b20
NFR="$REPO/docs/orchestration/state/v2-20261130/v2-note-words-20261222/four-way-marks-20261223"
install_current_fig muon_four_way_ratio.pdf                     ca56fea5e3758d22c84127e6c2f057eafa435511388c6636ed538e275f814f1b
# 2026-12-24: the same figure without the word PRELIMINARY, for the release. Record: note-fig11-label-20261224/README.md.
NFR="$REPO/docs/orchestration/state/v2-20261130/note-fig11-label-20261224"
install_current_fig muon_four_way_ratio.pdf                       4dfe127ea81b54f86b4a9b77fa6dd5c43bc55688eb21b196906350d56516c953
# 2026-12-23 (version 2): Fig. bkg-residual-note at 139.57 MeV, both panels. Record: note-fig2-139-20261223/README.md.
NFR="$REPO/docs/orchestration/state/v2-20261130/note-fig2-139-20261223/figs"
install_current_fig paper_fig_bkg_residual.pdf               d8fd723c21a2d23b6e1d9ab738b79789c22a2391bf3527522dd9575eb38c25b3
# 2026-12-24 (version 2): Figs. eavailWexcess and q3excess with outlined bins, layered on the pins above. Record: note-fig67-outlines-20261224/README.md.
NFR="$REPO/docs/orchestration/state/v2-20261130/note-fig67-outlines-20261224"
install_current_fig paper_fig2_joint.pdf                        fb5ccf0d3b9bf151747aff77ce5896f41a167048863694f6bddbcd5f9143cd8d
install_current_fig q3_excess_projection.pdf                    65ca5664dba43def305bd75ed4afade485b6c3bfcc77c83e674e68cb0b321c70

# 2026-12-28 (version 2): the figures with our uncertainties, drawn again with the missed events' own weights; the last two also with the note's present names.
# Records: v2-5d-own-weights-20261227/projection/note-figures/README.md, fig10-own-weights-20261228/README.md, fig-four-way-own-weights-20261228/README.md.
NFR="$REPO/docs/orchestration/state/v2-5d-own-weights-20261227/projection/note-figures"
install_current_fig MEFHC_5iter_pull_full.pdf                       cda0d443c600020924a52aba0619eafb32fa96b3af3ac0c447f0cd81377f508a
install_current_fig MEFHC_5iter_xsec_proj_pt.pdf                    467818857561257999c4a2db7bf9592abfcc8b3fd26b8387d4a709fe482c2f5f
install_current_fig MEFHC_5iter_xsec_proj_pz.pdf                    a81b1d5c3eb509cd4b63d4454272708378ef162aa74ccf482dc036e4b9220e87
install_current_fig MEFHC_5iter_xsec_proj_legend.pdf                bcfddaf20e57bd8d0fd34d79cf236fab840737acd04bf5d53f34b94e6472ed95
install_current_fig mode_decomp_mec_eavail_central.pdf              103794cc87b0a15548903f3b8be7be0a245be2ea3087c685aca951d6f42d292c
install_current_fig paper_fig2_joint.pdf                            fb0aa813e6467341c82bf0313e51b0e19712379d599220750c55912eb60cffd9
install_current_fig q3_excess_projection.pdf                        4c56162638144c09399bd3409cd01aa099765131f626932e38d18bbdca0a6165
NFR="$REPO/docs/orchestration/state/v2-20261130/fig10-own-weights-20261228"
install_current_fig fived16_combined.pdf                            625613598ac21a27144a561e6810dddab474a2efe48982a2dc2932f7832fbe0a
NFR="$REPO/docs/orchestration/state/v2-20261130/fig-four-way-own-weights-20261228"
install_current_fig muon_four_way_ratio.pdf                         1db762f317a67a3d72c6fff2f492a4b78353e9e7cef56e5639ad803f73141cfd
# 2027-01-01: drawn from the data package, with the new muon-only OmniFold result. Record: fig-four-way-package-20270101/README.md.
NFR="$REPO/docs/orchestration/state/v2-20261130/fig-four-way-package-20270101"
install_current_fig muon_four_way_ratio.pdf                         6e778d076f93ba938fa7cefa8cb4b712ff9be4430c8a98e5f83d1eb6044451f2

echo
echo "== paper-only vector crops =="
# These are lossless crops of validated source figures, not new measurements.
# The validation crop keeps only the standardized-residual map and removes the
# covariance-distance histogram; the generator crop removes the ROOT canvas's
# large unused margin.
assert_pdf_page_size() {
  local source_pdf="$1"
  local expected_size="$2"
  local actual_size
  if command -v pdfinfo >/dev/null 2>&1; then
    actual_size=$(pdfinfo "$source_pdf" | awk '/^Page size:/ {print $3 " x " $5; exit}')
  elif command -v gs >/dev/null 2>&1; then
    # NERSC's TeX Live module supplies pdfcrop but not Poppler's pdfinfo.
    # Query the first-page MediaBox with the system Ghostscript instead.
    actual_size=$(gs -q -dNOSAFER -dNODISPLAY -sSourcePDF="$source_pdf" -c \
      'SourcePDF (r) file runpdfbegin /mb 1 pdfgetpage /MediaBox get def
       mb 2 get mb 0 get sub =only ( x ) print
       mb 3 get mb 1 get sub =only quit')
  else
    echo "REFUSE paper crop: neither pdfinfo nor gs is available to verify $source_pdf" >&2
    exit 1
  fi
  if [[ "$actual_size" != "$expected_size" ]]; then
    echo "REFUSE paper crop: $source_pdf is $actual_size pts, expected $expected_size pts" >&2
    exit 1
  fi
}

# Absolute panel crops are intentionally coupled to these source canvases.
# Refuse rather than silently select the wrong panel after upstream regeneration.
# 2026-11-17 (the note palette, tier 2): Fig. 8 is drawn at its 0.70 \textwidth slot, 4.55 x 2.3 in
# (note-figstyle-20261117/resize.tsv), so its page and the left-panel crop change with it. The crop keeps the map and
# its colour bar: their right edge is at x = 171.3 pt and the histogram's y label begins at 174.0 pt (pdftotext -bbox).
# 2026-11-22 (rewrite into main): the crops paper_validation_residual.pdf and paper_eavailW_generators.pdf are no
# longer regenerated. No build includes either (the short paper that did was retired on 2026-11-21), and figure round 3
# saved MEFHC_5iter_pull_full.pdf cropped to its content (292.9 x 130.0 pt), so the left-panel bbox and its page-size
# guard below no longer describe it. Their committed files are unchanged (note-figpins-20261122/README.md). The
# primer's paper_joint_localization.pdf is still cropped, with its guard.
# assert_pdf_page_size "$FIGDIR/MEFHC_5iter_pull_full.pdf" "327.6 x 165.6"
assert_pdf_page_size "$FIGDIR/excess_eavail_W.pdf" "1152 x 331.2"

# pdfcrop --bbox '0 0 172.5 165.6' \
#   "$FIGDIR/MEFHC_5iter_pull_full.pdf" \
#   "$FIGDIR/paper_validation_residual.pdf"
# pdfcrop --margins '4 4 4 4' \
#   "$FIGDIR/eavailW_band.pdf" \
#   "$FIGDIR/paper_eavailW_generators.pdf"
pdfcrop --bbox '400 0 1152 331.2' \
  "$FIGDIR/excess_eavail_W.pdf" \
  "$FIGDIR/paper_joint_localization.pdf"
