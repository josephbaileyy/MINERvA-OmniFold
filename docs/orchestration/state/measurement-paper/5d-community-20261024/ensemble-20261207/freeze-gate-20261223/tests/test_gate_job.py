"""The freeze gate's package, rehearsed here (no NERSC, no real event; needs bwrap, numpy, scipy and torch).

    python3 -B tests/test_gate_job.py [-v]          with a Python that has torch

The files submit_remote.sh writes, the job, both programs, the runners behind them and the checker are the real ones, at the real paths:
bwrap gives this test its own /pscratch and /global. Made up: the inputs, so their pins too, in a copy of the repository. Stand-ins:
Slurm, conda, iris, lfs and LightGBM. The steps run one after another here, not at once."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
REL = PKG.relative_to(REPO)
SENT_AT = "eb118729e8fad9e73b285cf49e9a31b9f131e084"      # the commit whose files the gate's job 63742593 got
P = "pscratch/sd/j/josephrb"
ENVP = "global/homes/j/josephrb/.conda/envs/root_6_28"
CONDA = "global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda"
STAGE = f"{P}/ensemble-stage-20261208"
LIGHTGBM = '''
import numpy as np
__version__ = "4.6.0"
class LGBMClassifier:
    def __init__(self, **k): self.k = k
    def get_params(self, deep=True): return dict(self.k)
    def set_params(self, **k): self.k.update(k); return self
    def fit(self, x, y, sample_weight=None): self.p = float(np.average(y, weights=sample_weight)); return self
    def predict_proba(self, x): p = np.clip(self.p + 1e-3 * np.tanh(np.asarray(x, float)[:, 0]), 0.01, 0.99); return np.column_stack([1 - p, p])
class LGBMRegressor(LGBMClassifier):
    def predict(self, x): return np.full(len(x), self.p)
'''
STUBS = {
    "squeue": "true", "sacct": "echo '1|other|COMPLETED'", "iris": "echo 'm5425 a b 10.0 900.0'",
    "lfs": "echo '/pscratch 100 99999999 99999999 - 5 9999999 9999999 -'",
    "sbatch": 'printf "%s\\n" "$@" > /pscratch/sbatch.args; echo 4242',
    "scontrol": '[ "$1" = release ] && { echo released > /pscratch/released; exit 0; }\n'
                'echo "JobId=4242 JobName=freezegate Account=m5425 QOS=debug JobState=PENDING Reason=JobHeldUser TimeLimit=00:30:00 NumNodes=1 x"',
    "srun": 'while [[ $1 == --* ]]; do echo "$1" >> /pscratch/srun.args; shift; done\nexec 9> /pscratch/lock; flock 9; exec "$@"',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def subst(path, *edits):
    text = path.read_text()
    for a, b in edits:
        assert text.count(a) >= 1, (path.name, a)
        text = text.replace(a, b)
    path.write_text(text)


def sent_file(commit, path):
    """The sha256 of a repository file as that commit has it. No git or no such commit: an error, not a skip."""
    return hashlib.sha256(subprocess.run(["git", "--no-replace-objects", "-C", REPO, "show", f"{commit}:{path}"], capture_output=True, check=True).stdout).hexdigest()


@unittest.skipUnless(shutil.which("bwrap") and importlib.util.find_spec("torch"), "needs bwrap and torch: run it on the fleet VM")
class Job(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = Path(tempfile.mkdtemp(prefix="gate-", dir="/dev/shm")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.top)
        cls.repo = cls.top / "repo"
        for d in ("nd-unfolding", "2d-unfolding", "docs"):
            shutil.copytree(REPO / d, cls.repo / d, ignore=shutil.ignore_patterns("tests", "receipts", "test_*"))
        cls.pkg = cls.repo / REL
        cls.root = cls.top / "root"
        cls.inputs()
        cls.repin()
        cls.environment()

    @classmethod
    def inputs(cls):
        """A few thousand made-up events in the real files' layout; the bank's copy has its three sentinel rows."""
        sys.path.insert(0, str(cls.repo / "nd-unfolding"))
        import project_cov_nd as pc
        import s5c_coverage
        import s5p_universe

        for d in ("inputs", "bank", "bank_detector"):
            (cls.root / STAGE / d).mkdir(parents=True)
        rng = np.random.default_rng(5)
        edges = [np.asarray(pc.AXIS_EDGES[a], float) for a in s5c_coverage.AXES]

        def events(n):
            return np.column_stack([rng.uniform(e[0], e[-1], n) for e in edges]).astype(np.float32)
        k, shape = s5p_universe.SENTINEL_ROWS, tuple(len(e) - 1 for e in edges)
        n = k + 3000
        gen = events(n)
        reco = np.clip(gen * 1.01, 0, None)
        gen[:k] = -9999
        ok = np.arange(n) >= k
        cls.npz, cls.bkg = (cls.root / STAGE / "inputs" / f for f in ("of_inputs_5d.npz", "bkg_dump.npz"))
        arrays = {"MCgen": gen, "MCreco": reco, "measured": events(5), "pass_reco": np.ones(n, bool), "pass_truth": ok}
        np.savez(cls.npz, **arrays, w_truth=np.ones(n), w_reco=np.ones(n), measured_weights=np.ones(5), denom_nd=np.ones(shape),
                 flux=np.ones(shape[0]), data_pot=1.0, n_nucleons=1.0, nedges=5, **{f"edges_{i}": e for i, e in enumerate(edges)})
        back = events(600)
        np.savez(cls.bkg, bkg_reco=back, bkg_w=np.full(600, 0.5), bkg_nd=np.ones(1), meta=json.dumps({"npz_sha256": sha(cls.npz)}))
        bank = gen.copy()
        bank[:k] = np.nan
        cls.cv = cls.root / STAGE / "bank/cv.npz"
        np.savez(cls.cv, **{**arrays, "MCgen": bank}, bkg_cols=back)

    @classmethod
    def repin(cls):
        """The made-up files' sha256 in place of the real ones, through the chain of pins."""
        old = dict(line.split("  ")[::-1] for line in (PKG / "INPUTS-GATE.sha256").read_text().splitlines())
        new = {f"/{p.relative_to(cls.root)}": sha(p) for p in (cls.npz, cls.bkg, cls.cv)}
        sys.path.insert(0, str(cls.repo / "nd-unfolding"))
        import fs4_t0_entry as t0

        entry = cls.repo / "nd-unfolding/fs4_t0_entry.py"
        queue = cls.repo / t0.FDSTAB_QUEUE
        relocation = cls.repo / t0.RATIO_RELOCATION
        for path, digest in new.items():
            if not path.endswith("cv.npz"):
                subst(queue, (old[path], digest))
        pins = next(cls.pkg.parent.glob("ll5d-package/newpins-*/inputs-sha256.txt"))
        subst(pins, *((old[p], d) for p, d in new.items() if p.endswith("cv.npz")))
        for f in json.loads(relocation.read_text())["files"]:
            staged = cls.root / f["staged"].lstrip("/")
            staged.parent.mkdir(parents=True, exist_ok=True)
            np.savez(staged, rho=np.linspace(0.8, 1.2, 65856))
            hyp = cls.repo / f["hypothesis"]
            subst(hyp, (f["sha256"], sha(staged)))
            subst(relocation, (f["sha256"], sha(staged)), (f["hypothesis_sha256"], sha(hyp)))
        subst(entry, (t0.FDSTAB_QUEUE_SHA256, sha(queue)), (t0.RATIO_RELOCATION_SHA256, sha(relocation)))
        cls.private = cls.top / "private"
        got = subprocess.run([sys.executable, "-I", "-B", cls.pkg / "gate_configs.py", "--nd", cls.repo / "nd-unfolding", "--npz", f"{cls.npz}:{sha(cls.npz)}",
                              "--bkg", f"{cls.bkg}:{sha(cls.bkg)}", "--out", cls.private], capture_output=True, text=True)
        assert got.returncode == 0, got.stderr
        (cls.pkg / "GATE-CONFIGS.sha256").write_text("".join(f"{sha(cls.private / n)}  {n}\n" for n in ("c2.json", "c3p.json", "c4.json")))
        (cls.pkg / "job.sh").write_text((cls.pkg / "job.sh").read_text().replace(
            "python 3.11.14 numpy 1.26.4", f"python {sys.version.split()[0]} numpy {np.__version__}"))
        cls.make()

    @classmethod
    def make(cls, cands=("C2", "C3P", "C4")):
        got = subprocess.run([sys.executable, "-B", cls.pkg / "mk_gate.py", "--private", cls.private, "--candidates", *cands], capture_output=True, text=True)
        assert got.returncode == 0, got.stderr

    @classmethod
    def environment(cls):
        env = cls.root / ENVP
        ver = f"python{sys.version_info[0]}.{sys.version_info[1]}"
        site = env / "lib" / ver / "site-packages"
        site.mkdir(parents=True)
        (env / "bin").mkdir()
        (env / "bin/python3").symlink_to(f"{sys.base_prefix}/bin/{ver}")
        (env / "pyvenv.cfg").write_text(f"home = {sys.base_prefix}/bin\ninclude-system-site-packages = false\n")
        (site / "lightgbm.py").write_text(LIGHTGBM)
        (site / "real.pth").write_text(next(p for p in sys.path if p.endswith("site-packages")) + "\n")
        conda = cls.root / CONDA
        conda.parent.mkdir(parents=True)
        conda.write_text("#!/bin/bash\necho 'conda() { export PATH=$2/bin:$PATH; }'\n")
        (cls.root / "bin").mkdir()
        for name, body in STUBS.items():
            (cls.root / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        for p in (conda, *(cls.root / "bin").iterdir()):
            p.chmod(0o755)

    def box(self, *cmd, stdin=None):
        binds = [x for d in ("/usr", "/etc", "/home", "/Users") if Path(d).exists() for x in ("--ro-bind", d, d)]
        links = [x for d in ("bin", "lib", "lib64", "sbin") for x in ("--symlink", f"usr/{d}", f"/{d}")]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "OMP", "MKL", "OPENBLAS", "TMPDIR"))}
        env["PATH"] = "/stubs:/usr/bin:/bin"
        return subprocess.run(["nice", "-n", "19", "bwrap", *binds, *links, "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", self.root / "bin",
                               "/stubs", "--bind", self.root / "pscratch", "/pscratch", "--ro-bind", self.root / "global", "/global", "--chdir", "/", *cmd],
                              env=env, stdin=stdin, capture_output=True, text=True)

    def submit(self):
        with open(self.private / "submit_remote.sh") as fh:
            got = self.box("bash", "-s", "submit", stdin=fh)
        self.assertEqual(got.returncode, 0, got.stdout[-1500:] + got.stderr[-1500:])
        self.assertIn("SUBMITTED job=4242", got.stdout)
        pw = got.stdout.split("PW=")[1].split()[0]
        self.addCleanup(shutil.rmtree, self.root / pw[1:])
        return pw

    def job(self, pw):
        got = self.box("bash", f"{pw}/job.sh", pw)
        (self.root / pw[1:] / "logs/job-4242.out").write_text(got.stdout)
        (self.root / pw[1:] / "logs/job-4242.err").write_text(got.stderr)
        return got

    def fetch(self, pw):
        with open(PKG / "fetch_remote.sh") as fh:
            return self.box("bash", "-s", "fetch", pw.rpartition("/")[2], stdin=fh)

    def test_1_everything_passes(self):
        pw = self.submit()
        args = (self.root / "pscratch/sbatch.args").read_text().split("\n")
        for a in ("--hold", "--exclusive", "m5425", "cpu", "debug", "00:30:00", f"{pw}/job.sh"):
            self.assertIn(a, args)
        here = self.root / pw[1:]
        self.assertEqual({p.stat().st_mode & 0o077 for p in here.rglob("*")}, {0})
        got = self.job(pw)
        said = {p.parent.name: p.read_text()[-600:] for p in here.glob("runs/*/stderr")}
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr + json.dumps(said, indent=1))
        doc = json.loads((here / "verdict.json").read_text())
        self.assertEqual(doc["verdict"], {"C2": "PASS", "C3P": "PASS", "C4": "PASS"})
        self.assertEqual(sorted(doc["runs"]), ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "R1-data", "R2-config"])
        self.assertEqual(len((here / "products.sha256").read_text().splitlines()), 7)
        steps = (self.root / "pscratch/srun.args").read_text()
        self.assertEqual((steps.count("--cpus-per-task=32\n"), steps.count("--mem=64G\n"), steps.count("--mem=96G\n")), (9, 8, 1))
        with open(self.private / "submit_remote.sh") as fh:                             # a second submit is refused
            again = self.box("bash", "-s", "submit", stdin=fh)
        self.assertEqual((again.returncode, "was already submitted" in again.stdout + again.stderr), (2, True), again.stdout[-800:])
        self.assertFalse(list(here.rglob("__pycache__")))
        out = self.fetch(pw)
        self.assertEqual(out.returncode, 0, out.stdout[-1500:] + out.stderr)
        self.assertEqual(len(re.findall(r"^(?:G[1-7]|R1-data|R2-config): \d+ CPUs allowed$", got.stdout, re.M)), 9)
        numbers = "refined_over_signed", "clipped_fraction"
        self.assertTrue(all(n in (here / "runs/G4/stdout").read_text() for n in numbers))
        for text in (got.stdout, got.stderr, out.stdout, out.stderr):
            self.assertFalse([n for n in numbers if n in text])
        self.assertIn("FREEZE GATE C2 PASS", out.stdout)
        files = sum(1 for _ in here.rglob("*"))
        print("files and folders", files, "KiB", sum(p.stat().st_size for p in here.rglob("*") if p.is_file()) // 1024)

    def test_2_the_cheap_check_stops_the_job(self):
        pw = self.submit()
        self.assertIsNotNone(shutil.copy(self.cv, self.top / "cv"))
        with open(self.cv, "ab") as fh:
            fh.write(b"x")
        try:
            got = self.job(pw)
        finally:
            shutil.copy(self.top / "cv", self.cv)
        self.assertEqual(got.returncode, 2, got.stdout)
        self.assertIn("bank/cv.npz DIFFERS", got.stdout)
        self.assertEqual(list((self.root / pw[1:] / "runs").iterdir()), [])

    def test_3_a_changed_sent_file_stops_the_job(self):
        pw = self.submit()
        with open(self.root / pw[1:] / "repo/2d-unfolding/srff_refine.py", "a") as fh:
            fh.write("#\n")
        got = self.job(pw)
        self.assertEqual((got.returncode, "STOP a sent file changed" in got.stdout), (2, True))

    def test_4_a_run_that_fails_fails_its_candidate_only(self):
        """C4's run without its thread setting: it is refused, C4 fails, and C2 waits for the cause."""
        runs = self.pkg / "mk_gate.py"
        keep = runs.read_text()
        subst(runs, ('env="MKL_DYNAMIC=FALSE"', 'env="OMP_NUM_THREADS=8"'))
        try:
            self.make()
            pw = self.submit()
        finally:
            runs.write_text(keep)
            self.make()
        got = self.job(pw)
        doc = json.loads((self.root / pw[1:] / "verdict.json").read_text())
        self.assertEqual((got.returncode, doc["verdict"]), (1, {"C2": "WAITS", "C3P": "PASS", "C4": "FAIL"}), got.stdout)
        self.assertIn("OMP_NUM_THREADS differs from the pinned thread count", self.fetch(pw).stdout)


    def test_5_the_committed_gate_has_no_c4(self):
        """Without torch: C2 and C3P alone, and the package's own table has their runs."""
        self.make(("C2", "C3P"))
        self.addCleanup(self.make)
        pw = self.submit()
        self.assertFalse((self.root / pw[1:] / "config/c4.json").exists())
        got = self.job(pw)
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
        self.assertEqual(json.loads((self.root / pw[1:] / "verdict.json").read_text())["verdict"], {"C2": "PASS", "C3P": "PASS"})
        names = [line.split("\t")[0] for line in (PKG / "runs.tsv").read_text().splitlines()]
        self.assertEqual(sorted(names), sorted(p.name for p in (self.root / pw[1:] / "runs").iterdir()))


class Package(unittest.TestCase):
    def test_the_launcher_is_purity139s(self):
        """Apart from its name, the two pins and the place of the submit script, not a line of it is new."""
        old = (PKG.parent / "purity139-20261222/connect_purity139.sh").read_text().splitlines()
        new = (PKG / "connect_gate.sh").read_text().splitlines()
        self.assertEqual(len(old), len(new))
        changed = [n for o, n in zip(old, new) if n != o.replace("purity139", "freezegate")]
        self.assertEqual(len(changed), 9, "\n".join(changed))
        self.assertEqual(subprocess.run(["bash", "-n", PKG / "connect_gate.sh"]).returncode, 0)

    def test_the_sent_files_are_the_repositorys(self):
        """The submit script is private, so --check can't run everywhere. The gate has run: the programs it carried are compared as SENT_AT has them,
        because they may change afterwards. The package's own files and the launcher's pins must still be the sent ones."""
        sent = dict(line.split("  ")[::-1] for line in (PKG / "SENT.sha256").read_text().splitlines())
        for name, want in sent.items():
            if not name.startswith("config/"):
                got = sent_file(SENT_AT, name[5:]) if name.startswith("repo/") else sha(PKG / name.removeprefix("gate/"))
                self.assertEqual(got, want, name)
        configs = dict(line.split("  ")[::-1] for line in (PKG / "GATE-CONFIGS.sha256").read_text().splitlines())
        self.assertEqual({n[7:]: h for n, h in sent.items() if n.startswith("config/")}, {n: configs[n] for n in ("c2.json", "c3p.json")})
        con = (PKG / "connect_gate.sh").read_text()
        self.assertIn(f"SL_SHA={(PKG / 'SUBMIT.sha256').read_text().split()[0]}\n", con)
        self.assertIn(f"SF_SHA={sha(PKG / 'fetch_remote.sh')}\n", con)

    def test_the_configurations_are_not_in_the_repository(self):
        for p in PKG.rglob("*"):
            if p.is_file() and p != Path(__file__):
                self.assertNotIn("freq_sha256", p.read_text())
        self.assertFalse((PKG / "submit_remote.sh").exists())


if __name__ == "__main__":
    unittest.main()
