#!/bin/bash
# Two further tests for Sec. 4.4 (sec44-20261230): the read-only fetch of both jobs, sent on stdin as `bash -s fetch <PW name>`.
# stdout is ONE TAR, which the launcher puts into the closed folder; nobody opens it but unpack139.py. It holds both jobs' logs and, for each job that Slurm
# calls COMPLETED with exit code 0, its whole result folder. Of any other job it holds the logs of the program's processes instead, and no result.
# stderr is committed, and this repository is public: it shows Slurm's record, the lines of the jobs' logs that public() knows, and one sha256 of the list of
# all sums and names in the tar. Any other line is only said to exist. Messages of tar and sha256sum can name a file, so they are dropped.
P=/pscratch/sd/j/josephrb
export LC_ALL=C
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^sec44-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
declare -A id
for t in eav res; do
  id[$t]=$(cat "job-$t.jobid") && [[ ${id[$t]} =~ ^[0-9]+$ ]] || { echo "STOP no job id of $t"; exit 2; }
  ! grep -qx "${id[$t]}" <<< "$sq" || { echo "STOP job ${id[$t]} ($t) has not ended"; exit 2; }
done
public() {   # a log on stdin: the lines of known form as they are, the one with an end time without it, any other line only counted
  awk '/^host=[^ ]+ job=[0-9]+ cpus=[0-9]+ start=[0-9TZ:-]+$/ || /^python [0-9.]+ numpy [0-9.]+ lightgbm [0-9.]+$/ {print; next}
    /^SEC44 (res|eav) rc=[0-9]+ end=[0-9TZ:-]+$/ {print $1, $2, $3; next}
    /^the changed events passed controls 3 to 5$/ || /^.nothing changed. gives the bytes of Sec. 4.4.s control$/ || /^numbers.json is written$/ || /^all controls passed; numbers.json is written$/ {print; next}
    /^slurmstepd: error: \*\*\* JOB [0-9]+ ON [a-z0-9]+ CANCELLED AT [0-9TZ:-]+ DUE TO TIME LIMIT \*\*\*$/ {print; next}
    /^STOP [A-Za-z]+: / {print "STOP by the program"; next}
    /^STOP (bad PW|bad test|mkdir under|a sent file changed|the code copy is not clean|conda|python3 is not|numpy or lightgbm does not import|the environment is not)/ {print; next}
    {n++} END {if (n) print "and other lines, in the closed folder only"}'
}
what=(logs); list=
for t in eav res; do
  j=${id[$t]}
  sacct -j "$j" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,AllocTRES,NodeList || { echo "FETCH-ERROR sacct"; RC=3; }
  state=$(sacct -X -n -P -j "$j" -o State,ExitCode) || { echo "FETCH-ERROR sacct state"; RC=3; state=unreadable; }
  for x in out err; do
    f=logs/job-$j.$x
    if [ -f "$f" ] && [ ! -L "$f" ]; then echo "== FROM $f"; public < "$f" || RC=3; echo "== END $f"; else echo "FETCH-ERROR $f: not a plain file"; RC=3; fi
  done
  if [ "$state" = "COMPLETED|0:0" ]; then
    [ -d "out-$t" ] && [ ! -L "out-$t" ] || { echo "STOP no results of $t in a completed job"; exit 3; }
    s=$(sha256sum -- "out-$t"/* 2>/dev/null) || { echo "STOP could not hash the results of $t"; exit 3; }
    [ "$s" = "$(cat "products-$t.sha256" 2>/dev/null)" ] || { echo "STOP the results of $t are not what the job left, or its list is missing: nothing fetched"; exit 3; }
    echo "$t: every result is at the sum that the job wrote"
    what+=("out-$t"); list+=$s$'\n'
  else   # nothing of such a job is read: its results stay here
    echo "$t: NO RESULTS FETCHED: the job's state is [$state], not COMPLETED; the tar has its logs only"
    if [ -d "out-$t" ] && [ ! -L "out-$t" ] && compgen -G "out-$t/*.log" > /dev/null; then
      s=$(sha256sum -- "out-$t"/*.log 2>/dev/null) || { echo "STOP could not hash the logs of $t"; exit 3; }
      what+=("out-$t"/*.log); list+=$s$'\n'
    fi
  fi
done
echo "== FILE sent.sha256"; cat sent.sha256 || RC=3; echo "== END sent.sha256"
s=$(printf '%s' "$list" | sha256sum) || { echo "STOP could not hash the list"; exit 3; }
echo "LIST sha256=${s%% *}"
kb=$(du -sck "${what[@]}" 2>/dev/null | tail -n 1 | cut -f1); [[ $kb =~ ^[0-9]+$ ]] && [ "$kb" -le 102400 ] || { echo "STOP more than 102400 KiB, or the size is unreadable"; exit 3; }
tar -cf - "${what[@]}" >&3 2>/dev/null || { echo "FETCH-ERROR tar"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
