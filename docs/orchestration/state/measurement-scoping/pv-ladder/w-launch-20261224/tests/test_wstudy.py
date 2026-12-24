"""Tests of w-launch-20261224 (local; no NERSC, no real event; needs numpy).   python3 -B tests/test_wstudy.py [-v]

The submit script runs for real on a fake pscratch with stub Slurm commands, and the job then runs from the files it wrote. Whole runs
the real programs on made-up inputs through all 33 rows to the report (about a minute; needs LightGBM and scikit-learn, else skipped).
Remote and Launcher follow tunes139-20261222's tests."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[5]
sys.path[:0] = [str(PKG / "tests"), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402

spec = importlib.util.spec_from_file_location("mk_wstudy", PKG / "mk_wstudy.py")
MK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MK)
P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
PV = "nd-unfolding/pv-ladder"
# At NERSC the job runs below /pscratch, which preflight.py's path rule covers. No test can write there, so each fake pscratch has the
# rule's other mark in its path. Below a plain /tmp the rule never applied, and that hid a fault (24 December 2026).
RULED = "MINERvA-OmniFold-ps"
PLAN = json.loads((REPO / MK.PLAN).read_text())
ROWS = (PKG / "order.txt").read_text().split()
PREFLIGHT = 'python3 -B "$EXITW" preflight.py "$PW/repo" order.txt'
# srun's stand-in: notes start and end, then does what T_* says instead of the row
SRUN = r'''while [ "$1" != "$TIME_REAL" ]; do echo "$1" >> "$T/srun-args"; shift; done
a=("$@"); r=${a[${#a[@]}-3]}; echo "start $r" >> "$T/log"; echo "$*" >> "$T/cmds"
echo "	Maximum resident set size (kbytes): 1234" > "$4"
case " ${T_SLOW:-} " in *" $r "*) sleep 2 ;; *) sleep "${T_NAP:-0.02}" ;; esac
for x in ${T_SECS:-}; do [ "${x%=*}" != "$r" ] || sleep "${x#*=}"; done
rc=0; [ "$r" != "${T_BAD:-}" ] || rc=7
[ "$rc" -ne 0 ] || [ "$r" = "${T_NOPROD:-}" ] || echo x > "products/$r.npz"
echo "end $r" >> "$T/log"; exit "$rc"'''
# date's stand-in: with T_TICK, `date +%s` says T_TICK seconds for each finished row after the first four, whatever the machine's speed
DATE = r'''if [ -z "${T_TICK:-}" ] || [ "$*" != +%s ]; then exec /bin/date "$@"; fi
n=$(grep -c ^end "$T/log" 2> /dev/null); [ "${n:-0}" -gt 4 ] || n=4
echo $(( 1000000 + T_TICK * (n - 4) ))'''
ROOT_STUB = ("class _R:\n    def __getattr__(s, n): return s\n    def __call__(s, *a, **k): return s\n_r = _R()\n"
             "def __getattr__(n):\n    if n.startswith('__'): raise AttributeError(n)\n    return _r\n")


def like(r):
    """which of the first four rows stands for this one: with W, without W, rounding, closure or bump"""
    f = PLAN["runs"][r]
    return 2 if f["rounding_seed"] is not None else 3 if f["mode"] != "data" else 0 if f["features"] == "all" else 1


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps = self.d / RULED
        self.ps.mkdir()
        for n, b in {"squeue": "true", "sacct": "true", "iris": 'echo "m3246_g x y 10.0 100.0"', "lfs": 'echo "/pscratch 5 900000000 0"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo 777', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": 'echo "JobId=777 JobName=wstudy Account=${ACC:-m3246_g} TimeLimit=02:00:00 QOS=${Q:-gpu_regular} NumNodes=1 ${ST-JobState=PENDING} x"',
                     "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"', "srun": SRUN, "date": DATE}.items():
            fake_bin(self.d, n, b)
        self.pins = [ln.split("  ") for ln in (PKG / "INPUTS-WSTUDY.sha256").read_text().splitlines()]
        for _, p in self.pins:
            f = self.at(p)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")

    def at(self, p):
        return self.d / "root" / p[1:]

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "TIME_REAL": "/usr/bin/time", **env})

    def submit(self, **env):
        src = (PKG / "submit_remote.sh").read_text()
        head, rest = src.split("\nput ", 1)
        i = rest.rindex("@@END-OF-SENT-FILE@@")
        h2 = head.replace(f"P={P}\n", f"P={self.ps}\n")
        t2 = rest[i:].replace('  n=$((n + 1)); [ -f', f'  case "$p" in {self.ps}/*) ;; *) p={self.d}/root$p ;; esac\n  n=$((n + 1)); [ -f')
        self.assertTrue(h2 != head and t2 != rest[i:])
        return self.sh(h2 + "\nput " + rest[:i] + t2, "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^wstudy-\d{8}T\d{6}Z$")
        return got

    def job(self, pw, *edits, **env):
        src = (PKG / "job.sh").read_text()
        for a, b in ((r"\^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), (r"(?m)^ENVP=.*$", f"ENVP={sys.prefix}"),
                     (r"(?m)^CONDA=.*$", f"CONDA={self.d}/bin/conda"), (r"(?m)^STAGE=", f"STAGE={self.d}/root"),
                     (r"(?m)^LADDER=", f"LADDER={self.d}/root"), *edits):
            src, n = re.subn(a, lambda _: b, src)
            self.assertEqual(n, 1, a)
        return self.sh(src, str(pw), PATH=f"{self.d}/bin:{sys.prefix}/bin:{os.environ['PATH']}", **env)


class Package(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_wstudy.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "preflight.py"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod|git|unlink)\b", own))

    def test_the_job_links_each_pinned_input_where_the_programs_look(self):
        src = (PKG / "job.sh").read_text()
        const = dict(re.findall(r"(?m)^(STAGE|LADDER)=(\S+)$", src))
        self.assertEqual(const, {"STAGE": MK.STAGE, "LADDER": MK.LADDER})
        pinned = dict(ln.split("  ")[::-1] for ln in (PKG / "INPUTS-WSTUDY.sha256").read_text().splitlines())
        self.assertEqual(pinned, {p: PLAN["inputs"][k]["sha256"] for k, p in MK.AT.items()})

    def test_the_order_is_the_run_list_with_one_row_of_each_kind_first(self):
        self.assertEqual(sorted(ROWS), sorted(PLAN["runs"]))
        kinds = [(PLAN["runs"][r]["features"] == "all", PLAN["runs"][r]["mode"] == "data", PLAN["runs"][r]["rounding_seed"] is None) for r in ROWS]
        self.assertEqual(kinds[:4], [(True, True, True), (False, True, True), (True, True, False), (True, False, True)])

    def test_the_limits_agree(self):
        job, sub = (PKG / "job.sh").read_text(), (PKG / "submit_remote.sh").read_text()
        h, m, s = map(int, re.search(r"(?m)^TL=(\d\d):(\d\d):(\d\d); NODE_H=2\.0;", sub).groups())
        self.assertEqual(int(re.search(r"(?m)^LIMIT=(\d+)", job).group(1)), 3600 * h + 60 * m + s)
        self.assertEqual({PLAN["estimator"]["threads"]}, {int(x) for x in re.findall(r"-n1 -c (\d+)", job)})


class Preflight(unittest.TestCase):
    """preflight.py as the job starts it: through fs4_row_exit.py, beside repo/, in a folder that its path rule covers. Stand-ins for the
    programs, so that no LightGBM is needed"""

    def go(self, unfold="", order="a b"):
        d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, d)
        pw, other = d / RULED / "wstudy-x", d / "MINERvA-OmniFold/other"
        pv = pw / "repo" / PV
        pv.mkdir(parents=True)
        other.mkdir(parents=True)
        for n in ("foreign1", "foreign2"):
            (other / f"{n}.py").write_text("")
        shutil.copy(PKG / "preflight.py", pw)
        shutil.copy(REPO / MK.EXITW, pw / "repo" / MK.EXITW)
        (pv / "lightgbm.py").write_text("__version__ = '0'\n")
        (pv / "w_study_analyze.py").write_text("")
        (pv / "w_study_unfold.py").write_text(f"import sys, types\nOTHER = {str(other)!r}\ndef load():\n    print('2D loaded')\n{unfold}\n"
                                              "s5n_pseudo = types.SimpleNamespace(load_u2d=load)\n"
                                              "def load_plan(): return {'runs': {'a': 1, 'b': 2}}, 'sha'\n")
        (pw / "order.txt").write_text(order)
        return subprocess.run([sys.executable, "-B", str(pw / "repo" / MK.EXITW), "preflight.py", str(pw / "repo"), "order.txt"],
                              capture_output=True, text=True, cwd=pw)

    def test_it_passes_where_the_job_runs_it(self):
        r = self.go()
        self.assertEqual((r.returncode, r.stdout.split("\n")[0], r.stderr), (0, "2D loaded", ""))
        self.assertIn("preflight OK: 2 rows", r.stdout)

    def test_its_stops(self):
        r = self.go(unfold="    sys.path.append(OTHER); import foreign1, foreign2")
        self.assertEqual((r.returncode, r.stderr.count("STOP foreign"), r.stderr.count("STOP")), (1, 2, 2), r.stderr)
        self.assertNotIn("preflight OK", r.stdout)
        r = self.go(order="a a b")
        self.assertEqual((r.returncode, "STOP order.txt is not the run list" in r.stderr), (1, True))
        self.assertNotEqual(self.go(unfold="    raise ImportError('u2d')").returncode, 0)

    def test_modules_without_a_full_path_are_listed(self):
        r = self.go(unfold="    sys.modules['rel'] = types.SimpleNamespace(__file__='a/b.py'); sys.modules['num'] = types.SimpleNamespace(__file__=7)")
        self.assertEqual((r.returncode, r.stdout.count("no full path, not checked:")), (0, 2), r.stderr)

    def test_the_path_rule(self):
        spec = importlib.util.spec_from_file_location("preflight", PKG / "preflight.py")
        F = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(F)

        class Odd:
            def __getattr__(self, k):
                raise RuntimeError("asked ROOT")

        def names(**files):
            mods = {k: types.SimpleNamespace(__file__=v) for k, v in files.items()}
            return [[x.split()[0] for x in part] for part in
                    F.foreign(dict(mods, odd=Odd(), none=types.SimpleNamespace()), Path("/pscratch/u/w/repo"), Path("/global/env"), Path("/pscratch/u/w/preflight.py"))]
        self.assertEqual(names(own="/pscratch/u/w/preflight.py", repo="/pscratch/u/w/repo/a.py", env="/global/env/lib/b.py", std="/usr/lib/c.py"), [[], ["odd"]])
        self.assertEqual(names(beside="/pscratch/u/w/other.py", same="/pscratch/u/x/preflight.py", near="/pscratch/u/w/repo2/a.py",
                               up="/pscratch/u/w/repo/../z.py", git="/home/u/MINERvA-OmniFold/d.py"), [["beside", "git", "near", "same", "up"], ["odd"]])


class Remote(Base):
    def test_submits_one_job_on_one_regular_node(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
        self.assertIn("pinned inputs: 7 listed, 0 missing", r.stdout)
        self.assertIn("777|wstudy|PENDING\nSUBMITTED job=777 ", r.stdout)
        pw = self.pw()
        self.assertEqual(len(self.calls()), 1)
        for w in ("-A m3246_g", "-q regular", "-N 1", "-t 02:00:00", "--no-requeue", f"{pw}/job.sh {pw}"):
            self.assertIn(w, self.calls()[0])

    def test_a_missing_input_or_a_wrong_job_stops(self):
        for _, p in self.pins:
            f = self.at(p)
            f.unlink()
            self.assertEqual((self.submit().returncode, self.calls()), (2, []), p)
            shutil.rmtree(self.pw())
            f.write_text("x")
        for env in ({"ACC": "m3246"}, {"Q": "gpu_debug"}):
            self.assertEqual(self.submit(**env).returncode, 2)
            self.assertEqual(self.calls()[-1], "scancel 777")
            shutil.rmtree(self.pw())

    def test_the_fetch_prints_records_and_no_product(self):
        self.submit()
        pw = self.pw()
        src = (PKG / "fetch_remote.sh").read_text().replace(f"P={P}\n", f"P={self.ps}\n")
        self.assertEqual(self.sh(src, "fetch", pw.name).returncode, 3)
        fs = ["logs/job-777.out", "logs/job-777.err", "products.sha256", "analyze.err", "report.json", "rows/replay.rc", "rows/replay.log"]
        for f in [*fs, "products/replay.npz"]:
            (pw / f).parent.mkdir(parents=True, exist_ok=True)
            (pw / f).write_text(f"text of {f}\n")
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-800:])
        self.assertTrue(all(f"text of {f}\n" in r.stdout for f in fs))
        self.assertTrue(" products/replay.npz\n" in r.stdout and "text of products/replay" not in r.stdout)
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Job(Base):
    """The job's own logic, with srun's stand-in for the rows and no preflight."""

    def go(self, *edits, **env):
        self.submit()
        self.pwd = self.pw()
        r = self.job(self.pwd, (re.escape(PREFLIGHT), "true"), *edits, **env)
        log = (self.d / "log").read_text().split("\n")[:-1] if (self.d / "log").exists() else []
        return r, log

    def test_first_four_alone_then_never_more_than_four(self):
        r, log = self.go(T_NAP="0.3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual({x.split()[1] for x in log[:8]}, set(ROWS[:4]))
        started = [x.split()[1] for x in log if x.startswith("start")]
        self.assertEqual(sorted(started), sorted(ROWS))
        n = top = 0
        for x in log:
            n += 1 if x.startswith("start") else -1
            top = max(top, n)
        self.assertEqual((n, top), (0, 4))
        self.assertIn("rows done: 33 of 33; failed: []", r.stdout)
        self.assertRegex(r.stdout, r"\nfirst row replay: \d+ s, 1234 kB\n")
        args = (self.d / "srun-args").read_text().split()
        self.assertEqual({a for a in args if not a.startswith("--job-name=")}, {"--exact", "-n1", "-c", "32", "--mem=56G", "--gres=none"})
        self.assertEqual(json.loads((self.pwd / "report.json").read_text())["verdict"], "INCONCLUSIVE")   # the products here are not products
        self.assertNotRegex(r.stdout, "INCONCLUSIVE|WORSE")
        self.assertEqual(len((self.pwd / "products.sha256").read_text().splitlines()), 33)

    def test_a_failed_first_row_starts_nothing_more(self):
        r, log = self.go(T_BAD=ROWS[1])
        self.assertEqual((r.returncode, len(log)), (3, 8), r.stdout)
        self.assertIn(f"{ROWS[1]}:7", r.stdout)

    def test_a_first_row_without_its_product_fails(self):
        r, _ = self.go(T_NOPROD=ROWS[3])
        self.assertEqual((r.returncode, f"{ROWS[3]}:97" in r.stdout), (3, True), r.stdout)

    def test_a_later_failure_stops_and_there_is_no_analysis(self):
        r, log = self.go(T_BAD=ROWS[10])
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertLess(len(log), 2 * 20)
        self.assertEqual(len(log) % 2, 0)
        self.assertFalse((self.pwd / "report.json").exists())

    def test_it_stops_after_the_first_rows_if_the_rest_does_not_fit(self):
        r, log = self.go((r"(?m)^LIMIT=7200", "LIMIT=310"), T_SLOW=ROWS[2])      # 18 more rounding rows of 2 s and more: 9 s, 2 s and 300 s
        self.assertEqual((r.returncode, len(log)), (5, 8), r.stdout)

    def test_each_kind_of_row_counts_with_its_own_first_row(self):
        rest = [sum(like(r) == k for r in ROWS[4:]) for k in range(4)]
        self.assertEqual(rest, [4, 3, 19, 3])
        r, _ = self.go((r"(?m)^LIMIT=7200", "LIMIT=300"), T_SECS=" ".join(f"{n}={s}" for n, s in zip(ROWS, (1, 3, 2, 5))))
        self.assertEqual(r.returncode, 5, r.stdout)
        s = [int((self.pwd / f"rows/{x}.rc").read_text().split()[1]) for x in ROWS[:4]]
        self.assertIn(f"the rest needs at most {sum(a * b for a, b in zip(rest, s)) // 4 + max(s) + 300} s", r.stdout)

    def test_no_report_or_a_file_changed_during_the_job(self):
        ana = r'python3 -B "\$EXITW" "\$V/w_study_analyze\.py" in products'
        good = """echo '{"verdict": "x"}'"""
        for rc, cmd in ((6, "echo '{}'"), (6, "echo no json"), (6, f"bash -c '{good.replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}; exit 2'"),
                        (9, f"eval 'echo \"#\" >> order.txt'; {good}"), (0, good)):
            with self.subTest(cmd):
                r, _ = self.go((ana, cmd))
                self.assertEqual(r.returncode, rc, r.stdout[-400:] + r.stderr[-400:])
                shutil.rmtree(self.pwd)

    def test_no_row_starts_too_late(self):
        # The first four rows take no time, so the rest seems to fit; every later one takes 100 s or more. After six of them 400 s are
        # left, less than the 100 + 25 + 300 s that a row needs, and at most three more are running then.
        r, log = self.go((r"(?m)^LIMIT=7200", "LIMIT=1000"), T_TICK="100")
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertIn("the rest needs at most 300 s, 1000 s are left", r.stdout)
        self.assertIn("no time for", r.stdout)
        self.assertLessEqual(len(log), 2 * (4 + 6 + 3))
        self.assertEqual(len(log) % 2, 0)

    def test_a_changed_file_or_no_environment_stops_before_any_row(self):
        self.submit()
        pw = self.pw()
        with (pw / "repo" / MK.EXITW).open("a") as f:
            f.write("#\n")
        r = self.job(pw)
        self.assertEqual((r.returncode, "a sent file changed" in r.stdout), (2, True))
        shutil.rmtree(pw)
        self.submit()
        r = self.job(self.pw(), NOCONDA="1")
        self.assertEqual((r.returncode, "STOP conda" in r.stdout), (2, True))
        self.assertFalse((self.d / "log").exists())


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("lightgbm", "sklearn")), "needs LightGBM and scikit-learn")
class Whole(Base):
    def test_the_real_programs_from_submit_to_the_report(self):
        import made_up
        import numpy as np
        self.submit()
        pw = self.pw()
        repo = pw / "repo"
        changed = made_up.write(repo, {k: self.at(p) for k, p in MK.AT.items()})
        (repo / PV / "ROOT.py").write_text(ROOT_STUB)            # ROOT is only imported by the code these rows use
        fake_bin(self.d, "srun", 'while [ "$1" != "$TIME_REAL" ]; do shift; done; exec "$@"')
        env = {"OMP_THREAD_LIMIT": "1", "PYTHONWARNINGS": "ignore"}
        # the reference is the replay's own result, so that C1 compares two real unfolds
        inp, one = self.d / "in1", self.d / "one"
        for k, p in MK.AT.items():
            f = inp / PLAN["inputs"][k]["path"]
            f.parent.mkdir(parents=True, exist_ok=True)
            f.symlink_to(self.at(p))
        subprocess.run([sys.executable, "-B", str(repo / PV / "w_study_unfold.py"), "replay", str(inp), str(one)], check=True,
                       capture_output=True, env={**os.environ, **env})
        ref = self.at(MK.AT["reference"])
        with np.load(one / "replay.npz") as z:
            np.savez(ref, xsec_flat=z["xsec_flat"])
        plan = json.loads((repo / MK.PLAN).read_text())
        plan["inputs"]["reference"]["sha256"] = sha(ref)
        (repo / MK.PLAN).write_text(json.dumps(plan) + "\n")
        sent = (pw / "sent.sha256").read_text()
        for f in changed:
            sent = re.sub(rf"(?m)^[0-9a-f]{{64}}  repo/{re.escape(f)}$", f"{sha(repo / f)}  repo/{f}", sent)
        (pw / "sent.sha256").write_text(sent)
        r = self.job(pw, **env)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
        self.assertIn("preflight OK: 33 rows", r.stdout)
        rep = json.loads((pw / "report.json").read_text())
        self.assertRegex(rep["verdict"], r"^(NOT WORSE|WORSE on )", rep["reasons"])
        self.assertTrue(rep["controls"]["C1"]["replay"]["pass"])
        self.assertEqual(len(rep["controls"]["C2"]), 33)
        self.assertEqual(set(rep["rules"]), {"R1", "R2", "R3", "R4"})


class Launcher(unittest.TestCase):
    NAME = "connect_wstudy.sh"
    PWN = "wstudy-20261227T010203Z"

    def setUp(self):
        self.d = Path(fts.mkdtemp("wstudy-")).resolve()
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
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", self.PWN, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "tunes139" + self.PWN[6:]), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once(self):
        for mode, f in (("submit", "submit_remote.sh"), (f"fetch {self.PWN}", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
