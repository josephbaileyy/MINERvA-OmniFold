#!/usr/bin/env python3
"""Tests of gibuu-carbon-20270104 (local: no NERSC, no ROOT, no GiBUU; needs numpy).   python3 -B tests/test_gibuu_carbon.py [-v]

The balance runs on made-up FinalEvents.dat and PertParticles_Init files whose loss is known (including all CHANGE-2 planted tests).
The shift runs the real frozen rebuild (gencmp139-20261222's own test world: its submit script on a fake pscratch, made-up GiBUU files,
a stub ROOT) and is compared with a filling done here."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path.insert(0, str(PKG))
import balance139 as B  # noqa: E402
import shift139 as S  # noqa: E402

M_MU, M_N, M_PI, M_DELTA, M_LAM = 0.105658, 0.938, 0.13957, 1.232, 1.1157


def fmt_all_line(ens, ipart, num, pid, chg, anti, mass, e, px, py, pz, fe, w):
    return (
        f"{ens:6d}|{ipart:6d}[{num:9d}]:{pid:3d}{chg:3d}{'T' if anti else 'F':>2s} {mass:7.3f} |"
        f"{e:15.7E}{px:15.7E}{py:15.7E}{pz:15.7E}|"
        f"{0.0:11.3E}{0.0:11.3E}{0.0:11.3E}| {1.0:5.3f} {fe:9d}[{num:9d}{num:9d}] {w:11.3E}"
        f" time:{0.0:9.3f}{0.0:9.3f}{0.0:9.3f}{'F':>2s} parents:{0:4d}{0:4d}{0:4d}"
    )


def fmt_2_line(num, ens, mass, fe):
    return f"{num:10d}{ens:10d}{mass:10.4f}{0.0:10.4f}{0.0:10.4f}{fe:8d}"


def write_init_pair(init_dir, rows):
    """Write PertParticles_Init_ALL.dat and PertParticles_Init_2.dat matching GiBUU's FormatPart2 / (2I10,3F10.4,I8).

    Each item in rows: (ens, ipart, num, pid, chg, anti, mass, e_written, px, py, pz, first_event, weight).
    """
    d = Path(init_dir)
    d.mkdir(parents=True, exist_ok=True)
    hdr_all = "Ensemb| Index[   Number]: ID IQ Anti mass | momentum(0:3) | position(1:3) | ScaleCS firstEvent [event] perWeight, ...\n"
    hdr_2 = "# number,ensemble, mass,coulombPotential, offShellParameter, firstevent \n"
    with (d / B.INIT_ALL).open("w") as fa, (d / B.INIT_2).open("w") as f2:
        fa.write(hdr_all)
        f2.write(hdr_2)
        for ens, ipart, num, pid, chg, anti, mass, e, px, py, pz, fe, w in rows:
            fa.write(fmt_all_line(ens, ipart, num, pid, chg, anti, mass, e, px, py, pz, fe, w) + "\n")
            f2.write(fmt_2_line(num, ens, mass, fe) + "\n")
    return d


def made_pair(n=2000, seed=1, dis_loss=0.045, U=0.0, fermi=0.0, weights=False, heavy=1.0, struck_off=0.0, drop_struck=False,
              no_nucleon=(0.0, 0.0), kick=0.0, pairs=0.0, final_dis_shift=0.0, final_nondis_shift=0.0, init_drop_share=0.0,
              init_no_nucleon=(0.0, 0.0), include_delta_hyperon=False):
    """Build matched FinalEvents.dat array and PertParticles_Init row list with known kinematics.

    If include_delta_hyperon=True, replaces two DIS events with:
      - one primary Delta(1232) event whose FinalEvents.dat carries a -30 MeV decay-potential shift;
      - one primary Lambda(1115.7) hyperon event whose FinalEvents.dat writes Lambda with U_hyp = (2/3) * U.
    Both carry exact `dis_loss` in PertParticles_Init.
    """
    r, m = np.random.default_rng(seed), 4 * n
    prod = np.where(np.arange(m) % 2 == 1, 34, np.where(np.arange(m) % 10 == 0, 35, 2))
    dis = prod == 34
    unit = lambda: (lambda c, f: np.stack([np.sqrt(1 - c * c) * np.cos(f), np.sqrt(1 - c * c) * np.sin(f), c], 1))(r.uniform(-1, 1, m), r.uniform(0, 6.283, m))  # noqa: E731
    enu = r.uniform(2, 15, m)
    emu = enu * r.uniform(0.3, 0.8, m)
    th, ph = r.uniform(0, 0.1, m), r.uniform(0, 6.283, m)
    pmu = np.sqrt(emu ** 2 - M_MU ** 2)[:, None] * np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], 1)
    ps = fermi * r.uniform(0, 1, m)[:, None] ** (1 / 3) * unit()
    es = np.sqrt((ps ** 2).sum(1) + M_N ** 2)
    P = np.array([0, 0, 1.0]) * enu[:, None] - pmu + ps
    E = enu - emu + es + np.where(dis, 0.0, U)
    W2 = E ** 2 - (P ** 2).sum(1)
    ok = np.flatnonzero(W2 > (M_N + M_PI + 0.01) ** 2)[:n]
    assert ok.size == n
    W = np.sqrt(np.maximum(W2, 1.2))
    k = np.sqrt((W ** 2 - (M_N + M_PI) ** 2) * (W ** 2 - (M_N - M_PI) ** 2)) / (2 * W)
    kv, b = k[:, None] * unit(), P / E[:, None]
    g = E / W

    def boost(v, mass):
        e = np.sqrt((v ** 2).sum(1) + mass ** 2)
        bv = (b * v).sum(1)
        return v + ((g ** 2 / (g + 1) * bv + g * e)[:, None]) * b
    pn, ppi = boost(kv, M_N), boost(-kv, M_PI)
    w = np.where(r.uniform(size=m) < 0.5, 1.0, 3.0) if weights else np.ones(m)
    loss = dis_loss * r.uniform(0.5, 1.5, m) * np.where(w > 1, heavy, 1.0)
    epi_init = np.sqrt((ppi ** 2).sum(1) + M_PI ** 2) - np.where(dis, loss, 0) - np.where(prod == 35, 0.9, 0)
    ppi = ppi + np.where(dis, 0.031, np.where(r.uniform(size=m) < kick, 0.005, 0.0))[:, None] * np.array([1.0, 0, 0])
    en_free = np.sqrt((pn ** 2).sum(1) + M_N ** 2)
    gone_f = r.uniform(size=m) < np.where(dis, *no_nucleon)
    gone_i = r.uniform(size=m) < np.where(dis, *init_no_nucleon)
    drop_i = r.uniform(size=m) < init_drop_share
    pair = dis & (r.uniform(size=m) < pairs) & (epi_init > 2 * M_N + M_PI + 0.05)
    epi_init = epi_init - np.where(pair, 2 * M_N, 0)
    # In FinalEvents.dat, final_dis_shift mimics a decay-potential shift on DIS pions; final_nondis_shift mimics lost energy on non-DIS.
    epi_final = epi_init - np.where(dis, final_dis_shift, final_nondis_shift)
    # Note: for PertParticles_Init, give the exact mass corresponding to the 4-momentum (using M_PI for non-DIS, effective m for DIS).
    m_pi_eff = np.sqrt(np.maximum(epi_init ** 2 - (ppi ** 2).sum(1), M_PI ** 2))
    # If dis_loss > 0 lowers epi_init below sqrt(p^2 + m_pi^2), represent loss in momentum/energy cleanly:
    # keep mass = M_PI and adjust pz? Better: store free energy shift directly via a slightly smaller pion |p| at fixed M_PI.
    rows, init_rows = [], []
    num_ctr = 1
    dis_seen = [int(idx) for idx in ok if dis[idx] and (enu[idx] + es[idx] - emu[idx] - np.sqrt((pn[idx] ** 2).sum() + M_DELTA ** 2) - dis_loss > M_PI + 0.2)]
    delta_idx = dis_seen[0] if (include_delta_hyperon and len(dis_seen) >= 2) else -1
    hyp_idx = dis_seen[1] if (include_delta_hyperon and len(dis_seen) >= 2) else -1
    for i in ok:
        end = [0, prod[i], enu[i]]
        rows.append([1, i, 902, -1, w[i], 0, 0, 0, emu[i], *pmu[i], *end])
        if i == delta_idx:
            # Primary Delta(1232) + pi in PertParticles_Init with exact `dis_loss`; FinalEvents.dat holds daughter N + pi shifted by -30 MeV in L!
            pd = pn[i]
            ed_free = float(np.sqrt((pd ** 2).sum() + M_DELTA ** 2))
            en_d = float(np.sqrt((pd ** 2).sum() + M_N ** 2))
            e_pi_d = enu[i] + es[i] - emu[i] - ed_free - dis_loss
            e_pi_f = enu[i] + es[i] - emu[i] - en_d - dis_loss + 0.030
            p_pi_mag = np.sqrt(max(e_pi_d ** 2 - M_PI ** 2, 0.0))
            p_pi_d = np.array([p_pi_mag, 0.0, 0.0])
            rows.append([1, i, 101, 1, w[i], 0, 0, 0, e_pi_f, *p_pi_d, 1_000_002, prod[i], enu[i]])
            rows.append([1, i, 1, 1, w[i], 0, 0, 0, en_d + U, *pd, 1_000_002, prod[i], enu[i]])
            if not drop_struck or i != ok[7]:
                rows.append([1, i, 1, 1, 0.0, 0, 0, 0, es[i] + struck_off, *ps[i], *end])
            # Write PertParticles_Init with IN-MEDIUM energy (ed_free + U) to prove balance139 ignores col E and uses sqrt(p^2 + m^2)!
            init_rows.append((1, 1, num_ctr, 2, 1, False, M_DELTA, ed_free + U, float(pd[0]), float(pd[1]), float(pd[2]), int(i), float(w[i])))
            num_ctr += 1
            init_rows.append((1, 2, num_ctr, 101, 1, False, M_PI, e_pi_d, float(p_pi_d[0]), float(p_pi_d[1]), float(p_pi_d[2]), int(i), float(w[i])))
            num_ctr += 1
            continue
        if i == hyp_idx:
            # Primary Lambda(1115.7) hyperon + pi: FinalEvents.dat writes Lambda with U_hyp = (2/3) * U; PertParticles_Init gives exact free energy!
            pl = pn[i]
            el_free = float(np.sqrt((pl ** 2).sum() + M_LAM ** 2))
            u_hyp = (2.0 / 3.0) * U
            e_pi_l = enu[i] + es[i] - emu[i] - el_free - dis_loss
            p_pi_mag = np.sqrt(max(e_pi_l ** 2 - M_PI ** 2, 0.0))
            p_pi_l = np.array([p_pi_mag, 0.0, 0.0])
            rows.append([1, i, 101, 1, w[i], 0, 0, 0, e_pi_l, *p_pi_l, *end])
            rows.append([1, i, 32, 0, w[i], 0, 0, 0, el_free + u_hyp, *pl, *end])
            if not drop_struck or i != ok[7]:
                rows.append([1, i, 1, 1, 0.0, 0, 0, 0, es[i] + struck_off, *ps[i], *end])
            init_rows.append((1, 1, num_ctr, 32, 0, False, M_LAM, el_free + u_hyp, float(pl[0]), float(pl[1]), float(pl[2]), int(i), float(w[i])))
            num_ctr += 1
            init_rows.append((1, 2, num_ctr, 101, 1, False, M_PI, e_pi_l, float(p_pi_l[0]), float(p_pi_l[1]), float(p_pi_l[2]), int(i), float(w[i])))
            num_ctr += 1
            continue
        # Regular event: put pion on-shell in PertParticles_Init at exact energy epi_init (adjusting |p_pi| slightly if needed).
        p_raw = ppi[i]
        p_raw_mag = float(np.sqrt((p_raw ** 2).sum()))
        if dis[i]:
            p_want = float(np.sqrt(max(epi_init[i] ** 2 - M_PI ** 2, 0.0)))
            p_pi_init = p_raw * (p_want / p_raw_mag) if p_raw_mag > 0 else p_raw
            m_pi_init = M_PI
        else:
            p_pi_init = p_raw
            m_pi_init = float(m_pi_eff[i]) if prod[i] == 35 else M_PI
            # For non-DIS (prod==2), epi_init == sqrt(p_raw^2 + M_PI^2) unless kick>0.
            if prod[i] == 2:
                e_want = enu[i] + es[i] - emu[i] - en_free[i]
                p_pi_init = p_raw
                m_pi_init = M_PI
                epi_init[i] = float(np.sqrt((p_raw ** 2).sum() + M_PI ** 2))
                epi_final[i] = epi_init[i] - final_nondis_shift
        rows.append([1, i, 101, 1, w[i], 0, 0, 0, epi_final[i], *p_pi_init, *end])
        if not gone_f[i]:
            rows.append([1, i, 1, 1, w[i], 0, 0, 0, en_free[i] + U, *pn[i], *end])
        if pair[i]:
            rows += [[1, i, 1, q, w[i], 0, 0, 0, M_N + U, 0, 0, 0, *end] for q in (1, -1)]
        if not drop_struck or i != ok[7]:
            rows.append([1, i, 1, 1, 0.0, 0, 0, 0, es[i] + struck_off, *ps[i], *end])
        if not drop_i[i]:
            # Write PertParticles_Init with in-medium energy on nucleons (en_free + U) to confirm L_init ignores col E.
            init_rows.append((1, 1, num_ctr, 101, 1, False, m_pi_init, float(epi_init[i]), float(p_pi_init[0]), float(p_pi_init[1]), float(p_pi_init[2]), int(i), float(w[i])))
            num_ctr += 1
            if not gone_i[i]:
                init_rows.append((1, 2, num_ctr, 1, 1, False, M_N, float(en_free[i] + U), float(pn[i][0]), float(pn[i][1]), float(pn[i][2]), int(i), float(w[i])))
                num_ctr += 1
            if pair[i]:
                for q in (1, -1):
                    init_rows.append((1, 3, num_ctr, 1, q, q < 0, M_N, float(M_N + U), 0.0, 0.0, 0.0, int(i), float(w[i])))
                    num_ctr += 1
    return np.array(rows, float), init_rows


def made(**kw):
    """Backward-compatible helper returning only FinalEvents.dat rows (used by test_package.py)."""
    return made_pair(**kw)[0]


IN_CARBON = dict(U=-0.050, fermi=0.2)


def world_with_init(tmp, c={}, h={}, old={}):
    """Eight carbon pairs, four hydrogen pairs, and the four hydrogen FinalEvents again with old settings."""
    tmp = Path(tmp)
    c_ev, c_in, h_ev, h_in, o_ev = [], [], [], [], []
    for i in range(8):
        ev, ir = made_pair(seed=10 + i, **{**IN_CARBON, **c})
        c_ev.append(ev)
        c_in.append(write_init_pair(tmp / f"c{i}", ir))
    for i in range(4):
        ev, ir = made_pair(seed=30 + i, **h)
        h_ev.append(ev)
        h_in.append(write_init_pair(tmp / f"h{i}", ir))
        ev_o, _ = made_pair(**{"seed": 30 + i, **h, **old})
        o_ev.append(ev_o)
    return c_ev, c_in, h_ev, h_in, o_ev


class Balance(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.tmp = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def _w(self, c={}, h={}, old={}):
        return world_with_init(self.tmp / f"w_{np.random.randint(10**9)}", c, h, old)

    def test_finds_the_loss_put_in_although_the_potential_is_in_the_written_energies(self):
        res, los = B.run(*self._w())
        self.assertTrue(res["controls_pass"] and res["carbon_usable"], (res["controls"], res["carbon_controls"]))
        self.assertEqual(res["question1"]["answer"], "YES")
        self.assertAlmostEqual(res["question1"]["D_MeV"], 45, delta=2)
        self.assertAlmostEqual(1000 * np.median(los["C12_loss"]), 45, delta=2)
        self.assertAlmostEqual(1000 * np.median(los["H_loss"]), 45, delta=2)
        self.assertAlmostEqual(res["C12"]["written_minus_free_energy_of_final_nucleons_MeV_q16_50_84"][1], -50, delta=0.01)
        self.assertAlmostEqual(res["C12"]["L_other_MeV_q16_50_84"][1], 50, delta=1)

    def test_planted_1_init_parser_and_row_mismatch(self):
        d = write_init_pair(self.tmp / "parse", [
            (1, 1, 7, 1, 1, False, 0.9380, 1.0, -1.2345678, -2.3456789, 3.4567890, 42, 0.5),
            (1, 2, 8, 101, -1, False, 0.1396, 0.5, 0.1234567, -0.2345678, -0.3456789, 42, 0.5),
            (1, 3, 9, 32, 0, False, 1.1157, 1.2, 0.2, 0.3, -0.4, 43, 1.0),
        ])
        got = B.read_init(d)
        self.assertEqual(got["first_event"].tolist(), [42, 43])
        self.assertEqual(got["baryons"].tolist(), [1, 1])
        want_e42 = np.sqrt((-1.2345678) ** 2 + (-2.3456789) ** 2 + 3.4567890 ** 2 + 0.9380 ** 2) + np.sqrt(
            0.1234567 ** 2 + (-0.2345678) ** 2 + (-0.3456789) ** 2 + 0.1396 ** 2
        )
        self.assertAlmostEqual(got["e_free"][0], want_e42, places=6)
        # Row mismatch in _2.dat must raise ControlFailed
        bad_2 = (d / B.INIT_2).read_text().replace(fmt_2_line(8, 1, 0.1396, 42), fmt_2_line(8, 1, 0.1396, 99))
        (d / B.INIT_2).write_text(bad_2)
        with self.assertRaises(B.ControlFailed):
            B.read_init(d)

    def test_planted_2_missing_or_empty_init_fails(self):
        c_ev, c_in, h_ev, h_in, o_ev = self._w()
        missing = self.tmp / "does_not_exist"
        with self.assertRaises(B.ControlFailed):
            B.run(c_ev, [missing, *c_in[1:]], h_ev, h_in, o_ev)
        empty_d = self.tmp / "empty_init"
        empty_d.mkdir()
        (empty_d / B.INIT_ALL).write_text("")
        (empty_d / B.INIT_2).write_text("")
        with self.assertRaises(B.ControlFailed):
            B.run(c_ev, c_in, h_ev, [empty_d, *h_in[1:]], o_ev)

    def test_planted_3_hydrogen_init_controls(self):
        # H L_init DIS median off by > 5 MeV fails
        res, _ = B.run(*self._w(h=dict(dis_loss=0.052)))
        self.assertFalse(res["controls_pass"])
        self.assertFalse(res["controls"]["hydrogen DIS median L_init loss is 45 +- 5 MeV"])
        self.assertIn("51.", res["control_details"]["hydrogen DIS median L_init loss is 45 +- 5 MeV"])
        # |median(L_init) - median(L_final)| = 3 MeV on H DIS fails
        res, _ = B.run(*self._w(h=dict(final_dis_shift=-0.003)))
        self.assertFalse(res["controls_pass"])
        self.assertFalse(res["controls"]["hydrogen DIS median L_init and L_final agree within 2 MeV"])
        self.assertRegex(res["control_details"]["hydrogen DIS median L_init and L_final agree within 2 MeV"], r"diff=\+(2\.99|3\.00)\d* MeV")
        # H non-DIS |L_init - L_final| > 1 MeV in > 1% fails
        res, _ = B.run(*self._w(h=dict(final_nondis_shift=0.003)))
        self.assertFalse(res["controls_pass"])
        self.assertFalse(res["controls"]["hydrogen non-DIS events balance"])

    def test_planted_4_paired_hydrogen_settings_rule(self):
        # Exact zero error: d == 0 passes, d != 0 fails
        k = np.array([101, 102, 103])
        w = np.array([1.0, 2.0, 3.0])
        mk = lambda keys, ws: {"ev_key": keys, "w": ws, "prod": np.full(keys.size, 34)}  # noqa: E731
        self.assertTrue(B._paired_channel_stats([mk(k, w)], [mk(k, w)], 34, 34)["pass"])
        self.assertEqual(B._paired_channel_stats([mk(k, w)], [mk(k, w)], 34, 34)["error"], 0.0)
        # Small 1% shift across matched events: unpaired error hides it, paired rule catches it!
        rng = np.random.default_rng(7)
        ks = np.arange(1000, dtype=np.int64)
        ws = rng.uniform(0.5, 1.5, size=ks.size)
        new_t = [mk(ks, ws * 1.01) for _ in range(4)]
        old_t = [mk(ks, ws) for _ in range(4)]
        st = B._paired_channel_stats(new_t, old_t, 34, 34)
        self.assertFalse(st["pass"])
        unpaired_err = np.sqrt(sum((a["w"] ** 2).sum() + (b["w"] ** 2).sum() for a, b in zip(new_t, old_t)))
        self.assertLess(abs(st["difference"]), 3.0 * unpaired_err)
        self.assertGreater(abs(st["difference"]), 3.0 * st["error"])

    def test_planted_5_carbon_init_recovers_loss_with_delta_and_hyperon(self):
        # FinalEvents.dat has a large -40 MeV decay-potential shift on ALL DIS events, plus a Delta(1232) (-30 MeV shift)
        # and a Lambda(1115.7) hyperon (U_hyp = (2/3) * (-50 MeV) = -33.3 MeV). L_init must recover the exact 45 MeV!
        c_ev, c_in, h_ev, h_in, o_ev = self._w(c=dict(final_dis_shift=-0.040, include_delta_hyperon=True))
        res, los = B.run(c_ev, c_in, h_ev, h_in, o_ev)
        self.assertTrue(res["controls_pass"] and res["carbon_usable"], (res["controls"], res["carbon_controls"]))
        self.assertEqual(res["question1"]["answer"], "YES")
        self.assertAlmostEqual(res["question1"]["D_MeV"], 45.0, delta=2.0)
        # FinalEvents.dat median is biased down to ~5 MeV (would falsely look like NO without PertParticles_Init!)
        self.assertLess(res["C12"]["L_DIS_MeV_unweighted_median"], 10.0)
        # Check the Delta and Lambda events individually in task 0 (find them by their markers: history=1_000_002 and ID=32):
        ev0 = B.events_with_init(c_ev[0], B.read_init(c_in[0]))
        delta_id = int(c_ev[0][c_ev[0][:, 12] == 1_000_002, 1][0])
        lam_id = int(c_ev[0][c_ev[0][:, 2] == 32, 1][0])
        delta_mask = ev0["ev_id"] == delta_id
        lam_mask = ev0["ev_id"] == lam_id
        self.assertAlmostEqual(1000.0 * float(ev0["L_init"][delta_mask][0]), 45.0, delta=0.5)
        self.assertAlmostEqual(1000.0 * float(ev0["L"][delta_mask][0]), 15.0, delta=0.5)          # biased by -30 MeV
        self.assertAlmostEqual(1000.0 * float(ev0["L_init"][lam_mask][0]), 45.0, delta=0.5)
        self.assertAlmostEqual(1000.0 * float(ev0["L"][lam_mask][0]), 45.0 + 33.3, delta=0.5)     # biased by -U_hyp

    def test_no_loss_on_carbon_reads_no(self):
        self.assertEqual(B.run(*self._w(dict(dis_loss=0.0)))[0]["question1"]["answer"], "NO")

    def test_the_answer_always_says_what_is_not_measured(self):
        for kw in ({}, dict(dis_loss=0.0), dict(kick=0.02)):
            q = B.run(*self._w(kw))[0]["question1"]
            self.assertTrue(q["sentence"].endswith(" " + B.REMAINS), q)
        self.assertIn("way out of the nucleus", B.REMAINS)

    def test_the_old_output_settings_on_hydrogen(self):
        name = "the changed output settings leave hydrogen's cross sections and DIS loss alone"
        res, _ = B.run(*self._w())
        self.assertEqual(res["settings"]["events_new_old_shared"], [8000] * 3)
        self.assertTrue(res["controls"][name])
        c_ev, c_in, h_ev, h_in, _ = self._w()
        new = [made(seed=77 + i) for i in range(4)]
        res, _ = B.run(c_ev, c_in, h_ev, h_in, new)
        self.assertEqual(res["settings"]["events_new_old_shared"], [8000, 8000, 0])
        res2, _ = B.run(c_ev, c_in, h_ev, h_in, [h_ev[0], *new[1:]])
        self.assertEqual(res2["settings"]["events_new_old_shared"], [8000, 8000, 2000])
        self.assertTrue(res["controls"][name], res["settings"])
        for old in (dict(n=1700), dict(dis_loss=0.042)):
            res, _ = B.run(*self._w(old=old))
            self.assertEqual([k for k, v in res["controls"].items() if not v], [name], res["settings"])
        c_ev, c_in, h_ev, h_in, o_ev = self._w()
        res, _ = B.run(c_ev, c_in, h_ev, h_in, [x[x[:, 13] != 2] for x in o_ev])
        self.assertEqual([k for k, v in res["controls"].items() if not v], [name], res["settings"])

    def test_the_error_of_a_median(self):
        r = np.random.default_rng(5)
        many = [np.median(r.exponential(65, 9000)) for _ in range(400)]
        got = np.mean([B.median_error(r.exponential(65, 9000)) for _ in range(50)])
        self.assertAlmostEqual(got / np.std(many), 1, delta=0.12)
        self.assertAlmostEqual(got, 0.69, delta=0.05)

    def test_question1_limits(self):
        for d, want in (([10.0] * 8, "YES"), ([9.99] * 8, "NO"), ([20, 0] * 4, "NOT SETTLED"), ([14, 6] * 4, "YES"), ([18, 4] * 4, "NOT SETTLED"),
                        ([9, 5] * 4, "NO"), ([-30.0] * 8, "NO"), ([9, -3] * 4, "NOT SETTLED")):
            self.assertEqual(B.question1(d)["answer"], want, d)

    def test_the_weighted_median_decides_and_the_other_is_written_too(self):
        res, _ = B.run(*self._w(dict(weights=True, heavy=3.0)))
        x = res["C12"]
        self.assertGreater(x["L_init_DIS_MeV_weighted_median"], x["L_init_DIS_MeV_unweighted_median"] + 10)
        self.assertAlmostEqual(res["question1"]["D_MeV"], x["L_init_DIS_MeV_weighted_median"], delta=5)
        self.assertEqual(B.median(np.array([3.0, 1.0, 2.0]), np.array([5.0, 1.0, 1.0])), 3.0)

    def test_each_control_can_fail_and_prints_numbers(self):
        for c, h, name in (
            (dict(), dict(dis_loss=0.051), "45"),
            (dict(), dict(dis_loss=0.039), "45"),
            (dict(), dict(U=-0.002), "balance"),
            (dict(drop_struck=True), dict(), "one struck"),
            (dict(), dict(drop_struck=True), "one struck"),
            (dict(struck_off=-0.0002), dict(), "energy is free"),
            (dict(), dict(struck_off=0.0002), "energy is free"),
            (dict(init_drop_share=0.02), dict(), "match PertParticles_Init"),
        ):
            res, _ = B.run(*self._w(c, h))
            self.assertFalse(res["controls_pass"])
            fails = [k for k, v in res["controls"].items() if not v]
            both = [True] * (2 if "init_drop_share" in c else 1)               # a loss of both kinds fails for all events and for DIS alone
            self.assertEqual([name in k for k in fails], both, (name, res["controls"]))
            detail_lines = B._format_fail_details(res["controls"], res["control_details"])
            self.assertTrue(any("CONTROL FAIL:" in ln and any(ch.isdigit() for ch in ln) for ln in detail_lines), detail_lines)

    def few_dis(self, tasks, seed, lost, **kw):
        """10,000 events without 2p2h, 200 of them DIS; `lost` of the DIS events have no row in PertParticles_Init."""
        ev, init, n = [], [], 10_000 // tasks
        for i in range(tasks):
            d, rows = made_pair(n=3 * n, seed=seed + i, **kw)
            mu = d[d[:, 2] == 902]
            dis, other = mu[mu[:, 13] == 34][:200 // tasks, 1], mu[mu[:, 13] == 2][:n - 200 // tasks, 1]
            gone = set(dis[:lost * (i + 1) // tasks - lost * i // tasks])
            keep = {*dis, *other}
            self.assertEqual(len(keep), n)
            ev.append(d[np.isin(d[:, 1], list(keep))])
            init.append(write_init_pair(self.tmp / f"few{seed}-{lost}-{i}", [r for r in rows if r[11] in keep and r[11] not in gone]))
        return ev, init

    def test_dis_events_alone_must_match_too(self):
        """Half of the DIS events unmatched is 1% of all: the control over all events passes, the one over DIS events stops (ens-build, 2026-12-29)."""
        every, dis = (f"at least 99% of {x} events match PertParticles_Init" for x in ("non-2p2h", "DIS"))
        c, h, _ = self.few_dis(8, 10, 0, **IN_CARBON), self.few_dis(4, 30, 0), None
        res, _ = B.run(*c, *h, h[0])
        self.assertTrue(res["controls_pass"], res["control_details"])
        for bad in ((*self.few_dis(8, 10, 100, **IN_CARBON), *h, h[0]), (*c, *self.few_dis(4, 30, 100), h[0])):
            res, _ = B.run(*bad)
            self.assertEqual([k for k, v in res["controls"].items() if not v], [dis], res["control_details"])
            self.assertTrue(res["controls"][every])
            self.assertIn("=0.500000", res["control_details"][dis])

    def test_a_no_shows_how_close_it_is(self):
        q = B.question1([14.5, 4.5] * 4)
        self.assertEqual((q["answer"], round(q["D_MeV"], 1), round(q["error_MeV"], 1)), ("NO", 9.5, 1.9))
        self.assertIn("(median, 9.5 +- 1.9 MeV)", q["sentence"])

    def test_each_carbon_control_can_fail_alone(self):
        for bad, good, name in (
            (dict(kick=0.02), dict(kick=0.005), "momentum"),
            (dict(no_nucleon=(0.02, 0.0)), dict(no_nucleon=(0.005, 0.0)), "odd"),
            (dict(init_no_nucleon=(0.02, 0.0)), dict(init_no_nucleon=(0.005, 0.0)), "odd number of baryons in 99% of the DIS init"),
        ):
            res, _ = B.run(*self._w(bad))
            self.assertTrue(res["controls_pass"], res["control_details"])
            self.assertFalse(res["carbon_usable"])
            self.assertTrue(any(name in k for k, v in res["carbon_controls"].items() if not v), res["carbon_controls"])
            self.assertEqual(res["question1"]["answer"], "NOT SETTLED")
            self.assertTrue(B.run(*self._w(good))[0]["carbon_usable"], name)
        res, _ = B.run(*self._w(dict(no_nucleon=(0.0, 0.02))))
        self.assertFalse(res["carbon_controls"]["one baryon in 99% of the non-DIS events"])
        res, _ = B.run(*self._w(dict(init_no_nucleon=(0.0, 0.02))))
        self.assertFalse(res["carbon_controls"]["one baryon in 99% of the non-DIS init events"])

    def test_a_missing_nucleon_never_becomes_a_loss(self):
        res, los = B.run(*self._w(dict(no_nucleon=(0.005, 0.0), init_no_nucleon=(0.005, 0.0)), dict(no_nucleon=(0.005, 0.0), init_no_nucleon=(0.005, 0.0))))
        for t in ("C12", "H"):
            self.assertGreater(res[t]["n_DIS_nucleon_missing"], 0)
            self.assertLess(los[f"{t}_loss"].max(), 0.07)
            self.assertEqual(los[f"{t}_loss"].size, res[t]["n_DIS"] - res[t]["n_DIS_init_even_baryons"])

    def test_a_nucleon_pair_from_dis_is_no_fault(self):
        res, _ = B.run(*self._w(dict(pairs=0.2)))
        self.assertTrue(res["carbon_usable"], res["carbon_controls"])
        self.assertAlmostEqual(res["question1"]["D_MeV"], 45, delta=2)

    def test_the_share_of_negative_losses(self):
        self.assertEqual(B.run(*self._w())[0]["C12"]["negative_losses_weight_share"], 0.0)
        self.assertEqual(B.run(*self._w(dict(dis_loss=-0.02)))[0]["C12"]["negative_losses_weight_share"], 1.0)

    def test_two_nucleon_events_are_left_out(self):
        e = B.events(made())
        dis, other = B.groups(e)
        self.assertEqual(set(e["prod"][other]), {2})
        self.assertEqual(set(e["prod"][dis]), {34})


class Draw(unittest.TestCase):
    def test_a_loss_comes_from_its_own_part_and_is_never_negative(self):
        nu = np.linspace(0, 8, 8000, endpoint=False)
        loss = np.floor(nu) - 1.0                                   # part k holds only the value k - 1
        got = S.draw(nu, loss, nu, np.ones(nu.size), np.random.default_rng(1))
        self.assertTrue(np.array_equal(got, np.maximum(loss, 0)))

    def test_weights_decide_the_draw(self):
        nu, loss = np.tile(np.arange(8.0), 1000), np.repeat([1.0, 2.0], 4000)
        w = np.where(loss == 1, 1.0, 3.0)
        got = S.draw(nu, loss, nu, w, np.random.default_rng(2))
        self.assertAlmostEqual(float(np.mean(got == 2)), 0.75, delta=0.02)

    def test_too_few_measured_losses_refuse(self):
        with self.assertRaises(SystemExit):
            S.draw(np.arange(80.0), np.ones(80), np.arange(80.0), np.ones(80), np.random.default_rng(3))


ENS = PKG.parent
spec = importlib.util.spec_from_file_location("test_gencmp139", ENS / "gencmp139-20261222/tests/test_gencmp139.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
RUN = T.RUN.replace('rc = W.main(pw, nproc=2, samples="gibuu_C12")', '''sys.path.insert(0, tests)
import shift139 as S
EDIT
rc = S.main(pw, pw + "/losses.npz", nproc=2)''')
RUN = RUN[:RUN.index("if keep:")] + "np.savez(pw + '/args.npz', **{k: S.SEEN['part_args'][1][k] for k in ('eavail', 'w', 'enu', 'emu')})\nsys.exit(rc)\n"


class Shift(T.Rebuild):
    """The real rebuild and the shift on it."""
    test_gibuu_end_to_end = test_a_135_converter_refuses_even_if_pinned = test_redirect_refuses_a_path_left_at_its_135_place = None

    def ready(self, usable=True, prod=lambda row: 34 if row[1] % 2 else 2, h_loss=-0.2):
        pw, o3 = self.world()
        for f in sorted(o3.rglob("FinalEvents.dat")):
            d = np.loadtxt(f)
            d[:, 13] = [prod(row) for row in d]
            np.savetxt(f, d, fmt="%.10g")
        self.repin(pw, o3)
        self.run_it(pw, o3)
        shutil.copy(pw / "seen.npz", o3 / "gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz")
        self.repin(pw, o3)
        nu = np.linspace(0, 18, 4000)
        np.savez(pw / "losses.npz", C12_loss=np.full(4000, 0.3), C12_nu=nu, C12_w=np.ones(4000), H_loss=np.full(4000, h_loss), H_nu=nu,
                 H_w=np.ones(4000), carbon_usable=np.asarray(usable))
        return pw, o3

    def shift(self, pw, o3, edit=""):
        r = subprocess.run([sys.executable, "-B", "-c", RUN.replace("EDIT", edit), str(pw), str(o3), "real", str(PKG)], capture_output=True, text=True, timeout=300, cwd=pw)
        self.out = r.stdout[-3000:] + r.stderr[-3000:]
        return r.returncode

    def test_shift_end_to_end(self):
        pw, o3 = self.ready()
        self.assertEqual(self.shift(pw, o3), 0, self.out)
        info = json.loads((pw / "out/shift139.json").read_text())
        z = np.load(pw / "out/shift139.npz")
        self.assertTrue(info["C0_bitwise"])
        written = np.mean([np.load(p)["xsec_flat"] for p in sorted((pw / "out").glob("gibuu_C12_ana_s*.npz"))], axis=0)
        self.assertTrue(np.array_equal(z["C0_xsec"], written))
        self.assertTrue(np.array_equal(z["C2_xsec"], z["C0_xsec"]))          # hydrogen's losses are all negative here: nothing added
        self.assertFalse(np.array_equal(z["C1_xsec"], z["C0_xsec"]))
        self.assertGreater(info["n_DIS"], 0.3 * info["n_events"])
        self.assertAlmostEqual(info["cases"]["C1"]["added_MeV_median_over_DIS"], 300, places=6)
        # only E_avail moves: sums over E_avail (times its widths) are unchanged
        ax = self.axes(pw)
        shape = [len(a) - 1 for a in ax]
        w = np.diff(ax[2])[None, None, :, None, None]
        a, b = ((z[f"{c}_xsec"].reshape(shape) * w).sum(axis=2) for c in ("C0", "C1"))
        self.assertTrue(np.allclose(a, b, rtol=1e-12, atol=0))
        # and E_avail only rises: the content above every limit can't fall
        up = lambda x: np.cumsum((x.reshape(shape) * w).sum(axis=(0, 1, 3, 4))[::-1])  # noqa: E731
        self.assertTrue(np.all(up(z["C1_xsec"]) >= up(z["C0_xsec"]) * (1 - 1e-12)))

    def axes(self, pw):
        code = ("import sys,json;from unittest import mock;sys.modules['ROOT']=mock.MagicMock();"
                "sys.path[:0]=[sys.argv[1]+'/tree139/3d-unfolding/genie',sys.argv[1]+'/tree139/3d-unfolding',sys.argv[1]+'/tree139/2d-unfolding'];"
                "import gen_to_xsec5d as g;print('AX'+json.dumps([list(map(float,g.EDGES[a])) for a in g.AXES]))")
        r = subprocess.run([sys.executable, "-B", "-c", code, str(pw)], capture_output=True, text=True, timeout=60)
        self.assertIn("AX", r.stdout, r.stderr[-1500:])
        return json.loads(r.stdout.split("AX")[1])

    def test_no_dis_event_no_shift_and_no_carbon_case_when_unusable(self):
        pw, o3 = self.ready(usable=False, prod=lambda row: 2, h_loss=0.3)
        self.assertEqual(self.shift(pw, o3), 0, self.out)
        z = np.load(pw / "out/shift139.npz")
        self.assertNotIn("C1_xsec", z.files)
        self.assertTrue(np.array_equal(z["C2_xsec"], z["C0_xsec"]))

    def test_the_loss_goes_to_the_dis_events_and_to_no_other(self):
        pw, o3 = self.ready(prod=lambda row: 34 if row[14] > 9 else 2)       # DIS exactly when E_nu > 9 GeV
        self.assertEqual(self.shift(pw, o3, """seen = []
refill0 = S.refill
S.refill = lambda p, a, ea: (np.save(pw + f"/ea{len(seen)}.npy", ea), seen.append(1), refill0(p, a, ea))[2]"""), 0, self.out)
        z = np.load(pw / "args.npz")
        high = z["enu"] > 9
        self.assertTrue(0.2 < high.mean() < 0.8)
        c0, c1 = (np.load(pw / f"ea{i}.npy") - z["eavail"] for i in (0, 1))
        self.assertTrue(np.all(c0 == 0))
        self.assertTrue(np.allclose(c1, np.where(high, 0.3, 0.0), rtol=0, atol=1e-12))
        info = json.loads((pw / "out/shift139.json").read_text())
        self.assertAlmostEqual(info["DIS_weight_share"], z["w"][high].sum() / z["w"].sum(), places=12)
        self.assertEqual(info["n_DIS"], int(high.sum()))

    def test_a_changed_refill_or_a_failed_rebuild_writes_no_shift(self):
        pw, o3 = self.ready()
        self.assertEqual(self.shift(pw, o3, "old = S.refill\nS.refill = lambda p, a, ea: old(p, a, ea * (1 + 1e-3))"), 3, self.out)
        self.assertFalse((pw / "out/shift139.npz").exists())
        self.repin(pw, o3)
        np.savez(o3 / "gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz", xsec_flat=np.zeros(65856), sumw2_flat=np.zeros(65856), meta_json=np.asarray("{}"))
        self.repin(pw, o3)
        shutil.rmtree(pw / "tmp/prod")
        self.assertEqual(self.shift(pw, o3), 3, self.out)
        self.assertFalse((pw / "out/shift139.npz").exists())


del T.Rebuild, T.Case
if __name__ == "__main__":
    unittest.main()
