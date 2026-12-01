"""Tests for IBUCOV-F's binding package: the remote helper on a fake tree (O_NOATIME injected by the harness only, as
CENTER2D's fetch tests do, since macOS has none), the local decisions, make_config, gen_connect, and the wrapper's
local gates in --check-only mode. Nothing here connects anywhere.
run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -I -B test_ibucov_f_connect.py
"""
import copy
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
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

    def test_production_cfs_constants(self):
        """The bound CFS rule: /global/cfs is CFS, and no host may read it until cov2d and the director rule."""
        ns = {"__name__": "remote"}
        exec(compile(REMOTE.read_text(), str(REMOTE), "exec"), ns)
        self.assertEqual(ns["CFS"], ("/global/cfs",))
        self.assertEqual(ns["CFS_READ_HOSTS"], ())

    def run_cfs(self, cfs, hosts, *args):
        inj = ("import os, sys; os.O_NOATIME = 0; ns = {'__name__': 'remote'}; p = %r; "
               "exec(compile(open(p).read(), p, 'exec'), ns); ns['NS_PREFIX'] = sys.argv[1]; "
               "ns['ROOTS'] = (os.path.dirname(sys.argv[1]),); ns['CFS'] = (sys.argv[2],); "
               "ns['CFS_READ_HOSTS'] = tuple(h for h in sys.argv[3].split(':') if h); "
               "sys.exit(ns['main'](['remote'] + sys.argv[4:]))" % str(REMOTE))
        return subprocess.run([sys.executable, "-I", "-B", "-c", inj, f"{self.root}/ibucov-f-", str(cfs), hosts, *args],
                              capture_output=True)

    def test_a_cfs_source_refuses_before_anything_is_opened(self):
        """A plain source first, then one on CFS: the whole stage refuses before the first copy, on every host while
        CFS_READ_HOSTS is empty, and on a host not in it."""
        cfs = self.root / "cfs"
        a = self.mk("a", b"plain")
        c = self.mk("c", b"cv", cfs / "cdirs")
        for hosts in ("", "nosuchhost01"):
            r = self.run_cfs(cfs, hosts, "stage", str(self.ns), str(a), str(self.ns / "stage" / "a"), sha(b"plain"),
                             str(c), str(self.ns / "stage" / "c"), sha(b"cv"))
            self.assertEqual(r.returncode, 9, r.stderr)
            self.assertIn(f"{c} is on CFS and ".encode(), r.stderr)
            self.assertIn(b"nothing was opened", r.stderr)
            self.assertFalse((self.ns / "stage").exists())

    def test_a_cfs_source_reached_through_a_link_refuses(self):
        """The source's path is outside CFS but resolves into it (a symlinked directory)."""
        cfs = self.root / "cfs"
        c = self.mk("c", b"cv", cfs / "cdirs")
        os.symlink(cfs / "cdirs", self.src / "via")
        r = self.run_cfs(cfs, "", "stage", str(self.ns), str(self.src / "via" / "c"), str(self.ns / "stage" / "c"),
                         sha(b"cv"))
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(b"is on CFS and ", r.stderr)
        self.assertFalse((self.ns / "stage").exists())

    def test_a_cfs_spelling_that_resolves_elsewhere_refuses(self):
        """The source is spelled under CFS, whose root here is a link to a plain directory."""
        real = self.root / "elsewhere"
        c = self.mk("c", b"cv", real)
        os.symlink(real, self.root / "cfs")
        r = self.run_cfs(self.root / "cfs", "", "stage", str(self.ns), str(self.root / "cfs" / "c"),
                         str(self.ns / "stage" / "c"), sha(b"cv"))
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertIn(b"is on CFS and ", r.stderr)
        self.assertFalse((self.ns / "stage").exists())

    def test_a_listed_host_may_read_cfs_and_a_sibling_prefix_is_not_cfs(self):
        cfs = self.root / "cfs"
        c = self.mk("c", b"cv", cfs / "cdirs")
        me = os.uname().nodename.split(".")[0]
        r = self.run_cfs(cfs, f"other01:{me}", "stage", str(self.ns), str(c), str(self.ns / "stage" / "c"), sha(b"cv"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.ns / "stage" / "c").read_bytes(), b"cv")
        x = self.mk("x", b"near", self.root / "cfsx")
        r = self.run_cfs(cfs, "", "stage", str(self.ns), str(x), str(self.ns / "stage" / "x"), sha(b"near"))
        self.assertEqual(r.returncode, 0, r.stderr)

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
        self.assertEqual(len(plan), 10 + 5 + 2)
        self.assertEqual(sum("/laterals/" in t for _, t, _ in plan), 10)
        self.assertTrue(all(t.startswith(self.cfg["namespace"] + "/stage/") for _, t, _ in plan))
        self.assertNotIn(self.cfg["inputs"]["UNI"]["path"], [s for s, _, _ in plan])     # $UNI is never copied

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
        cfg = mc.build(REPO, "/pscratch/sd/j/josephrb/ibucov-f-run1")
        self.assertNotIn("deploy_head", cfg)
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
case "$cmd" in
  *"sacct -X"*) cat "$FAKE_DIR/sacct.txt" ;;
  *squeue*) : ;;
  *"sbatch --parsable"*) cat > "$FAKE_DIR/submitted.sbatch"; [ -z "$FAKE_BREAK_LOG" ] || chmod 444 "$IBUCOVF_LOG"
                         echo "$FAKE_JID" ;;
  *"sacct -j"*) cat "$FAKE_DIR/sacct-pilot.txt" ;;
  *"rev-parse HEAD"*) cat "$FAKE_DIR/deploy.txt" ;;
  *" - fetch "*) cat "$FAKE_DIR/pilot.tar"; echo "FETCH-DONE 19 files" >&2 ;;
  *) echo "unexpected: $cmd" >&2; exit 99 ;;
esac
"""
FAKE_KEYGEN = "#!/bin/bash\necho '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\n"


class Wrapper(unittest.TestCase):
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
                  "ibucov_f_core.py", "ibucov_f_connect.template.sh", "gen_connect.py"):
            shutil.copy2(HERE / f, cls.d)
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
        all_once = "@@REMOTE_SHA@@ @@DECIDE_SHA@@ @@JOBS_SHA@@ @@READOUT_SHA@@ @@CONFIG_SHA@@\n"
        for bad in (all_once + "@@REMOTE_SHA@@\n", all_once + "@@EXTRA@@\n", "@@REMOTE_SHA@@\n"):
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                for f in ("ibucov_f_remote.py", "ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_readout.py",
                          "config.json"):
                    shutil.copy2(self.d / f, td)
                (td / "ibucov_f_connect.template.sh").write_text(bad)
                r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "gen_connect.py"), str(td)],
                                   capture_output=True)
                self.assertEqual(r.returncode, 2, bad)

    def test_tampered_helper_or_config_refuses(self):
        for name in ("ibucov_f_remote.py", "ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_readout.py",
                     "config.json"):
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

    def run_fake(self, mode, fake: Path, log: Path, **env_extra):
        self._ready()
        env = dict(os.environ, IBUCOVF_LOG=str(log), FAKE_DIR=str(fake), PATH=f"{self.bin}:{os.environ['PATH']}",
                   **env_extra)
        out = fake / "out"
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
