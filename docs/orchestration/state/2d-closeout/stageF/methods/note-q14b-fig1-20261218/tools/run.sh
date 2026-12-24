#!/bin/bash
# note-q14b-fig1-20261218: bash tools/run.sh <worktree>   (writes runs/CHECKS.txt; last line RUN :: PASS|FAIL)
# Arm 0: run_q3.sh's control_plots recipe (note-q3units-20261128/tools/run_q3.sh :27-:30, then strip_stamp :46) with the
#        producer as it stood at main 2b12b4e2 (round 12); must reproduce the installed 7977a8fa byte for byte.
# Arm 1: the same recipe with the worktree's producer (Q14b: "Events / bin", dashed unity line), run twice.
set -u
W=$(realpath -e "${1:?worktree}") || exit 2
HERE=$(cd "$(dirname "$0")/.." && pwd); OUT=$HERE/runs/CHECKS.txt
BASE=2b12b4e2125be13f8ab3e5deb6b7f28f6c983efd; WANT0=7977a8face36935bf30ceb0dcca0022e8ba07b53e1377428be062ed3150b473f
FIGPY=/home/agent/note-exec-tools/figvenv/bin/python    # python 3.11.18, matplotlib 3.10.8 (fleet rebuild of the VM pins)
PE=/home/agent/note-exec-tools/pdfedit/bin/python       # pikepdf 9.4.2, as strip_stamp.py's header requires
MEASPY=/home/agent/t/rtvenv/bin/python                  # PyMuPDF
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; P=$M/note-figstyle-20261117/tools
IN=$M/note-figstyle-20261113/runs; FK=$M/note-figstyle-20261113/tools; STRIP=$M/note-figround-20261121/tools/strip_stamp.py
T=$(mktemp -d "$HOME/.q14b-run.XXXXXX") || exit 2; trap 'rm -rf "${T:?}"' EXIT
export SOURCE_DATE_EPOCH=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
fails=0; say() { echo "$*" >> "$OUT"; }; ck() { if [ "$1" = 1 ]; then say "  ok   $2"; else say "  FAIL $2"; fails=$((fails+1)); fi; }
: > "$OUT"
say "# Q14b run $(date -u +%FT%TZ) W=$(git -C "$W" rev-parse HEAD) dirty=$(git -C "$W" status --porcelain --untracked-files=no | wc -l | tr -d ' ')"
say "env figure: $("$FIGPY" -c 'import sys,matplotlib,numpy;print("python",sys.version.split()[0],"matplotlib",matplotlib.__version__,"numpy",numpy.__version__)')"
say "env pdfedit: $("$PE" -c 'import sys,pikepdf;print("python",sys.version.split()[0],"pikepdf",pikepdf.__version__)')"
render() {  # render <producer> <FR>
  local prod=$1 FR=$2; mkdir -p "$FR"/{home,mpl,cap,control,stripped}
  ( cd "$FR" && HOME="$FR/home" MPLCONFIGDIR="$FR/mpl" PYTHONPATH="$FK/fakeroot" "$FIGPY" "$P/capture_palette.py" "$FR/cap/control" \
      "$P/palette_run.py" "$prod" --from-arrays "$IN/family1b/dumps/control_plots_ext_arrays.npz" --extended-display \
      --outdir "$FR/control" --print-style ) > "$FR/control.log" 2>&1 || return 1
  "$PE" -I "$STRIP" "$FR/control/control_plots.pdf" "$FR/stripped/control_plots.pdf" "$FR/stripped/control_plots.json" \
      > "$FR/strip.log" 2>&1
}
sha() { sha256sum "$1" | cut -c1-64; }
mkdir -p "$T/a0src/nd-unfolding"; cp "$W/technote_style.py" "$W/note_print_style.py" "$T/a0src/"
git -C "$W" show "$BASE:nd-unfolding/make_control_plots.py" > "$T/a0src/nd-unfolding/make_control_plots.py"
render "$T/a0src/nd-unfolding/make_control_plots.py" "$T/a0"; r0=$?
render "$W/nd-unfolding/make_control_plots.py" "$T/a1"; r1=$?
render "$W/nd-unfolding/make_control_plots.py" "$T/a1b"; r1b=$?
s0=$(sha "$T/a0/stripped/control_plots.pdf" 2>/dev/null); s1=$(sha "$T/a1/stripped/control_plots.pdf" 2>/dev/null)
s1b=$(sha "$T/a1b/stripped/control_plots.pdf" 2>/dev/null); sf=$(sha "$HERE/figs/control_plots.pdf")
si=$(sha "$W/docs/analysis-note/figures/control_plots.pdf")
say "arm 0 rc=$r0 sha256 $s0"; say "arm 1 rc=$r1/$r1b sha256 $s1 / $s1b"; say "figs/control_plots.pdf $sf; installed $si"
ck $([ $r0 = 0 ] && [ "$s0" = "$WANT0" ] && echo 1) "arm 0 (round-12 producer) reproduces the installed 7977a8fa byte for byte"
ck $([ $r1 = 0 ] && [ $r1b = 0 ] && [ "$s1" = "$s1b" ] && echo 1) "arm 1 runs twice, byte-equal"
ck $([ "$s1" = "$sf" ] && [ "$sf" = "$si" ] && echo 1) "figs/control_plots.pdf = arm 1 = the installed figure"
ck $([ "$(sha "$T/a0/control/migration_resolution.png")" = "$(sha "$T/a1/control/migration_resolution.png")" ] && echo 1) \
   "the producer's other product (migration_resolution) is unchanged by the edit"
"$MEASPY" -I "$HERE/tools/checks_q14b.py" "$T/a0/stripped/control_plots.pdf" "$T/a1/stripped/control_plots.pdf" \
   "$IN/family1b/dumps/control_plots_ext_arrays.npz" "$W/nd-unfolding/make_control_plots.py" >> "$OUT" 2>&1 || fails=$((fails+1))
say "RUN :: $([ $fails = 0 ] && echo PASS || echo "FAIL ($fails)")"
tail -1 "$OUT"
