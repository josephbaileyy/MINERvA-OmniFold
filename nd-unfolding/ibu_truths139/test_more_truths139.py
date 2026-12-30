"""Tests of more_truths139.py on the made-up events of IBU-1's tests. No event file and no result is opened."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import more_truths139 as N  # noqa: E402
import test_ibu_truths139 as T  # noqa: E402

M, G, R, ne = N.M, N.G, N.R, N.ne
EVENTS, BACK, EDGES, U = T.EVENTS, T.BACK, T.EDGES, T.U
OLD = {t: N.ratio(t, None) for t in N.TRUTHS}                                    # November's files, in the repository; the program's own reader checks each sum


def weights_by_hand(t, rat):
    """The ratio of each event's true bin, straight from the file; for the four shapes the total inside the grid is kept."""
    gen, w = EVENTS["MCgen"], EVENTS["w_truth"]
    inside = np.all([(gen[:, k] >= e[0]) & (gen[:, k] <= e[-1]) for k, e in enumerate(EDGES)], axis=0)
    if t == N.FULL:
        axes, values = range(5), np.asarray(rat["r"], float).ravel()
        order = [N.RUNG[0].index(a) for a in rat["axes"]]
        inside = inside & EVENTS["pass_truth"]
    else:
        axes, values = None, np.asarray(rat["shape_ratio"], float).ravel()
        order = [2] if "axes" not in rat else [int(a) for a in rat["axes"]]
    cell = T.bins(gen[:, order], [EDGES[k] for k in order])
    r = np.where(inside, values[cell], 1.0)
    if axes is None:
        r[inside] *= w[inside].sum() / (w * r)[inside].sum()
    return r


def full_by_hand(r, iterations):
    """The textbook update with every event on both sides and no background: {iterations: sixteen cells}, the truth and the prior there."""
    d = EVENTS
    n = int(np.prod([len(e) - 1 for e in EDGES]))
    fine, coarse = T.bins(d["MCgen"], EDGES), T.bins(d["MCgen"], T.H2)
    coarse = np.where((fine < 0) | ~d["pass_truth"], -1, coarse)
    fine = np.where(d["pass_truth"], fine, -1)
    reco = np.where(d["pass_reco"], T.bins(d["MCreco"], EDGES, False), -1)
    hist = lambda c, w, size=n: np.bincount(c[c >= 0], weights=w[c >= 0], minlength=size)  # noqa: E731
    y = hist(np.where(d["pass_truth"], reco, -1), d["w_reco"] * r)
    known = hist(np.where(coarse < 0, reco, -1), d["w_reco"])
    prior = hist(coarse, d["w_truth"], 32)
    p, m = np.zeros((n, 32)), (reco >= 0) & (coarse >= 0)
    np.add.at(p, (reco[m], coarse[m]), d["w_reco"][m])
    p /= np.where(prior > 0, prior, 1)
    t, eff, out = prior.copy(), p.sum(0), {}
    for k in range(1, max(iterations) + 1):
        fold = p @ t + known
        t = np.where(eff > 0, t * (p.T @ np.divide(y, fold, out=np.zeros(n), where=fold > 0)) / np.where(eff > 0, eff, 1), t)
        if k in iterations:
            out[k] = t.copy()
    ufine, denom = hist(fine, d["w_truth"]), np.asarray(d["denom_nd"]).ravel()
    widths = [np.diff(e) for e in EDGES]
    flux = np.broadcast_to(np.asarray(d["flux"]).reshape(-1, 1, 1, 1, 1), [len(w) for w in widths]).ravel()
    scale = flux * np.einsum("i,j,k,l,m->ijklm", *widths).ravel() * float(d["data_pot"]) * float(d["n_nucleons"])
    comp = np.divide(ufine, denom, out=np.zeros(n), where=denom > 0)
    cells = lambda c: U @ (np.divide(c, comp, out=np.zeros(n), where=comp > 0) / scale * 1e4)  # noqa: E731
    first = np.full(n, -1)
    first[fine[fine >= 0]] = coarse[fine >= 0]
    share = np.where(first >= 0, ufine / np.where(first >= 0, prior[first], 1), 0)
    return {k: cells(np.where(first >= 0, v[first], 0) * share) for k, v in out.items()}, cells(hist(fine, d["w_truth"] * r)), cells(ufine)


class Unfold(T.Case):
    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(N, "ratio", lambda t, folder: OLD[t]))

    def test_the_truths_are_the_declared_ones(self):
        self.assertEqual(N.SEED, {"stage0c_gibuu": 818000, "W1": 818100, "W2": 818200, "W3": 818300})
        self.assertEqual(N.TRUTHS, ("stage0c_gibuu", "W1", "W2", "W3", "closure_nuwro"))
        self.assertEqual({t: G.LEFT_OUT[t][0] for t in N.TRUTHS}, {"stage0c_gibuu": "gibuu", "W1": "nuwro", "W2": "genie_mec", "W3": "nuwro", "closure_nuwro": "nuwro"})

    def test_the_weights_come_straight_from_the_files(self):
        for t in N.TRUTHS:
            r = N.weights(EVENTS, t, OLD[t])
            self.assertGreater(np.ptp(r), 0.05, t)
            np.testing.assert_allclose(r, weights_by_hand(t, OLD[t]), rtol=1e-12, atol=0, err_msg=t)
        with self.assertRaisesRegex(M.Stop, "five axes"):
            N.weights(EVENTS, N.FULL, OLD[N.FULL] | {"axes": ["pt"]})

    def test_against_the_textbook_event_by_event(self):
        got = N.unfold(self.npz, self.bkg, self.d)
        for t in N.TRUTHS:
            r = weights_by_hand(t, OLD[t])
            unfolded, true, before = full_by_hand(r, (1, 5, 50)) if t == N.FULL else T.by_hand(r, N.SEED[t], (1, 5, 50))
            np.testing.assert_allclose(got[f"{t}__X_true"], true, rtol=1e-10)
            np.testing.assert_allclose(got[f"{t}__P"], before, rtol=1e-10)
            np.testing.assert_allclose(U @ got[f"{t}__xtrue_flat"], true, rtol=1e-10)
            for k, x in unfolded.items():
                np.testing.assert_allclose(got[f"{t}__F_fold"][M.KS.index(k)], x, rtol=1e-8, err_msg=f"{t}, {k}")

    def test_the_command_writes_once_and_prints_no_result(self):
        out, args = self.d / "mine.npz", ("unfold", "--npz", self.npz, "--bkg", self.bkg, "--ratio-dir", self.d, "--out", self.d / "mine.npz")
        with mock.patch.object(M, "main", N.main):
            self.assertEqual(self.said(*args), (0, "unfold: PASS, 5 truths\n"))
            before = out.read_bytes()
            rc, said = self.said(*args)
            self.assertEqual((rc, said, out.read_bytes()), (3, f"STOP Stop: {out} exists; a run is never repeated over its own output\n", before))
            self.assertEqual(len(N.load_mine(out, M.file_sha(out))), 30)
            with mock.patch.dict(N.CODE, {"nd-unfolding/s5e_deform.py": "0" * 64}):
                self.assertEqual(self.said(*args[:-1], self.d / "other.npz")[0], 3)
        self.assertFalse((self.d / "other.npz").exists())
        with mock.patch.object(N, "TRUTHS", N.TRUTHS[:4]), self.assertRaisesRegex(M.Stop, "not made by this program"):
            N.load_mine(out)
        with mock.patch.object(N, "code", lambda: {"another": "program"}), self.assertRaisesRegex(M.Stop, "not made by this program"):
            N.load_mine(out)

    def test_november_passes_only_where_every_number_agrees(self):
        rows = {}
        for t in N.TRUTHS:
            unfolded, true, before = T.by_hand(weights_by_hand(t, OLD[t]), M.SEED135, M.KS)
            for k, x in unfolded.items():
                d, b = (true - before) / before, (x - true) / before
                s = np.abs(d) >= 0.01
                rows[f"K{k}/{t}/s991000"] = {"rho": None if s.sum() < 2 else float(-(b[s] @ d[s]) / (d[s] @ d[s])), "n_S": int(s.sum()), "rms_b": float(np.sqrt(np.mean(b ** 2)))}
        path, other = self.d / "readout.json", self.d / "full.json"
        unfolded, true, _ = full_by_hand(weights_by_hand(N.FULL, OLD[N.FULL]), (5,))
        median = float(np.median(np.abs(unfolded[5] / true - 1)))

        def ask(rows, factor=1.0):
            path.write_text(json.dumps({"ibu": rows}))
            other.write_text(json.dumps({"R2": {"nuwro": {"median_abs_residual_ibu": median * factor}}}))
            with mock.patch.object(M, "READOUT135", (path, M.file_sha(path))), mock.patch.object(N, "FULL135", (other, M.file_sha(other))):
                return N.check135(self.npz, self.bkg)
        res = ask(rows)
        self.assertTrue(res["pass"], res["largest_relative_difference"])
        self.assertEqual(len(res["apart"]), 46)
        self.assertFalse(ask(rows, 1 + 3e-9)["pass"])
        for key, field in ((f"K200/{N.FULL}/s991000", "rms_b"), ("K5/W3/s991000", "rho")):
            self.assertIsNotNone(rows[key][field])
            self.assertFalse(ask(rows | {key: rows[key] | {field: rows[key][field] * (1 + 3e-9)}})["pass"])
        with self.assertRaisesRegex(M.Stop, "isn't defined in the same way"):
            ask(rows | {"K1/W1/s991000": rows["K1/W1/s991000"] | {"n_S": 1}})


class Files(unittest.TestCase):
    def test_a_ratio_file_with_another_sum_or_definition_is_refused(self):
        with self.assertRaises((M.Stop, OSError)):
            N.ratio("W1", Path("/nonexistent"))
        with mock.patch.dict(N.RATIO135, {"W1": (N.RATIO135["W1"][0], "0" * 64)}), self.assertRaisesRegex(M.Stop, "sha256"):
            N.ratio("W1", None)
        path, sha = N.RATIO135["W1"]
        with mock.patch.dict(N.RATIO, {"W1": (path.name, sha)}), self.assertRaisesRegex(ValueError, "not a DEF 139 ratio"):
            N.ratio("W1", path.parent)

    def test_the_real_ratio_files_at_home(self):
        folder = Path("/home/agent/ibu-chi-data/ibu-truths139-ratios")
        if not folder.exists():
            self.skipTest("the five files aren't on this machine")
        for t in N.TRUTHS:
            np.testing.assert_allclose(N.weights(EVENTS, t, rat := N.ratio(t, folder)), weights_by_hand(t, rat), rtol=1e-12, atol=0)


class Read(T.Case):
    """Planted results: IBU's and OmniFold's verdicts, chosen per truth."""

    def setUp(self):
        super().setUp()
        self.total, self.delta, self.S = T.covariance_files(self.d)
        self.sums = {k: M.file_sha(self.d / n) for k, n in (("without", "without.npz"), ("with", "with.npz"), ("shifts", "shifts.json"))}
        self.enterContext(mock.patch.object(G, "permission", lambda which: (f"line for {which}", self.sums, "")))
        self.enterContext(mock.patch.object(M, "main", N.main))
        rng = np.random.default_rng(3)
        self.cell, self.base = np.where(U.any(axis=0), U.argmax(axis=0), -1), rng.uniform(1, 2, U.shape[1]) * 1e-40
        self.steps = {t: 1 + 0.15 * rng.choice([-1, 1], 16) * rng.uniform(0.5, 1, 16) for t in N.TRUTHS}
        self.verdicts = {"stage0c_gibuu": ("within", "exceeds"), "W1": ("within", "within"), "W2": ("exceeds", "exceeds"), "W3": ("within", "within"), N.FULL: ("within", "within")}

    def plant(self, ibu, change=None, field=None):
        """ibu: the missing fraction at five iterations. change: {truth: change of OmniFold's meta}. field: {(truth, array): factor on element 1}."""
        self.arrays, listed = {}, {}
        for i, t in enumerate(N.TRUTHS):
            x, p = self.base * np.where(self.cell >= 0, self.steps[t][self.cell], 1.0), self.base
            fine = lambda kept: p + (1 - kept) * (x - p)  # noqa: E731
            sums = np.array([777.0]) if t == N.FULL else np.arange(8) * 0.1 + i + 1
            a = {"F_fold": np.array([U @ fine(ibu.get(t, 0.0) + (0.7 if k != 5 else 0)) for k in M.KS]), "F_sub": np.array([U @ fine(0.0) for _ in M.KS]),
                 "xtrue_flat": x.copy(), "X_true": U @ x, "P": U @ p, "sums": sums.copy()}
            for (truth, name), factor in (field or {}).items():
                if truth == t:
                    a[name][min(1, len(a[name]) - 1)] *= factor
            self.arrays |= {f"{t}__{k}": v for k, v in a.items()}
            info = {"n_pseudo_rows": 777} if t == N.FULL else {N.SAME_AS.get(k, k): float(v) for k, v in zip(M.SUMS, sums)} | {"pseudo_signal_events": -1.0}
            meta = {"input_npz_sha256": M.EVENTS["v2"], "experiment": info} | ({"closure": True, "ratio_sha256": N.RATIO[t][1]} if t == N.FULL else {"pseudo_seed": N.SEED[t], "eavail_ratio_sha256": N.RATIO[t][1]})
            rel = G.CLOSURE_FILE[0] if t == N.FULL else f"out/shapes/{t}/{G.SHAPES[t][0]}_a1_s{N.SEED[t]}.npz"
            path = self.d / ("closure" if t == N.FULL else "run") / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez(path, meta=json.dumps(meta | (change or {}).get(t, {})), xtrue_flat=x)
            listed[rel] = M.file_sha(path)
        lst = self.d / "list.sha256"
        lst.write_text("".join(f"{v}  {k}\n" for k, v in listed.items()))
        self.enterContext(mock.patch.object(N, "SHAPES_LIST", (lst, M.file_sha(lst))))
        self.mine = self.d / "mine.npz"
        self.mine.unlink(missing_ok=True)
        M.write_npz(self.mine, self.arrays, {"what": "unfold", "code_sha256": N.code(), "truths": N.TRUTHS})

    def grades(self, change=None, verdicts=None):
        rec = {"read": "shapes", "inputs_sha256": {"covariance": [{"name": k, "sha256": v} for k, v in self.sums.items()]},
               "truths": [{"name": t, "grades": [{"matrix": m, "verdict": v} for m, v in zip(("with", "without"), pair)] + [{"matrix": "with"}]} for t, pair in (verdicts or self.verdicts).items()]}
        (self.d / "grades.json").write_text(json.dumps(rec | (change or {})))

    def run_read(self, line=None, out="out.json"):
        good = f"IBU-TRUTHS139-MORE READ 2027-01-03 mine {M.file_sha(self.mine)} grades {M.file_sha(self.d / 'grades.json')}"
        (self.d / "BOUND-3.md").write_text("text\n" + (line(good) if line else good) + "\n")
        rc, said = self.said("read", "--mine", self.mine, "--run-dir", self.d / "run", "--closure-dir", self.d / "closure", "--grades", self.d / "grades.json", "--without", self.d / "without.npz",
                             "--with", self.d / "with.npz", "--shifts", self.d / "shifts.json", "--bound", self.d / "BOUND-3.md", "--out", self.d / out)
        return rc, said, json.loads((self.d / out).read_text()) if (self.d / out).exists() else None

    def by_hand(self, t, extra):
        left = {None: None, "genie_mec": 0, "nuwro": 1, "gibuu": 2}[G.LEFT_OUT[t][0]]
        c = self.total + extra * self.delta - np.outer(self.S[left], self.S[left])
        b = self.arrays[f"{t}__F_fold"][M.KS.index(5)] / self.arrays[f"{t}__X_true"] - 1
        half = b @ np.linalg.inv(c) @ b / 2
        p = np.exp(-half) * sum(half ** i / float(np.prod(np.arange(1, i + 1), dtype=float)) for i in range(8))
        return bool(np.any(np.abs(b) / np.sqrt(np.diag(c)) > 2) or p < 0.01)

    def test_the_verdicts_by_hand(self):
        seen = set()
        for i, size in enumerate((0.05, 0.3, 0.45, 0.6, 0.9, 3.0)):
            self.plant({t: (-1) ** j * size * (1 + 0.1 * j) for j, t in enumerate(N.TRUTHS)})
            self.grades()
            rc, said, rec = self.run_read(out=f"o{i}.json")
            self.assertEqual(rc, 0, said)
            self.assertNotRegex(said.replace(str(self.d), "").replace(f"o{i}.json", ""), r"\d")
            for t in N.TRUTHS:
                for m, (word, extra) in enumerate((("with the scaling", 1), ("without it", 0))):
                    want = self.by_hand(t, extra)
                    self.assertEqual(rec["stands_out"][t][word], {"IBU": want, "OmniFold": self.verdicts[t][m] == "exceeds"}, (t, word, size))
                    self.assertIn(t, rec["truths_by_outcome"][word][f"IBU {want}, OmniFold {self.verdicts[t][m] == 'exceeds'}"])
                    seen.add((word, want))
                self.assertAlmostEqual(rec["table"][t]["IBU, 5"]["rho"], (-1) ** N.TRUTHS.index(t) * size * (1 + 0.1 * N.TRUTHS.index(t)), places=9)
        self.assertEqual(len(seen), 4)

    def test_other_simulated_data_stop_the_reading(self):
        self.grades()
        for t, name in (("W2", "xtrue_flat"), ("W2", "sums"), (N.FULL, "xtrue_flat"), (N.FULL, "sums")):
            for factor, rc_wanted in ((1 + 4e-16, 0), (1 + 3e-12, 3)):
                self.plant({}, field={(t, name): factor})
                rc, said, rec = self.run_read(out=f"{t}{name}{rc_wanted}.json")
                self.assertEqual((rc, rec is None), (rc_wanted, rc_wanted == 3), (t, name, said))
        self.plant({})
        rc, said = self.said("truths", "--mine", self.mine, "--run-dir", self.d / "run", "--closure-dir", self.d / "closure")
        self.assertEqual((rc, said.count(": equal bit by bit")), (0, 10))

    def test_every_compared_sum_is_compared(self):
        for i, k in enumerate(M.SUMS):
            self.plant({})
            a = self.arrays | {"W1__sums": self.arrays["W1__sums"] * np.where(np.arange(8) == i, 1.5, 1)}
            same = N.truths(a, self.d / "run", self.d / "closure")
            self.assertEqual(same["W1, data"], "not equal" if k in N.SAME_AS else "equal bit by bit", k)
        self.assertEqual(set(M.SUMS) - set(N.SAME_AS), {"observed_events_outside_window"})       # OmniFold's file has only its fluctuated number

    def test_only_omnifolds_files_for_these_truths_are_taken(self):
        for t, change in (("W1", {"pseudo_seed": 818101}), ("W1", {"eavail_ratio_sha256": "0"}), ("W3", {"input_npz_sha256": "0"}), (N.FULL, {"closure": False}), (N.FULL, {"ratio_sha256": "0"})):
            self.plant({}, change={t: change})
            with self.assertRaisesRegex(M.Stop, "isn't OmniFold's file"):
                N.truths(self.arrays, self.d / "run", self.d / "closure")
        self.plant({})
        for path in (self.d / "closure" / G.CLOSURE_FILE[0], self.d / "run/out/shapes/W3/ratio_nd_a1_s818300.npz"):
            before = path.read_bytes()
            path.write_bytes(before + b" ")                                      # still readable, but another file
            with self.assertRaisesRegex(M.Stop, "sha256"):
                N.truths(self.arrays, self.d / "run", self.d / "closure")
            path.write_bytes(before)

    def test_only_the_committed_grades_with_this_covariance_are_taken(self):
        self.plant({})
        other, count = "not OmniFold's grades", "not one grade with each matrix"
        bad = [({"read": "generators"}, None), ({"inputs_sha256": {"covariance": [{"name": k, "sha256": "0"} for k in self.sums]}}, None),
               (None, {k: v for k, v in self.verdicts.items() if k != "W3"}), (None, self.verdicts | {"W3": ("within",)})]
        for (change, verdicts), why in zip(bad, (other, other, count, count)):
            self.grades(change, verdicts)
            rc, said, rec = self.run_read()
            self.assertEqual((rc, rec, why in said), (3, None, True), said)

    def test_the_line_is_needed_and_exact(self):
        self.plant({})
        self.grades()
        for line in (lambda g: "nothing", lambda g: g + "\n" + g, lambda g: g + " ", lambda g: g.replace(M.file_sha(self.mine), "0" * 64), lambda g: g[:-64] + "0" * 64, lambda g: g.replace("-MORE", "")):
            rc, _, rec = self.run_read(line)
            self.assertEqual((rc, rec), (3, None))
        self.assertEqual(self.run_read()[0], 0)
        for k in ("without", "with", "shifts"):
            with mock.patch.dict(self.sums, {k: "0" * 64}):
                self.grades()
                self.assertEqual(self.run_read(out=f"{k}.json")[0], 3)


if __name__ == "__main__":
    unittest.main()
