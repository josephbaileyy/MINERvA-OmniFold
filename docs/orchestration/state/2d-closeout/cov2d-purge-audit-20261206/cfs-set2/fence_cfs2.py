"""cov2d fence of set 2: the CFS copy of the 2D merge's bytes read from tier3-design's 12-02 STAGE COPY
(connect_cfs_set2.sh + cfs_set2_copy.py at the merge commit). Full read/write set, taken from the two files:
 LOCAL: launcher + script (the checkout), ~/.cov2d/window.lock (grep), ~/.ssh/nersc-cert.pub (ssh-keygen -L), pmset,
   OUT under ~/cov2d-data/cfs-set2/, ssh config/keys.
 REMOTE (saul login node): sshd runs the login shell (NERSC home dotfiles), then timeout/env/nice and root_6_28's
   python3 -I -B -S (its stdlib under the env); the script: lstat + realpath of the one source (realpath lstats every
   component of SRC_DIR), an O_NOATIME read of it, lstat/realpath of DEST_PARENT, mkdir DEST, listdir DEST (its own new
   dir), writes under DEST. SRC_DIR is NEVER listed.
The director's set-2 condition (a): the script names neither protected path 7 nor its directory, and no path it opens,
lists or looks up is EQUAL to or UNDER path 7 or 2d-unfolding/. Every protected relation of every path gates.
This is a static net, not a proof against every obfuscation: the script's bytes are pinned by the launcher and the
GO, read by a second family, and run under tests that watch every open, stat and listing for path 7's fixture.
usage: fence_cfs2.py <M sha> <cfs_set2_copy.py> <connect_cfs_set2.sh>   (exit 0 CLEAR, 3 NOT CLEAR)"""
import ast, json, re, subprocess, sys
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, SCRIPT, LAUNCHER = sys.argv[1:4]
prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt") if l.strip()]
assert len(prot) == 36
P7 = prot[6]
P7DIR = P7.rsplit("/", 1)[0]
st = open(SCRIPT).read(); lt = open(LAUNCHER).read()
SRC = re.search(r'^SRC_DIR = "([^"]+)"', st, re.M).group(1)
DP = re.search(r'^DEST_PARENT = "([^"]+)"', st, re.M).group(1)
DEST = DP + "/" + re.search(r'^DEST = DEST_PARENT \+ "/([^"]+)"', st, re.M).group(1)
FILES = ast.literal_eval(re.search(r"^FILES = (\[.*?\])$", st, re.M).group(1))
assert len(FILES) == 1 and "/" not in FILES[0][0], FILES
SRCF = SRC + "/" + FILES[0][0]
PY = re.search(r'(/global/homes/\S+/bin/python3)', lt).group(1)
ENV = PY.rsplit("/bin/", 1)[0]
HOME = "/global/homes/j/josephrb"
print("M:", MAIN)
print("protected path 7:", P7)
print("source:", SRCF)
print("DEST:", DEST, "| python:", PY)
lits = sorted({x.value for x in ast.walk(ast.parse(st)) if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.startswith("/")})
listdirs = re.findall(r'os\.(?:listdir|scandir|walk)\(([^)]*)\)', st)
opens = re.findall(r'os\.open\(([^,]+),', st)
real = re.findall(r'os\.path\.realpath\(([^)]*)\)', st)
print("absolute string literals in the script:", lits)
print("listing calls:", listdirs, "| os.open first arguments:", opens, "| realpath calls:", real)
tree = ast.parse(st)
p7_uses = []
for node in ast.walk(tree):
    if isinstance(node, ast.Name) and node.id == "P7_INO":
        p7_uses.append((type(node.ctx).__name__,))
    if isinstance(node, ast.Compare) and any(isinstance(x, ast.Name) and x.id == "P7_INO" for x in [node.left] + node.comparators):
        p7_uses.append(("Load", ast.get_source_segment(st, node)))
p7_uses = sorted(p7_uses, key=lambda x: (len(x), x))   # exactly: one Store (the block), one Load, one comparison (the gate)
print("P7_INO uses in code:", p7_uses)
# every use of SRC_DIR, by its AST parent: only SRC_DIR + "/" (then + n), SRC_DIR.strip("/"), and src=SRC_DIR in say()
parent = {}
for node in ast.walk(tree):
    for ch in ast.iter_child_nodes(node):
        parent[ch] = node
src_uses = []
for node in ast.walk(tree):
    if isinstance(node, ast.Name) and node.id == "SRC_DIR" and isinstance(node.ctx, ast.Load):
        par = parent.get(node)
        if isinstance(par, ast.BinOp) and isinstance(par.op, ast.Add) and par.left is node and isinstance(par.right, ast.Constant) and par.right.value == "/" \
                and isinstance(parent.get(par), ast.BinOp) and isinstance(parent[par].right, ast.Name) and parent[par].right.id == "n":
            src_uses.append("SRC_DIR + '/' + n")
        elif isinstance(par, ast.Attribute) and par.attr == "strip" and isinstance(parent.get(par), ast.Call) and \
                [a.value for a in parent[par].args if isinstance(a, ast.Constant)] == ["/"]:
            src_uses.append("SRC_DIR.strip('/')")
        elif isinstance(par, ast.keyword) and par.arg == "src":
            src_uses.append("say(src=SRC_DIR)")
        elif isinstance(par, ast.Tuple) and isinstance(parent.get(par), ast.BinOp) and isinstance(parent[par].op, ast.Mod) \
                and isinstance(parent[par].left, ast.Constant) and isinstance(parent[par].left.value, str) and parent[par].right is par:
            src_uses.append("'message' % (SRC_DIR, ...)")
        else:
            src_uses.append("OTHER: " + ast.get_source_segment(st, par))
print("SRC_DIR uses in code:", src_uses)
calls = sorted({ast.get_source_segment(st, x.func) for x in ast.walk(tree) if isinstance(x, ast.Call)})
banned = [c for c in calls if c in ("open", "io.open", "os.stat", "os.scandir", "os.walk", "eval", "exec", "compile", "getattr",
                                    "__import__", "chr", "bytes.fromhex", "os.fsdecode", "os.path.join")
          or c.endswith(".replace") or c.endswith(".format") or "base64" in c or "codecs" in c]
strs = [x.value for x in ast.walk(tree) if isinstance(x, ast.Constant) and isinstance(x.value, str)]
frag = [x for x in strs if re.search(r"unfold|minerva", x, re.I)]
print("banned calls:", banned or "none", "| string constants with 'unfold'/'minerva':", frag or "none")
assigns = []
for node in ast.walk(tree):
    tg = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, (ast.AugAssign, ast.AnnAssign, ast.NamedExpr)) else []
    if isinstance(node, (ast.For, ast.With)):
        tg = [node.target] if isinstance(node, ast.For) else [i.optional_vars for i in node.items if i.optional_vars is not None]
    for t in tg:
        for nm in ast.walk(t):
            if isinstance(nm, ast.Name) and nm.id in ("src", "p"):
                assigns.append(ast.get_source_segment(st, node) if isinstance(node, ast.Assign) and len(node.targets) == 1
                               and isinstance(node.targets[0], ast.Name) else "OTHER: " + ast.get_source_segment(st, node)[:80])
print("assignments to src/p:", assigns)
checks = {
    "the source is not path 7 and not under its directory": SRCF != P7 and not SRCF.startswith(P7DIR + "/") and SRC != P7DIR,
    "the script names neither path 7, its directory, nor any of the 36 (no literal)": P7 not in st and "2d-unfolding" not in st
        and not any(q in st for q in prot),
    "the only absolute literals are SRC_DIR, DEST_PARENT, the separator, and one-component suffixes used only as + \"/x\"":
        all(x in (SRC, DP, "/") or (x.count("/") == 1 and st.count('"%s"' % x) == st.count('+ "%s"' % x) and "'%s'" % x not in st) for x in lits),
    "every assignment to src or p is exactly SRC_DIR + '/' + n (2)": sorted(assigns) == ["p = SRC_DIR + \"/\" + n", "src = SRC_DIR + \"/\" + n"],
    "the only listing is of DEST (its own new dir)": listdirs == ["DEST"],
    "no glob/walk/scandir": not re.search(r"\bglob\b|fnmatch|os\.walk|scandir", st),
    "os.open targets are p (hash_file), src, part, t, shaf, lockp": sorted(set(o.strip() for o in opens)) == sorted({"p", "src", "part", "t", "shaf", "lockp"}),
    "realpath only of the source path p and DEST_PARENT": sorted(real) == ["DEST_PARENT", "p"],
    "SRC_DIR is used only as SRC_DIR + '/' + n (x4), SRC_DIR.strip('/'), say(src=SRC_DIR) and one message tuple":
        sorted(src_uses) == sorted(["SRC_DIR + '/' + n"] * 4 + ["SRC_DIR.strip('/')", "say(src=SRC_DIR)", "'message' % (SRC_DIR, ...)"]),
    "no builtin open, os.stat, os.path.join, eval/exec/compile, getattr, __import__, chr, decoding, str.replace or .format call": not banned,
    "no string constant contains 'unfold' or 'minerva' (path 7's directory components)": not frag,
    "P7_INO is used in code only by its assignment and the lstat gate": p7_uses == [("Load",), ("Store",), ("Load", "s.st_ino == P7_INO")],
    "the launcher runs nothing else remotely (one ssh, saul, the pinned script on stdin)": lt.count("saul.nersc.gov") == 1 and lt.count('< "$SCRIPT"') == 1,
}
for k, v in checks.items():
    print("  %-100s %s" % (k, "OK" if v else "FAILS"))
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q: h.append(("EQUAL", r, q))
            elif under(r, q): h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r): h.append(("PROTECTED-UNDER", r, q))
    return h
remote_read = [SRCF, DEST, PY, ENV, ENV + "/lib", HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile",
               "/usr/bin/timeout", "/usr/bin/env", "/usr/bin/nice"]
lookup_only = [SRC, DP, HOME]
anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in remote_read + lookup_only for i in range(1, len(p.strip("/").split("/")))})
hits = rel(prot, remote_read)
lk = [h for h in rel(prot, lookup_only) if h[0] != "PROTECTED-UNDER"]
ah = [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"]
inside = [q for q in prot if under(q, DEST) or under(q, ENV) or under(q, SRC)]
p7rel = [x for x in remote_read + lookup_only + anc if under(x, P7) or under(x, P7DIR)]
print("vs 36, remote read set (%d; every relation gates):" % len(remote_read), hits or "none")
print("vs 36, lookup-only %s (gating EQUAL/UNDER):" % lookup_only, lk or "none")
print("vs 36, ancestors (%d; lstat by path via realpath, never listed; gating EQUAL/UNDER):" % len(anc), ah or "none")
print("protected paths under SRC_DIR, DEST or the python env:", inside or "none")
print("paths EQUAL to or UNDER path 7 or 2d-unfolding/ among all of the above:", p7rel or "none")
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
U = sorted(union)
print("union at M %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
uh = rel(U, remote_read) + [h for h in rel(U, anc + lookup_only) if h[0] != "PROTECTED-UNDER"]
ul = [u for u in U if under(u, DEST) or under(u, ENV) or under(u, SRC)]
print("vs union:", uh or "none", "| union under SRC_DIR/DEST/env:", ul or "none")
# atime-named files at M. Tokens are path-shaped: the stage directory and DEST. The bare basename is path 7's too, so its
# hits name path 7's records (a different inode, not read here); they are counted for the record, not gating.
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
gate_toks = ["ibucov-f-run2/stage", DEST.rsplit("/", 1)[1]]
th, base_hits = {}, 0
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    for w in gate_toks:
        if w in t: th.setdefault(w, []).append(path)
    base_hits += FILES[0][0] in t
print("atime-named files at M: %d | gating token hits (%s): %s" % (len(at), ", ".join(gate_toks), th or "none"))
print("atime-named files naming the bare basename (path 7's records; not gating): %d" % base_hits)
bad = [k for k, v in checks.items() if not v] or hits or lk or ah or inside or p7rel or uh or ul or th
print("FENCE", "CLEAR (no protected path opened, listed or looked up; path 7 never named)" if not bad else "NOT CLEAR: %s" % (bad,))
sys.exit(0 if not bad else 3)
