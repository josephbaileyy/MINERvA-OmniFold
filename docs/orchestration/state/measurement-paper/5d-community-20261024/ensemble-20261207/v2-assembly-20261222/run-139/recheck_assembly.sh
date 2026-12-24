#!/bin/bash
# The independent checker alone, on an assembly that run_assembly.sh real has already written. Nothing is assembled, nothing in RUN_FOLDER changes.
#   recheck_assembly.sh RUN_FOLDER NEW_FOLDER ASSEMBLY_NPZ_SHA256 INPUTS_SHA256
# Why: run_assembly.sh gives the checker assembly.json; in assembly mode the checker takes assembly.npz (its README, line 8).
# Exit 0: the checker ended with 0 and OpenBLAS was on its core. No value is printed: the checker's own output goes to a file.
set -u
W=/home/agent/ens-build-wt/v2-projection-20261222
O=/home/agent/ens-build-data/v2-assembly
S=/home/agent/director-tools/hub/mutant-slots.txt
PY=/Users/josephbailey/miniconda3/bin/python3
CHECKER=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-assembly-checker-20261222/check_v2_assembly.py
stop() { echo "STOP: $*" >&2; exit 2; }
[ $# = 4 ] || stop "usage: see the first lines"
[[ $1 =~ ^[A-Za-z0-9-]+$ && $2 =~ ^[A-Za-z0-9-]+$ && $3 =~ ^[0-9a-f]{64}$ && $4 =~ ^[0-9a-f]{64}$ ]] || stop "two plain names and two sha256"
run=$O/$1; out=$O/$2
cd "$W" || stop "no tree"
sha256sum -c --quiet - <<PINS || stop "a file is not at its sha256"
16c466822d456c7a917af5adf71520271c4830e4ead3c697c0a8fa49c55ee9e9  nd-unfolding/v2_run_zen.py
529854d8a8acb251dbc4a8a2b0694235efbe00dd938117c8cf1367234df30bc7  $CHECKER
$3  $run/assembly.npz
$4  $run/inputs.json.txt
PINS
umask 077; mkdir "$out" || stop "NEW_FOLDER exists"
printf 'START\tens-build\tv2 assembly checker alone, 1 process, nice 19. START %s\n' "$(date -u +%FT%TZ)" >> "$S"
date -u +%FT%TZ > "$out/utc.txt"
nice -n 19 /usr/bin/time -v -o "$out/checker.time.txt" "$PY" -I -B nd-unfolding/v2_run_zen.py "$CHECKER" \
  --inputs "$run/inputs.json.txt" --expect-inputs-sha256 "$4" --assembly "$run/assembly.npz" --expect-assembly-sha256 "$3" \
  --out "$out/check.json" > "$out/checker.txt" 2>&1; rc=$?
date -u +%FT%TZ >> "$out/utc.txt"
printf 'END\tens-build\tv2 assembly checker alone: rc %s. END %s\n' "$rc" "$(date -u +%FT%TZ)" >> "$S"
echo "checker alone; tree $(git rev-parse HEAD); checker rc $rc" | tee "$out/run.txt"
grep -h "v2_run_zen" "$out/checker.txt"
(cd "$out" && sha256sum -- * > SHA256SUMS); [ "$rc" = 0 ]
