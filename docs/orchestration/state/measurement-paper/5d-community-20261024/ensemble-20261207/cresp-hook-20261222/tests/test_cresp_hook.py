#!/usr/bin/env python3
"""Tests of cresp-hook-20261222 (local; no NERSC).   python3 -B tests/test_cresp_hook.py [-v]

- Generated: both scripts are what mk_hook.py writes from the committed arrays-a sources.
- Remote: hook_remote.sh runs on fake one-task PWs that arrays-a's own fixtures build at the classes' REAL members and
  reference digests; only its three path constants are rewritten, and sacct is a stub.
- Launcher: the gates, with ssh, the lock and the cert faked as arrays-a's launcher tests do.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path[:0] = [str(PKG.parent / "arrays-a-20261210/tests"), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402
import test_class_manifest_arrays_a as fx  # noqa: E402

STAMP = "20261211T010000Z"
TOKEN = "ACK-COV2D-T1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Generated(unittest.TestCase):
    def test_both_scripts_are_the_generators(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_hook.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_remote_script_carries_the_committed_hook_verbatim(self):
        hook = (PKG.parent / "arrays-a-20261210/class_manifest_arrays_a.py").read_bytes()
        raw = (PKG / "hook_remote.sh").read_bytes()
        self.assertEqual(raw.count(hook), 1)
        self.assertIn(b"\nHOOK_SHA=" + sha(hook).encode() + b"\n", raw)

    def test_the_script_around_the_hook_submits_cancels_and_deletes_nothing_in_the_pw(self):
        own = (PKG / "remote_head.sh").read_text() + (PKG / "remote_tail.sh").read_text()
        code = "\n".join(ln for ln in own.splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|ln|touch|rmdir|git)\b", code))
        self.assertEqual(re.findall(r"\brm\b.*", code), ["""rm -rf -- "$T"' EXIT"""])


class Remote(unittest.TestCase):
    def world(self, cls):
        """arrays-a's fixture for this class, at its real members; every record as the driver writes it"""
        base = {"cresp135": fx.CrespHook, "cresp139": fx.Cresp139Hook}[cls]
        case = base("test_the_validation_members_are_the_drivers")
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.addCleanup(case.tearDown)
        members = fx.REAL_VALIDATION_MEMBERS[cls]
        case.table["members"] = [{"name": n, "reference_sha256": d, **({"reference": f"refs/{n}.npz"} if cls == "cresp135" else {})}
                                 for n, d in members.items()]
        case.plan["classes"][cls]["members_per_task"] = 1
        case.validation_members = lambda: fx.REAL_VALIDATION_MEMBERS
        shutil.rmtree(case.pw)
        case.build(tasks=[[n] for n in members])
        for k, j in (("first", 101), ("main", 102), ("repeat", 103)):
            (case.pw / f"{k}.jobid").write_text(f"{j}\n")
        return case

    def run_remote(self, case, *argv, sacct=None, edit=None):
        d = case.t
        (d / "tmp").mkdir(exist_ok=True)
        n = len(case.table["members"])
        rows = ["101|first|COMPLETED|0:0"] + [f"{j}_{i}|x|COMPLETED|0:0" for j in (102, 103) for i in range(n)]
        fake_bin(d, "sacct", "cat <<'R'\n" + "\n".join(rows if sacct is None else sacct) + "\nR")
        src = (PKG / "hook_remote.sh").read_text()
        for k, v in dict(PS=d, PYL=sys.executable, TMPBASE=d / "tmp").items():
            src, m = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", src, count=1, flags=re.M)
            assert m == 1, k
        if edit:
            assert src.count(edit[0]) == 1, edit[0]
            src = src.replace(*edit)
        r = subprocess.run(["bash", "-s", *(argv or ("hook", case.pw.name))], input=src, capture_output=True, text=True,
                           env={**os.environ, "PATH": f"{d}/bin:{os.environ['PATH']}"}, timeout=120)
        self.assertEqual(list((d / "tmp").iterdir()), [], "the temporary directory was left behind")
        return r

    def test_both_classes_certify_and_print_their_tsvs(self):
        for cls, line in (("cresp135", "VALIDATION PASS: cresp135, 1 member(s) certified here"),
                          ("cresp139", "CERTIFIED: cresp139, 11 of 11 C_resp rows certified here")):
            with self.subTest(cls=cls):
                case = self.world(cls)
                r = self.run_remote(case)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(len(re.findall(rf"^{re.escape(line)}", r.stdout, re.M)), 1, r.stdout)
                for f in ("class-manifest.tsv", "class-repeats.tsv"):
                    m = re.search(rf"^== FILE {f} sha256=([0-9a-f]{{64}}) bytes=(\d+)\n(.*?)^== END {f}$", r.stdout, re.M | re.S)
                    self.assertEqual((sha(m[3].encode()), str(len(m[3].encode()))), (m[1], m[2]))
                    self.assertEqual(r.stdout.count(m[1]), 3 if f == "class-repeats.tsv" else 2)   # the hook's own line too
                self.assertRegex(r.stdout, r"(?m)^PW unchanged: \d+ entries")

    def test_a_product_changed_after_its_marker_is_refused_with_the_hooks_code(self):
        case = self.world("cresp135")
        next(case.pw.glob("main/task-0/*/product/*.npz")).write_bytes(b"other")
        r = self.run_remote(case)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP: ", r.stdout)
        self.assertNotIn("VALIDATION PASS", r.stdout)
        self.assertNotIn("== FILE", r.stdout)

    def test_jobs_that_are_not_all_completed_stop_before_the_hook(self):
        case = self.world("cresp135")
        ok = ["101|a|COMPLETED|0:0", "102_0|b|COMPLETED|0:0", "103_0|c|COMPLETED|0:0"]
        for name, rows in {"running": [*ok[:2], "103_0|c|RUNNING|0:0"], "failed": [ok[0], "102_0|b|FAILED|1:0", ok[2]],
                           "pending range": [*ok[:2], "103_[0-3]|c|PENDING|0:0"], "missing": ok[:2], "none": [],
                           "nonzero exit": [*ok[:2], "103_0|c|COMPLETED|0:9"]}.items():
            with self.subTest(name):
                r = self.run_remote(case, sacct=rows)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertNotIn("HOOK STDOUT", r.stdout)

    def test_bad_names_and_pws_stop(self):
        case = self.world("cresp135")
        for argv in (("hook",), ("run", case.pw.name), ("hook", f"ensemble-arraysa-setA139-{STAMP}"), ("hook", "../x"),
                     ("hook", f"ensemble-debug-arraysa-cresp135-{STAMP}"), ("hook", "ensemble-arraysa-cresp135-20990101T000000Z")):
            with self.subTest(argv):
                self.assertEqual(self.run_remote(case, *argv).returncode, 2)
        (case.pw / "ENS-DEBUG-PW.json").write_text("{}")
        self.assertIn("is a debug PW", self.run_remote(case).stdout)
        (case.pw / "ENS-DEBUG-PW.json").unlink()
        (case.pw / "main.jobid").write_text("101\n")
        self.assertIn("recorded twice", self.run_remote(case).stdout)

    def test_a_changed_hook_never_runs(self):
        r = self.run_remote(self.world("cresp135"), edit=("VALIDATION_CLASSES = (", "VALIDATION_CLASSES =  ("))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("HOOK STDOUT", r.stdout)

    def test_a_pw_that_changes_during_the_hook_is_an_error_not_a_pass(self):
        case = self.world("cresp135")
        r = self.run_remote(case, edit=('echo "== HOOK STDERR"', 'touch "$PW/new"; echo "== HOOK STDERR"'))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("HOOK-ERROR the PW listing changed", r.stdout)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("cresphook-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "hook_remote.sh", self.pkg)
        src = (PKG / "connect_hook.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / "connect_hook.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_hook.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_hook.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        pw = f"ensemble-arraysa-cresp135-{STAMP}"
        self.refused(3, "0" * 64, TOKEN, "hook", pw)
        self.refused(2, self.sha, "nope", "hook", pw)
        self.refused(3, self.sha, "ACK-COV2D-T2", "hook", pw)
        self.refused(4, self.sha, TOKEN, "hook", pw, T_CERT="1000")
        for bad in (("hook",), ("hook", pw, "x"), ("fetch", pw), ("submit", pw), ("hook", pw + ";ls"), ("hook", f"ensemble-arraysa-seeds-{STAMP}"),
                    ("hook", f"ensemble-debug-arraysa-cresp135-{STAMP}")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        for cls in ("cresp135", "cresp139"):
            self.refused(0, self.sha, TOKEN, "hook", f"ensemble-arraysa-{cls}-{STAMP}", "--check-only")

    def test_a_changed_remote_script_refuses(self):
        with (self.pkg / "hook_remote.sh").open("a") as fh:
            fh.write("#\n")
        self.refused(3, self.sha, TOKEN, "hook", f"ensemble-arraysa-cresp135-{STAMP}")

    def test_a_tape_path_in_the_snapshot_refuses(self):
        p = self.pkg / "hook_remote.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "hook", f"ensemble-arraysa-cresp135-{STAMP}")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        pw = f"ensemble-arraysa-cresp135-{STAMP}"
        r = self.go(self.sha, TOKEN, "hook", pw, T_RC="2")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)          # the remote's code comes back
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith(f"saul.nersc.gov exec timeout -k 10 900 nice -n 19 bash -s hook {pw}"), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "hook_remote.sh").read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^hook-\d{8}T\d{6}Z$")
        self.assertEqual((out / "s.out").read_text(), "remote\n")
        self.assertNotIn("\nremote\n", r.stdout)                        # unread: only the rc is shown


if __name__ == "__main__":
    unittest.main()
