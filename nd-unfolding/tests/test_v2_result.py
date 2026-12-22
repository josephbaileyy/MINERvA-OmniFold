#!/usr/bin/env python3
"""v2_result.py on version 1's committed run-period block, with a C_resp file made up from it (version 1's own isn't in the repository)."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import fd_cpl_addition as A  # noqa: E402
import fd_gencmp as G  # noqa: E402
import v2_result as M  # noqa: E402

V1 = ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-cpl/block"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


class Result(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        with np.load(V1 / "cpl_block.npz") as z:
            self.b = {k: z[k] for k in z.files}
        self.c = {"C_resp": self.b["C_resp"], "C_total_resp": self.b[A.REPORTED] - self.b[A.BLOCK]}
        self.rec = json.loads((V1 / "cpl_block.json").read_bytes())

    def run_it(self, b=None, c=None, rec=None, **other):
        """The program on these arrays, with a readout that names them unless ``rec`` or ``other`` says otherwise."""
        block, cresp = A.npz_bytes({**self.b, **(b or {})}), other.pop("cresp_bytes", None) or A.npz_bytes({**self.c, **(c or {})})
        j = json.loads(json.dumps(self.rec))
        j["npz"]["sha256"], j["inputs_sha256"]["cresp_npz"] = sha(block), sha(cresp)
        for at, v in (rec or {}).items():
            d = j
            *up, last = at.split("/")
            for k in up:
                d = d[k]
            d[last] = v
        files = {"block": block, "block-json": json.dumps(j).encode(), "cresp": cresp}
        argv = ["--out", str(self.tmp / "R.npz")]
        for k, raw in files.items():
            (self.tmp / k).write_bytes(raw)
            argv += [f"--{k}", str(self.tmp / k), other.get(k.replace("-", "_"), sha(raw))]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(M.main(argv), 0)
        return out.getvalue(), (self.tmp / "R.npz").read_bytes()

    def refused(self, why, **k):
        with self.assertRaises((SystemExit, G.Stop)) as e:
            self.run_it(**k)
        self.assertIn(why, str(e.exception))
        self.assertEqual([x.name for x in self.tmp.iterdir() if x.name not in ("block", "block-json", "cresp")], [], "something was left")

    def test_it_holds_the_blocks_and_c_resps_own_arrays(self):
        said, raw = self.run_it()
        with np.load(io.BytesIO(raw)) as z:
            self.assertEqual(z.files, ["f", "reported", "nopl"])
            for k, want in (("f", self.b["f"]), ("reported", self.b[A.REPORTED]), ("nopl", self.c["C_total_resp"])):
                self.assertEqual(z[k].tobytes(), want.tobytes(), k)
        self.assertEqual(said, f"PASS v2_result: wrote {self.tmp / 'R.npz'} {sha(raw)}\n")

    def test_never_over_another_file(self):
        (self.tmp / "R.npz").write_bytes(b"there")
        with self.assertRaises(SystemExit) as e:
            self.run_it()
        self.assertIn("exists already", str(e.exception))
        self.assertEqual((self.tmp / "R.npz").read_bytes(), b"there")

    def test_each_file_is_the_pinned_one(self):
        for k in ("block", "block_json", "cresp"):
            self.refused("not the pinned file", **{k: "0" * 64})

    def test_the_readout_is_the_tools_and_of_these_files(self):
        self.refused("another block", rec={"npz/sha256": "0" * 64})
        self.refused("another C_resp", rec={"inputs_sha256/cresp_npz": "0" * 64})
        for at, v in (("schema", "x"), ("controls_passed", ["A", "L", "B0", "B1", "B2"]), ("cells", ["R00"])):
            self.refused("sixteen cells", rec={at: v})

    def test_another_matrix_is_refused(self):
        big = np.eye(16) * np.diag(self.b[A.REPORTED]).max()
        self.refused("isn't what its file should hold", c={"C_resp": self.b["C_resp"] * 1.01})
        self.refused("not the block's C_PL,5D", c={"C_total_resp": self.c["C_total_resp"] + 1e-9 * big})
        self.refused("not the block's C_PL,5D", b={A.BLOCK: 2 * self.b[A.BLOCK]})
        f32 = io.BytesIO()
        np.savez(f32, C_resp=self.c["C_resp"], C_total_resp=self.c["C_total_resp"].astype(np.float32))
        self.refused("isn't what its file should hold", cresp_bytes=f32.getvalue())

    def test_what_its_reader_refuses_is_not_written(self):
        self.refused("not sixteen finite positive", b={"f": -self.b["f"]})
        both = -np.eye(16) * np.diag(self.b[A.REPORTED]).max()
        self.refused("positive definite", b={A.REPORTED: self.b[A.REPORTED] + both}, c={"C_total_resp": self.c["C_total_resp"] + both})


if __name__ == "__main__":
    unittest.main()
