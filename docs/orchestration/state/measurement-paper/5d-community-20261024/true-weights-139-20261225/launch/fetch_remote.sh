#!/bin/bash
# The test with true weights at 139.57 MeV (truew139): the read-only fetch, sent on stdin as
# `bash -s fetch <PW name>`. It prints sacct, each job's own log (names, times, the controls' answers), the digests and every file's size.
# It opens no product. For a FAILED step the last 15 lines of its error output are printed, with every decimal number replaced by <number>, because a
# message could carry a value. Copying the products home is the step `results`.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^truew139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
HIDE='s/[0-9]*\.[0-9]+([eE][-+]?[0-9]+)?|[0-9]+\.?[eE][-+]?[0-9]+|\b(nan|inf)\b/<number>/g'
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
ids=$(cut -f2 "$PW/jobs.tsv" | paste -sd, -) && [[ $ids =~ ^[0-9]+,[0-9]+,[0-9]+$ ]] || { echo "STOP not three job ids"; exit 2; }
sacct -j "$ids" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
while IFS=$'\t' read -r p id; do logs+=(logs/job-"$p-$id".out logs/job-"$p-$id".err "products-$p.sha256"); done < "$PW/jobs.tsv"
for f in jobs.tsv sent.sha256 "${logs[@]}"; do
  [ -e "$PW/$f" ] || { echo "NO FILE $f"; continue; }   # a job that never started has no log, one that did not pass may have no list
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
done
echo "== STEPS"
while IFS=$'\t' read -r name _; do
  s=$(cat "$PW/status/$name" 2>/dev/null) || s="$name rc=none seconds=none"
  echo "$s"
  if [[ $s != *" rc=0 "* ]] && [ -f "$PW/logs/task-$name.err" ]; then echo "-- $name, last lines of its error output"; tail -n 15 "$PW/logs/task-$name.err" | sed -E "$HIDE"; fi
done < "$PW/tasks-truew139.tsv"
echo "== SIZES"; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
