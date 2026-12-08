"""Mutants of make_new_pins rev 2: one exact substitution in a temp copy, then test_make_new_pins.py. BASELINE first."""
import os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
ENV = dict(os.environ, MNV_REPO=REPO,
           STAGE_TABLES=os.path.join(HERE, os.pardir, "staging-20261208", "tables", "stage-tables.json"))
M = [
    ("P1 old pins digest not bound", '("pins", a.expect_old_pins_sha256), ', ''),
    ("P2 pins<->manifest link dropped", 'need(old_pins.get("manifest_sha256") == sha(old_man), "the old pins', 'need(True, "the old pins'),
    ("P3 detector count not asserted", 'need(len(pd) == N_DET_PINNED,', 'need(True or len(pd) == N_DET_PINNED,'),
    ("P4 duplicate manifest path allowed", 'need(m.group(3) not in seen,', 'need(True,'),
    ("P5 malformed manifest line allowed", 'need(m is not None, f"manifest line {i} is malformed', 'need(True, f"manifest line {i} is malformed'),
    ("P6 receipt DONE not required", 'need(last is not None and last.startswith("ENS-STAGE-C DONE "),', 'need(True,'),
    ("P7 receipt garbage line allowed", 'need(len(t) == 5 and t[0] == "RECEIPT",', 'need(len(t) != 5 or t[0] == "RECEIPT",'),
    ("P8 duplicate receipt row allowed", 'need(path not in rows,', 'need(True,'),
    ("P9 row outside stage root allowed", 'need(under(p, root) and p != root, f"receipt row', 'need(True, f"receipt row'),
    ("P10 protected relation dropped", 'need(not under(p, q) and not under(q, p),', 'need(True,'),
    ("P11 canonical check dropped", 'need(p.startswith("/") and p == os.path.normpath(p) and "//" not in p and p != "/",', 'need(True,'),
    ("P12 disjointness dropped", 'need(nb != nd and not under(nb, nd) and not under(nd, nb),', 'need(True,'),
    ("P13 staged sha not compared", 'need(st["sha256"] == rec["sha256"] and st["size"] == rec["size"],', 'need(st["size"] == rec["size"],'),
    ("P14 unpinned staged not required", 'need(st is not None, f"{new_path} (listed', 'need(True, f"{new_path} (listed'),
    ("P15 manifest re-key as text replace of all occurrences", '            p, n = nbb + p[len(obb):], n + 1', '            p, n = p.replace(obb, nbb), n + 1'),
    ("P16 out-exists check dropped", '        if a.out.exists() or a.out.is_symlink():\n            raise Refused', '        if False:\n            raise Refused'),
    ("P17 tmp dir not renamed (written in place)", 'tmp = Path(f"{a.out}.tmp.{os.getpid()}")', 'tmp = a.out'),
]
def trial(old=None, new=None):
    d = tempfile.mkdtemp(prefix="mnpmut-")
    try:
        for x in ("make_new_pins.py", "test_make_new_pins.py"):
            shutil.copy(os.path.join(HERE, x), d)
        if old is not None:
            s = open(d + "/make_new_pins.py").read()
            if s.count(old) != 1:
                return "NOT-APPLIED (%d)" % s.count(old)
            open(d + "/make_new_pins.py", "w").write(s.replace(old, new))
        r = subprocess.run([sys.executable, "-B", d + "/test_make_new_pins.py"], capture_output=True, text=True, timeout=600, env=ENV)
        f = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\S+)", r.stderr, re.M)))
        return "PASS" if r.returncode == 0 else "KILLED by " + ", ".join(f[:3])
    finally:
        shutil.rmtree(d)
DECLARED = {"P15": 'equivalent: replace() differs from the prefix substitution only for a path holding the old-bank prefix twice, which no manifest path does (checked: 0 of 783 lines)'}
b = trial(); print("BASELINE", b)
if b != "PASS": sys.exit(2)
k = dcl = 0
for name, old, new in M:
    v = trial(old, new)
    tag = name.split()[0]
    if v == "PASS" and tag in DECLARED:
        v = "SURVIVED (declared: %s)" % DECLARED[tag]; dcl += 1
    print("%-50s %s" % (name, v)); k += v.startswith("KILLED")
print("mutants=%d killed=%d declared_survivors=%d undeclared=%d" % (len(M), k, dcl, len(M) - k - dcl))
sys.exit(0 if k + dcl == len(M) else 1)
