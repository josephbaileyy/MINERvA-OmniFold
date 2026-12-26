"""Tests of ibu_truths139.py on the made-up events of IBU-1's tests. No event file and no result is opened."""
import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ibu_truths139 as M  # noqa: E402

R, G, ne = M.R, M.G, M.ne
V2 = R.load_config(R.CONFIGS["v2"])
LIB = R.Lib(V2)
with mock.patch.object(R.ibu1, "Producers", lambda cfg: LIB.prod):               # IBU-1's test module pins the modules of its day
    from test_ibu1 import synthetic_bkg, synthetic_inputs  # noqa: E402


def made_up():
    """IBU-1's made-up events and background, with q3 spread up to 4 GeV so that all sixteen cells are filled."""
    d, b, rng = synthetic_inputs(n=30_000), synthetic_bkg(), np.random.default_rng(11)
    q3 = rng.uniform(0.1, 4, len(d["w_truth"]))
    d["MCgen"][:, 3], d["MCreco"][:, 3] = q3, q3 * (1 + 0.08 * rng.standard_normal(len(q3)))
    b["bkg_reco"][:, 3] = rng.uniform(0.1, 4, len(b["bkg_w"]))
    counts, _ = np.histogramdd(d["MCgen"].astype(float), bins=d["edges"], weights=d["w_truth"])
    return d | {"denom_nd": counts * (1 + 2 * rng.random(counts.shape))}, b


EVENTS, BACK = made_up()
EDGES = EVENTS["edges"]
H2 = [LIB.s1.H2_EDGES[k] for k in ("pt", "pz", "eavail", "q3", "W")]
CELLS = json.loads((M.REPO / V2["definition"]["path"]).read_text())
U = M.cell_matrix(V2)
FEW = [(M.TILT, 2170400), ("gibuu_cv", 2170401)]


def digest(x) -> str:
    return hashlib.sha256(np.asarray(x).tobytes()).hexdigest()


def bins(x, edges, closed=True):
    """The bin of each row by comparing with every edge; -1 outside. ``closed``: the last edge belongs to the last bin, as in numpy's histograms."""
    out = np.zeros(len(x), int)
    for k, e in enumerate(edges):
        v, e = x[:, k].astype(float), np.asarray(e, float)
        i = (v[:, None] >= e[None, :]).sum(1) - 1
        if closed:
            i[v == e[-1]] = len(e) - 2
        out = np.where((out < 0) | (i < 0) | (i > len(e) - 2), -1, out * (len(e) - 1) + i)
    return out


def tilt_by_hand(gen, w):
    """1 + 0.3 z in each (available energy, W) bin, event by event."""
    ok = np.all([(gen[:, k] >= e[0]) & (gen[:, k] <= e[-1]) for k, e in enumerate(EDGES)], axis=0)
    cell, q, r = bins(gen[:, [2, 4]], [EDGES[2], EDGES[4]]), gen[:, 3].astype(float), np.ones(len(gen))
    for c in np.unique(cell[ok]):
        m = ok & (cell == c)
        mean = np.sum(w[m] * q[m]) / np.sum(w[m])
        sd = np.sqrt(np.sum(w[m] * (q[m] - mean) ** 2) / np.sum(w[m]))
        z = np.clip((q[m] - mean) / (sd or 1.0), -2, 2)
        r[m] = 1 + 0.3 * (z - np.sum(w[m] * z) / np.sum(w[m]))
    return r


def by_hand(r, seed, iterations):
    """The textbook update on the 32 true cells, event by event: {number of iterations: sixteen cells}, the truth and the prior there."""
    d, b = EVENTS, BACK
    split = ne.s5c_pseudo.split_key_for(seed)
    data = ne.s5c_pseudo.half_mask(len(d["w_truth"]), split)
    bdata = ne.s5c_pseudo.half_mask(len(b["bkg_w"]), split ^ ne.s5n_pseudo.BKG_SPLIT_SALT)
    n = int(np.prod([len(e) - 1 for e in EDGES]))
    fine, coarse = bins(d["MCgen"], EDGES), bins(d["MCgen"], H2)
    reco, breco = np.where(d["pass_reco"], bins(d["MCreco"], EDGES, False), -1), bins(b["bkg_reco"], EDGES, False)
    coarse = np.where(fine < 0, -1, coarse)
    hist = lambda c, w, size=n: np.bincount(c[c >= 0], weights=w[c >= 0], minlength=size)  # noqa: E731
    y = hist(reco[data], 2 * (d["w_reco"] * r)[data]) + hist(breco[bdata], 2 * b["bkg_w"][bdata])
    mc = ~data
    known = hist(breco[~bdata], 2 * b["bkg_w"][~bdata]) + hist(np.where(coarse < 0, reco, -1)[mc], 2 * d["w_reco"][mc])
    prior = hist(coarse[mc], 2 * d["w_truth"][mc], 32)
    filled = np.flatnonzero(y + known + hist(reco[mc], d["w_reco"][mc]))
    p = np.zeros((len(filled), 32))
    m = np.flatnonzero(mc & (reco >= 0) & (coarse >= 0))
    np.add.at(p, (np.searchsorted(filled, reco[m]), coarse[m]), 2 * d["w_reco"][m])
    p /= np.where(prior > 0, prior, 1)
    t, eff, out = prior.copy(), p.sum(0), {}
    for k in range(1, max(iterations) + 1):
        fold = p @ t + known[filled]
        t = np.where(eff > 0, t * (p.T @ np.divide(y[filled], fold, out=np.zeros(len(filled)), where=fold > 0)) / np.where(eff > 0, eff, 1), t)
        if k in iterations:
            out[k] = t.copy()
    ufine = hist(fine[mc], 2 * d["w_truth"][mc])
    denom = np.asarray(d["denom_nd"]).ravel()
    widths = [np.diff(e) for e in EDGES]
    flux = np.broadcast_to(np.asarray(d["flux"]).reshape(-1, 1, 1, 1, 1), [len(w) for w in widths]).ravel()
    volume = np.einsum("i,j,k,l,m->ijklm", *widths).ravel()

    def cells(counts, completeness):
        x = np.divide(counts, completeness, out=np.zeros(n), where=completeness > 0) / (flux * volume * float(d["data_pot"]) * float(d["n_nucleons"])) * 1e4      # m2 to cm2
        return U @ x
    first = np.full(n, -1)
    first[fine[mc & (fine >= 0)]] = coarse[mc & (fine >= 0)]
    share = np.where(first >= 0, ufine / np.where(first >= 0, prior[first], 1), 0)
    comp = lambda x: np.divide(x, denom, out=np.zeros(n), where=denom > 0)  # noqa: E731
    half_b = hist(fine[data], 2 * d["w_truth"][data])
    true = cells(hist(fine[data], 2 * (d["w_truth"] * r)[data]), comp(half_b))
    before = cells(half_b, comp(half_b))
    return {k: cells(np.where(first >= 0, v[first], 0) * share, comp(ufine)) for k, v in out.items()}, true, before


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.npz, self.bkg = self.d / "events.npz", self.d / "bkg.npz"
        np.savez(self.npz, nedges=5, **{k: EVENTS[k] for k in (*M.ARRAYS, "measured", "measured_weights")}, **{f"edges_{i}": e for i, e in enumerate(EDGES)})
        np.savez(self.bkg, **BACK, meta="made up")
        sha = M.file_sha(self.npz)
        for name, value in (("EVENTS", {"v2": sha, "135": sha}), ("BKG", M.file_sha(self.bkg)), ("BKG_ARRAYS", {k: digest(BACK[k]) for k in M.BKG_ARRAYS})):
            self.enterContext(mock.patch.object(M, name, value))

    def said(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = M.main([str(a) for a in args])
        return rc, out.getvalue()


class Unfold(Case):
    def test_the_experiments_are_the_declared_ones(self):
        self.assertEqual(M.EXPERIMENTS, [("mnvtune_v1", 2170000), ("genie_cv", 2170100), ("genie_mec", 2170200), ("nuwro_cv", 2170300), ("gibuu_cv", 2170400), ("tilt", 2170400),
                                         ("gibuu_cv", 2170401), ("gibuu_cv", 2170402), ("gibuu_cv", 2170403), ("gibuu_cv", 2170404)])
        self.assertEqual((M.KS, M.PRIMARY, M.LONG, M.FLAGGED, M.TILTED), ((1, 2, 3, 4, 5, 10, 20, 50, 200), 5, 200, ("gibuu_cv", "tilt"), ("q3_given_eavail_w", 0.3)))

    def test_against_the_textbook_event_by_event(self):
        got = M.unfold(self.npz, self.bkg, FEW)
        gibuu = M.weights(EVENTS, M.hypothesis("gibuu_cv"), False)
        self.assertGreater(np.ptp(gibuu), 0.1)
        for (name, seed), r in zip(FEW, (tilt_by_hand(EVENTS["MCgen"], EVENTS["w_truth"]), gibuu)):
            unfolded, true, before = by_hand(r, seed, (1, 5, 50))
            key = f"{name}_s{seed}__"
            np.testing.assert_allclose(got[key + "X_true"], true, rtol=1e-10)
            np.testing.assert_allclose(got[key + "P"], before, rtol=1e-10)
            np.testing.assert_allclose(U @ got[key + "xtrue_flat"], true, rtol=1e-10)
            for k, x in unfolded.items():
                np.testing.assert_allclose(got[key + "F_fold"][M.KS.index(k)], x, rtol=1e-8)
            data = ne.s5c_pseudo.half_mask(len(r), split := ne.s5c_pseudo.split_key_for(seed))
            back = ne.s5c_pseudo.half_mask(len(BACK["bkg_w"]), split ^ ne.s5n_pseudo.BKG_SPLIT_SALT)
            seen = data & EVENTS["pass_reco"]
            sums = dict(zip(M.SUMS, got[key + "sums"]))
            self.assertAlmostEqual(sums["pseudo_signal_events"], 2 * np.sum((EVENTS["w_reco"] * r)[seen]), places=6)
            self.assertAlmostEqual(sums["pseudo_background_events"], 2 * np.sum(BACK["bkg_w"][back]), places=6)
            self.assertEqual((sums["n_half_b"], sums["n_bkg_source_c"]), (data.sum(), back.sum()))
            self.assertGreater(np.abs(got[key + "F_fold"][4] / got[key + "F_fold"][0] - 1).max(), 1e-4)
            self.assertFalse(np.allclose(got[key + "F_fold"], got[key + "F_sub"], rtol=1e-6, atol=0))

    def test_every_hypothesis_is_read_at_its_sum(self):
        for g in G.GENERATORS:
            self.assertIn("rho_npz" if g != M.PRIOR else "rho", M.hypothesis(g))
        np.testing.assert_array_equal(M.weights(EVENTS, M.hypothesis(M.PRIOR), False), 1.0)
        fine = bins(EVENTS["MCgen"], EDGES)
        for g in G.GENERATORS:
            if g != M.PRIOR:                                                     # each event gets the ratio of its fine bin, straight from the array file
                with np.load(M.RATIOS / f"rho-F-{g}-139.npz") as z:
                    want = np.where(fine >= 0, np.asarray(z["rho"], float).ravel()[fine], 1.0)
                np.testing.assert_allclose(M.weights(EVENTS, M.hypothesis(g), False), want, rtol=1e-14, atol=0)
        np.testing.assert_array_equal(M.weights(EVENTS, json.loads(M.PRIOR135[0].read_text()), False), 1.0)
        with mock.patch.dict(G.GENERATORS, {"nuwro_cv": (2170300, "0" * 64)}), self.assertRaisesRegex(M.Stop, "sha256"):
            M.hypothesis("nuwro_cv")

    def test_the_real_data_stay_closed(self):
        read = []

        class Watched(np.lib.npyio.NpzFile):
            def __getitem__(self, k):
                read.append(k)
                return super().__getitem__(k)
        with mock.patch.object(np.lib.npyio, "NpzFile", Watched):
            M.sample(self.npz, M.EVENTS["v2"])
            M.background(self.bkg)
        self.assertEqual(sorted(read), sorted([*M.ARRAYS, "nedges", *(f"edges_{i}" for i in range(5)), "bkg_reco", "bkg_w"]))

    def test_other_files_are_refused(self):
        with self.assertRaisesRegex(M.Stop, "sha256"):
            M.sample(self.npz, "0" * 64)
        for k in ("bkg_reco", "bkg_w"):
            with mock.patch.dict(M.BKG_ARRAYS, {k: "0" * 64}), self.assertRaisesRegex(M.Stop, k):
                M.background(self.bkg)
        with mock.patch.object(M, "BKG", "0" * 64), self.assertRaisesRegex(M.Stop, "sha256"):
            M.background(self.bkg)

    def test_a_cell_that_is_not_finite_or_not_positive_stops(self):
        bench = M.Bench(V2, M.sample(self.npz, M.EVENTS["v2"]), M.background(self.bkg))
        real = R.unfold_experiment
        with mock.patch.object(R, "unfold_experiment", lambda *a: ({k: v * np.nan for k, v in real(*a)[0].items()}, {})), self.assertRaisesRegex(M.Stop, "finite"):
            bench.experiment(np.ones(len(EVENTS["w_truth"])), 2170000)
        with self.assertRaisesRegex(M.Stop, "positive"):
            bench.experiment(np.zeros(len(EVENTS["w_truth"])), 2170000)

    def test_the_command_writes_once_and_prints_no_result(self):
        out = self.d / "mine.npz"
        with mock.patch.object(M, "EXPERIMENTS", FEW):
            rc, said = self.said("unfold", "--npz", self.npz, "--bkg", self.bkg, "--out", out)
            self.assertEqual((rc, said), (0, "unfold: PASS, 2 experiments\n"))
            arrays, meta = M.load_mine(out, M.file_sha(out))
            self.assertEqual(len(arrays), 12)
            before = out.read_bytes()
            rc, said = self.said("unfold", "--npz", self.npz, "--bkg", self.bkg, "--out", out)
        self.assertEqual((rc, out.read_bytes(), "exists" in said), (3, before, True))
        self.assertFalse(list(self.d.glob("*.partial")))
        with self.assertRaisesRegex(M.Stop, "not made by this program"):             # another list of experiments
            M.load_mine(out)
        with mock.patch.object(M, "EXPERIMENTS", FEW), mock.patch.dict(M.CODE, {"nd-unfolding/s5p_nullexp.py": "0" * 64}):
            rc, said = self.said("unfold", "--npz", self.npz, "--bkg", self.bkg, "--out", self.d / "other.npz")
        self.assertEqual((rc, (self.d / "other.npz").exists()), (3, False))

    def test_a_file_from_other_code_is_refused(self):
        out = self.d / "mine.npz"
        for change in ({"what": "check135"}, {"code_sha256": {}}, {"experiments": []}):
            meta = {"what": "unfold", "code_sha256": M.code(), "experiments": [list(e) for e in M.EXPERIMENTS]}
            M.write_npz(out, {}, meta)
            M.load_mine(out)
            out.unlink()
            M.write_npz(out, {}, meta | change)
            with self.assertRaisesRegex(M.Stop, "not made by this program"):
                M.load_mine(out)
            out.unlink()

    def test_an_interrupted_write_leaves_no_result(self):
        with mock.patch.object(M.os, "link", side_effect=OSError("no")), self.assertRaises(OSError):
            M.write_npz(self.d / "x.npz", {"a": np.ones(2)}, {})
        self.assertFalse((self.d / "x.npz").exists())
        with self.assertRaises(FileExistsError):                                 # the partial file is looked at first
            M.write_npz(self.d / "x.npz", {"a": np.ones(2)}, {})


class Against135(Case):
    def readout(self):
        rows = {}
        prior = None
        for name, r in (("nominal", np.ones(len(EVENTS["w_truth"]))), ("q3", tilt_by_hand(EVENTS["MCgen"], EVENTS["w_truth"]))):
            unfolded, true, before = by_hand(r, M.SEED135, M.KS)
            prior = before
            for k, x in unfolded.items():
                d, b = (true - prior) / prior, (x - true) / prior
                s = np.abs(d) >= 0.01
                rows[f"K{k}/{name}/s991000"] = {"rho": None if s.sum() < 2 else float(-(b[s] @ d[s]) / (d[s] @ d[s])), "n_S": int(s.sum()), "rms_b": float(np.sqrt(np.mean(b ** 2)))}
        return rows

    def check(self, rows):
        path = self.d / "readout.json"
        path.write_text(json.dumps({"ibu": rows}))
        out = self.d / f"check{len(list(self.d.iterdir()))}.json"
        with mock.patch.object(M, "READOUT135", (path, M.file_sha(path))):
            rc, said = self.said("check135", "--npz", self.npz, "--bkg", self.bkg, "--out", out)
        return rc, said, json.loads(out.read_text()) if out.exists() else None

    def test_it_passes_only_where_every_number_agrees(self):
        rows = self.readout()
        self.assertIsNotNone(rows["K5/q3/s991000"]["rho"])
        rc, said, rec = self.check(rows)
        self.assertEqual((rc, rec["pass"], len(rec["apart"])), (0, True, 18), said)
        for key, field, value in (("K200/q3/s991000", "rho", 1 + 3e-9), ("K1/nominal/s991000", "rms_b", 1 + 3e-9)):
            other = json.loads(json.dumps(rows))
            other[key][field] *= value
            self.assertEqual(self.check(other)[0], 3, key)
        for change in ({"rho": None}, {"n_S": 3}):
            rc, said, rec = self.check(rows | {"K5/q3/s991000": rows["K5/q3/s991000"] | change})
            self.assertEqual((rc, rec), (3, None))
            self.assertIn("isn't defined in the same way", said)


def covariance_files(folder, scale=0.04):
    rng = np.random.default_rng(5)
    f = np.linspace(1, 3, 16) * 1e-39
    S = rng.normal(0, 0.02, (3, 16))
    ce, resp, cpl, delta = (np.diag(rng.uniform(0.5, 1.5, 16)) * scale ** 2 * x for x in (1, 0.2, 0.1, 0.5))
    total, ff = ce + resp + cpl + S.T @ S, np.outer(f, f)
    np.savez(folder / "without.npz", f=f, **{G.TOTAL: total * ff, "C_resp": resp * ff, "C_PL5D": cpl * ff})
    np.savez(folder / "with.npz", f=f, C_e=ce * ff, DeltaC_e=delta * ff, **{G.TOTAL + "_plus_DeltaC_e": (total + delta) * ff})
    (folder / "shifts.json").write_text(json.dumps({"S": S.tolist(), "vertices": G.VERTICES}))
    return total, delta, S


class Read(Case):
    """Planted results: OmniFold keeps a share of the way from the prior to the truth, IBU another."""

    def setUp(self):
        super().setUp()
        self.half = self.d / "half"
        self.total, self.delta, self.S = covariance_files(self.d)
        self.sums = {k: M.file_sha(self.d / n) for k, n in (("without", "without.npz"), ("with", "with.npz"), ("shifts", "shifts.json"))}
        self.enterContext(mock.patch.object(G, "permission", lambda which: (f"line for {which}", self.sums, "")))
        rng = np.random.default_rng(3)
        base = rng.uniform(1, 2, U.shape[1]) * 1e-40
        self.arrays, self.theirs = {}, {}
        self.steps = {n: 1 + 0.15 * rng.choice([-1, 1], 16) * rng.uniform(0.5, 1, 16) for n in M.FIRST if n != M.PRIOR} | {M.PRIOR: np.ones(16)}
        self.base = base
        self.plant({"gibuu_cv": 0.3, "tilt": 0.4}, {"gibuu_cv": -0.5, "tilt": -0.2})

    def plant(self, omni, ibu, by_split=lambda s: 0.0, subtracted=0.0):
        listed = {}
        cell = np.where(U.any(axis=0), U.argmax(axis=0), -1)                     # the cell of each fine bin
        for name, seed in M.EXPERIMENTS:
            step = np.where(cell >= 0, self.steps[name][cell], 1.0)
            x, p = self.base * step, self.base
            fine = lambda kept: p + (1 - kept) * (x - p)  # noqa: E731  ``kept`` is the missing fraction
            key = f"{name}_s{seed}__"
            shares = [ibu.get(name, 0.0) + (0.4 if k == 1 else -0.1 if k == 200 else 0.0) for k in M.KS]
            self.arrays |= {key + "F_fold": np.array([U @ fine(s) for s in shares]), key + "F_sub": np.array([U @ fine(subtracted) for _ in M.KS]),
                            key + "xtrue_flat": x, key + "X_true": U @ x, key + "P": U @ p, key + "sums": np.arange(8) * 0.1 + seed}
            got = fine(omni.get(name, 0.0) + by_split(seed))
            self.theirs[name, seed] = U @ got
            meta = {"pseudo_seed": seed, "iters": 5, "input_npz_sha256": M.EVENTS["v2"], "experiment": dict(zip(M.SUMS, (np.arange(8) * 0.1 + seed).tolist())), "hypothesis": {"sha256": G.GENERATORS.get(name, (0, M.PRIOR135[1]))[1]}}
            if name == M.TILT:
                path = self.d / "tilt.npz"
                meta |= {"iters": 50, "tier3": {"arm": "B0"}, "alternative": {"truth": "q3_given_eavail_w", "amplitude": 0.3}}
                np.savez(path, meta=json.dumps(meta), xsec_flat=got * 7, xs_k5=got, xtrue_flat=x)
            else:
                rel = f"run/pairs/{name}-half/pair_{name}_half_s{seed}.npz"
                path = self.half / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                np.savez(path, meta=json.dumps(meta), xsec_flat=got, xtrue_flat=x)
                listed[rel] = M.file_sha(path)
        (self.d / "half.sha256").write_text("".join(f"{v}  {k}\n" for k, v in listed.items()))
        self.enterContext(mock.patch.object(M, "HALF_LIST", (self.d / "half.sha256", M.file_sha(self.d / "half.sha256"))))
        self.mine = self.d / "mine.npz"
        self.mine.unlink(missing_ok=True)
        M.write_npz(self.mine, self.arrays, {"what": "unfold", "code_sha256": M.code(), "experiments": M.EXPERIMENTS})

    def run_read(self, *more, tilt=True, line=None, out="out.json"):
        bound = self.d / "BOUND.md"
        bound.write_text("text\n" + (line or f"IBU-TRUTHS139 READ 2026-12-28 mine {M.file_sha(self.mine)} tilt {M.file_sha(self.d / 'tilt.npz') if tilt else 'none'}") + "\n")
        args = ["read", "--mine", self.mine, "--half-dir", self.half, "--without", self.d / "without.npz", "--with", self.d / "with.npz", "--shifts", self.d / "shifts.json",
                "--bound", bound, "--out", self.d / out, *(["--tilt", self.d / "tilt.npz"] if tilt else []), *more]
        rc, said = self.said(*args)
        return rc, said, json.loads((self.d / out).read_text()) if (self.d / out).exists() else None

    def test_the_planted_results_are_read(self):
        rc, said, rec = self.run_read()
        self.assertEqual(rc, 0, said)
        self.assertNotRegex(said.replace(str(self.d), ""), r"\d")
        t = rec["truths"]
        for name, o, b in (("gibuu_cv", 0.3, -0.5), ("tilt", 0.4, -0.2)):
            rows = rec["table"][f"{name}_s2170400"]
            self.assertAlmostEqual(rows["OmniFold"]["rho"], o, places=9)
            self.assertAlmostEqual(rows["IBU, 5"]["rho"], b, places=9)
            self.assertAlmostEqual(rows["IBU, 1"]["rho"], b + 0.4, places=9)
            self.assertAlmostEqual(rows["IBU, 200"]["rho"], b - 0.1, places=9)
            self.assertAlmostEqual(rows["IBU, 5, background subtracted"]["rho"], 0, places=9)
            self.assertEqual((t[name]["OmniFold"]["moves"], t[name]["IBU"]["moves"]), ("too little", "too far"))
            self.assertEqual((t[name]["IBU against OmniFold"], t[name]["IBU with more iterations"]), ("IBU retains less", "falls"))
        self.assertEqual((t["mnvtune_v1"]["IBU"]["moves"], t["genie_cv"]["IBU"]["moves"]), ("undefined", "within 0.05"))
        self.assertNotIn("IBU against OmniFold", t["genie_cv"])
        self.assertAlmostEqual(rec["spread_of_the_difference"], 0, places=9)
        self.assertEqual(rec["limit_of_the_difference"], 0.05)
        self.assertEqual((len(rec["table"]), set(rec["same_simulated_data"].values()), len(rec["same_simulated_data"])), (10, {"equal bit by bit"}, 20))

    def test_the_grades_by_hand(self):
        self.plant({"gibuu_cv": 0.3, "tilt": 0.4, "nuwro_cv": 3.0}, {"gibuu_cv": -0.5, "tilt": -0.2, "genie_mec": -3.0})
        _, _, rec = self.run_read()
        rel = {"tilt": None, "gibuu_cv": 2, "nuwro_cv": 1, "genie_mec": 0, "genie_cv": None, "mnvtune_v1": None}
        both = set()
        for name, left in rel.items():
            for method, moves in (("OmniFold", "OmniFold"), ("IBU, 5", "IBU")):
                row = rec["table"][f"{name}_s{M.FIRST[name]}"][method]
                b = np.array(row["bias"])
                flags = []
                for extra, g in zip((0, 1), row["grades"][:2]):
                    c = self.total + extra * self.delta - (0 if left is None else np.outer(self.S[left], self.S[left]))
                    z, chi2 = b / np.sqrt(np.diag(c)), b @ np.linalg.inv(c) @ b
                    np.testing.assert_allclose(g["z"], z, rtol=1e-9)
                    self.assertAlmostEqual(g["chi2"], chi2, delta=1e-8 * max(chi2, 1))
                    half = chi2 / 2
                    p = np.exp(-half) * sum(half ** i / np.prod(np.arange(1, i + 1), dtype=float) for i in range(8))
                    flags.append(bool(np.any(np.abs(z) > 2) or p < 0.01))
                said = rec["truths"][name][moves]
                self.assertEqual([said["flagged"], said["flagged_with_the_added_term"]], flags, (name, method))
                both |= {(moves, *flags)}
        self.assertEqual({x[1] for x in both}, {True, False})
        names = list(rel)
        flag = lambda n, m: rec["truths"][n][m]["flagged"]  # noqa: E731
        self.assertEqual(sorted(rec["flagged_with_IBU_only"]), sorted(n for n in names if flag(n, "IBU") and not flag(n, "OmniFold")))
        self.assertEqual(sorted(rec["flagged_with_OmniFold_only"]), sorted(n for n in names if flag(n, "OmniFold") and not flag(n, "IBU")))

    def test_which_method_alone_is_flagged(self):
        self.plant({"nuwro_cv": 3.0, "tilt": 3.0}, {"genie_mec": -3.0, "tilt": -3.0})
        _, _, rec = self.run_read()
        self.assertTrue(rec["truths"]["tilt"]["IBU"]["flagged"] and rec["truths"]["tilt"]["OmniFold"]["flagged"])
        self.assertEqual((rec["flagged_with_IBU_only"], rec["flagged_with_OmniFold_only"]), (["genie_mec"], ["nuwro_cv"]))
        self.assertEqual(rec["clears_at_these_truths"], {"OmniFold": False, "IBU": False})
        self.plant({"gibuu_cv": 3.0}, {"genie_mec": -3.0})
        self.assertEqual(self.run_read(out="second.json")[2]["clears_at_these_truths"], {"OmniFold": False, "IBU": True})

    def test_the_test_is_the_matrix_without_the_added_term(self):
        size = next(x for x in np.arange(0.05, 5, 0.05) if self.flags(x) == (True, False))
        self.plant({"genie_cv": size}, {"genie_cv": -size})
        _, _, rec = self.run_read()
        for m in ("OmniFold", "IBU"):
            self.assertEqual((rec["truths"]["genie_cv"][m]["flagged"], rec["truths"]["genie_cv"][m]["flagged_with_the_added_term"]), (True, False))

    def flags(self, size):
        """By hand, for OmniFold and IBU alike: is this missing fraction flagged without and with the added term?"""
        a = {k: self.arrays[f"genie_cv_s2170100__{k}"] for k in ("X_true", "P")}
        out = []
        for c in (self.total, self.total + self.delta):
            every = []
            for sign in (1, -1):
                b = sign * size * (a["P"] - a["X_true"]) / a["X_true"]
                half = b @ np.linalg.inv(c) @ b / 2
                every.append(np.any(np.abs(b) / np.sqrt(np.diag(c)) > 2) or np.exp(-half) * sum(half ** i / float(np.prod(np.arange(1, i + 1), dtype=float)) for i in range(8)) < 0.01)
            out.append(bool(all(every)))
        return tuple(out)

    def test_the_limit_comes_from_the_five_splits(self):
        shift = {2170400: 0.0, 2170401: 0.02, 2170402: -0.02, 2170403: 0.03, 2170404: -0.01}
        self.plant({"gibuu_cv": 0.1, "tilt": 0.1}, {"gibuu_cv": -0.1, "tilt": -0.1}, by_split=lambda s: shift.get(s, 0.0))
        _, _, rec = self.run_read()
        sd = float(np.std(list(shift.values()), ddof=1))
        self.assertAlmostEqual(rec["spread_of_the_difference"], sd, places=9)
        self.assertAlmostEqual(rec["limit_of_the_difference"], 9.02936702750999 * sd, places=8)
        self.assertGreater(9.02936702750999 * sd, 0.18)
        self.assertEqual(rec["truths"]["gibuu_cv"]["IBU against OmniFold"], "IBU retains less")      # 0.2 is above it
        self.plant({"gibuu_cv": 0.05, "tilt": 0.06}, {"gibuu_cv": -0.1, "tilt": 0.0}, by_split=lambda s: shift.get(s, 0.0))
        _, _, rec = self.run_read(out="second.json")
        self.assertEqual(rec["truths"]["gibuu_cv"]["IBU against OmniFold"], "same")
        self.assertEqual((rec["truths"]["tilt"]["IBU"]["moves"], rec["truths"]["tilt"]["OmniFold"]["moves"]), ("within 0.05", "too little"))

    def test_the_words_at_their_limits(self):
        self.assertEqual([M.word(x) for x in (0.05, 0.0499, 0.0, -0.0499, -0.05, None)], ["too little", "within 0.05", "within 0.05", "within 0.05", "too far", "undefined"])

    def test_without_the_tilts_file_the_tilt_is_left_out(self):
        rc, _, rec = self.run_read(tilt=False)
        self.assertEqual((rc, M.TILT in rec["truths"], "tilt_s2170400" in rec["table"], rec["tilt"], len(rec["table"])), (0, False, False, None, 9))
        self.assertEqual(rec["clears_at_these_truths"], {"OmniFold": None, "IBU": None})

    def test_the_line_is_needed_and_exact(self):
        mine, tilt = M.file_sha(self.mine), M.file_sha(self.d / "tilt.npz")
        good = f"IBU-TRUTHS139 READ 2026-12-28 mine {mine} tilt {tilt}"
        for line in ("nothing", good + "\n" + good, good + " ", good.replace(mine, "0" * 64), good.replace(tilt, "0" * 64), good.replace(tilt, "none"), " " + good):
            rc, said, rec = self.run_read(line=line)
            self.assertEqual((rc, rec), (3, None), line)
        rc, _, rec = self.run_read(tilt=False, line=good)
        self.assertEqual((rc, rec), (3, None))

    def test_another_covariance_is_refused(self):
        for k in ("without", "with", "shifts"):
            with mock.patch.dict(self.sums, {k: "0" * 64}):
                rc, said, rec = self.run_read()
            self.assertEqual((rc, rec), (3, None))
            self.assertIn(k, said)

    def test_truths_says_equal_or_not_and_nothing_else(self):
        tilt = ("--tilt", self.d / "tilt.npz", "--tilt-sha256", M.file_sha(self.d / "tilt.npz"))
        ask = lambda *more: self.said("truths", "--mine", self.mine, "--half-dir", self.half, *more)  # noqa: E731
        rc, said = ask(*tilt)
        self.assertEqual((rc, said.count(": equal bit by bit")), (0, 20))
        rc, said = ask()
        self.assertEqual((rc, said.count(": equal bit by bit"), "tilt" in said), (0, 18, False))
        self.assertEqual([ask(*x)[0] for x in (tilt[:2], tilt[2:])], [3, 3])
        for what, i, factor, expected in (("xtrue_flat", 5, 1 + 4e-16, "equal to 1e-12"), ("xtrue_flat", 5, 1 + 3e-12, "not equal"), ("xtrue_flat", 5, 1 - 3e-12, "not equal"),
                                          ("sums", 4, 1 + 4e-16, "equal to 1e-12"), ("sums", 4, 1 + 3e-12, "not equal"), ("sums", 5, 1 - 3e-12, "not equal")):
            x = self.arrays[f"genie_cv_s2170100__{what}"].copy()
            x[i] *= factor
            self.mine.unlink()
            M.write_npz(self.mine, self.arrays | {f"genie_cv_s2170100__{what}": x}, {"what": "unfold", "code_sha256": M.code(), "experiments": M.EXPERIMENTS})
            rc, said = ask(*tilt)
            name = f"genie_cv_s2170100, {'truth' if what == 'xtrue_flat' else 'data'}"
            self.assertEqual((rc, f"{name}: {expected}" in said, said.count(": equal bit by bit")), (3 if expected == "not equal" else 0, True, 19), (what, factor))
            self.assertNotRegex(re.sub(r"_s\d{7}|_v1|1e-12", "", said), r"\d")
            rc, said, rec = self.run_read(out=f"{what}{i}{factor}.json")
            self.assertEqual((rc, rec is None, name in said), (3, True, True) if expected == "not equal" else (0, False, False))
        self.assertEqual(M.agree(np.ones(2), np.ones(2, np.float32)), "not equal")
        self.assertEqual(M.agree(np.ones((1, 2)), np.ones(2)), "not equal")
        self.assertEqual(M.agree(np.array([0.0, 1]), np.array([1e-30, 1])), "not equal")
        self.assertEqual(M.agree(np.array([np.nan, 1]), np.array([1.0, 1])), "not equal")

    def test_only_omnifolds_file_for_that_experiment_is_taken(self):
        def changed(path, change):
            with np.load(path) as z:
                arrays = {k: z[k] for k in z.files}
            arrays["meta"] = json.dumps(json.loads(str(arrays["meta"])) | change)
            np.savez(path, **arrays)
        for change in ({"tier3": {"arm": "MO"}}, {"pseudo_seed": 2170401}, {"alternative": {"truth": "q3_given_eavail_w", "amplitude": 0.2}},
                       {"alternative": {"truth": "eavail_tilt", "amplitude": 0.3}}, {"hypothesis": {"sha256": "0"}}, {"input_npz_sha256": "0"}):
            self.plant({}, {})
            changed(self.d / "tilt.npz", change)
            with self.assertRaisesRegex(M.Stop, "isn't OmniFold's file"):
                M.omnifold(M.TILT, 2170400, self.half, (self.d / "tilt.npz", M.file_sha(self.d / "tilt.npz")))
        rel = "run/pairs/nuwro_cv-half/pair_nuwro_cv_half_s2170300.npz"
        for change in ({"iters": 4}, {"pseudo_seed": 2170301}, {"hypothesis": {"sha256": "0"}}, {"input_npz_sha256": "0"}):
            self.plant({}, {})
            changed(self.half / rel, change)
            with self.assertRaises(G.Refusal):                                   # another file than the listed one
                M.omnifold("nuwro_cv", 2170300, self.half, None)
            with mock.patch.object(M, "half_files", lambda: {rel: M.file_sha(self.half / rel)}), self.assertRaisesRegex(M.Stop, "isn't OmniFold's file"):
                M.omnifold("nuwro_cv", 2170300, self.half, None)

    def test_the_example_file_of_the_true_weights_run(self):
        path = Path("/home/agent/director-tools/hub/launch-kit-20261223/truew139-example/runs/B0/q3/t3p_B0_q3_s2170400.npz")
        if not path.exists():
            self.skipTest("launch-kit's example isn't on this machine")
        with np.load(path) as z:
            events, k5 = json.loads(str(z["meta"]))["input_npz_sha256"], z["xs_k5"]
        with mock.patch.dict(M.EVENTS, {"v2": events}):
            got, true, sums = M.omnifold(M.TILT, 2170400, self.half, (path, M.file_sha(path)))
        np.testing.assert_array_equal(got, k5)
        self.assertEqual((true.shape, sums.shape), ((65856,), (8,)))


if __name__ == "__main__":
    unittest.main()
