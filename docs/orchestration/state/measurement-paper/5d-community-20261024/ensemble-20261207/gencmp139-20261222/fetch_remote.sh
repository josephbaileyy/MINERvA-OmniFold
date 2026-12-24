#!/bin/bash
# Table IV's generator rebuild at DEF 139 (gencmp139-20261222): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# It prints sacct, the job's logs, the output digests and rebuild.json, and the size of every file. No npz is printed.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^gencmp139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
for f in "$PW"/logs/job-"$id".out "$PW"/logs/job-"$id".err "$PW"/sent.sha256 "$PW"/out.sha256 "$PW"/out/rebuild.json; do
  if [ -f "$f" ] && [ ! -L "$f" ] && s=$(sha256sum < "$f"); then
    echo "== FILE ${f#"$PW"/} sha256=${s%% *} bytes=$(stat -c %s "$f")"; cat "$f" || RC=3; echo; echo "== END ${f#"$PW"/}"
  else echo "FETCH-ERROR ${f#"$PW"/}: not a readable plain file"; RC=3; fi
done
echo "== SIZES"; find "$PW" -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
