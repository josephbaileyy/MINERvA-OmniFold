#!/bin/bash
# The hydrogen half at DEF 139 (gencmpH139-20261222): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It
# prints sacct, the job's logs, the digests, every JSON record and the size of every output. No npz is printed.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^gencmpH139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 stage.sha256 out.sha256 out/flats.json out/h135/rebuild.json out/h139/rebuild.json \
         out/genie135/mp3a_build.json out/genie139/mp3a_build.json; do
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
done
echo "== SIZES"; find "$PW" -path "$PW/stage" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
