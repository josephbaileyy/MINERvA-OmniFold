#!/bin/bash
# The loop tests at 139.57 MeV: copies their products home for the one read, read-only. Sent on stdin by connect_loop_copy.sh as
#   bash -s results <PW name> <sha256 of run/log-first/SHA256SUMS> <the same of log-trees> <the same of log-nets> <number of products>
# The three fetches print these digests; the lists name the products, and the number is the sum of their rows.
# Sent: the products and the small files that lp_read.py reads (manifest.json, rates.json, prep/NO-D if it is there, and of each job SHA256SUMS
# and its DONE, STOP or FAILED).
# All or nothing: each job must have a DONE, or a STOP or FAILED; each file must be a regular file, no link; each product must have the digest
# that its pinned list gives it; runs/ must hold no other file; all together at most 1.5 GB. Only then does it write one tar to stdout.
# The log goes to stderr: digests, sizes and names, no content. It writes, submits, changes and deletes nothing at NERSC. Every file is read with
# O_NOATIME. Exit 0: the whole tar was written; 3: a check failed, or tar did; 2: usage. Derived from missed-event-20261222/copy-home.
set -o pipefail
P=/pscratch/sd/j/josephrb
LIMIT=1500000000
say() { echo "$@" >&2; }
H='^[0-9a-f]{64}$'
[ "$#" -eq 6 ] && [ "$1" = results ] && [[ $2 =~ ^loop139-[0-9]{8}T[0-9]{6}Z$ && $3 =~ $H && $4 =~ $H && $5 =~ $H && $6 =~ ^[1-9][0-9]?$ ]] \
  || { say "STOP usage: results <PW name> <sha256> <sha256> <sha256> <number of products>"; exit 2; }
PW=$2; R=$P/$PW/run; N=$6; BAD=0; LIST=(); MARKS=()
say "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
fail() { say "COPY-ERROR $*"; BAD=1; }
for x in "$P/$PW" "$R" "$R/runs" "$R/log-first" "$R/log-trees" "$R/log-nets"; do [ -d "$x" ] && [ ! -L "$x" ] || fail "$x: not a folder"; done
for j in first trees nets; do
  k=0
  for x in DONE STOP FAILED; do
    if [ -e "$R/log-$j/$x" ] || [ -L "$R/log-$j/$x" ]; then MARKS+=("log-$j/$x"); k=1; say "MARK log-$j/$x"; fi
  done
  [ "$k" = 1 ] || fail "the $j job has no DONE, STOP or FAILED"
done
bytes() { dd if="$R/$1" iflag=noatime bs=4M status=none; }
declare -A WANT   # path under run/: the digest that its job listed
rows() {   # rows <a job's SHA256SUMS> <its sha256>
  local list=$1 s row
  s=$(bytes "$list" | sha256sum) && [ "${s%% *}" = "$2" ] || { fail "$list is not the pinned list"; return; }
  while IFS= read -r row; do
    [[ ${row:0:64} =~ $H && ${row:64:2} == "  " && ${row:66} =~ ^runs/[A-Za-z0-9]+/[A-Za-z0-9_]+/[A-Za-z0-9_]+\.npz$ && -z ${WANT[${row:66}]:-} ]] \
      || { fail "$list: a bad row, or a name twice"; return; }
    WANT[${row:66}]=${row:0:64}
  done < <(bytes "$list")
}
if [ "$BAD" -eq 0 ]; then
  rows log-first/SHA256SUMS "$3"; rows log-trees/SHA256SUMS "$4"; rows log-nets/SHA256SUMS "$5"
  [ "$BAD" -ne 0 ] || [ "${#WANT[@]}" -eq "$N" ] || fail "the lists name ${#WANT[@]} products, not $N"
fi
if [ "$BAD" -eq 0 ]; then
  cmp -s <(cd "$R" && find runs ! -type d -print | LC_ALL=C sort) <(printf '%s\n' "${!WANT[@]}" | LC_ALL=C sort) || fail "runs/ does not hold exactly the listed files"
fi
if [ "$BAD" -eq 0 ]; then
  if [ -e "$R/prep/NO-D" ] || [ -L "$R/prep/NO-D" ]; then MARKS+=(prep/NO-D); say "MARK prep/NO-D"; fi
  ALL=$(printf '%s\n' "${!WANT[@]}" "${MARKS[@]}" manifest.json rates.json log-{first,trees,nets}/SHA256SUMS | LC_ALL=C sort)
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
