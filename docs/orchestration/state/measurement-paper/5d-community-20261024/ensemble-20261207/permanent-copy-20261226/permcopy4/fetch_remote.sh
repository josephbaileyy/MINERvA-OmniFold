#!/bin/bash
# The copy of the products of version 2's new runs: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints sacct, the job's logs, its report
# with one line per file, and the size of every file in the run folder on scratch. It reads nothing in the project space. All of it is text.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^permcopy4-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
send() {   # send <path under PW>
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== cat $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; cat "$PW/$1" || RC=3; echo "== END $1"
  else echo "== ABSENT $1"; fi
}
for f in code/SHA256SUMS logs/tests.log logs/job-"$id".out logs/job-"$id".err run/STOP run/DONE run/copy.log run/copy.err run/REPORT-"$id".tsv run/weights.log run/weights.err run/WEIGHTS-"$id".tsv; do send "$f"; done
echo "== SIZES"
( set -o pipefail; find "$PW" -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
