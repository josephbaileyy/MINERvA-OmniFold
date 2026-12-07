"""cov2d fence of tier3-design's IBUCOV-F run-2 removal, phase 1 (ibucovf_run2_remove.sh + ibucovf_run2_remove_payload.py
at the commit given in argv). Read and write set, taken from the code at that commit, not from the request text:
 REMOTE (saul login node): sshd + login shell (home dotfiles); env -i, timeout, nice, ionice; /usr/bin/python3 3.6 and its
   stdlib; the payload: lstat + realpath of ROOT (lstats every ancestor), ROOT opened O_DIRECTORY|O_NOFOLLOW, then for
   each manifest row its parent directories opened by name from ROOT's descriptor without following a link, the
   entry lstat'ed and unlinked or rmdir'ed by descriptor. No directory is listed and no regular file is opened. ROOT
   itself is rmdir'ed only when the manifest's last row is "." (this fence requires that no such row exists).
 LOCAL: the package folder, ~/.cov2d/window.lock (read), the cert, pmset/ioreg, python, the OUT.
usage: fence_run2remove.py <commit>   (exit 0 CLEAR, 3 NOT CLEAR)"""
import ast, base64, hashlib, json, re, subprocess, sys, zlib
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
M = sys.argv[1]
PKG = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/run2-removal/"
       "package/")
# the shas tier3-design stated in its fence request (2026-12-07); each is compared to the bytes at M
STATED = {"ibucovf_run2_remove.sh": "8074f6ed89bc7266c5f76d13a4645bd595707e1fb9335e7e2bd62afcd49839f7",
          "ibucovf_run2_remove_payload.py": "124e289c90fd192514c505a8f512c2461bfea1a57584bb9fa5d9dde892a8184e",
          "REMOVAL-MANIFEST.tsv": "e61d9361bb6c6da0f64602262144ba505f1ab684d60190c1b6fef8293ccddee0",
          "HELD.tsv": "6e446b4b5b189488306e7de5bb416ae3e2544225079d331becf570b1c5af2d40"}
# cov2d's six planned sources (set 2's one; the small tape job's five), all under ROOT/stage/
MINE = ["stage/runEventLoopOmniFold_MEFHC_universes_full.root", "stage/data_5721000.root", "stage/data_5731000.root",
        "stage/libRooUnfold.so", "stage/flux_integral_universes_MEFHC.root", "stage/g2r_map_uni-staged.npz"]
git = lambda *a: subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, check=True).stdout
show = lambda p: git("show", "%s:%s" % (M, p))
print("commit:", git("rev-parse", M).decode().strip())
b = {n: show(PKG + n) for n in STATED}
checks = {}
for n, want in STATED.items():
    got = hashlib.sha256(b[n]).hexdigest()
    print("  %-32s %s" % (n, got))
    checks["%s is the stated sha256" % n] = got == want
sh, py = b["ibucovf_run2_remove.sh"].decode(), b["ibucovf_run2_remove_payload.py"].decode()
ROOT = re.search(r'^ROOT = "([^"]+)"', py, re.M).group(1)
print("ROOT:", ROOT)
tree = ast.parse(py)
consts = {}
for node in ast.walk(tree):
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
            and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
        consts[node.targets[0].id] = node.value.value
def embedded(name):
    raw = zlib.decompress(base64.b64decode(consts[name + "_B64"]))
    return raw, consts[name + "_SHA256"]
mraw, msha = embedded("MANIFEST"); hraw, hsha = embedded("HELD")
checks["the payload's embedded manifest is REMOVAL-MANIFEST.tsv byte for byte, and its pin is that sha256"] = \
    mraw == b["REMOVAL-MANIFEST.tsv"] and msha == STATED["REMOVAL-MANIFEST.tsv"]
checks["the payload's embedded held list is HELD.tsv byte for byte, and its pin is that sha256"] = \
    hraw == b["HELD.tsv"] and hsha == STATED["HELD.tsv"]
lits = sorted({n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
               and n.value.startswith("/") and len(n.value) < 200})
print("absolute string constants in the payload:", lits)
checks["the payload's only absolute path constant is ROOT (or the separator)"] = set(lits) <= {ROOT, "/"}
checks["the payload never lists a directory or walks"] = not re.search(r"listdir|scandir|os\.walk|\bglob\b|fnmatch", py)
checks["the payload names no CFS or home path"] = "/global" not in py
checks["the driver: one ssh, to saul, the pinned payload on stdin, no CFS path"] = \
    sh.count("HOST=saul.nersc.gov") == 1 and sh.count('< "$PY"') == 1 and "/global/cfs" not in sh \
    and re.search(r'^PY_SHA=%s$' % STATED["ibucovf_run2_remove_payload.py"], sh, re.M) is not None
rows = [l.split("\t") for l in mraw.decode().splitlines()]
held = [l.split("\t") for l in hraw.decode().splitlines()]
plain = lambda r: not (r.startswith("/") or any(p in ("", ".", "..") for p in r.split("/")))
checks["every manifest row is kind f/l/d, a size, and a plain relative path"] = \
    all(len(r) == 3 and r[0] in "fld" and r[1].isdigit() and plain(r[2]) for r in rows)
rel_m = [r[2] for r in rows]; rel_h = {r[2] for r in held}
print("manifest rows: %d, %d B (f+l) | held rows: %d" % (len(rows), sum(int(r[1]) for r in rows if r[0] in "fl"),
                                                          len(held)))
checks["no '.' row: the root is not removed"] = "." not in rel_m
checks["no manifest path is held"] = not (set(rel_m) & rel_h)
under = lambda a, c: a == c or a.startswith(c.rstrip("/") + "/")
mine_hits = [(s, r) for s in MINE for r in rel_m if under(s, r)]
print("cov2d's six sources EQUAL to or UNDER a manifest path:", mine_hits or "none")
checks["none of cov2d's six sources is a manifest path or under one"] = not mine_hits
checks["each of cov2d's six sources is in HELD.tsv"] = all(s in rel_h for s in MINE)
s2 = None
try:
    s2py = show("docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/cfs-set2/cfs_set2_copy.py").decode()
    s2 = re.search(r'^SRC_DIR = "([^"]+)"', s2py, re.M).group(1) + "/" + \
        ast.literal_eval(re.search(r"^FILES = (\[.*?\])$", s2py, re.M).group(1))[0][0]
except subprocess.CalledProcessError:
    pass
print("set 2's source from cfs_set2_copy.py at the commit:", s2 or "(not on this commit)")
if s2:
    checks["set 2's source at the commit is ROOT/" + MINE[0]] = s2 == ROOT + "/" + MINE[0]
prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt") if l.strip()]
assert len(prot) == 36
files = git("grep", "-l", "cov2d_protected_paths", M, "--", "*.json").decode().split()
union = set()
def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "cov2d_protected_paths" and isinstance(v, list): union.update(x for x in v if isinstance(x, str))
            walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
for fn in files:
    try: walk(json.loads(git("show", fn)))
    except ValueError: print("unparsed json:", fn)
print("union at %s: %d entries / %d files; not in 36: %s" % (M[:8], len(union), len(files), sorted(union - set(prot))))
P = sorted(set(prot) | union)
HOME = "/global/homes/j/josephrb"
touched = [ROOT + "/" + r for r in rel_m]                       # removed: every relation gates
opened = [ROOT] + sorted({ROOT + "/" + "/".join(r.split("/")[:i]) for r in rel_m for i in range(1, r.count("/") + 1)})
opened += [HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile", "/usr/bin/python3", "/usr/lib64/python3.6",
           "/usr/bin/env", "/usr/bin/timeout", "/usr/bin/nice", "/usr/bin/ionice"]
lookup = ["/".join(ROOT.split("/")[:i]) for i in range(2, ROOT.count("/") + 1)] + [HOME]
def rel(cand, gate_down=True):
    h = []
    for x in cand:
        for q in P:
            if x == q: h.append(("EQUAL", x, q))
            elif under(x, q): h.append(("UNDER-PROTECTED", x, q))
            elif gate_down and under(q, x): h.append(("PROTECTED-UNDER", x, q))
    return h
ht = rel(touched); ho = rel(opened); hk = rel(lookup, gate_down=False)
print("vs the 36 + union, removed paths (%d; every relation gates):" % len(touched), ht or "none")
print("vs the 36 + union, opened dirs and files (%d; every relation gates):" % len(opened), ho or "none")
print("vs the 36 + union, lookup-only ancestors %s (EQUAL/UNDER gate):" % lookup, hk or "none")
ls = git("ls-tree", "-r", M).decode()
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
th = []
for sha, path in at:
    t = git("cat-file", "blob", sha).decode("utf-8", "replace")
    if "ibucov-f-run2" in t:
        th.append(path)
print("atime-named files at the commit: %d | naming ibucov-f-run2: %s" % (len(at), th or "none"))
for k, v in checks.items():
    print("  %-104s %s" % (k, "OK" if v else "FAILS"))
bad = [k for k, v in checks.items() if not v] or ht or ho or hk or th
print("FENCE", "CLEAR (no protected path removed, opened or looked up; cov2d's six sources are held)" if not bad
      else "NOT CLEAR: %s" % (bad,))
sys.exit(0 if not bad else 3)
