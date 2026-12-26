"""Tests of shapes139-20261225 (local; no NERSC, no ROOT, no real event; needs numpy and the tag producer-abdc88c5-ki113).
    python3 -B tests/test_shapes139.py [-v]

Made from small139-20261222's tests. The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository at the
producer commit; the job then runs from the files it wrote: the real entry program and drivers, with only the events and the fit replaced (fake_driver.py).
The four ratio files are not in this repository, so made-up ones of the same form stand in for them. Where the real ones are at hand, the last class runs all four through the same code."""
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


MK = load("mk_shapes139", PKG / "mk_shapes139.py")
CK = load("check139", PKG / "check139.py")
UN = load("unpack139", PKG / "unpack139.py")
sys.path.insert(0, str(PKG.parents[6] / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
OLD = 1500000000                       # an access time that a plain read would move
SEEDS = {"stage0c_gibuu": 818000, "W1": 818100, "W2": 818200, "W3": 818300}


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


def made_up_ratios(definition="139"):
    """Four ratio files of the real ones' form, with made-up values."""
    side = {"eavail_label": "sum of pi+- +E-0.13957, and so on"}
    base = {"eavail_definition": {"name": "139", "mass_pi_pm_gev": 0.13957}, "numerator": side, "denominator": side, "order3_receipt": {"sha256": "0" * 64}}
    one = dict(base, schema="s5n-eavail-ratio/2", eavail_edges=[0, 1, 2, 3])
    out = {}
    for k, (t, r) in enumerate(MK.TRUTHS.items()):
        body = dict(one, shape_ratio_def139=[0.5 + 0.1 * k, 1.0, 1.5]) if r[1] == "eavail_shape" else dict(
            base, schema="s5e-shape-ratio/2", axes=[2, 4], edges=[[0, 1, 2], [0, 1, 2]], shape_ratio_def139=[0.5, 1.0, 1.5, 2.0 + 0.1 * k])
        if definition == "135":
            body = {k2.replace("_def139", ""): v for k2, v in body.items() if k2 != "eavail_definition"}
            body["schema"] = body["schema"].replace("/2", "/1")
        out[r[4]] = (json.dumps(body, indent=1) + "\n").encode()
    return out


class Lines(unittest.TestCase):
    def test_only_the_allowed_arguments_change(self):
        lines, diff = MK.tasks()
        new = [ln.split("\t") for ln in lines.splitlines()]
        old = [r for stem in ("aeavail_gibuu", "aW1", "aW2", "aW3") for r in MK.rows(MK.SRC) if r[0].startswith(stem + "_s")]
        self.assertEqual((len(new), len(old)), (16, 16))
        for o, n in zip(old, new, strict=True):
            for k in ("--npz", "--bkg"):                 # the protected old input paths are not repeated here
                self.assertNotIn(o[o.index(k) + 1], diff + lines)
            self.assertEqual((len(o), o[1], n[1]), (len(n), "s5e_candidate.py", "entry139.py"))
            self.assertEqual({o[i - 1] for i in range(2, len(o)) if o[i] != n[i]},
                             {"--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--out", "--eavail-ratio", "--pseudo-seeds"})
            self.assertFalse([o[i] for i in range(2, len(o)) if o[i] != n[i] and o[i].startswith("--")])

    def test_the_products_are_the_80_of_the_rules(self):
        ratios = {r[4]: r[5] for r in MK.TRUTHS.values()}
        rows = CK.expected(MK.tasks()[0], ratios)
        self.assertEqual((len(rows), len({p for _, p, _ in rows})), (80, 80))
        for t, first in SEEDS.items():
            mine = [w for _, p, w in rows if p.parent.name == t]
            self.assertEqual([w["pseudo_seed"] for w in mine], list(range(first, first + 20)))
            self.assertEqual({(w["truth"], w["amplitude"], w["iters"], w["estimator_seed"], w["bkg_mode"], w["eavail_ratio_sha256"]) for w in mine},
                             {("ratio_nd" if t in ("W2", "W3") else "eavail_shape", 1.0, 5, 42, "negweight-refined", MK.TRUTHS[t][5])})
        self.assertEqual({str(p).removeprefix("@PW@/") for _, p, _ in rows}, set(UN.names()))

    def test_a_used_or_foreign_seed_stops(self):
        self.assertGreater(MK.seeds_unused(), 1000)
        for s in (800000, 804010, 819990):
            with mock.patch.dict(MK.TRUTHS, {"W1": (*MK.TRUTHS["W1"][:3], s, *MK.TRUTHS["W1"][4:])}), self.assertRaises(SystemExit):
                MK.seeds_unused()
        self.assertEqual(MK.S.SEEDS["nominal"], (800000, 816000, 40))

    def test_another_task_list_program_or_ratio_file_stops(self):
        with mock.patch.object(MK, "SRC_SHA", "0" * 64), self.assertRaises(SystemExit):
            MK.tasks()
        with mock.patch.dict(MK.PINNED, {"s5e_candidate139.py": "0" * 64}), self.assertRaises(SystemExit):
            MK.programs()
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / MK.TRUTHS["W1"][4]).write_text("{}\n")
            with mock.patch.dict(MK.TRUTHS, {t: (*r[:6], Path(d)) for t, r in MK.TRUTHS.items()}), self.assertRaises((SystemExit, FileNotFoundError)):
                MK.ratio_files()
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(MK.TRUTHS, {t: (*r[:6], Path(d)) for t, r in MK.TRUTHS.items()}):
            self.assertIsNone(MK.ratio_files())


class Remote(unittest.TestCase):
    RATIOS = staticmethod(made_up_ratios)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.pkg, self.root = self.d / "ps", self.d / "pkg", self.d / "root"
        for x in (self.ps, self.pkg, self.root):
            x.mkdir()
        sc = "echo \"JobId=777 JobName=shapes139 Account=${T_ACC:-m5425} TimeLimit=02:30:00 QOS=${T_QOS:-regular_1} NumNodes=1-1 JobState=PENDING Reason=JobHeldUser x\""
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
        self.gen, _ = MK.generate(None, "0" * 64)
        self.head = subst(MK.edit("submit_head.sh", CLONE="1").decode(), (f"\nP={P}\n", f"\nP={self.ps}\n"),
                          ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={MK.REPO}\n"))
        self.gen["job.sh"] = subst((PKG / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"),
                                   ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                                   ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n")).encode()
        self.inputs = [self.root / n for n in ("npz", "bkg", "data_b-_j-.npz")]
        self.gen["INPUTS-S139.sha256"] = "".join(f"{sha(p)}  {p}\n" for p in self.inputs).encode()
        old = [ln.split("  ")[1] for ln in (PKG / "INPUTS-S139.sha256").read_text().splitlines()]
        self.gen["tasks-139.tsv"] = subst((PKG / "tasks-139.tsv").read_text().replace(old[0], str(self.root / "npz")).replace(old[1], str(self.root / "bkg"))).encode()
        self.use(self.RATIOS())
        self.age()

    def use(self, ratios):
        self.ratios = ratios
        self.gen["ratios.sha256"] = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in ratios.items()).encode()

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
        src = MK.submit(self.gen, self.ratios, self.head.encode(), MK.edit("submit_tail.sh")).decode()
        return self.sh(subst(src, *edit), "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^shapes139-\d{8}T\d{6}Z$")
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
        for w in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 02:30:00", "-J shapes139", f"{pw}/job.sh {pw}"):
            self.assertIn(w, c[0])
        self.assertIn("777|shapes139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual([p for p in self.inputs if f"\n{p}: OK\n" in r.stdout], self.inputs)
        n = int(re.search(r"clone files=(\d+)", r.stdout).group(1))
        self.assertLess(n, 700)
        self.assertEqual((n, len(list((pw / "code/docs").rglob("*"))) + 1), (sum(1 for _ in (pw / "code").rglob("*")) + 1, 10))
        r = self.job(pw)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertIn("PRODUCTS 80 of 80 pass\nSHAPES139 rc=0 ", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^TASK \S+ rc=0 seconds=\d+$", r.stdout)), 16)
        self.assertNotRegex(r.stdout, r"EXTRA|BAD|CONTROL|0\.123456|0\.654321")
        self.assertEqual(self.moved(), [], "an input's access time moved")
        rows = (pw / "products.sha256").read_text().splitlines()
        self.assertEqual({ln[66:] for ln in rows}, set(UN.names()))
        # each truth used its own ratio file: made-up files with different values give different weights
        w = {t: json.loads(str(np.load(pw / f"out/shapes/{t}/{'ratio_nd' if t in ('W2', 'W3') else 'eavail_shape'}_a1_s{s}.npz")["meta"]))["experiment"]["weights"] for t, s in SEEDS.items()}
        self.assertEqual(len({tuple(v) for v in w.values()}), 4, w)
        self.assertTrue(all(lo < 1 < hi and hi - lo > 0.2 for lo, hi in w.values()), w)
        for f in ("entry139.py", "noatime139.py"):
            self.assertIn("\n%s  %s\n" % (sha(pw / "code" / MK.X / f), f), r.stdout)
        # the refinement numbers exist in the steps' own output; the fetch must not carry them
        self.assertIn("0.123456", (pw / "logs/task-aW1_s818100.out").read_text())
        rc, tar, log = self.fetch(pw)
        self.assertEqual(rc, 0, log[-800:])
        self.assertNotRegex(log, r"0\.123456|0\.654321|last lines|NO PRODUCTS")
        self.assertIn("\nSENT 80 products\nend=", log)
        print(f"\nMEASURED files and folders in the job's folder: {sum(1 for _ in pw.rglob('*')) + 1}, of them in the clone: {n}")
        rc, out, to = self.unpack(tar, log)
        self.assertEqual((rc, out), (0, f"80 products and products.sha256 in {to}\n"))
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
                        b.addfile(tarfile.TarInfo("out/shapes/W1/other.npz"), io.BytesIO(b""))
                self.assertEqual(self.unpack(buf.getvalue(), log)[0], 1)
                self.assertFalse(to.exists())
        r = self.submit()                                # the job has ended, so only its folder can stop a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 2), r.stdout[-600:])
        # nothing is sent while the job runs, or if a product, the list or the job's verdict is not right
        for why, do, undo, env in (("has not ended", None, None, {"SQ": "777\n"}),
                                   ("not at its sum", lambda: (pw / rows[3][66:]).write_bytes(b"!"), None, {}),
                                   ("exactly the 80 names", lambda: (pw / "products.sha256").write_text("\n".join(rows[1:]) + "\n"), None, {}),
                                   ("exactly the 80 names", lambda: (pw / "products.sha256").write_text("\n".join([rows[0], *rows[:-1]]) + "\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("PRODUCTS 80 of 80 pass\nSHAPES139 rc=9 end=x\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("PRODUCTS 79 of 80 pass\nSHAPES139 rc=1 end=x\n"), None, {})):
            with self.subTest(why):
                if do:
                    do()
                rc, tar, log = self.fetch(pw, **env)
                self.assertEqual((rc, tar, "NO PRODUCTS SENT" in log), (4, b"", True), log[-600:])
                self.assertIn(why, log)

    def test_what_the_job_reports_when_something_is_wrong(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for change, rc, words in (("fail:aW2_s818205", 1, ["TASK aW2_s818205 rc=7 ", "PRODUCTS 75 of 80 pass"]), ("nan:aW3_s818310", 3, ["not finite", "PRODUCTS 75 of 80 pass"])):
            with self.subTest(change):
                r = self.job(pw, CHANGE=change)
                self.assertEqual(r.returncode, rc, r.stdout[-2500:] + r.stderr[-800:])
                for w in words:
                    self.assertIn(w, r.stdout)
                frc, tar, log = self.fetch(pw)
                self.assertEqual((frc, tar), (4, b""))
                if change.startswith("fail"):
                    self.assertIn("aW2_s818205, last lines of its error output\nmade-up failure\n", log)
                self.again(pw)
        for env in ({"NOCONDA": "1"}, {"NOLIB": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "TASK" in r.stdout), (2, False))
            self.again(pw)
        for where in ("code/nd-unfolding/s5n_pseudo.py", f"code/{MK.X}/entry139.py", f"code/{MK.X}/one_more.py", MK.TRUTHS["W1"][4]):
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

    def test_a_135_ratio_file_stops_every_step(self):
        self.use(made_up_ratios("135"))
        self.assertEqual(self.submit().returncode, 0)
        r = self.job(self.pw())
        self.assertEqual((r.returncode, len(re.findall(r"(?m)^TASK \S+ rc=1 ", r.stdout)), "PRODUCTS 0 of 80 pass" in r.stdout), (1, 16, True), r.stdout[-900:])
        self.assertIn("is not a DEF 139 ratio", (self.pw() / "logs/task-aW2_s818200.err").read_text())

    def test_the_real_import_guard_accepts_the_added_programs(self):
        """The producer commit's own mnv_guarded_run.py, not a stand-in, starts entry139.py and lets it import everything."""
        self.assertEqual(self.submit().returncode, 0)
        w = self.pw() / "code"
        r = subprocess.run([sys.executable, "-B", str(w / "nd-unfolding/mnv_guarded_run.py"), "--expect-root", str(w), "--inventory", str(self.d / "inv"), "--label", "t", "--",
                            str(w / MK.X / "entry139.py")], capture_output=True, text=True, cwd=w, timeout=120)
        self.assertEqual((r.returncode, "usage: s5e_candidate139.py --candidate {B0,R} -- <s5n_pseudo.py args>" in r.stderr), (2, True), r.stderr[-1500:])
        got = json.loads((self.d / "inv").read_text().splitlines()[-1])
        self.assertEqual(got["outcome"], "child-systemexit:2")
        self.assertIn(f"{MK.X}/s5e_candidate139.py", json.dumps(got))

    def test_a_product_that_names_other_code_or_settings_fails(self):
        ratios = {r[4]: r[5] for r in MK.TRUTHS.values()}
        rows = CK.expected(MK.tasks()[0].replace("@PW@", str(self.d)), ratios)
        code = {Path(f).name: h for h, f in (ln.split("  ") for ln in (PKG / "code.sha256").read_text().splitlines())}
        _, p, want = rows[-1]
        names = ("s5n_pseudo.py", "s5e_candidate139.py", "ratio_guard139.py")
        good = dict(want, code_sha256={"candidate": "R", "candidate_refine_override": {}, "eavail_definition": "139", **{n: code[n] for n in names}})
        p.parent.mkdir(parents=True)

        def verdict(meta, x=(1.0, 2.0), shape=(2,), **more):
            np.savez(p, xsec_flat=np.array(x), shape=np.array(shape), meta=json.dumps(meta), **{"xtrue_flat": np.array([1.0, 2.0]), **more})
            return CK.problem(p, want, code, (2,))
        self.assertIsNone(verdict(good))
        for k, v in (("input_npz_sha256", "0"), ("bkg_dump_sha256", "0"), ("threads", 16), ("iters", 4), ("estimator_seed", 43), ("pseudo_seed", 805019),
                     ("truth", "nominal"), ("amplitude", 0.2), ("eavail_ratio_sha256", ratios[MK.TRUTHS["W2"][4]]), ("eavail_ratio_sha256", None)):
            self.assertIn(k, verdict(dict(good, **{k: v})))
        c = good["code_sha256"]
        self.assertIn("candidate", verdict(dict(good, code_sha256=dict(c, candidate="B0"))))
        for n in names:
            self.assertIn("other code", verdict(dict(good, code_sha256=dict(c, **{n: "0" * 64}))))
        for drop in ("eavail_definition", *names[1:]):
            self.assertIn("139.57 MeV definition", verdict(dict(good, code_sha256={k: v for k, v in c.items() if k != drop})))
        self.assertIn("139.57 MeV definition", verdict(dict(good, code_sha256=dict(c, eavail_definition="135"))))
        self.assertIn("finite", verdict(good, (1.0,)))
        self.assertIn("xtrue_flat", verdict(good, xtrue_flat=np.array([1.0, np.nan])))
        self.assertIn("not v2's central's", verdict(good, shape=(1, 2)))

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 shapes139 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
                 ({"USED": "10096"}, "half the m5425 balance"), ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")]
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
                          (("for f in entry139.py noatime139.py", "echo x > \"$W/new.txt\"; for f in entry139.py noatime139.py"), "by more than the four programs")):
            r = self.submit(edit=[edit])
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        for a, b in ((b"8ebe0277", b"8ebe0278"), (b"ed48bd95", b"ed48bd96")):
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
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel -u josephrb -n shapes139", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "shapes139-20261222T010203Z"), ("fetch", "small139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_shapes139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_public.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))

    def test_a_check_without_the_ratio_files_says_so_and_still_compares_the_rest(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(MK.TRUTHS, {t: (*r[:6], Path(d)) for t, r in MK.TRUTHS.items()}), \
                mock.patch.object(sys, "argv", ["mk", "--check"]), mock.patch("sys.stdout", io.StringIO()) as out:
            self.assertEqual(MK.main(), 0, out.getvalue())
            self.assertIn("NOT CHECKED HERE submit_remote.sh", out.getvalue())
            self.assertEqual(out.getvalue().count("OK "), 14)

    def test_the_public_script_holds_no_ratio_value(self):
        text = (PKG / "submit_public.sh").read_text()
        for r in MK.TRUTHS.values():
            self.assertIn(f"put {r[4]} {r[5]} <<'{MK.END.decode() if isinstance(MK.END, bytes) else MK.END}'\n(this file is not in the public repository)\n", text)
        self.assertNotRegex(text, r'"shape_ratio_def139": \[')

    def test_the_estimator_files_are_small139s(self):
        small = (MK.SMALL / "code.sha256").read_text()
        self.assertTrue((PKG / "code.sha256").read_text().startswith(small))
        self.assertEqual((PKG / "code.sha256").read_text().removeprefix(small).count("\n"), 4)


class Launcher(unittest.TestCase):
    NAME = "connect_shapes139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("shapes139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        # the real submit script may not be on this machine, so a small one stands in for it, with its sum in the launcher
        (self.d / "send").mkdir()
        (self.d / "send/submit_remote.sh").write_text("echo submit\n")
        (self.d / "closed").mkdir(mode=0o700)
        src = subst((PKG / self.NAME).read_text(), (f"\nSL_SHA={(PKG / 'submit_remote.sha256').read_text().split()[0]}\n", f"\nSL_SHA={sha(self.d / 'send/submit_remote.sh')}\n"))
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", CLOSEDROOT=f"{self.d}/closed", STOPFILE=f"{self.d}/NERSC-STOP",
                         SENDROOT=f"{self.d}/send").items():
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
        pw = "shapes139-20261222T010203Z"
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "small139" + pw[9:]), ("debug",)))]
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
        (self.d / "send/submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once_and_only_a_fetch_writes_into_the_closed_folder(self):
        for mode, f in (("submit", self.d / "send/submit_remote.sh"), ("fetch shapes139-20261222T010203Z", PKG / "fetch_remote.sh")):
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


@unittest.skipUnless(MK.ratio_files(), "the four ratio files are not on this machine; they are not in the public repository")
class RealRatios(Remote):
    """The first test again with the four real ratio files, read and applied by the real s5e_candidate139.py, ratio_guard139.py, s5e_deform.py and s5n_pseudo.py."""
    RATIOS = staticmethod(MK.ratio_files)


for _n in [n for n in dir(Remote) if n.startswith("test_") and n != "test_submit_job_fetch_and_unpack"]:
    setattr(RealRatios, _n, None)            # the other tests don't depend on the ratio values

if __name__ == "__main__":
    unittest.main()
