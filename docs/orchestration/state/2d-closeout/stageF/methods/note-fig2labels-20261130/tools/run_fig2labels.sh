#!/usr/bin/env bash
# note-fig2labels-20261130: Fig. 2 (MEFHC_5iter_xsec_proj_pt, _proj_pz, _proj_legend), arm 0 (the installed recipe) or
# arm 1 (the labels without "published"). Laptop, figenv; 0 node-h.
#   bash run_fig2labels.sh <producer worktree W> <0|1> <xsec.root (E)> <scratch dir FR, must not exist>
# Arm 0 is note-fig2bars-20261129/tools/run_fig2.sh's arm 1 exactly (it installed 8f3c7445, bc2a3230 and 81b874b6):
# capture_palette.py over remap_anc.py over compose_fig2_r4.py. Arm 1 runs this record's compose_fig2_r5.py in r4's
# place; compose_fig2_r5.py runs compose_fig2_r4.py unchanged (its sha256 checked).
set -u
W=$1; ARM=$2; X=$3; FR=$4
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
case "$ARM" in 0|1) ;; *) echo "REFUSE: arm must be 0 or 1"; exit 2;; esac
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; T=$M/note-figstyle-20261117/tools
V=$HOME/cov2d-work/figenv/rootmpl3108; PY=$V/bin/python3
A=$HOME/cov2d-work/figfetch/anc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
if [ "$ARM" = 0 ]; then C=$M/note-fig2bars-20261129/tools/compose_fig2_r4.py; else C=$M/note-fig2labels-20261130/tools/compose_fig2_r5.py; fi
mkdir -p "$FR"/{fig2/out,cap}
echo "# fig2labels arm $ARM ($(date -u +%FT%TZ)): W=$(git -C "$W" rev-parse HEAD) X=$X C=$C" | tee "$FR/steps.log"
( cd "$FR/fig2" && FIG2_ROUND_JSON="$FR/fig2/r2.json" FIG2_R3_JSON="$FR/fig2/r3.json" FIG2_R4_JSON="$FR/fig2/r4.json" \
    FIG2_R5_JSON="$FR/fig2/r5.json" \
    "$PY" "$T/capture_palette.py" "$FR/cap/fig2" "$T/remap_anc.py" "$A" "$C" "$X" "$A" "$FR/fig2/out" ) > "$FR/fig2/log.txt" 2>&1
r=$?; echo "fig2labels arm $ARM rc=$r" | tee -a "$FR/steps.log"
exit $r
