#!/usr/bin/env python3
"""Tests of v2_projection_check_read.py: a whole made-up inputs file with every class, read back exactly, and one fault at a time."""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import v2_projection_check as V  # noqa: E402
import v2_projection_check_read as T  # noqa: E402
import v2_projection_check_run as R  # noqa: E402

N = 24                                                                   # replicas in the made-up class
H2 = ND / "pv-ladder/readouts/h2_definition.json"
FINE_N = int(np.prod(T.FINE_SHAPE))
IDX = np.unravel_index(np.arange(V.N_UNION), V.SHAPE)
FINE_OF = np.ravel_multi_index((V.PARENT_PT[IDX[0]], *IDX[1:]), T.FINE_SHAPE)
FINE_VOLUME = V.common.volume(V.FINE).ravel()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake(*x):
    return sha(repr(x).encode())


def packed(**a):
    f = io.BytesIO()
    np.savez(f, **a)
    return f.getvalue()


class World:
    """The files of one made-up version-2 projection, written under ``base``."""

    def __init__(self, base):
        self.base, r = base, np.random.default_rng(1)
        first = T.first_reported(T.record(T.Files(), T.V1_VALUES))
        pub = np.searchsorted(V.PUB_PT, V.UNION[0][:-1], side="right") - 1
        self.keep = (np.arange(16) >= first[:, None])[pub][:, :, None, None, None]
        self.u0 = r.uniform(1, 2, V.SHAPE) * self.keep
        self.r, self.truth = r, {}
        self.rows, self.done = {k: [] for k in ("central", "stat", "seed", "universe", "lateral", "cresp", "periods", "models")}, {}
        self.phi = np.linspace(1, 2, 14)

    def put(self, name, raw):
        p = self.base / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw if isinstance(raw, bytes) else json.dumps(raw).encode())
        return {"path": name, "sha256": sha(p.read_bytes())}

    def member(self, klass, stem, says, scale=0.02, x=None, same=False):
        if x is None:
            x = self.u0 * (1 + scale * self.r.normal(size=(17, 1, 7, 7, 6)))
        fine = np.bincount(FINE_OF, weights=x.ravel() * V.VOLUME, minlength=FINE_N) / FINE_VOLUME
        head = {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": 42, "bootstrap_seed": None, "jitter_seed": None,
                "input_npz_sha256": fake("input", stem), "stem": stem, **says}
        p = self.put(f"{klass}/{stem}/{stem}.npz", packed(xsec_flat=fine, shape=np.array(T.FINE_SHAPE), meta=json.dumps(head)))
        um = {"schema": "ensemble-union/1", "definition": "139", "product_identity_sha256": fake("id", stem), "input_npz_sha256": head["input_npz_sha256"],
              "normalization": {"flux_cv_dtype": "<f8", "flux_cv_sha256": sha(self.phi.tobytes()), "n_nucleons": 3e30, "data_pot": 1e21}}
        s = self.put(f"{klass}/{stem}/ensemble-union/{stem}.union.npz",
                     packed(union_xsec=x, meta=json.dumps(um), **{f"union_edges_{i}": e for i, e in enumerate(V.UNION)}))
        self.rows[klass].append([stem + ".npz", "-", "x", "-", p["path"], p["sha256"], s["path"], s["sha256"], "-", "-", "1", "0", "-"])
        self.done[stem] = {"product": p["sha256"], "side": s["sha256"]}
        self.truth[stem] = x
        return x

    def manifest(self, klass):
        head = "member reference_sha256 done done_sha256 product product_sha256 side side_sha256 column column_sha256 attempt rejected_attempts rerun_sha256"
        return "\n".join(["# ensemble-class-manifest/2", "\t".join(head.split()), *("\t".join(x) for x in self.rows[klass]), ""]).encode()

    def klass(self, k):
        m = self.put(f"{k}.tsv", self.manifest(k))
        rep = self.put(f"{k}-report.json", {"schema": "ensemble-class-verify/1", "C-COMPLETE": {"pass": True}, "C-REPEAT": {"pass": True},
                                             "manifest": {"sha256": m["sha256"]}})
        ros = "\n".join(["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256",
                         *(f"139\tx\ty\t{x[0].removesuffix('.npz')}\t-" for x in self.rows[k]), ""]).encode()
        return {"rosters": [] if k == "central" else [self.put(f"{k}-roster.tsv", ros)], "manifests": [{**m, "root": ".", "report": rep}]}

    def write(self):
        for k, stems in T.expected().items():
            for s, says in stems.items():
                self.member(k, s, says, x=self.u0 if k == "central" else None)
        for s in ("zero", *(f"{a}_{e}" for a in (*V.SPECIES, "xtalk") for e in ("m1", "p1"))):
            self.member("cresp", f"mp1s1_{s}_b-_j-", {})
        for P in V.PERIODS:
            self.member("periods", f"5b_{P}_b-_j-", {})
        for v in ("tune_v1", *V.VERTICES):
            self.member("models", f"L-5D-PV_e_{v}", {}, x=self.u0 * (1 + 0.0) if v == "tune_v1" else None)
        self.models = {r[0].split("PV_e_")[1].removesuffix(".npz"): {"product": r[4], "side": r[6]} for r in self.rows["models"]}
        self.model_pins = {v: self.done[f"L-5D-PV_e_{v}"] for v in self.models}
        # the events: true muon and hadronic values, some with none of the latter
        n = 6000
        c = np.column_stack([self.r.uniform(e[0], e[-1], n) for e in V.UNION]).astype("f4")
        c[:60, 3:] = -9999
        mid = [(e[1:] + e[:-1]) / 2 for e in (V.PUB_PT, V.PUB_PZ)]      # and at least one event in every muon bin
        c[100:324, 0], c[100:324, 1] = np.repeat(mid[0], 16), np.tile(mid[1], 14)
        entry = np.arange(n, dtype="u4")
        fi = np.where(V.has_hadronic(c), 0, -1).astype("i4")
        t = packed(entry=entry, **{f"truth_{k}": c[:, i] for i, k in enumerate(("pt", "pz", "eavail", "q3", "W"))}, fine_index=fi,
                   w_prior=self.r.uniform(1, 2, n), meta=json.dumps({"definition": "139", "input_npz_sha256": T.INPUT_NPZ, "entry_sha256": sha(entry.tobytes()), "n_rows": n}))
        w = packed(w=self.r.uniform(1, 2, n).astype("f4"), meta=json.dumps({
            "definition": "139", "input_npz_sha256": T.INPUT_NPZ, "table_sha256": sha(t), "entry_sha256": sha(entry.tobytes()), "n_rows": n, "n_rows_present": n,
            "product_identity_sha256": fake("id", "data_b-_j-")}))
        self.pins = {"TABLE": self.put("table.npz", t)["sha256"], "WEIGHTS": self.put("weights.npz", w)["sha256"], "CENTRAL_UNION": self.done["data_b-_j-"]["side"]}
        self.events = c, fi
        # the assembly, C_resp, the run periods and the rest
        five = {s: v for s, v in self.done.items() if not s.startswith(("mp1s1", "5b_", "L-5D"))}
        asm = {"schema": "v2-s1-inputs/1", "definition": "139", "mode": "assembly", "input_npz_sha256": T.INPUT_NPZ, "n_stat": N,
               "seeds": {"stat_seed": 42, "others": [45, 48, 51, 54], "replicas": 20}, "normalization_fraction": 0.014,
               "h2_definition": {**self.put("h2.json", H2.read_bytes()), "fine_map_sha256": json.loads(H2.read_text())["fine_map_sha256_int32le"]},
               "flux_constraint": self.put("flux.txt", "".join(f"Flux {i} {1 + i % 3}\n" for i in range(120)).encode()),
               "x01": self.put("x01.npz", packed(phi_cv=self.phi, scale=np.array([np.full(14, 0.9), np.linspace(1, 1.2, 14)]))),
               "classes": {k: self.klass(k) for k in ("central", "stat", "seed", "universe", "lateral")}}
        a = self.put("asm.json", asm)
        body = self.manifest("cresp")
        rec = (f'x\n{{"members": 11}}\nCERTIFIED: cresp139, 11 of 11 members\n== FILE class-manifest.tsv sha256={sha(body)} bytes={len(body)}\n').encode() + body + b"== END\n"
        fine = {P: self.put(f"fine-{P}.npz", (self.base / next(r[4] for r in self.rows["periods"] if P in r[0])).read_bytes()) for P in V.PERIODS}
        truth = {}
        for P in V.PERIODS:
            m = {"schema": "ensemble-union/1", "definition": "139", "period": P, "input_npz_sha256": fake("input", f"5b_{P}_b-_j-"), "product_sha256": fine[P]["sha256"]}
            truth[P] = self.put(f"truth-{P}.npz", packed(union_xsec=self.truth[f"5b_{P}_b-_j-"], meta=json.dumps(m), **{f"union_edges_{i}": e for i, e in enumerate(V.UNION)}))
        per = {"parts": {"centrals": {"manifest": self.put("periods.tsv", self.manifest("periods")), "root": "."}}, "truths": fine,
               "exposure": self.put("exposure.json", {"constants": {"exposure_share": {"PA": 0.5, "PB": 0.3, "PC": 0.2}}})}
        go = self.put("GO.md", f"ruling\n{T.GO_LINE}\n".encode())
        self.doc = {"schema": "v2-projection-inputs/1", "definition": "139", "first_number_go": go, "replay": {}, "empty": {}, "model_label": {}, "completeness_ruling": {},
                    "assembly": {"inputs": a, "npz": self.put("asm.npz", packed(meta=json.dumps({"inputs_file_sha256": a["sha256"], "members_sha256": five})))},
                    "central": {"weights": "weights.npz", "table": "table.npz"}, "cresp": {"inputs": self.put("cresp.json", {"record": self.put("rec.txt", rec), "root": "."})},
                    "run_periods": {"inputs": self.put("per.json", per)}, "truths": truth, "models": self.models,
                    "inflation": self.put("infl.npz", packed(C_e=np.eye(16), C_e_infl=np.eye(16) * 1.5))}
        self.inputs = self.put("INPUTS.json", self.doc)
        return self


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR")))
        cls.addClassCleanup(shutil.rmtree, cls.tmp)
        cls.enterClassContext(mock.patch.object(T, "N_STAT", N))
        cls.w = World(cls.tmp / "w").write()
        for k, v in cls.w.pins.items():
            cls.enterClassContext(mock.patch.object(T, k, v))
        cls.enterClassContext(mock.patch.object(T, "model_pins", lambda files: cls.w.model_pins))
        cls.z, cls.counts = T.load(cls.w.base / "INPUTS.json", cls.w.inputs["sha256"], T.Files())

    def changed(self, edits: dict, doc=None):
        """The same files with some replaced or removed (hard links otherwise); returns the inputs file and its sha256."""
        d = Path(tempfile.mkdtemp(dir=self.tmp)) / "w"
        shutil.copytree(self.w.base, d, copy_function=os.link)
        for name, raw in edits.items():
            (d / name).unlink()
            if raw is not None:
                (d / name).write_bytes(raw)
        if doc:
            (d / "INPUTS.json").unlink()
            (d / "INPUTS.json").write_text(json.dumps(doc))
        return d / "INPUTS.json", sha((d / "INPUTS.json").read_bytes())

    def stops(self, why, edits=None, doc=None):
        with self.assertRaisesRegex(V.Stop, why):
            T.load(*self.changed(edits or {}, doc), T.Files())

    def repin(self, name, raw, chain):
        """``name`` holds ``raw`` and every document of ``chain`` names it at its new digest, up to INPUTS.json."""
        edits, old, new = {name: raw}, sha((self.w.base / name).read_bytes()), sha(raw)
        for c in chain:
            text = edits.get(c, (self.w.base / c).read_bytes()).replace(old.encode(), new.encode())
            old, new = sha((self.w.base / c).read_bytes()), sha(text)
            edits[c] = text
        doc = json.loads(json.dumps(self.w.doc).replace(old, new))
        return edits, doc

    def test_every_member_lands_under_its_name(self):
        x, z = self.w.truth, self.z
        want = {"central": x["data_b-_j-"], "stat": [x[f"data_b{b}_j{100 + b}"] for b in range(1, N + 1)],
                "seed": [[x[f"{p}_b{b}_j{100 + b}"] for b in range(1, 21)] for p in ("data", "S1seed45", "S1seed48", "S1seed51", "S1seed54")],
                **{f"universe/{k}": [x[f"S1_{k}_{i}"] for i in range(n)] for k, n in T.BANDS.items()},
                **{f"lateral/{k}": [x[f"lat_{k}_{i}_b-_j-"] for i in (0, 1)] for k in R.LATERAL},
                **{f"cresp/{s}_{e}": x[f"mp1s1_{s}_{e}_b-_j-"] for s in V.SPECIES for e in ("m1", "p1")},
                **{f"{a}/{P}": x[f"5b_{P}_b-_j-"] for a in ("period", "period_truth") for P in V.PERIODS},
                **{f"model/{v}": x[f"L-5D-PV_e_{v}"] for v in ("tune_v1", *V.VERTICES)}}
        for k, v in want.items():
            np.testing.assert_array_equal(z[k], np.array(v), err_msg=k)
        np.testing.assert_array_equal(z["event_xyz"], self.w.events[0])
        np.testing.assert_array_equal(z["flux_weights"], [1 + i % 3 for i in range(100)])
        self.assertEqual((z["n_nucleons"], z["data_pot"], z["exposure_share/PB"]), (3e30, 1e21, 0.3))
        self.assertEqual({k: self.counts[k] for k in T.expected()}, {"central": 1, "stat": N, "seed": 80, "universe": 175, "lateral": 10})

    def test_the_constants_are_the_declarations(self):
        text = (T.REPO / V.DECLARATION).read_text()
        self.assertEqual(sha(text.encode()), V.DECLARATION_SHA256)
        import v2_projection_check_read as fresh
        src = Path(fresh.__file__).read_text()
        for name in ("CENTRAL_UNION", "WEIGHTS", "TABLE", "INPUT_NPZ"):
            self.assertIn(re.search(rf'^{name} = "(\w+)"', src, re.M)[1], text)
        self.assertEqual(sum(T.BANDS.values()), 175)
        self.assertEqual(len(T.BANDS), 38)
        for v in T.V1.values():
            self.assertIn(v, text)
        self.assertNotRegex(src, r"import v2_projection( |$)|import v2_s1|import v2_union|import v2_cresp|import v2_run")

    def test_the_sixteen_cells_are_the_other_maps(self):
        import s1_assemble as sa
        fine = sa.fine_map(H2)
        np.testing.assert_array_equal(self.z["cell16_of_union"], fine[FINE_OF])

    def test_the_arithmetic_runs_and_agrees_with_itself(self):
        mine = T.ours(self.z)
        self.assertEqual(sorted(k for k in mine if k.startswith("M205/") and "sigma" not in k),
                         [f"M205/{k}" for k in ("V", "V_stat", "X_stat", "added_share", "cells", "empty", "f", "g", "prior")])
        np.testing.assert_allclose(np.sqrt(np.diag(mine["M205/V_stat"])), mine["M205/sigma/stat"], rtol=1e-10)
        out = self.tmp / "theirs"
        out.mkdir()
        views = {}
        for k in {k.split("/")[0] for k in mine if "/" in k}:
            views[k] = {"sigma_by_block": {n.split("/")[2]: v.tolist() for n, v in mine.items() if n.startswith(f"{k}/sigma/")}, "empty_bins": mine[f"{k}/empty"].tolist()}
            if f"{k}/added_share" in mine:
                views[k]["added_share"] = mine[f"{k}/added_share"].tolist()
            if f"{k}/neighbour_pairs" in mine:
                views[k]["neighbours"] = {"pairs": mine[f"{k}/neighbour_pairs"].tolist(), "correlation": mine[f"{k}/neighbour_correlation"].tolist(), "median": float(mine[f"{k}/neighbour_median"])}
        def write(m):
            npz = packed(**{k: v for k, v in m.items() if k in ("f16", "C16_total") or k.split("/")[-1] in ("f", "V", "cells", "g", "prior", "V_stat", "X_stat")})
            doc = json.dumps({"views": views, "left_out_share_other_binnings": float(m["left_out_share"])}).encode()
            (out / "projection.npz").write_bytes(npz)
            (out / "projection.json").write_bytes(doc)
            (out / "controls.json").write_text(json.dumps({"pass": True, "inputs_file_sha256": self.w.inputs["sha256"],
                                                            "outputs_sha256": {"projection.npz": sha(npz), "projection.json": sha(doc)}}))
        write(mine)
        worst = T.over_limit(mine, T.theirs(out, self.w.inputs["sha256"]))
        self.assertEqual((set(worst.values()), len(worst)), ({0.0}, len(mine)))
        for k in ("M205/f", "J-Eav-W/V", "M205/X_stat", "M205/V_stat", "TOT/prior", "C16_total"):
            bad = dict(mine)
            bad[k] = mine[k].copy()
            i = np.unravel_index(np.argmax(np.abs(bad[k])), bad[k].shape)
            bad[k][i] *= 1 + (1e-9 if k == "M205/V_stat" else 3e-12)     # its limit is set by the total
            write(bad)
            self.assertGreater(T.over_limit(mine, T.theirs(out, self.w.inputs["sha256"]))[k], 1, k)
        with self.assertRaisesRegex(V.Stop, "same arrays"):
            T.over_limit(mine, {k: v for k, v in mine.items() if k != "LR/f"})
        with self.assertRaisesRegex(V.Stop, "another inputs file"):
            T.theirs(out, "0" * 64)
        # the whole step: refused before the GO is committed, then run once
        write(mine)
        inputs, digest = self.changed({})
        args = ["measure", "--inputs", str(inputs), "--expect-inputs-sha256", digest, "--theirs", str(out), "--out", str(self.tmp / "result")]
        err, said = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(said):
            self.assertEqual(T.main(args), 1)
        self.assertIn("not committed", err.getvalue())
        self.assertEqual((said.getvalue(), (self.tmp / "result").exists()), ("", False))
        git = ["git", "-C", str(inputs.parent), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null"]
        for c in (["init", "-q"], ["add", "GO.md"], ["commit", "-qm", "x"]):
            subprocess.run([*git, *c], check=True)
        with contextlib.redirect_stdout(said):
            self.assertEqual(T.main(args), 0)
        r = json.loads((self.tmp / "result/check.json").read_text())
        self.assertEqual((r["agree"], r["arrays"], r["over_a_limit"]), (True, len(mine), {}))

    def test_a_file_that_is_not_at_its_pin(self):
        for name in ("table.npz", "weights.npz", "stat/data_b3_j103/data_b3_j103.npz", "cresp/mp1s1_em_p1_b-_j-/ensemble-union/mp1s1_em_p1_b-_j-.union.npz",
                     "x01.npz", "truth-PB.npz", "fine-PA.npz", "infl.npz", "rec.txt", "universe.tsv", "models/L-5D-PV_e_gibuu/L-5D-PV_e_gibuu.npz"):
            raw = (self.w.base / name).read_bytes()
            self.stops("not at its pin", {name: raw[:-1] + bytes([raw[-1] ^ 1])})
            self.stops("cannot be read", {name: None})
        with self.assertRaisesRegex(V.Stop, "not at its pin"):
            T.load(self.w.base / "INPUTS.json", "0" * 64, T.Files())

    def test_a_missing_class_or_member(self):
        asm = json.loads((self.w.base / "asm.json").read_text())
        del asm["classes"]["lateral"]
        e, d = self.repin("asm.json", json.dumps(asm).encode(), [])
        self.stops("another inputs file", e, d)
        meta = {"inputs_file_sha256": sha(e["asm.json"]), "members_sha256": {}}
        e["asm.npz"] = packed(meta=json.dumps(meta))
        d["assembly"]["npz"]["sha256"] = sha(e["asm.npz"])
        self.stops("the assembly's classes are", e, d)
        for k, n in (("stat", N), ("universe", 175), ("seed", 80)):
            short = b"\n".join(self.w.manifest(k).split(b"\n")[:-2] + [b""])
            asm = json.loads((self.w.base / "asm.json").read_text())
            m = asm["classes"][k]["manifests"][0]
            rep = json.loads((self.w.base / m["report"]["path"]).read_text())
            rep["manifest"]["sha256"] = m["sha256"] = sha(short)
            m["report"]["sha256"] = sha(json.dumps(rep).encode())
            e, d = self.repin("asm.json", json.dumps(asm).encode(), [])
            e |= {f"{k}.tsv": short, m["report"]["path"]: json.dumps(rep).encode()}
            e["asm.npz"] = packed(meta=json.dumps({"inputs_file_sha256": sha(e["asm.json"])}))
            d["assembly"]["npz"]["sha256"] = sha(e["asm.npz"])
            self.stops(f"{k}: {n - 1} members, {n} wanted", e, d)
        doc = json.loads(json.dumps(self.w.doc))
        del doc["truths"]
        self.stops("not a version-2 projection inputs file", doc=doc)

    def test_the_number_of_replicas(self):
        with mock.patch.object(T, "N_STAT", 2000):
            self.stops("with 2000 replicas")

    def test_the_normalization_is_exactly_version_1s(self):
        for bad in (0.0140001, 0.0014, 1.4, "0.014"):
            asm = json.loads((self.w.base / "asm.json").read_text()) | {"normalization_fraction": bad}
            e, d = self.repin("asm.json", json.dumps(asm).encode(), [])
            self.stops("the normalization uncertainty is .*, not 0.014", e, d)

    def test_a_member_under_another_name(self):
        good = {k: (self.w.base / next(r[i] for r in self.w.rows["universe"] if r[0] == "S1_MaRES_0.npz"), s)
                for i, k, s in ((4, "product", self.w.done["S1_MaRES_0"]["product"]), (6, "side", self.w.done["S1_MaRES_0"]["side"]))}
        says = T.expected()["universe"]
        T.member(T.Files(), good, "S1_MaRES_0", says["S1_MaRES_0"])
        with self.assertRaisesRegex(V.Stop, "its header says"):
            T.member(T.Files(), good, "S1_MaRES_1", says["S1_MaRES_1"])
        other = {**good, "side": (self.w.base / next(r[6] for r in self.w.rows["universe"] if r[0] == "S1_MaRES_1.npz"), self.w.done["S1_MaRES_1"]["side"])}
        with self.assertRaisesRegex(V.Stop, "control 1"):
            T.member(T.Files(), other, "S1_MaRES_0", says["S1_MaRES_0"])

    def test_the_truths_and_the_record(self):
        doc = json.loads(json.dumps(self.w.doc))
        doc["truths"]["PA"], doc["truths"]["PB"] = doc["truths"]["PB"], doc["truths"]["PA"]
        self.stops("PA's truth is not made from PA's input", doc=doc)
        rec = (self.w.base / "rec.txt").read_bytes()
        for old, new, why in ((b"11 of 11", b"10 of 11", "does not certify"), (b"mp1s1_em_p1", b"mp1s1_em_p2", "not at the digest")):
            e, d = self.repin("rec.txt", rec.replace(old, new, 1), ["cresp.json"])
            self.stops(why, e, d)

    def test_the_set_reader_prints_no_value(self):
        rows = [f"s\t{r[i + 1]}\t{(self.w.base / r[i]).stat().st_size}\t{r[i]}" for r in self.w.rows["lateral"] for i in (4, 6)]
        for i, r in enumerate(rows):                                      # the products sit one folder above ensemble-union, as in the real sets
            self.assertTrue(Path(r.split("\t")[3]).name.startswith("lat_"), i)
        tsv = self.tmp / "files.tsv"
        tsv.write_text("\n".join(rows) + "\n")
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(T.main(["set", "--tsv", str(tsv), "--name", "s", "--root", str(self.w.base)]), 0)
        r = json.loads(said.getvalue())["s"]
        self.assertEqual((r["files"], r["pairs that pass control 1"]), (20, 10))
        self.assertTrue(all(type(v) is int for v in r.values()))


class Published(unittest.TestCase):
    """The published files and the comparisons; the projection here is made up."""
    @classmethod
    def setUpClass(cls):
        cls.p = T.published(T.Files())
        cls.cell16 = T.cells16(H2.read_bytes(), json.loads(H2.read_text())["fine_map_sha256_int32le"])
        r = np.random.default_rng(3)
        m205 = np.flatnonzero(cls.p["m"])
        g = cls.p["m"].reshape(V.MUON)
        total = cls.p["m"].sum()
        a = {}
        for k, cells, c in (("M205", m205, cls.p["m"][m205]), ("P-pT", np.arange(14), g.sum(1)), ("P-pz", np.arange(16), g.sum(0)), ("LR", np.arange(2), cls.p["lr"]),
                            ("P-Eav", np.arange(7), np.full(7, total / 7)), ("16", np.arange(16), np.full(16, total / 16))):
            f = c * (1 + 0.05 * r.normal(size=c.size))
            X = f * (1 + 0.02 * r.normal(size=(600, c.size)))
            S = np.cov(X, rowvar=False, ddof=1)
            a |= {f"{k}/cells": cells, f"{k}/f": f, f"{k}/V": S + 0.014 ** 2 * np.outer(f, f), f"{k}/V_stat": S, f"{k}/X_stat": X, f"{k}/prior": c * 1.1}
        cls.a = a | {"TOT/cells": np.arange(1), "f16": a["16/f"], "C16_total": a["16/V"]}
        cls.got = T.comparisons(cls.a, cls.p, cls.cell16, 3)

    def test_the_comparisons_by_direct_sums(self):
        a, p, got = self.a, self.p, self.got
        f, cells = a["M205/f"], a["M205/cells"]
        C = p["V"][cells][:, cells]
        self.assertAlmostEqual(got["M205/integral_ratio"], sum(f) / sum(p["m"][c] for c in cells), places=13)
        self.assertEqual(got["agreement/over_1"].tolist(), [i for i, c in enumerate(cells) if abs(f[i] - p["er"][c]) > a["M205/V"][i, i] ** 0.5])
        np.testing.assert_allclose(got["M205/pull"], [(f[i] - p["m"][c]) / p["V"][c, c] ** 0.5 for i, c in enumerate(cells)], rtol=1e-12)
        self.assertAlmostEqual(got["solve/distance_per_bin"] / ((f - p["m"][cells]) @ np.linalg.inv(C) @ (f - p["m"][cells]) / 205), 1, places=8)
        low = [c for c in range(224) if V.PUB_PT[c // 16 + 1] <= 0.7 and V.PUB_PZ[c % 16 + 1] > 4.5]                # low pT, high p-parallel: R04 to R07
        pub = sum(p["m"][low])
        np.testing.assert_allclose(got["quadrants"][1], [sum(a["f16"][4:8]) / pub - 1, a["C16_total"][4:8, 4:8].sum() ** 0.5 / pub, p["V"][np.ix_(low, low)].sum() ** 0.5 / pub], rtol=1e-11)
        want = sum(abs(a[f"{k}/f"][i] - x) < abs(a[f"{k}/f"][i] - a[f"{k}/prior"][i]) for k, ax in (("P-pT", 1), ("P-pz", 0)) for i, x in enumerate(p["m"].reshape(V.MUON).sum(ax)))
        self.assertEqual(got["closer_of_30"], want)

    def test_the_low_recoil_table(self):
        text = (T.REPO / T.PUBLISHED["low_recoil"][0]).read_text()
        x, C = T.low_recoil(text)
        rows = [ln for ln in text.splitlines() if "cross section:" in ln]
        want = np.zeros(2)
        for ln in rows:
            e0, e1, q0, q1 = map(float, re.findall(r"[\[ ]([\d.]+)(?= -|\))", ln)[:4])
            if e1 <= 0.4 and q0 >= 0.4 and q1 <= 1.2:
                want[int(q0 >= 0.6)] += float(ln.split(":")[-1]) * (e1 - e0) * (q1 - q0)
        np.testing.assert_allclose(x, want, rtol=1e-12)
        self.assertTrue((np.diag(C) > 0).all())
        for bad in (text.replace(rows[7], ""), text.replace("7.22208e-79 ", "", 1)):
            with self.assertRaises(V.Stop):
                T.low_recoil(bad)

    def test_a_published_file_that_is_not_at_its_pin(self):
        for k, (path, _) in T.PUBLISHED.items():
            with mock.patch.dict(T.PUBLISHED, {k: (path, "0" * 64)}), self.assertRaisesRegex(V.Stop, "not at its pin"):
                T.published(T.Files())

    def test_the_limits_see_a_small_change(self):
        same, full = {k: np.array(v, copy=True) for k, v in self.got.items()}, T.full_ratio(self.a, self.p)
        worst, near = T.over_limit_2(self.got, same, full)
        self.assertEqual(set(worst.values()), {0.0})
        self.assertFalse(any(v["wider_limit_needed"] for v in near.values()))
        for k, v in self.got.items():
            v = np.asarray(v)
            if v.size == 0 or k in T.NEAR:
                continue
            y = np.array(v, copy=True)
            i = np.unravel_index(np.argmax(np.abs(y)), y.shape)
            y[i] += 1 if v.dtype.kind in "iu" else 3e-12 * max(abs(y[i]), 1)
            self.assertGreater(T.over_limit_2(self.got, {**same, k: y}, full)[0][k], 1, k)
        with self.assertRaisesRegex(V.Stop, "same numbers"):
            T.over_limit_2(self.got, {k: v for k, v in same.items() if k != "quadrants"}, full)

    def test_the_wider_limits_of_a_nearly_singular_matrix(self):
        """Each number's limit written out again, at three sizes of ratio; the three matrices have different ratios."""
        self.assertAlmostEqual(T.full_ratio(self.a, self.p) / V.eig_ratio(self.p["V"][self.a["M205/cells"]][:, self.a["M205/cells"]]), 1, places=9)
        base = {k: np.array(v, copy=True) for k, v in self.got.items()}
        base |= {"drawn/chi2_calibrated": np.array(210.0), "solve/secondary_chi2": np.array(230.0), "drawn/half_changes": np.array([0.03, -0.02]), "shape/secondary_printed": 1}
        for first, second, full in ((1e-3, 2e-3, 5e-3), (1e-6, 1e-7, 1e-8), (1e-12, 1e-10, 1e-13)):
            a = {**base, "eigen/primary": np.array(first), "eigen/secondary": np.array(second)}
            lim = {"eigen/primary": 1e-14, "eigen/secondary": 1e-14}
            for k, ratio, usual in (("solve/primary_chi2", first, 1e-12), ("solve/distance_per_bin", full, 1e-12), ("solve/secondary_chi2", second, 1e-12),
                                    ("drawn/chi2_calibrated", second, 1e-10), ("drawn/half_changes", second, 1e-10)):
                lim[k] = min(max(usual, 1e-14 / ratio), 1e-4) * (1 if k == "drawn/half_changes" else abs(float(a[k])))
            self.assertEqual(set(lim), set(T.NEAR))
            for k, x in lim.items():
                for times, over in ((3, True), (0.5, False)):
                    y = np.array(a[k], float, copy=True)
                    y[(0,) * y.ndim] += times * x
                    worst, near = T.over_limit_2(a, {**a, k: y}, full)
                    self.assertEqual({q for q, v in worst.items() if v > 1}, {k} if over else set(), (k, times, first))
                    self.assertAlmostEqual(near[k]["limit"] / x, 1, places=3)
                    self.assertAlmostEqual(near[k]["difference"] / (times * x), 1, places=1)
                    self.assertEqual(near[k]["eigenvalue_ratio"], full if k == "solve/distance_per_bin" else second if k.startswith("drawn/") or "secondary" in k else first)
                    self.assertEqual(near[k]["wider_limit_needed"], times * x > near[k]["usual_limit"])

    def test_compare_needs_the_agreed_projection(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
            raw = json.dumps({"schema": "v2-projection-check/1", "agree": False}).encode()
            (Path(d) / "check.json").write_bytes(raw)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(T.main(["compare", "--check", d, "--expect-check-sha256", sha(raw), "--theirs", d, "--out", d + "/x.json"]), 1)
            self.assertIn("did not agree", err.getvalue())

    @unittest.skipUnless((ND / "v2_projection_compare.py").exists(), "ens-build's program is not in this checkout")
    def test_the_two_programs_agree_on_made_up_numbers(self):
        import v2_projection_compare as pc
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d, mock.patch.object(pc.rho, "__defaults__", (3,)):
            for k, v in pc.compare(self.a).items():
                (Path(d) / k).write_text(json.dumps({**v, "controls_sha256": "x"}))
            worst, _ = T.over_limit_2(self.got, T.their_comparisons(Path(d), "x"), T.full_ratio(self.a, self.p))
        self.assertEqual({k: v for k, v in worst.items() if not v <= 1}, {})


if __name__ == "__main__":
    unittest.main()
