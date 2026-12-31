"""Tests of hp_sim.py on made-up files in the real format. No real event file is opened.
Runs in a checkout, as nd-unfolding/hidden_property, beside missed_event/met_partb.py and the files that it pins."""
import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

import hp_cost as C
import hp_count as H
import hp_sim as S
import test_hp_count as T

DEFINITION = S.HERE.parent / "pv-ladder/readouts/h2_definition.json"
N, EXTRA = 6000, 2500


class MadeUp:
    """Events in a few fine cells, with their particles, in December's file and, in another order and among others, in the
    particle file. ``why``: events that can't be matched."""

    def __init__(self, seed=1):
        rng = np.random.default_rng(seed)
        self.rng = rng
        n = N + EXTRA
        kinds = [2212, 2112, 211, -211, 111, 22, 321]
        self.lists = [[T.particle(rng.choice(kinds, p=[.3, .3, .12, .08, .1, .08, .02]), rng.exponential(150), rng.uniform(0, 120), rng.uniform(0, 6.28))
                       for _ in range(rng.integers(0, 9) if rng.random() < 0.95 else rng.integers(12, 17))] for _ in range(n)]
        self.P, self.k = T.events(*self.lists)
        value = lambda mass: np.array([sum(q[1] - {2212: H.M_P, 211: mass}.get(abs(q[0]), 0) for q in one if abs(q[0]) in (22, 111, 211, 2212)) for one in self.lists]) / 1000  # noqa: E731
        self.e135, self.e139 = value(135.0), value(139.57)
        self.pt, self.pz = rng.uniform(0.33, 0.4, n), rng.uniform(3, 3.5, n)
        self.q3, self.W = rng.uniform(0.4, 0.8, n), rng.uniform(1.1, 1.8, n)
        self.w = rng.uniform(0.5, 1.5, n).astype(np.float32)
        self.det = rng.random(n) < 0.6
        self.pass_truth = rng.random(N) < 0.97
        self.q3[5] = self.q3[6]; self.pt[5] = self.pt[6]; self.pz[5] = self.pz[6]     # twice in both files
        self.pass_truth[5:7] = True
        self.order = rng.permutation(np.r_[np.arange(20, n), np.arange(12)])          # events 12 to 19 aren't in the particle file
        self.unmatched = {5, 6, *range(12, 20)}

    def files(self, folder: Path, particles=None, **change) -> tuple[Path, Path]:
        f32 = lambda x: np.asarray(x, np.float32)  # noqa: E731
        gen = f32(np.column_stack([self.pt, self.pz, self.e139, self.q3, self.W]))[:N]
        edges, shape = T.EDGES, tuple(len(e) - 1 for e in T.EDGES)
        bad = ~self.pass_truth
        gen[np.flatnonzero(bad)[:9]] = -9999
        denom = np.histogramdd(gen[self.pass_truth].astype(float), bins=edges, weights=self.w[:N][self.pass_truth].astype(float))[0]
        ev = {"MCgen": gen, "pass_truth": self.pass_truth, "pass_reco": self.det[:N], "w_truth": self.w[:N], "denom_nd": denom * (1 + 5e-4),
              "flux": np.arange(1.0, 15), **{f"edges_{i}": e for i, e in enumerate(edges)}, "measured": np.array([{}], object)}
        o = self.order
        pf = {"truth_scalars": f32(np.column_stack([self.pt, self.pz, self.e135, self.q3]))[o], "part_gen": (self.P if particles is None else particles)[o],
              "pass_truth": np.ones(len(o), bool), "num_part": np.asarray(12), "hasFullEventSchema": np.asarray(1), "fullPhaseSpace": np.asarray(1),
              "measured_pc": np.array([{}], object), "measured_scalars": np.array([{}], object)}   # opening a measured array would raise
        for k, v in change.items():
            (ev if k in ev and k != "pass_truth" else pf)[k] = v
        a, b = folder / "event.npz", folder / "particles.npz"
        np.savez_compressed(a, **ev)
        np.savez_compressed(b, **pf)
        return a, b


def one_class(name, particles):
    """A property's class, event by event, written again from the plan's words."""
    top = sorted((q for q in particles), key=lambda q: -np.float32(q[1]))[:12]
    ke = lambda q: q[1] - T.MASS[abs(q[0])]  # noqa: E731
    p = [q for q in top if q[0] == 2212 and ke(q) > 100]
    pi = [q for q in top if abs(q[0]) == 211]
    if name == "main":
        return 12 if any(abs(q[0]) == 321 for q in top) else 4 * min(len(pi), 2) + min(len(p), 3)
    if name == "protons":
        return min(len(p), 3)
    if name == "pions":
        return min(len(pi), 2)
    if name == "pion_energy":
        return 0 if not pi else 1 + (max(map(ke, pi)) >= 200)
    if name == "neutrons":
        return min(sum(q[0] == 2112 and ke(q) > 50 for q in top), 2)
    raise KeyError(name)


class Simulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cells, edges, *_ = S.B.study_grid(DEFINITION)
        cls.edges, cls.m = [np.asarray(e, float) for e in edges], MadeUp()
        m = cls.m
        size = np.bincount(np.maximum(H.fine(np.column_stack([m.pt, m.pz, m.e139, m.q3, m.W])[:N], cls.edges), 0), minlength=len(cells))
        cls.cells = np.full(len(cells), -1)                       # the 20 fullest fine cells make sixteen reporting cells
        cls.cells[np.argsort(-size)[:20]] = np.arange(20) % 16
        cls.event, cls.particles = cls.m.files(cls.root)
        cls.r = cls.run_(cls.event, cls.particles)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def run_(cls, event, particles, chunk=1000):
        return S.count(event, particles, cls.edges, cls.cells, N, len(cls.m.order), chunk)

    def folder(self):
        return Path(tempfile.mkdtemp(dir=self.root))

    def test_the_grid_is_decembers(self):
        for a, b in zip(self.edges, T.EDGES):
            np.testing.assert_array_equal(a, b)

    def test_controls_and_record(self):
        r, m = self.r["record"], self.m
        self.assertEqual((r["controls"]["match"]["failed"], r["controls"]["list"]["failed"], r["controls"]["pass"]), (0, 0, True))
        self.assertEqual(r["controls"]["full_list"]["failed"], self.lost_more())
        self.assertEqual(r["events"], int(m.pass_truth.sum()))
        self.assertEqual(r["events"] - r["matched"], sum(m.pass_truth[i] for i in m.unmatched))
        self.assertTrue(all(0.9 < x <= 1 for x in r["matched_weight_by_cell"] + r["matched_events_by_cell"]))
        json.dumps(r)

    def lost_more(self):
        """Full lists that lost more than charged pions' masses: by hand, from the complete lists."""
        n = 0
        for i in np.flatnonzero(self.m.pass_truth):
            if len(self.m.lists[i]) >= 12 and i not in self.m.unmatched:
                rest = sorted(self.m.lists[i], key=lambda q: -np.float32(q[1]))[12:]
                left = 4.57 * sum(abs(q[0]) == 211 for q in rest)
                n += abs(left / 4.57 - round(left / 4.57)) > 1e-6
        return n

    def test_every_table_event_by_event(self):
        m, t = self.m, self.r["tables"]
        gen = np.column_stack([m.pt, m.pz, m.e139, m.q3, m.W]).astype(np.float32).astype(float)[:N]
        for name, grid in [(p, "base") for p in ("main", "protons", "pions", "pion_energy", "neutrons")] + [("main", a) for a in H.AXES]:
            edges = H.halved(T.EDGES, None if grid == "base" else grid)[0]
            size = int(np.prod([len(e) - 1 for e in edges]))
            want = {s: np.zeros((size, H.PROPERTIES[name])) for s in ("det", "miss")}
            n, loose = {s: x.copy() for s, x in want.items()}, np.zeros((size, 2))
            for i in np.flatnonzero(m.pass_truth):
                at = [np.histogram([x], bins=e)[0].argmax() if e[0] <= x <= e[-1] else -1 for x, e in zip(gen[i], edges)]
                if min(at) < 0:
                    continue
                f = np.ravel_multi_index(at, [len(e) - 1 for e in edges])
                side = "det" if m.det[i] else "miss"
                if i in m.unmatched:
                    loose[f, int(side == "miss")] += m.w[i]
                else:
                    want[side][f, one_class(name, m.lists[i])] += m.w[i]
                    n[side][f, one_class(name, m.lists[i])] += 1
            for side in want:
                np.testing.assert_allclose(t[f"{name}/{grid}/{side}/w"], want[side], rtol=1e-12, atol=1e-12, err_msg=f"{name} {grid}")
                np.testing.assert_array_equal(t[f"{name}/{grid}/{side}/n"], n[side])
            np.testing.assert_allclose(t[f"{name}/{grid}/unmatched"], loose, rtol=1e-12)

    def test_the_parts_size_doesnt_matter(self):
        a = self.run_(self.event, self.particles, 7777)["tables"]
        for k, v in self.r["tables"].items():
            if k.startswith("proton_angle/"):
                continue                       # the beam's direction is measured from the first part
            np.testing.assert_allclose(a[k], v, rtol=1e-12, err_msg=k)

    def test_the_simulations_own_shares_cost_nothing(self):
        for g in S.GRIDS:
            t = {k.split("/", 2)[2]: v for k, v in self.r["tables"].items() if k.startswith(f"main/{g}/")}
            det, miss = ({x: t[f"{s}/{x}"] for x in ("n", "w", "w2")} for s in ("det", "miss"))
            r = C.costs(det, miss, {x: det[x] + miss[x] for x in det}, t["unmatched"], self.r["tables"][f"unit/{g}"], self.r["tables"][f"cell/{g}"])
            self.assertLess(np.abs(r["cost"]).max(), 1e-12)
            self.assertGreater(r["lost_unmatched"].max(), 0)

    def test_a_wrong_list_writes_no_tables(self):
        P = self.m.P.copy()
        P[self.m.P[:, 0, 4] == 2212, 0, 0] += 1
        r = self.run_(*self.m.files(self.folder(), particles=P))
        self.assertEqual((r["record"]["controls"]["pass"], r["tables"]), (False, {}))
        r = self.run_(*self.m.files(self.folder(), particles=np.roll(self.m.P, 1, axis=0)))
        self.assertFalse(r["record"]["controls"]["pass"])

    def test_refusals(self):
        s = np.zeros((14, 16, 7, 7, 6))
        for k, v in {"denom_nd": s, "num_part": np.asarray(20), "edges_2": T.EDGES[2] * 1.001, "pass_reco": np.full(N, 2), "w_truth": -np.ones(N, np.float32),
                     "part_gen": self.m.P[self.m.order].astype(float), "MCgen": np.zeros((N, 5)), "fullPhaseSpace": np.asarray(0)}.items():
            with self.assertRaises(C.Refused, msg=k):
                self.run_(*self.m.files(self.folder(), **{k: v}))

    def call(self, event, particles, out, sums=None):
        said = io.StringIO()
        keep = S.EVENT_SHA256, S.PARTICLE_SHA256, S.N_EVENTS, S.N_PARTICLE_ROWS, S.CHUNK
        S.EVENT_SHA256, S.PARTICLE_SHA256 = sums or [hashlib.sha256(p.read_bytes()).hexdigest() for p in (event, particles)]
        S.N_EVENTS, S.N_PARTICLE_ROWS = N, len(self.m.order)
        grid = S.B.study_grid
        S.B.study_grid = lambda d: (self.cells, *grid(d)[1:])
        try:
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                rc = S.main(["--event", str(event), "--particles", str(particles), "--definition", str(DEFINITION), "--out", str(out)])
        finally:
            S.B.study_grid = grid
            S.EVENT_SHA256, S.PARTICLE_SHA256, S.N_EVENTS, S.N_PARTICLE_ROWS, S.CHUNK = keep
        return rc, said.getvalue()

    def test_the_whole_program(self):
        d, sums = self.folder(), [hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.event, self.particles)]
        for p in (self.event, self.particles):
            os.utime(p, ns=(10**18, p.stat().st_mtime_ns))
        rc, said = self.call(self.event, self.particles, d / "t.npz", sums)
        self.assertEqual((rc, len(said.splitlines())), (0, 1), said)
        self.assertNotRegex(said.replace(str(d), ""), r"\d")                       # nothing of the result is printed
        self.assertEqual([p.stat().st_atime_ns for p in (self.event, self.particles)], [10**18] * 2)
        with np.load(d / "t.npz", allow_pickle=False) as z:
            rec = json.loads(str(z["record"]))
            np.testing.assert_allclose(z["main/W/det/w"].sum(), self.r["tables"]["main/W/det/w"].sum())
        self.assertEqual(set(rec["code_sha256"]) & {"hp_sim.py", "hp_count.py", "hp_cost.py"}, {"hp_sim.py", "hp_count.py", "hp_cost.py"})
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["t.npz"])
        self.assertEqual(self.call(self.event, self.particles, d / "t.npz")[0], 2)              # written once

    def test_the_whole_program_refuses_another_file(self):
        d = self.folder()
        rc, said = self.call(self.event, self.particles, d / "t.npz", sums=("0" * 64, "0" * 64))
        self.assertEqual((rc, list(d.iterdir())), (2, []))
        a, b = self.m.files(self.folder(), particles=np.roll(self.m.P, 1, axis=0))
        rc, said = self.call(a, b, d / "bad.npz")
        self.assertEqual(rc, 1)
        with np.load(d / "bad.npz") as z:
            self.assertEqual(z.files, ["record"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
