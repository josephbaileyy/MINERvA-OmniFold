#!/bin/bash
# The pass over the event files for the other eleven run periods (movedrest-20270101): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# It prints text only: Slurm's record, the logs, the records, the comparisons' reports (counts and sums), the list of headers and the products' sums. The ROOT files stay. Nothing is changed or deleted.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^movedrest-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sa=$(sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList) || { echo "FETCH-ERROR sacct"; RC=3; }
echo "$sa"
st=$(awk -F'|' -v id="$id" '$1 == id {print $5 " " $6}' <<< "$sa")
[ "$st" = "COMPLETED 0:0" ] || { echo "JOB NOT GOOD: Slurm says [$st]"; RC=3; }      # the files are still printed: they say why
mapfile -t periods < periods.txt
files=("logs/job-$id.out" "logs/job-$id.err" logs/setup.txt sent.sha256 products.sha256 logs/run-all.txt work/check-all.json)
for p in "${periods[@]}"; do files+=("logs/run-$p.txt" "work/$p/records.json" "work/$p/check.json" "work/$p/headers.sha256" "work/$p/logs/build.log" "work/$p/logs/$p.log"); done
for f in "${files[@]}"; do
  if [ ! -f "$f" ] || [ -L "$f" ]; then echo "MISSING $f"; RC=3
  elif [ "$(stat -c %s "$f")" -gt 2000000 ]; then echo "TOO LONG $f: $(stat -c %s "$f") bytes, its last 200 lines:"; tail -n 200 "$f"; RC=3
  else echo "== FILE $f"; cat "$f" || RC=3; echo "== END $f"; fi
done
for p in "${periods[@]}"; do stat -c '%n %s bytes' "work/$p/$p.root" || RC=3; done
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
