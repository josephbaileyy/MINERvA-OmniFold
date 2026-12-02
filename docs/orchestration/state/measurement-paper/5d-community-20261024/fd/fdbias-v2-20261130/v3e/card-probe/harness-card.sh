#!/bin/bash
# Harness for card-remote.sh and connect-card.sh (Amendment V3E plan step 2). Local only: nothing is contacted (ssh is
# a stub). Each case builds a fake CVMFS/pscratch tree under a temp root, runs the remote script with
# FDBIAS_V3E_TEST_ROOT, and checks an EXPECTED value.
# G-V3E-2 cases, on EVERY run: stderr is empty; every session line matches one allowed format, in which every name
# field is made of tokens that start with a letter or underscore (so no 0.99, 1e-38 or x/1 can pass as a name); and
# no planted numeric/physics sentinel (plain, exponent, CDATA, entity, processing instruction, commented-out class,
# numeric file names) reaches the session. The sealed copies keep them (H1).
# Usage: harness-card.sh [path to card-remote.sh]   Exit 0 only if every check passes.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
R=${1:-$HERE/card-remote.sh}
FAILS=0; CASES=0
ok()  { CASES=$((CASES+1)); echo "  ok   $1"; }
bad() { CASES=$((CASES+1)); FAILS=$((FAILS+1)); echo "  FAIL $1"; }
chk() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

STUB=$(mktemp -d); T=""; trap 'rm -rf "$STUB" ${T:+"$T"}' EXIT
# GNU names the remote script uses, mapped onto macOS tools (Linux has them natively)
cat > "$STUB/sha256sum" <<'S'
#!/bin/bash
[ $# -ge 1 ] || exit 2
for f in "$@"; do shasum -a 256 "$f" || exit 1; done
S
cat > "$STUB/timeout" <<'S'
#!/bin/bash
# simulate a hang: when HANG_ON equals the whole command, behave as coreutils timeout does on expiry (rc 124)
shift
[ -n "${HANG_ON:-}" ] && [ "$*" = "$HANG_ON" ] && exit 124
exec "$@"
S
mkdir "$STUB/emptysha"; printf '#!/bin/bash\nexit 0\n' > "$STUB/emptysha/sha256sum"
chmod +x "$STUB/sha256sum" "$STUB/timeout" "$STUB/emptysha/sha256sum"

SENT_NUM=0.98712345678
SENT_TXT=PHYS_SENTINEL_XSEC_TOTAL
SENT_CMT=genie::CommentedOutSentinelPXSec/Default
SENT_EXP=1.5e-38
SENT_CD=0.4242
SENT_ENT=2.5e-3
SENT_PI=3.14159
SENT_FN=7.77
FL=Linux64bit+3.10-2.17-e17-prof

build() {  # build [variant]: a fresh fake tree in $T
  [ -n "$T" ] && rm -rf "$T"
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
  local M=$C/ModelConfiguration.xml
  case "${1:-}" in
    nonclass)  sed -i '' "s|genie::HNIntranuke2018/Default|$SENT_NUM|" "$M" ;;
    numcfg)    sed -i '' "s|genie::HNIntranuke2018/Default|genie::HNIntranuke2018/$SENT_EXP|" "$M"
               sed -i '' "s|genie::EmpiricalMECPXSec2015/Default|genie::EmpiricalMECPXSec2015/e-38|" "$M"
               sed -i '' "s|genie::LwlynSmithQELCCPXSec/Dipole|genie::LwlynSmithQELCCPXSec/1|" "$M" ;;
    numname)   sed -i '' "s|name=\"HadronTransp-Model\"|name=\"$SENT_NUM\"|" "$M" ;;
    textval)   sed -i '' "s|genie::HNIntranuke2018/Default|NotAClassToken|" "$M" ;;
    smuggle)   cat > "$M" <<X
<?xml version="1.0"?>
<!DOCTYPE alg_conf [ <!ENTITY num "$SENT_ENT"> ]>
<alg_conf><param_set name="Default">
  <?sentinel $SENT_PI?>
  <param type="alg" name="XSecModel@genie::EventGenerator/QEL-CC"> genie::LwlynSmithQELCCPXSec/Dipole </param>
  <param type="alg" name="CdataParam"><![CDATA[ $SENT_CD ]]></param>
  <param type="alg" name="EntityParam">&num;</param>
</param_set></alg_conf>
X
               ;;
    deep)      mkdir -p "$C/G18_02b_00_000/a/b" && cp "$C/TuneGeneratorList.xml" "$C/G18_02b_00_000/a/b/Deep.xml" ;;
    notuneid)  rm -r "$C/G18_02b_00_000" ;;
    emptytuneid) rm "$C/G18_02b_00_000/CommonParam.xml" ;;
    numfiles)  cp "$C/TuneGeneratorList.xml" "$C/G18_02b_00_000/Extra-$SENT_FN.xml"
               echo x > "$X/data/gxspl-$SENT_FN.xml" ;;
    noflav)    mv "$P/genie/v3_00_04a/$FL" "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-e17-debug" ;;
    notune)    rm -r "$C" ;;
    noxsec)    rm -r "$X" ;;
    twoflav)   cp -R "$P/genie/v3_00_04a/$FL" "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-c2-prof" ;;
    differ)    cp -R "$P/genie/v3_00_04a/$FL" "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-c2-prof"
               echo "<!-- x -->" >> "$P/genie/v3_00_04a/Linux64bit+3.10-2.17-c2-prof/GENIE-Generator/config/G18_02b/TuneGeneratorList.xml" ;;
    badxml)    echo "<unclosed $SENT_TXT" > "$C/G18_02b_00_000/CommonParam.xml" ;;
    outexists) mkdir -p "$T/pscratch/fdbias-v3e-g1802b-20261201/card-probe-r2" ;;
    abandoned) mkdir -p "$T/pscratch/fdbias-v3e-g1802b-20261201/card-probe" && echo "$SENT_NUM" > "$T/pscratch/fdbias-v3e-g1802b-20261201/card-probe/raw.log" ;;
    sealsym)   mkdir "$T/elsewhere"; ln -s "$T/elsewhere" "$T/pscratch/fdbias-v3e-g1802b-20261201" ;;
    noclass)   sed -i '' 's|type="alg"|type="string"|' "$M" ;;
  esac
}
run() {  # run [PATH prefix]: session stdout -> $T/s.out, stderr -> $T/s.err, rc -> $RC
  local p=${1:-$STUB}
  touch "$T/.mark"; sleep 1
  PATH=$p:$STUB:$PATH FDBIAS_V3E_TEST_ROOT=$T bash --norc --noprofile -s < "$R" > "$T/s.out" 2> "$T/s.err"; RC=$?
  SEALD=$T/pscratch/fdbias-v3e-g1802b-20261201/card-probe-r2
}
TOK='[A-Za-z_][A-Za-z0-9_]*'; SEP='[@:./+-]+'; NM="(WITHHELD|-|$TOK($SEP$TOK)*)"
CLV="genie::$TOK(/$TOK(-$TOK)*)?"
FLV='Linux64bit\+3\.10-2\.17-[a-z0-9]+-prof'; HEX='[0-9a-f]{64}'
REASONS='pscratch timeout at the sealed path check|pscratch timeout creating the sealed path|pscratch timeout at the card-probe dir check|pscratch timeout creating the card-probe dir|pscratch timeout creating the sealed raw log|sealed path is a symlink|sealed path exists but is not my directory|cannot create sealed path|card-probe dir exists \(single use\)|cannot create card-probe dir|cannot create the sealed raw log|python3 not found|no genie release dir|no Linux64bit\+3\.10-2\.17 prof flavour|no G18_02b config dir under a flavour|no G18_02b_00_000 tune dir under a flavour|cannot list the cards|xml file count outside 1 to 20|no xml file under G18_02b_00_000|card copy failed|card sha256 failed|card copy differs from its source|the flavours have different G18_02b cards|class extraction failed \(details in the sealed raw log\)|no class parameter found|no genie_xsec spline dir|cannot list the spline dir|spline file count outside 1 to 50|spline sha256 failed|cannot list the sealed dir|sealed sha256 failed'
ALLOWED="^(utc [0-9TZ:-]*|node $NM|utc-end [0-9TZ:-]*|0 sealed dir created PASS|1 genie v3_00_04a linux prof flavours: [0-9]+|1 flavour $FLV|2 $FLV G18_02b xml files: [0-9]+|2 card $FLV G18_02b/$NM sha256 $HEX|2 CARD-DIFFER $FLV vs $FLV|2 cards PASS|3 CLASS $NM $NM $CLV|3 NON-CLASS-VALUE $NM $NM|3 class parameters: [0-9]+|4 genie_xsec v3_00_04a G1802b00000-k250-e1000 files: [0-9]+|4 xsec G1802b00000-k250-e1000/$NM sha256 $HEX|4 splines PASS|5 sealed files: [0-9]+|CARD-PROBE PASS|CARD-PROBE FAIL: ($REASONS))\$"
seal_checks() {  # seal_checks <case>: G-V3E-2 on whatever the session saw
  local c=$1 s
  chk "$c: stderr empty" '[ ! -s "$T/s.err" ]'
  chk "$c: every session line is an allowed format" '! grep -v -E "$ALLOWED" "$T/s.out" >/dev/null'
  for s in "$SENT_NUM" "$SENT_TXT" "$SENT_CMT" "$SENT_EXP" "$SENT_CD" "$SENT_ENT" "$SENT_PI" "$SENT_FN" SEAL-CANARY; do
    grep -q -F -- "$s" "$T/s.out" "$T/s.err" && { bad "$c: sentinel $s reached the session"; return; }
  done
  ok "$c: no sentinel reached the session"
}
reason() { grep -qxF "CARD-PROBE FAIL: $1" "$T/s.out"; }

echo "== H1 PASS path"
build; run
chk "H1 rc 0" '[ "$RC" = 0 ]'
chk "H1 CARD-PROBE PASS" 'grep -qx "CARD-PROBE PASS" "$T/s.out"'
chk "H1 QEL class printed" 'grep -qx "3 CLASS ModelConfiguration.xml XSecModel@genie::EventGenerator/QEL-CC genie::LwlynSmithQELCCPXSec/Dipole" "$T/s.out"'
chk "H1 MEC class printed" 'grep -qx "3 CLASS ModelConfiguration.xml XSecModel@genie::EventGenerator/MEC-CC genie::EmpiricalMECPXSec2015/Default" "$T/s.out"'
chk "H1 transport class printed" 'grep -qx "3 CLASS ModelConfiguration.xml HadronTransp-Model genie::HNIntranuke2018/Default" "$T/s.out"'
chk "H1 class count line is 3" 'grep -qx "3 class parameters: 3" "$T/s.out"'
chk "H1 no NON-CLASS-VALUE line" '! grep -q "^3 NON-CLASS-VALUE" "$T/s.out"'
chk "H1 three cards with sha" '[ "$(grep -c "^2 card " "$T/s.out")" = 3 ]'
chk "H1 card sha equals the file" 'grep -q "^2 card $FL G18_02b/ModelConfiguration.xml sha256 $(shasum -a 256 "$T/cvmfs/products/genie/v3_00_04a/$FL/GENIE-Generator/config/G18_02b/ModelConfiguration.xml" | cut -d" " -f1)\$" "$T/s.out"'
chk "H1 two xsec files with sha" '[ "$(grep -c "^4 xsec " "$T/s.out")" = 2 ]'
chk "H1 xsec sha equals the file" 'grep -q "^4 xsec G1802b00000-k250-e1000/data/gxspl-FNALsmall.xml.gz sha256 $(shasum -a 256 "$T/cvmfs/products/genie_xsec/v3_00_04a/NULL/G1802b00000-k250-e1000/data/gxspl-FNALsmall.xml.gz" | cut -d" " -f1)\$" "$T/s.out"'
chk "H1 only 3.10-2.17 prof flavour taken" 'grep -qx "1 genie v3_00_04a linux prof flavours: 1" "$T/s.out"'
chk "H1 sealed copy keeps the numeric sentinel" 'grep -q -F "$SENT_NUM" "$SEALD/cards/$FL/ModelConfiguration.xml"'
chk "H1 sealed copy keeps the text sentinel" 'grep -q -F "$SENT_TXT" "$SEALD/cards/$FL/G18_02b_00_000/CommonParam.xml"'
chk "H1 sealed raw log holds both canary lines" 'grep -qx "SEAL-CANARY stdout" "$SEALD/raw.log" && grep -qx "SEAL-CANARY stderr" "$SEALD/raw.log"'
chk "H1 sealed SHA256SUMS lists the cards and verifies" 'grep -q "cards/$FL/ModelConfiguration.xml" "$SEALD/SHA256SUMS" && (cd "$SEALD" && shasum -a 256 -c SHA256SUMS >/dev/null)'
chk "H1 no size reaches the session" '! grep -q -w "size" "$T/s.out"'
chk "H1 sizes are in the sealed sizes.txt (3 cards, 2 spline files, each matching wc -c)" '[ "$(grep -c "  card " "$SEALD/sizes.txt")" = 3 ] && [ "$(grep -c "  xsec " "$SEALD/sizes.txt")" = 2 ] && grep -q "^$(wc -c < "$T/cvmfs/products/genie_xsec/v3_00_04a/NULL/G1802b00000-k250-e1000/data/gxspl-FNALsmall.xml.gz" | tr -d " ")  [0-9a-f]\{64\}  xsec data/gxspl-FNALsmall.xml.gz\$" "$SEALD/sizes.txt"'
chk "H1 spline not copied into the sealed dir" '! find "$SEALD" -name "*.gz" | grep -q .'
chk "H1 writes only under the sealed path" '[ "$(cd "$T" && find . -newer .mark -type f ! -path "./pscratch/fdbias-v3e-g1802b-20261201/*" ! -name "s.out" ! -name "s.err" | grep -c .)" = 0 ]'
seal_checks H1

echo "== H2 alg values that are not class tokens"
build nonclass; run
chk "H2 numeric value: NON-CLASS-VALUE without the value" 'grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml HadronTransp-Model" "$T/s.out" && grep -qx "CARD-PROBE PASS" "$T/s.out"'
seal_checks H2
build numcfg; run
chk "H2 genie::X/1.5e-38, genie::X/e-38 and genie::X/1 are not printed as classes" 'grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml HadronTransp-Model" "$T/s.out" && grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml XSecModel@genie::EventGenerator/MEC-CC" "$T/s.out" && grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml XSecModel@genie::EventGenerator/QEL-CC" "$T/s.out" && grep -qx "3 class parameters: 0" "$T/s.out" && reason "no class parameter found"'
seal_checks H2n
build numname; run
chk "H2 a numeric parameter name is WITHHELD" 'grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml WITHHELD" "$T/s.out"'
seal_checks H2m
build textval; run
chk "H2 a non-genie text value is not a class" 'grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml HadronTransp-Model" "$T/s.out" && grep -qx "3 class parameters: 2" "$T/s.out"'
seal_checks H2t
build smuggle; run
chk "H2 CDATA and entity values are not classes; PASS on the one real class" 'grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml CdataParam" "$T/s.out" && grep -qx "3 NON-CLASS-VALUE ModelConfiguration.xml EntityParam" "$T/s.out" && grep -qx "3 class parameters: 1" "$T/s.out"'
seal_checks H2s

echo "== H7 layout"
build deep; run
chk "H7 an XML file 3 levels down is counted and copied" 'grep -qx "2 $FL G18_02b xml files: 4" "$T/s.out" && [ -f "$SEALD/cards/$FL/G18_02b_00_000/a/b/Deep.xml" ]'
seal_checks H7
build numfiles; run
chk "H7 numeric card and spline file names are WITHHELD" 'grep -q "^2 card $FL G18_02b/WITHHELD sha256 " "$T/s.out" && grep -q "^4 xsec G1802b00000-k250-e1000/WITHHELD sha256 " "$T/s.out" && grep -qx "CARD-PROBE PASS" "$T/s.out"'
seal_checks H7f

for v in noflav notune notuneid emptytuneid noxsec differ badxml noclass; do
  echo "== H3 fail-closed: $v"
  build $v; run
  case $v in
    noflav) want="no Linux64bit+3.10-2.17 prof flavour" ;;
    notune) want="no G18_02b config dir under a flavour" ;;
    notuneid) want="no G18_02b_00_000 tune dir under a flavour" ;;
    emptytuneid) want="no xml file under G18_02b_00_000" ;;
    noxsec) want="no genie_xsec spline dir" ;;
    differ) want="the flavours have different G18_02b cards" ;;
    badxml) want="class extraction failed (details in the sealed raw log)" ;;
    noclass) want="no class parameter found" ;;
  esac
  chk "H3 $v rc 1" '[ "$RC" = 1 ]'
  chk "H3 $v exact reason" 'reason "$want" && ! grep -qx "CARD-PROBE PASS" "$T/s.out"'
  [ "$v" = differ ] && chk "H3 differ names the differing flavour" 'grep -q "^2 CARD-DIFFER Linux64bit+3.10-2.17-" "$T/s.out"'
  seal_checks "H3 $v"
done

echo "== H4 two identical prof flavours"
build twoflav; run
chk "H4 PASS with 2 flavours" 'grep -qx "CARD-PROBE PASS" "$T/s.out" && grep -qx "1 genie v3_00_04a linux prof flavours: 2" "$T/s.out"'
seal_checks H4

echo "== H5 single use and the sealed path"
build outexists; run
chk "H5 existing card-probe dir refused" '[ "$RC" = 1 ] && reason "card-probe dir exists (single use)"'
chk "H5 nothing written into the existing dir" '[ -z "$(ls -A "$SEALD")" ]'
seal_checks H5
build sealsym; run
chk "H5 symlinked sealed path refused" '[ "$RC" = 1 ] && reason "sealed path is a symlink"'
chk "H5 nothing written through the symlink" '[ -z "$(ls -A "$T/elsewhere")" ]'
seal_checks H5s

echo "== H6 tools"
build; mkdir "$T/nopy"; for b in bash ls grep find sort cut tr wc cp cmp mkdir date hostname dirname printf cat gzip shasum env test touch; do w=$(command -v $b) && ln -s "$w" "$T/nopy/$b"; done
ln -s "$STUB/sha256sum" "$T/nopy/sha256sum"; ln -s "$STUB/timeout" "$T/nopy/timeout"
touch "$T/.mark"; PATH=$T/nopy FDBIAS_V3E_TEST_ROOT=$T "$T/nopy/bash" --norc --noprofile -s < "$R" > "$T/s.out" 2> "$T/s.err"; RC=$?
chk "H6 rc 1, python3 not found" '[ "$RC" = 1 ] && reason "python3 not found"'
seal_checks H6
build; run "$STUB/emptysha"
chk "H6 a sha256sum that prints nothing fails closed" '[ "$RC" = 1 ] && reason "card sha256 failed"'
seal_checks H6e

echo "== H8 connect-card.sh (ssh stubbed)"
C8=${CARD_CONNECT:-$HERE/connect-card.sh}
build; mkdir "$T/sshstub"
cat > "$T/sshstub/ssh" <<S
#!/bin/bash
printf '%s\n' "\$@" > "$T/ssh.args"; cat > "$T/ssh.stdin"; echo "CARD-PROBE PASS"; exit 0
S
chmod +x "$T/sshstub/ssh"
RSHA=$(shasum -a 256 "$(dirname "$C8")/card-remote.sh" | cut -d' ' -f1)
PATH=$T/sshstub:$PATH bash "$C8" 0000 "$T/c1" > "$T/c.out" 2>&1; CRC=$?
chk "H8 wrong GO sha refused, exit 3, no ssh, no out dir" '[ "$CRC" = 3 ] && [ ! -e "$T/ssh.args" ] && [ ! -e "$T/c1" ]'
mkdir "$T/c2"; PATH=$T/sshstub:$PATH bash "$C8" "$RSHA" "$T/c2" > "$T/c.out" 2>&1; CRC=$?
chk "H8 existing out dir refused, exit 3, no ssh" '[ "$CRC" = 3 ] && [ ! -e "$T/ssh.args" ]'
PATH=$T/sshstub:$PATH bash "$C8" "$RSHA" "$T/c3" > "$T/c.out" 2>&1; CRC=$?
chk "H8 right sha: rc 0 and the six output files" '[ "$CRC" = 0 ] && [ "$(ls "$T/c3" | LC_ALL=C sort | tr "\n" " ")" = "SHA256SUMS connect.log listing.err listing.out remote-command.txt ssh-rc.txt " ]'
chk "H8 the remote command unsets the test root and BASH_ENV and skips rc files" 'grep -qx "env -u FDBIAS_V3E_TEST_ROOT -u BASH_ENV bash --norc --noprofile -s" "$T/ssh.args"'
chk "H8 the bytes sent are the bound remote" '[ "$(shasum -a 256 "$T/ssh.stdin" | cut -d" " -f1)" = "$RSHA" ] && cmp -s "$T/ssh.stdin" "$T/c3/remote-command.txt"'
chk "H8 BOUND equals the remote sha" 'grep -qx "BOUND=$RSHA" "$C8"'
chk "H8 ssh keepalives set" 'grep -qx "ServerAliveInterval=10" "$T/ssh.args" && grep -qx "ServerAliveCountMax=3" "$T/ssh.args"'
chk "H8 default local wall is 300 s" 'grep -qx "local-wall 300s" "$T/c3/connect.log" && ! grep -q "local-wall-kill" "$T/c3/connect.log"'
rm -f "$T/ssh.args"; CARD_CONNECT_WALL=999 PATH=$T/sshstub:$PATH bash "$C8" "$RSHA" "$T/c4" > "$T/c.out" 2>&1
chk "H8 a wall override above 300 s is ignored" 'grep -qx "local-wall 300s" "$T/c4/connect.log"'
cat > "$T/sshstub/ssh" <<S
#!/bin/bash
cat > /dev/null; echo "utc x"; exec sleep 60
S
chmod +x "$T/sshstub/ssh"
t0=$(date +%s); CARD_CONNECT_WALL=2 PATH=$T/sshstub:$PATH bash "$C8" "$RSHA" "$T/c5" > "$T/c.out" 2>&1; CRC=$?; t1=$(date +%s)
chk "H8 a hung ssh is killed at the local wall" '[ "$CRC" != 0 ] && grep -q "^local-wall-kill .* after 2s$" "$T/c5/connect.log" && [ $((t1 - t0)) -le 15 ]'
chk "H8 after a wall kill the connect still writes ssh-rc.txt and SHA256SUMS" '[ -s "$T/c5/ssh-rc.txt" ] && (cd "$T/c5" && shasum -a 256 -c SHA256SUMS >/dev/null)'

echo "== H9 step-0 pscratch timeouts (each stops with its named reason; nothing else runs)"
SD=fdbias-v3e-g1802b-20261201
for hc in "test -L|pscratch timeout at the sealed path check|" "test -e|pscratch timeout at the sealed path check|" "mkdir|pscratch timeout creating the sealed path|" "test -e|pscratch timeout at the card-probe dir check|/card-probe-r2" "mkdir|pscratch timeout creating the card-probe dir|/card-probe-r2" "mkdir|pscratch timeout creating the card-probe dir|/card-probe-r2/cards" "touch|pscratch timeout creating the sealed raw log|/card-probe-r2/raw.log"; do
  cmd=${hc%%|*}; rest=${hc#*|}; want=${rest%%|*}; suf=${rest#*|}
  build
  HANG_ON="$cmd $T/pscratch/$SD$suf" run
  chk "H9 hang at '$cmd …$SD$suf': rc 1, exact reason, no PASS" '[ "$RC" = 1 ] && reason "$want" && ! grep -qx "0 sealed dir created PASS" "$T/s.out"'
  seal_checks "H9 $cmd$suf"
done

echo "== H10 the stopped run's card-probe/ is ABANDONED: never opened, unchanged"
build abandoned; before=$(cd "$T/pscratch/$SD/card-probe" && ls -lA | shasum -a 256 && shasum -a 256 raw.log); run
chk "H10 PASS into card-probe-r2" '[ "$RC" = 0 ] && grep -qx "CARD-PROBE PASS" "$T/s.out" && [ -f "$SEALD/raw.log" ]'
chk "H10 the old card-probe/ is unchanged" '[ "$before" = "$(cd "$T/pscratch/$SD/card-probe" && ls -lA | shasum -a 256 && shasum -a 256 raw.log)" ]'
seal_checks H10

echo "HARNESS cases $CASES fails $FAILS"
[ "$FAILS" = 0 ]
