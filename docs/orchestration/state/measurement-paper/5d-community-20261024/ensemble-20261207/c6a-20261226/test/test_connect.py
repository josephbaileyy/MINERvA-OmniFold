#!/usr/bin/env python3
"""Tests of launch/connect_c6a.sh: its gates, with a stand-in for ssh, and that the generated scripts are the generator's. Nothing connects.

From inside the repository:  nice -n 19 python3 -B test/test_connect.py        The tests are truew139's (launch/tests/test_truew139.py, class Launcher), with this package's names."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent / "launch"
REPO = HERE.parents[7]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

TOKEN = "ACK-COV2D-T1"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Generated(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_c6a.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nothing_deletes(self):
        for f in PKG.glob("*.sh"):
            if f.name != "connect_c6a.sh":        # the launcher removes its own snapshot at home
                self.assertIsNone(re.search(r"\b(rm|rmdir|unlink)\b|-delete", f.read_text()), f.name)


class Launcher(unittest.TestCase):
    NAME = "connect_c6a.sh"
    PW = "c6a-20270102T010203Z"
    RES = ("results", PW, "1" * 64)

    def setUp(self):
        self.d = Path(fts.mkdtemp("c6a-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh", "results_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        self.closed = self.d / "home/closed"
        (self.d / "home").mkdir()
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out",
                         CLOSEDROOT=self.closed, STOPFILE=f"{self.d}/stop", CLOSED=f"{self.d}/closed.tsv", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        (self.d / "closed.tsv").write_text(f"must\t/x\nif-there\t{self.closed}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "df", 'echo "Filesystem 1024-blocks Used Available Capacity Mounted"; echo "x 1 1 ${FREE:-30000000} 1% /"')
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, why, *args, sha=None, token=TOKEN, **env):
        r = self.go(sha or self.sha, token, *args, **env)
        self.assertEqual((r.returncode, why in r.stdout), (rc, True), r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        steps = (("submit",), ("fetch", self.PW), self.RES)
        for a in steps:
            self.assertEqual(self.go(self.sha, TOKEN, *a, "--check-only").returncode, 0)
            self.refused(3, "the launcher is", *a, sha="0" * 64)
            self.refused(2, "not a cov2d ack token", *a, token="nope")
            self.refused(3, "no held cov2d window", *a, token="ACK-COV2D-T2")
            self.refused(4, "the NERSC cert has", *a, T_CERT="1000")
        for a in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "truew139" + self.PW[3:]), ("debug",), self.RES[:2], (*self.RES, "x"),
                  ("results", "../x", *self.RES[2:]), (*self.RES[:2], "x"), ("results", self.PW + "\nls", *self.RES[2:])):
            self.refused(2, "REFUSED", *a)
        for make in (lambda p: p.write_text(""), lambda p: p.symlink_to("nowhere")):       # the stop file stops all three
            make(self.d / "stop")
            for a in steps:
                self.refused(3, "no new NERSC step", *a)
            (self.d / "stop").unlink()
        for f, a in (("submit_remote.sh", steps[0]), ("fetch_remote.sh", steps[1]), ("results_remote.sh", steps[2])):
            (self.pkg / f).write_text("changed\n")
            self.refused(3, "not the pinned", *a)

    def test_the_gates_of_results(self):
        for closed in ("", f"must\t{self.closed}-2\n", f"must\t{self.d}/home\n", f"# must\t{self.closed}\n", f"open\t{self.closed}\n"):
            (self.d / "closed.tsv").write_text(closed)
            self.refused(3, "is not on the closed list", *self.RES)
        (self.d / "closed.tsv").write_text(f"must\t{self.closed}\n")
        self.closed.symlink_to(self.d / "priv")
        self.refused(3, "is a link", *self.RES)
        self.closed.unlink()
        self.refused(3, "[29999999] KiB free", *self.RES, FREE="29999999")
        self.refused(3, "[many] KiB free", *self.RES, FREE="many")
        self.assertFalse(self.closed.exists())

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f, root in ((("submit",), "submit_remote.sh", self.d / "out"), (("fetch", self.PW), "fetch_remote.sh", self.d / "out"), (self.RES, "results_remote.sh", self.closed)):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode, T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {' '.join(mode)}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())
            out, = root.glob(f"{mode[0]}-*")
            self.assertEqual(((out / "s.out").read_text(), (out / "s-rc.txt").read_text(), "remote\n" in r.stdout), ("remote\n", "2\n", False))
            self.assertEqual((root.stat().st_mode | out.stat().st_mode) & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
