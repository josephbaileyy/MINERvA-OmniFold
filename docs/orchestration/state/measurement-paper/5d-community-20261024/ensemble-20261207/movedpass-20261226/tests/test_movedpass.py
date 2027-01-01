"""Tests of movedpass-20261226 (local; no NERSC, no real event).
    python3 -B tests/test_movedpass.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository, with made-up input files. The
job then runs from the files it wrote; only the setup script and run_moved.py are replaced. The programs have their own tests in nd-unfolding/moved_pass."""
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

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_movedpass", PKG / "mk_movedpass.py")
REPO = MK.S.REPO
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
HEAD = subprocess.run([GIT, "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
OLD = 10 ** 18


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    d.mkdir(exist_ok=True, parents=True)
    (d / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / name).chmod(0o755)


# run_moved.py's stand-in: what it was given, and the files that it leaves
PROGRAM = '''import json, os, sys
from pathlib import Path
cfg, work, periods = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), sys.argv[3:]
with open(os.environ["T"] + "/calls", "a") as fh:
    print("program", *sys.argv[1:], "|", *(os.environ.get(k, "unset") for k in ("TMPDIR", "MINERVA_PREFIX", "CODEX_HOME", "PYTHONPATH")), file=fh)
print("records and counts")
for p in periods:
    (work / f"{p}.root").write_text("VALUE")
    (work / f"logs/{p}.log").write_text(f"moved_dump {p}\\n")
for n in ("records.json", "check.json", "headers.sha256", "moved_dump", "logs/build.log"):
    if n != os.environ.get("LACKS"):
        (work / n).write_text(f"made {n}\\n")
if os.environ.get("LONG"):
    (work / "logs/build.log").write_text("long line of the compiler\\n" * 100000)
if os.environ.get("TOUCH"):
    open(os.environ["TOUCH"], "a").write("#")
sys.exit(int(os.environ.get("PRC", "0")))
'''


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
        show = ('echo "JobId=777 JobName=movedpass Account=${T_ACC:-m5425} TimeLimit=${T_TL:-01:30:00} QOS=${T_QOS:-shared} NumNodes=1 NumCPUs=${T_CPU:-16} '
                'MinMemoryNode=${T_MEM:-29G} JobState=PENDING Reason=JobHeldUser x"')
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"',
                     "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch ${KIB:-19283522952}  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {show}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "python3": f'case "$*" in *"numpy, ROOT"*) [ -z "${{NOROOT:-}}" ] || exit 1; echo "${{ENVV:-python 3.11.14 numpy 1.26.4}}"; echo "root 6.28/12"; exit ;; '
                                f'*/run_moved.py*) shift 2; exec {sys.executable} -B {self.d}/program.py "$@" ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d / "bin", n, b)
        (self.d / "program.py").write_text(PROGRAM)
        (self.d / "setup.sh").write_text("echo setup; export MINERVA_PREFIX=/opt/mnv CODEX_HOME=/c TMPDIR=/t PYTHONPATH=/env\n")
        self.files = [self.root / x for x in ("a.npz", "b.npy", "c.root")]
        for f in self.files:
            f.write_text(f.name)
            os.utime(f, ns=(OLD, f.stat().st_mtime_ns))
        self.sent = {"files.tsv": f"{self.files[0]}\t5\n{self.files[1]}\t5\n{self.files[2]}\t-\n".encode()}

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(HEAD, self.sent).decode()
        return self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                             ("\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"\nPY={sys.executable}\n"), *edit), "submit", **env)

    def job(self, pw, **env):
        src = subst((pw / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), (f"\nSETUP={P}/MINERvA-OmniFold/setup_salloc_env.sh\n", f"\nSETUP={self.d}/setup.sh\n"),
                    (f"\nSETUP_SHA={sha(REPO / 'setup_salloc_env.sh')}\n", f"\nSETUP_SHA={env.pop('SETUP_SHA', sha(self.d / 'setup.sh'))}\n"))
        return self.sh(src, str(pw), SLURM_JOB_ID="777", PYTHONPATH="/login", **env)

    def ended(self, pw, j, **env):
        for x, text in (("out", j.stdout), ("err", j.stderr)):
            (pw / f"logs/job-777.{x}").write_text(text)
        return self.fetch(pw, **env)

    def fetch(self, pw, **env):
        env.setdefault("SA", "JobID|JobName|Account|QOS|State|ExitCode|Start\n777|movedpass|m5425|shared|COMPLETED|0:0|x\n777.batch|batch|m5425||COMPLETED|0:0|x\n")
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name, **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^movedpass-\d{8}T\d{6}Z$")
        return got

    def submitted(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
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
        self.assertEqual(c[0], f"sbatch --parsable --hold -A m5425 -C cpu -N 1 -n 1 -c 16 --mem=29G --no-requeue --licenses=scratch -q shared -t 01:30:00 -J movedpass --chdir {pw} "
                               f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job.sh {pw}")
        self.assertIn("777|movedpass|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertIn("input files as recorded: 3 of 3\n", r.stdout)
        self.assertEqual([f.name for f in self.files if f.stat().st_atime_ns != OLD], [])
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 200)
        j = self.job(pw)
        self.assertEqual((j.returncode, j.stderr), (0, ""), j.stdout[-2000:])
        self.assertEqual(self.calls()[2:], [f"program {pw}/config.json {pw}/work 1L | {pw}/tmp /opt/mnv unset /env"])
        self.assertRegex(j.stdout, r"\nsize: \d+ KiB in work, \d+ KiB in code\nMOVEDPASS rc=0 ")
        self.assertEqual(len((pw / "products.sha256").read_text().splitlines()), 5)
        r = self.ended(pw, j)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-800:])
        for x in ("\n777|movedpass|m5425|shared|COMPLETED|0:0|x\n", "\nmade records.json\n", "\nmade check.json\n", "\nmade headers.sha256\n", "\nmoved_dump 1L\n", "\nsetup\n", "\nwork/1L.root 5 bytes\n"):
            self.assertIn(x, r.stdout)
        self.assertNotIn("VALUE", r.stdout)
        n = len(self.calls())
        self.assertEqual(self.job(pw).returncode, 2)     # the job itself never runs twice
        self.assertEqual(len(self.calls()), n)

    def test_the_code_copy_has_the_programs(self):
        """What run_moved.py needs of the repository, in a clone with only what cone.txt names; it gets as far as the environment."""
        pw = self.submitted()
        r = subprocess.run([sys.executable, "-B", str(pw / "code/nd-unfolding/moved_pass/run_moved.py"), str(pw / "config.json"), str(pw), "1L"], capture_output=True, text=True,
                           env={**os.environ, "MINERVA_PREFIX": "/elsewhere"})
        self.assertIn("STOP the environment is of /elsewhere", r.stdout, r.stderr)
        for f in ("MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h", "MINERvA101/MINERvA-101-Cross-Section/cuts/MaxPtMu.h", "nd-unfolding/moved_pass/moved_dump.cpp",
                  "nd-unfolding/moved_pass/check_moved.py", *(f"2d-unfolding/playlist_manifests/{p}_MC.txt" for p in MK.PERIODS)):
            self.assertTrue((pw / "code" / f).is_file(), f)

    def test_a_started_job_stops_a_second_one(self):
        for state, second in (("777|movedpass|COMPLETED|812\n", True), ("777|movedpass|CANCELLED by 1|0\n", False), ("777|other|COMPLETED|812\n", False)):
            with self.subTest(state):
                r = self.submit(SA=state)
                self.assertEqual((r.returncode, "has already started" in r.stdout, bool(self.calls())), (2, True, False) if second else (0, False, True), r.stdout[-600:])
                self.clear()

    def test_a_failed_program_is_shown(self):
        pw = self.submitted()
        j = self.job(pw, PRC="2", LACKS="check.json")
        self.assertEqual((j.returncode, "MOVEDPASS rc=2 " in j.stdout), (2, True))
        r = self.ended(pw, j)
        self.assertEqual((r.returncode, "MISSING work/check.json" in r.stdout, "MOVEDPASS rc=2 " in r.stdout, "made records.json" in r.stdout), (3, True, True, True), r.stdout[-800:])

    def test_a_long_log_is_cut(self):
        pw = self.submitted()
        r = self.ended(pw, self.job(pw, LONG="1"))
        self.assertEqual((r.returncode, "TOO LONG work/logs/build.log: 2600000 bytes" in r.stdout, r.stdout.count("long line of the compiler")), (3, True, 200))

    def test_the_fetch_waits_for_the_end(self):
        r = self.fetch(self.submitted(), SQ="777\n")
        self.assertEqual((r.returncode, "has not ended" in r.stdout), (2, True))

    def test_code_that_changes_during_the_job_fails_it(self):
        for f in ("code/nd-unfolding/moved_pass/check_moved.py", "cone.txt"):
            pw = self.submitted()
            j = self.job(pw, TOUCH=str(pw / f))
            self.assertEqual((j.returncode, "MOVEDPASS rc=9 " in j.stdout), (9, True), j.stdout[-800:])
            self.clear()

    def test_what_the_job_refuses(self):
        pw = self.submitted()

        def refused(why, **env):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, why in r.stdout, len(self.calls())), (2, True, 2), r.stdout)
            for x in ("work/logs", "work", "tmp"):
                (pw / x).rmdir()
        refused("the setup script is not the committed one", SETUP_SHA="0" * 64)
        refused("does not import", NOROOT="1")
        refused("the environment is not", ENVV="python 3.11.14 numpy 2.0.0")
        with (pw / "code/nd-unfolding/moved_pass/run_moved.py").open("a") as f:
            f.write("#\n")
        refused("not clean")
        with (pw / "config.json").open("a") as f:
            f.write("x\n")
        refused("a sent file changed")

    def test_each_refusal_comes_before_any_job(self):
        for env, why in (({"SQ": "5 movedpass PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING|5\n"}, "cov2d job is unended"), ({"USED": "10099.85"}, "half the m5425 balance"),
                         ({"FILES": "9999001"}, "the scratch room"), ({"KIB": "21472739329"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")):
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_input_file_or_a_large_clone_stops_before_any_job(self):
        def stops(why, **k):
            r = self.submit(**k)
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        stops("over 10", edit=[("INODE_CAP=900 ", "INODE_CAP=10 ")])
        self.files[1].write_text("longer")
        stops(f"{self.files[1]}: NOT THERE, NOT OURS OR ANOTHER SIZE\ninput files as recorded: 2 of 3\n")
        self.files[1].write_text("b.npy")
        self.files[2].unlink()
        stops("2 of 3")
        self.files[2].symlink_to(self.files[1])
        stops("2 of 3")
        self.files[2].unlink()
        self.files[2].write_text("c.root")
        # the sent list is shorter than the number of rows that the script was written for
        src = MK.submit(HEAD, self.sent)
        self.assertEqual(src.count(b' "$PW/files.tsv" 3 || stop'), 1)
        stops("input files as recorded: 3 of 3\nSTOP an input file", edit=[(' "$PW/files.tsv" 3 || stop', ' "$PW/files.tsv" 4 || stop')])

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env, last in (({"T_ACC": "m3246"}, "777"), ({"T_QOS": "regular_1"}, "777"), ({"T_CPU": "18"}, "777"), ({"T_MEM": "32G"}, "777"), ({"T_TL": "02:00:00"}, "777"), ({"REL": "1"}, "777"),
                          ({"SBFAIL": "1"}, "-u josephrb -n movedpass"), ({"SBOUT": "x"}, "-u josephrb -n movedpass")):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, f"scancel {last}", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_says_when_the_job_was_not_good(self):
        r = self.submit()
        self.assertEqual(r.returncode, 0, r.stdout[-600:])
        pw = self.pw()
        j = self.job(pw)
        good = "777|movedpass|m5425|shared|COMPLETED|0:0|x\n"
        for sa, rc in ((good, 0), ("", 3), (good.replace("COMPLETED", "FAILED"), 3), (good.replace("0:0", "2:0"), 3), (good.replace("777|", "778|"), 3), (good.replace("777|", "777.batch|"), 3)):
            r = self.ended(pw, j, SA=sa)
            self.assertEqual((r.returncode, "JOB NOT GOOD" in r.stdout, "== FILE work/check.json" in r.stdout), (rc, rc == 3, True), sa)

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "movedpass-20270105T010203Z"), ("fetch", "refg1r-20270105T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)
        (self.ps / "refg1r-20270105T010203Z").mkdir()
        r = self.sh(subst(src, (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", "refg1r-20270105T010203Z")
        self.assertEqual((r.returncode, "STOP usage" in r.stdout), (2, True))


class Generated(unittest.TestCase):
    def test_nothing_is_generated_without_a_commit(self):
        if not MK.C:
            self.assertRaisesRegex(SystemExit, "not filled in", MK.generate)
        self.assertEqual(set(MK.generate(HEAD)), {"config.json", "files.tsv", "submit_tail.sh", "submit_remote.sh", "connect_movedpass.sh"})

    @unittest.skipUnless(MK.C, "the frozen commit is not filled in yet")
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_movedpass.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skip("has run (job 64282472, 31 December 2026), its GO is used up; the comparison was corrected after it, and movedcmp-20261231 repeats it")
    def test_the_frozen_commit_has_todays_program(self):
        for n in ("nd-unfolding/moved_pass/run_moved.py", "nd-unfolding/moved_pass/moved_dump.cpp", "nd-unfolding/moved_pass/check_moved.py"):
            then = subprocess.run([GIT, "-C", str(REPO), "show", f"{MK.C}:{n}"], capture_output=True, check=True).stdout
            self.assertEqual(hashlib.sha256(then).hexdigest(), sha(REPO / n), n)

    def test_the_files(self):
        """The saved files of version 2, each with its sum, and the event files of the first period; all on scratch."""
        c = MK.config()
        self.assertEqual((len(c["bank"]), len(set(c["bank"].values())), len(c["shifted"]), len(c["sha256"])), (175, 175, 10, 187))
        self.assertEqual({c["sha256"][p] for p in (c["bkg"], c["signal"])}, {"d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a", "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"})
        self.assertTrue(all(re.fullmatch("[0-9a-f]{64}", s) for s in c["sha256"].values()))
        self.assertEqual((list(c["counts"]), c["counts"]["1L"], c["counts"]["1M"], sum(n for n, _ in c["counts"].values())), (c["periods"], [1056661, 7820], [16317862, 120642], 91390364))
        rows = [ln.split("\t") for ln in MK.files().decode().splitlines()]
        self.assertEqual((len(rows), len({p for p, _ in rows}), sum(n != "-" for _, n in rows)), (193, 193, 175))
        self.assertTrue(all(p.startswith(P + "/") for p, _ in rows))
        self.assertEqual({p for p, _ in rows} - set(c["sha256"]), set((REPO / "2d-unfolding/playlist_manifests/1L_MC.txt").read_text().split()))

    def test_the_library_makes_these_variations(self):
        """The event loop's own branch names, read at NERSC on 10 October, against the saved files. Rvp1pi repeats Rvn1pi and has no saved file."""
        text = (REPO / "docs/orchestration/state/next-preparation-20261009/sb1-prep/operands/universe_branches.json").read_text()
        check = load("check_moved", REPO / "nd-unfolding/moved_pass/check_moved.py")
        c = MK.config()
        for mode in ("w_truth_", "w_reco_"):
            made = {check.short(n) for n in re.findall(f'"{mode}([A-Za-z0-9_]+)"', text)}
            self.assertEqual(made, set(c["bank"]) | set(c["shifted"]) | {"Rvp1pi_0", "Rvp1pi_1"})

    def test_the_charge_and_the_memory(self):
        head = MK.submit(HEAD, {}).decode()
        (h, m, c, g, n), = re.findall(r"(?m)^TL=(\d\d):(\d\d):00; CPUS=(\d+); MEM=(\d+)G; NODE_H=([\d.]+) ", head)
        self.assertLessEqual((int(h) + int(m) / 60) * int(c) / 256, float(n))
        self.assertLessEqual(int(g) * 1024, int(c) * 1905)   # MB for each CPU in the shared queue, as measured in stageB/diagnostics/p4/DESIGN.md; with more, Slurm gives more CPUs

    def test_nothing_deletes_and_no_wildcard_on_scratch(self):
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh")) + MK.tail(b"x\n").decode()
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))
        self.assertIsNone(re.search(r"unlink|rmtree|os\.remove|os\.replace", (REPO / "nd-unfolding/moved_pass/run_moved.py").read_text()))
        self.assertNotIn("compgen -G", MK.submit(HEAD, {}).decode())


class Launcher(unittest.TestCase):
    NAME = "connect_movedpass.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("movedpass-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        gen = MK.generate(None if MK.C else HEAD)
        (self.pkg / "submit_remote.sh").write_bytes(gen["submit_remote.sh"])
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = gen[self.NAME].decode()
        for old in ("small139", "winj139", "refg1r"):
            self.assertNotIn(old, src)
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
        pw = "movedpass-20261222T010203Z"
        for rc, *args in [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                          (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "refg1r" + pw[9:]), ("debug",)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_stop_file(self):
        (self.d / "NERSC-STOP").write_text("")
        for x in ("submit",), ("fetch", "movedpass-20261222T010203Z"):
            r = self.go(self.sha, TOKEN, *x)
            self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True), r.stdout)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch movedpass-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (self.pkg / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
