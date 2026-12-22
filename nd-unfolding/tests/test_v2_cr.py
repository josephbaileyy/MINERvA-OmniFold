"""v2_cr.py: on version 1's committed product it gives version 1's committed quadrant numbers; on made-up fine grids, the whole run."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import fd_gencmp as G  # noqa: E402
import v2_cr as C  # noqa: E402

V1 = G.FD / "fd/with-vf/data-product/fd_data_product_vf.json"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def npz(x):
    b = io.BytesIO()
    np.savez(b, xsec_flat=x)
    return b.getvalue()


class Version1(unittest.TestCase):
    def test_it_gives_version_1s_numbers(self):
        """f, matrices and boxes of version 1: S16, both uncertainties, the difference and the share are the committed ones."""
        rec = json.loads(C.TWO_D.read_bytes())["quadrants"]
        f, R = C.product(V1.read_bytes())
        d2 = C.two_d()
        for q, Q in G.QUADRANTS.items():
            got = C.quadrant(Q, f, R, rec[q]["unreported_boxes_P5"], rec[q]["unreported_share_MnvTune"], d2[q])
            old = rec[q]
            self.assertEqual((got["cells"], got["label"]), (old["cells"], old["label"]))
            for a, b in (("S16", "S16"), ("sigma16_reported",) * 2, ("sigma16_without_C_PL5D",) * 2, ("unreported_share_central", "unreported_share_P5")):
                np.testing.assert_allclose(got[a], old[b], rtol=1e-12, err_msg=f"{q} {a}")
            for k in ("S", "sigma"):
                self.assertEqual(got["2D"][k], old["2D"][k])
            self.assertEqual(got["unreported_share_MnvTune"], old["unreported_share_MnvTune"])
            for k in ("d", "d_pct"):
                np.testing.assert_allclose(got["2D"][k], old["2D"][k], rtol=1e-9, err_msg=f"{q} {k}")


class Whole(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        rng = np.random.default_rng(7)
        self.x, self.tune = rng.uniform(1, 2, G.N_FINE), rng.uniform(1, 3, G.N_FINE)
        self.f = G.cell_matrix() @ self.x
        A = rng.normal(size=(16, 40)) * self.f[:, None] / 50
        self.nopl = A @ A.T
        v = 0.02 * self.f
        self.rep = self.nopl + np.outer(v, v)
        self.p = {"cells": [{"cell": c} for c in C.CELLS], "f": self.f.tolist(), "matrices": {"C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e": self.rep.tolist(),
                                                                      "C_total_plus_C_resp_plus_DeltaC_e": self.nopl.tolist()}}
        self.central = npz(self.x)

    def run_it(self, p=None, central=None, tune=None, **pins):
        data = {"p.json": json.dumps(p or self.p).encode(), "c.npz": central or self.central, "t.npz": tune or npz(self.tune)}
        for n, b in data.items():
            (self.d / n).write_bytes(b)
        said = io.StringIO()
        with mock.patch.object(C.P, "TUNE_SHA256", pins.get("pin_tune", sha(data["t.npz"]))), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            C.main(["--product", str(self.d / "p.json"), pins.get("pin_product", sha(data["p.json"])),
                    "--central", str(self.d / "c.npz"), pins.get("pin_central", sha(data["c.npz"])),
                    "--tune", str(self.d / "t.npz"), "--out", str(self.d / "out.json")])
        self.said = said.getvalue()
        return json.loads((self.d / "out.json").read_text())

    def stops(self, why, **kw):
        with self.assertRaises(SystemExit) as e:
            self.run_it(**kw)
        self.assertIn(why, str(e.exception))
        self.assertEqual([p.name for p in self.d.iterdir() if p.name.startswith("out")], [])

    def test_the_whole_run(self):
        rec = self.run_it()
        E, vol = G.sa.s1.H2_EDGES, G.sa.s1.fine_volume()
        cmap, _ = G.sa.s1.coarse_map(E)
        v1 = json.loads(C.TWO_D.read_bytes())["quadrants"]
        self.assertEqual(list(rec["quadrants"]), ["QA", "QB", "QC", "QD"])
        for q, r in rec["quadrants"].items():
            Q = G.QUADRANTS[q]
            boxes = G.quadrant_boxes(Q)
            inside = np.isin(cmap, boxes)                                   # the sum over cells and boxes is the whole quadrant's integral
            np.testing.assert_allclose(r["S16"], (self.x * vol)[inside].sum(), rtol=1e-12)
            left = np.isin(cmap, Q["unreported"])
            np.testing.assert_allclose(r["unreported_share_central"], (self.x * vol)[left].sum() / (self.x * vol)[inside].sum(), atol=1e-15, rtol=1e-12)
            np.testing.assert_allclose(r["unreported_share_MnvTune"], (self.tune * vol)[left].sum() / (self.tune * vol)[inside].sum(), atol=1e-15, rtol=1e-12)
            c = Q["cells"]
            extra = sum((self.x * vol)[cmap == b].sum() ** 2 for b in Q["unreported"])
            for k, m in (("sigma16_reported", self.rep), ("sigma16_without_C_PL5D", self.nopl)):
                np.testing.assert_allclose(r[k] ** 2, m[np.ix_(c, c)].sum() + extra, rtol=1e-12)
            self.assertEqual((r["2D"]["S"], r["2D"]["sigma"]), (v1[q]["2D"]["S"], v1[q]["2D"]["sigma"]))
            self.assertEqual(r["2D"]["d"], r["S16"] - r["2D"]["S"])
            np.testing.assert_allclose(r["2D"]["d_pct"], 100 * (r["S16"] - r["2D"]["S"]) / r["2D"]["S"], rtol=1e-9)
            self.assertEqual(r["label"], "complete" if q in ("QC", "QD") else "includes unreported boxes at their central value, +-100%")

    def test_no_verdict_no_3d_and_nothing_printed(self):
        rec = self.run_it()
        self.assertEqual(set(rec), {"schema", "def", "status", "quadrants", "matrices", "inputs", "openblas", "code_sha256"})
        for r in rec["quadrants"].values():
            self.assertEqual(set(r), {"cells", "S16", "sigma16_reported", "sigma16_without_C_PL5D", "unreported_boxes_central",
                                      "unreported_share_central", "unreported_share_MnvTune", "label", "2D"})
            self.assertEqual(set(r["2D"]), {"S", "sigma", "d", "d_pct"})
        self.assertRegex(self.said, r"^PASS v2_cr: four quadrants written, [0-9a-f]{64}\n$")
        self.assertIn("PRELIMINARY", rec["status"])

    def test_the_record_says_which_openblas(self):
        got = [v for k, v in self.run_it()["openblas"].items() if k.startswith("numpy.libs/")]
        self.assertEqual([set(v) for v in got], [{"version", "core", "threads"}])
        self.assertEqual(got[0]["core"], next(v[1] for p, v in C.Z.cores().items() if "numpy.libs" in p))

    def test_only_s_and_sigma_of_the_2d_record_are_used(self):
        bare = {"quadrants": {q: {"2D": {"S": 1.0 + i, "sigma": 0.5}} for i, q in enumerate(G.QUADRANTS)}}
        (self.d / "2d.json").write_text(json.dumps(bare))
        with mock.patch.object(C, "TWO_D", self.d / "2d.json"), mock.patch.object(C, "TWO_D_SHA256", sha(json.dumps(bare).encode())):
            rec = self.run_it()
        self.assertEqual([(r["2D"]["S"], r["2D"]["sigma"]) for r in rec["quadrants"].values()], [(1.0 + i, 0.5) for i in range(4)])

    def test_no_simulated_share_where_everything_is_reported(self):
        cmap, _ = G.sa.s1.coarse_map(G.sa.s1.H2_EDGES)
        rec = self.run_it(tune=npz(np.where(np.isin(cmap, G.quadrant_boxes(G.QUADRANTS["QC"])), 0.0, self.tune)))
        self.assertEqual(rec["quadrants"]["QC"]["unreported_share_MnvTune"], 0.0)

    def test_the_pins(self):
        for k in ("product", "central", "tune"):
            with self.subTest(k):
                self.stops("not the pinned file", **{f"pin_{k}": "0" * 64})
        with mock.patch.object(C, "TWO_D_SHA256", "0" * 64):
            self.stops("not the pinned file")
        real = C.pinned                                                    # the definition is compared before it is parsed
        with mock.patch.object(C, "pinned", lambda p, want: real(p, "0" * 64 if p == G.DEFINITION else want)), \
                mock.patch.object(G, "quadrant_cells", side_effect=AssertionError("used")):
            self.stops("not the pinned file")
        with mock.patch.object(G, "quadrant_cells", return_value={q: {"cells": [0], "unreported": [], "boxes": [0]} for q in G.QUADRANTS}):
            self.stops("quadrants are not")

    def test_what_it_refuses(self):
        def p(**kw):
            q = json.loads(json.dumps(self.p))
            for k, v in kw.items():
                if k in ("rep", "nopl"):
                    q["matrices"][C.MATRICES["reported" if k == "rep" else "without_C_PL5D"]] = v.tolist()
                else:
                    q[k] = v
            return q
        lop = self.rep.copy()
        lop[0, 1] *= 1.5
        self.stops("in order", p=p(cells=self.p["cells"][::-1]))
        self.stops("finite positive", p=p(f=[-1.0, *self.f[1:]]))
        self.stops("symmetric", p=p(rep=lop))
        low = np.diag(self.nopl).max()                                     # lower half positive definite, but the sum over QC negative
        thin = np.diag([1e-14 if c in G.QUADRANTS["QC"]["cells"] else 1.0 for c in range(16)]) * low
        i, j = G.QUADRANTS["QC"]["cells"][:2]
        thin[i, j] = -1e-13 * low
        self.stops("positive definite", p=p(rep=thin, nopl=thin))
        self.stops("16 x 16", p=p(rep=self.rep[:15, :15]))
        for bad in (np.nan, np.inf):
            m = self.rep.copy()
            m[2, 2] = bad
            self.stops("finite, symmetric", p=p(rep=m))
        self.stops("positive definite", p=p(nopl=self.nopl - 2 * np.diag(np.diag(self.nopl))))
        self.stops("positive semidefinite", p=p(rep=self.nopl, nopl=self.rep))
        self.stops("C0", p=p(f=[self.f[0] * (1 + 1e-9), *self.f[1:]]))
        self.stops("fine grid", central=npz(self.x[:-1]))
        b = io.BytesIO()
        np.savez(b, xsec=self.x)
        self.stops("no xsec_flat", central=b.getvalue())
        self.stops("fine grid", tune=npz(np.r_[self.tune[:-1], np.nan]))

    def test_it_never_overwrites(self):
        self.run_it()
        before = (self.d / "out.json").read_bytes()
        with mock.patch.object(C, "pinned", side_effect=AssertionError("an input was opened")), self.assertRaisesRegex(SystemExit, "exists already"):
            self.run_it()
        self.assertEqual((self.d / "out.json").read_bytes(), before)

    def test_a_file_made_meanwhile_stays(self):
        real = json.dumps

        def late(*a, **k):
            if k.get("indent"):
                (self.d / "out.json").write_text("someone else's")
            return real(*a, **k)
        with mock.patch.object(C.json, "dumps", late), self.assertRaisesRegex(SystemExit, "exists already"):
            self.run_it()
        self.assertEqual((self.d / "out.json").read_text(), "someone else's")
        self.assertEqual([p.name for p in self.d.iterdir() if p.name.startswith("out")], ["out.json"])


if __name__ == "__main__":
    unittest.main()
