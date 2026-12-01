#!/bin/bash
# FDBIAS V3 config-only follow-up (probe-c), part 2: NuWro's parameter files from SciSoft's public packages.
# Usage: nuwro-scisoft.sh <sha256 of this file named in the director's GO> <new output dir>
# For v17_01 (the candidate) and v21_09_1 (the build's release, for a like-for-like comparison):
#   1. fetch the version's index page over HTTPS;
#   2. pick ONE tarball name by a fixed rule: hrefs matching ^nuwro-[0-9.]+-[A-Za-z0-9]+-x86_64-.*\.tar\.bz2$, sorted,
#      the first containing "prof", else the first;
#   3. download it over HTTPS (at most 1.5 GB) into OUT/<version>/, record its sha256 and its member list;
#   4. extract ONLY members whose path matches (^|/)params[^/]*\.txt$, refusing any absolute path or "..".
# Nothing downloaded is executed or scanned for code. Refuses, contacting nothing, unless the sha matches this file and
# the output directory does not exist.
set -u
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$SELF" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != this file $HAVE" >&2; exit 3; }
[ ! -e "$OUT" ] || { echo "REFUSED: $OUT exists" >&2; exit 3; }
mkdir -p "$OUT" || exit 3
BASE=https://scisoft.fnal.gov/scisoft/packages/nuwro
LOG="$OUT/log.txt"
echo "utc $(date -u +%FT%TZ) script $HAVE" > "$LOG"
FAILS=0
for v in v17_01 v21_09_1; do
  D="$OUT/$v"; mkdir -p "$D/extract" || exit 3
  code=$(curl -sS --proto =https --max-time 60 --max-filesize 2000000 -o "$D/index.html" -w '%{http_code}' \
    "$BASE/$v/" 2> "$D/index.err") || code="curl-rc-$?"
  echo "$v index $code" >> "$LOG"
  [ "$code" = "200" ] || { FAILS=$((FAILS + 1)); continue; }
  names=$(grep -o 'href="[^"]*"' "$D/index.html" | sed 's/^href="//; s/"$//; s|.*/||' \
          | grep -E '^nuwro-[0-9.]+-[A-Za-z0-9]+-x86_64-.*\.tar\.bz2$' | sort -u)
  printf '%s\n' "$names" > "$D/candidates.txt"
  pick=$(printf '%s\n' "$names" | grep -m1 prof || true)
  [ -n "$pick" ] || pick=$(printf '%s\n' "$names" | head -n1)
  [ -n "$pick" ] || { echo "$v no tarball matched the rule" >> "$LOG"; FAILS=$((FAILS + 1)); continue; }
  echo "$v pick $pick" >> "$LOG"
  code=$(curl -sS --proto =https --max-time 1800 --max-filesize 1500000000 -o "$D/$pick" -w '%{http_code}' \
    "$BASE/$v/$pick" 2> "$D/download.err") || code="curl-rc-$?"
  echo "$v download $code bytes $(wc -c < "$D/$pick" 2>/dev/null | tr -d ' ')" >> "$LOG"
  [ "$code" = "200" ] || { FAILS=$((FAILS + 1)); continue; }
  shasum -a 256 "$D/$pick" | sed "s|  .*/|  |" > "$D/tarball.sha256"
  tar -tjf "$D/$pick" > "$D/members.txt" 2> "$D/members.err" || { echo "$v list failed" >> "$LOG"; FAILS=$((FAILS + 1)); continue; }
  grep -E '(^|/)params[^/]*\.txt$' "$D/members.txt" > "$D/selected.txt" || true
  if grep -qE '^/|(^|/)\.\.(/|$)' "$D/selected.txt"; then
    echo "$v REFUSED: a selected member has an absolute path or .." >> "$LOG"; FAILS=$((FAILS + 1)); continue
  fi
  n=$(grep -c '' "$D/selected.txt")
  if [ "$n" -gt 0 ]; then
    tar -xjf "$D/$pick" -C "$D/extract" --no-same-owner --no-same-permissions -T "$D/selected.txt" \
      2> "$D/extract.err" || { echo "$v extract failed" >> "$LOG"; FAILS=$((FAILS + 1)); continue; }
  fi
  echo "$v selected $n params file(s)" >> "$LOG"
  (cd "$D/extract" && find . -type f -exec shasum -a 256 {} + | sort -k2) > "$D/extract.sha256"
done
echo "utc-end $(date -u +%FT%TZ) fails $FAILS" >> "$LOG"
echo "NUWRO-SCISOFT-EXIT fails=$FAILS out=$OUT"
exit 0
