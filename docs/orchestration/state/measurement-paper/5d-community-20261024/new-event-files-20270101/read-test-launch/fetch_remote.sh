#!/bin/bash
# Step P of the rerun on MINERvA's new event files (read-test-launch): the read-only fetch, sent on stdin as `bash -s fetch`.
# It prints text only: Slurm's record, the job's log, the verdict, times, the column list and the new files' columns with their sizes. The event program's own
# logs (W/evlogs) hold event counts: only their names and sizes are printed. Nothing is changed or deleted.
# Exit 0: the job ended well, every file is here. 3: the job or a file is missing or not good; what exists is printed. 2: nothing printed, the job hasn't ended.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 1 ] && [ "$1" = fetch ] || { echo "STOP usage: fetch"; exit 2; }
W=$P/newread-p1; STAGE=$W-stage; RC=0
for d in "$W" "$STAGE"; do [ -d "$d" ] && [ ! -L "$d" ] || { echo "STOP no $d"; exit 2; }; done
echo "host=$(hostname) start=$(date -u +%FT%TZ) W=$W"
id=$(cat "$STAGE/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job number"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sa=$(sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList) || { echo "FETCH-ERROR sacct"; RC=3; }
echo "$sa"
st=$(awk -F'|' -v id="$id" '$1 == id {print $5 " " $6}' <<< "$sa")
[ "$st" = "COMPLETED 0:0" ] || { echo "JOB NOT GOOD: Slurm says [$st]"; RC=3; }      # the files are still printed: they say why
for f in "$STAGE/slurm-$id.out" "$W/result.json" "$W/times.json" "$W/columns.json" "$W/look-data.json" "$W/look-mc0.json"; do
  if [ ! -f "$f" ] || [ -L "$f" ]; then echo "MISSING $f"; RC=3
  elif [ "$(stat -c %s "$f")" -gt 2000000 ]; then echo "TOO LONG $f: $(stat -c %s "$f") bytes, its last 200 lines:"; tail -n 200 "$f"; RC=3
  else echo "== FILE $f sha256=$(sha256sum < "$f" | cut -c1-64)"; cat "$f" || RC=3; echo; echo "== END $f"; fi
done
find "$W" -type f -printf '%P %s bytes\n' | LC_ALL=C sort || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
