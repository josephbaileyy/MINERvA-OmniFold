#!/bin/bash
# Q11a (README.md): Figs. runperiod-steps and q3-excess-projection with panel letters and every capital >= 2.0 mm at the
# PRD width. Local, 0 node-h, no remote host contacted.
#   bash tools/run.sh <worktree>
# Arm 0 is each figure's installed recipe as committed; arm 1 is the same recipe with this record's drawing changes. Arm 1
# runs twice and must be byte-equal. Checks: arm 0 renders pixel-identical to the installed file (300 dpi); arm 1's
# values and drawn arrays equal arm 0's (Fig. runperiod-steps: one summation-order float against the committed record,
# printed, not hidden); capitals at the PRD width (tools/measure_caps.py of note-fig910-20261211); no two text spans of
# the delivered PDFs intersect. Everything goes to runs/CHECKS.txt; arm 1's files go to figs/ and fig5_values.json.
# Exit 0 only if every check holds.
set -u
W=${1:?usage: run.sh <worktree>}
W=$(cd "$W" && pwd)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods
N=$M/note-q11a-panels-20261212
FIGPY=/home/agent/note-exec-tools/figvenv/bin/python    # python 3.11, matplotlib 3.10.8, numpy 2.4.6, pikepdf
MEASPY=/home/agent/t/rtvenv/bin/python                  # PyMuPDF and fontTools
CAPS=$M/note-fig910-20261211/tools                      # measure_caps.py, measure_fig_text.py (rewrite-helper's method)
OLD5=$M/note-fig5-rfinal-20261128                       # Fig. runperiod-steps' installed record
P=$M/note-figstyle-20261117/tools; IN=$M/note-figstyle-20261113/runs; FK=$M/note-figstyle-20261113/tools
STEPS=$M/note-stepedges-20261121/tools/compose_q3_steps.py; STRIP=$M/note-figround-20261121/tools/strip_stamp.py
FIGS=$W/docs/analysis-note/figures
WAS3=$OLD5/figs/runperiod_steps.pdf                     # the files installed before Q11a, as their records hold them
WAS6=$M/note-figlabels-20261129/figs/q3_excess_projection.pdf
R=$N/runs; F=$N/figs
mkdir -p "$R" "$F"; CK=$R/CHECKS.txt
TMPH=$(mktemp -d); trap 'rm -rf "${TMPH:?}"' EXIT
sha() { sha256sum "$1" | cut -c1-64; }
ok=1
check() { if [ "$1" = "$2" ]; then echo "  OK   $3"; else echo "  FAIL $3: $1 != $2"; ok=0; fi; }
ENV=(env -i PATH=/usr/bin:/bin SOURCE_DATE_EPOCH=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
     MKL_NUM_THREADS=1)
pix() {   # pixel identity of two PDFs' first pages at 300 dpi (PPM has no metadata)
  pdftoppm -r 300 -f 1 -l 1 "$1" "$TMPH/pa" && pdftoppm -r 300 -f 1 -l 1 "$2" "$TMPH/pb" \
    && cmp -s "$TMPH"/pa*.ppm "$TMPH"/pb*.ppm && echo identical || echo differ
  rm -f "$TMPH"/pa*.ppm "$TMPH"/pb*.ppm
}
fig3() {  # fig3 <producer> <out dir>
  mkdir -p "$2" "$TMPH/h3"
  ( cd "$W" && "${ENV[@]}" HOME="$TMPH/h3" MPLCONFIGDIR="$TMPH/h3/mpl" "$FIGPY" -I -B "$1" "$2" ) > "$2.log" 2>&1
}
fig6() {  # fig6 <out dir> [compose_q3_panels.py]
  local O=$1; shift
  mkdir -p "$O"/{home,mpl,cap,q3,stripped}
  ( cd "$O" && "${ENV[@]}" HOME="$O/home" MPLCONFIGDIR="$O/mpl" LAYOUT_PALETTE=1 PYTHONPATH="$FK/fakeroot5" \
      Q3STEPS_JSON="$O/q3steps.json" Q3PANELS_LOG="$O/panels.log" "$FIGPY" "$P/capture_palette.py" "$O/cap/q3" "$@" \
      "$STEPS" "$W/nd-unfolding/q3_excess_projection.py" --from-arrays "$IN/family5/dumps/q3_arrays.npz" \
      --out "$O/q3/q3_excess_projection.png" --print-style ) > "$O.log" 2>&1 \
    && "$FIGPY" -I "$STRIP" "$O/q3/q3_excess_projection.pdf" "$O/stripped/q3_excess_projection.pdf" \
       "$O/stripped/q3.json" > "$O/strip.log" 2>&1
}
{
echo "# run.sh ($(date -u +%Y-%m-%dT%H:%M:%SZ)); worktree HEAD $(git -C "$W" rev-parse HEAD)"
echo "env figure: $("$FIGPY" -c 'import sys,matplotlib,numpy;print("python",sys.version.split()[0],"matplotlib",matplotlib.__version__,"numpy",numpy.__version__)')"
echo "env measure: $("$MEASPY" -c 'import sys,pymupdf,fontTools;print("python",sys.version.split()[0],"pymupdf",pymupdf.__version__,"fontTools",fontTools.version)')"
echo "poppler: $(pdftoppm -v 2>&1 | head -1)"
for t in derive_fig3_col.py make_fig3_col.py compose_q3_panels.py checks_q11a.py collision_check.py run.sh; do
  echo "tools/$t sha256 $(sha "$N/tools/$t")"; done
for t in "$CAPS/measure_caps.py" "$CAPS/measure_fig_text.py" "$OLD5/tools/make_fig5_rfinal.py" "$STEPS" "$STRIP" \
         "$P/capture_palette.py" "$W/nd-unfolding/q3_excess_projection.py" "$IN/family5/dumps/q3_arrays.npz"; do
  echo "${t#$W/} sha256 $(sha "$t")"; done

echo "== Fig. runperiod-steps (runperiod_steps.pdf; PRD column, 3.4 in)"
"$FIGPY" -I "$N/tools/derive_fig3_col.py" "$OLD5/tools/make_fig5_rfinal.py" "$TMPH/make_fig3_col.py" | sed 's/^/   | /'
check "$(sha "$TMPH/make_fig3_col.py")" "$(sha "$N/tools/make_fig3_col.py")" \
  "tools/make_fig3_col.py is derive_fig3_col.py's output from the committed make_fig5_rfinal.py"
fig3 "$OLD5/tools/make_fig5_rfinal.py" "$TMPH/f3a0" || { echo "  FAIL arm 0 rc"; ok=0; }
for k in 1 2; do fig3 "$N/tools/make_fig3_col.py" "$TMPH/f3a1r$k" || { echo "  FAIL arm 1 run $k rc"; ok=0; }; done
check "$(tail -1 "$TMPH/f3a0/checks.txt")" "CHECKS :: PASS" "arm 0's own checks (make_fig5_rfinal.py)"
check "$(tail -1 "$TMPH/f3a1r1/checks.txt")" "CHECKS :: PASS" "arm 1's own checks (make_fig3_col.py)"
for f in runperiod_steps.pdf fig5_values.json; do
  check "$(sha "$TMPH/f3a1r1/$f")" "$(sha "$TMPH/f3a1r2/$f")" "arm 1 $f byte-equal across two runs"; done
check "$(pix "$TMPH/f3a0/runperiod_steps.pdf" "$WAS3")" identical \
  "arm 0 renders pixel-identical to the previously installed runperiod_steps.pdf (${WAS3#$M/}, $(sha "$WAS3" | cut -c1-8))"
"$FIGPY" -I "$N/tools/checks_q11a.py" values "$OLD5/fig5_values.json" "$TMPH/f3a0/fig5_values.json" \
  "$TMPH/f3a1r1/fig5_values.json" || ok=0
"$MEASPY" -I "$N/tools/checks_q11a.py" pdftext "$TMPH/f3a1r1/runperiod_steps.pdf" || ok=0
echo "   capitals at 3.4 in (tools/measure_caps.py):"
"$MEASPY" -I "$CAPS/measure_caps.py" "$CAPS/measure_fig_text.py" "$TMPH/f3a1r1/runperiod_steps.pdf" 3.4 2.0 \
  | sed 's/^/   | /'; [ "${PIPESTATUS[0]}" = 0 ] || { echo "  FAIL capitals at 3.4 in"; ok=0; }

echo "== Fig. q3-excess-projection (q3_excess_projection.pdf; full width, 6.5 in note, 7.0 in PRD)"
fig6 "$TMPH/f6a0" || { echo "  FAIL arm 0 rc"; ok=0; }
for k in 1 2; do fig6 "$TMPH/f6a1r$k" "$N/tools/compose_q3_panels.py" || { echo "  FAIL arm 1 run $k rc"; ok=0; }; done
sed 's/^/   | strip arm 0: /' "$TMPH/f6a0/strip.log"; sed 's/^/   | strip arm 1: /' "$TMPH/f6a1r1/strip.log"
tail -3 "$TMPH/f6a1r1/panels.log" | sed 's/^/   | compose_q3_panels.py: /'
check "$(tail -1 "$TMPH/f6a1r1/panels.log")" "texts: $(sed -n 's/^texts: \([0-9]*\);.*/\1/p' "$TMPH/f6a1r1/panels.log"); outside 0; overlaps 0" \
  "arm 1 layer: no text outside the canvas, no two texts overlapping"
check "$(sha "$TMPH/f6a1r1/stripped/q3_excess_projection.pdf")" "$(sha "$TMPH/f6a1r2/stripped/q3_excess_projection.pdf")" \
  "arm 1 q3_excess_projection.pdf byte-equal across two runs"
check "$(pix "$TMPH/f6a0/stripped/q3_excess_projection.pdf" "$WAS6")" identical \
  "arm 0 renders pixel-identical to the previously installed q3_excess_projection.pdf (${WAS6#$M/}, $(sha "$WAS6" | cut -c1-8))"
check "$(sha "$TMPH/f6a0/q3steps.json")" "$(sha "$TMPH/f6a1r1/q3steps.json")" "compose_q3_steps.py's step record equal in both arms"
"$FIGPY" -I "$N/tools/checks_q11a.py" capture "$TMPH/f6a0/cap/q3" "$TMPH/f6a1r1/cap/q3" || ok=0
echo "   arm 0 (the previously installed figure), same span check:"
"$MEASPY" -I "$N/tools/checks_q11a.py" pdftext "$TMPH/f6a0/stripped/q3_excess_projection.pdf" \
  "4D purity-subtracted /|MINERvA Tune v1 prior" || ok=0
echo "   arm 1:"
"$MEASPY" -I "$N/tools/checks_q11a.py" pdftext "$TMPH/f6a1r1/stripped/q3_excess_projection.pdf" \
  "4D purity-subtracted /|MINERvA Tune v1 prior" || ok=0
for w in 6.5 7.0; do
  echo "   capitals at $w in (tools/measure_caps.py):"
  "$MEASPY" -I "$CAPS/measure_caps.py" "$CAPS/measure_fig_text.py" "$TMPH/f6a1r1/stripped/q3_excess_projection.pdf" $w 2.0 \
    | sed 's/^/   | /'; [ "${PIPESTATUS[0]}" = 0 ] || { echo "  FAIL capitals at $w in"; ok=0; }
done

cp "$TMPH/f3a1r1/runperiod_steps.pdf" "$TMPH/f6a1r1/stripped/q3_excess_projection.pdf" "$F/"
cp "$TMPH/f3a1r1/fig5_values.json" "$N/fig5_values.json"
cp "$TMPH/f3a1r1/checks.txt" "$R/fig3_checks.txt"
cp "$TMPH/f6a1r1/panels.log" "$R/fig6_panels.txt"   # .log is ignored by git
(cd "$F" && sha256sum q3_excess_projection.pdf runperiod_steps.pdf > SHA256SUMS)
echo "figs/runperiod_steps.pdf $(sha "$F/runperiod_steps.pdf")"
echo "figs/q3_excess_projection.pdf $(sha "$F/q3_excess_projection.pdf")"
echo "fig5_values.json $(sha "$N/fig5_values.json")"
for f in runperiod_steps.pdf q3_excess_projection.pdf; do   # informational until make_figures.sh installs them
  [ "$(sha "$FIGS/$f")" = "$(sha "$F/$f")" ] && echo "docs/analysis-note/figures/$f is this record's" \
    || echo "docs/analysis-note/figures/$f is not this record's (yet)"; done
[ $ok = 1 ] && echo "RUN :: PASS" || echo "RUN :: FAIL"
} 2>&1 | sed "s#$TMPH#<tmp>#g; s#$W/##g" | tee "$CK"
grep -q '^RUN :: PASS$' "$CK"
