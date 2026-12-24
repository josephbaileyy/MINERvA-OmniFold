"""Tests of feat139-20261224 (local; no NERSC, no real event).
    python3 -B tests/test_feat139.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository, with three made-up input files. The
job then runs from the files it wrote; only the program itself is replaced, which has its own tests in nd-unfolding/features139."""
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

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_feat139", PKG / "mk_feat139.py")
UN = load("unpack139", PKG / "unpack139.py")
REPO = MK.S.REPO
FETCH = "fetch-20270105T010203Z"
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
HEAD = subprocess.run([GIT, "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
OLD = 10 ** 18
PRODUCTS = ["control1", "control2", "pT", "pparallel", "Eavail", "q3", "W", "res005", "res010", "res030"]
MADE = [*(f"{n}.npz" for n in PRODUCTS), "check_pT.json", "pT.log", "numbers.json"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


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
        self.closed = self.d / "closed"
        show = ('echo "JobId=777 JobName=feat139 Account=${T_ACC:-m5425} TimeLimit=${T_TL:-01:55:00} QOS=${T_QOS:-regular_1} NumNodes=${T_N:-1} '
                'JobState=PENDING Reason=JobHeldUser x"')
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'case "$*" in *State,ExitCode) echo "${STATE-COMPLETED|0:0}" ;; *) printf "%s" "${SA:-}" ;; esac', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {show}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "python3": 'case "$*" in *features_139.py*) echo "program $*" >> "$T/calls"; while [ "$1" != --out ]; do shift; done; mkdir "$2"; '
                                f'for n in ${{MADE:-{" ".join(MADE)}}}; do echo "SECRET $n" > "$2/$n"; done; echo "the checks without training passed; to unfold: pT, SECRET"; [ -z "${{SAY:-}}" ] || echo "$SAY"; [ -z "${{TOUCH:-}}" ] || echo "#" >> "$TOUCH"; exit "${{PRC:-0}}" ;; '
                                f'*"numpy, lightgbm"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 lightgbm 4.6.0}}"; exit ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        self.files = [self.root / x for x in ("a.npz", "b.npz", "c.json")]
        for f in self.files:
            f.write_text(f.name)
            os.utime(f, ns=(OLD, f.stat().st_mtime_ns))
        self.inputs = "".join(f"{hashlib.sha256(f.name.encode()).hexdigest()}  {f}\n" for f in self.files).encode()

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300, env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(HEAD, self.inputs).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, **env):
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                    ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))
        return self.sh(src, str(pw), SLURM_JOB_ID="777", **env)

    def fetch(self, pw, **env):
        """stdout goes to a file, as in the launcher: it is a tar."""
        src = subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n"))
        with open(self.d / "tar", "wb") as f:
            r = subprocess.run(["bash", "-s", "fetch", pw.name], input=src, stdout=f, stderr=subprocess.PIPE, text=True, timeout=300,
                               env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})
        r.stdout_bytes = (self.d / "tar").read_bytes()
        return r

    def ended(self, pw, j, **env):
        """Slurm's two log files of the job ``j``, then the fetch."""
        for x, text in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(text)
        return self.fetch(pw, **env)

    def names(self, r):
        with tarfile.open(fileobj=io.BytesIO(r.stdout_bytes), mode="r:") as t:
            return set(t.getnames())

    def unpack(self, r, new=True):
        if new:
            shutil.rmtree(self.closed, ignore_errors=True)
            (self.closed / FETCH).mkdir(mode=0o700, parents=True)
            self.closed.chmod(0o700)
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
        self.assertRegex(got.name, r"^feat139-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def moved(self):
        return [f.name for f in self.files if f.stat().st_atime_ns != OLD]

    def test_submit_job_and_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw, c = self.pw(), self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        self.assertEqual(c[0], f"sbatch --parsable --hold -A m5425 -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t 01:55:00 -J feat139 --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw}")
        self.assertIn("777|feat139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual((r.stdout.count(": OK\n"), self.moved()), (3, []))
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 1200)
        r = self.job(pw)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2000:])
        a, b, x = self.files
        self.assertEqual(self.calls()[2:], [f"program -B {pw}/code/nd-unfolding/features139/features_139.py run --npz {a} --bkg {b} --ratio {x} --out {pw}/out"])
        r = self.ended(pw, r)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("every file in out is at the sum that the job wrote", r.stderr)
        self.assertIn("\nFEAT139 rc=0\n", r.stderr)
        got = self.unpack(r)
        self.assertEqual((got.returncode, "not there: nothing" in got.stdout), (0, True), got.stdout)
        to = self.closed / FETCH / "unpacked"
        self.assertEqual({p.name: p.read_text() for p in (to / "out").iterdir()}, {n: f"SECRET {n}\n" for n in MADE})
        self.assertIn("to unfold: pT, SECRET", (to / "logs/job-777.out").read_text())
        self.assertEqual(self.unpack(r, new=False).returncode, 1)      # never a second time over the first
        r = self.submit()                                # the job has started, so its folder stops a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 3), r.stdout[-600:])
        self.assertEqual(self.job(pw).returncode, 2)     # and the job itself never runs twice

    def test_the_code_copy_can_load_the_program(self):
        """The program's own imports, also those it makes late, and its list of declared code files, in a clone with only cone.txt's directories."""
        self.assertEqual(self.submit().returncode, 0)
        code = self.pw() / "code"
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import features_139 as M; "
                            "import s5e_trace; M.winj.score(); M.s5n_pseudo.code_digests(); M.s5e_candidate.install('R'); "
                            "print([p for p, s in M.CODE.items() if M.winj.file_sha(M.REPO / p) != s])", str(code / "nd-unfolding/features139")], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "[]\n"), r.stderr[-1500:])

    def test_the_public_part_does_not_depend_on_which_results_there_are(self):
        """A feature that is too small leaves no file. Whoever reads the committed s.err must not see that."""
        seen = []
        for made in (MADE, [n for n in MADE if n != "pT.npz"]):
            self.assertEqual(self.submit().returncode, 0)
            pw = self.pw()
            r = self.ended(pw, self.job(pw, MADE=" ".join(made)))
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            self.assertNotIn("SECRET", r.stderr)
            for n in (*MADE, "npz", "pT"):
                self.assertNotIn(n, r.stderr.replace(str(self.files[0]), ""))
            seen.append(re.sub(r"[0-9a-f]{64}|\d{8}T\d{6}Z|\d{4}-\d\d-\d\dT[0-9:]+Z", "", r.stderr))
            got = self.unpack(r)
            self.assertEqual((got.returncode, "not there: " + ("nothing" if made is MADE else "pT.npz") in got.stdout), (0, True), got.stdout)
            self.clear()
        self.assertEqual(*seen)

    def test_results_come_home_only_from_a_completed_job(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        j = self.job(pw)
        self.assertIn("out/W.npz", self.names(self.ended(pw, j)))               # the same folder, COMPLETED
        for state in ("FAILED|3:0", "TIMEOUT|0:0", "CANCELLED by 1|0:0", "NODE_FAIL|0:0", "OUT_OF_MEMORY|0:125", "COMPLETED|1:0", "COMPLETED|0:0\nFAILED|1:0", ""):
            with self.subTest(state):
                r = self.ended(pw, j, STATE=state)
                self.assertEqual((r.returncode, "NO RESULTS FETCHED" in r.stderr, "SECRET" in r.stderr), (0, True, False), r.stderr[-800:])
                self.assertEqual(self.names(r), {"logs", "logs/job-777.out", "logs/job-777.err", "out/pT.log"})
                self.assertEqual(self.unpack(r).returncode, 0)

    def test_the_public_part_does_not_say_which_unfolding_failed(self):
        """cov2d's case, 2026-12-24: one unfolding fails after the checks. Only sums and times may differ, whichever one it was and whatever it said."""
        said = ("STOP Stop: failed: {} (exit 3)", "STOP Stop: failed: {} (exit 1), res010 (exit 3)", "STOP Stop: a product isn't as declared, so nothing is read: {}: a number isn't finite",
                "STOP Stop: a check without training failed, so no feature is unfolded: {}: the flux", "STOP KeyError: '{}'", "a line that nobody expected about {}")
        for say in said:
            seen = []
            for n in ("pT", "W", "res030"):
                self.assertEqual(self.submit().returncode, 0)
                pw = self.pw()
                j = self.job(pw, MADE=f"control1.npz control2.npz {n}.npz {n}.log", PRC="3", SAY=say.format(n))
                j.stderr = f"Traceback (most recent call last):\n{n}\n"
                r = self.ended(pw, j, STATE="FAILED|3:0")
                self.assertEqual((r.returncode, "\nFEAT139 rc=3\n" in r.stderr), (0, True), r.stderr[-800:])
                self.assertEqual(self.names(r), {"logs", "logs/job-777.out", "logs/job-777.err", f"out/{n}.log"})
                got = self.unpack(r)
                self.assertEqual(got.returncode, 0, got.stdout)
                self.assertIn(say.format(n), (self.closed / FETCH / "unpacked/logs/job-777.out").read_text())
                seen.append(re.sub(r"[0-9a-f]{64}|\d{8}T\d{6}Z|\d{4}-\d\d-\d\dT[0-9:]+Z", "", r.stderr))
                self.clear()
            self.assertEqual((seen[1], seen[2]), (seen[0], seen[0]), say)

    def test_messages_of_the_fetchs_own_tools_name_no_file(self):
        """A file that can't be read: sha256sum, du and tar each name it on stderr."""
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        j = self.job(pw)
        for state, tool, rc in (("COMPLETED|0:0", "sha256sum", 3), ("FAILED|1:0", "sha256sum", 3), ("COMPLETED|0:0", "tar", 3), ("FAILED|1:0", "tar", 3), ("COMPLETED|0:0", "du", 3)):
            real = shutil.which(tool)
            fake_bin(self.d, tool, f'case "$PWD $*" in */out\\ *|*out*) echo "{tool}: out/pT.log: SECRET" >&2; exit 1 ;; esac; exec {real} "$@"')
            r = self.ended(pw, j, STATE=state)
            (self.d / "bin" / tool).unlink()
            self.assertEqual((r.returncode, "SECRET" in r.stderr, "pT" in r.stderr), (rc, False, False), (tool, state, r.stderr[-600:]))

    def test_no_end_time_in_the_public_part(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        j = self.job(pw)
        j.stdout = re.sub(r"(FEAT139 rc=0 end=)\S+", r"\g<1>2027-01-05T03:04:05Z", j.stdout)
        r = self.ended(pw, j)
        self.assertNotIn("03:04", r.stderr)
        self.assertNotRegex((PKG / "fetch_remote.sh").read_text(), r"sacct [^\n]*(End|Elapsed|CPUTime|MaxRSS|Submit)")

    def test_scratch_without_hard_links_stops_before_any_job(self):
        fake_bin(self.d, "ln", "echo 'ln: failed' >&2; exit 1")
        r = self.submit()
        self.assertEqual((r.returncode, "refuses a hard link" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])

    def test_the_time_limit_is_shown(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        j = self.job(pw)
        j.stderr = "slurmstepd: error: *** JOB 777 ON nid004123 CANCELLED AT 2027-01-05T10:00:00 DUE TO TIME LIMIT ***\n"
        self.assertIn(j.stderr, self.ended(pw, j, STATE="TIMEOUT|0:0").stderr)

    def test_code_that_changes_during_the_job_fails_it(self):
        for f in ("code/nd-unfolding/xsec_nd.py", "cone.txt"):
            self.assertEqual(self.submit().returncode, 0)
            pw = self.pw()
            j = self.job(pw, TOUCH=str(pw / f))
            self.assertEqual((j.returncode, "FEAT139 rc=9 " in j.stdout), (9, True), j.stdout[-800:])
            self.clear()

    def test_a_job_that_never_unfolded(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        r = self.ended(pw, self.job(pw, NOCONDA="1"), STATE="FAILED|2:0")
        self.assertEqual((r.returncode, self.names(r), "NO RESULTS FETCHED" in r.stderr, "STOP conda" in r.stderr),
                         (0, {"logs", "logs/job-777.out", "logs/job-777.err"}, True, True), r.stderr[-800:])
        self.assertEqual(self.unpack(r).returncode, 0)

    def test_a_changed_file_is_seen(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        j = self.job(pw)
        good = self.ended(pw, j)
        (pw / "out/W.npz").write_text("other\n")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, "STOP out is not what the job left" in r.stderr), (3, True))
        self.assertEqual(r.stdout_bytes, b"")
        with (pw / "products.sha256").open("w") as f:       # a job that left another file, fetched with a tar of its own
            subprocess.run("sha256sum -- *", shell=True, cwd=pw / "out", stdout=f, env={**os.environ, "LC_ALL": "C"}, check=True)
        r = self.fetch(pw)
        good.stdout_bytes = r.stdout_bytes               # another tar than the one the log names
        got = self.unpack(good)
        self.assertEqual((got.returncode, "not those that the fetch listed" in got.stdout), (1, True), got.stdout)
        self.assertFalse((self.closed / FETCH / "unpacked").exists())

    def test_the_fetch_waits_for_the_end(self):
        self.assertEqual(self.submit().returncode, 0)
        r = self.fetch(self.pw(), SQ="777\n")
        self.assertEqual((r.returncode, r.stdout_bytes, "has not ended" in r.stderr), (2, b"", True))

    def test_what_the_job_refuses(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for env in ({"NOCONDA": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "STOP" in r.stdout, len(self.calls())), (2, True, 2), r.stdout)
            (pw / "tmp").rmdir()
        with (pw / "code/nd-unfolding/xsec_nd.py").open("a") as f:
            f.write("#\n")
        self.assertIn("not clean", self.job(pw).stdout)
        (pw / "tmp").rmdir()
        with (pw / "inputs.sha256").open("a") as f:
            f.write("x\n")
        self.assertIn("a sent file changed", self.job(pw).stdout)
        self.assertEqual(len(self.calls()), 2)

    def test_each_refusal_comes_before_any_job(self):
        for env, why in (({"SQ": "5 feat139 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"), ({"USED": "10099.5"}, "half the m5425 balance"),
                         ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")):
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_event_file_or_a_large_clone_stops_before_any_job(self):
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

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env, last in (({"T_ACC": "m3246"}, "777"), ({"T_QOS": "shared"}, "777"), ({"T_TL": "02:30:00"}, "777"), ({"T_N": "2"}, "777"), ({"REL": "1"}, "777"),
                          ({"SBFAIL": "1"}, "-u josephrb -n feat139"), ({"SBOUT": "x"}, "-u josephrb -n feat139")):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, f"scancel {last}", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "feat139-20261222T010203Z"), ("fetch", "small139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_nothing_is_generated_without_a_commit(self):
        if not MK.C:
            self.assertRaisesRegex(SystemExit, "not filled in", MK.generate)
        self.assertEqual(set(MK.generate(HEAD)), {"inputs.sha256", "submit_remote.sh", "connect_feat139.sh"})

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_feat139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_inputs(self):
        """Two files by the sums in inputs-139.json, the third by the program's own; the paths are note-exec's."""
        pins = {f"{P}/{r['name']}": r["sha256"] for r in json.loads((PKG.parent / "inputs-139-20261211/inputs-139.json").read_text())["inputs"]}
        want = MK.expected()
        self.assertEqual([pins[MK.PATHS[k]] for k in ("npz", "bkg")], [want["npz"], want["bkg"]])
        self.assertEqual(MK.generate(HEAD)["inputs.sha256"].decode(), "".join(f"{want[k]}  {MK.PATHS[k]}\n" for k in ("npz", "bkg", "ratio")))

    def test_the_charge_is_under_the_limit(self):
        head = MK.submit(HEAD, b"x\n").decode()
        (h, m), = re.findall(r"(?m)^TL=(\d\d):(\d\d):00; NODE_H=2 ", head)
        self.assertLess(int(h) + int(m) / 60, 2)         # one whole node; the rules' limit is 2 node-hours

    def test_nothing_deletes(self):
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_tail.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))


class Launcher(unittest.TestCase):
    NAME = "connect_feat139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("feat139-")).resolve()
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
                         OUTROOT=f"{self.d}/out", CLOSEDROOT=f"{self.d}/priv/closed", STOPFILE=f"{self.d}/NERSC-STOP", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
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
        pw = "feat139-20261222T010203Z"
        for rc, *args in [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                          (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "small139" + pw[7:]), ("debug",)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_stop_file(self):
        (self.d / "NERSC-STOP").write_text("")
        for x in ("submit",), ("fetch", "feat139-20261222T010203Z"):
            r = self.go(self.sha, TOKEN, *x)
            self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True), r.stdout)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_a_fetch_needs_the_closed_folder(self):
        shut, fetch = self.d / "priv/closed", (self.sha, TOKEN, "fetch", "feat139-20261222T010203Z")
        for how in (lambda: shut.chmod(0o750), shut.rmdir, lambda: shut.symlink_to(self.d / "out")):
            how()
            r = self.go(*fetch)
            self.assertEqual((r.returncode, "the closed folder" in r.stdout), (3, True), r.stdout)
            self.assertEqual(self.go(self.sha, TOKEN, "submit", "--check-only").returncode, 0)       # a submission brings no result
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch feat139-20261222T010203Z", "fetch_remote.sh")):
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
            else:                                        # the results go into the closed folder only
                self.assertEqual(([p.read_text() for p in shut], shut[0].parent.name, (out / "s.out").exists(), (out / "s-rc.txt").read_text()), (["remote\n"], out.name, False, "2\n"))


if __name__ == "__main__":
    unittest.main()
