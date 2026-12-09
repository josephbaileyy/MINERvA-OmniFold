"""Tests for eavail139_2b_gates.py and uc_readout.py.

``TestRecords`` reads committed records only: the pins, the 24 lane plans against the historical task tables and
``s1_assemble.EXPECT``, and U-A's manifest rows for the seed-42 references and backgrounds. ``TestCommitted``
checks the committed-receipt rule in a temporary git repository. ``TestSynthetic`` builds a synthetic U-C fetch,
receipt and U-A fetch from the REAL committed lane configs (so every weight digest is the configs') and checks that
each rule refuses what it should. ``TestReadout`` does the same for the readout. No fetched product is read.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("eavail139_2b_gates", HERE / "eavail139_2b_gates.py")
g = importlib.util.module_from_spec(spec)
sys.modules["eavail139_2b_gates"] = g
spec.loader.exec_module(g)
spec = importlib.util.spec_from_file_location("uc_readout", HERE / "uc_readout.py")
ro = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ro)
g2a, sa = g.g2a, g.sa
REPO = g.REPO
N = 65856
A1 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"   # binding1 fetch-run2 manifest.txt:3
SHA135 = ("07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f",
          "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955")
BANK = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/bank_v2"
DET = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/bank_detector_v2"
RECEIPT = f"{g.BU}/receipts/fetch-uc-20261210"
FINAL = "2b-admission (G3 175 universes, G5 100 seed products, C-ZERO-SEED 80 pairs)"
try:                              # from the committed configs; the synthetic world is built on them
    LANES = g.plan_lanes(A1)
except g.Refused:                 # a changed record: TestRecords names it, and the worlds fail by name too
    LANES = []
FM = sa.fine_map(REPO / g.DEFINITION)
UNREPORTED = int(np.flatnonzero(FM < 0)[0])     # a fine cell outside every reporting cell
REPORTED = int(np.flatnonzero(FM >= 0)[0])


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(argv, main=None):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = (main or g.main)(argv)
    return rc, buf.getvalue()


def config_weights(path: str) -> dict:
    """{file name: sha256} of a lane config's bank_v2 / bank_detector_v2 verify steps."""
    out = {}
    for s in json.loads(Path(path).read_text())["steps"]:
        if s["kind"] == "verify" and s["path"].endswith(".npy"):
            out[s["path"].rpartition("/")[2]] = s["sha256"]
    return out


def numerics_meta(seed, b, bkg):
    return {"schema": "s5p-numerics/1", "config": "R", "capacity": None, "iters": 5, "estimator_seed": seed,
            "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "random_state": seed}] * 3,
            "refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31, "random_state": seed + 3}},
            "input_npz_sha256": A1, "bkg_dump_sha256": bkg, "construction": "data", "bootstrap_seed": b,
            "jitter_seed": 100 + b, "coords": "float64"}


def pilot_flux(lane, step):
    st = [s for s in json.loads((REPO / g2a.RECORDS[f"config{lane}"][0]).read_text())["steps"]
          if s["name"] == f"rerun-s1_pilot_{step}"][0]
    return g.argv_of(st["argv"], "--flux-universe-file")


def universe_meta(band, idx, bkg, weights, flux):
    det = band in sa.DETECTOR_BANDS
    keys = ("wt", "wr", "bkgw", "denom_nd" if det else "tdw")
    m = {"schema": "s5p-universe/1", "config": "R", "capacity": None, "iters": 5, "estimator_seed": 42,
         "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "random_state": 42}] * 3,
         "refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31, "random_state": 45}},
         "input_npz_sha256": A1, "bkg_dump_sha256": bkg, "bank": BANK, "alignment": {"sentinel_rows": 2801},
         "universe": f"{band}:{idx}", "bank_weight_sha256": {k: weights[f"{band}_{idx}_{k}.npy"] for k in keys},
         "universe_info": {"flux_ratio_mean": 1.0} if band == sa.FLUX else {}}
    m["flux_universe_file"] = flux     # the tool records the lane's --flux-universe-file for every band
    return m


class World:
    """A synthetic U-C fetch + committed receipt and U-A fetch + manifest that pass every check.

    ``mutate(w, stage)`` runs at 'arrays' (before anything is written), 'products' (after the npz files, before the
    manifests and steps.json) and 'after' (once everything is written)."""

    def __init__(self, root: Path):
        self.root = root
        self.uc, self.ua, self.repo = root / "uc", root / "ua", root / "repo"
        self.rec = self.repo / RECEIPT
        self.x = ((np.arange(N) % 97) + 1) / 7.0          # positive, compressible
        rng = np.random.default_rng(7)
        self.bkg = {"bkg_reco": rng.random((50, 5)).astype(np.float32), "bkg_w": rng.random(50),
                    "bkg_nd": rng.random((14, 16, 7, 7, 6))}
        self.bkg_meta = {"schema": "bkg/1", "npz_sha256": A1, "seconds": 1.0, "check": "ok"}
        self.bkg_over, self.bkg_meta_over = {}, {}       # key ('uc'|'ua', lane) -> arrays / meta fields
        self.meta_over, self.x_over = {}, {}             # product rel -> meta fields / xsec_flat
        self.manifest_over, self.manifest_drop, self.manifest_extra, self.size_over = {}, set(), [], {}
        self.header = g.HEADER
        self.steps_over = {}                             # lane -> callable(list of steps.json entries)
        self.rc = "0"
        self.sacct_job = "62999999|eav139_u1c|COMPLETED|0:0|24000|billing=256,cpu=256,mem=487802M,node=1|regular_1|m3246|"
        self.sacct_steps = "62999999|||24000\n62999999.batch|150000000K|0|24000\n62999999.extern|||24001"
        self.seconds = {}                                # lane -> producer step seconds

    def npz(self, base: Path, rel: str, xsec=None, meta=None, **arrays):
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if xsec is not None:
            arrays["xsec_flat"] = self.x_over.get(rel, xsec)
            arrays["shape"] = np.array(sa.s1.fine_shape())
        np.savez_compressed(p, meta=json.dumps({**meta, **self.meta_over.get(rel, {})}), **arrays)
        return digest(p)

    def bkg_file(self, base, key, rel):
        arrs = {**self.bkg, **self.bkg_over.get(key, {})}
        return self.npz(base, rel, meta={**self.bkg_meta, "seconds": float(key[1]), **self.bkg_meta_over.get(key, {})},
                        **arrs)

    def build(self, mutate=None):
        mutate = mutate or (lambda w, s: None)
        mutate(self, "arrays")
        # U-A: backgrounds, the 7 pilot universes (from the real U-A lane configs' digests), the 20 seed-42 rows
        self.ua_bkg = {k: self.bkg_file(self.ua, ("ua", k), f"./out/lane{k}/out/bkg/bkg_dump.npz")
                       for k in g.UA_BKG_LANES}
        for band, idx, lane, step in g2a.PILOT:
            w = config_weights(REPO / g2a.RECORDS[f"config{lane}"][0])
            self.npz(self.ua, f"./out/lane{lane}/out/s1_pilot_{step}/S1_{band}_{idx}.npz", self.x + 1,
                     universe_meta(band, idx, self.ua_bkg[lane], w, pilot_flux(lane, step)))
        for b in g.REPLICAS:
            k, rel = g.ua_ref(b)
            self.npz(self.ua, rel, self.x, numerics_meta(42, b, self.ua_bkg[k]))
        # U-C: per lane, its background and products
        self.uc_bkg = {}
        for lp in LANES:
            k = lp["k"]
            self.uc_bkg[k] = self.bkg_file(self.uc, ("uc", k), lp["bkg"])
            if k in g.PROD_LANES:
                w = config_weights(REPO / g.RECORDS[f"config{k}"][0])
                for (band, idx), rel in zip(lp["items"], lp["products"]):
                    self.npz(self.uc, rel, self.x + 1, universe_meta(band, idx, self.uc_bkg[k], w, lp["flux"]))
            else:
                for (s, b), rel in zip(lp["items"], lp["products"]):
                    self.npz(self.uc, rel, self.x, numerics_meta(s, b, self.uc_bkg[k]))
        mutate(self, "products")
        self.write_records()
        mutate(self, "after")
        return self

    def write_records(self):
        rows = [self.header]
        for p in sorted(self.uc.rglob("*.npz")):
            rel = "./" + str(p.relative_to(self.uc))
            if rel not in self.manifest_drop:
                rows.append(f"{self.manifest_over.get(rel, digest(p))}  {self.size_over.get(rel, p.stat().st_size)}  {rel}")
        rows += self.manifest_extra
        self.rec.mkdir(parents=True, exist_ok=True)
        (self.rec / "npz.manifest.txt").write_text("\n".join(rows) + "\n")
        (self.rec / "rc.txt").write_text(self.rc + "\n")
        (self.rec / "sacct-job.txt").write_text(self.sacct_job + "\n")
        (self.rec / "sacct-steps.txt").write_text(self.sacct_steps + "\n")
        for lp in LANES:
            k = lp["k"]
            log = []
            for s in lp["config"]["steps"]:
                if s["kind"] == "verify":
                    log.append({"step": s["name"], "kind": "verify", "path": s["path"], "sha256": s["sha256"],
                                "expect": s["sha256"], "seconds": 0.5})
            log.append({"step": "rerun-bkg", "kind": "rerun", "rc": 0, "seconds": 50.0,
                        "outputs": {lp["abs"][lp["bkg"]]: digest(self.uc / lp["bkg"])}})
            log.append({"step": lp["step"], "kind": "rerun", "rc": 0,
                        "seconds": self.seconds.get(k, 700.0 * len(lp["products"])),
                        "outputs": {lp["abs"][r]: digest(self.uc / r) for r in lp["products"]}})
            if k in self.steps_over:
                self.steps_over[k](log)
            d = self.rec / f"out/lane{k}/out"
            d.mkdir(parents=True, exist_ok=True)
            (d / "steps.json").write_text(json.dumps(log))
        man = [g.HEADER] + [f"{digest(p)}  {p.stat().st_size}  ./{p.relative_to(self.ua)}"
                            for p in sorted(self.ua.rglob("*.npz"))]
        (self.root / "ua-manifest.txt").write_text("\n".join(man) + "\n")

    def committed(self, rel):
        p = self.repo / rel
        if p.is_symlink() or not p.is_file():
            raise g.Refused(f"{rel} is not tracked")
        return p.read_text()

    @contextlib.contextmanager
    def patched(self):
        recs = {k: (str(REPO / rel), sha) for k, (rel, sha) in g2a.RECORDS.items()}
        recs["manifest"] = (str(self.root / "ua-manifest.txt"), digest(self.root / "ua-manifest.txt"))
        with mock.patch.object(g, "committed", self.committed), mock.patch.dict(g2a.RECORDS, recs):
            yield

    def run(self, receipt=RECEIPT):
        with self.patched():
            return run(["--receipt", receipt, "--fetch", str(self.uc), "--ua-fetch", str(self.ua)])

    def readout(self):
        with self.patched():
            return run(["--receipt", RECEIPT], ro.main)


class TestRecords(unittest.TestCase):
    def test_every_record_matches_its_pin(self):
        self.assertEqual(len(g.RECORDS), 26)
        for name in g.RECORDS:
            g.record(name)

    def test_lane_plans_are_the_historical_task_lines_and_expect(self):
        self.assertEqual([lp["k"] for lp in LANES], list(range(24)))
        uni = [it for lp in LANES[:16] for it in lp["items"]]
        self.assertEqual(len(uni), 168)
        self.assertEqual(len(set(uni) | {(b, i) for b, i, _, _ in g2a.PILOT}), 175)
        self.assertEqual(sum(sa.EXPECT.values()), 175)
        self.assertEqual(sorted(it for lp in LANES[16:] for it in lp["items"]),
                         sorted((s, b) for s in (45, 48, 51, 54) for b in range(1, 21)))
        self.assertEqual(LANES[16]["products"][0], "./out/lane16/out/s1_seed45_0/S1seed45_b1_j101.npz")
        self.assertEqual(LANES[15]["bkg"], "./out/lane15/out/bkg/bkg_dump.npz")

    def test_ua_manifest_lists_the_seed_42_references_and_backgrounds(self):
        man = g2a.fetch_manifest()
        refs = [g.ua_ref(b)[1] for b in g.REPLICAS]
        self.assertEqual(refs[0], "./out/lane0/out/rep0/data_b1_j101.npz")
        self.assertEqual(refs[19], "./out/lane3/out/rep3/data_b20_j120.npz")
        for rel in refs + [f"./out/lane{k}/out/bkg/bkg_dump.npz" for k in g.UA_BKG_LANES]:
            self.assertRegex(man.get(rel, ""), r"^[0-9a-f]{64}$", rel)

    def test_ua_and_uc_backgrounds_are_one_command_on_one_input(self):
        """The background metas can equal U-A lane 4's apart from seconds only if every lane ran the same tool pin
        on the same omnifile and A1 (s5c_dump_bkg.py at fc8d1ee8 records their paths and shas, its code sha, the
        check and seconds; no output path)."""
        def bkg(rel):
            st = [s for s in json.loads((REPO / rel).read_text())["steps"] if s["name"] == "rerun-bkg"]
            self.assertEqual(len(st), 1, rel)
            av = st[0]["argv"]
            return av[av.index("--omnifile") + 1], av[av.index("--npz") + 1], st[0]["tool"].rpartition("/deploy-")[2]
        ua = {bkg(f"{g.BU}/config-ua-lane{k}.json") for k in g.UA_BKG_LANES}
        uc = {bkg(g.RECORDS[f"config{k}"][0]) for k in g.LANES}
        self.assertEqual(len(ua | uc), 1, ua | uc)
        self.assertEqual(next(iter(uc))[2], "fc8d1ee8/nd-unfolding/s5c_dump_bkg.py")

    def test_receipt_pattern(self):
        self.assertTrue(g.RECEIPT_RE.fullmatch(RECEIPT))
        for bad in (RECEIPT + "/", RECEIPT.replace("fetch-uc", "fetch-ua"), "/" + RECEIPT, RECEIPT + "x"):
            self.assertFalse(g.RECEIPT_RE.fullmatch(bad), bad)

    def test_the_two_definition_cells_used_by_the_tests_exist(self):
        self.assertLess(FM[UNREPORTED], 0)
        self.assertGreaterEqual(FM[REPORTED], 0)


class TestCommitted(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="g2b-git-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        git = lambda *a: subprocess.run(["git", "-C", str(self.tmp), *a], check=True, capture_output=True)
        git("init", "-q")
        (self.tmp / "a.txt").write_text("a\n")
        (self.tmp / "t.txt").write_text("t\n")
        os.symlink("a.txt", self.tmp / "l.txt")
        git("add", "a.txt", "t.txt", "l.txt")
        git("-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-q", "-m", "t")
        self.git = git

    def call(self, rel):
        with mock.patch.object(g, "REPO", self.tmp):
            return g.committed(rel)

    def test_a_clean_tracked_file_is_returned(self):
        self.assertEqual(self.call("a.txt"), "a\n")

    def test_an_assume_unchanged_edit_is_refused_and_head_is_what_is_read(self):
        """read r1 MAJOR 3: git diff can be told to look away; the bytes cannot."""
        self.git("update-index", "--assume-unchanged", "t.txt")
        (self.tmp / "t.txt").write_text("0\n")
        r = subprocess.run(["git", "-C", str(self.tmp), "diff", "--quiet", "HEAD", "--", "t.txt"])
        self.assertEqual(r.returncode, 0)            # the old check would have passed
        with self.assertRaisesRegex(g.Refused, "differs from HEAD"):
            self.call("t.txt")

    def test_untracked_modified_staged_and_symlinked_files_are_refused(self):
        (self.tmp / "u.txt").write_text("u\n")
        with self.assertRaisesRegex(g.Refused, "not tracked"):
            self.call("u.txt")
        (self.tmp / "a.txt").write_text("changed\n")
        with self.assertRaisesRegex(g.Refused, "differs from HEAD"):
            self.call("a.txt")
        (self.tmp / "t.txt").write_text("staged\n")
        self.git("add", "t.txt")
        with self.assertRaisesRegex(g.Refused, "differs from HEAD"):
            self.call("t.txt")
        (self.tmp / "n.txt").write_text("new\n")
        self.git("add", "n.txt")                       # tracked in the index, not in HEAD
        with self.assertRaisesRegex(g.Refused, "is not in HEAD"):
            self.call("n.txt")
        with self.assertRaisesRegex(g.Refused, "not a regular file"):
            self.call("l.txt")


class TestSynthetic(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="g2b-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.n = 0

    def world(self, mutate=None):
        self.n += 1
        return World(self.tmp / str(self.n)).build(mutate)

    def stops(self, mutate, needle, receipt=RECEIPT):
        rc, out = self.world(mutate).run(receipt)
        self.assertEqual(rc, 1, out[-2000:])
        self.assertEqual(out.splitlines()[-1], f"STOP {FINAL}")
        self.assertTrue(needle in out, f"{needle!r} not in ...{out[-1500:]}")
        return out

    def refuses_before_any_product(self, mutate, needle, receipt=RECEIPT):
        out = self.stops(mutate, needle, receipt)
        self.assertEqual(len(out.splitlines()), 2, out[-2000:])
        self.assertTrue(out.startswith("REFUSED "), out[:300])
        return out

    def test_a_clean_world_passes_every_check_and_prints_no_value(self):
        w = self.world()
        rc, out = w.run()
        self.assertEqual(rc, 0, out[-3000:])
        lines = out.splitlines()
        self.assertEqual(lines[-1], f"ALL PASS {FINAL}")
        self.assertEqual(len(lines), 31 + 30 * 2 + 7 + 7 + 168 + 20 + 80 + 80 + 1)
        self.assertEqual(sum(l.endswith("_stored_and_flux_file") for l in lines), 7)
        self.assertTrue(all(l.startswith(("PASS ", "ALL PASS ")) for l in lines), out)
        self.assertEqual(sum(l.startswith("PASS zero_seed_") for l in lines), 80)
        self.assertEqual(sum(l.startswith("PASS seed42_ref_") for l in lines), 20)
        self.assertEqual(sum(l.startswith("PASS S1seed") for l in lines), 80)
        self.assertEqual(sum(l.startswith("PASS S1_") and not l.endswith("_file") for l in lines), 175)
        self.assertNotIn(repr(float(w.x[1] + 1))[:6], out)
        self.assertEqual((sa.INPUT_NPZ_SHA256, sa.BKG_SHA256), SHA135)

    # ---- the plan: refused before any product is opened
    def test_a_receipt_outside_the_pattern_is_refused(self):
        self.refuses_before_any_product(None, "is not docs/", receipt=RECEIPT.replace("fetch-uc", "fetch-ua"))

    def test_a_failed_fetch_rc_is_refused(self):
        self.refuses_before_any_product(lambda w, s: s == "arrays" and setattr(w, "rc", "7"), "rc.txt is not 0")

    def test_an_uncommitted_receipt_file_is_refused(self):
        self.refuses_before_any_product(lambda w, s: s == "after" and (w.rec / "npz.manifest.txt").unlink(),
                                        "npz.manifest.txt is not tracked")

    def test_a_missing_seed_product_row_is_refused(self):
        rel = LANES[23]["products"][-1]
        self.refuses_before_any_product(lambda w, s: s == "products" and w.manifest_drop.add(rel),
                                        f"missing ['{rel}']")

    def test_an_extra_manifest_row_is_refused(self):
        extra = "a" * 64 + "  10  ./out/lane3/out/s1_prod_3/S1_Flux_99.npz"
        self.refuses_before_any_product(lambda w, s: s == "products" and w.manifest_extra.append(extra),
                                        "extra ['./out/lane3/out/s1_prod_3/S1_Flux_99.npz']")

    def test_a_malformed_or_duplicated_manifest_row_is_refused(self):
        self.refuses_before_any_product(lambda w, s: s == "products" and w.manifest_extra.append("oops"),
                                        "fetch manifest line")
        rel = LANES[0]["products"][0]
        dup = "b" * 64 + f"  10  {rel}"
        self.refuses_before_any_product(lambda w, s: s == "products" and w.manifest_extra.append(dup),
                                        f"lists {rel} twice")

    def test_a_manifest_sha_that_steps_json_did_not_record_is_refused(self):
        rel = LANES[18]["products"][2]
        self.refuses_before_any_product(lambda w, s: s == "products" and w.manifest_over.update({rel: "c" * 64}),
                                        f"lane 18 {rel}: manifest sha")
        rel = LANES[7]["bkg"]
        self.refuses_before_any_product(lambda w, s: s == "products" and w.manifest_over.update({rel: "c" * 64}),
                                        f"lane 7 {rel}: manifest sha")

    def test_a_failed_rerun_step_is_refused(self):
        def m(w, s):
            if s == "products":
                w.steps_over[5] = lambda log: log[-1].update(rc=1)
        self.refuses_before_any_product(m, "lane 5 rerun-s1_prod_5: steps.json rc 1")

    def test_a_weight_sha_the_lane_did_not_measure_is_refused(self):
        def m(w, s):
            if s == "products":
                w.steps_over[15] = lambda log: log[3].update(sha256="f" * 64)
        self.refuses_before_any_product(m, "lane 15 verify-03: config sha")
        def m2(w, s):
            if s == "products":
                w.steps_over[9] = lambda log: log[1].update(expect="f" * 64)
        self.refuses_before_any_product(m2, "lane 9 verify-01: config sha")

    def test_a_changed_config_or_task_table_is_refused(self):
        w = self.world()
        alt = self.tmp / "config4.json"
        alt.write_text((REPO / g.RECORDS["config4"][0]).read_text() + " ")
        with mock.patch.dict(g.RECORDS, {"config4": (str(alt), g.RECORDS["config4"][1])}):
            rc, out = w.run()
        self.assertEqual(rc, 1)
        self.assertIn("REFUSED record", out)

    def test_a_config_that_is_not_its_task_line_is_refused(self):
        rows = (REPO / g.RECORDS["tasks-prod"][0]).read_text().replace("Flux:1,Flux:2,", "Flux:2,Flux:1,")
        alt = self.tmp / "tasks-prod.tsv"
        alt.write_text(rows)
        with mock.patch.dict(g.RECORDS, {"tasks-prod": (str(alt), digest(alt))}):
            with self.assertRaisesRegex(g.Refused, "config0 rerun-s1_prod_0: universes are not tasks-prod.tsv's"):
                g.plan_lanes(A1)
        alt.write_text("\n".join(rows.splitlines()[:-1]) + "\n")   # 15 production lines
        with mock.patch.dict(g.RECORDS, {"tasks-prod": (str(alt), digest(alt))}):
            with self.assertRaisesRegex(g.Refused, "16 production and 8 seed"):
                g.plan_lanes(A1)
        seed = (REPO / g.RECORDS["tasks-seed"][0]).read_text().replace("--estimator-seed\t51", "--estimator-seed\t57")
        alt.write_text(seed)
        with mock.patch.dict(g.RECORDS, {"tasks-seed": (str(alt), digest(alt))}):
            with self.assertRaisesRegex(g.Refused, "config20 rerun-s1_seed51_0: seed/pairs"):
                g.plan_lanes(A1)

    def test_a_config_not_expecting_a1_is_refused(self):
        with self.assertRaisesRegex(g.Refused, "config0 rerun-s1_prod_0: does not expect A1"):
            g.plan_lanes("e" * 64)

    def test_a_universe_or_seed_set_other_than_declared_is_refused(self):
        w = self.world()
        with mock.patch.dict(sa.EXPECT, {"MaCCQE": 3}):
            rc, out = w.run()
        self.assertEqual(rc, 1)
        self.assertTrue(out.startswith("REFUSED the universes are not s1_assemble.EXPECT's 176"), out[:300])
        with mock.patch.object(g, "SEEDS", (45, 48, 51, 57)):
            rc, out = w.run()
        self.assertTrue(out.startswith("REFUSED the seed products are not seeds (45, 48, 51, 57)"), out[:300])
        with mock.patch.object(g, "REPLICAS", tuple(range(1, 20))):
            rc, out = w.run()
        self.assertTrue(out.startswith("REFUSED the seed products are not seeds"), out[:300])

    # ---- products
    def test_a_product_not_matching_its_manifest_row_or_missing_is_refused(self):
        rel = LANES[20]["products"][4]
        def m(w, s):
            if s == "after":
                np.savez_compressed(w.uc / rel, meta="{}")
        self.stops(m, f"REFUSED {rel}: sha256")
        self.stops(lambda w, s: s == "after" and (w.uc / rel).unlink(), f"REFUSED {rel}: missing")
        ref = g.ua_ref(7)[1]
        self.stops(lambda w, s: s == "after" and (w.ua / ref).unlink(), f"REFUSED {ref}: missing")

    def test_g3_a_universe_with_another_lanes_background_fails(self):
        rel = LANES[3]["products"][2]
        def m3(w, s):   # a lane 3 universe names lane 4's background
            if s == "products":
                meta = json.loads(str(np.load(w.uc / rel)["meta"]))
                meta["bkg_dump_sha256"] = w.uc_bkg[4]
                np.savez_compressed(w.uc / rel, meta=json.dumps(meta), xsec_flat=w.x + 1,
                                    shape=np.array(sa.s1.fine_shape()))
        self.stops(m3, f"FAIL {Path(rel).name}: {Path(rel).name}: input digests")

    def test_g3_a_universe_naming_another_universe_or_a_wrong_weight_fails(self):
        rel = LANES[10]["products"][0]
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({rel: {"universe": "CV2uBY:1"}}),
                   "meta universe 'CV2uBY:1' is not CV2uBY:0")
        rel = LANES[15]["products"][0]
        def m(w, s):
            if s == "arrays":
                w.meta_over[rel] = {"bank_weight_sha256": {"wt": "d" * 64, "wr": "d" * 64, "bkgw": "d" * 64,
                                                           "denom_nd": "d" * 64}}
        self.stops(m, "FAIL S1_GEANT_Neutron_0.npz: S1_GEANT_Neutron_0.npz: weight file GEANT_Neutron_0_")

    def test_g3_negative_or_nonfinite_universes_fail_on_uc_and_on_the_pilot(self):
        rel = LANES[12]["products"][-1]
        y = ((np.arange(N) % 97) + 1) / 7.0 + 1
        y[11] = -1.0
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: y}), f"FAIL {Path(rel).name}: negative entries")
        z = y.copy()
        z[11] = np.inf
        pilot = "./out/lane6/out/s1_pilot_1/S1_Flux_0.npz"
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({pilot: z}), "FAIL S1_Flux_0.npz: non-finite entries")

    def test_g3_a_flux_universe_without_its_flux_fails(self):
        rel = LANES[1]["products"][0]
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({rel: {"flux_universe_file": None}}),
                   "flux_universe_file None is not the lane's")
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({rel: {"universe_info": {}}}),
                   "a Flux universe without its own flux")       # check_universe's own clause, still reached

    def test_g5_each_declared_seed_field_fails_when_wrong(self):
        rel = LANES[19]["products"][3]
        name = Path(rel).name
        for over, needle in (({"bootstrap_seed": 3}, "bootstrap_seed 3 != 14"),
                             ({"jitter_seed": 101}, "jitter_seed 101 != 114"),
                             ({"coords": "float32"}, "coords 'float32' != 'float64'"),
                             ({"construction": "pseudo"}, "construction 'pseudo' != 'data'"),
                             ({"estimator_seed": 42}, "config/capacity/iters/seed"),
                             ({"refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31,
                                                                    "random_state": 45}}}, "refinement (400, 31, 45)"),
                             ({"input_npz_sha256": SHA135[0]}, "input digests"),
                             ({"schema": "s5p-universe/1"}, "schema s5p-universe/1")):
            self.stops(lambda w, s, o=over: s == "arrays" and w.meta_over.update({rel: o}), f"FAIL {name}: {name}: {needle}")

    def test_g5_a_negative_or_nonfinite_seed_product_or_reference_fails(self):
        rel = LANES[23]["products"][9]                # seed 54, b 20
        y = ((np.arange(N) % 97) + 1) / 7.0
        y[3] = -1.0
        out = self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: y}), f"FAIL {Path(rel).name}: negative entries")
        self.assertIn("FAIL zero_seed_s54_b20", out)
        z = y.copy()
        z[3] = np.nan
        ref = g.ua_ref(2)[1]
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({ref: z}),
                   "FAIL seed42_ref_data_b2_j102.npz: non-finite entries")

    def test_g5_a_seed_product_naming_another_lanes_background_fails(self):
        rel = LANES[22]["products"][0]
        def m(w, s):
            if s == "products":
                meta = json.loads(str(np.load(w.uc / rel)["meta"]))
                meta["bkg_dump_sha256"] = w.uc_bkg[23]
                np.savez_compressed(w.uc / rel, meta=json.dumps(meta), xsec_flat=w.x, shape=np.array(sa.s1.fine_shape()))
        self.stops(m, f"FAIL {Path(rel).name}: {Path(rel).name}: input digests")

    def test_g5_a_reference_that_is_not_seed_42_or_its_b_fails(self):
        ref = g.ua_ref(9)[1]
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({ref: numerics_meta(45, 9, "0" * 64)}),
                   "FAIL seed42_ref_data_b9_j109.npz")
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({ref: {"bootstrap_seed": 10}}),
                   "FAIL seed42_ref_data_b9_j109.npz: data_b9_j109.npz: bootstrap_seed 10 != 9")

    def test_zero_seed_fails_on_a_reported_cell(self):
        rel = LANES[21]["products"][5]   # seed 51, b 16
        y = ((np.arange(N) % 97) + 1) / 7.0
        y[REPORTED] *= 2
        out = self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: y}),
                         "FAIL zero_seed_s51_b16: 16-cell vector differs")
        self.assertIn("PASS zero_seed_s45_b16", out)
        self.assertIn(f"PASS {Path(rel).name}", out)    # G5 alone does not see it

    def test_zero_seed_one_ulp_in_a_reported_cell_can_vanish_from_the_cells_and_still_fails(self):
        """Measured while building this gate: one ULP in a reported fine cell left the 16-cell vector bitwise
        equal (the volume-weighted sum rounds it away), so the declared predicate alone would pass it."""
        rel = LANES[21]["products"][5]
        y = ((np.arange(N) % 97) + 1) / 7.0
        y[REPORTED] = np.nextafter(y[REPORTED], 10)
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: y}),
                   "FAIL zero_seed_s51_b16: 16-cell vector equal, the fine xsec_flat differs")

    def test_zero_seed_is_stricter_than_declared_on_an_unreported_cell_and_a_signed_zero(self):
        rel = LANES[17]["products"][0]   # seed 45, b 11
        y = ((np.arange(N) % 97) + 1) / 7.0
        y[UNREPORTED] += 1.0
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: y}),
                   "FAIL zero_seed_s45_b11: 16-cell vector equal, the fine xsec_flat differs")
        ref = g.ua_ref(11)[1]
        def m(w, s):
            if s == "arrays":
                a = w.x.copy()
                a[UNREPORTED] = 0.0
                b = a.copy()
                b[UNREPORTED] = -0.0
                w.x_over.update({ref: a, rel: b})
                for s2 in (48, 51, 54):
                    w.x_over[[r for lp in LANES[16:] for it, r in zip(lp["items"], lp["products"]) if it == (s2, 11)][0]] = a
        out = self.stops(m, "FAIL zero_seed_s45_b11: 16-cell vector equal, the fine xsec_flat differs")
        self.assertIn("PASS zero_seed_s48_b11", out)

    def test_zero_seed_refuses_a_float32_store(self):
        rel = LANES[16]["products"][0]
        y = (((np.arange(N) % 97) + 1) / 7.0).astype(np.float32)
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: y}),
                   "FAIL zero_seed_s45_b1: xsec_flat stored as [('float32', (65856,))")

    # ---- backgrounds
    def test_background_differences_fail_on_uc_and_ua_lanes(self):
        def m(w, s):
            if s == "arrays":
                b = w.bkg["bkg_w"].copy()
                b[0] += 1e-12
                w.bkg_over[("uc", 13)] = {"bkg_w": b}
        self.stops(m, "FAIL bkg_uc_lane13_arrays_equal_ua_lane4")
        def m2(w, s):
            if s == "arrays":
                w.bkg_over[("ua", 2)] = {"bkg_reco": w.bkg["bkg_reco"].astype(np.float64)}
        self.stops(m2, "FAIL bkg_ua_lane2_arrays_equal_ua_lane4")
        def m3(w, s):
            if s == "arrays":
                nd = w.bkg["bkg_nd"].copy()
                nd[1, 2, 3, 4, 5] = -nd[1, 2, 3, 4, 5]
                w.bkg_over[("uc", 23)] = {"bkg_nd": nd}
        self.stops(m3, "FAIL bkg_uc_lane23_arrays_equal_ua_lane4")

    def test_background_meta_other_than_seconds_or_not_from_a1_fails(self):
        self.stops(lambda w, s: s == "arrays" and w.bkg_meta_over.update({("uc", 0): {"check": "x"}}),
                   "FAIL bkg_uc_lane0_meta_equal_ua_lane4_but_seconds")
        self.stops(lambda w, s: s == "arrays" and w.bkg_meta_over.update({("ua", 4): {"npz_sha256": SHA135[0]}}),
                   "FAIL bkg_ua_lane4_made_from_A1")
        self.stops(lambda w, s: s == "arrays" and w.bkg_meta_over.update({("uc", 19): {"npz_sha256": SHA135[0]}}),
                   "FAIL bkg_uc_lane19_made_from_A1")

    def test_a_malformed_product_is_refused_not_a_traceback(self):
        rel = LANES[16]["products"][1]
        def m(w, s):
            if s == "products":
                np.savez_compressed(w.uc / rel, meta="{not json", xsec_flat=w.x)
        out = self.stops(m, "REFUSED JSONDecodeError")
        self.assertNotIn("Traceback", out)

    # ---- read r1 MAJOR 1: the flux file and the stored array
    def test_g3_a_flux_universe_naming_another_flux_file_fails(self):
        rel = LANES[2]["products"][4]
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({rel: {"flux_universe_file": "/wrong.root"}}),
                   f"FAIL {Path(rel).name}: flux_universe_file '/wrong.root' is not the lane's")
        pilot = "./out/lane6/out/s1_pilot_2/S1_Flux_99.npz"
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({pilot: {"flux_universe_file": "/wrong.root"}}),
                   "FAIL S1_Flux_99.npz_stored_and_flux_file: flux_universe_file '/wrong.root'")
        other = LANES[9]["products"][3]             # a model universe naming a flux file other than its lane's
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({other: {"flux_universe_file": "/wrong.root"}}),
                   f"FAIL {Path(other).name}: flux_universe_file")

    def test_g3_and_g5_refuse_complex_or_two_dimensional_stores(self):
        rel = LANES[4]["products"][0]
        y = (((np.arange(N) % 97) + 1) / 7.0 + 1).astype(complex)
        y.imag[:] = np.inf
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: y}),
                   f"FAIL {Path(rel).name}: xsec_flat stored as complex128 (65856,)")
        z = (((np.arange(N) % 97) + 1) / 7.0 + 1).reshape(-1, 2)
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({rel: z}),
                   f"FAIL {Path(rel).name}: xsec_flat stored as float64 (32928, 2)")
        pilot = "./out/lane7/out/s1_pilot_7/S1_GEANT_Neutron_1.npz"
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({pilot: z}),
                   "FAIL S1_GEANT_Neutron_1.npz_stored_and_flux_file: xsec_flat stored as float64 (32928, 2)")
        seed = LANES[18]["products"][0]
        self.stops(lambda w, s: s == "arrays" and w.x_over.update({seed: z - 1}),
                   f"FAIL {Path(seed).name}: xsec_flat stored as float64 (32928, 2)")

    # ---- read r1 MAJOR 2: per-step receipt identity and the manifest's header and byte counts
    def test_merged_renamed_or_widened_steps_json_entries_are_refused(self):
        def merged(log):
            a, b = log[-2], log[-1]
            b["outputs"].update(a["outputs"])
            b["step"] = "wrong producer"
            log.remove(a)
        self.refuses_before_any_product(lambda w, s: s == "products" and w.steps_over.update({0: merged}),
                                        "lane 0: steps.json rerun steps ['wrong producer']")
        def moved(log):                              # the background's output listed under the producer
            log[-1]["outputs"].update(log[-2]["outputs"])
        self.refuses_before_any_product(lambda w, s: s == "products" and w.steps_over.update({11: moved}),
                                        "lane 11 rerun-s1_prod_11: steps.json outputs are not the step's declared")
        def swapped(log):
            log[-2], log[-1] = log[-1], log[-2]
        self.refuses_before_any_product(lambda w, s: s == "products" and w.steps_over.update({20: swapped}),
                                        "lane 20: steps.json rerun steps")

    def test_a_manifest_without_u_as_header_or_with_a_false_byte_count_is_refused(self):
        rel = LANES[0]["products"][0]
        def m(w, s):
            if s == "products":
                w.header = "a" * 64 + f"  10  {rel}"
        self.refuses_before_any_product(m, "fetch manifest header is")
        rel2 = LANES[17]["products"][1]
        out = self.stops(lambda w, s: s == "products" and w.size_over.update({rel2: 0}),
                         f"REFUSED {rel2}: ")
        self.assertIn("bytes, not the manifest's 0", out)

    def test_the_header_is_u_as_and_the_receipt_builders(self):
        self.assertEqual((REPO / g2a.RECORDS["manifest"][0]).read_text().splitlines()[0], g.HEADER)
        spec2 = importlib.util.spec_from_file_location("uc_receipt", HERE / "uc_receipt.py")
        u = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(u)
        self.assertEqual(u.HEADER, g.HEADER)

    # ---- read r1 MINOR 3
    def test_a_short_seed_table_is_refused(self):
        rows = (REPO / g.RECORDS["tasks-seed"][0]).read_text().splitlines()
        alt = self.tmp / "tasks-seed.tsv"
        alt.write_text("\n".join(rows[:-1]) + "\n")
        with mock.patch.dict(g.RECORDS, {"tasks-seed": (str(alt), digest(alt))}):
            with self.assertRaisesRegex(g.Refused, "16 production and 8 seed"):
                g.plan_lanes(A1)

    def test_a_missing_h2_definition_is_refused_not_a_traceback(self):
        w = self.world()
        with mock.patch.object(g, "DEFINITION", "nd-unfolding/pv-ladder/readouts/no-such.json"):
            rc, out = w.run()
        self.assertEqual(rc, 1)
        self.assertIn("REFUSED FileNotFoundError", out)
        self.assertEqual(out.splitlines()[-1], f"STOP {FINAL}")
        with mock.patch.object(sa, "DEFINITION_SHA256", "0" * 64):
            rc, out = w.run()
        self.assertIn("REFUSED SystemExit: H2 definition", out)
        self.assertEqual(out.splitlines()[-1], f"STOP {FINAL}")

    def test_pins_are_restored_after_a_stop(self):
        rel = LANES[16]["products"][1]
        self.stops(lambda w, s: s == "arrays" and w.meta_over.update({rel: {"input_npz_sha256": SHA135[0]}}),
                   "input digests")
        self.assertEqual((sa.INPUT_NPZ_SHA256, sa.BKG_SHA256), SHA135)


class TestReadout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="g2b-ro-"))
        cls.w = World(cls.tmp / "w").build()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def readout(self, **over):
        saved = {k: getattr(self.w, k) for k in over}
        for k, v in over.items():
            setattr(self.w, k, v)
        self.w.write_records()
        try:
            return self.w.readout()
        finally:
            for k, v in saved.items():
                setattr(self.w, k, v)
            self.w.write_records()

    def test_a_job_like_the_prediction_is_within_every_range(self):
        rc, out = self.readout()
        self.assertEqual(rc, 0, out)
        lines = out.splitlines()
        self.assertEqual(len(lines), 9)
        self.assertTrue(all(l.startswith("WITHIN R") for l in lines[:8]), out)
        js = json.loads(lines[-1])
        self.assertEqual(js["node_h"], 24000 / 3600)
        self.assertEqual(js["job"]["batch_maxrss_kb"], 150_000_000)
        self.assertEqual(len(js["lanes"]), 24)
        self.assertAlmostEqual(js["mean_s_per_universe"], 700.0)

    def test_slow_large_or_failed_jobs_read_outside(self):
        rc, out = self.readout(sacct_job="62999999|eav139_u1c|COMPLETED|0:0|43000|billing=256,node=1|r|m|",
                               sacct_steps="62999999.batch|200G|0|43000", seconds={3: 1100.0 * 11, 20: 950.0 * 10})
        self.assertEqual(rc, 0, out)
        for name in ("R2_elapsed_s 43000", "R3_node_h", "R5_batch_maxrss_kb 209715200", "R6_max_lane_mean_s_per_universe 1100.0",
                     "R7_max_lane_mean_s_per_unfold 950.0"):
            self.assertIn(f"OUTSIDE {name}", out)
        self.assertIn("WITHIN R4_node_h_under_cap", out)
        rc, out = self.readout(sacct_job="62999999|eav139_u1c|FAILED|1:0|100|node=1|r|m|")
        self.assertIn("OUTSIDE R1_state 0", out)
        rc, out = self.readout(sacct_job="62999999|eav139_u1c|COMPLETED|0:0|60000|node=1|r|m|")
        self.assertIn("OUTSIDE R4_node_h_under_cap 16.667", out)
        rc, out = self.readout(sacct_job="62999999|eav139_u1c|COMPLETED|0:0|18000|billing=512,node=2|r|m|")
        self.assertIn("OUTSIDE R3_node_h 10.0", out)
        rc, out = self.readout(sacct_job="62999999|eav139_u1c|COMPLETED|0:0|26281|node=1|r|m|")
        self.assertIn("OUTSIDE R2_elapsed_s 26281", out)       # read r1 MINOR 2: 7.30028 rounds to 7.3
        self.assertIn("OUTSIDE R3_node_h 7.3 in", out)
        rc, out = self.readout(seconds={5: 1059.85 * 11})
        self.assertIn("OUTSIDE R6_max_lane_mean_s_per_universe 1059.8 in [0, 1059.8]", out)   # unrounded 1059.85

    def test_malformed_receipts_are_refused(self):
        for over, needle in (({"sacct_job": "62999999|eav139_u1a|COMPLETED|0:0|1|node=1"}, "is not one eav139_u1c row"),
                             ({"sacct_job": "62999999|eav139_u1c|COMPLETED|0:0|x|node=1"}, "no ElapsedRaw"),
                             ({"sacct_steps": "62999999|||1"}, "no single 62999999.batch row"),
                             ({"sacct_steps": "62999999.batch|12345|0|1"}, "has no unit")):
            rc, out = self.readout(**over)
            self.assertEqual(rc, 1, out)
            self.assertIn(needle, out)
        with self.w.patched():
            rc, out = run(["--receipt", "x"], ro.main)
        self.assertEqual(rc, 1)
        self.assertIn("REFUSED --receipt", out)

    def test_a_changed_u_a_step_log_is_refused(self):
        with mock.patch.dict(ro.UA_STEPS_SHA256, {3: "0" * 64}):
            rc, out = self.readout()
        self.assertEqual(rc, 1, out)
        self.assertIn("fetch-ua-20261206/out/lane3/out/steps.json: sha256 is not", out)

    def test_kb_units(self):
        self.assertEqual(ro.kb("163070064K"), 163070064)
        self.assertEqual(ro.kb("2M"), 2048)
        self.assertEqual(ro.kb("1.5G"), 1572864)


if __name__ == "__main__":
    unittest.main()
