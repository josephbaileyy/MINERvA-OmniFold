#!/bin/bash
# The freeze gate (freeze-gate-20261223): the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. It prints sacct, the job's
# own log, the verdict, each run's exit code and GNU time report, the digests and every file's size. It opens no product and no run's
# stdout, which holds refinement numbers of the candidates. For a run that didn't end as it should, the last lines of stderr are printed.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^freezegate-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {
  local f=$1 s
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
}
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 verdict.json products.sha256; do show "$f"; done
while IFS=$'\t' read -r n _; do
  show "runs/$n/rc"; show "runs/$n/time"
  want=0; [ "$n" = R1-data ] && want=2; [ "$n" = R2-config ] && want=4
  if [ "$(cat "$PW/runs/$n/rc" 2>/dev/null)" != "$want" ] || [ "$want" -ne 0 ]; then
    echo "-- $n, last lines of its error output"; tail -n 25 "$PW/runs/$n/stderr" | cut -c1-400; fi
done < "$PW/runs.tsv"
echo "== SIZES"; find "$PW" -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
