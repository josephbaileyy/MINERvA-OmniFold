"""C4's timing launch, rehearsed here (no NERSC, no real event; needs bwrap, numpy and scipy; with torch the fit is real).

    python3 -B tests/test_c4timing.py [-v]

The submit script, the job, the fetch and smooth_c4_timing.py are the real ones, at the real paths: bwrap gives this test its own /pscratch and /global.
Made up: the inputs, so their pins too, in a copy of the repository. Stand-ins: Slurm, conda, iris, lfs, LightGBM, the number of CPUs, and the torch
folder. If this Python has torch, the fit runs with it, on a few hundred rows; otherwise a small program takes the timing program's place."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from importlib.metadata import version
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("test_gate_job", PKG.parent / "freeze-gate-20261223/tests/test_gate_job.py")
tg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tg)
sha = tg.sha
REAL = importlib.util.find_spec("torch") is not None
TORCH = "global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311"
STUBS = {
    **tg.STUBS, "nproc": "cat /pscratch/nproc", "iris": "echo 'm3246_g a b 10.0 900.0'",
    "squeue": '[ "$1" = --me ] && exit 0\ndate -d "+$(cat /pscratch/left) seconds" +%Y-%m-%dT%H:%M:%S',
    "scontrol": '[ "$1" = release ] && { echo released > /pscratch/released; exit 0; }\n'
                'echo "JobId=4242 JobName=c4timing Account=m3246_g QOS=gpu_debug JobState=PENDING Reason=JobHeldUser TimeLimit=00:30:00 NumNodes=1 Features=gpu&a100 x"',
}
FAKE_TORCH = '''import os
__version__ = "2.16.0+cpu"
def get_num_threads():
    mode = open("/pscratch/mode").read().strip()
    return 32 if mode == "plain" or mode == "dynamic" and os.environ.get("MKL_DYNAMIC") == "FALSE" else 5
'''
FAKE_FIT = '''import json, os, sys, time
import torch
mode = open("/pscratch/fit").read().strip()
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
assert "/config/c4_h3_w128.json:" in a["--config"]
if mode == "SLEEP": time.sleep(60)
if mode == "REFUSE":
    json.dump({"refused": True, "seconds": 1.0}, open(a["--out"], "x")); sys.exit(4)
if mode == "NOTHING": sys.exit(0)
json.dump({"schema": "smooth-c4-timing/1", "seconds": 1.5, "threads": torch.get_num_threads(), "seed": a["--pseudo-seed"], "mkl": os.environ.get("MKL_DYNAMIC")}, open(a["--out"], "x"))
'''


def listing(folder):
    return tg.hashlib.sha256("".join(f"{sha(p)}  {p.relative_to(folder)}\n" for p in sorted((p for p in folder.rglob("*") if p.is_file()), key=lambda p: str(p.relative_to(folder)))).encode()).hexdigest()


@unittest.skipUnless(shutil.which("bwrap"), "needs bwrap: run it on the fleet VM")
class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = Path(tempfile.mkdtemp(prefix="c4timing-", dir="/dev/shm")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.top)
        cls.repo, cls.root, cls.private = cls.top / "repo", cls.top / "root", cls.top / "private"
        for d in ("nd-unfolding", "2d-unfolding", "docs"):
            shutil.copytree(tg.REPO / d, cls.repo / d, ignore=shutil.ignore_patterns("receipts", "test_*.py"))
        cls.pkg = cls.repo / PKG.relative_to(tg.REPO)
        gate = tg.Job                                          # its made-up inputs, pins and environment, in this test's own folders
        own = type("Inputs", (gate,), {"top": cls.top, "repo": cls.repo, "root": cls.root, "pkg": cls.pkg.parent / "freeze-gate-20261223"})
        own.inputs()
        own.repin()
        shutil.rmtree(cls.private)
        old, tg.STUBS = tg.STUBS, STUBS
        try:
            own.environment()
        finally:
            tg.STUBS = old
        python = Path(sys.base_prefix).resolve()               # the box has /usr, /home and /Users; on GitHub's machine Python is in /opt
        more = [] if python.parts[1] in ("usr", "home", "Users") else ["--ro-bind", python, python]
        cls.box = lambda self, *cmd, stdin=None: gate.box(self, *more, *cmd, stdin=stdin)
        import scipy
        cls.torch = cls.root / TORCH
        cls.torch.mkdir(parents=True)
        for n, v in (("sympy", "1.14.0"), ("mpmath", "1.3.0")):
            if not REAL:
                (cls.torch / f"{n}-{v}.dist-info").mkdir()
                (cls.torch / f"{n}-{v}.dist-info/METADATA").write_text(f"Name: {n}\nVersion: {v}\n")
        (cls.torch / "a b").write_text("a name with a space\n")
        if not REAL:
            (cls.torch / "torch.py").write_text(FAKE_TORCH)
            (cls.repo / "nd-unfolding/smooth_c4_timing.py").write_text(FAKE_FIT)
        want = f"torch {version('torch')} sympy {version('sympy')} mpmath {version('mpmath')}" if REAL else "torch 2.16.0+cpu sympy 1.14.0 mpmath 1.3.0"
        tg.subst(cls.pkg / "job.sh", ("python 3.11.14 numpy 1.26.4", f"python {sys.version.split()[0]} numpy {np.__version__}"), ("scipy 1.16.3 ", f"scipy {scipy.__version__} "),
                 (re.search(r"TORCH_LIST=(\w{64})", (cls.pkg / "job.sh").read_text())[1], listing(cls.torch)), ("torch 2.16.0+cpu sympy 1.14.0 mpmath 1.3.0", want))
        cls.where = (cls.pkg / "ROOT").read_text().strip()
        cls.here = cls.root / cls.where[1:]
        state = cls.repo / "docs/orchestration/state"
        sys.path.insert(0, str(PKG.parents[6] / "nd-unfolding"))
        import smooth_dev as sd
        got = subprocess.run([sys.executable, "-B", cls.repo / "nd-unfolding/smooth_rest.py", "--candidate", "C4", "dev", "manifests", "--npz", own.npz, "--bkg", own.bkg,
                              "--expect-npz-sha256", sha(own.npz), "--expect-bkg-sha256", sha(own.bkg), "--sigma", f"{state}/s5n/stage1/dev_receipt.json:{sd.SIGMA_SHA256}",
                              "--names", f"{state}/s5e/cand/assess_receipt.json:{sd.NAMES_SHA256}", "--out", cls.private / "prep"], capture_output=True, text=True)
        assert got.returncode == 0, got.stderr
        (cls.pkg / "C4-CONFIGS.sha256").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted((cls.private / "prep").glob("c4_*.json"))))
        for more_ in ([], ["--check"]):
            got = subprocess.run([sys.executable, "-B", cls.pkg / "mk_c4timing.py", "--private", cls.private, *more_], capture_output=True, text=True)
            assert got.returncode == 0, got.stdout + got.stderr

    def setUp(self):
        self.say(nproc=128, left=1700, mode="plain", fit="")
        self.addCleanup(lambda: shutil.rmtree(self.here, ignore_errors=True))

    def say(self, **files):
        for k, v in files.items():
            (self.root / "pscratch" / k).write_text(f"{v}\n")

    def submit(self, ok=True):
        with open(self.private / "submit_timing.sh") as fh:
            got = self.box("bash", "-s", "submit", stdin=fh)
        self.assertEqual(got.returncode, 0 if ok else 2, got.stdout[-1500:] + got.stderr[-1500:])
        if ok:
            self.assertIn(f"SUBMITTED job=4242 PW={self.where} stage=timing", got.stdout)
            self.args = (self.root / "pscratch/sbatch.args").read_text().split("\n")
        return got.stdout

    def job(self, code=0):
        a = self.args[self.args.index(f"{self.where}/job.sh"):][:2]
        got = self.box("env", "SLURM_JOB_ID=4242", "bash", *a)
        (self.here / "logs/timing-4242.out").write_text(got.stdout)
        (self.here / "logs/timing-4242.err").write_text(got.stderr)
        self.assertEqual(got.returncode, code, got.stdout + got.stderr)
        return got.stdout + got.stderr

    def fetch(self):
        with open(self.pkg / "fetch_timing.sh") as fh:
            return self.box("bash", "-s", "fetch", self.where.rpartition("/")[2], stdin=fh)

    def test_1_all(self):
        self.submit()
        for a in ("--hold", "--exclusive", "m3246_g", "gpu", "--gpus-per-node=4", "debug", "00:30:00", "c4timing"):
            self.assertIn(a, self.args)
        self.assertEqual({p.stat().st_mode & 0o077 for p in self.here.rglob("*")}, {0})
        said = self.job()
        self.assertIn(f"torch folder: sha256 of its list of files {listing(self.torch)}\n", said)
        self.assertRegex(said, r"torch.get_num_threads\(\) = \d+ without MKL_DYNAMIC\n")
        doc = json.loads((self.here / "timing/timing.json").read_text())
        self.assertEqual((doc["schema"], doc["threads"]), ("smooth-c4-timing/1", 32))
        self.assertTrue(doc["seconds"] > 0)
        if REAL:
            self.assertEqual((doc["layers"], doc["width"], doc["epochs"], doc["batch_size"]), (3, 128, 20, 4096))
        out = self.fetch()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn('"schema": "smooth-c4-timing/1"', out.stdout)
        for text in (said, out.stdout, out.stderr):
            self.assertNotRegex(text, "(?i)loss|frac_clipped|weight")
        self.assertFalse(list(self.here.rglob("__pycache__")) + list(self.here.rglob("*.np[yz]")))
        print("files and folders", sum(1 for _ in self.here.rglob("*")), "| the fit was", "real" if REAL else "a stand-in")
        self.submit(ok=False)                                  # the root is there: a second submit is refused
        self.assertIn("it runs once", self.job(2))

    def test_2_another_torch_folder_stops_it(self):
        self.submit()
        p = self.torch / "one-more"
        self.addCleanup(p.unlink)
        p.write_text("x\n")
        self.assertIn("STOP the torch folder is not the installed one", self.job(2))
        self.assertFalse((self.here / "timing/timing.json").exists())

    def test_2b_a_link_in_the_torch_folder_stops_it(self):
        self.submit()
        p = self.torch / "link"
        self.addCleanup(p.unlink)
        p.symlink_to("a b")
        self.assertIn("neither a file nor a folder", self.job(2))
        self.assertFalse((self.here / "timing/timing.json").exists())

    def test_3_no_torch_folder(self):
        self.submit()
        self.torch.rename(self.torch.with_name("away"))
        self.addCleanup(lambda: self.torch.with_name("away").rename(self.torch))
        self.assertIn("torch is not installed", self.job(2))

    def test_4_a_changed_file_and_too_few_cpus(self):
        self.submit()
        self.say(nproc=31)
        self.assertIn("may use 31 CPUs, not 32", self.job(2))
        self.say(nproc=128)
        with open(self.here / "timing.args", "a") as fh:
            fh.write("#\n")
        self.assertIn("a sent file changed", self.job(2))

    def test_7_another_version(self):
        self.submit()
        job = self.here / "job.sh"
        old = sha(job)
        tg.subst(job, ("mpmath 1.3.0", "mpmath 1.3.1"))
        tg.subst(self.here / "sent.sha256", (old, sha(job)))
        self.assertIn("STOP the torch folder does not have torch", self.job(2))

    @unittest.skipIf(REAL, "with the stand-in for torch")
    def test_5_threads(self):
        self.submit()
        self.assertIn("= 32 without MKL_DYNAMIC\n", self.job())
        self.assertIsNone(json.loads((self.here / "timing/timing.json").read_text())["mkl"])
        shutil.rmtree(self.here / "timing")
        self.say(mode="dynamic")
        self.assertIn("= 5 without MKL_DYNAMIC\ntorch.get_num_threads() = 32 with MKL_DYNAMIC=FALSE\n", self.job())
        self.assertEqual(json.loads((self.here / "timing/timing.json").read_text())["mkl"], "FALSE")
        shutil.rmtree(self.here / "timing")
        self.say(mode="never")
        self.assertIn("STOP torch uses 5 threads, not 32: to the director", self.job(2))

    @unittest.skipIf(REAL, "with the stand-in for the fit")
    def test_6_no_time_a_refusal_and_no_file(self):
        self.submit()
        self.say(left=66, fit="SLEEP")
        self.assertRegex(self.job(124), r"the timing program starts 2\S+Z;[^\n]*\n(.*\n)*cut off by the time limit 2\S+Z, while reading the inputs or in the fit\n")
        self.assertEqual(self.fetch().returncode, 3)           # there is no timing.json, and the fetch says so
        shutil.rmtree(self.here / "timing")
        self.say(left=1700, fit="REFUSE")
        self.job(4)
        self.assertIn('"refused": true', self.fetch().stdout)
        shutil.rmtree(self.here / "timing")
        self.say(fit="NOTHING")
        self.assertIn("STOP no timing.json", self.job(3))


class Files(unittest.TestCase):
    def test_the_programs_own_tests(self):
        """No hosted check names these files."""
        for name in ("test_smooth_c4_timing.py", "test_smooth_rest.py"):
            got = subprocess.run([sys.executable, "-B", name], cwd=tg.REPO / "nd-unfolding", capture_output=True, text=True)
            self.assertEqual(got.returncode, 0, name + got.stderr[-3000:])
            self.assertRegex(got.stderr, r"(?m)^Ran [1-9][0-9]* tests")

    def test_the_launcher_is_purity139s(self):
        old = (PKG.parent / "purity139-20261222/connect_purity139.sh").read_text().splitlines()
        new = (PKG / "connect_timing.sh").read_text().splitlines()
        self.assertEqual(len(old), len(new))
        self.assertLessEqual(sum(n != o.replace("purity139", "c4timing") for o, n in zip(old, new)), 11)

    def test_the_sent_files_are_the_repositorys(self):
        """The submit script is private, so --check can't run everywhere: what it carried, and the launcher's pins, are compared here."""
        listed = lambda n: dict(line.split("  ")[::-1] for line in (PKG / n).read_text().splitlines())  # noqa: E731
        sent, configs = listed("SENT.sha256"), listed("C4-CONFIGS.sha256")
        for name, want in sent.items():
            if not name.startswith("config/"):
                self.assertEqual(sha(tg.REPO / name[5:] if name.startswith("repo/") else PKG / name), want, name)
        self.assertEqual({n: h for n, h in sent.items() if n.startswith("config/")}, {"config/c4_h3_w128.json": configs["c4_h3_w128.json"]})
        self.assertIn("repo/2d-unfolding/mlp_refine.py", sent)
        con = (PKG / "connect_timing.sh").read_text()
        self.assertIn(f"SL_SHA={(PKG / 'SUBMIT-timing.sha256').read_text().split()[0]}\n", con)
        self.assertIn(f"SF_SHA={sha(PKG / 'fetch_timing.sh')}\n", con)

    def test_the_configurations_are_not_in_the_repository(self):
        self.assertFalse(list(PKG.glob("submit_[!t]*.sh")) + list(PKG.glob("**/submit_timing.sh")) + list(PKG.glob("**/c4_*.json")))


if __name__ == "__main__":
    unittest.main()
