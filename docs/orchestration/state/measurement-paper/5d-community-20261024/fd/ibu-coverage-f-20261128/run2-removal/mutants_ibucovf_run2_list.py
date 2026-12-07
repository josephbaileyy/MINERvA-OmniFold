import hashlib, os, shutil, subprocess, sys, tempfile
SRC = sys.argv[1]
PY, SH, T = "ibucovf_run2_list.py", "ibucovf_run2_list.sh", "test_ibucovf_run2_list.py"
M = [
 ("py", "realpath check dropped", 'if not stat.S_ISDIR(st.st_mode) or os.path.realpath(root) != root:', 'if not stat.S_ISDIR(st.st_mode):'),
 ("py", "symlinks followed", 's = ent.stat(follow_symlinks=False)', 's = ent.stat(follow_symlinks=True)'),
 ("py", "walk under() dropped", '            if not under(p, root):\n                raise SystemExit("REFUSED: %r is not under %s" % (p, root))', '            pass'),
 ("py", "link pushed on stack", '            if k == "d":\n                dirs += 1', '            if k in "dl":\n                dirs += 1'),
 ("py", "file opened in walk", '            k = kind(s.st_mode)', '            k = kind(s.st_mode)\n            if k == "f":\n                open(p, "rb").close()'),
 ("py", "check under() dropped", '            if not under(p, root):\n                raise SystemExit("REFUSED: a listed path', '            if False:\n                raise SystemExit("REFUSED: a listed path'),
 ("py", "check repeat dropped", '            if p in seen:\n                raise', '            if False:\n                raise'),
 ("py", "check orphan dropped", '        if os.path.dirname(p) not in dirs:', '        if False:'),
 ("py", "check END count dropped", '    if len(end) != 5 or [int(end[1]), int(end[2]), int(end[3])] != [len(seen), kinds.get("d", 0), len(errs)]:', '    if len(end) != 5:'),
 ("py", "check single-END dropped", 'if not lines[-1].startswith("END\\t") or sum(l.startswith("END\\t") for l in lines) != 1:', 'if not lines[-1].startswith("END\\t"):'),
 ("sh", "GO sha check dropped", '[ "$SELF" = "$GOSHA" ] || { echo "REFUSED: this script is $SELF, not the GO\'s $GOSHA"; exit 3; }', 'true'),
 ("sh", "token lock check dropped", '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }', 'true'),
 ("sh", "launch_by check dropped", '    || { echo "REFUSED: the window lock has no single launch_by_utc still in the future"; exit 3; }', '    || true'),
 ("sh", "check-only connects", '[ "$FLAG" = --check-only ] && exit 0', 'true'),
]
def run(d):
    return subprocess.run([sys.executable, "-I", "-B", T], cwd=d, capture_output=True, text=True, timeout=300).returncode
with tempfile.TemporaryDirectory() as base:
    b = os.path.join(base, "baseline"); shutil.copytree(SRC, b)
    print("baseline rc", run(b)); 
    killed = 0
    for i, (f, name, a, c) in enumerate(M):
        d = os.path.join(base, "m%02d" % i); shutil.copytree(SRC, d)
        fn = os.path.join(d, PY if f == "py" else SH); t = open(fn).read()
        assert t.count(a) == 1, (name, t.count(a)); open(fn, "w").write(t.replace(a, c))
        if f == "py":   # re-pin so the driver tests see only the intended change
            h = hashlib.sha256(open(os.path.join(d, PY), "rb").read()).hexdigest()
            s = open(os.path.join(d, SH)).read(); import re
            open(os.path.join(d, SH), "w").write(re.sub(r"^PY_SHA=[0-9a-f]{64}$", "PY_SHA=" + h, s, flags=re.M))
        rc = run(d); k = rc != 0; killed += k
        print("%-28s %s" % (name, "KILLED" if k else "SURVIVED"))
    print("killed %d of %d" % (killed, len(M)))
