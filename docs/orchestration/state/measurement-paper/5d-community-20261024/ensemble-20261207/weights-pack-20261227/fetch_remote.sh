#!/bin/bash
# The packed per-event weights of version 2: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints sacct, the job's logs, the sums
# of all packed files and their sizes, all as text. It opens no weight and no input; no log holds a value of the measurement.
P=/pscratch/sd/j/josephrb
STORE=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261227
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^wpack-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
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
for f in code/SHA256SUMS logs/tests.log logs/job-"$id".out logs/job-"$id".err run/STOP run/DONE run/prepare-0.log run/prepare-1.log \
         run/pack-0.log run/pack-1.log run/verify-0.log run/verify-1.log run/factors-0.log run/STORE.sha256; do send "$f"; done
echo "== SIZES"
if [ -d "$STORE" ]; then ( set -o pipefail; find "$STORE" -type f -printf '%s %m %P\n' | LC_ALL=C sort -k3 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
else echo "no $STORE"; fi
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
