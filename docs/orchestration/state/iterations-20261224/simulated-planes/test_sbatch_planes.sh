#!/bin/bash
# bash test_sbatch_planes.sh PYTHON WORLDS NEW_FOLDER : the launcher against made-up event files (WORLDS: the work folder that test_read_planes.py left). Nothing of a cluster.
set -u; HERE=$(cd "$(dirname "$0")" && pwd); PY=$1; WORLDS=$2; T=$3; bad=0
mkdir "$T" || exit 1; D=$T/deploy; P=$D/docs/orchestration/state/iterations-20261224/simulated-planes; L=$P/sbatch_planes.sh
mkdir -p "$P"; cp "$HERE"/{read_planes.py,event-paths.txt,PACKAGE.sha256,sbatch_planes.sh} "$P/"; cp "$HERE/PLANES-RULES.md" "$P/" 2>/dev/null || cp "$HERE/../PLANES-RULES.md" "$P/"
g() { git -C "$D" -c user.name=t -c user.email=t@example.invalid -c core.hooksPath=/dev/null "$@"; }
g init -q; g add -A; g commit -qm one; M=$(g rev-parse HEAD)
ok() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: rc $2, not $3"; bad=1; fi; }
go() { # name world W expected [M]
    local w=${AT:-$WORLDS}/$2; mkdir -p "$3"
    grep -E '^MC/.*02_Playlist\.root$' <(cut -f4 "$w/list.tsv") | sed "s|^|$w/files/|" > "$T/paths.txt"; [ -z "${EDIT:-}" ] || sed -i "$EDIT" "$T/paths.txt"; printf '%b' "${JOBS-planes\nsomething_else\n}" > "$T/queue"
    env PL_LOCAL_TEST=1 PL_T_W="$3" PL_T_PY="$PY" PL_T_ROOT="${ROOT:-$w/files}" PL_T_LIST="$w/list.tsv" PL_T_PATHS="$T/paths.txt" PL_T_QUEUE="$T/${QUEUE:-queue}" bash "$L" "$D" "${5:-$M}" > "$T/log" 2>&1
    ok "$1" $? "$4"; cat "$T/log" >> "$T/all.log"; }
go "a full run" light "$T/w1" 0
a=$(cd "$T/w1" && find . -type f | sort | tr '\n' ' '); ok "it leaves these files only" "$a" "./SHA256SUMS ./config.json ./logs/python.txt ./logs/rc ./logs/run.log ./logs/time.txt ./out/result.json "
(cd "$T/w1" && sha256sum -c --quiet SHA256SUMS); ok "their sums" $? 0
grep -q -E "lighter|heavier|can't tell|doesn't work|mixed|1\.9[0-9]|2\.0[0-9]" "$T/log" "$T/w1/logs/run.log"; ok "the logs don't say what came out" $? 1
cmp -s <("$PY" -I -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["answer"], r["files"], r["ECAL, all files"])' "$T/w1/out/result.json") <("$PY" -I -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["answer"], r["files"], r["ECAL, all files"])' "$WORLDS/light/out/result.json"); ok "the same answers as without the launcher" $? 0
go "W isn't empty" light "$T/w1" 2
EDIT=1d go "a path is missing in event-paths.txt" light "$T/w3" 2
EDIT='1s/02_Play/01_Play/' go "another run of the same playlist in event-paths.txt" light "$T/w12" 4; [ ! -e "$T/w12/out/result.json" ]; ok "and no result" $? 0
EDIT='1s/02_Play/77_Play/' go "a path that isn't in the list" light "$T/w13" 2; grep -q "isn't in the list" "$T/log"; ok "it says so" $? 0
n=14; for j in energy_constants c6a movedpass rdx_s07; do JOBS="planes\n$j\n" go "the job $j in the queue" light "$T/w$n" 2; grep -q "STOP: the job $j is queued" "$T/log"; ok "it says which" $? 0; n=$((n+1)); done
QUEUE=nofile go "the queue can't be read" light "$T/w18" 2
cp -r "$WORLDS/light" "$T/light"; f=$(find "$T/light/files/MC" -name '*02_Playlist.root' | sort | sed -n 5p); mv "$f" "$T/kept"
AT=$T go "an event file is missing" light "$T/w8" 2; grep -q "STOP: 1 event files are missing" "$T/log"; ok "it says how many" $? 0
cp "$T/kept" "$f"; echo x >> "$f"; AT=$T go "an event file has another size" light "$T/w9" 2; grep -q "STOP: 1 event files are missing" "$T/log"; ok "it says how many" $? 0
head -c "$(stat -c %s "$T/kept")" /dev/zero > "$f"; AT=$T go "an event file of the right size that can't be read" light "$T/w11" 4; [ ! -e "$T/w11/out/result.json" ]; ok "and no result" $? 0
cp "$T/kept" "$f"; AT=$T go "the same files, whole again" light "$T/w10" 0
ROOT=/pscratch/x go "a cluster path in a local test" light "$T/w4" 2
go "another commit" light "$T/w5" 2 0000000000000000000000000000000000000000
echo "# x" >> "$P/PLANES-RULES.md"; go "the checkout isn't clean" light "$T/w6" 2
g commit -qam two; go "a file of the package has another sum" light "$T/w7" 2 "$(g rev-parse HEAD)"
bash "$L" "$D" "$M" > /dev/null 2>&1; ok "outside Slurm" $? 2
for w in w3 w4 w5 w6 w7 w8 w9 w13 w14 w15 w16 w17 w18; do [ -z "$(ls -A "$T/$w")" ] || { echo "FAIL $w has files"; bad=1; }; done
[ $bad = 0 ] && echo "all passed" || echo FAILED; exit $bad
