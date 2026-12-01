#!/bin/bash
# N2-diag's local harness: fake namespace and CVMFS trees, a stub ups binary that logs its argv and environment, stub
# ssh. Each case states its expected value; rc 0 only if every check passes (FAILS counter). Nothing is contacted.
# Usage: harness-n2diag.sh <empty work dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
FAILS=0; CHECKS=0
check() {  # check <label> <expected> <got>
  CHECKS=$((CHECKS + 1))
  if [ "$2" = "$3" ]; then echo "  ok   $1: $3"; else echo "  FAIL $1: expected '$2' got '$3'"; FAILS=$((FAILS + 1)); fi
}
has() { grep -qF -- "$2" "$1" && echo yes || echo no; }
mkdir -p "$H/bin"
cat > "$H/bin/ssh" <<EOF
#!/bin/bash
echo "ARGV \$*" > "$H/ssh.argv"; cat > "$H/ssh.stdin"; echo "fake listing"; exit 0
EOF
printf '#!/bin/bash\nshasum -a 256 "$@"\n' > "$H/bin/sha256sum"
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/bin/timeout"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH"
UPSREL="cvmfs/ups/v6_0_8/Linux64bit+3.10-2.17/bin/ups"
world() {  # world <root> [ups-rc]: products with the version file and table, no .upsfiles; CVMFS with dbconfig and ups
  local W=$1 urc=${2:-0}
  mkdir -p "$W/ns/products/nuwro/v17_01.version" "$W/ns/products/nuwro/v17_01/ups" "$W/cvmfs/.upsfiles" "$W/$(dirname "$UPSREL")"
  printf 'FILE = version\nPRODUCT = nuwro\nVERSION = v17_01\nFLAVOR = Linux64bit+2.6-2.12\nQUALIFIERS = "e10:prof"\n' \
    > "$W/ns/products/nuwro/v17_01.version/Linux64bit+2.6-2.12_e10_prof"
  printf 'File = table\nProduct = nuwro\n' > "$W/ns/products/nuwro/v17_01/ups/nuwro.table"
  printf 'FILE = DBCONFIG\nAUTHORIZED_NODES = *\nPROD_DIR_PREFIX = ${UPS_THIS_DB}\n' > "$W/cvmfs/.upsfiles/dbconfig"
  cat > "$W/$UPSREL" <<EOF
#!/bin/bash
echo "\$* | PRODUCTS=\$PRODUCTS UPS_DIR=\$UPS_DIR" >> "$H/ups.argv"; echo "FAKE-UPS-LIST \$*"; exit $urc
EOF
  chmod +x "$W/$UPSREL"
}
run() {  # run <root>: prints the rc; records in <root>.writes how many entries the script created or changed in <root>
  touch "$1.pre"
  (FDBIAS_N2DIAG_TEST_ROOT="$1" bash -s < "$P/n2diag-remote.sh" > "$1.out" 2>&1; echo $?)
  find "$1" -newer "$1.pre" 2>/dev/null | wc -l | tr -d ' ' > "$1.writes"
}
RS=$(shasum -a 256 "$P/n2diag-remote.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) n2diag-remote $RS connect-n2diag $(shasum -a 256 "$P/connect-n2diag.sh" | cut -d' ' -f1)"

echo "== C1 connect: wrong GO sha -> rc 3, no ssh"
bash "$P/connect-n2diag.sh" deadbeef "$H/c1" > /dev/null 2>&1; r=$?
check C1.rc 3 "$r"; check C1.ssh no "$([ -e "$H/ssh.argv" ] && echo yes || echo no)"; check C1.out-made no "$([ -e "$H/c1" ] && echo yes || echo no)"
echo "== C2 connect: output exists -> rc 3, no ssh"
mkdir "$H/c2"; bash "$P/connect-n2diag.sh" "$RS" "$H/c2" > /dev/null 2>&1; r=$?
check C2.rc 3 "$r"; check C2.ssh no "$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C3 connect: changed remote copy, GO naming it -> rc 3 (BOUND), no ssh"
mkdir "$H/cp"; cp "$P/connect-n2diag.sh" "$P/n2diag-remote.sh" "$H/cp/"; echo "# x" >> "$H/cp/n2diag-remote.sh"
R2=$(shasum -a 256 "$H/cp/n2diag-remote.sh" | cut -d' ' -f1)
bash "$H/cp/connect-n2diag.sh" "$R2" "$H/c3" > "$H/c3.txt" 2>&1; r=$?
check C3.rc 3 "$r"; check C3.bound-message yes "$(has "$H/c3.txt" "REFUSED: BOUND")"; check C3.ssh no "$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C4 connect: good -> rc 0, stdin is the remote script byte for byte, BatchMode, no ControlMaster"
bash "$P/connect-n2diag.sh" "$RS" "$H/c4" > /dev/null 2>&1; r=$?
check C4.rc 0 "$r"; check C4.stdin same "$(cmp -s "$H/ssh.stdin" "$P/n2diag-remote.sh" && echo same || echo differs)"
check C4.argv "ARGV -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 saul.nersc.gov bash -s" "$(cat "$H/ssh.argv")"
check C4.sums ok "$( (cd "$H/c4" && shasum -a 256 -c SHA256SUMS > /dev/null 2>&1) && echo ok || echo bad)"

echo "== T1 no .upsfiles in products (N2's hypothesis) -> rc 0, 1 version file, 0 upsfiles dirs, 3 ups list calls"
world "$H/t1"; : > "$H/ups.argv"; r=$(run "$H/t1")
check T1.rc 0 "$r"; check T1.versionfiles yes "$(has "$H/t1.out" "version files 1")"
check T1.versionfile-shown yes "$(has "$H/t1.out" "QUALIFIERS = \"e10:prof\"")"; check T1.table-shown yes "$(has "$H/t1.out" "Product = nuwro")"
check T1.upsfiles yes "$(has "$H/t1.out" "upsfiles dirs 0")"; check T1.cvmfs-dbconfig yes "$(has "$H/t1.out" "PROD_DIR_PREFIX")"
check T1.ups-calls 3 "$(wc -l < "$H/ups.argv" | tr -d ' ')"
check T1.ups-only-list 0 "$(grep -vcE '^list -aK\+ nuwro -z ' "$H/ups.argv")"
check T1.ups-db1 yes "$(has "$H/ups.argv" "list -aK+ nuwro -z $H/t1/ns/products | PRODUCTS=$H/t1/ns/products UPS_DIR=$H/t1/cvmfs/ups/v6_0_8/Linux64bit+3.10-2.17")"
check T1.ups-db2 yes "$(has "$H/ups.argv" "-z $H/t1/ns/products:$H/t1/cvmfs |")"
check T1.ups-rc0 3 "$(grep -c '^rc 0$' "$H/t1.out")"; check T1.end yes "$(has "$H/t1.out" "utc-end")"
echo "== T2 products has .upsfiles/dbconfig -> 1 upsfiles dir, its file shown"
world "$H/t2"; mkdir -p "$H/t2/ns/products/.upsfiles"; echo "PRIVATE-DBCONFIG-MARK" > "$H/t2/ns/products/.upsfiles/dbconfig"; r=$(run "$H/t2")
check T2.rc 0 "$r"; check T2.upsfiles yes "$(has "$H/t2.out" "upsfiles dirs 1")"; check T2.shown yes "$(has "$H/t2.out" "PRIVATE-DBCONFIG-MARK")"
echo "== T3 no ups binary on CVMFS -> PROBE-UNAVAILABLE, rc 0"
world "$H/t3"; rm -r "$H/t3/cvmfs/ups"; r=$(run "$H/t3")
check T3.rc 0 "$r"; check T3.probe yes "$(has "$H/t3.out" "PROBE-UNAVAILABLE")"
echo "== T4 products absent -> STOP rc 9"
mkdir -p "$H/t4/ns"; r=$(run "$H/t4")
check T4.rc 9 "$r"; check T4.stop yes "$(has "$H/t4.out" "STOP the products dir is absent")"
echo "== T5 ups list fails rc 7 -> its rc printed (not the pipe's), 3 times"
world "$H/t5" 7; r=$(run "$H/t5")
check T5.rc 0 "$r"; check T5.rc7 3 "$(grep -c '^rc 7$' "$H/t5.out")"
echo "== T6 CVMFS dbconfig absent -> ABSENT line"
world "$H/t6"; rm "$H/t6/cvmfs/.upsfiles/dbconfig"; r=$(run "$H/t6")
check T6.rc 0 "$r"; check T6.absent yes "$(has "$H/t6.out" "ABSENT $H/t6/cvmfs/.upsfiles/dbconfig")"
echo "== T7 no version files -> version files 0, table ABSENT"
world "$H/t7"; rm "$H/t7/ns/products/nuwro/v17_01.version/"*; rm "$H/t7/ns/products/nuwro/v17_01/ups/nuwro.table"; r=$(run "$H/t7")
check T7.rc 0 "$r"; check T7.zero yes "$(has "$H/t7.out" "version files 0")"; check T7.table yes "$(has "$H/t7.out" "ABSENT $H/t7/ns/products/nuwro/v17_01/ups/nuwro.table")"
echo "== W nothing written by the script into any test tree"
for t in t1 t2 t3 t4 t5 t6 t7; do check "W.$t.writes" 0 "$(cat "$H/$t.writes")"; done
check W.source-setup 0 "$(grep -vE '^[[:space:]]*#' "$P/n2diag-remote.sh" | grep -cE '(^|[^A-Za-z_])(source|\.) +[^ ]*setup|(^|[;&| ])setup ')"
check W.setup-check-live 1 "$(printf 'x=1\nsource /cvmfs/p/setup\n' | grep -vE '^[[:space:]]*#' | grep -cE '(^|[^A-Za-z_])(source|\.) +[^ ]*setup|(^|[;&| ])setup ')"
echo "checks $CHECKS fails $FAILS"
[ "$FAILS" = 0 ]
