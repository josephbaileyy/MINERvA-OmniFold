#!/usr/bin/env python3
"""Tests of w-products-20270102 on made-up files: python3 -B tests/test_wproducts.py"""
import hashlib
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[5]
sys.path[:0] = [str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
PW = "wstudy-20261226T020924Z"
TOKEN = "ACK-COV2D-T1"
FILES = [r.split("\t") for r in (PKG / "files.tsv").read_text().splitlines()]
CLOSURES = [r.split("\t") for r in (PKG / "closures.tsv").read_text().splitlines()]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Package(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_wproducts.py"), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.count("OK ")), (0, 2), r.stdout + r.stderr)

    def test_the_lists(self):
        self.assertEqual((len({n for *_, n in FILES}), len({p for _, p in CLOSURES})), (33, 72))
        # the job wrote products.sha256 itself; its own sum is in the record of the fetch of 26 December 2026
        self.assertEqual(sha("".join(f"{s}  {n}\n" for s, _, n in FILES).encode()), "a4bf4367f251c92a6250d76a1b704aa03cdf36a9bdb10031bb28d69f09f00bf6")
        self.assertLess(sum(int(n) for _, n, _ in FILES), 50_000_000)
        truths = {}
        for cell, p in CLOSURES:
            truths.setdefault(cell, set()).add(p.split("/closure/")[1].split("/")[0])
        self.assertEqual(sorted(truths), ["T0B0", "T0R", "T1B0", "T1R"])
        self.assertTrue(all(t == truths["T1R"] and len(t) == 18 and "nominal" in t for t in truths.values()))

    def test_the_remote_script_only_reads(self):
        src = (PKG / "home_remote.sh").read_text()
        code = "\n".join(ln for ln in src.splitlines() if not ln.startswith("#"))
        self.assertNotRegex(code, r"\b(rm|mv|cp|touch|mkdir|ln|chmod|sbatch|srun|scancel|tee|find|hsi|htar)\b")
        self.assertEqual(re.findall(r"(?<![<>&\d])>{1,2}(?!&2|\()\s*\S+", code), [])


class Remote(unittest.TestCase):
    """home_remote.sh against a made-up scratch folder whose products have the sums the edited list names."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps = self.d / "ps"
        self.src = (PKG / "home_remote.sh").read_text().replace(f"P={P}\n", f"P={self.ps}\n")
        for i, (s, n, name) in enumerate(FILES):
            f = self.ps / PW / "products" / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"product %d\n" % i)
            row = f"{s}\t{n}\t{name}\n"
            self.assertEqual(self.src.count(row), 1)
            self.src = self.src.replace(row, f"{sha(f.read_bytes())}\t{f.stat().st_size}\t{name}\n")
        for i, (_, p) in enumerate(CLOSURES):
            f = self.ps / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"c" * (i + 1))
            os.utime(f, (1_790_000_000 + i, 1_780_000_000 + i))
        self.one = self.ps / PW / "products" / FILES[4][2]

    def go(self, *args):
        r = subprocess.run(["bash", "-s", *(args or ("home",))], input=self.src.encode(), capture_output=True, timeout=120)
        return r.returncode, r.stdout, r.stderr.decode()

    def state(self):
        return {str(p): (p.lstat().st_atime_ns, p.lstat().st_mtime_ns, p.lstat().st_size) for p in self.ps.rglob("*") if not p.is_dir()}

    def test_all_33_come_and_nothing_changes(self):
        for p in (self.ps / PW / "products").iterdir():
            os.utime(p, (1_700_000_000, 1_790_000_000))              # an old access time, which a plain read would move
        before = self.state()
        rc, out, err = self.go()
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.state(), before)
        with tarfile.open(fileobj=io.BytesIO(out)) as t:
            got = {m.name: t.extractfile(m).read() for m in t}
        self.assertEqual(got, {f"{PW}/products/{n}": (self.ps / PW / "products" / n).read_bytes() for *_, n in FILES})
        want = [f"CLOSURE {c} {i + 1} {1_790_000_000 + i} {1_780_000_000 + i} {p}" for i, (c, p) in enumerate(CLOSURES)]
        self.assertEqual([ln for ln in err.splitlines() if ln.startswith("CLOSURE")], want)
        self.assertRegex(err, r"files=33 closures=72 missing=0 rc=0\n$")

    def test_a_wrong_product_sends_nothing(self):
        good = self.one.read_bytes()

        def link():
            self.one.rename(self.d / "aside")
            self.one.symlink_to(self.d / "aside")
        for what, change in {"other bytes": lambda: self.one.write_bytes(good[:-1] + b"x"), "longer": lambda: self.one.write_bytes(good + b"x"),
                             "gone": self.one.unlink, "a link": link}.items():
            with self.subTest(what):
                change()
                rc, out, err = self.go()
                self.assertEqual((rc, out), (3, b""), err)
                self.assertIn(f"FETCH-ERROR {self.one.name}", err)
                self.assertEqual(err.count("\nCLOSURE "), 72)        # the list still comes
                self.one.unlink(missing_ok=True)
                self.one.write_bytes(good)

    def test_the_size_counts_on_its_own(self):
        n = len(self.one.read_bytes())
        self.src = self.src.replace(f"\t{n}\t{self.one.name}\n", f"\t{n + 1}\t{self.one.name}\n")
        self.assertEqual(self.go()[:2], (3, b""))

    def test_a_missing_closure_is_named_and_the_products_still_come(self):
        gone, link = (self.ps / CLOSURES[i][1] for i in (7, 40))
        gone.unlink()
        link.unlink()
        link.symlink_to(self.one)
        rc, out, err = self.go()
        self.assertEqual(rc, 4)
        self.assertEqual(len(tarfile.open(fileobj=io.BytesIO(out)).getmembers()), 33)
        self.assertEqual(re.findall(r"^CLOSURE-MISSING \S+ (\S+)$", err, re.M), [CLOSURES[7][1], CLOSURES[40][1]])
        self.assertIn("closures=70 missing=2 rc=4", err)

    def test_a_tar_that_fails_is_seen(self):
        fake_bin(self.d, "tar", "exit 1")
        self.src = f"PATH={self.d}/bin:$PATH\n" + self.src
        rc, _, err = self.go()
        self.assertEqual(rc, 3)
        self.assertIn("FETCH-ERROR tar", err)

    def test_usage(self):
        for bad in (("fetch",), ("home", "x"), ("",)):
            self.assertEqual(self.go(*bad)[:2], (2, b""))


class Unpack(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        shutil.copy(PKG / "unpack.py", self.d)
        self.data = {n: b"product %d\n" % i for i, (*_, n) in enumerate(FILES)}
        (self.d / "files.tsv").write_text("".join(f"{sha(b)}\t{len(b)}\t{n}\n" for n, b in self.data.items()))

    def go(self, members):
        shutil.rmtree(self.d / "new", ignore_errors=True)
        with tarfile.open(self.d / "s.out", "w", format=tarfile.USTAR_FORMAT) as t:
            for name, b in members:
                m = tarfile.TarInfo(name)
                if b is None:
                    m.type, m.linkname = tarfile.SYMTYPE, "/etc/passwd"
                else:
                    m.size = len(b)
                t.addfile(m, io.BytesIO(b or b""))
        return subprocess.run([sys.executable, "-I", "-B", str(self.d / "unpack.py"), str(self.d / "s.out"), str(self.d / "new")], capture_output=True, text=True)

    def test_it_takes_exactly_the_33(self):
        good = [(f"{PW}/products/{n}", b) for n, b in self.data.items()]
        r = self.go(good)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in (self.d / "new").iterdir()}, self.data)
        n0, b0 = good[0]
        for what, bad in {"one missing": good[1:], "one too many": good + [(f"{PW}/products/x.npz", b"x")], "twice": good + [good[0]],
                          "other bytes": [(n0, b0[:-1] + b"x")] + good[1:], "a link": [(n0, None)] + good[1:],
                          "outside": [("../" + n0, b0)] + good[1:]}.items():
            with self.subTest(what):
                r = self.go(bad)
                self.assertEqual((r.returncode, r.stdout[:5]), (2, "STOP "), r.stdout + r.stderr)
                self.assertFalse((self.d / "new").exists())
        self.assertEqual(self.go(good).returncode, 0)                    # a good tar again, but the folder is there already
        shutil.rmtree(self.d / "new")
        (self.d / "new").mkdir()
        (self.d / "new/keep").write_text("mine")
        r = subprocess.run([sys.executable, "-I", "-B", str(self.d / "unpack.py"), str(self.d / "s.out"), str(self.d / "new")], capture_output=True, text=True)
        self.assertEqual((r.returncode, [p.name for p in (self.d / "new").iterdir()]), (2, ["keep"]))


class Launcher(unittest.TestCase):
    NAME = "connect_wproducts.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("wproducts-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "home_remote.sh", self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha((self.pkg / self.NAME).read_bytes())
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
        for rc, *args in [(3, "0" * 64, TOKEN, "home"), (2, self.sha, "nope", "home"), (3, self.sha, "ACK-COV2D-T2", "home"),
                          (0, self.sha, TOKEN, "home", "--check-only"),
                          *((2, self.sha, TOKEN, *b) for b in ((), ("home", "x"), ("home", "--check-only", "x"), ("submit",), ("fetch", PW)))]:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "home", T_CERT="1000").returncode, 4)
        (self.pkg / "home_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "home").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_one_connect_with_the_pinned_script_and_its_exit_code(self):
        r = self.go(self.sha, TOKEN, "home", T_RC="4")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual((len(log), log[0].endswith("bash -s home")), (1, True))
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "home_remote.sh").read_bytes())
        out, = (self.d / "out").iterdir()
        self.assertEqual(((out / "s-rc.txt").read_text(), (out / "s.out").read_text()), ("4\n", "remote\n"))
        self.assertNotIn("remote\n", r.stdout)


if __name__ == "__main__":
    unittest.main()
