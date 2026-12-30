"""The job script, run outside Slurm (NR_SMOKE) with stand-ins for python3's heavy commands and squeue: its refusals and its ways to end."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import nr_design as D

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "sbatch_nr.sh"
# stop-at, ready and set-aside are the real ones; the others write what they were given and end as the test says
PYTHON = """#!/bin/bash
B={bin}
say() {{ echo "$NR_ENV|$CUDA_VISIBLE_DEVICES|$CUBLAS_WORKSPACE_CONFIG|$OMP_NUM_THREADS|$*" >> $B/calls; }}
if [ "$1" = -c ]; then case "$2" in *torch*) exit $(cat $B/torch) ;; *lightgbm*) exit $(cat $B/lightgbm) ;; esac; fi
if [ -e $B/ready ] && [ "$3" = ready ]; then exit 0; fi
if [ -e $B/together ] && [ "$3" = together ]; then exit $(cat $B/together); fi
case "$1 $2 $3" in
    "fs4_row_exit.py net_rounding/nr_run.py copy") echo "${{@:3}}" >> $B/copies; exit $(cat $B/copy) ;;
    "fs4_row_exit.py net_rounding/nr_run.py background") say "${{@:3}}"; echo kept > {out}/fixed.npz; exit $(cat $B/background) ;;
    "fs4_row_exit.py net_rounding/nr_run.py worker") [ $NR_ENV = trees ] || sleep 0.3; say "${{@:3}}"; exit $(cat $B/worker-$NR_ENV$CUDA_VISIBLE_DEVICES) ;;
    "fs4_row_exit.py net_rounding/nr_run.py check") say "${{@:3}}"; echo '{{"passed": "?"}}'; exit $(cat $B/check) ;;
esac
exec {python} -B "$@"
"""


class JobScript(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d = Path(t.name).resolve()
        self.deploy, self.out, self.bin = d / "deploy", d / "out", d / "bin"
        self.node = d / "node"
        for x in (self.deploy, self.out, self.bin, self.node):
            x.mkdir()
        (self.deploy / "file").write_text("a\n")
        git = ["git", "-C", str(self.deploy), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null"]
        for c in (["init", "-q"], ["add", "file"], ["commit", "-q", "-m", "t"]):
            subprocess.run([*git, *c], check=True, capture_output=True)
        self.pin = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        os.symlink(HERE.parent, self.deploy / "nd-unfolding")
        self.tool("python3", PYTHON.format(bin=self.bin, out=self.out, python=sys.executable))
        self.squeue("")
        for f in ("torch", "lightgbm", "copy", "background", "check", "worker-trees", *(f"worker-nets{i}" for i in range(4))):
            self.ends(f, 0)
        for f in ("events", "bkg"):
            (self.bin / f).write_text("x")
        (self.out / "fence.txt").write_text("other_\n")

    def tool(self, name, text):
        (self.bin / name).write_text(text)
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"#!/bin/bash\nprintf '%s' '{lines}'\nexit {rc}\n")

    def ends(self, name, rc):
        (self.bin / name).write_text(str(rc))

    def sh(self, job, *more, pin=None, **env):
        e = {**os.environ, "NR_SMOKE": "1", "NR_NODE": str(self.node), "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        for k in ("SLURM_JOB_ID", "CUDA_VISIBLE_DEVICES", "CUBLAS_WORKSPACE_CONFIG", "OMP_NUM_THREADS", *(k for k in env if not env[k])):
            e.pop(k, None)
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(SCRIPT), job, str(self.deploy), pin or self.pin, str(self.out), str(self.bin / "events"),
                            str(self.bin / "bkg"), *more], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(list(self.node.iterdir()), [])  # the copies are gone, however the job ended
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def refused(self, why, job, *more, **kw):
        p = self.sh(job, *more, **kw)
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
        self.assertEqual(sum(D.LIMITS_S[j] for j in ("first", "main")), 6.5 * 3600)
        self.assertEqual(sum(D.LIMITS_S.values()), 10 * 3600)

    def test_refusals(self):
        self.refused("deploy HEAD", "first", pin="0" * 40)
        self.refused("job all", "all")
        self.refused("job first net1", "first", "net1")
        self.refused("job more", "more")
        self.refused("job more smooth", "more", "smooth")
        self.refused("not inside a Slurm job", "first", NR_SMOKE="")
        self.refused("job name", "first", NR_NAME="netround_main")
        for t in ("1:00:01", "abc", "1:00", "UNLIMITED", "1-0"):
            self.refused("time limit", "first", NR_TIMELIMIT=t)
        self.refused("aren't complete", "main")
        self.squeue("other_x|PENDING|1")
        self.refused("fenced jobs", "first")
        self.squeue("netround_main|RUNNING|7")
        self.refused("another job of this test", "first")
        self.squeue("", rc=1)
        self.refused("squeue failed", "first")
        self.squeue("")
        self.ends("torch", 1)
        self.refused("four GPUs", "first")
        self.ends("lightgbm", 1)
        self.refused("lacks ROOT, lightgbm", "first")
        (self.out / "fence.txt").write_text("\n")
        self.refused("naming the fenced", "first")
        (self.deploy / "file").write_text("b\n")
        self.refused("1 modified", "first")
        self.assertEqual(self.calls(), [])

    def test_folder_not_ready(self):
        (self.out / "claims").mkdir()
        self.refused("isn't ready", "first")
        (self.out / "claims").rmdir()
        (self.out / "STOP").write_text("x")
        self.refused("STOP file", "first")

    def test_first_job(self):
        p = self.sh("first")
        self.assertEqual((p.returncode, p.stdout.splitlines()[-1]), (0, "[nr] done"), p.stderr)
        c = self.calls()
        self.assertEqual((c[0][0], c[0][4].split()[0]), ("trees", "background"))
        self.assertEqual((c[-1][0], c[-1][4].split()[:3]), ("trees", ["check", "--job", "first"]))
        self.assertEqual(c[-2][0], "trees")  # after the networks, whose memory isn't known yet
        self.assertIn("waits for the networks", p.stdout)
        workers = sorted(c[1:-1])
        self.assertEqual([w[:4] for w in workers], [["nets", str(i), ":4096:8", "8"] for i in range(4)] + [["trees", "", "", ""]])
        copies = (self.bin / "copies").read_text().splitlines()
        node = copies[0].split()[-1]
        self.assertEqual(copies, [f"copy --events {self.bin}/events --bkg {self.bin}/bkg --node {node}"])
        self.assertEqual(Path(node).parent, self.node)
        for w in c[:-1]:  # nothing but the copy gets the inputs' own paths
            self.assertIn(f"--events {node}/events.npz --bkg {node}/bkg.npz", w[4])
        for w in workers:
            self.assertIn(f"--kind {w[0]} --job first --out {self.out} --events ", w[4])
            self.assertEqual(w[4].endswith("--device cuda:0"), w[0] == "nets")

    def test_main_and_more(self):
        (self.bin / "ready").touch()
        (self.out / "claims").mkdir()
        (self.out / "claims/nr_x").touch()  # left by a job that ended early
        self.ends("together", 1)
        self.assertEqual(self.sh("main", NR_TIMELIMIT="5:30:00").returncode, 0)
        self.assertEqual([w[0] for w in self.calls()], ["nets"] * 4 + ["trees"] * 2)  # no background fit
        (self.bin / "calls").unlink()
        self.ends("together", 0)
        self.assertEqual(self.sh("main", NR_TIMELIMIT="5:30:00").returncode, 0)
        self.assertEqual([w[0] for w in self.calls()], ["trees"] + ["nets"] * 4 + ["trees"])
        self.assertEqual(len(list((self.out / "claims-set-aside").glob("*/nr_x"))), 1)
        for method, who in (("net2", ["nets"] * 4), ("trees", ["trees"])):
            (self.bin / "calls").unlink()
            self.assertEqual(self.sh("more", method, NR_TIMELIMIT="3:30:00").returncode, 0)
            c = self.calls()
            self.assertEqual([w[0] for w in c[:-1]], who)
            self.assertTrue(all(f"--method {method} " in w[4] + " " for w in c))

    def test_ways_to_end(self):
        self.ends("worker-nets2", 3)  # time is up: no STOP, so that another job can follow
        self.ends("check", 1)
        p = self.sh("first")
        self.assertEqual((p.returncode, (self.out / "STOP").exists()), (1, False))
        self.assertIn("gpu2=3", p.stdout)
        self.assertIn("ask the director", p.stderr)
        (self.out / "fixed.npz").unlink()
        self.ends("check", 0)
        self.ends("worker-nets2", 137)
        p = self.sh("first")
        self.assertEqual((p.returncode, (self.out / "STOP").read_text()), (1, "worker gpu2 ended with 137\n"))
        self.assertNotIn("[nr] done", p.stdout)

    def test_copy_fails(self):
        self.ends("copy", 5)
        self.assertEqual(self.sh("first").returncode, 1)
        self.assertEqual(self.calls(), [])
        self.assertIn("copied", (self.out / "STOP").read_text())

    def test_background_fails(self):
        self.ends("background", 5)
        self.assertEqual(self.sh("first").returncode, 1)
        self.assertEqual(len(self.calls()), 1)
        self.assertIn("background", (self.out / "STOP").read_text())


if __name__ == "__main__":
    unittest.main()
