#!/bin/bash
# Local: build one campaign directory for Delta from pinned commits. Writes only ~/delta-campaigns/<name>/ (must be new).
# usage: build_campaign.sh <name>   (run from a checkout of this repository)
set -eu
NAME=$1
M5=025b0f6936a5dc35421409d3f7abe461cbd0f426
M6=6eff18d0                                   # holds the 30-name file (918864b7)
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
RUNNER_SHA=46945df3baab4b24ffcab2816c33ba94733aed2be9a9acd0c38e5f9f7728f709
NAMES_SHA=918864b729ababb0cc7c280a9c09b66d59c224a48d1bd19c9fac69299f79764c
CONTROLS_SHA=a1425eee7fcbf62337718f510c296fc9a5a4969106634e5722cbf22b89f662e2
VENV=/work/hdd/bhvk/jbailey2/minerva-runs/venv-cp31212-np1264
HERE=$(cd "$(dirname "$0")" && pwd)
C=$HOME/delta-campaigns/$NAME
mkdir -p "$HOME/delta-campaigns"; mkdir "$C"
t1=$(git rev-parse "$M5:$PKG/gpu-bulk"); t2=$(git rev-parse "15fc54ce1234fdbcb133bdda162f7cf34b960c83:$PKG/gpu-bulk")
[ "$t1" = "$t2" ] || { echo "REFUSED: gpu-bulk tree $t1 != $t2"; exit 3; }
[ "$(git show "$M5:$PKG/gpu-bulk/mutants_ibucovf_bulk.py" | shasum -a 256 | cut -d' ' -f1)" = "$RUNNER_SHA" ] || { echo "REFUSED: runner sha"; exit 3; }
git archive --format=tar.gz "$M5" -- "$PKG" nd-unfolding 2d-unfolding > "$C/src.tar.gz"
git show "$M6:$PKG/receipts/gate-a5m5-20261205/a5m5-left-bulk.txt" > "$C/names-30.txt"
cp "$HERE/../controls-names.txt" "$C/controls-names.txt"
[ "$(shasum -a 256 < "$C/names-30.txt" | cut -d' ' -f1)" = "$NAMES_SHA" ] || { echo "REFUSED: names sha"; exit 3; }
[ "$(shasum -a 256 < "$C/controls-names.txt" | cut -d' ' -f1)" = "$CONTROLS_SHA" ] || { echo "REFUSED: controls sha"; exit 3; }
# task lists: the pilot is one task with the 3 controls; the array is 15 tasks of 2 names
tr '\n' ' ' < "$C/controls-names.txt" | sed 's/ $//' > "$C/list-pilot.txt"; echo >> "$C/list-pilot.txt"
paste -d' ' - - < "$C/names-30.txt" > "$C/list-array.txt"
[ "$(wc -l < "$C/list-array.txt" | tr -d ' ')" = 15 ] || { echo "REFUSED: list-array is not 15 lines"; exit 3; }
SRC_SHA=$(shasum -a 256 < "$C/src.tar.gz" | cut -d' ' -f1)
printf 'PKG=%s\nRUNNER_SHA=%s\nM5=%s\nVENV=%s\nSRC_SHA=%s\n' "$PKG" "$RUNNER_SHA" "$M5" "$VENV" "$SRC_SHA" > "$C/campaign.env"
cp "$HERE/task.sh" "$HERE/job.sbatch" "$C/"
echo "gpu_bulk_tree_M5=$t1 gpu_bulk_tree_15fc54ce=$t2" > "$C/tree-check.txt"
(cd "$C" && shasum -a 256 src.tar.gz names-30.txt controls-names.txt list-pilot.txt list-array.txt campaign.env task.sh job.sbatch tree-check.txt > MANIFEST.sha256)
echo "BUILT $C"; cat "$C/MANIFEST.sha256"
