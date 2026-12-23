"""v2_vf_inputs.py: on version 1's product its two files pass the V_F block's own checks; on a made-up C_e, the whole run and each refusal."""
import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import v2_vf_inputs as P  # noqa: E402

V, B = P.V, P.B
REPO = ND.parent


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Run(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.dp = json.loads((REPO / V.SOURCES["data_product_cpl"]).read_text())
        self.Ce = np.array(self.dp["matrices"]["C_e"], float)
        self.meta = {"definition": "139"}

    def go(self, *, product_sha=None, s1_sha=None, s1_ce=None, s1_drop=None):
        """rc, what it printed; the inputs are written from self.dp, self.Ce and self.meta."""
        self.dp["matrices"]["C_e"] = self.Ce.tolist()
        p = json.dumps(self.dp).encode()
        b = io.BytesIO()
        members = {"C_e": self.Ce if s1_ce is None else s1_ce, "meta": np.array(json.dumps(self.meta))}
        np.savez(b, **{k: v for k, v in members.items() if k != s1_drop})
        s = b.getvalue()
        (self.d / "p.json").write_bytes(p)
        (self.d / "s1.npz").write_bytes(s)
        self.shas = (sha(p), sha(s))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = P.main(["--product", str(self.d / "p.json"), product_sha or sha(p), "--s1", str(self.d / "s1.npz"), s1_sha or sha(s), "--out", str(self.d / "o")])
        return rc, out.getvalue()

    def refused(self, control, words, **kw):
        with self.assertRaisesRegex(V.Stop, f"^{control}: .*{words}"):
            self.go(**kw)
        self.assertFalse((self.d / "o").exists())

    def test_the_block_accepts_the_files_for_version_1s_c_e(self):
        """Version 1's C_e: its V_F to 1e-12, and vf-block's own reader and checks V0 to V3 pass on what was written."""
        self.go()
        csv, js = (self.d / "o" / n for n in P.NAMES)
        old = P.F.read_matrix_csv((REPO / V.SOURCES["v_f_csv"]).read_text())
        np.testing.assert_allclose(P.F.read_matrix_csv(csv.read_text()), old, rtol=1e-12, atol=1e-12 * np.abs(old).max())
        new = {"v_f_csv": csv, "blocks5d_json": js}
        with mock.patch.dict(V.SOURCES, {k: str(p) for k, p in new.items()}), \
                mock.patch.dict(V.PINS, {k: sha(p.read_bytes()) for k, p in new.items()}), contextlib.redirect_stdout(io.StringIO()):
            arrays = V.build_block(*V.block_inputs(REPO))
        with np.load(REPO / V.FD / "fd/with-vf/block/vf_block.npz") as z:
            for k in z.files:
                np.testing.assert_allclose(arrays[k], z[k], rtol=0, atol=1e-12 * np.abs(z[k]).max(), err_msg=k)

    def test_the_bands_follow_the_c_e_given(self):
        """Another C_e with known modes: each mode is multiplied by its band's version 1 factor, by its rank in that C_e."""
        Q, _ = np.linalg.qr(np.random.default_rng(3).normal(size=(16, 16)))
        w = np.exp(-np.linspace(0, 3, 16) ** 2) * 1e-78
        order = np.random.default_rng(4).permutation(16)
        self.Ce = (Q[:, order] * w[order]) @ Q[:, order].T
        self.Ce = (self.Ce + self.Ce.T) / 2
        self.go()
        doc = json.loads((self.d / "o" / "vf_inputs.json").read_text())
        phi = np.repeat([1.0912132646494956, 1.29239214321498, 2.977418559678081], [4, 4, 8])
        want = (Q * (w * phi)) @ Q.T
        got = np.array(doc["fluctuation"]["V_F"])
        self.assertLess(np.abs(got - want).max(), 1e-12 * np.abs(want).max())
        self.assertLess(np.abs(np.array(doc["fluctuation"]["L"]) - (Q * np.sqrt(phi)) @ Q.T).max(), 1e-10)
        edge = doc["fluctuation"]["eigenvalue_ratio_at_band_edges"]
        self.assertEqual(list(edge), ["4/5", "8/9"])
        np.testing.assert_allclose(list(edge.values()), [w[3] / w[4], w[7] / w[8]], rtol=1e-9)

    def test_what_the_record_says(self):
        self.go()
        raw = {n: (self.d / "o" / n).read_bytes() for n in P.NAMES}
        doc = json.loads(raw["vf_inputs.json"])
        self.assertEqual(doc["label"], "Band factors derived from pseudo-experiments run on the 135 MeV version of this analysis.")
        self.assertEqual((doc["schema"], doc["status"], doc["definition"]), ("v2-vf-inputs/1", "PRELIMINARY", "139"))
        self.assertEqual(doc["matrices_sha256"], {"V_F.csv": sha(raw["V_F.csv"])})
        self.assertEqual(doc["inputs_sha256"], dict(zip(("data_product_cpl", "s1_npz"), self.shas)))
        self.assertEqual(doc["fluctuation"]["trigger_from"], {V.SOURCES["blocks5d_json"]: V.PINS["blocks5d_json"]})
        self.assertEqual(doc["openblas"], {f"{Path(p).parent.name}/{Path(p).name}": {"version": v, "core": c, "threads": n}
                                           for p, (v, c, n) in P.Z.cores().items()})
        self.assertTrue(any(k.startswith("numpy.libs/") for k in doc["openblas"]), doc["openblas"])
        old = json.loads((REPO / V.SOURCES["blocks5d_json"]).read_text())["fluctuation"]
        self.assertEqual((doc["fluctuation"]["trigger"], doc["fluctuation"]["bands"]), (old["trigger"], old["bands"]))
        self.assertEqual(doc["code_sha256"], {p.name: sha(p.read_bytes()) for p in (ND / "v2_vf_inputs.py", ND / "b5d/b5d_build.py", ND / "fd_vf_addition.py")})

    def test_another_digest_refuses(self):
        self.refused("D", "data product sha256", product_sha="0" * 64)
        self.refused("D", "S1 file sha256", s1_sha="0" * 64)

    def test_another_definition_refuses(self):
        for m in ({"definition": "135"}, {}):
            self.meta = m
            self.refused("D", "139 definition")
        for k in ("meta", "C_e"):
            self.refused("D", "holds C_e and meta", s1_drop=k)

    def test_another_product_refuses(self):
        self.dp["schema"] = "fd-data-product/1"
        self.refused("D", "with C_PL5D")
        self.dp["schema"] = "fd-data-product-cpl/1"
        self.dp["cells"].reverse()
        self.refused("D", "16 cells")

    def test_a_c_e_from_another_assembly_refuses(self):
        other = self.Ce.copy()
        other[3, 5] = np.nextafter(other[3, 5], 1)
        self.refused("D", "bit for bit", s1_ce=other)
        self.Ce[3, 5] = 0.0                                 # equal as numbers, not as bits
        other[3, 5] = -0.0
        self.refused("D", "bit for bit", s1_ce=other)

    def test_a_bad_c_e_refuses(self):
        good = self.Ce
        w, U = np.linalg.eigh(good)
        for change, words in ((0.0, "16 modes"), (-1e-3, "16 modes")):
            w2 = w.copy()
            w2[0] = change * w[-1]
            M = (U * w2) @ U.T
            self.Ce = (M + M.T) / 2
            self.refused("M", words)
        self.Ce = good.copy()
        self.Ce[0, 1] *= 1.01
        self.refused("M", "symmetric")
        self.Ce = good[:15, :15]
        self.refused("M", "16 x 16")
        for bad in (np.inf, np.nan):
            self.Ce = good.copy()
            self.Ce[2, 5] = self.Ce[5, 2] = bad
            real, seen = B.eig_sorted, []
            with mock.patch.object(B, "eig_sorted", lambda C: seen.append(bool(np.isfinite(C).all())) or real(C)):
                self.refused("M", "finite")
            self.assertEqual(seen, [True])                  # version 1's only

    def test_an_asymmetry_only_the_difference_shows_refuses(self):
        """Codex's example: C_e passes the symmetry check, V_F - C_e doesn't, and vf-block (V3) would refuse the files."""
        self.Ce = np.diag(np.repeat([1e-78, 1e-79, 1e-80], [4, 4, 8]))
        self.Ce[8, 9] = 9e-91
        self.assertTrue(V.symmetric(self.Ce))
        self.refused("W", "V_F - C_e is symmetric")

    def test_a_v_f_that_is_not_l_c_e_l_refuses(self):
        real, n = B.fluctuation_block, []

        def second(C, t):                                   # version 1's stays right, so control R passes
            n.append(1)
            V_F, L = real(C, t)
            return V_F * (1 + (len(n) > 1) * 3e-12), L
        with mock.patch.object(B, "fluctuation_block", second):
            self.refused("W", "V_F is L C_e L")
        self.assertEqual(len(n), 2)

    def test_version_1s_files_must_be_the_pinned_ones(self):
        for k in ("v_f_csv", "blocks5d_json", "c_e_csv"):
            with mock.patch.dict(V.PINS, {k: "0" * 64}), mock.patch.object(P, "read_ce", side_effect=AssertionError("opened")):
                self.refused("R", f"{k} sha256")

    def test_a_changed_formula_refuses_before_the_inputs_are_opened(self):
        real = B.fluctuation_block
        for f in (lambda C, t: (real(C, t)[0] * (1 + 2e-12), real(C, t)[1]), lambda C, t: (real(C, t)[0], real(C, t)[1] * (1 + 2e-12))):
            with mock.patch.object(B, "fluctuation_block", f), mock.patch.object(P, "read_ce", side_effect=AssertionError("opened")):
                self.refused("R", "version 1's V_F and L")

    def test_an_l_that_does_not_fit_refuses(self):
        real = P.version1

        def after(repo):
            t = real(repo)
            self.addCleanup(setattr, B, "fluctuation_block", B.fluctuation_block)
            f = B.fluctuation_block
            bad = np.eye(16)
            bad[0, 1] = bad[1, 0] = 0.1
            B.fluctuation_block = lambda C, t: (f(C, t)[0], f(C, t)[1] @ bad @ f(C, t)[1])
            return t
        with mock.patch.object(P, "version1", after):
            self.refused("W", "commutes")

    def test_it_never_replaces_a_file(self):
        self.go()
        for n in P.NAMES:
            keep = {m: (self.d / "o" / m).read_bytes() for m in P.NAMES}
            other = next(m for m in P.NAMES if m != n)
            (self.d / "o" / other).unlink()
            with self.assertRaisesRegex(V.Stop, "no overwrite"), mock.patch.object(P, "version1", side_effect=AssertionError("too late")):
                self.go()
            self.assertEqual([p.name for p in (self.d / "o").iterdir()], [n])
            (self.d / "o" / other).write_bytes(keep[other])

    def test_a_file_made_meanwhile_stays(self):
        real = P.build
        for n in P.NAMES:
            def late(*a):
                (self.d / "o").mkdir()
                (self.d / "o" / n).write_text("someone else's")
                return real(*a)
            with mock.patch.object(P, "build", late), self.assertRaisesRegex(V.Stop, "made meanwhile"):
                self.go()
            self.assertEqual((self.d / "o" / n).read_text(), "someone else's")
            self.assertEqual([p.name for p in (self.d / "o").iterdir()], [n])
            shutil.rmtree(self.d / "o")


if __name__ == "__main__":
    unittest.main()
