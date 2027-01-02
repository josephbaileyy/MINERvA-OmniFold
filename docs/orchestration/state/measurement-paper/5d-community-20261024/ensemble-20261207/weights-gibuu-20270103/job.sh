#!/bin/bash
# GiBUU's column of the packed per-event weights, made again with the corrected starting shape: one CPU node, sent by submit_remote.sh.
#   job.sh <run folder> <sha256 of code/SHA256SUMS> <sha256 of the packing job's SHA256SUMS>
# 1. The control: the old run, repeated beside the corrected one, has the packed column's weights bit for bit. If not, nothing is made.
# 2. pack_weights.py of the packing makes starting-shapes.h5 and factors.h5 again in the run folder on scratch, and reads them back against their sources.
# 3. Only gibuu changed, in both files, bit for bit. Then both files go into ONE new folder in the project space and are read there again.
# 4. The check of December 2026 on the package as a user will have it, the two new files among the old ones: newbins.py and the outside user's program in
#    ten binnings, check_factors.py, and last every packed file against its sum. The comparison with our own covariances is made at home.
# The packing job's folder is only read. The logs hold no value of the measurement. It leaves run/DONE or run/STOP; without either it was cut short. run/RESULTS
# says that everything before the checksums is done; then the results can go home without them, as "checksums open".
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
STORE=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228
NEW=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-gibuu-20270103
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
LIB=$(mktemp -d "$SHM/weights_gibuu-$SLURM_JOB_ID.XXXXXX") || { LIB=; end STOP "mktemp"; }
"$PY" -I -m zipfile -e "$C/h5py.whl" "$LIB" || end STOP "the wheel"
export PYTHONPATH=$LIB
have=$("$PY" -s -B -c 'import sys, numpy, h5py; assert h5py.__file__.startswith(sys.argv[1]); print("python", sys.version.split()[0], "numpy", numpy.__version__, "h5py", h5py.__version__)' "$LIB")
[ "$have" = "$WANT" ] || end STOP "the Python is [$have], not [$WANT]"
s=$(sha256sum < "$STORE/SHA256SUMS") && [ "${s%% *}" = "$STORE_SUMS" ] || end STOP "the folder's SHA256SUMS is not the one that came home"
cp "$STORE/SHA256SUMS" "$R/store.sha256" || end STOP "the copy of the checksums"
names=$(cd "$STORE" && find . -type f ! -name SHA256SUMS | cut -c3- | LC_ALL=C sort) && [ "$names" = "$(cut -c67- "$R/store.sha256" | LC_ALL=C sort)" ] || end STOP "the folder holds other files than the packing job left"

run() {   # run <log> <program and arguments>: its last line goes into the job's log
  local log=$R/$1 t0=$SECONDS; shift
  "$PY" -s -B "$@" > "$log" 2>&1 || end STOP "$(basename "$1") $2: $(tail -n 1 "$log")"
  say "$(basename "$1") $2: $(tail -n 1 "$log"), $((SECONDS - t0)) s"
}
F=starting-shapes.h5; W=$R/work
# the packed files that this job builds on, at their sums. check_sums.py reads in large pieces: sha256sum is very slow on the project space (December 2026)
grep -xE "[0-9a-f]{64}  (list[.]tsv|events[.]h5|factors[.]h5|edges[.]npz|weights/$F|factor-parts/.*)" "$R/store.sha256" > "$R/used.sha256"
[ "$(wc -l < "$R/used.sha256")" -eq $((FILES + 5)) ] || end STOP "the packing job's list of checksums"
run used.log "$C/check_sums.py" "$STORE" "$R/used.sha256" 8 "$PER_FILE"
read -r RSUM RTABLE REPEAT < "$C/repeat.txt" && [[ $RSUM =~ ^[0-9a-f]{64}$ && $RTABLE =~ ^[0-9a-f]{64}$ && $REPEAT == /* ]] || end STOP "repeat.txt"
GSUM=$(tail -n 1 "$C/row.tsv" | cut -f 5) && [[ $GSUM =~ ^[0-9a-f]{64}$ ]] || end STOP "row.tsv"
run control.log "$C/gibuu_column.py" control "$STORE/weights/$F" "$REPEAT" "$RSUM" "$RTABLE"
IFS=$'\t' read -r _ _ _ GFILE _ <<< "$(tail -n 1 "$C/row.tsv")"
run counts.log "$C/gibuu_column.py" counts "$GFILE" "$GSUM" "$STORE/events.h5"
mkdir "$W" "$W/weights" "$W/factor-parts" && ln -s "$STORE/events.h5" "$STORE/edges.npz" "$W/" || end STOP "the work folder"
for p in "$STORE"/factor-parts/*; do [ "${p##*/}" = "$F.npz" ] || ln -s "$p" "$W/factor-parts/" || end STOP "the links to the parts"; done
run list.log "$C/gibuu_column.py" list "$STORE/list.tsv" "$C/row.tsv" "$W/list.tsv"
run pack.log "$C/pack_weights.py" pack "$W/list.tsv" "$W" "$F"
run verify.log "$C/pack_weights.py" verify "$W/list.tsv" "$W" "$F"
run make-factors.log "$C/pack_weights.py" factors "$W/list.tsv" "$W"
run others.log "$C/gibuu_column.py" others "$STORE/weights/$F" "$W/weights/$F" "$STORE/factors.h5" "$W/factors.h5" "$GSUM"
run factors.log "$C/check_factors.py" "$W/factors.h5" "$W/factor-parts" "$UNFOLDINGS" "$FILES"
MADE="factor-parts/$F.npz factors.h5 list.tsv weights/$F"
(cd "$W" && for f in $MADE; do s=$(dd if="$f" bs=4M status=none | sha256sum) && echo "${s%% *}  $f" || exit 1; done) > "$R/new.sha256" && [ "$(wc -l < "$R/new.sha256")" -eq 4 ] || end STOP "the checksums of the new files"
(umask 027; mkdir "$NEW" && mkdir "$NEW/weights" "$NEW/factor-parts" && for f in $MADE; do cp "$W/$f" "$NEW/$f" || exit 1; done && cp "$R/new.sha256" "$NEW/SHA256SUMS") || end STOP "$NEW is there already, or can't be written"
run new-sums.log "$C/check_sums.py" "$NEW" "$R/new.sha256" 4 "$PER_FILE"
find "$NEW" -type f -exec chmod 0440 {} + || end STOP "chmod"
(cd "$NEW" && stat -c '%s %n' $MADE) > "$R/new.sizes" || end STOP "the sizes of the new files"
say "made: 4 files in $NEW"
# the package as a user will have it: links to the large files, the two new ones among them, and the small ones from this job's folder
mkdir "$R/pkg/weights" && ln -s "$STORE/events.h5" "$NEW/factors.h5" "$C/constants.json" "$R/pkg/" && ln -s "$NEW/weights/$F" "$R/pkg/weights/" || end STOP "the links"
for p in "$STORE"/weights/*; do [ "${p##*/}" = "$F" ] || ln -s "$p" "$R/pkg/weights/" || end STOP "the links to the weights"; done
[ "$(find "$R/pkg/weights" -type l | wc -l)" -eq "$FILES" ] || end STOP "the package hasn't $FILES files of weights"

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
t0=$SECONDS
"$PY" -s -B "$C/ownbins.py" "$R/pkg" --binnings "$C/comparison" --out "$R/own" --processes "$OWN" --unfoldings "$UNFOLDINGS" --events "$EVENTS" > "$R/ownbins.log" 2>&1 || end STOP "ownbins.py"
say "ownbins: $((SECONDS - t0)) s"
(cd "$R" && LC_ALL=C sha256sum theirs/*.npz own/*) > "$R/products.sha256" && [ "$(grep -c '  theirs/' "$R/products.sha256")" -eq 10 ] && [ "$(grep -c '  own/.*[.]npz$' "$R/products.sha256")" -eq 10 ] \
  || end STOP "the results aren't ten and ten"
echo "job=$SLURM_JOB_ID new=$NEW" > "$R/RESULTS" || end STOP "run/RESULTS"
OPEN="checksums: "; t0=$SECONDS
"$PY" -s -B "$C/check_sums.py" "$STORE" "$R/store.sha256" "$MANY" "$PER_FILE" > "$R/sums.log" 2>&1 || end STOP "$OPEN$(tail -n 1 "$R/sums.log")"
say "sums: $(tail -n 1 "$R/sums.log"), $((SECONDS - t0)) s"
end DONE "job=$SLURM_JOB_ID new=$NEW"
