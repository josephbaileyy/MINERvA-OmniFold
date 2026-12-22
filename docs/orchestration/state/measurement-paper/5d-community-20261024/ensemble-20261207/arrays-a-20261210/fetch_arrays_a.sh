#!/bin/bash
# The §7 (A) array package's fetch (saul), built from ll5d-launch's ll5d_fetch.sh, sent on stdin by connect_arrays_a.sh as `bash -s fetch <PW name>`. Read-only:
# it prints what a debug or production PW holds, for the laptop to commit UNREAD. No npz is printed.
#   PW name: ensemble-debug-arraysa-<class>-<UTC> (a smoke) or ensemble-arraysa-<class>-<UTC> (a submit), under PS.
# Printed: sacct of the jobs named in PW/*.jobid (a partial submit is reported as such); the job and login logs;
# ENS-DEBUG-PW.json and every pass's JSON record (debug/, preflight/, first/, main/task-*/, repeat/task-*/:
# debug-run.json, preflight.json, arrays-run.json; for a setA or seeds production PW also each main member's
# ensemble_data.done, SHA256SUMS and run.json) and the table step's logs (debug/, first/ logs-table/); the tail of each
# member's stdout and stderr in a debug PW, and in a production PW only for members whose record row is not PASS; then a
# MANIFEST of every file except the deploy: sha256 for files under 64 MiB, size only above (labelled). Not under set -u.
# Content is printed only from a PLAIN file (#1916 read 1, MAJOR 7): every component below PW a real directory or
# file (no symlink), one hard link, not under deploy/, not an .npz; anything else is listed as SKIPPED, never read.
# Member names from a record must be plain names ([A-Za-z0-9_.+-]+) before they reach a path.
PS=/pscratch/sd/j/josephrb
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^ensemble-(debug-)?arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name: $2"; exit 2; }
PW=$PS/$2
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
plain() {   # plain <path under PW>
  local rel=${1#"$PW"/} cur=$PW part parts
  [ "$rel" != "$1" ] || return 1
  case "/$rel/" in /deploy/*|*/../*|*/./*|*//*) return 1 ;; esac
  case "$rel" in *.npz) return 1 ;; esac
  IFS=/ read -r -a parts <<< "$rel"
  for part in "${parts[@]}"; do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done
  [ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]
}
ids=
for k in debug first main repeat; do
  [ -e "$PW/$k.jobid" ] || [ -L "$PW/$k.jobid" ] || continue
  plain "$PW/$k.jobid" || { echo "$k job: SKIPPED (not a plain file)"; continue; }
  id=$(cat "$PW/$k.jobid" 2>/dev/null)
  if [[ $id =~ ^[0-9]+$ ]]; then ids=${ids:+$ids,}$id; echo "$k job $id"; else echo "$k job: unreadable id file"; fi
done
[ -n "$ids" ] || echo "jobs: none recorded (partial submit)"
if [ -n "$ids" ]; then
  echo "== sacct $ids"
  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
show() {   # each command's status checked before the header is printed (read 2, #3)
  local h s
  h=$(sha256sum < "$1") && h=${h%% *} && [[ $h =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; return; }
  s=$(stat -c %s "$1") && [[ $s =~ ^[0-9]+$ ]] || { fail "stat $1"; return; }
  echo "== FILE ${1#$PW/} sha256=$h bytes=$s"; cat "$1" || fail "cat $1"; echo
}
# a setA production PW (the fix validation that setA139 cites; DIR-RULING-SETA139-SCOPE-20261215) or a seeds one (the fix
# validation seeds139 cites; DIR-RULING-SEEDS135-FETCH-B-1218): its members' done markers, SHA256SUMS and run.json too,
# which make_arrays_a_tables.setA_validation / seeds_validation read from the committed fetch
mrec=()
[[ $2 =~ ^ensemble-arraysa-(setA|seeds|periodsfix)-[0-9]{8}T[0-9]{6}Z$ ]] && mrec=("$PW"/main/task-*/*/ensemble_data.done "$PW"/main/task-*/*/SHA256SUMS "$PW"/main/task-*/*/run.json)
# a production-named PW that carries the debug marker is a debug PW to the job script: no member records (read 1 of the
# seeds139 package, MINOR 7)
[ -e "$PW/ENS-DEBUG-PW.json" ] || [ -L "$PW/ENS-DEBUG-PW.json" ] && mrec=()
for f in "$PW"/logs/*.out "$PW"/logs/*.log "$PW"/ENS-DEBUG-PW.json \
         "$PW"/debug/*.json "$PW"/preflight/*.json "$PW"/first/*.json \
         "$PW"/main/task-*/*.json "$PW"/repeat/task-*/*.json "${mrec[@]}" \
         "$PW"/debug/logs-table/make-table.* "$PW"/first/logs-table/make-table.* \
         "$PW"/debug/logs-table/make-table-*.* "$PW"/first/logs-table/make-table-*.*; do   # a per-dump class's logs
  [ -e "$f" ] || [ -L "$f" ] || continue
  if plain "$f"; then show "$f"; else echo "== SKIPPED ${f#$PW/} (not a plain file: a symlink, a hard link, deploy/ or npz)"; fi
done
# member log tails: every member of a smoke; in production only those whose record row is not PASS (the first job's
# anchors included: read 2 of universes139)
tails=$("$PYL" -I -B -c 'import json, os, pathlib, re, stat, sys
pw = pathlib.Path(sys.argv[1]); debug = pw.name.startswith("ensemble-debug-")
def plain(p):   # the shell plain(): no symlink below PW, a regular file with one link
    cur = pw
    for c in p.relative_to(pw).parts:
        cur = cur / c
        st = os.lstat(cur)
        if stat.S_ISLNK(st.st_mode):
            return False
    return stat.S_ISREG(st.st_mode) and st.st_nlink == 1
for rec in sorted([*pw.glob("debug/debug-run.json"), *pw.glob("first/arrays-run.json"), *pw.glob("main/task-*/arrays-run.json"), *pw.glob("repeat/task-*/arrays-run.json")]):
    try:
        if not plain(rec):
            print(f"{rec.parent}\t!"); continue
        rows = json.loads(rec.read_text()).get("attempts") or {}
    except (OSError, ValueError, AttributeError):
        print(f"{rec.parent}\t*"); continue
    for name, row in sorted(rows.items()):
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+", name) or name in (".", ".."):
            print(f"{rec.parent}\t!"); continue
        if debug or row.get("verdict") != "PASS" or row.get("rc") != 0:
            print(f"{rec.parent}\t{name}")
for root in sorted([*pw.glob("first"), *pw.glob("main/task-*"), *pw.glob("repeat/task-*"), *pw.glob("debug")]):
    if not (root / ("debug-run.json" if root.name == "debug" else "arrays-run.json")).exists():
        print(f"{root}\t*")' "$PW") || fail "list the member logs (rc $?)"
while IFS=$'\t' read -r root name; do
  [ -n "$root" ] || continue
  [ "$name" = "!" ] && { echo "== TAIL ${root#$PW/}: a member name that is not a plain name (not read)"; continue; }
  if [ "$name" = "*" ]; then fs=("$root"/logs/*.out "$root"/logs/*.err); else fs=("$root/logs/$name.out" "$root/logs/$name.err"); fi
  for f in "${fs[@]}"; do
    [ -e "$f" ] || [ -L "$f" ] || continue
    if plain "$f"; then echo "== TAIL ${f#$PW/}"; tail -n 60 "$f"; else echo "== SKIPPED ${f#$PW/} (not a plain file)"; fi
  done
done <<< "$tails"
echo "== MANIFEST (every file under PW except the deploy; sha256 under 64 MiB, size only above; hard-linked: listed, not read)"
# The loop runs in an explicit subshell (so its exit never ends the fetch, lastpipe or not): it exits 3 on any
# failure, and every stage's status is read from PIPESTATUS. Each record is "size TAB links TAB name": the two numbers
# are split off by expansion, so the name keeps every byte, tabs included (read 2, #3).
find "$PW" -path "$PW/deploy" -prune -o -type f -printf '%s\t%n\t%P\0' | sort -z | (
  lrc=0
  while IFS= read -r -d '' rec; do
    size=${rec%%$'\t'*}; rest=${rec#*$'\t'}; links=${rest%%$'\t'*}; rel=${rest#*$'\t'}
    [[ $size =~ ^[0-9]+$ && $links =~ ^[0-9]+$ && -n $rel ]] || { echo "FETCH-ERROR an unreadable find record"; lrc=3; continue; }
    [ -f "$PW/$rel" ] && [ ! -L "$PW/$rel" ] || { echo "FETCH-ERROR $rel is no longer a regular file (not read)"; lrc=3; continue; }
    case "$rel" in *$'\n'*) echo "FETCH-ERROR a file name holds a newline (not read)"; lrc=3; continue ;; esac
    if [ "$links" != 1 ]; then
      d=hard-linked-not-read
    elif [ "$size" -lt 67108864 ]; then
      if d=$(sha256sum < "$PW/$rel"); then
        d=${d%% *}; [[ $d =~ ^[0-9a-f]{64}$ ]] || { echo "FETCH-ERROR sha256sum $rel gave [$d]"; d=error; lrc=3; }
      else
        echo "FETCH-ERROR sha256sum $rel"; d=error; lrc=3
      fi
    else
      d=size-only
    fi
    printf '%s\t%s\t%s\n' "$d" "$size" "$rel"
  done
  exit "$lrc"
)
ps=("${PIPESTATUS[@]}")
[ "${ps[0]}" = 0 ] && [ "${ps[1]}" = 0 ] || fail "find/sort rc ${ps[0]} ${ps[1]}"
[ "${ps[2]}" = 0 ] || fail "the manifest loop reported a failure (rc ${ps[2]})"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
