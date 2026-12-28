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
import time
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
# the program's stand-in: a product and a marker per unit, and the line with its time. FAULT: "<unit> <what>", also more than one pair.
PROGRAM = '''import hashlib, json, os, sys, time
a, out = sys.argv, sys.argv[sys.argv.index("--out") + 1]
os.makedirs(out, exist_ok=True)
said = os.environ.get("FAULT", "").split()
faults = dict(zip(said[::2], said[1::2]))
open(os.environ["T"] + "/seen", "a").write(os.environ["TMPDIR"] + " " + " ".join([os.environ["OMP_NUM_THREADS"], a[a.index("--threads") + 1], "config" if "--config" in a else "own"]) + "\\n")
for u in [a[i + 1] for i, x in enumerate(a) if x == "--unit"]:
    n = u.replace("replica:", "replica_b").replace(":", "_")
    bad, what = u, faults.get(u)
    if u == bad and what == "exit":
        sys.exit("refusing: SAID")
    if u == bad and what == "lost":
        continue
    if u == bad and what == "extra":
        open(f"{out}/more.npz", "x")
    if u == bad and what == "ended":
        os.kill(os.getpid(), 15)
    if u == bad and what == "limit":                      # Slurm's signal to everything in the job
        os.killpg(0, 15)
    if u == bad and what == "deaf":                       # it doesn't react to the end at all
        import signal
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(60)
    if u == bad and what == "stubborn":                 # it answers the end with an error of its own
        import signal
        signal.signal(signal.SIGTERM, lambda *_: os._exit(4))
        time.sleep(300)
    if u == bad and what == "sleep":                      # a product without its marker, half of another file, and no end
        open(f"{out}/{n}.npz", "x").write("VALUE")
        open(f"{out}/{n}.npz.partial-1.tmp", "x")
        time.sleep(300)
    if u == bad and what == "dirty":
        open(os.environ["CODE"] + "/nd-unfolding/ibu1/ibu1.py", "a").write("#")
    b = ("VALUE " + n).encode()
    open(f"{out}/{n}.npz", "xb").write(b)
    if u == bad and what == "nomark":
        continue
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
                     "mkdir": f'[ -z "${{NOMKDIR:-}}" ] || [[ "$*" != "$T"/node/* ]] || exit 1; exec {shutil.which("mkdir")} "$@"',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"'}.items():
            fake_bin(self.d / "bin", n, b)
        fake_bin(self.d / "env/bin", "python3", f'case "$*" in *"numpy, scipy"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 scipy 1.16.3}}"; exit ;; esac; exec {sys.executable} "$@"')
        self.files = [self.root / f"i{k}" for k in range(8)]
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
        return subprocess.run(["bash", "-s", *argv], input=src if text else src.encode(), capture_output=True, text=text, timeout=300, start_new_session=True,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(HEAD, self.sent).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, *edits, **env):
        """The sent job. Its runner is the sent one, with the stand-in in place of the program that unfolds."""
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={self.d}/env\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"),
                    ("mktemp -d /tmp/refg1u.XXXXXX", f"mktemp -d {self.node}/refg1u.XXXXXX"), ('-B "$PW/run_units.py" ', f'-B "{self.d}/runner.py" '))
        (self.d / "runner.py").write_text(subst((pw / "run_units.py").read_text(), *edits, ('str(code / "nd-unfolding/ref_g1_139/ref_g1_139_own.py")', repr(str(self.d / "program.py")))))
        r = self.sh(src, str(pw), SLURM_JOB_ID="777", **env)
        self.assertEqual(list(self.node.iterdir()), [], "the job left its folder in the node's memory")      # after every end in these tests
        return r

    def fetch(self, pw, **env):
        r = self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name, text=False, **env)
        r.stderr = r.stderr.decode()
        return r

    def ended(self, pw, j, **env):
        for x, text in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(text)
        return self.fetch(pw, **env)

    def unpack(self, r, new=True, before=()):
        shut = self.d / "closed"
        if new:
            shutil.rmtree(shut, ignore_errors=True)
            shut.mkdir(mode=0o700)
            (shut / FETCH).mkdir(mode=0o700)
            (shut / FETCH / "s.out").write_bytes(r.stdout)
        (self.d / "s.err").write_text(r.stderr)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = UN.main([*before, FETCH, str(self.d / "s.err")], shut)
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
        self.assertEqual(c[0], f"sbatch --parsable --hold -A m5425 -C cpu -N 1 --exclusive --no-requeue --licenses=scratch,cfs -q regular -t 02:30:00 -J refg1u --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw}")
        self.assertIn("777|refg1u|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((r.stdout.count(": OK\n"), [f.name for f in self.files if f.stat().st_atime_ns != OLD]), (8, []))
        self.assertIn("weight files with the pinned size: 700 of 700\n", r.stdout)
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 900)
        j = self.job(pw)
        self.assertEqual((j.returncode, j.stderr), (0, ""), j.stdout[-2000:])
        self.assertIn("2180 units: {'central': 1, 'CV': 1, 'replica': 2000, 'bank': 67, 'Flux': 100, 'detector': 8, 'vertex': 3}; made before: 0\n", j.stdout)
        self.assertRegex(j.stdout, r"\nfirst units: .* one process: 0\.\d+ GB of memory and 0\.00 GB of copies; free on the node: [\d.]+ GB\nPROCESSES 24 of 24: each needs 0\.\d+ GB with the margin of 1\.2\n")
        self.assertRegex(j.stdout, r"\n24 processes ended after [\d.]+ min; ended by the job at 2\.2 h: 0; with an error: {}\nUNITS 2180 of 2180 PASS; units\.tar sha256=[0-9a-f]{64}\nREFG1U rc=0 ")
        seen = (self.d / "seen").read_text().splitlines()      # the copies of the inputs go to the node's memory, with four threads per process
        self.assertEqual((len(seen), len(set(seen))), (25, 1))
        self.assertRegex(seen[0], rf"^{self.node}/refg1u\.\w+/tmp 4 4 own$")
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
        """Every module, pin and record that the units need before the inputs, in a clone with only what cone.txt names. Pins that are still open are left out."""
        code = self.submitted() / "code"
        r = subprocess.run([sys.executable, "-B", "-c", "import json, sys; sys.path.insert(0, sys.argv[1]); import ref_g1_139 as M, ref_g1_139_own; "
                            "cfg = M.load_config(M.CONFIGS['v2']); v = cfg['class_verdicts']; [v.pop(k) for k in list(v) if not v[k]['sha256']]; M.check_verdicts(cfg); "
                            "cfg['replay']['sha256'] and M.check_replay(cfg); lib = M.Lib(cfg); c = lib.ibu1_cfg['contract']; "
                            "assert M.sha256(M.REPO / cfg['listing']['path']) == cfg['listing']['sha256']; assert M.sha256(M.REPO / c['path']) == c['expect_sha256']; "
                            "units = M.parse_units(cfg, sys.argv[2].split()); print(len(units), *(M.unit_name(u) for u in units)); "
                            "assert lib.s1a.functional_matrix(lib.s1a.fine_map(M.REPO / cfg['definition']['path'])).shape[0] == 16",
                            str(code / "nd-unfolding/ref_g1_139"), " ".join(UNITS)], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.split()), (0, ["2180", *map(RU.file_name, UNITS)]), r.stderr[-1500:])

    def again(self, pw):
        for x in ("lanes", "units.tar"):
            (shutil.rmtree if x == "lanes" else Path.unlink)(pw / x)
        (pw / "tmp").rmdir()

    def test_a_projection_above_the_cap_stops_the_job(self):
        pw = self.submitted()
        j = self.job(pw, SECONDS_EACH="95")              # 2 x (2,173 units x 95 s / 24 processes + 95 s) = 4.83 h
        self.assertEqual((j.returncode, "PROCESSES 24 of 24" in j.stdout), (0, True), j.stdout[-600:])
        self.again(pw)
        j = self.job(pw, SECONDS_EACH="99")
        self.assertEqual((j.returncode, "STOP the projection is above the declaration's cap" in j.stdout, (pw / "units.tar").exists()), (7, True, False), j.stdout[-600:])
        self.assertEqual([x.name for x in (pw / "lanes").iterdir()], ["first.log"])
        r = self.ended(pw, j, STATE="FAILED|7:0")
        self.assertEqual((r.returncode, r.stdout, "NO UNITS FETCHED" in r.stderr, "projection for the rest" in r.stderr), (0, b"", True, True))

    def test_only_as_many_processes_as_the_memory_allows(self):
        pw = self.submitted()
        j = self.job(pw, SLURM_MEM_PER_NODE="70")        # MiB; the stand-in needs 10 to 20 of them
        n = int(re.search(r"\nPROCESSES (\d+) of 24: ", j.stdout).group(1))
        need = float(re.search(r"each needs ([\d.]+) GB", j.stdout).group(1))
        self.assertEqual((j.returncode, "UNITS 2180 of 2180 PASS" in j.stdout, len(list((pw / "lanes").glob("lane*.log")))), (0, True, n), j.stdout[-600:])
        self.assertTrue(1 <= n < 24 and n * (need - 0.005) * 1e9 <= 70 * 2 ** 20 < (n + 1) * (need + 0.005) * 1e9, j.stdout)
        self.again(pw)
        j = self.job(pw, SLURM_MEM_PER_NODE="5")
        self.assertEqual((j.returncode, "STOP not even one process fits" in j.stdout, (pw / "units.tar").exists()), (7, True, False), j.stdout[-600:])

    def test_a_job_that_stops_itself_and_a_second_one_for_the_rest(self):
        pw = self.submitted()
        t0 = time.time()
        j = self.job(pw, ("STOP_H = 2.2 ", "STOP_H = 0.005 "), FAULT="replica:77 sleep")
        self.assertLess(time.time() - t0, 60)
        self.assertEqual((j.returncode, "ended by the job at 0.005 h: 1; with an error: {}\n" in j.stdout, "\nPART: the job stopped itself after 0.005 h, and " in j.stdout), (0, True, True), j.stdout[-600:])
        lost = re.search(r"\nMISSING (.*)\n", j.stdout).group(1).split()
        self.assertIn("replica:77", lost)
        self.assertLess(len(lost), 92)
        self.assertIn(f"\nUNITS {2180 - len(lost)} of 2180 PASS; units.tar sha256=", j.stdout)
        one = self.ended(pw, j)
        self.assertEqual((one.returncode, len(one.stdout) > 0), (0, True), one.stderr[-600:])
        self.assertRegex(one.stderr.partition("\nLIST sha256=")[2], rf"^[0-9a-f]{{64}}\nUNITS {2180 - len(lost)} of 2180 PASS; .*\nMISSING .*replica:77.*\nPART: ")
        self.assertEqual(self.unpack(one)[:2], (0, f"{2180 - len(lost)} units in {self.d}/closed/{FETCH}/units\n"))
        old = "fetch-20270102T010203Z"                   # it goes under an earlier name, and the second job's fetch beside it
        (self.d / "closed" / FETCH).rename(self.d / "closed" / old)
        (self.d / "one.err").write_text(one.stderr)
        self.clear()
        self.sent["made.txt"] = "".join(f"{u}\n" for u in UNITS if u not in lost).encode()
        pw = self.submitted()
        j = self.job(pw)
        self.assertEqual((j.returncode, f"\nUNITS {len(lost)} of {len(lost)} PASS; " in j.stdout, f"made before: {2180 - len(lost)}\n" in j.stdout), (0, True, True), j.stdout[-600:])
        two = self.ended(pw, j)
        (self.d / "closed" / FETCH).mkdir(mode=0o700)
        (self.d / "closed" / FETCH / "s.out").write_bytes(two.stdout)
        rc, said, to = self.unpack(two, new=False, before=(old, str(self.d / "one.err")))
        self.assertEqual((rc, said), (0, f"2180 units in {to}\n"))
        self.assertEqual({p.name for p in to.iterdir()}, {f"{RU.file_name(u)}.{x}" for u in UNITS for x in ("npz", "done")})
        shutil.rmtree(to)
        rc, said, to = self.unpack(two, new=False, before=(FETCH, str(self.d / "s.err")))      # the same units twice
        self.assertEqual((rc, to.exists()), (1, False), said)

    def test_a_process_that_something_else_ended(self):
        """The node or Slurm can end a process with the same signal as this job at its limit. Then it's an error."""
        pw = self.submitted()
        j = self.job(pw, FAULT="replica:77 ended")
        self.assertEqual((j.returncode, "with an error: {" in j.stdout, ": -15}" in j.stdout), (3, True, True), j.stdout[-600:])

    def test_an_error_at_the_time_limit_is_an_error(self):
        j = self.job(self.submitted(), ("STOP_H = 2.2 ", "STOP_H = 0.005 "), FAULT="replica:77 stubborn")
        self.assertEqual((j.returncode, "at 0.005 h: 1; with an error: {" in j.stdout, ": 4}" in j.stdout), (3, True, True), j.stdout[-600:])

    def test_a_unit_lost_without_a_reason_is_an_error_beside_a_planned_stop_too(self):
        share, = (x for x in RU.lanes([u for u in UNITS if u not in RU.first_of_each(UNITS)], 24) if "replica:77" in x)
        self.assertNotIn("replica:78", share)
        j = self.job(self.submitted(), ("STOP_H = 2.2 ", "STOP_H = 0.005 "), FAULT="replica:77 sleep replica:78 lost")
        self.assertEqual((j.returncode, "at 0.005 h: 1; with an error: {}\n" in j.stdout, "STOP 1 units are missing without a reason ['replica:78'], and 0 files are wrong" in j.stdout),
                         (5, True, True), j.stdout[-600:])

    def test_a_process_that_does_not_end_costs_no_finished_unit(self):
        pw, t0 = self.submitted(), time.time()
        j = self.job(pw, ("STOP_H = 2.2 ", "STOP_H = 0.005 "), ("GRACE_S = 180 ", "GRACE_S = 2 "), FAULT="replica:77 deaf")
        self.assertLess(time.time() - t0, 50)
        self.assertRegex(j.stdout, r"\n1 processes didn't end by themselves within 2 s and were ended hard: \[\d+\]\n24 processes ended after ")
        self.assertRegex(j.stdout, r"ended by the job at 0\.005 h: 1; with an error: {}\nUNITS 2[01]\d\d of 2180 PASS; units\.tar sha256=")
        self.assertEqual((j.returncode, "\nPART: " in j.stdout, (pw / "units.tar").exists()), (0, True, True), j.stdout[-600:])

    def test_the_node_folder_goes_at_slurms_time_limit_too(self):
        """job() looks at the node's folder after every run: a good one, one with a failed unit, one that stops for too little room, and this one."""
        pw = self.submitted()
        j = self.job(pw, FAULT="replica:77 limit")
        self.assertEqual((j.returncode, "\nPROCESSES 24 of 24" in j.stdout, "REFG1U rc=" in j.stdout, (pw / "units.tar").exists()), (143, True, False, False), j.stdout[-600:])

    def test_a_unit_that_fails_stops_the_job(self):
        pw = self.submitted()
        for fault, rc, why, n in (("central exit", 3, "the first process ended with 1", 0), ("universe:CV lost", 5, "didn't time every unit", 0), ("replica:77 exit", 3, "1 processes failed", None),
                                  ("replica:77 lost", 5, "1 units are missing without a reason ['replica:77'], and 0 files are wrong", 2179),
                                  ("replica:77 nomark", 5, "1 units are missing without a reason ['replica:77'], and 0 files are wrong", 2179),
                                  ("replica:77 extra", 5, "0 units are missing without a reason [], and 1 files are wrong: ['more.npz']", 2180),
                                  ("universe:Flux:5 fail", 5, "1 files are wrong: ['universe_Flux_5.done']", 2179), ("vertex:gibuu sum", 5, "1 files are wrong: ['vertex_gibuu.done']", 2179)):
            with self.subTest(fault):
                j = self.job(pw, FAULT=fault)
                self.assertEqual((j.returncode, why in j.stdout, (pw / "units.tar").exists()), (rc, True, n != 0), j.stdout[-600:])
                if n:
                    self.assertIn(f"\nUNITS {n} of 2180 PASS; ", j.stdout)
                r = self.ended(pw, j, STATE=f"FAILED|{rc}:0")
                self.assertEqual((r.stdout, "NO UNITS FETCHED" in r.stderr, "refusing: SAID" in r.stderr), (b"", True, fault.endswith("exit")))
                shutil.rmtree(pw / "lanes"), (pw / "tmp").rmdir(), (pw / "units.tar").unlink(missing_ok=True)

    def test_a_code_copy_that_changes_during_the_job_fails_it(self):
        pw = self.submitted()
        j = self.job(pw, FAULT="replica:77 dirty", CODE=str(pw / "code"))
        self.assertEqual((j.returncode, "2180 of 2180 PASS" in j.stdout, "not clean" in j.stdout), (9, True, True), j.stdout[-600:])

    def test_units_come_home_only_from_a_completed_job(self):
        pw = self.submitted()
        j = self.job(pw)
        for state in ("FAILED|3:0", "FAILED|5:0", "FAILED|8:0", "FAILED|9:0", "TIMEOUT|0:0", "CANCELLED|0:8", "NODE_FAIL|0:0", "OUT_OF_MEMORY|0:125", "COMPLETED|1:0", "COMPLETED|0:0\nFAILED|1:0", ""):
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

    def test_the_wrong_log_is_refused(self):
        r = subprocess.CompletedProcess([], 0, b"", "")
        self.unpack(r)
        (self.d / "bytes").write_bytes(b"\xff\xfeVALUE")
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = UN.main([FETCH, str(self.d / "bytes")], self.d / "closed")
        self.assertEqual((rc, said.getvalue()), (1, "REFUSED: a file is not what it should be; is SERR the fetch's s.err?\n"))

    def test_the_fetch_waits_for_the_end(self):
        r = self.fetch(self.submitted(), SQ="777\n")
        self.assertEqual((r.returncode, r.stdout, "has not ended" in r.stderr), (2, b"", True))

    def test_what_the_job_refuses(self):
        pw = self.submitted()
        other = pw.with_name("refg1r" + pw.name[6:])
        shutil.copytree(pw, other, symlinks=True)
        self.assertIn("STOP bad PW", self.sh((pw / "job.sh").read_text().replace("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), str(other)).stdout)
        for env in ({"NOCONDA": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 scipy 1.16.4"}, {"ROOM": "83886079"}, {"NOMKDIR": "1"}):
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
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)

    def test_the_first_units_and_the_shares(self):
        first = RU.first_of_each(UNITS)
        self.assertEqual(first, ["central", "universe:CV", "replica:1", "universe:2p2h:0", "universe:Flux:0", "universe:GEANT_Neutron:0", "vertex:genie_mec"])
        left = [u for u in UNITS if u not in first]
        for n, sizes in ((24, {90, 91}), (7, {310, 311})):
            share = RU.lanes(left, n)
            self.assertEqual((sorted(u for x in share for u in x), len(share), {len(x) for x in share}), (sorted(left), n, sizes))
            flux = [sum(RU.kind(u) == "Flux" for u in x) for x in share]
            self.assertLessEqual(max(flux) - min(flux), 1)
        self.assertEqual(RU.lanes(["central"], 24), [["central"]])

    def test_the_projection(self):
        left = [u for u in UNITS if u not in RU.first_of_each(UNITS)]
        per = dict.fromkeys(("central", "CV", "detector", "Flux", "bank", "vertex"), 10.0) | {"replica": 20.0}
        for n in (24, 5):
            self.assertAlmostEqual(RU.project(left, per, 50.0, n), 2 * (50 + (1999 * 20 + (99 + 66 + 7 + 2) * 10) / n + 20) / 3600)

    def test_what_is_measured(self):
        """A process that takes 200 MB of memory, puts 30 MB of copies into the folder and removes them before its end."""
        (self.d / "in").mkdir()
        code = f"import os, time; x = bytearray(200_000_000); x[::4096] = b'1' * len(x[::4096]); p = {str(self.d / 'in/c')!r}; f = open(p, 'wb'); f.write(x[:30_000_000]); f.close(); time.sleep(1); os.unlink(p)"
        rc, memory, copies = RU.watch(subprocess.Popen([sys.executable, "-c", code]), self.d)
        self.assertEqual((rc, copies), (0, 30_000_000))
        self.assertTrue(200e6 < memory < 260e6, memory)
        self.assertEqual(RU.watch(subprocess.Popen([sys.executable, "-c", "raise SystemExit(4)"]), self.d)[0], 4)

    def test_the_free_memory(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("SLURM_MEM_PER_NODE", None)
            free = RU.free_memory()
            self.assertTrue(1e8 < free < os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
            for value, want in (("100", 100 * 2 ** 20), ("0", None), ("999999999", None)):
                os.environ["SLURM_MEM_PER_NODE"] = value
                self.assertTrue(RU.free_memory() == want if want else RU.free_memory() > free / 2)

    def test_24_processes_only_with_the_margin(self):
        for free, n in ((24 * 18_000_000_000, 24), (24 * 18_000_000_000 - 1, 23), (10 ** 13, 24), (18_000_000_000, 1)):
            rc, said = self.go_with(free)
            self.assertEqual((rc, f"PROCESSES {n} of 24: each needs 18.00 GB" in said), (7, True), said)
        self.assertIn("not even one process fits", self.go_with(17_999_999_999)[1])

    def go_with(self, free, hours=99, clock=None):
        (self.d / "made.txt").write_text("\n")
        shutil.rmtree(self.d / "lanes", ignore_errors=True)
        said = io.StringIO()
        with mock.patch.multiple(RU, watch=lambda _, copies: (0, 13_500_000_000, 1_500_000_000 if copies == self.d / "tmp" else 0), start=lambda *_: None, free_memory=lambda: free, project=lambda *_: hours,
                                 seconds=lambda _: {RU.file_name(u): 1 for u in RU.first_of_each(UNITS)}), \
                mock.patch.object(RU.time, "time", side_effect=clock or [0, 1]), contextlib.redirect_stdout(said):
            return RU.main([str(REPO), str(self.d), str(self.d)]), said.getvalue()

    def test_the_time_already_used_counts(self):
        self.assertEqual(self.go_with(10 ** 13, RU.CAP_H - 0.1, [0, 720])[0], 7)     # 0.2 h are gone

    def test_a_wrong_list_of_made_units(self):
        for made in ("central central", "replica:2001", "closure:nuwro", " ".join(UNITS)):
            (self.d / "made.txt").write_text(made)
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(RU.main([str(REPO), str(self.d), str(self.d)]), 5)
            self.assertIn("STOP the list of units", said.getvalue())

    def test_what_counts_as_finished(self):
        u, sums = self.d / "u", hashlib.sha256(b"x").hexdigest()
        u.mkdir()
        for n in ("central", "universe_CV", "replica_b1", "replica_b2", "replica_b3"):
            (u / f"{n}.npz").write_bytes(b"x")
        mark = {"verdict": "PASS", "sha256": sums}
        (u / "central.done").write_text(json.dumps(mark | {"unit": "central"}))
        (u / "universe_CV.done").write_text(json.dumps(mark | {"unit": "central"}))       # another unit's marker
        (u / "replica_b1.done").write_text('{"unit": "repl')                            # ended while it was written
        (u / "replica_b3.done").write_text(json.dumps(mark | {"unit": "replica_b3", "verdict": "FAIL"}))
        (u / "replica_b2.npz.partial-77.tmp").write_bytes(b"")
        (u / "replica_b4.done").write_text(json.dumps(mark | {"unit": "replica_b4"}))     # no product
        (u / "central.txt").write_bytes(b"")
        units = ["central", "universe:CV", *(f"replica:{b}" for b in range(1, 6))]
        self.assertEqual(RU.finished(units, u), (["central"], ["replica:1", "replica:2", "replica:5"], ["central.txt", "replica_b3.done", "replica_b4.done", "universe_CV.done"]))
        RU.pack(["central"], u, self.d / "units.tar")
        with self.assertRaisesRegex(RU.Stop, "exists"):
            RU.pack(["central"], u, self.d / "units.tar")

    def test_the_limits(self):
        """The job ends itself before Slurm's limit, and the margin and the cap are the director's and the declaration's."""
        self.assertEqual((RU.STOP_H, RU.CAP_H, RU.MARGIN, RU.LANES, RU.GRACE_S), (2.2, 5.0, 1.2, 24, 180))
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
        for k, v in (("the map", {"map_sha256": None}), ("the lists of changed columns", {"columns": [{"sha256": "1" * 64}, {"sha256": None}]})):
            with mock.patch.object(MK, "C", "0" * 40), mock.patch.object(MK, "OWN", {**MK.OWN, **v}):
                self.assertRaisesRegex(SystemExit, k, MK.generate)

    def test_the_map_is_one_of_the_input_files(self):
        with mock.patch.object(MK, "OWN", {**MK.OWN, "map": "/p/miss_map.npz", "map_sha256": "1" * 64}):
            self.assertEqual(MK.inputs().splitlines()[7:], [b"1" * 64 + b"  /p/miss_map.npz"])
        self.assertEqual(set(MK.generate(HEAD)), {"inputs.sha256", "weights.tsv", "cone.txt", "submit_tail.sh", "submit_remote.sh", "connect_refg1u.sh"})

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_refg1u.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skip("has run (fetched 27 December 2026, read 28 December); the record holds the programs at the frozen commit; the director, 2026-12-28")
    def test_the_frozen_commit_has_todays_program(self):
        names = [f"nd-unfolding/ref_g1_139/{n}" for n in ("ref_g1_139.py", "ref_g1_139_read.py", "config.json", "config-replay135.json")]
        for n in (*names, *MK.OWN["code_sha256"], *MK.CFG["code_sha256"], *MK.CFG["ibu1_code_repinned"], *(p[1:] for p in MK.cone().decode().splitlines() if p.endswith(".json"))):
            then = subprocess.run([GIT, "-C", str(REPO), "show", f"{MK.C}:{n}"], capture_output=True, check=True).stdout
            self.assertEqual(hashlib.sha256(then).hexdigest(), sha(REPO / n), n)

    def test_the_files_are_those_that_cov2d_checked(self):
        """707 paths, none protected (cov2d, 2026-12-24), and the map. If this sum changes, cov2d must check the new list."""
        with mock.patch.object(MK, "OWN", {**MK.OWN, "map_sha256": None}):
            paths = [ln.split(b"\t")[0] for ln in MK.weights().splitlines()] + [ln.split(b"  ")[1] for ln in MK.inputs().splitlines()]
        self.assertEqual((len(set(paths)), hashlib.sha256(b"".join(p + b"\n" for p in sorted(paths))).hexdigest()), (707, "b3c0bdc59bab6d61dfac1e4811340de9b2e3afc05415182d354aee4fd1be8fe9"))

    def test_nothing_deletes(self):
        """Only the job's own folder in the node's memory goes, in this one line."""
        job, line = (PKG / "job.sh").read_text(), "\ntrap 'rm -rf -- \"${NODE:?}\"' EXIT "
        self.assertEqual((job.count(line), len(re.findall(r"\bNODE=", job)), job.count("\nNODE=$(mktemp -d /tmp/refg1u.XXXXXX) || ")), (1, 1, 1))
        own = job.replace(line, "\n") + (PKG / "fetch_remote.sh").read_text() + MK.tail().decode()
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
