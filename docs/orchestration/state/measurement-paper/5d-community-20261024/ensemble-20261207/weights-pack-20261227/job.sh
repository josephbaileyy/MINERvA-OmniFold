#!/bin/bash
# The per-event weights of version 2 packed into the release's HDF5 files: one job on two CPU nodes, sent by submit_remote.sh.
#   job.sh <run folder> <sha256 of code/SHA256SUMS>                   the batch script
#   job.sh <run folder> <sha256 of code/SHA256SUMS> prepare|pack|verify|factors      one task per node, started below by srun
# prepare: node 0 writes the events, node 1 finds the rows of the unfoldings that have an event table of their own. pack: each node packs every second
# file, each in a process of its own. verify: each node compares the files that the OTHER node wrote with their sources, bit for bit, so nothing is
# read back from the memory of the node that wrote it. factors: node 0 puts the factors of all unfoldings into one file. Every source is compared with its sha256; those on scratch keep their access time.
# It writes into one new folder in the project space and never replaces a file. It leaves run/DONE or run/STOP; without either it was cut short.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
STORE=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261227
SHM=/dev/shm
WANT="python 3.11.14 numpy 1.26.4 h5py 3.13.0"
CAP_KIB=16777216                                   # 16 GiB of address space per process, at most 21 of them on a node with 512 GB
PW=$1; SUMS=$2; STEP=${3:-batch}
umask 027
C=$PW/code; R=$PW/run; LIST=$C/list.tsv; LIB=
say() { echo "$(date -u +%T) $*"; }
end() { [ -z "$LIB" ] || rm -rf -- "${LIB:?}"; echo "$2" >> "$R/$1"; echo "$1 $2"; echo "end=$(date -u +%FT%TZ)"; [ "$1" = DONE ] && exit 0; exit 2; }
[ "$#" -eq 2 ] || [[ $STEP =~ ^(prepare|pack|verify|factors)$ && $# -eq 3 ]] || { echo "STOP usage"; exit 2; }
[ -d "$R" ] && [ -d "$C" ] || { echo "STOP no run folder $PW"; exit 2; }
[[ $SLURM_JOB_ID =~ ^[0-9]+$ ]] || end STOP "not inside a job"
s=$(sha256sum < "$C/SHA256SUMS") && [ "${s%% *}" = "$SUMS" ] || end STOP "code/SHA256SUMS is not the submitted one"
(cd "$C" && sha256sum -c --quiet --strict SHA256SUMS) || end STOP "a file of the package differs"
unset "${!PYTHON@}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HDF5_USE_FILE_LOCKING=FALSE PYTHONUNBUFFERED=1

if [ "$STEP" = batch ]; then
  echo "host=$(hostname) job=$SLURM_JOB_ID start=$(date -u +%FT%TZ)"
  mkdir "$STORE" || end STOP "$STORE is there already, or can't be made"      # the only place where the folder is made: a second run stops here
  cp "$C/edges.npz" "$C/minos-0.npy" "$C/minos-1.npy" "$STORE/" || end STOP "the constants"
  for step in prepare pack verify factors; do
    say "$step"
    srun -N 2 -n 2 --ntasks-per-node=1 --cpus-per-task=256 --cpu-bind=none --kill-on-bad-exit=1 "$C/job.sh" "$PW" "$SUMS" "$step" || end STOP "job=$SLURM_JOB_ID $step"
  done
  files=$(tail -n +2 "$LIST" | cut -f 2 | sort -u)
  grep -h '^SAME ' "$R"/verify-?.log | awk '{print $3 "  weights/" $2}' | LC_ALL=C sort -k2 > "$R/weights.sha256"
  [ "$(awk '{print $2}' "$R/weights.sha256")" = "$(sed 's,^,weights/,' <<< "$files" | LC_ALL=C sort)" ] || end STOP "not every file was read back"
  cp "$LIST" "$STORE/list.tsv" || end STOP "the list"
  (cd "$STORE" && sha256sum list.tsv events.h5 factors.h5 edges.npz minos-0.npy minos-1.npy rows/* factor-parts/* && cat "$R/weights.sha256") > "$STORE/SHA256SUMS" || end STOP "checksums"
  cp "$STORE/SHA256SUMS" "$R/STORE.sha256" || end STOP "the copy of the checksums"
  find "$STORE" -type f -exec chmod 0440 {} + || end STOP "chmod"
  end DONE "job=$SLURM_JOB_ID files=$(wc -l <<< "$files") columns=$(tail -n +2 "$LIST" | wc -l) bytes=$(stat -c %s "$STORE"/weights/*.h5 | awk '{s += $1} END {printf "%.0f", s}')"
fi

N=$SLURM_PROCID; [[ $N =~ ^[01]$ ]] || { echo "STOP task [$N]"; exit 2; }
LIB=$(mktemp -d "$SHM/weights_pack-$SLURM_JOB_ID.XXXXXX") || { echo "STOP mktemp"; exit 2; }
trap 'rm -rf -- "${LIB:?}"' EXIT
trap 'exit 2' TERM INT
"$PY" -I -m zipfile -e "$C/h5py.whl" "$LIB" || { echo "STOP the wheel"; exit 2; }
export PYTHONPATH=$LIB
have=$("$PY" -s -B -c 'import sys, numpy, h5py; assert h5py.__file__.startswith(sys.argv[1]); print("python", sys.version.split()[0], "numpy", numpy.__version__, "h5py", h5py.__version__)' "$LIB")
[ "$have" = "$WANT" ] || { echo "STOP the Python is [$have], not [$WANT]"; exit 2; }
ulimit -v "$CAP_KIB" || { echo "STOP ulimit"; exit 2; }
read -r TSUM TABLE < "$C/central-table.txt" && [[ $TSUM =~ ^[0-9a-f]{64}$ && $TABLE == /* ]] || { echo "STOP central-table.txt"; exit 2; }
log=$R/$STEP-$N.log
case $STEP in
  prepare) if [ "$N" = 0 ]; then "$PY" -s -B "$C/pack_weights.py" events "$TABLE" "$TSUM" "$STORE"
           else "$PY" -s -B "$C/pack_weights.py" rows "$LIST" "$TABLE" "$TSUM" "$STORE"; fi > "$log" 2>&1 ;;
  factors) if [ "$N" = 0 ]; then "$PY" -s -B "$C/pack_weights.py" factors "$LIST" "$STORE"; fi > "$log" 2>&1 ;;
  *) [ "$STEP" = pack ] && half=$N || half=$((1 - N))
     tail -n +2 "$LIST" | cut -f 2 | LC_ALL=C sort -u | awk -v h="$half" 'NR % 2 == h' \
       | xargs -P 21 -I{} "$PY" -s -B "$C/pack_weights.py" "$STEP" "$LIST" "$STORE" {} > "$log" 2>&1 ;;
esac
rc=$?
echo "$STEP node $N $(hostname) rc=$rc end=$(date -u +%T)"
exit "$rc"
