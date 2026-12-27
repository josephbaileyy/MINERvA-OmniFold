"""Tests of wf_read.py on made-up products with known shifts and errors.

Run: python3 -B nd-unfolding/w_first_fit/test_wf_read.py
The true cross section is 1 in every fine cell and a run's result is exp(c) everywhere, so ln(unfolded / true) = c in every bin; with
an uncertainty of 0.05 the error is 20 c. The controls have their own tests (test_wf_probe.py); here they pass or fail as told.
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
import wf_read as Q  # noqa: E402

W, WP = Q.W, Q.WP
F = 65856
CELLS = {k: np.full(16, 0.05) for k in ("C_total", "minus_gibuu", "minus_nuwro")}
SPECTRA = {s: {"cells": list(range(42)) if s == "E_avail,W" else [i for i in range(49) if i % 7 or i < 28][:34], "rel_sigma": [0.05] * n}
           for s, n in (("E_avail,W", 42), ("E_avail,q3", 34))}
TODAY = 0.1
READERS = ("wf_read.py", "wf_rules.py")
DECLARATION = "89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2"
NOTE = "bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579"


@functools.lru_cache(maxsize=None)
def product(c: float) -> bytes:
    with io.BytesIO() as b:
        np.savez_compressed(b, xsec_flat=np.full(F, np.exp(c)), xtrue_flat=np.ones(F), meta="{}")
        return b.getvalue()


def write(root: Path, c: dict):
    """The fetched folder and the loop tests' result. ``c``: (kind, truth, split), (kind, truth) or kind -> ln(result / true)."""
    run = root / "run"
    shutil.rmtree(run, ignore_errors=True)
    (run / "log-w").mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"readers": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in READERS}}))
    lines, listed = [], {}
    for t in (*W.tasks(), *W.references()):
        x = next((c[k] for k in ((t.kind, t.truth, t.seed), (t.kind, t.truth), t.kind) if k in c), TODAY)
        raw, own = product(x), f"runs/{t.kind}/{t.truth}/{t.tid}.npz"
        f = run / (f"ref/{t.tid}.npz" if t.kind == "today" else own)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        lines.append(f"{sha}  {f.relative_to(run)}\n")
        if t.kind == "today":
            listed[own] = sha
    (run / "log-w/SHA256SUMS").write_text("".join(lines))
    (run / "log-w/DONE").write_text(json.dumps({"note_sha256": NOTE, "controls_pass": True}))
    loop = root / "loop.json"
    loop.write_text(json.dumps({"schema": "loop-tests-read/1", "declaration_sha256": DECLARATION, "product_sha256": {**listed, "runs/x": "0"}}))
    return run, loop


def controls(run, failed=()):
    c = {n: {"pass": n not in failed, "checked": 1, "largest_deviation": 0.0, "failed": ["x"] if n in failed else []} for n in WP.CONTROLS}
    return {"controls": c, "pass": not failed}


class Read(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(prefix="wf-read-")
        cls.addClassCleanup(t.cleanup)
        cls.root = Path(t.name)

    def read(self, c=None, failed=(), cells=CELLS):
        run, loop = write(self.root, c or {})
        with mock.patch.object(WP, "controls", lambda r: controls(r, failed)):
            return Q.read(run, cells, SPECTRA, loop)

    def test_the_three_outcomes(self):
        tiny = {"round1": TODAY + 1e-4, "round2": TODAY + 1e-4}
        for c, n, says in (({"wless": TODAY + 1.4e-4}, 1, "NO DIFFERENCE"), ({"wless": TODAY + 1.6e-4}, 2, "A DIFFERENCE TOO SMALL TO MATTER"),
                           ({"wless": TODAY + 0.0049}, 2, "TOO SMALL"), ({"wless": TODAY + 0.0051}, 3, "W MATTERS (cells: S = 0.102, the error grows")):
            res = self.read({**tiny, **c})
            self.assertEqual(res["outcome"], n)
            page = Q.text(res)
            self.assertIn(f"Outcome {n}: ", page)
            self.assertIn(says, page)
            self.assertIn("What this can't show", page)
            json.dumps(Q.LT.plain(res))
        self.assertAlmostEqual(res["S"]["E_avail,q3"], 0.102, places=9)
        self.assertAlmostEqual(res["S_round"]["E_avail,q3"], 0.002, places=9)
        self.assertAlmostEqual(res["Q"]["E_avail,W"], 1.051, places=9)

    def test_each_run_goes_where_it_belongs(self):
        """One run moves by 0.01, that is 0.2 of the uncertainty; only its entry changes."""
        base = self.read()["printed"]["each"]
        for (kind, truth, k), what in ((("wless", "nuwro", 997001), ("S", "Q", "error_without_W")), (("round1", "q3", 997001), ("S_round",)),
                                       (("round2", "gibuu", 997000), ("S_round",))):
            now = self.read({(kind, truth, k): TODAY + 0.01})["printed"]["each"]
            for row in base:
                for s in base[row]:
                    moved = {n for n in base[row][s] if now[row][s][n] != base[row][s][n]}
                    self.assertEqual(moved, set(what) if row == f"{truth}, {k}" else set(), (kind, row, s))
        self.assertEqual({k: sorted(v["cells"]["S_round"]) for k, v in base.items()},
                         {f"{t}, {k}": [1, 2] if k == 997000 else [1] for t in ("q3", "gibuu", "nuwro") for k in (997000, 997001)})
        self.assertAlmostEqual(now["gibuu, 997000"]["cells"]["S_round"][2], 0.2, places=9)

    def test_the_reference_is_the_same_truth_and_split(self):
        both = {("wless", "q3", 997001): 0.3, ("today", "q3", 997001): 0.3, ("round1", "q3", 997001): 0.3}
        res = self.read(both)
        self.assertEqual(res["outcome"], 1)
        self.assertAlmostEqual(res["printed"]["each"]["q3, 997001"]["cells"]["error_today"], 6.0, places=9)
        self.assertAlmostEqual(res["printed"]["error at the first split minus the second"]["q3"]["cells"]["without W"], -4.0, places=9)

    def test_the_largest_shift_of_a_bin(self):
        res = self.read({("wless", "gibuu", 997001): TODAY - 0.02, ("round1", "nuwro", 997000): TODAY + 0.001})
        got = res["printed"]["largest shift of a bin"]
        a, b = got["without W"]["E_avail,W"], got["rounding"]["cells"]
        self.assertEqual((a["truth"], a["split"], round(a["shift"], 9)), ("gibuu", 997001, -0.4))
        self.assertEqual((b["truth"], b["split"], b["seed"], round(b["shift"], 9)), ("nuwro", 997000, 1, 0.02))
        self.assertIn("without W -0.400 (GiBUU, split 997001, bin", Q.text(res))

    def test_the_uncertainty_without_the_truths_own_generator(self):
        cells = {"C_total": np.full(16, 0.05), "minus_gibuu": np.full(16, 0.1), "minus_nuwro": np.full(16, 0.2)}
        each = self.read({"wless": TODAY + 0.01}, cells=cells)["printed"]["each"]
        self.assertEqual([round(each[f"{t}, 997000"]["cells"]["S"], 9) for t in ("q3", "gibuu", "nuwro")], [0.2, 0.1, 0.05])
        self.assertEqual(round(each["gibuu, 997000"]["E_avail,W"]["S"], 9), 0.2)

    def test_a_failed_control_shows_no_number(self):
        res = self.read({"wless": 0.3}, failed=("weights",))
        self.assertEqual((res["outcome"], res["verdict"], res["why"]), (None, "no result", "failed controls: weights"))
        self.assertFalse({"S", "Q", "S_round", "printed", "means"} & set(res))
        self.assertIn("NO RESULT (failed controls: weights)", Q.text(res))

    def test_a_bin_without_a_value(self):
        res = self.read({("wless", "q3", 997000): float("-inf")})
        self.assertEqual(res["outcome"], 3)
        self.assertIn("a bin without a value without W", Q.text(res))
        res = self.read({("today", "q3", 997000): float("-inf")})
        self.assertEqual((res["outcome"], "printed" in res), (None, False))
        self.assertIn("NO RESULT", Q.text(res))

    def test_files_that_are_not_the_listed_ones(self):
        def swap(f, a, b):
            f.write_text(f.read_text().replace(a, b))
        one = "ref/lp_today_q3_s997001.npz"
        cases = {
            "not the ones in the manifest": lambda r, lp: swap(r / "manifest.json", "wf_rules.py", "x"),
            "has not finished": lambda r, lp: (r / "log-w/DONE").unlink(),
            "names another note": lambda r, lp: swap(r / "log-w/DONE", NOTE, "0"),
            "not one of its files": lambda r, lp: swap(r / "log-w/SHA256SUMS", "ref/lp_today_q3", "ref/lp_today_q9"),
            "misses 1 files": lambda r, lp: (r / "log-w/SHA256SUMS").write_text("".join((r / "log-w/SHA256SUMS").read_text().splitlines(True)[1:])),
            "is not the file the job listed": lambda r, lp: (r / one).write_bytes(product(0.3)),
            "not the result of the loop tests' read": lambda r, lp: swap(lp, DECLARATION, "0"),
            "is not the file that the loop tests' read has listed": lambda r, lp: swap(lp, "lp_today_gibuu_s997001", "x"),
        }
        for says, change in cases.items():
            run, loop = write(self.root, {})
            change(run, loop)
            with mock.patch.object(WP, "controls", controls), self.assertRaisesRegex(Q.Refused, says):
                Q.read(run, CELLS, SPECTRA, loop)

    def test_the_command_reads_once(self):
        run, loop = write(self.root, {})
        out, said = self.root / "out", io.StringIO()
        argv = ["--run-dir", str(run), "--uncertainty", "u", "--loop-read", str(loop), "--out", str(out)]
        with mock.patch.object(WP, "controls", controls), mock.patch.object(Q.LT, "read_uncertainty", lambda f: CELLS), \
                mock.patch.object(Q.LT, "read_spectra_sigma", lambda: SPECTRA), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            self.assertEqual((Q.main(argv), Q.main(argv)), (0, 2), said.getvalue())
        self.assertIn("there is one read", said.getvalue())
        self.assertEqual(sorted(x.name for x in out.iterdir()), ["result.json", "result.txt"])
        self.assertEqual(json.loads((out / "result.json").read_text())["loop_read_sha256"], hashlib.sha256(loop.read_bytes()).hexdigest())

    def test_a_missing_loop_read_refuses(self):
        run, _ = write(self.root, {})
        said = io.StringIO()
        with mock.patch.object(Q.LT, "read_uncertainty", lambda f: CELLS), mock.patch.object(Q.LT, "read_spectra_sigma", lambda: SPECTRA), \
                contextlib.redirect_stderr(said):
            self.assertEqual(Q.main(["--run-dir", str(run), "--uncertainty", "u", "--loop-read", str(self.root / "no"), "--out", str(self.root / "o2")]), 2)
        self.assertFalse((self.root / "o2").exists())


if __name__ == "__main__":
    unittest.main()
