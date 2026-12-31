#!/bin/bash
# GiBUU on carbon (gibuu-carbon-20270104): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# It prints sacct, the job's logs, the digests and the JSON records, the end of each GiBUU log, and shift139.npz in base64 (under 5 MB).
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^gibuuc-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
st=$(sacct -X -n -P -j "$id" -o State) || { echo "STOP sacct"; exit 3; }
case $st in COMPLETED|FAILED|TIMEOUT|CANCELLED*|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE) ;; *) echo "STOP job $id has not ended [$st]"; exit 3 ;; esac   # a failed job: only for its logs
show() {   # show <file> <command>: one file, framed, with its digest and size
  local f=$1 s; shift
  if [ -f "$f" ] && [ ! -L "$f" ] && s=$(sha256sum < "$f"); then
    echo "== FILE ${f#"$PW"/} sha256=${s%% *} bytes=$(stat -c %s "$f")"; "$@" "$f" || RC=3; echo; echo "== END ${f#"$PW"/}"
  else echo "FETCH-ERROR ${f#"$PW"/}: not a readable plain file"; RC=3; fi
}
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 inputs-copy.sha256 products.sha256 bal/balance.json out/shift139.json out/rebuild.json; do show "$PW/$f" cat; done
for f in "$PW"/gen/*/gibuu.log; do show "$f" tail -n 5; done
show "$PW/out/shift139.npz" base64
echo "== SIZES"; find "$PW" -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
