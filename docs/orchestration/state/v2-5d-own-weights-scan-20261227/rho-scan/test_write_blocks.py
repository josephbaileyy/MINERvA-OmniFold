"""write_blocks.py on the made-up new covariance of nd-unfolding/tests/test_v2_own_weights.py: it passes there, and each check stops it when its committed value is changed.
Then blocks_without_scaling.py on its output."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[4] / "nd-unfolding/tests")]
import test_v2_own_weights as to  # noqa: E402
import test_v2_projection as tp  # noqa: E402
import blocks_without_scaling as less  # noqa: E402
import write_blocks as wb  # noqa: E402


class Blocks(to.Projection):
    def arrays(self):
        return {k: v.copy() for k, v in self.p.items()}

    def go_blocks(self, npz=None, doc=None, out="b.npz"):
        """One run against the made-up projection's files, with some of their values changed."""
        a = {**self.arrays(), **(npz or {})}
        d = json.loads((self.base / "own-out/projection.json").read_text())
        (doc or (lambda q: None))(d)
        (self.base / "projection").mkdir(exist_ok=True)
        np.savez(self.base / "projection/projection.npz", **a)
        (self.base / "projection/projection.json").write_text(json.dumps(d))
        (self.base / "inputs.json.txt").write_bytes((self.base / "own-in.json").read_bytes())
        tp.commit(self.base, "inputs.json.txt")
        (self.base / "new-files.json").write_text(json.dumps({"folder": str(self.base), "sha256": {n: tp.sha(self.base / n) for n in (
            "inputs.json.txt", "projection/projection.npz", "projection/projection.json")}}))
        (self.base / out).unlink(missing_ok=True)
        said = io.StringIO()
        assemble = tp.va.assemble
        with contextlib.redirect_stdout(said):
            try:
                wb.main(self.base / "new-files.json", self.base / out)
            finally:
                tp.va.assemble = assemble
        return said.getvalue()

    def stops(self, text, **k):
        with self.assertRaises(SystemExit) as c:
            self.go_blocks(**k)
        self.assertIn(text, str(c.exception))
        self.assertFalse((self.base / "b.npz").exists())

    def test_it_passes_and_the_blocks_are_the_total(self):
        said = self.go_blocks()
        for k in "12345":
            self.assertIn(f"check {k}", said)
        with np.load(self.base / "b.npz") as z:
            b = {k: z[k] for k in z.files}
        said_digests = json.loads((self.base / "digests.json").read_text())
        self.assertEqual((said_digests["file"], sorted(said_digests["arrays"])), (tp.sha(self.base / "b.npz"), sorted(b)))
        a = self.arrays()
        self.assertEqual(sorted(b), sorted(("C_stat", "syst", "C_seed", "C_PL5D", "C_model", "C_resp", "inflation")))
        np.testing.assert_allclose(sum(b.values()), a["M205/V"], rtol=1e-9)
        by = json.loads((self.base / "own-out/projection.json").read_text())["views"]["M205"]["sigma_by_block"]
        for k, g in {"C_stat": ["stat"], "syst": wb.SYST, "C_model": ["C_model"], "C_resp": ["C_resp"], "C_PL5D": ["C_PL5D"], "inflation": ["inflation"]}.items():
            np.testing.assert_allclose(np.diag(b[k]), sum(np.array(by[n]) ** 2 for n in g), rtol=1e-9)
        self.assertFalse(b["C_seed"].any())
        # the 34 blocks that the variations give are the projection's own by name, and not the scaled ones of the sixteen-cell stack
        named = {k.removeprefix("M205/"): v for k, v in self.blocks.items() if k.startswith("M205/")}
        self.assertEqual(len(named), 34)
        one = json.loads((self.base / "own-out/projection.json").read_text())["views"]["M205"]["sigma_of_each_block"]
        rest = sum(np.array(v) ** 2 for k, v in one.items() if k not in wb.ALONE and k not in named)
        np.testing.assert_allclose(np.diag(b["syst"]), sum(np.diag(v) for v in named.values()) + rest, rtol=1e-9)

    def test_each_check_stops_it(self):
        a = self.arrays()
        self.stops("check 1", doc=lambda d: d["code_sha256"].update({"v2_projection.py": "0" * 64}))
        self.stops("check 2", npz={"M205/f": a["M205/f"] * (1 + 1e-9)})
        V = a["M205/V"].copy()
        V[3, 5] = V[5, 3] = V[3, 5] + 1e-8 * np.sqrt(V[3, 3] * V[5, 5])
        self.stops("check 3", npz={"M205/V": V})
        S = a["M205/V_stat"].copy()                     # beyond the limit in its own standard deviations, though far below it in the total's
        S[3, 5] = S[5, 3] = S[3, 5] + 2e-10 * np.sqrt(S[3, 3] * S[5, 5])
        self.assertLess(2e-10 * np.sqrt(S[3, 3] * S[5, 5]), 1e-10 * np.sqrt(V[3, 3] * V[5, 5]))
        self.stops("check 3", npz={"M205/V_stat": S})
        real_build = tp.pj.build

        def one_less(*q):
            c, x, doc = real_build(*q)
            doc["muon_blocks"].pop(next(k for k in doc["muon_blocks"] if k.startswith("M205/")))
            return c, x, doc
        with mock.patch.object(tp.pj, "build", one_less):
            self.stops("33 blocks of the variations' own values, expected 34")

        def nudge(d):
            d["views"]["M205"]["sigma_of_each_block"]["C_resp"][7] *= 1 + 1e-8
        self.stops("check 4", doc=nudge)
        real = tp.pj.scaled_max
        with mock.patch.object(tp.pj, "scaled_max", lambda *q: real(*q) + 2e-10):
            self.stops("STOP")                          # the projection's own control 2 fails first: nothing is written

    def test_the_second_sets_blocks(self):
        self.go_blocks()
        with np.load(self.base / "b.npz") as z:
            b = {k: z[k] for k in z.files}
        a = self.arrays()
        at = self.base / "second/projection"
        at.mkdir(parents=True, exist_ok=True)

        def go(pins=None, **changed):
            np.savez(at / "projection.npz", **{**a, "M205/V": a["M205/V"] - b["inflation"], **changed})
            (self.base / "second.json").write_text(json.dumps({"folder": str(at.parent), "sha256": {"projection/projection.npz": pins or tp.sha(at / "projection.npz")}}))
            tp.commit(self.base, "digests.json", "second.json")
            out = self.base / "second-blocks/blocks.npz"
            out.parent.mkdir(exist_ok=True)
            out.unlink(missing_ok=True)
            with contextlib.redirect_stdout(io.StringIO()):
                less.main(self.base / "b.npz", self.base / "second.json", out)
            return out

        with np.load(out := go()) as z:
            new = {k: z[k] for k in z.files}
        self.assertFalse(new["inflation"].any())
        self.assertEqual({k: v.tobytes() for k, v in new.items() if k != "inflation"}, {k: v.tobytes() for k, v in b.items() if k != "inflation"})
        said = json.loads(out.with_name("digests.json").read_text())
        self.assertEqual((said["file"], sorted(said["arrays"])), (tp.sha(out), sorted(b)))
        for why, k in (("misses the second set's total", {"M205/V": a["M205/V"]}), ("misses the second set's total", {"M205/V_stat": a["M205/V_stat"] * (1 + 1e-9)}),
                       ("not the declared one", {"pins": "0" * 64})):
            with self.assertRaises(SystemExit) as c:
                go(**k)
            self.assertIn(why, str(c.exception))
            self.assertFalse(out.exists())
        raw = (self.base / "b.npz").read_bytes()
        np.savez(self.base / "b.npz", **{**b, "C_resp": 2 * b["C_resp"]})
        with self.assertRaises(SystemExit) as c:
            go()
        self.assertIn("not the committed ones", str(c.exception))
        (self.base / "b.npz").write_bytes(raw)


if __name__ == "__main__":
    unittest.main()
