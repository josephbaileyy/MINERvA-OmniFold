#!/bin/bash
# Copies T1's 121 at-risk files home, read-only (t1-atrisk-copy-20261222): sent on stdin by connect_atrisk.sh as `bash -s fetch`.
# Bytes only: no file is opened as an array. Every read is O_NOATIME (dd, tar), so the access times stay as they were.
#   sigma      100 files with no recorded sha256: each one's size, times and sha256 are logged as read here
#   stability  21 files, checked against their committed sha256 and size
# A missing or failing file is logged and left out; the rest are still sent, sigma first, as one tar on stdout. Log on stderr:
#   GOT <set> <sha256> <bytes> <mtime epoch> <atime epoch> <path>  |  MISSING <set> <path>  |  FETCH-ERROR <set> <path>: <why>
# It writes, submits, changes and deletes nothing on NERSC.
# Exit 0: all 121 sent; 5: some sent, the others logged; 3: nothing sent, or tar failed; 2: usage.
# GENERATED: fetch_remote.sh, by mk_atrisk.py from remote_head.sh and files.tsv.
set -o pipefail
P=/pscratch/sd/j/josephrb
say() { echo "$@" >&2; }
[ "$#" -eq 1 ] && [ "$1" = fetch ] || { say "STOP usage"; exit 2; }
say "host=$(hostname) start=$(date -u +%FT%TZ)"
[ -d "$P" ] && [ -x "$P" ] || { say "STOP $P cannot be searched"; exit 3; }
rows() {   # set, sha256 or -, bytes or -, path below $P
cat <<'@@END'
@FILES@
@@END
}
N=0; MISS=0; BAD=0; LIST=()
bad() { say "FETCH-ERROR $1 $2: $3"; BAD=$((BAD + 1)); }
while IFS=$'\t' read -r set want size path; do
  N=$((N + 1)); f=$P/$path
  if [ ! -e "$f" ] && [ ! -L "$f" ]; then
    # only a folder that can be searched can say that a file is gone
    if [ -d "${f%/*}" ] && [ ! -x "${f%/*}" ]; then bad "$set" "$path" "its folder cannot be searched"; continue; fi
    say "MISSING $set $path"; MISS=$((MISS + 1)); continue
  fi
  if [ -L "$f" ] || [ ! -f "$f" ]; then bad "$set" "$path" "not a regular file"; continue; fi
  st=$(stat -c '%s %Y %X' -- "$f") && s=$(dd if="$f" iflag=noatime bs=4M status=none | sha256sum) || { bad "$set" "$path" "cannot read"; continue; }
  s=${s%% *}; [ "$(stat -c '%s %Y %X' -- "$f")" = "$st" ] || { bad "$set" "$path" "it changed while it was read"; continue; }
  [ "$want" = - ] || [ "$s" = "$want" ] || { bad "$set" "$path" "sha256 $s, not $want"; continue; }
  [ "$size" = - ] || [ "${st%% *}" = "$size" ] || { bad "$set" "$path" "${st%% *} bytes, not $size"; continue; }
  say "GOT $set $s $st $path"; LIST+=("$path")
done < <(rows)
RC=3
if [ "${#LIST[@]}" -gt 0 ]; then
  if tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" -- "${LIST[@]}"; then
    if [ "${#LIST[@]}" -eq "$N" ]; then RC=0; else RC=5; fi
  else say "FETCH-ERROR tar"; fi
fi
say "end=$(date -u +%FT%TZ) listed=$N sent=${#LIST[@]} missing=$MISS errors=$BAD rc=$RC"
exit "$RC"
