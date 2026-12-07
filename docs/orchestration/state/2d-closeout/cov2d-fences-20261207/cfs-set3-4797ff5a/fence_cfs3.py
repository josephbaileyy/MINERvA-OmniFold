"""cov2d fence of set 3: the CFS copy of bank_sweep_5d_bkgaware (connect_cfs_set3.sh + cfs_set3_copy.py +
check_vs_listing_set3.py at the merge commit). Full read/write set, taken from the files (not a diff against an earlier run).

Set 3 differs from set 1 by design: its 701 sources ARE the cov2d-protected path 11 (prot.txt line 11), read under the
rev 3.1 lift by read_noatime only (carried byte-identical from eadd05eb), every atime compared to pass 1, a move rc 7.
So the fence classifies instead of requiring "no relation":
 INTENDED   the 701 source files UNDER path 11 (and nothing else protected); SRC_DIR EQUAL path 11, lstat'ed and
            realpath'ed only, never listed.
 GATED      every other relation of every other path: DEST (listed through its descriptor), DEST_PARENT (lookup), the
            python env, the dotfiles and binaries, the ancestors (realpath lstats them), the union of
            cov2d_protected_paths, and the atime-named files at M.
 LOCAL      launcher + script + check (checkout), the listing (checkout), ~/.cov2d/window.lock, the cert, pmset, the
            earlier OUTs under ~/cov2d-data/cfs-set3/ (read by the check), the new OUT, ssh config/keys.
usage: fence_cfs3.py <M sha> <cfs_set3_copy.py> <connect_cfs_set3.sh> <check_vs_listing_set3.py>"""
import ast, json, re, subprocess, sys
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, SCRIPT, LAUNCHER, CHECK = sys.argv[1:5]
prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt") if l.strip()]
assert len(prot) == 36
P11 = prot[10]
st = open(SCRIPT).read(); lt = open(LAUNCHER).read(); ct = open(CHECK).read()
SRC = re.search(r'^SRC_DIR = "([^"]+)"', st, re.M).group(1)
DP = re.search(r'^DEST_PARENT = "([^"]+)"', st, re.M).group(1)
DEST = DP + "/" + re.search(r'^DEST = DEST_PARENT \+ "/([^"]+)"', st, re.M).group(1)
m = re.search(r"^FILES = (\[.*?^\])", st, re.M | re.S)
FILES = ast.literal_eval(m.group(1))
names = [r[0] for r in FILES]
assert len(FILES) == 701 and len(set(names)) == 701 and all("/" not in n for n in names), "FILES is not 701 plain names"
srcs = [SRC + "/" + n for n in names]
PY = re.search(r'(/global/homes/\S+/bin/python3)', lt).group(1)
ENV = PY.rsplit("/bin/", 1)[0]
HOME = "/global/homes/j/josephrb"
print("M:", MAIN)
print("path 11:", P11)
print("SRC_DIR:", SRC, "| EQUAL path 11:", SRC == P11)
print("DEST:", DEST, "| python:", PY)
# how the script touches the sources and SRC_DIR
listdirs = re.findall(r'os\.(?:listdir|scandir|walk)\(([^)]*)\)', st)
print("listing calls in the script:", listdirs)
opens = re.findall(r'os\.open\(([^,]+),', st)
print("os.open first arguments:", opens)
src_opens = [o for o in opens if o.strip() not in ("path", "n", "t", "DEST", "LOCK_NAME", "part")]
rn = re.findall(r'read_noatime\(([^,)]+)', st)
print("read_noatime callers' first arguments:", rn)
real = re.findall(r'os\.path\.realpath\(([^)]*)\)', st)
print("realpath calls:", real)
checks = {
    "SRC_DIR is path 11": SRC == P11,
    "the only listing is of the DEST descriptor": listdirs == ["dfd"],
    "no glob/walk/scandir": not re.search(r"\bglob\b|fnmatch|os\.walk|scandir", st),
    "os.open targets are path (in open_noatime), DEST, or names under the DEST descriptor": src_opens == [],
    "read_noatime is called only on src (plus its own def)": sorted(set(rn)) == ["path", "src"],
    "realpath only of SRC_DIR and DEST_PARENT": sorted(real) == ["DEST_PARENT", "SRC_DIR"],
    "the check runs nothing and connects nowhere (no subprocess/socket/system/popen/exec)": not re.search(r"subprocess|socket|os\.system|popen|os\.exec|import ssl|urllib|http", ct),
}
for k, v in checks.items():
    print("  %-90s %s" % (k, "OK" if v else "FAILS"))
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q: h.append(("EQUAL", r, q))
            elif under(r, q): h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r): h.append(("PROTECTED-UNDER", r, q))
    return h
# INTENDED: each source is UNDER path 11 and has no other relation
sr = rel(prot, srcs)
src_bad = [h for h in sr if not (h[0] == "UNDER-PROTECTED" and h[2] == P11)]
print("sources (701) vs 36: %d UNDER path 11 (intended); other relations: %s" % (
    sum(1 for h in sr if h[0] == "UNDER-PROTECTED" and h[2] == P11), src_bad or "none"))
dr = rel(prot, [SRC])
dir_bad = [h for h in dr if not (h[0] == "EQUAL" and h[2] == P11)]
print("SRC_DIR vs 36 (lookup only):", [h[0] for h in dr], "| other than EQUAL path 11:", dir_bad or "none")
print("protected paths under SRC_DIR other than path 11 (never listed; a source among them is in the 701):",
      [q for q in prot if under(q, SRC) and q != SRC] or "none")
# GATED: everything else
remote_read = [DEST, PY, ENV, ENV + "/lib", HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile",
               "/usr/bin/timeout", "/usr/bin/env", "/usr/bin/nice"]
lookup_only = [DP, HOME]
hits = rel(prot, remote_read)
lk = [h for h in rel(prot, lookup_only) if h[0] != "PROTECTED-UNDER"]
anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in remote_read + lookup_only + [SRC] for i in range(1, len(p.strip("/").split("/")))})
ah = [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"]
inside = [q for q in prot if under(q, DEST) or under(q, ENV)]
print("vs 36, other remote read set (%d):" % len(remote_read), hits or "none")
print("vs 36, lookup-only %s (gating EQUAL/UNDER):" % lookup_only, lk or "none")
print("vs 36, ancestors (%d; lstat by path, never listed; gating EQUAL/UNDER):" % len(anc), ah or "none")
print("protected paths under DEST or the python env:", inside or "none")
files = subprocess.run(["git", "-C", REPO, "grep", "-l", "cov2d_protected_paths", MAIN, "--", "*.json"], capture_output=True, text=True).stdout.split()
union = set()
def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "cov2d_protected_paths" and isinstance(v, list): union.update(x for x in v if isinstance(x, str))
            walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
for fn in files:
    try: walk(json.loads(subprocess.run(["git", "-C", REPO, "show", fn], capture_output=True, check=True).stdout))
    except ValueError: print("unparsed json:", fn)
print("union at M %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
U = sorted(union)
u_src = [h for h in rel(U, srcs) if not (h[0] == "UNDER-PROTECTED" and h[2] == P11)]
u_dir = [h for h in rel(U, [SRC]) if not (h[0] == "EQUAL" and h[2] == P11)]
uh = rel(U, remote_read) + [h for h in rel(U, anc + lookup_only) if h[0] != "PROTECTED-UNDER"]
ul = [u for u in U if under(u, DEST) or under(u, ENV)]
print("vs union: sources other than UNDER path 11:", u_src or "none", "| SRC_DIR other than EQUAL:", u_dir or "none",
      "| rest:", uh or "none", "| under DEST/env:", ul or "none")
# atime-named files at M: which of them name set 3's paths. Tokens are path-shaped (bare names like cv.npz are generic).
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
dname = SRC.rsplit("/", 1)[1]; destn = DEST.rsplit("/", 1)[1]
th = {}
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    if dname in t: th.setdefault("path11:" + dname, []).append(path)
    if destn in t: th.setdefault("DEST:" + destn, []).append(path)
print("atime-named files at M:", len(at))
for k, v in sorted(th.items()):
    print("  token %s: %d file(s)" % (k, len(v)))
    for p in v: print("    " + p)
dest_named = th.get("DEST:" + destn, [])
print("atime-named files naming DEST (gating):", dest_named or "none")
print("atime-named files naming path 11: expected (they record the very atimes this run keeps; a move is rc 7 here and"
      " exit 1 in the check); listed above for the record")
bad = [k for k, v in checks.items() if not v] or src_bad or dir_bad or hits or lk or ah or inside or u_src or u_dir or uh or ul or dest_named
print("FENCE", "CLEAR (intended: 701 files UNDER path 11 by read_noatime; SRC_DIR EQUAL path 11, lookup only)" if not bad else "NOT CLEAR: %s" % (bad,))
sys.exit(0 if not bad else 3)
