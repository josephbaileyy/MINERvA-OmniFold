#!/usr/bin/env bash
# note-fig5-rfinal-20261128: render Fig. 5 (runperiod_steps.pdf) from committed records, laptop only.
#   bash run_fig5.sh <repo worktree W> <out dir FR, must not exist>
# figenv mpl3108 (Python 3.12.2, matplotlib 3.10.8, numpy 1.26.4), poppler (pdffonts, pdfinfo), threads 1.
set -u
W=$1; FR=$2
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
mkdir -p "$FR/mpl"
T=$W/docs/orchestration/state/2d-closeout/stageF/methods/note-fig5-rfinal-20261128/tools
( cd "$FR" && env -i PATH="/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin" HOME="$FR" MPLCONFIGDIR="$FR/mpl" \
    SOURCE_DATE_EPOCH=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    VECLIB_MAXIMUM_THREADS=1 "$HOME/cov2d-work/figenv/mpl3108/bin/python3" -I "$T/make_fig5_rfinal.py" "$FR/out" ) \
    > "$FR/log.txt" 2>&1
r=$?; echo "fig5 rc=$r" | tee "$FR/steps.log"; tail -25 "$FR/log.txt"
exit $r
