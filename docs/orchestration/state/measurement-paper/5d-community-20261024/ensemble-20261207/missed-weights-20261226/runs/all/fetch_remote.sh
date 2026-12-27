#!/bin/bash
# Version 2's variations with the missed events' own weights, step all: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. Written by
# mk_steps.py. It prints sacct, the job's logs, every file's size and, compressed and as base64, each part's table and the archive of its small files (records,
# products, side files, logs), for unpack.py at home. It opens no product and reads nothing in the project space.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^fv5d-all-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
gz64() { ( set -o pipefail; gzip -n -c "$1" | base64 ); }
send() {   # send <path under PW> <cat|gz64>; the checksum and the size are the file's own, before it is compressed
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== $2 $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; "$2" "$PW/$1" || RC=3; echo "== END $1"
  else echo "== ABSENT $1"; [ "$2" = cat ] || RC=3; fi
}
for f in logs/job-{0,1,2,3}.{out,err} run/log/{STOP,DONE}-{0,1,2,3} run/log/part-{0,1,2,3}/{env.log,SHA256SUMS}; do send "$f" cat; done
for f in run/part-{0,1,2,3}.{tsv,tar}; do send "$f" gz64; done   # a part that failed is wanted, too
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
