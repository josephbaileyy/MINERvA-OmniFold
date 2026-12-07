"""cov2d fence of set 1: CFS copy of the twelve 2D per-playlist files (connect_cfs_set1.sh b7bc0a40 + cfs_set1_copy.py
a2ea1ede at 35d8d8ce). Full read/write set, taken from the two files (not a diff against an earlier run):
 LOCAL: launcher + script (the checkout), ~/.cov2d/window.lock (grep), ~/.ssh/nersc-cert.pub (ssh-keygen -L), pmset,
   OUT under ~/cov2d-data/cfs-set1/, ssh config/keys.
 REMOTE (saul login node): sshd runs the login shell (NERSC home dotfiles), then timeout/env/nice and root_6_28's
   python3 -I -B -S (its stdlib under the env); the script: lstat + realpath of each of the 12 sources (realpath lstats
   every component of SRC_DIR), O_NOATIME read of each source, lstat/realpath of DEST_PARENT, mkdir DEST, listdir DEST
   (its own new dir), writes under DEST. SRC_DIR is NEVER listed (grep below proves the only listdir is of DEST)."""
import json, re, subprocess, sys
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, SCRIPT, LAUNCHER = sys.argv[1], sys.argv[2], sys.argv[3]
prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt") if l.strip()]
assert len(prot) == 36
st = open(SCRIPT).read(); lt = open(LAUNCHER).read()
SRC = re.search(r'^SRC_DIR = "([^"]+)"', st, re.M).group(1)
DP = re.search(r'^DEST_PARENT = "([^"]+)"', st, re.M).group(1)
DEST = DP + "/" + re.search(r'^DEST = DEST_PARENT \+ "/([^"]+)"', st, re.M).group(1)
pls = re.findall(r'\("([0-9A-Z]{2})", \d+, \d+\)', st)
assert len(pls) == 12, pls
srcs = [SRC + "/runEventLoopOmniFold_%s_universes_full.root" % p for p in pls]
assert 'def name(pl)' in st and 'runEventLoopOmniFold_%s_universes_full.root' in st, "name() form changed"
PY = re.search(r'(/global/homes/\S+/bin/python3)', lt).group(1)
ENV = PY.rsplit("/bin/", 1)[0]
listdirs = re.findall(r'os\.(?:listdir|scandir|walk)\(([^)]*)\)', st)
print("listing calls in the script:", listdirs)
assert listdirs == ["DEST"], "a listing of something other than DEST"
assert not re.search(r"\bglob\b|fnmatch|os\.walk|scandir", st), "a glob or walk in the script"
HOME = "/global/homes/j/josephrb"
# opened or listed (gated on every relation): the 12 sources, the dotfiles, the binaries, DEST (listed, our own new
# dir) and the env (python's FileFinder lists its sys.path dirs under ENV/lib)
remote_read = srcs + [DEST, PY, ENV, ENV + "/lib", HOME + "/.bashrc", HOME + "/.bash_profile",
                      HOME + "/.profile", "/usr/bin/timeout", "/usr/bin/env", "/usr/bin/nice"]
# looked up by path only (lstat/realpath/mkdir of a child/cd), never listed: a protected path BELOW them is not read
lookup_only = [SRC, DP, HOME]
for d in lookup_only:
    assert d not in listdirs
listed = [DEST]
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q: h.append(("EQUAL", r, q))
            elif under(r, q): h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r): h.append(("PROTECTED-UNDER", r, q))
    return h
anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in remote_read + lookup_only for i in range(1, len(p.strip("/").split("/")))})
print("sources (12):", [s.rsplit("/", 1)[1] for s in srcs])
print("python:", PY)
hits = rel(prot, remote_read)
lk = rel(prot, lookup_only)
print("vs 36, lookup-only dirs %s:" % lookup_only, "gating:", [h for h in lk if h[0] != "PROTECTED-UNDER"] or "none",
      "| protected below them (never listed):", [h[2] for h in lk if h[0] == "PROTECTED-UNDER"] or "none")
# reading a FILE path or the env's lib tree: protected UNDER a read file path is impossible; under ENV/lib or HOME
# would matter only if walked. Report every relation; gate on EQUAL/UNDER-PROTECTED for all, and PROTECTED-UNDER for
# the env lib (python imports from it) and DEST (listed).
print("vs 36, remote read set (%d):" % len(remote_read), hits or "none")
print("vs 36, ancestors (%d; lstat by path via realpath, never listed):" % len(anc),
      [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"] or "none")
print("protected paths under SRC_DIR (never listed; for the record):", [q for q in prot if under(q, SRC)] or "none")
print("protected paths under a listed dir (DEST) or the python env:", [q for q in prot if under(q, DEST) or under(q, ENV)] or "none")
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
print("union at main %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
uh = rel(sorted(union), remote_read) + [h for h in rel(sorted(union), anc + lookup_only) if h[0] != "PROTECTED-UNDER"]
ul = [u for u in union if under(u, DEST) or under(u, ENV)]
print("vs union:", uh or "none", "| union under DEST/env:", ul or "none")
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
toks = [s.rsplit("/", 1)[1] for s in srcs] + ["universes-2d-per-playlist-20261207"]
th = {}
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    for w in toks:
        if w in t: th.setdefault(w, []).append(path)
print("atime-named files at main:", len(at), "| token hits:", th or "none")
bad = hits or [h for h in lk if h[0] != "PROTECTED-UNDER"] or [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"] or [q for q in prot if under(q, DEST) or under(q, ENV)] or uh or ul or th
print("FENCE", "CLEAR" if not bad else "NOT CLEAR")
