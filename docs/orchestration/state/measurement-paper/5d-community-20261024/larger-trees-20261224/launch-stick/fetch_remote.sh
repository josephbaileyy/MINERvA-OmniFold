#!/bin/bash
# The measuring stick's first round: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints sacct, the job's logs, the
# receipts, read.json (the tables and the rule), fit.json, fit.npz in base64 (small: sixteen cells per fit) or, without it, the fits saved one by one, and every file's size.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^stick135-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {   # show <path under PW> <1 if it must exist> [base64]
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")${3:+ as $3}"; ${3:-cat} "$PW/$1" || RC=3; echo; echo "== END $1"
  elif [ "$2" = 1 ]; then echo "FETCH-ERROR $1: not a readable plain file"; RC=3
  else echo "== ABSENT $1"; fi
}
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256; do show "$f" 1; done
for f in log/{DONE,STOP,FAILED,stage.txt,fit.log,read.log,SHA256SUMS} read.json fit/fit.json; do show "run/$f" 0; done
n=$(stat -c %s "$PW/run/fit/fit.npz" 2>/dev/null)
if [ "${n:-0}" -gt 2000000 ]; then echo "FETCH-ERROR fit.npz has $n bytes, too many to print"; RC=3; else show run/fit/fit.npz 0 base64; fi
if [ -z "$n" ]; then   # the job didn't finish: the fits it had saved, under 2 KB each
  for f in "$PW"/run/fit/parts/*; do [ -e "$f" ] || continue; show "run/fit/parts/${f##*/}" 1 base64; done
fi
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
