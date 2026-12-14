#!/bin/bash
# The POT_Total read's fetch (saul), built from fetch_f0.sh (lane/eav139-f0-launch-20261214; its walk(), plain(),
# same(), show() and MANIFEST loop carried unchanged), sent on stdin by connect_potread.sh as `bash -s fetch <PW name>`.
# Read-only: it prints what a potread PW holds, for the fleet to commit UNREAD.
#   PW name: eav139-potread-<UTC> under PS.
# Printed: sacct of the job named in PW/job.jobid, and only under this package's job name; the logs, by name:
# PW/logs/*.out and *.err (the job's stdout and stderr), *.log (the login's, the job's setup log), *.txt (the cancel
# record, the sbatch line) and tee.rc; bound.sha256; out/potread.tsv and out/potread-summary.json (the result); then
# a MANIFEST of every file except the deploy: sha256 for files under 64 MiB, size only above (labelled). Not under
# set -u. Content is printed only from a PLAIN file: no newline in its path, every component below PW a real directory
# or file (no symlink), one hard link, not under deploy/, no ".npz" anywhere in its name; anything else is listed as
# SKIPPED, never read. The bytes printed and hashed are read from descriptors opened BEFORE a second walk of the path
# that must find the same file (device, inode, links); each walk also checks that PW itself is the directory first
# seen (device and inode). (A file or PW swapped away and back between the open and the second walk is not caught:
# the PW is this account's own, written only by the login and the job, which has ended when the result is read.)
set +o posix                                # an inherited POSIXLY_CORRECT would make a failed exec redirection fatal
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^eav139-potread-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not a potread PW name: $2"; exit 2; }
PW=$PS/$2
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
id=
if [ -e "$PW/job.jobid" ] || [ -L "$PW/job.jobid" ]; then
  if plain "$PW/job.jobid"; then
    id=$(cat "$PW/job.jobid" 2>/dev/null)
    if [[ $id =~ ^[0-9]+$ ]]; then echo "job $id"; else echo "job: unreadable id file"; id=; fi
  else
    echo "job: SKIPPED (not a plain file)"
  fi
else
  echo "job: none recorded (no submit)"
fi
if [ -n "$id" ]; then
  echo "== sacct $id"
  sacct -j "$id" -P --name=eav139_potread -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES \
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
  logs=("$PW"/logs/*.out "$PW"/logs/*.err "$PW"/logs/*.log "$PW"/logs/*.txt "$PW"/logs/tee.rc)
else
  logs=(); { [ -e "$PW/logs" ] || [ -L "$PW/logs" ]; } && echo "== SKIPPED logs (not a plain directory; nothing under it listed)"
fi
for f in "${logs[@]}" "$PW"/bound.sha256 "$PW"/out/potread.tsv "$PW"/out/potread-summary.json; do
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
