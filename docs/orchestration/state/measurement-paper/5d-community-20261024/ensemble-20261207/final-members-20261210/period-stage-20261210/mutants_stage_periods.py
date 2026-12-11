"""(dropped: "tar size not checked" survives by design - the md5 check over the whole tar implies the size.)\nMutants of stage_periods_login.py: each copy (temp dir) must make test_stage_periods.py fail. Baseline must pass."""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = open(os.path.join(HERE, "stage_periods_login.py")).read()
M = [
 ("D-exists check dropped", "    if os.path.lexists(D):\n        end(9,", "    if False:\n        end(9,"),
 ("tar md5 not checked", "    if h.hexdigest() != TAR_MD5:", "    if False:"),
 ("member sha not checked", "            if h.hexdigest() != want:\n                end(1, \"tar member", "            if False:\n                end(1, \"tar member"),
 ("partial re-hash skipped", "        got = rehash(parts[n], size)\n        if got != sha:", "        got = sha\n        if got != sha:"),
 ("inode check before link dropped", "        if not same(os.lstat(parts[n]), made[n]):", "        if False:"),
 ("receipt re-hash dropped", "        if got != sha or st.S_IMODE(f.st_mode) != 0o444:", "        if False:"),
 ("D made before the copies", "    for d in (S, S + \"/.partial\"):\n        own_dir(d)", "    os.mkdir(D, 0o750)\n    for d in (S, S + \"/.partial\"):\n        own_dir(d)"),
 ("hsi stdin inherited", "stdin=subprocess.DEVNULL,\n", "\n"),
 ("receipt mtime from the source", "print(\"RECEIPT\\t%s\\t%d\\t%d\\t%s\" % (p, f.st_size, f.st_mtime_ns, got)", "print(\"RECEIPT\\t%s\\t%d\\t%d\\t%s\" % (p, f.st_size, os.stat(SRC + '/lat_ALL.npz').st_mtime_ns, got)"),
 ("listing not checked", "    if names != sorted(b[0] for b in FILES):", "    if False:"),
 ("DONE word changed", "end(0, \"files=3 bytes=%d\" % TOTAL)", "end(0, \"files=3 bytes=%d \" % TOTAL)"),
]
def run(text):
    with tempfile.TemporaryDirectory(dir=os.environ.get("T_BASE")) as td:
        p = os.path.join(td, "m.py"); open(p, "w").write(text)
        r = subprocess.run([sys.executable, "-I", "-W", "ignore", os.path.join(HERE, "test_stage_periods.py")], capture_output=True, text=True,
                           env=dict(os.environ, T_SCRIPT=p))
        return r.returncode
bad = 0
b = run(SRC); print("baseline rc=%d %s" % (b, "OK" if b == 0 else "BROKEN")); bad += b != 0
for name, a, c in M:
    if SRC.count(a) != 1: print("ANCHOR", name, SRC.count(a)); bad += 1; continue
    rc = run(SRC.replace(a, c)); print("%s %s rc=%d" % ("KILLED  " if rc else "SURVIVED", name, rc)); bad += rc == 0
print("MUTANTS: %d, survivors+problems %d" % (len(M), bad))
