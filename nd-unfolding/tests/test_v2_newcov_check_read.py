#!/usr/bin/env python3
"""Tests of v2_newcov_check_read.py on made-up runs, kept in memory. No version-2 file is opened."""
import copy
import io
import json
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_newcov_check_read as Q  # noqa: E402
import test_v2_newcov_check as T  # noqa: E402
N, P, V, R = Q.N, Q.P, Q.V, Q.R
UNCHANGED = {f"S1_{b}_{i}" for b in ("EtaNCEL", "MaNCEL", "NormDISCC", "NormNCRES") for i in (0, 1)}
Z = GOOD = None


class Memory:
    """npz files by path; the sums are not tested here (that is done in Listing and by v2_projection_check_read's Files)."""

    def __init__(self, d):
        self.d = d

    def npz(self, path, sha):
        return self.d[str(path)]


class Made(Memory):
    """The new runs in memory, with what Q.Runs offers."""

    def __init__(self, d, listed, changed):
        super().__init__(d)
        self.listed, self.changed = listed, changed

    product = Q.Runs.product

    @property
    def at(self):
        return self.d


def fake(*what) -> str:
    return P.digest("/".join(map(str, what)).encode())


def product(x, meta):
    fine_v, idx = V.common.volume(V.FINE).ravel(), np.unravel_index(np.arange(V.N_UNION), V.SHAPE)
    fine = np.ravel_multi_index((V.PARENT_PT[idx[0]], *idx[1:]), tuple(e.size - 1 for e in V.FINE))
    return {"xsec_flat": np.bincount(fine, weights=x.ravel() * V.VOLUME) / fine_v, "shape": np.array(Q.P.FINE_SHAPE), "meta": np.array(json.dumps(meta))}


def rounded(w):
    """The weights as version 2 stores them."""
    return np.asarray(w).astype(np.float32).astype(float)


def runs(z):
    """(the new runs, version 2's own products) as they should be: the 159 a little larger than version 2, eight the same as before."""
    d, listed, old = {}, {}, {}
    lost = ~V.has_hadronic(z["event_xyz"])
    cell = V.s5e_trace.flat_index(z["event_xyz"][:, :2], V.UNION[:2])[lost]
    s0, s4 = (np.bincount(cell, weights=w[lost], minlength=272).reshape(17, 16) for w in (z["event_w"], rounded(z["event_w"])))
    changed = {}
    for run, (kind, what, i) in Q.wanted().items():
        x = np.asarray(z[f"model/{what}"] if i is None else z[f"universe/{what}"][i])
        head, wt, flux, number = {"input_npz_sha256": P.INPUT_NPZ}, "-", np.asarray(z["flux"]), -1
        if i is not None:
            flux = flux * (1.01 + 1e-4 * i) if what == "Flux" else flux
            number = i if what == "Flux" else -1
            wt = fake("wt", what, i)
            head |= {"schema": "s5p-universe/1", "universe": f"{what}:{i}", "estimator_seed": 42, "bkg_dump_sha256": fake("b"), "config": "R", "iters": 5,
                     "estimator_params": [1], "slurm_job": "1", "bank_weight_sha256": {k: fake(k, what, i) for k in ("wt", "wr", "tdw")},
                     "universe_info": {"flux_ratio_mean": float(np.mean(flux / z["flux"]))}}
        old[run] = product(x, head)
        if kind == Q.OWN:
            changed[run] = 0 if run in UNCHANGED else 9
        if changed.get(run):
            x, wt = x * 1.001, fake("own wt", what, i)
            head = copy.deepcopy(head)
            head["bank_weight_sha256"]["wt"] = wt
        p = product(x, head | ({"slurm_job": "2"} if i is not None else {}))
        r = {k: fake(k, run) for k in Q.HEAD} | {"run": run, "class": kind, "own_wt_sha256": wt, "xsec_sha256": P.digest(p["xsec_flat"].tobytes())}
        if kind == Q.SHAPE:
            r["weights_sha256"] = "-"
        d[f"{run}/product/{run.removeprefix('old_')}.npz"] = p
        d[f"{run}/record.union.npz"] = {"union_xsec": x, **{f"union_edges_{k}": e for k, e in enumerate(V.UNION)}, "meta": json.dumps(
            {"schema": "ensemble-union/1", "definition": "139", "input_npz_sha256": P.INPUT_NPZ, "product_identity_sha256": V.common.product_identity_sha256(p)})}
        d[f"{run}/record.added.npz"] = {"edges_pt": V.UNION[0], "edges_pz": V.UNION[1], "flux_edges_pt": V.FINE[0], "flux": flux, "n_nucleons": z["n_nucleons"],
                                        "data_pot": z["data_pot"], "events": (s0 > 0).astype(int), "without": 2801, "sum": s0.copy(), "sum_stored": s4.copy(),
                                        "sum_released": s4.copy(), "run": np.array(run),
                                        "product_sha256": np.array(r["product_sha256"]), "weights_sha256": np.array(r["weights_sha256"].replace("-", "")),
                                        "own_wt_sha256": np.array(wt.replace("-", "")), "flux_universe": np.array(number)}
        listed[run] = r
    fac = 1e4 / (np.asarray(z["flux"])[V.PARENT_PT][:, None] * z["n_nucleons"] * z["data_pot"])
    return Made(d, listed, changed), old, s0 * fac


def setUpModule():
    global Z, GOOD
    T.setUpModule()
    GOOD = runs(T.Z)
    Z = T.Z | {"event_w": rounded(T.Z["event_w"])}                   # as in the real files: the runs' ``sum`` comes from unrounded weights


class NewRuns(unittest.TestCase):
    def setUp(self):
        made, old, self.s = GOOD
        self.r = Made({k: dict(v) for k, v in made.d.items()}, {k: dict(v) for k, v in made.listed.items()}, dict(made.changed))
        self.old = {k: dict(v) for k, v in old.items()}
        self.d = self.r.d

    def read(self):
        return Q.new_members(Memory(self.old), self.r, {k: (k, "") for k in self.old}, Z)

    def stops(self, why):
        with self.assertRaisesRegex(N.V.Stop, why):
            self.read()

    def head(self, run, change, where=None):
        """Change a product's header, and its side file's link with it."""
        d = self.d if where is None else where
        name = next(k for k in d if k == run or k.startswith(f"{run}/product/"))
        m = json.loads(str(d[name]["meta"]))
        change(m)
        d[name] = {**d[name], "meta": np.array(json.dumps(m))}
        if where is None:
            self.link(run, name)

    def link(self, run, name):
        side = self.d[f"{run}/record.union.npz"]
        side["meta"] = json.dumps(json.loads(side["meta"]) | {"product_identity_sha256": V.common.product_identity_sha256(self.d[name])})
        self.r.listed[run]["xsec_sha256"] = P.digest(self.d[name]["xsec_flat"].tobytes())

    def swap(self, a, b, what):
        for end in what:
            x, y = (next(k for k in self.d if k.startswith(f"{r}/{end}")) for r in (a, b))
            self.d[x], self.d[y] = self.d[y], self.d[x]

    def test_all_right(self):
        new, seen = self.read()
        self.assertEqual((seen["runs"], seen["known answers that hold"], seen["with their own weights"]), (180, 13, 167))
        self.assertEqual((seen["of these, equal to version 2's old product"], set(seen["their names"])), (8, UNCHANGED))
        self.assertTrue(np.array_equal(new["universe/MaRES"][1], Z["universe/MaRES"][1] * 1.001))
        self.assertTrue(np.array_equal(new["universe/EtaNCEL"][1], Z["universe/EtaNCEL"][1]))
        self.assertTrue(np.allclose(new["added/MaRES"][0], self.s, rtol=1e-13, atol=0))
        self.assertTrue(np.allclose(new["added/Flux"][7], self.s / 1.0107, rtol=1e-13, atol=0))     # its own flux

    def test_a_known_answer_that_differs_in_the_last_bit(self):
        for run in ("S1_GEANT_Pion_1", "old_S1_Flux_0", "ms139_gibuu"):
            self.setUp()
            x = self.old[run]["xsec_flat"].copy()
            x[777] = np.nextafter(x[777], 1)
            self.old[run]["xsec_flat"] = x
            self.stops(f"known answer {run}")

    def test_the_known_answers_come_before_any_new_result(self):
        self.assertEqual([k for k, w in list(Q.wanted().items())[:13] if w[0] == Q.OWN], [])
        opened = []
        self.r.npz = lambda path, sha: opened.append(path) or self.d[path]
        x = self.old["S1_MinosEfficiency_1"]["xsec_flat"].copy()
        x[777] = np.nextafter(x[777], 1)
        self.old["S1_MinosEfficiency_1"]["xsec_flat"] = x
        self.stops("known answer S1_MinosEfficiency_1")
        self.assertFalse({p.split("/")[0] for p in opened} & set(self.r.changed))

    def test_swapped_files(self):
        """A1: two runs' files in each other's place, with the sums of the list swapped too, so that only the names inside can tell."""
        for a, b in (("S1_MaRES_0", "S1_MaRES_1"), ("S1_LowQ2_0", "S1_MaRES_0"), ("S1_Flux_3", "S1_Flux_4"), ("S1_EtaNCEL_0", "S1_EtaNCEL_1")):
            self.setUp()
            self.swap(a, b, ["record.added.npz"])
            self.stops(f"{a}: the sums of the 2801 events belong to something else")
            self.setUp()
            self.swap(a, b, ["record.added.npz", "record.union.npz", "product/"])
            self.stops(f"{a}: its header says")

    def test_each_name_in_the_added_file(self):
        for key, value in (("run", "S1_MaRES_1"), ("product_sha256", fake(1)), ("weights_sha256", fake(1)), ("own_wt_sha256", fake(1)), ("flux_universe", 0)):
            self.setUp()
            self.d["S1_MaRES_0/record.added.npz"][key] = np.array(value)
            self.stops(rf"belong to something else \({key}\)")
            del self.d["S1_MaRES_0/record.added.npz"][key]
            self.stops(rf"belong to something else \({key}\)")
        self.setUp()
        self.d["S1_Flux_3/record.added.npz"]["flux_universe"] = np.array(4)
        self.stops("flux_universe")

    def test_fluxes(self):
        self.d["S1_Flux_3/record.added.npz"]["flux"] = self.d["S1_Flux_4/record.added.npz"]["flux"]     # the names are right, the flux isn't
        self.stops("S1_Flux_3: its flux is another universe's")
        self.head("S1_Flux_3", lambda m: m["universe_info"].update(json.loads(str(self.old["S1_Flux_4"]["meta"]))["universe_info"]), self.old)
        self.stops("two of the 100 fluxes are the same")
        self.setUp()
        f = self.d["old_S1_Flux_0/record.added.npz"]["flux"].copy()
        f[:2] = f[:2] + np.array([1e-3, -1e-3 * Z["flux"][1] / Z["flux"][0]]) * f[0]                     # the same mean ratio, another flux
        self.d["old_S1_Flux_0/record.added.npz"]["flux"] = f
        self.stops("Flux 0 has two fluxes")

    def test_old_results_under_new_names(self):
        """A2: version 2's product again, or one that changed although it can't."""
        def old_product(run):
            _, what, i = Q.wanted()[run]
            name = self.r.product(run)
            self.d[name] = {**self.d[name], "xsec_flat": self.old[run]["xsec_flat"]}
            self.d[f"{run}/record.union.npz"]["union_xsec"] = np.asarray(Z[f"universe/{what}"][i])
            self.link(run, name)
        old_product("S1_MaRES_0")
        self.stops("S1_MaRES_0: its cross section equals version 2's, against")
        self.setUp()
        self.r.changed["S1_EtaNCEL_0"] = 5
        self.stops("S1_EtaNCEL_0: its truth weights are version 2's, against")
        self.setUp()
        self.r.changed["S1_MaRES_0"] = 0
        self.stops("S1_MaRES_0: its truth weights are not version 2's, against")
        self.setUp()                                                    # the old weights by name as well, and nothing says so
        wt = json.loads(str(self.old["S1_MaRES_0"]["meta"]))["bank_weight_sha256"]["wt"]
        self.head("S1_MaRES_0", lambda m: m["bank_weight_sha256"].update(wt=wt))
        self.r.listed["S1_MaRES_0"]["own_wt_sha256"] = wt
        self.d["S1_MaRES_0/record.added.npz"]["own_wt_sha256"] = np.array(wt)
        self.stops("S1_MaRES_0: its truth weights are version 2's, against")
        self.setUp()                                                    # the eight must stay as they were
        run, name = "S1_NormDISCC_1", self.r.product("S1_NormDISCC_1")
        self.d[name] = product(np.asarray(Z["universe/NormDISCC"][1]) * 1.001, json.loads(str(self.d[name]["meta"])))
        self.d[f"{run}/record.union.npz"]["union_xsec"] = np.asarray(Z["universe/NormDISCC"][1]) * 1.001
        self.link(run, name)
        self.stops("S1_NormDISCC_1: its cross section differs from version 2's, against")

    def test_headers(self):
        self.head("S1_MaRES_0", lambda m: m["bank_weight_sha256"].update(wt=fake(3)))
        self.stops("names other truth weights than the list")
        for change in (lambda m: m["bank_weight_sha256"].update(wr=fake(3)), lambda m: m.update(iters=4), lambda m: m["bank_weight_sha256"].pop("tdw"),
                       lambda m: m.update(bkg_dump_sha256=fake(3))):
            self.setUp()
            self.head("S1_MaRES_0", change)
            self.stops("S1_MaRES_0: its header differs from version 2's")
        self.setUp()
        self.head("S1_MaRES_0", lambda m: m.update(universe="MaRES:1"))
        self.stops("its header says")
        self.setUp()
        self.r.listed["ms139_nuwro"]["own_wt_sha256"] = fake(3)
        self.d["ms139_nuwro/record.added.npz"]["own_wt_sha256"] = np.array(fake(3))
        self.stops("a starting shape with own truth weights")

    def test_tune_v1_sums(self):
        a = "ms139_tune_v1/record.added.npz"
        s, kept = self.d[a]["sum"], self.d[a]["sum_stored"]
        far = np.abs(s - kept)[kept > 0] / kept[kept > 0]
        self.assertTrue(1e-9 < far.max() < 6e-8)                     # rounding alone, far over the limit of 1e-12, and it is no fault
        self.read()
        top = np.unravel_index(np.argmax(s), s.shape)
        for key, factor, why in (("sum_stored", 1 + 1e-11, "stored weights aren't the central's"), ("sum_released", 1 + 1e-11, "released weights aren't the central's"),
                                 ("sum", 1 + 1.3e-7, "more than rounding"), ("sum", 1 - 1.3e-7, "more than rounding"),
                                 *((k, 0, "fill other bins") for k in ("sum", "sum_stored", "sum_released"))):
            self.setUp()
            self.d[a][key] = self.d[a][key].copy()
            self.d[a][key][top] *= factor
            self.stops(why)
        for key in ("sum_stored", "sum_released"):
            self.setUp()
            del self.d[a][key]
            self.stops("no sums of the stored weights")

    def test_wrong_files(self):
        a = "S1_MaRES_0/record.added.npz"
        for key, value, why in (("flux", np.asarray(Z["flux"]) * 1.01, "its flux"), ("edges_pt", V.UNION[0] * 1.01, "other edges"), ("without", 2800, "the events"),
                                ("data_pot", 2e21, "exposure"), ("sum", -self.d[a]["sum"], "17 x 16 sums"), ("events", np.zeros((17, 16), int), "a sum without events")):
            self.setUp()
            self.d[a][key] = value
            self.stops(why)
        self.setUp()
        self.d["S1_Flux_3/record.added.npz"]["flux"] = np.asarray(Z["flux"])
        self.stops("its flux is the central one")
        self.setUp()
        n = self.d[a]["events"] = self.d[a]["events"].copy()
        n[0, 0] += 1
        self.stops("lie in other bins")
        self.setUp()
        self.d["S1_MaRES_0/product/S1_MaRES_0.npz"]["xsec_flat"] = self.d["S1_MaRES_1/product/S1_MaRES_1.npz"]["xsec_flat"]
        self.stops("control 1")
        self.setUp()
        self.r.listed["S1_MaRES_0"]["xsec_sha256"] = fake(1)
        self.stops("its cross section isn't the listed one")
        self.setUp()
        m = self.d["S1_MaRES_0/record.union.npz"]
        m["meta"] = json.dumps(json.loads(m["meta"]) | {"product_identity_sha256": fake(1)})
        self.stops("its side file belongs to another product")
        self.setUp()
        self.d["S1_MaRES_0/product/second.npz"] = self.d["S1_MaRES_0/product/S1_MaRES_0.npz"]
        self.stops("2 products")


class Listing(unittest.TestCase):
    """The lists, tables, archives and the match's report, as files. Q.Runs opens no result, so the archives hold a few bytes per run."""

    def write(self, t, change=None):
        """A right set of files; ``change`` may alter the parts before they are written and pinned."""
        want, w = Q.wanted(), {"match": {"passed": True, "variations": {k[3:]: {"missed_weights_changed": int(k not in UNCHANGED)} for k, v in Q.wanted().items() if v[0] == Q.OWN}}}
        trial = [f"ms139_{s}" for s in Q.SHAPES] + ["old_S1_Flux_0", "S1_Flux_0", "S1_GEANT_Neutron_0", "S1_MaRES_0"]
        w["steps"] = {"trial": [trial], "all": [[r for r in want if r not in trial][k::4] for k in range(4)]}
        w["rows"] = {r: {c: fake(c, r) for c in Q.HEAD} | {"run": r, "class": want[r][0]} for r in want}
        w["table"] = {r: {c: w["rows"][r].get(c, "1") for c in Q.TABLE_HEAD} | {"state": "PASS", **({} if want[r][0] == Q.OWN else {"own_wt_sha256": "-"})} for r in want}
        w["files"] = {r: [f"{r}/product/{r}.npz", f"{r}/record.union.npz", f"{r}/record.added.npz"] for r in want}
        w["check"], w["pins"], w["heads"] = {}, {}, {"members": Q.HEAD, "table": Q.TABLE_HEAD}
        if change:
            change(w)

        def put(name, raw):
            (t / name).write_bytes(raw)
            return {"path": name, "sha256": P.digest(raw)}

        def text(head, rows):
            return "".join("\t".join(x) + "\n" for x in [head, *([r[c] for c in head] for r in rows)]).encode()
        doc = {"schema": "v2-newcov-runs/1", "match": put("match.json", json.dumps(w["match"]).encode()), "steps": {}}
        for step, parts in w["steps"].items():
            m = put(f"{step}.tsv", text(w["heads"]["members"], [w["rows"][r] for p in parts for r in p]))
            c = {"pass": True, "step": step, "runs": sum(map(len, parts)), "members_sha256": m["sha256"]} | w["check"].get(step, {})
            doc["steps"][step] = {"members": m, "check": put(f"{step}.check.json", json.dumps(c).encode()), "parts": []}
            for k, p in enumerate(parts):
                b = io.BytesIO()
                with tarfile.open(fileobj=b, mode="w") as tar:
                    for name in (n for r in p for n in w["files"][r]):
                        i = tarfile.TarInfo(name)
                        i.size = 3
                        tar.addfile(i, io.BytesIO(b"abc"))
                doc["steps"][step]["parts"].append({"table": put(f"{step}-{k}.tsv", text(w["heads"]["table"], [w["table"][r] for r in p])), "archive": put(f"{step}-{k}.tar", b.getvalue())})
        doc |= w["pins"]
        return put("runs.json", json.dumps(doc).encode())["sha256"], doc["match"]["sha256"]

    def open(self, change=None, match=None):
        with tempfile.TemporaryDirectory() as t:
            sha, m = self.write(Path(t), change)
            keep, Q.MATCH_SHA256 = Q.MATCH_SHA256, match or m
            try:
                return Q.Runs(Q.Files(), Path(t) / "runs.json", sha)
            finally:
                Q.MATCH_SHA256 = keep

    def test_all_right(self):
        r = self.open()
        self.assertEqual((len(r.listed), len(r.table), len(r.at)), (180, 180, 540))
        self.assertEqual({k for k, n in r.changed.items() if n == 0}, UNCHANGED)
        self.assertEqual(r.product("S1_Flux_7"), "S1_Flux_7/product/S1_Flux_7.npz")
        with self.assertRaisesRegex(N.V.Stop, "not the listed file"):
            r.npz("S1_Flux_7/record.union.npz", fake(1))
        with self.assertRaisesRegex(N.V.Stop, "isn't in the archives"):
            r.npz("S1_Flux_7/other.npz", fake(1))

    def test_the_real_report_is_pinned(self):
        self.assertEqual(Q.MATCH_SHA256, "7c6daed904110abab29d40d61c060dfd8f04cbe87d871abd252b82ad2d46cf00")
        with self.assertRaisesRegex(N.V.Stop, "fixed before the runs"):
            self.open(match=fake(1))

    def test_each_fault(self):
        def row(run, col, value, where="rows"):
            return lambda w: w[where][run].update({col: value})

        def both(run, col, value):
            return lambda w: (w["rows"][run].update({col: value}), w["table"][run].update({col: value}))

        def other(w):
            for a in ("rows", "table"):
                w[a]["S1_MaRES_0"]["run"] = "S1_MaRES_9"
        for change, why in ((other, "belongs elsewhere|aren't the 180"), (both("S1_MaRES_0", "class", "detector"), "is in class"),
                            (row("S1_MaRES_0", "state", "exit 1", "table"), "its state is"), (row("S1_MaRES_0", "xsec_sha256", fake(1)), "the job's table differ"),
                            (row("S1_MaRES_0", "own_wt_sha256", fake(1)), "other truth weights than the list"),
                            (row("S1_GEANT_Pion_0", "own_wt_sha256", fake(1), "table"), "other truth weights than the list"),
                            *((row("S1_MaRES_0", c, fake(c, "S1_LowQ2_1")), "share a file") for c in ("product_sha256", "side_sha256", "added_sha256")),
                            (both("S1_MaRES_0", "weights_sha256", fake("weights_sha256", "S1_LowQ2_1")), "share a file"),
                            (lambda w: w["check"].update(trial={"pass": False}), "its check did not pass"), (lambda w: w["check"].update(all={"members_sha256": fake(1)}), "its check did not pass"),
                            (lambda w: w["check"].update(all={"step": "trial"}), "its check did not pass"), (lambda w: w["steps"]["all"][2].pop(), "its check did not pass"),
                            (lambda w: w["steps"]["all"][0].append("S1_MaRES_0") or w["check"].update(all={"runs": 172}), "runs, not 172"),
                            (lambda w: w["steps"]["all"][0].append("S1_Flux_1"), "listed twice"),
                            (lambda w: w["steps"]["all"][0].pop() and w["steps"]["all"][0].append("S1_MaRES_0"), "in both lists"),
                            (lambda w: w["files"]["S1_MaRES_0"].append("S1_Flux_1/product/S1_Flux_1.npz"), "is there twice or belongs"),
                            (lambda w: w["files"]["S1_MaRES_0"].append("S1_MaRES_0/record.union.npz"), "is there twice or belongs"),
                            (lambda w: w["files"]["S1_MaRES_0"].append("S1_MaRES_7/record.json"), "is there twice or belongs"),
                            (lambda w: w["match"].update(passed=False), "the match did not pass"), (lambda w: w["match"]["variations"].pop("MaRES_0"), "isn't about the 167"),
                            (lambda w: w["heads"].update(members=Q.HEAD[:-1]), "other columns"), (row("S1_MaRES_0", "max_off_one", ""), "malformed row"),
                            (lambda w: w["pins"].update(schema="x"), "not a file of the new runs")):
            with self.subTest(why=why), self.assertRaisesRegex(N.V.Stop, why):
                self.open(change)


class Comparing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c = N.sixteen(Z, T.NEW)
        rel = c["C_PL5D"] / np.outer(c["f"], c["f"])                       # stored as a fraction of f, as in version 2's own file
        c["C_PL5D"] = rel * np.outer(c["f"], c["f"])
        cls.c = c | {"C_PL5D_rel": rel, "C_model_frac": c["C_model_abs"] / np.outer(c["f"], c["f"])}
        cls.b = N.projections(Z, T.NEW, cls.c["C_e"], cls.c["C_e_infl"])
        cls.cells = {k: v for k, v in cls.c.items() if k not in ("C_e_infl", "C_rep", "C_resp", "C_PL5D", "C_PL5D_rel", "eigenvalues")}
        cls.t = {"assembly": cls.cells, "inflation": {k: cls.c[k] for k in ("C_e", "C_e_infl")}, "cresp": {"C_resp": cls.c["C_resp"]},
                 "run_periods": {"C_PL5D": {"C_PL5D_rel": rel.tolist()}},
                 "projection": {k: v for k, v in cls.b.items() if "/again/" not in k and "/sigma/" not in k} | {"C16_total": cls.c["C_rep"], "f16": cls.c["f"]},
                 "muon_blocks": {k.replace("/again/", "/C_band_"): v for k, v in cls.b.items() if "/again/" in k and k.split("/")[0] in Q.MUON} | {"assumed/TOT/V": cls.b["TOT/V"]}}

    def worst(self, **change):
        return Q.differences(self.c, self.b, {k: v | change.get(k, {}) for k, v in self.t.items()})

    def over(self, **k):
        return {n for n, v in self.worst(**k).items() if not v <= 1}

    def without(self, name, key):
        return {k: {a: b for a, b in v.items() if (k, a) != (name, key)} for k, v in self.t.items()}

    def test_the_same_passes(self):
        w = self.worst()
        self.assertEqual(max(w.values()), 0)
        self.assertEqual(len([k for k in w if k.startswith("cells/")]), 46 + 5 + 2)
        self.assertEqual(len([k for k in w if k.startswith("taken over/")]), 14 + 3)
        self.assertEqual(len([k for k in w if "/C_band_" in k and k.split("/")[0] in Q.MUON]), 4 * 34)
        self.assertEqual({k.split("/")[0] for k in w if k.endswith("/V")}, {R.OUT_NAME.get(n, n) for n in V.BINNINGS})

    def test_each_kind_of_difference_is_seen(self):
        c, b = self.c, self.b
        self.assertEqual(self.over(assembly={"C_stat": c["C_stat"] * (1 + 1e-15)}), {"taken over/C_stat"})
        self.assertEqual(self.over(assembly={"C_model_frac": c["C_model_frac"] * (1 + 1e-15)}), {"taken over/C_model_frac"})
        self.assertEqual(self.over(assembly={"C_band_MaRES": c["C_band_MaRES"] + 2e-13 * np.outer(c["f"], c["f"])}), {"cells/C_band_MaRES"})
        s = np.sqrt(np.diag(c["C_rep"]))
        self.assertEqual(self.over(projection={"C16_total": c["C_rep"] + 2e-10 * np.outer(s, s)}), {"cells/C_rep"})
        self.assertEqual(self.over(inflation={"C_e_infl": c["C_e_infl"] + 2e-10 * np.outer(s, s)}), {"cells/C_e_infl"})
        self.assertEqual(self.over(inflation={"C_e": c["C_e"] * (1 + 1e-15)}), {"the same in two files/C_e"})
        self.assertEqual(self.over(projection={"f16": c["f"] * (1 + 1e-15)}), {"the same in two files/f"})
        self.assertEqual(self.over(projection={"P-q3/f": b["P-q3/f"] * (1 + 2e-12)}), {"P-q3/f"})
        s = np.sqrt(np.diag(b["TOT/V"]))
        self.assertEqual(self.over(muon_blocks={"TOT/C_band_Flux": b["TOT/again/Flux"] + 2e-10 * np.outer(s, s)}), {"TOT/C_band_Flux"})
        self.assertEqual(self.over(projection={"LR/V": np.full((2, 2), np.nan)}), {"LR/V"})
        self.assertEqual(self.over(projection={"P-W/cells": b["P-W/cells"][::-1]}), {"P-W/cells"})

    def test_response_and_run_periods_to_the_last_bit(self):
        """A3: both must be version 2's own bits; the run periods as the stored fraction, before the product with f."""
        c, rel = self.c, self.c["C_PL5D_rel"].copy()
        self.assertEqual(self.over(cresp={"C_resp": np.nextafter(c["C_resp"], 1)}), {"taken over/C_resp"})
        rel[3, 4] = np.nextafter(rel[3, 4], 1)
        self.assertEqual(self.over(run_periods={"C_PL5D": {"C_PL5D_rel": rel.tolist()}}), {"taken over/C_PL5D_rel"})

    def test_a_missing_block(self):
        """B5: all 34 blocks in all four muon binnings, or it stops."""
        for name, key, why in (("muon_blocks", "P-pz/C_band_MaRES", "the 34 blocks.*P-pz/C_band_MaRES"), ("assembly", "C_seed", "missing there"), ("assembly", "C_model_frac", "missing there")):
            with self.assertRaisesRegex(N.V.Stop, why):
                Q.differences(self.c, self.b, self.without(name, key))
        with self.assertRaisesRegex(N.V.Stop, "the 34 blocks"):
            self.worst(muon_blocks={"M205/C_band_GEANT_Pion": self.b["M205/V"]})
        with self.assertRaisesRegex(N.V.Stop, "the other program's files"):
            Q.differences(self.c, self.b, {k: v for k, v in self.t.items() if k != "cresp"})

    def test_version_2s_own_files(self):
        """``version2`` reads the response and the run periods from their own files, and N.taken_over puts their bits into this program's matrices."""
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            np.savez(t / "a.npz", **self.cells)
            np.savez(t / "r.npz", C_resp=self.c["C_resp"] * (1 + 1e-15))
            (t / "p.json").write_text(json.dumps(self.t["run_periods"]))
            pin = {k: {"path": k, "sha256": P.digest((t / k).read_bytes())} for k in ("a.npz", "r.npz", "p.json")}
            v2 = Q.version2(Q.Files(), t, {"assembly": {"npz": pin["a.npz"]}, "cresp": {"npz": pin["r.npz"]}, "run_periods": {"readout": pin["p.json"]}})
        self.assertEqual(v2["C_PL5D_rel"].tobytes(), self.c["C_PL5D_rel"].tobytes())
        self.assertEqual(v2["C_PL5D"].tobytes(), self.c["C_PL5D"].tobytes())
        got = N.taken_over(N.sixteen(Z, T.NEW), v2)
        self.assertEqual(got["C_resp"].tobytes(), (self.c["C_resp"] * (1 + 1e-15)).tobytes())
        v2["C_resp"] = v2["C_resp"] * 1.01
        with self.assertRaisesRegex(N.V.Stop, "C_resp, taken over"):
            N.taken_over(N.sixteen(Z, T.NEW), v2)

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            np.savez(t / "cells16.npz", **self.c)
            np.savez(t / "bins.npz", **self.b)
            sha = {k: P.digest((t / k).read_bytes()) for k in ("cells16.npz", "bins.npz")}
            (t / "check.json").write_text(json.dumps({"schema": "v2-newcov-check/1", "rules_sha256": N.RULES_SHA256, "outputs_sha256": sha}))
            for k, v in self.t.items():
                if k == "run_periods":
                    (t / k).write_text(json.dumps(v))
                else:
                    np.savez(t / f"{k}.npz", **v)
            np.savez(t / "bad.npz", **{**self.t["projection"], "P-Eav/V": self.b["P-Eav/V"] * 1.01})

            def run(projection, out):
                names = {k: k if k == "run_periods" else f"{k}.npz" for k in self.t} | {"projection": projection}
                (t / "t.json").write_text(json.dumps({k: {"path": f, "sha256": P.digest((t / f).read_bytes())} for k, f in names.items()}))
                say = io.StringIO()
                with redirect_stdout(say), redirect_stderr(say):
                    rc = Q.main(["compare", "--mine", str(t), "--expect-mine-sha256", P.digest((t / "check.json").read_bytes()), "--theirs", str(t / "t.json"),
                                 "--expect-theirs-sha256", P.digest((t / "t.json").read_bytes()), "--out", str(t / out)])
                return rc, say.getvalue()
            self.assertEqual(run("projection.npz", "a.json")[0], 0)
            rc, say = run("bad.npz", "b.json")
            self.assertEqual(rc, 3)
            self.assertIn("over: P-Eav/V", say)
            self.assertNotRegex(say, r"\d\.\d")                       # names and counts, never a value
            self.assertEqual(json.loads((t / "b.json").read_text())["agree"], False)
            self.assertEqual(run("projection.npz", "a.json")[0], 1)          # an existing file is never written over


class Places(unittest.TestCase):
    def test_a_file_is_read_from_its_new_place_and_held_to_its_sum(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "here"
            p.write_bytes(b"abc")
            sha = P.digest(b"abc")
            self.assertEqual(Q.Files({sha: str(p)}).raw("/gone/there", sha), b"abc")
            p.write_bytes(b"abd")
            with self.assertRaises(N.V.Stop):
                Q.Files({sha: str(p)}).raw("/gone/there", sha)


if __name__ == "__main__":
    unittest.main()
