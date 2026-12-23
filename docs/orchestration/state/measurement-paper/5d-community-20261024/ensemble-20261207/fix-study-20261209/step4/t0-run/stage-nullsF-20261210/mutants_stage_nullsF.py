"""Mutants for the fs4 stage package: each is applied to a COPY of the package dir; the test must fail on each.
Usage: python3 -I mutants_stage_nullsF.py <repo> <commit-with-staging-20261208> <python>   (T_BASE: a private temp dir)

TEST-FIX-20261214: a BASELINE runs first, on an unmutated copy prepared exactly as the mutants are. It must pass, AND the
direct run's "Ran N" must equal the loader's countTestCases() (a class defined after the main block would otherwise go
unrun; KI 124/125). Either failure is BAD: exit 2 before any mutant. A skip census (DIR-RULING-POWER-SKIP-20261214,
fs4's slot-gate rule) runs the suite in the copy AND in the live package dir and records each skip as (test id,
reason): BAD if any skip is the power predicate's, or if the copy's skips differ from the live dir's. Off macOS the Driver tests skip (an already-run macOS
connect), so the driver mutants are NOT RUN there, with that reason, rather than counted. Exit 0 = baseline good and every
mutant run was killed; 1 = a mutant survived; 2 = BAD.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REPO, COMMIT, PY = sys.argv[1], sys.argv[2], sys.argv[3]
S, DR, T = "stage_nullsF_login.py", "fs4_stage_connect.sh", "test_stage_nullsF.py"
M = [
 ("flags drops O_NOATIME", S, "return os.O_RDONLY | na | os.O_NOFOLLOW", "return os.O_RDONLY | os.O_NOFOLLOW"),
 ("no python check", S, "    if tuple(sys.version_info[:3]) != PY_WANT:\n", "    if False:\n"),
 ("namespace any name", S, 're.fullmatch(r"fs4-stage-[0-9]{8}", name)', 're.fullmatch(r".*", name)'),
 ("namespace no realpath", S, "and real == ROOTS[0] + \"/\" + name", "and True"),
 ("pass1 no size check", S, "if not st.S_ISREG(s.st_mode) or s.st_size != size:\n            end(9, \"%s/%s: mode", "if not st.S_ISREG(s.st_mode):\n            end(9, \"%s/%s: mode"),
 ("resume trusts a final", S, "            if got != sha:\n                end(1, \"%s exists", "            if False:\n                end(1, \"%s exists"),
 ("no final-dir listing check", S, "    if names != sorted(b[0] for b in NULLSF):", "    if False:"),
 ("table sha changed", S, "124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8b", "124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8c"),
 ("atime check dropped", S, "            if after.st_atime_ns != before.st_atime_ns:", "            if False:"),
 ("unguarded unlink", S, "        guarded_unlink(part, made)\n        copied += 1", "        os.unlink(part)\n        copied += 1"),
 ("driver no sha check", DR, '[ "$got" = "$SCRIPT_SHA" ] ||', 'true ||'),
 ("driver no DONE check", DR, '[[ $last == "FS4-STAGE-NULLSF DONE files=4 bytes=157927 "* ]] ||', 'true ||'),
 ("driver token family", DR, "^ACK-COV2D-FS4STAGE-", "^ACK-COV2D-"),
 ("driver no OUTDIR check", DR, '[ ! -e "$OUTDIR" ] ||', 'true ||'),
 ("driver sends the original", DR, '"$RCMD" < "$SNAP/s.py"', '"$RCMD" < "$SCRIPT"'),
]
DRIVER_TESTS_RUN = sys.platform == "darwin"


def prepare(base, f=None, a=None, b=None):
    """a copy of the package files, with one mutation applied; the connect's SCRIPT_SHA follows a mutated login (the test
    points the connect copy at the copy's login itself, from the committed SCRIPT= line)"""
    d = tempfile.mkdtemp(dir=base)
    for x in (S, DR, T):
        shutil.copy(os.path.join(HERE, x), d)
    if f:
        p = os.path.join(d, f)
        t = open(p).read()
        if t.count(a) != 1:
            raise SystemExit("BAD: the mutant's text occurs %d times in %s" % (t.count(a), f))
        open(p, "w").write(t.replace(a, b))
    if f == S:
        dp = os.path.join(d, DR)
        dt = re.sub(r"(?m)^SCRIPT_SHA=.*$", "SCRIPT_SHA=" + hashlib.sha256(open(os.path.join(d, S), "rb").read()).hexdigest(),
                    open(dp).read())
        open(dp, "w").write(dt)
    return d


def run(d):
    return subprocess.run([PY, "-I", os.path.join(d, T), REPO, COMMIT], capture_output=True, text=True,
                          env=dict(os.environ), timeout=900)


POWER_SKIP = "power predicate refuses"
CENSUS_CODE = """
import json, os, sys, unittest
d = sys.argv[3]; sys.argv = ["t", sys.argv[1], sys.argv[2]]; sys.path.insert(0, d)
import test_stage_nullsF as t
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
n = len(flat(suite))
with open(os.devnull, "w") as dn:
    sys.stdout = dn
    r = unittest.TextTestRunner(stream=dn, verbosity=0).run(suite)
    sys.stdout = sys.__stdout__
print(json.dumps({"loader": n, "skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ok": r.wasSuccessful()}))
"""


def census(d):
    """(loader count, {(test id, skip reason)}) for the suite in dir d, or (None, why) if it failed"""
    c = subprocess.run([PY, "-I", "-c", CENSUS_CODE, REPO, COMMIT, d], capture_output=True, text=True,
                       env=dict(os.environ), cwd=d, timeout=900)
    try:
        j = json.loads(c.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return None, "rc %d %s" % (c.returncode, c.stderr.strip()[-300:])
    if c.returncode or not j["ok"]:
        return None, "rc %d ok %s" % (c.returncode, j["ok"])
    return j["loader"], {tuple(x) for x in j["skipped"]}


base = os.environ["T_BASE"]
d = prepare(base)
try:
    r = run(d)
    ran = re.findall(r"(?m)^Ran (\d+) tests? in ", r.stderr)
    seen, copy_skips = census(d)
finally:
    shutil.rmtree(d)
if r.returncode != 0:
    tail = [l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    print("BASELINE BAD: the unmutated suite fails (rc %d): %s" % (r.returncode, tail[:3] or r.stderr.strip()[-300:]))
    sys.exit(2)
if seen is None:
    print("BASELINE BAD: the copy's census failed: %s" % copy_skips)
    sys.exit(2)
if len(ran) != 1 or ran[0] != str(seen):
    print("BASELINE BAD: the direct run ran %s tests, the loader finds %r" % (ran, seen))
    sys.exit(2)
live_n, live_skips = census(HERE)
if live_n is None:
    print("BASELINE BAD: the live package dir's census failed: %s" % live_skips)
    sys.exit(2)
power = sorted(i for i, m in copy_skips | live_skips if POWER_SKIP in m)
if power:
    print("BASELINE BAD: %d test(s) skip on the power predicate: %s" % (len(power), power[:3]))
    sys.exit(2)
if copy_skips != live_skips:
    print("BASELINE BAD: the copy's skips differ from the live dir's: extra %s, missing %s"
          % (sorted(copy_skips - live_skips)[:3], sorted(live_skips - copy_skips)[:3]))
    sys.exit(2)
print("BASELINE PASS: rc 0, Ran %s = countTestCases %s (%s)" % (ran[0], seen, sys.platform), flush=True)
print("SKIP CENSUS: copy = live dir, %d skip(s), none the power predicate's: %s"
      % (len(copy_skips), sorted(i.rsplit(".", 1)[-1] for i, _ in copy_skips)), flush=True)
res = []
for name, f, a, b in M:
    if f == DR and not DRIVER_TESTS_RUN:
        res.append(("NOT RUN", name))
        print("NOT RUN", name, "(the Driver tests skip off macOS)", flush=True)
        continue
    d = prepare(base, f, a, b)
    try:
        r = run(d)
    finally:
        shutil.rmtree(d)
    v = "KILLED" if r.returncode != 0 else "SURVIVED"
    res.append((v, name))
    print(v, name, flush=True)
n = {v: sum(x == v for x, _ in res) for v in ("KILLED", "SURVIVED", "NOT RUN")}
print("SUMMARY: %d mutants, %d killed, %d survived, %d not run off macOS" % (len(res), n["KILLED"], n["SURVIVED"],
                                                                            n["NOT RUN"]))
sys.exit(1 if n["SURVIVED"] else 0)
