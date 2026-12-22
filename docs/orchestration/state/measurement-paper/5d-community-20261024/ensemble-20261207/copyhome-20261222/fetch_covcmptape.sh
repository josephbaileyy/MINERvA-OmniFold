#!/bin/bash
# Streams two archives of LL5D's original files from HPSS to stdout, read-only: sent on stdin by connect_covcmptape.sh as `bash -s covcmptape`.
# First it lists LL5D's folder. Only if both archives have the sizes in LL5D's committed listing does it write them, whole and in this order:
# toys.tar, null_roles.tar. Nothing is staged or written on scratch, CFS or HPSS. The log goes to stderr.
# hsi is /usr/bin/hsi on the login nodes, and reads /dev/null so that it cannot take this script from stdin.
# Exit 0: both were sent; 3: a size differs or hsi failed (what came home is then not used); 2: usage.
set -o pipefail
H=/home/j/josephrb/mnv-ll5d-unfolds-r2-20261116
say() { echo "$@" >&2; }
[ "$#" -eq 1 ] && [ "$1" = covcmptape ] || { say "STOP usage"; exit 2; }
say "host=$(hostname) start=$(date -u +%FT%TZ) set=$1"
command -v hsi >&2 || { say "STOP no hsi"; exit 3; }
L=$(timeout 300 hsi -q "ls -l $H" 2>&1 < /dev/null) || { say "$L"; say "STOP hsi cannot list $H"; exit 3; }
say "$L"
for a in "toys.tar 423021056" "null_roles.tar 76614656"; do
  n=$(awk -v f="${a% *}" -v s="${a#* }" '$NF == f { k++; for (i = 1; i < NF; i++) if ($i == s) m++ } END { print k + 0, m + 0 }' <<< "$L")
  [ "$n" = "1 1" ] || { say "STOP ${a% *} is not listed once at ${a#* } bytes; nothing sent"; exit 3; }
done
for f in toys null_roles; do
  hsi -q "get - : $H/$f.tar" < /dev/null; r=$?
  say "get $f.tar rc=$r $(date -u +%FT%TZ)"
  [ "$r" -eq 0 ] || { say "STOP"; exit 3; }
done
say "end=$(date -u +%FT%TZ) rc=0"
exit 0
