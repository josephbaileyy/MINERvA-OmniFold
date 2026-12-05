"""Offline tests of b3-run12-argv0.sh and its launcher (RULINGS-A2.md, B3 run 12: the director's option 1 of 12-04).

As test_b3_run11_execs.py: the heredoc's program run locally on fixture traces, its digest block replaced whole by
FLUXU's directory digest, the trace path pointed at the fixture, O_NOATIME looked up with getattr. The digest block
and the scrub must be b3-run11-reads.sh's byte for byte, and the path the producers'. PID is taken from run 12's
fetched reads record and the replay dir from run 12's receipt, never typed. argv[0] is printed only as a token.
Mutants: every pid kept (the one-pid filter and the selection both dropped; the filter alone is an equivalent
mutant); argv[0] printed as it is.

Run: python3 -B -m unittest -v test_b3_run12_argv0   (from this directory)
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
import test_b3_run11_trace as T
import test_b3_run12_reads as R12

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "b3-run12-argv0.sh"
BASE = HERE / "b3-run11-execs.sh"
LAUNCHER, BASE_LAUNCHER = HERE / "b3-run12-argv0-run.sh", HERE / "b3-run11-execs-run.sh"
READS12 = HERE / "b3-run12-reads.out"
FILTER = "        if pid != PID:\n"
SELECT = '"execve": execs.get(PID, []), "exit": exits.get(PID, [])'
TOKEN = ('            e = {"path": path, "argv0": "full" if a0 == path else\n'
         '                 "basename" if a0 == os.path.basename(path) else "other"}\n')
P = "1254699"
TRACE = """10 execve("/env/bin/python3", ["python3", "-B", "/d/gen5d_v3.py", "make-flux"], 0x1 /* 9 vars */) = 0
21 execve("/usr/bin/ldd", ["ldd", "/env/lib/libqqq.so"], 0x2 /* 9 vars */) = 0
{pid} execve("/lib/ld-linux.so.2", ["{argv0}", "--verify", "/env/lib/libqqq.so"], 0x2 /* 9 vars */ <unfinished ...>
10 stat("/usr", {{st_mode=S_IFDIR|0755, ...}}) = 0
{pid} <... execve resumed>) = 0
{pid} +++ exited with 1 +++
23 execve("/lib64/ld-linux-x86-64.so.2", ["/lib64/ld-linux-x86-64.so.2", "--verify", "/env/lib/libqqq.so"], 0x2) = 0
23 +++ exited with 0 +++
21 +++ exited with 0 +++
10 +++ exited with 0 +++
"""


def remote(text=None):
    return T.remote(SCRIPT.read_text() if text is None else text)


def child_exit_pid():
    """The one child-exit pid in run 12's fetched reads record."""
    out = READS12.read_text()
    probs = json.loads(out.split("-- begin\n", 1)[1].split("-- end", 1)[0])["problems"]
    pids = [m.group(1) for x in probs for m in [re.fullmatch(r"child-exit: process (\d+) exited 1", x)] if m]
    assert len(pids) == 1, probs
    return pids[0]


class Argv0(unittest.TestCase):
    program = None

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="b3r12a-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "remote.py").write_text(self.program or remote())

    def record(self, text):
        f = self.tmp / "makeflux.trace"
        f.write_text(text)
        env = {"TESTP": str(f), "REPLAY": "replay-20261204T094829Z", "PATH": "/usr/bin:/bin"}
        p = subprocess.run([sys.executable, "-I", "-S", "-B", str(self.tmp / "remote.py")], capture_output=True,
                           text=True, env=env)
        out = p.stdout + p.stderr
        self.assertEqual(p.returncode, 0, out)
        return json.loads(out.split("-- begin\n", 1)[1].split("-- end", 1)[0]), out

    def test_the_three_tokens(self):
        for argv0, want in (("/lib/ld-linux.so.2", "full"), ("ld-linux.so.2", "basename"), ("ld.so", "other"),
                            ("/lib/./ld-linux.so.2", "other"), ("x/ld-linux.so.2", "other")):
            with self.subTest(argv0):
                rec, out = self.record(TRACE.format(pid=P, argv0=argv0))
                self.assertEqual(rec, {"pid": int(P), "ppid": "not in the trace (no clone or fork is traced)",
                                       "exit": ["+++ exited with 1 +++"], "execve": [
                                           {"argv0": want, "argv1": "--verify", "path": "/lib/ld-linux.so.2",
                                            "ret": 0}]})

    def test_only_the_one_pid(self):
        rec, out = self.record(TRACE.format(pid=P, argv0="/lib/ld-linux.so.2"))
        for hidden in ("python3", "/usr/bin/ldd", "ld-linux-x86-64", "libqqq", "gen5d_v3", "make-flux"):
            self.assertNotIn(hidden, out)

    def test_argv0_is_never_printed(self):
        rec, out = self.record(TRACE.format(pid=P, argv0="secret-name-qq"))
        self.assertEqual(rec["execve"][0]["argv0"], "other")
        self.assertNotIn("secret-name-qq", out)

    def test_an_absent_pid_prints_nothing_of_others(self):
        rec, out = self.record(TRACE.format(pid="999", argv0="/lib/ld-linux.so.2"))
        self.assertEqual((rec["execve"], rec["exit"]), ([], []))
        self.assertNotIn("ld-linux", out)

    def test_a_protected_program_is_tokens_only(self):
        rec, out = self.record(f'{P} execve("{R.FLUXU}", ["{R.FLUXU}", "{R.FLUXU}"], 0x2) = -1 ENOENT (No such '
                               f'file or directory)\n{P} +++ exited with 1 +++\n')
        e = rec["execve"][0]
        self.assertEqual((e["path"], e["argv0"], e["argv1"], e["ret"]), ("<protected>", "full", "<arg>", -1))
        R.Filter.assertNoFluxu(self, out)

    def test_the_block_scrub_and_path(self):
        a, b = R.SCRIPT.read_text(), SCRIPT.read_text()
        self.assertEqual(T.BLOCK.findall(a), T.BLOCK.findall(b))
        s = a[a.index("BANNED = re.compile("):a.index('print("host", socket.gethostname())')]
        self.assertEqual(b.count(s), 1)
        self.assertEqual(b.count(T.producer_path() + "\n"), 1)
        self.assertEqual(T.BLOCK.findall(BASE.read_text()), T.BLOCK.findall(b))

    def test_pid_is_run_12_s_child_exit(self):
        self.assertEqual(re.findall(r'^PID = "(\d+)"', SCRIPT.read_text(), re.M), [child_exit_pid()])


class TheLauncher(unittest.TestCase):
    def test_replay_sha_and_output(self):
        text = LAUNCHER.read_text()
        self.assertEqual(R12.assigned(text, "REPLAY"), R12.receipt_replay(R12.RECEIPT.read_text()))
        self.assertEqual(R12.assigned(text, "FETCH_SHA"), hashlib.sha256(SCRIPT.read_bytes()).hexdigest())
        self.assertEqual(R12.assigned(text, "OUT"), '"$D/b3-run12-argv0.out"')

    def test_only_the_pins_and_names_differ_in_code(self):
        new = R12.code_lines(LAUNCHER.read_text())
        old = [ln.replace("b3-run11-execs", "b3-run12-argv0") for ln in R12.code_lines(BASE_LAUNCHER.read_text())]
        self.assertEqual(len(new), len(old))
        self.assertEqual([a.split("=")[0] for a, b in zip(old, new) if a != b], ["REPLAY", "FETCH_SHA"])


class Mutants(unittest.TestCase):
    def kills(self, pairs, test):
        text = SCRIPT.read_text()
        for old, new in pairs:
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        mutant = remote(text)

        class M(Argv0):
            program = mutant
        res = unittest.TextTestRunner(stream=open("/dev/null", "w"), verbosity=0).run(
            unittest.defaultTestLoader.loadTestsFromName(test, M))
        self.assertFalse(res.wasSuccessful())

    def test_every_pid_kept(self):          # both guards dropped: the line filter alone is not observable
        self.kills([(FILTER, "        if not pid.isdigit():\n"),
                    (SELECT, '"execve": [e for v in execs.values() for e in v], "exit": exits.get(PID, [])')],
                   "test_only_the_one_pid")

    def test_argv0_printed(self):
        self.kills([(TOKEN, '            e = {"path": path, "argv0": a0}\n')], "test_argv0_is_never_printed")


if __name__ == "__main__":
    unittest.main()
