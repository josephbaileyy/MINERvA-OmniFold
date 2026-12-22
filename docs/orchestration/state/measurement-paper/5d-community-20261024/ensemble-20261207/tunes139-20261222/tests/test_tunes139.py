"""Tests of tunes139-20261222 (local; no NERSC, no ROOT, no real event; needs numpy).   python3 -B tests/test_tunes139.py [-v]

The driver runs on synthetic arrays with stand-ins for the converter and the ratio step. The submit script runs for real on a fake
pscratch with stub Slurm commands, and the job then runs from the files it wrote, with a stub conda and events folder."""
import contextlib
import hashlib
import importlib.util
import io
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
spec = importlib.util.spec_from_file_location("tunes139", PKG / "tunes139.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
spec = importlib.util.spec_from_file_location("mk_tunes139", PKG / "mk_tunes139.py")
MK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MK)
sys.path.insert(0, str(PKG.parents[6] / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

N = int(np.prod(T.SHAPE))
P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


def counts(seed):
    return np.random.default_rng(seed).integers(1, 9, T.SHAPE).astype(float)


def moved(n, up=False):
    m = n.copy()
    a, b = (0, 1) if up else (1, 0)
    m[3, 3, a] -= 1
    m[3, 3, b] += 1
    return m


def write(p, n, tune, ok=True):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    np.savez(p, xsec_flat=n.reshape(-1) * 1e-42, sumw2_flat=n.reshape(-1) * 1e-84, nevt_flat=n.reshape(-1),
             meta_json=np.asarray(json.dumps({"generator": f"genie_v3_{tune}", "sampling_test": {"pass": ok}})))


class Records(unittest.TestCase):
    def test_pins_and_trees_come_from_the_committed_records(self):
        self.assertEqual(len(T.pins()), 9)
        t = T.trees()
        self.assertEqual(set(t["135"]), set(t["139"]))
        self.assertEqual(len(t["135"]), 14)
        self.assertEqual({f for f in t["135"] if t["135"][f] != t["139"][f]} & set(T.EXTRA), set())
        rec = PKG.parents[1] / "fd/receipts-f1/run/cluster/f1b3/gen5d"
        for name in T.TUNES:
            self.assertEqual(T.sha(rec / f"{name}_xsec5d.meta.json"), T.pins()[f"{name}_xsec5d.meta.json"][1])
            self.assertEqual(hashlib.sha256(t["135"][f"{T.G}/gen_to_xsec5d.py"]).hexdigest(), T.recorded_converter(rec, name))
        self.assertEqual({f: b for f, b in t["135"].items() if f not in T.EXTRA}, MK.K.tree135())
        self.assertEqual(T.sha(T.CONFIG), T.CONFIG_SHA)


class Moves(unittest.TestCase):
    def test_only_a_downward_move_passes(self):
        n = counts(1)
        f = lambda m: T.only_eavail_moved({"nevt_flat": n.reshape(-1)}, {"nevt_flat": m.reshape(-1)}, "t")  # noqa: E731
        self.assertEqual(f(moved(n)), 6 * 7)
        other = n.copy()
        other[0, 0, 0, 0, 0] += 1
        for bad in (n, moved(n, up=True), other):
            with self.assertRaises(T.Stop):
                f(bad)


class Whole(unittest.TestCase):
    def go(self, change=None):
        """The whole driver. ``change`` may alter one stand-in: 'pin', 'record', '135', 'up', 'sampling', 'config', 'ratio'."""
        with tempfile.TemporaryDirectory() as t:
            ev, out = Path(t) / "events", Path(t) / "out"
            ev.mkdir()
            base = {k: counts(i) for i, k in enumerate(T.TUNES)}
            for k, tune in T.TUNES.items():
                write(ev / f"{k}_xsec5d.npz", base[k], tune)
                (ev / f"{k}_ALL.gst.root").write_text(k)
                got = "0" * 64 if change == "record" else hashlib.sha256(T.trees()["135"][f"{T.G}/gen_to_xsec5d.py"]).hexdigest()
                (ev / f"{k}_xsec5d.meta.json").write_text(json.dumps({"code": {"files": [{"path": "/x/gen_to_xsec5d.py", "sha256": got}]}}))
                (ev / f"graphs_{tune}.root").write_text(tune)
            (ev / "flux_phi_t_0_100.root").write_text("flux")
            pins = {p.name: (p.stat().st_size, T.sha(p)) for p in ev.iterdir()}
            if change == "pin":
                (ev / "flux_phi_t_0_100.root").write_text("fluX")
            calls = []

            def run(args):
                args = [str(x) for x in args]
                o = Path(args[args.index("--out") + 1])
                if args[1] == "convert":
                    d = "135" if "/tree135/" in args[0] else "139"
                    self.assertIn(f"MASS_PI_PM = {T.MASS[d]}", (Path(args[0]).parent / "genie_to_xsec3d.py").read_text())
                    k = o.name.removesuffix("_xsec5d.npz")
                    calls.append((d, k))
                    n = base[k] if d == "135" else moved(base[k], up=change == "up")
                    write(o, moved(base[k]) if change == "135" and d == "135" else n, args[args.index("--tune") + 1], change != "sampling")
                    return
                calls.append("prep")
                cfg = json.loads(Path(args[args.index("--pvl-config") + 1]).read_text())
                preds = [args[i + 1].split("=") for i, x in enumerate(args) if x == "--pred"]
                self.assertTrue(all("/gen5d139/" in p and T.sha(p) == s for _, p, s in preds))
                cfg["vertices"] = {n: {} for n, _, _ in preds}
                if change == "config":
                    cfg["reference"] = {}
                for sub in ("ratios/L-5D-PV", "bridged"):
                    (o / sub).mkdir(parents=True)
                    for n, _, _ in preds:
                        (o / sub / f"{n}.json").write_text(json.dumps({"shape_ratio": [0.0 if change == "ratio" else 1.0] * N}))
                (o / "config-f1.json").write_text(json.dumps(cfg))
            err = None
            with mock.patch.object(T, "run", run), mock.patch.object(T, "pins", lambda: pins), contextlib.redirect_stdout(io.StringIO()):
                try:
                    T.main(["--events", str(ev), "--out", str(out)])
                except T.Stop as e:
                    err = str(e)
            if err is None:
                rows = [ln.split("  ", 1) for ln in (out / "out.sha256").read_text().splitlines()]
                self.assertTrue(all(T.sha(out / p) == s for s, p in rows))
                self.assertIn("PRELIMINARY", json.loads((out / "tunes139.json").read_text())["label"])
            return err, calls

    def test_135_is_checked_before_each_139(self):
        err, calls = self.go()
        self.assertIsNone(err)
        self.assertEqual(calls, [(d, k) for k in T.TUNES for d in ("135", "139")] + ["prep"])

    def test_each_failure_stops_what_follows(self):
        for change, word, last in (("pin", "pinned file", None), ("record", "record names", None), ("135", "committed 135 arrays", ("135", "genie_v3_g18")),
                                   ("sampling", "sampling test", ("135", "genie_v3_g18")), ("up", "moved up", ("139", "genie_v3_g18")),
                                   ("config", "config-139", "prep"), ("ratio", "finite positive", "prep")):
            with self.subTest(change):
                err, calls = self.go(change)
                self.assertIn(word, err or "")
                self.assertEqual(calls[-1] if calls else None, last)


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps = self.d / "ps"
        self.ps.mkdir()
        for n, b in {"squeue": "true", "sacct": "true", "iris": 'echo "m3246_g x y 10.0 100.0"', "lfs": 'echo "/pscratch 5 900000000 0"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo 777', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": 'echo "JobId=777 JobName=tunes139 Account=${ACC:-m3246_g} TimeLimit=00:30:00 QOS=gpu_debug NumNodes=1 ${ST-JobState=PENDING} x"'}.items():
            fake_bin(self.d, n, b)
        self.pins = [ln.split("  ") for ln in (PKG / "INPUTS-T139.sha256").read_text().splitlines()]
        for _, p in self.pins:
            f = self.d / "root" / p[1:]
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=100,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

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
        self.assertRegex(got.name, r"^tunes139-\d{8}T\d{6}Z$")
        return got

    def test_submits_one_job_whose_files_suffice(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-1500:])
        self.assertIn("pinned inputs: 12 listed, 0 missing", r.stdout)
        pw = self.pw()
        self.assertEqual(len(self.calls()), 1)
        for w in ("-A m3246_g", "-q debug", "-N 1", "-t 00:30:00", f"{pw}/job.sh {pw}"):
            self.assertIn(w, self.calls()[0])
        # the carried driver finds everything it reads in repo/, and the ratio step's modules import from there alone
        code = ("import sys, importlib.util as u; s = u.spec_from_file_location('t', sys.argv[1]); m = u.module_from_spec(s); s.loader.exec_module(m); "
                "assert str(m.REPO) == sys.argv[2]; t = m.trees(); assert len(t['135']) == 14 and len(m.pins()) == 9; "
                "assert m.sha(m.CONFIG) == m.CONFIG_SHA; sys.path.insert(0, sys.argv[2] + '/nd-unfolding'); import fd_f1_prep as f; "
                "import gen5d_to_rootpreds as g; assert all(x.__file__.startswith(sys.argv[2]) for x in (f, f.L, f.pvl_ratios, g)); print('OK')")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(pw / "repo" / (PKG / "tunes139.py").relative_to(T.REPO)), str(pw / "repo")],
                           capture_output=True, text=True, cwd=self.d)
        self.assertEqual((r.stdout, r.returncode), ("OK\n", 0), r.stderr)

    def test_one_line_holds_the_job_number_and_name(self):
        """cov2d's register step needs both on one line, in sacct's form; a state scontrol doesn't show never fails a submitted job."""
        for st, want in ((None, "PENDING"), ("", "UNKNOWN")):
            r = self.submit(**({} if st is None else {"ST": st}))
            self.assertEqual((r.returncode, r.stdout.splitlines().count(f"777|tunes139|{want}")), (0, 1), r.stdout[-500:])
            self.assertIn(f"777|tunes139|{want}\nSUBMITTED job=777 ", r.stdout)
            shutil.rmtree(self.pw())

    def test_a_missing_input_or_an_undeclared_job_stops(self):
        f = self.d / "root" / self.pins[0][1][1:]
        f.unlink()
        self.assertEqual((self.submit().returncode, self.calls()), (2, []))
        shutil.rmtree(self.pw())
        f.write_text("x")
        self.assertEqual(self.submit(ACC="m3246").returncode, 2)
        self.assertEqual(self.calls()[-1], "scancel 777")

    def job(self, pw, **env):
        src = (PKG / "job.sh").read_text()
        for a, b in ((r"\^/pscratch/sd/j/josephrb/", f"^{self.ps}/"), (r"(?m)^ENVP=.*$", f"ENVP={sys.prefix}"), (r"(?m)^CONDA=.*$", f"CONDA={self.d}/bin/conda")):
            src, n = re.subn(a, lambda _: b, src)
            self.assertEqual(n, 1, a)
        fake_bin(self.d, "conda", '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"')
        return self.sh(src, str(pw), PATH=f"{self.d}/bin:{sys.prefix}/bin:{os.environ['PATH']}", **env)

    def test_the_job_passes_on_the_drivers_status(self):
        self.submit()
        pw = self.pw()
        r = self.job(pw)                                   # the events folder does not exist here: the driver must refuse
        self.assertIn("is missing or not the pinned file", r.stderr)
        self.assertRegex(r.stdout, r"\nTUNES139 rc=1 end=")
        self.assertEqual(r.returncode, 1)
        (pw / "tmp").rmdir()
        self.assertEqual(self.job(pw, NOCONDA="1").returncode, 2)
        (pw / "tmp").rmdir()
        with (pw / "repo/nd-unfolding/fd_f1_prep.py").open("a") as f:
            f.write("#\n")
        r = self.job(pw)
        self.assertEqual((r.returncode, "a sent file changed" in r.stdout), (2, True))

    def test_the_fetch_prints_records_only(self):
        self.submit()
        pw = self.pw()
        src = (PKG / "fetch_remote.sh").read_text().replace(f"P={P}\n", f"P={self.ps}\n")
        self.assertEqual(self.sh(src, "fetch", pw.name).returncode, 3)
        fs = ["logs/job-777.out", "logs/job-777.err", "out/out.sha256", "out/tunes139.json", "out/prep/config-f1.json",
              *(f"out/gen5d139/{t}_xsec5d.meta.json" for t in T.TUNES)]
        big = "out/prep/bridged/genie_v3_g18.json"
        for f in [*fs, big]:
            (pw / f).parent.mkdir(parents=True, exist_ok=True)
            (pw / f).write_text(f"text of {f}\n")
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-800:])
        self.assertTrue(all(f"text of {f}\n" in r.stdout for f in fs))
        self.assertTrue(f" {big}\n" in r.stdout and f"text of {big}" not in r.stdout)
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_tunes139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod|git)\b", own))


class Launcher(unittest.TestCase):
    NAME = "connect_tunes139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("tunes139-")).resolve()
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
        self.sha = T.sha(self.pkg / self.NAME)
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
        pw = "tunes139-20261222T010203Z"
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
        for mode, f in (("submit", "submit_remote.sh"), ("fetch tunes139-20261222T010203Z", "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / f).read_bytes())


if __name__ == "__main__":
    unittest.main()
