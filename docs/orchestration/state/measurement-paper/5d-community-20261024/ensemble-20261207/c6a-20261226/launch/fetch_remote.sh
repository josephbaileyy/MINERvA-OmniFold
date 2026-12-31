#!/bin/bash
# Test C6a, first look at neutrons and the ECAL (c6a-20261226): the read-only log step, sent on stdin as `bash -s fetch <PW name>`. It prints Slurm's record, the job's
# log (pass or fail, counts, largest deviations, never an event), the list of products with its sha256, and every file's size. It opens no event file.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^c6a-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
for f in sent.sha256 "logs/job-$id.out" "logs/job-$id.err" products.sha256; do
  [ -e "$f" ] || { echo "NO FILE $f"; continue; }   # a job that stopped has no products.sha256
  if [ -f "$f" ] && [ ! -L "$f" ] && s=$(sha256sum < "$f"); then echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$f")"; cat "$f" || RC=3; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
done
echo "== SIZES"; find . \( -path ./src -o -path ./bld \) -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
