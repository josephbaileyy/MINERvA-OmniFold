"""LL5D-139 (nd-unfolding/ensemble/ll5d139): the binding of the 139 constants, and LL5D's own steps under it over made-up
files, from a fresh process's state. Nothing here is a real input, and OmniFold is not run.

    python3 -B nd-unfolding/tests/test_ll5d139.py

The declared seeds are written once in this file, in ``Declared``, against the declaration's own table.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
for _p in (ND / "ensemble" / "ll5d139", ND, Path(__file__).resolve().parent):
    sys.path.insert(1, str(_p))
import bind139 as bd  # noqa: E402
import class139  # noqa: E402
import fd_1b_mc as mc  # noqa: E402
import fd_1b_score as fs  # noqa: E402
import fd_1b_toys as toys  # noqa: E402
import ll5d  # noqa: E402
import ll5d_b  # noqa: E402
import ll5d_ctl  # noqa: E402
import read139  # noqa: E402
import run139  # noqa: E402
import s1_assemble as sa  # noqa: E402
import test_ll5d as tl  # noqa: E402
import test_ll5d_b as tb  # noqa: E402
from test_ll5d import digest  # noqa: E402

DECL = REPO / "docs/orchestration/state/v2-20261130/ll5d-139-20261222/DECLARATION.md"
LAUNCH = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223"
REAL = {"load_s1": fs.load_s1, "reported_matrix": fs.reported_matrix}       # before any fixture patches them
MODULES = {"ll5d": ll5d, "ll5d_b": ll5d_b, "ll5d_ctl": ll5d_ctl, "mc": mc, "fs": fs, "toys": toys, "sa": sa}
OLD = {(m, n): getattr(MODULES[m], n) for m, n in bd.KEYS_135}                # the 135 values, from the modules themselves


def fake_pins(**given) -> dict:
    """A pins record: every pin a made-up digest, but for the ones given (None is a null pin)."""
    pins = {k: {"sha256": hashlib.sha256(k.encode()).hexdigest(), "path": f"/x/{k}", "source": "a test"}
            for k in bd.PIN_NAMES}
    for k, v in given.items():
        pins[k] = {"sha256": v, "path": None if v is None else f"/x/{k}", "source": "a test"}
    return {"pins": pins, "sha256": "0" * 64, "path": "test-pins"}


def ll5d_b_at_139():
    return mock.Mock(EVALUATIONS=bd.EVALUATIONS, TRUTHS=ll5d_b.TRUTHS, product_name=ll5d_b.product_name)


def state() -> dict:
    return {(m, n): getattr(MODULES[m], n) for m, n in [*bd.KEYS_135, ("ll5d", "code_digests"), ("ll5d_b", "PILOT"),
            ("ll5d_b", "clipcheck"), ("ll5d_b", "null_step"), ("ll5d_b", "readout"), ("ll5d_b", "removal_control"),
            ("fs", "reported_matrix"), ("toys", "committed_ratio_sha256"), ("ll5d_ctl", "REFERENCES")]}


# ------------------------------------------------------------------------------------------- the declared values


class Declared(unittest.TestCase):
    def test_the_seeds_are_the_declarations_table(self):
        raw = DECL.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), bd.DECLARATION_SHA256)
        rows = {}
        for line in raw.decode().split("## 2. Seeds")[1].split("## 3.")[0].splitlines():
            c = [x.strip() for x in line.strip("|").split("|")]
            if len(c) == 3 and re.search(r"\d,\d{3},\d{3}", c[1]):
                rows[c[0]] = tuple([int(x.replace(",", "")) for x in re.findall(r"\d,\d{3},\d{3}", v)] for v in c[1:])
        pick = lambda word: next(v for k, v in rows.items() if word in k)  # noqa: E731
        first = pick("pseudo-experiments")
        for t, ends in zip(ll5d.TRUTHS, first):
            self.assertEqual(ends, [bd.TOY_SEEDS[t][0], bd.TOY_SEEDS[t][-1]])
            self.assertEqual(len(bd.TOY_SEEDS[t]), 300)
        for word, got in (("gate sample", {t: bd.TOY_SEEDS[t][0] for t in ll5d.TRUTHS}), ("statistical block", bd.STAT_SEED),
                          ("grade A", {t: bd.NULL_SEED[f"{t}/all"] for t in ll5d.TRUTHS}),
                          ("grade B", {t: bd.NULL_SEED_B[f"{t}/all"] for t in ll5d.TRUTHS}), ("calibration", bd.CAL_SEED)):
            self.assertEqual([v[0] for v in pick(word)], [got[t] for t in ll5d.TRUTHS], word)
        self.assertEqual(len(rows), 6)

    def test_no_seed_is_used_twice_and_none_is_a_135_seed(self):
        with bd.bound("walls", fake_pins()):
            gate = {t: set(ll5d.gate_seeds(t, ll5d.GATE_N_MAX)) for t in ll5d.TRUTHS}
        single = [s for d in (bd.STAT_SEED, bd.NULL_SEED, bd.NULL_SEED_B, bd.CAL_SEED) for s in d.values()]
        self.assertEqual(len(set(single)), 8)
        self.assertFalse(gate["g18"] & gate["ar23"])
        self.assertFalse(set(single) & (gate["g18"] | gate["ar23"]))
        old = {s for t in ll5d.TRUTHS for s in ll5d.gate_seeds(t, ll5d.GATE_N_MAX)}
        old |= {s for d in (ll5d.STAT_SEED, ll5d.NULL_SEED, ll5d.CAL_SEED) for s in d.values()}
        self.assertFalse(old & (set(single) | gate["g18"] | gate["ar23"]))

    def test_the_items_and_the_pilot(self):
        with bd.bound("walls", fake_pins()):
            for t in ll5d.TRUTHS:
                it = ll5d_b.items(t)
                n = {r: sum(x[0] == r for x in it) for r in ll5d_b.ROLES}
                self.assertEqual(n, {"central": 1, "seed": 1, "block": 175, "stat": 50, "toy": 300, "clipmean": 1, "control": 0})
            self.assertEqual(2 * len(it) + len(ll5d_b.CONTROLS), 1060)
            self.assertEqual(len(ll5d_b.PILOT), 10)
            self.assertEqual(len(set(ll5d_b.PILOT)), 10)
            self.assertFalse([p for p in ll5d_b.PILOT if "minus2" in p[2]])
            for t, role, item in ll5d_b.PILOT:
                self.assertTrue(item in ll5d_b.CONTROLS if t == "data" else (role, item) in ll5d_b.items(t))


# ------------------------------------------------------------------------------------------------- the binding


class Binding(unittest.TestCase):
    def test_it_sets_every_constant_and_restores_it(self):
        before = state()
        for step in bd.NEEDS:
            ctl = {c: f"/x/{c}" for c in ll5d_ctl.REFERENCES} if step == "controls" else None
            with bd.bound(step, fake_pins(), controls=ctl) as rec:
                for (m, n), old in OLD.items():
                    self.assertNotEqual(getattr(MODULES[m], n), old, (step, m, n))
                    self.assertFalse(bd.is_135((m, n), getattr(MODULES[m], n)))
                self.assertEqual(rec["pins"], {k: hashlib.sha256(k.encode()).hexdigest() for k in bd.NEEDS[step]})
            self.assertEqual(state(), before)

    def test_it_restores_after_an_error(self):
        before = state()
        with self.assertRaises(ZeroDivisionError), bd.bound("unfold", fake_pins()):
            1 / 0
        self.assertEqual(state(), before)

    def test_it_refuses_to_nest_and_to_start_from_other_values(self):
        with bd.bound("unfold", fake_pins()), self.assertRaisesRegex(bd.Refusal, "135 values before"):
            with bd.bound("unfold", fake_pins()):
                pass
        with mock.patch.object(sa, "BKG_SHA256", "x"), self.assertRaisesRegex(bd.Refusal, "sa.BKG_SHA256"):
            with bd.bound("walls", fake_pins()):
                pass

    def test_every_seed_of_the_135_test_is_known_by_its_sha256(self):
        self.assertEqual(len(bd.V135_SEEDS), 4)
        for (m, n), old in OLD.items():
            self.assertTrue(bd.is_135((m, n), old), (m, n))
        for (m, n) in bd.V135_SEEDS:
            for t, s in OLD[m, n].items():                                      # one seed moved by one
                moved = dict(OLD[m, n], **{t: range(s.start, s.stop + 1) if isinstance(s, range) else s + 1})
                with mock.patch.object(MODULES[m], n, moved), self.assertRaisesRegex(bd.Refusal, f"135 values before.*{m}.{n}"):
                    with bd.bound("walls", fake_pins()):
                        self.fail("ran")

    def test_a_seed_table_left_at_135_refuses_and_is_undone(self):
        before = state()
        for name in ("TOY_SEEDS", "STAT_SEED", "NULL_SEED", "CAL_SEED"):
            with mock.patch.object(bd, name, OLD["ll5d", name]), self.assertRaisesRegex(bd.Refusal, f"135 values are left.*{name}"):
                with bd.bound("walls", fake_pins()):
                    self.fail("ran")
            self.assertEqual(state(), before)

    def test_a_135_value_left_by_a_pin_refuses_and_is_undone(self):
        before = state()
        for pin, key in (("input_npz", "INPUT_NPZ_SHA256"), ("bkg_dump", "BKG_SHA256")):
            with self.assertRaisesRegex(bd.Refusal, f"135 values are left.*{key}"):
                with bd.bound("unfold", fake_pins(**{pin: bd.V135[("sa", key)]})):
                    self.fail("ran")
            self.assertEqual(state(), before)

    def test_a_null_pin_refuses_the_steps_that_need_it_and_only_them(self):
        for pin in bd.PIN_NAMES:
            for step, needs in bd.NEEDS.items():
                ctl = {c: f"/x/{c}" for c in ll5d_ctl.REFERENCES} if step == "controls" else None
                if pin in needs:
                    with self.assertRaisesRegex(bd.Refusal, f"UNBOUND.*{pin}"), bd.bound(step, fake_pins(**{pin: None}), controls=ctl):
                        self.fail("ran")
                else:
                    with bd.bound(step, fake_pins(**{pin: None}), controls=ctl):
                        pass

    def test_what_a_step_did_not_bind_cannot_be_read(self):
        with bd.bound("unfold-control", fake_pins()):
            with self.assertRaisesRegex(bd.Refusal, "did not bind genie_v3_g18"):
                toys.committed_ratio_sha256("genie_v3_g18")
            with self.assertRaisesRegex(bd.Refusal, "yardstick"):
                fs.reported_matrix({})
            self.assertEqual(fs.S1_NPZ_SHA256, bd.UNBOUND)
        with bd.bound("unfold", fake_pins()):
            self.assertEqual(toys.committed_ratio_sha256("genie_v3_ar23"), hashlib.sha256(b"ratio_ar23").hexdigest())
            with self.assertRaisesRegex(bd.Refusal, "not one of this test's two"):
                toys.committed_ratio_sha256("nominal")

    def test_the_two_reading_steps_refuse(self):
        with bd.bound("null", fake_pins()):
            for f in (ll5d_b.null_step, ll5d_b.readout, ll5d_b.removal_control):
                with self.assertRaisesRegex(bd.Refusal, "one"):
                    f(None)
            with self.assertRaises(ll5d_b.Refusal):
                ll5d_b.parse_toy(f"minus2_{bd.TOY_SEEDS['g18'][0]}", "g18")
            with self.assertRaises(ll5d_b.Refusal):
                ll5d_b.parse_toy(f"all_{OLD['ll5d', 'TOY_SEEDS']['g18'][0]}", "g18")

    def test_the_binder_is_in_the_code_digests(self):
        with bd.bound("walls", fake_pins()):
            for d, k in ((ll5d.code_digests(), "bind139.py"), (ll5d_b.code_digests(), "ll5d:bind139.py")):
                self.assertEqual(d[k], digest(Path(bd.__file__)))
        self.assertNotIn("bind139.py", ll5d.code_digests())


class Runner(unittest.TestCase):
    """run139's own command line, with a stand-in for the step and for the producer."""

    def go(self, d: Path, after: bool, *opts) -> int:
        pins = d / "pins.json"
        pins.write_bytes(bd.PINS.read_bytes())
        wrote = lambda step, args, p: (d / "out.json").write_text('{"verdict": "PASS"}') and 0  # noqa: E731
        e = run139.e139
        with mock.patch.object(e, "class_proof", lambda p: {}), mock.patch.object(e, "load", lambda p: ({}, {"pass": True})), \
                mock.patch.object(e, "loaded", lambda m: {"pass": after}), mock.patch.object(run139, "dispatch", wrote), contextlib.redirect_stdout(io.StringIO()):
            return run139.main(["--producer-repo", "/x", "--pins", str(pins), *(opts or ("--expect-pins-sha256", digest(pins))), "walls", "--", "--out", str(d / "out.json")])

    def test_an_output_is_no_output_when_a_module_changed_under_the_step(self):
        for after in (True, False):
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(self.go(Path(d), after), 0 if after else run139.RC_STOP)
                self.assertEqual((Path(d) / "out.json").exists(), after)
                self.assertEqual((Path(d) / "out.json.refused").exists(), not after)
                self.assertIs(json.loads((Path(d) / "out.json.l139.json").read_text())["pass"], after)

    def test_the_pins_files_digest_must_be_given(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                self.go(Path(d), True, "--cresp", "/x")
            self.assertEqual(self.go(Path(d), True, "--expect-pins-sha256", "0" * 64), run139.RC_STOP)
            self.assertFalse((Path(d) / "out.json").exists())


class Pins(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.doc = json.loads(bd.PINS.read_text())

    def read(self, doc):
        p = Path(self.tmp.name) / "p.json"
        p.write_text(json.dumps(doc))
        return bd.read_pins(p)

    def test_the_committed_file_binds_the_two_inputs_from_the_committed_manifest(self):
        got = bd.read_pins()
        src = json.loads((REPO / got["pins"]["input_npz"]["source"]).read_text())
        want = {e["name"]: e["sha256"] for e in src["inputs"]}
        for k in bd.INPUT_PINS:
            p = got["pins"][k]
            hit = [s for n, s in want.items() if p["path"].endswith("/" + n)]
            self.assertEqual([p["sha256"]], hit, k)

    def test_the_two_ratios_are_the_bridged_files_of_the_committed_receipt(self):
        for t in ll5d.TRUTHS:
            p = bd.read_pins()["pins"][f"ratio_{t}"]
            rows = {x.split()[0] for x in (REPO / p["source"]).read_text().splitlines() if x.endswith(f"  prep/bridged/{mc.TRUTHS[t]}.json")}
            self.assertEqual(rows, {p["sha256"]})
            self.assertTrue(p["path"].endswith(f"/prep/bridged/{mc.TRUTHS[t]}.json"))

    def test_malformed_files_refuse(self):
        def bad(edit):
            d = copy.deepcopy(self.doc)
            edit(d)
            with self.assertRaises(bd.Refusal):
                self.read(d)
        self.read(self.doc)
        bad(lambda d: d.update(schema="x"))
        bad(lambda d: d.update(declaration_sha256="0" * 64))
        bad(lambda d: d["pins"].pop("cresp"))
        bad(lambda d: d["pins"].update(more=d["pins"]["cresp"]))
        bad(lambda d: d["pins"]["cresp"].update(sha256="abc"))
        bad(lambda d: d["pins"]["cresp"].update(sha256=None, path="/x"))
        bad(lambda d: d["pins"]["cresp"].update(source=""))
        bad(lambda d: d["pins"]["cresp"].update(extra=1))
        bad(lambda d: d["pins"]["cresp"].update(sha256=d["pins"]["bkg_dump"]["sha256"]))


# ------------------------------------------------------------------------- LL5D's steps at 139, over the real chain


def assembly_file(path: Path, U: np.ndarray, f: np.ndarray, seed: int = 41) -> dict:
    """A made-up assembly in version 1's layout: every block of the declared set, laterals of rank one."""
    rng = np.random.default_rng(seed)
    n = sa.N_CELLS
    blocks = {}
    for b in sa.EXPECT:
        A = rng.normal(0, 0.004, (n, 3)) * f[:, None]
        blocks[f"band:{b}"] = A @ A.T
    for b in sa.LATERAL_BANDS:
        v = rng.normal(0, 0.01, n) * f
        blocks[f"lat:{b}"] = np.outer(v, v)
    A = rng.normal(0, 0.01, (n, 40)) * f[:, None]
    blocks["stat"] = A @ A.T / 40
    blocks["normalization"] = np.outer(sa.NORM_FRACTION * f, sa.NORM_FRACTION * f)
    A = rng.normal(0, 0.001, (n, 4)) * f[:, None]
    blocks["seed"] = A @ A.T
    S = {v: rng.normal(0, 0.02, n) for v in ("genie_mec", "nuwro", "gibuu")}
    frac = sum(np.outer(s, s) for s in S.values())
    C_e = sum(blocks.values())
    C_e = (C_e + C_e.T) / 2
    C_total = C_e + sa.model_abs(f, frac)
    np.savez(path, f=f, U=U.astype(np.float32), C_e=C_e, C_total=C_total, C_model_frac=frac,
             meta=json.dumps({"schema": "s1-assembly/1", "definition": "139", "blocks": sorted(blocks)}),
             **{"C_" + k.replace(":", "_"): v for k, v in blocks.items()})
    return {"blocks": blocks, "C_e": C_e, "C_total": C_total, "S": S, "f": f}


def cresp_file(path: Path, C_total: np.ndarray, f: np.ndarray, assembly_sha256: str) -> np.ndarray:
    v = np.random.default_rng(5).normal(0, 0.01, f.size) * f
    C = C_total + np.outer(v, v)
    np.savez(path, C_resp=np.outer(v, v), C_total_resp=C, meta=json.dumps({"inputs_sha256": {"s1_assembly": assembly_sha256}}))
    return C


class Chain139(tl.MatchedRows):
    """LL5D's real-file world with the 139 binding: the constants start at their real 135 values, the digests come from
    a pins record, the assembly and the response file are real (made-up) files read by the unpatched readers."""
    for _n in [n for n in dir(tl.MatchedRows) if n.startswith("test_")]:
        locals()[_n] = None
    del _n          # 135's own tests aren't collected again

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.d139 = cls.tmp / "a139"
        (cls.d139 / "s1").mkdir(parents=True)
        cls.asm = cls.d139 / "s1" / "s1_assembly.npz"
        cls.asm_doc = assembly_file(cls.asm, cls.U, cls.s1["f"])
        cls.cresp = cls.d139 / "cresp.npz"
        cls.C_yard = cresp_file(cls.cresp, cls.asm_doc["C_total"], cls.s1["f"], digest(cls.asm))
        cls.cmodel = cls.d139 / "cmodel.json"
        S = cls.asm_doc["S"]
        cls.cmodel.write_text(json.dumps({"vertices": list(S), "S": [s.tolist() for s in S.values()]}))
        cls.pins139 = fake_pins(input_npz=digest(cls.w.inputs), bkg_dump=digest(cls.w.bkg),
                                ratio_g18=digest(cls.w.prep / "bridged" / "genie_v3_g18.json"),
                                ratio_ar23=digest(cls.w.prep / "bridged" / "genie_v3_ar23.json"),
                                assembly=digest(cls.asm), cresp=digest(cls.cresp), cmodel_json=digest(cls.cmodel))
        cls.gates: dict = {}

    def setUp(self):
        super().setUp()
        more = [mock.patch.object(MODULES[m], n, v) for (m, n), v in OLD.items()]
        more += [mock.patch.object(fs, k, v) for k, v in REAL.items()]
        more += [mock.patch.object(toys, "F1_SUMS", self.tmp / "no-such-file")]     # 135's sums must never be read
        for p in more:
            p.start()
        self.ps += more

    def bound(self, step, **kw):
        kw.setdefault("cresp", self.cresp)
        return bd.bound(step, self.pins139, **kw)


class Steps139(Chain139):
    """calib, vicheck, gate, the unfolds, clipcheck and the controls at 139."""
    def calibrated(self):
        """The calibration at 139, then its verdict set so that the gate can be read (as test_ll5d's gate())."""
        cal = self.d139 / "cal" / "calibration.json"
        if not cal.exists():
            with self.bound("calib"), tl.pristine_s5n():
                ll5d.calib_main(self.args(out=cal, draws=300, sets=20, workers=2, budget_seconds=1e7))
        rec = json.loads(cal.read_text())
        out = cal.with_name("calibrated.json")
        if not out.exists():
            r = copy.deepcopy(rec)
            r["verdict"], r["rule"]["s"] = "CALIBRATED", 1.0
            for e in bd.EVALUATIONS:
                r["rule"]["thresholds"][e].update(ii_mean_log=10.0, iii_alpha_multiple=100.0)
            out.write_text(json.dumps(r))
            out.with_suffix(".npz").write_bytes(cal.with_suffix(".npz").read_bytes())
        return rec, out

    def gate139(self, t):
        if t not in self.gates:
            _, cal = self.calibrated()
            with self.bound("gate"), tl.pristine_s5n():
                self.gates[t] = ll5d.gate_main(self.args(
                    out=self.d139 / f"gate-{t}" / f"gate-{t}.json", truth=t, staged=self.d139, calibration=cal,
                    expect_calibration_sha256=digest(cal), expect_calibration_npz_sha256=digest(cal.with_suffix(".npz"))))
        return self.gates[t]

    def test_the_calibration_is_over_the_two_evaluations(self):
        rec, _ = self.calibrated()
        self.assertEqual(rec["evaluations"], list(bd.EVALUATIONS))
        self.assertEqual(set(rec["rule"]["thresholds"]), set(bd.EVALUATIONS))
        self.assertEqual(rec["rule"]["evaluations"], list(bd.EVALUATIONS))
        self.assertEqual(rec["seeds"], bd.CAL_SEED)
        self.assertIn("bind139.py", rec["code_sha256"])
        z = np.load(self.d139 / "cal" / "calibration.npz")
        self.assertEqual({k for k in z.files if k.startswith("ratio_")}, {"ratio_g18_all", "ratio_ar23_all"})

    def test_the_calibration_opens_only_the_listed_inputs(self):
        """cov2d's list (inputs/calib-reads139.txt) is composed by make_inputs139.calib_reads. Here the same function is compared with what a
        calibration on made-up files opens and lists, by Python's own audit events."""
        spec = importlib.util.spec_from_file_location("make_inputs139", LAUNCH / "make_inputs139.py")
        mk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mk)
        w, seen, on = self.w, {"open": set(), "os.scandir": set(), "os.listdir": set()}, [True]

        def hook(event, args):
            if on[0] and event in seen and args and isinstance(args[0], (str, bytes, os.PathLike)):
                p = os.path.realpath(os.fsdecode(args[0]))
                if p.startswith(os.path.realpath(self.tmp) + "/"):
                    seen[event].add(p)
        out = self.d139 / "audited" / "calibration.json"
        args = self.args(out=out, draws=300, sets=20, workers=2, budget_seconds=1e7)       # digests its files, so before the hook
        sys.addaudithook(hook)
        try:
            with self.bound("calib"), tl.pristine_s5n():
                ll5d.calib_main(args)
        finally:
            on[0] = False
        real = lambda xs: {os.path.realpath(x) for x in xs}                                # noqa: E731
        files = [w.inputs, w.bkg, w.constraint, self.flux_table]
        opened, listed = mk.calib_reads([str(f) for f in files], json.loads(w.pins.read_text())["files"], str(w.bank), str(w.prep))
        own = real([w.pins, w.manifest])                                                    # committed files in the real run
        self.assertEqual({p for p in seen["open"] if "/audited" not in p} - own, real(opened))
        self.assertEqual(seen["os.scandir"] | seen["os.listdir"], real(listed))

    def test_a_135_calibration_is_refused_by_the_139_gate(self):
        """The code digests differ (bind139.py is one of them), so a calibration made without the binding can't be read."""
        _, cal = self.calibrated()
        doc = json.loads(cal.read_text())
        doc["code_sha256"].pop("bind139.py")
        bad = cal.with_name("no-binder.json")
        bad.write_text(json.dumps(doc))
        bad.with_suffix(".npz").write_bytes(cal.with_suffix(".npz").read_bytes())
        with self.bound("gate"), tl.pristine_s5n(), self.assertRaises(ll5d.Refusal):
            ll5d.gate_main(self.args(out=self.d139 / "bad" / "g.json", truth="g18", staged=self.d139, calibration=bad,
                                     expect_calibration_sha256=digest(bad), expect_calibration_npz_sha256=digest(bad.with_suffix(".npz"))))

    def test_both_gates_and_their_merge(self):
        for t in ll5d.TRUTHS:
            g = self.gate139(t)
            self.assertEqual(g["receipt"]["verdict"], "PASS", g["receipt"].get("stop"))
            self.assertEqual(set(g["record"]["b"]), {f"{t}/all"})
            f, pins = self.d139 / f"gate-{t}" / f"gate-{t}.json", {k: p["sha256"] for k, p in self.pins139["pins"].items()}
            self.assertEqual(read139.gate_of_this_test(f, digest(f), t, pins), (g["calibration_sha256"], g["clip_prep"]["sha256"]))      # the final reading takes the real record
            with self.assertRaisesRegex(bd.Refusal, "other inputs"):
                read139.gate_of_this_test(f, digest(f), t, {**pins, "bkg_dump": "0" * 64})
            self.assertEqual(g["verdict"], "PASS")
        parts = [self.d139 / f"gate-{t}" / f"gate-{t}.json" for t in ll5d.TRUTHS]
        with self.bound("gate-merge"), contextlib.redirect_stdout(io.StringIO()):
            rc = run139.dispatch("gate-merge", [x for p in parts for x in ("--part", str(p), "--expect-part-sha256", digest(p))]
                                 + ["--out", str(self.d139 / "merged.json")])
        self.assertEqual(rc, 0)
        self.assertEqual(set(json.loads((self.d139 / "merged.json").read_text())["verdicts"]), {"g18", "ar23"})

    def test_the_yardstick_is_the_response_files_total(self):
        with self.bound("clipcheck"):
            s1 = fs.load_s1(self.asm)
            np.testing.assert_array_equal(fs.reported_matrix(s1), self.C_yard)
        other = self.d139 / "cresp-other.npz"
        cresp_file(other, self.asm_doc["C_total"], self.s1["f"], "0" * 64)
        with self.bound("clipcheck", cresp=other), self.assertRaisesRegex(bd.Refusal, "not the pinned"):
            fs.reported_matrix(s1)
        pins = copy.deepcopy(self.pins139)
        pins["pins"]["cresp"]["sha256"] = digest(other)
        with bd.bound("clipcheck", pins, cresp=other), self.assertRaisesRegex(bd.Refusal, "not built on the pinned assembly"):
            fs.reported_matrix(s1)
        with self.bound("clipcheck", cresp=None), self.assertRaisesRegex(bd.Refusal, "needs the response file"):
            fs.reported_matrix(s1)

    def test_the_vi_preflight_at_139(self):
        with self.bound("vicheck"), tl.pristine_s5n():
            rec = ll5d.vicheck_main(self.args(out=self.d139 / "vi" / "vi.json"))
        self.assertEqual(rec["verdict"], "PASS")

    def test_every_role_unfolds_then_walls_clipcheck_and_controls(self):
        out = self.d139 / "unf"
        cps = {}
        for t in ll5d.TRUTHS:
            g = self.gate139(t)
            cps[t] = (self.d139 / f"gate-{t}" / g["clip_prep"]["path"], g["clip_prep"]["sha256"])
        s0 = {t: bd.TOY_SEEDS[t][0] for t in ll5d.TRUTHS}
        jobs = [("g18", "seed", "T"), ("g18", "block", "MaRES_0,Flux_3,GEANT_Neutron_1"), ("ar23", "stat", "1,50"),
                ("g18", "toy", f"all_{s0['g18']}"), ("ar23", "toy", f"all_{s0['ar23']}"),
                ("data", "control", ",".join(ll5d_b.CONTROLS))]
        jobs += [(t, r, i) for t in ll5d.TRUTHS for r, i in (("central", "T"), ("clipmean", "all"))]
        for truth, role, its in jobs:
            cp, sha = cps.get(truth, (None, None))
            a = self.args(truth=truth, role=role, items=its, out=out, threads=1, clip_prep=cp, expect_clip_prep_sha256=sha)
            step = "unfold-control" if role == "control" else "unfold"
            with self.bound(step), tl.pristine_s5n(), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ll5d_b.run_unfold(a, unfold_fn=tb.fake_unfold), 0, (truth, role))
        made = [(t, r, i) for t, r, its in jobs for i in its.split(",")]
        self.assertEqual(sorted(p.name for p in out.glob("*.npz")), sorted(ll5d_b.product_name(*x) for x in made))
        for t, r, i in made:                                # the class check's idea of a header, against LL5D's own writer
            got = json.loads(str(np.load(out / ll5d_b.product_name(t, r, i))["meta"]))
            want = {**class139.expected_meta({"truth": t, "role": r, "item": i}), "input_npz_sha256": digest(self.w.inputs),
                    "pins_sha256": self.args(out=out).expect_pins_sha256}
            self.assertEqual({k: got.get(k) for k in want}, want, (t, r, i))
            self.assertEqual("xtrue_flat" in np.load(out / ll5d_b.product_name(t, r, i)).files, r in class139.WITH_TRUTH)
        m = json.loads(str(np.load(out / ll5d_b.product_name("ar23", "stat", "50"))["meta"]))
        self.assertEqual((m["stat_seed"], m["bootstrap_seed"], m["jitter_seed"]), (bd.STAT_SEED["ar23"], 50, 150))
        self.assertEqual(m["input_npz_sha256"], digest(self.w.inputs))
        self.assertIn("ll5d:bind139.py", m["code_sha256"])
        m = json.loads(str(np.load(out / ll5d_b.product_name("g18", "toy", f"all_{s0['g18']}"))["meta"]))
        self.assertEqual(m["reading"], "all")

        run = lambda step, args, **kw: self.step(step, args, **kw)  # noqa: E731
        rc, w = run("walls", ["--unfolds", str(out), "--out", str(self.d139 / "walls.json")])
        self.assertEqual((rc, w["verdict"], len(w["rows"])), (0, "PASS", 10))
        rc, c = run("clipcheck", ["--staged", str(self.d139), "--definition", str(self.tmp / "definition.json"), "--unfolds", str(out),
                                  "--truths", "g18", "ar23", "--clip-prep", str(cps["g18"][0]), str(cps["ar23"][0]),
                                  "--expect-clip-prep-sha256", cps["g18"][1], cps["ar23"][1], "--out", str(self.d139 / "clip.json")])
        self.assertEqual(set(c["evaluations"]), set(bd.EVALUATIONS), c)
        self.assertIn(rc, (0, 3))
        self.assertIn("without the fluctuation", c["sigma"])
        read139.clip_of_this_run(self.d139 / "clip.json", digest(self.d139 / "clip.json"),
                                 {"products": {p.name: digest(p) for p in out.glob("*.npz")}}, ll5d_b_at_139(), {t: c[1] for t, c in cps.items()})
        U, sig = self.U, np.sqrt(np.diag(self.C_yard))
        x = {i: U @ np.load(out / ll5d_b.product_name("g18", *i))["xsec_flat"] for i in (("clipmean", "all"), ("central", "T"))}
        cp = np.load(cps["g18"][0])
        want = (x[("clipmean", "all")] - x[("central", "T")] - (cp["U_T_clipped_all"] - cp["U_T_unclipped_all"]).mean(axis=0)) / sig
        np.testing.assert_allclose(c["evaluations"]["g18/all"]["o_c"], want, rtol=1e-12, atol=1e-14)

        refs = {}
        pins = copy.deepcopy(self.pins139)
        for n in ll5d_b.CONTROLS:
            refs[n] = self.d139 / f"ref-{n}.npz"
            np.savez(refs[n], xsec_flat=np.load(out / ll5d_b.product_name("data", "control", n))["xsec_flat"])
            pins["pins"][f"control_{n}"]["sha256"] = digest(refs[n])
        rc, k = run("controls", ["--unfolds", str(out), "--out", str(self.d139 / "ctl.json")], controls=refs, pins=pins)
        self.assertEqual((rc, k["verdict"], len(k["controls"])), (0, "PASS", 4))
        x = np.load(refs["Flux_0"])["xsec_flat"].copy()
        x[3] = np.nextafter(x[3], np.inf)
        np.savez(refs["Flux_0"], xsec_flat=x)
        pins["pins"]["control_Flux_0"]["sha256"] = digest(refs["Flux_0"])
        rc, k = run("controls", ["--unfolds", str(out), "--out", str(self.d139 / "ctl2.json")], controls=refs, pins=pins)
        self.assertEqual((rc, k["verdict"], k["failed"]), (ll5d_ctl.RC_FAIL, "FAIL", ["Flux_0"]))

    def step(self, step, args, controls=None, pins=None):
        with bd.bound(step, pins or self.pins139, cresp=self.cresp, controls=controls), contextlib.redirect_stdout(io.StringIO()):
            rc = run139.dispatch(step, args)
        out = Path(args[args.index("--out") + 1])
        f = out if out.exists() else out.with_suffix(".invalid.json")
        return rc, json.loads(f.read_text())


if __name__ == "__main__":
    unittest.main()
