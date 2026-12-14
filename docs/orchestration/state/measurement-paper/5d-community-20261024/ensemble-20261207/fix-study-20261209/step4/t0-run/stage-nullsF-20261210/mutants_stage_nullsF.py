"""Mutants for the fs4 stage package: each is applied to a COPY of the package dir; the test must fail on each.
Usage: python3 -I mutants_stage_nullsF.py <repo> <commit-with-staging-20261208> <python>   (T_BASE: a private temp dir)

TEST-FIX-20261214: a BASELINE runs first, on an unmutated copy prepared exactly as the mutants are. It must pass, AND the
direct run's "Ran N" must equal the loader's countTestCases() (a class defined after the main block would otherwise go
unrun; KI 124/125). Either failure is BAD: exit 2 before any mutant. Off macOS the Driver tests skip (an already-run macOS
connect), so the driver mutants are NOT RUN there, with that reason, rather than counted. Exit 0 = baseline good and every
mutant run was killed; 1 = a mutant survived; 2 = BAD.
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile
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


def loader_count(d):
    code = ("import sys, unittest; d = sys.argv[3]; sys.argv = ['t', sys.argv[1], sys.argv[2]]; sys.path.insert(0, d); "
            "import test_stage_nullsF as t; print(unittest.defaultTestLoader.loadTestsFromModule(t).countTestCases())")
    c = subprocess.run([PY, "-I", "-c", code, REPO, COMMIT, d], capture_output=True, text=True, env=dict(os.environ),
                       cwd=d, timeout=300)
    return c.returncode, c.stdout.strip(), c.stderr.strip()[-300:]


base = os.environ["T_BASE"]
d = prepare(base)
try:
    r = run(d)
    ran = re.findall(r"(?m)^Ran (\d+) tests? in ", r.stderr)
    crc, seen, cerr = loader_count(d)
finally:
    shutil.rmtree(d)
if r.returncode != 0:
    tail = [l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    print("BASELINE BAD: the unmutated suite fails (rc %d): %s" % (r.returncode, tail[:3] or r.stderr.strip()[-300:]))
    sys.exit(2)
if crc != 0 or not seen.isdigit() or len(ran) != 1 or ran[0] != seen:
    print("BASELINE BAD: the direct run ran %s tests, the loader finds %r (rc %d) %s" % (ran, seen, crc, cerr))
    sys.exit(2)
print("BASELINE PASS: rc 0, Ran %s = countTestCases %s (%s)" % (ran[0], seen, sys.platform), flush=True)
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
