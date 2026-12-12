#!/usr/bin/python3 -I -B
"""cov2d fence for the read-only pscratch listing (GO DIR-GO-PSCRATCHLIST-20261212; Option B with conditions).

  fence_pscratch_list.py --pkg DIR --out FILE [--trial] [--plant]

Static gates over the package's run files (lister.py, connect_pscratch_list.sh). The path/CFS scan is STRICT: it reads
the WHOLE text of both files, comments and docstrings included, and flags every occurrence. The other gates read CODE
(Python comments and docstrings blanked by tokenize/ast, shell full-line and trailing comments dropped), counting
INVOCATIONS not lines and ordering by CODE position; then local behaviour probes on a temp tree (lister) and a TEST-mode remote (connect).
Exactly one RESULT line: RESULT: CLEAR, RESULT: TRIAL CLEAR (--trial), or RESULT: STOP (n gates).
"""
import argparse, ast, hashlib, io, json, os, re, shutil, stat, subprocess, sys, tempfile, time, tokenize

PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
ROOT = "/pscratch/sd/j/josephrb"
HOMEP = "/global/homes/j/josephrb"
ALLOWED_PATHS = {ROOT, HOMEP}
PATH_TOKEN = re.compile(r"/(?:pscratch|global|dvs_ro|dvs|gpfs|scratch|cfs)(?:/[A-Za-z0-9._@+-]+)*")
FS_WORD = re.compile(r"(?i)(?<![A-Za-z0-9_])(?:cfs|dvs_ro|dvs|global|gpfs)(?![A-Za-z0-9_])")
RESERVE = "reserve=cpu=0 gpu=0 pscratch=0 cfs=0"     # the one cfs word allowed: the zero-reserve check, in the connect
LINES, GATES = [], []


def say(s):
    LINES.append(s)


def gate(name, ok, detail=""):
    say(("ok   " if ok else "GATE ") + name + ": " + detail)
    if not ok:
        GATES.append(name)
    return ok


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def py_code(src):
    """Python source with comments and docstrings blanked in place (positions kept), for needle counts."""
    lines = src.splitlines(True)
    spans, prev = [], None
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT or (tok.type == tokenize.STRING and prev in (tokenize.INDENT, tokenize.NEWLINE,
                                                                                       tokenize.DEDENT, None)):
            spans.append((tok.start, tok.end))
        if tok.type not in (tokenize.NL, tokenize.COMMENT):
            prev = tok.type
    for (r0, c0), (r1, c1) in reversed(spans):
        if r0 == r1:
            l = lines[r0 - 1]; lines[r0 - 1] = l[:c0] + " " * (c1 - c0) + l[c1:]
        else:
            lines[r0 - 1] = lines[r0 - 1][:c0] + "\n"
            for r in range(r0, r1 - 1):
                lines[r] = "\n"
            lines[r1 - 1] = " " * c1 + lines[r1 - 1][c1:]
    return "".join(lines)


def sh_code(src):
    """Shell source with full-line comments and unquoted trailing comments removed."""
    keep = []
    for l in src.splitlines():
        if l.lstrip().startswith("#"):
            continue
        q, cut = None, None
        for i, c in enumerate(l):
            if q:
                if c == q and (q == "'" or l[i - 1] != "\\"):
                    q = None
            elif c in "'\"":
                q = c
            elif c == "#" and (i == 0 or l[i - 1] in " \t;"):
                cut = i
                break
        keep.append(l if cut is None else l[:cut])
    return "\n".join(keep)


def ancestors_of(prot):
    anc = set()
    for p in prot:
        if not p.startswith(ROOT + "/"):
            continue
        d = os.path.dirname(p)
        while len(d) >= len(ROOT):
            anc.add(d)
            if d == ROOT:
                break
            d = os.path.dirname(d)
    return sorted(a for a in anc if not any(a == q or a.startswith(q + "/") for q in prot))


def calls(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            yield n


def dotted(f):
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        b = dotted(f.value)
        return (b + "." if b else ".") + f.attr
    return ""


def fn(tree, name):
    hits = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]
    return hits[0] if len(hits) == 1 else None


# ---------------------------------------------------------------------------------------------------------- static
def static(pkg):
    say("== 1. inputs and pins")
    lp, cp = os.path.join(pkg, "lister.py"), os.path.join(pkg, "connect_pscratch_list.sh")
    pp, ap = os.path.join(pkg, "prot.txt"), os.path.join(pkg, "ancestors.txt")
    for p in (lp, cp, pp, ap):
        if not (os.path.isfile(p) and not os.path.islink(p)):
            gate("FILES", False, "%s missing or a link" % p)
            return None
    prot = [l.strip() for l in open(pp).read().splitlines() if l.strip()]
    gate("PROT-36", sha(pp) == PROT_SHA and len(prot) == 36, "prot %s, %d lines" % (sha(pp)[:12], len(prot)))
    anc = [l.strip() for l in open(ap).read().splitlines() if l.strip()]
    gate("ANCESTORS-EXACT", anc == ancestors_of(prot), "%d ancestors == recomputed proper ancestors (protected ones dropped)" % len(anc))
    con, lis = open(cp).read(), open(lp).read()
    pins = dict(re.findall(r"^(LISTER_SHA|PROT_SHA|ANC_SHA)=([0-9a-f]{64})$", con, re.M))
    gate("PINS", pins == {"LISTER_SHA": sha(lp), "PROT_SHA": sha(pp), "ANC_SHA": sha(ap)},
         "connect pins lister %s prot %s anc %s" % tuple(pins.get(k, "-")[:12] for k in ("LISTER_SHA", "PROT_SHA", "ANC_SHA")))

    say("== 2. path gates (STRICT: the whole text, comments and docstrings included; every occurrence, not every line)")
    lc, cc = py_code(lis), sh_code(con)
    for name, whole, n_res in (("lister.py", lis, 0), ("connect", con, 1)):
        toks = [m.group(0) for m in PATH_TOKEN.finditer(whole)]
        bad = [t for t in toks if t.rstrip("/") not in ALLOWED_PATHS]
        gate("PATHS-%s" % name, not bad, "%d path tokens; outside {%s}: %s" % (len(toks), ", ".join(sorted(ALLOWED_PATHS)), bad[:6]))
        rest = PATH_TOKEN.sub(lambda m: "" if m.group(0).rstrip("/") in ALLOWED_PATHS else m.group(0), whole)
        res = rest.count(RESERVE)
        words = FS_WORD.findall(rest.replace(RESERVE, ""))
        gate("NO-CFS-%s" % name, not words and res == n_res,
             "cfs/dvs/global/gpfs words outside the allowed paths: %s; zero-reserve string %d (want %d)" % (words[:6], res, n_res))
    gate("ROOT-CONST", len(re.findall(r'^ROOT = "/pscratch/sd/j/josephrb"\s*$', lc, re.M)) == 1, "lister ROOT exact")
    gate("HOME-CONST", len(re.findall(r'^HOME_PREFIX = "/global/homes/j/josephrb/"', lc, re.M)) == 1, "lister HOME_PREFIX exact, trailing /")

    say("== 3. lister.py (AST)")
    tree = ast.parse(lis)
    imps = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} |
                  {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    gate("IMPORTS", imps == ["argparse", "json", "os", "re", "socket", "stat", "sys", "time"], "imports %s" % imps)
    names = [dotted(c.func) for c in calls(tree)]
    banned = [n for n in names if re.fullmatch(r"os\.(open|walk|listdir|system|popen|exec\w*|spawn\w*|fdopen|stat|readlink|"
                                              r"chmod|chown|remove|unlink|rename|rmdir|utime|truncate)|io\.\w+|subprocess\.\w+|.*\.is_(dir|file|symlink)|"
                                              r"os\.path\.(realpath|getsize|exists|isdir|getatime)", n)]
    gate("NO-OPEN-IO", not banned, "banned calls %s" % banned)
    opens = [c for c in calls(tree) if dotted(c.func) == "open"]
    lf, mf = fn(tree, "load_list"), fn(tree, "main")
    in_load = [c for c in opens if lf and any(c is x for x in ast.walk(lf))]
    out_opens = [c for c in opens if mf and any(c is x for x in ast.walk(mf)) and c.args and isinstance(c.args[0], ast.Call)
                 and dotted(c.args[0].func) == "os.path.join" and c.args[0].args and ast.unparse(c.args[0].args[0]) == "a.out"]
    gate("OPEN-SITES", len(opens) == 4 and len(in_load) == 1 and len(out_opens) == 3,
         "open() sites %d (load_list %d, os.path.join(a.out, ...) %d)" % (len(opens), len(in_load), len(out_opens)))
    ok_own = lf is not None and isinstance(lf.body[0], ast.Assign) and ast.unparse(lf.body[0]) == "path = own_path(path, what)" \
        if hasattr(ast, "unparse") else False
    gate("OWN-PATH-FIRST", ok_own, "load_list's first statement is path = own_path(path, what)")
    ownf = fn(tree, "own_path")
    gate("OWN-PATH", ownf is not None and "p.startswith(HOME_PREFIX)" in ast.unparse(ownf), "own_path refuses outside HOME_PREFIX")
    mtxt = ast.unparse(mf) if mf else ""
    gate("OUT-OWN-BEFORE-MKDIR", 0 <= mtxt.find("a.out = own_path(a.out, 'out dir')") < mtxt.find("os.mkdir(a.out"),
         "main: a.out = own_path(...) before os.mkdir")
    st = [c for c in calls(tree) if isinstance(c.func, ast.Attribute) and c.func.attr == "stat"]
    nofollow = [c for c in st if any(k.arg == "follow_symlinks" and isinstance(k.value, ast.Constant) and k.value.value is False
                                     for k in c.keywords)]
    gate("STAT-NOFOLLOW", len(st) >= 2 and len(nofollow) == len(st), "%d .stat() calls, %d with follow_symlinks=False" % (len(st), len(nofollow)))
    sc = [c for c in calls(tree) if dotted(c.func) == "os.scandir"]
    scanf = fn(tree, "scan")
    in_scan = scanf is not None and len(sc) == 1 and any(sc[0] is x for x in ast.walk(scanf))
    order = False
    if scanf is not None:
        body = scanf.body[1:] if isinstance(scanf.body[0], ast.Expr) else scanf.body
        gi = [i for i, s in enumerate(body) if isinstance(s, ast.If) and ast.unparse(s.test) == "self.protected_or_under(d)"
              and isinstance(s.body[0], ast.Raise)]
        wi = [i for i, s in enumerate(body) if isinstance(s, ast.With) and any(sc and sc[0] is x for x in ast.walk(s))]
        order = len(gi) == 1 and len(wi) == 1 and gi[0] < wi[0]
    gate("SCANDIR-GUARDED", in_scan and order, "os.scandir once, in scan(), after `if self.protected_or_under(d): raise`")
    pof = fn(tree, "protected_or_under")
    gate("PROT-TEST", pof is not None and ast.unparse(pof).strip().endswith("return any((is_under(p, q) for q in self.protected))"),
         "protected_or_under = any(is_under(p, q))")
    iu = fn(tree, "is_under")
    gate("IS-UNDER", iu is not None and "return p == q or p.startswith(q + '/')" in ast.unparse(iu), "is_under exact or q + '/'")
    sub = fn(tree, "subtree")
    stxt = ast.unparse(sub) if sub else ""
    gate("SUBTREE-ORDER", sub is not None and 0 <= stxt.find("if self.over():") < stxt.find("ents = self.scan(cur)")
         < stxt.find("own = self.enter(cur, ents, parent, scur, fresh_cur)")
         and 0 <= stxt.find("if self.protected_or_under(p):") < stxt.find("fresh = self.add(acc, s, own)")
         < stxt.find("if stat.S_ISDIR(s.st_mode):") < stxt.find("stack.append((p, own, s, fresh))"),
         "subtree: cap check, scan, enter (clone detect); protected check, then add, then S_ISDIR, then push")
    gate("MAIN-PROT-ORDER", 0 <= mtxt.find("if w.protected_or_under(p1):") < mtxt.find("f1 = w.add(r1, s1, o0)")
         < mtxt.find("sub = w.scan(p1)") < mtxt.find("o1 = w.enter(p1, sub, o0, s1, f1)")
         and 0 <= mtxt.find("if w.protected_or_under(p2):") < mtxt.find("w.subtree(p2, r2, o1, s2, f2)"),
         "main: depth-1/2 protected checks before add/scan/subtree")
    ov = fn(tree, "over")
    ov_ok = ov is not None and [ast.unparse(s) for s in ov.body] == [
        "if time.monotonic() >= self.deadline:\n    self.timed_out = True", "return self.timed_out"]
    gate("CAP", ov_ok
         and "self.deadline = time.monotonic() + cap_s" in ast.unparse(tree) and "if not 60 <= a.cap_s <= 4800:" in mtxt,
         "monotonic deadline, cap 60..4800 s (80 min, the director's raise)")
    gate("PROT-COUNT", "if len(prot_all) != PROT_LINES:" in mtxt and re.search(r"^PROT_LINES = 36\s*$", lc, re.M) is not None,
         "prot list must have 36 lines")
    gate("ROOT-GATE", "if a.root != ROOT:" in mtxt, "root must equal ROOT")
    gate("ANC-SCANNED-RECORDED", scanf is not None and "if d in self.ancestors and d not in self.anc_before:" in ast.unparse(scanf)
         and "self.anc_before[d] = self.lstat_anc(d)" in ast.unparse(scanf) and "after = w.lstat_anc(q)" in mtxt
         and fn(tree, "lstat_anc") is not None and "s = os.lstat(p)" in ast.unparse(fn(tree, "lstat_anc")),
         "ancestor atime lstat'd before its scandir and after the walk")
    say("== 3b. clone roots (lister.py AST)")
    gm = fn(tree, "git_marker")
    gate("GIT-BY-NAME", gm is not None and ast.unparse(gm) == GIT_MARKER,
         "git_marker is exactly: .git found by DirEntry name, type from e.stat(follow_symlinks=False), dir|file only")
    docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]
    gate("GIT-NO-PATHS", consts.count(".git") == 3 and not any("HEAD" in c or "/.git" in c or ".git/" in c for c in consts)
         and not [c for c in calls(tree) if dotted(c.func) == "os.path.join" and any(isinstance(x, ast.Constant) and x.value == ".git"
                                                                                       for x in c.args)],
         "'.git' appears 3 times (git_marker's name compare; prot_table's `in parts` and parts.index), never joined into a path; no HEAD")
    ents = [c for c in calls(tree) if dotted(c.func) in (".enter", "w.enter", "self.enter")]
    gate("ENTER-SITES", len(ents) == 5 and "o0 = w.enter(ROOT, top, None, os.lstat(ROOT), False)" in mtxt
         and mtxt.count("w.enter(p1, None, o0, s1, f1)") == 1 and "self.enter(cur, None, parent, scur, fresh_cur)" in stxt,
         "enter() after every scandir of the walk (root, depth-1, subtree; 2 on scandir errors): %d calls" % len(ents))
    en, mv = fn(tree, "enter"), fn(tree, "move")
    aug = [(type(n.op).__name__, ast.unparse(n.target).split("[")[0]) for n in ast.walk(mv) if isinstance(n, ast.AugAssign)] if mv else []
    gate("ENTER-MOVE", en is not None and "if fresh:\n        self.move(s, self.owner_acc(parent), r)\n    return d" in ast.unparse(en)
         and sorted(aug) == [("Add", "to")] * 3 + [("Sub", "frm")] * 3,
         "a new root's own dir inode MOVES (minus from the parent owner, plus to the root), only if counted now")
    ad = fn(tree, "add")
    gate("ADD-ONE-OWNER", ad is not None and "for a in (acc, self.owner_acc(owner)):" in ast.unparse(ad), "add() counts into the row and ONE owner")
    pure = [dotted(c.func) for f_ in ("clone_table", "prot_table") if fn(tree, f_) for c in calls(fn(tree, f_))
            if re.match(r"(os\.|open$|.*\.(scan|stat|enter|add)$)", dotted(c.func))]
    gate("CLONE-TABLES-PURE", fn(tree, "clone_table") is not None and fn(tree, "prot_table") is not None and not pure,
         "clone_table/prot_table touch no filesystem (prot flags from the path strings only): %s" % pure)
    gate("TOTALS-CODE", "'equal': owned == depth1 and depth1['inodes'] == len(w.seen)" in mtxt and "'totals_check': totals" in mtxt,
         "the lister checks roots' own + not-in-any-root == depth-1 rows == inodes seen, and reports it")
    gate("CAP-PARTIAL", "if self.over():\n            acc['status'] = 'partial(cap)'\n            for item in stack:\n                self.partial(item[1])\n            return" in stxt
         and "w.partial(o0)" in mtxt, "at the cap every unfinished owner (clone/deploy-like root or not-in-any-root) is marked partial(cap)")
    gate("DEPLOY-RX", "DEPLOY_LIKE = re.compile('^(deploy|wt)[-_]')" in ast.unparse(tree), "deploy-like = ^(deploy|wt)[-_]")
    gate("HARDLINK-ONCE", "key = (s.st_dev, s.st_ino)" in ast.unparse(tree), "inodes counted once per (dev, ino)")

    say("== 4. connect (code only)")
    ssh = re.findall(r"(?:^|[\s;|&(])(?:/usr/bin/)?ssh\s", cc)
    hosts = re.findall(r"(?<![A-Za-z0-9_.-])[A-Za-z0-9_.-]*nersc\.gov[A-Za-z0-9_.-]*", cc)
    gate("ONE-SSH", len(ssh) == 1 and hosts == ["saul.nersc.gov"], "%d ssh invocation(s); host tokens %s" % (len(ssh), hosts))
    gate("NO-COPY-TOOLS", not re.search(r"(?:^|[\s;|&(])(scp|rsync|sftp|ssh-keygen|curl|wget)\s", cc), "no scp/rsync/sftp/ssh-keygen/curl")
    gate("NO-CERT", not re.search(r"cert", cc, re.I), "cov2d never reads the cert")
    pos = lambda s: cc.find(s)
    tg = pos('[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die')
    lk = pos('|| die "token $TOKEN is not exactly one HELD block in $LOCK"')
    rz = pos("reserve=cpu=0 gpu=0 pscratch=0 cfs=0")
    sp = pos("/usr/bin/ssh ")
    gate("TOKEN-BEFORE-SSH", 0 <= tg < lk < rz < sp, "token regex, HELD block, zero reserve, then ssh")
    body = cc[cc.find("REMOTE_BODY='"):cc.find("REMOTE_SCRIPT=\"")]
    bp = lambda s: body.find(s)
    sq = re.findall(r"squeue -h -u josephrb", body)
    order = [bp("unset PYTHONPATH PYTHONHOME"), bp('case "$(hostname -s)" in login[0-9][0-9]) ;;'),
             bp('[ "$HOME" = /global/homes/j/josephrb ] ||'), bp('q=$(squeue -h -u josephrb'),
             bp('[ "$qrc" = 0 ] || {'), bp('[ -z "$q" ] || {'), bp('T=$(mktemp -d "$HOME/.pslist.XXXXXX")'),
             bp('trap "rm -rf -- \\"$T\\"" EXIT'), bp('nice -n 19 /usr/bin/python3 -I -B "$T/lister.py"')]
    gate("REMOTE-ORDER", len(sq) == 1 and all(x >= 0 for x in order) and order == sorted(order),
         "remote: unset env, loginNN, HOME exact, squeue once, its rc and emptiness, mktemp under HOME, trap rm, python (%s)" % order)
    gate("ONE-PYTHON", len(re.findall(r"/usr/bin/python3\s", body)) == 1 and len(re.findall(r"(?:^|[\s;|&(])python3?\s", body)) == 0,
         "one python invocation (the lister)")
    gate("LISTER-ARGS", '--root /pscratch/sd/j/josephrb --prot "$T/prot.txt"' in body and len(re.findall(r"--cap-s\s+(\S+)", body)) == 1 and "--cap-s 4800 --out" in body,
         "lister argv: exact root, one --cap-s, 4800")
    walls = re.findall(r"^  HOMED=\$HOME; WALL=([0-9]+)\s*$", cc, re.M)
    gate("WALL-FITS-CAP", walls == ["5400"] and int(walls[0]) >= 4800 + 600,
         "real-mode local wall %s s >= cap 4800 s + 600 s margin" % walls)
    gate("REMOTE-EXIT-ON-REFUSE", body.count("exit 5") == 2 and body.count("exit 4") == 2, "squeue refusals exit 5, host/HOME exit 4")
    return {"prot": prot, "anc": anc}


# -------------------------------------------------------------------------------------------------------- behaviour
GIT_MARKER = """def git_marker(self, ents):
    \"\"\"The .git entry's lstat type (dir or file), from the DirEntry name and stat(follow_symlinks=False) only.\"\"\"
    for e in ents:
        if e.name == '.git':
            m = e.stat(follow_symlinks=False).st_mode
            if stat.S_ISDIR(m):
                return 'dir'
            if stat.S_ISREG(m):
                return 'file'
            return None
    return None"""


HARNESS = r'''
import builtins, json, os, sys, time
sys.path.insert(0, sys.argv[1])
FAKE_ROOT, FAKE_HOME = sys.argv[2], sys.argv[3]
scanned, opened = [], []
real_scandir, real_open = os.scandir, builtins.open
def sd(p):
    scanned.append(os.fspath(p)); return real_scandir(p)
def op(p, *a, **k):
    s = os.fspath(p)
    if not s.startswith(FAKE_HOME + "/"):
        raise AssertionError("open outside the lister's home dir: %s" % s)
    opened.append(s); return real_open(p, *a, **k)
def osop(*a, **k):
    raise AssertionError("os.open called: %r" % (a,))
os.scandir, builtins.open, os.open = sd, op, osop
import lister
if len(sys.argv) > 5 and sys.argv[5] == "cap":
    n = [0]; real_mono = time.monotonic
    def mono():
        n[0] += 1; return real_mono() + (0 if n[0] < 6 else 10**6)
    lister.time.monotonic = mono
sys.argv = ["lister.py"] + json.loads(sys.argv[4])
try:
    rc = lister.main()
except lister.Refusal as e:
    print("REFUSED: %s" % e); rc = 3
print("HARNESS " + json.dumps({"rc": rc, "scanned": scanned, "opened": opened}))
'''


def mk_tree(base):
    """A fake user root mimicking the layout: protected files and dirs, ancestors, links, a hardlink, a fifo."""
    R = os.path.join(base, "pscratch/sd/j/josephrb")
    H = os.path.join(base, "global/homes/j/josephrb")
    os.makedirs(H)
    out = os.path.join(base, "outside"); os.makedirs(out)
    open(os.path.join(out, "big.bin"), "wb").write(b"o" * 50000)

    def w(rel, n):
        p = os.path.join(R, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(b"x" * n)
        return p
    w("A/nd/prot_file.npz", 7000)                 # protected file
    w("A/nd/sibling.root", 3000)                   # measured sibling of a protected file
    w("A/deep/x/y/z.bin", 1234)
    w("B/protdir/inner/secret.bin", 9000)          # under a protected dir
    w("B/protdir/f.bin", 100)
    w("B/ok/a.bin", 555)
    w("C/top_prot.bin", 10)                        # depth-1 root that is itself protected (see prot list)
    w("D/plain/file1", 4321)
    w("D/plain/file2", 1)
    w("E/x/y/hl_src", 2048)
    os.link(os.path.join(R, "E/x/y/hl_src"), os.path.join(R, "E/x/y/hl_dst"))     # a hardlink: counted once
    os.symlink(out, os.path.join(R, "D/plain/link_out"))                            # a link to outside: not followed
    os.symlink(os.path.join(R, "D/plain/loop"), os.path.join(R, "D/plain/loop"))   # a self loop
    os.mkfifo(os.path.join(R, "D/plain/fifo"))
    os.makedirs(os.path.join(R, "D/locked/in")); open(os.path.join(R, "D/locked/in/f"), "wb").write(b"z" * 10)
    os.chmod(os.path.join(R, "D/locked"), 0)                                        # unreadable dir: an error, no crash
    open(os.path.join(R, "toplevel.txt"), "wb").write(b"t" * 77)
    def g(rel, kind="dir"):            # a .git entry: a dir with HEAD/objects, or a worktree FILE
        p = os.path.join(R, rel, ".git")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if kind == "dir":
            os.makedirs(os.path.join(p, "objects")); open(os.path.join(p, "HEAD"), "wb").write(b"ref: refs/heads/main\n")
        else:
            open(p, "wb").write(b"gitdir: /elsewhere/.git/worktrees/x\n")
    w("F/repo/src/a.py", 2000); g("F/repo")
    w("F/repo/sub/inner/b.py", 3000); g("F/repo/sub/inner")       # a nested clone
    w("F/repo/sub/c.txt", 500)
    w("F/wt-x/f.py", 700); g("F/wt-x", "file")                     # a .git FILE worktree; also deploy-like
    w("G/deploy_abc/run/out.bin", 4096)                             # deploy-like, no .git
    w("G/plain/q.bin", 10)
    w("B/protdir/inner2/z.bin", 5); g("B/protdir/inner2")          # a clone under a protected path
    w("J/repo3/k.bin", 300); g("J/repo3")                            # a clone whose .git is itself protected
    os.makedirs(os.path.join(R, "K/fake"))
    os.symlink(os.path.join(R, "F/repo/.git"), os.path.join(R, "K/fake/.git"))   # a .git LINK: not a clone root
    prot = [os.path.join(R, "A/nd/prot_file.npz"), os.path.join(R, "B/protdir"), os.path.join(R, "C/top_prot.bin"),
            os.path.join(R, "C"), os.path.join(R, "J/repo3/.git")]
    return R, H, prot


def expected_roots(R, prot):
    """Independent clone/deploy-like roots: own and inclusive (inodes, bytes_apparent, bytes_alloc), plus not-in-any-root."""
    def isp(p):
        return any(p == q or p.startswith(q + "/") for q in prot)
    roots, loose, seen = {}, [0, 0, 0], set()
    def acc_of(o):
        return loose if o is None else roots[o]["own"]
    def count(o, s):
        if (s.st_dev, s.st_ino) in seen:
            return
        seen.add((s.st_dev, s.st_ino)); a = acc_of(o); a[0] += 1; a[1] += s.st_size; a[2] += s.st_blocks * 512
    st = [(R, None, None)]
    while st:
        d, parent, sd = st.pop()
        try:
            names = sorted(os.listdir(d))
        except OSError:
            names = None
        git = None
        if names is not None and ".git" in names:
            m = os.lstat(os.path.join(d, ".git")).st_mode
            git = "dir" if stat.S_ISDIR(m) else "file" if stat.S_ISREG(m) else None
        dl = re.match(r"^(deploy|wt)[-_]", os.path.basename(d)) is not None
        own = parent
        if git or dl:
            roots[d] = {"own": [0, 0, 0], "git": git or ("unknown(scandir error)" if names is None else "none"), "deploy_like": dl}
            own = d
        if sd is not None:
            count(own, sd)
        for n in names or []:
            q = os.path.join(d, n)
            if isp(q):
                continue
            s = os.lstat(q)
            if stat.S_ISDIR(s.st_mode):
                st.append((q, own, s))
            else:
                count(own, s)
    out = {}
    for r, v in roots.items():
        incl = [sum(roots[q]["own"][i] for q in roots if q == r or q.startswith(r + "/")) for i in range(3)]
        out[r] = {"own": v["own"], "incl": incl, "git": v["git"], "deploy_like": v["deploy_like"]}
    return out, loose


def expected(R, prot):
    """Independent totals: lstat every entry below each depth-1 dir, skipping protected subtrees, inodes once."""
    seen, tot = set(), {}
    def isp(p):
        return any(p == q or p.startswith(q + "/") for q in prot)
    for n1 in sorted(os.listdir(R)):
        p1 = os.path.join(R, n1)
        acc = tot.setdefault(p1, [0, 0])
        if isp(p1):
            continue
        st = [p1]
        while st:
            p = st.pop()
            s = os.lstat(p)
            if (s.st_dev, s.st_ino) not in seen:
                seen.add((s.st_dev, s.st_ino)); acc[0] += 1; acc[1] += s.st_blocks * 512
            if stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode):
                try:
                    kids = sorted(os.listdir(p))
                except OSError:
                    continue
                for k in kids:
                    q = os.path.join(p, k)
                    if not isp(q):
                        st.append(q)
    return tot


def run_harness(td, R, H, prot_file, anc_file, outname, root=None, extra=None, cap="60"):
    code = os.path.join(td, "code")
    args = ["--root", root or R, "--prot", prot_file, "--ancestors", anc_file, "--cap-s", cap, "--out", os.path.join(H, outname)]
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(td, "harness.py"), code, R, H, json.dumps(args)]
                       + ([extra] if extra else []), capture_output=True, text=True, timeout=120)
    hl = [l for l in r.stdout.splitlines() if l.startswith("HARNESS ")]
    return r, (json.loads(hl[-1][8:]) if hl else None)


def behaviour(pkg):
    say("== 5. lister behaviour probe (local temp tree)")
    td = tempfile.mkdtemp(prefix="pslfence.")
    try:
        R, H, prot = mk_tree(td)
        code = os.path.join(td, "code"); os.makedirs(code)
        src = open(os.path.join(pkg, "lister.py")).read()
        n1 = src.count('ROOT = "/pscratch/sd/j/josephrb"\n'); n2 = src.count('HOME_PREFIX = "/global/homes/j/josephrb/"')
        n3 = src.count("PROT_LINES = 36\n")
        if not gate("PROBE-REWRITE", n1 == 1 and n2 == 1 and n3 == 1, "the probe rewrites ROOT, HOME_PREFIX and PROT_LINES once each"):
            return
        src = src.replace('ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = %r\n' % R)
        src = src.replace('HOME_PREFIX = "/global/homes/j/josephrb/"', 'HOME_PREFIX = %r' % (H + "/"))
        src = src.replace("PROT_LINES = 36\n", "PROT_LINES = %d\n" % (len(prot) + 32))
        open(os.path.join(code, "lister.py"), "w").write(src)
        open(os.path.join(td, "harness.py"), "w").write(HARNESS)
        pad = ["/global/cfs/cdirs/elsewhere/pad%02d" % i for i in range(32)]      # non-pscratch entries, ignored
        pf = os.path.join(H, "prot.txt"); open(pf, "w").write("\n".join(prot + pad) + "\n")
        anc = set()
        for p in prot:
            d = os.path.dirname(p)
            while d.startswith(R):
                anc.add(d)
                if d == R:
                    break
                d = os.path.dirname(d)
        anc = sorted(a for a in anc if not any(a == q or a.startswith(q + "/") for q in prot))
        af = os.path.join(H, "anc.txt"); open(af, "w").write("\n".join(anc) + "\n")
        r, h = run_harness(td, R, H, pf, af, "out1")
        if not gate("PROBE-RUN", r.returncode == 0 and h is not None and h["rc"] == 0, "rc %s %s" % (r.returncode, (r.stderr or r.stdout)[-300:])):
            return
        bad = [p for p in h["scanned"] if any(p == q or p.startswith(q + "/") for q in prot)]
        gate("PROBE-NO-PROTECTED-SCANDIR", not bad and len(h["scanned"]) > 5, "%d scandirs, protected among them: %s" % (len(h["scanned"]), bad))
        gate("PROBE-NO-OPEN-IN-TREE", all(p.startswith(H + "/") for p in h["opened"]), "%d opens, all in the lister's home dir" % len(h["opened"]))
        outside = [p for p in h["scanned"] if not (p == R or p.startswith(R + "/"))]
        gate("PROBE-NO-LINK-FOLLOWED", not outside, "scandirs outside the root: %s" % outside)
        L = json.load(open(os.path.join(H, "out1", "listing.json")))
        exp = expected(R, prot)
        rows1 = {r_["path"]: r_ for r_ in L["rows"] if r_["depth"] == 1}
        mism = [(p, rows1.get(p, {}).get("inodes"), e[0], rows1.get(p, {}).get("bytes_alloc"), e[1]) for p, e in exp.items()
                if p in rows1 and rows1[p]["status"] != "protected-unmeasured" and (rows1[p]["inodes"], rows1[p]["bytes_alloc"]) != tuple(e)]
        gate("PROBE-TOTALS", not mism and set(rows1) == set(exp), "depth-1 inodes/bytes_alloc vs an independent walk: %s" % mism[:3])
        st = {p: r_["status"] for p, r_ in rows1.items()}
        gate("PROBE-STATUS", st.get(os.path.join(R, "C")) == "protected-unmeasured" and st.get(os.path.join(R, "A")) == "contains-protected"
             and st.get(os.path.join(R, "B")) == "contains-protected" and rows1[os.path.join(R, "D")]["errors"] >= 1,
             "C protected-unmeasured, A/B contains-protected, D has the unreadable-dir error: %s" % st)
        ar = {a_["path"]: a_ for a_ in L["ancestors"]}
        gate("PROBE-ANC-TABLE", set(ar) == set(anc) and all(a_["scanned"] and a_["atime_before_ns"] and a_["atime_after_ns"] for a_ in ar.values()),
             "%d ancestor rows, each scanned with before/after atime" % len(ar))
        er, eloose = expected_roots(R, prot)
        got = {c["path"]: c for c in L["clone_roots"]}
        K = ("inodes", "bytes_apparent", "bytes_alloc")
        diff = [p for p in set(er) | set(got) if p not in er or p not in got
                or [got[p]["own_" + k] for k in K] != er[p]["own"] or [got[p]["incl_" + k] for k in K] != er[p]["incl"]
                or got[p]["git"] != er[p]["git"] or got[p]["deploy_like"] != er[p]["deploy_like"]]
        want = {"F/repo": "dir", "F/repo/sub/inner": "dir", "F/wt-x": "file", "G/deploy_abc": "none", "J/repo3": "dir"}
        gate("PROBE-CLONES", not diff and {os.path.relpath(p, R): c["git"] for p, c in got.items()} == want
             and got[os.path.join(R, "F/repo")]["nested"] == [os.path.join(R, "F/repo/sub/inner")],
             "roots %s; own/incl vs an independent walk differ at %s" % (sorted(os.path.relpath(p, R) for p in got), diff[:3]))
        tc = L["meta"]["totals_check"]
        own_sum = [sum(c["own_" + k] for c in L["clone_roots"]) + tc["loose"][k] for k in K]
        d1 = [sum(r_[k] for r_ in L["rows"] if r_["depth"] == 1) for k in K]
        gate("PROBE-TOTALS-CONSISTENT", tc["equal"] is True and own_sum == d1 and [tc["loose"][k] for k in K] == eloose,
             "roots' own + not-in-any-root %s == depth-1 rows %s; loose == independent %s" % (own_sum, d1, eloose))
        pf_ = {f["path"]: f for f in L["protected_clone_flags"]}
        gate("PROBE-PROT-CLONE", not [p for p in got if any(p == q or p.startswith(q + "/") for q in prot)]
             and pf_.get(os.path.join(R, "J/repo3/.git"), {}).get("clone_root_in_path") == os.path.join(R, "J/repo3")
             and pf_.get(os.path.join(R, "B/protdir"), {}).get("clone_root_in_path") is None
             and not [p for p in h["scanned"] if "/B/protdir" in p],
             "the clone under B/protdir is never listed or counted; J/repo3/.git flagged from the prot string only")
        txt = open(os.path.join(H, "out1", "listing.txt")).read()
        sec = txt.split("clone roots (", 1)[1].split("\n")[3:3 + len(got)] if "clone roots (" in txt else []
        inc = [int(l.split("\t")[0]) for l in sec if l and l[0].isdigit()]
        gate("PROBE-CLONE-TXT", len(inc) == len(got) and inc == sorted(inc, reverse=True), "listing.txt clone section sorted by incl_inodes desc: %s" % inc)
        gate("PROBE-HARDLINK", rows1[os.path.join(R, "E")]["inodes"] == 4, "E: dirs x, y + one inode for the hardlinked pair (E itself + x + y + file = 4)")
        # cap: a monotonic jump marks roots partial and still writes outputs
        r, h = run_harness(td, R, H, pf, af, "out2", extra="cap")
        L2 = json.load(open(os.path.join(H, "out2", "listing.json"))) if h and h["rc"] == 0 else None
        short = [] if L2 is None else [c["path"] for c in L2["clone_roots"] if c["path"] in er
                                         and [c["incl_" + k] for k in K] != er[c["path"]]["incl"] and c["status"] != "partial(cap)"]
        gate("PROBE-CAP", L2 is not None and L2["meta"]["timed_out"] and any(r_["status"] == "partial(cap)" for r_ in L2["rows"])
             and not short and L2["meta"]["totals_check"]["equal"] is True,
             "a clock jump: timed_out, partial rows; every short clone root partial(cap) (%s); totals still consistent" % short)
        r, h = run_harness(td, R, H, pf, af, "out6", cap="4801")
        gate("PROBE-CAP-MAX", h is not None and h["rc"] == 3 and not h["scanned"] and not os.path.exists(os.path.join(H, "out6")),
             "--cap-s 4801 is refused before any scandir")
        r, h = run_harness(td, R, H, pf, af, "out7", cap="4800")
        gate("PROBE-CAP-4800", h is not None and h["rc"] == 0, "--cap-s 4800 is accepted")
        # fail closed: 35-line prot, lookalike root, out outside home
        pf35 = os.path.join(H, "prot35.txt"); open(pf35, "w").write("\n".join((prot + pad)[:-1]) + "\n")
        r, h = run_harness(td, R, H, pf35, af, "out3")
        gate("PROBE-PROT35", h is not None and h["rc"] == 3 and not os.path.exists(os.path.join(H, "out3")), "a 35-line prot list is refused")
        r, h = run_harness(td, R, H, pf, af, "out4", root=R + "X")
        gate("PROBE-ROOT-LOOKALIKE", h is not None and h["rc"] == 3 and not h["scanned"], "root %sX is refused before any scandir" % "ROOT")
        args_out = os.path.join(R, "D")
        r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(td, "harness.py"), code, R, H,
                            json.dumps(["--root", R, "--prot", pf, "--ancestors", af, "--cap-s", "60", "--out", args_out + "/o5"])],
                           capture_output=True, text=True, timeout=60)
        gate("PROBE-OUT-OUTSIDE-HOME", "REFUSED" in r.stdout and not os.path.exists(args_out + "/o5"), "an out dir under the root is refused")
    finally:
        for dp, dn, _ in os.walk(td):
            for d in dn:
                try:
                    os.chmod(os.path.join(dp, d), 0o700)
                except OSError:
                    pass
        shutil.rmtree(td, ignore_errors=True)


REMOTE_WRAP = r'''#!/bin/bash
export PATH="%(shim)s:$PATH" HOME=/global/homes/j/josephrb PROBE_T="%(t)s" PROBE_CASE="%(case)s"
exec bash -s
'''
SHIMS = {
    "hostname": '#!/bin/bash\n[ "$PROBE_CASE" = badhost ] && echo dtn03 || echo login31\n',
    "squeue": '#!/bin/bash\necho "$*" >> "$PROBE_T/squeue.args"\n[ "$PROBE_CASE" = live ] && echo "123|eav139_order3|RUNNING"\nexit 0\n',
    "mktemp": '#!/bin/bash\n[ "$1" = -d ] && [ "$2" = "/global/homes/j/josephrb/.pslist.XXXXXX" ] || exit 9\n'
              'd="$PROBE_T/remote.$$"; mkdir "$d" && echo "$d"; echo "$d" > "$PROBE_T/remote.dir"\n',
    "nice": '#!/bin/bash\n[ "$1" = -n ] && [ "$2" = 19 ] || exit 9\nshift 2\necho "$*" > "$PROBE_T/python.argv"\n'
            'o=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && o=$2; shift; done\nmkdir "$o"\n'
            'for f in listing.txt listing.json ancestors-atime.txt; do echo "fake $f" > "$o/$f"; done\necho done\n',
    "sha256sum": '#!/bin/bash\nshasum -a 256 "$@"\n',
}


def connect_probe(pkg):
    say("== 6. connect behaviour probe (TEST mode, fake remote)")
    for case, want_rc, want in (("ok", 0, "PSLIST OK"), ("live", 5, "PSLIST SQUEUE GATE REFUSED"), ("badhost", 4, "PSLIST REMOTE HOST/HOME REFUSED")):
        td = tempfile.mkdtemp(prefix="pslconn.")
        try:
            shim = os.path.join(td, "shim"); os.makedirs(shim)
            for n, s in SHIMS.items():
                open(os.path.join(shim, n), "w").write(s); os.chmod(os.path.join(shim, n), 0o755)
            rw = os.path.join(td, "remote.sh"); open(rw, "w").write(REMOTE_WRAP % {"shim": shim, "t": td, "case": case})
            home = os.path.join(td, "home"); os.makedirs(os.path.join(home, ".cov2d"))
            tok = "ACK-COV2D-PROBE-1"
            open(os.path.join(home, ".cov2d", "window.lock"), "w").write(
                "token=%s\nlane=cov2d\nreserve=cpu=0 gpu=0 pscratch=0 cfs=0\n" % tok)
            env = {"PATH": "/usr/bin:/bin", "COV2D_TEST": "1", "COV2D_TEST_HOME": home, "COV2D_TEST_REMOTE": rw, "COV2D_TEST_WALL": "60"}
            outd = os.path.join(td, "out")
            r = subprocess.run(["/bin/bash", os.path.join(pkg, "connect_pscratch_list.sh"), tok, outd], capture_output=True, text=True,
                               env=env, timeout=120)
            ran_py = os.path.exists(os.path.join(td, "python.argv"))
            rdir = open(os.path.join(td, "remote.dir")).read().strip() if os.path.exists(os.path.join(td, "remote.dir")) else None
            sq = open(os.path.join(td, "squeue.args")).read().split("\n")[0] if os.path.exists(os.path.join(td, "squeue.args")) else ""
            if case == "ok":
                fetched = all(os.path.exists(os.path.join(outd, f)) and open(os.path.join(outd, f)).read() == "fake %s\n" % f
                              for f in ("listing.txt", "listing.json", "ancestors-atime.txt"))
                gate("CONNECT-OK", r.returncode == 0 and want in r.stdout and ran_py and fetched and rdir and not os.path.exists(rdir)
                     and sq == "-h -u josephrb -o %i|%j|%T", "rc %d; lister ran %s; fetched %s; remote dir removed %s; squeue argv %r"
                     % (r.returncode, ran_py, fetched, rdir and not os.path.exists(rdir), sq))
            elif case == "live":
                gate("CONNECT-SQUEUE-REFUSES", r.returncode == want_rc and want in r.stdout and not ran_py and rdir is None,
                     "a live job: rc %d, lister ran %s, remote dir made %s" % (r.returncode, ran_py, rdir is not None))
            else:
                gate("CONNECT-HOST-REFUSES", r.returncode == want_rc and want in r.stdout and not ran_py and not sq,
                     "not loginNN: rc %d, squeue ran %s, lister ran %s" % (r.returncode, bool(sq), ran_py))
            # a bad token refuses before anything
            if case == "ok":
                r2 = subprocess.run(["/bin/bash", os.path.join(pkg, "connect_pscratch_list.sh"), "ACK-COV2D-OTHER", outd + "2"],
                                    capture_output=True, text=True, env=env, timeout=60)
                gate("CONNECT-TOKEN-REFUSES", r2.returncode == 2 and not os.path.exists(outd + "2"), "unknown token: rc %d" % r2.returncode)
        finally:
            shutil.rmtree(td, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trial", action="store_true")
    ap.add_argument("--plant", action="store_true")
    a = ap.parse_args()
    say("cov2d fence: pscratch listing package %s (%s)" % (os.path.abspath(a.pkg), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    for f in ("lister.py", "connect_pscratch_list.sh", "prot.txt", "ancestors.txt"):
        p = os.path.join(a.pkg, f)
        say("sha256 %s %s" % (sha(p) if os.path.isfile(p) else "-", f))
    try:
        if static(a.pkg) is not None:
            behaviour(a.pkg)
            connect_probe(a.pkg)
    except Exception as e:                # any crash is a gate: the fence fails closed
        gate("FENCE-ERROR", False, "%s: %s" % (type(e).__name__, e))
    say("gates: %d %s" % (len(GATES), GATES))
    res = ("RESULT: STOP (%d gates)" % len(GATES)) if GATES else ("RESULT: TRIAL CLEAR" if a.trial else "RESULT: CLEAR")
    say(res)
    if os.path.lexists(a.out):
        print("out %s exists" % a.out); sys.exit(2)
    open(a.out, "x").write("\n".join(LINES) + "\n")
    print("\n".join(LINES))
    sys.exit(1 if GATES else 0)


if __name__ == "__main__":
    main()
