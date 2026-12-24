#!/bin/bash
# Added features and a changed resolution at 139.57 MeV (feat139-20261224): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# stdout is ONE TAR with the job's result folder and its logs. IT HOLDS THE RESULTS: the launcher puts it into the closed folder, and nobody opens it but unpack139.py.
# stderr is committed, so it holds nothing of the outcome: Slurm's record, the job's log without the names of the unfoldings (a feature that is too small has none),
# and one sha256 of the list of all sums and names. That list and the full log are in the tar.
# There is a tar only if Slurm says COMPLETED with exit code 0. After any other end stdout is empty, and stderr has the logs of the processes that failed.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^feat139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,AllocTRES,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
state=$(sacct -X -n -P -j "$id" -o State,ExitCode) || { echo "FETCH-ERROR sacct state"; RC=3; state=unreadable; }
for f in "logs/job-$id.out" "logs/job-$id.err" sent.sha256; do
  if [ -f "$f" ] && [ ! -L "$f" ]; then
    echo "== FILE $f"; sed 's/; to unfold: .*/; to unfold: (named in the tar only)/' "$f" || RC=3; echo "== END $f"
  else echo "FETCH-ERROR $f: not a plain file"; RC=3; fi
done
if [ "$state" != "COMPLETED|0:0" ]; then   # nothing of such a job is read (the rules), so its results stay here; only what the failed processes said is shown
  for f in out/*.log; do
    [ -f "$f" ] && [ ! -L "$f" ] && grep -qE '^STOP |^Traceback |Error' "$f" || continue
    echo "== LAST LINES $f"; tail -n 30 "$f" || RC=3; echo "== END $f"
  done
  echo "NO RESULTS FETCHED: the job's state is [$state], not COMPLETED"; echo "end=$(date -u +%FT%TZ) rc=$RC"; exit "$RC"
fi
[ -d out ] && [ ! -L out ] || { echo "STOP no out in a completed job"; exit 3; }
list=$(cd out && LC_ALL=C && sha256sum -- *) || { echo "STOP could not hash out"; exit 3; }
[ "$list" = "$(cat products.sha256)" ] || { echo "STOP out is not what the job left, or products.sha256 is missing: no results fetched"; exit 3; }
echo "every file in out is at the sum that the job wrote"
s=$(sha256sum <<< "$list") || { echo "STOP could not hash the list"; exit 3; }
echo "LIST sha256=${s%% *}"
kb=$(du -sk out | cut -f1); [[ $kb =~ ^[0-9]+$ ]] && [ "$kb" -le 102400 ] || { echo "STOP out is over 102400 KiB, or its size is unreadable"; exit 3; }
tar -cf - out logs >&3 || { echo "FETCH-ERROR tar"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
