"""Tests of the ENSEMBLE staging package (local; no NERSC). Run: python3 -B test_ensemble_stage.py [-v]

Static: the tables regenerate equal from the committed records at their commit; each remote script's TABLE block
equals the tables; the carried block of stage_bank_dtn.py equals remote.py 697e3099 (877e85ac) except the two
guard lines, and carryover-697e3099.txt is that diff; the embedded flux text is the committed blob (e38ad7d2); the
only directory listings are of $S's own directories; the launcher pins the three scripts' shas.
Run cases on small fixtures (macOS has no O_NOATIME: the runner sets it to 0; atime moves are modelled by wrapping
os.lstat): A under /usr/bin/python3 when present (3.9, as dtn01), B and C under this python; the launcher with fake
ssh, pmset, ssh-keygen and caffeinate.
"""
import base64, hashlib, io, json, os, re, shutil, stat, subprocess, sys, tarfile, tempfile, textwrap, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("ENS_REPO") or subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"],
                                                     capture_output=True, text=True, check=True).stdout.strip()
A, B, C, L = (os.path.join(HERE, n) for n in ("stage_bank_dtn.py", "stage_tape_login.py", "stage_receipt_login.py",
                                               "connect_ensemble_stage.sh"))
TABLES = json.load(open(os.path.join(HERE, "tables", "stage-tables.json")))
REMOTE_PY = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_remote.py"
PY39 = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
PY39_VERSION = tuple(int(x) for x in subprocess.run([PY39, "-c", "import sys; print(*sys.version_info[:3])"],
                                                  capture_output=True, text=True, check=True).stdout.split())
TS = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"

RUNNER = textwrap.dedent('''
    import json, os, sys
    if not hasattr(os, "O_NOATIME"):
        os.O_NOATIME = 0
    sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))
    spec = json.loads(os.environ.get("T_SPEC", "{}"))
    _lstat = os.lstat
    calls = {}
    def lstat(p, *a, **k):
        s = _lstat(p, *a, **k)
        p = str(p)
        calls[p] = calls.get(p, 0) + 1
        if spec.get("atime_src") and p.endswith("/" + spec["atime_src"]) and "/cfs/" in p and calls[p] >= 3:
            return os.stat_result(tuple(s[:7]) + (s[7] + 1,) + tuple(s[8:10]), {"st_atime_ns": s.st_atime_ns + 10**9,
                                  "st_mtime_ns": s.st_mtime_ns, "st_ctime_ns": s.st_ctime_ns})
        if spec.get("swap_dst") and p.endswith("/cfs/bank/" + spec["swap_dst"]) and calls[p] == 3:
            d = spec["swap_part_dir"]
            for x in os.listdir(d):
                if x.startswith(spec["swap_dst"] + "."):
                    os.rename(spec["decoy"], d + "/" + x)
        return s
    os.lstat = lstat
    _open, _read = os.open, os.read
    fds = {}
    def op(p, *a, **k):
        fd = _open(p, *a, **k)
        fds[fd] = str(p)
        return fd
    def rd(fd, n):
        b = _read(fd, n)
        g = spec.get("grow_on_read")
        if g and fds.get(fd, "").endswith("/" + g) and b:
            st_ = _lstat(fds[fd])                     # an mtime-only change: the size and the byte count stay equal
            os.utime(fds[fd], ns=(st_.st_atime_ns, st_.st_mtime_ns + 10**9))
            spec["grow_on_read"] = None
        return b
    os.open, os.read = op, rd
    fb = spec.get("forbid_prefix")
    if fb:
        import builtins
        def guard(f):
            def g(p, *a, **k):
                if str(p) == fb or str(p).startswith(fb + "/"):
                    sys.stderr.write("FORBIDDEN TOUCH %s %s\\n" % (f.__name__, p)); sys.stderr.flush(); os._exit(77)
                return f(p, *a, **k)
            g.__name__ = f.__name__
            return g
        os.lstat, os.stat, os.open, os.listdir = guard(os.lstat), guard(os.stat), guard(os.open), guard(os.listdir)
        src_ = open(sys.argv[1]).read()
        builtins.open = guard(builtins.open)
    src = src_ if fb else open(sys.argv[1]).read()
    exec(compile(src, sys.argv[1], "exec"), {"__name__": "__main__"})
''')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def block(src, begin, endm):
    i = src.index(begin)
    j = src.index(endm, i)
    return src[i:j]


def sub_const(src, **kv):
    """rewrite constants inside the environment-bound block only"""
    b0 = src.index("# --- environment-bound constants")
    b1 = src.index("# --- end of the block", b0)
    blk = src[b0:b1]
    for k, v in kv.items():
        blk, n = re.subn(r"^%s = .*$" % k, lambda m: "%s = %s" % (k, v), blk, flags=re.M)
        assert n == 1, k
    return src[:b0] + blk + src[b1:]


def sub_bash(src, **kv):
    b0 = src.index("# --- environment-bound constants")
    b1 = src.index("# --- end of the block", b0)
    blk = src[b0:b1]
    for k, v in kv.items():
        blk, n = re.subn(r"^%s=.*$" % k, lambda m: "%s=%s" % (k, v), blk, flags=re.M)
        assert n == 1, k
    return src[:b0] + blk + src[b1:]


def sub_table(src, name, obj):
    m = re.search(r"^%s = json\.loads\(r'''(.*)'''\)$" % name, src, re.M)
    assert m, name
    return src[:m.start(1)] + json.dumps(obj, sort_keys=True, separators=(",", ":")) + src[m.end(1):]


class Fixture:
    """a tmp tree: ROOT/pscratch/sd/j/josephrb (the ROOTS[0] stand-in), ROOT/cfs (CFS), ROOT/hpss (tars), ROOT/bin"""

    def __init__(self, nbank=701):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="ensstage-"))
        self.root = self.d + "/pscratch/sd/j/josephrb"
        self.gl = self.d + "/global/pscratch/sd/j/josephrb"
        self.S = self.root + "/ensemble-stage-20261208"
        self.cfs = self.d + "/cfs/bank"
        for p in (self.root, self.gl, self.cfs, self.d + "/hpss", self.d + "/bin", self.d + "/exist"):
            os.makedirs(p)
        # connect 1's lift guard reads this as /proc/self/mountinfo: the mount holding CFS is gpfs
        self.mounts = self.d + "/mountinfo"
        self.write_mounts("rootfs / apfs rw 0 0", "gpfs0 %s gpfs rw,relatime 0 0" % os.path.dirname(self.cfs))
        self.bank = []
        for i, (n, _s, _h, k) in enumerate(TABLES["bank"][:nbank]):
            data = ("bank %d %s\n" % (i, n)).encode() * (1 + i % 3)
            open(self.cfs + "/" + n, "wb").write(data)
            self.freeze(self.cfs + "/" + n)
            self.bank.append([n, len(data), sha(data), k])
        self.total = sum(b[1] for b in self.bank)
        self.tape = []
        self.tars = {}
        content = {}
        for i, r in enumerate(TABLES["tape"]):
            data = ("tape %d %s\n" % (i, r["member"])).encode()
            content[r["member"]] = data
            self.tape.append(dict(r, size=len(data), sha256=sha(data)))
        for k, spec in TABLES["tars"].items():
            p = self.d + "/hpss/" + os.path.basename(spec["hpss"])
            with tarfile.open(p, "w", format=tarfile.PAX_FORMAT) as t:
                for r in self.tape:
                    if r["tar"] == k:
                        ti = tarfile.TarInfo(r["member"]); ti.size = len(content[r["member"]])
                        t.addfile(ti, io.BytesIO(content[r["member"]]))
                ti = tarfile.TarInfo("other/unwanted.txt"); ti.size = 3
                t.addfile(ti, io.BytesIO(b"abc"))
            self.tars[k] = dict(spec, size=os.path.getsize(p))
        self.content = content
        self.flux = dict(TABLES["flux_text"])
        self.exist = [self.d + "/exist/a.npz", self.d + "/exist/missing.json"]
        open(self.exist[0], "wb").write(b"x")
        self.hsilog = self.d + "/hsi.log"
        self.write_hsi()

    @staticmethod
    def freeze(p):
        """atime an hour ahead of mtime/ctime: macOS has no O_NOATIME, and relatime then leaves it alone on a read"""
        s = os.stat(p)
        os.utime(p, ns=(s.st_mtime_ns + 3600 * 10**9 + int(1e12), s.st_mtime_ns))

    def write_hsi(self, rc=0, trunc=False):
        h = self.d + "/bin/hsi"
        with open(h, "w") as f:
            f.write("#!/bin/bash\nprintf '%%s\\n' \"$*\" >> %s\n" % self.hsilog)
            f.write('set -- $2\nlocal=$2; remote=$4\n')
            f.write('[ %d = 0 ] || exit %d\n' % (rc, rc))
            f.write('src=%s/hpss/$(basename "$remote")\n' % self.d)
            if trunc:
                f.write('head -c 100 "$src" > "$local"\n')
            else:
                f.write('cat "$src" > "$local"\n')
        os.chmod(h, 0o755)

    @staticmethod
    def mi(line, i):
        """a test line in /proc/self/mounts' shape (source point fstype options 0 0) as a /proc/self/mountinfo row"""
        src, mp, fstype, opts = line.split(" ")[:4]
        return "%d 1 0:%d / %s %s shared:%d - %s %s %s" % (20 + i, 20 + i, mp, opts, i + 1, fstype, src, opts)

    def write_mounts(self, *lines):
        self.rows = [self.mi(l, i) for i, l in enumerate(lines)]
        self.write_rows(*self.rows)

    def write_rows(self, *rows):
        """raw mountinfo rows (str or bytes), each ended by "\n" """
        with open(self.mounts, "wb") as f:
            for r in rows:
                f.write((r.encode("utf-8", "surrogateescape") if isinstance(r, str) else r) + b"\n")

    def tables_obj(self):
        return {"bank": self.bank, "tars": self.tars, "tape": self.tape, "flux_text": self.flux, "exist": self.exist}

    def script(self, path, hook=None, consts=None):
        src = open(path).read()
        roots = repr((self.root, self.gl))
        if path == A:
            kv = dict(S=repr(self.S), ROOTS=roots, CFS=repr(self.cfs), HOOK=hook or "None",
                      PY_WANT="tuple(sys.version_info[:3])", MOUNTS=repr(self.mounts))
            kv.update(consts or {})
            src = sub_const(src, **kv)
            src = sub_table(src, "BANK", self.bank)
            src = src.replace("TOTAL = 71581937610", "TOTAL = %d" % self.total)
            src = src.replace("assert len(BANK) == 701", "assert len(BANK) == %d" % len(self.bank))
        elif path == B:
            src = sub_const(src, S=repr(self.S), ROOTS=roots, HSI=repr(self.d + "/bin/hsi"), HOOK=hook or "None")
            t = self.tables_obj()
            src = sub_table(src, "TABLE", {k: t[k] for k in ("tars", "tape", "flux_text")})
        else:
            src = sub_const(src, S=repr(self.S), ROOTS=roots)
            src = sub_table(src, "TABLE", {k: v for k, v in self.tables_obj().items() if k != "tars"})
            src = src.replace("assert len(rows) == 751", "assert len(rows) == %d" % (len(self.bank) + 50))
        p = self.d + "/" + os.path.basename(path)
        open(p, "w").write(src)
        return p

    def run(self, path, spec=None, hook=None, py=None, consts=None):
        p = self.script(path, hook, consts)
        open(self.d + "/runner.py", "w").write(RUNNER)
        env = dict(os.environ, T_SPEC=json.dumps(spec or {}))
        r = subprocess.run([py or sys.executable, "-B", self.d + "/runner.py", p], capture_output=True, text=True,
                           env=env, timeout=600)
        return r

    def close(self):
        for dp, dn, fn in os.walk(self.d):
            for x in dn + fn:
                try:
                    os.chmod(os.path.join(dp, x), 0o755)
                except OSError:
                    pass
        shutil.rmtree(self.d)


def last(r):
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""


def steps(r, name):
    return [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{") and json.loads(l).get("step") == name]


class Static(unittest.TestCase):
    def test_tables_regenerate(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "make_stage_tables.py"), "--repo", REPO,
                            "--commit", TABLES["commit"], "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("TABLES EQUAL", r.stdout)

    def test_counts(self):
        self.assertEqual(len(TABLES["bank"]), 701)
        self.assertEqual(sum(1 for b in TABLES["bank"] if b[3] == "pinned"), 669)
        self.assertEqual(sum(b[1] for b in TABLES["bank"]), 71581937610)
        self.assertEqual(len(TABLES["tape"]), 49)
        self.assertEqual(sum(1 for r in TABLES["tape"] if "/bank_detector/" in r["dest"]), 32)

    def test_embedded_tables(self):
        for path, name, keys in ((A, "BANK", None), (B, "TABLE", ("tars", "tape", "flux_text")),
                                 (C, "TABLE", ("bank", "tape", "flux_text", "exist"))):
            src = open(path).read()
            m = re.search(r"^%s = json\.loads\(r'''(.*)'''\)$" % name, src, re.M)
            want = TABLES["bank"] if keys is None else {k: TABLES[k] for k in keys}
            self.assertEqual(json.loads(m.group(1)), want, path)
            self.assertEqual(m.group(1), json.dumps(want, sort_keys=True, separators=(",", ":"))
                             if keys else json.dumps(want, separators=(",", ":")))

    def test_flux_blob(self):
        src = open(B).read()
        b64 = re.search(r'^FLUX_B64 = "([A-Za-z0-9+/=]+)"$', src, re.M).group(1)
        blob = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (TABLES["commit"], TABLES["sources"]["flux_text"])],
                              capture_output=True, check=True).stdout
        self.assertEqual(base64.b64decode(b64), blob)
        self.assertEqual(sha(blob), "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2")

    def test_lift_constants(self):
        src = open(A).read()
        blk = block(src, "# --- environment-bound constants", "# --- end of the block")
        self.assertIn("\nPY_WANT = (3, 9, 25)", blk)
        self.assertIn('\nMOUNTS = "/proc/self/mountinfo"\n', blk)
        self.assertEqual(src.count("mount = lift_check()"), 1)
        # lift_check runs before the first CFS lstat in main
        m = src[src.index("def main():"):]
        self.assertLess(m.index("lift_check()"), m.index("os.lstat(CFS)"))

    def test_carryover(self):
        orig = subprocess.run(["git", "-C", REPO, "show", "877e85ac:" + REMOTE_PY], capture_output=True, text=True,
                              check=True).stdout
        self.assertEqual(sha(orig.encode()), "697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892")
        ol = orig.splitlines(keepends=True)
        seg = lambda a, b: "".join(ol[a - 1:b])
        want = seg(28, 28) + seg(34, 45) + seg(73, 109)
        src = open(A).read()
        got = block(src, "# --- carried from remote.py 697e3099", "# --- end of the carried code")
        got = got.split("\n", 1)[1]
        import difflib
        d = "".join(difflib.unified_diff(want.splitlines(keepends=True), got.splitlines(keepends=True),
                                         "remote.py@877e85ac (lines 28, 34-45, 73-109)", "stage_bank_dtn.py carried block", n=2))
        changed = [l for l in d.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        self.assertEqual(changed, ["+        made = os.fstat(fd_out)", "-                os.unlink(dst)",
                                   "+                guarded_unlink(dst, made)"])
        rec = open(os.path.join(HERE, "carryover-697e3099.txt")).read()
        self.assertTrue(rec.endswith(d), "carryover-697e3099.txt does not end with the computed diff")
        self.assertEqual(seg(73, 73).strip(), "def stage_one(fl: int, src: str, dst: str, want: str) -> int:")
        self.assertEqual(seg(110, 110).strip(), "")

    def test_listing_calls(self):
        for path, want in ((A, ['S + "/bank"', 'S + "/.partial"']), (B, []), (C, ['S + "/" + d'])):
            src = open(path).read()
            self.assertEqual(re.findall(r"os\.listdir\(([^)]*)\)", src), want, path)
            self.assertFalse(re.search(r"os\.walk|scandir|\bglob\b|fnmatch|os\.rename|os\.replace|shutil", src), path)

    def test_namespace_realpath_first(self):
        for path in (A, B, C):
            src = open(path).read()
            body = block(src, "def ns_check", "\n\n\n")
            self.assertLess(body.index("os.path.realpath(S)"), body.index("S == ROOTS[0]"), path)

    def test_fence_paths_current(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "make_fence_paths.py")], capture_output=True,
                           text=True, check=True)
        self.assertEqual(r.stdout, open(os.path.join(HERE, "fence-paths.txt")).read())

    def test_launcher_pins(self):
        src = open(L).read()
        for var, path in (("SA_SHA", A), ("SB_SHA", B), ("SC_SHA", C)):
            m = re.search(r"^%s=([0-9a-f]{64})$" % var, src, re.M)
            self.assertTrue(m, var)
            self.assertEqual(m.group(1), sha(open(path, "rb").read()), var)

    def test_no_protected_path_in_scripts(self):
        prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt")
                if l.strip()]
        self.assertEqual(len(prot), 36)
        for path in (A, B, C):
            src = open(path).read()
            # the tables hold ORIGINAL paths only as provenance ("orig"); the scripts never open them
            for code in re.split(r"^.*json\.loads\(r'''.*$", src, flags=re.M):
                for q in prot:
                    self.assertNotIn(q, code, (path, q))


    def test_no_staged_path_related_to_a_protected_path(self):
        # A3 rev 4 D2: over $S, its directories and all 751 destinations, plus connect 1's CFS sources and the exist
        # list, no path is equal to, under or above any of the 36 (prot.txt 9de02274; /global/pscratch spelled /pscratch)
        raw = open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt", "rb").read()
        self.assertEqual(hashlib.sha256(raw).hexdigest()[:8], "9de02274")
        norm = lambda p: "/pscratch" + p[len("/global/pscratch"):] if p.startswith("/global/pscratch/") else p
        prot = [norm(l.strip().rstrip("/")) for l in raw.decode().splitlines() if l.strip()]
        self.assertEqual(len(prot), 36)
        t = TABLES
        S_, dests = t["S"], [t["S"] + "/bank/" + b[0] for b in t["bank"]]
        dests += [r["dest"] for r in t["tape"]] + [t["flux_text"]["dest"]]
        self.assertEqual(len(set(dests)), 751)
        dirs = {S_, S_ + "/bank", S_ + "/bank_detector", S_ + "/.partial", S_ + "/.tape"}
        dirs |= {os.path.dirname(d) for d in dests}
        reads = [t["cfs"]] + [t["cfs"] + "/" + b[0] for b in t["bank"]] + list(t["exist"])
        rel = lambda a, b: a == b or a.startswith(b + "/") or b.startswith(a + "/")
        hits = [(a, q) for a in sorted(set(dests) | dirs | set(reads)) for q in prot if rel(norm(a), q)]
        self.assertEqual(hits, [])
        self.assertFalse(rel(norm(t["cfs"]), S_))
        # the check itself fires: a destination under a protected directory is caught
        self.assertTrue(any(rel(prot[2] + "/x", q) for q in prot))

class StepA(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def tearDown(self):
        self.f.close()

    def test_happy_and_resume(self):
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr)
        self.assertEqual(last(r), "ENS-STAGE-A DONE files=701 bytes=%d copied=701 resume_skips=0" % self.f.total)
        for n, size, h, _k in self.f.bank:
            p = self.f.S + "/bank/" + n
            self.assertEqual(sha(open(p, "rb").read()), h)
            s = os.lstat(p)
            self.assertEqual((s.st_nlink, stat.S_IMODE(s.st_mode)), (1, 0o444))
        self.assertEqual(os.listdir(self.f.S + "/.partial"), [])
        v = [json.loads(l)["step"] for l in r.stdout.splitlines() if l.startswith("{")]
        i = v.index("verified"); self.assertEqual(v[i + 1], "copied")
        r2 = self.f.run(A, py=PY39)
        self.assertEqual(last(r2), "ENS-STAGE-A DONE files=701 bytes=%d copied=0 resume_skips=701" % self.f.total)

    def test_digest_mismatch_unlinks_own_partial(self):
        n = self.f.bank[5][0]
        open(self.f.cfs + "/" + n, "ab").write(b"")   # same size, different content:
        data = open(self.f.cfs + "/" + n, "rb").read()
        open(self.f.cfs + "/" + n, "wb").write(bytes([data[0] ^ 1]) + data[1:])
        Fixture.freeze(self.f.cfs + "/" + n)
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 1)
        self.assertIn("stage_one refused " + n, last(r))
        self.assertIn("is not", r.stderr)
        self.assertFalse(os.path.exists(self.f.S + "/bank/" + n))
        self.assertEqual(os.listdir(self.f.S + "/.partial"), [])

    def test_swapped_dst_is_not_unlinked(self):
        n = self.f.bank[3][0]
        data = open(self.f.cfs + "/" + n, "rb").read()
        open(self.f.cfs + "/" + n, "wb").write(bytes([data[0] ^ 1]) + data[1:])
        Fixture.freeze(self.f.cfs + "/" + n)
        decoy = self.f.d + "/decoy"
        open(decoy, "wb").write(b"decoy")
        r = self.f.run(A, py=PY39, spec={"swap_dst": n, "swap_part_dir": self.f.S + "/.partial", "decoy": decoy})
        self.assertEqual(r.returncode, 1)
        self.assertTrue(steps(r, "unlink-refused"), r.stdout[-1500:])
        left = os.listdir(self.f.S + "/.partial")
        self.assertEqual(len(left), 1)
        self.assertEqual(open(self.f.S + "/.partial/" + left[0], "rb").read(), b"decoy")

    def test_source_atime_move_refuses(self):
        n = self.f.bank[2][0]
        r = self.f.run(A, py=PY39, spec={"atime_src": n})
        self.assertEqual(r.returncode, 1)
        self.assertIn("atime moved", r.stderr)
        self.assertFalse(os.path.exists(self.f.S + "/bank/" + n))

    def test_existing_final_differs(self):
        os.makedirs(self.f.S + "/bank")
        os.makedirs(self.f.S + "/.partial")
        n = self.f.bank[0][0]
        open(self.f.S + "/bank/" + n, "wb").write(b"z" * self.f.bank[0][1])
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 1)
        self.assertIn("exists and is not the table's file", last(r))
        self.assertEqual(open(self.f.S + "/bank/" + n, "rb").read(), b"z" * self.f.bank[0][1])

    def test_namespace_refusals(self):
        # S a symlink to a directory elsewhere
        os.makedirs(self.f.d + "/elsewhere")
        os.symlink(self.f.d + "/elsewhere", self.f.S)
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 9, last(r))
        self.assertIn("namespace", last(r))
        self.assertEqual(os.listdir(self.f.d + "/elsewhere"), [])

    def test_wrong_name_refused(self):
        src = open(A).read()
        src = sub_const(src, S=repr(self.f.root + "/ibucov-f-x"), ROOTS=repr((self.f.root, self.f.gl)),
                        CFS=repr(self.f.cfs), HOOK="None", PY_WANT="tuple(sys.version_info[:3])",
                        MOUNTS=repr(self.f.mounts))
        src = sub_table(src, "BANK", self.f.bank).replace("TOTAL = 71581937610", "TOTAL = %d" % self.f.total)
        open(self.f.d + "/a2.py", "w").write(src)
        open(self.f.d + "/runner.py", "w").write(RUNNER)
        r = subprocess.run([PY39, "-B", self.f.d + "/runner.py", self.f.d + "/a2.py"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 9)
        self.assertIn("namespace", last(r))
        self.assertFalse(os.path.exists(self.f.root + "/ibucov-f-x"))

    def test_dtn_spelling_accepted(self):
        # /pscratch spelling is a symlink to the /global spelling (as on dtn01)
        shutil.rmtree(self.f.root)
        os.makedirs(os.path.dirname(self.f.root), exist_ok=True)
        os.symlink(self.f.gl, self.f.root)
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 0, last(r))
        ns = steps(r, "namespace")
        self.assertEqual(ns[0]["realpath"], os.path.realpath(self.f.gl) + "/ensemble-stage-20261208")

    def test_missing_source_nothing_written(self):
        os.unlink(self.f.cfs + "/" + self.f.bank[100][0])
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(self.f.S))

    def test_size_differs_nothing_written(self):
        open(self.f.cfs + "/" + self.f.bank[7][0], "ab").write(b"!")
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(self.f.S))

    def test_oserror_after_a_write_is_rc1(self):
        os.chmod(self.f.cfs + "/" + self.f.bank[50][0], 0o000)
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 1, last(r))
        self.assertIn("PermissionError", last(r))

    def test_extra_name_in_bank(self):
        os.makedirs(self.f.S + "/bank")
        open(self.f.S + "/bank/stray.npy", "wb").write(b"s")
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not the 701", last(r))

    def test_partial_corrupted_before_verify(self):
        hook = ("lambda w, p: (os.chmod(p, 0o644), open(p, 'r+b').write(b'X')) if w == 'before-verify' else None")
        r = self.f.run(A, py=PY39, hook=hook)
        self.assertEqual(r.returncode, 1)
        self.assertIn("re-hashes to", last(r))
        self.assertEqual(len(os.listdir(self.f.S + "/.partial")), 1)
        self.assertEqual(os.listdir(self.f.S + "/bank"), [])

    def test_partial_swapped_before_link(self):
        hook = ("lambda w, p: (os.rename(p, p + '.moved'), open(p, 'wb').write(open(p + '.moved', 'rb').read())) "
                "if w == 'before-link' else None")
        r = self.f.run(A, py=PY39, hook=hook)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no longer the inode that was verified", last(r))
        self.assertEqual(os.listdir(self.f.S + "/bank"), [])
        self.assertEqual(len(os.listdir(self.f.S + "/.partial")), 2)

    def test_both_names_swapped_before_unlink(self):
        # part AND final now name one foreign inode: the unlink must compare part with the inode it MADE, not with
        # lstat(final), and leave the foreign file under both names (mutant A14)
        hook = ("lambda w, p: (open(S + '/.partial/x', 'wb').write(b'foreign'), os.link(S + '/.partial/x', "
                "S + '/.partial/x2'), os.replace(S + '/.partial/x', p), os.replace(S + '/.partial/x2', "
                "S + '/bank/' + BANK[0][0])) if w == 'before-unlink' and p.startswith(S + '/.partial/' + BANK[0][0] "
                "+ '.') else None")
        r = self.f.run(A, py=PY39, hook=hook)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr)
        self.assertIn('"step": "unlink-refused"', r.stdout)
        left = [x for x in os.listdir(self.f.S + "/.partial") if x.startswith(self.f.bank[0][0] + ".")]
        self.assertEqual(len(left), 1)
        self.assertEqual(open(self.f.S + "/.partial/" + left[0], "rb").read(), b"foreign")
        self.assertIn('"partials_left": 1', r.stdout)

    def test_lift_interpreter_guard(self):
        # the director's condition 1: only the measured 3.9.25; refused before any CFS path is touched
        before = {n: os.lstat(self.f.cfs + "/" + n).st_atime_ns for n, *_ in self.f.bank[:5]}
        r = self.f.run(A, py=PY39, consts={"PY_WANT": "(3, 9, 25)"}, spec={"forbid_prefix": self.f.cfs})
        self.assertNotIn("FORBIDDEN TOUCH", r.stderr)
        self.assertEqual(r.returncode, 9, last(r))
        self.assertIn("is not the lift's (3, 9, 25)", last(r))
        self.assertFalse(os.path.exists(self.f.S + "/bank"))
        self.assertEqual(steps(r, "start"), [])
        self.assertEqual({n: os.lstat(self.f.cfs + "/" + n).st_atime_ns for n in before}, before)

    def test_lift_mount_guard(self):
        # every refusal: rc 9, nothing written, and NO touch of any CFS path (the runner exits 77 on one)
        cfs_parent = os.path.dirname(self.f.cfs)
        for lines, why in (
                (["rootfs / apfs rw 0 0", "nfs0 %s nfs rw 0 0" % cfs_parent], "not gpfs"),
                (["rootfs / apfs rw 0 0", "gpfs0 %s gpfs rw 0 0" % cfs_parent, "nfs0 %s nfs rw 0 0" % self.f.cfs],
                 "deeper non-gpfs mount wins"),
                (["gpfs0 %s gpfs rw 0 0" % cfs_parent[:-1]], "a name prefix (.../cf of .../cfs) is not a path prefix"),
                (["gpfs0 %s gpfs rw 0 0" % cfs_parent, "nfs0 %s nfs rw 0 0" % cfs_parent], "gpfs overmounted by nfs"),
                (["nfs0 %s nfs rw 0 0" % cfs_parent, "gpfs0 %s gpfs rw 0 0" % cfs_parent], "nfs and gpfs at one point"),
                ([], "no mount at all")):
            self.f.write_mounts(*lines)
            r = self.f.run(A, py=PY39, spec={"forbid_prefix": self.f.cfs})
            self.assertNotIn("FORBIDDEN TOUCH", r.stderr, why)
            self.assertEqual(r.returncode, 9, (why, last(r)))
            self.assertIn("bac9e099 dtn row", last(r), why)
            self.assertIn("not gpfs", last(r), why)
            self.assertFalse(os.path.exists(self.f.S + "/bank"), why)
        os.unlink(self.f.mounts)
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 9)
        self.assertIn("cannot read", last(r))

    def test_lift_mount_longest_prefix_and_record(self):
        # a shallower non-gpfs mount listed FIRST does not decide: the longest prefix (gpfs) does; it is recorded
        cfs_parent = os.path.dirname(self.f.cfs)
        esc = cfs_parent.replace("/", "\\057", 1)          # /proc escapes octal; \057 is "/"
        line = "gpfs0 %s gpfs rw,relatime 0 0" % esc
        self.f.write_mounts("nfs0 %s nfs rw 0 0" % os.path.dirname(cfs_parent), "rootfs / apfs rw 0 0", line)
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 0, last(r))
        st0 = steps(r, "start")[0]
        self.assertEqual((st0["cfs_mount"], st0["python"]), (self.f.rows[2], "%d.%d.%d" % PY39_VERSION))
        # two gpfs rows at one point: accepted, and the LAST (visible) row is the one recorded
        a, b = "gpfs0 %s gpfs rw 0 0" % cfs_parent, "gpfs1 %s gpfs ro 0 0" % cfs_parent
        self.f.write_mounts(a, b)
        r = self.f.run(A, py=PY39)
        self.assertEqual(steps(r, "start")[0]["cfs_mount"], self.f.rows[1])

    def test_lift_mount_point_with_a_space(self):
        # /proc writes a space in a mount point as \040: the decoded point must match, and the raw line is recorded
        sp = self.f.d + "/c fs"
        os.makedirs(sp + "/bank")
        line = "gpfs0 %s gpfs rw 0 0" % sp.replace(" ", "\\040")
        self.f.write_mounts("rootfs / apfs rw 0 0", line)
        r = self.f.run(A, py=PY39, consts={"CFS": repr(sp + "/bank")})
        self.assertEqual(steps(r, "start")[0]["cfs_mount"], self.f.rows[1], r.stdout[-800:])
        self.assertNotIn("gpfs", last(r))            # it stops later (no sources there), not at the mount guard

    def refused_untouched(self, why):
        r = self.f.run(A, py=PY39, spec={"forbid_prefix": self.f.cfs})
        self.assertNotIn("FORBIDDEN TOUCH", r.stderr, why)
        self.assertEqual(r.returncode, 9, (why, last(r)))
        self.assertIn("bac9e099 dtn row", last(r), why)
        self.assertFalse(os.path.exists(self.f.S + "/bank"), why)
        return r

    def test_lift_later_mount_covers_the_gpfs_mount(self):
        # codex re-read B1: a LATER row at an ancestor of the chosen gpfs point (or at /) may cover it: refused.
        # The same rows with the ancestor listed EARLIER (mounted first, so gpfs sits on top) pass.
        cfs_parent = os.path.dirname(self.f.cfs)
        for cover in (os.path.dirname(cfs_parent), "/"):
            self.f.write_mounts("rootfs / apfs rw 0 0", "gpfs0 %s gpfs rw 0 0" % cfs_parent,
                                "nfs0 %s nfs rw 0 0" % cover)
            r = self.refused_untouched(cover)
            self.assertIn("covered by a later mount", last(r), cover)
        self.f.write_mounts("rootfs / apfs rw 0 0", "nfs0 %s nfs rw 0 0" % os.path.dirname(cfs_parent),
                            "gpfs0 %s gpfs rw 0 0" % cfs_parent)
        r = self.f.run(A, py=PY39)
        self.assertEqual(r.returncode, 0, last(r))
        self.assertEqual(steps(r, "start")[0]["cfs_mount"], self.f.rows[2])
        # a later mount elsewhere (not above CFS) does not cover it
        self.f.write_mounts("rootfs / apfs rw 0 0", "gpfs0 %s gpfs rw 0 0" % cfs_parent,
                            "nfs0 %s nfs rw 0 0" % (self.f.d + "/elsewhere"))
        self.assertEqual(self.f.run(A, py=PY39).returncode, 0)

    def test_lift_rows_split_on_the_kernel_separators_only(self):
        # codex re-read B2: only b"\n" ends a row and only b" " ends a field. A deeper NFS mount at CFS itself whose
        # ROOT field holds a byte that str/bytes whitespace splitting or splitlines() would cut at (tab, \x0b, \r,
        # \x1c, NBSP) must still be read as a mount AT CFS, so the guard refuses ("deeper non-gpfs mount wins").
        cfs_parent = os.path.dirname(self.f.cfs)
        for odd in (b"\t", b"\x0b", b"\r", b"\x1c", " ".encode()):
            rows = [b"20 1 0:20 / / rw shared:1 - apfs rootfs rw",
                    ("21 1 0:21 / %s rw shared:2 - gpfs gpfs0 rw" % cfs_parent).encode(),
                    b"22 1 0:22 /a" + odd + b"b " + self.f.cfs.encode() + b" rw shared:3 - nfs nfs0 rw"]
            self.f.write_rows(*rows)
            r = self.refused_untouched(repr(odd))
            # the verdict is the deeper non-gpfs mount AT CFS (not a malformed-row refusal from a mis-split row)
            self.assertIn("the mount of %s is" % self.f.cfs, last(r), repr(odd))
            self.assertIn("nfs0", last(r), repr(odd))
            self.assertNotIn("malformed", last(r), repr(odd))

    def test_lift_malformed_rows_refuse(self):
        # a row that is not id parent maj:min root point options [optional ...] - fstype source superoptions refuses
        cfs_parent = os.path.dirname(self.f.cfs)
        good = "21 1 0:21 / %s rw shared:2 - gpfs gpfs0 rw" % cfs_parent
        for bad in ("22 1 0:22 / /x rw shared:3 nfs nfs0 rw",           # no "-"
                    "22 1 0:22 / /x rw shared:3 - nfs nfs0 rw extra",   # four fields after "-"
                    "22 1 0:22 / /x rw shared:3 - nfs nfs0",            # two fields after "-"
                    "22 1 0:22 /  /x rw - nfs nfs0 rw",                 # an empty field (two spaces)
                    "2x 1 0:22 / /x rw - nfs nfs0 rw",                  # a non-numeric id
                    "22 1 0:22 / /x - nfs nfs0 rw"):                    # "-" before the sixth field
            self.f.write_rows("20 1 0:20 / / rw - apfs rootfs rw", good, bad)
            r = self.refused_untouched(bad)
            self.assertIn("malformed row", last(r), bad)
        self.f.write_rows("20 1 0:20 / / rw - apfs rootfs rw", good)
        self.assertEqual(self.f.run(A, py=PY39).returncode, 0)

    def test_final_appears_before_link(self):
        hook = "lambda w, p: open(S + '/bank/' + BANK[0][0], 'wb').write(b'q') if w == 'before-link' else None"
        r = self.f.run(A, py=PY39, hook=hook)
        self.assertEqual(r.returncode, 1)
        self.assertIn("appeared before its link", last(r))
        self.assertEqual(open(self.f.S + "/bank/" + self.f.bank[0][0], "rb").read(), b"q")


class StepB(unittest.TestCase):
    def setUp(self):
        self.f = Fixture(nbank=3)

    def tearDown(self):
        self.f.close()

    def test_happy_and_resume(self):
        r = self.f.run(B)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr)
        self.assertEqual(last(r), "ENS-STAGE-B DONE tars=4 members=49 flux=1 extracted=50 resume_skips=0")
        for row in self.f.tape:
            p = self.f.S + row["dest"][len(TS):]
            self.assertEqual(sha(open(p, "rb").read()), row["sha256"])
            self.assertEqual(os.lstat(p).st_nlink, 1)
        fl = self.f.S + "/inputs/sorted_NuEConstraint_FHC_RHC_IMD.txt"
        self.assertEqual(sha(open(fl, "rb").read()), TABLES["flux_text"]["sha256"])
        self.assertEqual(os.listdir(self.f.S + "/.partial"), [])
        self.assertEqual(sorted(x for x in os.listdir(self.f.S + "/.tape") if ".part." not in x),
                         sorted(os.path.basename(t["hpss"]) for t in self.f.tars.values()))
        self.assertFalse(os.path.exists(self.f.S + "/other"))
        calls = open(self.f.hsilog).read().splitlines()
        self.assertEqual(len(calls), 4)
        for c in calls:
            self.assertRegex(c, r"^-q get %s/\.tape/[a-z0-9_.-]+\.tar\.part\.[^ ]+ : /home/j/josephrb/\S+\.tar$"
                             % re.escape(self.f.S))
        r2 = self.f.run(B)
        self.assertEqual(last(r2), "ENS-STAGE-B DONE tars=4 members=49 flux=1 extracted=0 resume_skips=50")
        self.assertEqual(len(steps(r2, "tape-reuse")), 4)

    def test_hsi_fails(self):
        self.f.write_hsi(rc=72)
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("hsi get", last(r))
        self.assertEqual(os.listdir(self.f.S + "/bank_detector"), [])

    def test_hsi_short_tar(self):
        self.f.write_hsi(trunc=True)
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("the archiving record says", last(r))
        self.assertEqual([x for x in os.listdir(self.f.S + "/.tape") if ".part." not in x], [])

    def test_symlink_member_refused(self):
        k = "b"
        p = self.f.d + "/hpss/" + os.path.basename(self.f.tars[k]["hpss"])
        with tarfile.open(p, "a") as t:
            ti = tarfile.TarInfo("evil"); ti.type = tarfile.SYMTYPE; ti.linkname = "/etc/passwd"
            t.addfile(ti)
        self.f.tars[k]["size"] = os.path.getsize(p)
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("link or symlink member", last(r))
        self.assertFalse(os.path.exists(self.f.S + "/inputs/flux_universes.npz"))

    def test_hardlink_member_refused(self):
        k = "shared"
        p = self.f.d + "/hpss/" + os.path.basename(self.f.tars[k]["hpss"])
        with tarfile.open(p, "a") as t:
            ti = tarfile.TarInfo("hl"); ti.type = tarfile.LNKTYPE; ti.linkname = "other/unwanted.txt"
            t.addfile(ti)
        self.f.tars[k]["size"] = os.path.getsize(p)
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("link or symlink member", last(r))

    def test_member_wrong_size_or_missing(self):
        self.f.tape[0]["size"] += 1
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("expected one regular file", last(r))

    def test_member_digest_differs(self):
        row = next(x for x in self.f.tape if x["tar"] == "f0b")
        row["sha256"] = "0" * 64
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(os.path.exists(self.f.S + row["dest"][len(TS):]))
        self.assertEqual(os.listdir(self.f.S + "/.partial"), [])

    def test_existing_final_differs(self):
        row = next(x for x in self.f.tape if x["tar"] == "b")
        p = self.f.S + row["dest"][len(TS):]
        os.makedirs(os.path.dirname(p))
        open(p, "wb").write(b"?" * row["size"])
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("exists and is not the table's file", last(r))
        self.assertEqual(open(p, "rb").read(), b"?" * row["size"])

    def test_dotdot_member_name(self):
        k = "f0b"
        p = self.f.d + "/hpss/" + os.path.basename(self.f.tars[k]["hpss"])
        with tarfile.open(p, "a") as t:
            ti = tarfile.TarInfo("x/../y.npz"); ti.size = 1
            t.addfile(ti, io.BytesIO(b"y"))
        self.f.tars[k]["size"] = os.path.getsize(p)
        row = next(x for x in self.f.tape if x["tar"] == k)
        row["member"], row["size"], row["sha256"] = "x/../y.npz", 1, sha(b"y")
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("member name 'x/../y.npz'", last(r))

    def test_tape_part_exists(self):
        hook = "lambda w, p: open(p, 'w').write('old') if w == 'before-hsi' else None"
        r = self.f.run(B, hook=hook)
        self.assertEqual(r.returncode, 1)
        self.assertIn("exists (a human looks)", last(r))
        self.assertFalse(os.path.exists(self.f.hsilog))

    def test_partial_swapped_before_link(self):
        hook = ("lambda w, p: (os.rename(p, p + '.moved'), open(p, 'wb').write(open(p + '.moved', 'rb').read())) "
                "if w == 'before-link' else None")
        r = self.f.run(B, hook=hook)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no longer the inode this process wrote", last(r))
        self.assertEqual(len(os.listdir(self.f.S + "/.partial")), 2)

    def test_tape_part_name_kept(self):
        r = self.f.run(B)
        self.assertEqual(r.returncode, 0)
        names = os.listdir(self.f.S + "/.tape")
        self.assertEqual(len(names), 8)
        for k, spec in self.f.tars.items():
            base = self.f.S + "/.tape/" + os.path.basename(spec["hpss"])
            part = [x for x in names if x.startswith(os.path.basename(spec["hpss"]) + ".part.")]
            self.assertEqual(len(part), 1)
            self.assertEqual(os.stat(base).st_ino, os.stat(self.f.S + "/.tape/" + part[0]).st_ino)

    def _tar_add(self, k, name, data=b"z", typ=tarfile.REGTYPE):
        p = self.f.d + "/hpss/" + os.path.basename(self.f.tars[k]["hpss"])
        with tarfile.open(p, "a") as t:
            ti = tarfile.TarInfo(name); ti.size = len(data) if typ == tarfile.REGTYPE else 0; ti.type = typ
            t.addfile(ti, io.BytesIO(data) if typ == tarfile.REGTYPE else None)
        self.f.tars[k]["size"] = os.path.getsize(p)

    def test_absolute_member_name(self):
        row = next(x for x in self.f.tape if x["tar"] == "shared")
        self._tar_add("shared", "/abs/x.npz", b"y")
        row["member"], row["size"], row["sha256"] = "/abs/x.npz", 1, sha(b"y")
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("member name '/abs/x.npz'", last(r))

    def test_duplicate_member(self):
        row = next(x for x in self.f.tape if x["tar"] == "f0b")
        self._tar_add("f0b", row["member"], self.f.content[row["member"]])
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("expected one regular file", last(r))

    def test_missing_and_nonregular_member(self):
        row = next(x for x in self.f.tape if x["tar"] == "b")
        row["member"] = "not/in/the/tar.npz"
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("is [], expected one regular file", last(r))

    def test_directory_member_where_a_file_is_wanted(self):
        row = next(x for x in self.f.tape if x["tar"] == "b")
        self._tar_add("b", "dir/member", typ=tarfile.DIRTYPE)
        row["member"] = "dir/member"
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("expected one regular file", last(r))

    def test_wrong_size_tape_reuse_refused(self):
        os.makedirs(self.f.S + "/.tape")
        open(self.f.S + "/.tape/" + os.path.basename(self.f.tars["b"]["hpss"]), "wb").write(b"short")
        r = self.f.run(B)
        self.assertEqual(r.returncode, 1)
        self.assertIn("is not a regular file of", last(r))

    def test_namespace_refused(self):
        src = sub_const(open(B).read(), S=repr(self.f.root + "/ibucov-f-x"), ROOTS=repr((self.f.root, self.f.gl)),
                        HSI=repr(self.f.d + "/bin/hsi"), HOOK="None")
        open(self.f.d + "/b2.py", "w").write(src)
        open(self.f.d + "/runner.py", "w").write(RUNNER)
        r = subprocess.run([sys.executable, "-B", self.f.d + "/runner.py", self.f.d + "/b2.py"], capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(self.f.root + "/ibucov-f-x"))

    def test_no_hsi(self):
        os.chmod(self.f.d + "/bin/hsi", 0o644)
        r = self.f.run(B)
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(self.f.S))

    def test_flux_tampered(self):
        p = self.f.script(B)
        src = open(p).read()
        m = re.search(r'^FLUX_B64 = "([^"]+)"$', src, re.M)
        bad = base64.b64encode(base64.b64decode(m.group(1)) + b" ").decode()
        open(p, "w").write(src[:m.start(1)] + bad + src[m.end(1):])
        open(self.f.d + "/runner.py", "w").write(RUNNER)
        r = subprocess.run([sys.executable, "-B", self.f.d + "/runner.py", p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(self.f.S))

    def test_dest_outside_table_root_refused(self):
        self.f.tape[3]["dest"] = "/pscratch/sd/j/josephrb/elsewhere/x.npy"
        r = self.f.run(B)
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(self.f.S))


class StepC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = Fixture()
        assert cls.f.run(A, py=PY39).returncode == 0
        assert cls.f.run(B).returncode == 0

    @classmethod
    def tearDownClass(cls):
        cls.f.close()

    def test_happy(self):
        r = self.f.run(C)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr)
        self.assertEqual(last(r), "ENS-STAGE-C DONE files=751 equal=751 exist_present=1/2")
        rec = [l.split("\t") for l in r.stdout.splitlines() if l.startswith("RECEIPT\t")]
        self.assertEqual(len(rec), 751)
        for _t, p, size, mt, h in rec:
            self.assertTrue(p.startswith(TS + "/"))
            q = self.f.S + p[len(TS):]
            s = os.lstat(q)
            self.assertEqual((int(size), int(mt), h), (s.st_size, s.st_mtime_ns, sha(open(q, "rb").read())))
        pins_rows = [x for x in rec if x[1].startswith((TS + "/bank/", TS + "/bank_detector/"))]
        self.assertEqual(len(pins_rows), 733)
        ex = steps(r, "exist")
        self.assertEqual([e["kind"] for e in ex], ["file", "MISSING"])
        s3 = steps(r, "s3r-ref")
        self.assertEqual(len(s3), 2)
        for x in s3:
            self.assertEqual(sha(base64.b64decode(x["b64"])), x["sha256"])

    def test_change_during_read(self):
        n = self.f.bank[20][0]
        p = self.f.S + "/bank/" + n
        orig = open(p, "rb").read()
        st0 = os.stat(p)
        try:
            r = self.f.run(C, spec={"grow_on_read": n})
            self.assertEqual(r.returncode, 1)
            self.assertIn("changed while it was measured", last(r))
        finally:
            os.utime(p, ns=(st0.st_atime_ns, st0.st_mtime_ns))
        self.assertEqual(self.f.run(C).returncode, 0)

    def test_symlinked_staged_dir_refused_before_any_read(self):
        out = self.f.d + "/outside"
        os.rename(self.f.S + "/clipprep", out)
        os.symlink(out, self.f.S + "/clipprep")
        try:
            r = self.f.run(C)
            self.assertEqual(r.returncode, 1)
            self.assertIn("is not our own directory under $S", last(r))
            self.assertFalse([l for l in r.stdout.splitlines() if l.startswith("RECEIPT\t")])
        finally:
            os.unlink(self.f.S + "/clipprep")
            os.rename(out, self.f.S + "/clipprep")
        self.assertEqual(self.f.run(C).returncode, 0)

    def test_mode_not_0444(self):
        p = self.f.S + "/inputs/of_inputs_5d.npz"
        os.chmod(p, 0o644)
        try:
            r = self.f.run(C)
            self.assertEqual(r.returncode, 1)
            self.assertIn("expected a regular file 0444", last(r))
        finally:
            os.chmod(p, 0o444)

    def test_missing_file_in_a_staged_input_dir(self):
        # A3 rev 4 D3: a file missing from a staged input directory is refused (no DONE)
        p = self.f.S + "/prep/ratios/L-5D-PV/ratios.json"
        out = self.f.d + "/ratios.json.away"
        os.rename(p, out)
        try:
            r = self.f.run(C)
            self.assertEqual(r.returncode, 1)
            self.assertTrue(last(r).startswith("ENS-STAGE-C FAIL "), last(r))
            self.assertIn("ratios.json", last(r))
        finally:
            os.rename(out, p)
        self.assertEqual(self.f.run(C).returncode, 0)

    def test_namespace_refused(self):
        src = sub_const(open(C).read(), S=repr(self.f.root + "/ibucov-f-x"), ROOTS=repr((self.f.root, self.f.gl)))
        open(self.f.d + "/c2.py", "w").write(src)
        open(self.f.d + "/runner.py", "w").write(RUNNER)
        r = subprocess.run([sys.executable, "-B", self.f.d + "/runner.py", self.f.d + "/c2.py"], capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("namespace", last(r))

    def test_corrupt_extra_and_link(self):
        n = self.f.bank[10][0]
        p = self.f.S + "/bank/" + n
        os.chmod(p, 0o644)
        orig = open(p, "rb").read()
        open(p, "wb").write(bytes([orig[0] ^ 1]) + orig[1:])
        os.chmod(p, 0o444)
        try:
            r = self.f.run(C)
            self.assertEqual(r.returncode, 1)
            self.assertIn("1 staged files differ", last(r))
            self.assertEqual(len([l for l in r.stdout.splitlines() if l.startswith("RECEIPT\t")]), 751)
            self.assertEqual(sum(1 for x in steps(r, "receipt") if not x["equal"]), 1)
            row = [l.split("\t") for l in r.stdout.splitlines() if l.startswith("RECEIPT\t") and l.split("\t")[1].endswith("/" + n)]
            self.assertEqual(row[0][4], sha(open(p, "rb").read()))
            self.assertNotEqual(row[0][4], self.f.bank[10][2])
        finally:
            os.chmod(p, 0o644)
            open(p, "wb").write(orig)
            os.chmod(p, 0o444)
        open(self.f.S + "/bank_detector/stray", "wb").write(b"s")
        try:
            r = self.f.run(C)
            self.assertEqual(r.returncode, 1)
            self.assertIn("extra ['stray']", last(r))
        finally:
            os.unlink(self.f.S + "/bank_detector/stray")
        os.link(p, self.f.d + "/hl")
        try:
            r = self.f.run(C)
            self.assertEqual(r.returncode, 1)
            self.assertIn("nlink 2", last(r))
        finally:
            os.unlink(self.f.d + "/hl")
        self.assertEqual(self.f.run(C).returncode, 0)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="enslaunch-"))
        self.pkg = self.d + "/pkg"
        os.makedirs(self.pkg)
        for p in (A, B, C):
            shutil.copy(p, self.pkg)
        src = open(L).read()
        os.makedirs(self.d + "/bin")
        self.lock = self.d + "/window.lock"
        open(self.lock, "w").write("token=ACK-COV2D-T1\n")
        src = sub_bash(src, SSH=self.d + "/bin/ssh", PMSET=self.d + "/bin/pmset", LOCK=self.lock,
                       CERT=self.d + "/cert.pub", OUTROOT=self.d + "/out", CAFF='""',
                       SNAPROOT=self.d + "/priv/snap", STAT=self.d + "/bin/stat")
        os.makedirs(self.d + "/priv", mode=0o700)
        self.snap = self.d + "/priv/snap"
        # stat passes through, except that it reports uid 4242 for the path named in T_FOREIGN
        self.fake("stat", 'for a; do last="$a"; done\n[ -n "${T_FOREIGN:-}" ] && [ "$last" = "$T_FOREIGN" ] && '
                          '{ /usr/bin/stat "$@" | sed "s/^[0-9]*/4242/"; exit; }\nexec /usr/bin/stat "$@"')
        self.L = self.pkg + "/connect_ensemble_stage.sh"
        open(self.L, "w").write(src)
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.fake("ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+%sS +%%Y-%%m-%%dT%%H:%%M:%%S)"'
                  % "${T_CERT:-20000}")
        self.fake("ssh", 'h=""; for a; do h="$a"; [ "$a" = dtn01.nersc.gov ] || [ "$a" = saul.nersc.gov ] && break; done\n'
                         'printf "%s\\n" "$*" >> ' + self.d + '/ssh.log\nn=$(wc -l < ' + self.d +
                  '/ssh.log | tr -d " ")\ncat > ' + self.d + '/stdin-$n\neval "rc=\\${T_RC$n:-0}"\neval "a=\\${T_AFTER$n:-}"\n'
                  '[ -n "$a" ] && eval "$a"\nexit $rc')
        self.sha = sha(open(self.L, "rb").read())

    def tearDown(self):
        shutil.rmtree(self.d)

    def fake(self, name, body):
        p = self.d + "/bin/" + name
        open(p, "w").write("#!/bin/bash\n" + body + "\n")
        os.chmod(p, 0o755)

    def go(self, *args, **env):
        os.makedirs(self.d + "/tmp", exist_ok=True)
        tmp = env.pop("TMPDIR_OVERRIDE", self.d + "/tmp")
        e = dict(os.environ, PATH=self.d + "/bin:" + os.environ["PATH"], TMPDIR=tmp, **env)
        return subprocess.run(["bash", self.L] + list(args), capture_output=True, text=True, env=e, timeout=60)

    def test_gates(self):
        self.assertEqual(self.go("0" * 64, "ACK-COV2D-T1").returncode, 3)
        self.assertEqual(self.go(self.sha, "nope").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2").returncode, 3)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", T_CERT="1000").returncode, 4)
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.d + "/out"))
        open(self.pkg + "/stage_tape_login.py", "a").write("\n")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 3)

    def test_more_gates(self):
        self.assertEqual(self.go("abc", "ACK-COV2D-T1").returncode, 2)
        self.assertEqual(self.go(self.sha).returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--other").returncode, 2)
        for f in ("stage_bank_dtn.py", "stage_receipt_login.py"):
            src = open(self.pkg + "/" + f).read()
            open(self.pkg + "/" + f, "w").write(src + "\n")
            self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 3, f)
            open(self.pkg + "/" + f, "w").write(src)
        os.unlink(self.lock)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 3)

    def test_step_failures_and_cert_per_step(self):
        r = self.go(self.sha, "ACK-COV2D-T1", T_RC1="7")
        self.assertEqual(r.returncode, 7)
        self.assertEqual(len(open(self.d + "/ssh.log").read().splitlines()), 1)
        os.unlink(self.d + "/ssh.log")
        import time; time.sleep(1.2)
        r = self.go(self.sha, "ACK-COV2D-T1", T_RC3="5")
        self.assertEqual(r.returncode, 5)
        os.unlink(self.d + "/ssh.log")
        time.sleep(1.2)
        # the cert drops under step b's wall after step a: the fake ssh writes the new cert value
        self.fake("ssh-keygen", 'v=$(cat %s/certval 2>/dev/null || echo 20000); echo "        Valid: from '
                  '2026-01-01T00:00:00 to $(TZ=UTC date -v+${v}S +%%Y-%%m-%%dT%%H:%%M:%%S)"' % self.d)
        r = self.go(self.sha, "ACK-COV2D-T1", T_AFTER1="echo 3000 > %s/certval" % self.d)
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertEqual(len(open(self.d + "/ssh.log").read().splitlines()), 1)
        out = sorted(os.listdir(self.d + "/out"))[-1]
        self.assertEqual(open(self.d + "/out/" + out + "/b-rc.txt").read().strip(), "4")

    def test_sends_the_hashed_snapshot(self):
        # cov2d: pmset runs after the hash; it rewrites a script on disk; ssh must still get the hashed bytes, and the
        # three snapshots are gone at exit (also after check-only and after a refusal)
        orig = {x: open(self.pkg + "/" + x, "rb").read()
                for x in ("stage_bank_dtn.py", "stage_tape_login.py", "stage_receipt_login.py")}
        self.fake("pmset", 'for f in %s/*.py; do echo "# changed after the hash" >> "$f"; done\n'
                  'echo "Now drawing from \'AC Power\'"' % self.pkg)
        r = self.go(self.sha, "ACK-COV2D-T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for n, x in ((1, "stage_bank_dtn.py"), (2, "stage_tape_login.py"), (3, "stage_receipt_login.py")):
            self.assertEqual(open("%s/stdin-%d" % (self.d, n), "rb").read(), orig[x], x)
            self.assertNotEqual(open(self.pkg + "/" + x, "rb").read(), orig[x])
        self.assertEqual(os.listdir(self.snap), [])
        for x, b in orig.items():
            open(self.pkg + "/" + x, "wb").write(b)
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 0)
        self.assertEqual(os.listdir(self.snap), [])
        open(self.pkg + "/stage_receipt_login.py", "a").write("\n")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 3)
        self.assertEqual(os.listdir(self.snap), [])

    def test_checkout_changed_between_copy_and_hash(self):
        # codex delta read: the HASHED file must be the snapshot. A fake shasum appends to the checkout script whose
        # bytes equal the snapshot it is about to hash; the run must still pass and send the original bytes (mutant L9
        # hashes the checkout instead and refuses)
        orig = {x: open(self.pkg + "/" + x, "rb").read()
                for x in ("stage_bank_dtn.py", "stage_tape_login.py", "stage_receipt_login.py")}
        self.fake("shasum", 'case "$3" in */ens.*/?.py) for f in %s/*.py; do cmp -s "$f" "$3" && echo "# changed '
                  'between copy and hash" >> "$f"; done ;; esac\nexec /usr/bin/shasum "$@"' % self.pkg)
        r = self.go(self.sha, "ACK-COV2D-T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for n, x in ((1, "stage_bank_dtn.py"), (2, "stage_tape_login.py"), (3, "stage_receipt_login.py")):
            self.assertEqual(open("%s/stdin-%d" % (self.d, n), "rb").read(), orig[x], x)
            self.assertNotEqual(open(self.pkg + "/" + x, "rb").read(), orig[x], x)

    def test_snapshot_parent_every_component_checked(self):
        # codex re-read B3: every component of SNAPROOT from / down is a plain directory of root or ours with no
        # group/other write, and there is no sticky exception; a failure refuses before anything is created
        priv = self.d + "/priv"
        for mode in (0o777, 0o1777, 0o720, 0o702):
            os.chmod(priv, mode)
            r = self.go(self.sha, "ACK-COV2D-T1", "--check-only")
            self.assertEqual(r.returncode, 3, (oct(mode), r.stdout))
            self.assertIn("REFUSED: %s is not a plain directory" % priv, r.stdout, oct(mode))
            self.assertEqual(os.listdir(priv), [], oct(mode))
        os.chmod(priv, 0o755)                                   # no group/other write: accepted
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(os.listdir(self.snap), [])
        self.assertEqual(os.stat(self.snap).st_mode & 0o7777, 0o700)     # created 0700
        os.chmod(self.snap, 0o770)                              # SNAPROOT itself is checked too
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("REFUSED: %s is not" % self.snap, r.stdout)

    def test_snapshot_parent_foreign_owner_refused(self):
        for p in (self.d + "/priv", self.d):                     # the parent, and an ancestor above it
            r = self.go(self.sha, "ACK-COV2D-T1", "--check-only", T_FOREIGN=p)
            self.assertEqual(r.returncode, 3, (p, r.stdout))
            self.assertIn("REFUSED: %s is not" % p, r.stdout)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 0)

    def test_snapshot_parent_symlink_refused(self):
        real = self.d + "/realpriv"
        os.makedirs(real, mode=0o700)
        os.rmdir(self.d + "/priv")
        os.symlink(real, self.d + "/priv")
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("REFUSED: %s/priv is not" % self.d, r.stdout)
        self.assertEqual(os.listdir(real), [])

    def test_tmpdir_is_never_used(self):
        # the snapshot goes under the fixed SNAPROOT whatever $TMPDIR says (the fake shasum logs what it hashes)
        t = self.d + "/opentmp"
        os.makedirs(t)
        os.chmod(t, 0o777)
        self.fake("shasum", 'echo "$3" >> %s/hashed.log\nexec /usr/bin/shasum "$@"' % self.d)
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only", TMPDIR_OVERRIDE=t)
        self.assertEqual(r.returncode, 0, r.stdout)
        hashed = [x for x in open(self.d + "/hashed.log").read().split() if x.endswith(".py")]
        self.assertEqual(len(hashed), 3, hashed)
        for h in hashed:
            self.assertTrue(h.startswith(self.snap + "/ens."), h)
        self.assertEqual(os.listdir(t), [])

    def test_absolute_helpers(self):
        # codex MAJOR 2: caffeinate and perl are not looked up on PATH
        src = open(L).read()
        blk = block(src, "# --- environment-bound constants", "# --- end of the block")
        self.assertIn('\nCAFF="/usr/bin/caffeinate -is"\n', blk)
        self.assertIn("\nPERL=/usr/bin/perl\n", blk)
        self.assertIn("\nSTAT=/usr/bin/stat\n", blk)
        self.assertEqual(src.count('$CAFF "$PERL" -e '), 1)
        self.assertNotIn(" perl -e", src)
        self.fake("perl", "exit 99")                            # a PATH perl is never run
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1").returncode, 0)

    def test_ssh_pinned_options(self):
        r = self.go(self.sha, "ACK-COV2D-T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for line in open(self.d + "/ssh.log").read().splitlines():
            self.assertTrue(line.startswith("-F /dev/null "), line)
            for o in ("-o ProxyJump=none", "-o ProxyCommand=none", "-o ForwardAgent=no", "-o StdinNull=no",
                      "-o SessionType=default", "-o User=josephrb", "-o IdentityFile=/Users/josephbailey/.ssh/nersc",
                      "-o CertificateFile=%s/cert.pub" % self.d, "-o IdentitiesOnly=yes", "-o ControlPath=none",
                      "-o BatchMode=yes"):
                self.assertIn(o + " ", line)

    def test_battery(self):
        self.fake("pmset", "echo \"Now drawing from 'Battery Power'\"")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1").returncode, 3)

    def test_sequence_and_stop(self):
        r = self.go(self.sha, "ACK-COV2D-T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = open(self.d + "/ssh.log").read().splitlines()
        self.assertEqual(len(log), 3)
        self.assertTrue(log[0].endswith("dtn01.nersc.gov exec timeout -k 10 5400 env -i PATH=/usr/bin:/bin LC_ALL=C "
                                        "nice -n 19 /usr/bin/python3 -I -B -S -"), log[0])
        self.assertTrue(log[1].endswith("saul.nersc.gov exec timeout -k 10 5400 nice -n 19 /global/homes/j/josephrb/"
                                        ".conda/envs/root_6_28/bin/python3 -I -B -S -"), log[1])
        self.assertTrue(log[2].endswith("saul.nersc.gov exec timeout -k 10 3600 env -i PATH=/usr/bin:/bin LC_ALL=C "
                                        "nice -n 19 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -S -"))
        out = [os.path.join(self.d, "out", x) for x in os.listdir(self.d + "/out")][0]
        for x in ("a-rc.txt", "b-rc.txt", "c-rc.txt", "remote-commands.txt", "script-sha256.txt", "window.txt"):
            self.assertTrue(os.path.exists(out + "/" + x), x)
        os.unlink(self.d + "/ssh.log")
        import time; time.sleep(1.2)          # OUT is run-<UTC seconds>: a second launch in the same second refuses
        r = self.go(self.sha, "ACK-COV2D-T1", T_RC2="1")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(open(self.d + "/ssh.log").read().splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
