"""Tests of gate_configs.py on made-up files. [FG_ND=<nd-unfolding>] python3 -B test_gate_configs.py"""
import contextlib, hashlib, io, os, sys, tempfile, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, os.environ.get("FG_ND", str(Path(__file__).resolve().parents[8] / "nd-unfolding")))
import gate_configs as gc, smooth_candidate as smooth


class Configs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.t = Path(t.name); r = np.random.default_rng(3)
        self.reco = r.uniform(-.2, 1.2, (4000, 5)).astype(np.float32); self.w = r.uniform(-.1, 1, 4000)
        self.save()

    def save(self):
        # "measured" is an object array: reading it without allow_pickle fails, so a run that touches it cannot pass
        np.savez(self.t / "i.npz", nedges=5, **{f"edges_{i}": np.array([0, .5, 1.]) for i in range(5)}, measured=np.array([None], object))
        np.savez(self.t / "b.npz", bkg_reco=self.reco, bkg_w=self.w, meta=np.array([None], object))

    def run_it(self, *how, npz=None):
        spec = [f"{p}:{hashlib.sha256(p.read_bytes()).hexdigest()}" for p in (self.t / "i.npz", self.t / "b.npz")]
        with contextlib.redirect_stdout(io.StringIO()) as s:
            rc = gc.main(["--nd", os.environ.get("FG_ND", str(Path(__file__).resolve().parents[8] / "nd-unfolding")), "--npz", npz or spec[0], "--bkg", spec[1], *how])
        return rc, s.getvalue()

    def rows(self):
        keep = ((self.reco >= 0) & (self.reco < 1)).all(axis=1) & (self.w > 0)
        return self.reco[keep].astype(float)

    def test_configurations(self):
        rc, said = self.run_it("--out", str(self.t / "o")); self.assertEqual(rc, 0); x = self.rows()
        self.assertEqual(sorted(p.name for p in (self.t / "o").iterdir()), ["c2.json", "c3p.json", "c4.json"])
        for name, cand in (("c2", "C2"), ("c3p", "C3P"), ("c4", "C4")):
            p = self.t / f"o/{name}.json"; sha = hashlib.sha256(p.read_bytes()).hexdigest(); self.assertIn(f"{sha} {name}.json", said)
            d = smooth.load_manifest(p, sha); self.assertEqual(d["module"], smooth._SPECS[cand].module); self.assertEqual(d["threads"], 32)
            if cand == "C3P": self.assertEqual(d["axis_knots"], np.quantile(x, np.linspace(0, 1, 8), axis=0).tolist()); self.assertEqual(d["c"], 1e-3)
            else: self.assertEqual((d["mean"], d["sd"]), (x.mean(axis=0).tolist(), x.std(axis=0).tolist()))
            if cand == "C2": self.assertEqual((d["D"], d["c"], d["seed"], d["tol"], d["max_iter"]), (64, 1e-3, 1042, 1e-10, 3000))
            if cand == "C4": self.assertEqual((d["n_hidden"], d["width"]), (2, 64))
        with self.assertRaises(FileExistsError): self.run_it("--out", str(self.t / "o"))

    def test_knots_only_says_nothing_else(self):
        rc, said = self.run_it("--knots-only"); self.assertEqual((rc, said), (0, "axis (8) knots: distinct\npair (4) knots: distinct\n"))
        self.assertEqual(sorted(p.name for p in self.t.iterdir()), ["b.npz", "i.npz"])
        self.reco[:, 2] = np.where(np.arange(4000) % 5 == 0, .5, self.reco[:, 2]); self.save()       # 20% on one value: 8 knots tie, 4 don't
        self.assertEqual(self.run_it("--knots-only"), (1, "axis (8) knots: TIED\npair (4) knots: distinct\n"))
        rc, _ = self.run_it("--out", str(self.t / "o")); self.assertEqual(rc, 1); self.assertFalse((self.t / "o/c3p.json").exists()); self.assertTrue((self.t / "o/c2.json").exists())

    def test_wrong_hash(self):
        with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(io.StringIO()): self.run_it("--knots-only", npz=f"{self.t / 'i.npz'}:{'0' * 64}")
        self.assertEqual(e.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
