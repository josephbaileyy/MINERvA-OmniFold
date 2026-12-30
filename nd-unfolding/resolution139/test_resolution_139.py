#!/usr/bin/env python3
"""Tests of resolution_139.py on made-up events. No event file is opened and no real unfolding is made; LightGBM is replaced by features139's small model.
    python3 -B test_resolution_139.py"""
import contextlib
import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "features139")]
import resolution_139 as R  # noqa: E402
import test_features_139 as T  # noqa: E402

F = R.F
E = T.E
M = (1.5 * 0.93956536 + 0.938272013) / 2.5
MU = 0.1056583745


def kinematics(p, th, q0):
    """The event loop's formulas, written plainly and in double precision."""
    e = np.sqrt(p ** 2 + MU ** 2)
    q2 = np.maximum(2 * (e + q0) * (e - p * np.cos(th)) - MU ** 2, 0)
    return p * np.sin(th), p * np.cos(th), np.sqrt(q2 + q0 ** 2), np.sqrt(np.maximum(M ** 2 + 2 * M * q0 - q2, 0))


def events(n=6000):
    r = np.random.default_rng(8)
    p0, th0, q0 = 1.3 + r.gamma(3, 1.5, n), np.clip(np.abs(r.rayleigh(.09, n)), 1e-3, .33), r.exponential(1.0, n) * r.choice([.05, 1], n)
    p, th = p0 * (1 + r.normal(0, .06, n)), np.clip(np.abs(th0 + r.normal(0, .01, n)), 1e-4, .345)
    seen = np.maximum(q0 * (1 + r.normal(0, .2, n)), 0)
    eav = q0 * .6
    gen, reco = (np.stack([a[0], a[1], b, a[2], a[3]], 1).astype("f4") for a, b in ((kinematics(p0, th0, q0), eav), (kinematics(p, th, seen), seen * .6)))
    gen[10:20, 3:] = -9999                                                       # no true q3 or W
    pr, pt = r.random(n) < .7, np.ones(n, bool)
    pr[:20] = True
    reco[~pr] = -9999
    pt[20:60], pr[20:60] = False, True                                             # reconstructed, without a true event
    gen[20:60], reco[20:60] = -9999, [.5, 4, .3, .6, 1.2]
    w = r.uniform(.5, 1.5, n)
    selected = np.histogramdd(gen[pt], bins=E, weights=w[pt])[0]
    return {"MCgen": gen, "MCreco": reco, "measured": reco[pr], "measured_weights": np.ones(pr.sum()), "pass_reco": pr, "pass_truth": pt, "w_truth": w, "w_reco": w * r.uniform(.9, 1.1, n),
            "denom_nd": selected / .6, "flux": np.full(14, 3e-4), "data_pot": 1e21, "n_nucleons": 3e30, "nedges": 5, "axes": np.array(F.AXES[2:], dtype=object), **{f"edges_{i}": e for i, e in enumerate(E)}}


def as_inputs(ev):
    return ev | {"edges": [ev[f"edges_{i}"] for i in range(5)]}


class ChangedEvents(unittest.TestCase):
    def setUp(self):
        self.d = as_inputs(events())
        m = R.used(self.d)
        self.r, self.g = self.d["MCreco"][m].astype(float), self.d["MCgen"][m].astype(float)

    def go(self, s_p, s_th):
        out, said = R.changed(self.r.astype("f4"), self.g.astype("f4"), s_p, s_th)
        return out.astype(float), said

    def test_against_the_plain_formulas(self):
        """p' and theta' by hand; q3 and W from them and the recoil energy, which is found here by bisection on q3."""
        r, g = self.r, self.g
        p, th = np.hypot(r[:, 0], r[:, 1]), np.arctan2(r[:, 0], r[:, 1])
        p0, th0 = np.hypot(g[:, 0], g[:, 1]), np.arctan2(g[:, 0], g[:, 1])
        lo, hi = np.zeros(len(p)), np.full(len(p), 200.)
        for _ in range(80):
            mid = (lo + hi) / 2
            high = kinematics(p, th, mid)[2] > r[:, 3]
            lo, hi = np.where(high, lo, mid), np.where(high, mid, hi)
        for s_p, s_th in ((.1, 0), (0, -.1), (-.1, -.1), (.004, 0), (0, .02)):
            want = kinematics(p0 + (1 + s_p) * (p - p0), np.abs(th0 + (1 + s_th) * (th - th0)), (lo + hi) / 2)
            got = self.go(s_p, s_th)[0]
            for k, x in zip((0, 1, 3), want):
                self.assertLess(np.abs(got[:, k] - x).max(), 3e-5, (s_p, s_th, k))
            self.assertLess(np.abs(got[:, 4] ** 2 - want[3] ** 2).max(), 2e-3)
            np.testing.assert_array_equal(got[:, 2], r[:, 2])                      # E_avail stays

    def test_without_a_change_every_byte_stays(self):
        out, said = R.changed(self.r.astype("f4"), self.g.astype("f4"), 0, 0)
        self.assertEqual(out.tobytes(), self.r.astype("f4").tobytes())
        self.assertLess(max(said["recalculated"][k] for k in ("pT", "pparallel", "q3")), R.TOL_LINEAR)
        self.assertLess(said["recalculated"]["W2_GeV2"], R.TOL_W2)

    def test_the_slopes(self):
        for name, (s_p, s_th) in R.RUNS.items():
            said = self.go(s_p, s_th)[1]
            self.assertLess(abs(said["slope_p"] - 1 - s_p), R.TOL_SLOPE, name)
            self.assertLess(abs(said["slope_theta"] - 1 - s_th), R.TOL_SLOPE, name)

    def test_an_angle_that_turns(self):
        g, r = np.array([[.1, 10, 0, .5, 1.]], "f4"), None
        q = kinematics(np.array([10.]), np.array([.0002]), np.array([.4]))
        r = np.array([[q[0][0], q[1][0], 0, q[2][0], q[3][0]]], "f4")
        out, said = R.changed(np.repeat(r, 2, 0), np.array([g[0], [.002, 10, 0, .5, 1]], "f4"), 0, .1)
        self.assertEqual(said["angles_turned"], 1)                                  # .01 + 1.1 (.0002 - .01) = -.00078
        self.assertAlmostEqual(out[0, 0] / 10, .00078, 5)
        self.assertGreater(out[0, 0], 0)

    def test_a_momentum_that_falls_below_zero(self):
        """True 22, measured 1.8 GeV/c: 22 - 1.1 x 20.2 = -0.22. Counted, out of the data, and the slopes stay 1 + s."""
        d = as_inputs(events())
        i = np.flatnonzero(R.used(d))[100]
        q = kinematics(np.array([1.8]), np.array([.05]), np.array([.5]))
        d["MCreco"][i] = [q[0][0], q[1][0], .3, q[2][0], q[3][0]]
        d["MCgen"][i, :2] = [22 * math.sin(.04), 22 * math.cos(.04)]
        self.assertTrue(R.inside(d["MCreco"], d["edges"])[i])
        for name, n in (("both_plus", 1), ("both_minus", 0), ("momentum_plus", 0), ("nothing", 0)):
            _, exp, _, said = R.simulated(name, d)
            self.assertEqual(said["momentum_not_positive"], n, name)
            self.assertEqual(R.wrong_events(name, said, exp, d), [], name)
            m = R.used(d)
            out = R.changed(d["MCreco"][m], d["MCgen"][m], *R.RUNS[name])[0][m[:i].sum()]
            self.assertTrue(np.isfinite(out).all())
            self.assertEqual(bool(R.inside(out[None], d["edges"])[0]), n == 0, name)
            if n:
                self.assertTrue((out[:2] == -1).all())

    def test_w_stays_at_zero_or_above(self):
        self.assertGreater((self.r[:, 4] == 0).sum(), 20)
        self.assertGreaterEqual(self.go(.1, .1)[0][:, 4].min(), 0)


class Declared(unittest.TestCase):
    def test_the_plans_table(self):
        self.assertEqual(sorted(R.RUNS.values()), sorted([(0, 0), (0, 0), (-.004, 0), (.004, 0), (0, -.02), (0, .02), (-.1, -.1), (.1, .1)]))
        for lo, hi in R.PAIRS.values():
            self.assertEqual(tuple(-x for x in R.RUNS[lo]), R.RUNS[hi])
            self.assertGreater(sum(R.RUNS[hi]), 0)


class OneRun(unittest.TestCase):
    def setUp(self):
        self.d = as_inputs(events())

    def test_only_the_simulated_data_change(self):
        base, true = F.L.closure_inputs(self.d, np.ones(len(self.d["MCgen"])))
        for name in R.RUNS:
            _, exp, t, said = R.simulated(name, self.d)
            self.assertEqual(R.wrong_events(name, said, exp, self.d), [], name)
            self.assertEqual(t.tobytes(), true.tobytes(), name)
            if name != "repeat":
                for k in ("MCgen", "MCreco", "w_truth", "w_reco", "denom_nd"):
                    self.assertIs(exp[k], self.d[k])
                self.assertEqual(name == "nothing", exp["obs"].tobytes() == base["obs"].tobytes())
        self.assertGreater(said["dropped"] + said["came_in"], 0)

    def test_the_weights_follow_their_events(self):
        """Every simulated data event keeps its own weight, by hand for one run."""
        _, exp, _, said = R.simulated("both_plus", self.d)
        m = R.used(self.d)
        new = self.d["MCreco"].copy()
        new[m] = R.changed(new[m], self.d["MCgen"][m], .1, .1)[0]
        th = np.arctan2(new[:, 0].astype(float), new[:, 1])
        k = m & (th < math.radians(20)) & np.all([(new[:, i] >= e[0]) & (new[:, i] < e[-1]) for i, e in enumerate(E)], 0)
        np.testing.assert_array_equal(exp["obs"], new[k])
        np.testing.assert_array_equal(exp["obs_counts"], self.d["w_reco"][k])

    def test_an_event_beyond_20_degrees_drops_out(self):
        d = as_inputs(events())
        i = np.flatnonzero(R.used(d))[0]
        p, th = 5., math.radians(19.9)
        q = kinematics(np.array([p]), np.array([th]), np.array([.5]))
        d["MCreco"][i] = [q[0][0], q[1][0], .3, q[2][0], q[3][0]]
        d["MCgen"][i, :2] = [p * math.sin(th - .1), p * math.cos(th - .1)]
        n = [R.simulated(x, d)[3]["dropped"] for x in ("nothing", "angle_plus")]
        self.assertEqual(n[0], 0)
        self.assertGreaterEqual(n[1], 1)
        _, exp, _, said = R.simulated("angle_plus", d)
        self.assertEqual(len(exp["obs"]), said["events"])
        self.assertLess(np.arctan2(exp["obs"][:, 0].astype(float), exp["obs"][:, 1]).max(), R.THETA_MAX)
        d["MCreco"][i, 0] *= 1.2
        with self.assertRaisesRegex(R.Stop, "beyond the angle's limit"):
            R.simulated("nothing", d)

    def test_the_repeat_moves_no_event_into_another_bin(self):
        a, b = (R.simulated(n, self.d)[1] for n in ("nothing", "repeat"))
        self.assertEqual(a["obs"].shape, b["obs"].shape)
        x = np.abs(a["obs"] - b["obs"])
        self.assertTrue(0 < x.max() < 1e-5)
        for k, e in enumerate(E):
            np.testing.assert_array_equal(np.searchsorted(e, a["obs"][:, k], "right"), np.searchsorted(e, b["obs"][:, k], "right"))

    def test_controls_notice(self):
        def words(name, change=None, said=None):
            d = as_inputs(events())
            if change:
                change(d)
            _, exp, _, s = R.simulated(name, d)
            return " ".join(R.wrong_events(name, s | (said or {}), exp, d))
        m = np.flatnonzero(R.used(self.d))[30]

        def w_wrong(d):
            d["MCreco"][m, 4] += .02
        self.assertIn("W^2", words("nothing", w_wrong))
        self.assertIn("sum of the weights", words("both_plus", said={"sum_off": 1e-6}))
        self.assertIn("slope of theta", words("angle_plus", said={"slope_theta": 1.0}))
        self.assertIn("slope of p", words("momentum_plus", said={"slope_p": 1.0}))
        self.assertIn("something changed", words("nothing", said={"dropped": 1}))


class Job(unittest.TestCase):
    setUpEvents = staticmethod(events)

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.at = Path(td.name)
        self.npz, self.out, self.start = self.at / "in.npz", self.at / "out", []
        np.savez(self.npz, **events())
        # Sec. 4.4's own control, by its own program
        for p in (mock.patch.dict(sys.modules, T.LGBM), mock.patch.object(F, "THREADS", 1), mock.patch.object(F, "SETTINGS", F.SETTINGS | {"num_threads": 1}),
                  mock.patch.object(F, "VERSIONS", {"python": sys.version.split()[0], "numpy": np.__version__, "lightgbm": "made up"}), mock.patch.object(F, "side_by_side", self.one_by_one),
                  mock.patch.object(R.os, "sched_getaffinity", lambda _: set(range(4))), mock.patch.object(F, "SHA", F.SHA | {"npz": F.L.sha256_path(self.npz)}), mock.patch.object(R, "PLAN", "plan"),
                  T.Case.fresh()):
            p.start()
            self.addCleanup(p.stop)
        c = self.at / "c"
        c.mkdir()
        with T.Case.fresh(), contextlib.redirect_stdout(io.StringIO()) as said:
            rc = F.main(["unfold", "--name", "control2", *(x for k in ("npz", "bkg", "ratio") for x in (f"--{k}", str(self.npz))), "--out", str(c)])
        self.assertEqual(rc, 0, said.getvalue())
        self.control = c / "control2.npz"
        p = mock.patch.object(R, "CONTROL", F.winj.file_sha(self.control))
        p.start()
        self.addCleanup(p.stop)

    def one_by_one(self, commands, out, cpus):
        self.start.append(list(commands))
        for label, c in commands.items():
            with open(out / f"{label}.log", "x") as log, contextlib.redirect_stdout(log), T.Case.fresh():
                if R.main(c[3:]):
                    raise R.Stop(f"failed: {label}: {(out / f'{label}.log').read_text()}")

    def go(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = R.main(["run", "--npz", str(self.npz), "--control", str(self.control), "--out", str(self.out)])
        return rc, said.getvalue()

    def test_the_whole_job_and_the_read(self):
        rc, said = self.go()
        self.assertEqual(rc, 0, said)
        self.assertEqual([len(x) for x in self.start], [8, 4, 4])
        self.assertIn("nothing", self.start[1])
        self.assertNotRegex(said.replace("Sec. 4.4", ""), r"\d\.\d")
        n = json.loads((self.out / "numbers.json").read_text())
        self.assertEqual(set(n["unfolded"]), set(R.RUNS))
        got = [F.product(self.out, x)[0] for x in ("nothing", "both_plus", "both_minus", "repeat")]
        self.assertEqual(len({x.tobytes() for x in got}), 4)
        A = self.at / "A.npz"
        cells = F.muon_bins()
        np.savez(A, cells=cells, central=np.full(205, 2.), V_with=np.eye(205) * .01, V_without=np.eye(205) * .0081)
        s = [hashlib.sha256(x.read_bytes()).hexdigest() for x in (self.out / "numbers.json", A)]
        # the small made-up sample leaves muon bins empty: fill them for the read
        n["true"] = {k: np.maximum(v, 1e-60).tolist() for k, v in n["true"].items()}
        (self.at / "n.json").write_text(json.dumps(n))
        s[0] = hashlib.sha256((self.at / "n.json").read_bytes()).hexdigest()
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = R.main(["read", "--numbers", str(self.at / "n.json"), "--expect-sha256", s[0], "--uncertainty", str(A), "--expect-uncertainty-sha256", s[1], "--out", str(self.at / "read")])
            bad = R.main(["read", "--numbers", str(self.at / "n.json"), "--expect-sha256", s[1], "--uncertainty", str(A), "--expect-uncertainty-sha256", s[1], "--out", str(self.at / "read2")])
            np.savez(self.at / "B.npz", cells=cells[::-1], central=np.full(205, 2.), V_with=np.eye(205) * .01, V_without=np.eye(205) * .0081)
            other = R.main(["read", "--numbers", str(self.at / "n.json"), "--expect-sha256", s[0], "--uncertainty", str(self.at / "B.npz"), "--expect-uncertainty-sha256", F.L.sha256_path(self.at / "B.npz"), "--out", str(self.at / "read3")])
        self.assertEqual((rc, bad, other), (0, 3, 3), said.getvalue())
        r = json.loads((self.at / "read/readout.json").read_text())                     # 0.1 / 2 = 0.05 with the scale factors, 0.09 / 2 = 0.045 without
        want = R.judge(n, np.eye(205) * .0025, np.full(205, .045), R.spectra_uncertainty())
        for k in ("X_percent", "Y_percent", "X_percent_without_the_scale_factors"):
            self.assertEqual(r["angle"][k], want["angle"][k])
        self.assertGreater(r["angle"]["X_percent_without_the_scale_factors"], r["angle"]["X_percent"])
        self.assertAlmostEqual(r["joint_205_bins"]["angle"] / want["joint_205_bins"]["angle"], 1, 9)

    def test_another_control_stops_after_the_first_four(self):
        with np.load(self.control) as z:
            other = {k: z[k] for k in z.files}
        k = int(np.argmax(other["xsec_flat"]))
        other["xsec_flat"][k] = np.nextafter(other["xsec_flat"][k], 0)           # one bin, its last digit
        self.control = self.at / "other.npz"
        np.savez(self.control, **other)
        with mock.patch.object(R, "CONTROL", F.winj.file_sha(self.control)):
            rc, said = self.go()
        self.assertEqual(rc, 3)
        self.assertIn("doesn't give the bytes", said)
        self.assertEqual(len(list(self.out.glob("*.npz"))), 4)
        self.assertFalse((self.out / "numbers.json").exists())

    def test_nothing_runs_before_the_plan_is_bound(self):
        for k, v, why in (("PLAN", None, "nothing runs"), ("CONTROL", "0" * 64, "not the declared control")):
            with mock.patch.object(R, k, v):
                rc, said = self.go()
            self.assertEqual(rc, 3)
            self.assertIn(why, said)
            self.assertFalse(self.out.exists())
        with mock.patch.object(R, "CODE", dict.fromkeys(R.CODE, "0")):
            rc, said = self.go()
        self.assertEqual((rc, self.out.exists()), (3, False))
        self.assertIn("not the declared code: nd-unfolding/features139/features_139.py", said)

    def test_a_failed_check_starts_no_unfolding(self):
        with mock.patch.object(R, "TOL_SLOPE", 0.0):
            rc, said = self.go()
        self.assertEqual((rc, len(self.start)), (3, 1), said)
        self.assertIn("a check without training failed", said)

    def test_a_product_with_other_settings(self):
        real = F.s5n_pseudo.write_product
        with mock.patch.object(F.s5n_pseudo, "write_product", lambda p, a, m: real(p, a, m | ({"s": [0, 9]} if m.get("name") == "angle_plus" else {}))):
            rc, said = self.go()
        self.assertEqual(rc, 3)
        self.assertIn("angle_plus: s", said)
        self.assertFalse((self.out / "numbers.json").exists())


class Read(unittest.TestCase):
    U = np.full(205, .05)
    S = {"eavail": np.full(7, .05), "q3": np.full(7, .05), "W": np.full(6, .05)}

    def judge(self, n, u=U, plain=U / 2, s=S):
        return R.judge(n, np.diag(u ** 2), plain, s)

    def numbers(self, **half):
        """Made-up results: +-half of each pair around the truth, in every bin."""
        true = {"muon205": np.full(205, 2.), "eavail": np.ones(7), "q3": np.ones(7), "W": np.ones(6)}
        got = {n: {k: v.copy() for k, v in true.items()} for n in R.RUNS}
        for p, x in half.items():
            for n, s in ((("repeat", 2),) if p == "repeat" else zip(R.PAIRS[p], (-1, 1))):
                for k in got[n]:
                    got[n][k] *= 1 + s * (x if k == "muon205" else np.max(x))
        return {"plan_sha256": "plan", "cells": F.muon_bins().tolist(), "checks": {}, "true": true, "unfolded": got}

    def test_half_the_difference(self):
        r = self.judge(self.numbers(momentum=.003, angle=.004, both=.02, repeat=.001))
        for p, x in (("momentum", .003), ("angle", .004), ("both", .02), ("repeat", .001)):
            self.assertAlmostEqual(r["half_difference"][p]["median_absolute_muon205"], x, 12)
        self.assertAlmostEqual(r["own_error"]["both_minus"]["largest"]["q3"]["value"], -.02, 12)

    def test_twice_the_rounding(self):
        for x, above in ((.00199, False), (.00201, True)):
            r = self.judge(self.numbers(angle=x, repeat=.001))
            self.assertIs(r["above_rounding"]["angle"], above)
            self.assertEqual("no larger than rounding" in r["note_sentence_angle"], not above)

    def test_the_limit_of_032(self):
        x = np.full(205, .001)
        for v, small in ((.3199, True), (.3201, False)):
            x[7] = -v * .05
            r = self.judge(self.numbers(angle=x))
            self.assertIs(r["angle"]["small"], small)
            self.assertEqual((r["angle"]["spectrum_bins_beyond"], r["angle"]["Y_percent"]), ([], .1))
            self.assertEqual(r["angle"]["bins_beyond"], [] if small else [int(F.muon_bins()[7])])
            self.assertIn("at most 5.0% in any muon bin and at most 0.1% in any bin of" if small else
                          f"up to 5.0% in the muon bins and up to 0.1% in the bins of the E_avail, q3 and W spectra, and by more than 5% in the muon bins {F.muon_bins()[7]}.", r["note_sentence_angle"])

    def test_the_limit_in_the_spectra(self):
        """The same limit, each bin with its own uncertainty; a muon bin beyond it isn't needed."""
        n = self.numbers(angle=.001)
        for k, i, name in (("eavail", 1, "E_avail"), ("q3", 6, "q3"), ("W", 0, "W")):
            for v, small in ((.3199, True), (.3201, False)):
                s = {q: x.copy() for q, x in self.S.items()}
                s[k][i] = .001 / v
                r = self.judge(n, s=s)
                self.assertEqual((r["angle"]["small"], r["angle"]["bins_beyond"], len(r["angle"]["spectrum_bins_beyond"]), r["angle"]["X_percent"], r["angle"]["Y_percent"]), (small, [], 1 - small, .1, 5.0))
                self.assertEqual(f"by more than 5% in the bins {name} " in r["note_sentence_angle"], not small)
        self.assertEqual([R.bin_name("eavail", 2), R.bin_name("q3", 5), R.bin_name("W", 3)], ["E_avail 0.2 to 0.4 GeV", "q3 1.2 to 2 GeV/c", "W 1.8 to 2.2 GeV"])

    def test_the_joint_number(self):
        r = self.judge(self.numbers(angle=.005, repeat=.002))["joint_205_bins"]
        self.assertAlmostEqual(r["angle"], 205 * .01, 9)                                 # (0.005 / 0.05)^2 in each bin
        self.assertAlmostEqual(r["repeat"], 205 * .0016, 9)
        C = .05 ** 2 * (.5 * np.eye(205) + .5)                                          # neighbors that move together
        x = R.judge(self.numbers(angle=.005), C, self.U, self.S)["joint_205_bins"]["angle"]
        self.assertAlmostEqual(x, .01 * 205 / (.5 + .5 * 205), 9)
        with self.assertRaises(np.linalg.LinAlgError):
            R.judge(self.numbers(angle=.005), np.full((205, 205), .0025), self.U, self.S)
        C = .05 ** 2 * np.eye(205)
        C[0, 1] = C[1, 0] = 1.2 * C[0, 0]                                              # it can be inverted, but it is no covariance
        with self.assertRaises(np.linalg.LinAlgError):
            R.judge(self.numbers(angle=.005), C, self.U, self.S)

    def test_the_spectra_uncertainty(self):
        u = R.spectra_uncertainty()
        self.assertEqual({k: len(v) for k, v in u.items()}, {"eavail": 7, "q3": 7, "W": 6})
        with mock.patch.object(R, "SPECTRA_SHA", "0" * 64), self.assertRaisesRegex(R.Stop, "isn't the declared file"):
            R.spectra_uncertainty()
        with mock.patch.object(R, "SPECTRA", {"eavail": ("q3", R.EAV, "GeV")}), self.assertRaisesRegex(R.Stop, "other bins"):
            R.spectra_uncertainty()

    def test_x_is_rounded_up(self):
        r = self.judge(self.numbers(angle=.05 * .1))                               # sqrt(1.01) - 1 = 0.4988%
        self.assertEqual((r["angle"]["X_percent"], r["angle"]["Y_percent"], r["angle"]["X_percent_without_the_scale_factors"]), (.5, .5, 2.0))    # sqrt(1.04) - 1 = 1.98%
        r = self.judge(self.numbers(angle=.05 * .11))                              # 0.6032%
        self.assertEqual(r["angle"]["X_percent"], .7)

    def test_an_uncertainty_of_zero(self):
        for a in ((self.U * 0,), (self.U, self.U * 0), (self.U, self.U, self.S | {"W": self.S["W"] * 0}), (self.U, self.U, self.S | {"W": self.S["q3"]})):
            with self.assertRaises(R.Stop):
                self.judge(self.numbers(), *a)


if __name__ == "__main__":
    unittest.main()
