#!/bin/bash
# REF-G1-139's IBU units for version 2 (refg1units-20261224): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# stdout is units.tar and nothing else, and only if Slurm says COMPLETED with exit code 0; otherwise it is empty. The launcher puts it into the closed folder.
# A job that stopped itself at its time limit is COMPLETED too. Its tar holds the finished units; then the job's log says PART and names the missing ones (MISSING).
# stderr is text for the public record: Slurm's record, the job's log and the processes' logs. They name units, times and verdicts, never a value of a result.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^refg1u-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList || { echo "FETCH-ERROR sacct"; RC=3; }
state=$(sacct -X -n -P -j "$id" -o State,ExitCode) || { echo "FETCH-ERROR sacct state"; RC=3; state=unreadable; }
for f in "logs/job-$id.out" "logs/job-$id.err" sent.sha256 lanes/*.log; do
  if [ -f "$f" ] && [ ! -L "$f" ]; then echo "== FILE $f"; cat "$f" || RC=3; echo "== END $f"; else echo "FETCH-ERROR $f: not a plain file"; RC=3; fi
done
if [ "$state" = "COMPLETED|0:0" ]; then
  want=$(sed -n 's/^UNITS [0-9]* of [0-9]* PASS; units\.tar sha256=\([0-9a-f]\{64\}\)$/\1/p' "logs/job-$id.out")
  [[ $want =~ ^[0-9a-f]{64}$ ]] || { echo "STOP the job's log names no units.tar: nothing fetched"; exit 3; }
  [ -f units.tar ] && [ ! -L units.tar ] && [ "$(stat -c %s units.tar)" -le 268435456 ] || { echo "STOP units.tar is no plain file, or over 256 MiB: nothing fetched"; exit 3; }
  s=$(sha256sum < units.tar) && [ "${s%% *}" = "$want" ] || { echo "STOP units.tar is ${s%% *}, not what the job wrote: nothing fetched"; exit 3; }
  echo "LIST sha256=$want"
  grep -E '^(UNITS|PART:|MISSING) ' "logs/job-$id.out" | cut -c1-2000
  cat units.tar >&3 || { echo "FETCH-ERROR units.tar"; RC=3; }
else
  echo "NO UNITS FETCHED: the job's state is [$state], not COMPLETED"
fi
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
