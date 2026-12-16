"""C6 M4 (K2, the never-started-attempt plant) for the ll5d_b launch package. TEST-ONLY; changes no bound file.

    python3 -I -B c6/test_c6_fetch.py

The REAL ``ll5d_fetch.sh`` (the bound blob, ``connect_ll5d.sh``'s SF_SHA) runs in ``bash -s fetch <PW name>``, with
two lines rewritten and asserted to occur exactly once: ``PS=`` (the scratch root) and ``PYL=`` (the login's python).
On a non-GNU host, ``stat -c`` and ``find -printf`` are C6 tool shims that accept only the forms this fetch uses.

The plants (LL5D smoke 62995317's defect (c): an attempt that stopped before its own record was written):
* a task whose ``launch-run.json`` was never written: every log under its ``logs/`` is tailed (``ll5d_fetch.sh:62-68``);
* a production task with a record: a STOP member's err is tailed although the member made no directory; a PASS
  member's is not (production tails non-PASS only, ``:60``);
* a symlinked err is SKIPPED, never read (``:39``, ``:69-71``), and so is a hard-linked one (``:40``);
* a debug PW: every member is tailed.
The fetch must exit 0, print each planted line exactly once, and change nothing under PW.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c6_kit as kit  # noqa: E402

PKG, REPO = kit.PKG, kit.REPO
FETCH = PKG / "ll5d_fetch.sh"
PS_LINE = "PS=/pscratch/sd/j/josephrb\n"
PYL_LINE = "PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n"


def setUpModule():
    kit.assert_bound("connect_ll5d.sh", "ll5d_login.sh", (FETCH.relative_to(REPO).as_posix(),))


def tree_digest(root: Path) -> dict:
    out = {}
    for d, dirs, files in os.walk(root):
        for f in files + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            p = Path(d) / f
            out[str(p.relative_to(root))] = (os.readlink(p) if p.is_symlink()
                                             else hashlib.sha256(p.read_bytes()).hexdigest())
    return out


class Fetch(unittest.TestCase):
    def run_fetch(self, ps: Path, name: str):
        src = FETCH.read_text()
        self.assertEqual(src.count(PS_LINE), 1)
        self.assertEqual(src.count(PYL_LINE), 1)
        src = src.replace(PS_LINE, f"PS={ps}\n").replace(PYL_LINE, f"PYL={sys.executable}\n")
        bindir = ps.parent / "bin"
        kit.write_gnu_shims(bindir)
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}"}
        before = tree_digest(ps / name)
        r = subprocess.run(["bash", "-s", "fetch", name], input=src, capture_output=True, text=True, env=env,
                           timeout=120)
        self.assertEqual(tree_digest(ps / name), before, "the fetch is read-only")
        return r

    def test_production_plants(self):
        name = "ensemble-ll5d-rerun-20261211T000000Z"
        with tempfile.TemporaryDirectory() as t:
            ps = Path(t).resolve() / "ps"
            pw = ps / name
            # task 0 died before its record: no launch-run.json; its logs must all be tailed
            (pw / "main/task-0/logs").mkdir(parents=True)
            (pw / "main/task-0/logs/ll5d_a.err").write_text("PLANT-NORECORD-ERR\n")
            (pw / "main/task-0/logs/ll5d_a.out").write_text("PLANT-NORECORD-OUT\n")
            # task 1 has a record: ll5d_b STOP (no member dir), ll5d_c PASS, ll5d_d STOP with a symlinked err
            (pw / "main/task-1/logs").mkdir(parents=True)
            (pw / "main/task-1/launch-run.json").write_text(
                '{"attempts": {"ll5d_b": {"verdict": "STOP"}, "ll5d_c": {"verdict": "PASS"},'
                ' "ll5d_d": {"verdict": "STOP"}, "ll5d_h": {"verdict": "STOP"}}}\n')
            (pw / "main/task-1/logs/ll5d_b.err").write_text("PLANT-STOP-NODIR-ERR\n")
            (pw / "main/task-1/logs/ll5d_c.err").write_text("PLANT-PASS-ERR\n")
            (ps / "secret.txt").write_text("PLANT-OUTSIDE-PW\n")
            (pw / "main/task-1/logs/ll5d_d.err").symlink_to(ps / "secret.txt")
            # ll5d_h STOP, its err a second hard link of a file outside the logs: SKIPPED, never read (:40)
            (ps / "linked.txt").write_text("PLANT-HARDLINK-ERR\n")
            os.link(ps / "linked.txt", pw / "main/task-1/logs/ll5d_h.err")
            r = self.run_fetch(ps, name)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
            out = r.stdout
            # a task with no record: its .err gets its HEAD and its tail (PR #2223), its .out the tail only
            self.assertEqual(out.count("PLANT-NORECORD-ERR"), 2, out)
            self.assertIn("== HEAD main/task-0/logs/ll5d_a.err (the first 8000 of 19 bytes)\nPLANT-NORECORD-ERR\n", out)
            self.assertEqual(out.count("PLANT-NORECORD-OUT"), 1, out)
            self.assertIn("== TAIL main/task-0/logs/ll5d_a.err\nPLANT-NORECORD-ERR\n", out)
            self.assertEqual(out.count("PLANT-STOP-NODIR-ERR"), 2, out)          # a STOP member: HEAD and tail
            self.assertIn("== TAIL main/task-1/logs/ll5d_b.err\nPLANT-STOP-NODIR-ERR\n", out)
            self.assertNotIn("PLANT-PASS-ERR", out)
            self.assertNotIn("PLANT-OUTSIDE-PW", out)
            self.assertIn("== SKIPPED main/task-1/logs/ll5d_d.err (not a plain file)", out)
            self.assertNotIn("PLANT-HARDLINK-ERR", out)
            self.assertIn("== SKIPPED main/task-1/logs/ll5d_h.err (not a plain file)", out)
            self.assertIn("jobs: none recorded (partial submit)", out)
            self.assertIn("main/task-0/logs/ll5d_a.err\n", out.split("== MANIFEST", 1)[1])

    def test_debug_pw_tails_every_member(self):
        name = "ensemble-debug-ll5d-new-20261211T000000Z"
        with tempfile.TemporaryDirectory() as t:
            ps = Path(t).resolve() / "ps"
            pw = ps / name
            (pw / "debug/logs").mkdir(parents=True)
            (pw / "debug/debug-run.json").write_text('{"attempts": {"ll5d_e": {"verdict": "PASS"}}}\n')
            (pw / "debug/logs/ll5d_e.err").write_text("PLANT-DEBUG-PASS-ERR\n")
            r = self.run_fetch(ps, name)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
            self.assertEqual(r.stdout.count("PLANT-DEBUG-PASS-ERR"), 1, r.stdout)


class Negatives(unittest.TestCase):
    def test_a_fetch_that_tails_only_records_misses_the_plant(self):
        """The twin: drop the no-record branch (lines 62-64's loop) and the norecord plant is no longer tailed."""
        src = FETCH.read_text()
        cut = ('for root in sorted([*pw.glob("main/task-*"), *pw.glob("repeat/task-*"), *pw.glob("debug")]):\n'
               '    if not (root / ("debug-run.json" if root.name == "debug" else "launch-run.json")).exists():\n'
               '        print(f"{root}\\t*\\t1")')
        self.assertEqual(src.count(cut), 1)
        mutated = src.replace(cut, "pass").replace(PS_LINE, "PS=@PS@\n").replace(PYL_LINE, f"PYL={sys.executable}\n")
        name = "ensemble-ll5d-rerun-20261211T000000Z"
        with tempfile.TemporaryDirectory() as t:
            ps = Path(t).resolve() / "ps"
            (ps / name / "main/task-0/logs").mkdir(parents=True)
            (ps / name / "main/task-0/logs/ll5d_a.err").write_text("PLANT-NORECORD-ERR\n")
            bindir = Path(t) / "bin"
            kit.write_gnu_shims(bindir)
            r = subprocess.run(["bash", "-s", "fetch", name], input=mutated.replace("@PS@", str(ps)),
                               capture_output=True, text=True, timeout=120,
                               env={**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}"})
            self.assertNotIn("== TAIL main/task-0/logs/ll5d_a.err", r.stdout)

    def test_tool_shims_refuse_other_forms(self):
        with tempfile.TemporaryDirectory() as t:
            bindir = Path(t) / "bin"
            if not kit.write_gnu_shims(bindir):
                self.skipTest("GNU host: no shims installed")
            r = subprocess.run([str(bindir / "stat"), "-f", "%z", t], capture_output=True, text=True)
            self.assertEqual(r.returncode, 97)
            r = subprocess.run([str(bindir / "find"), t, "-name", "x"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 97)


if __name__ == "__main__":
    unittest.main()
