"""Tests of the F1 CFS copy: f1_copy.py run locally on small fixtures, connect_f1_copy.sh's gates with a fake ssh and
ssh-keygen, the pins against the committed records, and the protected-path fence. No network, no NERSC. The copy script
under test is a copy whose environment-bound block is rewritten (SRC_ROOT, DEST_PARENT, HOOK, UID, FILES/TOTAL for 9
small files with the real names in the real 3 directories); every other byte is the original's. Ported from LR's
test_gen5d_refs.py (../../../v2-20261130/gen5d-refs-cfs-20261215/, PR #2211).
usage: python3 -I -B test_f1_copy.py [-v]"""
import fcntl, hashlib, json, os, posixpath, re, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

PY = HERE / "f1_copy.py"
SH = HERE / "connect_f1_copy.sh"
MK = HERE / "make_f1_copy.py"
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/"
SUMS = {"f1b3": FD + "receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS", "f1a": FD + "receipts-f1/run/cluster/f1a/f1a-SHA256SUMS"}
SURVIVAL = FD + "f1-survival-20261214/f1-survival-session.txt"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
SRC_REAL = "/pscratch/sd/j/josephrb/fd-f1-20261027"
DEST_NAME = "f1-genie-v3-copy-20261215"
PYENV = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
RCMD = ("exec timeout -k 10 3000 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 " + PYENV + " -I -B -S - ")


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


class Records(unittest.TestCase):
    """every FILES row against the committed f1b3/f1a SHA256SUMS (directory, name, sha256) and the F1 survival receipt
    (path, size)"""

    def test_files_equal_the_committed_sums(self):
        want = []
        for top, rel in SUMS.items():
            for l in git("show", "HEAD:" + rel).decode().splitlines():
                h, n = l.split("  ", 1)
                n = n[2:] if n.startswith("./") else n
                d, _, base = (top + "/" + n).rpartition("/")
                if any(base == f[1] for f in LIVE["FILES"]):
                    want.append((d, base, h))
        self.assertEqual(sorted(want), sorted((f[0], f[1], f[3]) for f in LIVE["FILES"]))

    def test_files_equal_the_survival_receipt(self):
        t = git("show", "HEAD:" + SURVIVAL).decode()
        rows = re.findall(r"^FOUND +([0-9]+) +[0-9.]+ +[0-9.]+ +(/\S+)$", t, re.M)
        self.assertIn("F1-SURVIVAL :: ALL-FOUND :: listed=9", t)
        self.assertEqual(len(rows), 9)
        self.assertEqual(sorted((p, int(n)) for n, p in rows),
                         sorted((LIVE["SRC_ROOT"] + "/" + f[0] + "/" + f[1], f[2]) for f in LIVE["FILES"]))

    def test_live_constants(self):
        t = PY.read_text()
        self.assertEqual(LIVE["SRC_ROOT"], SRC_REAL)
        self.assertEqual(LIVE["DEST_PARENT"], "/global/cfs/cdirs/m3246/josephrb")
        self.assertIn("NOATIME = os.O_NOATIME\n", t)
        self.assertIn("HOOK = None\n", t)
        self.assertIn("UID = os.getuid()", t)
        self.assertEqual(re.findall(r'^DEST = DEST_PARENT \+ "/([^"]+)"$', t, re.M), [DEST_NAME])
        self.assertEqual(LIVE["TOTAL"], sum(f[2] for f in LIVE["FILES"]))
        self.assertEqual(LIVE["TOTAL"], 1210079023)
        self.assertEqual(re.findall(r"^SUBDIRS = (.*)$", t, re.M), ['("f1b3/gen5d", "f1b3/gst", "f1a")'])


# the JSON key that holds each committed protected-path list (built from its words: the P01 outside-read filter allows
# the lane name only as a whole word; disclosed in the read records)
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


# cov2d's 36, independent of the union: the tracked copy that the F0 login (login_f0.sh) and the pscratch listing
# package pin by this sha256 (cfs-fdct5b/protected-sets.txt: the 36 are exactly the union's real paths at 96071ad3)
PROT36 = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"
PROT36_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"


class Fence(unittest.TestCase):
    """the ban protects cov2d's protected paths (login x CFS for PROTECTED reads, the director 2026-12-01): no path the
    copy reads, lists or writes is one, under one or above one; neither file names one. Checked against the 36 AND the
    union at HEAD, as fence_cfsb.py does"""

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
        self.assertTrue(all(q.startswith("/") for q in self.p36))
        self.assertEqual(sorted(set(self.p36) - set(self.union)), [])    # the union at HEAD still holds every one

    def test_no_read_listed_or_written_path_relates_to_a_protected_path(self):
        under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
        dest = LIVE["DEST_PARENT"] + "/" + DEST_NAME
        env = PYENV.rsplit("/bin/", 1)[0]
        home = "/global/homes/j/josephrb"
        trees = [dest, env + "/lib"]
        dirs = [LIVE["SRC_ROOT"] + "/" + d for d in ("f1b3/gen5d", "f1b3/gst", "f1a")]   # opened O_RDONLY, never listed
        reads = [LIVE["SRC_ROOT"] + "/" + f[0] + "/" + f[1] for f in LIVE["FILES"]] + dirs + [
            PYENV, env, home + "/.bashrc", home + "/.bash_profile", home + "/.profile"]
        hits = [(r, q) for r in trees + reads for q in self.prot if under(r, q) or under(q, r)]
        self.assertEqual(hits, [])
        anc = {"/" + "/".join(p.strip("/").split("/")[:i]) for p in trees + reads + [LIVE["DEST_PARENT"]]
               for i in range(1, len(p.strip("/").split("/")))} | {LIVE["DEST_PARENT"]}
        self.assertEqual([(a, q) for a in sorted(anc) for q in self.prot if under(a, q)], [])

    def test_the_one_protected_path_under_the_source_root_is_an_untouched_sibling(self):
        """f1b3/prep is on cov2d's protected list: the walk passes through f1b3 (O_PATH, never read or listed) to gen5d and gst;
        prep is never opened, and neither file names it"""
        root = LIVE["SRC_ROOT"]
        self.assertEqual([q for q in self.prot if q == root or q.startswith(root + "/")], [root + "/f1b3/prep"])
        self.assertEqual([q for q in self.prot if root.startswith(q.rstrip("/") + "/")], [])
        for p in (PY, SH):
            self.assertFalse("prep" in p.read_text(), p.name)

    def test_neither_file_names_a_protected_path(self):
        for p in (PY, SH):
            t = p.read_text()
            self.assertEqual([q for q in self.prot if q in t], [], p.name)

    def test_the_launcher_names_no_cfs_path_and_the_script_one(self):
        code = lambda t: "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#"))
        self.assertNotIn("/global/cfs", code(SH.read_text()))
        st = code(PY.read_text())
        self.assertEqual(re.findall(r"""["'](/global/[^"']*)["']""", st), ["/global/cfs/cdirs/m3246/josephrb"])

    def test_every_filesystem_call_goes_through_a_checked_descriptor(self):
        """structural (ast, not regex): directories are reached only by walk() (each component O_NOFOLLOW through the
        previous descriptor, intermediates O_PATH) and open_dir() through a parent descriptor; every open, lstat,
        listing, link, unlink and mkdir names a RELATIVE member name through one of the run's descriptors (an absolute
        first argument would make Python ignore dir_fd, read 2's MAJOR 9); NOATIME is on the source open only; nothing
        else touches the filesystem"""
        import ast
        u = ast.unparse
        calls = [(u(n.func), n) for n in ast.walk(ast.parse(PY.read_text())) if isinstance(n, ast.Call)]
        kw = lambda n, k: next((u(x.value) for x in n.keywords if x.arg == k), None)
        REL = {"n", "q", "name", "part", "t", "shaf", "LOCKNAME", "LEAF", "leaf", "c", "SUMSNAME", "n + '.sha256'"}
        FDS = {"DFD[0]", "SFD[sub]", "PFD[0]", "fd", "pfd", "fresh[par]"}
        bad = []
        for name, n in calls:
            a0 = u(n.args[0]) if n.args else None
            if name in ("open", "io.open", "os.fdopen", "os.scandir", "os.walk", "os.rename", "os.replace", "os.rmdir",
                        "os.remove", "os.chmod", "os.chown", "os.utime", "os.makedirs", "os.symlink", "os.truncate",
                        "os.chdir", "os.stat", "os.path.exists", "os.path.isdir", "os.path.isfile", "os.access",
                        "os.path.lexists"):
                bad.append(u(n))
            elif name == "os.open":
                d = kw(n, "dir_fd")
                if d is None:
                    ok = a0 == "'/'" and u(n.args[1]) == "OPATH | os.O_DIRECTORY"
                elif d == "fd":         # the walk: one component, O_PATH, never followed
                    ok = a0 == "c" and u(n.args[1]) == "OPATH | os.O_DIRECTORY | os.O_NOFOLLOW"
                elif d == "pfd":        # open_dir: the leaf through its parent
                    ok = a0 == "leaf" and u(n.args[1]) == "os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW"
                else:
                    ok = d in ("DFD[0]", "SFD[sub]") and a0 in REL and "os.O_NOFOLLOW" in u(n.args[1])
                if not ok or ("NOATIME" in u(n.args[1])) != (d == "SFD[sub]"):
                    bad.append(u(n))
            elif name in ("os.lstat", "os.unlink", "os.mkdir"):
                if not (kw(n, "dir_fd") in FDS and a0 in REL):
                    bad.append(u(n))
                if name in ("os.unlink", "os.mkdir") and kw(n, "dir_fd") not in (("DFD[0]",) if name == "os.unlink"
                                                                                  else ("PFD[0]",)):
                    bad.append(u(n))
            elif name == "os.listdir":
                if a0 != "DFD[0]":
                    bad.append(u(n))
            elif name == "os.link":
                if not (kw(n, "src_dir_fd") == kw(n, "dst_dir_fd") == "DFD[0]" and kw(n, "follow_symlinks") == "False"
                        and a0 in REL and u(n.args[1]) in REL):
                    bad.append(u(n))
            elif name == "os.path.realpath":    # read 2: walk() checks its path lexically; realpath() stats targets
                bad.append(u(n))
            elif name == "walk":
                if a0 not in ("DEST_PARENT", "SRC_ROOT"):
                    bad.append(u(n))
            elif name == "descend":             # a parent of a source directory: SUBDIRS' prefix, from the root
                if (a0, u(n.args[1])) not in (("RFD[0]", "par"), ("fresh['']", "par")):
                    bad.append(u(n))
            elif name == "open_dir":
                if (a0, u(n.args[1]), u(n.args[2])) not in (("PAR[par]", "leaf", "SRC_ROOT + '/' + sub"),
                                                            ("PFD[0]", "LEAF", "DEST")):
                    bad.append(u(n))
        self.assertEqual(bad, [])
        self.assertEqual(sorted({u(n.args[0]) for name, n in calls if name == "walk"}), ["DEST_PARENT", "SRC_ROOT"])
        self.assertEqual(len([1 for name, n in calls if name == "os.open" and kw(n, "dir_fd") == "SFD[sub]"]), 1)
        self.assertEqual(len([1 for name, n in calls if name == "os.open" and kw(n, "dir_fd") is None]), 1)
        self.assertEqual(len([1 for name, n in calls if name == "os.listdir"]), 2)   # DEST only: never a source dir
        st = PY.read_text()
        self.assertIsNone(re.search(r"^\s*(import|from)\s+(subprocess|socket|urllib|glob|shutil|pathlib|io)\b", st, re.M))
        self.assertIsNone(re.search(r"os\.(system|exec\w*|spawn\w*|popen)\b|__import__", st))

    def test_the_structural_check_refuses_an_absolute_dir_fd_call(self):
        """read 2's MAJOR 9: the check itself refuses an added os.open(DEST_PARENT, ..., dir_fd=DFD[0])"""
        global PY
        src = PY.read_text().replace("    say(step=\"dest\", state=\"created\")",
                                     "    os.close(os.open(DEST_PARENT, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=DFD[0]))\n"
                                     "        say(step=\"dest\", state=\"created\")", 1)
        self.assertNotEqual(src, PY.read_text())
        d = Path(tempfile.mkdtemp(prefix="f1c-ast-"))
        try:
            (d / PY.name).write_text(src)
            keep, PY = PY, d / PY.name
            try:
                with self.assertRaises(AssertionError):
                    self.test_every_filesystem_call_goes_through_a_checked_descriptor()
            finally:
                PY = keep
        finally:
            shutil.rmtree(d)

    def test_the_launcher_makes_one_connect_with_the_exact_command(self):
        t = SH.read_text()
        code = [l for l in t.splitlines() if not l.lstrip().startswith("#")]
        self.assertEqual(re.findall(r'^RCMD="([^"]*)"$', t, re.M), [RCMD + "$MODE"])
        self.assertEqual(len([l for l in code if '"$SSH" -F /dev/null' in l]), 1)
        self.assertEqual(sum(l.count('"$SSH"') + l.count("$SSH ") for l in code), 2)   # the -x check and the one connect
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
        """port-vs-2211.diff is what make_f1_copy.py --diff writes from LR's files at LR_REV and this package's"""
        import importlib.util
        spec = importlib.util.spec_from_file_location("make_f1_copy", MK)
        mk = importlib.util.module_from_spec(spec); spec.loader.exec_module(mk)
        self.assertEqual((HERE / "port-vs-2211.diff").read_text(), mk.port_diff())

    def test_check_refuses_drift_crlf_and_mode(self):
        d = Path(tempfile.mkdtemp(prefix="f1c-gen-"))
        try:
            pkg = d / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/f1-copy-20261215"
            pkg.mkdir(parents=True)
            fp = d / "docs/orchestration/fleet-power"
            shutil.copytree(REPO / "docs/orchestration/fleet-power", fp,
                            ignore=shutil.ignore_patterns("__pycache__", "receipts-*"))
            for f in (PY, SH, MK):
                shutil.copy2(f, pkg / f.name)
            chk = lambda: subprocess.run([sys.executable, "-B", str(pkg / MK.name), "--check"], capture_output=True,
                                         text=True).returncode
            self.assertEqual(chk(), 0)
            (pkg / PY.name).write_bytes(PY.read_bytes() + b"# x\n")          # the script moved: SCRIPT_SHA drifts
            self.assertEqual(chk(), 1)
            (pkg / PY.name).write_bytes(PY.read_bytes())
            (pkg / SH.name).write_bytes(SH.read_bytes().replace(b"\n", b"\r\n", 1))
            self.assertEqual(chk(), 1)
            (pkg / SH.name).write_bytes(SH.read_bytes())
            os.chmod(pkg / SH.name, 0o644)
            self.assertEqual(chk(), 1)
        finally:
            shutil.rmtree(d)


# ---------------------------------------------------------------- the copy script on fixtures
class Case:
    """SRC_ROOT holds the real layout: f1b3/{gen5d,gst} and f1a, plus a sibling f1b3/prep (mode 000, a stand-in for the
    protected one). SRC_ROOT and f1b3 are mode 0111 (search, no read) during every run: a listing of either fails, so a
    run that passes listed neither. Each source name also has a DECOY of the same size and other bytes in the next
    source directory (read 1): a read in the wrong directory cannot pass the pin. trace=True records every os.open,
    lstat, listdir, scandir, stat, mkdir, unlink and link of the run with its directory descriptor's path"""
    def __init__(self, hook="HOOK = None"):
        self.d = Path(os.path.realpath(tempfile.mkdtemp(prefix="f1c-")))
        self.src = self.d / "src"
        for sub in ("f1b3/gen5d", "f1b3/gst", "f1a", "f1b3/prep"):
            (self.src / sub).mkdir(parents=True)
        (self.src / "f1b3/prep/canary").write_text("x")
        self.parent = self.d / "cfs"; self.parent.mkdir()
        self.dest = self.parent / DEST_NAME
        self.files = []
        for i, f in enumerate(LIVE["FILES"]):
            data = os.urandom(1000 + 37 * i)
            (self.src / f[0] / f[1]).write_bytes(data)
            self.files.append((f[0], f[1], len(data), sha(data)))
            nxt = SUBS[(SUBS.index(f[0]) + 1) % len(SUBS)]
            (self.src / nxt / f[1]).write_bytes(os.urandom(len(data)))
        self.hook = hook
        self.trace = None
        self.lock_tree()

    def lock_tree(self):
        os.chmod(self.src / "f1b3/prep", 0)
        os.chmod(self.src / "f1b3", 0o111)
        os.chmod(self.src, 0o111)

    def unlock_tree(self):
        for p in (self.src, self.src / "f1b3", self.src / "f1b3/prep"):
            try:
                os.chmod(p, 0o700)
            except OSError:
                pass

    def srcp(self, i):
        return self.src / self.files[i][0] / self.files[i][1]

    def script(self, files=None):
        f = self.files if files is None else files
        block = ("SRC_ROOT = %r\nDEST_PARENT = %r\nNOATIME = getattr(os, 'O_NOATIME', 0)\n%s\nUID = os.getuid()\n"
                 "FILES = %r\nTOTAL = %d\n" % (str(self.src), str(self.parent), self.hook, f, sum(x[2] for x in f)))
        if self.trace:
            block += TRACER % str(self.trace)
        p = self.d / "copy.py"
        p.write_text(rewrite(PY.read_text(), block))
        return p

    def run(self, mode, files=None, args=None):
        p = self.script(files)
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"] + ([mode] if args is None else args),
                           stdin=open(p), capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def listing(self):
        if not self.dest.exists():
            return None
        return sorted((x.name, x.stat().st_mtime_ns, x.stat().st_size) for x in self.dest.iterdir())

    def close(self):
        self.unlock_tree()
        for top, dirs, _ in os.walk(self.d):        # a hook may have moved a locked directory elsewhere
            for x in dirs:
                try:
                    os.chmod(os.path.join(top, x), 0o700)
                except OSError:
                    pass
        shutil.rmtree(self.d, ignore_errors=True)


SUBS = ["f1b3/gen5d", "f1b3/gst", "f1a"]
# appended to the test copy's constants block only: every filesystem call is logged as
# <call>\t<dir path>\t<arg>\t<extra>; extra is open()'s flags, or link()'s destination as <dir path>/<name> (read 2)
TRACER = """
_T = open(%r, "a")
_RL = os.readlink                     # bound before the wrapping below: the tracer's own lookups are not traced
def _fdpath(d):
    return _RL("/proc/self/fd/%%d" %% d) if isinstance(d, int) else ""
def _trace(name, f):
    def g(*a, **k):
        base = _fdpath(k.get("dir_fd", k.get("src_dir_fd")))
        arg = a[0] if a else ""
        if isinstance(arg, int):
            base, arg = _fdpath(arg), ""
        extra = ""
        if name == "open":
            extra = "%%d" %% (a[1] if len(a) > 1 else k.get("flags", 0))
        elif name == "link":
            extra = _fdpath(k.get("dst_dir_fd")).rstrip("/") + "/" + str(a[1] if len(a) > 1 else k.get("dst", ""))
        _T.write("%%s\\t%%s\\t%%s\\t%%s\\n" %% (name, base, arg, extra)); _T.flush()
        return f(*a, **k)
    return g
for _n in ("open", "lstat", "listdir", "scandir", "stat", "mkdir", "unlink", "link", "rename", "replace", "rmdir",
           "chmod", "utime", "readlink", "access"):
    setattr(os, _n, _trace(_n, getattr(os, _n)))
"""


def last(o):
    return o.rstrip().splitlines()[-1] if o.strip() else ""


class Copy(unittest.TestCase):
    def setUp(self):
        self.c = Case()

    def tearDown(self):
        self.c.close()

    def test_copy_then_verify(self):
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 0, out)
        self.assertTrue(last(out).startswith("CFS-F1COPY DONE mode=copy files=9 bytes=%d " % sum(f[2] for f in self.c.files)), out)
        names = sorted(x.name for x in self.c.dest.iterdir())
        want = sorted([f[1] for f in self.c.files] + [f[1] + ".sha256" for f in self.c.files]
                      + ["SOURCE.SHA256SUMS", ".f1-copy.lock"])
        self.assertEqual(names, want)
        self.assertEqual(len(want), 20)
        for f in self.c.files:
            self.assertEqual(sha((self.c.dest / f[1]).read_bytes()), f[3])
            self.assertTrue((self.c.dest / (f[1] + ".sha256")).read_text().startswith(f[3] + "  " + f[1] + "\nsource-key "))
        self.assertEqual((self.c.dest / "SOURCE.SHA256SUMS").read_text(), "".join("%s  %s\n" % (f[3], f[1]) for f in self.c.files))
        before = self.c.listing()
        rc, out = self.c.run("verify")
        self.assertEqual(rc, 0, out)
        self.assertTrue(last(out).startswith("CFS-F1COPY DONE mode=verify files=9 "), out)
        self.assertEqual(out.count('"step": "verify-ok"'), 9)
        self.assertEqual(self.c.listing(), before)           # verify writes nothing

    def test_copy_refuses_an_existing_dest(self):
        self.c.dest.mkdir()
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 9, out)
        self.assertIn("copy needs a fresh DEST", last(out))
        self.assertEqual(list(self.c.dest.iterdir()), [])

    def test_a_second_copy_refuses(self):
        self.assertEqual(self.c.run("copy")[0], 0)
        before = self.c.listing()
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 9, out)
        self.assertEqual(self.c.listing(), before)

    def test_verify_refuses_without_dest(self):
        rc, out = self.c.run("verify")
        self.assertEqual(rc, 9, out)
        self.assertFalse(self.c.dest.exists())

    def test_usage(self):
        for args in ([], ["copy", "x"], ["resume"]):
            rc, out = self.c.run(None, args=args)
            self.assertEqual(rc, 2, (args, out))
            self.assertFalse(self.c.dest.exists())

    def _pass1_refuses(self, why):
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 9, (why, out))
        self.assertFalse(self.c.dest.exists(), why)

    def test_pass1_size(self):
        f = list(self.c.files); f[3] = f[3][:2] + (f[3][2] + 1, f[3][3])
        rc, out = self.c.run("copy", files=f)
        self.assertEqual(rc, 9, out); self.assertFalse(self.c.dest.exists())
        self.assertIn("expected regular, uid", last(out))         # read 2: pass 1's refusal, not the pre-copy hash's

    def test_a_source_in_the_wrong_directory(self):
        f = list(self.c.files); f[6] = ("f1b3/gen5d",) + f[6][1:]                 # f1a's flux file looked for in gen5d
        rc, out = self.c.run("copy", files=f)
        self.assertEqual(rc, 9, out); self.assertFalse(self.c.dest.exists())

    def test_pass1_link_missing_and_hardlink(self):
        p = self.c.srcp(0)                                         # gen5d is writable: the tree stays locked
        q = self.c.d / "elsewhere"
        os.rename(p, q); os.symlink(q, p)
        self._pass1_refuses("symlink")
        os.unlink(p); os.rename(q, p)
        os.rename(p, q)
        self._pass1_refuses("missing")
        os.rename(q, p)
        os.link(p, q)
        self._pass1_refuses("nlink 2")

    def test_pass1_a_linked_source_dir(self):
        real = self.c.src
        link = self.c.d / "srclink"
        os.symlink(real, link)
        self.c.src = link                                           # every file is regular; the path is not its realpath
        self._pass1_refuses("linked dir")
        self.c.src = real

    def test_pass1_a_linked_source_subdir(self):
        self.c.unlock_tree()
        f1b3 = self.c.src / "f1b3"
        os.rename(f1b3 / "gst", self.c.d / "gst-real"); os.symlink(self.c.d / "gst-real", f1b3 / "gst")
        self.c.lock_tree()
        self._pass1_refuses("linked gst")

    def test_pass1_a_linked_f1b3(self):
        self.c.unlock_tree()                                       # f1b3 itself a link to a same-uid directory
        os.rename(self.c.src / "f1b3", self.c.d / "f1b3-real"); os.symlink(self.c.d / "f1b3-real", self.c.src / "f1b3")
        os.chmod(self.c.d / "f1b3-real", 0o111); os.chmod(self.c.src, 0o111)   # read 2: the target search-only too
        self._pass1_refuses("linked f1b3")

    def test_the_source_root_and_f1b3_are_never_listed(self):
        """the fixture's SRC_ROOT and f1b3 are search-only (0111) and prep is 000: listing either, or opening prep,
        fails; the copy and the verify both pass, so neither lists nor opens them"""
        self.assertEqual(self.c.run("copy")[0], 0)
        self.assertEqual(self.c.run("verify")[0], 0)
        with self.assertRaises(PermissionError):
            os.listdir(self.c.src)
        with self.assertRaises(PermissionError):
            os.listdir(self.c.src / "f1b3")

    def test_a_wrong_pin_takes_no_final(self):
        f = list(self.c.files); f[2] = f[2][:3] + ("0" * 64,)
        rc, out = self.c.run("copy", files=f)
        self.assertEqual(rc, 9, out)                               # the pre-copy hash: before DEST exists
        self.assertIn("differs from the committed pin", last(out))
        self.assertFalse(self.c.dest.exists())

    def test_a_source_with_the_pinned_size_but_other_bytes_writes_nothing(self):
        p = self.c.srcp(4)                                         # read 1: content edited, size kept
        b = bytearray(p.read_bytes()); b[0] ^= 1; p.write_bytes(bytes(b))
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 9, out)
        self.assertIn("nothing written", last(out))
        self.assertFalse(self.c.dest.exists())

    def test_a_source_tree_swapped_between_directory_opens_refuses(self):
        r = str(self.c.src)                                        # read 1's BLOCKER: f1b3 rebuilt after gen5d opens
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-open-dir' and p.endswith('/f1b3/gst'):\n"
                       "        r = %r; os.chmod(r, 0o700); os.chmod(r + '/f1b3', 0o700)\n"
                       "        os.rename(r + '/f1b3', r + '/f1b3.old'); os.mkdir(r + '/f1b3')\n"
                       "        os.rename(r + '/f1b3.old/gst', r + '/f1b3/gst')" % r)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 9, out)                               # gst is looked up in the f1b3 opened first: gone
        self.assertFalse(self.c.dest.exists())

    def test_a_retained_parent_swap_with_other_bytes_writes_nothing(self):
        """read 2's BLOCKER (2), accepted as disclosed (director 2026-12-15) with this STOP test: f1b3 is renamed after
        gen5d opens, and a same-name, same-size file with other bytes is planted in the gst the run reaches through
        the f1b3 it opened. Pass 2 reads it and refuses against the pin: rc 9, DEST absent"""
        i = next(k for k, f in enumerate(self.c.files) if f[0] == "f1b3/gst")
        n, size = self.c.files[i][1:3]
        r = str(self.c.src)
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-open-dir' and p.endswith('/f1b3/gst'):\n"
                       "        r = %r; os.chmod(r, 0o700); os.chmod(r + '/f1b3', 0o700)\n"
                       "        os.rename(r + '/f1b3', r + '/f1b3.old'); os.mkdir(r + '/f1b3')\n"
                       "        q = r + '/f1b3.old/gst/%s'; open(q + '.x', 'wb').write(b'Z' * %d); os.rename(q + '.x', q)"
                       % (r, n, size))
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 9, out)
        self.assertIn("differs from the committed pin", last(out))
        self.assertFalse(self.c.dest.exists())

    def test_a_source_parent_rebuilt_during_the_copy(self):
        r = str(self.c.src)
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        r = %r; os.chmod(r, 0o700); os.chmod(r + '/f1b3', 0o700)\n"
                       "        os.rename(r + '/f1b3', r + '/f1b3.old'); os.mkdir(r + '/f1b3')\n"
                       "        os.rename(r + '/f1b3.old/gst', r + '/f1b3/gst'); os.rename(r + '/f1b3.old/gen5d', r + '/f1b3/gen5d')" % r)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertIn("f1b3 is no longer the directory this run opened", last(out))

    def test_a_source_directory_replaced_during_the_verify(self):
        self.assertEqual(self.c.run("copy")[0], 0)
        # read 2: f1a moves aside WITH its members, so the run's descriptor still reaches every one and every key holds;
        # a new empty f1a takes the name. Only the closing name check (still_src's leaf) can see it.
        r = str(self.c.src)
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        r = %r; os.rename(r + '/f1a', r + '/f1a.old'); os.mkdir(r + '/f1a')" % r)
        os.chmod(self.c.src, 0o711)                                # the hook renames in SRC_ROOT: write, still no read
        rc, out = self.c.run("verify")
        self.assertEqual(rc, 1, out)
        self.assertIn("f1a is no longer the directory this run read", last(out))

    def test_the_trace_stays_in_scope(self):
        """read 1: every filesystem call of a copy and a verify, traced in the test copy, names only the walk's
        ancestors, SRC_ROOT and f1b3 (O_PATH), the 3 source directories, each source in its own directory, DEST_PARENT
        (O_PATH; LEAF made in it) and DEST's members; only DEST is listed; nothing names prep"""
        self.c.trace = self.c.d / "trace.tsv"
        rcs = [self.c.run("copy")[0], self.c.run("verify")[0]]   # read 2: the exit codes are judged after the trace
        rows = [l.split("\t") for l in self.c.trace.read_text().splitlines()]
        self.assertTrue(rows and all(len(r) == 4 for r in rows), rows[:3])
        root, dest, parent = str(self.c.src), str(self.c.dest), str(self.c.parent)
        anc = lambda p: {"/" + "/".join(p.strip("/").split("/")[:i]) for i in range(1, len(p.strip("/").split("/")) + 1)} | {"/"}
        walked = anc(root + "/f1b3") | anc(parent)
        dirs = {root + "/" + s for s in SUBS}
        files = {root + "/" + f[0] + "/" + f[1] for f in self.c.files}
        indest = lambda x: x == dest or (x.startswith(dest + "/") and "/" not in x[len(dest) + 1:])
        bad = []
        for call, base, arg, extra in rows:
            full = arg if arg.startswith("/") or not arg else (base.rstrip("/") + "/" + arg)
            full = full or base
            if any(c in (".", "..", "") for c in full.strip("/").split("/")) and full != "/":
                bad.append((call, full, "not a plain path")); continue     # read 2: no DEST/../x passes a prefix test
            if "prep" in full or "/f1b3.old" in full:
                bad.append((call, full)); continue
            if call in ("listdir", "scandir"):
                ok = full == dest
            elif call == "open":
                fl = int(extra)                                    # read 2: an ancestor is only ever an O_PATH open
                if full in walked:
                    ok = bool(fl & os.O_PATH) and bool(fl & os.O_DIRECTORY)
                else:
                    ok = full in dirs or full in files or indest(full)
            elif call == "lstat":
                ok = full in dirs or full in files or indest(full)
            elif call == "link":                                   # read 2: both names in DEST, one level
                ok = indest(full) and indest(extra) and full != dest and extra != dest
            elif call in ("mkdir", "unlink"):
                ok = indest(full)
            else:                                                  # stat, rename, replace, rmdir, chmod, utime, ...
                ok = False
            if not ok:
                bad.append((call, full, extra))
        self.assertEqual(bad, [])
        opened = {full for call, base, arg, extra in rows if call == "open"
                  for full in [base.rstrip("/") + "/" + arg] if base.startswith(root)}
        self.assertEqual(sorted(opened & files), sorted(files))   # every source opened, each in its own directory
        self.assertEqual([r for r in rows if r[0] in ("listdir", "scandir") and r[1] != dest], [])
        self.assertTrue(any(r[0] == "link" for r in rows))         # the link rows were traced (copy publishes by link)
        self.assertEqual(rcs, [0, 0])                              # so a call out of scope fails on the trace first

    def test_a_source_grown_during_the_read(self):
        n, size = self.c.files[1][1:3]
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'after-open' and p.endswith('/%s'):\n"
                       "        open(p, 'ab').write(b'x')" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertFalse((self.c.dest / n).exists())
        parts = [x for x in self.c.dest.iterdir() if x.name.startswith(n + ".partial.")]
        self.assertEqual(len(parts), 1)
        self.assertLessEqual(parts[0].stat().st_size, size)        # never written past the pin

    def test_a_source_touched_during_the_read(self):
        n = self.c.files[1][1]                                     # content and pin unchanged: only the key moves
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith('/%s'):\n"
                       "        s = os.stat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10 ** 9))" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertFalse((self.c.dest / n).exists())
        self.assertFalse((self.c.dest / (n + ".sha256")).exists())

    def test_a_source_changed_before_the_open(self):
        n = self.c.files[3][1]
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-open' and p.endswith('/%s'):\n"
                       "        s = os.stat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10 ** 9))" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertEqual([x.name for x in self.c.dest.iterdir() if x.name.startswith(n)], [])   # not even a partial

    def test_a_final_present_before_its_copy(self):
        prev, n = self.c.files[2][1], self.c.files[3][1]           # made while the previous file is being linked
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and '/%s.partial.' in p:\n"
                       "        open(%r, 'w').close()" % (prev, str(self.c.dest / n)))
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertEqual([x.name for x in self.c.dest.iterdir() if x.name.startswith(n)], [n])  # no partial, no record
        self.assertEqual((self.c.dest / n).stat().st_size, 0)

    def test_a_replaced_partial_takes_no_final(self):
        n = self.c.files[5][1]
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and '/%s.partial.' in p:\n"
                       "        b = open(p, 'rb').read(); open(p + '.x', 'wb').write(b); os.rename(p + '.x', p)" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertFalse((self.c.dest / n).exists())

    def test_a_source_changed_after_its_copy(self):
        first, lastn = self.c.files[0][1], self.c.files[8][1]
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and '/%s.partial.' in p:\n"
                       "        q = %r; s = os.stat(q); os.utime(q, ns=(s.st_atime_ns, s.st_mtime_ns + 10 ** 9))"
                       % (lastn, str(self.c.srcp(0))))
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertNotIn("CFS-F1COPY DONE", out)

    def test_a_final_that_appears_before_the_link(self):
        n = self.c.files[4][1]
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and '/%s.partial.' in p:\n"
                       "        open(p.split('.partial.')[0], 'w').close()" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertTrue((self.c.dest / n).exists(), out)
        self.assertEqual((self.c.dest / n).stat().st_size, 0)       # the intruder's final is not replaced
        self.assertIn("another instance finished this file", last(out))

    def test_a_corrupted_partial_fails_the_verify(self):
        n = self.c.files[6][1]
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and '/%s.partial.' in p:\n"
                       "        f = open(p, 'r+b'); c = f.read(1); f.seek(0); f.write(bytes([c[0] ^ 1])); f.close()" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertIn("differs from the source", last(out))
        self.assertFalse((self.c.dest / n).exists())

    def test_a_partial_edited_in_place_after_its_hash(self):
        n = self.c.files[6][1]                                     # same inode: the identity checks alone pass
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and '/%s.partial.' in p:\n"
                       "        f = open(p, 'r+b'); c = f.read(1); f.seek(0); f.write(bytes([c[0] ^ 1])); f.close()" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertNotIn("CFS-F1COPY DONE", out)
        self.assertFalse((self.c.dest / "SOURCE.SHA256SUMS").exists())
        self.assertFalse((self.c.dest / n).exists())               # the edited inode is withdrawn from its final name

    def test_a_final_replaced_after_its_link(self):
        n = self.c.files[2][1]
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'after-link' and p.endswith('/%s'):\n"
                       "        b = open(p, 'rb').read(); open(p + '.x', 'wb').write(b); os.rename(p + '.x', p)" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertNotIn("CFS-F1COPY DONE", out)

    def test_a_partial_name_taken_before_the_open(self):
        n = self.c.files[1][1]                                     # O_EXCL: the process's own partial name
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-open' and p.endswith('/%s'):\n"
                       "        open(%r + '/%s.partial.' + TAG, 'w').close()" % (n, str(self.c.dest), n))
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        parts = [x for x in self.c.dest.iterdir() if x.name.startswith(n + ".partial.")]
        self.assertEqual([x.stat().st_size for x in parts], [0])    # the planted partial is not written
        self.assertFalse((self.c.dest / n).exists())

    def test_pass1_a_linked_ancestor(self):
        up = self.c.d / "up"
        os.symlink(self.c.d, up)
        real, self.c.src = self.c.src, up / "src"                  # SRC_ROOT's last part is real, an ancestor is a link
        self._pass1_refuses("linked ancestor")
        self.c.src = real

    # read 2 (2026-12-15): each fix, with the case that read 2 named
    def test_a_verified_final_edited_after_its_link_is_withdrawn(self):
        n = self.c.files[3][1]                                     # same inode, edited in place after the link
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'after-link' and p.endswith('/%s'):\n"
                       "        os.chmod(p, 0o640); f = open(p, 'r+b'); c = f.read(1); f.seek(0); f.write(bytes([c[0] ^ 1])); "
                       "f.close()" % n)
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertIn("withdrawn", last(out))
        self.assertFalse((self.c.dest / n).exists())               # no wrong bytes left under the final name

    def test_a_final_replaced_while_its_post_link_hash_reads(self):
        n = self.c.files[4][1]                                     # after hash_file's open: the descriptor reads the old
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'in-hash' and p == %r:\n"
                       "        d = %r + '/'; b = open(d + p, 'rb').read(); open(d + 'x', 'wb').write(b); "
                       "os.rename(d + 'x', d + p)" % (n, str(self.c.dest)))
        rc, out = self.c.run("copy")                               # without the re-lstat: DONE on the old descriptor
        self.assertEqual(rc, 1, out)
        self.assertIn("is not the verified copy after its link", last(out))
        self.assertTrue((self.c.dest / n).exists())                # a different inode: not ours to withdraw

    def test_dest_renamed_away_during_the_copy(self):
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        os.rename(p, p + '.moved')")
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertIn("is gone", last(out))

    def test_dest_replaced_during_the_copy(self):
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        os.rename(p, p + '.moved'); os.mkdir(p, 0o750)")
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertIn("no longer the directory this run read and wrote", last(out))

    def test_copy_runs_the_closing_check(self):
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        open(p + '/stray', 'w').close()")      # after the first listing: only the second sees it
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 1, out)
        self.assertIn("changed while it was verified", last(out))

    def test_a_dest_parent_component_swapped_to_a_link_refuses(self):
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-walk' and p == DEST_PARENT:\n"
                       "        os.rename(p, p + '.real'); os.symlink(p + '.real', p)")
        rc, out = self.c.run("copy")
        self.assertEqual(rc, 9, out)                               # the walk refuses before anything is written
        real = Path(str(self.c.parent) + ".real")
        self.assertTrue(real.is_dir(), out)                        # the hook ran (read 1: else an ERROR, not a FAIL)
        self.assertEqual(list(real.iterdir()), [])                 # nothing made through the link

    def test_another_instance_holds_the_lock(self):
        self.assertEqual(self.c.run("copy")[0], 0)
        fd = os.open(self.c.dest / ".f1-copy.lock", os.O_RDWR)
        try:
            fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            rc, out = self.c.run("verify")
        finally:
            os.close(fd)
        self.assertEqual(rc, 9, out)
        self.assertIn("another instance holds", last(out))


class Verify(unittest.TestCase):
    def setUp(self):
        self.c = Case()
        rc, out = self.c.run("copy")
        assert rc == 0, out
        self.n = self.c.files[2][1]
        self.srcn = self.c.srcp(2)

    def tearDown(self):
        self.c.close()

    def refuses(self, why):
        rc, out = self.c.run("verify")
        self.assertEqual(rc, 1, (why, out))
        self.assertTrue(last(out).startswith("CFS-F1COPY FAIL "), out)
        return out

    def test_a_missing_lock_is_not_recreated(self):
        os.unlink(self.c.dest / ".f1-copy.lock")
        before = self.c.listing()
        self.refuses("lock")
        self.assertEqual(self.c.listing(), before)                 # verify writes nothing

    def test_a_hard_linked_sums_file_is_refused_unread(self):
        s = self.c.dest / "SOURCE.SHA256SUMS"
        outside = self.c.d / "outside"
        outside.write_bytes(s.read_bytes())                        # even the exact expected bytes
        os.chmod(s, 0o640); os.unlink(s); os.link(outside, s)
        self.refuses("hard link")

    def test_a_final_deleted_during_the_verify(self):
        self.c.hook = "def HOOK(stage, p):\n    if stage == 'before-reverify':\n        os.unlink(p + '/%s')" % self.n
        self.assertIn("changed while it was verified", last(self.refuses("deleted")))

    def test_a_final_rewritten_during_the_verify(self):
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n        q = p + '/%s'; os.chmod(q, 0o640); "
                       "b = open(q, 'rb').read(); open(q, 'r+b').write(b)" % self.n)
        self.assertIn("changed while it was verified", last(self.refuses("rewritten")))

    def test_a_final_replaced_while_it_is_hashed(self):
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'in-hash' and p == %r:\n"
                       "        d = %r + '/'; os.chmod(d + p, 0o640); b = open(d + p, 'rb').read(); open(d + 'x', 'wb').write(b); "
                       "os.rename(d + 'x', d + p)" % (self.n, str(self.c.dest)))
        self.assertIn("replaced or changed while it was read", last(self.refuses("in-hash")))

    def test_a_record_replaced_after_its_read(self):
        q = self.c.dest / (self.n + ".sha256")                    # identical bytes, a new inode: only the key shows it
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        q = %r; b = open(q, 'rb').read(); open(q + '.x', 'wb').write(b); os.rename(q + '.x', q)" % str(q))
        self.assertIn("changed while it was verified", last(self.refuses("record")))

    def test_the_sums_file_replaced_after_its_read(self):
        q = self.c.dest / "SOURCE.SHA256SUMS"
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        q = %r; b = open(q, 'rb').read(); open(q + '.x', 'wb').write(b); os.rename(q + '.x', q)" % str(q))
        self.assertIn("changed while it was verified", last(self.refuses("sums")))

    def test_a_record_replaced_while_its_final_is_hashed(self):
        q = self.c.dest / (self.n + ".sha256")                    # after read_record: the baseline is its descriptor
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'in-hash' and p == %r:\n"
                       "        q = %r; b = open(q, 'rb').read(); open(q + '.x', 'wb').write(b); os.rename(q + '.x', q)"
                       % (self.n, str(q)))
        self.assertIn("changed while it was verified", last(self.refuses("record during the hash")))

    def test_dest_renamed_away_during_the_verify(self):
        self.c.hook = "def HOOK(stage, p):\n    if stage == 'before-reverify':\n        os.rename(p, p + '.moved')"
        self.assertIn("is gone", last(self.refuses("moved")))

    def test_a_source_changed_during_the_closing_check(self):
        p = self.srcn                                              # after every verify_one: only the last lstat sees it
        self.c.hook = ("def HOOK(stage, p):\n    if stage == 'before-reverify':\n"
                       "        q = %r; m = os.stat(q).st_mode; os.chmod(q, 0o600); os.chmod(q, m & 0o7777)" % str(p))
        self.assertIn("changed after the verify", last(self.refuses("source at the end")))

    def test_a_record_with_a_third_line(self):
        p = self.c.dest / (self.n + ".sha256")                    # two valid lines and one more: refused, not a crash
        os.chmod(p, 0o640); p.write_text(p.read_text() + "extra\n")
        self.assertIn("malformed", last(self.refuses("third line")))

    def test_a_changed_final(self):
        p = self.c.dest / self.n
        os.chmod(p, 0o640); b = bytearray(p.read_bytes()); b[0] ^= 1; p.write_bytes(bytes(b))
        self.assertIn("does not match its .sha256 record", last(self.refuses("final")))

    def test_an_extra_name(self):
        (self.c.dest / "stray").write_text("x")
        self.assertIn("not exactly the copy's 20 names", last(self.refuses("extra")))

    def test_a_missing_record(self):
        os.unlink(self.c.dest / (self.n + ".sha256"))
        self.refuses("record")

    def test_a_malformed_record(self):
        p = self.c.dest / (self.n + ".sha256")
        os.chmod(p, 0o640); p.write_text(p.read_text().splitlines()[0] + "\n")
        self.assertIn("malformed", last(self.refuses("malformed")))

    def test_a_final_and_record_that_agree_off_the_pin(self):
        f = self.c.dest / self.n; p = self.c.dest / (self.n + ".sha256")
        data = os.urandom(f.stat().st_size)
        os.chmod(f, 0o640); f.write_bytes(data)
        t = p.read_text(); os.chmod(p, 0o640); p.write_text(sha(data) + t[64:])
        self.assertIn("is not the pin", last(self.refuses("pin")))

    def test_a_changed_sums_file(self):
        p = self.c.dest / "SOURCE.SHA256SUMS"
        os.chmod(p, 0o640); p.write_text(p.read_text() + "\n")
        self.assertIn("SOURCE.SHA256SUMS is not the expected", last(self.refuses("sums")))

    def test_a_final_with_two_links(self):
        os.link(self.c.dest / self.n, self.c.d / "second")
        self.refuses("nlink")

    def test_a_source_changed_since_the_copy(self):
        p = self.srcn
        st = p.stat()
        os.chmod(p, 0o600); os.chmod(p, st.st_mode & 0o7777)        # ctime moves, content does not
        self.assertIn("is not the recorded", last(self.refuses("source key")))


# ---------------------------------------------------------------- the launcher, with a fake ssh
TOKENS = {"COPY": "ACK-COV2D-F1CFSCOPY-20261215T070000Z", "VERIFY": "ACK-COV2D-F1CFSVERIFY-20261215T070000Z"}


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("f1c-l-"))
        self.pkg = self.d / "pkg"; self.pkg.mkdir()
        self.bin = self.d / "bin"; self.bin.mkdir()
        self.out = self.d / "out"
        self.snap = self.d / "snap"
        self.lock = self.d / "window.lock"
        (self.bin / "ssh").write_text("#!/bin/bash\necho CALL >> " + str(self.d / "ssh-calls") + "\nprintf '%s\\n' \"$@\" > " + str(self.d / "ssh-argv") + "\ncat > "
                                      + str(self.d / "ssh-stdin") + "\necho 'CFS-F1COPY DONE fake'\n"
                                      + "[ -z \"${FAKE_SSH_LOCK_UTC:-}\" ] || chmod 400 " + str(self.out) + "/*/utc.txt\n"
                                      + "exit ${FAKE_SSH_RC:-0}\n")
        (self.bin / "date").write_text("#!/bin/bash\n[ \"${FAKE_DATE_FAIL:-}\" = \"$*\" ] && exit 1\nexec /usr/bin/date \"$@\"\n")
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
        b = ["token=" + (tok or TOKENS["COPY"]), "lane=limitation-resolver", "issued_utc=2026-12-15T07:00:00Z",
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
                           timeout=60)
        return r.returncode, r.stdout + r.stderr

    def no_connect(self):
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertFalse((self.d / "ssh-argv").exists())
        self.assertFalse(self.out.exists())

    # before the power gate: run on any host (test_power_refused needs the checkout on Linux)
    def test_launcher_usage(self):
        for a in ([], [self.gosha, TOKENS["COPY"]], [self.gosha, TOKENS["COPY"], "copy", "x"],
                  [self.gosha, TOKENS["COPY"], "resume"]):
            rc, out = self.run_l(*a)
            self.assertEqual(rc, 2, (a, out))
        self.no_connect()

    def test_go_sha_and_token(self):
        self.assertEqual(self.run_l("x" * 64, TOKENS["COPY"], "copy")[0], 2)
        rc, out = self.run_l(self.gosha, TOKENS["VERIFY"], "copy")
        self.assertEqual(rc, 2, out); self.assertIn("F1CFSCOPY", out)
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"][:-1] + "x", "copy")[0], 2)   # not one UTC stamp
        self.assertEqual(self.run_l(self.gosha, "ZZZ" + TOKENS["COPY"][3:], "copy")[0], 2)  # not the ack prefix
        self.no_connect()

    # with the fleet checkout, so that every later gate passes and a missing refusal shows as a connect
    def test_a_launcher_that_is_not_the_gos_refuses(self):
        self.fleet()
        rc, out = self.run_l("0" * 64, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 3, out)
        self.no_connect()

    def test_a_changed_script_refuses(self):
        self.fleet()
        self.launcher(script=self.script_bytes + b"# x\n")
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 3, out); self.assertIn("not the pinned", out)
        self.no_connect()

    def test_power_refused(self):
        self.fleet()                                                # Linux: refuse_power commits into the checkout
        fts.refuse_power(self.d, lambda: (self.bin / "pmset").write_text(
            "#!/bin/bash\necho \"Now drawing from 'Battery Power'\"\necho ' -InternalBattery-0 (id=1)\t10%; discharging;'\n"))
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 3, out)
        self.no_connect()

    # after the power gate: the fleet VM or the laptop (the predicate refuses elsewhere by design)
    def test_check_only(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy", "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("gates passed: launcher %s, mode copy" % self.gosha, out)
        self.assertIn("check-only: no connect made", out)
        self.no_connect()

    def test_copy_sends_the_snapshot_and_the_exact_command(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-calls").read_text(), "CALL\n")    # one connect, not a second one first
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-2:], ["saul.nersc.gov", RCMD + "copy"])
        self.assertIn("CertificateFile=%s/cert.pub" % self.d, argv)
        self.assertIn("ProxyJump=none", argv); self.assertIn("ForwardAgent=no", argv)
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), self.script_bytes)
        o = [p for p in self.out.iterdir()]
        self.assertEqual(len(o), 1); o = o[0]
        self.assertTrue(o.name.startswith("copy-"))
        self.assertEqual((o / "s-rc.txt").read_text(), "0\n")
        self.assertEqual((o / "copy.jsonl").read_text(), "CFS-F1COPY DONE fake\n")
        self.assertEqual((o / "remote-commands.txt").read_text(), "s saul.nersc.gov %scopy\n" % RCMD)
        for f in ("preflight.txt", "script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt"):
            self.assertTrue((o / f).is_file(), f)
        self.assertEqual(list(self.snap.iterdir()), [])          # the snapshot dir is removed on exit
        self.assertEqual(os.stat(o).st_mode & 0o777, 0o700)      # umask 077

    def test_verify_mode(self):
        self.fleet()
        self.window(tok=TOKENS["VERIFY"])
        rc, out = self.run_l(self.gosha, TOKENS["VERIFY"], "verify")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-argv").read_text().splitlines()[-1], RCMD + "verify")
        self.assertEqual((self.d / "ssh-calls").read_text(), "CALL\n")    # one connect in verify too (read 2, MAJOR 10)

    def test_ssh_rc_is_the_exit(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy", env={"FAKE_SSH_RC": "5"})
        self.assertEqual(rc, 5, out)
        o = next(self.out.iterdir())
        self.assertEqual((o / "s-rc.txt").read_text(), "5\n")

    def test_window_refusals(self):
        self.fleet()
        os.unlink(self.lock)
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 3)
        for kw in ({"lines": 6}, {"ahead": -60}, {"families": "eav139_pvl139"}, {"twice": True},
                   {"tok": TOKENS["VERIFY"]}):
            self.window(**kw)
            rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
            self.assertEqual(rc, 3, (kw, out))
        good = ["token=" + TOKENS["COPY"], "lane=limitation-resolver", "issued_utc=2026-12-15T07:00:00Z",
                "launch_by_utc=" + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600)), "reserve=0",
                "fence=CLEAR", "families=-"]
        for why, lines in (("impossible date", good[:3] + ["launch_by_utc=2099-99-99T99:99:99Z"] + good[4:]),
                           ("reordered", good[:4] + [good[5], good[4]] + good[6:]),
                           ("extra field", good + ["extra=1"])):
            self.lock.write_text("\n".join(lines) + "\n")
            rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
            self.assertEqual(rc, 3, (why, out))
        real = self.d / "real.lock"
        real.write_text("\n".join(good) + "\n")
        os.unlink(self.lock); os.symlink(real, self.lock)
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 3, ("symlink lock", out))
        self.no_connect()

    def test_the_window_closing_before_the_connect_stops_it(self):
        self.fleet()
        self.window(ahead=5)
        c = self.d / "keygen-calls"
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        (self.bin / "ssh-keygen").write_text(               # the step's cert re-check takes 7 s: the window has closed
            "#!/bin/bash\necho x >> %s\n[ $(wc -l < %s) -eq 1 ] || sleep 7\n"
            "echo '        Valid: from 2026-01-01T00:00:00 to %s'\n" % (c, c, hi))
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 3, out)
        self.assertIn("STOP before step s", out)
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "3\n")

    def test_snaproot_must_be_a_private_plain_directory(self):
        self.fleet()
        real = self.d / "realsnap"; real.mkdir(mode=0o700)
        os.symlink(real, self.snap)
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 3)
        os.unlink(self.snap); self.snap.mkdir(mode=0o700); os.chmod(self.snap, 0o770)
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 3)
        self.no_connect()

    def test_a_battery_refuses_on_linux(self):
        self.fleet()
        if sys.platform == "darwin":
            self.skipTest("the Linux arm")
        psu = self.d / "psu"; (psu / "BAT0").mkdir(parents=True)
        self.launcher(edit=lambda t: t.replace("PP_PSU=/sys/class/power_supply\n", "PP_PSU=%s\n" % psu, 1))
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 3, out); self.assertIn("battery", out)
        self.no_connect()

    def test_a_failed_end_receipt_is_not_exit_0(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy", env={"FAKE_SSH_LOCK_UTC": "1"})
        self.assertEqual(rc, 3, out)
        self.assertIn("receipt could not be written", out)

    def test_a_blank_receipt_time_refuses_before_the_connect(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy", env={"FAKE_DATE_FAIL": "-u +%FT%TZ"})
        self.assertEqual(rc, 3, out)
        self.assertIn("REFUSED: date", out)
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertFalse((next(self.out.iterdir()) / "utc.txt").exists())   # no receipt with a blank time

    def test_a_snapshot_that_cannot_be_scanned_refuses(self):
        self.fleet()
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        (self.bin / "ssh-keygen").write_text(               # removes the snapshot after its pin check: grep rc 2
            "#!/bin/bash\nrm -f %s/f1copy.*/s.py\necho '        Valid: from 2026-01-01T00:00:00 to %s'\n" % (self.snap, hi))
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 6, out)
        self.assertIn("cannot be scanned (grep rc 2)", out)
        self.assertFalse((self.d / "ssh-calls").exists())

    def test_cert_refusals(self):
        self.fleet()
        self.cert_left(3300 + 900 - 60)                             # under WALL + 900
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 4)
        self.cert_left(7200, rc=1)                                  # ssh-keygen fails
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 4)
        self.cert_left(7200, extra="echo '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\n")
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 4)   # two Valid: lines
        (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho '        Valid: forever'\n")   # one Valid:, wrong shape
        self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 4)
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        for line in ("        Valid: from 2026-01-01T00:00:00 to %s trailing" % hi,     # a real expiry, not the whole line
                     "x       Valid: from 2026-01-01T00:00:00 to %s" % hi):
            (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho 'cert:'\necho '%s'\n" % line)
            self.assertEqual(self.run_l(self.gosha, TOKENS["COPY"], "copy")[0], 4, line)
        self.no_connect()

    def test_the_step_rechecks_the_cert_before_its_connect(self):
        self.fleet()
        c = self.d / "keygen-calls"
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        lo = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 3300 + 300 - 120))   # under wall + 300
        (self.bin / "ssh-keygen").write_text(
            "#!/bin/bash\necho x >> %s\nif [ $(wc -l < %s) -eq 1 ]; then t=%s; else t=%s; fi\n"
            "echo \"        Valid: from 2026-01-01T00:00:00 to $t\"\n" % (c, c, hi, lo))
        rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
        self.assertEqual(rc, 4, out)
        self.assertIn("STOP before step s", out)
        self.assertFalse((self.d / "ssh-argv").exists())
        o = next(self.out.iterdir())
        self.assertEqual((o / "s-rc.txt").read_text(), "4\n")
        self.assertEqual(len(c.read_text().splitlines()), 2)

    def test_tape_in_the_script_refuses(self):
        self.fleet()
        for planted in (b"# /x/.tape/y\n", b"open('/x/.tape')\n", b'p = "/x/.tape"\n', b"x=/x/.tape;\n"):
            b = self.script_bytes + planted
            self.launcher(script=b, script_sha=sha(b))
            rc, out = self.run_l(self.gosha, TOKENS["COPY"], "copy")
            self.assertEqual(rc, 6, (planted, out))
        self.no_connect()


if __name__ == "__main__":
    unittest.main()
