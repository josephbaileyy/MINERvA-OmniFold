#!/bin/bash
# GiBUU on carbon: do its DIS events lose energy, and does it matter (gibuu-carbon-20270104): job.sh <PW>. One short debug node on m3246_g; it
# uses no GPU. Sixteen GiBUU tasks side by side with rescattering off, their energy balance (reading PertParticles_Init from node /tmp), then the
# note's 80 carbon files read again with the loss added back. It writes under <PW>, and in the node's own /tmp, where GiBUU's many small files
# and PertParticles_Init_* stay: scratch is short of file entries.
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
LOCAL=/tmp
CARBON="2001 2002 2003 2004 2005 2006 2007 2008"
HYDROGEN="2101 2102 2103 2104"
OLD="2201 2202 2203 2204"      # hydrogen again with the note's own output settings
export HOME=/global/homes/j/josephrb
[[ $PW =~ ^/pscratch/sd/j/josephrb/gibuuc-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
cd "$PW" && mkdir tmp gen bal || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; exit 2; }
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8 TMPDIR=$PW/tmp
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
L=$(mktemp -d "$LOCAL/gibuuc-XXXXXXXX") || { echo "STOP no folder in $LOCAL"; exit 2; }
trap 'rm -rf -- "${L:?}"' EXIT

task() {   # one GiBUU run in the node's own memory; only its card, its logs and FinalEvents.dat come back to scratch
  local n=$1 w=$L/$1 rc
  mkdir "$w" "gen/$n" && python3 -B cards139.py write jobcard/gibuu_mefhc_numu.job "$n" "gen/$n/task.job" || return 2
  ( export OMP_NUM_THREADS=6; source ./setup_gibuu.sh > "$PW/gen/$n/setup.log" && cd "$w" \
      && exec timeout -k 10 900 "$GIBUU_BIN" < "$PW/gen/$n/task.job" > "$PW/gen/$n/gibuu.log" 2>&1 )
  rc=$?
  [ "$rc" -eq 0 ] && [ -s "$w/FinalEvents.dat" ] || { echo "TASK $n FAILED rc=$rc"; return 1; }
  if [ "$n" -lt 2200 ]; then
    [ -s "$w/PertParticles_Init_ALL.dat" ] && [ -s "$w/PertParticles_Init_2.dat" ] || { echo "TASK $n FAILED missing PertParticles_Init"; return 1; }
  fi
  cp "$w/FinalEvents.dat" "gen/$n/FinalEvents.dat" || { echo "TASK $n FAILED copy"; return 1; }
  echo "TASK $n rc=0 end=$(date -u +%FT%TZ)"
}
pids=()
for n in $CARBON $HYDROGEN $OLD; do task "$n" & pids+=($!); done
bad=0
for p in "${pids[@]}"; do wait "$p" || bad=$((bad + 1)); done
echo "GENERATED bad=$bad end=$(date -u +%FT%TZ)"
rc=0
[ "$bad" -eq 0 ] || { echo "STOP $bad of 16 GiBUU tasks failed"; rc=4; }
export OMP_NUM_THREADS=8
if [ "$rc" -eq 0 ]; then
  c=(); ci=(); h=(); hi=(); o=()
  for n in $CARBON; do c+=("gen/$n/FinalEvents.dat"); ci+=("$L/$n"); done
  for n in $HYDROGEN; do h+=("gen/$n/FinalEvents.dat"); hi+=("$L/$n"); done
  for n in $OLD; do o+=("gen/$n/FinalEvents.dat"); done
  python3 -B balance139.py bal/balance.json bal/losses.npz "${c[@]}" -- "${ci[@]}" -- "${h[@]}" -- "${hi[@]}" -- "${o[@]}"; rc=$?
  echo "BALANCE rc=$rc end=$(date -u +%FT%TZ)"
fi
if [ "$rc" -eq 0 ]; then
  python3 -B shift139.py "$PW" "$PW/bal/losses.npz"; rc=$?
  echo "SHIFT rc=$rc end=$(date -u +%FT%TZ)"
fi
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed during the job"; rc=9; }
shopt -s nullglob
sha256sum -- gen/*/* bal/* out/*.npz out/*.json > products.sha256 || { echo "STOP cannot hash the outputs"; [ "$rc" -ne 0 ] || rc=9; }
echo "GIBUUC rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
