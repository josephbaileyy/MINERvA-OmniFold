#!/bin/bash
# The upload of five files into the project folder, sent on stdin by connect_upload.sh as `bash -s`. Behind it come the five files in base64, one line each,
# in the order of the table, and END. It submits nothing and deletes nothing. In this order:
#   1. every file must have arrived at its size and sha256, and the folder D must not exist, before anything is written
#   2. one mkdir of D. Each file is created new (O_EXCL), flushed, read back from D, and its size and sha256 are compared
# It opens nothing at NERSC but its own five files and lists no folder.
# Exit 0: the last line is DONE. 9: stopped, nothing was written. 1: stopped after the mkdir. Then what is there stays, nobody starts it again, and it
# goes to the director. A second start always ends with 9, because D exists. Any other code (124, 137, 142, 255 ...) means that the step was cut off, and
# nobody knows whether something was written: the folder is looked at in a step of its own. The line before the mkdir can be lost too.
D=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/truths139-20261227
FILES=(
  "4409344 1affc9c7b5ba5659ec5d938d4daaa41173e7c92cbd15bc2d654ee8cf9ef232ca s.out"
  "645520 0059a5a088e91bc4abfbb1819bf1ec82d0cbf9abf499b3a94706d79eebf4c063 truth_ALL.union.npz"
  "645516 ee63628aea120118830c47c84c4fe25b2d54cf985552294a612cdb7fdceaaacb truth_PA.union.npz"
  "645516 77001f71e1093c8b27659e6553e454bb99f855aeff717cf0122b2198580eab97 truth_PB.union.npz"
  "645516 419826948e575f8d305d19e27c896c2f92833170b3b2a6fae1548074b0287ed4 truth_PC.union.npz"
)
umask 027
set -o pipefail
WROTE=9
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=$WROTE"; exit "$WROTE"; }
sum() { sha256sum | cut -d' ' -f1; }
main() {
  local row size want name got n=0 bytes=0 line=()
  [ "$#" -eq 0 ] || stop "it takes no arguments"
  echo "host=$(hostname) start=$(date -u +%FT%TZ) D=$D"
  for row in "${FILES[@]}"; do
    size=${row%% *} name=${row##* } want=${row#* } want=${want% *}
    IFS= read -r "line[n]" <&3 || stop "$name did not arrive whole"
    got=$(printf '%s' "${line[n]}" | base64 -d | wc -c) && [ "$got" = "$size" ] || stop "$name did not arrive at its size"
    got=$(printf '%s' "${line[n]}" | base64 -d | sum) && [ "$got" = "$want" ] || stop "$name did not arrive at its sha256"
    n=$((n + 1))
  done
  IFS= read -r got <&3 && [ "$got" = END ] || stop "the end did not arrive"
  [ ! -e "$D" ] && [ ! -L "$D" ] || stop "$D exists"
  echo "all five files arrived whole; now making $D"
  mkdir "$D" || stop "could not make $D"
  WROTE=1
  n=0
  for row in "${FILES[@]}"; do
    size=${row%% *} name=${row##* } want=${row#* } want=${want% *}
    printf '%s' "${line[n]}" | base64 -d | dd of="$D/$name" bs=1M iflag=fullblock conv=excl,fsync status=none || stop "could not write $name"
    got=$(stat -c %s "$D/$name") && [ "$got" = "$size" ] || stop "$name has another size in $D"
    got=$(dd if="$D/$name" iflag=noatime bs=1M status=none | sum) && [ "$got" = "$want" ] || stop "$name reads back with another sha256"
    chmod 0440 "$D/$name" || stop "could not set the mode of $name"
    echo "ok $want $size $D/$name"
    n=$((n + 1)); bytes=$((bytes + size))
  done
  echo "end=$(date -u +%FT%TZ) rc=0"
  echo "DONE files=$n bytes=$bytes"
}
main "$@" 3<&0; exit $?
