"""The launch scripts of LL5D-139's repeated blocks against stand-ins for Slurm, ssh and the unfoldings. Chain runs the whole way once: the login's trial with its real
sparse checkouts and its real table, the job script with the real driver, the login's other step, its four parts, the fetch, and the check at home. An
unfolding is a stand-in that writes a run's files. Nothing connects anywhere. Programs runs nd-unfolding/tests/test_own139.py, which no automatic check runs by itself.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227/tests/test_scripts_own139.py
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
import test_own139 as to  # noqa: E402
from test_scripts139 import P, PRODUCER, REPO, git, tl  # noqa: E402

co, ec = to.co, tl.ec
MAIN = "ll5d139-main-20261226T094923Z"
MAP = "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/missmap-20261227T011354Z/miss_map.npz"
SRUN = f"""while [ "$1" != -B ]; do shift; done; shift
exec {sys.executable} -B {to.__file__} --stand-in-own "$@" """


class Own(ts.Login):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rel = PKG.relative_to(REPO)
        git(cls.src, "sparse-checkout", "add", f"/{rel}/")
        shutil.copytree(PKG, cls.src / rel, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        git(cls.src, "add", "--sparse", ".")
        git(cls.src, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", "made up, 2")  # empty once the package itself is committed
        cls.M = git(cls.src, "rev-parse", "HEAD")
        cls.own = json.loads((PKG / "own139.json").read_text())
        cls.own_sha = ec.sha256_file(PKG / "own139.json")
        cls.blocks = {m["name"]: m for m in cls.t["members"] if m["role"] == "block"}
        cls.main = cls.d / MAIN                                                # the main run's blocks, each at its record's sums
        cls.map = cls.d / "miss_map.npz"
        cls.map.write_bytes(b"map")
        (cls.main / "first").mkdir(parents=True)
        (cls.main / "first/launch-run.json").write_text("{}")
        members = {m["name"]: m for m in cls.t["members"]}
        for k, names in enumerate(cls.t["tasks"]):
            root, rows = cls.main / "main" / f"task-{k}", {}
            root.mkdir(parents=True)
            for n in names:
                if n in cls.blocks:
                    tl.fake_member(root / n, members[n], cls.t, f"n{k}", f"1{k}")
                    rows[n] = {"product_sha256": ec.sha256_file(root / n / f"{n}.npz"), "union_sha256": ec.sha256_file(root / n / "ensemble-union" / f"{n}.union.npz")}
            (root / "launch-run.json").write_text(json.dumps({"schema": "ll5d139-run/1", "pass": "main", "index": k, "table_sha256": cls.t_sha, "verdict": "PASS",
                                                              "node": f"n{k}", "slurm_job": f"1{k}", "members": rows}))

    def setUp(self):
        super().setUp()
        shutil.copytree(self.main, self.ps / MAIN, copy_function=os.link)
        # the Slurm stand-in, with the lines that this package reads back too
        s = (self.w / "bin/scontrol").read_text()
        self.assertEqual(s.count('"ExcNodeList=" + named,'), 1)
        s = s.replace('"ExcNodeList=" + named,', '"ExcNodeList=" + named, "NumNodes=" + os.environ.get("T_NODES", "1-1"), "ArrayTaskId=" + opt("--array"),')
        for n in ("sbatch", "scontrol", "scancel"):
            (self.w / "bin" / n).write_text(s)
        ts.fake(self.w, "srun", SRUN)

    def bash(self, name, *args, **env):
        src = (PKG / name).read_text().replace(MAP, str(self.map))
        for a, b in ((f"P={P}\n", f"P={self.ps}\n"), (f"P={P};", f"P={self.ps};"), ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={sys.executable}"),
                     ("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PY={sys.prefix}/bin/python3")):
            src = src.replace(a, b)
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *args], input=src.encode(), capture_output=True, timeout=250,
                              env={**clean, "PATH": f"{self.w}/bin:{os.environ['PATH']}", "T_DIR": str(self.w), **env})

    def said(self, r):
        return (r.stdout + r.stderr).decode(errors="replace")[-3000:]

    def good(self, r, rc=0):
        self.assertEqual(r.returncode, rc, self.said(r))
        return r

    def job(self, part=None, node="c1", **env):
        """Run the last submitted job script with its own arguments, as Slurm would."""
        a = self.calls()[-1]
        i = next(i for i, x in enumerate(a) if re.search(r"/job_own139-[^/]*\.sh$", x))
        self.assertTrue((Path(a[i]).stat().st_mode & 0o777) == 0o500)
        env = {"SLURMD_NODENAME": node, "SLURM_JOB_ID": f"77{part or 0}", "L139_TABLE": a[i + 4].rpartition(":")[0], **env}
        if part is not None:
            env["SLURM_ARRAY_TASK_ID"] = str(part)
        return self.bash("job_own139.sh", *a[i + 1:], **env)


for _n in [n for n in dir(ts.Login) if n.startswith("test_")]:
    setattr(Own, _n, None)                                                     # the main run's own tests run in their own file


class Chain(Own):
    def test_the_whole_way(self):
        r = self.good(self.bash("login_own139.sh", "trial", self.M, self.t_sha))
        pw = Path(re.search(r"^SUBMITTED mode=trial jobs=1001 PW=(\S+)$", r.stdout.decode(), re.M).group(1))
        (a,) = self.calls()
        for k, v in (("-A", "m5425"), ("-C", "cpu"), ("-N", "1"), ("-q", "regular"), ("-t", "00:45:00"), ("-J", "ll5d139_own_trial")):
            self.assertEqual(a[a.index(k) + 1], v)
        self.assertTrue({"--hold", "--exclusive", "--no-requeue", "--licenses=scratch,cfs"} <= set(a))
        self.assertEqual(self.calls("scontrol")[-1], ["release", "1001"])
        self.assertIn(b"\njob 1001 ll5d139_own_trial regular 00:45:00 array=- last-start=60", r.stdout)                     # cov2d's guard can't read an empty array=
        self.assertIn("is not good", self.said(self.good(self.bash("login_own139.sh", "all", self.M, self.t_sha, pw.name), 2)))       # no trial yet
        self.good(self.job())
        self.assertIn("already ran a trial", self.said(self.good(self.bash("login_own139.sh", "trial", self.M, self.t_sha), 2)))
        f = pw / "own/trial-0/launch-run.json"
        raw = f.read_text()
        rec = json.loads(raw)
        for x in rec["members"].values():
            x["seconds"] = 1101.0
        f.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
        self.assertIn("ask the director", self.said(self.good(self.bash("login_own139.sh", "all", self.M, self.t_sha, pw.name), 2)))
        f.write_text(raw)
        n = len(self.calls())
        used = {"T_SA": "1|ll5d139_own_trial|COMPLETED|3700|1\n"}
        self.assertIn("would pass 18.5", self.said(self.good(self.bash("login_own139.sh", "all", self.M, self.t_sha, pw.name, **used), 2)))
        self.assertEqual(len(self.calls()), n)
        used = {"T_SA": "1|ll5d139_own_trial|COMPLETED|1500|1\n2|other|RUNNING|90000|9\n"}
        self.good(self.bash("login_own139.sh", "all", self.M, self.t_sha, pw.name, **used))
        a = self.calls()[-1]
        self.assertEqual((a[a.index("-t") + 1], a[a.index("-J") + 1], "--array=0-3" in a), ("04:30:00", "ll5d139_own_all", True))
        self.assertIn("14500", a)                                                  # the last start: 1,570 s for the slowest run and 130 s before the first one
        crash = co.share(self.t, self.own, "all", 2)[5]
        self.assertIn("a job cov2d* is queued", self.said(self.good(self.job(0, T_SQ="cov2d_x\n"), 2)))
        self.assertFalse((pw / "own/all-0").exists())
        for k in range(4):
            self.good(self.job(k, f"c{k}", L139_DO=f"rc@{crash}"), int(k == 2))
        self.good(self.bash("fetch_own139.sh", "products", pw.name), 3)        # one run crashed at its end and hasn't run again
        self.good(self.bash("login_own139.sh", "again", self.M, self.t_sha, pw.name, crash, **used))
        self.good(self.job(None, "c9"))
        self.assertIn("were repeated here before", self.said(self.good(self.bash("login_own139.sh", "again", self.M, self.t_sha, pw.name, crash, **used), 2)))
        r = self.good(self.bash("fetch_own139.sh", "logs", pw.name))
        self.assertIn(b"own/all-3/launch-run.json", r.stdout)
        self.assertNotIn(b"PK\x03\x04", r.stdout)
        r = self.good(self.bash("fetch_own139.sh", "products", pw.name))
        home = self.w / "home"
        home.mkdir()
        subprocess.run(["tar", "-xf", "-", "-C", str(home)], input=r.stdout, check=True)
        code = next(iter(co.verify(home, self.ps / MAIN, self.t, self.t_sha, self.own, self.own_sha, tl.CODE)[0].values()))["code"]
        done, failed = co.verify(home, self.ps / MAIN, self.t, self.t_sha, self.own, self.own_sha, code)
        self.assertEqual((failed, len(done), done[crash]["root"].name), ([], 350, "again-0"))
        self.assertEqual(self.calls("scancel"), [])


class Refusals(Own):
    def refused(self, *args, why="", **env):
        r = self.good(self.bash("login_own139.sh", *args, **env), 2)
        self.assertIn(why, self.said(r))

    def test_before_a_folder_is_made(self):
        t = ("trial", self.M, self.t_sha)
        before = sorted(self.ps.iterdir())
        for args in ((), t[:2], (*t, "x"), ("trial", "x", self.t_sha), ("all", *t[1:]), ("all", *t[1:], "../x"), ("all", *t[1:], MAIN), ("again", *t[1:], "ll5d139-own-20270101T000000Z"),
                     ("again", *t[1:], "ll5d139-own-20270101T000000Z", "a;b"), ("main", *t[1:])):
            with self.subTest(args=args):
                self.refused(*args, why="usage")
        self.refused("all", *t[1:], "ll5d139-own-20270101T000000Z", why="STOP no ")
        for env, why in (({"T_SQ": "ll5d139_main\n"}, "is queued or running"), ({"T_SQ": "x\nmet_a\n"}, "is queued or running"), ({"T_SA": "1|cov2d_x|RUNNING|5|1\n"}, "cov2d job is unended"),
                         ({"T_SA": "1|ll5d139_own_trial|TIMEOUT|65000|1\n"}, "would pass 18.5"), ({"T_SA": "1|ll5d139_own_trial|TIMEOUT||1\n"}, "would pass 18.5"),
                         ({"T_INO": "9.17", "T_INOP": "91.7%"}, "pscratch quota"), ({"T_TIB": "18.40", "T_TIBP": "92.0%"}, "pscratch quota"),
                         ({"SBATCH_QOS": "x"}, "Slurm input variable"), ({"ENS_DRY_RUN": "1"}, "ENS_DRY_RUN")):
            with self.subTest(env=env):
                self.refused(*t, why=why, **env)
        self.map.rename(self.d / "away")
        self.refused(*t, why="no map")
        (self.d / "away").rename(self.map)
        (self.ps / MAIN).rename(self.ps / "y")
        self.refused(*t, why="the main run's folder")
        (self.ps / "y").rename(self.ps / MAIN)
        self.assertEqual((sorted(self.ps.iterdir()), self.calls()), (before, []))

    def test_a_wrong_table_or_a_job_that_reads_back_wrong(self):
        self.refused("trial", self.M, "0" * 64, why="not the GO's")
        self.assertEqual(self.calls(), [])
        for env, why, gone in (({"T_QOS": "debug"}, "is not in regular", ["1001"]), ({"T_NODES": "2"}, "is not one node", ["1002"]),
                               ({"T_LOST": "1"}, "sbatch ll5d139_own_trial", ["-u", "josephrb", "-n", "ll5d139_own_trial"])):
            with self.subTest(env=env):
                self.refused("trial", self.M, self.t_sha, why=why, **env)
                self.assertEqual(self.calls("scancel")[-1], gone)
        self.assertNotIn("release", [c[0] for c in self.calls("scontrol")])


class Programs(unittest.TestCase):
    def test_the_programs_own_tests(self):
        r = subprocess.run([sys.executable, "-B", to.__file__], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-6000:])
        self.assertRegex(r.stderr, r"Ran 18 tests in [0-9.]+s\n\nOK\n$")                 # no skip


class Texts(unittest.TestCase):
    def test_what_comes_from_the_main_runs_scripts_is_unchanged(self):
        new, old = (PKG / "login_own139.sh").read_text(), (MAINPKG / "login139.sh").read_text()
        for a, b in (("# --- quota_ok:", "# --- end of quota_ok\n"), ("cancel() {\n", "# --- quota_ok:"), ("LIM=(", "   # pscratch")):
            self.assertEqual(new[new.index(a):new.index(b)], old[old.index(a):old.index(b)])
        self.assertIn(f"OWN_SHA={ec.sha256_file(PKG / 'own139.json')} ", new)
        self.assertIn(f"MAP={json.loads((PKG / 'own139.json').read_text())['map']['path']}\n", new)
        for f in ("mk_launch_own139.py", "mk_own139.py"):
            r = subprocess.run([sys.executable, "-B", str(PKG / f), "--check"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_launcher(self):
        new, old = (PKG / "connect_own139.sh").read_text().splitlines(), (MAINPKG / "connect139.sh").read_text().splitlines()
        new, old = new[new.index("set -u"):], old[old.index("set -u"):]
        gone = [x[2:] for x in difflib.ndiff(old, new) if x.startswith("- ")]
        self.assertEqual(sorted(re.sub(r"=.*", "", x) for x in gone if re.match("[A-Z_]+=", x)), ["OUTROOT", "SF", "SF_SHA", "SL", "SL_SHA"])
        self.assertEqual([x.strip() for x in gone if not re.match("[A-Z_]+=", x)], ['< "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"'])


class Unpack(unittest.TestCase):
    def test_only_own_and_only_once(self):
        spec = importlib.util.spec_from_file_location("unpack_own139", PKG / "unpack_own139.py")
        u = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(u)
        d = Path(tempfile.mkdtemp(prefix="unpack-own139-")).resolve()
        self.addCleanup(shutil.rmtree, d)
        out = d / "own-run"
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
            for bad in (("main/a",), ("own/a", "main/b"), ("own/../a",), ("own/a", "own/a")):
                with self.assertRaises(u.Refused):
                    u.unpack(*tar(*bad))
            a = tar("own/trial-0/a", "own/all-0/b")
            with self.assertRaises(u.Refused):
                u.unpack(a[0], "0" * 64, a[2])
            self.assertEqual(os.listdir(out), [])
            u.unpack(*a)
            self.assertEqual((out / "own/all-0/b").read_bytes(), b"abc")
            with self.assertRaises(u.Refused):
                u.unpack(*a)


class Launcher(ts.Launcher):
    """The main run's tests of the gates, on this launcher."""

    def setUp(self):
        super().setUp()
        for f in ("login_own139.sh", "fetch_own139.sh"):
            shutil.copy(PKG / f, self.pkg)
        blk = lambda s: s[s.index("# --- environment-bound constants"):s.index("# --- end of the block")]  # noqa: E731
        src, made = (PKG / "connect_own139.sh").read_text(), (self.pkg / "connect139.sh").read_text()
        (self.pkg / "connect_own139.sh").write_text(src.replace(blk(src), blk(made) + f"PRODUCTS={self.d}/products\n"))
        (self.d / "products").mkdir(mode=0o700)
        self.sha = ec.sha256_file(self.pkg / "connect_own139.sh")

    def go(self, *args, launcher="connect_own139.sh", **env):
        return super().go(*args, launcher=launcher, **env)

    def test_the_tar_goes_to_the_closed_folder_only(self):
        a = (self.sha, ts.TOKEN, "fetch", "products", "ll5d139-own-20270101T000000Z")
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
        (self.d / "products").rmdir() if not shut.exists() else shutil.rmtree(self.d / "products")
        self.assertEqual(self.go(*a).returncode, 3)
        self.assertEqual(len((self.d / "ssh.log").read_text().splitlines()), 1)

    def test_one_call_sends_the_snapshot_of_its_script(self):
        for args, script, out in ((("login", "trial", "1" * 40, "2" * 64), "login_own139.sh", "login"), (("fetch", "logs", "ll5d139-own-20270101T000000Z"), "fetch_own139.sh", "fetch")):
            self.assertEqual(self.go(self.sha, ts.TOKEN, *args, "--check-only").returncode, 0)
            r = self.go(self.sha, ts.TOKEN, *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / script).read_bytes())
            self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith("bash -s " + " ".join(args[1:])))
            self.assertEqual(len(list((self.d / "out").glob(out + "-*"))), 1)
        self.assertEqual(len((self.d / "ssh.log").read_text().splitlines()), 2)
        (self.pkg / "login_own139.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, ts.TOKEN, "login", "trial", "1" * 40, "2" * 64).returncode, 3)


for _n in [n for n in dir(ts.Launcher) if n.startswith("test_")]:
    setattr(Launcher, _n, None)


if __name__ == "__main__":
    unittest.main()
