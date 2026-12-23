"""LL5D-139's muon bins (muon139.py) over made-up histograms on the real grids: 5 universes, 24 replicas and 7 pseudo-experiments per tune.

    python3 -B nd-unfolding/tests/test_muon139.py
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parent))
import test_ll5d139 as t1  # noqa: E402
from test_ll5d139 import bd, digest, ll5d, ll5d_b, run139, sa  # noqa: E402
import muon139 as mu  # noqa: E402
import read139 as rd  # noqa: E402
import test_v2_covcmp_run as tc  # noqa: E402

v, run = tc.v, tc.R
N_TOYS, N_STAT = 7, 24


class Muon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="muon139-"))
        cls.addClassCleanup(shutil.rmtree, cls.d)
        cls.seeds = {t: s[:N_TOYS] for t, s in bd.TOY_SEEDS.items()}
        for p in (mock.patch.dict(sa.EXPECT, tc.BANDS, clear=True), mock.patch.object(bd, "TOY_SEEDS", cls.seeds),
                  mock.patch.object(ll5d_b, "STAT_REPLICAS", tuple(range(1, N_STAT + 1)))):
            cls.enterClassContext(p)
        tags = [f"{b}_{i}" for b, n in tc.BANDS.items() for i in range(n)]
        cls.enterClassContext(mock.patch.object(ll5d, "layout", lambda rd_: (None, None, tags)))
        for k in ("unfolds", "unions", "root"):
            (cls.d / k).mkdir()
        cls.npz139 = "a1" * 32
        made, cls.hist, cls.draws = tc.Made(5), {}, {}
        cls.verdict = {"schema": rd.SCHEMA_CLASS, "definition": "139", "verdict": "PASS", "failed": [], "products": {}, "unions": {}}
        with bd.bound("walls", t1.fake_pins()):
            for t in ll5d.TRUTHS:
                for role, item in ll5d_b.items(t):
                    cls.ll5d_member(made, t, role, item)
            for c in ll5d_b.CONTROLS:
                n = ll5d_b.product_name("data", "control", c)
                (cls.d / "unfolds" / n).write_bytes(c.encode())
                cls.verdict["products"][n], cls.verdict["unions"][n] = tc.sha(c.encode()), "0" * 64
        cls.verdict.update(n_members=len(cls.verdict["products"]), n_repeats=rd.N_TASKS)
        files = {}
        for n, says in mu.data_members(sa).items():
            u = cls.hist[n] = {"X": made(0.01)}
            i = tc.sha(n.encode()) if n.startswith("lat_") else cls.npz139
            files[n] = {k: [f"{k}/{n}.npz", cls.write(cls.d / "root" / k / f"{n}.npz", x)] for k, x in cls.pair(n, u, {**says, "input_npz_sha256": i}).items()}
        cls.files = {"schema": mu.SCHEMA_FILES, "members": files}
        cls.assembly()
        cls.readout()

    @classmethod
    def ll5d_member(cls, made, t, role, item):
        n = ll5d_b.product_name(t, role, item)
        stem = n[:-len(".npz")]
        h = {"X": made(0.02 if role in ("toy", "stat") else 0.01)}
        if role == "seed":
            h = dict(cls.hist[f"ll5d_{t}_central_T"])
        elif role != "stat":
            h["T"] = made(0.01)
        cls.hist[stem] = h
        meta = {"schema": "ll5d-b/1", "truth": t, "role": role, "item": item, "input_npz_sha256": cls.npz139}
        if role == "toy":
            meta["draw"] = cls.draws[stem] = {"lateral_s": {b: int(made.rng.choice([-1, 1])) for b in sa.LATERAL_BANDS}, "normalization_z": float(made.rng.normal())}
        two = cls.pair(stem, h, meta)
        cls.verdict["products"][n] = cls.write(cls.d / "unfolds" / n, two["product"])
        cls.verdict["unions"][n] = cls.write(cls.d / "unions" / f"{stem}.union.npz", two["union"])

    @staticmethod
    def pair(name, h, meta, **um):
        p = {"xsec_flat": tc.fine_of(h["X"]), **({"xtrue_flat": tc.fine_of(h["T"])} if "T" in h else {}), "meta": np.array(json.dumps(meta))}
        side = {"schema": "ensemble-union/1", "definition": "139", "product": f"{name}.npz", "input_npz_sha256": meta["input_npz_sha256"],
                "product_identity_sha256": v.common.product_identity_sha256(p), "normalization": {"flux_cv_sha256": cls_flux()}, **um}
        return {"product": p, "union": {"union_xsec": h["X"], **({"union_xtrue": h["T"]} if "T" in h else {}),
                                        **{f"union_edges_{i}": e for i, e in enumerate(v.UNION)}, "meta": np.array(json.dumps(side))}}

    @staticmethod
    def write(path, arrays):
        return tc.savez(path, **arrays)[0]

    @classmethod
    def assembly(cls):
        """Lateral blocks from the endpoints themselves, one of them turned."""
        cls.cells = run.reported(run.Files())
        cls.place = run.Place(cls.cells, v.REPO / run.PINS["h2_definition"][0])
        cls.scale = {k.removesuffix(".union.npz"): x for k, x in run.minos_scales(run.Files())[0].items()}
        cls.asm = cls.d / "assembly.npz"
        out = {"U": cls.place.U.astype(np.float32)}
        for b in sa.LATERAL_BANDS:
            x = [cls.bins(f"lat_{b}_{i}_b-_j-", "cells") for i in (0, 1)]
            out[f"C_lat_{b}"] = np.outer(x[1] - x[0], x[1] - x[0]) / 4
        np.savez(cls.asm, **out)
        cls.pins = t1.fake_pins(input_npz=cls.npz139, assembly=digest(cls.asm))

    @classmethod
    def bins(cls, name, where, key="X"):
        """A histogram in one set of bins, written out again."""
        u = cls.hist[name][key]
        s = cls.scale.get(name)
        u = u if s is None else u * s[tc.PARENT][:, None, None, None, None]
        if where == "cells":
            return cls.place.U @ tc.fine_of(u)
        e, lo = v.PT[where], v.UNION[0][:-1]
        n = (u * v.VOLUME.reshape(v.SHAPE)).sum(axis=(2, 3, 4))
        out = np.array([n[(lo >= e[r]) & (lo < e[r + 1])].sum(axis=0) for r in range(14)])
        return out.ravel()[cls.cells]

    @classmethod
    def by_hand(cls, t, where):
        x = lambda n, k="X": cls.bins(f"ll5d_{t}_{n}", where, k)  # noqa: E731
        c, f = x("central_T"), cls.bins("data_b-_j-", where)
        tune = cls.bins("L-5D-PV_e_tune_v1", where)
        C = sum(np.outer(s, s) for s in (cls.bins(f"L-5D-PV_e_{g}", where) / tune - 1 for g in mu.VERTICES)) * np.outer(c, c) + (0.014 ** 2) * np.outer(c, c)
        C = C + np.cov(np.array([x(f"stat_{b}") for b in range(1, N_STAT + 1)]).T, ddof=1)
        w = sa.flux_weights(v.REPO / run.PINS["flux_constraint"][0])
        for b, n in tc.BANDS.items():
            p, B = (w / w.sum() if b == sa.FLUX else np.full(n, 1 / n)), np.array([x(f"block_{b}_{i}") for i in range(n)])
            C = C + (B - p @ B).T @ np.diag(p) @ (B - p @ B)
        half = {}
        for b in sa.LATERAL_BANDS:
            sixteen = cls.bins(f"lat_{b}_1_b-_j-", "cells") - cls.bins(f"lat_{b}_0_b-_j-", "cells")
            sign = np.sign(sixteen[np.argmax(np.abs(sixteen))])
            half[b] = sign * (cls.bins(f"lat_{b}_1_b-_j-", where) - cls.bins(f"lat_{b}_0_b-_j-", where)) / 2 * c / f
            C = C + np.outer(half[b], half[b])
        X, T, hat = [], [], []
        for s in cls.seeds[t]:
            d = cls.draws[f"ll5d_{t}_toy_all_{s}"]
            X.append(x(f"toy_all_{s}"))
            T.append(x(f"toy_all_{s}", "T"))
            hat.append((X[-1] + sum(d["lateral_s"][b] * half[b] for b in half)) * (1 + 0.014 * d["normalization_z"]))
        return np.array(X), np.array(T), np.array(hat), C

    @classmethod
    def readout(cls):
        A = {}
        for t in ll5d.TRUTHS:
            _, T, hat, C = cls.by_hand(t, "cells")
            chi2 = np.einsum("ij,ij->i", hat - T, np.linalg.solve(C, (hat - T).T).T)
            A[t] = {"grade": {"counts": (np.abs(hat - T) <= np.sqrt(np.diag(C))).sum(axis=0).tolist(), "joint_count": int((chi2 <= v.null.chi2_ppf(v.null.P0, 16)).sum())}}
        cls.A = A

    def go(self, name, files=None, verdict=None, readout=None, pins=None):
        def put(k, d):
            p = self.d / f"{name}-{k}.json"
            p.write_text(json.dumps(d))
            return [f"--{k}", str(p), f"--expect-{k}-sha256", digest(p)]
        cv = put("class-verdict", verdict or self.verdict)
        r = {"schema": rd.SCHEMA, "step": "readout", "verdict": "DONE", "class_verdict_sha256": cv[3], "A": self.A, **(readout or {})}
        args = [*cv, *put("readout", r), *put("data-files", files or self.files), "--unfolds", str(self.d / "unfolds"), "--unions", str(self.d / "unions"),
                "--assembly", str(self.asm), "--root", str(self.d / "root"), "--out", str(self.d / name)]
        with bd.bound("muon", pins or self.pins), contextlib.redirect_stdout(io.StringIO()):
            return run139.dispatch("muon", args)

    def refuses(self, why, **kw):
        with self.assertRaisesRegex(bd.Refusal, why):
            self.go("stopped", **kw)
        self.assertFalse((self.d / "stopped").exists())

    def test_the_bins_are_a_second_calculations(self):
        self.assertEqual(self.go("good"), 0)
        rec = json.loads((self.d / "good" / "muon.json").read_text())
        self.assertEqual((rec["verdict"], rec["target"], rec["bins"]), (None, None, 205))
        for w in v.EDGE_SETS:
            head, *rows = [x.split("\t") for x in (self.d / "good" / f"muon-{w}.tsv").read_text().splitlines()]
            self.assertEqual([int(r[0]) for r in rows], list(self.cells))
            self.assertFalse([h for h in head if "target" in h or "joint" in h or "low" in h.split("_")[-1:] and not h.startswith("p")])
            for t in ll5d.TRUTHS:
                col = lambda k: np.array([float(r[head.index(f"{t}_{k}")]) for r in rows])  # noqa: B023,E731
                X, T, hat, C = self.by_hand(t, w)
                m, D = T.mean(axis=0), X - T
                b = D.mean(axis=0) / m
                np.testing.assert_allclose(col("bias"), b, rtol=1e-9, atol=1e-14)
                np.testing.assert_allclose(col("bias_se"), (D - b * T).std(axis=0, ddof=1) / np.sqrt(N_TOYS) / m, rtol=1e-9)
                np.testing.assert_allclose(col("spread"), (hat - T).std(axis=0, ddof=1) / m, rtol=1e-9)
                np.testing.assert_allclose(col("sigma"), np.sqrt(np.diag(C)) / m, rtol=1e-9)
                np.testing.assert_array_equal(col("covered"), (np.abs(hat - T) <= np.sqrt(np.diag(C))).sum(axis=0))
                self.assertEqual(set(col("of")), {N_TOYS})

    def test_refusals_before_and_after_the_reading(self):
        self.refuses("not a PASS", verdict={**self.verdict, "verdict": "FAIL"})
        self.refuses("not the finished one", readout={"verdict": "INVALID"})
        self.refuses("not the finished one", readout={"class_verdict_sha256": "0"})
        A = copy.deepcopy(self.A)
        A["ar23"]["grade"]["counts"][3] += 1
        self.refuses("ar23: these functions don't give the readout's counts", readout={"A": A})
        self.refuses("control 1: assembly.npz", pins=t1.fake_pins(input_npz=self.npz139))
        self.refuses("not made from the 139 input", pins=t1.fake_pins(assembly=self.pins["pins"]["assembly"]["sha256"]))
        f = copy.deepcopy(self.files)
        f["members"].pop("data_b-_j-")
        self.refuses("of the 15 members", files=f)
        f = copy.deepcopy(self.files)
        f["members"]["data_b-_j-"]["union"][0] = "../x.npz"
        self.refuses("a bad entry", files=f)
        n = "ll5d_g18_stat_3.npz"
        u = {**self.verdict["unions"], n: "0" * 64}
        self.refuses("control 1: ll5d_g18_stat_3.union.npz", verdict={**self.verdict, "unions": u})

    def swap(self, name, h=None, meta=None, **um):
        """The file list with one of the 15 members made again, at its right digests."""
        f = copy.deepcopy(self.files)
        says = {**mu.data_members(sa)[name], "input_npz_sha256": self.npz139, **(meta or {})}
        for k, x in self.pair(name, h or self.hist[name], says, **um).items():
            f["members"][name][k] = [f"swap/{k}/{name}.npz", self.write(self.d / "root" / "swap" / k / f"{name}.npz", x)]
        return f

    def test_a_file_of_another_definition_or_product_refuses(self):
        n = "data_b-_j-"
        self.refuses("not one at 139", files=self.swap(n, definition="135"))
        self.refuses("not made with this product", files=self.swap(n, product_identity_sha256="0"))
        self.refuses("its header has other values of .'estimator_seed'", files=self.swap(n, meta={"estimator_seed": 43}))
        self.refuses("share an input", files=self.swap("lat_BeamAngleX_0_b-_j-"))
        b = f"lat_{sa.MINOS}_1_b-_j-"
        self.refuses("made for another flux", files=self.swap(b, meta={"input_npz_sha256": "b" * 64}, normalization={"flux_cv_sha256": "0"}))


def cls_flux() -> str:
    return run.minos_scales(run.Files())[1]


if __name__ == "__main__":
    unittest.main()
