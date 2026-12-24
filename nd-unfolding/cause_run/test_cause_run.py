"""Tests of cause_run.py, sbatch_cause.sh and inputs.json on made-up events.

Run: python3 -B nd-unfolding/cause_run/test_cause_run.py (no LightGBM, no ROOT, no cluster, no real file). LightGBM and
ROOT are the stand-ins of the missed-event test. Every expected sum is made here with numpy's histogram or a plain loop,
never by the code under test.
"""
import contextlib
import importlib.util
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

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ND = HERE.parent
TMP = tempfile.TemporaryDirectory(prefix="cause-test-")
ROOT = Path(TMP.name).resolve()
STUBS = ROOT / "stubs"
STUBS.mkdir()
(STUBS / "ROOT.py").write_text("class gROOT:\n    SetBatch = staticmethod(lambda flag: None)\n")
_src = (ND / "missed_event/test_met_probe.py").read_text()  # its LightGBM stand-in, as text: importing it would run it
_stub = re.search(r'"lightgbm\.py"\)\.write_text\(\'\'\'(.*?)\'\'\'\)', _src, re.S).group(1)
_stub = _stub.replace("np.asarray(X, float)", "np.nan_to_num(np.asarray(X, float))")  # LightGBM takes undefined values
(STUBS / "lightgbm.py").write_text('__version__ = "stand-in"\n' + _stub)
sys.path.insert(0, str(STUBS))
sys.path.insert(1, str(HERE))
import cause_run as C  # noqa: E402
import ensemble_common  # noqa: E402
import pvl_lib  # noqa: E402
import s5c_unfold  # noqa: E402

FINE = [np.asarray(pvl_lib.FINE[a], float) for a in C.AXES]
BOX = [np.asarray(e, float) for e in C.BOXES]
MUON = [np.asarray(C.PT, float), np.asarray(C.PZ, float)]
N = 4000


def table():
    rng = np.random.default_rng(1)
    f = lambda axes, edges: {"axes": axes, "edges": [e.tolist() for e in edges],  # noqa: E731
                             "values": rng.uniform(0.7, 1.5, [len(e) - 1 for e in edges]).tolist()}
    return {"schema": "science-t1g-truth/2", "axes": ["pt", "pz", "eavail", "q3", "w"], "outside": 1.1, "a": 1.3,
            "factors": [f([0, 1], MUON), f([4, 2], [BOX[4], BOX[2]]), f([3], [BOX[3]])]}


def simulation():
    """Events with a truth, a reconstruction, misses, reconstructed events outside the truth selection, and strays."""
    rng = np.random.default_rng(2)
    lo, hi = np.array([0.02, 1.6, 0.01, 0.05, 0.9]), np.array([2.4, 19, 3.5, 2.4, 3.5])
    gen = lo + (hi - lo) * rng.beta(1.2, 2.5, (N, 5))
    reco = gen * rng.normal(1, 0.08, gen.shape)
    gen[:7, 4], gen[7:12, 0], reco[12:20, 3], reco[20:26, 0], reco[26:30, 1] = np.nan, 5.0, 150.0, 4.6, 61.0
    reco[30, 0] = 4.5  # the last upper edge: T1's last bin, but no box
    truth, sel = rng.random(N) < 0.96, rng.random(N) < 0.6
    truth[:12], sel[:31] = True, True
    truth[12:31] = True
    wt = rng.uniform(0.5, 1.5, N)
    data = reco[rng.random(N) < 0.3]
    return dict(MCgen=gen, MCreco=reco, measured=data, pass_reco=sel, pass_truth=truth, w_truth=wt,
                w_reco=wt * rng.uniform(0.9, 1.1, N), measured_weights=np.ones(len(data)),
                denom_nd=np.full([len(e) - 1 for e in FINE], 50.0), flux=np.ones(len(FINE[0]) - 1), data_pot=1.0,
                n_nucleons=1.0, nedges=5, axes=np.array(C.AXES[2:], object),
                **{f"edges_{i}": e for i, e in enumerate(FINE)})


def hist(x, w, edges):
    """numpy's histogram, which includes the last upper edge; a row with an undefined value is left out."""
    x = np.asarray(x)[:, :len(edges)]
    ok = np.all(np.isfinite(x), axis=1)
    return np.histogramdd(x[ok], bins=edges, weights=np.asarray(w, float)[ok])[0].ravel()


class World:
    """All inputs, staged by hand, in a folder of their own."""

    def __init__(self, root: Path, recoil=True):
        self.root, self.d = root, simulation()
        (root / "in").mkdir(parents=True)
        self.files, rng = {}, np.random.default_rng(4)
        for i, v in enumerate((*C.RESPONSES_A, *C.RECOIL)):
            if v in C.RECOIL and not recoil:
                continue
            d = dict(self.d)
            if v != "zero":
                d["MCreco"] = d["MCreco"].copy()
                d["MCreco"][:, 2:] *= 1 + 0.01 * (i + 1) * (-1) ** i
            if v in C.RECOIL:  # another pion mass: another true E_avail and another denominator
                d["MCgen"], d["denom_nd"] = d["MCgen"].copy(), d["denom_nd"] + 1
                d["MCgen"][::9, 2] += 0.004
            sha = self.save(f"npz_{v}", d)
            if v in C.RECOIL:
                continue
            n, m = 300, d["pass_truth"]
            self.save(f"bkg_{v}", dict(bkg_reco=d["MCreco"][-n:], bkg_w=rng.uniform(0, 1, n), bkg_nd=np.ones(1)))
            push = rng.uniform(0.5, 2, int(m.sum()))
            rows = np.flatnonzero(m).astype(np.uint32)
            meta = ensemble_common.column_meta(rows, rows, "float32", definition="139", input_npz_sha256=sha)
            self.save(f"weights_{v}", dict(w=(d["w_truth"][m] * push).astype(np.float32), meta=json.dumps(meta)))
        path = root / "in/truth.json"
        path.write_text(json.dumps(table()))
        self.files["truth_ours"] = {"role": "truth_ours", "copy": str(path), "sha256": C.sha256(path)}
        self.stage = {"schema": C.SCHEMA, "form": "all", "files": self.files,
                      "left_out": [] if recoil else [f"npz_{v}" for v in C.RECOIL]}

    def save(self, role, arrays):
        path = self.root / "in" / f"{role}.npz"
        np.savez(path, **arrays)
        self.files[role] = {"role": role, "copy": str(path), "sha256": C.sha256(path), "source": str(path)}
        return self.files[role]["sha256"]

    def run(self, *ids):
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            for i in ids:
                C.run(i, self.stage, self.root)
        return text.getvalue()

    def product(self, name):
        with np.load(self.root / "runs" / f"{name}.npz", allow_pickle=False) as z:
            return {k: z[k] for k in z.files}


class Bins(unittest.TestCase):
    def setUp(self):
        self.d = simulation()

    def test_sums_against_numpy(self):
        d, w = self.d, self.d["w_reco"]
        got = C.Counter(d["MCreco"])("x", w)
        inner = np.all([(d["MCreco"][:, k] < e[-1]) for k, e in enumerate(BOX)], axis=0)
        np.testing.assert_allclose(got["x_box"], hist(d["MCreco"][inner], w[inner], BOX), rtol=1e-13)
        np.testing.assert_allclose(got["x_muon"], hist(d["MCreco"], w, MUON), rtol=1e-13)
        self.assertAlmostEqual(got["x_box"].sum() + got["x_out"].sum(), w.sum(), delta=1e-9)

    def test_outside_is_split_by_the_muon(self):
        x = np.array([[0.5, 3, 0.05, 0.1, 1.0], [0.5, 3, np.nan, 0.1, 1.0], [4.5, 3, 0.05, 0.1, 1.0],
                      [4.51, 3, 0.05, 0.1, 1.0], [np.nan, 3, 0.05, 0.1, 1.0], [0.5, 60, 0.05, 0.1, 1.0]])
        got = C.Counter(x)("x", [1, 2, 4, 8, 16, 32])
        self.assertEqual((got["x_box"].sum(), got["x_muon"].sum(), *got["x_out"]), (1, 39, 38, 24))

    def test_edges_belong_to_the_upper_bin(self):
        x = np.array([[0.7, 4.5, 0.1, 0.2, 1.1]])
        self.assertEqual(C.boxes(x)[0], np.ravel_multi_index((1, 1, 1, 1, 1), [len(e) - 1 for e in BOX]))
        self.assertEqual(C.muon_bins(x)[0], 8 * 16 + 6)

    def test_a_missing_weight_refuses(self):
        for w in (np.full(N, np.nan), np.ones(N - 1)):
            with self.assertRaises(C.Refused):
                C.Counter(self.d["MCreco"])("x", w)

    def test_the_truth_table_event_by_event(self):
        t, x = table(), self.d["MCgen"]
        want = []
        for row in x:
            r, ok = 1.0, True
            for f in t["factors"]:
                v = f["values"]
                for a, e in zip(f["axes"], f["edges"]):
                    i = [k for k in range(len(e) - 1) if e[k] <= row[a] < e[k + 1]]
                    ok, v = ok and bool(i), v[i[0]] if i and ok else v
                r = r * v if ok else r
            want.append((r if ok else t["outside"]) ** t["a"])
        np.testing.assert_allclose(C.table_factor(t, x), want, rtol=1e-13)
        self.assertGreater(sum(np.isclose(want, 1.1 ** 1.3)), 10)

    def test_a_wrong_table_refuses(self):
        for change in (lambda f: f["values"].pop(), lambda f: f["axes"].reverse() or f["axes"].append(1),
                       lambda f: f["edges"][0].reverse(), lambda f: f["axes"].__setitem__(0, 5),
                       lambda f: f["values"][0].__setitem__(0, -1.0)):
            t = table()
            change(t["factors"][0])
            with self.assertRaises((C.Refused, ValueError)):
                C.table_factor(t, np.array([[0.01, 1.6, 0.05, 0.1, 1.0]]))
        for k, v in (("schema", "science-t1g-truth/1"), ("axes", ["pz", "pt", "eavail", "q3", "w"]), ("factors", [])):
            with self.assertRaises(C.Refused):
                C.table_factor({**table(), k: v}, self.d["MCgen"])


class Inputs(unittest.TestCase):
    def test_the_list_is_the_records_and_pinned(self):
        self.assertEqual(subprocess.run([sys.executable, "-B", str(HERE / "mk_inputs.py"), "--check"]).returncode, 0)
        files = C.read_inputs()
        self.assertEqual(len(files), 35)
        self.assertEqual({f["role"] for f in files if f.get("optional")}, {f"npz_{v}" for v in C.RECOIL})
        self.assertEqual({f["role"] for f in files}, {f"{k}_{v}" for v in C.RESPONSES_A for k in ("npz", "bkg", "weights")}
                         | {f"npz_{v}" for v in C.RECOIL})

    def staging(self, d, optional, texts):
        (d / "src").mkdir()
        entry = {"role": "npz_recoil_m4", "name": "x.npz", "places": [], "sha256": C.hashlib.sha256(b"right").hexdigest()}
        for i, t in enumerate(texts):
            entry["places"].append(str(d / f"src/{i}"))
            if t is not None:
                (d / f"src/{i}").write_bytes(t)
        (d / "t.json").write_text("{}")
        (d / "run").mkdir()
        with mock.patch.object(C, "read_inputs", lambda: [{**entry, "optional": optional}]), \
                contextlib.redirect_stdout(io.StringIO()):
            return C.stage("all", d / "run", d / "stage", d / "t.json", C.sha256(d / "t.json"))

    def test_the_second_place_is_used_and_an_optional_file_may_be_missing(self):
        cases = {"first": ([b"right", b"right"], 0), "gone": ([None, b"right"], 1), "changed": ([b"wrong", b"right"], 1)}
        for name, (texts, i) in cases.items():
            d = ROOT / f"st-{name}"
            d.mkdir()
            got = self.staging(d, True, texts)
            self.assertTrue(got["files"]["npz_recoil_m4"]["source"].endswith(f"src/{i}"))
            self.assertEqual((d / "stage/x.npz").read_bytes(), b"right")
        d = ROOT / "st-none"
        d.mkdir()
        got = self.staging(d, True, [None, b"wrong"])
        self.assertEqual((got["left_out"], list(got["files"])), (["npz_recoil_m4"], ["truth_ours"]))
        self.assertFalse((d / "stage/x.npz").exists())
        d = ROOT / "st-need"
        d.mkdir()
        with self.assertRaises(C.Refused):
            self.staging(d, False, [None, b"wrong"])


class Match(unittest.TestCase):
    def setUp(self):
        self.a = {**simulation(), "edges": FINE}

    def changed(self, key, i=(5,)):
        b = {**self.a, key: np.array(self.a[key])}
        b[key][i] = b[key][i] + 1 if b[key].dtype != bool else ~b[key][i]
        return b

    def test_every_variable_is_compared(self):
        self.assertEqual(len(C.match(self.a, self.a, False)), len(C.SAME) + 1)
        for k in C.SAME:
            i = (0,) * np.ndim(self.a[k])
            with self.assertRaises(C.Refused, msg=k):
                C.match(self.a, self.changed(k, (20, 0) if k == "MCgen" else i), False)

    def test_the_recoil_pair_may_differ_in_true_eavail_and_the_denominator_only(self):
        names = C.match(self.a, self.a, True)
        self.assertEqual(names[:4], ["true pt", "true pz", "true q3", "true W"])
        C.match(self.a, self.changed("MCgen", (20, 2)), True)
        C.match(self.a, self.changed("denom_nd", (0,) * 5), True)
        for axis in (0, 1, 3, 4):
            with self.assertRaises(C.Refused):
                C.match(self.a, self.changed("MCgen", (20, axis)), True)
        with self.assertRaises(C.Refused):
            C.match(self.a, self.changed("w_reco"), True)


class Tasks(unittest.TestCase):
    ALL = {f"npz_{v}" for v in (*C.RESPONSES_A, *C.RECOIL)}

    def test_the_order_and_the_number(self):
        t = [x["id"] for x in C.tasks(self.ALL, "all")]
        self.assertEqual(len(t), len(set(t)))
        self.assertEqual((len(t), t[0], t[12:14], t[24]), (35, "T", ["B2", "C0"], "B3"))
        self.assertTrue(all(x.startswith("A_") for x in t[1:12]) and all(x.startswith("B4_") for x in t[14:24]))
        self.assertTrue(all(x.startswith("B5_") for x in t[25:]))
        self.assertEqual(sum(C.estimate(x) / C.FIVE_S for x in C.tasks(self.ALL, "all") if x["kind"] == "unfold"), 24)
        less = [x["id"] for x in C.tasks(self.ALL - {f"npz_{v}" for v in C.RECOIL}, "all")]
        self.assertEqual(set(t) - set(less), {f"{b}_{v}" for b in ("B4", "B5") for v in C.RECOIL})
        first, second = ([x["id"] for x in C.tasks(self.ALL, f)] for f in ("first", "second"))
        self.assertEqual(first, [x for x in t if x == "C0" or x.startswith(("A_", "B4_"))])
        self.assertEqual(second, [x for x in t if x in ("T", "B2", "C0", "B3") or x.startswith("B5_")])
        self.assertEqual([C.limit_s(f) for f in ("all", "first", "second")], [4320, 3600, 2880])  # 1.2, 1.0, 0.8 node-h

    def test_each_form_stages_what_it_reads(self):
        a = {f"{k}_{v}" for v in C.RESPONSES_A for k in ("npz", "bkg", "weights")}
        b = {f"npz_{v}" for v in C.RECOIL}
        self.assertEqual((C.roles("all"), C.roles("first")), (a | b, a | b))
        self.assertEqual(C.roles("second"), b | {f"npz_{v}" for v in C.RESPONSES_A if not v.startswith("xtalk")})
        self.assertEqual({f["role"] for f in C.read_inputs()}, a | b)
        for form, sha, there in (("first", "0" * 64, True), ("all", "none", False), ("second", "none", True), ("first", "none", True)):
            t = ROOT / "maybe.json"
            t.write_text("{}") if there else t.unlink(missing_ok=True)
            with self.assertRaises(C.Refused):
                C.stage(form, ROOT, ROOT / "never", t, sha)
        self.assertFalse((ROOT / "never").exists())

    def test_the_gate(self):
        log, todo = ROOT / "gate", C.tasks(self.ALL, "all")
        log.mkdir()
        by = {t["id"]: t for t in todo}
        last = 4320 - C.RESERVE_S
        self.assertEqual(C.gate(by["B3"], log, 0, last - 900, todo, 4320), 0)
        self.assertEqual(C.gate(by["B5_em_m1"], log, 0, last - 899, todo, 4320), 5)
        self.assertTrue((log / "B5_em_m1.left").exists() and not (log / "B5_em_m1.start").exists())
        self.assertEqual(C.gate(by["B2"], log, 0, last - 1799, todo, 4320), 5)
        self.assertEqual(C.gate(by["A_zero"], log, 0, last - 180, todo, 4320), 0)
        (log / "C0.start").write_text("0")
        (log / "C0.end").write_text("1000")  # slower than the estimate: the next ones are held to it
        self.assertEqual(C.gate(by["B5_em_p1"], log, 0, last - 999, todo, 4320), 5)
        self.assertEqual(C.gate(by["C0"], log, 0, 0, todo, 4320), 4)
        (log / "STOP").write_text("x")
        self.assertEqual(C.gate(by["B4_em_m1"], log, 0, 0, todo, 4320), 3)


class Runs(unittest.TestCase):
    """The whole program on made-up events."""

    @classmethod
    def setUpClass(cls):
        cls.w = World(ROOT / "world")
        cls.ids = [t["id"] for t in C.tasks(set(cls.w.files), "all")]
        try:
            cls.w.run("B4_em_m1")
            cls.early = "ran"
        except FileNotFoundError:
            cls.early = "refused"
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            for name in C.pretasks(cls.w.stage):
                C.precheck(name, cls.w.stage, cls.w.root)
        cls.text = text.getvalue() + cls.w.run(*cls.ids)
        cls.d, cls.r = cls.w.d, C.table_factor(table(), cls.w.d["MCgen"])
        cls.both = cls.d["pass_reco"] & cls.d["pass_truth"]

    def boxed(self, x, w):
        ok = np.all([x[:, k] < e[-1] for k, e in enumerate(BOX)], axis=0)
        return hist(x[ok], np.asarray(w)[ok], BOX)

    def test_the_checks_pass_and_every_part_is_complete(self):
        res = C.check(self.w.stage, self.w.root)
        self.assertEqual((res["failed"], res["pass"]), ([], True))
        self.assertEqual(set(res["complete"]), {"T", "A", "B1", "B2", "C0", "B4", "B4 recoil", "B3", "B5", "B5 recoil"})
        self.assertTrue(all(res["complete"].values()))

    def test_the_fake_data(self):
        w, d = self.w, self.d
        for name, resp, r in (("C0", "zero", 1), ("B1", "zero", self.r), ("B4_proton_p1", "proton_p1", 1),
                              ("B5_recoil_m4", "recoil_m4", self.r)):
            with np.load(w.files[f"npz_{resp}"]["copy"], allow_pickle=True) as z:
                x = z["MCreco"]
            weight = (d["w_reco"] * r)[self.both]
            p = w.product(name)
            np.testing.assert_allclose(p["reco_fake_box"], self.boxed(x[self.both], weight), rtol=1e-12)
            np.testing.assert_allclose(p["reco_fake_muon"], hist(x[self.both], weight, MUON), rtol=1e-12)
            self.assertAlmostEqual(p["reco_fake_box"].sum() + p["reco_fake_out"].sum(), weight.sum(), delta=1e-9)
            np.testing.assert_allclose(p["reco_used_box"], p["reco_fake_box"], rtol=1e-12)
            self.assertEqual(p["reco_used_out"].sum(), 0)
            self.assertGreater(p["reco_fake_out"].sum(), 0)
            np.testing.assert_allclose(p["reco_true_box"], self.boxed(d["MCreco"][self.both], weight), rtol=1e-12)

    def test_the_last_push_is_the_unfolds_own(self):
        """An unfold without the tracer, with weights kept, gives the same fold."""
        import omnifold_nn_core as onc
        import s5e_candidate
        import s5e_trace
        s5e_candidate.install("R")
        n = C.load_file(self.w.stage, "zero")
        exp, _ = C.fake_data(n, np.asarray(n["MCreco"]), self.r)
        kept, loop = [], onc.omnifold_loop

        def keep(*a, **k):
            out = loop(*a, **k)
            kept.append(out)
            return out
        with mock.patch.object(onc, "omnifold_loop", keep), mock.patch.object(s5c_unfold, "omnifold_loop", keep, create=True):
            s5c_unfold.unfold(s5e_trace.unf_inputs(exp, exp["obs"].astype(np.float32), exp["obs_counts"]),
                              "deterministic", 42, 32, 5)
        m = self.d["pass_truth"]
        push = [np.asarray(x) for x in (kept[0] if isinstance(kept[0], tuple) else (kept[0],))
                if np.shape(x) == (int(m.sum()),)]
        want = [self.boxed(self.d["MCreco"][self.both], self.d["w_reco"][self.both] * x[self.d["pass_reco"][m]]) for x in push]
        got = self.w.product("B1")["reco_push_box"][-1]
        self.assertTrue(any(np.allclose(got, x, rtol=1e-12) for x in want))

    def test_the_checks_before_the_first_unfold(self):
        self.assertEqual(self.early, "refused")
        names = C.pretasks(self.w.stage)
        self.assertEqual(set(names), {f"match_{v}" for v in (*C.RESPONSES_A[1:], *C.RECOIL)} | {"fit_B0", "fit_MO"})
        self.assertEqual(C.pretasks({**self.w.stage, "form": "first"})[-1:], ["fit_B0"])
        rec = json.loads((self.w.root / "pre/match_recoil_m4.json").read_text())
        self.assertEqual((rec["rows"], rec["reco_muon_also_equal"], len(rec["variables"])), (N, True, 12))
        self.assertEqual(json.loads(str(self.w.product("B5_recoil_m4")["meta"]))["compared"], rec["variables"])
        d = dict(np.load(self.w.files["npz_em_m1"]["copy"], allow_pickle=True))
        d["MCgen"][20, 4] += 1e-6
        root = ROOT / "other"
        (root / "in").mkdir(parents=True)
        np.savez(root / "in/x.npz", **d)
        stage = {**self.w.stage, "files": {**self.w.files, "npz_em_m1": {"copy": str(root / "in/x.npz"), "sha256": "2" * 64}}}
        with self.assertRaises(C.Refused):
            C.precheck("match_em_m1", stage, root)
        with self.assertRaises(C.Refused):  # a file that isn't the one matched before
            C.matched(stage, self.w.root, "em_m1")

    def test_missed_events_get_their_true_weights_in_b3(self):
        a, b = self.w.product("B1"), self.w.product("B3")
        self.assertEqual(json.loads(str(b["meta"]))["trace"]["arm"], "MO")
        self.assertFalse(np.allclose(a["true_push_box"], b["true_push_box"], rtol=1e-3))
        self.assertEqual(a["reco_push_box"].shape, (5, 1176))
        self.assertEqual(self.w.product("B2")["reco_push_muon"].shape, (10, 224))

    def test_step_a(self):
        for v in ("zero", "xtalk_p1"):
            p = self.w.product(f"A_{v}")
            with np.load(self.w.files[f"npz_{v}"]["copy"], allow_pickle=True) as z:
                x = z["MCreco"]
            with np.load(self.w.files[f"weights_{v}"]["copy"]) as z:
                push = np.zeros(N)
                push[self.d["pass_truth"]] = z["w"].astype(float)
            f = (self.d["w_reco"] * push / self.d["w_truth"])[self.both]
            np.testing.assert_allclose(p["reco_push_box"], self.boxed(x[self.both], f), rtol=1e-12)
            np.testing.assert_allclose(p["reco_push2_muon"], hist(x[self.both], f ** 2, MUON), rtol=1e-12)
            np.testing.assert_allclose(p["data_box"], self.boxed(self.d["measured"], np.ones(len(self.d["measured"]))))
            with np.load(self.w.files[f"bkg_{v}"]["copy"]) as z:
                np.testing.assert_allclose(p["bkg_box"], self.boxed(z["bkg_reco"], z["bkg_w"]), rtol=1e-12)
                np.testing.assert_allclose(p["bkg2_box"], self.boxed(z["bkg_reco"], z["bkg_w"] ** 2), rtol=1e-12)
            only = self.d["pass_reco"] & ~self.d["pass_truth"]
            np.testing.assert_allclose(p["nontrue_prior_box"], self.boxed(x[only], self.d["w_reco"][only]), rtol=1e-12)

    def test_weights_of_another_file_or_of_other_rows_refuse(self):
        d = C.load_file(self.w.stage, "zero")
        path, sha = Path(self.w.files["weights_zero"]["copy"]), self.w.files["npz_zero"]["sha256"]
        C.final_push(path, sha, d)
        with self.assertRaises(C.Refused):
            C.final_push(path, self.w.files["npz_em_m1"]["sha256"], d)
        m = d["pass_truth"].copy()
        i, j = np.flatnonzero(m)[0], np.flatnonzero(~m)[0]
        m[i], m[j] = False, True
        with self.assertRaises(C.Refused):
            C.final_push(path, sha, {**d, "pass_truth": m})

    def test_nothing_printed_is_a_sum(self):
        allowed = {"task", "check", "pass", "rows", "variables", "seconds", "reco_muon_also_equal"}
        for line in self.text.splitlines():
            rec = json.loads(line)
            self.assertLessEqual(set(rec), allowed)
            self.assertIn(rec.get("rows", N), (N, int(np.sum(self.d["pass_reco"] & ~self.d["pass_truth"]))))
        self.assertRaises(RuntimeError, C.say, sum=1.0)

    def test_the_checks_see_a_changed_product(self):
        """Each change of one product is found, and only complete parts are called complete."""
        def change(name, key, factor=1.0001):
            path = self.w.root / "runs" / f"{name}.npz"
            keep = path.read_bytes()
            p = self.w.product(name)
            p[key] = p[key] * factor
            np.savez(path, **p)
            try:
                return C.check(self.w.stage, self.w.root)
            finally:
                path.write_bytes(keep)
        for name, key in (("C0", "reco_fake_box"), ("B1", "reco_push_box"), ("B1", "reco_fake_box"), ("B1", "reco_fake_muon"), ("B3", "reco_true_box"),
                          ("B4_em_m1", "reco_prior_box"), ("B5_em_m1", "reco_true_box"), ("A_em_m1", "data_box"),
                          ("B4_em_p1", "reco_true_box"), ("T", "reco_true_box")):
            self.assertFalse(change(name, key)["pass"], (name, key))
        path = self.w.root / "runs/B5_em_m1.npz"
        path.rename(path.with_suffix(".x"))
        res = C.check(self.w.stage, self.w.root)
        path.with_suffix(".x").rename(path)
        self.assertEqual((res["pass"], res["complete"]["B5"], res["complete"]["B4"], res["complete"]["B5 recoil"]),
                         (True, False, True, True))

    def test_a_product_is_never_replaced(self):
        with self.assertRaises(C.Refused), contextlib.redirect_stdout(io.StringIO()):
            C.run("T", self.w.stage, self.w.root)


class Job(unittest.TestCase):
    """sbatch_cause.sh on made-up files: its refusals and one whole run without the recoil pair."""

    @classmethod
    def setUpClass(cls):
        cls.w = World(ROOT / "job", recoil=False)
        cls.repo = ROOT / "deploy"
        for folder in ("nd-unfolding", "2d-unfolding"):
            shutil.copytree(ND.parent / folder, cls.repo / folder, ignore=lambda d, names: [
                n for n in names if not n.endswith(".py") and not (Path(d) / n).is_dir() or n == "__pycache__"])
        (cls.repo / "setup_salloc_env.sh").write_text(f"export PYTHONPATH={STUBS}\n")
        files = [{"role": f["role"], "name": Path(f["copy"]).name, "places": [f["copy"]], "sha256": f["sha256"]}
                 for r, f in cls.w.files.items() if r != "truth_ours"]
        files += [{"role": f"npz_{v}", "name": f"npz_{v}.npz", "places": ["/nowhere/x"], "sha256": "0" * 64,
                   "optional": True} for v in C.RECOIL]
        d = cls.repo / "nd-unfolding/cause_run"
        (d / "inputs.json").write_text(json.dumps({"files": files}))
        p = d / "cause_run.py"
        p.write_text(p.read_text().replace(C.INPUTS_SHA256, C.sha256(d / "inputs.json")))
        git = ["git", "-C", str(cls.repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-c", "core.hooksPath=/dev/null"]
        subprocess.run([*git[:3], "init", "-q"], check=True)
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "made up"], check=True)
        cls.pin = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        cls.bin = ROOT / "bin"
        cls.bin.mkdir()
        (cls.bin / "squeue").write_text("#!/bin/bash\n[ -n \"$SQ_FAIL\" ] && exit 1\nsq=$SQ\n"
                                        "[[ $* == *%i* ]] || sq=$(cut -d'|' -f2- <<< \"$sq\")\nprintf '%s\\n' \"$sq\"\n")
        (cls.bin / "fake_time").write_text("#!/bin/bash\n: > \"$3\"; shift 3\n"
                                         "[ -n \"$FAIL\" ] && [[ \" $* \" == *\" $FAIL \"* ]] && exit 9\nexec \"$@\"\n")
        (cls.bin / "python3").write_text(f'#!/bin/bash\nexec {sys.executable} "$@"\n')
        for f in cls.bin.iterdir():
            f.chmod(0o755)

    def job(self, name, pin=None, sha=None, prepare=None, form="all", **env):
        out = ROOT / f"out-{name}"
        shm = ROOT / f"shm-{name}"
        for x in (out, shm):
            x.mkdir()
        shutil.copy(self.w.files["truth_ours"]["copy"], out / "truth.json")
        if form == "first":
            sha = sha or "none"
            (out / "truth.json").unlink()
        (out / "fence.txt").write_text("cause_run\nmet_\n")  # the package's own list names this job
        if prepare:
            prepare(out)
        e = {k: v for k, v in os.environ.items() if not k.startswith("SLURM")}
        e.update(PATH=f"{self.bin}:{e['PATH']}", CAUSE_SMOKE=str(shm), CAUSE_TIME_BIN=str(self.bin / "fake_time"))
        e.update({"SQ": "smoke|cause_run|RUNNING\n7|abc|RUNNING", **env})  # the job always finds itself in the queue
        got = subprocess.run(["bash", str(HERE / "sbatch_cause.sh"), str(self.repo), pin or self.pin, str(out), form,
                              sha or self.w.files["truth_ours"]["sha256"]], env=e, capture_output=True, text=True)
        self.assertEqual(list(shm.iterdir()), [], "the copies must go away")
        return got, out

    def test_refusals_write_nothing(self):
        cases = {"pin": dict(pin="0" * 40), "name": dict(CAUSE_NAME="other"), "limit": dict(CAUSE_TIMELIMIT="2:00:00"), "form": dict(form="other"),
                 "queue": dict(SQ_FAIL="1"), "fenced": dict(SQ="7|abc|RUNNING\n8|met_main|PENDING"),
                 "twice": dict(SQ="smoke|cause_run|RUNNING\n9|cause_run|PENDING"),
                 "nofence": dict(prepare=lambda o: (o / "fence.txt").write_text("\n")),
                 "used": dict(prepare=lambda o: (o / "stage.json").write_text("x")),
                 "notruth": dict(prepare=lambda o: (o / "truth.json").unlink()), "nosha": dict(sha="none")}
        for name, kw in cases.items():
            got, out = self.job(name, **kw)
            self.assertEqual(got.returncode, 2, (name, got.stderr))
            self.assertFalse((out / "log").exists() or (out / "runs").exists(), name)

    def test_another_truth_stops_after_staging(self):
        got, out = self.job("truth", sha="1" * 64)
        self.assertEqual((got.returncode, (out / "log/STOP").read_text()), (1, "staging\n"))
        self.assertEqual(list((out / "runs").iterdir()), [])

    def test_a_whole_run_without_the_recoil_pair(self):
        got, out = self.job("whole")
        failed = [(p.stem, p.read_text(), p.with_suffix(".log").read_text()[-1500:]) for p in (out / "log").glob("*.failed")]
        self.assertEqual(got.returncode, 0, f"{got.stdout} {got.stderr} {failed}")
        self.assertTrue((out / "log/DONE").exists())
        self.assertIn("tasks=31 ended=31 left=0 failed=0 controls_rc=0", got.stdout)
        res = json.loads((out / "log/check.json").read_text())
        self.assertEqual({k for k, v in res["complete"].items() if not v}, {"B4 recoil", "B5 recoil"})
        self.assertEqual(len((out / "log/SHA256SUMS").read_text().splitlines()), 32)
        self.assertEqual((out / "log/queue.txt").read_text().split()[:3], ["T", "A_zero", "A_proton_m1"])

    def test_without_a_truth_table(self):
        got, out = self.job("bare", form="first")
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
        self.assertIn("tasks=20 ended=20 left=0 failed=0 controls_rc=0", got.stdout)
        res = json.loads((out / "log/check.json").read_text())
        self.assertEqual({k for k, v in res["complete"].items() if v}, {"A", "C0", "B4"})

    def test_the_second_form(self):
        got, out = self.job("second", form="second")
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
        self.assertIn("tasks=12 ended=12 left=0 failed=0 controls_rc=0", got.stdout)
        res = json.loads((out / "log/check.json").read_text())
        self.assertEqual({k for k, v in res["complete"].items() if v}, {"T", "C0", "B1", "B2", "B3", "B5"})
        self.assertEqual(len(json.loads((out / "stage.json").read_text())["files"]), 10)

    def test_a_failing_check_stops_before_the_first_unfold(self):
        for name in ("match_em_m1", "fit_B0"):
            got, out = self.job(f"pre-{name}", form="second", FAIL=name)
            self.assertEqual((got.returncode, (out / "log/STOP").read_text()), (1, "prechecks\n"))
            self.assertEqual(list((out / "runs").iterdir()), [])
            self.assertFalse((out / "log/queue.txt").exists())

    def test_three_failures_stop_the_rest(self):
        got, out = self.job("three", FAIL="run")
        self.assertEqual((got.returncode, (out / "log/STOP").read_text()), (1, "three tasks failed\n"))
        n = {x: int(k) for x, k in re.findall(r"(ended|left|failed)=(\d+)", got.stdout)}
        self.assertEqual(n["ended"], 0)
        self.assertIn(n["failed"], (3, 4))  # two lanes: one more can be running
        self.assertEqual(n["failed"] + n["left"], 31)

    def test_one_failing_task_leaves_the_other_parts_complete(self):
        got, out = self.job("failing", FAIL="B4_em_m1")
        self.assertEqual(got.returncode, 1)
        self.assertFalse((out / "log/DONE").exists())
        self.assertIn("tasks=31 ended=30 left=0 failed=1 controls_rc=0", got.stdout)
        res = json.loads((out / "log/check.json").read_text())
        self.assertEqual({k for k, v in res["complete"].items() if not v}, {"B4", "B4 recoil", "B5 recoil"})


if __name__ == "__main__":
    unittest.main()
