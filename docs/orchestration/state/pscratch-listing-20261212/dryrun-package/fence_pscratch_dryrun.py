#!/usr/bin/python3 -I -B
"""cov2d fence for the read-only pscratch cleanup DRY RUN package (prober.py, finalize.py, connect_pscratch_dryrun.sh).

  fence_pscratch_dryrun.py --pkg DIR --out FILE [--trial] [--plant]

The path/CFS scan is STRICT: the WHOLE text of every run file, comments and docstrings included, every occurrence.
The other static gates read code (AST for Python; shell comments dropped), count invocations and order by code
position. Then behaviour probes: the prober and finalize on a fake tree with real local git repos (instrumented: every
scandir, open, os.open, lstat and subprocess call is logged), and the connect in TEST mode against a fake remote.
Exactly one RESULT line: RESULT: CLEAR, RESULT: TRIAL CLEAR (--trial), or RESULT: STOP (n gates).
"""
import argparse, ast, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, time

TSV_SHA = "50c69a81daab9180311105dbab6b44014a262c2164130ad4c17ce9aee9de4ced"
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
TSV_NAME = "delete-candidates-124.tsv"
ROOT = "/pscratch/sd/j/josephrb"
HOMEP = "/global/homes/j/josephrb"
ALLOWED_PATHS = {ROOT, HOMEP}
PATH_TOKEN = re.compile(r"/(?:pscratch|global|dvs_ro|dvs|gpfs|scratch|cfs)(?:/[A-Za-z0-9._@+-]+)*")
FS_WORD = re.compile(r"(?i)(?<![A-Za-z0-9_])(?:cfs|dvs_ro|dvs|global|gpfs)(?![A-Za-z0-9_])")
RESERVE = "reserve=cpu=0 gpu=0 pscratch=0 cfs=0"
GIT_PREFIX = "[GIT, '-C', root, '-c', 'core.fsmonitor=false', '-c', 'status.showUntrackedFiles=all']"
GIT_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_TERMINAL_PROMPT": "0"}
GIT_SUBS = {"rev-parse": ["rev-parse", "--verify", "-q", "HEAD"], "symbolic-ref": ["symbolic-ref", "-q", "HEAD"],
            "for-each-ref": ["for-each-ref", "--format=%(objectname) %(refname)", "refs/heads", "refs/stash"],
            "status": ["status", "--porcelain=v1", "--ignored", "-z", "--ignore-submodules=all"]}
ALLOW = {"ALLOW_DIRS": ["__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".ipynb_checkpoints", "build",
                        ".eggs", ".tox", ".nox"], "ALLOW_DIR_SUFFIXES": [".egg-info"],
         "ALLOW_FILE_SUFFIXES": [".pyc", ".pyo", ".o", ".so", ".a"]}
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


def within(node, f):
    return f is not None and any(node is x for x in ast.walk(f))


def U(n):
    return ast.unparse(n) if n is not None else ""


def assigns(tree):
    return {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}


# ---------------------------------------------------------------------------------------------------------- static
def static(pkg):
    say("== 1. inputs and pins")
    P = {k: os.path.join(pkg, k) for k in ("prober.py", "finalize.py", "connect_pscratch_dryrun.sh", TSV_NAME, "prot.txt",
                                           "README.md")}
    for p in P.values():
        if not (os.path.isfile(p) and not os.path.islink(p)):
            gate("FILES", False, "%s missing or a link" % p)
            return False
    tsv = open(P[TSV_NAME]).read().splitlines()
    gate("TSV-PIN", sha(P[TSV_NAME]) == TSV_SHA and len(tsv) == 323, "TSV %s, %d rows + header" % (sha(P[TSV_NAME])[:12], len(tsv) - 1))
    prot = [l.strip() for l in open(P["prot.txt"]).read().splitlines() if l.strip()]
    gate("PROT-36", sha(P["prot.txt"]) == PROT_SHA and len(prot) == 36, "prot %s, %d lines" % (sha(P["prot.txt"])[:12], len(prot)))
    pr, fz, con = open(P["prober.py"]).read(), open(P["finalize.py"]).read(), open(P["connect_pscratch_dryrun.sh"]).read()
    pins = dict(re.findall(r"^(PROBER_SHA|TSV_SHA|PROT_SHA)=([0-9a-f]{64})$", con, re.M))
    gate("PINS", pins == {"PROBER_SHA": sha(P["prober.py"]), "TSV_SHA": TSV_SHA, "PROT_SHA": PROT_SHA},
         "connect pins prober %s tsv %s prot %s" % tuple(pins.get(k, "-")[:12] for k in ("PROBER_SHA", "TSV_SHA", "PROT_SHA")))
    t1 = re.findall(r'^TSV_SHA = "([0-9a-f]{64})"$', pr, re.M)
    t2 = re.findall(r'^TSV_SHA = "([0-9a-f]{64})"$', fz, re.M)
    gate("TSV-SHA-EVERYWHERE", t1 == [TSV_SHA] and t2 == [TSV_SHA], "prober and finalize pin the TSV sha once each")

    say("== 2. path gates (STRICT: the whole text, comments and docstrings included; every occurrence)")
    for name, whole, n_res in (("prober.py", pr, 0), ("finalize.py", fz, 0), ("connect", con, 1)):
        toks = [m.group(0) for m in PATH_TOKEN.finditer(whole)]
        bad = [t for t in toks if t.rstrip("/") not in ALLOWED_PATHS]
        gate("PATHS-%s" % name, not bad, "%d path tokens; outside {%s}: %s" % (len(toks), ", ".join(sorted(ALLOWED_PATHS)), bad[:6]))
        rest = PATH_TOKEN.sub(lambda m: "" if m.group(0).rstrip("/") in ALLOWED_PATHS else m.group(0), whole)
        res = rest.count(RESERVE)
        words = FS_WORD.findall(rest.replace(RESERVE, ""))
        gate("NO-CFS-%s" % name, not words and res == n_res,
             "cfs/dvs/global/gpfs words outside the allowed paths: %s; zero-reserve string %d (want %d)" % (words[:6], res, n_res))

    say("== 3. prober.py (AST)")
    tree = ast.parse(pr)
    A = assigns(tree)
    imps = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} |
                  {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    gate("IMPORTS", imps == ["argparse", "hashlib", "json", "os", "socket", "stat", "subprocess", "sys", "time"], "imports %s" % imps)
    gate("CONSTS", U(A.get("ROOT")) == "'%s'" % ROOT and U(A.get("HOME_PREFIX")) == "'%s/'" % HOMEP and U(A.get("PROT_LINES")) == "36"
         and U(A.get("TSV_SHA")) == "'%s'" % TSV_SHA and U(A.get("N_ROWS")) == "322" and U(A.get("GIT")) == "'/usr/bin/git'"
         and U(A.get("ROOT_REAL")) == "'%s'" % ROOT, "ROOT, ROOT_REAL, HOME_PREFIX, PROT_LINES 36, TSV_SHA, N_ROWS 322, GIT /usr/bin/git")
    gate("PY36", not [n for n in ast.walk(tree) if type(n).__name__ in ("JoinedStr", "NamedExpr")]
         and not [k for c in calls(tree) for k in c.keywords if k.arg in ("capture_output", "text")]
         and "removeprefix" not in pr and "removesuffix" not in pr, "no f-strings, walrus, capture_output/text=, removeprefix")
    names = [dotted(c.func) for c in calls(tree)]
    banned = [n for n in names if re.fullmatch(r"os\.(walk|listdir|system|popen|exec\w*|spawn\w*|fdopen|stat|readlink|chmod|chown|"
                                              r"remove|unlink|rename|replace|rmdir|removedirs|makedirs|utime|truncate|symlink|link|write|"
                                              r"chdir|kill)|io\.\w+|shutil\.\w+|subprocess\.(?!run$|TimeoutExpired$)\w+|.*\.is_(dir|file|symlink)|"
                                              r"os\.path\.(getsize|getatime|exists)|.*\.(write_text|write_bytes|unlink|rmdir|touch)", n)]
    gate("NO-WRITE-DELETE-APIS", not banned, "banned calls %s" % banned)
    envr = [n for n in ast.walk(tree) if (isinstance(n, ast.Attribute) and n.attr in ("environ", "environb", "getenv", "putenv"))
            or (isinstance(n, ast.Name) and n.id in ("environ", "getenv"))]
    gate("NO-ENVIRON", not envr, "the prober reads no environment variable (git gets a scratch env): %d uses" % len(envr))
    ge = fn(tree, "git_env")
    want_env = "return {" + ", ".join("'%s': %s" % (k, "run_dir" if k == "HOME" else repr(v)) for k, v in
                                      [("PATH", "/usr/bin:/bin"), ("LANG", "C"), ("LC_ALL", "C"), ("HOME", None),
                                       ("GIT_OPTIONAL_LOCKS", "0"), ("GIT_CONFIG_NOSYSTEM", "1"), ("GIT_TERMINAL_PROMPT", "0")]) + "}"
    gate("GIT-ENV", ge is not None and [U(s) for s in ge.body] == [want_env] and "self.env = git_env(run_dir)" in U(fn(tree, "__init__")),
         "git_env() is exactly the scratch env with GIT_OPTIONAL_LOCKS=0, HOME = run dir; self.env = git_env(run_dir)")
    runs = [c for c in calls(tree) if dotted(c.func) == "subprocess.run"]
    gf = fn(tree, "git")
    kw = {k.arg: U(k.value) for k in runs[0].keywords} if len(runs) == 1 else {}
    gate("GIT-ONE-SITE", len(runs) == 1 and within(runs[0], gf) and [U(x) for x in runs[0].args] == ["argv"]
         and kw.get("env") == "self.env" and kw.get("timeout") == "limit" and kw.get("stdin") == "subprocess.DEVNULL"
         and kw.get("cwd") == "self.run_dir" and ("argv = %s + args" % GIT_PREFIX) in U(gf),
         "one subprocess.run, in git(): argv = %s + args, env=self.env, timeout, stdin DEVNULL" % GIT_PREFIX)
    gcalls = [c for c in calls(tree) if dotted(c.func) == "self.git"]
    pg = fn(tree, "probe_git")
    subs = []
    for c in gcalls:
        lst = c.args[1] if len(c.args) == 2 and isinstance(c.args[1], ast.List) else None
        subs.append([x.value for x in lst.elts] if lst is not None and all(isinstance(x, ast.Constant) for x in lst.elts) else None)
    gate("GIT-CALLS", len(gcalls) == 4 and all(within(c, pg) and U(c.args[0]) == "root" for c in gcalls)
         and sorted(map(str, subs)) == sorted(map(str, GIT_SUBS.values())),
         "4 git calls, all in probe_git with -C root, argv exactly %s" % sorted(GIT_SUBS))
    prb, prr = fn(tree, "probe"), fn(tree, "probe_root")
    gate("GIT-ROOT-FROM-TSV", "root = row['path']" in U(prb) and U(prb).count("self.probe_root(root, rec)") == 1
         and U(prr).count("return self.probe_git(root, rec)") == 1 and "root =" not in U(prr) and "root =" not in U(pg)
         and len([c for c in calls(tree) if dotted(c.func) == "self.probe_root"]) == 1
         and len([c for c in calls(tree) if dotted(c.func) == "self.probe_git"]) == 1,
         "the -C root is row['path'] from the pinned TSV, passed unchanged probe -> probe_root -> probe_git -> git")
    gate("STATUS-READONLY", "--ignored" in pr and not re.search(r"'(fetch|pull|push|clone|gc|prune|checkout|reset|clean|commit|add|"
                                                                r"update-index|config|remote|worktree|maintenance|stash|repack|fsck)'", pr),
         "no write/network git subcommand string anywhere in the prober")
    opens = [c for c in calls(tree) if dotted(c.func) == "open"]
    ro, mf = fn(tree, "read_own"), fn(tree, "main")
    mode = lambda c: U(c.args[1]) if len(c.args) > 1 else "'r'"
    w_ok = [c for c in opens if within(c, mf) and mode(c) == "'w'" and isinstance(c.args[0], ast.Call)
            and dotted(c.args[0].func) == "os.path.join" and U(c.args[0].args[0]) == "a.out"]
    gate("OPEN-SITES", len(opens) == 3 and len([c for c in opens if within(c, ro) and mode(c) == "'rb'"]) == 1 and len(w_ok) == 2,
         "open(): 1 read in read_own ('rb'), 2 writes os.path.join(a.out, ...) in main (%d sites)" % len(opens))
    oo = [c for c in calls(tree) if dotted(c.func) == "os.open"]
    rs = fn(tree, "read_small")
    gate("OS-OPEN-READONLY", len(oo) == 1 and within(oo[0], rs) and U(oo[0].args[1]) == "os.O_RDONLY | os.O_NOFOLLOW"
         and U(oo[0].args[0]) == "self.inside(root, path)", "os.open once: read_small, O_RDONLY|O_NOFOLLOW, via inside()")
    mk = [c for c in calls(tree) if dotted(c.func) == "os.mkdir"]
    mt = U(mf)
    gate("MKDIR-RUNDIR", len(mk) == 1 and U(mk[0]) == "os.mkdir(a.out, 448)"
         and 0 <= mt.find("a.out = own_path(a.out, 'out dir')") < mt.find("if not is_under(a.out, run_dir) or a.out == run_dir or os.path.lexists(a.out):")
         < mt.find("os.mkdir(a.out, 448)"), "one mkdir: the out dir, a new dir inside the run dir")
    ow, od = fn(tree, "own_path"), fn(tree, "own_dir")
    owt, odt = U(ow), U(od)
    gate("OWN-PATH", ow is not None and 0 <= owt.find("if not p.startswith(HOME_PREFIX):") < owt.find("if '/../' in p + '/':")
         < owt.find("if os.path.islink(os.path.dirname(p)):") and U(ro).startswith("def read_own(path, what):\n    path = own_path(path, what)")
         and mt.count("own_path(a.run_dir") == 0 and "a.out = own_path(a.out, 'out dir')" in mt,
         "own_path (files INSIDE the run dir): prefix, no '..', parent not a link; never applied to the run dir")
    gate("OWN-DIR", od is not None and mt.count("run_dir = own_dir(a.run_dir, 'run dir')") == 1
         and 0 <= odt.find("if not p.startswith(HOME_PREFIX):") < odt.find("if '/../' in p + '/':") < odt.find("s = os.lstat(p)")
         < odt.find("if stat.S_ISLNK(s.st_mode):") < odt.find("if not stat.S_ISDIR(s.st_mode):") < odt.find("if s.st_uid != os.getuid():")
         < odt.find("if stat.S_IMODE(s.st_mode) != 448:") and "islink" not in odt and "dirname" not in odt,
         "own_dir (the run dir, by itself): prefix, no '..', lstat: not a link, a dir, ours, 0700; its parent is NOT checked")
    rp = [c for c in calls(tree) if dotted(c.func) == "os.path.realpath"]
    gate("REALPATH-TOP", len(rp) == 1 and within(rp[0], mf) and U(rp[0]) == "os.path.realpath(ROOT)"
         and 0 <= mt.find("if a.root != ROOT:") < mt.find("real = os.path.realpath(ROOT)") < mt.find("if real != ROOT_REAL:")
         < mt.find("raw = read_own(a.tsv, 'TSV')"), "the user dir is checked once, by realpath == ROOT_REAL, before anything is read")
    cn = fn(tree, "canon")
    gate("CANON", cn is not None and "is_under(p, ROOT_REAL)" in U(cn) and pr.count("canon(os.path.normpath(") == 2,
         "gitdir / commondir / alternates paths written through the real top are re-spelled under ROOT before the checks")
    sd = [c for c in calls(tree) if dotted(c.func) == "os.scandir"]
    scf = fn(tree, "scan")
    gate("SCANDIR-INSIDE", len(sd) == 1 and within(sd[0], scf) and U(sd[0].args[0]) == "self.inside(root, d)"
         and all(within(c, fn(tree, "probe_deploy")) for c in calls(tree) if dotted(c.func) == "self.scan"),
         "os.scandir once, in scan(), on self.inside(root, d); scan() only from probe_deploy")
    ins = fn(tree, "inside")
    gate("INSIDE", ins is not None and [U(s) for s in ins.body[1:]] == [
        "if not is_under(p, root) or self.protected_or_under(p):\n    raise Refusal('internal: %s is outside the candidate root %s or protected' % (p, root))",
        "return p"], "inside(): refuses anything outside the candidate root or protected")
    iu = fn(tree, "is_under")
    gate("IS-UNDER", iu is not None and "return p == q or p.startswith(q + '/')" in U(iu), "is_under exact or q + '/'")
    st = [c for c in calls(tree) if isinstance(c.func, ast.Attribute) and c.func.attr == "stat"]
    gate("STAT-NOFOLLOW", len(st) >= 2 and all(any(k.arg == "follow_symlinks" and isinstance(k.value, ast.Constant) and k.value.value is False
                                                  for k in c.keywords) for c in st), "%d DirEntry.stat calls, all follow_symlinks=False" % len(st))
    ls = [c for c in calls(tree) if dotted(c.func) == "os.lstat"]
    ch = fn(tree, "chain")
    gate("LSTAT-SITES", all(within(c, ch) or within(c, od) or U(c.args[0]).startswith("self.inside(root, ") for c in ls) and len(ls) == 5,
         "os.lstat: the path chain, own_dir, else only via inside(root, ...) (%d)" % len(ls))
    prt = U(prr)
    gate("ROOT-ORDER", 0 <= prt.find("why = self.chain(root, rec)") < prt.find("return ('EXCLUDED', [why])") < prt.find("gp = root + '/.git'")
         and prt.find("if gtype in ('link', 'other'):") < prt.find("return self.probe_deploy(root, rec)")
         < prt.find("reasons = self.gitdir_reasons(root, gd)") < prt.find("return ('EXCLUDED', reasons)")
         < prt.find("reasons = self.repo_checks(root, gitdir, rec)") < prt.find("return self.probe_git(root, rec)"),
         "probe_root: chain (symlink/gone) -> .git type (link excluded) -> deploy | gitdir checks -> repo checks -> git")
    cht = U(ch)
    gate("CHAIN", 0 <= cht.find("p = ROOT\n") < cht.find("for (i, x) in enumerate(parts):") < cht.find("p = p + '/' + x")
         < cht.find("s = os.lstat(p)") < cht.find("if stat.S_ISLNK(s.st_mode):") < cht.find("if not stat.S_ISDIR(s.st_mode):")
         and cht.count("os.lstat(") == 1 and "os.lstat(ROOT" not in cht and cht.count("p = ROOT\n") == 1,
         "chain: lstat each component BELOW the user dir (never the user dir itself), symlink before dir test")
    gr = U(fn(tree, "gitdir_reasons"))
    gate("GITDIR-REASONS", "if not is_under(gd, root):" in gr and "if self.protected_or_under(gd):" in gr
         and "a != ROOT and is_under(gd, a)" in gr, "gitdir outside root / protected / inside a protected ancestor")
    rc = U(fn(tree, "repo_checks"))
    gate("REPO-CHECKS", "for name in ('config', 'commondir', 'objects/info/alternates'):" in rc and "'[filter' in" in rc
         and "if not is_under(q, root):" in rc, "filter driver, commondir and alternates checks")
    gate("URL-REDACT", "return scheme + sep + auth.rsplit('@', 1)[-1] + slash + path" in U(fn(tree, "redact_url"))
         and "rec['remote_urls'] = [redact_url(" in rc, "remote urls are recorded with any user:password@ part removed")
    pgt = U(pg)
    gate("NEEDS-OWNER-RULES", "un_bad = [p for p in untracked if not allowlisted(p)]" in pgt and "ig_bad = [p for p in ignored if not allowlisted(p)]" in pgt
         and "return ('NEEDS-OWNER', reasons) if reasons else ('SAFE-PENDING-ORIGIN'" in pgt and "if changed:" in pgt and "if un_bad:" in pgt
         and "if ig_bad:" in pgt, "modified, untracked or ignored outside the allowlist -> NEEDS-OWNER")
    gate("ALLOWLIST", all(U(A.get(k)) == U(ast.parse(repr(tuple(v))).body[0].value) for k, v in ALLOW.items())
         and all(x in open(P["README.md"]).read() for v in ALLOW.values() for x in v), "allowlist exact, and every item in the README")
    pdt = U(fn(tree, "probe_deploy"))
    gate("DEPLOY", "return ('NEEDS-OWNER'," in pdt and pdt.count("follow_symlinks=False") == 2 and "if self.left() <= 0:" in pdt,
         "deploy: NEEDS-OWNER, no-follow stats, timeout")
    gate("CAP", "self.deadline = time.monotonic() + cap_s" in U(fn(tree, "__init__")) and "if self.over():" in U(prb)
         and "self.root_deadline = time.monotonic() + self.per_root_s" in U(prb) and "limit = self.left()" in U(gf)
         and "if not 60 <= a.cap_s <= 5400 or not 10 <= a.per_root_s <= 600:" in mt, "total cap 5400 s and per-root timeout")
    gate("TSV-GATES", "if not got == a.tsv_sha == TSV_SHA:" in mt and "if len(rows) != N_ROWS:" in U(fn(tree, "load_rows"))
         and "if y.startswith(x + '/'):" in mt and "if any((is_under(p, q) or is_under(q, p) for q in protected)):" in mt
         and "if len(prot_all) != PROT_LINES:" in mt and "if a.root != ROOT:" in mt,
         "TSV sha re-check, row count, nested pairs, protected overlap, prot 36, root")

    say("== 4. finalize.py (AST)")
    ft = ast.parse(fz)
    fr = [c for c in calls(ft) if dotted(c.func) == "subprocess.run"]
    fg = fn(ft, "git")
    gate("FIN-GIT-SITE", len(fr) == 1 and within(fr[0], fg) and U(fr[0].args[0]) == "['git', '-C', repo] + args"
         and any(k.arg == "env" and U(k.value) == "git_env()" for k in fr[0].keywords)
         and "env['GIT_OPTIONAL_LOCKS'] = '0'" in U(fn(ft, "git_env")), "one subprocess.run: git -C repo, env with GIT_OPTIONAL_LOCKS=0")
    fsubs = [c.args[1].elts[0].value for c in calls(ft) if dotted(c.func) == "git" and len(c.args) == 2 and isinstance(c.args[1], ast.List)
             and c.args[1].elts and isinstance(c.args[1].elts[0], ast.Constant)]
    gate("FIN-GIT-CALLS", sorted(fsubs) == ["cat-file", "fetch", "for-each-ref", "ls-remote", "merge-base", "rev-parse"] and fsubs.count("fetch") == 1,
         "finalize git: cat-file, for-each-ref --contains, rev-parse, ls-remote --tags (evidence/*), merge-base --is-ancestor, and ONE fetch origin: %s" % sorted(fsubs))
    fn_names = [dotted(c.func) for c in calls(ft)]
    fb = [n for n in fn_names if re.fullmatch(r"os\.(remove|unlink|rmdir|removedirs|makedirs|rename|replace|system|popen)|shutil\.\w+", n)]
    fmk = [c for c in calls(ft) if dotted(c.func) == "os.mkdir"]
    fop = [c for c in calls(ft) if dotted(c.func) == "open"]
    fw = [c for c in fop if len(c.args) > 1 and U(c.args[1]) == "'w'"]
    gate("FIN-WRITES", not fb and len(fmk) == 1 and U(fmk[0]) == "os.mkdir(a.out)" and len(fw) == 3
         and all(U(c.args[0]).startswith("os.path.join(a.out, ") for c in fw), "finalize writes only 3 files in a new out dir")
    fmt = U(fn(ft, "main"))
    gate("FIN-RULES", re.search(r"\(?v, reasons\)? = \('EXCLUDED', \['HEAD not on origin'\]\)", fmt) is not None and "if ref is None:" in fmt
         and "if v not in VERDICTS:" in fmt and "die('probe.json does not match the pinned TSV row for row')" in fmt
         and "die('git fetch origin failed: %s' % err)" in fmt, "HEAD not on origin -> EXCLUDED; probe must match the TSV; fetch fails closed")

    say("== 5. connect (code only)")
    cc = sh_code(con)
    ssh = re.findall(r"(?:^|[\s;|&(])(?:/usr/bin/)?ssh\s", cc)
    hosts = re.findall(r"(?<![A-Za-z0-9_.-])[A-Za-z0-9_.-]*nersc\.gov[A-Za-z0-9_.-]*", cc)
    gate("ONE-SSH", len(ssh) == 1 and hosts == ["saul.nersc.gov"], "%d ssh invocation(s); host tokens %s" % (len(ssh), hosts))
    gate("NO-COPY-TOOLS", not re.search(r"(?:^|[\s;|&(])(scp|rsync|sftp|ssh-keygen|curl|wget|git)\s", cc), "no scp/rsync/sftp/curl/git in the connect")
    gate("NO-CERT", not re.search(r"cert", cc, re.I), "cov2d never reads the cert")
    pos = cc.find
    gate("TOKEN-BEFORE-SSH", 0 <= pos('[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die') < pos('|| die "token $TOKEN is not exactly one HELD block in $LOCK"')
         < pos(RESERVE) < pos("/usr/bin/ssh "), "token regex, HELD block, zero reserve, then ssh")
    body = cc[cc.find("REMOTE_BODY='"):cc.find("REMOTE_SCRIPT=\"")]
    bp = body.find
    order = [bp("unset PYTHONPATH PYTHONHOME"), bp('case "$(hostname -s)" in login[0-9][0-9]) ;;'), bp('[ "$HOME" = /global/homes/j/josephrb ] ||'),
             bp('q=$(squeue --all -h -u josephrb'), bp('[ "$qrc" = 0 ] || {'), bp('[ -z "$q" ] || {'), bp('sa=$(sacct -X -n -P -u josephrb'),
             bp('[ "$src" = 0 ] || {'), bp('[ -z "$s" ] || {'), bp('T=$(mktemp -d "$HOME/.psdry.XXXXXX")'), bp('trap "rm -rf -- \\"$T\\"" EXIT'),
             bp('[ "$sums" = "$WANT_SUMS" ] ||'), bp('nice -n 19 /usr/bin/python3 -I -B "$T/prober.py"')]
    gate("REMOTE-ORDER", all(x >= 0 for x in order) and order == sorted(order),
         "remote: unset env, loginNN, HOME, squeue --all (rc, empty), sacct (rc, no unended), mktemp, trap rm, sha re-check, python (%s)" % order)
    INV = r"(?:^|[;&|(]\s*|\$\(\s*)%s\b[^\n]*"
    sq = re.findall(INV % "squeue", body, re.M)
    gate("SQUEUE-ALL", len(sq) == 1 and re.search(r"squeue --all\b", sq[0]) is not None, "every squeue has --all: %s" % sq)
    gate("SACCT-UNENDED", len(re.findall(INV % "sacct", body, re.M)) == 1 and "PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING" in body,
         "one sacct; unended states refuse")
    rms = re.findall(r"(?:^|[\s;|&(\"])(rm|rmdir|unlink|mv|shred|truncate)\s[^\n]*", cc)
    mks = re.findall(r"(?:^|[\s;|&(])mkdir\s[^\n]*", cc)
    gate("RM-MKDIR", len(rms) == 1 and 'rm -rf -- \\"$T\\"" EXIT' in cc and len(re.findall(r"\brm\b", cc)) == 1
         and len(mks) == 1 and 'mkdir "$OUTDIR" || die' in cc and cc.count("mktemp -d") == 1,
         "one rm (the trap on the private dir), one local mkdir (OUTDIR), one remote mktemp under HOME: rm %d mkdir %d" % (len(rms), len(mks)))
    gate("ONE-PYTHON", len(re.findall(r"/usr/bin/python3\s", body)) == 1 and not re.findall(r"(?:^|[\s;|&(])python3?\s", body), "one python (the prober)")
    gate("PROBER-ARGS", '--root /pscratch/sd/j/josephrb --tsv "$T/candidates.tsv"' in body and '--cap-s 5400 --per-root-s 300 --run-dir "$T" --out "$T/out"' in body
         and len(re.findall(r"--cap-s\s", body)) == 1, "prober argv: exact root, cap 5400, per-root 300, run dir $T")
    walls = re.findall(r"^  HOMED=\$HOME; WALL=([0-9]+)\s*$", cc, re.M)
    gate("WALL-FITS-CAP", walls == ["6000"], "real-mode wall %s s >= cap 5400 + 600" % walls)
    gate("REMOTE-EXITS", body.count("exit 5") == 5 and body.count("exit 4") == 2, "job gates exit 5 (5 sites), host/HOME exit 4 (2)")
    gate("SHA-RECHECK", "WANT_SUMS='$PROBER_SHA $TSV_SHA $PROT_SHA'" in cc and "WANT_TSV='$TSV_SHA'" in cc and '--tsv-sha "$WANT_TSV"' in body,
         "the remote re-checks the shipped shas; the prober re-checks the TSV sha")
    return True


# -------------------------------------------------------------------------------------------------------- behaviour
HARNESS = r'''
import builtins, json, os, subprocess, sys
sys.path.insert(0, sys.argv[1])
LOG = {"scandir": [], "open": [], "os_open": [], "lstat": [], "git": []}
RUN_DIR = sys.argv[2]
rs, ro, roo, rl, rr = os.scandir, builtins.open, os.open, os.lstat, subprocess.run
def sd(p):
    LOG["scandir"].append(os.fspath(p)); return rs(p)
def op(p, mode="r", *a, **k):
    LOG["open"].append([os.fspath(p), mode]); return ro(p, mode, *a, **k)
def oop(p, flags, *a, **k):
    LOG["os_open"].append([os.fspath(p), flags]); return roo(p, flags, *a, **k)
def ls(p, *a, **k):
    LOG["lstat"].append(os.fspath(p)); return rl(p, *a, **k)
def run(argv, *a, **k):
    LOG["git"].append({"argv": list(argv), "env": k.get("env")}); return rr(argv, *a, **k)
os.scandir, builtins.open, os.open, os.lstat, subprocess.run = sd, op, oop, ls, run
import prober
sys.argv = ["prober.py"] + json.loads(sys.argv[3])
try:
    rc = prober.main()
except prober.Refusal as e:
    print("REFUSED: %s" % e); rc = 3
print("HARNESS " + json.dumps({"rc": rc, "log": LOG}))
'''


def sh(cmd, cwd=None, env=None):
    e = {"PATH": "/usr/bin:/bin", "HOME": env or "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
         "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    r = subprocess.run(cmd, cwd=cwd, env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    if r.returncode:
        raise RuntimeError("%s: %s" % (cmd, r.stderr))
    return r.stdout.strip()


def snapshot(R):
    snap = {}
    for dp, dn, fns in os.walk(R):
        for x in dn + fns:
            p = os.path.join(dp, x)
            s = os.lstat(p)
            snap[p] = (s.st_mode, s.st_size, s.st_mtime_ns, s.st_ino)
    return snap


def build_tree(base, home_link, root_link):
    """The user dir R and home H, each either a plain dir or (as on NERSC for the home) a SYMLINK to a real dir."""
    R = os.path.join(base, "pscratch/sd/j/josephrb"); H = os.path.join(base, "global/homes/j/josephrb")
    for p, link, real in ((R, root_link, os.path.join(base, "lustre/real-user")), (H, home_link, os.path.join(base, "homereal/u"))):
        if link:
            os.makedirs(real); os.makedirs(os.path.dirname(p), exist_ok=True); os.symlink(real, p)
        else:
            os.makedirs(p)
    G = ["/usr/bin/git"]
    origin = os.path.join(base, "origin.git")
    sh(G + ["init", "-q", "--bare", "-b", "main", origin])
    seed = os.path.join(base, "seed")
    sh(G + ["clone", "-q", origin, seed])
    open(os.path.join(seed, "a.py"), "w").write("x = 1\n")
    open(os.path.join(seed, ".gitignore"), "w").write("__pycache__/\n*.pyc\ndata/\n")
    sh(G + ["add", "."], seed); sh(G + ["commit", "-q", "-m", "c1"], seed); sh(G + ["push", "-q", "origin", "HEAD:main"], seed)
    for br, tag in (("feat", "evidence/keep-1"), ("feat2", None)):     # pushed branches off main: one tagged, one not
        sh(G + ["checkout", "-q", "-b", br, "main"], seed); open(os.path.join(seed, br + ".py"), "w").write(br + "\n")
        sh(G + ["add", "."], seed); sh(G + ["commit", "-q", "-m", br], seed); sh(G + ["push", "-q", "origin", br], seed)
        if tag:
            sh(G + ["tag", "-a", "-m", "keep", tag], seed); sh(G + ["push", "-q", "origin", "refs/tags/" + tag], seed)
    sh(G + ["checkout", "-q", "main"], seed)

    def clone(rel):
        p = os.path.join(R, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        sh(G + ["clone", "-q", origin, p]); return p
    c = clone("runA/clean"); os.makedirs(os.path.join(c, "__pycache__")); open(os.path.join(c, "__pycache__/a.cpython.pyc"), "w").write("x")
    d = clone("runB/dirty"); open(os.path.join(d, "a.py"), "a").write("y = 2\n")
    j = clone("runC/junk"); open(os.path.join(j, "notes.txt"), "w").write("mine\n"); os.makedirs(os.path.join(j, "__pycache__"))
    open(os.path.join(j, "__pycache__/b.pyc"), "w").write("x")
    os.makedirs(os.path.join(j, "data")); open(os.path.join(j, "data/result.npz"), "w").write("r")
    q = clone("runC/pyconly"); os.makedirs(os.path.join(q, "build/lib")); open(os.path.join(q, "build/lib/m.o"), "w").write("o")
    os.makedirs(os.path.join(q, "pkg.egg-info")); open(os.path.join(q, "pkg.egg-info/PKG-INFO"), "w").write("p")
    open(os.path.join(q, "x.pyc"), "w").write("p")
    os.makedirs(os.path.join(R, "runD"))
    sh(G + ["-C", c, "worktree", "add", "-q", os.path.join(R, "runD/wt-x")])
    el = os.path.join(base, "elsewhere"); sh(G + ["clone", "-q", origin, el])
    os.makedirs(os.path.join(R, "runE")); os.symlink(el, os.path.join(R, "runE/linkroot"))
    for rel, n in (("runF/deploy-a/bin/run.sh", 10), ("runF/deploy-a/bin/x", 3), ("runF/deploy-a/out/r1.json", 5), ("runF/deploy-a/top.txt", 7)):
        p = os.path.join(R, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write("d" * n)
    os.symlink(el, os.path.join(R, "runF/deploy-a/link-out"))
    os.makedirs(os.path.join(R, "runG"))
    pr_ = clone("protrepo"); os.makedirs(os.path.join(pr_, ".git/worktrees/p"))
    os.makedirs(os.path.join(R, "runH/wt-p")); open(os.path.join(R, "runH/wt-p/.git"), "w").write("gitdir: %s/.git/worktrees/p\n" % pr_)
    open(os.path.join(R, "runH/wt-p/f.txt"), "w").write("w")
    u = clone("runI/unpushed"); open(os.path.join(u, "b.py"), "w").write("b\n"); sh(G + ["add", "b.py"], u); sh(G + ["commit", "-q", "-m", "local"], u)
    lb = clone("runJ/localbr"); sh(G + ["checkout", "-q", "-b", "side"], lb); open(os.path.join(lb, "s.py"), "w").write("s\n")
    sh(G + ["add", "s.py"], lb); sh(G + ["commit", "-q", "-m", "side"], lb); sh(G + ["checkout", "-q", "main"], lb)
    for rel, br in (("runL/tagged", "feat"), ("runM/branchonly", "feat2")):
        sh(G + ["checkout", "-q", br], clone(rel))
    fl = clone("runK/filter"); open(os.path.join(fl, ".git/config"), "a").write('[filter "lfs"]\n\tclean = git-lfs clean -- %f\n')
    rows = [("runA", "git-dir", "runA/clean"), ("runB", "git-dir", "runB/dirty"), ("runC", "git-dir", "runC/junk"),
            ("runC", "git-dir", "runC/pyconly"), ("runD", "git-file", "runD/wt-x"), ("runE", "git-dir", "runE/linkroot"),
            ("runF", "deploy", "runF/deploy-a"), ("runG", "git-dir", "runG/gone"), ("runH", "git-file", "runH/wt-p"),
            ("runI", "git-dir", "runI/unpushed"), ("runJ", "git-dir", "runJ/localbr"), ("runK", "git-dir", "runK/filter"),
            ("runL", "git-dir", "runL/tagged"), ("runM", "git-dir", "runM/branchonly")]
    tsv = "n\trun\tkind\tinodes\tbytes_GiB\tnewest_mtime\tpath\n" + "".join(
        "%d\t%s\t%s\t10\t0.01\t2026-01-01T00:00:00Z\t%s\n" % (i, r, k, os.path.join(R, p)) for i, (r, k, p) in enumerate(rows, 1))
    want = {"runA/clean": ("SAFE-PENDING-ORIGIN", "NEEDS-OWNER"), "runB/dirty": ("NEEDS-OWNER", "NEEDS-OWNER"),
            "runC/junk": ("NEEDS-OWNER", "NEEDS-OWNER"), "runC/pyconly": ("SAFE-PENDING-ORIGIN", "SAFE"),
            "runD/wt-x": ("EXCLUDED", "EXCLUDED"), "runE/linkroot": ("EXCLUDED", "EXCLUDED"), "runF/deploy-a": ("NEEDS-OWNER", "NEEDS-OWNER"),
            "runG/gone": ("EXCLUDED", "EXCLUDED"), "runH/wt-p": ("EXCLUDED", "EXCLUDED"), "runI/unpushed": ("SAFE-PENDING-ORIGIN", "EXCLUDED"),
            "runJ/localbr": ("SAFE-PENDING-ORIGIN", "NEEDS-OWNER"), "runK/filter": ("EXCLUDED", "EXCLUDED"),
            "runL/tagged": ("SAFE-PENDING-ORIGIN", "SAFE"), "runM/branchonly": ("SAFE-PENDING-ORIGIN", "NEEDS-OWNER")}
    return R, H, origin, el, pr_, tsv, want


def rewrite(src, pairs):
    for a, b in pairs:
        if src.count(a) != 1:
            return None, a
        src = src.replace(a, b)
    return src, None


def behaviour(pkg, home_link, root_link, sfx):
    """sfx "" = the NERSC case (home is a symlink); -PLAINHOME = a plain home dir; -LINKROOT = home AND user dir links."""
    say("== 6%s. prober + finalize behaviour probe (fake tree, real local git; home %s, user dir %s)"
        % (sfx, "a SYMLINK" if home_link else "a plain dir", "a SYMLINK" if root_link else "a plain dir"))

    def g(name, ok, detail=""):
        return gate(name + sfx, ok, detail)
    td = tempfile.mkdtemp(prefix="psdfence.")
    try:
        R, H, origin, el, prot_repo, tsv, want = build_tree(td, home_link, root_link)
        prot = [prot_repo]
        run_dir = os.path.join(H, "run"); os.mkdir(run_dir); os.chmod(run_dir, 0o700)
        tsvp = os.path.join(run_dir, "c.tsv"); open(tsvp, "w").write(tsv)
        tsha = sha(tsvp)
        pad = ["/elsewhere/pad%02d" % i for i in range(35)]
        protp = os.path.join(run_dir, "prot.txt"); open(protp, "w").write("\n".join(prot + pad) + "\n")
        code = os.path.join(td, "code"); os.makedirs(code)
        src0 = open(os.path.join(pkg, "prober.py")).read()
        src, miss = rewrite(src0, [
            ('ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = %r\n' % R), ('HOME_PREFIX = "/global/homes/j/josephrb/"\n', 'HOME_PREFIX = %r\n' % (H + "/")),
            ('ROOT_REAL = "/pscratch/sd/j/josephrb"   #', 'ROOT_REAL = %r   #' % os.path.realpath(R)),
            ('TSV_SHA = "%s"\n' % TSV_SHA, 'TSV_SHA = %r\n' % tsha), ("N_ROWS = 322\n", "N_ROWS = 14\n"), ("PROT_LINES = 36\n", "PROT_LINES = 36\n")])
        if not g("PROBE-REWRITE", src is not None, "ROOT, ROOT_REAL, HOME_PREFIX, TSV_SHA, N_ROWS, PROT_LINES each rewritten exactly once (missing: %r)" % (miss,)):
            return
        open(os.path.join(code, "prober.py"), "w").write(src)
        open(os.path.join(td, "harness.py"), "w").write(HARNESS)
        before = snapshot(R)

        def harness(args, rd=run_dir):
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(td, "harness.py"), code, rd, json.dumps(args)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=600)
            hl = [l for l in r.stdout.splitlines() if l.startswith("HARNESS ")]
            return r, (json.loads(hl[-1][8:]) if hl else None)
        args = ["--root", R, "--tsv", tsvp, "--tsv-sha", tsha, "--prot", protp, "--cap-s", "300", "--per-root-s", "60",
                "--run-dir", run_dir, "--out", os.path.join(run_dir, "out")]
        r, h = harness(args)
        if not g("PROBE-RUN", r.returncode == 0 and h is not None and h["rc"] == 0, "rc %s %s" % (r.returncode, (r.stderr or r.stdout)[-400:])):
            return
        L = json.load(open(os.path.join(run_dir, "out", "probe.json")))
        got = {os.path.relpath(x["path"], R): x for x in L["roots"]}
        bad = {k: (got[k]["verdict"], got[k]["reasons"]) for k, (v, _) in want.items() if got.get(k, {}).get("verdict") != v}
        g("PROBE-VERDICTS", not bad and len(got) == len(want), "remote verdicts as designed; wrong: %s" % bad)
        lg = h["log"]
        tsv_roots = {os.path.join(R, k) for k in want}
        envs_ok = all(g["env"] == dict(GIT_ENV, HOME=run_dir) for g in lg["git"])
        argv_ok = all(g["argv"][:7] == ["/usr/bin/git", "-C", g["argv"][2], "-c", "core.fsmonitor=false", "-c", "status.showUntrackedFiles=all"]
                      and g["argv"][2] in tsv_roots and g["argv"][7:] in list(GIT_SUBS.values()) for g in lg["git"])
        gitted = {os.path.relpath(g["argv"][2], R) for g in lg["git"]}
        g("PROBE-GIT-CALLS", lg["git"] and envs_ok and argv_ok and gitted == {"runA/clean", "runB/dirty", "runC/junk", "runC/pyconly", "runL/tagged", "runM/branchonly",
                                                                               "runI/unpushed", "runJ/localbr"},
             "%d git calls: exact scratch env (GIT_OPTIONAL_LOCKS=0), -C a TSV root, fixed argv; git ran only for %s" % (len(lg["git"]), sorted(gitted)))
        sds = lg["scandir"]
        g("PROBE-SCANDIR", sds and all(p == os.path.join(R, "runF/deploy-a") or p.startswith(os.path.join(R, "runF/deploy-a") + "/") for p in sds),
             "%d scandirs, all inside the deploy root" % len(sds))
        touched = [p for k in ("scandir", "lstat") for p in lg[k]] + [p for p, _ in lg["open"]] + [p for p, _ in lg["os_open"]]
        g("PROBE-NO-PROTECTED", not [p for p in touched if p == prot_repo or p.startswith(prot_repo + "/")]
             and not [g for g in lg["git"] if g["argv"][2].startswith(prot_repo)], "nothing under the protected repo was lstat'd, listed, opened or git'd")
        g("PROBE-NO-FOLLOW", not [p for p in touched if p == el or p.startswith(el + "/")], "nothing behind the symlinked root or the deploy link")
        wr = [p for p, m in lg["open"] if set(m) & set("wax+")]
        g("PROBE-WRITES", all(p.startswith(run_dir + "/") for p in wr) and len(wr) == 2
             and all(p == os.devnull or not (f & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)) for p, f in lg["os_open"]),
             "write opens %s only in the run dir; os.open read-only (subprocess's own /dev/null aside)" % [os.path.basename(p) for p in wr])
        after = snapshot(R)
        diff = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
        g("PROBE-TREE-UNCHANGED", not diff, "every path under the fake user dir unchanged (mode, size, mtime, inode): %s" % diff[:4])
        wt = got.get("runD/wt-x", {}); wp = got.get("runH/wt-p", {})
        g("PROBE-GITFILE", os.path.realpath(wt.get("main_repo") or "-") == os.path.realpath(os.path.join(R, "runA/clean")) and any("outside the root" in x for x in wt.get("reasons", []))
             and any("protected" in x for x in wp.get("reasons", [])), "worktree: outside gitdir + main repo noted; gitdir under protected flagged")
        g("PROBE-REMOTE-URL", got.get("runA/clean", {}).get("remote_urls") == [origin], "a clone's remote url is recorded")
        dep = got.get("runF/deploy-a", {})
        ch = {c["name"]: c["entries"] for c in dep.get("top_children", [])}
        g("PROBE-DEPLOY", ch == {"bin": 3, "out": 2, "top.txt": 1, "link-out": 1} and dep.get("entries") == 7,
             "deploy children by entry count %s (link counted, not followed)" % ch)
        j = got.get("runC/junk", {})
        g("PROBE-CLASSIFY", sorted(j.get("first_not_allowlisted", [])) == ["data/result.npz", "notes.txt"]
             and got.get("runC/pyconly", {}).get("untracked_not_allowlisted") == 0 and got.get("runB/dirty", {}).get("changed") == 1,
             "junk: notes.txt + data/result.npz flagged, __pycache__ not; pyconly: build/, egg-info, .pyc all allowlisted; dirty: 1 modified")
        # finalize
        lap = os.path.join(td, "laptop"); sh(["/usr/bin/git", "clone", "-q", origin, lap])
        fz = os.path.join(td, "fin1")
        ftsv = os.path.join(td, "ftsv"); os.makedirs(ftsv)
        fsrc, miss = rewrite(open(os.path.join(pkg, "finalize.py")).read(), [('TSV_SHA = "%s"\n' % TSV_SHA, 'TSV_SHA = %r\n' % tsha)])
        if not g("PROBE-REWRITE-FIN", fsrc is not None, "finalize TSV_SHA rewritten exactly once"):
            return
        open(os.path.join(code, "finalize.py"), "w").write(fsrc)
        fenv = {"PATH": "/usr/bin:/bin", "HOME": td, "GIT_CONFIG_NOSYSTEM": "1"}
        r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(code, "finalize.py"), "--probe", os.path.join(run_dir, "out", "probe.json"),
                            "--tsv", tsvp, "--repo", lap, "--out", fz], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                           env=fenv, timeout=300)
        F = json.load(open(os.path.join(fz, "dryrun.json"))) if r.returncode == 0 else {"roots": []}
        fg = {os.path.relpath(x["path"], R): x for x in F["roots"]}
        fbad = {k: (fg.get(k, {}).get("verdict"), fg.get(k, {}).get("reasons")) for k, (_, v) in want.items() if fg.get(k, {}).get("verdict") != v}
        g("PROBE-FINAL", r.returncode == 0 and not fbad and fg["runI/unpushed"]["reasons"] == ["HEAD not on origin"]
             and fg["runA/clean"]["reasons"] == ["gitdir target of %s (kept)" % os.path.join(R, "runD/wt-x")]
             and fg["runM/branchonly"]["reasons"] == ["HEAD only on a branch that may be deleted"]
             and fg["runL/tagged"].get("head_durable") == "refs/tags/evidence/keep-1"
             and all(os.path.exists(os.path.join(fz, f)) for f in ("dryrun.tsv", "dryrun.json", "summary.txt")),
             "final SAFE/NEEDS-OWNER/EXCLUDED as designed (unpushed HEAD -> EXCLUDED, local branch -> NEEDS-OWNER, "
             "runA/clean -> NEEDS-OWNER by the reverse borrow pass: its worktree runD/wt-x is kept): rc %d %s %s"
             % (r.returncode, fbad, r.stdout[-200:] + r.stderr[-200:]))
        T = json.load(open(os.path.join(run_dir, "out", "probe.json"))); T["roots"][0]["path"] += "x"
        tp = os.path.join(td, "tampered.json"); json.dump(T, open(tp, "w"))
        r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(code, "finalize.py"), "--probe", tp, "--tsv", tsvp, "--repo", lap,
                            "--out", os.path.join(td, "fin2")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=fenv, timeout=120)
        g("PROBE-FIN-MISMATCH", r.returncode == 2 and not os.path.exists(os.path.join(td, "fin2")), "a probe.json that differs from the TSV is refused")
        # fail closed
        bad_tsv = os.path.join(run_dir, "bad.tsv"); open(bad_tsv, "w").write(tsv.replace("runB", "runb", 1))
        r, h = harness(["--root", R, "--tsv", bad_tsv, "--tsv-sha", tsha, "--prot", protp, "--cap-s", "300", "--per-root-s", "60",
                        "--run-dir", run_dir, "--out", os.path.join(run_dir, "o2")])
        g("PROBE-TSV-SHA", h is not None and h["rc"] == 3 and not h["log"]["git"] and not os.path.exists(os.path.join(run_dir, "o2")),
             "a TSV whose sha differs from the pinned one is refused before any probe")
        r, h = harness(["--root", R + "X", "--tsv", tsvp, "--tsv-sha", tsha, "--prot", protp, "--cap-s", "300", "--per-root-s", "60",
                        "--run-dir", run_dir, "--out", os.path.join(run_dir, "o3")])
        g("PROBE-ROOT-LOOKALIKE", h is not None and h["rc"] == 3 and not h["log"]["git"] and not h["log"]["lstat"], "root ...X refused")
        p35 = os.path.join(run_dir, "p35.txt"); open(p35, "w").write("\n".join((prot + pad)[:-1]) + "\n")
        r, h = harness(["--root", R, "--tsv", tsvp, "--tsv-sha", tsha, "--prot", p35, "--cap-s", "300", "--per-root-s", "60",
                        "--run-dir", run_dir, "--out", os.path.join(run_dir, "o4")])
        g("PROBE-PROT35", h is not None and h["rc"] == 3 and not h["log"]["git"], "a 35-line prot list is refused")
        for nm, mk, msg in (("PROBE-RUNDIR-MODE", "mode", "has mode 755, not 0700"), ("PROBE-RUNDIR-LINK", "link", "is a symlink")):
            rd2 = os.path.join(H, "run-" + mk)
            if mk == "mode":
                os.mkdir(rd2); os.chmod(rd2, 0o755)
            else:
                os.symlink(run_dir, rd2)
            r, h = harness(["--root", R, "--tsv", tsvp, "--tsv-sha", tsha, "--prot", protp, "--cap-s", "300", "--per-root-s", "60",
                            "--run-dir", rd2, "--out", os.path.join(rd2, "o6")])
            g(nm, h is not None and h["rc"] == 3 and msg in r.stdout and not h["log"]["git"] and not os.path.exists(os.path.join(rd2, "o6")),
              "a run dir that %s is refused, and the message names the test: %r" % (msg, r.stdout.splitlines()[:1]))
        if sfx == "":
            bad_real, miss = rewrite(src0, [('ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = %r\n' % R),
                                            ('HOME_PREFIX = "/global/homes/j/josephrb/"\n', 'HOME_PREFIX = %r\n' % (H + "/")),
                                            ('ROOT_REAL = "/pscratch/sd/j/josephrb"   #', 'ROOT_REAL = %r   #' % (os.path.realpath(R) + "Z")),
                                            ('TSV_SHA = "%s"\n' % TSV_SHA, 'TSV_SHA = %r\n' % tsha), ("N_ROWS = 322\n", "N_ROWS = 14\n")])
            code2 = os.path.join(td, "code2"); os.makedirs(code2); open(os.path.join(code2, "prober.py"), "w").write(bad_real or "")
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(td, "harness.py"), code2, run_dir, json.dumps(
                ["--root", R, "--tsv", tsvp, "--tsv-sha", tsha, "--prot", protp, "--cap-s", "300", "--per-root-s", "60", "--run-dir", run_dir,
                 "--out", os.path.join(run_dir, "o7")])], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=120)
            g("PROBE-ROOT-REALPATH", bad_real is not None and "REFUSED: realpath of" in r.stdout and '"git": []' in r.stdout
              and not os.path.exists(os.path.join(run_dir, "o7")), "a user dir whose realpath is not ROOT_REAL is refused before any probe")
        r, h = harness(["--root", R, "--tsv", tsvp, "--tsv-sha", tsha, "--prot", protp, "--cap-s", "300", "--per-root-s", "60",
                        "--run-dir", run_dir, "--out", os.path.join(R, "runA", "o5")])
        g("PROBE-OUT-OUTSIDE", h is not None and h["rc"] == 3 and not os.path.exists(os.path.join(R, "runA", "o5")), "an out dir outside the run dir is refused")
    finally:
        shutil.rmtree(td, ignore_errors=True)


REMOTE_WRAP = r'''#!/bin/bash
export PATH="%(shim)s:$PATH" HOME=/global/homes/j/josephrb PROBE_T="%(t)s" PROBE_CASE="%(case)s"
exec bash -s
'''
SHIMS = {
    "hostname": '#!/bin/bash\n[ "$PROBE_CASE" = badhost ] && echo dtn03 || echo login31\n',
    "squeue": '#!/bin/bash\necho "$*" >> "$PROBE_T/squeue.args"\n[ "$PROBE_CASE" = live ] && echo "123|eav139_order3|RUNNING"\nexit 0\n',
    "sacct": '#!/bin/bash\necho "$*" >> "$PROBE_T/sacct.args"\necho "88|old|COMPLETED"\necho "89|older|CANCELLED by 1"\n'
             '[ "$PROBE_CASE" = sacctlive ] && echo "90|x|PENDING"\nexit 0\n',
    "date": '#!/bin/bash\n[ "$1" = -d ] && { echo 2026-11-28T00:00:00; exit 0; }\nexec /bin/date "$@"\n',
    "mktemp": '#!/bin/bash\n[ "$1" = -d ] && [ "$2" = "/global/homes/j/josephrb/.psdry.XXXXXX" ] || exit 9\n'
              'd="$PROBE_T/remote.$$"; mkdir "$d" && echo "$d"; echo "$d" > "$PROBE_T/remote.dir"\n',
    "nice": '#!/bin/bash\n[ "$1" = -n ] && [ "$2" = 19 ] || exit 9\nshift 2\necho "$*" > "$PROBE_T/python.argv"\n'
            'o=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && o=$2; shift; done\nmkdir "$o"\n'
            'for f in probe.json probe.txt; do echo "fake $f" > "$o/$f"; done\necho done\n',
    "sha256sum": '#!/bin/bash\nshasum -a 256 "$@"\n',
}


def connect_probe(pkg):
    say("== 7. connect behaviour probe (TEST mode, fake remote)")
    for case, want_rc, want in (("ok", 0, "PSDRY OK"), ("live", 5, "PSDRY JOB GATE REFUSED"), ("sacctlive", 5, "PSDRY JOB GATE REFUSED"),
                                ("badhost", 4, "PSDRY REMOTE HOST/HOME REFUSED")):
        td = tempfile.mkdtemp(prefix="psdconn.")
        try:
            shim = os.path.join(td, "shim"); os.makedirs(shim)
            for n, s in SHIMS.items():
                open(os.path.join(shim, n), "w").write(s); os.chmod(os.path.join(shim, n), 0o755)
            rw = os.path.join(td, "remote.sh"); open(rw, "w").write(REMOTE_WRAP % {"shim": shim, "t": td, "case": case})
            home = os.path.join(td, "home"); os.makedirs(os.path.join(home, ".cov2d"))
            tok = "ACK-COV2D-PROBE-1"
            open(os.path.join(home, ".cov2d", "window.lock"), "w").write("token=%s\nlane=cov2d\n%s\n" % (tok, RESERVE))
            env = {"PATH": "/usr/bin:/bin", "COV2D_TEST": "1", "COV2D_TEST_HOME": home, "COV2D_TEST_REMOTE": rw, "COV2D_TEST_WALL": "60"}
            outd = os.path.join(td, "out")
            r = subprocess.run(["/bin/bash", os.path.join(pkg, "connect_pscratch_dryrun.sh"), tok, outd], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, universal_newlines=True, env=env, timeout=120)
            rd = lambda f: open(os.path.join(td, f)).read() if os.path.exists(os.path.join(td, f)) else ""
            ran_py = os.path.exists(os.path.join(td, "python.argv"))
            rdir = rd("remote.dir").strip() or None
            sq, sa = rd("squeue.args").strip(), rd("sacct.args").strip()
            if case == "ok":
                fetched = all(os.path.exists(os.path.join(outd, f)) and open(os.path.join(outd, f)).read() == "fake %s\n" % f for f in ("probe.json", "probe.txt"))
                gate("CONNECT-OK", r.returncode == 0 and want in r.stdout and ran_py and fetched and rdir and not os.path.exists(rdir)
                     and sq == "--all -h -u josephrb -o %i|%j|%T" and sa.startswith("-X -n -P -u josephrb -S 2026-11-28T00:00:00"),
                     "rc %d; prober ran %s; fetched %s; remote dir removed %s; squeue %r; sacct %r" % (r.returncode, ran_py, fetched,
                                                                                                     bool(rdir) and not os.path.exists(rdir), sq, sa[:40]))
                r2 = subprocess.run(["/bin/bash", os.path.join(pkg, "connect_pscratch_dryrun.sh"), "ACK-COV2D-OTHER", outd + "2"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=env, timeout=60)
                gate("CONNECT-TOKEN-REFUSES", r2.returncode == 2 and not os.path.exists(outd + "2"), "unknown token: rc %d" % r2.returncode)
            elif case in ("live", "sacctlive"):
                gate("CONNECT-%s-REFUSES" % case.upper(), r.returncode == want_rc and want in r.stdout and not ran_py and rdir is None,
                     "%s: rc %d, prober ran %s, remote dir made %s" % (case, r.returncode, ran_py, rdir is not None))
            else:
                gate("CONNECT-HOST-REFUSES", r.returncode == want_rc and want in r.stdout and not ran_py and not sq,
                     "not loginNN: rc %d, squeue ran %s" % (r.returncode, bool(sq)))
        finally:
            shutil.rmtree(td, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trial", action="store_true")
    ap.add_argument("--plant", action="store_true")
    a = ap.parse_args()
    say("cov2d fence: pscratch cleanup dry-run package %s (%s)" % (os.path.abspath(a.pkg), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    say("sha256 %s fence_pscratch_dryrun.py" % sha(os.path.abspath(__file__)))
    for f in ("prober.py", "finalize.py", "connect_pscratch_dryrun.sh", TSV_NAME, "prot.txt", "README.md"):
        p = os.path.join(a.pkg, f)
        say("sha256 %s %s" % (sha(p) if os.path.isfile(p) else "-", f))
    try:
        if static(a.pkg):
            behaviour(a.pkg, True, False, "")
            behaviour(a.pkg, False, False, "-PLAINHOME")
            behaviour(a.pkg, True, True, "-LINKROOT")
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
