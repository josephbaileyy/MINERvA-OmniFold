"""Mutation driver for cov2d_status.sh: each mutant is one exact-string replacement (the old string must occur exactly
once) in a temp copy, run by test_cov2d_status.sh. KILLED iff the test exits non-zero with its last line
"SOME FAILED (N)"; any other non-zero exit is an ERROR. Declared mutants are listed with the reason and not run.
Exit 0 iff every run mutant is killed.  Usage: python3 -I mutate_cov2d_status.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
L = "cov2d_status.sh"
FILES = [L, "test_cov2d_status.sh", "cov2d_ssh_gate.py"]
MUTANTS = [
    ("argument count not checked", '[ $# -eq 3 ] || [ $# -eq 4 ] || die', ': || die'),
    ("4th argument not checked", '[ "$4" = --qos ] || die "the 4th argument must be --qos"; ', ''),
    ("token grammar loosened", '[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]]', '[[ $TOKEN =~ ^ACK-COV2D- ]]'),
    ("job id grammar loosened", '[[ $IDS =~ ^[0-9]{1,12}(,[0-9]{1,12}){0,19}$ ]]', '[[ $IDS =~ ^[0-9,]+ ]]'),
    ("21 ids allowed", '(,[0-9]{1,12}){0,19}$', '(,[0-9]{1,12}){0,20}$'),
    ("test variables honoured without COV2D_TEST=1", '} && die "test variables set without COV2D_TEST=1"', '} && :'),
    ("COV2D_TEST_WALL alone not refused", ' || [ -n "${COV2D_TEST_WALL:-}" ]', ''),
    ("symlinked lock accepted", '[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || die', '[ -f "$LOCK" ] || die'),
    ("token on any line of a block", 'if (l[1] == t)', 'if (index($0, t "\\n") || l[1] == t)'),
    ("a token twice accepted", 'END { exit c != 1 }', 'END { exit c < 1 }'),
    ("zero reserve not checked", '/usr/bin/grep -cx \'reserve=cpu=0 gpu=0 pscratch=0 cfs=0\')" = 1 ]', '/usr/bin/grep -c \'reserve=\')" -ge 0 ]'),
    ("zero reserve matched as a substring", "/usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0'", "/usr/bin/grep -c 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0'"),
    ("relative OUTDIR accepted", "case $OUTDIR in /*) ;; *) die \"OUTDIR '$OUTDIR' is not absolute\" ;; esac", ':'),
    ("OUTDIR characters not checked", "[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die", ': || die'),
    ("dot components accepted", "case \"/$OUTDIR/\" in */./*|*/../*) die", "case \"/$OUTDIR/\" in */.x/*) die"),
    ("existing OUTDIR accepted", '[ -e "$OUTDIR" ] || [ -L "$OUTDIR" ] && die "OUTDIR $OUTDIR exists"\nmkdir "$OUTDIR" || die',
     'mkdir -p "$OUTDIR" || die'),
    ("dangling-symlink OUTDIR accepted", '[ -e "$OUTDIR" ] || [ -L "$OUTDIR" ] && die', '[ -e "$OUTDIR" ] && die'),
    ("squeue for every user", 'squeue --me -o "%i|%j|%P', 'squeue -o "%i|%j|%P'),
    ("the qos query always run", 'if [ "$2" = 1 ]; then echo "== sacctmgr', 'if true; then echo "== sacctmgr'),
    ("the qos query never run", 'if [ "$2" = 1 ]; then echo "== sacctmgr', 'if false; then echo "== sacctmgr'),
    ("ids not passed to sacct", 'sacct -X -P -j "$1"', 'sacct -X -P -j "${1%%,*}"'),
    ("an extra remote read", 'echo "== end"\'', 'cat /etc/hostname 2>&1\necho "== end"\''),
    ("ControlPath not set", '/usr/bin/ssh -o ControlPath=none -o BatchMode=yes', '/usr/bin/ssh -o BatchMode=yes'),
    ("watchdog does not kill the connect", '>> "$OUT"; kill "$pid"; }', '>> "$OUT"; }'),
    ("connect rc not gated", '[ "$rc" = 0 ] || ok=0', ':'),
    ("header not gated", "ids='\"$IDS\"' qos='\"$QOS\"'$' \"$OUT\")\" = 1 ] || ok=0", "ids='\"$IDS\"' qos='\"$QOS\"'$' \"$OUT\")\" -ge 0 ] || ok=0"),
    ("local wall not gated", "/usr/bin/grep -q '^LOCAL WALL' \"$OUT\" && ok=0", ':'),
    ("end marker not gated", "[ \"$(/usr/bin/grep -cx '== end' \"$OUT\")\" = 1 ] || ok=0", ':'),
    ("section list not gated", '[ "$secs" = "$want" ] || ok=0', ':'),
    ("section count not gated", "[ \"$(/usr/bin/grep -c '^== rc ' \"$OUT\")\" = \"$(printf", "[ 1 = 1 ] || [ \"$(printf"),
    ("a query's rc not gated", "/usr/bin/grep '^== rc ' \"$OUT\" | /usr/bin/grep -qvx '== rc 0' && ok=0", ':'),
]
DECLARED = [
    ("set -o noclobber removed", "OUTDIR is created by mkdir just before, so status.txt cannot pre-exist; equivalent"),
    ("the wall grammar check removed", "WALL is 120 outside test mode; in test mode the tests set it; equivalent for the real connect"),
]


def main():
    killed, bad = 0, []
    src = open(os.path.join(HERE, L)).read()
    scratch = os.environ.get("TMPDIR") or tempfile.gettempdir()
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"ERROR {name}: the old string occurs {src.count(old)} times"); bad.append(name); continue
        with tempfile.TemporaryDirectory(dir=scratch) as td:
            for f in FILES:
                shutil.copy2(os.path.join(HERE, f), os.path.join(td, f))
            with open(os.path.join(td, L), "w") as fh:
                fh.write(src.replace(old, new))
            try:
                r = subprocess.run(["bash", os.path.join(td, "test_cov2d_status.sh")], env={**os.environ, "TMPDIR": td},
                                   capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
                rc, last = r.returncode, (r.stdout.strip().splitlines() or [""])[-1]
            except subprocess.TimeoutExpired:
                rc, last = "timeout", ""
        if rc not in (0, "timeout") and re.fullmatch(r"SOME FAILED \(\d+\)", last):
            killed += 1; print(f"KILLED {name}")
        elif rc != 0:
            print(f"ERROR {name}: rc {rc}, last line {last!r}"); bad.append(name)
        else:
            print(f"SURVIVED {name}"); bad.append(name)
    for name, why in DECLARED:
        print(f"DECLARED {name}: {why}")
    print(f"total {len(MUTANTS)} run, killed {killed}; declared {len(DECLARED)}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
