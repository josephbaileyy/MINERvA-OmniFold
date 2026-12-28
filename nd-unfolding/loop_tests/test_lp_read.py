"""Tests of lp_read.py on made-up products with known errors.

Run: python3 -B nd-unfolding/loop_tests/test_lp_read.py
The true cross section is 1 in every fine cell and a run's result is exp(c) everywhere, so ln(unfolded / true) = c in every bin of
every set, and the ratio of two runs' errors is the ratio of their c. Which c a run has is typed here. The controls have their own
tests (test_lp_probe.py); here they are a stand-in that passes, or fails where a test says so.
"""
import contextlib
import functools
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE))
import lp_read as Q  # noqa: E402

D, L = Q.D, Q.L
F = 65856
CELLS = {k: np.full(16, 0.05) for k in ("C_total", "minus_gibuu", "minus_nuwro")}
SPECTRA = {s: {"cells": list(range(42)) if s == "E_avail,W" else [i for i in range(49) if i % 7 or i < 28][:34], "rel_sigma": [0.05] * n}
           for s, n in (("E_avail,W", 42), ("E_avail,q3", 34))}
TODAY = 0.1  # c of today's runs: 2 in units of the uncertainty 0.05
BASE = {"today": TODAY, "untraced": TODAY, "startG": TODAY, "startW": TODAY, "plain": TODAY, "clusters": TODAY, "shuffled": TODAY,
        "truecols": TODAY, "cont": TODAY, "opS": 0.05, "opL": 0.04, "opR": 0.04, "opC": 0.04}


def level(t, c):
    """The c of one run: ``c`` maps (kind, truth, seed), (kind, truth) or kind to a number; networks default to 0.04."""
    for key in ((t.kind, t.truth, t.seed), (t.kind, t.truth), t.kind):
        if key in c:
            return c[key]
    return BASE.get(t.kind, 0.04)


ONES, FLAT = np.ones(F), dict(completeness=np.ones(F), flux=np.ones(14), data_pot=1.0, n_nucleons=1.0,
                              cell_of_fine=L.T._fine_map().astype(np.int64))


@functools.lru_cache(maxsize=None)
def product(five: float, ten: float) -> bytes:
    net = {"n_epochs": 2, "best_epoch": 2, "train_loss": [1.0, 0.5], "validation_loss": [1.0, 0.6], "seconds": 3.0}
    meta = {"lp": {"undefined_extra": 0, "evidence": {"models": [net]}}}
    with io.BytesIO() as b:
        np.savez_compressed(b, xsec_flat=np.full(F, np.exp(ten)), xtrue_flat=ONES, xs_k5=np.full(F, np.exp(five)),
                            xs_k10=np.full(F, np.exp(ten)), wt_det=ONES, wt_miss=ONES, meta=json.dumps(meta), **FLAT)
        return b.getvalue()


def write(root: Path, c: dict, seeds=3, no_d=False, leave_out=()):
    run = root / "run"
    shutil.rmtree(run, ignore_errors=True)
    (run / "prep").mkdir(parents=True)
    (run / "rates.json").write_text(json.dumps({"net_seeds": seeds}))
    (run / "manifest.json").write_text(json.dumps({"readers": {n: L.sha256_path(HERE / n) for n in ("lp_read.py", "lp_rules.py")}}))
    if no_d:
        (run / "prep" / "NO-D").write_text("x")
    for job in ("first", "trees", "nets"):
        log, lines = run / f"log-{job}", []
        log.mkdir()
        for t in L.todo(run, job):
            if t.tid in leave_out:
                continue
            f = L.product_path(run / "runs", t)
            f.parent.mkdir(parents=True, exist_ok=True)
            x = level(t, c)
            five, ten = x if isinstance(x, tuple) else (x, x)
            raw = product(five, ten)
            f.write_bytes(raw)
            lines.append(f"{hashlib.sha256(raw).hexdigest()}  {f.relative_to(run)}\n")
        (log / "SHA256SUMS").write_text("".join(lines))
        (log / ("STOP" if any(t.tid in leave_out for t in L.todo(run, job)) else "DONE")).write_text("x")
    return run


def passing(run, jobs, failed=()):
    c = {n: {"pass": True, "checked": 1, "largest_deviation": 0.0, "failed": [], "voids": []} for n in L.CONTROLS}
    for name, what, voids in failed:
        c[name].update({"pass": False, "failed": c[name]["failed"] + [what], "voids": sorted({*c[name]["voids"], *voids})})
    return {"controls": c}


class Read(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="lp-read-")
        cls.root = Path(cls.tmp.name)

    def read(self, c=None, failed=(), lost=(), **how):
        run = write(self.root, c or {}, leave_out=lost, **how)
        with mock.patch.object(L, "controls", lambda r, j: passing(r, j, failed)):
            return Q.read(run, CELLS, SPECTRA, lost)

    def verdicts(self, *a, **k):
        return {n: v["verdict"] for n, v in self.read(*a, **k)["tests"].items()}

    def test_nothing_changes_nothing_survives(self):
        res = self.read()
        self.assertEqual({n: v["verdict"] for n, v in res["tests"].items()}, dict.fromkeys("NADC", "ruled out"))
        self.assertAlmostEqual(res["tests"]["D"]["ratio"], 1.0, places=9)
        page = Q.text(res)
        for x in ("A, average of three starting simulations: RULED OUT", "after 10 iterations: ruled out", "net2: ruled out", "none."):
            self.assertIn(x, page)
        today = res["tests"]["A"]["printed"]["errors"]["today"]["997000"]["q3"]
        self.assertAlmostEqual(today["cells"]["new"], 2.0, places=9)
        json.dumps(Q.LT.plain(res))

    def test_the_limits_of_a_c_and_d_on_both_sides(self):
        """The average of the starts is a mean of cross sections, so its c isn't the mean of the three; solved for here."""
        def starts(ratio):
            return {k: float(np.log((3 * np.exp(TODAY * ratio) - np.exp(TODAY)) / 2)) for k in ("startG", "startW")}
        for ratio, says in ((0.895, "survives"), (0.905, "ruled out")):
            res = self.read({**starts(ratio), "clusters": TODAY * ratio, "cont": (TODAY * ratio, TODAY)})
            got = {n: v["verdict"] for n, v in res["tests"].items()}
            self.assertEqual((got["A"], got["D"], got["C"]), (says,) * 3)
            self.assertAlmostEqual(res["tests"]["A"]["ratio"], ratio, places=9)
            self.assertAlmostEqual(res["tests"]["D"]["ratio"], ratio, places=9)
            self.assertAlmostEqual(res["tests"]["C"]["after"][5]["ratio"], ratio, places=9)
            self.assertAlmostEqual(res["tests"]["C"]["after"][10]["ratio"], 1.0, places=9)

    def test_the_limit_at_more_protons_on_both_sides(self):
        for worse, says in ((1.09, "survives"), (1.11, "ruled out")):
            self.assertEqual(self.verdicts({"clusters": TODAY * 0.5, ("clusters", "protons"): TODAY * worse})["D"], says)

    def test_the_limits_of_n_on_both_sides(self):
        for half, says in ((0.49, "survives"), (0.51, "ruled out")):  # one network variant, at the tilt
            c = {(f"net2s{s}", "q3"): 0.04 * half for s in (1, 2, 3)}
            self.assertEqual(self.verdicts(c)["N"], says)
        for tilt, says in ((0.0499, "survives"), (0.0501, "ruled out")):  # at GiBUU, if the tilt isn't worse than small trees
            c = {**{(f"netRs{s}", "gibuu"): 0.01 for s in (1, 2, 3)}, **{(f"netRs{s}", "q3"): tilt for s in (1, 2, 3)}}
            self.assertEqual(self.verdicts(c)["N"], says)

    def test_each_run_of_a_and_c_goes_where_it_belongs(self):
        self.moves(((("startG", "gibuu_old", 997001), "A"), (("cont", "nuwro", 997000), "C"), (("startW", "nominal", 997000), "A")))

    def test_each_run_of_d_goes_where_it_belongs(self):
        self.moves(((("clusters", "nuwro", 997001), "D"), (("shuffled", "protons", 997001), "D"), (("truecols", "q3", 997000), "D"),
                    (("plain", "protons", 997000), "D")))

    def test_each_run_of_n_goes_where_it_belongs(self):
        self.moves(((("net1s3", "q3", 997000), "N"), (("opC", "nominal", 997000), "N"), (("opL", "gibuu", 997000), "N")))

    def moves(self, keys):
        """One run moves; only its test's numbers move."""
        base = self.read()["tests"]
        for key, test in keys:
            now = self.read({key: 0.2})["tests"]
            self.assertEqual([n for n in "NADC" if Q.LT.plain(now[n]) != Q.LT.plain(base[n])], [test], key)

    def test_percent_of_the_start(self):
        got = self.read({("today", "q3", 997000): float(np.log(1.1))})["tests"]["A"]["printed"]["errors"]["today"]["997000"]["q3"]
        # start: w = 2 per cell -> to_cells(2); true and unfolded: M16 @ 1 and 1.1
        P = L.MA.to_cells(FLAT, 2 * ONES)
        want = float(np.sqrt(np.mean((L.T._cell_matrix() @ (0.1 * ONES) / P) ** 2)))
        self.assertAlmostEqual(got["percent_of_start"] / want, 1.0, places=9)

    def test_the_uncertainty_without_the_truths_own_generator(self):
        cells = {"C_total": np.full(16, 0.05), "minus_gibuu": np.full(16, 0.1), "minus_nuwro": np.full(16, 0.2)}
        run = write(self.root, {})
        with mock.patch.object(L, "controls", passing):
            t = Q.read(run, cells, SPECTRA)["tests"]["C"]["printed"]["errors"]["today"]["997000"]
        self.assertEqual([round(t[x]["cells"]["new"], 9) for x in ("q3", "gibuu", "nuwro")], [2.0, 1.0, 0.5])
        self.assertEqual(round(t["gibuu"]["E_avail,W"]["new"], 9), 2.0)

    def test_lost_runs(self):
        tid = "lp_cont_nuwro_s997001"
        self.assertEqual(self.verdicts(lost=(tid,), failed=[("product", tid, "C"), ("first-iteration", tid, "C")]),
                         {"N": "ruled out", "A": "ruled out", "D": "ruled out", "C": "no result"})
        self.assertEqual(self.verdicts(lost=("lp_shuffled_q3_s997000",), failed=[("product", "lp_shuffled_q3_s997000", "D")])["D"], "ruled out")
        self.assertEqual(self.verdicts(lost=("lp_untraced_gibuu_s997000",), failed=[
            ("same-estimator", "lp_untraced_gibuu_s997000", "ACDN")]), dict.fromkeys("NADC", "no result"))
        with self.assertRaisesRegex(Q.Refused, "not exactly those"):
            run = write(self.root, {}, leave_out=(tid,))
            Q.Products(run, ())

    def test_failed_controls_void_and_show_no_number(self):
        res = self.read({"clusters": 0.01}, failed=[("truth", "lp_clusters_q3_s997000", "D")])["tests"]
        self.assertEqual(set(res["D"]), {"verdict", "why", "what"})
        self.assertEqual((res["D"]["verdict"], res["A"]["verdict"]), ("no result", "ruled out"))
        self.assertEqual(self.verdicts(failed=[("inputs-139", "inputs", "ACDN")]), dict.fromkeys("NADC", "no result"))

    def test_without_test_d_and_with_two_seeds(self):
        got = self.read(no_d=True, seeds=2, failed=[("same-events", "events", "D")])["tests"]
        self.assertEqual({n: v["verdict"] for n, v in got.items()}, {"N": "ruled out", "A": "ruled out", "D": "no result", "C": "ruled out"})
        self.assertEqual(got["N"]["seeds"], {"net1": 2, "net2": 2, "netR": 2})
        self.assertEqual(got["D"]["why"], "the test didn't run (control 3): x")

    def test_a_bin_without_a_value(self):
        self.assertEqual(self.verdicts({("cont", "q3", 997000): float("-inf")})["C"], "ruled out")

    def test_files_that_are_not_the_listed_ones(self):
        def refused(change, says):
            run = write(self.root, {})
            change(run)
            with self.assertRaisesRegex(Q.Refused, says), mock.patch.object(L, "controls", passing):
                Q.read(run, CELLS, SPECTRA)
        one = "runs/today/q3/lp_today_q3_s997000.npz"

        def other(run):
            shutil.copyfile(run / "runs/today/gibuu/lp_today_gibuu_s997000.npz", run / "x")
            (run / one).write_bytes((run / one).read_bytes() + b"0")
        refused(other, "not the one its job listed")
        refused(lambda r: (r / "log-trees" / "DONE").unlink(), "has not finished")
        refused(lambda r: (r / "manifest.json").write_text('{"readers": {}}'), "not the ones in the manifest")
        refused(lambda r: (r / "log-nets" / "SHA256SUMS").write_text(""), "misses a product")
        refused(lambda r: (r / "log-nets" / "SHA256SUMS").write_text("0" * 64 + "  runs/x\n"), "not one of its products")

    def test_one_read_from_the_command_line(self):
        run, out = write(self.root, {}), self.root / "read"
        argv = ["--run-dir", str(run), "--uncertainty", "x", "--out", str(out)]
        with mock.patch.object(L, "controls", passing), mock.patch.object(Q.LT, "read_uncertainty", lambda p: CELLS), \
                contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual((Q.main(argv), Q.main(argv)), (0, 2))
        self.assertEqual(said.getvalue(), f"read: {out}/result.txt\n")
        self.assertIn("there is one read", err.getvalue())
        self.assertEqual(json.loads((out / "result.json").read_text())["products"], 86)


if __name__ == "__main__":
    unittest.main()
