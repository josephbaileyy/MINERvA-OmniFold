"""Tests of hp_gen.py and hp_answer.py with made-up events. ROOT is replaced by a stand-in; gen_to_xsec5d.py is the real one.
Runs in a checkout, as nd-unfolding/hidden_property."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.modules.setdefault("ROOT", mock.MagicMock())
import hp_answer as A  # noqa: E402
import hp_cost as C  # noqa: E402
import hp_count as H  # noqa: E402
import hp_gen as G  # noqa: E402
import gen_to_xsec5d as X  # noqa: E402
import test_hp_count as T  # noqa: E402

CODES = {2212: (1, 1), 2112: (1, 0), 211: (101, 1), -211: (101, -1), 111: (101, 0), 22: (999, 0), 321: (110, 1)}
EDGES = T.EDGES


def made_up(n, seed, **share):
    rng = np.random.default_rng(seed)
    kinds, p = [2212, 2112, 211, -211, 111, 22, 321], share.get("p", [.3, .3, .12, .08, .1, .08, .02])
    out = []
    for _ in range(n):
        pt, pz = rng.uniform(0.0, 0.8), rng.uniform(1.2, 6)
        phi = rng.uniform(0, 6.28)
        emu = np.sqrt(pt**2 + pz**2 + 0.105658**2)
        out.append({"mu": (emu, pt * np.cos(phi), pt * np.sin(phi), pz), "enu": emu + rng.exponential(0.8), "w": rng.uniform(0.5, 2),
                    "had": [T.particle(rng.choice(kinds, p=p), rng.exponential(200), rng.uniform(0, 120), rng.uniform(0, 6.28)) for _ in range(rng.integers(0, 16))]})
    return out


def final_events(path, events, run):
    """GiBUU's FinalEvents.dat: run, event, id, charge, weight, position (3), energy, momentum (3), history, process, neutrino energy."""
    rows = []
    for i, e in enumerate(events):
        line = lambda pid, q, p4, w=e["w"], i=i, e=e: [run, i + 1, pid, q, w, 0, 0, 0, *p4, 0, 1, e["enu"]]  # noqa: E731
        rows.append(line(902, -1, e["mu"]))
        rows += [line(*CODES[c], [E / 1000, x / 1000, y / 1000, z / 1000]) for c, E, x, y, z in e["had"]]
        if i % 50 == 0:
            rows.append(line(1, 1, [1.5, 0, 0, 1.1], 0.0))       # a particle with weight zero doesn't count
    np.random.default_rng(run).shuffle(rows)
    np.savetxt(path, rows, header="made up", fmt="%.17g")


class Gibuu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.sets = [made_up(1500, 1), made_up(1300, 2)]
        cls.files = [cls.root / f"task{i}.dat" for i in (1, 2)]
        for i, (f, e) in enumerate(zip(cls.files, cls.sets)):
            final_events(f, e, i + 1)
        cls.mine, cls.theirs, cls.edges, cls.angle = G.read("gibuu", cls.files, [])
        cls.r = G.count(cls.mine, cls.theirs, cls.edges, cls.angle)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_tables_event_by_event(self):
        want = {k: np.zeros((65856, n)) for k, n in H.PROPERTIES.items()}
        n = 0
        for e in [*self.sets[0], *self.sets[1]]:
            pt, pz = np.hypot(*e["mu"][1:3]), e["mu"][3]
            if not (0 <= pt <= 4.5 and 1.5 <= pz <= 60 and np.arctan2(pt, pz) < np.radians(20)):
                continue
            n += 1
            q0, emu = e["enu"] - e["mu"][0], e["mu"][0]
            ea = sum(E - {2212: 938.27, 211: 139.57}.get(abs(c), 0) for c, E, *_ in e["had"] if abs(c) in (22, 111, 211, 2212)) / 1000
            pmu = np.sqrt(emu**2 - X.gibew.M_MU**2)
            q2 = 2 * e["enu"] * emu * (1 - pz / pmu)
            W = np.sqrt(max(X.gibew.M_NUCLEON**2 + 2 * q0 * X.gibew.M_NUCLEON - q2, 0))
            q3 = np.sqrt(pt**2 + (e["enu"] - pz) ** 2)
            at = H.fine(np.array([[pt, pz, ea, q3, W]]), EDGES)[0]
            if at >= 0:
                k = H.classes(T.events(e["had"])[0])
                for p in want:
                    want[p][at, k[p][0]] += e["w"]
        self.assertEqual(self.r["record"]["events"], n)
        self.assertGreater(want["main"].sum(), 100)
        for p in want:
            np.testing.assert_allclose(self.r["tables"][f"{p}/base/w"], want[p], rtol=1e-9, atol=1e-12, err_msg=p)
        for g in H.AXES:
            self.assertAlmostEqual(self.r["tables"][f"main/{g}/w"].sum(), want["main"].sum(), places=6)
        self.assertFalse(any(k.startswith("main-without") for k in self.r["tables"]))      # no hydrogen here

    def test_the_parts_size_doesnt_matter(self):
        with mock.patch.object(G, "CHUNK", 97):
            r = G.count(self.mine, self.theirs, self.edges, self.angle)
        for k, v in self.r["tables"].items():
            np.testing.assert_allclose(r["tables"][k], v, rtol=1e-12, err_msg=k)

    def test_the_charm_by_cell(self):
        with mock.patch.object(G, "charmed", lambda code: code == 321):      # the made-up events have kaons, no charm
            r = G.count(self.mine, self.theirs, self.edges, self.angle)
        rows = G.select(self.mine, self.theirs, self.angle)
        def has(i):                                      # among the event's 12 particles with the most energy, as in every property
            mine = (self.mine["event"] == i) & ~np.isin(np.abs(self.mine["pdg"]), H.LEFT_OUT)
            return 321 in self.mine["pdg"][mine][np.argsort(-self.mine["p4"][mine, 0], kind="stable")][:H.SLOTS]
        on = np.array([has(i) for i in rows])
        w = np.asarray(self.theirs.get("weight_raw", np.ones(len(rows))), float)
        cell = H.fine(np.column_stack([self.theirs[a] for a in H.AXES]), self.edges)
        want = np.zeros(len(r["tables"]["charm/base/w"]))
        for c, x, y in zip(cell, on, w):
            if c >= 0 and x:
                want[c] += y
        self.assertGreater(want.sum(), 0)
        np.testing.assert_allclose(r["tables"]["charm/base/w"], want, rtol=1e-12)
        self.assertEqual(self.r["tables"]["charm/base/w"].sum(), 0)

    def test_the_control_can_fail(self):
        i = int(np.flatnonzero(self.mine["pdg"] == 2212)[50])
        p4 = self.mine["p4"].copy()
        p4[self.mine["pdg"] == 2212, 0] += 1e-6
        for bad in ({"p4": p4}, {"pt": self.mine["pt"] + 1e-6}, {"event": np.roll(self.mine["event"], 1)}, {"pdg": np.where(np.arange(len(p4)) >= i, 22, self.mine["pdg"])}):
            with self.assertRaises(C.Refused):
                G.count({**self.mine, **bad}, self.theirs, self.edges, self.angle)
        with self.assertRaises(C.Refused):
            G.count(self.mine, {**self.theirs, "pt": self.theirs["pt"][:-1]}, self.edges, self.angle)

    def test_codes(self):
        code = lambda *p: G.gibuu_code(np.array([x for x, _ in p]), np.array([q for _, q in p]))  # noqa: E731
        self.assertEqual(code((1, 1), (1, 0), (1, -1), (101, 1), (101, 0), (101, -1), (999, 0), (902, -1), (912, 0)).tolist(), [2212, 2112, -2212, 211, 111, -211, 22, 13, 14])
        seen = code((32, 0), (33, 1), (53, -1), (55, -1), (59, 1), (61, 0), (110, 0), (111, -1), (113, 0), (118, 1), (121, -1))   # net strangeness
        self.assertTrue(H.strange(seen).all())
        plain = code((102, 0), (106, 0), (107, 0), (56, 1), (57, 2), (58, 0), (108, 0), (109, 0), (114, 1), (115, 0), (116, 0), (117, -1))
        self.assertFalse(H.strange(plain).any())
        self.assertFalse(np.isin(np.abs(plain), (2212, 2112, 211, 111, 22, 13, 14)).any())
        self.assertEqual(G.charmed(plain).tolist(), [False] * 3 + [True] * 9)
        for bad in ((2, 1), (31, 0), (62, 0), (100, 0), (103, 0), (104, 0), (105, 0), (122, 0), (997, 1), (-1, 0), (1, 2), (101, 2)):
            with self.assertRaisesRegex(C.Refused, "unknown GiBUU codes"):
                code((1, 1), bad)

    def test_the_whole_program(self):
        d = Path(tempfile.mkdtemp(dir=self.root))
        lst = d / "files.txt"
        lst.write_text("".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f}\n" for f in self.files))
        def run(*a):
            said = io.StringIO()
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                return G.main([*map(str, a)]), said.getvalue()
        import met_partb as B
        def require(path, sha, opener=None):                    # met_partb opens through ref_g1, which only study_grid loads
            if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                raise ValueError("another file")
        with mock.patch.object(B, "require_sha", require):
            rc, said = run("--generator", "gibuu", "--files", lst, "--out", d / "g.npz")
            self.assertEqual((rc, said), (0, f"written: {d / 'g.npz'}; control passes\n"))
            self.assertEqual(run("--generator", "gibuu", "--files", lst, "--out", d / "g.npz")[0], 2)
            self.assertEqual(run("--generator", "nuwro", "--files", lst, "--out", d / "n.npz")[0], 2)
            lst.write_text("0" * 64 + f"  {self.files[0]}\n")
            self.assertEqual(run("--generator", "gibuu", "--files", lst, "--out", d / "x.npz")[0], 2)
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["files.txt", "g.npz"])


class Root(unittest.TestCase):
    """The gst reader with a stand-in for the four things it uses of ROOT. review has tried it with the real one."""

    def tree(self, events, cc, threads=False, short=False):
        obj = lambda rows: np.array([*rows, None], object)[:-1]  # noqa: E731
        had = [[(c, E / 1000, x / 1000, y / 1000, z / 1000) for c, E, x, y, z in e["had"]] for e in events]
        col = {"nf": np.array([len(h) for h in had]), "cc": np.array(cc), "tgt": np.where(np.arange(len(events)) % 9 == 0, 1000010010, 1000060120)}
        col |= {k: np.array([e["mu"][i] for e in events]) for k, i in (("pxl", 1), ("pyl", 2), ("pzl", 3))}
        col |= {k: obj([np.array([q[i] for q in h]) for h in had]) for i, k in enumerate(("pdgf", "Ef", "pxf", "pyf", "pzf"))}

        class Frame:
            def __init__(self, on=None):
                self.on = np.ones(len(events), bool) if on is None else on

            def Filter(self, what):
                assert what == "cc"
                return Frame(self.on & col["cc"])

            def AsNumpy(self, names):
                return {k: col[k][self.on] for k in names}

        def one_column(kind):
            def fill(node, k):
                self.assertEqual(kind, "int" if k == "pdgf" else "double")
                x = np.concatenate(col[k][node.on])
                return x[:-1] if short else x
            return fill
        return types.SimpleNamespace(RDataFrame=lambda tree, fn: Frame(), IsImplicitMTEnabled=lambda: threads, gInterpreter=mock.MagicMock(),
                                     RDF=types.SimpleNamespace(AsRNode=lambda d: d), hp_one_column={k: one_column(k) for k in ("int", "double")})

    def test_refusals(self):
        ev = made_up(50, 8)
        for bad in ({"threads": True}, {"short": True}):
            with mock.patch.dict(sys.modules, ROOT=self.tree(ev, np.ones(50, bool), **bad)), self.assertRaises(C.Refused):
                G.root_events(["x"], "gst", "cc")

    def test_genie(self):
        ev = made_up(3000, 7)
        cc = np.random.default_rng(1).random(3000) < 0.8
        with mock.patch.dict(sys.modules, ROOT=self.tree(ev, cc)):
            mine = G.root_events(["x"], "gst", "cc")
        kept = [e for e, c in zip(ev, cc) if c]
        pt, pz = np.array([np.hypot(*e["mu"][1:3]) for e in kept]), np.array([e["mu"][3] for e in kept])
        on = (pz >= 1.5) & (np.arctan2(pt, pz) < np.radians(20))
        ea = np.array([sum(E - {2212: 938.27, 211: 139.57}.get(abs(c), 0) for c, E, *_ in e["had"] if abs(c) in (22, 111, 211, 2212)) for e in kept]) / 1000
        rng = np.random.default_rng(3)
        theirs = {"pt": pt[on], "pz": pz[on], "eavail": ea[on], "q3": rng.uniform(0.3, 2, on.sum()), "W": rng.uniform(0.9, 2.5, on.sum()), "edges": EDGES}
        r = G.count(mine, theirs, EDGES, np.radians(20))
        light = (np.flatnonzero(cc) % 9 == 0)[on]
        self.assertEqual(r["record"]["on_hydrogen"], int(light.sum()))
        cell = H.fine(np.column_stack([theirs[a] for a in H.AXES]), EDGES)
        k = H.classes(T.events(*[e["had"] for e, o in zip(kept, on) if o])[0])["main"]
        for name, w in (("main", cell >= 0), ("main-without-hydrogen", (cell >= 0) & ~light)):
            want = np.zeros((65856, 13))
            np.add.at(want, (cell[w], k[w]), 1)
            np.testing.assert_array_equal(r["tables"][f"{name}/base/n"], want)


class Answer(unittest.TestCase):
    """From made-up tables to the answer. Sixteen cells; each axis' finer grid repeats the base one."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        t = {}
        det, miss = np.zeros((16, 13)), np.zeros((16, 13))
        det[:, 0], det[:, 5], miss[:, 0], miss[:, 5] = 90000, 10000, 50000, 50000
        for g in A.GRIDS:
            for s, x in (("det", det), ("miss", miss)):
                t |= {f"main/{g}/{s}/{k}": x for k in ("n", "w", "w2")}
            t |= {f"main/{g}/unmatched": np.zeros((16, 2)), f"cell/{g}": np.arange(16), f"unit/{g}": np.ones(16)}
        for p, n in H.PROPERTIES.items():
            if p != "main":
                for s, x in (("det", det), ("miss", miss)):
                    t |= {f"{p}/base/{s}/{k}": np.column_stack([x[:, 0], x[:, 5], np.zeros((16, n - 2))]) for k in ("n", "w", "w2")}
                t[f"{p}/base/unmatched"] = np.zeros((16, 2))
        cls.sim = t
        cls.files = {"sim": cls.write("sim", {"schema": "hidden-property-simulation/1", "controls": {"pass": True}}, t)}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def write(cls, name, rec, tables):
        f = Path(tempfile.mkdtemp(dir=cls.root)) / f"{name}.npz"
        np.savez(f, record=json.dumps(rec), **tables)
        return [str(f), hashlib.sha256(f.read_bytes()).hexdigest()]

    def gen(self, name, share, light=None, finer=None):
        """A generator with this share of class 5 (0.3 is the simulation's own)."""
        t, n = {}, 10**6
        two = lambda s, k=13, at=5: np.column_stack([np.full(16, n * (1 - s))] + [np.full(16, n * s) if i == at else np.zeros(16) for i in range(1, k)])  # noqa: E731
        for g in A.GRIDS:
            s = finer[1] if finer and finer[0] == g else share
            t |= {f"main/{g}/{k}": two(s) for k in ("n", "w", "w2")}
            if light is not None:
                t |= {f"main-without-hydrogen/{g}/{k}": two(light) for k in ("n", "w", "w2")}
        for p, k in H.PROPERTIES.items():
            if p != "main":
                t |= {f"{p}/base/{x}": two(share, k, 1) for x in ("n", "w", "w2")}
        t["charm/base/w"] = np.arange(16) * 1e4
        return self.write(name, {"schema": "hidden-property-generator/1", "generator": name}, t)

    def run_(self, gone=(), sim=None, **gens):
        out = Path(tempfile.mkdtemp(dir=self.root)) / "a.json"
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            rc = A.main(["--sim", *(sim or self.files["sim"]), *(x for n, f in gens.items() for x in ("--gen", n, *f)), "--gone", *gone, "--out", str(out)])
        return rc, json.loads(out.read_text()) if rc == 0 else said.getvalue()

    @staticmethod
    def by_hand(s):
        """Class weights (1 - s) / 0.7 and s / 0.3; detected 0.9 : 0.1, missed 0.5 : 0.5 of half the weight each."""
        a, b = (1 - s) / 0.7, s / 0.3
        return 100 * 0.5 * ((0.9 * a + 0.1 * b) - (0.5 * a + 0.5 * b))

    def test_the_answer(self):
        g = {"genie_cv": self.gen("genie_cv", 0.3, light=0.32), "genie_mec": self.gen("genie_mec", 0.301), "nuwro": self.gen("nuwro", 0.32), "gibuu": self.gen("gibuu", 0.5)}
        rc, r = self.run_(**g)
        self.assertEqual(rc, 0, r)
        r = r["generators"]
        self.assertEqual([r[n]["outcome"] for n in A.GENERATORS], ["holds", "holds", "fails", "fails"])
        for n, s in (("genie_cv", 0.3), ("genie_mec", 0.301), ("nuwro", 0.32), ("gibuu", 0.5)):
            np.testing.assert_allclose(r[n]["cost"], self.by_hand(s), atol=1e-9)
            for p in H.PROPERTIES:
                if p != "main":
                    np.testing.assert_allclose(r[n]["single"][p]["cost"], self.by_hand(s), atol=1e-9)
                    self.assertEqual(max(r[n]["single"][p]["not_used_simulated"] + r[n]["single"][p]["fine_cells_not_used"]), 0)
        np.testing.assert_allclose(r["nuwro"]["hydrogen_change"], self.by_hand(0.32))
        self.assertEqual((set(r["nuwro"]["can_be_the_missing_hydrogen"]), set(r["gibuu"]["can_be_the_missing_hydrogen"])), ({True}, {False}))
        self.assertNotIn("hydrogen_change", r["genie_mec"])
        np.testing.assert_allclose(r["gibuu"]["charm_share"], np.arange(16.0))

    def test_the_finer_result_counts(self):
        rc, r = self.run_(genie_cv=self.gen("genie_cv", 0.3), genie_mec=self.gen("genie_mec", 0.3, finer=("W", 0.35)), nuwro=self.gen("nuwro", 0.3), gone=["gibuu"])
        self.assertEqual(rc, 0, r)
        m = r["generators"]["genie_mec"]
        self.assertEqual((m["outcome"], set(m["from"])), ("fails", {"W"}))
        np.testing.assert_allclose(m["cost"], self.by_hand(0.35))
        self.assertEqual(r["generators"]["gibuu"]["outcome"], "not counted: its events are gone")

    def test_refusals(self):
        g = {n: self.gen(n, 0.3) for n in A.GENERATORS}
        self.assertEqual(self.run_(**{k: g[k] for k in list(g)[:3]})[0], 2)                              # one generator isn't named
        self.assertEqual(self.run_(**{**g, "nuwro": g["gibuu"]})[0], 2)
        self.assertEqual(self.run_(**{**g, "nuwro": [g["nuwro"][0], "0" * 64]})[0], 2)
        bad = self.write("sim", {"schema": "hidden-property-simulation/1", "controls": {"pass": False}}, self.sim)
        self.assertEqual(self.run_(sim=bad, **g)[0], 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
