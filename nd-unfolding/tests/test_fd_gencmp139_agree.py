#!/usr/bin/env python3
"""Tests of fd_gencmp139_agree.py on synthetic jobs. The real 135 control runs where the jobs' files are at home; it stops before 139."""
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import fd_gencmp as G  # noqa: E402
import fd_gencmp139_agree as A  # noqa: E402

HOME = Path("/home/agent/ibu-chi-data/copyhome")
REAL = {"carbon": HOME / "gencmp-20261222T050823Z/unpacked/gencmp139-20261222T044554Z",
        "hydrogen": HOME / "gencmpH-20261222T072725Z/unpacked/gencmpH139-20261222T065712Z",
        "native": HOME / "gencmpN-20261222T081524Z/unpacked/gencmpN139-20261222T073539Z"}
N = G.N_FINE
# every file the script may open by path, besides Python's own and the jobs' files
ALLOWED = {G.DEFINITION, G.NUWRO_NPZ, A.RECORD, A.REBUILD_B, Path(A.__file__)}


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(139)
        self.x = rng.uniform(1e-42, 2e-42, N)
        self.rng = rng
        self.pw = {k: self.d / k for k in A.LISTS}
        self.old = self.d / "carbon135"
        self.old.mkdir()
        var = ["gen", *A.ANA]
        for d in ("135", "139"):
            for v in var:
                (self.save(self.old / f"nuwro_C12_{v}.npz") if d == "135" else self.save(self.pw["carbon"] / f"out/nuwro_C12_{v}.npz"))
                self.save(self.pw["hydrogen"] / f"out/h{d}/nuwro_H_{v}.npz")
                self.save(self.pw["native"] / f"out/n{d}/nuwro_CHnative_{v}.npz")
        for k in self.pw:
            self.relist(k)
        c, h = (self.load(self.old / "nuwro_C12_gen.npz"), self.load(self.pw["hydrogen"] / "out/h135/nuwro_H_gen.npz"))
        x, v = G.combine(*c, *h)
        np.savez(self.d / "nuwro135.npz", xsec_CH=x, sumw2_CH=v)
        (self.d / "rebuild_b.json").write_text(json.dumps({"outputs": {p.stem: {"sha256": A.W.sha(p)} for p in self.old.glob("*.npz")}}))
        (self.d / "native.json").write_text(json.dumps({r: {"rule": self.rule("135", r)} for r in A.ROUTES}))
        for name, val in (("RECORD", self.d / "native.json"), ("REBUILD_B", self.d / "rebuild_b.json"), ("NUWRO_135_SHA", A.W.sha(self.d / "nuwro135.npz"))):
            self.patch(A, name, val)
        self.patch(G, "NUWRO_NPZ", self.d / "nuwro135.npz")

    def patch(self, mod, name, val):
        p = mock.patch.object(mod, name, val)
        p.start()
        self.addCleanup(p.stop)

    def save(self, p, scale=1.0):
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez(p, xsec_flat=self.x * scale * self.rng.normal(1, 1e-3, N), sumw2_flat=(self.x * 0.05) ** 2, nevt_flat=np.ones(N))

    @staticmethod
    def load(p):
        with np.load(p) as z:
            return z["xsec_flat"], z["sumw2_flat"]

    def relist(self, k):
        pw = self.pw[k]
        rows = [f"{A.W.sha(p)}  {p.relative_to(pw / 'out') if k == 'carbon' else p.relative_to(pw)}\n" for p in sorted((pw / "out").rglob("*.npz"))]
        (pw / "out.sha256").write_text("".join(rows))
        p = mock.patch.dict(A.LISTS, {k: A.W.sha(pw / "out.sha256")})
        p.start()
        self.addCleanup(p.stop)

    def rule(self, d, route):
        """The same answer through fd_gencmp's own directory readers."""
        t = Path(tempfile.mkdtemp(dir=self.d))
        for src in (self.old if d == "135" else self.pw["carbon"] / "out", self.pw["hydrogen"] / f"out/h{d}", self.pw["native"] / f"out/n{d}"):
            for p in src.glob("*.npz"):
                shutil.copy(p, t)
        read = (lambda s: G.load_rebuilt(t, s, "gen")) if route == A.ROUTES[0] else (lambda s: G.seed_mean(t, s, A.K.SEEDS)[:2])
        U = G.cell_matrix()
        a = G.integrate(U, *G.combine(*read("nuwro_C12"), *read("nuwro_H")), G.ALL_CELLS)
        return G.native_rule(*a, *G.integrate(U, *read("nuwro_CHnative"), G.ALL_CELLS), G.ALL_CELLS)

    def go(self, *extra):
        out, log = self.d / "o.json", io.StringIO()
        out.unlink(missing_ok=True)
        with contextlib.redirect_stdout(log):
            rc = A.main([x for k, p in self.pw.items() for x in (f"--{k}", str(p))] + ["--out", str(out), *extra])
        return rc, json.loads(out.read_text()) if out.exists() else None, log.getvalue()

    def test_both_routes_equal_fd_gencmps_own(self):
        rc, o, log = self.go("--carbon-135", str(self.old))
        self.assertEqual(rc, 0, log)
        for r in A.ROUTES:
            self.assertEqual(o["answers"]["139"][r], json.loads(json.dumps(self.rule("139", r))))
            self.assertTrue(o["answers"]["135"][r]["reproduced"])
        self.assertNotEqual(o["answers"]["139"][A.ROUTES[0]]["z"], o["answers"]["139"][A.ROUTES[1]]["z"])
        self.assertIn("no earlier native", o["at_139"])

    def test_missing_135_arrays_are_named(self):
        rc, o, log = self.go()
        self.assertEqual(rc, 0, log)
        r = o["answers"]["135"][A.ROUTES[1]]
        self.assertEqual((r["reproduced"], len(r["missing"])), (False, 5))
        self.assertIn("NOT REPRODUCED: the 135 carbon arrays are not available", log)
        self.assertTrue(o["answers"]["135"][A.ROUTES[0]]["reproduced"])
        (self.old / f"nuwro_C12_{A.ANA[2]}.npz").unlink()
        self.assertEqual(self.go("--carbon-135", str(self.old))[1]["answers"]["135"][A.ROUTES[1]]["missing"], [f"nuwro_C12_{A.ANA[2]}"])

    def test_a_disagreement_is_reported(self):
        self.save(self.pw["native"] / "out/n139/nuwro_CHnative_gen.npz", 1.5)
        self.relist("native")
        rc, o, log = self.go()
        self.assertEqual((rc, o["agree"], o["answers"]["139"][A.ROUTES[1]]["agree"]), (0, False, True), log)
        self.assertIn("139 generator_definitions: agree False", log)

    def test_135_not_reproduced_stops_before_139(self):
        for r in A.ROUTES:
            with self.subTest(r):
                want = json.loads(A.RECORD.read_text())
                keep = json.dumps(want)
                want[r]["rule"]["z"][3] += 1e-6
                A.RECORD.write_text(json.dumps(want))
                rc, o, log = self.go("--carbon-135", str(self.old))
                self.assertEqual((rc, o), (3, None))
                self.assertIn(f"135, {r}: the committed answer is not reproduced", log)
                self.assertNotIn("139 ", log)
                A.RECORD.write_text(keep)

    def test_a_changed_file_stops(self):
        for p in (self.pw["native"] / "out/n139/nuwro_CHnative_gen.npz", self.pw["carbon"] / "out.sha256", self.old / f"nuwro_C12_{A.ANA[0]}.npz"):
            with self.subTest(p.name):
                keep = p.read_bytes()
                p.write_bytes(keep + b" ")
                rc, o, log = self.go("--carbon-135", str(self.old))
                self.assertEqual((rc, o), (3, None))
                self.assertIn("is not the file its record names", log)
                p.write_bytes(keep)

    def test_no_prediction_is_printed_or_written(self):
        _, o, log = self.go("--carbon-135", str(self.old))
        for r in (r for d in o["answers"].values() for r in d.values()):
            self.assertLessEqual(set(r), {"z", "sum_z2", "max_abs_z", "agree", "rule", "reproduced"})
        self.assertIsNone(re.search(r"\de-(3|4)\d", log + json.dumps({k: v for k, v in o.items() if k != "inputs"})))    # no cross section

    def test_the_measurement_is_never_read(self):
        opened, on = set(), [True]

        def hook(event, args):
            if on[0] and event == "open" and isinstance(args[0], (str, Path)):
                opened.add(Path(args[0]).resolve())
        sys.addaudithook(hook)
        try:
            rc, _, log = self.go("--carbon-135", str(self.old))
        finally:
            on[0] = False
        self.assertEqual(rc, 0, log)
        self.assertIn(G.DEFINITION.resolve(), opened)          # the hook sees what is opened
        data = {p for p in opened if p.suffix in (".json", ".npz", ".npy", ".csv", ".tsv", ".txt", ".sha256")}
        self.assertEqual({p for p in data if self.d not in p.parents} - {p.resolve() for p in ALLOWED}, set())
        for name in ("BLOCK", "DATA_PRODUCT", "CMODEL", "READOUT_REPORTED", "READOUT_NOPL"):
            self.assertNotIn(Path(getattr(G, name)).resolve(), opened)

    def test_calling_the_measurement_functions_stops(self):
        for name, args in (("result", (None,)), ("chi2_pair", (None,) * 4)):
            with self.subTest(name), mock.patch.object(A, "rule", lambda *a, f=name, g=args: getattr(G, f)(*g)):
                rc, o, log = self.go()
                self.assertEqual((rc, o), (3, None))
                self.assertIn("reads no measured value", log)
        self.assertIsNot(G.result, A.refused)                  # put back afterwards
        code = "\n".join(ln for ln in Path(A.__file__).read_text().split('"""', 2)[2].splitlines())
        self.assertIsNone(re.search(r"(result|chi2_pair|compare)\(", code))


@unittest.skipUnless(all(p.is_dir() for p in REAL.values()), "the jobs' files are not on this machine")
class Real135(unittest.TestCase):
    def test_the_primary_route_reproduces_the_committed_135_answer(self):
        files, U = A.Files(), G.cell_matrix()
        path, want = files.job("native", REAL["native"])["n135/nuwro_CHnative_gen.npz"]
        got = A.rule(U, files.arrays(G.NUWRO_NPZ, A.NUWRO_135_SHA, "xsec_CH", "sumw2_CH"), files.arrays(path, want))
        rec = json.loads(A.RECORD.read_text())[A.ROUTES[0]]["rule"]
        self.assertTrue(A.reproduced(got, rec, "x")["reproduced"])
        self.assertAlmostEqual(got["sum_z2"], 17.868428447, places=8)
        for k in ("carbon", "hydrogen"):
            self.assertGreater(len(files.job(k, REAL[k])), 30)


if __name__ == "__main__":
    unittest.main()
