#!/bin/bash
# Added features and a changed resolution at 139.57 MeV (feat139-20261224): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# stdout is ONE TAR, which the launcher puts into the closed folder; nobody opens it but unpack139.py, which the director runs. It holds the job's logs and,
# only if Slurm says COMPLETED with exit code 0, the whole result folder. After any other end it holds the logs of the program's processes instead, and no result.
# stderr is committed, and this repository is public, so it shows nothing of the outcome: Slurm's record, the lines of the job's log that public() knows, and one
# sha256 of the list of all sums and names in the tar. A feature that is too small has no unfolding, so the name of an unfolding is part of the outcome. So is the
# job's length, which is shorter with fewer unfoldings: its end is in the tar's log only. Messages of tar and sha256sum can name a file, so they are dropped.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^feat139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat job.jobid) && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,AllocTRES,NodeList || { echo "FETCH-ERROR sacct"; RC=3; }
state=$(sacct -X -n -P -j "$id" -o State,ExitCode) || { echo "FETCH-ERROR sacct state"; RC=3; state=unreadable; }
public() {   # a log on stdin: the lines of known form as they are, the two that can hold names without them, any other line only counted
  awk '/^host=[^ ]+ job=[0-9]+ cpus=[0-9]+ start=[0-9TZ:-]+$/ || /^python [0-9.]+ numpy [0-9.]+ lightgbm [0-9.]+$/ {print; next}
    /^FEAT139 rc=[0-9]+ end=[0-9TZ:-]+$/ {print $1, $2; next}
    /^the two controls give the same bytes$/ || /^numbers.json is written$/ || /^slurmstepd: error: \*\*\* JOB [0-9]+ ON [a-z0-9]+ CANCELLED AT [0-9TZ:-]+ DUE TO TIME LIMIT \*\*\*$/ {print; next}
    /^the checks without training passed; to unfold: / {print "the checks without training passed"; next}
    /^STOP [A-Za-z]+: / {print "STOP by the program"; next}
    /^STOP (bad PW|mkdir under|a sent file changed|the code copy is not clean|conda|python3 is not|numpy or lightgbm does not import|the environment is not)/ {print; next}
    {n++} END {if (n) print "and other lines, in the closed folder only"}'
}
for x in out err; do
  f=logs/job-$id.$x
  if [ -f "$f" ] && [ ! -L "$f" ]; then echo "== FROM $f"; public < "$f" || RC=3; echo "== END $f"; else echo "FETCH-ERROR $f: not a plain file"; RC=3; fi
done
echo "== FILE sent.sha256"; cat sent.sha256 || RC=3; echo "== END sent.sha256"
what=(logs)
if [ "$state" = "COMPLETED|0:0" ]; then
  [ -d out ] && [ ! -L out ] || { echo "STOP no out in a completed job"; exit 3; }
  list=$(cd out && LC_ALL=C && sha256sum -- * 2>/dev/null) || { echo "STOP could not hash out"; exit 3; }
  [ "$list" = "$(cat products.sha256 2>/dev/null)" ] || { echo "STOP out is not what the job left, or products.sha256 is missing: nothing fetched"; exit 3; }
  echo "every file in out is at the sum that the job wrote"
  what+=(out)
else   # nothing of such a job is read (the rules): its results stay here
  echo "NO RESULTS FETCHED: the job's state is [$state], not COMPLETED; the tar has logs only"
  list=
  if [ -d out ] && [ ! -L out ] && compgen -G 'out/*.log' > /dev/null; then
    list=$(cd out && LC_ALL=C && sha256sum -- *.log 2>/dev/null) || { echo "STOP could not hash the logs"; exit 3; }
    what+=(out/*.log)
  fi
fi
s=$(printf '%s' "${list:+$list$'\n'}" | sha256sum) || { echo "STOP could not hash the list"; exit 3; }
echo "LIST sha256=${s%% *}"
kb=$(du -sck "${what[@]}" 2>/dev/null | tail -n 1 | cut -f1); [[ $kb =~ ^[0-9]+$ ]] && [ "$kb" -le 102400 ] || { echo "STOP more than 102400 KiB, or the size is unreadable"; exit 3; }
tar -cf - "${what[@]}" >&3 2>/dev/null || { echo "FETCH-ERROR tar"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
