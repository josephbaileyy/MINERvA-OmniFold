#!/bin/bash
# The §7 (A) arrays' job script (one GPU node, m3246_g). ONE script for every pass, so the debug-QOS smoke runs the
# same bytes as production (declaration rev 4.6 §6: "the real sbatch script with the real argv"):
#   sbatch ... sbatch_arrays_a.sh <PW> <M> <class> debug  <table PATH:SHA>                               (debug QOS)
#   sbatch ... sbatch_arrays_a.sh <PW> <M> <class> <first|main|repeat> <table PATH:SHA> <plan PATH:SHA> <receipt PATH:SHA>
# login_arrays_a.sh submits it; main and repeat run as Slurm arrays (the element is SLURM_ARRAY_TASK_ID).
# Built from ll5d-launch's sbatch_ll5d.sh. In order, each refusing with STOP (exit 2) before the driver runs:
#   1. ENS_DRY_RUN is NOT in the job's environment, on ANY pass: this class has no dry run (the debug pass runs real
#      members, the director's ruling 2026-12-10). Checked again after the environment's setup script;
#   2. the arguments: M is 40 hex, the class, the pass, and exactly the arguments of that pass;
#   3. the PW: a debug pass runs only in an ensemble-debug-arraysa-* PW holding ENS-DEBUG-PW.json; every other pass
#      refuses one;
#   4. the deploy: the wrapper clone clean at M, the bound blobs (PW/bound.sha256), exactly one producer worktree,
#      clean at its commit;
#   5. the main pass excludes its node from the SAME element of the repeat array (scontrol update, read back); the
#      driver refuses a repeat on the main element's node all the same;
#   6. the analysis environment ran to its end (MINERVA_PREFIX and CONDA_PREFIX are the deploy's), python3 is the
#      login's interpreter PY reporting 3.11, and PyROOT imports (100 of the 175 universes read the flux ROOT file).
# Then run_arrays_a.py --pass <pass>; it re-checks every gate. Writes only under PW.
# Not under set -u (the environment's setup scripts are not -u clean).
PW=$1; M=$2; CLS=$3; PASS=$4
DD=$PW/deploy; W=$DD/wrapper
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3     # the login's interpreter (login_arrays_a.sh PYL)
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID array=$SLURM_ARRAY_JOB_ID task=$SLURM_ARRAY_TASK_ID pass=$PASS class=$CLS start=$(date -u +%FT%TZ)"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the job's environment (this class has no dry run)"
# no inherited interpreter startup or search path reaches a member (read 1, #9): cleared before the setup script, so
# only what the bound setup at M sets remains (and is logged after it)
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "inherited $v=[${!v}]: unset before the setup"
  unset "$v"
done
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop "class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139" ;; esac
case "$PASS" in
  debug) [ "$#" -eq 5 ] || stop "the debug pass takes exactly <PW> <M> <class> debug <table>" ;;
  first|main|repeat) [ "$#" -eq 7 ] || stop "the $PASS pass takes exactly <PW> <M> <class> $PASS <table> <plan> <receipt>" ;;
  *) stop "pass must be debug, first, main or repeat" ;;
esac
TABLE=$5; PLAN=${6:-}; RECEIPT=${7:-}
name=${PW##*/}
if [ "$PASS" = debug ]; then
  [[ $name == ensemble-debug-arraysa-* ]] && [ -f "$PW/ENS-DEBUG-PW.json" ] && [ ! -L "$PW/ENS-DEBUG-PW.json" ] \
    || stop "the debug pass runs only in an ensemble-debug-arraysa-* PW holding ENS-DEBUG-PW.json"
else
  { [[ $name == ensemble-debug-* ]] || [ -e "$PW/ENS-DEBUG-PW.json" ]; } && stop "$PW is a debug PW: production never runs there"
fi
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(git -C "$W" status --porcelain --untracked-files=all) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop "bound blobs differ"
PRODS=("$DD"/producer-*)
[ "${#PRODS[@]}" -eq 1 ] && [ -d "${PRODS[0]}" ] || stop "not exactly one producer worktree under $DD"
PROD=${PRODS[0]}; c=${PROD##*/producer-}
[[ $c =~ ^[0-9a-f]{40}$ ]] || stop "the producer worktree is not named by a commit"
h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse $c"; st=$(git -C "$PROD" status --porcelain --untracked-files=all) || stop "git status $c"
echo "producer $c head=$h porcelain=[$st]"
[ "$h" = "$c" ] && [ -z "$st" ] || stop "producer $c is not clean at its commit"
if [ "$PASS" = main ]; then
  REPEAT=$(cat "$PW/repeat.jobid" 2>/dev/null)
  [[ $REPEAT =~ ^[0-9]+$ ]] || stop "no repeat array id in $PW/repeat.jobid"
  [[ $SLURM_ARRAY_TASK_ID =~ ^[0-9]+$ ]] || stop "the main pass runs as an array element"
  scontrol update JobId="${REPEAT}_${SLURM_ARRAY_TASK_ID}" ExcNodeList="$SLURMD_NODENAME" \
    || echo "WARN could not exclude $SLURMD_NODENAME from ${REPEAT}_${SLURM_ARRAY_TASK_ID} (the driver refuses a repeat on it)"
  echo "repeat ${REPEAT}_${SLURM_ARRAY_TASK_ID} $(scontrol show job "${REPEAT}_${SLURM_ARRAY_TASK_ID}" | grep -oE 'ExcNodeList=[^ ]*')"
fi
SLOG=$PW/logs/env-$PASS-${SLURM_JOB_ID:-x}-${SLURM_ARRAY_TASK_ID:-x}.log
unset MINERVA_PREFIX CONDA_PREFIX
: > "$SLOG" || stop "environment did not activate (cannot write the setup log $SLOG)"
source "$W/setup_salloc_env.sh" > "$SLOG" 2>&1 || stop "environment did not activate (the setup script returned $?)"
mp=$(readlink -f "${MINERVA_PREFIX:-/nonexistent-}") ; wmp=$(readlink -f "$W/MINERvA101/opt")
cp_=$(readlink -f "${CONDA_PREFIX:-/nonexistent-}"); wcp=$(readlink -f "${PY%/bin/python3}")
[ -n "${MINERVA_PREFIX:-}" ] && [ "$mp" = "$wmp" ] && [ -n "${CONDA_PREFIX:-}" ] && [ "$cp_" = "$wcp" ] \
  || stop "environment did not activate (the setup script did not run to its end: MINERVA_PREFIX=[${MINERVA_PREFIX:-}], CONDA_PREFIX=[${CONDA_PREFIX:-}])"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set after the environment's setup script"
# an EMPTY element of the setup's PYTHONPATH means the working directory (a setup's "X:$PYTHONPATH" after the
# unsets above leaves one): dropped, so no member searches its cwd; the same cleaned path is what the probe checks
# (read 5, #2)
if [ -n "${PYTHONPATH+x}" ]; then
  cl=; IFS=: read -r -a pp <<< "$PYTHONPATH"
  for e in "${pp[@]}"; do [ -n "$e" ] && cl=${cl:+$cl:}$e; done
  [ "$cl" = "$PYTHONPATH" ] || echo "PYTHONPATH [$PYTHONPATH]: empty elements dropped -> [$cl]"
  # a plain assignment keeps the variable's own export attribute: an unexported one stays unexported (read 6)
  if [ -n "$cl" ]; then PYTHONPATH=$cl; else unset PYTHONPATH; fi
fi
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "after the setup at M: $v=[${!v}]"
done
p3=$(command -v python3) && p3=$(readlink -f "$p3") && want=$(readlink -f "$PY") \
  || stop "environment did not activate (no python3, or $PY does not resolve)"
[ -n "$p3" ] && [ "$p3" = "$want" ] || stop "environment did not activate (python3 is [$p3], not $PY = [$want])"
# no interpreter startup hook from outside the environment, checked BEFORE any other python3 runs here (reads 3 and
# 4, #8). The probe itself runs isolated (-I, so nothing it checks can run in it) and searches the paths a member's
# interpreter will see: the setup's PYTHONPATH, the user site and the interpreter's own path. A sitecustomize or
# usercustomize must come from the environment's prefix, and the user site may hold no .pth file at all.
hooks=$(python3 -I -c 'import os, site, sys
from importlib.machinery import PathFinder
pre = os.path.realpath(sys.prefix) + os.sep
us = site.getusersitepackages()
path = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p] + [us] + sys.path
for n in ("sitecustomize", "usercustomize"):
    s = PathFinder.find_spec(n, path)
    if s is not None and not os.path.realpath(s.origin or "").startswith(pre):
        print(f"{n}={s.origin}")
print(f"user-site {us}", file=sys.stderr)
if os.path.isdir(us):
    for f in sorted(os.listdir(us)):
        if f.endswith(".pth"):
            print(f"user-site {f}")') || stop "the startup-hook check did not run"
[ -z "$hooks" ] || stop "a Python startup hook or user-site .pth outside the environment: $hooks"
pv=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])') || stop "environment did not activate (python3 did not run)"
[ "$pv" = 3.11 ] || stop "environment did not activate (python $pv, not 3.11)"
python3 -c 'import ROOT' > /dev/null 2>&1 || stop "PyROOT does not import (the Flux universes read a ROOT file)"
# No thread variables are set, as in the pilot's job script (C-BIND is bitwise).
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
A=(--pass "$PASS" --class "$CLS" --pw "$PW" --wrapper "$W" --producer "$PROD" --table "$TABLE")
[ "$PASS" = debug ] || A+=(--plan "$PLAN" --debug-receipt "$RECEIPT")
python3 -I -B "$W/$PKG/run_arrays_a.py" "${A[@]}"
rc=$?
echo "run_arrays_a rc=$rc"
case "$PASS" in
  main|repeat) R=$PW/$PASS/task-$SLURM_ARRAY_TASK_ID ;;
  *) R=$PW/$PASS ;;
esac
if [ -d "$R" ]; then
  find "$R" -type f ! -name '*.npz' -print0 | sort -z | xargs -0 -r sha256sum
  find "$R" -type f -name '*.npz' -print0 | sort -z | xargs -0 -r sha256sum
fi
echo "end=$(date -u +%FT%TZ)"
exit $rc
