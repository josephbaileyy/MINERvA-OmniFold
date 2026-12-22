#!/usr/bin/env python3
"""launch/connect_rows56.sh and launch/fill_rows56_pins.py: python3 -I launch/tests/test_connect_rows56.py

The launcher runs as committed, with only its environment-bound constants rewritten for a sandbox; ssh, pmset and ssh-keygen are fakes, so no
connect is possible. Built from rows 1-4's f0-20261213/launch/tests/test_f0_connect.py."""
import importlib.util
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
LAUNCH = HERE.parent
sys.path[:0] = [str(LAUNCH.parent / "tests"), str(LAUNCH)]
import fill_rows56_pins as fill  # noqa: E402
from rows56_fixture import sha  # noqa: E402

REPO = fill.REPO
_s = importlib.util.spec_from_file_location("fleet_test_support", REPO / "docs/orchestration/fleet-power/fleet_test_support.py")
fts = importlib.util.module_from_spec(_s)
_s.loader.exec_module(fts)

M, TOK = "c" * 40, "ACK-COV2D-T1"
BANKV = f"{fill.PKG}/README.md:{'5' * 64}"
PARAMS = f"docs/orchestration/state/x/params.json:{'6' * 64}"
PWN = "eav139-f0r56-packsmoke-20261230T120000Z"
OK = (("postrefs", M), ("packsmoke", M, BANKV), ("submit", M, BANKV, PARAMS), ("fetch", PWN))
SMOKE = OK[1]


def rows():
    text = (LAUNCH / "login_rows56.sh").read_text()
    return [x.split("  ", 1) for x in text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()]


class Pins(unittest.TestCase):
    def test_the_committed_files_are_what_a_fill_writes(self):
        r = subprocess.run([sys.executable, "-B", str(LAUNCH / "fill_rows56_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_what_is_bound(self):
        got = {f: h for h, f in rows()}
        for f in ("gates/rows56_gates.py", "gates/sbatch_rows56.sh", "make_rows56_tables.py", "task_tar.py", "tables/SHA256SUMS", "tables/rows56-groups.json", "tables/rows56-members.tsv"):
            self.assertIn(f"{fill.PKG}/{f}", got)
        for f in ("gates/f0_gates.py", "gates/make_f0_tables.py", "gates/tables/delete-receipt-1123db85.tsv", "stage/tables/f0-read-set.tsv"):
            self.assertIn(f"{fill.F0}/{f}", got)
        for f in ("nd-unfolding/ensemble/ens_s5n_pseudo.py", "nd-unfolding/ensemble/ens_s5p_nullexp.py", "nd-unfolding/ensemble/ens_pvl_unfold.py", "setup_salloc_env.sh"):
            self.assertIn(f, got)
        for f, h in got.items():
            self.assertEqual(h, sha((REPO / f).read_bytes()), f)

    def test_a_check_sees_drift_in_each_file(self):
        with tempfile.TemporaryDirectory() as d:
            saved = fill.LOGIN, fill.CONNECT, fill.FETCH
            try:
                for i, name in enumerate(("LOGIN", "CONNECT", "FETCH")):
                    f = Path(d, saved[i].name)
                    f.write_bytes(saved[i].read_bytes().replace(b"#!/bin/bash\n", b"#!/bin/bash\n# x\n", 1))
                    self.assertNotEqual(f.read_bytes(), saved[i].read_bytes())
                    setattr(fill, name, f)
                    self.assertEqual(fill.main(["--check"]), 1, name)
                    setattr(fill, name, saved[i])
                fill.CONNECT = Path(d, "absent.sh")
                self.assertRaises(SystemExit, fill.main, ["--check"])
            finally:
                fill.LOGIN, fill.CONNECT, fill.FETCH = saved


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("r56-conn-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        shutil.copytree(LAUNCH, self.pkg, ignore=shutil.ignore_patterns("__pycache__"))
        self.con = self.pkg / "connect_rows56.sh"
        src = self.con.read_text()
        a, b = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[a:b]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            self.assertEqual(n, 1, k)
        self.con.write_text(src[:a] + blk + src[b:])
        (self.d / "priv").mkdir(mode=0o700)
        self.mine = [f for _, f in rows() if f.startswith((fill.PKG + "/", fill.F0 + "/"))]
        for f in self.mine:
            (self.d / "repo" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / f, self.d / "repo" / f)
        (self.d / "window.lock").write_text(f"token={TOK}\n")
        self.log = self.d / "LOG.txt"
        self.log.write_text("63364202 1800 eav139_order3\n")
        for n, body in {
            "pmset": "echo \"Now drawing from 'AC Power'\"",
            "ssh-keygen": 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"; exit ${T_KEYGEN:-0}',
            "ssh": f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; printf "%b" "$T_SOUT"; [ -n "$T_RO" ] && chmod 500 {self.d}/out/*/; exit ${{T_RC:-0}}'}.items():
            (self.d / "bin").mkdir(exist_ok=True)
            (self.d / "bin" / n).write_text("#!/bin/bash\n" + body + "\n")
            (self.d / "bin" / n).chmod(0o755)

    def go(self, *a, tok=TOK, gosha=None, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("EAV139_EXEMPT_JOBS", "ENS_DRY_RUN", "EAV139_LOG")}
        e |= {"PATH": f"{self.d}/bin:" + os.environ["PATH"], "EAV139_LOG": str(self.log)} | env
        e = {k: v for k, v in e.items() if v is not None}
        r = subprocess.run(["bash", str(self.con), gosha or sha(self.con.read_bytes()), tok, *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=e, timeout=60,
                           stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout

    def sent(self):
        f = self.d / "ssh.log"
        return f.read_text().splitlines() if f.exists() else []

    def test_arguments(self):
        for a in ((), ("other",), ("postrefs",), ("postrefs", "abc"), ("postrefs", M, "x"), ("packsmoke", M), ("packsmoke", "abc", BANKV), ("packsmoke", M, BANKV, "gpu"),
                  ("packsmoke", M, BANKV[:-1]), ("packsmoke", M, "/etc/x:" + "0" * 64), ("packsmoke", M, "docs/orchestration/state/../x:" + "0" * 64), ("packsmoke", M, BANKV + ";x"),
                  ("submit", M, BANKV), ("submit", M, BANKV, "gpu"), ("submit", M, BANKV, PARAMS[:-1]), ("submit", M, BANKV, PARAMS, "x"),
                  ("submit", M, BANKV, "docs/orchestration/state/../x:" + "0" * 64), ("submit", M, BANKV, "--check-only"), ("fetch",), ("fetch", "../x"), ("fetch", PWN, "x"),
                  ("fetch", "eav139-f0-packsmoke-20261230T120000Z"), ("fetch", "eav139-f0r56-postrefs-20261230T120000Z")):
            self.assertEqual(self.go(*a)[0], 2, a)
        self.assertEqual(self.go(*SMOKE, tok="nope")[0], 2)
        self.assertEqual(self.go(*SMOKE, gosha="0" * 64)[0], 3)
        self.assertIn("no held cov2d window", self.go(*SMOKE, tok="ACK-COV2D-T2")[1])
        self.assertEqual(self.go(*SMOKE, ENS_DRY_RUN="")[0], 2)
        self.assertEqual(self.sent(), [])

    def test_check_only_makes_no_connect(self):
        for a in (*OK, ("fetch", PWN.replace("packsmoke", "submit"))):
            rc, out = self.go(*a, "--check-only")
            self.assertEqual(rc, 0, out)
            self.assertIn("check-only: no connect made", out)
        self.assertEqual((self.sent(), (self.d / "out").exists()), ([], False))

    def test_what_is_sent(self):
        for a, cmd, script in ((OK[0], f"timeout -k 150 3000 nice -n 19 bash -s {M} postrefs", "login"), (OK[1], f"timeout -k 150 3000 nice -n 19 bash -s {M} packsmoke {BANKV} -", "login"),
                               (OK[2], f"timeout -k 150 3000 nice -n 19 bash -s {M} submit {BANKV} - {PARAMS}", "login"), (OK[3], f"timeout -k 10 900 nice -n 19 bash -s fetch {PWN}", "fetch")):
            rc, out = self.go(*a)
            self.assertEqual(rc, 0, out)
            line = self.sent()[-1]
            self.assertTrue(line.startswith("-F /dev/null ") and line.endswith(" saul.nersc.gov exec " + cmd), line)
            self.assertEqual((self.d / "stdin").read_bytes(), (LAUNCH / f"{script}_rows56.sh").read_bytes())
            o = Path(re.search(r"^OUT=(.*)$", out, re.M)[1])
            self.assertEqual((o.name.split("-")[0], (o / "s-rc.txt").read_text(), (o / "window.txt").read_text()), (a[0], "0\n", f"token {TOK}\n"))
            self.assertEqual((o / "remote-commands.txt").read_text(), f"s saul.nersc.gov exec {cmd}\n")
        self.assertEqual(len(self.sent()), 4)

    def test_exemptions(self):
        for a in (OK[0], OK[3]):
            for x in ("1:other", ""):
                self.assertIn("takes no exemptions", self.go(*a, EAV139_EXEMPT_JOBS=x)[1])
        for x in ("1:x  2:y", "1:x,2:y", " 1:x", "1", "1:other 2:eav139_b3p"):
            self.assertEqual(self.go(*SMOKE, EAV139_EXEMPT_JOBS=x)[0], 2, x)
        self.assertEqual(self.sent(), [])
        self.assertEqual(self.go(*SMOKE, EAV139_EXEMPT_JOBS="123:a 456_7:b")[0], 0)
        self.assertTrue(self.sent()[-1].endswith(f"{BANKV} 123:a,456_7:b"))
        self.assertEqual(self.go(*OK[2], EAV139_EXEMPT_JOBS="123:a")[0], 0)
        self.assertTrue(self.sent()[-1].endswith(f"{BANKV} 123:a {PARAMS}"))

    def test_the_submission_log(self):
        (self.d / "link").symlink_to(self.log)
        for a in OK[1:3]:
            for bad in (None, "", "rel", str(self.d / "nope"), str(self.d / "link"), str(self.d)):
                self.assertEqual(self.go(*a, EAV139_LOG=bad)[0], 3, bad)
        for a in (OK[0], OK[3]):
            self.assertEqual(self.go(*a, "--check-only", EAV139_LOG=None)[0], 0)
        self.assertEqual(self.sent(), [])
        before = self.log.read_text()
        for line in ("1 3300 eav139_f0p_gpu_001", "x 3300 eav139_f0p56", "1 eav139_f0p56", "1 3300 eav139_f0p56 y", "1 3300 eav139_f0s56"):
            self.assertEqual(self.go(*SMOKE, T_SOUT=f"EAV139-LOG {line}\\n")[0], 7, line)
            time.sleep(1.05)                                     # OUT folders are named to the second
        self.assertEqual(self.log.read_text(), before)
        for rc in ("2", "0"):                                    # a STOP after the sbatch: logged all the same, and once
            self.assertEqual(self.go(*OK[2], T_RC=rc, T_SOUT="EAV139-LOG 7 4500 eav139_f0p56\\nSTOP x\\n")[0], int(rc))
            self.assertEqual(self.log.read_text(), before + "7 4500 eav139_f0p56\n")
            time.sleep(1.05)

    def test_the_key_and_the_record(self):
        for a, short in ((OK[0], 4100), (OK[1], 4100), (OK[3], 2000)):       # past the step's own margin, under the gate's
            rc, out = self.go(*a, "--check-only", T_CERT=str(short))
            self.assertEqual((rc, "REFUSED: the NERSC cert has" in out), (4, True), out)
        self.assertEqual(self.go(*SMOKE, T_KEYGEN="1")[0], 4)
        self.assertEqual(self.sent(), [])
        self.assertEqual(self.go(*OK[0], T_RC="255")[0], 255)
        time.sleep(1.05)
        if os.geteuid() != 0:
            self.assertEqual(self.go(*OK[0], T_RO="1")[0], 5)
            for o in (self.d / "out").iterdir():
                o.chmod(0o700)

    def test_the_scripts_are_the_pinned_ones(self):
        for a, n in ((OK[0], "login_rows56.sh"), (OK[3], "fetch_rows56.sh")):
            f = self.pkg / n
            old = f.read_bytes()
            f.write_bytes(old + b"\n")
            self.assertEqual(self.go(*a)[0], 3)
            f.unlink()
            (self.d / n).write_bytes(old)
            f.symlink_to(self.d / n)
            self.assertIn("is not a regular file", self.go(*a)[1])
        self.assertEqual(self.sent(), [])

    def test_blinding(self):
        rc, out = self.go(*SMOKE, "--check-only")
        self.assertEqual(re.search(r"blinding: (\d+) bound", out)[1], str(len(self.mine)))
        self.assertEqual(len(self.mine), 11)
        self.assertNotIn("blinding:", self.go(*OK[3], "--check-only")[1])
        for f in (f"{fill.PKG}/task_tar.py", f"{fill.F0}/gates/f0_gates.py"):
            p = self.d / "repo" / f
            old = p.read_bytes()
            p.write_bytes(old + b"\n")
            self.assertEqual(self.go(*SMOKE)[0], 6)
            # past the digest: the login binds the changed file and the launcher pins that login, so only the scan can refuse
            p.write_bytes(old + b"# '/pscratch/x/.tape'\n")
            login, con = self.pkg / "login_rows56.sh", self.con.read_text()
            keep = login.read_text()
            self.assertEqual(keep.count(sha(old)), 1)
            login.write_text(keep.replace(sha(old), sha(p.read_bytes())))
            self.con.write_text(re.sub(r"^SL_SHA=.*$", f"SL_SHA={sha(login.read_bytes())}", con, flags=re.M))
            rc, out = self.go(*SMOKE)
            self.assertEqual((rc, "names a .tape path" in out), (6, True), out)
            login.write_text(keep)
            self.con.write_text(con)
            p.write_bytes(old)
        t = self.d / "repo" / fill.PKG / "tables"
        t.rename(self.d / "moved")
        t.symlink_to(self.d / "moved")
        self.assertIn("not a regular file at its own path", self.go(*SMOKE)[1])
        self.assertEqual(self.sent(), [])


if __name__ == "__main__":
    unittest.main()
