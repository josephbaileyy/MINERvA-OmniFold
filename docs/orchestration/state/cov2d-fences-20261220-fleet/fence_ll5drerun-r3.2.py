"""cov2d fence (part B) of ens-build's LL5D rerun package, read-only, from git objects. Rev 2 (2026-12-16, for
DIR-GO-LL5D-SUBSET-SMOKE-20261216 at M' = the #2232 merge): M is argv (it was the constant 7301ac57), M must be on
origin/main, the launcher pin is ens-build's e6d5974d (was 4a9dcb66), and the output is COUNT-ONLY (rev 1 printed the
protected entry beside each ABOVE INFO row and listed every literal; rev 2 prints relation counts, and a literal that
is or is under a protected path prints as <PROTECTED-HIT>). The checks are rev 1's (cbf50a17):
Package: ll5d-launch-20261209/ at M. Every NERSC path literal in every package file (read-*/ and mutants* excluded:
reports, not code), with $P/ and ${P}/ expanded to /pscratch/sd/j/josephrb, vs the 36 protected paths (sha-checked) +
the union of cov2d_protected_paths at origin/main: EQUAL/UNDER = STOP; ABOVE (deeper than the user root) = INFO count.
/global/cfs literals: counted by file (login x CFS is banned).
usage: python3 -I -B fence_ll5drerun.py M"""
import hashlib, json, re, subprocess, sys
R = "/home/agent/wt-cov2d"
D = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209"
CON_SHA = "b7c50dfcdb5d4afaa1ed8e2644967c1454dfdfcc2cb0e59d8c696d5f54f00b3a"   # rev 3.2 fixed readback launcher #2356 (M >= 8151b2aa, DIR-GO-LL5D-SUPPLEMENT-REFRESH-20261220); was ace86a90 (r3.1, M 3a564cc6)
if len(sys.argv) != 2 or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
    print("RESULT: STOP (usage: fence_ll5drerun.py M)")
    sys.exit(2)
M = sys.argv[1]
def git(*a): return subprocess.run(["git", "-C", R, *a], capture_output=True, check=True).stdout
main = git("rev-parse", "origin/main").decode().strip()
ok = True
onmain = subprocess.run(["git", "-C", R, "merge-base", "--is-ancestor", M, "origin/main"]).returncode == 0
print("M", M, "main", main, "| M on origin/main", onmain); ok &= onmain
lsha = hashlib.sha256(git("show", M + ":" + D + "/connect_ll5d.sh")).hexdigest()
print("connect_ll5d.sh", lsha, "OK" if lsha == CON_SHA else "MISMATCH (want %s)" % CON_SHA); ok &= lsha == CON_SHA
t = git("show", main + ":docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/cov2d_protected_listing.py").decode()
blk = re.search(r'PROTECTED = """\\\n(.*?)"""', t, re.S).group(1)
prot = [l.strip() for l in blk.splitlines() if l.strip() and not l.startswith("#")]
print("protected", len(prot), "block sha", hashlib.sha256(blk.encode()).hexdigest()[:8]); ok &= len(prot) == 36
u = set()
for f in git("grep", "-l", "cov2d_protected_paths", main, "--", "*.json").decode().split():
    try: d = json.loads(git("show", f))
    except Exception: continue
    def w(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "cov2d_protected_paths" and isinstance(v, list): u.update(x for x in v if isinstance(x, str))
                w(v)
        elif isinstance(o, list):
            for v in o: w(v)
    w(d)
allp = sorted((set(prot) | u) - {"${EXACT_COV2D_INPUT_PATHS_FROM_RUN_LANE}"})
files = [f for f in git("ls-tree", "-r", "--name-only", M, D + "/").decode().split()
         if not re.search(r"/(read-[^/]*|mutants[^/]*)(/|$)", f[len(D):])]
print("package files read:", len(files))
P = "/pscratch/sd/j/josephrb"
lits, cfs = {}, []
for f in files:
    try: s = git("show", M + ":" + f).decode()
    except UnicodeDecodeError: continue
    s2 = re.sub(r'\$\{?P\}?/', P + "/", s)
    for m in re.findall(r'(/(?:pscratch|global|dvs_ro)/[^\s"\'`),;:|\]}<>]*)', s2):
        m = m.rstrip(".")
        lits.setdefault(m, set()).add(f[len(D) + 1:])
        if m.startswith("/global/cfs") or m.startswith("/dvs_ro/cfs"): cfs.append((f[len(D) + 1:], m))
def rel(a, b):
    if a == b: return "EQUAL"
    if a.startswith(b.rstrip("/") + "/"): return "UNDER"
    if b.startswith(a.rstrip("/") + "/"): return "ABOVE"
print("distinct NERSC literals:", len(lits))
stop = sorted({(rel(p, q), p, q) for p in lits for q in allp if rel(p, q) in ("EQUAL", "UNDER")})
info = sorted({(rel(p, q), p, q) for p in lits for q in allp if rel(p, q) == "ABOVE" and p.count("/") > 4})
hit = {p for _, p, _ in stop}
safe = lambda p: "<PROTECTED-HIT>" if p in hit else p
sk = {}
for r_, p, q in stop: sk[r_] = sk.get(r_, 0) + 1
print("EQUAL/UNDER a protected path:", "none" if not stop else "%d %s in %d file(s): %s" % (
    len(stop), sk, len({f for p in hit for f in lits[p]}), sorted({f for p in hit for f in lits[p]})[:6])); ok &= not stop
print("ABOVE a protected path, deeper than the user root (INFO): %d relation(s), %d literal(s): %s" % (
    len(info), len({p for _, p, _ in info}), sorted({p for _, p, _ in info})))
print("CFS literals: %d in %d file(s): %s" % (len(set(cfs)), len({f for f, _ in cfs}), sorted({f for f, _ in cfs})))
print("all literals:")
for p in sorted(lits): print("  %s  [%s]" % (safe(p), ", ".join(sorted(lits[p]))))
print("RESULT:", "CLEAR" if ok else "STOP")
sys.exit(0 if ok else 1)
