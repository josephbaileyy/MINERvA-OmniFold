#!/bin/bash
# Regenerate the note's CURRENT fig:eavailWband from its committed inputs and compare it bitwise with the installed
# file. Chain: note-figfix-20261120/tools/make_fig_eavailW_ratio.py (figenv/rootmpl3108: PyROOT, matplotlib) on the four
# committed s5p repaired predictions and the family5 data arrays, then note-figround-20261121/tools/strip_stamp.py
# (figenv/pdfedit: pikepdf). Expected digests are read by command: step 1 from the git blob of the figure at c4204502
# (the redraw's install), step 2 from make_figures.sh's install_current_fig line. Writes only under a fresh temp dir.
# usage: check_eavailw_current.sh <rootmpl3108 python> <pdfedit python>    exit 0 only if both steps are bitwise equal
set -u
ROOTPY=$1; PDFPY=$2
REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
M=$REPO/docs/orchestration/state/2d-closeout/stageF/methods
FIG=docs/analysis-note/figures/eavailW_band.pdf
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
want1=$(git -C "$REPO" show c4204502:$FIG | shasum -a 256 | cut -d' ' -f1)
want2=$(awk '$1=="install_current_fig" && $2=="eavailW_band.pdf"{print $3}' "$REPO/docs/analysis-note/make_figures.sh" | tail -1)
have=$(shasum -a 256 "$REPO/$FIG" | cut -d' ' -f1)
echo "expected step 1 (c4204502 blob): $want1"; echo "expected step 2 (make_figures.sh install): $want2"; echo "installed: $have"
PYTHONDONTWRITEBYTECODE=1 "$ROOTPY" -I -B "$M/note-figfix-20261120/tools/make_fig_eavailW_ratio.py" --out "$W/s1" > "$W/s1.log" 2>&1; rc1=$?
got1=$(shasum -a 256 "$W/s1/eavailW_band.pdf" 2>/dev/null | cut -d' ' -f1)
echo "step 1 rc=$rc1 sha256=$got1 $([ "$got1" = "$want1" ] && echo EQUAL || echo DIFFERS)"
PYTHONDONTWRITEBYTECODE=1 "$PDFPY" -I -B "$M/note-figround-20261121/tools/strip_stamp.py" "$W/s1/eavailW_band.pdf" "$W/s2.pdf" "$W/s2.json" > "$W/s2.log" 2>&1; rc2=$?
got2=$(shasum -a 256 "$W/s2.pdf" 2>/dev/null | cut -d' ' -f1)
echo "step 2 rc=$rc2 sha256=$got2 $([ "$got2" = "$want2" ] && echo EQUAL || echo DIFFERS); installed $([ "$have" = "$want2" ] && echo EQUAL || echo DIFFERS)"
[ $rc1 = 0 ] && [ $rc2 = 0 ] && [ "$got1" = "$want1" ] && [ "$got2" = "$want2" ] && [ "$have" = "$want2" ] && { echo "CHECK PASS"; exit 0; }
echo "CHECK FAIL"; tail -5 "$W/s1.log" "$W/s2.log"; exit 1
