#!/usr/bin/env python3
"""Tests of PILOT-FB-S's code (fix study step (iii); STEP3-INTERFACE-SPEC.md §4, tests 1-11). Each test class is one of
the spec's numbered tests; tests/fb_pilot_s_mutation.py plants, for each, a defect that the named test must catch.
One test needs LightGBM 4.6.0 (real fits under the wrappers, the bound G3 included); without it, it is skipped, and the
mutation check runs under a Python that has it."""
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock as um
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ND))
sys.path.insert(0, str(Path(__file__).parent))
import fb_pilot_analyze as A  # noqa: E402
import fb_pilot_edges as E  # noqa: E402
import fb_pilot_gates as G  # noqa: E402
import fb_pilot_probe as P  # noqa: E402
import fb_pilot_s as S  # noqa: E402
import fb_pilot_s_analyze as SA  # noqa: E402
import fb_pilot_s_derived as DV  # noqa: E402

try:
    import lightgbm as lgb
    HAVE_LGB = lgb.__version__ == "4.6.0"
except ImportError:
    HAVE_LGB = False
need_lgb = unittest.skipUnless(HAVE_LGB, "LightGBM 4.6.0 is not installed")
K = float(np.float32(1e-35))
BOUND = {  # STEP3-INTERFACE-SPEC.md, the bound-files table (each equal to its blob at 378f0bed)
    "fb_pilot_edges.py": "439e92262c85a86b4aca6b7e368972d2cc0a12bca3c55eb02e5ec019b927965a",
    "fb_pilot_gates.py": "b55ea40d3691521248813b1702d7c3442aa7564e9956d1a8d211a1522371cd09",
    "fb_pilot_probe.py": "478316c13b2d902cebbb56e68c3e2762ecc49f57063a545ff87c0fdf9678e464",
    "fb_pilot_analyze.py": "4e1f92b8c3ea056a6f28b66548a1c1dfe75b4893c63d1f40efbaf98230db4b2d",
    "sbatch_pfb.sh": "5407e3f90ca3755a464346e7e6fd0f200025164dc10b1f97822720e2e25ad168",
    "pfb_smoke_prep.sh": "307109fee38eab867bc4dd0dd33f0e02198f2b838069d9ff38ff6791bdfd833f",
    "tests/test_fb_pilot.py": "a2acdd75b886bfcfe86b6868a82ac1fb0220548527d5c1d1493e05001fa8add6",
    "tests/fb_pilot_mutation.py": "3f09d061b5a7476e8793fb2b936f40b5693e7237ea88e99d544f9e6a53942add",
}
COPY_PARENTS = {  # STEP3-INTERFACE-SPEC-ERRATUM-2.md: the copy pair's parents, at 20194483
    "pfb_copy_remote.py": "6e38baa49a13c41a9370fe3db048e26fe0a5e382c78aca898e95d1ebb2c6faba",
    "pfb_copy_launch.sh": "72563b2114742a3dff82c46201012172c24bee4c559f5fdc389deff652dffa90",
}
STAB = P.rmp.STABILITY
NS = types.SimpleNamespace(truth=STAB["truth"], amplitude=STAB["amplitude"], pseudo_seed=STAB["pseudo_seed"],
                           eavail_ratio=str(ND.parent / STAB["ratio"]), expect_npz_sha256=STAB["npz_sha256"],
                           expect_bkg_sha256=STAB["bkg_sha256"])


def f32(x):
    return np.asarray(x, np.float32).astype(np.float64)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def hexes(xs):
    return [float(x).hex() for x in xs]


def exp(seed=0, n=3000, n_obs=1500, n_t=600):
    """A pseudo-experiment shaped as s5n_pseudo.build_pseudo's, with zero counts and zero template weights."""
    rng = np.random.default_rng(seed)

    def q(shape):
        return f32(np.round(rng.normal(2, 1, shape), 3))

    return {"MCgen": q((n, 5)), "MCreco": q((n, 5)), "pass_truth": rng.random(n) < 0.9, "pass_reco": rng.random(n) < 0.7,
            "obs": q((n_obs, 5)), "obs_counts": rng.integers(0, 3, n_obs).astype(float),
            "tmpl": q((n_t, 5)), "tmpl_w": rng.random(n_t) * (rng.random(n_t) < 0.8)}


def prep(e, out: Path):
    """The prep step as the job runs it, from the bound probe's unfold_one to PrepDone, under fb_pilot_s's install."""
    state: dict = {}
    install = S.make_install(state, None)
    with install("prep", None, out) as st:
        st.update(ns=NS, edges_out=out)
        state["ns"] = NS  # fb_pilot_probe.check_namespace's record, made by the runner's parse_args in a job
        try:
            P.s5p_numerics.unfold_one(e, np.float64, 42, 32, 5)
        except P.PrepDone:
            pass
        else:
            raise AssertionError("the prep step did not stop at PrepDone")
    return state, json.loads((out / "INDEX.json").read_text())


class Tmp(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name).resolve()

    def tearDown(self):
        self._t.cleanup()


# ---------------------------------------------------------------------------------------------- 1. the identity


class T1Identity(Tmp):
    def assert_same(self, F, U, max_bin, offset):
        a, b = E.place(F, U, max_bin, offset), S.place_s(F, F.copy(), U, max_bin, offset)
        self.assertEqual(sorted(a), sorted(b))
        for k in a:
            if isinstance(a[k], list):
                self.assertEqual(hexes(a[k]), hexes(b[k]), k)
            else:
                self.assertEqual((type(a[k]), a[k]), (type(b[k]), b[k]), k)

    def test_place_s_with_p_equal_f_is_place_bitwise(self):
        rng = np.random.default_rng(0)
        pool = f32(np.round(rng.normal(3, 1, 5000), 2))
        pool[:400] = 0.0  # PILOT-FB's Placement.pool
        ties = f32(np.concatenate([np.zeros(9000) + 1.0, np.arange(2.0, 70.0)]))  # PILOT-FB's ties fixture
        plateau = f32(np.concatenate([np.arange(1.0, 4.0), np.arange(10.0, 40.0)]))  # PILOT-FB's plateau fixture
        rnd = f32(rng.integers(-40, 400, 4000) / 8.0)  # a random fixture with ties and both signs
        for F, U, mb in ((pool, pool, 63), (ties, ties, 31), (plateau, np.concatenate([plateau, f32([4.0, 5.0, 6.0, 7.0])]), 31),
                         (rnd, np.concatenate([rnd, f32(rng.normal(20, 9, 300))]), 127)):
            for off in (0.0, 0.5):
                self.assert_same(F, U, mb, off)

    def test_reg_is_the_bound_build_for_free(self):
        e = exp(1)
        _, idx = prep(e, self.tmp / "s")
        mats = P.role_matrices(e, np.float32)
        bound = E.build_edges(mats, self.tmp / "bound")
        for s in E.SETS:
            mine, theirs = idx["sets"][s]["roles"]["reg"], bound["sets"][s]["roles"]["reg"]
            self.assertEqual(mine["sha256"], theirs["sha256"], f"{s}: reg's edge file is the bound one (P = F)")
            for q, b in zip(mine["features"], theirs["features"]):
                self.assertEqual({k: q[k] for k in b}, b)
            self.assertEqual((self.tmp / "s" / f"{s}_reg.json").read_bytes(), (self.tmp / "bound" / f"{s}_reg.json").read_bytes())


# ---------------------------------------------------------------------------------------------- 2. placement reads only P


class T2PlacementReadsOnlyP(unittest.TestCase):
    Pv = f32(np.round(np.linspace(0.1, 10.0, 2000), 3))

    def test_a_moved_observed_cluster_moves_place_not_place_s(self):
        Pv = self.Pv
        FA = np.concatenate([Pv, np.full(600, Pv[100])])  # observed rows: copies of simulation values, so U's
        FB = np.concatenate([Pv, np.full(600, Pv[1500])])  # distinct values (and the admissible gaps) are unchanged
        self.assertEqual(hexes(E.admissible_gaps(FA)[1]), hexes(E.admissible_gaps(FB)[1]))
        self.assertNotEqual(E.place(FA, FA, 63, 0.0)["edges"], E.place(FB, FB, 63, 0.0)["edges"], "the fixture moves place")
        a, b = S.place_s(FA, Pv, FA, 63, 0.0), S.place_s(FB, Pv, FB, 63, 0.0)
        self.assertEqual(hexes(a["edges"]), hexes(b["edges"]))
        self.assertEqual(hexes(a["edges"]), hexes(S.place_s(Pv, Pv, Pv, 63, 0.0)["edges"]))

    def test_an_observed_row_in_a_used_gap_moves_the_edge_off_it(self):
        Pv = self.Pv
        base = S.place_s(Pv, Pv, Pv, 63, 0.0)
        e0 = base["edges"][10]
        o = float(np.float32(e0))
        lo, hi = Pv[Pv < e0].max(), Pv[Pv > e0].min()
        self.assertTrue(lo < o < hi, "the observed row lies inside the edge's gap")
        F = np.concatenate([Pv, [o]])
        out = S.place_s(F, Pv, F, 63, 0.0)
        self.assertNotIn(e0.hex(), hexes(out["edges"]), "the edge left the split gap")
        self.assertFalse(S.straddles(F, np.asarray(out["intended"])).any(), "no row's envelope holds a bound")


# ---------------------------------------------------------------------------------------------- 3. z from the full F


class T3ZFromTheFullF(unittest.TestCase):
    def test_negative_observed_rows_count_in_z(self):
        Pv = f32(np.round(np.linspace(0.1, 10.0, 2000), 3))
        F = np.concatenate([Pv, f32([-1.0, -2.5])])  # negatives only in the observed rows
        self.assertEqual(E.zero_bounds(Pv), [K], "P alone gives the +K bound only")
        out = S.place_s(F, Pv, F, 63, 0.0)
        self.assertEqual((out["z"], out["zero_bounds"]), (2, [-K, K]))
        self.assertEqual(out["n"], 63 - 2 - 1)


# ---------------------------------------------------------------------------------------------- 4. the ref reference


class T4RefReference(unittest.TestCase):
    def test_ref_p_is_signed_samples_template_block(self):
        e = exp(2)
        self.assertTrue((e["obs_counts"] == 0).any() and (e["tmpl_w"] == 0).any(), "the fixture has zero counts and weights")
        mats = P.role_matrices(e, np.float32)
        refs = S.references(e, mats)
        _, _, n_o, n_t = P.s5n_pseudo.signed_sample(e)
        r = refs["ref"]
        self.assertEqual((r["n_o"], r["n_t"]), (n_o, n_t))
        self.assertEqual((n_o, n_t), (int((e["obs_counts"] > 0).sum()), int((e["tmpl_w"] > 0).sum())))
        self.assertTrue(np.array_equal(r["P"], e["tmpl"][e["tmpl_w"] > 0]))
        self.assertEqual(r["sim_fit"].tolist(), [False] * n_o + [True] * n_t)
        pt = e["pass_truth"]
        pr = e["pass_reco"][pt]
        self.assertTrue(np.array_equal(refs["clf1"]["P"], e["MCreco"][pt][pr]))
        self.assertEqual(int(refs["clf1"]["sim_fit"].sum()), int(pr.sum()))
        self.assertFalse(refs["clf1"]["sim_fit"][int(pr.sum()):].any(), "clf1's measured rows are observed rows")
        self.assertTrue(np.array_equal(refs["reg"]["P"], e["MCgen"][pt][pr]))
        self.assertTrue(np.array_equal(refs["clf2"]["P"], np.concatenate([e["MCgen"][pt]] * 2)))

    def test_a_fit_that_is_not_role_matrices_refuses(self):
        e = exp(3)
        mats = dict(P.role_matrices(e, np.float32))
        fit, scored = mats["clf1"]
        mats["clf1"] = (fit[::-1], scored)  # the measured rows first
        with self.assertRaisesRegex(S.Refusal, "clf1"):
            S.references(e, mats)
        mats = dict(P.role_matrices(e, np.float32))
        mats["ref"] = (mats["ref"][0][1:], None)
        with self.assertRaisesRegex(S.Refusal, "n_o"):
            S.references(e, mats)


# ---------------------------------------------------------------------------------------------- 5. INDEX.json


class T5Index(Tmp):
    def test_the_index_fields_are_present_and_complete(self):
        e = exp(4)
        _, idx = prep(e, self.tmp / "edges")
        self.assertEqual((idx["schema"], idx["variant"], idx["placement"]), ("pfb-edges/1", "pfb-s-edges/1", "simulation"))
        self.assertEqual(idx["inputs"], {"npz_sha256": STAB["npz_sha256"], "bkg_sha256": STAB["bkg_sha256"],
                                         "pseudo_seed": STAB["pseudo_seed"], "truth": STAB["truth"]})
        self.assertEqual(idx["base_code"], {"commit": "378f0bed", "sha256": {
            f: BOUND[f] for f in ("fb_pilot_edges.py", "fb_pilot_gates.py", "fb_pilot_probe.py")}})
        self.assertEqual(idx["code_sha256"], {"fb_pilot_s.py": sha((ND / "fb_pilot_s.py").read_bytes())})
        mats = P.role_matrices(e, np.float32)
        pt = e["pass_truth"]
        pr = e["pass_reco"][pt]
        want_p = {"ref": e["tmpl"][e["tmpl_w"] > 0], "clf1": e["MCreco"][pt][pr], "reg": e["MCgen"][pt][pr],
                  "clf2": np.concatenate([e["MCgen"][pt]] * 2)}
        _, _, n_o, n_t = P.s5n_pseudo.signed_sample(e)
        self.assertEqual(sorted(idx["sets"]), ["E1", "E2", "E3"])
        for s, c in idx["sets"].items():
            self.assertEqual(sorted(c["roles"]), sorted(E.ROLES))
            for r, v in c["roles"].items():
                ref = v["reference"]
                self.assertEqual(ref["rule"], S.REFERENCE_RULE[r])
                self.assertEqual(ref["n_rows"], want_p[r].shape[0])
                self.assertEqual(ref["sha256_float64"], sha(np.ascontiguousarray(want_p[r], np.float64).tobytes()))
                self.assertEqual((ref.get("n_o"), ref.get("n_t")), (n_o, n_t) if r == "ref" else (None, None))
                self.assertEqual(v["sha256"], sha((self.tmp / "edges" / v["file"]).read_bytes()))
                self.assertEqual(len(v["features"]), 5)
                for f, q in enumerate(v["features"]):
                    for k in ("z", "n", "admissible", "intended", "N_reference", "d_strad_potential", "edges"):
                        self.assertIn(k, q, f"{s}/{r}/{f}")
                    self.assertEqual(q["N_reference"], want_p[r].shape[0])
                    self.assertEqual(q["z"], len(E.zero_bounds(np.asarray(mats[r][0], np.float64)[:, f])), "z from F")
        self.assertEqual(sorted(p.name for p in (self.tmp / "edges").iterdir()),
                         sorted([f"{s}_{r}.json" for s in E.SETS for r in E.ROLES] + ["INDEX.json"]))
        self.assertEqual(list(self.tmp.glob("*.partial-*")), [], "no partial directory is left")

    def test_the_bound_run_path_and_analysis_accept_it_and_a_changed_edge_file_refuses(self):
        e = exp(5)
        prep(e, self.tmp / "edges")
        for s in E.SETS:
            with P.install("run", s, self.tmp / "edges") as st:
                self.assertEqual(len(st["intended"]["clf1"]), 5)
        self.assertEqual(A.edges_problems(self.tmp / "edges")[1], [], "the bound analysis reads the S index")
        self.assertEqual(SA.edges_problems(self.tmp / "edges")[1], [])
        p = self.tmp / "edges" / "E2_reg.json"
        b = p.read_bytes()
        p.write_bytes(b[:-2] + bytes([b[-2] ^ 1]) + b[-1:])
        with self.assertRaisesRegex(P.Refusal, "E2 edge file of reg"):
            P.install("run", "E2", self.tmp / "edges").__enter__()
        with self.assertRaisesRegex(P.Refusal, "E2 edge file of reg"):
            S.make_install({}, None)("run", "E2", self.tmp / "edges").__enter__()

    def test_an_index_without_the_variant_is_refused(self):
        prep(exp(6), self.tmp / "edges")
        idx_p = self.tmp / "edges" / "INDEX.json"
        idx = json.loads(idx_p.read_text())
        for bad in (None, "pfb-edges/1"):
            if bad is None:
                idx.pop("variant", None)
            else:
                idx["variant"] = bad
            idx_p.write_text(json.dumps(idx, indent=1) + "\n")
            self.assertEqual(A.edges_problems(self.tmp / "edges")[1], [], "the plain analysis would accept it")
            probs = SA.edges_problems(self.tmp / "edges")[1]
            self.assertEqual(len(probs), 1, probs)
            self.assertIn("variant", probs[0])
            with self.assertRaisesRegex(S.Refusal, "variant"):
                S.make_install({}, None)("run", "E1", self.tmp / "edges").__enter__()


# ---------------------------------------------------------------------------------------------- 6. the z witness


class FakeBooster:
    def model_to_string(self):
        return ""


class FakeEst:
    def __init__(self, params=None):
        self.params = dict(params or {})
        self.fits = []
        self.booster_ = FakeBooster()

    def get_params(self, deep=True):
        return dict(self.params)

    def set_params(self, **kw):
        self.params.update(kw)
        return self

    def fit(self, X, y, sample_weight=None):
        self.fits.append(np.asarray(X).shape)
        return self

    def predict_proba(self, X):
        return np.zeros((len(X), 2))

    def predict(self, X):
        return np.zeros(len(X))


class FakeU2d:
    def _make_bkg_classifier(self, estimator, params, device):
        return FakeEst(params)


def run_product(edges: Path, out: Path, s: str, run_exp: dict, real: bool = False):
    """One product through the bound probe's run install under fb_pilot_s's: every role fits once on run_exp's role
    matrices, then the product is written. Stub estimators with G3 stubbed to pass, or (real) LightGBM's own estimators
    and the bound G3. Returns (rc, meta)."""
    written = {}

    def write_product(path, arrays, meta):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, xsec_flat=np.zeros(3), meta=np.array(json.dumps(meta)))
        written["meta"] = meta
        return 0

    @contextlib.contextmanager
    def recorded_classifier(u2d, record):
        yield

    stubs = contextlib.ExitStack()
    if real:
        import lightgbm

        class U2d:
            def _make_bkg_classifier(self, estimator, params, device):
                return lightgbm.LGBMClassifier(n_estimators=5, num_leaves=8, verbose=-1, **params)
    else:
        U2d = FakeU2d
        stubs.enter_context(um.patch.object(P.onc, "make_estimators", lambda kind, nvars, seed=None: (FakeEst(), FakeEst(), FakeEst())))
        stubs.enter_context(um.patch.object(P.G, "g3a", lambda *a, **k: {"pass": True}))
        stubs.enter_context(um.patch.object(P.G, "g3bc", lambda *a, **k: {"pass": True}))
    rng = np.random.default_rng(0)
    with stubs, um.patch.object(P.s5n_pseudo, "recorded_classifier", recorded_classifier), \
            um.patch.object(P.s5n_pseudo, "write_product", write_product):
        state: dict = {}
        with S.make_install(state, {"lightgbm": "stub"})("run", s, edges) as st:
            st["checked"] = True
            mats = P.role_matrices(run_exp, np.float32)
            st["base_roles"] = st["rebuilt_roles"] = mats
            st["j"] = {"j1": [], "j3": None}
            for est, r in zip(P.onc.make_estimators("lgbm", 5, seed=42), P.LOOP_ROLES):
                n = len(mats[r][0])
                est.fit(mats[r][0], rng.random(n) if r == "reg" else rng.integers(0, 2, n))
                (est.predict if r == "reg" else est.predict_proba)(mats[r][1])
            u2d = U2d()
            with P.s5n_pseudo.recorded_classifier(u2d, []):
                clf = u2d._make_bkg_classifier(None, P.s5n_pseudo.refine_params(42, 1), "cpu")
                clf.fit(mats["ref"][0], rng.integers(0, 2, len(mats["ref"][0])))
            rc = P.s5n_pseudo.write_product(str(out), {}, {"slurm_job": "1"})
    return rc, written["meta"]


def bound_gates(root: Path, rel: str, s: str):
    per = SA.gate_records(root, {(s, None): rel}, SA.safe_sha(root / "edges" / "INDEX.json"), SA.code_shas(ND.parent))
    g = {"G4_failing": [], "foreign": [], "G1": True, "per_product": per, "missing": []}
    return per, SA.first_gate({}, g)


class T6ZWitness(Tmp):
    def test_a_replica_without_values_beyond_k_reads_premise_failed_z_and_is_written(self):
        e = exp(7)
        prep(e, self.tmp / "edges")
        idx = json.loads((self.tmp / "edges" / "INDEX.json").read_text())
        self.assertEqual(idx["sets"]["E2"]["roles"]["ref"]["features"][0]["z"], 2, "the base's ref feature 0 has both sides")
        rc, meta = run_product(self.tmp / "edges", self.tmp / "runs/E2/base.npz", "E2", e)
        self.assertEqual(rc, 0)
        self.assertEqual(meta["pfb_s"]["z"]["outcome"], None)
        self.assertTrue(meta["pfb_s"]["z"]["pass"])
        self.assertEqual(sorted({x["role"] for x in meta["pfb_s"]["z"]["fits"]}), sorted(E.ROLES), "every forced fit")
        self.assertEqual(bound_gates(self.tmp, "runs/E2/base.npz", "E2")[1], (None, ""))
        rep = dict(e, obs_counts=e["obs_counts"] * (e["obs"][:, 0] <= K), tmpl_w=e["tmpl_w"] * (e["tmpl"][:, 0] <= K))
        out = self.tmp / "runs/E2/rep.npz"
        rc, meta = run_product(self.tmp / "edges", out, "E2", rep)
        self.assertEqual(rc, 0)
        self.assertTrue(out.is_file() and out.with_name("rep.pfb.json").is_file(), "the product and its sidecar are written")
        z = meta["pfb_s"]["z"]
        self.assertEqual((z["pass"], z["outcome"]), (False, "PREMISE FAILED (z)"))
        bad = [x for x in z["fits"] if not x["pass"]]
        self.assertEqual([(x["role"], x["z"][0], x["index_z"][0]) for x in bad], [("ref", 1, 2)])
        self.assertTrue(meta["pilot_fb"]["gates_pass"]["identity"], "the bound gates still read their own records")
        per, first = bound_gates(self.tmp, "runs/E2/rep.npz", "E2")
        self.assertEqual(per["binding"], [])
        self.assertEqual(per["z"], ["E2/None"])
        self.assertEqual(first[0], "PREMISE FAILED (z)")

    def test_a_product_without_the_witness_block_fails_the_binding(self):
        e = exp(8)
        prep(e, self.tmp / "edges")
        out = self.tmp / "runs/E3/base.npz"
        run_product(self.tmp / "edges", out, "E3", e)
        z = np.load(out)
        meta = json.loads(str(z["meta"]))
        del meta["pfb_s"]
        np.savez(out, xsec_flat=z["xsec_flat"], meta=np.array(json.dumps(meta)))
        side = out.with_name("base.pfb.json")
        rec = json.loads(side.read_text())
        rec["product_sha256"] = sha(out.read_bytes())
        side.write_text(json.dumps(rec))
        per, first = bound_gates(self.tmp, "runs/E3/base.npz", "E3")
        self.assertEqual(len(per["binding"]), 1, per)
        self.assertIn("pfb_s", per["binding"][0])
        self.assertEqual(first[0], "PREMISE FAILED (identity)")


    @need_lgb
    def test_real_lightgbm_fits_carry_the_witnesses_and_pass_the_bound_g3(self):
        e = exp(12)
        prep(e, self.tmp / "edges")
        rc, meta = run_product(self.tmp / "edges", self.tmp / "runs/E1/base.npz", "E1", e, real=True)
        self.assertEqual(rc, 0)
        self.assertEqual(meta["pilot_fb"]["gates_pass"], {"J": True, "G2": True, "G3": True, "identity": True})
        self.assertTrue(meta["pfb_s"]["z"]["pass"], meta["pfb_s"]["z"])
        self.assertEqual(sorted({x["role"] for x in meta["pfb_s"]["z"]["fits"]}), sorted(E.ROLES))
        self.assertEqual(bound_gates(self.tmp, "runs/E1/base.npz", "E1")[1], (None, ""))


# ---------------------------------------------------------------------------------------------- 7. D-STRAD


class T7DStrad(Tmp):
    def test_prep_counts_are_zero_and_an_injected_observed_row_counts_one(self):
        e = exp(9)
        _, idx = prep(e, self.tmp / "edges")
        for c in idx["sets"].values():
            for v in c["roles"].values():
                for q in v["features"]:
                    self.assertEqual(q["d_strad_potential"], {"simulation": 0, "observed": 0})
        mats = P.role_matrices(e, np.float32)
        sim = S.references(e, mats)["clf1"]["sim_fit"]
        intended = E.load_intended(self.tmp / "edges" / "INDEX.json", "E1", "clf1")
        fit, scored = mats["clf1"]
        row = np.asarray(fit[-1:], np.float64).copy()
        row[0, 2] = float(np.float32(intended[2][7]))  # an observed row at an edge's float32 neighbour
        fit2 = np.vstack([fit, row])
        pot = S.potential(fit2, scored, np.concatenate([sim, [False]]), intended)
        self.assertEqual(pot[2], {"simulation": 0, "observed": 1})
        self.assertEqual([p for f, p in enumerate(pot) if f != 2], [{"simulation": 0, "observed": 0}] * 4)
        pot = S.potential(fit2, scored, np.concatenate([sim, [True]]), intended)
        self.assertEqual(pot[2], {"simulation": 1, "observed": 0}, "a simulation row counts as simulation")

    def test_realized_crossings_are_g2s_rows_split_by_class(self):
        e = exp(10)
        prep(e, self.tmp / "edges")
        mats = P.role_matrices(e, np.float32)
        refs = S.references(e, mats)
        intended = {r: E.load_intended(self.tmp / "edges" / "INDEX.json", "E1", r) for r in E.ROLES}
        base = {r: (mats[r][0], mats[r][1] if r != "ref" else None) for r in E.ROLES}
        recv = {r: (np.array(b[0], np.float64), None if b[1] is None else np.array(b[1], np.float64)) for r, b in base.items()}
        for r, rows in (("clf1", (0, 1, -1, -2, -3)), ("ref", (0, -1))):
            for i in rows:  # move a row across feature 1's first edge
                recv[r][0][i, 1] = intended[r][1][0] - 1.0 if recv[r][0][i, 1] > intended[r][1][0] else intended[r][1][-2] + 1.0
        recv["reg"][1][0, 4] = intended["reg"][4][-2] + 1.0 if recv["reg"][1][0, 4] <= intended["reg"][4][-2] else -50.0
        g2 = G.g2(recv, base, intended)
        real = S.realized(recv, base, intended, {r: refs[r]["sim_fit"] for r in E.ROLES})
        for r, rec in g2["changed_rows"].items():
            for name, counts in rec.items():
                split = real[r][name]
                self.assertEqual([a + b for a, b in zip(split["simulation"], split["observed"])], counts, f"{r}.{name}")
        self.assertEqual((real["clf1"]["fit"]["simulation"][1], real["clf1"]["fit"]["observed"][1]), (2, 3))
        self.assertEqual((real["ref"]["fit"]["simulation"][1], real["ref"]["fit"]["observed"][1]), (1, 1))
        self.assertEqual(real["reg"]["scored"]["simulation"][4], 1)

    def test_a_straddler_at_prep_refuses_and_writes_nothing(self):
        e = exp(11)
        place_s = S.place_s

        def onto_a_row(F, Pr, U, max_bin, offset, what=""):
            out = place_s(F, Pr, U, max_bin, offset, what)
            if what == "E3/reg/feature 3":
                u = np.unique(np.asarray(U, np.float64))
                out["edges"][5] = float(u[np.searchsorted(u, out["edges"][5])])  # a data value: its own envelope
                out["intended"] = sorted(out["zero_bounds"] + out["edges"] + [float("inf")])
            return out

        with um.patch.object(S, "place_s", onto_a_row):
            with self.assertRaisesRegex(S.Refusal, r"D-STRAD at prep.*E3/reg/feature 3"):
                prep(e, self.tmp / "edges")
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), [], "neither the edges nor a partial directory")


# ---------------------------------------------------------------------------------------------- 8. the derived files


class T8Derived(unittest.TestCase):
    def test_each_derived_file_is_its_parent_with_only_the_allowlisted_lines(self):
        for der, (par, table) in DV.DERIVED.items():
            want = DV.derive((ND / par).read_text(), table)
            self.assertEqual((ND / der).read_text(), want, f"{der} differs from {par} outside the allowlist")
            self.assertEqual((ND / der).stat().st_mode & 0o777, (ND / par).stat().st_mode & 0o777, der)

    def test_the_s_root_and_family_are_separate_from_pilot_fbs(self):
        self.assertEqual(SA.ROOT_DECLARED, f"/pscratch/sd/j/josephrb/{DV.ROOT_NAME}")
        self.assertEqual(SA.STAGE_DECLARED, f"/pscratch/sd/j/josephrb/{DV.ROOT_NAME}-stage")
        for a, b in ((SA.ROOT_DECLARED, A.ROOT_DECLARED), (SA.STAGE_DECLARED, A.STAGE_DECLARED),
                     (SA.ROOT_DECLARED, A.STAGE_DECLARED), (SA.STAGE_DECLARED, A.ROOT_DECLARED)):
            self.assertFalse(a == b or a.startswith(b + "/") or b.startswith(a + "/"), (a, b))
        sb = (ND / "sbatch_pfb_s.sh").read_text()
        self.assertIn(f"#SBATCH --job-name={DV.FAMILY}run\n", sb)
        self.assertIn(f'in {DV.FAMILY}*) ;;', sb)
        self.assertFalse(fnmatch.fnmatchcase("pfb_run", DV.FAMILY + "*"), "a plain PILOT-FB job name is not an S job's")
        self.assertFalse(fnmatch.fnmatchcase(DV.FAMILY + "run", "pfb_*"), "an S job name is not a plain PILOT-FB job's")
        for f in ("sbatch_pfb_s.sh", "pfb_s_smoke_prep.sh"):
            t = (ND / f).read_text()
            self.assertNotIn(DV.PARENT_ROOT, t, f)
            self.assertNotIn("fb_pilot_probe.py", t, f)
            self.assertNotIn("fb_pilot_analyze.py", t, f)

    def test_the_table_refuses_a_change_that_changes_nothing(self):
        with self.assertRaises(ValueError):
            DV.derive("a\nb\n", {2: ("tokens", [("x", "y")])})
        with self.assertRaises(ValueError):
            DV.derive("a\nb\n", {2: ("lines", ["b"])})
        with self.assertRaises(ValueError):
            DV.derive("a\nb\n", {9: ("lines", ["c"])})


# ------------------------------------------------------------ 12. the derived stage copy (STEP3 spec erratum 2)


class T12CopyDerived(unittest.TestCase):
    """The copy pair's four allowed changes act: the S stage, the pfbs_ fence beside pfb_, and the launcher's pin of
    the derived remote. Every other line is the parent's (T8), so the parent's own tests (tests/test_pfb_copy.py)
    cover it."""

    def setUp(self):
        sys.path.insert(0, str(ND))
        import pfb_copy_remote as C
        import pfb_s_copy_remote as DS
        self.C, self.DS = C, DS

    def test_the_copy_stage_is_the_s_stage_and_binds_only_the_s_smoke(self):
        C, DS = self.C, self.DS
        self.assertEqual(DS.STAGE_DECLARED, SA.STAGE_DECLARED)
        self.assertEqual(DS.production_config().stage, SA.STAGE_DECLARED)
        self.assertNotEqual(DS.STAGE_DECLARED, C.STAGE_DECLARED)
        for f in ("sbatch_pfb_s.sh", "pfb_s_smoke_prep.sh"):
            self.assertIn(DS.STAGE_DECLARED, (ND / f).read_text(), f)
        text = (ND / "pfb_s_copy_remote.py").read_text()
        self.assertNotIn(DV.PARENT_ROOT, text)
        self.assertIn('"usage: pfb_s_copy_remote.py <deploy>  |  pfb_s_copy_remote.py verify <manifest>\\n"', text)
        for name in ("A0_DIR_DECLARED", "A0_PINS", "SIGMA_REL", "SIGMA_SHA256", "DEPLOY_PREFIX", "SACCT_DECLARED",
                     "HOME_DECLARED", "SCHEMA", "TERMINAL"):
            self.assertEqual(getattr(DS, name), getattr(C, name), name)
        pin = "a" * 40
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "smoke-edges").mkdir()
            index = b'{"schema": "pfb-edges/1"}'
            (Path(d) / "smoke-edges" / "INDEX.json").write_bytes(index)
            sfd = os.open(d, os.O_RDONLY | os.O_DIRECTORY)
            try:
                for stage, ok in ((DS.STAGE_DECLARED, True), (C.STAGE_DECLARED, False)):
                    (Path(d) / "smoke-receipt.json").write_text(json.dumps(
                        {"stage": stage, "pin": pin, "local_test": False, "index_sha256": sha(index)}))
                    if ok:
                        self.assertEqual(DS.smoke_binding(DS.production_config(), sfd, pin)["stage"], DS.STAGE_DECLARED)
                    else:
                        with self.assertRaises(DS.Stop) as cm:
                            DS.smoke_binding(DS.production_config(), sfd, pin)
                        self.assertEqual(cm.exception.rc, 2)
                        self.assertIn("is not " + DS.STAGE_DECLARED, cm.exception.why)
            finally:
                os.close(sfd)
        why = "the stage or the A0 source directory is not the declared one"
        for stage, flagged in ((DS.STAGE_DECLARED, False), (C.STAGE_DECLARED, True)):
            p = DS.verify_problems({"schema": DS.SCHEMA, "stage": stage, "a0_dir": DS.A0_DIR_DECLARED})
            self.assertEqual(why in p, flagged, (stage, p))

    def test_the_copy_fence_holds_pfbs_beside_every_parent_family(self):
        C, DS = self.C, self.DS
        self.assertTrue(DS.FENCE.match("pfbs_run"))
        self.assertFalse(C.FENCE.match("pfbs_run"), "the parent's fence does not see an S job: why the S copy exists")
        for job in ("cov2d_a", "t2a_a", "ll5d_a", "e96data_a", "rpd_a", "rsn_a", "rdx_a", "pfb_run", "ibukt-a"):
            self.assertTrue(C.FENCE.match(job), job)
            self.assertTrue(DS.FENCE.match(job), job)
        self.assertFalse(DS.FENCE.match("pfbsx_run"))
        self.assertFalse(DS.FENCE.match("s5p_run"))
        with tempfile.TemporaryDirectory() as d:
            stub = Path(d) / "sacct"
            for rows, clear in ((["1|pfbs_run|RUNNING"], False), (["1|pfbs_run|COMPLETED"], True),
                                (["2|pfb_run|PENDING"], False), (["3|s5p_run|RUNNING", "1|pfbs_run|FAILED"], True)):
                stub.write_text("#!/bin/sh\n" + "".join(f"echo '{r}'\n" for r in rows))
                stub.chmod(0o755)
                rec = DS.fence_read(str(stub))
                self.assertNotIn("error", rec, rec)
                self.assertEqual(rec["clear"], clear, rows)

    def test_no_s_file_names_cov2d_originals_and_the_inputs_are_the_staged_copies(self):
        """Erratum 3: the S files read the ensemble stage's copies of the two inputs, never cov2d's protected
        originals; the sha256 pins are the parents'."""
        # fb_pilot_s_rerun_read.py (step (iii)'s rerun reader, 9ef36d63) is an S file with no parent, so it is not in
        # DV.DERIVED; it is checked here like the derived ones (KI-172)
        s_files = ("fb_pilot_s.py", *DV.DERIVED, "fb_pilot_s_rerun_read.py")
        # the originals, from the bound parents' own lines (none retyped): the full paths and their spellings below
        # the user's pscratch root
        parents = {(A.NPZ, A.BKG), (DV.ORIGINAL_NPZ, DV.ORIGINAL_BKG)}
        self.assertEqual(len(parents), 1, "the bound analysis and the bound job name the same originals")
        forbidden = [x for p in (A.NPZ, A.BKG) for x in (p, str(Path(p).relative_to("/pscratch/sd/j/josephrb")))]
        self.assertTrue(all(len(x) > 20 for x in forbidden))
        self.assertEqual(sorted(p.name for p in ND.glob("fb_pilot_s*.py")) + sorted(p.name for p in ND.glob("pfb_s_*")),
                         sorted(f for f in s_files if f.startswith("fb_pilot_s")) + sorted(f for f in s_files if f.startswith("pfb_s_")),
                         "every S file is checked")
        for f in s_files:
            t = (ND / f).read_text()
            for orig in forbidden:
                self.assertNotIn(orig, t, f"{f} names cov2d's original {orig}")
        npz_sha = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"
        bkg_sha = "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955"
        for f in ("sbatch_pfb_s.sh", "pfb_s_smoke_prep.sh"):
            t = (ND / f).read_text()
            self.assertIn(f"NPZ={DV.STAGED_NPZ}\nBKG={DV.STAGED_BKG}\n", t, f)
            self.assertIn(f"--expect-npz-sha256 {npz_sha}", t, f)
            self.assertIn(f"--expect-bkg-sha256 {bkg_sha}", t, f)
        self.assertEqual((SA.NPZ, SA.BKG), (DV.STAGED_NPZ, DV.STAGED_BKG))
        self.assertEqual(SA.g4_failing.__defaults__[1:3], (DV.STAGED_NPZ, DV.STAGED_BKG))

    def test_the_copy_launcher_pins_and_sends_the_derived_remote(self):
        launch, remote = ND / "pfb_s_copy_launch.sh", ND / "pfb_s_copy_remote.py"
        text = launch.read_text()
        want = sha(remote.read_bytes())
        self.assertEqual(want, DV.COPY_REMOTE_S_SHA256)
        self.assertIn(f'S="$HERE/pfb_s_copy_remote.py"; SHA={want}\n', text)
        self.assertNotIn(DV.PARENT_COPY_REMOTE_SHA256, text)
        self.assertNotIn("pfb_copy_remote.py", text)
        self.assertIn("# Usage: bash pfb_s_copy_launch.sh ", text)

        def boot(t):
            return re.search(r"^BOOT=([0-9a-f]+)$", t, re.M).group(1)

        self.assertEqual(boot(text), boot((ND / "pfb_copy_launch.sh").read_text()), "the bootstrap is the parent's")
        cmd = ["/usr/bin/python3", "-I", "-S", "-c", "import sys;exec(bytes.fromhex(sys.argv[1]))", boot(text), want,
               "/pscratch/sd/j/josephrb/dep"]
        r = subprocess.run(cmd, input=(ND / "pfb_copy_remote.py").read_bytes(), capture_output=True, env={"PATH": "/usr/bin:/bin"})
        self.assertEqual(r.returncode, 10, r.stderr)  # the parent's bytes are not the pinned script
        r = subprocess.run(cmd, input=remote.read_bytes(), capture_output=True, env={"PATH": "/usr/bin:/bin"})
        # the pinned bytes run and the production entry refuses here, at the first of its gates this host fails
        # (copy(): O_NOATIME, then the deploy path, then the sacct fence): no O_NOATIME is 3; with O_NOATIME and no
        # /usr/bin/sacct (a Linux host off NERSC) it is the fence's 9 (KI-172); with both, as before
        if not getattr(os, "O_NOATIME", 0):
            self.assertEqual(r.returncode, 3, r.stderr)
            self.assertIn(b"this platform has no O_NOATIME", r.stderr)
        elif not os.path.isfile("/usr/bin/sacct"):
            self.assertEqual(r.returncode, 9, r.stderr)
            self.assertIn(b"sacct is not at /usr/bin/sacct", r.stderr)
        else:
            self.assertIn(r.returncode, (2, 3), r.stderr)
        self.assertNotIn(b"not the pinned one", r.stderr)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "bin").mkdir()
            (d / "bin" / "ssh").write_text('#!/bin/sh\ncat > "$STUB/stdin"\nprintf "%s\\n" "$@" > "$STUB/args"\nexit 0\n')
            (d / "bin" / "ssh").chmod(0o755)
            env = {"PATH": f"{d / 'bin'}:/usr/bin:/bin", "STUB": str(d)}
            for body, rc in (((ND / "pfb_copy_remote.py").read_bytes(), 8), (remote.read_bytes(), None)):
                w = d / "wt"
                shutil.rmtree(w, ignore_errors=True)
                w.mkdir()
                shutil.copy(launch, w / launch.name)
                (w / "pfb_s_copy_remote.py").write_bytes(body)
                (w / "pfb_copy_remote.py").write_bytes(remote.read_bytes())  # a decoy: the launcher must not read it
                out = d / "session"
                shutil.rmtree(out, ignore_errors=True)
                out.mkdir()
                (d / "stdin").unlink(missing_ok=True)
                r = subprocess.run(["bash", str(w / launch.name), str(out), "login27", "/pscratch/sd/j/josephrb/dep"],
                                   capture_output=True, text=True, env=env)
                if rc == 8:
                    self.assertEqual(r.returncode, 8, r.stdout + r.stderr)
                    self.assertIn("the captured copy script is not the approved one", r.stdout)
                    self.assertFalse((d / "stdin").exists(), "ssh ran for an unapproved script")
                else:
                    self.assertIn("ssh rc=0", r.stdout, r.stdout + r.stderr)
                    self.assertEqual((d / "stdin").read_bytes(), remote.read_bytes(), "ssh is sent the derived remote")
                    self.assertIn(f"{boot(text)} {want} /pscratch/sd/j/josephrb/dep", (d / "args").read_text())


# ---------------------------------------------------------------------------------------------- 9. the bound files


class T9BoundFilesUntouched(unittest.TestCase):
    def test_every_bound_file_is_at_its_bound_sha256(self):
        got = {f: sha((ND / f).read_bytes()) for f in BOUND}
        self.assertEqual(got, BOUND)

    def test_the_derived_tables_parents_are_bound_files(self):
        self.assertEqual({par for par, _ in DV.DERIVED.values()},
                         {"sbatch_pfb.sh", "pfb_smoke_prep.sh", "fb_pilot_analyze.py", *COPY_PARENTS})
        self.assertTrue(all(par in BOUND or par in COPY_PARENTS for par, _ in DV.DERIVED.values()))
        self.assertEqual({f: sha((ND / f).read_bytes()) for f in COPY_PARENTS}, COPY_PARENTS)
        self.assertEqual(COPY_PARENTS["pfb_copy_remote.py"], DV.PARENT_COPY_REMOTE_SHA256)


# ---------------------------------------------------------------------------------------------- 10. O3


class T10O3(unittest.TestCase):
    def test_a_stub_4_5_0_refuses_and_4_6_0_passes(self):
        self.assertEqual(S.recorded_lightgbm(), "4.6.0")
        with self.assertRaisesRegex(S.Refusal, "O3: LightGBM 4.5.0 is not 4.6.0"):
            S.o3_check("4.5.0")
        rec = S.o3_check("4.6.0")
        self.assertEqual(rec["lightgbm"], "4.6.0")
        self.assertEqual(rec["receipt_sha256"], sha(S.O3_RECEIPT.read_bytes()))

    def test_the_job_refuses_before_the_bound_probe_runs(self):
        called = []
        with um.patch.object(P, "main", lambda argv=None: called.append(argv) or 0):
            self.assertEqual(S.main(["prep", "--edges-out", "/nonexistent", "--"], lightgbm_version="4.5.0"), 5)
            self.assertEqual(called, [])
            with um.patch.dict(sys.modules, {"lightgbm": None}):  # an environment without LightGBM
                self.assertEqual(S.main(["prep", "--edges-out", "/nonexistent", "--"]), 5)
            self.assertEqual(called, [])
            self.assertEqual(S.main(["prep", "--edges-out", "/nonexistent", "--"], lightgbm_version="4.6.0"), 0)
            self.assertEqual(len(called), 1)

    def test_a_receipt_that_did_not_pass_refuses(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "tests_lightgbm.txt"
            p.write_text(S.O3_RECEIPT.read_text().rstrip().rsplit("\n", 1)[0] + "\n# exit 1\n")
            with self.assertRaisesRegex(S.Refusal, "passing"):
                S.recorded_lightgbm(p)


# ---------------------------------------------------------------------------------------------- 11. mutation


class T11Mutation(unittest.TestCase):
    def test_every_spec_test_has_a_mutant_and_every_mutant_names_a_test_here(self):
        sys.path.insert(0, str(HERE))
        import fb_pilot_s_mutation as M
        names = {n for c in (T1Identity, T2PlacementReadsOnlyP, T3ZFromTheFullF, T4RefReference, T5Index, T6ZWitness,
                             T7DStrad, T8Derived, T9BoundFilesUntouched, T10O3, T12CopyDerived) for n in dir(c) if n.startswith("test_")}
        named = {m[4] for m in M.MUTATIONS}
        self.assertLessEqual(named, names, "a mutant names a test that does not exist")
        for c in (T1Identity, T2PlacementReadsOnlyP, T3ZFromTheFullF, T4RefReference, T5Index, T6ZWitness, T7DStrad,
                  T8Derived, T9BoundFilesUntouched, T10O3, T12CopyDerived):
            self.assertTrue(named & {n for n in dir(c) if n.startswith("test_")}, f"{c.__name__} has no mutant")
        self.assertIn("fb_pilot_s_derived.py", M.COPIED_TESTS, "the derived table is copied into the mirror")


if __name__ == "__main__":
    unittest.main()
