#!/usr/bin/env python3
"""Tests for the REGCOV fetch package: validate-rcf.py on synthetic streams, rcf-remote.py run locally on a copy
whose pins point at temporary files, and connect-rcf.sh end to end with stand-in ssh and pmset on PATH and a
throwaway certificate under a temporary HOME. Nothing contacts NERSC, and the real certificate is never read.

Run: python3 -I test_rcf.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIST = HERE / "fetch-list.sha256"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


V = load("validate_rcf", HERE / "validate-rcf.py")


def pins_from_source(path: Path) -> list[tuple[str, str]]:
    return re.findall(r'\("([0-9a-f]{64})",\s*"(/[^"]+)"\)', path.read_text())


class TestPinsAgree(unittest.TestCase):
    def test_remote_validator_and_list_agree(self):
        want = [tuple(line.split()) for line in LIST.read_text().splitlines()]
        self.assertEqual(len(want), 32)
        self.assertEqual(pins_from_source(HERE / "rcf-remote.py"), want)
        self.assertEqual(pins_from_source(HERE / "validate-rcf.py"), want)
        self.assertEqual(len({p.rsplit("/", 1)[1] for _, p in want}), 32)

    def test_remote_has_no_listing_or_glob(self):
        src = "\n".join(l.split("#", 1)[0] for l in (HERE / "rcf-remote.py").read_text().splitlines())  # code, not comments
        for bad in ("listdir", "scandir", "glob", "walk(", "chdir", "os.stat(", "subprocess", "O_WRONLY", "O_CREAT"):
            self.assertNotIn(bad, src)
        self.assertIn("os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW", src)


class Synthetic(unittest.TestCase):
    """judge() under patched pins: three small payloads."""

    def setUp(self):
        self.saved = (V.PINS, V.N)
        self.data = [b"alpha\n\x00\x01", b"", b"gamma" * 100]
        V.PINS = [(hashlib.sha256(d).hexdigest(), f"/x/f{i}.npz") for i, d in enumerate(self.data)]
        V.N = len(V.PINS)

    def tearDown(self):
        V.PINS, V.N = self.saved

    def stream(self, recs=None, py=b"3.6", n=None, end=b"RCF END\n"):
        s = b"RCF BEGIN py=%s n=%d\n" % (py, V.N if n is None else n)
        for i, d in enumerate(self.data) if recs is None else recs:
            if isinstance(d, tuple):   # ("RAW", record bytes) is written as-is
                s += d[1]
            else:
                s += b"RCF FILE %d %d %s\n" % (i, len(d), hashlib.sha256(d).hexdigest().encode()) + d + b"\n"
        return s + end

    def test_pass(self):
        t, v, py, p = V.judge(self.stream(), b"")
        self.assertEqual((t, v, py), ("VALID", "PASS", "3.6"))
        self.assertEqual(p, self.data)

    def test_pin_mismatch_fails(self):
        V.PINS[2] = ("0" * 64, V.PINS[2][1])
        self.assertEqual(V.judge(self.stream(), b"")[:2], ("VALID", "FAIL"))

    def test_header_sha_mismatch_fails(self):
        s = self.stream().replace(hashlib.sha256(self.data[0]).hexdigest().encode(), b"f" * 64, 1)
        self.assertEqual(V.judge(s, b"")[:2], ("VALID", "FAIL"))

    def test_skip_fails(self):
        recs = [(0, self.data[0]), (1, ("RAW", b"RCF SKIP 1 open-errno-2\n")), (2, self.data[2])]
        self.assertEqual(V.judge(self.stream(recs), b"")[:2], ("VALID", "FAIL"))

    def test_stderr_fails(self):
        self.assertEqual(V.judge(self.stream(), b"warning\n")[:2], ("VALID", "FAIL"))

    def test_abort_is_valid_fail(self):
        s = b"RCF BEGIN py=3.6 n=%d\nRCF ABORT no-O_NOATIME\n" % V.N
        self.assertEqual(V.judge(s, b"")[:2], ("VALID", "FAIL"))
        self.assertEqual(V.judge(s + b"x", b"")[0], "INVALID")

    def test_invalid_shapes(self):
        good = self.stream()
        bad = {
            "order": self.stream([(1, self.data[1]), (0, self.data[0]), (2, self.data[2])]),
            "truncated": good[:-20],
            "trailing": good + b"x",
            "no-end": self.stream(end=b""),
            "old-python": self.stream(py=b"3.5"),
            "n": self.stream(n=V.N + 1),
            "size-lie": good.replace(b"RCF FILE 0 %d " % len(self.data[0]), b"RCF FILE 0 %d " % (len(self.data[0]) + 1), 1),
            "empty": b"",
            "garbage-line": self.stream([(0, self.data[0]), (1, ("RAW", b"RCF FILE one\n")), (2, self.data[2])]),
        }
        for k, s in bad.items():
            with self.subTest(k):
                self.assertEqual(V.judge(s, b"")[:2], ("INVALID", "NONE"))

    def test_main_writes_files_only_on_pass(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "pass"
            out.mkdir()
            (out / "stream.out").write_bytes(self.stream())
            (out / "stream.err").write_bytes(b"")
            self.assertEqual(V.main(["v", str(out)]), 0)
            self.assertEqual(sorted(p.name for p in (out / "files").iterdir()), ["f0.npz", "f1.npz", "f2.npz"])
            self.assertEqual((out / "files" / "f2.npz").read_bytes(), self.data[2])
            out2 = Path(td) / "fail"
            out2.mkdir()
            (out2 / "stream.out").write_bytes(self.stream())
            (out2 / "stream.err").write_bytes(b"x")
            self.assertEqual(V.main(["v", str(out2)]), 0)
            self.assertFalse((out2 / "files").exists())


class Remote(unittest.TestCase):
    """rcf-remote.py on a copy whose pins are temporary files. macOS has no O_NOATIME, so the copy gets a test-only
    shim os.O_NOATIME = 0 (the unshimmed script's ABORT path is tested on its own)."""

    def run_copy(self, td: Path, pins: list[tuple[str, str]], shim: bool = True) -> bytes:
        src = (HERE / "rcf-remote.py").read_text()
        block = "".join(f'    ("{h}",\n     "{p}"),\n' for h, p in pins)
        src = re.sub(r"PINS = \[\n.*?\n\]", "PINS = [\n" + block + "]", src, count=1, flags=re.S)
        if shim:
            src = src.replace("import sys\n", "import sys\nos.O_NOATIME = 0  # TEST SHIM ONLY\n", 1)
        p = td / "remote-copy.py"
        p.write_text(src)
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"], input=p.read_bytes(), capture_output=True, timeout=60)
        self.assertEqual(r.stderr, b"")
        return r.stdout

    def test_end_to_end_pass_and_skips(self):
        with tempfile.TemporaryDirectory() as t:
            td = Path(t)
            a, b = td / "a.npz", td / "b.npz"
            a.write_bytes(os.urandom(5000))
            b.write_bytes(b"")
            (td / "link.npz").symlink_to(a)
            (td / "dir.npz").mkdir()
            good = [(hashlib.sha256(a.read_bytes()).hexdigest(), str(a)), (hashlib.sha256(b"").hexdigest(), str(b))]
            s = self.run_copy(td, good)
            saved = (V.PINS, V.N)
            try:
                V.PINS, V.N = good, 2
                self.assertEqual(V.judge(s, b"")[:2], ("VALID", "PASS"))
                bad = good + [("0" * 64, str(td / "missing.npz")), ("0" * 64, str(td / "link.npz")),
                              ("0" * 64, str(td / "dir.npz"))]
                s2 = self.run_copy(td, bad)
                self.assertIn(b"RCF SKIP 2 open-errno-2\n", s2)
                self.assertRegex(s2, rb"RCF SKIP 3 open-errno-\d+\n")   # O_NOFOLLOW refuses the symlink
                self.assertIn(b"RCF SKIP 4 not-regular\n", s2)
                V.PINS, V.N = bad, 5
                self.assertEqual(V.judge(s2, b"")[:2], ("VALID", "FAIL"))
            finally:
                V.PINS, V.N = saved

    @unittest.skipIf(hasattr(os, "O_NOATIME"), "this platform has O_NOATIME")
    def test_no_noatime_aborts_without_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            td = Path(t)
            a = td / "a.npz"
            a.write_bytes(b"x")
            s = self.run_copy(td, [(hashlib.sha256(b"x").hexdigest(), str(a))], shim=False)
            self.assertEqual(s, b"RCF BEGIN py=%d.%d n=1\nRCF ABORT no-O_NOATIME\n" % sys.version_info[:2])


class Connector(unittest.TestCase):
    """connect-rcf.sh from a temp copy of this directory, with stand-in ssh/pmset and a throwaway cert."""

    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="rcf-test-"))
        self.pkg = self.td / "pkg"
        self.pkg.mkdir()
        for f in ("connect-rcf.sh", "rcf-remote.py", "validate-rcf.py"):
            shutil.copy2(HERE / f, self.pkg / f)
        self.bin = self.td / "bin"
        self.bin.mkdir()
        self.home = self.td / "home"
        (self.home / ".ssh").mkdir(parents=True)
        self.parent = self.td / "parent"
        self.parent.mkdir()
        self.go = hashlib.sha256((self.pkg / "rcf-remote.py").read_bytes()).hexdigest()

    def tearDown(self):
        shutil.rmtree(self.td)

    def stub(self, name: str, body: str):
        p = self.bin / name
        p.write_text("#!/bin/bash\n" + body + "\n")
        p.chmod(0o755)

    def cert(self, validity: str):
        c = self.td / "ca"
        c.mkdir(exist_ok=True)
        for k in ("ca", "k"):
            if not (c / k).exists():
                subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(c / k)], check=True)
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-s", str(c / "ca"), "-I", "t", "-n", "u", "-V", validity,
                        str(c / "k.pub")], check=True, capture_output=True)
        shutil.copy(c / "k-cert.pub", self.home / ".ssh" / "nersc-cert.pub")

    def run_conn(self, go=None, ac=True, extra_env=None):
        self.stub("pmset", "echo \"Now drawing from '%s'\"" % ("AC Power" if ac else "Battery Power"))
        env = {"PATH": f"{self.bin}:/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(self.home), "LC_ALL": "C"}
        env.update(extra_env or {})
        r = subprocess.run(["/bin/bash", str(self.pkg / "connect-rcf.sh"), go or self.go, str(self.parent)],
                           capture_output=True, env=env, timeout=120)
        return r.returncode, r.stdout.decode(), r.stderr.decode()

    def test_go_mismatch(self):
        self.cert("-1h:+2h")
        rc, out, err = self.run_conn(go="0" * 64)
        self.assertEqual((rc, out, err), (3, "RCF-REFUSED GO-MISMATCH\n", ""))

    def test_bound_mismatch_on_edited_remote(self):
        self.cert("-1h:+2h")
        p = self.pkg / "rcf-remote.py"
        p.write_text(p.read_text() + "\n")
        go = hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(self.run_conn(go=go)[:2], (3, "RCF-REFUSED BOUND-MISMATCH\n"))

    def test_no_ac(self):
        self.cert("-1h:+2h")
        self.assertEqual(self.run_conn(ac=False)[:2], (3, "RCF-REFUSED NO-AC\n"))

    def test_cert_expired_short_and_missing(self):
        self.cert("-3h:-1h")
        self.assertEqual(self.run_conn()[:2], (3, "RCF-REFUSED NO-CERT\n"))
        self.cert("-1h:+5m")   # 300 s < wall 180 + margin 600
        self.assertEqual(self.run_conn()[:2], (3, "RCF-REFUSED NO-CERT\n"))
        os.remove(self.home / ".ssh" / "nersc-cert.pub")
        self.assertEqual(self.run_conn()[:2], (3, "RCF-REFUSED NO-CERT\n"))

    def test_usage(self):
        self.cert("-1h:+2h")
        self.assertEqual(self.run_conn(go="short")[:2], (3, "RCF-REFUSED USAGE\n"))

    def test_standin_remote_all_missing_is_valid_fail(self):
        """A stand-in ssh runs the remote locally (with the test shim): every real path is missing here, so every
        record is SKIP, the transcript is VALID, the verdict FAIL, and no files/ is written."""
        self.cert("-1h:+2h")
        self.stub("ssh", "/usr/bin/perl -pe 's/^import sys$/import sys\\nimport os; os.O_NOATIME = 0/' | /usr/bin/python3 -I -B -S -")
        rc, out, err = self.run_conn()
        self.assertEqual(err, "")
        self.assertEqual(rc, 1)
        self.assertRegex(out, r"^RCF-EXIT rc=0 transcript=VALID verdict=FAIL err-bytes=0 out=\w{6}\n$")
        outdir = next(self.parent.glob("out-rcf.*"))
        self.assertFalse((outdir / "files").exists())
        self.assertTrue((outdir / "SHA256SUMS").exists() and (outdir / "STREAM.sha256").exists())

    def test_garbage_remote_is_quarantined(self):
        self.cert("-1h:+2h")
        self.stub("ssh", "cat > /dev/null; echo hello")
        rc, out, _ = self.run_conn()
        self.assertEqual(rc, 1)
        self.assertRegex(out, r"^RCF-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=0 out=\w{6}\n$")
        outdir = next(self.parent.glob("out-rcf.*"))
        self.assertTrue((outdir / "INVALID-DO-NOT-READ").exists())
        self.assertFalse((outdir / "stream.out").exists())
        self.assertTrue((outdir / "quarantine-do-not-read" / "stream.out").exists())

    def test_wall_expiry_is_invalid(self):
        self.cert("-1h:+2h")
        self.stub("ssh", "sleep 30")
        rc, out, _ = self.run_conn(extra_env={"RCF_CONNECT_WALL": "2"})
        self.assertEqual(rc, 1)
        self.assertIn("transcript=INVALID verdict=NONE", out)

    def test_wall_override_cannot_lengthen(self):
        self.cert("-1h:+2h")
        self.assertEqual(self.run_conn(extra_env={"RCF_CONNECT_WALL": "500"})[:2], (3, "RCF-REFUSED USAGE\n"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
