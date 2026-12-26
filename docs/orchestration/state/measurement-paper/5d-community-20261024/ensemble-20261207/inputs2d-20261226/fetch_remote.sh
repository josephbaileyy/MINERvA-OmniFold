#!/bin/bash
# The 2D run's input files (inputs2d-20261226): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# Text only: Slurm's record, the logs, and the small records of the finished tasks (*.done and weights_*.json) with the size of every file in out. They hold
# counts, sums and mean ratios of simulated weights, no cross section. The event files stay at NERSC. Nothing is changed or deleted.
P=/pscratch/sd/j/josephrb
exec 2>&1
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^inputs2d-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList || { echo "FETCH-ERROR sacct"; RC=3; }
shopt -s nullglob
for f in "logs/job-$id.out" "logs/job-$id.err" sent.sha256 lanes/*.log out/*.done out/detector/*.done out/weights_*.json; do
  if [ ! -f "$f" ] || [ -L "$f" ]; then echo "FETCH-ERROR $f: not a plain file"; RC=3
  elif [ "$(stat -c %s "$f")" -gt 1048576 ]; then echo "FETCH-ERROR $f: over 1 MiB, not printed"; RC=3
  else echo "== FILE $f"; cat "$f" || RC=3; echo; echo "== END $f"; fi
done
[ ! -d out ] || find out -type f -printf 'OUT %s %p\n' | LC_ALL=C sort -k3 || { echo "FETCH-ERROR list of out"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
