#!/bin/bash
# Q13 (README.md): Fig. modedecomp gains a ratio panel, the refined 3D result divided by GENIE and by GENIE + Valencia
# MEC, from the producer's own arrays. Local, 0 node-h, no remote host contacted.
#   bash tools/run.sh <worktree>
# Arm 0 is the installed recipe as committed (note-figlabels-20261129/tools/run_labels.sh :81-86: capture_palette.py
# over note-figpass-20261119/tools/compose_family4.py on the family4 pickles, then note-figround-20261121's
# strip_stamp.py); it must render pixel-identical (300 dpi) to the file installed before Q13. Arm 1 is
# tools/make_fig8_ratio.py --labels $LABELS, run twice: byte-equal. Checks: every plotted value against f_redraw3d.log,
# re-read by tools/checks_q13.py values; every text span, scripts included, at least 2.0 mm at 6.5 and 7.0 in
# (note-fig910-20261211's measure_caps.py); the caption carries the lower panel and, for labels B, the unit (checks_q13.py
# caption); no two text spans intersect (note-q12-fig2-20261212's checks_q12.py
# pdftext). Everything goes to runs/CHECKS.txt; arm 1's files go to figs/ (named as installed) and its data dump beside
# this file. Exit 0 only if every check holds.
set -u
LABELS=B    # director-note's pick, 2026-12-17 (README.md)
W=${1:?usage: run.sh <worktree>}
W=$(cd "$W" && pwd)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods
N=$M/note-q13-fig8-20261216
FIGPY=/home/agent/note-exec-tools/figvenv/bin/python    # python 3.11.2, matplotlib 3.10.8 (the pickles' version)
PDFPY=/home/agent/note-exec-tools/pdfedit/bin/python    # pikepdf 9.4.2, as strip_stamp.py's header requires (arm 0)
MEASPY=/home/agent/t/rtvenv/bin/python                  # PyMuPDF and fontTools
CAPS=$M/note-fig910-20261211/tools                      # measure_caps.py, measure_fig_text.py (rewrite-helper's method)
Q12=$M/note-q12-fig2-20261212/tools/checks_q12.py       # pdftext
P=$M/note-figstyle-20261117/tools                       # capture_palette.py (arm 0's wrapper, as installed)
OLD=$M/note-figpass-20261119/tools/compose_family4.py
STRIP=$M/note-figround-20261121/tools/strip_stamp.py
PK=$M/note-figstyle-20261113/runs/family4/pickles
LOG=$M/re1/run2/f/new/f_redraw3d.log
FIGS=$W/docs/analysis-note/figures
WAS=$M/note-figlabels-20261129/figs/mode_decomp_mec_eavail_central.pdf   # the file installed before Q13 (474e918b)
R=$N/runs; F=$N/figs
mkdir -p "$R" "$F"; CK=$R/CHECKS.txt
TMPH=$(mktemp -d); trap 'rm -rf "${TMPH:?}"' EXIT
sha() { sha256sum "$1" | cut -c1-64; }
ok=1
check() { if [ "$1" = "$2" ]; then echo "  OK   $3"; else echo "  FAIL $3: $1 != $2"; ok=0; fi; }
ENV=(env -i PATH=/usr/bin:/bin SOURCE_DATE_EPOCH=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
     MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1)
pix() {   # pixel identity of two PDFs' first pages at 300 dpi (PPM has no metadata)
  pdftoppm -r 300 -f 1 -l 1 "$1" "$TMPH/pa" && pdftoppm -r 300 -f 1 -l 1 "$2" "$TMPH/pb" \
    && cmp -s "$TMPH"/pa*.ppm "$TMPH"/pb*.ppm && echo identical || echo differ
  rm -f "$TMPH"/pa*.ppm "$TMPH"/pb*.ppm
}
arm0() {  # arm0 <out dir>
  mkdir -p "$1"/{o,cap,strip,home,mpl}
  ( cd "$1/o" && "${ENV[@]}" HOME="$1/home" MPLCONFIGDIR="$1/mpl" "$FIGPY" -I -B "$P/capture_palette.py" "$1/cap" \
      "$OLD" "$PK" "$1/o" ) > "$1.log" 2>&1 || return 1
  "${ENV[@]}" "$PDFPY" -I -B "$STRIP" "$1/o/mode_decomp_mec_eavail_central.pdf" \
      "$1/strip/mode_decomp_mec_eavail_central.pdf" "$1/strip/strip.json" >> "$1.log" 2>&1
}
arm1() {  # arm1 <out dir>
  mkdir -p "$1"/{o,home,mpl}
  ( cd "$1/o" && "${ENV[@]}" HOME="$1/home" MPLCONFIGDIR="$1/mpl" "$FIGPY" -I -B "$N/tools/make_fig8_ratio.py" \
      --repo "$W" --outdir "$1/o" --labels "$LABELS" ) > "$1.log" 2>&1
}
{
echo "# run.sh ($(date -u +%Y-%m-%dT%H:%M:%SZ)); worktree HEAD $(git -C "$W" rev-parse HEAD); labels $LABELS"
echo "env figure: $("$FIGPY" -c 'import sys,matplotlib,numpy;print("python",sys.version.split()[0],"matplotlib",matplotlib.__version__,"numpy",numpy.__version__)')"
echo "env pdfedit: $("$PDFPY" -c 'import sys,pikepdf;print("python",sys.version.split()[0],"pikepdf",pikepdf.__version__)')"
echo "env measure: $("$MEASPY" -c 'import sys,pymupdf,fontTools;print("python",sys.version.split()[0],"pymupdf",pymupdf.__version__,"fontTools",fontTools.version)')"
echo "poppler: $(pdftoppm -v 2>&1 | head -1)"
for t in make_fig8_ratio.py checks_q13.py run.sh; do echo "tools/$t sha256 $(sha "$N/tools/$t")"; done
for t in "$OLD" "$P/capture_palette.py" "$STRIP" "$CAPS/measure_caps.py" "$CAPS/measure_fig_text.py" "$Q12" "$LOG" "$WAS"; do
  echo "${t#$W/} sha256 $(sha "$t")"; done
for t in "$PK"/*; do echo "${t#$W/} sha256 $(sha "$t")"; done

echo "== arm 0: the installed recipe"
arm0 "$TMPH/a0"; check "$?" 0 "arm 0 ran (log: $(tail -1 "$TMPH/a0.log"))"
check "$(pix "$TMPH/a0/strip/mode_decomp_mec_eavail_central.pdf" "$WAS")" identical \
  "arm 0 renders pixel-identical (300 dpi) to the installed file ($(sha "$WAS" | cut -c1-8))"

echo "== arm 1: tools/make_fig8_ratio.py --labels $LABELS, twice"
arm1 "$TMPH/r1"; check "$?" 0 "arm 1 run 1 ($(tail -1 "$TMPH/r1.log"))"
arm1 "$TMPH/r2"; check "$?" 0 "arm 1 run 2"
for f in fig8_ratio.pdf fig8_ratio_data.json; do
  check "$(sha "$TMPH/r1/o/$f")" "$(sha "$TMPH/r2/o/$f")" "arm 1 $f byte-equal across the two runs"; done

echo "== values (tools/checks_q13.py values: the log re-read by separate code)"
"$MEASPY" -I "$N/tools/checks_q13.py" values "$W" "$TMPH/r1/o/fig8_ratio_data.json" || ok=0
echo "== caption (tools/checks_q13.py caption: the Fig. 8 caption carries the lower panel and the axis unit)"
"$MEASPY" -I "$N/tools/checks_q13.py" caption "$W" "$TMPH/r1/o/fig8_ratio_data.json" | tee "$TMPH/cap.out"
grep -q '^CAPTION :: PASS$' "$TMPH/cap.out" || ok=0
echo "== text spans of the delivered PDF"
"$MEASPY" -I "$Q12" pdftext "$TMPH/r1/o/fig8_ratio.pdf" || ok=0
for w in 6.5 7.0; do
  echo "   fig8_ratio: capitals at $w in (measure_caps.py):"
  out=$("$MEASPY" -I "$CAPS/measure_caps.py" "$CAPS/measure_fig_text.py" "$TMPH/r1/o/fig8_ratio.pdf" $w 2.0); rc=$?
  printf '%s\n' "$out" | sed 's/^/   | /'
  [ "$rc" = 0 ] || { echo "  FAIL fig8_ratio capitals at $w in"; ok=0; }
  # every span counted, scripts included (the Q11 rule; director-note 2026-12-12): "min any" >= 2.0 mm, fail closed
  any=$(printf '%s\n' "$out" | awk '$1=="min" && $2=="any" {print $3}')
  if [ -n "$any" ] && awk -v a="$any" 'BEGIN{exit !(a+0 >= 2.0)}'; then echo "  OK   fig8_ratio every span >= 2.0 mm at $w in ($any mm)"
  else echo "  FAIL fig8_ratio a span under 2.0 mm at $w in (min any '${any:-missing}')"; ok=0; fi
done

cp "$TMPH/r1/o/fig8_ratio.pdf" "$F/mode_decomp_mec_eavail_central.pdf"
cp "$TMPH/r1/o/fig8_ratio_data.json" "$N/"
(cd "$F" && sha256sum mode_decomp_mec_eavail_central.pdf > SHA256SUMS)
echo "figs/mode_decomp_mec_eavail_central.pdf $(sha "$F/mode_decomp_mec_eavail_central.pdf")"
echo "fig8_ratio_data.json $(sha "$N/fig8_ratio_data.json")"
f=mode_decomp_mec_eavail_central.pdf   # informational until make_figures.sh installs
[ -f "$FIGS/$f" ] && [ "$(sha "$FIGS/$f")" = "$(sha "$F/$f")" ] && echo "docs/analysis-note/figures/$f is this record's" \
  || echo "docs/analysis-note/figures/$f is not this record's (yet)"
[ $ok = 1 ] && echo "RUN :: PASS" || echo "RUN :: FAIL"
} 2>&1 | sed "s#$TMPH#<tmp>#g; s#$W/##g" | tee "$CK"
grep -q '^RUN :: PASS$' "$CK"
