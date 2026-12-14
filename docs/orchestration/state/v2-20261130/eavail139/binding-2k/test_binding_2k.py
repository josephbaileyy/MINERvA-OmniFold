#!/usr/bin/env python3
"""Tests for step 2k's prep package: the 139 config generator, the prep job's derivation, its launcher refusals before
any deploy, and C-DEF on the node. Expected values come from records OTHER than the ones the generator reads."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "nd-unfolding" / "pv-ladder"))
import check_def139_inputs as C  # noqa: E402
import make_prep139 as MP  # noqa: E402
import make_pvl_config139 as G  # noqa: E402

ENS = REPO / G.ENS
NEW = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
SLOT_FILES = ["genie_cv_xsec5d_full.npz", "genie_mec_xsec5d_full.npz", "nuwro_cv_xsec5d_full.npz",
              "gibuu_cv_xsec5d_fluxfix.npz"]


def fake_sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def receipt(tmp, products=None, schema="eav139-order3-receipt/2"):
    if products is None:
        products = [f"{NEW}/gen5d_fluxfix/{n}" for n in SLOT_FILES] + [f"{NEW}/gen5d/genie_cv_xsec5d.npz",
                                                                       f"{NEW}/gen5d_fluxfix/genie_cv_xsec5d.npz"]
    p = Path(tmp) / "order3-receipt.json"
    p.write_text(json.dumps({"schema": schema, "tree": "t", "products": [
        {"path": x, "sha256": fake_sha(x), "bytes": 1} for x in products]}))
    return p


def run(fn, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = fn(argv)
    return rc, out.getvalue() + err.getvalue()


class Config(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_slots_equal_independent_records(self):
        cfg = G.build(receipt(self.d))
        r = cfg["rungs"]["L-5D-PV"]
        # A1: the arrays-a 139 table's producer argv (not inputs-139.json, which the generator reads)
        argv = json.loads((ENS / "arrays-a-20261210/tables/arrays-a-universes139.json").read_text())
        s = json.dumps(argv)
        self.assertIn(f'"--expect-npz-sha256", "{r["npz"]["sha256"]}"', s)
        self.assertIn(f'"--npz", "{r["npz"]["path"]}"', s)
        # the dump: U-A's fetch manifest line for lane 4 (not inputs-139.json)
        ua = (REPO / G.UA_MANIFEST).read_text()
        self.assertIn(f'{r["bkg"]["sha256"]}  16017221  ./out/lane4/out/bkg/bkg_dump.npz', ua)
        self.assertEqual(r["bkg"]["path"], "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz")
        # nc.e: the same manifest's central line, and the path BINDING-3 names (O5)
        self.assertIn(f'{r["nc"]["e"]["sha256"]}  95589  ./out/lane4/out/o5/data_b-_j-.npz', ua)
        self.assertEqual(r["nc"]["e"]["path"], "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/o5/data_b-_j-.npz")
        self.assertEqual(list(cfg["rungs"]), ["L-5D-PV"])

    def test_reference_and_vertices_are_receipt_products(self):
        cfg = G.build(receipt(self.d))
        want = {"reference": "genie_cv_xsec5d_full.npz", "genie_mec": "genie_mec_xsec5d_full.npz",
                "nuwro": "nuwro_cv_xsec5d_full.npz", "gibuu": "gibuu_cv_xsec5d_fluxfix.npz"}
        got = {"reference": cfg["reference"], **cfg["vertices"]}
        for k, fn in want.items():
            with self.subTest(slot=k):
                self.assertEqual(got[k]["path"], f"{NEW}/gen5d_fluxfix/{fn}")
                self.assertEqual(got[k]["sha256"], fake_sha(f"{NEW}/gen5d_fluxfix/{fn}"))
                self.assertIn("DEF 139", got[k]["label"])
        base = json.loads((REPO / G.BASE).read_text())
        self.assertEqual(cfg["vertices"]["gibuu"]["pz_max"], base["vertices"]["gibuu"]["pz_max"])
        self.assertNotIn("pz_max", cfg["vertices"]["nuwro"])
        self.assertEqual(cfg["ratio"], base["ratio"])
        self.assertEqual(cfg["pc_vertex"], base["pc_vertex"])
        self.assertEqual(cfg["eavail_definition"], {"name": "139", "mass_pi_pm_gev": 0.13957})

    def test_consumers_find_their_keys(self):
        """pvl_cells.py and pvl_ratios.py read rungs[rung].npz/.nc.e, ratio.stat_max, reference, vertices.*."""
        import pvl_lib
        cfg = G.build(receipt(self.d))
        self.assertIn("L-5D-PV", pvl_lib.RUNGS)
        rc = cfg["rungs"]["L-5D-PV"]
        for spec in (rc["npz"], rc["bkg"], rc["nc"]["e"], cfg["reference"], *cfg["vertices"].values()):
            self.assertRegex(spec["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(spec["path"].startswith("/pscratch/sd/j/josephrb/"))
        float(cfg["ratio"]["stat_max"])

    def test_write_then_check_then_drift(self):
        rp = receipt(self.d)
        out = self.d / "config-139.json"
        self.assertEqual(run(G.main, ["--receipt", str(rp), "--out", str(out)])[0], 0)
        self.assertEqual(run(G.main, ["--receipt", str(rp), "--check", str(out)])[0], 0)
        rc, text = run(G.main, ["--receipt", str(rp), "--out", str(out)])
        self.assertEqual(rc, 2)
        self.assertIn("exists", text)
        out.write_text(out.read_text().replace("L-5D-PV", "L-5D-PW", 1))
        self.assertEqual(run(G.main, ["--receipt", str(rp), "--check", str(out)])[0], 1)

    def test_receipt_refusals(self):
        full = [f"{NEW}/gen5d_fluxfix/{n}" for n in SLOT_FILES]
        cases = {
            "no gen5d_fluxfix product": (full[:-1], "eav139-order3-receipt/2"),
            "schema": (full, "eav139-order3-receipt/1"),
            "roots, not one": (full + ["/pscratch/sd/j/josephrb/eav139-order3-20261216/gen5d/x.npz"],
                               "eav139-order3-receipt/2"),
            "is not under": ([p.replace("eav139-order3-20261215", "eav139-order3-x") for p in full],
                             "eav139-order3-receipt/2"),
        }
        for want, (prods, schema) in cases.items():
            with self.subTest(case=want):
                rc, text = run(G.main, ["--receipt", str(receipt(self.d, prods, schema)),
                                        "--out", str(self.d / "never.json")])
                self.assertEqual(rc, 2, text)
                self.assertIn(want, text)
                self.assertFalse((self.d / "never.json").exists())

    def test_duplicate_and_malformed_products(self):
        p = Path(self.d) / "r.json"
        rows = [{"path": f"{NEW}/gen5d_fluxfix/{n}", "sha256": fake_sha(n)} for n in SLOT_FILES]
        p.write_text(json.dumps({"schema": "eav139-order3-receipt/2", "products": rows + rows[:1]}))
        rc, text = run(G.main, ["--receipt", str(p), "--out", str(self.d / "n.json")])
        self.assertEqual(rc, 2)
        self.assertIn("twice", text)
        rows[0]["sha256"] = "abc"
        p.write_text(json.dumps({"schema": "eav139-order3-receipt/2", "products": rows}))
        rc, text = run(G.main, ["--receipt", str(p), "--out", str(self.d / "n.json")])
        self.assertEqual(rc, 2)
        self.assertIn("no sha256", text)
        p.write_text("not json")
        self.assertEqual(run(G.main, ["--receipt", str(p), "--out", str(self.d / "n.json")])[0], 2)

    def test_central_cross_check_refuses_a_mismatch(self):
        anchor = (REPO / G.ANCHOR).read_text()
        ua = (REPO / G.UA_MANIFEST).read_text()
        self.assertEqual(G.central(anchor, ua)["sha256"][:8], "5beac1b5")
        with self.assertRaises(G.Stop):
            G.central(anchor, ua.replace("5beac1b5", "00000000"))
        with self.assertRaises(G.Stop):
            G.central(anchor.replace("central (139, U-A)", "central (139, U-B)"), ua)


class PrepDerivation(unittest.TestCase):
    def test_committed_launcher_is_the_derivation(self):
        rc, text = run(MP.main, ["--check", str(HERE / "sbatch_pvl_prep139.sh")])
        self.assertEqual(rc, 0, text)

    def test_parent_pin_is_the_live_parent(self):
        self.assertEqual(hashlib.sha256((REPO / MP.PARENT).read_bytes()).hexdigest(), MP.PARENT_SHA256)

    def test_parent_drift_refuses(self):
        with self.assertRaises(MP.Stop):
            MP.derive((REPO / MP.PARENT).read_bytes() + b"\n")

    def test_only_the_table_changes(self):
        parent = (REPO / MP.PARENT).read_text().splitlines()
        child = (HERE / "sbatch_pvl_prep139.sh").read_text().splitlines()
        removed = [ln.strip() for ln in parent if ln not in child]       # anchors are substrings: compare stripped
        added = [ln.strip() for ln in child if ln not in parent]
        olds = {ln.strip() for ln in "".join(o for _, o, _ in MP.EDITS).splitlines()}
        news = {ln.strip() for ln in "".join(n for _, _, n in MP.EDITS).splitlines()}
        self.assertTrue(removed and set(removed) <= olds, sorted(set(removed) - olds))
        self.assertTrue(added and set(added) <= news, sorted(set(added) - news))
        for must in ('--config "$CFG"', "check_def139_inputs.py", "set -- L-5D-PV"):
            self.assertIn(must, "\n".join(child))

    def test_ratios_only(self):
        """E6 (DIR-RULING-2K-RATIOS-ONLY-20261214): the one step loop runs ratios and never cells."""
        child = (HERE / "sbatch_pvl_prep139.sh").read_text().splitlines()
        loops = [ln.split("#")[0].split() for ln in child if ln.strip().startswith("for step in")]
        self.assertEqual(loops, [["for", "step", "in", "ratios;", "do"]])


class LauncherRefusals(unittest.TestCase):
    """Refusals that fire before any deploy is read: failing inputs only, never passing ones."""

    def sh(self, *args):
        with tempfile.TemporaryDirectory() as t:
            p = subprocess.run(["bash", str(HERE / "sbatch_pvl_prep139.sh"), *args], capture_output=True, text=True,
                               cwd=t, env={"PATH": "/usr/bin:/bin", "HOME": t}, timeout=60)
            made = sorted(os.listdir(t))
        return p.returncode, p.stdout + p.stderr, made

    def test_a_rung_list_is_refused(self):
        rc, text, made = self.sh("/nonexistent-zz", "0" * 40, "zz-out", "L-5D-PV")
        self.assertEqual(rc, 2)
        self.assertIn("takes no rung list", text)
        self.assertEqual(made, [])

    def test_a_wrong_deploy_is_refused(self):
        rc, text, made = self.sh("/nonexistent-zz", "0" * 40, "zz-out")
        self.assertEqual(rc, 2)
        self.assertIn("refusing: deploy HEAD", text)
        self.assertEqual(made, [])


class CDef(unittest.TestCase):
    EDGES = [np.array([0.0, 0.2, 0.5]), np.array([1.5, 4.0]), np.array([0.0, 0.1, 0.25]), np.array([0.0, 0.4]),
             np.array([0.0, 1.0])]
    LABEL = ("CVUniverse::GetEAvailableTrue (CVUniverse.h:361-374): gamma +E, pi+- +E-%r, pi0 +E, p +E-%r GeV over "
             "final-state particles")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def pred(self, name, label):
        import f0_ratio139 as F
        p = self.d / name
        with open(p, "wb") as fh:
            np.savez(fh, xsec_flat=np.ones(4), sumw2_flat=np.zeros(4),
                     **{f"edges_{a}": e for a, e in zip(F.AXES, self.EDGES)},
                     shape=np.asarray([len(e) - 1 for e in self.EDGES]),
                     meta_json=np.asarray(json.dumps({"definitions": {"eavail": label}})))
        return {"label": name, "path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

    def cfg(self, **over):
        good = self.LABEL % (0.13957, 0.93827)
        c = {"eavail_definition": {"name": "139"}, "reference": self.pred("ref.npz", good),
             "vertices": {v: self.pred(f"{v}.npz", good) for v in ("genie_mec", "nuwro", "gibuu")}}
        c.update(over)
        p = self.d / "config-139.json"
        p.write_text(json.dumps(c))
        return p

    def test_all_139_passes(self):
        rc, text = run(C.main, ["--config", str(self.cfg())])
        self.assertEqual(rc, 0, text)
        self.assertIn("PASS: 4 predictions", text)

    def test_a_135_vertex_is_refused(self):
        bad = self.pred("nuwro135.npz", self.LABEL % (0.135, 0.93827))
        c = self.cfg()
        d = json.loads(c.read_text())
        d["vertices"]["nuwro"] = bad
        c.write_text(json.dumps(d))
        rc, text = run(C.main, ["--config", str(c)])
        self.assertEqual(rc, 3)
        self.assertIn("m_pi = 0.135", text)

    def test_unlabeled_sha_and_definition_refusals(self):
        c = self.cfg(reference=self.pred("nolabel.npz", "no pion clause here"))
        self.assertEqual(run(C.main, ["--config", str(c)])[0], 3)
        c = self.cfg()
        d = json.loads(c.read_text())
        d["vertices"]["gibuu"]["sha256"] = "0" * 64
        c.write_text(json.dumps(d))
        rc, text = run(C.main, ["--config", str(c)])
        self.assertEqual(rc, 3)
        self.assertIn("sha256", text)
        c = self.cfg(eavail_definition={"name": "135"})
        rc, text = run(C.main, ["--config", str(c)])
        self.assertEqual(rc, 3)
        self.assertIn("not 139", text)


if __name__ == "__main__":
    unittest.main()
