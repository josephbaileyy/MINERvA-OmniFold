#!/bin/bash
# The test with true weights at 139.57 MeV (truew139): copies its 36 products home, read-only. Sent on stdin by connect_truew139.sh as
#   bash -s results <PW name> <sha256 of products-first.sha256> <sha256 of products-tilt.sha256> <sha256 of products-splits.sha256>
# The fetch prints these three digests. Sent: the 36 products and the three lists.
# All or nothing: each of the three jobs must have passed; each file must be a regular file, no link; each product must have the digest that the pinned
# lists give it; run/runs/ must hold no other file; all together at most 3 GB. Only then does it write one tar to stdout.
# The log goes to stderr: digests, sizes and names, no content. It writes, submits, changes and deletes nothing at NERSC. Every file is
# read with O_NOATIME, so its access time stays; listing run/runs/ may move the access times of these folders. Exit 0: the whole tar was written; 3: a check failed, or tar did;
# 2: usage. Derived from missed-event-20261222/copy-home/copy_remote.sh.
set -o pipefail
P=/pscratch/sd/j/josephrb
LIMIT=3000000000
say() { echo "$@" >&2; }
H='^[0-9a-f]{64}$'
[ "$#" -eq 5 ] && [ "$1" = results ] && [[ $2 =~ ^truew139-[0-9]{8}T[0-9]{6}Z$ && $3 =~ $H && $4 =~ $H && $5 =~ $H ]] || { say "STOP usage: results <PW name> <sha256> <sha256> <sha256>"; exit 2; }
PW=$2; R=$P/$PW; BAD=0; LIST=()
say "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
fail() { say "COPY-ERROR $*"; BAD=1; }
for x in "$R" "$R/status" "$R/run" "$R/run/runs"; do [ -d "$x" ] && [ ! -L "$x" ] || fail "$x: not a folder"; done
for j in first tilt splits; do [ -s "$R/status/$j-passed" ] || fail "the job $j has not passed"; done
bytes() { dd if="$R/$1" iflag=noatime bs=4M status=none; }
declare -A WANT   # path under PW: the digest that its job listed
rows() {   # rows <a job's list> <its sha256> <how many rows>
  local list=$1 want=$2 n=$3 s row got=0
  s=$(bytes "$list" | sha256sum) && [ "${s%% *}" = "$want" ] || { fail "$list is not the pinned list"; return; }
  while IFS= read -r row; do
    [[ ${row:0:64} =~ $H && ${row:64:2} == "  " && ${row:66} =~ ^run/runs/[A-Z0-9]+/[A-Za-z0-9_]+/t3p_[A-Za-z0-9_]+\.npz$ && -z ${WANT[${row:66}]:-} ]] || { fail "$list: a bad row, or a name twice"; return; }
    WANT[${row:66}]=${row:0:64}; got=$((got + 1))
  done < <(bytes "$list")
  [ "$got" -eq "$n" ] || fail "$list has $got rows, not $n"
}
if [ "$BAD" -eq 0 ]; then
  rows products-first.sha256 "$3" 8; rows products-tilt.sha256 "$4" 8; rows products-splits.sha256 "$5" 20
fi
if [ "$BAD" -eq 0 ]; then
  cmp -s <(cd "$R" && find run/runs ! -type d -print | LC_ALL=C sort) <(printf '%s\n' "${!WANT[@]}" | LC_ALL=C sort) || fail "run/runs/ does not hold exactly the listed files"
fi
if [ "$BAD" -eq 0 ]; then
  ALL=$(printf '%s\n' "${!WANT[@]}" products-{first,tilt,splits}.sha256 | LC_ALL=C sort)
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
  say "OK $s $(stat -c %s -- "$R/$f") $f"; LIST+=("$PW/$f")
done <<< "$ALL"
RC=3
if [ "$BAD" -eq 0 ]; then
  tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" --null --files-from=<(printf '%s\0' "${LIST[@]}") && RC=0 || say "COPY-ERROR tar"
else say "STOP nothing sent"; fi
say "end=$(date -u +%FT%TZ) files=${#LIST[@]} rc=$RC"
exit "$RC"
