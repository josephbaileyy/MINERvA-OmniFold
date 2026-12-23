#!/bin/bash
# The missed-event test at 139.57 MeV, after its first run: the read-only fetch for the main job or Part B, sent on stdin as
# `bash -s fetch <PW name> <main|partb>`. As the first run's (launch/fetch_remote.sh): sacct, the job's own logs, times, peak memory, the
# digests and every file's size. It opens no product and prints no error quantity (declaration, section 11, item 2). controls.log holds pass
# or fail, counts and the largest control deviation; partb.log the same, and seconds. For a task that did not end, the last 15 lines of its log.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 3 ] && [ "$1" = fetch ] && [[ $2 =~ ^met139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ $3 =~ ^(main|partb)$ ]] || { echo "STOP usage: fetch <PW name> <main|partb>"; exit 2; }
M=$3; PW=$P/$2; L=$PW/run/log-$M; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW job=met_$M"
id=$(cat "$PW/job-$M.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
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
for f in DONE STOP FAILED env.log SHA256SUMS; do show "run/log-$M/$f" 0; done
echo "== TASKS"
if [ "$M" = partb ]; then
  show run/log-partb/partb.log 0
  echo "partb $(usage "$L/partb.time")"
else
  for f in verify-stage.log controls.log; do show "run/log-main/$f" 0; done
  [ -s "$PW/run/queues/main.tsv" ] || { echo "FETCH-ERROR no main queue"; RC=3; }
  while IFS=$'\t' read -r t _; do
    case "$t" in ''|'#'*) continue ;; esac
    a=$(cat "$L/$t.start" 2>/dev/null); b=$(cat "$L/$t.end" 2>/dev/null)
    echo "$t start=${a:-none} end=${b:-none} $(usage "$L/tasks/$t.time")"
    if [ -z "$b" ] && [ -f "$L/tasks/$t.log" ]; then echo "-- $t, last lines of its log"; tail -n 15 "$L/tasks/$t.log"; fi
  done < "$PW/run/queues/main.tsv"
fi
echo "== SIZES"
# the other job may be running: a temporary file that it renames during the listing is not an error
( set -o pipefail; find "$PW" -ignore_readdir_race -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
