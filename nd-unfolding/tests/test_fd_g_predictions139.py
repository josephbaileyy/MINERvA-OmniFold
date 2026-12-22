"""fd_g_predictions139.py on a synthetic pair of rebuild jobs and a synthetic result. No DEF 139 value and no version 2 value is read."""
import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
for p in (str(ND), str(ND / "tests")):
    if p not in sys.path:
        sys.path.insert(1, p)
import fd_chain_profile as C  # noqa: E402
import fd_g_compare as fg  # noqa: E402
import fd_g_figures as FG  # noqa: E402
import fd_g_predictions139 as P  # noqa: E402
import fd_gencmp as G  # noqa: E402
import fd_gencmp139 as W  # noqa: E402
import fd_gencmp_e as E  # noqa: E402
import fd_gencmp_kin as K  # noqa: E402
import s1_assemble as sa  # noqa: E402
import test_fd_g_compare as TG  # noqa: E402
import test_fd_gencmp139 as T  # noqa: E402

N = G.N_FINE


class Made(T.Base):
    """Synthetic jobs, then the real refs and defs steps, then this script."""
    jobs, refs, relist = T.Refs.jobs, T.Refs.refs, staticmethod(T.Refs.relist)

    def setUp(self):
        super().setUp()
        self.printed = io.StringIO()
        quiet = contextlib.redirect_stdout(self.printed)
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        self.c, self.h = self.jobs()
        for pw, samples in ((self.c / "out", W.CARBON), (self.h / "out/h139", W.HYDROGEN)):    # five different seeds
            rb = json.loads((pw / "rebuild.json").read_text())
            for s in samples:
                for i, seed in enumerate(K.SEEDS):
                    p = pw / f"{s}_ana_s{seed}.npz"
                    with np.load(p) as z:
                        a = {k: z[k] for k in z.files}
                    np.savez(p, **{**a, "xsec_flat": a["xsec_flat"] * (1 + 0.01 * i), "nevt_flat": a["nevt_flat"] + i})
                    rb["outputs"][f"{s}_ana_s{seed}"]["sha256"] = W.sha(p)
            (pw / "rebuild.json").write_text(json.dumps(rb))
        self.relist(self.c)
        self.relist(self.h)
        self.rj = self.refs(self.c, self.h)
        U = G.cell_matrix()
        f = U @ T.RNG.uniform(1e-42, 2e-42, N)
        base = T.spd(0.05 * f)
        self.R = {"f": f, "nopl": base, "reported": base + T.spd(0.01 * f)}
        self.res = self.result(self.R)
        self.dj = self.d / "defs.json"
        with mock.patch.multiple(G, write=G.write, result=G.result, load_pins=G.load_pins):
            W.main(["defs", "--refs", str(self.rj), "--result", *self.res, "--out", str(self.dj)])
        self.tune = self.d / "truth_ALL.npz"
        np.savez(self.tune, xsec_flat=T.RNG.uniform(1e-42, 2e-42, N), sumw2_flat=np.ones(N), nevt_flat=np.ones(N),
                 **{f"edges_{ax}": np.asarray(sa.s1.FINE[ax], float) for ax in sa.s1.AXES},
                 meta_json=np.asarray(json.dumps({"schema": "s5p-mc-truth-pred/1"})))
        self.pin_tune()

    def pin_tune(self):
        p = mock.patch.object(P, "TUNE_SHA256", W.sha(self.tune))
        p.start()
        self.addCleanup(p.stop)

    def run_it(self, out="pred", **kw):
        a = {"refs": [self.rj], "carbon": [self.c], "hydrogen": [self.h], "defs": [self.dj, W.sha(self.dj)], "result": self.res,
             "tune": [self.tune], "out": [self.d / out], **kw}
        P.main([str(x) for k, v in a.items() for x in (f"--{k}", *v)])
        return self.d / out

    def edit_defs(self, f):
        o = json.loads(self.dj.read_text())
        f(o)
        self.dj.write_text(json.dumps(o))

    def seeds(self, pw, s):
        z = [np.load(pw / f"{s}_ana_s{seed}.npz") for seed in K.SEEDS]
        return [np.mean([q[k] for q in z], axis=0) for k in ("xsec_flat", "sumw2_flat")]


class Files(Made):
    def test_both_sets_hold_the_declared_arrays(self):
        out = self.run_it()
        c, h = self.c / "out", self.h / "out/h139"
        for w, carbon_only in (("ch", False), ("fig10", True)):
            specs = E.load_chdefs(out / w)                  # the chain's own reader takes it: names, order, cells, digests
            sums = sa.load_manifest(out / w / "SHA256SUMS")
            self.assertEqual({s["path"]: s["sha256"] for s in specs}, dict(sums))
            for s in specs[:4]:
                name = s["name"]
                x, v = self.seeds(c, name if name.startswith("genie") else f"{name}_C12")
                if not carbon_only and not name.startswith("genie"):
                    xh, vh = self.seeds(h, f"{name}_H")
                    x, v = 12 / 13 * x + xh / 13, (12 / 13) ** 2 * v + vh / 169
                with np.load(out / w / s["path"]) as z:
                    np.testing.assert_allclose(z["xsec_flat"], x, rtol=1e-13)
                    np.testing.assert_allclose(z["sumw2_flat"], v, rtol=1e-13)
                    self.assertEqual(json.loads(str(z["meta_json"]))["label"], s["label"])
            self.assertEqual((out / w / specs[4]["path"]).read_bytes(), self.tune.read_bytes())

    def test_the_same_inputs_give_the_same_bytes(self):
        a, b = self.run_it("a"), self.run_it("b")
        got, again = ({str(p.relative_to(d)): p.read_bytes() for p in d.rglob("*") if p.is_file()} for d in (a, b))
        self.assertEqual(got, again)
        self.assertEqual(sum(n.endswith("SHA256SUMS") for n in got), 2)
        self.assertEqual({p.name for p in self.d.glob(".*")}, set())          # no working folder is left

    def test_a_run_that_passes_prints_no_result(self):
        self.printed.truncate(0)
        self.run_it()
        for ln in self.printed.getvalue().strip("\x00").splitlines():
            self.assertRegex(ln, r"^(\[PASS E0\] \w+: (g on its cells is defs\.json's to 1e-12 \(worst relative \d\.\d\de[-+]\d\d\)|"
                                 r"(reported|without_C_PL5D) (total|shape_only) chi2 is defs\.json's)|"
                                 r"(ch|fig10): 5 predictions; SHA256SUMS [0-9a-f]{64}, predictions\.json [0-9a-f]{64})$")
        self.assertEqual(self.printed.getvalue().count("[PASS E0]"), 2 * 4 * 5)

    def test_every_label(self):
        out = self.run_it()
        for w in P.SETS:
            made = {s["name"]: s["label"] for s in json.loads((out / w / "predictions.json").read_text())["predictions"]}
            self.assertEqual(made["mnvtune_v1"], fg.PREDICTIONS[-1]["label"])
            if w == "ch":
                self.assertEqual([made[p["name"]] for p in E.CHDEFS], [p["label"] for p in E.CHDEFS])
        ana = "analysis definitions"
        self.assertEqual([made[n] for n in ("genie_cv", "genie_mec")],
                         [f"GENIE 2.12.10 CV, no MEC; CH, {ana}", f"GENIE 2.12.10 + Valencia MEC; CH, {ana}"])
        for old in fg.PREDICTIONS[2:4]:         # the older label, every word of it, with the definitions added after the target
            self.assertEqual(made[old["name"]].replace(f"; {ana}", ""), old["label"])
            self.assertIn(f"{fg.C12_LABEL}; {ana}", made[old["name"]])

    def test_stage_g_runs_on_the_fig10_set_given_as_its_setting(self):
        out = self.run_it() / "fig10"
        tree = TG.Tree(self.d / "stage-g").write()
        specs = tuple({**s, "meta": tuple(s["meta"])} for s in json.loads((out / "predictions.json").read_text())["predictions"])
        argv = list(tree.argv)
        argv[argv.index("--s5p-sums") + 1], argv[argv.index("--s5p-root") + 1] = str(out / "SHA256SUMS"), str(out)
        pins = {**tree.pins, "s5p_sums": W.sha(out / "SHA256SUMS")}
        with mock.patch.object(fg, "PREDICTIONS", specs):
            self.assertEqual(fg.run(fg.build_args(argv), pins), 0)
        U, made = G.cell_matrix(), json.loads((tree.out / "readout.json").read_text())["predictions"]
        self.assertEqual([(q["name"], q["label"]) for q in made], [(s["name"], s["label"]) for s in specs])
        for q, s in zip(made, specs):
            cells = G.ALL_CELLS if s["cells"] == "all" else G.GIBUU_CELLS
            with np.load(out / s["path"]) as z:
                np.testing.assert_allclose(q["g"], (U @ z["xsec_flat"])[cells], rtol=1e-12)

    def test_stage_g_accepts_each_fig10_file(self):
        out = self.run_it() / "fig10"
        specs = tuple({**s, "meta": tuple(s["meta"])} for s in json.loads((out / "predictions.json").read_text())["predictions"])
        self.assertEqual([set(s) for s in specs], [set(s) for s in fg.PREDICTIONS])
        for s in specs:
            self.assertEqual(fg.prediction_problems(out / s["path"], s), [])
        for name, words in FG.QUALIFIERS.items():           # what the figures must print beside a name is still in its label
            label = next(s["label"] for s in specs if s["name"] == name)
            for q in words:
                self.assertIn(q, label)

    def test_the_chain_profile_takes_the_fig10_set(self):
        made = json.loads((self.run_it() / "fig10/predictions.json").read_text())["predictions"]
        specs = tuple({**s, "meta": tuple(s["meta"])} for s in made)
        todo, bad = [], []
        out = C.fill(json.loads(json.dumps(C.encode(specs))), C.encode(fg.PREDICTIONS), "PREDICTIONS", todo, bad)
        self.assertEqual((todo, bad), ([], []))
        self.assertEqual(C.decode(out, fg.PREDICTIONS), specs)

    def test_the_two_sets_name_no_file_alike_unless_it_is_the_same(self):
        self.assertFalse({p["path"] for p in P.SETS["ch"]} & {p["path"] for p in P.SETS["fig10"]})
        self.assertTrue(all("carbon" in p["path"] and p["target"] == "carbon" and fg.C12_LABEL in p["label"] for p in P.SETS["fig10"][2:]))


class Refused(Made):
    def refuse(self, **kw):
        with self.assertRaises((fg.Stop, SystemExit)) as e:
            self.run_it(**kw)
        self.assertFalse((self.d / "pred").exists())
        return str(e.exception)

    def test_wrong_digests(self):
        self.assertIn("pinned", self.refuse(defs=[self.dj, "0" * 64]))
        self.assertIn("another version 2 result", self.refuse(result=[self.res[0], "0" * 64]))

    def test_only_the_recorded_tune_file(self):
        rows = (ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                "period-truth-union-20261222/truths.tsv").read_text().splitlines()
        mock.patch.stopall()
        self.assertEqual([r.split("\t")[1] for r in rows if r.startswith("ALL\t")], [P.TUNE_SHA256])
        self.assertIn("pinned", self.refuse())          # the synthetic truth is well formed, but not that file

    def test_a_file_stage_g_would_refuse_leaves_nothing(self):
        with np.load(self.tune) as z:
            a = {k: z[k] for k in z.files}
        a["edges_pt"] = a["edges_pt"] * 1.001
        np.savez(self.tune, **a)
        self.pin_tune()
        self.assertIn("Stage G would refuse", self.refuse())
        self.assertEqual({p.name for p in self.d.glob(".*")}, set())

    def test_an_array_changed_after_its_check_is_not_used(self):
        real, d = P.make, Path(json.loads(self.rj.read_text())["rebuilt"])
        want = {p.name: p.read_bytes() for p in (self.run_it("before") / "fig10/g139").iterdir()}

        def late(*a):
            for p in d.glob("*_ana_s*.npz"):
                p.write_bytes(b"changed")
            return real(*a)
        with mock.patch.object(P, "make", late):
            out = self.run_it()
        self.assertEqual({p.name: p.read_bytes() for p in (out / "fig10/g139").iterdir()}, want)

    def test_a_directory_made_meanwhile_is_left_alone(self):
        real = P.make

        def late(*a):
            (self.d / "pred").mkdir(exist_ok=True)
            return real(*a)
        with mock.patch.object(P, "make", late), self.assertRaises(fg.Stop):
            self.run_it()
        self.assertEqual(list((self.d / "pred").iterdir()), [])

    def test_defs_made_from_something_else(self):
        for key, val, word in (("refs_sha256", "0" * 64, "references"), ("rebuild_json_sha256", "0" * 64, "rebuild.json")):
            with self.subTest(key):
                keep = self.dj.read_bytes()
                self.edit_defs(lambda o: o.__setitem__(key, val))
                self.assertIn(word, self.refuse())
                self.dj.write_bytes(keep)

    def test_a_carbon_number_in_defs_that_the_file_does_not_give(self):
        def g(o):
            o["generators"]["nuwro"]["carbon"]["analysis_definitions"]["g"][3] *= 1 + 5e-12

        def chi2(o):
            o["generators"]["gibuu"]["carbon"]["analysis_definitions"]["chi2"]["without_C_PL5D"]["shape_only"]["chi2"] *= 1 + 5e-12

        def cells(o):
            o["generators"]["gibuu"]["carbon"]["cells"].reverse()
        keep = self.dj.read_bytes()
        for f, word in ((g, "nuwro"), (chi2, "gibuu"), (cells, "other cells")):
            with self.subTest(f.__name__):
                self.edit_defs(f)
                self.assertIn(word, self.refuse())
                self.dj.write_bytes(keep)

    def test_a_changed_array(self):
        d = Path(json.loads(self.rj.read_text())["rebuilt"])
        for n in (f"nuwro_C12_ana_s{K.SEEDS[4]}", f"gibuu_H_ana_s{K.SEEDS[0]}"):
            with self.subTest(n):
                p = d / f"{n}.npz"
                keep = p.read_bytes()
                p.write_bytes(keep + b" ")
                self.assertIn(n, self.refuse())
                p.write_bytes(keep)

    def test_another_job(self):
        p = self.h / "out/h139/rebuild.json"
        p.write_bytes(p.read_bytes() + b" ")
        self.relist(self.h)
        self.assertIn("hydrogen job", self.refuse())

    def test_nothing_is_overwritten(self):
        out = self.run_it()
        before = hashlib.sha256((out / "ch/SHA256SUMS").read_bytes()).hexdigest()
        with self.assertRaises(fg.Stop):
            self.run_it()
        self.assertEqual(hashlib.sha256((out / "ch/SHA256SUMS").read_bytes()).hexdigest(), before)


if __name__ == "__main__":
    unittest.main()
