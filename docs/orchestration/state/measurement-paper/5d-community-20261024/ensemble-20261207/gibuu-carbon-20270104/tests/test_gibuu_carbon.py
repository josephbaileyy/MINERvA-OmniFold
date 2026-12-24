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

M_MU, M_P, M_PI = 0.105658, 0.93827, 0.13957


def made(n=2000, seed=1, dis_loss=0.045, offset=0.0, width=0.0, weights=False, drop_struck=False):
    """GiBUU-like rows: struck proton at rest, muon, proton, pion. L = offset + noise, plus dis_loss for DIS."""
    r = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        enu, prod = r.uniform(2, 15), (34 if i % 2 else (35 if i % 10 == 0 else 2))
        emu = enu * r.uniform(0.3, 0.8)
        pz = np.sqrt(emu ** 2 - M_MU ** 2)
        L = offset + width * r.normal() + (dis_loss * r.uniform(0.5, 1.5) if prod == 34 else 0) + (-0.9 if prod == 35 else 0)
        epi = M_PI + 0.3 * (enu - emu)
        w = r.uniform(0.1, 3) if weights else 1.0
        rows += [[1, i, 902, -1, w, 0, 0, 0, emu, 0, 0, pz, 0, prod, enu],
                 [1, i, 101, 1, w, 0, 0, 0, epi, 0, 0, 0, 0, prod, enu],
                 [1, i, 1, 1, w, 0, 0, 0, enu + M_P - emu - epi - L, 0, 0, 0, 0, prod, enu]]
        if not drop_struck or i != 7:
            rows.append([1, i, 1, 1, 0.0, 0, 0, 0, M_P, 0, 0, 0, 0, prod, enu])
    return np.array(rows)


def world(c={}, h={}):
    return [made(seed=10 + i, **c) for i in range(8)], [made(seed=30 + i, **h) for i in range(2)]


class Balance(unittest.TestCase):
    def test_finds_the_loss_put_in_and_removes_the_binding_offset(self):
        res, los = B.run(*world(dict(offset=0.030, width=0.010)))
        self.assertTrue(res["controls_pass"], res["controls"])
        self.assertEqual(res["question1"]["answer"], "YES")
        self.assertAlmostEqual(res["question1"]["D_MeV"], 45, delta=2)
        self.assertAlmostEqual(1000 * np.median(los["C12_loss"]), 45, delta=2)
        self.assertAlmostEqual(1000 * np.median(los["H_loss"]), 45, delta=2)

    def test_no_loss_on_carbon_reads_no(self):
        self.assertEqual(B.run(*world(dict(dis_loss=0.0, offset=0.03, width=0.01)))[0]["question1"]["answer"], "NO")

    def test_question1_limits(self):
        for d, want in (([10.0] * 8, "YES"), ([9.99] * 8, "NO"), ([20, 0] * 4, "NOT SETTLED"), ([14, 6] * 4, "YES"), ([18, 4] * 4, "NOT SETTLED"),
                        ([9, 5] * 4, "NO"), ([-30.0] * 8, "NO"), ([9, -3] * 4, "NOT SETTLED")):
            self.assertEqual(B.question1(d)["answer"], want, d)

    def test_each_control_can_fail(self):
        for c, h, name in ((dict(), dict(dis_loss=0.051), "45"), (dict(), dict(dis_loss=0.039), "45"),
                           (dict(), dict(width=0.002), "balance"), (dict(drop_struck=True), dict(), "struck"), (dict(), dict(drop_struck=True), "struck")):
            res, _ = B.run(*world(c, h))
            self.assertFalse(res["controls_pass"])
            self.assertTrue(any(name in k for k, v in res["controls"].items() if not v), (name, res["controls"]))

    def test_two_nucleon_events_are_left_out(self):
        e = B.events(made())
        dis, other = B.groups(e)
        self.assertEqual(set(e["prod"][other]), {2})
        self.assertEqual(set(e["prod"][dis]), {34})

    def test_a_wide_comparison_group_gives_no_answer_for_carbon(self):
        res, los = B.run(*world(dict(width=0.025)))
        self.assertFalse(res["carbon_usable"])
        self.assertEqual(res["question1"]["answer"], "NOT SETTLED")
        self.assertTrue(res["controls_pass"])

    def test_task_numbers_and_files(self):
        c, h = world()
        with self.assertRaises(B.ControlFailed):
            B.run(c[:7], h)
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        for i, x in enumerate(c + h):
            np.savetxt(d / f"{i}.dat", x)
        a = [str(d / f"{i}.dat") for i in range(10)]
        self.assertEqual(B.main([str(d / "o.json"), str(d / "l.npz"), *a[:8], "--", *a[8:]]), 0)
        self.assertEqual(B.main([str(d / "o2.json"), str(d / "l2.npz"), *a[:7], "--", *a[8:]]), 3)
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
