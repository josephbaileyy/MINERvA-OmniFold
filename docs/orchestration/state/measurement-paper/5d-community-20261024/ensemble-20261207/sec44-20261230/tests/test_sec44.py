"""Tests of sec44-20261230 (local; no NERSC, no real event).
    python3 -B tests/test_sec44.py [-v]

The login step runs for real on a made-up pscratch with stub Slurm commands and a real sparse clone of this repository, with three made-up input files. Both
jobs then run from the files it wrote; only the two programs are replaced, which have their own tests in nd-unfolding. Made after feat139's tests."""
import contextlib
import hashlib
import importlib.util
import io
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


MK = load("mk_sec44", PKG / "mk_sec44.py")
UN = load("unpack139", PKG / "unpack139.py")
REPO = MK.REPO
FETCH = "fetch-20270117T010203Z"
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
HEAD = subprocess.run([GIT, "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
OLD = 10 ** 18
PROGRAM = {"res": "resolution139/resolution_139.py", "eav": "eavail_feature139/eavail_feature_139.py"}
MADE = {"res": [*(f"{n}.npz" for n in UN.RES), "check_angle_plus.json", "angle_plus.log", "numbers.json"], "eav": [*(f"{n}.npz" for n in UN.EAV), "lane3.log", "today.log", "numbers.json"]}
SAYS = {"res": "the changed events passed controls 3 to 5\n'nothing changed' gives the bytes of Sec. 4.4's control\nnumbers.json is written\n", "eav": "all controls passed; numbers.json is written\n"}
ID = {"res": "777", "eav": "778"}
DONE = "COMPLETED|0:0"


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def bare(text):
    return re.sub(r"[0-9a-f]{64}|\d{8}T\d{6}Z|\d{4}-\d\d-\d\dT[0-9:]+Z", "", text)


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.root, self.closed = self.d / "ps", self.d / "root", self.d / "closed"
        self.ps.mkdir(), self.root.mkdir()
        # the n-th sbatch gives 776 + n, or what SBOUT<n> says; T_BAD=<job> makes scontrol show that job with T_ACC, T_TL, T_QOS or T_N
        show = ('j=$3; n=sec44_res; tl=01:15:00; [ "$j" = 777 ] || { n=sec44_eav; tl=02:15:00; }; acc=m5425; qos=regular_1; nn=1; '
                '[ "$j" != "${T_BAD:-}" ] || { acc=${T_ACC:-$acc}; tl=${T_TL:-$tl}; qos=${T_QOS:-$qos}; nn=${T_N:-$nn}; }; '
                'echo "JobId=$j JobName=$n Account=$acc TimeLimit=$tl QOS=$qos NumNodes=$nn JobState=PENDING Reason=JobHeldUser x"')
        program = "; ".join(f'case "$*" in *{Path(PROGRAM[t]).name}*) t={t}; made="${{MADE_{t}-{" ".join(MADE[t])}}}"; prc=${{PRC_{t}:-0}}; say="${{SAY_{t}-$(cat {self.d}/says-{t})}}" ;; esac' for t in PROGRAM)
        for t, s in SAYS.items():
            (self.d / f"says-{t}").write_text(s)
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"',
                     "sacct": 'case "$*" in *"-j 777"*State,ExitCode) echo "${STATE_res-COMPLETED|0:0}" ;; *"-j 778"*State,ExitCode) echo "${STATE_eav-COMPLETED|0:0}" ;; *) printf "%s" "${SA:-}" ;; esac',
                     "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$TF/calls"; n=$(grep -c ^sbatch "$TF/calls"); v=SBFAIL$n; [ -z "${!v:-}" ] || exit 1; v=SBOUT$n; echo "${!v:-$((776 + n))}"',
                     "scancel": 'echo "scancel $*" >> "$TF/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$TF/calls"; [ "$2" != "${{REL:-}}" ]; exit; fi; {show}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "python3": f't=; {program}; [ -z "$t" ] || {{ echo "program $*" >> "$TF/calls"; while [ "$1" != --out ]; do shift; done; mkdir "$2"; '
                                'for n in $made; do echo "SECRET $t $n" > "$2/$n"; done; echo "$say"; [ -z "${TOUCH:-}" ] || echo "#" >> "$TOUCH"; exit "$prc"; }; '
                                f'case "$*" in *"numpy, lightgbm"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 lightgbm 4.6.0}}"; exit ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        self.files = [self.root / x for x in ("a.npz", "record.json", "control.npz")]
        for f in self.files:
            f.write_text(f.name)
            os.utime(f, ns=(OLD, f.stat().st_mtime_ns))
        self.inputs = "".join(f"{hashlib.sha256(f.name.encode()).hexdigest()}  {f}\n" for f in self.files).encode()

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300, env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "TF": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(HEAD, self.inputs).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, t, **env):
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))
        return self.sh(src, str(pw), t, SLURM_JOB_ID=ID.get(t, "0"), **env)

    def fetch(self, pw, **env):
        """stdout goes to a file, as in the launcher: it is a tar."""
        src = subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n"))
        with open(self.d / "tar", "wb") as f:
            r = subprocess.run(["bash", "-s", "fetch", pw.name], input=src, stdout=f, stderr=subprocess.PIPE, text=True, timeout=300,
                               env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "TF": str(self.d), **env})
        r.stdout_bytes = (self.d / "tar").read_bytes()
        return r

    def ended(self, pw, jobs, **env):
        """Slurm's log files of both jobs, then the fetch."""
        for t, j in jobs.items():
            for x, text in (("out", j.stdout), ("err", j.stderr)):
                (pw / f"logs/job-{ID[t]}.{x}").write_text(text)
        return self.fetch(pw, **env)

    def both(self, pw, **env):
        return {t: self.job(pw, t, **env) for t in ID}

    def names(self, r):
        with tarfile.open(fileobj=io.BytesIO(r.stdout_bytes), mode="r:") as t:
            return {x.name for x in t if x.isreg()}

    def unpack(self, r, new=True):
        if new:
            shutil.rmtree(self.closed, ignore_errors=True)
            (self.closed / FETCH).mkdir(mode=0o700, parents=True)
            self.closed.chmod(0o700)
            (self.closed / FETCH).chmod(0o700)
            (self.closed / FETCH / "s.out").write_bytes(r.stdout_bytes)
        (self.d / "s.err").write_text(r.stderr)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = UN.main([FETCH, str(self.d / "s.err")], self.closed)
        return subprocess.CompletedProcess([], rc, out.getvalue())

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^sec44-\d{8}T\d{6}Z$")
        return got

    def ready(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        return self.pw()

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    LOGS = {f"logs/job-{j}.{x}" for j in ID.values() for x in ("out", "err")}

    def test_submit_both_jobs_and_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, c = self.pw(), self.calls()
        self.assertEqual(c, [*(f"sbatch --parsable --hold -A m5425 -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t {tl} -J sec44_{t} --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw} {t}" for t, tl in (("res", "01:15:00"), ("eav", "02:15:00"))), "release 777", "release 778"])
        self.assertIn(f"777|sec44_res|PENDING\n778|sec44_eav|PENDING\nSUBMITTED jobs=777,778 PW={pw}\nend=", r.stdout)
        self.assertEqual((r.stdout.count(": OK\n"), [f.name for f in self.files if f.stat().st_atime_ns != OLD]), (3, []))
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 1100)
        jobs = self.both(pw)
        for t, j in jobs.items():
            self.assertEqual((j.returncode, j.stderr), (0, ""), j.stdout[-2000:])
        a, b, x = self.files
        self.assertEqual(self.calls()[4:], [f"program -B {pw}/code/nd-unfolding/{PROGRAM['res']} run --npz {a} --control {x} --out {pw}/out-res",
                                            f"program -B {pw}/code/nd-unfolding/{PROGRAM['eav']} run --npz {a} --record {b} --out {pw}/out-eav"])
        r = self.ended(pw, jobs)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        for t in ID:
            self.assertIn(f"{t}: every result is at the sum that the job wrote", r.stderr)
            self.assertIn(f"\n{SAYS[t]}SEC44 {t} rc=0\n", r.stderr)
        self.assertNotIn("and other lines", r.stderr)
        self.assertNotIn("SECRET", r.stderr)
        got = self.unpack(r)
        self.assertEqual((got.returncode, "not there: nothing" in got.stdout), (0, True), got.stdout)
        to = self.closed / FETCH / "unpacked"
        for t in ID:
            self.assertEqual({p.name: p.read_text() for p in (to / f"out-{t}").iterdir()}, {n: f"SECRET {t} {n}\n" for n in MADE[t]})
        self.assertEqual({f"logs/{p.name}" for p in (to / "logs").iterdir()}, self.LOGS)
        self.assertEqual(self.unpack(r, new=False).returncode, 1)               # never a second time over the first
        n = len(self.calls())
        r = self.submit()                                                       # a job has started, so its folder stops a second submit
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, n), r.stdout[-600:])
        for t in (*ID, "both", ""):                                             # no job runs twice, and there is no third one
            j = self.job(pw, t)
            self.assertEqual((j.returncode, len(self.calls()), ("STOP mkdir under" if t in ID else "STOP bad test") in j.stdout), (2, n, True), j.stdout)

    def test_the_two_jobs_side_by_side(self):
        """Both read the code copy and the sent files at the same time; neither may disturb the other."""
        pw = self.ready()
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))
        (self.d / "job.sh").write_text(src)
        env = {**{k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "TF": str(self.d)}
        ps = [subprocess.Popen(["bash", str(self.d / "job.sh"), str(pw), t], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for t in ID]
        for p in ps:
            said = p.communicate(timeout=120)[0]
            self.assertEqual(p.returncode, 0, said)

    def test_the_code_copy_can_load_both_programs(self):
        """The programs' own imports, also those they make late, and their lists of declared code files, in a clone with only cone.txt's folders."""
        code = self.ready() / "code/nd-unfolding"
        ask = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import {} as M; F = M.F; import s5e_trace, s5p_numerics; "
               "F.winj.score(); F.s5n_pseudo.code_digests(); F.s5e_candidate.install('R'); print([p for p, s in (F.CODE | M.CODE).items() if F.winj.file_sha(F.REPO / p) != s])")
        for f in PROGRAM.values():
            r = subprocess.run([sys.executable, "-B", "-c", ask.format(Path(f).stem), str((code / f).parent)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (0, "[]\n"), r.stderr[-1500:])

    def test_results_come_home_only_from_a_completed_job(self):
        pw = self.ready()
        jobs = self.both(pw)
        files = {t: {f"out-{t}/{n}" for n in MADE[t]} for t in ID}
        logs = {t: {x for x in files[t] if x.endswith(".log")} for t in ID}
        self.assertEqual(self.names(self.ended(pw, jobs)), self.LOGS | files["res"] | files["eav"])
        for state in ("FAILED|3:0", "TIMEOUT|0:0", "CANCELLED by 1|0:0", "NODE_FAIL|0:0", "OUT_OF_MEMORY|0:125", "COMPLETED|1:0", f"{DONE}\nFAILED|1:0", ""):
            for bad, good in (("res", "eav"), ("eav", "res")):
                with self.subTest(state=state, bad=bad):
                    r = self.ended(pw, jobs, **{f"STATE_{bad}": state})
                    self.assertEqual((r.returncode, r.stderr.count("NO RESULTS FETCHED"), f"{bad}: NO RESULTS" in r.stderr, "SECRET" in r.stderr), (0, 1, True, False), r.stderr[-800:])
                    self.assertEqual(self.names(r), self.LOGS | files[good] | logs[bad])
                    got = self.unpack(r)
                    self.assertEqual((got.returncode, f"out-{bad}/numbers.json" in got.stdout, f"out-{good}/" in got.stdout.split("not there")[1]), (0, True, False), got.stdout)

    def test_the_public_part_does_not_say_what_a_program_said(self):
        for t in ID:
            seen = []
            for say in ("STOP Stop: failed: both_plus (exit 3)", "STOP Stop: a control failed, so nothing is read: larger", "a line that nobody expected about 0.123"):
                pw = self.ready()
                jobs = self.both(pw, **{f"SAY_{t}": say, f"PRC_{t}": "3"})
                jobs[t].stderr = f"Traceback (most recent call last):\n{say}\n"
                r = self.ended(pw, jobs, **{f"STATE_{t}": "FAILED|3:0"})
                self.assertEqual((r.returncode, f"\nSEC44 {t} rc=3\n" in r.stderr), (0, True), r.stderr[-800:])
                for word in ("both_plus", "larger", "0.123", "SECRET"):
                    self.assertNotIn(word, r.stderr)
                self.assertEqual(self.unpack(r).returncode, 0)
                self.assertIn(say, (self.closed / FETCH / f"unpacked/logs/job-{ID[t]}.out").read_text())
                seen.append(bare(r.stderr))
                self.clear()
            self.assertEqual(seen[0], seen[1])

    def test_messages_of_the_fetchs_own_tools_name_no_file(self):
        """A file that can't be read: sha256sum, du and tar each name it on stderr."""
        pw = self.ready()
        jobs = self.both(pw)
        for state, tool in ((DONE, "sha256sum"), ("FAILED|1:0", "sha256sum"), (DONE, "tar"), ("FAILED|1:0", "tar"), (DONE, "du")):
            real = shutil.which(tool)
            fake_bin(self.d, tool, f'case "$*" in *out-res*) echo "{tool}: out-res/angle_plus.log: SECRET" >&2; exit 1 ;; esac; exec {real} "$@"')
            r = self.ended(pw, jobs, STATE_res=state)
            (self.d / "bin" / tool).unlink()
            self.assertEqual((r.returncode, "SECRET" in r.stderr, "angle_plus" in r.stderr), (3, False, False), (tool, state, r.stderr[-600:]))

    def test_no_end_time_in_the_public_part(self):
        pw = self.ready()
        jobs = self.both(pw)
        for j in jobs.values():
            j.stdout = re.sub(r"(SEC44 \w+ rc=0 end=)\S+", r"\g<1>2027-01-17T03:04:05Z", j.stdout)
        self.assertNotIn("03:04", self.ended(pw, jobs).stderr)
        self.assertNotRegex((PKG / "fetch_remote.sh").read_text(), r"sacct [^\n]*(End|Elapsed|CPUTime|MaxRSS|Submit)")

    def test_the_time_limit_is_shown(self):
        pw = self.ready()
        jobs = self.both(pw)
        jobs["eav"].stderr = "slurmstepd: error: *** JOB 778 ON nid004123 CANCELLED AT 2027-01-17T10:00:00 DUE TO TIME LIMIT ***\n"
        self.assertIn(jobs["eav"].stderr, self.ended(pw, jobs, STATE_eav="TIMEOUT|0:0").stderr)

    def test_scratch_without_hard_links_stops_before_any_job(self):
        fake_bin(self.d, "ln", "echo 'ln: failed' >&2; exit 1")
        r = self.submit()
        self.assertEqual((r.returncode, "refuses a hard link" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])

    def test_code_that_changes_during_a_job_fails_it(self):
        for f in ("code/nd-unfolding/xsec_nd.py", "cone.txt"):
            pw = self.ready()
            j = self.job(pw, "eav", TOUCH=str(pw / f))
            self.assertEqual((j.returncode, "SEC44 eav rc=9 " in j.stdout), (9, True), j.stdout[-800:])
            self.clear()

    def test_a_job_that_never_ran_its_program(self):
        pw = self.ready()
        jobs = {"res": self.job(pw, "res"), "eav": self.job(pw, "eav", NOCONDA="1")}
        r = self.ended(pw, jobs, STATE_eav="FAILED|2:0")
        self.assertEqual((r.returncode, "eav: NO RESULTS FETCHED" in r.stderr, "STOP conda" in r.stderr), (0, True, True), r.stderr[-800:])
        self.assertEqual(self.names(r), self.LOGS | {f"out-res/{n}" for n in MADE["res"]})
        self.assertEqual(self.unpack(r).returncode, 0)

    def test_a_changed_file_is_seen(self):
        pw = self.ready()
        jobs = self.both(pw)
        good = self.ended(pw, jobs)
        (pw / "out-eav/today.npz").write_text("other\n")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, "STOP the results of eav are not what the job left" in r.stderr, r.stdout_bytes), (3, True, b""))
        with (pw / "products-eav.sha256").open("w") as f:                       # a job that left another file, fetched with a tar of its own
            subprocess.run("sha256sum -- out-eav/*", shell=True, cwd=pw, stdout=f, env={**os.environ, "LC_ALL": "C"}, check=True)
        r = self.fetch(pw)
        self.assertEqual(r.returncode, 0)
        good.stdout_bytes = r.stdout_bytes                                      # another tar than the one that the log names
        got = self.unpack(good)
        self.assertEqual((got.returncode, "not those that the fetch listed" in got.stdout), (1, True), got.stdout)
        self.assertFalse((self.closed / FETCH / "unpacked").exists())

    def test_a_tar_with_another_file_is_refused(self):
        pw = self.ready()
        r = self.ended(pw, self.both(pw, MADE_res="numbers.json other.npz"))
        got = self.unpack(r)
        self.assertEqual((got.returncode, "the tar holds 'out-res/other.npz'" in got.stdout), (1, True), got.stdout)

    def test_the_fetch_waits_for_both(self):
        pw = self.ready()
        for j in ID.values():
            r = self.fetch(pw, SQ=f"{j}\n")
            self.assertEqual((r.returncode, r.stdout_bytes, f"job {j} " in r.stderr and "has not ended" in r.stderr), (2, b"", True))

    def test_what_the_job_refuses(self):
        pw = self.ready()
        n = len(self.calls())
        for env in ({"NOCONDA": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, "res", **env)
            self.assertEqual((r.returncode, "STOP" in r.stdout, len(self.calls())), (2, True, n), r.stdout)
            (pw / "tmp-res").rmdir()
        with (pw / "code/nd-unfolding/xsec_nd.py").open("a") as f:
            f.write("#\n")
        self.assertIn("not clean", self.job(pw, "res").stdout)
        (pw / "tmp-res").rmdir()
        with (pw / "inputs.sha256").open("a") as f:
            f.write("x\n")
        self.assertIn("a sent file changed", self.job(pw, "res").stdout)
        self.assertEqual(len(self.calls()), n)

    def test_each_refusal_comes_before_any_job(self):
        for env, why in (({"SQ": "5 sec44_eav PENDING\n"}, "is queued or running"), ({"SQ": "5 sec44_res RUNNING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
                         ({"USED": "10093.5"}, "half the m5425 balance"), ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")):
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_input_or_a_large_clone_stops_before_any_job(self):
        def stops(why, **k):
            r = self.submit(**k)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        stops("over 100", edit=[("INODE_CAP=1200 ", "INODE_CAP=100 ")])
        self.files[1].write_text("c")
        stops(f"{self.files[0]}: OK\n{self.files[1]}: ANOTHER FILE ")
        self.files[1].unlink()
        stops(f"{self.files[1]}: UNREADABLE No such file")
        self.inputs = self.inputs.splitlines(True)[0]
        stops("STOP an input file")

    def test_a_job_that_reads_back_wrong_cancels_both(self):
        byname = ["scancel -u josephrb -n sec44_res", "scancel -u josephrb -n sec44_eav"]
        cases = [({"T_BAD": b} | e, m) for b, m in (("777", ["777"]), ("778", ["777", "778"])) for e in ({"T_ACC": "m3246"}, {"T_QOS": "shared"}, {"T_TL": "02:30:00"}, {"T_N": "2"})]
        cases += [({"SBFAIL1": "1"}, []), ({"SBFAIL2": "1"}, ["777"]), ({"SBOUT1": "x"}, []), ({"SBOUT2": "x"}, ["777"]), ({"REL": "777"}, ["777", "778"]), ({"REL": "778"}, ["777", "778"])]
        for env, made in cases:
            with self.subTest(env):
                r = self.submit(**env)
                self.assertEqual((r.returncode, "SUBMITTED" in r.stdout, [c for c in self.calls() if c.startswith("scancel")]), (2, False, [*(f"scancel {m}" for m in made), *byname]), r.stdout[-600:])
                self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "sec44-20270116T010203Z"), ("fetch", "feat139-20270116T010203Z")):
            r = self.sh(src, *bad)
            self.assertEqual((r.returncode, "STOP usage" in r.stderr), (2, True), r.stderr)


class Generated(unittest.TestCase):
    def test_nothing_is_generated_with_a_gap(self):
        with mock.patch.object(MK, "C", None):
            self.assertRaisesRegex(SystemExit, "C, the frozen commit, is not filled in", MK.generate)
        fake = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, fake)
        text = {f: (REPO / "nd-unfolding" / f).read_text() for f in (*PROGRAM.values(), "features139/features_139.py")}
        fill = {f: re.sub(r"(?m)^(PLAN|CONTROL|RECORD) = (None|\"[0-9a-f]{64}\")", lambda m: f'{m[1]} = "{"ab" * 32}"', t) for f, t in text.items()}
        for gap in (None, *((f, k) for f, k in ((PROGRAM["res"], "PLAN"), (PROGRAM["res"], "CONTROL"), (PROGRAM["eav"], "PLAN"), (PROGRAM["eav"], "RECORD")))):
            for f, t in fill.items():
                (fake / "nd-unfolding" / f).parent.mkdir(parents=True, exist_ok=True)
                (fake / "nd-unfolding" / f).write_text(re.sub(rf"(?m)^{gap[1]} = \"\w+\"", f"{gap[1]} = None", t) if gap and gap[0] == f else t)
            with self.subTest(gap), mock.patch.object(MK, "REPO", fake):
                if gap:
                    self.assertRaisesRegex(SystemExit, f"{gap[1]} is not filled in", MK.expected)
                else:
                    self.assertEqual(MK.expected(), {"npz": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "record": "ab" * 32, "control": "ab" * 32})
                    self.assertEqual(MK.generate(HEAD)["inputs.sha256"].decode(), f"{MK.expected()['npz']}  {MK.PATHS['npz']}\n{'ab' * 32}  {MK.PATHS['record']}\n{'ab' * 32}  {MK.PATHS['control']}\n")

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_sec44.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_charge_is_the_plans_limit(self):
        head = MK.submit(HEAD, b"x\n").decode()
        row, = re.findall(r"(?m)^TL_res=(\d\d):(\d\d):00; TL_eav=(\d\d):(\d\d):00; NODE_H=([0-9.]+) ", head)
        a, b, c, d, n = map(float, row)
        self.assertEqual((a + b / 60, c + d / 60, n), (1.25, 2.25, 3.5))        # one whole node each

    def test_nothing_deletes(self):
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_tail.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))

    def test_the_products_are_the_programs_own(self):
        for t, names in (("res", UN.RES), ("eav", UN.EAV)):
            text = (REPO / "nd-unfolding" / PROGRAM[t]).read_text()
            runs = re.search(r"(?ms)^RUNS = \{(.*?)\}\n", text)[1]
            self.assertEqual({*re.findall(r'"(\w+)": \(', runs), *(["ibu"] if t == "eav" else [])}, set(names))


class Launcher(unittest.TestCase):
    NAME = "connect_sec44.sh"
    PW = "sec44-20270116T010203Z"

    def setUp(self):
        self.d = Path(fts.mkdtemp("sec44-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        gen = MK.generate(MK.C or HEAD, None if MK.C else b"x\n")
        (self.pkg / "submit_remote.sh").write_bytes(gen["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = gen[self.NAME].decode()
        self.assertEqual(src.count("feat139"), 2)                                # only in the line that says where it comes from
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CLOSEDROOT=f"{self.d}/priv/closed", STOPFILE=f"{self.d}/NERSC-STOP", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = hashlib.sha256((self.pkg / self.NAME).read_bytes()).hexdigest()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "priv/closed").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        for rc, *args in [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                          (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", self.PW, "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "feat139" + self.PW[5:]), ("debug",)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").write_text("")
        for x in ("submit",), ("fetch", self.PW):
            r = self.go(self.sha, TOKEN, *x)
            self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True), r.stdout)
        (self.d / "NERSC-STOP").unlink()
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_a_fetch_needs_the_closed_folder(self):
        shut = self.d / "priv/closed"
        for how in (lambda: shut.chmod(0o750), shut.rmdir, lambda: shut.symlink_to(self.d / "out")):
            how()
            r = self.go(self.sha, TOKEN, "fetch", self.PW)
            self.assertEqual((r.returncode, "the closed folder" in r.stdout), (3, True), r.stdout)
            self.assertEqual(self.go(self.sha, TOKEN, "submit", "--check-only").returncode, 0)       # a submission brings no result
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), (f"fetch {self.PW}", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())
            out, = (self.d / "out").glob(f"{mode.split()[0]}-*")
            shut = list((self.d / "priv/closed").rglob("s.out"))
            if mode == "submit":
                self.assertEqual(((out / "s.out").read_text(), shut), ("remote\n", []))
            else:                                                               # the results go into the closed folder only
                self.assertEqual(([p.read_text() for p in shut], shut[0].parent.name, (out / "s.out").exists(), (out / "s-rc.txt").read_text()), (["remote\n"], out.name, False, "2\n"))


if __name__ == "__main__":
    unittest.main()
