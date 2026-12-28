#!/bin/bash
# The loop tests: the read-only fetch for the jobs after the first, sent on stdin as `bash -s fetch <PW name> <trees|nets|trees2>`. It prints sacct,
# the job's own logs, times, peak memory, the digests and every file's size. It opens no product and prints no bias, gain or spread: they are
# read once, by lp_read.py. controls.log holds pass or fail, counts and the largest control deviation; which run failed stays in controls.json.
# prep/NO-D says why test D stopped. For a run that did not end, the last 15 lines of its log.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 3 ] && [ "$1" = fetch ] && [[ $2 =~ ^loop139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ $3 =~ ^(trees|nets|trees2)$ ]] || { echo "STOP usage: fetch <PW name> <trees|nets|trees2>"; exit 2; }
M=$3; PW=$P/$2; L=$PW/run/log-$M; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW job=loop_$M"
ID=job-$M.jobid
[ "$M" != trees2 ] || { M=trees; L=$PW/run/log-trees; }   # its log has the stopped job's name, and that one's is log-trees-first
id=$(cat "$PW/$ID") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {   # show <path under PW> <1 if it must exist>
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; cat "$PW/$1" || RC=3; echo; echo "== END $1"
  elif [ "$2" = 1 ]; then echo "FETCH-ERROR $1: not a readable plain file"; RC=3
  else echo "== ABSENT $1"; fi
}
usage() { sed -n -e '/^Command terminated by signal/p' -e 's/^[[:space:]]*\(Maximum resident set size[^:]*\|Exit status\): /\1=/p' "$1" 2>/dev/null | tr '\n' ';'; }
for f in logs/job-"$id".out logs/job-"$id".err; do show "$f" 1; done
for f in DONE STOP FAILED SHA256SUMS todo.txt controls.log; do show "run/log-$M/$f" 0; done
echo "== TASKS"
if [ "$M" = first ]; then
  for f in stage.log prepare.log prepare.time rates.log; do show "run/log-first/$f" 0; done
  for f in sent.sha256 run/stage.json run/rates.json run/prep/NO-D; do show "$f" 0; done
else
  show "run/log-$M/verify-stage.log" 0; show "run/log-$M/finished.log" 0
fi
[ -s "$PW/run/queues/$M.tsv" ] || { echo "FETCH-ERROR no $M queue"; RC=3; }
while IFS=$'\t' read -r t _; do
  case "$t" in ''|'#'*) continue ;; esac
  a=$(cat "$L/$t.start" 2>/dev/null); b=$(cat "$L/$t.end" 2>/dev/null)
  echo "$t start=${a:-none} end=${b:-none} $(usage "$L/tasks/$t.time")"
  if [ -z "$b" ] && [ -f "$L/tasks/$t.log" ]; then echo "-- $t, last lines of its log"; tail -n 15 "$L/tasks/$t.log"; fi
done < "$PW/run/queues/$M.tsv"
echo "== SIZES"
# the other job may be running: a temporary file that it renames during the listing is not an error
( set -o pipefail; find "$PW" -ignore_readdir_race -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
