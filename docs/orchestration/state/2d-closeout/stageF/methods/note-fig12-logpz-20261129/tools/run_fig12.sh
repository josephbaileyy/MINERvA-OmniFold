#!/usr/bin/env bash
# note-fig12-logpz-20261129: Fig. 12 (negweight_ratio_2d, fig:negweight-ratio), three arms of the installed recipe
# (note-figfonts-20261128/tools/run_negweight.sh, copied here with one change: extra producer flags per arm).
#   bash run_fig12.sh <worktree W> <inputs dir> <scratch dir FR, must not exist>
#   arm0  --print-style                          (W's producer, new flags off: must reproduce the installed file)
#   crop  --print-style --logx --pt-max 2.5      (variant B as Joseph chose it: log p_parallel, p_T to 0-2.5)
#   finalA crop + --grey-unreported --label-outlier --label-at below-axes   (the label under the tick labels, left)
#   finalB crop + --grey-unreported --label-outlier --label-at column-grey  (the label in the grey cell above the column)
# Each under capture_palette.py, env -i, figenv/rootmpl3108, BLAS threads 1; inputs copied and checked against their
# SHA256SUMS as run_negweight.sh does. Writes only under FR. Exit 0 only if every arm exits 0.
set -u
W=$1; I=$2; FR=$3
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
T=$W/docs/orchestration/state/2d-closeout/stageF/methods/note-figstyle-20261117/tools
V=$HOME/cov2d-work/figenv/rootmpl3108
rc_all=0
for arm in arm0 crop finalA finalB; do
  case $arm in arm0) EXTRA=(--print-style);; crop) EXTRA=(--print-style --logx --pt-max 2.5);;
               finalA) EXTRA=(--print-style --logx --pt-max 2.5 --grey-unreported --label-outlier --label-at below-axes);;
               finalB) EXTRA=(--print-style --logx --pt-max 2.5 --grey-unreported --label-outlier --label-at column-grey);; esac
  A=$FR/$arm; RUNS=$A/cwd/HANDOFF_bkg_negweight/runs
  mkdir -p "$A"/{o,cap,home,mplcfg} "$RUNS"
  cp "$I"/2d_xsec_purity_seed1_hist5.root "$I"/2d_xsec_negweight_seed1_hist5.root "$RUNS/"
  ( cd "$RUNS" && shasum -a 256 -c "$I/SHA256SUMS" ) > "$A/inputs-check.txt" 2>&1 || { echo "REFUSE: inputs differ"; exit 2; }
  ( cd "$A/cwd" && env -i PATH="$V/bin:/usr/bin:/bin" HOME="$A/home" MPLCONFIGDIR="$A/mplcfg" PYTHONDONTWRITEBYTECODE=1 \
      OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONPATH="" \
      python3 "$T/capture_palette.py" "$A/cap" "$W/2d-unfolding/plot_negweight_ratio.py" --out "$A/o/negweight_ratio_2d.pdf" \
      "${EXTRA[@]}" ) > "$A/log.txt" 2>&1
  r=$?; echo "$arm (${EXTRA[*]}) rc=$r: $(tail -1 "$A/log.txt")" | tee -a "$FR/steps.log"
  [ $r = 0 ] || rc_all=1
done
exit $rc_all
