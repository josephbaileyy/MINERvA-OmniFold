#!/bin/bash
# Pions and protons, step 1 (pions-20270119): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints sacct, the
# job's logs, the three programs' text files and the size of every output. The file with a row per event stays on scratch.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^pions-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {   # show <file>: one file; more than 1 MB of it is an error, never a silent cut
  local s n
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1") && n=$(stat -c %s "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$n"; head -c 1000000 "$PW/$1" || RC=3; echo; echo "== END $1"
    [ "$n" -le 1000000 ] || { echo "FETCH-ERROR $1: only its first 1000000 bytes"; RC=3; }
  else echo "FETCH-ERROR $1: not a readable plain file"; RC=3; fi
}
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256; do show "$f"; done
for f in "$PW"/out/*; do [ -e "$f" ] && show "out/${f##*/}"; done
echo "== SIZES"; find "$PW" -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
