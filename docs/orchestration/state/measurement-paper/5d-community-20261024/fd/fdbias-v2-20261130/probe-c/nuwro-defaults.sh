#!/bin/bash
# FDBIAS probe-c, NuWro compiled defaults: the build's run card (3d-unfolding/genie/run_nuwro.sh) sets only the beam,
# the C12 target and the channel switches, so every model choice is NuWro's compiled default (src/params.h), which the
# shipped data/params.txt template need not equal. This re-downloads the SAME two tarballs run 1 recorded, refuses
# each unless its sha256 is run 1's, and extracts exactly three named text members per version:
# src/params.h, src/params_all.h, src/params.xml. Nothing is executed. The tarballs stay in the output dir (outside the
# repository) for deletion by hand once recorded.
# Usage: nuwro-defaults.sh <sha256 of this file named in the director's GO> <new output dir>
set -u
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$SELF" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != this file $HAVE" >&2; exit 3; }
[ ! -e "$OUT" ] || { echo "REFUSED: $OUT exists" >&2; exit 3; }
mkdir -p "$OUT" || exit 3
BASE=https://scisoft.fnal.gov/scisoft/packages/nuwro
# version | tarball (run 1's pick) | its sha256 (run 1's tarball.sha256) | the source directory inside it
PINS='v17_01|nuwro-17.01-slf6-x86_64-e10-prof.tar.bz2|9e56611524b6e4a253b32ce5e0b4e870fb82ea24d27564b9d9ad375f6e166eb8|nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/nuwro/src
v21_09_1|nuwro-21.09.1-sl7-x86_64-e20-prof.tar.bz2|bbbd4403a0d06d2239e508662ec3b0f9efc9bd75e1eabf0397004ed9ceee67f7|nuwro/v21_09_1/Linux64bit+3.10-2.17-e20-prof/nuwro-nuwro_21.09.1/src'
LOG="$OUT/log.txt"; echo "utc $(date -u +%FT%TZ) script $HAVE" > "$LOG"
FAILS=0
while IFS='|' read -r v tb pin src; do
  [ -n "$v" ] || continue
  D="$OUT/$v"; mkdir -p "$D/extract" || exit 3
  code=$(curl -sS --proto =https --max-time 1800 --max-filesize 1500000000 -o "$D/$tb" -w '%{http_code}' \
    "$BASE/$v/$tb" 2> "$D/download.err") || code="curl-rc-$?"
  got=$(shasum -a 256 "$D/$tb" 2>/dev/null | cut -d' ' -f1)
  echo "$v download $code sha256 $got" >> "$LOG"
  if [ "$code" != "200" ] || [ "$got" != "$pin" ]; then
    echo "$v REFUSED: not run 1's tarball (pin $pin)" >> "$LOG"; FAILS=$((FAILS + 1)); continue
  fi
  printf '%s\n' "$src/params.h" "$src/params_all.h" "$src/params.xml" > "$D/selected.txt"
  tar -xjf "$D/$tb" -C "$D/extract" --no-same-owner --no-same-permissions -T "$D/selected.txt" 2> "$D/extract.err" \
    || { echo "$v extract failed" >> "$LOG"; FAILS=$((FAILS + 1)); continue; }
  (cd "$D/extract" && find . -type f -exec shasum -a 256 {} + | sort -k2) > "$D/extract.sha256"
  echo "$v extracted $(grep -c '' "$D/extract.sha256") file(s)" >> "$LOG"
done <<< "$PINS"
echo "utc-end $(date -u +%FT%TZ) fails $FAILS" >> "$LOG"
echo "NUWRO-DEFAULTS-EXIT fails=$FAILS out=$OUT"
exit 0
