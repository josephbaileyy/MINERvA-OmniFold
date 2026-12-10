"""Tests of connect_imd.sh on a private copy: a stub ssh (records argv and the sha256 of its stdin), a stub pmset, a
temporary window lock and a real OpenSSH certificate made here with ssh-keygen (valid 2 h, or 10 min for the cert
gate). Only the environment-bound constants block of the copy is rewritten; a test holds the rest byte-identical.

Run: python3 -I -B test_connect_imd.py -v
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "connect_imd.sh"
BLOCK = re.compile(r"(# --- environment-bound constants \(the test rewrites only this block\)\n)(.*?)(# --- end of the block\n)",
                   re.S)
TOKEN = "ACK-COV2D-IMDQUERY-20261210T120000Z"
STUB_SSH = """#!/bin/bash
printf '%s\\n' "$@" > "{d}/ssh-argv.txt"
stat -L -f %i /dev/stdin > "{d}/ssh-stdin.ino"
shasum -a 256 | cut -d' ' -f1 > "{d}/ssh-stdin.sha"
echo '{{"stub":1}}'
echo "IMD-DONE q3=1327 W=1474" >&2
exit "${{STUB_RC:-0}}"
"""
STUB_PMSET = """#!/bin/bash
echo "${STUB_BATT:-Now drawing from 'AC Power'}"
echo " -InternalBattery-0 (id=1)	80%; charged; 0:00 remaining present: true"
"""


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Connect(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="imdc", dir=os.environ.get("TMPDIR")))
        self.d = self.t / "pkg"
        self.d.mkdir()
        shutil.copy(HERE / "imd_remote.py", self.d / "imd_remote.py")
        (self.t / "ssh").write_text(STUB_SSH.format(d=self.t)); (self.t / "ssh").chmod(0o755)
        (self.t / "pmset").write_text(STUB_PMSET); (self.t / "pmset").chmod(0o755)
        self.lock = self.t / "window.lock"
        self.lock.write_text(f"holder=cov2d\ntoken={TOKEN}\n")
        self.cert = self.make_cert("+2h")
        consts = (f"SSH={self.t}/ssh\nPMSET={self.t}/pmset\nLOCK={self.lock}\nCERT={self.cert}\nKEY={self.t}/key\n"
                  f"NUSER=josephrb\nOUTROOT={self.t}/outroot\nCAFF=\nPERL=/usr/bin/perl\nSNAPROOT={self.t}/snap\n"
                  f"HOST_L=saul.nersc.gov\n")
        text = SRC.read_text()
        self.assertEqual(len(BLOCK.findall(text)), 1)
        self.copy = self.d / "connect_imd.sh"
        self.copy.write_text(BLOCK.sub(lambda m: m.group(1) + consts + m.group(3), text))
        self.copy.chmod(0o755)

    def tearDown(self):
        shutil.rmtree(self.t)

    def make_cert(self, validity):
        ca, key = self.t / f"ca{validity}", self.t / f"key{validity}"
        for k in (ca, key):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(k)], check=True)
        subprocess.run(["ssh-keygen", "-q", "-s", str(ca), "-I", "test", "-n", "josephrb", "-V", validity,
                        str(key) + ".pub"], check=True, capture_output=True)
        return Path(str(key) + "-cert.pub")

    def run_c(self, *args, env=None):
        e = dict(os.environ, **(env or {}))
        r = subprocess.run(["/bin/bash", str(self.copy), *args], capture_output=True, text=True, env=e)
        return r.returncode, r.stdout + r.stderr

    def go(self):
        return sha(self.copy)

    def test_rest_of_file_is_unchanged(self):
        a, b = BLOCK.sub("", SRC.read_text()), BLOCK.sub("", self.copy.read_text())
        self.assertEqual(a, b)

    def test_happy_path(self):
        rc, out = self.run_c(self.go(), TOKEN)
        self.assertEqual(rc, 0, out)
        self.assertIn("step s ssh_rc=0", out)
        o = sorted((self.t / "outroot").iterdir())
        self.assertEqual(len(o), 1)
        o = o[0]
        self.assertEqual(sorted(p.name for p in o.iterdir()),
                         ["launcher-sha256.txt", "remote-commands.txt", "s-rc.txt", "s.err", "s.out",
                          "script-sha256.txt", "utc.txt", "window.txt"])
        rsha = sha(HERE / "imd_remote.py")
        self.assertEqual((self.t / "ssh-stdin.sha").read_text().strip(), rsha)
        self.assertEqual((o / "script-sha256.txt").read_text().split()[0], rsha)
        ino = int((self.t / "ssh-stdin.ino").read_text())
        snaps = [q for q in (self.t / "snap").rglob("imd_remote.py")]
        self.assertEqual([q.stat().st_ino for q in snaps], [ino])     # stdin is the snapshot, not the reader
        self.assertNotEqual(ino, (self.d / "imd_remote.py").stat().st_ino)
        self.assertEqual((o / "s-rc.txt").read_text().strip(), "0")
        self.assertEqual((o / "window.txt").read_text().strip(), f"token {TOKEN}")
        argv = (self.t / "ssh-argv.txt").read_text().splitlines()
        self.assertEqual(argv[-2], "saul.nersc.gov")
        self.assertEqual(argv[-1], "env -i PATH=/usr/bin:/bin HOME=/global/homes/j/josephrb OMP_NUM_THREADS=1 "
                         "OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 19 ionice -c 3 "
                         "/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python -I -B -")
        for flag in ("-F", "/dev/null", "ControlPath=none", "BatchMode=yes", "ForwardAgent=no", "IdentitiesOnly=yes"):
            self.assertIn(flag, argv)
        self.assertEqual((o / "remote-commands.txt").read_text().strip(), "s saul.nersc.gov " + argv[-1])
        self.assertNotIn("IMD-DONE", out)             # the output is not shown before the OUT is committed

    def test_remote_rc_propagates(self):
        rc, out = self.run_c(self.go(), TOKEN, env={"STUB_RC": "3"})
        self.assertEqual(rc, 3, out)

    def test_check_only_makes_no_connect(self):
        rc, out = self.run_c(self.go(), TOKEN, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only: no connect made", out)
        self.assertFalse((self.t / "ssh-argv.txt").exists())
        self.assertFalse((self.t / "outroot").exists())

    def refused(self, want, args, text, env=None):
        rc, out = self.run_c(*args, env=env)
        self.assertEqual(rc, want, out)
        self.assertIn(text, out)
        self.assertFalse((self.t / "ssh-argv.txt").exists())

    def test_usage(self):
        self.refused(2, [self.go()], "usage")
        self.refused(2, [self.go(), TOKEN, "--now"], "usage")
        self.refused(2, [self.go(), TOKEN, "--check-only", "x"], "usage")

    def test_wrong_go_sha(self):
        self.refused(2, ["0" * 64, TOKEN], "not the GO's")

    def test_bad_token(self):
        self.refused(2, [self.go(), "ACK-cov2d-x"], "not a cov2d ack token")

    def test_no_window(self):
        self.lock.unlink()
        self.refused(3, [self.go(), TOKEN], "no held cov2d window")

    def test_window_other_token(self):
        self.lock.write_text("token=ACK-COV2D-OTHER-1\n")
        self.refused(3, [self.go(), TOKEN], "no held cov2d window")

    def test_low_battery(self):
        self.refused(3, [self.go(), TOKEN], "on battery",
                     env={"STUB_BATT": "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t10%; discharging;"})

    def test_reader_changed(self):
        with open(self.d / "imd_remote.py", "a") as f:
            f.write("\n# x\n")
        self.refused(3, [self.go(), TOKEN], "not the pinned")

    def test_short_cert(self):
        text = self.copy.read_text().replace(f"CERT={self.cert}", f"CERT={self.make_cert('+10m')}")
        self.copy.write_text(text)
        self.refused(4, [self.go(), TOKEN], "the NERSC cert has")

    def test_unreadable_cert(self):
        text = self.copy.read_text().replace(f"CERT={self.cert}", f"CERT={self.t}/nocert.pub")
        self.copy.write_text(text)
        self.refused(4, [self.go(), TOKEN], "the NERSC cert has -1 s left")


if __name__ == "__main__":
    unittest.main()
