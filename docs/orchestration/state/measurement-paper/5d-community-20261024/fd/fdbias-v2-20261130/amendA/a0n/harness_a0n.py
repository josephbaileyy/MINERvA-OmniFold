#!/usr/bin/env python3
"""Harness for connect-a0n.sh (A0-N part 1). The package is copied into a temporary directory and run with a fake `ssh` and a
fake `pmset` first on PATH. It never contacts NERSC. The fake ssh records that it ran, then runs the piped program
with the local python3 -I -B -S -, so the real a0n-remote.py runs end to end (every product is ABSENT locally, so every truth FAILs). Every refusal case asserts that ssh
never ran.

Run: python3 -I harness_a0n.py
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
PKG = ("connect-a0n.sh", "a0n-remote.py", "a0n_truth.py", "stat_probe.py", "readset.tsv", "make_remote_a0n.py",
       "fine_map_int32le.bin", "fine_volume_f64le.bin")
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
        self.go = sha(self.pkg / "a0n-remote.py")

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
        p = subprocess.run(["/bin/bash", str(self.pkg / "connect-a0n.sh"), *argv], capture_output=True,
                           text=True, env=env, timeout=120)
        return p.returncode, p.stdout.strip().splitlines(), p.stderr

    def outdir(self):
        d = [x for x in self.parent.iterdir() if x.name.startswith("out-a0n.")]
        self.assertEqual(len(d), 1)
        return d[0]

    def test_success(self):
        rc, lines, err = self.run_connect()
        self.assertEqual(rc, 0, lines)
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"^A0N-EXIT rc=0 wall=ok out-bytes=[1-9][0-9]* err-bytes=0 out=\S+$")
        self.assertEqual(err, "")
        o = self.outdir()
        recs = [json.loads(x) for x in (o / "a0n.jsonl").read_text().splitlines()]
        self.assertEqual(len(recs), 12)                    # 11 truths, then the summary
        self.assertEqual(sorted(r["truth"] for r in recs[:11]),
                         sorted(["nominal", "W1", "W2", "W3", "stage0c_gibuu", "closure_nuwro", "A7_mnvtune",
                                 "A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu"]))
        self.assertTrue(all(r["verdict"] == "FAIL" and r["first_failure"]["why"] == "ABSENT" for r in recs[:11]))
        self.assertEqual(recs[11]["digests"]["readset.tsv"], sha(HERE / "readset.tsv"))
        for r in recs[:11]:                                # no arrays: every value is a scalar
            self.assertFalse(any(isinstance(v, (list, dict)) for v in r["first_failure"].values()))
            self.assertFalse(any(isinstance(v, list) for v in r.values()))
        self.assertEqual(json.loads((o / "check.json").read_text())["hits"], 0)
        sums = (o / "SHA256SUMS").read_text().split()
        self.assertEqual(sums[1::2], ["remote-command.txt", "check.json", "a0n.jsonl", "a0n.err", "ssh-rc.txt",
                                      "connect.log"])
        self.assertEqual(sha(o / "remote-command.txt"), self.go)
        self.assertTrue(self.marker.exists())

    def assert_refused(self, rc, lines, err, code):
        self.assertEqual(err, "")
        self.assertEqual(rc, 3, lines)
        self.assertEqual(lines, [f"A0N-REFUSED {code}"])
        self.assertFalse(self.marker.exists(), "ssh ran on a refusal")

    def test_usage(self):
        self.assert_refused(*self.run_connect(args=["x"]), "USAGE")
        self.assert_refused(*self.run_connect(go="nothex"), "USAGE")

    def test_go_mismatch(self):
        self.assert_refused(*self.run_connect(go="0" * 64), "GO-MISMATCH")

    def test_bound_mismatch(self):
        p = self.pkg / "a0n-remote.py"
        p.write_text(p.read_text() + "\n# changed\n")
        self.assert_refused(*self.run_connect(go=sha(p)), "BOUND-MISMATCH")

    def test_source_mismatch(self):
        for f in ("readset.tsv", "a0n_truth.py", "fine_map_int32le.bin", "fine_volume_f64le.bin"):
            with self.subTest(f=f):
                p = self.pkg / f
                keep = p.read_bytes()
                p.write_bytes(keep + b"\n")
                try:
                    self.assert_refused(*self.run_connect(), "SOURCE-MISMATCH")
                finally:
                    p.write_bytes(keep)

    def test_check_failed(self):
        fake = Path(self.td.name) / "repo"
        cfg = fake / CONFIG_REL
        cfg.parent.mkdir(parents=True)
        prot = [f"/x/p{i}" for i in range(35)] + ["/pscratch/sd/j/josephrb/fd-prr-20261108/stage"]
        cfg.write_text(json.dumps({"cov2d_protected_paths": prot}))
        (fake / "nd-unfolding").mkdir()
        shutil.copy2(REPO / "nd-unfolding" / "s1_assemble.py", fake / "nd-unfolding" / "s1_assemble.py")
        self.assert_refused(*self.run_connect(repo=fake), "CHECK-FAILED")

    def test_no_ac(self):
        self.fake_pmset(ac=False)
        self.assert_refused(*self.run_connect(), "NO-AC")

    def test_wall_expiry(self):
        self.fake_ssh(sleep=30)
        rc, lines, err = self.run_connect(extra_env={"A0N_CONNECT_WALL": "2"})
        self.assertEqual(rc, 1)
        self.assertRegex(lines[0], r"^A0N-EXIT rc=\d+ wall=expired ")
        self.assertIn("wall-kill term", (self.outdir() / "connect.log").read_text())

    def test_wall_cannot_lengthen(self):
        self.assert_refused(*self.run_connect(extra_env={"A0N_CONNECT_WALL": "999"}), "USAGE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
