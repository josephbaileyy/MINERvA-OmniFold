#!/usr/bin/env bash
# MEFHC_5iter_xsec_paper_pt_slices.pdf: one arm of its installed recipe after the readability pass (#1448, 3955936fd:
# Fig. 15 four columns), then the stamp strip.
#   bash run_ptslices.sh <worktree W> <xsec.root> <scratch dir FR, must not exist>
# This is the readability pass's own render of the installed file (readability-packet-20261127/batchB-log.txt
# 294ae1f1, lines 6672-6685; BATCH-B-REPORT.md 1d2ccfc1, "Unit 20 resumed": regenA4_run.sh's slices flags with
# --pt-ncols 4 in place of --pt-ncols 3; PYTHONPATH = note-figpass-20261119/tools; SOURCE_DATE_EPOCH=0; python -u -B;
# then strip_stamp.py). Since 3955936fd, compose_slices_markers.py (blob 46aefd6d) centres the four-column grid's
# legend across its two empty slots. The ancillary inputs are ~/cov2d-work/figfetch/anc (the A4 pins), as regenA4.
# Arm 0: W = origin/main as merged (b9d49379), whose PRINT_FONT has no pdf.fonttype; it must reproduce the installed
# 9f1004b7 with the date masked. Arm 1: W = this branch, PRINT_FONT with "pdf.fonttype": 42.
set -u
W=$1; X=$2; FR=$3
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; T=$M/note-figstyle-20261117/tools
V=$HOME/cov2d-work/figenv/rootmpl3108; PY=$V/bin/python3; PE=$HOME/cov2d-work/figenv/pdfedit/bin/python
A=$HOME/cov2d-work/figfetch/anc
export SOURCE_DATE_EPOCH=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p "$FR"/{sl/out,sl/strip,cap,mplcfg}
note() { echo "$*" | tee -a "$FR/steps.log"; }
note "# ptslices ($(date -u +%FT%TZ)): W=$(git -C "$W" rev-parse HEAD) X=$X"
shasum -a 256 "$M/note-figpass-20261119/tools/compose_slices_markers.py" "$W/2d-unfolding/restyle_2026_10.py" "$X" \
  > "$FR/inputs.sha256"
( cd "$FR/sl" && MPLCONFIGDIR="$FR/mplcfg" PYTHONPATH="$M/note-figpass-20261119/tools" "$PY" -u -B \
    "$T/capture_palette.py" "$FR/cap/sl" "$T/remap_anc.py" "$A" \
    "$M/note-figpass-20261119/tools/compose_slices_markers.py" --pt-ncols 4 --logx --font-floor 7 --pz-top-hundredths 30 \
    --pub-size-percent 100 --pub-edge-hundredths 40 "$X" "$A" "$FR/sl/out" ) > "$FR/sl/log.txt" 2>&1
r=$?; note "slices markers rc=$r"; [ $r = 0 ] || exit $r
f=MEFHC_5iter_xsec_paper_pt_slices
"$PE" -I "$M/note-figround-20261121/tools/strip_stamp.py" "$FR/sl/out/$f.pdf" "$FR/sl/strip/$f.pdf" "$FR/sl/strip/$f.json" \
  > "$FR/sl/strip.log" 2>&1
r=$?; note "strip $f rc=$r"
exit $r
