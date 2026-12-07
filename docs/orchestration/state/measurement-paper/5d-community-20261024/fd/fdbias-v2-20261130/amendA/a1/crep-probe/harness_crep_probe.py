#!/usr/bin/env python3
"""Harness for connect-crep-probe.sh (A0-N's harness_probe.py, adapted). The package is copied into a temporary directory and run with a fake `ssh` and a
fake `pmset` first on PATH. It never contacts NERSC. The fake ssh records that it ran, then runs the piped program
with the local python3 -I -B -S -, so the real crep-probe-remote.py runs end to end. Every refusal case asserts that ssh
never ran.

Run: python3 -I -B harness_crep_probe.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
PKG = ("connect-crep-probe.sh", "crep-probe-remote.py", "crep_probe.py", "crep-list.tsv", "make_remote_crep.py")
CONFIG_REL = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/flux4-20261126/"
              "production-config.ready.json")


def sha(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Harness(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        t = Path(self.td.name)
        self.pkg, self.bin, self.parent = t / "pkg", t / "bin", t / "parent"
        for d in (self.pkg, self.bin, self.parent):
            d.mkdir()
        for f in PKG:
            shutil.copy2(HERE / f, self.pkg / f)
        self.marker = t / "ssh-ran"
        self.fake_ssh(sleep=0)
        self.fake_pmset(ac=True)
        self.go = sha(self.pkg / "crep-probe-remote.py")

    def fake_ssh(self, sleep):
        (self.bin / "ssh").write_text(f"#!/bin/bash\ntouch '{self.marker}'\nsleep {sleep}\n"
                                      f"exec {sys.executable} -I -B -S -\n")
        (self.bin / "ssh").chmod(0o755)

    def fake_pmset(self, ac):
        line = "Now drawing from 'AC Power'" if ac else "Now drawing from 'Battery Power'"
        (self.bin / "pmset").write_text(f"#!/bin/bash\necho \"{line}\"\n")
        (self.bin / "pmset").chmod(0o755)

    def run_connect(self, go=None, repo=None, extra_env=None, args=None):
        env = dict(os.environ, PATH=f"{self.bin}:/usr/bin:/bin")
        env.update(extra_env or {})
        argv = args if args is not None else [go or self.go, str(self.parent), str(repo or REPO)]
        p = subprocess.run(["/bin/bash", str(self.pkg / "connect-crep-probe.sh"), *argv], capture_output=True,
                           text=True, env=env, timeout=120)
        return p.returncode, p.stdout.strip().splitlines(), p.stderr

    def outdir(self):
        d = [x for x in self.parent.iterdir() if x.name.startswith("out-crep.")]
        self.assertEqual(len(d), 1)
        return d[0]

    def test_success(self):
        rc, lines, err = self.run_connect()
        self.assertEqual(rc, 0, lines)
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"^PROBE-EXIT rc=0 wall=ok out-bytes=[1-9][0-9]* err-bytes=0 out=\S+$")
        self.assertEqual(err, "")
        o = self.outdir()
        rec = json.loads((o / "probe.json").read_text())
        self.assertEqual((rec["mode"], rec["part_a"]["rows"], rec["part_b"]["rows"]), ("probe", 534, 9))
        self.assertEqual(rec["guard_trips"], 0)
        self.assertEqual(rec["list_sha256"], sha(HERE / "crep-list.tsv"))
        self.assertEqual(sorted(rec["part_b"]["per_path"][0]), ["path", "present"])     # absent locally
        self.assertEqual(json.loads((o / "check.json").read_text())["part_a_hits"], 0)
        sums = (o / "SHA256SUMS").read_text().split()
        self.assertEqual(sums[1::2], ["remote-command.txt", "check.json", "probe.json", "probe.err", "ssh-rc.txt",
                                      "connect.log"])
        self.assertEqual(sha(o / "remote-command.txt"), self.go)
        self.assertTrue(self.marker.exists())

    def assert_refused(self, rc, lines, err, code):
        self.assertEqual(err, "")
        self.assertEqual(rc, 3, lines)
        self.assertEqual(lines, [f"PROBE-REFUSED {code}"])
        self.assertFalse(self.marker.exists(), "ssh ran on a refusal")

    def test_usage(self):
        self.assert_refused(*self.run_connect(args=["x"]), "USAGE")
        self.assert_refused(*self.run_connect(go="nothex"), "USAGE")

    def test_go_mismatch(self):
        self.assert_refused(*self.run_connect(go="0" * 64), "GO-MISMATCH")

    def test_bound_mismatch(self):
        p = self.pkg / "crep-probe-remote.py"
        p.write_text(p.read_text() + "\n# changed\n")
        self.assert_refused(*self.run_connect(go=sha(p)), "BOUND-MISMATCH")

    def test_source_mismatch(self):
        r = self.pkg / "crep-list.tsv"
        r.write_bytes(r.read_bytes() + b"\n")
        self.assert_refused(*self.run_connect(), "SOURCE-MISMATCH")

    def test_check_failed(self):
        fake = Path(self.td.name) / "repo"
        cfg = fake / CONFIG_REL
        cfg.parent.mkdir(parents=True)
        prot = [f"/x/p{i}" for i in range(35)] + ["/pscratch/sd/j/josephrb/ll5d-unfolds-r2"]
        cfg.write_text(json.dumps({"cov2d_protected_paths": prot}))
        self.assert_refused(*self.run_connect(repo=fake), "CHECK-FAILED")

    def test_no_ac(self):
        self.fake_pmset(ac=False)
        self.assert_refused(*self.run_connect(), "NO-AC")

    def test_wall_expiry(self):
        self.fake_ssh(sleep=30)
        rc, lines, err = self.run_connect(extra_env={"PROBE_CONNECT_WALL": "2"})
        self.assertEqual(rc, 1)
        self.assertRegex(lines[0], r"^PROBE-EXIT rc=\d+ wall=expired ")
        self.assertIn("wall-kill term", (self.outdir() / "connect.log").read_text())

    def test_remote_interpreter_is_root_6_28(self):
        """sys.addaudithook needs Python >= 3.8: the remote side must run root_6_28's python3, never /usr/bin/python3"""
        text = (self.pkg / "connect-crep-probe.sh").read_text()
        runas = [l for l in text.splitlines() if l.startswith("RUNAS=")]
        self.assertEqual(len(runas), 1)
        self.assertIn("/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -S -", runas[0])
        self.assertNotIn("/usr/bin/python3", runas[0])

    def test_wall_cannot_lengthen(self):
        self.assert_refused(*self.run_connect(extra_env={"PROBE_CONNECT_WALL": "999"}), "USAGE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
