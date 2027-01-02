"""Offline Linux harness. The connector under test has no transport."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import build
from test_production import write_ready

HERE = Path(__file__).resolve().parent
PW = "gibuuchprod-20270101T090000Z"
TOKEN = "ACK-COV2D-EXAMPLE"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Connector(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        d = self.d = Path(temp.name)
        self.p = d/"mock.sh"
        self.s = d/"submit_remote.sh"
        self.f = d/"fetch_remote.sh"
        for name in (*build.SENT,"submit_head.sh.in","submit_tail.sh.in","fetch_remote.sh","connect.sh.in"):
            (d/name).write_bytes((HERE/name).read_bytes())
        write_ready(d)
        for name,raw in build.render(d).items():
            (d/name).write_bytes(raw)
        (d/"psu").mkdir()
        (d/"lock").write_text(f"token={TOKEN}\n")
        (d/"mid").write_text("a"*32+"\n")
        for name, body in {
            "capture": 'echo "$*" > args; cat > received',
            "git-stub": "printf 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\thost\\tx\\tx\\n'",
            "cert-stub": 'echo "Valid: from 2000-01-01T00:00:00 to ${END_DATE:-2099-01-01T00:00:00}"',
            "stat-stub": 'echo "0 700"',
        }.items():
            path = d/name
            path.write_text("#!/bin/bash\n"+body+"\n")
            path.chmod(0o700)
        source = (d/"connect_gibuuchprod.sh").read_text()
        for key, name in dict(SSH="capture", CERT="unused", KEY="unused", STOPFILE="stop",
                              SNAPROOT="snap", OUTROOT="out", LOCK="lock", PP_GIT="git-stub",
                              PP_MID="mid", PP_PSU="psu", STAT="stat-stub").items():
            source, n = re.subn(f"^{key}=.*$", f"{key}={d/name}", source, flags=re.M)
            self.assertEqual(n, 1)
        source = source.replace("ssh-keygen -L", str(d/"cert-stub")+" -L")
        source = source.replace("saul.nersc.gov", "invalid.invalid")
        self.assertNotIn("/usr/bin/ssh", source)
        self.assertNotIn("ssh-keygen", source)
        self.p.write_text(source)

    def run_mock(self, *args, pin=None, token=TOKEN, rc=3, **env):
        r = subprocess.run(["/bin/bash", self.p, pin or sha(self.p), token, *args], cwd=self.d,
                           env=dict(HOME=str(self.d), PATH="/usr/bin:/bin", **env),
                           capture_output=True, timeout=10)
        self.assertEqual(r.returncode, rc, (r.stdout, r.stderr))
        if rc or "--check-only" in args:
            self.assertFalse((self.d/"received").exists())
        return r.stdout

    def test_guards(self):
        self.run_mock("submit", pin="0"*64)
        self.run_mock("submit", token="ACK-COV2D-OTHER")
        self.run_mock("fetch", PW+"/bad", rc=2)
        self.run_mock("submit", END_DATE="2001-01-01T00:00:00", rc=4)
        self.run_mock("submit", ENS_DRY_RUN="1", rc=2)
        self.run_mock("submit", "--check-only", rc=0)
        stop = self.d/"stop"
        stop.touch()
        for args in (("submit",), ("fetch", PW)):
            self.assertIn(b"no new NERSC step", self.run_mock(*args))
        stop.unlink()
        (self.d/"psu/BAT0").touch()
        self.assertIn(b"battery", self.run_mock("submit"))
        (self.d/"psu/BAT0").unlink()
        self.s.write_text("changed")
        self.assertIn(b"pinned", self.run_mock("submit"))
        old = sha(self.f)
        self.f.write_text("# /.tape/\n")
        self.p.write_text(self.p.read_text().replace(old, sha(self.f)))
        self.assertIn(b"blinding", self.run_mock("fetch", PW, rc=6))

    def test_unsigned_refuses_before_contact(self):
        self.p.write_text(self.p.read_text().replace("READY=yes","READY=no"))
        self.assertIn(b"pilot decision",self.run_mock("submit"))

    def test_snapshot(self):
        for args, p in [(("submit",), self.s), (("fetch", PW), self.f)]:
            self.run_mock(*args, rc=0)
            self.assertIn("bash -s "+" ".join(args), (self.d/"args").read_text())
            received = self.d/"received"
            self.assertEqual(received.read_bytes(), p.read_bytes())
            received.unlink()


if __name__ == "__main__":
    unittest.main(verbosity=2)
