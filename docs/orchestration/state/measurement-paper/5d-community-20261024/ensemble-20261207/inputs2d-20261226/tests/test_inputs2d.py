"""Tests of inputs2d-20261226 (local; no NERSC, no real event).
    python3 -B tests/test_inputs2d.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository at the frozen commit. The job then runs
from the files it wrote, with the real runner; only the program that makes a file is replaced. That program has its own tests in nd-unfolding/one_program;
one test here runs it in the clone, on made-up events."""
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_inputs2d", PKG / "mk_inputs2d.py")
RI = MK.RI
REPO = MK.REPO
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
LISTING = json.loads(MK.program("inputs.json"))
OTHERS, DETECTOR = MK.variations()
TODO = RI.tasks(LISTING, OTHERS, DETECTOR, "OUT", "NODE")
# the program's stand-in: the files and the record of one call. FAULT: "<task> <what>".
PROGRAM = '''import json, os, signal, sys, time
a = sys.argv[1:]
opt = lambda k: a[a.index(k) + 1]
out = opt("--out")
name = "detector" if a[0] == "detector" else os.path.basename(out).replace("_2v.npz", "").replace(".json", "")
said = os.environ.get("FAULT", "").split()
what = dict(zip(said[::2], said[1::2])).get(name)
open(os.environ["T"] + "/seen", "a").write(json.dumps([name, time.time(), os.environ["OMP_NUM_THREADS"], a, os.getpid()]) + "\\n")
if what == "exit":
    sys.exit("REFUSED: SAID")
if what == "sleep":
    time.sleep(25)
if what == "deaf":
    signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(25)
if what == "slow":
    time.sleep(2)
if what == "long":
    time.sleep(15)
if what == "dirty":
    open(os.environ["CODE"] + "/nd-unfolding/s5c_unfold.py", "a").write("#")
sums = json.load(open(os.environ["T"] + "/sums.json"))
size = os.stat(opt("--root")).st_size if "--root" in a else 0
if a[0] == "events":
    rec, made, done = {"kind": "events", "old_npz_sha256": sums[opt("--old-npz")], "old_bkg_sha256": sums[opt("--old-bkg")], "part": "--part" in a,
                       "central": opt("--old-npz") == opt("--cv-npz"), "root_bytes": size}, [out, opt("--out-bkg")], out[:-4] + ".done"
elif a[0] == "detector":
    os.mkdir(out)
    rec, made, done = {"kind": "detector", "cv_npz_sha256": sums[opt("--cv-npz")], "root_bytes": size}, [out + "/w.npy"], out + "/detector.done"
else:
    if name == "weights_detector":
        assert os.path.exists(opt("--bank") + "/detector.done")
    rec, made, done = {"kind": "weights", "universes": len(opt("--universes").split(",")), "not_finite_or_negative": ["x"] if what == "negative" else []}, [out], out[:-5] + ".done"
if what == "sum":
    rec[next(k for k in rec if k.endswith("sha256"))] = "0" * 64
for m in made:
    open(m, "x").write("{}")
if what != "norecord":
    open(done, "x").write(json.dumps(rec))
'''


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
        show = ('echo "JobId=777 JobName=inputs2d Account=${T_ACC:-m5425} TimeLimit=${T_TL:-02:00:00} QOS=${T_QOS:-regular_1} NumNodes=${T_N:-1} '
                'JobState=PENDING Reason=JobHeldUser x"')
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch ${KIB:-19283522952}  21474836480 32212254720       - ${FILES:-8900000}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {show}',
                     "df": 'echo head; echo "x 1 1 ${ROOM:-200000000} 1% /tmp"',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"'}.items():
            fake_bin(self.d / "bin", n, b)
        fake_bin(self.d / "env/bin", "python3", f'case "$*" in *"numpy, ROOT"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 ROOT ok}}"; exit ;; esac; exec {sys.executable} "$@"')
        # every file of the list, small, under self.root
        self.at = lambda p: str(self.root / p.strip("/").replace("/", "__"))
        self.listing = json.loads(json.dumps(LISTING))
        sums = {self.at(RI.CV[0]): RI.CV[1], self.at(RI.CV_BKG[0]): RI.CV_BKG[1]}
        for f in self.listing["files"]:
            for k in ("root", "old_npz", "old_bkg"):
                f[k] = {"path": self.at(f[k]["path"]), "bytes": f[k]["bytes"] and 3, "sha256": f[k]["sha256"]}
                sums[f[k]["path"]] = f[k]["sha256"]
        d = self.listing["detector_root"]
        self.listing["detector_root"] = {**d, "path": self.at(d["path"]), "bytes": 3}
        for f in [x["root"] for x in self.listing["files"]] + [self.listing["detector_root"]]:
            Path(f["path"]).write_text("abc")
        (self.d / "listing.json").write_text(json.dumps(self.listing))
        (self.d / "sums.json").write_text(json.dumps(sums))
        rows = [ln.split("\t") for ln in MK.files().decode().splitlines()]
        for p, _ in rows:
            Path(self.at(p)).write_text("abc")
        self.sent = {"files.tsv": "".join(f"{self.at(p)}\t{n if n == '-' else 3}\n" for p, n in rows).encode()}
        self.rows = [self.at(p) for p, _ in rows]

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        p = subprocess.Popen(["bash", "-s", *argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
                             env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "TICK": "0.01", **env})
        try:
            out, err = p.communicate(src, timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)          # with everything that it started
            p.communicate()
            raise
        return subprocess.CompletedProcess(p.args, p.returncode, out, err)

    def submit(self, edit=(), **env):
        src = MK.submit(MK.C, self.sent).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, *edits, **env):
        """The sent job with the real runner. The program is the stand-in, the list names the small files."""
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={self.d}/env\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"),
                    ("mktemp -d /tmp/inputs2d.XXXXXX", f"mktemp -d {self.node}/inputs2d.XXXXXX"), ('-B "$PW/run_inputs.py" ', f'-B "{self.d}/runner.py" '))
        cv = ((f'f"{{PS}}/{Path(x).relative_to(P)}"', repr(self.at(x))) for x in (RI.CV[0], RI.CV_BKG[0]))
        (self.d / "runner.py").write_text(subst((pw / "run_inputs.py").read_text(), *cv, ('(code / "nd-unfolding/one_program/inputs.json")', f'Path("{self.d}/listing.json")'),
                                                ('[str(pw / "one_task.py"), str(code)]', f'["{self.d}/program.py"]'), *edits))
        r = self.sh(src, str(pw), SLURM_JOB_ID="777", **env)
        self.assertEqual(list(self.node.iterdir()), [], "the job left its folder in the node's memory")
        return r

    def fetch(self, pw, **env):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name, **env)

    def ended(self, pw, j, **env):
        for x, text in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(text)
        return self.fetch(pw, **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def seen(self):
        return [json.loads(x) for x in (self.d / "seen").read_text().splitlines()]

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^inputs2d-\d{8}T\d{6}Z$")
        return got

    def submitted(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
        return self.pw()

    def again(self, pw):
        for x in ("lanes", "out"):
            shutil.rmtree(pw / x, ignore_errors=True)
        (pw / "tmp").rmdir()
        (self.d / "seen").unlink(missing_ok=True)

    def test_submit_job_and_fetch(self):
        r = self.submit(SA="6|inputs2d|CANCELLED by 1|0\n7|other|COMPLETED|61\n")      # one that never started stops nothing
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, c = self.pw(), self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        self.assertEqual(c[0], f"sbatch --parsable --hold -A m5425 -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t 02:00:00 -J inputs2d --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw}")
        self.assertIn("777|inputs2d|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertIn("input files as recorded: 415 of 415\n", r.stdout)
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 1200)
        j = self.job(pw)
        self.assertEqual((j.returncode, j.stderr), (0, ""), j.stdout[-2000:])
        self.assertEqual((j.stdout.count("\nLOOK "), j.stdout.count(" OK\n"), j.stdout.count("\nDONE ")), (25, 25, 34))
        self.assertRegex(j.stdout, r"\nPLAN 14 tasks at once, 28 left, peak \d+ KiB of \d+ free, expected end after 0 minutes of 110\n")
        self.assertRegex(j.stdout, r"\nTASKS 34 of 34 done\nFILES \d+ KIB \d+\nINPUTS2D rc=0 ")
        seen = self.seen()
        self.assertEqual({(x[0], *x[3]) for x in seen}, {(n, *(a.replace("OUT/", f"{pw}/out/") if "OUT/" in a else self.moved(a) for a in t[0])) for n, t in TODO.items() if n != "central"}
                         | {(n, *a) for n, _, _, a, _ in seen if n == "central"})
        self.assertEqual({x[2] for x in seen}, {"4"})
        self.assertEqual({x[0] for x in seen[:6]}, {"detector", *RI.FIRST})
        self.assertEqual(sorted(x.name for x in pw.iterdir()), sorted(["code", "logs", "lanes", "out", "tmp", "job.jobid", "sent.sha256", *MK.SENT]))
        self.assertTrue((pw / "out/central.done").is_file() and not (pw / "out/central_2v.npz").exists())
        r = self.ended(pw, j)
        self.assertEqual((r.returncode, r.stderr, r.stdout.count("== FILE lanes/"), r.stdout.count(".done\n") // 3, "FETCH-ERROR" in r.stdout), (0, "", 34, 34, False), r.stdout[-800:])
        n = len(self.calls())
        r = self.submit(SA="7|inputs2d|FAILED|61\n")      # Slurm says that such a job has run
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, n), r.stdout[-600:])
        self.assertEqual(self.job(pw).returncode, 2)     # and the job itself never runs twice

    def moved(self, a):
        return self.at(a) if a.startswith(("/pscratch/", "/global/cfs/")) and not a.endswith(("bank_v2", "bank_detector_v2")) else a

    def test_a_task_that_fails_stops_everything(self):
        pw = self.submitted()
        for fault, why, most in (("central exit", "central ended with 1", 6), ("period_PC norecord", "FileNotFoundError", 6), ("shifted_BeamAngleX_0 sum", "another old_npz_sha256", 6),
                                 ("detector exit", "detector ended with 1", 34), ("response_em_m1 sum", "another old_npz_sha256", 33), ("weights_3 negative", "another not_finite_or_negative", 34)):
            with self.subTest(fault):
                t0 = time.time()
                j = self.job(pw, FAULT=fault + " response_zero slow period_PA slow")
                self.assertEqual((j.returncode, f"\nSTOP " in j.stdout, why in j.stdout, fault.split()[0] in j.stdout.split("\nMISSING ")[1].split("\n")[0]), (4, True, True, True), j.stdout[-900:])
                self.assertLess(time.time() - t0, 30)
                self.assertLessEqual(len(self.seen()), most)
                r = self.ended(pw, j)
                self.assertEqual((r.returncode, "REFUSED: SAID" in r.stdout), (0, fault.endswith("exit")))
                self.again(pw)

    def test_a_missing_or_changed_event_file_stops_before_any_task(self):
        pw = self.submitted()
        one = Path(self.listing["files"][3]["root"]["path"])
        for change, why in ((one.unlink, "not there"), (lambda: Path(self.listing["files"][23]["root"]["path"]).write_text("abcd"), "another size"), (lambda: one.write_text(""), "another size")):
            change()
            j = self.job(pw)
            self.assertEqual((j.returncode, why in j.stdout, (pw / "out").exists(), "STOP 1 event-loop files are missing" in j.stdout), (3, True, False, True), j.stdout[-900:])
            one.write_text("abc"), Path(self.listing["files"][23]["root"]["path"]).write_text("abc")
            (pw / "tmp").rmdir()

    def test_the_trial_and_the_plan_are_over_their_time(self):
        pw = self.submitted()
        j = self.job(pw, ("TRIAL_S, STOP_S = 1800, 6600", "TRIAL_S, STOP_S = 1, 6600"), FAULT="response_zero sleep")
        self.assertEqual((j.returncode, "the trial isn't done after 30 minutes" in j.stdout, "PLAN" in j.stdout, len(self.seen())), (7, True, False, 6), j.stdout[-600:])
        self.again(pw)
        j = self.job(pw, ("TRIAL_S, STOP_S = 1800, 6600", "TRIAL_S, STOP_S = 1800, 7"), FAULT="response_zero slow")     # 2 s and 2 rounds of 1.5 x 2 s
        self.assertEqual((j.returncode, "would not end in time" in j.stdout, len(self.seen())), (7, True, 6), j.stdout[-600:])
        self.again(pw)
        j = self.job(pw, ("SPARE = 0.8 ", "SPARE = 1e-9 "))
        self.assertEqual((j.returncode, "one task needs" in j.stdout, len(self.seen())), (7, True, 6), j.stdout[-600:])

    def test_only_as_many_tasks_as_the_memory_allows(self):
        pw = self.submitted()
        j = self.job(pw, ("    return int(next(", "    return 4 * 10 ** 5 or int(next("), ("peak = max(lanes.peak.values())", "peak = 10 ** 5"), FAULT="detector long " + " ".join(f"{n} slow" for n in TODO if n.startswith("response")))
        self.assertEqual((j.returncode, "\nPLAN 3 tasks at once" in j.stdout), (0, True), j.stdout[-600:])
        at = [x[1] for x in self.seen() if x[0].startswith("response") and x[0] != "response_zero"]
        self.assertEqual(max(sum(a <= b < a + 1.9 for a in at) for b in at), 2)      # each lasts 2 s; the detector task is the third
        at = {x[0]: x[1] for x in self.seen()}
        self.assertGreaterEqual(at["weights_detector"], at["detector"] + 15)          # it reads what the detector task makes

    def test_the_job_stops_itself_and_keeps_what_is_done(self):
        pw, t0 = self.submitted(), time.time()
        j = self.job(pw, ("TRIAL_S, STOP_S = 1800, 6600", "TRIAL_S, STOP_S = 1800, 6"), ("KILL_S = 60", "KILL_S = 1"), FAULT="shifted_BeamAngleY_0 sleep response_em_p1 deaf")
        self.assertEqual((j.returncode, "\nTASKS 32 of 34 done\nMISSING shifted_BeamAngleY_0 response_em_p1\nSTOP stopped after 110 minutes\n" in j.stdout), (8, True), j.stdout[-600:])
        self.assertLess(time.time() - t0, 18)
        pid, = (x[4] for x in self.seen() if x[0] == "response_em_p1")
        self.assertRaises(ProcessLookupError, os.kill, pid, 0)
        self.assertTrue((pw / "out/response_em_m1_2v.npz").is_file())

    def test_a_code_copy_that_changes_during_the_job_fails_it(self):
        pw = self.submitted()
        j = self.job(pw, FAULT="weights_0 dirty", CODE=str(pw / "code"))
        self.assertEqual((j.returncode, "TASKS 34 of 34" in j.stdout, "not clean" in j.stdout), (9, True, True), j.stdout[-600:])

    def test_the_real_program_runs_in_the_clone_and_moves_no_access_time(self):
        """one_task.py from the sent files, the program from a clone with only what cone.txt names, 5,000 made-up events. ROOT is an empty stand-in, for `weights` doesn't use it."""
        pw = self.submitted()
        (self.d / "fake/ROOT").mkdir(parents=True)
        (self.d / "fake/ROOT/__init__.py").write_text("from unittest import mock\nimport sys\nsys.modules['ROOT'] = mock.MagicMock()\n")
        r, n = np.random.default_rng(1), 5000
        gen = np.column_stack([r.uniform(0.1, 2, n), r.uniform(2, 40, n), *r.uniform(0.1, 3, (3, n))]).astype(np.float32)
        gen[:2801, 4] = -9999
        w = r.uniform(0.5, 1.5, n)
        np.savez(self.d / "cv.npz", MCgen=gen, pass_truth=np.ones(n, bool), pass_reco=np.ones(n, bool), w_truth=w, w_reco=w)
        bank = self.d / "bank"
        bank.mkdir()
        for k in ("wt", "wr"):
            np.save(bank / f"Flux_0_{k}.npy", (1.25 * w).astype(np.float32))
        used = [self.d / "cv.npz", *bank.iterdir()]
        for f in used:
            os.utime(f, ns=(10 ** 18, f.stat().st_mtime_ns))
        q = subprocess.run([sys.executable, "-B", str(pw / "one_task.py"), str(pw / "code"), "weights", "--cv-npz", str(used[0]), "--old-dir", str(bank), "--bank", str(bank), "--universes", "Flux_0",
                            "--out", str(self.d / "w.json")], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(self.d / "fake")})
        self.assertEqual((q.returncode, q.stderr), (0, ""), q.stderr[-1500:])
        row = json.loads((self.d / "w.json").read_text())["rows"]["Flux_0_wt"]
        self.assertAlmostEqual(row["mean_ratio"], 1.25, 6)
        self.assertEqual({f.stat().st_atime_ns for f in used}, {10 ** 18})
        rec = json.loads((self.d / "w.done").read_text())
        _, want, _ = TODO["weights_0"]
        self.assertEqual(({k: rec[k] for k in want}, want | {"universes": 1}), (want | {"universes": 1},) * 2)
        for cmd in ("events", "detector"):               # every option that a task gives exists there
            name = "period_PC" if cmd == "events" else "detector"
            q = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path[:0] = [sys.argv[1]]; import two_variable_inputs as t; t.events = t.detector = lambda a: print(sorted(k for k, v in vars(a).items() if v)) or 0; "
                                "sys.exit(t.main(sys.argv[2:]))", str(pw / "code/nd-unfolding/one_program"), *TODO[name][0]], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(self.d / "fake")})
            self.assertEqual(q.returncode, 0, q.stderr[-900:])

    def test_the_records_named_here_are_those_that_the_program_writes(self):
        text = MK.program("two_variable_inputs.py")
        for _, want, _ in TODO.values():
            for k in want:
                self.assertIn(f'"{k}": ', text)

    def test_the_list_of_tasks(self):
        self.assertEqual(len(TODO), 34)
        self.assertEqual(sum(n.startswith("shifted_") for n in TODO), 10)
        self.assertEqual(sum(n.startswith("response_") for n in TODO), 11)
        self.assertEqual([n for n in TODO if "--part" in TODO[n][0]], ["period_PA", "period_PB", "period_PC"])
        named = [u for n, t in TODO.items() if n.startswith("weights_") for u in t[0][t[0].index("--universes") + 1].split(",")]
        self.assertEqual((len(named), len(set(named))), (175, 175))
        self.assertEqual((TODO["central"][0][TODO["central"][0].index("--old-npz") + 1], TODO["central"][1]["central"], TODO["period_PA"][1]["central"]), (RI.CV[0], True, False))
        self.assertTrue(TODO["central"][0][-1].startswith("NODE/"))
        self.assertTrue(set(RI.FIRST) < set(TODO))

    def test_what_the_job_refuses(self):
        pw = self.submitted()
        for env, why in (({"ENVV": "python 3.12.1 numpy 1.26.4 ROOT ok"}, "the environment is not"), ({"ROOM": "10485759"}, "STOP under 10485760 KiB"), ({"NOCONDA": "1"}, "STOP conda")):
            j = self.job(pw, **env)
            self.assertEqual((j.returncode, why in j.stdout, (pw / "out").exists()), (2, True, False), j.stdout[-600:])
            (pw / "tmp").rmdir()
        with open(pw / "run_inputs.py", "a") as f:
            f.write("#")
        self.assertEqual((self.job(pw).returncode, (pw / "out").exists()), (2, False))

    def test_what_the_login_step_refuses(self):
        Path(self.rows[7]).write_text("abcd")
        r = self.submit()
        self.assertEqual((r.returncode, f"{self.rows[7]}: NOT THERE" in r.stdout, "414 of 415" in r.stdout, self.calls()), (2, True, True, []), r.stdout[-600:])
        Path(self.rows[7]).unlink()
        Path(self.rows[7]).symlink_to(self.rows[8])
        shutil.rmtree(self.ps), self.ps.mkdir()
        r = self.submit()
        self.assertEqual((r.returncode, f"{self.rows[7]}: NOT THERE" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        Path(self.rows[7]).unlink()
        Path(self.rows[7]).write_text("abc")
        for env, why in (({"SQ": "5 inputs2d PENDING\n"}, "a inputs2d job is queued"), ({"FILES": "9998501"}, "the scratch room is under"), ({"KIB": "21411921921"}, "the scratch room is under"),
                         ({"USED": "10097"}, "above half the m5425 balance"), ({"SA": "9|cov2d-x|RUNNING\n"}, "a cov2d job is unended"), ({"SBATCH_X": "1"}, "Slurm input variable")):
            shutil.rmtree(self.ps), self.ps.mkdir()
            r = self.submit(**env)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), (env, r.stdout[-600:]))
        for env, last in (({"SBFAIL": "1"}, "scancel -u josephrb -n inputs2d"), ({"SBOUT": "what"}, "scancel -u josephrb -n inputs2d"), ({"T_TL": "02:30:00"}, "scancel 777"), ({"T_ACC": "m3246"}, "scancel 777"),
                          ({"T_QOS": "debug"}, "scancel 777"), ({"T_N": "2"}, "scancel 777"), ({"REL": "1"}, "scancel 777")):
            shutil.rmtree(self.ps), self.ps.mkdir()
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1]), (2, last), (env, r.stdout[-600:]))

    def test_the_fetch(self):
        pw = self.submitted()
        self.assertEqual(self.fetch(pw, SQ="777\n").returncode, 2)
        j = self.job(pw)
        (pw / "lanes/central.log").write_text("x" * 1048577)
        (pw / "out/weights_1.done").unlink()
        (pw / "out/weights_1.done").symlink_to("weights_2.done")
        r = self.ended(pw, j)
        self.assertEqual((r.returncode, "FETCH-ERROR lanes/central.log: over 1 MiB" in r.stdout, "FETCH-ERROR out/weights_1.done: not a plain file" in r.stdout), (3, True, True), r.stdout[-600:])
        self.assertIn("\nOUT 2 out/shifted_BeamAngleX_0_2v.npz\n", r.stdout)
        for bad in ("inputs2d-1", "../x", "refg1r-20261226T000000Z"):
            self.assertEqual(self.sh((PKG / "fetch_remote.sh").read_text(), "fetch", bad).returncode, 2)


class Package(unittest.TestCase):
    def test_the_generated_files_are_current(self):
        for name, body in MK.generate().items():
            self.assertEqual((PKG / name).read_bytes(), body, name)

    def test_the_launcher(self):
        text = (PKG / "connect_inputs2d.sh").read_text()
        self.assertIn(f"SL_SHA={MK.sha((PKG / 'submit_remote.sh').read_bytes())}\n", text)
        self.assertIn(f"SF_SHA={MK.sha((PKG / 'fetch_remote.sh').read_bytes())}\n", text)
        for old in ("refg1", "winj139", "REF-G1-139", "units as a tar"):
            self.assertNotIn(old, text)
        self.assertNotIn("/global/cfs", (PKG / "files.tsv").read_text())
        for f, n in (("submit_tail.sh", 0), ("fetch_remote.sh", 0), ("job.sh", 1)):          # the job's one removal is its own folder in the node's memory
            self.assertEqual(len(re.findall(r"(?<!\S)(?:rm|mv|rmdir|unlink)\s", "".join(x for x in (PKG / f).read_text().splitlines(True) if not x.startswith("#")).replace("'rm", " rm"))), n, f)


class Launcher(unittest.TestCase):
    NAME = "connect_inputs2d.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("inputs2d-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        gen = MK.generate()
        (self.pkg / "submit_remote.sh").write_bytes(gen["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = gen[self.NAME].decode()
        for old in ("small139", "winj139", "feat139", "refg1r"):
            self.assertNotIn(old, src)
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", STOPFILE=f"{self.d}/NERSC-STOP", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = MK.sha((self.pkg / self.NAME).read_bytes())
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
        pw = "inputs2d-20261222T010203Z"
        for rc, *args in [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                          (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "refg1r" + pw[8:]), ("debug",)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").write_text("")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        (self.d / "NERSC-STOP").unlink()
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch inputs2d-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())
            out, = (self.d / "out").glob(f"{mode.split()[0]}-*")
            self.assertEqual((out / "s.out").read_text(), "remote\n")


if __name__ == "__main__":
    unittest.main()
