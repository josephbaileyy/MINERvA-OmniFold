"""The 167 variations with the missed events' own weights in version 2's assembly and projection (v2_own_weights.py), on the made-up version 2 of
test_v2_projection.py: every block by hand, version 2's blocks bit for bit where nothing changes, and each fault that has to stop. No real data are read."""
import contextlib
import copy
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
import test_v2_projection as tp  # noqa: E402  (the made-up version 2 and its first run)
import v2_own_weights as ow  # noqa: E402

pj, ta, va, uc, sa, sha = tp.pj, tp.ta, tp.va, tp.uc, tp.va.sa, tp.sha
SAME = "S1_2p2h_1"                                              # the one variation in which the match changes nothing
HEAD = ["run", "class", "weights_path", "weights_bytes", "weights_sha256", "w_sha256", "own_wt_sha256", "product_sha256", "xsec_sha256", "side_sha256", "added_sha256",
        "push_text_sha256", "max_off_one"]
TRIAL = (ow.REFERENCE, "S1_Flux_0", "S1_MaRES_0")


class Own:
    """The 167 new runs on disk, their two lists, the match's report, and the two inputs files with them."""

    def __init__(self, m):
        self.m, self.b, e = m, m.base, m.e
        rng, self.u, self.none, self.files, self.rows = np.random.default_rng(31), {}, {}, {}, {}
        pt, pz = m.xyz[-300:, 0], m.xyz[-300:, 1]
        self.central = np.histogram2d(pt, pz, bins=[uc.UNION_EDGES[0], uc.UNION_EDGES[1]], weights=m.w[-300:])[0]
        self.events = np.histogram2d(pt, pz, bins=[uc.UNION_EDGES[0], uc.UNION_EDGES[1]])[0].astype(int)
        with tp.mock.patch.dict(ta.NORMALIZATION, data_pot=tp.POT, n_nucleons=tp.NUCLEONS):
            for run in ow.RUNS:
                band, _, i = run.removeprefix("S1_").rpartition("_")
                extra = ta.universe_extra(band, int(i))
                if run != SAME:
                    extra["bank_weight_sha256"]["wt"] = ta.fake(run + " own")
                self.u[run] = e.u[run] if run == SAME else e.u[run] * ta.multiplier(rng, 0.03)
                phi = ta.FLUX_CV * (1 + 0.05 * rng.normal(size=14)) if band == sa.FLUX else ta.FLUX_CV
                self.write(run, self.u[run], ta.product_meta("universe", npz=e.npz, bkg=e.bkg, **extra), extra["bank_weight_sha256"]["wt"],
                           self.central * rng.uniform(0.5, 1.5), phi, int(i) if band == sa.FLUX else -1)
            self.write(ow.REFERENCE, e.u[va.CENTRAL], ta.product_meta("x", npz=e.npz), "", self.central, ta.FLUX_CV, -1)
        self.spec = {"match": self.report(), "before": m.pin(self.b / "out.npz"), "steps": self.lists()}

    def write(self, run, u, meta, wt, none, phi, flux):
        r = ta.write_member(self.b / "own" / run / "product", run, u, meta, "139")
        shutil.move(r["side"], self.b / "own" / run / "record.union.npz")
        self.none[run] = (none, phi)
        self.files[run] = {"run": run, "product_sha256": r["product_sha256"], "weights_sha256": ta.fake(run + " w"), "own_wt_sha256": wt, "flux_universe": flux, "sum": none,
                           "sum_released": self.central if run == ow.REFERENCE else np.zeros((17, 16)), "events": self.events, "edges_pt": uc.UNION_EDGES[0], "edges_pz": uc.UNION_EDGES[1],
                           "flux": phi, "flux_edges_pt": uc.FINE_EDGES[0], "n_nucleons": tp.NUCLEONS, "data_pot": tp.POT, "without": 300}
        self.rows[run] = {**dict.fromkeys(HEAD, "-"), "run": run, "class": "own-weights" if run != ow.REFERENCE else "starting-shape", "weights_sha256": ta.fake(run + " w"),
                          "own_wt_sha256": wt or "-", "product_sha256": r["product_sha256"], "side_sha256": r["side_sha256"], "added_sha256": self.added(run)}

    def added(self, of, **over):
        return sha(tp.put_npz(self.b / "own" / of / "record.added.npz", **{k: np.array(v) for k, v in {**self.files[of], **over}.items()}))

    def report(self, name="match.json", passed=True, **counts):
        n = {run.removeprefix("S1_"): {"missed_weights_changed": 0 if run == SAME else 5} for run in ow.RUNS} | {k: {"missed_weights_changed": v} for k, v in counts.items()}
        return self.m.put(name, {"passed": passed, "sha256": {}, "variations": n})

    def lists(self, rows=None, tag="", **says):
        rows, out = rows or self.rows, []
        for step in ("trial", "all"):
            mine = [r for k, r in rows.items() if (k in TRIAL) == (step == "trial")]
            pin = self.m.put(f"{step}{tag}.tsv", "".join("\t".join(x) + "\n" for x in [HEAD, *([r[h] for h in HEAD] for r in mine)]).encode())
            out.append({"members": pin, "check": self.m.put(f"{step}{tag}.check.json", {"pass": True, "step": step, "runs": len(mine), "members_sha256": pin["sha256"], **says}), "root": "own"})
        return out

    def inputs(self, **over):
        d = copy.deepcopy(self.m.e.doc)
        d["classes"]["universe"]["own_weights"] = {**self.spec, **over}
        return d

    def assemble(self, d, out):
        i = self.m.put(f"{out}-inputs.json", d)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            va.main(["--inputs", str(self.b / f"{out}-inputs.json"), "--expect-inputs-sha256", i["sha256"], "--out", str(self.b / f"{out}.npz")])
        return i, json.loads(said.getvalue())


def by_cov(X, w=None):
    w = np.ones(len(X)) if w is None else w
    Z = X - np.average(X, axis=0, weights=w)
    return np.einsum("i,ij,ik->jk", w / w.sum(), Z, Z)


class Base(tp.World):
    own = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if Base.own is None:
            Base.own = Own(cls.m)
            Base.i, Base.said = cls.own.assemble(cls.own.inputs(), "own16")
        with np.load(cls.base / "own16.npz") as z:
            cls.a = {k: z[k] for k in z.files}

    def stops(self, text, **over):
        with self.assertRaises(SystemExit) as c:
            self.own.assemble(self.own.inputs(**over), "none")
        self.assertIn(text, str(c.exception))
        self.assertFalse((self.base / "none.npz").exists())

    def changed(self, run, **over):
        """The lists with one run's row changed."""
        return self.own.lists({**self.own.rows, run: {**self.own.rows[run], **over}}, tag="-x")


class Assembly(Base):
    def test_the_blocks(self):
        before, a, m = self.m.asm, self.a, self.m
        blocks = json.loads(str(before["meta"]))["blocks"]
        new = [b for b in blocks if ow.made_again(b)]
        self.assertEqual((len(new), len(ow.RUNS)), (34, 167))
        self.assertEqual(set(a), set(before))
        for k in ("f", "C_model_frac", "C_model_abs", *(b for b in blocks if b not in new)):
            self.assertEqual(a[k].tobytes(), before[k].tobytes(), k)
        for b in new:
            band = b.removeprefix("C_band_")
            want = by_cov(np.array([m.cells16(self.own.u[f"S1_{band}_{i}"]) for i in range(sa.EXPECT[band])]), m.e.w if band == sa.FLUX else None)
            np.testing.assert_allclose(a[b], want, rtol=1e-9, atol=1e-13 * np.abs(want).max(), err_msg=b)
            self.assertFalse(np.array_equal(a[b], before[b]), b)
        np.testing.assert_allclose(a["C_e"], sum(a[b] for b in blocks), rtol=1e-13)

    def test_what_it_says(self):
        self.assertEqual(self.said["own_weights"], {"runs": 167, "equal_to_version_2": [SAME]})
        used = json.loads(str(self.a["meta"]))["members_sha256"]
        old = json.loads(str(self.m.asm["meta"]))["members_sha256"]
        self.assertEqual({k for k in used if used[k] != old[k]}, set(ow.RUNS) - {SAME})
        self.assertIn("v2_own_weights.py", json.loads(str(self.a["meta"]))["code_sha256"])

    def test_two_swapped_files(self):
        """All three files of two runs exchanged, with the right sums for the names that they now have."""
        r = self.own.rows
        for a, b in (("S1_Flux_3", "S1_Flux_4"), ("S1_MaRES_0", "S1_MaRES_1")):
            ks = ("product_sha256", "side_sha256", "added_sha256")
            for x, y in ((a, b), (b, a)):
                shutil.copytree(self.base / "own" / y, self.base / "swap" / x)
                shutil.move(self.base / "swap" / x / "product" / f"{y}.npz", self.base / "swap" / x / "product" / f"{x}.npz")
            rows = {**r, a: {**r[a], **{k: r[b][k] for k in ks}}, b: {**r[b], **{k: r[a][k] for k in ks}}}
            for k in ow.RUNS + [ow.REFERENCE]:
                if not (self.base / "swap" / k).exists():
                    (self.base / "swap" / k).symlink_to(self.base / "own" / k)
            steps = [{**s, "root": "swap"} for s in self.own.lists(rows, tag="-s")]
            self.stops(f"{a}: universe '{b[3:-2]}:{b[-1]}'", steps=steps)
            self.stops("weight file wt is not the pinned one", steps=steps)
            shutil.rmtree(self.base / "swap")

    def test_each_name_in_the_added_sums(self):
        for k, v in (("run", "S1_MaRES_1"), ("product_sha256", ta.fake("x")), ("weights_sha256", ta.fake("x")), ("own_wt_sha256", ta.fake("x")), ("flux_universe", 7)):
            s = self.own.added("S1_MaRES_0", **{k: v})
            try:
                self.stops(f"the added sums name another {k}", steps=self.changed("S1_MaRES_0", added_sha256=s))
            finally:
                self.own.added("S1_MaRES_0")
        s = self.own.added("S1_Flux_9", flux_universe=8)
        try:
            self.stops("the added sums name another flux_universe", steps=self.changed("S1_Flux_9", added_sha256=s))
        finally:
            self.own.added("S1_Flux_9")

    def test_the_lists(self):
        self.stops("doesn't say that this list passed", steps=self.own.lists(tag="-f", **{"pass": False}))
        self.stops("doesn't say that this list passed", steps=self.own.lists(tag="-n", runs=3))
        self.stops("doesn't say that this list passed", steps=self.own.lists(tag="-m", members_sha256="0" * 64))
        self.stops("S1_Flux_7 is missing or unknown", steps=self.own.lists({k: r for k, r in self.own.rows.items() if k != "S1_Flux_7"}, tag="-g"))
        self.stops("S1_Flux_7 is missing or unknown", steps=self.changed("S1_Flux_7", **{"class": "old-weights"}))
        self.stops("is in the lists twice", steps=self.own.spec["steps"] + self.own.spec["steps"][:1])
        self.stops("a name or sha256 is malformed", steps=self.changed("S1_Flux_7", added_sha256="-"))
        self.stops("side file", steps=self.changed("S1_Flux_7", side_sha256="0" * 64))

    def test_the_match(self):
        self.stops("the match's report didn't pass", match=self.own.report("m1.json", passed=False))
        self.stops("doesn't count the 167", match=self.own.report("m2.json", Rvp1pi_0=3))
        self.stops("S1_MaRES_1: the match changes 0 of its weights, but its cross section differs", match=self.own.report("m3.json", MaRES_1=0))
        self.stops(f"{SAME}: the match changes 4 of its weights, but its cross section equals", match=self.own.report("m4.json", **{SAME[3:]: 4}))

    def test_version_2s_blocks(self):
        for k in ("f", "C_stat", "C_band_GEANT_Pion", "C_lat_BeamAngleX", "C_model_abs"):
            x = {**self.m.asm, k: self.m.asm[k] * (1 + 2e-16)}
            self.assertFalse(np.array_equal(x[k], self.m.asm[k]))
            tp.put_npz(self.base / "before.npz", **x)
            self.stops(f"{k} should be version 2's", before=self.m.pin(self.base / "before.npz"))

    def test_another_model_block(self):
        """The named new model block is taken, and then only the two blocks and C_total differ. Every other case stops."""
        with np.load(self.base / "cmodel.npz") as z:
            C = z["C_model"] * 1.25
        tp.put_npz(self.base / "cmodel-new.npz", C_model=C, C_abs=C * np.outer(self.m.f16, self.m.f16))
        new, old = ({k: v for k, v in self.m.pin(self.base / n).items() if k in ("path", "sha256")} for n in ("cmodel-new.npz", "cmodel.npz"))

        def made(cmodel, **over):
            d = self.own.inputs(**over)
            d["cmodel"].update(cmodel)
            return self.own.assemble(d, "model16")
        for cmodel, over, text in ((new, {}, "C_model_frac, C_model_abs should be version 2's"), (new, {"model": old}, "isn't the one named as new"), (old, {"model": new}, "isn't the one named as new"),
                                   (old, {"model": old}, "isn't the one named as new")):
            with self.assertRaises(SystemExit) as c:
                made(cmodel, **over)
            self.assertIn(text, str(c.exception))
            self.assertFalse((self.base / "model16.npz").exists())
        x = {**self.m.asm, "C_stat": self.m.asm["C_stat"] * (1 + 2e-16)}                      # the exception is for these two only
        tp.put_npz(self.base / "before.npz", **x)
        with self.assertRaises(SystemExit) as c:
            made(new, model=new, before=self.m.pin(self.base / "before.npz"))
        self.assertIn("C_stat should be version 2's", str(c.exception))
        made(new, model=new)
        (self.base / "model16.npz").unlink()
        (self.base / "model16.json").unlink()
        rounded = C * np.outer(self.m.f16, self.m.f16) * (1 + 4e-16)                          # a builder that multiplies in another order: other last digits, as in the real file
        self.assertFalse(np.array_equal(rounded, C * np.outer(self.m.f16, self.m.f16)))
        tp.put_npz(self.base / "cmodel-rounded.npz", C_model=C, C_abs=rounded)
        last = {k: v for k, v in self.m.pin(self.base / "cmodel-rounded.npz").items() if k in ("path", "sha256")}
        made(last, model=last)
        with np.load(self.base / "model16.npz") as z:
            differ = {k for k in z.files if k != "meta" and z[k].tobytes() != self.a[k].tobytes()}
            self.assertTrue(np.array_equal(z["C_model_frac"], C))
        self.assertEqual(differ, {"C_model_frac", "C_model_abs", "C_total"})

    def test_the_form(self):
        for over in ({"more": 1}, {"steps": []}, {"steps": [{"members": {}, "root": "x"}]}, {"match": {"path": "x"}}):
            self.stops("own_weights", **over)
        d = self.own.inputs()
        d["classes"]["lateral"]["own_weights"] = d["classes"]["universe"]["own_weights"]
        with self.assertRaises(SystemExit):
            self.own.assemble(d, "none")


class Projection(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        m, b, a = cls.m, cls.base, cls.a
        cls.assembly = {"inputs": cls.i, "npz": m.pin(b / "own16.npz")}
        with np.load(b / "infl.npz") as z:
            infl = {k: z[k] for k in z.files}
        infl.update({pj.fv.REPORTED_F: infl[pj.fv.REPORTED_F] - infl["C_e"] + a["C_e"], "C_e": a["C_e"], "C_e_infl": a["C_e"] + m.dC})
        tp.put_npz(b / "infl-own.npz", **infl)
        run = m.put("run-own.json", {**m.run_doc, "source_assembly_sha256": cls.assembly["npz"]["sha256"]})
        per = copy.deepcopy(m.per_doc)
        per["inputs_sha256"]["source_assembly"] = cls.assembly["npz"]["sha256"]
        cls.doc_own = {**m.doc, "assembly": cls.assembly, "cresp": {**m.doc["cresp"], "run": run}, "inflation": m.pin(b / "infl-own.npz"),
                       "run_periods": {**m.doc["run_periods"], "readout": m.put("per-own.json", per)}}
        shutil.rmtree(b / "own-out", ignore_errors=True)
        cls.rc_own, _ = cls.go(cls.doc_own, "own-out", name="own-in.json")
        cls.con = json.loads((b / "own-out/controls.json").read_text())
        cls.p, cls.q, cls.blocks = ({k: z[k] for k in z.files} for z in (np.load(b / f"{x}.npz") for x in ("own-out/projection", "out/projection", "own-out/muon_blocks")))
        cls.r = json.loads((b / "own-out/projection.json").read_text())

    def test_the_controls(self):
        self.assertEqual((self.rc_own, self.con["failed"]), (0, []), self.con["controls"])
        self.assertEqual(self.con["controls"]["8"]["events"], [300, 300])
        self.assertEqual(sorted(self.con["outputs_sha256"]), ["muon_blocks.npz", "projection.json", "projection.npz"])
        self.assertEqual((set(self.p), sorted(p.name for p in (self.base / "out").iterdir())), (set(self.q), ["controls.json", "projection.json", "projection.npz"]))

    def test_the_comparisons_take_it(self):
        """v2_projection_compare.py's reader accepts the eighth control here, asks for it, and refuses it without the muon blocks."""
        tp.commit(self.base, "own-out/controls.json")
        pc, f = tp.pc, self.base / "own-out/controls.json"
        self.assertEqual(sorted(pc.load_projection(self.base / "own-out", sha(f))[0]["controls"]), pc.OWN)
        few = {k: v for k, v in self.con["controls"].items() if k != "8"}
        for change in ({"controls": few}, {"outputs_sha256": {k: v for k, v in self.con["outputs_sha256"].items() if k != "muon_blocks.npz"}}):
            raw = json.dumps({**self.con, **change}).encode()
            with tp.mock.patch.object(pc, "committed", lambda p: raw), self.assertRaises(SystemExit) as c:
                pc.load_projection(self.base / "own-out", pj.sha(raw))
            self.assertIn("controls.json has the controls", str(c.exception))

    def test_the_muon_blocks_by_hand(self):
        """Each variation's value is its events in the union cells plus its own events without a true q3 or W, with its own flux."""
        m, o = self.m, self.own
        for name in pj.MUON:
            keep, total = tp.by_hand(m.e.u[va.CENTRAL], name) > 0, 0
            for band, n in sa.EXPECT.items():
                if band in sa.DETECTOR_BANDS:
                    continue
                X = []
                for i in range(n):
                    none, phi = o.none[f"S1_{band}_{i}"]
                    with_none = np.zeros(tp.SHAPE)
                    with_none[:, :, 0, 0, 0] = none * 1e4 / (phi[uc.parent_pt()][:, None] * tp.NUCLEONS * tp.POT)
                    X.append(tp.by_hand(o.u[f"S1_{band}_{i}"] + with_none / tp.VOL, name)[keep])
                want = np.atleast_2d(by_cov(np.array(X), m.e.w if band == sa.FLUX else None))
                got = self.blocks[f"{name}/C_band_{band}"]
                np.testing.assert_allclose(got, want, rtol=1e-8, atol=1e-10 * want.max(), err_msg=f"{name} {band}")
                np.testing.assert_allclose(self.r["views"][name]["sigma_of_each_block"][f"C_band_{band}"], np.sqrt(np.diag(want)), rtol=1e-8)
                total = total + want
            s = self.p[f"{name}/f"] / self.p[f"{name}/g"]
            h = self.hand_rest(name)
            V = total + h * np.outer(s, s)
            sig = np.sqrt(np.diag(V))
            self.assertLess(np.max(np.abs(self.p[f"{name}/V"] - V) / np.outer(sig, sig)), 1e-9, name)
        self.assertEqual(len(self.blocks), 4 * 35)

    def hand_rest(self, name):
        """The blocks that aren't made again, from the first run's own test."""
        with tp.mock.patch.dict(self.m.e.u, self.own.u):
            h = tp.Measure.hand_blocks(self, name)
        return np.atleast_2d(sum(np.atleast_2d(v) for k, v in h.items() if k not in sa.EXPECT or k in sa.DETECTOR_BANDS))

    def test_the_old_assumption_beside_it(self):
        for name in pj.MUON:
            with tp.mock.patch.dict(self.m.e.u, self.own.u):
                h = np.atleast_2d(sum(np.atleast_2d(v) for v in tp.Measure.hand_blocks(self, name).values()))
            s = self.p[f"{name}/f"] / self.p[f"{name}/g"]
            V = h * np.outer(s, s)
            sig = np.sqrt(np.diag(V))
            self.assertLess(np.max(np.abs(self.blocks[f"assumed/{name}/V"] - V) / np.outer(sig, sig)), 1e-9, name)
            self.assertGreater(np.max(np.abs(self.p[f"{name}/V"] - V) / np.outer(sig, sig)), 1e-6, name)

    def test_the_other_bins_and_the_values(self):
        for k in self.p:
            if k.endswith(("/f", "/g", "/cells", "/prior", "X_stat", "V_stat")):
                np.testing.assert_array_equal(self.p[k], self.q[k], err_msg=k)
        for k, v in self.r["views"].items():
            total = np.sqrt(sum(np.array(x) ** 2 for x in v["sigma_by_block"].values()))
            np.testing.assert_allclose(total, v["sigma"], rtol=1e-10)
        with tp.mock.patch.dict(self.m.e.u, self.own.u):
            for name in ("P-W", "LR"):
                V = sum(np.atleast_2d(b) for b in tp.Measure.hand_blocks(self, name).values())
                np.testing.assert_allclose(self.p[f"{name}/V"], V, rtol=1e-8, atol=1e-10 * V.max())

    def test_control_8(self):
        """The runs' central sums in other units, or another number of events: no value is written."""
        for over in ({"sum_released": self.own.central * 1.001}, {"without": 301}, {"flux": ta.FLUX_CV * 1.01}):
            s = self.own.added(ow.REFERENCE, **over)
            try:
                i, _ = self.own.assemble(self.own.inputs(steps=self.changed(ow.REFERENCE, added_sha256=s)), "eight")
                a = {"inputs": i, "npz": self.m.pin(self.base / "eight.npz")}
                run = self.m.put("run-8.json", {**self.m.run_doc, "source_assembly_sha256": a["npz"]["sha256"]})
                per = copy.deepcopy(self.m.per_doc)
                per["inputs_sha256"]["source_assembly"] = a["npz"]["sha256"]
                doc = {**self.doc_own, "assembly": a, "cresp": {**self.doc_own["cresp"], "run": run},
                       "run_periods": {**self.doc_own["run_periods"], "readout": self.m.put("per-8.json", per)}}
                if "without" in over:
                    self.refused("count different numbers of events", doc)
                else:
                    self.assertGreater(self.fails("8", doc)["max_over_largest"], 1e-4)
            finally:
                self.own.added(ow.REFERENCE)
                for x in ("eight.npz", "eight.json"):
                    (self.base / x).unlink(missing_ok=True)




def load_tests(loader, _tests, _pattern):
    s = unittest.TestSuite()
    s.addTests(loader.loadTestsFromTestCase(Assembly))
    s.addTests(loader.loadTestsFromTestCase(Projection))
    return s


if __name__ == "__main__":
    unittest.main()
