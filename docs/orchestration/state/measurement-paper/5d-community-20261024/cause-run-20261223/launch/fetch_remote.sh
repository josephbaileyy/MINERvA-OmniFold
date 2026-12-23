#!/bin/bash
# CAUSE-RUN: the read-only fetch, sent on stdin as `bash -s fetch <PW name>` or `bash -s copy <PW name>`.
#   fetch   prints sacct, the job's logs, the checks, each task's times and peak memory, the digests and every file's size. It opens no product:
#           the logs hold names, counts, times and passes, never a sum.
#   copy    writes one tar with the products, their digests and the checks to stdout, and nothing else there. The products are private:
#           the launcher puts the tar in a results folder of the hub.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [[ $1 =~ ^(fetch|copy)$ ]] && [[ $2 =~ ^cause-(all|first|second)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch|copy <PW name>" >&2; exit 2; }
PW=$P/$2; L=$PW/run/log; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW" >&2; exit 2; }
if [ "$1" = copy ]; then
  for f in SHA256SUMS check.json; do [ -s "$L/$f" ] || { echo "STOP no log/$f: the job has not ended" >&2; exit 2; }; done
  ( cd "$PW/run" && sha256sum -c --quiet --strict log/SHA256SUMS ) >&2 || { echo "STOP a product changed" >&2; exit 2; }
  tar -C "$PW/run" -cf - runs log/SHA256SUMS log/check.json stage.json || exit 3
  exit 0
fi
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
for f in run/stage.json run/log/DONE run/log/STOP run/log/env.log run/log/stage.log run/log/pretasks.txt run/log/gate.err run/log/check.log run/log/check.json run/log/SHA256SUMS; do show "$f" 0; done
echo "== TASKS"
[ -s "$L/queue.txt" ] || [ -s "$L/STOP" ] || { echo "FETCH-ERROR no queue"; RC=3; }
while IFS= read -r t; do
  a=$(cat "$L/$t.start" 2>/dev/null); b=$(cat "$L/$t.end" 2>/dev/null); n=
  [ ! -e "$L/$t.left" ] || n="not started (no time left, or STOP)"
  [ ! -e "$L/$t.failed" ] || n="FAILED $(cat "$L/$t.failed")"
  m=$(sed -n -e '/^Command terminated by signal/p' -e 's/^[[:space:]]*\(Maximum resident set size[^:]*\|Exit status\): /\1=/p' "$L/$t.time" 2>/dev/null | tr '\n' ';')
  echo "$t start=${a:-none} end=${b:-none} $n $m"
  if [ -f "$L/$t.log" ]; then echo "-- $t"; tail -n 15 "$L/$t.log"; fi
done < <(cat "$L/pretasks.txt" "$L/queue.txt" 2>/dev/null)
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
