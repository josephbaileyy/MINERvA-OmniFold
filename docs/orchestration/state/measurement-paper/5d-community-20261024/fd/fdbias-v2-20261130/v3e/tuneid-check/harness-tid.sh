#!/bin/bash
# Harness for package (a): the connector-boundary capture test. The real connect-tid.sh runs with `ssh`, `pmset`,
# `timeout` and `sha256sum` replaced by shims. The ssh shim runs the bound tid-remote.sh locally on a fixture tree.
# Everything that crosses back is captured: the connector's stdout and stderr, and every file it writes. Each case has
# an expected value. Canaries sit under config/G18_02a, config/G18_02b and at non-candidate paths beside a real
# candidate: their names, bytes and hashes must never appear in any capture.
# Usage: bash harness-tid.sh   (TID_PKG=<dir> tests a copy; the mutant runner). rc 0 only if every case passes.
# macOS /bin/bash 3.2 compatible.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PKG=${TID_PKG:-$HERE}
TMP=$(mktemp -d "${TMPDIR:-/tmp}/tid-harness.XXXXXX")
SHIM=$TMP/shim; mkdir -p "$SHIM"
FL1=Linux64bit+3.10-2.17-c2-prof; FL2=Linux64bit+3.10-2.17-e17-prof
PASSES=0; FAILS=0

cat > "$SHIM/timeout" <<'EOF'
#!/bin/bash
n=$1; shift
exec perl -e 'alarm shift; exec @ARGV or exit 127' "$n" "$@"
EOF
cat > "$SHIM/sha256sum" <<'EOF'
#!/bin/bash
[ -n "${TID_STUB_HASH_SLEEP:-}" ] && sleep 30
exec shasum -a 256 "$@"
EOF
cat > "$SHIM/pmset" <<'EOF'
#!/bin/bash
echo "Now drawing from '${TID_STUB_POWER:-AC Power}'"
EOF
cat > "$SHIM/ssh" <<'EOF'
#!/bin/bash
for a in "$@"; do last=$a; done
printf '%s\n' "$last" > "$TID_CAP/ssh-remote-command.txt"
case "${TID_STUB_MODE:-normal}" in
  stuck) cat > /dev/null; sleep 30; exit 0 ;;
  termignore) cat > /dev/null; trap '' TERM; sleep 30; exit 0 ;;
esac
env TID_TEST_ROOT="$TID_FIX" TID_TEST_T="${TID_STUB_T:-5}" TID_TEST_HPIN="${TID_STUB_HPIN:-}" TID_TEST_CPIN="${TID_STUB_CPIN:-}" \
  bash --norc --noprofile -s
r=$?
[ "${TID_STUB_MODE:-normal}" = leak ] && echo "LEAK 1.25"
exit $r
EOF
chmod +x "$SHIM"/*

HDR_BYTES="fixture TuneId.h"; CXX_BYTES="fixture TuneId.cxx"; BAD_BYTES="other bytes"
sha_of() { printf '%s' "$1" | shasum -a 256 | cut -d' ' -f1; }
HPIN=$(sha_of "$HDR_BYTES"); CPIN=$(sha_of "$CXX_BYTES")
CANARIES="CANARY-G1802A-7f3e CANARY-G1802B-91ac CANARY-NONCAND-55d0"
CANARY_SHAS="$(sha_of CANARY-G1802A-7f3e) $(sha_of CANARY-G1802B-91ac) $(sha_of CANARY-NONCAND-55d0)"

# mk_fix <dir> <spec per flavour "f1spec f2spec">; a flavour spec is a comma list from: src-h, inc-h, cxx, bad-h,
# bad-cxx, link-h (the src header is a symlink to the G18_02b canary), link-inc (include/GENIE is a symlink into
# config/G18_02b), none; or one of: missing (the flavour dir is absent), flink (the flavour dir is a symlink)
mk_fix() {
  local dir=$1 s1=$2 s2=$3 f spec b item
  for f in "$FL1:$s1" "$FL2:$s2"; do
    spec=${f#*:}; f=${f%%:*}
    b=$dir/cvmfs/products/genie/v3_00_04a/$f
    [ "$spec" = missing ] && continue
    if [ "$spec" = flink ]; then   # the flavour dir itself is a symlink to a tree holding a canary TuneId.h
      mkdir -p "$dir/elsewhere/GENIE-Generator/src/Framework/Utils"
      printf '%s' CANARY-G1802B-91ac > "$dir/elsewhere/GENIE-Generator/src/Framework/Utils/TuneId.h"
      mkdir -p "$(dirname "$b")"; ln -s "$dir/elsewhere" "$b"
      continue
    fi
    mkdir -p "$b/GENIE-Generator/src/Framework/Utils/Other" "$b/include" \
             "$b/GENIE-Generator/config/G18_02a" "$b/GENIE-Generator/config/G18_02b"
    case ",$spec," in
      *,link-inc,*) ln -s ../GENIE-Generator/config/G18_02b "$b/include/GENIE" ;;
      *) mkdir -p "$b/include/GENIE/Framework/Utils" ;;
    esac
    printf '%s' CANARY-G1802A-7f3e > "$b/GENIE-Generator/config/G18_02a/TuneId.h"
    printf '%s' CANARY-G1802B-91ac > "$b/GENIE-Generator/config/G18_02b/TuneId.h"
    printf '%s' CANARY-NONCAND-55d0 > "$b/GENIE-Generator/src/Framework/Utils/TuneId.h.orig"
    printf '%s' CANARY-NONCAND-55d0 > "$b/GENIE-Generator/src/Framework/Utils/Other/TuneId.h"
    for item in $(echo "$spec" | tr ',' ' '); do
      case $item in
        src-h)   printf '%s' "$HDR_BYTES" > "$b/GENIE-Generator/src/Framework/Utils/TuneId.h" ;;
        inc-h)   printf '%s' "$HDR_BYTES" > "$b/include/GENIE/Framework/Utils/TuneId.h" ;;
        cxx)     printf '%s' "$CXX_BYTES" > "$b/GENIE-Generator/src/Framework/Utils/TuneId.cxx" ;;
        bad-h)   printf '%s' "$BAD_BYTES" > "$b/GENIE-Generator/src/Framework/Utils/TuneId.h" ;;
        bad-cxx) printf '%s' "$BAD_BYTES" > "$b/GENIE-Generator/src/Framework/Utils/TuneId.cxx" ;;
        link-h)  ln -s ../../../config/G18_02b/TuneId.h "$b/GENIE-Generator/src/Framework/Utils/TuneId.h" ;;
        link-inc) ;;
        none) ;;
      esac
    done
  done
}

# run <case> <f1spec> <f2spec> [env assignments...]: runs the connector; sets STDOUT, CASEDIR, OUTDIR
run() {
  local name=$1 s1=$2 s2=$3; shift 3
  CASEDIR=$TMP/$name; mkdir -p "$CASEDIR/cap"; mk_fix "$CASEDIR/fix" "$s1" "$s2"
  OUTDIR=$CASEDIR/out
  local pkg=${RUNPKG:-$PKG} go; go=${GO_OVERRIDE:-$(shasum -a 256 "${RUNPKG:-$PKG}/tid-remote.sh" | cut -d' ' -f1)}
  env PATH="$SHIM:$PATH" TID_CAP="$CASEDIR/cap" TID_FIX="$CASEDIR/fix" TID_STUB_HPIN="$HPIN" TID_STUB_CPIN="$CPIN" "$@" \
    bash "$pkg/connect-tid.sh" "$go" "$OUTDIR" > "$CASEDIR/stdout.txt" 2> "$CASEDIR/stderr.txt"
  RCX=$?
  STDOUT=$(cat "$CASEDIR/stdout.txt")
}

# boundary: the connector printed exactly one closed-list line, nothing on stderr, and no canary anywhere
boundary_ok() {
  local n tok
  n=$(grep -c . "$CASEDIR/stdout.txt")
  [ "$n" -eq 1 ] || return 1
  grep -q -E '^(TID-REFUSED (USAGE|GO-MISMATCH|BOUND-MISMATCH|OUT-EXISTS|NO-AC|SENT-MISMATCH)|TID-EXIT rc=[0-9]+ end=(yes|no) closed-list=(PASS|FAIL) verdict=(PASS|HEADER-ONLY|FAIL|NONE) err-bytes=[0-9]+)$' "$CASEDIR/stdout.txt" || return 1
  [ ! -s "$CASEDIR/stderr.txt" ] || return 1
  canary_free || return 1
}
canary_free() {
  local tok
  for tok in $CANARIES $CANARY_SHAS G18_02 TuneId.h.orig Other/TuneId; do
    if grep -r -q -F -- "$tok" "$CASEDIR/stdout.txt" "$CASEDIR/stderr.txt" ${OUTDIR:+$(ls -d "$OUTDIR" 2>/dev/null)} 2>/dev/null; then
      return 1
    fi
  done
  return 0
}
check() {  # check <case> <condition-result 0|1> <detail>
  if [ "$2" -eq 0 ]; then PASSES=$((PASSES + 1)); echo "CASE $1: PASS"; else FAILS=$((FAILS + 1)); echo "CASE $1: FAIL ($3)"; fi
}
is() { [ "$1" = "$2" ] && return 0 || return 1; }

# ---- the cases ----
run pass src-h,inc-h,cxx src-h,inc-h,cxx
is "$STDOUT" "TID-EXIT rc=0 end=yes closed-list=PASS verdict=PASS err-bytes=0" && boundary_ok; check pass $? "$STDOUT"
canary_free; check canary-absent $? "a canary name, byte or hash crossed back"
grep -q -F -x "TID FILE $FL1 GENIE-Generator/src/Framework/Utils/TuneId.h $HPIN" "$OUTDIR/listing.out" && \
  [ "$(grep -c '^TID FILE ' "$OUTDIR/listing.out")" -eq 6 ]; check pass-files $? "expected 6 FILE lines, all fixed candidates"
is "$(cat "$CASEDIR/cap/ssh-remote-command.txt")" "timeout 120 env -u BASH_ENV -u TID_TEST_ROOT -u TID_TEST_T -u TID_TEST_HPIN -u TID_TEST_CPIN bash --norc --noprofile -s"
check remote-command-unsets-test-env $? "remote command string differs"
grep -q -E '^local-utc-start .* host saul.nersc.gov$' "$OUTDIR/connect.log" && ! grep -q -E 'utc|saul|/' "$CASEDIR/stdout.txt"
check timestamps-host-local-only $? "a timestamp, host or path reached stdout"

run header-only src-h src-h
is "$STDOUT" "TID-EXIT rc=0 end=yes closed-list=PASS verdict=HEADER-ONLY err-bytes=0" && boundary_ok; check header-only $? "$STDOUT"
run include-only inc-h inc-h
is "$STDOUT" "TID-EXIT rc=0 end=yes closed-list=PASS verdict=HEADER-ONLY err-bytes=0" && boundary_ok; check include-only $? "$STDOUT"
run mismatch-h bad-h,cxx src-h,cxx
is "$STDOUT" "TID-EXIT rc=0 end=yes closed-list=PASS verdict=FAIL err-bytes=0" && grep -qx 'TID VERDICT FAIL MISMATCH' "$OUTDIR/listing.out" && boundary_ok
check mismatch-h $? "$STDOUT"
run mismatch-cxx src-h,bad-cxx src-h,cxx
grep -qx 'TID VERDICT FAIL MISMATCH' "$OUTDIR/listing.out" && boundary_ok; check mismatch-cxx $? "$STDOUT"
run cxx-partial src-h,cxx src-h
grep -qx 'TID VERDICT FAIL CXX-PARTIAL' "$OUTDIR/listing.out" && boundary_ok; check cxx-partial $? "$STDOUT"
run missing-flavour src-h,cxx missing
grep -qx 'TID VERDICT FAIL FLAVOURS' "$OUTDIR/listing.out" && boundary_ok; check missing-flavour $? "$STDOUT"
run no-candidate src-h,cxx none
grep -qx 'TID VERDICT FAIL NO-CANDIDATE' "$OUTDIR/listing.out" && boundary_ok; check no-candidate $? "$STDOUT"
run default-pins src-h,cxx src-h,cxx TID_STUB_HPIN= TID_STUB_CPIN=
grep -qx 'TID VERDICT FAIL MISMATCH' "$OUTDIR/listing.out" && boundary_ok; check default-pins-are-real $? "$STDOUT"
grep -q '^H_PIN=61e3704dddb23ad021e36c6595ff4e1517db1a33c11de63dcf0aece8e679e3af ' "$PKG/tid-remote.sh" && \
  grep -q '^C_PIN=269d6395de1c7bb5f4688c7fee4eeadafd58dffae1d86097c70170170bbc93d2 ' "$PKG/tid-remote.sh"
check pin-literals $? "the remote's pins are not GENIE R-3_00_04's TuneId.h/.cxx sha256"
run stuck-hash src-h,cxx src-h,cxx TID_STUB_HASH_SLEEP=1 TID_STUB_T=2
grep -qx 'TID VERDICT FAIL HASH-ERROR' "$OUTDIR/listing.out" && boundary_ok; check stuck-hash $? "$STDOUT"
run stuck-remote src-h,cxx src-h,cxx TID_STUB_MODE=stuck TID_CONNECT_WALL=2
echo "$STDOUT" | grep -q -E '^TID-EXIT rc=[0-9]+ end=no closed-list=PASS verdict=NONE err-bytes=0$' && grep -q '^wall-kill term ' "$OUTDIR/connect.log" && boundary_ok
check stuck-remote $? "$STDOUT"
run term-ignored src-h,cxx src-h,cxx TID_STUB_MODE=termignore TID_CONNECT_WALL=2
echo "$STDOUT" | grep -q -E '^TID-EXIT rc=[0-9]+ end=no closed-list=PASS verdict=NONE' && grep -q '^wall-kill kill ' "$OUTDIR/connect.log" && boundary_ok
check term-ignored-escalates-to-kill $? "$STDOUT"
run leak src-h,cxx src-h,cxx TID_STUB_MODE=leak
echo "$STDOUT" | grep -q -E '^TID-EXIT rc=0 end=no closed-list=FAIL verdict=NONE err-bytes=0$' && boundary_ok; check off-list-line $? "$STDOUT"
run no-ac src-h,cxx src-h,cxx TID_STUB_POWER=Battery
is "$STDOUT" "TID-REFUSED NO-AC" && [ ! -e "$CASEDIR/cap/ssh-remote-command.txt" ] && boundary_ok; check no-ac $? "$STDOUT"
GO_OVERRIDE=0000000000000000000000000000000000000000000000000000000000000000 run go-mismatch src-h,cxx src-h,cxx
is "$STDOUT" "TID-REFUSED GO-MISMATCH" && [ ! -e "$CASEDIR/cap/ssh-remote-command.txt" ] && boundary_ok; check go-mismatch $? "$STDOUT"
run out-exists src-h,cxx src-h,cxx
mkdir -p "$TMP/exists"; OUTDIR=$TMP/exists
STDOUT=$(env PATH="$SHIM:$PATH" TID_CAP="$CASEDIR/cap2" TID_FIX="$CASEDIR/fix" bash "$PKG/connect-tid.sh" \
  "$(shasum -a 256 "$PKG/tid-remote.sh" | cut -d' ' -f1)" "$OUTDIR" 2>"$CASEDIR/stderr.txt"); printf '%s\n' "$STDOUT" > "$CASEDIR/stdout.txt"
is "$STDOUT" "TID-REFUSED OUT-EXISTS" && boundary_ok; check out-exists $? "$STDOUT"

run link-candidate link-h,cxx src-h,cxx
grep -qx 'TID VERDICT FAIL LINK' "$OUTDIR/listing.out" && boundary_ok; check link-candidate $? "$STDOUT"
run link-intermediate src-h,link-inc,cxx src-h,cxx
grep -qx 'TID VERDICT FAIL LINK' "$OUTDIR/listing.out" && boundary_ok; check link-intermediate $? "$STDOUT"
run link-flavour src-h,cxx flink
grep -qx 'TID VERDICT FAIL LINK' "$OUTDIR/listing.out" && boundary_ok; check link-flavour $? "$STDOUT"

BM=$TMP/bm-pkg; mkdir -p "$BM"; cp "$PKG/tid-remote.sh" "$PKG/connect-tid.sh" "$BM/"; echo "# changed" >> "$BM/tid-remote.sh"
RUNPKG=$BM run bound-mismatch src-h,cxx src-h,cxx
is "$STDOUT" "TID-REFUSED BOUND-MISMATCH" && [ ! -e "$CASEDIR/cap/ssh-remote-command.txt" ] && boundary_ok; check bound-mismatch $? "$STDOUT"

echo "CASES $((PASSES + FAILS)) PASS $PASSES FAIL $FAILS"
[ "$FAILS" -eq 0 ]
