#!/bin/bash
# LL5D-139's read-only fetch, sent on stdin by connect139.sh as `bash -s logs|products <folder name>`. It writes, submits and deletes nothing.
#   logs      sacct, the job logs, every launch-run.json, a step's text output and JSON, and the log of each member that did not pass. No product is opened
#   products  one tar on stdout of the folder's results (step/, or pilot/, or main/ and repeat/), and nothing on stdout if a record is missing or not a
#             PASS, or if the files pass 3 GB together. Its log goes to stderr. The class check at home hashes every file
P=/pscratch/sd/j/josephrb; LIMIT=3000000000
name='^(ll5d139-(calib|vicheck|gate-g18|gate-ar23|pilot|main)|ensemble-debug-ll5d139)-[0-9]{8}T[0-9]{6}Z$'
say() { echo "$@" >&2; }
[ "$#" -eq 2 ] && [[ $1 =~ ^(logs|products)$ && $2 =~ $name ]] || { say "STOP usage: logs|products <folder name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { say "STOP no $PW"; exit 2; }
cd "$PW" || exit 2
bad() { say "FETCH-ERROR $*"; RC=3; }
passed() { [ -f "$1" ] && grep -qE '^ "verdict": "PASS",?$' "$1"; }
if [ "$1" = products ]; then
  say "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
  what=()
  case "$2" in
    ll5d139-main-*) what=(main repeat)
      for i in $(seq 0 264); do passed "main/task-$i/launch-run.json" || bad "main/task-$i has no PASS record"; done
      for i in $(seq 0 67); do passed "repeat/job-$i/launch-run.json" || bad "repeat/job-$i has no PASS record"; done ;;
    ll5d139-pilot-*) what=(pilot); for i in 0 1 2; do passed "pilot/task-$i/launch-run.json" || bad "pilot/task-$i has no PASS record"; done ;;
    ll5d139-*) what=(step); for d in step/*/; do passed "${d}launch-run.json" || bad "$d has no PASS record"; done ;;
    *) bad "a debug folder has no products" ;;
  esac
  [ "$RC" = 0 ] || { say "nothing sent; end=$(date -u +%FT%TZ) rc=$RC"; exit "$RC"; }
  odd=$(find "${what[@]}" ! -type f ! -type d | head -3); [ -z "$odd" ] || { bad "not plain files: $odd"; exit 3; }
  read -r n b < <(find "${what[@]}" -type f -printf '%s\n' | awk '{b += $1} END {printf "%d %.0f\n", NR, b}')
  say "files=$n bytes=$b"
  [ "$n" -gt 0 ] && [ "$b" -le "$LIMIT" ] || { bad "$b bytes pass the limit $LIMIT"; exit 3; }
  tar -cf - "${what[@]}" || bad "tar"
  say "end=$(date -u +%FT%TZ) rc=$RC"; exit "$RC"
fi
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
ids=$(awk '$1 ~ /^[0-9]+$/ {printf "%s%s", c, $1; c = ","}' jobs.txt)
if [ -n "$ids" ]; then sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || bad sacct; else echo "jobs: none recorded"; fi
show() { echo "== FILE $1 sha256=$(sha256sum < "$1" | cut -d' ' -f1) bytes=$(stat -c %s "$1")"; cat "$1" || bad "cat $1"; echo; }
while IFS= read -r f; do show "$f"; done < <(find logs jobs.txt tables/roster139.tsv first debug pilot main repeat step set-aside -maxdepth 3 -type f \
  \( -path 'logs/*' -o -name jobs.txt -o -name launch-run.json -o -path 'step/*/*.txt' -o -path 'step/*/*.json' \) ! -name '*.npz' 2>/dev/null | LC_ALL=C sort)
# the logs of members that did not pass, first 8,000 bytes and last 4,000 of each
while IFS= read -r r; do
  d=${r%/launch-run.json}
  for m in $(awk -F'"' '/^  "ll5d_/ {m = $2} /^   "verdict": "FAIL"/ {print m}' "$r"); do
    for f in "$d/logs/$m.out" "$d/logs/$m.err"; do [ ! -f "$f" ] || { echo "== FAILED-MEMBER $f"; head -c 8000 "$f"; echo; echo "-- its end"; tail -c 4000 "$f"; echo; }; done
  done
done < <(find debug pilot main repeat -name launch-run.json 2>/dev/null | LC_ALL=C sort)
echo "== SIZES"; find . -path ./deploy -prune -o -type f -printf '%s %P\n' | awk '{n++; b += $1} END {printf "files=%d bytes=%.0f\n", n, b}'
echo "in all: $(find . -xdev | wc -l) files and folders, the checkouts included"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
