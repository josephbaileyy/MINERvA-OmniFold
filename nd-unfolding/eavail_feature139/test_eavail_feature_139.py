#!/usr/bin/env python3
"""Tests of eavail_feature_139.py on made-up events. No event file is opened and no real unfolding is made; LightGBM is replaced by features139's small model.
    python3 -B test_eavail_feature_139.py"""
import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "features139")]
import eavail_feature_139 as V  # noqa: E402
import test_features_139 as T  # noqa: E402

F = V.F


def events():
    """features139's made-up events, half of them moved to where the five cells are."""
    d, r = T.events(16000), np.random.default_rng(5)
    s = slice(200, 9000)
    n = 8800
    has = d["pass_reco"][s]
    gen = d["MCgen"][s]
    gen[:, 2], gen[:, 3], gen[:, 4] = r.uniform(.05, .6, n), r.uniform(.9, 3, n), r.uniform(1.5, 4, n)
    reco = (gen * r.normal(1, .1, gen.shape)).astype("f4")
    d["MCreco"][s] = np.where(has[:, None], reco, -9999)
    d["measured"], d["measured_weights"] = d["MCreco"][d["pass_reco"]], np.ones(d["pass_reco"].sum())
    pt = d["pass_truth"]
    selected = np.histogramdd(d["MCgen"][pt], bins=T.E, weights=d["w_truth"][pt])[0]
    return d | {"denom_nd": selected / .6}


class Pins(unittest.TestCase):
    def test_the_sums_are_those_of_the_files(self):
        self.assertEqual(V.CODE, {p: F.winj.file_sha(F.REPO / p) for p in V.MORE_CODE})


class Job(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.at = Path(td.name)
        self.npz, self.out, self.record, self.start = self.at / "in.npz", self.at / "out", self.at / "record.json", []
        np.savez(self.npz, **events())
        self.put(mock.patch.dict(sys.modules, T.LGBM), mock.patch.object(F, "THREADS", 1), mock.patch.object(F, "SETTINGS", F.SETTINGS | {"num_threads": 1}),
                 mock.patch.object(F, "VERSIONS", {"python": sys.version.split()[0], "numpy": np.__version__, "lightgbm": "made up"}), mock.patch.object(F, "side_by_side", self.one_by_one),
                 mock.patch.object(V.subprocess, "run", self.here), mock.patch.object(V.os, "sched_getaffinity", lambda _: set(range(4))),
                 mock.patch.object(F, "SHA", F.SHA | {"npz": F.L.sha256_path(self.npz)}), mock.patch.object(V, "PLAN", "plan"),
                 mock.patch.object(V, "CODE", {p: F.winj.file_sha(F.REPO / p) for p in V.MORE_CODE}), T.Case.fresh())
        c = self.at / "c"                                                       # Sec. 4.4's own test, by its own program
        c.mkdir()
        with T.Case.fresh(), contextlib.redirect_stdout(io.StringIO()) as said:
            rc = F.main(["unfold", "--name", "Eavail", *(x for k in ("npz", "bkg", "ratio") for x in (f"--{k}", str(self.npz))), "--out", str(c)])
        self.assertEqual(rc, 0, said.getvalue())
        got, true = F.product(c, "Eavail")[:2]
        s, t = F.spectra(got), F.spectra(true)
        self.set_record({"features": {"Eavail": {f"residuals_{k}": F.plain(F.off(s[k], t[k])) for k in ("eavail_q3", "eavail_W")}}})

    def put(self, *patches):
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def set_record(self, x):
        self.record.write_text(json.dumps(x))
        self.put(mock.patch.object(V, "RECORD", F.winj.file_sha(self.record)))

    def one_by_one(self, commands, out, cpus):
        self.start.append(list(commands))
        for label, c in commands.items():
            with open(out / f"{label}.log", "x") as log:
                if self.here(c, log).returncode:
                    raise V.Stop(f"failed: {label}: " + "".join(p.read_text() for p in sorted(out.glob("*.log"))))

    def here(self, c, stdout, stderr=None):
        with contextlib.redirect_stdout(stdout), T.Case.fresh():
            return mock.Mock(returncode=V.main(c[3:]))

    def go(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = V.main(["run", "--npz", str(self.npz), "--record", str(self.record), "--out", str(self.out)])
        return rc, said.getvalue()

    def fails(self, text):
        rc, said = self.go()
        self.assertEqual(rc, 3, said)
        self.assertIn(text, said)
        self.assertFalse((self.out / "numbers.json").exists())

    def test_the_whole_job_and_the_read(self):
        rc, said = self.go()
        self.assertEqual(rc, 0, said)
        self.assertEqual(self.start, [["lane1", "lane2", "lane3", "lane4"]])
        self.assertNotRegex(said, r"\d\.\d")                                     # no number of the result
        raw = (self.out / "numbers.json").read_bytes()
        n = json.loads(raw)
        self.assertEqual({k: list(v) for k, v in n["unfolded"].items()}, {"today": ["5"], "larger": ["5"], "more": ["5", "10", "20"], "first_step": ["5"], "all_exact": ["1", "2"], "repeat": ["5"],
                                                                         "ibu": ["5", "20", "100", "1000"]})
        p = {x: V.product(self.out, x) for x in V.RUNS}
        self.assertEqual([p[x]["meta"]["estimator_params"][0]["n_estimators"] for x in ("today", "larger")], [100, 400])
        self.assertEqual(p["today"]["xsec_5"].tobytes(), p["more"]["xsec_5"].tobytes())
        self.assertEqual(len({p[x]["xsec_5"].tobytes() for x in ("today", "first_step", "repeat")}), 3)
        self.assertEqual((len(p["first_step"]["meta"]["true_weights_off"]), len(p["all_exact"]["meta"]["true_weights_off"])), (5, 2))
        # the truth and the size at detector level, by hand
        d = events()
        x, r = d["MCgen"], d["MCreco"]
        f = np.where(d["pass_truth"], 1 + .3 * np.exp(-((x[:, 2].astype(float) - .3) / .15) ** 2), 1)
        inside = d["pass_reco"] & d["pass_truth"] & np.all([(r[:, k] >= e[0]) & (r[:, k] < e[-1]) for k, e in enumerate(T.E)], 0)
        cell = inside & (r[:, 2] >= np.float32(.2)) & (r[:, 2] < np.float32(.4)) & (r[:, 4] >= np.float32(2.2)) & (r[:, 4] < 3)
        self.assertAlmostEqual(n["detector_level"]["eavail_W"][1], (d["w_reco"] * f)[cell].sum() / d["w_reco"][cell].sum() - 1, 9)
        left = [float(np.mean(np.abs(V.missing(n, "ibu", k)))) for k in V.IBU_KS]      # the binned unfolding sees the feature, and more iterations bring more of it
        self.assertTrue(1 > left[0] > left[1] > left[2] and left[2] < .5, left)
        out = self.at / "read"
        with contextlib.redirect_stdout(io.StringIO()) as said:
            args = ["read", "--numbers", str(self.out / "numbers.json"), "--expect-sha256"]
            self.assertEqual(V.main([*args, "0" * 64, "--out", str(self.at / "no")]), 3)
            self.assertEqual(V.main([*args, hashlib.sha256(raw).hexdigest(), "--out", str(out)]), 0)
            self.assertEqual(V.main([*args, hashlib.sha256(raw).hexdigest(), "--out", str(out)]), 3)   # once
        self.assertNotRegex(said.getvalue(), r"\d\.\d")
        self.assertEqual(json.loads((out / "readout.json").read_text())["R"].keys(), {f"{r} after {k}" for r, y in n["unfolded"].items() for k in y})

    def test_today_must_repeat_the_record(self):
        x = json.loads(self.record.read_text())
        x["features"]["Eavail"]["residuals_eavail_q3"][2][6] += 1e-11              # cell 20 of 7 x 7
        self.set_record(x)
        self.fails("doesn't repeat Sec. 4.4's five cells")

    def test_a_changed_setting_is_found(self):
        real = V.product

        def changed(where):
            def one(out, name):
                x = real(out, name)
                where(name, x)
                return x
            return one
        self.assertEqual(self.go()[0], 0)
        (self.out / "numbers.json").unlink()
        cases = {"larger: the fits' settings": lambda n, x: n == "larger" and x["meta"]["estimator_params"][1].update(num_leaves=8),
                 "today: estimator_seed": lambda n, x: n == "today" and x["meta"].update(estimator_seed=43),
                 "more: iters": lambda n, x: n == "more" and x["meta"].update(iters=10),
                 "first_step: the exact weights": lambda n, x: n == "first_step" and x["meta"]["true_weights_off"].__setitem__(4, 2e-12),
                 "all_exact: the exact weights": lambda n, x: n == "all_exact" and x["meta"]["true_weights_off"].pop(),
                 "repeat: moved": lambda n, x: n == "repeat" and x["meta"].update(moved=False),
                 "repeat: the refinement ran": lambda n, x: n == "repeat" and x["meta"]["refinement"].update(ran=True),
                 "today: met_arms.py": lambda n, x: n == "today" and x["meta"]["code_sha256"].update({"met_arms.py": "0"}),
                 "today: another truth": lambda n, x: n == "today" and x.update(xtrue_flat=x["xtrue_flat"] * (1 + 1e-15) + 1e-60),
                 "fifth iteration isn't today's": lambda n, x: n == "more" and x.update(xsec_5=x["xsec_5"] * (1 + 1e-15)),
                 "moved an event": lambda n, x: n == "repeat" and x.update(xtrue_flat=x["xtrue_flat"] * 1.01),
                 "IBU doesn't return": lambda n, x: n == "ibu" and x["meta"].update(identity=2e-9),
                 "isn't a finite number": lambda n, x: n == "larger" and x.update(xsec_5=x["xsec_5"] * 0)}
        for text, where in cases.items():
            with self.subTest(text), mock.patch.object(V, "product", changed(where)), mock.patch.object(F, "side_by_side"), mock.patch.object(Path, "mkdir"):
                self.fails(text)

    def test_nothing_runs_unbound_or_with_other_files(self):
        for k, v in (("PLAN", None), ("RECORD", None), ("CODE", {}), ("CODE", dict.fromkeys(V.MORE_CODE, "0")), ("RECORD", "0" * 64)):
            with self.subTest(k), mock.patch.object(V, k, v):
                self.assertEqual(self.go()[0], 3)
        with mock.patch.object(F, "SHA", F.SHA | {"npz": "0"}):
            self.assertEqual(self.go()[0], 3)
        with mock.patch.object(V.os, "sched_getaffinity", lambda _: {0, 1, 2}):
            self.assertEqual(self.go()[0], 3)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.start, [])

    def test_a_failed_run_ends_its_lane(self):
        seen = []

        def run(c, stdout, stderr):
            seen.append(c[c.index("--name") + 1])
            return mock.Mock(returncode=int(seen[-1] == "first_step"))
        self.out.mkdir()
        with mock.patch.object(V.subprocess, "run", run), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(V.main(["lane", "--name", "lane3", "--npz", "x", "--out", str(self.out)]), 3)
        self.assertEqual(seen, ["today", "first_step"])


def numbers(shares: dict) -> dict:
    """numbers.json with the wanted missing shares in the five cells; elsewhere the truth."""
    r = np.random.default_rng(2)
    t = {"pT": r.uniform(1, 2, 14), "pparallel": r.uniform(1, 2, 16), "eavail": r.uniform(1, 2, 7), "q3": r.uniform(1, 2, 7), "W": r.uniform(1, 2, 6), "eavail_q3": r.uniform(1, 2, (7, 7)), "eavail_W": r.uniform(1, 2, (7, 6))}
    b = {k: v / 1.26 for k, v in t.items()}

    def result(m):
        x, m = copy.deepcopy(t), np.broadcast_to(m, 5)
        for s, at in (("eavail_W", slice(0, 3)), ("eavail_q3", slice(3, 5))):
            c = list(V.CELLS[s])
            x[s].flat[c] = (t[s] - m_full(t[s], c, m[at]) * (t[s] - b[s])).flat[c]
        return {k: v.tolist() for k, v in x.items()}

    def m_full(like, c, m):
        out = np.zeros(like.shape)
        out.flat[c] = m
        return out
    every = {("today", 5): .8, ("larger", 5): .8, ("more", 5): .8, ("more", 10): .8, ("more", 20): .8, ("first_step", 5): .8, ("all_exact", 1): .1, ("all_exact", 2): .1, ("repeat", 5): .8, ("ibu", 5): .8, ("ibu", 100): .8, ("ibu", 1000): .8} | shares
    out = {}
    for (n, k), m in every.items():
        out.setdefault(n, {})[str(k)] = result(m)
    return {"plan_sha256": "plan", "true": {k: v.tolist() for k, v in t.items()}, "start": {k: v.tolist() for k, v in b.items()}, "unfolded": out, "detector_level": {}}


class Read(unittest.TestCase):
    def judged(self, more_runs=None, **shares):
        k = {"larger": 5, "more": 20, "first_step": 5, "repeat": 5, "today": 5, "ibu": 1000}
        return V.judge(numbers({n if isinstance(n, tuple) else (n, k[n]): v for n, v in (shares | (more_runs or {})).items()}))

    def test_the_cells(self):
        edges = [T.E[2], T.E[3], T.E[4]]
        for s, e in (("eavail_W", edges[2]), ("eavail_q3", edges[1])):
            for c in V.CELLS[s]:
                i, k = divmod(c, len(e) - 1)
                self.assertEqual((round(edges[0][i], 6), round(edges[0][i + 1], 6)), (.2, .4))
                self.assertGreaterEqual(round(e[k], 6), 1.8 if s == "eavail_W" else 1.2)
        self.assertEqual([round(edges[2][k], 6) for k in (3, 4, 5)], [1.8, 2.2, 3.0])
        self.assertEqual([round(edges[1][k], 6) for k in (5, 6)], [1.2, 2.0])

    def test_each_limit_on_both_sides(self):
        for share, want in ((.399, "most"), (.401, "part"), (.639, "part"), (.641, "no"), (-.399, "most"), (-.9, "no"), (0, "most")):
            x = self.judged(larger=share)["answers"]["larger"]
            self.assertEqual(x["answer"], want, share)
            self.assertAlmostEqual(x["gain"], 1 - abs(share) / .8, 9)
        for last, want in ((.639, "most"), (.641, "part")):                          # one cell that gains too little
            self.assertEqual(self.judged(larger=[.1, .1, .1, .1, last])["answers"]["larger"]["answer"], want)
        x = self.judged(larger=[.4, -.4, .4, -.4, .4], more=[.1, .1, .1, .1, -.7])["answers"]   # overshooting counts as a miss, in R and in a single cell
        self.assertAlmostEqual(x["larger"]["gain"], .5, 9)
        self.assertEqual(x["more"]["answer"], "part")
        for moved, none in ((.849, False), (.851, True), (.751, False), (.749, True)):
            x = self.judged(repeat=moved)
            self.assertEqual(x["answers"] is None, none, moved)
            self.assertEqual(x["reading"].startswith("No answer"), none)

    def test_the_answer_is_judged_after_twenty(self):
        n = numbers({("more", 5): 0, ("more", 10): 0, ("more", 20): .8})
        self.assertEqual(V.judge(n)["answers"]["more"]["answer"], "no")

    def test_the_table(self):
        for first, larger, more, has, hasnt in ((.1, .1, .8, ["loses at least half of it, and larger trees can cure", "needn't add up"], ["more iterations", "IBU", "less than", "At the limit"]), (.1, .1, .1, ["larger trees and more iterations can cure"], []),
                                                (.1, .5, .8, ["loses at least half of it. IBU", "hold too little, at least in IBU's bins"], ["cure", "slow"]), (.5, .8, .8, ["lost after the first step", "alone gains 0.38"], ["cures"]),
                                                (.8, .8, .1, ["lost after the first step", "cures it: more iterations", "alone gains 0.00"], ["larger"])):
            say = self.judged(first_step=first, larger=larger, more=more)["reading"]
            for x in has:
                self.assertIn(x, say)
            for x in hasnt:
                self.assertNotIn(x, say)
            self.assertIn("An exact first step alone gains", say)

    def test_the_first_step_by_its_mean_gain(self):
        """Science's case: a large gain with one cell below 0.2. The first step is judged by the mean, and the cell is named; the other changes aren't."""
        s = [.05, .05, .05, .48, .7]
        x = self.judged(first_step=s, larger=s)
        self.assertEqual((x["answers"]["first_step"]["answer"], x["answers"]["larger"]["answer"]), ("most", "part"))
        self.assertEqual(x["answers"]["first_step"]["cells_below_0.2"], ["q3 above 2.0 GeV/c"])
        self.assertIn("gains less than 0.2: q3 above 2.0 GeV/c.", x["reading"])
        for share, want in ((.399, "most"), (.401, "part")):
            self.assertEqual(self.judged(first_step=share)["answers"]["first_step"]["answer"], want)

    def test_what_ibu_says(self):
        for share, at100, has in ((.399, .8, "hold enough, and the loop is slow"), (.401, .401, "stopped improving: the measured quantities hold too little"), ([.1, .1, .1, .1, .7], .25, "hold too little"),
                                  (.401, .440, "hold too little"), (.401, .442, "still rising: open"), (.7, .8, "still rising: open"), (.7, .5, "hold too little")):
            say = self.judged({("ibu", 100): at100}, first_step=.1, ibu=share)["reading"]    # 0.05 of 0.8 is 0.04
            self.assertIn(has, say)
            self.assertEqual("hold too little" in say, has.endswith("hold too little"))
        self.assertNotIn("IBU", self.judged(first_step=.7, ibu=.1)["reading"])

    def test_at_the_limit(self):
        """The rounding repeat moves every gain by 0.01 / 0.8 = 0.0125."""
        for name in ("first_step", "larger", "more"):
            for gain, at in ((.511, .5), (.489, .5), (.514, None), (.486, None), (.211, .2), (.214, None)):
                x = self.judged(repeat=.79, **{name: .8 * (1 - gain)})
                self.assertEqual(x["answers"][name]["at_the_limit"], [f"the mean gain at {at}"] if at else [], (name, gain))
                self.assertEqual(f"At the limit: {name}" in x["reading"], bool(at))
        for gain, near in ((.211, 1), (.189, 1), (.214, 0)):                                  # one cell, which decides for the changes and not for the first step
            s = [.1, .1, .1, .1, .8 * (1 - gain)]
            x = self.judged(repeat=.79, larger=s, first_step=s)["answers"]
            self.assertEqual((len(x["larger"]["at_the_limit"]), x["first_step"]["at_the_limit"]), (near, []))
        x = self.judged(repeat=.79, first_step=.1, ibu=.8 * .489)                             # IBU's limit counts only where IBU decides
        self.assertIn("At the limit: ibu", x["reading"])
        self.assertNotIn("At the limit", self.judged(repeat=.79, first_step=.1, larger=.1, ibu=.8 * .489)["reading"])

    def test_printed_beside(self):
        x = self.judged(larger=[.5, .4, .3, .2, .1])
        np.testing.assert_allclose(x["missing_share"]["larger after 5"], [.5, .4, .3, .2, .1])
        self.assertAlmostEqual(x["R"]["larger after 5"], .3)
        self.assertEqual((len(x["unfolded_over_true_minus_1"]["ibu after 5"]["eavail_W"]), len(x["unfolded_over_true_minus_1"]["ibu after 5"]["eavail_q3"])), (7, 7))
        json.dumps(x, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
