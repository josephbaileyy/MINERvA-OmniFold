#!/bin/bash
# The comparison with and without W (w-launch-20261224): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints
# sacct, the job's logs, each row's exit code, seconds, log and time record, the digests, the report and the size of every output.
# No product is printed: the unfolded cross sections stay on scratch.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^wstudy-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {   # show <file>: one file, at most 200 kB of it
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; head -c 200000 "$PW/$1" || RC=3; echo; echo "== END $1"
  else echo "FETCH-ERROR $1: not a readable plain file"; RC=3; fi
}
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 order.txt products.sha256 analyze.err report.json; do show "$f"; done
for f in "$PW"/rows/*; do [ -e "$f" ] && show "rows/${f##*/}"; done
echo "== SIZES"; find "$PW" -path "$PW/repo" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
