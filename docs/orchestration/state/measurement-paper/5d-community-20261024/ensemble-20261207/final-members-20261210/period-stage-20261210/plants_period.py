"""Plants for fence_period.py: each edits a COPY of the package (temp tree) and must give NOT CLEAR with the wanted text.
usage: plants_period.py REPO SPEC_COMMIT PROT"""
import hashlib, os, re, shutil, subprocess, sys, tempfile
REPO, C, PROT = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["fence_period.py", "stage_periods_login.py", "meta_ls.sh", "period_stage_connect.sh"]
def run(edits, commit=C, prot=PROT, repin=True):
    with tempfile.TemporaryDirectory(dir=os.environ.get("T_BASE")) as td:
        os.mkdir(td + "/period-stage"); os.mkdir(td + "/fs4-stage-nullsF")
        shutil.copy(os.path.join(HERE, "../fs4-stage-nullsF/stage_nullsF_login.py"), td + "/fs4-stage-nullsF/")
        for f in FILES: shutil.copy(os.path.join(HERE, f), td + "/period-stage/")
        for f, a, b in edits:
            p = td + "/" + f; t = open(p).read(); assert t.count(a) == 1, (f, a); open(p, "w").write(t.replace(a, b))
        if repin:   # a planted script edit is re-pinned in the driver, so gate 2 alone does not catch it
            d = td + "/period-stage/period_stage_connect.sh"; t = open(d).read()
            for k, f in (("SCRIPT_SHA", "stage_periods_login.py"), ("META_SHA", "meta_ls.sh")):
                h = hashlib.sha256(open(td + "/period-stage/" + f, "rb").read()).hexdigest()
                t = re.sub(r"(?m)^%s=[0-9a-f]{64}$" % k, "%s=%s" % (k, h), t)
            open(d, "w").write(t)
        r = subprocess.run([sys.executable, "-I", td + "/period-stage/fence_period.py", REPO, commit, prot], capture_output=True, text=True)
        return r.returncode, r.stdout
S = "period-stage/stage_periods_login.py"
PL = [
 ("baseline", [], None),
 ("table sha edited", [(S, '"a52b8069e6b92eddcab003507dde67d1fb84c5cb5d6f4abe4f25680fcf37f1ef"', '"b52b8069e6b92eddcab003507dde67d1fb84c5cb5d6f4abe4f25680fcf37f1ef"')], "spec table"),
 ("bkg swapped for MP-1 lat_zero_bkg", [(S, 'SRC = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps"', 'SRC = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/lateral"')], "check_ALL.json"),
 ("D moved", [(S, 'D = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods"', 'D = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-period"')], "spec D"),
 ("S on a protected tree", [(S, 'S = "/pscratch/sd/j/josephrb/period-stage-20261210"', 'S = "/pscratch/sd/j/josephrb/s5p-20260926/bank_detector/period-stage-20261210"')], "UNDER"),
 ("tar md5 off record", [(S, '"51e7492bd4631add73e330c51238ffec"', '"61e7492bd4631add73e330c51238ffec"')], "TAR_MD5"),
 ("member changed", [(S, 'MEMBER = "pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/ALL/5b_ALL_b-_j-.npz"', 'MEMBER = "pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/ALL/5b_ALL_b+_j-.npz"')], "tape tar/member"),
 ("carried stage_one edited", [(S, "            if after.st_atime_ns != before.st_atime_ns:", "            if False:")], "carried block"),
 ("meta reads a protected file", [("period-stage/meta_ls.sh", 'ls -la --time-style=full-iso "$D"', 'ls -la --time-style=full-iso /pscratch/sd/j/josephrb/s5p-20260926/bank_detector')], "EQUAL"),
 ("RCMD timeout raised", [("period-stage/period_stage_connect.sh", "timeout -k 10 900 env -i", "timeout -k 10 9000 env -i")], "RCMD"),
]
bad = 0
for name, ed, want in PL:
    rc, out = run(ed)
    last = out.splitlines()[-1] if out else ""
    ok = (rc == 0 and last == "RESULT: CLEAR") if want is None else (rc == 3 and want in out and last.startswith("RESULT: NOT CLEAR"))
    bad += not ok; print("%s %-36s rc=%d %s" % ("OK  " if ok else "MISS", name, rc, last))
rc, out = run([], repin=False); print("OK   unpinned baseline (pins current)" if rc == 0 else "MISS pins"); bad += rc != 0
rc, out = run([(S, "PY_WANT = (3, 6, 15)", "PY_WANT = (3, 6, 16)")], repin=False); ok = rc == 3 and "SCRIPT_SHA" in out
print("%s script edited, driver NOT re-pinned rc=%d" % ("OK  " if ok else "MISS", rc)); bad += not ok
rc, out = run([], commit="origin/main"); ok = rc == 3; print("%s spec commit without the spec rc=%d" % ("OK  " if ok else "MISS", rc)); bad += not ok
t = tempfile.NamedTemporaryFile("w", delete=False); t.write("".join(open(PROT).readlines()[:35])); t.close()
rc, out = run([], prot=t.name); os.unlink(t.name); ok = rc == 3 and "35 lines" in out; print("%s prot 35 lines rc=%d" % ("OK  " if ok else "MISS", rc)); bad += not ok
print("PLANTS: %s (%d problems)" % ("ALL TRIPPED" if not bad else "MISSES", bad))
sys.exit(1 if bad else 0)
