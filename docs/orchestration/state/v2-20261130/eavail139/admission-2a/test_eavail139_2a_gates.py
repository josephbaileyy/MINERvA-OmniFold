"""Tests for eavail139_2a_gates.py.

``TestRecords`` reads the committed records only: the record pins, A1, the fetch manifest's rows, the pilot table
against tasks-pilot.tsv and the U-A lane configs, and the weight maps. ``TestSynthetic`` builds a synthetic fetch,
manifest, configs and steps receipts in a temporary directory and checks that each 139.57 substitution and each
s1 check refuses what it should. No fetched product is read.
"""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g", HERE / "eavail139_2a_gates.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
sa = g.sa
REPO = g.REPO
N = 65856
A1 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"   # binding1 fetch-run2 manifest.txt:3
SHA135 = ("07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f",
          "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955")
BANK = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/bank_v2"
DET = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/bank_detector_v2"


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = g.main(argv)
    return rc, buf.getvalue()


class TestRecords(unittest.TestCase):
    def test_every_record_matches_its_pin(self):
        for name in g.RECORDS:
            g.record(name)

    def test_a1_is_binding_1s_measured_a1(self):
        self.assertEqual(g.a1_sha(), A1)

    def test_fetch_manifest_lists_every_product_the_gate_opens(self):
        man = g.fetch_manifest()
        need = [g.CV, g.CENTRAL, *g.BKG.values()] + [
            f"./out/lane{lane}/out/s1_pilot_{step}/S1_{band}_{idx}.npz" for band, idx, lane, step in g.PILOT]
        self.assertEqual(len(need), 12)
        for rel in need:
            self.assertRegex(man.get(rel, ""), r"^[0-9a-f]{64}$", rel)

    def test_pilot_is_the_135_pilot_and_the_u_a_lane_steps(self):
        rows = (REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/s1/tasks-pilot.tsv"
                ).read_text().splitlines()
        uni = [r.split("\t")[r.split("\t").index("--universes") + 1] for r in rows if r.startswith("s1_pilot_")]
        self.assertEqual(uni[0], "CV")
        self.assertEqual(uni[1:], [f"{b}:{i}" for b, i, _, _ in g.PILOT])
        for band, idx, lane, step in g.PILOT:
            steps = json.loads((REPO / g.RECORDS[f"config{lane}"][0]).read_text())["steps"]
            st = [s for s in steps if s["name"] == f"rerun-s1_pilot_{step}"]
            self.assertEqual(len(st), 1, (lane, step))
            av = st[0]["argv"]
            self.assertEqual(av[av.index("--universes") + 1], f"{band}:{idx}")
            self.assertEqual(av[av.index("--expect-npz-sha256") + 1], A1)
        cv = [s for s in json.loads((REPO / g.RECORDS["config6"][0]).read_text())["steps"]
              if s["name"] == "rerun-s1_pilot_0"]
        self.assertEqual(cv[0]["argv"][cv[0]["argv"].index("--universes") + 1], "CV")

    def test_weight_maps_cover_each_pilot_universes_files(self):
        for band, idx, lane, _ in g.PILOT:
            bank, det = g.weight_maps(lane)
            last = "denom_nd" if band in sa.DETECTOR_BANDS else "tdw"
            for k in ("wt", "wr", "bkgw", last):
                name = f"{band}_{idx}_{k}.npy"
                if band in sa.DETECTOR_BANDS:
                    self.assertRegex(det.get(name, ""), r"^[0-9a-f]{64}$", name)
                else:
                    self.assertRegex(bank.get(f"{BANK}/{name}", ""), r"^[0-9a-f]{64}$", name)


def umeta(band, idx, bkg, weights, cv=False):
    m = {"schema": "s5p-universe/1", "config": "R", "capacity": None, "iters": 5, "estimator_seed": 42,
         "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "random_state": 42}] * 3,
         "refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31, "random_state": 45}},
         "input_npz_sha256": A1, "bkg_dump_sha256": bkg, "bank": BANK, "alignment": {"sentinel_rows": 2801}}
    if cv:
        m.update(universe="CV", bank_weight_sha256={}, universe_info={"cv_control": True})
        return m
    tag = f"{band}_{idx}"
    keys = ("wt", "wr", "bkgw", "denom_nd" if band in sa.DETECTOR_BANDS else "tdw")
    m.update(universe=f"{band}:{idx}", bank_weight_sha256={k: weights[f"{tag}_{k}"] for k in keys},
             universe_info={"flux_ratio_mean": 1.0} if band == sa.FLUX else {})
    if band == sa.FLUX:
        m["flux_universe_file"] = "/x/flux_integral_universes_MEFHC.root"
    return m


class World:
    """A synthetic fetch tree, manifest, configs and steps receipts that pass every check."""

    def __init__(self, root: Path):
        self.root, self.fetch, self.rec = root, root / "fetch", root / "rec"
        self.rec.mkdir(parents=True)
        rng = np.random.default_rng(7)
        self.x = rng.random(N)
        self.bkg = {"bkg_reco": rng.random((50, 5)).astype(np.float32), "bkg_w": rng.random(50),
                    "bkg_nd": rng.random((14, 16, 7, 7, 6))}
        self.bkg_meta = {"schema": "bkg/1", "npz_sha256": A1, "seconds": 1.0, "check": "ok"}
        self.weights = {}
        for band, idx, _, _ in g.PILOT:
            for k in ("wt", "wr", "bkgw", "tdw", "denom_nd"):
                self.weights[f"{band}_{idx}_{k}"] = hashlib.sha256(f"{band}{idx}{k}".encode()).hexdigest()
        self.universe_x = {}
        self.meta_over = {}

    def write(self, rel, **arrays):
        p = self.fetch / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            p.unlink()
        np.savez_compressed(p, **arrays)
        return p

    def build(self, mutate=None):
        """Write everything; ``mutate(self, stage)`` may change state at 'bkg', 'products', 'records' (before the
        manifest is written) and 'after' (once every record is written)."""
        mutate = mutate or (lambda w, s: None)
        mutate(self, "bkg")
        bkg_sha = {}
        for lane, rel in g.BKG.items():
            arrs = copy.deepcopy(self.bkg)
            arrs.update(getattr(self, f"bkg_over{lane}", {}))
            m = {**self.bkg_meta, "seconds": float(lane), **getattr(self, f"bkg_meta_over{lane}", {})}
            bkg_sha[lane] = digest(self.write(rel, meta=json.dumps(m), **arrs))
        self.bkg_sha = bkg_sha
        mutate(self, "products")
        shape = np.array(sa.s1.fine_shape())
        cvm = {**umeta(None, None, bkg_sha[6], self.weights, cv=True), **self.meta_over.get("cv", {})}
        self.write(g.CV, xsec_flat=self.meta_over.get("cv_x", self.x), shape=shape, meta=json.dumps(cvm))
        cm = {k: v for k, v in umeta(None, None, bkg_sha[4], self.weights, cv=True).items()
              if k not in ("universe", "bank_weight_sha256", "universe_info", "bank", "alignment")}
        cm.update({"schema": "s5p-numerics/1", "construction": "data", "bootstrap_seed": None, "jitter_seed": None})
        cm.update(self.meta_over.get("central", {}))
        self.write(g.CENTRAL, xsec_flat=self.x, shape=shape, meta=json.dumps(cm))
        for band, idx, lane, step in g.PILOT:
            m = {**umeta(band, idx, bkg_sha[lane], self.weights), **self.meta_over.get(f"{band}_{idx}", {})}
            self.write(f"./out/lane{lane}/out/s1_pilot_{step}/S1_{band}_{idx}.npz",
                       xsec_flat=self.universe_x.get(f"{band}_{idx}", np.abs(self.x) + 1), shape=shape,
                       meta=json.dumps(m))
        mutate(self, "records")
        lines = ["header"]
        for p in sorted(self.fetch.rglob("*.npz")):
            rel = "./" + str(p.relative_to(self.fetch))
            lines.append(f"{self.manifest_over.get(rel, digest(p)) if hasattr(self, 'manifest_over') else digest(p)}"
                         f"  {p.stat().st_size}  {rel}")
        (self.rec / "npz.manifest.txt").write_text("\n".join(lines) + "\n")
        (self.rec / "b1.txt").write_text(
            f"fetch-run2-20261203/out/bkg_dump.npz\t1\t{SHA135[1]}\n{g.A1_NAME}\t2\t{A1}\n")
        for lane in (6, 7):
            steps, measured = [], []
            for band, idx, ln, _ in g.PILOT:
                if ln != lane or f"{band}_{idx}" in getattr(self, "drop_verify", ()):
                    continue
                det = band in sa.DETECTOR_BANDS
                for k in ("wt", "wr", "bkgw", "denom_nd" if det else "tdw"):
                    path = f"{DET if det else BANK}/{band}_{idx}_{k}.npy"
                    sha = self.weights[f"{band}_{idx}_{k}"]
                    steps.append({"kind": "verify", "name": f"verify-{len(steps):02d}", "path": path, "sha256": sha})
                    measured.append({"step": steps[-1]["name"], "kind": "verify", "path": path, "sha256": sha,
                                     "expect": sha})
            steps.append({"kind": "verify", "name": "verify-cv", "path": f"{BANK}/cv.npz", "sha256": "c" * 64})
            measured.append({"kind": "verify", "path": f"{BANK}/cv.npz", "sha256": "c" * 64, "expect": "c" * 64})
            for s in getattr(self, f"measured_over{lane}", []):
                measured[s[0]].update(s[1])
            (self.rec / f"config{lane}.json").write_text(json.dumps({"steps": steps}))
            (self.rec / f"steps{lane}.json").write_text(json.dumps(measured))
        files = {"manifest": "npz.manifest.txt", "b1": "b1.txt", "config6": "config6.json",
                 "config7": "config7.json", "steps6": "steps6.json", "steps7": "steps7.json"}
        self.records = {k: (str(self.rec / f), digest(self.rec / f)) for k, f in files.items()}
        mutate(self, "after")
        return self

    def run(self):
        with mock.patch.object(g, "REPO", Path("/")), mock.patch.dict(g.RECORDS, self.records):
            return run(["--fetch", str(self.fetch)])


class TestSynthetic(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="g2a-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.n = 0

    def world(self, mutate=None):
        self.n += 1
        return World(self.tmp / str(self.n)).build(mutate)

    def stops(self, mutate, needle):
        rc, out = self.world(mutate).run()
        self.assertEqual(rc, 1, out)
        self.assertIn("STOP 2a-admission", out)
        self.assertIn(needle, out)
        return out

    def test_a_clean_world_passes_every_check_and_prints_no_value(self):
        w = self.world()
        rc, out = w.run()
        self.assertEqual(rc, 0, out)
        lines = out.splitlines()
        self.assertEqual(lines[-1], "ALL PASS 2a-admission (G3 products, G4 cv; G2 deferred)")
        self.assertEqual(len(lines), 3 + 4 + 7 + 1 + 1)   # 3 A1 + 2x2 bkg + 7 universes + cv + final
        self.assertTrue(all(l.startswith(("PASS ", "ALL PASS ")) for l in lines), out)
        self.assertNotIn(repr(float(w.x[0]))[:8], out)

    def test_pins_are_restored_after_the_run_and_after_a_refusal(self):
        self.world().run()
        self.assertEqual((sa.INPUT_NPZ_SHA256, sa.BKG_SHA256), SHA135)
        with self.assertRaises(RuntimeError):
            with g.pins("a" * 64, "b" * 64):
                raise RuntimeError
        self.assertEqual((sa.INPUT_NPZ_SHA256, sa.BKG_SHA256), SHA135)

    def test_cv_differing_by_one_ulp_fails_g4(self):
        def m(w, s):
            if s == "products":
                y = w.x.copy()
                y[123] = np.nextafter(y[123], 2)
                w.meta_over["cv_x"] = y
        self.stops(m, "FAIL cv_control_equals_central_bitwise")

    def test_cv_with_the_135_inputs_fails_its_meta(self):
        self.stops(lambda w, s: s == "products" and w.meta_over.update(cv={"input_npz_sha256": SHA135[0]}),
                   "FAIL cv_control_meta: S1_CV.npz: input digests")

    def test_cv_naming_another_lanes_background_fails_its_meta(self):
        def m(w, s):
            if s == "products":
                w.meta_over["cv"] = {"bkg_dump_sha256": w.bkg_sha[4]}
        self.stops(m, "FAIL cv_control_meta")

    def test_central_with_a_wrong_construction_or_background_fails(self):
        self.stops(lambda w, s: s == "products" and w.meta_over.update(central={"construction": "pseudo"}),
                   "FAIL central_meta")
        def m(w, s):
            if s == "products":
                w.meta_over["central"] = {"bkg_dump_sha256": w.bkg_sha[6]}
        self.stops(m, "FAIL central_meta: data_b-_j-.npz: input digests")

    def test_a_universe_with_the_wrong_lanes_background_fails(self):
        def m(w, s):
            if s == "products":
                w.meta_over["MaCCQE_1"] = {"bkg_dump_sha256": w.bkg_sha[6]}
        self.stops(m, "FAIL S1_MaCCQE_1.npz: S1_MaCCQE_1.npz: input digests")

    def test_a_universe_weight_digest_not_in_the_config_fails(self):
        def m(w, s):
            if s == "products":
                w.meta_over["2p2h_0"] = {"bank_weight_sha256": {**{k: w.weights[f"2p2h_0_{k}"]
                                         for k in ("wt", "wr", "bkgw")}, "tdw": "d" * 64}}
        self.stops(m, "FAIL S1_2p2h_0.npz: S1_2p2h_0.npz: weight file 2p2h_0_tdw.npy")
        def m2(w, s):
            if s == "products":
                d = {k: w.weights[f"GEANT_Neutron_1_{k}"] for k in ("wt", "wr", "bkgw")}
                w.meta_over["GEANT_Neutron_1"] = {"bank_weight_sha256": {**d, "denom_nd": "e" * 64}}
        self.stops(m2, "weight file GEANT_Neutron_1_denom_nd.npy")

    def test_a_flux_universe_without_its_own_flux_and_missing_alignment_fail(self):
        self.stops(lambda w, s: s == "products" and w.meta_over.update(Flux_99={"flux_universe_file": None}),
                   "FAIL S1_Flux_99.npz: S1_Flux_99.npz: a Flux universe without its own flux")
        self.stops(lambda w, s: s == "products" and w.meta_over.update(FrAbs_pi_0={"alignment": {}}),
                   "alignment evidence missing")

    def test_a_negative_or_nonfinite_universe_fails(self):
        def m(w, s):
            if s == "products":
                y = np.abs(w.x) + 1
                y[5] = -1.0
                w.universe_x["Flux_0"] = y
        self.stops(m, "FAIL S1_Flux_0.npz: negative entries")
        def m2(w, s):
            if s == "products":
                y = np.abs(w.x) + 1
                y[5] = np.nan
                w.universe_x["MinosEfficiency_0"] = y
        self.stops(m2, "FAIL S1_MinosEfficiency_0.npz: non-finite entries")

    def test_background_array_value_or_dtype_difference_fails(self):
        def m(w, s):
            if s == "bkg":
                b = w.bkg["bkg_w"].copy()
                b[0] += 1e-12
                w.bkg_over7 = {"bkg_w": b}
        self.stops(m, "FAIL bkg_lane7_arrays_equal_lane4")
        def m2(w, s):
            if s == "bkg":
                w.bkg_over6 = {"bkg_reco": w.bkg["bkg_reco"].astype(np.float64)}   # equal values, other dtype
        self.stops(m2, "FAIL bkg_lane6_arrays_equal_lane4")

    def test_background_meta_other_than_seconds_or_not_from_a1_fails(self):
        self.stops(lambda w, s: s == "bkg" and setattr(w, "bkg_meta_over6", {"check": "other"}),
                   "FAIL bkg_lane6_meta_equal_lane4_but_seconds")
        self.stops(lambda w, s: s == "bkg" and setattr(w, "bkg_meta_over7", {"npz_sha256": SHA135[0]}),
                   "FAIL bkg_lane7_made_from_A1")

    def test_background_bkg_nd_and_signed_zero_differences_fail(self):
        def m(w, s):
            if s == "bkg":
                b = w.bkg["bkg_nd"].copy()
                b[0, 0, 0, 0, 0] += 1.0
                w.bkg_over7 = {"bkg_nd": b}
        self.stops(m, "FAIL bkg_lane7_arrays_equal_lane4")
        def m2(w, s):
            if s == "bkg":
                w.bkg["bkg_w"][3] = 0.0
                b = w.bkg["bkg_w"].copy()
                b[3] = -0.0
                w.bkg_over6 = {"bkg_w": b}
        self.stops(m2, "FAIL bkg_lane6_arrays_equal_lane4")
        def m3(w, s):   # the same bytes read as another dtype
            if s == "bkg":
                w.bkg_over7 = {"bkg_w": w.bkg["bkg_w"].view(np.int64)}
        self.stops(m3, "FAIL bkg_lane7_arrays_equal_lane4")

    def test_central_with_a_bootstrap_seed_fails(self):
        self.stops(lambda w, s: s == "products" and w.meta_over.update(central={"bootstrap_seed": 3}),
                   "FAIL central_meta: data_b-_j-.npz: bootstrap_seed 3 != None")

    def test_a_universe_whose_meta_is_another_universe_fails(self):
        def m(w, s):
            if s == "products":
                w.meta_over["Flux_0"] = umeta("Flux", "99", w.bkg_sha[6], w.weights)
        self.stops(m, "FAIL S1_Flux_0.npz: meta universe 'Flux:99' is not Flux:0")

    def test_a_cv_control_that_is_not_the_flagged_cv_fails(self):
        self.stops(lambda w, s: s == "products" and w.meta_over.update(cv={"universe": "MaRES:0"}),
                   "FAIL cv_control_identity")
        self.stops(lambda w, s: s == "products" and w.meta_over.update(cv={"universe_info": {}}),
                   "FAIL cv_control_identity")

    def test_null_digests_with_no_reference_fail(self):
        def m(w, s):
            if s == "products":
                w.drop_verify = {"2p2h_0"}
                w.meta_over["2p2h_0"] = {"bank_weight_sha256": {k: None for k in ("wt", "wr", "bkgw", "tdw")}}
        self.stops(m, "FAIL S1_2p2h_0.npz: weight file 2p2h_0_")
        def m2(w, s):   # valid digests, but the config no longer lists the files
            if s == "products":
                w.drop_verify = {"2p2h_0"}
        self.stops(m2, "FAIL S1_2p2h_0.npz: weight file 2p2h_0_wt.npy: digest")
        self.stops(m2, "its reference None is missing")

    def test_g4_refuses_a_float32_store_or_a_signed_zero(self):
        def m(w, s):
            if s == "products":
                w.x = w.x.astype(np.float32).astype(np.float64)
                w.meta_over["cv_x"] = w.x.astype(np.float32)
        self.stops(m, "FAIL cv_control_equals_central_bitwise: xsec_flat stored as")
        def m2(w, s):
            if s == "products":
                w.x[9] = 0.0
                y = w.x.copy()
                y[9] = -0.0
                w.meta_over["cv_x"] = y
        self.stops(m2, "FAIL cv_control_equals_central_bitwise: xsec_flat differs")

    def test_a_malformed_record_is_refused_not_a_traceback(self):
        w = self.world()
        (w.rec / "config7.json").write_text("{not json")
        w.records["config7"] = (str(w.rec / "config7.json"), digest(w.rec / "config7.json"))
        rc, out = w.run()
        self.assertEqual(rc, 1)
        self.assertIn("REFUSED JSONDecodeError", out)
        self.assertEqual(out.splitlines()[-1], "STOP 2a-admission (G3 products, G4 cv; G2 deferred)")

    def test_a_product_not_matching_the_manifest_is_refused_before_it_is_opened(self):
        def m(w, s):
            if s == "records":
                w.manifest_over = {g.CV: "0" * 64}
        out = self.stops(m, f"REFUSED {g.CV}: sha256")
        self.assertNotIn("cv_control", out)

    def test_a_missing_or_symlinked_product_is_refused(self):
        def m(w, s):
            if s == "after":
                (w.fetch / g.CENTRAL).unlink()
        self.stops(m, f"REFUSED {g.CENTRAL}: missing")
        def m2(w, s):
            if s == "after":
                p = w.fetch / g.CENTRAL
                tgt = p.with_name("real.npz")
                p.rename(tgt)
                p.symlink_to(tgt)
        self.stops(m2, f"REFUSED {g.CENTRAL}: missing or not a regular file")

    def test_a_changed_record_is_refused(self):
        w = self.world()
        (w.rec / "config7.json").write_text((w.rec / "config7.json").read_text() + " ")
        rc, out = w.run()
        self.assertEqual(rc, 1)
        self.assertIn("REFUSED record", out)

    def test_a_config_sha_the_lane_did_not_measure_is_refused(self):
        def m(w, s):
            if s == "records":
                w.measured_over7 = [(0, {"sha256": "f" * 64})]
        self.stops(m, "REFUSED lane 7 verify-00")
        def m2(w, s):
            if s == "records":
                w.measured_over6 = [(1, {"expect": "f" * 64})]
        self.stops(m2, "REFUSED lane 6 verify-01")

    def test_a1_missing_from_binding_1s_manifest_is_refused(self):
        w = self.world()
        (w.rec / "b1.txt").write_text(f"other\t1\t{A1}\n")
        w.records["b1"] = (str(w.rec / "b1.txt"), digest(w.rec / "b1.txt"))
        rc, out = w.run()
        self.assertEqual(rc, 1)
        self.assertIn("is not in binding 1's manifest", out)


if __name__ == "__main__":
    unittest.main()
