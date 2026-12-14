#!/bin/bash
# The combined sixteen-cell figure (README.md). Local, 0 node-h, no remote host contacted.
#   bash tools/run.sh <worktree>
# Runs the producer twice (env -i, an empty HOME and MPLCONFIGDIR, BLAS threads 1) in the figure venv; the two PDFs and
# values files must be byte-equal. Then: (b)'s bands and residuals must equal the retired figure's values file
# (note-vffigs-20261126/figs/fived16_genresidual_values.json, the file check_sec4 pinned) exactly; the capitals must be
# at least 2 mm at PRD's 7.0 in (tools/measure_caps.py, rewrite-helper's method). Everything goes to runs/CHECKS.txt;
# run 1's PDF and values file are copied to figs/. Exit 0 only if every check holds.
set -u
W=${1:?usage: run.sh <worktree>}
N=$W/docs/orchestration/state/2d-closeout/stageF/methods/note-fig910-20261211
OLD=$W/docs/orchestration/state/2d-closeout/stageF/methods/note-vffigs-20261126/figs/fived16_genresidual_values.json
FIGPY=/home/agent/note-exec-tools/figvenv/bin/python    # python 3.11, matplotlib 3.10.8, numpy 2.4.6
MEASPY=/home/agent/t/rtvenv/bin/python                  # PyMuPDF and fontTools (versions printed below)
R=$N/runs; F=$N/figs
mkdir -p "$R" "$F"; CK=$R/CHECKS.txt
TMPH=$(mktemp -d); trap 'rm -rf "${TMPH:?}"' EXIT
sha() { sha256sum "$1" | cut -c1-64; }
ok=1
check() { if [ "$1" = "$2" ]; then echo "  OK   $3"; else echo "  FAIL $3: $1 != $2"; ok=0; fi; }
{
echo "# run.sh ($(date -u +%Y-%m-%dT%H:%M:%SZ)); worktree HEAD $(git -C "$W" rev-parse HEAD)"
echo "env figure: $("$FIGPY" -c 'import sys,matplotlib,numpy;print("python",sys.version.split()[0],"matplotlib",matplotlib.__version__,"numpy",numpy.__version__)')"
echo "env measure: $("$MEASPY" -c 'import sys,pymupdf,fontTools;print("python",sys.version.split()[0],"pymupdf",pymupdf.__version__,"fontTools",fontTools.version)')"
for t in make_fig_fived16_combined.py measure_caps.py measure_fig_text.py run.sh; do echo "tools/$t sha256 $(sha "$N/tools/$t")"; done
for arm in 1 2; do
  O=$TMPH/run$arm; mkdir -p "$O"
  env -i PATH=/usr/bin:/bin HOME="$TMPH" MPLCONFIGDIR="$TMPH/mpl" PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 "$FIGPY" -I "$N/tools/make_fig_fived16_combined.py" --out "$O" \
    > "$O/log.txt" 2>&1 || { echo "  FAIL run $arm rc $?"; ok=0; }
  grep -v "timestamp seems very low" "$O/log.txt" | sed "s#$TMPH#<tmp>#g; s/^/   | run $arm: /"
done
for f in fived16_combined.pdf fived16_combined_values.json; do
  check "$(sha "$TMPH/run1/$f")" "$(sha "$TMPH/run2/$f")" "$f byte-equal across the two runs"
done
check "$("$FIGPY" -I -c '
import json, sys
n, o = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
same = (n["covariance"] == o["covariance"] and n["relative_sigma_reported_pct"] == o["relative_sigma_reported_pct"]
        and {s["name"]: s["residual_pct"] for s in n["series"]} == {s["name"]: s["residual_pct"] for s in o["series"]})
print("equal" if same else "differ")' "$TMPH/run1/fived16_combined_values.json" "$OLD")" equal \
  "(b) bands and residuals equal the retired fived16_genresidual_values.json ($(sha "$OLD" | cut -c1-8)) exactly"
check "$(sha "$TMPH/run1/fived16_combined.pdf")" "$("$FIGPY" -I -c 'import json,sys;print(json.load(open(sys.argv[1]))["pdf_sha256"])' "$TMPH/run1/fived16_combined_values.json")" \
  "the values file's pdf_sha256 is the PDF's"
echo "== capitals at PRD's 7.0 in (tools/measure_caps.py)"
"$MEASPY" -I "$N/tools/measure_caps.py" "$N/tools/measure_fig_text.py" "$TMPH/run1/fived16_combined.pdf" 7.0 2.0 \
  | sed 's/^/   | /'; [ "${PIPESTATUS[0]}" = 0 ] || { echo "  FAIL capitals"; ok=0; }
cp "$TMPH/run1/fived16_combined.pdf" "$TMPH/run1/fived16_combined_values.json" "$F/"
(cd "$F" && sha256sum fived16_combined.pdf fived16_combined_values.json > SHA256SUMS)
echo "figs/fived16_combined.pdf $(sha "$F/fived16_combined.pdf")"
echo "figs/fived16_combined_values.json $(sha "$F/fived16_combined_values.json")"
[ $ok = 1 ] && echo "RUN :: PASS" || echo "RUN :: FAIL"
} 2>&1 | tee "$CK"
grep -q '^RUN :: PASS$' "$CK"
