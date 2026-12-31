"""The job script, run outside Slurm (SR_SMOKE) with stand-ins for python3's heavy commands and squeue: its refusals and its ways to end."""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sr_design as D

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "sbatch_sr.sh"
# stop-at, ready and set-aside are the real ones; the others write what they were given and end as the test says
PYTHON = """#!/bin/bash
B={bin}
say() {{ echo "$SR_LANE|$OPENBLAS_NUM_THREADS|$*" >> $B/calls; }}
if [ "$1" = -c ]; then case "$2" in *lightgbm*) exit $(cat $B/lightgbm) ;; esac; fi
case "$2 $3" in
    "net_rounding/nr_run.py copy") echo "${{@:3}}" >> $B/copies; exit $(cat $B/copy) ;;
    "smooth_rounding/sr_run.py control") say "${{@:3}}"; echo '{{"same_program": true}}' > {out}/control.json; exit $(cat $B/control) ;;
    "smooth_rounding/sr_run.py worker") say "${{@:3}}"; case "$*" in *"--stage first"*) exit $(cat $B/first) ;; esac; exit $(cat $B/worker$SR_LANE) ;;
    "smooth_rounding/sr_run.py price") say "${{@:3}}"; exit $(cat $B/price) ;;
    "smooth_rounding/sr_run.py check") say "${{@:3}}"; echo '{{"passed": "?"}}'; exit $(cat $B/check) ;;
esac
exec {python} -B "$@"
"""


class JobScript(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d = Path(t.name).resolve()
        self.deploy, self.out, self.bin, self.node, self.first, self.nets = (d / x for x in ("deploy", "out", "bin", "node", "first", "nets"))
        for x in (self.deploy, self.out, self.bin, self.node, self.first, self.nets / "runs"):
            x.mkdir(parents=True)
        (self.deploy / "file").write_text("a\n")
        git = ["git", "-C", str(self.deploy), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null"]
        for c in (["init", "-q"], ["add", "file"], ["commit", "-q", "-m", "t"]):
            subprocess.run([*git, *c], check=True, capture_output=True)
        self.pin = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        os.symlink(HERE.parent, self.deploy / "nd-unfolding")
        self.tool("python3", PYTHON.format(bin=self.bin, out=self.out, python=sys.executable))
        self.squeue("")
        for f in ("lightgbm", "copy", "control", "first", "price", "check", *(f"worker{i}" for i in range(D.LANES))):
            self.ends(f, 0)
        for f in (self.bin / "events", self.bin / "bkg", self.first / "manifest.json", self.first / "knots.json"):
            f.write_text("x")
        (self.out / "fence.txt").write_text("other_\n")

    def tool(self, name, text):
        (self.bin / name).write_text(text)
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"#!/bin/bash\nprintf '%s' '{lines}'\nexit {rc}\n")

    def ends(self, name, rc):
        (self.bin / name).write_text(str(rc))

    def sh(self, *more, pin=None, **env):
        e = {**os.environ, "SR_SMOKE": "1", "SR_NODE": str(self.node), "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        for k in ("SLURM_JOB_ID", "SR_LANE", "OPENBLAS_NUM_THREADS", *(k for k in env if not env[k])):
            e.pop(k, None)
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(SCRIPT), str(self.deploy), pin or self.pin, str(self.out), str(self.first), str(self.bin / "events"),
                            str(self.bin / "bkg"), *more], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(list(self.node.iterdir()), [])  # the copies are gone, however the job ended
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def refused(self, why, *more, **kw):
        p = self.sh(*more, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(why, p.stderr)

    def calls(self):
        f = self.bin / "calls"
        return [x.split("|") for x in f.read_text().splitlines()] if f.exists() else []

    def test_text(self):
        text = SCRIPT.read_text()
        for word in ("ssh", "sbatch", "srun", "salloc", "scancel", "mv"):
            self.assertEqual(re.findall(rf"(?<![\w/]){word}(?![\w.])", text), [], word)
        self.assertEqual(re.findall(r"\brm\b.*", text), ["""rm -rf -- "${NODE:?}"' EXIT"""])
        self.assertIn(f"$1 * {D.THREADS} ", text)

    def test_refusals(self):
        self.refused("deploy HEAD", pin="0" * 40)
        self.refused("not inside a Slurm job", SR_SMOKE="")
        self.refused("job name", SR_NAME="smooth_first")
        self.refused("no runs in", str(self.bin))
        for t in ("6:00:01", "abc", "2:00", "UNLIMITED", "1-0"):
            self.refused("time limit", SR_TIMELIMIT=t)
        self.squeue("other_x|PENDING|1")
        self.refused("fenced jobs")
        self.squeue("smoothround_one|RUNNING|7")
        self.refused("another job of this test")
        self.squeue("", rc=1)
        self.refused("squeue failed")
        self.squeue("")
        self.ends("lightgbm", 1)
        self.refused("lacks ROOT, lightgbm")
        (self.out / "fence.txt").write_text("\n")
        self.refused("naming the fenced")
        (self.first / "knots.json").write_text("")
        self.refused("knots of the first test")
        (self.deploy / "file").write_text("b\n")
        self.refused("1 modified")
        self.assertEqual(self.calls(), [])

    def test_folder_not_ready(self):
        (self.out / "stops").mkdir()
        (self.out / "stops/x.json").write_text("{}")
        self.refused("a run has stopped")
        (self.out / "control.json").write_text('{"same_program": false}')
        (self.out / "stops/x.json").unlink()
        self.refused("same program")
        (self.out / "STOP").write_text("x")
        self.refused("STOP file")

    def test_whole_job(self):
        p = self.sh()
        self.assertEqual((p.returncode, p.stdout.splitlines()[-1]), (0, "[sr] done"), p.stderr)
        c = self.calls()
        self.assertEqual([x[2].split()[0] for x in c], ["control", "worker", "price"] + ["worker"] * 5 + ["check"])
        self.assertIn("--stage first", c[1][2])
        rest = sorted((x[0], re.search(r"--method (\w+)", x[2])[1]) for x in c[3:8])
        self.assertEqual(rest, [("0", "smooth"), ("1", "smooth"), ("2", "smooth"), ("3", "smooth"), ("3", "trees")])
        self.assertEqual({x[1] for x in c if x[0]}, {"32"})
        node = (self.bin / "copies").read_text().split()[-1]
        for x in c[:2] + c[3:8]:  # nothing but the copy gets the inputs' own paths
            self.assertIn(f"--events {node}/events.npz --bkg {node}/bkg.npz --out {self.out}", x[2])
        (self.bin / "calls").unlink()
        self.assertEqual(self.sh(str(self.nets)).returncode, 0)  # going on, with today's method from the other test
        c = self.calls()
        self.assertEqual([x[2].split()[0] for x in c], ["worker", "price"] + ["worker"] * 4 + ["check"])
        self.assertTrue(all(f"--taken {self.nets}" in x[2] and "trees" not in x[2] for x in c[1:]))

    def test_nothing_after_a_bad_start(self):
        for name, rc, said, calls in (("first", 6, "no other run starts", 2), ("price", 3, "don't fit", 2)):
            with self.subTest(name):
                self.ends(name, rc)
                p = self.sh()
                self.assertEqual((p.returncode, (self.out / "STOP").exists()), (1, False))
                self.assertIn(said, p.stderr)
                self.assertEqual(len(self.calls()), calls)
                self.assertNotIn("[sr] done", p.stdout)
                (self.bin / "calls").unlink()
                self.ends(name, 0)
        (self.out / "control.json").unlink()
        self.ends("control", 5)
        self.assertEqual(self.sh().returncode, 1)
        self.assertEqual(len(self.calls()), 1)
        self.assertIn("same program", (self.out / "STOP").read_text())

    def test_ways_to_end(self):
        self.ends("worker3", 3)
        self.ends("check", 1)
        p = self.sh()
        self.assertEqual(p.returncode, 1)
        self.assertIn("lane3-trees=3", p.stdout)
        self.assertNotIn("lane3-smooth", p.stdout)
        self.assertIn("ask the director", p.stderr)

    def test_ended_early_twice(self):
        for x in ("claims", "claims-set-aside"):
            (self.out / x).mkdir()
            (self.out / x / "sr_smooth_j3").touch()
        self.assertEqual(self.sh().returncode, 1)
        self.assertEqual(self.calls(), [])
        self.assertIn("early twice", (self.out / "STOP").read_text())

    def test_copy_fails(self):
        self.ends("copy", 5)
        self.assertEqual(self.sh().returncode, 1)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
