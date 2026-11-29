#!/usr/bin/env bash
# note-fig2bars-20261129: Fig. 2 (MEFHC_5iter_xsec_proj_pt, _proj_pz), arm 0 (the installed recipe) or arm 1 (with the
# V(2D) bars). Laptop, figenv; 0 node-h.
#   bash run_fig2.sh <producer worktree W> <0|1> <xsec.root (E)> <scratch dir FR, must not exist>
# Arm 0 is regenA4_run.sh's fig2 step exactly (as note-figfonts-20261128 arm 1 ran it, which installed 711e2e43 and
# 44c6ee4e): capture_palette.py over remap_anc.py over note-figround3-20261121's compose_fig2_r3.py. Arm 1 runs this
# record's compose_fig2_r4.py in compose_fig2_r3.py's place; compose_fig2_r4.py runs compose_fig2_r3.py unchanged.
# Arm 1 also needs FIG2_R4_V2D (cov2d_Q_205.npz) and FIG2_R4_OLD (tier1 units/old er.root) in the environment.
set -u
W=$1; ARM=$2; X=$3; FR=$4
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
case "$ARM" in 0|1) ;; *) echo "REFUSE: arm must be 0 or 1"; exit 2;; esac
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; T=$M/note-figstyle-20261117/tools
V=$HOME/cov2d-work/figenv/rootmpl3108; PY=$V/bin/python3
A=$HOME/cov2d-work/figfetch/anc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
if [ "$ARM" = 0 ]; then C=$M/note-figround3-20261121/tools/compose_fig2_r3.py; else C=$M/note-fig2bars-20261129/tools/compose_fig2_r4.py; fi
mkdir -p "$FR"/{fig2/out,cap}
echo "# fig2 arm $ARM ($(date -u +%FT%TZ)): W=$(git -C "$W" rev-parse HEAD) X=$X C=$C" | tee "$FR/steps.log"
( cd "$FR/fig2" && FIG2_ROUND_JSON="$FR/fig2/r2.json" FIG2_R3_JSON="$FR/fig2/r3.json" FIG2_R4_JSON="$FR/fig2/r4.json" \
    "$PY" "$T/capture_palette.py" "$FR/cap/fig2" "$T/remap_anc.py" "$A" "$C" "$X" "$A" "$FR/fig2/out" ) > "$FR/fig2/log.txt" 2>&1
r=$?; echo "fig2 arm $ARM rc=$r" | tee -a "$FR/steps.log"
exit $r
