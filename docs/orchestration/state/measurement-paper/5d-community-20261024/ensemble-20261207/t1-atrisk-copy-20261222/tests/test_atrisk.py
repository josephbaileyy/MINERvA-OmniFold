#!/usr/bin/env python3
"""Tests of t1-atrisk-copy-20261222 (local; no NERSC, stdlib only).   python3 -B tests/test_atrisk.py [-v]

The remote script runs on synthetic files at the real relative paths, with only the /pscratch root and the pins rewritten."""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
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
OLD = 1_700_000_000


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Copy(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("atrisk-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.root = self.d / "scratch"
        self.rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
        for i, r in enumerate(self.rows):
            p = self.root / r[3]
            p.parent.mkdir(parents=True, exist_ok=True)
            b = f"{r[3]}\n".encode() * (i + 1)
            p.write_bytes(b)
            os.utime(p, (OLD + i, OLD + 1000 + i))
            if r[0] == "stability":
                r[1:3] = sha(b), str(len(b))
        tsv = "".join("\t".join(r) + "\n" for r in self.rows)
        code = (PKG / "fetch_remote.sh").read_text()
        assert code.count((PKG / "files.tsv").read_text()) == code.count("\nP=/pscratch/sd/j/josephrb\n") == 1
        self.code = code.replace((PKG / "files.tsv").read_text(), tsv).replace("\nP=/pscratch/sd/j/josephrb\n", f"\nP={self.root}\n")
        (self.d / "pkg").mkdir()
        (self.d / "pkg/files.tsv").write_text(tsv)

    def fetch(self, *args):
        r = subprocess.run(["bash", "-s", *(args or ("fetch",))], input=self.code.encode(), capture_output=True, timeout=60)
        (self.d / "s.out").write_bytes(r.stdout)
        (self.d / "s.err").write_bytes(r.stderr)
        return r.returncode, r.stderr.decode()

    def unpack(self):
        shutil.rmtree(self.d / "home", ignore_errors=True)
        buf = io.StringIO()
        with mock.patch.object(U, "HERE", self.d / "pkg"), redirect_stdout(buf):
            rc = U.main([str(self.d / "s.out"), str(self.d / "s.err"), str(self.d / "home")])
        return rc, buf.getvalue()

    def test_round_trip(self):
        rc, err = self.fetch()
        self.assertEqual(rc, 0, err)
        with tarfile.open(self.d / "s.out") as t:
            self.assertEqual([m.name for m in t], [r[3] for r in self.rows])      # sigma first
        rc, text = self.unpack()
        self.assertEqual(rc, 0, text)
        self.assertEqual(text, "sigma: 100 of 100 home\nstability: 21 of 21 home\n")
        log = [ln.split("\t") for ln in (self.d / "home/COPY.tsv").read_text().splitlines()[1:]]
        for i, (r, c) in enumerate(zip(self.rows, log)):
            b = (self.root / r[3]).read_bytes()
            self.assertEqual((self.d / "home" / r[3]).read_bytes(), b)
            self.assertEqual(c, [r[0], sha(b), str(len(b)), str(OLD + 1000 + i), str(OLD + i), r[3]])

    def test_access_times_stay(self):
        self.fetch()
        for i, r in enumerate(self.rows):
            self.assertEqual(int((self.root / r[3]).stat().st_atime), OLD + i)

    def test_missing_and_bad_files_do_not_stop_the_rest(self):
        (self.root / self.rows[0][3]).unlink()
        (self.root / self.rows[41][3]).unlink()
        (self.root / self.rows[105][3]).unlink()
        p = self.root / self.rows[110][3]
        p.write_bytes(b"x" * p.stat().st_size)                 # right size, other bytes
        q = self.root / self.rows[7][3]
        q.unlink()
        q.symlink_to(self.root / self.rows[8][3])
        rc, err = self.fetch()
        self.assertEqual(rc, 5, err)
        self.assertIn("listed=121 sent=116 missing=3 errors=2 rc=5", err)
        rc, text = self.unpack()
        self.assertEqual(rc, 5)
        self.assertEqual([ln for ln in text.splitlines() if ln.startswith("MISSING")], [f"MISSING on NERSC {self.rows[i][3]}" for i in (0, 41, 105)])
        self.assertEqual([ln for ln in text.splitlines() if ln.startswith("NOT")], [f"NOT COPIED {self.rows[i][3]}" for i in (7, 110)])
        self.assertIn("sigma: 97 of 100 home\nstability: 19 of 21 home", text)

    def test_a_whole_folder_gone(self):
        shutil.rmtree((self.root / self.rows[0][3]).parent)
        rc, err = self.fetch()
        self.assertEqual((rc, err.count("\nMISSING sigma ")), (5, 100), err)
        self.assertIn("stability: 21 of 21 home", self.unpack()[1])

    def test_an_unreachable_root_is_not_a_missing_file(self):
        shutil.rmtree(self.root)
        rc, err = self.fetch()
        self.assertEqual((rc, "MISSING" in err), (3, False))
        self.assertEqual(self.unpack()[0], 3)

    @unittest.skipIf(os.geteuid() == 0, "root can search any folder")
    def test_a_closed_folder_is_an_error_not_a_missing_file(self):
        d = (self.root / self.rows[0][3]).parent
        d.chmod(0o600)
        rc, err = self.fetch()
        d.chmod(0o700)
        self.assertEqual((rc, err.count("\nFETCH-ERROR sigma "), "MISSING" in err), (5, 100, False), err)

    def test_nothing_left(self):
        for r in self.rows:
            (self.root / r[3]).unlink()
        self.assertEqual(self.fetch()[0], 3)
        rc, text = self.unpack()
        self.assertEqual((rc, text.count("MISSING on NERSC")), (5, 121))

    def test_a_cut_or_changed_tar(self):
        self.fetch()
        raw = (self.d / "s.out").read_bytes()
        with tarfile.open(self.d / "s.out") as t:
            at = t.getmember(self.rows[50][3]).offset
            d9 = t.getmember(self.rows[9][3]).offset_data
        (self.d / "s.out").write_bytes(raw[:at + 600])
        rc, text = self.unpack()
        self.assertEqual(rc, 5)
        self.assertIn("sigma: 50 of 100 home\nstability: 0 of 21 home", text)
        (self.d / "s.out").write_bytes(raw[:d9] + b"X" + raw[d9 + 1:])
        rc, text = self.unpack()
        self.assertEqual((rc, f"NOT COPIED {self.rows[9][3]}\n" in text), (5, True), text)
        self.assertFalse((self.d / "home" / self.rows[9][3]).exists())

    def test_a_log_that_does_not_fit_refuses(self):
        self.fetch()
        log = (self.d / "s.err").read_text()
        ln = log.splitlines()
        for bad in ("\n".join(ln[:5] + ln[6:]), log + ln[3] + "\n", log + "MISSING sigma ../x\n", log.replace("GOT stability", "GOT sigma", 1)):
            (self.d / "s.err").write_text(bad)
            rc, text = self.unpack()
            self.assertEqual((rc, (self.d / "home").exists()), (3, False), text)

    def test_the_committed_pin_is_checked_at_home_too(self):
        self.fetch()
        r = self.rows[100]
        t = (self.d / "pkg/files.tsv").read_text()
        (self.d / "pkg/files.tsv").write_text(t.replace(r[1], "0" * 64))
        rc, text = self.unpack()
        self.assertEqual((rc, f"NOT COPIED {r[3]}\n" in text), (5, True))

    def test_usage(self):
        self.assertEqual(self.fetch("x")[0], 2)
        self.assertEqual(self.fetch("fetch", "x")[0], 2)

    def test_generated_files_and_no_writing_command(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_atrisk.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        code = "\n".join(ln for ln in (PKG / "remote_head.sh").read_text().splitlines() if not ln.lstrip().startswith("#"))
        self.assertIsNone(re.search(r"\b(rm|mv|cp|touch|mkdir|ln|tee|sbatch|scancel|chmod|truncate|python3?)\b|of=|>\s*[\"$/]", code))


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("atrisk-l-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = (PKG / "connect_atrisk.sh").read_text()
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
        (self.pkg / "connect_atrisk.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_atrisk.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_atrisk.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "fetch")
        self.refused(2, self.sha, "nope", "fetch")
        self.refused(3, self.sha, "ACK-COV2D-T2", "fetch")
        self.refused(4, self.sha, TOKEN, "fetch", T_CERT="2000")
        for bad in ((), ("ms139",), ("fetch", "x"), ("fetch", "--check-only", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "fetch", "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / "fetch_remote.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "fetch")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "fetch")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "fetch", T_RC="5")
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 900 nice -n 19 bash -s fetch"), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch_remote.sh").read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^fetch-\d{8}T\d{6}Z$")
        self.assertEqual((out / "s.out").read_text(), "remote\n")


if __name__ == "__main__":
    unittest.main()
