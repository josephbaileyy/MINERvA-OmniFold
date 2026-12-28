"""The own factors of flux and interaction, from made-up files in the form of ens-build's mk_own.py. python3 test_constants.py (needs numpy)"""
import hashlib, json, sys, tempfile, unittest
from pathlib import Path
try:
    import numpy as np
except ImportError:
    if __name__ == "__main__":
        class NoNumpy(unittest.TestCase):
            def test_skipped(self):
                self.skipTest("numpy isn't installed here")
        unittest.main()
    raise
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mk_constants as mc  # noqa: E402

EDGES = np.array([0, .07, .15, .3, 4.5])
FLUX = np.array([3e-8, 3.1e-8, 3.3e-8, 3e-8])
RUNS = ["S1_Flux_0", "S1_Flux_1", "S1_MaRES_0", "S1_MaRES_1"]
NAMES = ["Flux_0", "Flux_1", "MaRES_0", "MaRES_1"]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
weigh = lambda pt, flux, nucleons, pot: 1 / (flux[np.searchsorted(EDGES, pt, side="right") - 1] * nucleons * pot)
CENTRAL = weigh((EDGES[1:] + EDGES[:-1]) / 2, FLUX, 3e30, 1e21)


class Test(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def own(self, change=None, row=None, passed=True):
        """own.json with two steps of two runs each; the first run of each is a detector variation too much, which isn't own-weights."""
        steps = []
        for n in (0, 1):
            root, rows = self.d / f"step-{n}", ["class\trun\tadded_sha256", f"detector\tS1_MinosEfficiency_{n}\t{'0' * 64}"]
            for i in (n, n + 2):
                a = {"run": np.array(RUNS[i]), "flux": FLUX * (1 + .01 * (i + 1) if i < 2 else 1), "flux_edges_pt": EDGES, "n_nucleons": np.array(3e30),
                     "data_pot": np.array(1e21), "flux_universe": np.array(i if i < 2 else -1)}
                if change:
                    change(i, a)
                p = root / RUNS[i] / "record.added.npz"
                p.parent.mkdir(parents=True, exist_ok=True)
                np.savez(p, **a)
                rows.append(f"own-weights\t{RUNS[i]}\t{sha(p)}")
            if row:
                row(n, rows)
            m = self.d / f"m{n}.tsv"; m.write_text("\n".join(rows) + "\n")
            c = self.d / f"m{n}.check.json"; c.write_text(json.dumps({"pass": passed, "members_sha256": sha(m)}))
            steps.append({"members": {"path": str(m), "sha256": sha(m)}, "check": {"path": str(c), "sha256": sha(c)}, "root": str(root)})
        p = self.d / "own.json"; p.write_text(json.dumps({"steps": steps}))
        return mc.own_factors((p, sha(p)), NAMES, {"Flux_0", "Flux_1"}, CENTRAL, EDGES, weigh)

    def test_right(self):
        got = self.own()
        self.assertEqual(sorted(got), NAMES)
        for i, n in enumerate(NAMES):
            np.testing.assert_allclose(got[n], CENTRAL / (1 + .01 * (i + 1) if i < 2 else 1), rtol=1e-14)

    def test_refused(self):
        def put(i, k, v):
            return lambda j, a: a.update({k: v}) if i == j else None
        for why, kw in (("belongs to another run", {"change": put(0, "run", np.array("S1_Flux_1"))}),
                        ("belongs to another run or grid", {"change": put(0, "flux_edges_pt", EDGES * 2)}),
                        ("another flux than its name", {"change": put(1, "flux_universe", np.array(7))}),
                        ("another flux than the central", {"change": put(3, "flux", FLUX * 1.01)}),
                        ("isn't positive", {"change": put(0, "flux", FLUX * -1)}),
                        ("not those of the 4", {"row": lambda n, rows: rows.pop() if n else None}),
                        ("another checksum", {"row": lambda n, rows: rows.append(rows.pop()[:-64] + "0" * 64)}),
                        ("own check didn't pass", {"passed": False})):
            with self.assertRaises(SystemExit) as e:
                self.own(**kw)
            self.assertIn(why, str(e.exception))


if __name__ == "__main__":
    unittest.main()
