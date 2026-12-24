#!/bin/bash
# The missed-event test at 139.57 MeV: copies its results home for the one final read, read-only. Sent on stdin by connect_met139_copy.sh as
#   bash -s results <PW name> <sha256 of run/log-main/SHA256SUMS> <sha256 of run/log-partb/SHA256SUMS>
# The END fetches of the main job and Part B print these two digests. The first list names the 89 products, the second Part B's one.
# Sent: these 90 files and the eight receipts that met_read.py reads (DONE and SHA256SUMS of each job, controls.json of the dry and main jobs).
# All or nothing: each of the three jobs must have its DONE and no STOP or FAILED; each file must be a regular file, no link; each product must
# have the digest that the pinned lists give it, and the dry job's list must agree with them; runs/ and partb/ must hold no other file; all together at most 3 GB. Only then does it write one tar to stdout.
# The log goes to stderr: digests, sizes and names, no content. It writes, submits, changes and deletes nothing at NERSC. Every file is
# read with O_NOATIME, so its access time stays; listing runs/ and partb/ may move the access times of these folders. Exit 0: the whole tar was written; 3: a check failed, or tar did; 2: usage. Derived from copyhome-20261222/fetch_results139.sh.
set -o pipefail
P=/pscratch/sd/j/josephrb
LIMIT=3000000000
say() { echo "$@" >&2; }
H='^[0-9a-f]{64}$'
[ "$#" -eq 4 ] && [ "$1" = results ] && [[ $2 =~ ^met139-[0-9]{8}T[0-9]{6}Z$ && $3 =~ $H && $4 =~ $H ]] || { say "STOP usage: results <PW name> <sha256> <sha256>"; exit 2; }
PW=$2; R=$P/$PW/run; BAD=0; LIST=()
say "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
fail() { say "COPY-ERROR $*"; BAD=1; }
for x in "$P/$PW" "$R" "$R/runs" "$R/partb" "$R/log-dry" "$R/log-main" "$R/log-partb"; do [ -d "$x" ] && [ ! -L "$x" ] || fail "$x: not a folder"; done
for j in dry main partb; do
  [ -s "$R/log-$j/DONE" ] || fail "the $j job has no DONE"
  for x in STOP FAILED; do [ ! -e "$R/log-$j/$x" ] && [ ! -L "$R/log-$j/$x" ] || fail "the $j job has a $x"; done
done
bytes() { dd if="$R/$1" iflag=noatime bs=4M status=none; }
declare -A WANT   # path under run/: the digest that its job listed
rows() {   # rows <a job's SHA256SUMS> <its sha256> <how many rows> <what every name must look like>
  local list=$1 want=$2 n=$3 like=$4 s row got=0
  s=$(bytes "$list" | sha256sum) && [ "${s%% *}" = "$want" ] || { fail "$list is not the pinned list"; return; }
  while IFS= read -r row; do
    [[ ${row:0:64} =~ $H && ${row:64:2} == "  " && ${row:66} =~ $like && -z ${WANT[${row:66}]:-} ]] || { fail "$list: a bad row, or a name twice"; return; }
    WANT[${row:66}]=${row:0:64}; got=$((got + 1))
  done < <(bytes "$list")
  [ "$got" -eq "$n" ] || fail "$list has $got rows, not $n"
}
if [ "$BAD" -eq 0 ]; then
  rows log-main/SHA256SUMS "$3" 89 '^runs/[A-Za-z0-9]+/[a-z0-9_]+/met_[A-Za-z0-9_]+\.npz$'
  [ "$(bytes log-dry/SHA256SUMS | wc -l)" = 8 ] && [ "$(bytes log-dry/SHA256SUMS | LC_ALL=C sort -u | grep -cxFf <(bytes log-main/SHA256SUMS))" = 8 ] || fail "log-dry/SHA256SUMS is not eight rows of the main job's list"
  rows log-partb/SHA256SUMS "$4" 1 '^partb/met_partb\.npz$'
fi
if [ "$BAD" -eq 0 ]; then
  cmp -s <(cd "$R" && find runs partb ! -type d -print | LC_ALL=C sort) <(printf '%s\n' "${!WANT[@]}" | LC_ALL=C sort) || fail "runs/ and partb/ do not hold exactly the listed files"
fi
if [ "$BAD" -eq 0 ]; then
  ALL=$(printf '%s\n' "${!WANT[@]}" log-{dry,main,partb}/{DONE,SHA256SUMS} log-{dry,main}/controls.json | LC_ALL=C sort)
  SUM=0
  while IFS= read -r f; do
    [ -f "$R/$f" ] && [ ! -L "$R/$f" ] || { fail "$f: not a regular file"; continue; }
    n=$(stat -c %s -- "$R/$f") && SUM=$((SUM + n)) || fail "$f: cannot stat"
  done <<< "$ALL"
  say "SIZE-TOTAL $SUM"
  [ "$SUM" -le "$LIMIT" ] || fail "the total is over $LIMIT bytes"
fi
[ "$BAD" -ne 0 ] || while IFS= read -r f; do
  s=$(bytes "$f" | sha256sum) || { fail "$f: cannot read"; continue; }
  s=${s%% *}; [ "$s" = "${WANT[$f]:-$s}" ] || { fail "$f: sha256 $s, not the listed ${WANT[$f]}"; continue; }
  say "OK $s $(stat -c %s -- "$R/$f") $f"; LIST+=("$PW/run/$f")
done <<< "$ALL"
RC=3
if [ "$BAD" -eq 0 ]; then
  tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" --null --files-from=<(printf '%s\0' "${LIST[@]}") && RC=0 || say "COPY-ERROR tar"
else say "STOP nothing sent"; fi
say "end=$(date -u +%FT%TZ) files=${#LIST[@]} rc=$RC"
exit "$RC"
