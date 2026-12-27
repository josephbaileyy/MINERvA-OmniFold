"""Tests of v2_without_scaling.py on the made-up version 2 of test_v2_projection.py and the made-up new runs of test_v2_own_weights.py. No real data are read.

The check that counts: the projection program itself, run on the block without the term, never forms W DeltaC_e W^T. Its result must be the one that the
subtraction gives.

    python3 -I -B nd-unfolding/tests/test_v2_without_scaling.py"""
import contextlib
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
import test_v2_own_weights as to  # noqa: E402  (the made-up version 2, its first run, and the new runs)
import v2_without_scaling as mu  # noqa: E402

pj, fv, tp, sha = to.pj, mu.fv, to.tp, to.sha
FULL, NONE = fv.REPORTED_F, fv.WITHOUT_F


def absolute(d, base):
    """The inputs file's paths as absolute ones, so that it can lie in any folder."""
    if isinstance(d, dict):
        return {k: str(base / v) if k in ("path", "weights", "table", "product", "side") and isinstance(v, str) else absolute(v, base) for k, v in d.items()}
    return d


def names(d, at=""):
    """Every key of a JSON document, with its place."""
    return {at + k for k in d} | {x for k, v in d.items() if isinstance(v, dict) for x in names(v, f"{at}{k}/")}


def npz(p):
    with np.load(p, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def result(world, name, doc, C_e, m) -> tuple[Path, str, str]:
    """A made-up accepted result: the block and the product with the term, the product before it, and a run of the projection on that block."""
    folder, f = world.base / name, m.f16
    shutil.rmtree(folder, ignore_errors=True)
    with np.load(world.base / "infl.npz") as z:
        C_PL = z[FULL] - z["C_e_infl"] - m.asm["C_model_abs"] - npz(world.base / "cresp.npz")["C_resp"]
    M = {"C_e": C_e, "C_model_abs": m.asm["C_model_abs"], "C_resp": npz(world.base / "cresp.npz")["C_resp"], "C_PL5D": (C_PL + C_PL.T) / 2}
    M["C_total_plus_C_resp"] = M["C_e"] + M["C_model_abs"] + M["C_resp"]
    M[fv.A.REPORTED] = M["C_total_plus_C_resp"] + M["C_PL5D"]
    cells = [{"cell": c, "box": {x: [i, i + 1] for x in ("pt", "pz", "eavail", "q3", "W")}} for i, c in enumerate(fv.CELLS)]
    was = {"f": f.tolist(), "matrices": {k: v.tolist() for k, v in M.items()}, "cells": cells}
    put = lambda n, raw: (world.m.put(f"{name}/{n}", raw)["sha256"])
    was_sha = put(mu.BEFORE, was)
    VF = C_e + m.dC
    dF = VF - C_e
    blk = {"f": f, "C_e": C_e, "C_e_infl": VF, "DeltaC_e": dF, "C_resp_plus_DeltaC_e": M["C_resp"] + dF, "C_resp_plus_C_PL5D_plus_DeltaC_e": M["C_resp"] + M["C_PL5D"] + dF,
           NONE: M["C_total_plus_C_resp"] + dF, FULL: M[fv.A.REPORTED] + dF}
    block = put(mu.BLOCK + "vf_block.npz", fv.A.npz_bytes(blk))
    rel = lambda a: {k: (np.sqrt(np.diag(v)) / f).tolist() for k, v in a.items() if k != "f"}
    block_json = put(mu.BLOCK + "vf_block.json", {"labels": {"block": "with"}, "npz": {"file": "vf_block.npz", "sha256": block, "keys": list(blk)}, "relative_sigma": rel(blk)})
    mats = {k: {**M, **blk}[k] for k in fv.PRODUCT_MATRICES}
    p = {"f": f, "matrices": mats, "correlation": fv.F.correlation(mats[FULL]), "relative_sigma": {k: np.array(v) for k, v in rel(mats).items()}}
    tables = fv.product_files(p, {"cells": cells})
    product = put(mu.PRODUCT + "fd_data_product_vf.json", {
        "labels": {"what": "w", "covariance": "with the term"}, "cells": cells, "f": f.tolist(), "matrices": {k: v.tolist() for k, v in mats.items()},
        "correlation": p["correlation"].tolist(), "correlation_of": FULL, "relative_sigma": rel(mats),
        "files_sha256": {n: put(mu.PRODUCT + n, t.encode()) for n, t in tables.items()}, "inputs_sha256": {"data_product": was_sha, "block_npz": block, "block_json": block_json}})
    doc = absolute({**doc, "inflation": {"path": f"{name}/{mu.BLOCK}vf_block.npz", "sha256": block}}, world.base)
    rc, said = world.go(doc, f"{name}/projection/projection", name=f"{name}/projection/inputs.json.txt")
    assert rc == 0, said
    return folder, product, sha(folder / mu.PROJ / "controls.json")


class Without(to.Base):
    made_up = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if Without.made_up is None:
            to.Projection.setUpClass()                         # its inputs file, with the new runs
            m = cls.m
            Without.made_up = {"old": result(cls, "accepted-old", m.doc, m.asm["C_e"], m), "own": result(cls, "accepted-own", to.Projection.doc_own, cls.a["C_e"], m)}
            Without.docs = {"old": m.doc, "own": to.Projection.doc_own}
            for k, (folder, product, controls) in Without.made_up.items():
                shutil.rmtree(cls.base / f"less-{k}", ignore_errors=True)
                said = io.StringIO()
                with contextlib.redirect_stdout(said):
                    assert mu.main([str(folder), "--product-sha256", product, "--controls-sha256", controls, "--out", str(cls.base / f"less-{k}")]) == 0
                setattr(Without, f"said_{k}", said.getvalue())

    def each(self):
        for k, (folder, _, _) in self.made_up.items():
            with self.subTest(k):
                yield k, folder, self.base / f"less-{k}"

    def test_the_projection_program_on_the_new_block_gives_the_same(self):
        for k, _, new in self.each():
            doc = absolute({**self.docs[k], "inflation": {"path": f"less-{k}/{mu.BLOCK}vf_block.npz", "sha256": sha(new / mu.BLOCK / "vf_block.npz")}}, self.base)
            shutil.rmtree(self.base / f"direct-{k}", ignore_errors=True)
            rc, said = self.go(doc, f"direct-{k}", name=f"direct-{k}.json")
            self.assertEqual(rc, 0, said)
            a, b = npz(new / mu.PROJ / "projection.npz"), npz(self.base / f"direct-{k}/projection.npz")
            old = npz(self.made_up[k][0] / mu.PROJ / "projection.npz")
            self.assertEqual((list(a), list(old)), (list(b), list(b)))
            for x in a:
                if x.endswith("/V") or x == "C16_total":
                    self.assertLess(pj.scaled_max(a[x], b[x], b[x]), 1e-11, x)
                    self.assertGreater(pj.scaled_max(old[x], b[x], b[x]), 1e-6, x)           # the term was there
                else:
                    self.assertEqual(a[x].tobytes(), old[x].tobytes(), x)                    # values, bins, replicas: untouched
            r, q = (json.loads((x / "projection.json").read_text()) for x in (new / mu.PROJ, self.base / f"direct-{k}"))
            for v in q["views"]:
                self.assertEqual(set(r["views"][v]), set(q["views"][v]))
                for x, y in q["views"][v].items():
                    if x in ("sigma", "correlation", "ratio_to_prior_sigma"):
                        np.testing.assert_allclose(r["views"][v][x], y, rtol=1e-9, atol=1e-11, err_msg=f"{v} {x}")
                    elif x == "neighbours":
                        self.assertEqual(r["views"][v][x]["pairs"], y["pairs"])
                        np.testing.assert_allclose(r["views"][v][x]["correlation"], y["correlation"], rtol=1e-9, atol=1e-11)
                        self.assertAlmostEqual(r["views"][v][x]["median"], y["median"], 10)
                    else:
                        self.assertEqual(r["views"][v][x], y, f"{v} {x}")                    # every other block's share, too
            if k == "own":
                a, b = npz(new / mu.PROJ / "muon_blocks.npz"), npz(self.base / "direct-own/muon_blocks.npz")
                self.assertEqual(list(a), list(b))
                for x in a:
                    self.assertLess(pj.scaled_max(a[x], b[x], b[f"assumed/{x.removeprefix('assumed/').split('/')[0]}/V"]), 1e-11, x)

    def test_the_sixteen_cells(self):
        for _, folder, new in self.each():
            a, old = npz(new / mu.BLOCK / "vf_block.npz"), npz(folder / mu.BLOCK / "vf_block.npz")
            d, was = (json.loads((x / mu.PRODUCT / "fd_data_product_vf.json").read_text()) for x in (new, folder))
            M = {k: np.array(v) for k, v in d["matrices"].items()}
            self.assertEqual((list(a), a["f"].tobytes(), a["C_e"].tobytes()), (list(old), old["f"].tobytes(), old["C_e"].tobytes()))
            self.assertFalse(a["DeltaC_e"].any())
            self.assertEqual(a["C_e_infl"].tobytes(), a["C_e"].tobytes())
            want = M["C_e"] + M["C_model_abs"] + M["C_resp"] + M["C_PL5D"]
            self.assertLess(np.abs(a[FULL] - want).max(), 1e-14 * want.max())
            self.assertLess(np.abs(a[NONE] - want + M["C_PL5D"]).max(), 1e-14 * want.max())
            self.assertLess(np.abs(a["C_resp_plus_C_PL5D_plus_DeltaC_e"] - M["C_resp"] - M["C_PL5D"]).max(), 1e-14 * want.max())
            for k in ("C_model_abs", "C_resp", "C_PL5D", "C_e"):
                self.assertEqual(d["matrices"][k], was["matrices"][k])
            for k in a:
                if k in M:
                    self.assertEqual(a[k].tobytes(), M[k].tobytes())
            self.assertTrue(np.all(np.array(d["relative_sigma"][FULL]) < np.array(was["relative_sigma"][FULL])))
            table = (new / mu.PRODUCT / "fd_data_product_vf_cells.csv").read_text().splitlines()
            self.assertEqual(table[0], (folder / mu.PRODUCT / "fd_data_product_vf_cells.csv").read_text().splitlines()[0])
            self.assertEqual([float(x.split(",")[-1]) for x in table[1:]], d["relative_sigma"][FULL])

    def test_the_same_files_names_and_keys(self):
        for k, folder, new in self.each():
            at = lambda r: {str(p.relative_to(r)) for p in r.rglob("*") if p.is_file()}
            self.assertEqual(at(new) - at(folder), {"without-scaling.json"})
            self.assertEqual(at(folder) - at(new), {mu.BEFORE, "projection/inputs.json.txt"})
            for p in at(new) - {"without-scaling.json"}:
                if p.endswith(".json"):
                    a, b = (json.loads((r / p).read_text()) for r in (new, folder))
                    self.assertEqual(names(a) - names(b), {"labels/without_scaling"} if p.endswith("vf_block.json") else {"without_scaling", "without_scaling/what", "without_scaling/made_from_controls_sha256"} if "controls" in p else set(), p)
                    self.assertEqual(names(b) - names(a), set(), p)
            m = json.loads((new / "without-scaling.json").read_text())
            self.assertEqual(m["outputs_sha256"], {p: sha(new / p) for p in at(new) - {"without-scaling.json"}})
            self.assertEqual(m["made_from_sha256"], {p: sha(folder / p) for p in m["made_from_sha256"]})
            d = json.loads((new / mu.PRODUCT / "fd_data_product_vf.json").read_text())
            self.assertEqual(d["files_sha256"], {p.name: sha(p) for p in (new / mu.PRODUCT).glob("*.csv")})
            self.assertEqual((d["inputs_sha256"]["block_npz"], d["inputs_sha256"]["block_json"]), tuple(sha(new / mu.BLOCK / f"vf_block.{x}") for x in ("npz", "json")))
            said = getattr(self, f"said_{k}").splitlines()
            self.assertEqual((said[-1], {tuple(x.split()) for x in said[:-1]}), ("pass", {(sha(new / p), p) for p in at(new)}))      # names and sums, no value

    def test_the_comparisons_take_it(self):
        for k, _, new in self.each():
            tp.commit(self.base, f"less-{k}")
            _, a = tp.pc.load_projection(new / mu.PROJ, sha(new / mu.PROJ / "controls.json"))
            self.assertEqual(a["M205/V"].tobytes(), npz(new / mu.PROJ / "projection.npz")["M205/V"].tobytes())

    # ------------------------------------------------------------------------------------- what must stop

    def stops(self, why, change, k="own"):
        """A copy of the accepted result with one change. ``change`` gets the folder and may give another pair of sha256."""
        folder, product, controls = self.made_up[k]
        bad = self.base / "changed"
        shutil.rmtree(bad, ignore_errors=True)
        shutil.copytree(folder, bad)
        product, controls = change(bad) or (product, controls)
        with self.assertRaises(SystemExit) as c:
            mu.make(bad, product, controls, self.base / "none")
        self.assertIn(why, str(c.exception))
        self.assertFalse((self.base / "none").exists())
        self.assertEqual([p.name for p in self.base.glob(".v2-without-*")], [])

    def again(self, bad, blk=None, product=None, before=None):
        """The changed block, product or product before the term, with every sum after it made to fit."""
        p = bad / mu.PRODUCT / "fd_data_product_vf.json"
        d = json.loads(p.read_text())
        if before:
            w = json.loads((bad / mu.BEFORE).read_text())
            before(w)
            (bad / mu.BEFORE).write_text(json.dumps(w))
            d["inputs_sha256"]["data_product"] = sha(bad / mu.BEFORE)
        if blk:
            n, j = bad / mu.BLOCK / "vf_block.npz", bad / mu.BLOCK / "vf_block.json"
            a, r = npz(n), json.loads(j.read_text())
            blk(a)
            n.write_bytes(fv.A.npz_bytes(a))
            r["npz"]["sha256"] = sha(n)
            j.write_text(json.dumps(r))
            d["inputs_sha256"].update(block_npz=sha(n), block_json=sha(j))
            d["matrices"].update({k: v.tolist() for k, v in a.items() if k in d["matrices"]})
        if product:
            product(d)
        p.write_text(json.dumps(d))
        return sha(p), self.made_up["own"][2]

    def test_a_file_at_another_sha256(self):
        for name in (mu.PRODUCT + "fd_data_product_vf.json", mu.BLOCK + "vf_block.npz", mu.BLOCK + "vf_block.json", mu.BEFORE, mu.PROJ + "controls.json", mu.PROJ + "projection.npz",
                     mu.PROJ + "projection.json", mu.PROJ + "muon_blocks.npz", "projection/inputs.json.txt"):
            with self.subTest(name):
                self.stops("", lambda bad: (bad / name).write_bytes((bad / name).read_bytes() + b" ") and None)

    def test_the_sixteen_cells_that_do_not_fit(self):
        up = lambda key: lambda a: a.update({key: a[key] * (1 + 1e-9)})
        self.stops("DeltaC_e isn't C_e_infl - C_e", lambda bad: self.again(bad, blk=up("DeltaC_e")))
        for key in mu.SUMS:
            self.stops("not the sum of their parts", lambda bad, key=key: self.again(bad, blk=up(key)))
        self.stops("not the sum of their parts", lambda bad: self.again(bad, before=lambda w: w["matrices"].update({fv.A.REPORTED: (np.array(w["matrices"][fv.A.REPORTED]) * (1 + 1e-9)).tolist()})))
        self.stops("the data product and the block differ", lambda bad: self.again(bad, product=lambda d: d["matrices"].update(DeltaC_e=np.zeros((16, 16)).tolist())))
        # one last digit in the block: every check of the sixteen cells passes, but the projection was made with the first block
        self.stops("the projection was made with another block", lambda bad: self.again(bad, blk=lambda a: a["C_resp_plus_DeltaC_e"].__setitem__((3, 3), np.nextafter(a["C_resp_plus_DeltaC_e"][3, 3], 1))))

    def edit(self, bad, npz_change=None, json_change=None, controls_change=None):
        """The changed projection, with its own sums made to fit."""
        at = bad / mu.PROJ
        c = json.loads((at / "controls.json").read_text())
        if npz_change:
            a = npz(at / "projection.npz")
            npz_change(a)
            (at / "projection.npz").write_bytes(mu.packed(a))
        if json_change:
            d = json.loads((at / "projection.json").read_text())
            json_change(d)
            (at / "projection.json").write_text(json.dumps(d))
        c["outputs_sha256"] = {n: sha(at / n) for n in c["outputs_sha256"]}
        if controls_change:
            controls_change(c)
        (at / "controls.json").write_text(json.dumps(c))
        return self.made_up["own"][1], sha(at / "controls.json")

    def test_a_projection_that_does_not_fit(self):
        def scaled(view, key="inflation"):
            def change(d):
                x = d["views"][view]["sigma_by_block"][key]
                x[0] *= 1 + 1e-6
            return change
        for view in ("M205", "P-W", "TOT"):
            self.stops("diagonal of the term", lambda bad, view=view: self.edit(bad, json_change=scaled(view)))
        self.stops("the blocks' squares", lambda bad: self.edit(bad, json_change=scaled("P-q3", "C_model")))
        self.stops("other bins or values", lambda bad: self.edit(bad, npz_change=lambda a: a.update({"P-W/g": a["P-W/g"] * (1 + 1e-12)})))
        self.stops("other bins or values", lambda bad: self.edit(bad, npz_change=lambda a: a.update({"M205/cells": a["M205/cells"] + 1})))
        self.stops("the sixteen cells in both files", lambda bad: self.edit(bad, npz_change=lambda a: a.update(C16_total=a["C16_total"] * (1 + 1e-8))))
        self.stops("LR without the term", lambda bad: self.edit(bad, npz_change=lambda a: a["LR/V"].__setitem__((0, 1), 0)))
        self.stops("did not all pass", lambda bad: self.edit(bad, controls_change=lambda c: c.update({"pass": False})))
        self.stops("did not all pass", lambda bad: self.edit(bad, controls_change=lambda c: c.update(failed=["7"])))

    def test_an_existing_folder(self):
        with self.assertRaises(SystemExit) as c:
            mu.make(*self.made_up["own"], self.base / "less-own")
        self.assertIn("exists", str(c.exception))


def load_tests(loader, _tests, _pattern):
    return loader.loadTestsFromTestCase(Without)


if __name__ == "__main__":
    unittest.main()
