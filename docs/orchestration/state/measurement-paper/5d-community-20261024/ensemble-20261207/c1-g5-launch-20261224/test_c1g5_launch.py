#!/usr/bin/env python3
"""Tests for C1's G5 launch package: the kit's shared launcher tests, and every step from the deploy to the report.

The login, job and fetch scripts run as they are, except their block of paths. Slurm, ssh, conda and the six programs'
fits are stand-ins: each stand-in program writes the files that the real one would and records its command line. With
numpy, the real programs' own parsers then check those command lines.
Run: python3 -B test_c1g5_launch.py
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "docs/orchestration/launch-kit").is_dir())
sys.path.insert(0, str(ROOT / "docs/orchestration/launch-kit"))
import kit_test_support as kts  # noqa: E402
import launch_kit  # noqa: E402

REL = HERE.relative_to(ROOT).as_posix()
SharedLauncherTests = kts.make_shared_launcher_tests(HERE / "package.txt", repo_root=ROOT)
ROLES = ("data_base", "data_jit1", "data_jit2", "probe_base", "probe_seed43", "probe_perm1", "probe_perm2")
SECRET = "UNFOLDED-VALUE"

#: one body for the three programs; it writes what the real one writes, and SECRET wherever a real value could stand
PROGRAM = '''import json, os, sys, time
from pathlib import Path
a = sys.argv[1:]
name = Path(__file__).name
test = Path(@TEST@)
with open(test / "argv.jsonl", "a") as fh:
    fh.write(json.dumps([name, a]) + "\\n")
print("@SECRET@ on stdout"); print("@SECRET@ on stderr", file=sys.stderr)
def opt(k):
    return a[a.index(k) + 1]
def put(p, text):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.open("x").write(text)
what = opt("--role") if "--role" in a else a[0] if name != "g5_readout.py" else "read"
fail = test / "fail"
if fail.is_file() and fail.read_text() == what:
    sys.exit(5)
if what in ("prep", "prep-probe"):
    d = Path(opt("--edges-out"))
    put(d / "INDEX.json", "@SECRET@ index of " + what)
    put(d / ("c1-data-edges.json" if what == "prep" else "c1-probe-edges.json"), "@SECRET@ receipt")
elif what == "dstrad":
    put(opt("--out"), json.dumps({"schema": "c1-dstrad/1", "counts": "the-count"}))
elif what == "read":
    verdict = (test / "verdict").read_text() if (test / "verdict").is_file() else "PASS"
    put(opt("--out"), json.dumps({"verdict": verdict}))
    sys.exit({"PASS": 0, "FAIL": 1, "REFUSED": 3}.get(verdict, 2))
else:
    d = Path(opt("--out")); d.mkdir()
    tail = {"data_base": "_b-_j-", "data_jit1": "_b-_j1", "data_jit2": "_b-_j2"}.get(what, "")
    put(d / (what + tail + ".npz"), "@SECRET@ " + what)
    with open(test / "running", "a") as fh:
        fh.write("+")
    time.sleep(0.3)
    with open(test / "running", "a") as fh:
        fh.write("-")
'''


class Stage:
    """The stand-in cluster, with the package committed there."""

    def __init__(self):
        self.h = h = kts.StandInHarness("c1g5-")
        self.test = h.d / "record"
        self.test.mkdir()
        self.pkg, _, self.spec = kts.build_temp_package_repo(h, HERE / "package.txt", REL, ROOT)
        p = self.pkg / "package.txt"   # later states of the package start from its first one too
        p.write_text(re.sub(r"^bound: \S+ \S+/(c1-config-v2\.json|products\.sha256)\n", "", p.read_text(), flags=re.M))
        for name in ("c1_g5_row.py", "fs4_c1_data.py", "g5_readout.py"):
            body = PROGRAM.replace("@TEST@", repr(str(self.test))).replace("@SECRET@", SECRET)
            (h.src / "nd-unfolding" / name).write_text(body)
        env = h.d / "env"
        (env / "bin").mkdir(parents=True)
        self.sigma, self.inputs = h.d / "sigma", h.d / "inputs"
        job = self.pkg / "job.sh"
        text = job.read_text()
        b0, b1 = text.index("# --- environment-bound constants"), text.index("# --- end of the block")
        values = dict(ENVP=env, CONDA=h.d / "jbin/conda", NPZ=self.inputs / "npz", BKG=self.inputs / "bkg",
                      SIGMA=self.sigma, DATA_BOOT=h.d / "data-boot", TIME_BIN=h.d / "jbin/gtime")
        block = "".join(f"{k}={v}\n" for k, v in values.items()) + f"export HOME={h.d / 'remote_home'}\n"
        assert set(re.findall(r"^(?:export )?([A-Z_]+)=", text[b0:b1], re.M)) == {*values, "HOME"}
        job.write_text(text[:b0] + block + text[b1:])
        py = sys.executable
        h.stub("jbin/conda", f"echo 'conda() {{ export PATH={h.d}/jbin:$PATH; }}'")
        h.stub("jbin/python3", f'if [ "$3" = "import sys; print(sys.prefix)" ]; then echo {env}; else exec {py} "$@"; fi')
        for folder in ("bin", "jbin"):   # a job starts with bin, and has jbin first once conda is active
            h.stub(f"{folder}/nproc", 'cat "$D/record/nproc"')
            h.stub(f"{folder}/hostname", "echo stand-in")
        h.stub("jbin/srun", 'echo "$*" >> "$D/record/srun"\nwhile case "$1" in -*) true ;; *) false ;; esac; do '
                            'case "$1" in -c) shift ;; esac; shift; done\nexec "$@"')
        h.stub("jbin/gtime", 'o=$3; shift 3; "$@"; rc=$?; echo "Maximum resident set size (kbytes): 1" > "$o"; exit $rc')
        h.stub("jbin/iris", 'cat "$D/record/iris"')
        h.stub("jbin/lfs", 'cat "$D/record/quota"')
        sacct = (h.d / "jbin/sacct").read_text()
        h.stub("jbin/sacct", 'case " $* " in *" -j "*) ;; *" -S 2026-12-24 "*) cat "$D/record/used"; exit ;; '
               '*) cat "$D/record/sacct-list"; exit ;; esac\n'
               + sacct.split("\n", 1)[1])
        control = (h.d / "jbin/scontrol").read_text()
        h.stub("jbin/scontrol.kit", control.split("\n", 1)[1])
        h.stub("jbin/scontrol", '"$D/jbin/scontrol.kit" "$@" && cat "$D/record/account"')
        for name, body in {"nproc": "128\n", "iris": "m3246_g x x 10.0 100.0\n", "quota": "/pscratch 100 90000000 0\n",
                           "sacct-list": "", "used": "", "account": "Account=m3246_g\n"}.items():
            (self.test / name).write_text(body)
        for folder in ("dev/sigma", "assess/data/boot"):
            d = h.remote_base / "s5e-20260925/runs/cand" / folder
            d.mkdir(parents=True)
            for i in range(1, 101):
                (d / f"boot_b{i}.npz").touch()
        self.n = 0
        self.commit(rows_per_node="1", memory="220G", slurm_time_limit="01:30:00")

    def commit(self, **settings: str) -> None:
        """The package's text file with new settings, written and committed; the scripts installed at the new commit."""
        for name in ("package.txt", "login.sh", "fetch.sh"):
            p = self.pkg / name
            text = p.read_text()
            for k, v in settings.items():
                text = re.sub(rf"^{k}: .*$", f"{k}: {v}", text, flags=re.M)
                full = f"/pscratch/sd/j/josephrb/{v}" if name == "login.sh" and k.endswith("_folder") else v
                text = re.sub(rf"^{k.upper()}=.*$", f"{k.upper()}={full}", text, flags=re.M)
            p.write_text(text)
        launch_kit.generate_or_check(self.pkg / "package.txt")
        kts.git(self.h.src, "add", "-A")
        kts.git(self.h.src, "commit", "-q", "--allow-empty", "-m", "next state")
        self.m = kts.git(self.h.src, "rev-parse", "HEAD").stdout.strip()
        self.spec = launch_kit.parse_package(self.pkg / "package.txt", repo_root=self.h.src)
        self.h.install_package_copy(self.pkg, self.spec)
        self.h.set_ssh_mode("exec")
        self.work = self.h.remote_base / self.spec.scalars["work_folder"]

    def bind(self, name: str, text: str, kind: str) -> None:
        (self.pkg / name).write_text(text)
        p = self.pkg / "package.txt"
        p.write_text(p.read_text().replace("\nbound: ", f"\nbound: {kind} {REL}/{name}\nbound: ", 1))

    def measured(self) -> None:
        p = self.pkg / "package.txt"
        p.write_text(re.sub(r"measure=this-job", "mem=87G time=1900s where=c1g5-base", p.read_text()))

    def step(self, name: str, arg: str | None = None) -> tuple[int, str, Path]:
        """One call of the launcher: (exit code, the remote step's output, the record folder)."""
        mode = next(m for m in self.spec.modes if m.name == name)
        self.n += 1
        token = f"{mode.family}20261224T12{self.n // 60:02d}{self.n % 60:02d}Z"
        self.h.write_window_blocks(self.h.make_window_block(token, families=mode.job))
        old = set(self.h.out.glob("*"))
        rc, text = self.h.run_launcher(token, name, arg or self.m)
        new = [p for p in self.h.out.glob("*") if p not in old]
        out = new[0] if new else None
        if out and (out / "s.out.txt").is_file():
            text += (out / "s.out.txt").read_text()
        return rc, text, out

    def job(self, name: str) -> dict:
        """Submit a step; the job's own record in the stand-in Slurm."""
        rc, text, _ = self.step(name)
        assert rc == 0 and f"SUBMIT-OK mode={name}" in text, text
        jid = re.search(r"SUBMITTED JobId=(\d+)", text)[1]
        return json.loads(next(self.h.d.rglob(f"jobs/{jid}.json")).read_text())

    def log(self, job: dict) -> str:
        return (self.h.remote_base / self.spec.scalars["stage_folder"] / f"slurm-{job['JobId']}.out").read_text()

    def calls(self) -> list:
        return [json.loads(x) for x in (self.test / "argv.jsonl").read_text().splitlines()]

    def to_edges(self) -> dict:
        assert self.step("deploy")[0] == 0
        return self.job("edges")

    def config2(self) -> None:
        for f in ("mk_config2.py", "c1-config-v2.json"):
            (self.pkg / f).unlink(missing_ok=True)
        shutil.copy2(HERE / "mk_config2.py", self.pkg)
        r = subprocess.run([sys.executable, "-B", str(self.pkg / "mk_config2.py"), str(self.work / "out/edges/edges.sha256")],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        self.bind("c1-config-v2.json", (self.pkg / "c1-config-v2.json").read_text(), "settings")
        self.commit(deploy_folder="c1g5-20261224-deploy-2", stage_folder="c1g5-20261224-stage-2")
        assert self.step("deploy")[0] == 0

    def rest(self, rows: str = "2") -> None:
        self.measured()
        self.commit(rows_per_node=rows, deploy_folder="c1g5-20261224-deploy-3", stage_folder="c1g5-20261224-stage-3")
        assert self.step("deploy")[0] == 0

    def products(self) -> str:
        return "".join((self.work / "out" / s / "products.sha256").read_text() for s in ("base", "rest"))

    def bind_products(self, text: str | None = None) -> None:
        self.bind("products.sha256", text or self.products(), "settings")
        self.commit(deploy_folder="c1g5-20261224-deploy-4", stage_folder="c1g5-20261224-stage-4")
        assert self.step("deploy")[0] == 0


class Steps(unittest.TestCase):
    def setUp(self):
        self.s = Stage()
        self.addCleanup(self.s.h.cleanup)

    def ended(self, job: dict, code: str = "0:0") -> None:
        self.assertEqual(job["ExitCode"], code, self.s.log(job))

    def stops(self, result: tuple, words: str) -> None:
        rc, text, _ = result
        self.assertNotEqual(rc, 0, text)
        self.assertIn(words, text)

    def test_from_the_deploy_to_the_report(self):
        s = self.s
        self.ended(s.to_edges())
        self.ended(s.job("count"))
        s.config2()
        self.ended(s.job("base"))
        s.rest()
        self.ended(s.job("rest"))
        listed = dict(reversed(x.split()) for x in s.products().splitlines())
        self.assertEqual(list(listed), list(ROLES))
        self.assertEqual(listed["data_jit2"], hashlib.sha256(f"{SECRET} data_jit2".encode()).hexdigest())
        s.bind_products()
        job = s.job("read")
        self.ended(job)

        rc, text, out = s.step("fetch", job["JobId"])
        self.assertEqual(rc, 0, text)
        self.assertIn("FETCH-PASS", text)
        home = [p for p in (out / "root").rglob("*") if p.is_file()]
        steps = out / "root" / s.spec.scalars["work_folder"] / "out"
        names = {p.relative_to(steps).as_posix() for p in home if p.is_relative_to(steps)}
        self.assertTrue({"read/g5-readout.json", "read/count.json", "count/count.sha256", "edges/edges.sha256",
                         "rest/products.sha256", "base/data_base.time", "rest/probe_perm2.rc"} <= names, names)
        self.assertFalse([p for p in home if SECRET in p.read_text(errors="replace")], "a value came home")
        self.assertFalse([n for n in names if n.endswith((".npz", ".log", ".log.txt", "INDEX.json"))])
        self.assertTrue(all(SECRET in p.read_text() for p in (s.work / "closed/logs").iterdir()))
        for p in ("closed", "closed/logs", "closed/rows/data_base"):
            self.assertEqual((s.work / p).stat().st_mode & 0o077, 0, p)

        roles = [a[a.index("--role") + 1] for n, a in s.calls() if "--role" in a]
        self.assertEqual(sorted(roles), sorted(ROLES))
        for a in (a for n, a in s.calls() if "--role" in a):
            source = "data" if a[a.index("--role") + 1].startswith("data_") else "probe800000"
            self.assertEqual(a[a.index("--edges") + 1], str(s.work / "closed/edges" / source))
        self.parsers_accept(s.calls())

    def parsers_accept(self, calls: list) -> None:
        try:
            import numpy  # noqa: F401
        except ImportError:
            return
        sys.path.insert(0, str(ROOT / "nd-unfolding"))
        import c1_g5_row
        import fs4_c1_data
        import g5_readout
        import unittest.mock as um
        config = json.loads(next(ROOT.glob("docs/**/step4/c1-g5/c1-config-v1.json")).read_text())
        config2 = json.loads((self.s.pkg / "c1-config-v2.json").read_text())
        spec = next(a[a.index("--config") + 1] for n, a in calls if n == "g5_readout.py")
        self.assertEqual(c1_g5_row.read_config2(f"{self.s.h.src}/{spec}")[0], config2)
        index = {k: hashlib.sha256(f"{SECRET} index of {v}".encode()).hexdigest()
                 for k, v in (("data", "prep"), ("probe800000", "prep-probe"))}
        self.assertEqual(config2, config | {"schema": "c1-config/2", "edges_index_sha256": index})
        for name, argv in calls:
            if name == "fs4_c1_data.py":
                cut = argv.index("--")
                fs4_c1_data.check_data_rule(fs4_c1_data.parse_runner_args(argv[cut + 1:]), config)
                read, digest = fs4_c1_data.read_config(str(ROOT / argv[argv.index("--config") + 1]))
                self.assertEqual(read, config)
            elif name == "c1_g5_row.py":
                got = []
                with um.patch.object(c1_g5_row, "run", lambda a, v: got.append(a) or 0), \
                        um.patch.object(c1_g5_row, "prep_probe", lambda a, v: got.append(a) or 0):
                    self.assertEqual(c1_g5_row.main(argv), 0)
                self.assertEqual(len(got), 1)
            else:
                got = []

                def check(args, report):
                    for key, prefix in g5_readout.PINS.items():
                        path, _, want = getattr(args, key).rpartition(":")
                        g5_readout.pinned_json(f"{self.s.h.src / path}:{want}", prefix, {})
                    self.assertTrue(args.config.startswith(f"{REL}/c1-config-v2.json:"))
                    self.assertEqual((args.s5e_sigma_dir, args.data_boot_dir), (self.s.sigma, self.s.h.d / "data-boot"))
                    got.append([getattr(args, r).name for r in g5_readout.DATA + g5_readout.PROBES])
                    return "PASS"
                with um.patch.object(g5_readout, "evaluate", check):
                    argv = argv[:-1] + [str(self.s.test / "report.json")]
                    self.assertEqual(g5_readout.main(argv), 0)
                self.assertEqual([n.split("_b-")[0].removesuffix(".npz") for n in got[0]], list(ROLES))

    def test_rows_at_once_and_their_memory(self):
        s = self.s
        s.to_edges()
        s.config2()
        s.job("base")
        s.rest("3")
        (s.test / "running").unlink()
        (s.test / "srun").unlink()
        self.ended(s.job("rest"))
        now = most = 0
        for c in (s.test / "running").read_text():
            now += 1 if c == "+" else -1
            most = max(most, now)
        self.assertLessEqual(most, 3)
        self.assertGreater(most, 1)
        steps = (s.test / "srun").read_text().splitlines()
        self.assertEqual(len(steps), 6)
        for x in steps:
            self.assertIn("-c 32 --mem=73G ", x)

    def test_more_threads_than_processors_stop(self):
        s = self.s
        assert s.step("deploy")[0] == 0
        (s.test / "nproc").write_text("16\n")
        job = s.job("edges")
        self.ended(job, "2:0")
        self.assertIn("more than the node's 16 processors", s.log(job))
        self.assertFalse((s.test / "argv.jsonl").exists())

    def test_the_order_of_the_steps(self):
        s = self.s
        self.stops(s.step("edges"), "no deploy")
        assert s.step("deploy")[0] == 0
        self.stops(s.step("deploy"), "exists")
        self.stops(s.step("count"), "edges first")
        self.stops(s.step("base"), "needs c1-config-v2.json among the bound files")
        self.stops(s.step("read"), "needs c1-config-v2.json among the bound files")
        self.ended(s.job("edges"))
        self.stops(s.step("edges"), "built once")
        s.config2()
        self.stops(s.step("rest"), "step base left no DONE")
        self.stops(s.step("read"), "needs products.sha256 among the bound files")
        self.ended(s.job("base"))
        self.stops(s.step("base"), "each step runs once")

    def test_a_failed_row_stops_the_step(self):
        s = self.s
        s.to_edges()
        s.config2()
        s.job("base")
        s.rest()
        (s.test / "fail").write_text("data_jit2")
        job = s.job("rest")
        self.ended(job, "4:0")
        self.assertIn("a row failed: data_jit2.rc=5", s.log(job))
        self.assertFalse((s.work / "out/rest/DONE").exists())
        self.assertFalse((s.work / "out/rest/products.sha256").exists())
        self.assertNotIn("probe_perm2", (s.test / "argv.jsonl").read_text())

    def test_no_row_starts_that_may_not_end_in_time(self):
        s = self.s
        s.to_edges()
        s.config2()
        s.job("base")
        s.rest()
        (s.work / "out/base/data_base.rc").write_text("0 4300\n")
        job = s.job("rest")
        self.ended(job, "4:0")
        self.assertIn("no time for data_jit1", s.log(job))

    def test_the_reading_takes_only_the_products_of_the_go(self):
        for change, words in ((lambda t: re.sub(r"^.{64}", "0" * 64, t, count=1), "the product data_base is not the GO's"),
                              (lambda t: "".join(t.splitlines(True)[:6]), "has 6 products, not 7")):
            with self.subTest(words):
                self.setUp()
                s = self.s
                s.to_edges()
                s.job("count")
                s.config2()
                s.job("base")
                s.rest()
                s.job("rest")
                s.bind_products(change(s.products()))
                job = s.job("read")
                self.ended(job, "4:0")
                self.assertIn(words, s.log(job))
                self.assertFalse((s.work / "out/read/g5-readout.json").exists())

    def test_every_verdict_ends_the_reading_and_a_missing_one_does_not(self):
        s = self.s
        s.to_edges()
        s.job("count")
        s.config2()
        s.job("base")
        s.rest()
        s.job("rest")
        s.bind_products()
        for verdict, code in (("FAIL", "0:0"), ("INVALID", "0:0"), ("REFUSED", "0:0"), ("PREMISE FAILED", "0:0"),
                              ("something else", "4:0")):
            with self.subTest(verdict):
                (s.test / "verdict").write_text(verdict)
                job = s.job("read")
                self.ended(job, code)
                self.assertNotIn(verdict, s.log(job))
                (s.work / "out/read").rename(s.work / f"out-read-{verdict.replace(' ', '-')}")

    def test_missing_bootstrap_files(self):
        s = self.s
        folder = s.h.remote_base / "s5e-20260925/runs/cand"
        (folder / "assess/data/boot/boot_b9.npz").unlink()
        rc, text, _ = s.step("deploy")
        self.assertEqual(rc, 0, text)
        self.assertIn("sigma 100 of 100, data 99 of 100", text)
        s.job("edges")
        s.job("count")
        s.config2()
        s.job("base")
        s.rest()
        s.job("rest")
        s.bind_products()
        (folder / "dev/sigma/boot_b100.npz").rename(folder / "dev/sigma/boot_b101.npz")
        self.stops(s.step("read"), "dev/sigma does not hold its 100 bootstrap files")
        (folder / "dev/sigma/boot_b101.npz").rename(folder / "dev/sigma/boot_b100.npz")
        self.ended(s.job("read"))   # V1 of the 16 cells is not gated: the reader names what is missing

    def test_the_login_step_refuses(self):
        s = self.s
        for name, text, mode, words in (
                ("sacct-list", "7|cov2d_x|RUNNING\n", "deploy", "a cov2d job is unended"),
                ("quota", "/pscratch 89999999* 90000000 0\n", "deploy", "KiB left"),
                ("iris", "m3246_g x x 98.0 100.0\n", "edges", "more than half"),
                ("account", "Account=m5425\n", "edges", "does not show: Account=m3246_g")):
            with self.subTest(name):
                if mode == "edges" and not (s.h.remote_base / s.spec.scalars["deploy_folder"]).exists():
                    assert s.step("deploy")[0] == 0
                s.h.hold_jobs()   # a submitted job waits, as in the queue; scancel changes nothing on one that has ended
                right = (s.test / name).read_text()
                (s.test / name).write_text(text)
                self.stops(s.step(mode), words)
                (s.test / name).write_text(right)
        states = [json.loads(p.read_text())["State"] for p in s.h.d.rglob("jobs/*.json")]
        self.assertEqual(states, ["CANCELLED"])


    def test_the_cap_of_all_jobs_together(self):
        s = self.s
        assert s.step("deploy")[0] == 0
        for used, words in (("c1g5_edges|3000|1\nc1g5_base|601|1\n", "over the cap of 9000"),
                            ("c1g5_edges|1801|2\n", "over the cap of 9000"),
                            ("c1g5_edges|Unknown|1\n", "could not read the package's own jobs")):
            with self.subTest(used):
                (s.test / "used").write_text(used)
                self.stops(s.step("edges"), words)
        self.assertFalse(list(s.h.d.rglob("jobs/*.json")))
        (s.test / "used").write_text("other|99999|1\nc1g5_edges|3000|1\nc1g5_base|600|1\n")
        self.assertIn("used 3600, this job at most 5400, cap 9000", s.step("edges")[1])


class Text(unittest.TestCase):
    def test_the_second_config_takes_only_the_four_sums(self):
        rows = [f"{'a' * 64}  {n}" for n in ("data/INDEX.json", "data/c1-data-edges.json", "probe800000/INDEX.json",
                                             "probe800000/c1-probe-edges.json")]
        with tempfile.TemporaryDirectory() as d:
            for bad in (rows[:3], rows[2:] + rows[:2], [rows[0][1:]] + rows[1:], rows + rows[:1]):
                f = Path(d) / "edges.sha256"
                f.write_text("\n".join(bad) + "\n")
                r = subprocess.run([sys.executable, "-B", str(HERE / "mk_config2.py"), str(f)], capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("does not hold the four sums", r.stderr)

    def test_a_seed_offset_stops_the_job(self):
        call = ["bash", str(HERE / "job.sh"), "base", "/nowhere", "bad", "/nowhere", "1", "220G", "01:30:00"]
        for env, words in (({}, "STOP bad M"), *(({"MNV_EST_SEED_OFFSET": v}, "G5 takes no seed offset") for v in ("1200", "0", ""))):
            r = subprocess.run(call, env={"PATH": "/usr/bin:/bin", **env}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn(words, r.stdout)

    def test_the_deploy_holds_every_bound_file(self):
        login = (HERE / "login.sh").read_text()
        cone = login.split("<<'CONE'\n")[1].split("\nCONE\n")[0].split("\n")
        self.assertEqual(cone, sorted(cone))
        for b in launch_kit.parse_package(HERE / "package.txt", repo_root=ROOT).bound:
            folder = b.path.rpartition("/")[0]   # a listed folder is held whole; its parents with their own files only
            self.assertTrue(any(f"{folder}/".startswith(f"{c}/") or c.startswith(f"{folder}/") for c in cone), b.path)

    def test_the_fetch_never_names_the_closed_folder(self):
        active = [x for x in (HERE / "fetch.sh").read_text().splitlines() if not x.lstrip().startswith("#")]
        self.assertNotIn("closed", "\n".join(active))
        self.assertNotIn("closed", " ".join(launch_kit.parse_package(HERE / "package.txt", repo_root=ROOT).fetch_allow))


if __name__ == "__main__":
    unittest.main()
