"""Offline tests of b3-run11-execs.sh (RULINGS-A2.md, round 16, B3 run 11: the director's (i) of 2026-12-03).

As test_b3_run11_trace.py: the heredoc's program run locally on fixture traces, its digest block replaced whole by
FLUXU's directory digest, the trace path pointed at the fixture, O_NOATIME looked up with getattr. The digest block
and the scrub must be b3-run11-reads.sh's byte for byte, and the path the producers'. Mutant: argv[1] printed whether
or not it starts with "-".

Run: python3 -B -m unittest -v test_b3_run11_execs   (from this directory)
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_b3_run11_reads as R
import test_b3_run11_trace as T

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "b3-run11-execs.sh"
ARGV1 = '                e["argv1"] = a1 if a1.startswith("-") else "<arg>"\n'
LDD = """10 execve("/env/bin/python3", ["python3", "-B", "/d/gen5d_v3.py", "make-flux"], 0x1 /* 9 vars */) = 0
10 openat(AT_FDCWD, "/env/lib/libpython3.11.so", O_RDONLY|O_CLOEXEC) = 3
20 execve("/bin/sh", ["sh", "-c", "/usr/bin/ldd /env/lib/libqqq.so"], 0x2 /* 9 vars */) = 0
21 execve("/usr/bin/ldd", ["ldd", "/env/lib/libqqq.so"], 0x2 /* 9 vars */) = 0
22 execve("/lib/ld-linux.so.2", ["ld-linux.so.2", "--verify", "/env/lib/libqqq.so"], 0x2 /* 9 vars */ <unfinished ...>
10 stat("/usr", {{st_mode=S_IFDIR|0755, ...}}) = 0
22 <... execve resumed>) = 0
22 +++ exited with 1 +++
23 execve("/lib64/ld-linux-x86-64.so.2", ["ld-linux-x86-64.so.2", "--verify", "/env/lib/libqqq.so"], 0x2) = 0
23 +++ exited with 0 +++
24 execve("{fluxu}", ["x{fluxu}", "{fluxu}"], 0x2 /* 1 vars */) = -1 ENOENT (No such file or directory)
24 +++ exited with 1 +++
21 +++ exited with 0 +++
20 +++ exited with 0 +++
11 +++ exited with 0 +++
12 +++ exited with 0 +++
10 +++ exited with 0 +++
"""


def remote(text=None):
    text = SCRIPT.read_text() if text is None else text
    return T.remote(text)


class Execs(unittest.TestCase):
    program = None

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="b3r11x-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "remote.py").write_text(self.program or remote())

    def record(self, text):
        f = self.tmp / "makeflux.trace"
        f.write_text(text)
        env = {"TESTP": str(f), "REPLAY": "replay-20261203T152028Z", "PATH": "/usr/bin:/bin"}
        p = subprocess.run([sys.executable, "-I", "-S", "-B", str(self.tmp / "remote.py")], capture_output=True,
                           text=True, env=env)
        out = p.stdout + p.stderr
        self.assertEqual(p.returncode, 0, out)
        return json.loads(out.split("-- begin\n", 1)[1].split("-- end", 1)[0]), out

    def test_the_ldd_chain_by_pid(self):
        rec, out = self.record(LDD.format(fluxu=R.FLUXU))
        by = {p["pid"]: p for p in rec["pids"]}
        self.assertEqual(sorted(by), [10, 20, 21, 22, 23, 24])
        self.assertEqual(by[10]["execve"], [{"argv0": "python3", "argv1": "-B", "path": "/env/bin/python3", "ret": 0}])
        self.assertEqual(by[20]["execve"], [{"argv0": "sh", "argv1": "-c", "path": "/bin/sh", "ret": 0}])
        self.assertEqual(by[21]["execve"], [{"argv0": "ldd", "argv1": "<arg>", "path": "/usr/bin/ldd", "ret": 0}])
        self.assertEqual(by[22], {"pid": 22, "exit": ["+++ exited with 1 +++"], "execve": [
            {"argv0": "ld-linux.so.2", "argv1": "--verify", "path": "/lib/ld-linux.so.2", "ret": 0}]})
        self.assertEqual(by[23]["execve"][0]["argv1"], "--verify")
        self.assertEqual(by[23]["exit"], ["+++ exited with 0 +++"])
        self.assertEqual(rec["pids_without_execve_by_exit"], {"+++ exited with 0 +++": 2})
        for hidden in ("libqqq", "gen5d_v3", "make-flux", "libpython", "/usr/bin/ldd /env"):   # later arguments, calls
            self.assertNotIn(hidden, out)
        e = by[24]["execve"][0]                                      # a protected program: tokens only
        self.assertEqual((e["path"], e["argv1"], e["ret"]), ("<protected>", "<arg>", -1))
        self.assertIn(e["argv0"], ("<protected>", "<relative>", "<banned>"))
        R.Filter.assertNoFluxu(self, out)

    def test_a_dash_argument_is_scrubbed_too(self):
        rec, out = self.record(f'5 execve("/usr/bin/x", ["x", "--in={R.FLUXU}"], 0x1) = 0\n5 +++ exited with 0 +++\n')
        self.assertIn(rec["pids"][0]["execve"][0]["argv1"], ("--in=<protected>", "<relative>", "<protected>"))
        R.Filter.assertNoFluxu(self, out)

    def test_the_block_scrub_and_path(self):
        a, b = R.SCRIPT.read_text(), SCRIPT.read_text()
        self.assertEqual(T.BLOCK.findall(a), T.BLOCK.findall(b))
        s = a[a.index("BANNED = re.compile("):a.index('print("host", socket.gethostname())')]
        self.assertEqual(b.count(s), 1)
        self.assertEqual(b.count(T.producer_path() + "\n"), 1)


class WithoutTheArgv1Rule(unittest.TestCase):
    def test_the_chain_test_kills_it(self):
        text = SCRIPT.read_text()
        self.assertEqual(text.count(ARGV1), 1)
        mutant = remote(text.replace(ARGV1, '                e["argv1"] = a1\n'))

        class M(Execs):
            program = mutant
        res = unittest.TextTestRunner(stream=open("/dev/null", "w"), verbosity=0).run(
            unittest.defaultTestLoader.loadTestsFromName("test_the_ldd_chain_by_pid", M))
        self.assertFalse(res.wasSuccessful())


if __name__ == "__main__":
    unittest.main()
