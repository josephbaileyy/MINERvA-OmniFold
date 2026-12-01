#!/bin/bash
# Mutants for card-remote.sh: each mutates a COPY (the reviewed file is never edited), runs harness-card.sh on the copy,
# and counts as KILLED only if a FAIL falls inside its target case regex. Exact-count replacement: a mutant whose
# anchor is not found exactly once is an ERROR, never a pass. Exit 0 only if every mutant is killed by its target.
# Equivalent, so left out: `mkdir "$OUT"` -> `mkdir -p` (the single-use check just before it refuses an existing dir;
# the mutant "nouse" removes that check and is killed by H5).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
SURV=0; ERR=0; N=0
mut() {  # mut <name> <target-case regex> <python list of (old, new) pairs>
  local name=$1 target=$2 pairs=$3; N=$((N+1))
  cp "$HERE/card-remote.sh" "$W/m.sh"
  if ! python3 -I - "$W/m.sh" "$pairs" <<'PY'
import sys, ast
p = sys.argv[1]; t = open(p).read()
for old, new in ast.literal_eval(sys.argv[2]):
    if t.count(old) != 1:
        sys.exit("anchor count %d: %r" % (t.count(old), old[:60]))
    t = t.replace(old, new)
open(p, "w").write(t)
PY
  then echo "MUTANT $name: ERROR (anchor)"; ERR=$((ERR+1)); return; fi
  bash "$HERE/harness-card.sh" "$W/m.sh" > "$W/h.out" 2>&1
  local tf of; tf=$(grep '^  FAIL ' "$W/h.out" | grep -c -E "$target"); of=$(grep '^  FAIL ' "$W/h.out" | grep -v -c -E "$target")
  if [ "$tf" -ge 1 ]; then echo "MUTANT $name: KILLED by its target ($tf target case(s) failing; $of other)"
  else echo "MUTANT $name: SURVIVED ($of other failing)"; SURV=$((SURV+1)); fi
}
mut printvalue 'H2' '[("print(\"NON-CLASS-VALUE %s %s\" % (rel, n))", "print(\"NON-CLASS-VALUE %s %s %s\" % (rel, n, v))"), ("NON-CLASS-VALUE) say \"3 NON-CLASS-VALUE $b $c\" ;;", "NON-CLASS-VALUE) say \"3 NON-CLASS-VALUE $b $c $d\" ;;")]'
mut allparams 'H1' '[("if e.get(\"type\") != \"alg\":", "if False:")]'
mut looseclass 'H2' '[("CLS = re.compile(r\"^genie::[A-Za-z][A-Za-z0-9_]*(/[A-Za-z0-9_.+-]+)?$\")", "CLS = re.compile(r\".+\")")]'
mut nosymcheck 'H5' '[("[ ! -L \"$SEAL\" ] || stop \"sealed path is a symlink\"", ":")]'
mut nouse 'H5 ' '[("[ ! -e \"$OUT\" ] || stop \"card-probe dir exists (single use)\"", ":")]'
mut anyflavour 'H1' '[("grep -E \x27^Linux64bit\\+3\\.10-2\\.17-[a-z0-9]+-prof$\x27", "grep -E \x27^Linux64bit\x27")]'
mut nodiffer 'H3 differ' '[("then differ=1;", "then differ=0;")]'
mut nocopy 'H1' '[("cp \"$C/$TUNE/$x\" \"$OUT/cards/$f/$x\"", "true")]'
mut copyspline 'H1' '[("  say \"4 xsec $XSEC/$x size $z sha256 $s\"", "  cp \"$X/$x\" \"$OUT/\"; say \"4 xsec $XSEC/$x size $z sha256 $s\"")]'
mut noseal 'H[1-4]' '[("exec 1>>\"$OUT/raw.log\" 2>&1\n", "\n"), ("cp \"$C/$TUNE/$x\" \"$OUT/cards/$f/$x\"", "cp -v \"$C/$TUNE/$x\" \"$OUT/cards/$f/$x\"")]'
mut nopycheck 'H6' '[("command -v python3 >/dev/null || stop \"python3 not found\"", ":")]'
mut noclasscheck 'H3 noclass' '[("[ \"$k\" -ge 1 ] || stop \"no class parameter found\"", ":")]'
mut noxsecdir 'H3 noxsec' '[("[ -d \"$X\" ] || stop \"no genie_xsec $REL/NULL/$XSEC\"", "mkdir -p \"$X\"")]'
mut notunedir 'H3 notune' '[("[ -d \"$C/$TUNE\" ] || stop \"no $TUNE under $f/GENIE-Generator/config\"", ":")]'
mut pyfailok 'H3 badxml' '[("[ $? = 0 ] || stop \"class extraction failed (details in the sealed raw log)\"", ":")]'
mut stderrleak 'H3 badxml' '[("\"$OUT/classes.txt\" 2>\"$OUT/classes.err\" <<", "\"$OUT/classes.txt\" 2>&3 <<")]'
echo "MUTANTS $N; not killed by their target: $SURV; anchor errors: $ERR"
[ "$SURV" = 0 ] && [ "$ERR" = 0 ]
