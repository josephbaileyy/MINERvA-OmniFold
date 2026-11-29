"""Spot check of ten hand-made guard mutants (not a full mutation run). Each mutant is applied to a copy of this
package in OUT_DIR/mN, the wrapper's helper pin is updated to the mutated helper so the mutant reaches its guard, and
the named test class runs. KILLED means that class failed.

usage: python3 -I -B receipts/mutants_spot.py OUT_DIR   (run from the package directory; OUT_DIR must not exist)
"""
import hashlib, os, shutil, subprocess, sys

S = sys.argv[1]
os.mkdir(S)
here = os.getcwd()
MUTS = [
 ("re1f_remote.py", "        if st2.st_atime_ns != st.st_atime_ns:\n", "        if False:\n", "Remote"),
 ("re1f_remote.py", "    if st.st_uid != uid:\n", "    if False:\n", "Remote"),
 ("re1f_remote.py", "    flags = os.O_RDONLY | noatime | os.O_NOFOLLOW\n", "    flags = os.O_RDONLY | noatime\n", "Remote"),
 ("re1f_verify.py", "        if s != pins[n]:\n", "        if False:\n", "Verify"),
 ("re1f_verify.py", "        if not (is_hex64(a) and a == b):\n", "        if not is_hex64(a):\n", "Verify"),
 ("re1f_verify.py", "        if r[\"atime_before\"] != r[\"atime_after\"]:\n", "        if False:\n", "Verify"),
 ("re1f_fetch.sh", '[ "$left" -gt 1800 ]', '[ "$left" -gt 600 ]', "Wrapper"),
 ("re1f_fetch.sh", '&& [ "$hit" = 0 ] || refuse 5', '|| refuse 5', "Wrapper"),
 ("re1f_fetch.sh", '[ "$qrc" -eq 0 ] || refuse 5', 'true || refuse 5', "Wrapper"),
 ("re1f_fetch.sh", 'mkdir "$OUT" || refuse 3', 'mkdir -p "$OUT" || refuse 3', "Wrapper"),
]
killed = 0
for i, (f, a, b, cls) in enumerate(MUTS):
    d = os.path.join(S, "m%d" % i)
    shutil.copytree(here, d, ignore=shutil.ignore_patterns("receipts"))
    p = os.path.join(d, f)
    t = open(p).read()
    assert t.count(a) == 1, (f, a)
    open(p, "w").write(t.replace(a, b))
    if f != "re1f_fetch.sh":
        w = os.path.join(d, "re1f_fetch.sh")
        wt = open(w).read()
        var = {"re1f_remote.py": "REMOTE_SHA", "re1f_verify.py": "VERIFY_SHA"}[f]
        old = [l for l in wt.splitlines() if l.startswith(var + "=")][0]
        open(w, "w").write(wt.replace(old, "%s=%s" % (var, hashlib.sha256(open(p, "rb").read()).hexdigest())))
    r = subprocess.run([sys.executable, "-I", "-B", "test_re1f.py", cls], cwd=d, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT)
    tail = r.stdout.decode().strip().splitlines()[-1]
    killed += r.returncode != 0
    print("m%d %s %r -> %s (%s)" % (i, f, a.strip(), "KILLED" if r.returncode else "SURVIVED", tail))
print("killed %d of %d" % (killed, len(MUTS)))
sys.exit(0 if killed == len(MUTS) else 1)
