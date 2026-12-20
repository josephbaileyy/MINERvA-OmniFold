#!/bin/bash
# The class verification job (verify-arrays-20261211): ONE GPU node of m3246_g, short TL (README, "Account").
#   sbatch ... sbatch_verify.sh <PW> <M'> <class> <VDIR>
# login_verify.sh submits a private copy of these bound bytes. In order, each refusing with STOP (exit 2):
#   1. the arguments: exactly four, M' 40 hex, the class a plain name, VDIR = PW/verify-<UTC> (a new directory the
#      login made, directly inside the PW);
#   2. the PW is production: not ensemble-debug-*, no ENS-DEBUG-PW.json;
#   3. the clone VDIR/deploy/wrapper is clean at M' and its bound blobs match VDIR/bound.sha256;
#   4. no inherited interpreter variable (PYTHON*) reaches python; python3 is root_6_28's and 3.11 (probed with -S, no
#      imports: numpy is first imported by the guard, under its hook and after its census).
#   (the job cds into VDIR before any python runs)
# Then verify_guard.py from the clone, which confines every write to VDIR/out and checks the PW's census
# (verify_guard.py's docstring). No analysis setup script runs: the verifier needs numpy only. Writes only under VDIR.
# SECOND-READER form (§7 item 2 on a verified class; verify_guard.py --mode second-reader):
#   sbatch ... sbatch_verify.sh <PW> <M'> <class> <VDIR> second-reader <earlier VDIR name> <manifest sha256>
#                                 <table file name> <table sha256>
# the same steps 1-4, the five extra arguments checked by shape here (the guard checks the files themselves).
# LL5D-RERUN form (the LL5D rerun set's class verdict; verify_guard.py --mode ll5d-rerun):
#   sbatch ... sbatch_verify.sh <PW> <M'> rerun <VDIR> ll5d-rerun <plan sha256>
# the same steps 1-4 on an ensemble-ll5d-rerun-<UTC> PW; the plan sha256 is checked by shape here (the guard's callee
# checks the preflight's plan against it).
# LATREDUMP form (the laterals class from §8 run 3's PW; verify_guard.py --mode latredump):
#   sbatch ... sbatch_verify.sh /pscratch/sd/j/josephrb/ensemble-latredump-20261210b <M'> laterals <VDIR> latredump
# the same steps 1-4 on exactly that PW.
# F0 form (F0 rows 1-4, scoped; verify_guard.py --mode f0):
#   sbatch ... sbatch_verify.sh /pscratch/sd/j/josephrb/eav139-f0-submit-<UTC> <M'> f0 <VDIR> f0 <gate dir> <gate sha256>
# the same steps 1-4 on an eav139-f0-submit-<UTC> PW; the gate dir (preverdict-run-<YYYYMMDD>[-<a-z>]) and sha256 are checked
# by shape here (the guard's callee hashes the committed receipt against the sha256).
export LC_ALL=C   # D02: the gate regexes' ranges ([0-9], [a-z], [A-Za-z]) must be byte ranges; under a UTF-8
                  # locale bash's [0-9] admits Arabic-Indic digits and [a-z] admits e-acute (fleet, glibc en_US)
PW=$1; M=$2; CLS=$3; VDIR=$4; GMODE=${5:-verify}
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID class=$CLS mode=$GMODE start=$(date -u +%FT%TZ)"
if [ "$#" -eq 9 ] && [ "$GMODE" = second-reader ]; then
  MV=$6; MSHA=$7; TN=$8; TSHA=$9
  [[ $MV =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] && [ "$PW/$MV" != "$VDIR" ] || stop "the earlier VDIR name [$MV] is not another verify-<UTC>"
  [[ $MSHA =~ ^[0-9a-f]{64}$ && $TSHA =~ ^[0-9a-f]{64}$ ]] || stop "a pinned sha256 is not 64 hex"
  [[ $TN =~ ^[A-Za-z0-9_.-]+\.table\.npz$ ]] || stop "the table name [$TN] is not <name>.table.npz"
  GARGS=(--mode second-reader --manifest "$PW/$MV/out/class-manifest.tsv" --expect-manifest-sha256 "$MSHA"
         --table "$PW/first/table/$TN" --expect-table-sha256 "$TSHA")
elif [ "$#" -eq 6 ] && [ "$GMODE" = ll5d-rerun ]; then
  PSHA=$6
  [[ $PSHA =~ ^[0-9a-f]{64}$ ]] || stop "the plan sha256 is not 64 hex"
  [ "$CLS" = rerun ] || stop "ll5d-rerun verifies set rerun only, not [$CLS]"
  GARGS=(--mode ll5d-rerun --expect-plan-sha256 "$PSHA")
elif [ "$#" -eq 7 ] && [ "$GMODE" = f0 ]; then
  GD=$6; GSHA=$7
  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]] || stop "the gate dir [$GD] is not preverdict-run-<YYYYMMDD>[-<a-z>]"
  [[ $GSHA =~ ^[0-9a-f]{64}$ ]] || stop "the gate sha256 is not 64 hex"
  [ "$CLS" = f0 ] || stop "f0 verifies F0 rows 1-4 (class f0) only, not [$CLS]"
  GARGS=(--mode f0 --gate-dir "$GD" --expect-gate-sha256 "$GSHA")
elif [ "$#" -eq 5 ] && [ "$GMODE" = latredump ]; then
  [ "$CLS" = laterals ] || stop "latredump verifies class laterals only, not [$CLS]"
  GARGS=(--mode latredump)
else
  [ "$#" -eq 4 ] || stop "usage: <PW> <M'> <class> <VDIR> [second-reader <earlier VDIR> <manifest sha> <table> <table sha> | ll5d-rerun <plan sha> | latredump | f0 <gate dir> <gate sha>]"
  GARGS=()
fi
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M' is not 40 hex"
[[ $CLS =~ ^[A-Za-z][A-Za-z0-9_]*$ ]] || stop "the class is not a plain name"
if [ "$GMODE" = ll5d-rerun ]; then
  [[ $PW =~ ^/pscratch/sd/j/josephrb/ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z$ ]] || stop "$PW is not an ensemble-ll5d-rerun PW"
elif [ "$GMODE" = f0 ]; then
  [[ $PW =~ ^/pscratch/sd/j/josephrb/eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || stop "$PW is not an eav139-f0-submit PW"
elif [ "$GMODE" = latredump ]; then
  [ "$PW" = /pscratch/sd/j/josephrb/ensemble-latredump-20261210b ] || stop "$PW is not run 3's PW ensemble-latredump-20261210b"
else
  [[ $PW == /pscratch/sd/j/josephrb/ensemble-arraysa-$CLS-* ]] || stop "$PW is not an ensemble-arraysa-$CLS PW"
fi
[[ $VDIR =~ ^$PW/verify-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$VDIR" ] && [ ! -L "$VDIR" ] || stop "$VDIR is not a verify-<UTC> dir of $PW"
name=${PW##*/}
{ [[ $name == ensemble-debug-* ]] || [ -e "$PW/ENS-DEBUG-PW.json" ] || [ -L "$PW/ENS-DEBUG-PW.json" ]; } \
  && stop "$PW is a debug PW: a class is verified from production only"
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE PYTHONSAFEPATH; do
  [ -z "${!v+x}" ] || echo "inherited $v=[${!v}]: unset"
  unset "$v"
done
W=$VDIR/deploy/wrapper
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(git -C "$W" status --porcelain) || stop "git status"
echo "clone head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the clone is not clean at M'"
(cd "$W" && sha256sum -c --quiet "$VDIR/bound.sha256") || stop "bound blobs differ"
cd "$VDIR" || stop "cd $VDIR"           # before any python runs
v=$("$PY" -I -B -S -c 'import sys; print("%d.%d" % sys.version_info[:2])') \
  || stop "python failed"
echo "python $PY: $v"
[ "$v" = 3.11 ] || stop "python is not 3.11"
"$PY" -I -B "$W/$PKG/verify_guard.py" --pw "$PW" --class "$CLS" --vdir "$VDIR" "${GARGS[@]}"
rc=$?
echo "guard rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
