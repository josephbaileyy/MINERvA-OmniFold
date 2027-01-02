#!/usr/bin/env python3
"""Tests of error_change.py and muon_change.py on invented numbers: no covariance, cross section or ratio of ours is opened.
    python3 -B test_change.py"""
import contextlib
import csv
import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import error_change as ec  # noqa: E402
import muon_change as mc  # noqa: E402

cv = mc.cv
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
NEW_RATIO = sha(b"made up")
GRID = (cv.SIDE_PT.size - 1, cv.PZ.size - 1)


def npz(**a) -> bytes:
    b = io.BytesIO()
    np.savez(b, **a)
    return b.getvalue()


def invented(g, n):
    """tier3-design's made-up covariances: R + s s^T, with error bars that differ by large factors."""
    A = g.normal(size=(n, n + 3)) * g.lognormal(0, 1, (n, 1))
    R = A @ A.T * g.uniform(.01, 1)
    s = g.normal(size=n) * g.lognormal(0, 1.5)
    C = R + np.outer(s, s)
    d = g.normal(size=n) * np.sqrt(np.diag(C))
    return R, (C + C.T) / 2, s, d * g.uniform(.01, .5) / np.sqrt(d @ np.linalg.solve(C, d))


class Core(unittest.TestCase):
    def test_E_limits_every_change(self):
        g = np.random.default_rng(5)
        for _ in range(300):
            n = int(g.integers(2, 30))
            R, C, s, d = invented(g, n)
            r, N = ec.change(C, s, d, range(n)), R + np.outer(s + d, s + d)
            E = np.sqrt(d @ np.linalg.inv(C) @ d)
            self.assertAlmostEqual(r["E"] / E, 1, 7)
            a = g.normal(size=(200, n))                                                     # 200 combinations, their errors before and after, straight from the definition
            moved = np.sqrt(np.einsum("ai,ij,aj->a", a, N, a) / np.einsum("ai,ij,aj->a", a, C, a)) - 1
            w = r["any_combination"]
            self.assertLessEqual(max(w["largest_increase"], w["largest_decrease"]), E * (1 + 1e-7))
            self.assertLessEqual(moved.max(), w["largest_increase"] + 1e-9)
            self.assertLessEqual(-moved.min(), w["largest_decrease"] + 1e-9)
            y = g.normal(size=n)
            chi = (y @ np.linalg.solve(N, y)) / (y @ np.linalg.solve(C, y))
            self.assertTrue(r["chi2_between"][0] - 1e-7 <= chi <= r["chi2_between"][1] + 1e-7)
            want = np.sqrt(np.diag(N) / np.diag(C)) - 1
            np.testing.assert_allclose([b["fraction"] for b in r["error_bars"]["each"]], want, atol=1e-10)
            np.testing.assert_allclose(ec.new_covariance(C, s, d), N, rtol=1e-9, atol=1e-12 * np.abs(N).max())

    def test_by_hand(self):
        # C = diag(4, 9), s = (0, 0), d = (1, 1.5): E = sqrt(1/4 + 1/4); errors sqrt(5)/2 and sqrt(11.25)/3
        r = ec.change(np.diag([4., 9.]), [0, 0], [1, 1.5], ["a", "b"])
        self.assertAlmostEqual(r["E"], .5 ** .5, 12)
        self.assertFalse(r["E_at_most_0.1"])
        for b in r["error_bars"]["each"]:
            self.assertAlmostEqual(b["fraction"], 1.25 ** .5 - 1, 12)
        self.assertEqual(r["error_bars"]["more_than_a_tenth"], ["a", "b"])
        # one error grows by 2 %, the other falls by 29 %: the largest increase and the largest change are two bins
        b = ec.change(np.diag([1., 2.]), [0, 1], [.2, -1], "ab")["error_bars"]
        self.assertEqual((b["largest_increase"]["bin"], b["largest_change"]["bin"], b["more_than_a_tenth"]), ("a", "b", ["b"]))
        # s = 1 inside C = 2, d = -1: the term goes, the error falls from sqrt 2 to 1
        r = ec.change([[2.]], [1.], [-1.], ["a"])
        self.assertAlmostEqual(r["error_bars"]["largest_change"]["fraction"], .5 ** .5 - 1, 12)
        self.assertIsNone(r["error_bars"]["largest_increase"])
        # exactly a tenth is not more than a tenth, whatever the last digit does, and it's handed to a person
        for d, e in ((.1, 1.1), (-.1, .9)):
            r = ec.change([[1.]], [1.], [d], ["a"])
            self.assertAlmostEqual(r["any_combination"]["largest_increase" if d > 0 else "largest_decrease"], .1, 12)
            self.assertEqual(r["decide_by_hand"], ["E", "a"])
        self.assertEqual(ec.change([[1.]], [1.], [.1], ["a"])["error_bars"]["more_than_a_tenth"], [])
        for d, far in ((.1001, True), (.0999, False), (-.1001, True), (-.0999, False)):
            r = ec.change([[1.]], [1.], [d], ["a"])
            self.assertEqual((r["decide_by_hand"], bool(r["error_bars"]["more_than_a_tenth"]), r["E_at_most_0.1"]), ([], far, not far))

    def test_what_cannot_be_is_refused(self):
        """compute-prep's case: C - s s^T has the eigenvalue -7e-10, which a fixed limit let pass. Just inside the limit it's accepted."""
        C = np.array([[1, 1 - 1e-10], [1 - 1e-10, 1]])
        for s, d in ((2e-5, -5e-7), (2e-5, 5e-7)):
            with self.assertRaisesRegex(SystemExit, "negative direction"):
                ec.change(C, [s, -s], [d, -d], "ab")
        s = .999 * np.sqrt(1e-10 / 2)
        self.assertLess(ec.change(C, [s, -s], [s * .01, -s * .01], "ab")["E"], .011)
        # compute-prep's second case: the two bins with the bad condition number aren't the ones with the shift, which is too long by less than the rounding allowed for them
        C, s = np.eye(205), np.zeros(205)
        C[0, 1] = C[1, 0] = 1 - 2 / 330001
        s[2:4] = np.sqrt((1 + 5e-8) / 2)
        with self.assertRaisesRegex(SystemExit, "not resolved here"):
            ec.change(C, s, -s, range(205))
        with mock.patch.object(ec.np.linalg, "solve", lambda a, b, f=np.linalg.solve: f(a, b) * (1 - 1e-7 if np.array_equal(b, s) else 1)), self.assertRaisesRegex(SystemExit, "negative direction"):
            ec.change(C, s, -s, range(205))                                             # if that stop let it pass, the next one holds it
        s[2:4] = np.sqrt((1 - 5e-8) / 2)
        self.assertAlmostEqual(ec.change(C, s, -s, range(205))["any_combination"]["largest_decrease"], 1 - 5e-8 ** .5, 6)
        # the two stops behind it, with a wrong new covariance put in
        C, s, d = np.diag([1., 1.]), np.array([.5, 0]), np.array([.05, 0])
        for N, why in ((np.diag([1., -.01]), "negative direction"), (np.array([[1, 1.01], [1.01, 1]]), "negative direction"), (np.diag([1.3, 1.]), "more than E allows"), (np.diag([.8, 1.]), "more than E allows")):
            with mock.patch.object(ec, "new_covariance", lambda *a: N), self.assertRaisesRegex(SystemExit, why):
                ec.change(C, s, d, "ab")
        with self.assertRaisesRegex(SystemExit, "precisely enough"):
            ec.change(np.array([[1, 1 - 1e-13], [1 - 1e-13, 1]]), [0, 0], [0, 0], "ab")

    def test_unit_drops_out_and_no_change_is_zero(self):
        _, C, s, d = invented(np.random.default_rng(1), 12)
        a, b = ec.change(C, s, d, range(12)), ec.change(C * 1e-78, s * 1e-39, d * 1e-39, range(12))
        self.assertAlmostEqual(a["E"], b["E"], 10)
        np.testing.assert_allclose([x["new"] * 1e-39 for x in a["error_bars"]["each"]], [x["new"] for x in b["error_bars"]["each"]], rtol=1e-10)
        z = ec.change(C, s, d * 0, range(12))
        self.assertEqual((z["E"], z["error_bars"]["largest_increase"], z["error_bars"]["more_than_a_tenth"]), (0.0, None, []))
        self.assertTrue(z["E_at_most_0.1"])

    def test_inverse_is_described(self):
        """Two bins that nearly always move together: a tiny difference between them gives a large E, and the output shows which eigenvalue it comes from."""
        C = np.array([[1, 1 - 1e-5], [1 - 1e-5, 1]])
        i = ec.change(C, [0, 0], [1e-3, -1e-3], "ab")["inverse"]
        self.assertAlmostEqual(i["smallest_eigenvalue_of_correlation"], 1e-5, 12)
        self.assertAlmostEqual(i["condition_number_of_correlation"] / 2e5, 1, 4)
        self.assertEqual(i["eigenvalues_above"], {"1e-06": 2, "1e-05": i["eigenvalues_above"]["1e-05"], "0.0001": 1, "0.001": 1, "0.01": 1})
        self.assertGreater(i["E_from_eigenvalues_above"]["1e-06"], .4)
        self.assertLess(i["E_from_eigenvalues_above"]["0.0001"], 1e-6)

    def test_refusals(self):
        _, C, s, d = invented(np.random.default_rng(2), 6)
        bad = np.array(d)
        bad[0] = np.nan
        for what, args in {"negative direction": (C, s * 100, d, range(6)), "label twice": (C, s, d, [1] * 6), "shapes": (C, s[:5], d, range(6)), "not finite": (C, s, bad, range(6)),
                           "not symmetric": (C + np.triu(C, 1) * .1, s, d, range(6)), "can't be inverted": (np.ones((2, 2)), [0, 0], [0, 1], "ab")}.items():
            with self.subTest(what), self.assertRaisesRegex(SystemExit, what):
                ec.change(*args)

    def test_from_a_file(self):
        _, C, s, d = invented(np.random.default_rng(3), 5)
        with tempfile.TemporaryDirectory() as t:
            raw, t = npz(**{"a/with/C": C, "a/with/s": s, "a/with/d": d, "a/with/labels": np.array(list("abcde"))}), Path(t)
            (t / "c.npz").write_bytes(raw)
            out, err = run(ec.main, "--cases", t / "c.npz", "--expect-sha256", sha(raw), "--out", t / "out")
            self.assertIsNone(err)
            r = json.loads((t / "out/change.json").read_text())
            self.assertEqual(r["cases"], json.loads(json.dumps({"a/with": ec.change(C, s, d, "abcde")})))
            self.assertNotIn(f"{r['cases']['a/with']['E']:.3g}", out)
            self.assertIn("output folder exists", run(ec.main, "--cases", t / "c.npz", "--expect-sha256", sha(raw), "--out", t / "out")[1])
            self.assertIn("another one", run(ec.main, "--cases", t / "c.npz", "--expect-sha256", "0" * 64, "--out", t / "no")[1])
            raw = npz(**{"a/C": C, "a/s": s, "a/d": d})
            (t / "c.npz").write_bytes(raw)
            self.assertIn("for every case", run(ec.main, "--cases", t / "c.npz", "--expect-sha256", sha(raw), "--out", t / "no")[1])
            self.assertFalse((t / "no").exists())


def run(main, *argv):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["x", *map(str, argv)]), contextlib.redirect_stdout(out):
        try:
            main()
            return out.getvalue(), None
        except SystemExit as e:
            return out.getvalue(), str(e)


def world(**fault):
    """Four runs and a covariance with the real bins, arguments and input checksums, and invented values."""
    g = np.random.default_rng(7)
    base = np.outer(np.exp(-np.arange(GRID[0]) / 9), 1 + np.arange(GRID[1]) / 7) * 1e-39
    x = {k: base * (1 + .04 * g.standard_normal(GRID)) for k in cv.GENERATORS}
    fine = {mc.TWO: x["gibuu"], mc.TWO + "_corrected": x["gibuu"] * (1 + .002 * g.standard_normal(GRID))}
    fine |= {mc.FIVE: base, mc.FIVE + "_corrected": base}
    f = cv.bins(base)
    S = np.array([cv.bins(v) / f - 1 for v in x.values()])
    A = g.normal(size=(205, 400)) * .03 / 20
    C_e, D, model, ff = A @ A.T, np.diag(np.full(205, .02 ** 2)), cv.va.mirrored(S.T @ S), np.outer(f, f)
    V = {"without": C_e + model, "with": C_e + D + model}
    c = {"f": f, "S_generators": S, "part/choice of generator": model * ff, **{f"V_{k}": cv.va.mirrored(v) * ff for k, v in V.items()}}
    for v, M in cv.views().items():
        c |= {f"{v}/V_{k}": cv.va.mirrored(M @ (V[k] * ff) @ M.T) for k in V}
    want = list(csv.DictReader(io.StringIO((mc.HERE / "runs-gibuu.tsv").read_text()), delimiter="\t", quoting=csv.QUOTE_NONE))
    for r in want:
        r["shared"] = json.dumps([[k, p, (NEW_RATIO if r["run"].endswith("_corrected") else mc.OLD_RATIO) if k == "--ratio" else h] for k, p, h in json.loads(r["shared"])])
    rows, b = [], io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t:
        for r in want:
            n = r["run"]
            at = {k: (f"/dev/shm/x/{h}/{p.rsplit('/', 1)[-1]}", h) for k, p, h in json.loads(r["shared"])}
            argv = json.loads(r["argv"])
            for k in ("--npz", "--bkg", "--ratio"):
                argv += [k, at[k][0], f"--expect-{k[2:]}-sha256", at[k][1]]
            argv += ["--out", f"/dev/shm/x/work/{n}/product/{n}.npz"]
            d = {k: sha(f"{n} {k}".encode()) for k in ("w", "weights", "product")}
            d["xsec"] = mc.XSEC.get(n, sha(n.encode()))
            d["w"] = mc.WEIGHTS.get(n, d["w"])
            rec = {"verdict": "PASS", "controls": {"side": {"pass": True}}, "w_sha256": d["w"], "xsec_sha256": d["xsec"], "weights": {"sha256": d["weights"]},
                   "product": {"sha256": d["product"]}, "writer": r["writer"], "writer_argv": argv, "variables": r["variables"].split(",")}
            side = npz(xsec=fine[n], edges_pt=cv.SIDE_PT, edges_pz=cv.PZ, meta=np.array(json.dumps({"w_sha256": d["w"], "product_sha256": d["product"]})))
            rec["side"] = {"sha256": sha(side)}
            row = {"run": n, "class": r["class"], "state": "PASS", "seconds": "1", "w_sha256": d["w"], "xsec_sha256": d["xsec"], "weights_sha256": d["weights"], "own_wt_sha256": "-"}
            for k, change in fault.get("runs", {}).items():
                if k == n:
                    change(rec, row)
            rows.append(row)
            files = {n: None, f"{n}/log.txt": b"", f"{n}/product": None, f"{n}/product/{n}.npz": b"", f"{n}/record.json": json.dumps(rec).encode()}
            files |= {f"{n}/record.added.npz": b"", f"{n}/record.union.npz": b""} if n.startswith("five_") else {f"{n}/record.side.npz": side}
            files |= {k: b"" for k in fault.get("more", ()) if k.startswith(n + "/")}
            for name, raw in files.items():
                if name in fault.get("absent", ()):
                    raw = b"closed"                          # opening it as a record or as a side file ends in another error than the stop that's asked for
                i = tarfile.TarInfo(name)
                i.type, i.size = (tarfile.DIRTYPE, 0) if raw is None else (tarfile.REGTYPE, len(raw))
                t.addfile(i, io.BytesIO(raw or b""))
    fault.get("cov", lambda c: None)(c)
    fault.get("list", lambda w: None)(want)
    tsv = lambda q: "\n".join("\t".join(r) for r in [list(q[0]), *(list(r.values()) for r in q)]) + "\n"  # noqa: E731
    return npz(**c), b.getvalue(), tsv(rows), tsv(want), c, fine


class Muon(unittest.TestCase):
    def go(self, cov_sha=None, **fault):
        cov, tar, tsv, runs, c, fine = world(**fault)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name)
        for n, raw in (("c.npz", cov), ("p.tar", tar), ("p.tsv", tsv.encode()), ("runs-gibuu.tsv", runs.encode())):
            (p / n).write_bytes(raw)
        with mock.patch.object(mc, "HERE", p), mock.patch.object(mc, "COV", cov_sha or sha(cov)):
            out, err = run(mc.main, "--tsv", p / "p.tsv", "--tar", p / "p.tar", "--expect-tar-sha256", sha(tar), "--covariance", p / "c.npz", "--out", p / "out")
        self.assertEqual((p / "out").exists(), err is None)
        return out, err, p / "out", c, fine

    def test_whole(self):
        out, err, o, c, fine = self.go()
        self.assertIsNone(err)
        self.assertIn("DONE", out)
        r = json.loads((o / "change.json").read_text())
        self.assertEqual(sorted(r["cases"]), sorted(f"{b}/{k}" for b in ("M205", "P-pT", "P-pz", "TOT") for k in ("with", "without")))
        self.assertEqual((r["corrected_ratio_sha256"], r["old_ratio_sha256"], [r["cases"][k]["bins"] for k in ("M205/with", "P-pT/with", "P-pz/with", "TOT/with")]),
                         (NEW_RATIO, mc.OLD_RATIO, [205, cv.PT.size - 1, cv.PZ.size - 1, 1]))
        # once more without the programs' formulas: today's covariance, less the old GiBUU term, plus the new one
        new = np.load(o / "new.npz")
        f, x0, x1 = c["f"], cv.bins(fine[mc.TWO]), cv.bins(fine[mc.TWO + "_corrected"])
        for k in ("with", "without"):
            V = c[f"V_{k}"] - np.outer(x0 - f, x0 - f) + np.outer(x1 - f, x1 - f)
            np.testing.assert_allclose(new[f"M205/{k}/C_new"], V, rtol=0, atol=1e-10 * np.abs(V).max())
            bar0, bar1 = np.sqrt(np.diag(c[f"V_{k}"])), np.sqrt(np.diag(V))
            each = r["cases"][f"M205/{k}"]["error_bars"]
            np.testing.assert_allclose([b["old"] for b in each["each"]], bar0, rtol=1e-12)
            np.testing.assert_allclose([b["new"] for b in each["each"]], bar1, rtol=1e-8)
            up = int(np.argmax(bar1 / bar0))
            self.assertEqual(each["largest_increase"]["bin"], mc.labels_205()[up])
            d = (x1 - x0) / bar0
            self.assertAlmostEqual(r["cases"][f"M205/{k}"]["E"] / np.sqrt(d @ np.linalg.solve(c[f"V_{k}"] / np.outer(bar0, bar0), d)), 1, 8)
            self.assertAlmostEqual(r["cases"][f"TOT/{k}"]["E"] / (abs((x1 - x0).sum()) / np.sqrt(c[f"V_{k}"].sum())), 1, 8)
            self.assertNotIn(f"{r['cases'][f'M205/{k}']['E']:.3g}", out)
        self.assertEqual(mc.labels_205()[0], f"pT {cv.PT[0]:g}-{cv.PT[1]:g}, p_par {cv.PZ[cv.KEEP[0]]:g}-{cv.PZ[cv.KEEP[0] + 1]:g} GeV/c")

    def test_an_old_run_off_stops_before_a_corrected_run_is_opened(self):
        new = [f"{k}_corrected/{f}" for k in (mc.FIVE, mc.TWO) for f in ("record.json", "record.side.npz")]       # their content is closed here: reading one would end in another error, not in this stop

        def off(key):
            def f(rec, row):
                rec[key] = row[key] = "0" * 64
            return f
        for run_, key in ((mc.FIVE, "xsec_sha256"), (mc.TWO, "xsec_sha256"), (mc.TWO, "w_sha256")):
            with self.subTest(run_ + key):
                self.assertIn("check 2", self.go(runs={run_: off(key)}, absent=new)[1])

        def shift(c):
            c["S_generators"] = np.array(c["S_generators"])
            c["S_generators"][2, 7] = np.nextafter(c["S_generators"][2, 7], 9)
        self.assertIn("check 3: the old run", self.go(cov=shift, absent=new)[1])

    def test_other_stops(self):
        n = mc.TWO + "_corrected"

        def ratio(rec, row):
            rec["writer_argv"] = [a.replace(NEW_RATIO, mc.OLD_RATIO) for a in rec["writer_argv"]]

        def threads(rec, row):
            i = rec["writer_argv"].index("--threads")
            rec["writer_argv"][i + 1] = "16"

        def more(*a):
            def f(rec, row):
                rec["writer_argv"][-2:-2] = a
            return f

        def expect(rec, row):
            i = rec["writer_argv"].index("--expect-npz-sha256")
            rec["writer_argv"][i + 1] = "0" * 64

        def place(rec, row):
            rec["writer_argv"][-1] = rec["writer_argv"][-1].replace(".npz", "_x.npz")

        def variables(rec, row):
            rec["variables"] = ["pt", "pz", "q3"]

        def twice(want):
            want.append(dict(want[3]))
        for what, kw in {"an option more": {n: more("--closure")}, "a second seed": {n: more("--estimator-seed", "43")}, "an old run's option": {mc.FIVE: more("--closure")},
                         "another expected sum": {n: expect}, "another product": {n: place}, "variables": {n: variables}}.items():
            with self.subTest(what):
                self.assertIn("aren't exactly the ones of runs-gibuu.tsv", self.go(runs=kw)[1])
        self.assertIn("doesn't list exactly the four runs", self.go(list=twice)[1])
        self.assertIn("archive's list of files", self.go(more=[f"{n}/other.npz"])[1])

        def failed(rec, row):
            rec["controls"]["side"]["pass"] = False

        def other(want):
            want[3]["argv"] = want[3]["argv"].replace('"42"', '"43"')

        def same(want):
            want[1]["shared"] = want[1]["shared"].replace(NEW_RATIO, sha(b"another"))

        def part(c):
            c["part/choice of generator"] = c["part/choice of generator"] * 1.0001
        for why, kw in {"--ratio is not the file": {"runs": {n: ratio}}, "arguments": {"runs": {n: threads}}, "verdict PASS, failed": {"runs": {mc.FIVE + "_corrected": failed}},
                        "differ in more than the ratio": {"list": other}, "not one old and one corrected": {"list": same}, "starting-shape part": {"cov": part}, "check 1": {"cov_sha": "0" * 64}}.items():
            with self.subTest(why):
                self.assertIn(why, self.go(**kw)[1])


if __name__ == "__main__":
    unittest.main()
