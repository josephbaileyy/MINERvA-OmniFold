"""Tests of small139-20261222 (local; no NERSC, no ROOT, no real event; needs numpy and the tag producer-abdc88c5-ki113).
    python3 -B tests/test_small139.py [-v]

The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository at the producer
commit. The job then runs from the files it wrote: the real drivers of that commit, with only the inputs and the fit replaced
(fake_driver.py), so the names and records that check139.py reads are the drivers' own."""
import hashlib
import importlib.util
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


MK = load("mk_small139", PKG / "mk_small139.py")
CK = load("check139", PKG / "check139.py")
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
    def test_only_the_allowed_arguments_change(self):
        lines, diff = MK.tasks()
        new = [ln.split("\t") for ln in lines.splitlines()]
        num, clo = MK.rows(MK.NUM), MK.rows(MK.CLO)
        old = [num[1], num[2], num[3], num[0], *clo[0:8], *clo[12:16]]
        self.assertEqual(len(new), 16)
        for o in old:                                    # the protected old input paths are not repeated here
            for k in ("--npz", "--bkg"):
                self.assertNotIn(o[o.index(k) + 1], diff + lines)
        for o, n in zip(old, new, strict=True):
            self.assertEqual((len(o), o[1]), (len(n), n[1]))
            ch = {o[i - 1] if not o[i].startswith("--") else o[i].split("=")[0] for i in range(2, len(o)) if o[i] != n[i]}
            extra = {"--pairs"} if n[0] == "ctrl_central" else {"--pseudo-seeds"} if o[1] == "s5e_candidate.py" else set()
            self.assertEqual(ch, {"--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--out"} | extra, n[0])

    def test_the_products_are_the_81_asked_for(self):
        rows = CK.expected(MK.tasks()[0])
        self.assertEqual((len(rows), len({p for _, p, _ in rows})), (81, 81))
        self.assertEqual({w["jitter_seed"] for n, _, w in rows if n.startswith("n1_data")}, set(range(1, 21)))
        for truth, amp, a, b in (("nominal", 0.0, 816000, 816040), ("q3_given_eavail_w", 0.3, 817000, 817020)):
            self.assertEqual({w["pseudo_seed"] for _, _, w in rows if (w.get("truth"), w.get("amplitude")) == (truth, amp)}, set(range(a, b)))

    def test_a_used_or_foreign_seed_stops(self):
        self.assertGreater(MK.seeds_unused(), 1000)
        for s in (800000, 804010, 820000):
            with mock.patch.dict(MK.SEEDS, {"nominal": (800000, s, 40)}), self.assertRaises(SystemExit):
                MK.seeds_unused()

    def test_the_inputs_are_v2s(self):
        """The central's committed check names the same two inputs and the same central product."""
        text = (MK.ENS / "central139-20261222/check-20261222.txt").read_text()
        npz, bkg, cen = MK.pins().values()
        self.assertIn(f"main: r1 read exactly the two setA139 inputs, at their pins: {npz[:8]} {bkg[:8]}\n", text)
        self.assertIn(f"{cen}  main/r1/product/data_b-_j-.npz\n", text)


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.pkg, self.root = self.d / "ps", self.d / "pkg", self.d / "root"
        for x in (self.ps, self.pkg, self.root):
            x.mkdir()
        sc = "echo \"JobId=777 JobName=small139 Account=${T_ACC:-m5425} TimeLimit=02:30:00 QOS=${T_QOS:-regular_1} NumNodes=1-1 JobState=PENDING Reason=JobHeldUser x\""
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
        for f in ("submit_head.sh", "submit_tail.sh", "check139.py"):
            shutil.copy(PKG / f, self.pkg)
        for f, *ed in (("submit_head.sh", (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={MK.REPO}\n")),
                       ("job.sh", ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))):
            (self.pkg / f).write_text(subst((PKG / f).read_text(), *ed))
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0), shape=np.array([2, 3]))
        (self.root / "npz").write_text("a")
        (self.root / "bkg").write_text("b")
        self.gen = {n: (PKG / n).read_bytes() for n in ("tasks-139.tsv", "cone.txt", "code.sha256")}
        self.gen["INPUTS-S139.sha256"] = "".join(f"{sha(self.root / n)}  {self.root / n}\n" for n in ("npz", "bkg", "data_b-_j-.npz")).encode()

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        with mock.patch.object(MK, "HERE", self.pkg):
            src = MK.submit(self.gen).decode()
        return self.sh(subst(src, *edit), "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^small139-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def job(self, pw, **env):
        return self.sh((pw / "job.sh").read_text(), str(pw), SLURM_JOB_ID="777", **env)

    def fetch(self, pw):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name)

    def test_submit_job_and_fetch(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw = self.pw()
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for w in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 02:30:00", "-J small139", f"{pw}/job.sh {pw}"):
            self.assertIn(w, c[0])
        self.assertIn("777|small139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual(r.stdout.count(": OK\n"), 3)
        self.assertLess(int(re.search(r"clone files=(\d+)", r.stdout).group(1)), 700)
        r = self.job(pw)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertIn("PRODUCTS 81 of 81 pass\nCONTROL equal to v2's central in every cell\nSMALL139 rc=0 ", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^TASK \S+ rc=0 seconds=\d+$", r.stdout)), 16)
        self.assertNotRegex(r.stdout, r"EXTRA|BAD|0\.123456|0\.654321")
        self.assertEqual(len((pw / "products.sha256").read_text().splitlines()), 81)
        # the refinement numbers exist in the closure steps' own output; the fetch must not carry them
        self.assertIn("0.123456", (pw / "logs/task-aN_s816000.out").read_text())
        (pw / "logs/job-777.out").write_text(r.stdout)
        (pw / "logs/job-777.err").write_text("")
        r = self.fetch(pw)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-800:])
        self.assertNotRegex(r.stdout, r"0\.123456|0\.654321|last lines")
        self.assertEqual(r.stdout.count(".npz\n"), 81 * 2)
        r = self.submit()                                # the job has ended, so only its folder can stop a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 2), r.stdout[-600:])
        self.pw()

    def test_what_the_job_reports_when_something_is_wrong(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for change, rc, words in (("fail:aN_s816005", 1, ["TASK aN_s816005 rc=7 ", "PRODUCTS 76 of 81 pass"]),
                                  ("nan:n1_data_jit1", 3, ["not finite", "PRODUCTS 74 of 81 pass"]),
                                  ("control", 0, ["PRODUCTS 81 of 81 pass", "CONTROL differs from v2's central in 5 of 6 cells, largest relative difference 1.000e-09"])):
            with self.subTest(change):
                r = self.job(pw, CHANGE=change)
                self.assertEqual(r.returncode, rc, r.stdout[-2500:] + r.stderr[-800:])
                for w in words:
                    self.assertIn(w, r.stdout)
                if change.startswith("fail"):
                    f = self.fetch(pw)
                    self.assertIn("aN_s816005, last lines of its error output\nmade-up failure\n", f.stdout)
                for x in ("tmp", "status", "inventory", "out"):
                    shutil.rmtree(pw / x)
                (pw / "products.sha256").unlink()
        for env in ({"NOCONDA": "1"}, {"NOLIB": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "TASK" in r.stdout), (2, False))
            for x in ("tmp", "status", "inventory", "out"):
                shutil.rmtree(pw / x)
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0) + 1, shape=np.array([2, 3]))
        r = self.job(pw)
        self.assertEqual((r.returncode, "BAD v2's central is not the pinned file" in r.stdout, "CONTROL not compared" in r.stdout), (3, True, True), r.stdout[-900:])
        for x in ("tmp", "status", "inventory", "out"):
            shutil.rmtree(pw / x)
        (pw / "products.sha256").unlink()
        with (pw / "code/nd-unfolding/s5n_pseudo.py").open("a") as f:
            f.write("#\n")
        r = self.job(pw)
        self.assertEqual((r.returncode, "not clean" in r.stdout, "TASK" in r.stdout), (2, True, False))

    def test_a_product_that_names_other_code_or_settings_fails(self):
        rows = CK.expected(MK.tasks()[0].replace("@PW@", str(self.d)))
        code = {Path(f).name: h for h, f in (ln.split("  ") for ln in (PKG / "code.sha256").read_text().splitlines())}
        _, p, want = rows[-1]
        import json
        good = dict(want, code_sha256={"candidate": "R", "candidate_refine_override": {}, "s5n_pseudo.py": code["s5n_pseudo.py"]})
        p.parent.mkdir(parents=True)

        def verdict(meta, x=(1.0, 2.0), shape=(2,), **more):
            np.savez(p, xsec_flat=np.array(x), shape=np.array(shape), meta=json.dumps(meta), **{"xtrue_flat": np.array([1.0, 2.0]), **more})
            return CK.problem(p, want, code, (2,))
        self.assertIsNone(verdict(good))
        for k, v in (("input_npz_sha256", "0"), ("bkg_dump_sha256", "0"), ("threads", 16), ("iters", 4), ("estimator_seed", 43), ("pseudo_seed", 802019),
                     ("truth", "nominal"), ("amplitude", 0.2)):
            self.assertIn(k, verdict(dict(good, **{k: v})))
        self.assertIn("candidate", verdict(dict(good, code_sha256=dict(good["code_sha256"], candidate="B0"))))
        self.assertIn("other code", verdict(dict(good, code_sha256=dict(good["code_sha256"], **{"s5n_pseudo.py": "0" * 64}))))
        self.assertIn("finite", verdict(good, (1.0,)))
        self.assertIn("xtrue_flat", verdict(good, xtrue_flat=np.array([1.0, np.nan])))
        self.assertIn("not v2's central's", verdict(good, shape=(1, 2)))
        np.savez(p, xsec_flat=np.array([1.0, 2.0]), shape=np.array([2]), meta=json.dumps(good))
        with self.assertRaises(KeyError):                # main() reports it as unreadable
            CK.problem(p, want, code, (2,))

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 small139 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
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
        (self.root / "bkg").write_text("b")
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

    def test_a_job_that_sbatch_did_not_number_is_cancelled_by_name(self):
        for env in ({"SBFAIL": "1"}, {"SBOUT": "x"}):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel -u josephrb -n small139", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "small139-20261222T010203Z"), ("fetch", "tunes139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_small139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_head.sh", "submit_tail.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))


class Launcher(unittest.TestCase):
    NAME = "connect_small139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("small139-")).resolve()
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
        pw = "small139-20261222T010203Z"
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
        for mode, f in (("submit", "submit_remote.sh"), ("fetch small139-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
