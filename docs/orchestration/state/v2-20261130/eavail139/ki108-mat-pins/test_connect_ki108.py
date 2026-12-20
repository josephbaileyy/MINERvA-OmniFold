"""Tests for connect_ki108.sh: every gate refuses before any connect, and a run records the OUT.

The launcher's constant block is rewritten to a temp tree (fake ssh, lock, validity file, OUTROOT, SNAPROOT); the
GO sha is the rewritten copy's own sha256. Run: python3 -I -B -m unittest discover -s . -p test_connect_ki108.py
"""
import datetime
import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LAUNCHER = os.path.join(HERE, "connect_ki108.sh")
REMOTE = os.path.join(HERE, "ki108_remote.sh")
TOKEN = "ACK-COV2D-KI108-20261222T120000Z"

FAKE_SSH = """#!/bin/bash
printf '%s\\n' "$@" > "$FAKE_LOG/argv"
cat > "$FAKE_LOG/stdin"
echo fake-remote-output
exit "${FAKE_RC:-0}"
"""


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Launcher(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="ki108-test.")
        self.d = os.path.join(self.t, "pkg")
        os.mkdir(self.d)
        self.log = os.path.join(self.t, "log")
        os.mkdir(self.log)
        ssh = os.path.join(self.t, "ssh")
        with open(ssh, "w") as f:
            f.write(FAKE_SSH)
        os.chmod(ssh, 0o755)
        self.lock = os.path.join(self.t, "window.lock")
        with open(self.lock, "w") as f:
            f.write("holder=eav139\ntoken=%s\n" % TOKEN)
        self.validity = os.path.join(self.t, "validity.txt")
        self.set_validity(hours=10)
        self.outroot = os.path.join(self.t, "out")
        snaproot = os.path.join(self.t, "snap", "ki108-snap")
        os.mkdir(os.path.dirname(snaproot), 0o700)
        with open(LAUNCHER) as f:
            body = f.read()
        for old, new in (("SSH=/usr/bin/ssh", "SSH=" + ssh),
                         ("LOCK=/home/agent/.cov2d/window.lock", "LOCK=" + self.lock),
                         ("VALIDITY=/home/agent/director-tools/hub/nersc-cert-validity.txt", "VALIDITY=" + self.validity),
                         ("OUTROOT=/home/agent/lr-runs/eav139-ki108", "OUTROOT=" + self.outroot),
                         ("SNAPROOT=/home/agent/.fleet-snap/ki108-snap", "SNAPROOT=" + snaproot)):
            self.assertEqual(body.count(old), 1, old)
            body = body.replace(old, new)
        self.l = os.path.join(self.d, "connect_ki108.sh")
        with open(self.l, "w") as f:
            f.write(body)
        shutil.copy(REMOTE, os.path.join(self.d, "ki108_remote.sh"))
        self.go = sha(self.l)

    def tearDown(self):
        shutil.rmtree(self.t)

    def set_validity(self, hours=None, text=None):
        if text is None:
            end = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=hours)
            text = end.strftime("%Y-%m-%dT%H:%MZ") + " watcher\n"
        with open(self.validity, "w") as f:
            f.write(text)

    def run_l(self, *args, env_extra=None, unset_exempt=True):
        env = {"PATH": "/usr/bin:/bin", "HOME": self.t, "FAKE_LOG": self.log}
        if env_extra:
            env.update(env_extra)
        p = subprocess.run(["/bin/bash", self.l, *args], env=env, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def connected(self):
        return os.path.exists(os.path.join(self.log, "argv"))

    def outs(self):
        return sorted(os.listdir(self.outroot)) if os.path.isdir(self.outroot) else []

    def refused(self, rc_want, needle, *args, **kw):
        rc, out = self.run_l(*args, **kw)
        self.assertEqual(rc, rc_want, out)
        self.assertIn(needle, out)
        self.assertFalse(self.connected(), "ssh ran despite a refusal")
        self.assertEqual(self.outs(), [], "an OUT was made despite a refusal")

    def test_usage(self):
        self.refused(2, "usage", self.go)
        self.refused(2, "usage", self.go, TOKEN, "--dry")
        self.refused(2, "usage", self.go, TOKEN, "--check-only", "x")

    def test_go_sha(self):
        self.refused(2, "not 64 hex", "abc", TOKEN)
        self.refused(2, "not the GO's", "0" * 64, TOKEN)

    def test_exempt_set_even_empty(self):
        self.refused(2, "EAV139_EXEMPT_JOBS is set", self.go, TOKEN, env_extra={"EAV139_EXEMPT_JOBS": ""})
        self.refused(2, "EAV139_EXEMPT_JOBS is set", self.go, TOKEN, env_extra={"EAV139_EXEMPT_JOBS": "1:a"})

    def test_token(self):
        self.refused(2, "not a cov2d ack token", self.go, "ACK-cov2d-x")
        self.refused(3, "no held cov2d window", self.go, "ACK-COV2D-OTHER-1")
        with open(self.lock, "w") as f:
            f.write("token=%s-extra\n" % TOKEN)   # a prefix match is not a whole line
        self.refused(3, "no held cov2d window", self.go, TOKEN)

    def test_lock_link(self):
        real = self.lock + ".real"
        os.rename(self.lock, real)
        os.symlink(real, self.lock)
        self.refused(3, "no held cov2d window", self.go, TOKEN)

    def test_remote_pin(self):
        with open(os.path.join(self.d, "ki108_remote.sh"), "a") as f:
            f.write("rm -rf /pscratch/x\n")
        self.refused(3, "not the pinned", self.go, TOKEN)

    def test_remote_link(self):
        r = os.path.join(self.d, "ki108_remote.sh")
        os.rename(r, r + ".real")
        os.symlink(r + ".real", r)
        self.refused(3, "not a regular file", self.go, TOKEN)

    def test_cert(self):
        self.set_validity(hours=0.25)              # 900 s < WALL + 900
        self.refused(4, "under", self.go, TOKEN)
        self.set_validity(text="")
        self.refused(4, "cannot read the cert end", self.go, TOKEN)
        self.set_validity(text="2026-12-21 02:26 watcher\n")
        self.refused(4, "cannot read the cert end", self.go, TOKEN)
        os.remove(self.validity)
        self.refused(4, "cannot read the cert end", self.go, TOKEN)

    def test_snaproot_not_private(self):
        os.chmod(os.path.join(self.t, "snap"), 0o755)
        self.refused(3, "not a private", self.go, TOKEN)

    def test_check_only(self):
        rc, out = self.run_l(self.go, TOKEN, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only: no connect made", out)
        self.assertFalse(self.connected())
        self.assertEqual(self.outs(), [])

    def test_run_records_and_sends_only_the_snapshot(self):
        rc, out = self.run_l(self.go, TOKEN)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("fake-remote-output", out)       # the output is never shown
        (o,) = self.outs()
        od = os.path.join(self.outroot, o)
        self.assertEqual(sorted(os.listdir(od)), sorted(
            ["launcher-sha256.txt", "remote-commands.txt", "s-rc.txt", "s.err", "s.out", "script-sha256.txt",
             "utc.txt", "window.txt"]))
        with open(os.path.join(od, "s-rc.txt")) as f:
            self.assertEqual(f.read(), "0\n")
        with open(os.path.join(self.log, "stdin"), "rb") as f, open(REMOTE, "rb") as g:
            self.assertEqual(f.read(), g.read())
        with open(os.path.join(self.log, "argv")) as f:
            argv = f.read().splitlines()
        for want in ("-F", "/dev/null", "ControlPath=none", "BatchMode=yes", "saul.nersc.gov",
                     "exec env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 300 nice -n 19 bash -s"):
            self.assertIn(want, argv)
        with open(os.path.join(od, "window.txt")) as f:
            self.assertEqual(f.read(), "token %s\n" % TOKEN)
        self.assertEqual(os.listdir(os.path.join(self.t, "snap", "ki108-snap")), [])   # snapshot removed

    def test_run_passes_ssh_rc(self):
        rc, out = self.run_l(self.go, TOKEN, env_extra={"FAKE_RC": "255"})
        self.assertEqual(rc, 255, out)
        (o,) = self.outs()
        with open(os.path.join(self.outroot, o, "s-rc.txt")) as f:
            self.assertEqual(f.read(), "255\n")


class RemoteScript(unittest.TestCase):
    def test_read_only(self):
        with open(REMOTE) as f:
            body = f.read()
        code = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#"))
        for bad in (">", "rm ", "mv ", "cp ", "sbatch", "/global/cfs", "mkdir", "tee ", "touch "):
            hits = [l for l in code.splitlines() if bad in l and not (bad == ">" and "->" in l)]
            self.assertEqual(hits, [], bad)


if __name__ == "__main__":
    unittest.main()
