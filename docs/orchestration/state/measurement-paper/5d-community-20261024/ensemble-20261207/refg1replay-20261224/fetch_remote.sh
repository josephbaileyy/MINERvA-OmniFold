#!/bin/bash
# REF-G1-139's replay (refg1replay-20261224): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# stdout is ONE TAR: the job's two logs and, only if Slurm says COMPLETED with exit code 0, the two units with their markers. stderr is text: Slurm's record,
# the logs in full and the sha256 of every fetched file. Nothing is changed or deleted. 135 MeV only; no version-2 file is named.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^refg1r-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList || { echo "FETCH-ERROR sacct"; RC=3; }
state=$(sacct -X -n -P -j "$id" -o State,ExitCode) || { echo "FETCH-ERROR sacct state"; RC=3; state=unreadable; }
for f in "logs/job-$id.out" "logs/job-$id.err" sent.sha256; do
  if [ -f "$f" ] && [ ! -L "$f" ]; then echo "== FILE $f"; cat "$f" || RC=3; echo "== END $f"; else echo "FETCH-ERROR $f: not a plain file"; RC=3; fi
done
what=(logs)
if [ "$state" = "COMPLETED|0:0" ]; then
  [ -d out ] && [ ! -L out ] || { echo "STOP no out in a completed job"; exit 3; }
  list=$(cd out && LC_ALL=C && sha256sum -- *) || { echo "STOP could not hash out"; exit 3; }
  [ "$list" = "$(cat products.sha256)" ] || { echo "STOP out is not what the job left, or products.sha256 is missing: nothing fetched"; exit 3; }
  [ "$(ls out | tr '\n' ' ')" = "central.done central.npz gibu1.done gibu1.npz " ] || { echo "STOP out does not hold the two units and nothing else"; exit 3; }
  echo "$list"
  echo "every file in out is at the sum that the job wrote"
  what+=(out)
else
  echo "NO UNITS FETCHED: the job's state is [$state], not COMPLETED; the tar has the logs only"
fi
kb=$(du -sck "${what[@]}" | tail -n 1 | cut -f1); [[ $kb =~ ^[0-9]+$ ]] && [ "$kb" -le 10240 ] || { echo "STOP more than 10240 KiB, or the size is unreadable"; exit 3; }
tar -cf - "${what[@]}" >&3 || { echo "FETCH-ERROR tar"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
