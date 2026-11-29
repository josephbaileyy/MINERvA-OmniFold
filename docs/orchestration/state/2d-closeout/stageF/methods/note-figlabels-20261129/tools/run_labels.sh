#!/usr/bin/env bash
# note-figlabels-20261129: one arm of every figure the label audit changes, each by its installed recipe, run from W.
#   bash run_labels.sh <worktree W> <negweight inputs dir> <scratch dir FR, must not exist>
# Arm 0 is W = a detached worktree at origin/main (every producer, tool and table as installed); arm 1 is W = this branch.
# Nothing here edits a producer: each step runs W's own scripts. Outputs go under FR; FR/final/<installed name>.pdf is
# the file the step makes for docs/analysis-note/figures/. Each step's rc goes to FR/steps.log; exit 0 only if all are 0.
#   step      figures (label)                          the installed recipe (its record)
#   q3        control_plots, q3_excess_projection,    note-q3units-20261128/tools/run_q3.sh <W> <FR> (unchanged)
#             control_corner, migration_resolution
#   a4        MEFHC_5iter_pull_full (fig:pull),       ibu-chi2-20261123/regenA4/receipts/regenA4_run.sh <W> e <er.root>
#             _paper_pz_slices, tension_mode_maps      (note-figfonts-20261128 part (a), unchanged)
#   tc        tension_spectrum, tension_chi2_map      note-figfonts-20261128/tools/run_tension_c.sh (unchanged)
#   pts       MEFHC_5iter_xsec_paper_pt_slices        note-figfonts-20261128/tools/run_ptslices.sh (unchanged)
#   eav       eavail_marginal_vs_paper_pull_full      note-figfonts-20261128/tools/run_eavail.sh <W> main 1 <3D> (W's copy)
#   nw        negweight_ratio_2d                      note-figfonts-20261128/tools/run_negweight.sh <W> 1 <inputs> (unchanged)
#   joint     paper_fig2_joint                        note-tune-v1-legends-20261126 README: make_figs.py (mpl 3.11.2)
#   gen       generators_vs_unfolded_band_central     the same README: compose_fig18.py <family4 pickles> (mpl 3.10.8)
#   fam4      mode_decomp_mec_eavail_central          note-figs-20261127 FIGS-REPORT: compose_family4.py <pickles> (mpl
#                                                     3.10.8), then note-figround-20261121's strip_stamp.py
#   c2        c2_corr_spectra                         c2-efficiency-20261127/c2_corr_figure.py --out (mpl 3.10.8)
#   f16       fived16_headline                        note-vffigs-20261126/tools/run.sh's vf arm: --variant P, miniconda3,
#                                                     capture_palette.py, LAYOUT_PALETTE=1
#   gres      fived16_genresidual                     the same run.sh's vf arm: figenv/mpl3108, from W
#   bkg       paper_fig_bkg_residual                  note-figredraw-20261123/tools/run_arms.sh's arm 1, variant P
#   gb24      gbdt_bias_spread                        note-figstyle-20261117 arms.sh arm 1: palette_run.py over analyze.py
#   gb25      gbdt_prior_response                     note-figpass-20261119 arms_layout.sh arm 1: layout_run.py over it
set -u
W=$1; NW=$2; FR=$3
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
W=$(cd "$W" && pwd -P)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; T=$M/note-figstyle-20261117/tools; FF=$M/note-figfonts-20261128/tools
FV=$HOME/cov2d-work/figenv; MPL=$FV/mpl3108; RMPL=$FV/rootmpl3108; REL=$FV/mpl3112; PE=$FV/pdfedit/bin/python
CONDA=$HOME/miniconda3; STRIP=$M/note-figround-20261121/tools/strip_stamp.py
ER=$W/docs/orchestration/state/ibu-chi2-20261123/tier1/units/e/er.root
X3D=$HOME/cov2d-work/figfetch/f3d-a/xsec_3d_MEFHC_5iter_lgbm.root
RC7=$HOME/cov2d-work/fig1run/k1/in/fig_arrays.npz
PK=$M/note-figstyle-20261113/runs/family4/pickles
mkdir -p "$FR"/{final,home,mpl,logs}
note() { echo "$*" | tee -a "$FR/steps.log"; }
sha() { shasum -a 256 "$1" | cut -c1-64; }
note "# run_labels.sh ($(date -u +%FT%TZ)): W=$(git -C "$W" rev-parse HEAD) dirty=$(git -C "$W" status --porcelain | wc -l | tr -d ' ')"
# pinned inputs outside the repository (refuse on a mismatch)
for pin in "$X3D 0dd94830" "$RC7 72394a2b" "$NW/2d_xsec_negweight_seed1_hist5.root 2624448d" "$NW/2d_xsec_purity_seed1_hist5.root e8adc117"; do
  set -- $pin; got=$(sha "$1"); [ "${got:0:8}" = "$2" ] || { note "REFUSE: $1 sha $got, want $2"; exit 2; }
done
rc_all=0
step() { local n=$1 r=$2; note "$n rc=$r"; [ "$r" = 0 ] || rc_all=1; }
envi() { local V=$1; shift; env -i PATH="$V/bin:/usr/bin:/bin" HOME="$FR/home" MPLCONFIGDIR="$FR/mpl" PYTHONDONTWRITEBYTECODE=1 \
  SOURCE_DATE_EPOCH=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 "$@"; }
put() { [ -f "$1" ] && cp "$1" "$FR/final/$2" || { note "  missing $1"; rc_all=1; }; }

bash "$M/note-q3units-20261128/tools/run_q3.sh" "$W" "$FR/q3" > "$FR/logs/q3.txt" 2>&1; step q3 $?
for n in control_plots q3_excess_projection control_corner migration_resolution; do put "$FR/q3/stripped/$n.pdf" "$n.pdf"; done

bash "$W/docs/orchestration/state/ibu-chi2-20261123/regenA4/receipts/regenA4_run.sh" "$W" e "$ER" "$FR/a4" > "$FR/logs/a4.txt" 2>&1; step a4 $?
put "$FR/a4/fig3/o/MEFHC_5iter_pull_full.pdf" MEFHC_5iter_pull_full.pdf
put "$FR/a4/sl/strip/MEFHC_5iter_xsec_paper_pz_slices.pdf" MEFHC_5iter_xsec_paper_pz_slices.pdf
put "$FR/a4/tn/o/tension_mode_maps.pdf" tension_mode_maps.pdf

bash "$FF/run_tension_c.sh" "$W" "$ER" "$FR/tc" > "$FR/logs/tc.txt" 2>&1; step tc $?
for n in tension_spectrum tension_chi2_map; do put "$(find "$FR/tc" -name "$n.pdf" | head -1)" "$n.pdf"; done

bash "$FF/run_ptslices.sh" "$W" "$ER" "$FR/pts" > "$FR/logs/pts.txt" 2>&1; step pts $?
put "$(find "$FR/pts" -path '*strip*' -name MEFHC_5iter_xsec_paper_pt_slices.pdf | head -1)" MEFHC_5iter_xsec_paper_pt_slices.pdf

bash "$FF/run_eavail.sh" "$W" main 1 "$X3D" "$FR/eav" > "$FR/logs/eav.txt" 2>&1; step eav $?
put "$FR/eav/strip/eavail_marginal_vs_paper_pull_full.pdf" eavail_marginal_vs_paper_pull_full.pdf

bash "$FF/run_negweight.sh" "$W" 1 "$NW" "$FR/nw" > "$FR/logs/nw.txt" 2>&1; step nw $?
put "$(find "$FR/nw" -name negweight_ratio_2d.pdf | head -1)" negweight_ratio_2d.pdf

mkdir -p "$FR/joint"
( cd "$W" && envi "$REL" python3 publication/release/figs/make_figs.py --npz "$RC7" --outdir "$FR/joint" ) > "$FR/logs/joint.txt" 2>&1
step joint $?; put "$FR/joint/fig2_joint_localization.pdf" paper_fig2_joint.pdf

mkdir -p "$FR/gen/o" "$FR/gen/cap"
( cd "$FR/gen/o" && envi "$MPL" python3 "$T/capture_palette.py" "$FR/gen/cap" \
    "$M/note-fig18-20261121/tools/compose_fig18.py" "$PK" "$FR/gen/o" ) > "$FR/logs/gen.txt" 2>&1
step gen $?; put "$FR/gen/o/generators_vs_unfolded_band_central.pdf" generators_vs_unfolded_band_central.pdf

mkdir -p "$FR/fam4/o" "$FR/fam4/cap" "$FR/fam4/strip"
( cd "$FR/fam4/o" && envi "$MPL" python3 "$T/capture_palette.py" "$FR/fam4/cap" \
    "$M/note-figpass-20261119/tools/compose_family4.py" "$PK" "$FR/fam4/o" ) > "$FR/logs/fam4.txt" 2>&1; r=$?
[ $r = 0 ] && { "$PE" -I "$STRIP" "$FR/fam4/o/mode_decomp_mec_eavail_central.pdf" "$FR/fam4/strip/mode_decomp_mec_eavail_central.pdf" \
    "$FR/fam4/strip/mode_decomp_mec_eavail_central.json" >> "$FR/logs/fam4.txt" 2>&1; r=$?; }
step fam4 $r; put "$FR/fam4/strip/mode_decomp_mec_eavail_central.pdf" mode_decomp_mec_eavail_central.pdf

mkdir -p "$FR/c2"
( cd "$W" && envi "$MPL" python3 -I -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/c2-efficiency-20261127/c2_corr_figure.py \
    --out "$FR/c2/c2_corr_spectra.pdf" ) > "$FR/logs/c2.txt" 2>&1
step c2 $?; put "$FR/c2/c2_corr_spectra.pdf" c2_corr_spectra.pdf

mkdir -p "$FR/f16/o" "$FR/f16/cap"
( cd "$FR/f16/o" && envi "$CONDA" LAYOUT_PALETTE=1 python3 -I "$T/capture_palette.py" "$FR/f16/cap" \
    "$M/note-vffigs-20261126/tools/make_fig_fived16_headline.py" --variant P --out "$FR/f16/o" ) > "$FR/logs/f16.txt" 2>&1
step f16 $?; put "$FR/f16/o/fived16_headline.pdf" fived16_headline.pdf

mkdir -p "$FR/gres/o"
( cd "$W" && envi "$MPL" python3 -I "$M/note-vffigs-20261126/tools/make_fig_fived16_genresidual.py" --out "$FR/gres/o" ) \
  > "$FR/logs/gres.txt" 2>&1
step gres $?; put "$FR/gres/o/fived16_genresidual.pdf" fived16_genresidual.pdf

mkdir -p "$FR/bkg/o" "$FR/bkg/cap"
( cd "$FR/bkg/o" && envi "$CONDA" LAYOUT_PALETTE=1 python3 -I "$T/capture_palette.py" "$FR/bkg/cap" \
    "$M/note-figredraw-20261123/tools/fig_m3_background.py" --variant P --repo "$W" --outdir "$FR/bkg/o" ) > "$FR/logs/bkg.txt" 2>&1
step bkg $?; put "$FR/bkg/o/m3_fig1_background.pdf" paper_fig_bkg_residual.pdf

mkdir -p "$FR/gb24/o" "$FR/gb24/cap"
( cd "$FR/gb24/o" && envi "$REL" PYTHONPATH="" python3 "$T/capture_palette.py" "$FR/gb24/cap" "$T/palette_run.py" \
    "$W/nd-unfolding/gbdt_model_dependence/analyze.py" --out "$FR/gb24/o" --print-style ) > "$FR/logs/gb24.txt" 2>&1
step gb24 $?; put "$FR/gb24/o/gbdt_bias_spread.pdf" gbdt_bias_spread.pdf

mkdir -p "$FR/gb25/o" "$FR/gb25/cap"
( cd "$FR/gb25/o" && envi "$REL" LAYOUT_PALETTE=1 PYTHONPATH="" python3 "$T/capture_palette.py" "$FR/gb25/cap" \
    "$M/note-figpass-20261119/tools/layout_run.py" "$W/nd-unfolding/gbdt_model_dependence/analyze.py" --out "$FR/gb25/o" \
    --print-style ) > "$FR/logs/gb25.txt" 2>&1
step gb25 $?; put "$FR/gb25/o/gbdt_prior_response.pdf" gbdt_prior_response.pdf

( cd "$FR/final" && shasum -a 256 *.pdf > SHA256SUMS )
note "# done rc_all=$rc_all"
exit $rc_all
