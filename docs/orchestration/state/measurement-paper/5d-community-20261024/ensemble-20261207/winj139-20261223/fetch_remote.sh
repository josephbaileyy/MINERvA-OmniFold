#!/bin/bash
# The injected W shape at 139.57 MeV (winj139-20261223): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# It prints sacct, the job's log and its result files, which are small text. ITS OUTPUT HOLDS THE RESULT: the director and tier3-design read it first.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^winj139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,AllocTRES,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {   # one file with its sha256
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; cat "$PW/$1" || RC=3; echo; echo "== END $1"
  else echo "FETCH-ERROR $1: not a readable plain file"; RC=3; fi
}
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256; do show "$f"; done
# the program writes each file when that fit is done, so a job that was cut off leaves the finished ones, but no products.sha256
[ -f "$PW/products.sha256" ] && show products.sha256 || echo "== NO products.sha256: the job did not reach its end"
for n in control_135 fit_139_s42 fit_139_s52 fit_139_s62 fit_139_s72 fit_139_s82 result_139; do
  [ ! -e "$PW/out/$n.json" ] && echo "== NO FILE out/$n.json" || show "out/$n.json"
done
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
