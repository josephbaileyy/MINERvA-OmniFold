#!/usr/bin/env python3
"""Tests of the fetch of ENS1's single runs, on made-up files; no network. python3 -B test_fetch_runs.py"""
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
sys.dont_write_bytecode = True
import mk_fetch as M  # noqa: E402

TOKEN = "ACK-COV2D-TEST-1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Made(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        self.root = self.d / "ps" / M.ROOT
        self.files = {}
        for i in range(7):
            sub = "refs/runs/control/closure/T" if i == 6 else f"runs/closure/T{i % 2}"
            p = self.root / sub / f"r_k{i:03d}.npz"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(os.urandom(300 + i))
            self.files[f"{sub}/{p.name}"] = p.read_bytes()
        (self.root / "runs/closure/T0/not-listed.npz").write_bytes(b"x")
        self.listing = "".join(f"{sha(b)}  {self.root}/{n}\n" for n, b in self.files.items())

    def script(self, n=7, listing=None):
        return M.fetch(listing or self.listing, str(self.d / "ps"), n)

    def run_it(self, script, *args):
        return subprocess.run(["bash", "-s", *(args or ("fetch", M.ROOT))], input=script.encode(), capture_output=True, cwd="/")


class TheFetch(Made):
    def test_all_right(self):
        r = self.run_it(self.script())
        self.assertEqual(r.returncode, 0, r.stderr)
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
            got = {m.name: t.extractfile(m).read() for m in t.getmembers()}
            self.assertTrue(all(m.isreg() for m in t.getmembers()))
        self.assertEqual(got, self.files)
        self.assertIn(b"all 7 files are right", r.stderr)
        self.assertIn(b"tar_rc=0", r.stderr)

    def refused(self, r, word):
        self.assertEqual((r.returncode, r.stdout), (3, b""), r.stderr)
        self.assertIn(word, r.stderr)

    def test_a_changed_file(self):
        name = list(self.files)[3]
        b = bytearray(self.files[name]); b[5] ^= 1
        (self.root / name).write_bytes(b)
        self.refused(self.run_it(self.script()), b"STOP a file is missing or changed")

    def test_a_missing_file(self):
        (self.root / list(self.files)[6]).unlink()
        self.refused(self.run_it(self.script()), b"STOP a file is missing or changed")

    def test_another_list(self):
        s = self.script(); self.refused(self.run_it(s.replace("r_k001.npz", "r_k002.npz", 1)), b"STOP the list")
        self.refused(self.run_it(self.script(n=8)), b"STOP the list")
        self.refused(self.run_it(self.script(listing=self.listing.replace(f"{self.root}/runs/closure/T0/r_k000", "/elsewhere/r_k000"))), b"STOP the list")

    def test_a_link_comes_as_its_file(self):
        name = list(self.files)[2]; p = self.root / name
        p.rename(self.d / "far"); p.symlink_to(self.d / "far")
        r = self.run_it(self.script())
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
            self.assertEqual(t.extractfile(name).read(), self.files[name])

    def test_other_arguments(self):
        (self.d / "ps/other").mkdir()
        for a in (("fetch", "other"), ("submit", M.ROOT), ("fetch",)):
            r = self.run_it(self.script(), *a)
            self.assertEqual((r.returncode, r.stdout[:10]), (2, b"STOP usage"))

    def test_nothing_is_changed(self):
        def state():
            return sorted((str(p), p.lstat().st_mtime_ns, p.lstat().st_size) for p in self.root.rglob("*"))
        before = state(); self.run_it(self.script()); self.assertEqual(before, state())


class TheFiles(unittest.TestCase):
    def test_made_by_the_program(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_fetch.py"), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "OK\n"), r.stderr)

    def test_the_list(self):
        rows = [r.split("  ") for r in (PKG / "FILES.sha256").read_text().splitlines()]
        self.assertEqual(len({p for _, p in rows}), 1649)
        base = f"{M.SCRATCH}/{M.ROOT}/"
        single = [p for _, p in rows if p.startswith(base + "runs/closure/")]
        truths = {p.split("/")[-2] for p in single}
        self.assertEqual((len(single), len(truths)), (1632, 17))
        want = {f"{base}runs/closure/{t}/ens1_{t}_k{k:03d}_s991000.npz" for t in truths for k in range(1, 97)}
        want |= {f"{base}refs/runs/control/closure/{t}/stab_control_{t}_s991000.npz" for t in truths}
        self.assertEqual({p for _, p in rows}, want)

    def test_the_list_is_the_committed_one(self):
        ens, fd = PKG.parent, PKG.parents[2]
        old = {}
        for f, pre in ((ens / "receipts/stage2-a1/post/runs-SHA256SUMS", ""), (fd / "receipts-stab-a1r/full/SHA256SUMS", "refs/")):
            for r in f.read_text().splitlines():
                h, n = r.split(None, 1)
                old[pre + n] = h
        for r in (PKG / "FILES.sha256").read_text().splitlines():
            h, p = r.split("  ")
            self.assertEqual(old[p[len(f"{M.SCRATCH}/{M.ROOT}/"):]], h)


class TheLauncher(unittest.TestCase):
    """The launcher with its constants on made-up ones, and a stand-in for ssh."""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        (self.d / "lock").write_text(f"token={TOKEN}\n")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.d / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.d / "k")], check=True)
        self.cert("+5h")
        self.ssh = self.d / "ssh"
        self.ssh.write_text(f'#!/bin/bash\nprintf "%s\\n" "$@" > {self.d}/args\ncat > {self.d}/sent\necho out; echo err >&2; exit 0\n')
        self.ssh.chmod(0o755)
        # a small repository, so that the power check finds the committed list of hosts
        self.pkg = self.d / "repo/pkg"
        self.pkg.mkdir(parents=True)
        mid = Path("/etc/machine-id").read_text().strip()
        h = self.d / "repo/docs/orchestration/fleet-hosts.txt"
        h.parent.mkdir(parents=True); h.write_text(f"{mid}\ttest\ta\tb\n")
        g = ["git", "-C", str(self.d / "repo"), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "init", "-q", str(self.d / "repo")], check=True)
        subprocess.run([*g, "add", "."], check=True); subprocess.run([*g, "commit", "-qm", "t"], check=True)
        s = (PKG / "connect_runs.sh").read_text()
        snap = self.d / "snap"; snap.mkdir(mode=0o700)
        for key, val in {"SSH": self.ssh, "LOCK": self.d / "lock", "CERT": self.d / "k-cert.pub", "KEY": self.d / "k", "OUTROOT": self.d / "out",
                         "CAFF": "/usr/bin/env", "SNAPROOT": Path.home() / ".cache", "STOPFILE": self.d / "STOP"}.items():
            i = s.index(f"\n{key}=") + 1
            s = s[:i] + f"{key}={val}" + s[s.index("\n", i):]
        # the folder of the private copies has to lie in folders of ours alone, which /tmp is not
        self.snap = Path(tempfile.mkdtemp(prefix="ens1f-", dir=self.private())); self.addCleanup(self.rm_snap)
        s = s.replace(f"SNAPROOT={Path.home() / '.cache'}", f"SNAPROOT={self.snap}")
        self.con = self.pkg / "connect_runs.sh"; self.con.write_text(s)
        (self.pkg / "fetch_runs.sh").write_bytes((PKG / "fetch_runs.sh").read_bytes())

    @staticmethod
    def private():
        p = Path.home() / ".fleet-snap"
        if not p.is_dir():
            raise unittest.SkipTest("no private folder for the snapshot on this machine")
        return p

    def rm_snap(self):
        self.assertEqual(list(self.snap.iterdir()), [], "the launcher left its private copy")
        self.snap.rmdir()

    def cert(self, until):
        subprocess.run(["ssh-keygen", "-q", "-s", str(self.d / "ca"), "-I", "t", "-V", f"-1h:{until}", str(self.d / "k.pub")], check=True)

    def go(self, *args, sha_=None, token=TOKEN):
        args = args or ("fetch", M.ROOT)
        return subprocess.run(["bash", str(self.con), sha_ or sha(self.con.read_bytes()), token, *args], capture_output=True, text=True)

    def no_connect(self, r, code, word):
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); self.assertIn(word, r.stdout)
        self.assertFalse((self.d / "args").exists()); self.assertFalse((self.d / "out").exists())

    def test_one_connection_with_the_pinned_script(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.d / "sent").read_bytes(), (PKG / "fetch_runs.sh").read_bytes())
        a = (self.d / "args").read_text().splitlines()
        self.assertEqual(a[-2:], ["saul.nersc.gov", f"exec timeout -k 10 1500 nice -n 19 bash -s fetch {M.ROOT}"])
        (out,) = (self.d / "out").iterdir()
        self.assertEqual(((out / "s.out").read_text(), (out / "s.err").read_text(), (out / "s-rc.txt").read_text()), ("out\n", "err\n", "0\n"))
        self.assertEqual((out.stat().st_mode & 0o777, (out / "s.out").stat().st_mode & 0o777), (0o700, 0o600))
        self.assertNotIn("out\n", r.stdout.replace("s.out", ""))

    def test_check_only(self):
        self.no_connect(self.go("fetch", M.ROOT, "--check-only"), 0, "check-only: no connect made")

    def test_the_stop_file(self):
        (self.d / "STOP").write_text("")
        self.no_connect(self.go(), 3, "no new NERSC step")
        (self.d / "STOP").unlink(); (self.d / "STOP").symlink_to("nowhere")
        self.no_connect(self.go(), 3, "no new NERSC step")

    def test_refusals(self):
        self.no_connect(self.go("submit"), 2, "usage")
        self.no_connect(self.go("fetch", "other"), 2, "not ENS1's root")
        self.no_connect(self.go(sha_="0" * 64), 3, "not the GO's")
        self.no_connect(self.go(token="ACK-COV2D-OTHER"), 3, "no held cov2d window")
        with open(self.pkg / "fetch_runs.sh", "a") as f:
            f.write("\n")
        self.no_connect(self.go(), 3, "not the pinned")

    def test_a_key_that_ends_too_soon(self):
        self.cert("+40m")
        self.no_connect(self.go(), 4, "the NERSC cert has")

    def test_the_real_constants(self):
        s = (PKG / "connect_runs.sh").read_text()
        for line in ("SSH=/usr/bin/ssh", "OUTROOT=/Users/josephbailey/estimators-data/ens1-runs", "STOPFILE=/home/agent/director-tools/hub/NERSC-STOP",
                     "HOST_L=saul.nersc.gov", f"SF_SHA={sha((PKG / 'fetch_runs.sh').read_bytes())}"):
            self.assertEqual(s.count(f"\n{line}\n"), 1, line)


if __name__ == "__main__":
    unittest.main(verbosity=2)
