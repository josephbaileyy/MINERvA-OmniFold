#!/bin/bash
# The two tunes' truth ratios at DEF 139 (tunes139-20261222): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It
# prints sacct, the job's logs, the digests and the small records, and the size of every output. No array is
# printed. The job's log does show each ratio's minimum, maximum and median distance from 1; no measured value is in them.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^tunes139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 out/out.sha256 out/tunes139.json out/prep/config-f1.json \
         out/gen5d139/genie_v3_g18_xsec5d.meta.json out/gen5d139/genie_v3_ar23_xsec5d.meta.json; do
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
done
echo "== SIZES"; find "$PW" -path "$PW/repo" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
