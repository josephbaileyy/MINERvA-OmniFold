"""Tests of v2_projection and v2_projection_compare on made-up members. One event sits in every union cell, so the per-event
route and the union-histogram route must agree; every covariance is also recomputed here from the raw arrays. The only real
files read are published or version-1 comparison files. No version-2 file is read.

    python3 -I -B nd-unfolding/tests/test_v2_projection.py"""
import contextlib
import copy
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
import test_v2_s1_assemble as ta  # noqa: E402  (the synthetic ensemble)
import v2_projection as pj  # noqa: E402
import v2_projection_compare as pc  # noqa: E402
import v2_projection_figure as pf  # noqa: E402

uc, va, vc, vp = pj.uc, pj.va, pj.vc, pj.vp
sha, SHAPE = ta.sha, uc.UNION_SHAPE
VOL = uc.common.volume(uc.UNION_EDGES)
POT, NUCLEONS = 3.0e20, 1.5e30
REAL = copy.deepcopy((pj.PINS, pj.MODELS, pj.DECLARATION))     # the program's own constants; the made-up version 2 patches them
IDX = np.array(np.unravel_index(np.arange(uc.N_UNION), SHAPE))
PUB = np.searchsorted(uc.PUBLISHED_PT, uc.UNION_EDGES[0][:-1], side="right") - 1     # union pT bin -> MINERvA's
CORNER = np.array([IDX[1] < np.array(uc.FIRST_REPORTED_PZ)[PUB[IDX[0]]]]).reshape(SHAPE)
EMPTY, BLANK = 15, 31                                          # muon bins (0,15): no event; (1,15): events of zero weight
MODEL_SHIFTS = ("genie_mec", "nuwro", "gibuu")                  # the declaration's three; the reference is Tune v1
TUNE_V1 = 0.03                                                  # how far the made-up Tune v1 unfold is from the central
NO_EVENT, ZERO = [EMPTY], [EMPTY, BLANK]                       # the bins that the made-up events and content leave out
FACTOR = 1e4 / (ta.FLUX_CV[uc.parent_pt()] * NUCLEONS * POT)   # per union pT bin


def content() -> np.ndarray:
    """The central's cross section in each union cell."""
    c = (1 + (np.arange(uc.N_UNION) * 7919 % 101) / 101).reshape(SHAPE) * 1e-42
    c[CORNER] = 0
    c[np.isin(16 * PUB[IDX[0]] + IDX[1], ZERO).reshape(SHAPE)] = 0
    return c


def put_npz(path, **a):
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, **a)
    return path


def commit(base, *names):
    for a in (["init", "-q"], ["add", *names], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run(["git", "-C", str(base), *a], check=True, capture_output=True)


def replay_record() -> dict:
    """What a passed replay writes, with this code and the pinned version-1 files."""
    return {"schema": "v2-projection-replay/1", "pass": True, "code_sha256": pj.code_digests(), "bins": 205, "values_max_rel": 1e-13,
            "dropped_share_max_abs": 0.0, "inputs_sha256": {**pj.V1, **{p: s for p, s in pj.V1_RECORDS.values()}}}


class Pinned:
    def __init__(self, base):
        self.base = base

    def pin(self, p):
        return {"path": str(Path(p).relative_to(self.base)), "sha256": sha(p)}

    def put(self, name, doc):
        p = self.base / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(doc if isinstance(doc, bytes) else json.dumps(doc).encode())
        return self.pin(p)


class Made(Pinned):
    """A whole synthetic version 2 on disk: the assembly, the table and weights, C_resp, periods, models, truths, inflation."""

    def __init__(self, base):
        super().__init__(base)
        rng = np.random.default_rng(7)
        with mock.patch.object(ta, "base_union", lambda: content() / VOL), \
                mock.patch.dict(ta.NORMALIZATION, data_pot=POT, n_nucleons=NUCLEONS):
            self.e = e = ta.Ensemble(base, n_stat=24, definition="139")
            for v in (45, 48, 51, 54):                         # as measured in version 1: a seed changes nothing
                for b in range(1, 21):
                    stem = f"S1seed{v}_b{b}_j{100 + b}"
                    e.u[stem] = e.u[f"data_b{b}_j{100 + b}"]
                    e.rows["seed"][stem] = ta.write_member(base / "seed", stem, e.u[stem], ta.product_meta("seed", seed=v, b=b, npz=e.npz, bkg=e.bkg), "139")
            e.doc["classes"]["seed"] = e.klass("seed", e.rows["seed"])
            self.f16 = self.cells16(e.u[va.CENTRAL])
            C = e.C_model                                      # replaced below by the four model unfolds' own
            tune = ta.multiplier(np.random.default_rng(8), TUNE_V1) if TUNE_V1 else 1
            self.model = {v: e.u[va.CENTRAL] * (tune if v == "tune_v1" else ta.multiplier(rng, 0.05)) for v in ("tune_v1", *MODEL_SHIFTS)}
            S = np.array([self.cells16(self.model[v]) / self.cells16(self.model["tune_v1"]) - 1 for v in MODEL_SHIFTS])
            C = S.T @ S
            C = (C + C.T) / 2
            np.savez(base / "cmodel.npz", C_model=C, C_abs=C * np.outer(self.f16, self.f16))
            e.doc["cmodel"].update(e.pin("cmodel.npz"))
            assert e.run(e.doc) == 0
            self.write_rest(rng)

    def cells16(self, u):
        b = uc.cells16("c", ta.DEFINITION.read_bytes(), ta.FINE_MAP)
        return np.bincount(b.cell_of_union[b.cell_of_union >= 0], weights=(u * VOL).ravel()[b.cell_of_union >= 0])

    def member(self, folder, stem, u, npz, definition="139"):
        return ta.write_member(self.base / folder, stem, u, ta.product_meta("x", npz=npz), definition)

    def write_rest(self, rng):
        base, e, f16, central = self.base, self.e, self.f16, self.e.u[va.CENTRAL]
        ff = np.outer(f16, f16)
        self.asm = asm = e.load()
        # --- events: one at the centre of every union cell that may have one, and some with no true q3 or W
        n = uc.N_UNION
        here = ~np.isin(16 * PUB[IDX[0]] + IDX[1], NO_EVENT) & ~CORNER.ravel()
        xyz = np.array([((ed[:-1] + ed[1:]) / 2)[i] for ed, i in zip(uc.UNION_EDGES, IDX)]).T[here]
        w = ((central * VOL).ravel() / FACTOR[IDX[0]])[here]
        add = xyz[rng.choice(xyz.shape[0], 300, replace=False)].copy()
        add[:150, 3], add[150:, 4] = pj.UNDEFINED, pj.UNDEFINED
        self.xyz = np.vstack([xyz, add]).astype(np.float32)
        self.w = np.concatenate([w, rng.uniform(0.1, 1, 300) * np.median(w) * 30])
        self.fine = np.concatenate([uc.parent_fine()[here], np.full(300, -1)]).astype(np.int32)
        self.prior = self.w * rng.uniform(0.8, 1.2, self.w.size)
        entry = np.arange(self.w.size, dtype=np.uint32)
        meta = {"definition": "139", "input_npz_sha256": e.npz, "n_rows": int(entry.size), "entry_sha256": uc.common.entry_sha256(entry)}
        self.table = {"entry": entry, **{c: self.xyz[:, i] for i, c in enumerate(pj.COLUMN.values())}, "fine_index": self.fine,
                      "w_prior": self.prior, "meta": np.array(json.dumps(meta))}
        put_npz(base / "table.npz", **self.table)
        with np.load(e.rows["central"][va.CENTRAL]["side"]) as z:
            identity = json.loads(str(z["meta"]))["product_identity_sha256"]
        self.column = uc.common.column_meta(entry, entry, "<f8", definition="139", input_npz_sha256=e.npz, table_sha256=sha(base / "table.npz"),
                                            product_identity_sha256=identity)
        put_npz(base / "w.npz", w=self.w, meta=np.array(json.dumps(self.column)))
        # --- the models
        self.rows = {v: self.member("models", f"L-5D-PV_e_{v}", u, e.npz) for v, u in self.model.items()}
        # --- C_resp: made-up members, their record, and the matrix by version 1's own recipe on the cells
        self.resp = {v: central * ta.multiplier(rng) for v in vc.VARIANTS}
        rows = {vc.stem(v): self.member("cresp", vc.stem(v), u, ta.fake(v)) for v, u in self.resp.items()}
        body = ta.manifest_text(rows, base / "cresp").encode()
        head = f'{{"members": 11, "manifest": "/x/class-manifest.tsv:{sha(body)}"}}\nCERTIFIED: cresp139, 11 of 11 rows\n== HOOK RC 0\n'
        record = self.put("record.txt", head.encode() + f"== FILE class-manifest.tsv sha256={sha(body)} bytes={len(body)}\n".encode() + body)
        half = {s: (self.cells16(self.resp[f"{s}_p1"]) - self.cells16(self.resp[f"{s}_m1"])) / 2 for s in vc.bc.PRIMARY}
        C_resp = sum(np.outer(h, h) for h in half.values())
        put_npz(base / "cresp.npz", C_resp=C_resp)
        self.asm_sha = sha(base / "out.npz")
        # --- the run periods
        self.per = {P: central * ta.multiplier(rng) for P in vp.PER}
        self.truth = {P: central * ta.multiplier(rng) for P in vp.PER}
        self.share = {"PA": 0.25, "PB": 0.25, "PC": 0.5}
        npz = {P: ta.fake(P) for P in vp.PER}
        rows = {vp.stem(P, None): self.member("per", vp.stem(P, None), u, npz[P]) for P, u in self.per.items()}
        manifest = self.put("per.tsv", ta.manifest_text(rows, base / "per").encode())
        names = [vp.stem(P, b) for P in vp.PER for b in (None, *vp.cp.BOOT[P])]
        roster = self.put("per-roster.tsv", "\n".join([va.ROSTER_HEADER, "\t".join(va.ROSTER_COLUMNS), *(f"139\tC\tw\t{s}\t{'a' * 64}" for s in names), ""]).encode())
        fine = {P: put_npz(base / f"truth_{P}.npz", xsec_flat=ta.fine_of(u)) for P, u in self.truth.items()}
        g = {P: self.cells16(self.per[P]) / self.cells16(self.truth[P]) for P in vp.PER}
        mean = sum(self.share[P] * g[P] for P in vp.PER)
        k = sum(v ** 2 for v in self.share.values())
        C_per = k / (1 - k) * sum(self.share[P] * np.outer(g[P] / mean - 1, g[P] / mean - 1) for P in vp.PER)
        self.union_truth = {}
        for P in (*vp.PER, "ALL"):
            m = {"schema": "ensemble-union/1", "definition": "139", "period": P, "input_npz_sha256": npz.get(P, ta.fake("ALL")),
                 "product_sha256": sha(fine[P]) if P in fine else "f" * 64}
            u = self.truth.get(P, central)
            self.union_truth[P] = put_npz(base / f"truth_{P}.union.npz", **{f"union_edges_{i}": ed for i, ed in enumerate(uc.UNION_EDGES)},
                                          union_xsec=u, meta=np.array(json.dumps(m)))
        self.hist = {c: (np.ones(uc.FINE_SHAPE) * 5, np.ones(uc.FINE_SHAPE) * 5) for c in pj.CLASSES_C}
        self.hist["bank"][0][2, 3, 4, 5, 1] = 6                # 20 %
        for c in pj.PB_CELLS:
            self.hist["period_PB"][0][c] = 5 * (1 + pj.PB_CELLS[c])
        # --- the inflation
        L = rng.normal(size=(16, 4)) * 0.01 * f16[:, None]
        dC = L @ L.T
        self.dC = (dC + dC.T) / 2
        total = asm["C_e"] + self.dC + asm["C_model_abs"] + C_resp + C_per * ff
        put_npz(base / "infl.npz", C_e=asm["C_e"], C_e_infl=asm["C_e"] + self.dC, DeltaC_e=self.dC, **{pj.fv.REPORTED_F: total})
        self.decl = self.put("DECL.md", b"a declaration")
        self.ruling = self.put("RULING.md", b"a ruling")
        self.go = self.put("GO.md", b"text\nV2-PROJ FIRST NUMBER GO\n")
        # --- the inputs files that name each other
        per_in = self.put("per-in.json", {"parts": {"centrals": {"manifest": manifest, "root": "per"}}, "rosters": [roster],
                                          "truths": {P: self.pin(p) for P, p in fine.items()},
                                          "exposure": self.put("e.json", {"schema": "fd-ct-5b-periods/1", "constants": {"exposure_share": self.share}})})
        cresp_in = self.put("cresp-in.json", {"record": record, "root": "cresp"})
        self.run_doc = {"schema": "v2-cresp-run/1", "definition": "139", "inputs_file_sha256": cresp_in["sha256"],
                        "source_assembly_sha256": self.asm_sha, "outputs_sha256": {"cresp.npz": sha(base / "cresp.npz")}}
        self.per_doc = {"schema": "fd-ct-5b-periods/1", "definition": "139", "C_PL5D": {"C_PL5D_rel": C_per.tolist()}, "inputs_sha256": {
            "inputs_file": per_in["sha256"], "source_assembly": self.asm_sha, "cresp": sha(base / "cresp.npz"), "input_npz": npz,
            "unfolds": {P: {"None": rows[vp.stem(P, None)]["product_sha256"]} for P in vp.PER}, "truths": {P: sha(p) for P, p in fine.items()}}}
        self.label = {"positive_control": {"verdict": "PASS"},
                      "inputs": {"products_sha256": {f"L-5D-PV_e_{v}": r["product_sha256"] for v, r in self.rows.items()}}}
        self.doc = {
            "schema": "v2-projection-inputs/1", "definition": "139", "first_number_go": self.go,
            "assembly": {"inputs": self.pin(base / "INPUTS.json"), "npz": self.pin(base / "out.npz")},
            "central": {"weights": "w.npz", "table": "table.npz"},
            "cresp": {"inputs": cresp_in, "run": self.put("run.json", self.run_doc), "npz": self.pin(base / "cresp.npz")},
            "run_periods": {"inputs": per_in, "readout": self.put("per.json", self.per_doc)},
            "models": {v: {k: str(r[k].relative_to(base)) for k in ("product", "side")} for v, r in self.rows.items()},
            "model_label": self.put("label.json", self.label), "inflation": self.pin(base / "infl.npz"),
            "completeness_ruling": self.ruling}
        self.doc["truths"] = self.truths()

    def truths(self, name="", hist=None, **report) -> dict:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as t:
            for c, (w, d) in (self.hist if hist is None else hist).items():
                b = io.BytesIO()
                np.savez(b, fine_sumw=w, denom_nd=d)
                i = tarfile.TarInfo(c + ".npz")
                i.size = len(b.getvalue())
                t.addfile(i, io.BytesIO(b.getvalue()))
        h = self.put(f"hist{name}.tar", buf.getvalue())
        rep = {"tar_sha256": h["sha256"], "truths": {P: {"union_sha256": sha(p)} for P, p in self.union_truth.items()}, **report}
        return {"report": self.put(f"report{name}.json", rep), "histograms": h, **{P: self.pin(p) for P, p in self.union_truth.items()}}

    def patches(self):
        """The constants that name real files, as this made-up version 2 has them."""
        npz_pb = self.per_doc["inputs_sha256"]["input_npz"]["PB"]
        return [mock.patch.dict(pj.PINS, weights=sha(self.base / "w.npz"), table=sha(self.base / "table.npz"), input_npz=self.e.npz,
                                input_npz_periods_all=ta.fake("ALL"),
                                central_union=self.e.rows["central"][va.CENTRAL]["side_sha256"]),
                mock.patch.dict(pj.MODELS, {v: (r["product_sha256"], r["side_sha256"]) for v, r in self.rows.items()}),
                mock.patch.object(pj, "DECLARATION", self.decl["sha256"]), mock.patch.object(pj, "RULING", self.ruling["sha256"]),
                mock.patch.object(pj, "PB_INPUT", npz_pb), mock.patch.object(pj, "STATUS", pj.MADE_UP),
                mock.patch.dict(uc.ACCEPTED_DECLARATIONS, {self.decl["sha256"]: uc.v2_proj_binnings()})]


READ, SEEN = uc.read_member, {}


def read_once(*a):
    """uc.read_member, once per file and digest: a run reads about 300 members, and the tests make many runs."""
    if a not in SEEN:
        SEEN[a] = READ(*a)
    return SEEN[a]


PIN_FOR, PROJECT, PINNED, PROJECTED = va.pin_for, pj.Stack.project, {}, {}


def pin_once(pins, tail):
    k = (tail, hash(frozenset(pins.items())))
    if k not in PINNED:
        PINNED[k] = PIN_FOR(pins, tail)
    return PINNED[k]


def project_once(self, u):
    """Stack.project, once per member file (whose array ``SEEN`` keeps alive) and set of binnings."""
    if "key" not in vars(self):
        self.key = hash(tuple((b.name, b.n, b.cell_of_union.tobytes()) for b in self.binnings))
    whole = u if u.base is None else u.base
    if not any(whole is r["union_xsec"] or whole is r["union_xsec"].base for r in SEEN.values()):
        return PROJECT(self, u)
    k = (self.key, id(whole))
    if k not in PROJECTED:
        PROJECTED[k] = PROJECT(self, u)
    return PROJECTED[k]


class World(unittest.TestCase):
    """One made-up version 2 and one run on it, shared by the classes below."""
    made = None

    @classmethod
    def setUpClass(cls):
        if World.made is None:
            World.base = Path(tempfile.mkdtemp(prefix="v2proj-")).resolve()
            unittest.addModuleCleanup(shutil.rmtree, World.base, ignore_errors=True)
            World.made = World.m = Made(World.base)
            for p in (*cls.m.patches(), mock.patch.object(uc, "read_member", read_once), mock.patch.object(va, "pin_for", pin_once),
                      mock.patch.object(pj.Stack, "project", project_once)):
                p.start()
                unittest.addModuleCleanup(p.stop)
            try:                                               # a refusal here is a failure of the tests, not an exit
                World.first_run()
            except SystemExit as exc:
                raise AssertionError(f"the good inputs were refused: {exc}") from exc

    @classmethod
    def first_run(cls):
        cls.lists = pj.empty(cls.base / "table.npz", cls.base / "DECL.md", cls.base / "empty")
        cls.m.doc["empty"] = cls.m.pin(cls.base / "empty/empty.json")
        cls.m.doc["replay"] = cls.m.put("replay.json", replay_record())
        commit(cls.base, "GO.md")
        cls.rc, cls.said = cls.go(cls.m.doc, "out")
        cls.controls = json.loads((cls.base / "out/controls.json").read_text())

    @classmethod
    def go(cls, doc, out, name="in.json", uncommitted=(), **pins):
        """One run, with both inputs files committed first, except those named."""
        i = cls.m.put(name, doc)
        commit(cls.base, *(p for p in (name, doc["assembly"]["inputs"]["path"]) if p not in uncommitted))
        with mock.patch.dict(pj.PINS, pins):
            return pj.measure(cls.base / name, i["sha256"], cls.base / out)

    def refused(self, text, doc, **pins):
        with self.assertRaises(SystemExit) as c:
            self.go(doc, "no", **pins)
        self.assertIn(text, str(c.exception))
        self.assertFalse((self.base / "no").exists())

    def fails(self, control, doc, **pins):
        """The control stops the readout: its record alone is written, with no projected value."""
        shutil.rmtree(self.base / "bad", ignore_errors=True)
        rc, _ = self.go(doc, "bad", **pins)
        c = json.loads((self.base / "bad/controls.json").read_text())
        self.assertEqual((rc, c["failed"], c["pass"], [p.name for p in (self.base / "bad").iterdir()]), (3, [control], False, ["controls.json"]))
        return c["controls"][control]

    def doc(self, **over):
        return {**copy.deepcopy(self.m.doc), **over}

    def arrays(self):
        with np.load(self.base / "out/projection.npz") as z:
            return {k: z[k] for k in z.files}


def by_hand(u, name) -> np.ndarray:
    """A binning's integrals from a union density, by plain sums over axes."""
    c = u * VOL
    muon = np.zeros((14, 16))
    np.add.at(muon, PUB, c.sum(axis=(2, 3, 4)))
    muon[[i for i in range(14) for j in range(16) if j < uc.FIRST_REPORTED_PZ[i]],
         [j for i in range(14) for j in range(16) if j < uc.FIRST_REPORTED_PZ[i]]] = 0
    hadron = c.sum(axis=(0, 1))
    low = c[:, :14].sum(axis=(0, 1))                           # p-parallel below 20 GeV/c
    return {"P-pT": muon.sum(1), "P-pz": muon.sum(0), "TOT": np.array([muon.sum()]), "P-Eav": hadron.sum((1, 2)),
            "P-q3": hadron.sum((0, 2)), "P-W": hadron.sum((0, 1)), "J-Eav-q3": hadron.sum(2).ravel(), "J-Eav-W": hadron.sum(1).ravel(),
            "LR": np.array([low[:3, 2].sum(), low[:3, 3:5].sum()]),
            "M205": np.concatenate([muon[i, j:] for i, j in enumerate(uc.FIRST_REPORTED_PZ)])}[name]


class Measure(World):
    def test_the_controls_pass(self):
        self.assertEqual((self.rc, self.said["failed"], self.controls["pass"]), (0, [], True), self.controls["controls"])
        c = self.controls["controls"]
        self.assertEqual(sorted(c), ["1", "2", "3", "4", "5", "7", "seed"])
        self.assertEqual(sorted(c["1"]["max_rel"]), sorted([*va.CLASSES, "cresp", "models", "periods"]))
        self.assertIn("inflation", c["2"]["blocks_max_over_sigma"])
        self.assertIn("C_band_Flux", c["2"]["blocks_max_over_sigma"])
        self.assertEqual(c["4"]["largest"]["bank"], 0.19999999999999996)
        for f in ("projection.npz", "projection.json"):
            self.assertEqual(self.controls["outputs_sha256"][f], sha(self.base / "out" / f))

    def test_the_empty_bins(self):
        self.assertEqual(self.lists, {**{k: 0 for k in uc.v2_proj_binnings()}, "M205": 1})
        a = self.arrays()
        self.assertEqual(a["M205/cells"].size, 203)
        self.assertFalse({EMPTY, BLANK} & set(a["M205/cells"].tolist()))
        v = json.loads((self.base / "out/projection.json").read_text())["views"]["M205"]
        self.assertEqual((v["empty_bins"], v["blank_bins_g_zero"], len(v["labels"])), ([EMPTY], [BLANK], 203))
        self.assertEqual(json.loads((self.base / "empty/binning-M205.json").read_text())["empty"], [EMPTY])

    def test_the_central_values(self):
        """f_B from the events themselves for the muon binnings, g_B from the union density for the others."""
        a, m = self.arrays(), self.m
        per = 1e4 / (ta.FLUX_CV[np.digitize(m.xyz[:, 0], uc.FINE_EDGES[0]) - 1] * NUCLEONS * POT)
        value = m.w * per
        full = np.histogram2d(m.xyz[:, 0], m.xyz[:, 1], bins=[uc.PUBLISHED_PT, uc.UNION_EDGES[1]], weights=value)[0]
        np.testing.assert_allclose(a["P-pT/f"], full.sum(1), rtol=1e-12)
        np.testing.assert_allclose(a["P-pz/f"], full.sum(0), rtol=1e-12)
        np.testing.assert_allclose(a["TOT/f"], full.sum(), rtol=1e-12)
        np.testing.assert_allclose(a["M205/f"], full.ravel()[a["M205/cells"]], rtol=1e-12)
        self.assertGreater(np.max(a["M205/f"] / a["M205/g"]), 1.01)               # the added events matter here
        prior = np.histogram2d(m.xyz[:, 0], m.xyz[:, 1], bins=[uc.PUBLISHED_PT, uc.UNION_EDGES[1]], weights=per * m.prior)[0]
        np.testing.assert_allclose(a["P-pT/prior"], prior.sum(1), rtol=1e-12)
        u = m.e.u[va.CENTRAL]
        for k in uc.v2_proj_binnings():
            g = by_hand(u, k)
            np.testing.assert_allclose(a[f"{k}/g"], g[g > 0], rtol=1e-12, err_msg=k)
            if k not in pj.MUON:
                np.testing.assert_array_equal(a[f"{k}/f"], a[f"{k}/g"])
        on = np.arange(m.w.size) < m.w.size - 300              # the hadronic priors: without the added events, over all 224 bins
        cut = {"P-Eav": (2,), "P-q3": (3,), "P-W": (4,), "J-Eav-q3": (2, 3), "J-Eav-W": (2, 4)}
        for k, axes in cut.items():
            want = np.histogramdd(m.xyz[on][:, axes].astype(float), bins=[uc.UNION_EDGES[i] for i in axes], weights=(per * m.prior)[on])[0].ravel()
            np.testing.assert_allclose(a[f"{k}/prior"], want, rtol=1e-12, err_msg=k)
        doc = json.loads((self.base / "out/projection.json").read_text())
        for k, v in doc["views"].items():
            self.assertEqual("ratio_to_prior" in v, k != "LR")
            if k != "LR":
                np.testing.assert_allclose(v["ratio_to_prior"], a[f"{k}/f"] / a[f"{k}/prior"])
                np.testing.assert_allclose(v["ratio_to_prior_sigma"], np.sqrt(np.diag(a[f"{k}/V"])) / a[f"{k}/prior"])
        share = 1 - np.histogram2d(m.xyz[:-300, 0], m.xyz[:-300, 1], bins=[uc.PUBLISHED_PT, uc.UNION_EDGES[1]], weights=value[:-300])[0].sum(1) / full.sum(1)
        np.testing.assert_allclose(doc["views"]["P-pT"]["added_share"], share, atol=1e-12)
        self.assertAlmostEqual(doc["left_out_share_other_binnings"], value[-300:].sum() / value.sum(), places=12)
        self.assertEqual(doc["added_events"], 300)

    def hand_blocks(self, name) -> dict:
        e, m = self.m.e, self.m
        p = lambda u: by_hand(u, name)[self.keep]
        self.keep = by_hand(e.u[va.CENTRAL], name) > 0
        g = p(e.u[va.CENTRAL])
        out = {"stat": np.cov([p(e.u[f"data_b{b}_j{100 + b}"]) for b in range(1, 25)], rowvar=False, ddof=1), "norm": 0.014 ** 2 * np.outer(g, g)}
        for band, n in ta.sa.EXPECT.items():
            X = np.array([p(e.u[f"S1_{band}_{i}"]) for i in range(n)])
            w = e.w if band == ta.sa.FLUX else np.ones(n)
            Z = X - np.average(X, axis=0, weights=w)
            out[band] = np.einsum("i,ij,ik->jk", w / w.sum(), Z, Z)
        for band in ta.sa.LATERAL_BANDS:
            ends = [e.u[f"lat_{band}_{i}_b-_j-"] for i in (0, 1)]
            if band == ta.sa.MINOS:
                ends = [u * e.scale[i][uc.parent_pt()].reshape(-1, 1, 1, 1, 1) for i, u in enumerate(ends)]
            d = (p(ends[1]) - p(ends[0])) / 2
            out[band] = np.outer(d, d)
        out["resp"] = sum(np.outer(d, d) for d in ((p(m.resp[f"{s}_p1"]) - p(m.resp[f"{s}_m1"])) / 2 for s in vc.bc.PRIMARY))
        out["model"] = sum(np.outer(d, d) for d in (g * (p(m.model[v]) / p(m.model["tune_v1"]) - 1) for v in MODEL_SHIFTS))
        r = {P: p(m.per[P]) / p(m.truth[P]) for P in vp.PER}
        mean, V2 = sum(m.share[P] * r[P] for P in vp.PER), sum(v * v for v in m.share.values())
        out["period"] = sum(V2 / (1 - V2) * m.share[P] * np.outer(d, d) for P in vp.PER for d in [g * (r[P] / mean - 1)])
        cell, whole = uc.cells16("c", ta.DEFINITION.read_bytes(), ta.FINE_MAP).cell_of_union.reshape(SHAPE), e.u[va.CENTRAL]
        W = np.array([p(np.where(cell == R, whole, 0)) / m.f16[R] for R in range(16)]).T
        out["inflation"] = W @ m.dC @ W.T
        return out

    def test_every_covariance_by_hand(self):
        a = self.arrays()
        for name in ("P-pT", "TOT", "J-Eav-W", "P-q3", "LR", "M205"):
            V = np.atleast_2d(sum(np.atleast_2d(b) for b in self.hand_blocks(name).values()))
            s = a[f"{name}/f"] / a[f"{name}/g"]
            self.assertEqual(bool(np.any(s != 1)), name in pj.MUON)
            V = V * np.outer(s, s)
            sig = np.sqrt(np.diag(V))
            self.assertLess(np.max(np.abs(a[f"{name}/V"] - V) / np.outer(sig, sig)), 1e-9, name)
        X = np.array([by_hand(self.m.e.u[f"data_b{b}_j{100 + b}"], "M205") for b in range(1, 25)])[:, by_hand(self.m.e.u[va.CENTRAL], "M205") > 0]
        np.testing.assert_allclose(a["M205/X_stat"], X * s, rtol=1e-12)
        np.testing.assert_allclose(a["M205/V_stat"], np.cov(X * s, rowvar=False, ddof=1), rtol=1e-9, atol=1e-12 * a["M205/V_stat"].max())

    def test_each_blocks_own_uncertainty(self):
        v = json.loads((self.base / "out/projection.json").read_text())["views"]
        groups = v["P-W"]["sigma_by_block"]
        self.assertEqual(sorted(groups), ["C_PL5D", "C_model", "C_resp", "detector", "flux", "inflation", "interaction", "lateral",
                                          "normalization", "seed", "stat"])
        for k in v:
            total = np.sqrt(sum(np.array(x) ** 2 for x in v[k]["sigma_by_block"].values()))
            np.testing.assert_allclose(total, v[k]["sigma"], rtol=1e-10)
            np.testing.assert_allclose(np.diag(v[k]["correlation"]), 1)
        names = list(v["M205"]["sigma_of_each_block"])
        self.assertTrue({"C_stat", "C_seed", "C_band_Flux", "C_model", "C_resp", "C_PL5D", "inflation"} <= set(names), names)
        self.assertGreater(len(names), 40)                     # every band by itself, not a group of them
        for k in v:
            self.assertEqual(list(v[k]["sigma_of_each_block"]), names)
            each = np.array([v[k]["sigma_of_each_block"][n] for n in names])
            self.assertEqual(each.shape, (len(names), len(v[k]["cells"])))
            for group, sigma in v[k]["sigma_by_block"].items():
                rows = [i for i, n in enumerate(names) if pj.group_of(n) == group]
                np.testing.assert_allclose(np.sqrt((each[rows] ** 2).sum(0)), sigma, rtol=1e-12, atol=0)
        s205 = np.array(v["M205"]["f_B"]) / np.array(v["M205"]["g_B"])
        self.assertGreater(np.abs(s205 - 1).max(), 1e-6)
        np.testing.assert_allclose(v["M205"]["sigma_of_each_block"]["C_stat"], np.sqrt(np.diag(self.arrays()["M205/V_stat"])), rtol=1e-12)
        h = self.hand_blocks("P-pT")
        s = np.array(v["P-pT"]["f_B"]) / v["P-pT"]["g_B"]
        for block, key in (("C_PL5D", "period"), ("inflation", "inflation"), ("C_model", "model"), ("flux", ta.sa.FLUX)):
            np.testing.assert_allclose(v["P-pT"]["sigma_by_block"][block], s * np.sqrt(np.diag(h[key])), rtol=1e-9)

    def test_the_hadronic_prior_covers_all_224_muon_bins(self):
        """One event moved to a muon bin that MINERvA does not report still counts there, and not in the 205."""
        pt, pz = self.m.table["truth_pt"].copy(), self.m.table["truth_pz"].copy()
        pt[7], pz[7] = 3.0, 1.6
        _, pins = self.other_weights(truth_pt=pt, truth_pz=pz)
        with np.load(self.m.e.rows["central"][va.CENTRAL]["side"]) as z:
            side = json.loads(str(z["meta"]))
        with mock.patch.dict(pj.PINS, pins):
            ev = pj.central_sums({"weights": self.base / "w3.npz", "table": self.base / "t3.npz"}, side, ta.FLUX_CV)
        per = 1e4 / (ta.FLUX_CV[np.digitize(pt, uc.FINE_EDGES[0]) - 1] * NUCLEONS * POT) * self.m.prior
        for k, v in ev["hadron_prior"].items():
            self.assertAlmostEqual(v.sum() / per[:-300].sum(), 1, places=12, msg=k)
        self.assertGreater(ev["prior"][16 * 13], 0)            # bin (13, 0), which is not reported

    def test_neighbouring_bins(self):
        v = json.loads((self.base / "out/projection.json").read_text())["views"]
        self.assertEqual({k for k in v if "neighbours" in v[k]}, set(pj.HADRON))
        n = v["J-Eav-W"]["neighbours"]                         # 7 x 6 bins: 7 x 5 pairs along W and 6 x 6 along E_avail
        self.assertEqual((len(n["pairs"]), n["pairs"][:3]), (71, [[0, 1], [0, 6], [1, 2]]))
        self.assertNotIn([5, 6], n["pairs"])                   # the last W bin and the next row's first
        R = np.array(v["J-Eav-W"]["correlation"])
        np.testing.assert_allclose(n["correlation"], [R[a, b] for a, b in n["pairs"]], rtol=1e-12)
        self.assertEqual(n["median"], float(np.median(n["correlation"])))
        self.assertEqual(v["P-Eav"]["neighbours"]["pairs"], [[i, i + 1] for i in range(6)])
        V = np.array([[4.0, 1, 0], [1, 1, 0.5], [0, 0.5, 1]])  # a blank bin has no pair: cells 0, 1, 3 of 2 x 2
        self.assertEqual(pj.neighbours(np.array([0, 1, 3]), (2, 2), V), {"pairs": [[0, 1], [1, 3]], "correlation": [0.5, 0.5], "median": 0.5})

    # ---------------------------------------------------------------- the order and the gates

    def test_the_go_is_a_committed_line(self):
        good = (self.base / "GO.md").read_bytes()
        self.refused("go2.md is not committed", self.doc(first_number_go=self.m.put("go2.md", good)))
        with tempfile.TemporaryDirectory() as t:               # outside any repository
            (Path(t) / "GO.md").write_bytes(good)
            self.refused("GO.md is not committed", self.doc(first_number_go={"path": f"{t}/GO.md", "sha256": sha(Path(t) / "GO.md")}))
        no_line = self.m.put("go3.md", b"V2-PROJ FIRST NUMBER GO is not given\n")
        commit(self.base, "go3.md")
        self.refused("has no line", self.doc(first_number_go=no_line))
        self.refused("go3.md differs from the committed one", self.doc(first_number_go=self.m.put("go3.md", good)))

    def test_both_inputs_files_are_committed(self):
        self.refused("in-new.json is not committed", self.doc(), name="in-new.json", uncommitted=["in-new.json"])
        new = self.m.put("INPUTS-new.json", (self.base / "INPUTS.json").read_bytes())
        doc = self.doc(assembly={**self.m.doc["assembly"], "inputs": new})
        self.refused("INPUTS-new.json is not committed", doc, uncommitted=["INPUTS-new.json"])
        self.assertEqual(self.go(doc, "committed")[0], 0)      # the same file, committed

    def test_the_normalization_is_the_declared_one(self):
        for q in (0.02, 0.0140001):
            self.refused(f"normalization uncertainty is {q}; the declaration says 0.014",
                         self.doc(assembly=self.other_assembly(normalization_fraction=q)))

    def test_the_replay_record(self):
        """More than its "pass": the bins, the files and both differences."""
        def no(text, **change):
            self.refused(text, self.doc(replay=self.m.put("x", {k: v for k, v in {**replay_record(), **change}.items() if v is not None})))
        files = replay_record()["inputs_sha256"]
        for change in ({"bins": 204}, {"bins": None}, {"inputs_sha256": None}, {"inputs_sha256": {**files, "weights.npz": "0" * 64}},
                       {"inputs_sha256": {k: v for k, v in files.items() if k in pj.V1}}):
            no("not of the 205 bins and version 1's pinned files", **change)
        for k in ("values_max_rel", "dropped_share_max_abs"):
            for v in (2e-9, -1e-12, None, True, "0"):
                no(f"the replay's {k} is", **{k: v})
        with self.assertRaises(SystemExit):
            pj.check_replay({**replay_record(), "values_max_rel": float("nan")})

    def test_the_number_of_replicas(self):
        r = json.loads((self.base / "out/projection.json").read_text())
        self.assertEqual((r["n_stat"], r["status"], self.controls["status"], pj.N_STAT), (24, "MADE-UP NUMBERS", "MADE-UP NUMBERS", 2000))
        source = Path(pj.__file__).read_text()                 # the real program's status, which no option changes
        self.assertEqual([x.split("#")[0].strip() for x in source.splitlines() if x.lstrip().startswith("STATUS =")], ['STATUS = "PRELIMINARY"'])
        with mock.patch.object(pj, "STATUS", "PRELIMINARY"):
            self.refused("the assembly has 24 statistical replicas; the declaration says 2000", self.doc())
            with mock.patch.object(pj, "N_STAT", 24):          # the declared number passes
                self.assertEqual(self.go(self.doc(), "declared")[0], 0)
            self.assertEqual(json.loads((self.base / "declared/projection.json").read_text())["status"], "PRELIMINARY")

    def test_the_gates(self):
        for bad in ({"pass": False}, {"code_sha256": {}}, {"schema": "x"}):
            good = json.loads((self.base / "replay.json").read_text())
            self.refused("control 6 has not passed with this code", self.doc(replay=self.m.put("x", {**good, **bad})))
        self.refused("ruling is not the director's", self.doc(completeness_ruling=self.m.put("x", b"another")))
        self.refused("definition '135'", self.doc(definition="135"))
        self.refused("has keys", {k: v for k, v in self.doc().items() if k != "inflation"})
        with mock.patch.dict(uc.ACCEPTED_DECLARATIONS, clear=True):
            self.refused("no accepted declaration allows this projection", self.doc())
        self.assertEqual(self.controls["pass"], True)
        with self.assertRaises(SystemExit):
            self.go(self.doc(), "out")                         # it exists

    def test_the_lists_come_from_the_table(self):
        e = json.loads((self.base / "empty/empty.json").read_text())
        for change in ({"table_sha256": "0" * 64}, {"declaration_sha256": "0" * 64}, {"schema": "x"},
                       {"binnings": {k: v for k, v in e["binnings"].items() if k != "LR"}}):
            self.refused("is not this declaration's list", self.doc(empty=self.m.put("empty/x.json", {**e, **change})))
        b = copy.deepcopy(e["binnings"])
        b["M205"]["empty"] = []
        self.refused("its file and empty.json's list differ", self.doc(empty=self.m.put("empty/x.json", {**e, "binnings": b})))
        b["M205"]["empty_sha256"] = pj.sha(b"[]")              # a consistent list, but not the file's
        self.refused("its file and empty.json's list differ", self.doc(empty=self.m.put("empty/x.json", {**e, "binnings": b})))
        b["M205"], b["P-W"] = e["binnings"]["M205"], {**e["binnings"]["P-q3"]}
        self.refused("its file and empty.json's list differ", self.doc(empty=self.m.put("empty/x.json", {**e, "binnings": b})))

    def test_a_bin_that_only_the_lists_call_empty(self):
        """Bin (1, 15) has events of zero weight: listed as empty in both files, it is still refused."""
        shutil.copytree(self.base / "empty", self.base / "empty3")
        self.addCleanup(shutil.rmtree, self.base / "empty3")
        e = json.loads((self.base / "empty3/empty.json").read_text())
        b = json.loads((self.base / "empty3/binning-M205.json").read_text())
        b["empty"], b["keep"] = [EMPTY, BLANK], [c for c in b["keep"] if c != BLANK]
        e["binnings"]["M205"] = {**self.m.put("empty3/binning-M205.json", b), "path": "binning-M205.json", "empty": b["empty"],
                                 "empty_sha256": pj.sha(json.dumps(b["empty"]).encode())}
        self.refused("not the bins in which the table has no event", self.doc(empty=self.m.put("empty3/empty.json", e)))

    def test_the_tables_columns(self):
        t = self.m.table
        for k, bad, text in (("w_prior", np.float64(1.0), "another length"), ("fine_index", t["fine_index"][:-1], "another length"),
                             ("truth_q3", t["truth_q3"][:, None], "another length"), ("truth_pt", None, "not finite"),
                             ("truth_pz", None, "not finite"), ("w_prior", None, "not finite")):
            if bad is None:
                bad = t[k].copy()
                bad[7] = np.nan
            doc, pins = self.other_weights(**{k: bad})
            self.refused(f"the kinematics table's {k} ", doc, **pins)
            self.refused(text, doc, **pins)

    def test_a_restricted_list(self):
        """An event outside LR's region (p-parallel above 20 GeV/c) does not fill its bin."""
        def lr(pz):
            t = {"entry": np.arange(1), **{c: np.array([x], "f4") for c, x in zip(pj.COLUMN.values(), (1.0, pz, 0.2, 0.5, 1.2))}}
            return pj.empty_bins(t)["LR"]
        self.assertEqual((lr(19.0), lr(21.0)), ([1], [0, 1]))

    def test_unreported_muon_bins_stay_out(self):
        full, k = np.ones(224), uc.v2_proj_binnings()
        cells = {"M205": np.array(k["M205"]["reported"]), "P-pT": np.arange(14), "P-pz": np.arange(16), "TOT": np.arange(1)}
        v = pj.muon_views(full, cells)
        self.assertEqual((v["TOT"].tolist(), v["P-pT"].tolist()), ([205], [16 - f for f in uc.FIRST_REPORTED_PZ]))
        self.assertEqual(v["P-pz"].sum(), 205)

    def test_an_empty_bin_that_holds_a_value(self):
        t = {**self.m.table, "truth_W": np.where(self.m.table["truth_W"] > 3, np.float32(2.5), self.m.table["truth_W"])}
        p = put_npz(self.base / "t2.npz", **t)
        with mock.patch.dict(pj.PINS, table=sha(p)):
            pj.empty(p, self.base / "DECL.md", self.base / "empty2")
            self.addCleanup(shutil.rmtree, self.base / "empty2")
            self.refused("a bin with no event in the table holds a value", self.doc(
                empty=self.m.pin(self.base / "empty2/empty.json"), central={"weights": "w.npz", "table": "t2.npz"}))

    # ---------------------------------------------------------------- the inputs

    def other_assembly(self, klass=None, rows=None, **over) -> dict:
        """The assembly's inputs file with one class's files or another value changed, and an assembly that names it."""
        d = {**copy.deepcopy(self.m.e.doc), **over}
        if klass:
            d["classes"][klass] = self.m.e.klass(klass, rows, tag="x")
        i = self.m.put("INPUTS2.json", d)
        meta = {**json.loads(str(self.m.asm["meta"])), "inputs_file_sha256": i["sha256"]}
        p = put_npz(self.base / "out2.npz", **{**self.m.asm, "meta": np.array(json.dumps(meta))})
        return {"inputs": i, "npz": self.m.pin(p)}

    def named(self, a) -> dict:
        """The projection's inputs with the assembly ``a``, which C_resp and the run periods name too."""
        run = self.m.put("run2.json", {**self.m.run_doc, "source_assembly_sha256": a["npz"]["sha256"]})
        per = copy.deepcopy(self.m.per_doc)
        per["inputs_sha256"]["source_assembly"] = a["npz"]["sha256"]
        return self.doc(assembly=a, cresp={**self.m.doc["cresp"], "run": run},
                        run_periods={**self.m.doc["run_periods"], "readout": self.m.put("per2.json", per)})

    def test_a_weight_only_universe_summed_with_completeness_1(self):
        """RULING-COMPLETENESS-1222: only the union histogram may be used. A side file made from the per-event weights with
        completeness 1 is off by c in each fine cell, and is refused."""
        stem = "S1_Flux_0"
        c = np.ones(uc.N_FINE)
        c[:: 7] = 1 + 1e-6                                     # far below the 0.7 % that was measured
        old = self.m.e.rows["universe"][stem]
        with np.load(old["side"]) as z:
            a = {k: z[k] for k in z.files}
        a["union_xsec"] = a["union_xsec"] * c[uc.parent_fine()].reshape(SHAPE)
        side = put_npz(self.base / "universe/alt" / f"{stem}.union.npz", **a)
        self.refused("S1_Flux_0: C-UNION (a)", self.doc(assembly=self.other_assembly(
            "universe", {**self.m.e.rows["universe"], stem: {**old, "side": side, "side_sha256": sha(side)}})))
        meta = {**self.m.column, "product_identity_sha256": "0" * 64}   # and no other member's weights are summed over events
        p = put_npz(self.base / "w2.npz", w=self.m.w, meta=np.array(json.dumps(meta)))
        self.refused("only its own per-event weights", self.doc(central={"weights": "w2.npz", "table": "table.npz"}), weights=sha(p))

    def test_other_members_than_the_assemblys(self):
        rows = dict(self.m.e.rows["stat"])
        a, b = "data_b1_j101", "data_b2_j102"
        with mock.patch.dict(ta.NORMALIZATION, data_pot=POT, n_nucleons=NUCLEONS):
            rows[a] = ta.write_member(self.base / "stat/alt", a, self.m.e.u[b] * 1.01, ta.product_meta("stat", b=1, npz=self.m.e.npz, bkg=self.m.e.bkg), "139")
        self.refused("not the ones the assembly read", self.doc(assembly=self.other_assembly("stat", rows)))
        self.refused("the central's union histogram is not the declared one", self.doc(), central_union="0" * 64)
        self.refused("assembly of the declared central", self.doc(), input_npz="0" * 64)
        self.refused("not made from this inputs file", self.doc(assembly={**self.m.doc["assembly"], "inputs": self.m.put("x", {**self.m.e.doc, "n_stat": 24, "seed_tag": "S2"})}))

    def test_a_seed_that_changes_something_stops(self):
        rows, stem = dict(self.m.e.rows["seed"]), "S1seed48_b3_j103"
        with mock.patch.dict(ta.NORMALIZATION, data_pot=POT, n_nucleons=NUCLEONS):
            rows[stem] = ta.write_member(self.base / "seed/alt", stem, self.m.e.u[stem] * (1 + 1e-9), ta.product_meta("seed", seed=48, b=3, npz=self.m.e.npz, bkg=self.m.e.bkg), "139")
        a = self.other_assembly("seed", rows)
        with np.load(self.base / "out2.npz") as z:
            arr = {k: z[k] for k in z.files}
        meta = json.loads(str(arr["meta"]))
        meta["members_sha256"][stem] = {"product": rows[stem]["product_sha256"], "side": rows[stem]["side_sha256"]}
        a["npz"] = self.m.pin(put_npz(self.base / "out2.npz", **{**arr, "meta": np.array(json.dumps(meta))}))
        self.assertFalse(self.fails("seed", self.named(a))["same"])

    def test_the_added_classes_name_this_assembly(self):
        for change in ({"source_assembly_sha256": "0" * 64}, {"inputs_file_sha256": "0" * 64}, {"outputs_sha256": {"cresp.npz": "0" * 64}}, {"definition": "135"}):
            self.refused("C_resp's run.json is not for this", self.doc(cresp={**self.m.doc["cresp"], "run": self.m.put("x", {**self.m.run_doc, **change})}))
        for k in ("source_assembly", "inputs_file", "cresp"):
            d = copy.deepcopy(self.m.per_doc)
            d["inputs_sha256"][k] = "0" * 64
            self.refused("the run-period readout is not for this", self.doc(run_periods={**self.m.doc["run_periods"], "readout": self.m.put("x", d)}))
        d = copy.deepcopy(self.m.per_doc)
        d["inputs_sha256"]["unfolds"]["PB"]["None"] = "0" * 64
        self.refused("PB's central is not the one the readout used", self.doc(run_periods={**self.m.doc["run_periods"], "readout": self.m.put("x", d)}))
        d = copy.deepcopy(self.m.label)
        d["positive_control"]["verdict"] = None
        self.refused("the C_model readout has no verdict", self.doc(model_label=self.m.put("x", d)))
        d = copy.deepcopy(self.m.label)
        d["inputs"]["products_sha256"]["L-5D-PV_e_nuwro"] = "0" * 64
        self.refused("not of these four unfolds", self.doc(model_label=self.m.put("x", d)))

    def test_the_truths(self):
        t = self.m.doc["truths"]
        swap = {**t, "PA": t["PB"], "PB": t["PA"]}
        self.refused("is not the report's", self.doc(truths=swap))
        rep = {"tar_sha256": t["histograms"]["sha256"], "truths": {P: {"union_sha256": swap[P]["sha256"]} for P in self.m.union_truth}}
        self.refused("of another period", self.doc(truths={**swap, "report": self.m.put("x", rep)}))
        self.refused("histograms are not the ones", self.doc(truths={**t, "report": self.m.put("x", {**rep, "tar_sha256": "0" * 64})}))
        with np.load(self.m.union_truth["PC"]) as z:
            a = {k: z[k] for k in z.files}

        def other(which="PC", **kw):
            p = self.m.pin(put_npz(self.base / "tc.npz", **{**a, **kw}))
            r = {"tar_sha256": t["histograms"]["sha256"], "truths": {P: {"union_sha256": (p if P == which else t[P])["sha256"]} for P in self.m.union_truth}}
            return self.doc(truths={**t, which: p, "report": self.m.put("x", r)})
        u = a["union_xsec"].copy()
        u[5, 5, 1, 1, 1] *= 1 + 1e-10
        self.refused("control 2: PC's union truth does not re-sum", other(union_xsec=u))
        m = json.loads(str(a["meta"]))
        self.refused("was not split from the truth", other(meta=np.array(json.dumps({**m, "product_sha256": "0" * 64}))))
        self.refused("of another period", other(meta=np.array(json.dumps({**m, "definition": "135"}))))
        for npz in (self.m.e.npz, ta.fake("PC")):              # all periods together: neither the central's input nor one period's
            self.refused("ALL's union truth is of another period", other("ALL", meta=np.array(json.dumps({**m, "period": "ALL", "input_npz_sha256": npz}))))
        self.refused("not on the union grid", other(union_edges_0=a["union_edges_0"] * 1.0001))
        u = np.where(IDX[4].reshape(SHAPE) == 0, 0, a["union_xsec"])               # the first W bin: T_X = 0 where g_B > 0
        fine = put_npz(self.base / "tcf.npz", xsec_flat=ta.fine_of(u))
        i = json.loads((self.base / "per-in.json").read_text())
        i["truths"]["PC"] = self.m.pin(fine)
        i = self.m.put("per-in2.json", i)
        r = copy.deepcopy(self.m.per_doc)
        r["inputs_sha256"].update(inputs_file=i["sha256"])
        r["inputs_sha256"]["truths"]["PC"] = sha(fine)
        d = other(union_xsec=u, meta=np.array(json.dumps({**m, "product_sha256": sha(fine)})))
        self.refused("zero in a filled bin", {**d, "run_periods": {"inputs": i, "readout": self.m.put("per3.json", r)}})

    # ---------------------------------------------------------------- the controls

    def test_control_2_the_values(self):
        f = self.m.asm["f"].copy()
        f[3] *= 1 + 1e-9
        got = self.fails("2", self.named({**self.m.doc["assembly"], "npz": self.m.pin(put_npz(self.base / "out3.npz", **{**self.m.asm, "f": f}))}))
        self.assertAlmostEqual(got["f_max_rel"], 1e-9, places=13)
        self.assertLess(max(got["blocks_max_over_sigma"].values()), 1e-10)

    def test_the_models_label_changes_no_block(self):
        base = json.loads((self.base / "out/projection.json").read_text())
        for verdict in ("FAIL", "NOT_POWERED"):
            label = {**self.m.label, "positive_control": {"verdict": verdict}}
            self.assertEqual(self.go(self.doc(model_label=self.m.put("label2.json", label)), verdict)[0], 0)
            r = json.loads((self.base / verdict / "projection.json").read_text())
            self.assertEqual((base["notes"]["C_model"], r["notes"]["C_model"]), ("positive control: PASS", f"positive control: {verdict}"))
            self.assertEqual(r["views"], base["views"])
            self.assertGreater(min(r["views"]["P-W"]["sigma_of_each_block"]["C_model"]), 0)

    def test_control_2(self):
        with np.load(self.base / "infl.npz") as z:
            good = {k: z[k] for k in z.files}
        for key, what in (("DeltaC_e", "inflation"), (pj.fv.REPORTED_F, "total"), ("C_e", "C_e of the inflation file")):
            bad = good[key].copy()
            bad[3, 3] *= 1 + 1e-6
            c = {**good, key: bad}
            if key == "C_e":
                c["C_e_infl"] = bad + good["DeltaC_e"]
            got = self.fails("2", self.doc(inflation=self.m.pin(put_npz(self.base / "x.npz", **c))))["blocks_max_over_sigma"]
            self.assertGreater(got[what], 1e-10)
            self.assertLess(max(v for k, v in got.items() if k not in (what, "inflation")), 1e-10)
        nan = good["DeltaC_e"].copy()
        nan[3, 3] = np.nan                                     # not the first of the blocks: max() would pass over it
        total = good[pj.fv.REPORTED_F].copy()
        total[3, 3] = np.inf
        for key, bad, what in (("DeltaC_e", good["DeltaC_e"][:15, :15], "inflation"), ("DeltaC_e", nan, "inflation"), (pj.fv.REPORTED_F, total, "total")):
            got = self.fails("2", self.doc(inflation=self.m.pin(put_npz(self.base / "x.npz", **{**good, key: bad}))))["blocks_max_over_sigma"]
            self.assertEqual([k for k, v in got.items() if v == "infinite"], [what])
        d = copy.deepcopy(self.m.per_doc)
        d["C_PL5D"]["C_PL5D_rel"][2][2] *= 1 + 1e-5
        self.fails("2", self.doc(run_periods={**self.m.doc["run_periods"], "readout": self.m.put("x", d)}))

    def other_weights(self, **over):
        t = {**self.m.table, **over}
        p = put_npz(self.base / "t3.npz", **{k: v for k, v in t.items() if k != "w"})
        q = put_npz(self.base / "w3.npz", w=over.get("w", self.m.w), meta=np.array(json.dumps({**self.m.column, "table_sha256": sha(p)})))
        e = json.loads((self.base / "empty/empty.json").read_text())
        doc = self.doc(central={"weights": "w3.npz", "table": "t3.npz"}, empty=self.m.put("empty/x.json", {**e, "table_sha256": sha(p)}))
        return doc, {"weights": sha(q), "table": sha(p)}

    def test_control_3(self):
        w = self.m.w.copy()
        cell = pj.muon_cell(self.m.xyz[:, 0], self.m.xyz[:, 1])
        w[(cell == 100) & (self.m.fine >= 0)] *= 1.002
        doc, pins = self.other_weights(w=w)
        self.assertAlmostEqual(self.fails("3", doc, **pins)["max_rel"], 0.002, places=9)

    def test_the_left_out_share_is_of_events(self):
        """The events of one bin sum to 0.05 % more than the union histogram: control 3 allows it, and the share doesn't count it."""
        w = self.m.w.copy()
        w[(pj.muon_cell(self.m.xyz[:, 0], self.m.xyz[:, 1]) == 100) & (self.m.fine >= 0)] *= 1.0005
        doc, pins = self.other_weights(w=w)
        self.assertEqual(self.go(doc, "share", **pins)[0], 0)
        value = w / ta.FLUX_CV[np.digitize(self.m.xyz[:, 0], uc.FINE_EDGES[0]) - 1]
        share = value[-300:].sum() / value.sum()
        mixed = 1 - (self.m.e.u[va.CENTRAL] * VOL).sum() / (value.sum() * 1e4 / (NUCLEONS * POT))
        self.assertGreater(abs(mixed - share), 1e-7)           # what the union histogram over the events would give
        self.assertAlmostEqual(json.loads((self.base / "share/projection.json").read_text())["left_out_share_other_binnings"], share, places=12)

    def test_small_shares_keep_their_digits(self):
        """The real share is about 1e-4 of 33 million events, where 1 - on_grid / all was off by more than the checker's 1e-12 relative."""
        w, on = self.m.w.copy(), self.m.fine >= 0
        w[~on] *= 1e-7
        doc, pins = self.other_weights(w=w)
        self.assertEqual(self.go(doc, "small", **pins)[0], 0)
        got = json.loads((self.base / "small/projection.json").read_text())
        value, pt, pz = w / ta.FLUX_CV[np.digitize(self.m.xyz[:, 0], uc.FINE_EDGES[0]) - 1], pj.bin_of(self.m.xyz[:, 0], pj.PT), pj.bin_of(self.m.xyz[:, 1], pj.PZ)
        self.assertLess(got["left_out_share_other_binnings"], 1e-7)
        np.testing.assert_allclose(got["left_out_share_other_binnings"], value[~on].sum() / value.sum(), rtol=1e-12)
        inside = np.isin(16 * pt + pz, uc.v2_proj_binnings()["M205"]["reported"])
        for k, b, n in (("P-pT", pt, 14), ("P-pz", pz, 16), ("TOT", np.zeros(pt.size, int), 1)):
            want = np.bincount(b[inside & ~on], value[inside & ~on], n) / np.bincount(b[inside], value[inside], n)
            np.testing.assert_allclose(got["views"][k]["added_share"], want, rtol=1e-12, atol=0, err_msg=k)

    def test_events_the_declaration_does_not_cover(self):
        W = self.m.table["truth_W"].copy()
        W[-1] = 200.0                                          # defined, and off the grid
        doc, pins = self.other_weights(truth_W=W)
        self.refused("the declaration does not cover them", doc, **pins)
        W = self.m.table["truth_W"].copy()
        W[5] = pj.UNDEFINED                                    # undefined, but inside the fine grid
        doc, pins = self.other_weights(truth_W=W)
        self.refused("the declaration does not cover them", doc, **pins)
        doc, pins = self.other_weights(w=np.where(np.arange(self.m.w.size) == 3, -1.0, self.m.w))
        self.refused("a value that is negative", doc, **pins)

    def test_control_4(self):
        def run(change):
            h = {k: (w.copy(), d.copy()) for k, (w, d) in self.m.hist.items()}
            change(h)
            return self.fails("4", self.doc(truths=self.m.truths("x", h)))["failed"]
        two = list(pj.PB_CELLS)

        def cell(k, c, v):
            return lambda h: h[k][0].__setitem__(c, 5 * (1 + v))
        self.assertIn("1 cells over", run(cell("period_PA", (0, 0, 0, 0, 0), 1.01e-3))["period_PA"])
        self.assertEqual(list(run(cell("period_ALL", (0, 0, 0, 0, 0), -1.01e-3))), ["period_ALL"])
        self.assertEqual(list(run(cell("period_PA", two[0], pj.PB_CELLS[two[0]]))), ["period_PA"])
        self.assertIn("(5, 5, 0, 0, 0)", run(cell("period_PB", (5, 5, 0, 0, 0), 1.01e-3))["period_PB"])        # a third cell
        self.assertIn(str(two[1]), run(cell("period_PB", two[1], 1.3e-3))["period_PB"])                       # a larger value
        self.assertEqual(run(lambda h: h.pop("detector")), {"detector": "not measured"})
        self.assertEqual(run(lambda h: h["bank"][1].__setitem__((1, 1, 1, 1, 1), 0)), {"bank": "weight in a cell without a denominator"})
        with mock.patch.object(pj, "PB_INPUT", "0" * 64):
            self.assertEqual(list(self.fails("4", self.doc())["failed"]), ["period_PB"])

    def test_values_that_are_not_finite(self):
        nan, inf = float("nan"), float("inf")
        self.assertEqual(pj.finite({"a": [1.5, nan, np.float64(inf)], "b": {"c": -inf, "d": "x", "e": 3, "f": True}}),
                         {"a": [1.5, "not a number", "infinite"], "b": {"c": "infinite", "d": "x", "e": 3, "f": True}})
        self.assertEqual([pj.within(1, *v) for v in ((0, 1), (0, 1.1), (0, nan), (nan, 0), (0, inf))], [True, False, False, False, False])
        I = np.eye(2)
        self.assertEqual([pj.scaled_max(*x) for x in ((I, I * nan, I), (I * inf, I, I), (np.eye(3), I, I))], [inf] * 3)
        self.assertAlmostEqual(pj.scaled_max(I * 4, I * 5, I * 4), 0.25)
        with self.assertRaises(ValueError):                    # projection.json never holds one
            pj.dump({"x": nan})

    def test_control_7_and_the_sums(self):
        self.assertIsNone(pj.matrix_problem(np.eye(3)))
        self.assertEqual(pj.matrix_problem(np.array([[1, 0.1], [0, 1.0]])), "not symmetric")
        self.assertEqual(pj.matrix_problem(np.array([[1, np.nan], [np.nan, 1]])), "not finite")
        said = pj.matrix_problem(np.diag([3e-78, 2e-78, -6e-86]))
        self.assertEqual(said, "smallest eigenvalue -2.0e-08 of the largest")      # the ratio, and no covariance value
        self.assertEqual(pj.matrix_problem(-np.eye(2)), "no positive eigenvalue")
        self.assertIn("eigenvalue", pj.matrix_problem(np.diag([1, 1, -1e-11])))
        self.assertIsNone(pj.matrix_problem(np.diag([1, 1, -1e-13])))
        self.assertEqual((pj.rel_max([1, 0], [1, 0]), pj.rel_max([1, 1e-300], [1, 0]), pj.rel_max([1, np.nan], [1, 1])), (0, np.inf, np.inf))
        self.assertAlmostEqual(pj.rel_max([1, 2.2], [1, 2]), 0.1)
        real = pj.muon_views
        with mock.patch.object(pj, "muon_views", lambda full, cells: {**real(full, cells), "P-pT": real(full, cells)["P-pT"] * (1 + 1e-11)}):
            self.assertGreater(self.fails("5", self.doc())["from_M205_max_rel"]["P-pT"], 1e-12)

    def test_control_5_the_unreported_bins_and_the_hadronic_sums(self):
        grid = uc.grid

        def leak(name, *a, **k):                               # 2e-9 of the total in the muon bin (13, 0), which is not reported
            b = grid(name, *a, **k)
            if name != "M224":
                return b
            return mock.Mock(project=lambda u: (lambda v: v + 2e-9 * v.sum() * (np.arange(224) == 208))(b.project(u)))
        with mock.patch.object(uc, "grid", leak):
            got = self.fails("5", self.doc())
        self.assertAlmostEqual(got["outside_205_share"], 2e-9, places=14)
        self.assertLess(max(got["against_TOT"].values()), 1e-10)
        project = pj.Stack.project
        for k in pj.HADRON:                                    # one hadronic view 2e-9 above TOT
            def more(stack, u):
                n = [b.name for b in stack.binnings].index(k)
                v = project(stack, u).copy()
                v[stack.start[n]:stack.start[n + 1]] *= 1 + 2e-9
                return v
            with mock.patch.object(pj.Stack, "project", more):
                got = self.fails("5", self.doc())
            self.assertEqual([x for x, v in got["against_TOT"].items() if v > 1e-9], [k])
            self.assertLess(abs(got["outside_205_share"]), 1e-10)

    def test_a_muon_bin_edge(self):
        """The bins are np.histogram's: closed below, and the last one closed above too."""
        pt = np.array([0, 0.075, 4.5, 4.6, -1, 1.0, 0.07])
        self.assertEqual(pj.muon_cell(pt, np.array([1.5, 2.0, 60, 30, 30, 1.4, 60.0])).tolist(), [0, 17, 223, -1, -1, -1, 15])
        self.assertEqual(pj.per_weight(np.array([0.0699, 0.07, 0.0749]), np.arange(1.0, 15), 2.0, 5.0).tolist(), [1000, 500, 500])


class Replay(unittest.TestCase):
    """Control 6 on a made-up version 1: its values divide by the fine cell's completeness and leave some events out."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="v2rep-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(3)
        n = 60000
        pt, pz = rng.uniform(0, 4.5, n).astype("f4"), rng.uniform(1.5, 60, n).astype("f4")
        fine = np.ravel_multi_index((np.digitize(pt, uc.FINE_EDGES[0]) - 1, np.digitize(pz, uc.FINE_EDGES[1]) - 1, *(rng.integers(0, k, n) for k in (7, 7, 6))), uc.FINE_SHAPE)
        fine[rng.choice(n, 900, replace=False)] = -1
        comp, good = rng.uniform(0.9, 1.1, uc.FINE_SHAPE), rng.uniform(size=uc.FINE_SHAPE) > 0.02
        flux, w = np.linspace(1, 2, 14), rng.uniform(0, 1, n)
        np.savez(self.d / "weights.npz", fine_index=fine, w_unfolded=w, truth_pt=pt, truth_pz=pz)
        np.savez(self.d / "constants.npz", completeness=comp, good=good, flux=flux)
        (self.d / "constants.json").write_text(json.dumps({"n_nucleons": NUCLEONS, "data_pot": POT}))
        ok = (fine >= 0) & good.ravel()[fine]
        per = 1e4 * w / (comp.ravel()[fine] * flux[np.digitize(pt, uc.FINE_EDGES[0]) - 1] * NUCLEONS * POT)
        E = [uc.PUBLISHED_PT, uc.UNION_EDGES[1]]
        ours = np.histogram2d(pt[ok], pz[ok], bins=E, weights=per[ok])[0] / np.outer(np.diff(E[0]), np.diff(E[1]))
        total = np.histogram2d(pt, pz, bins=E, weights=w)[0]
        left = np.histogram2d(pt[fine < 0], pz[fine < 0], bins=E, weights=w[fine < 0])[0]
        cells = [(i, j) for i, f in enumerate(uc.FIRST_REPORTED_PZ) for j in range(f, 16)]
        self.values = [{"bin": f"{i},{j}", "ip": i + 1, "iz": j + 1, "ours": ours[i, j]} for i, j in cells]
        self.shares = [{"bin": f"{i},{j}", "dropped_share": left[i, j] / total[i, j] if total[i, j] else 0.0} for i, j in cells]

    def go(self, values=None, shares=None, out="out"):
        rec = {}
        for k, b in (("values", values or self.values), ("dropped", shares or self.shares)):
            p = self.d / f"{k}.json"
            p.write_text(json.dumps({"bins": b[::-1]}))
            rec[k] = (str(p), sha(p))
        with mock.patch.dict(pj.V1, {k: sha(self.d / k) for k in pj.V1}), mock.patch.dict(pj.V1_RECORDS, rec):
            r = pj.replay(self.d, self.d / out)
            try:
                pj.check_replay(json.loads((self.d / out / "replay.json").read_text()))
                self.accepted = True
            except SystemExit:
                self.accepted = False
        self.assertEqual(json.loads((self.d / out / "replay.json").read_text()), json.loads(json.dumps(r)))
        return r

    def test_it_reproduces_version_1(self):
        r = self.go()
        self.assertTrue(r["pass"] and self.accepted, r)
        self.assertLess(r["values_max_rel"], 1e-12)
        self.assertEqual((r["bins"], r["left_out_events"], r["code_sha256"]), (205, 900, pj.code_digests()))

    def test_a_difference_fails(self):
        v = copy.deepcopy(self.values)
        v[50]["ours"] *= 1 + 2e-9
        self.assertFalse(self.go(values=v)["pass"] or self.accepted)
        s = copy.deepcopy(self.shares)
        s[50]["dropped_share"] += 2e-9
        self.assertFalse(self.go(shares=s, out="b")["pass"] or self.accepted)
        with self.assertRaises(SystemExit) as c:
            self.go(values=self.values[1:], out="c")
        self.assertIn("205 reported bins", str(c.exception))
        with self.assertRaises(SystemExit) as c:
            pj.replay(self.d, self.d / "d")                    # not version 1's files
        self.assertIn("sha256", str(c.exception))


class Statistics(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(11)
        self.x = rng.uniform(1, 3, 9)
        A, B = rng.normal(size=(9, 9)) * 0.05, rng.normal(size=(40, 9)) * 0.05
        self.V, self.X = A @ A.T, self.x + B
        self.S = np.cov(self.X, rowvar=False, ddof=1)

    def test_the_shape(self):
        y, C = pc.shape(self.x, self.V, 4)
        step = np.array([(np.delete((self.x + e) / (self.x + e).sum() - (self.x - e) / (self.x - e).sum(), 4)) / 2e-6 for e in np.eye(9) * 1e-6]).T
        np.testing.assert_allclose(y, np.delete(self.x / self.x.sum(), 4))
        np.testing.assert_allclose(C, step @ self.V @ step.T, rtol=1e-6)
        m = self.x * np.linspace(0.9, 1.1, 9)
        c = []
        for drop in (0, 4, 8):                                 # chi2 does not depend on the dropped bin
            (a, Ca), (b, _) = pc.shape(self.x, self.V, drop), pc.shape(m, self.V, drop)
            c.append(pc.chi2(a - b, Ca))
        np.testing.assert_allclose(c, c[0], rtol=1e-9)

    def test_the_calibration(self):
        d, L = np.linspace(-0.1, 0.1, 9), np.linalg.cholesky(self.S)
        rng, got = np.random.default_rng(20261222), []
        for _ in range(7):
            Z = rng.standard_normal((30, 9))
            Y = np.array([L @ z for z in Z])
            C = (Y - Y.mean(0)).T @ (Y - Y.mean(0)) / 29 + self.V
            got.append(d @ np.linalg.inv(C) @ d)
        self.assertAlmostEqual(pc.rho(30, d, self.S, self.V, 7), np.mean(got) / (d @ np.linalg.inv(self.S + self.V) @ d), places=9)
        self.assertEqual(pc.rho(30, d, self.S, self.V, 7), pc.rho(30, d, self.S, self.V, 7))       # started afresh
        self.assertEqual((pc.SEED, pc.DRAWS), (20261222, 1000))

    def case(self, V, X, draws=50):
        m = self.x * np.linspace(0.97, 1.03, 9)
        with mock.patch.object(pc, "rho", lambda n, d, s, r: rho(n, d, s, r, draws)):
            return pc.shape_test(self.x, V, np.cov(X, rowvar=False, ddof=1), X, m, self.V)

    def test_our_covariance_only_behind_its_conditions(self):
        rng = np.random.default_rng(5)
        X = self.x + rng.multivariate_normal(np.zeros(9), self.V * 0.1, size=2000)
        r = self.case(self.V + np.cov(X, rowvar=False, ddof=1), X)
        s = r["secondary"]
        self.assertTrue(s["printed"] and "text" not in s and r["correlation_scan_eligible"], s)
        self.assertAlmostEqual(s["chi2_calibrated"], s["chi2_plain"] / s["rho_all"])
        self.assertEqual((r["ndf"], r["dropped_bin"]), (8, int(np.argmax(self.x))))
        self.assertGreater(s["rho_half"], s["rho_all"])
        d = np.delete(self.x / self.x.sum() - (m := self.x * np.linspace(0.97, 1.03, 9)) / m.sum(), r["dropped_bin"])
        self.assertAlmostEqual(r["primary"]["chi2"], pc.chi2(d, pc.shape(m, self.V, r["dropped_bin"])[1]), places=9)
        whole = pc.shape(self.x, self.V, r["dropped_bin"])[1]  # the block that is not sampled; each half has its own rho
        by_hand = [pc.chi2(d, whole + pc.shape(self.x, np.cov(h, rowvar=False, ddof=1), r["dropped_bin"])[1]) / s["rho_half"] / s["chi2_calibrated"] - 1
                   for h in (X[:1000], X[1000:])]
        np.testing.assert_allclose(s["change_with_half_the_replicas"], by_hand, rtol=1e-6)
        half = X.copy()
        half[1000:] = self.x + 3 * (half[1000:] - self.x)      # the two halves disagree
        s = self.case(np.cov(half, rowvar=False, ddof=1) + self.V * 1e-3, half)["secondary"]
        self.assertGreater(max(map(abs, s["change_with_half_the_replicas"])), 0.1)
        self.assertEqual((s["printed"], s["text"], "chi2_plain" in s), (False, "not evaluated: the matrix is too nearly singular", False))
        flat = np.outer(self.x, self.x) * 1e-3 + np.diag(self.x ** 2) * 1e-3
        flat[:, 1] = flat[:, 0] * self.x[1] / self.x[0]        # two bins that always move together
        flat[1] = flat[:, 1]
        flat[1, 1] = flat[0, 0] * (self.x[1] / self.x[0]) ** 2
        r = self.case(flat, X)
        self.assertLess(r["secondary"]["eigenvalue_ratio"], 1e-10)
        self.assertEqual((r["secondary"]["printed"], r["correlation_scan_eligible"], "change_with_half_the_replicas" in r["secondary"]), (False, False, False))
        r = self.case(self.V + self.S, self.x + np.outer(np.linspace(-1, 1, 40), self.x) * 0.01)      # a statistical block of rank 1
        self.assertIn("no Cholesky", r["secondary"]["reason"])

    def test_the_agreement(self):
        other, sigma = np.ones(205), np.full(205, 0.01)
        f = other.copy()
        f[:10], f[10:20] = 1.0101, 0.9899
        r = pc.agreement(f[:205], sigma, other)
        self.assertEqual((r["n_over_1_sigma"], r["holds"], r["agree"]), (20, {"a": True, "b": False, "c": True}, False))
        f = other.copy()
        f[:5], f[5:10] = 1.0101, 0.9899
        self.assertTrue(pc.agreement(f, sigma, other)["agree"])
        f[0] = 1.0201
        r = pc.agreement(f, sigma, other)
        self.assertEqual((r["holds"], r["bins_over_2_sigma"]), ({"a": True, "b": True, "c": False}, [0]))
        self.assertEqual(pc.agreement(other * 1.0051, sigma, other)["holds"], {"a": False, "b": True, "c": True})
        self.assertEqual(pc.agreement(other * 0.9949, sigma, other)["holds"]["a"], False)
        self.assertTrue(pc.agreement(other * 1.0049, sigma, other)["agree"])

    def test_the_small_sums(self):
        # closer to m, closer to the prior, a tie, closer to m: 2 of the 4, where the reverse count would be 1
        self.assertEqual(pc.closer(np.array([1, 2, 3.0, 4]), np.array([1, 2.6, 3, 4.1]), np.array([1.1, 2.5, 3, 4.2])), 2)
        f, V = np.arange(1.0, 8), np.diag(np.arange(1.0, 8)) * 0.01 + 0.002
        r = pc.low_eavail_share(f, V, np.arange(7))
        J = np.array([(1 if i < 4 else 0) / 28 - 10 / 28 ** 2 for i in range(7)])
        self.assertAlmostEqual(r["share"], 10 / 28)
        self.assertAlmostEqual(r["sigma"], np.sqrt(J @ V @ J))
        m = np.zeros((14, 16))
        m[:8, :6], m[:8, 6:], m[8:, :6], m[8:, 6:] = 1, 2, 3, 4    # pT 0.7 and p-parallel 4.5 are edges 8 and 6
        f16 = np.repeat([48 * 1.1, 160 * 1.2, 108 * 0.9, 240.0], 4) / 4
        q = pc.quadrants(f16, np.eye(16), m.ravel(), np.eye(224) * 4)
        np.testing.assert_allclose([v["difference"] for v in q.values()], [0.1, 0.2, -0.1, 0], atol=1e-12)
        first = next(iter(q.values()))
        np.testing.assert_allclose([first["sigma_ours"], first["sigma_minerva"]], [2 / 48, 2 * np.sqrt(48) / 48])
        w = pc.with_minerva(np.array([1.0, 2.3]), np.array([1.0, 2.0]), np.array([0.5, 0.1]))
        self.assertEqual((w["share_within_10_percent"], round(w["integral_ratio"], 12), w["difference_over_minerva_sigma"]["mean"]), (0.5, 1.1, w["difference_over_minerva_sigma"]["each"][1] / 2))
        self.assertAlmostEqual(w["difference_over_minerva_sigma"]["spread"], 3 / np.sqrt(2))       # differences of 0 and 3 sigma


rho = pc.rho


class PublishedFiles(unittest.TestCase):
    def test_the_two_dimensional_files(self):
        """The IBU's distance per bin from MINERvA at ten iterations is the declaration's 0.538 (section 6a)."""
        m = uc.v2_proj_binnings()["M205"]["reported"]
        pub, (er, ibu) = pc.read_minerva(), pc.read_2d()
        x, V = pub["x"][m], pub["V"][np.ix_(m, m)]
        self.assertEqual(round(pc.chi2(ibu[m] - x, V) / 205, 3), 0.538)
        v1 = json.loads((ND.parent / pj.V1_RECORDS["values"][0]).read_text())["bins"]
        np.testing.assert_allclose(x / pj.AREA[m], [b["pub"] for b in v1], rtol=1e-12)
        np.testing.assert_allclose(np.sqrt(np.diag(V)) / pj.AREA[m], [b["pub_total_unc"] for b in v1], rtol=0.01)
        self.assertLess(np.max(np.abs(er[m] / x - 1)), 0.6)
        with mock.patch.object(pc, "IBU_ITERATIONS", 7), self.assertRaises(SystemExit):
            pc.read_2d()

    def test_the_low_recoil_table(self):
        import compare_ascencio_fullcov as old
        with contextlib.redirect_stdout(io.StringIO()):
            cells, x, C = old.parse_supplemental(ND.parent / pc.PINS["low_recoil"][0])
        A = np.array([[(b - a) * (d - c) if b <= 0.4 and c >= lo and d <= hi else 0 for a, b, c, d in cells] for lo, hi in ((0.4, 0.6), (0.6, 1.2))])
        got, V = pc.read_low_recoil()
        np.testing.assert_allclose(got, A @ x, rtol=1e-12)
        np.testing.assert_allclose(V, A @ C @ A.T, rtol=1e-12)

    def test_every_pin_is_the_record_it_names(self):
        E = ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
        products = {tuple(r[:1] + r[2:3]): r[1] for r in (ln.split("\t") for ln in (E / "cmodel139-20261222/files.tsv").read_text().splitlines())}
        copies = [ln.split("\t") for ln in (E / "copyhome-20261222/files.tsv").read_text().splitlines()]
        for v, (p, s) in REAL[1].items():
            self.assertEqual(products["139", f"L-5D-PV_e_{v}.npz"], p)
            self.assertEqual([r[1] for r in copies if r[3].endswith(f"main/ms139_{v}/ensemble-union/L-5D-PV_e_{v}.union.npz")], [s])
        for name, k in (("data_b-_j-.w.npz", "weights"), ("data_b-_j-.union.npz", "central_union"), ("of_inputs_5d_v2.table.npz", "table")):
            self.assertEqual([r[1] for r in copies if r[0] == "central" and r[3].endswith("/" + name)], [REAL[0][k]], name)
        raw = (ND.parent / "docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md").read_bytes()
        self.assertEqual(pj.sha(raw), REAL[2])
        row, = [ln for ln in raw.decode().splitlines() if ln.startswith("| the central member's kinematics table")]
        self.assertIn(f"`{REAL[0]['table']}`", row)
        self.assertIn(f"whose `input_npz_sha256` must be `{REAL[0]['input_npz']}`", row)
        rows = (ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/period-truth-union-20261222/pins.tsv").read_text().splitlines()
        self.assertEqual([ln.split("\t")[2] for ln in rows if ln.startswith("period_ALL\tnpz\t")], [REAL[0]["input_npz_periods_all"]])
        v1 = dict(ln.split("\t")[2::-2] for ln in (ND.parent / pj._R2 / "INPUTS-MANIFEST.tsv").read_text().splitlines()[1:])
        self.assertEqual({k: v1[k] for k in pj.V1}, pj.V1)
        for path, digest in (*pj.V1_RECORDS.values(), *pc.PINS.values()):
            self.assertEqual(sha(ND.parent / path), digest, path)


class Compare(World):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        commit(cls.base, "out/controls.json")

    def test_it_runs_once_after_the_controls_are_committed(self):
        out, digest = self.base / "cmp", sha(self.base / "out/controls.json")
        with mock.patch.object(pc, "DRAWS", 3):
            pc.run(self.base / "out", digest, out)
        r = {p.name: json.loads(p.read_text()) for p in out.iterdir()}
        self.assertEqual(sorted(r), ["agreement.json", "comparison.json", "four-results.json"])
        a = self.arrays()
        m = pc.read_minerva()["x"]
        er, ibu = pc.read_2d()
        four, c = r["four-results.json"], a["M205/cells"]
        np.testing.assert_allclose(four["projection"], a["M205/f"] / m[c])
        np.testing.assert_allclose(four["ibu_2d"], (ibu / np.where(m > 0, m, 1))[c])
        np.testing.assert_allclose(r["agreement.json"]["difference_over_sigma"], (a["M205/f"] - er[c]) / np.sqrt(np.diag(a["M205/V"])))
        s = r["comparison.json"]
        self.assertEqual((s["shape_only"]["ndf"], s["shape_only"]["bins"], s["with_minerva_1D"]["P-pT"]["bins"] + s["with_minerva_1D"]["P-pz"]["bins"]), (202, 203, 30))
        full = np.zeros(224)
        full[uc.v2_proj_binnings()["M205"]["reported"]] = m[uc.v2_proj_binnings()["M205"]["reported"]]
        np.testing.assert_allclose(s["with_minerva_1D"]["P-pT"]["ratio"], a["P-pT/f"] / full.reshape(14, 16).sum(1))
        x, V = pc.read_low_recoil()
        low = s["with_low_recoil"]
        self.assertEqual((sorted(low), low["note"]), (["cells", "note", "ratio", "sigma_minerva", "sigma_ours"], "no combined chi2"))
        np.testing.assert_allclose(low["ratio"], a["LR/f"] / x, rtol=1e-12)
        np.testing.assert_allclose(low["sigma_ours"], np.sqrt(np.diag(a["LR/V"])) / x, rtol=1e-12)
        np.testing.assert_allclose(low["sigma_minerva"], np.sqrt(np.diag(V)) / x, rtol=1e-12)
        self.assertFalse(any(w in json.dumps(r).lower() for w in ("p_value", "\"p\"", "sigma_equivalent")))
        with self.assertRaises(SystemExit) as x:
            pc.run(self.base / "out", digest, out)
        self.assertIn("each comparison is run once", str(x.exception))

    def test_uncommitted_or_failed_controls(self):
        digest = sha(self.base / "out/controls.json")

        def no(text, folder, d):
            with self.assertRaises(SystemExit) as c:
                pc.run(folder, d, self.base / "none")
            self.assertIn(text, str(c.exception))
        shutil.copytree(self.base / "out", self.base / "new")
        no("is not committed", self.base / "new", digest)
        no("not the expected one", self.base / "out", "0" * 64)
        f = self.base / "out/controls.json"
        keep = f.read_bytes()
        try:
            f.write_bytes(keep + b"\n")
            no("differs from the committed one", self.base / "out", sha(f))
        finally:
            f.write_bytes(keep)
        good = json.loads(keep)
        few = {k: v for k, v in good["controls"].items() if k != "seed"}

        def with_projection(raw):                              # the same folder with another projection.json, at the digest in controls.json
            (self.base / "new/projection.json").write_bytes(raw)
            c = json.dumps({**good, "outputs_sha256": {**good["outputs_sha256"], "projection.json": pj.sha(raw)}}).encode()
            with mock.patch.object(pc, "committed", lambda p: c):
                no("another schema, status or inputs file", self.base / "new", sha(c))
        doc = json.loads((self.base / "out/projection.json").read_text())
        for change in ({"status": "PRELIMINARY"}, {"schema": "x"}, {"inputs_file_sha256": "0" * 64}):
            with_projection(json.dumps({**doc, **change}).encode())
        with mock.patch.object(pc, "committed", lambda p: keep):
            no("projection.json", self.base / "new", digest)   # not at its digest
            (self.base / "new/projection.json").unlink()
            no("cannot read", self.base / "new", digest)
        for change, text in (({"controls": {}}, "controls.json has the controls"), ({"controls": few}, "controls.json has the controls"),
                             ({"controls": {**good["controls"], "8": {"pass": True}}}, "controls.json has the controls"),
                             ({"controls": {**good["controls"], "4": {"pass": False}}}, "did not all pass"), ({"status": "PRELIMINARY"}, "status is 'PRELIMINARY'"), ({"pass": False}, "did not all pass"), ({"failed": ["3"]}, "did not all pass"), ({"code_sha256": {}}, "made by other code"),
                             ({"controls": {"1": {"pass": False}}}, "did not all pass"), ({"outputs_sha256": {"projection.npz": "0" * 64}}, "sha256")):
            raw = json.dumps({**json.loads(keep), **change}).encode()
            with mock.patch.object(pc, "committed", lambda p: raw):
                no(text, self.base / "out", sha(raw))


class Figure(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="v2fig-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        real = mock.patch.dict(pj.PINS, table=REAL[0]["table"])     # the counts are of the real table, not the made-up one
        real.start()
        self.addCleanup(real.stop)
        self.cells = [c for c in pf.CELLS if c != EMPTY]
        k = np.arange(1.0, len(self.cells) + 1)
        self.four = {"schema": "v2-projection-four-results/1", "section": "6a", "ratios_to": "MINERvA's result", "ibu_iterations": 10,
                     "status": "PRELIMINARY", "cells": self.cells, "minerva_sigma": (k / 2000).tolist(), "projection": (1 + k / 1000).tolist(),
                     "projection_sigma": (k / 1500).tolist(), "separate_2d": (1 - k / 1000).tolist(), "ibu_2d": (1 + k / 3000).tolist()}

    def raw(self, **over):
        return json.dumps({**self.four, **over}).encode()

    def test_every_number_is_drawn_in_its_own_bin(self):
        self.assertEqual(pf.CELLS, uc.v2_proj_binnings()["M205"]["reported"])
        fig = pf.draw(pf.load(self.raw()), [3, 216])
        self.addCleanup(pf.plt.close, fig)
        seen = []
        for i, ax in enumerate(fig.axes[:14]):
            at = [n for n, c in enumerate(self.cells) if c // 16 == i]
            j = np.array([self.cells[n] % 16 for n in at])
            lines = {ln.get_marker(): ln for ln in ax.lines if ln.get_marker() in "os^"}
            for key, (_, colour, marker, _, place) in pf.SERIES.items():
                np.testing.assert_allclose(lines[marker].get_xdata(), j + place)
                np.testing.assert_allclose(lines[marker].get_ydata(), np.array(self.four[key])[at])
                self.assertEqual(lines[marker].get_markerfacecolor(), colour)
            self.assertEqual(len(ax.collections), 1)           # only the projection has bars
            ends = np.array([s[:, 1] for s in ax.collections[0].get_segments()])
            f, sig = np.array(self.four["projection"])[at], np.array(self.four["projection_sigma"])[at]
            np.testing.assert_allclose(ends, np.array([f - sig, f + sig]).T)
            band = np.array([[b.get_x(), b.get_y(), b.get_height()] for b in ax.patches if not b.get_hatch()])
            hatched = [b for b in ax.patches if b.get_hatch()]
            self.assertEqual([(b.get_x(), b.get_width()) for b in hatched], {0: [(3, 1)], 13: [(8, 1)]}.get(i, []))
            for b in hatched:                                  # from the panel's bottom to its top, behind every result
                box = b.get_window_extent()
                np.testing.assert_allclose([box.y0, box.y1], [ax.bbox.y0, ax.bbox.y1])
                self.assertLess(b.get_zorder(), min(ln.get_zorder() for ln in lines.values()))
            sm = np.array(self.four["minerva_sigma"])[at]
            np.testing.assert_allclose(band, np.array([j, 1 - sm, 2 * sm]).T)
            lo, hi = ax.get_ylim()
            self.assertTrue(all(lo < y < hi for ln in lines.values() for y in ln.get_ydata()))
            self.assertIn(f"{uc.PUBLISHED_PT[i]:g} < p_T < {uc.PUBLISHED_PT[i + 1]:g}", ax.texts[0].get_text())
            seen += at
        self.assertEqual(seen, list(range(204)))
        legend = fig.axes[14].get_legend()
        self.assertEqual((legend.get_title().get_text(), len(legend.get_texts())), ("PRELIMINARY", 5))
        self.assertEqual(legend.get_texts()[-1].get_text(), "Fewer than 100 simulated events")
        self.assertTrue(legend.get_patches()[-1].get_hatch())

    def test_the_file(self):
        p = self.d / "four.json"
        p.write_bytes(self.raw())
        wrote = pf.run(p, sha(p), self.d / "a")
        self.assertEqual(sorted(wrote), ["caption.txt", "muon_four_way_ratio.pdf", "muon_four_way_ratio.png"])
        self.assertEqual(pf.run(p, sha(p), self.d / "b"), wrote)                     # the same bytes again
        for words in ("share data", "none of them is a significance", "0.07, 0.33 and 0.47 against 0.075, 0.325 and 0.475", "ten iterations",
                      "which is the main result", "central values only",
                      "The hatched bin holds fewer than 100 simulated events, so our three results there are poorly determined."):
            self.assertIn(words, " ".join(pf.CAPTION.split()))
        with self.assertRaises(SystemExit):
            pf.run(p, "0" * 64, self.d / "c")

    def test_the_hatched_bins_come_from_the_committed_counts(self):
        self.assertEqual(pf.thin_bins(), [216])
        self.assertEqual([uc.PUBLISHED_PT[216 // 16], uc.PUBLISHED_PT[216 // 16 + 1], *pf.PZ[216 % 16:216 % 16 + 2]], [2.5, 4.5, 6.0, 7.0])
        real, p = json.loads((ND.parent / pf.COUNTS["path"]).read_bytes()), self.d / "counts.json"
        events = real["views"]["M205"]["events"]

        def thin(events=events, **over):
            p.write_text(json.dumps({**real, "views": {"M205": {"events": events}}, **over}))
            with mock.patch.object(pf, "COUNTS", {"path": str(p), "sha256": sha(p)}):
                return pf.thin_bins()

        self.assertEqual(thin({**events, "3": 99, "4": 100, "5": 1, "6": 0}), [3, 5, 216])       # 0 is empty, not thin
        for over in ({"table_sha256": "0" * 64}, {"schema": "x"}, {"events": {k: v for k, v in events.items() if k != "216"}}):
            with self.assertRaises(SystemExit) as c:
                thin(**over)
            self.assertIn("not the declared table's", str(c.exception))
        with mock.patch.object(pf, "COUNTS", {**pf.COUNTS, "sha256": "0" * 64}), self.assertRaises(SystemExit):
            pf.thin_bins()
        q = self.d / "four.json"
        q.write_bytes(self.raw())
        with mock.patch.object(pf, "draw", side_effect=RuntimeError) as d, self.assertRaises(RuntimeError):
            pf.run(q, sha(q), self.d / "x")
        self.assertEqual(d.call_args.args[1], [216])

    def test_what_is_refused(self):
        bad = [({"ibu_iterations": 5}, "not section 6a"), ({"schema": "x"}, "not section 6a"), ({"cells": self.cells[::-1]}, "in order"),
               ({"cells": [127 + 1 + 16, *self.cells[1:]]}, "in order"), ({"projection": self.four["projection"][1:]}, "missing"),
               ({"ibu_2d": [-1.0, *self.four["ibu_2d"][1:]]}, "not positive")]
        for over, text in bad:
            with self.assertRaises(SystemExit) as c:
                pf.load(self.raw(**over))
            self.assertIn(text, str(c.exception))


if __name__ == "__main__":
    unittest.main()
