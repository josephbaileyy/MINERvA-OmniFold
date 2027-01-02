#!/bin/bash
#SBATCH --job-name=stepa_tables2
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=256
#SBATCH --time=03:30:00
#SBATCH --no-requeue
#SBATCH --signal=B:TERM@180
# Steps 0 and A of the rerun on MINERvA's new event files: the tables, old and new, one per event file.  job.sh <code folder> <commit>, one whole CPU node.  In order:
#   1 the sent files, MINERvA's pinned sources, the parameter folder, our own files' access times     2 MINERvA's store answers
#   3 the build; beside it slim copies of the chosen new files into memory, five from afar at once
#   4 period 1L, old and new, alone: tables, and version 2's ordinary run from the same files, which has to agree
#   5 the other 11 periods, old and new, side by side     6 every table there, or its old file named as one without exposure; our own files' times and the protected flux file's times unchanged
# Beside step 5, without deciding anything: one old simulation file with all weight variations, for its time and for the columns that a whole file uses.
# The log has names, times, pass or fail, never how many events there are. The tables and the counts stay in W; comparing old with new is another job with its own signature.
umask 077
# --- environment-bound constants (the test rewrites only this block)
P=/pscratch/sd/j/josephrb
HOME_N=/global/homes/j/josephrb
PY=$HOME_N/.conda/envs/omnifold_py310/bin/python3
SHM=/dev/shm
DOORS="root://fndca1.fnal.gov:1095/ root://fndcadoor.fnal.gov:1095/"
FLUX_SHA=e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2   # the protected flux file
SETUP_SHA=ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48
PATCHED=07445f7505082aa8503e6c967e8b32df2a133c6c9b4021fb1baf5ec34a88b2fa    # runEventLoopOmniFold.cpp after both patches
NEED_SHM_KIB=104857600                                                      # 100 GiB free in /dev/shm
T_SLIM=1200; T_RUN=9000; AT_ONCE=5                                          # seconds for a slim copy and for a run; copies from the store at once
# --- end of the block
REST="1A 1B 1C 1D 1E 1F 1G 1M 1N 1O 1P"
W=$P/stepa-t2
CODE=$1; M=$2
CANON=$P/MINERvA-OmniFold; SRC=$CANON/MINERvA101/MINERvA-101-Cross-Section; OPT=$CANON/MINERvA101/opt; PARAMS=$OPT/etc/MParamFiles
OURS=$P/minerva/minerva_large_files/                                        # opened without moving the access times
PKG=$CODE/docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/step-a
READ=${PKG%/*}/read-test                                                    # step P's tools, unchanged
STORE=/pnfs/fnal.gov/usr/minerva/persistent/OpenData
PY_WANT="python 3.10.19 numpy 2.2.6 uproot 5.6.9 awkward 2.8.11"
T=$SHM/stepa-${SLURM_JOB_ID:-0}; OWN=$T/MParamFiles; NEW=$T/new
py() { env -u PYTHONPATH -u PYTHONHOME -u LD_LIBRARY_PATH OPENBLAS_NUM_THREADS=2 "$PY" -I -B "$@"; }
flux() { py "$READ/private_params.py" "$1" "$PARAMS" "$OWN" "$FLUX_SHA" "$W/flux-times.json"; }
MADE=
tree() { local c; for c in $(pgrep -P "$1"); do tree "$c"; kill "$c" 2>/dev/null; done; }      # everything that this job has started
finish() {   # finish <code> <word>: end the children, look at the times once more, empty the memory folder
  trap '' TERM INT HUP
  local rc=$1 word=$2; tree $$; wait
  [ ! -e "$W/flux-times.json" ] || flux check || { rc=2; word=STOP; }
  [ ! -e "$W/our-times.json" ] || py "$PKG/tables.py" times "$PKG/files.tsv" "$W/our-times.json" || { rc=2; word=STOP; }
  [ -z "$MADE" ] || { cd / && rm -rf -- "${T:?}"; [ ! -e "$T" ] || echo "MEMORY FOLDER STILL THERE: $T on $(hostname)"; }
  echo "STEPA rc=$rc $word end=$(date -u +%FT%TZ)"; exit "$rc"
}
stop() { echo "STOP $*"; finish 2 STOP; }
trap 'echo "STOP signal (time limit or cancelled)"; finish 2 STOP' TERM INT HUP
held() {   # held <name> <command>: its words stay in $W/why, because they can hold numbers of events; the log gets its fixed code words, which have no digits
  local n=$1 rc; shift
  "$@" > "$W/why/$n.txt" 2>&1; rc=$?
  { grep -xE 'CODE [a-z-]+' "$W/why/$n.txt" || { [ $rc = 0 ] || echo "CODE no-code-word"; }; } | sort -u | sed "s/\$/ in $n/"
  return $rc
}
bg() { "$@" & wait $!; }                              # a signal is heard at once, not after the command
say() { echo "-- $* $(date -u +%H:%M:%SZ)"; }
[ "$#" -eq 2 ] && [ -d "$W" ] && [ ! -L "$W" ] && [ -z "$(ls -A "$W")" ] || { echo "STOP $W is not there, or not empty"; exit 2; }
export HOME=$HOME_N
mkdir "$W/why" "$W/no-exposure" "$W/evlogs" "$W/build" "$W/counts" "$W/tables" "$W/tables/A" "$W/tables/step0" && mkdir "$T" || { echo "STOP mkdir"; exit 2; }
MADE=1
mkdir "$NEW" || stop "mkdir in the memory folder"
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} cpus=$(nproc) start=$(date -u +%FT%TZ) M=$M"
# 1. what is read before anything from outside
h=$(git -C "$CODE" rev-parse HEAD) && st=$(git -C "$CODE" status --porcelain) && [ "$h" = "$M" ] && [ -z "$st" ] || stop "the code copy is not clean at $M"
( cd "$PKG" && sha256sum -c --quiet --strict PACKAGE.sha256 ) || stop "a file of the package has another sum"
while read -r want f; do [ "$(sha256sum < "$SRC/$f" | cut -c1-64)" = "$want" ] || stop "$f isn't the pinned source"; done < "$PKG/sources.sha256"
[ "$(sha256sum < "$CANON/setup_salloc_env.sh" | cut -c1-64)" = "$SETUP_SHA" ] || stop "the setup script is not the committed one"
v=$(py -c 'import sys, numpy, uproot, awkward; print("python", sys.version.split()[0], "numpy", numpy.__version__, "uproot", uproot.__version__, "awkward", awkward.__version__)') || stop "python doesn't import uproot"
[ "$v" = "$PY_WANT" ] || stop "another python environment: $v"
free=$(df --output=avail -k "$SHM" | tail -n 1) && [ "$free" -ge "$NEED_SHM_KIB" ] || stop "only [$free] KiB free in $SHM"
py "$PKG/tables.py" times "$PKG/files.tsv" "$W/our-times.json" || stop "one of our event files isn't there"
flux make || stop "no private parameter folder"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE
source "$CANON/setup_salloc_env.sh" > "$W/build/setup.txt" 2>&1
unset CODEX_HOME
[ "${MPARAMFILESROOT:-$PARAMS}" -ef "$PARAMS" ] && [ "${MPARAMFILES:-$PARAMS/data}" -ef "$PARAMS/data" ] || stop "the environment has another parameter folder"
export TMPDIR=$T MPARAMFILESROOT=$OWN MPARAMFILES=$OWN/data PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1
for v in $(compgen -e | grep '^MNV101_'); do unset "$v"; done
for c in xrdfs cmake make gcc python3; do command -v "$c" > /dev/null || stop "no $c in the environment"; done
gcc -shared -fPIC -O2 -o "$T/noatime.so" "$PKG/noatime.c" -ldl || stop "the access-time helper doesn't build"
say "1 checks done"
# 2. the store
DOOR=
for d in $DOORS; do
  bg timeout 120 xrdfs "${d%/}" ls "$STORE" > "$T/ls.txt" 2>&1 && { DOOR=$d; break; }
  echo "no answer from $d: $(tail -n 1 "$T/ls.txt" | cut -c1-200)"
done
[ -n "$DOOR" ] || { echo "NOT REACHED: this computing node gets no answer from MINERvA's store"; finish 4 "NOT REACHED"; }
say "2 store reached through $DOOR"
# 3. the build, and beside it the slim copies
build() {
  rsync -a --exclude build --exclude 'build.*' "$SRC/" "$T/src/" && cp "$PKG/StepATables.h" "$T/src/event/" \
    && (cd "$T/src" && patch -p1 --forward --fuzz=0 < "$PKG/stepa.patch" && patch -p1 --forward --fuzz=0 < "$READ/columns.patch") || return 1
  [ "$(sha256sum < "$T/src/runEventLoopOmniFold.cpp" | cut -c1-64)" = "$PATCHED" ] || { echo "the patched program isn't the reviewed one"; return 1; }
  local c=$OPT/lib/cmake; mkdir "$T/bld" && cd "$T/bld" && cmake ../src -DCMAKE_INSTALL_PREFIX="$T/opt" -DMAT_DIR="$c/MAT" -DMAT-MINERvA_DIR="$c/MAT-MINERvA" -DUnfoldUtils_DIR="$c/UnfoldUtils" \
    -DGENIEXSecExtract_DIR="$c/GENIEXSecExtract" && make -j 16 runEventLoopOmniFold
}
build > "$W/build/build.log" 2>&1 & B=$!
slim() {   # slim <name> <sample> <bytes> <path>: a second try if the first breaks off, because the store is far away
  local n=$1 k size why
  size=$(timeout 120 xrdfs "${DOOR%/}" stat "$4" 2>/dev/null | awk '$1 == "Size:" {print $2}')
  [ "$size" = "$3" ] || { echo "SLIM $n: the store says [$size] bytes, the list of 1 January $3"; return 1; }
  for k in 1 2; do
    rm -f -- "${NEW:?}/${n:?}.root"
    why=$W/why/slim-$n-$k.txt
    timeout -k 10 $T_SLIM python3 -B "$PKG/slim.py" "$READ/rootio.py" "$DOOR$4" "$PKG/columns.json" "$2" "$NEW/$n.root" > "$why" 2>&1 && grep -q '^WHOLE ' "$why" && ! grep -q '^Error in <' "$why" && return 0
    echo "SLIM $n, try $k, failed: $(grep -q ' rows, not ' "$why" && echo number-of-rows || { grep -qE 'has the trees|has no column' "$why" && echo trees-or-columns || { grep -q 'the copy: ' "$why" && echo writing || echo other; }; })"
  done; return 1
}
t0=$SECONDS
lane() {   # lane <k>: every AT_ONCE-th new file, one after the other; so at most AT_ONCE files are read from the store at once
  local i=0 name version sample bytes path
  while IFS=$'\t' read -r name version sample _ _ bytes path _; do
    [ "$version" = new ] || continue
    [ $((i++ % AT_ONCE)) -ne "$1" ] || slim "$name" "$sample" "$bytes" "$path" < /dev/null || return 1
  done < "$PKG/files.tsv"
}
S=(); for ((k = 0; k < AT_ONCE; k++)); do lane $k & S+=($!); done
bad=0; for p in "${S[@]}"; do wait "$p" || bad=1; done
n=$(awk -F'\t' '$2 == "new"' "$PKG/files.tsv" | wc -l)
[ $bad = 0 ] && [ "$(find "$NEW" -name '*.root' | wc -l)" = "$n" ] || stop "a slim copy"
echo "SLIM: $n new files there"; echo "slim copies: $((SECONDS - t0)) s, $(du -sk "$NEW" | cut -f1) KiB" > "$W/why/sizes.txt"
wait $B || { tail -n 20 "$W/build/build.log" | sed 's/^/BUILD| /'; stop "the build failed; no event was read"; }
BIN=$T/bld/runEventLoopOmniFold; [ -x "$BIN" ] || stop "no program after the build"
PROG=$(sha256sum < "$BIN" | cut -c1-64)
say "3 program $PROG and slim copies there"
# 4. and 5. the event program
ev() {   # ev <run folder> <log name> <output> [VARIABLE=value ...]: the event program on data.txt and mc.txt of that folder
  local d=$1 n=$2 o=$3 rc t1=$SECONDS; shift 3
  cd "$d" || return 1
  env OMP_NUM_THREADS=1 STEPA_NOATIME="$OURS" LD_PRELOAD="$T/noatime.so" "$@" timeout -k 10 $T_RUN "$BIN" data.txt mc.txt > "$W/evlogs/$n.log" 2>&1; rc=$?
  echo "RUN $n rc=$rc"; echo "$n $((SECONDS - t1)) s" >> "$W/why/seconds.txt"      # old beside new, the seconds would hint at the number of events
  # the library only says "Can't find branch" when a later file lacks a column, and goes on with the values of the file before: that stops here also after a good end
  [ $rc = 0 ] && [ -s "$o" ] && ! grep -qF "Can't find" "$W/evlogs/$n.log" && return 0
  local w; for w in "STEP A" "Can't find" Bailing Error error terminate "No such" Invalid; do ! grep -qF "$w" "$W/evlogs/$n.log" || echo "CODE its log says: $w, in $n"; done
  return 1
}
one() {   # one <version> <period> [check]: the tables of a period, and for check version 2's ordinary run beside them
  local d=$T/$1-$2 x=0
  mkdir "$d" "$d/o" && py "$PKG/tables.py" lists "$PKG/files.tsv" "$1" "$2" "$d" "$NEW" && cp "$d/data.txt" "$d/mc.txt" "$d/o/" || return 1
  if [ -n "${3:-}" ]; then ev "$d/o" "$1-$2-ordinary" runEventLoopOmniFold.root MNV101_DISABLE_TRUTH_MISSES=1 & x=$!; fi
  ev "$d" "$1-$2" t.root MNV101_SKIP_SYST=1 MNV101_STEP_A=t.root || { [ $x = 0 ] || wait $x; return 1; }
  [ $x = 0 ] || { wait $x && held "$1-$2-same" py "$PKG/tables.py" same "$d/t.root" "$d/o/runEventLoopOmniFold.root" && echo "SAME AS VERSION 2: $1 $2"; } || return 1
  held "$1-$2-make" py "$PKG/tables.py" make "$d/t.root" "$PKG/files.tsv" "$1" "$2" "$W/tables" "$W/counts/$1-$2.jsonl" "$PROG" || return 1
  echo "TABLES $1 $2: all written"
  cd "$T" && rm -rf -- "${d:?}"
}
side() {   # side <check or nothing> <periods...>: old and new of each at once
  local c=$1 v p q=() w=() f= i; shift
  for p in "$@"; do for v in old new; do one $v "$p" $c & q+=($!); w+=("$v-$p"); done; done
  for i in "${!q[@]}"; do wait "${q[$i]}" || f="$f ${w[$i]}"; done
  [ -z "$f" ] || { echo "FAILED:$f"; return 1; }
}
side check 1L || stop "period 1L; the others weren't started"
py "$PKG/tables.py" times "$PKG/files.tsv" "$W/our-times.json" || stop "period 1L moved a time of our event files; the others weren't started"
say "4 period 1L done, and the same as version 2"
weights() {
  local d=$T/weights
  mkdir "$d" "$d/all" && py "$PKG/tables.py" lists "$PKG/files.tsv" old 1L "$d/all" "$NEW" && head -n 1 "$d/all/mc.txt" > "$d/mc.txt" && head -n 1 "$d/all/data.txt" > "$d/data.txt" \
    && ev "$d" weights runEventLoopOmniFold.root MNV101_DUMP_UNIVERSES=1 MNV101_LIST_COLUMNS=1 && py "$PKG/tables.py" columns "$W/evlogs/weights.log" "$PKG/columns.json" "$READ/reading.py"
}
weights & X=$!
side "" $REST || stop "a period"
say "5 all periods done"
# 6. the list of tables first: if the time limit comes while the extra run with all weights still runs, the fetch can check the tables all the same
py "$PKG/tables.py" sums "$W/tables" "$PKG/files.tsv" "$W/tables.sha256" || stop "the list of tables"
wait $X || echo "WEIGHTS: that run failed; the tables don't need it"
echo "tables: $(du -sk "$W/tables" | cut -f1) KiB" >> "$W/why/sizes.txt"
finish 0 DONE
