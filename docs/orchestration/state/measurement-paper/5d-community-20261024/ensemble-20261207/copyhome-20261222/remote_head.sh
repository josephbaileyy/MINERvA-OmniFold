#!/bin/bash
# Copies pinned files home (copyhome-20261222), read-only: sent on stdin by connect_copyhome.sh as `bash -s <set> [args]`.
#   ms139 | closure | central | pool | native | ptruth | carbon135 | v2members | v1replay | v2added   the files of that set in the list below
#   gencmp <PW name> <sha256 of its out.sha256>  the generator rebuild's arrays, pinned by the job's own digest file
#   gencmpH <PW name> <sha256 of its out.sha256> the same for its hydrogen half; that file's rows are paths below the PW, and
#                                                they are the whole list (a job that skipped a step has fewer)
#   gencmpN <PW name> <sha256 of its out.sha256> the same for its native NuWro-on-CH sample
# Each file must be a regular file, no link, with its pinned size and sha256. 138 files of `native` have no recorded sha256 ("-" in the
# list): they are checked by size ONLY, logged as SIZE-ONLY with the sha256 read here, which unpack.py then requires. Only if ALL pass does it write one tar to stdout;
# otherwise stdout stays empty. The log goes to stderr. It writes, submits, changes and deletes nothing on NERSC.
# Every read of a listed file is O_NOATIME (dd, tar), so a copy leaves the access times as they were.
# `dnrepeat` and `run5a` only: a file that is not there is logged as MISSING and the others are still sent (exit 4). A file that is there but
# differs from its pin still stops the whole set.
# `period2d` has no recorded sizes: every size is logged and added up before any file is read, and over 500 MB (500,000,000 bytes) nothing is sent.
# Exit 0: the whole tar was written; 4: it was, without the MISSING files; 3: a file failed, or tar did; 2: usage. GENERATED: fetch_remote.sh, by mk_copyhome.py.
set -o pipefail
P=/pscratch/sd/j/josephrb
say() { echo "$@" >&2; }
MODE=${1:-}
case "$MODE" in
  ms139|closure|central|pool|native|ptruth|carbon135|dnrepeat|run5a|period2d|v2members|v1replay|v2added) [ "$#" -eq 1 ] || { say "STOP usage"; exit 2; } ;;
  gencmp) [ "$#" -eq 3 ] && [[ $2 =~ ^gencmp139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ $3 =~ ^[0-9a-f]{64}$ ]] || { say "STOP usage"; exit 2; } ;;
  gencmpH) [ "$#" -eq 3 ] && [[ $2 =~ ^gencmpH139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ $3 =~ ^[0-9a-f]{64}$ ]] || { say "STOP usage"; exit 2; } ;;
  gencmpN) [ "$#" -eq 3 ] && [[ $2 =~ ^gencmpN139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ $3 =~ ^[0-9a-f]{64}$ ]] || { say "STOP usage"; exit 2; } ;;
  *) say "STOP usage"; exit 2 ;;
esac
say "host=$(hostname) start=$(date -u +%FT%TZ) set=$MODE"
rows() {   # set, sha256, bytes, path below $P
cat <<'@@END'
@FILES@
@@END
}
BAD=0; GONE=0; LIST=()
check() {   # check <sha256, or - when only the size is> <bytes, or - when only the digest is pinned> <path below $P>
  local f=$P/$3 s n w=OK
  [ "$1$2" != -- ] || { say "FETCH-ERROR $3: no pin"; BAD=1; return; }
  case "$MODE" in dnrepeat|run5a) if [ ! -e "$f" ] && [ ! -L "$f" ]; then say "MISSING $3"; GONE=$((GONE + 1)); return; fi ;; esac
  if [ ! -f "$f" ] || [ -L "$f" ]; then say "FETCH-ERROR $3: not a regular file"; BAD=1; return; fi
  n=$(stat -c %s -- "$f") && s=$(dd if="$f" iflag=noatime bs=4M status=none | sha256sum) || { say "FETCH-ERROR $3: cannot read"; BAD=1; return; }
  if [ "$1" = - ]; then w=SIZE-ONLY; else [ "${s%% *}" = "$1" ]; fi || { say "FETCH-ERROR $3: sha256 ${s%% *}, not $1"; BAD=1; return; }
  [ "$2" = - ] || [ "$n" = "$2" ] || { say "FETCH-ERROR $3: $n bytes, not $2"; BAD=1; return; }
  say "$w ${s%% *} $n $3"; LIST+=("$3")
}
if [ "$MODE" = gencmp ]; then
  check "$3" - "$2/out.sha256"
  if [ "$BAD" -eq 0 ]; then
    n=0
    while read -r s name; do
      [[ $s =~ ^[0-9a-f]{64}$ && $name =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { say "FETCH-ERROR a bad row in out.sha256"; BAD=1; continue; }
      check "$s" - "$2/out/$name"; n=$((n + 1))
    done < "$P/$2/out.sha256"
    [ "$n" -eq 34 ] || { say "FETCH-ERROR out.sha256 has $n rows, not 34 (33 arrays and rebuild.json)"; BAD=1; }
  fi
elif [ "$MODE" = gencmpH ] || [ "$MODE" = gencmpN ]; then
  check "$3" - "$2/out.sha256"
  if [ "$BAD" -eq 0 ]; then
    while read -r s name; do
      [[ $s =~ ^[0-9a-f]{64}$ && $name =~ ^out(/[A-Za-z0-9][A-Za-z0-9._-]*){1,2}$ ]] || { say "FETCH-ERROR a bad row in out.sha256"; BAD=1; continue; }
      check "$s" - "$2/$name"
    done < "$P/$2/out.sha256"
    [ "${#LIST[@]}" -gt 1 ] || { say "FETCH-ERROR out.sha256 lists nothing"; BAD=1; }
  fi
else
  if [ "$MODE" = period2d ]; then
    SUM=0
    while IFS=$'\t' read -r set s n path; do
      [ "$set" = "$MODE" ] || continue
      if [ ! -e "$P/$path" ] && [ ! -L "$P/$path" ]; then say "FETCH-ERROR $path: missing"; BAD=1
      elif n=$(stat -c %s -- "$P/$path"); then say "SIZE $n $path"; SUM=$((SUM + n))
      else say "FETCH-ERROR $path: cannot stat"; BAD=1; fi
    done < <(rows)
    say "SIZE-TOTAL $SUM"
    [ "$SUM" -le 500000000 ] || { say "FETCH-ERROR the total is over 500000000 bytes"; BAD=1; }
  fi
  [ "$BAD" -ne 0 ] || while IFS=$'\t' read -r set s n path; do [ "$set" = "$MODE" ] && check "$s" "$n" "$path"; done < <(rows)
fi
RC=3
if [ "$BAD" -eq 0 ] && [ "${#LIST[@]}" -gt 0 ]; then
  tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" -- "${LIST[@]}" && RC=0 || say "FETCH-ERROR tar"
else say "STOP nothing sent"; fi
[ "$RC" -ne 0 ] || [ "$GONE" -eq 0 ] || RC=4
say "end=$(date -u +%FT%TZ) files=${#LIST[@]} missing=$GONE rc=$RC"
exit "$RC"
