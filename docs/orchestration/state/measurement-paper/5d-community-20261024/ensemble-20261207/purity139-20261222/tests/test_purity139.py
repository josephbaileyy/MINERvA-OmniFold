"""Tests of purity139-20261222 (local; no NERSC, no ROOT, no real event; needs numpy and the tag producer-abdc88c5-ki113).
    python3 -B tests/test_purity139.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository at the producer
commit. The job then runs from the files it wrote: the real drivers of that commit, with the inputs and the fit replaced (fake_driver.py), so the names
and records that check_purity139.py reads are the drivers' own. Also stubs: the import guard around the drivers, conda, the version check, srun, GitHub."""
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
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_purity139", PKG / "mk_purity139.py")
CK = load("check_purity139", PKG / "check_purity139.py")
BS = load("background_share", PKG / "background_share.py")
sys.path.insert(0, str(PKG.parents[6] / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")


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
    def test_the_lines_are_the_14_asked_for(self):
        """Against the 135 MeV lists and tier3-design's table: 9 with background, 4 without, one on data."""
        lines, diff = MK.tasks()
        new = [ln.split("\t") for ln in lines.splitlines()]
        d1, d2, p3, p1 = map(MK.rows, (MK.D1, MK.D2, MK.P3, MK.P1))
        old = [*d1[:8], p3[0], *d2, p1[13]]
        self.assertEqual((len(new), len(old), len(d2), old[-1][0], len({n[0] for n in new})), (14, 14, 4, "f2_s42", 14))
        self.assertEqual({o[2:][o[2:].index("--config") + 1] for o in old}, {"deterministic"})
        npz, bkg = MK.pins()
        for i, (o, n) in enumerate(zip(old, new, strict=True)):
            for k in ("--npz", "--bkg"):                # the protected old input paths are not repeated here
                if k in o:
                    self.assertNotIn(o[o.index(k) + 1], diff + lines)
            want = {"--npz": npz, "--expect-npz-sha256": MK.pins()[npz], "--config": "deterministic", "--estimator-seed": "42"}
            if i < 13:
                seed = str(73001 + (i if i < 9 else i - 9))
                want |= {"--bkg": bkg, "--truth": "nominal", "--split-key": seed, "--pseudo-seed": seed}
            folder = "bkg" if i < 9 else "nobkg" if i < 13 else "data"
            want["--out"] = f"@PW@/out/{folder}/{n[0]}.npz"
            flags = [x for x in n[2:] if x == "--no-background" or x == "--no-split"]
            self.assertEqual((n[1], flags), ("s5c_pseudo.py" if i < 13 else "s5c_unfold.py", ["--no-background"] if folder == "nobkg" else []))
            rest = [x for x in n[2:] if x not in flags]
            self.assertEqual(dict(zip(rest[::2], rest[1::2], strict=True)), want)
            self.assertEqual(len(rest), 2 * len(want))

    def test_a_used_or_foreign_seed_stops(self):
        self.assertGreater(MK.seeds_unused(), 1000)
        for s in (1, 1004, 20260924, 100000, 816000):
            with self.subTest(s), mock.patch.object(MK, "SEEDS", range(s, s + 9)), self.assertRaises(SystemExit):
                MK.seeds_unused()

    def test_the_inputs_are_small139s(self):
        small = (MK.SMALL / "INPUTS-S139.sha256").read_text().splitlines()
        self.assertEqual((PKG / "INPUTS-P139.sha256").read_text().splitlines(), small[:2])
        self.assertLessEqual(set((PKG / "code.sha256").read_text().splitlines()), set((MK.SMALL / "code.sha256").read_text().splitlines()))


class Poison:
    """An object array of these can only be read by unpickling, which background_share.py's np.load refuses: reading a column it must not read stops it."""


def share_files(d):
    """A tiny event file and background file with a known answer: signal 2.5 + 4.0, background 1.0 + 0.3. Every other row breaks one condition."""
    grid = [[0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5], [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
            [0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100], [0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100], [0, 1.1, 1.4, 1.8, 2.2, 3.0, 100]]
    good = [1.0, 5.0, 1.0, 1.0, 5.0]
    rows = [good, [0.0, 1.5, 0.0, 0.0, 3.0]] + [good[:k] + [x] + good[k + 1:] for k, x in ((0, 4.5), (1, 1.4), (1, 60.0), (2, 100.0), (3, -9999.0), (4, 2.99), (4, 100.0))] + [good]
    n = len(rows)
    poison = np.array([Poison()] * n, dtype=object)
    ev = {"MCreco": np.array(rows, np.float32), "pass_reco": np.array([True] * (n - 1) + [False]), "w_reco": np.array([2.5, 4.0] + [1000.0] * (n - 2)), "nedges": 5,
          **{f"edges_{i}": np.array(e, float) for i, e in enumerate(grid)}, **{k: poison for k in ("measured", "measured_weights", "MCgen", "w_truth", "pass_truth", "axes")}}
    bk = {"bkg_reco": np.array(rows[:-1], np.float32), "bkg_w": np.array([1.0, 0.3] + [1000.0] * (n - 3)), "bkg_nd": poison, "meta": poison}
    np.savez(d / "of_inputs_5d_v2.npz", **ev)
    np.savez(d / "bkg_dump.npz", **bk)
    return ev, bk


class Share(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        (self.d / "out").mkdir()
        self.ev, self.bk = share_files(self.d)
        self.pin()

    def pin(self):
        (self.d / "INPUTS-P139.sha256").write_text("".join(f"{sha(self.d / n)}  {self.d / n}\n" for n in ("of_inputs_5d_v2.npz", "bkg_dump.npz")))

    def test_the_known_answer(self):
        """A reference by plain Python loops over the formula, and the number worked out by hand."""
        BS.main([str(self.d)])
        got = json.loads((self.d / "out/background_share.json").read_text())
        self.assertEqual((got["background_over_signal"], got["background_events"], got["signal_events"]), (1.3 / 6.5, 2, 2))
        edges = [self.ev[f"edges_{i}"] for i in range(5)]

        def ref(rows, w, ok):
            return sum(x for r, x, o in zip(rows.tolist(), w, ok, strict=True) if o and 3 <= r[4] < 100 and all(e[0] <= v < e[-1] for v, e in zip(r[:4], edges)))
        self.assertEqual(got["background_over_signal"], ref(self.bk["bkg_reco"], self.bk["bkg_w"], [True] * len(self.bk["bkg_w"])) / ref(self.ev["MCreco"], self.ev["w_reco"], self.ev["pass_reco"]))
        with self.assertRaises(FileExistsError):
            BS.main([str(self.d)])

    def test_a_data_column_cannot_be_read(self):
        self.assertFalse({"measured", "measured_weights"} & {*BS.EVENTS, *BS.BKG})
        for k in ("measured", "measured_weights"):
            with mock.patch.object(BS, "EVENTS", (*BS.EVENTS, k)), self.assertRaises(ValueError):    # the poison works
                BS.main([str(self.d)])

    def test_what_stops_it(self):
        def stops(ev=None, bk=None, pin=True):
            np.savez(self.d / "of_inputs_5d_v2.npz", **{**self.ev, **(ev or {})})
            np.savez(self.d / "bkg_dump.npz", **{**self.bk, **(bk or {})})
            if pin:
                self.pin()
            with self.assertRaises(SystemExit) as e:
                BS.main([str(self.d)])
            self.assertFalse((self.d / "out/background_share.json").exists())
            return str(e.exception)
        self.assertIn("pinned", stops({"w_reco": self.ev["w_reco"] * 2}, pin=False))
        self.assertIn("grid", stops({"edges_4": np.array([0, 1.1, 1.4, 1.8, 2.2, 2.9, 100])}))
        self.assertIn("grid", stops({"edges_3": self.ev["edges_3"][1:]}))
        self.assertIn("finite", stops({"w_reco": np.full(len(self.ev["w_reco"]), np.nan)}))
        self.assertIn("no event", stops(bk={"bkg_reco": self.bk["bkg_reco"] * 0}))
        self.assertIn("one row per event", stops(bk={"bkg_w": self.bk["bkg_w"][1:]}))
        self.assertIn("not positive", stops({"w_reco": -self.ev["w_reco"]}))


class Rules(unittest.TestCase):
    def test_the_readme_names_the_rules_on_this_tree(self):
        rules = "docs/orchestration/state/v2-20261130/purity139-20261222/RULES.md"
        text = (PKG / "README.md").read_text()
        self.assertIn(f"`{rules}`, sha256 `{sha(MK.S.REPO / rules)}`", text)


class Integrals(unittest.TestCase):
    def test_the_list_is_the_135_comparisons(self):
        """Every quantity that the 135 MeV comparison (C7) names is in the list."""
        names = [ln for ln in (PKG / "integrals-153.txt").read_text().splitlines() if not ln.startswith("#")]
        c7 = json.loads((MK.STATE / "s5n/stage1/dev_receipt.json").read_text())["controls"]["C7"]
        self.assertEqual((len(names), sum(n.startswith("J") for n in names)), (153, 109))
        self.assertLessEqual({x["name"] for x in c7["largest"]} | set(c7["high_W_rel_diff_pct"]), set(names))


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.pkg, self.root = self.d / "ps", self.d / "pkg", self.d / "root"
        for x in (self.ps, self.pkg, self.root):
            x.mkdir()
        sc = "echo \"JobId=777 JobName=purity139 Account=${T_ACC:-m5425} TimeLimit=01:00:00 QOS=${T_QOS:-regular_1} NumNodes=1-1 JobState=PENDING Reason=JobHeldUser x\""
        for n, b in {"squeue": 'printf "x" >> "$T/sq"; [ "$(wc -c < "$T/sq")" -lt "${SQ_FROM:-1}" ] || printf "%s" "${SQ:-}"',
                     # SIG=hash: TERM reaches the login script while the inputs are hashed; SIG=sbatch: while sbatch runs
                     "sha256sum": '[[ "${SIG:-}" != hash || "$*" != *INPUTS* ]] || kill -TERM "$(cat "$T/pid")"; exec /usr/bin/sha256sum "$@"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ "${SIG:-}" != sbatch ] || kill -TERM "$(cat "$T/pid")"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {sc}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "srun": 'echo "start $*" >> "$T/srun"; while [[ $1 == --* ]]; do [[ $1 == --cpus-per-task=* ]] && export SLURM_CPUS_PER_TASK=${1#*=}; shift; done; "$@"; r=$?; '
                             'echo end >> "$T/srun"; exit "$r"',
                     "sleep": "exec /usr/bin/sleep 0.2", "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "python3": f'case "$*" in *mnv_guarded_run.py*) exec {sys.executable} -B {PKG}/tests/fake_driver.py "$@" ;; '
                                f'*"numpy, lightgbm, ROOT"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 lightgbm 4.6.0}}"; exit "${{NOLIB:-0}}" ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        for f in ("check_purity139.py", "background_share.py"):
            shutil.copy(PKG / f, self.pkg)
        share_files(self.root)
        self.gen = {n: (PKG / n).read_bytes() for n in ("tasks-139.tsv", "cone.txt", "code.sha256", "submit_tail.sh")}
        for f, *ed in (("submit_head.sh", (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={MK.S.REPO}\n")),
                       ("job.sh", ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))):
            self.gen[f] = subst((PKG / f).read_text(), *ed).encode()
        self.gen["INPUTS-P139.sha256"] = "".join(f"{sha(self.root / n)}  {self.root / n}\n" for n in ("of_inputs_5d_v2.npz", "bkg_dump.npz")).encode()

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-c", 'echo $$ > "$T/pid"; exec bash -s "$@"', "x", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(self.gen, self.pkg).decode()
        return self.sh(subst(src, *edit), "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^purity139-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def job(self, pw, **env):
        return self.sh((pw / "job.sh").read_text(), str(pw), **{"SLURM_JOB_ID": "777", "BKG_SHA": sha(self.root / "bkg_dump.npz"), **env})

    def fetch(self, pw):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name)

    def test_submit_job_and_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw = self.pw()
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for w in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 01:00:00", "-J purity139", "--exclusive", "--no-requeue", f"{pw}/job.sh {pw}"):
            self.assertIn(w, c[0])
        self.assertIn("777|purity139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual(r.stdout.count(": OK\n"), 2)
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 700)
        r = self.job(pw)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertIn("PRODUCTS 14 of 14 pass\nBACKGROUND-SHARE pass\nPURITY139 rc=0 ", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^TASK \S+ rc=0 seconds=\d+$", r.stdout)), 14)
        log, at_once, most = (self.d / "srun").read_text().splitlines(), 0, 0
        for ln in log:
            at_once += 1 if ln.startswith("start") else -1
            most = max(most, at_once)
            self.assertTrue(ln == "end" or ln.startswith("start --exact --nodes=1 --ntasks=1 --cpus-per-task=32 --mem=56G bash "), ln)
        self.assertEqual((len(log), most), (28, 8))
        self.assertNotRegex(r.stdout, r"EXTRA|BAD|0\.123456|total_xsec|0\.2|background_over")
        self.assertEqual(json.loads((pw / "out/background_share.json").read_text())["background_over_signal"], 0.2)
        self.assertEqual(len((pw / "products.sha256").read_text().splitlines()), 14)
        for s in range(73001, 73005):                    # the same signal draw with and without background, from the real sampling code
            a, b = (self.record(pw / f"out/{k}/{k}_s{s}.npz") for k in ("bkg", "nobkg"))
            self.assertEqual([x["experiment"]["pseudo_signal_events"] for x in (a, b)], [a["experiment"]["pseudo_signal_events"]] * 2)
            self.assertEqual((a["experiment"]["n_half_a"], b["experiment"]["pseudo_background_events"]), (b["experiment"]["n_half_a"], 0))
            self.assertGreater(a["experiment"]["pseudo_background_events"], 0)
        # the data driver prints its total cross section; neither the job's log nor the fetch may carry it
        self.assertIn("total_xsec", (pw / "logs/task-data.out").read_text())
        (pw / "logs/job-777.out").write_text(r.stdout)
        (pw / "logs/job-777.err").write_text("")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-800:])
        self.assertNotRegex(r.stdout, r"0\.123456|total_xsec|last lines|background_over")
        self.assertIn(f"== SHARE out/background_share.json sha256={sha(pw / 'out/background_share.json')}\n", r.stdout)
        self.assertEqual(r.stdout.count(".npz\n"), 14 * 2)
        r = self.submit()                                # the job has ended, so only its folder can stop a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 2), r.stdout[-600:])
        self.pw()

    def record(self, p):
        with np.load(p) as z:
            return json.loads(str(z["meta"]))

    def test_what_the_job_reports_when_something_is_wrong(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()

        def reset():
            for x in ("tmp", "status", "inventory", "out"):
                shutil.rmtree(pw / x)
            (pw / "products.sha256").unlink(missing_ok=True)
        for env, rc, words in (({"CHANGE": "fail:bkg_s73005"}, 1, ["TASK bkg_s73005 rc=7 ", "BAD out/bkg/bkg_s73005.npz task=bkg_s73005: missing", "PRODUCTS 13 of 14 pass"]),
                               ({"CHANGE": "nan:data"}, 3, ["BAD out/data/data.npz task=data: its xsec_flat is not finite", "PRODUCTS 13 of 14 pass"]),
                               ({"CHANGE": "zero:bkg_s73009"}, 3, ["task=bkg_s73009: its xsec_flat has a negative cell or is zero everywhere", "PRODUCTS 13 of 14 pass"]),
                               ({"CHANGE": "events:nobkg_s73002"}, 3, ["task=nobkg_s73002: its signal count differs", "PRODUCTS 13 of 14 pass"]),
                               ({"CHANGE": "code:bkg_s73001"}, 9, ["STOP the code copy is not clean", "PURITY139 rc=9"]),
                               ({"CHANGE": "otherbkg"}, 1, ["TASK data rc=0 ", "TASK nobkg_s73001 rc=4 ", "PRODUCTS 1 of 14 pass"]),
                               ({"BKG_SHA": "0" * 64}, 3, ["its record's bkg_dump_sha256 is not", "PRODUCTS 1 of 14 pass"])):
            with self.subTest(env):
                r = self.job(pw, **env)
                self.assertEqual(r.returncode, rc, r.stdout[-2500:] + r.stderr[-800:])
                for w in words:
                    self.assertIn(w, r.stdout)
                if env.get("CHANGE", "").startswith("fail"):
                    f = self.fetch(pw)
                    self.assertIn("bkg_s73005, last lines of its error output\nmade-up failure\n", f.stdout)
                if env.get("CHANGE", "").startswith("code"):
                    subprocess.run([GIT, "-C", str(pw / "code"), "checkout", "-q", "--", "nd-unfolding/xsec_nd.py"], check=True)
                reset()
        # the share fails; the fits' verdicts and the exit status stay
        r = self.sh((pw / "job.sh").read_text().replace("background_share.py \"$PW\"", "background_share.py /nowhere"), str(pw), SLURM_JOB_ID="777", BKG_SHA=sha(self.root / "bkg_dump.npz"))
        self.assertEqual((r.returncode, "PRODUCTS 14 of 14 pass\nBACKGROUND-SHARE fail\nPURITY139 rc=0 " in r.stdout), (0, True), r.stdout[-900:] + r.stderr[-500:])
        self.assertRegex(self.fetch(pw).stdout, r"== SHARE out/background_share.json missing\n(.*\n)*FileNotFoundError")
        reset()
        for env in ({"NOCONDA": "1"}, {"NOLIB": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "TASK" in r.stdout), (2, False))
            reset()
        with (pw / "code/nd-unfolding/s5c_pseudo.py").open("a") as f:
            f.write("#\n")
        r = self.job(pw)
        self.assertEqual((r.returncode, "not clean" in r.stdout, "TASK" in r.stdout), (2, True, False))

    def test_a_product_that_names_other_code_or_settings_fails(self):
        rows = CK.expected(MK.tasks()[0].replace("@PW@", str(self.d)), "b" * 64)
        code = {Path(f).name: h for h, f in (ln.split("  ") for ln in (PKG / "code.sha256").read_text().splitlines())}
        n = int(np.prod(CK.GRID))
        for (_, p, want), files, wrong in (
                (rows[12], ("s5c_pseudo.py", "s5c_unfold.py"), {"bkg_dump_sha256": "0", "split_key": 1004, "pseudo_seed": 4, "no_background": False, "truth": "eavail_tilt",
                                                               "amplitude": 0.2}),
                (rows[13], ("s5c_unfold.py", "omnifold_nn_core.py"), {"permute_seed": 1})):
            good = dict(want, code_sha256={f: code[f] for f in files}, experiment={"pseudo_signal_events": 5.0, "pseudo_background_events": 0.0})
            p.parent.mkdir(parents=True)

            def verdict(meta, x=np.ones(n), shape=CK.GRID, true=np.ones(n)):
                np.savez(p, xsec_flat=x, xtrue_flat=true, shape=np.array(shape), meta=json.dumps(meta))
                return CK.problem(p, want, code)
            self.assertIsNone(verdict(good))
            for k, v in {"input_npz_sha256": "0", "threads": 16, "iters": 4, "estimator_seed": 43, "config": "production", "schema": "x", **wrong}.items():
                self.assertIn(f"record's {k} is not", verdict(dict(good, **{k: v})))
                self.assertIn(f"record's {k} is not", verdict({a: b for a, b in good.items() if a != k}))
            for f in files:
                self.assertIn("other code", verdict(dict(good, code_sha256=dict(good["code_sha256"], **{f: "0" * 64}))))
                self.assertIn("other code", verdict(dict(good, code_sha256={a: b for a, b in good["code_sha256"].items() if a != f})))
            self.assertIn("finite", verdict(good, x=np.ones(n - 1)))
            self.assertIn("grid", verdict(good, shape=(16, 14, 7, 7, 6)))
            bad = np.where(np.arange(n) == 5, np.nan, 1.0)
            self.assertIn("xsec_flat", verdict(good, x=bad))
            for x in (np.zeros(n), np.where(np.arange(n) == 5, -1.0, 1.0)):
                self.assertIn("negative cell or is zero", verdict(good, x=x))
            if "pseudo_seed" in want:
                self.assertIn("xtrue_flat has a negative", verdict(good, true=np.zeros(n)))
                for s, b in ((0.0, 0.0), (5.0, 1.0)):
                    self.assertIn("pseudo-data", verdict(dict(good, experiment={"pseudo_signal_events": s, "pseudo_background_events": b})))
            self.assertIn("extra_params", verdict(dict(good, extra_params={})))
        _, p, want = rows[0]
        p.parent.mkdir(parents=True)
        np.savez(p, xsec_flat=np.ones(n), xtrue_flat=bad, shape=np.array(CK.GRID), meta="{}")
        self.assertIn("xtrue_flat", CK.problem(p, want, code))

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 purity139 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
                 ({"USED": "10099"}, "half the m5425 balance"), ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")]
        for env, why in cases:
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_changed_input_code_tag_or_cap_stops_before_any_job(self):
        b = (self.root / "bkg_dump.npz").read_bytes()
        (self.root / "bkg_dump.npz").write_text("c")
        r = self.submit()
        self.assertEqual((r.returncode, "not the pinned file" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        self.clear()
        (self.root / "bkg_dump.npz").write_bytes(b)
        for edit, why in ((("INODE_CAP=700 ", "INODE_CAP=100 "), "over 100"), (("TAG=producer-abdc88c5-ki113", "TAG=no-such-tag"), "has no tag")):
            r = self.submit(edit=[edit])
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        self.gen["code.sha256"] = self.gen["code.sha256"].replace(b"8ebe0277", b"8ebe0278")
        r = self.submit()
        self.assertEqual((r.returncode, "not the pinned one" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env in ({"T_ACC": "m3246"}, {"T_QOS": "debug"}, {"REL": "1"}):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel 777", False), r.stdout[-600:])
            self.clear()

    def test_a_signal_stops_it_and_leaves_no_job(self):
        r = self.submit(SIG="hash")
        self.assertEqual((r.returncode, "STOP signal" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        self.clear()
        r = self.submit(SIG="sbatch")
        self.assertEqual((r.returncode, "STOP signal" in r.stdout, len(self.calls()), self.calls()[-1]), (2, True, 2, "scancel 777"), r.stdout[-600:])

    def test_a_job_that_appears_during_the_checks_stops_it(self):
        r = self.submit(SQ="5 purity139 PENDING\n", SQ_FROM="2")
        self.assertEqual((r.returncode, "was submitted meanwhile" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])

    def test_a_job_that_sbatch_did_not_number_is_cancelled_by_name(self):
        for env in ({"SBFAIL": "1"}, {"SBOUT": "x"}):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel -u josephrb -n purity139", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "purity139-20261222T010203Z"), ("fetch", "tunes139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_purity139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_head.sh", "submit_tail.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))


class Launcher(unittest.TestCase):
    NAME = "connect_purity139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("purity139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        pw = "purity139-20261222T010203Z"
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "gencmp139" + pw[8:]), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), ("fetch purity139-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
