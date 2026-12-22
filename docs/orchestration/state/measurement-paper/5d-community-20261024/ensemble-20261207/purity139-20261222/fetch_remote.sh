#!/bin/bash
# The purity-subtracted fits at 139.57 MeV (purity139-20261222): the read-only fetch, sent on stdin as
# `bash -s fetch <PW name>`. It prints sacct, the job's own log, each step's return code and time, the digests and every file's size.
# It opens no product. The data step's own output holds its total cross section, so no step's output is printed: for a FAILED step the last 15
# lines of its error output are. Copying the products home is a separate step.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^purity139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 products.sha256; do
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
done
echo "== STEPS"
while IFS=$'\t' read -r name _; do
  s=$(cat "$PW/status/$name" 2>/dev/null) || s="$name rc=none seconds=none"
  echo "$s"
  if [[ $s != *" rc=0 "* ]] && [ -f "$PW/logs/task-$name.err" ]; then echo "-- $name, last lines of its error output"; tail -n 15 "$PW/logs/task-$name.err"; fi
done < "$PW/tasks-139.tsv"
f=out/background_share.json                        # its digest only; its content is not printed
if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then echo "== SHARE $f sha256=${s%% *}"
else echo "== SHARE $f missing"; tail -n 15 "$PW/logs/background_share.err"; fi
echo "== SIZES"; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
