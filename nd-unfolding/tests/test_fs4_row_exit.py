#!/usr/bin/env python3
"""Tests of fs4_row_exit.py (T1-EXIT-1224): the row's own exit code comes through, nothing written is lost, and the
program sees what python3 would show it. Each case runs a small program twice, through the wrapper and by python3 alone.
Run: python3 -B nd-unfolding/tests/test_fs4_row_exit.py
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
WRAP = Path(os.environ.get("FS4_ROW_EXIT", ND / "fs4_row_exit.py"))   # the mutant harness's copy
BIG = 300_000
#: an exit routine that crashes as ROOT's did: after the program is done, with a segmentation violation
CRASH = "import atexit, os, signal\natexit.register(lambda: (os.write(1, b'EXIT ROUTINE\\n'), os.kill(os.getpid(), signal.SIGSEGV)))\n"


class RowExit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name).resolve()
        (self.d / "nd").mkdir()

    def go(self, body, *args, wrap=True, stdout=None):
        """(return code, stdout, stderr) of the program, its output going to files as in the job"""
        (self.d / "nd/prog.py").write_text(body)
        argv = [sys.executable] + ([str(WRAP)] if wrap else []) + ["nd/prog.py", *args]
        out, err = self.d / "out", self.d / "err"
        with open(stdout or out, "wb") as o, open(err, "wb") as e:
            r = subprocess.run(argv, cwd=self.d, stdout=o, stderr=e, stdin=subprocess.DEVNULL, timeout=60)
        return r.returncode, "" if stdout else out.read_text(), err.read_text()

    def both(self, body, *args):
        a, b = self.go(body, *args), self.go(body, *args, wrap=False)
        self.assertEqual(a, b, "the wrapper gives what python3 gives")
        return a

    # ------------------------------------------------------------------------------------------------ exit codes
    def test_the_programs_own_code_comes_through(self):
        for body, rc in (("x = 1\n", 0), ("import sys; sys.exit()\n", 0), ("import sys; sys.exit(0)\n", 0),
                         ("import sys; sys.exit(1)\n", 1), ("import sys; sys.exit(5)\n", 5), ("import sys; sys.exit(255)\n", 255),
                         ("import sys; sys.exit(-1)\n", 255), ("import sys; sys.exit(True)\n", 1), ("raise SystemExit(7)\n", 7),
                         ("import os; os._exit(9)\n", 9)):
            with self.subTest(body=body):
                self.assertEqual(self.both(body)[0], rc)

    def test_a_nonzero_code_never_becomes_0(self):
        """python3 turns sys.exit(256) into 0; here it is 1"""
        for n in (256, -256, 512, 1 << 40):
            with self.subTest(n=n):
                self.assertEqual(self.go(f"import sys; sys.exit({n})\n")[0], 1)

    def test_a_text_or_another_object_is_printed_and_gives_1(self):
        for arg, text in (("'refusing: no such row'", "refusing: no such row\n"), ("(3, 4)", "(3, 4)\n"), ("0.0", "0.0\n"), ("''", "\n")):
            with self.subTest(arg=arg):
                rc, out, err = self.both(f"import sys; sys.exit({arg})\n")
                self.assertEqual((rc, err), (1, text))

    def test_an_uncaught_exception_gives_1_and_its_traceback(self):
        body = "def f():\n    raise ValueError('the row broke here')\nprint('before')\nf()\n"
        rc, out, err = self.both(body)
        self.assertEqual((rc, out), (1, "before\n"))
        self.assertIn("ValueError: the row broke here", err)
        self.assertIn("line 2, in f", err)
        self.assertNotIn("fs4_row_exit", err)

    def test_other_ends_are_not_0(self):
        for body, want in (("def f(:\n", 1), ("import no_such_module\n", 1), ("raise KeyboardInterrupt\n", 130), ("raise GeneratorExit\n", 1),
                           ("import sys\nclass E(Exception):\n    def __str__(self): raise RuntimeError('x')\nraise E()\n", 1),
                           ("import sys\nsys.excepthook = None\nraise ValueError('x')\n", 1),
                           ("import sys\nclass O:\n    def __str__(self): raise RuntimeError('x')\nsys.exit(O())\n", 1)):
            with self.subTest(body=body):
                self.assertEqual(self.go(body)[0], want)
        r = subprocess.run([sys.executable, str(WRAP), "nd/gone.py"], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("No such file", r.stderr)
        self.assertNotEqual(subprocess.run([sys.executable, str(WRAP)], capture_output=True).returncode, 0)

    def test_a_signal_ends_the_row_as_without_the_wrapper(self):
        for s in (signal.SIGTERM, signal.SIGKILL, signal.SIGSEGV, signal.SIGHUP, signal.SIGABRT):
            with self.subTest(signal=s.name):
                self.assertEqual(self.both(f"import os, time\nos.kill(os.getpid(), {int(s)})\ntime.sleep(30)\n")[0], -s)

    def test_a_crash_in_an_exit_routine_no_longer_changes_the_code(self):
        """job 63796800's fault: the row is done, then an exit routine crashes"""
        for end, rc in (("", 0), ("import sys; sys.exit(0)\n", 0), ("import sys; sys.exit(5)\n", 5), ("raise ValueError('x')\n", 1)):
            with self.subTest(end=end):
                body = CRASH + "open('product', 'w').write('done')\nprint('row done')\n" + end
                self.assertEqual(self.go(body, wrap=False)[0], -signal.SIGSEGV)
                got = self.go(body)
                self.assertEqual(got[:2], (rc, "row done\n"))
                self.assertEqual((self.d / "product").read_text(), "done")

    # ------------------------------------------------------------------------------------------------ output
    def test_all_output_is_out_before_the_end(self):
        """a file's stdout is block-buffered in Python and in C (LightGBM prints through C): neither loses its tail"""
        body = (f"import ctypes, sys\nsys.stdout.write('p' * {BIG})\nsys.stderr.write('e' * {BIG})\nsys.stdout.flush()\n"
                f"c = ctypes.CDLL(None)\nfor i in range(3000):\n    c.printf(b'c-line %d\\n', i)\nsys.stdout.write('last')\n")
        rc, out, err = self.go(body)
        self.assertEqual((rc, len(err)), (0, BIG))
        self.assertEqual(out.count("p"), BIG)
        self.assertEqual(out.count("last"), 1)
        self.assertEqual(out.replace("last", "").count("c-line"), 3000)   # Python's tail may land inside a C line
        self.assertIn("c-line 2999\n", out)

    @unittest.skipUnless(os.path.exists("/dev/full"), "no /dev/full")
    def test_output_that_cannot_be_written_is_not_0(self):
        self.assertEqual(self.go("print('x')\n", stdout="/dev/full")[0], 120)
        self.assertEqual(self.go("import ctypes; ctypes.CDLL(None).printf(b'x')\n", stdout="/dev/full")[0], 120)
        self.assertEqual(self.go("import sys; print('x'); sys.exit(5)\n", stdout="/dev/full")[0], 5)

    def test_a_product_and_its_sidecar_are_whole(self):
        """written as the rows write them: a closed temporary file, then a rename"""
        body = (CRASH + "import json, os\n"
                f"with open('p.partial-1', 'wb') as fh:\n    fh.write(b'z' * {BIG})\nos.replace('p.partial-1', 'p.npz')\n"
                "fd = os.open('s.partial-1', os.O_WRONLY | os.O_CREAT | os.O_EXCL)\n"
                f"with os.fdopen(fd, 'w') as fh:\n    fh.write(json.dumps(dict(n={BIG})))\nos.replace('s.partial-1', 'p.pfb.json')\n")
        self.assertEqual(self.go(body)[0], 0)
        self.assertEqual((self.d / "p.npz").read_bytes(), b"z" * BIG)
        self.assertEqual(json.loads((self.d / "p.pfb.json").read_text()), {"n": BIG})
        self.assertFalse(list(self.d.glob("*.partial-*")))

    def test_a_thread_that_is_no_daemon_is_waited_for(self):
        body = ("import threading, time\ndef f():\n    time.sleep(0.5)\n    open('late', 'w').write('x')\n"
                "def g():\n    time.sleep(3)\n    open('daemon', 'w').write('x')\n"
                "threading.Thread(target=f).start()\nthreading.Thread(target=g, daemon=True).start()\n")
        self.assertEqual(self.go(body)[0], 0)
        self.assertEqual((self.d / "late").read_text(), "x")
        self.assertFalse((self.d / "daemon").exists(), "a daemon thread isn't waited for")

    # ------------------------------------------------------------------------------------------------ what the program sees
    def test_the_program_sees_what_python3_shows_it(self):
        body = ("import json, os, sys\nimport __main__\nfrom pathlib import Path\n"
                "print(json.dumps([sys.argv, __name__, __file__, sys.path, os.getcwd(), __main__.__dict__ is globals(), __doc__,\n"
                "                  __spec__ is None, __package__, str(Path(__file__).resolve()), sorted(globals())]))\n")
        rc, out, err = self.both("'''the doc'''\n" + body, "run", "--root", "/x y", "--", "-", "", "--pairs=-:50")
        got = json.loads(out)
        self.assertEqual(got[0], ["nd/prog.py", "run", "--root", "/x y", "--", "-", "", "--pairs=-:50"])
        self.assertEqual(got[1:3], ["__main__", str(self.d / "nd/prog.py")])

    def test_a_module_beside_the_program_is_found_and_annotations_are_not_inherited(self):
        (self.d / "nd/beside.py").write_text("V = 3\n")
        self.assertEqual(self.both("import beside\ndef f(x: 1): pass\nprint(beside.V, f.__annotations__)\n")[1], "3 {'x': 1}\n")


if __name__ == "__main__":
    unittest.main()
