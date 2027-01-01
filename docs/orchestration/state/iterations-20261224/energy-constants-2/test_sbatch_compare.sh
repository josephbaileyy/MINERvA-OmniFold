#!/bin/bash
# bash test_sbatch_compare.sh PYTHON WORLDS NEW_FOLDER : the launcher against made-up event files (WORLDS: the work folder that test_compare_constants.py left). Nothing of a cluster.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); PY=$1; WORLDS=$2; T=$3; bad=0
mkdir "$T" || exit 1; D=$T/deploy; P=$D/docs/orchestration/state/iterations-20261224/energy-constants-2; L=$P/sbatch_compare.sh
mkdir -p "$P"; cp "$HERE"/{read_constants.py,compare_constants.py,event-paths.txt,PACKAGE.sha256,sbatch_compare.sh} "$P/"
g() { git -C "$D" -c user.name=t -c user.email=t@example.invalid -c core.hooksPath=/dev/null "$@"; }
g init -q; g add -A; g commit -qm one; M=$(g rev-parse HEAD)
ok() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: rc $2, not $3"; bad=1; fi; }
go() { # name world W expected [M]
    local w=${AT:-$WORLDS}/$2; mkdir -p "$3"
    grep -E '_Playlist\.root$' "$w/list.tsv" | cut -f4 | sed "s|^|$w/files/|" > "$T/paths.txt"; [ -z "${CUT:-}" ] || sed -i 1d "$T/paths.txt"
    env EC_LOCAL_TEST=1 EC_T_W="$3" EC_T_PY="$PY" EC_T_ROOT="${ROOT:-$w/files}" EC_T_LIST="$w/list.tsv" EC_T_PATHS="$T/paths.txt" EC_T_NDATA=48 EC_T_REF="$w/old.json" EC_T_REF_SHA="${REFSUM:-$(sha256sum < "$w/old.json" | cut -c1-64)}" bash "$L" "$D" "${5:-$M}" > "$T/log" 2>&1
    ok "$1" $? "$4"; cat "$T/log" >> "$T/all.log"; }
go "a full run" A "$T/w1" 0
a=$(cd "$T/w1" && find . -type f | sort | tr '\n' ' '); ok "it leaves these files only" "$a" "./SHA256SUMS ./config.json ./logs/python.txt ./logs/rc ./logs/run.log ./logs/time.txt ./out/result.json "
(cd "$T/w1" && sha256sum -c --quiet SHA256SUMS); ok "their sums" $? 0
grep -q -E "constants'|data's|simulation's|neither|mixed|shared|median" "$T/log" "$T/w1/logs/run.log"; ok "the logs don't say what came out" $? 1
cmp -s <("$PY" -I -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["playlists"])' "$T/w1/out/result.json") <("$PY" -I -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["playlists"])' "$WORLDS/A/out/result.json"); ok "the same answers as without the launcher" $? 0
go "W isn't empty" A "$T/w1" 2
go "an event file that is no event file" broken "$T/w2" 4
CUT=1 go "a path is missing in event-paths.txt" A "$T/w3" 2
cp -r "$WORLDS/A" "$T/A"; f=$(find "$T/A/files/Data" -name '*_Playlist.root' | sort | sed -n 5p); mv "$f" "$T/kept"
AT=$T go "an event file is missing" A "$T/w8" 2; grep -q "STOP: 1 event files are missing" "$T/log"; ok "it says how many" $? 0
cp "$T/kept" "$f"; echo x >> "$f"; AT=$T go "an event file has another size" A "$T/w9" 2; grep -q "STOP: 1 event files are missing" "$T/log"; ok "it says how many" $? 0
head -c "$(stat -c %s "$T/kept")" /dev/zero > "$f"; AT=$T go "an event file of the right size that can't be read" A "$T/w11" 4; [ ! -e "$T/w11/out/result.json" ]; ok "and no result" $? 0
cp "$T/kept" "$f"; AT=$T go "the same files, whole again" A "$T/w10" 0
ROOT=/pscratch/x go "a cluster path in a local test" A "$T/w4" 2
REFSUM=$(printf %064d 0) go "another sum of the first job's result" A "$T/w12" 2
go "another commit" A "$T/w5" 2 0000000000000000000000000000000000000000
echo "# x" >> "$P/compare_constants.py"; go "the checkout isn't clean" A "$T/w6" 2
g commit -qam two; go "a file of the package has another sum" A "$T/w7" 2 "$(g rev-parse HEAD)"
bash "$L" "$D" "$M" > /dev/null 2>&1; ok "outside Slurm" $? 2
for w in w3 w4 w5 w6 w7 w8 w9 w12; do [ -z "$(ls -A "$T/$w")" ] || { echo "FAIL $w has files"; bad=1; }; done
[ $bad = 0 ] && echo "all passed" || echo FAILED; exit $bad
