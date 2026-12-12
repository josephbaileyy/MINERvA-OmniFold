#!/usr/bin/python3 -I -B
"""cov2d fence for the pscratch cleanup DELETE package (deleter.py, connect_pscratch_delete.sh, build_delete_list.py,
delete-list.tsv, listing-roots.tsv, hold-roots.tsv, allow-pinned.tsv) and the dry-run finalize.py it builds on.

  fence_pscratch_delete.py --pkg DELETE-PACKAGE-DIR --out FILE [--trial] [--plant]

The package's parent dir must also hold dryrun-package/{finalize.py,prot.txt} and the run-2 finals under
dryrun-receipts/run2-20261212T132307Z/{final,final-reverse}/dryrun.json.txt.
The path/CFS scan is STRICT: the WHOLE text of every run file, comments and docstrings included. The other static
gates read code (AST for Python; shell comments dropped), count invocations and order by code position. Then
behaviour probes, all on fake trees with real local git (instrumented: every scandir, open, os.open, lstat and
subprocess call is logged): the deleter (dry and delete; home a link, home plain, home + user dir links), the list
builder (a local bare origin with an evidence tag and a pinned inputs file), the finalize reverse pass on the REAL
run-2 records, and the connect in TEST mode against a fake remote (including the EXCLUSIVE lock gate).
Exactly one RESULT line: RESULT: CLEAR, RESULT: TRIAL CLEAR (--trial), or RESULT: STOP (n gates).
"""
import argparse, ast, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, time

ROOT = "/pscratch/sd/j/josephrb"
HOMEP = "/global/homes/j/josephrb"
ALLOWED_PATHS = {ROOT, HOMEP}
PATH_TOKEN = re.compile(r"/(?:pscratch|global|dvs_ro|dvs|gpfs|scratch|cfs)(?:/[A-Za-z0-9._@+-]+)*")
FS_WORD = re.compile(r"(?i)(?<![A-Za-z0-9_])(?:cfs|dvs_ro|dvs|global|gpfs)(?![A-Za-z0-9_])")
RESERVE = "reserve=cpu=0 gpu=0 pscratch=0 cfs=0"
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
RUN2 = "dryrun-receipts/run2-20261212T132307Z"
PET_MATRIX = ROOT + "/pet-matrix-exec-20260916"
N_LIST, N_ROOTS = 167, 573
LIST_COLS = ["n", "kind", "path", "head", "branch", "changed", "untracked", "ignored", "root_mtime", "newest_mtime",
             "inodes", "GiB", "durable", "basis"]
GIT_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_TERMINAL_PROMPT": "0"}
GIT_SUBS = [["rev-parse", "--verify", "-q", "HEAD"], ["status", "--porcelain=v1", "--ignored", "-z", "--ignore-submodules=all"]]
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


def pos(text, s):
    return text.find(s)


BANNED = re.compile(r"os\.(walk|listdir|system|popen|exec\w*|spawn\w*|fdopen|stat|readlink|chmod|chown|remove|unlink|"
                    r"rename|replace|rmdir|removedirs|makedirs|utime|truncate|symlink|link|write|chdir|kill)|io\.\w+|"
                    r"shutil\.\w+|subprocess\.(?!run$|TimeoutExpired$)\w+|.*\.is_(dir|file|symlink)|"
                    r"os\.path\.(getsize|getatime|exists)|.*\.(write_text|write_bytes|unlink|rmdir|touch)")


# ---------------------------------------------------------------------------------------------------------- static
def static(pkg, tree_dir):
    say("== 1. inputs and pins")
    P = {k: os.path.join(pkg, k) for k in ("deleter.py", "connect_pscratch_delete.sh", "build_delete_list.py",
                                           "delete-list.tsv", "listing-roots.tsv", "hold-roots.tsv", "allow-pinned.tsv",
                                           "build-summary.txt", "README.md")}
    P["prot"] = os.path.join(tree_dir, "dryrun-package", "prot.txt")
    P["finalize"] = os.path.join(tree_dir, "dryrun-package", "finalize.py")
    P["final"] = os.path.join(tree_dir, RUN2, "final", "dryrun.json.txt")
    P["final-reverse"] = os.path.join(tree_dir, RUN2, "final-reverse", "dryrun.json.txt")
    for p in P.values():
        if not (os.path.isfile(p) and not os.path.islink(p)):
            gate("FILES", False, "%s missing or a link" % p)
            return False
    de, con, bd = (open(P["deleter.py"]).read(), open(P["connect_pscratch_delete.sh"]).read(),
                   open(P["build_delete_list.py"]).read())
    lst = open(P["delete-list.tsv"]).read().splitlines()
    rts = open(P["listing-roots.tsv"]).read().splitlines()
    lsha, rsha = sha(P["delete-list.tsv"]), sha(P["listing-roots.tsv"])
    gate("LIST-SHAPE", lst[:1] == ["\t".join(LIST_COLS)] and len(lst) == N_LIST + 1 and len(rts) == N_ROOTS + 1,
         "delete list %d rows (want %d), listing roots %d (want %d)" % (len(lst) - 1, N_LIST, len(rts) - 1, N_ROOTS))
    gate("PROT-36", sha(P["prot"]) == PROT_SHA and len([l for l in open(P["prot"]) if l.strip()]) == 36, "prot %s" % sha(P["prot"])[:12])
    pins = dict(re.findall(r"^(DELETER_SHA|LIST_SHA|ROOTS_SHA|PROT_SHA)=([0-9a-f]{64})$", con, re.M))
    gate("PINS", pins == {"DELETER_SHA": sha(P["deleter.py"]), "LIST_SHA": lsha, "ROOTS_SHA": rsha, "PROT_SHA": PROT_SHA},
         "connect pins deleter %s list %s roots %s prot %s" % tuple(pins.get(k, "-")[:12] for k in ("DELETER_SHA", "LIST_SHA", "ROOTS_SHA", "PROT_SHA")))
    d1 = re.findall(r'^LIST_SHA = "([0-9a-f]{64})"$', de, re.M)
    d2 = re.findall(r'^ROOTS_SHA = "([0-9a-f]{64})"$', de, re.M)
    gate("DELETER-PINS", d1 == [lsha] and d2 == [rsha], "the deleter pins the shipped list %s and roots %s once each" % (lsha[:12], rsha[:12]))
    summ = open(P["build-summary.txt"]).read()
    gate("BUILD-SUMMARY", ("outputs: delete-list.tsv %s, listing-roots.tsv %s" % (lsha, rsha)) in summ
         and summ.startswith("pscratch delete list: %d roots" % N_LIST), "build-summary.txt names the shipped list and roots shas")
    # the list must be the committed final-reverse SAFE set minus the hold file, with the final's baseline values
    F = json.load(open(P["final-reverse"]))["roots"]
    hold = [l.split("\t")[0] for l in open(P["hold-roots.tsv"]).read().splitlines()[1:]]
    allow = dict((l.split("\t")[0], l.split("\t")[1]) for l in open(P["allow-pinned.tsv"]).read().splitlines()[1:])
    want = sorted(r["path"] for r in F if r["verdict"] == "SAFE" and r["path"] not in hold)
    rows = [dict(zip(LIST_COLS, l.split("\t"))) for l in lst[1:]]
    byp = dict((r["path"], r) for r in F)
    mism = [r["path"] for r in rows if r["path"] not in byp or (r["head"], r["changed"], r["untracked"], r["ignored"], r["root_mtime"])
            != (byp[r["path"]].get("head"), str(byp[r["path"]].get("changed")), str(byp[r["path"]].get("untracked")),
                str(byp[r["path"]].get("ignored")), byp[r["path"]].get("root_mtime"))]
    gate("LIST-MATCHES-FINAL", [r["path"] for r in rows] == want and not mism
         and all(r["basis"] == allow.get(r["path"], "-") for r in rows),
         "list = final-reverse SAFE minus %d held, in order, with the final's HEAD/counts/root mtime and the allow basis; mismatched %s"
         % (len(hold), mism[:3]))
    gate("HOLD-ALLOW-HEADERS", open(P["hold-roots.tsv"]).read().splitlines()[0] == "path\tverdict\treason\tsource"
         and open(P["allow-pinned.tsv"]).read().splitlines()[0] == "path\tbasis\truling", "hold and allow headers")

    say("== 2. path gates (STRICT: the whole text, comments and docstrings included; every occurrence)")
    for name, whole, n_res in (("deleter.py", de, 0), ("build_delete_list.py", bd, 0), ("connect", con, 1)):
        toks = [m.group(0) for m in PATH_TOKEN.finditer(whole)]
        bad = [t for t in toks if t.rstrip("/") not in ALLOWED_PATHS]
        gate("PATHS-%s" % name, not bad, "%d path tokens; outside {%s}: %s" % (len(toks), ", ".join(sorted(ALLOWED_PATHS)), bad[:6]))
        rest = PATH_TOKEN.sub(lambda m: "" if m.group(0).rstrip("/") in ALLOWED_PATHS else m.group(0), whole)
        res = rest.count(RESERVE)
        words = FS_WORD.findall(rest.replace(RESERVE, ""))
        gate("NO-CFS-%s" % name, not words and res == n_res,
             "cfs/dvs/global/gpfs words outside the allowed paths: %s; zero-reserve string %d (want %d)" % (words[:6], res, n_res))

    say("== 3. deleter.py (AST)")
    tree = ast.parse(de)
    A = assigns(tree)
    imps = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} |
                  {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    gate("IMPORTS", imps == ["argparse", "hashlib", "json", "os", "socket", "stat", "subprocess", "sys", "time"], "imports %s" % imps)
    gate("CONSTS", U(A.get("ROOT")) == "'%s'" % ROOT and U(A.get("HOME_PREFIX")) == "'%s/'" % HOMEP and U(A.get("PROT_LINES")) == "36"
         and U(A.get("N_LIST")) == str(N_LIST) and U(A.get("N_ROOTS")) == str(N_ROOTS) and U(A.get("GIT")) == "'/usr/bin/git'"
         and U(A.get("RM")) == "'/bin/rm'" and U(A.get("RM_TIMEOUT_S")) == "600" and U(A.get("NOATIME")) == "getattr(os, 'O_NOATIME', None)"
         and U(A.get("ROOT_REAL")) == "'%s'" % ROOT,
         "ROOT, ROOT_REAL, HOME_PREFIX, PROT_LINES 36, N_LIST %d, N_ROOTS %d, GIT, RM /bin/rm, RM_TIMEOUT_S 600, NOATIME" % (N_LIST, N_ROOTS))
    gate("PY36", not [n for n in ast.walk(tree) if type(n).__name__ in ("JoinedStr", "NamedExpr")], "no f-strings or walrus (python 3.6)")
    names = [dotted(c.func) for c in calls(tree)]
    banned = [n for n in names if BANNED.fullmatch(n)]
    gate("NO-WRITE-DELETE-APIS", not banned, "banned calls %s" % banned)
    gate("NO-ENVIRON", "environ" not in de and "getenv" not in de, "the deleter reads no environment variable")
    runs = [c for c in calls(tree) if dotted(c.func) == "subprocess.run"]
    gf, rmf = fn(tree, "git"), fn(tree, "remove")
    git_run = [c for c in runs if within(c, gf)]
    rm_run = [c for c in runs if within(c, rmf)]
    gate("TWO-SUBPROCESS-SITES", len(runs) == 2 and len(git_run) == 1 and len(rm_run) == 1, "subprocess.run: one in git(), one in remove(): %d" % len(runs))
    gate("GIT-ONE-SITE", len(git_run) == 1 and [U(x) for x in git_run[0].args] == ["argv"]
         and "argv = [GIT, '-C', root, '-c', 'core.fsmonitor=false', '-c', 'status.showUntrackedFiles=all'] + args" in U(gf)
         and any(k.arg == "env" and U(k.value) == "self.env" for k in git_run[0].keywords)
         and any(k.arg == "timeout" and U(k.value) == "limit" for k in git_run[0].keywords),
         "git: -C the root, fixed -c options, the scratch env, a timeout")
    ge = fn(tree, "git_env")
    want_env = "return {'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C', 'HOME': run_dir, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_TERMINAL_PROMPT': '0'}"
    gate("GIT-ENV", ge is not None and [U(s) for s in ge.body] == [want_env], "git env from scratch with GIT_OPTIONAL_LOCKS=0")
    gcalls = [c for c in calls(tree) if dotted(c.func) == "self.git"]
    rc_ = fn(tree, "recheck")
    gate("GIT-CALLS", len(gcalls) == 2 and all(within(c, rc_) and U(c.args[0]) == "root" for c in gcalls)
         and sorted(U(c.args[1]) for c in gcalls) == sorted(U(ast.parse(repr(s)).body[0].value) for s in GIT_SUBS),
         "exactly rev-parse HEAD and status --porcelain=v1 --ignored -z, both in recheck(): %s" % [U(c.args[1]) for c in gcalls])
    rmt = U(rmf)
    gate("RM-ONE-SITE", len(rm_run) == 1 and U(rm_run[0].args[0]) == "[RM, '-rf', '--', root]" and "root = row['path']" in rmt
         and any(k.arg == "timeout" and U(k.value) == "RM_TIMEOUT_S" for k in rm_run[0].keywords),
         "rm -rf -- <the row's exact path>, with a timeout")
    p_last = rmt.find("s = os.lstat(root)")
    p_chk = rmt.find("if stat.S_ISLNK(s.st_mode) or not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid():")
    p_dry = rmt.find("if self.mode != 'delete':")
    p_rm = rmt.find("[RM, '-rf', '--', root]")
    gate("RM-GUARDS", 0 <= p_last < p_chk < p_dry < p_rm and "return ('DRY-OK'," in rmt and "if os.path.lexists(root):" in rmt,
         "remove(): last lstat (not a link, a dir, ours) -> dry mode returns before rm -> rm -> the root must be gone")
    pt = U(fn(tree, "process"))
    gate("RECHECK-BEFORE-RM", 0 <= pt.find("why = self.recheck(row)") < pt.find("if why:") < pt.find("return ('SKIPPED', why)")
         < pt.find("return self.remove(row)"), "process(): re-check, SKIPPED on any reason, only then remove()")
    rct = U(rc_)
    steps = ["st = self.chain_state(root)", "if s0.st_uid != os.getuid():", "if utc(s0.st_mtime_ns) != row['root_mtime']:",
             "if not stat.S_ISDIR(os.lstat(self.inside(root, gp)).st_mode):", "'[filter' in", "if not is_under(q, root):",
             "if rc != 0 or head != row['head']:", "if got != want:", "nm = self.newest(root, s0)", "if utc(nm) != row['newest_mtime']:"]
    ps = [rct.find(s) for s in steps]
    gate("RECHECK", all(p >= 0 for p in ps) and ps == sorted(ps)
         and "want = (int(row['changed']), int(row['untracked']), int(row['ignored']))" in rct,
         "chain, owner, root mtime, .git dir, filter, alternates/commondir inside, HEAD, status counts, newest mtime: %s" % ps)
    nw = U(fn(tree, "newest"))
    sd = [c for c in calls(tree) if dotted(c.func) == "os.scandir"]
    gate("SCANDIR-INSIDE", len(sd) == 1 and within(sd[0], fn(tree, "newest")) and U(sd[0].args[0]) == "self.inside(root, cur)"
         and "s = e.stat(follow_symlinks=False)" in nw and "if self.left() <= 0:" in nw and "return None" in nw,
         "one scandir, in newest(), via inside(); lstat-only; stops at the deadline")
    ins = U(fn(tree, "inside"))
    gate("INSIDE", "if not is_under(p, root) or self.protected_or_under(p):" in ins, "inside(): under the delete root and never protected")
    gate("IS-UNDER", "return p == q or p.startswith(q + '/')" in U(fn(tree, "is_under")), "is_under exact or q + '/'")
    oo = [c for c in calls(tree) if dotted(c.func) == "os.open"]
    gate("OS-OPEN-NOATIME", len(oo) == 2 and all(U(c.args[1]) == "os.O_RDONLY | os.O_NOFOLLOW | NOATIME" for c in oo),
         "every os.open is O_RDONLY|O_NOFOLLOW|O_NOATIME: %s" % [U(c.args[1]) for c in oo])
    opens = [c for c in calls(tree) if dotted(c.func) == "open"]
    modes = sorted(U(c.args[1]) if len(c.args) > 1 else "'r'" for c in opens)
    gate("OPEN-SITES", modes == ["'rb'", "'x'", "'x'"] and within([c for c in opens if U(c.args[1]) == "'rb'"][0], fn(tree, "read_own")),
         "open(): read_own 'rb', and two 'x' (new) files in the out dir: %s" % modes)
    mk = [c for c in calls(tree) if dotted(c.func) == "os.mkdir"]
    mt = U(fn(tree, "main"))
    gate("MKDIR-OUT", len(mk) == 1 and U(mk[0]) == "os.mkdir(a.out, 448)"
         and "if not is_under(a.out, run_dir) or a.out == run_dir or os.path.lexists(a.out):" in mt, "one mkdir: the new out dir in the run dir, 0700")
    gate("OWN-DIR", mt.count("run_dir = own_dir(a.run_dir, 'run dir')") == 1 and "if stat.S_IMODE(s.st_mode) != 448:" in U(fn(tree, "own_dir"))
         and "if stat.S_ISLNK(s.st_mode):" in U(fn(tree, "own_dir")) and "if s.st_uid != os.getuid():" in U(fn(tree, "own_dir")),
         "the run dir is checked by itself: not a link, a dir, ours, 0700")
    gate("OWN-PATH", "if os.path.islink(os.path.dirname(p)):" in U(fn(tree, "own_path")) and mt.count("own_path(a.out, 'out dir')") == 1,
         "files in the run dir need a non-link parent")
    gate("REALPATH-TOP", mt.find("real = os.path.realpath(ROOT)") >= 0 and "if real != ROOT_REAL:" in mt, "realpath(ROOT) == ROOT_REAL")
    gate("CANON", U(fn(tree, "canon")).count("is_under(p, ROOT_REAL)") == 1 and de.count("canon(os.path.normpath(") == 5,
         "every git-written path is re-spelled under ROOT (5 sites)")
    cs = U(fn(tree, "chain_state"))
    gate("CHAIN", "p = ROOT\n" in cs and "for x in root[len(ROOT) + 1:].split('/'):" in cs and "if stat.S_ISLNK(s.st_mode):" in cs,
         "the no-link chain starts BELOW ROOT")
    order = [mt.find(s) for s in ("if a.root != ROOT:", "if real != ROOT_REAL:", "if a.mode not in ('dry', 'delete'):",
                                  "if not 60 <= a.cap_s <= 4200:", "if NOATIME is None:", "run_dir = own_dir(",
                                  "if not got == a.list_sha == LIST_SHA:", "rows = load_list(raw)",
                                  "if not rgot == a.roots_sha == ROOTS_SHA:", "if len(prot_all) != PROT_LINES:",
                                  "if y.startswith(x + '/'):", "if roots.get(p) != 'dir':",
                                  "if any((is_under(p, q) or is_under(q, p) for q in protected)):",
                                  "if [q for q in roots if q != p and is_under(q, p)]:", "os.mkdir(a.out, 448)", "res = dl.run(rows, roots)")]
    gate("MAIN-ORDER", all(x >= 0 for x in order) and order == sorted(order),
         "root, realpath, mode, cap 60..4200, O_NOATIME, run dir, list sha, rows, roots sha, prot 36, nesting, roots, protected, "
         "nested listing root, mkdir, run: %s" % order)
    gate("LOAD-LIST", "if len(rows) != N_LIST:" in U(fn(tree, "load_list")) and "not clean_path(r['path'])" in U(fn(tree, "load_list"))
         and "if len(roots) != N_ROOTS:" in U(fn(tree, "load_roots")), "row counts and clean paths")
    gate("CLEAN-PATH", "comps = p[len(ROOT) + 1:].split('/') if p.startswith(ROOT + '/') else []" in U(fn(tree, "clean_path"))
         and "set(c) <= PATH_CHARS" in U(fn(tree, "clean_path")), "a path is ROOT + '/' + clean components only")
    rt = U(fn(tree, "run"))
    bo = [rt.find(s) for s in ("targets[R] = self.borrows(R)", "if unknown:", "self.record(row, 'REFUSED', 'borrowed-by unknown",
                               "if self.left() <= 0:", "alive = [(R, k) for (R, k) in names.get(d, []) if R not in gone]",
                               "surv = [(R, k) for (R, k) in alive if R not in dset or R in kept]", "if surv:",
                               "self.record(row, 'REFUSED', '%s target of surviving root %s'", "elif alive:", "(v, why) = self.process(row)",
                               "(gone if v in ('DELETED', 'DRY-OK') else kept).add(d)", "'borrow cycle among delete roots'")]
    gate("BORROWED-BY", all(x >= 0 for x in bo) and bo == sorted(bo) and "for R in sorted(roots):" in rt,
         "every listing root scanned; any UNKNOWN refuses all; deadline; a surviving borrower REFUSES; wait for delete borrowers; "
         "kept = not gone; cycles refused: %s" % bo)
    bt = U(fn(tree, "borrows"))
    gate("BORROW-READS", all(s in bt for s in ("'objects/info/alternates', 'objects/info/http-alternates'", "gp + '/commondir'",
                                                "out.append(('gitdir', g))", "g + '/commondir'", "raise Unknown(st)"))
         and "if self.protected_or_under(path):" in U(fn(tree, "read_borrow")),
         "alternates, http-alternates, commondir, gitdir (+ its commondir); never protected; a bad chain is UNKNOWN")
    gate("RECEIPT-FSYNC", "os.fsync(self.receipt.fileno())" in U(fn(tree, "record")), "each receipt line is flushed and fsync'd")

    say("== 4. connect (shell code, comments dropped)")
    cc = sh_code(con)
    ssh = re.findall(r"(?:^|[\s;|&(])(?:/usr/bin/)?ssh\s", cc)
    hosts = re.findall(r"\b[a-z0-9-]+\.nersc\.gov\b", cc)
    gate("ONE-SSH", len(ssh) == 1 and hosts == ["saul.nersc.gov"], "%d ssh invocation(s); host tokens %s" % (len(ssh), hosts))
    gate("NO-COPY-TOOLS", not re.search(r"(?:^|[\s;|&(])(scp|rsync|sftp|ssh-keygen|curl|wget|git)\s", cc), "no scp/rsync/sftp/curl/git")
    gate("NO-CERT", not re.search(r"cert", cc, re.I), "cov2d never reads the cert")
    ex = [pos(cc, s) for s in ('[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die', "case $MODE in dry|delete) ;; *) die",
                               "nblk=$(awk 'BEGIN { RS = \"\" } END { print NR }' \"$LOCK\")", '[ "$nblk" = 1 ] || die "EXCLUSIVE:',
                               '|| die "EXCLUSIVE: the one block in $LOCK is not token $TOKEN"', "grep -cx 'lane=cov2d')\" = 1 ]",
                               "grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')\" = 1 ]", "grep -cx 'families=pscratch_delete')\" = 1 ]",
                               'mkdir "$OUTDIR" || die', "/usr/bin/ssh -o ControlPath=none")]
    gate("EXCLUSIVE-LOCK", all(x >= 0 for x in ex) and ex == sorted(ex),
         "token, mode, ONE block in the lock, it is ours, lane cov2d, zero reserve, families=pscratch_delete, all before mkdir and ssh: %s" % ex)
    body = con[con.find("REMOTE_BODY='"):con.find("REMOTE_SCRIPT=")]
    order = [body.find(s) for s in ("case \"$(hostname -s)\" in login[0-9][0-9])", '[ "$HOME" = /global/homes/j/josephrb ]',
                                    "q=$(squeue --all", '[ -z "$q" ] || {', "sa=$(sacct", '[ -z "$s" ] || {', 'T=$(mktemp -d "$HOME/.psdel.XXXXXX")',
                                    'trap "rm -rf -- \\"$T\\"" EXIT', '[ "$sums" = "$WANT_SUMS" ] ||', 'nice -n 19 /usr/bin/python3 -I -B "$T/deleter.py"')]
    gate("REMOTE-ORDER", all(x >= 0 for x in order) and order == sorted(order),
         "host, HOME, squeue --all empty, sacct no unended job, private dir, cleanup trap, sha re-check, then the deleter: %s" % order)
    INV = r"(?:^|[;&|(]\s*|\$\(\s*)%s\b[^\n]*"
    sq = re.findall(INV % "squeue", body, re.M)
    gate("SQUEUE-ALL", len(sq) == 1 and re.search(r"squeue --all\b", sq[0]) is not None, "every squeue has --all: %s" % sq)
    gate("SACCT-UNENDED", len(re.findall(INV % "sacct", body, re.M)) == 1 and "PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING" in body,
         "one sacct; unended states refuse")
    rms = re.findall(r"\brm\b", cc)
    gate("RM-MKDIR", len(rms) == 1 and 'rm -rf -- \\"$T\\"" EXIT' in cc and len(re.findall(r"\bmkdir\b", cc)) == 1,
         "connect: one rm (the remote private dir trap), one mkdir (local OUTDIR)")
    gate("ONE-PYTHON", len(re.findall(r"/usr/bin/python3\s", body)) == 1 and not re.findall(r"(?:^|[\s;|&(])python3?\s", body), "one python (the deleter)")
    gate("DELETER-ARGS", '--root /pscratch/sd/j/josephrb --list "$T/delete-list.tsv"' in body
         and '--run-dir "$T" --out "$T/out" --cap-s 4200 --mode "$MODE"' in body, "the deleter's root, cap 4200, mode")
    walls = re.findall(r"^\s*HOMED=\$HOME; WALL=(\d+)", cc, re.M)
    gate("WALL-FITS-CAP", walls == ["5100"], "real-mode wall %s s = 4200 + one 600 s rm + 300" % walls)
    gate("REMOTE-EXITS", body.count("exit 5") == 5 and body.count("exit 4") == 2, "job gates exit 5 (5 sites), host/HOME exit 4 (2)")
    gate("SHA-RECHECK", "WANT_SUMS='$DELETER_SHA $LIST_SHA $ROOTS_SHA $PROT_SHA'" in cc and '--list-sha "$WANT_LIST"' in body
         and '--roots-sha "$WANT_ROOTS"' in body, "the remote re-checks every shipped sha")

    say("== 5. build_delete_list.py (AST)")
    bt_ = ast.parse(bd)
    bm = U(fn(bt_, "main"))
    gate("BUILD-DURABLE", "for (name, tip) in [('origin/main', 'refs/remotes/origin/main')] + tags:" in U(fn(bt_, "durable"))
         and "['ls-remote', '--tags', 'origin', 'evidence/*']" in U(fn(bt_, "evidence_tags"))
         and "delete = [p for p in safe if p not in hold and dur[p] is not None]" in bm,
         "the delete set needs a HEAD that is an ancestor of origin/main or a pushed evidence/* tag")
    gate("BUILD-PINNED", "die('%d delete root(s) meet a pinned input path with no allow row: %s' % (len(bad), sorted(bad)))" in bm
         and "if stale:" in bm and "if f.endswith('/' + PIN_FILE)" in U(fn(bt_, "pinned_paths")),
         "a pinned inputs path in a delete root refuses unless allowed; stale allows refuse")
    fzt = U(ast.parse(open(P["finalize"]).read()))
    gate("FIN-REVERSE-STATIC", "moved = reverse_pass(out)" in fzt and "if f['head_durable'] is None:" in fzt
         and "(v, reasons) = ('NEEDS-OWNER', ['HEAD only on a branch that may be deleted'])" in fzt
         and "for (name, tip) in [('origin/main', 'refs/remotes/origin/main')] + tags:" in fzt
         and "['ls-remote', '--tags', 'origin', 'evidence/*']" in fzt, "finalize: reverse pass + durable HEAD (main or a pushed evidence/* tag)")
    return P


# -------------------------------------------------------------------------------------------------------- behaviour
HARNESS = r'''
import builtins, json, os, subprocess, sys
sys.path.insert(0, sys.argv[1])
LOG = {"scandir": [], "open": [], "os_open": [], "lstat": [], "run": []}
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
    LOG["run"].append({"argv": list(argv), "env": k.get("env")}); return rr(argv, *a, **k)
os.scandir, builtins.open, os.open, os.lstat, subprocess.run = sd, op, oop, ls, run
import deleter
if os.environ.get("HARNESS_LATE") == "1":
    deleter.Deleter.left = lambda self: -1.0
sys.argv = ["deleter.py"] + json.loads(sys.argv[2])
try:
    rc = deleter.main()
except deleter.Refusal as e:
    print("REFUSED: %s" % e); rc = 3
print("HARNESS " + json.dumps({"rc": rc, "log": LOG}))
'''


def sh(cmd, cwd=None):
    e = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
         "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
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


def iso(ns):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ns / 1e9))


def baseline(p):
    """The fence's own baseline for a root: HEAD, status counts, root mtime and newest mtime (independent code)."""
    G = ["/usr/bin/git", "-C", p]
    head = sh(G + ["rev-parse", "HEAD"])
    st = subprocess.run(G + ["status", "--porcelain=v1", "--ignored", "-z", "--ignore-submodules=all"], stdout=subprocess.PIPE,
                        env={"PATH": "/usr/bin:/bin", "GIT_OPTIONAL_LOCKS": "0", "HOME": "/nonexistent"}).stdout.split(b"\0")
    c = u = g = 0
    i = 0
    while i < len(st):
        e = st[i].decode(); i += 1
        if len(e) < 4:
            continue
        if e[:2] == "??":
            u += 1
        elif e[:2] == "!!":
            g += 1
        else:
            c += 1
            if e[0] in "RC":
                i += 1
    nm = os.lstat(p).st_mtime_ns
    for dp, dn, fns in os.walk(p):
        for x in dn + fns:
            nm = max(nm, os.lstat(os.path.join(dp, x)).st_mtime_ns)
    return head, c, u, g, iso(os.lstat(p).st_mtime_ns), iso(nm)


def build_tree(base, home_link, root_link):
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
    open(os.path.join(seed, "a.py"), "w").write("x = 1\n"); open(os.path.join(seed, ".gitignore"), "w").write("__pycache__/\n")
    os.makedirs(os.path.join(seed, "sub")); open(os.path.join(seed, "sub/s.py"), "w").write("s = 1\n")
    sh(G + ["add", "."], seed); sh(G + ["commit", "-q", "-m", "c1"], seed); sh(G + ["push", "-q", "origin", "HEAD:main"], seed)
    Rr = os.path.realpath(R)

    def clone(rel, *extra):
        p = os.path.join(R, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        sh(G + ["clone", "-q"] + list(extra) + [origin, p]); return p
    for rel in ("a/clean1", "a/clean2", "a/clean3", "a/lender", "a/lender2", "a/borrower2", "a/lender3", "a/skipborrow",
                "a/headmoved", "a/wtmain"):
        clone(rel)
    os.makedirs(os.path.join(R, "a/clean1/__pycache__")); open(os.path.join(R, "a/clean1/__pycache__/m.pyc"), "w").write("c")
    os.makedirs(os.path.join(R, "b"))
    sh(G + ["clone", "-q", "--shared", os.path.join(R, "a/lender"), os.path.join(R, "b/keeper")])   # alternates -> a/lender
    open(os.path.join(R, "a/borrower2/.git/objects/info/http-alternates"), "w").write("file://%s/.git/objects\n" % os.path.join(Rr, "a/lender2"))
    open(os.path.join(R, "a/skipborrow/.git/objects/info/http-alternates"), "w").write("%s/.git/objects\n" % os.path.join(Rr, "a/lender3"))
    sh(G + ["-C", os.path.join(R, "a/wtmain"), "worktree", "add", "-q", os.path.join(R, "b/wt")])
    prot_dir = os.path.join(R, "p/protdir"); os.makedirs(prot_dir); open(os.path.join(prot_dir, "x.root"), "w").write("p")
    order = ["a/clean1", "a/clean2", "a/clean3", "a/lender", "a/lender2", "a/borrower2", "a/lender3", "a/skipborrow",
             "a/headmoved", "a/wtmain"]
    base_rows = []
    for i, rel in enumerate(order, 1):
        h, c, u, g, rm_, nm = baseline(os.path.join(R, rel))
        base_rows.append([str(i), "git-dir", os.path.join(R, rel), h, "refs/heads/main", str(c), str(u), str(g), rm_, nm, "10", "0.01",
                          "origin/main", "basis-%d" % i if rel == "a/clean1" else "-"])
    lst = "\t".join(LIST_COLS) + "\n" + "".join("\t".join(r) + "\n" for r in base_rows)
    roots = sorted(order + ["b/keeper", "b/wt"])
    rts = "path\tgit\n" + "".join("%s\t%s\n" % (os.path.join(R, x), "file" if x == "b/wt" else "dir") for x in roots)
    # changes after the baseline
    open(os.path.join(R, "a/clean2/sub/new-note.txt"), "w").write("n")                     # status counts (root mtime unchanged)
    time.sleep(1.1)
    os.utime(os.path.join(R, "a/clean3/sub/s.py"))                                          # newest mtime only
    open(os.path.join(R, "a/skipborrow/sub/untracked.txt"), "w").write("u")                 # skipped -> its lender is kept
    hm = os.path.join(R, "a/headmoved"); open(os.path.join(hm, "sub/b.py"), "w").write("b\n")
    sh(G + ["add", "sub/b.py"], hm); sh(G + ["commit", "-q", "-m", "moved"], hm)               # HEAD
    el = os.path.join(base, "elsewhere"); sh(G + ["clone", "-q", origin, el])               # behind the link the unknown probe adds
    want = {"a/clean1": ("DELETED", ""), "a/clean2": ("SKIPPED", "status counts"), "a/clean3": ("SKIPPED", "newest mtime"),
            "a/lender": ("REFUSED", "alternates target of surviving root"), "a/lender2": ("DELETED", ""), "a/borrower2": ("DELETED", ""),
            "a/lender3": ("REFUSED", "alternates target of surviving root"), "a/skipborrow": ("SKIPPED", "status counts"),
            "a/headmoved": ("SKIPPED", "HEAD"), "a/wtmain": ("REFUSED", "gitdir target of surviving root")}
    return R, H, lst, rts, prot_dir, el, want


def rewrite(src, pairs):
    for a, b in pairs:
        if src.count(a) != 1:
            return None, a
        src = src.replace(a, b)
    return src, None


def behaviour(pkg, P, home_link, root_link, sfx):
    say("== 6%s. deleter behaviour probe (fake tree, real local git; home %s, user dir %s)"
        % (sfx, "a SYMLINK" if home_link else "a plain dir", "a SYMLINK" if root_link else "a plain dir"))

    def g(name, ok, detail=""):
        return gate(name + sfx, ok, detail)
    td = tempfile.mkdtemp(prefix="pdlfence.")
    try:
        R, H, lst, rts, prot_dir, el, want = build_tree(td, home_link, root_link)
        run_dir = os.path.join(H, "run"); os.mkdir(run_dir); os.chmod(run_dir, 0o700)
        lp, rp, pp = os.path.join(run_dir, "l.tsv"), os.path.join(run_dir, "r.tsv"), os.path.join(run_dir, "prot.txt")
        open(lp, "w").write(lst); open(rp, "w").write(rts)
        open(pp, "w").write("\n".join([prot_dir] + ["/elsewhere/pad%02d" % i for i in range(35)]) + "\n")
        ls_, rs_ = sha(lp), sha(rp)
        src0 = open(os.path.join(pkg, "deleter.py")).read()
        A = assigns(ast.parse(src0))
        pairs = [('ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = %r\n' % R), ('HOME_PREFIX = "/global/homes/j/josephrb/"\n', 'HOME_PREFIX = %r\n' % (H + "/")),
                 ('ROOT_REAL = "/pscratch/sd/j/josephrb"   #', 'ROOT_REAL = %r   #' % os.path.realpath(R)),
                 ('LIST_SHA = %s\n' % U(A.get("LIST_SHA")).replace("'", '"'), 'LIST_SHA = %r\n' % ls_),
                 ('ROOTS_SHA = %s\n' % U(A.get("ROOTS_SHA")).replace("'", '"'), 'ROOTS_SHA = %r\n' % rs_),
                 ("N_LIST = %d\n" % N_LIST, "N_LIST = 10\n"), ("N_ROOTS = %d\n" % N_ROOTS, "N_ROOTS = 12\n"),
                 ('NOATIME = getattr(os, "O_NOATIME", None)\n', "NOATIME = 0\n")]
        src, miss = rewrite(src0, pairs)
        if not g("PROBE-REWRITE", src is not None, "ROOT, HOME_PREFIX, ROOT_REAL, LIST_SHA, ROOTS_SHA, N_LIST, N_ROOTS, NOATIME each rewritten "
                 "exactly once (missing: %r)" % (miss,)):
            return
        code = os.path.join(td, "code"); os.makedirs(code)
        open(os.path.join(code, "deleter.py"), "w").write(src)
        open(os.path.join(td, "harness.py"), "w").write(HARNESS)

        def harness(args, late=False, code_dir=code):
            env = {"PATH": "/usr/bin:/bin", "HARNESS_LATE": "1" if late else "0"}
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(td, "harness.py"), code_dir, json.dumps(args)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=600, env=env)
            hl = [l for l in r.stdout.splitlines() if l.startswith("HARNESS ")]
            return r, (json.loads(hl[-1][8:]) if hl else None)

        def args(out, mode, lpath=lp, root=R, rd=run_dir):
            return ["--root", root, "--list", lpath, "--list-sha", ls_, "--roots", rp, "--roots-sha", rs_, "--prot", pp, "--run-dir", rd,
                    "--out", out, "--cap-s", "300", "--mode", mode]

        def verdicts(out):
            rows = [l.split("\t") for l in open(os.path.join(out, "delete-receipt.tsv")).read().splitlines()[1:]]
            return dict((os.path.relpath(r[1], R), (r[2], r[3], r[6])) for r in rows), rows
        tdr = os.path.realpath(td)
        RR, RD = (td + os.path.realpath(x)[len(tdr):] for x in (R, run_dir))   # as os.walk(td) spells them
        skip = lambda p: p == RD or p.startswith(RD + "/")
        before = snapshot(td)
        # ---- dry
        r, h = harness(args(os.path.join(run_dir, "dry"), "dry"))
        if not g("PROBE-DRY-RUN", r.returncode == 0 and h is not None and h["rc"] == 0, "rc %s %s" % (r.returncode, (r.stderr or r.stdout)[-400:])):
            return
        got, rows = verdicts(os.path.join(run_dir, "dry"))
        wd = dict((k, ("DRY-OK" if v == "DELETED" else v, s)) for k, (v, s) in want.items())
        bad = dict((k, got.get(k)) for k, (v, s) in wd.items() if not got.get(k) or got[k][0] != v or s not in got[k][1])
        g("PROBE-DRY-VERDICTS", not bad and len(got) == len(want), "dry verdicts as designed (DRY-OK for the deletable); wrong: %s" % bad)
        rm_dry = [x for x in h["log"]["run"] if x["argv"][:1] == ["/bin/rm"]]
        after = snapshot(td)
        changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p) and not skip(p))
        g("PROBE-DRY-NOTHING-REMOVED", not rm_dry and not changed, "dry mode: no rm call, every path outside the run dir unchanged: %s" % changed[:4])
        lg = h["log"]
        touched = [p for k in ("scandir", "lstat") for p in lg[k]] + [p for p, _ in lg["open"]] + [p for p, _ in lg["os_open"]]
        g("PROBE-NO-PROTECTED", not [p for p in touched if p == prot_dir or p.startswith(prot_dir + "/")], "nothing under the protected dir touched")
        g("PROBE-NO-FOLLOW", not [p for p in touched if p == el or p.startswith(el + "/")], "nothing behind the symlinked root")
        sds = lg["scandir"]
        dels = [os.path.join(R, k) for k, (v, _) in wd.items() if v == "DRY-OK"] + [os.path.join(R, k) for k, (v, s) in wd.items() if s in ("newest mtime",)]
        g("PROBE-SCANDIR", sds and all(any(p == d or p.startswith(d + "/") for d in dels) for p in sds),
          "%d scandirs, all inside roots that reached the newest-mtime walk" % len(sds))
        gits = [x for x in lg["run"] if x["argv"][:1] == ["/usr/bin/git"]]
        g("PROBE-GIT-CALLS", gits and all(x["env"] == dict(GIT_ENV, HOME=run_dir) and x["argv"][1] == "-C" and x["argv"][7:] in GIT_SUBS for x in gits),
          "%d git calls: scratch env, -C a root, only rev-parse/status" % len(gits))
        g("PROBE-BASIS", got.get("a/clean1", ("", "", ""))[2] == "basis-1", "the allow basis is written next to its root in the receipt")
        # ---- delete
        before = snapshot(td)
        r, h = harness(args(os.path.join(run_dir, "del"), "delete"))
        if not g("PROBE-DEL-RUN", r.returncode == 0 and h is not None and h["rc"] == 0, "rc %s %s" % (r.returncode, (r.stderr or r.stdout)[-400:])):
            return
        got, rows = verdicts(os.path.join(run_dir, "del"))
        bad = dict((k, got.get(k)) for k, (v, s) in want.items() if not got.get(k) or got[k][0] != v or s not in got[k][1])
        g("PROBE-DEL-VERDICTS", not bad and len(got) == len(want), "delete verdicts as designed; wrong: %s" % bad)
        gone = [os.path.join(R, k) for k, (v, _) in want.items() if v == "DELETED"]
        rgone = [os.path.join(RR, k) for k, (v, _) in want.items() if v == "DELETED"]
        parents = set(os.path.dirname(d) for d in rgone)
        rmc = [x["argv"] for x in h["log"]["run"] if x["argv"][:1] == ["/bin/rm"]]
        g("PROBE-RM-ARGV", sorted(rmc) == sorted(["/bin/rm", "-rf", "--", d] for d in gone), "rm -rf -- <exact root>, once per DELETED root: %s" % rmc[:2])
        g("PROBE-ORDER", [os.path.relpath(r[1], R) for r in rows].index("a/borrower2") < [os.path.relpath(r[1], R) for r in rows].index("a/lender2"),
          "a delete-set lender waits until its delete-set borrower is gone")
        after = snapshot(td)
        lost = sorted(p for p in before if p not in after and not any(p == d or p.startswith(d + "/") for d in rgone) and not skip(p))
        moved = sorted(p for p in after if p in before and before[p] != after[p] and not skip(p) and p not in parents)
        g("PROBE-ONLY-DELETED-GONE", all(not os.path.lexists(d) for d in gone) and not lost and not moved and os.path.isdir(el)
          and os.path.isdir(prot_dir), "only the DELETED roots are gone; nothing else changed (the link target and the protected dir stay): %s %s" % (lost[:3], moved[:3]))
        # ---- fail closed
        r, h = harness(args(os.path.join(run_dir, "late"), "delete"), late=True)
        lv = verdicts(os.path.join(run_dir, "late"))[0] if h and h["rc"] == 0 else {}
        g("PROBE-DEADLINE", h is not None and h["rc"] == 0 and lv and all(v[0] in ("NOT-STARTED", "REFUSED") for v in lv.values())
          and not [x for x in h["log"]["run"] if x["argv"][:1] == ["/bin/rm"]], "past the deadline: no root started, no rm: %s" % sorted(set(v[0] for v in lv.values())))
        os.symlink(el, os.path.join(R, "b/keeper-link"))
        rts2 = rts + "%s\tdir\n" % os.path.join(R, "b/keeper-link")
        lines = rts2.splitlines(); rts2 = lines[0] + "\n" + "\n".join(sorted(lines[1:])) + "\n"
        rp2 = os.path.join(run_dir, "r2.tsv"); open(rp2, "w").write(rts2)
        src2, _ = rewrite(src, [("ROOTS_SHA = %r\n" % rs_, "ROOTS_SHA = %r\n" % sha(rp2)), ("N_ROOTS = 12\n", "N_ROOTS = 13\n")])
        code2 = os.path.join(td, "code2"); os.makedirs(code2); open(os.path.join(code2, "deleter.py"), "w").write(src2 or "")
        a2 = args(os.path.join(run_dir, "unk"), "delete"); a2[a2.index("--roots") + 1] = rp2; a2[a2.index("--roots-sha") + 1] = sha(rp2)
        r, h = harness(a2, code_dir=code2)
        uv = verdicts(os.path.join(run_dir, "unk"))[0] if h and h["rc"] == 0 else {}
        g("PROBE-UNKNOWN-BORROWS", src2 is not None and uv and all(v[0] == "REFUSED" and "borrowed-by unknown" in v[1] for v in uv.values())
          and not [x for x in h["log"]["run"] if x["argv"][:1] == ["/bin/rm"]] and os.path.isdir(el),
          "a listing root that is a link (borrows unknowable): every delete REFUSED, no rm, nothing behind the link touched")
        for nm, mut, expect in (("PROBE-OUTSIDE-ROOT", lambda t: t.replace(os.path.join(R, "a/lender3"), os.path.join(os.path.dirname(R), "x/lender3")), "malformed"),
                                ("PROBE-LOOKALIKE", lambda t: t.replace(os.path.join(R, "a/lender3"), R + "X/a/lender3"), "malformed"),
                                ("PROBE-PROTECTED-OVERLAP", lambda t: t.replace(os.path.join(R, "a/lender3"), os.path.join(R, "p")), None)):
            bl = os.path.join(run_dir, nm + ".tsv"); open(bl, "w").write(mut(lst))
            s3, _ = rewrite(src, [("LIST_SHA = %r\n" % ls_, "LIST_SHA = %r\n" % sha(bl))])
            c3 = os.path.join(td, "c-" + nm); os.makedirs(c3); open(os.path.join(c3, "deleter.py"), "w").write(s3 or "")
            a3 = args(os.path.join(run_dir, "o-" + nm), "delete", lpath=bl); a3[a3.index("--list-sha") + 1] = sha(bl)
            if nm == "PROBE-PROTECTED-OVERLAP":
                rts3 = rts.replace(os.path.join(R, "a/lender3"), os.path.join(R, "p"))
                l3 = rts3.splitlines(); rts3 = l3[0] + "\n" + "\n".join(sorted(l3[1:])) + "\n"
                rp3 = os.path.join(run_dir, "r3.tsv"); open(rp3, "w").write(rts3)
                s3, _ = rewrite(s3 or "", [("ROOTS_SHA = %r\n" % rs_, "ROOTS_SHA = %r\n" % sha(rp3))])
                open(os.path.join(c3, "deleter.py"), "w").write(s3 or "")
                a3[a3.index("--roots") + 1] = rp3; a3[a3.index("--roots-sha") + 1] = sha(rp3)
            r, h = harness(a3, code_dir=c3)
            g(nm, h is not None and h["rc"] == 3 and (expect is None or expect in r.stdout) and not h["log"]["run"]
              and not os.path.exists(os.path.join(run_dir, "o-" + nm)), "refused before any git or rm: %r" % r.stdout.splitlines()[:1])
        r, h = harness(args(os.path.join(run_dir, "o-root"), "delete", root=R + "X"))
        g("PROBE-ROOT-ARG", h is not None and h["rc"] == 3 and not h["log"]["run"] and not h["log"]["lstat"], "root ...X refused")
        r, h = harness(args(os.path.join(run_dir, "o-mode"), "remove"))
        g("PROBE-MODE", h is not None and h["rc"] == 3 and not h["log"]["run"], "a mode other than dry/delete refused")
        for nm, mk, msg in (("PROBE-RUNDIR-MODE", "mode", "has mode 755, not 0700"), ("PROBE-RUNDIR-LINK", "link", "is a symlink")):
            rd2 = os.path.join(H, "run-" + mk)
            if mk == "mode":
                os.mkdir(rd2); os.chmod(rd2, 0o755)
            else:
                os.symlink(run_dir, rd2)
            r, h = harness(args(os.path.join(rd2, "o6"), "delete", rd=rd2))
            g(nm, h is not None and h["rc"] == 3 and msg in r.stdout and not h["log"]["run"] and not os.path.exists(os.path.join(rd2, "o6")),
              "a run dir that %s is refused: %r" % (msg, r.stdout.splitlines()[:1]))
        if sfx == "":
            bad_real, _ = rewrite(src, [("ROOT_REAL = %r   #" % os.path.realpath(R), "ROOT_REAL = %r   #" % (os.path.realpath(R) + "Z"))])
            c4 = os.path.join(td, "code4"); os.makedirs(c4); open(os.path.join(c4, "deleter.py"), "w").write(bad_real or "")
            r, h = harness(args(os.path.join(run_dir, "o7"), "delete"), code_dir=c4)
            g("PROBE-ROOT-REALPATH", bad_real is not None and h is not None and "REFUSED: realpath of" in r.stdout and not h["log"]["run"],
              "a user dir whose realpath is not ROOT_REAL is refused before anything")
    finally:
        shutil.rmtree(td, ignore_errors=True)


def builder_probe(pkg):
    say("== 7. list builder behaviour probe (local bare origin, an evidence tag, a pinned inputs file)")
    td = tempfile.mkdtemp(prefix="pdlbuild.")
    try:
        G = ["/usr/bin/git"]
        origin = os.path.join(td, "origin.git"); sh(G + ["init", "-q", "--bare", "-b", "main", origin])
        seed = os.path.join(td, "seed"); sh(G + ["clone", "-q", origin, seed])
        os.makedirs(os.path.join(seed, "docs/x")); open(os.path.join(seed, "a.py"), "w").write("1\n")
        open(os.path.join(seed, "docs/x/inputs-sha256.txt"), "w").write("ab  %s/runP/r/data/f.npz\nab  %sX/runQ/r/f\n" % (ROOT, ROOT))
        sh(G + ["add", "."], seed); sh(G + ["commit", "-q", "-m", "c1"], seed); sh(G + ["push", "-q", "origin", "HEAD:main"], seed)
        main = sh(G + ["-C", seed, "rev-parse", "HEAD"])
        heads = {}
        for br, tag in (("t", "evidence/keep-1"), ("u", None)):
            sh(G + ["checkout", "-q", "-b", br, "main"], seed); open(os.path.join(seed, br), "w").write(br)
            sh(G + ["add", "."], seed); sh(G + ["commit", "-q", "-m", br], seed); sh(G + ["push", "-q", "origin", br], seed)
            heads[br] = sh(G + ["-C", seed, "rev-parse", "HEAD"])
            if tag:
                sh(G + ["tag", "-a", "-m", "k", tag], seed); sh(G + ["push", "-q", "origin", "refs/tags/" + tag], seed)
        sh(G + ["checkout", "-q", "main"], seed)
        lap = os.path.join(td, "laptop"); sh(G + ["clone", "-q", origin, lap])
        names = {"runP/r": main, "runQ/r": heads["t"], "runR/r": heads["u"], "runS/r": main}
        rec = lambda p, h_: {"path": "%s/%s" % (ROOT, p), "verdict": "SAFE", "kind": "git-dir", "git_type": "dir", "head": h_, "branch": "(detached)",
                             "changed": 0, "untracked": 0, "ignored": 0, "root_mtime": "2026-01-01T00:00:00Z", "listing_inodes": "10", "listing_GiB": "0.01"}
        roots = [rec(p, h_) for p, h_ in sorted(names.items())]
        roots += [dict(rec("pad/%03d" % i, main), verdict="EXCLUDED") for i in range(322 - len(roots))]
        fp = os.path.join(td, "final.json"); json.dump({"roots": roots}, open(fp, "w"))
        cl = [{"path": r["path"], "git": "dir", "status": "complete", "nested": [], "incl_inodes": 10, "own_inodes": 10,
               "incl_newest_mtime": "2026-01-02T00:00:00Z"} for r in roots]
        cl += [dict(cl[0], path="%s/zz/%03d" % (ROOT, i)) for i in range(573 - len(cl))]
        lp = os.path.join(td, "listing.json"); json.dump({"clone_roots": cl}, open(lp, "w"))
        hold = os.path.join(td, "hold.tsv"); open(hold, "w").write("path\tverdict\treason\tsource\n%s/runS/r\tNEEDS-OWNER\tobjected\tlane x\n" % ROOT)
        allow = os.path.join(td, "allow.tsv"); open(allow, "w").write("path\tbasis\truling\n%s/runP/r\tre-derivable\tdirector\n" % ROOT)
        noallow = os.path.join(td, "noallow.tsv"); open(noallow, "w").write("path\tbasis\truling\n")
        stale = os.path.join(td, "stale.tsv"); open(stale, "w").write("path\tbasis\truling\n%s/runP/r\tb\tr\n%s/runQ/r\tb\tr\n" % (ROOT, ROOT))
        prot = os.path.join(pkg, "..", "dryrun-package", "prot.txt")

        def build(al, out):
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(pkg, "build_delete_list.py"), "--final", fp, "--listing", lp,
                                "--hold", hold, "--allow", al, "--prot", prot, "--repo", lap, "--out", out], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, universal_newlines=True, timeout=300,
                               env={"PATH": "/usr/bin:/bin", "HOME": td, "GIT_CONFIG_NOSYSTEM": "1"})
            return r
        r = build(allow, os.path.join(td, "ok"))
        lst = open(os.path.join(td, "ok", "delete-list.tsv")).read().splitlines() if r.returncode == 0 else []
        got = dict((l.split("\t")[2][len(ROOT) + 1:], l.split("\t")) for l in lst[1:])
        gate("BUILD-PROBE-SET", r.returncode == 0 and sorted(got) == ["runP/r", "runQ/r"],
             "delete set = SAFE - held (runS) - not durable (runR): %s rc %d %s" % (sorted(got), r.returncode, (r.stdout + r.stderr)[-300:]))
        gate("BUILD-PROBE-DURABLE", got.get("runQ/r", [""] * 14)[12] == "refs/tags/evidence/keep-1" and got.get("runP/r", [""] * 14)[12] == "origin/main"
             and "not durable (NEEDS-OWNER, HEAD only on a branch that may be deleted) 1" in (open(os.path.join(td, "ok", "build-summary.txt")).read() if r.returncode == 0 else ""),
             "a HEAD only in a pushed evidence/* tag is durable; one only on a branch is left out")
        gate("BUILD-PROBE-BASIS", got.get("runP/r", [""] * 14)[13] == "re-derivable" and "ALLOWED  %s/runP/r" % ROOT in r.stdout
             and (ROOT + "X") not in r.stdout.split("hits in SAFE roots:")[-1], "an allowed pinned hit is reported and its basis carried; a lookalike prefix is not a hit")
        r = build(noallow, os.path.join(td, "na"))
        gate("BUILD-PROBE-PINNED", r.returncode == 2 and "with no allow row" in r.stdout and not os.path.exists(os.path.join(td, "na")),
             "a pinned path in a delete root with no allow row refuses the build")
        r = build(stale, os.path.join(td, "st"))
        gate("BUILD-PROBE-STALE-ALLOW", r.returncode == 2 and "allow row(s)" in r.stdout and not os.path.exists(os.path.join(td, "st")),
             "an allow row no pin needs refuses the build")
    finally:
        shutil.rmtree(td, ignore_errors=True)


def finalize_real(P):
    say("== 8. finalize reverse pass on the REAL run-2 records")
    src = open(P["finalize"]).read()
    g_ = {"__name__": "fin_probe"}
    exec(compile(src[:src.index("\ndef main():")], P["finalize"], "exec"), g_)
    F = json.load(open(P["final"]))["roots"]
    safe0 = sum(1 for r in F if r["verdict"] == "SAFE")
    moved = g_["reverse_pass"](F)
    safe1 = sum(1 for r in F if r["verdict"] == "SAFE")
    pm = [r for r in F if r["path"] == PET_MATRIX]
    gate("FIN-REVERSE-REAL", safe0 == 168 and moved == [PET_MATRIX] and safe1 == 167 and pm and pm[0]["verdict"] == "NEEDS-OWNER"
         and pm[0]["reasons"] == ["alternates target of %s/pet-a1-exec-20260918 (kept)" % ROOT],
         "run-2 final (before the pass): SAFE %d -> %d; moved %s" % (safe0, safe1, moved))
    FR = json.load(open(P["final-reverse"]))
    durs = {}
    for r in FR["roots"]:
        if r["verdict"] == "SAFE":
            durs[r.get("head_durable")] = durs.get(r.get("head_durable"), 0) + 1
    gate("FIN-DURABLE-REAL", sum(durs.values()) == 167 and durs.get("origin/main") == 159 and None not in durs,
         "final-reverse SAFE 167, each durable: %s" % sorted(durs.items(), key=str))


REMOTE_WRAP = r'''#!/bin/bash
export PATH="%(shim)s:$PATH" HOME=/global/homes/j/josephrb PROBE_T="%(t)s" PROBE_CASE="%(case)s"
exec bash -s
'''
SHIMS = {
    "hostname": '#!/bin/bash\n[ "$PROBE_CASE" = badhost ] && echo dtn03 || echo login31\n',
    "squeue": '#!/bin/bash\necho "$*" >> "$PROBE_T/squeue.args"\n[ "$PROBE_CASE" = live ] && echo "123|eav139_order3|RUNNING"\nexit 0\n',
    "sacct": '#!/bin/bash\necho "$*" >> "$PROBE_T/sacct.args"\necho "88|old|COMPLETED"\n[ "$PROBE_CASE" = sacctlive ] && echo "90|x|PENDING"\nexit 0\n',
    "date": '#!/bin/bash\n[ "$1" = -d ] && { echo 2026-11-28T00:00:00; exit 0; }\nexec /bin/date "$@"\n',
    "mktemp": '#!/bin/bash\n[ "$1" = -d ] && [ "$2" = "/global/homes/j/josephrb/.psdel.XXXXXX" ] || exit 9\n'
              'd="$PROBE_T/remote.$$"; mkdir "$d" && echo "$d"; echo "$d" > "$PROBE_T/remote.dir"\n',
    "nice": '#!/bin/bash\n[ "$1" = -n ] && [ "$2" = 19 ] || exit 9\nshift 2\necho "$*" > "$PROBE_T/python.argv"\n'
            'o=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && o=$2; shift; done\nmkdir "$o"\n'
            'for f in delete-receipt.tsv deleter.json; do echo "fake $f" > "$o/$f"; done\necho done\n',
    "sha256sum": '#!/bin/bash\nshasum -a 256 "$@"\n',
}


def connect_probe(pkg):
    say("== 9. connect behaviour probe (TEST mode, fake remote, the EXCLUSIVE lock gate)")
    tok = "ACK-COV2D-PROBE-1"
    own = "token=%s\nlane=cov2d\nissued_utc=2026-12-12T00:00:00Z\nlaunch_by_utc=2026-12-12T01:00:00Z\n%s\nfence=%s\nfamilies=pscratch_delete\n" % (tok, RESERVE, "f" * 64)
    other = "token=ACK-COV2D-OTHER-2\nlane=ens-build\nissued_utc=2026-12-12T00:00:00Z\nlaunch_by_utc=2026-12-12T01:00:00Z\n%s\nfence=%s\nfamilies=-\n" % (RESERVE, "e" * 64)
    pend = other.replace("token=ACK-COV2D-OTHER-2", "token=PENDING-ACK-COV2D-OTHER-3-4242")
    cases = [("ok", own, "dry", 0, "PSDEL OK (dry)"), ("ok", own, "delete", 0, "PSDEL OK (delete)"),
             ("ok", own + "\n" + other, "delete", 2, "EXCLUSIVE"), ("ok", other + "\n" + own, "delete", 2, "EXCLUSIVE"),
             ("ok", own + "\n" + pend, "delete", 2, "EXCLUSIVE"), ("ok", own.replace("families=pscratch_delete", "families=-"), "delete", 2, "FAMILIES pscratch_delete"),
             ("ok", other, "delete", 2, "EXCLUSIVE"), ("ok", own, "remove", 2, "MODE"),
             ("live", own, "delete", 5, "PSDEL JOB GATE REFUSED"), ("sacctlive", own, "delete", 5, "PSDEL JOB GATE REFUSED"),
             ("badhost", own, "delete", 4, "PSDEL REMOTE HOST/HOME REFUSED")]
    res = []
    for case, lock, mode, want_rc, want in cases:
        td = tempfile.mkdtemp(prefix="pdlconn.")
        try:
            shim = os.path.join(td, "shim"); os.makedirs(shim)
            for n, s in SHIMS.items():
                open(os.path.join(shim, n), "w").write(s); os.chmod(os.path.join(shim, n), 0o755)
            rw = os.path.join(td, "remote.sh"); open(rw, "w").write(REMOTE_WRAP % {"shim": shim, "t": td, "case": case})
            home = os.path.join(td, "home"); os.makedirs(os.path.join(home, ".cov2d"))
            open(os.path.join(home, ".cov2d", "window.lock"), "w").write(lock)
            env = {"PATH": "/usr/bin:/bin", "COV2D_TEST": "1", "COV2D_TEST_HOME": home, "COV2D_TEST_REMOTE": rw, "COV2D_TEST_WALL": "60"}
            outd = os.path.join(td, "out")
            r = subprocess.run(["/bin/bash", os.path.join(pkg, "connect_pscratch_delete.sh"), tok, outd, mode], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, universal_newlines=True, env=env, timeout=120)
            rd = lambda f: open(os.path.join(td, f)).read() if os.path.exists(os.path.join(td, f)) else ""
            ran_py = rd("python.argv")
            rdir = rd("remote.dir").strip() or None
            ok = r.returncode == want_rc and want in r.stdout
            if want_rc == 0:
                fetched = all(os.path.exists(os.path.join(outd, f)) and open(os.path.join(outd, f)).read() == "fake %s\n" % f
                              for f in ("delete-receipt.tsv", "deleter.json"))
                ok = ok and fetched and ("--mode %s" % mode) in ran_py and "--cap-s 4200" in ran_py and rdir and not os.path.exists(rdir) \
                    and rd("squeue.args").strip() == "--all -h -u josephrb -o %i|%j|%T"
            elif want_rc == 2:
                ok = ok and not ran_py and not rd("squeue.args") and not os.path.exists(outd)
            else:
                ok = ok and not ran_py and rdir is None
            res.append(ok)
            gate("CONNECT-%s-%s-%d" % (case.upper(), mode.upper(), len(res)), ok, "%s lock of %d block(s), mode %s: rc %d (want %d) %r"
                 % (case, lock.strip().count("\n\n") + 1, mode, r.returncode, want_rc, r.stdout.strip().splitlines()[-1:]))
        finally:
            shutil.rmtree(td, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trial", action="store_true")
    ap.add_argument("--plant", action="store_true")
    a = ap.parse_args()
    pkg = os.path.abspath(a.pkg)
    tree_dir = os.path.dirname(pkg)
    say("cov2d fence: pscratch cleanup DELETE package %s (%s)" % (pkg, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    say("sha256 %s fence_pscratch_delete.py" % sha(os.path.abspath(__file__)))
    for f in ("deleter.py", "connect_pscratch_delete.sh", "build_delete_list.py", "delete-list.tsv", "listing-roots.tsv", "hold-roots.tsv",
              "allow-pinned.tsv", "build-summary.txt", "README.md", "../dryrun-package/finalize.py", "../dryrun-package/prot.txt"):
        p = os.path.join(pkg, f)
        say("sha256 %s %s" % (sha(p) if os.path.isfile(p) else "-", f))
    try:
        P = static(pkg, tree_dir)
        if P:
            behaviour(pkg, P, True, False, "")
            behaviour(pkg, P, False, False, "-PLAINHOME")
            behaviour(pkg, P, True, True, "-LINKROOT")
            builder_probe(pkg)
            finalize_real(P)
            connect_probe(pkg)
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
