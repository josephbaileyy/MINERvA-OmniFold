#!/bin/bash
# F0 rows 1-4 fetch (saul), built from arrays-a's fetch_arrays_a.sh (its plain(), show() and MANIFEST loop carried
# unchanged), sent on stdin by connect_f0.sh as `bash -s fetch <PW name>`. Read-only: it prints what a smoke, packsmoke
# or submit PW holds, for the fleet to commit UNREAD. No npz is printed; each npz's sha256 is in the MANIFEST (the
# verdict compares them with the reference digests).
#   PW name: eav139-f0-<smoke|packsmoke|submit>-<UTC> under PS. A postfetch PW is never fetched: its OUT is the
#   connect's own stdout.
# Printed: the job list PW/jobids.txt ("<id> <name>" per line, as the login wrote it on each sbatch), read ONCE through
# descriptors checked against the path (read 3 finding 11), printed only if every line is an id and a name of this PW's
# mode (smoke eav139_f0s_<pool>, packsmoke eav139_f0k_<pool>, submit eav139_f0p_<pool>_<NNN>), else a diagnostic only,
# nothing is asked of sacct and the fetch is rc 3 (no file: a partial submit, reported as such). Its byte count is
# checked against the bytes read (a NUL, a lost trailing newline or a line appended during the read: read 4 finding 7).
# Each pair is then BOUND to this PW (read 3 finding 10, read 4 finding 6): one sacct -X of the ids must give, for each
# id, one row with exactly its name and a SubmitLine whose words are, at their positions, `-J <name> -o
# <PW>/logs/%x_%j.out <PW>/job/sbatch_f0_<member|pack>.sh <PW> <M> <producer>` then the member and its pool, or the
# pool and the pack's members; sacct (job and steps) is asked for the bound ids only, and every row it prints is
# checked to be a bound id's (a row of another job is a FETCH-ERROR, not printed); a pair that does not bind is a
# FETCH-ERROR. The logs, by name: each bound job's stdout logs/<name>_<id>.out and environment log
# logs/env-<pool>-<id>.log; for each member a BOUND SubmitLine names (never a glob): logs/member-<pool>-<m>.log,
# status/member-<pool>-<m>.rc, rerun-<pool>-<m>.json and manifest-<pool>-<m>.tsv; the login's own logs/login.log,
# cancel.txt, sbatch-lines.txt, submit-journal.txt and tee.rc; census.json and census.sha256; job/jobs.tsv; then a
# MANIFEST of every file except the deploy: sha256 for files under 64 MiB, size only above (labelled). Not under set -u.
# Content is printed only from a PLAIN file: no newline in its path, every component below PW a real directory or file
# (no symlink), one hard link, not under deploy/, no ".npz" anywhere in its name; anything else is listed as SKIPPED,
# never read. The bytes printed and hashed are read from descriptors opened BEFORE a second walk of the path that must
# find the same file (device, inode, links): a path changed between the checks and the read is SKIPPED or an error,
# never followed; each walk also checks that PW itself is the directory first seen (device and inode). (A file or PW
# swapped away and back between the open and the second walk is not caught: the PW is this
# account's own, written only by its own jobs, which have ended when the verdict reads a fetch.)
set +o posix                                # an inherited POSIXLY_CORRECT would make a failed exec redirection fatal
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^eav139-f0-(smoke|packsmoke|submit)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an F0 smoke, packsmoke or submit PW name: $2"; exit 2; }
PW=$PS/$2
case "${BASH_REMATCH[1]}" in                # the job names this PW's mode submits (login_f0.sh NAME_RE, per mode)
  smoke) NRE='^eav139_f0s_(cpu|gpu)$' ;; packsmoke) NRE='^eav139_f0k_(cpu|gpu)$' ;; submit) NRE='^eav139_f0p_(cpu|gpu)_[0-9]{3}$' ;;
esac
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
BIDS=(); BNAMES=(); BMEMS=()
bindline() {   # bindline <name> <SubmitLine>: prints the members (pool:member ...) if the line runs this PW's job script
  # with this name at its positions (read 4 finding 6), else nothing and rc 1
  local name=$1 sl=" $2 " pool w=() m out=()
  pool=${name#eav139_f0?_}; pool=${pool%%_*}
  [[ $sl == *" -J $name -o $PW/logs/%x_%j.out $PW/job/sbatch_f0_"* ]] || return 1
  read -r -a w <<< "${sl#*" -J $name -o $PW/logs/%x_%j.out $PW/job/sbatch_f0_"}"
  [ "${w[1]}" = "$PW" ] && [[ ${w[2]} =~ ^[0-9a-f]{40}$ && ${w[3]} =~ ^[0-9a-f]{40}$ ]] || return 1
  case "${w[0]}" in
    member.sh) [ "${#w[@]}" = 6 ] && [ "${w[5]}" = "$pool" ] || return 1; out=("$pool:${w[4]}") ;;
    pack.sh)   [ "${#w[@]}" -ge 6 ] && [ "${w[4]}" = "$pool" ] || return 1
               for m in "${w[@]:5}"; do out+=("$pool:$m"); done ;;
    *) return 1 ;;
  esac
  for m in "${out[@]}"; do [[ ${m#*:} =~ ^[A-Za-z0-9_.-]+$ ]] || return 1; done
  echo "${out[*]}"
}
if [ "${#PIDS[@]}" -gt 0 ]; then
  # one sacct row per id: exactly its name, and a SubmitLine that runs THIS PW's own job script (a PW name is unique)
  sb=$(sacct -X -n -P -j "$(IFS=,; echo "${PIDS[*]}")" -o JobID,JobName,SubmitLine); src=$?
  if [ "$src" != 0 ]; then
    fail "sacct (the pairs) rc $src"
  else
    for ((x = 0; x < ${#PIDS[@]}; x++)); do
      id=${PIDS[$x]}; name=${PNAMES[$x]}; hit=0; ok=0; mems=
      while IFS= read -r row; do
        [ "${row%%|*}" = "$id" ] || continue
        hit=$((hit + 1)); rest=${row#*|}
        [ "${rest%%|*}" = "$name" ] && mems=$(bindline "$name" "${rest#*|}") && ok=1
      done <<< "$sb"
      if [ "$hit" = 1 ] && [ "$ok" = 1 ]; then
        BIDS+=("$id"); BNAMES+=("$name"); read -r -a mm <<< "$mems"; BMEMS+=("${mm[@]}")
        echo "job $id $name bound to this PW (members ${mems})"
      else fail "job $id $name is not bound to this PW (sacct rows $hit; name and this PW's job script at its position: $ok)"; fi
    done
  fi
fi
if [ "${#BIDS[@]}" -gt 0 ]; then
  echo "== sacct ${BIDS[*]}"
  sa=$(sacct -j "$(IFS=,; echo "${BIDS[*]}")" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES)
  src=$?
  [ "$src" = 0 ] || fail "sacct rc $src"
  while IFS= read -r row; do                     # read 4 finding 6: only the bound ids' rows (job and steps)
    [ -n "$row" ] || continue
    id=${row%%|*}; base=${id%%.*}
    if [ "$row" = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES" ]; then echo "$row"
    elif [[ $id =~ ^[0-9]+(\.[A-Za-z0-9_+-]+)?$ && " ${BIDS[*]} " == *" $base "* ]]; then echo "$row"
    else fail "sacct printed a row of a job not bound to this PW: [${row%%|*}] (not printed)"; fi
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
RRN=0; RRB=0
showrr() {   # showrr <plain path>: a run record, read ONCE through a descriptor checked against the path, at most 64 KiB
  # (a file of 64 KiB or more is SKIPPED); the one buffer read is hashed and printed, and counted only when the
  # header, the body and the separator were all written (delta read finding 13: every stage of each pipeline checked)
  local b n h
  exec 5< "$1" || { exec 5<&-; fail "open $1"; return 1; }
  if ! same "$1" 5; then exec 5<&-; echo "== SKIPPED ${1#$PW/} (changed between the check and the read)"; return 1; fi
  b=$(set -o pipefail; head -c 65536 <&5 | base64 -w0) || { exec 5<&-; fail "read $1"; return 1; }   # head's and base64's
  exec 5<&-
  n=$(printf %s "$b" | base64 -d | wc -c) && n=${n//[^0-9]/} && [ -n "$n" ] || { fail "size $1"; return 1; }
  if [ "$n" -ge 65536 ]; then echo "== SKIPPED ${1#$PW/} (64 KiB or more)"; return 1; fi
  h=$(printf %s "$b" | base64 -d | sha256sum) && h=${h%% *} && [[ $h =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; return 1; }
  { echo "== FILE ${1#$PW/} sha256=$h bytes=$n" && (set -o pipefail; printf %s "$b" | base64 -d) && echo; } \
    || { fail "print $1 (the section may be partial; not counted)"; return 1; }
  RRN=$((RRN + 1)); RRB=$((RRB + n))
}
if [ -d "$PW/logs" ] && [ ! -L "$PW/logs" ]; then
  logs=()
  for ((x = 0; x < ${#BIDS[@]}; x++)); do
    pool=${BNAMES[$x]#eav139_f0?_}; pool=${pool%%_*}
    logs+=("$PW/logs/${BNAMES[$x]}_${BIDS[$x]}.out" "$PW/logs/env-$pool-${BIDS[$x]}.log")
  done
  for m in "${BMEMS[@]}"; do logs+=("$PW/logs/member-${m%%:*}-${m#*:}.log"); done   # bound members only (read 4 f. 6)
  logs+=("$PW"/logs/login.log "$PW"/logs/cancel.txt "$PW"/logs/sbatch-lines.txt "$PW"/logs/submit-journal.txt "$PW"/logs/tee.rc)
else
  logs=(); { [ -e "$PW/logs" ] || [ -L "$PW/logs" ]; } && echo "== SKIPPED logs (not a plain directory; nothing under it listed)"
fi
if [ -d "$PW/status" ] && [ ! -L "$PW/status" ]; then
  for m in "${BMEMS[@]}"; do logs+=("$PW/status/member-${m%%:*}-${m#*:}.rc"); done
elif [ -e "$PW/status" ] || [ -L "$PW/status" ]; then
  echo "== SKIPPED status (not a plain directory; nothing under it listed)"
fi
for m in "${BMEMS[@]}"; do logs+=("$PW/rerun-${m%%:*}-${m#*:}.json" "$PW/manifest-${m%%:*}-${m#*:}.tsv"); done
# the bound members' run records (D02 (B), DIR-RULING-F0-D02-SCOPE-1219; rev 2 after read 1, findings 11-13): RUN-*.done,
# RUN-*.SHA256SUMS and ensemble-union/RUN-*.json under out-<pool>-<member>. The out dir and its ensemble-union dir are
# checked to be plain directories BEFORE anything under them is listed; a RUN- name not of the run-record form is
# SKIPPED, named when its characters are [A-Za-z0-9_.-], else unnamed (delta read finding 12); the MANIFEST below still
# lists and hashes every file; each file must be plain (walk: no link, one hard link) and is printed by showrr below
RRS=()
for m in "${BMEMS[@]}"; do
  od=$PW/out-${m%%:*}-${m#*:}
  { [ -e "$od" ] || [ -L "$od" ]; } || continue
  if [ ! -d "$od" ] || [ -L "$od" ]; then echo "== SKIPPED ${od#$PW/} (not a plain directory; nothing under it listed)"; continue; fi
  ud=$od/ensemble-union; uok=1
  if { [ -e "$ud" ] || [ -L "$ud" ]; } && { [ ! -d "$ud" ] || [ -L "$ud" ]; }; then
    echo "== SKIPPED ${ud#$PW/} (not a plain directory; nothing under it listed)"; uok=
  fi
  for f in "$od"/RUN-* ${uok:+"$ud"/RUN-*}; do
    [ -e "$f" ] || [ -L "$f" ] || continue
    b=${f##*/}
    case "$f" in "$ud"/*) rx='^RUN-[A-Za-z0-9_.-]+[.]json$' ;; *) rx='^RUN-[A-Za-z0-9_.-]+[.](done|SHA256SUMS)$' ;; esac
    if [[ ! $b =~ $rx ]]; then
      fd=${f%/*}
      if [[ $b =~ ^RUN-[A-Za-z0-9_.-]+$ ]]; then echo "== SKIPPED ${f#$PW/} (a RUN- name not of the run-record form; not read here, listed in the MANIFEST)"
      else echo "== SKIPPED ${fd#$PW/} (a RUN- name outside [A-Za-z0-9_.-]; not named or read here, listed in the MANIFEST)"; fi
      continue
    fi
    if ! plain "$f"; then echo "== SKIPPED ${f#$PW/} (not a plain file: a symlink, a hard link, a newline, deploy/ or npz)"; continue; fi
    RRS+=("$f")
  done
done
for f in "${logs[@]}" "$PW"/census.json "$PW"/census.sha256 "$PW"/job/jobs.tsv; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  if plain "$f"; then show "$f"; else echo "== SKIPPED ${f#$PW/} (not a plain file: a symlink, a hard link, a newline, deploy/ or npz)"; fi
done
for f in "${RRS[@]}"; do showrr "$f"; done
echo "== RUN RECORDS v2 files=$RRN bytes=$RRB (bound members' RUN-*.done, RUN-*.SHA256SUMS, ensemble-union/RUN-*.json; plain, single-link, under 64 KiB; counted as printed)"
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
