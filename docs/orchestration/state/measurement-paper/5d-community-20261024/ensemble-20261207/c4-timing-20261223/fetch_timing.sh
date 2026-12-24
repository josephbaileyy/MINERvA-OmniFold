#!/bin/bash
# C4's timing fit (c4-timing-20261223): the read-only fetch, sent on stdin as `bash -s fetch <root's name>`.
# It prints sacct, the job's log and timing.json (seconds, versions, sha256s). There is no product. Nothing on the cluster is changed.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^c4timing-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <root's name>"; exit 2; }
R=$P/$2; RC=0
[ -d "$R" ] && [ ! -L "$R" ] && cd "$R" || { echo "STOP no $R"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) root=$R"
id=$(cat timing.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NNodes,NodeList || { echo "FETCH-ERROR sacct"; RC=3; }
for f in "logs/timing-$id.out" "logs/timing-$id.err" timing/timing.json; do
  if [ -f "$f" ] && [ ! -L "$f" ] && s=$(sha256sum < "$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$f")"; cat "$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
done
echo "== COUNTS $(find . | wc -l) files and folders, $(du -sk . | cut -f1) KiB"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
