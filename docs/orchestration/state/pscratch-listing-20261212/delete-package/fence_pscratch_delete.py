#!/usr/bin/python3 -I -B
"""cov2d fence for the pscratch cleanup DELETE package (deleter.py, connect_pscratch_delete.sh, local_gate.py + its
local-gate-allow.tsv (round 4),
build_delete_list.py, delete-list.tsv, listing-roots.tsv, hold-roots.tsv, allow-pinned.tsv) and the dry-run
finalize.py it builds on.

  fence_pscratch_delete.py --pkg DELETE-PACKAGE-DIR --repo LAPTOP-CLONE --out FILE [--trial] [--plant]

--repo is a laptop clone of the repo (read only: its origin/main as last fetched); the recent-mentions probe on the
REAL records reads it.

The package's parent dir must also hold dryrun-package/{finalize.py,prot.txt} and the run-3 finalize record
dryrun-receipts/run3-20261217T142314Z/finalize/dryrun.json (finalize.py runs its reverse borrow pass inline, so round 3
has ONE final record; round 2 had final + final-reverse).
The path/CFS scan is STRICT: the WHOLE text of every run file, comments and docstrings included. The other static
gates read code (AST for Python; shell comments dropped), count invocations and order by code position. Then
behaviour probes, all on fake trees with real local git (instrumented: every scandir, open, os.open, lstat and
subprocess call is logged): the deleter (dry and delete; home a link, home plain, home + user dir links), the list
builder (a local bare origin with an evidence tag and a pinned inputs file), the finalize reverse pass on the REAL
run-3 record (a fixed point: it must move nothing) and on that record with one injected borrow, the builder's recent-mentions check on the REAL records and the laptop clone, the local gate on fixture
repos, and the connect in TEST mode against a fake remote (the EXCLUSIVE lock gate at start AND before each root).
FIX-UP (2026-12-12, after the 16:04Z delete run left 16 INCOMPLETE roots): the fix-up inputs are re-derived here from
the committed delete receipt, the delete list and the laptop clone (git ls-tree -r of each recorded HEAD); the
STOP-ON-FIRST, fix-up scan (identity, cutoff), unlock and fixup-dry gates are read statically and probed on a fake
partial tree with read-only dirs and a tracked link to a read-only dir outside the root (fixup_probe), and the
connect's exit 8 and showquota are probed in TEST mode.
Run it with CPython 3.9 (the 12-12 laptop /usr/bin/python3 was 3.9.6; on omni-fleet, where /usr/bin/python3 is 3.12, use
/home/agent/.local/share/uv/python/cpython-3.9-linux-x86_64-gnu/bin/python3.9): the static gates compare ast.unparse text, which
differs across Python versions (3.9 writes "(a, b) = ...", 3.11+ "a, b = ..."); the PYTHON-3.9 gate refuses any other version.
Exactly one RESULT line: RESULT: CLEAR, RESULT: TRIAL CLEAR (--trial), or RESULT: STOP (n gates).
"""
import argparse, ast, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, time

ROOT = "/pscratch/sd/j/josephrb"
HOMEP = "/global/homes/j/josephrb"
ALLOWED_PATHS = {ROOT, HOMEP}
PATH_TOKEN = re.compile(r"/(?:pscratch|global|dvs_ro|dvs|gpfs|scratch|cfs)(?![A-Za-z0-9_-])(?:/[A-Za-z0-9._@+-]+)*")
FS_WORD = re.compile(r"(?i)(?<![A-Za-z0-9_])(?:cfs|dvs_ro|dvs|global|gpfs)(?![A-Za-z0-9_])")
RESERVE = "reserve=cpu=0 gpu=0 pscratch=0 cfs=0"
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
RUN3 = "dryrun-receipts/run3-20261217T142314Z"   # round 3 (was run2-20261212T132307Z on 12-12)
N_LIST, N_ROOTS = 42, 573   # round 3: 42 SAFE roots, held 0 (was 163 on 12-12); listing roots unchanged
N_SAFE3, N_EXCL3 = 42, 3   # run-3 finalize: SAFE 42, NEEDS-OWNER 0, EXCLUDED 3
N_FIX = 16
DEL_RUN = "delete-receipts/run-20261212T160424Z/delete"
# the 12-12 fix-up rows carry the ROUND-2 delete list's HEAD/inodes/basis: read that list from git by commit, pinned by sha
R2_LIST_COMMIT = "ab74f1d8f2a5a33b628979c0056422fc5c8c396f"
R2_LIST_SHA = "aca2e6456b076ec893f45c6eb930ce8959345fa0fbd461e104b77a67dd8f736f"
R2_LIST_PATH = "docs/orchestration/state/pscratch-listing-20261212/delete-package/delete-list.tsv"
FIX_COLS = ["n", "kind", "path", "head", "inodes", "basis", "delete_n", "cutoff_utc"]
LG_EXCLUDE_DIR = "docs/orchestration/state/pscratch-listing-20261212/"
N_GATE_ALLOW = 11      # round 4 (DIR-RULING-PSCRATCH-DELETE-R4-1218): the 11 reviewed hits of the 09:30Z refusal, no more
GATE_PATTERN = ('clone.*(--shared|--reference|--local|[[:space:]]-s([[:space:]]|$))'
                '|objects/info/alternates|GIT_ALTERNATE_OBJECT_DIRECTORIES')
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


BANNED = re.compile(r"os\.(walk|listdir|system|popen|exec\w*|spawn\w*|fdopen|stat|readlink|[fl]?chmod|[fl]?chown|chflags|lchflags|remove|unlink|"
                    r"rename|replace|rmdir|removedirs|makedirs|utime|truncate|symlink|link|write|chdir|kill)|io\.\w+|"
                    r"shutil\.\w+|subprocess\.(?!run$|TimeoutExpired$)\w+|.*\.is_(dir|file|symlink)|"
                    r"os\.path\.(getsize|getatime|exists)|.*\.(write_text|write_bytes|unlink|rmdir|touch)")


# ---------------------------------------------------------------------------------------------------------- static
def static(pkg, tree_dir):
    say("== 1. inputs and pins")
    P = {k: os.path.join(pkg, k) for k in ("deleter.py", "connect_pscratch_delete.sh", "build_delete_list.py", "local_gate.py",
                                           "delete-list.tsv", "listing-roots.tsv", "hold-roots.tsv", "allow-pinned.tsv",
                                           "build-summary.txt", "README.md", "fixup-list-16.tsv", "fixup-tracked.tsv",
                                           "make_fixup_inputs.py", "local-gate-allow.tsv")}
    P["receipt"] = os.path.join(tree_dir, DEL_RUN, "delete-receipt.tsv")
    P["deljson"] = os.path.join(tree_dir, DEL_RUN, "deleter.json.txt")
    P["prot"] = os.path.join(tree_dir, "dryrun-package", "prot.txt")
    P["finalize"] = os.path.join(tree_dir, "dryrun-package", "finalize.py")
    P["final"] = os.path.join(tree_dir, RUN3, "finalize", "dryrun.json")
    for p in P.values():
        if not (os.path.isfile(p) and not os.path.islink(p)):
            gate("FILES", False, "%s missing or a link" % p)
            return False
    de, con, bd, lg = (open(P["deleter.py"]).read(), open(P["connect_pscratch_delete.sh"]).read(),
                       open(P["build_delete_list.py"]).read(), open(P["local_gate.py"]).read())
    lst = open(P["delete-list.tsv"]).read().splitlines()
    rts = open(P["listing-roots.tsv"]).read().splitlines()
    lsha, rsha = sha(P["delete-list.tsv"]), sha(P["listing-roots.tsv"])
    gate("LIST-SHAPE", lst[:1] == ["\t".join(LIST_COLS)] and len(lst) == N_LIST + 1 and len(rts) == N_ROOTS + 1,
         "delete list %d rows (want %d), listing roots %d (want %d)" % (len(lst) - 1, N_LIST, len(rts) - 1, N_ROOTS))
    gate("PROT-36", sha(P["prot"]) == PROT_SHA and len([l for l in open(P["prot"]) if l.strip()]) == 36, "prot %s" % sha(P["prot"])[:12])
    fsha, tsha = sha(P["fixup-list-16.tsv"]), sha(P["fixup-tracked.tsv"])
    pl = re.findall(r"^(DELETER_SHA|GATE_SHA|LIST_SHA|ROOTS_SHA|PROT_SHA|FIX_SHA|TRACKED_SHA)=([0-9a-f]{64})$", con, re.M)
    pins = dict(pl)
    PK = ("DELETER_SHA", "GATE_SHA", "LIST_SHA", "ROOTS_SHA", "PROT_SHA", "FIX_SHA", "TRACKED_SHA")
    gate("PINS", len(pl) == len(PK) and pins == {"DELETER_SHA": sha(P["deleter.py"]), "GATE_SHA": sha(P["local_gate.py"]), "LIST_SHA": lsha,
                                                 "ROOTS_SHA": rsha, "PROT_SHA": PROT_SHA, "FIX_SHA": fsha, "TRACKED_SHA": tsha},
         "connect pins (once each) deleter %s gate %s list %s roots %s prot %s fix-up list %s tracked %s"
         % tuple(pins.get(k, "-")[:12] for k in PK))
    pchk = [l for l in sh_code(con).splitlines() if re.match(r'^\[ "\$\(shasum -a 256 "\$[A-Z]+(/[a-z0-9_.-]+)?" \| cut -d\' \' -f1\)" = "\$[A-Z_]+" \] \|\| die', l)]
    want_chk = ['"$HERE/deleter.py"', '"$HERE/delete-list.tsv"', '"$HERE/fixup-list-16.tsv"', '"$HERE/fixup-tracked.tsv"', '"$LISTF"',
                '"$HERE/listing-roots.tsv"', '"$PROT"', '"$HERE/local_gate.py"']
    gate("CONNECT-PIN-CHECKS", [re.search(r'shasum -a 256 ("[^"]+")', l).group(1) for l in pchk] == want_chk
         and [re.search(r'= "(\$[A-Z_]+)" \]', l).group(1) for l in pchk]
         == ["$DELETER_SHA", "$LIST_SHA", "$FIX_SHA", "$TRACKED_SHA", "$LIST_PIN", "$ROOTS_SHA", "$PROT_SHA", "$GATE_SHA"],
         "the connect checks every shipped file against its pin before the ssh, the mode's list against LIST_PIN: %d checks" % len(pchk))
    d1 = re.findall(r'^LIST_SHA = "([0-9a-f]{64})"$', de, re.M)
    d2 = re.findall(r'^ROOTS_SHA = "([0-9a-f]{64})"$', de, re.M)
    d3 = re.findall(r'^FIX_SHA = "([0-9a-f]{64})"$', de, re.M)
    d4 = re.findall(r'^TRACKED_SHA = "([0-9a-f]{64})"$', de, re.M)
    gate("DELETER-PINS", d1 == [lsha] and d2 == [rsha] and d3 == [fsha] and d4 == [tsha],
         "the deleter pins the shipped list %s, roots %s, fix-up list %s and tracked list %s once each"
         % (lsha[:12], rsha[:12], fsha[:12], tsha[:12]))
    summ = open(P["build-summary.txt"]).read()
    gate("BUILD-SUMMARY", ("outputs: delete-list.tsv %s, listing-roots.tsv %s" % (lsha, rsha)) in summ
         and summ.startswith("pscratch delete list: %d roots" % N_LIST), "build-summary.txt names the shipped list and roots shas")
    # the list must be the committed run-3 final SAFE set minus the hold file, with the final's baseline values
    F = json.load(open(P["final"]))["roots"]
    nf = U(assigns(ast.parse(bd)).get("N_FINAL"))
    gate("BUILD-N-FINAL", nf == str(len(F)) and len(set(r["path"] for r in F)) == len(F),
         "the builder's N_FINAL %s = the run-3 final's %d distinct roots" % (nf, len(F)))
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
         "list = run-3 final SAFE minus %d held, in order, with the final's HEAD/counts/root mtime and the allow basis; mismatched %s"
         % (len(hold), mism[:3]))
    gate("HOLD-ALLOW-HEADERS", open(P["hold-roots.tsv"]).read().splitlines()[0] == "path\tverdict\treason\tsource"
         and open(P["allow-pinned.tsv"]).read().splitlines()[0] == "path\tbasis\truling", "hold and allow headers")

    say("== 2. path gates (STRICT: the whole text, comments and docstrings included; every occurrence)")
    mf = open(P["make_fixup_inputs.py"]).read()
    for name, whole, n_res in (("deleter.py", de, 0), ("build_delete_list.py", bd, 0), ("connect", con, 1), ("local_gate.py", lg, 0),
                               ("make_fixup_inputs.py", mf, 0)):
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
    gate("IMPORTS", imps == ["argparse", "calendar", "hashlib", "json", "os", "select", "socket", "stat", "subprocess", "sys", "time"],
         "imports %s" % imps)
    gate("CONSTS", U(A.get("ROOT")) == "'%s'" % ROOT and U(A.get("HOME_PREFIX")) == "'%s/'" % HOMEP and U(A.get("PROT_LINES")) == "36"
         and U(A.get("N_LIST")) == str(N_LIST) and U(A.get("N_ROOTS")) == str(N_ROOTS) and U(A.get("GIT")) == "'/usr/bin/git'"
         and U(A.get("RM")) == "'/bin/rm'" and U(A.get("RM_TIMEOUT_S")) == "600" and U(A.get("NOATIME")) == "getattr(os, 'O_NOATIME', None)"
         and U(A.get("ROOT_REAL")) == "'%s'" % ROOT,
         "ROOT, ROOT_REAL, HOME_PREFIX, PROT_LINES 36, N_LIST %d, N_ROOTS %d, GIT, RM /bin/rm, RM_TIMEOUT_S 600, NOATIME" % (N_LIST, N_ROOTS))
    gate("PY36", not [n for n in ast.walk(tree) if type(n).__name__ in ("JoinedStr", "NamedExpr")], "no f-strings or walrus (python 3.6)")
    names = [dotted(c.func) for c in calls(tree)]
    walks = [c for c in calls(tree) if dotted(c.func) == "os.walk"]
    fchs = [c for c in calls(tree) if dotted(c.func) == "os.fchmod"]
    allowed = set(id(c) for c in walks if within(c, fn(tree, "fixup_scan"))) | set(id(c) for c in fchs if within(c, fn(tree, "unlock")))
    banned = [dotted(c.func) for c in calls(tree) if BANNED.fullmatch(dotted(c.func)) and id(c) not in allowed]
    gate("NO-WRITE-DELETE-APIS", not banned and len(walks) == 1 and len(fchs) == 1 and len(allowed) == 2,
         "banned calls %s; the only exceptions: ONE os.walk in fixup_scan() and ONE os.fchmod in unlock() (%d walk, %d fchmod)"
         % (banned, len(walks), len(fchs)))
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
    p_dry = rmt.find("if self.mode not in ('delete', 'fixup'):")
    p_rm = rmt.find("[RM, '-rf', '--', root]")
    gate("RM-GUARDS", 0 <= p_last < p_chk < p_dry < p_rm and "return ('DRY-OK'," in rmt and "if os.path.lexists(root):" in rmt,
         "remove(): last lstat (not a link, a dir, ours) -> dry mode returns before rm -> rm -> the root must be gone")
    pt = U(fn(tree, "process"))
    rbr = [pt.find(s) for s in ("if self.mode in FIX_MODES:", "return self.fixup(row)", "why = self.recheck(row)", "if why:",
                                "return ('SKIPPED', '%s; non-writable dirs before rm: %d' % (why, self.nonw.get(row['path'], -1)))",
                                "(v, why) = self.remove(row)")]
    gate("RECHECK-BEFORE-RM", all(x >= 0 for x in rbr) and rbr == sorted(rbr) and pt.count("self.remove(") == 1 and pt.count("self.fixup(") == 1,
         "process(): fix-up modes go to fixup() only; else re-check, SKIPPED on any reason (with the non-writable count), only then remove(): %s" % rbr)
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
    sd_new = [c for c in sd if within(c, fn(tree, "newest"))]
    sd_top = [c for c in sd if within(c, fn(tree, "top_dirs"))]
    gate("SCANDIR-INSIDE", len(sd) == 2 and len(sd_new) == 1 and U(sd_new[0].args[0]) == "self.inside(root, cur)"
         and "s = e.stat(follow_symlinks=False)" in nw and "if self.left() <= 0:" in nw and "return None" in nw
         and len(sd_top) == 1 and U(sd_top[0].args[0]) == "ROOT",
         "two scandirs: newest() via inside() (lstat-only, stops at the deadline) and ONE of ROOT itself in top_dirs()")
    td_ = U(fn(tree, "top_dirs"))
    gate("TOP-DIRS", "if p in roots or self.protected_or_under(p):" in td_ and "s = e.stat(follow_symlinks=False)" in td_
         and "if stat.S_ISLNK(s.st_mode):" in td_ and "elif stat.S_ISDIR(s.st_mode):" in td_ and "p = ROOT + '/' + e.name" in td_,
         "top_dirs(): ROOT's own entries only, not listing roots, never protected, links listed and not followed")
    ins = U(fn(tree, "inside"))
    gate("INSIDE", "if not is_under(p, root) or self.protected_or_under(p):" in ins, "inside(): under the delete root and never protected")
    gate("IS-UNDER", "return p == q or p.startswith(q + '/')" in U(fn(tree, "is_under")), "is_under exact or q + '/'")
    oo = [c for c in calls(tree) if dotted(c.func) == "os.open"]
    oo_ul = [c for c in oo if within(c, fn(tree, "unlock"))]
    gate("OS-OPEN-NOATIME", len(oo) == 3 and len(oo_ul) == 1 and U(oo_ul[0].args[1]) == "os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | NOATIME"
         and all(U(c.args[1]) == "os.O_RDONLY | os.O_NOFOLLOW | NOATIME" for c in oo if c is not oo_ul[0]),
         "every os.open is O_RDONLY|O_NOFOLLOW|O_NOATIME (unlock(): plus O_DIRECTORY): %s" % [U(c.args[1]) for c in oo])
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
    order = [mt.find(s) for s in ("if a.root != ROOT:", "if real != ROOT_REAL:", "if a.mode not in MODES:",
                                  "if not 60 <= a.cap_s <= 4200:", "if NOATIME is None:", "run_dir = own_dir(",
                                  "want_list = FIX_SHA if a.mode in FIX_MODES else LIST_SHA", "if not got == a.list_sha == want_list:",
                                  "rows = load_fixup(raw) if a.mode in FIX_MODES else load_list(raw)",
                                  "if not tgot == a.tracked_sha == TRACKED_SHA:", "tracked = load_tracked(traw, len(rows)) if a.mode in FIX_MODES else None",
                                  "if not rgot == a.roots_sha == ROOTS_SHA:", "if len(prot_all) != PROT_LINES:",
                                  "if y.startswith(x + '/'):", "if roots.get(p) != 'dir':",
                                  "if any((is_under(p, q) or is_under(q, p) for q in protected)):",
                                  "if [q for q in roots if q != p and is_under(q, p)]:", "os.mkdir(a.out, 448)", "res = dl.run(rows, roots)")]
    gate("MAIN-ORDER", all(x >= 0 for x in order) and order == sorted(order)
         and U(A.get("MODES")) == "('dry', 'delete', 'fixup-dry', 'fixup')" and U(A.get("FIX_MODES")) == "('fixup-dry', 'fixup')",
         "root, realpath, mode (dry, delete, fixup-dry, fixup), cap 60..4200, O_NOATIME, run dir, the mode's pinned list sha, rows, tracked "
         "sha, roots sha, prot 36, nesting, roots, protected, nested listing root, mkdir, run: %s" % order)
    gate("LOAD-LIST", "if len(rows) != N_LIST:" in U(fn(tree, "load_list")) and "not clean_path(r['path'])" in U(fn(tree, "load_list"))
         and "if len(roots) != N_ROOTS:" in U(fn(tree, "load_roots")), "row counts and clean paths")
    gate("CLEAN-PATH", "comps = p[len(ROOT) + 1:].split('/') if p.startswith(ROOT + '/') else []" in U(fn(tree, "clean_path"))
         and "set(c) <= PATH_CHARS" in U(fn(tree, "clean_path")), "a path is ROOT + '/' + clean components only")
    rt = U(fn(tree, "run"))
    bo = [rt.find(s) for s in ("(top, links) = self.top_dirs(roots)", "for R in sorted(roots) + top:", "targets[R] = self.borrows(R)",
                               "if unknown:", "self.record(row, 'REFUSED', 'borrowed-by unknown",
                               "if self.stopped:", "if self.left() <= 0:", "alive = [(R, k) for (R, k) in names.get(d, []) if R not in gone]",
                               "surv = [(R, k) for (R, k) in alive if R not in dset or R in kept]", "if surv:",
                               "self.record(row, 'REFUSED', '%s target of surviving root %s'", "elif alive:", "elif not self.ask(row):",
                               "self.stopped = 'EXCLUSIVE:", "(v, why) = self.process(row)",
                               "(gone if v in ('DELETED', 'DRY-OK', 'FIXUP-DRY-OK') else kept).add(d)", "'borrow cycle among delete roots'")]
    gate("BORROWED-BY", all(x >= 0 for x in bo) and bo == sorted(bo) and rt.count("if d != R and is_under(t, d):") == 1,
         "every listing root AND every new top-level dir scanned; any UNKNOWN refuses all; stopped; deadline; a surviving borrower "
         "REFUSES; wait for delete borrowers; ASK before each root; kept = not gone; cycles refused: %s" % bo)
    ak = U(fn(tree, "ask"))
    gate("ASK-EACH-ROOT", de.count("self.process(") == 1 and rt.count("self.ask(row)") == 1
         and all(s in ak for s in ("sys.stdout.write('ASK %d %s\\n' % (row['n'], row['path']))", "sys.stdout.flush()",
                                   "select.select([0], [], [], ASK_TIMEOUT_S)", "if not r:\n", "c = os.read(0, 1)", "if not c:\n",
                                   "return buf == b'GO\\n'"))
         and U(A.get("ASK_TIMEOUT_S")) == "300",
         "the one process() call follows ask(); ask prints ASK n path, waits <= 300 s, and only the exact answer GO goes on")
    bt = U(fn(tree, "borrows"))
    gate("BORROW-READS", all(s in bt for s in ("'objects/info/alternates', 'objects/info/http-alternates'", "gp + '/commondir'",
                                                "out.append(('gitdir', g))", "g + '/commondir'", "raise Unknown(st)"))
         and "if self.protected_or_under(path):" in U(fn(tree, "read_borrow")),
         "alternates, http-alternates, commondir, gitdir (+ its commondir); never protected; a bad chain is UNKNOWN")
    gate("RECEIPT-FSYNC", "os.fsync(self.receipt.fileno())" in U(fn(tree, "record")), "each receipt line is flushed and fsync'd")

    say("== 3b. deleter.py fix-up (AST): STOP-ON-FIRST, fixup(), fixup_scan(), unlock(), inputs")
    ut = U(tree)
    so = U(fn(tree, "stop_on"))
    sor = [rt.find(s) for s in ("self.record(row, 'REFUSED', '%s target of surviving root %s'", "self.stop_on(row, 'REFUSED')", "elif alive:",
                                "(v, why) = self.process(row)", "self.record(row, v, why)", "self.stop_on(row, v)",
                                "(gone if v in ('DELETED', 'DRY-OK', 'FIXUP-DRY-OK') else kept).add(d)")]
    gate("STOP-ON-FIRST", "if v == 'INCOMPLETE' or (self.mode in FIX_MODES and v not in ('DELETED', 'FIXUP-DRY-OK')):" in so
         and "self.stopped = 'STOP-ON-FIRST: row %d %s was %s' % (row['n'], row['path'], v)" in so and "self.stop_kind = 'first'" in so
         and ut.count("self.stop_on(") == 2 and ut.count("self.stop_kind = 'first'") == 1 and all(x >= 0 for x in sor) and sor == sorted(sor)
         and rt.find("if self.stopped:") < rt.find("alive = ["),
         "stop_on(): the first INCOMPLETE (any mode), or in a fix-up mode any verdict but DELETED/FIXUP-DRY-OK, stops the run; called "
         "after each processed root and after a borrowed-by REFUSED; a stopped run starts no root: %s" % sor)
    fx = U(fn(tree, "fixup"))
    fxo = [fx.find(s) for s in ("st = self.chain_state(root)", "if st != 'ok':", "s0 = os.lstat(root)",
                                "if stat.S_ISLNK(s0.st_mode) or not stat.S_ISDIR(s0.st_mode) or s0.st_uid != os.getuid():",
                                "(stop, nonw) = self.fixup_scan(row)", "if stop:\n        return stop",
                                "if self.mode == 'fixup-dry':\n        return ('FIXUP-DRY-OK', note)", "err = self.unlock(root, nonw)",
                                "if err:\n        return ('SKIPPED', 'unlock: %s' % err)", "(v, why) = self.remove(row)")]
    gate("FIXUP-ORDER", all(x >= 0 for x in fxo) and fxo == sorted(fxo) and ut.count("self.unlock(") == 1 and ut.count("self.fixup_scan(") == 1
         and ut.count("self.remove(") == 2,
         "fixup(): chain, a plain dir of ours, the scan (any stop returns), fixup-dry returns before any change, unlock, then the ONE "
         "remove(): %s" % fxo)
    fs = U(fn(tree, "fixup_scan"))
    wk = [c for c in calls(tree) if dotted(c.func) == "os.walk"]
    fso = [fs.find(s) for s in ("(files, dirs) = self.tracked[row['n']]", "if not s0.st_mode & stat.S_IWUSR:\n        nonw.append((root, s0.st_dev, s0.st_ino))",
                                "for (cur, dnames, fnames) in os.walk(self.inside(root, root), topdown=True, onerror=errs.append, followlinks=False):",
                                "if self.left() <= 0:", "self.inside(root, cur)", "s = os.lstat(self.inside(root, p))",
                                "if not isdir and s.st_mtime_ns > self.cutoff_ns:", "if isdir and (not s.st_mode & stat.S_IWUSR):",
                                "ok = rel == '.git' or rel.startswith('.git/') or rel in files or (isdir and rel in dirs) or allowlisted(rel + '/' if isdir else rel)",
                                "if not ok:\n                extra.append(rel)", "if errs:", "if extra:", "return (('REFUSED', 'identity:", "if newer:",
                                "return (None, nonw)")]
    gate("FIXUP-SCAN", all(x >= 0 for x in fso) and fso == sorted(fso) and len(wk) == 1
         and [(k.arg, U(k.value)) for k in wk[0].keywords] == [("topdown", "True"), ("onerror", "errs.append"), ("followlinks", "False")]
         and "isdir = stat.S_ISDIR(s.st_mode)" in fs and "rel = p[len(root) + 1:]" in fs,
         "fixup_scan(): ONE os.walk (followlinks=False, errors kept), lstat via inside(), files newer than the cutoff, non-writable dirs "
         "(the root too), IDENTITY = tracked at HEAD / a tracked dir prefix / .git / allowlisted; walk error SKIPPED, identity REFUSED, "
         "newer SKIPPED: %s" % fso)
    ul = U(fn(tree, "unlock"))
    ulo = [ul.find(s) for s in ("rr = os.path.realpath(root)", "for (p, dev, ino) in nonw:",
                                "if not is_under(os.path.realpath(self.inside(root, p)), rr):", "return '%s resolves outside the root' % p",
                                "fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | NOATIME)", "s = os.fstat(fd)",
                                "if not stat.S_ISDIR(s.st_mode) or (s.st_dev, s.st_ino) != (dev, ino) or s.st_uid != os.getuid():",
                                "return '%s is not the dir the walk saw' % p", "os.fchmod(fd, stat.S_IMODE(s.st_mode) | stat.S_IWUSR)",
                                "finally:\n            os.close(fd)")]
    gate("UNLOCK", all(x >= 0 for x in ulo) and ulo == sorted(ulo) and ul.count("os.fchmod(") == 1,
         "unlock(): per walked dir: realpath inside the root, open O_NOFOLLOW|O_DIRECTORY, the same dev/inode, ours, then fchmod that fd "
         "adding ONLY u+w: %s" % ulo)
    lf, lt_ = U(fn(tree, "load_fixup")), U(fn(tree, "load_tracked"))
    gate("LOAD-FIXUP", all(s in lf for s in ("r['kind'] != 'fixup'", "not clean_path(r['path'])", "len(r['head']) != 40",
                                             "r['cutoff_utc'] != FIX_CUTOFF", "if len(rows) != N_FIX:", "r['n'] != str(i)"))
         and all(s in lt_ for s in ("f[1].startswith('/')", "'..' in f[1].split('/')", "int(f[0]) not in out", "len(f) != 2"))
         and U(A.get("FIX_COLS")) == repr(FIX_COLS) and U(A.get("N_FIX")) == str(N_FIX)
         and re.fullmatch(r"'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ'", U(A.get("FIX_CUTOFF"))) is not None
         and "dl.cutoff_ns = int(calendar.timegm(time.strptime(FIX_CUTOFF, '%Y-%m-%dT%H:%M:%SZ'))) * 10 ** 9 + 999999999" in mt,
         "load_fixup(): numbered rows, kind fixup, clean paths, 40-hex HEAD, cutoff = FIX_CUTOFF, N_FIX rows; load_tracked(): relative "
         "paths without '..', rows of the list only; the cutoff covers its whole second")
    pa = assigns(ast.parse(open(os.path.join(tree_dir, "dryrun-package", "prober.py")).read()))
    gate("ALLOWLIST-AS-PROBER", all(U(A.get(k)) == U(pa.get(k)) and A.get(k) is not None for k in ("ALLOW_DIRS", "ALLOW_DIR_SUFFIXES", "ALLOW_FILE_SUFFIXES"))
         and U(fn(tree, "allowlisted")).count("ALLOW_") == 3, "the fix-up identity's build/cache allowlist is the dry run's prober's, verbatim")
    nwt = U(fn(tree, "newest"))
    gate("NONW-COUNT", "self.nonw[root] = 0 if s0.st_mode & stat.S_IWUSR else 1" in nwt and 0 <= nwt.find("if stat.S_ISDIR(s.st_mode):") < nwt.find("if not s.st_mode & stat.S_IWUSR:") < nwt.find("self.nonw[root] += 1")
         and "'nonwritable_dirs_before_rm': dl.nonw" in mt and "'fixup_nonwritable_dirs': dl.fixdirs" in mt,
         "the delete-mode walk counts the dirs without u+w (A-2(g)); each verdict reason and deleter.json carry the count")

    say("== 4. connect (shell code, comments dropped)")
    cc = sh_code(con)
    ssh = re.findall(r"(?:^|[\s;|&(])(?:/usr/bin/)?ssh\s", cc)
    hosts = re.findall(r"\b[a-z0-9-]+\.nersc\.gov\b", cc)
    gate("ONE-SSH", len(ssh) == 1 and hosts == ["saul.nersc.gov"], "%d ssh invocation(s); host tokens %s" % (len(ssh), hosts))
    gate("NO-COPY-TOOLS", not re.search(r"(?:^|[\s;|&(])(scp|rsync|sftp|ssh-keygen|curl|wget|git)\s", cc), "no scp/rsync/sftp/curl/git")
    gate("NO-CERT", not re.search(r"cert", cc, re.I), "cov2d never reads the cert")
    lw = cc[cc.find("lock_why() {"):cc.find("\n}\n", cc.find("lock_why() {"))]
    lwo = [pos(lw, s) for s in ("n=$(awk 'BEGIN { RS = \"\" } END { print NR }' \"$LOCK\")", '[ "$n" = 1 ] || { echo "EXCLUSIVE:',
                                '|| { echo "EXCLUSIVE: the one block in $LOCK is not token $TOKEN"; return; }', "grep -cx 'lane=cov2d')\" = 1 ]",
                                "grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')\" = 1 ]", "grep -cx 'families=pscratch_delete')\" = 1 ]",
                                "  echo OK")]
    ex = [pos(cc, s) for s in ('[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die', "case $MODE in dry|delete|fixup-dry|fixup) ;; *) die", "lock_why() {",
                               'why=$(lock_why)\n[ "$why" = OK ] || die "$why"', 'mkdir "$OUTDIR" || die', "/usr/bin/ssh -o ControlPath=none")]
    gate("EXCLUSIVE-LOCK", all(x >= 0 for x in ex + lwo) and ex == sorted(ex) and lwo == sorted(lwo) and lw.count("echo OK") == 1
         and lw.count("return; }") == 7,
         "lock_why prints OK only for ONE block, ours, lane cov2d, zero reserve, families=pscratch_delete; checked before mkdir and ssh: %s %s" % (ex, lwo))
    loop = cc[cc.find("while IFS= read -r line <&8; do"):cc.find("\ndone\n", cc.find("while IFS= read -r line <&8; do"))]
    lo = [pos(loop, s) for s in ('printf \'%s\\n\' "$line" >> "$OUT"', '"ASK "*)', 'if [ -z "$stop" ]; then\n        why=$(lock_why)',
                                 '[ "$why" = OK ] || stop="$why"', "awk -F'\\t' -v n=\"$n\" -v p=\"$p\" 'NR > 1 && $1 == n && $3 == p { f = 1 } END { exit !f }' \"$LISTF\"",
                                 '[ -z "$stop" ] && [ "$asks" -gt "$NROWS" ] && stop=', 'if [ -z "$stop" ]; then\n        echo GO >&7', "echo STOP >&7")]
    gate("ASK-LOOP", all(x >= 0 for x in lo) and lo == sorted(lo) and cc.count("echo GO") == 1 and cc.count("why=$(lock_why)") == 2
         and pos(cc, "exec 7>\"$TO\" 8<\"$FROM\"") < pos(cc, "while IFS= read -r line <&8; do") < pos(cc, 'wait "$pid"; rc=$?')
         and pos(cc, "trap '' PIPE") < pos(cc, "exec 7>")
         and 'if [ -n "$stop" ]; then echo "PSDEL STOPPED' in cc and cc.count("exit 7") == 1
         and pos(cc, 'if [ -n "$stop" ]; then echo "PSDEL STOPPED') < pos(cc, 'if [ "$ok" = 1 ]; then echo "PSDEL OK'),
         "every ASK: the lock re-read (sticky STOP), the row must match, at most NROWS asks; GO only when nothing stopped; "
         "STOPPED exits 7 before OK: %s" % lo)
    rbody = con[con.find("REMOTE_BODY='"):con.find("REMOTE_SCRIPT=")]
    gate("REMOTE-FUNCTION", 'REMOTE_SCRIPT="psdel_main() {\n' in cc and cc.count("psdel_main") == 2
         and re.search(r'\n\$REMOTE_BODY\n\}\npsdel_main; exit \\\$\?"\n', cc) is not None
         and '< /dev/null); qrc=$?' in rbody and '< /dev/null); src=$?' in rbody and '--mode "$MODE" 2> "$T/deleter.stderr"\n' in rbody,
         "the remote script is ONE function parsed whole before it runs; squeue/sacct read /dev/null; the deleter keeps stdin/stdout")
    lgo = [pos(cc, s) for s in ('why=$(lock_why)', '[ "$(shasum -a 256 "$HERE/local_gate.py" | cut -d\' \' -f1)" = "$GATE_SHA" ] || die',
                                'gate_out=$(/usr/bin/python3 -I -B "$HERE/local_gate.py" --repo "$REPO" 2>&1); grc=$?',
                                '[ "$grc" = 0 ] && [ "$(printf \'%s\\n\' "$gate_out" | tail -n 1 | cut -c1-14)" = "LOCAL GATE OK:" ] || die',
                                'mkdir "$OUTDIR" || die', "/usr/bin/ssh -o ControlPath=none")]
    gate("LOCAL-GATE", all(x >= 0 for x in lgo) and lgo == sorted(lgo) and 'REPO=$(cd "$HERE/../../../../.." && pwd -P)' in cc,
         "the pinned local gate runs on the repo top, and must end LOCAL GATE OK with rc 0, before mkdir and ssh: %s" % lgo)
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
    gate("RM-MKDIR", len(rms) == 2 and 'rm -rf -- \\"$T\\"" EXIT' in cc and 'rm -f -- "$TO" "$FROM"' in cc
         and len(re.findall(r"\bmkdir\b", cc)) == 1 and 'mkfifo -m 600 "$TO" "$FROM"' in cc,
         "connect: two rm (the remote private dir trap; the two local pipes), one mkdir (local OUTDIR), one mkfifo")
    gate("ONE-PYTHON", len(re.findall(r"/usr/bin/python3\s", body)) == 1 and not re.findall(r"(?:^|[\s;|&(])python3?\s", body), "one python (the deleter)")
    gate("DELETER-ARGS", '--root /pscratch/sd/j/josephrb --list "$T/delete-list.tsv"' in body
         and '--run-dir "$T" --out "$T/out" --cap-s 4200 --mode "$MODE"' in body, "the deleter's root, cap 4200, mode")
    walls = re.findall(r"^\s*HOMED=\$HOME; WALL=(\d+)", cc, re.M)
    gate("WALL-FITS-CAP", walls == ["5100"], "real-mode wall %s s = 4200 + one 600 s rm + 300" % walls)
    gate("REMOTE-EXITS", body.count("exit 5") == 5 and body.count("exit 4") == 2, "job gates exit 5 (5 sites), host/HOME exit 4 (2)")
    gate("SHA-RECHECK", "WANT_SUMS='$DELETER_SHA $LIST_PIN $ROOTS_SHA $PROT_SHA $TRACKED_SHA'" in cc and '--list-sha "$WANT_LIST"' in body
         and '--roots-sha "$WANT_ROOTS"' in body and '--tracked "$T/tracked.tsv" --tracked-sha "$WANT_TRACKED"' in body
         and "WANT_LIST='$LIST_PIN'" in cc and "WANT_TRACKED='$TRACKED_SHA'" in cc
         and 'sums=$(sha256sum "$T/deleter.py" "$T/delete-list.tsv" "$T/listing-roots.tsv" "$T/prot.txt" "$T/tracked.tsv" | cut -c1-64 | paste -sd" " -)' in body,
         "the remote re-checks every shipped sha (the mode's list as LIST_PIN, the tracked list too)")
    lf_ = [pos(cc, s) for s in ("case $MODE in fixup-dry|fixup) LISTF=$HERE/fixup-list-16.tsv; LIST_PIN=$FIX_SHA ;; *) LISTF=$HERE/delete-list.tsv; LIST_PIN=$LIST_SHA ;; esac",
                                'NROWS=$(awk \'END { print NR - 1 }\' "$LISTF")', 'B_LIST=$(base64 < "$LISTF" | tr -d \'\\n\')',
                                'B_TRK=$(base64 < "$HERE/fixup-tracked.tsv" | tr -d \'\\n\')')]
    gate("LISTF", all(x >= 0 for x in lf_) and lf_ == sorted(lf_) and cc.count("LISTF=") == 2 and cc.count("B_LIST=$(") == 1
         and "B_TRK='$B_TRK'" in cc and 'printf "%s\\n" "$B_TRK" | base64 -d > "$T/tracked.tsv" || exit 6' in body,
         "the fix-up modes ship fixup-list-16.tsv as the list (pinned FIX_SHA), the others delete-list.tsv; NROWS and the ASK row check "
         "read the same file; the tracked list ships in every mode: %s" % lf_)
    e8 = [pos(cc, s) for s in ("first=$(awk -F'\\t' 'NR > 1 && ($3 == \"INCOMPLETE\" || $3 == \"REFUSED\" || ($3 == \"NOT-STARTED\" && index($4, \"STOP-ON-FIRST:\") == 1)) { c++ } END { print c + 0 }' \"$OUTDIR/delete-receipt.tsv\" 2>/dev/null)",
                               'if [ "${first:-0}" != 0 ] || /usr/bin/grep -q \'"stop_kind": "first"\' "$OUTDIR/deleter.json" 2>/dev/null; then',
                               'echo "PSDEL STOP-ON-FIRST', "exit 8", 'if [ -n "$stop" ]; then echo "PSDEL STOPPED', 'if [ "$ok" = 1 ]; then echo "PSDEL OK')]
    gate("EXIT-8", all(x >= 0 for x in e8) and e8 == sorted(e8) and cc.count("exit 8") == 1
         and pos(cc, "for f in delete-receipt.tsv deleter.json; do [ -s") < e8[0],
         "after the fetch: an INCOMPLETE row, ANY REFUSED row (pre-pass refusals too), a STOP-ON-FIRST NOT-STARTED row, or stop_kind "
         "first exits 8, before exit 7 and OK: %s" % e8)
    sq_ = [body.find(s) for s in ('[ "$sums" = "$WANT_SUMS" ] ||', 'echo "== showquota before"\nshowquota < /dev/null 2>&1\necho "== showquota before rc $?"\n',
                                  'nice -n 19 /usr/bin/python3 -I -B "$T/deleter.py"', 'echo "== deleter rc $?"\n',
                                  'echo "== showquota after"\nshowquota < /dev/null 2>&1\necho "== showquota after rc $?"\n', 'for f in deleter.stderr out/delete-receipt.tsv')]
    gate("SHOWQUOTA", all(x >= 0 for x in sq_) and sq_ == sorted(sq_) and len(re.findall(r"\bshowquota\b", sh_code(body))) == 6
         and len(re.findall(INV % "showquota", body, re.M)) == 2 and 'OUTDIR/showquota.txt' in cc,
         "showquota (read-only, stdin /dev/null, no arguments) once before and once after the deleter; both extracted to showquota.txt: %s" % sq_)

    say("== 5. build_delete_list.py (AST)")
    bt_ = ast.parse(bd)
    bm = U(fn(bt_, "main"))
    gate("BUILD-DURABLE", "for (name, tip) in [('origin/main', 'refs/remotes/origin/main')] + tags:" in U(fn(bt_, "durable"))
         and "['ls-remote', '--tags', 'origin', 'evidence/*']" in U(fn(bt_, "evidence_tags"))
         and "delete = [p for p in safe if p not in hold and dur[p] is not None]" in bm,
         "the delete set needs a HEAD that is an ancestor of origin/main or a pushed evidence/* tag")
    rmn = U(fn(bt_, "recent_mentions"))
    gate("BUILD-MENTIONS", "(mfiles, mhits) = recent_mentions(a.repo, [p for p in safe if p in hold or p in delete])" in bm
         and "die('%d delete root(s) named in a recently changed origin/main file with no allow row: %s' % (len(mbad), sorted(mbad)))" in bm
         and "if d in hold:" in bm and "elif d in allow:" in bm and "mbad.add(d)" in bm
         and "tok = re.compile(re.escape(ROOT) + '(?:/[A-Za-z0-9._@+-]+)+')" in rmn and "parts = m.group(0).rstrip('.').split('/')" in rmn
         and "if p in rset and p not in seen:" in rmn and "for extra in ([], ['-m', '--first-parent']):" in rmn
         and "& files)" in rmn
         and "(not f.startswith(EXCLUDE_DIR)) and (os.path.basename(f) != 'MANIFEST.tsv')" in rmn
         and U(ast.parse(bd).body[[i for i, n in enumerate(ast.parse(bd).body) if isinstance(n, ast.Assign) and U(n.targets[0]) == "MENTION_SINCE"][0]].value) == "'2026-12-01T00:00:00Z'",
         "a delete root named (then a non-path char) in an origin/main file changed since 2026-12-01 refuses unless held or allowed")
    lgt = ast.parse(lg)
    LA = assigns(lgt)
    gate("LOCAL-GATE-STATIC", U(LA.get("SINCE")) == "'2026-12-12T11:12:00Z'" and U(LA.get("SCOPE")) == "['docs', 'nd-unfolding']"
         and U(LA.get("PATTERN")) == repr(GATE_PATTERN) and U(LA.get("EXCLUDE_DIR")) == "'docs/orchestration/state/pscratch-listing-20261212/'"
         and "for extra in ([], ['-m', '--first-parent']):" in U(lgt) and "if rc not in (0, 1):" in U(lgt) and "if hits:" in U(lgt),
         "local gate: since the listing start, docs/ + nd-unfolding/, the ruled pattern, commit time AND first-parent arrival")
    al = open(P["local-gate-allow.tsv"], "rb").read().decode("utf-8").splitlines()
    arows = [l.split("\t") for l in al[1:]]
    gate("LOCAL-GATE-ALLOW", U(LA.get("ALLOW_SHA")) == "'%s'" % sha(P["local-gate-allow.tsv"])
         and U(LA.get("ALLOW_COLS")) == "['path', 'line', 'blob', 'line_sha256', 'text']" and al[:1] == ["path\tline\tblob\tline_sha256\ttext"]
         and len(arows) == N_GATE_ALLOW and all(len(c) == 5 and re.fullmatch(r"[0-9]+", c[1]) and re.fullmatch(r"[0-9a-f]{40}", c[2])
                                                 and re.fullmatch(r"[0-9a-f]{64}", c[3]) and not c[0].startswith(LG_EXCLUDE_DIR) for c in arows)
         and "if hashlib.sha256(raw).hexdigest() != ALLOW_SHA:" in U(lgt)
         and "if (path, num, blobs[path], hashlib.sha256(text.encode('utf-8')).hexdigest()) in allow:" in U(lgt)
         and "allow = load_allow()" in U(lgt),
         "local-gate-allow.tsv: %d reviewed rows (want %d), pinned as ALLOW_SHA; a hit passes only on path + line + blob + line sha"
         % (len(arows), N_GATE_ALLOW))
    gate("BUILD-PINNED", "die('%d delete root(s) meet a pinned input path with no allow row: %s' % (len(bad), sorted(bad)))" in bm
         and "if bad:\n        die('%d delete root(s) meet a pinned input path" in bm and "bad.add(d)" in bm
         and "if stale:\n        die(" in bm and "if f.endswith('/' + PIN_FILE)" in U(fn(bt_, "pinned_paths")),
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
LOG = {"scandir": [], "open": [], "os_open": [], "lstat": [], "run": [], "fchmod": []}
rs, ro, roo, rl, rr, rfc = os.scandir, builtins.open, os.open, os.lstat, subprocess.run, os.fchmod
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
def fch(fd, mode):
    LOG["fchmod"].append([os.readlink("/dev/fd/%d" % fd) if os.path.exists("/proc") else fd, mode]); return rfc(fd, mode)
os.scandir, builtins.open, os.open, os.lstat, subprocess.run, os.fchmod = sd, op, oop, ls, run, fch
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
                "a/headmoved", "a/wtmain", "a/lent4"):
        clone(rel)
    os.makedirs(os.path.join(R, "a/clean1/__pycache__")); open(os.path.join(R, "a/clean1/__pycache__/m.pyc"), "w").write("c")
    os.makedirs(os.path.join(R, "b"))
    sh(G + ["clone", "-q", "--shared", os.path.join(R, "a/lender"), os.path.join(R, "b/keeper")])   # alternates -> a/lender
    open(os.path.join(R, "a/borrower2/.git/objects/info/http-alternates"), "w").write("file://%s/.git/objects\n" % os.path.join(Rr, "a/lender2"))
    open(os.path.join(R, "a/skipborrow/.git/objects/info/http-alternates"), "w").write("%s/.git/objects\n" % os.path.join(Rr, "a/lender3"))
    sh(G + ["-C", os.path.join(R, "a/wtmain"), "worktree", "add", "-q", os.path.join(R, "b/wt")])
    # post-listing top-level dirs (not in the listing): a real --shared borrower of a/lent4, a lookalike alternates, a link
    sh(G + ["clone", "-q", "--shared", os.path.join(R, "a/lent4"), os.path.join(R, "newtop")])
    os.makedirs(os.path.join(R, "newtop2/.git/objects/info"))
    open(os.path.join(R, "newtop2/.git/objects/info/alternates"), "w").write("%s/.git/objects\n" % os.path.join(R, "a/clean1x"))
    os.symlink(os.path.join(base, "elsewhere"), os.path.join(R, "toplink"))
    prot_dir = os.path.join(R, "p/protdir"); os.makedirs(prot_dir); open(os.path.join(prot_dir, "x.root"), "w").write("p")
    order = ["a/clean1", "a/clean2", "a/clean3", "a/lender", "a/lender2", "a/borrower2", "a/lender3", "a/skipborrow",
             "a/headmoved", "a/wtmain", "a/lent4"]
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
            "a/headmoved": ("SKIPPED", "HEAD"), "a/wtmain": ("REFUSED", "gitdir target of surviving root"),
            "a/lent4": ("REFUSED", "alternates target of surviving root %s" % os.path.join(R, "newtop"))}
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
        tp = os.path.join(run_dir, "t.tsv")
        open(lp, "w").write(lst); open(rp, "w").write(rts); open(tp, "w").write("n\trel\n1\ta.py\n")
        open(pp, "w").write("\n".join([prot_dir] + ["/elsewhere/pad%02d" % i for i in range(35)]) + "\n")
        ls_, rs_, ts_ = sha(lp), sha(rp), sha(tp)
        src0 = open(os.path.join(pkg, "deleter.py")).read()
        A = assigns(ast.parse(src0))
        pairs = [('ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = %r\n' % R), ('HOME_PREFIX = "/global/homes/j/josephrb/"\n', 'HOME_PREFIX = %r\n' % (H + "/")),
                 ('ROOT_REAL = "/pscratch/sd/j/josephrb"   #', 'ROOT_REAL = %r   #' % os.path.realpath(R)),
                 ('LIST_SHA = %s\n' % U(A.get("LIST_SHA")).replace("'", '"'), 'LIST_SHA = %r\n' % ls_),
                 ('ROOTS_SHA = %s\n' % U(A.get("ROOTS_SHA")).replace("'", '"'), 'ROOTS_SHA = %r\n' % rs_),
                 ('TRACKED_SHA = %s\n' % U(A.get("TRACKED_SHA")).replace("'", '"'), 'TRACKED_SHA = %r\n' % ts_),
                 ("N_LIST = %d\n" % N_LIST, "N_LIST = 11\n"), ("N_ROOTS = %d\n" % N_ROOTS, "N_ROOTS = 13\n"),
                 ('NOATIME = getattr(os, "O_NOATIME", None)\n', "NOATIME = 0\n")]
        src, miss = rewrite(src0, pairs)
        if not g("PROBE-REWRITE", src is not None, "ROOT, HOME_PREFIX, ROOT_REAL, LIST_SHA, ROOTS_SHA, TRACKED_SHA, N_LIST, N_ROOTS, NOATIME each rewritten "
                 "exactly once (missing: %r)" % (miss,)):
            return
        code = os.path.join(td, "code"); os.makedirs(code)
        open(os.path.join(code, "deleter.py"), "w").write(src)
        open(os.path.join(td, "harness.py"), "w").write(HARNESS)

        def harness(args, late=False, code_dir=code, answers="GO\n" * 40):
            env = {"PATH": "/usr/bin:/bin", "HARNESS_LATE": "1" if late else "0"}
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(td, "harness.py"), code_dir, json.dumps(args)],
                               input=answers, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=600, env=env)
            hl = [l for l in r.stdout.splitlines() if l.startswith("HARNESS ")]
            return r, (json.loads(hl[-1][8:]) if hl else None)

        def args(out, mode, lpath=lp, root=R, rd=run_dir):
            return ["--root", root, "--list", lpath, "--list-sha", ls_, "--roots", rp, "--roots-sha", rs_, "--tracked", tp, "--tracked-sha", ts_,
                    "--prot", pp, "--run-dir", rd, "--out", out, "--cap-s", "300", "--mode", mode]

        def verdicts(out):
            """(path -> verdict) and the raw rows. The dict keeps only a path's LAST row, so every verdict gate must
            also check len(rows) == len(dict): a duplicated row must not hide behind a later one."""
            f = os.path.join(out, "delete-receipt.tsv")
            rows = [l.split("\t") for l in open(f).read().splitlines()[1:]] if os.path.isfile(f) else []
            return dict((os.path.relpath(r[1], R), (r[2], r[3], r[6])) for r in rows), rows
        NOLOG = {"scandir": [], "open": [], "os_open": [], "lstat": [], "run": [], "fchmod": []}
        tdr = os.path.realpath(td)
        RR, RD = (td + os.path.realpath(x)[len(tdr):] for x in (R, run_dir))   # as os.walk(td) spells them
        skip = lambda p: p == RD or p.startswith(RD + "/")
        before = snapshot(td)
        # ---- dry
        r, h = harness(args(os.path.join(run_dir, "dry"), "dry"))
        g("PROBE-DRY-RUN", r.returncode == 0 and h is not None and h["rc"] == 0, "rc %s %s" % (r.returncode, (r.stderr or r.stdout)[-400:]))
        got, rows = verdicts(os.path.join(run_dir, "dry"))
        wd = dict((k, ("DRY-OK" if v == "DELETED" else v, s)) for k, (v, s) in want.items())
        bad = dict((k, got.get(k)) for k, (v, s) in wd.items() if not got.get(k) or got[k][0] != v or s not in got[k][1])
        g("PROBE-DRY-VERDICTS", not bad and len(got) == len(want) and len(rows) == len(want),
          "dry verdicts as designed (DRY-OK for the deletable), one receipt row per root (%d rows); wrong: %s" % (len(rows), bad))
        lg = h["log"] if h else NOLOG
        rm_dry = [x for x in lg["run"] if x["argv"][:1] == ["/bin/rm"]]
        after = snapshot(td)
        changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p) and not skip(p))
        g("PROBE-DRY-NOTHING-REMOVED", not rm_dry and not changed, "dry mode: no rm call, every path outside the run dir unchanged: %s" % changed[:4])
        touched = [p for k in ("scandir", "lstat") for p in lg[k]] + [p for p, _ in lg["open"]] + [p for p, _ in lg["os_open"]]
        g("PROBE-NO-PROTECTED", not [p for p in touched if p == prot_dir or p.startswith(prot_dir + "/")], "nothing under the protected dir touched")
        g("PROBE-NO-FOLLOW", not [p for p in touched if p == el or p.startswith(el + "/")], "nothing behind the symlinked root")
        sds = [p for p in lg["scandir"] if p != R]
        dels = [os.path.join(R, k) for k, (v, _) in wd.items() if v == "DRY-OK"] + [os.path.join(R, k) for k, (v, s) in wd.items() if s in ("newest mtime",)]
        g("PROBE-SCANDIR", sds and all(any(p == d or p.startswith(d + "/") for d in dels) for p in sds) and lg["scandir"].count(R) == 1,
          "ONE scandir of the user dir itself; %d more, all inside roots that reached the newest-mtime walk" % len(sds))
        djp = os.path.join(run_dir, "dry", "deleter.json")
        dj = json.load(open(djp)) if os.path.isfile(djp) else {"top_dirs": None, "top_links": None, "meta": {"asks": -1, "stopped": "no deleter.json"}}
        g("PROBE-TOP-DIRS", dj["top_dirs"] == [os.path.join(R, x) for x in ("a", "b", "newtop", "newtop2", "p")]
          and dj["top_links"] == [os.path.join(R, "toplink")] and got.get("a/lent4", ("",))[0] == "REFUSED"
          and got.get("a/clean1", ("",))[0] == "DRY-OK",
          "post-listing top-level dirs scanned (a --shared borrower refuses its lender; a lookalike alternates refuses nothing; "
          "a link is listed, not followed): %s %s" % (dj["top_dirs"], dj["top_links"]))
        asks = [l for l in r.stdout.splitlines() if l.startswith("ASK ")]
        reached = [k for k, (v, _, _) in got.items() if v in ("DRY-OK", "SKIPPED")]
        g("PROBE-ASK-EACH", len(asks) == len(reached) == dj["meta"]["asks"] and dj["meta"]["stopped"] is None
          and sorted(l.split(" ", 2)[2] for l in asks) == sorted(os.path.join(R, k) for k in reached),
          "one ASK per root that reached its re-check, none for a refused root: %d asks, %d reached" % (len(asks), len(reached)))
        # ---- EXCLUSIVE stop mid-run: GO, GO, then STOP before the third root
        r, h = harness(args(os.path.join(run_dir, "stop"), "dry"), answers="GO\nGO\nSTOP\n")
        sv, srows = verdicts(os.path.join(run_dir, "stop")) if h and h["rc"] == 0 else ({}, [])
        sasks = [l for l in r.stdout.splitlines() if l.startswith("ASK ")]
        sgits = set(x["argv"][2] for x in (h["log"]["run"] if h else []) if x["argv"][:1] == ["/usr/bin/git"])
        g("PROBE-EXCLUSIVE-STOP", h is not None and h["rc"] == 0 and len(sasks) == 3 and sv.get("a/clean1", ("",))[0] == "DRY-OK"
          and sv.get("a/clean2", ("",))[0] == "SKIPPED" and len(sv) == len(want) == len(srows)
          and all(v[0] == "NOT-STARTED" and "EXCLUSIVE" in v[1] for k, v in sv.items() if k not in ("a/clean1", "a/clean2"))
          and sgits == set([os.path.join(R, "a/clean1"), os.path.join(R, "a/clean2")]),
          "a STOP after root 2 stops the run before root 3: %d asks; others %s; git on %d roots"
          % (len(sasks), sorted(set(v[0] for k, v in sv.items() if k not in ("a/clean1", "a/clean2"))), len(sgits)))
        before = snapshot(td)
        r, h = harness(args(os.path.join(run_dir, "eof"), "delete"), answers="")
        ev = verdicts(os.path.join(run_dir, "eof"))[0] if h and h["rc"] == 0 else {}
        after = snapshot(td)
        g("PROBE-EXCLUSIVE-EOF", h is not None and h["rc"] == 0 and ev and all(v[0] in ("NOT-STARTED", "REFUSED") for v in ev.values())
          and not [x for x in h["log"]["run"]] and not [p for p in set(before) | set(after) if before.get(p) != after.get(p) and not skip(p)],
          "delete mode with no answer (EOF): no root started, no git, no rm, nothing changed")
        gits = [x for x in lg["run"] if x["argv"][:1] == ["/usr/bin/git"]]
        g("PROBE-GIT-CALLS", gits and all(x["env"] == dict(GIT_ENV, HOME=run_dir) and x["argv"][1] == "-C" and x["argv"][7:] in GIT_SUBS for x in gits),
          "%d git calls: scratch env, -C a root, only rev-parse/status" % len(gits))
        g("PROBE-BASIS", got.get("a/clean1", ("", "", ""))[2] == "basis-1", "the allow basis is written next to its root in the receipt")
        # ---- delete
        before = snapshot(td)
        r, h = harness(args(os.path.join(run_dir, "del"), "delete"))
        g("PROBE-DEL-RUN", r.returncode == 0 and h is not None and h["rc"] == 0, "rc %s %s" % (r.returncode, (r.stderr or r.stdout)[-400:]))
        got, rows = verdicts(os.path.join(run_dir, "del"))
        bad = dict((k, got.get(k)) for k, (v, s) in want.items() if not got.get(k) or got[k][0] != v or s not in got[k][1])
        g("PROBE-DEL-VERDICTS", not bad and len(got) == len(want) and len(rows) == len(want),
          "delete verdicts as designed, one receipt row per root (%d rows); wrong: %s" % (len(rows), bad))
        gone = [os.path.join(R, k) for k, (v, _) in want.items() if v == "DELETED"]
        rgone = [os.path.join(RR, k) for k, (v, _) in want.items() if v == "DELETED"]
        parents = set(os.path.dirname(d) for d in rgone)
        rmc = [x["argv"] for x in (h["log"] if h else NOLOG)["run"] if x["argv"][:1] == ["/bin/rm"]]
        g("PROBE-RM-ARGV", sorted(rmc) == sorted(["/bin/rm", "-rf", "--", d] for d in gone), "rm -rf -- <exact root>, once per DELETED root: %s" % rmc[:2])
        names_ = [os.path.relpath(r[1], R) for r in rows]
        g("PROBE-ORDER", "a/borrower2" in names_ and "a/lender2" in names_ and names_.index("a/borrower2") < names_.index("a/lender2"),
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
        src2, _ = rewrite(src, [("ROOTS_SHA = %r\n" % rs_, "ROOTS_SHA = %r\n" % sha(rp2)), ("N_ROOTS = 13\n", "N_ROOTS = 14\n")])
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


def force_rmtree(td):
    """rmtree that first gives u+w back to the probe's own read-only dirs (never through a link)."""
    for dp, dn, fns in os.walk(td):
        for x in dn:
            p = os.path.join(dp, x)
            if not os.path.islink(p):
                try:
                    os.chmod(p, 0o755)
                except OSError:
                    pass
    shutil.rmtree(td, ignore_errors=True)


def fixup_probe(pkg, home_link, root_link, sfx):
    say("== 6f%s. fix-up + STOP-ON-FIRST probe (fake partial tree: read-only dirs, a tracked link to a read-only dir outside the "
        "root; home %s, user dir %s)" % (sfx, "a SYMLINK" if home_link else "a plain dir", "a SYMLINK" if root_link else "a plain dir"))

    def g(name, ok, detail=""):
        return gate(name + sfx, ok, detail)
    td = tempfile.mkdtemp(prefix="pdlfix.")
    try:
        R = os.path.join(td, "pscratch/sd/j/josephrb"); H = os.path.join(td, "global/homes/j/josephrb")
        for p, link, real in ((R, root_link, os.path.join(td, "lustre/real-user")), (H, home_link, os.path.join(td, "homereal/u"))):
            if link:
                os.makedirs(real); os.makedirs(os.path.dirname(p), exist_ok=True); os.symlink(real, p)
            else:
                os.makedirs(p)
        G = ["/usr/bin/git"]
        outside = os.path.join(td, "outside"); os.makedirs(outside)
        open(os.path.join(outside, "keep.txt"), "w").write("k"); os.chmod(outside, 0o555)
        origin = os.path.join(td, "origin.git"); sh(G + ["init", "-q", "--bare", "-b", "main", origin])
        seed = os.path.join(td, "seed"); sh(G + ["clone", "-q", origin, seed])
        open(os.path.join(seed, "a.py"), "w").write("a = 1\n"); os.makedirs(os.path.join(seed, "sub"))
        open(os.path.join(seed, "sub/s.py"), "w").write("s = 1\n")
        sh(G + ["add", "."], seed); sh(G + ["commit", "-q", "-m", "c0"], seed); c0 = sh(G + ["rev-parse", "HEAD"], seed)
        os.makedirs(os.path.join(seed, "lib/deep")); open(os.path.join(seed, "lib/x.py"), "w").write("x = 1\n")
        open(os.path.join(seed, "lib/deep/y.py"), "w").write("y = 1\n"); os.symlink(outside, os.path.join(seed, "lnk"))
        sh(G + ["add", "."], seed); sh(G + ["commit", "-q", "-m", "c1"], seed); c1 = sh(G + ["rev-parse", "HEAD"], seed)
        sh(G + ["push", "-q", "origin", "HEAD:main"], seed)
        names = ["ok1", "ok2", "extra", "wrong", "newer", "rosub", "clean"]
        F = dict((n, os.path.join(R, "f", n)) for n in names)
        for n in names:
            sh(G + ["clone", "-q", origin, F[n]])

        def partial(n, extra_file=False):   # what the 16:04Z run left: tracked files gone except under the A-2(g) read-only dirs
            r = F[n]
            os.remove(os.path.join(r, "a.py")); shutil.rmtree(os.path.join(r, "sub")); os.remove(os.path.join(r, ".git/index"))
            os.makedirs(os.path.join(r, "lib/__pycache__")); open(os.path.join(r, "lib/__pycache__/x.cpython-36.pyc"), "w").write("c")
            if extra_file:
                open(os.path.join(r, "lib/notes.txt"), "w").write("n")
            os.chmod(os.path.join(r, "lib/deep"), 0o555); os.chmod(os.path.join(r, "lib"), 0o555)
        for n in ("ok1", "ok2", "wrong", "newer"):
            partial(n)
        partial("extra", True)
        os.makedirs(os.path.join(F["rosub"], "keep")); open(os.path.join(F["rosub"], "keep/k.txt"), "w").write("k")
        os.chmod(os.path.join(F["rosub"], "keep"), 0o555)
        base_rows = []
        for i, n in enumerate(("rosub", "clean"), 1):
            h, c, u, g_, rm_, nm = baseline(F[n])
            base_rows.append([str(i), "git-dir", F[n], h, "refs/heads/main", str(c), str(u), str(g_), rm_, nm, "10", "0.01", "origin/main", "-"])
        lst = "\t".join(LIST_COLS) + "\n" + "".join("\t".join(r) + "\n" for r in base_rows)
        cut = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        time.sleep(2.1)
        os.utime(os.path.join(F["newer"], "lib/x.py"))
        rts = "path\tgit\n" + "".join("%s\tdir\n" % F[n] for n in sorted(names))
        run_dir = os.path.join(H, "run"); os.mkdir(run_dir); os.chmod(run_dir, 0o700)
        rp, pp, lp = os.path.join(run_dir, "r.tsv"), os.path.join(run_dir, "prot.txt"), os.path.join(run_dir, "l.tsv")
        open(rp, "w").write(rts); open(lp, "w").write(lst)
        open(pp, "w").write("\n".join(["/elsewhere/pad%02d" % i for i in range(36)]) + "\n")
        rs_, ls_ = sha(rp), sha(lp)
        commit_of = dict((n, c1) for n in names); commit_of["wrong"] = c0

        def inputs(tag, ns):
            rows = [[str(i), "fixup", F[n], commit_of[n], "10", "-", str(40 + i), cut] for i, n in enumerate(ns, 1)]
            fl = os.path.join(run_dir, "fix-%s.tsv" % tag); tl = os.path.join(run_dir, "trk-%s.tsv" % tag)
            open(fl, "w").write("\t".join(FIX_COLS) + "\n" + "".join("\t".join(r) + "\n" for r in rows))
            tr = []
            for i, n in enumerate(ns, 1):
                tr += [(i, x) for x in sh(G + ["ls-tree", "-r", "--name-only", commit_of[n]], seed).splitlines()]
            open(tl, "w").write("n\trel\n" + "".join("%d\t%s\n" % x for x in sorted(tr)))
            return fl, tl
        src0 = open(os.path.join(pkg, "deleter.py")).read()
        A = assigns(ast.parse(src0))
        q = lambda k: U(A.get(k)).replace("'", '"')
        base = [('ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = %r\n' % R), ('HOME_PREFIX = "/global/homes/j/josephrb/"\n', 'HOME_PREFIX = %r\n' % (H + "/")),
                ('ROOT_REAL = "/pscratch/sd/j/josephrb"   #', 'ROOT_REAL = %r   #' % os.path.realpath(R)),
                ('ROOTS_SHA = %s\n' % q("ROOTS_SHA"), 'ROOTS_SHA = %r\n' % rs_), ("N_ROOTS = %d\n" % N_ROOTS, "N_ROOTS = %d\n" % len(names)),
                ('NOATIME = getattr(os, "O_NOATIME", None)\n', "NOATIME = 0\n")]
        open(os.path.join(td, "harness.py"), "w").write(HARNESS)
        misses = []

        def code_for(tag, extra):
            src, miss = rewrite(src0, base + extra)
            if src is None:
                misses.append(miss)
                src = ""
            d = os.path.join(td, "code-" + tag); os.makedirs(d); open(os.path.join(d, "deleter.py"), "w").write(src)
            return d

        def fix_code(tag, fl, tl, n):
            return code_for(tag, [('FIX_SHA = %s\n' % q("FIX_SHA"), 'FIX_SHA = %r\n' % sha(fl)), ("N_FIX = %d\n" % N_FIX, "N_FIX = %d\n" % n),
                                  ('FIX_CUTOFF = %s' % q("FIX_CUTOFF"), 'FIX_CUTOFF = %r' % cut), ('TRACKED_SHA = %s\n' % q("TRACKED_SHA"), 'TRACKED_SHA = %r\n' % sha(tl))])

        def harness(args, code_dir, answers="GO\n" * 10):
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(td, "harness.py"), code_dir, json.dumps(args)],
                               input=answers, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=600,
                               env={"PATH": "/usr/bin:/bin", "HARNESS_LATE": "0"})
            hl = [l for l in r.stdout.splitlines() if l.startswith("HARNESS ")]
            return r, (json.loads(hl[-1][8:]) if hl else None)

        def args(out, mode, lpath, lsha, tpath, tsha):
            return ["--root", R, "--list", lpath, "--list-sha", lsha, "--roots", rp, "--roots-sha", rs_, "--tracked", tpath, "--tracked-sha", tsha,
                    "--prot", pp, "--run-dir", run_dir, "--out", out, "--cap-s", "300", "--mode", mode]

        def result(out, h):
            f = os.path.join(out, "delete-receipt.tsv"); jf = os.path.join(out, "deleter.json")
            rows = [l.split("\t") for l in open(f).read().splitlines()[1:]] if os.path.isfile(f) else []
            meta = json.load(open(jf))["meta"] if os.path.isfile(jf) else {}
            lg = h["log"] if h else {"run": [], "fchmod": [], "os_open": []}
            rms = [x["argv"] for x in lg["run"] if x["argv"][:1] == ["/bin/rm"]]
            return dict((os.path.basename(r[1]), (r[2], r[3])) for r in rows), rows, meta, rms, lg.get("fchmod", [])
        tdr = os.path.realpath(td)
        RD = td + os.path.realpath(run_dir)[len(tdr):]
        skip = lambda p: p == RD or p.startswith(RD + "/")
        changed = lambda b, a: sorted(p for p in set(b) | set(a) if b.get(p) != a.get(p) and not skip(p))
        stopped = lambda v: v[0] == "NOT-STARTED" and v[1].startswith("STOP-ON-FIRST: row 1 ")
        # ---- S1: delete mode, a read-only subdir: rm leaves root 1 INCOMPLETE and root 2 is never started
        cd1 = code_for("s1", [('LIST_SHA = %s\n' % q("LIST_SHA"), 'LIST_SHA = %r\n' % ls_), ("N_LIST = %d\n" % N_LIST, "N_LIST = 2\n"),
                              ('TRACKED_SHA = %s\n' % q("TRACKED_SHA"), 'TRACKED_SHA = %r\n' % rs_)])
        g("FIXPROBE-REWRITE", not misses, "every pin and constant rewritten exactly once in the probe copies (missing: %r)" % misses[:1])
        b0 = snapshot(td)
        r, h = harness(args(os.path.join(run_dir, "s1"), "delete", lp, ls_, rp, rs_), cd1)
        v, rows, meta, rms, fch = result(os.path.join(run_dir, "s1"), h)
        g("FIXPROBE-STOP-FIRST-DELETE", h is not None and h["rc"] == 0 and len(rows) == 2 == len(v)
          and v.get("rosub", ("",))[0] == "INCOMPLETE" and "the root is still there" in v["rosub"][1]
          and v["rosub"][1].endswith("non-writable dirs before rm: 1") and stopped(v.get("clean", ("", "")))
          and rms == [["/bin/rm", "-rf", "--", F["rosub"]]] and os.path.isdir(F["clean"]) and meta.get("stop_kind") == "first"
          and meta.get("asks") == 1 and meta.get("nonwritable_dirs_before_rm") == {F["rosub"]: 1}
          and not [p for p in changed(b0, snapshot(td)) if not p.startswith(os.path.join(td, os.path.relpath(os.path.realpath(F["rosub"]), tdr)))],
          "delete mode: root 1 with a read-only subdir is INCOMPLETE (1 non-writable dir counted), root 2 NOT-STARTED STOP-ON-FIRST, "
          "one rm, nothing else changed: %s rm %d" % (sorted((k, x[0]) for k, x in v.items()), len(rms)))
        # ---- S2: fixup-dry: identity passes, the read-only dirs are counted, nothing changes
        fl, tl = inputs("s2", ["ok1", "ok2"]); cd2 = fix_code("s2", fl, tl, 2)
        b0 = snapshot(td)
        r, h = harness(args(os.path.join(run_dir, "s2"), "fixup-dry", fl, sha(fl), tl, sha(tl)), cd2)
        v, rows, meta, rms, fch = result(os.path.join(run_dir, "s2"), h)
        g("FIXPROBE-DRY", h is not None and h["rc"] == 0 and len(rows) == 2 == len(v)
          and all(v.get(n, ("",))[0] == "FIXUP-DRY-OK" and v[n][1].startswith("non-writable dirs 2;") for n in ("ok1", "ok2"))
          and not rms and not fch and not changed(b0, snapshot(td)) and meta.get("fixup_nonwritable_dirs") == {F["ok1"]: 2, F["ok2"]: 2}
          and meta.get("asks") == 2 and meta.get("stopped") is None and meta.get("git_calls") == 0,
          "fixup-dry: both partial roots FIXUP-DRY-OK with 2 read-only dirs each (the tracked link and the allowlisted cache pass); no "
          "rm, no fchmod, no git, nothing changed: %s" % sorted((k, x[0]) for k, x in v.items()))
        # ---- S4/S5/S6: identity (an extra file; a wrong HEAD) and the cutoff stop the run at root 1, before any change
        for gname, first, word in (("FIXPROBE-IDENTITY-EXTRA", "extra", "first: lib/notes.txt"), ("FIXPROBE-WRONG-HEAD", "wrong", "identity:"),
                                   ("FIXPROBE-NEWER", "newer", "newer than the delete run's start")):
            tag = first
            fl, tl = inputs(tag, [first, "ok2"]); cdx = fix_code(tag, fl, tl, 2)
            b0 = snapshot(td)
            r, h = harness(args(os.path.join(run_dir, tag), "fixup", fl, sha(fl), tl, sha(tl)), cdx)
            v, rows, meta, rms, fch = result(os.path.join(run_dir, tag), h)
            want_v = "SKIPPED" if first == "newer" else "REFUSED"
            g(gname, h is not None and h["rc"] == 0 and len(rows) == 2 == len(v) and v.get(first, ("",))[0] == want_v and word in v[first][1]
              and stopped(v.get("ok2", ("", ""))) and not rms and not fch and not changed(b0, snapshot(td)) and meta.get("stop_kind") == "first",
              "fixup: root 1 (%s) %s, root 2 NOT-STARTED STOP-ON-FIRST; no rm, no fchmod, nothing changed: %s"
              % (first, want_v, sorted((k, x[0], x[1][:90]) for k, x in v.items())))
        # ---- S7: pins: a fix-up mode never takes the delete list; a tracked list off its pin is refused
        fl, tl = inputs("s7", ["ok1", "ok2"]); cd7 = fix_code("s7", fl, tl, 2)
        r1, h1 = harness(args(os.path.join(run_dir, "s7a"), "fixup", lp, ls_, tl, sha(tl)), cd7)
        tl2 = os.path.join(run_dir, "trk-s7b.tsv"); open(tl2, "w").write(open(tl).read() + "1\tplanted.py\n")
        r2, h2 = harness(args(os.path.join(run_dir, "s7b"), "fixup", fl, sha(fl), tl2, sha(tl2)), cd7)
        g("FIXPROBE-PINS", h1 is not None and h1["rc"] == 3 and "list sha256" in r1.stdout and h2 is not None and h2["rc"] == 3
          and "tracked list sha256" in r2.stdout and not h1["log"]["run"] and not h2["log"]["run"]
          and not os.path.exists(os.path.join(run_dir, "s7a")) and not os.path.exists(os.path.join(run_dir, "s7b")),
          "fixup with the delete list, and with a tracked list off its pin: both refused before anything: %r %r"
          % (r1.stdout.splitlines()[:1], r2.stdout.splitlines()[:1]))
        # ---- S3: fixup: u+w on exactly the walked read-only dirs (fchmod on the fd), then rm; the link target outside stays
        fl, tl = inputs("s3", ["ok1", "ok2"]); cd3 = fix_code("s3", fl, tl, 2)
        b0 = snapshot(td)
        r, h = harness(args(os.path.join(run_dir, "s3"), "fixup", fl, sha(fl), tl, sha(tl)), cd3)
        v, rows, meta, rms, fch = result(os.path.join(run_dir, "s3"), h)
        a0 = snapshot(td)
        gone = [os.path.join(td, os.path.relpath(os.path.realpath(F[n]), tdr)) for n in ("ok1", "ok2")]
        lost = [p for p in changed(b0, a0) if not any(p == d or p.startswith(d + "/") for d in gone) and p not in [os.path.dirname(d) for d in gone]]
        g("FIXPROBE-FIXUP", h is not None and h["rc"] == 0 and len(rows) == 2 == len(v)
          and all(v.get(n, ("",))[0] == "DELETED" and v[n][1].startswith("rm rc 0; non-writable dirs 2;") for n in ("ok1", "ok2"))
          and sorted(rms) == sorted(["/bin/rm", "-rf", "--", F[n]] for n in ("ok1", "ok2")) and not os.path.lexists(F["ok1"])
          and not os.path.lexists(F["ok2"]) and len(fch) == 4 and all((m & 0o7777) == 0o755 for _, m in fch)
          and stat.S_IMODE(os.lstat(outside).st_mode) == 0o555 and os.path.isfile(os.path.join(outside, "keep.txt")) and not lost
          and meta.get("fixup_nonwritable_dirs") == {F["ok1"]: 2, F["ok2"]: 2} and meta.get("stopped") is None,
          "fixup: 4 fchmod (0555 -> 0755, u+w only), both roots DELETED, the read-only dir behind the tracked link untouched, nothing else "
          "changed: %s fchmod %s lost %s" % (sorted((k, x[0]) for k, x in v.items()), [m for _, m in fch], lost[:3]))
    finally:
        force_rmtree(td)


def fixup_inputs(P, repo):
    say("== 10. fix-up inputs re-derived (the committed delete receipt, the delete list, the laptop clone's git ls-tree)")
    rec = [l.split("\t") for l in open(P["receipt"]).read().splitlines()]
    inc = [r for r in rec[1:] if len(r) == 7 and r[2] == "INCOMPLETE"]
    start = json.load(open(P["deljson"]))["meta"]["start_utc"]
    r2 = subprocess.run(["/usr/bin/git", "-C", repo, "show", "%s:%s" % (R2_LIST_COMMIT, R2_LIST_PATH)], stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, timeout=60)
    r2b = r2.stdout if r2.returncode == 0 else b""
    gate("FIXUP-R2-LIST", hashlib.sha256(r2b).hexdigest() == R2_LIST_SHA,
         "the round-2 delete list from %s (git show rc %d) has sha %s (want %s)"
         % (R2_LIST_COMMIT[:12], r2.returncode, hashlib.sha256(r2b).hexdigest()[:12], R2_LIST_SHA[:12]))
    lst = dict((r["path"], r) for r in (dict(zip(LIST_COLS, l.split("\t"))) for l in r2b.decode().splitlines()[1:]))
    fl = open(P["fixup-list-16.tsv"]).read().splitlines()
    try:
        want = ["\t".join(FIX_COLS)] + ["\t".join([str(i), "fixup", r[1], lst[r[1]]["head"], lst[r[1]]["inodes"], lst[r[1]]["basis"], r[0], start])
                                        for i, r in enumerate(inc, 1)]
    except KeyError as e:
        want = ["receipt path %s not in the delete list" % e]
    gate("FIXUP-INPUTS", rec[:1] == [["n", "path", "verdict", "reason", "inodes", "utc", "basis"]] and len(inc) == N_FIX
         and all(r[1] in lst and lst[r[1]]["n"] == r[0] and "the root is still there" in r[3] for r in inc) and fl == want,
         "fixup-list-16.tsv = the %d INCOMPLETE rows of the committed receipt, in order, with the delete list's HEAD, inodes and basis, "
         "the receipt row number, and the run's start %s as the cutoff; mismatched rows: %s"
         % (len(inc), start, [i for i, (a, b) in enumerate(zip(fl, want)) if a != b][:4] + ([] if len(fl) == len(want) else ["len %d vs %d" % (len(fl), len(want))])))
    A = assigns(ast.parse(open(P["deleter.py"]).read()))
    gate("FIXUP-CUTOFF", U(A.get("FIX_CUTOFF")) == repr(start) and U(A.get("N_FIX")) == str(len(inc)),
         "the deleter's FIX_CUTOFF %s = the delete run's start %s; N_FIX %s = %d" % (U(A.get("FIX_CUTOFF")), start, U(A.get("N_FIX")), len(inc)))
    rows, errs = [], []
    for i, l in enumerate(fl[1:], 1):
        h = l.split("\t")[3]
        r = subprocess.run(["/usr/bin/git", "-C", repo, "ls-tree", "-r", "--name-only", "-z", h], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env=dict(GIT_ENV, HOME="/nonexistent"))
        names = [x.decode("utf-8") for x in r.stdout.split(b"\0") if x]
        if r.returncode or not names:
            errs.append("%s rc %d" % (h[:12], r.returncode))
        rows += [(i, x) for x in names]
    want_t = "n\trel\n" + "".join("%d\t%s\n" % x for x in sorted(rows))
    got_t = open(P["fixup-tracked.tsv"]).read()
    gate("FIXUP-TRACKED", not errs and got_t == want_t,
         "fixup-tracked.tsv = git ls-tree -r of each row's HEAD in the laptop clone, re-derived here: %d paths (file %d lines); errors %s"
         % (len(rows), got_t.count("\n") - 1, errs[:3]))


def builder_probe(pkg):
    say("== 7. list builder behaviour probe (local bare origin, an evidence tag, a pinned inputs file)")
    td = tempfile.mkdtemp(prefix="pdlbuild.")
    try:
        G = ["/usr/bin/git"]
        origin = os.path.join(td, "origin.git"); sh(G + ["init", "-q", "--bare", "-b", "main", origin])
        seed = os.path.join(td, "seed"); sh(G + ["clone", "-q", origin, seed])
        os.makedirs(os.path.join(seed, "docs/old"))
        open(os.path.join(seed, "docs/old/o.md"), "w").write("old note: %s/runQ/r and %s/runT/r\n" % (ROOT, ROOT))
        os.makedirs(os.path.join(seed, "docs/x"))      # the pinned file is OLD: only the pinned check can see runP
        open(os.path.join(seed, "docs/x/inputs-sha256.txt"), "w").write("ab  %s/runP/r/data/f.npz\nab  %sX/runQ/r/f\n" % (ROOT, ROOT))
        sh(G + ["add", "."], seed)
        old = dict(os.environ, GIT_AUTHOR_DATE="2026-11-20T00:00:00Z", GIT_COMMITTER_DATE="2026-11-20T00:00:00Z")
        subprocess.run(G + ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c0"], cwd=seed, env=old, check=True)
        open(os.path.join(seed, "a.py"), "w").write("1\n")
        os.makedirs(os.path.join(seed, "docs/y")); os.makedirs(os.path.join(seed, "docs/orchestration/state/pscratch-listing-20261212"))
        open(os.path.join(seed, "docs/y/notes.md"), "w").write("see %s/runT/r here; not %s/runT/rx\n" % (ROOT, ROOT))
        open(os.path.join(seed, "docs/MANIFEST.tsv"), "w").write("%s/runQ/r\n" % ROOT)
        open(os.path.join(seed, "docs/orchestration/state/pscratch-listing-20261212/l.txt"), "w").write("%s/runQ/r\n" % ROOT)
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
        names = {"runP/r": main, "runQ/r": heads["t"], "runR/r": heads["u"], "runS/r": main, "runT/r": main}
        rec = lambda p, h_: {"path": "%s/%s" % (ROOT, p), "verdict": "SAFE", "kind": "git-dir", "git_type": "dir", "head": h_, "branch": "(detached)",
                             "changed": 0, "untracked": 0, "ignored": 0, "root_mtime": "2026-01-01T00:00:00Z", "listing_inodes": "10", "listing_GiB": "0.01"}
        roots = [rec(p, h_) for p, h_ in sorted(names.items())]
        n_final = int(U(assigns(ast.parse(open(os.path.join(pkg, "build_delete_list.py")).read())).get("N_FINAL")))
        assert n_final > len(roots), "builder N_FINAL %d leaves no room for the probe roots" % n_final
        roots += [dict(rec("pad/%03d" % i, main), verdict="EXCLUDED") for i in range(n_final - len(roots))]
        fp = os.path.join(td, "final.json"); json.dump({"roots": roots}, open(fp, "w"))
        cl = [{"path": r["path"], "git": "dir", "status": "complete", "nested": [], "incl_inodes": 10, "own_inodes": 10,
               "incl_newest_mtime": "2026-01-02T00:00:00Z"} for r in roots]
        cl += [dict(cl[0], path="%s/zz/%03d" % (ROOT, i)) for i in range(573 - len(cl))]
        lp = os.path.join(td, "listing.json"); json.dump({"clone_roots": cl}, open(lp, "w"))
        hold = os.path.join(td, "hold.tsv")
        open(hold, "w").write("path\tverdict\treason\tsource\n%s/runS/r\tNEEDS-OWNER\tobjected\tlane x\n%s/runT/r\tNEEDS-OWNER\tnamed\tlane y\n" % (ROOT, ROOT))
        hold2 = os.path.join(td, "hold2.tsv"); open(hold2, "w").write("path\tverdict\treason\tsource\n%s/runS/r\tNEEDS-OWNER\tobjected\tlane x\n" % ROOT)
        allowT = os.path.join(td, "allowT.tsv")
        open(allowT, "w").write("path\tbasis\truling\n%s/runP/r\tre-derivable\tdirector\n%s/runT/r\ttext only\tdirector\n" % (ROOT, ROOT))
        allow = os.path.join(td, "allow.tsv"); open(allow, "w").write("path\tbasis\truling\n%s/runP/r\tre-derivable\tdirector\n" % ROOT)
        noallow = os.path.join(td, "noallow.tsv"); open(noallow, "w").write("path\tbasis\truling\n")
        stale = os.path.join(td, "stale.tsv"); open(stale, "w").write("path\tbasis\truling\n%s/runP/r\tb\tr\n%s/runQ/r\tb\tr\n" % (ROOT, ROOT))
        prot = os.path.join(pkg, "..", "dryrun-package", "prot.txt")

        def build(al, out, hd=hold):
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(pkg, "build_delete_list.py"), "--final", fp, "--listing", lp,
                                "--hold", hd, "--allow", al, "--prot", prot, "--repo", lap, "--out", out], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, universal_newlines=True, timeout=300,
                               env={"PATH": "/usr/bin:/bin", "HOME": td, "GIT_CONFIG_NOSYSTEM": "1"})
            return r
        r = build(allow, os.path.join(td, "ok"))
        lst = open(os.path.join(td, "ok", "delete-list.tsv")).read().splitlines() if r.returncode == 0 else []
        got = dict((l.split("\t")[2][len(ROOT) + 1:], l.split("\t")) for l in lst[1:])
        gate("BUILD-PROBE-SET", r.returncode == 0 and sorted(got) == ["runP/r", "runQ/r"] and len(lst) - 1 == len(got)
             and ("HELD     %s/runT/r <- docs/y/notes.md:1" % ROOT) in r.stdout and "REFUSE" not in r.stdout,
             "delete set = SAFE - held (runS, runT) - not durable (runR); a held root's mention prints HELD; mentions in an old commit, "
             "MANIFEST.tsv and the package dir do not count: %s rc %d %s" % (sorted(got), r.returncode, (r.stdout + r.stderr)[-300:]))
        gate("BUILD-PROBE-DURABLE", got.get("runQ/r", [""] * 14)[12] == "refs/tags/evidence/keep-1" and got.get("runP/r", [""] * 14)[12] == "origin/main"
             and "not durable (NEEDS-OWNER, HEAD only on a branch that may be deleted) 1" in (open(os.path.join(td, "ok", "build-summary.txt")).read() if r.returncode == 0 else ""),
             "a HEAD only in a pushed evidence/* tag is durable; one only on a branch is left out")
        gate("BUILD-PROBE-BASIS", got.get("runP/r", [""] * 14)[13] == "re-derivable" and "ALLOWED  %s/runP/r" % ROOT in r.stdout
             and (ROOT + "X") not in r.stdout.split("hits in SAFE roots:")[-1], "an allowed pinned hit is reported and its basis carried; a lookalike prefix is not a hit")
        r = build(allow, os.path.join(td, "mn"), hd=hold2)
        gate("BUILD-PROBE-MENTION", r.returncode == 2 and ("named in a recently changed origin/main file with no allow row: ['%s/runT/r']" % ROOT) in r.stdout
             and ("REFUSE   %s/runT/r <- docs/y/notes.md:1" % ROOT) in r.stdout and not os.path.exists(os.path.join(td, "mn")),
             "a delete root named in a recently changed file, not held and not allowed, refuses the build: %r" % r.stdout.splitlines()[-1:])
        r = build(allowT, os.path.join(td, "ma"), hd=hold2)
        lt = open(os.path.join(td, "ma", "delete-list.tsv")).read() if r.returncode == 0 else ""
        gate("BUILD-PROBE-MENTION-ALLOW", r.returncode == 0 and ("ALLOWED  %s/runT/r <- docs/y/notes.md:1" % ROOT) in r.stdout
             and ("%s/runT/r\t" % ROOT) in lt and "\ttext only\n" in lt, "an allow row lets a mentioned root in, with its basis")
        r = build(noallow, os.path.join(td, "na"))
        gate("BUILD-PROBE-PINNED", r.returncode == 2 and ("meet a pinned input path with no allow row: ['%s/runP/r']" % ROOT) in r.stdout
             and "named in a recently changed" not in r.stdout and not os.path.exists(os.path.join(td, "na")),
             "a pinned path in a delete root with no allow row refuses the build")
        r = build(stale, os.path.join(td, "st"))
        gate("BUILD-PROBE-STALE-ALLOW", r.returncode == 2 and "allow row(s)" in r.stdout and not os.path.exists(os.path.join(td, "st")),
             "an allow row no pin needs refuses the build")
    finally:
        shutil.rmtree(td, ignore_errors=True)


def mentions_real(P, repo):
    say("== 8b. builder recent-mentions check on the REAL run-3 final SAFE set and the laptop clone %s" % repo)
    src = open(P["build_delete_list.py"]).read()
    g_ = {"__name__": "build_probe"}
    exec(compile(src[:src.index("\ndef main():")], P["build_delete_list.py"], "exec"), g_)
    safe = sorted(r["path"] for r in json.load(open(P["final"]))["roots"] if r["verdict"] == "SAFE")
    files, hits = g_["recent_mentions"](repo, safe)
    hit = sorted(set(d for d, _ in hits))
    hold = [l.split("\t")[0] for l in open(P["hold-roots.tsv"]).read().splitlines()[1:]]
    allow = [l.split("\t")[0] for l in open(P["allow-pinned.tsv"]).read().splitlines()[1:]]
    listed = [l.split("\t")[2] for l in open(P["delete-list.tsv"]).read().splitlines()[1:]]
    gate("BUILD-MENTIONS-REAL", hit == [] and hold == [] and allow == [] and len(listed) == N_LIST and len(safe) == N_LIST,
         "%d changed files; SAFE roots named: %s; hold %d, allow %d rows (round 3 wants none named, none held, none allowed; "
         "a new mention since the build means rebuild or hold, never pass)"
         % (len(files), [h[len(ROOT) + 1:] for h in hit], len(hold), len(allow)))


def repo_main_live(rp):
    rm_ = subprocess.run(["/usr/bin/git", "-C", rp, "rev-parse", "--verify", "-q", "refs/remotes/origin/main"], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
    lr_ = subprocess.run(["/usr/bin/git", "-C", rp, "ls-remote", "origin", "refs/heads/main"], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
    clone_main = rm_.stdout.strip() if rm_.returncode == 0 else ""
    live = lr_.stdout.split("\t")[0].strip() if lr_.returncode == 0 and lr_.stdout.count("\n") == 1 else ""
    gp_ = subprocess.run(["/usr/bin/git", "-C", rp, "rev-parse", "--path-format=absolute", "--git-path", "FETCH_HEAD"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
    fh = gp_.stdout.strip() if gp_.returncode == 0 else ""
    fh_t = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(os.stat(fh).st_mtime)) if os.path.isfile(fh) else "-"
    say("repo %s: origin/main %s, FETCH_HEAD mtime %s, ls-remote main %s" % (rp, clone_main or "-", fh_t, live or "-"))
    gate("REPO-MAIN-LIVE", re.fullmatch(r"[0-9a-f]{40}", clone_main or "") is not None and clone_main == live,
         "--repo's origin/main %s = ls-remote origin refs/heads/main %s (fetch first; the mention and durable checks read it)"
         % ((clone_main or "-")[:12], (live or "-")[:12]))


def gate_repos(td):
    """Fixture repos for the local gate: (clean laptop clone, hit clone, merged-old-branch clone)."""
    G = ["/usr/bin/git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "init.defaultBranch=main"]
    out = []
    for case in ("clean", "hit", "merged"):
        origin = os.path.join(td, "g-%s.git" % case); sh(G + ["init", "-q", "--bare", origin])
        seed = os.path.join(td, "g-%s-seed" % case); sh(G + ["clone", "-q", origin, seed])
        def commit(files, msg, date=None):
            for f, s in files.items():
                os.makedirs(os.path.dirname(os.path.join(seed, f)), exist_ok=True); open(os.path.join(seed, f), "w").write(s)
            sh(G + ["add", "."], seed)
            env = dict(os.environ, **({"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else {}))
            subprocess.run(G + ["commit", "-q", "-m", msg], cwd=seed, env=env, check=True)
        commit({"docs/old.sh": "git clone --shared a b\n"}, "old", "2026-12-12T11:00:00Z")
        sh(G + ["branch", "-M", "main"], seed)
        commit({"nd-unfolding/tests/t.py": "git clone --shared x y\n", "docs/s/standin/st.sh": "git clone -s x y\n",
                "docs/orchestration/state/pscratch-listing-20261212/delete-package/z.sh": "cat .git/objects/info/alternates\n",
                "docs/e/mutants_e.py": "git clone --local x y\n", "docs/ok.md": "git clone x y  # plain\n", "other/o.sh": "git clone --shared x y\n"},
               "recent")
        if case == "hit":
            commit({"docs/run/go.sh": "echo a\ngit clone -q --reference /x src dst\n"}, "hit")
        if case == "merged":
            sh(G + ["checkout", "-q", "-b", "side"], seed)
            commit({"nd-unfolding/late.sh": "export GIT_ALTERNATE_OBJECT_DIRECTORIES=/x\n"}, "side", "2026-12-12T10:00:00Z")
            sh(G + ["checkout", "-q", "main"], seed); sh(G + ["merge", "-q", "--no-ff", "-m", "merge side", "side"], seed)
        sh(G + ["push", "-q", "origin", "main"], seed)
        lap = os.path.join(td, "g-%s-lap" % case); sh(G + ["clone", "-q", origin, lap]); out.append(lap)
    return out


def local_gate_real(pkg, repo):
    """Round 4 (DIR-RULING-PSCRATCH-DELETE-R4-1218): the 12-18 09:30Z connect was refused by the REAL local gate after this fence
    had passed on fixtures only. So run the package's local_gate.py exactly as the connect does, on --repo, at GO time."""
    say("== 8d. local gate on REAL input: the package's local_gate.py --repo %s, as the connect runs it" % repo)
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(pkg, "local_gate.py"), "--repo", repo], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=900)
    out = r.stdout.splitlines()
    for l in out:
        if l.startswith(("  HIT ", "  ALLOWED ", "local gate:", "LOCAL GATE")):
            say("   " + l[:240])
    gate("LOCAL-GATE-REAL", r.returncode == 0 and out[-1:] and out[-1].startswith("LOCAL GATE OK:") and not [l for l in out if l.startswith("  HIT ")],
         "the real local gate passes on --repo: rc %d, %d HIT, %d ALLOWED, last %r" % (r.returncode, len([l for l in out if l.startswith("  HIT ")]),
                                                                                  len([l for l in out if l.startswith("  ALLOWED ")]), out[-1:]))


def local_gate_probe(pkg):
    say("== 8c. local gate behaviour probe (fixture repos: clean, a recent hit, an old branch merged after the start)")
    td = tempfile.mkdtemp(prefix="pdlgate.")
    try:
        clean, hit, merged = gate_repos(td)
        def run(repo):
            return subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(pkg, "local_gate.py"), "--repo", repo], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, universal_newlines=True, timeout=120, env={"PATH": "/usr/bin:/bin", "HOME": td})
        r = run(clean)
        exc = [l for l in r.stdout.splitlines() if l.startswith("  EXCLUDED ")]
        gate("LOCAL-GATE-PROBE-CLEAN", r.returncode == 0 and r.stdout.splitlines()[-1:] == ["LOCAL GATE OK: 0 hits outside the excluded files and the reviewed rows"]
             and len(exc) == 4 and "docs/old.sh" not in r.stdout and "other/o.sh" not in r.stdout and "  HIT " not in r.stdout,
             "an old commit, tests, stand-ins, mutation runners, the package dir and paths outside docs/ + nd-unfolding/ do not refuse: rc %d, %d excluded"
             % (r.returncode, len(exc)))
        r = run(hit)
        gate("LOCAL-GATE-PROBE-HIT", r.returncode == 2 and "  HIT origin/main:docs/run/go.sh:2:git clone -q --reference /x src dst" in r.stdout
             and r.stdout.splitlines()[-1].startswith("LOCAL GATE REFUSED: 1 line(s)"), "a recent clone --reference refuses and names file:line: %r"
             % r.stdout.splitlines()[-1:])
        r = run(merged)
        gate("LOCAL-GATE-PROBE-MERGED", r.returncode == 2 and "  HIT origin/main:nd-unfolding/late.sh:1:" in r.stdout,
             "a branch commit older than the start, merged into main after it, is scanned: %r" % r.stdout.splitlines()[-1:])
        r = run(os.path.join(clean, "docs"))
        gate("LOCAL-GATE-PROBE-NOT-TOP", r.returncode == 3, "a --repo that is not the top of a checkout refuses (rc %d)" % r.returncode)
        # round 4: the reviewed-rows file, on a copy of the gate beside a fixture allow file (ALLOW_SHA re-pinned in the copy)
        blob = subprocess.run(["/usr/bin/git", "-C", hit, "rev-parse", "refs/remotes/origin/main:docs/run/go.sh"], stdout=subprocess.PIPE,
                              universal_newlines=True, check=True).stdout.strip()
        line = "git clone -q --reference /x src dst"
        lsha = hashlib.sha256(line.encode("utf-8")).hexdigest()
        def run_allow(rows, pin_ok=True):
            g = tempfile.mkdtemp(prefix="g.", dir=td)
            body = "path\tline\tblob\tline_sha256\ttext\n" + "".join("\t".join(r) + "\n" for r in rows)
            open(os.path.join(g, "local-gate-allow.tsv"), "w").write(body)
            src = open(os.path.join(pkg, "local_gate.py")).read()
            pin = hashlib.sha256(body.encode("utf-8")).hexdigest() if pin_ok else "0" * 64
            src = re.sub(r'^ALLOW_SHA = "[0-9a-f]{64}"$', 'ALLOW_SHA = "%s"' % pin, src, flags=re.M)
            open(os.path.join(g, "local_gate.py"), "w").write(src)
            return subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(g, "local_gate.py"), "--repo", hit], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, universal_newlines=True, timeout=120, env={"PATH": "/usr/bin:/bin", "HOME": td})
        r = run_allow([("docs/run/go.sh", "2", blob, lsha, line)])
        gate("LOCAL-GATE-PROBE-ALLOWED", r.returncode == 0 and "  ALLOWED origin/main:docs/run/go.sh:2:" + line in r.stdout and "  HIT " not in r.stdout,
             "a reviewed row (path, line, blob, line sha) lets exactly that hit pass: rc %d %r" % (r.returncode, r.stdout.splitlines()[-1:]))
        r = run_allow([("docs/run/go.sh", "2", "0" * 40, lsha, line)])
        gate("LOCAL-GATE-PROBE-ALLOW-STALE", r.returncode == 2 and "  HIT origin/main:docs/run/go.sh:2:" in r.stdout,
             "a row whose blob is not the file's blob at origin/main does not pass the hit: rc %d" % r.returncode)
        r = run_allow([("docs/run/go.sh", "1", blob, lsha, line)])
        gate("LOCAL-GATE-PROBE-ALLOW-LINE", r.returncode == 2 and "  HIT origin/main:docs/run/go.sh:2:" in r.stdout,
             "a row with another line number does not pass the hit: rc %d" % r.returncode)
        r = run_allow([("docs/run/go.sh", "2", blob, lsha, line)], pin_ok=False)
        gate("LOCAL-GATE-PROBE-ALLOW-SHA", r.returncode == 3 and "LOCAL GATE REFUSED:" in r.stdout,
             "an allow file that is not ALLOW_SHA refuses before any scan: rc %d" % r.returncode)
    finally:
        shutil.rmtree(td, ignore_errors=True)


def finalize_real(P, repo):
    say("== 8. finalize reverse pass + durable HEADs on the REAL run-3 record (finalized 12-17 by the pre-12-12 finalize, which had "
        "neither: so both run here), and the pass with one injected borrow")
    src = open(P["finalize"]).read()
    g_ = {"__name__": "fin_probe"}
    exec(compile(src[:src.index("\ndef main():")], P["finalize"], "exec"), g_)
    F = json.load(open(P["final"]))["roots"]
    safe0 = sum(1 for r in F if r["verdict"] == "SAFE")
    moved = g_["reverse_pass"](F)
    safe1 = sum(1 for r in F if r["verdict"] == "SAFE")
    excl = [r["path"] for r in F if r["verdict"] == "EXCLUDED"]
    gate("FIN-REVERSE-REAL", safe0 == N_SAFE3 and moved == [] and safe1 == N_SAFE3 and len(excl) == N_EXCL3 and len(F) == N_SAFE3 + N_EXCL3,
         "run-3 final (no reverse pass ran in its finalize): SAFE %d -> %d, EXCLUDED %d; moved %s (want none)" % (safe0, safe1, len(excl), moved))
    # injected: the first EXCLUDED (kept) root borrows from the first SAFE root; the pass must move exactly that root
    FI = json.load(open(P["final"]))["roots"]
    tgt = sorted(r["path"] for r in FI if r["verdict"] == "SAFE")[0]
    kb = [r for r in FI if r["verdict"] == "EXCLUDED"][0]
    kb["reasons"] = list(kb.get("reasons") or []) + [".git/objects/info/alternates points outside the root: %s/.git/objects" % tgt]
    mi = g_["reverse_pass"](FI)
    ti = [r for r in FI if r["path"] == tgt]
    gate("FIN-REVERSE-INJECT", mi == [tgt] and ti[0]["verdict"] == "NEEDS-OWNER"
         and ti[0]["reasons"] == ["alternates target of %s (kept)" % kb["path"]]
         and sum(1 for r in FI if r["verdict"] == "SAFE") == N_SAFE3 - 1,
         "one injected kept-root borrow from a SAFE root moves exactly that root: moved %s" % [m[len(ROOT) + 1:] for m in mi])
    FR = json.load(open(P["final"]))
    durs, dcache = {}, {}
    for r in FR["roots"]:
        if r["verdict"] == "SAFE":
            d = g_["durable"](repo, r["head"], [], dcache)    # finalize's own durable(): HEAD an ancestor of the clone's origin/main
            durs[d] = durs.get(d, 0) + 1
    gate("FIN-DURABLE-REAL", sum(durs.values()) == N_SAFE3 and durs.get("origin/main") == N_SAFE3 and None not in durs
         and "head_durable" not in json.dumps(FR),
         "run-3 final SAFE %d, each HEAD durable via the laptop clone's origin/main (re-derived here; the record has no head_durable): %s"
         % (N_SAFE3, sorted(durs.items(), key=str)))


REMOTE_WRAP = r'''#!/bin/bash
export PATH="%(shim)s:$PATH" HOME=/global/homes/j/josephrb PROBE_T="%(t)s" PROBE_CASE="%(case)s" PROBE_LOCK="%(lock)s"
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
            'o=""; l=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && o=$2; [ "$1" = --list ] && l=$2; shift; done\nmkdir "$o"\n'
            'for k in 1 2; do\n'
            '  row=$(awk -F"\\t" -v k=$k \'NR == k + 1 { print $1 " " $3 }\' "$l")\n'
            '  [ "$PROBE_CASE" = badask ] && row="$k /pscratch/sd/j/josephrb/not-a-delete-row"\n'
            '  echo "ASK $row"\n'
            '  IFS= read -r ans || ans=EOF\n'
            '  echo "$ans" >> "$PROBE_T/answers"\n'
            '  [ "$ans" = GO ] || break\n'
            '  [ "$PROBE_CASE" = midrun ] && [ $k = 1 ] && { printf "\\n"; cat "$PROBE_T/plant"; } >> "$PROBE_LOCK"\n'
            'done\n'
            'shasum -a 256 "$l" | cut -c1-64 > "$PROBE_T/list.sha"\n'
            'H="n\\tpath\\tverdict\\treason\\tinodes\\tutc\\tbasis\\n"\n'
            'if [ "$PROBE_CASE" = first ]; then printf "${H}1\\tp\\tINCOMPLETE\\trm rc 1\\t1\\tt\\t-\\n" > "$o/delete-receipt.tsv"; echo "{}" > "$o/deleter.json"\n'
            'elif [ "$PROBE_CASE" = firstjson ]; then printf "${H}1\\tp\\tSKIPPED\\tnewer\\t1\\tt\\t-\\n" > "$o/delete-receipt.tsv"\n'
            '  printf \'{\\n "meta": {\\n  "stop_kind": "first"\\n }\\n}\\n\' > "$o/deleter.json"\n'
            'elif [ "$PROBE_CASE" = allrefused ]; then printf "${H}1\\tp1\\tREFUSED\\tborrowed-by unknown for 1 listing root(s), first: x\\t1\\tt\\t-\\n'
            '2\\tp2\\tREFUSED\\tborrowed-by unknown for 1 listing root(s), first: x\\t1\\tt\\t-\\n" > "$o/delete-receipt.tsv"; echo "{}" > "$o/deleter.json"\n'
            'else for f in delete-receipt.tsv deleter.json; do echo "fake $f" > "$o/$f"; done; fi\necho done\n',
    "sha256sum": '#!/bin/bash\nshasum -a 256 "$@"\n',
    "showquota": '#!/bin/bash\necho "$*" >> "$PROBE_T/showquota.args"\necho "quota-probe ok"\n',
}


def connect_probe(pkg):
    say("== 9. connect behaviour probe (TEST mode, fake remote, the EXCLUSIVE lock gate at start and before each root, the local gate)")
    gtd = tempfile.mkdtemp(prefix="pdlcgate.")
    try:
        clean, hit, _ = gate_repos(gtd)
        connect_cases(pkg, clean, hit)
    finally:
        shutil.rmtree(gtd, ignore_errors=True)


def connect_cases(pkg, clean, hit):
    tok = "ACK-COV2D-PROBE-1"
    own = "token=%s\nlane=cov2d\nissued_utc=2026-12-12T00:00:00Z\nlaunch_by_utc=2026-12-12T01:00:00Z\n%s\nfence=%s\nfamilies=pscratch_delete\n" % (tok, RESERVE, "f" * 64)
    other = "token=ACK-COV2D-OTHER-2\nlane=ens-build\nissued_utc=2026-12-12T00:00:00Z\nlaunch_by_utc=2026-12-12T01:00:00Z\n%s\nfence=%s\nfamilies=-\n" % (RESERVE, "e" * 64)
    pend = other.replace("token=ACK-COV2D-OTHER-2", "token=PENDING-ACK-COV2D-OTHER-3-4242")
    cases = [("ok", own, "dry", 0, "PSDEL OK (dry)"), ("ok", own, "delete", 0, "PSDEL OK (delete)"),
             ("ok", own + "\n" + other, "delete", 2, "EXCLUSIVE"), ("ok", other + "\n" + own, "delete", 2, "EXCLUSIVE"),
             ("ok", own + "\n" + pend, "delete", 2, "EXCLUSIVE"), ("ok", own.replace("families=pscratch_delete", "families=-"), "delete", 2, "FAMILIES pscratch_delete"),
             ("ok", other, "delete", 2, "EXCLUSIVE"), ("ok", own, "remove", 2, "MODE"),
             ("live", own, "delete", 5, "PSDEL JOB GATE REFUSED"), ("sacctlive", own, "delete", 5, "PSDEL JOB GATE REFUSED"),
             ("badhost", own, "delete", 4, "PSDEL REMOTE HOST/HOME REFUSED"),
             ("midrun", own, "delete", 7, "PSDEL STOPPED (delete, EXCLUSIVE: EXCLUSIVE:"), ("badask", own, "delete", 7, "is not that row of the delete list"),
             ("gatehit", own, "delete", 2, "the local gate (rc 2) did not pass"),
             ("ok", own, "fixup-dry", 0, "PSDEL OK (fixup-dry)"), ("ok", own, "fixup", 0, "PSDEL OK (fixup)"),
             ("first", own, "delete", 8, "PSDEL STOP-ON-FIRST (delete; 1 INCOMPLETE/REFUSED/stopped row(s); outputs fetched: 1)"),
             ("firstjson", own, "fixup", 8, "PSDEL STOP-ON-FIRST (fixup; 0 INCOMPLETE/REFUSED/stopped row(s); outputs fetched: 1)"),
             ("allrefused", own, "delete", 8, "PSDEL STOP-ON-FIRST (delete; 2 INCOMPLETE/REFUSED/stopped row(s); outputs fetched: 1)")]
    pin = {"delete": sha(os.path.join(pkg, "delete-list.tsv")), "dry": sha(os.path.join(pkg, "delete-list.tsv")),
           "fixup": sha(os.path.join(pkg, "fixup-list-16.tsv")), "fixup-dry": sha(os.path.join(pkg, "fixup-list-16.tsv"))}
    SQ = ["== showquota before", "quota-probe ok", "== showquota before rc 0", "== showquota after", "quota-probe ok", "== showquota after rc 0"]
    answers = {"ok": "GO\nGO\n", "midrun": "GO\nSTOP\n", "badask": "STOP\n"}
    res = []
    for case, lock, mode, want_rc, want in cases:
        td = tempfile.mkdtemp(prefix="pdlconn.")
        try:
            shim = os.path.join(td, "shim"); os.makedirs(shim)
            for n, s in SHIMS.items():
                open(os.path.join(shim, n), "w").write(s); os.chmod(os.path.join(shim, n), 0o755)
            home = os.path.join(td, "home"); os.makedirs(os.path.join(home, ".cov2d"))
            lockp = os.path.join(home, ".cov2d", "window.lock")
            rw = os.path.join(td, "remote.sh"); open(rw, "w").write(REMOTE_WRAP % {"shim": shim, "t": td, "case": case, "lock": lockp})
            open(lockp, "w").write(lock)
            open(os.path.join(td, "plant"), "w").write(other)
            env = {"PATH": "/usr/bin:/bin", "COV2D_TEST": "1", "COV2D_TEST_HOME": home, "COV2D_TEST_REMOTE": rw, "COV2D_TEST_WALL": "60",
                   "COV2D_TEST_REPO": hit if case == "gatehit" else clean, "HOME": td}
            outd = os.path.join(td, "out")
            r = subprocess.run(["/bin/bash", os.path.join(pkg, "connect_pscratch_delete.sh"), tok, outd, mode], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, universal_newlines=True, env=env, timeout=120)
            rd = lambda f: open(os.path.join(td, f)).read() if os.path.exists(os.path.join(td, f)) else ""
            ran_py = rd("python.argv")
            rdir = rd("remote.dir").strip() or None
            ok = r.returncode == want_rc and want in r.stdout
            con = open(os.path.join(outd, "console.txt")).read() if os.path.exists(os.path.join(outd, "console.txt")) else ""
            if want_rc in (0, 7, 8):
                ok = ok and rd("answers") == answers.get(case, answers["ok"]) and not [x for x in os.listdir(outd) if x.startswith(".")]
            if want_rc in (0, 8):
                sqf = os.path.join(outd, "showquota.txt")
                ok = ok and rd("list.sha").strip() == pin[mode] and os.path.isfile(sqf) and open(sqf).read().splitlines() == SQ \
                    and rd("showquota.args") == "\n\n" and rdir and not os.path.exists(rdir)
            if case == "midrun":
                ok = ok and "LOCAL ASK 1 GO" in con and "LOCAL ASK 2 STOP" in con and "holds 2 blocks" in con
            if want_rc == 7:
                ok = ok and rdir and not os.path.exists(rdir) and all(os.path.exists(os.path.join(outd, f)) for f in ("delete-receipt.tsv", "deleter.json"))
            if case == "gatehit":
                ok = ok and "  HIT origin/main:docs/run/go.sh:2:" in r.stdout
            if want_rc == 0:
                fetched = all(os.path.exists(os.path.join(outd, f)) and open(os.path.join(outd, f)).read() == "fake %s\n" % f
                              for f in ("delete-receipt.tsv", "deleter.json"))
                ok = ok and fetched and ("--mode %s" % mode) in ran_py and "--cap-s 4200" in ran_py and rdir and not os.path.exists(rdir) \
                    and rd("squeue.args").strip() == "--all -h -u josephrb -o %i|%j|%T"
            elif want_rc == 2:
                ok = ok and not ran_py and not rd("squeue.args") and not os.path.exists(outd)
            elif want_rc in (4, 5):
                ok = ok and not ran_py and rdir is None
            res.append(ok)
            gate("CONNECT-%s-%s-%d" % (case.upper(), mode.upper(), len(res)), ok, "%s lock of %d block(s), mode %s: rc %d (want %d) answers %r %r"
                 % (case, lock.strip().count("\n\n") + 1, mode, r.returncode, want_rc, rd("answers"), r.stdout.strip().splitlines()[-1:]))
        finally:
            shutil.rmtree(td, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--trial", action="store_true")
    ap.add_argument("--plant", action="store_true")
    a = ap.parse_args()
    pkg = os.path.abspath(a.pkg)
    tree_dir = os.path.dirname(pkg)
    say("cov2d fence: pscratch cleanup DELETE package %s (%s)" % (pkg, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    say("sha256 %s fence_pscratch_delete.py" % sha(os.path.abspath(__file__)))
    for f in ("deleter.py", "connect_pscratch_delete.sh", "local_gate.py", "build_delete_list.py", "delete-list.tsv", "listing-roots.tsv", "hold-roots.tsv",
              "allow-pinned.tsv", "build-summary.txt", "README.md", "fixup-list-16.tsv", "fixup-tracked.tsv", "make_fixup_inputs.py",
              "local-gate-allow.tsv", "../dryrun-package/finalize.py", "../dryrun-package/prot.txt", "../%s/delete-receipt.tsv" % DEL_RUN, "../%s/deleter.json.txt" % DEL_RUN):
        p = os.path.join(pkg, f)
        say("sha256 %s %s" % (sha(p) if os.path.isfile(p) else "-", f))
    # each section runs under its own try: a crash (or a failed gate) in one section never skips another section;
    # any crash is a gate (FENCE-ERROR-<section>), so the fence fails closed
    # F1 (cov2d read 2026-12-18): BUILD-MENTIONS-REAL and FIN-DURABLE-REAL read --repo's origin/main as last fetched, and the
    # delete-time local gate re-checks clone patterns only, not mentions: so the clone must equal the live main, and say so
    rp = os.path.abspath(a.repo)
    try:
        repo_main_live(rp)
    except Exception as e:     # a timeout or crash here is a gate, so the fence still prints exactly one RESULT line
        gate("REPO-MAIN-LIVE", False, "%s: %s" % (type(e).__name__, e))
    gate("PYTHON-3.9", sys.version_info[:2] == (3, 9), "interpreter %s %s (the static gates' ast.unparse text is 3.9's)"
         % (sys.executable, sys.version.split()[0]))
    try:
        P = static(pkg, tree_dir)
    except Exception as e:
        P = None
        gate("FENCE-ERROR-STATIC", False, "%s: %s" % (type(e).__name__, e))
    if not P:
        gate("FENCE-NO-INPUTS", False, "the static section did not return the inputs; no behaviour probe could run")
    else:
        for name, f in (("BEHAVIOUR", lambda: behaviour(pkg, P, True, False, "")),
                        ("BEHAVIOUR-PLAINHOME", lambda: behaviour(pkg, P, False, False, "-PLAINHOME")),
                        ("BEHAVIOUR-LINKROOT", lambda: behaviour(pkg, P, True, True, "-LINKROOT")),
                        ("FIXUP-PROBE", lambda: fixup_probe(pkg, True, False, "")),
                        ("FIXUP-PROBE-PLAINHOME", lambda: fixup_probe(pkg, False, False, "-PLAINHOME")),
                        ("FIXUP-PROBE-LINKROOT", lambda: fixup_probe(pkg, True, True, "-LINKROOT")),
                        ("FIXUP-INPUTS", lambda: fixup_inputs(P, os.path.abspath(a.repo))),
                        ("BUILDER", lambda: builder_probe(pkg)), ("FINALIZE", lambda: finalize_real(P, os.path.abspath(a.repo))),
                        ("MENTIONS", lambda: mentions_real(P, os.path.abspath(a.repo))), ("LOCAL-GATE", lambda: local_gate_probe(pkg)),
                        ("LOCAL-GATE-REAL", lambda: local_gate_real(pkg, os.path.abspath(a.repo))),
                        ("CONNECT", lambda: connect_probe(pkg))):
            try:
                f()
            except Exception as e:
                gate("FENCE-ERROR-" + name, False, "%s: %s" % (type(e).__name__, e))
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
