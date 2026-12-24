"""result_sums.py on made-up folders: the list comes out byte for byte, and every fault stops it with nothing written."""
import contextlib
import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import result_sums as rs


class ResultSums(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.p, self.out = self.d / "p", self.d / "out.txt"
        self.names = [f"dev/{c}/k1/nominal_a0_s70000{i}.npz{x}" for c, x in (("h2_w32", ""), ("h2_w32", ".loss.json"), ("B0", "")) for i in (1, 0)]
        for n in self.names:
            (self.p / n).parent.mkdir(parents=True, exist_ok=True)
            (self.p / n).write_bytes(n.encode())
        self.write([f"{hashlib.sha256(n.encode()).hexdigest()}  {n}\n" for n in self.names])
        old = rs.FOLDERS
        self.addCleanup(setattr, rs, "FOLDERS", old)
        rs.FOLDERS = {str(self.p): 6}

    def write(self, lines):
        self.lines = lines
        (self.p / "SHA256SUMS").write_text("".join(lines))

    def stops(self, *args):
        said = io.StringIO()
        with self.assertRaises(SystemExit) as e, contextlib.redirect_stdout(said):
            rs.main([str(a) for a in args] or [str(self.p), str(self.out)])
        self.assertTrue(str(e.exception).startswith("STOP"))
        self.assertEqual(said.getvalue(), "")

    def test_same_list(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rs.main([str(self.p), str(self.out)])
        want = (self.p / "SHA256SUMS").read_bytes()
        self.assertEqual(self.out.read_bytes(), want)
        self.assertEqual(said.getvalue(), f"6 files, {hashlib.sha256(want).hexdigest()}\n")
        self.stops()                                       # OUT exists now
        self.assertEqual(self.out.read_bytes(), want)

    def test_faults(self):
        good = list(self.lines)
        f = self.p / self.names[2]
        f.write_bytes(b"changed")
        self.stops()
        f.unlink()
        self.stops()
        f.write_bytes(self.names[2].encode())
        for bad in (good[:-1], good + good[:1], good[:-1] + good[:1], good[:-1] + [f"{'0' * 64}  dev/../../x\n"], good[:-1] + [f"{'0' * 64}  /etc/passwd\n"]):
            self.write(bad)
            self.stops()
        self.write(good)
        self.assertFalse(self.out.exists())
        self.stops(self.d, self.out)                       # another folder
        self.stops(self.p, self.p / "dev/list.txt")        # inside the closed folder
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
