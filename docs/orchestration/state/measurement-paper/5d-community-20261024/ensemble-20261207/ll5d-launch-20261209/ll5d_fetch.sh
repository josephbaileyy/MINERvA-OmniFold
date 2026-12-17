#!/bin/bash
# The ll5d_b launch package's fetch (saul), sent on stdin by connect_ll5d.sh as `bash -s fetch <PW name>`. Read-only:
# it prints what a debug or production PW holds, for the laptop to commit UNREAD. No npz is printed.
#   PW name: ensemble-debug-ll5d-<set>-<UTC> (a smoke) or ensemble-ll5d-<set>-<UTC> (a submit), under PS.
# Printed: sacct of the jobs named in PW/*.jobid (a partial submit is reported as such); the job and login logs;
# ENS-DEBUG-PW.json, refs.json, and every pass's JSON record (debug/, preflight/, first/, main/task-*/, repeat/task-*/;
# relocation-check.json, debug-run.json, launch-run.json, preflight.json, rerun/*.json); the tail of each member's
# stdout and stderr in a debug PW, and in a production PW only for members whose record row is not PASS; for every
# member whose row is not PASS (or whose task has no record), also the first 8000 bytes of its stderr, where a crash
# names its fault before the backtrace that fills the tail (the director, 2026-12-16, after the rerun's task 169); then a
# MANIFEST of every file except the deploy: sha256 for files under 64 MiB, size only above (labelled). Not under set -u.
# Content is printed only from a PLAIN file (#1916 read 1, MAJOR 7): every component below PW a real directory or
# file (no symlink), one hard link, not under deploy/, not an .npz; anything else is listed as SKIPPED, never read.
# Member names from a record must be plain names ([A-Za-z0-9_.+-]+) before they reach a path.
PS=/pscratch/sd/j/josephrb
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^ensemble-(debug-)?ll5d-(rerun|new|validation)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an ll5d PW name: $2"; exit 2; }
PW=$PS/$2
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
ids=
for k in debug first main repeat; do
  [ -e "$PW/$k.jobid" ] || continue
  id=$(cat "$PW/$k.jobid" 2>/dev/null)
  if [[ $id =~ ^[0-9]+$ ]]; then ids=${ids:+$ids,}$id; echo "$k job $id"; else echo "$k job: unreadable id file"; fi
done
[ -n "$ids" ] || echo "jobs: none recorded (partial submit)"
if [ -n "$ids" ]; then
  echo "== sacct $ids"
  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
plain() {   # plain <path under PW>
  local rel=${1#"$PW"/} cur=$PW part parts
  [ "$rel" != "$1" ] || return 1
  case "/$rel/" in /deploy/*|*/../*|*/./*|*//*) return 1 ;; esac
  case "$rel" in *.npz) return 1 ;; esac
  IFS=/ read -r -a parts <<< "$rel"
  for part in "${parts[@]}"; do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done
  [ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]
}
show() { echo "== FILE ${1#$PW/} sha256=$(sha256sum "$1" | cut -d' ' -f1) bytes=$(stat -c %s "$1")"; cat "$1" || fail "cat $1"; echo; }
for f in "$PW"/logs/*.out "$PW"/logs/*.log "$PW"/ENS-DEBUG-PW.json "$PW"/refs.json \
         "$PW"/debug/*.json "$PW"/preflight/*.json "$PW"/first/*.json \
         "$PW"/main/task-*/*.json "$PW"/repeat/task-*/*.json "$PW"/main/task-*/rerun/*.json "$PW"/repeat/task-*/rerun/*.json; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  if plain "$f"; then show "$f"; else echo "== SKIPPED ${f#$PW/} (not a plain file: a symlink, a hard link, deploy/ or npz)"; fi
done
# member log tails: every member of a smoke; in production only those whose record row is not PASS
tails=$("$PYL" -I -B -c 'import json, pathlib, re, sys
pw = pathlib.Path(sys.argv[1]); debug = pw.name.startswith("ensemble-debug-")
for rec in sorted([*pw.glob("debug/debug-run.json"), *pw.glob("main/task-*/launch-run.json"), *pw.glob("repeat/task-*/launch-run.json")]):
    try:
        rows = json.loads(rec.read_text()).get("attempts") or {}
    except ValueError:
        print(f"{rec.parent}\t*\t1"); continue
    for name, row in sorted(rows.items()):
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+", name) or name in (".", ".."):
            print(f"{rec.parent}\t!\t0"); continue
        bad = row.get("verdict") != "PASS"
        if debug or bad:
            print(f"{rec.parent}\t{name}\t{int(bad)}")
for root in sorted([*pw.glob("main/task-*"), *pw.glob("repeat/task-*"), *pw.glob("debug")]):
    if not (root / ("debug-run.json" if root.name == "debug" else "launch-run.json")).exists():
        print(f"{root}\t*\t1")' "$PW") || fail "list the member logs (rc $?)"
while IFS=$'\t' read -r root name head; do
  [ -n "$root" ] || continue
  [ "$name" = "!" ] && { echo "== TAIL ${root#$PW/}: a member name that is not a plain name (not read)"; continue; }
  if [ "$name" = "*" ]; then fs=("$root"/logs/*.out "$root"/logs/*.err); else fs=("$root/logs/$name.out" "$root/logs/$name.err"); fi
  for f in "${fs[@]}"; do
    [ -e "$f" ] || [ -L "$f" ] || continue
    if plain "$f"; then
      if [ "$head" = 1 ] && [[ $f == *.err ]]; then
        echo "== HEAD ${f#$PW/} (the first 8000 of $(stat -c %s "$f") bytes)"; head -c 8000 "$f"; echo
      fi
      echo "== TAIL ${f#$PW/}"; tail -n 60 "$f"
    else echo "== SKIPPED ${f#$PW/} (not a plain file)"; fi
  done
done <<< "$tails"
echo "== MANIFEST (every file under PW except the deploy; sha256 under 64 MiB, size only above)"
list=$(find "$PW" -path "$PW/deploy" -prune -o -type f -printf '%P\t%s\n') || fail "find rc $?"
while IFS=$'\t' read -r rel size; do
  [ -n "$rel" ] || continue
  if [ "$size" -lt 67108864 ]; then
    d=$(sha256sum "$PW/$rel" | cut -d' ' -f1) || fail "sha256sum $rel"
  else
    d=size-only
  fi
  printf '%s\t%s\t%s\n' "$d" "$size" "$rel"
done <<< "$(printf '%s\n' "$list" | sort)"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
