#!/bin/bash
# Q12 (README.md): Fig. bkg-residual-note shows the final estimator's nominal closure as two heatmaps, and the joint-cell
# strip moves to an appendix figure with three arms. Local, 0 node-h, no remote host contacted.
#   bash tools/run.sh <worktree>
# Arm 0 is the installed recipe as committed (note-figlabels-20261129/tools/run_labels.sh :103-106: capture_palette.py
# over note-figredraw-20261123/tools/fig_m3_background.py --variant P); it must render pixel-identical (300 dpi) to the
# file installed before Q12. Arm 1 is tools/make_fig2_final.py, run twice: byte-equal. Checks: every drawn value equals
# its receipt, re-read by tools/checks_q12.py values; capitals at 6.5 and 7.0 in (tools/measure_caps.py of
# note-fig910-20261211); no two text spans of either delivered PDF intersect. Everything goes to runs/CHECKS.txt; arm 1's
# files go to figs/ (named as installed) and its data dumps beside this file. Exit 0 only if every check holds.
set -u
W=${1:?usage: run.sh <worktree>}
W=$(cd "$W" && pwd)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods
N=$M/note-q12-fig2-20261212
FIGPY=/home/agent/note-exec-tools/figvenv/bin/python    # python 3.11, matplotlib 3.10.8, numpy 2.4.6, scipy (import only)
MEASPY=/home/agent/t/rtvenv/bin/python                  # PyMuPDF and fontTools
CAPS=$M/note-fig910-20261211/tools                      # measure_caps.py, measure_fig_text.py (rewrite-helper's method)
P=$M/note-figstyle-20261117/tools                       # capture_palette.py (arm 0's wrapper, as installed)
OLD=$M/note-figredraw-20261123/tools/fig_m3_background.py
FIGS=$W/docs/analysis-note/figures
WAS=$M/note-figlabels-20261129/figs/paper_fig_bkg_residual.pdf   # the file installed before Q12, as its record holds it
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
arm0() {  # arm0 <out dir>
  mkdir -p "$1"/{o,cap,home,mpl}
  ( cd "$1/o" && "${ENV[@]}" HOME="$1/home" MPLCONFIGDIR="$1/mpl" LAYOUT_PALETTE=1 "$FIGPY" -I -B "$P/capture_palette.py" \
      "$1/cap" "$OLD" --variant P --repo "$W" --outdir "$1/o" ) > "$1.log" 2>&1
}
arm1() {  # arm1 <out dir>
  mkdir -p "$1"/{o,home,mpl}
  ( cd "$1/o" && "${ENV[@]}" HOME="$1/home" MPLCONFIGDIR="$1/mpl" "$FIGPY" -I -B "$N/tools/make_fig2_final.py" \
      --repo "$W" --outdir "$1/o" ) > "$1.log" 2>&1
}
{
echo "# run.sh ($(date -u +%Y-%m-%dT%H:%M:%SZ)); worktree HEAD $(git -C "$W" rev-parse HEAD)"
echo "env figure: $("$FIGPY" -c 'import sys,matplotlib,numpy,scipy;print("python",sys.version.split()[0],"matplotlib",matplotlib.__version__,"numpy",numpy.__version__,"scipy",scipy.__version__)')"
echo "env measure: $("$MEASPY" -c 'import sys,pymupdf,fontTools;print("python",sys.version.split()[0],"pymupdf",pymupdf.__version__,"fontTools",fontTools.version)')"
echo "poppler: $(pdftoppm -v 2>&1 | head -1)"
for t in make_fig2_final.py checks_q12.py run.sh; do echo "tools/$t sha256 $(sha "$N/tools/$t")"; done
for t in "$OLD" "${OLD%/*}/m3_common.py" "${OLD%/*}/jgrid.py" "$P/capture_palette.py" "$CAPS/measure_caps.py" \
         "$CAPS/measure_fig_text.py" "$WAS"; do echo "${t#$W/} sha256 $(sha "$t")"; done
for t in s5c/d1/d1_summary.json s5n/stage1/dev_receipt.json s5e/cand/assess_receipt.json s5c/contract.json; do
  echo "docs/orchestration/state/$t sha256 $(sha "$W/docs/orchestration/state/$t")"; done

echo "== arm 0: the installed recipe"
arm0 "$TMPH/a0"; check "$?" 0 "arm 0 ran (log: $(tail -1 "$TMPH/a0.log"))"
check "$(pix "$TMPH/a0/o/m3_fig1_background.pdf" "$WAS")" identical \
  "arm 0 renders pixel-identical (300 dpi) to the installed file ($(sha "$WAS" | cut -c1-8))"

echo "== arm 1: tools/make_fig2_final.py, twice"
arm1 "$TMPH/r1"; check "$?" 0 "arm 1 run 1 ($(tail -1 "$TMPH/r1.log"))"
arm1 "$TMPH/r2"; check "$?" 0 "arm 1 run 2"
grep -q "^panel letters: (a) .*; (b) " "$TMPH/r1.log" && echo "  OK   Fig. 2 $(grep "^panel letters:" "$TMPH/r1.log")" \
  || { echo "  FAIL Fig. 2 panel letters (make_fig2_final.py letters() refused or did not run)"; ok=0; }
for f in fig2_heatmaps.pdf fig2_cells.pdf fig2_heatmaps_data.json fig2_cells_data.json fig2_numbers.json; do
  check "$(sha "$TMPH/r1/o/$f")" "$(sha "$TMPH/r2/o/$f")" "arm 1 $f byte-equal across the two runs"; done

echo "== values (tools/checks_q12.py values: the receipts re-read by separate code)"
"$MEASPY" -I "$N/tools/checks_q12.py" values "$W" "$TMPH/r1/o/fig2_heatmaps_data.json" "$TMPH/r1/o/fig2_cells_data.json" \
  || ok=0
echo "== text spans of the delivered PDFs"
for f in fig2_heatmaps fig2_cells; do "$MEASPY" -I "$N/tools/checks_q12.py" pdftext "$TMPH/r1/o/$f.pdf" || ok=0; done
for f in fig2_heatmaps fig2_cells; do for w in 6.5 7.0; do
  echo "   $f: capitals at $w in (tools/measure_caps.py):"
  out=$("$MEASPY" -I "$CAPS/measure_caps.py" "$CAPS/measure_fig_text.py" "$TMPH/r1/o/$f.pdf" $w 2.0); rc=$?
  printf '%s\n' "$out" | sed 's/^/   | /'
  [ "$rc" = 0 ] || { echo "  FAIL $f capitals at $w in"; ok=0; }
  # every span counted, scripts included (the Q11 rule; director-note 2026-12-12): "min any" >= 2.0 mm, fail closed
  any=$(printf '%s\n' "$out" | awk '$1=="min" && $2=="any" {print $3}')
  if [ -n "$any" ] && awk -v a="$any" 'BEGIN{exit !(a+0 >= 2.0)}'; then echo "  OK   $f every span >= 2.0 mm at $w in ($any mm)"
  else echo "  FAIL $f a span under 2.0 mm at $w in (min any '${any:-missing}')"; ok=0; fi
done; done

cp "$TMPH/r1/o/fig2_heatmaps.pdf" "$F/paper_fig_bkg_residual.pdf"
cp "$TMPH/r1/o/fig2_cells.pdf" "$F/paper_fig_bkg_residual_cells.pdf"
cp "$TMPH/r1/o/fig2_heatmaps_data.json" "$TMPH/r1/o/fig2_cells_data.json" "$TMPH/r1/o/fig2_numbers.json" "$N/"
(cd "$F" && sha256sum paper_fig_bkg_residual.pdf paper_fig_bkg_residual_cells.pdf > SHA256SUMS)
for f in paper_fig_bkg_residual.pdf paper_fig_bkg_residual_cells.pdf; do echo "figs/$f $(sha "$F/$f")"; done
for f in fig2_heatmaps_data.json fig2_cells_data.json fig2_numbers.json; do echo "$f $(sha "$N/$f")"; done
echo "fig2_numbers.json: $(cat "$N/fig2_numbers.json" | tr -d '\n ')"
for f in paper_fig_bkg_residual.pdf paper_fig_bkg_residual_cells.pdf; do   # informational until make_figures.sh installs
  [ -f "$FIGS/$f" ] && [ "$(sha "$FIGS/$f")" = "$(sha "$F/$f")" ] && echo "docs/analysis-note/figures/$f is this record's" \
    || echo "docs/analysis-note/figures/$f is not this record's (yet)"; done
[ $ok = 1 ] && echo "RUN :: PASS" || echo "RUN :: FAIL"
} 2>&1 | sed "s#$TMPH#<tmp>#g; s#$W/##g" | tee "$CK"
grep -q '^RUN :: PASS$' "$CK"
