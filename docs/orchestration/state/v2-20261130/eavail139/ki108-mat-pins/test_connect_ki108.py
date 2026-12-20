"""Tests for connect_ki108.sh: every gate refuses before any connect, and a run of either phase (meta, read) records the OUT.

The launcher's constant block is rewritten to a temp tree (fake ssh, lock, validity file, OUTROOT, SNAPROOT); the
GO sha is the rewritten copy's own sha256. Run: python3 -I -B -m unittest discover -s . -p test_connect_ki108.py
"""
import datetime
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LAUNCHER = os.path.join(HERE, "connect_ki108.sh")
REMOTE = os.path.join(HERE, "ki108_remote.sh")
META = os.path.join(HERE, "ki108_meta.sh")
SCRIPTS = {"meta": META, "read": REMOTE}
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
        shutil.copy(META, os.path.join(self.d, "ki108_meta.sh"))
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
        self.refused(2, "usage", self.go, TOKEN)
        self.refused(2, "usage", self.go, TOKEN, "read", "--dry")
        self.refused(2, "usage", self.go, TOKEN, "read", "--check-only", "x")
        self.refused(2, "usage", self.go, TOKEN, "--check-only")

    def test_phase(self):
        for bad in ("Meta", "reads", "", "both", "metadata", "meta-", "reader", "read*"):
            self.refused(2, "the phase is meta or read", self.go, TOKEN, bad)

    def test_go_sha(self):
        self.refused(2, "not 64 hex", "abc", TOKEN, "read")
        self.refused(2, "not the GO's", "0" * 64, TOKEN, "read")

    def test_exempt_set_even_empty(self):
        self.refused(2, "EAV139_EXEMPT_JOBS is set", self.go, TOKEN, "read", env_extra={"EAV139_EXEMPT_JOBS": ""})
        self.refused(2, "EAV139_EXEMPT_JOBS is set", self.go, TOKEN, "read", env_extra={"EAV139_EXEMPT_JOBS": "1:a"})

    def test_token(self):
        self.refused(2, "not a cov2d ack token", self.go, "ACK-cov2d-x", "read")
        self.refused(3, "no held cov2d window", self.go, "ACK-COV2D-OTHER-1", "read")
        with open(self.lock, "w") as f:
            f.write("token=%s-extra\n" % TOKEN)   # a prefix match is not a whole line
        self.refused(3, "no held cov2d window", self.go, TOKEN, "read")

    def test_lock_link(self):
        real = self.lock + ".real"
        os.rename(self.lock, real)
        os.symlink(real, self.lock)
        self.refused(3, "no held cov2d window", self.go, TOKEN, "read")

    def test_remote_pin(self):
        for phase, name in (("read", "ki108_remote.sh"), ("meta", "ki108_meta.sh")):
            with self.subTest(phase=phase):
                path = os.path.join(self.d, name)
                with open(path, "rb") as f:
                    orig = f.read()
                with open(path, "a") as f:
                    f.write("rm -rf /pscratch/x\n")
                self.refused(3, "%s is " % name, self.go, TOKEN, phase)
                with open(path, "wb") as f:
                    f.write(orig)

    def test_each_phase_pins_its_own_script(self):
        """meta's pin is not read's: swapping the two files refuses both phases."""
        r, m = os.path.join(self.d, "ki108_remote.sh"), os.path.join(self.d, "ki108_meta.sh")
        os.rename(r, r + ".x")
        os.rename(m, r)
        os.rename(r + ".x", m)
        self.refused(3, "not the pinned", self.go, TOKEN, "read")
        self.refused(3, "not the pinned", self.go, TOKEN, "meta")

    def test_remote_link(self):
        for phase, name in (("read", "ki108_remote.sh"), ("meta", "ki108_meta.sh")):
            with self.subTest(phase=phase):
                r = os.path.join(self.d, name)
                os.rename(r, r + ".real")
                os.symlink(r + ".real", r)
                self.refused(3, "not a regular file", self.go, TOKEN, phase)
                os.remove(r)
                os.rename(r + ".real", r)

    def test_cert(self):
        self.set_validity(hours=0.25)              # 900 s < WALL + 900
        self.refused(4, "under", self.go, TOKEN, "read")
        self.set_validity(text="")
        self.refused(4, "cannot read the cert end", self.go, TOKEN, "read")
        self.set_validity(text="2026-12-21 02:26 watcher\n")
        self.refused(4, "cannot read the cert end", self.go, TOKEN, "read")
        os.remove(self.validity)
        self.refused(4, "cannot read the cert end", self.go, TOKEN, "read")

    def test_snaproot_not_private(self):
        os.chmod(os.path.join(self.t, "snap"), 0o755)
        self.refused(3, "not a private", self.go, TOKEN, "read")

    def test_check_only(self):
        rc, out = self.run_l(self.go, TOKEN, "meta", "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only: no connect made", out)
        self.assertFalse(self.connected())
        self.assertEqual(self.outs(), [])

    def test_run_records_and_sends_only_the_snapshot(self):
        for phase in ("meta", "read"):
            with self.subTest(phase=phase):
                self.one_run(phase)
                shutil.rmtree(self.outroot)
                os.remove(os.path.join(self.log, "argv"))

    def one_run(self, phase):
        rc, out = self.run_l(self.go, TOKEN, phase)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("fake-remote-output", out)       # the output is never shown
        (o,) = self.outs()
        self.assertRegex(o, r"^ki108-%s-[0-9]{8}T[0-9]{6}Z$" % phase)
        od = os.path.join(self.outroot, o)
        self.assertEqual(sorted(os.listdir(od)), sorted(
            ["launcher-sha256.txt", "remote-commands.txt", "s-rc.txt", "s.err", "s.out", "script-sha256.txt",
             "utc.txt", "window.txt"]))
        with open(os.path.join(od, "s-rc.txt")) as f:
            self.assertEqual(f.read(), "0\n")
        with open(os.path.join(self.log, "stdin"), "rb") as f, open(SCRIPTS[phase], "rb") as g:
            self.assertEqual(f.read(), g.read())
        with open(os.path.join(od, "script-sha256.txt")) as f:
            self.assertEqual(f.read(), "%s  %s\n" % (sha(SCRIPTS[phase]), os.path.basename(SCRIPTS[phase])))
        with open(os.path.join(self.log, "argv")) as f:
            argv = f.read().splitlines()
        for want in ("-F", "/dev/null", "ControlPath=none", "BatchMode=yes", "saul.nersc.gov",
                     "exec env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 300 nice -n 19 bash -s"):
            self.assertIn(want, argv)
        with open(os.path.join(od, "window.txt")) as f:
            self.assertEqual(f.read(), "token %s\n" % TOKEN)
        self.assertEqual(os.listdir(os.path.join(self.t, "snap", "ki108-snap")), [])   # snapshot removed

    def test_run_passes_ssh_rc(self):
        rc, out = self.run_l(self.go, TOKEN, "read", env_extra={"FAKE_RC": "255"})
        self.assertEqual(rc, 255, out)
        (o,) = self.outs()
        with open(os.path.join(self.outroot, o, "s-rc.txt")) as f:
            self.assertEqual(f.read(), "255\n")


class RemoteScript(unittest.TestCase):
    def test_read_only(self):
        for path in (REMOTE, META):
            with open(path) as f:
                body = f.read()
            code = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#"))
            for bad in (">", "rm ", "mv ", "cp ", "sbatch", "/global/cfs", "mkdir", "tee ", "touch "):
                hits = [l for l in code.splitlines() if bad in l and not (bad == ">" and "->" in l)]
                self.assertEqual(hits, [], (path, bad))

    def test_meta_reads_no_library_content(self):
        """connect 1 resolves names only: no sha256sum/md5sum/ldd/cat/head on anything; readelf only on the binaries."""
        with open(META) as f:
            code = [l for l in f.read().splitlines() if not l.lstrip().startswith("#")]
        for bad in ("sha256sum", "md5sum", "ldd", "cat", "head", "tail", "od", "strings", "file", "dd", "xxd"):
            self.assertEqual([l for l in code if re.search(r"(^|[\s;|&(`$/])%s(\s|$)" % bad, l)], [], bad)
        # every readelf invocation, wherever it sits on a line (the echoed label "readelf -d -W (" is not one)
        calls = [m.group(0).strip() for m in re.finditer(r"\breadelf\b[^;|\n]*", "\n".join(code))
                 if not m.group(0).startswith(("readelf -d -W (", "readelf rc="))]
        self.assertEqual(calls, ['readelf -d -W -- "$b"'])


if __name__ == "__main__":
    unittest.main()
