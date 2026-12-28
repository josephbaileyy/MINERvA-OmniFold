"""Tests of refg1replay-20261224 (local; no NERSC, no real event).
    python3 -B tests/test_refg1r.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository, with two made-up input files. The
job then runs from the files it wrote; only srun and the program itself are replaced. The program has its own tests in nd-unfolding/ref_g1_139."""
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_refg1r", PKG / "mk_refg1r.py")
REPO = MK.S.REPO
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
HEAD = subprocess.run([GIT, "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
OLD = 10 ** 18
MADE = ["central.done", "central.npz", "gibu1.done", "gibu1.npz"]
LOGS = {"logs", "logs/job-777.out", "logs/job-777.err"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    d.mkdir(exist_ok=True, parents=True)
    (d / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / name).chmod(0o755)


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.root = self.d / "ps", self.d / "root"
        self.ps.mkdir(), self.root.mkdir()
        show = ('echo "JobId=777 JobName=refg1r Account=${T_ACC:-m5425} TimeLimit=${T_TL:-00:30:00} QOS=${T_QOS:-shared} NumNodes=1 NumCPUs=${T_CPU:-12} '
                'MinMemoryNode=${T_MEM:-22G} JobState=PENDING Reason=JobHeldUser x"')
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'case "$*" in *State,ExitCode) echo "${STATE-COMPLETED|0:0}" ;; *) printf "%s" "${SA:-}" ;; esac',
                     "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {show}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "srun": 'echo "srun ${*:1:5} | $OMP_NUM_THREADS $OPENBLAS_NUM_THREADS $MKL_NUM_THREADS ${NUMEXPR_NUM_THREADS-unset} ${SLURM_CPUS_PER_TASK-unset} $TMPDIR" '
                             '>> "$T/calls"; shift 5; exec "$@"'}.items():
            fake_bin(self.d / "bin", n, b)
        fake_bin(self.d / "env/bin", "python3",
                 'case "$*" in *ref_g1_139.py*) echo "program $*" >> "$T/calls"; while [ "$1" != --out ]; do shift; done; mkdir "$2"; '
                 f'for n in ${{MADE:-{" ".join(MADE)}}}; do echo "made $n" > "$2/$n"; done; [ -z "${{TOUCH:-}}" ] || echo "#" >> "$TOUCH"; exit "${{PRC:-0}}" ;; '
                 f'*"numpy, scipy"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 scipy 1.16.3}}"; exit ;; esac; exec {sys.executable} "$@"')
        self.files = [self.root / "a.npz", self.root / "b.npz"]
        for f in self.files:
            f.write_text(f.name)
            os.utime(f, ns=(OLD, f.stat().st_mtime_ns))
        self.inputs = "".join(f"{hashlib.sha256(f.name.encode()).hexdigest()}  {f}\n" for f in self.files).encode()

    def sh(self, src, *argv, text=True, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src if text else src.encode(), capture_output=True, text=text, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(HEAD, self.inputs).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, **env):
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={self.d}/env\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))
        return self.sh(src, str(pw), SLURM_JOB_ID="777", SLURM_CPUS_PER_TASK="12", NUMEXPR_NUM_THREADS="8", **env)

    def ended(self, pw, j, **env):
        """Slurm's two log files of the job ``j``, then the fetch; its stdout is a tar."""
        for x, text in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(text)
        return self.fetch(pw, **env)

    def fetch(self, pw, **env):
        r = self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name, text=False, **env)
        r.stderr = r.stderr.decode()
        return r

    def tar(self, r):
        with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r:") as t:
            return {m.name: t.extractfile(m).read().decode() if m.isfile() else None for m in t.getmembers()}

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^refg1r-\d{8}T\d{6}Z$")
        return got

    def submitted(self):
        self.assertEqual(self.submit().returncode, 0)
        return self.pw()

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def test_submit_job_and_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, c = self.pw(), self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        self.assertEqual(c[0], f"sbatch --parsable --hold -A m5425 -C cpu -N 1 -n 1 -c 12 --mem=22G --no-requeue --licenses=scratch -q shared -t 00:30:00 -J refg1r --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw}")
        self.assertIn("777|refg1r|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((r.stdout.count(": OK\n"), [f.name for f in self.files if f.stat().st_atime_ns != OLD]), (2, []))
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 900)
        j = self.job(pw)
        self.assertEqual((j.returncode, j.stderr), (0, ""), j.stdout[-2000:])
        self.assertEqual(self.calls()[2:], [f"srun --exclusive -n1 -c 2 --mem=20G | 1 1 1 unset unset {pw}/tmp",
                                            f"program -B {pw}/code/nd-unfolding/ref_g1_139/ref_g1_139.py --config replay135 --unit gibu1 --unit central --out {pw}/out --threads 1"])
        r = self.ended(pw, j)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("every file in out is at the sum that the job wrote", r.stderr)
        self.assertIn("\nREFG1R rc=0 ", r.stderr)
        got = self.tar(r)
        self.assertEqual(set(got), LOGS | {"out"} | {f"out/{n}" for n in MADE})
        self.assertEqual({n: got[f"out/{n}"] for n in MADE}, {n: f"made {n}\n" for n in MADE})
        n = len(self.calls())
        r = self.submit()                                # the job has started, so its folder stops a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, n), r.stdout[-600:])
        self.assertEqual(self.job(pw).returncode, 2)     # and the job itself never runs twice

    def test_the_code_copy_can_load_the_program(self):
        """Every module, pin and record that the two units need before the inputs, in a clone with only what cone.txt names."""
        code = self.submitted() / "code"
        r = subprocess.run([sys.executable, "-B", "-c", "import json, sys; sys.path.insert(0, sys.argv[1]); import ref_g1_139 as M; "
                            "cfg = M.load_config(M.CONFIGS['replay135']); M.check_verdicts(cfg); M.check_replay(cfg); lib = M.Lib(cfg); c = lib.ibu1_cfg['contract']; "
                            "assert M.sha256(M.REPO / cfg['listing']['path']) == cfg['listing']['sha256']; assert M.sha256(M.REPO / c['path']) == c['expect_sha256']; "
                            "u = M.parse_units(cfg, ['gibu1', 'central']); "
                            "print(u, lib.s1a.functional_matrix(lib.s1a.fine_map(M.REPO / cfg['definition']['path'])).shape[0], "
                            "len(lib.prod.s5c_coverage.reported_functionals(json.loads((M.REPO / c['path']).read_text()))[1]))",
                            str(code / "nd-unfolding/ref_g1_139")], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "[('gibu1',), ('central',)] 16 153\n"), r.stderr[-1500:])

    def test_units_come_home_only_from_a_completed_job(self):
        pw = self.submitted()
        j = self.job(pw)
        for state in ("FAILED|4:0", "TIMEOUT|0:0", "CANCELLED by 1|0:0", "NODE_FAIL|0:0", "OUT_OF_MEMORY|0:125", "COMPLETED|1:0", "COMPLETED|0:0\nFAILED|1:0", ""):
            with self.subTest(state):
                r = self.ended(pw, j, STATE=state)
                self.assertEqual((r.returncode, "NO UNITS FETCHED" in r.stderr, set(self.tar(r))), (0, True, LOGS), r.stderr[-800:])

    def test_a_refusal_of_the_program_is_shown(self):
        pw = self.submitted()
        j = self.job(pw, PRC="4", MADE="gibu1.npz")
        self.assertEqual((j.returncode, "REFG1R rc=4 " in j.stdout), (4, True))
        self.assertIn("REFG1R rc=4 ", self.ended(pw, j, STATE="FAILED|4:0").stderr)

    def test_a_changed_or_missing_file_stops_the_fetch(self):
        pw = self.submitted()
        j = self.job(pw)
        (pw / "out/central.npz").write_text("other\n")
        r = self.ended(pw, j)
        self.assertEqual((r.returncode, "STOP out is not what the job left" in r.stderr, r.stdout), (3, True, b""))
        self.clear()
        pw = self.submitted()
        r = self.ended(pw, self.job(pw, MADE="gibu1.npz gibu1.done"))
        self.assertEqual((r.returncode, "does not hold the two units" in r.stderr, r.stdout), (3, True, b""))

    def test_the_fetch_waits_for_the_end(self):
        r = self.fetch(self.submitted(), SQ="777\n")
        self.assertEqual((r.returncode, r.stdout, "has not ended" in r.stderr), (2, b"", True))

    def test_code_that_changes_during_the_job_fails_it(self):
        for f in ("code/nd-unfolding/xsec_nd.py", "cone.txt"):
            pw = self.submitted()
            j = self.job(pw, TOUCH=str(pw / f))
            self.assertEqual((j.returncode, "REFG1R rc=9 " in j.stdout), (9, True), j.stdout[-800:])
            self.clear()

    def test_what_the_job_refuses(self):
        pw = self.submitted()
        for env in ({"NOCONDA": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 scipy 1.16.4"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "STOP" in r.stdout, len(self.calls())), (2, True, 2), r.stdout)
            (pw / "tmp").rmdir()
        with (pw / "code/nd-unfolding/ibu1/ibu1.py").open("a") as f:
            f.write("#\n")
        self.assertIn("not clean", self.job(pw).stdout)
        (pw / "tmp").rmdir()
        with (pw / "inputs.sha256").open("a") as f:
            f.write("x\n")
        self.assertIn("a sent file changed", self.job(pw).stdout)
        self.assertEqual(len(self.calls()), 2)

    def test_each_refusal_comes_before_any_job(self):
        for env, why in (({"SQ": "5 refg1r PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"), ({"USED": "10099.95"}, "half the m5425 balance"),
                         ({"FILES": "9999500"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")):
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_input_file_or_a_large_clone_stops_before_any_job(self):
        def stops(why, **k):
            r = self.submit(**k)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        stops("over 100", edit=[("INODE_CAP=900 ", "INODE_CAP=100 ")])
        self.files[1].write_text("c")
        stops(f"{self.files[0]}: OK\n{self.files[1]}: ANOTHER FILE ")
        self.files[1].unlink()
        stops(f"{self.files[1]}: UNREADABLE No such file")
        self.inputs = self.inputs.splitlines(True)[0]
        stops("STOP an input file")

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env, last in (({"T_ACC": "m3246"}, "777"), ({"T_QOS": "regular_1"}, "777"), ({"T_CPU": "14"}, "777"), ({"T_MEM": "24G"}, "777"), ({"T_TL": "01:00:00"}, "777"), ({"REL": "1"}, "777"),
                          ({"SBFAIL": "1"}, "-u josephrb -n refg1r"), ({"SBOUT": "x"}, "-u josephrb -n refg1r")):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, f"scancel {last}", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "refg1r-20261222T010203Z"), ("fetch", "winj139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_nothing_is_generated_without_a_commit(self):
        if not MK.C:
            self.assertRaisesRegex(SystemExit, "not filled in", MK.generate)
        self.assertEqual(set(MK.generate(HEAD)), {"inputs.sha256", "submit_tail.sh", "submit_remote.sh", "connect_refg1r.sh"})

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_refg1r.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_the_frozen_commit_has_todays_program(self):
        """The replay is void if the driver, its reader, its configuration or a pinned module is another one afterwards."""
        cfg = json.loads(MK.CONFIG.read_text())
        names = [f"nd-unfolding/ref_g1_139/{n}" for n in ("ref_g1_139.py", "ref_g1_139_read.py", "config-replay135.json")]
        for n in (*names, *cfg["code_sha256"], *cfg["ibu1_code_repinned"]):
            then = subprocess.run([GIT, "-C", str(REPO), "show", f"{MK.C}:{n}"], capture_output=True, check=True).stdout
            self.assertEqual(hashlib.sha256(then).hexdigest(), sha(REPO / n), n)

    def test_the_inputs(self):
        """The staged copies, which cov2d's list doesn't protect, at the declaration's sums."""
        table = (REPO / "docs/orchestration/state/v2-20261130/ref-g1-139-20261222/REPLAY-INPUTS-135.tsv").read_text()
        rows = [ln.split("  ") for ln in MK.inputs().decode().splitlines()]
        self.assertEqual([p for _, p in rows], [f"{P}/ensemble-stage-20261208/inputs/{n}" for n in ("of_inputs_5d.npz", "bkg_dump.npz")])
        for h, _ in rows:
            self.assertIn(h, table)

    def test_the_charge_and_the_memory(self):
        head = MK.submit(HEAD, b"x\n").decode()
        (h, m, c, g, n), = re.findall(r"(?m)^TL=(\d\d):(\d\d):00; CPUS=(\d+); MEM=(\d+)G; NODE_H=([\d.]+) ", head)
        self.assertLessEqual((int(h) + int(m) / 60) * int(c) / 256, float(n))
        self.assertLessEqual(int(g) * 1024, int(c) * 1952)   # MB; no more memory than these CPUs' share, or Slurm charges for more CPUs
        self.assertGreater(int(g), 20)                       # the step's own 20 GB

    def test_nothing_deletes(self):
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh")) + MK.tail().decode()
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))


class Launcher(unittest.TestCase):
    NAME = "connect_refg1r.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("refg1r-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        gen = MK.generate(MK.C or HEAD)
        (self.pkg / "submit_remote.sh").write_bytes(gen["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = gen[self.NAME].decode()
        self.assertNotIn("small139", src)
        self.assertNotIn("winj139", src.replace("from winj139's connect_winj139.sh", ""))
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", STOPFILE=f"{self.d}/NERSC-STOP", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d / "bin", "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d / "bin", "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                               'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d / "bin", "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        pw = "refg1r-20261222T010203Z"
        for rc, *args in [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                          (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "winj139" + pw[6:]), ("debug",)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_stop_file(self):
        (self.d / "NERSC-STOP").write_text("")
        for x in ("submit",), ("fetch", "refg1r-20261222T010203Z"):
            r = self.go(self.sha, TOKEN, *x)
            self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True), r.stdout)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch refg1r-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
