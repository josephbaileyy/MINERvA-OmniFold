#!/bin/bash
# F0 rows 1-4 smoke fetch (saul), built from arrays-a's fetch_arrays_a.sh (its plain(), show() and MANIFEST loop carried
# unchanged), sent on stdin by connect_f0.sh as `bash -s fetch <PW name>`. Read-only: it prints what a smoke PW holds,
# for the fleet to commit UNREAD. No npz is printed; each npz's sha256 is in the MANIFEST (the smoke verdict compares
# them with the reference digests).
#   PW name: eav139-f0-smoke-<UTC> under PS. A postfetch PW is never fetched: its OUT is the connect's own stdout.
# Printed: sacct of the jobs named in PW/cpu.jobid and PW/gpu.jobid (a partial submit is reported as such); every log
# under PW/logs (the login's, the cancel record, the sbatch lines, each job's stdout and setup log); census.json and
# census.sha256; each pool's rerun-<pool>-<member>.json and manifest-<pool>-<member>.tsv; then a MANIFEST of every file
# except the deploy: sha256 for files under 64 MiB, size only above (labelled). Not under set -u.
# Content is printed only from a PLAIN file: every component below PW a real directory or file (no symlink), one hard
# link, not under deploy/, not an .npz; anything else is listed as SKIPPED, never read.
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^eav139-f0-smoke-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an F0 smoke PW name: $2"; exit 2; }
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
for k in cpu gpu; do
  [ -e "$PW/$k.jobid" ] || [ -L "$PW/$k.jobid" ] || { echo "$k job: none recorded"; continue; }
  plain "$PW/$k.jobid" || { echo "$k job: SKIPPED (not a plain file)"; continue; }
  id=$(cat "$PW/$k.jobid" 2>/dev/null)
  if [[ $id =~ ^[0-9]+$ ]]; then ids=${ids:+$ids,}$id; echo "$k job $id"; else echo "$k job: unreadable id file"; fi
done
[ -n "$ids" ] || echo "jobs: none recorded (partial submit)"
if [ -n "$ids" ]; then
  echo "== sacct $ids"
  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
show() {   # each command's status checked before the header is printed
  local h s
  h=$(sha256sum < "$1") && h=${h%% *} && [[ $h =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; return; }
  s=$(stat -c %s "$1") && [[ $s =~ ^[0-9]+$ ]] || { fail "stat $1"; return; }
  echo "== FILE ${1#$PW/} sha256=$h bytes=$s"; cat "$1" || fail "cat $1"; echo
}
for f in "$PW"/logs/* "$PW"/census.json "$PW"/census.sha256 "$PW"/rerun-*.json "$PW"/manifest-*.tsv; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  if plain "$f"; then show "$f"; else echo "== SKIPPED ${f#$PW/} (not a plain file: a symlink, a hard link, deploy/ or npz)"; fi
done
echo "== MANIFEST (every file under PW except the deploy; sha256 under 64 MiB, size only above; hard-linked: listed, not read)"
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
