#!/usr/bin/env python3
"""Tests of the POT_Total read's launcher (connect_potread.sh) and fetch (fetch_potread.sh), built from the F0
launcher and fetch tests (lane/eav139-f0-launch-20261214), every case that applies to these two modes kept.

The launcher runs RENDERED (power predicate + portability block, by fill_potread_pins.py), with only its
environment-bound constants rewritten for a sandbox; ssh, pmset, ssh-keygen and date are fakes. On the fleet VM the
power predicate's Linux arm reads fleet-hosts.txt from a sandbox checkout (fleet_test_support.fleet_checkout); a host
that is not listed skips these tests by design. The fetch runs with PS rewritten and fakes for find (GNU -printf),
stat on macOS, sacct and hostname.
    python3 -B tests/test_potread_connect.py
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
REPO = PKG_DIR.parents[5]
_fts = importlib.util.spec_from_file_location("fleet_test_support", REPO / "docs/orchestration/fleet-power/fleet_test_support.py")
fts = importlib.util.module_from_spec(_fts)
_fts.loader.exec_module(fts)
sys.path.insert(0, str(PKG_DIR))
import fill_potread_pins as fill  # noqa: E402

PKG = PKG_DIR.relative_to(REPO).as_posix()          # .../eavail139/potread-20261214
M = "c" * 40
TOK = "ACK-COV2D-T1"
PWN = "eav139-potread-20261214T120000Z"

def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_bin(d: Path, name: str, body: str) -> None:
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


def bound_rows() -> list:
    text = (PKG_DIR / "login_potread.sh").read_text()
    return [l.split("  ", 1)[1] for l in text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()]


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("pot-conn-")).resolve()
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("login_potread.sh", "fetch_potread.sh"):
            shutil.copy(PKG_DIR / f, self.pkg / f)
        src = (PKG_DIR / "connect_potread.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_potread.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        self.rows = [r for r in bound_rows() if r.startswith(PKG + "/")]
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
                                f'[ -n "${{T_SSH_RO:-}}" ] && chmod 500 {self.d}/out/*/; exit ${{T_RC:-0}}')
        self.sha = sha((self.pkg / "connect_potread.sh").read_bytes())

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("EAV139_EXEMPT_JOBS", "ENS_DRY_RUN")}
        e.update(PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_potread.sh"), *args], capture_output=True, text=True,
                              env=e, timeout=60, stdin=subprocess.DEVNULL)

    def test_gates(self):
        self.assertEqual(self.go("0" * 64, TOK, "submit", M).returncode, 3)
        self.assertEqual(self.go(self.sha, "nope", "submit", M).returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2", "submit", M).returncode, 3)
        for bad in (("submit", "abc"), ("submit",), ("submit", M, "x"), ("submit", "C" * 40), ("smoke", M),
                    ("postfetch", M), ("fetch", "eav139-f0-smoke-20261214T120000Z"), ("fetch", "eav139-potread-x"),
                    ("fetch", "../etc"), ("fetch", PWN + "/.."), ("fetch",), ("other",)):
            with self.subTest(args=bad):
                self.assertEqual(self.go(self.sha, TOK, *bad).returncode, 2)
        self.assertEqual(self.go(self.sha, TOK, "submit", M, T_CERT="1000").returncode, 4)
        for args in (("submit", M), ("fetch", PWN)):
            with self.subTest(ok=args):
                r = self.go(self.sha, TOK, *args, "--check-only")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists())
        with open(self.pkg / "login_potread.sh", "a") as fh:
            fh.write("\n")
        self.assertEqual(self.go(self.sha, TOK, "submit", M, "--check-only").returncode, 3)

    def test_exempt_jobs_reach_only_the_submit_and_are_checked(self):
        for x in ("123:other", ""):                              # set at all, even empty, refuses
            with self.subTest(x=x):
                r = self.go(self.sha, TOK, "fetch", PWN, "--check-only", EAV139_EXEMPT_JOBS=x)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("takes no exemptions", r.stdout)
        for x, why in (("123:x  456:y", "single-space"), ("123:x,456:y", "single-space"), (" 123:x", "single-space"),
                       ("123:x ", "single-space"), ("123", "single-space"), ("123:x\n456:y", "single-space"),
                       ("123:other 456:eav139_b3p", "may not exempt our own job")):
            with self.subTest(x=x):
                r = self.go(self.sha, TOK, "submit", M, "--check-only", EAV139_EXEMPT_JOBS=x)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(why, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())
        for x, sent in (("", "-"), ("123:other_lane", "123:other_lane"), ("123:a 456_7:b", "123:a,456_7:b")):
            with self.subTest(sent=sent):
                r = self.go(self.sha, TOK, "submit", M, EAV139_EXEMPT_JOBS=x)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                line = (self.d / "ssh.log").read_text().splitlines()[-1]
                self.assertTrue(line.endswith(f"saul.nersc.gov exec env -u BASH_ENV -u ENV timeout -k 150 1500 nice -n 19 bash -s {M} submit {sent}"), line)
                time.sleep(1.1)
        r = self.go(self.sha, TOK, "submit", M)                  # unset: '-'
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith(f"bash -s {M} submit -"))

    def test_an_inherited_dry_run_switch_refuses(self):
        for v in ("1", "", "0"):
            with self.subTest(v=v):
                r = self.go(self.sha, TOK, "submit", M, "--check-only", ENS_DRY_RUN=v)
                self.assertEqual(r.returncode, 2, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_the_cert_gate_keeps_its_margin(self):
        # the gate itself (WALL + 900), not step()'s later re-check (wall + 300), must refuse (mutant K5)
        r = self.go(self.sha, TOK, "submit", M, "--check-only", T_CERT="1000")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("REFUSED: the NERSC cert has", r.stdout)
        r = self.go(self.sha, TOK, "submit", M, T_CERT="2500")         # 2500 < 1800 + 900, but >= 1800 + 300
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("REFUSED: the NERSC cert has", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())
        self.assertFalse((self.d / "out").exists())

    def test_the_cert_reads_fail_closed(self):
        self.assertEqual(self.go(self.sha, TOK, "submit", M, "--check-only", T_KEYGEN_RC="1").returncode, 4)
        self.assertEqual(self.go(self.sha, TOK, "submit", M, T_DATEFAIL_AT="2").returncode, 4)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_blinding(self):
        r = self.go(self.sha, TOK, "submit", M, "--check-only")
        n = int(re.search(r"blinding: (\d+) bound package files", r.stdout).group(1))
        self.assertEqual(n, len(self.rows))
        self.assertEqual(n, 4)                                   # reader, job, readset, expected table
        f = self.d / "repo" / PKG / "readset-potread.tsv"
        f.write_bytes(f.read_bytes() + b"\n")
        r = self.go(self.sha, TOK, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        f.write_bytes((REPO / PKG / "readset-potread.tsv").read_bytes())
        self.assertEqual(self.go(self.sha, TOK, "submit", M, "--check-only").returncode, 0)
        r = self.go(self.sha, TOK, "fetch", PWN, "--check-only")          # fetch reads no bound file
        self.assertNotIn("blinding:", r.stdout)

    def test_a_tape_line_in_a_bound_file_at_its_bound_sha_refuses(self):
        self.tape_line_refuses("/pscratch/x/.tape/y\n")

    def test_a_quoted_tape_path_in_a_bound_file_refuses(self):
        self.tape_line_refuses("p = '/pscratch/x/stage/.tape'\n")

    def tape_line_refuses(self, line):
        """past the sha check: the bound file carries a .tape path, the login copy binds THAT sha, and the launcher
        pins that login, so only the scan can refuse (rc 6)"""
        tab = self.d / "repo" / PKG / "readset-potread.tsv"
        old = sha(tab.read_bytes())
        tab.write_text(tab.read_text() + line)
        lg = self.pkg / "login_potread.sh"
        text = lg.read_text()
        self.assertEqual(text.count(old), 1)
        lg.write_text(text.replace(old, sha(tab.read_bytes())))
        c = self.pkg / "connect_potread.sh"
        ct, n = re.subn(r"^SL_SHA=.*$", f"SL_SHA={sha(lg.read_bytes())}", c.read_text(), flags=re.M)
        self.assertEqual(n, 1)
        c.write_text(ct)
        r = self.go(sha(c.read_bytes()), TOK, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn("readset-potread.tsv names a .tape path", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_a_bound_file_behind_a_linked_directory_refuses(self):
        pkg = self.d / "repo" / PKG
        moved = self.d / "elsewhere-pkg"
        pkg.rename(moved)
        pkg.symlink_to(moved)                                     # the same bytes, reached through a link
        r = self.go(self.sha, TOK, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn("is not a regular file at its own path", r.stdout)

    def test_a_linked_script_source_refuses_before_its_snapshot(self):
        real = self.d / "fetch-copy.sh"
        shutil.copy(self.pkg / "fetch_potread.sh", real)
        (self.pkg / "fetch_potread.sh").unlink()
        (self.pkg / "fetch_potread.sh").symlink_to(real)               # the pinned bytes, through a link
        r = self.go(self.sha, TOK, "fetch", PWN, "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("fetch_potread.sh is not a regular file", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_sends_the_pinned_scripts_with_the_pinned_commands(self):
        for args, tail, script in (
                (("submit", M), f"exec env -u BASH_ENV -u ENV timeout -k 150 1500 nice -n 19 bash -s {M} submit -", "login_potread.sh"),
                (("fetch", PWN), f"exec env -u BASH_ENV -u ENV timeout -k 10 900 nice -n 19 bash -s fetch {PWN}", "fetch_potread.sh")):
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
        r = self.go(self.sha, TOK, "submit", M, T_SSH_RO="1")
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertIn("STEP RECORD FAILED: could not write s-rc.txt (ssh rc 0)", r.stdout)
        for d in (self.d / "out").iterdir():
            d.chmod(0o700)

    def test_a_failed_ssh_is_the_launchers_exit(self):
        r = self.go(self.sha, TOK, "submit", M, T_RC="255")
        self.assertEqual(r.returncode, 255, r.stdout + r.stderr)
        out = Path(re.search(r"^OUT=(.*)$", r.stdout, re.M).group(1))
        self.assertEqual((out / "s-rc.txt").read_text(), "255\n")


FIND_SHIM = r'''import os, re, sys
# GNU find, only as fetch_potread.sh calls it: find PW -path PW/deploy -prune -o -type f -printf FORMAT, where FORMAT uses
# only %P %s %n and the escapes \t \n \0
a = sys.argv[1:]
root, fmt = a[0], a[a.index("-printf") + 1]
skips = {a[3], a[6]}
assert a == [root, "(", "-path", a[3], "-o", "-path", a[6], ")", "-prune", "-o", "-type", "f", "-printf", fmt], a
assert skips == {root + "/deploy", root + "/out.partial"}, skips
assert set(re.findall(r"%.", fmt)) <= {"%P", "%s", "%n"} and set(re.findall(r"\\.", fmt)) <= {"\\t", "\\n", "\\0"}, fmt
for d, dirs, files in os.walk(root):
    if d in skips:
        dirs[:] = []; continue
    dirs[:] = [x for x in dirs if os.path.join(d, x) not in skips]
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
        self.d = Path(tempfile.mkdtemp(prefix="pot-fetch-")).resolve()
        src = (PKG_DIR / "fetch_potread.sh").read_text()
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
        fake_bin(self.d, "sacct", 'echo "sacct $*"; exit ${T_SACCT_RC:-0}')
        fake_bin(self.d, "hostname", "echo login01")
        self.pw = self.d / "ps" / PWN

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", **env)
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=60,
                              stdin=subprocess.DEVNULL)

    def smoke_pw(self):
        pw = self.pw
        (pw / "logs").mkdir(parents=True)
        (pw / "deploy/wrapper").mkdir(parents=True)
        (pw / "deploy/wrapper/secret.txt").write_text("deploy file")
        (pw / "job").mkdir()
        (pw / "job/sbatch_potread.sh").write_text("#!/bin/bash\n")
        (pw / "job.jobid").write_text("401\n")
        (pw / "bound.sha256").write_text("ab" * 32 + "  x\n")
        (pw / "logs/login.log").write_text("login log\n")
        (pw / "logs/job-401.out").write_text("job log\n")
        (pw / "logs/job-401.err").write_text("job err\n")
        (pw / "logs/sbatch-line.txt").write_text("sbatch line\n")
        (pw / "logs/cancel.txt").write_text("cancel record\n")
        (pw / "logs/tee.rc").write_text("0\n")
        (pw / "logs/env-401.log").write_text("env log\n")
        (pw / "out").mkdir()
        (pw / "out/potread.tsv").write_text("playlist\tpath\n1A\t/x\n")
        (pw / "out/potread-summary.json").write_text('{"verdict": "REFUTED"}\n')
        return pw

    def test_refusals(self):
        for args in ((), ("fetch",), ("fetch", "../x"), ("fetch", "eav139-f0-smoke-20261214T120000Z"),
                     ("submit", PWN), ("fetch", PWN, "x"), ("fetch", PWN + "x"), ("fetch", PWN)):  # the last: no PW
            with self.subTest(args=args):
                self.assertEqual(self.go(*args).returncode, 2)

    def test_a_potread_pw(self):
        self.smoke_pw()
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sacct -j 401 -P --name=eav139_potread -o ", r.stdout)
        files = ("logs/login.log", "logs/cancel.txt", "logs/sbatch-line.txt", "logs/tee.rc", "logs/job-401.out",
                 "logs/job-401.err", "logs/env-401.log", "bound.sha256", "out/potread.tsv", "out/potread-summary.json")
        self.assertEqual(re.findall(r"^== FILE (\S+) sha256=", r.stdout, re.M), list(files))   # exact names, in order
        self.assertIn('{"verdict": "REFUTED"}', r.stdout)
        self.assertIn("job err", r.stdout)
        self.assertNotIn("secret.txt", r.stdout)
        self.assertNotIn("deploy file", r.stdout)
        self.assertIn("\tjob/sbatch_potread.sh", r.stdout)        # listed in the MANIFEST, not printed

    def test_a_symlinked_log_or_output_is_skipped(self):
        pw = self.smoke_pw()
        (pw / "logs/cancel.txt").unlink()
        (pw / "logs/cancel.txt").symlink_to(pw / "deploy/wrapper/secret.txt")
        (pw / "out/potread-summary.json").unlink()
        (pw / "out/potread-summary.json").symlink_to(pw / "deploy/wrapper/secret.txt")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== SKIPPED logs/cancel.txt (not a plain file:", r.stdout)
        self.assertIn("== SKIPPED out/potread-summary.json (not a plain file:", r.stdout)
        self.assertNotIn("deploy file", r.stdout)

    def test_a_linked_out_directory_is_never_read(self):
        pw = self.smoke_pw()
        (self.d / "outside-out").mkdir()
        (self.d / "outside-out/potread.tsv").write_text("OUTSIDE TSV\n")
        shutil.rmtree(pw / "out")
        (pw / "out").symlink_to(self.d / "outside-out")
        r = self.go("fetch", PWN)
        self.assertNotIn("OUTSIDE TSV", r.stdout)
        self.assertIn("== SKIPPED out/potread.tsv", r.stdout)

    def test_an_npz_or_a_hard_linked_file_is_never_printed(self):
        pw = self.smoke_pw()
        (pw / "logs/odd.npz.log").write_bytes(b"LOGNPZ")
        (pw / "logs/cancel.txt").write_text("hard linked\n")
        os.link(pw / "logs/cancel.txt", self.d / "outside-link")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("== FILE logs/odd.npz.log", r.stdout)
        self.assertIn("== SKIPPED logs/cancel.txt", r.stdout)
        self.assertNotIn("LOGNPZ", r.stdout)
        self.assertNotIn("hard linked", r.stdout)
        self.assertIn("hard-linked-not-read\t12\tlogs/cancel.txt", r.stdout)
        self.assertIn("npz-not-read\t6\tlogs/odd.npz.log", r.stdout)
        self.assertNotIn(sha(b"LOGNPZ"), r.stdout)

    def test_a_newline_name_never_reaches_an_outside_file(self):
        pw = self.smoke_pw()
        (self.d / "outside.npz").write_bytes(b"OUTSIDEARRAY")
        (pw / "logs/report").write_text("decoy\n")
        (pw / "logs/report\nextra.out").symlink_to(self.d / "outside.npz")
        r = self.go("fetch", PWN)
        self.assertNotIn("OUTSIDEARRAY", r.stdout)
        self.assertNotIn(sha(b"OUTSIDEARRAY"), r.stdout)              # a symlink: not a log name, not in find -type f
        (pw / "logs/report\nextra.out").unlink()
        os.link(self.d / "outside.npz", pw / "logs/report\nextra.out")
        r = self.go("fetch", PWN)
        self.assertNotIn("OUTSIDEARRAY", r.stdout)
        self.assertIn("FETCH-ERROR a file name holds a newline (not read)", r.stdout)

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

    def test_only_the_named_logs_and_outputs_are_printed(self):
        pw = self.smoke_pw()
        (pw / "logs/notes.dat").write_text("DATBYTES\n")
        (pw / "out/other.json").write_text("OTHEROUT\n")
        for n in ("job-402.out", "env-402.log", "extra.log", "extra.txt", "x.err"):    # read 1, finding 14: no glob
            (pw / "logs" / n).write_text(f"EXTRA {n}\n")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for b in ("DATBYTES", "OTHEROUT", "EXTRA "):
            self.assertNotIn(b, r.stdout)
        self.assertIn("\tlogs/job-402.out", r.stdout)                                    # in the MANIFEST only
        self.assertIn(f"{sha(b'OTHEROUT' + bytes([10]))}\t9\tout/other.json", r.stdout)   # in the MANIFEST only

    def test_a_partial_or_half_published_result_is_rc_3(self):
        # read 2, new 5: out.partial present, or only one of the two results
        pw = self.smoke_pw()
        (pw / "out.partial").mkdir()
        (pw / "out.partial/potread.tsv").write_text("PARTIALROWS\n")
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR out.partial is present", r.stdout)
        self.assertNotIn("out.partial/potread.tsv", r.stdout)                         # pruned from the MANIFEST
        shutil.rmtree(pw / "out.partial")
        (pw / "out/potread.tsv").unlink()
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR only one of the two results is present", r.stdout)

    def test_a_failed_sacct_or_an_unreadable_file_is_rc_3(self):
        pw = self.smoke_pw()
        r = self.go("fetch", PWN, T_SACCT_RC="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR sacct rc 1", r.stdout)
        if os.geteuid() != 0:
            (pw / "out/potread.tsv").chmod(0)
            r = self.go("fetch", PWN)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertIn("FETCH-ERROR open", r.stdout)
            self.assertIn("rc=3", r.stdout.splitlines()[-1])

    def test_a_descriptor_that_is_not_the_checked_file_is_never_read(self):
        self.smoke_pw()
        r = self.go("fetch", PWN, T_FDLIE="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("== SKIPPED logs/login.log (changed between the check and the read)", r.stdout)
        self.assertNotIn("login log", r.stdout)
        self.assertIn("FETCH-ERROR bound.sha256 changed or is not plain under PW (not read)", r.stdout)
        self.assertIn("job: SKIPPED (changed between the check and the read)", r.stdout)     # the id file too
        self.assertNotIn("sacct -j", r.stdout)

    def test_a_replaced_pw_is_never_read(self):
        self.smoke_pw()
        r = self.go("fetch", PWN, T_PWLIE="1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        for b in ("login log", "job log", '"verdict"'):
            self.assertNotIn(b, r.stdout)
        self.assertIn("job: SKIPPED (not a plain file)", r.stdout)

    def test_a_directory_replaced_by_a_link_after_find_is_never_read(self):
        pw = self.smoke_pw()
        (self.d / "outside-dir").mkdir()
        (self.d / "outside-dir/secret.txt").write_bytes(b"OUTSIDEDIRBYTES")
        (pw / "linkdir").symlink_to(self.d / "outside-dir")
        r = self.go("fetch", PWN, T_FINDEXTRA="linkdir/secret.txt")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("FETCH-ERROR linkdir/secret.txt changed or is not plain under PW (not read)", r.stdout)
        self.assertNotIn(sha(b"OUTSIDEDIRBYTES"), r.stdout)

    def test_an_existing_pw_of_another_package_is_refused_by_name(self):
        (self.d / "ps/eav139-f0-smoke-20261214T120000Z").mkdir(parents=True)
        r = self.go("fetch", "eav139-f0-smoke-20261214T120000Z")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("STOP not a potread PW name", r.stdout)

    def test_a_linked_pw_stops_at_once(self):
        pw = self.smoke_pw()
        real = self.d / "real-pw"
        pw.rename(real)
        pw.symlink_to(real)
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(f"STOP no {pw}", r.stdout)

    def test_no_job_recorded_and_an_unreadable_id(self):
        pw = self.smoke_pw()
        (pw / "job.jobid").unlink()
        r = self.go("fetch", PWN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("job: none recorded (no job.jobid: no submit, or its receipt was lost", r.stdout)
        self.assertNotIn("sacct -j", r.stdout)
        self.assertIn("sacct -X -P -S now-14days --name=eav139_potread -o ", r.stdout)   # read 1, finding 8
        for bad in ("401; rm -rf x\n", "401\n402\n", "", "4" * 70 + "\n", "401\n" + "\n" * 62 + "402\n",
                    "4\x0001\n", "401\n\n"):
            (pw / "job.jobid").write_bytes(bad.encode())
            r = self.go("fetch", PWN)
            self.assertIn("job: unreadable id file", r.stdout, repr(bad))
            self.assertNotIn("sacct -j", r.stdout)
            self.assertNotIn("== FILE logs/job-", r.stdout)                                  # no id: no job logs


if __name__ == "__main__":
    unittest.main()
