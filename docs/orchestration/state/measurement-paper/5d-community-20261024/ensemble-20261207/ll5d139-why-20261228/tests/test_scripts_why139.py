"""The launch scripts of the runs that explain LL5D-139 against stand-ins for Slurm, ssh and the unfoldings. Chain runs the way: the login's D with its real sparse
checkouts, its real table and list, the job script with the real driver, a part of A with a crash, the step for the rest, and the fetch. Nothing connects anywhere.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-why-20261228/tests/test_scripts_why139.py
"""
import contextlib
import difflib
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
MAINPKG = PKG.parent / "ll5d139-launch-20261223"
sys.path[:0] = [str(MAINPKG / "tests")]
import test_scripts139 as ts  # noqa: E402  (sets the import paths)
import test_why139 as tst  # noqa: E402
from test_scripts139 import P, PRODUCER, REPO, git, tl  # noqa: E402,F401

cw, w, ec, c139 = tst.cw, tst.w, tl.ec, tst.c139
MAIN = "ll5d139-main-20261226T094923Z"
FOLDER = "ll5d139-why-20270101T000000Z"
SRUN = f"""while [ "$1" != -B ]; do shift; done; shift
exec {sys.executable} -B {tst.__file__} --stand-in-why "$@" """


class Why(ts.Login):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rel = PKG.relative_to(REPO)
        git(cls.src, "sparse-checkout", "add", f"/{rel}/")
        shutil.copytree(PKG, cls.src / rel, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        git(cls.src, "add", "--sparse", ".")
        git(cls.src, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", "made up, 2")
        cls.M = git(cls.src, "rev-parse", "HEAD")
        cls.s, _ = w.build(cls.t, cls.t_sha)
        cls.s_sha = ec.sha256_bytes((json.dumps(cls.s, indent=1, sort_keys=True) + "\n").encode())
        cls.main = cls.d / MAIN                                                # of the main run, only what main-reads139.txt names
        tst.Made.main_run(cls.main, cls.s, cls.t, cls.t_sha)
        keep = set(cw.reads(cls.t, cls.s)) | {"first/launch-run.json"}
        for f in [f for f in cls.main.rglob("*") if f.is_file() and str(f.relative_to(cls.main)) not in keep]:
            f.unlink()

    def setUp(self):
        super().setUp()
        shutil.copytree(self.main, self.ps / MAIN, copy_function=os.link)
        s = (self.w / "bin/scontrol").read_text()                              # the Slurm stand-in, with the lines that this package reads back too
        self.assertEqual(s.count('"ExcNodeList=" + named,'), 1)
        s = s.replace('"ExcNodeList=" + named,', '"ExcNodeList=" + named, "NumNodes=" + os.environ.get("T_NODES", "1-1"), "ArrayTaskId=" + os.environ.get("T_PARTS", opt("--array")),')
        for n in ("sbatch", "scontrol", "scancel"):
            (self.w / "bin" / n).write_text(s)
        ts.fake(self.w, "srun", SRUN)

    def bash(self, name, *args, **env):
        src = (PKG / name).read_text()
        src = re.sub(r"^LIST_SHA=[0-9a-f]{64}", f"LIST_SHA={self.s_sha}", src, flags=re.M)     # of the made-up repository's table
        for a, b in ((f"P={P}\n", f"P={self.ps}\n"), (f"P={P};", f"P={self.ps};"), ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={sys.executable}"),
                     ("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PY={sys.prefix}/bin/python3")):
            src = src.replace(a, b)
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *args], input=src.encode(), capture_output=True, timeout=250,
                              env={**clean, "PATH": f"{self.w}/bin:{os.environ['PATH']}", "T_DIR": str(self.w), **env})

    def said(self, r):
        return (r.stdout + r.stderr).decode(errors="replace")[-3000:]

    def good(self, r, rc=0, why=""):
        self.assertEqual(r.returncode, rc, self.said(r))
        self.assertIn(why, self.said(r))
        return r

    def job(self, part=None, node="c1", **env):
        """Run the last submitted job script with its own arguments, as Slurm would."""
        a = self.calls()[-1]
        i = next(i for i, x in enumerate(a) if re.search(r"/job_why139-[^/]*\.sh$", x))
        self.assertTrue((Path(a[i]).stat().st_mode & 0o777) == 0o500)
        table = Path(a[i + 4].rpartition(":")[0])
        env = {"SLURMD_NODENAME": node, "SLURM_JOB_ID": f"77{part or 0}", "L139_TABLE": str(table), "L139_LIST": str(table.parents[1] / "list/why139.json"), **env}
        if part is not None:
            env["SLURM_ARRAY_TASK_ID"] = str(part)
        return self.bash("job_why139.sh", *a[i + 1:], **env)


for _n in [n for n in dir(ts.Login) if n.startswith("test_")]:
    setattr(Why, _n, None)                                                    # the main run's own tests run in their own file


class Chain(Why):
    def test_the_way(self):
        r = self.good(self.bash("login_why139.sh", "D", self.M, self.t_sha, T_SQ="ll5d139_stat_all\n"))      # the large step of the 205 bins may run meanwhile
        pw = Path(re.search(r"^SUBMITTED mode=D jobs=1001 PW=(\S+)$", r.stdout.decode(), re.M).group(1))
        (a,) = self.calls()
        for k, v in (("-A", "m5425"), ("-C", "cpu"), ("-N", "1"), ("-q", "regular"), ("-t", "02:30:00"), ("-J", "ll5d139_why_d")):
            self.assertEqual(a[a.index(k) + 1], v)
        self.assertTrue({"--hold", "--exclusive", "--no-requeue", "--licenses=scratch,cfs", "--array=0-0"} <= set(a))
        self.assertEqual(self.calls("scontrol")[-1], ["release", "1001"])
        self.assertIn(b"\njob 1001 ll5d139_why_d regular 02:30:00 array=0-0 last_start=7000\n", r.stdout)
        self.assertEqual(json.loads((pw / "list/why139.json").read_text()), self.s)
        go = lambda mode, *more, **env: self.bash("login_why139.sh", mode, self.M, self.t_sha, pw.name, *more, **env)  # noqa: E731
        self.good(go("A"), 2, "controls of D are not good")                    # D has not run yet
        self.good(self.job(0, T_SQ="cov2d_x\n"), 2, "a job cov2d* is queued")
        self.assertFalse((pw / "why").exists())
        self.good(self.job(0, T_SQ="ll5d139_stat_all\n"))
        self.good(self.bash("login_why139.sh", "D", self.M, self.t_sha), 2, "already ran D")
        self.good(self.bash("fetch_why139.sh", "products", pw.name, "D"))
        self.good(self.bash("fetch_why139.sh", "products", pw.name, "A"), 3, "why/A-0 is not a PASS, and no rest passed")
        self.good(go("rest", "A:5"), 2, "A has not run")
        n = len(self.calls())
        self.good(go("A", T_SA="1|ll5d139_why_d|COMPLETED|108001|1\n"), 2, "would pass 45")         # 30 used, and 15 asked for
        self.assertEqual(len(self.calls()), n)
        self.good(go("A", T_SA="1|ll5d139_why_d|COMPLETED|5000|1\n2|ll5d139_stat_all|RUNNING|900000|9\n"))
        a = self.calls()[-1]
        self.assertEqual((a[a.index("-t") + 1], a[a.index("-J") + 1], "--array=0-4" in a, a[-1]), ("03:00:00", "ll5d139_why_a", True, "60"))
        self.good(go("A"), 2, "ll5d139_why_a was submitted before")
        self.good(go("C", T_SQ="ll5d139_why_a\n"), 2, "is queued or running")
        crash = self.s["runs"]["A"][4][1]["name"]
        self.good(self.job(4, "c4", L139_DO=f"rc@{crash}"), 1)
        for k in (1, 2, 3):
            self.good(self.job(k, f"c{k}"))
        self.good(go("rest", "A:1"), 2, "take 2 nodes and not 1")           # all of part 0, and the crash
        self.good(go("rest", "A:2", T_PARTS="0"), 2, "does not show the parts 0-1")
        jobs = pw / "jobs.txt"
        self.good(go("rest", "A:2"), 2, "ll5d139_why_a_rest was submitted before")                 # even then: the director decides
        jobs.write_text("".join(x for x in jobs.read_text().splitlines(True) if "_rest" not in x))
        self.good(go("rest", "A:2"))
        a = self.calls()[-1]
        self.assertEqual((a[a.index("-t") + 1], a[a.index("-J") + 1], "--array=0-1" in a, a[-2:]), ("03:00:00", "ll5d139_why_a_rest", True, ["60", "2"]))
        for k in (0, 1):
            self.good(self.job(k, f"d{k}"))
        r = self.good(self.bash("fetch_why139.sh", "logs", pw.name))
        for x in (b"why/D-0/launch-run.json", b"why/A-3/rows.jsonl", b"why/A-rest-1/rows.jsonl", b"== FAILED-MEMBER why/A-4/logs/" + crash.encode()):
            self.assertIn(x, r.stdout)
        self.assertNotIn(b"PK\x03\x04", r.stdout)
        home = self.w / "home"
        home.mkdir()
        for run, folders in (("D", {"D-0"}), ("A", {"A-1", "A-2", "A-3", "A-4", "A-rest-0", "A-rest-1"})):
            r = self.good(self.bash("fetch_why139.sh", "products", pw.name, run))
            with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
                self.assertEqual({x.name.split("/")[1] for x in tar.getmembers()}, folders)
                tar.extractall(home, filter="data")
        code = json.loads(next((home / "why/D-0/same-g18/ensemble-union").glob("*.json")).read_text())
        code = {k: code.get(k) for k in ("code_sha256", "ll5d139_code_sha256", "fixval_code_sha256")}
        for run, n in (("D", 10), ("A", 44)):
            done, failed = cw.verify(home, run, self.ps / MAIN, self.t, self.t_sha, self.s, self.s_sha, code)
            self.assertEqual((len(done), failed), (n, []))
        self.assertRegex(done[crash]["folder"], "^why/A-rest-[01]/")
        self.good(go("C-ar23-more"))
        a = self.calls()[-1]
        self.assertEqual((a[a.index("-J") + 1], "--array=0-2" in a), ("ll5d139_why_c_ar23_more", True))
        self.good(self.job(2, "e2"))
        self.assertEqual({c["kind"] for c in self.s["runs"]["C-ar23-more"][2]}, {"C"})
        self.assertEqual(self.calls("scancel"), [["1003"]])                                   # only the one that read back wrong


class Refusals(Why):
    def refused(self, *args, why="", **env):
        self.good(self.bash("login_why139.sh", *args, **env), 2, why)

    def test_before_a_folder_is_made(self):
        t = ("D", self.M, self.t_sha)
        before = sorted(self.ps.iterdir())
        for args in ((), t[:2], (*t, "x"), (*t, FOLDER), ("D", "x", self.t_sha), ("A", *t[1:]), ("A", *t[1:], "../x"), ("A", *t[1:], MAIN), ("B", *t[1:], FOLDER), ("A-more", *t[1:], FOLDER),
                     ("rest", *t[1:], FOLDER), ("rest", *t[1:], FOLDER, "A"), ("rest", *t[1:], FOLDER, "A:0"), ("rest", *t[1:], FOLDER, "A:6"), ("rest", *t[1:], FOLDER, "B:1"),
                     ("rest", *t[1:], FOLDER, "A:1:1"), ("rest", *t[1:], FOLDER, "A", "1"), ("A", *t[1:], FOLDER, "2")):
            with self.subTest(args=args):
                self.refused(*args, why="usage")
        self.refused("rest", *t[1:], FOLDER, "D:2", why="D has 1 nodes")
        self.refused("rest", *t[1:], FOLDER, "A-g18-more:4", why="A-g18-more has 3 nodes")
        self.refused("A", *t[1:], FOLDER, why="STOP no ")
        for env, why in (({"T_SQ": "ll5d139_why_d\n"}, "is queued or running"), ({"T_SQ": "x\nmet_a\n"}, "is queued or running"), ({"T_SA": "1|cov2d_x|RUNNING|5|1\n"}, "cov2d job is unended"),
                         ({"T_SA": "1|ll5d139_why_d|TIMEOUT|153001|1\n"}, "would pass 45"), ({"T_SA": "1|ll5d139_why_d|TIMEOUT||1\n"}, "would pass 45"),
                         ({"T_INO": "9.17", "T_INOP": "91.7%"}, "pscratch quota"), ({"T_TIB": "18.50", "T_TIBP": "92.5%"}, "pscratch quota"),
                         ({"SBATCH_QOS": "x"}, "Slurm input variable"), ({"ENS_DRY_RUN": "1"}, "ENS_DRY_RUN")):
            with self.subTest(env=env):
                self.refused(*t, why=why, **env)
        (self.ps / MAIN).rename(self.ps / "y")
        self.refused(*t, why="the main run's folder")
        (self.ps / "y").rename(self.ps / MAIN)
        self.assertEqual((sorted(self.ps.iterdir()), self.calls()), (before, []))

    def test_a_wrong_table_list_or_a_job_that_reads_back_wrong(self):
        self.refused("D", self.M, "0" * 64, why="not the GO's")
        real, type(self).s_sha = self.s_sha, "0" * 64
        try:
            self.refused("D", self.M, self.t_sha, why="the list is ")
        finally:
            type(self).s_sha = real
        self.assertEqual(self.calls(), [])
        for env, why, gone in (({"T_QOS": "debug"}, "is not in regular", ["1001"]), ({"T_NODES": "2"}, "is not one node", ["1002"]), ({"T_PARTS": "0-1"}, "does not show the parts", ["1003"]),
                               ({"T_LOST": "1"}, "sbatch ll5d139_why_d", ["-u", "josephrb", "-n", "ll5d139_why_d"])):
            with self.subTest(env=env):
                self.refused("D", self.M, self.t_sha, why=why, **env)
                self.assertEqual(self.calls("scancel")[-1], gone)
        self.assertNotIn("release", [c[0] for c in self.calls("scontrol")])

    def test_the_fetch_takes_only_its_own_words(self):
        for args in (("products", FOLDER), ("logs", FOLDER, "D"), ("products", FOLDER, "B"), ("products", MAIN, "D"), ("logs", "../x")):
            self.good(self.bash("fetch_why139.sh", *args), 2, "usage")


class Programs(unittest.TestCase):
    def test_the_programs_own_tests(self):
        r = subprocess.run([sys.executable, "-B", tst.__file__], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-6000:])
        skipped = "" if tst.has("ROOT", "lightgbm") else r" \(skipped=1\)"                # RealWriter; nothing else may be skipped
        self.assertRegex(r.stderr, rf"Ran 25 tests in [0-9.]+s\n\nOK{skipped}\n$")


class Texts(unittest.TestCase):
    def test_what_comes_from_the_main_runs_scripts_is_unchanged(self):
        new, old = (PKG / "login_why139.sh").read_text(), (MAINPKG / "login139.sh").read_text()
        for a, b in (("cancel() {\n", "# --- quota_ok:"), ("# --- quota_ok:", "# --- end of quota_ok\n")):
            self.assertEqual(new[new.index(a):new.index(b)], old[old.index(a):old.index(b)])
        self.assertIn(f"LIM=({19864223744 * 1024} 9200000 30000)", new)
        t = tst.real_table()
        s = w.build(t, tst.TABLE_SHA)[0]
        self.assertIn("\nLIST_SHA=" + ec.sha256_bytes((json.dumps(s, indent=1, sort_keys=True) + "\n").encode()) + " ", new)
        self.assertEqual((PKG / "main-reads139.txt").read_text().splitlines(), cw.reads(t, s))
        parts = {k: len(v) for k, v in s["runs"].items()}
        for name, line in (("D", r"D"), ("A", r"A\|C"), ("C", r"A\|C"), ("A-g18-more", r"\*-more"), ("C-ar23-more", r"\*-more")):
            h, m, minutes, last, nodes = map(int, re.search(rf"^  {line}\) +TL=(\d+):(\d+):00; MIN=(\d+); +LAST=(\d+); +NN=(\d);", new, re.M).groups())
            self.assertEqual((h * 60 + m, nodes), (minutes, parts[name]))
            longest = 1700 if name == "D" else 5 * 1700                         # seconds: a control that starts last, or a call that starts at once
            self.assertGreaterEqual(minutes * 60 - 300 - longest, last)
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_launch_why139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_launcher(self):
        new, old = (PKG / "connect_why139.sh").read_text().splitlines(), (MAINPKG / "connect139.sh").read_text().splitlines()
        new, old = new[new.index("set -u"):], old[old.index("set -u"):]
        gone = [x[2:] for x in difflib.ndiff(old, new) if x.startswith("- ")]
        self.assertEqual(sorted(re.sub(r"=.*", "", x) for x in gone if re.match("[A-Z_]+=", x)), ["OUTROOT", "SF", "SF_SHA", "SL", "SL_SHA"])
        self.assertEqual([x.strip() for x in gone if not re.match("[A-Z_]+=", x)], ['< "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"'])


class Unpack(unittest.TestCase):
    def test_only_why_and_each_part_only_once(self):
        spec = importlib.util.spec_from_file_location("unpack_why139", PKG / "unpack_why139.py")
        u = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(u)
        d = Path(tempfile.mkdtemp(prefix="unpack-why139-")).resolve()
        self.addCleanup(shutil.rmtree, d)
        out = d / "why-run"
        out.mkdir(mode=0o700)

        def tar(*names):
            with tarfile.open(d / "s.out", "w") as t:
                for n in names:
                    x = tarfile.TarInfo(n)
                    x.size = 3
                    t.addfile(x, io.BytesIO(b"abc"))
            return str(d / "s.out"), ec.sha256_file(d / "s.out"), str(out)
        with mock.patch.object(u, "TAR", re.compile(re.escape(str(d / "s.out")))), mock.patch.object(u, "FOLDER", str(out)), mock.patch.object(u, "KEEP_FREE", 0), \
                contextlib.redirect_stdout(io.StringIO()):
            for bad in (("main/a",), ("why/D-0/a", "own/b"), ("why/../a",), ("why/D-0/a", "why/D-0/a")):
                with self.assertRaises(u.Refused):
                    u.unpack(*tar(*bad))
            a = tar("why/D-0/a")
            with self.assertRaises(u.Refused):
                u.unpack(a[0], "0" * 64, a[2])
            self.assertEqual(os.listdir(out), [])
            u.unpack(*a)
            with self.assertRaisesRegex(u.Refused, "D-0.* already"):
                u.unpack(*a)
            u.unpack(*tar("why/A-0/b", "why/A-1/c"))
            self.assertEqual(sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()), ["why/A-0/b", "why/A-1/c", "why/D-0/a"])
            with self.assertRaisesRegex(u.Refused, "A-1.* already"):               # nothing of a tar goes in if one part is there
                u.unpack(*tar("why/A-1/c", "why/C-0/d"))
            self.assertFalse((out / "why/C-0").exists())
            self.assertEqual([p.name for p in d.iterdir() if p.name.startswith("unpacking-")], [])


class Launcher(ts.Launcher):
    """The main run's tests of the gates, on this launcher."""

    def setUp(self):
        super().setUp()
        for f in ("login_why139.sh", "fetch_why139.sh"):
            shutil.copy(PKG / f, self.pkg)
        blk = lambda s: s[s.index("# --- environment-bound constants"):s.index("# --- end of the block")]  # noqa: E731
        src, made = (PKG / "connect_why139.sh").read_text(), (self.pkg / "connect139.sh").read_text()
        (self.pkg / "connect_why139.sh").write_text(src.replace(blk(src), blk(made) + f"PRODUCTS={self.d}/products\n"))
        (self.d / "products").mkdir(mode=0o700)
        self.sha = ec.sha256_file(self.pkg / "connect_why139.sh")

    def go(self, *args, launcher="connect_why139.sh", **env):
        return super().go(*args, launcher=launcher, **env)

    def test_the_tar_goes_to_the_closed_folder_only(self):
        a = (self.sha, ts.TOKEN, "fetch", "products", FOLDER, "D")
        r = self.go(*a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (shut,), (out,) = (list((self.d / x).glob("fetch-*")) for x in ("products", "out"))
        self.assertEqual(([p.name for p in shut.iterdir()], shut.stat().st_mode & 0o777), (["s.out"], 0o700))
        self.assertTrue((out / "s.err").exists() and not (out / "s.out").exists())
        (self.d / "products").chmod(0o750)
        for args in (a, (*a, "--check-only")):
            r = self.go(*args)
            self.assertEqual((r.returncode, "not " in r.stdout and " 700" in r.stdout), (3, True), r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, ts.TOKEN, "fetch", "logs", FOLDER, "--check-only").returncode, 0)          # the logs don't need it
        self.assertEqual(len((self.d / "ssh.log").read_text().splitlines()), 1)

    def test_one_call_sends_the_snapshot_of_its_script(self):
        for args, script, out in ((("login", "rest", "1" * 40, "2" * 64, FOLDER, "A-g18-more:2"), "login_why139.sh", "login"), (("fetch", "logs", FOLDER), "fetch_why139.sh", "fetch")):
            self.assertEqual(self.go(self.sha, ts.TOKEN, *args, "--check-only").returncode, 0)
            r = self.go(self.sha, ts.TOKEN, *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / script).read_bytes())
            self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith("bash -s " + " ".join(args[1:])))
            self.assertEqual(len(list((self.d / "out").glob(out + "-*"))), 1)
        self.assertEqual(len((self.d / "ssh.log").read_text().splitlines()), 2)
        (self.pkg / "login_why139.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, ts.TOKEN, "login", "D", "1" * 40, "2" * 64).returncode, 3)


for _n in [n for n in dir(ts.Launcher) if n.startswith("test_")]:
    setattr(Launcher, _n, None)


if __name__ == "__main__":
    unittest.main()
