#!/bin/bash
# Mutants for card-remote.sh and connect-card.sh: each mutates a COPY (the reviewed files are never edited), runs
# harness-card.sh on the copy, and counts as KILLED only if a FAIL falls inside its target case regex. Exact-count
# replacement: a mutant whose anchor is not found exactly once is an ERROR, never a pass. Exit 0 only if every mutant
# is killed by its target.
# Equivalent, so left out:
#   - `mkdir "$OUT"` -> `mkdir -p`: the single-use check just before it refuses an existing dir ("nouse" removes that
#     check and is killed by H5);
#   - removing only one of the two sha guards (hsh's 64-hex test, or the `[ -n "$s" ]` after it): each covers the other;
#     "noshaguard" removes both and is killed by H6;
#   - removing only one of the two class guards (CLSRE, or sn on the value) where the other already rejects the
#     fixture: "loosecls" and "nosnvalue" each have a fixture only the other layer would pass (H2t, H2n).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
SURV=0; ERR=0; N=0
mut() {  # mut <file: remote|connect> <name> <target-case regex> <python list of (old, new) pairs>
  local which=$1 name=$2 target=$3 pairs=$4 src; N=$((N+1))
  rm -rf "$W/m"; mkdir "$W/m"; cp "$HERE/card-remote.sh" "$HERE/connect-card.sh" "$W/m/"
  [ "$which" = remote ] && src=$W/m/card-remote.sh || src=$W/m/connect-card.sh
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
    # keep the connect bound to the mutated remote, so H8 tests the connect, not the binding
    python3 -I -c 'import re,sys,hashlib; c=sys.argv[1]; s=hashlib.sha256(open(sys.argv[2],"rb").read()).hexdigest(); t=open(c).read(); open(c,"w").write(re.sub(r"(?m)^BOUND=[0-9a-f]{64}$","BOUND="+s,t))' "$W/m/connect-card.sh" "$W/m/card-remote.sh"
  fi
  CARD_CONNECT=$W/m/connect-card.sh bash "$HERE/harness-card.sh" "$W/m/card-remote.sh" > "$W/h.out" 2>&1
  local tf of; tf=$(grep '^  FAIL ' "$W/h.out" | grep -c -E "$target"); of=$(grep '^  FAIL ' "$W/h.out" | grep -v -c -E "$target")
  if [ "$tf" -ge 1 ]; then echo "MUTANT $name: KILLED by its target ($tf target case(s) failing; $of other)"
  else echo "MUTANT $name: SURVIVED ($of other failing)"; SURV=$((SURV+1)); fi
}
mut remote printvalue 'H2' '[("say \"3 NON-CLASS-VALUE $(sn \"$b\") $(sn \"$c\")\"", "say \"3 NON-CLASS-VALUE $(sn \"$b\") $(sn \"$c\") $d\"")]'
mut remote nosn 'H2m|H7f' '[("then printf \x27%s\x27 \"$1\"; else printf \x27WITHHELD\x27; fi", "then printf \x27%s\x27 \"$1\"; else printf \x27%s\x27 \"$1\"; fi")]'
mut remote loosecls 'H2t' '[("CLSRE=\x27^genie::[A-Za-z][A-Za-z0-9_]*(/[A-Za-z][A-Za-z0-9_-]*)?$\x27", "CLSRE=\x27.\x27")]'
mut remote nosnvalue 'H2n' '[("[[ $d =~ $CLSRE ]] && [ \"$(sn \"$d\")\" = \"$d\" ] &&", "[[ $d =~ $CLSRE ]] &&")]'
mut remote nosnname 'H2m' '[("&& [ \"$(sn \"$c\")\" = \"$c\" ]; then", "; then")]'
mut remote noexec 'H1' '[("exec 1>>\"$OUT/raw.log\" 2>&1\n", "\n")]'
mut remote stderrleak 'H3 badxml' '[("\"$OUT/classes.txt\" 2>\"$OUT/classes.err\" <<", "\"$OUT/classes.txt\" 2>&3 <<")]'
mut remote notuneid 'H3 notuneid' '[("[ -d \"$C/$TUNE/$TUNEID\" ] || stop \"no G18_02b_00_000 tune dir under a flavour\"", ":")]'
mut remote notuneidxml 'H3 emptytuneid' '[("grep -q \"^\\./$TUNEID/\" \"$OUT/list.$f\" || stop \"no xml file under G18_02b_00_000\"", ":")]'
mut remote maxdepth 'H7' '[("find . -type f -name \x27*.xml\x27", "find . -maxdepth 2 -type f -name \x27*.xml\x27")]'
mut remote noshaguard 'H6e' '[("[[ $h =~ ^[0-9a-f]{64}$ ]] && printf \x27%s\x27 \"$h\"", "printf \x27%s\x27 \"$h\""), ("    s=$(hsh \"$C/$TUNE/$x\") || stop \"card sha256 failed\"\n    [ -n \"$s\" ] || stop \"card sha256 failed\"\n", "    s=$(hsh \"$C/$TUNE/$x\") || stop \"card sha256 failed\"\n")]'
mut remote nosymcheck 'H5' '[("[ \"$r\" = 0 ] && stop \"sealed path is a symlink\"", ":")]'
mut remote nouse 'H5 ' '[("[ \"$r\" = 0 ] && stop \"card-probe dir exists (single use)\"", ":")]'
mut remote notimeoutL 'H9 hang at .test -L' '[("pt test -L \"$SEAL\"; r=$?", "test -L \"$SEAL\"; r=$?")]'
mut remote notimeoutmk 'H9 hang at .mkdir [^ ]*fdbias-v3e-g1802b-20261201.:' '[("  pt mkdir \"$SEAL\"; r=$?", "  mkdir \"$SEAL\" 2>/dev/null; r=$?")]'
mut remote notimeoutraw 'H9 hang at .touch' '[("pt touch \"$OUT/raw.log\"; r=$?", "touch \"$OUT/raw.log\"; r=$?")]'
mut remote timeoutok 'H9' '[("[ \"$r\" = 124 ] && stop \"pscratch timeout creating the card-probe dir\"", ":")]'
mut remote oldoutdir 'H10' '[("OUT=$SEAL/card-probe-r2 ", "OUT=$SEAL/card-probe ")]'
mut remote anyflavour 'H1' '[("FLAVRE=\x27^Linux64bit\\+3\\.10-2\\.17-[a-z0-9]+-prof$\x27", "FLAVRE=\x27^Linux64bit\x27")]'
mut remote nodiffer 'H3 differ' '[("then differ=1;", "then differ=0;")]'
mut remote nocopy 'H1' '[("cp \"$C/$TUNE/$x\" \"$OUT/cards/$f/$x\"", "true")]'
mut remote copyspline 'H1' '[("  say \"4 xsec $XSEC/$(sn \"$x\") sha256 $s\"", "  cp \"$X/$x\" \"$OUT/\"; say \"4 xsec $XSEC/$(sn \"$x\") sha256 $s\"")]'
mut remote sizeleak 'H1' '[("  say \"4 xsec $XSEC/$(sn \"$x\") sha256 $s\"", "  say \"4 xsec $XSEC/$(sn \"$x\") size $z sha256 $s\"")]'
mut remote nosizes 'H1' '[("printf \x27%s  %s  xsec %s\\n\x27 \"$z\" \"$s\" \"$x\" >> \"$OUT/sizes.txt\"", "true")]'
mut remote nopycheck 'H6' '[("command -v python3 >/dev/null || stop \"python3 not found\"", ":")]'
mut remote noclasscheck 'H3 noclass' '[("[ \"$k\" -ge 1 ] || stop \"no class parameter found\"", ":")]'
mut remote noxsecdir 'H3 noxsec' '[("[ -d \"$X\" ] || stop \"no genie_xsec spline dir\"", "mkdir -p \"$X\"")]'
mut remote notunedir 'H3 notune' '[("[ -d \"$C/$TUNE\" ] || stop \"no G18_02b config dir under a flavour\"", ":")]'
mut remote pyfailok 'H3 badxml' '[("[ $? = 0 ] || stop \"class extraction failed (details in the sealed raw log)\"", ":")]'
mut connect noenvu 'H8' '[("\x27env -u FDBIAS_V3E_TEST_ROOT -u BASH_ENV bash --norc --noprofile -s\x27", "\x27bash -s\x27")]'
mut connect nobashenv 'H8' '[(" -u BASH_ENV bash --norc --noprofile -s\x27", " bash --norc --noprofile -s\x27")]'
mut connect nogocheck 'H8' '[("[ \"$GO\" = \"$HAVE\" ] || { echo \"REFUSED: GO sha $GO != card-remote.sh $HAVE\" >&2; exit 3; }", ":")]'
mut connect noalive 'H8' '[(" -o ServerAliveInterval=10 -o ServerAliveCountMax=3", "")]'
mut connect nowallkill 'H8' '[("kill -TERM \"$SPID\" 2>/dev/null && echo", "true && echo")]'
mut connect wallraise 'H8' '[("[ \"$CARD_CONNECT_WALL\" -lt \"$WALL\" ] && WALL=$CARD_CONNECT_WALL", "WALL=$CARD_CONNECT_WALL")]'
mut connect nooutcheck 'H8' '[("[ ! -e \"$OUT\" ] || { echo \"REFUSED: $OUT exists\" >&2; exit 3; }", ":")]'
echo "MUTANTS $N; not killed by their target: $SURV; anchor errors: $ERR"
[ "$SURV" = 0 ] && [ "$ERR" = 0 ]
