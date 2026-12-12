#!/bin/bash
# The LL5D pilot part's fetch (saul), sent on stdin by connect_part.sh as `bash -s fetch submit|smoke`. GENERATED
# by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/fetch_c.sh: the PWs; each pass's
# relocation.json and rerun/*.json are printed too. The sealed directory <PW>.sealed lies outside PW and is never
# read or listed (ENSEMBLE :648, sealed until the bind). The body after the PW choice is make_pilot_part.py's
# FETCH_BODY (reads 3-6; DESIGN.md "Read 6"). Read-only: it prints
# what the two jobs left under PW, for the laptop to commit UNREAD. No npz is printed: each npz appears as a sha256
# and size line only. Printed: sacct of the jobs named in PW/main.jobid and PW/repeat.jobid (a partial submit is
# reported as such), the job logs,
# login.log, both passes' pilot-run.json, c-repeat.json, and per attempt run.json or STOP.json, ensemble_data.done,
# SHA256SUMS and the last 80 lines of its stderr. Not under set -u.
[ "$1" = fetch ] || { echo "STOP mode must be fetch"; exit 2; }
case "$2" in
  submit) PW=/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-20261210 ;;
  smoke)  PW=/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke3-20261211 ;;
  *) echo "STOP the kind must be submit or smoke"; exit 2 ;;
esac
[ -L "$PW" ] && { echo "STOP $PW is a link: nothing under it is read"; exit 2; }
[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
RC=0
fail() { printf 'FETCH-ERROR %s\n' "$*"; RC=3; }
present() { [ -e "$1" ] || [ -L "$1" ]; }
# one F: F is a regular file, not a link, with exactly one name (find must succeed AND print it)
one() { local n; [ -f "$1" ] && [ ! -L "$1" ] && n=$(find "$1" -maxdepth 0 -links 1 -print) && [ "$n" = "$1" ]; }
ids=
for k in main repeat; do
  j=$PW/$k.jobid
  present "$j" || { echo "$k job: none recorded (partial submit)"; continue; }
  one "$j" || { fail "$k.jobid is a link, has another name or is not a regular file; not read"; continue; }
  id=$(cat "$j") || { fail "cat $k.jobid"; continue; }
  [[ $id =~ ^[0-9]+$ ]] || { fail "$k.jobid does not hold one job id"; continue; }
  ids=${ids:+$ids,}$id; echo "$k job $id"
done
if [ -n "$ids" ]; then
  echo "== sacct $ids"
  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
# the gate: nothing below reads a log or record if the read set holds a link, another name of a file, a
# control-character name, or a non-directory where logs/main/repeat must be (each listed, %q-escaped)
bad=
for r in logs main repeat; do
  p=$PW/$r
  if [ -L "$p" ]; then bad="$bad$p (a link)"$'\n'; continue; fi
  present "$p" || continue
  [ -d "$p" ] || { bad="$bad$p (not a directory)"$'\n'; continue; }
  l=$(find -P "$p" \( -type l -o \( ! -type d -links +1 \) -o -name '*[[:cntrl:]]*' \) -print0 |
      while IFS= read -r -d '' x; do printf '%q\n' "$x"; done; exit "${PIPESTATUS[0]}") \
    || { fail "the scan of $r failed"; l="(the scan of $r failed)"; }
  bad="$bad${l:+$l$'\n'}"
done
for q in main/logs main/logs-table main/rerun repeat/logs repeat/logs-table repeat/rerun; do
  { [ -L "$PW/$q" ] || ! present "$PW/$q" || [ -d "$PW/$q" ]; } || bad="$bad$PW/$q (not a directory)"$'\n'
done
if [ -n "$bad" ]; then
  fail "links, other names, odd names or non-directories in the read set (below): no log or record is read"
  printf '%s' "$bad"
else
show() {
  one "$1" || { fail "$1 is not a regular single-name file; not read"; return; }
  local d s
  { d=$(sha256sum < "$1") && s=$(wc -c < "$1"); } || { fail "hash or size of $1"; return; }
  echo "== FILE $1 sha256=${d%% *} bytes=${s//[[:space:]]/}"; cat "$1" || fail "cat $1"; echo
}
tl() {  # tl N FILE LABEL
  one "$2" || { fail "$3 is not a regular single-name file; not read"; return; }
  echo "== TAIL $3"; tail -n "$1" "$2" || fail "tail $3"
}
for f in "$PW"/logs/*.out "$PW"/logs/*.log "$PW"/main/pilot-run.json "$PW"/repeat/pilot-run.json "$PW"/repeat/c-repeat.json \
         "$PW"/main/relocation.json "$PW"/repeat/relocation.json "$PW"/main/rerun/*.json "$PW"/repeat/rerun/*.json; do
  present "$f" && show "$f"
done
for pass in main repeat; do
  for d in "$PW/$pass"/*/; do
    present "${d%/}" || continue
    a=${d%/}; a=${a##*/}
    case "$a" in logs|logs-table|table|rerun) continue ;; esac
    for f in run.json STOP.json ensemble_data.done SHA256SUMS; do present "$d$f" && show "$d$f"; done
    for q in ensemble-union product product/ensemble-union; do      # read 7: a record parent that is not a directory
      { ! present "$d$q" || { [ -d "$d$q" ] && [ ! -L "$d$q" ]; }; } || fail "$pass/$a/$q is not a directory; its records are not read"
    done
    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json "$d"atime-*.json; do
      present "$f" && show "$f"
    done
    present "$PW/$pass/logs/$a.err" && tl 80 "$PW/$pass/logs/$a.err" "$pass/logs/$a.err"
    present "$PW/$pass/logs/$a.out" && tl 20 "$PW/$pass/logs/$a.out" "$pass/logs/$a.out"
  done
  # an attempt that stopped before making its directory leaves only logs/<attempt>.err (smoke 62995317)
  for f in "$PW/$pass"/logs/*.err; do
    present "$f" || continue; a=${f##*/}; a=${a%.err}
    [ -d "$PW/$pass/$a" ] && continue
    tl 80 "$f" "$pass/logs/$a.err (no attempt directory)"
    present "${f%.err}.out" && tl 20 "${f%.err}.out" "$pass/logs/$a.out"
  done
  present "$PW/$pass/logs-table/make-table.err" && tl 80 "$PW/$pass/logs-table/make-table.err" "$pass/logs-table/make-table.err"
done
fi
echo "== MANIFEST (every file under PW except the deploy; a file with another name is listed, not hashed)"
man=$(
  find "$PW" -path "$PW/deploy" -prune -o -type f -print0 | sort -z | (   # a subshell even under lastpipe (read 7)
    bad=0
    while IFS= read -r -d '' p; do
      rel=${p#"$PW"/}
      if [[ $rel == *[[:cntrl:]]* ]]; then
        printf 'FETCH-ERROR a file name holds a control character, not hashed: %q\n' "$rel"; bad=1; continue
      fi
      n=$(find "$p" -maxdepth 0 -links 1 -print) || { echo "FETCH-ERROR the link count of $rel"; bad=1; continue; }
      if [ "$n" != "$p" ]; then printf 'not-hashed\t-\t%s\t(the file has another name)\n' "$rel"; continue; fi
      { d=$(sha256sum < "$p") && s=$(wc -c < "$p"); } || { echo "FETCH-ERROR hash or size of $rel"; bad=1; continue; }
      printf '%s\t%s\t%s\n' "${d%% *}" "${s//[[:space:]]/}" "$rel"
    done
    exit $bad
  )
  st=("${PIPESTATUS[@]}")
  [ "${st[0]}" = 0 ] || echo "FETCH-ERROR find rc ${st[0]}"
  [ "${st[1]}" = 0 ] || echo "FETCH-ERROR sort rc ${st[1]}"
  [ "${st[0]}${st[1]}${st[2]}" = 000 ]
) || fail "the manifest is incomplete (its FETCH-ERROR lines follow)"
printf '%s\n' "$man"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
