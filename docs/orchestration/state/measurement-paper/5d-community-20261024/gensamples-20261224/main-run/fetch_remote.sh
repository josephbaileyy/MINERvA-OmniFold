#!/bin/bash
# The larger GENIE and NuWro samples: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints sacct, the job's logs and table, every
# file's size and, as base64 for unpack_main.py at home, the nine files of sums and GENIE's cross-section graphs. It opens no product.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^gensamples-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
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
S=
for g in genie_cv.0-10 genie_mec.0-10 nuwro.0.5-10; do for x in "$g" "${g%%.*}.10-50" "${g%%.*}.50-100"; do S="$S $x"; done; done
for f in logs/job-"$id".{out,err} run/log/{STOP,DONE,inputs.txt,genie-setup.log,nuwro-setup.log,fill-setup.log,slices.txt,fill-start.txt,graphs.log,table.tsv,slices.sha256}; do send "$f" cat; done
for x in $S; do send "run/log/merge-$x.txt" cat; done
n=0
for f in "$PW"/run/log/failed/*.txt; do [ -e "$f" ] && [ "$n" -lt 20 ] && { send "run/log/failed/${f##*/}" cat; n=$((n + 1)); }; done   # the first 20 are enough to see why
for x in $S; do send "run/$x.npz" base64; done
send run/graphs.root base64
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
