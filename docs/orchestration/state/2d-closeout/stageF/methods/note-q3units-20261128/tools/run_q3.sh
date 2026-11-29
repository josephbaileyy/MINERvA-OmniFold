#!/usr/bin/env bash
# note-q3units-20261128: one arm of the four figures that print q3, each by its installed recipe, from committed dumps.
#   bash run_q3.sh <worktree W> <scratch dir FR, must not exist>
#   control_plots         tune-v1-legends-20261126 README (Regeneration): palette_run.py over make_control_plots.py
#                         --from-arrays family1b/dumps/control_plots_ext_arrays.npz --extended-display --print-style;
#                         then strip_stamp.py
#   q3_excess_projection  the same README: compose_q3_steps.py over q3_excess_projection.py --from-arrays
#                         family5/dumps/q3_arrays.npz --print-style (LAYOUT_PALETTE=1, fakeroot5); then strip_stamp.py
#   control_corner        note-figstyle-20261113 family 1 (make_figures.sh:327-329): plot_control_corner.py --from-arrays
#                         family1/dumps/control_corner_arrays.npz --print-style; then strip_stamp.py (note-figround-20261121)
#   migration_resolution  the same family 1 line: make_control_plots.py --from-arrays family1/dumps/control_plots_arrays.npz
#                         --print-style (no stamp)
set -u
W=$1; FR=$2
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; P=$M/note-figstyle-20261117/tools
IN=$M/note-figstyle-20261113/runs; FK=$M/note-figstyle-20261113/tools; STRIP=$M/note-figround-20261121/tools/strip_stamp.py
MPL=$HOME/cov2d-work/figenv/mpl3108/bin/python3; PE=$HOME/cov2d-work/figenv/pdfedit/bin/python
export SOURCE_DATE_EPOCH=0 MPLCONFIGDIR="$FR/mpl" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p "$FR"/{home,mpl,cap,control,q3,corner,migr,stripped}
note() { echo "$*" | tee -a "$FR/steps.log"; }
note "# q3 arm ($(date -u +%FT%TZ)): W=$(git -C "$W" rev-parse HEAD) dirty=$(git -C "$W" status --porcelain | wc -l | tr -d ' ')"
shasum -a 256 "$W/nd-unfolding/make_control_plots.py" "$W/nd-unfolding/plot_control_corner.py" \
  "$W/nd-unfolding/q3_excess_projection.py" "$M/note-stepedges-20261121/tools/compose_q3_steps.py" > "$FR/producers.sha256"
rc_all=0
( cd "$FR" && HOME="$FR/home" PYTHONPATH="$FK/fakeroot" "$MPL" "$P/capture_palette.py" "$FR/cap/control" \
    "$P/palette_run.py" "$W/nd-unfolding/make_control_plots.py" \
    --from-arrays "$IN/family1b/dumps/control_plots_ext_arrays.npz" --extended-display --outdir "$FR/control" --print-style ) \
    > "$FR/control.log" 2>&1
r=$?; note "control_plots rc=$r"; [ $r = 0 ] || rc_all=1
( cd "$FR" && HOME="$FR/home" LAYOUT_PALETTE=1 PYTHONPATH="$FK/fakeroot5" "$MPL" "$P/capture_palette.py" "$FR/cap/q3" \
    "$M/note-stepedges-20261121/tools/compose_q3_steps.py" "$W/nd-unfolding/q3_excess_projection.py" \
    --from-arrays "$IN/family5/dumps/q3_arrays.npz" --out "$FR/q3/q3_excess_projection.png" --print-style ) > "$FR/q3.log" 2>&1
r=$?; note "q3_excess_projection rc=$r"; [ $r = 0 ] || rc_all=1
( cd "$FR" && HOME="$FR/home" PYTHONPATH="$FK/fakeroot" "$MPL" "$P/capture_palette.py" "$FR/cap/corner" \
    "$W/nd-unfolding/plot_control_corner.py" --from-arrays "$IN/family1/dumps/control_corner_arrays.npz" \
    --outdir "$FR/corner" --print-style ) > "$FR/corner.log" 2>&1
r=$?; note "control_corner rc=$r"; [ $r = 0 ] || rc_all=1
( cd "$FR" && HOME="$FR/home" PYTHONPATH="$FK/fakeroot" "$MPL" "$P/capture_palette.py" "$FR/cap/migr" \
    "$W/nd-unfolding/make_control_plots.py" --from-arrays "$IN/family1/dumps/control_plots_arrays.npz" \
    --outdir "$FR/migr" --print-style ) > "$FR/migr.log" 2>&1
r=$?; note "migration_resolution rc=$r"; [ $r = 0 ] || rc_all=1
for item in control/control_plots q3/q3_excess_projection corner/control_corner; do
  n=${item##*/}
  "$PE" -I "$STRIP" "$FR/$item.pdf" "$FR/stripped/$n.pdf" "$FR/stripped/$n.json" >> "$FR/strip.log" 2>&1
  r=$?; note "strip $n rc=$r"; [ $r = 0 ] || rc_all=1
done
cp "$FR/migr/migration_resolution.pdf" "$FR/stripped/migration_resolution.pdf"
note "# done rc_all=$rc_all"
exit $rc_all
