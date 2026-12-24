"""Tests of refg1units-20261224 (local; no NERSC, no real event).
    python3 -B tests/test_refg1u.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository, with made-up input files. The job then
runs from the files it wrote, with the real runner over all 2,180 units; only the program that unfolds is replaced. It has its own tests in
nd-unfolding/ref_g1_139."""
import contextlib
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
from unittest import mock

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_refg1u", PKG / "mk_refg1u.py")
RU = load("run_units", PKG / "run_units.py")
UN = load("unpack_units", PKG / "unpack_units.py")
REPO = MK.REPO
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
HEAD = subprocess.run([GIT, "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
OLD = 10 ** 18
FETCH = "fetch-20270103T010203Z"
UNITS = RU.roster(MK.CFG, json.loads((REPO / MK.CFG["listing"]["path"]).read_text()))
# the program's stand-in: a product and a marker per unit, and the line with its time. FAULT: "<unit> <what>".
PROGRAM = '''import hashlib, json, os, sys
a, out = sys.argv, sys.argv[sys.argv.index("--out") + 1]
os.makedirs(out, exist_ok=True)
bad, what = (os.environ.get("FAULT", "") + " x x").split()[:2]
open(os.environ["T"] + "/seen", "a").write(os.environ["TMPDIR"] + " " + " ".join([os.environ["OMP_NUM_THREADS"], a[a.index("--config") + 1], a[a.index("--threads") + 1]]) + "\\n")
for u in [a[i + 1] for i, x in enumerate(a) if x == "--unit"]:
    n = u.replace("replica:", "replica_b").replace(":", "_")
    if u == bad and what == "exit":
        sys.exit("refusing: SAID")
    if u == bad and what == "lost":
        continue
    if u == bad and what == "extra":
        open(f"{out}/more.npz", "x")
    if u == bad and what == "dirty":
        open(os.environ["CODE"] + "/nd-unfolding/ibu1/ibu1.py", "a").write("#")
    b = ("VALUE " + n).encode()
    open(f"{out}/{n}.npz", "xb").write(b)
    open(f"{out}/{n}.done", "x").write(json.dumps({"unit": n, "verdict": "FAIL" if (u, what) == (bad, "fail") else "PASS", "sha256": hashlib.sha256(b + (b"x" if (u, what) == (bad, "sum") else b"")).hexdigest()}))
    print(json.dumps({"unit": n, "seconds": float(os.environ.get("SECONDS_EACH", "0"))}), flush=True)
'''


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
        self.ps, self.root, self.node = self.d / "ps", self.d / "root", self.d / "node"
        for x in (self.ps, self.root, self.node):
            x.mkdir()
        (self.d / "program.py").write_text(PROGRAM)
        show = ('echo "JobId=777 JobName=refg1u Account=${T_ACC:-m5425} TimeLimit=${T_TL:-02:30:00} QOS=${T_QOS:-regular_1} NumNodes=${T_N:-1} '
                'JobState=PENDING Reason=JobHeldUser x"')
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'case "$*" in *State,ExitCode) echo "${STATE-COMPLETED|0:0}" ;; *) printf "%s" "${SA:-}" ;; esac',
                     "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {show}',
                     "df": 'echo head; echo "x 1 1 ${ROOM:-200000000} 1% /tmp"',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"'}.items():
            fake_bin(self.d / "bin", n, b)
        fake_bin(self.d / "env/bin", "python3", f'case "$*" in *"numpy, scipy"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 scipy 1.16.3}}"; exit ;; esac; exec {sys.executable} "$@"')
        self.files = [self.root / f"i{k}" for k in range(7)]
        self.weights = [self.root / f"w{k}" for k in range(700)]
        for f in self.files + self.weights:
            f.write_text(f.name)
        for f in self.files:
            os.utime(f, ns=(OLD, f.stat().st_mtime_ns))
        self.sent = {"inputs.sha256": "".join(f"{sha(f)}  {f}\n" for f in self.files).encode(), "weights.tsv": "".join(f"{f}\t{len(f.name)}\tx\n" for f in self.weights).encode()}
        for f in self.files:
            os.utime(f, ns=(OLD, f.stat().st_mtime_ns))

    def sh(self, src, *argv, text=True, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src if text else src.encode(), capture_output=True, text=text, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(HEAD, self.sent).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, **env):
        """The sent job. Its runner is the sent one, with the stand-in in place of the program that unfolds."""
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={self.d}/env\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"),
                    ("mktemp -d /tmp/refg1u.XXXXXX", f"mktemp -d {self.node}/refg1u.XXXXXX"), ('-B "$PW/run_units.py" ', f'-B "{self.d}/runner.py" '))
        (self.d / "runner.py").write_text(subst((pw / "run_units.py").read_text(), ('str(code / "nd-unfolding/ref_g1_139/ref_g1_139.py")', repr(str(self.d / "program.py")))))
        return self.sh(src, str(pw), SLURM_JOB_ID="777", **env)

    def fetch(self, pw, **env):
        r = self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name, text=False, **env)
        r.stderr = r.stderr.decode()
        return r

    def ended(self, pw, j, **env):
        for x, text in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(text)
        return self.fetch(pw, **env)

    def unpack(self, r, new=True):
        shut = self.d / "closed"
        if new:
            shutil.rmtree(shut, ignore_errors=True)
            shut.mkdir(mode=0o700)
            (shut / FETCH).mkdir(mode=0o700)
            (shut / FETCH / "s.out").write_bytes(r.stdout)
        (self.d / "s.err").write_text(r.stderr)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = UN.main([FETCH, str(self.d / "s.err")], shut)
        return rc, out.getvalue(), shut / FETCH / "units"

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^refg1u-\d{8}T\d{6}Z$")
        return got

    def submitted(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
        return self.pw()

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def test_submit_job_fetch_and_unpack(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, c = self.pw(), self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        self.assertEqual(c[0], f"sbatch --parsable --hold -A m5425 -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t 02:30:00 -J refg1u --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw}")
        self.assertIn("777|refg1u|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((r.stdout.count(": OK\n"), [f.name for f in self.files if f.stat().st_atime_ns != OLD]), (7, []))
        self.assertIn("weight files with the pinned size: 700 of 700\n", r.stdout)
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 900)
        j = self.job(pw)
        self.assertEqual((j.returncode, j.stderr), (0, ""), j.stdout[-2000:])
        self.assertIn("2180 units: {'central': 1, 'CV': 1, 'replica': 2000, 'bank': 67, 'Flux': 100, 'detector': 8, 'vertex': 3}\n", j.stdout)
        self.assertRegex(j.stdout, r"\n24 processes ended after [\d.]+ min; with an error: {}\nUNITS 2180 all PASS; units\.tar sha256=[0-9a-f]{64}\nREFG1U rc=0 ")
        seen = (self.d / "seen").read_text().splitlines()      # the copies of the inputs go to the node's memory, with four threads per process
        self.assertEqual((len(seen), len(set(seen))), (25, 1))
        self.assertRegex(seen[0], rf"^{self.node}/refg1u\.\w+/tmp 4 v2 4$")
        self.assertEqual(sorted(x.name for x in pw.iterdir()), sorted(["code", "logs", "lanes", "tmp", "job.jobid", "units.tar", "sent.sha256", *MK.SENT]))
        r = self.ended(pw, j)
        self.assertEqual((r.returncode, r.stderr.count("== FILE lanes/"), "VALUE" in r.stderr), (0, 25, False), r.stderr[-800:])
        rc, said, to = self.unpack(r)
        self.assertEqual((rc, said), (0, f"2180 units in {to}\n"))
        self.assertEqual({p.name for p in to.iterdir()}, {f"{RU.file_name(u)}.{x}" for u in UNITS for x in ("npz", "done")})
        self.assertEqual((to / "replica_b2000.npz").read_text(), "VALUE replica_b2000")
        self.assertEqual(self.unpack(r, new=False)[0], 1)      # never a second time over the first
        n = len(self.calls())
        r = self.submit()                                # the job has started, so its folder stops a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, n), r.stdout[-600:])
        self.assertEqual(self.job(pw).returncode, 2)     # and the job itself never runs twice

    def test_the_code_copy_can_load_the_program(self):
        """Every module, pin and record that the units need before the inputs, in a clone with only what cone.txt names. The two pins that are still open are left out."""
        code = self.submitted() / "code"
        r = subprocess.run([sys.executable, "-B", "-c", "import json, sys; sys.path.insert(0, sys.argv[1]); import ref_g1_139 as M; "
                            "cfg = M.load_config(M.CONFIGS['v2']); v = cfg['class_verdicts']; v['model_unfolds']['sha256'] or v.pop('model_unfolds'); M.check_verdicts(cfg); "
                            "cfg['replay']['sha256'] and M.check_replay(cfg); lib = M.Lib(cfg); c = lib.ibu1_cfg['contract']; "
                            "assert M.sha256(M.REPO / cfg['listing']['path']) == cfg['listing']['sha256']; assert M.sha256(M.REPO / c['path']) == c['expect_sha256']; "
                            "units = M.parse_units(cfg, sys.argv[2].split()); print(len(units), *(M.unit_name(u) for u in units)); "
                            "assert lib.s1a.functional_matrix(lib.s1a.fine_map(M.REPO / cfg['definition']['path'])).shape[0] == 16",
                            str(code / "nd-unfolding/ref_g1_139"), " ".join(UNITS)], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.split()), (0, ["2180", *map(RU.file_name, UNITS)]), r.stderr[-1500:])

    def test_a_projection_above_the_limit_stops_the_job(self):
        pw = self.submitted()
        for each, rc in (("60", 7), ("44", 7)):          # 2 x (2,173 units x 44 s / 24 processes + 44 s) = 2.24 h
            j = self.job(pw, SECONDS_EACH=each)
            self.assertEqual((j.returncode, "STOP the projection is above the limit" in j.stdout, (pw / "units.tar").exists()), (rc, True, False), j.stdout[-600:])
            self.assertEqual([x.name for x in (pw / "lanes").iterdir()], ["first.log"])
            r = self.ended(pw, j, STATE="FAILED|7:0")
            self.assertEqual((r.returncode, r.stdout, "NO UNITS FETCHED" in r.stderr, "projection for the rest" in r.stderr), (0, b"", True, True))
            shutil.rmtree(pw / "lanes"), (pw / "tmp").rmdir()

    def test_a_unit_that_fails_stops_the_job(self):
        pw = self.submitted()
        for fault, rc, why in (("central exit", 3, "the first process ended with 1"), ("replica:77 exit", 3, "1 processes failed"), ("replica:77 lost", 5, "2 files are missing"), ("replica:77 extra", 5, "0 files are missing and 1 are too many"),
                               ("universe:Flux:5 fail", 5, "universe_Flux_5: the marker"), ("vertex:gibuu sum", 5, "vertex_gibuu: the marker"), ("universe:CV lost", 5, "didn't time every unit")):
            with self.subTest(fault):
                j = self.job(pw, FAULT=fault)
                self.assertEqual((j.returncode, why in j.stdout, (pw / "units.tar").exists()), (rc, True, False), j.stdout[-600:])
                if fault == "replica:77 exit":
                    self.assertIn("refusing: SAID", self.ended(pw, j, STATE="FAILED|3:0").stderr)
                shutil.rmtree(pw / "lanes"), (pw / "tmp").rmdir()

    def test_a_code_copy_that_changes_during_the_job_fails_it(self):
        pw = self.submitted()
        j = self.job(pw, FAULT="replica:77 dirty", CODE=str(pw / "code"))
        self.assertEqual((j.returncode, "all PASS" in j.stdout, "not clean" in j.stdout), (9, True, True), j.stdout[-600:])

    def test_units_come_home_only_from_a_completed_job(self):
        pw = self.submitted()
        j = self.job(pw)
        for state in ("FAILED|3:0", "TIMEOUT|0:0", "NODE_FAIL|0:0", "OUT_OF_MEMORY|0:125", "COMPLETED|1:0", "COMPLETED|0:0\nFAILED|1:0", ""):
            with self.subTest(state):
                r = self.ended(pw, j, STATE=state)
                self.assertEqual((r.returncode, "NO UNITS FETCHED" in r.stderr, r.stdout), (0, True, b""), r.stderr[-800:])
        good = self.ended(pw, j)
        (pw / "units.tar").rename(pw / "elsewhere")      # the right bytes behind a link
        (pw / "units.tar").symlink_to("elsewhere")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, "is no plain file" in r.stderr, r.stdout), (3, True, b""))
        (pw / "units.tar").unlink()
        (pw / "elsewhere").rename(pw / "units.tar")
        (pw / "sent.sha256").rename(pw / "gone")         # a log that is missing is said, and the units still come
        r = self.fetch(pw)
        self.assertEqual((r.returncode, "FETCH-ERROR sent.sha256" in r.stderr, r.stdout == good.stdout), (3, True, True))
        (pw / "gone").rename(pw / "sent.sha256")
        for mode, name in ((0o755, FETCH), (0o755, "."), (0o700, None)):
            self.unpack(good)
            shutil.rmtree(self.d / "closed" / FETCH / "units")
            if name:
                (self.d / "closed" / name).chmod(mode)
            else:
                good.stderr += re.search(r"LIST .*\n", good.stderr).group()
            rc, said, to = self.unpack(good, new=False)
            self.assertEqual((rc, to.exists()), (1, False), said)
        good.stderr = r.stderr
        os.truncate(pw / "units.tar", 268435457)
        self.assertIn("over 256 MiB", self.fetch(pw).stderr)
        os.truncate(pw / "units.tar", len(good.stdout) + 1)
        r = self.fetch(pw)
        self.assertEqual((r.returncode, "not what the job wrote" in r.stderr, r.stdout), (3, True, b""))
        (pw / "units.tar").unlink()
        r = self.fetch(pw)
        self.assertEqual((r.returncode, "is no plain file" in r.stderr, r.stdout), (3, True, b""))
        good.stdout += b"x"                              # a tar cut or changed on the way home
        rc, said, to = self.unpack(good)
        self.assertEqual((rc, "not the tar that the fetch sent" in said, to.exists()), (1, True, False))

    def test_unpacking_takes_only_units(self):
        for names in (["units/a.npz"], ["units/a.npz", "units/a.done", "../x"], ["units/a.npz", "units/a.done", "a.npz"], ["../x.npz", "../x.done"], ["units/b/a.npz", "units/b/a.done"], []):
            b = io.BytesIO()
            with tarfile.open(fileobj=b, mode="w:") as t:
                for n in names:
                    t.addfile(tarfile.TarInfo(n), io.BytesIO())
            r = subprocess.CompletedProcess([], 0, b.getvalue(), f"LIST sha256={hashlib.sha256(b.getvalue()).hexdigest()}\n")
            rc, said, to = self.unpack(r)
            self.assertEqual((rc, to.exists()), (1, False), said)

    def test_the_fetch_waits_for_the_end(self):
        r = self.fetch(self.submitted(), SQ="777\n")
        self.assertEqual((r.returncode, r.stdout, "has not ended" in r.stderr), (2, b"", True))

    def test_what_the_job_refuses(self):
        pw = self.submitted()
        other = pw.with_name("refg1r" + pw.name[6:])
        shutil.copytree(pw, other, symlinks=True)
        self.assertIn("STOP bad PW", self.sh((pw / "job.sh").read_text().replace("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), str(other)).stdout)
        for env in ({"NOCONDA": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 scipy 1.16.4"}, {"ROOM": "83886079"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "STOP" in r.stdout, (pw / "lanes").exists()), (2, True, False), r.stdout)
            (pw / "tmp").rmdir()
        with (pw / "code/nd-unfolding/ibu1/ibu1.py").open("a") as f:
            f.write("#\n")
        r = self.job(pw)
        self.assertEqual((r.returncode, "not clean" in r.stdout, (pw / "lanes").exists()), (2, True, False), r.stdout)
        (pw / "tmp").rmdir()
        with (pw / "weights.tsv").open("a") as f:
            f.write("x\n")
        r = self.job(pw)
        self.assertEqual((r.returncode, "a sent file changed" in r.stdout, (pw / "lanes").exists()), (2, True, False), r.stdout)

    def test_each_refusal_comes_before_any_job(self):
        for env, why in (({"SQ": "5 refg1u PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"), ({"USED": "10096"}, "half the m5425 balance"),
                         ({"FILES": "9999500"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")):
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_input_file_stops_before_any_job(self):
        def stops(why, **k):
            r = self.submit(**k)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        stops("over 100", edit=[("INODE_CAP=900 ", "INODE_CAP=100 ")])
        self.weights[3].write_text("longer")
        stops(f"{self.weights[3]}: NOT THERE, NOT OURS OR ANOTHER SIZE\nweight files with the pinned size: 699 of 700\nSTOP an input file")
        self.weights[3].unlink()
        stops("699 of 700\nSTOP an input file")
        self.weights[3].symlink_to("w4")                 # the link itself is two bytes long, the pinned size
        stops("699 of 700\nSTOP an input file")
        self.weights[3].unlink()
        self.weights[3].write_text("w3")
        self.files[5].write_text("c")
        stops(f"{self.files[5]}: ANOTHER FILE ")
        self.files[5].write_text("i5")
        short = self.sent["weights.tsv"]
        self.sent["weights.tsv"] = b"".join(short.splitlines(True)[1:])
        stops("699 of 699\nSTOP an input file")
        self.sent["weights.tsv"], self.sent["inputs.sha256"] = short, b"".join(self.sent["inputs.sha256"].splitlines(True)[1:])
        stops("700 of 700\nSTOP an input file")

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env, last in (({"T_ACC": "m3246"}, "777"), ({"T_QOS": "shared"}, "777"), ({"T_N": "2"}, "777"), ({"T_TL": "05:00:00"}, "777"), ({"REL": "1"}, "777"),
                          ({"SBFAIL": "1"}, "-u josephrb -n refg1u"), ({"SBOUT": "x"}, "-u josephrb -n refg1u")):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, f"scancel {last}", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "refg1u-20261222T010203Z"), ("fetch", "refg1r-20261222T010203Z")):
            r = self.sh(src, *bad)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", "STOP usage: fetch <PW name>\n"))


class Runner(unittest.TestCase):
    def test_the_projection(self):
        took = {RU.file_name(u): 10.0 for u in RU.FIRST} | {"replica_b1": 20.0}
        hours, per, load = RU.project(UNITS, took, 130.0)
        self.assertEqual((load, per["replica"], set(per)), (50.0, 20.0, {"central", "CV", "replica", "detector", "Flux", "bank", "vertex"}))
        self.assertAlmostEqual(hours, 2 * (50 + (1999 * 20 + (99 + 66 + 7 + 2) * 10) / 24 + 20) / 3600)

    def test_every_unit_is_made_once_and_the_shares_are_alike(self):
        share = RU.lanes(UNITS)
        self.assertEqual(sorted([*RU.FIRST, *(u for x in share for u in x)]), sorted(UNITS))
        self.assertEqual({len(x) for x in share}, {90, 91})
        self.assertLessEqual(max(sum(RU.kind(u) == "Flux" for u in x) for x in share) - min(sum(RU.kind(u) == "Flux" for u in x) for x in share), 1)

    def test_a_kind_without_a_time_stops(self):
        with self.assertRaisesRegex(RU.Stop, "no timed unit for .'closure'"):
            RU.project([*UNITS, "closure:nuwro"], {RU.file_name(u): 1.0 for u in RU.FIRST}, 10.0)

    def test_the_time_already_used_counts(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        first = subprocess.CompletedProcess([], 0)
        with mock.patch.object(RU.subprocess, "run", return_value=first), mock.patch.object(RU, "seconds", return_value={RU.file_name(u): 1 for u in RU.FIRST}), \
                mock.patch.object(RU, "project", return_value=(RU.LIMIT_H - 0.1, {}, 0)), mock.patch.object(RU.time, "time", side_effect=[0, 720]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(RU.main([str(REPO), str(d), str(d)]), 7)

    def test_a_marker_must_name_its_own_unit_and_a_tar_is_never_written_over(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        (d / "u").mkdir()
        (d / "u/central.npz").write_bytes(b"x")
        mark = {"unit": "central", "verdict": "PASS", "sha256": hashlib.sha256(b"x").hexdigest()}
        (d / "u/central.done").write_text(json.dumps(mark))
        RU.check(["central"], d / "u")
        RU.pack(["central"], d / "u", d / "units.tar")
        with self.assertRaisesRegex(RU.Stop, "exists"):
            RU.pack(["central"], d / "u", d / "units.tar")
        (d / "u/central.done").write_text(json.dumps(mark | {"unit": "universe_CV"}))
        with self.assertRaisesRegex(RU.Stop, "isn't a PASS"):
            RU.check(["central"], d / "u")

    def test_the_limits(self):
        """The job ends before Slurm's limit and the declared 5 node-hours; 24 processes fit into the node's 512 GB with their copies."""
        self.assertLess(RU.LIMIT_H, 2.5)
        self.assertLess(RU.LANES * (13.5 + 2.0), 450)
        self.assertEqual(RU.DETECTOR, ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency"))
        self.assertIn(f"DETECTOR_BANDS = {str(RU.DETECTOR).replace(chr(39), chr(34))}\n", (REPO / "nd-unfolding/s1_assemble.py").read_text())


class Generated(unittest.TestCase):
    def test_nothing_is_generated_while_a_pin_is_open(self):
        if not MK.C:
            self.assertRaisesRegex(SystemExit, "not filled in", MK.generate)
        cfg = json.loads(json.dumps(MK.CFG))
        cfg["replay"]["sha256"] = None
        with mock.patch.object(MK, "C", "0" * 40), mock.patch.object(MK, "CFG", cfg):
            self.assertRaisesRegex(SystemExit, "still open in config.json: .'replay'", MK.generate)
        self.assertEqual(set(MK.generate(HEAD)), {"inputs.sha256", "weights.tsv", "cone.txt", "submit_tail.sh", "submit_remote.sh", "connect_refg1u.sh"})

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_refg1u.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_the_frozen_commit_has_todays_program(self):
        names = [f"nd-unfolding/ref_g1_139/{n}" for n in ("ref_g1_139.py", "ref_g1_139_read.py", "config.json", "config-replay135.json")]
        for n in (*names, *MK.CFG["code_sha256"], *MK.CFG["ibu1_code_repinned"], *(p[1:] for p in MK.cone().decode().splitlines() if p.endswith(".json"))):
            then = subprocess.run([GIT, "-C", str(REPO), "show", f"{MK.C}:{n}"], capture_output=True, check=True).stdout
            self.assertEqual(hashlib.sha256(then).hexdigest(), sha(REPO / n), n)

    def test_the_files_are_those_that_cov2d_checked(self):
        """707 paths, none protected (cov2d, 2026-12-24). If this sum changes, cov2d must check the new list."""
        paths = [ln.split(b"\t")[0] for ln in MK.weights().splitlines()] + [ln.split(b"  ")[1] for ln in MK.inputs().splitlines()]
        self.assertEqual((len(set(paths)), hashlib.sha256(b"".join(p + b"\n" for p in sorted(paths))).hexdigest()), (707, "b3c0bdc59bab6d61dfac1e4811340de9b2e3afc05415182d354aee4fd1be8fe9"))

    def test_nothing_deletes(self):
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh")) + MK.tail().decode()
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))
        self.assertIsNone(re.search(r"unlink|rmtree|os\.remove|os\.replace", (PKG / "run_units.py").read_text()))


class Launcher(unittest.TestCase):
    NAME = "connect_refg1u.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("refg1u-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        gen = MK.generate(None if MK.C else HEAD)
        (self.pkg / "submit_remote.sh").write_bytes(gen["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = gen[self.NAME].decode()
        for old in ("small139", "winj139", "feat139", "unpack139"):
            self.assertNotIn(old, src)
        self.assertIn("\nCLOSEDROOT=/home/agent/ibu-chi-data/refg1u-closed\n", src)
        self.assertEqual(str(UN.CLOSED), "/home/agent/ibu-chi-data/refg1u-closed")
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CLOSEDROOT=f"{self.d}/priv/closed", STOPFILE=f"{self.d}/NERSC-STOP", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "priv/closed").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d / "bin", "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d / "bin", "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                               'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d / "bin", "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        pw = "refg1u-20261222T010203Z"
        for rc, *args in [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                          (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "refg1r" + pw[6:]), ("debug",)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").write_text("")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        (self.d / "NERSC-STOP").unlink()
        (self.d / "priv/closed").chmod(0o750)
        self.assertEqual(self.go(self.sha, TOKEN, "fetch", pw).returncode, 3)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch refg1u-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())
            out, = (self.d / "out").glob(f"{mode.split()[0]}-*")
            shut = list((self.d / "priv/closed").rglob("s.out"))
            self.assertEqual((len(shut), (out / "s.out").exists()), (0, True) if mode == "submit" else (1, False))


if __name__ == "__main__":
    unittest.main()
