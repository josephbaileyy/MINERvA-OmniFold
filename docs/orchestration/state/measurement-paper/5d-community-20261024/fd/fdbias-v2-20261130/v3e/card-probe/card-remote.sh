# FDBIAS V3-early (Amendment V3E, bound c2d4e9b0), plan step 2: the G18_02b CARD PROBE, fed to `bash -s` on one
# Perlmutter login node by connect-card.sh. It reads CONFIGURATION ONLY:
#   - GENIE v3_00_04a's G18_02b tune cards (ModelConfiguration, TuneGeneratorList, CommonParam and any other XML in
#     config/G18_02b, at most 2 levels deep), copied whole into the SEALED dir;
#   - the names, sizes and sha256 of the published G1802b00000 spline files (hashed, never decoded or decompressed).
# G-V3E-2 (the seal): everything the commands print goes to $OUT/raw.log, in the sealed path. The session sees only
# lines written by say(): step pass/fail, names, counts, sizes, sha256, and the model CLASS names from type="alg"
# parameters (XML comments dropped by the parser). No numeric parameter, spline value, cross section or rate is
# printed. A value that is not a class token is reported as NON-CLASS-VALUE without the value.
# G-V3E-3: the only write is $SEAL/card-probe/ (mkdir, not -p: a second run is refused).
# Test override: FDBIAS_V3E_TEST_ROOT replaces /cvmfs/larsoft... and /pscratch/... roots (harness only).
set -u
export LC_ALL=C
umask 077
L=/cvmfs/larsoft.opensciencegrid.org/products
SEAL=/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201
if [ -n "${FDBIAS_V3E_TEST_ROOT:-}" ]; then L=$FDBIAS_V3E_TEST_ROOT/cvmfs/products; SEAL=$FDBIAS_V3E_TEST_ROOT/pscratch/fdbias-v3e-g1802b-20261201; fi
REL=v3_00_04a
TUNE=G18_02b
XSEC=G1802b00000-k250-e1000
OUT=$SEAL/card-probe

say() { printf '%s\n' "$*" >&3; }
exec 3>&1
stop() { say "CARD-PROBE FAIL: $1"; say "utc-end $(date -u +%FT%TZ)"; exit 1; }

say "utc $(date -u +%FT%TZ)"
say "node $(hostname)"
# 0. the sealed dir: refuse a symlinked or foreign $SEAL; refuse an existing $OUT (single use)
[ ! -L "$SEAL" ] || stop "sealed path is a symlink"
if [ -e "$SEAL" ]; then [ -d "$SEAL" ] && [ -O "$SEAL" ] || stop "sealed path exists but is not my directory"; else mkdir "$SEAL" 2>/dev/null || stop "cannot create sealed path"; fi
[ ! -e "$OUT" ] || stop "card-probe dir exists (single use)"
mkdir "$OUT" 2>/dev/null && mkdir "$OUT/cards" 2>/dev/null || stop "cannot create card-probe dir"
exec 1>>"$OUT/raw.log" 2>&1
say "0 sealed dir created PASS"
command -v python3 >/dev/null || stop "python3 not found"

# 1. the release and its configuration dir(s): Linux 3.10-2.17 prof flavours only
G=$L/genie/$REL
[ -d "$G" ] || stop "no genie $REL"
FLAVS=$(ls -1 "$G" | grep -E '^Linux64bit\+3\.10-2\.17-[a-z0-9]+-prof$')
n=$(printf '%s\n' "$FLAVS" | grep -c .)
say "1 genie $REL linux prof flavours: $n"
[ "$n" -ge 1 ] || stop "no Linux64bit+3.10-2.17 prof flavour"
for f in $FLAVS; do say "1 flavour $f"; done

# 2. the tune cards, per flavour: copied whole into the sealed dir; names, sizes, sha256 to the session
first=""; differ=0
for f in $FLAVS; do
  C=$G/$f/GENIE-Generator/config
  [ -d "$C/$TUNE" ] || stop "no $TUNE under $f/GENIE-Generator/config"
  ( cd "$C/$TUNE" && find . -maxdepth 2 -type f -name '*.xml' | sort ) > "$OUT/list.$f"
  m=$(grep -c . "$OUT/list.$f")
  say "2 $f $TUNE xml files: $m"
  [ "$m" -ge 1 ] && [ "$m" -le 20 ] || stop "$f: $m xml files (expected 1-20)"
  : > "$OUT/sums.$f"
  while read -r x; do
    x=${x#./}
    mkdir -p "$OUT/cards/$f/$(dirname "$x")" && cp "$C/$TUNE/$x" "$OUT/cards/$f/$x" || stop "copy $f/$x"
    s=$(sha256sum "$C/$TUNE/$x" | cut -d' ' -f1); z=$(wc -c < "$C/$TUNE/$x" | tr -d ' ')
    [ "$s" = "$(sha256sum "$OUT/cards/$f/$x" | cut -d' ' -f1)" ] || stop "copy of $f/$x differs"
    printf '%s  %s\n' "$s" "$x" >> "$OUT/sums.$f"
    say "2 card $f $TUNE/$x size $z sha256 $s"
  done < "$OUT/list.$f"
  if [ -z "$first" ]; then first=$f; elif ! cmp -s "$OUT/sums.$first" "$OUT/sums.$f"; then differ=1; say "2 CARD-DIFFER $f vs $first"; fi
done
[ "$differ" = 0 ] || stop "the flavours have different $TUNE cards"
say "2 cards PASS"

# 3. the model class names, from type="alg" parameters only (ElementTree drops XML comments); first flavour's copies
python3 -I - "$OUT/cards/$first" >"$OUT/classes.txt" 2>"$OUT/classes.err" <<'PY'
import os, re, sys
import xml.etree.ElementTree as ET
root = sys.argv[1]
CLS = re.compile(r"^genie::[A-Za-z][A-Za-z0-9_]*(/[A-Za-z0-9_.+-]+)?$")
NAME = re.compile(r"^[A-Za-z0-9_@:./+-]+$")
for d, _, fs in sorted(os.walk(root)):
    for fn in sorted(fs):
        p = os.path.join(d, fn); rel = os.path.relpath(p, root)
        for e in ET.parse(p).iter():
            if e.get("type") != "alg":
                continue
            n = e.get("name") or ""
            v = (e.text or "").strip()
            if not NAME.match(n):
                print("NON-NAME %s" % rel)
            elif CLS.match(v):
                print("CLASS %s %s %s" % (rel, n, v))
            else:
                print("NON-CLASS-VALUE %s %s" % (rel, n))
PY
[ $? = 0 ] || stop "class extraction failed (details in the sealed raw log)"
k=$(grep -c '^CLASS ' "$OUT/classes.txt")
say "3 class parameters: $k"
while read -r a b c d; do
  case "$a" in
    CLASS) say "3 CLASS $b $c $d" ;;
    NON-CLASS-VALUE) say "3 NON-CLASS-VALUE $b $c" ;;
    *) say "3 NON-NAME $b" ;;
  esac
done < "$OUT/classes.txt"
[ "$k" -ge 1 ] || stop "no class parameter found"

# 4. the published splines: names, sizes and sha256 only (never decompressed or parsed)
X=$L/genie_xsec/$REL/NULL/$XSEC
[ -d "$X" ] || stop "no genie_xsec $REL/NULL/$XSEC"
( cd "$X" && find . -type f | sort ) > "$OUT/xsec.list"
m=$(grep -c . "$OUT/xsec.list")
say "4 genie_xsec $REL $XSEC files: $m"
[ "$m" -ge 1 ] && [ "$m" -le 50 ] || stop "$m spline-product files (expected 1-50)"
while read -r x; do
  x=${x#./}
  s=$(timeout 600 sha256sum "$X/$x" | cut -d' ' -f1); z=$(wc -c < "$X/$x" | tr -d ' ')
  [ -n "$s" ] || stop "sha256 of $x failed"
  say "4 xsec $XSEC/$x size $z sha256 $s"
done < "$OUT/xsec.list"
say "4 splines PASS"

# 5. the sealed dir's own sums, then the outcome
( cd "$OUT" && find . -type f ! -name SHA256SUMS ! -name raw.log | sort | xargs sha256sum > SHA256SUMS )
say "5 sealed files: $(grep -c . "$OUT/SHA256SUMS")"
say "CARD-PROBE PASS"
say "utc-end $(date -u +%FT%TZ)"
