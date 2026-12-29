"""Controls for the version-2 assembly (v2_union_cells, v2_s1_assemble; FORMAT.md of v2-assembly-20261222), on synthetic
members only: the union grid and its parents, the binning as a parameter, each member check, the member sets, and an
end-to-end assembly compared with version 1's own ``s1_assemble.main`` on the same products and with a recomputation by
hand on a 2D projection. No real data are read."""
import copy
import hashlib
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
import s1_assemble as sa  # noqa: E402
import v2_s1_assemble as va  # noqa: E402
import v2_union_cells as uc  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
DEFINITION = REPO / "nd-unfolding/pv-ladder/readouts/h2_definition.json"
PACKAGE = REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                  "v2-assembly-20261222")
RECORD = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-run-20261211/"
          "fetch-20261211T074107Z/s.out")
FINE_MAP = "930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c"
BANK_DIR, DET_DIR = "bank_v2", "bank_detector_v2"
PUB_PT = [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]
PZ = list(map(float, uc.UNION_EDGES[1]))


def sha(raw) -> str:
    return hashlib.sha256(raw if isinstance(raw, bytes) else Path(raw).read_bytes()).hexdigest()


def fake(text: str) -> str:
    return sha(text.encode())


def pin(path: Path, base: Path) -> dict:
    return {"path": str(path.relative_to(base)), "sha256": sha(path)}


def raises(case, text, fn, *a, **k):
    with case.assertRaises(SystemExit) as cm:
        fn(*a, **k)
    case.assertIn(text, str(cm.exception))


def fine_of(u: np.ndarray) -> np.ndarray:
    """The fine density a union density re-sums to, by an explicit loop over the pT slivers."""
    hist = u * np.diff(uc.UNION_EDGES[0]).reshape(-1, 1, 1, 1, 1)
    out = np.zeros(uc.FINE_SHAPE)
    for k in range(uc.UNION_SHAPE[0]):
        centre = (uc.UNION_EDGES[0][k] + uc.UNION_EDGES[0][k + 1]) / 2
        out[int(np.digitize(centre, uc.FINE_EDGES[0])) - 1] += hist[k]
    return (out / np.diff(uc.FINE_EDGES[0]).reshape(-1, 1, 1, 1, 1)).ravel()


def base_union() -> np.ndarray:
    """A positive density that differs in every union cell, slivers included, with some empty fine cells."""
    u = 1.0 + (np.arange(uc.N_UNION) * 7919 % 101) / 101.0
    u = u.reshape(uc.UNION_SHAPE)
    u[:, 3, 2, 1, 4] = 0.0
    return u * 1e-39


def product_meta(klass, seed=42, npz="0" * 64, bkg="1" * 64, b=None, **extra) -> dict:
    m = {"schema": "s5p-universe/1" if klass == "universe" else "s5p-numerics/1", "config": "R", "capacity": None,
         "iters": 5, "estimator_seed": seed,
         "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "random_state": seed}] * 3,
         "refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31, "random_state": seed + 3},
                        "seconds": 1.5},
         "input_npz_sha256": npz, "bkg_dump_sha256": bkg, "slurm_job": "1"}
    if klass != "universe":
        m.update(construction="data", bootstrap_seed=b, jitter_seed=None if b is None else 100 + b,
                 coords="float32" if b is None else "float64")
    m.update(extra)
    return m


def weight_sha(tag, k):
    return fake(f"{tag}_{k}")


def universe_extra(band, i):
    detector = band in sa.DETECTOR_BANDS
    keys = ("wt", "wr", "bkgw", "denom_nd" if detector else "tdw")
    out = {"universe": f"{band}:{i}", "bank": "/bank", "alignment": {"sentinel_rows": 2801},
           "bank_weight_sha256": {k: weight_sha(f"{band}_{i}", k) for k in keys}, "universe_info": {}}
    if band == sa.FLUX:
        out.update(flux_universe_file="f.root", universe_info={"flux_ratio_mean": 1.0})
    return out


FLUX_CV = np.linspace(1.0, 2.0, 14)
NORMALIZATION = {"flux_cv_dtype": "<f8", "flux_cv_shape": [14], "flux_cv_sha256": sha(FLUX_CV.astype("<f8").tobytes())}


def write_member(d: Path, stem: str, u: np.ndarray, meta: dict, definition="135", side_meta=None) -> dict:
    """The two files of a member, as ensemble_data writes them; returns its manifest cells."""
    (d / "ensemble-union").mkdir(parents=True, exist_ok=True)
    arrays = {"xsec_flat": fine_of(u), "shape": np.array(uc.FINE_SHAPE), "meta": np.array(json.dumps(meta))}
    p, s = d / f"{stem}.npz", d / "ensemble-union" / f"{stem}.union.npz"
    np.savez(p, **arrays)
    sm = {"schema": "ensemble-union/1", "definition": definition, "normalization": NORMALIZATION,
          "product_identity_sha256": uc.common.product_identity_sha256(arrays), **(side_meta or {})}
    np.savez(s, **{f"union_edges_{i}": e for i, e in enumerate(uc.UNION_EDGES)}, union_xsec=u, meta=np.array(json.dumps(sm)))
    return {"product": p, "side": s, "product_sha256": sha(p), "side_sha256": sha(s)}


def manifest_text(rows: dict, root: Path) -> str:
    out = [va.MANIFEST_HEADER, "\t".join(va.MANIFEST_COLUMNS)]
    for stem, r in rows.items():
        if r["product"].name != f"{stem}.npz":                # another member's file under this member's name
            alias = root / "alias" / f"{stem}.npz"
            alias.parent.mkdir(exist_ok=True)
            shutil.copy(r["product"], alias)
            r = {**r, "product": alias}
        c = {**{k: "-" for k in va.MANIFEST_COLUMNS}, "member": f"{stem}.npz", "product": str(r["product"].relative_to(root)),
             "reference_sha256": fake(stem), "attempt": "a1", "done": "a1/DONE.json", "done_sha256": fake("done"),
             "side": str(r["side"].relative_to(root)), "product_sha256": r["product_sha256"], "side_sha256": r["side_sha256"]}
        out.append("\t".join(c[k] for k in va.MANIFEST_COLUMNS))
    return "\n".join(out) + "\n"


ROSTER_CLASS = {"stat": "C_stat set A", "seed": "C_seed", "universe": "universes", "lateral": "laterals"}   # the frozen words


def roster_text(klass, stems, definition="135") -> str:
    return "\n".join([va.ROSTER_HEADER, "\t".join(va.ROSTER_COLUMNS)]
                     + ["\t".join((definition, ROSTER_CLASS[klass], "w", s, fake(s))) for s in stems]) + "\n"


def report_text(manifest_sha, complete=True, repeat=True) -> str:
    return json.dumps({"schema": "ensemble-class-verify/1", "manifest": {"sha256": manifest_sha},
                       "C-COMPLETE": {"pass": complete}, "C-REPEAT": {"pass": repeat}})


class Grid(unittest.TestCase):
    def test_the_union_grid_and_its_parents(self):
        self.assertEqual((uc.UNION_SHAPE, uc.N_UNION, uc.N_FINE), ((17, 16, 7, 7, 6), 79968, 65856))
        self.assertEqual(uc.parent_pt().tolist(), [0, 1, 1, 2, 3, 3, 4, 5, 6, 6, 7, 8, 9, 10, 11, 12, 13])
        par = uc.parent_fine()
        self.assertEqual(sorted(set(par)), list(range(uc.N_FINE)))
        vol = np.bincount(par, weights=uc.union_volume(), minlength=uc.N_FINE)
        np.testing.assert_allclose(vol, sa.s1.fine_volume(), rtol=1e-12)
        self.assertEqual(uc.union_pt_index().reshape(uc.UNION_SHAPE)[:, 0, 0, 0, 0].tolist(), uc.parent_pt().tolist())

    def test_the_16_cells_are_version_1s(self):
        b = uc.cells16("cells16", DEFINITION.read_bytes(), FINE_MAP)
        np.testing.assert_array_equal(b.cell_of_union, sa.fine_map(DEFINITION)[uc.parent_fine()])
        u = base_union()
        np.testing.assert_allclose(b.project(u), sa.functional_matrix(sa.fine_map(DEFINITION)) @ fine_of(u), rtol=1e-13)
        self.assertEqual(b.labels[15], "R15")

    def test_the_16_cells_refuse_another_map(self):
        d = json.loads(DEFINITION.read_text())
        raises(self, "fine map sha256", uc.cells16, "c", DEFINITION.read_bytes(), "0" * 64)
        d["h2_to_reporting_cell"][0], d["h2_to_reporting_cell"][3] = 1, 0
        raises(self, "fine map sha256", uc.cells16, "c", json.dumps(d).encode(), FINE_MAP)
        d["h2_to_reporting_cell"] = [0] * 32
        raises(self, "R00-R15", uc.cells16, "c", json.dumps(d).encode(), FINE_MAP)

    def test_a_grid_projects_by_hand(self):
        u = base_union()
        vol = np.ones(uc.UNION_SHAPE)
        for k, e in enumerate(uc.UNION_EDGES):
            vol = vol * np.diff(e).reshape([-1 if i == k else 1 for i in range(5)])
        b = uc.grid("pub", {"pt": PUB_PT, "pz": PZ}, "density")
        self.assertEqual(b.n, 14 * 16)
        got = b.project(u).reshape(14, 16)
        # published bin 0.075-0.15 is union bin 2 alone; 0-0.075 is union bins 0 and 1
        flat = (u * vol).sum(axis=(2, 3, 4))
        dz = np.diff(PZ)
        np.testing.assert_allclose(got[1], flat[2] / (0.075 * dz), rtol=1e-12)
        np.testing.assert_allclose(got[0], (flat[0] + flat[1]) / (0.075 * dz), rtol=1e-12)
        np.testing.assert_allclose(got[13], flat[16] / (2.0 * dz), rtol=1e-12)
        np.testing.assert_allclose(got, uc.common.project_pt_pz(u, uc.UNION_EDGES, PUB_PT), rtol=1e-12)
        whole = uc.grid("i", {"pt": PUB_PT, "pz": PZ}, "integral").project(u)
        self.assertAlmostEqual(whole.sum() / (u * vol).sum(), 1.0, places=12)

    def test_a_grid_of_two_axes_and_a_partial_range(self):
        u = base_union()
        b = uc.grid("w", {"W": [1.1, 1.8, 3.0], "eavail": [0.0, 0.8]}, "integral")
        H = u * uc.union_volume().reshape(uc.UNION_SHAPE)
        want = [H[:, :, :4, :, 1:3].sum(), H[:, :, :4, :, 3:5].sum()]
        np.testing.assert_allclose(b.project(u), want, rtol=1e-12)
        self.assertEqual(b.labels, ["eavail0/W0", "eavail0/W1"])
        self.assertEqual(int((b.cell_of_union < 0).sum()), uc.N_UNION - 17 * 16 * 4 * 7 * 4)

    def test_a_grid_refuses_other_edges(self):
        raises(self, "not increasing union edges", uc.grid, "g", {"pt": [0.0, 0.08, 4.5]}, "density")
        raises(self, "not increasing union edges", uc.grid, "g", {"pt": [0.4, 0.15]}, "density")
        raises(self, "edges must name", uc.grid, "g", {"q0": [0.0, 1.0]}, "density")
        raises(self, "a density names no axis", uc.grid, "g", {}, "density")
        raises(self, "at least two numbers", uc.grid, "g", {"pt": [0.0]}, "density")
        raises(self, "density or integral", uc.grid, "g", {"pt": [0.0, 4.5]}, "mean")

    def test_kept_cells_keep_their_values_and_order(self):
        u, edges = base_union(), {"pt": PUB_PT, "pz": PZ}
        keep = [c for c in range(224) if c % 16 < 15 or c < 100]
        for value in ("density", "integral"):
            whole, some = uc.grid("a", edges, value), uc.grid("b", edges, value, keep)
            self.assertEqual(some.n, len(keep))
            np.testing.assert_array_equal(some.project(u), whole.project(u)[keep])
            np.testing.assert_array_equal(some.divisor, whole.divisor[keep])
            self.assertEqual(some.labels, [whole.labels[c] for c in keep])
        self.assertEqual(int((some.cell_of_union >= 0).sum()), int(np.isin(whole.cell_of_union, keep).sum()))

    def test_a_restricted_sum(self):
        """The pT, p-parallel and total sums over some (pT, p-parallel) bins equal the sums of those bins; a cut on an axis
        that is not shown takes its cells out of the sum and leaves the divisor alone."""
        u, edges = base_union(), {"pt": PUB_PT, "pz": PZ}
        keep = [c for c in range(224) if (7 * c) % 11 not in (0, 3)]
        bins = np.zeros(224)
        bins[keep] = uc.grid("m", edges, "integral", keep).project(u)
        cut = {"edges": edges, "keep": keep}
        for axes, want in (({"pt": PUB_PT}, bins.reshape(14, 16).sum(axis=1)), ({"pz": PZ}, bins.reshape(14, 16).sum(axis=0)),
                           ({}, [bins.sum()])):
            np.testing.assert_allclose(uc.grid("r", axes, "integral", None, cut).project(u), want, rtol=1e-12)
        self.assertEqual(uc.grid("t", {}, "integral").labels, ["all"])
        H = u * uc.union_volume().reshape(uc.UNION_SHAPE)
        low = uc.grid("lr", {"q3": [0.4, 0.6, 1.2], "eavail": [0.0, 0.4]}, "density", None, {"edges": {"pz": [1.5, 20.0]}})
        want = [H[:, :14, :3, 2].sum() / (0.4 * 0.2), H[:, :14, :3, 3:5].sum() / (0.4 * 0.6)]
        np.testing.assert_allclose(low.project(u), want, rtol=1e-12)
        self.assertEqual(low.labels, ["eavail0/q30", "eavail0/q31"])

    def test_a_kept_list_is_exact(self):
        e = {"pt": [0.0, 0.7, 4.5]}
        for bad in ([], [1, 0], [0, 0], [2], [-1], [True], [0.0], "0", {"0": 1}):
            raises(self, "not an increasing list", uc.grid, "g", e, "integral", bad)
            raises(self, "restrict's keep", uc.grid, "g", e, "integral", None, {"edges": e, "keep": bad})
        raises(self, "restrict names no axis", uc.grid, "g", e, "integral", None, {"edges": {}})
        raises(self, "restrict must name", uc.grid, "g", e, "integral", None, {"edges": {"q0": [0.0, 1.0]}})
        raises(self, "an output cell holds no union cell", uc.grid, "g", e, "integral", None, {"edges": {"pt": [0.0, 0.7]}})


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v2-s1-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def put(self, name, text) -> Path:
        p = self.tmp / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else text.encode())
        return p


class BinningFile(Tmp):
    def load(self, doc):
        p = self.put("b.json", json.dumps(doc))
        return uc.load_binning(pin(p, self.tmp), self.tmp, DEFINITION.read_bytes(), FINE_MAP)

    def test_the_committed_16_cell_file(self):
        p = PACKAGE / "binning-cells16.json"
        b = uc.load_binning(pin(p, PACKAGE), PACKAGE, DEFINITION.read_bytes(), FINE_MAP)
        self.assertEqual((b.kind, b.n), ("h2-cells", 16))

    def test_no_projection_without_its_committed_declaration(self):
        committed = REPO / "docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md"
        self.assertEqual(uc.ACCEPTED_DECLARATIONS, {sha(committed): uc.v2_proj_binnings()})
        decl = self.put("D.md", "declared")
        doc = {"schema": "v2-binning/1", "name": "2d", "kind": "grid", "edges": {"pt": PUB_PT, "pz": PZ},
               "value": "density", "declaration": pin(decl, self.tmp)}
        raises(self, "no accepted declaration", self.load, doc)
        muon = {"edges": doc["edges"], "keep": [0, 5]}
        listed = {"2d": {"edges": doc["edges"], "value": "density", "restrict": None, "reported": None},
                  "three": {"edges": doc["edges"], "value": "density", "restrict": None, "reported": [0, 5, 223]},
                  "cut": {"edges": doc["edges"], "value": "density", "restrict": muon, "reported": [0, 5]},
                  "one": {"edges": {}, "value": "integral", "restrict": muon, "reported": None}}
        with mock.patch.object(uc, "ACCEPTED_DECLARATIONS", {sha(decl): listed}):
            self.assertEqual(self.load(doc).n, 224)
            self.assertEqual(self.load({**doc, "name": "three", "keep": [0, 5, 223]}).labels,
                             ["pt0/pz0", "pt0/pz5", "pt13/pz15"])
            self.assertEqual(self.load({**doc, "name": "cut", "keep": [0, 5], "restrict": muon}).n, 2)
            one = self.load({**doc, "name": "one", "edges": {}, "value": "integral", "restrict": muon})
            self.assertEqual(int((one.cell_of_union == 0).sum()), 2 * 2 * 7 * 7 * 6)    # published pT bin 0 is two union bins
            raises(self, "restrict is not an object", self.load, {**doc, "restrict": [1]})
            raises(self, "restrict has keys", self.load, {**doc, "restrict": {**muon, "value": "integral"}})
            raises(self, "keep or empty is null", self.load, {**doc, "keep": None})
            raises(self, "keep or empty is null", self.load, {**doc, "empty": None})
            raises(self, "keep or empty is null", self.load, {**doc, "restrict": {**muon, "keep": None}})
            raises(self, "has keys", self.load, {**doc, "boxes": []})
            decl.write_text("changed")
            raises(self, "the binning's declaration", self.load, doc)

    def declared(self, which, **over):
        """The file a caller writes for one of V2-PROJ's binnings."""
        want = uc.v2_proj_binnings()[which]
        doc = {"schema": "v2-binning/1", "name": which, "kind": "grid", "edges": want["edges"], "value": want["value"],
               "declaration": pin(self.put("P.md", "projections"), self.tmp)}
        doc.update({k: v for k, v in (("restrict", want["restrict"]), ("keep", want["reported"])) if v is not None})
        return {**doc, **over}

    def test_the_declared_binnings(self):
        """V2-PROJ's binnings: their sizes, the 205 bins against two committed records, and sums that must agree."""
        records = json.loads((REPO / "2d-unfolding/pv2d/ratios/projections.json").read_text())["reported_cells"]
        published = json.loads((REPO / "docs/orchestration/state/proj5d-published-r2-20261210/proj5d-out.json").read_text())
        m205 = uc.v2_proj_binnings()["M205"]["reported"]
        self.assertEqual(m205, sorted(records))
        self.assertEqual(m205, sorted(16 * (b["ip"] - 1) + b["iz"] - 1 for b in published["bins"]))
        u, x = base_union(), {}
        with mock.patch.object(uc, "ACCEPTED_DECLARATIONS", {sha(self.put("P.md", "projections")): uc.v2_proj_binnings()}):
            for name in uc.v2_proj_binnings():
                x[name] = self.load(self.declared(name)).project(u)
        self.assertEqual({k: v.size for k, v in x.items()},
                         {"M205": 205, "P-pT": 14, "P-pz": 16, "TOT": 1, "P-Eav": 7, "P-q3": 7, "P-W": 6, "J-Eav-q3": 49,
                          "J-Eav-W": 42, "LR": 2})
        grid = np.zeros(224)
        grid[m205] = x["M205"]
        np.testing.assert_allclose(x["P-pT"], grid.reshape(14, 16).sum(axis=1), rtol=1e-12)
        np.testing.assert_allclose(x["P-pz"], grid.reshape(14, 16).sum(axis=0), rtol=1e-12)
        np.testing.assert_allclose(x["TOT"], [grid.sum()], rtol=1e-12)
        H = u * uc.union_volume().reshape(uc.UNION_SHAPE)
        for name, axes in (("P-Eav", (0, 1, 3, 4)), ("P-q3", (0, 1, 2, 4)), ("P-W", (0, 1, 2, 3)), ("J-Eav-q3", (0, 1, 4)),
                           ("J-Eav-W", (0, 1, 3))):
            np.testing.assert_allclose(x[name], H.sum(axis=axes).ravel(), rtol=1e-12)       # the whole muon range
        np.testing.assert_allclose(x["LR"], [H[:, :14, :3, 2].sum(), H[:, :14, :3, 3:5].sum()], rtol=1e-12)

    def test_only_the_declared_binnings(self):
        m205 = uc.v2_proj_binnings()["M205"]["reported"]
        with mock.patch.object(uc, "ACCEPTED_DECLARATIONS", {sha(self.put("P.md", "projections")): uc.v2_proj_binnings()}):
            raises(self, "the declaration lists only", self.load, self.declared("P-W", name="P-W2"))
            raises(self, "its edges is not the declared", self.load, self.declared("P-W", edges={"W": [1.1, 1.8]}))
            raises(self, "its value is not the declared", self.load, self.declared("P-W", value="density"))
            raises(self, "its restrict is not the declared", self.load, self.declared("P-W", restrict={"edges": {"pz": [1.5, 20.0]}}))
            no_cut = self.declared("P-pT")
            del no_cut["restrict"]
            raises(self, "its restrict is not the declared", self.load, no_cut)
            raises(self, "keep is not the declared", self.load, self.declared("M205", keep=m205[1:]))
            raises(self, "keep is not the declared", self.load, self.declared("M205", keep=list(range(224))))
            raises(self, "keep is not the declared", self.load, self.declared("M205", empty=[204]))
            raises(self, "an empty cell is not a reported one", self.load, self.declared("M205", empty=[144]))
            raises(self, "empty is not an increasing list", self.load, self.declared("P-W", empty=[6]))
            all_but_two = [c for c in m205 if c not in (3, 204)]
            self.assertEqual(self.load(self.declared("M205", keep=all_but_two, empty=[3, 204])).n, 203)
            self.assertEqual(self.load(self.declared("P-W", keep=[1, 2, 3, 4, 5], empty=[0])).labels[0], "W1")

    def test_the_file_is_exact(self):
        good = {"schema": "v2-binning/1", "name": "c", "kind": "h2-cells"}
        self.assertEqual(self.load(good).n, 16)
        raises(self, "has keys", self.load, {**good, "edges": {}})
        raises(self, "is not a named", self.load, {**good, "schema": "v2-binning/2"})
        raises(self, "kind", self.load, {**good, "kind": "fine"})


class Member(Tmp):
    """FORMAT.md section 3, checks 1-5."""

    def read(self, r, **over):
        r = {**r, **over}
        return uc.read_member("m", r["product"], r["product_sha256"], r["side"], r["side_sha256"], "135")

    def member(self, u=None, stem="m", **k):
        return write_member(self.tmp / stem, stem, base_union() if u is None else u, product_meta("stat", b=1), **k)

    def resave(self, r, which, **change):
        with np.load(r[which]) as z:
            a = {k: z[k] for k in z.files}
        a.update(change)
        np.savez(r[which], **{k: v for k, v in a.items() if v is not None})
        return {**r, f"{which}_sha256": sha(r[which])}

    def test_a_good_member(self):
        got = self.read(self.member())
        self.assertLess(got["union_max_rel"], 1e-12)
        np.testing.assert_array_equal(got["union_xsec"], base_union())

    def test_digests(self):
        r = self.member()
        raises(self, "product", self.read, r, product_sha256="0" * 64)
        raises(self, "side file", self.read, r, side_sha256="0" * 64)
        raises(self, "cannot be read", self.read, r, side=self.tmp / "none.npz")

    def test_definition_and_schema(self):
        raises(self, "definition '139'", self.read, self.member(definition="139"))
        raises(self, "side schema", self.read, self.member(stem="n", side_meta={"schema": "ensemble-union/2"}))

    def test_another_products_side_file(self):
        a, b = self.member(), self.member(u=base_union() * 1.5, stem="other")
        raises(self, "C-LINK", self.read, a, side=b["side"], side_sha256=b["side_sha256"])

    def test_the_union_must_resum_to_the_product(self):
        u = base_union()
        r = self.member(u=u)
        v = u.copy()
        v[5, 4, 1, 1, 1] *= 1 + 1e-9
        raises(self, "C-UNION (a)", self.read, self.resave(r, "side", union_xsec=v))
        v = u.copy()
        v[2, 3, 2, 1, 4] = 1e-60                               # mass in a cell whose fine value is exactly 0
        raises(self, "C-UNION (a)", self.read, self.resave(r, "side", union_xsec=v))

    def test_values_and_form(self):
        u = base_union()
        for bad in (np.nan, np.inf, -1e-39):
            v = u.copy()
            v[0, 0, 0, 0, 0] = bad
            raises(self, "non-finite or negative", self.read, self.resave(self.member(stem="v"), "side", union_xsec=v))
        r = self.member(stem="w")
        raises(self, "wrong form", self.read, self.resave(r, "side", union_xsec=u.astype("f4")))
        raises(self, "wrong form", self.read, self.resave(r, "side", union_xsec=u.ravel()))
        raises(self, "the side file lacks ['union_edges_4']", self.read,
               self.resave(self.member(stem="y"), "side", union_edges_4=None))
        more = self.resave(self.member(stem="z"), "side", union_xtrue=2 * u)       # the closures' real side files have it
        np.testing.assert_array_equal(self.read(more)["union_xsec"], u)
        e = uc.UNION_EDGES[0].copy()
        e[2] = 0.0751
        r = self.member(stem="x")
        raises(self, "union_edges_0", self.read, self.resave(r, "side", union_edges_0=e))


def multiplier(rng, size=0.02) -> np.ndarray:
    """A member's deviation from the central: one factor per union pT bin, p-parallel bin and W bin."""
    g = [1 + size * rng.normal(size=n).reshape([-1 if i == k else 1 for i in range(5)])
         for k, n in ((0, 17), (1, 16), (4, 6))]
    return g[0] * g[1] * g[2]


class Ensemble:
    """A synthetic ensemble on disk and its inputs file."""

    def __init__(self, tmp: Path, n_stat=50, definition="135", flux_size=0.02):
        self.t, self.definition, self.n_stat = tmp, definition, n_stat
        rng = np.random.default_rng(20261222)
        self.scale = np.vstack([np.linspace(0.97, 0.9995816, 14), np.linspace(1.00466854, 1.04, 14)])
        np.savez(tmp / "inputs.npz", flux=FLUX_CV)
        np.savez(tmp / "x01.npz", phi_cv=FLUX_CV, scale=self.scale)
        self.w = rng.uniform(0.1, 3, 100)
        lines = [f"Flux {i} {self.w[i]!r}" for i in rng.permutation(100)] + ["Flux 100 9.0", "Other 0 1.0"]
        (tmp / "c.txt").write_text("\n".join(lines) + "\n")
        self.npz, self.bkg = sha(tmp / "inputs.npz"), fake("bkg")
        cv = base_union()
        self.u, self.rows = {}, {k: {} for k in va.CLASSES}
        common = {"npz": self.npz, "bkg": self.bkg}

        def add(klass, stem, u, meta):
            self.u[stem] = u
            self.rows[klass][stem] = write_member(tmp / klass, stem, u, meta, definition)
        add("central", va.CENTRAL, cv, product_meta("central", **common))
        for b in range(1, n_stat + 1):
            add("stat", f"data_b{b}_j{100 + b}", cv * multiplier(rng), product_meta("stat", b=b, **common))
        for s in (45, 48, 51, 54):
            for b in range(1, 21):
                add("seed", f"S1seed{s}_b{b}_j{100 + b}", cv * multiplier(rng), product_meta("seed", seed=s, b=b, **common))
        for band, n in sa.EXPECT.items():
            for i in range(n):
                add("universe", f"S1_{band}_{i}", cv * multiplier(rng, flux_size if band == sa.FLUX else 0.02), product_meta("universe", **common, **universe_extra(band, i)))
        for band in sa.LATERAL_BANDS:
            for i in (0, 1):
                add("lateral", f"lat_{band}_{i}_b-_j-", cv * multiplier(rng),
                    product_meta("lateral", npz=fake(f"{band}{i}npz"), bkg=fake(f"{band}{i}bkg")))
        receipt = None if definition == "135" else "receipts/fake.json"      # every pin of definition 139 cites one
        pins = [{"name": f"p/{DET_DIR if b in sa.DETECTOR_BANDS else BANK_DIR}/{b}_{i}_{k}.npy", "sha256": weight_sha(f"{b}_{i}", k),
                 "receipt": receipt} for b, n in sa.EXPECT.items() for i in range(n)
                for k in ("wt", "wr", "bkgw", "denom_nd" if b in sa.DETECTOR_BANDS else "tdw")]
        pins += [{"name": f"q/{b}_{i}/lat_{b}_{i}_{v}.npz", "sha256": fake(f"{b}{i}{k}"), "receipt": receipt}
                 for b in sa.LATERAL_BANDS for i in (0, 1) for v, k in (("v2", "npz"), ("bkg", "bkg"))]
        (tmp / "pins.json").write_text(json.dumps({"schema": "ensemble-inputs/1", "definition": definition, "inputs": pins}))
        rngc = np.random.default_rng(5)
        A = rngc.normal(size=(3, 16)) * 0.05
        self.C_model = A.T @ A
        self.C_model = (self.C_model + self.C_model.T) / 2
        self.f = sa.functional_matrix(sa.fine_map(DEFINITION)) @ fine_of(cv)
        np.savez(tmp / "cmodel.npz", C_model=self.C_model, C_abs=self.C_model * np.outer(self.f, self.f))
        shutil.copy(PACKAGE / "binning-cells16.json", tmp / "binning.json")
        shutil.copy(DEFINITION, tmp / "h2.json")
        self.doc = {
            "schema": "v2-s1-inputs/1", "definition": definition, "mode": "assembly", "binning": self.pin("binning.json"),
            "h2_definition": {**self.pin("h2.json"), "fine_map_sha256": FINE_MAP}, "n_stat": n_stat,
            "seeds": {"stat_seed": 42, "others": [45, 48, 51, 54], "replicas": 20}, "seed_tag": "S1seed", "universe_tag": "S1",
            "input_npz_sha256": self.npz, "bkg_dump_sha256": self.bkg, "normalization_fraction": 0.014,
            "flux_constraint": self.pin("c.txt"), "x01": self.pin("x01.npz"), "input_manifests": [self.pin("pins.json")],
            "weight_dirs": {"bank": BANK_DIR, "detector": DET_DIR},
            "cmodel": {**self.pin("cmodel.npz"), "key": "C_model", "abs_key": "C_abs"},
            "classes": {k: self.klass(k, self.rows[k]) for k in va.CLASSES}}

    def pin(self, name):
        return pin(self.t / name, self.t)

    def klass(self, k, rows, tag="0", roster=None, **report):
        """One batch of a class: its manifest, its report and its roster."""
        m = self.t / f"{k}-{tag}.manifest.tsv"
        m.write_text(manifest_text(rows, self.t / k))
        r = self.t / f"{k}-{tag}.report.json"
        r.write_text(report_text(sha(m), **report))
        out = {"rosters": [], "manifests": [{**pin(m, self.t), "root": k, "report": pin(r, self.t)}]}
        if k != "central":
            q = self.t / f"{k}-{tag}.roster.tsv"
            q.write_text(roster_text(k, rows if roster is None else roster, self.definition))
            out["rosters"] = [pin(q, self.t)]
        return out

    def run(self, doc, out="out.npz"):
        p = self.t / "INPUTS.json"
        p.write_text(json.dumps(doc))
        with redirect_stdout(io.StringIO()):
            rc = va.main(["--inputs", str(p), "--expect-inputs-sha256", sha(p), "--out", str(self.t / out)])
        return rc

    def load(self, out="out.npz"):
        with np.load(self.t / out) as z:
            return {k: z[k] for k in z.files}


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v2-e2e-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.e = Ensemble(cls.tmp)
        assert cls.e.run(cls.e.doc) == 0
        cls.a = cls.e.load()
        cls.readout = json.loads((cls.tmp / "out.json").read_text())

    def refused(self, text, doc, out="no.npz"):
        raises(self, text, self.e.run, doc, out)
        self.assertFalse((self.tmp / out).exists() or (self.tmp / out).with_suffix(".json").exists())

    def doc(self, **over):
        return {**copy.deepcopy(self.e.doc), **over}

    def close(self, got, want, msg=""):
        """FORMAT.md section 5: |dC_ij| <= 1e-13 |f_i f_j|."""
        self.assertLessEqual(float(np.abs((got - want) / np.outer(self.e.f, self.e.f)).max()), 1e-13, msg)

    def test_every_block_is_version_1s_own_on_the_same_products(self):
        """s1_assemble.main, unchanged, reads the same products' fine-grid results and gives the same blocks."""
        e, t = self.e, self.tmp
        flat = t / "v1-uni"
        flat.mkdir()
        for stem, r in e.rows["universe"].items():
            shutil.copy(r["product"], flat / f"{stem}.npz")
        det = {f"{b}_{i}_{k}.npy": weight_sha(f"{b}_{i}", k) for b in sa.DETECTOR_BANDS for i in range(2)
               for k in ("wt", "wr", "denom_nd", "bkgw")}
        (t / "receipt.json").write_text(json.dumps({"files_sha256": det}))
        inv = [r for k in ("central", "stat") for r in e.rows[k].values()]
        (t / "inv.txt").write_text("".join(f"{r['product_sha256']}  {t / 'v1-data' / r['product'].name}\n" for r in inv))
        (t / "v1-data").mkdir()
        for r in inv:
            shutil.copy(r["product"], t / "v1-data" / r["product"].name)
        man = [f"{r['product_sha256']}  {r['product']}\n" for r in e.rows["lateral"].values()]
        man += [f"{weight_sha(f'{b}_{i}', k)}  /bank/{b}_{i}_{k}.npy\n" for b, n in sa.EXPECT.items()
                if b not in sa.DETECTOR_BANDS for i in range(n) for k in ("wt", "wr", "tdw", "bkgw")]
        man += [f"{sha(t / 'receipt.json')}  {t / 'receipt.json'}\n"]
        (t / "man.txt").write_text("".join(man))
        argv = ["--definition", str(DEFINITION), "--inputs-npz", str(t / "inputs.npz"),
                "--central", str(t / "v1-data" / f"{va.CENTRAL}.npz"), "--data-dir", str(t / "v1-data"),
                "--seed-dir", str(t / "seed"), "--seed-tag", "S1seed", "--universe-dir", str(flat), "--universe-tag", "S1",
                "--lateral-dir", str(t / "lateral"), "--x01", str(t / "x01.npz"), "--flux-constraint", str(t / "c.txt"),
                "--cmodel", str(t / "cmodel.npz"), "--cmodel-sha256", sha(t / "cmodel.npz"), "--cmodel-key", "C_model",
                "--cmodel-abs-key", "C_abs", "--inventory", str(t / "inv.txt"), "--manifest", str(t / "man.txt"),
                "--detector-receipt", str(t / "receipt.json"), "--out", str(t / "v1.npz")]
        with mock.patch.multiple(sa, INPUT_NPZ_SHA256=e.npz, BKG_SHA256=e.bkg, X01_SHA256=sha(t / "x01.npz"),
                                 CONSTRAINT_SHA256=sha(t / "c.txt"),
                                 CENTRAL_SHA256=e.rows["central"][va.CENTRAL]["product_sha256"]), redirect_stdout(io.StringIO()):
            self.assertEqual(sa.main(argv), 0)
        v1, v2 = e.load("v1.npz"), self.a
        np.testing.assert_allclose(v2["f"], v1["f"], rtol=1e-13)
        same = {"C_stat": "C_stat", "C_seed": "C_seed", "C_normalization": "C_normalization", "C_e": "C_e",
                "C_total": "C_total", "C_model_abs": "C_model_abs"}
        same |= {k: k for k in v1 if k.startswith("C_band_")} | {k: k for k in v1 if k.startswith("C_lat_")}
        self.assertEqual(len(same), 6 + 38 + 5)
        self.assertEqual({k for k in v2 if k.startswith("C_")}, set(same) | {"C_model_frac"})
        for k2, k1 in same.items():
            self.close(v2[k2], v1[k1], k2)

    def test_blocks_by_hand(self):
        e, b = self.e, uc.cells16("c", DEFINITION.read_bytes(), FINE_MAP)
        x = {k: b.project(u) for k, u in e.u.items()}
        R = np.array([x[f"data_b{i}_j{100 + i}"] for i in range(1, 51)])
        self.close(self.a["C_stat"], (R - R.mean(0)).T @ (R - R.mean(0)) / 49)
        np.testing.assert_array_equal(self.a["X_stat"], R)
        F = np.array([x[f"S1_Flux_{i}"] for i in range(100)])
        mu = e.w @ F / e.w.sum()
        self.close(self.a["C_band_Flux"], sum(wi * np.outer(v - mu, v - mu) for wi, v in zip(e.w, F)) / e.w.sum())
        lo, hi = (b.project(e.u[f"lat_{sa.MINOS}_{i}_b-_j-"]
                            * e.scale[i][uc.parent_pt()].reshape(-1, 1, 1, 1, 1)) for i in (0, 1))
        self.close(self.a[f"C_lat_{sa.MINOS}"], np.outer(hi - lo, hi - lo) / 4)
        means = [R[:20].mean(0)] + [np.mean([x[f"S1seed{s}_b{i}_j{100 + i}"] for i in range(1, 21)], axis=0)
                                    for s in (45, 48, 51, 54)]
        Z = np.array(means) - np.mean(means, axis=0)
        self.close(self.a["C_seed"], Z.T @ Z / 4)
        np.testing.assert_allclose(self.a["X_seed_means"], means, rtol=1e-15)
        self.close(self.a["C_normalization"], 0.014 ** 2 * np.outer(e.f, e.f))
        self.close(self.a["C_total"] - self.a["C_e"], e.C_model * np.outer(e.f, e.f))

    def test_the_readout_and_labels(self):
        r, meta = self.readout, json.loads(str(self.a["meta"]))
        self.assertEqual((r["schema"], r["status"], meta["status"]), ("v2-s1-readout/1", "PRELIMINARY", "PRELIMINARY"))
        self.assertEqual(r["assembly_sha256"], sha(self.tmp / "out.npz"))
        self.assertEqual(meta["inputs_file_sha256"], sha((json.dumps(self.e.doc)).encode()))
        self.assertEqual(len(meta["members_sha256"]), 1 + 50 + 80 + 175 + 10)
        self.assertEqual(set(r["relative_sigma"]), {"stat", "flux", "interaction", "detector", "lateral", "normalization",
                                                    "seed", "C_e", "C_model_abs", "C_total"})
        np.testing.assert_allclose(r["relative_sigma"]["normalization"], 0.014, rtol=1e-12)
        self.assertEqual({k: v["members"] for k, v in meta["classes"].items()},
                         {"central": 1, "stat": 50, "seed": 80, "universe": 175, "lateral": 10})
        self.assertEqual(set(meta["code_sha256"]), {"v2_s1_assemble.py", "v2_own_weights.py", "v2_union_cells.py", "s1_assemble.py",
                                                    "s5p_stage1_inspect.py", "ensemble/ensemble_common.py"})

    def test_a_declared_projection(self):
        """The same members on MINERvA's published (pT, p-parallel) bins, with a C_model on those bins."""
        e = self.e
        (self.tmp / "DECL.md").write_text("declared")
        (self.tmp / "b2.json").write_text(json.dumps({
            "schema": "v2-binning/1", "name": "pub2d", "kind": "grid", "edges": {"pt": PUB_PT, "pz": PZ}, "value": "density",
            "declaration": e.pin("DECL.md")}))
        P = {k: uc.common.project_pt_pz(u, uc.UNION_EDGES, PUB_PT).ravel() for k, u in e.u.items()}
        f2 = P[va.CENTRAL]
        A = np.random.default_rng(6).normal(size=(3, f2.size)) * 0.05
        np.savez(self.tmp / "cm2d.npz", C_model=A.T @ A, C_abs=(A.T @ A) * np.outer(f2, f2))
        doc = self.doc(binning=e.pin("b2.json"), cmodel={**e.pin("cm2d.npz"), "key": "C_model", "abs_key": "C_abs"})
        self.refused("no accepted declaration", doc)
        listed = {"pub2d": {"edges": {"pt": PUB_PT, "pz": PZ}, "value": "density", "restrict": None, "reported": None}}
        with mock.patch.object(uc, "ACCEPTED_DECLARATIONS", {sha(self.tmp / "DECL.md"): listed}):
            self.assertEqual(e.run(doc, "p2.npz"), 0)
        a = e.load("p2.npz")
        np.testing.assert_allclose(a["f"], f2, rtol=1e-12)
        R = np.array([P[f"data_b{i}_j{100 + i}"] for i in range(1, 51)])
        ff = np.outer(a["f"], a["f"])
        self.assertLess(np.abs((a["C_stat"] - np.cov(R.T)) / ff).max(), 1e-13)
        np.testing.assert_array_equal(a["C_model_frac"], A.T @ A)
        np.testing.assert_allclose(a["C_total"], a["C_e"] + (A.T @ A) * ff, rtol=1e-12)

    def test_n_is_a_parameter(self):
        keep = {k: v for k, v in self.e.rows["stat"].items() if int(k.split("_b")[1].split("_")[0]) <= 30}
        doc = self.doc(n_stat=30)
        doc["classes"]["stat"] = self.e.klass("stat", keep, "n30")
        self.assertEqual(self.e.run(doc, "n30.npz"), 0)
        a = self.e.load("n30.npz")
        self.close(a["C_stat"], np.cov(self.a["X_stat"][:30].T))
        self.close(a["C_seed"], self.a["C_seed"])

    def test_two_batches_are_one_class(self):
        rows = list(self.e.rows["stat"].items())
        one, two = self.e.klass("stat", dict(rows[:35]), "b1"), self.e.klass("stat", dict(rows[35:]), "b2")
        doc = self.doc()
        doc["classes"]["stat"] = {k: one[k] + two[k] for k in one}
        self.assertEqual(self.e.run(doc, "two.npz"), 0)
        np.testing.assert_array_equal(self.e.load("two.npz")["C_total"], self.a["C_total"])
        twice = self.e.klass("stat", dict(rows[34:]), "b3")
        doc["classes"]["stat"] = {k: one[k] + twice[k] for k in one}
        self.refused("is named twice", doc)

    def test_the_seed_block_needs_every_first_replica(self):
        rows = {k: v for k, v in self.e.rows["stat"].items() if k != "data_b7_j107"}
        doc = self.doc()
        doc["classes"]["stat"] = self.e.klass("stat", rows, "m7")
        self.refused("class stat: 1 of 50 members are missing, e.g. data_b7_j107", doc)
        doc["seeds"]["replicas"] = 60
        self.refused("C_seed needs replicas 1..60", doc)

    def test_the_replicas_are_the_released_rosters(self):
        rows, doc = self.e.rows["stat"], self.doc()
        doc["classes"]["stat"] = self.e.klass("stat", rows, "r1", roster=list(rows)[:49])
        self.refused("outside the declared set or the roster, e.g. data_b50_j150", doc)
        doc["classes"]["stat"] = self.e.klass("stat", rows, "r2", roster=[*rows, "data_b51_j151"])
        self.refused("the roster is not the declared set, e.g. data_b51_j151", doc)
        doc = self.doc(n_stat=49)
        self.refused("outside the declared set or the roster, e.g. data_b50_j150", doc)

    def test_the_other_classes_are_exact(self):
        doc = self.doc()
        rows = dict(self.e.rows["universe"])
        gone = rows.pop("S1_Flux_57")
        doc["classes"]["universe"] = self.e.klass("universe", rows, "u1")
        self.refused("class universe: 1 of 175 members are missing, e.g. S1_Flux_57", doc)
        doc["classes"]["universe"] = self.e.klass("universe", {**rows, "S1_Flux_57": gone, "S1_Rvp1pi_0": gone}, "u2")
        self.refused("Rvp1pi is not a band", doc)
        doc["classes"]["universe"] = self.e.klass("universe", {**rows, "S1_Flux_57": rows["S1_Flux_56"]}, "u3")
        self.refused("S1_Flux_57: universe 'Flux:56'", doc)
        doc = self.doc()
        del doc["classes"]["lateral"]
        self.refused("inputs: classes has keys", doc)

    def test_a_wrong_band_is_refused_even_when_the_roster_has_it(self):
        rows = {k.replace("S1_MaRES_", "S1_MaRESx_"): v for k, v in self.e.rows["universe"].items()}
        self.assertEqual(len(rows), 175)
        doc = self.doc()
        doc["classes"]["universe"] = self.e.klass("universe", rows, "u4")
        self.refused("class universe: 2 members outside the declared set or the roster, e.g. S1_MaRESx_0", doc)

    def test_a_manifest_names_the_product_file(self):
        c = self.e.klass("lateral", self.e.rows["lateral"], "n1")
        text = (self.tmp / c["manifests"][0]["path"]).read_text()
        name = "lat_BeamAngleX_0_b-_j-"
        for old, new, bad in ((f"\n{name}.npz\t", f"\n{name}\t", name), (f"{name}.npz\t", f"{name}\t", name),
                              (f"\n{name}.npz\t", "\nlat_BeamAngleX_1_b-_j-.npz\t", "lat_BeamAngleX_1_b-_j-.npz")):
            m = self.tmp / "lateral-n2.manifest.tsv"
            m.write_text(text.replace(old, new))
            q = self.tmp / "lateral-n2.report.json"
            q.write_text(report_text(sha(m)))
            doc = self.doc()
            doc["classes"]["lateral"] = {**c, "manifests": [{**pin(m, self.tmp), "root": "lateral", "report": pin(q, self.tmp)}]}
            self.refused(f"class lateral: member {bad} is not the file name of its product", doc)

    def test_a_real_class_manifest_and_report_are_read(self):
        """The 135 universes' class manifest and report, from the committed job record that prints them."""
        raw = (REPO / RECORD).read_bytes()
        for name, digest in (("class-manifest.tsv", "f05244e39a20eee3a852a666b795cd49e14cead5dbfeff1bccc3979fd46e807c"),
                             ("class-verify.json", "4a26867b8279926ac43c3fdf4a1a87c8f7abbf8c0230f7ae127058af8e203398")):
            head = re.search(rb"^== FILE out/%s sha256=%s bytes=(\d+)\n" % (re.escape(name.encode()), digest.encode()), raw, re.M)
            (self.tmp / name).write_bytes(raw[head.end():head.end() + int(head[1])])
            self.assertEqual(sha(self.tmp / name), digest)
        c = {"rosters": [], "manifests": [{**pin(self.tmp / "class-manifest.tsv", self.tmp), "root": "nowhere",
                                           "report": pin(self.tmp / "class-verify.json", self.tmp)}]}
        members, _ = va.load_class("universe", c, self.tmp, "135")
        self.assertEqual(set(members), {f"S1_{b}_{i}" for b, n in va.sa.EXPECT.items() for i in range(n)})

    def test_the_format_page_lists_the_bands(self):
        text = (PACKAGE / "FORMAT.md").read_text()
        table = text[text.index("| kind | n | bands |"):text.index("A name outside this list")]
        got = {}
        for row in table.splitlines()[2:]:
            if row:
                _, n, names = (c.strip() for c in row.strip("|").split("|"))
                got.update({b: int(n.split()[0]) for b in re.findall(r"`(\w+)`", names)})
        self.assertEqual(got, va.sa.EXPECT)

    def test_a_class_needs_its_verifiers_pass(self):
        for k, v in (("complete", False), ("repeat", False)):
            doc = self.doc()
            doc["classes"]["seed"] = self.e.klass("seed", self.e.rows["seed"], f"f{k}", **{k: v})
            self.refused("the class verifier did not pass this manifest", doc)
        doc = self.doc()
        doc["classes"]["seed"]["manifests"][0]["report"] = doc["classes"]["lateral"]["manifests"][0]["report"]
        self.refused("the class verifier did not pass this manifest", doc)
        doc["classes"]["seed"]["manifests"][0]["report"] = None
        self.refused("without its class verifier report", doc)

    def test_the_inputs_file_is_exact(self):
        self.refused("the inputs file has keys", self.doc(extra=1))
        self.refused("normalization_fraction", self.doc(normalization_fraction=1.4))
        self.refused("n_stat or seeds", self.doc(n_stat=1))
        self.refused("n_stat or seeds", self.doc(n_stat=True))
        self.refused("a seed is named twice", self.doc(seeds={"stat_seed": 42, "others": [45, 42], "replicas": 20}))
        self.refused("definition", self.doc(definition="140"))
        self.refused("cmodel is null", self.doc(cmodel=None))
        self.refused("is for definition '135'", self.doc(definition="139"))
        pins = json.loads((self.tmp / "pins.json").read_text())
        entry = dict(pins["inputs"][0])
        (self.tmp / "twice.json").write_text(json.dumps({**pins, "inputs": [entry, entry]}))
        self.refused("repeated", self.doc(input_manifests=[self.e.pin("twice.json")]))
        (self.tmp / "other.json").write_text(json.dumps({**pins, "inputs": [{**entry, "sha256": "0" * 64}]}))
        self.refused("two digests", self.doc(input_manifests=[self.e.pin("pins.json"), self.e.pin("other.json")]))
        p = self.tmp / "INPUTS.json"
        p.write_text(json.dumps(self.e.doc))
        raises(self, "the inputs file", va.main, ["--inputs", str(p), "--expect-inputs-sha256", "0" * 64, "--out",
                                                  str(self.tmp / "no.npz")])
        p.write_text(json.dumps(self.e.doc)[:-1] + ', "mode": "plumbing"}')
        raises(self, "a repeated key", va.main, ["--inputs", str(p), "--expect-inputs-sha256", sha(p), "--out",
                                                 str(self.tmp / "no.npz")])

    def test_nothing_is_overwritten(self):
        raises(self, "must be a new .npz", self.e.run, self.doc(), "out.npz")
        (self.tmp / "half.json").write_text("{}")
        raises(self, "must be a new .npz", self.e.run, self.doc(), "half.npz")
        (self.tmp / "alone.npz").write_bytes(b"kept")
        raises(self, "must be a new .npz", self.e.run, self.doc(), "alone.npz")
        self.assertEqual((self.tmp / "alone.npz").read_bytes(), b"kept")

    def test_two_members_are_never_one_product(self):
        """If the pins give both endpoints of a band one dump, one product passes every check of its metadata for both."""
        a, b = "lat_BeamAngleX_0", "lat_BeamAngleX_1"
        pins = json.loads((self.tmp / "pins.json").read_text())
        of = {Path(e["name"]).name: e["sha256"] for e in pins["inputs"]}
        for e in pins["inputs"]:
            name = Path(e["name"]).name
            if name.startswith(b):
                e["sha256"] = of[name.replace(b, a)]
        (self.tmp / "one-dump.json").write_text(json.dumps(pins))
        rows = dict(self.e.rows["lateral"])
        rows[f"{b}_b-_j-"] = rows[f"{a}_b-_j-"]
        doc = self.doc(input_manifests=[self.e.pin("one-dump.json")])
        doc["classes"]["lateral"] = self.e.klass("lateral", rows, "one")
        self.refused("are one product", doc)

    def test_a_matrix_must_be_symmetric_and_positive(self):
        va.require_psd(np.diag([1.0, -1e-13]), "C")
        raises(self, "C is not positive semidefinite", va.require_psd, np.diag([1.0, -1e-11]), "C")
        raises(self, "C is not finite and symmetric", va.require_psd, np.array([[1.0, 1e-11], [0.0, 1.0]]), "C")
        raises(self, "C is not finite and symmetric", va.require_psd, np.diag([1.0, np.nan]), "C")

    def test_the_model_matrix_belongs_to_this_central(self):
        f = self.e.f * (1 + 1e-9)
        np.savez(self.tmp / "cm2.npz", C_model=self.e.C_model, C_abs=self.e.C_model * np.outer(f, f))
        doc = self.doc(cmodel={**self.e.pin("cm2.npz"), "key": "C_model", "abs_key": "C_abs"})
        self.refused("not the builder's absolute matrix", doc)
        doc["cmodel"]["abs_key"] = "C"
        self.refused("cmodel holds", doc)


class WithTheChecker(unittest.TestCase):
    """The assembler and the independent checker, one after the other, in assembly mode. The Flux weights are unequal and the
    Flux block is as large as the others, as in the real ensemble: in ``Ensemble``'s usual small one, the last digit in which
    it differs from its transpose is lost in the sum."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v2-joint-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.e = Ensemble(cls.tmp, definition="139", flux_size=0.1)
        path = PACKAGE.parent / "v2-assembly-checker-20261222" / "check_v2_assembly.py"
        spec = importlib.util.spec_from_file_location("check_v2_assembly", path)
        cls.checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.checker)

    def check(self, name):
        """The checker's exit code and its FAIL lines."""
        p, a, r = self.tmp / "INPUTS.json", self.tmp / f"{name}.npz", self.tmp / f"{name}.check.json"
        with redirect_stdout(io.StringIO()) as screen:
            rc = self.checker.main(["--inputs", str(p), "--expect-inputs-sha256", sha(p), "--assembly", str(a),
                                    "--expect-assembly-sha256", sha(a), "--out", str(r)])
        return rc, screen.getvalue().splitlines()

    def test_pass_and_every_matrix_is_exactly_symmetric(self):
        self.assertEqual(self.e.run(self.e.doc, "good.npz"), 0)
        self.assertEqual(self.check("good"), (0, []))
        a = self.e.load("good.npz")
        names = [k for k in a if k.startswith("C_")]
        self.assertEqual(len(names), len(sa.EXPECT) + len(sa.LATERAL_BANDS) + 7)   # stat, normalization, seed, four totals
        for k in names:
            np.testing.assert_array_equal(a[k], a[k].T, k)

    def test_without_the_mirror_the_two_totals_fail(self):
        with mock.patch.object(va, "mirrored", lambda C: C):
            self.assertEqual(self.e.run(self.e.doc, "raw.npz"), 0)
        self.assertEqual(self.check("raw"), (1, ["FAIL: C_e: C_e asymmetric", "FAIL: C_total: C_total asymmetric"]))

    def test_one_changed_entry_fails_by_name(self):
        self.assertEqual(self.e.run(self.e.doc, "from.npz"), 0)
        a = self.e.load("from.npz")
        a["C_stat"][2, 3] = a["C_stat"][3, 2] = a["C_stat"][2, 3] + 1e-9 * a["f"][2] * a["f"][3]
        np.savez(self.tmp / "changed.npz", **a)
        self.assertEqual(self.check("changed"), (1, ["FAIL: C_stat: comparison outside bound"]))


class Mirror(unittest.TestCase):
    def test_the_lower_triangle_is_kept(self):
        C = np.array([[1.0, 9.0, 9.0], [2.0, 3.0, 9.0], [4.0, 5.0, 6.0]])
        np.testing.assert_array_equal(va.mirrored(C), [[1.0, 2.0, 4.0], [2.0, 3.0, 5.0], [4.0, 5.0, 6.0]])
        S = va.mirrored(np.random.default_rng(1).normal(size=(16, 16)))
        np.testing.assert_array_equal(va.mirrored(S), S)


class Plumbing(Tmp):
    """Part of the ensemble: every member check runs, and no value is written."""

    def setUp(self):
        super().setUp()
        self.u, self.common = base_union(), {"npz": "a" * 64, "bkg": "b" * 64}
        np.savez(self.tmp / "x01.npz", phi_cv=FLUX_CV, scale=np.ones((2, 14)))
        self.put("c.txt", "".join(f"Flux {i} 1.0\n" for i in range(100)))
        pins = [{"name": f"{BANK_DIR}/MaRES_0_{k}.npy", "sha256": weight_sha("MaRES_0", k), "receipt": None} for k in ("wt", "wr", "bkgw", "tdw")]
        pins += [{"name": f"{DET_DIR}/GEANT_Pion_1_{k}.npy", "sha256": weight_sha("GEANT_Pion_1", k), "receipt": None}
                 for k in ("wt", "wr", "bkgw", "denom_nd")]
        pins += [{"name": f"x/lat_{sa.MINOS}_1_{v}.npz", "sha256": s * 64, "receipt": None} for v, s in (("v2", "c"), ("bkg", "d"))]
        self.put("pins.json", json.dumps({"schema": "ensemble-inputs/1", "definition": "135", "inputs": pins}))
        shutil.copy(PACKAGE / "binning-cells16.json", self.tmp / "binning.json")
        shutil.copy(DEFINITION, self.tmp / "h2.json")

    def run_one(self, klass, stem, meta, side_meta=None, u=None, out="p.npz"):
        root = self.tmp / f"{klass}-files"
        rows = {stem: write_member(root, stem, self.u if u is None else u, meta, side_meta=side_meta)}
        m = self.put("m.tsv", manifest_text(rows, root))
        rosters = [] if klass == "central" else [pin(self.put("r.tsv", roster_text(klass, [stem, *self.more])), self.tmp)]
        doc = {"schema": "v2-s1-inputs/1", "definition": "135", "mode": "plumbing", "binning": pin(self.tmp / "binning.json", self.tmp),
               "h2_definition": {**pin(self.tmp / "h2.json", self.tmp), "fine_map_sha256": FINE_MAP}, "n_stat": 2000,
               "seeds": {"stat_seed": 42, "others": [45, 48, 51, 54], "replicas": 20}, "seed_tag": "S1seed",
               "universe_tag": "S1", "input_npz_sha256": "a" * 64, "bkg_dump_sha256": "b" * 64,
               "normalization_fraction": 0.014, "flux_constraint": pin(self.tmp / "c.txt", self.tmp),
               "x01": pin(self.tmp / "x01.npz", self.tmp), "input_manifests": [pin(self.tmp / "pins.json", self.tmp)],
               "weight_dirs": {"bank": BANK_DIR, "detector": DET_DIR}, "cmodel": None,
               "classes": {klass: {"rosters": rosters, "manifests": [{**pin(m, self.tmp), "root": root.name, "report": None}]}}}
        p = self.put("I.json", json.dumps(doc))
        with redirect_stdout(io.StringIO()):
            return va.main(["--inputs", str(p), "--expect-inputs-sha256", sha(p), "--out", str(self.tmp / out)])

    more: tuple = ()

    def test_it_writes_no_value(self):
        self.assertEqual(self.run_one("stat", "data_b1501_j1601", product_meta("stat", b=1501, **self.common)), 0)
        self.assertFalse((self.tmp / "p.npz").exists())
        r = json.loads((self.tmp / "p.json").read_text())
        self.assertEqual(set(r), {"schema", "status", "inputs_file_sha256", "definition", "binning", "code_sha256", "classes", "note"})
        self.assertEqual(r["schema"], "v2-s1-plumbing/1")
        self.assertEqual(set(r["classes"]["stat"]), {"members", "union_max_rel"})
        self.assertEqual(r["classes"]["stat"]["members"], 1)

    def test_a_member_outside_the_roster_is_still_refused(self):
        with mock.patch(f"{__name__}.roster_text", lambda k, s, d="135": "\n".join(
                [va.ROSTER_HEADER, "\t".join(va.ROSTER_COLUMNS), "\t".join(("135", k, "w", "data_b2_j102", "0" * 64))]) + "\n"):
            raises(self, "outside the declared set or the roster", self.run_one, "stat", "data_b1_j101",
                   product_meta("stat", b=1, **self.common))

    def bad(self, text, klass, stem, meta, **k):
        raises(self, text, self.run_one, klass, stem, meta, out="bad.npz", **k)
        self.assertFalse((self.tmp / "bad.json").exists())

    def test_the_estimator_and_inputs(self):
        s = ("stat", "data_b1_j101")
        good = product_meta("stat", b=1, **self.common)
        for change, text in (({"config": "B0"}, "config"), ({"capacity": "400,31"}, "capacity"), ({"iters": 10}, "iters"), ({"iters": 5.0}, "iters 5.0"),
                             ({"estimator_seed": 45}, "estimator_seed"), ({"bootstrap_seed": 2}, "bootstrap_seed"),
                             ({"jitter_seed": 1}, "jitter_seed"), ({"coords": "float32"}, "coords"),
                             ({"construction": "pseudo"}, "construction"), ({"schema": "s5p-universe/1"}, "schema"),
                             ({"input_npz_sha256": "f" * 64}, "input_npz_sha256"), ({"bkg_dump_sha256": "f" * 64}, "bkg_dump_sha256"),
                             ({"estimator_params": good["estimator_params"][:2]}, "estimators"),
                             ({"refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31, "random_state": 42}}},
                              "refinement")):
            self.bad(text, *s, {**good, **change})
        missing = dict(good)
        del missing["capacity"]
        self.bad("capacity", *s, missing)
        self.assertEqual(self.run_one("seed", "S1seed48_b3_j103", product_meta("seed", seed=48, b=3, **self.common)), 0)
        self.bad("estimator_seed", "seed", "S1seed48_b3_j103", product_meta("seed", seed=45, b=3, **self.common))

    def test_the_universes(self):
        good = product_meta("universe", **self.common, **universe_extra("MaRES", 0))
        self.assertEqual(self.run_one("universe", "S1_MaRES_0", good), 0)
        w = good["bank_weight_sha256"]
        for change, text in (({"universe": "MaRES:1"}, "universe 'MaRES:1'"), ({"alignment": {"sentinel_rows": 2800}}, "alignment"),
                             ({"bank_weight_sha256": {**w, "wr": "f" * 64}}, "weight file wr is not the pinned one"),
                             ({"bank_weight_sha256": {**{k: v for k, v in w.items() if k != "tdw"}, "denom_nd": w["tdw"]}},
                              "weight files")):
            self.bad(text, "universe", "S1_MaRES_0", {**good, **change})
        det = product_meta("universe", **self.common, **universe_extra("GEANT_Pion", 1))
        self.assertEqual(self.run_one("universe", "S1_GEANT_Pion_1", det, out="d.npz"), 0)
        flux = product_meta("universe", **self.common, **universe_extra("Flux", 0))
        self.bad("0 digests for bank_v2/Flux_0_", "universe", "S1_Flux_0", flux)
        with mock.patch.object(va, "pin_for", lambda pins, tail: weight_sha("Flux_0", tail.rsplit("_", 1)[1][:-4])):
            self.assertEqual(self.run_one("universe", "S1_Flux_0", flux, out="f.npz"), 0)
            self.bad("without its own flux", "universe", "S1_Flux_0", {**flux, "flux_universe_file": None})

    def test_the_laterals_and_the_flux(self):
        stem = f"lat_{sa.MINOS}_1_b-_j-"
        good = product_meta("lateral", npz="c" * 64, bkg="d" * 64)
        self.assertEqual(self.run_one("lateral", stem, good), 0)
        self.bad("input_npz_sha256", "lateral", stem, {**good, "input_npz_sha256": "a" * 64})
        other = {"normalization": {**NORMALIZATION, "flux_cv_sha256": "0" * 64}}
        self.bad("X01's phi_cv", "lateral", stem, good, side_meta=other)
        self.bad("X01's phi_cv", "lateral", stem, good, side_meta={"normalization": None})
        central = product_meta("central", **self.common)
        self.assertEqual(self.run_one("central", va.CENTRAL, central, out="c.npz"), 0)
        self.bad("X01's phi_cv", "central", va.CENTRAL, central, side_meta=other)

    def test_a_flux_stored_in_float32(self):
        """phi_cv is compared in the product's dtype, and a dtype that would change it is refused."""
        x = (FLUX_CV.astype("<f4")).astype("<f8")
        np.savez(self.tmp / "x01.npz", phi_cv=x, scale=np.ones((2, 14)))
        f4 = {"normalization": {"flux_cv_dtype": "<f4", "flux_cv_shape": [14], "flux_cv_sha256": sha(x.astype("<f4").tobytes())}}
        central = product_meta("central", **self.common)
        self.assertEqual(self.run_one("central", va.CENTRAL, central, side_meta=f4), 0)
        np.savez(self.tmp / "x01.npz", phi_cv=FLUX_CV, scale=np.ones((2, 14)))
        self.bad("X01's phi_cv", "central", va.CENTRAL, central, side_meta=f4)

    def test_paths_stay_below_the_root(self):
        raises(self, "plain relative path", va.below, Path("/r"), "../x.npz", "m")
        raises(self, "plain relative path", va.below, Path("/r"), "/x.npz", "m")


class Weights(unittest.TestCase):
    def test_the_first_100_by_index(self):
        v = np.random.default_rng(1).uniform(0, 2, 105)
        lines = [f"Flux {i} {v[i]!r}" for i in np.random.default_rng(2).permutation(105)] + ["Other 1 5.0"]
        np.testing.assert_array_equal(va.flux_weights("\n".join(lines).encode()), v[:100])
        raises(self, "99 usable", va.flux_weights, "\n".join(x for x in lines if not x.startswith("Flux 7 ")).encode())
        raises(self, "twice", va.flux_weights, "\n".join([*lines, "Flux 3 1.0"]).encode())


if __name__ == "__main__":
    unittest.main()
