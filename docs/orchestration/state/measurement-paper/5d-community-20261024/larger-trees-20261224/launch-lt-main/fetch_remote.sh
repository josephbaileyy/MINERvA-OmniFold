#!/bin/bash
# The larger-tree test (step 1), its main job A and the rule's own check: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`.
# It prints sacct, the jobs' own logs, receipts, controls, times and peak memory, the digests and every file's size. It opens no product and
# prints no bias, gain, ratio or spread: the controls hold pass or fail, counts and the largest deviation. For a run that did not end, the
# last 15 lines of its log are printed.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^lt139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
{ read -r na a && read -r nr r; } < "$PW/main.jobid" && [ "$na $nr" = "lt_mainA lt_rule" ] && [[ $a,$r =~ ^[0-9]+,[0-9]+$ ]] || { echo "STOP no job ids"; exit 2; }
sacct -j "$a,$r" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {   # show <path under PW> <1 if it must exist>
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; cat "$PW/$1" || RC=3; echo; echo "== END $1"
  elif [ "$2" = 1 ]; then echo "FETCH-ERROR $1: not a readable plain file"; RC=3
  else echo "== ABSENT $1"; fi
}
for f in logs/job-{"$a","$r"}.{out,err}; do show "$f" 1; done
for part in run/mainA rule/check; do
  O=${part%/*}; L=$O/log-${part#*/}; Q=$O/queues/${part#*/}.tsv
  for f in DONE STOP FAILED stage.log verify-stage.log controls.log SHA256SUMS; do show "$L/$f" 0; done
  echo "== TASKS ${part#*/}"
  [ -s "$PW/$Q" ] || { echo "FETCH-ERROR no ${part#*/} queue"; RC=3; continue; }
  while IFS=$'\t' read -r t _; do
    case "$t" in ''|'#'*) continue ;; esac
    x=$(cat "$PW/$L/$t.start" 2>/dev/null); y=$(cat "$PW/$L/$t.end" 2>/dev/null)
    m=$(sed -n -e '/^Command terminated by signal/p' -e 's/^[[:space:]]*\(Maximum resident set size[^:]*\|Exit status\): /\1=/p' "$PW/$L/tasks/$t.time" 2>/dev/null | tr '\n' ';')
    # after a kill, GNU time's own exit status is 0: the signal is the line that counts
    echo "$t start=${x:-none} end=${y:-none} $m"
    if [ -z "$y" ] && [ -f "$PW/$L/tasks/$t.log" ]; then echo "-- $t, last lines of its log"; tail -n 15 "$PW/$L/tasks/$t.log"; fi
  done < "$PW/$Q"
done
echo "== SIZES"
( set -o pipefail; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || { echo "FETCH-ERROR the list of sizes"; RC=3; }
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
