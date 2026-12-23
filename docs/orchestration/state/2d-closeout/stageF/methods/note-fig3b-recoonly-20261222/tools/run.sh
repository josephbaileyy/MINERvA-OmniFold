#!/bin/bash
# Fig. runperiod-steps (fig:runperiod-steps) without panel (b)'s after-unfolding points (README.md). Local, 0 node-h, no
# remote host contacted.
#   bash tools/run.sh <worktree>
# Runs tools/make_fig3b_recoonly.py twice (must be byte-equal), then compares its fig5_values.json with the record of
# note-ki113-fig3b-20261221: every leaf must be equal except code_sha256 and the leaves that left with the points
# (unfolded_t_pct, unfolded_sigma_pct, inputs_sha256.item2_rpd). Then the PDF text-span check of note-q11a-panels-20261212.
# Everything goes to runs/CHECKS.txt; the PDF goes to figs/, the values to fig5_values.json. Exit 0 only if every check holds.
set -u
W=${1:?usage: run.sh <worktree>}
W=$(cd "$W" && pwd)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods
N=$M/note-fig3b-recoonly-20261222
OLD=$M/note-ki113-fig3b-20261221                        # the record this one replaces
Q11=$M/note-q11a-panels-20261212                        # collision_check.py and checks_q11a.py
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
  ( cd "$W" && "${ENV[@]}" HOME="$TMPH/h3" MPLCONFIGDIR="$TMPH/h3/mpl" "$FIGPY" -I -B "$N/tools/make_fig3b_recoonly.py" "$1" ) > "$1.log" 2>&1
}
{
echo "# run.sh ($(date -u +%Y-%m-%dT%H:%M:%SZ)); worktree HEAD $(git -C "$W" rev-parse HEAD)"
echo "env figure: $("$FIGPY" -c 'import sys,matplotlib,numpy;print("python",sys.version.split()[0],"matplotlib",matplotlib.__version__,"numpy",numpy.__version__)')"
for t in make_fig3b_recoonly.py run.sh; do echo "tools/$t sha256 $(sha "$N/tools/$t")"; done
for t in "$OLD/tools/make_fig3b_ki113.py" "$Q11/tools/collision_check.py" "$Q11/tools/checks_q11a.py" "$OLD/fig5_values.json"; do
  echo "${t#$W/} sha256 $(sha "$t")"; done
echo "== Fig. runperiod-steps (runperiod_steps.pdf; PRD column, 3.4 in)"
for k in 1 2; do fig3 "$TMPH/r$k" || { echo "  FAIL run $k rc"; ok=0; }; done
sed 's/^/   | /' "$TMPH/r1/checks.txt"
check "$(tail -1 "$TMPH/r1/checks.txt")" "CHECKS :: PASS" "the producer's own checks"
for f in runperiod_steps.pdf fig5_values.json; do
  check "$(sha "$TMPH/r1/$f")" "$(sha "$TMPH/r2/$f")" "$f byte-equal across two runs"; done
"$FIGPY" -I - "$OLD/fig5_values.json" "$TMPH/r1/fig5_values.json" <<'EOP' || ok=0
import json, sys
old, new = (json.load(open(p)) for p in sys.argv[1:3])
bad = []
gone = [k for k in ("unfolded_t_pct", "unfolded_sigma_pct") if old.pop(k, None) is not None and k not in new]
if len(gone) != 2 or old["inputs_sha256"].pop("item2_rpd", None) is None or "item2_rpd" in new["inputs_sha256"]:
    bad.append("the after-unfolding leaves did not all leave")
if old.pop("code_sha256") == new.pop("code_sha256"):
    bad.append("code_sha256 unchanged")
def walk(a, b, path):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                bad.append("/".join(path + (k,)) + " in one record only")
            else:
                walk(a[k], b[k], path + (k,))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, path + (str(i),))
    elif a != b:
        bad.append(f"{'/'.join(path)}: {a!r} -> {b!r}")
walk(old, new, ())
print(("  OK   " if not bad else "  FAIL ") + "fig5_values.json equals note-ki113-fig3b-20261221's at every leaf that stays"
      + ("" if not bad else ": " + "; ".join(bad)))
sys.exit(1 if bad else 0)
EOP
"$MEASPY" -I "$Q11/tools/checks_q11a.py" pdftext "$TMPH/r1/runperiod_steps.pdf" || ok=0
cp "$TMPH/r1/runperiod_steps.pdf" "$F/"
cp "$TMPH/r1/fig5_values.json" "$N/fig5_values.json"
(cd "$F" && sha256sum runperiod_steps.pdf > SHA256SUMS)
echo "figs/runperiod_steps.pdf $(sha "$F/runperiod_steps.pdf")"
echo "fig5_values.json $(sha "$N/fig5_values.json")"
[ $ok = 1 ] && echo "RUN :: PASS" || echo "RUN :: FAIL"
} 2>&1 | sed "s#$TMPH#<tmp>#g; s#$W/##g" | tee "$CK"
grep -q '^RUN :: PASS$' "$CK"
