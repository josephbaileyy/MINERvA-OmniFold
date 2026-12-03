"""Tests for IBUCOV-F's binding package: the remote helper on a fake tree (O_NOATIME injected by the harness only, as
CENTER2D's fetch tests do, since macOS has none), the local decisions, make_config, gen_connect, and the wrapper's
local gates in --check-only mode. Nothing here connects anywhere.
run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -I -B test_ibucov_f_connect.py
"""
import contextlib
import copy
import hashlib
import io
import json
import re
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import warnings
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REMOTE = HERE / "ibucov_f_remote.py"


def find_repo() -> Path:
    env = os.environ.get("IBUCOVF_REPO")
    if env:
        return Path(env)
    for p in HERE.parents:
        if (p / "nd-unfolding").is_dir() and (p / "2d-unfolding").is_dir():
            return p
    raise RuntimeError("repository not found; set IBUCOVF_REPO")


REPO = find_repo()
import ibucov_f_decide as dec       # noqa: E402
import ibucov_f_jobs as jobs        # noqa: E402
import ibucov_f_readout as ro       # noqa: E402
import make_config as mc            # noqa: E402

INJECT = ("import os, sys; os.O_NOATIME = 0; ns = {'__name__': 'remote'}; p = %r; "
          "exec(compile(open(p).read(), p, 'exec'), ns); "
          "ns['NS_PREFIX'] = sys.argv[1]; ns['ROOTS'] = (os.path.dirname(sys.argv[1]),); sys.exit(ns['main'](['remote'] + sys.argv[2:]))" % str(REMOTE))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def remote(prefix, *args):
    return subprocess.run([sys.executable, "-I", "-B", "-c", INJECT, prefix, *args], capture_output=True)


def freeze_atime(p: Path):
    s = os.lstat(p)
    os.utime(p, ns=(s.st_mtime_ns + 3600 * 10 ** 9, s.st_mtime_ns))


class Remote(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(os.path.realpath(self.td.name))
        self.src = self.root / "src"
        self.src.mkdir()
        self.ns = self.root / "ibucov-f-x"
        self.ns.mkdir()

    def tearDown(self):
        self.td.cleanup()

    def mk(self, name, data=b"payload", where=None):
        p = (where or self.src) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        freeze_atime(p)
        return p

    def out(self, name, data):
        """A product in the namespace's out/, where fetch reads."""
        return self.mk(name, data, self.ns / "out")

    def test_no_o_noatime_refuses(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(REMOTE), "fetch", str(self.src), "out", "a"], capture_output=True)
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"O_NOATIME", r.stderr)

    def test_stat(self):
        a = self.mk("a")
        os.symlink(a, self.src / "l")
        r = remote(str(self.root) + "/ibucov-f-", "stat", str(a), str(self.src / "l"), str(self.src / "none"))
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = [ln.split("\t") for ln in r.stdout.decode().splitlines()]
        self.assertEqual([x[1] for x in rows], ["file", "link", "MISSING"])
        self.assertEqual(int(rows[0][2]), len(b"payload"))

    def test_stage_copies_at_digest(self):
        a = self.mk("a", b"x" * 1000)
        dst = self.ns / "stage" / "a"
        r = remote(str(self.root) + "/ibucov-f-", "stage", str(self.ns), str(a), str(dst), sha(b"x" * 1000))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(dst.read_bytes(), b"x" * 1000)
        self.assertEqual(os.stat(dst).st_mode & 0o777, 0o444)
        self.assertIn(b"STAGED", r.stdout)

    def test_stage_refusals(self):
        a = self.mk("a", b"y")
        pre = str(self.root) + "/ibucov-f-"
        r = remote(pre, "stage", str(self.ns), str(a), str(self.ns / "b"), "0" * 64)
        self.assertEqual(r.returncode, 9)
        self.assertFalse((self.ns / "b").exists())                 # a wrong digest leaves nothing behind
        (self.ns / "c").write_bytes(b"old")
        r = remote(pre, "stage", str(self.ns), str(a), str(self.ns / "c"), sha(b"y"))
        self.assertEqual(r.returncode, 9)
        self.assertEqual((self.ns / "c").read_bytes(), b"old")     # nothing is overwritten
        r = remote(pre, "stage", str(self.ns), str(a), str(self.root / "outside"), sha(b"y"))
        self.assertEqual(r.returncode, 9)
        self.assertFalse((self.root / "outside").exists())
        r = remote(pre, "stage", str(self.root / "elsewhere"), str(a), str(self.root / "elsewhere/x"), sha(b"y"))
        self.assertEqual(r.returncode, 9)
        os.symlink(a, self.src / "lnk")
        r = remote(pre, "stage", str(self.ns), str(self.src / "lnk"), str(self.ns / "d"), sha(b"y"))
        self.assertEqual(r.returncode, 9)

    def test_fetch_catches_a_moved_atime(self):
        a = self.out("a", b"q")
        s = os.lstat(a)
        os.utime(a, ns=(s.st_mtime_ns - 10 ** 9, s.st_mtime_ns))
        r = remote(str(self.root) + "/ibucov-f-", "fetch", str(self.ns), "out", "a")
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"atime moved", r.stderr)

    def test_stage_dst_dotdot_cannot_escape_the_namespace(self):
        """A raw DST whose resolved parent is inside NS but whose components walk out and back (a missing component,
        then ..) must refuse before makedirs, so nothing is created outside NS and nothing is copied."""
        a = self.mk("a", b"v")
        pre = str(self.root) + "/ibucov-f-"
        (self.root / "ibucov-f-xy").mkdir()                 # a sibling namespace whose name extends NS's
        for dst in (f"{self.ns}/../esc/../ibucov-f-x/g", f"{self.ns}/sub/../g", f"{self.ns}/./g", f"{self.ns}//g",
                    f"{self.ns}y/g"):
            with self.subTest(dst=dst):
                r = remote(pre, "stage", str(self.ns), str(a), dst, sha(b"v"))
                self.assertEqual(r.returncode, 9, r.stderr)
                self.assertIn(b"is not a plain real path under", r.stderr)
                self.assertFalse((self.root / "esc").exists())
                self.assertFalse((self.ns / "sub").exists())
                self.assertFalse((self.ns / "g").exists())
                self.assertFalse((self.root / "ibucov-f-xy" / "g").exists())

    def test_stage_dst_through_a_symlinked_dir_refuses(self):
        a = self.mk("a", b"v")
        os.symlink(self.src, self.ns / "lnkdir")
        r = remote(str(self.root) + "/ibucov-f-", "stage", str(self.ns), str(a), str(self.ns / "lnkdir" / "h"), sha(b"v"))
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertFalse((self.src / "h").exists())

    def test_stage_closes_the_source_when_the_dst_open_fails(self):
        """A destination-open error other than EEXIST refuses (exit 9) with every descriptor it opened closed."""
        a = self.mk("a", b"v")
        track = ("import os, sys; os.O_NOATIME = 0; ns = {'__name__': 'remote'}; p = %r; "
                 "exec(compile(open(p).read(), p, 'exec'), ns); ro, rc = os.open, os.close; live = set()\n"
                 "def op(path, fl, *a):\n"
                 "    if fl & os.O_CREAT:\n"
                 "        raise PermissionError('dst open refused')\n"
                 "    fd = ro(path, fl, *a); live.add(fd); return fd\n"
                 "def cl(fd):\n"
                 "    live.discard(fd); return rc(fd)\n"
                 "os.open = op; os.close = cl; ns['NS_PREFIX'] = sys.argv[1]; ns['ROOTS'] = (os.path.dirname(sys.argv[1]),)\n"
                 "r = ns['main'](['remote'] + sys.argv[2:]); print('LIVE', len(live)); sys.exit(r)" % str(REMOTE))
        r = subprocess.run([sys.executable, "-I", "-B", "-c", track, str(self.root) + "/ibucov-f-", "stage", str(self.ns),
                            str(a), str(self.ns / "i"), sha(b"v")], capture_output=True)
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(b"PermissionError", r.stderr)
        self.assertIn(b"LIVE 0", r.stdout)
        self.assertFalse((self.ns / "i").exists())

    def test_production_roots_and_prefix(self):
        """The bound constants: a namespace is spelled under /pscratch and may resolve under /pscratch (login) or
        /global/pscratch (dtn01)."""
        ns = {"__name__": "remote"}
        exec(compile(REMOTE.read_text(), str(REMOTE), "exec"), ns)
        self.assertEqual(ns["ROOTS"], ("/pscratch/sd/j/josephrb", "/global/pscratch/sd/j/josephrb"))
        self.assertEqual(ns["STEM"], "ibucov-f-")
        self.assertEqual(ns["NS_PREFIX"], "/pscratch/sd/j/josephrb/ibucov-f-")

    def alt_root(self):
        """A DTN-like layout: the spelling root `ps` is a symlink to the canonical second root `global/ps`."""
        real = self.root / "global" / "ps"
        (real / "ibucov-f-x").mkdir(parents=True)
        os.symlink(real, self.root / "ps")
        return self.root / "ps", real

    def run_roots(self, spell, roots, *args):
        inj = ("import os, sys; os.O_NOATIME = 0; ns = {'__name__': 'remote'}; p = %r; "
               "exec(compile(open(p).read(), p, 'exec'), ns); ns['NS_PREFIX'] = sys.argv[1]; "
               "ns['ROOTS'] = tuple(sys.argv[2].split(':')); sys.exit(ns['main'](['remote'] + sys.argv[3:]))" % str(REMOTE))
        return subprocess.run([sys.executable, "-I", "-B", "-c", inj, f"{spell}/ibucov-f-", ":".join(map(str, roots)),
                               *args], capture_output=True)

    def test_stage_and_fetch_under_the_second_canonical_root(self):
        spell, real = self.alt_root()
        ns = spell / "ibucov-f-x"
        a = self.mk("a", b"dtn")
        r = self.run_roots(spell, (spell, real), "stage", str(ns), str(a), str(ns / "stage" / "laterals" / "a"), sha(b"dtn"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((real / "ibucov-f-x" / "stage" / "laterals" / "a").read_bytes(), b"dtn")
        self.assertIn(f"STAGED\t{a}\t{ns}/stage/laterals/a\t".encode(), r.stdout)    # the spelling given is kept
        r = self.run_roots(spell, (spell, real), "stage", str(ns), str(a), f"{ns}/../esc/../ibucov-f-x/g", sha(b"dtn"))
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertFalse((real / "esc").exists())
        self.mk("o", b"out", real / "ibucov-f-x" / "out")
        r = self.run_roots(spell, (spell, real), "fetch", str(ns), "out", "o")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_first_root_alone_refuses_a_namespace_resolving_under_the_second(self):
        spell, real = self.alt_root()
        a = self.mk("a", b"dtn")
        ns = spell / "ibucov-f-x"
        r = self.run_roots(spell, (spell,), "stage", str(ns), str(a), str(ns / "b"), sha(b"dtn"))
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(b"is not a real [a-z0-9-]+ directory directly under", r.stderr)
        self.assertFalse((real / "ibucov-f-x" / "b").exists())

    def test_a_namespace_resolving_outside_every_root_refuses(self):
        spell, real = self.alt_root()
        other = self.root / "other"
        (other / "ibucov-f-x").mkdir(parents=True)
        os.symlink(other, self.root / "ps2")
        a = self.mk("a", b"dtn")
        ns = self.root / "ps2" / "ibucov-f-x"
        r = self.run_roots(self.root / "ps2", (self.root / "ps2", real), "stage", str(ns), str(a), str(ns / "b"), sha(b"dtn"))
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertFalse((other / "ibucov-f-x" / "b").exists())
        r = self.run_roots(self.root / "ps2", (self.root / "ps2", real), "fetch", str(ns), "out", "a")
        self.assertEqual(r.returncode, 9, r.stderr)

    def test_stage_namespace_must_be_one_plain_directory(self):
        a = self.mk("a", b"v")
        pre = str(self.root) + "/ibucov-f-"
        nested = self.ns / "deeper"
        nested.mkdir()
        os.symlink(self.ns, self.root / "ibucov-f-lnk")      # refused as a namespace, before any DST check
        for bad in (nested, self.root / "ibucov-f-X", self.root / "ibucov-f-", self.root / "ibucov-f-lnk"):
            with self.subTest(ns=str(bad)):
                r = remote(pre, "stage", str(bad), str(a), str(bad / "j"), sha(b"v"))
                self.assertEqual(r.returncode, 9, r.stderr)
                self.assertIn(b"is not a real [a-z0-9-]+ directory directly under", r.stderr)
                self.assertFalse((bad / "j").exists())

    def test_stage_a_directory_refuses(self):
        os.mkdir(self.src / "d")
        r = remote(str(self.root) + "/ibucov-f-", "stage", str(self.ns), str(self.src / "d"), str(self.ns / "dd"), "0" * 64)
        self.assertEqual(r.returncode, 9)
        self.assertFalse((self.ns / "dd").exists())

    def test_stage_catches_a_moved_atime(self):
        a = self.mk("a", b"z")
        s = os.lstat(a)
        os.utime(a, ns=(s.st_mtime_ns - 10 ** 9, s.st_mtime_ns))     # relatime would move it on read
        r = remote(str(self.root) + "/ibucov-f-", "stage", str(self.ns), str(a), str(self.ns / "e"), sha(b"z"))
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"atime moved", r.stderr)
        self.assertFalse((self.ns / "e").exists())                 # nothing is left behind

    def test_stage_removes_the_copy_when_chmod_fails(self):
        a = self.mk("a", b"w")
        nochmod = ("import os, sys; os.O_NOATIME = 0; ns = {'__name__': 'remote'}; p = %r; "
                   "exec(compile(open(p).read(), p, 'exec'), ns)\n"
                   "def ch(*a, **k):\n"
                   "    raise PermissionError('chmod refused')\n"
                   "os.fchmod = ch; ns['NS_PREFIX'] = sys.argv[1]; ns['ROOTS'] = (os.path.dirname(sys.argv[1]),); sys.exit(ns['main'](['remote'] + sys.argv[2:]))"
                   % str(REMOTE))
        r = subprocess.run([sys.executable, "-I", "-B", "-c", nochmod, str(self.root) + "/ibucov-f-", "stage", str(self.ns),
                            str(a), str(self.ns / "f"), sha(b"w")], capture_output=True)
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertFalse((self.ns / "f").exists())

    def test_fetch_outside_the_namespace_refuses(self):
        pre = str(self.root) + "/ibucov-f-"
        self.mk("a", b"q", self.src / "out")
        r = remote(pre, "fetch", str(self.src), "out", "a")
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"is not a real [a-z0-9-]+ namespace", r.stderr)
        os.symlink(self.src, self.root / "ibucov-f-link")
        r = remote(pre, "fetch", str(self.root / "ibucov-f-link"), "out", "a")
        self.assertEqual(r.returncode, 9)
        deep = self.ns / "deploy"                       # a real directory below a namespace is not a namespace
        self.mk("a", b"q", deep / "out")
        r = remote(pre, "fetch", str(deep), "out", "a")
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"is not a real [a-z0-9-]+ namespace", r.stderr)

    def test_fetch_reads_only_an_out_dir_of_the_namespace(self):
        """fetch NS OUT NAME reads NS/OUT/NAME for OUT = out or out-<[a-z0-9]+> only, never NS/NAME or another
        directory of NS, and refuses when NS/OUT is a symlink."""
        pre = str(self.root) + "/ibucov-f-"
        for sub in ("deploy", "out-", "out-X", "out-a/b", "..", "jobs"):
            with self.subTest(sub=sub):
                if "/" not in sub and sub != "..":
                    self.mk("a", b"q", self.ns / sub)
                r = remote(pre, "fetch", str(self.ns), sub, "a")
                self.assertEqual(r.returncode, 9, r.stderr)
                self.assertIn(b"is not out or out-", r.stderr)
        self.mk("a", b"g", self.ns / "out-gpurepro")
        r = remote(pre, "fetch", str(self.ns), "out-gpurepro", "a")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_fetch_reads_only_the_namespace_out_dir(self):
        """fetch NS out NAME reads NS/out/NAME, never NS/NAME, and refuses when NS/out is a symlink."""
        pre = str(self.root) + "/ibucov-f-"
        self.mk("top", b"t", self.ns)
        r = remote(pre, "fetch", str(self.ns), "out", "top")
        self.assertEqual(r.returncode, 9)
        self.out("a", b"q")
        r = remote(pre, "fetch", str(self.ns), "out", "a")
        self.assertEqual(r.returncode, 0, r.stderr)
        other = self.root / "ibucov-f-y"
        other.mkdir()
        os.symlink(self.src, other / "out")
        self.mk("a", b"q")
        r = remote(pre, "fetch", str(other), "out", "a")
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"out is not a real path", r.stderr)

    def test_fetch_catches_a_file_that_changes_while_read(self):
        a = self.out("a", b"q" * 100)
        grow = ("import os, sys; os.O_NOATIME = 0; ns = {'__name__': 'remote'}; p = %r; "
                "exec(compile(open(p).read(), p, 'exec'), ns); real = os.read; hit = []\n"
                "def rd(fd, n):\n"
                "    b = real(fd, n)\n"
                "    if not hit:\n"
                "        hit.append(1); st = os.lstat(%r)\n"
                "        open(%r, 'ab').write(b'more'); os.utime(%r, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))\n"
                "    return b\n"
                "os.read = rd; ns['NS_PREFIX'] = sys.argv[1]; ns['ROOTS'] = (os.path.dirname(sys.argv[1]),); sys.exit(ns['main'](['remote'] + sys.argv[2:]))"
                % (str(REMOTE), str(a), str(a), str(a)))
        r = subprocess.run([sys.executable, "-I", "-B", "-c", grow, str(self.root) + "/ibucov-f-", "fetch", str(self.ns),
                            "out", "a"], capture_output=True)
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(b"changed while it was read", r.stderr)

    def test_fetch(self):
        self.out("a", b"1")
        self.out("b", b"22")
        pre = str(self.root) + "/ibucov-f-"
        r = remote(pre, "fetch", str(self.ns), "out", "a", "b")
        self.assertEqual(r.returncode, 0, r.stderr)
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
            names = t.getnames()
            man = t.extractfile("MANIFEST.tsv").read().decode()
        self.assertEqual(names, ["a", "b", "MANIFEST.tsv"])
        self.assertIn(f"b\t2\t{sha(b'22')}", man)
        outside = self.mk("outside", b"secret", self.ns)
        self.assertEqual(remote(pre, "fetch", str(self.ns), "out", "../outside").returncode, 9)
        os.symlink(outside, self.ns / "out" / "lnk")
        self.assertEqual(remote(pre, "fetch", str(self.ns), "out", "lnk").returncode, 9)
        os.mkdir(self.ns / "out" / "adir")
        self.assertEqual(remote(pre, "fetch", str(self.ns), "out", "adir").returncode, 9)
        self.assertEqual(remote(pre, "fetch", str(self.ns), "out", "missing").returncode, 9)
        self.assertEqual(remote("/x", "nomode", "a").returncode, 9)


def write_cfg(td: Path) -> Path:
    cfg = mc.build(REPO, "/pscratch/sd/j/josephrb/ibucov-f-test")
    p = td / "config.json"
    p.write_text(json.dumps(cfg))
    return p


def stat_rows(cfg: dict, size_of=None, drop=None, kind="file") -> str:
    rows = []
    for p, size in sorted(dec.inputs(cfg).items()):
        if p == drop:
            continue
        s = size if size is not None else 1000
        if size_of and p in size_of:
            s = size_of[p]
        rows.append(f"{p}\t{kind}\t{s}\t1794000000000000000\t1794600000000000000\t1")
    return "\n".join(rows) + "\n"


SQ = """+------+
|                             File system | Space used | Space quota | Space used (%) | Inode used | Inode quota | Inode used (%) |
|                                pscratch |   {used} |    20.00TiB |          83.8% |      1.39M |      10.00M |          13.9% |
"""


GUARD = HERE / "ibucov_f_stage_guard.py"
REMAP = HERE / "ibucov_f_remap.py"
REMOTE_697 = "697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892"     # rev 4's measured helper (bac9e099)
REMOTE_SHIM = ("import os, sys; os.O_NOATIME = 0; ns = {'__name__': 'remote'}; "
               "exec(compile(sys.stdin.read(), 'remote', 'exec'), ns); p = os.environ['T_PREFIX']; "
               "ns['NS_PREFIX'] = p; ns['ROOTS'] = (os.path.dirname(p),); sys.exit(ns['main'](['remote'] + sys.argv[1:]))")
GUARD_INJECT = """import json, os, sys
ns = {'__name__': 'guard'}
p = %r
exec(compile(open(p).read(), p, 'exec'), ns)
ns['RUN'] = [sys.executable, '-I', '-B', '-c', %r]
ns['CFS'] = (os.environ['T_CFS'],)
ns['CFS_ROOT'] = os.environ['T_CFS_ROOT']
ns['READ_ROOTS'] = tuple(os.environ['T_READ'].split(':'))
ns['CFS_READ_HOSTS'] = tuple(h for h in os.environ['T_HOSTS'].split(':') if h)
opened, real = [], os.open
def op(path, *a, **k):
    opened.append(str(path))
    return real(path, *a, **k)
os.open = op
import builtins, hashlib
ropen = builtins.open
def bop(f, *a, **k):
    opened.append(str(f))
    return ropen(f, *a, **k)
builtins.open = bop
sp = ns['subprocess']
rrun = sp.run
def run(cmd, input=None, **k):
    print('INPUT ' + hashlib.sha256(input or b'').hexdigest(), file=sys.stderr, flush=True)
    return rrun(cmd, input=input, **k)
sp.run = run
rc = ns['main'](['-'] + sys.argv[1:])
print('OPENED ' + json.dumps(opened), file=sys.stderr)
sys.exit(rc)
""" % (str(GUARD), REMOTE_SHIM)


class StageGuard(unittest.TestCase):
    """ibucov_f_stage_guard.py: the resolved-path allowlist and the 697e3099 check, in front of the unchanged helper.
    The fake tree: READ_ROOTS = root/ps/josephrb/ and root/gps/josephrb/ (the two pscratch spellings), CFS =
    root/cfs with CFS_ROOT = root/cfs/m3246/, and outside every root root/dvs (another CFS mount) and
    root/ps/other/ (another user's pscratch)."""
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(os.path.realpath(self.td.name))
        self.ps = self.root / "ps" / "josephrb"
        self.gps = self.root / "gps" / "josephrb"
        self.src = self.ps / "src"
        self.src.mkdir(parents=True)
        self.gps.mkdir(parents=True)
        self.ns = self.root / "ibucov-f-x"
        self.ns.mkdir()
        self.cfs = self.root / "cfs"
        self.m3246 = self.cfs / "m3246"

    def tearDown(self):
        self.td.cleanup()

    def mk(self, name, data=b"payload", where=None):
        p = (where or self.src) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        freeze_atime(p)
        return p

    def run_guard(self, hosts, remote, *args):
        env = dict(os.environ, T_PREFIX=f"{self.root}/ibucov-f-", T_CFS=str(self.cfs), T_CFS_ROOT=f"{self.m3246}/",
                   T_READ=f"{self.ps}/:{self.gps}/", T_HOSTS=hosts)
        r = subprocess.run([sys.executable, "-I", "-B", "-c", GUARD_INJECT, str(remote), *args], env=env,
                           capture_output=True)
        line = [ln for ln in r.stderr.decode().splitlines() if ln.startswith("OPENED ")]
        return r, (json.loads(line[-1][7:]) if line else None)

    def stage1(self, hosts, src, data, name="a", remote=REMOTE):
        return self.run_guard(hosts, remote, "stage", str(self.ns), str(src), str(self.ns / "stage" / name), sha(data))

    def refused_before_open(self, r, opened):
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(b"is not an allowed source on ", r.stderr)
        self.assertEqual(opened, [])
        self.assertNotIn(b"GUARD host=", r.stderr)
        self.assertFalse((self.ns / "stage").exists())

    def test_production_constants(self):
        ns = {"__name__": "guard"}
        exec(compile(GUARD.read_text(), str(GUARD), "exec"), ns)
        self.assertEqual(ns["CFS"], ("/global/cfs",))
        self.assertEqual(ns["CFS_ROOT"], "/global/cfs/cdirs/m3246/")
        self.assertEqual(ns["READ_ROOTS"], ("/pscratch/sd/j/josephrb/", "/global/pscratch/sd/j/josephrb/"))
        self.assertEqual(ns["CFS_READ_HOSTS"], ("dtn01",))
        self.assertEqual(ns["REMOTE_SHA"], REMOTE_697)
        self.assertEqual(sha(REMOTE.read_bytes()), REMOTE_697)                 # the helper beside it is byte-exact
        self.assertEqual(ns["RUN"], ["/usr/bin/python3", "-I", "-B", "-"])

    def test_a_pscratch_stage_runs_the_verified_helper_and_says_where(self):
        a = self.mk("a", b"plain")
        r, opened = self.stage1("", a, b"plain")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"STAGED\t{a}\t{self.ns}/stage/a\t".encode(), r.stdout)
        self.assertEqual((self.ns / "stage" / "a").read_bytes(), b"plain")
        self.assertEqual(opened, [str(REMOTE)])                 # the guard opened the helper alone, once, by any opener
        self.assertIn(f"INPUT {REMOTE_697}", r.stderr.decode().splitlines())  # the child got exactly the hashed bytes
        line = [ln for ln in r.stderr.decode().splitlines() if ln.startswith("GUARD ")]
        self.assertEqual(line, [f"GUARD host={os.uname().nodename} python={sys.version.split()[0]} remote_sha={REMOTE_697}"])

    def test_the_second_pscratch_spelling_is_allowed(self):
        g = self.mk("g", b"dtn", self.gps / "x")
        r, _ = self.stage1("", g, b"dtn", "g")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_m3246_cfs_only_on_a_listed_host(self):
        c = self.mk("c", b"cv", self.m3246 / "xr")
        me = os.uname().nodename.split(".")[0]
        r, _ = self.stage1(f"other01:{me}", c, b"cv", "c")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.ns / "stage" / "c").read_bytes(), b"cv")
        (self.ns / "stage" / "c").chmod(0o644)
        (self.ns / "stage" / "c").unlink()
        (self.ns / "stage").rmdir()
        for hosts in ("", "nosuchhost01"):
            self.refused_before_open(*self.stage1(hosts, c, b"cv", "c"))

    def test_cfs_outside_m3246_refuses_even_on_a_listed_host(self):
        c = self.mk("c", b"x", self.cfs / "other")
        me = os.uname().nodename.split(".")[0]
        self.refused_before_open(*self.stage1(me, c, b"x", "c"))

    def test_another_cfs_mount_refuses_everywhere(self):
        d = self.mk("c", b"cv", self.root / "dvs" / "cfs" / "m3246")             # /dvs_ro/cfs: no measured row
        me = os.uname().nodename.split(".")[0]
        for hosts in ("", me):
            self.refused_before_open(*self.stage1(hosts, d, b"cv", "c"))

    def test_another_users_pscratch_and_an_unknown_root_refuse_everywhere(self):
        me = os.uname().nodename.split(".")[0]
        for p in (self.mk("o", b"o", self.root / "ps" / "other"), self.mk("u", b"u", self.root / "elsewhere"),
                  self.mk("s", b"s", self.root / "ps" / "josephrbx")):                # a sibling of the root
            for hosts in ("", me):
                self.refused_before_open(*self.stage1(hosts, p, p.read_bytes(), "x"))

    def test_a_link_from_pscratch_into_cfs_refuses_off_a_listed_host(self):
        self.mk("c", b"cv", self.m3246 / "xr")
        os.symlink(self.m3246 / "xr", self.src / "via")
        self.refused_before_open(*self.stage1("", self.src / "via" / "c", b"cv", "c"))

    def test_a_link_from_pscratch_into_m3246_is_cfs_on_a_listed_host(self):
        self.mk("c", b"cv", self.m3246 / "xr")
        os.symlink(self.m3246 / "xr", self.src / "via")
        me = os.uname().nodename.split(".")[0]
        r, _ = self.stage1(me, self.src / "via" / "c", b"cv", "c")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_link_from_pscratch_into_another_mount_refuses_everywhere(self):
        self.mk("c", b"cv", self.root / "dvs" / "cfs")
        os.symlink(self.root / "dvs" / "cfs", self.src / "via")
        me = os.uname().nodename.split(".")[0]
        for hosts in ("", me):
            self.refused_before_open(*self.stage1(hosts, self.src / "via" / "c", b"cv", "c"))

    def test_a_dotdot_escape_from_pscratch_refuses(self):
        self.mk("u", b"u", self.root / "elsewhere")
        self.refused_before_open(*self.stage1("", f"{self.src}/../../../elsewhere/u", b"u", "u"))

    def test_a_cfs_spelling_is_held_to_the_cfs_rule_whatever_it_resolves_to(self):
        a = self.mk("a", b"plain")
        self.cfs.mkdir()
        os.symlink(self.src, self.m3246)                                       # cfs/m3246 -> pscratch
        self.refused_before_open(*self.stage1("", self.m3246 / "a", b"plain"))
        me = os.uname().nodename.split(".")[0]
        self.refused_before_open(*self.stage1(me, self.m3246 / "a", b"plain"))  # resolved outside CFS_ROOT

    def test_one_bad_source_refuses_the_whole_call(self):
        a = self.mk("a", b"plain")
        d = self.mk("c", b"cv", self.root / "dvs")
        r, opened = self.run_guard("", REMOTE, "stage", str(self.ns), str(a), str(self.ns / "stage" / "a"), sha(b"plain"),
                                   str(d), str(self.ns / "stage" / "c"), sha(b"cv"))
        self.refused_before_open(r, opened)

    def test_a_helper_other_than_697e3099_refuses(self):
        a = self.mk("a", b"plain")
        other = self.root / "remote.py"
        other.write_bytes(REMOTE.read_bytes() + b"\n")
        r, opened = self.stage1("", a, b"plain", remote=other)
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(f"is not {REMOTE_697}".encode(), r.stderr)
        self.assertEqual(opened, [str(other)])
        self.assertNotIn(b"GUARD host=", r.stderr)
        self.assertFalse((self.ns / "stage").exists())

    def test_a_linked_helper_refuses(self):
        a = self.mk("a", b"plain")
        os.symlink(REMOTE, self.root / "remote.py")
        r, _ = self.stage1("", a, b"plain", remote=self.root / "remote.py")
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertFalse((self.ns / "stage").exists())

    def test_usage_refuses_before_anything_is_opened(self):
        a = str(self.mk("a", b"plain"))
        for args in (("fetch", str(self.ns), "out", "a"), ("stage", str(self.ns), a, str(self.ns / "stage" / "a")),
                     ("stage", str(self.ns)), ("stat", a, a, a, a),
                     ("stage", str(self.ns), a, str(self.ns / "stage" / "a"), sha(b"plain"), a)):
            r, opened = self.run_guard("", REMOTE, *args)
            self.assertEqual(r.returncode, 9, (args, r.stderr))
            self.assertIn(b"usage", r.stderr)
            self.assertEqual(opened, [])

    def test_the_helpers_own_refusal_passes_through(self):
        a = self.mk("a", b"plain")
        r, _ = self.run_guard("", REMOTE, "stage", str(self.ns), str(a), str(self.ns / "stage" / "a"), "0" * 64)
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(f"{a} sha256 ".encode(), r.stderr)                   # the helper's message, not the guard's
        self.assertNotIn(b"STAGED", r.stdout)


REMAP_INJECT = ("import sys; ns = {'__name__': 'remap'}; p = %r; exec(compile(open(p).read(), p, 'exec'), ns); "
                "ns['PREFIX'] = sys.argv[1]; sys.exit(ns['main'](['remap'] + sys.argv[2:]))" % str(REMAP))
OLD_UNI = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root"


def g2r_map(path: Path, omnifile=OLD_UNI, size=1234, **change):
    """A miss map as g2r_prepare.py:103 writes it (np.savez; omnifile a str realpath, omnifile_size an int)."""
    arrays = {"miss_rows": np.array([3, 5, 8, 13], dtype=np.int64), "truth_rows": np.array([21, 34, 55, 89], dtype=np.int64),
              "n_signal": np.array(100), "n_truth": np.array(130), "omnifile": np.array(omnifile),
              "omnifile_size": np.array(size)}
    arrays.update(change)
    np.savez(path, **{k: v for k, v in arrays.items() if v is not None})
    return path


class Remap(unittest.TestCase):
    """ibucov_f_remap.py: G2R's map re-pathed to the staged $UNI (cov2d's conditions 1-3 and 5)."""
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(os.path.realpath(self.td.name))
        self.ns = self.root / "ibucov-f-run2"
        self.stage = self.ns / "stage"
        self.stage.mkdir(parents=True)
        self.uni = self.stage / "uni.root"
        self.uni.write_bytes(b"u" * 1234)
        self.map = g2r_map(self.stage / "g2r_map.npz")
        self.out = self.stage / "g2r_map_uni-staged.npz"

    def tearDown(self):
        self.td.cleanup()

    def args(self, **kw):
        a = {"ns": self.ns, "map": self.map, "sha": sha(self.map.read_bytes()), "out": self.out, "old": OLD_UNI,
             "new": self.uni, "size": "1234"}
        a.update(kw)
        return [str(a[k]) for k in ("ns", "map", "sha", "out", "old", "new", "size")]

    def run_remap(self, *args, prefix=None):
        return subprocess.run([sys.executable, "-I", "-B", "-c", REMAP_INJECT, prefix or f"{self.root}/ibucov-f-", *args],
                              capture_output=True)

    def test_production_prefix(self):
        ns = {"__name__": "remap"}
        exec(compile(REMAP.read_text(), str(REMAP), "exec"), ns)
        self.assertEqual(ns["PREFIX"], "/pscratch/sd/j/josephrb/ibucov-f-")

    def test_the_writer_is_numpys_byte_for_byte(self):
        ns = {"__name__": "remap"}
        exec(compile(REMAP.read_text(), str(REMAP), "exec"), ns)
        for s_ in (OLD_UNI, "/pscratch/sd/j/josephrb/ibucov-f-run2/stage/runEventLoopOmniFold_MEFHC_universes_full.root",
                   "a", "x" * 61, "y" * 200):
            b = io.BytesIO()
            np.save(b, np.array(s_))
            self.assertEqual(ns["npy_str"](s_), b.getvalue(), len(s_))
        for n in (0, 1234, 171117087867):
            b = io.BytesIO()
            np.save(b, np.array(n))
            self.assertEqual(ns["npy_i8"](n), b.getvalue())

    def test_remap_keeps_every_array_and_moves_only_omnifile(self):
        r = self.run_remap(*self.args())
        self.assertEqual(r.returncode, 0, r.stderr)
        f = r.stdout.decode().rstrip("\n").split("\t")
        self.assertEqual(f, ["REMAPPED", str(self.map), sha(self.map.read_bytes()), str(self.out),
                             sha(self.out.read_bytes()), str(self.uni), "1234"])
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o444)
        with np.load(self.map, allow_pickle=False) as zb, np.load(self.out, allow_pickle=False) as zu:
            self.assertEqual(zb.files, zu.files)
            self.assertEqual(str(zu["omnifile"]), str(self.uni))
            self.assertEqual(int(zu["omnifile_size"]), 1234)
            self.assertEqual(zu["omnifile"].shape, ())
            for k in ("miss_rows", "truth_rows", "n_signal", "n_truth", "omnifile_size"):
                self.assertEqual((zu[k].dtype, zu[k].shape, zu[k].tobytes()), (zb[k].dtype, zb[k].shape, zb[k].tobytes()), k)
        with zipfile.ZipFile(self.map) as a, zipfile.ZipFile(self.out) as b:
            self.assertEqual([(i.filename, i.compress_type, i.date_time) for i in a.infolist()],
                             [(i.filename, i.compress_type, i.date_time) for i in b.infolist()])
            for n in a.namelist():
                if n != "omnifile.npy":
                    self.assertEqual(a.read(n), b.read(n), n)

    def refused(self, r, why=b""):
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(why, r.stderr)
        self.assertFalse(self.out.exists())

    def test_the_bound_digest_is_checked_first(self):
        self.refused(self.run_remap(*self.args(sha="0" * 64)), b"is not " + b"0" * 64)

    def test_omnifile_must_be_the_original_uni_in_numpys_layout(self):
        self.refused(self.run_remap(*self.args(old="/pscratch/sd/j/josephrb/other.root")), b"omnifile.npy is not")
        for name, change in (("padded", {"omnifile": np.array(OLD_UNI, dtype="<U200")}),
                             ("1-d", {"omnifile": np.array([OLD_UNI])}),
                             ("bytes", {"omnifile": np.array(OLD_UNI.encode())})):
            with self.subTest(name):
                g2r_map(self.map, **change)
                self.refused(self.run_remap(*self.args()), b"omnifile.npy is not")

    def test_omnifile_size_must_be_an_i8_of_the_size(self):
        g2r_map(self.map, omnifile_size=np.array(1234, dtype=np.int32))
        self.refused(self.run_remap(*self.args()), b"omnifile_size.npy is not")
        g2r_map(self.map, omnifile_size=np.array([1234]))
        self.refused(self.run_remap(*self.args()), b"omnifile_size.npy is not")
        g2r_map(self.map, size=1235)
        self.refused(self.run_remap(*self.args()), b"omnifile_size.npy is not")

    def test_a_missing_member_refuses(self):
        g2r_map(self.map, omnifile_size=None)
        self.refused(self.run_remap(*self.args()), b"are not unique names")

    def test_the_staged_uni_must_be_a_regular_file_of_the_size(self):
        self.refused(self.run_remap(*self.args(size="1235")), b"is not a regular file of 1235 B")
        self.uni.write_bytes(b"u" * 1233)
        self.refused(self.run_remap(*self.args()), b"is not a regular file of 1234 B")
        self.uni.unlink()
        (self.stage / "real.root").write_bytes(b"u" * 1234)
        os.symlink(self.stage / "real.root", self.uni)
        self.refused(self.run_remap(*self.args()), b"is not a plain real path")

    def test_every_path_must_lie_under_the_namespace(self):
        (self.root / "elsewhere").mkdir()
        self.refused(self.run_remap(*self.args(out=self.root / "elsewhere" / "m.npz")), b"is not a plain real path")
        self.assertFalse((self.root / "elsewhere" / "m.npz").exists())
        self.refused(self.run_remap(*self.args(out=f"{self.stage}/../stage/m.npz")), b"is not a plain real path")
        self.refused(self.run_remap(*self.args(out=f"{self.ns}x/m.npz")), b"is not a plain real path")
        other = self.root / "ibucov-f-run3"
        other.mkdir()
        (other / "uni.root").write_bytes(b"u" * 1234)
        self.refused(self.run_remap(*self.args(new=other / "uni.root")), b"is not a plain real path")
        shutil.copy2(self.map, other / "g2r_map.npz")
        self.refused(self.run_remap(*self.args(map=other / "g2r_map.npz")), b"is not a plain real path")

    def test_the_namespace_must_be_one_real_directory_under_the_prefix(self):
        for ns in (self.root / "IBUCOV-F-X", self.root / "other", self.root / "ibucov-f-"):
            self.refused(self.run_remap(*self.args(ns=ns)), b"its own realpath")
        os.symlink(self.ns, self.root / "ibucov-f-link")
        self.refused(self.run_remap(*self.args(ns=self.root / "ibucov-f-link")), b"its own realpath")

    def test_member_dates_are_carried(self):
        """np.savez stamps 1980-01-01 (zipfile's default); a map whose members carry other dates keeps them."""
        with zipfile.ZipFile(self.map) as z:
            members = [(i.filename, z.read(i.filename)) for i in z.infolist()]
        self.map.unlink()
        with zipfile.ZipFile(self.map, "w") as z:
            for k, (n, data) in enumerate(members):
                z.writestr(zipfile.ZipInfo(n, date_time=(2026, 11, 13, 11, 21, 2 * k)), data)
        r = self.run_remap(*self.args())
        self.assertEqual(r.returncode, 0, r.stderr)
        with zipfile.ZipFile(self.map) as a, zipfile.ZipFile(self.out) as b:
            self.assertEqual([i.date_time for i in a.infolist()], [i.date_time for i in b.infolist()])
            self.assertEqual(b.infolist()[1].date_time, (2026, 11, 13, 11, 21, 2))

    def test_an_existing_out_is_never_overwritten(self):
        self.out.write_bytes(b"keep")
        r = self.run_remap(*self.args())
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertEqual(self.out.read_bytes(), b"keep")

    def run_faulty(self, patch):
        inj = ("import sys, zipfile; ns = {'__name__': 'remap'}; p = %r; exec(compile(open(p).read(), p, 'exec'), ns); "
               "ns['PREFIX'] = sys.argv[1]; real = zipfile.ZipFile.writestr\n%s\n"
               "sys.exit(ns['main'](['remap'] + sys.argv[2:]))" % (str(REMAP), patch))
        return subprocess.run([sys.executable, "-I", "-B", "-c", inj, f"{self.root}/ibucov-f-", *self.args()],
                              capture_output=True)

    def test_a_writer_fault_in_a_member_is_caught_before_out_exists(self):
        patch = ("def w(self, zi, data, *a, **k):\n    return real(self, zi, data[:-1] if zi.filename == 'truth_rows.npy' "
                 "else data, *a, **k)\nzipfile.ZipFile.writestr = w")
        self.refused(self.run_faulty(patch), b"truth_rows.npy differs after writing")

    def test_a_writer_fault_in_compression_is_caught_before_out_exists(self):
        patch = ("def w(self, zi, data, *a, **k):\n    zi.compress_type = zipfile.ZIP_DEFLATED\n"
                 "    return real(self, zi, data, *a, **k)\nzipfile.ZipFile.writestr = w")
        self.refused(self.run_faulty(patch), b"not MAP's, in MAP's order and compression")

    def test_a_write_that_fails_part_way_leaves_no_out(self):
        patch = ("import errno, os\nrw = os.write\nn = [0]\ndef w(fd, b):\n    n[0] += 1\n    if n[0] == 1:\n"
                 "        return rw(fd, bytes(b)[:100])\n    raise OSError(errno.ENOSPC, 'injected')\nos.write = w")
        self.refused(self.run_faulty(patch), b"[Errno 28] injected")

    def test_a_close_that_fails_leaves_no_out(self):
        patch = ("import errno, os\nro, rc = os.open, os.close\nouts = set()\n"
                 "def o(p, *a, **k):\n    fd = ro(p, *a, **k)\n    if str(p).endswith('uni-staged.npz'):\n        outs.add(fd)\n    return fd\n"
                 "def c(fd):\n    rc(fd)\n    if fd in outs:\n        raise OSError(errno.EIO, 'injected writeback error')\n"
                 "os.open, os.close = o, c")
        self.refused(self.run_faulty(patch), b"injected writeback error")

    def test_a_repeated_member_refuses(self):
        with zipfile.ZipFile(self.map) as z:
            extra = z.read("miss_rows.npy")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(self.map, "a") as z:
                z.writestr("miss_rows.npy", extra)
        self.refused(self.run_remap(*self.args()), b"are not unique names")

    def test_a_staged_uni_that_is_not_a_regular_file_refuses(self):
        d = self.stage / "udir"
        d.mkdir()
        size = os.lstat(d).st_size
        g2r_map(self.map, size=size)
        self.refused(self.run_remap(*self.args(new=d, size=str(size))), b"is not a regular file of")

    def test_usage(self):
        r = self.run_remap(*self.args()[:-1])
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"usage", r.stderr)


class Decide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.d = Path(cls.td.name)
        cls.cfg_p = write_cfg(cls.d)
        cls.cfg = json.loads(cls.cfg_p.read_text())

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def f(self, name, text):
        p = self.d / name
        p.write_text(text)
        return str(p)

    def test_inputs_and_plan(self):
        ins = dec.inputs(self.cfg)
        self.assertEqual(len(ins), 1 + 1 + 1 + 1 + 1 + 1 + 1 + 2 + 10)
        plan = dec.stage_plan(self.cfg)
        self.assertEqual(len(plan), 10 + 5 + 2 + 1)
        self.assertEqual(sum("/laterals/" in t for _, t, _ in plan), 10)
        self.assertTrue(all(t.startswith(self.cfg["namespace"] + "/stage/") for _, t, _ in plan))
        uni = self.cfg["inputs"]["UNI"]
        self.assertIn((uni["path"], f"{self.cfg['namespace']}/stage/{self.cfg['staging']['UNI']}", uni["sha256"]), plan)

    def test_plan_sides(self):
        cfs = [s for s, _, _ in dec.stage_plan(self.cfg) if s.startswith("/global/cfs/")]
        self.assertEqual(len(cfs), 12)                                           # the laterals, the CV and the MC
        uni = self.cfg["inputs"]["UNI"]["path"]
        login, dtn = dec.stage_side(self.cfg, "login"), dec.stage_side(self.cfg, "dtn")
        self.assertEqual(sorted(s for s, _, _ in dtn), sorted(cfs + [uni]))
        self.assertEqual(len(login), 5)
        self.assertTrue(all(s.startswith("/pscratch/") and s != uni for s, _, _ in login))
        self.assertEqual(sorted(login + dtn), sorted(dec.stage_plan(self.cfg)))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(dec.main(["d", "plan", str(self.cfg_p), "dtn"]), 0)
        self.assertEqual(out.getvalue().splitlines(), [x for t in dtn for x in t])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(dec.main(["d", "plan", str(self.cfg_p), "login"]), 0)
            self.assertEqual(dec.main(["d", "plan", str(self.cfg_p), "both"]), 9)

    def test_plan_refuses_a_source_on_the_wrong_side(self):
        saved = dec.on_dtn
        try:
            for wrong, sides in ((lambda cfg, s: s.startswith("/global/cfs/"), ("login",)),          # $UNI on login
                                 (lambda cfg, s: s.startswith("/pscratch/"), ("login", "dtn"))):     # every side wrong
                dec.on_dtn = wrong
                for side in sides:
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(dec.main(["d", "plan", str(self.cfg_p), side]), 9, side)
        finally:
            dec.on_dtn = saved

    def test_remap_args_and_remapped(self):
        a = dec.remap_args(self.cfg)
        st, i, ns = self.cfg["staging"], self.cfg["inputs"], self.cfg["namespace"]
        self.assertEqual(a, [ns, f"{ns}/stage/g2r_map.npz", i["MAP"]["sha256"], f"{ns}/stage/g2r_map_uni-staged.npz",
                             i["UNI"]["path"], f"{ns}/stage/{st['UNI']}", str(i["UNI"]["size"])])
        good = f"REMAPPED\t{a[1]}\t{a[2]}\t{a[3]}\t{'7' * 64}\t{a[5]}\t{a[6]}\n"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(dec.main(["d", "remapped", str(self.cfg_p), self.f("r1", good)]), 0)
            for name, bad in (("two lines", good + good), ("empty", ""), ("other out", good.replace(a[3], a[3] + "x")),
                              ("other map digest", good.replace(a[2], "0" * 64)), ("not hex", good.replace("7" * 64, "z" * 64)),
                              ("other size", good.replace(f"\t{a[6]}\n", "\t1\n")), ("other new", good.replace(a[5], a[4])),
                              ("other map", good.replace(f"\t{a[1]}\t", "\t/x\t")), ("not REMAPPED", good.replace("REMAPPED", "STAGED"))):
                self.assertEqual(dec.main(["d", "remapped", str(self.cfg_p), self.f("r2", bad)]), 9, name)

    def test_run1_tree(self):
        good = "d\t\nd\tdeploy\nd\tdeploy/.git\nf\tdeploy/.git/HEAD\nl\tdeploy/x/link\nd\tout\nd\tjobs\nd\tstage\n"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(dec.main(["d", "run1-tree", self.f("t1", good)]), 0)
            for name, bad in (("a file in stage", good + "f\tstage/x\n"), ("a file in out", good + "f\tout/u.npz\n"),
                              ("a top-level file", good + "f\tnote\n"), ("out missing", good.replace("d\tout\n", "")),
                              ("no clone", good.replace("d\tdeploy/.git\n", "").replace("f\tdeploy/.git/HEAD\n", "")),
                              ("the namespace a link", "l\t\n"), ("jobs a file", good.replace("d\tjobs", "f\tjobs")),
                              ("a malformed row", good + "x\n"), ("a repeated path", good + "f\tdeploy/.git/HEAD\n"),
                              ("empty", "")):
                self.assertEqual(dec.main(["d", "run1-tree", self.f("t2", bad)]), 9, name)

    def test_purge(self):
        self.assertEqual(dec.main(["d", "purge", str(self.cfg_p), self.f("s1", stat_rows(self.cfg))]), 0)
        uni = self.cfg["inputs"]["UNI"]["path"]
        self.assertEqual(dec.main(["d", "purge", str(self.cfg_p), self.f("s2", stat_rows(self.cfg, drop=uni))]), 9)
        self.assertEqual(dec.main(["d", "purge", str(self.cfg_p), self.f("s3", stat_rows(self.cfg, {uni: 5}))]), 9)
        self.assertEqual(dec.main(["d", "purge", str(self.cfg_p), self.f("s4", stat_rows(self.cfg, kind="link"))]), 9)
        extra = stat_rows(self.cfg) + "/pscratch/x\tfile\t1\t1\t1\t1\n"
        self.assertEqual(dec.main(["d", "purge", str(self.cfg_p), self.f("s5", extra)]), 9)

    def test_quota(self):
        st = self.f("q", stat_rows(self.cfg))
        self.assertEqual(dec.main(["d", "quota", str(self.cfg_p), st, self.f("sq1", SQ.format(used="16.00TiB"))]), 0)
        self.assertEqual(dec.main(["d", "quota", str(self.cfg_p), st, self.f("sq2", SQ.format(used="17.70TiB"))]), 9)
        self.assertEqual(dec.main(["d", "quota", str(self.cfg_p), st, self.f("sq3", "no table\n")]), 9)
        spaced = SQ.format(used="16.00 TiB").replace("20.00TiB", "20.00 TiB")
        self.assertEqual(dec.main(["d", "quota", str(self.cfg_p), st, self.f("sq4", spaced)]), 0)
        rows = dec.parse_stat(st)
        need = sum(rows[s]["size"] for s, _, _ in dec.stage_plan(self.cfg)) / 2 ** 40
        uni = self.cfg["inputs"]["UNI"]["size"] / 2 ** 40
        used = round(18.0 - need + uni / 2, 2)            # over 90 % with $UNI, under it without
        self.assertLess(used + need - uni, 18.0)
        self.assertEqual(dec.main(["d", "quota", str(self.cfg_p), st, self.f("sq5", SQ.format(used=f"{used:.2f}TiB"))]), 9)

    def test_staged(self):
        good = "".join(f"STAGED\t{s}\t{t}\t{h}\t1\n" for s, t, h in dec.stage_plan(self.cfg))
        self.assertEqual(dec.main(["d", "staged", str(self.cfg_p), self.f("g", good)]), 0)
        self.assertEqual(dec.main(["d", "staged", str(self.cfg_p), self.f("g2", good.rsplit("STAGED", 1)[0])]), 9)
        bad = good.replace(dec.stage_plan(self.cfg)[0][2], "0" * 64)
        self.assertEqual(dec.main(["d", "staged", str(self.cfg_p), self.f("g3", bad)]), 9)
        self.assertEqual(dec.main(["d", "staged", str(self.cfg_p), self.f("g4", good + "junk\n")]), 9)
        dup = good.splitlines(True)[0].replace("STAGED", "NOTE")
        self.assertEqual(dec.main(["d", "staged", str(self.cfg_p), self.f("g5", good + dup)]), 9)

    def test_fence_and_submit(self):
        log = self.f("log", "700 1800 ibucovf_pilot\n")
        clear = self.f("sa", "700|ibucovf_pilot|COMPLETED|900|billing=256\n5|other|RUNNING|5|billing=256\n")
        sq = self.f("sq", "")
        self.assertEqual(dec.main(["d", "fence", clear, sq, log]), 0)
        self.assertEqual(dec.main(["d", "fence", self.f("sb", "9|covfix_a|RUNNING|5|\n"), sq, log]), 9)
        self.assertEqual(dec.main(["d", "fence", self.f("sc", "701|ibucovf_x|PENDING|0|\n"), sq, log]), 9)
        self.assertEqual(dec.main(["d", "submit", clear, sq, log, "1800"]), 0)
        self.assertEqual(dec.main(["d", "submit", clear, sq, log, str(60 * 3600)]), 9)
        self.assertEqual(dec.main(["d", "submit", self.f("sd", "702|ibucovf_y|RUNNING|5|\n"), sq, log, "1800"]), 9)
        # a pilot billed at two nodes is charged twice: 2 x 0.25 + 56.0 > 56.4, where one node (0.25 + 56.0) fits
        two = self.f("se", "700|ibucovf_pilot|COMPLETED|900|billing=512,cpu=256,node=1\n")
        self.assertEqual(dec.main(["d", "submit", clear, sq, log, str(56 * 3600)]), 0)
        self.assertEqual(dec.main(["d", "submit", two, sq, log, str(56 * 3600)]), 9)

    def test_extra_families(self):
        log, sq = self.f("log2", ""), self.f("sq2", "")
        row = self.f("sx", "9|newfam_a|RUNNING|5|\n")
        saved = os.environ.get("IBUCOVF_EXTRA_FAMILIES")
        try:
            os.environ.pop("IBUCOVF_EXTRA_FAMILIES", None)
            self.assertEqual(dec.main(["d", "fence", row, sq, log]), 0)
            os.environ["IBUCOVF_EXTRA_FAMILIES"] = "newfam_,other_"
            self.assertEqual(dec.main(["d", "fence", row, sq, log]), 9)
            self.assertEqual(dec.main(["d", "submit", row, sq, log, "1800"]), 9)
            os.environ["IBUCOVF_EXTRA_FAMILIES"] = "bad fam"
            self.assertEqual(dec.main(["d", "fence", self.f("sy", ""), sq, log]), 9)
        finally:
            if saved is None:
                os.environ.pop("IBUCOVF_EXTRA_FAMILIES", None)
            else:
                os.environ["IBUCOVF_EXTRA_FAMILIES"] = saved

    def test_pilot_sbatch(self):
        out = io.StringIO()
        saved = sys.stdout
        sys.stdout = out
        try:
            rc = dec.main(["d", "pilot-sbatch", str(self.cfg_p), "a" * 40])
        finally:
            sys.stdout = saved
        self.assertEqual(rc, 0)
        s = out.getvalue()
        self.assertIn("#SBATCH -J ibucovf_pilot", s)
        self.assertIn("#SBATCH -t 00:30:00", s)
        self.assertIn(f"export IBUCOVF_PYTHON={dec.PYTHON}", s)
        self.assertEqual(s.count("srun "), 4)
        self.assertIn("--unit rep_G18_s45_1", s)
        self.assertIn("\nset -C\n", s)
        self.assertIn(f"'{jobs.SUMS_PY}' {self.cfg['namespace']}/out \"$SLURM_JOB_ID\" uni_G18_MaRES_0.done", s)
        self.assertEqual(s.count(".done "), 6)
        self.assertLess(s.index('[ "$rc" = 0 ] || exit 1'), s.index("SHA256SUMS-"))
        self.assertIn('st=$(git status --porcelain) || { echo "[ibucovf] git status failed"; exit 3; }', s)

    # --- the root_6_28 activation (pilot 62426583 died at `import ROOT`: the job never activated the environment)
    BULK_LANES = [["uni_G18_MaRES_0", "uni_G18_MaRES_1"], ["lat_G18_Muon_Energy_MINOS_0"], ["central_G18"],
                  ["rep_G18_s42_1", "rep_G18_s45_1"]]

    def _job_scripts(self):
        """The generated pilot script (decide's pilot-sbatch) and a bulk-shaped one (jobs.sbatch plus the same
        IBUCOVF_PYTHON line after 'set -eo pipefail')."""
        out, saved = io.StringIO(), sys.stdout
        sys.stdout = out
        try:
            self.assertEqual(dec.main(["d", "pilot-sbatch", str(self.cfg_p), "a" * 40]), 0)
        finally:
            sys.stdout = saved
        bulk = jobs.sbatch("ibucovf_G18_001", self.BULK_LANES, "02:00:00", "/x/config.json", "a" * 40, "/o")
        self.assertEqual(bulk.count("set -eo pipefail\n"), 1)
        bulk = bulk.replace("set -eo pipefail\n", f"set -eo pipefail\nexport IBUCOVF_PYTHON={dec.PYTHON}\n")
        return {"pilot": out.getvalue(), "bulk": bulk}

    def test_job_scripts_activate_the_environment_before_any_python(self):
        self.assertEqual(dec.PYTHON, jobs.CONDA_ENV + "/bin/python3")
        for kind, s in self._job_scripts().items():
            lines = s.splitlines()
            want = [f"hook=$({jobs.CONDA} shell.bash hook) || ", 'eval "$hook" || ', f"conda activate {jobs.CONDA_ENV} || ",
                    'test -n "$IBUCOVF_PYTHON" && test "$(command -v python3)" = "$IBUCOVF_PYTHON" || ', "set -C"]
            at = []
            for w in want:
                hits = [i for i, ln in enumerate(lines) if ln.startswith(w)]
                self.assertEqual(len(hits), 1, (kind, w))
                at.append(hits[0])
            self.assertEqual(at, sorted(at), kind)
            self.assertEqual(at, list(range(at[0], at[0] + len(want))), kind)        # contiguous, in this order
            for i in at[:4]:
                self.assertTrue(lines[i].endswith("exit 3; }"), (kind, lines[i]))
            self.assertEqual(lines[at[0] - 1], f"export IBUCOVF_PYTHON={dec.PYTHON}", kind)
            self.assertEqual(lines[at[0] - 2], "set -eo pipefail", kind)
            self.assertNotIn("set -u", s)
            first_srun = min(i for i, ln in enumerate(lines) if ln.startswith("srun "))
            self.assertGreater(first_srun, at[3], kind)

    def test_no_ibucovf_python_call_before_the_activate_line(self):
        for kind, s in self._job_scripts().items():
            act = s.index(f"\nconda activate {jobs.CONDA_ENV} || ")
            head = s[:act]
            self.assertNotIn('"$IBUCOVF_PYTHON"', head, kind)
            self.assertNotIn("srun", head, kind)
            py = [ln for ln in head.splitlines() if "python" in ln]
            self.assertEqual(py, [f"export IBUCOVF_PYTHON={dec.PYTHON}"], kind)
            uses = [i for i in range(len(s)) if s.startswith('"$IBUCOVF_PYTHON"', i)]
            self.assertGreaterEqual(len(uses), 2, kind)
            self.assertTrue(all(i > act for i in uses), kind)

    def test_the_activation_prologue_fails_closed_under_bash(self):
        s = jobs.sbatch("ibucovf_pilot", jobs.pilot_lanes(), jobs.PILOT_LIMIT, "/x/config.json", "a" * 40, "/o")
        pro = s[s.index("set -eo pipefail\n"):s.index("\nset -C\n") + len("\nset -C\n")] + "echo PROLOGUE-OK\n"
        with tempfile.TemporaryDirectory() as td:
            td = Path(os.path.realpath(td))
            env_dir = td / "env"
            (env_dir / "bin").mkdir(parents=True)
            (env_dir / "bin" / "python3").write_text("#!/bin/sh\nexit 0\n")
            (env_dir / "bin" / "python3").chmod(0o755)
            conda = td / "conda"
            conda.write_text('#!/bin/bash\n[ "$1 $2" = "shell.bash hook" ] || exit 2\n[ -z "$FAKE_HOOK_FAIL" ] || exit 1\n'
                             '[ -z "$FAKE_HOOK_BAD" ] || { echo false; exit 0; }\n'
                             'echo \'conda() { [ "$1" = activate ] || return 2; [ -z "$FAKE_ACT_FAIL" ] || return 1; '
                             'export PATH="$2/bin:$PATH"; }\'\n')
            conda.chmod(0o755)
            body = pro.replace(jobs.CONDA, str(conda)).replace(jobs.CONDA_ENV, str(env_dir))
            good = f"export IBUCOVF_PYTHON={env_dir}/bin/python3\n"

            def run(extra=None, export=good):
                e = {"PATH": "/usr/bin:/bin", "HOME": str(td)}
                e.update(extra or {})
                script = body.replace("set -eo pipefail\n", "set -eo pipefail\n" + export, 1)
                return subprocess.run(["/bin/bash", "-c", script], env=e, capture_output=True, text=True)

            r = run()
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "PROLOGUE-OK"), r.stderr)
            for extra, export, msg in (({"FAKE_HOOK_FAIL": "1"}, good, "conda hook failed"),
                                       ({"FAKE_HOOK_BAD": "1"}, good, "conda hook eval failed"),
                                       ({"FAKE_ACT_FAIL": "1"}, good, "conda activate failed"),
                                       ({}, "export IBUCOVF_PYTHON=/elsewhere/bin/python3\n", "not /elsewhere/bin/python3"),
                                       ({}, "", "python3 is")):
                r = run(extra, export)
                self.assertEqual(r.returncode, 3, (extra, export, r.stdout, r.stderr))
                self.assertIn(msg, r.stdout)
                self.assertNotIn("PROLOGUE-OK", r.stdout)

    def test_the_job_scripts_sums_line_runs_under_bash(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(os.path.realpath(td))
            s = jobs.sbatch("ibucovf_pilot", jobs.pilot_lanes(), jobs.PILOT_LIMIT, "/x/config.json", "a" * 40, str(out))
            tail = s[s.index('rc=0\n'):].replace('for p in "${pids[@]}"; do wait "$p" || rc=1; done', ":")
            names = [f"{n}.{e}" for lane in jobs.pilot_lanes() for n in lane for e in ("done", "npz", "root")]
            for i, n in enumerate(names):
                (out / n).write_bytes(str(i).encode())
            env = dict(os.environ, IBUCOVF_PYTHON=sys.executable, SLURM_JOB_ID="4242")
            r = subprocess.run(["/bin/bash", "-c", "set -eo pipefail; set -C\n" + tail], env=env, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            want = "".join(f"{sha(str(i).encode())}  {n}\n" for i, n in enumerate(names))
            self.assertEqual((out / "SHA256SUMS-4242").read_text(), want)
            r = subprocess.run(["/bin/bash", "-c", "set -eo pipefail; set -C\n" + tail], env=env, capture_output=True)
            self.assertNotEqual(r.returncode, 0)                           # a second run never overwrites it
            (out / names[0]).unlink()
            env["SLURM_JOB_ID"] = "4243"
            r = subprocess.run(["/bin/bash", "-c", "set -eo pipefail; set -C\n" + tail], env=env, capture_output=True)
            self.assertNotEqual(r.returncode, 0)                           # a missing product fails the job
            self.assertFalse((out / "SHA256SUMS-4243").exists())

    def test_node_sums_writer_refuses_an_existing_file_or_a_link(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "a.done").write_bytes(b"1")
            run = lambda *n: subprocess.run([sys.executable, "-I", "-B", "-c", jobs.SUMS_PY, str(d), "9", *n],
                                            capture_output=True).returncode
            self.assertEqual(run("a.done"), 0)
            self.assertEqual((d / "SHA256SUMS-9").read_text(), f"{sha(b'1')}  a.done\n")
            self.assertNotEqual(run("a.done"), 0)                          # never over an existing list
            self.assertEqual((d / "SHA256SUMS-9").read_text(), f"{sha(b'1')}  a.done\n")
            os.symlink(d / "a.done", d / "b.done")
            self.assertNotEqual(subprocess.run([sys.executable, "-I", "-B", "-c", jobs.SUMS_PY, str(d), "10", "b.done"],
                                               capture_output=True).returncode, 0)     # a product link refuses
            os.symlink(d / "elsewhere", d / "SHA256SUMS-11")
            self.assertNotEqual(subprocess.run([sys.executable, "-I", "-B", "-c", jobs.SUMS_PY, str(d), "11", "a.done"],
                                               capture_output=True).returncode, 0)     # a dangling link is not followed
            self.assertFalse((d / "elsewhere").exists())
        self.assertEqual(dec.main(["d", "pilot-sbatch", str(self.cfg_p), "short"]), 9)

    def test_usage(self):
        self.assertEqual(dec.main(["d"]), 2)
        self.assertEqual(dec.main(["d", "purge"]), 2)


TIMES = {"uni": 600.0, "lat": 900.0, "central": 180.0, "rep": 190.0}


def pilot_tar(td: Path, rep, tamper=None, sums=None, times=None, deploy="a" * 40) -> Path:
    """A fetched pilot tar as ibucov_f_remote.py fetch writes it: six units' done/npz/root, the node's SHA256SUMS-777
    (ibucov_f_jobs.SUMS_PY, run here; ``sums`` may edit its text), plus MANIFEST.tsv. ``times``: {unit: seconds}."""
    sys.path.insert(0, str(HERE))
    import test_ibucov_f as tf
    rng = np.random.default_rng(5)
    x = np.zeros(224)
    x[rep] = (1 + rng.random(205)) * 1e-39
    flux = list(rng.random(14))
    src = td / "srcp"
    src.mkdir()
    for n in ro.PILOT:
        xs = np.array([x * (1 + 0.001 * k) for k in range(8)])
        meta = tf.unit_meta(n, "G18", flux)
        meta["seconds"] = (times or {}).get(n, TIMES[n.split("_", 1)[0]])
        meta["job"], meta["deploy_head"] = "777", deploy
        if tamper:
            tamper(n, meta, xs)
        tf.write_unit(src, n, xs, meta, tf.KS_SCAN, job="777", deploy=deploy)
    names = [f"{n}.{e}" for n in ro.PILOT for e in ("done", "npz", "root")]
    assert subprocess.run([sys.executable, "-I", "-B", "-c", jobs.SUMS_PY, str(src), "777", *names]).returncode == 0
    if sums:
        p = src / "SHA256SUMS-777"
        text = sums(p.read_text())
        p.chmod(0o644)
        p.write_text(text)
    rows, buf = [], io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for p in sorted(src.iterdir()):
            b = p.read_bytes()
            rows.append(f"{p.name}\t{len(b)}\t{sha(b)}")
            ti = tarfile.TarInfo(p.name)
            ti.size = len(b)
            t.addfile(ti, io.BytesIO(b))
        man = ("\n".join(rows) + "\n").encode()
        ti = tarfile.TarInfo("MANIFEST.tsv")
        ti.size = len(man)
        t.addfile(ti, io.BytesIO(man))
    out = td / "pilot.tar"
    out.write_bytes(buf.getvalue())
    return out


SACCT = ("777|ibucovf_pilot|COMPLETED|0:0|950|0|nid1|billing=256,cpu=256,mem=480G,node=1\n"
         "777.0|python|COMPLETED|0:0|620|20000000K|nid1|cpu=64\n777.1|python|COMPLETED|0:0|610|21000000K|nid1|cpu=64\n"
         "777.2|python|COMPLETED|0:0|920|30000000K|nid1|cpu=64\n777.3|python|COMPLETED|0:0|660|15000000K|nid1|cpu=64\n")


def verdict_json(out: str) -> dict:
    return json.loads(out[:out.rindex("\n", 0, len(out.rstrip()))])


class PilotVerdict(unittest.TestCase):
    def run_verdict(self, tamper=None, sacct=SACCT, sums=None, times=None):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            cfg_p = write_cfg(td)
            rep = np.asarray(json.loads(cfg_p.read_text())["rep"], bool)
            tar = pilot_tar(td, rep, tamper, sums, times)
            (td / "sacct.txt").write_text(sacct)
            out = io.StringIO()
            saved = sys.stdout
            sys.stdout = out
            try:
                rc = dec.main(["d", "pilot-verdict", str(cfg_p), str(tar), str(td / "sacct.txt"), "777", "a" * 40,
                               str(td / "pilot")])
            finally:
                sys.stdout = saved
            return rc, out.getvalue()

    def test_good_pilot_goes(self):
        rc, out = self.run_verdict()
        self.assertEqual(rc, 0, out)
        self.assertIn('"C-NULLU"', out)
        v = verdict_json(out)
        self.assertAlmostEqual(v["node_h_per_unit_lane_share"]["universe"], 600 / 4 / 3600, places=12)
        self.assertAlmostEqual(v["node_h_per_unit_lane_share"]["replica"], 190 / 4 / 3600, places=12)
        self.assertAlmostEqual(v["node_h_per_unit_declared_formula"]["replica"], 950 / 3600 * 380 / 2660 / 2, places=12)
        self.assertAlmostEqual(v["pilot_charge_node_h"], 950 / 3600, places=12)
        self.assertEqual(v["lanes_allowed"], 4)

    def test_rule1_lane_share_passes_where_the_declared_formula_stops(self):
        # amendment 3's case: two 900 s universe lanes; lane 3 runs 400 s and lane 4 600 s of the 900 s job
        t = {"uni_G18_MaRES_0": 900.0, "uni_G18_NormDISCC_0": 900.0, "lat_G18_Muon_Energy_MINOS_0": 400.0,
             "central_G18": 200.0, "rep_G18_s42_1": 200.0, "rep_G18_s45_1": 200.0}
        rc, out = self.run_verdict(sacct=SACCT.replace("|950|", "|900|"), times=t)
        self.assertEqual(rc, 0, out)
        v = verdict_json(out)
        self.assertAlmostEqual(v["node_h_per_unit_lane_share"]["universe"], 0.0625, places=12)
        self.assertAlmostEqual(v["node_h_per_unit_declared_formula"]["universe"], 0.25 * 1800 / 2800 / 2, places=12)
        self.assertGreater(v["node_h_per_unit_declared_formula"]["universe"], 1.25 * jobs.UPPER["universe"])
        self.assertEqual(v["reprice"]["rule1_over"], {})

    def test_rule1_lane_share_stops_where_the_declared_formula_passes(self):
        # one 280 s replica: its own lane-share 0.0194 > 1.25 x 0.0151; the declared formula averages it away
        t = {"uni_G18_MaRES_0": 900.0, "uni_G18_NormDISCC_0": 900.0, "lat_G18_Muon_Energy_MINOS_0": 900.0,
             "central_G18": 150.0, "rep_G18_s42_1": 280.0, "rep_G18_s45_1": 100.0}
        rc, out = self.run_verdict(sacct=SACCT.replace("|950|", "|900|"), times=t)
        self.assertEqual(rc, 9, out)
        v = verdict_json(out)
        self.assertEqual(sorted(v["reprice"]["rule1_over"]), ["replica"])
        self.assertAlmostEqual(v["node_h_per_unit_lane_share"]["replica"], 280 / 4 / 3600, places=12)
        self.assertLess(max(v["node_h_per_unit_declared_formula"][k] / jobs.UPPER[k] for k in jobs.UPPER), 1.25)

    def test_the_worst_step_decides_the_lanes(self):
        big = SACCT.replace("777.0|python|COMPLETED|0:0|620|20000000K", "777.0|python|COMPLETED|0:0|620|130000000K")
        rc, out = self.run_verdict(sacct=big)
        self.assertEqual(verdict_json(out)["lanes_allowed"], 3, out)

    def test_pilot_verdict_is_thread_env_independent(self):
        # the verdict compares digests, marker/meta fields, the node's control booleans and elementwise arrays; no
        # BLAS/LAPACK, nothing against the frozen OmniFold or T2A record: same bytes with the four set to 1 or unset
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            cfg_p = write_cfg(td)
            rep = np.asarray(json.loads(cfg_p.read_text())["rep"], bool)
            tar = pilot_tar(td, rep)
            (td / "sacct.txt").write_text(SACCT)
            code = ("import sys; sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2]); "
                    "import ibucov_f_decide as d; sys.exit(d.main(['d', 'pilot-verdict'] + sys.argv[3:]))")
            outs = []
            for i, threads in enumerate(("1", None)):
                env = {k: v for k, v in os.environ.items() if k not in ro.THREAD_VARS}
                if threads:
                    env.update({k: threads for k in ro.THREAD_VARS})
                r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(REPO / "2d-unfolding" / "cov2d"), str(HERE),
                                    str(cfg_p), str(tar), str(td / "sacct.txt"), "777", "a" * 40, str(td / f"p{i}")],
                                   env=env, capture_output=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                outs.append(r.stdout)
            self.assertEqual(outs[0], outs[1])

    def test_a_blank_step_maxrss_refuses(self):
        rc, out = self.run_verdict(sacct=SACCT.replace("|920|30000000K|", "|920||"))
        self.assertEqual(rc, 9, out)
        self.assertIn("no positive MaxRSS", out)

    def test_pilot_charge_is_billed(self):
        rc, out = self.run_verdict(sacct=SACCT.replace("billing=256,", "billing=512,"))
        self.assertAlmostEqual(verdict_json(out)["pilot_charge_node_h"], 2 * 950 / 3600, places=12)

    def test_node_sums_must_match(self):
        rc, out = self.run_verdict(sums=lambda t: t.replace(t[:64], "0" * 64, 1))
        self.assertEqual(rc, 9)
        self.assertIn("node's SHA256SUMS-777", out)
        rc, out = self.run_verdict(sums=lambda t: "".join(t.splitlines(True)[1:]))
        self.assertEqual(rc, 9)
        self.assertIn("node's SHA256SUMS-777", out)

    def test_nullu_failure_stops(self):
        def t(n, meta, xs):
            if n == "uni_G18_NormDISCC_0":
                xs *= 1 + 1e-6
        rc, out = self.run_verdict(t)
        self.assertEqual(rc, 9)
        self.assertIn("pilot controls FAIL", out)

    def test_slow_universe_stops(self):
        def t(n, meta, xs):
            if n.startswith("uni_"):
                meta["seconds"] = 5000.0
        rc, out = self.run_verdict(t, SACCT.replace("|950|", "|5400|"))
        self.assertEqual(rc, 9)
        self.assertIn("STOP and reprice", out)

    def test_bad_sacct_refuses(self):
        rc, out = self.run_verdict(sacct=SACCT.splitlines(True)[0])
        self.assertEqual(rc, 9)
        rc, out = self.run_verdict(sacct=SACCT + "777.4|python|COMPLETED|0:0|10|1000K|nid1|cpu=64\n")
        self.assertEqual(rc, 9)
        self.assertIn("four lane steps", out)

    def test_extract_refuses_a_digest_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as t:
                node = f"{sha(b'2')}  a\n".encode()            # the node list agrees with the manifest; the bytes do not
                man = f"a\t1\t{sha(b'2')}\nSHA256SUMS-1\t{len(node)}\t{sha(node)}\n".encode()
                for n, b in (("a", b"1"), ("SHA256SUMS-1", node), ("MANIFEST.tsv", man)):
                    ti = tarfile.TarInfo(n)
                    ti.size = len(b)
                    t.addfile(ti, io.BytesIO(b))
            (td / "t.tar").write_bytes(buf.getvalue())
            with self.assertRaisesRegex(ValueError, "differs from the remote manifest"):
                dec.extract(td / "t.tar", td / "o", "SHA256SUMS-1")

    def test_extract_refuses_a_path_member(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as t:
                ti = tarfile.TarInfo("../x")
                ti.size = 1
                t.addfile(ti, io.BytesIO(b"x"))
            (td / "t.tar").write_bytes(buf.getvalue())
            with self.assertRaises(ValueError):
                dec.extract(td / "t.tar", td / "o", "SHA256SUMS-1")


class MakeConfig(unittest.TestCase):
    def test_build(self):
        cfg = mc.build(REPO, "/pscratch/sd/j/josephrb/ibucov-f-run2")
        self.assertNotIn("deploy_head", cfg)
        self.assertEqual(cfg["staging"]["UNI"], "runEventLoopOmniFold_MEFHC_universes_full.root")
        self.assertEqual(cfg["staging"]["map_uni"], "/pscratch/sd/j/josephrb/ibucov-f-run2/stage/g2r_map_uni-staged.npz")
        self.assertEqual(cfg["inputs"]["UNI"]["sha256"], "220c479efa9751116fd396ea32398de5631f8b755e6b16a94ce090975f011418")
        self.assertEqual(cfg["inputs"]["UNI"]["size"], 171117087867)
        self.assertEqual(cfg["inputs"]["MAP"]["sha256"], ro.MAP_SHA)
        self.assertEqual({T: v["sha256"] for T, v in cfg["inputs"]["data"].items()}, ro.DATA_SHA)
        self.assertEqual(len(cfg["inputs"]["laterals"]), 10)
        self.assertEqual(sum(cfg["rep"]), 205)
        self.assertEqual(cfg["inputs"]["scale"]["sha256"], ro.SCALE_SHA)
        self.assertIn(mc.HERE_REL + "/ibucov_f_unit.py", cfg["code_sha256"])

    def fake_repo(self, td: Path) -> Path:
        r = td / "repo"
        rels = [mc.PARTB_STAT, mc.RE2_ENV, mc.IBUB_CFG, mc.PREPARE, *mc.PSEUDO_B.values(), mc.BLOCKS, *mc.CODE]
        for rel in rels:
            (r / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, r / rel)
        return r

    def test_cross_checks_refuse(self):
        ns = "/pscratch/sd/j/josephrb/ibucov-f-x"
        with tempfile.TemporaryDirectory() as td:
            r = self.fake_repo(Path(td))
            mc.build(r, ns)                                             # the copies pass as they are
            b = (r / mc.BLOCKS).read_bytes()
            (r / mc.BLOCKS).write_bytes(b + b"\0")
            with self.assertRaises(mc.Refusal):
                mc.build(r, ns)
            (r / mc.BLOCKS).write_bytes(b)
            cfg = json.loads((r / mc.IBUB_CFG).read_text())
            cfg["inputs"]["CV_sha256"] = "0" * 64
            (r / mc.IBUB_CFG).write_text(json.dumps(cfg))
            with self.assertRaises(mc.Refusal):
                mc.build(r, ns)
            shutil.copy2(REPO / mc.IBUB_CFG, r / mc.IBUB_CFG)
            pb = json.loads((r / mc.PSEUDO_B["G18"]).read_text())
            for f in pb["files"]:
                if f.get("role") == "realization":
                    f["seed"] = 1
            pb["files"].insert(0, {"role": "realization", "seed": 99, "path": "/x", "sha256": "1" * 64})
            (r / mc.PSEUDO_B["G18"]).write_text(json.dumps(pb))
            with self.assertRaises(mc.Refusal):
                mc.build(r, ns)

    def test_rep_count_refuses(self):
        saved = mc.BLOCKS_SHA
        with tempfile.TemporaryDirectory() as td:
            r = self.fake_repo(Path(td))
            z = dict(np.load(r / mc.BLOCKS))
            z["rep"] = np.ones(224, bool)
            buf = io.BytesIO()
            np.savez(buf, **z)
            (r / mc.BLOCKS).write_bytes(buf.getvalue())
            mc.BLOCKS_SHA = sha(buf.getvalue())
            try:
                with self.assertRaises(mc.Refusal):
                    mc.build(r, "/pscratch/sd/j/josephrb/ibucov-f-x")
            finally:
                mc.BLOCKS_SHA = saved

    def test_refusals(self):
        with self.assertRaises(mc.Refusal):
            mc.build(REPO, "/pscratch/sd/j/josephrb/other")
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(mc.main(["--repo", td, "--namespace", "/pscratch/sd/j/josephrb/ibucov-f-x",
                                      "--out", str(Path(td) / "c.json")]), 2)


FAKE_SSH = r"""#!/bin/bash
cmd="${@: -1}"
printf '%s\n' "$cmd" >> "$FAKE_DIR/cmds.txt"
if [ -n "$FAKE_STALL" ]; then case "$cmd" in *"$FAKE_STALL"*) [ -z "$FAKE_STALL_HARD" ] || trap '' TERM; sleep 30; exit 0 ;; esac; fi
case "$cmd" in
  *"sacct -X"*) cat "$FAKE_DIR/sacct.txt" ;;
  *squeue*) if [ -f "$FAKE_DIR/squeue.txt" ]; then cat "$FAKE_DIR/squeue.txt"; fi ;;
  *"sbatch --parsable"*) f=$(printf '%s' "$cmd" | sed -n "s/.*f='\([^']*\)'.*/\1/p"); r="$FAKE_DIR/remote-$(basename "$f")"
                         [ ! -e "$r" ] || exit 1
                         cat > "$FAKE_DIR/submitted.sbatch"; cp "$FAKE_DIR/submitted.sbatch" "$r"; [ -z "$FAKE_BREAK_LOG" ] || chmod 444 "$IBUCOVF_LOG"
                         echo "$FAKE_JID" ;;
  *"sacct -j"*) cat "$FAKE_DIR/sacct-pilot.txt" ;;
  *showquota*) cat "$FAKE_DIR/showquota.txt" ;;
  *"rm -rf -- "*) echo "${FAKE_GONE-GONE}" ;;
  *"test ! -e"*) cat "$FAKE_DIR/deploy-stage.txt" ;;
  *"ibucov_f_remote.py' stage "*) printf '%s\t%s\n' "${@: -2:1}" "$(shasum -a 256 | cut -c1-64)" >> "$FAKE_DIR/stdin.txt"
                                  cat "$FAKE_DIR/staged-${@: -2:1}.txt" ;;
  *"g2r_map_uni-staged.npz"*) printf '%s\t%s\n' "${@: -2:1}" "$(shasum -a 256 | cut -c1-64)" >> "$FAKE_DIR/stdin.txt"
                              cat "$FAKE_DIR/remap.txt" ;;
  *"find '"*) cat "$FAKE_DIR/run1-tree.txt" ;;
  *"checkout -q --detach"*) cat "$FAKE_DIR/redeploy.txt"; [ -z "$FAKE_REDEPLOY_RC" ] || exit "$FAKE_REDEPLOY_RC" ;;
  *"rev-parse HEAD"*) cat "$FAKE_DIR/deploy.txt" ;;
  *" - fetch "*) cat "$FAKE_DIR/pilot.tar"; echo "FETCH-DONE 19 files" >&2 ;;
  *) echo "unexpected: $cmd" >&2; exit 99 ;;
esac
"""
FAKE_KEYGEN = "#!/bin/bash\necho '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\n"


class Wrapper(unittest.TestCase):
    PATCHES = ()

    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(cls.td.name))
        cls.d = root / dec.HERE_REL          # the decide's parents[6] is root, as in the repository
        cls.d.mkdir(parents=True)
        for sub in ("2d-unfolding", "nd-unfolding"):
            os.symlink(REPO / sub, root / sub)
        cls.bin = root / "fakebin"
        cls.bin.mkdir()
        (cls.bin / "ssh").write_text(FAKE_SSH)
        (cls.bin / "ssh-keygen").write_text(FAKE_KEYGEN)
        for f in ("ssh", "ssh-keygen"):
            (cls.bin / f).chmod(0o755)
        for f in ("ibucov_f_remote.py", "ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_readout.py",
                  "ibucov_f_core.py", "ibucov_f_connect.template.sh", "gen_connect.py", "ibucov_f_stage_guard.py",
                  "ibucov_f_remap.py"):
            shutil.copy2(HERE / f, cls.d)
        for f, old, new in cls.PATCHES:
            text = (cls.d / f).read_text()
            assert text.count(old) == 1, (f, old)
            (cls.d / f).write_text(text.replace(old, new))
        write_cfg(cls.d)
        assert subprocess.run([sys.executable, "-I", "-B", str(cls.d / "gen_connect.py"), str(cls.d)]).returncode == 0
        subprocess.run(["git", "init", "-q", str(cls.d)], check=True)
        subprocess.run(["git", "-C", str(cls.d), "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(cls.d), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"],
                       check=True)
        cls.M = subprocess.run(["git", "-C", str(cls.d), "rev-parse", "HEAD"], capture_output=True,
                               text=True).stdout.strip()

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def run_w(self, *args, env_extra=None):
        env = dict(os.environ, IBUCOVF_LOG=str(self.d / "log.txt"), **(env_extra or {}))
        r = subprocess.run(["/bin/bash", str(self.d / "ibucov_f_connect.sh"), *args], env=env, capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode()

    def test_usage(self):
        self.assertEqual(self.run_w("nope", "/x/o", self.M)[0], 2)
        self.assertEqual(self.run_w("purge", "/x/o", "short")[0], 2)
        self.assertEqual(self.run_w("purge", "/x/o", self.M, "--go")[0], 2)
        self.assertEqual(self.run_w("purge", "/x/o", self.M, "--check-only", "extra")[0], 2)

    def test_gen_refuses_a_bad_template(self):
        all_once = "@@REMOTE_SHA@@ @@DECIDE_SHA@@ @@JOBS_SHA@@ @@READOUT_SHA@@ @@CONFIG_SHA@@ @@GUARD_SHA@@ @@REMAP_SHA@@\n"
        for bad in (all_once + "@@REMOTE_SHA@@\n", all_once + "@@EXTRA@@\n", "@@REMOTE_SHA@@\n"):
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                for f in ("ibucov_f_remote.py", "ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_readout.py",
                          "config.json", "ibucov_f_stage_guard.py", "ibucov_f_remap.py"):
                    shutil.copy2(self.d / f, td)
                (td / "ibucov_f_connect.template.sh").write_text(bad)
                r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "gen_connect.py"), str(td)],
                                   capture_output=True)
                self.assertEqual(r.returncode, 2, bad)

    def test_tampered_helper_or_config_refuses(self):
        for name in ("ibucov_f_remote.py", "ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_readout.py",
                     "config.json", "ibucov_f_stage_guard.py", "ibucov_f_remap.py"):
            p = self.d / name
            saved = p.read_bytes()
            p.write_bytes(saved + b"\n")
            try:
                rc, out = self.run_w("purge", str(self.d / "o"), self.M, "--check-only")
            finally:
                p.write_bytes(saved)
            self.assertEqual(rc, 3, out)
            self.assertIn(f"{name} is not", out)

    def test_wrong_m_refuses(self):
        rc, out = self.run_w("purge", str(self.d / "o"), "b" * 40, "--check-only")
        self.assertEqual(rc, 3, out)

    def _origin(self):
        subprocess.run(["git", "-C", str(self.d), "remote", "add", "origin", str(self.d)], capture_output=True)
        subprocess.run(["git", "-C", str(self.d), "update-ref", "refs/remotes/origin/main", self.M], capture_output=True)

    def test_m_on_origin_but_not_head_refuses(self):
        self._origin()
        g = ["git", "-C", str(self.d), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*g, "commit", "-q", "--allow-empty", "-m", "y"], check=True)
        try:
            rc, out = self.run_w("purge", str(self.d / "o"), self.M, "--check-only")
            self.assertEqual(rc, 3, out)
            self.assertIn("not at M", out)
        finally:
            subprocess.run([*g, "reset", "-q", "--hard", self.M], check=True)

    def test_dirty_checkout_refuses(self):
        self._origin()
        (self.d / "stray.txt").write_text("x")
        try:
            rc, out = self.run_w("purge", str(self.d / "o"), self.M, "--check-only")
            self.assertEqual(rc, 3, out)
            self.assertIn("dirty", out)
        finally:
            (self.d / "stray.txt").unlink()

    def _ready(self):
        subprocess.run(["git", "-C", str(self.d), "remote", "add", "origin", str(self.d)], capture_output=True)
        subprocess.run(["git", "-C", str(self.d), "branch", "-q", "-f", "main", self.M], capture_output=True)
        subprocess.run(["git", "-C", str(self.d), "fetch", "-q", "origin"], capture_output=True)
        subprocess.run(["git", "-C", str(self.d), "update-ref", "refs/remotes/origin/main", self.M], capture_output=True)

    def run_fake(self, mode, fake: Path, log: Path, out_name="out", **env_extra):
        self._ready()
        env = dict(os.environ, IBUCOVF_LOG=str(log), FAKE_DIR=str(fake), PATH=f"{self.bin}:{os.environ['PATH']}",
                   **env_extra)
        out = fake / out_name
        r = subprocess.run(["/bin/bash", str(self.d / "ibucov_f_connect.sh"), mode, str(out), self.M], env=env,
                           capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode(), out

    def fake_dir(self, td: Path, sacct="", deploy=None) -> Path:
        f = td / "fake"
        f.mkdir()
        (f / "sacct.txt").write_text(sacct)
        cfg = json.loads((self.d / "config.json").read_text())
        dd = f"{cfg['namespace']}/deploy/{dec.HERE_REL}"
        unit = cfg["code_sha256"][f"{dec.HERE_REL}/ibucov_f_unit.py"]
        good = f"{self.M}\n0\n{unit}  {dd}/ibucov_f_unit.py\n{sha((self.d / 'config.json').read_bytes())}  {dd}/config.json\n"
        (f / "deploy.txt").write_text(deploy(good) if deploy else good)
        return f

    def stage_dir(self, td: Path, used="16.00TiB", remote_sha=None, remap=None) -> Path:
        f = self.fake_dir(td)
        cfg = json.loads((self.d / "config.json").read_text())
        dd = f"{cfg['namespace']}/deploy/{dec.HERE_REL}"
        (f / "showquota.txt").write_text(SQ.format(used=used))
        (f / "deploy-stage.txt").write_text(f"{sha((self.d / 'config.json').read_bytes())}  {dd}/config.json\n"
                                            f"{remote_sha or sha((self.d / 'ibucov_f_remote.py').read_bytes())}  {dd}/ibucov_f_remote.py\n")
        for side, host in (("login", "saul.nersc.gov"), ("dtn", "dtn01.nersc.gov")):
            (f / f"staged-{host}.txt").write_text("".join(f"STAGED\t{s}\t{t}\t{h}\t1\n" for s, t, h in dec.stage_side(cfg, side)))
        a = dec.remap_args(cfg)
        line = f"REMAPPED\t{a[1]}\t{a[2]}\t{a[3]}\t{'7' * 64}\t{a[5]}\t{a[6]}\n"
        (f / "remap.txt").write_text(remap(line) if remap else line)
        (f / "stat.tsv").write_text(stat_rows(cfg))
        return f

    def test_stage_routes_each_source_and_re_paths_the_map(self):
        with tempfile.TemporaryDirectory() as td:
            f = self.stage_dir(Path(td))
            rc, out, o = self.run_fake("stage", f, Path(td) / "log.txt", IBUCOVF_STAT=str(f / "stat.tsv"))
            self.assertEqual(rc, 0, out)
            self.assertIn("IBUCOV-F stage OK", out)
            cfg = json.loads((self.d / "config.json").read_text())
            guard, remap = sha((self.d / "ibucov_f_stage_guard.py").read_bytes()), sha((self.d / "ibucov_f_remap.py").read_bytes())
            self.assertEqual((f / "stdin.txt").read_text().splitlines(),
                             [f"saul.nersc.gov\t{guard}", f"dtn01.nersc.gov\t{guard}", f"saul.nersc.gov\t{remap}"])
            cmds = (f / "cmds.txt").read_text().splitlines()
            stages = [c for c in cmds if "ibucov_f_remote.py' stage " in c]
            self.assertEqual(len(stages), 2)
            rdep = f"'{cfg['namespace']}/deploy/{dec.HERE_REL}/ibucov_f_remote.py' stage '{cfg['namespace']}' "
            for c, side in zip(stages, ("login", "dtn")):
                self.assertTrue(c.startswith("/usr/bin/python3 -I -B - " + rdep), c)
                self.assertEqual(c[len("/usr/bin/python3 -I -B - " + rdep):].split(" "),
                                 [x for t in dec.stage_side(cfg, side) for x in t])
            self.assertNotIn("/global/cfs/", stages[0])
            self.assertNotIn(cfg["inputs"]["UNI"]["path"], stages[0])
            self.assertIn(cfg["inputs"]["UNI"]["path"], stages[1])
            self.assertIn("/usr/bin/python3 -I -B - " + " ".join(dec.remap_args(cfg)), cmds)
            self.assertIn("GO: the re-pathed map", (o / "remap-check.txt").read_text())

    def test_stage_refuses_a_deploy_helper_other_than_the_pinned_one(self):
        with tempfile.TemporaryDirectory() as td:
            f = self.stage_dir(Path(td), remote_sha="0" * 64)
            rc, out, _ = self.run_fake("stage", f, Path(td) / "log.txt", IBUCOVF_STAT=str(f / "stat.tsv"))
            self.assertEqual(rc, 7, out)
            self.assertIn("ibucov_f_remote.py is not", out)
            self.assertNotIn("stage '", (f / "cmds.txt").read_text())

    def test_stage_refuses_a_remap_that_is_not_the_declared_one(self):
        with tempfile.TemporaryDirectory() as td:
            f = self.stage_dir(Path(td), remap=lambda line: line.replace("\t1", "\t2", 1) + line)
            rc, out, _ = self.run_fake("stage", f, Path(td) / "log.txt", IBUCOVF_STAT=str(f / "stat.tsv"))
            self.assertEqual(rc, 7, out)
            self.assertIn("remap:", out)

    def test_stage_refuses_over_the_quota_before_the_deploy(self):
        with tempfile.TemporaryDirectory() as td:
            f = self.stage_dir(Path(td), used="19.00TiB")
            rc, out, _ = self.run_fake("stage", f, Path(td) / "log.txt", IBUCOVF_STAT=str(f / "stat.tsv"))
            self.assertEqual(rc, 7, out)
            self.assertIn("quota:", out)
            self.assertNotIn("test ! -e", (f / "cmds.txt").read_text())

    def run1_dir(self, td: Path, tree: str) -> Path:
        f = self.fake_dir(td)
        (f / "run1-tree.txt").write_text(tree)
        return f

    def test_drop_run1_removes_exactly_the_stop_leftovers(self):
        good = "d\t\nd\tdeploy\nd\tdeploy/.git\nf\tdeploy/.git/HEAD\nd\tout\nd\tjobs\nd\tstage\n"
        with tempfile.TemporaryDirectory() as td:
            f = self.run1_dir(Path(td), good)
            rc, out, o = self.run_fake("drop-run1", f, Path(td) / "log.txt")
            self.assertEqual(rc, 0, out)
            cmds = (f / "cmds.txt").read_text().splitlines()
            self.assertIn("find '/pscratch/sd/j/josephrb/ibucov-f-run1' -xdev -printf '%y\\t%P\\n'", cmds)
            self.assertIn("rm -rf -- '/pscratch/sd/j/josephrb/ibucov-f-run1' && test ! -e "
                          "'/pscratch/sd/j/josephrb/ibucov-f-run1' && echo GONE", cmds)
        with tempfile.TemporaryDirectory() as td:
            f = self.run1_dir(Path(td), good + "f\tstage/x.root\n")
            rc, out, _ = self.run_fake("drop-run1", f, Path(td) / "log.txt")
            self.assertEqual(rc, 7, out)
            self.assertNotIn("rm -rf", (f / "cmds.txt").read_text())
        with tempfile.TemporaryDirectory() as td:
            f = self.run1_dir(Path(td), good)
            rc, out, _ = self.run_fake("drop-run1", f, Path(td) / "log.txt", FAKE_GONE="still here")
            self.assertEqual(rc, 7, out)
            self.assertIn("run1 is not gone", out)

    def test_pilot_submits_and_logs_the_cluster_form(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.fake_dir(td), td / "log.txt"
            rc, out, o = self.run_fake("pilot", fake, log, FAKE_JID="12345;perlmutter")
            self.assertEqual(rc, 0, out)
            self.assertEqual(log.read_text(), "12345 1800 ibucovf_pilot\n")
            self.assertEqual((o / "jobid.txt").read_text(), "12345\n")
            sb = (fake / "submitted.sbatch").read_text()
            self.assertIn("\nset -C\n", sb)
            self.assertIn("SHA256SUMS-", sb)
            self.assertIn(f"export IBUCOVF_PYTHON={dec.PYTHON}", sb)
            self.assertIn("AllocTRES", (fake / "cmds.txt").read_text())
            self.assertIn("set -eC;", (fake / "cmds.txt").read_text())
            self.assertIn("status --porcelain) || exit 1; echo", (fake / "cmds.txt").read_text())

    def test_fetch_pilot_refuses_a_pilot_that_did_not_complete(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake = self.fake_dir(td, "777|ibucovf_pilot|FAILED|950|billing=256\n")
            (fake / "sacct-pilot.txt").write_text(SACCT.replace("777|ibucovf_pilot|COMPLETED|", "777|ibucovf_pilot|FAILED|"))
            log = td / "log.txt"
            log.write_text("777 1800 ibucovf_pilot\n")
            rc, out, _ = self.run_fake("fetch-pilot", fake, log)
            self.assertEqual(rc, 7, out)
            self.assertIn("'FAILED', not COMPLETED", out)
            self.assertNotIn(" - fetch ", (fake / "cmds.txt").read_text())

    def test_pilot_log_append_failure_is_not_ok(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.fake_dir(td), td / "log.txt"
            try:
                rc, out, _ = self.run_fake("pilot", fake, log, FAKE_JID="777", FAKE_BREAK_LOG="1")
            finally:
                log.chmod(0o644)
            self.assertEqual(rc, 7, out)
            self.assertIn("job 777 is submitted but the log append failed", out)
            self.assertNotIn("OK:", out)

    def test_pilot_refuses_a_deploy_that_is_not_the_bound_one(self):
        for bad in (lambda g: g.replace(self.M, "b" * 40), lambda g: g.replace("\n0\n", "\n3\n"),
                    lambda g: g.replace(g.split("\n")[2][:64], "0" * 64)):
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                fake, log = self.fake_dir(td, deploy=bad), td / "log.txt"
                rc, out, _ = self.run_fake("pilot", fake, log, FAKE_JID="777")
                self.assertEqual(rc, 7, out)
                self.assertIn("the deploy is not M", out)
                self.assertFalse((fake / "submitted.sbatch").exists())
                self.assertEqual(log.read_text(), "")

    def redeploy_dir(self, td: Path, edit=None) -> Path:
        f = self.fake_dir(td)
        cfg = json.loads((self.d / "config.json").read_text())
        dd = f"{cfg['namespace']}/deploy/{dec.HERE_REL}"
        unit = cfg["code_sha256"][f"{dec.HERE_REL}/ibucov_f_unit.py"]
        good = (f"{self.M}\n0\n{sha((self.d / 'config.json').read_bytes())}  {dd}/config.json\n"
                f"{sha((self.d / 'ibucov_f_remote.py').read_bytes())}  {dd}/ibucov_f_remote.py\n{unit}  {dd}/ibucov_f_unit.py\n")
        (f / "redeploy.txt").write_text(edit(good) if edit else good)
        return f

    def test_redeploy_moves_only_the_deploy_and_verifies_it(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.redeploy_dir(td), td / "log.txt"
            rc, out, o = self.run_fake("redeploy", fake, log)
            self.assertEqual(rc, 0, out)
            self.assertIn("IBUCOV-F redeploy OK", out)
            cmds = (fake / "cmds.txt").read_text().splitlines()
            rd = [c for c in cmds if "checkout -q --detach" in c]
            self.assertEqual(len(rd), 1, cmds)
            ns = json.loads((self.d / "config.json").read_text())["namespace"]
            self.assertIn(f"test -d '{ns}/deploy' && test ! -L '{ns}/deploy'; git -C '{ns}/deploy' fetch -q origin;", rd[0])
            self.assertIn(f"checkout -q --detach '{self.M}';", rd[0])
            self.assertIn("status --porcelain) || exit 1; echo", rd[0])
            for word in ("rm ", "mkdir", "/stage", "/out", "/jobs", "clone", "reset", "clean", "sbatch", "remote.py' stage"):
                self.assertNotIn(word, rd[0])
            self.assertEqual(log.read_text(), "")
            self.assertEqual((o / "redeploy.txt").read_text(), (fake / "redeploy.txt").read_text())

    def test_redeploy_refuses_a_deploy_that_is_not_the_bound_one(self):
        def digest(i):
            return lambda g: g.replace(g.split("\n")[i][:64], "0" * 64)
        for bad in (lambda g: g.replace(self.M, "b" * 40), lambda g: g.replace("\n0\n", "\n3\n"), digest(2), digest(3),
                    digest(4), lambda g: g + "extra\n", lambda g: "\n".join(g.split("\n")[:4]) + "\n"):
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                fake, log = self.redeploy_dir(td, bad), td / "log.txt"
                rc, out, _ = self.run_fake("redeploy", fake, log)
                self.assertEqual(rc, 7, out)
                self.assertIn("the deploy is not M, clean, with the bound config, remote and unit", out)
                self.assertNotIn("OK:", out)

    def test_redeploy_never_moves_the_deploy_under_a_live_job(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.redeploy_dir(td), td / "log.txt"
            log.write_text("777 1800 ibucovf_pilot\n")
            (fake / "squeue.txt").write_text("777|IBUCOVF_pilot|RUNNING\n")
            rc, out, _ = self.run_fake("redeploy", fake, log)
            self.assertEqual(rc, 5, out)
            self.assertIn("are live", out)
            self.assertNotIn("checkout", (fake / "cmds.txt").read_text())

    def test_redeploy_connect_failure_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.redeploy_dir(td), td / "log.txt"
            rc, out, _ = self.run_fake("redeploy", fake, log, FAKE_REDEPLOY_RC="1")
            self.assertEqual(rc, 6, out)
            self.assertIn("the redeploy failed", out)

    def test_pilot_runs_twice_in_one_namespace(self):
        """amendment 2: one job-file name per submit, so a second pilot never meets the first one's script."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.fake_dir(td), td / "log.txt"
            rc, out, o1 = self.run_fake("pilot", fake, log, out_name="out1", FAKE_JID="777")
            self.assertEqual(rc, 0, out)
            time.sleep(1.1)
            rc, out, o2 = self.run_fake("pilot", fake, log, out_name="out2", FAKE_JID="778")
            self.assertEqual(rc, 0, out)
            self.assertEqual(log.read_text(), "777 1800 ibucovf_pilot\n778 1800 ibucovf_pilot\n")
            ns = json.loads((self.d / "config.json").read_text())["namespace"]
            f1, f2 = (o1 / "jobfile.txt").read_text().strip(), (o2 / "jobfile.txt").read_text().strip()
            self.assertNotEqual(f1, f2)
            for f in (f1, f2):
                self.assertRegex(f, r"^" + re.escape(ns) + r"/jobs/ibucovf_pilot-\d{8}T\d{6}Z\.sbatch$")
            subs = [c for c in (fake / "cmds.txt").read_text().splitlines() if "sbatch --parsable" in c]
            self.assertEqual(len(subs), 2)
            for c, f in zip(subs, (f1, f2)):
                self.assertIn(f"set -eC; f='{f}'; test ! -L \"$f\"; test ! -e \"$f\"; cat > \"$f\"; sbatch --parsable \"$f\"", c)

    def test_a_log_that_is_not_a_writable_file_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.fake_dir(td), td / "logdir"
            log.mkdir()
            rc, out, _ = self.run_fake("pilot", fake, log, FAKE_JID="777")
            self.assertEqual(rc, 3, out)
            self.assertIn("not a writable regular file", out)
            self.assertFalse((fake / "cmds.txt").exists())                 # refused before any connect

    def test_a_failing_ssh_keygen_refuses_even_with_a_valid_line(self):
        with tempfile.TemporaryDirectory() as td:
            b = Path(td) / "bin"
            b.mkdir()
            (b / "ssh-keygen").write_text(FAKE_KEYGEN.rstrip("\n") + "\nexit 1\n")
            (b / "ssh-keygen").chmod(0o755)
            self._ready()
            env = dict(os.environ, IBUCOVF_LOG=str(Path(td) / "log.txt"), PATH=f"{b}:{os.environ['PATH']}")
            r = subprocess.run(["/bin/bash", str(self.d / "ibucov_f_connect.sh"), "purge", str(Path(td) / "o"), self.M,
                                "--check-only"], env=env, capture_output=True)
            out = (r.stdout + r.stderr).decode()
            self.assertEqual(r.returncode, 4, out)
            self.assertIn("the NERSC cert", out)

    def test_pilot_unreadable_job_id_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.fake_dir(td), td / "log.txt"
            rc, out, _ = self.run_fake("pilot", fake, log, FAKE_JID="Submitted batch job 5")
            self.assertEqual(rc, 6, out)
            self.assertEqual(log.read_text(), "")

    def test_fetch_pilot_reads_the_node_sums(self):
        rep = np.asarray(json.loads((self.d / "config.json").read_text())["rep"], bool)
        for sums, want in ((None, 0), (lambda t: t.replace(t[:64], "0" * 64, 1), 7)):
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                fake = self.fake_dir(td, "777|ibucovf_pilot|COMPLETED|950|billing=256\n")
                (fake / "sacct-pilot.txt").write_text(SACCT)
                shutil.copy2(pilot_tar(td, rep, sums=sums, deploy=self.M), fake / "pilot.tar")
                log = td / "log.txt"
                log.write_text("777 1800 ibucovf_pilot\n")
                rc, out, o = self.run_fake("fetch-pilot", fake, log)
                self.assertEqual(rc, want, out)
                cmds = (fake / "cmds.txt").read_text()
                self.assertIn(" SHA256SUMS-777", cmds)
                self.assertIn("MaxRSS,NodeList,AllocTRES", cmds)
                ns = json.loads((self.d / "config.json").read_text())["namespace"]
                self.assertIn(f"/usr/bin/python3 -I -B - fetch '{ns}' out ", cmds)     # the namespace, never a dir below it
                if want == 0:
                    self.assertIn("GO: pilot passes", (o / "pilot-verdict.txt").read_text())

    def test_check_only_passes_local_gates_and_never_connects(self):
        subprocess.run(["git", "-C", str(self.d), "remote", "add", "origin", str(self.d)], capture_output=True)
        subprocess.run(["git", "-C", str(self.d), "fetch", "-q", "origin"], capture_output=True)
        subprocess.run(["git", "-C", str(self.d), "branch", "-q", "-f", "main", self.M], capture_output=True)
        subprocess.run(["git", "-C", str(self.d), "update-ref", "refs/remotes/origin/main", self.M], capture_output=True)
        rc, out = self.run_w("purge", str(self.d / "o"), self.M, "--check-only")
        if rc == 4:
            self.skipTest(f"the NERSC cert gate refused (rc 4), so the cert, not the code, decided: {out.strip()}")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only: every local gate passed; no connect made", out)
        self.assertFalse((self.d / "o").exists())




class WallWrapper(unittest.TestCase):
    """The local wall (amendment 2), with WALL patched to 2 s in the copy: a stalled remote call is TERMed (KILLed if it
    ignores TERM), recorded in local-wall.txt, and refused with rc 6, with nothing logged."""
    PATCHES = (("ibucov_f_connect.template.sh", "WALL=180 ", "WALL=2 "),)
    setUpClass = classmethod(Wrapper.setUpClass.__func__)
    tearDownClass = classmethod(Wrapper.tearDownClass.__func__)
    _ready = Wrapper._ready
    run_fake = Wrapper.run_fake
    fake_dir = Wrapper.fake_dir

    def _stall(self, what, hard=False):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake, log = self.fake_dir(td), td / "log.txt"
            extra = {"FAKE_JID": "777", "FAKE_STALL": what}
            if hard:
                extra["FAKE_STALL_HARD"] = "1"
            t0 = time.monotonic()
            rc, out, o = self.run_fake("pilot", fake, log, **extra)
            took = time.monotonic() - t0
            self.assertEqual(rc, 6, out)
            self.assertIn("124 = local wall", out)
            wall = (o / "local-wall.txt").read_text()
            self.assertRegex(wall, r"local wall 2 s on \S+: TERM \d+ at ")
            self.assertEqual("KILL " in wall, hard, wall)
            self.assertEqual(log.read_text(), "")
            self.assertLess(took, 25)
            return wall

    def test_a_stalled_submit_is_termed(self):
        self.assertIn(" on submit: TERM", self._stall("sbatch --parsable"))

    def test_a_submit_that_ignores_term_is_killed(self):
        self.assertIn(" on submit: TERM", self._stall("sbatch --parsable", hard=True))

    def test_a_stalled_fence_is_termed(self):
        self.assertIn(" on sacct: TERM", self._stall("sacct -X -n -P -u josephrb"))

class UnsafePlan(unittest.TestCase):
    """A planned argument with a shell metacharacter (here a space, from a decide that is patched to emit one) refuses
    before any stage command, so the remote shell never parses it (Grok's read of 098df643, defect 1)."""
    PATCHES = (("ibucov_f_decide.py", '        print("\\n".join(t))', '        print("\\n".join(t).replace("/stage/", "/st age/"))'),)
    setUpClass = classmethod(Wrapper.setUpClass.__func__)
    tearDownClass = classmethod(Wrapper.tearDownClass.__func__)
    _ready, run_fake, fake_dir, stage_dir = Wrapper._ready, Wrapper.run_fake, Wrapper.fake_dir, Wrapper.stage_dir

    def test_an_unsafe_planned_argument_refuses_before_any_stage(self):
        with tempfile.TemporaryDirectory() as td:
            f = self.stage_dir(Path(td))
            rc, out, _ = self.run_fake("stage", f, Path(td) / "log.txt", IBUCOVF_STAT=str(f / "stat.tsv"))
            self.assertEqual(rc, 3, out)
            self.assertIn("a planned argument holds a character outside", out)
            self.assertNotIn("stage '", (f / "cmds.txt").read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
