#!/bin/bash
# Mutants for balance-remote.sh and connect-balance.sh: each mutates a COPY, runs harness-balance.sh on it, and counts
# as KILLED only if a FAIL falls inside its target case regex. Exact-count anchors; exit 0 only if all are killed.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
SURV=0; ERR=0; N=0
mut() {  # mut <remote|connect> <name> <target regex> <python list of (old, new)>
  local which=$1 name=$2 target=$3 pairs=$4 src; N=$((N+1))
  rm -rf "$W/m"; mkdir "$W/m"; cp "$HERE/balance-remote.sh" "$HERE/connect-balance.sh" "$W/m/"
  [ "$which" = remote ] && src=$W/m/balance-remote.sh || src=$W/m/connect-balance.sh
  if ! python3 -I - "$src" "$pairs" <<'PY'
import sys, ast
p = sys.argv[1]; t = open(p).read()
for old, new in ast.literal_eval(sys.argv[2]):
    if t.count(old) != 1:
        sys.exit("anchor count %d: %r" % (t.count(old), old[:60]))
    t = t.replace(old, new)
open(p, "w").write(t)
PY
  then echo "MUTANT $name: ERROR (anchor)"; ERR=$((ERR+1)); return; fi
  if [ "$which" = remote ]; then
    python3 -I -c 'import re,sys,hashlib; c=sys.argv[1]; s=hashlib.sha256(open(sys.argv[2],"rb").read()).hexdigest(); t=open(c).read(); open(c,"w").write(re.sub(r"(?m)^BOUND=[0-9a-f]{64}$","BOUND="+s,t))' "$W/m/connect-balance.sh" "$W/m/balance-remote.sh"
  fi
  BALANCE_CONNECT=$W/m/connect-balance.sh bash "$HERE/harness-balance.sh" "$W/m/balance-remote.sh" > "$W/h.out" 2>&1
  local tf of; tf=$(grep '^  FAIL ' "$W/h.out" | grep -c -E "$target"); of=$(grep '^  FAIL ' "$W/h.out" | grep -v -c -E "$target")
  if [ "$tf" -ge 1 ]; then echo "MUTANT $name: KILLED by its target ($tf target case(s) failing; $of other)"
  else echo "MUTANT $name: SURVIVED ($of other failing)"; SURV=$((SURV+1)); fi
}
mut remote looseproject 'B1' '[("$1 == \"m3246\" || $1 == \"m3246_g\" { print \"ROW \" $0 }", "/m3246/ { print \"ROW \" $0 }")]'
mut remote allrows 'B1' '[("$1 == \"m3246\" || $1 == \"m3246_g\" { print \"ROW \" $0 }", "{ print \"ROW \" $0 }")]'
mut remote norowcheck 'B2' '[("if [ \"$n1\" -ge 1 ] && [ \"$n2\" -ge 1 ]; then", "if true; then")]'
mut remote norccheck 'B3' '[("if [ \"$rc\" != 0 ]; then echo \"BALANCE-READ FAIL: iris rc $rc\"; exit 1; fi", ":")]'
mut remote notimeout 'B4' '[("out=$(timeout 60 iris 2>/dev/null)", "out=$(iris 2>/dev/null)")]'
mut remote stderrleak 'B5' '[("out=$(timeout 60 iris 2>/dev/null)", "out=$(timeout 60 iris)")]'
mut remote nohdr 'B1' '[("$1 == \"Project\" && !h { print \"HDR \" $0; h = 1 }", "0")]'
mut connect noenvu 'B8' '[("\x27env -u BASH_ENV bash --norc --noprofile -s\x27", "\x27bash -s\x27")]'
mut connect noalive 'B8' '[(" -o ServerAliveInterval=10 -o ServerAliveCountMax=3", "")]'
mut connect nowallkill 'B8' '[("kill -TERM \"$SPID\" 2>/dev/null && echo", "true && echo")]'
mut connect wallraise 'B8' '[("[ \"$BALANCE_CONNECT_WALL\" -lt \"$WALL\" ] && WALL=$BALANCE_CONNECT_WALL", "WALL=$BALANCE_CONNECT_WALL")]'
mut connect nogocheck 'B8' '[("[ \"$GO\" = \"$HAVE\" ] || { echo \"REFUSED: GO sha $GO != balance-remote.sh $HAVE\" >&2; exit 3; }", ":")]'
mut connect nooutcheck 'B8' '[("[ ! -e \"$OUT\" ] || { echo \"REFUSED: $OUT exists\" >&2; exit 3; }", ":")]'
echo "MUTANTS $N; not killed by their target: $SURV; anchor errors: $ERR"
[ "$SURV" = 0 ] && [ "$ERR" = 0 ]
