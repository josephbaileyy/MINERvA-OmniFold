"""Tests for item5_s0.py (KI-113 item (5)), synthetic only: no fetched input is needed. They cover ibu-chi's spec
tests 1-8 (DIR-RULING-KI113-ITEM5-1221). Requires numpy; run: python -m unittest test_item5_s0 (from this directory)."""
import hashlib
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("ITEM5_REPO") or HERE.parents[7])   # the repo root; override for a copied tree
sys.path.insert(0, str(HERE))
import item5_s0 as I  # noqa: E402
import rebuild_lib as L  # noqa: E402

R = I.load_fd(REPO)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tiny_input(d: Path, n: int = 400, seed: int = 0) -> Path:
    rng = np.random.default_rng(seed)
    mc = rng.uniform(0, 2, size=(n, 2))
    wt = rng.uniform(0.5, 1.5, n)
    pt = rng.uniform(size=n) < 0.9
    e = np.array([0.0, 1.0, 2.0])
    ofin, _ = np.histogramdd(mc[pt], bins=[e, e], weights=wt[pt])
    p = d / "lat.npz"
    np.savez(p, nedges=2, edges_0=e, edges_1=e, MCgen=mc, w_truth=wt, pass_truth=pt, denom_nd=(1.25 * ofin).ravel())
    return p


def product(d: Path, name: str, inp_sha: str, b, y: np.ndarray, construction="data", schema="s5p-numerics/1",
            bkg_sha: str = "b" * 64) -> Path:
    p = d / name
    meta = {"schema": schema, "construction": construction, "bootstrap_seed": b, "input_npz_sha256": inp_sha,
            "bkg_dump_sha256": bkg_sha}
    np.savez(p, meta=json.dumps(meta), xsec_flat=y)
    return p


class T1FixedProductIdentity(unittest.TestCase):
    def test_identity(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            lp = tiny_input(d)
            inp = L.Input(lp, sha(lp))
            y = np.array([1.0, 2.0, 3.0, 4.0])
            got = L.fixed_product(product(d, "r.npz", inp.sha, 7, y), inp)[0]
            z = np.load(lp)
            pt = z["pass_truth"]
            pm = np.random.default_rng(7 + 10_000_000).poisson(1.0, len(z["w_truth"])).astype(float)
            e = [z["edges_0"], z["edges_1"]]
            c = np.histogramdd(z["MCgen"][pt], bins=e, weights=z["w_truth"][pt])[0].ravel() / z["denom_nd"]
            cb = np.histogramdd(z["MCgen"][pt], bins=e, weights=(z["w_truth"] * pm)[pt])[0].ravel() / z["denom_nd"]
            np.testing.assert_allclose(got, y * cb / c, rtol=1e-12)


def rand_D(rng, boot):
    return {P: {b: rng.uniform(0.9, 1.1, 2) for b in (None, *boot[P])} for P in ("PA", "PB")}


class T2Arithmetic(unittest.TestCase):
    def test_stage0_formula(self):
        D = rand_D(np.random.default_rng(1), R.cp.BOOT)
        s = I.stage0(R, D)
        st = lambda n, d: (n[1] / d[1]) / (n[0] / d[0]) - 1  # noqa: E731
        s0 = st(D["PB"][None], D["PA"][None])
        pairs = [st(D["PB"][bb], D["PA"][ba]) for ba, bb in zip(R.cp.BOOT["PA"], R.cp.BOOT["PB"])]
        self.assertAlmostEqual(s["s0"], s0, places=15)
        np.testing.assert_allclose(s["replica_pair_steps"], pairs, rtol=1e-14)
        self.assertAlmostEqual(s["sigma0"], float(np.sqrt(np.mean((np.array(pairs) - s0) ** 2))), places=15)

    def test_cn_formula_through_five_b_block(self):
        rng = np.random.default_rng(2)
        ncell, nfine = 4, 12
        grid = types.SimpleNamespace(cells=lambda x, U=rng.uniform(0, 1, (ncell, nfine)): U @ x)
        prod = {P: {"t": rng.uniform(1, 2, nfine), "x": {b: rng.uniform(1, 2, nfine) for b in (None, *R.cp.BOOT[P])}}
                for P in I.PERS}
        e5 = {"PA": 0.5, "PB": 0.3, "PC": 0.2}
        T = {P: grid.cells(prod[P]["t"]) for P in I.PERS}
        x = {P: grid.cells(prod[P]["x"][None]) for P in I.PERS}
        Dd = {P: [grid.cells(prod[P]["x"][b]) / x[P] - 1 for b in R.cp.BOOT[P]] for P in I.PERS}
        rr = {P: x[P] / T[P] for P in I.PERS}
        mbar = sum(e5[P] * rr[P] for P in I.PERS)
        g5 = {P: rr[P] / mbar - 1 for P in I.PERS}
        V2 = sum(v * v for v in e5.values())
        k = V2 / (1 - V2)
        C = k * sum(e5[P] * np.outer(g5[P], g5[P]) for P in I.PERS)
        Cn = np.mean([k * sum(e5[P] * np.outer(Dd[P][i] - sum(e5[Y] * Dd[Y][i] for Y in I.PERS),
                                                Dd[P][i] - sum(e5[Y] * Dd[Y][i] for Y in I.PERS)) for P in I.PERS)
                      for i in range(R.cp.N_BOOT)], axis=0)
        saved = R.five_b_readout
        R.five_b_readout = lambda deploy: {"constants": {"exposure_share": e5}, "C_PL5D": {"C_PL5D_rel": C.tolist()}}
        try:
            c, cn = I.five_b_block(R, grid, prod, REPO)
            np.testing.assert_allclose(c, C, rtol=1e-12)
            np.testing.assert_allclose(cn, Cn, rtol=1e-12)
            # spec test 4b: a perturbed committed C is refused
            R.five_b_readout = lambda deploy: {"constants": {"exposure_share": e5},
                                               "C_PL5D": {"C_PL5D_rel": (C * (1 + 1e-6)).tolist()}}
            with self.assertRaises(L.Refused):
                I.five_b_block(R, grid, prod, REPO)
        finally:
            R.five_b_readout = saved
        self.assertIs(R.five_b.__name__, "five_b")   # the patch is undone


class T3CInput(unittest.TestCase):
    def test_flipped_byte(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "f.npz"
            p.write_bytes(b"abcdef" * 100)
            pin = sha(p)
            I.check_pin(p, pin, "test")
            raw = bytearray(p.read_bytes())
            raw[123] ^= 1
            p.write_bytes(bytes(raw))
            with self.assertRaises(L.Refused):
                I.check_pin(p, pin, "test")


class T4CRepro(unittest.TestCase):
    def test_perturbed_replica(self):
        D = rand_D(np.random.default_rng(3), R.cp.BOOT)
        u = I.stage0(R, D)
        rec = {"s0": u["s0"], "sigma0": u["sigma0"], "branch": u["branch"], "replica_pair_steps": u["replica_pair_steps"]}
        I.repro_stage0(u, rec)
        D["PB"][R.cp.BOOT["PB"][4]] = D["PB"][R.cp.BOOT["PB"][4]] * np.array([1.0, 1 + 1e-10])
        with self.assertRaises(L.Refused):
            I.repro_stage0(I.stage0(R, D), rec)


class T5PrintedFormats(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(I.printed({"s0": 0.0512345, "sigma0": 0.0044449}),
                         {"rpd-s0": "5.12", "rpd-s0-sigma": "0.44", "rpd-s0-z": "11.5"})
        self.assertEqual(I.printed({"s0": 0.074996, "sigma0": 0.01})["rpd-s0-z"], "7.5")
        self.assertEqual(I.printed({"s0": 0.05, "sigma0": 0.007375})["rpd-s0-sigma"], "0.74")


class T6Branch(unittest.TestCase):
    def test_boundary(self):
        s0 = 0.05
        self.assertGreaterEqual(s0, R.SEES_MIN)
        self.assertEqual(R.stage0_branch(s0, s0 / R.SEES_Z * (1 - 1e-9)), "SEES")
        self.assertEqual(R.stage0_branch(s0, s0 / R.SEES_Z * (1 + 1e-9)), "OTHER")


class T7Refusals(unittest.TestCase):
    def test_split_or_nondata(self):
        inp = types.SimpleNamespace(sha="a" * 64)
        for meta in ({"schema": "s5p-numerics/1", "construction": "pseudo", "bootstrap_seed": 3},
                     {"schema": "other/1", "construction": "data", "split_key": "half", "bootstrap_seed": 3}):
            with self.assertRaises(L.Refused):
                L.check_full_row_bootstrap(dict(meta, input_npz_sha256=inp.sha), "p", inp)
        with tempfile.TemporaryDirectory() as t:
            I.check_unfold_meta(product(Path(t), "ok.npz", "a" * 64, 3, np.ones(4)), 3, "a" * 64, "b" * 64)
            p = product(Path(t), "u.npz", "a" * 64, 3, np.ones(4), construction="pseudo")
            with self.assertRaises(L.Refused):
                I.check_unfold_meta(p, 3, "a" * 64, "b" * 64)
            p = product(Path(t), "v.npz", "a" * 64, 4, np.ones(4))
            with self.assertRaises(L.Refused):        # meta seed is not the file's seed
                I.check_unfold_meta(p, 3, "a" * 64, "b" * 64)
            p = product(Path(t), "w.npz", "a" * 64, 3, np.ones(4), bkg_sha="c" * 64)
            with self.assertRaises(L.Refused):        # meta bkg is not the period's bkg pin (addendum)
                I.check_unfold_meta(p, 3, "a" * 64, "b" * 64)


BOOT8 = {"PA": (11, 12), "PB": (21, 22), "PC": (31, 32)}


def fake_tree(t: Path):
    """A synthetic e_dir and repo (INVENTORY, 5B check receipts as a stub) for load_products."""
    d, repo = t / "e", t / "repo"
    for sub in ("unf/PA", "unf/PB", "unf/PC", "truth", "dumps"):
        (d / sub).mkdir(parents=True)
    inv, lat, bkg = [], {}, {}
    for P in I.PERS:
        lp, bp = d / "dumps" / f"lat_{P}.npz", d / "dumps" / f"lat_{P}_bkg.npz"
        np.savez(lp, tag=np.array([I.PERS.index(P)]))
        np.savez(bp, tag=np.array([10 + I.PERS.index(P)]))
        lat[P], bkg[P] = sha(lp), sha(bp)
        tp = d / "truth" / f"truth_{P}.npz"
        np.savez(tp, meta_json=json.dumps({"schema": "s5p-mc-truth-pred/1", "npz_sha256": lat[P]}), xsec_flat=np.ones(3))
        inv.append(f"{sha(tp)}  /x/truth/{tp.name}")
        for b in (None, *BOOT8[P]):
            n = f"5b_{P}_b{'-' if b is None else b}_j-.npz"
            up = product(d / "unf" / P, n, lat[P], b, np.full(3, 2.0), bkg_sha=bkg[P])
            inv.append(f"{sha(up)}  /x/unf/{P}/{n}")
    (repo / Path(I.INVENTORY).parent).mkdir(parents=True)
    (repo / I.INVENTORY).write_text("\n".join(inv) + "\n")
    fake = types.SimpleNamespace(cp=types.SimpleNamespace(BOOT=BOOT8),
                                 check_5b=lambda r, P: {"files": {"lat_npz": ["x", lat[P]], "lat_bkg": ["x", bkg[P]]}},
                                 sa=types.SimpleNamespace(xs=lambda p: np.asarray(np.load(p)["xsec_flat"], float)))
    return d, repo, fake


class T8CentralsNotFixed(unittest.TestCase):
    def test_spy(self):
        with tempfile.TemporaryDirectory() as t:
            d, repo, fake = fake_tree(Path(t))
            calls = []
            spy = lambda path, P: calls.append((P, path.name)) or np.full(3, 3.0)  # noqa: E731
            p0, p1, rec, miss = I.load_products(fake, repo, d, spy)
            self.assertEqual(miss, [])
            self.assertEqual(len(calls), 6)
            self.assertTrue(all("_b-_" not in n for _, n in calls))
            for P in I.PERS:
                self.assertIs(p1[P]["x"][None], p0[P]["x"][None])
                self.assertEqual(float(p1[P]["x"][BOOT8[P][0]][0]), 3.0)
            self.assertEqual(len(rec), 3 * 6)
            # a bkg file off its pin is refused (addendum)
            bp = d / "dumps" / "lat_PB_bkg.npz"
            np.savez(bp, tag=np.array([99]))
            with self.assertRaises(L.Refused):
                I.load_products(fake, repo, d, spy)


class T9PartialPC(unittest.TestCase):
    def test_pc_missing_names_files_and_keeps_stage0(self):
        with tempfile.TemporaryDirectory() as t:
            d, repo, fake = fake_tree(Path(t))
            (d / "dumps" / "lat_PC_bkg.npz").unlink()
            p0, p1, rec, miss = I.load_products(fake, repo, d, lambda path, P: np.full(3, 3.0))
            self.assertEqual(miss, ["lat_PC_bkg.npz"])
            self.assertEqual(sorted(p0), ["PA", "PB"])
            self.assertTrue(all("PC" not in k for k in rec))

    def test_pa_missing_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            d, repo, fake = fake_tree(Path(t))
            (d / "unf" / "PA" / "5b_PA_b12_j-.npz").unlink()
            with self.assertRaises(L.Refused):
                I.load_products(fake, repo, d, lambda path, P: np.full(3, 3.0))


class T11DuplicateBasenames(unittest.TestCase):
    def test_duplicate_refused_and_named(self):
        with tempfile.TemporaryDirectory() as t:
            d, repo, fake = fake_tree(Path(t))
            (d / "copy").mkdir()
            dup = d / "copy" / "lat_PA.npz"
            dup.write_bytes((d / "dumps" / "lat_PA.npz").read_bytes())    # an identical cross-check copy
            with self.assertRaises(L.Refused) as cm:
                I.load_products(fake, repo, d, lambda path, P: np.full(3, 3.0))
            self.assertIn("occurs twice", str(cm.exception))
            self.assertIn(str(dup), str(cm.exception))
            with self.assertRaises(L.Refused):
                I.index_files(d)


class T10PinSources(unittest.TestCase):
    def test_stage0_digests_equal_inventory(self):
        """The addendum's single pin source: stage0.json's 25 staged unfold/truth digests equal 5B's INVENTORY."""
        spins = json.loads((REPO / I.STAGE0).read_text())["inputs_sha256"]
        inv = I.inventory(REPO)
        staged = {k: v for k, v in spins.items() if k.startswith("5b/")}
        self.assertEqual(len(staged), 25)
        for k, v in staged.items():
            self.assertEqual(inv[Path(k).name], v, k)


if __name__ == "__main__":
    unittest.main()
