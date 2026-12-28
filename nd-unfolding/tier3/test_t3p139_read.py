"""Tests of t3p139_read.py, the reading of the test with true weights at 139.57 MeV: its values are recalculated here, and each control can fail.

    nice -n 19 python3 -B nd-unfolding/tier3/test_t3p139_read.py [-v]          (needs numpy and scipy, about a minute)

The 36 products and the five half-simulation files are made up: t3p139_probe.py makes them from made-up events with a stand-in for LightGBM, as in
test_t3p139.py. The events here fill all sixteen cells. No real product, half-simulation file or event file is opened.
"""
import contextlib
import json
import math
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_t3p139 as H  # noqa: E402  (first: it brings the stand-ins)
import t3p139_read as V  # noqa: E402

N, T, REPO = H.N, H.T, H.REPO
ARMS, SPLITS, GIBUU, TILT = H.ARMS, H.SPLITS, "A7_gibuu", "q3"
ITERS = {a: 2 if a == "OP" else 50 for a in ARMS}
NAMES = {t: f"{t[0]}/{t[1]}/t3p_{t[0]}_{t[1]}_s{t[2]}.npz" for t in sorted(H.DECLARED)}
CELL = T._fine_map()
VOLUME = np.ones(1)
for _e in H.EDGES:
    VOLUME = np.multiply.outer(VOLUME, _e[1:] - _e[:-1])
VOLUME = VOLUME.ravel()


class AllCells:
    """numpy's generator, but the first choice (the fine cells with events) takes ten in R00 and two in each other cell."""
    real = staticmethod(np.random.default_rng)

    def __init__(self, seed):
        self.rng, self.first = self.real(seed), True

    def __getattr__(self, name):
        return getattr(self.rng, name)

    def choice(self, a, size, replace=True):
        if not self.first:
            return self.rng.choice(a, size, replace=replace)
        self.first = False
        cells = np.concatenate([self.rng.choice(np.flatnonzero(CELL == c), 2 if c else 10, replace=False) for c in range(16)])
        assert len(cells) == size
        return cells


STATE = {}


def runs():
    """The made-up products, once."""
    if not STATE:
        with mock.patch.object(np.random, "default_rng", AllCells):
            H.made_up()
        STATE.update(H.full_run())
        STATE["runs"] = STATE["out"] / "runs"
    return STATE


def sums_of(folder):
    return {n: T.sha256_path(folder / n) for n in NAMES.values()}


def call(name, folder=None, pairs=None, pair_sums=None, listed=None, change=None, list_sha=None, **patch):
    """``main`` on a folder of products: (return code, stdout, stderr, output folder). ``listed`` replaces the list's lines, ``change`` arguments."""
    s, m = runs(), H.made_up()
    folder = folder or s["runs"]
    if listed is None:
        listed = [f"{h}  {n}" for n, h in sums_of(folder).items()] if folder != s["runs"] else STATE.setdefault("lines", [f"{h}  {n}" for n, h in sums_of(folder).items()])
    where = H.ROOT / f"read-{name}"
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir()
    (where / "LIST").write_text("\n".join(listed) + "\n")
    given = {"--runs": folder, "--list": where / "LIST", "--list-sha256": list_sha or T.sha256_path(where / "LIST"), "--pairs": pairs or s["pairs"],
             "--events": m.events, "--out": where / "out", **(change or {})}
    with contextlib.ExitStack() as stack:
        stack.enter_context(m.settings())
        stack.enter_context(mock.patch.object(N, "PAIRS", pair_sums or s["sums"]))
        for target, value in patch.items():
            module, attribute = target.split("__", 1)
            stack.enter_context(mock.patch.object({"V": V, "N": N, "R": V.R, "G": V.G}[module], attribute, value))
        rc, out, err = H.quietly(lambda: V.main([str(x) for pair in given.items() for x in pair]))
    return rc, out, err, where / "out"


def good():
    if "read" not in STATE:
        rc, out, err, where = call("good")
        assert (rc, err) == (0, ""), err
        STATE["read"] = json.loads((where / "readout.json").read_text()), out, where
    return STATE["read"]


def tampered(name, *edits):
    """A copy of the products with some files edited: ((variant, truth, split), {array: function}). The other files are links to the same bytes."""
    folder = H.ROOT / f"runs-{name}"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(runs()["runs"], folder, copy_function=os.link)
    for task, change in edits:
        edit(folder / NAMES[task], change)
    return folder


def edit(path, change):
    with np.load(path) as z:
        arrays = {k: np.asarray(z[k]) for k in z.files}
    for k, f in change.items():
        arrays[k] = f(arrays[k])
    path.unlink()
    np.savez(path, **arrays)


def record(f):
    """An edit of the product's record: ``f`` changes the dictionary."""
    def change(x):
        m = json.loads(str(x))
        f(m)
        return np.asarray(json.dumps(m))
    return {"meta": change}


def one_ulp(x):
    return H.ControlsCanFail.one_ulp(x)


# ------------------------------------------------------------------------------------------- the recalculation
def sixteen(flat):
    return np.bincount(CELL[CELL >= 0], (flat * VOLUME)[CELL >= 0], 16)


def splitmix_bit(row, split):
    z = ((row ^ ((split * 0x9E3779B1 + 0x5C5C) % (2**61 - 1))) + 0x9E3779B97F4A7C15) % 2**64
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9 % 2**64
    z = (z ^ (z >> 27)) * 0x94D049BB133111EB % 2**64
    return (z ^ (z >> 31)) & 1


def fine_cell(x):
    index = 0
    for v, edges in zip(x, H.EDGES):
        if not edges[0] <= v <= edges[-1]:
            return None
        i = len(edges) - 2 if v == edges[-1] else max(k for k in range(len(edges) - 1) if edges[k] <= v)
        index = index * (len(edges) - 1) + i
    return index


def prior_by_hand(split):
    """Event by event with Python's own numbers. The cross section of a fine cell with events is denom / (flux * targets * exposure * volume), to 1e4."""
    with np.load(H.made_up().events) as z:
        e = {k: z[k] for k in z.files}
    filled = set()
    for row in np.flatnonzero(e["pass_truth"]).tolist():
        if splitmix_bit(row, split):
            c = fine_cell(e["MCgen"][row].astype(float).tolist())
            if c is not None:
                filled.add(c)
    cells = [0.0] * 16
    for c in filled:
        if CELL[c] >= 0:
            pt = np.unravel_index(c, H.SHAPE)[0]
            cells[CELL[c]] += 1e4 * e["denom_nd"].ravel()[c] / (e["flux"][pt] * float(e["n_nucleons"]) * float(e["data_pot"]))
    return np.array(cells)


def missing(got, true, prior):
    top = bottom = 0.0
    for g, t, p in zip(got, true, prior):
        d = (t - p) / p
        if abs(d) >= 0.01:
            top += (t - g) / p * d
            bottom += d * d
    return top / bottom


def covariances(truth, files=None):
    files = files or {k: REPO / V.COVARIANCE[k][0] for k in V.COVARIANCE}
    shift = np.zeros(16) if truth == TILT else np.array(json.loads(files["shifts"].read_text())["S"][2])  # genie_mec, nuwro, gibuu
    out = {}
    for name, key in (("without", "C_total_plus_C_resp_plus_C_PL5D"), ("with", "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e")):
        with np.load(files[name]) as z:
            out[name] = z[key] / z["f"][:, None] / z["f"][None, :] - shift[:, None] * shift[None, :]
    return out


def another(name, change=lambda which, arrays: None):
    """Today's three files as another covariance: C_e is four times as large, and the totals grow with it. ``change`` edits the arrays before they are written."""
    folder = H.ROOT / f"cov-{name}"
    folder.mkdir(exist_ok=True)
    files = {"shifts": folder / "shifts.json"}
    files["shifts"].write_bytes((REPO / V.COVARIANCE["shifts"][0]).read_bytes())
    with np.load(REPO / V.COVARIANCE["with"][0]) as z:
        more = 3 * z["C_e"]
    for which, total in (("without", "C_total_plus_C_resp_plus_C_PL5D"), ("with", "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e")):
        with np.load(REPO / V.COVARIANCE[which][0]) as z:
            arrays = {k: np.array(z[k]) for k in ("f", *V.G.KEYS[which])}
        arrays[total] += more
        if which == "with":
            arrays["C_e"] += more
        change(which, arrays)
        files[which] = folder / f"{which}.npz"
        np.savez(files[which], **arrays)
    return files


def options(files, **sums):
    return {x: y for k, p in files.items() for x, y in ((f"--{k}", p), (f"--{k}-sha256", sums.get(k) or T.sha256_path(p)))}


class AnotherCovariance(unittest.TestCase):
    def test_todays_files_as_arguments_change_nothing(self):
        out, words, _ = good()
        rc, said, err, where = call("today", change=options({k: REPO / v[0] for k, v in V.COVARIANCE.items()}))
        self.assertEqual((rc, err, said, json.loads((where / "readout.json").read_text())), (0, "", words, out))

    def test_only_what_uses_the_uncertainty_changes(self):
        files, old = another("larger"), good()[0]
        rc, _, err, where = call("larger", change=options(files))
        self.assertEqual((rc, err), (0, ""))
        new, uses = json.loads((where / "readout.json").read_text()), {"chi2", "p", "max_abs_z", "flagged"}
        self.assertEqual(new["inputs_sha256"], {**old["inputs_sha256"], "covariance": {k: T.sha256_path(files[k]) for k in V.COVARIANCE}})
        self.assertEqual((new["for_the_note"], new["for_the_note_at_135"], new["code_sha256"]), (old["for_the_note"], old["for_the_note_at_135"], old["code_sha256"]))
        matrices = {t: covariances(t, files) for t in (GIBUU, TILT)}
        for (arm, truth, s), name in NAMES.items():
            arrays, _ = H.load(runs()["runs"] / name)
            true, a, b = sixteen(arrays["xtrue_flat"]), *(x["table"][f"{arm}/{truth}/s{s}"]["per_k"] for x in (new, old))
            for x, y, got in zip(a, b, arrays["X16_push"]):
                rest = lambda r: {k: v for k, v in r.items() if k not in uses and k != "with_the_added_term"}
                self.assertEqual(rest(x), rest(y))
                for m, r, before in (("without", x, y), ("with", x["with_the_added_term"], y["with_the_added_term"])):
                    C, d = matrices[truth][m], got / true - 1
                    np.testing.assert_allclose([r["chi2"], r["max_abs_z"]], [d @ np.linalg.inv(C) @ d, (np.abs(d) / np.sqrt(np.diag(C))).max()], rtol=1e-6)
                    self.assertLess(r["chi2"], before["chi2"])

    def test_refusals(self):
        def refused(text, change):
            rc, out, err, where = call("other-cov", change=change)
            self.assertEqual((rc, out, where.exists()), (2, "", False), err)
            self.assertRegex(err, rf"\AREFUSED: [^\n]*{text}[^\n]*\n\Z")
        files = another("larger")
        for k in files:
            refused("not at its pinned sha256: ", options(files, **{k: "0" * 64}))

        def last_bit(which, arrays):
            arrays["f"][7] = np.nextafter(arrays["f"][7], 1)
        refused("f isn't that of version 2's present file: without.npz", options(another("f", last_bit)))
        refused("f is not the same in both files", options(another("f1", lambda w, a: last_bit(w, a) if w == "with" else None)))

        def asymmetric(which, arrays):
            arrays["C_resp" if which == "without" else "C_e"][0, 1] *= 1.01
        refused("not finite and symmetric", options(another("asymmetric", asymmetric)))
        refused("the shifts are of another covariance", options(another("model", lambda w, a: a.update(C_resp=a["C_resp"] * 1.01) if w == "without" else None)))

    def test_all_three_or_none(self):
        full = {"--runs": "a", "--list": "b", "--list-sha256": "c", "--pairs": "c", "--events": "d", "--out": "e"}
        three = {f"--{k}{x}": f"/{k}" for k in V.COVARIANCE for x in ("", "-sha256")}
        flat = lambda d: [x for pair in d.items() for x in pair]
        for argv in [flat({**full, **{k: v for k, v in three.items() if k != gone}}) for gone in three] + [["--only-135", *flat(three)], flat({**full, **three, "--with": "with"}),
                                                                                                        flat({**full, **three}) + ["--with", "/x"]]:
            rc, out, err = H.quietly(lambda: V.main(argv))
            self.assertEqual((rc, out, err[:6]), (2, "", "usage:"), argv)


class Values(unittest.TestCase):
    def test_every_value_of_every_iteration(self):
        """Missing fraction, RMS of the bias, chi2, p, largest |z| and the flag, with both matrices, for all 36 unfoldings."""
        out, prior = good()[0], {s: prior_by_hand(s) for s in SPLITS}
        matrices = {t: covariances(t) for t in (GIBUU, TILT)}
        self.assertEqual(set(out["table"]), {f"{a}/{t}/s{s}" for a, t, s in H.DECLARED})
        n = 0
        for (arm, truth, s), name in NAMES.items():
            arrays, _ = H.load(runs()["runs"] / name)
            true, rows = sixteen(arrays["xtrue_flat"]), out["table"][f"{arm}/{truth}/s{s}"]["per_k"]
            self.assertEqual([r["k"] for r in rows], list(range(1, ITERS[arm] + 1)))
            for r, got, pull in zip(rows, arrays["X16_push"], arrays["X16_pull"]):
                np.testing.assert_allclose([r["rho"], r["rho_pull"]], [missing(got, true, prior[s]), missing(pull, true, prior[s])], rtol=1e-7, err_msg=name)
                np.testing.assert_allclose(r["rms_b"], math.sqrt(sum(((g - t) / p)**2 for g, t, p in zip(got, true, prior[s])) / 16), rtol=1e-9)
                for m, x in (("without", r), ("with", r["with_the_added_term"])):
                    C, b = matrices[truth][m], got / true - 1
                    chi2 = float(b @ np.linalg.inv(C) @ b)
                    p, z = stats.chi2.sf(chi2, 16), np.abs(b) / np.sqrt(np.diag(C))
                    np.testing.assert_allclose([x["chi2"], x["max_abs_z"]], [chi2, z.max()], rtol=1e-6)
                    np.testing.assert_allclose(x["p"], p, rtol=1e-5, atol=1e-15)
                    self.assertEqual(x["flagged"], bool(p < 0.01 or z.max() > 2))
                    n += 1
        self.assertEqual(n, 2 * (30 * 50 + 6 * 2))

    def test_each_unfolding_gets_the_prior_of_its_own_split(self):
        """The five made-up priors are equal, because every fine cell has events in both halves. So here they are given five sizes."""
        real, size = V.priors, {s: 1 + 0.02 * i for i, s in enumerate(SPLITS)}
        rc, _, err, where = call("priors", V__priors=lambda events, M: {s: x * size[s] for s, x in real(events, M).items()})
        self.assertEqual((rc, err), (0, ""))
        table = json.loads((where / "readout.json").read_text())["table"]
        for (arm, truth, s), name in NAMES.items():
            arrays, _ = H.load(runs()["runs"] / name)
            want = missing(arrays["X16_push"][1], sixteen(arrays["xtrue_flat"]), prior_by_hand(s) * size[s])
            np.testing.assert_allclose(table[f"{arm}/{truth}/s{s}"]["per_k"][1]["rho"], want, rtol=1e-7)

    def test_the_last_iteration_is_the_products_cross_section(self):
        for name in NAMES.values():
            arrays, _ = H.load(runs()["runs"] / name)
            np.testing.assert_allclose(arrays["X16_push"][-1], sixteen(arrays["xsec_flat"]), rtol=1e-12)

    def test_the_limits_and_the_primary_readings(self):
        out = good()[0]
        rd, rho = out["readings"], lambda a, t, s, k: out["table"][f"{a}/{t}/s{s}"]["per_k"][k - 1]["rho"]
        t99 = stats.t.ppf(1 - 0.01 / 20, 4)
        for arm in ("MU", "MW", "MO", "SO"):
            x = [rho(arm, GIBUU, s, 50) - rho("B0", GIBUU, s, 50) for s in SPLITS]
            limit = max(0.05, t99 * math.sqrt(sum((v - sum(x) / 5)**2 for v in x) / 4))
            self.assertAlmostEqual(rd["floor"]["bars"][arm], limit, 9)
            for t in (GIBUU, TILT):
                d = rho(arm, t, SPLITS[0], 50) - rho("B0", t, SPLITS[0], 50)
                word = "lowers the limit" if d <= -limit else "raises the limit" if d >= limit else "no effect"
                self.assertTrue(rd["TR-1"][t][arm].startswith(word), (t, arm))
                self.assertAlmostEqual(rd["resolution"][t][arm]["Delta"], d, 12)
        x = [rho("OP", GIBUU, s, 2) for s in SPLITS]
        limit = max(0.05, t99 * math.sqrt(sum((v - sum(x) / 5)**2 for v in x) / 4))
        self.assertAlmostEqual(rd["floor"]["bars"]["OP"], limit, 9)
        for t in (GIBUU, TILT):
            self.assertEqual(rd["TR-2"][t] == "step 2 carries the truth", abs(rho("OP", t, SPLITS[0], 2)) < limit)
        self.assertAlmostEqual(rd["floor"]["delta_t"], 0.0211, 4)

    def test_the_rows_for_the_note(self):
        out = good()[0]
        x, b0 = out["for_the_note"], {t: out["table"][f"B0/{t}/s{SPLITS[0]}"]["per_k"] for t in (GIBUU, TILT)}
        for t, rows in b0.items():
            self.assertEqual(x["sec_4_1_missing_fractions"][t]["rho"], rows[4]["rho"])
            rms = {r["k"]: r["rms_b"] for r in rows}
            low = min((k for k in rms if k > 5), key=rms.get)
            got = x["sec_3_1_five_to_fifty"][t]
            self.assertEqual((got["rms_b_5"], got["smallest_rms_b_6_to_50"], got["at"]), (rms[5], rms[low], low))
            self.assertAlmostEqual(got["share_removed"], (rms[5] - rms[low]) / rms[5], 12)
        self.assertEqual(x["sec_4_4_gibuu_missed_events"]["limit"], out["readings"]["floor"]["bars"]["MO"])
        self.assertEqual(x["sec_4_4_tilt_second_classifier"]["rho_OP"], out["table"][f"OP/q3/s{SPLITS[0]}"]["per_k"][1]["rho"])
        self.assertEqual(x["sec_4_4_tilt_second_classifier"]["limit"], out["readings"]["floor"]["bars"]["OP"])

    def test_the_record(self):
        out, words, where = good()
        s, m = runs(), H.made_up()
        self.assertEqual(sorted(p.name for p in where.iterdir()), ["readout.json", "readout.txt"])
        self.assertEqual((where / "readout.txt").read_text(), words)
        given = out["inputs_sha256"]
        self.assertEqual(given["products"], sums_of(s["runs"]))
        self.assertEqual((given["events"], given["pairs"]), (T.sha256_path(m.events), {str(k): v for k, v in s["sums"].items()}))
        self.assertEqual(given["covariance"], {k: T.sha256_path(REPO / v[0]) for k, v in V.COVARIANCE.items()})
        for rel, sha in out["code_sha256"].items():
            self.assertEqual(T.sha256_path(REPO / rel), sha)
        self.assertLessEqual({f"nd-unfolding/{n}" for n in ("tier3/t3p139_read.py", "tier3/t3p139_probe.py", "tier3/t3p_read.py", "tier3/t3p_arms.py",
                                                            "prior_retention/prr_read.py", "closure139/read_grades.py", "fd_f0_regrade.py")}, set(out["code_sha256"]))
        c = out["controls"]
        self.assertEqual((len(c["C-PAIR"]["equal"]), len(c["C-X"]["equal"])), (5, 36))
        self.assertEqual(c["C-ZERO"]["half"], "the one that is unfolded")
        for k in SPLITS:
            t3 = [H.load(s["runs"] / NAMES[(a, GIBUU, k)])[1]["tier3"] for a in ARMS]
            self.assertEqual(c["C-ZERO"]["splits"][str(k)], {"events": t3[0]["zero_weight_events"], "largest_change": max(max(x["zero_weight_change"]) for x in t3)})
            self.assertGreater(t3[0]["zero_weight_events"], 0)
        for part in ("Rows of section 4:", "The same rows from the committed 135 MeV readout:", "in the half that is unfolded", *given["products"].values()):
            self.assertIn(part, words)

    def test_the_largest_change_of_all_variants_is_recorded(self):
        folder = tampered("largest", (("MO", GIBUU, SPLITS[1]), record(lambda m: m["tier3"].update(zero_weight_change=[0.0] * 15 + [5e-6]))))
        rc, _, err, where = call("largest", folder=folder)
        self.assertEqual((rc, err), (0, ""))
        self.assertEqual(json.loads((where / "readout.json").read_text())["controls"]["C-ZERO"]["splits"][str(SPLITS[1])]["largest_change"], 5e-6)

    def test_tier_3s_program_is_put_back(self):
        good()
        self.assertEqual((T.PRIMARY_SEED, T.FLOOR_SEEDS, T.P.closure_spec(GIBUU)[1]), (H.OLD_SPLITS[0], H.OLD_SPLITS[1:], H.esp.NULL_F["gibuu_cv"]))


class At135(unittest.TestCase):
    def test_the_committed_readings_come_out_again(self):
        rc, out, err = H.quietly(lambda: V.main(["--only-135"]))
        self.assertEqual((rc, err), (0, ""))
        for part in ("A7_gibuu: 0.1250", "q3: 0.1785", "lowers the limit (MO: lowers the limit, Delta -0.0685, limit 0.0500)", "with rho above 0 (rho 0.1020",
                     "smallest after that 0.06638 at 40, share removed 0.0763", "at 12, share removed 0.0104", "less than a tenth for both truths"):
            self.assertIn(part, out)

    def test_before_any_product_is_opened(self):
        opened = mock.Mock(side_effect=AssertionError)
        rc, _, err, out = call("order", V__check_135=mock.Mock(side_effect=V.Refusal("first")), V__load=opened, V__read_list=opened, V__priors=opened)
        self.assertEqual((rc, err, out.exists()), (2, "REFUSED: first\n", False))

    def test_changed_readings_or_quantities(self):
        data = (REPO / V.READOUT_135[0]).read_bytes()
        prr = V.R.check_inputs(REPO)
        V.check_135(data, prr)

        def refuses(text, f):
            d = json.loads(data)
            f(d)
            with self.assertRaisesRegex(V.Refusal, text):
                V.check_135(json.dumps(d).encode(), prr)
        refuses("not the committed ones", lambda d: d["readings"]["TR-1"]["q3"].update(MO="no effect?"))
        refuses("not the committed ones", lambda d: d["table"]["B0/q3/s991000"]["per_k"][49].update(rho=0.3))
        refuses("36 unfoldings", lambda d: d["table"].pop("OP/q3/s991000"))
        refuses("36 unfoldings", lambda d: d.update(verdict="INCOMPLETE"))


class Rows(unittest.TestCase):
    """Each outcome of the table in section 4, from made-up quantities."""

    @staticmethod
    def outcome(b0=0.3, mo=0.3, op=0.2, rms=None, at5=0.12, op_tilt=0.0):
        rms = rms or {}
        q = {}
        for arm, t, s in H.DECLARED:
            last = {"B0": b0, "MO": mo, "OP": op if t == GIBUU or op_tilt == 0.0 else op_tilt}.get(arm, b0)
            q[(arm, t, s)] = {"per_k": [{"k": k, "rho": at5 if k == 5 and arm == "B0" else last, "rho_R1": 0.0, "rho_R2": 0.0, "rms_b": rms.get((t, k), 1.0),
                                         "rms_perp": 0.0, "chi2": 1.0} for k in range(1, ITERS[arm] + 1)]}
        with H.made_up().settings(), N.at_139():
            return V.for_the_note(q, V.R.readings(q, {"s_F1": 0.0, "T_FD": 1.0}), SPLITS[0])

    def test_missing_fractions(self):
        for x, less in ((0.12, False), (0.05, False), (0.0499, True), (-0.0499, True), (-0.05, False), (0.0, True)):
            self.assertEqual(self.outcome(at5=x)["sec_4_1_missing_fractions"][TILT], {"rho": x, "print_as_less_than_0.05": less})

    def test_missed_events(self):
        for mo, word in ((0.249, "lowers the limit"), (0.251, "no effect"), (0.349, "no effect"), (0.351, "raises the limit")):
            self.assertEqual(self.outcome(mo=mo)["sec_4_4_gibuu_missed_events"]["outcome"], word)
        bounded = self.outcome(mo=0.29, op=0.28)["sec_4_4_gibuu_missed_events"]
        self.assertEqual((bounded["MO"], bounded["outcome"]), ("no effect (bounded by step 2)", "no effect"))

    def test_second_classifier(self):
        for op, word in ((0.051, "does not carry the truth, with rho above 0"), (0.049, "carries the truth"), (-0.049, "carries the truth"),
                         (-0.051, "does not carry the truth, with rho below 0")):
            self.assertEqual(self.outcome(op=op)["sec_4_4_tilt_second_classifier"]["outcome"], word)

    def test_five_to_fifty(self):
        both = "less than a tenth for both truths"
        self.assertEqual(self.outcome()["sec_3_1_five_to_fifty"]["outcome"], both)
        for rms, word in (({(GIBUU, 6): 0.901}, both), ({(TILT, 50): 0.899}, "a tenth or more: q3, 50 iterations"), ({(GIBUU, 6): 0.875}, "a tenth or more: A7_gibuu, 6 iterations"),
                          ({(GIBUU, 6): 0.8, (TILT, 7): 0.7}, "a tenth or more: q3, 7 iterations"), ({(GIBUU, 4): 0.5, (TILT, 1): 0.5}, both),
                          ({(GIBUU, 5): 1.2}, "a tenth or more: A7_gibuu, 6 iterations")):
            self.assertEqual(self.outcome(rms=rms)["sec_3_1_five_to_fifty"]["outcome"], word, rms)

    def test_undefined(self):
        for change in ({"mo": None}, {"op": None}, {"at5": None}):
            with self.assertRaises((V.Refusal, V.R.Stop)):
                self.outcome(**change)
        with self.assertRaisesRegex(V.Refusal, "a reading for the note is undefined"):
            self.outcome(op_tilt=None)


class Prior(unittest.TestCase):
    def test_the_half(self):
        for s in (*SPLITS, 0, 7):
            self.assertEqual(V.other_half(300, s).tolist(), [bool(splitmix_bit(i, s)) for i in range(300)])

    def test_events_on_the_edges_and_outside(self):
        """Both computations against the count by hand, with events exactly on edges, on the upper end, and outside."""
        import s5c_unfold
        m, rng = H.made_up(), np.random.default_rng(5)
        with np.load(m.events) as z:
            e = {k: z[k] for k in z.files}
        gen = e["MCgen"].astype(np.float64)
        for i, x in enumerate(H.EDGES):
            rows = rng.choice(len(gen), 900, replace=False)
            gen[rows, i] = rng.choice(np.r_[x, x[-1], x[-1] + 1, x[0] - 1], 900)
        e["MCgen"], e["denom_nd"] = gen, e["denom_nd"] + 1.0  # above 0 in every bin, so that every bin with an event counts
        path = H.ROOT / "edges.npz"
        np.savez(path, **e)
        inputs = s5c_unfold.load_inputs(path)
        with mock.patch.object(m, "events", path):
            for s in SPLITS[:2]:
                want = prior_by_hand(s)
                np.testing.assert_allclose(sixteen(V.prior_again(e, s)), want, rtol=1e-12)
                np.testing.assert_allclose(sixteen(V.prior_by_project(inputs, s)), want, rtol=1e-12)

    def test_c_p_can_fail(self):
        real = V.prior_again
        for factor, rc in ((1 + 1e-10, 2), (1 - 1e-10, 2), (1 + 1e-13, 0)):
            def other(e, s, f=factor):
                return real(e, s) * (f if s == SPLITS[3] else 1)
            got = call("c-p", V__prior_again=other)
            self.assertEqual(got[0], rc, factor)
            if rc:
                self.assertEqual(got[2], f"REFUSED: C-P: the two computations of the prior differ: split {SPLITS[3]}\n")

    def test_no_events_in_a_cell(self):
        rc, _, err, _ = call("no-prior", V__prior_by_project=lambda i, s: np.zeros(len(CELL)))
        self.assertEqual((rc, err), (2, f"REFUSED: C-FIN: a prior cell value is not positive: split {SPLITS[0]}\n"))


class Refusals(unittest.TestCase):
    def refused(self, text, *edits, **more):
        name = self._testMethodName
        if edits:
            more["folder"] = tampered(name, *edits)
        rc, out, err, where = call(name, **more)
        self.assertEqual((rc, out, where.exists()), (2, "", False), err)
        self.assertRegex(err, rf"\AREFUSED: [^\n]*{text}[^\n]*\n\Z")
        said = err.replace(str(H.ROOT), "")  # the random name of the test's folder can look like a number, such as 3e8
        self.assertNotRegex(said.replace("139.57", "").replace("1.0", ""), r"\d\.\d|\de[-+]?\d", "a number of the result in a refusal")

    # the list
    def test_the_list(self):
        good()
        lines = STATE["lines"]
        self.refused("not the one in the director's start", list_sha="0" * 64)
        self.refused("exactly the 36 products", listed=lines[1:])
        self.refused("exactly the 36 products", listed=lines + [f"{'0' * 64}  B0/q3/t3p_B0_q3_s2170401.npz"])
        self.refused("named twice", listed=lines + lines[:1])
        self.refused("a line is not", listed=[lines[0].replace("  ", " ")] + lines[1:])

    def test_another_sum_a_missing_file_or_a_link(self):
        good()
        lines = list(STATE["lines"])
        self.refused("sha256 is not the listed one: B0/A7_gibuu", listed=["0" * 64 + lines[0][64:]] + lines[1:])
        folder = tampered("gone")
        path = folder / NAMES[("SO", TILT, SPLITS[0])]
        path.unlink()
        self.refused("missing, or a symbolic link: SO/q3", folder=folder, listed=lines)
        path.symlink_to(runs()["runs"] / NAMES[("SO", TILT, SPLITS[0])])
        self.refused("missing, or a symbolic link: SO/q3", folder=folder, listed=lines)

    def test_a_cut_file(self):
        folder = tampered("cut")
        path = folder / NAMES[("MW", GIBUU, SPLITS[2])]
        data = path.read_bytes()[:-200]
        path.unlink()
        path.write_bytes(data)
        self.refused("arrays or meta cannot be read .*MW/A7_gibuu", folder=folder)

    # the products' records
    def test_the_records(self):
        def t3(**new):
            return record(lambda m: m["tier3"].update(new))

        def top(**new):
            return record(lambda m: m.update(new))
        task = ("MU", GIBUU, SPLITS[1])
        for text, change in (
                ("t3p139_probe.py is not the one here", record(lambda m: m["tier3"]["code_sha256"].update({"t3p139_probe.py": "0" * 64}))),
                ("T3 code digests", record(lambda m: m["tier3"]["code_sha256"].update({"t3p_arms.py": "0" * 64}))),
                ("tier3 rules_sha256", t3(rules_sha256={"TRUE-WEIGHTS-139.md": N.RULES_SHA256["TRUE-WEIGHTS-139.md"]})),
                ("tier3 eavail_definition", t3(eavail_definition={"name": "135", "mass_pi_pm_gev": 0.135})),
                ("tier3 bank_cv_sha256", t3(bank_cv_sha256="0" * 64)), ("input_npz_sha256", top(input_npz_sha256="0" * 64)),
                ("bkg_dump_sha256", top(bkg_dump_sha256="0" * 64)), ("tier3 block", t3(arm="MW")), ("seed or split key", top(pseudo_seed=SPLITS[2])),
                ("the hypothesis is not", record(lambda m: m["hypothesis"].update(sha256="0" * 64))), ("development", top(development={"expectation": 0.1234})),
                ("C-ARM MU", record(lambda m: m["tier3"]["evidence"]["fill_all_one"].__setitem__(3, False))),
                ("another form", t3(evidence="none")), ("t3p139_probe.py is not the one here", record(lambda m: m.pop("tier3")))):
            self.refused(text, (task, change))
        self.refused("the alternative is not", (("B0", TILT, SPLITS[0]), record(lambda m: m["alternative"].update(amplitude=0.2))))
        self.refused("C-ARM MO", (("MO", GIBUU, SPLITS[0]), record(lambda m: m["tier3"]["evidence"]["max_rel_oracle"].__setitem__(-1, 1e-3))))
        self.refused("the product's code digests", (task, record(lambda m: m["code_sha256"].update({"s5p_truths.py": "0" * 64}))))

    def test_c_zero(self):
        n = H.load(runs()["runs"] / NAMES[("MO", GIBUU, SPLITS[0])])[1]["tier3"]["zero_weight_events"]
        for text, new in (("above the limit", {"zero_weight_change": [0.0] * 15 + [1.01e-5]}), ("sixteen changes", {"zero_weight_change": [0.0] * 15}),
                          ("sixteen changes", {"zero_weight_change": [0.0] * 15 + [-1e-9]}), ("sixteen changes", {"zero_weight_change": [0.0] * 15 + [float("nan")]}),
                          ("sixteen changes", {"zero_weight_change": [0.0] * 15 + [float("inf")]}),
                          ("sixteen changes", {"zero_weight_change": [0.0] * 15 + [False]}), ("sixteen changes", {"zero_weight_events": -1}),
                          ("sixteen changes", {"zero_weight_events": True}), ("does not fit", {"zero_weight_events": 0}),
                          ("count different numbers", {"zero_weight_events": n + 1})):
            self.refused("C-ZERO: .*" + text, (("MO", GIBUU, SPLITS[0]), record(lambda m: m["tier3"].update(new))))
        self.refused("C-ZERO: .*does not fit", (("MO", TILT, SPLITS[0]), record(lambda m: m["tier3"].update(zero_weight_events=1))))

    def test_an_array_is_not_finite_or_has_another_shape(self):
        def nan(x):
            x = x.copy()
            x.flat[5] = np.nan
            return x
        self.refused("C-FIN: a non-finite array", (("B0", TILT, SPLITS[0]), {"xtrue_flat": nan}))
        self.refused("X16_push", (("B0", TILT, SPLITS[0]), {"X16_push": lambda x: x[:-1]}))

    def test_a_true_cell_value_of_zero(self):
        def none_in_r03(x):
            return np.where(CELL.reshape(x.shape) == 3, 0, x)
        edits = [((arm, TILT, SPLITS[0]), {"xtrue_flat": none_in_r03}) for arm in ARMS]
        self.refused("C-FIN: a true cell value is not positive: t3p_B0_q3", *edits)

    # C-PAIR and C-X
    def test_c_pair(self):
        self.refused(f"C-PAIR: not equal, the study stops: pair_gibuu_cv_half_s{SPLITS[3]}", (("B0", GIBUU, SPLITS[3]), {"xs_k5": one_ulp}))

    def test_c_pair_uses_the_fifth_iteration(self):
        with np.load(runs()["runs"] / NAMES[("B0", GIBUU, SPLITS[0])]) as z:
            last = z["xsec_flat"]
        self.refused("C-PAIR: not equal", (("B0", GIBUU, SPLITS[0]), {"xs_k5": lambda x: last}))

    def test_a_half_simulation_file(self):
        s = runs()
        pairs, sums = H.ROOT / "pairs-read", dict(s["sums"])
        shutil.rmtree(pairs, ignore_errors=True)
        shutil.copytree(s["pairs"], pairs)
        path = pairs / f"pair_gibuu_cv_half_s{SPLITS[4]}.npz"
        edit(path, {"xsec_flat": one_ulp})
        self.refused("sha256 is not the listed one: pair_", pairs=pairs)
        sums[SPLITS[4]] = T.sha256_path(path)
        self.refused("C-PAIR: not equal", pairs=pairs, pair_sums=sums)
        path.unlink()
        self.refused("missing, or a symbolic link: pair_", pairs=pairs)

    def test_c_x(self):
        for arm, s in (("OP", SPLITS[4]), ("MU", SPLITS[0]), ("B0", SPLITS[2])):
            self.refused(f"C-X: the truth is not equal, the study stops: {arm}, pair_gibuu_cv_half_s{s}", ((arm, GIBUU, s), {"xtrue_flat": one_ulp}))
        for arm in ("MU", "OP"):
            self.refused(f"C-X: the tilt's truths are not equal, the study stops: {arm}", ((arm, TILT, SPLITS[0]), {"xtrue_flat": one_ulp}))

    # C-TRACE, C-RECO
    def test_c_trace_and_c_reco(self):
        def at(k, factor=1 + 1e-10):
            def change(x):
                x = x.copy()
                x[k, 7] *= factor
                return x
            return change
        for k in (4, 9, 19, 49):
            self.refused(f"C-TRACE at k = {k + 1}", (("MW", TILT, SPLITS[0]), {"X16_push": at(k)}))
        self.refused("C-TRACE at k = 2", (("OP", TILT, SPLITS[0]), {"X16_push": at(1)}))
        self.refused("C-RECO R16_D", (("SO", GIBUU, SPLITS[1]), {"R16_D": lambda x: x * (1 + 1e-10)}))

    # the files the program names
    def test_the_event_file(self):
        m = H.made_up()
        other = H.ROOT / "other-events.npz"
        other.write_bytes(m.events.read_bytes() + b"\0")
        self.refused("not version 2's event file", change={"--events": other})
        link = H.ROOT / "link-events.npz"
        if not link.is_symlink():
            link.symlink_to(m.events)
        self.refused("symbolic link: --events", change={"--events": link})
        self.refused("missing, or a symbolic link: --events", change={"--events": H.ROOT / "none.npz"})

    def test_a_pinned_file_changed(self):
        bad = "0" * 64
        self.refused("not at its pinned sha256: .*TRUE-WEIGHTS-139-CLARIFICATION-1.md", N__RULES_SHA256={**N.RULES_SHA256, "TRUE-WEIGHTS-139-CLARIFICATION-1.md": bad})
        self.refused("not at its pinned sha256: .*readout.json", V__READOUT_135=(V.READOUT_135[0], bad))
        for k in V.TIER3_READERS:
            self.refused(f"not at its pinned sha256: {k}", V__TIER3_READERS={**V.TIER3_READERS, k: bad})
        for k in V.COVARIANCE:
            self.refused("not at its pinned sha256: ", V__COVARIANCE={**V.COVARIANCE, k: (V.COVARIANCE[k][0], bad)})
        self.refused("FD-PRR's readout", R__INPUT_PINS={k: bad for k in V.R.INPUT_PINS})
        self.refused("fd_f0_regrade.py", G__FD_SHA=bad)
        real = N.at_139
        with H.made_up().settings():
            pins = {**N.CODE_PINS, "nd-unfolding/s5n_pseudo.py": bad}
        with mock.patch.object(H.MadeUp, "settings", lambda m, _real=H.MadeUp.settings: Both(_real(m), mock.patch.object(N, "CODE_PINS", pins))):
            self.refused("not at its pinned sha256: nd-unfolding/s5n_pseudo.py")
        self.assertIs(N.at_139, real)

    def test_the_covariances_own_check(self):
        """C-CT: read_grades.py's values at 135 MeV."""
        self.refused("135 MeV check, the values of q3", G__P_LIMIT=1e-9)

    def test_the_matrix(self):
        real, version_2 = V.G.covariance, (REPO / V.COVARIANCE["without"][0]).read_bytes()

        def bigger(files):  # a shift that is larger than the matrix it is taken out of; only for version 2's files
            c = real(files)
            return dict(c, S=c["S"] * 100) if files["without"][1] == version_2 else c
        self.refused("not positive definite: A7_gibuu", G__covariance=bigger)

    def test_larger_with_the_added_term(self):
        real = V.matrices

        def swapped(files):
            mats, f, ct = real(files)
            return {t: {"without": m["with"], "with": m["without"]} for t, m in mats.items()}, f, ct
        self.refused("fault, goes to the director: larger with the added term", V__matrices=swapped)

    def test_an_absolute_value_in_the_output(self):
        """A cell's true value, prior or result, also as its ratio to version 2's value: the leak guard ends the program with 3 before anything is written."""
        real = V.R.quantities
        with np.load(REPO / V.COVARIANCE["without"][0]) as z:
            f = z["f"]
        for value in (lambda a, X, P: X[4], lambda a, X, P: X[4] / f[4], lambda a, X, P: P[9] / f[9], lambda a, X, P: a["X16_push"][1][2] / f[2],
                      lambda a, X, P: a["X16_pull"][0][2] / f[2]):
            leaks = []

            def leaking(arrays, X, P, C, it):  # only the first unfolding, B0's: OP's own arrays hold X as well
                leaks.append(0.5 if leaks else float(value(arrays, X, P)))
                return dict(real(arrays, X, P, C, it), norm_push=[leaks[-1]])
            rc, out, err, where = call("leak", R__quantities=leaking)
            self.assertEqual((rc, out, where.exists()), (3, "", False))
            self.assertRegex(err, r"\AREFUSED leak guard: readout carries \d+ number")

    def test_an_unexpected_error_tells_only_its_type(self):
        self.refused("unexpected ZeroDivisionError: t3p139_read.py", R__quantities=mock.Mock(side_effect=ZeroDivisionError("0.1234")))

    def test_the_output_exists(self):
        out = H.ROOT / "exists"
        out.mkdir(exist_ok=True)
        (out / "keep").write_text("x")
        rc, _, err, _ = call("exists", change={"--out": out}, V__start=mock.Mock(side_effect=AssertionError))  # before anything is read
        self.assertEqual((rc, err, [p.name for p in out.iterdir()]), (2, f"REFUSED: exists: --out {out}\n", ["keep"]))

    def test_the_arguments(self):
        for argv in ([], ["--only-135", "--out", "x"], ["--runs", "a", "--list", "b", "--pairs", "c", "--events", "d", "--out", "e"], ["--only-135", "--only"],
                     ["--runs", "a", "--runs", "b", "--list", "b", "--list-sha256", "c", "--pairs", "c", "--events", "d", "--out", "e"]):
            rc, out, err = H.quietly(lambda: V.main(argv))
            self.assertEqual((rc, out, err[:6]), (2, "", "usage:"), argv)


class Both:
    """Two context managers as one, the second inside the first."""

    def __init__(self, *managers):
        self.managers, self.stack = managers, contextlib.ExitStack()

    def __enter__(self):
        for m in self.managers:
            self.stack.enter_context(m)

    def __exit__(self, *e):
        return self.stack.__exit__(*e)


class Text(unittest.TestCase):
    def test_nothing_absolute_is_printed(self):
        """No cell's cross section, true value or prior, and nothing of that size."""
        words = good()[1]
        self.assertNotRegex(words, r"e-[34]\d\b")


if __name__ == "__main__":
    unittest.main()
