#!/bin/bash
# Test C6a, first look at neutrons and the ECAL (c6a-20261226): job.sh <PW>, one whole CPU node on m5425.
# In order: the sent files and MINERvA's pinned sources and data; the build, before any event is read; playlist 1L, the smallest, with checks 1 to 3; only
# then the other 11, side by side, each with its own checks; then one file with all 12 and its receipt. Any failure stops the job; nothing is repeated.
# The event program gets a private parameter folder, <PW>/MParamFiles: the protected flux file in it is a copy, and the original's times are compared at the end.
# It writes only under <PW>. The log shows pass or fail, counts, and largest deviations, never an event.
umask 077
PW=$1
# --- environment-bound constants (the test rewrites only this block)
P=/pscratch/sd/j/josephrb
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python3
HOME_N=/global/homes/j/josephrb
FLUX_SHA=e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2   # the protected flux file
# --- end of the block
CANON=$P/MINERvA-OmniFold; SRC=$CANON/MINERvA101/MINERvA-101-Cross-Section; OPT=$CANON/MINERvA101/opt
LISTS=$CANON/2d-unfolding/playlist_manifests
PARAMS=$OPT/etc/MParamFiles; OWN=$PW/MParamFiles
PY_WANT="python 3.10.19 numpy 2.2.6 uproot 5.6.9 awkward 2.8.11"
FIRST=1L; REST="1A 1B 1C 1D 1E 1F 1G 1M 1N 1O 1P"
PATCHED=557c120ddeee19d93a895dab9beb09a06f06b4111daa34ec44cbae5cbf4ef59a   # runEventLoopOmniFold.cpp after our patch
flux() { env -u PYTHONPATH -u PYTHONHOME -u LD_LIBRARY_PATH "$PY" -I -B "$PW/private_params.py" "$1" "$PARAMS" "$OWN" "$FLUX_SHA" "$PW/flux-times.json"; }
stop() { echo "STOP $*"; [ ! -e "$PW/flux-times.json" ] || flux check; echo "C6A rc=2 end=$(date -u +%FT%TZ)"; exit 2; }
[[ $PW =~ ^/[a-z0-9/_.-]+/c6a-[0-9]{8}T[0-9]{6}Z$ ]] && [ "${PW%/*}" = "$P" ] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
export HOME=$HOME_N
cd "$PW" && mkdir tmp out roots runlogs || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} cpus=$(nproc) start=$(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || stop "a sent file changed"
# 1. what the build and the pass read
while read -r want f; do
  [ "$(sha256sum < "$SRC/$f" | cut -c1-64)" = "$want" ] || stop "$f isn't the pinned source"
done < sources.sha256
echo "sources: the six pinned files are there"
"$PY" -I -B -c 'import sys, numpy, uproot, awkward; print("python", sys.version.split()[0], "numpy", numpy.__version__, "uproot", uproot.__version__, "awkward", awkward.__version__)' > tmp/py.txt \
  || stop "python doesn't import numpy, uproot and awkward"
[ "$(cat tmp/py.txt)" = "$PY_WANT" ] || stop "another python environment: $(cat tmp/py.txt)"
for p in $FIRST $REST; do for k in Data MC; do
  l=$LISTS/${p}_$k.txt; [ -s "$l" ] || stop "no list ${p}_$k.txt"
  while IFS= read -r f; do [ -z "$f" ] || [ -r "$f" ] || stop "a file of ${p}_$k.txt is missing or unreadable"; done < "$l"
done; done
echo "playlists: all 24 lists and every file in them are there"
flux make || stop "no private parameter folder"
source "$CANON/setup_salloc_env.sh" > tmp/env.txt 2>&1    # MINERvA's environment; it sets PLOTUTILSROOT, and the library's two folder variables
[ "${MPARAMFILESROOT:-$PARAMS}" -ef "$PARAMS" ] && [ "${MPARAMFILES:-$PARAMS/data}" -ef "$PARAMS/data" ] || stop "the environment has another parameter folder"
export TMPDIR=$PW/tmp MPARAMFILESROOT=$OWN MPARAMFILES=$OWN/data    # from here on the installed folder isn't used
[ -n "${PLOTUTILSROOT:-}" ] || stop "the environment doesn't set PLOTUTILSROOT"
[ -n "$(ls -A "$PLOTUTILSROOT/data/mhrwKineRenorm" 2>/dev/null)" ] || stop "no files in data/mhrwKineRenorm: the neutron weights can't be computed"
[ -s "$PLOTUTILSROOT/data/hadronReweight/new_geant4_xsec.root" ] || stop "no data/hadronReweight/new_geant4_xsec.root: the neutron weights can't be computed"
h=$(find -L "$OPT" "$PLOTUTILSROOT" -name GeantHadronSystematics.cxx 2>/dev/null | sort -u); [ -n "$h" ] || stop "no GeantHadronSystematics.cxx in the installed software"
while IFS= read -r f; do   # index 0 must be +1 sigma and index 1 -1 sigma, as the columns G_up and G_down assume
  s=$(grep -oE 'GEANT_Neutron.*GeantHadronUniverse<T>\(chain, *-?1\.' "$f" | grep -oE -- '-?1\.$' | tr '\n' ' '); [ "$s" = "1. -1. " ] || stop "the two neutron weights have another order: [$s]"
done <<< "$h"
echo "neutron weights: their files are there, first +1 sigma, then -1 sigma"
# 2. the build: the production sources, our header and our patch
rsync -a --exclude build --exclude 'build.*' "$SRC/" src/ || stop "copy the sources"
cp C6aColumns.h src/event/ && (cd src && patch -p1 --forward --fuzz=0 < ../c6a.patch) > tmp/patch.txt || stop "the patch"
[ "$(sha256sum < src/runEventLoopOmniFold.cpp | cut -c1-64)" = $PATCHED ] || stop "the patched program isn't the reviewed one"
C=$OPT/lib/cmake
mkdir bld && (cd bld && cmake ../src -DCMAKE_INSTALL_PREFIX="$PW/opt" -DMAT_DIR="$C/MAT" -DMAT-MINERvA_DIR="$C/MAT-MINERvA" -DUnfoldUtils_DIR="$C/UnfoldUtils" \
  -DGENIEXSecExtract_DIR="$C/GENIEXSecExtract" > ../runlogs/cmake.log 2>&1 && make -j 16 runEventLoopOmniFold > ../runlogs/make.log 2>&1) \
  || { tail -n 30 runlogs/cmake.log runlogs/make.log 2>/dev/null; stop "not compiled: the build failed; no event was read"; }
BIN=$PW/bld/runEventLoopOmniFold; [ -x "$BIN" ] || stop "not compiled: no program after the build; no event was read"
echo "build: sha256 $(sha256sum < "$BIN" | cut -c1-64) $(date -u +%FT%TZ)"
{ read -r es events; read -r bs background; } < inputs.sha256
for v in $(compgen -e | grep '^MNV101_'); do unset "$v"; done
one() {   # one <playlist>: the event program, then the columns and checks 1 to 3
  local p=$1 rc t0=$SECONDS
  [ "$MPARAMFILESROOT" = "$OWN" ] && [ "$MPARAMFILES" = "$OWN/data" ] || { echo "$p: not the private parameter folder"; return 1; }
  mkdir "$PW/tmp/$p" && cd "$PW/tmp/$p" || return 1
  MNV101_C6A=1 MNV101_DUMP_UNIVERSES=GEANT_Neutron MNV101_DISABLE_TRUTH_MISSES=1 OMP_NUM_THREADS=1 "$BIN" "$LISTS/${p}_Data.txt" "$LISTS/${p}_MC.txt" > "$PW/runlogs/$p.log" 2>&1; rc=$?
  [ $rc = 0 ] && [ -s runEventLoopOmniFold.root ] || { echo "$p: the event program ended with $rc"; return 1; }
  mv runEventLoopOmniFold.root "$PW/roots/$p.root" || return 1
  echo "$p: event program done, $((SECONDS - t0)) s"
  (unset PYTHONPATH PYTHONHOME LD_LIBRARY_PATH; OPENBLAS_NUM_THREADS=2 "$PY" -I -B "$PW/c6a_columns.py" playlist "$p" "$PW/roots/$p.root" "$events" "$background" "$PW/out") > "$PW/runlogs/$p.check.txt" 2>&1; rc=$?
  echo "$p: checks ended with $rc, $((SECONDS - t0)) s"
  return $rc
}
show() { echo "== $1"; tail -n 200 "runlogs/$1.check.txt" 2>/dev/null; }
# 3. C1's two files, with their full sums and without moving their access times
"$PY" -I -B -c 'import importlib.util as u, sys
s = u.spec_from_file_location("c", sys.argv[1]); m = u.module_from_spec(s); s.loader.exec_module(m)
sys.exit(not all(m.sha256(f) == w for w, f in zip(sys.argv[2::2], sys.argv[3::2])))' "$PW/c6a_columns.py" "$es" "$events" "$bs" "$background" || stop "C1's event files aren't the pinned ones"
echo "C1's event files: both sums agree"
# 4. the smallest playlist alone
(one $FIRST); rc=$?; show $FIRST
[ $rc = 0 ] || { tail -n 15 "runlogs/$FIRST.log"; stop "playlist $FIRST didn't pass; the other 11 weren't started"; }
# 5. the other 11, side by side
declare -A pid; for p in $REST; do (one "$p") & pid[$p]=$!; done
bad=; for p in $REST; do wait "${pid[$p]}" || bad="$bad $p"; done
for p in $REST; do show "$p"; done
[ -z "$bad" ] || { for p in $bad; do echo "== $p, end of its log"; tail -n 15 "runlogs/$p.log"; done; stop "didn't pass:$bad"; }
flux check || stop "the protected flux file"    # the event program has ended everywhere
# 6. one file
(unset PYTHONPATH PYTHONHOME LD_LIBRARY_PATH; "$PY" -I -B c6a_columns.py merge "$PW/out" "$events" "$background") || stop "the joined file didn't pass"
(cd out && LC_ALL=C && sha256sum c6a-columns.npz c6a-receipt.json) > products.sha256 || stop "products.sha256"
echo "size of c6a-columns.npz: $(stat -c %s out/c6a-columns.npz) bytes"
echo "C6A rc=0 end=$(date -u +%FT%TZ)"
