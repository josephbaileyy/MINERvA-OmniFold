#!/bin/bash
# The setup runs of JOINT-139 (joint139-setup-20261223): read-only, sent on stdin as
#   bash -s fetch <PW name>          prints the report, each job's log and the digest and size of every product. It copies none.
#   bash -s copy <PW name> <sum>     writes one tar with the products and the records to stdout, if their list still has the sum that fetch printed
# The log goes to stderr in copy mode. No product is opened here. copy needs all 80 half-simulation files
# (16 for each of five generators), which are for the closure tests too; unpack_setup139.py puts them into their own closed folder at home. It writes, submits, changes and deletes nothing.
P=/pscratch/sd/j/josephrb
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
MAX=2000000000                                     # bytes; the products are simulation, about 430 arrays
MODE=${1:-}
{ [ "$MODE" = fetch ] && [ "$#" -eq 2 ]; } || { [ "$MODE" = copy ] && [ "$#" -eq 3 ] && [[ $3 =~ ^[0-9a-f]{64}$ ]]; } || { echo "STOP usage" >&2; exit 2; }
[[ $2 =~ ^joint139setup-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: not a PW name" >&2; exit 2; }
PW=$P/$2; RC=0; R=$PW/run
exec 3>&1; [ "$MODE" = fetch ] || exec 1>&2
[ -d "$R" ] && [ ! -L "$PW" ] && [ ! -L "$R" ] || { echo "STOP no $R"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
files() { ( cd "$PW" && find setup.json run \( -path run/tmp -o -path run/logs \) -prune -o -type f -print | LC_ALL=C sort ); }
rows=$(set -o pipefail; files | (cd "$PW" && tr '\n' '\0' | xargs -0 -r sha256sum --)) || { echo "STOP could not hash the files"; exit 2; }
sum=$(sha256sum <<< "$rows"); sum=${sum%% *}
total=$(set -o pipefail; files | (cd "$PW" && tr '\n' '\0' | xargs -0 -r stat -c %s --) | awk '{s += $1} END {printf "%d", s}') || { echo "STOP could not read the sizes"; exit 2; }
links=$(find "$PW/run" -path "$PW/run/tmp" -prune -o ! -type f ! -type d -print) || links=unreadable
[ -z "$links" ] || { echo "STOP not plain files: $links"; exit 2; }
echo "LIST files=$(wc -l <<< "$rows") bytes=$total sha256=$sum"
i=0; half=0
for g in mnvtune_v1 genie_cv genie_mec nuwro_cv gibuu_cv; do
  n=0; for s in $(seq $((2170000 + 100 * i)) $((2170015 + 100 * i))); do [[ $rows == *"  run/pairs/$g-half/pair_${g}_half_s$s.npz"* ]] && n=$((n + 1)); done
  echo "HALF $g $n of 16"; half=$((half + n)); i=$((i + 1))
done
if [ "$MODE" = copy ]; then
  [ "$half" -eq 80 ] || { echo "STOP $half of the 80 half-simulation files are there"; exit 3; }
  [ "$sum" = "$3" ] || { echo "STOP the list is not the one that was fetched"; exit 3; }
  [ "$total" -le "$MAX" ] || { echo "STOP $total bytes is over $MAX"; exit 3; }
  ( set -o pipefail; cut -c67- <<< "$rows" | tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$PW" --files-from=- >&3 ) || { echo "FETCH-ERROR tar"; RC=3; }
  echo "end=$(date -u +%FT%TZ) rc=$RC"; exit "$RC"
fi
[ ! -f "$PW/stopped.txt" ] || { echo "== STOPPED at the submission"; head -c 4000 "$PW/stopped.txt"; }
echo "== REPORT"; "$PY" -B "$PW/code/nd-unfolding/joint139/setupjobs139.py" report --run "$PW/setup.json" || { echo "FETCH-ERROR report"; RC=3; }
for f in "$R"/logs/*; do
  [ -f "$f" ] && [ ! -L "$f" ] || { echo "FETCH-ERROR $f: not a plain file"; RC=3; continue; }
  echo "== LOG ${f##*/} bytes=$(stat -c %s "$f")"; tail -n 25 "$f" | cut -c1-400
done
echo "== FILES"; echo "$rows"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
