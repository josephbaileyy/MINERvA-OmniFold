"""Tests of boot139-20261226 (local; no NERSC, no ROOT, no real event; needs numpy and the tag producer-abdc88c5-ki113).
    python3 -B tests/test_boot139.py [-v]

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


MK = load("mk_boot139", PKG / "mk_boot139.py")
CK = load("check139", PKG / "check139.py")
UN = load("unpack139", PKG / "unpack139.py")
sys.path.insert(0, str(PKG.parents[6] / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
OLD = 1500000000                       # an access time that a plain read would move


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
    def test_only_the_allowed_arguments_change(self):
        lines, diff = MK.tasks()
        new = [ln.split("\t") for ln in lines.splitlines()]
        old = [r for r in MK.rows(MK.SRC) if r[0].startswith("k5_b")]
        self.assertEqual((len(new), len(old)), (20, 20))
        for o, n in zip(old, new, strict=True):
            for k in ("--npz", "--bkg"):                 # the protected old input paths are not repeated here
                self.assertNotIn(o[o.index(k) + 1], diff + lines)
            self.assertEqual((len(o), o[1], n[1]), (len(n), "s5e_candidate.py", "entry139.py"))
            self.assertEqual({o[i - 1] for i in range(2, len(o)) if o[i] != n[i]},
                             {"--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--out", "--pseudo-seed", "--bootstrap-seeds"})
            self.assertFalse([o[i] for i in range(2, len(o)) if o[i] != n[i] and o[i].startswith("--")])

    def test_the_products_are_the_100_of_the_declaration(self):
        rows = CK.expected(MK.tasks()[0])
        self.assertEqual([str(p) for _, p, _ in rows], [f"@PW@/out/boot/boot_b{b}.npz" for b in range(819001, 819101)])
        self.assertEqual([w["bootstrap_seed"] for _, _, w in rows], list(range(819001, 819101)))
        self.assertEqual({(w["truth"], w["amplitude"], w["pseudo_seed"], w["iters"], w["estimator_seed"], w["bkg_mode"], w["eavail_ratio_sha256"]) for _, _, w in rows},
                         {("nominal", 0.0, 819000, 5, 42, "negweight-refined", None)})
        self.assertEqual([str(p).removeprefix("@PW@/") for _, p, _ in rows], UN.names())

    def test_the_fetchs_pattern_is_these_100_names_and_no_other(self):
        self.assertIn(f"NAME='{MK.SAFE}'\n", (PKG / "fetch_remote.sh").read_text())
        some = [f"out/boot/boot_b{b}.npz" for b in range(818900, 819300)] + ["out/boot/boot_b819001.npz.partial-12.npz", "out/boot/boot_b1.npz"]
        self.assertEqual([x for x in some if re.fullmatch(MK.SAFE, x)], UN.names())

    def test_the_products_go_into_this_runs_own_closed_folder(self):
        self.assertEqual(str(UN.CLOSED), "/home/agent/ibu-chi-data/boot139-closed")
        self.assertEqual(re.findall(r"(?m)^(?:CLOSEDROOT|OUTROOT)=.*$", (PKG / "connect_boot139.sh").read_text()),
                         ["OUTROOT=/Users/josephbailey/ibu-chi-data/boot139", "CLOSEDROOT=/home/agent/ibu-chi-data/boot139-closed"])

    def test_the_unpacker_refuses_a_shorter_task_list(self):
        lines = (PKG / "tasks-139.tsv").read_text().splitlines(keepends=True)
        for text in ("".join(lines[:-1]), "".join(lines).replace("819096:819100", "819096:819099"), "".join([*lines[:-1], lines[0]])):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(UN, "HERE", Path(d)):
                (Path(d) / "tasks-139.tsv").write_text(text)
                self.assertRaises(UN.Refused, UN.names)

    def test_a_used_or_foreign_seed_stops(self):
        self.assertGreater(MK.seeds_unused(), 1000)
        for a, b in ((799990, 800090), (804010, 804110), (816030, 816130), (817990, 818090), (819950, 820050)):
            with self.assertRaises(SystemExit):
                MK.seeds_unused(a, b)
        with mock.patch.object(MK.S, "seeds_unused", return_value=0), self.assertRaises(SystemExit):
            MK.seeds_unused(50, 60)                      # resampling seeds of older lists
        self.assertEqual(MK.S.SEEDS["nominal"], (800000, 816000, 40))

    def test_another_task_list_or_another_shapes139_stops(self):
        with mock.patch.object(MK, "SRC_SHA", "0" * 64), self.assertRaises(SystemExit):
            MK.tasks()
        for name in MK.BASE:
            with mock.patch.dict(MK.BASE, {name: "0" * 64}), self.assertRaises(SystemExit):
                MK.generate()


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.pkg, self.root = self.d / "ps", self.d / "pkg", self.d / "root"
        for x in (self.ps, self.pkg, self.root):
            x.mkdir()
        sc = "echo \"JobId=777 JobName=boot139 Account=${T_ACC:-m5425} TimeLimit=02:30:00 QOS=${T_QOS:-regular_1} NumNodes=1-1 JobState=PENDING Reason=JobHeldUser x\""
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
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0), shape=np.array([1, 1, 2, 3, 1]))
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
        self.gen["tasks-139.tsv"] = (PKG / "tasks-139.tsv").read_text().replace(old[0], str(self.root / "npz")).replace(old[1], str(self.root / "bkg")).encode()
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
        src = MK.submit(self.gen, self.head.encode(), MK.edit("submit_tail.sh")).decode()
        return self.sh(subst(src, *edit), "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^boot139-\d{8}T\d{6}Z$")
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
        for w in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 02:30:00", "-J boot139", f"{pw}/job.sh {pw}"):
            self.assertIn(w, c[0])
        self.assertIn("777|boot139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual([p for p in self.inputs if f"\n{p}: OK\n" in r.stdout], self.inputs)
        n = int(re.search(r"clone files=(\d+)", r.stdout).group(1))
        self.assertLess(n, 700)
        self.assertEqual((n, (pw / "code/docs").exists()), (sum(1 for _ in (pw / "code").rglob("*")) + 1, False))
        r = self.job(pw)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertIn("PRODUCTS 100 of 100 pass\nBOOT139 rc=0 ", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^TASK \S+ rc=0 seconds=\d+$", r.stdout)), 20)
        self.assertNotRegex(r.stdout, r"EXTRA|BAD|CONTROL|0\.123456|0\.654321")
        self.assertEqual(self.moved(), [], "an input's access time moved")
        rows = (pw / "products.sha256").read_text().splitlines()
        self.assertEqual({ln[66:] for ln in rows}, set(UN.names()))
        # one pseudo-experiment, 100 different resamplings of it
        got = [np.load(pw / n) for n in UN.names()]
        self.assertEqual((len({z["xtrue_flat"].tobytes() for z in got}), len({z["xsec_flat"].tobytes() for z in got})), (1, 100))
        metas = [json.loads(str(z["meta"])) for z in got]
        self.assertEqual(len({json.dumps([m["experiment"], m["split_key"], m["code_sha256"]], sort_keys=True) for m in metas}), 1)
        self.assertGreater(metas[0]["experiment"]["pseudo_signal_events"], 1000)
        for f in ("entry139.py", "noatime139.py"):
            self.assertIn("\n%s  %s\n" % (sha(pw / "code/nd-unfolding" / f), f), r.stdout)
        # the refinement numbers exist in the steps' own output; the fetch must not carry them
        self.assertIn("0.123456", (pw / "logs/task-boot_b819001.out").read_text())
        rc, tar, log = self.fetch(pw)
        self.assertEqual(rc, 0, log[-800:])
        self.assertNotRegex(log, r"0\.123456|0\.654321|last lines|NO PRODUCTS")
        self.assertIn("\nSENT 100 products\nend=", log)
        print(f"\nMEASURED files and folders in the job's folder: {sum(1 for _ in pw.rglob('*')) + 1}, of them in the clone: {n}")
        rc, out, to = self.unpack(tar, log)
        self.assertEqual((rc, out), (0, f"100 products and products.sha256 in {to}\n"))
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
                        b.addfile(tarfile.TarInfo("out/boot/boot_b819101.npz"), io.BytesIO(b""))
                self.assertEqual(self.unpack(buf.getvalue(), log)[0], 1)
                self.assertFalse(to.exists())
        r = self.submit()                                # the job has ended, so only its folder can stop a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 2), r.stdout[-600:])
        # nothing is sent while the job runs, or if a product, the list or the job's verdict is not right
        for why, do, undo, env in (("has not ended", None, None, {"SQ": "777\n"}),
                                   ("not at its sum", lambda: (pw / rows[3][66:]).write_bytes(b"!"), None, {}),
                                   ("exactly the 100 names", lambda: (pw / "products.sha256").write_text("\n".join(rows[1:]) + "\n"), None, {}),
                                   ("exactly the 100 names", lambda: (pw / "products.sha256").write_text("\n".join([rows[0], *rows[:-1]]) + "\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("PRODUCTS 100 of 100 pass\nBOOT139 rc=9 end=x\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("PRODUCTS 99 of 100 pass\nBOOT139 rc=1 end=x\n"), None, {})):
            with self.subTest(why):
                if do:
                    do()
                rc, tar, log = self.fetch(pw, **env)
                self.assertEqual((rc, tar, "NO PRODUCTS SENT" in log), (4, b"", True), log[-600:])
                self.assertIn(why, log)

    def test_what_the_job_reports_when_something_is_wrong(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for change, rc, words in (("fail:boot_b819006", 1, ["TASK boot_b819006 rc=7 ", "PRODUCTS 95 of 100 pass"]), ("nan:boot_b819096", 3, ["not finite", "PRODUCTS 95 of 100 pass"])):
            with self.subTest(change):
                r = self.job(pw, CHANGE=change)
                self.assertEqual(r.returncode, rc, r.stdout[-2500:] + r.stderr[-800:])
                for w in words:
                    self.assertIn(w, r.stdout)
                frc, tar, log = self.fetch(pw)
                self.assertEqual((frc, tar), (4, b""))
                if change.startswith("fail"):
                    self.assertIn("boot_b819006, last lines of its error output\nmade-up failure\n", log)
                self.again(pw)
        for env in ({"NOCONDA": "1"}, {"NOLIB": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "TASK" in r.stdout), (2, False))
            self.again(pw)
        for where in ("code/nd-unfolding/s5n_pseudo.py", "code/nd-unfolding/entry139.py", "code/nd-unfolding/one_more.py", "tasks-139.tsv"):
            with self.subTest(where):
                was = (pw / where).read_bytes() if (pw / where).exists() else None
                with (pw / where).open("a") as f:
                    f.write("#\n")
                r = self.job(pw)
                self.assertEqual((r.returncode, "STOP" in r.stdout, "TASK" in r.stdout), (2, True, False), r.stdout)
                (pw / where).write_bytes(was) if was is not None else (pw / where).unlink()
                self.again(pw)
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0) + 1, shape=np.array([1, 1, 2, 3, 1]))
        r = self.job(pw)
        self.assertEqual((r.returncode, "BAD v2's central is not the pinned file" in r.stdout), (3, True), r.stdout[-900:])

    def test_the_real_import_guard_accepts_the_added_programs(self):
        """The producer commit's own mnv_guarded_run.py, not a stand-in, starts entry139.py and lets it import everything."""
        self.assertEqual(self.submit().returncode, 0)
        w = self.pw() / "code"
        r = subprocess.run([sys.executable, "-B", str(w / "nd-unfolding/mnv_guarded_run.py"), "--expect-root", str(w), "--inventory", str(self.d / "inv"), "--label", "t", "--",
                            str(w / "nd-unfolding/entry139.py")], capture_output=True, text=True, cwd=w, timeout=120)
        self.assertEqual((r.returncode, "usage: s5e_candidate.py --candidate {B0,R} -- <s5n_pseudo.py args>" in r.stderr), (2, True), r.stderr[-1500:])
        got = json.loads((self.d / "inv").read_text().splitlines()[-1])
        self.assertEqual(got["outcome"], "child-systemexit:2")
        self.assertIn("nd-unfolding/s5e_candidate.py", json.dumps(got))

    def test_a_product_that_names_other_code_or_settings_fails(self):
        rows = CK.expected(MK.tasks()[0].replace("@PW@", str(self.d)))
        code = {Path(f).name: h for h, f in (ln.split("  ") for ln in (PKG / "code.sha256").read_text().splitlines())}
        _, p, want = rows[-1]
        names = ("s5n_pseudo.py", "s5e_candidate.py")
        good = dict(want, code_sha256={"candidate": "R", "candidate_refine_override": {}, **{n: code[n] for n in names}})
        p.parent.mkdir(parents=True)

        def verdict(meta, x=(1.0, 2.0), shape=(2,), **more):
            np.savez(p, xsec_flat=np.array(x), shape=np.array(shape), meta=json.dumps(meta), **{"xtrue_flat": np.array([1.0, 2.0]), **more})
            return CK.problem(p, want, code, (2,))
        self.assertIsNone(verdict(good))
        for k, v in (("input_npz_sha256", "0"), ("bkg_dump_sha256", "0"), ("threads", 16), ("iters", 4), ("estimator_seed", 43), ("pseudo_seed", 816000), ("bootstrap_seed", 819001),
                     ("truth", "closure_nuwro"), ("amplitude", 0.2), ("eavail_ratio_sha256", "0"), ("permute_seed", 1), ("no_background", True), ("prior_matches_truth", True)):
            self.assertIn(k, verdict(dict(good, **{k: v})))
        c = good["code_sha256"]
        self.assertIn("candidate", verdict(dict(good, code_sha256=dict(c, candidate="B0"))))
        for n in names:
            self.assertIn("other code", verdict(dict(good, code_sha256=dict(c, **{n: "0" * 64}))))
        self.assertIn("s5e_candidate.py", verdict(dict(good, code_sha256={k: v for k, v in c.items() if k != "s5e_candidate.py"})))
        self.assertIn("other code", verdict(dict(good, code_sha256=dict(c, eavail_definition="139"))))       # s5e_candidate139.py's record
        self.assertIn("bootstrap_seed", verdict({k: v for k, v in good.items() if k != "bootstrap_seed"}))
        self.assertIn("finite", verdict(good, (1.0,)))
        self.assertIn("xtrue_flat", verdict(good, xtrue_flat=np.array([1.0, np.nan])))
        self.assertIn("not v2's central's", verdict(good, shape=(1, 2)))

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 boot139 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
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
                          (("for f in entry139.py noatime139.py", "echo x > \"$W/new.txt\"; for f in entry139.py noatime139.py"), "by more than the two programs")):
            r = self.submit(edit=[edit])
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        for a, b in ((b"8ebe0277", b"8ebe0278"), (sha(PKG / "entry139.py")[:12].encode(), b"0" * 12)):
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
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel -u josephrb -n boot139", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "boot139-20261222T010203Z"), ("fetch", "shapes139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_boot139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_remote.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))

    def test_the_estimator_files_are_small139s(self):
        small = (MK.P.SMALL / "code.sha256").read_text()
        self.assertTrue((PKG / "code.sha256").read_text().startswith(small))
        self.assertEqual((PKG / "code.sha256").read_text().removeprefix(small).count("\n"), 2)


class Launcher(unittest.TestCase):
    NAME = "connect_boot139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("boot139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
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
        pw = "boot139-20261222T010203Z"
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "shapes139" + pw[7:]), ("debug",)))]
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
        for mode, f in (("submit", PKG / "submit_remote.sh"), ("fetch boot139-20261222T010203Z", PKG / "fetch_remote.sh")):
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
