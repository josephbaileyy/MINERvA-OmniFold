#!/bin/bash
# LL5D-139's one copy step, sent on stdin by connect_stage139.sh as `bash -s`, with three lines behind it: version 2's s1_assembly.npz and cresp.npz in
# base64, and END. It submits nothing and deletes nothing. In this order:
#   1. both files must have arrived at their sha256, and the two tune ratio files must be on scratch at theirs, before anything is written
#   2. up: the two files go into the folder D, 4 entries with its folders. Each is read back from scratch and its sha256 compared
#   3. down: one tar of the two ratio files on stdout. The launcher checks them at home. The log goes to stderr
# A file that is there already is never overwritten: at its sha256 it counts as copied, with any other it is a STOP. So the step can be run again.
# The four sha256 are pins139.json's (test_stage139.py compares).
P=/pscratch/sd/j/josephrb
D=$P/ll5d139-staged-20261224
R=$P/tunes139-20261223T022822Z/out/prep/bridged
ASSEMBLY=2f9486e5800c813074e34c4b33f51eb0afc17c8803f6affad08a0484e6fda609
CRESP=aff31b77096f9e88870fa5dbfc303c9b7da4f3b01270112c0709d465580737e0
G18=c38a853aeb1fbed00d345e399df5f23557c79cca78611feb13bfe9e52ec6b0e1
AR23=dd07a7fbc601d548f9712c14d63851ec5f4e31edc2bbe389adff769d526030ea
umask 077
set -o pipefail
say() { echo "$@" >&2; }
stop() { say "STOP $*"; say "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
hash() { sha256sum | cut -d' ' -f1; }
sha() { dd if="$1" iflag=noatime bs=1M status=none | hash; }      # no access time moves
is() {   # is <file> <sha256>: a plain file with these bytes
  local s
  [ -f "$1" ] && [ ! -L "$1" ] || stop "$1 is not a plain file"
  s=$(sha "$1") || stop "cannot read $1"
  [ "$s" = "$2" ] || stop "$1 is $s, not the pinned $2"
  say "ok $s $(stat -c %s "$1") $1"
}
put() {  # put <base64> <file> <sha256>
  if [ -e "$2" ] || [ -L "$2" ]; then say "there already: $2"
  else (set -o noclobber; printf '%s' "$1" | base64 -d > "$2") && chmod 0400 "$2" || stop "could not write $2"; fi
  is "$2" "$3"
}
main() {
  local a c e n
  [ "$#" -eq 0 ] || stop "it takes no arguments"
  say "host=$(hostname) start=$(date -u +%FT%TZ) D=$D"
  IFS= read -r a && IFS= read -r c && IFS= read -r e && [ "$e" = END ] || stop "the two files did not arrive whole"
  [ "$(printf '%s' "$a" | base64 -d | hash)" = "$ASSEMBLY" ] && [ "$(printf '%s' "$c" | base64 -d | hash)" = "$CRESP" ] || stop "a file did not arrive at its sha256"
  is "$R/genie_v3_g18.json" "$G18"
  is "$R/genie_v3_ar23.json" "$AR23"
  [ ! -L "$D" ] && [ ! -L "$D/s1" ] && mkdir -p "$D/s1" || stop "could not make $D/s1"
  put "$a" "$D/s1/s1_assembly.npz" "$ASSEMBLY"
  put "$c" "$D/cresp.npz" "$CRESP"
  n=$(find "$D" | wc -l) || stop "cannot count $D"
  [ "$n" -eq 4 ] || stop "$D has $n entries, not 4"
  say "COPIED up, $n entries in $D"
  tar --atime-preserve=system -cf - -C "$R" genie_v3_g18.json genie_v3_ar23.json || stop "the tar of the ratio files"
  say "end=$(date -u +%FT%TZ) rc=0"
}
main "$@"; exit $?
