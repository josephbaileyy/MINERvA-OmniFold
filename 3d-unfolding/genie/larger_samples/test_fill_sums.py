#!/usr/bin/env python3
"""Tests of fill_sums.py and compare_today.py with made-up events in real ROOT files.   python3 -B test_fill_sums.py   (needs ROOT and numpy; without ROOT all are skipped)

The reference is the code that made today's samples: gen_to_xsec5d's readers, and the weights of gen5d_flux_supplement.py."""
import contextlib
import io
import json
import math
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
try:
    import ROOT
except ImportError:
    ROOT = None
FLUX = REPO / "docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json"
N, MU = 6000, 0.1056583745
GST = """
void write_gst(const char* name, int n, double* v, int* f) {      // v: 9 numbers for each event, f: 9 whole numbers
  TFile out(name, "RECREATE"); TTree t("gst", "made up");
  bool cc, mec, qel, res, dis, coh, charm; int iev, hitnuc, nf, pdgf[2]; double Ev, pxv, pyv, pzv, El, pxl, pyl, pzl, Q2, Ef[2];
  t.Branch("iev", &iev); t.Branch("cc", &cc); t.Branch("mec", &mec); t.Branch("qel", &qel); t.Branch("res", &res); t.Branch("dis", &dis); t.Branch("coh", &coh); t.Branch("charm", &charm);
  t.Branch("hitnuc", &hitnuc); t.Branch("nf", &nf, "nf/I"); t.Branch("pdgf", pdgf, "pdgf[nf]/I"); t.Branch("Ef", Ef, "Ef[nf]/D");
  t.Branch("Ev", &Ev); t.Branch("pxv", &pxv); t.Branch("pyv", &pyv); t.Branch("pzv", &pzv); t.Branch("El", &El); t.Branch("pxl", &pxl); t.Branch("pyl", &pyl); t.Branch("pzl", &pzl); t.Branch("Q2", &Q2);
  for (int i = 0; i < n; i++, v += 9, f += 9) {
    iev = i; Ev = v[0]; pxv = pyv = 0; pzv = Ev; El = v[1]; pxl = v[2]; pyl = v[3]; pzl = v[4]; Q2 = v[5]; Ef[0] = v[6]; Ef[1] = v[7];
    cc = f[0]; qel = f[1]; mec = f[2]; res = f[3]; dis = f[4]; coh = f[5]; charm = f[6]; hitnuc = f[7]; nf = f[8]; pdgf[0] = 2212; pdgf[1] = 211;
    t.Fill();
  }
  t.Write();
}
void write_nuwro(const char* name, int n, double* v, int* f) {    // v: 10 numbers, f: 3
  TFile out(name, "RECREATE"); TTree t("nuwro_obs", "made up"); int cc, dyn, hitnuc; double x[10];
  const char* b[10] = {"Enu", "pt", "pz", "eavail", "W", "weight", "Q2", "q0", "q3", "spare"};
  t.Branch("cc", &cc); t.Branch("dyn", &dyn); t.Branch("hitnuc", &hitnuc); for (int k = 0; k < 10; k++) t.Branch(b[k], &x[k]);
  for (int i = 0; i < n; i++) { for (int k = 0; k < 10; k++) x[k] = v[10 * i + k]; cc = f[3 * i]; dyn = f[3 * i + 1]; hitnuc = f[3 * i + 2]; t.Fill(); }
  t.Write(); TParameter<double>("nTotal", (double)n).Write();
}
"""


def sigma(e):
    return 7.0 * np.asarray(e)                                     # of carbon or hydrogen, 1e-38 cm^2, proportional to the energy


@unittest.skipUnless(ROOT, "no ROOT here")
class Sums(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global F, G5
        import fill_sums as F
        ROOT.gInterpreter.Declare(GST)
        G5 = F.analysis()
        cls.edges, cls.content = F.flux_of(FLUX)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fill-sums-"))
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(4)
        for b in range(len(F.R.kin.ENU_BINS_GEV) - 1):
            a, phi = np.abs(rng.normal(0, 2e-3, 50)), rng.uniform(0, 2 * np.pi, 50)
            np.save(self.d / f"pool_b{b}.npy", np.column_stack([np.sin(a) * np.cos(phi), np.sin(a) * np.sin(phi), np.cos(a), rng.random(50)]))
        self.graphs()

    def graphs(self, hydrogen=100.0):
        f = ROOT.TFile.Open(str(self.d / "graphs.root"), "RECREATE")
        for sp, end in (("nu_mu_C12", 100.0), ("nu_mu_H1", hydrogen)):
            g = ROOT.TGraph(3)
            for i, e in enumerate((0.0, 40.0, end)):
                g.SetPoint(i, e, float(sigma(e)))
            g.SetName("tot_cc")
            f.mkdir(sp).WriteTObject(g, "tot_cc")
        f.Close()

    def events(self, lo, hi, seed, bend=1.0):
        """Energies as a generator draws them (a bin by flux x mean cross section, then proportional to the cross section), and a muon."""
        rng = np.random.default_rng(seed)
        c = F.slice_flux.contents(self.edges, self.content, lo, hi)
        a, b = self.edges[:-1], self.edges[1:]
        p = c * (a + b) * (a + b) ** (bend - 1)
        k = rng.choice(p.size, N, p=p / p.sum())
        e = np.sqrt(a[k] ** 2 + rng.random(N) * (b[k] ** 2 - a[k] ** 2))
        el = MU + (e - MU) * rng.uniform(0.3, 1.0, N)
        pmu = np.sqrt(el ** 2 - MU ** 2)
        th, phi = np.minimum(np.abs(rng.normal(0, 0.12, N)), 0.6), rng.uniform(0, 2 * np.pi, N)
        return rng, e, el, pmu * np.sin(th) * np.cos(phi), pmu * np.sin(th) * np.sin(phi), pmu * np.cos(th)

    def genie(self, name="flat.root", slc=(0, 10), seed=1, two=False, **kw):
        rng, e, el, px, py, pz = self.events(*slc, seed, **kw)
        kind = rng.choice(6, N, p=[0.3, 0.1, 0.25, 0.25, 0.05, 0.05])            # qel mec res dis coh none
        v = np.column_stack([e, el, px, py, pz, np.zeros(N), 0.938 + rng.exponential(0.3, N), 0.14 + rng.exponential(0.5, N), np.zeros(N)])
        f = np.zeros((N, 9), np.int32)
        f[:, 0] = rng.random(N) < 0.75
        for k in range(5):
            f[:, 1 + k] = kind == k
        f[:, 6], f[:, 7], f[:, 8] = rng.random(N) < 0.02, rng.choice([2112, 2212, 0], N), rng.integers(0, 3, N)
        if two:
            f[0, 1:3] = 1
        ROOT.write_gst(str(self.d / name), N, v.astype(float).ravel(), f.ravel())
        return kind

    def nuwro(self, name="flat.root", slc=(0.5, 10), seed=1):
        rng, e, el, px, py, pz = self.events(*slc, seed)
        dyn = rng.choice([0, 2, 4, 6, 8, 10], N, p=[0.3, 0.3, 0.25, 0.05, 0.08, 0.02])
        pt, q0 = np.hypot(px, py), e - el
        q2 = px ** 2 + py ** 2 + (e - pz) ** 2 - q0 ** 2
        w2 = 0.939565 ** 2 + 2 * q0 * 0.939565 - q2
        v = np.column_stack([e, pt, pz, rng.exponential(0.5, N), np.sqrt(np.maximum(w2, 0)), 5e-38 * (1 + 0.01 * rng.random(N)), q2, q0, np.sqrt(q2 + q0 ** 2), np.zeros(N)])
        ROOT.write_nuwro(str(self.d / name), N, v.astype(float).ravel(), np.column_stack([np.ones(N), dyn, rng.choice([2112, 2212], N)]).astype(np.int32).ravel())
        return dyn

    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            F.main([str(x) for x in args])
        return out.getvalue()

    def fill(self, generator, slc, piece=0, flat="flat.root", asked=N, seed=11, out=None):
        out = self.d / (out or f"p{piece}.npz")
        self.run_it("fill", "--generator", generator, "--slice", *slc, "--piece", piece, "--flat", self.d / flat, "--asked", asked, "--pools", self.d, "--seed", seed, "--out", out)
        return out

    def merge(self, generator, slc, pieces, planned=None, out="slice.npz"):
        text = self.run_it("merge", "--generator", generator, "--slice", *slc, "--planned", planned or len(pieces), "--flux", FLUX, "--graphs", self.d / "graphs.root", "--out", self.d / out, *pieces)
        with np.load(self.d / out, allow_pickle=False) as z:
            return {k: z[k] for k in ("events", "sum_w", "sum_w2")}, json.loads(str(z["meta"])), text

    def test_genie_is_todays_code(self):
        """Definition `gen`, all types: gen_to_xsec5d's events with the supplement's weights, for both GENIE samples."""
        slc = (10, 50)
        self.genie(slc=slc)
        f = ROOT.TFile.Open(str(self.d / "flux.root"), "RECREATE")
        c = F.slice_flux.contents(self.edges, self.content, *slc)
        h = ROOT.TH1D("flux_numu", "", c.size, self.edges)
        for i, x in enumerate(c, 1):
            h.SetBinContent(i, float(x))
        h.Write()
        f.Close()
        s = float(np.sum((self.content / self.content.sum())[c > 0] * np.array([7e-38 * 2 / 13 * (a + b) / 2 for a, b in zip(self.edges, self.edges[1:])])[c > 0]))
        for generator in ("genie_cv", "genie_mec"):
            ev, norm, _ = G5.extract_genie(str(self.d / "flat.root"), generator == "genie_mec", str(self.d / "graphs.root"), str(self.d / "flux.root"), "flux_numu", 0)
            n = G5.hist([ev[a] for a in G5.AXES], None, [G5.EDGES[a] for a in G5.AXES]).reshape(-1)
            got, meta, text = self.merge(generator, slc, [self.fill(generator, slc, out=generator + ".npz")], out=generator + "-s.npz")
            population = norm["N_nonMEC_cc"] if generator == "genie_mec" else norm["N_cc"]
            self.assertGreater(n.sum(), 1000)
            np.testing.assert_array_equal(got["events"][0].sum(axis=0), n)
            np.testing.assert_allclose(got["sum_w"][0].sum(axis=0), n * s / population, rtol=1e-9)
            np.testing.assert_allclose(got["sum_w2"][0].sum(axis=0), n * (s / population) ** 2, rtol=1e-9)
            self.assertEqual((meta["population"], meta["made"], meta["charged_current"]), (population, N, norm["N_cc"]))
            self.assertIn("PASS", text)

    def test_nuwro_is_todays_code(self):
        slc = (0.5, 10)
        self.nuwro()
        ev, _, _ = G5.extract_nuwro([str(self.d / "flat.root")], [str(self.d / "flat.root")])
        share = F.slice_flux.contents(self.edges, self.content, *slc).sum() / self.content.sum()
        e5, dv = [G5.EDGES[a] for a in G5.AXES], G5.widths(*G5.AXES)
        x, v = F.R.gfr.build_weighted_nuwro(G5, ev, np.full(ev["pt"].size, share), float(N), dv)
        got, meta, _ = self.merge("nuwro", slc, [self.fill("nuwro", slc)])
        np.testing.assert_array_equal(got["events"][0].sum(axis=0), G5.hist([ev[a] for a in G5.AXES], None, e5).reshape(-1))
        np.testing.assert_allclose(got["sum_w"][0].sum(axis=0), (np.asarray(x).reshape(dv.shape) * dv).reshape(-1), rtol=1e-9)
        np.testing.assert_allclose(got["sum_w2"][0].sum(axis=0), (np.asarray(v).reshape(dv.shape) * dv ** 2).reshape(-1), rtol=1e-9)
        self.assertAlmostEqual(meta["cross_section_of_the_slice_cm2"] / (5.025e-38 * share), 1, 3)

    def test_the_types(self):
        """Each type's events are the events with its flag or code."""
        slc = (0, 10)
        kind = self.genie(slc=slc)
        with np.load(self.fill("genie_cv", slc)) as z:
            got, enu_type = z["events"], z["enu_type"]
        d = ROOT.RDataFrame("gst", str(self.d / "flat.root")).AsNumpy(["cc"])
        self.assertTrue(np.array_equal(enu_type, kind[d["cc"].astype(bool)]))
        self.assertTrue((got.sum(axis=2) > 0).all(), got.sum(axis=2))
        dyn = self.nuwro()
        with np.load(self.fill("nuwro", (0.5, 10), piece=1)) as z:
            self.assertTrue(np.array_equal(z["enu_type"], [{0: 0, 8: 1, 2: 2, 4: 3, 6: 4, 10: 5}[k] for k in dyn.tolist()]))
        self.genie(two=True)
        with self.assertRaisesRegex(SystemExit, "two of the flags"):
            self.fill("genie_cv", slc, piece=2)

    def test_the_drawn_directions(self):
        """`ana` differs from `gen`, comes out the same again, and changes with the piece and the seed, never `gen`."""
        slc = (0, 10)
        self.genie(slc=slc)
        read = lambda p: np.load(p)["events"]                      # noqa: E731
        a, same, piece, seed = (read(self.fill("genie_cv", slc, piece=k, seed=s, out=o)) for k, s, o in ((0, 11, "a.npz"), (0, 11, "b.npz"), (1, 11, "c.npz"), (0, 12, "d.npz")))
        self.assertTrue(np.array_equal(a, same))
        for other in (piece, seed):
            self.assertTrue(np.array_equal(a[0], other[0]) and not np.array_equal(a[1], other[1]))
        self.assertFalse(np.array_equal(a[0], a[1]))

    def test_pieces_add_up(self):
        slc = (0, 10)
        paths = []
        for k in range(3):
            self.genie(name=f"f{k}.root", slc=slc, seed=20 + k)
            paths.append(self.fill("genie_mec", slc, piece=k, flat=f"f{k}.root"))
        got, meta, _ = self.merge("genie_mec", slc, paths)
        parts = [dict(np.load(p)) for p in paths]
        np.testing.assert_array_equal(got["events"], sum(p["events"] for p in parts))
        self.assertEqual(meta["population"], sum(int(p["population"]) for p in parts))
        np.testing.assert_allclose(got["sum_w"], got["events"] * meta["factor"], rtol=1e-12)
        self.assertEqual((meta["made"], meta["pieces"], meta["mean_weight_of_each_piece"]), (3 * N, 3, [1.0] * 3))

    def today(self, slices, name, change=None):
        """Two products in the form of today's samples (`gen` and `ana`), from slices of other made-up events. change(definition, x) -> x"""
        parts = [dict(np.load(self.d / p)) for p in slices]
        dv, out = G5.widths(*G5.AXES).reshape(-1), []
        for i, d in enumerate(("gen", "ana")):
            x, v, n = (sum(p[k][i].sum(axis=0) for p in parts) for k in ("sum_w", "sum_w2", "events"))
            y = change(d, x.reshape(G5.SHAPE).copy()).reshape(-1) if change else x
            out.append(self.d / f"{name}-{d}.npz")
            np.savez(out[-1], xsec_flat=y / dv, sumw2_flat=v * np.where(x > 0, y / np.where(x > 0, x, 1), 1) ** 2 / dv ** 2, nevt_flat=n)
        return out

    def compare(self, today, slices, out, generator="genie_cv", known=True):
        import compare_today as C
        text, sha = io.StringIO(), {generator: tuple(F.sha256(p) for p in today)} if known else C.TODAY
        with contextlib.redirect_stdout(text), mock.patch.object(C, "TODAY", sha):
            rc = C.main(["--today", *map(str, today), "--out", str(self.d / out), *(str(self.d / p) for p in slices)])
        return rc, text.getvalue(), json.loads((self.d / out).read_text())

    def test_compare_with_today(self):
        """Independent events of the same kind pass; another cross section, another shape and wrong energies fail in their own checks."""
        made = {}
        for generator, make, first in (("genie_cv", self.genie, (0, 10)), ("nuwro", self.nuwro, (0.5, 10))):
            for v, seed in (("a", 31), ("b", 41)):
                made[generator, v] = []
                for i, slc in enumerate((first, (10, 50), (50, 100))):
                    make(name="x.root", slc=slc, seed=seed + i)
                    tag = f"{generator}-{v}{i}"
                    self.merge(generator, slc, [self.fill(generator, slc, flat="x.root", out=tag + "-p.npz")], out=tag + ".npz")
                    made[generator, v].append(tag + ".npz")
            good = self.today(made[generator, "b"], generator + "-t")
            rc, text, record = self.compare(good, made[generator, "a"], generator + "-ok.json", generator)
            self.assertEqual((rc, "FAIL" in text), (0, False), text)
            self.assertEqual([sum(c["check"].startswith(f"spectrum {d} ") for c in record["checks"]) for d in ("gen", "ana")], [7, 7])
            with np.load(good[0]) as z:
                x, v = (z[k].reshape(G5.SHAPE) * G5.widths(*G5.AXES) ** p for k, p in (("xsec_flat", 1), ("sumw2_flat", 2)))
            high = np.asarray(G5.EDGES["pz"][:-1]) >= 15
            self.assertAlmostEqual(record["statistical_error_above_15_GeV_pz"]["today"], np.sqrt(v[:, high].sum()) / x[:, high].sum(), 12)
        good = self.today(made["genie_cv", "b"], "t")

        def failed(change, out):
            rc, text, _ = self.compare(self.today(made["genie_cv", "b"], out, change), made["genie_cv", "a"], out + ".json")
            self.assertEqual(rc, int("FAIL" in text))
            return re.findall("FAIL (.*?)(?: [a-z_0-9]+=.*)?\n", text)

        def tilt(x):
            x[:, :, :3] *= 1.3
            x[:, :, 3:] *= 0.8
            return x

        def twist(x):                                   # E_avail and W change together, and both single spectra stay
            y = x.sum(axis=(0, 1, 3))
            i, j = y.shape[0] // 2, y.shape[1] // 2
            q = [y[:i, :j].sum(), y[:i, j:].sum(), y[i:, :j].sum(), y[i:, j:].sum()]
            m = 0.5 * min(q)
            for (a, b), s, whole in zip(((slice(i), slice(j)), (slice(i), slice(j, None)), (slice(i, None), slice(j)), (slice(i, None), slice(j, None))), (1, -1, -1, 1), q):
                x[:, :, a, :, b] *= 1 + s * m / whole
            return x
        self.assertEqual(failed(lambda d, x: 1.2 * x, "size"), ["total gen", "total ana"])
        self.assertEqual(failed(lambda d, x: 1.2 * x if d == "ana" else x, "size-ana"), ["total ana"])
        self.assertIn("spectrum gen eavail", failed(lambda d, x: tilt(x) if d == "gen" else x, "tilt"))
        self.assertIn("spectrum ana eavail", failed(lambda d, x: tilt(x) if d == "ana" else x, "tilt-ana"))
        names = failed(lambda d, x: twist(x), "twist")
        self.assertIn("spectrum gen eavail x W", names)
        self.assertFalse({"total gen", "spectrum gen eavail", "spectrum gen W"} & set(names), names)
        self.genie(name="x.root", bend=1.6, seed=50)
        self.merge("genie_cv", (0, 10), [self.fill("genie_cv", (0, 10), flat="x.root", out="bent-p.npz")], out="bent.npz")
        self.assertIn("FAIL energies [0.0, 10.0]", self.compare(good, ["bent.npz", *made["genie_cv", "a"][1:]], "4.json")[1])
        z = dict(np.load(self.d / made["genie_cv", "a"][0]))
        meta = json.loads(str(z["meta"]))
        meta["sampling_tests"] = []
        np.savez(self.d / "untested.npz", **{**z, "meta": json.dumps(meta)})
        for slices, known, why in ((made["genie_cv", "a"], False, "isn't today's genie_cv gen"), ([made["genie_cv", "a"][0]] * 3, True, "three slices"), (["untested.npz", *made["genie_cv", "a"][1:]], True, "weren't tested"),
                                   ([*made["genie_cv", "a"][:2], made["nuwro", "a"][2]], True, "three slices")):
            with self.subTest(why=why), self.assertRaisesRegex(SystemExit, why):
                self.compare(good, slices, "no.json", known=known)
        # a slice with other inputs, and slices whose numbers can't come from `merge`
        z = dict(np.load(self.d / made["genie_cv", "a"][0]))
        for key in ("program_sha256", "flux_sha256", "graphs_sha256", "seed_of_the_directions", "definitions", "types", "edges"):
            np.savez(self.d / "other.npz", **{**z, "meta": json.dumps({**json.loads(str(z["meta"])), key: "another"})})
            with self.subTest(key=key), self.assertRaisesRegex(SystemExit, "three slices"):
                self.compare(good, ["other.npz", *made["genie_cv", "a"][1:]], "no.json")
        for generator in ("genie_cv", "nuwro"):
            mine = made[generator, "a"]
            now, z = self.today(made[generator, "b"], generator + "-n"), dict(np.load(self.d / mine[0]))
            at = np.unravel_index(int(z["events"].argmax()), z["events"].shape)
            for i, change in enumerate(({"events": 0.5}, {"events": -1, "sum_w": -1}, {"events": -1, "sum_w": 0}, {"sum_w2": 0.5}, {"sum_w": 0}, {"events": 0},
                                        *([{"sum_w": 0.99}, {"sum_w2": 1.01}] if generator == "genie_cv" else []))):
                w = {k: v.astype(float) for k, v in z.items() if k != "meta"}
                for k, by in change.items():
                    w[k][at] *= by
                if change == {"events": 0.5}:
                    w["events"][at] = z["events"][at] + 0.5
                np.savez(self.d / "wrong.npz", **w, meta=z["meta"])
                with self.subTest(generator=generator, change=change):
                    self.assertRegex(self.compare(now, ["wrong.npz", *mine[1:]], f"{generator}-w{i}.json", generator)[1], r"FAIL types \[0\.[05], 10\.0\]")

    def test_the_energies(self):
        """A chi2 passes by its probability, or if the energies are off by no more than the limit; an event outside the slice never passes."""
        chi2 = lambda c, p: {"chi2": c, "ndf": 100, "p": p}                           # noqa: E731
        for across, within, outside, limit, want in ((chi2(110, 0.2), chi2(90, 0.8), 0, 0.01, True), (chi2(199, 1e-9), chi2(90, 0.8), 0, 0.01, True), (chi2(202, 1e-9), chi2(90, 0.8), 0, 0.01, False),
                                                     (chi2(90, 0.8), chi2(202, 1e-9), 0, 0.01, False), (chi2(90, 0.8), chi2(202, 1e-9), 0, 0.03, True), (chi2(110, 0.2), chi2(0, None), 0, 0.01, True),
                                                     (chi2(110, 0.2), chi2(90, 0.8), 1, 0.01, False)):
            t = F.judge({"across_bins_content_proportional": across, "within_bin_uniform_x_sigma": within, "n_events": 1_000_000, "n_outside_generation_bins": outside, "pass": "old"}, limit)
            self.assertEqual((t["pass"], t["pass_by_probability_alone"]), (want, "old"), (across, within))
        self.assertAlmostEqual(F.judge({"across_bins_content_proportional": chi2(500, 0), "within_bin_uniform_x_sigma": chi2(100, 0.5), "n_events": 1_000_000, "n_outside_generation_bins": 0, "pass": 0}, 1)
                               ["relative_deviation"]["across the bins"], 0.02, 12)
        limits = {}
        for generator in F.GENERATORS:
            with mock.patch.object(F.R.gfr, "sampling_test", lambda e, *a: {"across_bins_content_proportional": chi2(100, 0.5), "within_bin_uniform_x_sigma": chi2(100, 0.5), "n_events": e.size,
                                                                            "n_outside_generation_bins": 0, "pass": True, "population": a[-1]}):
                tests = F.sampling(generator, np.ones(21), np.repeat(np.arange(6), np.arange(1, 7)), self.edges, self.content, 10, 50, None)
            limits[generator] = [(t["population"], t["n_events"], t["limit"]) for t in tests]
        self.assertEqual(limits, {"genie_cv": [("CC without 2p2h", 19, 0.01)], "genie_mec": [("CC without 2p2h", 19, 0.01), ("CC 2p2h", 2, 0.03)],
                                  "nuwro": [("all CC", 21, 0.01), ("CC RES/DIS", 7, 0.03), ("CC QEL/COH/MEC", 14, 0.03)]})

    def test_groups(self):
        import compare_today as C
        self.assertEqual(C.groups([30, 10, 14, 1, 40, 3]).tolist(), [0, 1, 1, 1, 2, 2])
        self.assertEqual(C.groups([1, 2]).tolist(), [0, 0])
        got = C.spectrum(*np.array([[10., 20.], [3., 1.], [12., 25.], [1., 4.], [30, 40]]))       # both samples' errors count: 4/4 + 25/5
        self.assertEqual(got["bins"], 2)
        self.assertAlmostEqual(got["chi2"], 105 - 130 ** 2 / 161, 12)                             # with the common factor 130/161
        self.assertAlmostEqual(got["p"], math.erfc(np.sqrt((105 - 130 ** 2 / 161) / 2)), 12)      # one degree of freedom
        self.assertEqual(C.spectrum(*np.array([[10.], [1.], [12.], [1.], [30]]))["p"], 1.0)

    def test_wrong_energies_fail_the_sampling_test(self):
        self.genie(slc=(0, 10), bend=1.6)
        self.assertIn("FAIL", self.merge("genie_cv", (0, 10), [self.fill("genie_cv", (0, 10))])[2])

    def test_it_stops_and_writes_nothing(self):
        slc = (0, 10)
        self.genie(slc=slc)
        p, q = self.fill("genie_cv", slc), self.fill("genie_cv", slc, piece=1, seed=12)
        for args, why in ((("genie_cv", slc, 0, "flat.root", N + 1), "events, not"), (("nuwro", slc), "isn't a slice of nuwro"), (("genie_cv", (0, 50)), "isn't a slice"), (("genie_cv", (0.5, 10)), "isn't a slice")):
            with self.subTest(why=why), self.assertRaisesRegex(SystemExit, why):
                self.fill(*args, out="no.npz")
        for args, why in ((("genie_cv", slc, [p, p]), "twice"), (("genie_cv", slc, [p, q]), "another sample"), (("genie_mec", slc, [p]), "another sample"), (("genie_cv", (10, 50), [p]), "another sample"),
                          (("genie_cv", slc, [p], 2), "1 pieces of 2")):
            with self.subTest(why=why), self.assertRaisesRegex(SystemExit, why):
                self.merge(*args, out="no.npz")
        self.graphs(hydrogen=90.0)
        with self.assertRaisesRegex(SystemExit, "tables end at"):
            self.merge("genie_cv", slc, [p], out="no.npz")
        self.assertFalse((self.d / "no.npz").exists())
        with self.assertRaises(FileExistsError):
            self.fill("genie_cv", slc)


if __name__ == "__main__":
    unittest.main()
