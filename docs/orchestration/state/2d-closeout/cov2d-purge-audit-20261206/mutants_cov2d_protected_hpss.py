#!/usr/bin/env python3
"""Mutation driver for cov2d_protected_hpss.sh: one exact-string replacement per mutant in a temporary copy (the old
string must occur exactly once); the test runs against it (SRC=<copy>); KILLED iff the test exits non-zero.
Usage: python3 -I -B mutants_cov2d_protected_hpss.py"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "cov2d_protected_hpss.sh")
TEST = os.path.join(HERE, "test_cov2d_protected_hpss.py")
MUTANTS = [
    ("original opened without O_NOATIME", "fd = os.open(path, os.O_RDONLY | NA | os.O_NOFOLLOW)", "fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)"),
    ("original opened following links", "fd = os.open(path, os.O_RDONLY | NA | os.O_NOFOLLOW)", "fd = os.open(path, os.O_RDONLY | NA)"),
    ("atime not compared", "if ident(st1) != ident(st0) or st1.st_atime_ns != st0.st_atime_ns:", "if ident(st1) != ident(st0):"),
    ("protected check dropped", '  [ "$ok" = 1 ] || bail', '  true || bail'),
    ("realpath check dropped", '  [ "$rp" = "$f" ] || bail', '  true || bail'),
    ("protected list sha not checked", '[ "$s" = "$PROTECTED_SHA256" ] || bail', 'true || bail'),
    ("existing lane accepted", 'for x in "$LANE" "$LANE.partial"; do [ ! -e "$x" ] && [ ! -L "$x" ] || bail "$x exists"; done\n', ""),
    ("staged step failure ignored", "|| bail \"the staged copy step refused (see hpss.log); no HPSS write\"", "|| true"),
    ("tar made from the originals' tree", 'cd "$LANE/stage" || bail "cd stage"', 'cd "$P" || bail "cd stage"'),
    ("local tar listing not compared", '|| bail "the local tar does not list exactly the staged files"', '|| true'),
    ("quota not enforced", '[ $(( used + need )) -le "$quota" ] || bail', 'true || bail'),
    ("existing archive name accepted", '0) bail "$H already holds an archive name";;', '0) echo "ignored";;'),
    ("hsi put failure ignored", '[ "$r" -eq 0 ] || { echo "STOP: hsi put rc $r (any part name $TARP is left)"; fin 1; }', 'true'),
    ("hashverify ignored", '[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1', 'true'),
    ("retrieved tar cmp ignored", '|| { echo "STOP: the retrieved tar differs"; bad=1; }', '|| true'),
    ("final originals check ignored", '"$PY" -I -B -S - "$O/originals.json" > "$O/originals-after.txt" <<\'PYEOF\' || bad=1',
     '"$PY" -I -B -S - "$O/originals.json" > "$O/originals-after.txt" <<\'PYEOF\' || true'),
    ("rename failure ignored", '    echo "FAILED: the rename or its listing; see hsi-mv.log"; bad=1', '    echo "FAILED: the rename or its listing; see hsi-mv.log"'),
    ("renamed despite a failed check", 'if [ "$bad" -eq 0 ]; then\n  if hsi -q "mv $TARP $TAR"', 'if true; then\n  if hsi -q "mv $TARP $TAR"'),
]
# Declared expected survivors (not counted as failures): no harness can force them, or they remove one of two
# deliberately redundant checks. Each is listed with its reason in mutants-hpss.txt.
EXPECTED = [
    ("fstat not compared (a race between lstat and open)", "        if ident(os.fstat(fd)) != ident(st0):\n", "        if False:\n"),
    ("short read accepted (a file changing during the read)", "    if n != st0.st_size:\n", "    if False:\n"),
    ("non-regular original accepted (os.read of a directory raises; a FIFO would block: realpath and lstat run first)",
     "    if not stat.S_ISREG(st0.st_mode):\n", "    if False:\n"),
    ("extracted-member sha ignored (redundant: the retrieved tar is cmp'ed byte for byte first)",
     '( cd "$T/x" && sha256sum --strict -c "$O/staged.sha256" ) > "$O/retrieve.log" 2>&1 || bad=1',
     '( cd "$T/x" && sha256sum --strict -c "$O/staged.sha256" ) > "$O/retrieve.log" 2>&1 || true'),
    ("extracted count ignored (redundant with the cmp and the member sha)",
     '[ "$ne" -eq "$nf" ] && [ "$nall" -eq "$nf" ] || bad=1', 'true'),
]


def main():
    src = open(SRC).read()
    killed, bad = 0, []
    base = subprocess.run([sys.executable, "-I", "-B", TEST], capture_output=True, text=True)
    if base.returncode != 0:
        print("BASELINE FAILED"); print(base.stderr[-3000:]); return 2
    with tempfile.TemporaryDirectory() as td:
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print(f"ERROR {name}: old string occurs {src.count(old)} times"); bad.append(name); continue
            m = os.path.join(td, "cov2d_protected_hpss.sh")
            with open(m, "w") as fh:
                fh.write(src.replace(old, new))
            r = subprocess.run([sys.executable, "-I", "-B", TEST], env={**os.environ, "SRC": m}, capture_output=True, text=True)
            if r.returncode != 0:
                killed += 1; print("KILLED", name)
            else:
                print("SURVIVED", name); bad.append(name)
        for name, old, new in EXPECTED:
            if src.count(old) != 1:
                print(f"ERROR {name}: old string occurs {src.count(old)} times"); bad.append(name); continue
            m = os.path.join(td, "cov2d_protected_hpss.sh")
            with open(m, "w") as fh:
                fh.write(src.replace(old, new))
            r = subprocess.run([sys.executable, "-I", "-B", TEST], env={**os.environ, "SRC": m}, capture_output=True, text=True)
            print("EXPECTED-%s %s" % ("KILLED" if r.returncode != 0 else "SURVIVOR", name))
    print(f"total {len(MUTANTS)} killed {killed}; declared expected survivors {len(EXPECTED)}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
