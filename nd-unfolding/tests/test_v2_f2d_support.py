"""Tests for v2_f2d_support.py, on a synthetic npz: the pins, the two controls, the support sums, the ledger, the
stream roots, and that a STOP writes nothing."""
from __future__ import annotations

import bisect
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
# First: ll5d and others put their own resolved directory at the front of sys.path when imported, so a module imported
# after them comes from that directory, not from _ND (which matters for a mutant copy).
import v2_f2d_support as vs  # noqa: E402,I001
import ll5d  # noqa: E402
import s1_assemble as sa  # noqa: E402
import v2_f2d_grade as g  # noqa: E402

DECL = (_ND.parent / "docs" / "orchestration" / "state" / "measurement-paper" / "5d-community-20261024"
        / "v2-fine2d-closure-20261207" / "DECLARATION.md")


def synthetic_rows(n: int = 60_000, seed: int = 61) -> dict:
    rng = np.random.default_rng(seed)

    def coords():
        cols = []
        for a in g.AXES:
            e = np.asarray(g.UNION[a], float)
            x = rng.uniform(e[0], e[-1] if e[-1] < 10 else e[-2] * 1.5, n)
            hit = rng.random(n) < 0.1
            x[hit] = rng.choice(e, hit.sum())
            cols.append(x)
        return np.stack(cols, axis=1).astype(np.float32)
    # weights large enough that some bins pass the 1000 rule and some do not
    # reco weights below truth weights, so that some bins pass on truth alone (and, with pass_truth above pass_reco,
    # the rule's two sums disagree in both directions somewhere: test_receipt_end_to_end asserts it)
    return {"MCreco": coords(), "MCgen": coords(), "w_reco": rng.random(n) * 330.0, "w_truth": rng.random(n) * 300.0,
            "pass_reco": rng.random(n) < 0.8, "pass_truth": rng.random(n) < 0.9}


def h2_by_hand(rows: dict) -> dict:
    """The 32-box H2 sums, row by row in plain Python: each row inside the fine grid's range (the last edge closed)
    goes to box (pT >= 0.7, pz >= 4.5, Eavail >= 0.8, q3 >= 2.0, W >= 1.8) in C order, if its pass flag is set.
    Independent of grid_index, coarse_map and s1.sums."""
    cuts = [g.s1.H2_EDGES[a][1] for a in g.AXES]
    out = {}
    for key, cw, wk, pk in (("expected_reco_signal", "MCreco", "w_reco", "pass_reco"),
                            ("truth_selected", "MCgen", "w_truth", "pass_truth")):
        s = [0.0] * 32
        for x, w, ok in zip(np.asarray(rows[cw], float).tolist(), np.asarray(rows[wk], float).tolist(),
                            np.asarray(rows[pk], bool).tolist()):
            if not ok:
                continue
            inside = all(g.FINE[a][0] <= v <= g.FINE[a][-1] for a, v in zip(g.AXES, x))
            if not inside:
                continue
            box = 0
            for v, c in zip(x, cuts):
                box = 2 * box + (1 if v >= c else 0)
            s[box] += w
        out[key] = s
    return out


def fine_bin_by_hand(x: list[float]) -> tuple[int, ...] | None:
    idx = []
    for a, v in zip(g.AXES, x):
        e = list(g.FINE[a])
        if not e[0] <= v <= e[-1]:
            return None
        idx.append(len(e) - 2 if v == e[-1] else bisect.bisect_right(e, v) - 1)
    return tuple(idx)


class Support(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.rows = synthetic_rows()
        self.npz = self.d / "of_inputs_5d.npz"
        np.savez(self.npz, **self.rows, extra=np.zeros(3))
        self.sha, self.size = vs.sha256_file(self.npz)
        self.ref = {"inputs": {"npz_sha256": self.sha}, "mc": {"H2": h2_by_hand(self.rows)}}
        self.stage1 = self.d / "stage1_inspect.json"
        self.stage1.write_text(json.dumps(self.ref))

    def tearDown(self):
        self.tmp.cleanup()

    def pins(self):
        return dict(stage1_json=self.stage1, npz_sha256=self.sha, npz_bytes=self.size,
                    stage1_sha256=vs.sha256_file(self.stage1)[0])

    def run_ok(self, **kw):
        out = self.d / "receipt.json"
        args = self.pins()
        args.update(kw)
        return vs.run(self.npz, out, **args), out

    def test_receipt_end_to_end(self):
        self.only_reco = self.only_truth = 0
        r, out = self.run_ok()
        self.assertTrue(out.is_file())
        self.assertEqual(json.loads(out.read_text()), json.loads(json.dumps(r)))
        bs = g.binnings(sa.fine_map(g.H2_DEFINITION))
        for name in g.BINNINGS:
            reco, truth = g.support_sums(self.rows, bs[name])
            kept = (reco >= 1000.0) & (truth >= 1000.0)              # independent of g.support
            self.assertEqual(r["K"][name], int(kept.sum()), name)
            self.assertEqual(r["binnings"][name]["tested"], [int(i) for i in np.flatnonzero(kept)])
            self.assertEqual(len(r["binnings"][name]["excluded"]) + r["K"][name], bs[name].n_bins)
            self.only_reco += int(np.sum((reco >= 1000.0) & (truth < 1000.0)))
            self.only_truth += int(np.sum((reco < 1000.0) & (truth >= 1000.0)))
        self.assertGreater(self.only_reco, 0)      # the fixture separates the two sums in both directions
        self.assertGreater(self.only_truth, 0)
        self.assertTrue(0 < sum(r["K"].values()) < sum(b.n_bins for b in bs.values()))
        self.assertLessEqual(r["controls"]["reproduction"]["worst_relative"], 1e-12)
        self.assertTrue(r["controls"]["maps"]["pass"])
        self.assertEqual(r["inputs"]["stage1_inspect_sha256"], vs.sha256_file(self.stage1)[0])
        self.assertEqual(r["inputs"]["npz_sha256"], self.sha)

    def test_the_stage1_json_is_pinned(self):
        """Same content, other bytes: the pin refuses it before it is parsed."""
        self.stage1.write_text(json.dumps(self.ref, indent=2))
        self.assert_stop_writes_nothing(stage1_sha256=hashlib.sha256(json.dumps(self.ref).encode()).hexdigest())

    def test_the_maps_are_checked_before_the_reproduction(self):
        calls = []
        real_map, real_rep = sa.fine_map, g.support_reproduction

        def bad_map(path):
            m = np.array(real_map(path))
            m[np.flatnonzero(m >= 0)[0]] = (m[np.flatnonzero(m >= 0)[0]] + 1) % 16
            return m

        def spy(*a, **k):
            calls.append("reproduction")
            return real_rep(*a, **k)
        with mock.patch.object(vs.sa, "fine_map", bad_map), mock.patch.object(vs.g, "support_reproduction", spy):
            self.assert_stop_writes_nothing()
        self.assertEqual(calls, [])

    def test_a_nan_box_is_a_stop(self):
        self.ref["mc"]["H2"]["truth_selected"][2] = float("nan")
        self.ref["mc"]["H2"]["truth_selected"][9] *= 0.25
        self.stage1.write_text(json.dumps(self.ref, allow_nan=True))
        self.assert_stop_writes_nothing()

    def test_exactly_1000_is_kept_on_both_sums(self):
        """Rows in two fine bins whose weights sum to exactly 1000 (kept) and to 1000 less one ulp-scale step
        (excluded), on the reco and the truth sum in turn; the expected bins are found by hand."""
        e = {a: g.FINE[a] for a in g.AXES}
        c1 = [0.5 * (e[a][1] + e[a][2]) for a in g.AXES]               # inside Omega (pT bin 1, below 0.7 ...)
        c1[g.AXES.index("pt")] = 0.5 * (e["pt"][-2] + e["pt"][-1])     # pT above 0.7: inside Omega whatever q3, W
        c2 = list(c1)
        c2[g.AXES.index("pz")] = 0.5 * (e["pz"][3] + e["pz"][4])
        bs = g.binnings(sa.fine_map(g.H2_DEFINITION))
        for short in ("reco", "truth"):
            with self.subTest(short=short):
                n = 16
                X = np.array([c1] * n + [c2] * n, np.float32)
                w_full = np.full(2 * n, 62.5)                            # 16 x 62.5 = 1000 exactly
                w_short = w_full.copy()
                w_short[n:] = 62.5 - 2.0 ** -40
                rows = {"MCreco": X, "MCgen": X.copy(), "pass_reco": np.ones(2 * n, bool),
                        "pass_truth": np.ones(2 * n, bool),
                        "w_reco": w_short if short == "reco" else w_full,
                        "w_truth": w_short if short == "truth" else w_full}
                sup = vs.binning_support(rows, bs)
                f1 = fine_bin_by_hand([float(v) for v in X[0]])
                f2 = fine_bin_by_hand([float(v) for v in X[n]])
                m224 = bs["M224"].index
                b1 = int(m224[np.ravel_multi_index(f1, g.shape_of(g.FINE))])
                b2 = int(m224[np.ravel_multi_index(f2, g.shape_of(g.FINE))])
                self.assertNotEqual(b1, b2)
                self.assertEqual(sup["M224"]["tested"], [b1])
                self.assertIn(b2, [x["bin"] for x in sup["M224"]["excluded"]])
                self.assertEqual(sup["M224"][short][b1], 1000.0)
                self.assertLess(sup["M224"][short][b2], 1000.0)

    def test_omega_and_shifted_edges_by_hand(self):
        """Rows exactly on Omega's cuts and on edges: the M224 sums equal a by-hand bin assignment, and a row just
        inside the excluded corner (pT < 0.7, q3 >= 2, W < 1.8) is in no M224 bin."""
        e = g.FINE
        base = {a: 0.5 * (e[a][0] + e[a][1]) for a in g.AXES}
        pts = []
        for pt in (0.7, np.nextafter(0.7, 0.0), e["pt"][-1], 0.33, 0.47):
            for q3 in (2.0, 1.5):
                for W in (1.8, 1.0):
                    pts.append({**base, "pt": pt, "q3": q3, "W": W})
        X = np.array([[p[a] for a in g.AXES] for p in pts], float)
        n = len(pts)
        w = np.arange(1, n + 1, dtype=float)
        rows = {"MCreco": X, "MCgen": X, "w_reco": w, "w_truth": w, "pass_reco": np.ones(n, bool),
                "pass_truth": np.ones(n, bool)}
        bs = g.binnings(sa.fine_map(g.H2_DEFINITION))
        reco, _ = g.support_sums(rows, bs["M224"])
        want = np.zeros(bs["M224"].n_bins)
        npz = len(e["pz"]) - 1
        for p, wi in zip(pts, w):
            corner = p["pt"] < 0.7 and p["q3"] >= 2.0 and p["W"] < 1.8
            f = fine_bin_by_hand([float(p[a]) for a in g.AXES])
            if f is None or corner:
                continue
            want[f[0] * npz + f[1]] += wi
        self.assertTrue(np.array_equal(reco, want))
        self.assertGreater(np.count_nonzero(want), 3)
        self.assertLess(float(want.sum()), float(w.sum()))            # the corner rows are left out

    def test_ledger_matches_family_list_and_bounds(self):
        r, _ = self.run_ok()
        fams = g.family_list(r["K"], {"50": 50, "N": 2000})
        self.assertEqual(len(r["ledger"]["families"]), len(fams))
        alpha = 0.01 / 17
        self.assertEqual(r["ledger"]["alpha_per_family"], alpha)
        prim50 = sum(1 for f in fams if f.primary and f.branch != "N")
        b = r["ledger"]["counts_and_bounds"]["primary, branch 50"]
        self.assertEqual(b["families"], prim50)
        self.assertEqual(b["union_bound"], min(1.0, prim50 * alpha))
        allN = len(fams)
        self.assertEqual(r["ledger"]["counts_and_bounds"]["both readings, with branch N"]["families"], allN)
        self.assertEqual(r["ledger"]["families"], [{"binning": f.binning, "kind": f.kind, "set": f.set,
                                                    "branch": f.branch, "primary": f.primary} for f in fams])
        for label, prim, with_n in (("primary, branch 50", True, False), ("primary, with branch N", True, True),
                                    ("both readings, branch 50", False, False),
                                    ("both readings, with branch N", False, True)):
            n = sum(1 for f in fams if (f.primary or not prim) and (with_n or f.branch != "N"))
            self.assertEqual(r["ledger"]["counts_and_bounds"][label], {"families": n,
                                                                       "union_bound": min(1.0, n * alpha)}, label)

    def test_ledger_counts_by_hand(self):
        """Per binning with K > 0: 11 calibration sets and 4 tune readings of closure cells, 4 x 2 branches of
        coverage cells, and the joints where n - K >= 30 (closure) or N - K - 2 >= 30 (coverage)."""
        K = {b: 0 for b in g.BINNINGS}
        K.update({"C16": 16, "M224": 200, "P-pT": 12})
        fams = vs.ledger(K)["families"]
        per = {b: [f for f in fams if f["binning"] == b] for b in K}
        self.assertEqual([len(per[b]) for b in K if K[b] == 0], [0] * (len(g.BINNINGS) - 3))

        def expect(k):
            cal_n = [40, 20, 20, 20, 20, 20, 16, 16, 16, 16, 16]
            cells = 11 + 4 + 8
            joints = (sum(n - k >= 30 for n in cal_n) + 4 * (300 - k >= 30)
                      + 4 * ((50 - k - 2 >= 30) + (2000 - k - 2 >= 30)))
            return cells + joints
        for b in ("C16", "M224", "P-pT"):
            self.assertEqual(len(per[b]), expect(K[b]), b)
        # primary at K = 16: 11 calibration cells, no calibration joint (40 - 16 < 30), and for the 2 tunes' minus2
        # reading 1 closure cells + 1 closure joint + 2 coverage cells + 2 coverage joints (50 - 18 >= 30) each
        self.assertEqual(sum(f["primary"] for f in per["C16"]), 11 + 0 + 2 * (1 + 1 + 2 + 2))

    def test_stream_roots_pinned_without_entropy(self):
        r, out = self.run_ok()
        self.assertEqual(len(r["stream_roots"]), len(ll5d.NULL_SEED) * len(g.BINNINGS) * 2)
        want = []
        for key in sorted(ll5d.NULL_SEED):
            for i in range(len(g.BINNINGS)):
                for j in (0, 1):
                    root = np.random.SeedSequence(entropy=[int(ll5d.NULL_SEED[key]), i, j])
                    want.append({"key": key, "binning_index": i, "branch_index": j,
                                 "entropy": "[ll5d.NULL_SEED[key], binning_index, branch_index]",
                                 "state_sha256": hashlib.sha256(
                                     root.generate_state(8, np.uint32).tobytes()).hexdigest()})
        self.assertEqual(r["stream_roots"], want)
        text = out.read_text()
        for v in ll5d.NULL_SEED.values():
            self.assertNotIn(str(v), text)
        self.assertEqual(vs.seed_tokens(text), [])

    def test_seed_pattern_is_the_census_pattern(self):
        import ast
        tree = ast.parse((Path(__file__).resolve().parent / "test_ll5d.py").read_text())
        census = [n.value.value for n in tree.body if isinstance(n, ast.Assign)
                  and any(getattr(t, "id", None) == "SEED_PATTERN" for t in n.targets)]
        self.assertEqual(census, [vs.SEED_PATTERN])
        tok = str(4_700_000 + 51_234)                 # built here: the census reads this file
        self.assertEqual(vs.seed_tokens(f'{{"rows": {tok}, "x": {tok}.5, "y": 1{tok}}}'), [tok])

    def test_a_seed_range_integer_refuses_the_receipt(self):
        real = vs.ledger

        def planted(K):
            out = real(K)
            out["planted"] = 4_700_000 + 61_234
            return out
        with mock.patch.object(vs, "ledger", planted):
            self.assert_stop_writes_nothing()

    def test_refuses_existing_out(self):
        out = self.d / "receipt.json"
        out.write_text("x")
        with self.assertRaises(g.Refusal):
            vs.run(self.npz, out, **self.pins())
        self.assertEqual(out.read_text(), "x")

    def assert_stop_writes_nothing(self, **kw):
        out = self.d / "receipt.json"
        args = self.pins()
        args.update(kw)
        with self.assertRaises(g.Refusal):
            vs.run(self.npz, out, **args)
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), sorted(["of_inputs_5d.npz", "stage1_inspect.json"]))

    def test_pins(self):
        # the reference names the same (wrong) pin, so only the file's own hash can catch it
        self.ref["inputs"]["npz_sha256"] = "0" * 64
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_sha256="0" * 64)
        self.ref["inputs"]["npz_sha256"] = self.sha
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_bytes=self.size + 1)

    def test_reference_from_another_npz(self):
        self.ref["inputs"]["npz_sha256"] = "f" * 64
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing()

    def test_reproduction_miss(self):
        self.ref["mc"]["H2"]["truth_selected"][7] *= 1 + 1e-10
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing()

    def test_indexer_mismatch(self):
        """fine_index is used only by the control, so a disagreement there can be caught by the control alone."""
        real = vs.s1.fine_index

        def shifted(coords):
            out = real(coords).copy()
            out[0] = out[0] + 1 if out[0] >= 0 else 0
            return out
        with mock.patch.object(vs.s1, "fine_index", shifted):
            self.assert_stop_writes_nothing()

    def test_missing_key_and_bad_shape(self):
        np.savez(self.npz, **{k: v for k, v in self.rows.items() if k != "pass_truth"})
        sha, size = vs.sha256_file(self.npz)
        self.ref["inputs"]["npz_sha256"] = sha
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_sha256=sha, npz_bytes=size)
        rows = dict(self.rows, w_reco=self.rows["w_reco"][:-1])
        np.savez(self.npz, **rows)
        sha, size = vs.sha256_file(self.npz)
        self.ref["inputs"]["npz_sha256"] = sha
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_sha256=sha, npz_bytes=size)

    def test_main_rc(self):
        out = self.d / "r.json"
        self.assertEqual(vs.main(["--npz", str(self.npz), "--out", str(out)]), 2)   # real pins: STOP
        self.assertFalse(out.exists())


class Pins(unittest.TestCase):
    def test_pins_equal_the_declaration(self):
        text = DECL.read_text()
        self.assertIn(f"Its sha256 is `{vs.NPZ_SHA256}`, and it has {vs.NPZ_BYTES:,} B.", text)

    def test_reference_is_the_committed_stage1_json(self):
        self.assertEqual(vs.sha256_file(vs.STAGE1_JSON)[0], vs.STAGE1_SHA256)
        ref = json.loads(vs.STAGE1_JSON.read_text())
        self.assertEqual(ref["inputs"]["npz_sha256"], vs.NPZ_SHA256)
        self.assertEqual(len(ref["mc"]["H2"]["expected_reco_signal"]), 32)


class DeltaRead(unittest.TestCase):
    """The delta read's item 8: M224-pub's union assignment by hand."""

    PUB = [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]   # published pT

    def test_m224_pub_on_the_published_edges_by_hand(self):
        """Rows on and just below each published edge (0.075, 0.325, 0.475) and each shifted edge of this analysis
        (0.07, 0.33, 0.47), on Omega's cuts and in the excluded corner: M224-pub's sums equal a by-hand assignment to
        the published pT bins."""
        e = g.FINE
        base = {a: 0.5 * (e[a][0] + e[a][1]) for a in g.AXES}
        pts = []
        for pt in (0.07, 0.075, 0.33, 0.325, 0.47, 0.475, np.nextafter(0.075, 0.0), np.nextafter(0.325, 0.0),
                   np.nextafter(0.475, 0.0), 0.7, np.nextafter(0.7, 0.0), e["pt"][-1], 0.0):
            for q3 in (2.0, 1.5):
                for W in (1.8, 1.0):
                    pts.append({**base, "pt": float(pt), "q3": q3, "W": W})
        X = np.array([[p[a] for a in g.AXES] for p in pts], float)
        n = len(pts)
        w = np.arange(1, n + 1, dtype=float)
        rows = {"MCreco": X, "MCgen": X, "w_reco": w, "w_truth": w, "pass_reco": np.ones(n, bool),
                "pass_truth": np.ones(n, bool)}
        bs = g.binnings(sa.fine_map(g.H2_DEFINITION))
        reco, _ = g.support_sums(rows, bs["M224-pub"])
        npz = len(e["pz"]) - 1
        want = np.zeros(bs["M224-pub"].n_bins)
        for p, wi in zip(pts, w):
            corner = p["pt"] < 0.7 and p["q3"] >= 2.0 and p["W"] < 1.8
            f = fine_bin_by_hand([float(p[a]) for a in g.AXES])
            if f is None or corner:
                continue
            pt = p["pt"]
            pub = len(self.PUB) - 2 if pt == self.PUB[-1] else bisect.bisect_right(self.PUB, pt) - 1
            want[pub * npz + f[1]] += wi
        self.assertTrue(np.array_equal(reco, want))
        self.assertEqual(bs["M224-pub"].n_bins, (len(self.PUB) - 1) * npz)
        self.assertGreater(np.count_nonzero(want), 8)


if __name__ == "__main__":
    unittest.main()
