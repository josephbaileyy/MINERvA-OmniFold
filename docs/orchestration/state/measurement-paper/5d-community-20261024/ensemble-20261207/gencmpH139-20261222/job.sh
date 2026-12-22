#!/bin/bash
# The generator records' hydrogen half at DEF 139 (gencmpH139-20261222): job.sh <PW>. One short debug node on m3246_g; it uses
# no GPU (the director, 2026-12-15: critical-path jobs leave the m3246 CPU allocation). It writes only under <PW>.
# The NuWro environment and the root call are order 3's (eav139_order3.sbatch): its shim, its probe-by-output rule.
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
MC=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3
export HOME=/global/homes/j/josephrb
[[ $PW =~ ^/pscratch/sd/j/josephrb/gencmpH139-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
cd "$PW" && mkdir tmp env env/compat env/nuwro out || { echo "STOP $PW/tmp"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; exit 2; }

py() {   # py <hyd139.py arguments>: one step in the env the 135 run and order 3 used
  ( hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
    unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
    export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8 TMPDIR=$PW/tmp
    [ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
    exec python3 -B hyd139.py "$PW" "$@" )
  local rc=$?
  echo "STEP $* rc=$rc $(date -u +%FT%TZ)"
  return "$rc"
}
shim() {   # shim NAME TARGET [SHA256]
  [ -z "${3:-}" ] || [ "$(sha256sum < "$2" | cut -c1-64)" = "$3" ] || { echo "STOP shim $2"; return 1; }
  ln -s "$2" "env/compat/$1" || { echo "STOP shim $1"; return 1; }
}
one() {    # one MACRO INPUT OUTPUT: root's rc alone proves nothing, so the log and the output decide
  mkdir -p "${3%/*}" || return 1
  [ ! -e "$3" ] || { echo "STOP $3 exists"; return 1; }
  root -n -l -b -q "$1(\"$2\",\"$3\")" > "$3.log" 2>&1 || { echo "STOP root rc=$? on $2"; return 1; }
  grep -q -E 'Failed to call|cannot open shared object|Failed to load library|unresolved while linking' "$3.log"
  [ "$?" = 1 ] && grep -q '^nuwro_to_flat_5d: wrote ' "$3.log" && [ -s "$3" ] || { echo "STOP root did not write $3 (see its log)"; return 1; }
}
flatten() {   # both macros over the 30 staged event files, ten root processes at a time
  export TMPDIR=$PW/tmp GENIE_COMPAT=$PW/env/compat
  source "$PW/env/nuwro/setup_nuwro.sh" > env/nuwro/setup.log 2>&1 || { echo "STOP setup_nuwro.sh failed"; return 1; }
  command -v root > /dev/null || { echo "STOP no root after setup_nuwro.sh"; return 1; }
  local d f p pids=() bad=0 n=0
  for d in 135 139; do
    for f in stage/H_*/c*/a*/nuwro.root; do
      n=$((n + 1)); f=${f#stage/}
      one "$PW/macro$d/nuwro_to_flat_5d.C" "$PW/stage/$f" "$PW/flat$d/${f%nuwro.root}flat5d.root" & pids+=($!)
      if [ "${#pids[@]}" -eq 10 ]; then for p in "${pids[@]}"; do wait "$p" || bad=1; done; pids=(); fi
    done
  done
  for p in "${pids[@]}"; do wait "$p" || bad=1; done
  [ "$n" -eq 60 ] || { echo "STOP $n flattenings, not 60"; bad=1; }
  echo "FLATTEN n=$n bad=$bad $(date -u +%FT%TZ)"
  return "$bad"
}
main() {
  py stage || return
  shim libssl.so.10 "$MC/usr/lib64/libssl.so.1.0.1e" 09014658ec1cf8732017a140682980df6c1b864000d03785d0190b9c159e36b8 || return 2
  shim libcrypto.so.10 "$MC/usr/lib64/libcrypto.so.1.0.1e" e2d490bd55499035af622d53386ea8a45601f4d62747a495a2e657df6ca73c1b || return 2
  local l rc=0
  for l in usr/lib64/libpcreposix.so.0 usr/lib64/libpcreposix.so.0.0.0 lib64/libpcre.so.0 lib64/libpcre.so.0.0.1; do
    [ ! -e "$MC/$l" ] || shim "${l##*/}" "$MC/$l" || return 2
  done
  cp setup_nuwro.sh env/nuwro/setup_nuwro.sh || return 2
  ( flatten ) || return 3
  py flats || return
  py gen 135 || return                 # each 135 record first; a failure stops the 139 step that rests on it
  py gen 139 || return
  py alt 135 && py alt 139 || rc=$?
  py genie 135 && py genie 139 || rc=$?
  return "$rc"
}
main
rc=$?
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed during the job"; rc=9; }
find out -type f \( -name '*.npz' -o -name '*.json' \) -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > out.sha256 || rc=9
[ -s out.sha256 ] || { echo "STOP no outputs"; [ "$rc" -ne 0 ] || rc=9; }
echo "GENCMPH139 rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
