"""Tests for the post-fetch C-RERUN connect (pilot_rerun.sh, connect_rerun.sh) and its reading in readout_pilot.py.

- Pins: pilot_rerun.sh's five wrapper digests are those files at M (from git); its rows are tables/lr-members.json's
  writer, product, reference sha256 and reference directory; connect_rerun.sh pins pilot_rerun.sh's sha256.
- The remote script runs here against a temp PW: its PW= and PYL= lines (and, for the synthetic references, the rows'
  sha256s) re-pointed, the real wrapper files at M, synthetic products. Shims stand in only for squeue, sacct, git and
  GNU's `stat -c %s` / `sha256sum -c --strict -`.
- The launcher's gates, as test_pilot.py's Launcher tests them.

    python3 -B test_rerun.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import readout_pilot as R  # noqa: E402

M = "ac0f44df22db415faf3125430ff83e29bc424ff1"
TABLES = HERE.parent / "pilot-20261208" / "tables"
LR = {a["attempt"]: a for a in json.loads((TABLES / "lr-members.json").read_text())["attempts"]}
FILES = ("ens_s5p_nullexp.py", "ens_s5n_pseudo.py", "ens_pvl_unfold.py", "ens_capture.py", "ensemble_common.py")
# the repo (the mutant runner's mirror is not one, and names the live repo in RERUN_TEST_REPO)
REPO = Path(os.environ.get("RERUN_TEST_REPO") or subprocess.run(
    ["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip())
PY = sys.executable


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def at_m(rel: str) -> bytes:
    return subprocess.run(["git", "show", f"{M}:{rel}"], cwd=REPO, capture_output=True, check=True).stdout


def fake_bin(d: Path, name: str, body: str):
    p = d / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


def rows(text: str) -> list[list[str]]:
    blk = text[text.index("<<'ROWS'\n") + len("<<'ROWS'\n"):text.index("\nROWS\n")]
    return [l.split() for l in blk.splitlines()]


class Pins(unittest.TestCase):
    def test_wrapper_digests_are_m(self):
        text = (HERE / "pilot_rerun.sh").read_text()
        self.assertIn(f"\nM={M}\n", text)
        blk = text[text.index("<<'SUMS'\n") + 9:text.index("\nSUMS\n")]
        got = {l.split("  ")[1]: l.split("  ")[0] for l in blk.splitlines()}
        self.assertEqual(got, {f"nd-unfolding/ensemble/{f}": sha(at_m(f"nd-unfolding/ensemble/{f}")) for f in FILES})

    def test_rows_are_the_tables(self):
        got = rows((HERE / "pilot_rerun.sh").read_text())
        want = [[a, LR[a]["writer"], LR[a]["product"], LR[a]["reference_tape"]["sha256"],
                 str(Path(LR[a]["reference_tape"]["member"]).parent)] for a in R.ROSTER_57]
        self.assertEqual(got, want)
        for a in R.ROSTER_57:      # the product is the member path's own file name
            self.assertEqual(Path(LR[a]["reference_tape"]["member"]).name, LR[a]["product"])

    def test_launcher_pins_the_script(self):
        text = (HERE / "connect_rerun.sh").read_text()
        self.assertEqual(re.findall(r"^SR_SHA=([0-9a-f]{64})$", text, re.M), [sha((HERE / "pilot_rerun.sh").read_bytes())])

    def test_syntax(self):
        for f in ("pilot_rerun.sh", "connect_rerun.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f + r.stderr)


def npz(path: Path, meta: dict, xs):
    import numpy as np
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        np.savez(fh, xsec_flat=np.asarray(xs, np.float64), shape=np.asarray([2, 2]),
                 meta=np.array(json.dumps(meta, sort_keys=True)))
    return sha(path.read_bytes())


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="rerun-remote-")).resolve()
        self.pw = self.d / "pw"
        w = self.pw / "deploy" / "wrapper" / "nd-unfolding" / "ensemble"
        w.mkdir(parents=True)
        for f in FILES:
            (w / f).write_bytes(at_m(f"nd-unfolding/ensemble/{f}"))
        for k, v in (("main", "62899491"), ("repeat", "62899492")):
            (self.pw / f"{k}.jobid").write_text(v + "\n")
        self.ref_sha = {}
        for a in R.ROSTER_57:
            spec = LR[a]["reference_tape"]
            base = {"pseudo_seed": 1, "slurm_job": "1", "seconds_unfold": 3.0}
            if a == "m5":
                base["hypothesis"] = {"path": "/old/h.json", "sha256": "ab" * 32}
                base["alternative"] = None
            if a == "m7":
                base.update(ratio_file="/old/r.json", ratio_sha256="cd" * 32)
            self.ref_sha[a] = npz(self.pw / "refs" / spec["member"], base, [1.0, 2.0, 3.0, 4.0])
            new = {**base, "slurm_job": "62899491", "seconds_unfold": 4.5}
            if a == "m5":
                new["hypothesis"] = {"path": "/new/h.json", "sha256": "ab" * 32}
            if a == "m7":
                new["ratio_file"] = "/new/r.json"
            npz(self.pw / "main" / a / LR[a]["product"], new, [1.0, 2.0, 3.0, 4.0])
        src = (HERE / "pilot_rerun.sh").read_text()
        for old, new in ((f"PW=/pscratch/sd/j/josephrb/ensemble-pilot-20261208\n", f"PW={self.pw}\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"PYL={PY}\n"),
                         *[(f" {LR[a]['reference_tape']['sha256']} ", f" {self.ref_sha[a]} ") for a in R.ROSTER_57]):
            self.assertEqual(src.count(old), 1, old)
            src = src.replace(old, new)
        self.script = self.d / "rerun.sh"
        self.script.write_text(src)
        fake_bin(self.d, "squeue", 'echo "JOBID PARTITION NAME USER ST START_TIME NODES"')
        fake_bin(self.d, "sacct", f'echo "$*" >> {self.d}/sacct.log\necho "JobID|JobName|Submit|Eligible|Start|End|State|ExitCode"\n'
                                  'echo "62899491|enspilot_main|2026-12-09T00:58:40|2026-12-09T00:59:00|2026-12-09T03:00:00|2026-12-09T03:30:00|COMPLETED|0:0"\n'
                                  'echo "62899492|enspilot_repeat|2026-12-09T00:58:45|2026-12-09T03:30:00|2026-12-09T03:45:00|2026-12-09T04:15:00|COMPLETED|0:0"')
        # git must be called with --no-optional-locks (delta read 1: no index refresh in the deploy)
        fake_bin(self.d, "git", f'[ "$3" = --no-optional-locks ] || exit 9\n'
                                f'case "$4" in rev-parse) echo "${{T_HEAD:-{M}}}";; status) echo -n "$T_DIRTY";; esac')
        fake_bin(self.d, "stat", f'[ "$1" = -c ] && [ "$2" = %s ] || exit 9\nexec {PY} -c "import os,sys;print(os.path.getsize(sys.argv[1]))" "$3"')
        # GNU sha256sum: `-c --strict -` (a checklist on stdin) and plain `FILE`
        fake_bin(self.d, "sha256sum", f'''exec {PY} -c "
import hashlib,sys
a=sys.argv[1:]
if a[:3]==['-c','--strict','-']:
    bad=0
    for l in sys.stdin.read().splitlines():
        d,_,p=l.partition('  ')
        ok=len(d)==64 and p and hashlib.sha256(open(p,'rb').read()).hexdigest()==d
        print(p+(': OK' if ok else ': FAILED')); bad|=not ok
    sys.exit(1 if bad else 0)
print(hashlib.sha256(open(a[0],'rb').read()).hexdigest()+'  '+a[0])" "$@"''')

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, **env):
        e = {"PATH": f"{self.d}/bin:/usr/bin:/bin:/sbin", "HOME": str(self.d), **env}
        with open(self.script) as fh:
            return subprocess.run(["/bin/bash", "-s", "rerun"], stdin=fh, capture_output=True, text=True, env=e,
                                  timeout=120)

    def out_dir(self, r, rc="0"):
        o = self.d / f"out-{time.monotonic_ns()}"
        o.mkdir()
        (o / "s.out").write_text(r.stdout)
        (o / "s-rc.txt").write_text(rc + "\n")
        return o

    def test_all_pass_and_the_readout_reads_them(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(r.stdout.splitlines()[1] == "== squeue --me --start", r.stdout[:300])
        self.assertTrue(r.stdout.rstrip().endswith("rc=0"))
        self.assertEqual((self.d / "sacct.log").read_text(),
                         "-X -j 62899491,62899492 -P -o JobID,JobName,Submit,Eligible,Start,End,State,ExitCode\n")
        old = R.PW
        try:
            R.PW = str(self.pw)
            parsed = R.parse_fetch(r.stdout.encode())
            for a in R.ROSTER_57:
                rec = json.loads(parsed["files"][f"{self.pw}/rerun/{a}.json"]["body"])
                self.assertTrue(rec["pass"], rec)
                self.assertEqual(R.rerun_reading(rec["rows"][0], self.ref_sha[a])["status"], "PASS")
            rs = R.sacct_rows(parsed)
            self.assertEqual(rs["62899491"]["Eligible"], "2026-12-09T00:59:00")
        finally:
            R.PW = old
        w = self.pw / "deploy/wrapper/nd-unfolding/ensemble"
        for a in R.ROSTER_57:
            log = (self.pw / "rerun" / f"{a}.log").read_text()
            self.assertIn(f"loaded ens_capture {w}/ens_capture.py\n", log)
            self.assertIn(f"loaded ensemble_common {w}/ensemble_common.py\n", log)
            prod = LR[a]["product"]
            self.assertIn(f"rerun-input {a} remade={sha((self.pw / 'main' / a / prod).read_bytes())} "
                          f"saved={self.ref_sha[a]}\n", r.stdout)
        self.assertFalse(list(self.pw.rglob("__pycache__")))
        self.assertEqual(sorted(p.name for p in (self.pw / "rerun").iterdir()),
                         sorted(f"{a}.{x}" for a in R.ROSTER_57 for x in ("json", "log", "manifest")))

    def test_a_changed_array_fails_that_member_only(self):
        a = "m6"
        p = self.pw / "main" / a / LR[a]["product"]
        import numpy as np
        with np.load(p) as z:
            meta = json.loads(str(z["meta"]))
        p.unlink()
        npz(p, meta, [1.0, 2.0, 3.0, 4.000000001])
        r = self.go()
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("m6 rerun-check rc=", r.stdout)
        self.assertTrue(r.stdout.rstrip().endswith("rc=3"), r.stdout[-200:])
        recs = {x: json.loads((self.pw / "rerun" / f"{x}.json").read_text()) for x in R.ROSTER_57}
        self.assertEqual({x: v["pass"] for x, v in recs.items()}, {"m5": True, "m6": False, "m7": True})

    def test_a_path_field_sha_change_fails(self):
        a = "m7"
        p = self.pw / "main" / a / LR[a]["product"]
        import numpy as np
        with np.load(p) as z:
            meta = json.loads(str(z["meta"]))
        p.unlink()
        npz(p, {**meta, "ratio_sha256": "ef" * 32}, [1.0, 2.0, 3.0, 4.0])
        r = self.go()
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertFalse(json.loads((self.pw / "rerun" / "m7.json").read_text())["pass"])

    def test_a_missing_reference_fails(self):
        (self.pw / "refs" / LR["m5"]["reference_tape"]["member"]).unlink()
        r = self.go()
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("RERUN-ERROR m5: no reference", r.stdout)

    def test_a_reference_off_its_pin_fails(self):
        p = self.pw / "refs" / LR["m6"]["reference_tape"]["member"]
        p.write_bytes(p.read_bytes() + b"\0")
        r = self.go()
        self.assertEqual(r.returncode, 3, r.stdout)

    def test_stops(self):
        r = self.go(T_HEAD="d" * 40)
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP the wrapper is not clean at M", r.stdout)
        r = self.go(T_DIRTY=" M x")
        self.assertEqual(r.returncode, 2)
        w = self.pw / "deploy/wrapper/nd-unfolding/ensemble/ensemble_common.py"
        orig = w.read_bytes()
        w.write_bytes(orig + b"\n")
        r = self.go()
        self.assertEqual(r.returncode, 2)
        self.assertIn("not its M digest", r.stdout)
        w.write_bytes(orig)
        (self.pw / "repeat.jobid").write_text("x\n")
        r = self.go()
        self.assertEqual(r.returncode, 2)
        (self.pw / "repeat.jobid").write_text("62899492\n")
        self.assertFalse((self.pw / "rerun").exists())
        self.assertEqual(self.go().returncode, 0)
        r = self.go()                                   # a second run: PW/rerun exists
        self.assertEqual(r.returncode, 2)
        self.assertIn("cannot create", r.stdout)

    def test_a_tape_path_stops(self):
        sub = str(Path(LR["m7"]["reference_tape"]["member"]).parent)
        src = self.script.read_text()
        self.assertEqual(src.count(f" {sub}\n"), 1)
        self.script.write_text(src.replace(f" {sub}\n", f" {sub}/.tape/x\n"))
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("names .tape", r.stdout)

    def test_a_symlinked_reference_stops(self):
        p = self.pw / "refs" / LR["m6"]["reference_tape"]["member"]
        elsewhere = self.d / "elsewhere.npz"
        p.rename(elsewhere)
        p.symlink_to(elsewhere)
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("is not contained", r.stdout)

    def test_a_symlinked_rerun_dir_stops(self):
        (self.d / "away").mkdir()
        (self.pw / "rerun").symlink_to(self.d / "away")
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(list((self.d / "away").iterdir()), [])

    def test_cached_bytecode_is_not_read(self):
        """A poisoned unchecked-hash .pyc of ensemble_common beside the source: python would load it without
        -X pycache_prefix; with it, the source runs and the checks pass."""
        import py_compile
        w = self.pw / "deploy/wrapper/nd-unfolding/ensemble"
        bad = self.d / "poison" / "ensemble_common.py"
        bad.parent.mkdir()
        src = (w / "ensemble_common.py").read_text()
        self.assertEqual(src.count("def check_rerun("), 1)
        bad.write_text(src.replace("def check_rerun(", "def check_rerun(*a, **k):\n    return {'pass': False}\n\n\ndef _unused(", 1))
        tag = sys.implementation.cache_tag
        py_compile.compile(str(bad), cfile=str(w / "__pycache__" / f"ensemble_common.{tag}.pyc"), doraise=True,
                           invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_query_failure_is_rc3(self):
        fake_bin(self.d, "squeue", "exit 1")
        r = self.go()
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("RERUN-ERROR squeue", r.stdout)


# connect_rerun.sh is the LAPTOP launcher and runs only on macOS: BSD `stat -f`, BSD `date -j -f`, `pmset`,
# `caffeinate`, `shasum`. On Linux (the fleet) GNU `stat -f` reads filesystem info, so its safe_dir gate refuses `/`
# and both tests fail without testing anything (D02 2026-12-19). They run on macOS only; elsewhere they are SKIPPED.
@unittest.skipUnless(sys.platform == "darwin", "connect_rerun.sh is a macOS-only laptop launcher (BSD stat/date, pmset)")
class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="rerun-conn-")).resolve()
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(HERE / "pilot_rerun.sh", self.pkg / "pilot_rerun.sh")
        src = (HERE / "connect_rerun.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_rerun.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit ${{T_RC:-0}}')
        self.sha = sha((self.pkg / "connect_rerun.sh").read_bytes())

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_rerun.sh"), *args], capture_output=True, text=True,
                              env=e, timeout=60)

    def test_gates(self):
        tok = "ACK-COV2D-T1"
        self.assertEqual(self.go("0" * 64, tok, "rerun").returncode, 3)
        self.assertEqual(self.go(self.sha, "nope", "rerun").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2", "rerun").returncode, 3)
        self.assertEqual(self.go(self.sha, tok, "fetch").returncode, 2)
        self.assertEqual(self.go(self.sha, tok, "submit", "c" * 40).returncode, 2)
        self.assertEqual(self.go(self.sha, tok, "rerun", "extra").returncode, 2)
        # 1500 s: above the step's own floor (900 + 300) but under the gate's (900 + 900): only the gate refuses
        r = self.go(self.sha, tok, "rerun", T_CERT="1500")
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertIn("REFUSED: the NERSC cert", r.stdout)
        self.assertFalse((self.d / "out").exists())
        r = self.go(self.sha, tok, "rerun", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists())
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'Battery Power'\"")
        self.assertEqual(self.go(self.sha, tok, "rerun").returncode, 3)
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        with open(self.pkg / "pilot_rerun.sh", "a") as fh:
            fh.write("\n")
        r = self.go(self.sha, tok, "rerun", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("not the pinned", r.stdout)

    def test_sends_the_pinned_script_with_the_pinned_command(self):
        r = self.go(self.sha, "ACK-COV2D-T1", "rerun")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        line = (self.d / "ssh.log").read_text().splitlines()[-1]
        self.assertTrue(line.startswith("-F /dev/null "), line)
        self.assertTrue(line.endswith("saul.nersc.gov exec timeout -k 10 600 nice -n 19 bash -s rerun"), line)
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "pilot_rerun.sh").read_bytes())
        self.assertEqual(os.listdir(self.d / "priv/snap"), [])
        out = [p for p in (self.d / "out").iterdir()]
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].name.startswith("rerun-"))
        self.assertEqual((out[0] / "s-rc.txt").read_text().strip(), "0")
        time.sleep(1.1)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "rerun", T_RC="5").returncode, 5)


if __name__ == "__main__":
    unittest.main(verbosity=1)
