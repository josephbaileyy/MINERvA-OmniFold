#!/usr/bin/env python3
"""Order 3's and 2k's retired scripts refuse before they do anything (the director, STOP-FILE-1223, 2026-12-23).

    python3 -I -B test_retired.py

Each script runs with every call form it ever had, with valid-looking GO and token variables, in an empty folder, with
stubs for every program that could reach NERSC or delete something first on PATH. It must exit 2 with only the refusal,
call no stub and write nothing."""
import contextlib
import importlib.util
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
E = HERE.parent
LINE = 'echo "REFUSED: retired 2026-12-23, its work is done and nobody starts it again (the director, STOP-FILE-1223)"; exit 2\n'
SCRIPTS = ["binding-order3/eav139_order3_connect.sh", "binding-order3/eav139_order3_stage_connect.sh",
           "binding-2k/eav139_2k_prep_connect.sh", "binding-2k/cleanup-root/k2-root-cleanup.sh",
           "binding-order3/cleanup-r7/o3r7-cleanup.sh", "binding-order3/cleanup-r7/o3r7-cleanup-1b.sh",
           "binding-order3/cleanup-r7/o3r7-cleanup-2.sh"]
M = "0" * 40
CALLS = [[], ["plan"], ["dry", "OUT"], ["run", "OUT"], ["submit", "OUT", M], ["submit", "OUT", M, "--check-only"],
         ["stage", "OUT", M], ["fetch", "1", "OUT", M]]
STUBS = ["ssh", "scp", "sftp", "rsync", "rm", "mv", "mkdir", "git", "python3"]


def load(path):
    s = importlib.util.spec_from_file_location(path.stem, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


class Retired(unittest.TestCase):
    def test_line_2_is_the_refusal(self):
        for rel in SCRIPTS:
            with self.subTest(rel=rel):
                text = (E / rel).read_text()
                self.assertTrue(text.startswith("#!/bin/bash\n" + LINE))
                self.assertEqual(text.count(LINE), 1)

    def test_every_call_refuses_and_does_nothing(self):
        for rel in SCRIPTS:
            for args in CALLS:
                with self.subTest(rel=rel, args=args), tempfile.TemporaryDirectory(prefix="retired-") as td:
                    t = Path(td)
                    (t / "bin").mkdir()
                    (t / "cwd").mkdir()
                    for n in STUBS:
                        (t / "bin" / n).write_text("#!/bin/bash\necho %s >> %s\n" % (n, t / "called"))
                        (t / "bin" / n).chmod(0o755)
                    env = {"PATH": "%s:/usr/bin:/bin" % (t / "bin"), "HOME": str(t / "cwd"),
                           "CLEANUP_GO": "DIR-GO-TEST-20261223", "EAV139_GO": "DIR-GO-TEST-20261223",
                           "EAV139_COV2D_ACK": "ACK-COV2D-TEST-20261223T000000Z"}
                    p = subprocess.run(["/bin/bash", str(E / rel), *[str(t / "cwd/OUT") if a == "OUT" else a for a in args]],
                                       cwd=t / "cwd", env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(p.returncode, 2)
                    self.assertEqual(p.stdout + p.stderr, LINE.split('"')[1] + "\n")
                    self.assertFalse((t / "called").exists())
                    self.assertEqual(os.listdir(t / "cwd"), [])

    def test_the_generators_write_it(self):
        o3 = load(HERE / "make_connect_order3.py")
        self.assertEqual(o3.RETIRED, LINE)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(o3.main(["--check"]), 0)
        k2 = load(E / "binding-2k/make_connect_2k.py")
        self.assertEqual(k2.RETIRED, LINE)
        parent = (HERE / "eav139_order3_connect.sh").read_bytes()
        self.assertEqual(k2.sha256(k2.unretired(parent)), k2.PARENT_SHA256)
        with self.assertRaises(k2.Stop):
            k2.unretired(parent.replace(LINE.encode(), b""))


if __name__ == "__main__":
    unittest.main()
