#!/usr/bin/env python3
"""v2_result.py on version 1's committed run-period block, with a C_resp file made up from it (version 1's own isn't in the repository) and
made-up names for its inputs. Run: the driver's own cpl-block on a made-up assembly, C_resp, 5B readout and audit, and then this program."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
import fd_cpl_addition as A  # noqa: E402
import fd_gencmp as G  # noqa: E402
import test_fd_chain_profile as X  # noqa: E402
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
        self.rec["inputs_sha256"] = {k: sha(k.encode()) for k in self.rec["inputs_sha256"]}
        self.run = self.tmp / "run"
        self.run.mkdir()
        self.record = {"profile": "v2", "command": "cpl-block", "rc": 0, "argv": ["--out-dir", str(self.run)]}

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
        files = {"block": block, "block-json": json.dumps(j).encode(), "run-record": json.dumps({**self.record, **other.pop("record", {})}).encode(),
                 "cresp": cresp}
        places = {k: self.run / k for k in files} | other.pop("places", {})
        argv = ["--out", str(self.tmp / "R.npz")]
        for k, raw in files.items():
            places[k].write_bytes(raw)
            argv += [f"--{k}", str(places[k]), other.get(k.replace("-", "_"), sha(raw))]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(M.main(argv), 0)
        return out.getvalue(), (self.tmp / "R.npz").read_bytes()

    def refused(self, why, **k):
        with self.assertRaises((SystemExit, G.Stop)) as e:
            self.run_it(**k)
        self.assertIn(why, str(e.exception))
        self.assertEqual({x.name for x in self.tmp.iterdir()} - {"run", "elsewhere"}, set(), "something was left")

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

    def test_never_over_a_file_made_meanwhile(self):
        with unittest.mock.patch.object(M.W, "v2_result", lambda *a: (self.tmp / "R.npz").write_bytes(b"there")), self.assertRaises(FileExistsError):
            self.run_it()
        self.assertEqual((self.tmp / "R.npz").read_bytes(), b"there")

    def test_each_file_is_the_pinned_one(self):
        for k in ("block", "block_json", "run_record", "cresp"):
            self.refused("not the pinned file", **{k: "0" * 64})

    def test_the_readout_is_the_tools_and_of_these_files(self):
        self.refused("another block", rec={"npz/sha256": "0" * 64})
        self.refused("another C_resp", rec={"inputs_sha256/cresp_npz": "0" * 64})
        for at, v in (("schema", "x"), ("controls_passed", ["A", "L", "B0", "B1", "B2"]), ("cells", ["R00"])):
            self.refused("sixteen cells", rec={at: v})

    def test_the_block_is_from_one_good_run_of_version_2(self):
        for bad in ({"rc": 9}, {"command": "cpl-chain"}, {"profile": "t"}):
            self.refused("ended with 0", record=bad)
        (self.tmp / "elsewhere").mkdir()
        for k in ("block", "block-json", "run-record"):
            self.refused("one run's directory", places={k: self.tmp / "elsewhere" / k})
        for argv in (["--out-dir", str(self.tmp)], []):
            self.refused("one run's directory", record={"argv": argv})
        for k, v in X.BASE["modules"]["fd_cpl_addition"]["PINS"].items():
            if k in ("audit", "periods", "s1_npz"):
                self.refused("a file of version 1", rec={f"inputs_sha256/{k}": v})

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


class Run(X.Tmp):
    def test_the_driver_makes_the_block_and_this_program_takes_it(self):
        """The profile's four pins differ from version 1's, so the block step passes only if they were set."""
        F = X.FDV / "readout"
        with np.load(V1 / "cpl_block.npz") as z:
            b = {k: z[k] for k in z.files}
        total = b[A.REPORTED] - b[A.BLOCK] - b["C_resp"]
        made = {"s1_npz": A.npz_bytes({"f": b["f"], "C_e": 0.75 * total, "C_model_abs": 0.25 * total, "C_total": total}),
                "cresp_npz": A.npz_bytes({"C_resp": b["C_resp"], "C_total_resp": total + b["C_resp"]})}
        h = {k: sha(v) for k, v in made.items()}
        for k, name, ins in (("periods", "fd_ct_5b_periods.json", {"s1_npz": "s1_npz", "cresp": "cresp_npz"}),
                             ("audit", "fd_ct_5b_audit.json", {"s1_npz": "s1_npz", "cresp": "cresp_npz", "readout_5b": "periods"})):
            d = json.loads((F / name).read_bytes())
            d["inputs_sha256"].update({a: h[c] for a, c in ins.items()})
            made[k] = json.dumps(d).encode()
            h[k] = sha(made[k])
        parts = {k: X.BASE[k] for k in X.P.PARTS}
        for k, old in X.BASE["modules"]["fd_cpl_addition"]["PINS"].items():
            parts = X.swap(parts, old, h[k]) if k in h else parts
        argv, out = [], self.tmp / "block"
        for k, flag in (("audit", "--audit-json"), ("periods", "--periods-json"), ("s1_npz", "--s1-npz"), ("cresp_npz", "--cresp-npz")):
            (self.tmp / k).write_bytes(made[k])
            argv += [flag, str(self.tmp / k)]
        r = self.drive(self.write({**X.carried("v2"), **parts}), "cpl-block", "--", *argv, "--out-dir", str(out))
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertEqual(sorted(x.name for x in out.iterdir()), ["PROFILE.json", "cpl_block.json", "cpl_block.npz"])
        self.assertEqual(json.loads((out / "cpl_block.json").read_bytes())["inputs_sha256"], h)
        files = [x for k, f in (("--block", "cpl_block.npz"), ("--block-json", "cpl_block.json"), ("--run-record", "PROFILE.json"))
                 for x in (k, str(out / f), sha((out / f).read_bytes()))]
        r = subprocess.run([*X.PY, str(ND / "v2_result.py"), *files, "--cresp", str(self.tmp / "cresp_npz"), h["cresp_npz"], "--out",
                            str(self.tmp / "R.npz")], capture_output=True, text=True, env=os.environ)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        with np.load(self.tmp / "R.npz") as z:
            np.testing.assert_array_equal(z["f"], b["f"])
            np.testing.assert_allclose(z["reported"], b[A.REPORTED], rtol=1e-12)


if __name__ == "__main__":
    unittest.main()
