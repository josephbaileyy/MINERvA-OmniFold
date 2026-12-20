#!/usr/bin/env python3
"""Tests of the F0 launcher (connect_f0.sh) and fetch (fetch_f0.sh), built from arrays-a's Launcher and Fetch tests.

The launcher runs RENDERED (power predicate + portability block, by fill_f0_launch_pins.py), with only its
environment-bound constants rewritten for a sandbox; ssh, pmset, ssh-keygen and date are fakes. On the fleet VM the
power predicate's Linux arm reads fleet-hosts.txt from a sandbox checkout (fleet_test_support.fleet_checkout); a host
that is not listed skips these tests by design. The fetch runs with PS rewritten and fakes for find (GNU -printf),
stat on macOS, sacct and hostname.
    python3 -B tests/test_f0_connect.py
"""
import hashlib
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

PKG_DIR = Path(__file__).resolve().parent.parent
REPO = PKG_DIR.parents[7]
_fts = importlib.util.spec_from_file_location("fleet_test_support", REPO / "docs/orchestration/fleet-power/fleet_test_support.py")
fts = importlib.util.module_from_spec(_fts)
_fts.loader.exec_module(fts)
sys.path.insert(0, str(PKG_DIR))
import fill_f0_launch_pins as fill  # noqa: E402
_pv = importlib.util.spec_from_file_location("f0_preverdict", PKG_DIR.parent / "gates/f0_preverdict.py")
PV = importlib.util.module_from_spec(_pv)   # the gate that parses the RUN RECORDS line this script prints
_pv.loader.exec_module(PV)

F0 = PKG_DIR.parent.relative_to(REPO).as_posix()        # .../f0-20261213
M = "c" * 40
TOK = "ACK-COV2D-T1"
BANKV_PATH = f"{F0}/gates/README.md"
BANKV = f"{BANKV_PATH}:{'5' * 64}"
PWN = "eav139-f0-smoke-20261214T120000Z"
SMOKE = "f4_genie_cv_half_s970000"                 # f0_gates.SMOKE_MEMBER: the member a smoke line runs
PARAMS = f"docs/orchestration/state/x/step4-params.json:{'6' * 64}"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_bin(d: Path, name: str, body: str) -> None:
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


def bound_rows() -> list:
    text = (PKG_DIR / "login_f0.sh").read_text()
    return [l.split("  ", 1)[1] for l in text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()]


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("f0-conn-")).resolve()
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("login_f0.sh", "fetch_f0.sh"):
            shutil.copy(PKG_DIR / f, self.pkg / f)
        src = (PKG_DIR / "connect_f0.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_f0.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        self.rows = [r for r in bound_rows() if r.startswith(F0 + "/")]
        for rel in self.rows:
            (self.d / "repo" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / rel, self.d / "repo" / rel)
        (self.d / "window.lock").write_text(f"token={TOK}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"\n'
                                       'exit ${T_KEYGEN_RC:-0}')
        fake_bin(self.d, "date", f'''case " $* " in *" -j "*|*" -d "*) n=$(( $(cat {self.d}/date.n 2>/dev/null || echo 0) + 1 )); echo $n > {self.d}/date.n
  [ "${{T_DATEFAIL_AT:-}}" = "$n" ] && exit 1 ;; esac
exec /bin/date "$@"''')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin\n'
                                f'[ -z "${{T_SOUT:-}}" ] || printf "%b" "$T_SOUT"\n'
                                f'[ -n "${{T_SSH_RO:-}}" ] && chmod 500 {self.d}/out/*/; exit ${{T_RC:-0}}')
        self.log = self.d / "EAV139_LOG.txt"
        self.log.write_text("63364202 1800 eav139_order3\n")
        self.sha = sha((self.pkg / "connect_f0.sh").read_bytes())

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("EAV139_EXEMPT_JOBS", "ENS_DRY_RUN", "EAV139_LOG")}
        e.update(PATH=f"{self.d}/bin:" + os.environ["PATH"], EAV139_LOG=str(self.log))
        e.update(**env)
        if e["EAV139_LOG"] is None:
            del e["EAV139_LOG"]
        return subprocess.run(["bash", str(self.pkg / "connect_f0.sh"), *args], capture_output=True, text=True,
                              env=e, timeout=60, stdin=subprocess.DEVNULL)

    def test_gates(self):
        self.assertEqual(self.go("0" * 64, TOK, "postfetch", M).returncode, 3)
        self.assertEqual(self.go(self.sha, "nope", "postfetch", M).returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2", "postfetch", M).returncode, 3)
        for bad in (("postfetch", "abc"), ("postfetch",), ("postfetch", M, "x"), ("smoke", M), ("smoke", M, BANKV),
                    ("smoke", "abc", BANKV, "gpu"), ("smoke", M, "/etc/passwd:" + "0" * 64, "gpu"),
                    ("smoke", M, f"{F0}/../x:" + "0" * 64, "gpu"), ("smoke", M, BANKV + "; rm -rf ~", "gpu"),
                    ("smoke", M, BANKV[:-1], "gpu"), ("smoke", M, BANKV, "knl"), ("smoke", M, BANKV, "gpu ; x"),
                    ("packsmoke", M, BANKV, "GPU"), ("packsmoke", M, BANKV), ("smoke", M, BANKV, PARAMS),
                    ("submit", M, BANKV, "cpu"), ("submit", M, BANKV, f"{F0}/../x:" + "0" * 64),
                    ("submit", M, BANKV, "/etc/x:" + "0" * 64), ("submit", M, BANKV, PARAMS[:-1]),
                    ("submit", M, BANKV), ("smoke", M, BANKV, "gpu", "x"),
                    ("fetch", "eav139-f0-postfetch-20261214T120000Z"), ("fetch", "eav139-f0-smoke-x"),
                    ("fetch", "eav139-f0-other-20261214T120000Z"), ("fetch", "../etc"), ("submit", M), ("other",)):
            with self.subTest(args=bad):
                self.assertEqual(self.go(self.sha, TOK, *bad).returncode, 2)
        self.assertEqual(self.go(self.sha, TOK, "postfetch", M, T_CERT="1000").returncode, 4)
        for args in (("postfetch", M), ("smoke", M, BANKV, "gpu"), ("packsmoke", M, BANKV, "cpu"),
                     ("submit", M, BANKV, PARAMS), ("fetch", PWN), ("fetch", "eav139-f0-submit-20261214T120000Z"),
                     ("fetch", "eav139-f0-packsmoke-20261214T120000Z")):
            with self.subTest(ok=args):
                r = self.go(self.sha, TOK, *args, "--check-only")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists())
        with open(self.pkg / "login_f0.sh", "a") as fh:
            fh.write("\n")
        self.assertEqual(self.go(self.sha, TOK, "postfetch", M, "--check-only").returncode, 3)

    def test_exempt_jobs_reach_only_the_smoke_and_are_checked(self):
        for mode in (("postfetch", M), ("fetch", PWN)):
            for x in ("123:other", ""):                          # set at all, even empty, refuses
                with self.subTest(mode=mode[0], x=x):
                    r = self.go(self.sha, TOK, *mode, "--check-only", EAV139_EXEMPT_JOBS=x)
                    self.assertEqual(r.returncode, 2, r.stdout)
                    self.assertIn("takes no exemptions", r.stdout)
        for x, why in (("123:x  456:y", "single-space"), ("123:x,456:y", "single-space"), (" 123:x", "single-space"),
                       ("123:x ", "single-space"), ("123", "single-space"), ("123:x\n456:y", "single-space"),
                       ("123:other 456:eav139_b3p", "may not exempt our own job")):
            with self.subTest(x=x):
                r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu", "--check-only", EAV139_EXEMPT_JOBS=x)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(why, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())
        for x, sent in (("", "-"), ("123:other_lane", "123:other_lane"), ("123:a 456_7:b", "123:a,456_7:b")):
            with self.subTest(sent=sent):
                r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu", EAV139_EXEMPT_JOBS=x)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                line = (self.d / "ssh.log").read_text().splitlines()[-1]
                self.assertTrue(line.endswith(f"saul.nersc.gov exec timeout -k 150 3000 nice -n 19 bash -s {M} smoke {BANKV} {sent} gpu"), line)
                time.sleep(1.1)

    def test_the_submission_log_is_required_where_jobs_are_submitted(self):
        # DIR-RULING-EAV139-LOG-POT-1218: smoke, packsmoke and submit need EAV139_LOG, checked before any connect
        (self.d / "link.txt").symlink_to(self.log)
        for mode in (("smoke", M, BANKV, "gpu"), ("packsmoke", M, BANKV, "gpu"), ("submit", M, BANKV, PARAMS)):
            for bad in (None, "", "rel/log.txt", str(self.d / "nope.txt"), str(self.d / "link.txt"), str(self.d)):
                with self.subTest(mode=mode[0], log=bad):
                    r = self.go(self.sha, TOK, *mode, "--check-only", EAV139_LOG=bad)
                    self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                    self.assertIn("EAV139_LOG", r.stdout)
        for mode in (("postfetch", M), ("fetch", PWN)):              # nothing submitted: no log needed
            with self.subTest(mode=mode[0]):
                self.assertEqual(self.go(self.sha, TOK, *mode, "--check-only", EAV139_LOG=None).returncode, 0)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_every_job_the_login_reports_is_logged_once(self):
        out = ("x\\nEAV139-LOG 63400001 3300 eav139_f0s_gpu\\nsbatch said ok\\n"
               "EAV139-LOG 63400002 3300 eav139_f0s_cpu\\nEAV139-LOG 63364202 1800 eav139_order3_never\\n")
        before = self.log.read_text()
        r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu", T_SOUT=out.replace("eav139_order3_never", "eav139_f0k_gpu"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("eav139-log: 3 job(s) appended", r.stdout)
        self.assertEqual(self.log.read_text(), before + "63400001 3300 eav139_f0s_gpu\n"
                         "63400002 3300 eav139_f0s_cpu\n63364202 1800 eav139_f0k_gpu\n")
        time.sleep(1.1)
        mid = self.log.read_text()                               # the same lines again: nothing appended twice
        r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu", T_SOUT=out.replace("eav139_order3_never", "eav139_f0k_gpu"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("eav139-log: 0 job(s) appended", r.stdout)
        self.assertEqual(self.log.read_text(), mid)

    def test_a_failed_step_still_logs_its_jobs(self):
        # a STOP after an sbatch: the step's rc is kept, the job is logged first
        r = self.go(self.sha, TOK, "submit", M, BANKV, PARAMS, T_RC="2",
                    T_SOUT="EAV139-LOG 63400009 33300 eav139_f0p_gpu_001\\nSTOP x\\n")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertTrue(self.log.read_text().endswith("63400009 33300 eav139_f0p_gpu_001\n"))

    def test_a_malformed_log_line_refuses_and_appends_nothing(self):
        before = self.log.read_text()
        for i, line in enumerate(("EAV139-LOG 63400001 3300 eav139_order3", "EAV139-LOG 6340x 3300 eav139_f0s_gpu",
                                  "EAV139-LOG 63400001 eav139_f0s_gpu", "EAV139-LOG 63400001 3300 eav139_f0s_gpu extra", "EAV139-LOG 63400001 3300 eav139_f0p_gpu_01",
                                  "EAV139-LOG 63400001 3300 other_f0s_gpu", "EAV139-LOGX 1 2 eav139_f0s_gpu")):
            with self.subTest(line=line):
                time.sleep(1.1)
                r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu",
                            T_SOUT="EAV139-LOG 63400002 3300 eav139_f0k_cpu\\n" + line + "\\n")
                self.assertEqual(r.returncode, 7, r.stdout + r.stderr)
                self.assertIn("malformed EAV139-LOG", r.stdout)
                self.assertEqual(self.log.read_text(), before)

    def test_an_inherited_dry_run_switch_refuses(self):
        for v in ("1", "", "0"):
            with self.subTest(v=v):
                r = self.go(self.sha, TOK, "postfetch", M, "--check-only", ENS_DRY_RUN=v)
                self.assertEqual(r.returncode, 2, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_the_cert_gate_keeps_its_margin(self):
        # the gate itself (WALL + 900), not step()'s later re-check (wall + 300), must refuse (mutant K5)
        r = self.go(self.sha, TOK, "postfetch", M, "--check-only", T_CERT="1000")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("REFUSED: the NERSC cert has", r.stdout)
        r = self.go(self.sha, TOK, "postfetch", M, T_CERT="2500")      # 2500 < 1800 + 900, but >= 1800 + 300
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("REFUSED: the NERSC cert has", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())
        self.assertFalse((self.d / "out").exists())

    def test_the_cert_reads_fail_closed(self):
        self.assertEqual(self.go(self.sha, TOK, "postfetch", M, "--check-only", T_KEYGEN_RC="1").returncode, 4)
        self.assertEqual(self.go(self.sha, TOK, "postfetch", M, T_DATEFAIL_AT="2").returncode, 4)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_blinding(self):
        r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu", "--check-only")
        n = int(re.search(r"blinding: (\d+) bound package files", r.stdout).group(1))
        self.assertEqual(n, len(self.rows))
        self.assertGreaterEqual(n, 7)
        f = self.d / "repo" / F0 / "gates/tables/f0-reads.tsv"
        f.write_bytes(f.read_bytes() + b"\n")
        r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu", "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        f.write_bytes((REPO / F0 / "gates/tables/f0-reads.tsv").read_bytes())
        self.assertEqual(self.go(self.sha, TOK, "postfetch", M, "--check-only").returncode, 0)
        r = self.go(self.sha, TOK, "fetch", PWN, "--check-only")          # fetch reads no bound file
        self.assertNotIn("blinding:", r.stdout)

    def test_a_tape_line_in_a_bound_file_at_its_bound_sha_refuses(self):
        self.tape_line_refuses("/pscratch/x/.tape/y\n")

    def test_a_quoted_tape_path_in_a_bound_file_refuses(self):
        self.tape_line_refuses("p = '/pscratch/x/stage/.tape'\n")

    def tape_line_refuses(self, line):
        """past the sha check: the bound file carries a .tape path, the login copy binds THAT sha, and the launcher
        pins that login, so only the scan can refuse (rc 6)"""
        tab = self.d / "repo" / F0 / "gates/tables/f0-reads.tsv"
        old = sha(tab.read_bytes())
        tab.write_text(tab.read_text() + line)
        lg = self.pkg / "login_f0.sh"
        text = lg.read_text()
        self.assertEqual(text.count(old), 1)
        lg.write_text(text.replace(old, sha(tab.read_bytes())))
        c = self.pkg / "connect_f0.sh"
        ct, n = re.subn(r"^SL_SHA=.*$", f"SL_SHA={sha(lg.read_bytes())}", c.read_text(), flags=re.M)
        self.assertEqual(n, 1)
        c.write_text(ct)
        r = self.go(sha(c.read_bytes()), TOK, "smoke", M, BANKV, "gpu", "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn("tables/f0-reads.tsv names a .tape path", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_a_bound_file_behind_a_linked_directory_refuses(self):
        tables = self.d / "repo" / F0 / "gates/tables"
        moved = self.d / "elsewhere-tables"
        tables.rename(moved)
        tables.symlink_to(moved)                                  # the same bytes, reached through a link
        r = self.go(self.sha, TOK, "smoke", M, BANKV, "gpu", "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn("is not a regular file at its own path", r.stdout)

    def test_a_linked_script_source_refuses_before_its_snapshot(self):
        real = self.d / "fetch-copy.sh"
        shutil.copy(self.pkg / "fetch_f0.sh", real)
        (self.pkg / "fetch_f0.sh").unlink()
        (self.pkg / "fetch_f0.sh").symlink_to(real)               # the pinned bytes, through a link
        r = self.go(self.sha, TOK, "fetch", PWN, "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("fetch_f0.sh is not a regular file", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_sends_the_pinned_scripts_with_the_pinned_commands(self):
        for args, tail, script in (
                (("postfetch", M), f"exec timeout -k 150 1500 nice -n 19 bash -s {M} postfetch", "login_f0.sh"),
                (("smoke", M, BANKV, "gpu"), f"exec timeout -k 150 3000 nice -n 19 bash -s {M} smoke {BANKV} - gpu", "login_f0.sh"),
                (("packsmoke", M, BANKV, "cpu"), f"exec timeout -k 150 3000 nice -n 19 bash -s {M} packsmoke {BANKV} - cpu",
                 "login_f0.sh"),
                (("submit", M, BANKV, PARAMS), f"exec timeout -k 150 3000 nice -n 19 bash -s {M} submit {BANKV} - {PARAMS}",
                 "login_f0.sh"),
                (("fetch", PWN), f"exec timeout -k 10 900 nice -n 19 bash -s fetch {PWN}", "fetch_f0.sh")):
            with self.subTest(mode=args[0]):
                r = self.go(self.sha, TOK, *args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                line = (self.d / "ssh.log").read_text().splitlines()[-1]
                self.assertTrue(line.startswith("-F /dev/null "), line)
                self.assertTrue(line.endswith("saul.nersc.gov " + tail), line)
                self.assertEqual((self.d / "stdin").read_bytes(), (PKG_DIR / script).read_bytes())
                out = Path(re.search(r"^OUT=(.*)$", r.stdout, re.M).group(1))
                self.assertEqual((out / "s-rc.txt").read_text(), "0\n")
                self.assertEqual((out / "window.txt").read_text(), f"token {TOK}\n")
                time.sleep(1.1)

    def test_an_unwritable_step_record_is_not_a_success(self):
        if os.geteuid() == 0:
            self.skipTest("root writes through mode 500")
        r = self.go(self.sha, TOK, "postfetch", M, T_SSH_RO="1")
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertIn("STEP RECORD FAILED: could not write s-rc.txt (ssh rc 0)", r.stdout)
        for d in (self.d / "out").iterdir():
            d.chmod(0o700)

    def test_a_failed_ssh_is_the_launchers_exit(self):
        r = self.go(self.sha, TOK, "postfetch", M, T_RC="255")
        self.assertEqual(r.returncode, 255, r.stdout + r.stderr)
        out = Path(re.search(r"^OUT=(.*)$", r.stdout, re.M).group(1))
        self.assertEqual((out / "s-rc.txt").read_text(), "255\n")


FIND_SHIM = r'''import os, re, sys
# GNU find, only as fetch_f0.sh calls it: find PW -path PW/deploy -prune -o -type f -printf FORMAT, where FORMAT uses
# only %P %s %n and the escapes \t \n \0
a = sys.argv[1:]
root, skip, fmt = a[0], a[2], a[a.index("-printf") + 1]
assert a == [root, "-path", skip, "-prune", "-o", "-type", "f", "-printf", fmt], a
assert set(re.findall(r"%.", fmt)) <= {"%P", "%s", "%n"} and set(re.findall(r"\\.", fmt)) <= {"\\t", "\\n", "\\0"}, fmt
for d, dirs, files in os.walk(root):
    if d == skip:
        dirs[:] = []; continue
    dirs[:] = [x for x in dirs if os.path.join(d, x) != skip]
    for f in files:
        p = os.path.join(d, f)
        st = os.lstat(p)
        if not __import__("stat").S_ISREG(st.st_mode):
            continue
        out = fmt.replace("%P", os.path.relpath(p, root)).replace("%s", str(st.st_size)).replace("%n", str(st.st_nlink))
        sys.stdout.write(out.replace("\\t", "\t").replace("\\n", "\n").replace("\\0", "\0"))
extra = os.environ.get("T_FINDEXTRA")     # a record find listed before its directory was replaced (a race, planted)
if extra:
    st = os.stat(os.path.join(root, extra))
    sys.stdout.write(fmt.replace("%P", extra).replace("%s", str(st.st_size)).replace("%n", str(st.st_nlink))
                     .replace("\\t", "\t").replace("\\n", "\n").replace("\\0", "\0"))
'''


class Fetch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="f0-fetch-")).resolve()
        src = (PKG_DIR / "fetch_f0.sh").read_text()
        old = "PS=/pscratch/sd/j/josephrb\n"
        self.assertEqual(src.count(old), 1)
        self.script = self.d / "fetch.sh"
        self.script.write_text(src.replace(old, f"PS={self.d}/ps\n"))
        (self.d / "find.py").write_text(FIND_SHIM)
        fake_bin(self.d, "find", f'exec {sys.executable} {self.d}/find.py "$@"')
        fake_bin(self.d, "stat", 'if [ -n "${T_FDLIE:-}" ] && [ "$1" = -L ] && [ "$3" = %d:%i:%h ] && [[ $4 == /dev/fd/* ]]; then '
                                 'echo 0:0:1; exit 0; fi\n'
                                 f'if [ -n "${{T_PWLIE:-}}" ] && [ "$1" = -c ] && [ "$2" = %d:%i ] && [ -f {self.d}/pw.seen ]; then '
                                 'echo 0:0; exit 0; fi\n'
                                 f'[ "$1" = -c ] && [ "$2" = %d:%i ] && touch {self.d}/pw.seen\n'
                                 '[ "$1" = -c ] && [ "$2" = %d:%i ] && ! /usr/bin/stat --version >/dev/null 2>&1 && exec /usr/bin/stat -f %d:%i "$3"\n'
                                 '/usr/bin/stat --version >/dev/null 2>&1 && exec /usr/bin/stat "$@"\n'
                                 '[ "$1" = -c ] && [ "$2" = %h ] && exec /usr/bin/stat -f %l "$3"\n'
                                 '[ "$1" = -c ] && [ "$2" = %d:%i:%h ] && exec /usr/bin/stat -f %d:%i:%l "$3"\n'
                                 '[ "$1" = -L ] && [ "$2" = -c ] && [ "$3" = %d:%i:%h ] && exec /usr/bin/stat -L -f %d:%i:%l "$4"\n'
                                 '[ "$1" = -L ] && [ "$2" = -c ] && [ "$3" = %s ] && exec /usr/bin/stat -L -f %z "$4"; exit 1')
        # the pairs query (-X ... SubmitLine) answers from pairs.txt and is logged to sacct.log; the full query echoes
        # the full query (-j ids) is logged too and answers a header, then a job row and a batch step row per id (and
        # T_SACCT_EXTRA: a row of another job)
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {self.d}/sacct.log\n'
                                  f'if [ "$1" = -X ]; then [ -f {self.d}/pairs.txt ] && cat {self.d}/pairs.txt; exit ${{T_SACCT_RC:-0}}; fi\n'
                                  'ids=; prev=; for a; do [ "$prev" = -j ] && ids=$a; prev=$a; done\n'
                                  'echo "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"\n'
                                  'IFS=, read -r -a xs <<< "$ids"; for i in "${xs[@]}"; do echo "$i|j|COMPLETED|0:0|s|e|1|nid1||cpu=1"\n'
                                  '  echo "$i.batch|batch|COMPLETED|0:0|s|e|1|nid1|1K|cpu=1"; done\n'
                                  '[ -n "${T_SACCT_EXTRA:-}" ] && echo "$T_SACCT_EXTRA"; exit ${T_SACCT_FULLRC:-0}')
        fake_bin(self.d, "hostname", "echo login01")
        self.pw = self.d / "ps" / PWN

    def tearDown(self):
        shutil.rmtree(self.d)

    def sacct_log(self):
        f = self.d / "sacct.log"
        return f.read_text() if f.exists() else ""

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", **env)
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=60,
                              stdin=subprocess.DEVNULL)

    def smoke_pw(self):
        pw = self.pw
        (pw / "logs").mkdir(parents=True)
        (pw / "deploy/wrapper").mkdir(parents=True)
        (pw / "deploy/wrapper/secret.txt").write_text("deploy file")
        (pw / "jobids.txt").write_text("301 eav139_f0s_gpu\n")
        (pw / "census.json").write_text('{"schema": "f0-census/1"}\n')
        (pw / "census.sha256").write_text("ab" * 32 + "\n")
        (pw / "logs/login.log").write_text("login log\n")
        (pw / "logs/eav139_f0s_gpu_301.out").write_text("gpu job log\n")    # read 3 finding 10: the recorded job's own
        (pw / "logs/env-gpu-301.log").write_text("env log\n")
        (pw / "logs/eav139_f0s_cpu_301.out").write_text("stray cpu log\n")  # no recorded job of this name: not printed
        self.pairs(("301", "eav139_f0s_gpu", pw))
        (pw / "rerun-gpu-f4_genie_cv_half_s970000.json").write_text('{"verdict": "PASS"}\n')
        (pw / "manifest-gpu-f4_genie_cv_half_s970000.tsv").write_text("row\n")
        (pw / "out-cpu-f4_x").mkdir()
        (pw / "out-cpu-f4_x/f4_x.npz").write_bytes(b"NPZBYTES")
        return pw

    @staticmethod
    def submitline(n, pw, members=None):
        """The login's sbatch line for job name n, as sacct's SubmitLine prints it (space-joined): a smoke runs
        sbatch_f0_member.sh <PW> <M> <producer> <member> <pool>; a packsmoke or production pack sbatch_f0_pack.sh
        <PW> <M> <producer> <pool> <members...>."""
        pool = n.split("_")[2]
        q = "debug" if n.startswith(("eav139_f0s", "eav139_f0k")) else "regular"
        head = f"sbatch --parsable --hold -A m3246 -C {pool} -q {q} -t 00:15:00 -N 1 --exclusive --no-requeue -J {n} -o {pw}/logs/%x_%j.out"
        if n.startswith("eav139_f0s"):
            return f"{head} {pw}/job/sbatch_f0_member.sh {pw} {M} {'b' * 40} {(members or [SMOKE])[0]} {pool}"
        return f"{head} {pw}/job/sbatch_f0_pack.sh {pw} {M} {'b' * 40} {pool} {' '.join(members or ['f1_a'])}"

    def pairs(self, *rows):
        """sacct's answer to the pairs query: id|name|SubmitLine; a row is (id, name, pw[, members | a SubmitLine])."""
        out = []
        for r in rows:
            i, n, pw = r[:3]
            sl = r[3] if len(r) > 3 and isinstance(r[3], str) else self.submitline(n, pw, r[3] if len(r) > 3 else None)
            out.append(f"{i}|{n}|{sl}\n")
        (self.d / "pairs.txt").write_text("".join(out))

    def test_refusals(self):
        for args in ((), ("fetch",), ("fetch", "../x"), ("fetch", "eav139-f0-postfetch-20261214T120000Z"),
                     ("submit", PWN), ("fetch", PWN, "x"), ("fetch", PWN + "x"), ("fetch", PWN)):  # the last: no PW
            with self.subTest(args=args):
                self.assertEqual(self.go(*args).returncode, 2)

    def test_a_smoke_pw(self):
        self.smoke_pw()
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sacct -j 301 -P -o ", self.sacct_log())
        self.assertIn("== sacct 301\nJobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES\n"
                      "301|j|COMPLETED|0:0|s|e|1|nid1||cpu=1\n301.batch|batch|COMPLETED|", r.stdout)
        self.assertIn("sacct -X -n -P -j 301 -o JobID,JobName,SubmitLine", (self.d / "sacct.log").read_text())
        self.assertIn(f"job 301 eav139_f0s_gpu bound to this PW (members gpu:{SMOKE})", r.stdout)
        for f in ("jobids.txt", "logs/login.log", "logs/eav139_f0s_gpu_301.out", "logs/env-gpu-301.log", "census.json",
                  "census.sha256", "rerun-gpu-f4_genie_cv_half_s970000.json", "manifest-gpu-f4_genie_cv_half_s970000.tsv"):
            self.assertIn(f"== FILE {f} ", r.stdout)
        self.assertIn("gpu job log", r.stdout)
        self.assertNotIn("stray cpu log", r.stdout)
        self.assertNotIn("== FILE logs/eav139_f0s_cpu_301.out", r.stdout)
        self.assertIn(f"{sha(b'NPZBYTES')}\t8\tout-cpu-f4_x/f4_x.npz", r.stdout)
        self.assertNotIn("NPZBYTES", r.stdout)
        self.assertNotIn("secret.txt", r.stdout)
        self.assertNotIn("deploy file", r.stdout)

    def test_a_partial_submit_and_a_symlinked_log(self):
        pw = self.smoke_pw()
        (pw / "jobids.txt").unlink()
        (pw / "logs/login.log").unlink()
        (pw / "logs/login.log").symlink_to(pw / "deploy/wrapper/secret.txt")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("jobs: none recorded (partial submit)", r.stdout)
        self.assertNotIn("sacct -j", self.sacct_log())
        self.assertFalse((self.d / "sacct.log").exists())
        self.assertIn("== SKIPPED logs/login.log", r.stdout)
        self.assertIn("== SKIPPED logs/login.log (not a plain file:", r.stdout)     # walk's own refusal, not same()'s
        self.assertNotIn("deploy file", r.stdout)

    def test_an_npz_or_a_hard_linked_file_is_never_printed(self):
        pw = self.smoke_pw()                                     # a bound member named odd.npz; a hard-linked login log
        self.pairs(("301", "eav139_f0s_gpu", pw, ["odd.npz"]))
        (pw / "logs/member-gpu-odd.npz.log").write_bytes(b"LOGNPZ")
        (pw / "logs/login.log").unlink()
        (pw / "logs/login.log").write_text("hard linked\n")
        os.link(pw / "logs/login.log", self.d / "outside-link")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== SKIPPED logs/member-gpu-odd.npz.log", r.stdout)
        self.assertIn("== SKIPPED logs/login.log", r.stdout)
        self.assertNotIn("LOGNPZ", r.stdout)
        self.assertNotIn("hard linked", r.stdout)
        self.assertIn("hard-linked-not-read\t12\tlogs/login.log", r.stdout)

    def test_a_newline_name_never_reaches_an_outside_file(self):
        pw = self.smoke_pw()
        (self.d / "outside.npz").write_bytes(b"OUTSIDEARRAY")
        (pw / "logs/member-report").write_text("decoy\n")        # the first line of the name: a plain file
        (pw / "logs/member-report\nextra.log").symlink_to(self.d / "outside.npz")
        r = self.go("fetch", PWN)                             # read 4 finding 6: no member glob reaches it at all
        self.assertNotIn("OUTSIDEARRAY", r.stdout)
        self.assertNotIn(sha(b"OUTSIDEARRAY"), r.stdout)
        self.assertNotIn("== FILE logs/member-report", r.stdout)
        (pw / "logs/member-report\nextra.log").unlink()          # a hard link: the descriptor check alone passes it
        os.link(self.d / "outside.npz", pw / "logs/member-report\nextra.log")
        r = self.go("fetch", PWN)
        self.assertNotIn("OUTSIDEARRAY", r.stdout)
        self.assertNotIn("== FILE logs/member-report", r.stdout)
        self.assertIn("FETCH-ERROR a file name holds a newline (not read)", r.stdout)   # the MANIFEST's own refusal

    def test_a_linked_logs_directory_lists_nothing_under_it(self):
        pw = self.smoke_pw()
        (self.d / "outside").mkdir()
        (self.d / "outside/secret-name.log").write_text("OUTSIDE LOG\n")
        shutil.rmtree(pw / "logs")
        (pw / "logs").symlink_to(self.d / "outside")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== SKIPPED logs (not a plain directory", r.stdout)
        self.assertNotIn("secret-name", r.stdout)
        self.assertNotIn("OUTSIDE LOG", r.stdout)

    def test_only_the_logs_and_the_members_records_are_printed(self):
        pw = self.smoke_pw()
        (pw / "logs/product.npz.bak").write_bytes(b"BAKBYTES")
        (pw / "logs/notes.dat").write_text("DATBYTES\n")
        (pw / "rerun_cpu.json").write_text("OTHERREC\n")                    # not rerun-<pool>-<member>.json
        (pw / "rerun-gpu-f4_other.json").write_text("GPUREC\n")              # no bound line names it (read 4 f. 6)
        (pw / "job").mkdir()
        (pw / "job/jobs.tsv").write_text("000\teav139_f0s_gpu\tf0r4\n")
        (pw / "job/000.argv.json").write_text("ARGVBYTES\n")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for b in ("BAKBYTES", "DATBYTES", "OTHERREC", "ARGVBYTES", "GPUREC"):
            self.assertNotIn(b, r.stdout)
        self.assertIn('{"verdict": "PASS"}', r.stdout)                    # the bound member's record
        self.assertIn("== FILE job/jobs.tsv sha256=", r.stdout)
        self.assertIn(f"{sha(b'BAKBYTES')}\t8\tlogs/product.npz.bak", r.stdout)   # listed in the MANIFEST only

    def run_records(self, pw, member=SMOKE, job="301"):
        """A bound member's run records as the pack writes them: RUN-<writer>-<job>-<pid>.done and .SHA256SUMS, and
        ensemble-union/RUN-<writer>-<job>-<pid>.json, next to an npz product and its union npz."""
        od = pw / f"out-gpu-{member}"
        (od / "ensemble-union").mkdir(parents=True)
        st = f"RUN-s5p_nullexp-{job}-77"
        (od / f"{st}.done").write_text("DONEREC\n")
        (od / f"{st}.SHA256SUMS").write_text("SUMSREC\n")
        (od / f"ensemble-union/{st}.json").write_text('{"schema": "ensemble-run/1", "definition": "135"}\n')
        (od / f"{member}.npz").write_bytes(b"PRODNPZ")
        (od / f"ensemble-union/{member}.union.npz").write_bytes(b"UNIONNPZ")
        return od, st

    def rr_line(self, out):
        """The one RUN RECORDS v2 line: it must be exactly the form f0_preverdict.py parses (RUNREC), after the last
        run-record FILE section and right before the MANIFEST (counted as printed: read 1, findings 13-14)."""
        lines = out.split("\n")
        rr = [i for i, ln in enumerate(lines) if ln.startswith("== RUN RECORDS")]
        self.assertEqual(len(rr), 1, out)
        self.assertIsNotNone(PV.RUNREC.fullmatch(lines[rr[0]].encode()), lines[rr[0]])
        self.assertTrue(lines[rr[0] + 1].startswith("== MANIFEST "), lines[rr[0] + 1])
        files = [i for i, ln in enumerate(lines) if ln.startswith("== FILE out-gpu-")]
        self.assertTrue(all(i < rr[0] for i in files))
        return lines[rr[0]]

    def test_the_bound_members_run_records_are_printed(self):
        # D02 (B), DIR-RULING-F0-D02-SCOPE-1219: the run records reach the OUT; npz never does
        pw = self.smoke_pw()
        od, st = self.run_records(pw)
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for rel, body in ((f"{st}.done", "DONEREC\n"), (f"{st}.SHA256SUMS", "SUMSREC\n"),
                          (f"ensemble-union/{st}.json", '{"schema": "ensemble-run/1", "definition": "135"}\n')):
            self.assertIn(f"== FILE out-gpu-{SMOKE}/{rel} sha256={sha(body.encode())} bytes={len(body)}\n{body}\n",
                          r.stdout)
        n = len("DONEREC\n") + len("SUMSREC\n") + len('{"schema": "ensemble-run/1", "definition": "135"}\n')
        self.assertTrue(self.rr_line(r.stdout).startswith(f"== RUN RECORDS v2 files=3 bytes={n} ("))
        self.assertNotIn("PRODNPZ", r.stdout)
        self.assertNotIn("UNIONNPZ", r.stdout)
        self.assertIn(f"{sha(b'PRODNPZ')}\t7\tout-gpu-{SMOKE}/{SMOKE}.npz", r.stdout)

    def test_no_run_records_prints_zero(self):
        self.smoke_pw()
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=0 bytes=0 ("))
        self.assertNotIn("== SKIPPED out-gpu", r.stdout)                 # no out dir: nothing to skip

    def test_an_unbound_members_run_records_are_not_printed(self):
        pw = self.smoke_pw()
        self.run_records(pw, member="f4_other")
        (pw / "out-cpu-f4_x/RUN-s5p_nullexp-301-9.done").write_text("CPUDONE\n")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for b in ("DONEREC", "SUMSREC", "ensemble-run/1", "CPUDONE"):
            self.assertNotIn(b, r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=0 bytes=0 ("))

    def test_a_linked_record_or_directory_is_skipped_never_read(self):
        pw = self.smoke_pw()
        (self.d / "outside.json").write_text("OUTSIDEREC\n")
        od, st = self.run_records(pw)
        (od / f"{st}.done").unlink()
        (od / f"{st}.done").symlink_to(self.d / "outside.json")
        r = self.go("fetch", PWN)
        self.assertIn(f"== SKIPPED out-gpu-{SMOKE}/{st}.done (not a plain file:", r.stdout)
        self.assertNotIn("OUTSIDEREC", r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=2 "))
        shutil.rmtree(od / "ensemble-union")                   # a linked ensemble-union directory: checked BEFORE
        (self.d / "eu").mkdir()                                # it is listed, so no name under it is printed
        (self.d / "eu/RUN-leak-301-1.json").write_text("OUTSIDEEU\n")
        (od / "ensemble-union").symlink_to(self.d / "eu")
        r = self.go("fetch", PWN)
        self.assertIn(f"== SKIPPED out-gpu-{SMOKE}/ensemble-union (not a plain directory; nothing under it listed)",
                      r.stdout)
        self.assertNotIn("OUTSIDEEU", r.stdout)
        self.assertNotIn("RUN-leak", r.stdout)
        shutil.rmtree(od)                                      # a linked out dir
        (self.d / "od").mkdir()
        (self.d / f"od/{st}.done").write_text("OUTSIDEOD\n")
        od.symlink_to(self.d / "od")
        r = self.go("fetch", PWN)
        self.assertIn(f"== SKIPPED out-gpu-{SMOKE} (not a plain directory; nothing under it listed)", r.stdout)
        self.assertNotIn("OUTSIDEOD", r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=0 bytes=0 ("))

    def test_a_hard_linked_record_is_skipped(self):
        pw = self.smoke_pw()
        od, st = self.run_records(pw)
        os.link(od / f"{st}.SHA256SUMS", self.d / "outside-sums")
        r = self.go("fetch", PWN)
        self.assertIn(f"== SKIPPED out-gpu-{SMOKE}/{st}.SHA256SUMS (not a plain file:", r.stdout)
        self.assertNotIn("SUMSREC", r.stdout)

    def test_a_record_of_64_kib_or_more_is_skipped(self):
        pw = self.smoke_pw()
        od, st = self.run_records(pw)
        (od / f"ensemble-union/{st}.json").write_bytes(b"B" * 65536)
        (od / f"{st}.done").write_bytes(b"D" * 65535)               # the largest size read
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"== SKIPPED out-gpu-{SMOKE}/ensemble-union/{st}.json (64 KiB or more)", r.stdout)
        self.assertNotIn("B" * 100, r.stdout)
        self.assertIn(f"== FILE out-gpu-{SMOKE}/{st}.done sha256={sha(b'D' * 65535)} bytes=65535\n", r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith(
            f"== RUN RECORDS v2 files=2 bytes={65535 + len('SUMSREC' + chr(10))} ("))

    def test_an_unreadable_record_is_not_counted(self):
        # read 1, finding 13: the counts are of the records printed, not of the paths queued
        pw = self.smoke_pw()
        od, st = self.run_records(pw)
        (od / f"{st}.SHA256SUMS").chmod(0)
        try:
            r = self.go("fetch", PWN)
        finally:
            (od / f"{st}.SHA256SUMS").chmod(0o640)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertNotIn(f"== FILE out-gpu-{SMOKE}/{st}.SHA256SUMS", r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith(
            f"== RUN RECORDS v2 files=2 bytes={len('DONEREC' + chr(10)) + len('{"schema": "ensemble-run/1", "definition": "135"}' + chr(10))} ("))

    def test_a_record_name_outside_the_grammar_is_skipped_unnamed(self):
        # read 1, finding 11: a name the gate's FILE header cannot carry is never printed as one
        pw = self.smoke_pw()
        od, st = self.run_records(pw)
        (od / "RUN-bad name.done").write_text("BADNAME\n")
        r = self.go("fetch", PWN)
        self.assertIn(f"== SKIPPED out-gpu-{SMOKE} (a RUN- name outside [A-Za-z0-9_.-]; not named or read here, listed "
                      "in the MANIFEST)", r.stdout)
        self.assertNotIn("BADNAME", r.stdout)
        self.assertNotIn("== FILE out-gpu-" + SMOKE + "/RUN-bad", r.stdout)
        self.assertIn(f"\tout-gpu-{SMOKE}/RUN-bad name.done\n", r.stdout)        # the MANIFEST does list it
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=3 "))

    def test_a_record_name_not_of_the_record_form_is_skipped_by_name(self):
        # delta read finding 12: a RUN- name of legal characters but not RUN-<x>.done/.SHA256SUMS (RUN-.done, RUN-x.txt)
        # gets a SKIPPED line naming it, never silence
        pw = self.smoke_pw()
        od, st = self.run_records(pw)
        for n in ("RUN-.done", "RUN-x.txt"):
            (od / n).write_text("ODDNAME\n")
        r = self.go("fetch", PWN)
        for n in ("RUN-.done", "RUN-x.txt"):
            self.assertIn(f"== SKIPPED out-gpu-{SMOKE}/{n} (a RUN- name not of the run-record form; not read here, "
                          "listed in the MANIFEST)", r.stdout)
        self.assertNotIn("ODDNAME", r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=3 "))

    def test_a_record_name_holding_npz_is_skipped(self):
        pw = self.smoke_pw()
        od, st = self.run_records(pw)
        (od / "RUN-extra.npz.done").write_text("NPZNAME\n")
        r = self.go("fetch", PWN)
        self.assertIn(f"== SKIPPED out-gpu-{SMOKE}/RUN-extra.npz.done (not a plain file:", r.stdout)
        self.assertNotIn("NPZNAME", r.stdout)

    def test_a_failed_read_is_not_counted(self):
        # delta read finding 13: head's status counts, not only base64's
        pw = self.smoke_pw()
        self.run_records(pw)
        fake_bin(self.d, "head", '/usr/bin/head "$@"; exit 1')
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR read ", r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=0 bytes=0 ("))

    def test_a_failed_emission_is_not_counted(self):
        # delta read finding 13: a body that fails to print after its header is an error and is not counted
        pw = self.smoke_pw()
        self.run_records(pw)
        n = self.d / "b64.n"
        fake_bin(self.d, "base64", f'if [ "$1" = -d ]; then c=$(cat {n} 2>/dev/null || echo 0); c=$((c + 1)); '
                                   f'echo $c > {n}; if [ $((c % 3)) = 0 ]; then /usr/bin/base64 -d; exit 1; fi; fi\n'
                                   'exec /usr/bin/base64 "$@"')
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("(the section may be partial; not counted)", r.stdout)
        self.assertTrue(self.rr_line(r.stdout).startswith("== RUN RECORDS v2 files=0 bytes=0 ("))

    def test_a_manifest_name_with_a_tab_is_an_error(self):
        pw = self.smoke_pw()
        (pw / "logs/a\tb.txt").write_text("TAB\n")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR a file name holds a tab (not read)", r.stdout)
        self.assertNotIn("\tlogs/a\tb.txt", r.stdout)

    def test_a_failed_sacct_or_an_unreadable_file_is_rc_3(self):
        pw = self.smoke_pw()
        r = self.go("fetch", PWN, T_SACCT_RC="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR sacct (the pairs) rc 1", r.stdout)
        self.assertNotIn("sacct -j", self.sacct_log())                   # nothing bound: no accounting printed
        self.assertNotIn("gpu job log", r.stdout)
        r = self.go("fetch", PWN, T_SACCT_FULLRC="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR sacct rc 1", r.stdout)
        if os.geteuid() != 0:
            (pw / "manifest-gpu-f4_genie_cv_half_s970000.tsv").chmod(0)
            r = self.go("fetch", PWN)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertIn("FETCH-ERROR open", r.stdout)
            self.assertIn("rc=3", r.stdout.splitlines()[-1])     # the run reached its end line

    def test_a_descriptor_that_is_not_the_checked_file_is_never_read(self):
        self.smoke_pw()                                           # stat on the open descriptors names another file
        r = self.go("fetch", PWN, T_FDLIE="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("== SKIPPED logs/login.log (changed between the check and the read)", r.stdout)
        self.assertNotIn("login log", r.stdout)
        self.assertIn("FETCH-ERROR census.json changed or is not plain under PW (not read)", r.stdout)

    def test_a_replaced_pw_is_never_read(self):
        self.smoke_pw()                                           # PW's device:inode changes after the first look
        r = self.go("fetch", PWN, T_PWLIE="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        for b in ("login log", "cpu job log", '"schema"'):
            self.assertNotIn(b, r.stdout)
        self.assertIn("FETCH-ERROR jobids.txt is not a plain file (not read; sacct not asked)", r.stdout)
        self.assertNotIn("sacct -j", self.sacct_log())

    def test_a_directory_replaced_by_a_link_after_find_is_never_read(self):
        # same() alone passes this (lstat follows the linked directory to the descriptor's file): only walk's
        # per-component link check refuses it (mutant F2)
        pw = self.smoke_pw()
        (self.d / "outside-dir").mkdir()
        (self.d / "outside-dir/secret.txt").write_bytes(b"OUTSIDEDIRBYTES")
        (pw / "linkdir").symlink_to(self.d / "outside-dir")
        r = self.go("fetch", PWN, T_FINDEXTRA="linkdir/secret.txt")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR linkdir/secret.txt changed or is not plain under PW (not read)", r.stdout)
        self.assertNotIn(sha(b"OUTSIDEDIRBYTES"), r.stdout)

    def test_an_existing_pw_of_another_mode_is_refused_by_name(self):
        (self.d / "ps/eav139-f0-postfetch-20261214T120000Z").mkdir(parents=True)     # it exists (mutant F4)
        r = self.go("fetch", "eav139-f0-postfetch-20261214T120000Z")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("STOP not an F0 smoke, packsmoke or submit PW name", r.stdout)

    def test_a_linked_pw_stops_at_once(self):
        pw = self.smoke_pw()
        real = self.d / "real-pw"
        pw.rename(real)
        pw.symlink_to(real)                                       # a real smoke tree behind a link (mutant F6)
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(f"STOP no {pw}", r.stdout)

    def test_no_jobs_recorded(self):
        pw = self.smoke_pw()
        (pw / "jobids.txt").unlink()
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("jobs: none recorded (partial submit)", r.stdout)
        self.assertNotIn("sacct -j", self.sacct_log())

    def test_a_submit_pw_reads_every_job_named_for_its_mode(self):
        pw = self.d / "ps" / "eav139-f0-submit-20261214T120000Z"
        (pw / "logs").mkdir(parents=True)
        (pw / "jobids.txt").write_text("401 eav139_f0p_gpu_000\n402 eav139_f0p_gpu_001\n")
        (pw / "status").mkdir()
        (pw / "status/member-gpu-f1_a.rc").write_text("rc=0 end=x\n")
        (pw / "logs/member-gpu-f1_a.log").write_text("member log\n")
        (pw / "logs/eav139_f0p_gpu_001_402.out").write_text("job 402 out\n")
        self.pairs(("401", "eav139_f0p_gpu_000", pw), ("402", "eav139_f0p_gpu_001", pw))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sacct -j 401,402 -P -o ", self.sacct_log())
        for f in ("status/member-gpu-f1_a.rc", "logs/member-gpu-f1_a.log", "logs/eav139_f0p_gpu_001_402.out"):
            self.assertIn(f"== FILE {f} ", r.stdout)

    def test_a_pair_not_bound_to_this_pw_is_an_error_and_never_printed(self):
        pw = self.d / "ps" / "eav139-f0-submit-20261214T120000Z"          # read 3 finding 10
        (pw / "logs").mkdir(parents=True)
        (pw / "jobids.txt").write_text("401 eav139_f0p_gpu_000\n402 eav139_f0p_gpu_001\n")
        (pw / "logs/eav139_f0p_gpu_001_402.out").write_text("OLDER RUN OUT\n")
        older = self.d / "ps" / "eav139-f0-submit-20261213T120000Z"
        for rows, why in ((((401, "eav139_f0p_gpu_000", pw), (402, "eav139_f0p_gpu_001", older)), "sacct rows 1"),
                          (((401, "eav139_f0p_gpu_000", pw), (402, "eav139_f0p_gpu_009", pw)), "sacct rows 1"),
                          (((401, "eav139_f0p_gpu_000", pw), (402, "eav139_f0p_gpu_001", pw),
                            (402, "eav139_f0p_gpu_001", pw)), "sacct rows 2"),
                          (((401, "eav139_f0p_gpu_000", pw),), "sacct rows 0"),
                          # sacct's JobName column is another name, its SubmitLine this job's own line
                          (((401, "eav139_f0p_gpu_000", pw),
                            (402, "eav139_f0p_gpu_009", pw, self.submitline("eav139_f0p_gpu_001", pw))), "sacct rows 1")):
            with self.subTest(rows=rows):
                self.pairs(*rows)
                r = self.go("fetch", pw.name)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn(f"FETCH-ERROR job 402 eav139_f0p_gpu_001 is not bound to this PW ({why};", r.stdout)
                self.assertIn("sacct -j 401 -P -o ", self.sacct_log().splitlines()[-1])   # the bound pair only
                self.assertNotIn("OLDER RUN OUT", r.stdout)

    # ---------------------------------------------------------------- read 4 (findings 6 and 7)
    def test_a_submitline_with_this_pws_script_elsewhere_does_not_bind(self):
        pw = self.smoke_pw()
        good = self.submitline("eav139_f0s_gpu", pw)
        for sl in (good.replace(f" {pw}/job/sbatch_f0_member.sh", f" /tmp/other.sh {pw}/job/sbatch_f0_member.sh"),
                   good.replace(f"-o {pw}/logs/%x_%j.out", f"-o /tmp/%x_%j.out"),
                   good.replace("-J eav139_f0s_gpu", "-J eav139_f0s_cpu"),
                   good.replace(f"sbatch_f0_member.sh {pw} ", f"sbatch_f0_member.sh {pw}x "),
                   good[:-len(" gpu")] + " cpu",                                # the member run on the other pool
                   good + " extra",                                            # a word after the member's pool
                   good.replace(f" {SMOKE} ", " bad|name "),
                   good.replace("sbatch_f0_member.sh", "sbatch_f0_other.sh")):
            with self.subTest(sl=sl):
                self.pairs(("301", "eav139_f0s_gpu", pw, sl))
                r = self.go("fetch", PWN)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("FETCH-ERROR job 301 eav139_f0s_gpu is not bound to this PW (sacct rows 1;", r.stdout)
                self.assertNotIn("gpu job log", r.stdout)
                self.assertNotIn('{"verdict": "PASS"}', r.stdout)
                self.assertNotIn("sacct -j", self.sacct_log())

    def test_a_pack_binds_its_own_members_only(self):
        pw = self.d / "ps" / "eav139-f0-packsmoke-20261214T120000Z"
        (pw / "logs").mkdir(parents=True)
        (pw / "status").mkdir()
        (pw / "jobids.txt").write_text("501 eav139_f0k_cpu\n")
        for m in ("f4_a", "f4_b", "f4_z"):
            (pw / f"status/member-cpu-{m}.rc").write_text(f"rc=0 end={m}\n")
            (pw / f"logs/member-cpu-{m}.log").write_text(f"LOG {m}\n")
        (pw / "status/member-gpu-f4_a.rc").write_text("OTHERPOOL\n")
        self.pairs(("501", "eav139_f0k_cpu", pw, ["f4_a", "f4_b"]))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("job 501 eav139_f0k_cpu bound to this PW (members cpu:f4_a cpu:f4_b)", r.stdout)
        for m in ("f4_a", "f4_b"):
            self.assertIn(f"== FILE status/member-cpu-{m}.rc ", r.stdout)
            self.assertIn(f"LOG {m}", r.stdout)
        self.assertNotIn("LOG f4_z", r.stdout)
        self.assertNotIn("rc=0 end=f4_z", r.stdout)
        self.assertNotIn("OTHERPOOL", r.stdout)

    def test_a_sacct_row_of_an_unbound_job_is_an_error_and_never_printed(self):
        self.smoke_pw()
        for extra in ("999|other_job|COMPLETED|0:0|s|e|1|nid9||cpu=1", "999.batch|batch|FAILED|1:0|s|e|1|nid9||cpu=1",
                      "301x|j|COMPLETED|0:0|s|e|1|nid1||cpu=1", "garbage"):
            with self.subTest(extra=extra):
                r = self.go("fetch", PWN, T_SACCT_EXTRA=extra)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn(f"FETCH-ERROR sacct printed a row of a job not bound to this PW: [{extra.split('|')[0]}]",
                              r.stdout)
                self.assertNotIn(extra, r.stdout.replace(f"[{extra.split('|')[0]}]", ""))
                self.assertIn("301.batch|batch|COMPLETED", r.stdout)

    def test_a_ledger_whose_bytes_are_not_its_lines_is_never_printed(self):
        pw = self.smoke_pw()                                      # read 4 finding 7: a NUL, a lost or extra newline
        for raw in (b"301 eav139_f0s_gpu", b"301 eav139_f0s_gpu\n\n", b"301 eav139_f0s\x00_gpu\n",
                    b"301 eav139_f0s_gpu\n\x00", b""):
            with self.subTest(raw=raw):
                (pw / "jobids.txt").write_bytes(raw)
                r = self.go("fetch", PWN)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn(f"FETCH-ERROR jobids.txt is {len(raw)} bytes, its lines", r.stdout)
                self.assertNotIn("== FILE jobids.txt", r.stdout)
                self.assertNotIn("sacct -X", self.sacct_log())

    def test_a_ledger_that_is_a_fifo_is_never_opened(self):
        # read 4 finding 12 (F16): the walk refuses before any open; an open of a FIFO would block (the go() timeout)
        pw = self.smoke_pw()
        (pw / "jobids.txt").unlink()
        os.mkfifo(pw / "jobids.txt")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR jobids.txt is not a plain file (not read; sacct not asked)", r.stdout)
        self.assertNotIn("sacct -X", self.sacct_log())

    def test_an_invalid_ledger_is_never_printed(self):
        pw = self.smoke_pw()                                      # read 3 finding 11: a diagnostic, not the bytes
        (pw / "jobids.txt").write_text("301 eav139_f0s_gpu\n999 LEDGERSECRET\n")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertNotIn("LEDGERSECRET", r.stdout)
        self.assertNotIn("== FILE jobids.txt", r.stdout)
        self.assertIn("jobids.txt line 2 is not an id and a name of this PW's mode (the file is not printed)", r.stdout)

    def test_the_ledger_is_read_once_through_checked_descriptors(self):
        self.smoke_pw()                                           # the descriptors are not the walked file
        r = self.go("fetch", PWN, T_FDLIE="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR jobids.txt changed between the check and the read (not read; sacct not asked)",
                      r.stdout)
        self.assertNotIn("301 eav139_f0s_gpu", r.stdout)
        self.assertFalse((self.d / "sacct.log").exists())

    def test_a_job_line_of_another_form_asks_sacct_nothing(self):
        pw = self.smoke_pw()
        for bad in ("301 eav139_f0p_gpu_000", "301 eav139_f0s_gpu\n302 eav139_f0k_gpu", "301", "x eav139_f0s_gpu",
                    "301 eav139_f0s_gpu extra", "301  eav139_f0s_gpu", "", "301 other_lane"):
            with self.subTest(bad=bad):
                (pw / "jobids.txt").write_text(bad + "\n")
                r = self.go("fetch", PWN)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("FETCH-ERROR jobids.txt holds a line of another form (sacct not asked)", r.stdout)
                self.assertNotIn("sacct -j", self.sacct_log())


if __name__ == "__main__":
    unittest.main()
