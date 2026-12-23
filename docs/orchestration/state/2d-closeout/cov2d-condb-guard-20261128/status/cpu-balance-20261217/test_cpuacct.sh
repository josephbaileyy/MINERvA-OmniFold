#!/bin/bash
# Tests for cov2d_cpuacct.sh (COV2D_TEST=1, fake remote: sacct/iris are shell functions reading fixture files).
set -u
S=$(cd "$(dirname "$0")" && pwd)/cov2d_cpuacct.sh
B=$(mktemp -d "${TMPDIR:-/tmp}/cpuacct-test.XXXXXX") || exit 9
trap 'rm -rf "$B"' EXIT
mkdir -p "$B/home/.cov2d"
T=ACK-COV2D-STATUS-20261217T000000Z; TB=ACK-COV2D-BUSY-20261217T000000Z
printf 'token=%s\nlane=cov2d-status\nreserve=cpu=0 gpu=0 pscratch=0 cfs=0\n\ntoken=%s\nlane=x\nreserve=cpu=0 gpu=0.5 pscratch=0 cfs=0\n' "$T" "$TB" > "$B/home/.cov2d/window.lock"
cat > "$B/sacct.ok" <<'EOF'
josephrb|63068156|enss0_fetch|xfer|2026-12-16T02:54:31|2026-12-16T02:56:06|95|1|COMPLETED
alice|7001|alice_secret_job|regular|2026-12-16T00:00:00|2026-12-16T02:00:00|7200|2|COMPLETED
bob|7002|bob job|debug|2026-12-16T00:00:00|2026-12-16T00:30:00|1800|1|FAILED
josephrb|63300000|ens_x|regular|2026-12-16T03:00:00|2026-12-16T04:00:00|3600|1|COMPLETED
EOF
cat > "$B/iris.ok" <<'EOF'
Project      Used(user)   Allocated(user)   Used(proj)   Allocated(proj)
m3246        98.9         100.0             5000.0       5100.0
m3246_g      100.0        12000.0           129.3        12000.0
m5425        0.0          50.0              10.0         500.0
alice-row    1 2 3 4
EOF
mk() { # name sacct_file iris_file sacct_rc extra_line
  cat > "$B/remote-$1.sh" <<EOF
sacct() { cat "$B/$2"; return $4; }
iris() { cat "$B/$3"; }
${5:-}
source /dev/stdin "\$@"
EOF
}
run() { # name token -> rc; out dir B/out-name
  COV2D_TEST=1 COV2D_TEST_HOME="$B/home" COV2D_TEST_REMOTE="$B/remote-$1.sh" COV2D_TEST_WALL=30 \
    bash "$S" "$2" "$B/out-$1" 2026-12-15T06:00:00Z > "$B/console-$1.txt" 2>&1
}
fails=0
check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fails=$((fails + 1)); fi; }
O() { echo "$B/out-$1/cpuacct.txt"; }

mk ok sacct.ok iris.ok 0; run ok "$T"; r=$?
check "ok: rc 0" '[ $r = 0 ]'
check "ok: no other username or their job names" '[ "$(grep -cE "alice|bob" "$(O ok)")" = 0 ]'
check "ok: our two rows" '[ "$(grep -c "^OURS|josephrb|" "$(O ok)")" = 2 ]'
check "ok: our sum = (95+3600)/3600" 'grep -qx "SUM|josephrb|jobs=2|nodeh=1.0264" "$(O ok)"'
check "ok: others sum = (7200*2+1800)/3600, 2 users" 'grep -qx "SUM|others|users=2|jobs=2|nodeh=4.5000" "$(O ok)"'
check "ok: SIDE m3246 user rem 1.1 vs proj rem 100.0" 'grep -qx "SIDE|m3246|c2c3 used=98.9 alloc=100.0 rem=1.1|c4c5 used=5000.0 alloc=5100.0 rem=100.0" "$(O ok)"'
check "ok: m5425 listed" 'grep -qx "LISTED|m3246=1|m3246_g=1|m5425=1" "$(O ok)"'
check "ok: iris stray line counted, not printed" 'grep -qx "BAD|iris|other_lines=1" "$(O ok)"'
check "ok: console does not print the output" '[ "$(grep -c "^OURS" "$B/console-ok.txt")" = 0 ]'

mk sfail sacct.ok iris.ok 1; run sfail "$T"; r=$?
check "sacct rc 1 -> rc 3" '[ $r = 3 ]'

mk leak sacct.ok iris.ok 0 'echo "alice|leaked line"'; run leak "$T"; r=$?
check "stray line -> allowlist rc 4" '[ $r = 4 ]'
check "allowlist failure prints no content" '[ "$(grep -c alice "$B/console-leak.txt")" = 0 ]'

printf '' > "$B/empty"; mk empty empty empty 0; run empty "$T"; r=$?
check "empty sacct+iris -> rc 3 (iris lists no m3246 row)" '[ $r = 3 ] && grep -qx "LISTED|m3246=0|m3246_g=0|m5425=0" "$(O empty)"'

cat > "$B/remote-dead.sh" <<'EOF'
exit 255
EOF
run dead "$T"; r=$?
check "connect fails -> rc 3" '[ $r = 3 ]'

mk busy sacct.ok iris.ok 0; run busy "$TB"; r=$?
check "non-status token -> rc 2" '[ $r = 2 ] && [ ! -e "$B/out-busy" ]'
run ok "$T"; r=$?
check "existing OUTDIR -> rc 2" '[ $r = 2 ]'
run nope ACK-COV2D-NOPE-1; r=$?
check "unknown token -> rc 2" '[ $r = 2 ]'

echo "failures: $fails"; [ $fails = 0 ]
