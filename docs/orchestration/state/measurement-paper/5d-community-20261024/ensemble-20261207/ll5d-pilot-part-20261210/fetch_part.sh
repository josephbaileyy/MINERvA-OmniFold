#!/bin/bash
# The LL5D pilot part's fetch (saul), sent on stdin by connect_part.sh as `bash -s fetch submit|smoke`. GENERATED
# by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/fetch_c.sh: the PWs; each pass's
# relocation.json and rerun/*.json are printed too. The sealed directory <PW>.sealed lies outside PW and is never
# read or listed (ENSEMBLE :648, sealed until the bind). Read-only: it prints
# what the two jobs left under PW, for the laptop to commit UNREAD. No npz is printed: each npz appears as a sha256
# and size line only. Printed: sacct of the jobs named in PW/main.jobid and PW/repeat.jobid (a partial submit is
# reported as such), the job logs,
# login.log, both passes' pilot-run.json, c-repeat.json, and per attempt run.json or STOP.json, ensemble_data.done,
# SHA256SUMS and the last 80 lines of its stderr. Not under set -u.
[ "$1" = fetch ] || { echo "STOP mode must be fetch"; exit 2; }
case "$2" in
  submit) PW=/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-20261210 ;;
  smoke)  PW=/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-smoke-20261210 ;;
  *) echo "STOP the kind must be submit or smoke"; exit 2 ;;
esac
[ -L "$PW" ] && { echo "STOP $PW is a link: nothing under it is read"; exit 2; }
[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
ids=
for k in main repeat; do
  id=
  if [ -L "$PW/$k.jobid" ]; then fail "$k.jobid is a link; not read"
  elif [ -f "$PW/$k.jobid" ]; then id=$(cat "$PW/$k.jobid" 2>/dev/null); fi
  if [[ $id =~ ^[0-9]+$ ]]; then ids=${ids:+$ids,}$id; echo "$k job $id"; else echo "$k job: none recorded (partial submit)"; fi
done
if [ -n "$ids" ]; then
  echo "== sacct $ids"
  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
links=
for r in "$PW" "$PW/logs" "$PW/main" "$PW/repeat"; do [ -L "$r" ] && links="$links$r"$'\n'; done
for r in logs main repeat; do
  { [ -d "$PW/$r" ] && [ ! -L "$PW/$r" ]; } || continue
  l=$(find -P "$PW/$r" -type l) || { fail "the link scan of $r failed"; l="(the scan of $r failed)"; }
  links="$links${l:+$l$'\n'}"
done
if [ -n "$links" ]; then
  fail "links under the read set (paths below): no log or record is read"; printf '%s' "$links"
else
show() { echo "== FILE $1 sha256=$(sha256sum "$1" | cut -d' ' -f1) bytes=$(stat -c %s "$1")"; cat "$1" || fail "cat $1"; echo; }
for f in "$PW"/logs/*.out "$PW"/logs/*.log "$PW"/main/pilot-run.json "$PW"/repeat/pilot-run.json "$PW"/repeat/c-repeat.json "$PW"/main/relocation.json "$PW"/repeat/relocation.json \
         "$PW"/main/rerun/*.json "$PW"/repeat/rerun/*.json; do
  [ -f "$f" ] && show "$f"
done
for pass in main repeat; do
  for d in "$PW/$pass"/*/; do
    a=${d%/}; a=${a##*/}
    case "$a" in logs|logs-table|table|rerun) continue ;; esac
    for f in run.json STOP.json ensemble_data.done SHA256SUMS; do [ -f "$d$f" ] && show "$d$f"; done
    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json; do [ -f "$f" ] && show "$f"; done
    [ -f "$PW/$pass/logs/$a.err" ] && { echo "== TAIL $pass/logs/$a.err"; tail -n 80 "$PW/$pass/logs/$a.err"; }
    [ -f "$PW/$pass/logs/$a.out" ] && { echo "== TAIL $pass/logs/$a.out"; tail -n 20 "$PW/$pass/logs/$a.out"; }
  done
  for f in "$PW/$pass"/logs/*.err; do
    { [ -e "$f" ] || [ -L "$f" ]; } || continue; a=${f##*/}; a=${a%.err}; o=${f%.err}.out
    [ -d "$PW/$pass/$a" ] && continue
    [ -f "$f" ] || { fail "$pass/logs/$a.err is not a regular file; not read"; continue; }
    echo "== TAIL $pass/logs/$a.err (no attempt directory)"; tail -n 80 "$f" || fail "tail $pass/logs/$a.err"
    if [ -e "$o" ]; then
      [ -f "$o" ] || { fail "$pass/logs/$a.out is not a regular file; not read"; continue; }
      echo "== TAIL $pass/logs/$a.out"; tail -n 20 "$o" || fail "tail $pass/logs/$a.out"
    fi
  done
  [ -f "$PW/$pass/logs-table/make-table.err" ] && { echo "== TAIL $pass/logs-table/make-table.err"; tail -n 80 "$PW/$pass/logs-table/make-table.err"; }
done
fi
echo "== MANIFEST (every file under PW except the deploy)"
man=$(
  find "$PW" -path "$PW/deploy" -prune -o -type f -print0 | sort -z | while IFS= read -r -d '' p; do
    rel=${p#"$PW"/}
    if [[ $rel == *$'\t'* || $rel == *$'\n'* ]]; then
      printf 'FETCH-ERROR a file name holds a tab or a newline, not hashed: %q\n' "$rel"; continue
    fi
    d=$(sha256sum < "$p") || { echo "FETCH-ERROR sha256sum $rel"; continue; }
    s=$(wc -c < "$p") || { echo "FETCH-ERROR size $rel"; continue; }
    printf '%s\t%s\t%s\n' "${d%% *}" "${s//[[:space:]]/}" "$rel"
  done
  st=("${PIPESTATUS[@]}")
  [ "${st[0]}" = 0 ] || echo "FETCH-ERROR find rc ${st[0]}"
  [ "${st[1]}" = 0 ] || echo "FETCH-ERROR sort rc ${st[1]}"
)
printf '%s\n' "$man"
printf '%s\n' "$man" | grep -q '^FETCH-ERROR' && RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
