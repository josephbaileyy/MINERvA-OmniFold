#!/bin/bash
# F0 rows 1-4 smoke fetch (saul), built from arrays-a's fetch_arrays_a.sh (its plain(), show() and MANIFEST loop carried
# unchanged), sent on stdin by connect_f0.sh as `bash -s fetch <PW name>`. Read-only: it prints what a smoke PW holds,
# for the fleet to commit UNREAD. No npz is printed; each npz's sha256 is in the MANIFEST (the smoke verdict compares
# them with the reference digests).
#   PW name: eav139-f0-smoke-<UTC> under PS. A postfetch PW is never fetched: its OUT is the connect's own stdout.
# Printed: sacct of the jobs named in PW/cpu.jobid and PW/gpu.jobid, and only if they carry this package's job names
# (a partial submit is reported as such); the logs the smoke writes, by name: PW/logs/*.out (each job's stdout),
# *.log (the login's, each job's setup log), *.txt (the cancel record, the sbatch lines) and tee.rc; census.json and
# census.sha256; rerun-<pool>-<member>.json and manifest-<pool>-<member>.tsv of the smoke member, each pool; then a
# MANIFEST of every file except the deploy: sha256 for files under 64 MiB, size only above (labelled). Not under set -u.
# Content is printed only from a PLAIN file: no newline in its path, every component below PW a real directory or file
# (no symlink), one hard link, not under deploy/, no ".npz" anywhere in its name; anything else is listed as SKIPPED,
# never read. The bytes printed and hashed are read from descriptors opened BEFORE a second walk of the path that must
# find the same file (device, inode, links): a path changed between the checks and the read is SKIPPED or an error,
# never followed; each walk also checks that PW itself is the directory first seen (device and inode). (A file or PW
# swapped away and back between the open and the second walk is not caught: the PW is this
# account's own, written only by the smoke's jobs, which have ended when the verdict reads a fetch.)
set +o posix                                # an inherited POSIXLY_CORRECT would make a failed exec redirection fatal
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^eav139-f0-smoke-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an F0 smoke PW name: $2"; exit 2; }
PW=$PS/$2
MEMBER=f4_genie_cv_half_s970000             # the smoke member (login_f0.sh, f0_gates.py smoke)
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
PWID=$(stat -c %d:%i "$PW") && [[ $PWID =~ ^[0-9]+:[0-9]+$ ]] || { echo "STOP cannot stat $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
walk() {   # walk <path under PW>: no newline, no ./.. or empty component, no symlink below PW, a regular file, one link
  local rel=${1#"$PW"/} cur=$PW part parts
  [ "$rel" != "$1" ] || return 1
  [ -d "$PW" ] && [ ! -L "$PW" ] && [ "$(stat -c %d:%i "$PW")" = "$PWID" ] || return 1   # PW itself not replaced
  case "$rel" in *$'\n'*) return 1 ;; esac
  case "/$rel/" in */../*|*/./*|*//*) return 1 ;; esac
  IFS=/ read -r -a parts <<< "$rel"
  for part in "${parts[@]}"; do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done
  [ "$cur" = "$1" ] && [ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]
}
plain() {   # plain <path under PW>: walk, and not under deploy/, no ".npz" anywhere in the name (any case)
  local rel=${1#"$PW"/}
  case "/$rel/" in /deploy/*) return 1 ;; esac
  case "$rel" in *.[nN][pP][zZ]*) return 1 ;; esac
  walk "$1"
}
same() {   # same <path> <fd>...: each open fd is the file the path names now (device, inode, links), and the path walks
  local p=$1 want got fd; shift
  walk "$p" || return 1
  want=$(stat -c '%d:%i:%h' "$p") || return 1
  for fd in "$@"; do got=$(stat -L -c '%d:%i:%h' "/dev/fd/$fd") && [ "$got" = "$want" ] || return 1; done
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
  sacct -j "$ids" -P --name=eav139_f0s_cpu,eav139_f0s_gpu -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES \
    || fail "sacct rc $?"
fi
show() {   # show <plain path>: two descriptors, then the second walk; each command's status checked before the header
  local h s
  exec 4< "$1" 5< "$1" || { exec 4<&- 5<&-; fail "open $1"; return; }
  if ! same "$1" 4 5; then exec 4<&- 5<&-; echo "== SKIPPED ${1#$PW/} (changed between the check and the read)"; return; fi
  h=$(sha256sum <&4) && h=${h%% *} && [[ $h =~ ^[0-9a-f]{64}$ ]] || { exec 4<&- 5<&-; fail "sha256sum $1"; return; }
  s=$(stat -L -c %s /dev/fd/5) && [[ $s =~ ^[0-9]+$ ]] || { exec 4<&- 5<&-; fail "stat $1"; return; }
  echo "== FILE ${1#$PW/} sha256=$h bytes=$s"; cat <&5 || fail "cat $1"; echo
  exec 4<&- 5<&-
}
if [ -d "$PW/logs" ] && [ ! -L "$PW/logs" ]; then
  logs=("$PW"/logs/*.out "$PW"/logs/*.log "$PW"/logs/*.txt "$PW"/logs/tee.rc)
else
  logs=(); { [ -e "$PW/logs" ] || [ -L "$PW/logs" ]; } && echo "== SKIPPED logs (not a plain directory; nothing under it listed)"
fi
for f in "${logs[@]}" "$PW"/census.json "$PW"/census.sha256 "$PW"/rerun-{cpu,gpu}-"$MEMBER".json "$PW"/manifest-{cpu,gpu}-"$MEMBER".tsv; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  if plain "$f"; then show "$f"; else echo "== SKIPPED ${f#$PW/} (not a plain file: a symlink, a hard link, a newline, deploy/ or npz)"; fi
done
echo "== MANIFEST (every file under PW except the deploy; sha256 under 64 MiB, size only above; hard-linked: listed, not read)"
find "$PW" -path "$PW/deploy" -prune -o -type f -printf '%s\t%n\t%P\0' | sort -z | (
  lrc=0
  while IFS= read -r -d '' rec; do
    size=${rec%%$'\t'*}; rest=${rec#*$'\t'}; links=${rest%%$'\t'*}; rel=${rest#*$'\t'}
    [[ $size =~ ^[0-9]+$ && $links =~ ^[0-9]+$ && -n $rel ]] || { echo "FETCH-ERROR an unreadable find record"; lrc=3; continue; }
    case "$rel" in *$'\n'*) echo "FETCH-ERROR a file name holds a newline (not read)"; lrc=3; continue ;; esac
    [ -f "$PW/$rel" ] && [ ! -L "$PW/$rel" ] || { echo "FETCH-ERROR $rel is no longer a regular file (not read)"; lrc=3; continue; }
    if [ "$links" != 1 ]; then
      d=hard-linked-not-read
    elif [ "$size" -lt 67108864 ]; then
      if ! exec 4< "$PW/$rel"; then
        echo "FETCH-ERROR open $rel"; d=error; lrc=3
      elif ! same "$PW/$rel" 4; then
        echo "FETCH-ERROR $rel changed or is not plain under PW (not read)"; d=error; lrc=3
      elif d=$(sha256sum <&4); then
        d=${d%% *}; [[ $d =~ ^[0-9a-f]{64}$ ]] || { echo "FETCH-ERROR sha256sum $rel gave [$d]"; d=error; lrc=3; }
      else
        echo "FETCH-ERROR sha256sum $rel"; d=error; lrc=3
      fi
      exec 4<&-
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
