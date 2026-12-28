#!/bin/bash
# The larger-tree test (step 1), its dry job: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints sacct, the job's own
# logs, the two parts' receipts, controls, times and peak memory, the digests and every file's size. It opens no product and prints no
# bias, gain or spread: the controls hold pass or fail, counts and the largest deviation. For a task that did not end, the last 15 lines
# of its log are printed.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^lt139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {   # show <path under PW> <1 if it must exist>
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; cat "$PW/$1" || RC=3; echo; echo "== END $1"
  elif [ "$2" = 1 ]; then echo "FETCH-ERROR $1: not a readable plain file"; RC=3
  else echo "== ABSENT $1"; fi
}
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256; do show "$f" 1; done
for f in between.json rates.json log-dry1/{DONE,STOP,FAILED,stage.log,between.log,SHA256SUMS} log-dry2/{DONE,STOP,FAILED,controls.log,rates.log,SHA256SUMS}; do show "run/$f" 0; done
for part in dry1 dry2; do
  L=$PW/run/log-$part
  echo "== TASKS $part"
  [ -s "$PW/run/queues/$part.tsv" ] || { echo "FETCH-ERROR no $part queue"; RC=3; continue; }
  while IFS=$'\t' read -r t _; do
    case "$t" in ''|'#'*) continue ;; esac
    a=$(cat "$L/$t.start" 2>/dev/null); b=$(cat "$L/$t.end" 2>/dev/null)
    m=$(sed -n -e '/^Command terminated by signal/p' -e 's/^[[:space:]]*\(Maximum resident set size[^:]*\|Exit status\): /\1=/p' "$L/tasks/$t.time" 2>/dev/null | tr '\n' ';')
    # after a kill, GNU time's own exit status is 0: the signal is the line that counts
    echo "$t start=${a:-none} end=${b:-none} $m"
    if [ -z "$b" ] && [ -f "$L/tasks/$t.log" ]; then echo "-- $t, last lines of its log"; tail -n 15 "$L/tasks/$t.log"; fi
  done < "$PW/run/queues/$part.tsv"
done
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
