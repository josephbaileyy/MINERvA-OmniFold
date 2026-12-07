"""Targeted mutants of the run2 listing package, run on a temp copy outside the tree, baseline first.

    python3 -I -B mutants_ibucovf_run2_list.py <this folder>
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

SRC = sys.argv[1]
PY, SH, T = "ibucovf_run2_list.py", "ibucovf_run2_list.sh", "test_ibucovf_run2_list.py"
M = [
 ("py", "realpath check dropped", 'if not stat.S_ISDIR(st.st_mode) or os.path.realpath(root) != root:', 'if not stat.S_ISDIR(st.st_mode):'),
 ("py", "root fstat check dropped", '    if (fs.st_dev, fs.st_ino) != (st.st_dev, st.st_ino):\n        os.close(fd)\n        raise', '    if False:\n        os.close(fd)\n        raise'),
 ("py", "O_NOFOLLOW dropped", 'DFLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW', 'DFLAGS = os.O_RDONLY | os.O_DIRECTORY'),
 ("py", "path open, not dir_fd", 'cfd = os.open(name, DFLAGS, dir_fd=fd)', 'cfd = os.open(p, DFLAGS)'),
 ("py", "symlinks followed", 's = os.lstat(name, dir_fd=fd)', 's = os.stat(name, dir_fd=fd)'),
 ("py", "walk under() dropped", '        if not under(p, root):\n            raise SystemExit("REFUSED: %r is not under %s" % (p, root))', '        pass'),
 ("py", "link pushed on stack", '        if k == "d":\n            n["dirs"] += 1', '        if k in "dl":\n            n["dirs"] += 1'),
 ("py", "file opened in walk", '            k = kind(s.st_mode)', '            k = kind(s.st_mode)\n            if k == "f":\n                open(p, "rb").close()'),
 ("py", "readlink failure keeps E row", '            err_row(out, p, e)\n            continue\n        row', '            err_row(out, p, e)\n            target = "?"\n        row'),
 ("py", "check under() dropped", '            if not under(p, root):\n                raise SystemExit("REFUSED: a listed path', '            if False:\n                raise SystemExit("REFUSED: a listed path'),
 ("py", "check ERR under() dropped", '            if p != root and not under(p, root):', '            if False:'),
 ("py", "check XDEV listed-dir dropped", '        if p not in dirs:\n            raise SystemExit("REFUSED: an XDEV', '        if False:\n            raise SystemExit("REFUSED: an XDEV'),
 ("py", "check xdev END count dropped", '    rows = [len(seen), kinds.get("d", 0), len(errs), len(xdev)]\n    if [int(x) for x in end[1:5]] != rows:', '    rows = [len(seen), kinds.get("d", 0), len(errs)]\n    if [int(x) for x in end[1:4]] != rows:'),
 ("py", "check ROOT fields dropped", 'if len(r) != 5 or r[0] != "ROOT" or r[1] != root or not all(num(x) for x in r[2:]):', 'if len(r) < 2 or r[0] != "ROOT" or r[1] != root:'),
 ("py", "check isdigit for num", 'return x != "" and all("0" <= c <= "9" for c in x)', 'return x.isdigit()'),
 ("py", "check parse not wrapped", '    except (ValueError, IndexError) as e:', '    except ZeroDivisionError as e:'),
 ("py", "check repeat dropped", '            if p in seen:\n                raise', '            if False:\n                raise'),
 ("py", "check orphan dropped", '        if os.path.dirname(p) not in dirs:', '        if False:'),
 ("py", "check END count dropped", '    if [int(x) for x in end[1:5]] != rows:', '    if False:'),
 ("py", "check single-END dropped", 'if not lines[-1].startswith("END\\t") or sum(l.startswith("END\\t") for l in lines) != 1:', 'if not lines[-1].startswith("END\\t"):'),
 ("sh", "GO sha check dropped", '[ "$SELF" = "$GOSHA" ] || { echo "REFUSED: this script is $SELF, not the GO\'s $GOSHA"; exit 3; }', 'true'),
 ("sh", "token lock check dropped", '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }', 'true'),
 ("sh", "launch_by check dropped", '    || { echo "REFUSED: the window lock has no single launch_by_utc still in the future"; exit 3; }', '    || true'),
 ("sh", "check-only connects", '[ "$FLAG" = --check-only ] && exit 0', 'true'),
 ("sh", "local wall dropped", 'caffeinate -i /usr/bin/perl -e \'alarm shift; exec @ARGV or exit 127\' "$SSH_WALL_S" \\\n    "$SSH"', 'caffeinate -i "$SSH"'),
]


def run(d):
    return subprocess.run([sys.executable, "-I", "-B", T], cwd=d, capture_output=True, text=True,
                          timeout=600).returncode


with tempfile.TemporaryDirectory() as base:
    b = os.path.join(base, "baseline")
    shutil.copytree(SRC, b)
    rc0 = run(b)
    print("baseline rc", rc0)
    if rc0 != 0:
        sys.exit("the baseline fails: no mutant result means anything")
    killed = 0
    for i, (f, name, a, c) in enumerate(M):
        d = os.path.join(base, "m%02d" % i)
        shutil.copytree(SRC, d)
        fn = os.path.join(d, PY if f == "py" else SH)
        t = open(fn).read()
        assert t.count(a) == 1, (name, t.count(a))
        open(fn, "w").write(t.replace(a, c))
        if f == "py":   # re-pin so the driver tests see only the intended change
            h = hashlib.sha256(open(os.path.join(d, PY), "rb").read()).hexdigest()
            s = open(os.path.join(d, SH)).read()
            open(os.path.join(d, SH), "w").write(re.sub(r"^PY_SHA=[0-9a-f]{64}$", "PY_SHA=" + h, s, flags=re.M))
        k = run(d) != 0
        killed += k
        print("%-32s %s" % (name, "KILLED" if k else "SURVIVED"))
    print("killed %d of %d" % (killed, len(M)))
