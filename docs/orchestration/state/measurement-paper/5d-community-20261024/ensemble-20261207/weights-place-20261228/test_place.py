#!/usr/bin/env python3
"""Tests of the two remote scripts on a made-up home folder, of the tar, and of the launcher with a stand-in for ssh. No NERSC: python3 -B test_place.py
Outside the repository: WC_REPO=<a clone with main>."""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = os.environ.get("WC_REPO") or str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_launch as ML  # noqa: E402
import mk_tar as MT  # noqa: E402

FOLDER = "/global/homes/j/josephrb/weights-upload"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def tar_of(files, link=None):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for n, b in files:
            i = tarfile.TarInfo(n)
            i.size = len(b)
            if n == link:
                i.type, i.linkname, i.size = tarfile.SYMTYPE, "/etc/passwd", 0
            t.addfile(i, io.BytesIO(b))
    return out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.there, self.mine = self.d / "home/weights-upload", self.d / "mine"
        (self.d / "home").mkdir(); (self.mine / "small").mkdir(parents=True)
        for n in ("start.sh", "upload.py", "records.json"):
            (self.mine / n).write_text(f"text of {n}\n")

    def script(self, name):
        return subst((PKG / name).read_text(), (f"\nD={FOLDER}\n", f"\nD={self.there}\n"))


class Remote(Base):
    def place(self, tar=None, want=None):
        tar = MT.make(self.mine)[0] if tar is None else tar
        r = subprocess.run(["bash", "-s", "place", want or sha(tar)], input=self.script("place_remote.sh").encode() + tar, capture_output=True, timeout=60)
        self.said = (r.stdout + r.stderr).decode()
        self.assertEqual([p.name for p in self.there.glob("new-*")] if self.there.exists() else [], [])
        return r.returncode

    def content(self):
        return {str(p.relative_to(self.there)): p.read_bytes() for p in self.there.rglob("*") if p.is_file()}

    def test_two_rounds(self):
        first = {n: (self.mine / n).read_bytes() for n in ("start.sh", "upload.py", "records.json")}
        self.assertEqual(self.place(), 0, self.said)
        self.assertEqual(self.content(), first)
        self.assertIn("PLACED 3 files", self.said)
        self.assertEqual((self.there.stat().st_mode & 0o777, (self.there / "upload.py").stat().st_mode & 0o777), (0o700, 0o600))
        theirs = {"STATE.json": b"{}", "upload.log": b"log\n", "notes.txt": b"own\n"}
        for n, b in theirs.items():
            (self.there / n).write_bytes(b)
        (self.mine / "records.json").write_text("other\n"); (self.mine / "small/README.md").write_text("readme\n"); (self.mine / "start.sh").unlink()
        self.assertEqual(self.place(), 0, self.said)
        now = self.content()
        old = [n for n in now if n.startswith("old-")]
        self.assertEqual((len(old), now.pop(old[0])), (1, first["records.json"])); self.assertTrue(old[0].endswith("/records.json"))
        self.assertEqual(now, first | theirs | {"records.json": b"other\n", "small/README.md": b"readme\n"})
        for x in ("same     upload.py", "replaced records.json", "new      small/README.md", "PLACED 3 files"):
            self.assertIn(x, self.said)
        self.assertEqual(self.place(), 0); self.assertEqual(self.said.count("same  "), 3)

    def test_it_stops(self):
        self.assertEqual(self.place(), 0, self.said)
        before = self.content()
        (self.mine / "upload.py").write_text("changed\n")
        good, files = MT.make(self.mine)
        files = list(files.items())
        def stops(why, *a):
            self.assertEqual(self.place(*a), 2, self.said); self.assertIn("STOP " + why, self.said); self.assertEqual(self.content(), before)
        def with_sums(files):
            return [*files, ("FILES.sha256", "".join(f"{sha(b)}  {n}\n" for n, b in files).encode())]
        stops("the tar didn't arrive as sent", good[:-1], sha(good)); stops("the tar didn't arrive as sent", b"", sha(good)); stops("usage", good, "0" * 63)
        stops("can't read the tar", b"no tar" * 200)
        for n in ("STATE.json", "../x", "small/../upload.py", "small/x", "/etc/x", "old-1/records.json", "a b"):
            stops("not a file of the upload", tar_of(with_sums([(n, b"x")])))
        stops("the tar holds something other than files", tar_of(files, link="upload.py"))
        stops("a name twice", tar_of([*files, ("upload.py", b"y")]))
        stops("FILES.sha256 doesn't name exactly", tar_of([*files, ("small/README.md", b"y")]))
        stops("FILES.sha256 doesn't name exactly", tar_of([f for f in files if f[0] != "upload.py"]))
        stops("a file isn't at its sum", tar_of([(n, b"other\n" if n == "upload.py" else b) for n, b in files]))
        sign = self.there / "STATE-test.json.running"
        sign.write_text("dtn01 5\n"); before = self.content()
        stops("an upload is at work: dtn01 5")
        os.utime(sign, (time.time() - 400,) * 2)
        self.assertEqual(self.place(), 0, self.said)
        shutil.rmtree(self.there); (self.d / "else").mkdir(); self.there.symlink_to(self.d / "else")
        self.assertEqual(self.place(), 2); self.assertIn("is a link", self.said); self.assertEqual(list((self.d / "else").iterdir()), [])

    def test_a_link_in_the_folder(self):
        """It isn't followed: it is set aside like another file."""
        self.assertEqual(self.place(), 0)
        (self.d / "x").write_bytes((self.mine / "upload.py").read_bytes()); (self.there / "upload.py").unlink(); (self.there / "upload.py").symlink_to(self.d / "x")
        self.assertEqual(self.place(), 0, self.said)
        self.assertIn("replaced upload.py", self.said); self.assertFalse((self.there / "upload.py").is_symlink())

    def test_look(self):
        def look(*a):
            r = subprocess.run(["bash", "-s", *(a or ["look"])], input=self.script("look_remote.sh"), capture_output=True, text=True, timeout=60)
            return r.returncode, r.stdout
        self.assertEqual(look()[0], 2); self.assertEqual(look("place")[0], 2)
        self.assertEqual(self.place(), 0)
        (self.there / "STATE.json").write_text('{"doi": 1}'); (self.there / "upload-test.log").write_text("DONE\n"); (self.there / "secret.txt").write_text("not shown")
        before = {p: p.stat().st_mtime_ns for p in self.there.rglob("*")}
        rc, said = look()
        self.assertEqual(rc, 0); self.assertIn('{"doi": 1}', said); self.assertIn("\nDONE\n", said); self.assertIn("== ABSENT upload.log", said)
        self.assertIn("9 ", said); self.assertRegex(said, r"\n9 \d+ secret.txt\n"); self.assertNotIn("not shown", said); self.assertNotIn("text of", said)
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.there.rglob("*")}, before)

    def test_the_tar(self):
        a = MT.make(self.mine)[0]
        os.utime(self.mine / "upload.py", (1, 1))
        self.assertEqual(MT.make(self.mine)[0], a)
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_tar.py"), str(self.mine), str(self.d)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual((self.d / f"{sha(a)}.tar").read_bytes(), a); self.assertIn(sha(b"text of upload.py\n"), r.stdout)
        (self.mine / "STATE.json").write_text("{}")
        with self.assertRaisesRegex(SystemExit, "not a file of the upload: STATE.json"):
            MT.make(self.mine)
        (self.mine / "STATE.json").unlink(); (self.mine / "small/README.md").symlink_to("/etc/hostname")
        with self.assertRaisesRegex(SystemExit, "small/README.md"):
            MT.make(self.mine)
        with self.assertRaisesRegex(SystemExit, "no files"):
            MT.make(self.d / "home")


class Launcher(Base):
    """The committed launcher with only its environment changed: every gate runs, and ssh is a stand-in that runs what it would send."""
    def setUp(self):
        super().setUp()
        for x in ("bin", "psu", "tars", "snap"):
            (self.d / x).mkdir()
        (self.d / "lock").write_text("token=ACK-COV2D-T\n"); (self.d / "cert").write_text("x")
        end = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        for n, b in {"ssh": f'printf "%s\\n" "$@" > "{self.d}/ssh-args"; for x; do :; done; cat > "{self.d}/sent"; sed "s#^D={FOLDER}\\$#D={self.there}#" "{self.d}/sent" > "{self.d}/sent2"; c=${{x#*bash -s }}; exec bash -s $c < "{self.d}/sent2"',
                     "ssh-keygen": f'echo "        Valid: from 2026-01-01T00:00:00 to {end}"'}.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n"); (self.d / "bin" / n).chmod(0o755)
        shutil.copy(PKG / "place_remote.sh", self.d); shutil.copy(PKG / "look_remote.sh", self.d)
        hosts = subprocess.run(["git", "-C", REPO, "show", "HEAD:docs/orchestration/fleet-hosts.txt"], capture_output=True, text=True, check=True).stdout
        (self.d / "machine").write_text(re.search(r"^[0-9a-f]{32}(?=\t)", hosts, re.M)[0] + "\n")
        text = (PKG / "connect_wplace.sh").read_text()
        for var, new in {"SSH": self.d / "bin/ssh", "LOCK": self.d / "lock", "CERT": self.d / "cert", "OUTROOT": self.d / "out", "SNAPROOT": self.d / "snap", "STOPFILE": self.d / "stop", "TARS": self.d / "tars",
                         "PP_MID": self.d / "machine", "PP_PSU": self.d / "psu", "PP_REPO": REPO, "CAFF": "/usr/bin/env"}.items():
            text, n = re.subn(rf"^{var}=.*$", f"{var}={new}", text, flags=re.M)
            self.assertEqual(n, 1, var)
        text, n = re.subn(r'^bad=\$\(safe_dir .*$', "", text, flags=re.M)                          # /tmp is open to all, so the walk over the folders can't pass here
        self.assertEqual(n, 2)
        (self.d / "connect_wplace.sh").write_text(text); (self.d / "snap").chmod(0o700)
        self.me = sha(text.encode())
        self.tar = MT.make(self.mine)[0]; self.sum = sha(self.tar)
        (self.d / f"tars/{self.sum}.tar").write_bytes(self.tar)

    def go(self, *a, me=None, token="ACK-COV2D-T"):
        r = subprocess.run(["bash", str(self.d / "connect_wplace.sh"), me or self.me, token, *a], capture_output=True, text=True, timeout=60, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}"})
        self.said = r.stdout + r.stderr
        self.assertEqual(list((self.d / "snap").iterdir()), [])
        return r.returncode

    def test_place_and_look(self):
        self.assertEqual(self.go("place", self.sum, "--check-only"), 0, self.said)
        self.assertIn("no connect made", self.said); self.assertFalse((self.d / "sent").exists())
        self.assertEqual(self.go("place", self.sum), 0, self.said)
        self.assertEqual((self.d / "sent").read_bytes(), (PKG / "place_remote.sh").read_bytes() + self.tar)
        self.assertEqual((self.there / "upload.py").read_text(), "text of upload.py\n")
        out = next((self.d / "out").glob("place-*"))
        self.assertIn("PLACED 3 files", (out / "s.out").read_text())
        self.assertIn(f"bash -s place {self.sum}\n", (out / "remote-commands.txt").read_text())
        self.assertEqual(self.go("look"), 0, self.said)
        self.assertEqual((self.d / "sent").read_bytes(), (PKG / "look_remote.sh").read_bytes())
        self.assertIn("== ABSENT STATE.json", (next((self.d / "out").glob("look-*")) / "s.out").read_text())

    def test_it_refuses(self):
        other = self.d / f"tars/{'0' * 64}.tar"
        other.write_bytes(self.tar)
        for why, a, how in (("is " + self.sum, ("place", "0" * 64), {}), ("cannot copy", ("place", "1" * 64), {}), ("not a sha256 of a tar", ("place", "x"), {}), ("usage", ("place",), {}), ("usage", ("look", self.sum), {}),
                            ("usage", ("submit",), {}), ("not the GO's", ("look",), {"me": "0" * 64}), ("no held cov2d window", ("look",), {"token": "ACK-COV2D-U"})):
            self.assertNotEqual(self.go(*a, **how), 0); self.assertIn("REFUSED", self.said); self.assertIn(why, self.said)
        (self.d / "stop").write_text(""); self.assertEqual(self.go("look"), 3); (self.d / "stop").unlink()
        with open(self.d / "place_remote.sh", "a") as f:
            f.write("#\n")
        self.assertEqual(self.go("place", self.sum), 3); self.assertIn("not the pinned", self.said)
        self.assertFalse((self.d / "sent").exists())


class Committed(unittest.TestCase):
    def test_the_launcher(self):
        self.assertEqual(ML.main(["--repo", REPO, "--check"]), 0)
        for n in ("place_remote.sh", "look_remote.sh"):
            self.assertNotRegex((PKG / n).read_text(), r'(^|[/"\s=])[.]tape([/"\s]|$)')
            self.assertIn(f"\nD={FOLDER}\n", (PKG / n).read_text())


if __name__ == "__main__":
    unittest.main()
