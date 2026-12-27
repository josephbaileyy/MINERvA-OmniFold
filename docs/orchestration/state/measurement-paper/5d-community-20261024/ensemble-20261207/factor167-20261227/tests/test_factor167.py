"""Tests of factor167-20261227 (local; no NERSC, no ROOT, no real event; needs numpy and the tag producer-abdc88c5-ki113).
    python3 -B tests/test_factor167.py [-v]

Made from shapes139-20261225's tests. The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository at the
producer commit; the job then runs from the files it wrote: the real entry program and drivers, with only the events and the fit replaced (fake_driver.py)."""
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
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_factor167", PKG / "mk_factor167.py")
CK = load("check139", PKG / "check139.py")
UN = load("unpack167", PKG / "unpack167.py")
EN = load("entry167", PKG / "entry167.py")
sys.path.insert(0, str(PKG.parents[6] / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
OLD = 1500000000                       # an access time that a plain read would move
R = 1.67 / 1.17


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


class Lines(unittest.TestCase):
    def test_the_eight_lines_of_the_plan(self):
        lines, diff = MK.tasks()
        old, = [r for r in MK.rows(MK.SRC) if r[0] == "ctrl_central"]
        got = {}
        for ln in lines.splitlines():
            n = ln.split("\t")
            k = n.index("--")
            self.assertEqual((n[1], n[2:k:2], len(n[k + 1:])), ("entry167.py", ["--factor-mc", "--factor-data", "--window"], len(old[2:])))
            changed = {(a, b) for a, b in zip(old[2:], n[k + 1:]) if a != b}
            self.assertLessEqual(changed, {("--pairs=-:-", f"--pairs=-:{n[0][-1]}"), ("@PW@/out/control", f"@PW@/out/{n[0]}")})
            got[n[0]] = (*n[3:k:2], CK.opt(n, "--pairs"))
        both = ("1.67", "1.67", "scaled")
        self.assertEqual(got, {"c117": ("1.17", "1.17", "scaled", "-:-"), "m167": (*both, "-:-"), **{f"m167_r{j}": (*both, f"-:{j}") for j in (1, 2, 3, 4)},
                               "same_r1": ("1.67", "1.67", "stored", "-:1"), "data167": ("1.17", "1.67", "scaled", "-:-")})
        rows = CK.expected(lines)
        self.assertEqual({str(p).removeprefix("@PW@/") for _, p, _ in rows}, set(UN.names()))
        self.assertEqual((set(UN.names()), len(rows)), (set(MK.FILES.values()), 8))

    def test_another_task_list_stops(self):
        with mock.patch.object(MK, "SRC_SHA", "0" * 64), self.assertRaises(SystemExit):
            MK.tasks()


class Mod:
    """A stand-in for s5n_pseudo with its two functions."""
    AXIS = {"eavail": 2}

    def __init__(self):
        self.written = []

    @staticmethod
    def fid_mask(x, edges):
        return np.all([(x[:, k] >= e[0]) & (x[:, k] < e[-1]) for k, e in enumerate(edges)], axis=0)

    def build_data(self, i, b):
        return {"MCreco": i["MCreco"], "obs": i["measured"][self.fid_mask(i["measured"], i["edges"])], "tmpl": b["bkg_reco"][self.fid_mask(b["bkg_reco"], i["edges"])]}

    def write_product(self, out, arrays, meta):
        self.written.append(meta)
        return 0

    @staticmethod
    def sha256_path(p):
        return sha(p)


class Entry(unittest.TestCase):
    def test_scale(self):
        rng = np.random.default_rng(3)
        for t in (np.float32, np.float64):
            x = rng.uniform(0, 100, (5000, 5)).astype(t)
            x[:3, 2] = -9999, 0, -0.5
            was = x.copy()
            self.assertIs(EN.scale(x, 1.17), x)
            y = EN.scale(x, 1.67)
            self.assertEqual((y.dtype, y[0, 2], y[1, 2]), (t, -9999, 0))
            np.testing.assert_array_equal(x, was)                      # the caller's array stays
            np.testing.assert_array_equal(np.delete(y, 2, 1), np.delete(x, 2, 1))
            np.testing.assert_array_equal(y[1:, 2], (x[1:, 2].astype(float) * (1.67 / 1.17)).astype(t))
        self.assertTrue(np.array_equal(np.argsort(y[:, 2]), np.argsort(x[:, 2])))
        for bad in (np.nan, np.inf):
            x[7, 2] = bad
            with self.assertRaises(SystemExit):
                EN.scale(x, 1.67)

    def test_a_driver_that_goes_another_way_stops(self):
        x = np.full((3, 5), 0.5)
        inputs = {"edges": [np.array([0.0, 1.0])] * 5, "MCreco": x, "measured": x, "pass_reco": np.ones(3, bool)}
        import types
        for plan, ok in ((("b", "w"), True), (("b",), False), (("b", "b", "w"), False), (("b", "w", "w"), False), ((), False)):
            mod = Mod()

            def drive(argv, mod=mod, plan=plan):
                for p in plan:
                    mod.build_data(inputs, {"bkg_reco": x}) if p == "b" else mod.write_product("f", {}, {"code_sha256": {}})
                return 0
            fake = {"s5n_pseudo": mod, "s5p_numerics": types.SimpleNamespace(main=drive), "noatime139": types.SimpleNamespace(install=lambda: None)}
            with self.subTest(plan), mock.patch.dict(sys.modules, fake), mock.patch.object(sys, "path", list(sys.path)):
                argv = ["--factor-mc", "1.67", "--factor-data", "1.67", "--window", "scaled", "--", "x"]
                if ok:
                    self.assertEqual(EN.main(argv), 0)
                    self.assertEqual(mod.written[0]["code_sha256"], {"entry167.py": sha(PKG / "entry167.py")})
                else:
                    with self.assertRaises(SystemExit):
                        EN.main(argv)
        for argv in (["--factor-mc", "1.67", "--factor-data", "1.67", "--window", "scaled"], ["--factor-mc", "16.7", "--factor-data", "1.67", "--window", "scaled", "--"]):
            with self.assertRaises(SystemExit):
                EN.main(argv)
        mod = Mod()
        mod.AXIS = {"eavail": 3}
        with self.assertRaises(SystemExit):
            EN.install(mod, 1.67, 1.67, "scaled")


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.pkg, self.root = self.d / "ps", self.d / "pkg", self.d / "root"
        for x in (self.ps, self.pkg, self.root):
            x.mkdir()
        sc = "echo \"JobId=777 JobName=factor167 Account=${T_ACC:-m5425} TimeLimit=00:30:00 QOS=${T_QOS:-regular_1} NumNodes=1-1 JobState=PENDING Reason=JobHeldUser x\""
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {sc}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "srun": 'while [[ $1 == --* ]]; do [[ $1 == --cpus-per-task=* ]] && export SLURM_CPUS_PER_TASK=${1#*=}; shift; done; exec "$@"',
                     "sleep": "exec /usr/bin/sleep 0.2", "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "python3": f'case "$*" in *mnv_guarded_run.py*) exec {sys.executable} -B {PKG}/tests/fake_driver.py "$@" ;; '
                                f'*"numpy, lightgbm, ROOT"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 lightgbm 4.6.0}}"; exit "${{NOLIB:-0}}" ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0), shape=np.array([2, 3]))
        (self.root / "npz").write_text("a")
        (self.root / "bkg").write_text("b")
        self.gen = MK.generate()
        self.head = subst(MK.edit("submit_head.sh").decode(), (f"\nP={P}\n", f"\nP={self.ps}\n"),
                          ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={MK.REPO}\n"))
        self.gen["job.sh"] = subst((PKG / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"),
                                   ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                                   ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n")).encode()
        self.inputs = [self.root / n for n in ("npz", "bkg", "data_b-_j-.npz")]
        self.gen["INPUTS-S139.sha256"] = "".join(f"{sha(p)}  {p}\n" for p in self.inputs).encode()
        old = [ln.split("  ")[1] for ln in (PKG / "INPUTS-S139.sha256").read_text().splitlines()]
        self.gen["tasks-139.tsv"] = subst((PKG / "tasks-139.tsv").read_text().replace(old[0], str(self.root / "npz")).replace(old[1], str(self.root / "bkg"))).encode()
        self.age()

    def age(self):
        for p in self.inputs:
            os.utime(p, (OLD, p.stat().st_mtime))

    def moved(self):
        return [p.name for p in self.inputs if p.stat().st_atime != OLD]

    def sh(self, src, *argv, text=True, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src if text else src.encode(), capture_output=True, text=text, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(self.gen, self.head.encode()).decode()
        return self.sh(subst(src, *edit), "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^factor167-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def again(self, pw):
        for x in ("tmp", "status", "inventory", "out"):
            shutil.rmtree(pw / x)
        (pw / "products.sha256").unlink(missing_ok=True)

    def job(self, pw, **env):
        r = self.sh((pw / "job.sh").read_text(), str(pw), SLURM_JOB_ID="777", **env)
        (pw / "logs/job-777.out").write_text(r.stdout)
        (pw / "logs/job-777.err").write_text(r.stderr)
        return r

    def fetch(self, pw, **env):
        r = self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name, text=False, **env)
        return r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, tar, log):
        closed = self.d / "closed"
        shutil.rmtree(closed, ignore_errors=True)
        f = closed / "fetch-20261227T010203Z"
        closed.mkdir(mode=0o700)
        f.mkdir(mode=0o700)
        (f / "s.out").write_bytes(tar)
        (self.d / "s.err").write_text(log)
        with mock.patch("sys.stdout", io.StringIO()) as out:
            rc = UN.main([f.name, str(self.d / "s.err")], closed)
        return rc, out.getvalue(), f / "unpacked"

    def test_submit_job_fetch_and_unpack(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw = self.pw()
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for w in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 00:30:00", "-J factor167", f"{pw}/job.sh {pw}"):
            self.assertIn(w, c[0])
        self.assertIn("777|factor167|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual([p for p in self.inputs if f"\n{p}: OK\n" in r.stdout], self.inputs)
        n = int(re.search(r"clone files=(\d+)", r.stdout).group(1))
        self.assertLess(n, 700)
        self.assertEqual((n, len(list((pw / "code" / MK.X).rglob("*")))), (sum(1 for _ in (pw / "code").rglob("*")) + 1, 2))
        r = self.job(pw)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertIn("PRODUCTS 8 of 8 pass\nCONTROL equal to v2's central in every cell\nFACTOR167 rc=0 ", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^TASK \S+ rc=0 seconds=\d+$", r.stdout)), 8)
        self.assertNotRegex(r.stdout, r"EXTRA|BAD|0\.123456|0\.654321|moved")
        self.assertEqual(self.moved(), [], "an input's access time moved")
        rows = (pw / "products.sha256").read_text().splitlines()
        self.assertEqual({ln[66:] for ln in rows}, set(UN.names()))
        self.check_the_values({n: json.loads(str(np.load(pw / f)["meta"])) for n, f in MK.FILES.items()})
        for f in ("entry167.py", "noatime139.py"):
            self.assertIn("\n%s  %s\n" % (sha(pw / "code" / MK.X / f), f), r.stdout)
        rc, tar, log = self.fetch(pw)
        self.assertEqual(rc, 0, log[-800:])
        self.assertNotRegex(log, r"0\.123456|0\.654321|last lines|NO PRODUCTS")
        self.assertIn("\nSENT 8 products\nend=", log)
        print(f"\nMEASURED files and folders in the job's folder: {sum(1 for _ in pw.rglob('*')) + 1}, of them in the clone: {n}")
        rc, out, to = self.unpack(tar, log)
        self.assertEqual((rc, out), (0, f"8 products and products.sha256 in {to}\n"))
        self.assertEqual({ln[66:]: sha(to / ln[66:]) for ln in rows}, {ln[66:]: ln[:64] for ln in rows})
        for change in ("sum", "list", "extra", "short"):
            with self.subTest(change):
                buf = io.BytesIO()
                with tarfile.open(fileobj=io.BytesIO(tar)) as a, tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as b:
                    ms = a.getmembers()
                    for k, m in enumerate(ms[:-1] if change == "short" else ms):
                        body = a.extractfile(m).read()
                        if (change, k) == ("sum", 5):
                            body = body[:-1] + b"!"
                        if (change, k) == ("list", 0):           # the same rows in another order: only the list's own sum can tell
                            body = b"".join(body.splitlines(keepends=True)[::-1])
                        m.size = len(body)
                        b.addfile(m, io.BytesIO(body))
                    if change == "extra":
                        b.addfile(tarfile.TarInfo("out/m167/other.npz"), io.BytesIO(b""))
                self.assertEqual(self.unpack(buf.getvalue(), log)[0], 1)
                self.assertFalse(to.exists())
        r = self.submit()                                # the job has ended, so only its folder can stop a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 2), r.stdout[-600:])
        # nothing is sent while the job runs, or if a product, the list or the job's verdict is not right
        for why, do, undo, env in (("has not ended", None, None, {"SQ": "777\n"}),
                                   ("not at its sum", lambda: (pw / rows[3][66:]).write_bytes(b"!"), None, {}),
                                   ("exactly the 8 names", lambda: (pw / "products.sha256").write_text("\n".join(rows[1:]) + "\n"), None, {}),
                                   ("exactly the 8 names", lambda: (pw / "products.sha256").write_text("\n".join([rows[0], *rows[:-1]]) + "\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("PRODUCTS 8 of 8 pass\nFACTOR167 rc=9 end=x\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("PRODUCTS 7 of 8 pass\nFACTOR167 rc=1 end=x\n"), None, {})):
            with self.subTest(why):
                if do:
                    do()
                rc, tar, log = self.fetch(pw, **env)
                self.assertEqual((rc, tar, "NO PRODUCTS SENT" in log), (4, b"", True), log[-600:])
                self.assertIn(why, log)

    def test_what_the_job_reports_when_something_is_wrong(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for change, rc, words in (("fail:m167_r2", 1, ["TASK m167_r2 rc=7 ", "PRODUCTS 7 of 8 pass", "CONTROL equal"]), ("fail:c117", 1, ["PRODUCTS 7 of 8 pass", "CONTROL not compared"]),
                                  ("nan:data167", 3, ["not finite", "PRODUCTS 7 of 8 pass"])):
            with self.subTest(change):
                r = self.job(pw, CHANGE=change)
                self.assertEqual(r.returncode, rc, r.stdout[-2500:] + r.stderr[-800:])
                for w in words:
                    self.assertIn(w, r.stdout)
                frc, tar, log = self.fetch(pw)
                self.assertEqual((frc, tar), (4, b""))
                if change.startswith("fail"):
                    self.assertIn(change[5:] + ", last lines of its error output\nmade-up failure\n", log)
                self.again(pw)
        for env in ({"NOCONDA": "1"}, {"NOLIB": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "TASK" in r.stdout), (2, False))
            self.again(pw)
        for where in ("code/nd-unfolding/s5n_pseudo.py", f"code/{MK.X}/entry167.py", f"code/{MK.X}/one_more.py", "check139.py"):
            with self.subTest(where):
                was = (pw / where).read_bytes() if (pw / where).exists() else None
                with (pw / where).open("a") as f:
                    f.write("#\n")
                r = self.job(pw)
                self.assertEqual((r.returncode, "STOP" in r.stdout, "TASK" in r.stdout), (2, True, False), r.stdout)
                (pw / where).write_bytes(was) if was is not None else (pw / where).unlink()
                self.again(pw)
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0) + 1, shape=np.array([2, 3]))
        r = self.job(pw)
        self.assertEqual((r.returncode, "BAD v2's central is not the pinned file" in r.stdout), (3, True), r.stdout[-900:])

    def test_a_control_that_differs_is_reported_and_still_sent(self):
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0) + [0, 0, 0, 0, 0, 5e-9], shape=np.array([2, 3]))
        self.gen["INPUTS-S139.sha256"] = "".join(f"{sha(p)}  {p}\n" for p in self.inputs).encode()
        self.assertEqual(self.submit().returncode, 0)
        r = self.job(self.pw())
        self.assertEqual((r.returncode, "CONTROL differs from v2's central in 1 of 6 cells, largest relative difference 1.000e-09\n" in r.stdout), (0, True), r.stdout[-900:])
        self.assertEqual(self.fetch(self.pw())[0], 0)

    def check_the_values(self, meta):
        """What each fit got: E_avail times the right factor, in the right format, in the right window; nothing else changed."""
        S, D, B = [5, 80, 0, 99, -9999, 30, 75], [1, 50, 71, 99.5], [2, 70, 90]

        def f32(v, r):
            return [float(np.float32(x if x < -9000 or r == 1 else x * r)) for x in v]
        seen = {n: m["seen"] for n, m in meta.items()}
        for s in seen.values():
            self.assertEqual((s["others"], s["truth"]), ([[0.1, 0.2, 0.4, 0.5]], f32(S, 1)))        # the four other columns and the true value stay
        plain = {"c117": (f32(S, 1), f32(D, 1), f32(B, 1)), "m167": (f32(S, R), f32(D[:2], R), f32(B[:2], R)), "data167": (f32(S, 1), f32(D[:2], R), f32(B, 1))}
        for n, want in plain.items():
            self.assertEqual((seen[n]["MCreco"], seen[n]["obs"], seen[n]["tmpl"], seen[n]["dtype"]), (*map(list, want), ["float32"] * 3), n)
        for j in (1, 2, 3, 4):
            s = seen[f"m167_r{j}"]
            self.assertEqual(s["dtype"], ["float64"] * 3)
            for got, want in ((s["MCreco"], S), (s["obs"], D[:2]), (s["tmpl"], B[:2])):
                want = np.array([x if x < -9000 else x * R for x in want], float)
                self.assertEqual(len(got), len(want))
                self.assertTrue(np.all(np.abs(got - want) <= 1e-7 * np.abs(want)) and np.any(got != want), n)
        self.assertEqual(len({tuple(seen[f"m167_r{j}"]["MCreco"]) for j in (1, 2, 3, 4)}), 4)
        one, same = seen["m167_r1"], seen["same_r1"]
        self.assertEqual((same["MCreco"], same["obs"][:2], same["tmpl"][:2]), (one["MCreco"], one["obs"], one["tmpl"]))
        self.assertEqual(([round(x / R, 4) for x in same["obs"]], [round(x / R, 4) for x in same["tmpl"]]), (D, B))      # the events of 1.17
        moved = {"data": 2, "background": 1, "signal": 3}
        for n, m in meta.items():
            self.assertEqual(m["eavail_moved_out"], {"c117": dict.fromkeys(moved, 0), "data167": {"data": 2, "background": 0, "signal": 0}}.get(n, moved), n)

    def test_the_real_import_guard_accepts_the_added_programs(self):
        """The producer commit's own mnv_guarded_run.py, not a stand-in, starts entry139.py and lets it import everything."""
        self.assertEqual(self.submit().returncode, 0)
        w = self.pw() / "code"
        r = subprocess.run([sys.executable, "-B", str(w / "nd-unfolding/mnv_guarded_run.py"), "--expect-root", str(w), "--inventory", str(self.d / "inv"), "--label", "t", "--",
                            str(w / MK.X / "entry167.py"), "--factor-mc", "1.67", "--factor-data", "1.67", "--window", "stored", "--"], capture_output=True, text=True, cwd=w, timeout=120)
        self.assertEqual((r.returncode, "the following arguments are required: --npz" in r.stderr), (2, True), r.stderr[-1500:])
        got = json.loads((self.d / "inv").read_text().splitlines()[-1])
        self.assertEqual(got["outcome"], "child-systemexit:2")
        for f in (f"{MK.X}/noatime139.py", "nd-unfolding/s5p_numerics.py", "nd-unfolding/s5n_pseudo.py"):
            self.assertIn(f, json.dumps(got))

    def test_a_product_that_names_other_code_or_settings_fails(self):
        rows = CK.expected(MK.tasks()[0].replace("@PW@", str(self.d)))
        code = {Path(f).name: h for h, f in (ln.split("  ") for ln in (PKG / "code.sha256").read_text().splitlines())}
        (_, p, want), = [r for r in rows if r[0] == "same_r1"]
        names = ("s5n_pseudo.py", "s5p_numerics.py", "entry167.py")
        good = dict(want, code_sha256={"candidate": "R", "candidate_refine_override": {}, **{n: code[n] for n in names}})
        p.parent.mkdir(parents=True)

        def verdict(meta, x=(1.0, 2.0), shape=(2,)):
            np.savez(p, xsec_flat=np.array(x), shape=np.array(shape), meta=json.dumps(meta))
            return CK.problem(p, want, code, (2,))
        self.assertIsNone(verdict(good))
        for k, v in (("input_npz_sha256", "0"), ("bkg_dump_sha256", "0"), ("threads", 16), ("iters", 4), ("estimator_seed", 43), ("jitter_seed", 2), ("jitter_seed", None),
                     ("bootstrap_seed", 1), ("construction", "pseudo"), ("capacity", [1, 2]), ("eavail_factor_mc", 1.17), ("eavail_factor_data", 1.17), ("eavail_window", "scaled")):
            self.assertIn(k, verdict(dict(good, **{k: v})))
        c = good["code_sha256"]
        self.assertIn("candidate", verdict(dict(good, code_sha256=dict(c, candidate="B0"))))
        for n in names:
            self.assertIn("other code", verdict(dict(good, code_sha256=dict(c, **{n: "0" * 64}))))
        for n in names[1:]:
            self.assertIn("both programs", verdict(dict(good, code_sha256={k: v for k, v in c.items() if k != n})))
        self.assertIn("finite", verdict(good, (1.0,)))
        self.assertIn("finite", verdict(good, (1.0, np.nan)))
        self.assertIn("not v2's central's", verdict(good, shape=(1, 2)))

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 factor167 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
                 ({"USED": "10099.2"}, "half the m5425 balance"), ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")]
        for env, why in cases:
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_changed_input_code_tag_or_cap_stops_before_any_job(self):
        (self.root / "bkg").write_text("c")
        r = self.submit()
        self.assertEqual((r.returncode, "not the pinned file" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        self.clear()
        (self.root / "bkg").unlink()
        r = self.submit()
        self.assertEqual((r.returncode, "is missing" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        self.clear()
        (self.root / "bkg").write_text("b")
        for edit, why in ((("INODE_CAP=700 ", "INODE_CAP=100 "), "over 100"), (("TAG=producer-abdc88c5-ki113", "TAG=no-such-tag"), "has no tag"),
                          (("for f in entry167.py noatime139.py", "echo x > \"$W/new.txt\"; for f in entry167.py noatime139.py"), "by more than the two programs")):
            r = self.submit(edit=[edit])
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        for a, b in ((b"8ebe0277", b"8ebe0278"), (b"9aee8e3d", b"9aee8e3e")):
            was = self.gen["code.sha256"]
            self.gen["code.sha256"] = MK.once(was, a, b)
            r = self.submit()
            self.assertEqual((r.returncode, "not the pinned one" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.gen["code.sha256"] = was
            self.clear()

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env in ({"T_ACC": "m3246"}, {"T_QOS": "debug"}, {"REL": "1"}):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel 777", False), r.stdout[-600:])
            self.clear()

    def test_a_job_that_sbatch_did_not_number_is_cancelled_by_name(self):
        for env in ({"SBFAIL": "1"}, {"SBOUT": "x"}):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel -u josephrb -n factor167", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "factor167-20261222T010203Z"), ("fetch", "shapes139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_factor167.py"), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.count("OK ")), (0, 13), r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_remote.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))

    def test_the_estimator_files_are_small139s(self):
        small = (MK.SMALL / "code.sha256").read_text()
        text = (PKG / "code.sha256").read_text()
        self.assertTrue(text.startswith(small))
        self.assertEqual([ln[66:] for ln in text.removeprefix(small).splitlines()], [f"{MK.X}/entry167.py", f"{MK.X}/noatime139.py"])


class Launcher(unittest.TestCase):
    NAME = "connect_factor167.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("factor167-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        shutil.copy(PKG / "submit_remote.sh", self.pkg)
        (self.d / "closed").mkdir(mode=0o700)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", CLOSEDROOT=f"{self.d}/closed", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; echo log >&2; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        pw = "factor167-20261222T010203Z"
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "shapes139" + pw[9:]), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").symlink_to("nowhere")
        for m in (("submit",), ("fetch", pw)):
            r = self.go(self.sha, TOKEN, *m)
            self.assertEqual((r.returncode, "NERSC-STOP exists" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.d / "closed").chmod(0o750)
        r = self.go(self.sha, TOKEN, "fetch", pw)
        self.assertEqual((r.returncode, "the closed folder" in r.stdout), (3, True))
        (self.d / "closed").rmdir()
        self.assertEqual(self.go(self.sha, TOKEN, "fetch", pw).returncode, 3)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once_and_only_a_fetch_writes_into_the_closed_folder(self):
        for mode, f in (("submit", PKG / "submit_remote.sh"), ("fetch factor167-20261222T010203Z", PKG / "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), f.read_bytes())
            out, = (self.d / "out").glob(mode.split()[0] + "-*")
            closed = list((self.d / "closed").rglob("s.out"))
            self.assertEqual((out / "s.err").read_text(), "log\n")
            self.assertEqual(((out / "s.out").exists(), len(closed)), (mode == "submit", int(mode != "submit")))
        self.assertEqual(closed[0].read_text(), "remote\n")
        self.assertEqual(closed[0].parent.stat().st_mode & 0o777, 0o700)


if __name__ == "__main__":
    unittest.main()
