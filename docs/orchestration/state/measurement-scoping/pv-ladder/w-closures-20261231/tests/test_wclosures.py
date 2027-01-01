#!/usr/bin/env python3
"""Tests of w-closures-20261231 on made-up files: python3 -B tests/test_wclosures.py"""
import hashlib
import io
import json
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
TOKEN = "ACK-COV2D-T1"
FILES = [r.split("\t") for r in (PKG / "files.tsv").read_text().splitlines()]
T0 = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fs4-t0-fleet-20261214/receipts/fetch-full-20261220T062512Z/root/read/fs4-manifest-full.json"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Package(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_wclosures.py"), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.count("OK ")), (0, 2), r.stdout + r.stderr)

    def test_the_list(self):
        # the paths are the 72 whose dates the step of 31 December read; T0's sums are those of its readout's manifest in this repository
        self.assertEqual("".join(f"{c}\t{p}\n" for *_, c, p in FILES), (PKG.parent / "w-products-20270102/closures.tsv").read_text())
        rows = json.loads((REPO / T0).read_text())["rows"]
        self.assertEqual({f"{P}/{p}": s for s, _, c, p in FILES if c in ("T0R", "T0B0")},
                         {r["path"] if r["path"].startswith("/") else f"{P}/{r['path']}": r["sha256"] for r in rows if "/closure/" in r["path"]})
        self.assertEqual(len({s for s, *_ in FILES}), 72)
        # the whole list, T1's sums from its readout's manifest of 26 December 2026 included, as it was given to cov2d on 31 December
        self.assertEqual(sha((PKG / "files.tsv").read_bytes()), "c3ce21c64f7bc641568ed4e0b288576974af41cbda7f4eb98ebadcfc939c7993")
        self.assertLess(sum(int(n) for _, n, *_ in FILES), 50_000_000)

    def test_the_remote_script_only_reads(self):
        src = (PKG / "home_remote.sh").read_text()
        code = "\n".join(ln for ln in src.splitlines() if not ln.startswith("#"))
        self.assertNotRegex(code, r"\b(rm|mv|cp|touch|mkdir|ln|chmod|sbatch|srun|scancel|tee|find|hsi|htar)\b")
        self.assertEqual(re.findall(r"(?<![<>&\d])>{1,2}(?!&2|\()\s*\S+", code), [])


class Remote(unittest.TestCase):
    """home_remote.sh against a made-up scratch folder whose files have the sums the edited list names."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps = self.d / "ps"
        self.src = (PKG / "home_remote.sh").read_text().replace(f"P={P}\n", f"P={self.ps}\n")
        for i, (s, n, c, p) in enumerate(FILES):
            f = self.ps / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"closure %d\n" % i)
            row = f"{s}\t{n}\t{c}\t{p}\n"
            self.assertEqual(self.src.count(row), 1)
            self.src = self.src.replace(row, f"{sha(f.read_bytes())}\t{f.stat().st_size}\t{c}\t{p}\n")
            os.utime(f, (1_700_000_000, 1_790_000_000))              # an old access time, which a plain read would move
        self.one = self.ps / FILES[4][3]

    def go(self, *args):
        r = subprocess.run(["bash", "-s", *(args or ("home",))], input=self.src.encode(), capture_output=True, timeout=120)
        return r.returncode, r.stdout, r.stderr.decode()

    def state(self):
        return {str(p): (p.lstat().st_atime_ns, p.lstat().st_mtime_ns, p.lstat().st_size) for p in self.ps.rglob("*") if not p.is_dir()}

    def sent(self, out, err, but=()):
        """The tar holds every file except ``but``, with its bytes, and the log calls exactly those OK."""
        with tarfile.open(fileobj=io.BytesIO(out)) as t:
            got = {m.name: t.extractfile(m).read() for m in t}
        self.assertEqual(got, {p: (self.ps / p).read_bytes() for *_, p in FILES if p not in but})
        self.assertEqual(re.findall(r"^OK \S+ \d+ \S+ (\S+)$", err, re.M), list(got))

    def test_all_72_come_and_nothing_changes(self):
        before = self.state()
        rc, out, err = self.go()
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.state(), before)
        self.sent(out, err)
        self.assertRegex(err, r"files=72 missing=0 failed=0 rc=0\n$")

    def test_missing_files_are_named_and_the_rest_come(self):
        gone = [FILES[i][3] for i in (0, 7, 40)]
        for p in gone:
            (self.ps / p).unlink()
        shutil.rmtree((self.ps / gone[2]).parent)                    # the folder too
        rc, out, err = self.go()
        self.assertEqual(rc, 4, err)
        self.sent(out, err, gone)
        self.assertEqual(re.findall(r"^MISSING (\S+ \S+)$", err, re.M), [f"{FILES[i][2]} {FILES[i][3]}" for i in (0, 7, 40)])
        self.assertRegex(err, r"files=69 missing=3 failed=0 rc=4\n$")

    def test_a_wrong_file_is_named_and_left_out(self):
        good = self.one.read_bytes()

        def link(to):
            self.one.rename(self.d / "aside")
            self.one.symlink_to(self.d / to)
        for what, change in {"other bytes": lambda: self.one.write_bytes(good[:-1] + b"x"), "longer": lambda: self.one.write_bytes(good + b"x"),
                             "a link": lambda: link("aside"), "a dead link": lambda: link("nothing"), "a folder": lambda: (self.one.unlink(), self.one.mkdir())}.items():
            with self.subTest(what):
                change()
                rc, out, err = self.go()
                self.assertEqual(rc, 5, err)
                self.sent(out, err, [FILES[4][3]])
                self.assertIn(f"FETCH-ERROR {FILES[4][3]}: ", err)
                self.assertRegex(err, r"files=71 missing=0 failed=1 rc=5\n$")
                self.one.rmdir() if self.one.is_dir() and not self.one.is_symlink() else self.one.unlink()
                self.one.write_bytes(good)
        self.one.write_bytes(b"x")
        (self.ps / FILES[9][3]).unlink()
        self.assertEqual(self.go()[0], 5)                            # one differs and one is gone: the worse one counts

    def test_a_file_that_cannot_be_read_is_left_out(self):
        fake_bin(self.d, "dd", f'[[ "$*" != *"{self.one.name}"* ]] || {{ echo part; exit 1; }}; exec /usr/bin/dd "$@"')
        self.src = f"PATH={self.d}/bin:$PATH\n" + self.src
        rc, out, err = self.go()
        self.assertEqual(rc, 5, err)
        self.sent(out, err, [FILES[4][3]])
        self.assertIn(f"FETCH-ERROR {FILES[4][3]}: cannot read", err)

    def test_the_size_counts_on_its_own(self):
        n = len(self.one.read_bytes())
        self.src = self.src.replace(f"\t{n}\t{FILES[4][2]}\t{FILES[4][3]}\n", f"\t{n + 1}\t{FILES[4][2]}\t{FILES[4][3]}\n")
        rc, out, err = self.go()
        self.assertEqual(rc, 5)
        self.sent(out, err, [FILES[4][3]])

    def test_nothing_there_sends_nothing(self):
        shutil.rmtree(self.ps)
        rc, out, err = self.go()
        self.assertEqual((rc, out), (3, b""))
        self.assertRegex(err, r"STOP nothing sent.*\nend=\S+ files=0 missing=72 failed=0 rc=3\n$")

    def test_a_tar_that_fails_is_seen(self):
        fake_bin(self.d, "tar", "exit 1")
        self.src = f"PATH={self.d}/bin:$PATH\n" + self.src
        for change in (lambda: None, (self.ps / FILES[9][3]).unlink, lambda: self.one.write_bytes(b"x")):
            change()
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
        self.data = {p: b"closure %d\n" % i for i, (*_, p) in enumerate(FILES)}
        self.rows = {p: f"{sha(b)}\t{len(b)}\t{c}\t{p}\n" for (*_, c, p), b in zip(FILES, self.data.values())}
        (self.d / "files.tsv").write_text("".join(self.rows.values()))

    def go(self, members, log=None):
        """``log``: the paths that the log calls OK; without it, those of the tar."""
        with tarfile.open(self.d / "s.out", "w", format=tarfile.USTAR_FORMAT) as t:
            for name, b in members:
                m = tarfile.TarInfo(name)
                if b is None:
                    m.type, m.linkname = tarfile.SYMTYPE, "/etc/passwd"
                else:
                    m.size = len(b)
                t.addfile(m, io.BytesIO(b or b""))
        ok = [n for n, _ in members] if log is None else log
        (self.d / "s.err").write_text("host=x start=y\n" + "".join("OK " + self.rows.get(p, f"0\t0\tT1R\t{p}\n").replace("\t", " ") for p in ok)
                                      + "MISSING T0R some/path\nend=z\n")
        return self.run_it()

    def run_it(self):
        r = subprocess.run([sys.executable, "-I", "-B", *(str(self.d / x) for x in ("unpack.py", "s.out", "s.err", "new"))], capture_output=True, text=True)
        return r.returncode, r.stdout, r.stderr

    def home(self):
        return {p.name: p.read_bytes() for p in (self.d / "new").iterdir()}

    def test_all_72_or_those_that_came(self):
        good = list(self.data.items())
        self.assertEqual(self.go(good)[0], 0)
        self.assertEqual(self.home(), {Path(p).name: b for p, b in good})
        shutil.rmtree(self.d / "new")
        rc, out, _ = self.go(good[2:])
        self.assertEqual((rc, re.findall(r"^NOT HOME (\S+)$", out, re.M)), (4, [p for p, _ in good[:2]]))
        self.assertIn("PART 70 of 72 files", out)
        self.assertEqual(self.home(), {Path(p).name: b for p, b in good[2:]})

    def test_anything_else_is_refused(self):
        good = list(self.data.items())
        n0, b0 = good[0]
        for what, (bad, log) in {"fewer than the log says": (good[1:], list(self.data)), "more than the log says": (good, list(self.data)[1:]),
                                 "one too many": (good + [("x/y.npz", b"x")], None), "twice": (good + [good[0]], None), "nothing": ([], None),
                                 "other bytes": ([(n0, b0[:-1] + b"x")] + good[1:], None), "a link": ([(n0, None)] + good[1:], None),
                                 "outside": ([("../" + n0, b0)] + good[1:], None)}.items():
            with self.subTest(what):
                rc, out, err = self.go(bad, log)
                self.assertEqual((rc, out[:5]), (2, "STOP "), out + err)
                self.assertFalse((self.d / "new").exists())

    def test_a_folder_that_is_there_stays_as_it_is(self):
        for keep in ([], ["keep"]):
            (self.d / "new").mkdir()
            for k in keep:
                (self.d / "new" / k).write_text("mine")
            self.assertEqual(self.go(list(self.data.items()))[0], 2)
            self.assertEqual([p.name for p in (self.d / "new").iterdir()], keep)
            shutil.rmtree(self.d / "new")

    def test_a_write_that_fails_leaves_no_folder_of_that_name(self):
        (self.d / "new.part").write_text("in the way")
        self.assertEqual(self.go(list(self.data.items()))[0], 2)
        self.assertFalse((self.d / "new").exists())


class Launcher(unittest.TestCase):
    NAME = "connect_wclosures.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("wclosures-")).resolve()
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
                          *((2, self.sha, TOKEN, *b) for b in ((), ("home", "x"), ("home", "--check-only", "x"), ("submit",), ("fetch", "x")))]:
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
