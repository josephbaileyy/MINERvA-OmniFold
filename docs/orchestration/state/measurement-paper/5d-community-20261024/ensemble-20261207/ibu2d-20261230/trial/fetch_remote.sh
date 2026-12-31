#!/bin/bash
# Binned IBU in pT and p-parallel, the trial: one variation of each kind, the central value and three replicas: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. Written by
# mk_ibu2d.py. It prints sacct, the job's logs, every file's size, and the tables and archives as base64, for unpack_ibu2d.py at home. It opens no result.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^ibu2d-trial-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
send() {   # send <path under PW> <cat|base64>
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== $2 $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; "$2" "$PW/$1" || RC=3; echo "== END $1"
  else echo "== ABSENT $1"; [ "$2" = cat ] || RC=3; fi
}
for f in logs/job-0.{out,err} run/log/{STOP,DONE}-0 run/log/part-0/{env.log,SHA256SUMS,memory.txt}; do send "$f" cat; done
for f in run/part-0.{tsv,tar} run/results.tar run/part-replicas-1-3.{tsv,tar}; do send "$f" base64; done   # a part that failed is wanted, too
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
