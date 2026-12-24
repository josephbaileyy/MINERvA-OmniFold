"""closed139.py on made-up files. Neither the closed folder nor version 2's two files is touched.

    python3 -B docs/.../ll5d139-launch-20261223/tests/test_closed139.py
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(PKG))
import closed139 as c  # noqa: E402

FETCH = "fetch-20261226T010203Z"


class Closed(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="closed139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.root, self.src = self.d / "closed", self.d / "src"
        self.root.mkdir(mode=0o700)
        self.src.mkdir()
        (self.d / "code").mkdir()
        self.data = {k: k.encode() * n for k, n in (("assembly", 9000), ("cresp", 700), ("g18", 50000), ("ar23", 60000))}
        for k in c.V2:
            (self.src / k).write_bytes(self.data[k])
        self.pins = {k: {"path": str(self.src / k), "sha256": c.sha(self.data[k])} for k in c.V2}
        self.world = {"clip_prep": {t: {"path": f"/pscratch/x/step/gate-{t}/gate-{t}.clipprep.npz", "sha256": c.sha(self.data[t])} for t in ("g18", "ar23")}}
        p = mock.patch.object(c, "C", self.d / "code")
        p.start()
        self.addCleanup(p.stop)

    def go(self, *argv):
        (self.d / "code/pins139.json").write_text(json.dumps({"pins": self.pins}))
        (self.d / "code/world139.json").write_text(json.dumps(self.world))
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rc = c.main(list(argv), self.root)
        return rc, o.getvalue()

    def tar(self, members, name=FETCH):
        (self.root / name).mkdir(mode=0o700)
        with tarfile.open(self.root / name / "s.out", "w") as t:
            for n, b in members:
                m = tarfile.TarInfo(n)
                if b is None:
                    m.type, m.linkname = tarfile.SYMTYPE, "/etc/hostname"
                else:
                    m.size = len(b)
                t.addfile(m, None if b is None else io.BytesIO(b))

    def files(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file() and p.name != "s.out"}

    def test_version_2s_two_files(self):
        before = {k: (os.stat(self.src / k).st_mtime_ns, (self.src / k).read_bytes()) for k in c.V2}
        rc, said = self.go("v2")
        self.assertEqual((rc, said.splitlines()[-1]), (0, "OK"))
        self.assertEqual(self.files(), {"v2/s1/s1_assembly.npz": self.data["assembly"], "v2/cresp.npz": self.data["cresp"]})
        self.assertEqual({k: (os.stat(self.src / k).st_mtime_ns, (self.src / k).read_bytes()) for k in c.V2}, before)
        for p in self.root.rglob("*"):
            self.assertEqual(p.stat().st_mode & 0o777, 0o700 if p.is_dir() else 0o600)
        self.assertEqual(self.go("v2")[0], 1, "it wrote over a copy")

    def test_each_gates_clip_file(self):
        for t, name in (("g18", FETCH), ("ar23", FETCH.replace("03Z", "09Z"))):
            self.tar([(f"step/gate-{t}/launch-run.json", b"{}"), (f"step/gate-{t}/gate-{t}.clipprep.npz", self.data[t])], name)
            rc, said = self.go("clip", name)
            self.assertEqual((rc, said.split()[0]), (0, c.sha(self.data[t])))
        self.assertEqual(self.files(), {f"clip/gate-{t}.clipprep.npz": self.data[t] for t in ("g18", "ar23")})
        self.assertEqual(self.go("clip", FETCH)[0], 1, "it wrote over a copy")

    def test_a_wrong_source_or_folder_writes_nothing(self):
        def no(why, *argv):
            rc, said = self.go(*argv)
            self.assertEqual((rc, self.files()), (1, {}), said)
            self.assertIn(why, said)
        good = dict(self.pins)
        self.pins = {**good, "cresp": {**good["cresp"], "sha256": "0" * 64}}
        no("not at its sha256", "v2")
        (self.d / "link").symlink_to(self.src / "cresp")
        self.pins = {**good, "cresp": {**good["cresp"], "path": str(self.d / "link")}}
        no("symbolic links", "v2")
        self.pins = good
        self.root.chmod(0o750)
        no("mode 700", "v2")
        self.root.chmod(0o700)
        no("not a fetch folder's name", "clip", "../x")
        no("No such file", "clip", FETCH)
        clip = "step/gate-g18/gate-g18.clipprep.npz"
        for i, (why, members) in enumerate((("one gate's clip file", [("step/gate-g18/launch-run.json", b"{}")]), ("one gate's clip file", [(clip, self.data["g18"])] * 2),
                                            ("one gate's clip file", [(clip, None)]), ("one gate's clip file", [("../" + clip, self.data["g18"])]),
                                            ("not at its sha256", [(clip, self.data["g18"][:-1])]), ("not at its sha256", [(clip, self.data["ar23"])]))):
            name = f"fetch-20261226T01020{i}Z"
            self.tar(members, name)
            with self.subTest(i):
                no(why, "clip", name)

    def test_a_cut_tar_and_a_bad_write(self):
        self.tar([("step/gate-g18/gate-g18.clipprep.npz", self.data["g18"])])
        f = self.root / FETCH / "s.out"
        f.write_bytes(f.read_bytes()[:20000])
        self.assertEqual((self.go("clip", FETCH)[0], self.files()), (1, {}))
        real = c.plain
        with mock.patch.object(c, "plain", lambda p: real(p)[:-1] if self.root in p.parents else real(p)):
            rc, said = self.go("v2")
        self.assertEqual((rc, "after the copy" in said), (1, True))

    def test_usage(self):
        for a in ((), ("v2", "x"), ("clip",), ("rm", "x")):
            self.assertEqual(self.go(*a)[0], 2)
        self.assertEqual(c.CLOSED, Path("/home/agent/ibu-chi-data/ll5d139-closed"))


if __name__ == "__main__":
    unittest.main()
