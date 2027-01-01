#!/bin/bash
# Steps 0 and A of the rerun on MINERvA's new event files (step-a-launch): the read-only fetch, sent on stdin as `bash -s fetch`.
# It prints text only: Slurm's record, the job's log, and the tables' names with their sums. How many events a table, a count file or a log of the event program
# holds stays on scratch: of those files it prints names, no sizes. The tables aren't brought here. Nothing is changed or deleted.
# Exit 0: the job ended well, every table is there. 3: the job or a file is missing or not good; what exists is printed. 2: nothing printed, the job hasn't ended.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 1 ] && [ "$1" = fetch ] || { echo "STOP usage: fetch"; exit 2; }
W=$P/stepa-t1; STAGE=$W-stage; TABLES=1922; RC=0
for d in "$W" "$STAGE"; do [ -d "$d" ] && [ ! -L "$d" ] || { echo "STOP no $d"; exit 2; }; done
echo "host=$(hostname) start=$(date -u +%FT%TZ) W=$W"
id=$(cat "$STAGE/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job number"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sa=$(sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList) || { echo "FETCH-ERROR sacct"; RC=3; }
echo "$sa"
st=$(awk -F'|' -v id="$id" '$1 == id {print $5 " " $6}' <<< "$sa")
[ "$st" = "COMPLETED 0:0" ] || { echo "JOB NOT GOOD: Slurm says [$st]"; RC=3; }      # the files are still printed: they say why
for f in "$STAGE/slurm-$id.out"; do
  if [ ! -f "$f" ] || [ -L "$f" ]; then echo "MISSING $f"; RC=3
  elif [ "$(stat -c %s "$f")" -gt 2000000 ]; then echo "TOO LONG $f: $(stat -c %s "$f") bytes, its last 200 lines:"; tail -n 200 "$f"; RC=3
  else echo "== FILE $f sha256=$(sha256sum < "$f" | cut -c1-64)"; cat "$f" || RC=3; echo; echo "== END $f"; fi
done
if [ -f "$W/tables.sha256" ] && [ ! -L "$W/tables.sha256" ]; then
  echo "== TABLES: sum and name; the whole list has sha256=$(sha256sum < "$W/tables.sha256" | cut -c1-64)"; awk '{print $1 "  " $3}' "$W/tables.sha256" || RC=3
  n=$(wc -l < "$W/tables.sha256"); [ "$n" = "$TABLES" ] || { echo "NOT ALL TABLES: $n of $TABLES"; RC=3; }
  echo "== END"
else echo "MISSING $W/tables.sha256"; RC=3; fi
find "$W" -type f ! -path "$W/tables/*" -printf '%P\n' | LC_ALL=C sort || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
