#!/bin/bash
# The upload of five files into the project folder, sent on stdin by connect_upload.sh as `bash -s`. Behind it come the bytes of the five files, one right
# after the other in the order of the table, and END. It submits nothing and deletes nothing but its own temporary folder. In this order:
#   1. the files go into a new temporary folder on the login node. Every file must have arrived at its size and sha256, and the folder D must not exist,
#      before anything is written in the project folder
#   2. one mkdir of D. Each file is created new (O_EXCL), flushed, read back from D, and its size and sha256 are compared
# It opens nothing at NERSC but its own five files and lists no folder. No file goes through a variable of bash: in December NERSC's bash crashed on that.
# Exit 0: the last line is DONE. 9: stopped, nothing was written in the project folder. 1: stopped after the mkdir. Then what is there stays, nobody starts
# it again, and it goes to the director. A second start always ends with 9, because D exists. Any other code (124, 137, 142, 255 ...) means that the step was cut off, and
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
  local row size want name got n=0 bytes=0
  [ "$#" -eq 0 ] || stop "it takes no arguments"
  echo "host=$(hostname) start=$(date -u +%FT%TZ) D=$D"
  T=$(mktemp -d /tmp/truths139.XXXXXXXX) || stop "no temporary folder"
  trap 'rm -rf -- "${T:?}"' EXIT
  for row in "${FILES[@]}"; do
    size=${row%% *} name=${row##* } want=${row#* } want=${want% *}
    head -c "$size" > "$T/$name" || stop "could not take in $name"
    got=$(stat -c %s "$T/$name") && [ "$got" = "$size" ] || stop "$name did not arrive whole"
    got=$(sum < "$T/$name") && [ "$got" = "$want" ] || stop "$name did not arrive at its sha256"
  done
  cmp -s - <(echo END) || stop "the end did not arrive"
  [ ! -e "$D" ] && [ ! -L "$D" ] || stop "$D exists"
  echo "all five files arrived whole; now making $D"
  mkdir "$D" || stop "could not make $D"
  WROTE=1
  for row in "${FILES[@]}"; do
    size=${row%% *} name=${row##* } want=${row#* } want=${want% *}
    dd of="$D/$name" bs=1M conv=excl,fsync status=none < "$T/$name" || stop "could not write $name"
    got=$(stat -c %s "$D/$name") && [ "$got" = "$size" ] || stop "$name has another size in $D"
    got=$(dd if="$D/$name" iflag=noatime bs=1M status=none | sum) && [ "$got" = "$want" ] || stop "$name reads back with another sha256"
    chmod 0440 "$D/$name" || stop "could not set the mode of $name"
    echo "ok $want $size $D/$name"
    n=$((n + 1)); bytes=$((bytes + size))
  done
  echo "end=$(date -u +%FT%TZ) rc=0"
  echo "DONE files=$n bytes=$bytes"
}
main "$@"; exit $?
