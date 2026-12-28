"""Tests of the proton run's launch scripts (local; no NERSC, no real event).   python3 -B tests/test_launch.py [-v]

The submit script runs for real on a fake pscratch with stub Slurm commands, and the job then runs from the files it wrote: the real
reading program on the made-up files of test_pn_read.py, and a stand-in for the fit. These two classes need numpy, awkward and uproot, else they are skipped (GitHub has no uproot); Package and
Launcher run everywhere. Launcher as w-launch-20261224's."""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[5]
sys.path[:0] = [str(PKG / "tests"), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402

HAVE = all(importlib.util.find_spec(m) for m in ("numpy", "awkward", "uproot"))
if HAVE:
    import test_pn_read as R  # noqa: E402

spec = importlib.util.spec_from_file_location("mk_pnext", PKG / "mk_pnext.py")
MK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MK)
P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
# the fit's stand-in: it reads the events with numpy alone, as the real one will
FIT = b"""import os, sys, time
import numpy as np
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
assert sorted(a) == ["--carried", "--events", "--out"] and "uproot" not in sys.modules
time.sleep(float(os.environ.get("T_FIT_S", 0)))
n = np.load(a["--events"])["mc_run"].size
if os.environ.get("T_CHANGE"):
    open(os.environ["T_CHANGE"], "ab").write(b"#")
if not os.environ.get("T_NOFIT"):
    open(a["--out"], "x").write("events %d\\n" % n)
sys.exit(int(os.environ.get("T_FIT", 0)))
"""
BUILT = MK.build(FIT)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Base(R.Base if HAVE else unittest.TestCase):
    """test_pn_read.py's made-up files, and a fake pscratch and Slurm round them"""

    def setUp(self):
        super().setUp()
        self.d = self.d.resolve()
        self.ps = self.d / "ps"
        self.ps.mkdir()
        for n, b in {"squeue": "true", "sacct": "true", "iris": 'echo "m3246_g x y 10.0 100.0"', "lfs": 'echo "/pscratch 5 900000000 0"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo 777', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": 'echo "JobId=777 JobName=pnext Account=${ACC:-m3246_g} TimeLimit=${T_TL:-00:30:00} QOS=${Q:-gpu_debug} NumNodes=1 JobState=PENDING x"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"'}.items():
            fake_bin(self.d, n, b)

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=100,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, **env):
        src = BUILT["submit_remote.sh"].decode()
        head, rest = src.split("\nput ", 1)
        i = rest.rindex("@@END-OF-SENT-FILE@@")
        h2 = head.replace(f"P={P}\n", f"P={self.ps}\n")
        t2 = rest[i:].replace('  n=$((n + 1)); [ -f', f'  p={self.path}\n  n=$((n + 1)); [ -f')
        self.assertTrue(h2 != head and t2 != rest[i:])
        return self.sh(h2 + "\nput " + rest[:i] + t2, "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^pnext-\d{8}T\d{6}Z$")
        return got

    def made_up(self, pw):
        """the made-up files' lists, sum and number of events in place of the real ones"""
        for s in ("mc", "data"):
            (pw / "manifests" / R.P.MANIFEST[s].format("1B")).write_text("".join(p + "\n" for p in self.paths[s]))
        x = (pw / "pn_read.py").read_text()
        for a, b in ((R.R.SELSET_SHA, sha(self.path)), ("N_SELECTED = 483266 ", f"N_SELECTED = {len(self.sig + self.bkg)} "),
                     # uproot can't write a std::vector (test_pn_read.py): the made-up lists are ordinary ones
                     ('VECTORS = {"part_gen_E": "vector:double", "part_gen_pdg": "vector:int"}',
                      'VECTORS = {"part_gen_E": "var:n_part_gen_E", "part_gen_pdg": "var:n_part_gen_pdg"}')):
            self.assertEqual(x.count(a), 1, a)
            x = x.replace(a, b)
        (pw / "pn_read.py").write_text(x)
        rows = [ln.split("  ") for ln in (pw / "sent.sha256").read_text().splitlines()]
        (pw / "sent.sha256").write_text("".join(f"{sha(pw / f)}  {f}\n" for _, f in rows))

    def job(self, pw, *edits, **env):
        src = (PKG / "job.sh").read_text()
        for a, b in ((r"\^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), (r"(?m)^PY=.*$", f"PY={sys.executable}"), (r"(?m)^ENVF=.*$", f"ENVF={sys.prefix}"),
                     (r"(?m)^CONDA=.*$", f"CONDA={self.d}/bin/conda"), (r"(?m)^SELSET=.*$", f"SELSET={self.path}"),
                     (r"sys, numpy, sklearn, lightgbm;", "sys, numpy; sklearn = lightgbm = numpy;"), *edits):
            src, n = re.subn(a, lambda _: b, src)
            self.assertEqual(n, 1, a)
        return self.sh(src, str(pw), PATH=f"{self.d}/bin:{sys.prefix}/bin:{os.environ['PATH']}", **env)

    def run_it(self, *edits, **env):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        self.made_up(pw)
        return pw, self.job(pw, *edits, **env)


class Package(unittest.TestCase):
    def test_nothing_deletes_and_the_limits_agree(self):
        job, fetch, sub = (PKG / "job.sh").read_text(), (PKG / "fetch_remote.sh").read_text(), BUILT["submit_remote.sh"].decode()
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod|git|unlink)\b", job + fetch))
        self.assertIn("\nTL=00:30:00; NODE_H=0.5; ", sub)
        num = {k: int(v) for k, v in re.findall(r"(?m)^(LIMIT|READ|RESERVE|MINFIT)=(\d+)", job)}
        self.assertEqual(num["LIMIT"], 1800)
        self.assertGreaterEqual(num["LIMIT"], num["READ"] + num["MINFIT"] + num["RESERVE"])

    def test_the_paths_and_sums_are_those_of_the_second_run(self):
        old = (MK.G0 / "sbatch_g0.sh").read_text() + (MK.G0 / "login_g0.sh").read_text()
        job = (PKG / "job.sh").read_text()
        self.assertEqual(re.search(r"(?m)^SELSET=(\S+)", job)[1], re.search(r"(?m)^SELSET_DECLARED=(\S+)", old)[1])
        self.assertEqual(re.search(r"(?m)^PY=(\S+)", job)[1], re.search(r"(?m)^PY_DECLARED=(\S+)", old)[1])
        self.assertEqual(MK.SELSET, re.search(r"(?m)^SELSET=(\S+)", job)[1])
        for f, s in MK.RAN.items():
            self.assertRegex(old, rf"(?m)^{s}  \S+/{re.escape(f.rsplit('/')[-1])}$")

    def test_a_file_with_another_sum_is_not_sent(self):
        good = dict(MK.RAN)
        for f in good:
            MK.RAN[f] = "0" * 64
            try:
                self.assertRaises(SystemExit, MK.build, FIT)
            finally:
                MK.RAN.update(good)

    def test_nothing_is_written_with_another_rule(self):
        with mock.patch.object(MK, "RULE", "0" * 64), mock.patch.object(sys, "argv", ["x", "--check"]), self.assertRaisesRegex(SystemExit, "isn't the bound rule"):
            MK.main()

    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_pnext.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


@unittest.skipUnless(HAVE, "needs numpy, awkward and uproot")
class Remote(Base):
    def test_submits_one_debug_job(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
        self.assertIn("pinned inputs: 1 listed, 0 missing", r.stdout)
        self.assertIn("777|pnext|PENDING\nSUBMITTED job=777 ", r.stdout)
        pw = self.pw()
        self.assertEqual(len(self.calls()), 1)
        for w in ("-A m3246_g", "-q debug", "-N 1", "-t 00:30:00", "--no-requeue", f"{pw}/job.sh {pw}"):
            self.assertIn(w, self.calls()[0])
        self.assertEqual({p.relative_to(pw).as_posix() for p in pw.rglob("*") if p.is_file()},
                         {"job.sh", "pn_read.py", "pn_fit.py", "g0_produce.py", "manifests/1B_MC.txt", "manifests/1B_Data.txt", "INPUTS-PNEXT.sha256",
                          "sent.sha256", "job.jobid"} | {f"carried/{f}" for f in MK.CARRIED})

    def test_a_missing_input_or_a_wrong_job_stops(self):
        for env in ({"ACC": "m3246"}, {"Q": "gpu_regular"}, {"T_TL": "02:00:00"}):
            self.assertEqual(self.submit(**env).returncode, 2)
            self.assertEqual(self.calls()[-1], "scancel 777")
            shutil.rmtree(self.pw())
        (self.d / "calls").unlink()
        self.path.unlink()
        self.assertEqual((self.submit().returncode, self.calls()), (2, []))


@unittest.skipUnless(HAVE, "needs numpy, awkward and uproot")
class Job(Base):
    def test_from_submit_to_the_fetch(self):
        pw, r = self.run_it()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
        self.assertIn(f"events {len(self.sig + self.fail)}\n", (pw / "out/fit.txt").read_text())
        self.assertIn("== PN-READ-END rc=0", (pw / "out/read.txt").read_text())
        self.assertEqual({x.name for x in (pw / "out").iterdir()}, {"read.txt", "read.time", "read.err", "events.sha256", "fit.txt", "fit.time", "fit.err"})
        # the log: checks, versions, exit codes and times only
        for line in r.stdout.splitlines():
            self.assertRegex(line, r"^(host=|read: |fit: |(sums|simulation|data): ok, \d+ s$|(read|fit) rc=0, \d+ s since the start$|PNEXT )")
        src = (PKG / "fetch_remote.sh").read_text().replace(f"P={P}\n", f"P={self.ps}\n")
        self.assertEqual(self.sh(src, "fetch", pw.name).returncode, 3)                      # Slurm's two logs are missing
        for e in ("out", "err"):
            (pw / f"logs/job-777.{e}").write_text(f"text of {e}\n")
        f = self.sh(src, "fetch", pw.name)
        self.assertEqual((f.returncode, f.stderr), (0, ""), f.stdout[-800:])
        for w in ("text of out\n", "text of err\n", f"events {len(self.sig + self.fail)}\n", "== PN-READ-END rc=0"):
            self.assertIn(w, f.stdout)
        self.assertRegex(f.stdout, r"(?m)^\d+ events\.npz$")
        self.assertNotIn("== FILE events.npz", f.stdout)
        (pw / "out/fit.txt").write_text("x" * 1000001)
        f = self.sh(src, "fetch", pw.name)
        self.assertEqual((f.returncode, "FETCH-ERROR out/fit.txt: only its first" in f.stdout), (3, True))
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            f = self.sh(src, *bad)
            self.assertEqual((f.returncode, "STOP usage" in f.stdout), (2, True), bad)

    def test_a_stopped_data_part_still_gives_the_fit(self):
        self.ana("data", R.DATA_RUNS[1], drop=("ev_gate",))
        pw, r = self.run_it()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue((pw / "out/fit.txt").exists())

    def test_a_stopped_simulation_part_gives_no_fit(self):
        self.ana("mc", R.MC_RUNS[1], drop=(R.R.SEC_PION,))
        pw, r = self.run_it()
        self.assertEqual((r.returncode, "STOP the reading" in r.stdout), (4, True), r.stdout + r.stderr)
        self.assertFalse((pw / "out/fit.txt").exists())

    def test_the_reading_and_the_fit_have_a_time_limit(self):
        _, r = self.run_it((r"(?m)^READ=1200", "READ=0.2"))
        self.assertEqual((r.returncode, "read rc=124" in r.stdout), (4, True), r.stdout)
        shutil.rmtree(self.pw())
        _, r = self.run_it((r"(?m)^MINFIT=300", "MINFIT=1801"))
        self.assertEqual((r.returncode, "are too few for the fit" in r.stdout), (5, True), r.stdout)
        shutil.rmtree(self.pw())
        _, r = self.run_it((r"(?m)^LIMIT=1800", "LIMIT=72"), (r"(?m)^MINFIT=300", "MINFIT=1"), T_FIT_S="30")
        self.assertEqual((r.returncode, "fit rc=124" in r.stdout), (5, True), r.stdout)

    def test_a_failed_fit_or_a_changed_file(self):
        for rc, env in ((5, {"T_FIT": "3"}), (5, {"T_NOFIT": "1"}), (9, {"T_CHANGE": "events.npz"}), (9, {"T_CHANGE": "g0_produce.py"})):
            with self.subTest(env):
                _, r = self.run_it(**env)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
                shutil.rmtree(self.pw())

    def test_a_bad_start_stops_before_the_reading(self):
        self.submit()
        pw = self.pw()
        for word, edits, env in (("lacks numpy, uproot", ((r"import sys, numpy, uproot, awkward;", "import nothing_here;"),), {}),
                                 ("lacks numpy, scikit-learn or LightGBM", (), {"NOCONDA": "1"})):
            r = self.job(pw, *edits, **env)
            self.assertEqual((r.returncode, word in r.stdout), (2, True), r.stdout + r.stderr)
            self.assertEqual(list((pw / "out").iterdir()), [])
            shutil.rmtree(pw / "out")
            shutil.rmtree(pw / "tmp")
        with (pw / "g0_produce.py").open("a") as f:
            f.write("#\n")
        r = self.job(pw)
        self.assertEqual((r.returncode, "a sent file changed" in r.stdout), (2, True))
        r = self.sh((PKG / "job.sh").read_text(), str(pw))                                     # not a folder on pscratch
        self.assertEqual((r.returncode, "STOP bad PW" in r.stdout, "host=" in r.stdout), (2, True, False))


class Launcher(unittest.TestCase):
    NAME = "connect_pnext.sh"
    PWN = "pnext-20270102T010203Z"

    def setUp(self):
        self.d = Path(fts.mkdtemp("pnext-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        (self.pkg / "submit_remote.sh").write_bytes(BUILT["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = BUILT[self.NAME].decode()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", self.PWN, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "wstudy" + self.PWN[5:]), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), (f"fetch {self.PWN}", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
