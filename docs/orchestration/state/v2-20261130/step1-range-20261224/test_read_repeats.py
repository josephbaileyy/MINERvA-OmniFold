"""read_repeats.py on made-up files: main() from start to end, each reading and each stop. No real repeat, control, central or replica is opened."""
import contextlib, hashlib, io, json, os, sys, tempfile, unittest
from unittest import mock
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import read_repeats as m
RNG = np.random.default_rng(5)
TAB = m.table()
N = int(np.prod(m.SHAPE))


class T(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.c = RNG.uniform(1, 2, N)
        self.names = [t[0] for t in TAB]; self.sig = np.array([t[2] for t in TAB])

    def pin(self, name, x, meta=None, **kw):
        p = os.path.join(self.dir.name, name + ".npz")
        base = {"jitter_seed": None, "bootstrap_seed": None, "construction": "data", "iters": 5, "config": "R", "input_npz_sha256": m.INPUT}
        np.savez(p, xsec_flat=x, shape=np.array(m.SHAPE), meta=json.dumps({**base, **(meta or {})}), **kw)
        return {"path": p, "sha256": hashlib.sha256(open(p, "rb").read()).hexdigest()}

    def go(self, size=1e-4, s=None, change=None, control=None, target=None, replicas=None):
        """size: relative change of the repeats per cell. s: made-up statistical part per bin."""
        rep = {str(i): self.pin(f"r{i}", self.c * (1 + size * RNG.standard_normal(N)), {"jitter_seed": i}) for i in range(1, 21)}
        d = {"repeats": rep, "control": self.pin("ctl", self.c if control is None else control), "central": self.pin("cen", self.c), "replicas": replicas}
        if change:
            change(d)
        f = os.path.join(self.dir.name, "inputs.json"); json.dump(d, open(f, "w"))
        g = m.project(self.c, TAB)
        s = np.full(350, .5) if s is None else s
        old = {"bins": [[n, .3, float(v)] for n, v in zip(self.names, s)], "over": self.names[:3]}
        real = m.raw
        def raw(path, sha, what):
            return json.dumps(old).encode() if what == "compare-stat-350.json" else real(path, sha, what)
        self.k = getattr(self, "k", 0) + 1; out = os.path.join(self.dir.name, f"out{self.k}.json"); b = io.StringIO()
        with mock.patch.object(m, "raw", raw), mock.patch.object(m, "printed", lambda t: g if target is None else target(g)), \
                mock.patch.object(sys, "argv", ["x", "--inputs", f, "--inputs-sha", hashlib.sha256(open(f, "rb").read()).hexdigest(), "--out", out]), contextlib.redirect_stdout(b):
            m.main()
        return b.getvalue(), json.load(open(out))

    def stops(self, word, **kw):
        with self.assertRaises(SystemExit) as e:
            self.go(**kw)
        self.assertIn(word, str(e.exception))

    def test_bins(self):
        self.assertEqual((len(TAB), sum(t[3] for t in TAB)), (350, 248))
        no = [t[0] for t in TAB if not t[3]]
        self.assertEqual(sum(n.startswith("M205") for n in no), 96); self.assertEqual([n for n in no if n.startswith("P-pT")], [f"P-pT {i}" for i in (0, 1, 3, 4, 5, 6)])

    def test_projection(self):
        y = m.project(np.ones(N), TAB); v = dict(zip(self.names, y)); had = 100. * 100 * 100
        self.assertAlmostEqual(v["M205 13/15"] / (2 * 20 * had), 1); self.assertAlmostEqual(v["P-Eav 0"] / (4.5 * 58.5 * .1 * 100 * 100), 1)
        muon = sum(v[n] for n in self.names if n.startswith("M205"))
        for k in ("P-pT", "P-pz", "TOT"):
            self.assertAlmostEqual(sum(v[n] for n in self.names if n.startswith(k)) / muon, 1)
        self.assertLess(muon, 4.5 * 58.5 * had)

    def test_small(self):
        t, o = self.go()
        self.assertIn("READING, 350 bins: in version 2, the reaction to rounding is no larger", t); self.assertEqual(o["over"], [])

    def test_d_is_the_standard_deviation(self):
        w = {}
        def keep(d):
            w["x"] = np.array([m.project(np.load(d["repeats"][str(i)]["path"])["xsec_flat"], TAB) for i in range(1, 21)])
        _, o = self.go(change=keep)
        want = np.sqrt(((w["x"] - w["x"].mean(0)) ** 2).sum(0) / 19) / m.project(self.c, TAB) / self.sig
        np.testing.assert_allclose([q[1] for q in o["bins"]], want, rtol=1e-9)

    def test_middle_and_large(self):
        for f, word in ((1.3, "compatible with it"), (2., "NO CONCLUSION")):
            state = RNG.bit_generator.state
            _, o = self.go()
            RNG.bit_generator.state = state
            s = np.full(350, .5); s[7] = o["bins"][7][1] / f
            t, o = self.go(s=s)
            self.assertIn("READING, 350 bins: " + word, t); self.assertEqual(o["over"], [self.names[7]])

    def test_a_bin_that_is_not_exact_counts_only_in_the_350(self):
        i = self.names.index("M205 0/0"); s = np.full(350, .5); s[i] = 1e-9
        t, _ = self.go(s=s)
        self.assertIn("350 bins: NO CONCLUSION", t); self.assertIn("248 exact bins: in version 2", t)

    def test_replicas(self):
        ex = np.array([t[3] for t in TAB]); g = m.project(self.c, TAB)
        xs = [self.c * (1 + .01 * RNG.standard_normal(N)) for _ in range(12)]
        pins = [self.pin(f"b{i}", x) for i, x in enumerate(xs)]
        own = np.std([m.project(x, TAB) for x in xs], axis=0, ddof=1) / g / self.sig
        with mock.patch.object(m, "REPLICAS", 12):
            t, o = self.go(s=np.where(ex, own, .5), replicas=pins)
            np.testing.assert_allclose([q[2] for q in o["bins"]], own, rtol=1e-6); self.assertIn("replicas on our own grid", t)
            self.stops("don't give the printed statistical", replicas=pins)
        self.stops("not 2,000", replicas=pins)

    def test_stops(self):
        c = self.c.copy(); c[3] *= 1 + 1e-15 * 4
        self.stops("1 cells differ", control=c)
        self.stops("printed values in the exact bins", target=lambda g: g * (1 + 1e-6 * (np.arange(350) == 349)))
        self.stops("not exactly 20", change=lambda d: d["repeats"].pop("20"))
        self.stops("named twice", change=lambda d: d["repeats"].update({"20": d["repeats"]["19"]}))
        self.stops("another sha256", change=lambda d: d["repeats"]["4"].update(sha256="0" * 64))
        self.stops("its record says", change=lambda d: d["repeats"].update({"4": self.pin("w", self.c * 1.1, {"jitter_seed": 5})}))
        self.stops("its record says", change=lambda d: d["repeats"].update({"4": self.pin("w", self.c * 1.1, {"jitter_seed": 4, "bootstrap_seed": 1})}))
        self.stops("shape, or a value", change=lambda d: d["repeats"].update({"4": self.pin("w", np.append(self.c[1:], np.nan), {"jitter_seed": 4})}))


if __name__ == "__main__":
    unittest.main()
