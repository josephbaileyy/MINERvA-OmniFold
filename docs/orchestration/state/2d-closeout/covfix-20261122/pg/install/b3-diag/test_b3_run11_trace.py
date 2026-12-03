"""Offline tests of b3-run11-trace.sh (RULINGS-A2.md, round 16, B3 run 11: the director's (c) of 2026-12-03).

The remote program is taken from the script's heredoc and run locally on fixture traces, as test_b3_run11_reads.py
does: its digest block replaced whole by FLUXU's directory digest (a path committed code names), the trace path
pointed at the fixture, O_NOATIME looked up with getattr. The digest block and the scrub must be b3-run11-reads.sh's,
byte for byte. The path test derives the trace's path from the producers' code. Mutants: the pid filter dropped (other
pids' records printed), and the path without /run or /traces.

Run: python3 -B -m unittest -v test_b3_run11_trace   (from this directory)
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_b3_run11_reads as R

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "b3-run11-trace.sh"
GENIE = R.REPO / "3d-unfolding/genie"
FILTER = "        if pid != PID:\n            continue\n"
PID_LINE = 'P = "/pscratch/sd/j/josephrb/covfix-pg/" + REPLAY + "/run/traces/makeflux.trace"'
BLOCK = re.compile(r'(PROTECTED_SHA256 = frozenset\("""\n)(.*?)(\n""".split\(\)\))', re.S)
TRACE = """1245290 execve("/env/bin/python3", ["python3", "-B", "/d/gen5d_v3.py"], 0x1 /* 9 vars */) = 0
1245298 execve("/usr/bin/uname", ["uname", "-p"], 0x2 /* 9 vars */ <unfinished ...>
1245290 openat(AT_FDCWD, "/env/lib/x.so", O_RDONLY|O_CLOEXEC) = 3
1245298 <... execve resumed>) = 0
1245298 openat(AT_FDCWD, "{fluxu}", O_RDONLY) = -1 ENOENT (No such file or directory)
1245298 +++ exited with 1 +++
1245290 +++ exited with 0 +++
"""


def remote(text=None):
    text = SCRIPT.read_text() if text is None else text
    body = text.split("<<'REMOTE'\n", 1)[1].rsplit("\nREMOTE\n", 1)[0] + "\n"
    digest = hashlib.sha256(R.FLUXU_DIR.encode()).hexdigest()
    assert len(BLOCK.findall(body)) == 1
    body = BLOCK.sub(lambda m: m.group(1) + digest + m.group(3), body)
    for a, b in ((PID_LINE, 'P = os.environ["TESTP"]'), ("os.O_NOATIME", 'getattr(os, "O_NOATIME", 0)')):
        assert body.count(a) == 1, a
        body = body.replace(a, b)
    return body


def producer_path():
    """The trace's path as the producers write it: the runner's replay dir and --workdir subdirectory (R), the flux
    mode's PG_TRACE_DIR="$R/traces" in pg_replay.sh, pg_trace's -o "$PG_TRACE_DIR/$1.trace" and the flux mode's
    `pg_trace makeflux` in run_gevgen_v3.sh. Each piece must occur once."""
    run = R.RUNNER.read_text()
    drv = (GENIE / "pg_replay.sh").read_text()
    rg = (GENIE / "run_gevgen_v3.sh").read_text()
    parent = re.findall(r'^REPLAY_PARENT = "([^"]+)"$', run, re.M)
    sub = re.findall(r'"--workdir", os\.path\.join\(w, "([^"]+)"\)', run)
    tdir = re.findall(r'^  PG_TRACE_DIR="\$R/([a-z]+)" bash "\$HERE/run_gevgen_v3\.sh" flux ', drv, re.M)
    out = re.findall(r'-o "\$PG_TRACE_DIR/\$1\.trace"\)', rg)
    mode = rg[rg.index("  flux)   #"):rg.index('  *) echo "unknown mode')]
    name = re.findall(r"^    pg_trace ([a-z]+)$", mode, re.M)
    for label, hits in (("REPLAY_PARENT", parent), ("--workdir", sub), ("PG_TRACE_DIR", tdir), ("-o", out),
                        ("pg_trace", name)):
        assert len(hits) == 1, (label, hits)
    return f'P = "{parent[0]}/" + REPLAY + "/{sub[0]}/{tdir[0]}/{name[0]}.trace"'


class Trace(unittest.TestCase):
    program = None

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="b3r11t-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "remote.py").write_text(self.program or remote())

    def run_on(self, text):
        f = self.tmp / "makeflux.trace"
        f.write_text(text)
        env = {"TESTP": str(f), "REPLAY": "replay-20261203T152028Z", "PATH": "/usr/bin:/bin"}
        p = subprocess.run([sys.executable, "-I", "-S", "-B", str(self.tmp / "remote.py")], capture_output=True,
                           text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def record(self, text):
        rc, out = self.run_on(text)
        self.assertEqual(rc, 0, out)
        return json.loads(out.split("-- begin\n", 1)[1].split("-- end", 1)[0]), out

    def test_only_that_pid_and_only_those_fields(self):
        rec, out = self.record(TRACE.format(fluxu=R.FLUXU))
        self.assertEqual(rec["execve"], [{"argv0": "uname", "path": "/usr/bin/uname", "ret": 0}])
        self.assertEqual(rec["exit"], ["+++ exited with 1 +++"])
        self.assertEqual((rec["pid"], rec["n_records"]), (1245298, 4))
        self.assertIn("not in the trace", rec["ppid"])
        for other in ("/env/bin/python3", "gen5d_v3", "x.so", "-p", "ENOENT"):   # another pid's, an argument, a call
            self.assertNotIn(other, out)
        R.Filter.assertNoFluxu(self, out)
        self.assertIn("lines 7 sha256 " + hashlib.sha256(TRACE.format(fluxu=R.FLUXU).encode()).hexdigest(), out)

    def test_a_protected_program_is_redacted(self):
        t = f'1245298 execve("{R.FLUXU}", ["x{R.FLUXU}"], 0x2 /* 1 vars */) = -1 ENOENT (No such file or directory)\n'
        rec, out = self.record(t + "1245298 +++ exited with 1 +++\n")
        (e,) = rec["execve"]
        self.assertEqual((e["path"], e["ret"]), ("<protected>", -1))
        self.assertIn(e["argv0"], ("<protected>", "<relative>", "<banned>"))   # a token, never a name from it
        R.Filter.assertNoFluxu(self, out)

    def test_no_record_and_refusals(self):
        rec, out = self.record("1 +++ exited with 0 +++\n")
        self.assertEqual((rec["n_records"], rec["execve"], rec["exit"]), (0, [], []))
        big = "1245298 +++ exited with 1 +++\n" + "".join(
            f'1245298 execve("/usr/bin/{"a" * 200}{i}", ["a"], 0x1 /* 1 vars */) = 0\n' for i in range(6000))
        rc, out = self.run_on(big)
        self.assertNotEqual(rc, 0)
        self.assertIn("above the 1 MiB cap: nothing printed", out)
        self.assertNotIn("-- begin", out)

    def test_the_scrub_and_digests_are_the_reads_fetch_s(self):
        a, b = R.SCRIPT.read_text(), SCRIPT.read_text()
        self.assertEqual(BLOCK.findall(a), BLOCK.findall(b))
        self.assertEqual(len(BLOCK.findall(b)), 1)
        s = a[a.index("BANNED = re.compile("):a.index('print("host", socket.gethostname())')]
        self.assertEqual(b.count(s), 1)


class ThePath(unittest.TestCase):
    def test_the_fetch_reads_the_trace_the_flux_mode_writes(self):
        self.assertEqual(producer_path(), PID_LINE)
        self.assertEqual(SCRIPT.read_text().count(producer_path() + "\n"), 1)

    def test_a_path_without_run_or_traces_is_caught(self):          # mutants
        text = SCRIPT.read_text()
        for wrong in ('"/traces/makeflux.trace"', '"/run/makeflux.trace"'):
            self.assertEqual(text.replace('"/run/traces/makeflux.trace"', wrong).count(producer_path() + "\n"), 0)


class WithoutThePidFilter(unittest.TestCase):
    def test_the_field_test_kills_it(self):
        text = SCRIPT.read_text()
        self.assertEqual(text.count(FILTER), 1)
        mutant = remote(text.replace(FILTER, ""))

        class M(Trace):
            program = mutant
        res = unittest.TextTestRunner(stream=open("/dev/null", "w"), verbosity=0).run(
            unittest.defaultTestLoader.loadTestsFromName("test_only_that_pid_and_only_those_fields", M))
        self.assertFalse(res.wasSuccessful())


if __name__ == "__main__":
    unittest.main()
