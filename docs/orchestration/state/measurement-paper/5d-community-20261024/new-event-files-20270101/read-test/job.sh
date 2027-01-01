#!/bin/bash
#SBATCH --job-name=newread
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=shared
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=120G
#SBATCH --time=02:00:00
#SBATCH --no-requeue
#SBATCH --signal=B:TERM@180
# Step P of the rerun on MINERvA's new event files (read-test): can we read them from a computing node, how fast, and does our event program give the same from a
# slim copy?  job.sh <code folder> <commit>, a quarter of one shared CPU node on m5425.  In order:
#   1 the sent files, MINERvA's pinned sources, the parameter folder, a self-test    2 is MINERvA's store reachable?  If not: "NOT REACHED", exit 4, nothing else runs
#   3 the heads of one simulation and one data file (columns, sizes)                 4 both files whole into memory, timed, with MINERvA's checksums; beside it the build
#   5 the event program on the whole files: central and one shifted version; all weights and five shifted versions on the first 2,000 events
#   6 the column list; slim copies from memory and from afar, which must be equal
#   7 the same runs on the slim copies: every output equal?                          8 speed: five simulation files slimmed from afar at once; three copied whole at once
#   9 the verdict by the plan's rule
# At most five files are read from the store at once.  None of our own event files is opened.  Everything large lies in /dev/shm and goes at the end, unless Slurm kills the job outright
# (too much memory): then nothing of ours runs any more.  Only text stays, in W.
# The log has names, counts of columns, sizes, times, equal or not.  The event program's own logs hold event counts: they stay in W/evlogs and no fetch shows them.
umask 077
# --- environment-bound constants (the test rewrites only this block)
P=/pscratch/sd/j/josephrb
HOME_N=/global/homes/j/josephrb
PY=$HOME_N/.conda/envs/omnifold_py310/bin/python3
SHM=/dev/shm
DOORS="root://fndca1.fnal.gov:1095/ root://fndcadoor.fnal.gov:1095/"
FLUX_SHA=e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2   # the protected flux file
SETUP_SHA=ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48
PATCHED=0d55ddfb97b403139b320ac59fa1cdf7c1bd26a17337fb63ac26846ae0fd5ef1    # runEventLoopOmniFold.cpp after our patch
ROWS=2000; NEED_SHM_KIB=104857600                                           # 100 GiB free in /dev/shm
T_COPY=1500; T_SLIM=1500; T_RUN=1500                           # seconds: a copy, a slim copy, an ordinary run
# --- end of the block
W=$P/newread-p1
CODE=$1; M=$2
CANON=$P/MINERvA-OmniFold; SRC=$CANON/MINERvA101/MINERvA-101-Cross-Section; OPT=$CANON/MINERvA101/opt; PARAMS=$OPT/etc/MParamFiles
OCT=$CODE/docs/orchestration/state/data-survey-20261022/outputs/followup
PKG=$CODE/docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/read-test
STORE=/pnfs/fnal.gov/usr/minerva/persistent/OpenData
PY_WANT="python 3.10.19 numpy 2.2.6 uproot 5.6.9 awkward 2.8.11"
SHIFTS="BeamAngleX BeamAngleY MuonResolution Muon_Energy_MINERvA Muon_Energy_MINOS"
T=$SHM/newread-${SLURM_JOB_ID:-0}; OWN=$T/MParamFiles
py() { env -u PYTHONPATH -u PYTHONHOME -u LD_LIBRARY_PATH OPENBLAS_NUM_THREADS=2 "$PY" -I -B "$@"; }
flux() { py "$PKG/private_params.py" "$1" "$PARAMS" "$OWN" "$FLUX_SHA" "$W/flux-times.json"; }
MADE=
tree() { local c; for c in $(pgrep -P "$1"); do tree "$c"; kill "$c" 2>/dev/null; done; }      # everything that this job has started
finish() {   # finish <code> <word>: end the children, look at the protected file once more, empty the memory folder
  trap '' TERM INT HUP
  local rc=$1; tree $$; wait
  [ ! -e "$W/flux-times.json" ] || flux check || rc=2
  [ -z "$MADE" ] || { cd / && rm -rf -- "${T:?}"; [ ! -e "$T" ] || echo "MEMORY FOLDER STILL THERE: $T on $(hostname)"; }
  echo "NEWREAD rc=$rc $2 end=$(date -u +%FT%TZ)"; exit "$rc"
}
stop() { echo "STOP $*"; finish 2 STOP; }
trap 'echo "STOP signal (time limit or cancelled)"; finish 2 STOP' TERM INT HUP
bg() { "$@" & wait $!; }                              # a signal is heard at once, not after the command
say() { echo "-- $* $(date -u +%H:%M:%SZ)"; }
[ "$#" -eq 2 ] && [ -d "$W" ] && [ ! -L "$W" ] && [ -z "$(ls -A "$W")" ] || { echo "STOP $W is not there, or not empty"; exit 2; }
export HOME=$HOME_N
mkdir "$W/evlogs" "$W/build" && mkdir "$T" || { echo "STOP mkdir"; exit 2; }
MADE=1
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} cpus=$(nproc) start=$(date -u +%FT%TZ) M=$M"
# 1. what is read before anything from outside
h=$(git -C "$CODE" rev-parse HEAD) && st=$(git -C "$CODE" status --porcelain) && [ "$h" = "$M" ] && [ -z "$st" ] || stop "the code copy is not clean at $M"
( cd "$PKG" && sha256sum -c --quiet --strict PACKAGE.sha256 ) || stop "a file of the package has another sum"
while read -r want f; do [ "$(sha256sum < "$SRC/$f" | cut -c1-64)" = "$want" ] || stop "$f isn't the pinned source"; done < "$PKG/sources.sha256"
[ "$(sha256sum < "$CANON/setup_salloc_env.sh" | cut -c1-64)" = "$SETUP_SHA" ] || stop "the setup script is not the committed one"
v=$(py -c 'import sys, numpy, uproot, awkward; print("python", sys.version.split()[0], "numpy", numpy.__version__, "uproot", uproot.__version__, "awkward", awkward.__version__)') || stop "python doesn't import uproot"
[ "$v" = "$PY_WANT" ] || stop "another python environment: $v"
free=$(df --output=avail -k "$SHM" | tail -n 1) && [ "$free" -ge "$NEED_SHM_KIB" ] || stop "only [$free] KiB free in $SHM"
flux make || stop "no private parameter folder"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE
source "$CANON/setup_salloc_env.sh" > "$W/build/setup.txt" 2>&1
unset CODEX_HOME
[ "${MPARAMFILESROOT:-$PARAMS}" -ef "$PARAMS" ] && [ "${MPARAMFILES:-$PARAMS/data}" -ef "$PARAMS/data" ] || stop "the environment has another parameter folder"
export TMPDIR=$T MPARAMFILESROOT=$OWN MPARAMFILES=$OWN/data PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1
for v in $(compgen -e | grep '^MNV101_'); do unset "$v"; done
for c in xrdcp xrdfs cmake make python3; do command -v "$c" > /dev/null || stop "no $c in the environment"; done
io() { python3 -B "$PKG/rootio.py" "$@"; }
mkdir "$T/self" && io selftest "$T/self" || stop "the self-test of rootio.py"
say "1 checks done"
# 2. the store
DOOR=
for d in $DOORS; do
  bg timeout 120 xrdfs "${d%/}" ls -l "$STORE" > "$T/ls.txt" 2>&1 && { DOOR=$d; break; }
  echo "no answer from $d: $(tail -n 1 "$T/ls.txt" | cut -c1-200)"
done
[ -n "$DOOR" ] || { echo "NOT REACHED: this computing node gets no answer from MINERvA's store"; finish 4 "NOT REACHED"; }
echo "store reached through $DOOR; its top folders, for the parameter files:"; cat "$T/ls.txt"
# files.tsv: name in the test, bytes, path below STORE
declare -A SIZE URL; while IFS=$'\t' read -r k n f; do SIZE[$k]=$n; URL[$k]=$DOOR$STORE/$f; done < "$PKG/files.tsv"
[ "${#URL[@]}" -eq 7 ] || stop "files.tsv has ${#URL[@]} files, not 7"
say "2 store reached"
# 3. the heads
for k in mc0 data; do bg timeout 900 python3 -B "$PKG/rootio.py" look "${URL[$k]}" "$W/look-$k.json" || stop "the head of $k"; done
py -c 'import json, sys
for p, n in zip(sys.argv[1::2], sys.argv[2::2]):
    assert json.load(open(p))["size"] == int(n), p' "$W/look-mc0.json" "${SIZE[mc0]}" "$W/look-data.json" "${SIZE[data]}" || stop "a file has another size than in the list of 1 January"
say "3 heads read"
# 4. whole copies and, beside them, the build
build() {
  rsync -a --exclude build --exclude 'build.*' "$SRC/" "$T/src/" && (cd "$T/src" && patch -p1 --forward --fuzz=0 < "$PKG/columns.patch") || return 1
  [ "$(sha256sum < "$T/src/runEventLoopOmniFold.cpp" | cut -c1-64)" = "$PATCHED" ] || { echo "the patched program isn't the reviewed one"; return 1; }
  local c=$OPT/lib/cmake; mkdir "$T/bld" && cd "$T/bld" && cmake ../src -DCMAKE_INSTALL_PREFIX="$T/opt" -DMAT_DIR="$c/MAT" -DMAT-MINERvA_DIR="$c/MAT-MINERvA" -DUnfoldUtils_DIR="$c/UnfoldUtils" \
    -DGENIEXSecExtract_DIR="$c/GENIEXSecExtract" && make -j 16 runEventLoopOmniFold
}
build > "$W/build/build.log" 2>&1 & B=$!
for k in data mc0; do bg timeout $T_COPY python3 -B "$PKG/rootio.py" copy "${URL[$k]}" "$T/$k.root" "${SIZE[$k]}" || stop "the whole copy of $k"; done
wait $B || { tail -n 20 "$W/build/build.log"; stop "the build failed; no event was read"; }
BIN=$T/bld/runEventLoopOmniFold; [ -x "$BIN" ] || stop "no program after the build"
bg io head "$T/mc0.root" $ROWS "$T/mc0-head.root" || stop "the first $ROWS rows"
say "4 whole copies and program there"
# 5. the event program
ev() {   # ev <name> <seconds> <simulation> <data> [VARIABLE=value ...]: output T/<name>.root, its log W/evlogs/<name>.log
  local n=$1 s=$2 mc=$3 da=$4 rc t0=$SECONDS; shift 4
  mkdir "$T/run-$n" && cd "$T/run-$n" && echo "$mc" > mc.txt && echo "$da" > data.txt || return 1
  env OMP_NUM_THREADS=1 MNV101_LIST_COLUMNS=1 "$@" timeout -k 10 "$s" "$BIN" data.txt mc.txt > "$W/evlogs/$n.log" 2>&1; rc=$?
  echo "RUN $n rc=$rc seconds=$((SECONDS - t0))"
  [ $rc = 0 ] && [ -s runEventLoopOmniFold.root ] && mv runEventLoopOmniFold.root "$T/$n.root" && return 0
  grep -hE "Can't find|Bailing|[Ee]rror|terminate|what\(\)|No such|Invalid" "$W/evlogs/$n.log" | head -n 8 | cut -c1-300
  return 1
}
runs() {   # runs <whole or slim> <simulation> <its first rows> <data>: side by side; the names that failed
  local g=$1 b p=() q=() i bad=
  ev "$g-central" $T_RUN "$2" "$4" MNV101_SKIP_SYST=1 & p+=($!); q+=("$g-central")
  ev "$g-shift" $T_RUN "$2" "$4" MNV101_FULL_PHASE_SPACE=1 MNV101_ACTIVE_UNIVERSE=Muon_Energy_MINOS:0 & p+=($!); q+=("$g-shift")
  ev "$g-first-weights" $T_RUN "$3" "$4" MNV101_DUMP_UNIVERSES=1 & p+=($!); q+=("$g-first-weights")
  for b in $SHIFTS; do ev "$g-first-$b" $T_RUN "$3" "$4" MNV101_FULL_PHASE_SPACE=1 "MNV101_ACTIVE_UNIVERSE=$b:0" & p+=($!); q+=("$g-first-$b"); done
  for i in "${!p[@]}"; do wait "${p[$i]}" || bad="$bad ${q[$i]}"; done
  NAMES=("${q[@]#"$g"-}"); [ -z "$bad" ] || { echo "FAILED:$bad"; return 1; }
}
runs whole "$T/mc0.root" "$T/mc0-head.root" "$T/data.root" || stop "the event program on the whole files"
say "5 runs on the whole files done"
# 6. the columns, and the slim copies
logs=(); for n in "${NAMES[@]}"; do logs+=("$W/evlogs/whole-$n.log"); done
py "$PKG/reading.py" columns "$W/look-mc0.json" "$W/look-data.json" "$OCT/branches_fhc_mc_1B.json" "$OCT/branches_fhc_data_1B.json" "$PKG/extra-columns.txt" "$W/columns.json" \
  "${logs[@]}" || stop "the column list"
slim() { bg timeout $T_SLIM python3 -B "$PKG/rootio.py" slim "$1" "$W/columns.json" "$2" "$3"; }
t0=$SECONDS; slim "$T/mc0.root" mc "$T/mem-mc0.root" || stop "the slim copy from memory"; MEM_S=$((SECONDS - t0))
slim "$T/data.root" data "$T/mem-data.root" && slim "$T/mc0-head.root" mc "$T/slim-head.root" || stop "a slim copy from memory"
FROM=mem; REMOTE=null; SAME=yes
same() { bg py "$PKG/reading.py" same "$1" "$2" > "$T/same.txt" 2>&1; local r=$?; sed "s/^/$3: /" "$T/same.txt" | head -n 40; [ $r = 0 ]; }
if slim "${URL[mc0]}" mc "$T/far-mc0.root" && slim "${URL[data]}" data "$T/far-data.root"; then
  FROM=far
  for k in mc0 data; do same "$T/mem-$k.root" "$T/far-$k.root" "slim copies of $k, from memory and from afar" || SAME=no; done
else echo "SLIM FROM AFAR FAILED or took over $T_SLIM s: the rest uses the copy from memory"; fi
say "6 slim copies done"
# 7. the event program on the slim copies
if runs slim "$T/$FROM-mc0.root" "$T/slim-head.root" "$T/$FROM-data.root"; then
  for n in "${NAMES[@]}"; do same "$T/whole-$n.root" "$T/slim-$n.root" "output $n, whole and slim" || SAME=no; done
else SAME=no; fi
say "7 runs on the slim copies compared: same=$SAME"
# 8. the speed with several files at once; the clock covers the slowest
many() {   # many <out prefix> <files...>: FULL bytes and SEC seconds, or 1
  local how=$1 k p=() bad=0 t0=$SECONDS; shift; FULL=0
  for k in "$@"; do
    if [ "$how" = far ]; then timeout $T_SLIM python3 -B "$PKG/rootio.py" slim "${URL[$k]}" "$W/columns.json" mc "$T/far-$k.root" & else timeout $T_COPY python3 -B "$PKG/rootio.py" copy "${URL[$k]}" "$T/$k.root" "${SIZE[$k]}" & fi
    p+=($!); FULL=$((FULL + SIZE[$k])); done
  for k in "${p[@]}"; do wait "$k" || bad=1; done
  SEC=$((SECONDS - t0)); [ $SEC -gt 0 ] || SEC=1
  echo "SPEED $how: $# files at once, $FULL bytes of whole files in $SEC s"; return $bad
}
rm -rf "$T"/run-* "$T"/*.root                        # nothing of this is needed any more; at most three whole files follow
echo "left in the memory folder: $(find "$T" -maxdepth 1 -name "*.root" | wc -l) event files, $(du -sk "$T" | cut -f1) KiB"
if [ $FROM = far ]; then if many far mc1 mc2 mc3 mc4 mc5; then REMOTE="{\"full_bytes\": $FULL, \"seconds\": $SEC}"; else echo "FIVE SLIM COPIES AT ONCE FAILED"; fi; fi
rm -f "$T"/far-mc[1-5].root
MEMORY=null; if many whole mc1 mc2 mc3; then MEMORY="{\"full_bytes\": $FULL, \"seconds\": $((SEC + MEM_S))}"; else echo "THREE WHOLE COPIES AT ONCE FAILED"; fi     # with the time to slim one
say "8 speed measured"
# 9. the verdict
echo "{\"same\": \"$SAME\", \"remote\": $REMOTE, \"memory\": $MEMORY}" > "$W/times.json"
py "$PKG/reading.py" verdict "$W/columns.json" "$W/times.json" "$W/result.json" || stop "the verdict"
finish 0 DONE
