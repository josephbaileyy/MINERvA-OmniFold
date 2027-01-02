#!/bin/bash
# One held-then-released whole CPU node. One production allocation. No resubmission.
umask 077
export LC_ALL=C
set -o pipefail
set -o noclobber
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
free_kib() {
  df -Pk "$1" | awk 'NR==2 && $4~/^[0-9]+$/ {print $4; ok=1} END {exit !ok}'
}
quota_kib() {
  lfs quota -q -u josephrb /pscratch | awk '
    NR==1 && $2~/^[0-9]+$/ && $3~/^[0-9]+$/ {printf "%.0f",$3-$2; ok=1}
    END {exit !ok}'
}
absent() {
  local f
  for f; do
    [ ! -e "$f" ] && [ ! -L "$f" ] || return 1
  done
}
[[ $PW =~ ^/pscratch/sd/j/josephrb/gibuuchprod-[0-9]{8}T[0-9]{6}Z$ ]] && [ ! -L "$PW" ] &&
  cd "$PW" && mkdir tmp gen || stop "job folder"
absent preflight.sha256 products.sha256 pilot_gate.json production.json inputs-copy.sha256 wave_resources.jsonl ||
  stop "existing job output"
exec 3> wave_resources.jsonl || stop "resource journal"
echo "job=$SLURM_JOB_ID start=$(date -u +%FT%TZ) PW=$PW"
sent
df -PT "$LOCAL" || stop "node temporary filesystem type"
awk '/^MemTotal:/ {print; ok=1} END {exit !ok}' /proc/meminfo || stop "node MemTotal"
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || stop conda
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TMPDIR=$PW/tmp
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || stop python
gate_rc=0
python3 -B pilot_gate.py || gate_rc=$?
if [ "$gate_rc" = 5 ]; then
  echo "GIBUUCHPROD rc=5 fine pilot gate failed"
  exit 5
fi
[ "$gate_rc" = 0 ] || stop "fine pilot gate infrastructure"
L=$(mktemp -d "$LOCAL/chXXXXXXXX") || stop "node temp"
trap 'rm -rf -- "${L:?}"' EXIT
python3 -B production.py ready >/dev/null || stop "production settings"
[ "$(nproc)" -ge 256 ] || stop "node CPU count"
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
  local n=$1 w=$L/$1 dest=$PW/gen/$1 rc runner kb peak=0 rss elapsed kept
  mkdir "$w" || return 2
  ( exec 3>&-
    unset OMP_PLACES OMP_PROC_BIND OMP_THREAD_LIMIT OMP_DYNAMIC
    export OMP_NUM_THREADS=$3 TMPDIR=$w
    source ./setup_gibuu.sh > "$dest/setup.log" 2>&1 && cd "$w" &&
      exec /usr/bin/time -q -f '%M %e' -o "$w/task-time" \
        timeout -k 10 "$2" "$GIBUU_BIN" < "$dest/task.job" > "$dest/gibuu.log" 2>&1 ) &
  runner=$!
  while kill -0 "$runner" 2>/dev/null; do
    kb=$(du -sk "$w" 2>/dev/null | awk '{print $1}')
    [[ $kb =~ ^[0-9]+$ ]] && [ "$kb" -gt "$peak" ] && peak=$kb
    sleep 0.2
  done
  wait "$runner"
  rc=$?
  kb=$(du -sk "$w" | awk '{print $1}') && [[ $kb =~ ^[0-9]+$ ]] || return 2
  [ "$kb" -gt "$peak" ] && peak=$kb
  if [ -s "$w/FinalEvents.dat" ] && [ ! -L "$w/FinalEvents.dat" ]; then
    cat -- "$w/FinalEvents.dat" > "$dest/FinalEvents.dat" || return 2
  fi
  echo "$rc" > "$dest/rc" || return 2
  read -r rss elapsed < "$w/task-time" || return 2
  kept=$(du -sk "$dest" | awk '{print $1}') && [[ $kept =~ ^[0-9]+$ ]] || return 2
  printf '%s %s %s %s\n' "$rss" "$peak" "$kept" "$elapsed" > "$dest/resources.txt" || return 2
  rm -rf -- "$w" || return 2
  echo "task=$n exit=$rc end=$(date -u +%FT%TZ)"
}
wave_stop() {
  echo "GIBUUCHPROD rc=6 $*"
  exit 6
}
schedule=$(python3 -B production.py waves) || stop schedule
bad=0
while read -r target limit threads names; do
  read -r -a wave <<< "$names"
  first=${wave[0]}
  for n in "${wave[@]}"; do
    d=$PW/gen/$n
    [ -d "$d" ] && [ ! -L "$d" ] &&
      absent "$d/FinalEvents.dat" "$d/gibuu.log" "$d/setup.log" "$d/rc" "$d/resources.txt" ||
      stop "existing output for task $n"
  done
  node=$(free_kib "$L") && target_free=$(free_kib "$PW") && quota=$(quota_kib) &&
    mem=$(awk '/^MemAvailable:/ && $2~/^[0-9]+$/ {print $2; ok=1} END {exit !ok}' /proc/meminfo) ||
    wave_stop "cannot read free memory or space for wave $first"
  python3 -B wave_resources.py before "$target" "$first" "$L" "$node" "$mem" "$target_free" "$quota" >&3 ||
    wave_stop "next wave $first does not fit"
  pids=()
  for n in "${wave[@]}"; do
    task "$n" "$limit" "$threads" & pids+=($!)
  done
  for p in "${pids[@]}"; do wait "$p" || bad=1; done
  python3 -B wave_resources.py after "$target" "$first" "$L" "${wave[@]:1}" >&3 || wave_stop "wave $first resource observation"
done <<< "$schedule"
python3 -B wave_resources.py final - - "$L" >&3 || wave_stop "temporary task files remain after final wave"
exec 3>&-
python3 -IB inputs.py packed "$IN" inputs-copy.sha256 || stop "packed report"
verify
python3 -IB inputs.py check "$IN" inputs-copy.sha256 || stop "inputs changed"
rc=0
python3 -B diagnostics.py "$L" || rc=$?
verify
[ -s production.json ] && sha256sum -- preflight.sha256 inputs-copy.sha256 pilot_gate.json wave_resources.jsonl gen/*/* production.json > products.sha256 || stop "products"
[ "$bad" = 0 ] || rc=4
echo "GIBUUCHPROD rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
