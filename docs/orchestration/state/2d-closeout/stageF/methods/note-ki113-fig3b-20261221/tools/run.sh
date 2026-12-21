#!/bin/bash
# KI-113 item 2 (README.md): Fig. runperiod-steps (fig:runperiod-steps) redrawn with panel (b)'s after-unfolding bars from
# item2_rpd.json readings.sigma_fixed. Local, 0 node-h, no remote host contacted.
#   bash tools/run.sh <worktree>
# Runs tools/make_fig3b_ki113.py twice (must be byte-equal), then compares its fig5_values.json with the installed record's
# (note-q11a-panels-20261212): every leaf must be equal except unfolded_sigma_pct (must be exactly 100 x sigma_fixed),
# code_sha256 and the added inputs_sha256.item2_rpd. Then the PDF text-span check of note-q11a-panels-20261212.
# Everything goes to runs/CHECKS.txt; the PDF goes to figs/, the values to fig5_values.json. Exit 0 only if every check holds.
set -u
W=${1:?usage: run.sh <worktree>}
W=$(cd "$W" && pwd)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods
N=$M/note-ki113-fig3b-20261221
OLD=$M/note-q11a-panels-20261212                        # the installed record
I2=$W/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/rebuild/out-20261221/item2_rpd.json
FIGPY=/home/agent/note-exec-tools/figvenv/bin/python    # python 3.11, matplotlib 3.10.8, numpy 2.4.6
MEASPY=/home/agent/t/rtvenv/bin/python                  # PyMuPDF
R=$N/runs; F=$N/figs
mkdir -p "$R" "$F"; CK=$R/CHECKS.txt
TMPH=$(mktemp -d); trap 'rm -rf "${TMPH:?}"' EXIT
sha() { sha256sum "$1" | cut -c1-64; }
ok=1
check() { if [ "$1" = "$2" ]; then echo "  OK   $3"; else echo "  FAIL $3: $1 != $2"; ok=0; fi; }
ENV=(env -i PATH=/usr/bin:/bin SOURCE_DATE_EPOCH=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
     MKL_NUM_THREADS=1)
fig3() {  # fig3 <out dir>
  mkdir -p "$1" "$TMPH/h3"
  ( cd "$W" && "${ENV[@]}" HOME="$TMPH/h3" MPLCONFIGDIR="$TMPH/h3/mpl" "$FIGPY" -I -B "$N/tools/make_fig3b_ki113.py" "$1" ) > "$1.log" 2>&1
}
{
echo "# run.sh ($(date -u +%Y-%m-%dT%H:%M:%SZ)); worktree HEAD $(git -C "$W" rev-parse HEAD)"
echo "env figure: $("$FIGPY" -c 'import sys,matplotlib,numpy;print("python",sys.version.split()[0],"matplotlib",matplotlib.__version__,"numpy",numpy.__version__)')"
for t in make_fig3b_ki113.py run.sh; do echo "tools/$t sha256 $(sha "$N/tools/$t")"; done
for t in "$OLD/tools/make_fig3_col.py" "$OLD/tools/collision_check.py" "$OLD/tools/checks_q11a.py" "$OLD/fig5_values.json" "$I2"; do
  echo "${t#$W/} sha256 $(sha "$t")"; done
echo "== Fig. runperiod-steps (runperiod_steps.pdf; PRD column, 3.4 in)"
for k in 1 2; do fig3 "$TMPH/r$k" || { echo "  FAIL run $k rc"; ok=0; }; done
sed 's/^/   | /' "$TMPH/r1/checks.txt"
check "$(tail -1 "$TMPH/r1/checks.txt")" "CHECKS :: PASS" "the producer's own checks"
for f in runperiod_steps.pdf fig5_values.json; do
  check "$(sha "$TMPH/r1/$f")" "$(sha "$TMPH/r2/$f")" "$f byte-equal across two runs"; done
"$FIGPY" -I - "$OLD/fig5_values.json" "$TMPH/r1/fig5_values.json" "$I2" <<'EOF' || ok=0
import json, sys
old, new, i2 = (json.load(open(p)) for p in sys.argv[1:4])
fix = i2["readings"]["sigma_fixed"]
bad = []
def walk(a, b, path):
    if path in (("unfolded_sigma_pct",), ("code_sha256",), ("inputs_sha256",)):
        return
    if isinstance(a, dict):
        if set(a) != set(b):
            bad.append(f"{'/'.join(path)} keys"); return
        for k in a:
            walk(a[k], b[k], path + (k,))
    elif isinstance(a, list):
        if len(a) != len(b):
            bad.append(f"{'/'.join(path)} length"); return
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, path + (str(i),))
    elif a != b:
        bad.append(f"{'/'.join(path)}: {a!r} -> {b!r}")
walk(old, new, ())
ins = dict(new["inputs_sha256"]); added = ins.pop("item2_rpd", None)
if ins != old["inputs_sha256"] or added is None:
    bad.append("inputs_sha256: other than the added item2_rpd")
if set(new["unfolded_sigma_pct"]) != set(fix) or any(new["unfolded_sigma_pct"][p] != 100 * fix[p] for p in fix):
    bad.append("unfolded_sigma_pct is not exactly 100 x item2_rpd.json readings.sigma_fixed")
print("  bars before -> after (%), from the two records:")
for p in fix:
    print(f"   | {p}  {old['unfolded_sigma_pct'][p]:.3f} -> {new['unfolded_sigma_pct'][p]:.3f}"
          f"  (x{new['unfolded_sigma_pct'][p] / old['unfolded_sigma_pct'][p]:.4f})")
print(("  OK   " if not bad else "  FAIL ") + "fig5_values.json equals the installed record's at every leaf but the bars,"
      " code_sha256 and the added item2_rpd pin" + ("" if not bad else ": " + "; ".join(bad)))
sys.exit(1 if bad else 0)
EOF
"$MEASPY" -I "$OLD/tools/checks_q11a.py" pdftext "$TMPH/r1/runperiod_steps.pdf" || ok=0
cp "$TMPH/r1/runperiod_steps.pdf" "$F/"
cp "$TMPH/r1/fig5_values.json" "$N/fig5_values.json"
(cd "$F" && sha256sum runperiod_steps.pdf > SHA256SUMS)
echo "figs/runperiod_steps.pdf $(sha "$F/runperiod_steps.pdf")"
echo "fig5_values.json $(sha "$N/fig5_values.json")"
[ $ok = 1 ] && echo "RUN :: PASS" || echo "RUN :: FAIL"
} 2>&1 | sed "s#$TMPH#<tmp>#g; s#$W/##g" | tee "$CK"
grep -q '^RUN :: PASS$' "$CK"
