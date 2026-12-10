#!/bin/bash
# The §8 lateral re-dump's fetch (saul), sent on stdin by connect_latredump.sh as `bash -s fetch`. Read-only: it
# prints what the three jobs left under PW, for the laptop to commit UNREAD. No npz is printed: each npz appears as a
# sha256 and size line only. Printed: sacct of the jobs named in PW/{dump,main,repeat}.jobid (a partial submit is
# reported as such), the job logs, login.log, dump-run.json and each endpoint's dump record, main-run.json,
# repeat-run.json, c-repeat.json, and per endpoint and pass run.json or STOP.json, ensemble_data.done, SHA256SUMS and
# the last 80 lines of its stderr. Not under set -u.
PW=/pscratch/sd/j/josephrb/ensemble-latredump-20261210b
[ "$1" = fetch ] || { echo "STOP mode must be fetch"; exit 2; }
[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
ids=
for k in dump main repeat; do
  id=$(cat "$PW/$k.jobid" 2>/dev/null)
  if [[ $id =~ ^[0-9]+$ ]]; then ids=${ids:+$ids,}$id; echo "$k job $id"; else echo "$k job: none recorded (partial submit)"; fi
done
if [ -n "$ids" ]; then
  echo "== sacct $ids"
  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
show() {
  local d; d=$(sha256sum "$1") || d=FAILED; d=${d%% *}    # sha256sum's own status: a pipe would mask it (delta read)
  [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; d=UNREAD; }
  echo "== FILE $1 sha256=$d bytes=$(stat -c %s "$1")"; cat "$1" || fail "cat $1"; echo
}
for f in "$PW"/logs/*.out "$PW"/logs/*.log "$PW"/dump/dump-run.json "$PW"/dump/records/*.json \
         "$PW"/main/main-run.json "$PW"/repeat/repeat-run.json "$PW"/repeat/c-repeat.json; do
  [ -f "$f" ] && show "$f"
done
for f in "$PW"/dump/logs/*.err "$PW"/dump/steps/*.err; do
  [ -f "$f" ] && { echo "== TAIL ${f#$PW/}"; tail -n 80 "$f"; }
done
for pass in main repeat; do
  for d in "$PW/$pass"/*/; do
    a=${d%/}; a=${a##*/}
    case "$a" in logs|inputs|table) continue ;; esac
    for f in run.json STOP.json ensemble_data.done SHA256SUMS; do [ -f "$d$f" ] && show "$d$f"; done
    [ -f "$PW/$pass/logs/$a.err" ] && { echo "== TAIL $pass/logs/$a.err"; tail -n 80 "$PW/$pass/logs/$a.err"; }
    [ -f "$PW/$pass/logs/$a.out" ] && { echo "== TAIL $pass/logs/$a.out"; tail -n 20 "$PW/$pass/logs/$a.out"; }
  done
  for f in "$PW/$pass"/logs/table-*.err; do [ -f "$f" ] && { echo "== TAIL ${f#$PW/}"; tail -n 40 "$f"; }; done
done
echo "== MANIFEST (every file under PW except the deploy)"
list=$(find "$PW" -path "$PW/deploy" -prune -o -type f -printf '%P\t%s\n') || fail "find rc $?"
sorted=$(printf '%s\n' "$list" | sort) || { fail "sort rc $?"; sorted=; }
while IFS=$'\t' read -r rel size; do
  [ -n "$rel" ] || continue
  d=$(sha256sum "$PW/$rel") || d=FAILED; d=${d%% *}
  [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $rel"; continue; }      # never an empty digest line (#1898 read 1)
  printf '%s\t%s\t%s\n' "$d" "$size" "$rel"
done <<< "$sorted"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
