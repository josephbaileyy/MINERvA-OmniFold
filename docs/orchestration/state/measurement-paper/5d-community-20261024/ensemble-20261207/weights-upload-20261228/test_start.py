#!/usr/bin/env python3
"""Tests of start.sh with stand-ins for screen, tmux and upload.py: python3 -B test_start.py"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
UPLOAD = """import sys
print("args", *[a.rsplit("/", 1)[1] if "/" in a else a for a in sys.argv[1:]]); print("DONE" if RC == 0 else "STOP"); sys.exit(RC)
"""


class Start(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.bin, self.here = self.d / "bin", self.d / "a folder"
        self.bin.mkdir(); self.here.mkdir()
        shutil.copy(HERE / "start.sh", self.here)
        for n in ("bash", "dirname", "hostname", "tee", "python3"):
            os.symlink(shutil.which(n), self.bin / n)
        for n in ("records.json", "records-test.json"):
            (self.here / n).write_text("{}")
        self.upload(0)

    def upload(self, rc):
        (self.here / "upload.py").write_text(UPLOAD.replace("RC", str(rc)))

    def tool(self, name, text):
        (self.bin / name).write_text("#!/bin/bash\n" + text); (self.bin / name).chmod(0o755)

    def run_it(self, *args):
        r = subprocess.run([str(self.bin / "bash"), str(self.here / "start.sh"), *args], env={"PATH": str(self.bin), "HOME": str(self.d)}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        self.said = r.stdout + r.stderr
        return r.returncode

    def test_with_screen(self):
        self.tool("screen", 'if [ "$1" = -ls ]; then echo "No Sockets found"; exit 1; fi\necho "screen $1 $2"; shift 2; exec "$@"\n')
        self.assertEqual(self.run_it("test"), 0, self.said)
        self.assertIn("screen -S weights-upload-test\n", self.said)
        self.assertIn("args records-test.json STATE-test.json --at-once=3 --sandbox\nDONE\n", self.said)
        self.assertEqual(self.run_it(), 0, self.said)
        self.assertIn("screen -S weights-upload\n", self.said)
        self.assertIn("args records.json STATE.json --at-once=3\nDONE\n", self.said)
        self.assertIn("DONE", (self.here / "upload.log").read_text()); self.assertIn("--sandbox", (self.here / "upload-test.log").read_text())

    def test_it_shows_the_session_that_runs(self):
        self.tool("screen", 'if [ "$1" = -ls ]; then printf "There is a screen on:\\n\\t77.weights-upload\\t(Detached)\\n"; exit 0; fi\necho "screen $*"\n')
        self.assertEqual(self.run_it(), 0); self.assertEqual(self.said, "screen -x weights-upload\n")
        self.run_it("test"); self.assertIn("screen -S weights-upload-test", self.said)                    # the rehearsal isn't the real upload
        self.tool("screen", 'if [ "$1" = -ls ]; then printf "\\t77.weights-upload-test\\t(Detached)\\n"; exit 0; fi\necho "screen $*"\n')
        self.run_it(); self.assertIn("screen -S weights-upload ", self.said)

    def test_a_dead_session(self):
        self.tool("screen", 'if [ "$1" = -ls ]; then printf "\\t77.weights-upload\\t(Dead ???)\\n"; exit 0; fi\necho "screen $*"\n')
        self.run_it(); self.assertIn("screen -S weights-upload ", self.said)

    def test_with_tmux_and_with_neither(self):
        self.assertEqual(self.run_it(), 0); self.assertIn("LEAVE THIS WINDOW OPEN", self.said); self.assertIn("args records.json STATE.json --at-once=3\n", self.said)
        self.tool("tmux", 'echo "tmux $1 $2 $3 $4"; shift 4; exec "$@"\n')
        self.assertEqual(self.run_it("test"), 0); self.assertIn("tmux new-session -A -s weights-upload-test\n", self.said); self.assertIn("--sandbox", self.said)
        self.assertNotIn("LEAVE THIS", self.said)

    def test_how_many_at_once(self):
        for tool, text in (("none", ""), ("tmux", "shift 4; exec \"$@\"\n"), ("screen", 'if [ "$1" = -ls ]; then exit 1; fi\nshift 2; exec "$@"\n')):
            self.tool(tool, text)
            for args, said in ((("8",), "args records.json STATE.json --at-once=8\n"), (("test", "12"), "args records-test.json STATE-test.json --at-once=12 --sandbox\n"), (("10", "test"), "--at-once=10 --sandbox\n")):
                self.assertEqual(self.run_it(*args), 0, self.said); self.assertIn(said, self.said)
            for args in (("0",), ("13",), ("08",), ("8x",), ("test", "-1"), ("",)):
                self.assertEqual(self.run_it(*args), 2, args); self.assertNotIn("args", self.said); self.assertIn("STOP", self.said)

    def test_it_says_what_went_wrong(self):
        self.upload(2)
        self.assertEqual(self.run_it(), 2); self.assertIn("STOP", self.said)
        self.assertEqual(self.run_it("tset"), 2); self.assertNotIn("args", self.said)
        (self.here / "records.json").unlink()
        self.assertEqual(self.run_it(), 2); self.assertIn("isn't there", self.said); self.assertNotIn("args", self.said)
        (self.bin / "python3").unlink(); self.tool("python3", "exit 1\n")
        self.assertEqual(self.run_it("test"), 2); self.assertIn("no Python 3.9", self.said)
        self.tool("python3", f'exec {shutil.which("python3")} -c "import sys; sys.version_info = (3, 8, 1); exec(sys.argv[1])" "$2"\n')
        self.assertEqual(self.run_it("test"), 2); self.assertIn("no Python 3.9", self.said)


if __name__ == "__main__":
    unittest.main()
