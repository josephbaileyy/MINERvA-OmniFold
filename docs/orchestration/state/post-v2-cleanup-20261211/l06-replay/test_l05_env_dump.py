"""Tests for l05_env_dump.sh: values only for the allowlist, names for everything else, nothing secret printed.

Run: L06_BASH=<bash >= 4> L06_TOOLPATH=<GNU tools first> python3 -I -B test_l05_env_dump.py
"""
import os
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DUMP = os.path.join(HERE, "l05_env_dump.sh")
ALLOW = {"PYTHONPATH", "BASH_ENV", "ENV", "PATH", "LD_LIBRARY_PATH", "LANG"}
SECRET = "s3cr3t-T0KEN-value"


def run(env):
    bash = os.environ.get("L06_BASH", "bash")
    with open(DUMP) as f:
        p = subprocess.run([bash, "-s"], stdin=f, capture_output=True, text=True, env=env, timeout=120)
    return p.returncode, p.stdout, p.stderr


class Dump(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = {"PATH": os.environ.get("L06_TOOLPATH", "/usr/bin:/bin"), "HOME": "/nonexistent",
                   "PYTHONPATH": "/opt/nersc/pymon", "LANG": "C.UTF-8",
                   "GITHUB_TOKEN": SECRET, "SSH_AUTH_SOCK": "/tmp/ssh-" + SECRET, "IRIS_KEY": SECRET,
                   "WEIRD": "a b\nL05ENV val PATH=/fake", "LD_PRELOAD": "/lib/" + SECRET}
        cls.rc, cls.out, cls.err = run(cls.env)

    def test_runs_and_every_line_is_prefixed(self):
        self.assertEqual(self.rc, 0, self.err)
        lines = self.out.splitlines()
        self.assertTrue(lines)
        self.assertTrue(all(l.startswith("L05ENV ") for l in lines), lines)

    def test_no_value_outside_the_allowlist_is_printed(self):
        self.assertNotIn(SECRET, self.out + self.err)
        self.assertNotIn("/fake", self.out)            # a value cannot forge a line either

    def test_names_of_all_exported_variables(self):
        names = [l for l in self.out.splitlines() if l.startswith("L05ENV names ")]
        self.assertEqual(len(names), 1)
        got = set(names[0].split()[2:])
        for n in ("GITHUB_TOKEN", "SSH_AUTH_SOCK", "IRIS_KEY", "WEIRD", "LD_PRELOAD", "PYTHONPATH"):
            self.assertIn(n, got)

    def test_allowlisted_values_and_unset_markers(self):
        vals = [l.split(" ", 2)[2] for l in self.out.splitlines() if l.startswith("L05ENV val ")]
        self.assertIn("PYTHONPATH=/opt/nersc/pymon", vals)
        self.assertEqual({v.split("=", 1)[0] for v in vals} - ALLOW, set())
        self.assertIn("L05ENV unset BASH_ENV", self.out)

    def test_umask_and_tool_lines(self):
        self.assertRegex(self.out, r"L05ENV umask=0[0-7]{3}\n")
        for t in ("bash", "awk", "git", "python3", "conda"):
            self.assertRegex(self.out, r"L05ENV tool %s=" % t)


if __name__ == "__main__":
    unittest.main()
