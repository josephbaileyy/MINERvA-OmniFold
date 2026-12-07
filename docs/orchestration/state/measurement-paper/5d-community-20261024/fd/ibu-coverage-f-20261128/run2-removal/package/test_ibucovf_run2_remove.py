"""Tests of the removal package: make_removal_manifest.py, ibucovf_run2_remove.py (template and payload) and
ibucovf_run2_remove.sh. Every removal test runs on a throwaway tree under a TemporaryDirectory.

    python3 -I -B test_ibucovf_run2_remove.py
"""
import ast
import base64
import contextlib
import hashlib
import importlib.util
import io
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


gen = load("gen", HERE / "make_removal_manifest.py")


def fill(m, root, data):
    """Point a fresh remover module at root with manifest bytes data."""
    m.ROOT = root
    m.MANIFEST_SHA256 = hashlib.sha256(data).hexdigest()
    m.MANIFEST_B64 = base64.b64encode(zlib.compress(data)).decode()
    m.WALL_S = 120


def remover(root, data):
    m = load("rm%d" % time.monotonic_ns(), HERE / "ibucovf_run2_remove.py")
    fill(m, root, data)
    return m


def run(m):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = m.remote()
    finally:
        signal.alarm(0)
    return rc, buf.getvalue()


def tree(base):
    """root: a.txt (3 B), d1/b.bin (5 B), d1/d2/c (1 B), lnk -> a.txt, lnk-out -> the outside dir. outside: s (7 B),
    b.bin (5 B), d2/c (1 B), so a parent swapped for a link to it would find same-named, same-size files."""
    base = os.path.realpath(base)
    root, outside = os.path.join(base, "ibucov-f-run2"), os.path.join(base, "outside")
    os.makedirs(os.path.join(root, "d1", "d2"))
    os.makedirs(os.path.join(outside, "d2"))
    Path(root, "a.txt").write_bytes(b"abc")
    Path(root, "d1", "b.bin").write_bytes(b"12345")
    Path(root, "d1", "d2", "c").write_bytes(b"z")
    os.symlink("a.txt", os.path.join(root, "lnk"))
    os.symlink(outside, os.path.join(root, "lnk-out"))
    Path(outside, "s").write_bytes(b"x" * 7)
    Path(outside, "b.bin").write_bytes(b"12345")
    Path(outside, "d2", "c").write_bytes(b"z")
    return root, outside


def rows_of(root):
    """The tree as the generator's input: {relative path: (kind, size)}."""
    rows = {}
    for d, dirs, files in os.walk(root):
        for n in dirs + files:
            p = os.path.join(d, n)
            s = os.lstat(p)
            k = "l" if os.path.islink(p) else "d" if os.path.isdir(p) else "f"
            rows[os.path.relpath(p, root)] = (k, s.st_size)
    return rows


def manifest_for(root, hold=()):
    return gen.build(rows_of(root), hold)[0]


def outside_intact(test, outside):
    test.assertEqual(Path(outside, "s").read_bytes(), b"x" * 7)
    test.assertEqual(Path(outside, "b.bin").read_bytes(), b"12345")
    test.assertEqual(Path(outside, "d2", "c").read_bytes(), b"z")


class Remove(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root, self.outside = tree(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def test_full_manifest_removes_every_path_in_order_root_last(self):
        data = manifest_for(self.root)
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.lexists(self.root))
        outside_intact(self, self.outside)
        lines = out.splitlines()
        want = [l.split("\t")[2] for l in data.decode().splitlines()]
        self.assertEqual([l.split("\t")[2] for l in lines[:-1]], want)
        self.assertTrue(all(l.startswith("DONE\t") for l in lines[:-1]))
        self.assertEqual(lines[-1], "END\t%d\t0\t0\t%d" % (len(want), len(want)))
        self.assertEqual(want[-1], ".")

    def test_held_path_keeps_it_its_ancestors_and_the_root(self):
        data = manifest_for(self.root, hold=("d1/b.bin",))
        self.assertNotIn(b"\t.\n", data)
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(os.listdir(self.root)), ["d1"])
        self.assertEqual(os.listdir(os.path.join(self.root, "d1")), ["b.bin"])

    def test_size_mismatch_stops_there_and_touches_nothing_after(self):
        Path(self.root, "d1", "b.bin").write_bytes(b"123456")
        data = gen.build({**rows_of(self.root), "d1/b.bin": ("f", 5)}, ())[0]
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 3, out)
        lines = out.splitlines()
        self.assertEqual(lines[0], "DONE\tf\ta.txt")
        self.assertEqual(lines[1], "STOP\tsize:6\td1/b.bin")
        self.assertEqual(lines[-1], "END\t1\t0\t1\t%d" % len(data.decode().splitlines()))
        self.assertTrue(Path(self.root, "d1", "b.bin").exists())
        self.assertTrue(Path(self.root, "d1", "d2", "c").exists())
        self.assertTrue(os.path.lexists(os.path.join(self.root, "lnk")))

    def test_link_size_mismatch_stops(self):
        data = gen.build({**rows_of(self.root), "lnk": ("l", 99)}, ())[0]
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 3, out)
        self.assertIn("STOP\tsize:5\tlnk", out)
        self.assertTrue(os.path.islink(os.path.join(self.root, "lnk")))

    def test_kind_mismatch_stops(self):
        data = manifest_for(self.root)
        os.unlink(os.path.join(self.root, "a.txt"))
        os.mkdir(os.path.join(self.root, "a.txt"))
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 3, out)
        self.assertEqual(out.splitlines()[0], "STOP\tkind\ta.txt")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "a.txt")))

    def test_file_swapped_for_a_link_is_a_kind_stop_and_the_target_survives(self):
        data = manifest_for(self.root)
        os.unlink(os.path.join(self.root, "a.txt"))
        os.symlink(os.path.join(self.outside, "s"), os.path.join(self.root, "a.txt"))
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 3, out)
        self.assertEqual(out.splitlines()[0], "STOP\tkind\ta.txt")
        outside_intact(self, self.outside)

    def test_parent_swapped_for_a_link_is_not_followed(self):
        data = manifest_for(self.root)
        shutil.rmtree(os.path.join(self.root, "d1"))
        os.symlink(self.outside, os.path.join(self.root, "d1"))
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 3, out)
        self.assertTrue(out.splitlines()[1].startswith("STOP\tparent:"), out)
        self.assertTrue(out.splitlines()[1].endswith("\td1/b.bin"), out)
        outside_intact(self, self.outside)

    def test_unlisted_file_in_a_directory_stops_at_its_rmdir(self):
        data = manifest_for(self.root)
        Path(self.root, "d1", "extra").write_bytes(b"e")
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 3, out)
        self.assertEqual(out.splitlines()[-2].split("\t")[0::2], ["STOP", "d1"])
        self.assertTrue(out.splitlines()[-2].split("\t")[1].startswith("remove:"))
        self.assertEqual(Path(self.root, "d1", "extra").read_bytes(), b"e")

    def test_rerun_after_a_stop_resumes(self):
        Path(self.root, "d1", "b.bin").write_bytes(b"123456")
        data = gen.build({**rows_of(self.root), "d1/b.bin": ("f", 5)}, ())[0]
        m = remover(self.root, data)
        self.assertEqual(run(m)[0], 3)
        Path(self.root, "d1", "b.bin").write_bytes(b"12345")
        rc, out = run(m)
        self.assertEqual(rc, 0, out)
        lines = out.splitlines()
        self.assertEqual(lines[0], "ABSENT\tf\ta.txt")
        self.assertEqual(lines[1], "DONE\tf\td1/b.bin")
        self.assertFalse(os.path.lexists(self.root))
        n = len(data.decode().splitlines())
        self.assertEqual(lines[-1], "END\t%d\t1\t0\t%d" % (n - 1, n))

    def test_rerun_after_completion_is_all_absent(self):
        data = manifest_for(self.root)
        m = remover(self.root, data)
        self.assertEqual(run(m)[0], 0)
        rc, out = run(m)
        self.assertEqual(rc, 0)
        n = len(data.decode().splitlines())
        self.assertEqual(out.splitlines()[-1], "END\t0\t%d\t0\t%d" % (n, n))

    def test_missing_parent_rows_are_absent(self):
        data = manifest_for(self.root)
        shutil.rmtree(os.path.join(self.root, "d1"))
        rc, out = run(remover(self.root, data))
        self.assertEqual(rc, 0, out)
        self.assertIn("ABSENT\tf\td1/d2/c", out)
        self.assertIn("ABSENT\td\td1", out)

    def test_another_device_stops(self):
        data = manifest_for(self.root)
        m = remover(self.root, data)
        real = os.lstat

        def fake(path, *a, dir_fd=None, **k):
            s = real(path, *a, dir_fd=dir_fd, **k)
            if path == "a.txt" and dir_fd is not None:
                t = list(s[:10])
                t[2] = s.st_dev + 1
                return os.stat_result(t)
            return s
        m.os = type("O", (), {n: getattr(os, n) for n in dir(os) if not n.startswith("__")})
        m.os.lstat = staticmethod(fake)
        rc, out = run(m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(out.splitlines()[0], "STOP\tdevice\ta.txt")
        self.assertTrue(Path(self.root, "a.txt").exists())

    def test_root_that_is_a_link_refuses_and_removes_nothing(self):
        data = manifest_for(self.root)
        alias = os.path.join(os.path.dirname(self.root), "alias")
        os.symlink(self.root, alias)
        with self.assertRaises(SystemExit):
            run(remover(alias, data))
        self.assertEqual(len(rows_of(self.root)), 7)
        self.assertTrue(Path(self.root, "a.txt").exists())

    def test_root_reached_through_a_linked_parent_refuses(self):
        data = manifest_for(self.root)
        alias = os.path.join(self.td.name, "base-alias")
        os.symlink(os.path.dirname(self.root), alias)
        with self.assertRaisesRegex(SystemExit, "without a link"):
            run(remover(os.path.join(alias, "ibucov-f-run2"), data))
        self.assertTrue(Path(self.root, "a.txt").exists())

    def test_tampered_or_malformed_manifest_refuses_and_removes_nothing(self):
        good = manifest_for(self.root)
        bad = [
            good.replace(b"a.txt", b"../outside/s", 1),
            good.replace(b"f\t3\ta.txt", b"f\t3\t" + os.fsencode(self.outside) + b"/s", 1),
            good.replace(b"a.txt", b"d1//a.txt", 1),
            good.replace(b"f\t3\ta.txt", b"x\t3\ta.txt", 1),
            good.replace(b"f\t3\ta.txt", b"f\tthree\ta.txt", 1),
            good.replace(b"f\t3\ta.txt", b"f\t3", 1),
            b"d\t0\t.\n" + good.replace(b"d\t0\t.\n", b""),
            good + b"f\t3\ta.txt\n",
            good.replace(b"d\t0\t.\n", b"f\t0\t.\n"),
            b"",
        ]
        for data in bad:
            with self.subTest(data=data[:40]):
                with self.assertRaises(SystemExit):
                    run(remover(self.root, data))
                self.assertTrue(Path(self.root, "a.txt").exists())
        held = manifest_for(self.root, hold=("d1/b.bin",))
        with self.assertRaisesRegex(SystemExit, "repeats"):
            run(remover(self.root, held + held.splitlines(True)[0]))
        self.assertTrue(Path(self.root, "a.txt").exists())
        m = remover(self.root, good)
        m.MANIFEST_SHA256 = "0" * 64
        with self.assertRaises(SystemExit):
            run(m)
        self.assertTrue(Path(self.root, "a.txt").exists())
        outside_intact(self, self.outside)


class Audit(unittest.TestCase):
    """The remover under a child interpreter with an audit hook: every open is a directory open without following a
    link; the only removals are os.remove and os.rmdir, each under a directory descriptor except the root's last
    rmdir; nothing recursive and no process is started; one removal per DONE row."""

    def test_only_descriptor_unlink_and_rmdir(self):
        with tempfile.TemporaryDirectory() as td:
            root, outside = tree(td)
            data = manifest_for(root)
            code = ("import sys, os, io, contextlib, importlib.util, hashlib, base64, zlib\n"
                    "spec = importlib.util.spec_from_file_location('r', sys.argv[1])\n"
                    "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
                    "data = open(sys.argv[3], 'rb').read()\n"
                    "m.ROOT = sys.argv[2]; m.MANIFEST_SHA256 = hashlib.sha256(data).hexdigest()\n"
                    "m.MANIFEST_B64 = base64.b64encode(zlib.compress(data)).decode()\n"
                    "need = os.O_DIRECTORY | os.O_NOFOLLOW\n"
                    "ev_log = []\n"
                    "def hook(ev, args):\n"
                    "    if ev == 'open' and (not isinstance(args[2], int) or args[2] & need != need):\n"
                    "        sys.stderr.write('OPEN %r\\n' % (args,)); os._exit(9)\n"
                    "    if ev in ('shutil.rmtree', 'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn',\n"
                    "              'os.rename', 'os.truncate'):\n"
                    "        sys.stderr.write('EVENT %s\\n' % ev); os._exit(9)\n"
                    "    if ev in ('os.remove', 'os.rmdir'):\n"
                    "        ev_log.append((ev, args[0], args[1]))\n"
                    "sys.addaudithook(hook)\n"
                    "buf = io.StringIO()\n"
                    "with contextlib.redirect_stdout(buf):\n"
                    "    rc = m.remote()\n"
                    "done = [l.split('\\t')[2] for l in buf.getvalue().splitlines() if l.startswith('DONE')]\n"
                    "assert rc == 0 and len(done) == len(ev_log), (rc, len(done), len(ev_log))\n"
                    "for (ev, p, fd), rel in zip(ev_log, done):\n"
                    "    if rel == '.':\n"
                    "        assert ev == 'os.rmdir' and p == m.ROOT and fd in (None, -1), (ev, p, fd)\n"
                    "    else:\n"
                    "        assert '/' not in p and p == rel.split('/')[-1] and isinstance(fd, int) and fd >= 0, (p, fd)\n"
                    "print(len(ev_log))\n")
            mf = os.path.join(td, "manifest.tsv")
            Path(mf).write_bytes(data)
            r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE / "ibucovf_run2_remove.py"), root, mf],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(int(r.stdout), len(data.splitlines()))
            self.assertFalse(os.path.lexists(root))
            outside_intact(self, outside)


class Check(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        root, _ = tree(self.td.name)
        self.data = manifest_for(root)
        self.m = remover(root, self.data)
        self.rows = [l.split("\t") for l in self.data.decode().splitlines()]

    def tearDown(self):
        self.td.cleanup()

    def check(self, text):
        p = os.path.join(self.td.name, "remove.tsv")
        s = os.path.join(self.td.name, "summary.json")
        for f in (p, s):
            if os.path.exists(f):
                os.unlink(f)
        Path(p).write_text(text)
        with contextlib.redirect_stdout(io.StringIO()):
            return self.m.check(p, s)

    def good(self):
        body = ["DONE\t%s\t%s" % (k, r) for k, _, r in self.rows]
        return body, "END\t%d\t0\t0\t%d" % (len(body), len(body))

    def test_good_output_passes(self):
        body, end = self.good()
        self.assertEqual(self.check("\n".join(body + [end]) + "\n"), 0)

    def test_stopped_output_passes_as_incomplete(self):
        body, _ = self.good()
        self.assertEqual(self.check("\n".join(body[:2] + ["STOP\tkind\t%s" % self.rows[2][2],
                                                          "END\t2\t0\t1\t%d" % len(self.rows)]) + "\n"), 0)

    def test_defects_refuse(self):
        body, end = self.good()
        n = len(self.rows)
        cases = {
            "no END": "\n".join(body) + "\n",
            "reordered": "\n".join([body[1], body[0]] + body[2:] + [end]) + "\n",
            "STOP not last": "\n".join(["STOP\tkind\t%s" % self.rows[0][2]] + body[1:]
                                       + ["END\t%d\t0\t1\t%d" % (n - 1, n)]) + "\n",
            "END counts": "\n".join(body + ["END\t%d\t0\t0\t%d" % (n - 1, n)]) + "\n",
            "END rows": "\n".join(body + ["END\t%d\t0\t0\t%d" % (n, n + 1)]) + "\n",
            "extra row": "\n".join(body + ["DONE\tf\tzz", end]) + "\n",
            "wrong kind": "\n".join(["DONE\td\t%s" % self.rows[0][2]] + body[1:] + [end]) + "\n",
            "unknown status": "\n".join(["GONE\t%s\t%s" % tuple(self.rows[0][0::2])] + body[1:] + [end]) + "\n",
            "malformed END": "\n".join(body + ["END\tx\t0\t0\t%d" % n]) + "\n",
        }
        for name, text in cases.items():
            with self.subTest(name):
                with self.assertRaises(SystemExit):
                    self.check(text)


class Generator(unittest.TestCase):
    def test_order_leaves_then_deepest_directories_then_root(self):
        rows = {"a": ("d", 1), "a/b": ("d", 1), "a/b/f": ("f", 2), "a/l": ("l", 3), "z": ("f", 4), "a/b/c": ("d", 1)}
        data, _ = gen.build(rows, ())
        self.assertEqual([l.split("\t")[2] for l in data.decode().splitlines()],
                         ["a/b/f", "a/l", "z", "a/b/c", "a/b", "a", "."])

    def test_hold_leaves_out_the_path_its_ancestors_and_the_root(self):
        rows = {"a": ("d", 1), "a/b": ("d", 1), "a/b/f": ("f", 2), "a/g": ("f", 3), "y": ("d", 1)}
        data, totals = gen.build(rows, ("a/b/f",))
        self.assertEqual([l.split("\t")[2] for l in data.decode().splitlines()], ["a/g", "y"])
        self.assertIn("not in the manifest", totals)

    def test_hold_that_is_not_a_listed_file_refuses(self):
        rows = {"a": ("d", 1), "a/f": ("f", 2)}
        for h in ("a", "nope"):
            with self.subTest(h), self.assertRaises(SystemExit):
                gen.build(rows, (h,))

    def test_unlisted_ancestor_refuses(self):
        with self.assertRaises(SystemExit):
            gen.build({"a/f": ("f", 1)}, ())

    def raw(self, *e, end="END\t%d\t%d\t0\t0\t1"):
        lines = ["ROOT\t%s\t1\t2\t3" % gen.ROOT] + list(e)
        nd = sum(1 for x in e if x.split("\t")[1] == "d")
        return ("\n".join(lines + [end % (len(e), nd) if "%" in end else end]) + "\n").encode()

    def parse(self, data):
        old = gen.RAW_SHA256
        gen.RAW_SHA256 = hashlib.sha256(data).hexdigest()
        try:
            return gen.parse(data)
        finally:
            gen.RAW_SHA256 = old

    def test_parse_reads_a_good_listing(self):
        r = self.parse(self.raw("E\td\t4096\t1\t2\traw\t%s/a" % gen.ROOT, "E\tf\t5\t1\t1\traw\t%s/a/f" % gen.ROOT))
        self.assertEqual(r, {"a": ("d", 4096), "a/f": ("f", 5)})

    def test_parse_refuses_defects(self):
        R = gen.ROOT
        cases = {
            "errors": self.raw("E\tf\t5\t1\t1\traw\t%s/f" % R, end="END\t1\t0\t1\t0\t1"),
            "xdev": self.raw("E\tf\t5\t1\t1\traw\t%s/f" % R, end="END\t1\t0\t0\t1\t1"),
            "hex": self.raw("E\tf\t5\t1\t1\thex\t%s/f" % R),
            "kind o": self.raw("E\to\t5\t1\t1\traw\t%s/f" % R),
            "outside": self.raw("E\tf\t5\t1\t1\traw\t/pscratch/sd/j/josephrb/other/f"),
            "dotdot": self.raw("E\tf\t5\t1\t1\traw\t%s/../f" % R),
            "count": self.raw("E\tf\t5\t1\t1\traw\t%s/f" % R, end="END\t2\t0\t0\t0\t1"),
            "ERR row": self.raw("ERR\traw\t%s/f\tEACCES" % R + "\tx\tx\tx"),
        }
        for name, data in cases.items():
            with self.subTest(name), self.assertRaises(SystemExit):
                self.parse(data)
        with self.assertRaisesRegex(SystemExit, "repeats"):
            self.parse(self.raw("E\tf\t5\t1\t1\traw\t%s/f" % R, "E\tf\t5\t1\t1\traw\t%s/f" % R))
        with self.assertRaises(SystemExit):
            gen.parse(self.raw("E\tf\t5\t1\t1\traw\t%s/f" % R))    # not the pinned sha256

    def test_payload_fills_each_placeholder_once(self):
        t = (HERE / "ibucovf_run2_remove.py").read_text()
        p = gen.payload(b"f\t1\tx\n", t)
        self.assertNotIn("__MANIFEST_", p)
        with self.assertRaises(SystemExit):
            gen.payload(b"f\t1\tx\n", t + '\nX = "__MANIFEST_B64__"\n')

    def test_committed_outputs_are_the_generators(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(gen.main(["--check"]), 0)

    def test_committed_manifest_holds_back_the_staged_remap_file(self):
        rows = [l.split("\t") for l in (HERE / "REMOVAL-MANIFEST.tsv").read_text().splitlines()]
        paths = {r[2] for r in rows}
        self.assertNotIn("stage/g2r_map_uni-staged.npz", paths)
        self.assertNotIn("stage", paths)
        self.assertNotIn(".", paths)
        self.assertIn("stage/g2r_map.npz", paths)
        self.assertEqual(len(rows), 43998)

    def test_payload_decodes_to_the_committed_manifest(self):
        m = load("pay", HERE / "ibucovf_run2_remove_payload.py")
        data = (HERE / "REMOVAL-MANIFEST.tsv").read_bytes()
        self.assertEqual(m.MANIFEST_SHA256, hashlib.sha256(data).hexdigest())
        self.assertEqual(m.ROOT, "/pscratch/sd/j/josephrb/ibucov-f-run2")
        self.assertEqual(len(m.manifest()), 43998)


class Py36Grammar(unittest.TestCase):
    """The login node's /usr/bin/python3 is 3.6.15 (cov2d-noatime-probe-20261201/README.md:122)."""

    def test_parses_under_3_6_grammar(self):
        for f in ("ibucovf_run2_remove.py", "ibucovf_run2_remove_payload.py"):
            src = (HERE / f).read_text()
            ast.parse(src, feature_version=(3, 6))
            self.assertNotIn("scandir", src)
            self.assertNotIn("rmtree", src)


def small_payload(td):
    """A payload for a two-row manifest under the real ROOT, and the remote output a full run would give."""
    data = b"f\t3\ta.txt\nd\t4096\td1\n"
    p = gen.payload(data, (HERE / "ibucovf_run2_remove.py").read_text())
    return p, "DONE\tf\ta.txt\nDONE\td\td1\nEND\t2\t0\t0\t2\n"


class Driver(unittest.TestCase):
    """The driver's gates, on a copy whose constants block points at fakes and whose payload is a two-row one."""

    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        b = Path(cls.td.name)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(b / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(b / "user")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-s", str(b / "ca"), "-I", "t", "-n", "u", "-V", "+2h",
                        str(b / "user.pub")], check=True, capture_output=True)
        cls.cert = b / "user-cert.pub"

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def setUp(self):
        self.w = tempfile.TemporaryDirectory()
        w = Path(self.w.name)
        self.called = w / "ssh-called"
        pay, self.full = small_payload(w)
        self.fake_ssh(0, self.full, 0)
        (w / "pmset").write_text("#!/bin/bash\necho \"Now drawing from 'AC Power'\"\n")
        (w / "ioreg").write_text("#!/bin/bash\necho '    | \"AppleClamshellState\" = No'\n")
        for f in ("pmset", "ioreg"):
            os.chmod(w / f, 0o755)
        (w / "out").mkdir()
        self.lock = w / "window.lock"
        d = w / "pkg"
        d.mkdir()
        (d / "ibucovf_run2_remove_payload.py").write_text(pay)
        h = hashlib.sha256(pay.encode()).hexdigest()
        src = (HERE / "ibucovf_run2_remove.sh").read_text()
        head, rest = src.split("# --- environment-bound constants (the test rewrites only this block)\n", 1)
        _, tail = rest.split("# --- end of the block\n", 1)
        block = ("SSH=%s\nPMSET=%s\nIOREG=%s\nLOCK=%s\nCERT=%s\nOUTROOT=%s\nPY3=%s\nSSH_WALL_S=3\n"
                 % (w / "ssh", w / "pmset", w / "ioreg", self.lock, self.cert, w / "out", sys.executable))
        lines = tail.split("\n")
        pins = [i for i, l in enumerate(lines) if l.startswith("PY_SHA=")]
        self.assertEqual(len(pins), 1)
        lines[pins[0]] = "PY_SHA=" + h
        self.sh = d / "ibucovf_run2_remove.sh"
        self.sh.write_text(head + "# --- environment-bound constants (the test rewrites only this block)\n" + block
                           + "# --- end of the block\n" + "\n".join(lines))
        self.sha = hashlib.sha256(self.sh.read_bytes()).hexdigest()
        self.tok = "ACK-COV2D-RUN2REMOVE-20261207T0500Z"
        self.out = w / "out"

    def fake_ssh(self, sleep_s, text, rc):
        f = Path(self.w.name, "ssh")
        f.write_text("#!/bin/bash\ncat > /dev/null\ntouch %s\nsleep %d\nprintf '%s'\nexit %d\n"
                     % (self.called, sleep_s, text.replace("\t", "\\t").replace("\n", "\\n"), rc))
        os.chmod(f, 0o755)

    def tearDown(self):
        self.w.cleanup()

    def lockfile(self, token, minutes=30):
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 60 * minutes))
        self.lock.write_text("token=%s\nlane=tier3-design\nissued_utc=x\nlaunch_by_utc=%s\n" % (token, when))

    def run_sh(self, *args):
        return subprocess.run(["/bin/bash", str(self.sh), *args], capture_output=True, text=True, timeout=120)

    def test_go_sha_mismatch_refuses_before_any_connect(self):
        self.lockfile(self.tok)
        r = self.run_sh("0" * 64, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertFalse(self.called.exists())
        self.assertEqual(list(self.out.iterdir()), [])

    def test_payload_pin_mismatch_refuses(self):
        p = Path(self.w.name, "pkg", "ibucovf_run2_remove_payload.py")
        p.write_text(p.read_text() + "\n")
        self.lockfile(self.tok)
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("is not", r.stdout)
        self.assertFalse(self.called.exists())

    def test_bad_token_refuses(self):
        r = self.run_sh(self.sha, "ack-cov2d-lower")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertFalse(self.called.exists())

    def test_no_lock_or_another_token_or_lapsed_window_refuses(self):
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.lockfile("ACK-COV2D-OTHER-1")
        self.assertEqual(self.run_sh(self.sha, self.tok).returncode, 3)
        self.lockfile(self.tok, minutes=-5)
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("launch_by_utc", r.stdout)
        self.assertFalse(self.called.exists())

    def test_check_only_needs_no_lock_and_never_connects(self):
        r = self.run_sh(self.sha, self.tok, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse(self.called.exists())
        self.assertEqual(list(self.out.iterdir()), [])

    def test_held_window_connects_once_and_prints_counts(self):
        self.lockfile(self.tok)
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.called.exists())
        self.assertTrue(r.stdout.rstrip().endswith("done 2 absent 0 stopped 0 of 2 complete True"), r.stdout)
        (o,) = list(self.out.iterdir())
        self.assertEqual((o / "remove.tsv").read_text(), self.full)
        self.assertTrue((o / "SHA256SUMS").is_file())

    def test_a_remote_stop_is_exit_8_with_the_record_kept(self):
        self.fake_ssh(0, "DONE\tf\ta.txt\nSTOP\tkind\td1\nEND\t1\t0\t1\t2\n", 3)
        self.lockfile(self.tok)
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 8, r.stdout + r.stderr)
        self.assertIn("STOPPED", r.stdout)
        (o,) = list(self.out.iterdir())
        self.assertTrue((o / "SHA256SUMS").is_file())

    def test_a_remote_refusal_is_not_a_stop(self):
        self.fake_ssh(0, "", 1)
        self.lockfile(self.tok)
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)

    def test_hung_connect_is_ended_by_the_local_wall(self):
        self.fake_ssh(30, self.full, 0)
        self.lockfile(self.tok)
        t0 = time.time()
        r = self.run_sh(self.sha, self.tok)
        self.assertLess(time.time() - t0, 20)
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn("returned 142", r.stdout)
        self.assertNotIn("removal OK", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
