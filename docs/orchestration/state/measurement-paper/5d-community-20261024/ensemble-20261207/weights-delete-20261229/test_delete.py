#!/usr/bin/env python3
"""Tests of the deletion on a made-up project space with files of the real names and sizes (they hold nothing and take no room), and of the launcher with a stand-in for
ssh. No NERSC: python3 -B test_delete.py. Outside the repository: WC_REPO=<a clone with main>."""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = os.environ.get("WC_REPO") or str(PKG.parents[6])
import sys  # noqa: E402
sys.path.insert(0, str(PKG))
import mk_launch as ML  # noqa: E402

OLD, NEW = "/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261227", "/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228"
SCRIPT = (PKG / "delete_remote.sh").read_text()
LIST = [(int(s), n) for s, n in (x.split(" ") for x in re.search(r"\nLIST='\n(.*?)\n'\n", SCRIPT, re.S)[1].splitlines())]
FETCH = PKG.parent / "weights-pack-20261227/receipts/fetch-20261228T053109Z/s.out.txt"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.old, self.new, self.scr = self.d / "cfs/unbinned-weights-20261227", self.d / "cfs/unbinned-weights-20261228", self.d / "scr"
        for x in ("ensemble-a", "wpack-a", "wcheck-a"):
            (self.scr / x).mkdir(parents=True)
        for k in ("factor-parts", "rows", "weights"):
            (self.old / k).mkdir(parents=True)
        for s, n in LIST:
            with open(self.old / n, "wb") as f:
                f.truncate(s)
            os.utime(self.old / n, (1798430000,) * 2)                                             # 28 December 2026, 03:53Z
        (self.new / "weights").mkdir(parents=True)
        (self.new / "SHA256SUMS").write_text("sums\n"); (self.new / "weights/a.h5").write_text("a" * 95)

    def text(self):
        t = SCRIPT
        for var, was, now in (("D", OLD, self.old), ("NEW", NEW, self.new), ("NEW_SUMS", ".*", sha(b"sums\n")), ("NEW_ALL", ".*", '"2 100"'), ("SCR", ".*", self.scr)):
            t, n = re.subn(rf"^{var}={was}$", f"{var}={now}", t, flags=re.M)
            assert n == 1, var
        return t

    def tree(self):
        return sorted((str(p.relative_to(self.d)), p.lstat().st_size if not p.is_dir() else 0) for x in ("cfs", "scr") for p in (self.d / x).rglob("*"))


class Remote(Base):
    def run_it(self, *a):
        r = subprocess.run(["bash", "-s", *(a or ["delete"])], input=self.text(), capture_output=True, text=True, timeout=60)
        self.said = r.stdout + r.stderr
        return r.returncode

    def test_it_deletes_this_folder_only(self):
        (self.d / "cfs/other").mkdir(); (self.d / "cfs/other/x").write_text("x"); (self.scr / "l").symlink_to(self.new)
        rest = [x for x in self.tree() if not x[0].startswith("cfs/unbinned-weights-20261227")]
        self.assertEqual(self.run_it(), 0, self.said)
        self.assertEqual(self.tree(), rest)
        self.assertIn("PRECHECK OK", self.said); self.assertIn("(118 files)", self.said); self.assertTrue(self.said.endswith("rc=0\n"))
        self.assertEqual(self.run_it(), 2); self.assertIn("STOP no folder", self.said); self.assertEqual(self.tree(), rest)

    def stops(self, why, do, undo, *a):
        do()
        before = self.tree()
        self.assertEqual(self.run_it(*a), 2, why + self.said); self.assertIn("STOP " + why, self.said); self.assertIn("(removed: 0 files)", self.said); self.assertNotIn("PRECHECK OK", self.said)
        self.assertEqual(self.tree(), before)
        undo()

    def test_it_stops_before_the_first_file(self):
        o, n, none = self.old, self.new, lambda: None
        f = o / "weights/statistics-01.h5"
        away = self.d / "away"
        def newer():
            os.utime(f, (1798439473,) * 2)
        def older():
            os.utime(f, (1798430000,) * 2)
        self.stops("usage", none, none, "delete", "x"); self.stops("usage", none, none, "list")
        # the finished packing
        self.stops("the finished packing isn't at", lambda: n.rename(away), lambda: away.rename(n))
        self.stops("the finished packing isn't at", lambda: (n.rename(away), n.symlink_to(away)), lambda: (n.unlink(), away.rename(n)))
        self.stops("SHA256SUMS of the finished", lambda: (n / "SHA256SUMS").write_text("sumz\n"), lambda: (n / "SHA256SUMS").write_text("sums\n"))
        self.stops("SHA256SUMS of the finished", lambda: (n / "SHA256SUMS").rename(away), lambda: away.rename(n / "SHA256SUMS"))
        self.stops("the finished packing has 1 5", lambda: (n / "weights/a.h5").rename(away), lambda: away.rename(n / "weights/a.h5"))
        self.stops("the finished packing has 2 99", lambda: (n / "weights/a.h5").write_text("a" * 94), lambda: (n / "weights/a.h5").write_text("a" * 95))
        # the folder itself
        self.stops("no folder", lambda: (o.rename(away), o.symlink_to(away)), lambda: (o.unlink(), away.rename(o)))
        self.stops("the files aren't the list's", lambda: (o / "extra").write_text(""), lambda: (o / "extra").unlink())
        self.stops("the files aren't the list's", lambda: (o / "a\n1 b").write_text(""), lambda: (o / "a\n1 b").unlink())
        self.stops("the files aren't the list's", lambda: f.rename(away), lambda: away.rename(f))
        self.stops("the files aren't the list's", lambda: (os.truncate(f, LIST[-1][0] + 7), older()), lambda: (os.truncate(f, dict((b, a) for a, b in LIST)["weights/statistics-01.h5"]), older()))
        self.stops("not only the three folders", lambda: (o / "sub").mkdir(), lambda: (o / "sub").rmdir())
        self.stops("not only the three folders", lambda: (o / "rows/l").symlink_to(n), lambda: (o / "rows/l").unlink())
        self.stops("not ours", newer, older)
        self.stops("not ours", lambda: os.link(f, away), away.unlink)
        self.stops("not ours", lambda: (o / "rows").chmod(0o500), lambda: (o / "rows").chmod(0o700))
        # links into it
        for where, to in (("l", o), ("ensemble-a/l", o / "weights"), ("wpack-a/l", f), ("wcheck-a/l", o / "gone")):
            self.stops("a link leads into the folder", lambda: (self.scr / where).symlink_to(to), lambda: (self.scr / where).unlink())
        self.stops("can't look for links", lambda: (self.scr / "wpack-a").rename(away), lambda: away.rename(self.scr / "wpack-a"))
        self.assertEqual(self.run_it(), 0, self.said)

    def test_one_folder_inside_the_other(self):
        (self.new / "in").mkdir()
        text = self.text
        self.old.rename(self.new / "in/old"); self.old = self.new / "in/old"
        self.text = lambda: re.sub(r'^NEW_ALL=.*$', f'NEW_ALL="120 {100 + sum(s for s, _ in LIST)}"', text(), flags=re.M)
        self.stops("the two folders are the same, or one lies in the other", lambda: None, lambda: None)

    def test_a_break_half_way(self):
        """A file that can't go: it stops, says how many went, and doesn't start again."""
        t = self.text()
        a = '  gone=$(( gone + 1 ))\n'
        self.assertEqual(t.count(a), 1)
        self.text = lambda: t.replace(a, a + f'  [ "$gone" -ne 3 ] || chmod 500 "{self.old}" "{self.old}/factor-parts" "{self.old}/rows" "{self.old}/weights"\n')
        self.assertEqual(self.run_it(), 2); self.assertIn("STOP can't remove", self.said); self.assertIn("(removed: 3 files)", self.said)
        for x in ("", "factor-parts", "rows", "weights"):
            (self.old / x).chmod(0o700)
        self.assertEqual(self.run_it(), 2); self.assertIn("the files aren't the list's", self.said); self.assertIn("(removed: 0 files)", self.said)


class Launcher(Base):
    """The committed launcher with only its environment changed: every gate runs, and ssh is a stand-in that runs what it would send."""
    def setUp(self):
        super().setUp()
        for x in ("bin", "psu", "snap"):
            (self.d / x).mkdir()
        (self.d / "lock").write_text("token=ACK-COV2D-T\n"); (self.d / "cert").write_text("x"); (self.d / "made-up.sh").write_text(self.text())
        end = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        for n, b in {"ssh": f'for x; do :; done; cat > "{self.d}/sent"; exec bash -s ${{x#*bash -s }} < "{self.d}/made-up.sh"',
                     "ssh-keygen": f'echo "        Valid: from 2026-01-01T00:00:00 to {end}"'}.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n"); (self.d / "bin" / n).chmod(0o755)
        shutil.copy(PKG / "delete_remote.sh", self.d)
        hosts = subprocess.run(["git", "-C", REPO, "show", "HEAD:docs/orchestration/fleet-hosts.txt"], capture_output=True, text=True, check=True).stdout
        (self.d / "machine").write_text(re.search(r"^[0-9a-f]{32}(?=\t)", hosts, re.M)[0] + "\n")
        text = (PKG / "connect_wdelete.sh").read_text()
        for var, new in {"SSH": self.d / "bin/ssh", "LOCK": self.d / "lock", "CERT": self.d / "cert", "OUTROOT": self.d / "out", "SNAPROOT": self.d / "snap", "STOPFILE": self.d / "stop",
                         "PP_MID": self.d / "machine", "PP_PSU": self.d / "psu", "PP_REPO": REPO, "CAFF": "/usr/bin/env"}.items():
            text, n = re.subn(rf"^{var}=.*$", f"{var}={new}", text, flags=re.M)
            self.assertEqual(n, 1, var)
        text, n = re.subn(r'^bad=\$\(safe_dir .*$', "", text, flags=re.M)                          # /tmp is open to all, so the walk over the folders can't pass here
        self.assertEqual(n, 2)
        (self.d / "connect_wdelete.sh").write_text(text); (self.d / "snap").chmod(0o700)
        self.me = sha(text.encode())

    def go(self, *a, me=None, token="ACK-COV2D-T"):
        r = subprocess.run(["bash", str(self.d / "connect_wdelete.sh"), me or self.me, token, *a], capture_output=True, text=True, timeout=60, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}"})
        self.said = r.stdout + r.stderr
        self.assertEqual(list((self.d / "snap").iterdir()), [])
        return r.returncode

    def test_delete(self):
        self.assertEqual(self.go("delete", "--check-only"), 0, self.said)
        self.assertIn("no connect made", self.said); self.assertFalse((self.d / "sent").exists()); self.assertTrue(self.old.exists())
        self.assertEqual(self.go("delete"), 0, self.said)
        self.assertEqual((self.d / "sent").read_bytes(), (PKG / "delete_remote.sh").read_bytes())
        self.assertFalse(self.old.exists())
        out = next((self.d / "out").glob("delete-*"))
        self.assertIn("(118 files)", (out / "s.out").read_text())
        self.assertEqual((out / "remote-commands.txt").read_text(), "s saul.nersc.gov exec timeout -k 10 900 nice -n 19 bash -s delete\n")

    def test_it_refuses(self):
        for why, a, how in (("usage", (), {}), ("usage", ("look",), {}), ("usage", ("place", "0" * 64), {}), ("usage", ("delete", "x"), {}), ("usage", ("delete", "--check-only", "x"), {}),
                            ("not the GO's", ("delete",), {"me": "0" * 64}), ("no held cov2d window", ("delete",), {"token": "ACK-COV2D-U"})):
            self.assertNotEqual(self.go(*a, **how), 0); self.assertIn("REFUSED", self.said); self.assertIn(why, self.said)
        (self.d / "stop").write_text(""); self.assertEqual(self.go("delete"), 3); (self.d / "stop").unlink()
        with open(self.d / "delete_remote.sh", "a") as f:
            f.write("#\n")
        self.assertEqual(self.go("delete"), 3); self.assertIn("not the pinned", self.said)
        self.assertFalse((self.d / "sent").exists()); self.assertTrue(self.old.exists())


class Committed(unittest.TestCase):
    def test_the_launcher(self):
        self.assertEqual(ML.main(["--repo", REPO, "--check"]), 0)
        self.assertNotRegex(SCRIPT, r'(^|[/"\s=])[.]tape([/"\s]|$)')

    def test_the_paths_and_the_list(self):
        self.assertIn(f"\nD={OLD}\nNEW={NEW}\n", SCRIPT)
        self.assertEqual((len(LIST), sum(s for s, _ in LIST)), (118, 202627768694))
        if not FETCH.is_file() and "WC_REPO" in os.environ:
            fetched = subprocess.run(["git", "-C", REPO, "cat-file", "blob", "origin/main:docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-pack-20261227/receipts/"
                                      "fetch-20261228T053109Z/s.out.txt"], capture_output=True, check=True).stdout.decode()
        else:
            fetched = FETCH.read_text()
        self.assertEqual([(int(s), n) for s, _, n in (x.split(" ") for x in fetched.split("\n== SIZES\n")[1].splitlines()[:-1])], LIST)
        self.assertEqual(re.findall(r"^.*\brm\b.*$", SCRIPT.split("\n{\n")[1], re.M), ['  [ -n "$n" ] && rm -f -- "${D:?}/${n:?}" < /dev/null && [ ! -e "$D/$n" ] || stop "can\'t remove $n"'])


if __name__ == "__main__":
    unittest.main()
