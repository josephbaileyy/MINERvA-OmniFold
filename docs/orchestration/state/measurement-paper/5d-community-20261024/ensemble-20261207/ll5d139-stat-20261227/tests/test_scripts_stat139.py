"""The launch scripts of LL5D-139's new statistical replicas against stand-ins for Slurm, ssh and the unfoldings. Chain runs the way: the login's trial with its real
sparse checkouts, its real table and list, the job script with the real driver, the login's other steps, parts 0 and 11 of 12, the step for the rest, and the fetch. The check at home over
all 3,908 replicas is tested in nd-unfolding/tests/test_stat139.py, which Programs runs, because no automatic check runs it by itself. Nothing connects anywhere.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-stat-20261227/tests/test_scripts_stat139.py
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
import test_stat139 as tst  # noqa: E402
from test_scripts139 import P, PRODUCER, REPO, git, tl  # noqa: E402,F401

cs, st, ec, c139 = tst.cs, tst.st, tl.ec, tst.c139
MAIN = "ll5d139-main-20261226T094923Z"
FOLDER = "ll5d139-stat-20270101T000000Z"
SRUN = f"""while [ "$1" != -B ]; do shift; done; shift
exec {sys.executable} -B {tst.__file__} --stand-in-stat "$@" """


class Stat(ts.Login):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rel = PKG.relative_to(REPO)
        git(cls.src, "sparse-checkout", "add", f"/{rel}/")
        shutil.copytree(PKG, cls.src / rel, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        git(cls.src, "add", "--sparse", ".")
        git(cls.src, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", "made up, 2")
        cls.M = git(cls.src, "rev-parse", "HEAD")
        cls.s, roster = st.build(cls.t, cls.t_sha)
        cls.s_sha = ec.sha256_bytes((json.dumps(cls.s, indent=1, sort_keys=True) + "\n").encode())
        cls.main = cls.d / MAIN                                                # of the main run, only what main-reads139.txt names
        (cls.main / "first").mkdir(parents=True)
        (cls.main / "first/launch-run.json").write_text("{}")
        members = {m["name"]: m for m in cls.t["members"]}
        old = {m["name"] for x in st.TUNES for m in st.members(st.call(x, st.CONTROLS))}
        for k, names in enumerate(cls.t["tasks"]):
            if not old & set(names):
                continue
            root, rows = cls.main / "main" / f"task-{k}", {}
            for n in old & set(names):
                tl.fake_member(root / n, members[n], cls.t, f"n{k}", f"1{k}")
                rows[n] = {"product_sha256": ec.sha256_file(root / n / f"{n}.npz"), "union_sha256": ec.sha256_file(root / n / "ensemble-union" / f"{n}.union.npz")}
            (root / "launch-run.json").write_text(json.dumps({"schema": "ll5d139-run/1", "pass": "main", "index": k, "table_sha256": cls.t_sha, "verdict": "PASS",
                                                              "node": f"n{k}", "slurm_job": f"1{k}", "members": rows}))
        keep = set(cs.reads(cls.t)) | {"first/launch-run.json"}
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
        i = next(i for i, x in enumerate(a) if re.search(r"/job_stat139-[^/]*\.sh$", x))
        self.assertTrue((Path(a[i]).stat().st_mode & 0o777) == 0o500)
        table = Path(a[i + 4].rpartition(":")[0])
        env = {"SLURMD_NODENAME": node, "SLURM_JOB_ID": f"77{part or 0}", "L139_TABLE": str(table), "L139_LIST": str(table.parents[1] / "list/stat139.json"), **env}
        if part is not None:
            env["SLURM_ARRAY_TASK_ID"] = str(part)
        return self.bash("job_stat139.sh", *a[i + 1:], **env)


for _n in [n for n in dir(ts.Login) if n.startswith("test_")]:
    setattr(Stat, _n, None)                                                    # the main run's own tests run in their own file


class Chain(Stat):
    def test_the_way(self):
        r = self.good(self.bash("login_stat139.sh", "trial", self.M, self.t_sha))
        pw = Path(re.search(r"^SUBMITTED mode=trial jobs=1001 PW=(\S+)$", r.stdout.decode(), re.M).group(1))
        (a,) = self.calls()
        for k, v in (("-A", "m5425"), ("-C", "cpu"), ("-N", "1"), ("-q", "regular"), ("-t", "01:50:00"), ("-J", "ll5d139_stat_trial")):
            self.assertEqual(a[a.index(k) + 1], v)
        self.assertTrue({"--hold", "--exclusive", "--no-requeue", "--licenses=scratch,cfs"} <= set(a))
        self.assertEqual(self.calls("scontrol")[-1], ["release", "1001"])
        self.assertIn(b"\njob 1001 ll5d139_stat_trial regular 01:50:00 array=- last_start=60\n", r.stdout)
        self.assertEqual(json.loads((pw / "list/stat139.json").read_text()), self.s)
        go = lambda mode, *more, **env: self.bash("login_stat139.sh", mode, self.M, self.t_sha, pw.name, *more, **env)  # noqa: E731
        self.good(go("all"), 2, "is not good")                                 # no trial yet
        self.good(self.job())
        self.good(self.bash("login_stat139.sh", "trial", self.M, self.t_sha), 2, "already ran a trial")
        f = pw / "stat/trial-0/launch-run.json"
        raw = f.read_text()
        rec = json.loads(raw)
        rec["members"]["stat-ar23-59-62"]["seconds"] = 4 * 1571.0
        f.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
        self.good(go("all"), 2, "ask the director")
        f.write_text(raw)
        self.good(go("rest", "12"), 2, "all has not been submitted")
        n = len(self.calls())
        own = "9|ll5d139_own_all_|COMPLETED|16200|1\n" * 4 + "8|ll5d139_own_trial|COMPLETED|1541|1\n"         # the repeated blocks' 18.43 node-hours at most count too
        self.good(go("all", T_SA=own + "1|ll5d139_stat_trial|COMPLETED|16500|1\n"), 2, "would pass 200")
        self.assertEqual(len(self.calls()), n)
        self.good(go("all", T_SA=own + "1|ll5d139_stat_trial|COMPLETED|6300|1\n2|ll5d139_main|COMPLETED|900000|9\n"))
        a = self.calls()[-1]
        self.assertEqual((a[a.index("-t") + 1], a[a.index("-J") + 1], "--array=0-11" in a, a[-1]), ("14:45:00", "ll5d139_stat_all", True, "45100"))
        self.good(self.job(0, T_SQ="cov2d_x\n"), 2, "a job cov2d* is queued")
        self.assertFalse((pw / "stat/all-0").exists())
        crash = self.s["tasks"][11][1]["name"]
        self.good(self.job(11, "c11", L139_DO=f"rc@{crash}"), 1)
        self.good(go("all"), 2, "use rest")
        self.good(self.bash("fetch_stat139.sh", "products", pw.name), 3, "stat/all-0 is not a PASS, and no rest passed")
        for k in range(1, 11):                                                 # the other parts by their lines only: the check at home has its own test
            (pw / "stat" / f"all-{k}").mkdir()
            head = {"schema": c139.SCHEMA_RUN, "pass": "stat-all", "index": k, "table_sha256": self.t_sha, "list_sha256": self.s_sha}
            (pw / "stat" / f"all-{k}/rows.jsonl").write_text("".join(json.dumps(x) + "\n" for x in (head, *({"name": c["name"], "verdict": "PASS"} for c in self.s["tasks"][k]))))
        self.good(go("rest", "1"), 2, "66 calls are missing, which takes 2 nodes and not 1")   # all of part 0, and the crash
        self.good(go("rest", "2", T_SQ="ll5d139_stat_all\n"), 2, "is queued or running")
        self.good(go("rest", "2", T_SA="1|ll5d139_stat_all|COMPLETED|615600|1\n"), 2, "would pass 200")      # 171 used, and 29.5 asked for
        self.good(go("rest", "2", T_PARTS="0"), 2, "does not show the parts 0-1")
        self.assertEqual(self.calls("scancel")[-1:], [[self.calls("scontrol")[-1][-1]]])       # the job that reads back wrong is taken away, not released
        jobs = pw / "jobs.txt"
        self.good(go("rest", "2"), 2, "rest was submitted before")             # even then: the director decides
        jobs.write_text("".join(x for x in jobs.read_text().splitlines(True) if "_rest" not in x))
        self.good(go("rest", "2"))
        a = self.calls()[-1]
        self.assertEqual((a[a.index("-t") + 1], a[a.index("-J") + 1], "--array=0-1" in a, a[-2:]), ("14:45:00", "ll5d139_stat_rest", True, ["45100", "2"]))
        self.good(self.job(0, "d0"))
        self.good(self.bash("fetch_stat139.sh", "products", pw.name), 0)       # part 1 of rest has no folder: the check at home finds what is missing
        self.good(self.job(1, "d1"))
        r = self.good(self.bash("fetch_stat139.sh", "logs", pw.name))
        for x in (b"stat/all-11/launch-run.json", b"stat/all-3/rows.jsonl", b"stat/rest-1/rows.jsonl", b"== FAILED-MEMBER stat/all-11/logs/" + crash.encode()):
            self.assertIn(x, r.stdout)
        self.assertNotIn(b"PK\x03\x04", r.stdout)
        r = self.good(self.bash("fetch_stat139.sh", "products", pw.name))
        home = self.w / "home"
        home.mkdir()
        subprocess.run(["tar", "-xf", "-", "-C", str(home)], input=r.stdout, check=True)
        code = json.loads(next((home / "stat/trial-0/stat-g18-1-4/ensemble-union").glob("*.json")).read_text())
        code = {k: code.get(k) for k in ("code_sha256", "ll5d139_code_sha256", "fixval_code_sha256")}
        done, failed = cs.verify(home, self.ps / MAIN, self.t, self.t_sha, self.s, self.s_sha, code)
        self.assertEqual(len(done), 8 + len(self.s["tasks"][11]) + len(self.s["tasks"][0]))     # the trial, parts 11 and 0, all good; the others have lines only
        self.assertRegex(done[crash]["root"].name, "^rest-[01]$")
        self.assertEqual(done["stat-g18-1-4"]["root"].name, "trial-0")
        self.assertEqual(len(failed), 10 * 65 - 3 + 1)                         # parts 1 to 10 hold no files here: 7 parts of 65 calls and 3 of 64
        self.assertIn(f"{776 - 65 - 64} calls have not passed", failed[-1])
        self.assertEqual(self.calls("scancel"), [["1003"]])                                  # only the one above


class Refusals(Stat):
    def refused(self, *args, why="", **env):
        self.good(self.bash("login_stat139.sh", *args, **env), 2, why)

    def test_before_a_folder_is_made(self):
        t = ("trial", self.M, self.t_sha)
        before = sorted(self.ps.iterdir())
        for args in ((), t[:2], (*t, "x"), ("trial", "x", self.t_sha), ("all", *t[1:]), ("all", *t[1:], "../x"), ("all", *t[1:], MAIN), ("rest", *t[1:], FOLDER), ("rest", *t[1:], FOLDER, "a;b"),
                     ("rest", *t[1:], FOLDER, "0"), ("rest", *t[1:], FOLDER, "13"), ("all", *t[1:], FOLDER, "2"), ("parts", *t[1:], FOLDER, "3"), ("main", *t[1:])):
            with self.subTest(args=args):
                self.refused(*args, why="usage")
        self.refused("all", *t[1:], FOLDER, why="STOP no ")
        for env, why in (({"T_SQ": "ll5d139_own_all\n"}, "is queued or running"), ({"T_SQ": "x\nmet_a\n"}, "is queued or running"), ({"T_SA": "1|cov2d_x|RUNNING|5|1\n"}, "cov2d job is unended"),
                         ({"T_SA": "1|ll5d139_stat_trial|TIMEOUT|714000|1\n"}, "would pass 200"), ({"T_SA": "1|ll5d139_own_trial|TIMEOUT||1\n"}, "would pass 200"),
                         ({"T_INO": "9.17", "T_INOP": "91.7%"}, "pscratch quota"), ({"T_TIB": "18.50", "T_TIBP": "92.5%"}, "pscratch quota"),
                         ({"SBATCH_QOS": "x"}, "Slurm input variable"), ({"ENS_DRY_RUN": "1"}, "ENS_DRY_RUN")):
            with self.subTest(env=env):
                self.refused(*t, why=why, **env)
        (self.ps / MAIN).rename(self.ps / "y")
        self.refused(*t, why="the main run's folder")
        (self.ps / "y").rename(self.ps / MAIN)
        self.assertEqual((sorted(self.ps.iterdir()), self.calls()), (before, []))

    def test_a_wrong_table_list_or_a_job_that_reads_back_wrong(self):
        self.refused("trial", self.M, "0" * 64, why="not the GO's")
        real, type(self).s_sha = self.s_sha, "0" * 64
        try:
            self.refused("trial", self.M, self.t_sha, why="the list is ")
        finally:
            type(self).s_sha = real
        self.assertEqual(self.calls(), [])
        for env, why, gone in (({"T_QOS": "debug"}, "is not in regular", ["1001"]), ({"T_NODES": "2"}, "is not one node", ["1002"]),
                               ({"T_LOST": "1"}, "sbatch ll5d139_stat_trial", ["-u", "josephrb", "-n", "ll5d139_stat_trial"])):
            with self.subTest(env=env):
                self.refused("trial", self.M, self.t_sha, why=why, **env)
                self.assertEqual(self.calls("scancel")[-1], gone)
        self.assertNotIn("release", [c[0] for c in self.calls("scontrol")])


class Programs(unittest.TestCase):
    def test_the_programs_own_tests(self):
        r = subprocess.run([sys.executable, "-B", tst.__file__], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-6000:])
        self.assertRegex(r.stderr, r"Ran 18 tests in [0-9.]+s\n\nOK\n$")                 # no skip


class Texts(unittest.TestCase):
    def test_what_comes_from_the_main_runs_scripts_is_unchanged(self):
        new, old = (PKG / "login_stat139.sh").read_text(), (MAINPKG / "login139.sh").read_text()
        for a, b in (("cancel() {\n", "# --- quota_ok:"), ("# --- quota_ok:", "# --- end of quota_ok\n")):
            self.assertEqual(new[new.index(a):new.index(b)], old[old.index(a):old.index(b)])
        self.assertIn(f"LIM=({19864223744 * 1024} 9200000 30000)", new)
        n = st.PARTS
        for mode in ("all", "rest"):                                           # a call that starts last has the time that the trial's limit allows it
            h, m, last = map(int, re.search(rf"^  {mode}\) +TL=(\d+):(\d+):00; LAST=(\d+);", new, re.M).groups())
            self.assertGreaterEqual(h * 3600 + m * 60 - 150 - st.ITEMS * tst.ds.SLOWEST, last)
            self.assertEqual(n * (h + m / 60), 177)
        h, m = map(int, re.search(r"^  trial\) TL=(\d+):(\d+):00;", new, re.M).groups())
        self.assertGreaterEqual(h * 3600 + m * 60 - 300, st.TRIAL_ITEMS * tst.ds.SLOWEST)      # the trial reaches its own limit; 300 s for the start and the hashing
        for f in ("login_stat139.sh", "fetch_stat139.sh"):
            self.assertRegex((PKG / f).read_text(), rf"LASTPART={n - 1}\b")
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_launch_stat139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_launcher(self):
        new, old = (PKG / "connect_stat139.sh").read_text().splitlines(), (MAINPKG / "connect139.sh").read_text().splitlines()
        new, old = new[new.index("set -u"):], old[old.index("set -u"):]
        gone = [x[2:] for x in difflib.ndiff(old, new) if x.startswith("- ")]
        self.assertEqual(sorted(re.sub(r"=.*", "", x) for x in gone if re.match("[A-Z_]+=", x)), ["OUTROOT", "SF", "SF_SHA", "SL", "SL_SHA"])
        self.assertEqual([x.strip() for x in gone if not re.match("[A-Z_]+=", x)], ['< "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"'])


class Unpack(unittest.TestCase):
    def test_only_stat_and_only_once(self):
        spec = importlib.util.spec_from_file_location("unpack_stat139", PKG / "unpack_stat139.py")
        u = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(u)
        d = Path(tempfile.mkdtemp(prefix="unpack-stat139-")).resolve()
        self.addCleanup(shutil.rmtree, d)
        out = d / "stat-run"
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
            for bad in (("main/a",), ("stat/a", "own/b"), ("stat/../a",), ("stat/a", "stat/a")):
                with self.assertRaises(u.Refused):
                    u.unpack(*tar(*bad))
            a = tar("stat/trial-0/a", "stat/all-0/b")
            with self.assertRaises(u.Refused):
                u.unpack(a[0], "0" * 64, a[2])
            self.assertEqual(os.listdir(out), [])
            u.unpack(*a)
            self.assertEqual((out / "stat/all-0/b").read_bytes(), b"abc")
            with self.assertRaises(u.Refused):
                u.unpack(*a)


class Launcher(ts.Launcher):
    """The main run's tests of the gates, on this launcher."""

    def setUp(self):
        super().setUp()
        for f in ("login_stat139.sh", "fetch_stat139.sh"):
            shutil.copy(PKG / f, self.pkg)
        blk = lambda s: s[s.index("# --- environment-bound constants"):s.index("# --- end of the block")]  # noqa: E731
        src, made = (PKG / "connect_stat139.sh").read_text(), (self.pkg / "connect139.sh").read_text()
        (self.pkg / "connect_stat139.sh").write_text(src.replace(blk(src), blk(made) + f"PRODUCTS={self.d}/products\n"))
        (self.d / "products").mkdir(mode=0o700)
        self.sha = ec.sha256_file(self.pkg / "connect_stat139.sh")

    def go(self, *args, launcher="connect_stat139.sh", **env):
        return super().go(*args, launcher=launcher, **env)

    def test_the_tar_goes_to_the_closed_folder_only(self):
        a = (self.sha, ts.TOKEN, "fetch", "products", FOLDER)
        r = self.go(*a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (shut,), (out,) = (list((self.d / x).glob("fetch-*")) for x in ("products", "out"))
        self.assertEqual(([p.name for p in shut.iterdir()], shut.stat().st_mode & 0o777), (["s.out"], 0o700))
        self.assertTrue((out / "s.err").exists() and not (out / "s.out").exists())
        (self.d / "products").chmod(0o750)
        for args in (a, (*a, "--check-only")):
            r = self.go(*args)
            self.assertEqual((r.returncode, "not " in r.stdout and " 700" in r.stdout), (3, True), r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, ts.TOKEN, "fetch", "logs", a[-1], "--check-only").returncode, 0)          # the logs don't need it
        self.assertEqual(len((self.d / "ssh.log").read_text().splitlines()), 1)

    def test_one_call_sends_the_snapshot_of_its_script(self):
        for args, script, out in ((("login", "rest", "1" * 40, "2" * 64, FOLDER, "2"), "login_stat139.sh", "login"), (("fetch", "logs", FOLDER), "fetch_stat139.sh", "fetch")):
            self.assertEqual(self.go(self.sha, ts.TOKEN, *args, "--check-only").returncode, 0)
            r = self.go(self.sha, ts.TOKEN, *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / script).read_bytes())
            self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith("bash -s " + " ".join(args[1:])))
            self.assertEqual(len(list((self.d / "out").glob(out + "-*"))), 1)
        self.assertEqual(len((self.d / "ssh.log").read_text().splitlines()), 2)
        (self.pkg / "login_stat139.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, ts.TOKEN, "login", "trial", "1" * 40, "2" * 64).returncode, 3)


for _n in [n for n in dir(ts.Launcher) if n.startswith("test_")]:
    setattr(Launcher, _n, None)


if __name__ == "__main__":
    unittest.main()
