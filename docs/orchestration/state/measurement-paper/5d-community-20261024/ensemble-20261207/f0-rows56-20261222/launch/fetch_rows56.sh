#!/bin/bash
# F0 rows 5-6 fetch (saul), sent on stdin by connect_rows56.sh as `bash -s fetch <PW name>`. Read-only: it prints what a packsmoke or
# submit PW holds, for the fleet to commit UNREAD. It is rows 1-4's ../../f0-20261213/launch/fetch_f0.sh with the job list, the
# binding, the plain-file walk, the two-descriptor read and the MANIFEST loop kept (carryover-fetch.diff). It never reads inside a tar and
# prints no npz.
# Printed: the job list (one job); the job's sacct rows, each checked to be that job's or one of its tasks'; for each task its stdout and
# the first line of its tar's list, which holds the tar's sha256; packsmoke: the whole list; the login's own records and the plan.
# A task that finished has put its members' logs into its tar, so any member log or status that is still loose belongs to a task
# that failed, was cut off or still runs: those are printed too, at most LOOSE of them, with that task's environment log.
# The MANIFEST lists every file outside the deploy with its sha256, tars included. Not under set -u.
set +o posix                                # an inherited POSIXLY_CORRECT would make a failed exec redirection fatal
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^eav139-f0r56-(packsmoke|submit)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an F0 rows 5-6 packsmoke or submit PW name: $2"; exit 2; }
PW=$PS/$2
KIND=${BASH_REMATCH[1]}
case "$KIND" in packsmoke) NRE='^eav139_f0k56$'; WHAT=smoke; LOGF=%x_%j.out ;; submit) NRE='^eav139_f0p56$'; WHAT=array; LOGF=%x_%A_%a.out ;; esac
LOOSE=400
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
PIDS=(); PNAMES=()
J=$PW/jobids.txt
if [ ! -e "$J" ] && [ ! -L "$J" ]; then
  echo "jobs: none recorded (partial submit)"
elif ! plain "$J"; then
  fail "jobids.txt is not a plain file (not read; sacct not asked)"
elif ! exec 6< "$J" 7< "$J"; then
  exec 6<&- 7<&-; fail "jobids.txt unreadable (sacct not asked)"
elif ! same "$J" 6 7; then
  exec 6<&- 7<&-; fail "jobids.txt changed between the check and the read (not read; sacct not asked)"
else
  js=$(stat -L -c %s /dev/fd/7) && [[ $js =~ ^[0-9]+$ ]] || js=
  jh=$(sha256sum <&6) && jh=${jh%% *} && [[ $jh =~ ^[0-9a-f]{64}$ ]] || { jh=; fail "sha256sum jobids.txt"; }
  jl=$(cat <&7) || { jl=; fail "jobids.txt unreadable (sacct not asked)"; }
  exec 6<&- 7<&-
  jb=$(printf '%s\n' "$jl" | wc -c) && jb=${jb//[^0-9]/} || jb=
  if [ -z "$js" ] || [ "$jb" != "$js" ]; then   # read 4 finding 7: the bytes read are the file's, one newline each
    jh=; fail "jobids.txt is $js bytes, its lines $jb (a NUL, no trailing newline, or written during the read)"
  fi
  n=0; bad=; ids=(); nms=()
  while IFS= read -r line; do
    n=$((n + 1)); id=${line%% *}; name=${line#* }
    if [[ $id =~ ^[0-9]+$ && $name =~ $NRE ]]; then ids+=("$id"); nms+=("$name")
    else bad=1; echo "jobids.txt line $n is not an id and a name of this PW's mode (the file is not printed)"; fi
  done <<< "$jl"
  if [ -n "$bad" ] || [ -z "$jh" ]; then fail "jobids.txt holds a line of another form (sacct not asked)"
  elif [ "${#ids[@]}" = 0 ]; then echo "jobs: none recorded (partial submit)"
  else
    PIDS=("${ids[@]}"); PNAMES=("${nms[@]}")
    echo "== FILE jobids.txt sha256=$jh lines=${#PIDS[@]}"; printf '%s\n' "$jl"; echo
  fi
fi
JID=; JNAME=; TASKS=()
[ "${#PIDS[@]}" -le 1 ] || fail "jobids.txt names ${#PIDS[@]} jobs, not one (none is asked of sacct)"
if [ "${#PIDS[@]}" = 1 ]; then
  # every sacct row of the id (one per array task, or one for the job) must have its name and THIS PW's own submit line
  id=${PIDS[0]}; name=${PNAMES[0]}
  sb=$(sacct -X -n -P -j "$id" -o JobID,JobName,SubmitLine); src=$?
  want=" -J $name -o $PW/logs/$LOGF $PW/job/sbatch_rows56.sh $PW "
  n=0; bad=
  while IFS= read -r row; do
    [ -n "$row" ] || continue
    n=$((n + 1)); rid=${row%%|*}; rest=${row#*|}; sl=${rest#*|}
    [[ $rid =~ ^${id}(_([0-9]+|\[[0-9,%-]+\]))?$ ]] && [ "${rest%%|*}" = "$name" ] && [[ $sl == *"$want"* ]] \
      && [[ ${sl#*"$want"} =~ ^[0-9a-f]{40}\ [0-9a-f]{40}\ $WHAT$ ]] || bad=1
    if [ "$KIND" = submit ]; then [[ $rid =~ _([0-9]+)$ ]] && TASKS+=("${BASH_REMATCH[1]}"); fi
  done <<< "$sb"
  if [ "$src" = 0 ] && [ "$n" -gt 0 ] && [ -z "$bad" ]; then JID=$id; JNAME=$name; echo "job $id $name bound to this PW"
  else fail "job $id $name is not bound to this PW (sacct rc $src, $n rows, each must be this PW's submit line)"; fi
fi
if [ -n "$JID" ]; then
  echo "== sacct $JID"
  sa=$(sacct -j "$JID" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES)
  src=$?
  [ "$src" = 0 ] || fail "sacct rc $src"
  while IFS= read -r row; do
    [ -n "$row" ] || continue
    if [ "$row" = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES" ]; then echo "$row"
    elif [[ ${row%%|*} =~ ^${JID}(_([0-9]+|\[[0-9,%-]+\]))?(\.[A-Za-z0-9_+-]+)?$ ]]; then echo "$row"
    else fail "sacct printed a row of another job: [${row%%|*}] (not printed)"; fi
  done <<< "$sa"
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
files=("$PW"/logs/login.log "$PW"/logs/cancel.txt "$PW"/logs/sbatch-lines.txt "$PW"/logs/submit-journal.txt "$PW"/logs/tee.rc
       "$PW"/census.sha256 "$PW"/job/plan.json "$PW"/job/params.json)
for d in logs status tars; do
  { [ -e "$PW/$d" ] || [ -L "$PW/$d" ]; } || continue
  [ -d "$PW/$d" ] && [ ! -L "$PW/$d" ] || { echo "== SKIPPED $d (not a plain directory; nothing under it listed)"; declare "NO_$d=1"; }
done
if [ -n "$JID" ] && [ -z "$NO_logs" ]; then
  if [ "$KIND" = packsmoke ]; then
    files+=("$PW/logs/${JNAME}_$JID.out" "$PW/logs/env-smoke-$JID.log"); [ -n "$NO_tars" ] || files+=("$PW/tars/task-000.list")
  else
    for t in "${TASKS[@]}"; do
      f=$PW/logs/${JNAME}_${JID}_$t.out; files+=("$f")
      plain "$f" && grep -q '^task rc=0 ' "$f" && continue
      nnn=$(printf '%03d' "$t")
      for e in "$PW/logs/env-$nnn-"*.log; do files+=("$e"); done
    done
  fi
  nl=0
  for f in "$PW"/logs/member-gpu-*.log ${NO_status:-"$PW"/status/member-gpu-*.rc}; do
    [ -f "$f" ] || continue
    nl=$((nl + 1)); [ "$nl" -le "$LOOSE" ] && files+=("$f")
  done
  echo "loose member logs and statuses: $nl (at most $LOOSE printed)"
fi
for f in "${files[@]}"; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  if plain "$f"; then show "$f"; else echo "== SKIPPED ${f#$PW/} (not a plain file: a symlink, a hard link, a newline, deploy/ or npz)"; fi
done
if [ "$KIND" = submit ] && [ -z "$NO_tars" ]; then
  echo "== TARS (the first line of each list)"
  for t in "${TASKS[@]}"; do
    f=$PW/tars/task-$(printf '%03d' "$t").list
    [ -e "$f" ] || [ -L "$f" ] || { echo "task $t: no list"; continue; }
    plain "$f" && h=$(head -n 1 "$f") && [[ $h =~ ^[A-Za-z0-9\ /=._#-]{1,300}$ ]] || { fail "the list of task $t"; continue; }
    echo "task $t: $h"
  done
fi
echo "== MANIFEST (every file under PW except the deploy; sha256 under 64 MiB, size only above; hard-linked: listed, not read)"
find "$PW" -path "$PW/deploy" -prune -o -type f -printf '%s\t%n\t%P\0' | sort -z | (
  lrc=0
  while IFS= read -r -d '' rec; do
    size=${rec%%$'\t'*}; rest=${rec#*$'\t'}; links=${rest%%$'\t'*}; rel=${rest#*$'\t'}
    [[ $size =~ ^[0-9]+$ && $links =~ ^[0-9]+$ && -n $rel ]] || { echo "FETCH-ERROR an unreadable find record"; lrc=3; continue; }
    case "$rel" in *$'\n'*) echo "FETCH-ERROR a file name holds a newline (not read)"; lrc=3; continue ;; esac
    case "$rel" in *$'\t'*) echo "FETCH-ERROR a file name holds a tab (not read)"; lrc=3; continue ;; esac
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
