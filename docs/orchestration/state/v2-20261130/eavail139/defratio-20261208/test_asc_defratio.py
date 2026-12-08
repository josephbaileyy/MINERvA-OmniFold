#!/usr/bin/env python3
"""Tests of asc_defratio.py on synthetic S1 dumps, against an independent per-row reference written from README.md
section 1 (not from the script's vectorized code)."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import math
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
RECEIPT = REPO / "docs/orchestration/state/measurement-paper/phase1/mp2/s1_receipt.json"


def load():
    spec = importlib.util.spec_from_file_location("asc_defratio", HERE / "asc_defratio.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---- the independent reference: one row at a time, plain floats, explicit code tables (no digit arithmetic) ----
STRANGE = {3122, 3212, 3222, 3112, 3322, 3312, 3334, 3214, 3224, 3114, 13122}
ANTIBARYON = {-2212, -3122, -3222, -13122, -4122, -2224}
OTHER_MESON = {221, 223, 331, 100221}


def f32(x):
    """MCgen's float32 value of a coordinate."""
    return float(np.float32(x))


def admitted(pt, pz, q3, w):
    """The 4D phase space (float64 admission) with the raw-weight cut, as step0 and the producers apply it."""
    return (math.isfinite(q3) and 0 <= pt <= 4.5 and 1.5 <= pz <= 60 and math.atan2(pt, pz) < math.radians(20)
            and 0 <= w < 1e4)


def gates_of(pt, pz):
    return {"pz_lt_20": f32(pz) < 20.0, "pmu_lt_20": 1.5 < math.hypot(pt, pz) < 20.0}


def cells_of(q3, ea):
    return [c for c, (lo, hi) in (("q3_0.4_0.6", (0.4, 0.6)), ("q3_0.6_1.2", (0.6, 1.2)))
            if lo <= f32(q3) < hi and 0.0 <= f32(ea) < 0.4]


def ref_v1(parts, mpi):
    s = 0.0
    for pdg, E in parts:
        if pdg == 22 or pdg == 111:
            s += E
        elif abs(pdg) == 211:
            s += E - mpi
        elif pdg == 2212:
            s += E - 938.27
    return s / 1000.0


def ref_asc(parts, mu_index, anti_rule):
    s = 0.0
    for i, (pdg, E) in enumerate(parts):
        a = abs(pdg)
        if i == mu_index or a == 2112 or a in (12, 14, 16) or a >= 1000000000:
            continue
        if pdg == 2212:
            s += E - 938.27
        elif a == 211:
            s += E - 139.57
        elif pdg in STRANGE:
            s += E - 938.27
        elif pdg in ANTIBARYON and anti_rule:
            s += E + 938.27
        else:
            s += E
    return s / 1000.0


def ref_class_extra(parts, mu_index, cls):
    """asc's extra term of one species class (MeV -> GeV), from README section 1's class table."""
    s = 0.0
    for i, (pdg, E) in enumerate(parts):
        a = abs(pdg)
        if i == mu_index or a == 2112 or a in (12, 14, 16) or a >= 1000000000:
            continue
        if pdg in (2212, 111, 22) or a == 211:
            continue
        if a in (321, 311) or pdg in (130, 310):
            c = "kaon"
        elif a == 11:
            c = "e_pm"
        elif pdg in STRANGE:
            c = "strange_baryon"
        elif pdg in ANTIBARYON:
            c = "antibaryon"
        elif pdg in OTHER_MESON:
            c = "eta_other_meson"
        else:
            c = "other"
        if c == cls:
            s += (E - 938.27) if pdg in STRANGE else E
    return s / 1000.0


MENU = [2212, 2212, 211, -211, 111, 22, 2112, 2112, 321, -321, 311, 130, 3122, 3222, 11, -11, -2212, 221, 1000060110,
        14, -13, 4122, 223, -3122, 13122, -13122, 3101, 100221]
CLASSES = ["kaon", "eta_other_meson", "strange_baryon", "e_pm", "antibaryon", "other"]


def make_rows(rng, n, designed=False):
    """Rows: (parts list with the primary muon somewhere, lepE, pt, pz, q3, W, w)."""
    rows = []
    for i in range(n):
        k = int(rng.integers(0, 5))
        parts = []
        for _ in range(k):
            pdg = int(MENU[rng.integers(0, len(MENU))])
            base = {2212: 938.27, -2212: 938.27, 2112: 939.57, 211: 139.57, -211: 139.57, 321: 493.7, -321: 493.7,
                    311: 497.6, 130: 497.6, 3122: 1115.7, -3122: 1115.7, 3222: 1189.4, 4122: 2286.5,
                    1000060110: 10254.0, 221: 547.9, 223: 782.7, 13122: 1405.1, -13122: 1405.1,
                    100221: 1295.0}.get(pdg, 0.0)
            parts.append((pdg, base + float(rng.uniform(0.5, 250.0))))
        if rng.uniform() < 0.08:
            parts.append((111, float(rng.uniform(1600.0, 6000.0))))   # fills step0's high fine bins
        if rng.uniform() < 0.08:
            parts.append((111, float(rng.uniform(850.0, 1450.0))))    # and [0.8, 1.5)
        u = rng.uniform()
        if 0.20 <= u < 0.24:
            parts = [(2212, 938.0)]                   # a negative sum: asc < 0, asc_clamp = 0 (in the cell)
        elif 0.29 <= u < 0.31:
            parts = [(22, 399.9999999)]               # v1 = 0.3999999999 GeV; its float32 is above 0.4: out of the cell
        lepE = float(rng.uniform(2000.0, 15000.0))
        mu = int(rng.integers(0, len(parts) + 1))
        parts.insert(mu, (13, lepE))
        pt = float(rng.uniform(0.0, 1.2))
        pz = float(rng.uniform(4.0, 30.0))
        if np.arctan2(pt, pz) >= math.radians(20.0):
            pt = 0.1
        q3 = float(rng.uniform(0.35, 1.3))
        W = float(rng.uniform(0.9, 2.5))
        w = float(rng.uniform(0.1, 2.0))
        if u < 0.02:
            q3 = float("nan")
        elif u < 0.08:
            q3 = 0.6                                  # on the edge between the two cells: [0.6, 1.2) takes it
        elif u < 0.12:
            pz = 20.0                                 # on the gate's edge: pz < 20 excludes it
        elif u < 0.15:
            pz, pt = 19.95, 1.5                       # p_mu = 20.006: pz < 20 keeps it; p_mu < 20 drops it
        elif u < 0.17:
            q3 = 0.5999999999999                      # float64 in [0.4, 0.6); MCgen's float32 is 0.6: [0.6, 1.2)
        elif u < 0.20:
            pz, pt = 1.5, 0.0                         # p_mu = 1.5: in our box, not in 1.5 < p_mu
        elif u < 0.24:
            q3, pz, pt = 0.5, 10.0, 0.5               # the negative-sum rows, inside a cell
        elif u < 0.25:
            q3, pz, pt, w = 0.5, 10.0, 0.5, 12000.0   # raw weight 12000 is cut; scaled (x 0.25) it would not be
        elif u < 0.26:
            q3, w = 1.25, 9000.0                      # raw 9000 is kept (outside the cells)
        elif u < 0.29:
            pz, pt = 19.9999999, 0.0                  # float32 pz is 20.0: out of pz < 20; p_mu < 20 keeps it
        elif u < 0.31:
            q3, pz, pt = 0.5, 10.0, 0.5                 # the E_avail float32-edge rows, inside a cell
        rows.append((parts, mu, lepE, pt, pz, q3, W, w))
    return rows


def write_npz(path, rows, row0, pot=0.25, e_dtype=np.float64, m=None):
    pdg, E, off = [], [], [0]
    for parts, *_ in rows:
        for p, e in parts:
            pdg.append(p)
            E.append(e)
        off.append(len(pdg))
    lep = np.zeros((len(rows), 4))
    lep[:, 3] = [r[2] for r in rows]
    if e_dtype is np.float64:
        stored = np.array([ref_v1(r[0], 135.0) for r in rows])
    else:                                             # a float32 producer: its own arithmetic, the script's K3 form
        stored = m.eavail_v1(np.asarray(pdg, np.int64), np.asarray(E, e_dtype), np.asarray(off, np.int64), 135.0) / 1000.0
    np.savez(path, fs_pdg=np.asarray(pdg, np.int32), fs_E=np.asarray(E, e_dtype),
             fs_offsets=np.asarray(off, np.int64), n_rows=np.int64(len(rows)), mcgen_row0=np.int64(row0),
             g2_MC=np.array([r[3] for r in rows]), g2_MC_pz=np.array([r[4] for r in rows]),
             g2_MC_q3=np.array([r[5] for r in rows]), g2_MC_W=np.array([r[6] for r in rows]),
             g2_MC_eavail=stored,
             w_truth_raw=np.array([r[7] for r in rows]), pot_scale=np.float64(pot), mc_primFSLepton=lep)


def expected(rows_all, pot=0.25):
    """Cell sums by definition and gate, from the reference."""
    out = {}
    for parts, mu, lepE, pt, pz, q3, W, w in rows_all:
        ww = w * pot
        defs = ref_defs(parts, mu)
        if not admitted(pt, pz, q3, w):
            continue
        for g, ok in gates_of(pt, pz).items():
            if not ok:
                continue
            for d, ea in defs.items():
                for cname in cells_of(q3, ea):
                    out[(g, cname, d)] = out.get((g, cname, d), 0.0) + ww
    return out


def ref_defs(parts, mu):
    v1 = ref_v1(parts, 135.0)
    npip = sum(1 for p, e in parts if abs(p) == 211 and e - 139.57 > 0)
    v2 = v1 - (139.57 - 135.0) / 1000.0 * npip
    asc = ref_asc(parts, mu, False)
    defs = {"v1": v1, "v2": v2, "asc": asc, "asc_anti": ref_asc(parts, mu, True), "asc_clamp": max(asc, 0.0)}
    for c in CLASSES:
        defs["v2+" + c] = v2 + ref_class_extra(parts, mu, c)
    return defs


def step0_from(rows_all, pot=0.25):
    """step0's K5 numbers for the fixture, computed per row."""
    fine_e = [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0]
    kept, sw, snp = 0, 0.0, 0.0
    b0, b1 = [0.0] * 7, [0.0] * 7
    for parts, mu, lepE, pt, pz, q3, W, w in rows_all:
        v1 = ref_v1(parts, 135.0)
        if not all(math.isfinite(x) for x in (pt, pz, v1, q3, W, w)):
            continue
        if not (0 <= pt <= 4.5 and 1.5 <= pz <= 60 and math.atan2(pt, pz) < math.radians(20) and 0 <= w < 1e4):
            continue
        npip = sum(1 for p, e in parts if abs(p) == 211 and e - 139.57 > 0)
        ww = w * pot
        kept += 1
        sw += ww
        snp += ww * npip
        for arr, ea in ((b0, v1), (b1, v1 - 0.00457 * npip)):
            if not (0.0 <= q3 <= 100.0 and 0.0 <= W <= 100.0):
                continue
            for j in range(7):
                if fine_e[j] <= ea < fine_e[j + 1]:
                    arr[j] += ww
    assert all(a > 0 for a in b0), b0                 # every fine bin filled, as step0's are
    return {"rows_kept": kept, "sum_w": sw, "npip_mean_w": snp / sw,
            "ebins_all_rel_change": [(b - a) / a for a, b in zip(b0, b1)]}


_TMPS = []


def tearDownModule():
    for t in _TMPS:
        t.cleanup()


class Fixture:
    def __init__(self, seed=7, n_per=60, tamper=None, e_dtype=np.float64):
        self.tmp = tempfile.TemporaryDirectory(prefix="defratio-test-")
        _TMPS.append(self.tmp)
        self.dir = Path(os.path.realpath(self.tmp.name)) / "s1"
        self.dir.mkdir()
        rng = np.random.default_rng(seed)
        self.rows, self.pins, row0 = [], {}, 0
        m = load()
        for p in m.PLAYLISTS:
            rows = make_rows(rng, n_per)
            if tamper:
                rows = tamper(p, rows)
            if e_dtype is not np.float64:                 # the reference sees the stored float32 values
                rows = [([(q, float(e_dtype(e))) for q, e in r[0]], r[1], float(e_dtype(r[2])), *r[3:]) for r in rows]
            path = self.dir / f"s1_{p}.npz"
            write_npz(path, rows, row0, e_dtype=e_dtype, m=m)
            self.pins[p] = (hashlib.sha256(path.read_bytes()).hexdigest(), len(rows), row0)
            self.rows += rows
            row0 += len(rows)
        self.n = row0
        self.step0 = step0_from(self.rows)

    def run(self, m=None, extra_patch=None, out_name="out.json", flags=("--allow-atime",)):
        m = m or load()
        m.PINS, m.N_MCGEN, m.STEP0 = self.pins, self.n, self.step0
        if extra_patch:
            extra_patch(m)
        out = Path(self.tmp.name) / out_name
        so, se = io.StringIO(), io.StringIO()
        with redirect_stdout(so), redirect_stderr(se):
            rc = m.main([str(self.dir), str(out), *flags])
        return rc, out, se.getvalue()


class TestPins(unittest.TestCase):
    def test_pins_are_the_receipts_rows_and_shas(self):
        m = load()
        d = json.loads(RECEIPT.read_text())
        self.assertEqual(list(m.PINS), d["controls"]["C1_admission"]["order"])
        self.assertEqual(m.PLAYLISTS, d["controls"]["C1_admission"]["order"])
        for p, (sha, n, r0) in m.PINS.items():
            v = d["playlists"][p]
            self.assertEqual((sha, n, r0), (v["sha256"], v["g2_in_kinematic_ps"], v["mcgen_row0"]))
        self.assertEqual(sum(n for _, n, _ in m.PINS.values()), m.N_MCGEN)
        self.assertEqual(m.N_MCGEN, d["controls"]["C1_admission"]["n_mcgen_rows"])

    def test_step0_constants_are_step0_json(self):
        m = load()
        s0 = json.loads((REPO / "docs/orchestration/state/eavail-switch-pricing-20261031/step0/step0.json")
                        .read_text())["signal_reco_truth_phase_space"]
        for k, v in m.STEP0.items():
            self.assertEqual(v, s0[k], k)

    def test_inlined_shift_is_binding_1s(self):
        m = load()
        sys.path.insert(0, str(REPO / "nd-unfolding"))
        import eavail_pion_mass as epm
        self.assertEqual(m.D_V2, epm.per_pion_shift_gev(135, 139.57))
        rng = np.random.default_rng(3)
        ea, npi = rng.uniform(0, 3, 1000), rng.integers(0, 4, 1000).astype(float)
        ref, _ = epm.shift_eavail_gev(ea, npi, 135, 139.57)
        self.assertTrue(np.array_equal(ea - m.D_V2 * npi, ref))

    def test_grid_is_the_comparisons(self):
        m = load()
        sys.path.insert(0, str(REPO / "nd-unfolding"))
        import ast
        src = (REPO / "nd-unfolding/compare_ascencio_fullcov.py").read_text()
        tree = ast.parse(src)
        vals = {t.targets[0].id: ast.literal_eval(t.value) for t in tree.body
                if isinstance(t, ast.Assign) and isinstance(t.targets[0], ast.Name)
                and t.targets[0].id in ("PZ_MU_MAX", "Q3_SUPER")}
        self.assertEqual(m.PZ_MU_MAX, vals["PZ_MU_MAX"])
        self.assertEqual(sorted({e for c in m.CELLS.values() for e in c}), vals["Q3_SUPER"][2:])
        und = (REPO / "nd-unfolding/unfold_nd_omnifold_unbinned.py").read_text()
        self.assertIn("edges=[0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0]", und)
        self.assertIn(m.EA_CELL[1], m.FINE[2])
        step0 = (REPO / "docs/orchestration/state/eavail-switch-pricing-20261031/step0/eavail_step0.py").read_text()
        for row in m.FINE:
            self.assertIn(repr(row), step0)


class TestClassify(unittest.TestCase):
    def test_table(self):
        m = load()
        pdg = np.array([2212, 211, -211, 111, 22, 2112, -2112, 13, 13, 14, 1000060110, 321, 311, 130, 310, 3122, 3222,
                        -3122, -2212, 11, -11, 221, 4122, -13, 223, 13122, -13122, 3101, 100221, -3101, 2224, -2224])
        E = np.full(pdg.size, 1500.0)
        mu = np.zeros(pdg.size, bool)
        mu[7] = True
        cls, contrib, anti, names = m.classify(pdg, E, mu)
        want = ["ours"] * 5 + ["excluded"] * 3 + ["other", "excluded", "excluded"] + ["kaon"] * 4 + \
               ["strange_baryon"] * 2 + ["antibaryon"] * 2 + ["e_pm"] * 2 + ["eta_other_meson", "other", "other",
                                                                             "eta_other_meson"] + \
               ["strange_baryon", "antibaryon", "other", "eta_other_meson", "other", "other", "antibaryon"]
        self.assertEqual([names[c] for c in cls], want)
        wantc = [1500 - 938.27, 1500 - 139.57, 1500 - 139.57, 1500, 1500, 0, 0, 0, 1500, 0, 0, 1500, 1500, 1500, 1500,
                 1500 - 938.27, 1500 - 938.27, 1500, 1500, 1500, 1500, 1500, 1500, 1500, 1500,
                 1500 - 938.27, 1500, 1500, 1500, 1500, 1500, 1500]
        self.assertTrue(np.allclose(contrib, wantc, rtol=0, atol=1e-9))
        wanta = list(wantc)
        wanta[17] = wanta[18] = wanta[26] = wanta[31] = 1500 + 938.27
        self.assertTrue(np.allclose(anti, wanta, rtol=0, atol=1e-9))


class TestEndToEnd(unittest.TestCase):
    def test_cell_sums_and_ratios_match_the_reference(self):
        fx = Fixture()
        rc, out, err = fx.run()
        self.assertEqual(rc, 0, err)
        res = json.loads(out.read_text())
        exp = expected(fx.rows)
        m = load()
        nonzero = 0
        for (g, c, d), v in exp.items():
            got = res["sums"][f"S|{g}|{c}|{d}"]
            self.assertAlmostEqual(got / v, 1.0, places=12, msg=(g, c, d))
            nonzero += 1
        self.assertGreater(nonzero, 30)
        for g in ("pz_lt_20", "pmu_lt_20"):
            for c in m.CELLS:
                for a, b in m.PAIRS:
                    r = res["ratios"][g][c][f"{a}/{b}"]
                    ea, eb = exp.get((g, c, a), 0.0), exp.get((g, c, b), 0.0)
                    self.assertAlmostEqual(r["ratio"], ea / eb, places=12, msg=(g, c, a, b))
        # the definitions must actually differ on this fixture, or the test proves nothing
        r = res["ratios"]["pz_lt_20"]["q3_0.4_0.6"]["v1/asc"]["ratio"]
        self.assertGreater(abs(r - 1), 0.05)
        self.assertTrue(res["controls"]["K5_step0"]["pass"])
        self.assertEqual(res["controls"]["K3_rows_equal"], fx.n)
        for c in m.CELLS:                                   # the muon-gate quotient, per definition
            for d in ("v1", "v2", "asc"):
                self.assertAlmostEqual(res["gate"][c][d]["ratio"], exp[("pz_lt_20", c, d)] / exp[("pmu_lt_20", c, d)],
                                       places=12, msg=(c, d))
        # the designed rows reach the sums: clamp, the float32 q3 edge, the raw-weight cut, both p_mu edges
        self.assertNotEqual(exp[("pz_lt_20", "q3_0.4_0.6", "asc_clamp")], exp[("pz_lt_20", "q3_0.4_0.6", "asc")])
        self.assertTrue(any(f32(r[5]) == f32(0.6) and r[5] < 0.6 for r in fx.rows))
        self.assertTrue(any(r[7] == 12000.0 for r in fx.rows) and any(r[7] == 9000.0 for r in fx.rows))
        self.assertTrue(any(r[4] == 1.5 and r[3] == 0.0 for r in fx.rows))
        self.assertTrue(any(r[4] == 19.95 for r in fx.rows))
        self.assertTrue(any(r[4] == 19.9999999 and f32(r[4]) == 20.0 for r in fx.rows))
        self.assertTrue(any(not r[0][:r[1]] + r[0][r[1] + 1:] for r in fx.rows))   # a row with E_avail = 0 exactly
        self.assertTrue(any(r[0][:r[1]] + r[0][r[1] + 1:] == [(22, 399.9999999)] and r[5] == 0.5 and r[4] == 10.0
                            for r in fx.rows))                                    # v1 < 0.4 in double, not in float32

    def test_mc_stat_error_is_the_per_row_delta_method(self):
        fx = Fixture(seed=11)
        rc, out, err = fx.run()
        self.assertEqual(rc, 0, err)
        res = json.loads(out.read_text())
        # Var R = sum_i w_i^2 (a_i - R b_i)^2 / S_b^2, a_i/b_i the row's membership in cell a/b
        pot = 0.25
        for a, b in (("v1", "asc"), ("v1", "v2")):
            ra = rb = 0.0
            mem = []
            for parts, mu, lepE, pt, pz, q3, W, w in fx.rows:
                if not (admitted(pt, pz, q3, w) and gates_of(pt, pz)["pz_lt_20"]):
                    continue
                vals = ref_defs(parts, mu)
                ia, ib = "q3_0.4_0.6" in cells_of(q3, vals[a]), "q3_0.4_0.6" in cells_of(q3, vals[b])
                mem.append((w * pot, ia, ib))
                ra += w * pot * ia
                rb += w * pot * ib
            R = ra / rb
            var = sum(ww * ww * (ia - R * ib) ** 2 for ww, ia, ib in mem) / rb ** 2
            got = res["ratios"]["pz_lt_20"]["q3_0.4_0.6"][f"{a}/{b}"]["mc_stat_pct"]
            self.assertAlmostEqual(got, 100 * math.sqrt(var), places=10, msg=(a, b))
        # the gate quotient: the same definition, a = the pz < 20 gate, b = the p_mu gate
        for d in ("v1", "v2", "asc"):
            mem = []
            for parts, mu, lepE, pt, pz, q3, W, w in fx.rows:
                if not admitted(pt, pz, q3, w) or "q3_0.6_1.2" not in cells_of(q3, ref_defs(parts, mu)[d]):
                    continue
                gt = gates_of(pt, pz)
                mem.append((w * pot, gt["pz_lt_20"], gt["pmu_lt_20"]))
            ra, rb = sum(x * i for x, i, _ in mem), sum(x * j for x, _, j in mem)
            R = ra / rb
            var = sum(x * x * (i - R * j) ** 2 for x, i, j in mem) / rb ** 2
            got = res["gate"]["q3_0.6_1.2"][d]
            self.assertAlmostEqual(got["ratio"], R, places=12, msg=d)
            self.assertNotEqual(got["ratio"], 1.0)
            self.assertAlmostEqual(got["mc_stat_pct"], 100 * math.sqrt(var), places=10, msg=d)

    def test_census_counts_every_particle_once(self):
        fx = Fixture(seed=5)
        rc, out, err = fx.run()
        self.assertEqual(rc, 0, err)
        res = json.loads(out.read_text())
        tot = sum(v for k, v in res["sums"].items() if k.startswith("census_particles|all|"))
        self.assertEqual(tot, sum(len(r[0]) for r in fx.rows))
        nmu = res["sums"]["census_particles|all|excluded"]
        self.assertGreaterEqual(nmu, fx.n)   # every row's primary muon is excluded
        cen = res["controls"]["census_pdg"]
        self.assertEqual(sum(cen.values()), sum(len(r[0]) for r in fx.rows))
        self.assertEqual(cen["13|excluded"], fx.n)
        for tag in ("13122|strange_baryon", "-13122|antibaryon", "3101|other", "100221|eta_other_meson",
                    "1000060110|excluded", "4122|other", "-13|other"):
            self.assertGreater(cen.get(tag, 0), 0, tag)


class TestRefusals(unittest.TestCase):
    def test_sha_mismatch_refuses_and_writes_nothing(self):
        fx = Fixture()

        def bad(m):
            m.PINS = dict(m.PINS)
            sha, n, r0 = m.PINS["1C"]
            m.PINS["1C"] = ("0" * 64, n, r0)
        rc, out, err = fx.run(extra_patch=bad)
        self.assertEqual(rc, 3)
        self.assertIn("K1", err)
        self.assertFalse(out.exists())

    def test_row_count_mismatch_refuses(self):
        fx = Fixture()

        def bad(m):
            m.PINS = dict(m.PINS)
            sha, n, r0 = m.PINS["1P"]
            m.PINS["1P"] = (sha, n + 1, r0)
            m.N_MCGEN += 1
        rc, out, err = fx.run(extra_patch=bad)
        self.assertEqual(rc, 3)
        self.assertIn("K2", err)

    def test_stored_eavail_differing_from_the_particles_refuses(self):
        fx = Fixture()
        # rewrite 1G with MC_eavail off by one ulp on one row
        m = load()
        z = dict(np.load(fx.dir / "s1_1G.npz"))
        z["g2_MC_eavail"][3] = np.nextafter(z["g2_MC_eavail"][3], 10.0)
        np.savez(fx.dir / "s1_1G.npz", **z)
        fx.pins["1G"] = (hashlib.sha256((fx.dir / "s1_1G.npz").read_bytes()).hexdigest(), *fx.pins["1G"][1:])
        rc, out, err = fx.run(m=m)
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K3:", err)

    def test_row_without_primary_muon_refuses(self):
        def tamper(p, rows):
            if p == "1B":
                parts, mu, lepE, pt, pz, q3, W, w = rows[0]
                rows[0] = (parts, mu, lepE + 1.0, pt, pz, q3, W, w)
            return rows
        fx = Fixture(tamper=tamper)
        rc, out, err = fx.run()
        self.assertEqual(rc, 3)
        self.assertIn("K4", err)

    def test_pion_at_or_below_its_mass_refuses(self):
        def tamper(p, rows):
            if p == "1D":
                parts, mu, lepE, pt, pz, q3, W, w = rows[1]
                rows[1] = (parts + [(211, 139.0)], mu, lepE, pt, pz, q3, W, w)
            return rows
        fx = Fixture(tamper=tamper)
        rc, out, err = fx.run()
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K6:", err)

    def test_a_non_finite_particle_energy_refuses(self):
        def tamper(p, rows):
            if p == "1F":
                parts, mu, lepE, pt, pz, q3, W, w = rows[2]
                rows[2] = (parts + [(321, float("nan"))], mu, lepE, pt, pz, q3, W, w)
            return rows
        fx = Fixture(tamper=tamper)
        rc, out, err = fx.run()
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K8:", err)
        self.assertFalse(out.exists())

    def test_a_non_finite_energy_on_an_excluded_particle_is_counted_not_refused(self):
        def tamper(p, rows):
            if p == "1F":
                parts, mu, lepE, pt, pz, q3, W, w = rows[2]
                rows[2] = (parts + [(2112, float("nan"))], mu, lepE, pt, pz, q3, W, w)
            return rows
        fx = Fixture(tamper=tamper)
        rc, out, err = fx.run()
        self.assertEqual(rc, 0, err)
        self.assertEqual(json.loads(out.read_text())["controls"]["K8_nonfinite_excluded_particles"], 1)

    def test_float32_energies_pass_k6_and_k7(self):
        def tamper(p, rows):
            if p == "1M":
                parts, mu, lepE, pt, pz, q3, W, w = rows[0]
                rows[0] = (parts + [(2212, 70000.0)], mu, lepE, pt, pz, q3, W, w)
                parts, mu, lepE, pt, pz, q3, W, w = rows[1]
                rows[1] = (parts + [(211, float(np.float32(139.57)))], mu, lepE, pt, pz, q3, W, w)
            return rows
        fx = Fixture(seed=13, tamper=tamper, e_dtype=np.float32)
        rc, out, err = fx.run()
        self.assertEqual(rc, 0, err)
        c = json.loads(out.read_text())["controls"]
        self.assertEqual(c["fs_E_dtype"], "float32")
        self.assertGreater(c["K7_v2_vs_particles_maxabs_GeV"], 1e-6)   # r1's 1e-6 would have refused healthy data
        self.assertTrue(c["K7_pass"])

    def test_a_zero_denominator_gives_null_readings(self):
        m = load()
        q = m.quotient(1.0, 0.0, 0.5, 0.0, 1.0)
        self.assertEqual((q["ratio"], q["pct"], q["mc_stat_pct"]), (None, None, None))
        self.assertEqual(m.quotient(2.0, 4.0, 1.0, 1.0, 2.0)["ratio"], 0.5)

    def test_a_file_changed_between_stat_and_open_refuses(self):
        fx = Fixture()
        m = load()
        real = os.fstat

        class St:
            def __init__(self, s):
                for k in ("st_dev", "st_size", "st_mtime_ns", "st_ctime_ns", "st_atime_ns"):
                    setattr(self, k, getattr(s, k))
                self.st_ino = s.st_ino + 1
        with mock.patch.object(m.os, "fstat", lambda fd: St(real(fd))):
            rc, out, err = fx.run(m=m)
        self.assertEqual(rc, 3)
        self.assertIn("changed between stat and open", err)

    def test_a_metadata_only_ctime_change_does_not_refuse(self):
        fx = Fixture()
        m = load()
        real = os.fstat

        class St:
            def __init__(self, s):
                for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_atime_ns"):
                    setattr(self, k, getattr(s, k))
                self.st_ctime_ns = s.st_ctime_ns + 1000      # a chmod or chgrp: bytes and mtime unchanged
        with mock.patch.object(m.os, "fstat", lambda fd: St(real(fd))):
            rc, out, err = fx.run(m=m)
        self.assertEqual(rc, 0, err)

    def test_an_output_failure_refuses_and_leaves_nothing(self):
        fx = Fixture()
        m = load()

        def boom(*a, **k):
            raise OSError(28, "No space left on device")
        with mock.patch.object(m.os, "replace", boom):
            rc, out, err = fx.run(m=m)
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: output: OSError", err)
        self.assertFalse(out.exists())
        self.assertFalse(out.with_name(out.name + ".partial").exists())
        m = load()
        real = m.gate_ratio
        with mock.patch.object(m, "gate_ratio", lambda *a: dict(real(*a), ratio=float("nan"))):
            rc, out, err = fx.run(m=m, out_name="nan.json")
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: output: ValueError", err)
        self.assertFalse(out.exists())

    def test_a_changed_path_identity_alone_stops(self):
        fx = Fixture()
        m = load()
        real = os.stat
        calls = {"n": 0}

        class St:
            def __init__(self, s):
                for k in ("st_dev", "st_size", "st_mtime_ns", "st_ctime_ns", "st_atime_ns"):
                    setattr(self, k, getattr(s, k))
                self.st_ino = s.st_ino + 1

        def fake(path, *a, **k):
            s = real(path, *a, **k)
            if str(path).endswith("s1_1E.npz"):
                calls["n"] += 1
                return St(s) if calls["n"] == 2 else s
            return s
        with mock.patch.object(m.os, "stat", fake):
            rc, out, err = fx.run(m=m)
        self.assertEqual(rc, 4, err)
        self.assertIn("atime/identity changed", err)
        self.assertFalse(out.exists())

    def test_an_unreadable_member_refuses_without_a_traceback(self):
        fx = Fixture()
        z = dict(np.load(fx.dir / "s1_1L.npz"))
        del z["w_truth_raw"]
        np.savez(fx.dir / "s1_1L.npz", **z)
        fx.pins["1L"] = (hashlib.sha256((fx.dir / "s1_1L.npz").read_bytes()).hexdigest(), *fx.pins["1L"][1:])
        rc, out, err = fx.run()
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: KeyError", err)
        self.assertFalse(out.exists())

    def test_a_file_changed_while_read_refuses(self):
        fx = Fixture()
        m = load()
        real = os.fstat
        calls = {"n": 0}

        class St:
            def __init__(self, s):
                for k in ("st_dev", "st_size", "st_mtime_ns", "st_ctime_ns", "st_atime_ns"):
                    setattr(self, k, getattr(s, k))
                self.st_ino = s.st_ino + 1

        def fake(fd):
            calls["n"] += 1
            s = real(fd)
            return St(s) if calls["n"] == 2 else s     # the first dump's second fstat: after the load
        with mock.patch.object(m.os, "fstat", fake):
            rc, out, err = fx.run(m=m)
        self.assertEqual(rc, 3)
        self.assertIn("changed while it was read", err)

    def test_step0_mismatch_beyond_tolerance_refuses(self):
        fx = Fixture()

        def bad(m):
            m.STEP0 = dict(m.STEP0)
            m.STEP0["ebins_all_rel_change"] = list(m.STEP0["ebins_all_rel_change"])
            m.STEP0["ebins_all_rel_change"][2] += 3e-6
        rc, out, err = fx.run(extra_patch=bad)
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K5 failed", err)

        def bad_rows(m):
            m.STEP0 = dict(m.STEP0, rows_kept=m.STEP0["rows_kept"] + 1)
        rc, out, err = fx.run(extra_patch=bad_rows, out_name="o2.json")
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K5 failed", err)

        def bad_w(m):
            m.STEP0 = dict(m.STEP0, sum_w=m.STEP0["sum_w"] * (1 + 1e-8))
        rc, out, err = fx.run(extra_patch=bad_w, out_name="o3.json")
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K5 failed", err)

        def bad_np(m):
            m.STEP0 = dict(m.STEP0, npip_mean_w=m.STEP0["npip_mean_w"] * (1 + 1e-8))
        rc, out, err = fx.run(extra_patch=bad_np, out_name="o4.json")
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K5 failed", err)

        def nan_bin(m):
            m.STEP0 = dict(m.STEP0)
            m.STEP0["ebins_all_rel_change"] = list(m.STEP0["ebins_all_rel_change"])
            m.STEP0["ebins_all_rel_change"][0] = float("nan")
        rc, out, err = fx.run(extra_patch=nan_bin, out_name="o5.json")
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K5 failed", err)

        def nan_late_bin(m):                              # a NaN after a finite bin: max() skipped this one
            m.STEP0 = dict(m.STEP0)
            m.STEP0["ebins_all_rel_change"] = list(m.STEP0["ebins_all_rel_change"])
            m.STEP0["ebins_all_rel_change"][3] = float("nan")
        rc, out, err = fx.run(extra_patch=nan_late_bin, out_name="o6.json")
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K5 failed", err)

        def short(m):                                     # six pinned bins against seven computed
            m.STEP0 = dict(m.STEP0, ebins_all_rel_change=list(m.STEP0["ebins_all_rel_change"])[:6])
        rc, out, err = fx.run(extra_patch=short, out_name="o7.json")
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K5 failed", err)

    def test_existing_output_and_bad_usage_refuse(self):
        fx = Fixture()
        out = Path(fx.tmp.name) / "out.json"
        out.write_text("x")
        rc, _, err = fx.run()
        self.assertEqual(rc, 2)
        self.assertEqual(out.read_text(), "x")
        rc, _, _ = fx.run(out_name="n.json", flags=("--allow-atime", "--fast"))
        self.assertEqual(rc, 2)

    def test_inputs_are_opened_with_o_noatime_where_it_exists(self):
        m = load()
        seen = []
        real_open = os.open
        flag = 0o1000000                                  # Linux's O_NOATIME value
        def rec(path, flags, *a):
            seen.append(flags)
            return real_open(path, flags & ~flag, *a)
        fx = Fixture()
        with mock.patch.object(m.os, "O_NOATIME", flag, create=True), mock.patch.object(m.os, "open", rec):
            rc, out, err = fx.run(m=m, flags=())
        self.assertEqual(rc, 0, err)
        self.assertEqual(len(seen), 12)                   # each dump once: hashed and loaded on one descriptor
        self.assertTrue(all(f & flag and not f & (os.O_WRONLY | os.O_RDWR) for f in seen))

    @unittest.skipIf(hasattr(os, "O_NOATIME"), "this platform has O_NOATIME")
    def test_without_noatime_the_script_refuses_unless_told_it_is_a_test(self):
        fx = Fixture()
        rc, out, err = fx.run(flags=())
        self.assertEqual(rc, 3)
        self.assertIn("O_NOATIME", err)

    def test_a_changed_atime_stops(self):
        fx = Fixture()
        m = load()
        real = os.stat
        calls = {"n": 0}

        class St:
            def __init__(self, s, bump):
                for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"):
                    setattr(self, k, getattr(s, k))
                self.st_atime_ns = s.st_atime_ns + (1 if bump else 0)

        def fake(path, *a, **k):
            s = real(path, *a, **k)
            if str(path).endswith("s1_1E.npz"):
                calls["n"] += 1
                return St(s, calls["n"] == 2)
            return s
        with mock.patch.object(m.os, "stat", fake):
            rc, out, err = fx.run(m=m)
        self.assertEqual(rc, 4)
        self.assertFalse(out.exists())

    def test_a_refusal_still_reports_a_changed_atime(self):
        fx = Fixture()
        m = load()
        real = os.stat
        calls = {"n": 0}

        class St:
            def __init__(self, s, bump):
                for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"):
                    setattr(self, k, getattr(s, k))
                self.st_atime_ns = s.st_atime_ns + (7 if bump else 0)

        def fake(path, *a, **k):
            s = real(path, *a, **k)
            if str(path).endswith("s1_1C.npz"):
                calls["n"] += 1
                return St(s, calls["n"] >= 2)
            return s

        def bad(mm):
            mm.PINS = dict(mm.PINS)
            mm.PINS["1C"] = ("0" * 64, *mm.PINS["1C"][1:])
        with mock.patch.object(m.os, "stat", fake):
            rc, out, err = fx.run(m=m, extra_patch=bad)
        self.assertEqual(rc, 3)
        self.assertIn("REFUSED: K1:", err)
        self.assertIn("ATIME CHANGED: " + str(fx.dir / "s1_1C.npz"), err)
        self.assertNotIn("s1_1D", err)                     # inputs after the refusal were never stat-ed


if __name__ == "__main__":
    unittest.main()
