"""fd_gencmp139.py: the 135 record reproduced through the wrapper, and refs on a synthetic pair of rebuild jobs. No DEF 139 value
and no v2 value is printed; RealCarbon checks digests and flags of the carbon job's files where they are at home."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ND))
import fd_g_compare as fg  # noqa: E402
import fd_gencmp as G  # noqa: E402
import fd_gencmp139 as W  # noqa: E402
import fd_gencmp_kin as K  # noqa: E402

N = G.N_FINE
REAL = Path("/Users/josephbailey/ibu-chi-data/copyhome/gencmp-20261222T050823Z/unpacked/gencmp139-20261222T044554Z")
KEEP = W.FILES + ("FROZEN_NUWRO", "FROZEN_GIBUU", "READOUT_REPORTED", "READOUT_NOPL", "load_pins", "result", "write", "Inputs")
RNG = np.random.default_rng(20261222)
LOG = """GEN 135 OK; variants equal to the 135 rebuild's: 16 of 16; NOT COMPARED (gone): []
GEN 139 OK
ALT 135 OK: 5 arrays equal the reference bit for bit
ALT 139 OK: 3 arrays equal the reference bit for bit
GENIE 135 OK
GENIE 139 OK
"""
NLOG = """FLATS 135 OK 138 files, 135 bit for bit
GEN 135 OK: all 8 variants equal the 135 rebuild's bit for bit
FLATS 139 OK 138 files; 139 differs by 5 charged pions x 0.00457 GeV
GEN 139 OK
GENCMPN139 rc=0 end=2026-12-22T07:46:15Z
"""


def spd(scale):
    A = RNG.normal(size=(16, 16))
    return (A @ A.T / 16 + np.eye(16)) * np.outer(scale, scale)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        for k in KEEP:                       # bind() is for one process: put every name back after each test
            p = mock.patch.object(G, k, getattr(G, k))
            p.start()
            self.addCleanup(p.stop)

    def result(self, R):
        p = self.d / "R.npz"
        np.savez(p, **R)
        return [str(p), W.sha(p)]


class Reproduces135(Base):
    def test_ch_through_the_wrapper_gives_the_committed_135_record(self):
        pins, ro = G.load_pins(), G.FD / "fd/gencmp/readout"
        direct = self.d / "direct.json"
        G.main(["ch", "--a1-json", str(ro / "a1.json"), "--out", str(direct)])
        inp = G.Inputs()
        R = G.result(inp)
        files = {k: {"path": str(getattr(G, k)), "sha256": pins[str(getattr(G, k))]} for k in W.FILES}
        frozen = {k: {"path": getattr(G, k), "sha256": pins[getattr(G, k)]} for k in ("FROZEN_NUWRO", "FROZEN_GIBUU")}
        refs = {"def": "135", "label": "test", "files": files, "frozen": frozen, "a1": str(ro / "a1.json"), "caveats": [], "at_139": {}}
        (self.d / "refs.json").write_text(json.dumps(refs))
        out = self.d / "ch.json"
        g = [[str(p), pins[str(p)]] for p in (G.READOUT_REPORTED, G.READOUT_NOPL)]
        W.main(["ch", "--refs", str(self.d / "refs.json"), "--result", *self.result(R), "--g-reported", *g[0], "--g-nopl", *g[1],
                "--out", str(out)])
        got, want, plain = (json.loads(p.read_text())["generators"] for p in (out, ro / "ch.json", direct))
        self.assertEqual(got, plain)         # the wrapper changes nothing: every number equals the unwrapped script's, exactly

        def same(a, b, at):
            self.assertIs(type(a), type(b), at)
            if isinstance(a, dict):
                self.assertEqual(set(a), set(b), at)
                [same(a[k], b[k], f"{at}/{k}") for k in a]
            elif isinstance(a, list):
                self.assertEqual(len(a), len(b), at)
                [same(x, y, f"{at}[{i}]") for i, (x, y) in enumerate(zip(a, b))]
            elif isinstance(a, float):
                # against the record made in another environment: chi2 to A0's 1e-9; p, about exp(-chi2/2), magnifies it
                tol = 1e-7 if at.endswith("/p") else G.TOL_A0
                self.assertTrue(abs(a - b) <= tol * max(abs(a), abs(b)), f"{at}: {a!r} != {b!r}")
            else:
                self.assertEqual(a, b, at)
        for name in got:                     # a difference of two chi2 is held to A0's tolerance on the chi2 themselves
            a, b = (x[name].pop("delta_chi2_CH_minus_carbon") for x in (got, want))
            for key in b:
                for part in b[key]:
                    size = sum(want[name][t]["chi2"][key][part]["chi2"] for t in ("carbon", "CH"))
                    self.assertLessEqual(abs(a[key][part] - b[key][part]), G.TOL_A0 * size, f"{name} {key} {part}")
        same(got, want, "generators")


class Refs(Base):
    def jobs(self):
        """Two synthetic job directories laid out as gencmp139's and gencmpH139's."""
        c, h = self.d / "gencmp139", self.d / "gencmpH139"
        (c / "out").mkdir(parents=True)
        (h / "out/h139").mkdir(parents=True)
        (h / "out/genie139").mkdir()
        allv = ["gen", "wonly", "axisonly"] + [f"ana_s{s}" for s in K.SEEDS]

        def rebuild(d, samples, extra):
            outs, st = {}, {}
            for s in samples:
                x, v = RNG.uniform(1e-42, 2e-42, N), RNG.uniform(1e-90, 2e-90, N)
                for var in allv + (["ana_mn"] if s == "gibuu_C12" else []):
                    np.savez(d / f"{s}_{var}.npz", xsec_flat=x * (1 + 1e-3 * (var != "gen")), sumw2_flat=v, nevt_flat=np.ones(N))
                    outs[f"{s}_{var}"] = {"path": f"/pscratch/x/{s}_{var}.npz", "sha256": W.sha(d / f"{s}_{var}.npz")}
                st[s] = {"B0": True, "B2": "pass", "complete": True}
            (d / "rebuild.json").write_text(json.dumps({"status": st, "outputs": outs, **extra}))
        fz = {s: f"/pscratch/x/{s}_product.npz" for s in ("nuwro_C12", "gibuu_C12")}
        rebuild(c / "out", W.CARBON, {"B0": {s: {"xsec_bitwise": True, "sumw2_bitwise": True, "target": {"path": p}} for s, p in fz.items()},
                                      "inputs_read": [{"path": p, "sha256": hashlib.sha256(p.encode()).hexdigest()} for p in fz.values()]})
        rebuild(h / "out/h139", W.HYDROGEN, {})
        np.savez(h / "out/gibuu_H_alt_139.npz", xsec_flat=RNG.uniform(1e-42, 2e-42, N), sumw2_flat=RNG.uniform(1e-90, 2e-90, N), nevt_flat=np.ones(N))
        np.savez(h / "out/genie139/mp3a_fine_genie_cv.npz", xsec_H1=RNG.uniform(1e-44, 2e-44, N), sumw2_H1=RNG.uniform(1e-92, 2e-92, N),
                 meta_json=np.array("{}"))
        for pw in (c, h):
            self.relist(pw)
        (self.d / "job.log").write_text(LOG)
        self.n = self.d / "gencmpN139"
        for d in ("n135", "n139"):           # the 135 arrays sit beside the 139 ones and must not be taken for them
            (self.n / "out" / d).mkdir(parents=True)
            rebuild(self.n / "out" / d, W.NATIVE, {})
        self.relist(self.n)
        (self.d / "native.log").write_text(NLOG)
        return c, h

    @staticmethod
    def relist(pw):
        (pw / "out.sha256").write_text("".join(f"{W.sha(p)}  {p.relative_to(pw)}\n" for p in sorted((pw / "out").rglob("*.*")) if p.is_file()))

    def refs(self, c, h, native=False):
        W.main(["refs", "--carbon", str(c), "--hydrogen", str(h), "--job-log", str(self.d / "job.log"), "--out", str(self.d / "refs"),
                *(["--native", str(self.n), "--native-log", str(self.d / "native.log")] if native else [])])
        return self.d / "refs/refs.json"

    def ready_for_ch(self):
        """refs and defs made, and Stage G's two readouts as version 2 has them: NuWro and GiBUU on carbon in the ANALYSIS definitions."""
        rj = self.refs(*self.jobs())
        refs = json.loads(rj.read_text())
        U = G.cell_matrix()
        f = U @ RNG.uniform(1e-42, 2e-42, N)
        base = spd(0.05 * f)
        R = {"f": f, "nopl": base, "reported": base + spd(0.01 * f)}
        res = self.result(R)
        with mock.patch.object(G, "write", G.write):
            W.main(["defs", "--refs", str(rj), "--result", *res, "--out", str(self.d / "defs.json")])

        def stage_g(ana=True):
            args = []
            for k, flag in (("reported", "--g-reported"), ("nopl", "--g-nopl")):
                rows = []
                for name, key, cells in (("nuwro", "NUWRO_NPZ", G.ALL_CELLS), ("gibuu", "GIBUU_NPZ", G.GIBUU_CELLS)):
                    with np.load(refs["files"][key]["path"]) as z:
                        x, v = (G.seed_mean(Path(refs["rebuilt"]), f"{name}_C12", K.SEEDS)[:2] if ana else (z["xsec_C12_frozen"], z["sumw2_C12_frozen"]))
                    q = fg.compare(f, *G.integrate(U, x, v, cells), R[k], cells, k)
                    rows.append({"name": name, **{p: {"chi2": q[p]["chi2"]} for p in ("total", "shape_only")}})
                p = self.d / f"g_{k}.json"
                p.write_text(json.dumps({"predictions": rows}))
                args += [flag, str(p), W.sha(p)]
            return args
        return rj, refs, res, stage_g

    def ch(self, rj, res, args, defs=True):
        """ch in a clean fd_gencmp: bind() is for one process."""
        with mock.patch.multiple(G, **{k: getattr(G, k) for k in KEEP}):
            W.main(["ch", "--refs", str(rj), "--result", *res, *args, *(["--defs", str(self.d / "defs.json"), W.sha(self.d / "defs.json")] if defs else []),
                    "--out", str(self.d / "ch.json")])
        return json.loads((self.d / "ch.json").read_text())

    def test_refs_then_defs_then_ch(self):
        rj, refs, res, stage_g = self.ready_for_ch()
        self.assertEqual((refs["caveats"], refs["def"]), ([], "139"))
        self.assertEqual(refs["job_log"]["sha256"], W.sha(self.d / "job.log"))
        r = json.loads((self.d / "defs.json").read_text())
        self.assertEqual(r["not_read"], [])
        self.assertTrue(all("CH" in r["generators"][g] for g in ("genie_cv", "genie_mec", "nuwro", "gibuu")))
        self.assertIn("PRELIMINARY", r["label"])
        self.assertEqual(r["result"]["sha256"], res[1])
        args, said = stage_g(), io.StringIO()
        with contextlib.redirect_stdout(said):
            c = self.ch(rj, res, args)
        for o in (c, r):
            self.assertEqual(o["refs_sha256"], W.sha(rj))
            self.assertIn("made at 135", o["at_139"]["labels"])
        for n in ("nuwro", "gibuu"):
            for t in ("carbon", "CH"):
                self.assertEqual(c["generators"][n][t]["chi2"], r["generators"][n][t]["generator_definitions"]["chi2"])
        # the record names the two real Stage G files, says what A0 rests on, and counts eight independent comparisons
        self.assertEqual({c["inputs"][args[i]]["sha256"] for i in (1, 4)}, {args[2], args[5]})
        self.assertIn("almost an identity", c["at_139"]["A0"])
        self.assertNotIn("A0", r["at_139"])
        self.assertEqual(c["defs_sha256"], W.sha(self.d / "defs.json"))
        self.assertEqual(said.getvalue().count("in the analysis definitions, from defs.json, is Stage G's"), 8)

    def test_ch_refuses_another_stage_g_or_another_defs(self):
        rj, _, res, stage_g = self.ready_for_ch()
        good = stage_g()
        self.ch(rj, res, good)
        (self.d / "ch.json").unlink()

        def stops(args, why, defs=True):
            with self.assertRaises(fg.Stop) as e:
                self.ch(rj, res, args, defs)
            self.assertIn(why, str(e.exception))
            self.assertFalse((self.d / "ch.json").exists())
        stops(good, "needs --defs", False)
        for flag in (1, 4):                                  # each of the eight chi2
            p, raw = Path(good[flag]), Path(good[flag]).read_bytes()
            for i in (0, 1):
                for part in ("total", "shape_only"):
                    o = json.loads(raw)
                    o["predictions"][i][part]["chi2"] *= 1 + 1e-6
                    p.write_text(json.dumps(o))
                    stops([*good[:flag + 1], W.sha(p), *good[flag + 2:]], o["predictions"][i]["name"])
            p.write_bytes(raw)
        dj, raw = self.d / "defs.json", (self.d / "defs.json").read_bytes()

        def edited(f, why):
            o = json.loads(raw)
            f(o)
            dj.write_text(json.dumps(o))
            stops(good, why)
        edited(lambda o: o.update(refs_sha256="0" * 64), "other references or another result")
        edited(lambda o: o["result"].update(sha256="0" * 64), "other references or another result")
        edited(lambda o: o.update({"def": "135"}), "isn't at 139")
        edited(lambda o: o.update(schema="x"), "isn't at 139")
        edited(lambda o: o["generators"].pop("gibuu"), "no carbon row")
        edited(lambda o: o["generators"]["nuwro"].pop("carbon"), "no carbon row")
        dj.write_bytes(raw)
        with mock.patch.multiple(G, **{k: getattr(G, k) for k in KEEP}), self.assertRaises(fg.Stop):
            W.main(["ch", "--refs", str(rj), "--result", *res, *good, "--defs", str(dj), "0" * 64, "--out", str(self.d / "ch.json")])
        stops(stage_g(ana=False), "nuwro carbon reported total")   # version 1's kind of Stage G: the generators' own definitions

    def test_refs_with_native_then_native(self):
        rj = self.refs(*self.jobs(), native=True)
        refs = json.loads(rj.read_text())
        built = Path(refs["rebuilt"])
        self.assertEqual(len(list(built.glob("nuwro_CHnative_*.npz"))), 8)
        for p in built.glob("nuwro_CHnative_*.npz"):
            self.assertEqual(p.read_bytes(), (self.n / "out/n139" / p.name).read_bytes())
        self.assertEqual(refs["native_job_log"]["sha256"], W.sha(self.d / "native.log"))
        U = G.cell_matrix()
        f = U @ RNG.uniform(1e-42, 2e-42, N)
        base = spd(0.05 * f)
        W.main(["native", "--refs", str(rj), "--result", *self.result({"f": f, "nopl": base, "reported": base + spd(0.01 * f)}),
                "--out", str(self.d / "native.json")])
        r = json.loads((self.d / "native.json").read_text())
        with np.load(refs["files"]["NUWRO_NPZ"]["path"]) as z, np.load(built / "nuwro_CHnative_gen.npz") as y:
            gA, VA = G.integrate(U, z["xsec_CH"], z["sumw2_CH"], G.ALL_CELLS)
            gD, VD = G.integrate(U, y["xsec_flat"], y["sumw2_flat"], G.ALL_CELLS)
        self.assertEqual(r["generator_definitions"]["rule"], json.loads(json.dumps(G.native_rule(gA, VA, gD, VD, G.ALL_CELLS))))
        self.assertIn("rule", r["analysis_definitions"])
        self.assertIn("no earlier native", r["at_139"]["native"])
        self.assertIn("PRELIMINARY", r["label"])

    def test_native_leaves_the_other_files_as_they_were(self):
        jobs = self.jobs()
        a = json.loads(self.refs(*jobs).read_text())
        (self.d / "refs").rename(self.d / "refs-without")
        b = json.loads(self.refs(*jobs, native=True).read_text())
        self.assertEqual({k: v["sha256"] for k, v in a["files"].items()}, {k: v["sha256"] for k, v in b["files"].items()})
        self.assertNotIn("native", a["at_139"])
        a["rebuilt"] = str(self.d / "refs-without/rebuilt")
        (self.d / "without.json").write_text(json.dumps(a))
        with self.assertRaises(fg.Stop):
            W.main(["native", "--refs", str(self.d / "without.json"), "--result", "x", "0" * 64, "--out", str(self.d / "o.json")])

    def test_a_bad_native_job_is_refused(self):
        def edit(rel, f):
            p = self.n / rel
            p.write_bytes(f(p.read_bytes()))
        for name, f in {"array": lambda: edit("out/n139/nuwro_CHnative_wonly.npz", lambda b: b + b" "),
                        "record": lambda: edit("out/n139/rebuild.json", lambda b: b + b" "),
                        "incomplete": lambda: (edit("out/n139/rebuild.json", lambda b: b.replace(b'"complete": true', b'"complete": false')), self.relist(self.n)),
                        **{f"log {i}": lambda ln=ln: (self.d / "native.log").write_text(NLOG.replace(ln, "")) for i, ln in enumerate(NLOG.splitlines(keepends=True))}}.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as t:
                self.d = Path(t)
                jobs = self.jobs()
                f()
                with self.assertRaises(fg.Stop):
                    self.refs(*jobs, native=True)
                self.assertFalse((self.d / "refs").exists() and name != "array")
        with self.assertRaises(SystemExit):
            W.main(["refs", "--carbon", "a", "--hydrogen", "b", "--job-log", "c", "--out", "d", "--native", "e"])

    def test_a_changed_array_is_refused(self):
        for rel in ("out/nuwro_C12_wonly.npz", "H/out/h139/gibuu_H_ana_s%d.npz" % K.SEEDS[0], "H/out/gibuu_H_alt_139.npz",
                    "H/out/genie139/mp3a_fine_genie_cv.npz", "out/rebuild.json", "H/out/h139/rebuild.json"):
            with self.subTest(rel), tempfile.TemporaryDirectory() as t:
                self.d = Path(t)
                c, h = self.jobs()
                p = h / rel[2:] if rel.startswith("H/") else c / rel
                p.write_bytes(p.read_bytes() + b" ")
                with self.assertRaises(fg.Stop):
                    self.refs(c, h)

    def test_an_incomplete_sample_or_a_b0_that_is_not_bitwise_is_refused(self):
        for pw, rel, path, val in ((1, "out/h139/rebuild.json", ("status", "gibuu_H", "complete"), False),
                                   (0, "out/rebuild.json", ("status", "genie_mec", "B0"), False),
                                   (0, "out/rebuild.json", ("B0", "nuwro_C12", "sumw2_bitwise"), False)):
            with self.subTest(path), tempfile.TemporaryDirectory() as t:
                self.d = Path(t)
                jobs = self.jobs()
                p = jobs[pw] / rel
                r = json.loads(p.read_text())
                r[path[0]][path[1]][path[2]] = val
                p.write_text(json.dumps(r))
                self.relist(jobs[pw])
                with self.assertRaises(fg.Stop):
                    self.refs(*jobs)


@unittest.skipUnless(REAL.is_dir(), "the carbon job's files are not on this machine")
class RealCarbon(unittest.TestCase):
    def test_the_real_carbon_job_passes_the_checks(self):
        rb, status, frozen = W.carbon_job(REAL)
        self.assertEqual(set(status), set(W.CARBON))
        self.assertEqual(len(W.outputs(rb, REAL / "out", W.CARBON)), 33)
        products = ND.parent / "docs/orchestration/state/v2-20261130/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/products.sha256"
        order3 = {p: s for s, p in (ln.split() for ln in products.read_text().splitlines() if ln.strip())}
        for f in frozen.values():            # what B0 compared with is order 3's committed product
            self.assertEqual(order3[f["path"]], f["sha256"])


class Log(unittest.TestCase):
    def test_what_was_not_compared_is_carried(self):
        self.assertEqual(W.caveats(LOG), [])
        a = LOG.replace("16 of 16; NOT COMPARED (gone): []", "15 of 16; NOT COMPARED (gone): ['nuwro_H_wonly']")
        self.assertIn("nuwro_H_wonly", W.caveats(a)[0])
        b = LOG.replace("GENIE 135 OK", "GENIE 135 NOT DONE: gone from /x: ['phi_t.npz']")
        self.assertIn("GENIE hydrogen NOT DONE", W.caveats(b)[0])

    def test_a_log_without_a_step_is_refused(self):
        for line in LOG.splitlines(keepends=True):
            with self.subTest(line), self.assertRaises(fg.Stop):
                W.caveats(LOG.replace(line, ""))


class Result(Base):
    def test_a_bad_result_is_refused(self):
        f = np.full(16, 1e-39)
        base = spd(0.05 * f)
        good = {"f": f, "nopl": base, "reported": base + spd(0.01 * f)}
        W.v2_result(*self.result(good))
        asym = good["reported"].copy()
        asym[0, 1] *= 2
        for name, bad in (("negative", {**good, "f": -f}), ("asymmetric", {**good, "reported": asym}),
                          ("smaller with C_PL", {**good, "reported": base, "nopl": good["reported"]}),
                          ("extra", {**good, "x": f}), ("short", {**good, "f": f[:15]})):
            with self.subTest(name), self.assertRaises(fg.Stop):
                W.v2_result(*self.result(bad))
        with self.assertRaises(fg.Stop):
            W.v2_result(self.result(good)[0], "0" * 64)


if __name__ == "__main__":
    unittest.main()
