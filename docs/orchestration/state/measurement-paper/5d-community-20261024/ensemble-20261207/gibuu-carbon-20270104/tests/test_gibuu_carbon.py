#!/usr/bin/env python3
"""Tests of gibuu-carbon-20270104 (local: no NERSC, no ROOT, no GiBUU; needs numpy).   python3 -B tests/test_gibuu_carbon.py [-v]

The balance runs on made-up events whose loss is known. The shift runs the real frozen rebuild (gencmp139-20261222's own test
world: its submit script on a fake pscratch, made-up GiBUU files, a stub ROOT) and is compared with a filling done here."""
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

M_MU, M_N, M_PI = 0.105658, 0.938, 0.13957


def made(n=2000, seed=1, dis_loss=0.045, U=0.0, fermi=0.0, weights=False, heavy=1.0, struck_off=0.0, drop_struck=False, no_nucleon=(0.0, 0.0),
         kick=0.0, pairs=0.0):
    """GiBUU-like rows: muon, pion, nucleon, struck nucleon, with real kinematics.  U < 0 is a potential: in non-DIS events the struck nucleon
    enters with E + U but is written with E, and every final nucleon is written with E + U.  DIS starts from the free nucleon and the pion then
    loses dis_loss (times 0.5 to 1.5, and `heavy` times that in events of three times the weight) and some momentum.
    no_nucleon: the shares of DIS and of other events without their nucleon.  kick: the share of non-DIS events with 5 MeV/c too much."""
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
    epi = np.sqrt((ppi ** 2).sum(1) + M_PI ** 2) - np.where(dis, loss, 0) - np.where(prod == 35, 0.9, 0)
    ppi = ppi + np.where(dis, 0.031, np.where(r.uniform(size=m) < kick, 0.005, 0.0))[:, None] * np.array([1.0, 0, 0])
    en = np.sqrt((pn ** 2).sum(1) + M_N ** 2) + U
    gone = r.uniform(size=m) < np.where(dis, *no_nucleon)
    pair = dis & (r.uniform(size=m) < pairs)
    epi = epi - np.where(pair, 2 * M_N, 0)
    rows = []
    for i in ok:
        end = [0, prod[i], enu[i]]
        rows.append([1, i, 902, -1, w[i], 0, 0, 0, emu[i], *pmu[i], *end])
        rows.append([1, i, 101, 1, w[i], 0, 0, 0, epi[i], *ppi[i], *end])
        if not gone[i]:
            rows.append([1, i, 1, 1, w[i], 0, 0, 0, en[i], *pn[i], *end])
        if pair[i]:
            rows += [[1, i, 1, q, w[i], 0, 0, 0, M_N + U, 0, 0, 0, *end] for q in (1, -1)]
        if not drop_struck or i != ok[7]:
            rows.append([1, i, 1, 1, 0.0, 0, 0, 0, es[i] + struck_off, *ps[i], *end])
    return np.array(rows, float)


IN_CARBON = dict(U=-0.050, fermi=0.2)


def world(c={}, h={}, old={}):
    """Eight carbon files, four of hydrogen, and these four again as the old settings would write them."""
    return [made(seed=10 + i, **{**IN_CARBON, **c}) for i in range(8)], [made(seed=30 + i, **h) for i in range(4)], [made(**{"seed": 30 + i, **h, **old}) for i in range(4)]


class Balance(unittest.TestCase):
    def test_finds_the_loss_put_in_although_the_potential_is_in_the_written_energies(self):
        res, los = B.run(*world())
        self.assertTrue(res["controls_pass"] and res["carbon_usable"], (res["controls"], res["carbon_controls"]))
        self.assertEqual(res["question1"]["answer"], "YES")
        self.assertAlmostEqual(res["question1"]["D_MeV"], 45, delta=2)
        self.assertAlmostEqual(1000 * np.median(los["C12_loss"]), 45, delta=2)
        self.assertAlmostEqual(1000 * np.median(los["H_loss"]), 45, delta=2)
        self.assertAlmostEqual(res["C12"]["written_minus_free_energy_of_final_nucleons_MeV_q16_50_84"][1], -50, delta=0.01)
        # what the first version subtracted: the other events' median is the potential, not a zero point
        self.assertAlmostEqual(res["C12"]["L_other_MeV_q16_50_84"][1], 50, delta=1)

    def test_no_loss_on_carbon_reads_no(self):
        self.assertEqual(B.run(*world(dict(dis_loss=0.0)))[0]["question1"]["answer"], "NO")

    def test_the_answer_always_says_what_is_not_measured(self):
        for kw in ({}, dict(dis_loss=0.0), dict(kick=0.02)):
            q = B.run(*world(kw))[0]["question1"]
            self.assertTrue(q["sentence"].endswith(" " + B.REMAINS), q)
        self.assertIn("way out of the nucleus", B.REMAINS)

    def test_the_old_output_settings_on_hydrogen(self):
        name = "the changed output settings leave hydrogen's cross sections and DIS loss alone"
        res, _ = B.run(*world())
        self.assertEqual(res["settings"]["events_new_old_shared"], [8000] * 3)
        self.assertTrue(res["controls"][name])
        c, h, _ = world()
        new = [made(seed=77 + i) for i in range(4)]                            # other events, same physics: within the errors
        res, _ = B.run(c, h, new)
        self.assertEqual(res["settings"]["events_new_old_shared"], [8000, 8000, 0])
        res2, _ = B.run(c, h, [h[0], *new[1:]])
        self.assertEqual(res2["settings"]["events_new_old_shared"], [8000, 8000, 2000])
        self.assertTrue(res["controls"][name], res["settings"])
        for old in (dict(n=1700), dict(dis_loss=0.042)):                       # fewer events in every channel; another DIS loss
            res, _ = B.run(*world(old=old))
            self.assertEqual([k for k, v in res["controls"].items() if not v], [name], res["settings"])
        c, h, o = world()
        res, _ = B.run(c, h, [x[x[:, 13] != 2] for x in o])                                 # one channel gone
        self.assertEqual([k for k, v in res["controls"].items() if not v], [name], res["settings"])

    def test_the_error_of_a_median(self):
        r = np.random.default_rng(5)
        many = [np.median(r.exponential(65, 9000)) for _ in range(400)]
        got = np.mean([B.median_error(r.exponential(65, 9000)) for _ in range(50)])
        self.assertAlmostEqual(got / np.std(many), 1, delta=0.12)
        self.assertAlmostEqual(got, 0.69, delta=0.05)                          # the README's estimate for one task

    def test_question1_limits(self):
        for d, want in (([10.0] * 8, "YES"), ([9.99] * 8, "NO"), ([20, 0] * 4, "NOT SETTLED"), ([14, 6] * 4, "YES"), ([18, 4] * 4, "NOT SETTLED"),
                        ([9, 5] * 4, "NO"), ([-30.0] * 8, "NO"), ([9, -3] * 4, "NOT SETTLED")):
            self.assertEqual(B.question1(d)["answer"], want, d)

    def test_the_weighted_median_decides_and_the_other_is_written_too(self):
        res, _ = B.run(*world(dict(weights=True, heavy=3.0)))
        x = res["C12"]
        self.assertGreater(x["L_DIS_MeV_weighted_median"], x["L_DIS_MeV_unweighted_median"] + 10)
        self.assertAlmostEqual(res["question1"]["D_MeV"], x["L_DIS_MeV_weighted_median"], delta=5)
        self.assertEqual(B.median(np.array([3.0, 1.0, 2.0]), np.array([5.0, 1.0, 1.0])), 3.0)

    def test_each_control_can_fail(self):
        for c, h, name in ((dict(), dict(dis_loss=0.051), "45"), (dict(), dict(dis_loss=0.039), "45"), (dict(), dict(U=-0.002), "balance"),
                           (dict(drop_struck=True), dict(), "one struck"), (dict(), dict(drop_struck=True), "one struck"),
                           (dict(struck_off=-0.0002), dict(), "energy is free"), (dict(), dict(struck_off=0.0002), "energy is free")):
            res, _ = B.run(*world(c, h))
            self.assertFalse(res["controls_pass"])
            self.assertEqual([name in k for k, v in res["controls"].items() if not v], [True], (name, res["controls"]))

    def test_each_carbon_control_can_fail_alone(self):
        for bad, good, name in ((dict(kick=0.02), dict(kick=0.005), "momentum"), (dict(no_nucleon=(0.02, 0.0)), dict(no_nucleon=(0.005, 0.0)), "odd")):
            res, _ = B.run(*world(bad))
            self.assertTrue(res["controls_pass"])
            self.assertFalse(res["carbon_usable"])
            self.assertEqual([name in k for k, v in res["carbon_controls"].items() if not v], [True], res["carbon_controls"])
            self.assertEqual(res["question1"]["answer"], "NOT SETTLED")
            self.assertTrue(B.run(*world(good))[0]["carbon_usable"], name)
        res, _ = B.run(*world(dict(no_nucleon=(0.0, 0.02))))                   # a missing nucleon spoils the momentum too
        self.assertFalse(res["carbon_controls"]["one baryon in 99% of the non-DIS events"])

    def test_a_missing_nucleon_never_becomes_a_loss(self):
        res, los = B.run(*world(dict(no_nucleon=(0.005, 0.0)), dict(no_nucleon=(0.005, 0.0))))
        for t in ("C12", "H"):
            self.assertGreater(res[t]["n_DIS_nucleon_missing"], 0)
            self.assertLess(los[f"{t}_loss"].max(), 0.07)
            self.assertEqual(los[f"{t}_loss"].size, res[t]["n_DIS"] - res[t]["n_DIS_nucleon_missing"])

    def test_a_nucleon_pair_from_dis_is_no_fault(self):
        res, los = B.run(*world(dict(pairs=0.2)))
        self.assertTrue(res["carbon_usable"], res["carbon_controls"])
        self.assertAlmostEqual(res["question1"]["D_MeV"], 45, delta=2)

    def test_the_share_of_negative_losses(self):
        self.assertEqual(B.run(*world())[0]["C12"]["negative_losses_weight_share"], 0.0)
        self.assertEqual(B.run(*world(dict(dis_loss=-0.02)))[0]["C12"]["negative_losses_weight_share"], 1.0)

    def test_two_nucleon_events_are_left_out(self):
        e = B.events(made())
        dis, other = B.groups(e)
        self.assertEqual(set(e["prod"][other]), {2})
        self.assertEqual(set(e["prod"][dis]), {34})

    def test_task_numbers_and_files(self):
        c, h, old = world()
        with self.assertRaises(B.ControlFailed):
            B.run(c[:7], h, old)
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        for i, x in enumerate([*c, *h, *old]):
            np.savetxt(d / f"{i}.dat", x)
        a = [str(d / f"{i}.dat") for i in range(16)]
        self.assertEqual(B.main([str(d / "o.json"), str(d / "l.npz"), *a[:8], "--", *a[8:12], "--", *a[12:]]), 0)
        self.assertEqual(B.main([str(d / "o2.json"), str(d / "l2.npz"), *a[:7], "--", *a[8:12], "--", *a[12:]]), 3)
        self.assertFalse((d / "l2.npz").exists())
        self.assertEqual(B.main([str(d / "x")]), 2)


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
