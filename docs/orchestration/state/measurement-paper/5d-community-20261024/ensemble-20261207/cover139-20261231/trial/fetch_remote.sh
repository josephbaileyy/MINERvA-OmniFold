#!/bin/bash
# Coverage of binned IBU in five observables, the trial: two pseudo-experiments of each tune: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. Written by mk_cover139.py from fetch_tail.sh.
# stdout is one tar of the job's archives and nothing else, and only if the job is done; the launcher puts it into the closed folder. stderr is text for the public record: Slurm's record,
# the logs and every file's size. The logs name runs, times and sizes, never a value of a result.
MAX_BYTES=67108864
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^cover139-trial-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%A') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,NodeList || { echo "FETCH-ERROR sacct"; RC=3; }
state=$(sacct -X -n -P -j "$id" -o State,ExitCode) || { echo "FETCH-ERROR sacct state"; RC=3; state=unreadable; }
for f in logs/job-0.{out,err} run/log/{STOP,DONE}-0 run/log/memory.txt run/log/part-?.{log,err} run/log/env-?.log run/node-?.txt run/processes-?/*.log; do
  if [ -f "$f" ] && [ ! -L "$f" ]; then echo "== FILE $f"; cat "$f" || RC=3; echo "== END $f"; else echo "== ABSENT $f"; fi
done
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
if [ "$state" = "COMPLETED|0:0" ] && [ -f run/log/DONE-0 ]; then
  parts=(part-0.tar); sum=0
  for p in "${parts[@]}"; do
    want=$(sed -n "s/^FILES [0-9]* of [0-9]*, [0-9.]* MB; $p sha256=\([0-9a-f]\{64\}\)\$/\1/p" "run/log/${p%.tar}.log")
    [[ $want =~ ^[0-9a-f]{64}$ ]] && [ -f "run/$p" ] && [ ! -L "run/$p" ] || { echo "STOP $p: its log names no such archive: nothing fetched"; exit 3; }
    s=$(sha256sum < "run/$p") && [ "${s%% *}" = "$want" ] || { echo "STOP $p is ${s%% *}, not what the job wrote: nothing fetched"; exit 3; }
    sum=$(( sum + $(stat -c %s "run/$p") ))
    echo "LIST $p sha256=$want"
  done
  [ "$sum" -le "$MAX_BYTES" ] || { echo "STOP the archives have $sum bytes, more than $MAX_BYTES: nothing fetched"; exit 3; }
  tar -C run -cf - "${parts[@]}" >&3 || { echo "FETCH-ERROR the archives"; RC=3; }
else
  echo "NO FILES FETCHED: the job's state is [$state], or it isn't done"
fi
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
