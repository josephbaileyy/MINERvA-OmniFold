#!/bin/bash
# One held-then-released whole CPU node. No resubmission or production.
umask 077
export LC_ALL=C
set -o pipefail
PW=$1
PIN=$2
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
LOCAL=/tmp
GH=/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU
export HOME=/global/homes/j/josephrb
stop() { echo "STOP $*"; exit 2; }
sent() {
  local got
  got=$(sha256sum < sent.sha256) && [ "${got%% *}" = "$PIN" ] &&
    sha256sum -c --strict --quiet sent.sha256 || stop "sent files or manifest"
}
room() {
  local f
  f=$(df -Pk "$L" | awk 'NR==2 {print $4}') && echo "node free KiB=$f" &&
    [[ $f =~ ^[0-9]+$ ]] && [ "$f" -ge 20971520 ] || stop "node room"
}
[[ $PW =~ ^/pscratch/sd/j/josephrb/gibuuch-[0-9]{8}T[0-9]{6}Z$ ]] && [ ! -L "$PW" ] &&
  cd "$PW" && mkdir tmp gen || stop "job folder"
echo "job=$SLURM_JOB_ID start=$(date -u +%FT%TZ) PW=$PW"
sent
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || stop conda
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TMPDIR=$PW/tmp
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || stop python
L=$(mktemp -d "$LOCAL/chXXXXXXXX") || stop "node temp"
trap 'rm -rf -- "${L:?}"' EXIT
room
[ -x "$GH/bin/GiBUU.x" ] && [ -d "$GH/buuinput2019" ] || stop CVMFS
IN=$L/in
python3 -IB inputs.py copy "$GH/buuinput2019" "$IN" inputs-copy.sha256 || stop "inputs"
python3 -B hc_cards.py prepare "$L" || stop preflight
verify() {
  sent
  sha256sum -c --strict --quiet preflight.sha256 &&
    python3 -B hc_cards.py check "$L" || stop "card or flux changed"
}
sha256sum -- inputs-copy.sha256 gen/*/task.job "$L"/*.dat "$IN/neutrino/MINERvA_MEflux.dat" > preflight.sha256 || stop "preflight sums"
verify

task() {
  local n=$1 w=$L/$1 dest=$PW/gen/$1 rc
  mkdir "$w" || return 2
  ( export OMP_NUM_THREADS=$3 TMPDIR=$w
    source ./setup_gibuu.sh > "$dest/setup.log" 2>&1 && cd "$w" &&
      exec timeout -k 10 "$2" "$GIBUU_BIN" < "$dest/task.job" > "$dest/gibuu.log" 2>&1 )
  rc=$?
  if [ -s "$w/FinalEvents.dat" ] && [ ! -L "$w/FinalEvents.dat" ]; then
    cp "$w/FinalEvents.dat" "$dest/" || return 2
  fi
  echo "$rc" > "$dest/rc" || return 2
  echo "task=$n exit=$rc end=$(date -u +%FT%TZ)"
}
# Startup is deliberately independent of BOTH candidate files.
task 3000 300 16 && python3 -B hc_combine.py probe gen/3000 || stop startup
grep -in -m 40 'bz2\|bzip' gen/3000/gibuu.log || echo "No packed-file message in startup log"
python3 -IB inputs.py packed "$IN" inputs-copy.sha256 || stop "packed report"
verify
python3 -IB inputs.py check "$IN" inputs-copy.sha256 || stop "startup changed inputs"
room
pids=()
for n in 3001 3101 3002 3102; do
  threads=16
  [ "$n" -lt 3100 ] || threads=1
  task "$n" 1080 "$threads" & pids+=($!)
done
bad=0
for p in "${pids[@]}"; do wait "$p" || bad=1; done
[ "$bad" = 0 ] || stop "task infrastructure"
verify
python3 -IB inputs.py check "$IN" inputs-copy.sha256 || stop "inputs changed"
rc=0
python3 -B hc_combine.py report "$L" || rc=$?
verify
[ -s pilot.json ] && sha256sum -- preflight.sha256 inputs-copy.sha256 gen/*/* pilot.json > products.sha256 || stop "products"
echo "GIBUUCH rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
