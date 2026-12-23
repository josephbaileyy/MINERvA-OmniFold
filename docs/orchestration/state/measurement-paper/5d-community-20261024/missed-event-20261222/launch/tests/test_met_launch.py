#!/usr/bin/env python3
"""Tests of the first run's login and fetch scripts. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_met_launch.py [-v]        (outside the repository: MET_REPO=<a clone with main>)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the 41 real files
of commit C. Only the scratch path, the address of the repository, C, the Python's folder and its versions are changed. In one test the two
test files run for real; elsewhere a stand-in answers for them. The job script then runs up to its check of the inputs, which don't exist here.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = os.environ.get("MET_REPO") or str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_met as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
VERS = subprocess.run([sys.executable, "-c", 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", '
                       'numpy.__version__, "lightgbm", lightgbm.__version__)'], capture_output=True, text=True).stdout.strip()
FAKE_LGB = not VERS  # lightgbm may be missing here: then the stand-in answers for the versions
VERS = VERS or "python 0 numpy 0 lightgbm 0"
GIT = shutil.which("git")


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.head = (PKG / "submit_head.sh").read_text()
        cls.c = re.search(r"\nC=([0-9a-f]{40}) ", cls.head).group(1)
        cls.repo = cls.base / "repo"
        cls.repo.mkdir()
        files = (PKG / "files.txt").read_text().split()
        tar = subprocess.run([GIT, "-C", REPO, "archive", cls.c, "--", *files], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(cls.repo)], input=tar, check=True)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(cls.repo), *a], check=True)
        cls.fake_c = subprocess.run([GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        cls.good = MK.generate(REPO)["submit_remote.sh"].decode()

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.ps, self.shm = self.d / "ps", self.d / "shm"
        for x in (self.ps, self.shm, self.d / "bin", self.d / "in"):
            x.mkdir()
        inputs = (PKG / "inputs.txt").read_text().split()
        for i, _ in enumerate(inputs):
            (self.d / "in" / str(i)).write_text("made up")
        self.inputs = "".join(f"{self.d}/in/{i}\n" for i in range(len(inputs)))
        row = 'echo "JobId=777 JobName=met_dry Account=m5425 TimeLimit=${TLIM:-00:45:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"'
        versions = f'*"numpy, scipy, lightgbm"*) echo "{VERS}"; exit 0 ;;' if FAKE_LGB else ""
        for n, b in {"squeue": 'echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then printf "%s" "$SQ2"; else printf "%s" "${SQ:-}"; fi', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch ${KIB:-19746363801}  21474836480 32212254720       - ${FILES:-9199500}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
                     "scancel": 'echo "scancel $*" >> "$T/calls"', "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{RELRC:-0}}"; fi; [ -z "${{SIG:-}}" ] || kill -TERM "$(cat "$T/pid")"; {row}',
                     "python3": f'case "$*" in {versions} *run_tests.py*) [ -n "${{REAL:-}}" ] || {{ case "$*" in *partb) n=38 ;; *) n=63 ;; esac; '
                                f'[ -z "${{LITTER:-}}" ] || echo x > litter.txt; [ -z "${{TBODY:-}}" ] || echo "$TBODY"; echo "Ran ${{NTEST:-$n}} tests in 1s"; echo "${{TOUT:-OK}}"; exit "${{TRC:-0}}"; }} ;; esac\n'
                                f'exec {sys.executable} "$@"'}.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def script(self):
        old, new = (PKG / "inputs.txt").read_bytes(), self.inputs.encode()
        return subst(self.good, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                     (f"\nC={self.c} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                     ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                     (MK.sha(old), MK.sha(new)), (old.decode(), new.decode()))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "MET_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=600,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def clear(self):  # two trials in one second would get the same folder name
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, keep=False, **env):
        if not keep:
            self.clear()
        r = self.sh(f"echo $$ > {self.d}/pid\n" + self.script(), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.shm.iterdir()), [])
        return r

    def test_a_good_submit_then_the_job_script_and_the_fetch(self):
        """The two test files run for real, from the clone. The job script accepts the pin, name, limit and fence, and refuses at the missing inputs."""
        r = self.sh(self.script(), "submit", REAL="1", SQ="1 other_job RUNNING\n")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertRegex(r.stdout, r"TEST test_met_partb rc=0 seconds=\d+: Ran 38 tests in \S+ OK\nTEST test_met_probe rc=0 seconds=\d+: Ran 63 tests in \S+ OK\n")
        pw, = self.ps.iterdir()
        w, out = pw / "code", pw / "run"
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 00:45:00", "-J met_dry", f"{w}/nd-unfolding/missed_event/sbatch_met.sh dry {w} {self.fake_c} {out}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|met_dry|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertFalse((w / "not-listed.txt").exists())
        self.assertEqual(list(self.shm.iterdir()), [])
        print(re.search(r"files and folders=\d+", r.stdout).group(0), "(the made-up repository's git data is smaller)", file=sys.stderr)
        self.assertEqual((self.d / "scratch").read_text(), f"{pw}\n")  # what the job inherits: its temporary files stay in PW
        e = self.sh(f'source "{w}/setup_salloc_env.sh" > /dev/null 2>&1; echo "$TMPDIR"', SCRATCH=str(pw))
        self.assertEqual(e.stdout, f"{pw}/tmp\n")
        self.assertTrue((pw / "tmp").is_dir())
        job = (w / "nd-unfolding/missed_event/sbatch_met.sh").read_text()
        env = {"MET_SMOKE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        j = self.sh(job, "dry", str(w), self.fake_c, str(out), **env)
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertIn("[met] refusing: the preflight", j.stderr)
        self.assertIn("files can't be opened with O_NOATIME", j.stderr)  # past the pins, the lists and the queue
        self.assertFalse((out / "log-dry").exists())
        j = self.sh(job, "dry", str(w), self.fake_c, str(out), SQ="purity139|PENDING\n", **env)
        self.assertIn("refusing: fenced jobs (purity139*) are queued or running", j.stderr)
        self.fetch_checks(pw)

    def fetch_checks(self, pw):
        src = subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n"))
        (pw / "logs/job-777.out").write_text("[met] done\n")
        (pw / "logs/job-777.err").write_text("")
        log = pw / "run/log-dry"
        (log / "tasks").mkdir(parents=True)
        ids = [x.split("\t")[0] for x in (pw / "run/queues/dry.tsv").read_text().splitlines() if not x.startswith("#")]
        for t in ids[:7]:
            (log / f"{t}.start").write_text("1\n")
            (log / f"{t}.end").write_text("2\n")
            (log / "tasks" / f"{t}.time").write_text("\tCommand being timed: \"x\"\n\tMaximum resident set size (kbytes): 123\n\tExit status: 0\n")
            (log / "tasks" / f"{t}.log").write_text("NOT PRINTED\n")
        (log / "tasks" / f"{ids[7]}.log").write_text("the last error\n")
        (log / "tasks" / f"{ids[7]}.time").write_text("Command terminated by signal 9\n\tMaximum resident set size (kbytes): 456\n\tExit status: 0\n")
        (log / "DONE").write_text("{}\n")
        for x in ("run/runs/a.npz", "run/log-dry/controls.json"):  # neither is ever printed
            (pw / x).parent.mkdir(exist_ok=True)
            (pw / x).write_text("NOT PRINTED\n")
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        self.assertEqual(r.stdout.count("Maximum resident set size (kbytes)=123;Exit status=0;"), 7)
        self.assertIn(f"{ids[7]} start=none end=none Command terminated by signal 9;Maximum resident set size (kbytes)=456;Exit status=0;\n-- {ids[7]}, last lines of its log\nthe last error\n", r.stdout)
        self.assertIn("== ABSENT run/log-dry/STOP", r.stdout)
        self.assertNotIn("NOT PRINTED", r.stdout)
        self.assertRegex(r.stdout, r"\n12 run/runs/a\.npz\n")
        (self.d / "bin/find").write_text("#!/bin/bash\nexit 1\n")
        (self.d / "bin/find").chmod(0o755)
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 3)
        self.assertIn("FETCH-ERROR the list of sizes", r.stdout)
        (self.d / "bin/find").unlink()
        (pw / "logs/job-777.err").unlink()
        self.assertEqual(self.sh(src, "fetch", pw.name).returncode, 3)
        self.assertEqual(self.sh(src, "fetch", "met139-x").returncode, 2)

    def test_the_queue_and_the_room(self):
        for name in ("small139", "purity139", "cov2d_x", "met_main"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
            self.assertEqual(list(self.ps.iterdir()), [])  # the fence is checked before anything is written
        self.stops("fenced jobs are queued or running: 6 small139", SQ2="6 small139 PENDING\n")  # it came during the tests
        self.assertEqual(len((self.d / "asked").read_text().split()), 2)
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 4.75 node-h is above half", USED="10095")
        self.stops("the scratch room is under", FILES="9999600")
        self.stops("with this run, scratch would be above", FILES="9199501")
        self.stops("with this run, scratch would be above", KIB="19746363802")
        self.assertEqual(list(self.ps.iterdir()), [])  # each of the last five stops before it makes a folder

    def test_a_dry_job_that_started_blocks_a_second_one(self):
        (self.ps / "met139-20261223T000000Z/run/log-dry").mkdir(parents=True)
        self.stops("a dry job of this test has already started", keep=True)

    def test_a_real_failure_is_printed_with_its_error(self):
        """A break in the cloned met_partb.py's copy: the real test file runs, and the output names each failed test and its error."""
        s = self.script().replace("bad=\nfor t in", "sed -i 's/^import numpy as np$/import numpy as np, no_such_module/' \"$W/nd-unfolding/missed_event/met_partb.py\"\nbad=\nfor t in")
        r = self.sh(s, "submit", REAL="1")
        self.assertIn("STOP not passed: test_met_partb test_met_probe; nothing was submitted", r.stdout)
        self.assertEqual(r.stdout.count("ModuleNotFoundError: No module named 'no_such_module'"), 2)
        self.assertRegex(r.stdout, r"== test_met_partb: the tests that failed\nERROR: test_met_partb ")
        self.assertEqual(self.calls(), [])

    def test_a_failed_task_of_the_whole_job_test_is_printed_with_its_log(self):
        """The reason stands only in a task's log, in a folder that the test deletes (the review of #2736, point 1)."""
        s = subst(self.script(), ("bad=\nfor t in test_met_partb:38 ", "sed -i 's|python3 \"nd-unfolding/\\$|bash -c \"echo planted reason; exit 9\" \"nd-unfolding/$|' "
                                  "\"$W/nd-unfolding/missed_event/sbatch_met.sh\"\nbad=\nfor t in "))
        r = self.sh(s, "submit", REAL="1")
        self.assertIn("STOP not passed: test_met_probe; nothing was submitted", r.stdout, r.stdout[-3000:])
        part = r.stdout.split("FAIL: test_a_dry_job_from_the_stage_to_its_receipt")[-1]
        self.assertRegex(part, r"-- \S+/log-dry/tasks/\S+\.log\nplanted reason\n")
        self.assertIn("a task failed", part)
        self.assertEqual((self.calls(), list(self.shm.iterdir())), ([], []))

    def test_the_runner_of_the_tests(self):
        t = self.d / "t"
        (t / "tmp").mkdir(parents=True)
        (t / "test_x.py").write_text('''import subprocess, tempfile, unittest
from pathlib import Path
class A(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
    def test_git(self):
        subprocess.run(["bash", "-c", "echo why git failed >&2; exit 3"], check=True, capture_output=True)
    def test_log(self):
        (Path(self.t.name) / "a.log").write_text("early\\n" * 70 + "why the task failed\\n")
        (Path(self.t.name) / "a.txt").write_text("not a log")
        with self.subTest("one"):
            self.assertEqual((0, ""), (1, "x" * 3000 + "END-OF-THE-DIFFERENCE"))
        self.fail("two")
    def test_ok(self):
        (Path(self.t.name) / "b.log").write_text("no failure, not shown")
''')
        run = f'cd {t} && exec {sys.executable} -B {PKG}/run_tests.py test_x'
        r = self.sh(run, TMPDIR=str(t / "tmp"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("-- stderr of the command that failed\nwhy git failed\n", r.stderr)
        self.assertRegex(r.stderr, r"END-OF-THE-DIFFERENCE[^=]*-- \S+/a\.log\n\.\.\. 11 lines before\n(early\n){59}why the task failed\n")
        self.assertEqual(r.stderr.count("why the task failed"), 1)  # an unchanged log is shown once
        self.assertNotIn("not shown", r.stderr)
        self.assertNotIn("not a log", r.stderr)
        self.assertRegex(r.stderr, r"\nRan 3 tests in \S+\n\nFAILED \(failures=2, errors=1\)\n$")
        self.assertEqual(list((t / "tmp").iterdir()), [])
        r = self.sh(run + ".A.test_ok", TMPDIR=str(t / "tmp"))
        self.assertEqual((r.returncode, r.stderr.splitlines()[-1]), (0, "OK"))

    def test_the_environment_and_the_tests(self):
        both = "not passed: test_met_partb test_met_probe; nothing was submitted"
        r = self.stops(both, TRC="1", TOUT="FAILED (failures=1)", TBODY="FAIL: test_a (m.A.test_a)\nFAIL: test_b (m.B.test_b)\n======\nFAIL: test_a (m.A.test_a)\nwhy a\n======\nFAIL: test_b\nwhy b")
        for t in ("test_met_partb", "test_met_probe"):  # both files' failures, each with its error
            part = r.stdout.split(f"== {t}: the tests that failed\n")[1].split(f"== END {t}")[0]
            for x in ("test_a (m.A.test_a)", "test_b (m.B.test_b)", "why a", "why b"):
                self.assertIn(x, part)
        self.stops(both, NTEST="37")
        self.stops(both, TOUT="OK (skipped=1)")
        r = self.stops(both, TRC="124", TOUT="test_slow (m.A.test_slow) ... ")
        self.assertIn("124: over 300 s", r.stdout)
        self.assertIn("test_slow (m.A.test_slow)", r.stdout)
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.clear()
        r = self.sh(subst(self.script(), (f'ENV_WANT="{VERS}"', 'ENV_WANT="python 3.9"')), "submit")
        self.assertIn("STOP the environment is not version 2's central's", r.stdout)
        self.assertEqual(self.calls(), [])

    def test_a_missing_input_or_changed_code(self):
        (self.d / "in/2").unlink()
        self.stops("no input ")
        (self.d / "in/2").symlink_to(self.d / "in/nowhere")
        self.stops("no input ")
        (self.d / "in/2").unlink()
        (self.d / "in/2").write_text("x")
        self.clear()
        r = self.sh(self.script().replace("  nd-unfolding/xsec_nd.py\n", "  nd-unfolding/xsec_ne.py\n"), "submit")
        self.assertIn("STOP code.sha256 is ", r.stdout)
        self.assertEqual(self.calls(), [])

    def test_the_submission(self):
        for x in (" ", "NERSC: note 12", "777"):  # whatever a failed sbatch prints, the cancel is by name
            self.stops(f"sbatch failed and printed [{x}]", cancelled="scancel -u josephrb -n met_dry", SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled="scancel -u josephrb -n met_dry", SBOUT="error")
        self.stops("job 777 does not show TimeLimit=00:45:00", cancelled="scancel 777", TLIM="01:00:00")
        for x in ({"QOS": "debug"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_fence_list_is_in_the_script_twice_and_the_same(self):
        self.assertIn('\nFENCE="cov2d small139 purity139" ', self.head)
        self.assertEqual((PKG / "fence.txt").read_text(), "cov2d\nsmall139\npurity139\n")

    def test_the_launcher_is_small139s(self):
        gen = MK.generate(REPO)
        for n, b in gen.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        old = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{self.c}:{MK.SMALL}"], capture_output=True).stdout.decode().splitlines()
        new = gen["connect_met139.sh"].decode().splitlines()
        self.assertEqual(len(old), len(new))
        rest = [(a, b) for a, b in zip(old, new) if a.replace("small139", "met139") != b]
        self.assertEqual([b[:7] for _, b in rest], ["# The m", "SL_SHA=", "SF_SHA="])


if __name__ == "__main__":
    unittest.main()
