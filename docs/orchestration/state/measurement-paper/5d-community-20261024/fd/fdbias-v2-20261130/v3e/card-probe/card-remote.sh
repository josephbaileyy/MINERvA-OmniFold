# FDBIAS V3-early (Amendment V3E, bound c2d4e9b0), plan step 2: the G18_02b CARD PROBE, fed to
# `env -u FDBIAS_V3E_TEST_ROOT bash --norc --noprofile -s` on one Perlmutter login node by connect-card.sh.
# It reads CONFIGURATION ONLY:
#   - GENIE v3_00_04a's G18_02b tune cards (every XML file under config/G18_02b, which must contain G18_02b_00_000/),
#     copied whole into the SEALED dir;
#   - the names and sha256 of the published G1802b00000 spline files (hashed, never decoded or decompressed); their
#     sizes go only to the sealed sizes.txt (the director, 2026-12-02).
# G-V3E-2 (the seal): everything commands print goes to $OUT/raw.log, in the sealed path; a canary line proves it.
# The session sees only lines written by say(): step pass/fail, counts, sha256, and names (no sizes). Every name field
# passes sn() first: a name with any word token starting with a digit (0.99, 1e-38, x/1) is replaced by WITHHELD.
# A class line is printed only if its value is a strict class token AND passes sn(); otherwise NON-CLASS-VALUE with
# no value. No numeric parameter, spline value, cross section or rate is printed.
# G-V3E-3: the only write is $SEAL/card-probe-r2/ (mkdir, not -p: a second run is refused). The stopped run's
# $SEAL/card-probe/ is ABANDONED: this script never opens it.
# Test override: FDBIAS_V3E_TEST_ROOT replaces the /cvmfs and /pscratch roots (harness only; the connect unsets it).
set -u
set -o pipefail
export LC_ALL=C
umask 077
L=/cvmfs/larsoft.opensciencegrid.org/products
SEAL=/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201
if [ -n "${FDBIAS_V3E_TEST_ROOT:-}" ]; then L=$FDBIAS_V3E_TEST_ROOT/cvmfs/products; SEAL=$FDBIAS_V3E_TEST_ROOT/pscratch/fdbias-v3e-g1802b-20261201; fi
REL=v3_00_04a
TUNE=G18_02b
TUNEID=G18_02b_00_000
XSEC=G1802b00000-k250-e1000
OUT=$SEAL/card-probe-r2   # retry dir (the director, 2026-12-02); $SEAL/card-probe/ from the stopped run is ABANDONED, never opened
FLAVRE='^Linux64bit\+3\.10-2\.17-[a-z0-9]+-prof$'
CLSRE='^genie::[A-Za-z][A-Za-z0-9_]*(/[A-Za-z][A-Za-z0-9_-]*)?$'

exec 3>&1
say() { printf '%s\n' "$*" >&3; }
sn() {  # sn <name>: the name if it is safe for the session, else WITHHELD
  if [[ $1 =~ ^[A-Za-z0-9_@:./+-]+$ ]] && ! [[ $1 =~ (^|[^A-Za-z0-9_])[0-9] ]]; then printf '%s' "$1"; else printf 'WITHHELD'; fi
}
hsh() {  # hsh <file>: its sha256 if sha256sum printed exactly 64 hex digits, else nothing
  local h; h=$(timeout 600 sha256sum "$1" 2>/dev/null | cut -d' ' -f1) || return 1
  [[ $h =~ ^[0-9a-f]{64}$ ]] && printf '%s' "$h"
}
stop() { say "CARD-PROBE FAIL: $1"; say "utc-end $(date -u +%FT%TZ 2>/dev/null)"; exit 1; }

say "utc $(date -u +%FT%TZ 2>/dev/null)"
say "node $(sn "$(hostname 2>/dev/null)")"
# 0. the sealed dir: refuse a symlinked or foreign $SEAL; refuse an existing $OUT (single use). Every pscratch call
#    here runs under `timeout 120` (the director's hardening after the 2026-12-02 hang): rc 124 stops with a named reason.
pt() { timeout 120 "$@" 2>/dev/null; }
pt test -L "$SEAL"; r=$?
[ "$r" = 124 ] && stop "pscratch timeout at the sealed path check"
[ "$r" = 0 ] && stop "sealed path is a symlink"
pt test -e "$SEAL"; r=$?
[ "$r" = 124 ] && stop "pscratch timeout at the sealed path check"
if [ "$r" = 0 ]; then
  pt test -d "$SEAL"; r1=$?; pt test -O "$SEAL"; r2=$?
  { [ "$r1" = 124 ] || [ "$r2" = 124 ]; } && stop "pscratch timeout at the sealed path check"
  { [ "$r1" = 0 ] && [ "$r2" = 0 ]; } || stop "sealed path exists but is not my directory"
else
  pt mkdir "$SEAL"; r=$?
  [ "$r" = 124 ] && stop "pscratch timeout creating the sealed path"
  [ "$r" = 0 ] || stop "cannot create sealed path"
fi
pt test -e "$OUT"; r=$?
[ "$r" = 124 ] && stop "pscratch timeout at the card-probe dir check"
[ "$r" = 0 ] && stop "card-probe dir exists (single use)"
for d in "$OUT" "$OUT/cards"; do
  pt mkdir "$d"; r=$?
  [ "$r" = 124 ] && stop "pscratch timeout creating the card-probe dir"
  [ "$r" = 0 ] || stop "cannot create card-probe dir"
done
pt touch "$OUT/raw.log"; r=$?
[ "$r" = 124 ] && stop "pscratch timeout creating the sealed raw log"
[ "$r" = 0 ] || stop "cannot create the sealed raw log"
exec 1>>"$OUT/raw.log" 2>&1
echo "SEAL-CANARY stdout"; echo "SEAL-CANARY stderr" >&2
say "0 sealed dir created PASS"
command -v python3 >/dev/null || stop "python3 not found"

# 1. the release and its configuration dir(s): Linux 3.10-2.17 prof flavours only
G=$L/genie/$REL
[ -d "$G" ] || stop "no genie release dir"
FLAVS=$(ls -1 "$G" | grep -E "$FLAVRE")
n=$(printf '%s\n' "$FLAVS" | grep -c .)
say "1 genie $REL linux prof flavours: $n"
[ "$n" -ge 1 ] || stop "no Linux64bit+3.10-2.17 prof flavour"
for f in $FLAVS; do say "1 flavour $f"; done

# 2. the tune cards, per flavour: copied whole into the sealed dir; names and sha256 to the session, sizes to sizes.txt
first=""; differ=0
for f in $FLAVS; do
  C=$G/$f/GENIE-Generator/config
  [ -d "$C/$TUNE" ] || stop "no G18_02b config dir under a flavour"
  [ -d "$C/$TUNE/$TUNEID" ] || stop "no G18_02b_00_000 tune dir under a flavour"
  ( cd "$C/$TUNE" && find . -type f -name '*.xml' | sort ) > "$OUT/list.$f" || stop "cannot list the cards"
  m=$(grep -c . "$OUT/list.$f")
  say "2 $f $TUNE xml files: $m"
  [ "$m" -ge 1 ] && [ "$m" -le 20 ] || stop "xml file count outside 1 to 20"
  grep -q "^\./$TUNEID/" "$OUT/list.$f" || stop "no xml file under G18_02b_00_000"
  : > "$OUT/sums.$f"
  while read -r x; do
    x=${x#./}
    mkdir -p "$OUT/cards/$f/$(dirname "$x")" && cp "$C/$TUNE/$x" "$OUT/cards/$f/$x" || stop "card copy failed"
    s=$(hsh "$C/$TUNE/$x") || stop "card sha256 failed"
    [ -n "$s" ] || stop "card sha256 failed"
    [ "$s" = "$(hsh "$OUT/cards/$f/$x")" ] || stop "card copy differs from its source"
    z=$(wc -c < "$C/$TUNE/$x" | tr -d ' ')
    printf '%s  %s\n' "$s" "$x" >> "$OUT/sums.$f"
    printf '%s  %s  card %s/%s\n' "$z" "$s" "$f" "$x" >> "$OUT/sizes.txt"
    say "2 card $f $TUNE/$(sn "$x") sha256 $s"
  done < "$OUT/list.$f"
  if [ -z "$first" ]; then first=$f; elif ! cmp -s "$OUT/sums.$first" "$OUT/sums.$f"; then differ=1; say "2 CARD-DIFFER $f vs $first"; fi
done
[ "$differ" = 0 ] || stop "the flavours have different G18_02b cards"
say "2 cards PASS"

# 3. the model class names, from type="alg" parameters only (ElementTree drops XML comments and processing
#    instructions); first flavour's copies. Python writes only to sealed files; bash re-checks before say().
python3 -I - "$OUT/cards/$first" >"$OUT/classes.txt" 2>"$OUT/classes.err" <<'PY'
import os, sys
import xml.etree.ElementTree as ET
root = sys.argv[1]
for d, _, fs in sorted(os.walk(root)):
    for fn in sorted(fs):
        p = os.path.join(d, fn); rel = os.path.relpath(p, root)
        for e in ET.parse(p).iter():
            if e.get("type") != "alg":
                continue
            n = (e.get("name") or "").strip() or "-"
            v = " ".join((e.text or "").split()) or "-"
            print("%s\t%s\t%s" % (rel, n, v))
PY
[ $? = 0 ] || stop "class extraction failed (details in the sealed raw log)"
k=0
while IFS=$'\t' read -r b c d; do
  if [[ $d =~ $CLSRE ]] && [ "$(sn "$d")" = "$d" ] && [ "$(sn "$c")" = "$c" ]; then
    k=$((k+1)); say "3 CLASS $(sn "$b") $c $d"
  else
    say "3 NON-CLASS-VALUE $(sn "$b") $(sn "$c")"
  fi
done < "$OUT/classes.txt"
say "3 class parameters: $k"
[ "$k" -ge 1 ] || stop "no class parameter found"

# 4. the published splines: names and sha256 to the session, sizes to sizes.txt (never decompressed or parsed)
X=$L/genie_xsec/$REL/NULL/$XSEC
[ -d "$X" ] || stop "no genie_xsec spline dir"
( cd "$X" && find . -type f | sort ) > "$OUT/xsec.list" || stop "cannot list the spline dir"
m=$(grep -c . "$OUT/xsec.list")
say "4 genie_xsec $REL $XSEC files: $m"
[ "$m" -ge 1 ] && [ "$m" -le 50 ] || stop "spline file count outside 1 to 50"
while read -r x; do
  x=${x#./}
  s=$(hsh "$X/$x") || stop "spline sha256 failed"
  [ -n "$s" ] || stop "spline sha256 failed"
  z=$(wc -c < "$X/$x" | tr -d ' ')
  printf '%s  %s  xsec %s\n' "$z" "$s" "$x" >> "$OUT/sizes.txt"
  say "4 xsec $XSEC/$(sn "$x") sha256 $s"
done < "$OUT/xsec.list"
say "4 splines PASS"

# 5. the sealed dir's own sums (one file at a time, so odd names cannot split), then the outcome
( cd "$OUT" && find . -type f ! -name SHA256SUMS ! -name raw.log | sort ) > "$OUT/sealed.list" || stop "cannot list the sealed dir"
: > "$OUT/SHA256SUMS"
while read -r x; do
  s=$(hsh "$OUT/$x") || stop "sealed sha256 failed"
  [ -n "$s" ] || stop "sealed sha256 failed"
  printf '%s  %s\n' "$s" "$x" >> "$OUT/SHA256SUMS"
done < "$OUT/sealed.list"
say "5 sealed files: $(grep -c . "$OUT/SHA256SUMS")"
say "CARD-PROBE PASS"
say "utc-end $(date -u +%FT%TZ 2>/dev/null)"
