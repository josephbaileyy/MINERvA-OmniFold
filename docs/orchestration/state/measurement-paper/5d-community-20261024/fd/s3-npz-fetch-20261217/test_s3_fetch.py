"""Tests of the S3 npz fetch: s3_fetch.py run locally on a fixture copy directory, s3_unpack.py on its output,
connect_s3_fetch.sh's gates with a fake ssh and ssh-keygen, the pins against the committed records, and the
protected-path fence. No network, no NERSC. The fetch script under test is a copy whose environment-bound block is
rewritten (DEST_PARENT, HOOK, UID, FILES for two small files with the real names); every other byte is the original's.
Ported from ../f1-copy-20261215/test_f1_copy.py (port-vs-f1copy.diff).
usage: python3 -I -B test_s3_fetch.py [-v]"""
import base64, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

PY = HERE / "s3_fetch.py"
UNPACK = HERE / "s3_unpack.py"
SH = HERE / "connect_s3_fetch.sh"
MK = HERE / "make_s3_fetch.py"
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/"
SUMS = FD + "receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS"
F1PY = FD + "f1-copy-20261215/f1_copy.py"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
DEST_NAME = "f1-genie-v3-copy-20261215"
PYENV = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
RCMD = ("exec timeout -k 10 300 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 " + PYENV + " -I -B -S - ")


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, check=True).stdout


def block_ns(text):
    ns = {"os": os}
    exec(text[text.index(B0):text.index(B1)], ns)
    return ns


def rewrite(text, block):
    a = text.index(B0) + len(B0); b = text.index(B1)
    return text[:a] + block + text[b:]


def sha(b):
    return hashlib.sha256(b).hexdigest()


LIVE = block_ns(PY.read_text())
NAMES = [f[0] for f in LIVE["FILES"]] + LIVE["OTHER"]
WANT = sorted(NAMES + [n + ".sha256" for n in NAMES] + ["SOURCE.SHA256SUMS", ".f1-copy.lock"])


class Records(unittest.TestCase):
    def test_files_equal_the_committed_sums(self):
        want = {}
        for l in git("show", "HEAD:" + SUMS).decode().splitlines():
            h, n = l.split("  ", 1)
            want[n] = h
        self.assertEqual(sorted((n, p) for n, _, p in LIVE["FILES"]),
                         sorted((n, want["gen5d/" + n]) for n, _, _ in LIVE["FILES"]))

    def test_files_and_other_equal_the_f1_copys_pins(self):
        f1 = block_ns(git("show", "HEAD:" + F1PY).decode())
        rows = {r[1]: (r[2], r[3]) for r in f1["FILES"]}
        self.assertEqual({n: (s, p) for n, s, p in LIVE["FILES"]}, {n: rows[n] for n, _, _ in LIVE["FILES"]})
        self.assertEqual(sorted(LIVE["OTHER"]), sorted(set(rows) - {n for n, _, _ in LIVE["FILES"]}))

    def test_the_f1_copy_put_both_files_on_cfs(self):
        """the committed COPY and VERIFY receipts name both files as verified at DEST"""
        for rec, step in (("copy-20261217T142225Z/copy.jsonl", "copied"), ("verify-20261217T182715Z/copy.jsonl", "verify-ok")):
            t = git("show", "HEAD:" + FD + "f1-copy-20261215/receipts/" + rec).decode()
            lines = [json.loads(l) for l in t.splitlines() if l.startswith("{")]
            ok = {(o.get("file"), o.get("sha256")) for o in lines if o.get("step") == step}
            for n, _, p in LIVE["FILES"]:
                self.assertIn((n, p), ok, rec)
            self.assertTrue(t.rstrip().splitlines()[-1].startswith("CFS-F1COPY DONE"), rec)

    def test_the_unpackers_pins_are_the_fetchs_files(self):
        self.assertEqual([tuple(r) for r in block_ns(UNPACK.read_text())["PINS"]], [tuple(r) for r in LIVE["FILES"]])
        self.assertIn("HOOK = None\n", UNPACK.read_text())

    def test_live_constants(self):
        t = PY.read_text()
        self.assertEqual(LIVE["DEST_PARENT"], "/global/cfs/cdirs/m3246/josephrb")
        self.assertIn("HOOK = None\n", t)
        self.assertIn("UID = os.getuid()", t)
        self.assertEqual(re.findall(r'^DEST = DEST_PARENT \+ "/([^"]+)"$', t, re.M), [DEST_NAME])


PKEY = "_".join(("cov2d", "protected", "paths"))


def protected_union():
    files = git("grep", "-l", PKEY, "HEAD", "--", "*.json").decode().split()
    union, unparsed = set(), []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == PKEY and isinstance(v, list):
                    union.update(x for x in v if isinstance(x, str))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for fn in files:
        try:
            walk(json.loads(git("show", fn)))
        except ValueError:
            unparsed.append(fn)
    return sorted(x for x in union if x.startswith("/")), unparsed


PROT36 = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"
PROT36_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"


class Fence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.union, cls.unparsed = protected_union()
        cls.blob36 = git("show", "HEAD:" + PROT36)
        cls.p36 = [l.strip() for l in cls.blob36.decode().splitlines() if l.strip()]
        cls.prot = sorted(set(cls.union) | set(cls.p36))

    def test_the_36_and_the_union(self):
        self.assertEqual(self.unparsed, [])
        self.assertEqual(sha(self.blob36), PROT36_SHA)
        self.assertEqual((len(self.p36), len(set(self.p36))), (36, 36))
        self.assertEqual(sorted(set(self.p36) - set(self.union)), [])

    def test_no_read_or_listed_path_relates_to_a_protected_path(self):
        under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
        dest = LIVE["DEST_PARENT"] + "/" + DEST_NAME
        env = PYENV.rsplit("/bin/", 1)[0]
        home = "/global/homes/j/josephrb"
        reads = [dest] + [dest + "/" + n for n in WANT] + [
            PYENV, env, env + "/lib", home + "/.bashrc", home + "/.bash_profile", home + "/.profile"]
        self.assertEqual([(r, q) for r in reads for q in self.prot if under(r, q) or under(q, r)], [])
        anc = {"/" + "/".join(p.strip("/").split("/")[:i]) for p in reads for i in range(1, len(p.strip("/").split("/")))}
        self.assertEqual([(a, q) for a in sorted(anc) for q in self.prot if under(a, q)], [])

    def test_no_file_names_a_protected_path_or_pscratch(self):
        for p in (PY, SH, UNPACK):
            t = p.read_text()
            self.assertEqual([q for q in self.prot if q in t], [], p.name)
        import ast                    # the docstring says it never opens pscratch; no string or name in the code may
        tree = ast.parse(PY.read_text())
        doc = tree.body[0].value
        strs = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n is not doc]
        self.assertEqual([s for s in strs if "pscratch" in s], [])
        self.assertNotIn("pscratch", "\n".join(PY.read_text().splitlines()[tree.body[0].end_lineno:]))

    def test_the_launcher_names_no_cfs_path_and_the_script_one(self):
        code = lambda t: "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#"))
        self.assertNotIn("/global/cfs", code(SH.read_text()))
        self.assertEqual(re.findall(r"""["'](/global/[^"']*)["']""", code(PY.read_text())),
                         ["/global/cfs/cdirs/m3246/josephrb"])

    def test_the_script_writes_nothing_and_opens_only_through_descriptors(self):
        """structural (ast): directories are reached only by walk() and the one DEST open through DEST_PARENT's
        descriptor; every other open, lstat and listing names a RELATIVE member name through DEST's descriptor; no
        call that creates, writes, links, renames or removes exists"""
        import ast
        u = ast.unparse
        calls = [(u(n.func), n) for n in ast.walk(ast.parse(PY.read_text())) if isinstance(n, ast.Call)]
        kw = lambda n, k: next((u(x.value) for x in n.keywords if x.arg == k), None)
        REL = {"name", "n", "n + '.sha256'", "SUMSNAME", "LEAF"}
        bad = []
        for name, n in calls:
            a0 = u(n.args[0]) if n.args else None
            if name in ("open", "io.open", "os.fdopen", "os.scandir", "os.walk", "os.rename", "os.replace", "os.rmdir",
                        "os.remove", "os.chmod", "os.chown", "os.utime", "os.makedirs", "os.symlink", "os.truncate",
                        "os.chdir", "os.stat", "os.mkdir", "os.unlink", "os.link", "os.write", "os.fsync",
                        "os.path.exists", "os.path.isdir", "os.path.isfile", "os.access", "os.path.realpath",
                        "os.fchmod", "os.fchown", "os.ftruncate", "os.pwrite", "os.writev", "os.pwritev", "os.sendfile",
                        "os.lchmod", "os.lchown", "os.posix_fallocate", "os.copy_file_range", "os.dup2", "os.lseek",
                        "os.mkfifo", "os.mknod", "os.setxattr", "os.removexattr", "os.fdatasync"):
                bad.append(u(n))
            elif name == "os.open":
                d, fl = kw(n, "dir_fd"), u(n.args[1])
                if d is None:      # the walk's root, and reopen()'s /proc/self/fd/<n> of a checked O_PATH descriptor
                    ok = (a0 == "'/'" and fl == "OPATH | os.O_DIRECTORY") or (a0 == "'/proc/self/fd/%d' % pfd"
                                                                              and fl == "flags")
                elif d == "fd":
                    ok = a0 == "c" and fl == "OPATH | os.O_DIRECTORY | os.O_NOFOLLOW"
                elif d == "PFD[0]":
                    ok = a0 == "LEAF" and fl == "OPATH | os.O_DIRECTORY | os.O_NOFOLLOW"
                else:
                    ok = d == "DFD[0]" and a0 == "name" and fl == "OPATH | os.O_NOFOLLOW"
                if not ok or any(w in fl for w in ("WRONLY", "RDWR", "CREAT", "TRUNC", "APPEND")):
                    bad.append(u(n))
            elif name == "reopen":
                if (a0, u(n.args[1])) not in (("pfd", "os.O_RDONLY | NOATIME | os.O_NONBLOCK"),
                                              ("lfd", "os.O_RDONLY | os.O_DIRECTORY | NOATIME")):
                    bad.append(u(n))
            elif name == "os.lstat":
                if not (kw(n, "dir_fd") in ("DFD[0]", "fd") and a0 in REL):
                    bad.append(u(n))
            elif name == "os.listdir":
                if a0 != "DFD[0]":
                    bad.append(u(n))
            elif name == "walk":
                if a0 != "DEST_PARENT":
                    bad.append(u(n))
        self.assertEqual(bad, [])
        self.assertEqual(len([1 for name, n in calls if name == "os.open" and kw(n, "dir_fd") is None]), 2)
        self.assertEqual(len([1 for name, n in calls if name == "reopen"]), 2)
        self.assertEqual([u(n) for name, n in calls if name == "os.read"], ["os.read(fd, limit - len(raw))"])
        self.assertEqual(len([1 for name, n in calls if name == "os.open" and kw(n, "dir_fd") == "PFD[0]"]), 1)
        st = PY.read_text()
        tree = ast.parse(st)
        mods = sorted(a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names)
        self.assertEqual(mods, ["base64", "hashlib", "json", "os", "stat", "sys", "time"])
        self.assertEqual([n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)], [])
        self.assertIsNone(re.search(r"os\.(system|exec\w*|spawn\w*|popen)\b|__import__", st))

    def test_the_structural_check_refuses_a_write(self):
        global PY
        src = PY.read_text().replace('    still_dest()\n', '    still_dest()\n    os.close(os.open(name, os.O_WRONLY | os.O_CREAT, dir_fd=DFD[0]))\n', 1)
        self.assertNotEqual(src, PY.read_text())
        d = Path(tempfile.mkdtemp(prefix="s3f-ast-"))
        try:
            (d / PY.name).write_text(src)
            keep, PY = PY, d / PY.name
            try:
                with self.assertRaises(AssertionError):
                    self.test_the_script_writes_nothing_and_opens_only_through_descriptors()
            finally:
                PY = keep
        finally:
            shutil.rmtree(d)

    def test_the_launcher_makes_one_connect_with_the_exact_command(self):
        t = SH.read_text()
        code = [l for l in t.splitlines() if not l.lstrip().startswith("#")]
        self.assertEqual(re.findall(r'^RCMD="([^"]*)"$', t, re.M), [RCMD + "$MODE"])
        self.assertEqual(len([l for l in code if '"$SSH" -F /dev/null' in l]), 1)
        self.assertEqual(sum(l.count('"$SSH"') + l.count("$SSH ") for l in code), 2)
        self.assertEqual(len([l for l in code if re.search(r"(^|[^A-Za-z_])ssh( |$)", l) and "ssh-keygen" not in l
                              and l != "SSH=/usr/bin/ssh"]), 0)
        self.assertIsNone(re.search(r"\b(scp|sftp|rsync)\b", "\n".join(code)))
        self.assertEqual(re.findall(r"^HOST_L=(.*)$", t, re.M), ["saul.nersc.gov"])


class Generator(unittest.TestCase):
    def test_check_passes_on_the_committed_launcher(self):
        r = subprocess.run([sys.executable, "-B", str(MK), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_script_sha_is_the_script(self):
        self.assertEqual(re.findall(r"^SCRIPT_SHA=([0-9a-f]{64})$", SH.read_text(), re.M), [sha(PY.read_bytes())])

    def test_the_port_diff_is_current(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("make_s3_fetch", MK)
        mk = importlib.util.module_from_spec(spec); spec.loader.exec_module(mk)
        self.assertEqual((HERE / "port-vs-f1copy.diff").read_text(), mk.port_diff())

    def test_check_refuses_drift_crlf_and_mode(self):
        d = Path(tempfile.mkdtemp(prefix="s3f-gen-"))
        try:
            pkg = d / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/s3-npz-fetch-20261217"
            pkg.mkdir(parents=True)
            shutil.copytree(REPO / "docs/orchestration/fleet-power", d / "docs/orchestration/fleet-power",
                            ignore=shutil.ignore_patterns("__pycache__", "receipts-*"))
            for f in (PY, SH, MK):
                shutil.copy2(f, pkg / f.name)
            chk = lambda: subprocess.run([sys.executable, "-B", str(pkg / MK.name), "--check"], capture_output=True,
                                         text=True).returncode
            self.assertEqual(chk(), 0)
            (pkg / PY.name).write_bytes(PY.read_bytes() + b"# x\n")
            self.assertEqual(chk(), 1)
            (pkg / PY.name).write_bytes(PY.read_bytes())
            (pkg / SH.name).write_bytes(SH.read_bytes().replace(b"\n", b"\r\n", 1))
            self.assertEqual(chk(), 1)
            (pkg / SH.name).write_bytes(SH.read_bytes())
            os.chmod(pkg / SH.name, 0o644)
            self.assertEqual(chk(), 1)
            os.chmod(pkg / SH.name, 0o777)                                      # executable, but world-writable
            self.assertEqual(chk(), 1)
            os.chmod(pkg / SH.name, 0o4755)                                     # 0755 plus a special bit
            self.assertEqual(chk(), 1)
            os.chmod(pkg / SH.name, 0o775)                                      # a checkout under umask 002
            self.assertEqual(chk(), 0)
        finally:
            shutil.rmtree(d)


# ---------------------------------------------------------------- the fetch script on fixtures
class Case:
    """DEST_PARENT/DEST holds the F1 copy's 20 names: the two pinned npz (small random bytes, re-pinned here), the 7
    others (never opened: mode 000), 9 records, SOURCE.SHA256SUMS and the lock (mode 000: never opened)."""
    def __init__(self, hook="HOOK = None"):
        self.d = Path(os.path.realpath(tempfile.mkdtemp(prefix="s3f-")))
        self.parent = self.d / "cfs"; self.parent.mkdir()
        self.dest = self.parent / DEST_NAME; self.dest.mkdir(mode=0o750)
        self.files = []
        for i, (n, _, _) in enumerate(LIVE["FILES"]):
            data = os.urandom(1500 + 41 * i)
            (self.dest / n).write_bytes(data)
            self.files.append((n, len(data), sha(data)))
        self.others = {}
        for n in LIVE["OTHER"]:
            data = os.urandom(300)
            (self.dest / n).write_bytes(data)
            self.others[n] = sha(data)
        allrows = [(n, p) for n, _, p in self.files] + sorted(self.others.items())
        for n, p in allrows:
            (self.dest / (n + ".sha256")).write_text("%s  %s\nsource-key 1 2 3 4 5\n" % (p, n))
        (self.dest / "SOURCE.SHA256SUMS").write_text("".join("%s  %s\n" % (p, n) for n, p in allrows))
        (self.dest / ".f1-copy.lock").write_text("")
        for n in list(LIVE["OTHER"]) + [".f1-copy.lock"]:
            os.chmod(self.dest / n, 0)
        self.hook = hook
        self.trace = None
        self.parent_text = str(self.parent)
        self.other_uid = None          # a DEST name whose O_PATH descriptor reports another owner (a fake fstat)

    def script(self, files=None):
        f = self.files if files is None else files
        block = ("DEST_PARENT = %r\n%s\nUID = os.getuid()\nFILES = %r\nOTHER = %r\n"
                 % (self.parent_text, self.hook, f, list(LIVE["OTHER"])))
        if self.trace:
            block += TRACER % str(self.trace)
        if self.other_uid:
            block += OTHER_UID % self.other_uid
        p = self.d / "fetch.py"
        p.write_text(rewrite(PY.read_text(), block))
        return p

    def run(self, files=None, args=None):
        p = self.script(files)
        with open(p) as f:
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"] + (["fetch"] if args is None else args),
                               stdin=f, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def listing(self):
        return sorted((x.name, x.lstat().st_mtime_ns, x.lstat().st_size, x.lstat().st_ino) for x in self.dest.iterdir())

    def close(self):
        for top, dirs, files in os.walk(self.d):
            for x in dirs + files:
                try:
                    os.chmod(os.path.join(top, x), 0o700, follow_symlinks=False)
                except (OSError, NotImplementedError):
                    pass
        shutil.rmtree(self.d, ignore_errors=True)


TRACER = """
_T = open(%r, "a")
_RL = os.readlink
def _fdpath(d):
    return _RL("/proc/self/fd/%%d" %% d) if isinstance(d, int) else ""
def _trace(name, f):
    def g(*a, **k):
        base = _fdpath(k.get("dir_fd"))
        arg = a[0] if a else ""
        if isinstance(arg, int):
            base, arg = _fdpath(arg), ""
        extra = "%%d" %% (a[1] if len(a) > 1 else k.get("flags", 0)) if name == "open" else ""
        tgt = _RL(arg) if isinstance(arg, str) and arg.startswith("/proc/self/fd/") else ""
        _T.write("%%s\\t%%s\\t%%s\\t%%s\\t%%s\\n" %% (name, base, arg, extra, tgt)); _T.flush()
        return f(*a, **k)
    return g
for _n in ("open", "lstat", "listdir", "scandir", "stat", "mkdir", "unlink", "link", "rename", "replace", "rmdir",
           "chmod", "utime", "access", "write"):
    setattr(os, _n, _trace(_n, getattr(os, _n)))
"""


OTHER_UID = """
_FS = os.fstat
_X = ("st_atime", "st_mtime", "st_ctime", "st_atime_ns", "st_mtime_ns", "st_ctime_ns", "st_blksize", "st_blocks",
      "st_rdev")
def _fstat(fd):
    s = _FS(fd)
    try:
        t = os.readlink("/proc/self/fd/%%d" %% fd)
    except OSError:
        return s
    if t.endswith("/" + %r):
        v = list(s); v[4] += 1
        return os.stat_result(v, {x: getattr(s, x) for x in _X})
    return s
os.fstat = _fstat
"""


def last(o):
    return o.rstrip().splitlines()[-1] if o.strip() else ""


def file_lines(o):
    return [json.loads(l) for l in o.splitlines() if l.startswith("{") and json.loads(l).get("step") == "file"]


class Fetch(unittest.TestCase):
    def setUp(self):
        self.c = Case()

    def tearDown(self):
        self.c.close()

    def fails(self, files=None, why=""):
        before = self.c.listing()
        rc, out, err = self.c.run(files)
        self.assertEqual(rc, 1, out + err)
        self.assertTrue(last(out).startswith("CFS-S3FETCH FAIL"), out)
        self.assertIn(why, last(out))
        self.assertEqual(file_lines(out), [])          # no byte leaves unless every check of both files passed
        self.assertEqual(self.c.listing(), before)     # nothing written
        return out

    def test_fetch_sends_both_files_after_all_checks(self):
        before = self.c.listing()
        rc, out, err = self.c.run()
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(last(out), "CFS-S3FETCH DONE files=2 bytes=%d" % sum(f[1] for f in self.c.files))
        got = {o["name"]: base64.b64decode(o["b64"]) for o in file_lines(out)}
        self.assertEqual(got, {n: (self.c.dest / n).read_bytes() for n, _, _ in self.c.files})
        steps = [json.loads(l)["step"] for l in out.splitlines() if l.startswith("{")]
        self.assertEqual(steps, ["start", "verified", "verified", "file", "file"])
        self.assertEqual(self.c.listing(), before)

    def test_usage(self):
        for a in ([], ["copy"], ["verify"], ["fetch", "x"]):
            rc, out, _ = self.c.run(args=a)
            self.assertEqual(rc, 2, a)
            self.assertEqual(file_lines(out), [])

    def test_the_trace_stays_in_dest_and_opens_nothing_for_writing(self):
        """every traced call, as an exact multiset: the two walks, DEST's one O_PATH open through its parent, each of
        the 5 names opened O_PATH | O_NOFOLLOW through DEST once and reopened once through /proc (DEST too), the
        lstats of still() and the closing check, DEST's own name lstat'd once through its parent, two listings of DEST;
        no other call of any traced kind"""
        self.c.trace = self.c.d / "trace.tsv"
        rc, out, err = self.c.run()
        self.assertEqual(rc, 0, out + err)
        dest, parent = str(self.c.dest), str(self.c.parent)
        comps = parent.strip("/").split("/")
        anc = ["/"] + ["/" + "/".join(comps[:i]) for i in range(1, len(comps))]
        five = [n for n, _, _ in self.c.files] + [n + ".sha256" for n, _, _ in self.c.files] + ["SOURCE.SHA256SUMS"]
        rows = [tuple(l.split("\t")) for l in self.c.trace.read_text().splitlines()]
        self.assertEqual(sorted({r[0] for r in rows} - {"open", "lstat", "listdir"}), [], rows)
        walk = [("", "/")] + [(anc[i], comps[i]) for i in range(len(comps))]
        want_open = sorted(2 * walk + [(parent, DEST_NAME)] + [(dest, n) for n in five]
                           + [("", "proc->" + p) for p in [dest] + [dest + "/" + n for n in five]])
        got_open = sorted((b, "proc->" + tg) if tg else (b, a) for c, b, a, fl, tg in rows if c == "open")
        self.assertEqual(got_open, want_open)
        for c, b, a, fl, tg in rows:
            if c == "open":
                self.assertEqual(int(fl) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND), 0, a)
                if b == dest:
                    self.assertEqual(int(fl), os.O_PATH | os.O_NOFOLLOW, a)
        self.assertEqual(sorted((b, a) for c, b, a, fl, tg in rows if c == "lstat"),
                         sorted(2 * [(dest, n) for n in five] + [(parent, DEST_NAME)]))
        self.assertEqual([(c, b) for c, b, a, fl, tg in rows if c == "listdir"], [("listdir", dest)] * 2)

    def test_no_dest(self):
        shutil.rmtree(self.c.dest)
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1); self.assertEqual(file_lines(out), [])

    def test_dest_is_a_symlink(self):
        real = self.c.d / "elsewhere"
        os.rename(self.c.dest, real)
        os.symlink(real, self.c.dest)
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertEqual(file_lines(out), [])
        self.assertNotIn('"verified"', out)                 # refused at DEST's open, before any read
        self.assertIn("CFS-S3FETCH FAIL %s: [Errno" % self.c.dest, last(out))

    def test_a_dest_parent_component_is_a_symlink(self):
        real = self.c.d / "cfs-real"
        os.rename(self.c.parent, real)
        os.symlink(real, self.c.parent)
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertEqual(file_lines(out), [])

    def test_an_extra_or_missing_name(self):
        (self.c.dest / "extra").write_text("x")
        self.fails(why="F1 copy's 20 names")
        os.unlink(self.c.dest / "extra")
        os.chmod(self.c.dest / ".f1-copy.lock", 0o600); os.unlink(self.c.dest / ".f1-copy.lock")
        self.fails(why="F1 copy's 20 names")

    def test_a_record_off_the_pin(self):
        n, _, p = self.c.files[1]
        (self.c.dest / (n + ".sha256")).write_text("%s  %s\nsource-key 1 2 3 4 5\n" % ("0" * 64, n))
        self.fails(why="record of the pin")

    def test_a_malformed_record(self):
        n, _, p = self.c.files[0]
        for text in ("%s  %s\n" % (p, n), "%s  %s\nsource-key 1 2 3 4 5\nx\n" % (p, n),
                     "%s %s\nsource-key 1 2 3 4 5\n" % (p, n), "%s  %s\nsource-key 1 2 3 4\n" % (p, n)):
            (self.c.dest / (n + ".sha256")).write_text(text)
            self.fails(why="record of the pin")

    def test_the_sums_file_without_or_with_a_doubled_line(self):
        s = (self.c.dest / "SOURCE.SHA256SUMS").read_text()
        n, _, p = self.c.files[1]
        line = "%s  %s\n" % (p, n)
        (self.c.dest / "SOURCE.SHA256SUMS").write_text(s.replace(line, ""))
        self.fails(why="exactly once")
        (self.c.dest / "SOURCE.SHA256SUMS").write_text(s + line)
        self.fails(why="exactly once")

    def test_a_final_with_other_bytes_and_the_pinned_size(self):
        n, size, _ = self.c.files[1]
        (self.c.dest / n).write_bytes(os.urandom(size))
        self.fails(why="not the pinned")

    def test_a_final_of_another_size(self):
        n, size, _ = self.c.files[0]
        (self.c.dest / n).write_bytes(os.urandom(size + 1))
        self.fails(why="is %d bytes, not the pinned %d" % (size + 1, size))      # refused on the descriptor, unread

    def test_a_final_with_two_links(self):
        n = self.c.files[0][0]
        os.link(self.c.dest / n, self.c.d / "alias")
        self.fails(why="one link")

    def test_a_final_that_is_a_symlink(self):
        n = self.c.files[0][0]
        real = self.c.d / "real.npz"
        os.rename(self.c.dest / n, real)
        os.symlink(real, self.c.dest / n)
        self.fails(why="not one regular file of ours")      # its O_PATH | O_NOFOLLOW descriptor is the link itself

    def test_a_record_that_is_a_symlink(self):
        n = self.c.files[1][0]
        real = self.c.d / "real.sha256"
        os.rename(self.c.dest / (n + ".sha256"), real)
        os.symlink(real, self.c.dest / (n + ".sha256"))
        self.fails(why="not one regular file of ours")

    def test_a_final_grown_between_its_check_and_its_reopen(self):
        n = self.c.files[1][0]
        self.c.hook = ("def HOOK(ev, a):\n    if ev == 'before-reopen' and a == %r:\n        open(%r, 'ab').write(b'x')\n"
                       % (n, str(self.c.dest / n)))
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertIn("changed between its check and its reopen", last(out))
        self.assertEqual(file_lines(out), [])

    def test_a_final_of_another_owner(self):
        self.c.other_uid = self.c.files[0][0]
        self.fails(why="not one regular file of ours")

    def test_a_fifo_at_the_sums_name(self):
        os.unlink(self.c.dest / "SOURCE.SHA256SUMS")
        os.mkfifo(self.c.dest / "SOURCE.SHA256SUMS", 0o600)
        self.fails(why="not one regular file of ours")

    def test_a_sums_file_past_its_bound_with_valid_lines(self):
        s = self.c.dest / "SOURCE.SHA256SUMS"
        s.write_text(s.read_text() + "#\n" * 2100)
        self.fails(why="over its 4096-byte bound (not read)")

    def test_a_dotdot_component_in_dest_parent(self):
        (self.c.d / "x").mkdir()
        self.c.parent_text = str(self.c.d / "x" / ".." / "cfs")
        self.fails(why="is not a plain absolute path")

    def test_dest_parent_replaced_around_the_original_dest(self):
        old = self.c.d / "cfs-old"
        self.c.hook = ("def HOOK(ev, a):\n    if ev == 'before-close':\n        os.rename(%r, %r)\n        os.mkdir(%r)\n"
                       "        os.rename(%r, %r)\n" % (str(self.c.parent), str(old), str(self.c.parent),
                                                     str(old / DEST_NAME), str(self.c.dest)))
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertIn("is no longer the directory this run opened", last(out))
        self.assertEqual(file_lines(out), [])

    def test_a_record_rewritten_before_the_close(self):
        r = self.c.dest / (self.c.files[0][0] + ".sha256")
        self.c.hook = ("def HOOK(ev, a):\n    if ev == 'before-close':\n        import time as _t; _t.sleep(0.02)\n"
                       "        _b = open(%r, 'rb').read(); open(%r, 'r+b').write(_b)\n" % (str(r), str(r)))
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertIn("changed while it was read", last(out))
        self.assertEqual(file_lines(out), [])

    def test_a_final_replaced_while_it_is_read(self):
        n = self.c.files[1][0]
        self.c.hook = ("def HOOK(ev, a):\n    if ev == 'in-read' and a == %r:\n"
                       "        os.rename(%r, %r)\n        open(%r, 'wb').write(open(%r, 'rb').read())\n"
                       % (n, str(self.c.dest / n), str(self.c.d / "moved"), str(self.c.dest / n), str(self.c.d / "moved")))
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertIn("replaced or changed", last(out))
        self.assertEqual(file_lines(out), [])

    def test_dest_renamed_away_before_the_close(self):
        self.c.hook = ("def HOOK(ev, a):\n    if ev == 'before-close':\n        os.rename(%r, %r)\n        os.mkdir(%r)\n"
                       % (str(self.c.dest), str(self.c.parent / "away"), str(self.c.dest)))
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertEqual(file_lines(out), [])

    def test_a_name_added_before_the_close(self):
        self.c.hook = ("def HOOK(ev, a):\n    if ev == 'before-close':\n        open(%r, 'w').write('x')\n"
                       % str(self.c.dest / "late"))
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 1, out); self.assertIn("changed while it was read", last(out))
        self.assertEqual(file_lines(out), [])

    def test_a_dest_of_another_owner_is_refused(self):
        rc, out, _ = self.c.run()
        self.assertEqual(rc, 0)
        p = self.c.script()
        t = p.read_text().replace("UID = os.getuid()", "UID = os.getuid() + 1", 1)
        p.write_text(t)
        with open(p) as f:
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-", "fetch"], stdin=f, capture_output=True,
                               text=True, timeout=60)
        self.assertEqual(r.returncode, 1); self.assertIn("not our directory", last(r.stdout))


class Unpack(unittest.TestCase):
    """s3_unpack.py on a fixture run's output, in a fixture git repo whose HEAD holds a copy of the package with the
    fixture's pins (s3_fetch.py's FILES, s3_unpack.py's PINS) and the f1b3-SHA256SUMS lines for them"""
    def setUp(self):
        self.c = Case()
        rc, self.out, err = self.c.run()
        assert rc == 0, self.out + err
        self.repo = self.c.d / "repo"
        self.pkg = self.repo / FD / "s3-npz-fetch-20261217"
        self.pkg.mkdir(parents=True)
        (self.pkg / PY.name).write_text(rewrite(PY.read_text(), "DEST_PARENT = 'x'\nHOOK = None\nUID = 0\nFILES = %r\n"
                                                                 "OTHER = %r\n" % (self.c.files, list(LIVE["OTHER"]))))
        self.pins(self.c.files)
        self.sums = self.repo / SUMS
        self.sums.parent.mkdir(parents=True)
        self.sums.write_text("".join("%s  gen5d/%s\n" % (p, n) for n, _, p in self.c.files))
        self.commit()
        self.jsonl = self.c.d / "fetch.jsonl"
        self.jsonl.write_text(self.out)

    def pins(self, rows):
        (self.pkg / UNPACK.name).write_text(rewrite(UNPACK.read_text(), "HOOK = None\nPINS = %r\n" % (rows,)))

    def commit(self):
        g = ["git", "-C", str(self.repo), "-c", "core.hooksPath=/dev/null", "-c", "user.name=t",
             "-c", "user.email=fixture"]      # no address form: the P01 filter refuses one in a packet
        if not (self.repo / ".git").exists():
            subprocess.run(g + ["init", "-q"], check=True)
        subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "fixture"], check=True)

    def tearDown(self):
        self.c.close()

    def unpack(self, text=None, out=None, env=None):
        if text is not None:
            self.jsonl.write_text(text)
        o = out or (self.c.d / "unpacked")
        e = dict(os.environ); e.update(env or {})
        r = subprocess.run([sys.executable, "-I", "-B", str(self.pkg / UNPACK.name), "--jsonl", str(self.jsonl),
                            "--out", str(o)], capture_output=True, text=True, timeout=60, env=e)
        return r.returncode, r.stdout + r.stderr, o

    def in_process(self, hook):
        """the fixture copy run in this process with HOOK set (the hook events: after-read, before-link,
        before-readback)"""
        import contextlib, importlib.util, io
        spec = importlib.util.spec_from_file_location("s3_unpack_fixture", self.pkg / UNPACK.name)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        m.HOOK = hook
        o = self.c.d / "unpacked"
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = m.main(["--jsonl", str(self.jsonl), "--out", str(o)])
        return rc, err.getvalue(), o

    def test_unpack_writes_both_and_strips_the_bytes(self):
        rc, out, o = self.unpack()
        self.assertEqual(rc, 0, out)
        for n, size, p in self.c.files:
            self.assertEqual(sha((o / n).read_bytes()), p)
        self.assertEqual((o / "FETCHED-SHA256SUMS").read_text(), "".join("%s  %s\n" % (p, n) for n, _, p in self.c.files))
        meta = (o / "fetch-meta.jsonl").read_text()
        self.assertNotIn('"b64"', meta)
        self.assertEqual(meta.count('"b64_chars"'), 2)
        self.assertEqual(sorted(x.name for x in o.iterdir()),
                         sorted([n for n, _, _ in self.c.files] + ["FETCHED-SHA256SUMS", "fetch-meta.jsonl"]))
        self.assertEqual(os.stat(o).st_mode & 0o7777, 0o755)

    def refused(self, text, why):
        rc, out, o = self.unpack(text)
        self.assertEqual(rc, 1, out); self.assertIn("S3-UNPACK REFUSED", out); self.assertIn(why, out)
        self.assertFalse(o.exists())

    def test_no_done_line(self):
        self.refused(self.out.rsplit("\n", 2)[0] + "\n", "DONE verdict")
        self.refused(self.out.replace("CFS-S3FETCH DONE", "CFS-S3FETCH FAIL"), "DONE verdict")

    def file_line(self, k=0):
        lines = self.out.splitlines()
        i = [j for j, l in enumerate(lines) if '"step": "file"' in l][k]
        return lines, i, json.loads(lines[i])

    def test_tampered_bytes(self):
        lines, i, o = self.file_line()
        raw = bytearray(base64.b64decode(o["b64"])); raw[0] ^= 1
        o["b64"] = base64.b64encode(bytes(raw)).decode()
        lines[i] = json.dumps(o, sort_keys=True)
        self.refused("\n".join(lines) + "\n", "decoded bytes")

    def test_a_non_alphabet_character_in_the_payload(self):
        """lenient base64 would drop the "*" and decode the pinned bytes exactly: only the strict decode refuses"""
        lines, i, o = self.file_line()
        o["b64"] = o["b64"][:8] + "*" + o["b64"][8:]
        lines[i] = json.dumps(o, sort_keys=True)
        self.refused("\n".join(lines) + "\n", "does not decode")

    def test_a_wrong_size_field_with_the_pinned_bytes(self):
        lines, i, o = self.file_line(1)
        o["size"] += 1
        lines[i] = json.dumps(o, sort_keys=True)
        self.refused("\n".join(lines) + "\n", "the file line's size and sha256 are not the pin")

    def test_b64_on_a_line_that_is_not_a_file_line(self):
        lines = self.out.splitlines()
        lines.insert(0, json.dumps({"step": "start", "b64": 5}))
        self.refused("\n".join(lines) + "\n", "carries b64 but is not a file line")

    def test_a_file_line_without_its_verified_line(self):
        lines = [l for l in self.out.splitlines() if '"step": "verified"' not in l or self.c.files[0][0] not in l]
        self.refused("\n".join(lines) + "\n", "without a verified line")

    def test_a_missing_or_doubled_file_line(self):
        lines = self.out.splitlines()
        fl = [k for k, l in enumerate(lines) if '"step": "file"' in l]
        self.refused("\n".join(l for k, l in enumerate(lines) if k != fl[1]) + "\n", "not exactly")
        self.refused("\n".join(lines[:-1] + [lines[fl[0]], lines[-1]]) + "\n", "repeated file line")

    def test_a_line_that_is_not_json(self):
        lines = self.out.splitlines()
        self.refused("\n".join(["garbage"] + lines) + "\n", "not JSON")

    def test_out_exists(self):
        o = self.c.d / "exists"; o.mkdir()
        rc, out, _ = self.unpack(out=o)
        self.assertEqual(rc, 1, out); self.assertIn("S3-UNPACK REFUSED: %s exists" % o, out)
        self.assertEqual(list(o.iterdir()), [])

    def test_a_pin_off_the_committed_sums(self):
        self.sums.write_text(self.sums.read_text().replace(self.c.files[1][2], "0" * 64))
        self.commit()
        self.refused(None, "not the committed f1b3-SHA256SUMS line at HEAD")

    def test_uncommitted_edits_do_not_move_the_pins(self):
        """the sums file and s3_fetch.py are read at HEAD: a working-tree edit of either changes nothing"""
        self.sums.write_text("0" * 64 + "  gen5d/" + self.c.files[0][0] + "\n")
        f = self.pkg / PY.name
        f.write_text(f.read_text().replace(self.c.files[1][2], "1" * 64))
        rc, out, o = self.unpack()
        self.assertEqual(rc, 0, out)

    def fetch_files(self, rows):
        f = self.pkg / PY.name
        f.write_text(rewrite(f.read_text(), "DEST_PARENT = 'x'\nHOOK = None\nUID = 0\nFILES = %r\nOTHER = %r\n"
                             % (rows, list(LIVE["OTHER"]))))

    def transcript(self, blobs):
        """a DONE transcript carrying `blobs` (name -> bytes), as the fetch writes it"""
        L = [json.dumps({"step": "verified", "name": n, "size": len(b), "sha256": sha(b)}) for n, b in blobs.items()]
        L += [json.dumps({"step": "file", "name": n, "size": len(b), "sha256": sha(b),
                          "b64": base64.b64encode(b).decode()}) for n, b in blobs.items()]
        return "\n".join(L + ["CFS-S3FETCH DONE files=%d bytes=%d" % (len(blobs), sum(map(len, blobs.values())))]) + "\n"

    def test_pins_must_be_exactly_the_two_names(self):
        """FILES, PINS and the sums all empty at HEAD and a zero-file DONE transcript: only the two-name gate refuses"""
        self.fetch_files([]); self.pins([]); self.sums.write_text(""); self.commit()
        self.refused(self.transcript({}), "PINS must name exactly")

    def test_pins_must_be_the_fetchs_files_at_head(self):
        """PINS and the sums at HEAD name other bytes, and the transcript carries them: only the FILES comparison
        refuses (s3_fetch.py's FILES at HEAD are still the fixture's)"""
        blobs = {n: os.urandom(700 + i) for i, (n, _, _) in enumerate(self.c.files)}
        other = [(n, len(b), sha(b)) for n, b in blobs.items()]
        self.pins(other)
        self.sums.write_text("".join("%s  gen5d/%s\n" % (p, n) for n, _, p in other))
        self.commit()
        self.refused(self.transcript(blobs), "PINS are not s3_fetch.py's FILES at HEAD")

    def test_an_inherited_git_dir_is_ignored(self):
        other = self.c.d / "other"; other.mkdir()
        g = ["git", "-C", str(other), "-c", "core.hooksPath=/dev/null", "-c", "user.name=t", "-c", "user.email=fixture"]
        subprocess.run(g + ["init", "-q"], check=True)
        (other / "x").write_text("x"); subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "x"], check=True)
        rc, out, o = self.unpack(env={"GIT_DIR": str(other / ".git")})
        self.assertEqual(rc, 0, out)

    def test_nothing_from_head_is_executed(self):
        marker = self.c.d / "zz-executed"
        f = self.pkg / PY.name
        f.write_text(f.read_text().replace("# --- end of the block\n", "open(%r, 'w').close()\n# --- end of the block\n"
                                           % str(marker), 1))
        self.commit()
        rc, out, o = self.unpack()
        self.assertEqual(rc, 0, out)
        self.assertFalse(marker.exists())

    def test_the_jsonl_is_read_once(self):
        marker = "zz-swapped-in"
        def hook(ev, a):
            if ev == "after-read":
                Path(a).write_text(json.dumps({"step": marker}) + "\n" + self.out)
        rc, err, o = self.in_process(hook)
        self.assertEqual(rc, 0, err)
        self.assertNotIn(marker, (o / "fetch-meta.jsonl").read_text())

    def test_a_partial_name_swapped_before_the_link(self):
        def hook(ev, a):
            if ev == "before-link":
                os.unlink(a); Path(a).write_bytes(b"other bytes")
        rc, err, o = self.in_process(hook)
        self.assertEqual(rc, 1); self.assertIn("is not the file this run wrote", err)
        self.assertFalse(o.exists())

    def test_a_final_replaced_by_the_same_bytes_before_the_readback(self):
        n = self.c.files[0][0]
        def hook(ev, a):
            if ev == "before-readback":
                b = (Path(a) / n).read_bytes(); (Path(a) / "zz-new").write_bytes(b)   # a new inode, then
                os.replace(Path(a) / "zz-new", Path(a) / n)                              # renamed over the final
        rc, err, o = self.in_process(hook)
        self.assertEqual(rc, 1); self.assertIn("does not read back as the pin from the file this run wrote", err)
        self.assertFalse(o.exists())

    def test_a_partial_name_planted_before_its_open(self):
        second = self.c.files[1][0] + ".partial"
        def hook(ev, a):
            if ev == "before-link" and Path(a).name != second:
                (Path(a).parent / second).write_bytes(b"x")
        rc, err, o = self.in_process(hook)
        self.assertEqual(rc, 1); self.assertIn("File exists", err)
        self.assertFalse(o.exists())

    def test_a_cleanup_that_cannot_remove_out_says_so(self):
        def hook(ev, a):
            if ev == "before-link" and Path(a).name == self.c.files[1][0] + ".partial":
                (Path(a).parent / "zz-dir" / "sub").mkdir(parents=True)
                raise OSError("zz-planted failure")
        rc, err, o = self.in_process(hook)
        self.assertEqual(rc, 1); self.assertIn("could not be removed (a human looks)", err)

    def test_a_failure_after_the_first_link_leaves_nothing(self):
        def hook(ev, a):
            if ev == "before-link" and Path(a).name == self.c.files[1][0] + ".partial":
                raise OSError("zz-planted failure")
        rc, err, o = self.in_process(hook)
        self.assertEqual(rc, 1); self.assertIn("zz-planted failure", err)
        self.assertFalse(o.exists())


TOKENS = {"FETCH": "ACK-COV2D-S3NPZFETCH-20261217T070000Z", "OTHER": "ACK-COV2D-S3NPZVERIFY-20261217T070000Z",
          "F1": "ACK-COV2D-F1CFSCOPY-20261217T070000Z"}


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("s3f-l-"))
        self.pkg = self.d / "pkg"; self.pkg.mkdir()
        self.bin = self.d / "bin"; self.bin.mkdir()
        self.out = self.d / "out"
        self.snap = self.d / "snap"
        self.lock = self.d / "window.lock"
        (self.bin / "ssh").write_text("#!/bin/bash\necho CALL >> " + str(self.d / "ssh-calls") + "\nprintf '%s\\n' \"$@\" > " + str(self.d / "ssh-argv") + "\ncat > "
                                      + str(self.d / "ssh-stdin") + "\necho 'CFS-S3FETCH DONE fake'\n"
                                      + "[ -z \"${FAKE_SSH_LOCK_UTC:-}\" ] || chmod 400 " + str(self.out) + "/*/utc.txt\n"
                                      + "[ -z \"${FAKE_SSH_BLOCK_RC:-}\" ] || for o in " + str(self.out)
                                      + "/*/; do mkdir \"${o}s-rc.txt\"; done\n"
                                      + "exit ${FAKE_SSH_RC:-0}\n")
        (self.bin / "date").write_text(            # FAKE_DATE_FAIL_NTH=k: the k-th `date -u +%FT%TZ` fails
            "#!/bin/bash\n[ \"${FAKE_DATE_FAIL:-}\" = \"$*\" ] && exit 1\n"
            "[ \"${FAKE_DATE_BLANK:-}\" = \"$*\" ] && exit 0\n"
            "if [ -n \"${FAKE_DATE_FAIL_NTH:-}${FAKE_DATE_LOCK_NTH:-}\" ] && [ \"$*\" = \"-u +%%FT%%TZ\" ]; then\n"
            "  echo x >> %s; k=$(wc -l < %s)\n"
            "  [ \"$k\" = \"${FAKE_DATE_FAIL_NTH:-}\" ] && exit 1\n"
            "  [ \"$k\" = \"${FAKE_DATE_LOCK_NTH:-}\" ] && chmod 400 %s/*/utc.txt\n"
            "fi\n"
            "if [ -n \"${FAKE_DATE_S_NTH:-}\" ] && [ \"$*\" = \"-u +%%s\" ]; then\n"
            "  echo x >> %s; [ $(wc -l < %s) -eq \"$FAKE_DATE_S_NTH\" ] && { echo \"$FAKE_DATE_S\"; exit 0; }\n"
            "fi\n"
            "exec /usr/bin/date \"$@\"\n" % (self.d / "date-calls", self.d / "date-calls", self.out,
                                                 self.d / "date-s-calls", self.d / "date-s-calls"))
        os.chmod(self.bin / "date", 0o755)
        (self.bin / "pmset").write_text("#!/bin/bash\necho \"Now drawing from 'AC Power'\"\n")
        self.cert_left(7200)
        for f in ("ssh", "pmset", "ssh-keygen"):
            os.chmod(self.bin / f, 0o755)
        self.script_bytes = PY.read_bytes()
        self.window()
        self.launcher()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def cert_left(self, secs, extra="", rc=0):
        t = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + secs))
        (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho 'cert:'\necho '        Valid: from 2026-01-01T00:00:00 to %s'\n%s"
                                             "exit %d\n" % (t, extra, rc))
        os.chmod(self.bin / "ssh-keygen", 0o755)

    def window(self, tok=None, families="-", ahead=3600, lines=7, twice=False):
        lb = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + ahead))
        b = ["token=" + (tok or TOKENS["FETCH"]), "lane=tier3-design", "issued_utc=2026-12-17T07:00:00Z",
             "launch_by_utc=" + lb, "reserve=0", "fence=CLEAR", "families=" + families][:lines]
        blk = "\n".join(b) + "\n"
        self.lock.write_text(blk + ("\n" + blk if twice else ""))

    def launcher(self, script=None, script_sha=None, edit=None):
        t = SH.read_text() if edit is None else edit(SH.read_text())
        block = ("SSH=%s/ssh\nPMSET=%s/pmset\nLOCK=%s\nCERT=%s/cert.pub\nKEY=%s/key\nNUSER=zz\nOUTROOT=%s\n"
                 'CAFF="/usr/bin/env"\nPERL=/usr/bin/perl\nSTAT=/usr/bin/stat\nSNAPROOT=%s\nHOST_L=saul.nersc.gov\n'
                 % (self.bin, self.bin, self.lock, self.d, self.d, self.out, self.snap))
        t = rewrite(t, block)
        if script_sha:
            t = re.sub(r"^SCRIPT_SHA=\S+$", "SCRIPT_SHA=" + script_sha, t, flags=re.M)
        (self.pkg / SH.name).write_text(t)
        os.chmod(self.pkg / SH.name, 0o755)
        (self.pkg / PY.name).write_bytes(script if script is not None else self.script_bytes)
        self.gosha = sha((self.pkg / SH.name).read_bytes())

    def fleet(self):
        fts.fleet_checkout(self.d)

    def run_l(self, *args, env=None):
        e = {"PATH": "%s:/usr/bin:/bin" % self.bin, "HOME": str(self.d), "LC_ALL": "C"}
        e.update(env or {})
        r = subprocess.run(["bash", str(self.pkg / SH.name)] + list(args), capture_output=True, text=True, env=e,
                           timeout=60, umask=0o022)     # an inherited 077 would hide a missing `umask 077`
        return r.returncode, r.stdout + r.stderr

    def no_connect(self):
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertFalse((self.d / "ssh-argv").exists())
        self.assertFalse(self.out.exists())

    def test_launcher_usage(self):
        for a in ([], [self.gosha, TOKENS["FETCH"]], [self.gosha, TOKENS["FETCH"], "fetch", "x"],
                  [self.gosha, TOKENS["FETCH"], "copy"], [self.gosha, TOKENS["FETCH"], "verify"]):
            rc, out = self.run_l(*a)
            self.assertEqual(rc, 2, (a, out))
        self.no_connect()

    def test_go_sha_and_token(self):
        self.assertEqual(self.run_l("x" * 64, TOKENS["FETCH"], "fetch")[0], 2)
        for other in (TOKENS["OTHER"], TOKENS["F1"]):           # another S3NPZ family; the F1 copy's family
            rc, out = self.run_l(self.gosha, other, "fetch")
            self.assertEqual(rc, 2, out); self.assertIn("S3NPZFETCH", out)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"][:-1] + "x", "fetch")[0], 2)
        self.assertEqual(self.run_l(self.gosha, "ZZZ" + TOKENS["FETCH"][3:], "fetch")[0], 2)
        self.no_connect()

    def test_a_launcher_that_is_not_the_gos_refuses(self):
        self.fleet()
        rc, out = self.run_l("0" * 64, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 3, out)
        self.no_connect()

    def test_a_changed_script_refuses(self):
        self.fleet()
        self.launcher(script=self.script_bytes + b"# x\n")
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 3, out); self.assertIn("not the pinned", out)
        self.no_connect()

    def test_power_refused(self):
        self.fleet()
        fts.refuse_power(self.d, lambda: (self.bin / "pmset").write_text(
            "#!/bin/bash\necho \"Now drawing from 'Battery Power'\"\necho ' -InternalBattery-0 (id=1)\t10%; discharging;'\n"))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 3, out)
        self.no_connect()

    def test_check_only(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch", "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("gates passed: launcher %s, mode fetch" % self.gosha, out)
        self.assertIn("check-only: no connect made", out)
        self.no_connect()

    def test_fetch_sends_the_snapshot_and_the_exact_command(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-calls").read_text(), "CALL\n")
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-2:], ["saul.nersc.gov", RCMD + "fetch"])
        self.assertIn("CertificateFile=%s/cert.pub" % self.d, argv)
        self.assertIn("ProxyJump=none", argv); self.assertIn("ForwardAgent=no", argv)
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), self.script_bytes)
        o = [p for p in self.out.iterdir()]
        self.assertEqual(len(o), 1); o = o[0]
        self.assertTrue(o.name.startswith("fetch-"))
        self.assertEqual((o / "s-rc.txt").read_text(), "0\n")
        self.assertEqual((o / "fetch.jsonl").read_text(), "CFS-S3FETCH DONE fake\n")
        self.assertEqual((o / "remote-commands.txt").read_text(), "s saul.nersc.gov %sfetch\n" % RCMD)
        for f in ("preflight.txt", "script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt"):
            self.assertTrue((o / f).is_file(), f)
        self.assertEqual(list(self.snap.iterdir()), [])
        self.assertEqual(os.stat(o).st_mode & 0o777, 0o700)

    def test_ssh_rc_is_the_exit(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch", env={"FAKE_SSH_RC": "5"})
        self.assertEqual(rc, 5, out)
        self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "5\n")

    def test_window_refusals(self):
        self.fleet()
        os.unlink(self.lock)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 3)
        for kw in ({"lines": 6}, {"ahead": -60}, {"families": "eav139_pvl139"}, {"twice": True}, {"tok": TOKENS["F1"]}):
            self.window(**kw)
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
            self.assertEqual(rc, 3, (kw, out))
        good = ["token=" + TOKENS["FETCH"], "lane=tier3-design", "issued_utc=2026-12-17T07:00:00Z",
                "launch_by_utc=" + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600)), "reserve=0",
                "fence=CLEAR", "families=-"]
        for why, lines in (("impossible date", good[:3] + ["launch_by_utc=2099-99-99T99:99:99Z"] + good[4:]),
                           ("reordered", good[:4] + [good[5], good[4]] + good[6:]),
                           ("extra field", good + ["extra=1"])):
            self.lock.write_text("\n".join(lines) + "\n")
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
            self.assertEqual(rc, 3, (why, out))
        real = self.d / "real.lock"
        real.write_text("\n".join(good) + "\n")
        os.unlink(self.lock); os.symlink(real, self.lock)
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 3, ("symlink lock", out))
        self.no_connect()

    def test_the_window_closing_before_the_connect_stops_it(self):
        self.fleet()
        self.window(ahead=5)
        c = self.d / "keygen-calls"
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        (self.bin / "ssh-keygen").write_text(
            "#!/bin/bash\necho x >> %s\n[ $(wc -l < %s) -eq 1 ] || sleep 7\n"
            "echo '        Valid: from 2026-01-01T00:00:00 to %s'\n" % (c, c, hi))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 3, out)
        self.assertIn("STOP before step s", out)
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "3\n")

    def test_snaproot_must_be_a_private_plain_directory(self):
        self.fleet()
        real = self.d / "realsnap"; real.mkdir(mode=0o700)
        os.symlink(real, self.snap)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 3)
        os.unlink(self.snap); self.snap.mkdir(mode=0o700); os.chmod(self.snap, 0o770)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 3)
        self.no_connect()

    def test_a_battery_refuses_on_linux(self):
        self.fleet()
        if sys.platform == "darwin":
            self.skipTest("the Linux arm")
        psu = self.d / "psu"; (psu / "BAT0").mkdir(parents=True)
        self.launcher(edit=lambda t: t.replace("PP_PSU=/sys/class/power_supply\n", "PP_PSU=%s\n" % psu, 1))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 3, out); self.assertIn("battery", out)
        self.no_connect()

    def test_a_failed_end_receipt_is_not_exit_0(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch", env={"FAKE_SSH_LOCK_UTC": "1"})
        self.assertEqual(rc, 3, out)
        self.assertIn("receipt could not be written", out)

    def test_a_failed_step_receipt_alone_is_not_exit_0(self):
        """s-rc.txt cannot be written; the final utc.txt append still succeeds: the step's own guard sets rc 3"""
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch", env={"FAKE_SSH_BLOCK_RC": "1"})
        self.assertEqual(rc, 3, out)
        self.assertIn("its receipt could not be written", out)
        self.assertTrue((next(self.out.iterdir()) / "utc.txt").read_text().splitlines()[-1].startswith("end "))

    def test_a_failed_final_receipt_alone_is_not_exit_0(self):
        """the final end line only: (a) its `date` (the 4th `date -u +%FT%TZ`) fails; (b) that date succeeds but
        utc.txt has just been made read-only, so the append itself fails. The step's receipts are written in both."""
        self.fleet()
        for k, v in (("FAKE_DATE_FAIL_NTH", "4"), ("FAKE_DATE_LOCK_NTH", "4")):
            for x in (self.d / "date-calls",):
                if x.exists():
                    x.unlink()
            if self.out.exists():
                for o in self.out.iterdir():
                    for f in o.iterdir():
                        os.chmod(f, 0o600)
                shutil.rmtree(self.out)
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch", env={k: v})
            self.assertEqual(rc, 3, (k, out))
            self.assertIn("the end receipt could not be written", out)
            self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "0\n")

    def test_a_failed_preflight_receipt_refuses_before_the_connect(self):
        self.fleet()
        (self.bin / "mkdir").write_text('#!/bin/bash\n/bin/mkdir "$@" || exit $?\nfor a; do case "$a" in */fetch-*) '
                                        '/bin/mkdir "$a/window.txt";; esac; done\n')
        os.chmod(self.bin / "mkdir", 0o755)
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 3, out)
        self.assertIn("could not write the receipts", out)
        self.assertFalse((self.d / "ssh-calls").exists())

    def test_a_blank_receipt_time_refuses_before_the_connect(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch", env={"FAKE_DATE_BLANK": "-u +%FT%TZ"})
        self.assertEqual(rc, 3, out)            # date succeeds with empty output: only the non-empty check refuses
        self.assertIn("REFUSED: date", out)
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertFalse((next(self.out.iterdir()) / "utc.txt").exists())

    def test_a_snapshot_that_cannot_be_scanned_refuses(self):
        self.fleet()
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        (self.bin / "ssh-keygen").write_text(
            "#!/bin/bash\nrm -f %s/s3fetch.*/s.py\necho '        Valid: from 2026-01-01T00:00:00 to %s'\n" % (self.snap, hi))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 6, out)
        self.assertIn("cannot be scanned (grep rc 2)", out)
        self.assertFalse((self.d / "ssh-calls").exists())

    def test_cert_refusals(self):
        self.fleet()
        self.cert_left(600 + 900 - 60)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 4)
        self.cert_left(7200, rc=1)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 4)
        self.cert_left(7200, extra="echo '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\n")
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 4)
        (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho '        Valid: forever'\n")
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 4)
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        for line in ("        Valid: from 2026-01-01T00:00:00 to %s trailing" % hi,
                     "x       Valid: from 2026-01-01T00:00:00 to %s" % hi):
            (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho 'cert:'\necho '%s'\n" % line)
            self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "fetch")[0], 4, line)
        self.no_connect()

    def test_a_bad_clock_in_the_cert_arithmetic_refuses(self):
        """the 2nd `date -u +%s` (the cert's; the window's is the 1st and stays real) returns a non-number, then a
        huge negative epoch: an empty, then a 10+-digit `left`, each refused by the gate's regex"""
        self.fleet()
        for v in ("12x", "-99999999999"):
            x = self.d / "date-s-calls"
            if x.exists():
                x.unlink()
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch", env={"FAKE_DATE_S_NTH": "2", "FAKE_DATE_S": v})
            self.assertEqual(rc, 4, (v, out))
        self.no_connect()

    def test_the_step_rechecks_the_cert_before_its_connect(self):
        self.fleet()
        c = self.d / "keygen-calls"
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        lo = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 600 + 300 - 120))
        (self.bin / "ssh-keygen").write_text(
            "#!/bin/bash\necho x >> %s\nif [ $(wc -l < %s) -eq 1 ]; then t=%s; else t=%s; fi\n"
            "echo \"        Valid: from 2026-01-01T00:00:00 to $t\"\n" % (c, c, hi, lo))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
        self.assertEqual(rc, 4, out)
        self.assertIn("STOP before step s", out)
        self.assertFalse((self.d / "ssh-argv").exists())
        self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "4\n")
        self.assertEqual(len(c.read_text().splitlines()), 2)

    def test_tape_in_the_script_refuses(self):
        self.fleet()
        for planted in (b"# /x/.tape/y\n", b"open('/x/.tape')\n", b'p = "/x/.tape"\n', b"x=/x/.tape;\n"):
            b = self.script_bytes + planted
            self.launcher(script=b, script_sha=sha(b))
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "fetch")
            self.assertEqual(rc, 6, (planted, out))
        self.no_connect()


if __name__ == "__main__":
    unittest.main()
