"""The muon-bins runner on V2-COVCMP's made-up world and a made-up set of 139.57 MeV members: every file in its real format, no real result opened."""
import contextlib
import io
import json
import math
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from scipy import stats

import test_v2_covcmp_run as W
import test_v2_projection_check_read as M
import v2_covcmp as v
import v2_covcmp_run as R
import v2_hadronic_cov as h
import v2_hadronic_cov_run as H
import v2_muon_joint as J
import v2_muon_joint_run as N

s1, sha, V, P = v.s1, R.sha, N.V, N.P
N_STAT, TOYS = 240, {t: x[:8] for t, x in R.TOYS.items()}
CUT = stats.chi2.ppf(math.erf(1 / math.sqrt(2)), 205)


class Members139(M.World):
    """The central, C_resp's members, the run periods and their truths, and the lists that name them."""

    def write(self):
        x = self.member("central", "data_b-_j-", {}, x=self.u0)
        for s in ("zero", *(f"{a}_{e}" for a in (*V.SPECIES, "xtalk") for e in ("m1", "p1"))):
            self.member("cresp", f"mp1s1_{s}_b-_j-", {})
        truths = {}
        for X in V.PERIODS:
            stem = f"5b_{X}_b-_j-"
            self.member("periods", stem, {})
            t = x * (1 + 0.05 * self.r.normal(size=(17, 16, 1, 1, 1)))
            m = {"schema": "ensemble-union/1", "definition": "139", "period": X, "input_npz_sha256": M.fake("input", stem)}
            truths[X] = self.put(f"truth-{X}.npz", M.packed(union_xsec=t, meta=json.dumps(m), **{f"union_edges_{i}": e for i, e in enumerate(V.UNION)}))
            self.truth[f"truth/{X}"] = t
        body = self.manifest("cresp")
        rec = (f'x\n{{"members": 11}}\nCERTIFIED: cresp139, 11 of 11 members\n== FILE class-manifest.tsv sha256={sha(body)} bytes={len(body)}\n').encode() + body + b"== END\n"
        self.share = {"PA": 0.5, "PB": 0.3, "PC": 0.2}
        per = {"parts": {"centrals": {"manifest": self.put("periods.tsv", self.manifest("periods")), "root": "."}},
               "exposure": self.put("exposure.json", {"constants": {"exposure_share": self.share}})}
        self.inputs = self.put("INPUTS.json", {"schema": "v2-projection-inputs/1", "definition": "139", "truths": truths,
                                               "cresp": {"inputs": self.put("cresp.json", {"record": self.put("rec.txt", rec), "root": "."})},
                                               "run_periods": {"inputs": self.put("per.json", per)}})
        return self

    def terms(self, pt_edges, reported):
        """The central and the two fractions in the reported muon bins, by plain sums."""
        def x(u):
            c = (u * V.VOLUME.reshape(V.SHAPE)).sum((2, 3, 4))
            return np.array([c[(V.UNION[0][:-1] >= lo) & (V.UNION[0][:-1] < hi)].sum(0) for lo, hi in zip(pt_edges[:-1], pt_edges[1:])]).ravel()[reported]
        g, C = x(self.truth["data_b-_j-"]), 0
        for s in V.SPECIES:
            d = (x(self.truth[f"mp1s1_{s}_p1_b-_j-"]) - x(self.truth[f"mp1s1_{s}_m1_b-_j-"])) / 2 / g
            C = C + np.outer(d, d)
        r = {X: x(self.truth[f"5b_{X}_b-_j-"]) / x(self.truth[f"truth/{X}"]) for X in V.PERIODS}
        mean, V2 = sum(self.share[X] * r[X] for X in r), sum(e * e for e in self.share.values())
        L = sum(self.share[X] * np.outer(r[X] / mean - 1, r[X] / mean - 1) for X in r) * V2 / (1 - V2)
        return g, C, L


class World(W.World):
    @classmethod
    def setUpClass(cls):
        for k, x in (("N_STAT", N_STAT), ("TOYS", TOYS)):
            cls.enterClassContext(mock.patch.object(W, k, x))
        super().setUpClass()
        code = {"nd-unfolding/v2_hadronic_cov.py": sha((W.ND / "v2_hadronic_cov.py").read_bytes())}
        (cls.d / "empty.json").write_text(json.dumps({"schema": "hadronic-cov-empty/1", "definition": "135", "weights_sha256": H.WEIGHTS, "check": {"equal": True},
                                                      "code_sha256": code, "empty": {"eavail": [], "q3": [], "w": [], "eavail_q3": [42], "eavail_w": []}}))
        a = {"reruns": cls.d / "reruns", "originals": cls.d / "originals", "s1-assembly": cls.d / "s1.npz", "half2d": cls.d, "out": cls.d / "covcmp"}
        with contextlib.redirect_stdout(io.StringIO()) as log:
            assert R.main([x for k, p in a.items() for x in (f"--{k}", str(p))] + ["--jobs", "2"]) == 0, log.getvalue()
        cls.m = Members139(cls.d / "m139").write()
        g, C, L = cls.m.terms(v.PUBLISHED_PT, cls.cells)
        cls.published = {"cells": cls.cells.tolist(), "g_B": g.tolist(), "f_B": (1.1 * g).tolist(),
                         "sigma_by_block": {"C_resp": (1.1 * g * np.sqrt(np.diag(C))).tolist(), "C_PL5D": (1.1 * g * np.sqrt(np.diag(L))).tolist()}}
        cls.enterClassContext(mock.patch.dict(N.PINS, {"bins": cls.pin(cls.d / "covcmp/bins-own.tsv"), "readout": cls.pin(cls.d / "covcmp/readout.json"),
                                                       "projection": cls.projection(cls.published)}))
        cls.enterClassContext(mock.patch.object(N, "INPUTS139", cls.m.inputs["sha256"]))
        cls.enterClassContext(mock.patch.object(P, "CENTRAL_UNION", cls.m.done["data_b-_j-"]["side"]))

    @staticmethod
    def pin(p):
        return str(p), sha(p.read_bytes())

    @classmethod
    def projection(cls, m):
        raw = json.dumps({"views": {"M205": m}}).encode()
        p = cls.d / f"projection-{sha(raw)[:8]}.json"
        p.write_bytes(raw)
        return cls.pin(p)

    def go(self, out="stopped", jobs=1, pins=None, **where):
        base = self.d / "m139"
        a = {"reruns": self.d / "reruns", "s1-assembly": self.d / "s1.npz", "inputs139": base / "INPUTS.json",
             "central139": base / "central/data_b-_j-/ensemble-union/data_b-_j-.union.npz", "out": self.d / out, **where}
        log, path, real = io.StringIO(), str(self.d / "empty.json"), R.git
        git = lambda *x: [path] if x[0] == "ls-files" else real(*x)  # noqa: E731
        with mock.patch.object(R, "PINS", self.pins), mock.patch.object(H, "EMPTY", path), mock.patch.object(R, "git", git), \
                mock.patch.dict(N.PINS, pins or {}), contextlib.redirect_stdout(log):
            rc = N.main([x for k, p in a.items() for x in (f"--{k}", str(p))] + ["--jobs", str(jobs)])
        return rc, log.getvalue()


class Run(World):
    def content(self, name, key="X"):
        """(muon bins on our edges x E_avail x q3 x W) of one member."""
        a = self.hist[name][key] * v.VOLUME.reshape(v.SHAPE)
        out = np.zeros((14, *v.SHAPE[1:]))
        np.add.at(out, W.PARENT, a)
        return out.reshape(224, 7, 7, 6)

    def drawn(self, t, f):
        """The drawn terms' covariance of ``f(member)`` by plain sums."""
        w = s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
        w = w / w.sum()
        C = np.cov(np.array([f(f"ll5d_{t}_stat_{b}") for b in range(1, N_STAT + 1)]).T, ddof=1)
        for b, n in W.BANDS.items():
            X, p = np.array([f(f"ll5d_{t}_block_{b}_{i}") for i in range(n)]), (w if b == s1.FLUX else np.full(n, 1 / n))
            C = C + (X - p @ X).T @ np.diag(p) @ (X - p @ X)
        return C

    def rest(self, t, f):
        """The laterals and the normalization, and C_model, of ``f(member)``."""
        c, F = f(f"ll5d_{t}_central_T"), f("data_b-_j-.union.npz")
        C, shift = 0.014 ** 2 * np.outer(c, c), {}
        for b in s1.LATERAL_BANDS:
            k = int(np.argmax(np.abs(self.delta[b])))
            shift[b] = np.sign(self.delta[b][k]) * (f(f"lat_{b}_1_b-_j-.union.npz") - f(f"lat_{b}_0_b-_j-.union.npz")) / 2 * c / F
            C = C + np.outer(shift[b], shift[b])
        g = [f(f"L-5D-PV_e_{x}.union.npz") / f("L-5D-PV_e_tune_v1.union.npz") - 1 for x in R.VERTICES]
        return C, sum(np.outer(d, d) for d in g) * np.outer(c, c), shift

    def test_the_whole_run(self):
        rc, log = self.go("out", jobs=2)
        self.assertEqual(rc, 0, log)
        out = {p.name: p.read_text() for p in (self.d / "out").iterdir()}
        self.assertEqual(sorted(out), ["bins.tsv", "controls.json", "directions.tsv", "readout.json"])
        for name, text in out.items():
            self.assertIn(f"{sha(text.encode())}  {name}", log)
        for name in ("bins.tsv", "directions.tsv"):
            self.assertFalse([x for ln in out[name].splitlines()[1:] for x in ln.split("\t") if "." in x and len(x) > 8 and x in log])
        c, r = json.loads(out["controls.json"]), json.loads(out["readout.json"])
        self.assertTrue(all(x["pass"] for k, x in c["controls"].items() if k != "classes"))
        self.assertLessEqual({"1", "2", "3", "4", "5", "terms"}, set(c["controls"]))
        for name in ("v2_muon_joint.py", "v2_muon_joint_run.py", "v2_covcmp.py", "v2_covcmp_run.py", "v2_projection_check_read.py"):
            self.assertEqual(c["code_sha256"][f"nd-unfolding/{name}"], sha((v.REPO / "nd-unfolding" / name).read_bytes()))
        self.assertEqual(sum(k.startswith("139/") for k in c["inputs_sha256"]), 1 + 1 + 2 + 16 + 3 + 6 + 3)      # inputs, central, C_resp's list and record, ...
        self.assertIn(f"files read at their sha256: {len(c['inputs_sha256'])}\n", log)
        self.assertIn("139.57 MeV", r["B"]["terms_from"])

        # everything again by plain sums over the made-up histograms, at one tune
        t, cells = "ar23", self.cells
        fm = s1.fine_map(v.REPO / R.PINS["h2_definition"][0]).reshape(224, 7, 7, 6)
        g = self.scale

        def scaled(name, key="X"):
            x = self.content(name, key)
            return x if name not in g else x * np.repeat(g[name], 16)[:, None, None, None]
        muon = lambda n, key="X": scaled(n, key).sum((1, 2, 3))[cells]  # noqa: E731
        box = lambda n, key="X": np.array([scaled(n, key)[fm == i].sum() for i in range(16)])  # noqa: E731
        central = scaled(f"ll5d_{t}_central_T")
        share = np.array([(central * (fm == i)).sum((1, 2, 3)) / central[fm == i].sum() for i in range(16)]).T[cells]
        d16 = self.drawn(t, box)
        lat, model, _ = self.rest(t, box)

        def added(C):
            lam, U = np.linalg.eigh(C / np.abs(C).max())
            phi = np.concatenate([np.full(8, J.PHI[2][1]), np.full(4, J.PHI[1][1]), np.full(4, J.PHI[0][1])])
            return (U * lam * (phi - 1)) @ U.T * np.abs(C).max()
        D, D0 = added(d16 + lat), added(d16)
        lat, model, shift = self.rest(t, muon)
        drawn = self.drawn(t, muon)
        C, X_T = drawn + lat + model, muon(f"ll5d_{t}_central_T")
        X, T = (np.array([muon(f"ll5d_{t}_toy_all_{s}", k) for s in TOYS[t]]) for k in "XT")
        draws = [self.draws[f"ll5d_{t}_toy_all_{s}"] for s in TOYS[t]]
        E = np.array([(a + sum(e["lateral_s"][b] * shift[b] for b in shift)) * (1 + 0.014 * e["normalization_z"]) for a, e in zip(X, draws)]) - T

        def chi2(M, use=slice(None)):
            M, e = M[use][:, use], E[:, use]
            u = np.sqrt(np.diag(M))
            return ((e / u) * np.linalg.solve(M / np.outer(u, u), (e / u).T).T).sum(1)
        a, seven = r["A"]["205 bins"][t], r["A"]["without the seven bins, decides nothing"][t]
        self.assertAlmostEqual((a["S"] + a["B"]) / chi2(C).mean(), 1, places=6)
        self.assertAlmostEqual((seven["S"] + seven["B"]) / chi2(C, np.flatnonzero(v.judged(cells))).mean(), 1, places=6)
        self.assertEqual((a["bins"], seven["bins"]), (205, 198))
        free = X_T - muon(f"ll5d_{t}_central_T", "T")
        u = np.sqrt(np.diag(C))
        self.assertAlmostEqual(a["B_without_noise"] / ((free / u) @ np.linalg.solve(C / np.outer(u, u), free / u)), 1, places=6)
        _, response, periods = self.m.terms(v.FINE[0], cells)
        x, b = np.outer(X_T, X_T), r["B"]["covered"][t]
        terms = {"scaling": share @ D @ share.T, "response": response * x, "periods": periods * x}
        self.assertEqual({k: b[k] for k in terms}, {k: int((chi2(C + m) <= CUT).sum()) for k, m in terms.items()})
        whole = chi2(C + sum(terms.values()))
        self.assertAlmostEqual(b["average_chi2_all"] / whole.mean(), 1, places=6)
        self.assertEqual((b["none"], b["all"]), (int((chi2(C) <= CUT).sum()), int((whole <= CUT).sum())))

        rows = {(q["binning"], int(q["bin"])): q for q in R.rows_of(out["bins.tsv"].encode())}
        self.assertEqual(sum(q["counted"] == "no" for q in rows.values()), 7)
        self.assertEqual(len(rows), 205 + 110)                  # the listed empty bin is left out
        self.assertNotIn(("eavail_q3", 42), rows)
        self.assertEqual(r["C"]["of"], 198 + 110)
        cut = {("muon", int(cells[130])): (int(cells[130]),), ("q3", 3): (slice(None), slice(None), 3), ("w", 5): (slice(None), slice(None), slice(None), 5),
               ("eavail", 0): (slice(None), 0), ("eavail_q3", 43): (slice(None), 6, 1), ("eavail_w", 7): (slice(None), 1, slice(None), 1)}
        for key, at in cut.items():
            f = lambda n, k="X", at=at: scaled(n, k)[at].sum()  # noqa: E731
            w = np.array([np.where(fm == i, central, 0)[at].sum() / central[fm == i].sum() for i in range(16)])
            d = np.array([f(f"ll5d_{t}_toy_all_{s}") - f(f"ll5d_{t}_toy_all_{s}", "T") for s in TOYS[t]])
            var = float(self.drawn(t, lambda n: np.array([f(n)])).squeeze())
            for k, y in (("without_scaling", var), ("scatter_over_uncertainty_with_scaling", var + w @ D0 @ w)):
                # the made-up cells have two nearly equal eigenvalues where the factor changes (4e-7 of the largest), so rounding shows in a small bin
                self.assertLess(abs(float(rows[key][f"{t}_{k}"]) / math.sqrt(d.var(ddof=1) / y) - 1), 1e-9 if y == var else 1e-7, (key, k))
        i = 5
        part = lambda n, k="X": (scaled(n, k) * (fm == i)).sum((1, 2, 3))[cells]  # noqa: E731
        toys = lambda f: np.var([f(f"ll5d_{t}_toy_all_{s}") - f(f"ll5d_{t}_toy_all_{s}", "T") for s in TOYS[t]], axis=0, ddof=1)  # noqa: E731
        got, base = r["C"]["in_the_sixteen_cells"][t][i], np.diag(self.drawn(t, part)).sum()
        self.assertAlmostEqual(got["sum_of_its_muon_bins"]["seen"], toys(part).sum() / base - 1, places=8)
        self.assertAlmostEqual(got["sum_of_its_muon_bins"]["added"] / (D0[i, i] * (share[:, i] ** 2).sum() / base), 1, places=8)
        self.assertAlmostEqual(got["whole"]["seen"], toys(box)[i] / d16[i, i] - 1, places=8)
        self.assertAlmostEqual(got["whole"]["added"] / (D0[i, i] / d16[i, i]), 1, places=8)

    def test_what_stops_it(self):
        def rows(change):
            head, *body = (self.d / "covcmp/bins-own.tsv").read_text().splitlines()
            at, line = head.split("\t").index(change), body[7].split("\t")
            line[at] = repr(float(line[at]) * (1 + 1e-6))
            p = self.d / f"bins-{change}.tsv"
            p.write_text("\n".join([head, *body[:7], "\t".join(line), *body[8:]]) + "\n")
            return {"bins": self.pin(p)}
        joint = json.loads((self.d / "covcmp/readout.json").read_text())
        joint["joint"]["own"]["ar23"]["covered"] += 1
        (self.d / "joint.json").write_text(json.dumps(joint))
        off = {k: {**self.published, "sigma_by_block": {**self.published["sigma_by_block"], k: [x * (1 + 1e-6) for x in self.published["sigma_by_block"][k]]}} for k in ("C_resp", "C_PL5D")}
        real = J.shares
        for why, k in (("control 2: another bias at g18", {"pins": rows("g18_bias")}), ("control 2: another uncertainty at ar23", {"pins": rows("ar23_sigma")}),
                       ("control 2: another joint count at ar23", {"pins": {"readout": self.pin(self.d / "joint.json")}}),
                       *(("published uncertainties", {"pins": {"projection": self.projection(m)}}) for m in off.values()),
                       ("inputs139|INPUTS.json", {"inputs139": self.d / "empty.json"}), ("cannot be read", {"central139": self.d / "nowhere"})):
            with self.subTest(why):
                rc, log = self.go(**k)
                self.assertEqual((rc, log.count("\n")), (3, 1), log)
                if "inputs139" not in k:
                    self.assertRegex(log, "^STOP .*" + why)
                self.assertFalse((self.d / "stopped").exists())
        with mock.patch.object(J, "shares", lambda a, b: real(a, b) * (1 + 1e-9)):
            self.assertRegex(self.go()[1], "^STOP control 4")
        with mock.patch.object(J, "control5", side_effect=v.Stop("control 5: planted")), mock.patch.object(R, "read_all", side_effect=AssertionError("read")):
            self.assertRegex(self.go()[1], "^STOP control 5: planted")


class Closed(unittest.TestCase):
    def test_only_the_three_lists_are_opened_in_a_closed_folder(self):
        f, ok = N.Files139(), "a" * 64
        for p in ("/x/ens-build-closed/runs/other.json", "/home/agent/ens-build-closed/runs/s1_assembly.npz"):
            with mock.patch.object(P.Files, "raw", side_effect=AssertionError("opened")), self.assertRaisesRegex(v.Stop, "closed file that was not allowed"):
                f.raw(p, ok)
        for s, p in N.CLOSED.items():
            with mock.patch.object(P.Files, "raw", return_value=b"") as raw:
                f.raw(p, s)
                self.assertEqual(raw.call_args.args, (Path(p), s))
                with self.assertRaisesRegex(v.Stop, "not allowed"):
                    f.raw(p, ok)
        with mock.patch.object(P.Files, "raw", return_value=b"") as raw:
            f.raw(N.CHECKOUTS[0] + "/docs/x.json", ok)
            self.assertEqual(raw.call_args.args, (v.REPO / "docs/x.json", ok))


if __name__ == "__main__":
    unittest.main()
