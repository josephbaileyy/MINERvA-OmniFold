#!/usr/bin/env python3
"""Tests of CAUSE-RUN's launch package. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_cause_launch.py [-v]

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the real files of
files.txt from the working tree. One test runs the program's own test file for real from the clone; elsewhere a stand-in answers for it. The
launcher runs with a stand-in ssh that records what it was given.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
sys.path.insert(0, str(PKG))
import mk_cause as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
VERS = "python 0 numpy 0 lightgbm 0"
TABLE = json.dumps({"schema": "science-t1g-truth/2", "status": "MADE-UP-TABLE", "axes": ["pt", "pz", "eavail", "q3", "w"], "outside": 1.1, "a": 1.0,
                    "factors": [{"axes": [0, 1], "edges": [[0, 1, 4.5], [1.5, 60]], "values": [[1.1], [0.9]]}]}).encode()  # no last line break
MARK = "MADE-UP-TABLE"
GIT = shutil.which("git")
N = len(re.findall(r"^    def test_", (REPO / MK.TESTS).read_text(), re.M))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def git(repo, *a):
    return subprocess.run([GIT, "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-c", "core.hooksPath=/dev/null", *a],
                          capture_output=True, text=True, check=True).stdout.strip()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="cause-launch-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.repo = cls.base / "repo"
        for f in (PKG / "files.txt").read_text().split():
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / f, cls.repo / f)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        first = subprocess.run([GIT, "-C", str(REPO), "cat-file", "blob", f"{MK.BASE}:{MK.FIRST}"], capture_output=True, check=True).stdout
        (cls.repo / MK.FIRST).parent.mkdir(parents=True, exist_ok=True)
        (cls.repo / MK.FIRST).write_bytes(first)
        git(cls.repo, "init", "-q")
        git(cls.repo, "add", "-A")
        git(cls.repo, "commit", "-qm", "made up")
        cls.c = git(cls.repo, "rev-parse", "HEAD")
        cls.first_commit = old = MK.BASE
        MK.BASE = cls.c
        cls.addClassCleanup(setattr, MK, "BASE", old)
        cls.gen = {f: MK.generate(str(cls.repo), None if f == "first" else TABLE, cls.c, f, "none" if f == "first" else sha(TABLE))
                   for f in ("all", "first", "second")}

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        for x in ("ps", "shm", "bin", "in"):
            (self.d / x).mkdir()

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "CAUSE_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=100,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})

    def tool(self, name, body):
        (self.d / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.d / "bin" / name).chmod(0o755)


class Submit(Base):
    def setUp(self):
        super().setUp()
        self.ps, self.shm = self.d / "ps", self.d / "shm"
        old = subprocess.run(["bash", "-c", "sed -n \"/^put inputs.txt /,/^@@END/p\" | sed '1d;$d'"], input=self.gen["all"]["submit_all.sh"],
                             capture_output=True).stdout.decode()
        self.rows = [x.split() for x in old.splitlines()]
        new = "".join(f"{need} {self.d}/in/{i}\n" for i, (need, _) in enumerate(self.rows))
        for i in range(len(self.rows)):
            (self.d / f"in/{i}").write_text("made up")
        self.inputs = (old, new)
        row = ('echo "JobId=777 JobName=cause_run Account=m5425 TimeLimit=${TLIM:-$(cat "$T/tl")} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} '
               'JobState=PENDING Reason=${WHY:-JobHeldUser} x"')
        for n, b in {
                "squeue": 'echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then printf "%s" "$SQ2"; else printf "%s" "${SQ:-}"; fi',
                "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                "lfs": 'echo "      /pscratch ${KIB:-19000000000}  21474836480 32212254720       - ${FILES:-9000000}  10000000 11000000       -"',
                "sbatch": 'echo "sbatch $*" >> "$T/calls"; sed "s/.* -t \\([0-9:]*\\) .*/\\1/" <<< "$*" > "$T/tl"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
                "scancel": 'echo "scancel $*" >> "$T/calls"',
                "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{RELRC:-0}}"; fi; {row}',
                "python3": f'case "$*" in *"numpy, lightgbm"*) echo "{VERS}"; exit 0 ;; *run_tests.py*) [ -n "${{REAL:-}}" ] || '
                           f'{{ [ -z "${{LITTER:-}}" ] || echo x > litter.txt; echo "Ran ${{NT:-{N}}} tests in 1s"; echo "${{TOUT:-OK}}"; exit "${{TRC:-0}}"; }} ;; esac\n'
                           f'exec {sys.executable} "$@"'}.items():
            self.tool(n, b)

    def script(self, form="all"):
        old, new = self.inputs
        return subst(self.gen[form][f"submit_{form}.sh"].decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"),
                     ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                     ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                     ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                     (sha(old.encode()), sha(new.encode())), (old, new))

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def stops(self, why, cancelled=None, form="all", keep=False, **env):
        if not keep:  # two trials in one second would get the same folder name
            for x in self.ps.iterdir():
                shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        r = self.sh(self.script(form), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        self.assertEqual(bool(self.calls()), bool(cancelled))
        self.assertEqual(list(self.shm.iterdir()), [])
        return r

    def good(self, form, limit, **env):
        truth, before = "none" if form == "first" else sha(TABLE), set(self.ps.iterdir())
        r = self.sh(self.script(form), "submit", SQ="1 cov2d_x RUNNING\n", **env)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        pw, = set(self.ps.iterdir()) - before
        self.assertTrue(pw.name.startswith(f"cause-{form}-"))
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", f"-t {limit}", "-J cause_run", "--licenses=scratch,cfs",
                  f"{pw}/code/nd-unfolding/cause_run/sbatch_cause.sh {pw}/code {self.c} {pw}/run {form} {truth}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|cause_run|PENDING\nSUBMITTED job=777 PW={pw} form={form} truth={truth}\n", r.stdout)
        self.assertFalse((pw / "code/not-listed.txt").exists())
        self.assertNotIn(MARK, r.stdout + r.stderr)
        self.assertEqual(list(self.shm.iterdir()), [])
        return pw, r

    def test_a_good_submit_with_the_programs_own_tests_then_the_job_script(self):
        pw, r = self.good("all", "01:12:00", REAL="1")
        self.assertRegex(r.stdout, rf"TEST rc=0 seconds=\d+: Ran {N} tests in \S+ OK\n")
        self.assertEqual((pw / "run/truth.json").read_bytes(), TABLE)
        job = ["bash", str(pw / "code/nd-unfolding/cause_run/sbatch_cause.sh"), str(pw / "code"), self.c, str(pw / "run"), "all", sha(TABLE)]
        env = {"PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "SCRATCH": str(pw), "CAUSE_SMOKE": str(self.shm),
               "PYTHONDONTWRITEBYTECODE": "1"}
        j = subprocess.run(job, env={**env, "SQ": "smoke|cause_run|RUNNING\n9|cause_run|PENDING\n"}, capture_output=True, text=True)
        self.assertIn("refusing: a job named cause_run* is there", j.stderr)
        self.assertFalse((pw / "run/log").exists())

    def test_a_good_submit_without_a_table(self):
        pw, _ = self.good("first", "01:00:00")
        self.assertFalse((pw / "run/truth.json").exists() or (pw / "truth.b64").exists())
        self.assertNotIn(b"truth.b64 ", self.gen["first"]["submit_first.sh"].split(b"cp \"$PW/fence.txt\"")[0])

    def test_the_second_submit(self):
        """Allowed once, after a first job that has ended; every other second submit is refused."""
        self.stops("the form second needs exactly one earlier submit, of the form first: []", form="second", keep=True)
        pw, _ = self.good("first", "01:00:00")
        for form in ("first", "all"):
            self.stops("already submitted: ", form=form, keep=True)
        self.stops("the first job has not ended with its checks", form="second", keep=True)
        (pw / "run/log").mkdir()
        (pw / "run/log/check.json").write_text("{}")
        (self.d / "calls").unlink(missing_ok=True)
        self.good("second", "00:48:00")
        for form in ("all", "first"):
            self.stops("already submitted: ", form=form, keep=True)
        self.stops("the form second needs exactly one earlier submit", form="second", keep=True)

    def test_the_queue_and_the_room(self):
        self.stops("fenced jobs are queued or running: 5 cause_run", SQ="5 cause_run PENDING\n")
        self.stops("iris: 1.2 node-h is above half", USED="10098")
        self.stops("the scratch room is under", FILES="9999500")
        self.stops("with this run, scratch would be above", FILES="9199401")
        self.stops("with this run, scratch would be above", KIB="19754752410")
        self.assertEqual(list(self.ps.iterdir()), [])  # each stops before it makes a folder
        self.stops("fenced jobs are queued or running: 6 cause_run", SQ2="6 cause_run PENDING\n")  # it came during the tests

    def test_the_environment_the_tests_and_the_clone(self):
        for env in (dict(TRC="1", TOUT="FAILED (failures=1)"), dict(NT=str(N - 1)), dict(TOUT="OK (skipped=1)"), dict(TRC="124")):
            self.stops("the tests did not pass; nothing was submitted", **env)
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.tool("python3", 'echo "python 3.9"')
        self.stops("the job's Python is not")

    def test_the_inputs(self):
        for i, (need, _) in enumerate(self.rows):
            if need == "optional":
                (self.d / f"in/{i}").unlink()
        self.assertEqual([n for n, _ in self.rows].count("optional"), 2)
        _, r = self.good("all", "01:12:00")
        self.assertEqual(r.stdout.count("the job tries its second place"), 2)
        self.assertNotIn("/global/cfs", self.gen["all"]["submit_all.sh"].decode())
        (self.d / "in/0").unlink()
        self.stops("no input ")

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n cause_run"
        self.stops("sbatch failed and printed [777]", cancelled=by_name, SBRC="1")
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=01:12:00", cancelled="scancel 777", TLIM="02:00:00")
        for x in ({"QOS": "debug"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")


class Fetch(Base):
    def setUp(self):
        super().setUp()
        self.tool("sacct", "echo 777")
        self.src = subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.d}/ps\n"))
        self.pw = self.d / "ps/cause-first-20261226T000000Z"
        log = self.pw / "run/log"
        log.mkdir(parents=True)
        for x in ("logs", "run/runs"):
            (self.pw / x).mkdir()
        for n, t in {"job.jobid": "777\n", "logs/job-777.out": "x\n", "logs/job-777.err": "", "sent.sha256": "x\n", "run/stage.json": "{}\n",
                     "run/truth.json": "PRIVATE\n", "run/runs/C0.npz": "PRIVATE\n", "run/log/pretasks.txt": "fit_B0\n", "run/log/fit_B0.log": "fitted\n", "run/log/queue.txt": "C0\nB4_em_m1\nB5_em_m1\n", "run/log/C0.start": "1\n",
                     "run/log/C0.end": "2\n", "run/log/B4_em_m1.failed": "9\n", "run/log/B4_em_m1.log": "why\n", "run/log/B5_em_m1.left": "3\n",
                     "run/log/check.json": '{"pass": true}\n', "run/log/SHA256SUMS": f"{sha(b'PRIVATE' + bytes([10]))}  runs/C0.npz\n"}.items():
            (self.pw / n).write_text(t)

    def test_fetch_prints_no_product(self):
        r = self.sh(self.src, "fetch", self.pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for x in ("-- fit_B0\nfitted", "C0 start=1", "B4_em_m1 start=none end=none FAILED 9", "why", "B5_em_m1 start=none end=none not started (no time left, or STOP)", '{"pass": true}', "8 run/runs/C0.npz"):
            self.assertIn(x, r.stdout)
        self.assertNotIn("PRIVATE", r.stdout + r.stderr)
        self.assertEqual(self.sh(self.src, "fetch", "met139-20261226T000000Z").returncode, 2)

    def test_copy_is_a_tar_of_checked_products_without_the_table(self):
        tar = self.d / "x.tar"
        env = {"PATH": f"{self.d}/bin:{os.environ['PATH']}"}
        r = subprocess.run(["bash", "-s", "copy", self.pw.name], input=self.src.encode(), capture_output=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        tar.write_bytes(r.stdout)
        names = subprocess.run(["tar", "-tf", str(tar)], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(names, ["runs/", "runs/C0.npz", "log/SHA256SUMS", "log/check.json", "stage.json"])
        (self.pw / "run/runs/C0.npz").write_text("changed\n")
        self.assertEqual(self.sh(self.src, "copy", self.pw.name).returncode, 2)


class Launcher(Base):
    """The launcher with its constants moved into the test's folder and a stand-in ssh."""

    def setUp(self):
        super().setUp()
        d = self.d
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(d / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(d / "key")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-s", str(d / "ca"), "-I", "t", "-n", "t", "-V", "-5m:+3h", str(d / "key.pub")], check=True)
        (d / "hub").mkdir()
        (d / "lock").write_text("token=ACK-COV2D-T1\n")
        (d / "submit_all.sh").write_bytes(self.gen["all"]["submit_all.sh"])
        self.tool("ssh", 'echo "${@: -1}" >> "$T/ssh"; cat > "$T/sent"; echo done')
        (d / "psu").mkdir()
        (d / "mid").write_text("0" * 31 + "1\n")
        self.where = d / "co"
        self.where.mkdir()
        git(self.where, "init", "-q")
        hosts = self.where / "docs/orchestration/fleet-hosts.txt"
        hosts.parent.mkdir(parents=True)
        hosts.write_text("0" * 31 + "1\ta\tb\tc\n")
        git(self.where, "add", "-A")
        git(self.where, "commit", "-qm", "x")
        shutil.copy(PKG / "fetch_remote.sh", self.where)
        text = subst(self.gen["all"]["connect_cause_all.sh"].decode(), ("\nSSH=/usr/bin/ssh\n", f"\nSSH={d}/bin/ssh\n"),
                     ("\nLOCK=/Users/josephbailey/.cov2d/window.lock\n", f"\nLOCK={d}/lock\n"),
                     ("\nCERT=/Users/josephbailey/.ssh/nersc-cert.pub\n", f"\nCERT={d}/key-cert.pub\n"),
                     (f"\nOUTROOT={MK.MINE}/out\nCOPYROOT={MK.MINE}/final-read\nSTOPF={MK.HUB}/NERSC-STOP\n",
                      f"\nOUTROOT={d}/out\nCOPYROOT={d}/final-read\nSTOPF={d}/hub/NERSC-STOP\n"),
                     (f"\nSL={MK.MINE}/submit_all.sh ", f"\nSL={d}/submit_all.sh "),
                     ("\nPP_MID=/etc/machine-id\n", f"\nPP_MID={d}/mid\n"), ("\nPP_PSU=/sys/class/power_supply\n", f"\nPP_PSU={d}/psu\n"))
        # not in /home/agent, which GitHub's machine doesn't have; and safe_dir refuses /tmp, where this test can live
        text, n = re.subn(r"\nSNAPROOT=/private/\S+\n", f"\nSNAPROOT={d}/snap\n", text)
        self.assertEqual((n, text.count("bad=$(safe_dir ")), (1, 2))
        text = text.replace("bad=$(safe_dir ", "bad=$(true ")
        self.con = self.where / "connect_cause_all.sh"
        self.con.write_text(text)

    def launch(self, *argv, token="ACK-COV2D-T1"):
        env = {"PATH": os.environ["PATH"], "HOME": str(self.d), "T": str(self.d)}
        return subprocess.run(["bash", str(self.con), sha(self.con.read_bytes()), token, *argv], capture_output=True, text=True, env=env)

    def sent(self):
        return (self.d / "ssh").read_text().splitlines() if (self.d / "ssh").exists() else []

    def test_the_three_steps_go_to_their_folders(self):
        name = "cause-all-20261226T000000Z"
        for argv, root, body in ((["submit"], "out", self.gen["all"]["submit_all.sh"]), (["fetch", name], "out", (PKG / "fetch_remote.sh").read_bytes()),
                                 (["copy", name], "final-read", (PKG / "fetch_remote.sh").read_bytes())):
            r = self.launch(*argv)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(self.sent()[-1].endswith(" ".join(["bash -s", *argv])))
            self.assertEqual((self.d / "sent").read_bytes(), body)
            self.assertTrue(list((self.d / root).glob(f"{argv[0]}-*/s.out")))
            self.assertNotIn(MARK, r.stdout + r.stderr)
        self.assertEqual(len(list((self.d / "final-read").iterdir())), 1)

    def test_no_connect_without_the_window_or_with_the_stop_file(self):
        r = self.launch("submit", token="ACK-COV2D-T2")
        self.assertIn("REFUSED: no held cov2d window", r.stdout)
        (self.d / "lock").unlink()
        self.assertIn("REFUSED: no held cov2d window", self.launch("submit").stdout)
        (self.d / "lock").write_text("token=ACK-COV2D-T1\n")
        for make in (lambda p: p.write_text(""), lambda p: p.symlink_to("/nowhere")):
            make(self.d / "hub/NERSC-STOP")
            r = self.launch("submit")
            self.assertEqual((r.returncode, self.sent()), (3, []))
            self.assertIn("NERSC-STOP is there", r.stdout)
            (self.d / "hub/NERSC-STOP").unlink()
        (self.d / "hub").rmdir()
        self.assertEqual(self.launch("submit").returncode, 3)
        self.assertEqual(self.sent(), [])

    def test_a_stop_file_that_comes_after_the_gates_still_stops(self):
        text = self.con.read_text()
        self.con.write_text(subst(text, ('\nstep s "$HOST_L"', f'\n: > {self.d}/hub/NERSC-STOP\nstep s "$HOST_L"')))
        r = self.launch("submit")
        self.assertEqual((r.returncode, self.sent()), (3, []))
        self.assertIn("gates passed", r.stdout)

    def test_check_only_and_changed_files(self):
        self.assertIn("check-only: no connect made", self.launch("submit", "--check-only").stdout)
        (self.d / "submit_all.sh").write_bytes(b"other\n")
        self.assertIn("not the pinned", self.launch("submit").stdout)
        for name in ("met139-20261226T000000Z", "cause-first-20261226T000000Z"):
            self.assertEqual(self.launch("fetch", name).returncode, 2)
        self.assertEqual(self.sent(), [])


class Generator(Base):
    def test_nothing_without_the_commit_and_the_right_table(self):
        t = sha(TABLE)
        for truth, c, f, s in ((TABLE, None, "all", t), (TABLE, self.c, "all", None), (None, self.c, "all", t), (TABLE, self.c, "first", t),
                               (None, self.c, "all", "none"), (b"x\n", self.c, "all", t), (TABLE, self.c, "third", t)):
            with self.assertRaises(SystemExit):
                MK.generate(str(self.repo), truth, c, f, s)

    def test_a_table_the_program_cannot_use_is_found_here(self):
        for old, new in (("science-t1g-truth/2", "science-t1g-truth/1"), ('"axes": [0, 1]', '"axes": [0]'), ("0.9", "-0.9"), ('"outside": 1.1, ', "")):
            bad = TABLE.decode().replace(old, new).encode()
            self.assertNotEqual(bad, TABLE)
            with self.assertRaises(SystemExit):
                MK.generate(str(self.repo), bad, self.c, "all", sha(bad))

    def test_the_public_files_hold_no_table(self):
        for n in ("code.sha256", "connect_cause_all.sh"):
            self.assertNotIn(MARK.encode(), self.gen["all"][n])
            self.assertNotIn(MK.base64.encodebytes(TABLE), self.gen["all"][n])
        self.assertIn(MK.base64.encodebytes(TABLE), self.gen["all"]["submit_all.sh"])
        with self.assertRaises(SystemExit):
            MK.main(["--repo", str(self.repo), "--private", str(PKG)])  # a private folder inside a checkout

    def test_the_committed_files_are_generated(self):
        want = json.loads((PKG / "launch.json").read_text())
        made = {p.name for p in PKG.iterdir() if p.name == "code.sha256" or p.name.startswith("connect_")}
        self.assertEqual(made, {"code.sha256", *(f"connect_cause_{f}.sh" for f in want["jobs"])} if want["jobs"] else set())
        self.assertEqual({p.name for p in PKG.glob("submit_*")}, {"submit_head.sh", "submit_tail.sh"})
        if not want["jobs"]:
            return  # before the merge whose commit it names
        self.assertEqual(want["jobs"], MK.JOBS)
        with mock.patch.object(MK, "BASE", self.first_commit):  # from this repository's own history
            for name, body in MK.generate(str(REPO), None, want["commit"], "first", "none").items():
                if not name.startswith("submit_"):  # that one lies in the hub; the launcher pins its sha256
                    self.assertEqual((PKG / name).read_bytes(), body, name)

    def test_only_the_job_without_a_table_is_written(self):
        here, out = self.d / "pkg", self.d / "private"
        shutil.copytree(PKG, here, ignore=shutil.ignore_patterns("tests", "connect_*", "code.sha256"))
        out.mkdir()
        (self.d / "table").write_bytes(TABLE)
        args = ["--repo", str(self.repo), "--private", str(out)]
        with mock.patch.object(MK, "HERE", here), contextlib.redirect_stdout(io.StringIO()):
            for jobs, more in (({"all": sha(TABLE)}, ["--truth", str(self.d / "table")]), ({"second": sha(TABLE)}, ["--truth", str(self.d / "table")]),
                               ({"first": "none", "second": sha(TABLE)}, ["--truth", str(self.d / "table")]), ({}, []),
                               ({"first": "none"}, ["--truth", str(self.d / "table")])):
                (here / "launch.json").write_text(json.dumps({"commit": self.c, "jobs": jobs}))
                with self.assertRaisesRegex(SystemExit, "only the job"):
                    MK.main(args + more)
                self.assertEqual((list(out.iterdir()), list(here.glob("connect_*"))), ([], []))
            (here / "launch.json").write_text(json.dumps({"commit": self.c, "jobs": {"first": "none"}}))
            self.assertEqual((MK.main(args), MK.main(args + ["--check"])), (0, 0))
        self.assertEqual({p.name: p.read_bytes() for p in (out / "submit_first.sh", here / "connect_cause_first.sh", here / "code.sha256")}, self.gen["first"])


if __name__ == "__main__":
    unittest.main()
