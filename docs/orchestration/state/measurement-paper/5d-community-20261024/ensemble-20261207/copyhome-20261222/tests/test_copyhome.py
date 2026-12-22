#!/usr/bin/env python3
"""Tests of copyhome-20261222 (local; no NERSC, stdlib only).   python3 -B tests/test_copyhome.py [-v]

The remote script runs on synthetic files at the real relative paths, with only the /pscratch root and the pins rewritten."""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path[:0] = [str(PKG), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402
import unpack as U  # noqa: E402

TOKEN = "ACK-COV2D-T1"
PW = "gencmp139-20261222T060000Z"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Pins(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_copyhome.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_sets(self):
        rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
        n = {w: (sum(r[0] == w for r in rows), sum(int(r[2]) for r in rows if r[0] == w)) for w in ("ms139", "closure", "central", "pool")}
        self.assertEqual((n["ms139"], n["closure"][0], n["central"]), ((36, 5942216), 224, (3, 131399136 + 1215420643 + 646600)))
        self.assertEqual(n["pool"], (6, 1596996224))
        c = {Path(r[3]).name: r[1][:8] for r in rows if r[0] == "central"}
        self.assertEqual(c, {"data_b-_j-.w.npz": "db5882b8", "of_inputs_5d_v2.table.npz": "a207d63b", "data_b-_j-.union.npz": "72568b59"})


class Copy(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.root = self.d / "ps"
        self.src = (PKG / "fetch_remote.sh").read_text().replace("P=/pscratch/sd/j/josephrb\n", f"P={self.root}\n")
        out = []
        for i, ln in enumerate((PKG / "files.tsv").read_text().splitlines()):
            w, s, n, p = ln.split("\t")
            body = b"file %d" % i
            self.put(p, body)
            new = "\t".join((w, sha(body), str(len(body)), p))
            assert self.src.count(ln + "\n") == 1
            self.src = self.src.replace(ln + "\n", new + "\n")
            out.append(new)
        self.rows = [ln.split("\t") for ln in out]
        (self.d / "pkg").mkdir()
        (self.d / "pkg/files.tsv").write_text("\n".join(out) + "\n")
        p = mock.patch.object(U, "HERE", self.d / "pkg")
        p.start()
        self.addCleanup(p.stop)

    def put(self, p, body):
        (self.root / p).parent.mkdir(parents=True, exist_ok=True)
        (self.root / p).write_bytes(body)

    def job(self, n=33):
        names = [f"a{i}.npz" for i in range(n)] + ["rebuild.json"]
        for x in names:
            self.put(f"{PW}/out/{x}", x.encode())
        text = "".join(f"{sha(x.encode())}  {x}\n" for x in names)
        self.put(f"{PW}/out.sha256", text.encode())
        return sha(text.encode())

    def fetch(self, *argv):
        before = {q: q.stat().st_mtime_ns for q in self.root.rglob("*")}
        r = subprocess.run(["bash", "-s", *argv], input=self.src.encode(), capture_output=True, timeout=300)
        self.assertEqual({q: q.stat().st_mtime_ns for q in self.root.rglob("*")}, before, "the copy changed something")
        (self.d / "s.out").write_bytes(r.stdout)
        return r

    def unpack(self, which, *extra, name="new"):
        log = io.StringIO()
        with redirect_stdout(log):
            rc = U.main([which, str(self.d / "s.out"), str(self.d / name), *extra])
        return rc, log.getvalue()

    def test_each_listed_set_round_trips(self):
        for w in ("ms139", "closure", "central", "pool"):
            with self.subTest(w):
                r = self.fetch(w)
                self.assertEqual(r.returncode, 0, r.stderr[-800:])
                rc, log = self.unpack(w, name=w)
                self.assertEqual(rc, 0, log)
                want = {p: (self.root / p).read_bytes() for x, _, _, p in self.rows if x == w}
                got = {str(q.relative_to(self.d / w)): q.read_bytes() for q in (self.d / w).rglob("*") if q.is_file()}
                self.assertEqual(got, want)

    def test_the_job_arrays_round_trip(self):
        h = self.job()
        r = self.fetch("gencmp", PW, h)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.unpack("gencmp", PW, h)[0], 0)
        self.assertEqual((self.d / "new" / PW / "out/a7.npz").read_bytes(), b"a7.npz")
        self.assertEqual(self.unpack("gencmp", PW, "0" * 64, name="other")[0], 2)

    def test_the_hydrogen_arrays_round_trip_with_and_without_a_skipped_step(self):
        for i, names in enumerate((["out/flats.json", "out/h139/a_gen.npz", "out/genie135/b.npz"], ["out/flats.json", "out/h139/a_gen.npz"])):
            with self.subTest(names):
                pw = f"gencmpH139-20261222T06000{i}Z"
                for x in names:
                    self.put(f"{pw}/{x}", x.encode())
                self.put(f"{pw}/out/h139/unlisted.py", b"x")
                text = "".join(f"{sha(x.encode())}  {x}\n" for x in names).encode()
                self.put(f"{pw}/out.sha256", text)
                r = self.fetch("gencmpH", pw, sha(text))
                self.assertEqual(r.returncode, 0, r.stderr)
                rc, log = self.unpack("gencmpH", pw, sha(text), name=pw)
                self.assertEqual(rc, 0, log)
                got = {str(q.relative_to(self.d / pw / pw)) for q in (self.d / pw).rglob("*") if q.is_file()}
                self.assertEqual(got, {*names, "out.sha256"})
                self.assertEqual(self.fetch("gencmpH", pw, "0" * 64).stdout, b"")
                (self.root / pw / names[1]).write_bytes(b"changed")
                r = self.fetch("gencmpH", pw, sha(text))
                self.assertEqual((r.returncode, r.stdout), (3, b""))
        for row in ("out/../x", "/etc/hosts", "out/a/b/c", "stage/x", "out/.x"):
            with self.subTest(row):
                text = f"{sha(b'x')}  {row}\n".encode()
                self.put(f"{pw}/out.sha256", text)
                r = self.fetch("gencmpH", pw, sha(text))
                self.assertEqual((r.returncode, r.stdout), (3, b""))
                self.assertIn(b"a bad row", r.stderr)
                with self.assertRaises(ValueError):
                    U.pins("gencmpH", text, [pw, sha(text)])
        self.put(f"{pw}/out.sha256", b"")
        self.assertEqual(self.fetch("gencmpH", pw, sha(b"")).stdout, b"")

    def test_one_bad_file_sends_nothing(self):
        p = self.root / self.rows[0][3]
        keep = p.read_bytes()

        def link():
            (self.d / "t").write_bytes(keep)
            p.unlink()
            p.symlink_to(self.d / "t")
        for name, f in {"changed": lambda: p.write_bytes(b"file X"), "gone": p.unlink, "link": link}.items():
            with self.subTest(name):
                f()
                r = self.fetch("ms139")
                self.assertEqual((r.returncode, r.stdout), (3, b""))
                self.assertIn(b"FETCH-ERROR " + self.rows[0][3].encode(), r.stderr)
                p.unlink(missing_ok=True)
                p.write_bytes(keep)

    def test_a_wrong_size_pin_sends_nothing(self):
        w, s, n, p = self.rows[0]
        self.src = self.src.replace(f"{s}\t{n}\t{p}", f"{s}\t{int(n) + 1}\t{p}")
        r = self.fetch("ms139")
        self.assertEqual((r.returncode, r.stdout), (3, b""))

    def test_a_bad_job_sends_nothing(self):
        h = self.job()
        self.assertEqual(self.fetch("gencmp", PW, "0" * 64).stdout, b"")
        (self.root / PW / "out/a3.npz").write_bytes(b"x")
        r = self.fetch("gencmp", PW, h)
        self.assertEqual((r.returncode, r.stdout), (3, b""))
        r = self.fetch("gencmp", PW, self.job(32))
        self.assertEqual((r.returncode, r.stdout), (3, b""))
        self.put(f"{PW}/out.sha256", f"{sha(b'x')}  ../x\n".encode())
        r = self.fetch("gencmp", PW, sha((self.root / PW / "out.sha256").read_bytes()))
        self.assertEqual((r.returncode, r.stdout), (3, b""))

    def test_the_copy_leaves_access_times_alone(self):
        paths = [self.root / p for w, _, _, p in self.rows if w == "pool"]
        for p in paths:
            os.utime(p, (1_700_000_000, 1_750_000_000))     # older than the mtime: a plain read would update it (relatime)
        r = self.fetch("pool")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual({p.stat().st_atime for p in paths}, {1_700_000_000})

    def test_usage(self):
        for a in ((), ("x",), ("ms139", "x"), ("gencmp",), ("gencmp", "../x", "0" * 64), ("gencmp", PW, "zz"),
                  ("gencmpH", PW, "0" * 64), ("gencmp", PW.replace("139", "H139"), "0" * 64), ("gencmpH", PW.replace("139", "H139"))):
            with self.subTest(a):
                r = self.fetch(*a)
                self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_unpack_refuses_a_tar_that_is_not_the_set(self):
        self.fetch("ms139")
        good = (self.d / "s.out").read_bytes()

        def remake(change):
            with tarfile.open(fileobj=io.BytesIO(good)) as t:
                m = [(i, t.extractfile(i).read()) for i in t]
            with tarfile.open(self.d / "s.out", "w") as t:
                for i, b in change(m):
                    i.size = len(b)
                    t.addfile(i, io.BytesIO(b))

        def link(m):
            m[0][0].type = tarfile.SYMTYPE
            m[0][0].linkname = "/etc/hosts"
            return [(m[0][0], b"")] + m[1:]

        def climb(m):
            m[0][0].name = "../x"
            return m
        for name, f in {"missing": lambda m: m[1:], "twice": lambda m: m + m[:1], "bytes": lambda m: [(m[0][0], b"file X")] + m[1:],
                        "link": link, "climb": climb}.items():
            with self.subTest(name):
                remake(f)
                self.assertEqual(self.unpack("ms139")[0], 2)
                self.assertFalse((self.d / "new").exists())
        (self.d / "s.out").write_bytes(good[:len(good) // 2])
        self.assertEqual(self.unpack("ms139")[0], 2)

    def test_no_writing_command(self):
        code = "\n".join(ln for ln in (PKG / "remote_head.sh").read_text().splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|cp|ln|touch|rm|rmdir|mkdir|git|tee)\b", code))
        self.assertEqual(re.findall(r">(?!&2)[^\n]*", re.sub(r"\s#.*", "", code)), [])


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("copyhome-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = (PKG / "connect_copyhome.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / "connect_copyhome.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_copyhome.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_copyhome.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "ms139")
        self.refused(2, self.sha, "nope", "ms139")
        self.refused(3, self.sha, "ACK-COV2D-T2", "ms139")
        self.refused(4, self.sha, TOKEN, "ms139", T_CERT="2000")
        self.refused(4, self.sha, TOKEN, "central", T_CERT="4000")
        self.refused(4, self.sha, TOKEN, "pool", T_CERT="4000")
        h = "a" * 64
        for bad in ((), ("fetch",), ("ms139", "x"), ("closure", "--check-only", "x"), ("gencmp",), ("gencmp", PW), ("gencmp", PW, "zz"),
                    ("gencmp", "x; id", h), ("gencmp", PW, h, "x"), ("gencmpH", PW, h), ("gencmpH", PW.replace("139", "H139"), "zz")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        for good in (("ms139",), ("closure",), ("central",), ("pool",), ("gencmp", PW, h), ("gencmpH", PW.replace("139", "H139"), h)):
            with self.subTest(good):
                self.refused(0, self.sha, TOKEN, *good, "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / "fetch_remote.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "ms139")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "ms139")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "gencmp", PW, "a" * 64, T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith(f"saul.nersc.gov exec timeout -k 10 1500 nice -n 19 bash -s gencmp {PW} " + "a" * 64), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch_remote.sh").read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^gencmp-\d{8}T\d{6}Z$")
        self.assertEqual((out / "s.out").read_text(), "remote\n")


if __name__ == "__main__":
    unittest.main()
