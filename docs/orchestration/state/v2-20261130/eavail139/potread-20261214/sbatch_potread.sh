#!/bin/bash
# The POT_Total discriminating read: ONE CPU debug job (eav139, 2026-12-14; spec POT-TOTAL-SPEC.txt d8182039, route R2
# DIR-RULING-POTREAD-ROUTE-20261214). It authorizes nothing: a submit needs a director GO in a cov2d window whose
# eav139 token lists EAV139_EXEMPT_JOBS, and the family eav139_potread at every fence.
#   sbatch ... sbatch_potread.sh <PW> <M> <BSHA>      (login_potread.sh holds the whole sbatch line)
# The PW holds what the login made: deploy/wrapper (a clean clone at M) and bound.sha256 (the bound files at M, whose
# own sha256 the login passes as BSHA, so a bound list edited between the submit and the start refuses). The
# job reads the Meta tree of the 1818 data anatuples named by the bound readset, directly (R2: no input is
# cov2d-protected; job_fence_check found 0 hits at build and again on the login just before sbatch), and writes
# PW/out/potread.tsv and PW/out/potread-summary.json. The environment: PyROOT by literal paths (the conda binary that
# built root_6_28 and the env's prefix; read 1, finding 5: no setup script, so nothing outside the bound list runs).
PW=$1; M=$2; BSHA=$3
DD=$PW/deploy; W=$DD/wrapper
PKG=docs/orchestration/state/v2-20261130/eavail139/potread-20261214
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
PY=$ENVP/bin/python3
CONDA_BIN=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
N_BOUND=9
WORKERS=16
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID start=$(date -u +%FT%TZ)"
[ "$#" -eq 3 ] || stop "takes exactly <PW> <M> <BSHA>"
[ -z "${BASH_ENV+x}${ENV+x}" ] || stop "BASH_ENV or ENV is set (the login refuses both; this job ran with one)"
[ "${SLURM_RESTART_COUNT:-0}" = 0 ] || stop "SLURM_RESTART_COUNT=${SLURM_RESTART_COUNT} (a requeued run)"
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "inherited $v=[${!v}]: unset before the setup"
  unset "$v"
done
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
[[ $BSHA =~ ^[0-9a-f]{64}$ ]] || stop "BSHA is not 64 hex"
[[ $PW =~ ^/pscratch/sd/j/josephrb/eav139-potread-[0-9]{8}T[0-9]{6}Z$ ]] || stop "PW [$PW] is not this package's"
[ -d "$PW" ] && [ ! -L "$PW" ] || stop "PW is not a plain directory"
mkdir "$PW/run.lock" || stop "$PW/run.lock exists or cannot be made (a second start of this job?)"
[ ! -e "$PW/out" ] || stop "$PW/out exists (a second run of this job?)"
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; s=$(git -C "$W" status --porcelain) || stop "git status"
[ "$h" = "$M" ] && [ -z "$s" ] || stop "the wrapper is not clean at M (head $h)"
BL=$PW/run.lock/bound.sha256                # read 2: one copy, so the hash, the count and the check see the same bytes
cp -- "$PW/bound.sha256" "$BL" && chmod 0400 "$BL" || stop "cannot copy bound.sha256 into run.lock"
b=$(sha256sum < "$BL") || stop "cannot hash bound.sha256"
[ "${b%% *}" = "$BSHA" ] || stop "bound.sha256 is not the file the login bound (sha ${b%% *})"
n=$(wc -l < "$BL") || stop "cannot count bound.sha256"
[ "$n" -eq "$N_BOUND" ] || stop "bound.sha256 has $n lines, not $N_BOUND"
(cd "$W" && sha256sum -c --strict --quiet "$BL") || stop "bound blobs differ"
SLOG=$PW/logs/env-${SLURM_JOB_ID:-x}.log
unset MINERVA_PREFIX CONDA_PREFIX ROOT628_PREFIX ROOT628_CONDA
: > "$SLOG" || stop "cannot write the setup log $SLOG"
[ -x "$CONDA_BIN" ] && [ -d "$ENVP" ] || stop "the conda binary or the env prefix is missing"
ad=$(cd "$ENVP/etc/conda/activate.d" 2>/dev/null && sha256sum -- * 2>&1) || ad="(none or unreadable)"
echo "activate.d [${ad//$'\n'/; }] (recorded, not gated: the env is root_6_28 itself)"
hook=$("$CONDA_BIN" shell.bash hook 2>>"$SLOG") || stop "conda shell.bash hook failed"
eval "$hook" >>"$SLOG" 2>&1 || stop "the conda hook did not evaluate"
conda activate "$ENVP" >>"$SLOG" 2>&1 || stop "conda activate $ENVP failed"
cp_=$(readlink -f "${CONDA_PREFIX:-/nonexistent-}") && wcp=$(readlink -f "$ENVP") || stop "readlink failed"
[ -n "${CONDA_PREFIX:-}" ] && [ "$cp_" = "$wcp" ] || stop "environment did not activate (CONDA_PREFIX=[${CONDA_PREFIX:-}])"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
p3=$(command -v python3) && p3=$(readlink -f "$p3") && want=$(readlink -f "$PY") || stop "no python3"
[ "$p3" = "$want" ] || stop "python3 is [$p3], not $PY"
rv=$(python3 -I -B -c 'import ROOT; print(ROOT.gROOT.GetVersion())') || stop "PyROOT did not import"
echo "ROOT $rv"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -I -B "$W/$PKG/pot_meta_sum.py" --readset "$W/$PKG/readset-potread.tsv" --expected "$W/$PKG/expected-u.json" \
  --out "$PW/out" --workers "$WORKERS"
rc=$?
echo "pot_meta_sum rc=$rc"
for f in "$PW/out/potread.tsv" "$PW/out/potread-summary.json"; do
  [ -f "$f" ] && sha256sum "$f"
done
echo "end=$(date -u +%FT%TZ)"
exit $rc
