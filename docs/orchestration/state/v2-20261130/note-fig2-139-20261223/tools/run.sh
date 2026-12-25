#!/bin/bash
# Fig. 2 at 139.57 MeV: draw it twice, check it, write runs/CHECKS.txt and figs/. Local, no remote host.   bash tools/run.sh <checkout>
set -u
W=$(cd "${1:?usage: run.sh <checkout>}" && pwd)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; Q=$M/note-q12-fig2-20261212; N=$W/docs/orchestration/state/v2-20261130/note-fig2-139-20261223
FIGPY=/home/agent/note-exec-tools/figvenv/bin/python; MEASPY=/home/agent/t/rtvenv/bin/python; CAPS=$M/note-fig910-20261211/tools
T=$(mktemp -d); trap 'rm -rf "${T:?}"' EXIT; ok=1
sha() { sha256sum "$1" | cut -c1-64; }
check() { if [ "$1" = "$2" ]; then echo "  OK   $3"; else echo "  FAIL $3: $1 != $2"; ok=0; fi; }
draw() {  # draw <program> <name>
  mkdir -p "$T/$2"/{o,home,mpl}
  ( cd "$T/$2/o" && env -i PATH=/usr/bin:/bin SOURCE_DATE_EPOCH=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HOME="$T/$2/home" MPLCONFIGDIR="$T/$2/mpl" \
    "$FIGPY" -I -B "$1" --repo "$W" --outdir "$T/$2/o" ) > "$T/$2.log" 2>&1
}
{
echo "# run.sh ($(date -u +%FT%TZ)); checkout HEAD $(git -C "$W" rev-parse HEAD). PRELIMINARY"
for t in make_fig2_139.py check_values.py run.sh; do echo "tools/$t sha256 $(sha "$N/tools/$t")"; done
echo "== control: note-q12-fig2-20261212's program, unchanged, gives today's 135 MeV figure"
draw "$Q/tools/make_fig2_final.py" old; check $? 0 "it ran"
check "$(sha "$T/old/o/fig2_heatmaps.pdf")" "$(sha "$Q/figs/paper_fig_bkg_residual.pdf")" "byte for byte that record's file"
echo "== the figure at 139.57 MeV"
draw "$N/tools/make_fig2_139.py" r1; check $? 0 "first run $(tail -1 "$T/r1.log")"
draw "$N/tools/make_fig2_139.py" r2; check $? 0 "second run"
for f in fig2_heatmaps.pdf fig2_heatmaps_data.json; do cmp -s "$T/r1/o/$f" "$T/r2/o/$f"; check $? 0 "$f is the same in both runs"; done
echo "== values"
"$MEASPY" -I -B "$N/tools/check_values.py" "$W" "$T/r1/o/fig2_heatmaps.pdf" "$T/r1/o/fig2_heatmaps_data.json"; check $? 0 "every printed cell is its JSON value"
echo "== text (note-q12-fig2-20261212's checks)"
"$MEASPY" -I -B "$Q/tools/checks_q12.py" pdftext "$T/r1/o/fig2_heatmaps.pdf"; check $? 0 "no two texts overlap"
for w in 6.5 7.0; do "$MEASPY" -I "$CAPS/measure_caps.py" "$CAPS/measure_fig_text.py" "$T/r1/o/fig2_heatmaps.pdf" $w 2.0 > "$T/caps"; check $? 0 "capitals at $w in: $(grep 'min any' "$T/caps")"; done
if [ $ok = 1 ]; then
  cp "$T/r1/o/fig2_heatmaps.pdf" "$N/figs/paper_fig_bkg_residual.pdf"; cp "$T/r1/o/fig2_heatmaps_data.json" "$N/"
  (cd "$N/figs" && sha256sum paper_fig_bkg_residual.pdf | tee SHA256SUMS)
  echo "RUN :: PASS"
else echo "RUN :: FAIL"; fi
} 2>&1 | sed "s#$T#<tmp>#g; s#$W/##g" | tee "$N/runs/CHECKS.txt"
grep -q '^RUN :: PASS$' "$N/runs/CHECKS.txt"
