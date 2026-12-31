#!/bin/bash
# The packed per-event weights of version 2, checked as a user would use them: one CPU node, sent by submit_remote.sh.
#   job.sh <run folder> <sha256 of code/SHA256SUMS> <sha256 of the packing job's SHA256SUMS>
# It reads the packed files in the project space and writes only into its run folder on scratch. In this order: newbins.py for all ten binnings;
# compare.py on all ten; an outside user's own program on all ten; check_factors.py, factors.h5 against the packing job's parts; every packed file against its
# sum, last, because it is the one step whose speed isn't known. The logs hold no value of the measurement. It leaves run/DONE or run/STOP; without either
# it was cut short. run/RESULTS says that everything before the checksums is done; then the results can go home without them, as "checksums open". A difference that compare.py finds doesn't stop the job: DONE names it, and the results go home for the strict comparison.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
STORE=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228
SHM=/dev/shm
WANT="python 3.11.14 numpy 1.26.4 h5py 3.13.0"
MANY=47; OWN=64; PER_FILE=3000                      # processes: one for each file; the outside user's program. Seconds for the checksum of one file
UNFOLDINGS=2204; EVENTS=32849103; FILES=47
BINNINGS="eavail pt_pz pt pz total q3 W eavail_q3 eavail_W sixteen"
PW=$1; SUMS=$2; STORE_SUMS=$3
umask 077
C=$PW/code; R=$PW/run; LIB=; WATCH=; OPEN=
say() { echo "$(date -u +%T) $*"; }
end() { [ -z "$WATCH" ] || kill "$WATCH" 2>/dev/null; [ -z "$LIB" ] || rm -rf -- "${LIB:?}"; echo "$2" >> "$R/$1"; echo "$1 $2"; echo "end=$(date -u +%FT%TZ)"; [ "$1" = DONE ] && exit 0; exit 2; }
[ "$#" -eq 3 ] && [ -d "$R" ] && [ -d "$C" ] || { echo "STOP usage, or no run folder"; exit 2; }
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || end STOP "not inside a job"
trap 'end STOP "${OPEN}signal"' TERM INT
s=$(sha256sum < "$C/SHA256SUMS") && [ "${s%% *}" = "$SUMS" ] || end STOP "code/SHA256SUMS is not the submitted one"
(cd "$C" && sha256sum -c --quiet --strict SHA256SUMS) || end STOP "a file of the package differs"
unset "${!PYTHON@}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HDF5_USE_FILE_LOCKING=FALSE PYTHONUNBUFFERED=1
echo "host=$(hostname) job=$SLURM_JOB_ID start=$(date -u +%FT%TZ)"
mkdir "$R/pkg" "$R/theirs" || end STOP "this job has run already"
LIB=$(mktemp -d "$SHM/weights_check-$SLURM_JOB_ID.XXXXXX") || { LIB=; end STOP "mktemp"; }
"$PY" -I -m zipfile -e "$C/h5py.whl" "$LIB" || end STOP "the wheel"
export PYTHONPATH=$LIB
have=$("$PY" -s -B -c 'import sys, numpy, h5py; assert h5py.__file__.startswith(sys.argv[1]); print("python", sys.version.split()[0], "numpy", numpy.__version__, "h5py", h5py.__version__)' "$LIB")
[ "$have" = "$WANT" ] || end STOP "the Python is [$have], not [$WANT]"
# the package as a user has it: the large files by link, the small ones from this job's folder
ln -s "$STORE/events.h5" "$STORE/factors.h5" "$STORE/weights" "$C/constants.json" "$C/comparison" "$R/pkg/" || end STOP "the links"
s=$(sha256sum < "$STORE/SHA256SUMS") && [ "${s%% *}" = "$STORE_SUMS" ] || end STOP "the folder's SHA256SUMS is not the one that came home"
cp "$STORE/SHA256SUMS" "$R/store.sha256" || end STOP "the copy of the checksums"
names=$(cd "$STORE" && find . -type f ! -name SHA256SUMS | cut -c3- | LC_ALL=C sort) && [ "$names" = "$(cut -c67- "$R/store.sha256" | LC_ALL=C sort)" ] || end STOP "the folder holds other files than the packing job left"

memory() { local m=0 n; while :; do n=$(cat /proc/[0-9]*/smaps_rollup 2>/dev/null | awk '/^Pss:/ {s += $2} END {print s + 0}'); [ "$n" -le "$m" ] || { m=$n; echo "$m" > "$1"; }; sleep 2; done; }
newbins() {   # newbins <binning> <processes>: one result, its log, its time and the largest memory of all processes together
  local how t0=$SECONDS rc
  [ "$1" = sixteen ] && how=(--sixteen) || how=(--edges "$C/comparison/$1.json")
  memory "$R/memory-$1.txt" & WATCH=$!
  "$PY" -s -B "$C/newbins.py" "$R/pkg" "${how[@]}" --processes "$2" --out "$R/theirs/$1.npz" > "$R/newbins-$1.log" 2>&1; rc=$?
  kill "$WATCH"; wait "$WATCH" 2>/dev/null; WATCH=
  say "newbins $1: rc=$rc, $2 processes, $((SECONDS - t0)) s, at most $(( $(cat "$R/memory-$1.txt" 2>/dev/null || echo 0) / 1024 )) MiB"
  return "$rc"
}
for b in $BINNINGS; do newbins "$b" "$MANY" || end STOP "newbins.py $b"; done
different=
for b in $BINNINGS; do
  "$PY" -s -B "$C/compare.py" "$R/theirs/$b.npz" "$C/comparison/$b.npz" > "$R/compare-$b.log" 2>&1; rc=$?
  case $rc in 0) ;; 1) different+=" $b" ;; *) end STOP "compare.py $b" ;; esac
  grep -qE '^(the same as|DIFFERENT from) our result$' "$R/compare-$b.log" || end STOP "compare.py $b gave no answer"
  say "compare $b: $(tail -n 1 "$R/compare-$b.log")"
done
t0=$SECONDS
"$PY" -s -B "$C/ownbins.py" "$R/pkg" --binnings "$C/comparison" --out "$R/own" --processes "$OWN" --unfoldings "$UNFOLDINGS" --events "$EVENTS" > "$R/ownbins.log" 2>&1 || end STOP "ownbins.py"
say "ownbins: $((SECONDS - t0)) s"
(cd "$R" && LC_ALL=C sha256sum theirs/*.npz own/*) > "$R/products.sha256" && [ "$(grep -c '  theirs/' "$R/products.sha256")" -eq 10 ] && [ "$(grep -c '  own/.*[.]npz$' "$R/products.sha256")" -eq 10 ] \
  || end STOP "the results aren't ten and ten"
t0=$SECONDS
"$PY" -s -B "$C/check_factors.py" "$STORE/factors.h5" "$STORE/factor-parts" "$UNFOLDINGS" "$FILES" > "$R/factors.log" 2>&1 || end STOP "check_factors.py"
say "factors: $(tail -n 1 "$R/factors.log"), $((SECONDS - t0)) s"
echo "job=$SLURM_JOB_ID different:${different:- none}" > "$R/RESULTS" || end STOP "run/RESULTS"
OPEN="checksums: "; t0=$SECONDS
"$PY" -s -B "$C/check_sums.py" "$STORE" "$R/store.sha256" "$MANY" "$PER_FILE" > "$R/sums.log" 2>&1 || end STOP "$OPEN$(tail -n 1 "$R/sums.log")"
say "sums: $(tail -n 1 "$R/sums.log"), $((SECONDS - t0)) s"
end DONE "job=$SLURM_JOB_ID different:${different:- none}"
