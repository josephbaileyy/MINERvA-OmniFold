#!/bin/bash
# Counts for ERRATUM.md: the tracked *.json files that a0l.py's committed_index() hashed in run b5d82620.
# Reads only the tree listing at b00fac6e (git ls-tree); it opens no file's contents.
# Usage: bash erratum_counts.sh > erratum-counts.txt   (from anywhere inside the repository)
set -euo pipefail
C=b00fac6efe524f026fb4c1b973dca60f46d3b59a
L=$(git -C "$(git rev-parse --show-toplevel)" ls-tree -r --name-only "$C" -- docs/orchestration/state nd-unfolding | grep '\.json$')
P=docs/orchestration/state/measurement-paper/5d-community-20261024/fd
echo "commit $C"
echo "total_json_hashed $(printf '%s\n' "$L" | wc -l | tr -d ' ')"
echo "## readout folders"
for d in "$P/readout/" "$P/with-cpl/" "$P/with-vf/" "nd-unfolding/pv-ladder/readouts/"; do
  echo "$(printf '%s\n' "$L" | grep -c "^$d") $d"
done
echo "## ibu-coverage folders (paths only; their bytes were hashed)"
printf '%s\n' "$L" | grep "^$P/ibu-coverage-" || true
echo "## per top-level directory (docs/orchestration/state/<dir> or nd-unfolding/<dir>; a file at the root counts as itself)"
printf '%s\n' "$L" | awk -F/ '{ if ($1 == "docs") k = (NF > 4 ? $1"/"$2"/"$3"/"$4 : $0); else k = (NF > 2 ? $1"/"$2 : $0); c[k]++ }
  END { for (k in c) print c[k], k }' | sort -k2
