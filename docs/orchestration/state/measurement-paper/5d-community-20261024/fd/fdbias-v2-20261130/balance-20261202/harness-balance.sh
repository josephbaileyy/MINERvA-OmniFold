#!/bin/bash
# Harness for balance-remote.sh and connect-balance.sh. Local only: iris, timeout and ssh are stubs; nothing is
# contacted. Each case checks an EXPECTED value.
# Usage: harness-balance.sh [path to balance-remote.sh]   Exit 0 only if every check passes.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
R=${1:-$HERE/balance-remote.sh}
C=${BALANCE_CONNECT:-$HERE/connect-balance.sh}
FAILS=0; CASES=0
ok()  { CASES=$((CASES+1)); echo "  ok   $1"; }
bad() { CASES=$((CASES+1)); FAILS=$((FAILS+1)); echo "  FAIL $1"; }
chk() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/bin"
cat > "$T/bin/timeout" <<'S'
#!/bin/bash
shift
[ -n "${HANG:-}" ] && exit 124
exec "$@"
S
chmod +x "$T/bin/timeout"
mkiris() {  # mkiris <rc> <body file>: an iris stub that prints the body and exits rc
  printf '#!/bin/bash\ncat "%s"\nexit %s\n' "$2" "$1" > "$T/bin/iris"; chmod +x "$T/bin/iris"
}
cat > "$T/full.txt" <<'X'
Project      Used(user)   Allocated(user)  Used    Allocated
m9999        1.0          10.0             5.0     100.0
m3246x       2.0          20.0             6.0     200.0
m3246        12.5         300.0            158.4   300.0
m3246_g      100.0        30000.0          6968.0  30000.0
xm3246       3.0          30.0             7.0     300.0
X
grep -v '^m3246_g' "$T/full.txt" > "$T/nog.txt"
run() {  # run: remote under the stubs, cwd and HOME in a fresh dir; stdout s.out, stderr s.err, rc RC
  rm -rf "$T/w"; mkdir "$T/w"
  (cd "$T/w" && HOME=$T/w PATH=$T/bin:$PATH bash --norc --noprofile -s < "$R" > "$T/s.out" 2> "$T/s.err"); RC=$?
}
common() {  # common <case>
  chk "$1: stderr empty" '[ ! -s "$T/s.err" ]'
  chk "$1: no file written" '[ -z "$(ls -A "$T/w")" ]'
  chk "$1: no other project printed" '! grep -q -E "m9999|m3246x|xm3246" "$T/s.out"'
}

echo "== B1 both rows"
mkiris 0 "$T/full.txt"; run
chk "B1 rc 0 and PASS" '[ "$RC" = 0 ] && grep -qx "BALANCE-READ PASS" "$T/s.out"'
chk "B1 m3246 row verbatim" 'grep -qx "ROW m3246        12.5         300.0            158.4   300.0" "$T/s.out"'
chk "B1 m3246_g row verbatim" 'grep -qx "ROW m3246_g      100.0        30000.0          6968.0  30000.0" "$T/s.out"'
chk "B1 header printed once" '[ "$(grep -c "^HDR Project" "$T/s.out")" = 1 ]'
chk "B1 row counts" 'grep -qx "rows m3246 1 m3246_g 1" "$T/s.out"'
chk "B1 iris rc 0 line" 'grep -qx "iris rc 0" "$T/s.out"'
common B1
echo "== B2 a row missing"
mkiris 0 "$T/nog.txt"; run
chk "B2 rc 1, exact reason" '[ "$RC" = 1 ] && grep -qx "BALANCE-READ FAIL: a project row is missing" "$T/s.out" && ! grep -q "BALANCE-READ PASS" "$T/s.out"'
common B2
echo "== B3 iris fails"
mkiris 3 "$T/full.txt"; run
chk "B3 rc 1, iris rc 3, no rows" '[ "$RC" = 1 ] && grep -qx "BALANCE-READ FAIL: iris rc 3" "$T/s.out" && ! grep -q "^ROW" "$T/s.out"'
common B3
echo "== B4 iris hangs"
mkiris 0 "$T/full.txt"; HANG=1 run
chk "B4 rc 1, timeout reason" '[ "$RC" = 1 ] && grep -qx "BALANCE-READ FAIL: iris timed out after 60 s" "$T/s.out"'
common B4
echo "== B5 no iris"
rm -f "$T/bin/iris"; run
chk "B5 rc 1, iris rc 127" '[ "$RC" = 1 ] && grep -qx "BALANCE-READ FAIL: iris rc 127" "$T/s.out"'
common B5

echo "== B8 connect-balance.sh (ssh stubbed)"
mkdir "$T/sshstub"
cat > "$T/sshstub/ssh" <<S
#!/bin/bash
printf '%s\n' "\$@" > "$T/ssh.args"; cat > "$T/ssh.stdin"; echo "BALANCE-READ PASS"; exit 0
S
chmod +x "$T/sshstub/ssh"
RSHA=$(shasum -a 256 "$(dirname "$C")/balance-remote.sh" | cut -d' ' -f1)
PATH=$T/sshstub:$PATH bash "$C" 0000 "$T/c1" > "$T/c.out" 2>&1; CRC=$?
chk "B8 wrong GO sha refused, exit 3, no ssh, no out dir" '[ "$CRC" = 3 ] && [ ! -e "$T/ssh.args" ] && [ ! -e "$T/c1" ]'
mkdir "$T/c2"; PATH=$T/sshstub:$PATH bash "$C" "$RSHA" "$T/c2" > "$T/c.out" 2>&1; CRC=$?
chk "B8 existing out dir refused, exit 3, no ssh" '[ "$CRC" = 3 ] && [ ! -e "$T/ssh.args" ]'
PATH=$T/sshstub:$PATH bash "$C" "$RSHA" "$T/c3" > "$T/c.out" 2>&1; CRC=$?
chk "B8 right sha: rc 0 and the six output files" '[ "$CRC" = 0 ] && [ "$(ls "$T/c3" | LC_ALL=C sort | tr "\n" " ")" = "SHA256SUMS connect.log listing.err listing.out remote-command.txt ssh-rc.txt " ]'
chk "B8 the remote command skips rc and BASH_ENV" 'grep -qx "env -u BASH_ENV bash --norc --noprofile -s" "$T/ssh.args"'
chk "B8 keepalives set" 'grep -qx "ServerAliveInterval=10" "$T/ssh.args" && grep -qx "ServerAliveCountMax=3" "$T/ssh.args"'
chk "B8 the bytes sent are the bound remote" '[ "$(shasum -a 256 "$T/ssh.stdin" | cut -d" " -f1)" = "$RSHA" ] && cmp -s "$T/ssh.stdin" "$T/c3/remote-command.txt"'
chk "B8 BOUND equals the remote sha" 'grep -qx "BOUND=$RSHA" "$C"'
chk "B8 default local wall is 120 s" 'grep -qx "local-wall 120s" "$T/c3/connect.log"'
BALANCE_CONNECT_WALL=999 PATH=$T/sshstub:$PATH bash "$C" "$RSHA" "$T/c4" > "$T/c.out" 2>&1
chk "B8 a wall override above 120 s is ignored" 'grep -qx "local-wall 120s" "$T/c4/connect.log"'
cat > "$T/sshstub/ssh" <<S
#!/bin/bash
cat > /dev/null; echo "utc x"; exec sleep 60
S
chmod +x "$T/sshstub/ssh"
t0=$(date +%s); BALANCE_CONNECT_WALL=2 PATH=$T/sshstub:$PATH bash "$C" "$RSHA" "$T/c5" > "$T/c.out" 2>&1; CRC=$?; t1=$(date +%s)
chk "B8 a hung ssh is killed at the local wall" '[ "$CRC" != 0 ] && grep -q "^local-wall-kill .* after 2s$" "$T/c5/connect.log" && [ $((t1 - t0)) -le 15 ]'
chk "B8 after a wall kill the connect still writes ssh-rc.txt and SHA256SUMS" '[ -s "$T/c5/ssh-rc.txt" ] && (cd "$T/c5" && shasum -a 256 -c SHA256SUMS >/dev/null)'

echo "HARNESS cases $CASES fails $FAILS"
[ "$FAILS" = 0 ]
