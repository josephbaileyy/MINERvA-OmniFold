"""Tests of truew139's launch package. Local: no NERSC, no LightGBM, no real event, no closed file.

    nice -n 19 python3 -B tests/test_truew139.py [-v]        (needs numpy and scipy; about a minute)

The login script runs for real on a made-up scratch folder, with fake_slurm.py and a real sparse clone of this repository at commit C. The jobs then run from
the files it wrote: the real program from that clone, on test_t3p139.py's made-up events (made_up_run.py). The results step and the unpacking follow on what the jobs made."""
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

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path[:0] = [str(HERE), str(PKG), str(REPO / "nd-unfolding/tier3"), str(REPO / "docs/orchestration/fleet-power")]
import fake_slurm as SL  # noqa: E402
import fleet_test_support as fts  # noqa: E402
import mk_truew as MK  # noqa: E402

_spec = importlib.util.spec_from_file_location("test_t3p139", REPO / "nd-unfolding/tier3/test_t3p139.py")
TP = importlib.util.module_from_spec(_spec)   # its made-up events and closed files; its program is this repository's
sys.modules["test_t3p139"] = TP
_spec.loader.exec_module(TP)

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
NAMES = ["truew139_first", "truew139_tilt", "truew139_splits"]
OLD = 10**18
MADE = {}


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


def made_up():
    """The made-up inputs and closed files, and the program's constants for them; built once."""
    if not MADE:
        m = TP.made_up()
        pairs = m.d / "pairs"
        sums = TP.closed_files(m, pairs)
        with m.settings():
            MADE["settings"] = {**{k: list(getattr(TP.N, k)) for k in ("EVENTS", "BACKGROUND", "BANK_CV")}, "HYBRID": TP.N.HYBRID, "HYBRID_ARRAY": TP.N.HYBRID_ARRAY,
                                "CODE_PINS": TP.N.CODE_PINS, "PAIRS": sums, "stubs": str(TP.ROOT / "stubs")}
        cv = m.d / "bank_v2"
        cv.mkdir()
        shutil.copy(m.cv, cv / "cv.npz")
        MADE["settings"]["BANK_CV"][0] = str(cv / "cv.npz")
        MADE["pairs"] = pairs
        MADE["inputs"] = [(h, p) for p, h in (MADE["settings"][k] for k in ("EVENTS", "BACKGROUND", "BANK_CV"))] + [(h, str(pairs / f"pair_gibuu_cv_half_s{s}.npz")) for s, h in sums.items()]
    return MADE


class Remote(unittest.TestCase):
    def setUp(self):
        self.m = made_up()
        self.d = Path(tempfile.mkdtemp(prefix="truew139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.pkg = self.d / "ps", self.d / "pkg"
        self.ps.mkdir()
        self.pkg.mkdir()
        (self.d / "settings.json").write_text(json.dumps(self.m["settings"]))
        for n, b in {"iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "srun": 'while [[ $1 == --* ]]; do shift; done; exec "$@"', "sleep": "exec /usr/bin/sleep 0.1",
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "python3": f'case "$*" in *t3p139_probe.py*) shift; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; exec {sys.executable} -B {HERE}/made_up_run.py "$@" ;; '
                                f'*"numpy, lightgbm, ROOT"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 lightgbm 4.6.0}}"; exit "${{NOLIB:-0}}" ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        for n in ("sbatch", "scontrol", "squeue", "scancel", "sacct"):
            shutil.copy(HERE / "fake_slurm.py", self.d / "bin" / n)
            (self.d / "bin" / n).chmod(0o755)
        for f in ("submit_tail.sh", "sums139.py", "fetch_remote.sh", "results_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        for f, *ed in (("submit_head.sh", (f"\nP={P}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={REPO}\n"),
                        ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n")),
                       ("job.sh", ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), ("\nLANES=8\n", "\nLANES=1\n"), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        (f"\nPAIRS={P}/joint139setup-20261224T001458Z/run/pairs/gibuu_cv-half ", f"\nPAIRS={self.m['pairs']} "),
                        ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n"))):
            (self.pkg / f).write_text(subst((PKG / f).read_text(), *ed))
        shutil.copy(PKG.parent / "tasks-truew139.tsv", self.d)
        self.gen = {"INPUTS-T139.sha256": "".join(f"{h}  {p}\n" for h, p in self.m["inputs"]).encode(), "code.sha256": MK.code()}
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)}

    def sh(self, src, *argv, text=True, **env):
        return subprocess.run(["bash", "-s", *argv], input=src if text else src.encode(), capture_output=True, text=text, timeout=300, env={**self.env, **env})

    def submit(self, *edit, **env):
        with mock.patch.object(MK, "HERE", self.pkg):
            src = MK.submit(self.gen).decode()
        return self.sh(subst(src, *edit), "submit", **env)

    def states(self):
        with mock.patch.object(SL, "T", self.d):
            return {x["name"]: x["state"] for x in SL.jobs().values()}

    def queue(self, **env):
        with mock.patch.object(SL, "T", self.d):
            return SL.run_queue({**self.env, **env})

    def calls(self, *which):
        p = self.d / "calls"
        return [c for c in (p.read_text().splitlines() if p.exists() else []) if c.split()[0] in which]

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^truew139-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        for n in ("calls", "jobs.json"):
            (self.d / n).unlink(missing_ok=True)

    def remote(self, name, *argv, text=True):
        return self.sh(subst((PKG / name).read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), *argv, text=text)

    def log(self, pw, part):
        f, = pw.glob(f"logs/job-{part}-*.out")
        return f.read_text()

    def test_the_whole_way(self):
        for _, p in self.m["inputs"]:   # an access time that a normal read would move
            os.utime(p, ns=(OLD, os.stat(p).st_mtime_ns))
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw = self.pw()
        self.assertEqual(r.stdout.count(": OK\n"), 8)
        self.assertRegex(r.stdout, r"701\|truew139_first\|PENDING\n702\|truew139_tilt\|PENDING\n703\|truew139_splits\|PENDING\nSUBMITTED jobs=701,702,703 PW=")
        files = int(re.search(r"clone files=(\d+)", r.stdout).group(1))
        self.assertLess(files, 200)
        c = self.calls("sbatch", "scontrol", "scancel")
        self.assertEqual([x.split()[0] for x in c[:3]], ["sbatch"] * 3)
        self.assertEqual([x for x in c if "release" in x], c[-3:])                       # all three are read back before the first release
        self.assertEqual([x.split()[-1] for x in c[-3:]], ["702", "703", "701"])
        for x, part, limit in zip(c, ("first", "tilt", "splits"), ("02:15:00", "02:00:00", "04:00:00"), strict=False):
            for w in ("--hold", "-A m5425", "-C cpu", "-N 1", "--no-requeue", "-q regular", f"-t {limit}", f"-J truew139_{part}", f"{pw}/job.sh {pw} {part}"):
                self.assertIn(w, x)
            self.assertEqual("--dependency=afterok:701 --kill-on-invalid-dep=yes" in x, part != "first")
        self.assertEqual(self.queue(), dict.fromkeys(NAMES, "COMPLETED"), self.log(pw, "first")[-2000:])
        said = {p: self.log(pw, p) for p in ("first", "tilt", "splits")}
        for p, n in (("first", 8), ("tilt", 8), ("splits", 20)):
            self.assertEqual(len(re.findall(r"(?m)^TASK t3p_\S+ rc=0 seconds=\d+$", said[p])), n)
            self.assertIn(f"TRUEW139 part={p} rc=0 ", said[p])
            rest = re.sub(r"(?m)^(part=.*|python 3.*|TASK .*|TRUEW139 .*|(pair|truth) ?\S+ equal|t3p_\S+ events with weight 0: \d+, C-ZERO ok)\n", "", said[p])
            self.assertEqual(rest, "")                                                  # names, times and answers, nothing else
            self.assertEqual((pw / f"logs/job-{p}-{dict(first=701, tilt=702, splits=703)[p]}.err").read_text(), "")
        self.assertEqual(len(re.findall(r"(?m)^pair_gibuu_cv_half_s\d+\.npz equal$", said["first"])), 5)
        self.assertEqual({os.stat(p).st_atime_ns for _, p in self.m["inputs"]}, {OLD})   # login step, 36 unfoldings and the comparison
        # fetch
        r = self.remote("fetch_remote.sh", "fetch", pw.name)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-800:])
        self.assertEqual((r.stdout.count(" rc=0 seconds="), "last lines" in r.stdout), (72, False))
        lists = [re.search(rf"== FILE products-{p}\.sha256 sha256=([0-9a-f]{{64}})", r.stdout).group(1) for p in ("first", "tilt", "splits")]
        self.assertEqual(lists, [sha(pw / f"products-{p}.sha256") for p in ("first", "tilt", "splits")])
        # results, and the unpacking at home
        out, code, said = self.results(pw, lists)
        self.assertEqual((code, said.count("\nOK ")), (0, 39), said[-600:])
        r = self.unpack(out, pw, lists)
        self.assertRegex(r.stdout, r"\APASS 39 files, ")
        for f in pw.glob("run/runs/*/*/*.npz"):
            self.assertEqual((out / "files" / pw.name / f.relative_to(pw)).read_bytes(), f.read_bytes())
        self.assertEqual(self.unpack(out, pw, lists).returncode, 2)                      # a second start stops
        self.refusals_of_the_results_step(pw, lists)
        # a second submit
        r = self.submit()
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls("sbatch"))), (2, True, 3), r.stdout[-600:])

    def results(self, pw, lists):
        r = self.remote("results_remote.sh", "results", pw.name, *lists, text=False)
        out = Path(tempfile.mkdtemp(dir=self.d))
        (out / "s.out").write_bytes(r.stdout)
        (out / "s.err").write_bytes(r.stderr)
        (out / "s-rc.txt").write_text(f"{r.returncode}\n")
        return out, r.returncode, r.stderr.decode()

    def unpack(self, out, pw, lists):
        return subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_truew.py"), str(out), pw.name, *lists], capture_output=True, text=True)

    def refusals_of_the_results_step(self, pw, lists):
        product = next(pw.glob("run/runs/MO/*/*.npz"))
        good = product.read_bytes()

        def nothing(why, use=lists):
            out, code, said = self.results(pw, use)
            self.assertEqual((code, (out / "s.out").read_bytes()), (3, b""), said)
            self.assertIn(why, said)
            r = self.unpack(out, pw, use)
            self.assertEqual((r.returncode, r.stdout, (out / "files").exists()), (2, "STOP the copy did not end well\n", False))
        nothing("is not the pinned list", [lists[0], "0" * 64, lists[2]])
        nothing("is not the pinned list", [lists[1], lists[0], lists[2]])
        product.write_bytes(good[:-1] + b"x")
        nothing("not the listed")
        product.unlink()
        nothing("does not hold exactly the listed files")
        product.symlink_to(self.d / "settings.json")
        nothing("not a regular file")
        product.unlink()
        product.write_bytes(good)
        (product.parent / "more.npz").touch()
        nothing("does not hold exactly the listed files")
        (product.parent / "more.npz").unlink()
        (pw / "status/tilt-passed").rename(pw / "status/kept")
        nothing("the job tilt has not passed")
        (pw / "status/kept").rename(pw / "status/tilt-passed")
        out, code, _ = self.results(pw, lists)
        self.assertEqual(code, 0)
        tar = (out / "s.out").read_bytes()
        for bad in (tar.rstrip(b"\0"), tar[:-10000], tar + b"x", tar.replace(good[:64], good[:63] + b"\0", 1)):
            (out / "s.out").write_bytes(bad)
            r = self.unpack(out, pw, lists)
            self.assertEqual((r.returncode, r.stdout[:5], (out / "files").exists()), (2, "STOP ", False))

    def test_the_first_job_does_not_pass_so_the_two_others_are_cancelled(self):
        """The director's first condition. Nothing waits forever, and nothing of the two others has run."""
        for change, words in (("fail:t3p_MW_A7_gibuu_s2170400", ["TASK t3p_MW_A7_gibuu_s2170400 rc=7 ", "NOT COMPARED"]),
                              ("pair:2170402", ["pair_gibuu_cv_half_s2170402.npz not equal\n", "pair_gibuu_cv_half_s2170403.npz equal\n", "STOP a control did not pass"]),
                              ("zero", ["C-ZERO above limit\n", "STOP a control did not pass"])):
            with self.subTest(change):
                self.assertEqual(self.submit().returncode, 0)
                pw = self.pw()
                self.assertEqual(self.queue(CHANGE=change), dict(zip(NAMES, ("FAILED", "CANCELLED", "CANCELLED"), strict=True)))
                said = self.log(pw, "first")
                for w in words:
                    self.assertIn(w, said)
                self.assertEqual((list(pw.glob("status/*-passed")), list(pw.glob("logs/job-[ts]*")), len(list(pw.glob("run/runs/*/*/*.npz"))) >= 7), ([], [], True))
                r = self.remote("fetch_remote.sh", "fetch", pw.name)                     # what the fetch shows then
                self.assertEqual(r.returncode, 0, r.stdout[-600:])
                self.assertEqual("t3p_MW_A7_gibuu_s2170400, last lines of its error output\nmade-up failure at line 12, <number> against -<number>, <number> and <number>\n" in r.stdout, change.startswith("fail"))
                self.assertNotIn("0.123456", r.stdout)
                for part in ("tilt", "splits"):                                          # and a job started by hand refuses
                    r = self.sh((pw / "job.sh").read_text(), str(pw), part)
                    self.assertEqual((r.returncode, "the first job has not passed" in r.stdout, "TASK" in r.stdout), (2, True, False))
                self.clear()

    def test_fake_slurm_leaves_a_job_waiting_without_the_flag(self):
        """Control: without --kill-on-invalid-dep=yes the stand-in shows the jobs waiting forever, so the test above can fail."""
        self.assertEqual(self.submit(("--dependency=\"afterok:${ID[first]}\" --kill-on-invalid-dep=yes)", "--dependency=\"afterok:${ID[first]}\")")).returncode, 0)
        self.assertEqual(self.queue(NOCONDA="1"), dict(zip(NAMES, ("FAILED", "PENDING", "PENDING"), strict=True)))

    def test_a_failure_from_the_first_sbatch_on_cancels_all(self):
        cases = ["sbatch truew139_first", "sbatch truew139_tilt", "sbatch truew139_splits", "number truew139_tilt", "account truew139_splits", "dep truew139_tilt",
                 "release truew139_tilt", "release truew139_first"]
        for fail in cases:
            with self.subTest(fail):
                r = self.submit(FAIL=fail)
                self.assertEqual((r.returncode, "SUBMITTED" in r.stdout), (2, False), r.stdout[-600:])
                self.assertIn("cancelled: squeue lists no truew139 job", r.stdout)
                self.assertEqual(set(self.states().values()) - {"CANCELLED"}, set())
                self.assertEqual(self.queue(), self.states())                            # nothing runs afterwards
                self.clear()

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 truew139_tilt PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
                 ({"USED": "10084"}, "half the m5425 balance"), ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")]
        for env, why in cases:
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls("sbatch"), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_wrong_input_code_file_or_cap_stops_before_any_job(self):
        def stops(why, *edit):
            r = self.submit(*edit)
            self.assertEqual((r.returncode, why in r.stdout, self.calls("sbatch")), (2, True, []), r.stdout[-600:])
            self.clear()
            return r.stdout
        good = dict(self.gen)
        for k in range(8):                                                               # each of the eight inputs
            rows = good["INPUTS-T139.sha256"].decode().splitlines(True)
            rows[k] = "0" * 64 + rows[k][64:]
            self.gen["INPUTS-T139.sha256"] = "".join(rows).encode()
            said = stops("not the pinned file")
            self.assertEqual((said.count(": OK\n"), said.count("NOT THE PINNED FILE")), (7, 1))
        self.gen["INPUTS-T139.sha256"] = "".join(good["INPUTS-T139.sha256"].decode().splitlines(True)[:7]).encode()
        stops("lists [7] files, not 8")
        self.gen = dict(good)
        stops("over 40", ("INODE_CAP=200 ", "INODE_CAP=40 "))
        stops("checkout", (f"\nC={MK.constant('submit_head.sh', 'C')}        # main with t3p139_probe.py\n", f"\nC={'0' * 40}\n"))
        self.gen["code.sha256"] = good["code.sha256"].replace(b"74a4ed69", b"74a4ed68")
        stops("not the pinned one")

    def test_what_stops_a_job_at_its_start(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()

        def stops(why, **env):
            r = self.sh((pw / "job.sh").read_text(), str(pw), "first", **env)
            self.assertEqual((r.returncode, why in r.stdout, "TASK" in r.stdout), (2, True, False), r.stdout[-600:])
            for x in ("tmp-first", "status"):
                shutil.rmtree(pw / x, ignore_errors=True)
        stops("STOP conda", NOCONDA="1")
        stops("does not import", NOLIB="1")
        stops("the environment is not", ENVV="python 3.11.14 numpy 1.26.4 lightgbm 4.7.0")
        (pw / "tasks-truew139.tsv").write_text("x\n")
        stops("a sent file changed")
        shutil.copy(self.d / "tasks-truew139.tsv", pw)
        with (pw / "code/nd-unfolding/s5n_pseudo.py").open("a") as f:
            f.write("#\n")
        stops("not clean")
        (pw / "status").mkdir()
        r = self.sh((pw / "job.sh").read_text(), str(pw), "first")
        self.assertEqual((r.returncode, "has already started" in r.stdout), (2, True))

    def test_fetch_and_results_refuse_other_names(self):
        name, h = "truew139-20261227T010203Z", "0" * 64
        for f, bad in (("fetch_remote.sh", [("fetch",), ("fetch", "../x"), ("submit", name), ("fetch", "small139" + name[8:])]),
                       ("results_remote.sh", [("results", name), ("results", name, h, h), ("results", "../x", h, h, h), ("results", name, h, h, "x"), ("fetch", name, h, h, h)])):
            for a in bad:
                self.assertEqual(self.sh((PKG / f).read_text(), *a).returncode, 2, a)


class AProgram(unittest.TestCase):
    def test_the_programs_own_tests(self):
        """nd-unfolding/tier3/test_t3p139.py, so that the hosted run of this package runs it too."""
        r = subprocess.run([sys.executable, "-B", str(REPO / "nd-unfolding/tier3/test_t3p139.py")], capture_output=True, text=True, timeout=250)
        self.assertRegex(r.stderr, r"Ran 36 tests in [0-9.]+s\n\nOK \(skipped=1\)\n\Z")


class Sums(unittest.TestCase):
    def test_answers_and_access_times(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for n in ("a", "b"):
                (d / n).write_text(n)
                os.utime(d / n, ns=(OLD, OLD))

            def run(*rows):
                (d / "list").write_text("".join(f"{h}  {d / n}\n" for h, n in rows))
                r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "sums139.py"), str(REPO / "nd-unfolding/joint139"), str(d / "list")], capture_output=True, text=True)
                return r.returncode, r.stdout.replace(f"{d}/", ""), r.stderr
            a, b = (hashlib.sha256(n.encode()).hexdigest() for n in "ab")
            self.assertEqual(run((a, "a"), (b, "b")), (0, "a: OK\nb: OK\n", ""))
            self.assertEqual(run((a, "a"), (a, "b")), (1, "a: OK\nb: NOT THE PINNED FILE\n", ""))
            self.assertEqual(run((a, "c"), (a, "a")), (1, "c: UNREADABLE (No such file or directory)\na: OK\n", ""))
            self.assertEqual(run()[0], 1)
            self.assertEqual({(d / n).stat().st_atime_ns for n in "ab"}, {OLD})


class Generated(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_truew.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nothing_deletes_and_only_the_pinned_files_are_named(self):
        own = {f: (PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "results_remote.sh", "submit_head.sh", "submit_tail.sh", "sums139.py")}
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod|unlink|rename|truncate)\b", "".join(own.values())))
        rows = [ln.split("  ") for ln in (PKG / "INPUTS-T139.sha256").read_text().splitlines()]
        self.assertEqual([p.rsplit("/", 1)[1] for _, p in rows], ["of_inputs_5d_v2.npz", "bkg_dump.npz", "cv.npz", *(f"pair_gibuu_cv_half_s{s}.npz" for s in range(2170400, 2170405))])
        self.assertTrue(all(p.startswith(f"{P}/") for _, p in rows))

    def test_the_limits_are_the_programs(self):
        tl = dict(re.findall(r"\[(\w+)\]=(\d\d:\d\d:00)", re.search(r"TL=\((.*)\)", (PKG / "submit_head.sh").read_text()).group(1)))
        self.assertEqual({k: int(v[:2]) + int(v[3:5]) / 60 for k, v in tl.items()}, TP.N.JOB_LIMIT_H)
        self.assertEqual(float(MK.constant("submit_head.sh", "NODE_H")), sum(TP.N.JOB_LIMIT_H.values()))


class Launcher(unittest.TestCase):
    NAME = "connect_truew139.sh"
    PW = "truew139-20261227T010203Z"
    RES = ("results", PW, "1" * 64, "2" * 64, "3" * 64)

    def setUp(self):
        self.d = Path(fts.mkdtemp("truew139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh", "results_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        self.closed = self.d / "home/closed"
        (self.d / "home").mkdir()
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out",
                         CLOSEDROOT=self.closed, STOPFILE=f"{self.d}/stop", CLOSED=f"{self.d}/closed.tsv", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        (self.d / "closed.tsv").write_text(f"must\t/x\nif-there\t{self.closed}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "df", 'echo "Filesystem 1024-blocks Used Available Capacity Mounted"; echo "x 1 1 ${FREE:-12000000} 1% /"')
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, why, *args, sha=None, token=TOKEN, **env):
        r = self.go(sha or self.sha, token, *args, **env)
        self.assertEqual((r.returncode, why in r.stdout), (rc, True), r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        steps = (("submit",), ("fetch", self.PW), self.RES)
        for a in steps:
            self.assertEqual(self.go(self.sha, TOKEN, *a, "--check-only").returncode, 0)
            self.refused(3, "the launcher is", *a, sha="0" * 64)
            self.refused(2, "not a cov2d ack token", *a, token="nope")
            self.refused(3, "no held cov2d window", *a, token="ACK-COV2D-T2")
            self.refused(4, "the NERSC cert has", *a, T_CERT="1000")
        for a in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "small139" + self.PW[8:]), ("debug",), self.RES[:4], (*self.RES, "x"),
                  ("results", "../x", *self.RES[2:]), (*self.RES[:4], "x"), ("results", self.PW + "\nls", *self.RES[2:])):
            self.refused(2, "REFUSED", *a)
        for make in (lambda p: p.write_text(""), lambda p: p.symlink_to("nowhere")):       # the stop file stops all three
            make(self.d / "stop")
            for a in steps:
                self.refused(3, "no new NERSC step", *a)
            (self.d / "stop").unlink()
        for f, a in (("submit_remote.sh", steps[0]), ("fetch_remote.sh", steps[1]), ("results_remote.sh", steps[2])):
            (self.pkg / f).write_text("changed\n")
            self.refused(3, "not the pinned", *a)

    def test_the_gates_of_results(self):
        for closed in ("", f"must\t{self.closed}-2\n", f"must\t{self.d}/home\n", f"# must\t{self.closed}\n", f"open\t{self.closed}\n"):
            (self.d / "closed.tsv").write_text(closed)
            self.refused(3, "is not on the closed list", *self.RES)
        (self.d / "closed.tsv").write_text(f"must\t{self.closed}\n")
        self.closed.symlink_to(self.d / "priv")
        self.refused(3, "is a link", *self.RES)
        self.closed.unlink()
        self.refused(3, "[11999999] KiB free", *self.RES, FREE="11999999")
        self.refused(3, "[many] KiB free", *self.RES, FREE="many")
        self.assertFalse(self.closed.exists())

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f, root in ((("submit",), "submit_remote.sh", self.d / "out"), (("fetch", self.PW), "fetch_remote.sh", self.d / "out"), (self.RES, "results_remote.sh", self.closed)):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode, T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {' '.join(mode)}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())
            out, = root.glob(f"{mode[0]}-*")
            self.assertEqual(((out / "s.out").read_text(), (out / "s-rc.txt").read_text(), "remote\n" in r.stdout), ("remote\n", "2\n", False))
            self.assertEqual((root.stat().st_mode | out.stat().st_mode) & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
