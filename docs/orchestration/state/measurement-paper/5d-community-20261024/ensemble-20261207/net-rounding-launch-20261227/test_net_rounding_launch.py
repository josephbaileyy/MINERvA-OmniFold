#!/usr/bin/env python3
"""Tests for the launch package of the rounding test for networks: the kit's shared launcher tests, and deploy, first job and fetch.

The login and fetch scripts run as they are, except their block of paths. Slurm and ssh are stand-ins, and so is the job script,
which has its own tests (nd-unfolding/net_rounding/test_sbatch_nr.py): here it writes down its arguments and leaves its folders.
Run: python3 -B test_net_rounding_launch.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "docs/orchestration/launch-kit").is_dir())
sys.path.insert(0, str(ROOT / "docs/orchestration/launch-kit"))
import kit_test_support as kts  # noqa: E402
import launch_kit  # noqa: E402

REL = HERE.relative_to(ROOT).as_posix()
SharedLauncherTests = kts.make_shared_launcher_tests(HERE / "package.txt", repo_root=ROOT)
JOB = '''#!/bin/bash
printf '%s\\n' "$@" > "{record}/argv"
cp "$4/fence.txt" "{record}/fence"
mkdir -p "$4/log-first-$SLURM_JOB_ID" "$4/log-first-1" "$4/runs"
echo '{{"passed": true}}' > "$4/log-first-$SLURM_JOB_ID/check.json"
echo 0 > "$4/log-first-$SLURM_JOB_ID/gpu0.rc"
echo other > "$4/log-first-1/check.json"
echo SECRET > "$4/runs/nr_net1.npz"
echo SECRET > "$4/fixed.npz"
'''


class Stage:
    """The stand-in cluster, with the package committed there."""

    def __init__(self):
        self.h = h = kts.StandInHarness("netround-")
        self.record = h.d / "record"
        self.record.mkdir()
        self.pkg, _, _ = kts.build_temp_package_repo(h, HERE / "package.txt", REL, ROOT)
        (h.src / "nd-unfolding/net_rounding/sbatch_nr.sh").write_text(JOB.format(record=self.record))
        login = self.pkg / "login.sh"
        text = login.read_text()
        self.inputs = [h.d / "events", h.d / "bkg"]
        for name, p in zip(("NPZ", "BKG"), self.inputs):
            p.write_text("x")
            text, n = re.subn(rf"^{name}=.*$", f"{name}={p}", text, flags=re.M)
            assert n == 1
        login.write_text(text)
        launch_kit.generate_or_check(self.pkg / "package.txt")
        h.stub("jbin/hostname", "echo stand-in")
        h.stub("jbin/iris", 'cat "$D/record/iris"')
        h.stub("jbin/lfs", 'cat "$D/record/quota"')
        sacct = (h.d / "jbin/sacct").read_text()
        h.stub("jbin/sacct", 'case " $* " in *" -j "*) ;; *" -S 2026-12-27 "*) cat "$D/record/used"; exit ;; '
               '*) cat "$D/record/sacct-list"; exit ;; esac\n' + sacct.split("\n", 1)[1])
        control = (h.d / "jbin/scontrol").read_text()
        h.stub("jbin/scontrol.kit", control.split("\n", 1)[1])
        h.stub("jbin/scontrol", '"$D/jbin/scontrol.kit" "$@" && cat "$D/record/account"')
        for name, body in {"iris": "m3246_g x x 10.0 100.0\n", "quota": "/pscratch 100 90000000 0\n", "sacct-list": "", "used": "",
                           "account": "Account=m3246_g\n"}.items():
            (self.record / name).write_text(body)
        kts.git(h.src, "add", "-A")
        kts.git(h.src, "commit", "-q", "-m", "state")
        self.m = kts.git(h.src, "rev-parse", "HEAD").stdout.strip()
        self.spec = launch_kit.parse_package(self.pkg / "package.txt", repo_root=h.src)
        h.install_package_copy(self.pkg, self.spec)
        h.set_ssh_mode("exec")
        self.work = h.remote_base / self.spec.scalars["work_folder"]
        self.n = 0

    def step(self, name: str, arg: str | None = None) -> tuple[int, str, Path | None]:
        mode = next(m for m in self.spec.modes if m.name == name)
        self.n += 1
        token = f"{mode.family}20261227T12{self.n // 60:02d}{self.n % 60:02d}Z"
        self.h.write_window_blocks(self.h.make_window_block(token, families=mode.job))
        while (self.h.out / time.strftime(f"{name}-%Y%m%dT%H%M%SZ", time.gmtime())).exists():
            time.sleep(0.05)  # the launcher names its record folder by the second
        old = set(self.h.out.glob("*"))
        rc, text = self.h.run_launcher(token, name, arg or self.m)
        new = [p for p in self.h.out.glob("*") if p not in old]
        out = new[0] if new else None
        if out and (out / "s.out.txt").is_file():
            text += (out / "s.out.txt").read_text()
        return rc, text, out

    def jobs(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in self.h.d.rglob("jobs/*.json")]


class Steps(unittest.TestCase):
    def setUp(self):
        self.s = Stage()
        self.addCleanup(self.s.h.cleanup)

    def stops(self, result: tuple, words: str) -> None:
        self.assertNotEqual(result[0], 0, result[1])
        self.assertIn(words, result[1])

    def test_from_the_deploy_to_the_fetch(self):
        s = self.s
        self.stops(s.step("first"), "no deploy")
        rc, text, _ = s.step("deploy")
        self.assertEqual(rc, 0, text)
        self.stops(s.step("deploy"), "exists")
        rc, text, _ = s.step("first")
        self.assertEqual(rc, 0, text)
        self.assertIn(f"SUBMIT-OK mode=first M={s.m}", text)
        self.assertIn("used 0, this job at most 1800, cap 21600", text)
        deploy = s.h.remote_base / s.spec.scalars["deploy_folder"]
        self.assertEqual((s.record / "argv").read_text().splitlines(), ["first", str(deploy), s.m, str(s.work), *map(str, s.inputs)])
        self.assertEqual((s.record / "fence").read_text(), "cov2d\n")
        self.stops(s.step("first"), "the first job runs once")
        job = s.jobs()[0]
        rc, text, out = s.step("fetch", job["JobId"])
        self.assertEqual(rc, 0, text)
        self.assertIn("FETCH-PASS", text)
        home = [p for p in (out / "root").rglob("*") if p.is_file()]
        names = {p.relative_to(out / "root").as_posix().split("/", 1)[1] for p in home}
        self.assertTrue({f"log-first-{job['JobId']}/check.json", f"log-first-{job['JobId']}/gpu0.rc"} <= names, names)
        self.assertFalse([n for n in names if n.startswith("log-first-1/") or n.endswith(".npz") or "runs" in n], names)
        self.assertFalse([p for p in home if "SECRET" in p.read_text(errors="replace")])

    def test_the_login_step_refuses(self):
        s = self.s
        for name, text, mode, words in (
                ("sacct-list", "7|cov2d_x|RUNNING\n", "deploy", "a cov2d job is unended"),
                ("quota", "/pscratch 89999999* 90000000 0\n", "deploy", "KiB left"),
                ("iris", "m3246_g x x 99.5 100.0\n", "first", "more than half"),
                ("used", "other|99999|1\nnetround_first|19801|1\n", "first", "over the cap of 21600"),
                ("used", "netround_first|Unknown|1\n", "first", "could not read the package's own jobs"),
                ("account", "Account=m5425\n", "first", "does not show: Account=m3246_g")):
            with self.subTest(name):
                if mode == "first" and not (s.h.remote_base / s.spec.scalars["deploy_folder"]).exists():
                    self.assertEqual(s.step("deploy")[0], 0)
                s.h.hold_jobs()
                right = (s.record / name).read_text()
                (s.record / name).write_text(text)
                self.stops(s.step(mode), words)
                (s.record / name).write_text(right)
        self.assertEqual([j["State"] for j in s.jobs()], ["CANCELLED"])

    def test_a_missing_input_stops_before_the_job(self):
        s = self.s
        self.assertEqual(s.step("deploy")[0], 0)
        s.inputs[1].unlink()
        self.stops(s.step("first"), "no input")
        self.assertFalse(s.work.exists() or s.jobs())


class Text(unittest.TestCase):
    def test_the_deploy_holds_every_bound_file(self):
        login = (HERE / "login.sh").read_text()
        cone = login.split("<<'CONE'\n")[1].split("\nCONE\n")[0].split("\n")
        self.assertEqual(cone, sorted(cone))
        for b in launch_kit.parse_package(HERE / "package.txt", repo_root=ROOT).bound:
            folder = b.path.rpartition("/")[0]
            self.assertTrue(any(f"{folder}/".startswith(f"{c}/") or c.startswith(f"{folder}/") for c in cone), b.path)

    def test_every_file_that_the_job_loads_is_bound(self):
        """In a process of its own, with numpy: the modules of nr_run, and of nr_net where torch isn't needed to load it."""
        code = ("import sys, pathlib; r = pathlib.Path(sys.argv[1]); sys.path[:0] = [str(r / 'nd-unfolding/net_rounding')]\n"
                "try:\n    import numpy\nexcept ImportError:\n    sys.exit(9)\n"
                "import nr_run, nr_net\n"
                "for m in list(sys.modules.values()):\n    f = getattr(m, '__file__', None)\n"
                "    if f and pathlib.Path(f).resolve().is_relative_to(r): print(pathlib.Path(f).resolve().relative_to(r))\n")
        p = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT)], capture_output=True, text=True)
        if p.returncode == 9:
            self.skipTest("no numpy")
        self.assertEqual(p.returncode, 0, p.stderr)
        bound = {b.path for b in launch_kit.parse_package(HERE / "package.txt", repo_root=ROOT).bound}
        self.assertLessEqual(set(p.stdout.split()), bound)

    def test_job_script_and_login_step_agree(self):
        job = (ROOT / "nd-unfolding/net_rounding/sbatch_nr.sh").read_text()
        login = (HERE / "login.sh").read_text()
        for line in ("--account=m3246_g", "--constraint=gpu&hbm40g", "--gpus-per-node=4", "--exclusive", "--no-requeue"):
            self.assertIn(f"#SBATCH {line}\n", job)
        self.assertIn("submit -A m3246_g -C 'gpu&hbm40g' --gpus-per-node=4 --exclusive --no-requeue ", login)

    def test_the_fetch_names_no_product(self):
        active = [x for x in (HERE / "fetch.sh").read_text().splitlines() if not x.lstrip().startswith("#")]
        text = "\n".join(active) + " ".join(launch_kit.parse_package(HERE / "package.txt", repo_root=ROOT).fetch_allow)
        for word in ("runs", "npz", "fixed."):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
