"""cov2d's fence for the fs4 T0-fix STAGE connect (ruling A). Usage:
  python3 -I fence_stage_nullsF.py <repo> <M> <pkg-dir>
Checks, against the committed records at M and cov2d's protected list (prot.txt, 36 paths) and the T0 entry's forbid
roots (the T0 full FENCE_OUT ffc3df52, section 5), that the package reads only the 4 F-null rho files the JSONs name,
writes only under a fresh fs4-stage-<date> directory under no forbid root and above/under no protected path, sends the
pinned bytes, and uses no mutating call outside its carried stage route. Prints RESULT: CLEAR or RESULT: NOT CLEAR."""
import hashlib, json, os, re, subprocess, sys

REPO, M, PKG = sys.argv[1], sys.argv[2], sys.argv[3]
PROT_FILE = os.path.expanduser("~/cov2d-ops/scratchpad-20261209/fence-fs2/prot.txt")
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
T0_FENCE = os.path.expanduser("~/cov2d-ops/scratchpad-20261210/fence-fs4-full/fence-out-fs4full-ce85acbe.txt")
T0_FENCE_SHA = "ffc3df52da9aa376e46f9b3a6e99358b40b2282cc7ad6b0aa57b04e126ed61a4"
READBAN = os.path.expanduser("~/cov2d-ops/readban-20261208.txt")
JSONS = "docs/orchestration/state/s5p/ratios/nullsF/null-%s-F.json"
READOUT = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/"
           "run-20261208T094415Z/READOUT.txt")
bad = []


def sha(b):
    return hashlib.sha256(b).hexdigest()


def show(p):
    return subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (M, p)], capture_output=True, check=True).stdout


def rel(a, b):
    """relation of path a to path b (strings, no filesystem): EQUAL, UNDER (a below b), ABOVE (a above b), or None"""
    a, b = a.rstrip("/"), b.rstrip("/")
    if a == b:
        return "EQUAL"
    if a.startswith(b + "/"):
        return "UNDER"
    if b.startswith(a + "/"):
        return "ABOVE"
    return None


def need(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        bad.append(msg)


m = subprocess.run(["git", "-C", REPO, "rev-parse", "--verify", M + "^{commit}"], capture_output=True, text=True,
                   check=True).stdout.strip()
print("M", m)
script_b = open(os.path.join(PKG, "stage_nullsF_login.py"), "rb").read()
driver = open(os.path.join(PKG, "fs4_stage_connect.sh")).read()
script = script_b.decode()
for f in ("stage_nullsF_login.py", "fs4_stage_connect.sh", "test_stage_nullsF.py", "mutants_stage_nullsF.py"):
    print("1. sha256 %s %s" % (sha(open(os.path.join(PKG, f), "rb").read()), f))
pin = re.findall(r"(?m)^SCRIPT_SHA=([0-9a-f]{64})$", driver)
need(pin == [sha(script_b)], "1. the driver pins the script's sha256 (%s)" % (pin[:1] or ["none"])[0][:16])
need(driver.count('"$RCMD" < "$SNAP/s.py"') == 1, "1. the driver sends the hashed snapshot on stdin")
rc = re.findall(r"(?m)^RCMD='([^']*)'$", driver)
need(rc == ["exec timeout -k 10 600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -"],
     "1. remote command: %s" % rc)

# 2. the table against the committed records at M
tb = json.loads(re.search(r"NULLSF = json\.loads\(r'''(.*?)'''\)", script).group(1))
const = dict(re.findall(r'(?m)^(S|SRC) = "([^"]*)"$', script))
roots = re.findall(r'(?m)^ROOTS = \("([^"]*)",\)$', script)
need(roots == ["/pscratch/sd/j/josephrb"], "2. ROOTS %s" % roots)
readout = show(READOUT).decode()
sizes = dict((os.path.basename(p), int(s)) for p, s in
             re.findall(r"(?m)^  (/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-[a-z_]+-F\.npz)  kind=file size=(\d+) ",
                        readout))
need(len(tb) == 4 and len(sizes) == 4, "2. 4 table rows, 4 READOUT size rows")
reads = []
for n, size, h in tb:
    g = re.fullmatch(r"rho-([a-z_]+)-F\.npz", n)
    j = json.loads(show(JSONS % g.group(1)))["rho_npz"] if g else {}
    p = const.get("SRC", "") + "/" + n
    reads.append(p)
    need(j.get("path") == p and j.get("sha256") == h and sizes.get(n) == size,
         "2. %s size %d sha256 %s == JSON %s + READOUT" % (n, size, h[:16], (j.get("sha256") or "")[:16]))
need(("TOTAL = %d" % sum(r[1] for r in tb)) in script, "2. TOTAL is the table's sum")

# 3. read set and 4. write set against the protected 36, the T0 forbid roots and the read ban
raw = open(PROT_FILE, "rb").read()
need(sha(raw) == PROT_SHA, "3. prot.txt is %s" % PROT_SHA[:16])
prot = [l.strip() for l in raw.decode().splitlines() if l.strip()]
t0 = open(T0_FENCE, "rb").read()
need(sha(t0) == T0_FENCE_SHA, "3. T0 FENCE_OUT is %s" % T0_FENCE_SHA[:16])
forbid = re.findall(r"(?m)^5\. forbid \(refusal root, string; realpath\(\)'d by the hook\) (\S+)", t0.decode())
ban = [l.split()[-1] for l in open(READBAN).read().splitlines() if l.startswith("/")]
print("3. %d protected, %d T0 forbid roots, %d active read-ban roots (readban-20261208: every entry is a comment; the .tape ban was lifted 12-08)" % (len(prot), len(forbid), len(ban)))
for p in reads:
    rp = [(q, rel(p, q)) for q in prot if rel(p, q)]
    need(not rp, "3. read %s vs protected: %s" % (p, rp or "-"))
    print("     vs T0 forbid roots:", [(q, rel(p, q)) for q in forbid if rel(p, q)] or "-")
need(const.get("SRC") == "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF", "3. SRC %s" % const.get("SRC"))
S = const.get("S", "")
need(re.fullmatch(r"/pscratch/sd/j/josephrb/fs4-stage-[0-9]{8}", S) is not None, "4. S %s" % S)
for name, lst in (("protected", prot), ("T0 forbid", forbid), ("read ban", ban)):
    hits = [(q, rel(S, q)) for q in lst if rel(S, q)]
    need(not hits, "4. write root %s vs %s: %s" % (S, name, hits or "-"))

# 5. static: the only mutating calls, and nothing that lists or opens outside the route
calls = sorted(set("%s(%s)" % c for c in re.findall(
    r"\bos\.(unlink|remove|rename|replace|rmdir|removedirs|link|symlink|mkdir|makedirs|chmod|fchmod|truncate|utime|"
    r"listdir|scandir|walk|open)\(([^)]*)\)", script)))
want = sorted({'fchmod(fd_out, 0o444)', 'link(part, final)', 'link(partial, $S/ratios/nullsF/<name>)',
               'listdir(S + "/.partial")', 'listdir(S + "/ratios/nullsF")', 'mkdir(p, 0o750)', 'unlink(path)',
               'open(src, fl)', 'open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)',
               'open(p, flags()'})   # the regex stops at the first ')'
need(calls == want, "5. calls %s" % ("== the route" if calls == want else sorted(set(calls) ^ set(want))))
need(not re.search(r"\b(shutil|subprocess|glob|pathlib|import os\.path)\b", script), "5. no shutil/subprocess/glob/pathlib")
need("return os.O_RDONLY | na | os.O_NOFOLLOW" in script, "5. reads open O_RDONLY|O_NOATIME|O_NOFOLLOW")
need(script.count("stage_one(fl, src, part, sha)") == 1 and "src, final = SRC + \"/\" + n" in script,
     "5. the only source opened is SRC/<table name>")
print("RESULT:", "CLEAR" if not bad else "NOT CLEAR (%d)" % len(bad))
sys.exit(0 if not bad else 3)
