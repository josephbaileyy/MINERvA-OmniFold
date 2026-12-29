#!/usr/bin/env python3
"""Tests of the product fetch: the script, the launcher with a stand-in ssh, and unpack.py, on made-up files. No NERSC, no real product.

    python3 -B tests/test_ltp.py [-v]        (outside the repository: LT_REPO=<a clone with main>)
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = os.environ.get("LT_REPO") or str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_ltp as MK  # noqa: E402
import unpack as U  # noqa: E402

NAME = "lt139-20261227T141927Z"
HOSTS = "docs/orchestration/fleet-hosts.txt"
TOKEN = "ACK-COV2D-TEST-1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Fetch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(subprocess.run, ["rm", "-rf", str(self.d)])
        self.pw, self.pins = self.d / "ps" / NAME, {}
        self.real = (PKG / "fetch_products.sh").read_text()
        self.lists, self.small, self.most = U.declared(PKG / "fetch_products.sh")
        for log, (pin, n) in self.lists.items():
            top, rows = log.split("/")[0], []
            for i in range(n):
                p = f"runs/B0S/t{i % 4}/x_{log[-5:].replace('-', '_')}_s{i}.npz"
                f = self.pw / top / p
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(f"{log} {i}".encode() * 50)
                rows.append(f"{sha(f.read_bytes())}  {p}\n")
            (self.pw / log).mkdir(parents=True)
            (self.pw / log / "DONE").write_text("{}\n")
            (self.pw / log / "SHA256SUMS").write_text("".join(rows))
        for f in self.small:
            (self.pw / f).write_text("{}\n")
        (self.pw / "run/stage").mkdir()
        (self.pw / "run/stage/input.npz").write_bytes(b"a copied input that stays")
        self.pin()

    def pin(self):
        t = self.real.replace("\nP=/pscratch/sd/j/josephrb\n", f"\nP={self.d}/ps\n")
        for log, (pin, _) in self.lists.items():
            self.assertEqual(t.count(pin), 1)
            t = t.replace(pin, sha((self.pw / log / "SHA256SUMS").read_bytes()))
        self.script = self.d / "fetch_products.sh"
        self.script.write_text(t)

    def fetch(self, *argv):
        return subprocess.run(["bash", "-s", *(argv or ("fetch", NAME))], input=self.script.read_bytes(), capture_output=True, timeout=100)

    def stops(self, why, rc=3):
        r = self.fetch()
        self.assertEqual((r.returncode, r.stdout), (rc, b""), r.stderr[-800:])
        self.assertIn(why, r.stderr.decode())

    def out(self, tar, rc="0"):
        o = self.d / "out"
        shutil.rmtree(o, ignore_errors=True)
        o.mkdir()
        (o / "s.out").write_bytes(tar)
        (o / "s-rc.txt").write_text(rc + "\n")
        return o

    def refuses(self, why, tar=None, **kw):
        run = self.d / "RUN"
        with self.assertRaises(SystemExit) as e:
            U.unpack(self.out(tar) if tar is not None else self.d / "out", run, self.script, **{"keep": 0, **kw})
        self.assertIn(why, str(e.exception))
        self.assertFalse(run.exists())
        if run.with_name("RUN.partial").exists():
            shutil.rmtree(run.with_name("RUN.partial"))

    def test_the_way_home(self):
        before = {f: (f.stat().st_mtime_ns, f.read_bytes()) for f in self.pw.rglob("*") if f.is_file()}
        r = self.fetch()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("files=140 ", r.stderr.decode())
        line = U.unpack(self.out(r.stdout), self.d / "RUN", self.script, keep=0)
        self.assertIn("OK 130 products as listed, 10 other files", line)
        home = {f.relative_to(self.d / "RUN") for f in (self.d / "RUN").rglob("*") if f.is_file()}
        self.assertEqual(home, {f.relative_to(self.pw) for f in before} - {Path("run/stage/input.npz")})
        for f in home:
            self.assertEqual((self.d / "RUN" / f).read_bytes(), (self.pw / f).read_bytes())
        self.assertEqual((self.d / "RUN").stat().st_mode & 0o777, 0o700)
        self.assertEqual(before, {f: (f.stat().st_mtime_ns, f.read_bytes()) for f in self.pw.rglob("*") if f.is_file()})
        with self.assertRaises(SystemExit):  # never a second time over the first
            U.unpack(self.d / "out", self.d / "RUN", self.script, keep=0)

    def test_what_the_script_refuses(self):
        log = "run/log-mainA"
        lst = self.pw / log / "SHA256SUMS"
        good = lst.read_text()
        p = self.pw / "run" / good.splitlines()[3][66:]
        raw = p.read_bytes()
        p.write_bytes(raw + b"x")
        self.stops("a product is not the one")
        p.unlink()
        self.stops("not a plain file")
        p.symlink_to(self.pw / "run/stage/input.npz")
        self.stops("not a plain file")
        p.unlink()
        p.write_bytes(raw)
        lst.write_text(good.replace("a", "b", 1))
        self.stops("not the pinned one")
        for bad, why in ((good + good.splitlines()[0] + "\n", "names 33"), (good.replace("runs/", "stage/", 1), "names no product"),
                         (good.replace("runs/B0S", "runs/../stage", 1), "names no product"), ("".join(good.splitlines(True)[1:]), "names 31"),
                         ("".join(good.splitlines(True)[1:]) + good.splitlines()[5] + "\n", "named twice")):
            lst.write_text(bad)
            self.pin()
            self.stops(why)
        lst.write_text(good)
        self.pin()
        (self.pw / "rule/log-check/DONE").unlink()
        self.stops("DONE is not a readable")
        (self.pw / "rule/log-check/DONE").write_text("{}\n")
        self.script.write_text(self.script.read_text().replace("\nMAX=300000000 ", "\nMAX=1000 "))
        self.stops("are more than 1000")
        self.assertEqual(self.fetch("fetch", "../x").returncode, 2)
        self.assertEqual(self.fetch("submit").returncode, 2)

    def test_what_unpack_refuses(self):
        tar = self.fetch().stdout
        self.refuses("too large", tar, keep=10 ** 18)
        self.out(tar, "3")
        self.refuses("did not end with 0")
        i = tar.index(b"run/log-dry2 5" * 3)
        self.refuses("not the ones their jobs listed", tar[:i] + b"R" + tar[i + 1:])
        os.mkdir(self.d / "y")
        (self.d / "t.tar").write_bytes(tar)

        def changed(*argv):
            t = self.d / "t2.tar"
            shutil.copy(self.d / "t.tar", t)
            subprocess.run(["tar", *argv[:1], "-f", str(t), "-C", str(self.pw), *argv[1:]], check=True)
            return t.read_bytes()
        self.refuses("1 files too many, 0 missing", changed("-r", "run/stage/input.npz"))
        self.refuses("0 files too many, 1 missing", changed("--delete", "rule/manifest.json"))
        self.refuses("not a plain file of this test", changed("-r", "rule/manifest.json"))  # twice
        self.refuses("not a plain file of this test", changed("-r", "--no-recursion", "run/stage"))
        self.refuses("is not the pinned one", changed("--delete", "run/log-dry1/SHA256SUMS"))
        os.symlink("/etc/passwd", self.pw / "run/z")
        self.refuses("not a plain file of this test", changed("-r", "run/z"))

    def test_the_launcher(self):
        self.assertEqual((PKG / "connect_lt139p.sh").read_bytes(), MK.launcher((PKG / "fetch_products.sh").read_bytes()))
        git = shutil.which("git")
        here = self.d / "repo/a/b/c/d/e/f/g"
        here.mkdir(parents=True)
        hosts = self.d / "repo" / HOSTS
        hosts.parent.mkdir(parents=True)
        hosts.write_bytes(subprocess.run([git, "-C", REPO, "show", f"HEAD:{HOSTS}"], capture_output=True, check=True).stdout)
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([git, "-C", str(self.d / "repo"), *a], check=True)
        # a made-up certificate, so that the launcher's own time check runs
        for a in (["-q", "-t", "ed25519", "-N", "", "-f", "ca"], ["-q", "-t", "ed25519", "-N", "", "-f", "me"], ["-q", "-s", "ca", "-I", "t", "-n", "t", "-V", "+1d", "me.pub"]):
            subprocess.run(["ssh-keygen", *a], cwd=self.d, check=True)
        (self.d / "lock").write_text(f"token={TOKEN}\n")
        ssh = self.d / "ssh"
        ssh.write_text(f'#!/bin/bash\necho "$@" >> {self.d}/asked\nexec bash -c "${{@: -1}}"\n')
        ssh.chmod(0o755)
        con = MK.launcher(self.script.read_bytes()).decode()
        for k, v in {"SSH": ssh, "LOCK": self.d / "lock", "CERT": self.d / "me-cert.pub", "KEY": self.d / "me", "OUTROOT": self.d / "closed"}.items():
            con, n = re.subn(rf"^{k}=.*$", f"{k}={v}", con, flags=re.M)
            self.assertEqual(n, 1, k)
        c = here / "connect_lt139p.sh"

        def run(text, *argv, go=None):
            c.write_text(text)
            return subprocess.run(["bash", str(c), go or sha(text.encode()), *argv], capture_output=True, text=True, timeout=100)
        shutil.copy(self.script, here / "fetch_products.sh")
        for r in (run(con, TOKEN, "submit"), run(con, TOKEN, "fetch", "lt139-x"), run(con, "ACK-COV2D-OTHER", "fetch", NAME), run(con, TOKEN, "fetch", NAME, go="0" * 64),
                  run(con.replace("-ge 16000000", "-ge 160000000000"), TOKEN, "fetch", NAME)):
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("REFUSED", r.stdout)
        r = run(con, TOKEN, "fetch", NAME, "--check-only")
        self.assertEqual((r.returncode, "no connect made" in r.stdout), (0, True), r.stdout + r.stderr)
        self.assertFalse((self.d / "asked").exists() or (self.d / "closed").exists())
        r = run(con, TOKEN, "fetch", NAME)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len((self.d / "asked").read_text().splitlines()), 1)
        out = next((self.d / "closed").iterdir())
        self.assertEqual(out.stat().st_mode & 0o777, 0o700)
        self.assertIn("OK 130 products", U.unpack(out, self.d / "closed" / "RUN", self.script, keep=0))


if __name__ == "__main__":
    unittest.main()
