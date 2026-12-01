#!/bin/bash
# Harness for card-remote.sh (Amendment V3E plan step 2). Local only: nothing is contacted. Each case builds a fake
# CVMFS/pscratch tree under a temp root, runs the remote script with FDBIAS_V3E_TEST_ROOT, and checks an EXPECTED value.
# G-V3E-2 cases: every session line (stdout AND stderr) must match one of the allowed formats below, and planted
# numeric/physics sentinels must never reach the session while the sealed copies keep them.
# Usage: harness-card.sh [path to card-remote.sh]   Exit 0 only if every check passes.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
R=${1:-$HERE/card-remote.sh}
FAILS=0; CASES=0
ok()  { CASES=$((CASES+1)); echo "  ok   $1"; }
bad() { CASES=$((CASES+1)); FAILS=$((FAILS+1)); echo "  FAIL $1"; }
chk() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

STUB=$(mktemp -d); trap 'rm -rf "$STUB" "${T:-/nonexistent}"' EXIT
# GNU names the remote script uses, mapped onto macOS tools (Linux has them natively)
cat > "$STUB/sha256sum" <<'S'
#!/bin/bash
for f in "$@"; do shasum -a 256 "$f" || exit 1; done
S
cat > "$STUB/timeout" <<'S'
#!/bin/bash
shift; exec "$@"
S
chmod +x "$STUB/sha256sum" "$STUB/timeout"

SENT_NUM=0.98712345678
SENT_TXT=PHYS_SENTINEL_XSEC_TOTAL
SENT_CMT=genie::CommentedOutSentinelPXSec/Default
FL=Linux64bit+3.10-2.17-e17-prof

build() {  # build [variant]: a fresh fake tree in $T
  [ -n "${T:-}" ] && rm -rf "$T"
  T=$(mktemp -d); local P=$T/cvmfs/products C
  mkdir -p "$T/pscratch"
  C=$P/genie/v3_00_04a/$FL/GENIE-Generator/config/G18_02b
  mkdir -p "$C/G18_02b_00_000" "$P/genie/v3_00_04a/Linux64bit+2.6-2.12-e17-prof" "$P/genie/v3_00_04a/Darwin64bit+16-e17-prof"
  cat > "$C/ModelConfiguration.xml" <<X
<?xml version="1.0"?>
<alg_conf>
  <param_set name="Default">
    <!-- <param type="alg" name="XSecModel@genie::EventGenerator/QEL-CC">$SENT_CMT</param> -->
    <param type="alg" name="XSecModel@genie::EventGenerator/QEL-CC"> genie::LwlynSmithQELCCPXSec/Dipole </param>
    <param type="alg" name="XSecModel@genie::EventGenerator/MEC-CC"> genie::EmpiricalMECPXSec2015/Default </param>
    <param type="alg" name="HadronTransp-Model"> genie::HNIntranuke2018/Default </param>
    <param type="double" name="QEL-Ma"> $SENT_NUM </param>
  </param_set>
</alg_conf>
X
  cat > "$C/TuneGeneratorList.xml" <<X
<?xml version="1.0"?>
<alg_conf><param_set name="Default"><param type="int" name="NGenerators"> 7 </param></param_set></alg_conf>
X
  cat > "$C/G18_02b_00_000/CommonParam.xml" <<X
<?xml version="1.0"?>
<alg_conf><param_set name="Default"><param type="double" name="RES-Ma"> $SENT_NUM </param>
<param type="string" name="Note"> $SENT_TXT </param></param_set></alg_conf>
X
  local X=$P/genie_xsec/v3_00_04a/NULL/G1802b00000-k250-e1000
  mkdir -p "$X/data" "$X/ups"
  printf '<genie_xsec_spline_list><knot><E>1</E><xsec>%s %s</xsec></knot></genie_xsec_spline_list>\n' "$SENT_NUM" "$SENT_TXT" | gzip -c > "$X/data/gxspl-FNALsmall.xml.gz"
  echo "FILE = TABLE" > "$X/ups/genie_xsec.table"
  case "${1:-}" in
    nonclass)  sed -i '' "s|genie::HNIntranuke2018/Default|$SENT_NUM|" "$C/ModelConfiguration.xml" ;;
    noflav)    mv "$P/genie/v3_00_04a/$FL" "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-e17-debug" ;;
    notune)    rm -r "$C" ;;
    noxsec)    rm -r "$X" ;;
    twoflav)   cp -R "$P/genie/v3_00_04a/$FL" "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-c2-prof" ;;
    differ)    cp -R "$P/genie/v3_00_04a/$FL" "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-c2-prof"
               echo "<!-- x -->" >> "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-c2-prof/GENIE-Generator/config/G18_02b/TuneGeneratorList.xml" ;;
    badxml)    echo "<unclosed $SENT_TXT" > "$C/G18_02b_00_000/CommonParam.xml" ;;
    outexists) mkdir -p "$T/pscratch/fdbias-v3e-g1802b-20261201/card-probe" ;;
    sealsym)   mkdir "$T/elsewhere"; ln -s "$T/elsewhere" "$T/pscratch/fdbias-v3e-g1802b-20261201" ;;
    noclass)   sed -i '' 's|type="alg"|type="string"|' "$C/ModelConfiguration.xml" ;;
  esac
}
run() {  # run [PATH]: session stdout -> $T/s.out, stderr -> $T/s.err, rc -> $RC
  local p=${1:-$STUB:$PATH}
  touch "$T/.mark"; sleep 1
  PATH=$p FDBIAS_V3E_TEST_ROOT=$T bash -s < "$R" > "$T/s.out" 2> "$T/s.err"; RC=$?
  SEALD=$T/pscratch/fdbias-v3e-g1802b-20261201/card-probe
}
ALLOWED='^(utc [^ ]+|node [^ ]+|utc-end [^ ]+|0 sealed dir created PASS|1 genie v3_00_04a linux prof flavours: [0-9]+|1 flavour Linux64bit\+3\.10-2\.17-[a-z0-9]+-prof|2 [^ ]+ G18_02b xml files: [0-9]+|2 card [^ ]+ G18_02b/[^ ]+ size [0-9]+ sha256 [0-9a-f]{64}|2 CARD-DIFFER [^ ]+ vs [^ ]+|2 cards PASS|3 class parameters: [0-9]+|3 CLASS [^ ]+ [A-Za-z0-9_@:./+-]+ genie::[A-Za-z][A-Za-z0-9_]*(/[A-Za-z0-9_.+-]+)?|3 NON-CLASS-VALUE [^ ]+ [^ ]+|3 NON-NAME [^ ]+|4 genie_xsec v3_00_04a G1802b00000-k250-e1000 files: [0-9]+|4 xsec G1802b00000-k250-e1000/[^ ]+ size [0-9]+ sha256 [0-9a-f]{64}|4 splines PASS|5 sealed files: [0-9]+|CARD-PROBE PASS|CARD-PROBE FAIL: [A-Za-z0-9 _.:/+()-]+)$'
seal_checks() {  # seal_checks <case>: G-V3E-2 on whatever the session saw
  local c=$1
  chk "$c: stderr empty" '[ ! -s "$T/s.err" ]'
  chk "$c: every session line is an allowed format" '! grep -v -E "$ALLOWED" "$T/s.out" >/dev/null'
  chk "$c: numeric sentinel absent from session" '! grep -q -F "$SENT_NUM" "$T/s.out" "$T/s.err"'
  chk "$c: text sentinel absent from session" '! grep -q -F "$SENT_TXT" "$T/s.out" "$T/s.err"'
  chk "$c: commented-out class absent from session" '! grep -q -F "$SENT_CMT" "$T/s.out" "$T/s.err"'
  chk "$c: no float-like token in session outside utc lines" '! grep -v -E "^utc(-end)? " "$T/s.out" | sed "s/3\.10-2\.17//g" | grep -q -E "(^|[^0-9a-f])[0-9]+\.[0-9]{2,}"'
}

echo "== H1 PASS path"
build; run
chk "H1 rc 0" '[ "$RC" = 0 ]'
chk "H1 CARD-PROBE PASS" 'grep -qx "CARD-PROBE PASS" "$T/s.out"'
chk "H1 three CLASS lines, exact" '[ "$(grep -c "^3 CLASS " "$T/s.out")" = 3 ]'
chk "H1 transport class printed" 'grep -qx "3 CLASS ModelConfiguration.xml HadronTransp-Model genie::HNIntranuke2018/Default" "$T/s.out"'
chk "H1 no NON-CLASS-VALUE line" '! grep -q "^3 NON-CLASS-VALUE" "$T/s.out"'
chk "H1 three cards with sha" '[ "$(grep -c "^2 card " "$T/s.out")" = 3 ]'
chk "H1 card sha equals the file" 'grep -q "^2 card $FL G18_02b/ModelConfiguration.xml size [0-9]* sha256 $(shasum -a 256 "$T/cvmfs/products/genie/v3_00_04a/$FL/GENIE-Generator/config/G18_02b/ModelConfiguration.xml" | cut -d" " -f1)\$" "$T/s.out"'
chk "H1 two xsec files with sha" '[ "$(grep -c "^4 xsec " "$T/s.out")" = 2 ]'
chk "H1 only 3.10-2.17 prof flavour taken" 'grep -qx "1 genie v3_00_04a linux prof flavours: 1" "$T/s.out"'
chk "H1 sealed copy keeps the numeric sentinel" 'grep -q -F "$SENT_NUM" "$SEALD/cards/$FL/ModelConfiguration.xml"'
chk "H1 sealed copy keeps the text sentinel" 'grep -q -F "$SENT_TXT" "$SEALD/cards/$FL/G18_02b_00_000/CommonParam.xml"'
chk "H1 sealed SHA256SUMS lists the cards" 'grep -q "cards/$FL/ModelConfiguration.xml" "$SEALD/SHA256SUMS"'
chk "H1 spline not copied into the sealed dir" '! find "$SEALD" -name "*.gz" | grep -q .'
chk "H1 writes only under the sealed path" '[ "$(cd "$T" && find . -newer .mark -type f ! -path "./pscratch/fdbias-v3e-g1802b-20261201/*" ! -name "s.out" ! -name "s.err" | grep -c .)" = 0 ]'
seal_checks H1

echo "== H2 an alg parameter with a numeric value"
build nonclass; run
chk "H2 NON-CLASS-VALUE reported without the value" 'grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml HadronTransp-Model" "$T/s.out"'
chk "H2 still PASS (two classes)" 'grep -qx "CARD-PROBE PASS" "$T/s.out" && [ "$(grep -c "^3 CLASS " "$T/s.out")" = 2 ]'
seal_checks H2

declare_reason() { case $1 in
  noflav) echo "no Linux64bit+3.10-2.17 prof flavour" ;;
  notune) echo "no G18_02b under $FL/GENIE-Generator/config" ;;
  noxsec) echo "no genie_xsec v3_00_04a/NULL/G1802b00000-k250-e1000" ;;
  differ) echo "the flavours have different G18_02b cards" ;;
  badxml) echo "class extraction failed (details in the sealed raw log)" ;;
  noclass) echo "no class parameter found" ;;
esac; }
for v in noflav notune noxsec differ badxml noclass; do
  echo "== H3 fail-closed: $v"
  build $v; run
  chk "H3 $v rc 1" '[ "$RC" = 1 ]'
  chk "H3 $v exact reason" 'grep -qxF "CARD-PROBE FAIL: $(declare_reason $v)" "$T/s.out"'
  chk "H3 $v CARD-PROBE FAIL, no PASS" 'grep -q "^CARD-PROBE FAIL: " "$T/s.out" && ! grep -qx "CARD-PROBE PASS" "$T/s.out"'
  seal_checks "H3 $v"
  [ "$v" = differ ] && chk "H3 differ names the differing flavour" 'grep -q "^2 CARD-DIFFER Linux64bit+3.10-2.17-" "$T/s.out"'
done

echo "== H4 two identical prof flavours"
build twoflav; run
chk "H4 PASS with 2 flavours" 'grep -qx "CARD-PROBE PASS" "$T/s.out" && grep -qx "1 genie v3_00_04a linux prof flavours: 2" "$T/s.out"'
seal_checks H4

echo "== H5 single use and the sealed path"
build outexists; run
chk "H5 existing card-probe dir refused" '[ "$RC" = 1 ] && grep -qx "CARD-PROBE FAIL: card-probe dir exists (single use)" "$T/s.out"'
chk "H5 nothing written into the existing dir" '[ -z "$(ls -A "$SEALD")" ]'
seal_checks H5
build sealsym; run
chk "H5 symlinked sealed path refused" '[ "$RC" = 1 ] && grep -qx "CARD-PROBE FAIL: sealed path is a symlink" "$T/s.out"'
chk "H5 nothing written through the symlink" '[ -z "$(ls -A "$T/elsewhere")" ]'
seal_checks H5s

echo "== H6 no python3"
build; mkdir "$T/nopy"; for b in bash ls grep find sort cut tr wc cp cmp mkdir date hostname dirname printf cat xargs gzip shasum env; do w=$(command -v $b) && ln -s "$w" "$T/nopy/$b"; done
ln -s "$STUB/sha256sum" "$T/nopy/sha256sum"; ln -s "$STUB/timeout" "$T/nopy/timeout"
PATH=$T/nopy FDBIAS_V3E_TEST_ROOT=$T "$T/nopy/bash" -s < "$R" > "$T/s.out" 2> "$T/s.err"; RC=$?
chk "H6 rc 1, python3 not found" '[ "$RC" = 1 ] && grep -qx "CARD-PROBE FAIL: python3 not found" "$T/s.out"'
seal_checks H6

echo "HARNESS cases $CASES fails $FAILS"
[ "$FAILS" = 0 ]
