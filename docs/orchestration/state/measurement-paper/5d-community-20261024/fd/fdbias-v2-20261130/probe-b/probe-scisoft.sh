#!/bin/bash
# FDBIAS V3 option B availability probe, part 2: SciSoft's public package index pages (rev 1 §4.1, O-3).
# Usage: probe-scisoft.sh <sha256 of this file named in the director's GO> <new output dir>
# Fetches four HTML directory-index pages over HTTPS from scisoft.fnal.gov, the server PG's pinned G21_11a copy came
# from. No package or tarball is downloaded. Refuses, contacting nothing, unless the sha matches this file and the
# output directory does not exist yet.
set -eu
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$SELF" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != this file $HAVE" >&2; exit 3; }
[ ! -e "$OUT" ] || { echo "REFUSED: $OUT exists" >&2; exit 3; }
mkdir -p "$OUT"

FAILS=0
for p in genie genie_xsec nuwro gibuu; do
  code=$(curl -sS --proto =https --max-time 60 --max-filesize 2000000 \
    -o "$OUT/index-$p.html" -w '%{http_code}' "https://scisoft.fnal.gov/scisoft/packages/$p/" 2> "$OUT/index-$p.err") || code="curl-rc-$?"
  echo "$p $code" >> "$OUT/http-codes.txt"
  [ "$code" = "200" ] || FAILS=$((FAILS + 1))
done
echo "utc $(date -u +%FT%TZ) fails $FAILS" >> "$OUT/http-codes.txt"
(cd "$OUT" && shasum -a 256 index-* http-codes.txt > SHA256SUMS)
echo "SCISOFT-EXIT fails=$FAILS out=$OUT"
# A 404 for a product SciSoft does not carry is an answer, not a failure of the probe; the receipt reads each code.
exit 0
