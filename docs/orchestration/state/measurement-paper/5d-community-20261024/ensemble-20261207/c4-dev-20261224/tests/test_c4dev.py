"""C4's development launch, rehearsed here (no NERSC, no real event; needs bwrap, numpy and scipy).

    python3 -B tests/test_c4dev.py [-v]

The submit scripts, the job, smooth_rest.py and, in the smoke, both programs of the rows are the real ones, at the real paths: bwrap gives this
test its own /pscratch and /global. Made up: the inputs, so their pins too, in a copy of the repository. Stand-ins: Slurm, conda, iris, lfs,
LightGBM, the number of CPUs and the torch folder. If this Python has torch, the smoke's three fits run with it; otherwise, and always in the main
stage, a small program writes the products and loss files. Lanes: 2 here."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import unittest.mock
from importlib.metadata import version
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("test_gate_job", PKG.parent / "freeze-gate-20261223/tests/test_gate_job.py")
tg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tg)
sha = tg.sha
sys.path.insert(0, str(PKG))
import records  # noqa: E402

REAL = importlib.util.find_spec("torch") is not None
TORCH = "global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311"
FAKE_TORCH = '''__version__ = "2.16.0+cpu"
import os
def get_num_threads(): return int(open("/pscratch/threads").read().split()[os.environ.get("MKL_DYNAMIC") == "FALSE"])
'''

STUBS = {
    **tg.STUBS, "nproc": 'cat /pscratch/nproc',
    "iris": "echo 'm3246_g a b 10.0 900.0'",
    "squeue": '[ "$1" = --me ] && exit 0\ndate -d "+$(cat /pscratch/left) seconds" +%Y-%m-%dT%H:%M:%S',
    "scontrol": '[ "$1" = release ] && exit 0\n[ "$2" = hostnames ] && { echo "$3" | tr , "\\n"; exit 0; }\n'
                'a=($(cat /pscratch/sbatch.args)); g() { local i; for i in "${!a[@]}"; do [ "${a[$i]}" = "$1" ] && echo "${a[$((i + 1))]}"; done; }\n'
                'echo "JobId=4242 JobName=$(g -J) Account=$(g -A) QOS=gpu_$(g -q) JobState=PENDING Reason=JobHeldUser TimeLimit=$(g -t) NumNodes=$(g -N) Features=gpu&a100 x"',
    "srun": 'while [[ $1 == --* ]]; do echo "$1" >> /pscratch/srun.args; shift; done\nexec "$@"',
    # Two lanes take a row by mkdir, so only one may succeed. On GitHub's Ubuntu 26.04 its mkdir (uutils 0.10.0) told both so in 69 of 1500 pairs,
    # GNU's in none (README, "A row that ran twice on GitHub").
    "mkdir": '[ "$1" = --version ] && [ -e /pscratch/uutils ] && { echo "mkdir (uutils coreutils) 0.8.0"; exit; }\n'
             'p=/usr/bin/gnumkdir; [ -x "$p" ] || p=/usr/bin/mkdir; exec "$p" "$@"',
}
FAKE = '''import json, sys
import numpy as np
import hashlib, os, pathlib, time
a = sys.argv
out = pathlib.Path(a[a.index("--out") + 1])
print("refined_over_signed 0.5")
c4, mode = "/B0/" not in str(out), open("/pscratch/fake").read()
assert (os.environ.get("PYTHONPATH") or None) == ("/global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311" if c4 else None)
assert os.environ.get("MKL_DYNAMIC", "") == (open("/pscratch/dynamic").read().strip() if c4 else "")
if "h3_w128/k1" in str(out) and out.name.endswith("700003.npz"):
    sys.stderr.write("Traceback (most recent call last):\\n__main__.SmoothRefusal: Non-finite minibatch loss encountered during training.\\n"); sys.exit(1)
if "BREAK" in mode and "h2_w64/k1" in str(out) and out.name.endswith("700009.npz"):
    sys.stderr.write("MemoryError\\n"); sys.exit(1)
if "SLEEP" in mode: time.sleep(60)
out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "xb") as fh:
    np.savez(fh, xsec_flat=np.ones(3), meta="{}")
if c4:
    if "HALF" in mode:
        pathlib.Path(f"{out}.loss.json.partial-x").write_text("0.6931"); time.sleep(60)
    h = lambda q: hashlib.sha256(pathlib.Path(q).read_bytes()).hexdigest()
    nd = pathlib.Path(__file__).resolve().parent
    if "NOLOSS" not in mode:
        pathlib.Path(f"{out}.loss.json").write_text(json.dumps({"schema": "smooth-c4-loss/1", "epoch_loss": [0.6931] * 20, "rows_per_epoch": 5000, "minibatches_per_epoch": 2,
            "product_sha256": h(out), "config_sha256": a[a.index("--config") + 1].rpartition(":")[2],
            "code_sha256": {"mlp_refine.py": h(nd.parent / "2d-unfolding/mlp_refine.py"), "smooth_c4_row.py": h(__file__)}}))
'''


@unittest.skipUnless(shutil.which("bwrap") and Path("/usr/bin/time").exists(), "needs bwrap and /usr/bin/time: run it on the fleet VM")
class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = Path(tempfile.mkdtemp(prefix="c4dev-", dir="/dev/shm")).resolve()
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
        cls.stub = next((cls.root / tg.ENVP / "lib").glob("python3*/site-packages")) / "ROOT.py"
        cls.stub.write_text("class _Any:\n    def __getattr__(self, n): return _Any()\n    def __call__(self, *a, **k): return _Any()\n"
                            "def __getattr__(n): return _Any()\n")
        python = Path(sys.base_prefix).resolve()               # the box has /usr, /home and /Users; on GitHub's machine Python is in /opt
        more = [] if python.parts[1] in ("usr", "home", "Users") else ["--ro-bind", python, python]
        cls.box = lambda self, *cmd, stdin=None: gate.box(self, *more, *cmd, stdin=stdin)
        import scipy
        ver = f"python {sys.version.split()[0]} numpy {np.__version__}"
        tg.subst(cls.pkg / "job.sh", ("python 3.11.14 numpy 1.26.4", ver), ("scipy 1.16.3 ", f"scipy {scipy.__version__} "))
        cls.torch = cls.root / TORCH
        cls.torch.mkdir(parents=True)
        (cls.torch / "a b").write_text("a name with a space\n")
        if not REAL:
            for n, v in (("sympy", "1.14.0"), ("mpmath", "1.3.0")):
                (cls.torch / f"{n}-{v}.dist-info").mkdir()
                (cls.torch / f"{n}-{v}.dist-info/METADATA").write_text(f"Name: {n}\nVersion: {v}\n")
            (cls.torch / "torch.py").write_text(FAKE_TORCH)
            cls.fake(cls.repo / "nd-unfolding/smooth_c4_row.py")
        want = f"torch {version('torch')} sympy {version('sympy')} mpmath {version('mpmath')}" if REAL else "torch 2.16.0+cpu sympy 1.14.0 mpmath 1.3.0"
        files = sorted(str(q.relative_to(cls.torch)) for q in cls.torch.rglob("*") if q.is_file())
        listing = hashlib.sha256("".join(f"{sha(cls.torch / q)}  {q}\n" for q in files).encode()).hexdigest()
        tg.subst(cls.pkg / "job.sh", (re.search(r"TORCH_LIST=(\w{64})", (cls.pkg / "job.sh").read_text())[1], listing),
                 ("torch 2.16.0+cpu sympy 1.14.0 mpmath 1.3.0", want))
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
        cls.make("smoke")

    @staticmethod
    def fake(p):
        real, main, _ = p.read_text().rpartition('if __name__ == "__main__":\n')          # smooth_rest.py imports the real module
        p.write_text(real + main + textwrap.indent(FAKE, "    "))

    @classmethod
    def make(cls, stage, *more):
        got = subprocess.run([sys.executable, "-B", cls.pkg / "mk_c4dev.py", "--private", cls.private, stage, *more], capture_output=True, text=True)
        assert got.returncode == 0, got.stdout + got.stderr
        again = subprocess.run([sys.executable, "-B", cls.pkg / "mk_c4dev.py", "--private", cls.private, stage, *more, "--check"], capture_output=True, text=True)
        assert again.returncode == 0, again.stdout

    def setUp(self):
        self.say(nproc=128, left=3500, fake="", threads="32 32", dynamic="")
        self.addCleanup(lambda: shutil.rmtree(self.here, ignore_errors=True))

    def say(self, **files):
        for k, v in files.items():
            (self.root / "pscratch" / k).write_text(f"{v}\n")

    def submit(self, stage, ok=True):
        with open(self.private / f"submit_{stage}.sh") as fh:
            got = self.box("bash", "-s", "submit", stdin=fh)
        self.assertEqual(got.returncode, 0 if ok else 2, got.stdout[-1500:] + got.stderr[-1500:])
        if ok:
            self.assertIn(f"SUBMITTED job=4242 PW={self.where} stage={stage}", got.stdout)
            self.args = (self.root / "pscratch/sbatch.args").read_text().split("\n")
        return got.stdout

    def job(self, stage, lanes=None):
        a = self.args[self.args.index(f"{self.where}/job.sh"):][:7]
        self.assertEqual(a[2:4], [stage, "job"])
        if lanes:
            a[4] = str(lanes)
        a[5], hosts = "2", "h1,h2"                             # two nodes here, one step each
        if stage == "smoke":
            a[5], hosts = "1", "h1"
        got = self.box("env", "SLURM_JOB_ID=4242", f"SLURM_JOB_NODELIST={hosts}", "bash", *a)
        (self.here / f"logs/{stage}-4242.out").write_text(got.stdout)
        (self.here / f"logs/{stage}-4242.err").write_text(got.stderr)
        return got

    def rows_said(self, stage):
        """What each row left behind, for a failure's message: these are made-up runs, so all of it may be shown."""
        out = []
        for r in sorted((self.here / stage / "rows").glob("*")):
            out.append(f"-- {r.name}: " + "; ".join(f"{q.name}=[{q.read_text(errors='replace').strip()[-1500:]}]" for q in sorted(r.iterdir())))
        out += [f"-- {q.relative_to(self.here)}: {q.stat().st_size} bytes, written {q.stat().st_mtime:.3f}" for q in sorted((self.here / "dev").rglob("*")) if q.is_file()]
        v = os.statvfs("/dev/shm")
        return "\n".join([f"-- /dev/shm now: {v.f_bavail * v.f_frsize >> 20} of {v.f_blocks * v.f_frsize >> 20} MiB and {v.f_favail} of {v.f_files} inodes free", *out[:12]])

    def fetch(self, stage):
        with open(self.pkg / f"fetch_{stage}.sh") as fh:
            return self.box("bash", "-s", "fetch", self.where.rpartition("/")[2], stdin=fh)

    def records(self, stage):
        return json.loads((self.here / stage / "records.json").read_text())

    def test_1_smoke(self):
        self.submit("smoke")
        for a in ("--hold", "--exclusive", "m3246_g", "gpu", "--gpus-per-node=4", "regular", "01:00:00", "4", "c4dev_smoke"):
            self.assertIn(a, self.args)
        self.assertEqual({p.stat().st_mode & 0o077 for p in self.here.rglob("*")}, {0})
        got = self.job("smoke", lanes=2)
        said = {p.parent.name: p.read_text()[-600:] for p in self.here.glob("smoke/rows/*/stderr")}
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr + json.dumps(said, indent=1))
        self.assertIn("CONFIGURATIONS the same, bit for bit", got.stdout)
        rec = self.records("smoke")
        self.assertEqual([r.split("_k1")[0] for r in sorted(rec["rows"])], ["B0", "h2_w128", "h3_w128", "h3_w32"])
        for r, d in rec["rows"].items():
            self.assertEqual((d["exit_code"], d["result"], d["cpus"].split()[1]), (0, "product", "128"))
            self.assertTrue(d["peak_gib"] > 0 and not d["half"], d)
        self.assertRegex(rec["software"], r"torch \S+ sympy 1\.\S+ mpmath \S+ threads 32 MKL_DYNAMIC (not set|FALSE); sha256 of the torch folder's list of files [0-9a-f]{64}$")
        self.assertEqual({p.parents[1].name: p.stat().st_mode & 0o777 for p in self.here.glob("dev/*/k1/*.loss.json")}, dict.fromkeys(("h3_w128", "h2_w128", "h3_w32"), 0o600))
        print("the smoke's fits were", "real" if REAL else "a stand-in's")
        out = self.fetch("smoke")
        self.assertEqual(out.returncode, 0, out.stdout[-1500:] + out.stderr)
        self.assertIn("refined_over_signed", (self.here / "smoke/rows/h3_w128_k1_s700000/stdout").read_text())
        for text in (got.stdout, got.stderr, out.stdout, out.stderr):
            self.assertNotRegex(text, "refined_over_signed|epoch_loss")
        self.assertIn("4 products, 3 loss files, 0 refusals", out.stdout)
        self.assertFalse(list(self.here.rglob("__pycache__")))
        self.submit("smoke", ok=False)                         # the root is there: a second smoke is refused

    def smoke_done(self):
        """The smoke's end state, with the small program in place of the two real ones from here on."""
        self.submit("smoke")
        for n in ("smooth_c4_row.py", "s5e_candidate.py"):
            p = self.here / "repo/nd-unfolding" / n
            old = sha(p)
            self.fake(p)
            tg.subst(self.here / "sent.sha256", (old, sha(p)))
        self.here.joinpath("manifests.args").chmod(0o600)
        job = self.here / "job.sh"
        old = sha(job)
        tg.subst(job, ('if [ "$STAGE" = smoke ]; then   # the six', 'if false; then   # the six'))   # the small program can't make configurations
        tg.subst(self.here / "sent.sha256", (old, sha(job)))
        got = self.job("smoke", lanes=2)
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr + self.rows_said("smoke"))
        rec = self.here / "smoke/records.json"
        doc = json.loads(rec.read_text())
        for r, d in doc["rows"].items():
            d.update(seconds=400 if r.startswith("h3_w128") else 130, peak_gib=20.0)
        doc["node_hours"] = 0.3
        rec.write_text(json.dumps(doc))
        shutil.copy(rec, self.top / "rec.json")
        main = ["main", "--records", self.top / "rec.json", "--nodes", "3", "--time"]
        for bad, why in (([*main, "01:00:00"], None), ([*main, "02:00:00", "--used", "0.2"], "less than the smoke alone"), ([*main, "02:00:00", "--used", "2.1"], "over 8"),
                         ([*main[:4], "1", "--time", "01:00:00"], "not all 136 rows can start"), (["smoke", "--used", "1"], "--used also to main"),
                         ([*main, "02:00:00", "--earlier", self.top / "rec.json", "--used", "0.5"], "belong to a redo")):
            if why:
                with self.assertRaisesRegex(AssertionError, why):
                    self.make(*bad)
            else:
                self.make(*bad)
        self.make(*main[:4], "1", "--time", "01:00:00", "--ruled", "a test")
        self.assertIn("\n# limit 8 node-hours; ruled by: a test\n", (self.private / "submit_main.sh").read_text())
        self.make(*main, "02:00:00", "--used", "0.8")          # a second smoke: the first one's hours count
        self.make(*main, "02:00:00")

    def test_2_main_redo_products(self):
        self.smoke_done()
        self.say(uutils="")                                    # a mkdir that isn't GNU's: nothing is submitted
        said = self.submit("main", ok=False)
        self.assertIn("mkdir on this login node: mkdir (uutils coreutils) 0.8.0\nSTOP mkdir is not GNU's", said)
        self.assertFalse((self.here / "main.jobid").exists())
        (self.root / "pscratch/uutils").unlink()
        self.assertRegex(self.submit("main"), r"mkdir on this login node: mkdir \(GNU coreutils\) [0-9.]+\n")
        for a in ("3", "regular", "02:00:00", "8", "1400,1400,455,455,455,455,455"):
            self.assertIn(a, self.args)
        self.say(left=459)                                    # time for a few rows only, and for none of the slowest class
        got = self.job("main", lanes=1)
        rec = self.records("main")
        done = [r for r, d in rec["rows"].items() if d.get("result")]
        self.assertEqual((got.returncode, len(rec["rows"]), rec["stop"], (self.here / "k1").exists()), (1, 136, [], False), got.stdout)
        self.assertTrue(0 < len(done) < 136 and not any(r.startswith(("h3_w128", "h3_w64")) for r in done), done)
        self.assertEqual(self.fetch("main").returncode, 0)
        with open(self.pkg / "connect_main.sh") as fh:
            self.assertIn("fetch_main.sh", fh.read())
        self.submit("main", ok=False)                          # a stage is submitted once
        self.make("products")
        self.assertEqual(self.fetch("products").returncode, 3)
        shutil.copy(self.here / "main/records.json", self.top / "main.json")
        base = ["redo1", "--records", self.top / "rec.json", "--earlier", self.top / "main.json", "--nodes", "2", "--time", "01:30:00", "--used"]
        for bad in ([*base, "5.1"], base[:-1], [*base, "2.5", "--lanes", "9"], [*base[:3], *base[5:], "2.5"], [*base, "5.1", "--budget", "9"], [*base, "2.5", "--aside", "a test"]):   # over the budget, or not said
            with self.assertRaises(AssertionError):
                self.make(*bad)
        doc = json.loads((self.top / "main.json").read_text())
        for change, lanes in (({"peak_gib": 27.0}, "7"), ({"peak_gib": 20.0}, "8")):         # the largest peak of any stage counts
            doc["rows"][done[0]].update(change)
            (self.here / "main/records.json").write_text(json.dumps(doc))
            shutil.copy(self.here / "main/records.json", self.top / "main.json")
            self.make(*base, "2.5")
            self.assertIn(f"LANES={lanes};", (self.private / "submit_redo1.sh").read_text())
        self.make(*base, "5.1", "--budget", "9", "--ruled", "a test")
        self.assertIn("\n# limit 9 node-hours; ruled by: a test\n", (self.private / "submit_redo1.sh").read_text())
        doc["stop"] = ["the step on h1 failed with 137"]
        (self.top / "stop.json").write_text(json.dumps(doc))
        stopped = [*base[:4], self.top / "stop.json", *base[5:], "2.5"]
        with self.assertRaisesRegex(AssertionError, "to the director and tier3-design"):
            self.make(*stopped)
        with self.assertRaisesRegex(AssertionError, "not all"):
            self.make(*stopped, "--cleared", "a test", "--lanes", "5")
        self.make(*stopped, "--cleared", "a test", "--lanes", "5", "--ruled", "a test")
        self.assertIn("LANES=5;", (self.private / "submit_redo1.sh").read_text())
        self.make(*base, "2.5")
        self.submit("redo1")
        self.assertEqual(self.args[self.args.index("-N") + 1], "2")
        self.say(left=3500)
        got = self.job("redo1", lanes=2)
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
        self.assertIn("K1 COMPLETE: 140 rows, 259 files", got.stdout)
        self.assertEqual(len(self.records("redo1")["rows"]), 136 - len(done))
        # the same end again without the list, as if the job had been cut off just before it: nothing runs, the list is the same
        full = (self.here / "k1/SHA256SUMS").read_bytes()
        # the fetches' outputs, as they come home: no row to clear
        outs = [self.top / f"fetched-{s}" for s in ("smoke", "main", "redo1")]
        for p in outs:
            p.write_text(self.fetch(p.name[8:]).stdout)
        check = lambda *a: subprocess.run([sys.executable, "-I", "-B", self.pkg / "exit_codes.py", *a], capture_output=True, text=True)  # noqa: E731
        self.assertEqual((check(*outs).returncode, check(*outs[:2]).returncode), (0, 1), check(*outs).stdout)
        shutil.rmtree(self.here / "k1")
        shutil.move(self.here / "redo1", self.here / "first")
        got = self.job("redo1", lanes=2)
        self.assertEqual((got.returncode, "0 rows to run" in got.stdout, list((self.here / "redo1/rows").iterdir())), (0, True, []), got.stdout + got.stderr)
        self.assertEqual((self.here / "k1/SHA256SUMS").read_bytes(), full)
        shutil.rmtree(self.here / "redo1")
        shutil.move(self.here / "first", self.here / "redo1")
        hosts = [p.read_text() for p in self.here.glob("*/rows/*/start")]
        self.assertEqual(len(hosts), 140)                      # every row ran once
        # the list is what smooth_rest.py's own check of the products takes, with the refusal it must recognise
        import smooth_rest
        sd = smooth_rest.Development("C4").sd
        home = self.top / "home"
        shutil.rmtree(home, ignore_errors=True)
        home.mkdir()
        (self.root / "pscratch/get").write_text(f"bash -s fetch {self.where.rpartition('/')[2]} > /pscratch/k1.tar\n")
        with open(self.pkg / "fetch_products.sh") as fh:
            tar = self.box("bash", "-c", (self.root / "pscratch/get").read_text(), stdin=fh)
        self.assertEqual(tar.returncode, 0, tar.stderr)
        self.assertIn("tar_rc=0", tar.stderr)
        subprocess.run(["tar", "-xf", self.root / "pscratch/k1.tar", "-C", home], check=True)
        shutil.move(home / "k1/SHA256SUMS", home / "SHA256SUMS")
        with unittest.mock.patch.object(sd, "_ND", self.here / "repo/nd-unfolding"):
            files, refused = sd.k1_products_check(home, sha(home / "SHA256SUMS"), (self.pkg / "queue/queue.tsv").read_bytes(), self.where)
        self.assertEqual((len(files), list(refused)), (139, ["h3_w128_k1_s700003"]))
        print("files and folders", sum(1 for _ in self.here.rglob("*")))

    def test_3_a_failed_row_stops_the_rest(self):
        self.smoke_done()
        self.submit("main")
        self.say(fake="BREAK")
        got = self.job("main", lanes=2)
        self.assertEqual(got.returncode, 3, got.stdout)
        rec = self.records("main")
        self.assertEqual(rec["stop"], ["row h2_w64_k1_s700009 ended with 1 and no result"])
        self.assertTrue(sum(not d["started"] for d in rec["rows"].values()) > 20)
        self.assertIn("MemoryError", self.fetch("main").stdout)

    def test_8_the_time_ends(self):
        """Rows still running two minutes before the limit are ended, and the records are written; that is no STOP."""
        self.smoke_done()
        self.submit("main")
        self.args[self.args.index(f"{self.where}/job.sh") + 6] = "1,1,1,1,1,1,1"             # no reserve: rows start until the end
        self.say(fake="SLEEP", left=132)
        got = self.job("main", lanes=2)
        rec = self.records("main")
        self.assertEqual((got.returncode, rec["stop"]), (1, []), got.stdout + got.stderr)
        self.assertEqual(sum(d["started"] for d in rec["rows"].values()), 5)               # two lanes on each of two nodes, and one more after the refusal, which ends at once
        self.assertIn("4 were cut off or failed", got.stdout)
        cut = [d["seconds"] for d in rec["rows"].values() if d.get("cut_off")]
        self.assertTrue(len(cut) == 4 and min(cut) > 0, cut)                               # the time so far, for a redo's reserve

    def test_8b_cut_off_between_product_and_loss(self):
        """Such a row has no result. Nothing runs until its files are set aside, which needs a named permission; they are moved, not deleted."""
        self.smoke_done()
        self.submit("main")
        self.args[self.args.index(f"{self.where}/job.sh") + 6] = "1,1,1,1,1,1,1"
        self.say(fake="HALF", left=132)
        got = self.job("main", lanes=1)
        rec = self.records("main")
        half = sorted(r for r, d in rec["rows"].items() if d.get("half"))
        self.assertEqual((got.returncode, rec["stop"], half), (1, [], ["h3_w128_k1_s700001", "h3_w128_k1_s700002"]), got.stdout + got.stderr)
        self.assertFalse(any(rec["rows"][r]["result"] for r in half))
        self.assertIn(f"TO THE DIRECTOR AND tier3-design: a product without its loss file: {' '.join(half)}\n", got.stdout)
        self.assertNotIn("0.6931", got.stdout + self.fetch("main").stdout)
        with self.assertRaisesRegex(SystemExit, "STOP to the director .*: h3_w128_k1_s700001 h3_w128_k1_s700002"), \
                unittest.mock.patch.object(records, "rows", lambda p, real=records.rows: [(r, str(self.root) + q) for r, q in real(p)]):
            records.todo(self.here, "main", "1,1,1,1,1,1,1")
        shutil.copy(self.here / "main/records.json", self.top / "main.json")
        redo = ["redo1", "--records", self.top / "rec.json", "--earlier", self.top / "main.json", "--nodes", "2", "--time", "01:30:00", "--used", "2.5"]
        with self.assertRaisesRegex(AssertionError, "then --aside: a product without its loss file: h3_w128_k1_s700001 "):
            self.make(*redo)
        self.make(*redo, "--aside", "a test")
        old = {q.name: q.read_bytes() for q in (self.here / "dev/h3_w128/k1").iterdir()}
        loss = self.here / "dev/h3_w128/k1/nominal_a0_s700001.npz.loss.json"
        loss.touch()                                           # a complete result is never moved
        self.assertIn("is not a product without its loss file", self.submit("redo1", ok=False))
        loss.unlink()
        said = self.submit("redo1")
        self.assertIn("set aside: aside/main/h3_w128_k1_s700002\n", said)
        for r in half:
            n = f"nominal_a0_s{r[-6:]}.npz"
            self.assertEqual({q.name: q.read_bytes() for q in (self.here / "aside/main" / r).iterdir()}, {n: old[n], f"{n}.loss.json.partial-x": old[f"{n}.loss.json.partial-x"]})
        self.assertEqual({q.name for q in (self.here / "dev/h3_w128/k1").iterdir()}, {"nominal_a0_s700000.npz", "nominal_a0_s700000.npz.loss.json"})
        (self.here / "redo1.jobid").unlink()                   # as if sbatch had failed after the move: the submit can be repeated
        self.submit("redo1")
        self.args[self.args.index(f"{self.where}/job.sh") + 6] = "1400" + ",9000" * 6        # only the slowest class starts
        self.say(fake="", left=1500)
        got = self.job("redo1", lanes=1)
        self.assertTrue({self.records("redo1")["rows"][r]["result"] for r in half} == {"product"}, got.stdout + got.stderr)

    def test_3b_a_row_without_a_loss_file_stops_the_rest(self):
        self.smoke_done()
        self.submit("main")
        self.say(fake="NOLOSS")
        got = self.job("main", lanes=1)
        rec = self.records("main")
        self.assertEqual((got.returncode, len(rec["stop"]) in (1, 2)), (3, True), got.stdout)
        self.assertRegex(rec["stop"][0], r"^row h3_w128_k1_s70000[12] ended with 2 and no result$")

    def test_7b_another_torch(self):
        self.submit("smoke")
        for name, make in (("not the installed one", lambda q: q.write_text("x\n")), ("neither a file nor a folder", lambda q: q.symlink_to("a b"))):
            p = self.torch / "one-more"
            make(p)
            got = self.job("smoke", lanes=2)
            p.unlink()
            self.assertEqual((got.returncode, name in got.stdout, list((self.here / "smoke/rows").iterdir())), (2, True, []), got.stdout)
            shutil.rmtree(self.here / "smoke")
        if not REAL:
            self.say(threads="5 5")
            got = self.job("smoke", lanes=2)
            self.assertEqual((got.returncode, "STOP torch uses 5 threads, not 32: to the director" in got.stdout), (2, True), got.stdout)
            shutil.rmtree(self.here / "smoke")
            self.say(threads="5 32", dynamic="FALSE")              # ruling C4-THREADS-1222: then with MKL_DYNAMIC=FALSE, for the networks only
            got = self.job("smoke", lanes=2)
            self.assertEqual(got.returncode, 0, got.stdout + got.stderr + self.rows_said("smoke"))
            self.assertIn("threads 32 MKL_DYNAMIC FALSE;", self.records("smoke")["software"])

    def test_4_too_few_cpus_and_a_changed_file(self):
        self.smoke_done()
        self.submit("main")
        self.say(nproc=31)
        got = self.job("main", lanes=2)
        self.assertEqual((got.returncode, "may use 31 CPUs, not 32" in got.stdout, list((self.here / "main/rows").iterdir())), (3, True, []), got.stdout)
        shutil.rmtree(self.here / "main")
        with open(self.here / "repo/2d-unfolding/spl_refine.py", "a") as fh:
            fh.write("#\n")
        got = self.job("main", lanes=2)
        self.assertEqual((got.returncode, "a sent file changed" in got.stdout), (2, True))
        for p in ("main.jobid", "main"):
            q = self.here / p
            shutil.rmtree(q) if q.is_dir() else q.unlink()
        self.assertIn("a sent file changed", self.submit("main", ok=False))

    def test_5_main_needs_the_smoke_it_was_planned_from(self):
        self.smoke_done()
        with open(self.here / "smoke/records.json", "a") as fh:
            fh.write("\n")
        self.assertIn("not the ones this job was planned from", self.submit("main", ok=False))

    def test_6_other_configurations_stop_the_smoke(self):
        self.submit("smoke")
        p = self.here / "C4-CONFIGS.sha256"
        old = sha(p)
        text = p.read_text()
        p.write_text(("1" if text[0] != "1" else "2") + text[1:])
        tg.subst(self.here / "sent.sha256", (old, sha(p)))
        got = self.job("smoke", lanes=2)
        self.assertEqual((got.returncode, "differs from the sent one" in got.stdout, list((self.here / "smoke/rows").iterdir())), (2, True, []), got.stdout)


    def test_7_no_root(self):
        self.submit("smoke")
        text = self.stub.read_text()
        self.addCleanup(self.stub.write_text, text)
        self.stub.write_text("raise ImportError('libCore.so')\n")
        got = self.job("smoke", lanes=2)
        self.assertEqual((got.returncode, "it needs ROOT" in got.stdout, list((self.here / "smoke/rows").iterdir())), (2, True, []), got.stdout)


class Plan(unittest.TestCase):
    N = records.N_ROWS

    def doc(self, seconds=600, peak=20.0, **more):
        s = seconds if isinstance(seconds, tuple) else (seconds,) * 4
        rows = {f"{g}_k1_x": {"started": True, "cut_off": False, "half": False, "exit_code": 0, "result": "product", "seconds": n, "peak_gib": peak}
                for g, n in zip(records.SMOKE, s)}
        return {"stage": "smoke", "stop": [], "node_hours": 0.3, "rows": rows, **more}

    def test_lanes(self):
        for peak, lanes in ((12, 8), (24.0, 8), (24.01, 7), (32.0, 6), (48.0, 4)):
            self.assertEqual(records.plan(self.doc(100, peak), self.N)["lanes"], lanes)
        with self.assertRaisesRegex(SystemExit, "to the director: a row needs 48.01"):
            records.plan(self.doc(100, 48.01), self.N)

    def test_price(self):
        """39 rows take the time of 3 x 128, 39 that of 2 x 128, 39 that of 3 x 32, and 19 B0's."""
        p = records.plan(self.doc((600, 500, 400, 350)), self.N)                      # 3 x (39 x 1500 + 19 x 350) s / 8 lanes
        self.assertEqual((p["price_node_h"], p["reserve_s"]), (6.79, "2100,2100,1750,1750,1400,1400,1225"))
        self.assertTrue(records.plan(self.doc(543), self.N))   # 7.692 + 0.3
        with self.assertRaisesRegex(SystemExit, "to the director: 8.01 .* more than 8.0"):
            records.plan(self.doc(544), self.N)
        self.assertTrue(records.plan(self.doc(544), self.N, budget=9))

    def test_redo_and_rows_that_can_start(self):
        more = {"stage": "main", "stop": [], "rows": {"h2_w64_y": {"started": True, "result": "product", "peak_gib": 30.0, "seconds": 700}, "h2_w64_z": {"started": False}}}
        p = records.plan(self.doc(600), self.N, [more], 2, used=4.0)
        self.assertEqual((p["rows"], p["lanes"], p["reserve_s"], p["largest_peak_gib"]), (1, 6, ",".join(["2100"] * 7), 30.0))
        more["rows"]["h2_w64_y"]["seconds"] = 1100                # twice a time since the smoke, if that is longer
        self.assertEqual(records.plan(self.doc(600), self.N, [more], 2, used=4.0)["reserve_s"], "2100,2100,2100,2200,2100,2100,2100")
        self.assertEqual(records.plan(self.doc(50), self.N)["reserve_s"], ",".join(["240"] * 7))
        can = lambda sec, **k: (lambda p: ([*p["rows_that_can_start_if_so_many_times_slower"].values()], p["all_can_start"]))(records.plan(self.doc(sec), self.N, budget=99, **k))  # noqa: E731
        # one node, 8 lanes, one hour: 1,380 s of starts, so at 0, 600 and 1200; at 0 and 1200; at 0; at 0
        self.assertEqual(can(600), ([24, 16, 8, 8], False))
        # the two slowest classes can't start at all in one hour; the other 97 do, unless they take 3.5 times as long
        self.assertEqual(can((1800, 100, 100, 100)), ([97, 97, 97, 72], False))
        self.assertEqual(can((540, 480, 420, 364), nodes=3, limit_s=9000)[1], True)
        with self.assertRaisesRegex(SystemExit, "the rule gives 8 lanes"):
            can(600, fewer=9)

    def test_incomplete(self):
        for change in ({"stop": ["x"]}, {"stage": "main"}, {"rows": {}}):
            with self.assertRaisesRegex(SystemExit, "not complete"):
                records.plan({**self.doc(), **change}, self.N)
        for change in ({"result": None}, {"cut_off": True}):
            bad = self.doc()
            bad["rows"]["B0_k1_x"].update(change)
            with self.assertRaisesRegex(SystemExit, "not complete"):
                records.plan(bad, self.N)

    def test_what_is_a_result(self):
        with tempfile.TemporaryDirectory() as d:
            for i, (row, files, want) in enumerate((("h2_w32_k1", ("", ".loss.json"), "product"), ("h2_w32_k1", ("",), "half"), ("h2_w32_k1", (".refused.json",), "refused"),
                                                    ("h2_w32_k1", (), None), ("B0_k1", ("",), "product"), ("B0_k1", ("", ".loss.json"), "STOP"), ("h2_w32_k1", (".loss.json",), "STOP"),
                                                    ("h2_w32_k1", ("", ".refused.json"), "STOP"), ("h2_w32_k1", (".loss.json", ".refused.json"), "STOP"))):
                p = f"{d}/{i}.npz"
                for x in files:
                    Path(p + x).touch()
                if want == "STOP":
                    with self.assertRaisesRegex(SystemExit, "don't belong together"):
                        records.result(row, p)
                else:
                    self.assertEqual(records.result(row, p), want)

    def test_the_numbers_of_rows(self):
        """136 rows: six networks and B0 with 20 seeds each, less the smoke's four. Classes, networks, the smoke and the queue agree."""
        sys.path.insert(0, str(tg.REPO / "nd-unfolding"))
        import mk_c4dev
        self.assertEqual((sum(self.N.values()), records.BUDGET, records.PRICE), (136, 8.0, 3))
        self.assertEqual((sorted(records.ORDER), records.SMOKE), (sorted((*mk_c4dev.sd.NAMES, "B0")), mk_c4dev.sd.SMOKE_CELLS))
        for g, like in records.LIKE.items():                   # clarification 8: the smallest smoke row with at least as many layers and at least the same width
            if g != "B0":
                h, w = (int(x) for x in re.findall(r"\d+", g))
                fits = [s for s in records.SMOKE[:-1] if (lambda a: a[0] >= h and a[1] >= w)([int(x) for x in re.findall(r"\d+", s)])]
                self.assertEqual(like, min(fits, key=lambda s: int(re.findall(r"\d+", s)[1]) * 10 + int(s[1])), g)
        self.assertEqual({g: [records.group(r) for r, _ in records.rows(PKG / "queue/queue.tsv")].count(g) for g in records.ORDER}, dict.fromkeys(records.ORDER, 20))
        self.assertEqual([records.group(f"{g}_k1_s700000") for g in records.ORDER], list(records.ORDER))

    def test_the_programs_own_tests(self):
        """No hosted check names these files."""
        for name in ("test_smooth_rest.py", "test_smooth_dev.py", "test_smooth_select.py", "test_smooth_c4_timing.py"):
            got = subprocess.run([sys.executable, "-B", name], cwd=tg.REPO / "nd-unfolding", capture_output=True, text=True)
            self.assertEqual(got.returncode, 0, name + got.stderr[-3000:])
            self.assertRegex(got.stderr, r"(?m)^Ran [1-9][0-9]* tests")

    def test_launchers_are_purity139s(self):
        old = (PKG.parent / "purity139-20261222/connect_purity139.sh").read_text().splitlines()
        for p in PKG.glob("connect_*.sh"):
            new = p.read_text().splitlines()
            self.assertEqual(len(old), len(new))
            self.assertLessEqual(sum(n != o.replace("purity139", "c4dev") for o, n in zip(old, new)), 11, p.name)

    def test_the_sent_files_are_the_repositorys(self):
        """The submit script is private, so --check can't run everywhere: what it carried, and the launchers' pins, are compared here."""
        listed = lambda n: dict(line.split("  ")[::-1] for line in (PKG / n).read_text().splitlines())  # noqa: E731
        sent, configs = listed("SENT.sha256"), listed("C4-CONFIGS.sha256")
        for name, want in sent.items():
            if not name.startswith("config/"):
                self.assertEqual(sha(tg.REPO / name[5:] if name.startswith("repo/") else PKG / name), want, name)
        self.assertEqual({n[7:]: h for n, h in sent.items() if n.startswith("config/") and n != "config/prep.json"}, configs)
        self.assertIn(sent["config/prep.json"], (PKG / "README.md").read_text())
        for con_ in PKG.glob("connect_*.sh"):
            stage, con = con_.stem[8:], con_.read_text()
            self.assertIn(f"SL_SHA={(PKG / f'SUBMIT-{stage}.sha256').read_text().split()[0]}\n", con)
            self.assertIn(f"SF_SHA={sha(PKG / f'fetch_{stage}.sh')}\n", con)

    def test_the_configurations_are_not_in_the_repository(self):
        for p in PKG.rglob("*"):
            if p.is_file() and p != Path(__file__) and "__pycache__" not in p.parts:
                self.assertNotIn("mean_sha256", p.read_text())
        self.assertFalse(list(PKG.glob("submit_[!t]*.sh")) + list(PKG.glob("**/c4_*.json")))


if __name__ == "__main__":
    unittest.main()
