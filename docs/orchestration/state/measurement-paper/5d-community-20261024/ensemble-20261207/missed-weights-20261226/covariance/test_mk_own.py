#!/usr/bin/env python3
"""mk_own.py on small made-up archives: python3 -I -B test_mk_own.py"""
import contextlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mk_own as M  # noqa: E402

RUNS = {"S1_Flux_0": "own-weights", "S1_MaRES_1": "own-weights", "ms139_tune_v1": "starting-shape"}


class Own(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        for n in ("match.json", "before.npz"):
            (self.t / n).write_text(n)
        self.files = {f"{r}/{x}": f"{r} {x}".encode() for r, c in RUNS.items()
                      for x in ("record.added.npz", "record.union.npz", "log.txt", f"product/{r if c == 'own-weights' else 'L-5D'}.npz")}

    def step(self, change=None, twice=None, lose=None):
        rows = [["run", "class", "product_sha256", "side_sha256", "added_sha256"]]
        rows += [[r, c, M.sha(self.files.get(f"{r}/product/{r}.npz", b"")), M.sha(self.files[f"{r}/record.union.npz"]), M.sha(self.files[f"{r}/record.added.npz"])] for r, c in RUNS.items()]
        (self.t / "m.tsv").write_text("".join("\t".join(x) + "\n" for x in rows))
        (self.t / "m.tsv.check.json").write_text("{}")
        (self.t / "in").mkdir(exist_ok=True)
        names = [n for n in self.files if n != lose]
        for k in (0, 1):
            with tarfile.open(self.t / f"in/part-{k}.tar", "w") as t:
                for n in names[k::2] + ([twice] if twice and k else []):
                    raw = b"other" if n == change else self.files[n]
                    i = tarfile.TarInfo(n)
                    i.size = len(raw)
                    t.addfile(i, io.BytesIO(raw))

    def run_it(self, out="out"):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            M.main(["--match", str(self.t / "match.json"), "--before", str(self.t / "before.npz"), "--step", str(self.t / "m.tsv"), str(self.t / "in"), "--out", str(self.t / out)])
        return said.getvalue()

    def test_the_files_and_the_block(self):
        self.step()
        self.assertIn("3 runs, 7 files", self.run_it())
        d = json.loads((self.t / "out/own.json").read_text())
        root = Path(d["steps"][0]["root"])
        there = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.assertEqual(there, {n: self.files[n] for n in there})
        self.assertEqual(sorted(there), sorted([f"{r}/{x}" for r in ("S1_Flux_0", "S1_MaRES_1") for x in ("record.added.npz", "record.union.npz", f"product/{r}.npz")] + ["ms139_tune_v1/record.added.npz"]))
        self.assertEqual((sorted(d), d["match"]["sha256"], d["steps"][0]["members"]["sha256"]), (["before", "match", "steps"], M.sha(b"match.json"), M.sha(self.t / "m.tsv")))

    def test_the_faults(self):
        for k, (over, text) in enumerate((({"change": "S1_Flux_0/product/S1_Flux_0.npz"}, "isn't at the sha256"), ({"change": "ms139_tune_v1/record.added.npz"}, "isn't at the sha256"),
                                          ({"twice": "S1_Flux_0/record.union.npz"}, "is there twice"), ({"lose": "S1_MaRES_1/record.added.npz"}, "1 files of"))):
            self.step(**over)
            with self.assertRaises(SystemExit) as c:
                self.run_it(f"out{k}")
            self.assertIn(text, str(c.exception))
            self.assertFalse((self.t / f"out{k}/own.json").exists())


if __name__ == "__main__":
    unittest.main()
