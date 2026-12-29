#!/usr/bin/env python3
"""Controls for ``ref_g1_139_own.py``: made-up events through the real driver, the real parsers and ens-build's own ``swap``.

Two banks: in RIGHT, every event has its universe's own weight from the start; in SAVED, the missed ones carry the central weight, as in version 2's
files. The program on SAVED must give what the unchanged driver gives on RIGHT, bit for bit. Nothing here reads an analysis input."""
import contextlib
import copy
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

import test_ref_g1_139 as T  # its made-up events, configuration and O_NOATIME substitute
import ref_g1_139_own as O  # puts fv_batch's folder on the path
import fv_batch

G, R, LIB, INPUTS, BKG = T.G, T.R, T.LIB, T.INPUTS, T.BKG
N = len(INPUTS["w_truth"])
FOLDER = Path(tempfile.mkdtemp(prefix="ref-g1-own-"))
TAG, PLAIN = "MaRES_0", ("MaRES", "0")


def setUpModule():
    """The two banks, the map and a list of column sums."""
    global MISSED, ROW, SUMS
    rng = np.random.default_rng(11)
    MISSED = ~np.asarray(INPUTS["pass_reco"])
    order = rng.permutation(N)                                     # the list of true events is in another order
    ROW = np.empty(N, np.int32)
    ROW[order] = np.arange(N)
    gen = np.asarray(INPUTS["MCgen"], float).copy()
    gen[np.any(gen < -9000, axis=1)] = np.nan
    truth = {f"td_{k}": gen[order, i] for i, k in enumerate(("pt", "pz", "ea", "q3", "w"))}
    wt = INPUTS["w_truth"] * rng.uniform(0.7, 1.4, N)
    wt[:5] = np.nan                                                # as in the real files; read as zero
    arrays = {"wr": np.where(MISSED, INPUTS["w_reco"], wt * 0.99), "tdw": wt[order], "bkgw": BKG["bkg_w"] * 1.05}
    for bank, column in (("right", wt), ("saved", np.where(MISSED, INPUTS["w_truth"], wt))):
        (FOLDER / bank).mkdir()
        np.savez(FOLDER / bank / "cv.npz", MCgen=gen, MCreco=INPUTS["MCreco"], pass_reco=INPUTS["pass_reco"], pass_truth=INPUTS["pass_truth"],
                 measured=INPUTS["measured"], bkg_cols=BKG["bkg_reco"], **truth)
        for k, v in {**arrays, "wt": column}.items():
            np.save(FOLDER / bank / f"{TAG}_{k}.npy", v)
    np.savez(FOLDER / "map.npz", truth_row=ROW, missed=MISSED)
    SUMS = {b: G.sha256(FOLDER / b / f"{TAG}_wt.npy") for b in ("right", "saved")}


def tearDownModule():
    shutil.rmtree(FOLDER)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_on(self, bank):
        run = copy.copy(T.RUN)
        run.cfg = T.cfg_with(inputs__bank=str(FOLDER / bank), inputs__bank_cv_sha256=G.sha256(FOLDER / bank / "cv.npz"))
        run._bank_cv, run.staged = None, G.Staged(self.tmp / f"stage-{bank}-{len(list(self.tmp.iterdir()))}")
        return run

    def own(self, **over):
        """OwnWeights as after its checks, which class Pins tests."""
        o = O.OwnWeights.__new__(O.OwnWeights)
        o.pins = {"map": str(FOLDER / "map.npz"), "map_sha256": G.sha256(FOLDER / "map.npz"), "code_sha256": {"p": "c" * 64}, **over}
        o.columns, o.map = {TAG: SUMS["right"]}, None
        return o

    def universe(self, bank, function=None, unit=PLAIN):
        run = self.run_on(bank)
        n_sent = int(np.any(np.asarray(INPUTS["MCgen"]) < -9000, axis=1).sum())
        with mock.patch.object(LIB.uni, "SENTINEL_ROWS", n_sent), G.read_guards((FOLDER,), (G.REPO, self.tmp), root=False):
            return (function or G.Run.universe)(run, *unit)


class Weights(Case):
    def test_saved_files_and_map_give_what_the_right_files_give(self):
        want, m0 = self.universe("right")
        o = self.own()
        got, m1 = self.universe("saved", o.wrap(G.Run.universe))
        old, m2 = self.universe("saved")
        for k in ("F_fold", "F_sub"):
            np.testing.assert_array_equal(got[k], want[k])
            self.assertFalse(np.array_equal(old[k], want[k]))
        self.assertEqual(m1["weight_sha256"], m0["weight_sha256"])     # what the reader compares with OmniFold's product
        self.assertNotEqual(m2["weight_sha256"], m0["weight_sha256"])  # a unit with the old weights doesn't get past it
        self.assertEqual(m1["universe_info"], m0["universe_info"])
        self.assertEqual(m1.pop("missed_weights"), {"map_sha256": o.pins["map_sha256"], "wt_sha256_before": SUMS["saved"], "code_sha256": {"p": "c" * 64}})
        self.assertEqual({k for k in m1 if m1[k] != m0[k]}, set())
        self.assertEqual(G.sha256(FOLDER / "saved" / f"{TAG}_wt.npy"), SUMS["saved"])  # the file itself stays

    def test_the_map_is_read_once_and_a_second_unit_is_right_too(self):
        o = self.own()
        f = o.wrap(G.Run.universe)
        a, _ = self.universe("saved", f)
        with mock.patch.object(fv_batch, "read_map", side_effect=AssertionError("read twice")):
            b, _ = self.universe("saved", f)
        np.testing.assert_array_equal(a["F_fold"], b["F_fold"])

    def test_another_sum_than_omnifolds_ends_it(self):
        o = self.own()
        o.columns[TAG] = SUMS["saved"]
        with self.assertRaisesRegex(G.GateFailure, "OmniFold's run lists"):
            self.universe("saved", o.wrap(G.Run.universe))

    def test_another_map_ends_it(self):
        shifted = self.tmp / "map.npz"
        np.savez(shifted, truth_row=np.roll(ROW, 1), missed=MISSED)
        with self.assertRaises(fv_batch.Bad):                          # not the pinned map
            self.universe("saved", self.own(map=str(shifted)).wrap(G.Run.universe))
        with self.assertRaisesRegex(G.GateFailure, "OmniFold's run lists"):  # pinned by mistake
            self.universe("saved", self.own(map=str(shifted), map_sha256=G.sha256(shifted)).wrap(G.Run.universe))

    def test_a_driver_that_reads_no_weights_or_others_is_refused(self):
        def none(run, band, idx):
            return {}, {"weight_sha256": {"wt": SUMS["right"]}}

        def other(run, band, idx):
            return run.lib.uni.weights(run.staged.root / "MaRES_1", "MaRES_1")
        for f, why in ((none, "wasn't made"), (other, "the driver reads")):
            with self.subTest(why=why), self.assertRaisesRegex(G.GateFailure, why):
                self.universe("saved", self.own().wrap(f))

    def test_the_other_universes_are_the_drivers_own(self):
        seen = []
        o = self.own(map="/none")
        f = o.wrap(lambda run, band, idx: seen.append((band, idx)) or ("arrays", {"m": 1}))
        for u in (("CV", "-"), ("GEANT_Pion", "0"), ("GEANT_Neutron", "1"), ("GEANT_Proton", "0"), ("MinosEfficiency", "1")):
            self.assertEqual(f(None, *u), ("arrays", {"m": 1}))
        self.assertEqual(len(seen), 5)


    def test_every_other_kind_of_unit_equals_the_unchanged_drivers(self):
        """The central value, a replica, the CV universe, a generator and a detector universe, bit for bit."""
        det = self.tmp / "det"
        det.mkdir()
        wt = INPUTS["w_truth"]
        for k, v in {"wt": wt, "wr": INPUTS["w_reco"] * 1.01, "denom_nd": INPUTS["denom_nd"], "bkgw": BKG["bkg_w"] * 1.05}.items():
            np.save(det / f"GEANT_Pion_0_{k}.npy", v)
        rng = np.random.default_rng(3)
        n = int(np.prod([len(LIB.pvl.FINE[a]) - 1 for a in LIB.pvl.AXES5]))
        ratio = T.unit_ratio(self.tmp, "nuwro", rng.uniform(0.8, 1.2, n))
        n_sent = int(np.any(np.asarray(INPUTS["MCgen"]) < -9000, axis=1).sum())

        def make(u):
            run = self.run_on("saved")
            run.cfg = copy.deepcopy(run.cfg)
            run.cfg["inputs"]["detector_dir"] = str(det)
            run.cfg["ratios"] = {"dir": str(self.tmp), "sha256": {"nuwro": ratio}}
            with mock.patch.object(LIB.uni, "SENTINEL_ROWS", n_sent):
                return getattr(run, u[0])(*u[1:])
        for u in (("central",), ("replica", 3), ("universe", "CV", "-"), ("vertex", "nuwro"), ("universe", "GEANT_Pion", "0")):
            a, ma = make(u)
            with mock.patch.object(G.Run, "universe", self.own(map="/none").wrap(G.Run.universe)):
                b, mb = make(u)
            with self.subTest(u=u):
                self.assertEqual(ma, mb)
                for k in ("F_fold", "F_sub"):
                    np.testing.assert_array_equal(a[k], b[k])


HEAD = ["run", "class", "own_wt_sha256", "product_sha256"]


class Pins(Case):
    """The checks before anything starts, on made-up lists for the real listing's 175 universes."""

    def setUp(self):
        super().setUp()
        products = {Path(f["path"]).name[:-len(".npz")]: f["pin"] for f in json.loads((G.REPO / T.V2["listing"]["path"]).read_text())["files"]["e_universes"]}
        self.rows = [[n, "detector" if n.split("_")[1] in ("GEANT", "MinosEfficiency") else "own-weights", hashlib.sha256(n.encode()).hexdigest(), s] for n, s in sorted(products.items())]
        (self.tmp / "amendment.md").write_text("x")

    def cfg(self, rows=None, **over):
        rows = self.rows if rows is None else rows
        columns = []
        for i, part in enumerate((rows[:9], rows[9:])):
            p = self.tmp / f"members-{i}.tsv"
            p.write_text("".join("\t".join(x) + "\n" for x in [HEAD, *part]))
            columns.append({"path": str(p), "sha256": G.sha256(p)})
        own = {"amendment": str(self.tmp / "amendment.md"), "amendment_sha256": G.sha256(self.tmp / "amendment.md"), "map": "/none", "map_sha256": "a" * 64, "columns": columns,
               "code_sha256": {str(Path(m.__file__).resolve().relative_to(G.REPO)): G.sha256(m.__file__) for m in (O, fv_batch)}}
        return T.cfg_with(inputs__missed_weights={**own, **over})

    def test_exactly_the_167(self):
        o = O.OwnWeights(self.cfg())
        self.assertEqual(len(o.columns), 167)
        self.assertEqual(o.columns["Flux_0"], hashlib.sha256(b"S1_Flux_0").hexdigest())

    def test_refusals(self):
        def changed(at, to):
            rows = copy.deepcopy(self.rows)
            i = next(n for n, r in enumerate(rows) if r[0] == "S1_Flux_7")
            rows[i][at] = to
            return rows
        flux7 = [r for r in self.rows if r[0] == "S1_Flux_7"]
        cases = {
            "the map's pin is open": {"map_sha256": None}, "the amendment's pin is open": {"amendment_sha256": None}, "another amendment": {"amendment_sha256": "0" * 64},
            "a program's pin is wrong": {"code_sha256": {k: "0" * 64 for k in self.cfg()["inputs"]["missed_weights"]["code_sha256"]}},
            "one program isn't pinned": {"code_sha256": dict([next(iter(self.cfg()["inputs"]["missed_weights"]["code_sha256"].items()))])},
            "a list's pin is open": {"columns": [{"path": "x", "sha256": None}]}, "another list": {"columns": [{**self.cfg()["inputs"]["missed_weights"]["columns"][0], "sha256": "0" * 64}]},
            "a universe is missing": {"rows": [r for r in self.rows if r[0] != "S1_Flux_7"]}, "one is there twice": {"rows": [*self.rows, *flux7]},
            "the control run with the old weights is listed as one of the 167": {"rows": [["S1_Flux_7", "old-weights", *r[2:]] if r[0] == "S1_Flux_7" else r for r in self.rows]},
            "one is unknown": {"rows": [*self.rows, ["S1_Flux_100", *flux7[0][1:]]]}, "a detector universe with changed weights": {"rows": [[r[0], "own-weights", *r[2:]] for r in self.rows]},
            "not the listing's product": {"rows": changed(3, "0" * 64)}, "no sum": {"rows": changed(2, "-")}, "another class": {"rows": changed(1, "old-weights")}}
        for name, over in cases.items():
            with self.subTest(name), self.assertRaises(G.GateFailure):
                O.OwnWeights(self.cfg(**over))

    def test_main_starts_the_driver_only_after_the_checks_and_only_for_version_2(self):
        calls = []
        plain = G.Run.universe

        def driver(argv):
            calls.append((argv, G.Run.universe is plain))
            return 0
        with mock.patch.object(G, "main", driver):
            with mock.patch.object(G, "load_config", lambda p: self.cfg(map_sha256=None)):
                self.assertEqual(O.main(["--unit", "central"]), G.RC_GATE)
            self.assertEqual(calls, [])
            with mock.patch.object(G, "load_config", lambda p: self.cfg() if p == G.CONFIG else self.fail("another configuration")):
                self.assertEqual(O.main(["--unit", "central", "--config", "replay135"]), 0)
        self.assertEqual(calls, [(["--unit", "central", "--config", "replay135", "--config", "v2"], False)])
        self.assertIs(G.Run.universe, plain)

    def test_the_pins_are_part_of_a_units_origin(self):
        a, b = (G.unit_origin(self.cfg(map_sha256=x * 64)) for x in "ab")
        self.assertNotEqual(a, b)



class WholePath(Case):
    """From the command line to the files on disk, with the committed config.json and only made-up inputs in it (fs4-readout's run of 26 December)."""

    def config(self, wt_sum, **pins):
        here = {}
        events = {k: v for k, v in INPUTS.items() if k != "edges"} | {f"edges_{i}": e for i, e in enumerate(INPUTS["edges"])}
        for name, arrays in (("in", events), ("bkg", BKG)):
            here[name] = self.tmp / f"{name}.npz"
            if name == "bkg":
                arrays = {**{k: v for k, v in arrays.items() if k != "meta"}, "meta": json.dumps({"npz_sha256": G.sha256(here["in"])})}
            np.savez(here[name], **arrays)
        c = json.loads(G.CONFIG.read_text())
        rows = []
        for f in json.loads((G.REPO / c["listing"]["path"]).read_text())["files"]["e_universes"]:
            n = Path(f["path"]).stem
            rows.append([n, "detector" if n.startswith(("S1_GEANT", "S1_Minos")) else "own-weights", wt_sum if n == f"S1_{TAG}" else hashlib.sha256(n.encode()).hexdigest(), f["pin"]])
        columns = []
        for i, part in enumerate((rows[:9], rows[9:])):
            (p := self.tmp / f"members-{i}.tsv").write_text("".join("\t".join(x) + "\n" for x in [HEAD, *part]))
            columns.append({"path": str(p), "sha256": G.sha256(p)})
        c["class_verdicts"] = {}
        c["unit_environment"] = {"interpreter": sys.executable, "python_version": sys.version}
        c["inputs"] |= {"of_inputs_5d": str(here["in"]), "of_inputs_5d_sha256": G.sha256(here["in"]), "bkg_dump": str(here["bkg"]), "bkg_dump_sha256": G.sha256(here["bkg"]),
                        "bank": str(FOLDER / "saved"), "bank_cv_sha256": G.sha256(FOLDER / "saved/cv.npz")}
        c["inputs"]["missed_weights"] |= {"map": str(FOLDER / "map.npz"), "map_sha256": G.sha256(FOLDER / "map.npz"), "columns": columns, **pins}
        (p := self.tmp / "config.json").write_text(json.dumps(c))
        return p

    def go(self, main, config, out, *units):
        n_sent = int(np.any(np.asarray(INPUTS["MCgen"]) < -9000, axis=1).sum())
        argv = [x for u in units for x in ("--unit", u)] + ["--out", str(self.tmp / out)] + (["--config", "v2"] if main is G.main else [])
        with mock.patch.dict(G.CONFIGS, {"v2": config}), mock.patch("s5p_universe.SENTINEL_ROWS", n_sent), mock.patch.object(G, "PROTECTED", (FOLDER, self.tmp)), \
                contextlib.redirect_stdout(io.StringIO()):
            return main(argv)

    def made(self, out):
        return sorted(p.name for p in (self.tmp / out).glob("*.npz")) if (self.tmp / out).exists() else []

    def test_from_the_command_line_to_the_files(self):
        c = self.config(SUMS["right"])
        self.assertEqual(self.go(O.main, c, "own", "central", f"universe:{':'.join(PLAIN)}", "universe:CV", "replica:3"), 0)
        self.assertEqual(self.made("own"), ["central.npz", "replica_b3.npz", "universe_CV.npz", f"universe_{TAG}.npz"])
        value, meta = R.load(self.tmp / f"own/universe_{TAG}.npz")
        R.check_origin(f"universe_{TAG}", meta, G.load_config(c))
        self.assertEqual(meta["weight_sha256"]["wt"], SUMS["right"])
        # the driver alone, with the same configuration, makes a unit of the same origin; the reader refuses it by its sum
        self.assertEqual(self.go(G.main, c, "plain", f"universe:{':'.join(PLAIN)}"), 0)
        other, plain = R.load(self.tmp / f"plain/universe_{TAG}.npz")
        self.assertEqual((plain["origin"] == meta["origin"], plain["weight_sha256"]["wt"]), (True, SUMS["saved"]))
        self.assertFalse(np.array_equal(value["F_fold"], other["F_fold"]))

    def test_nothing_is_written_with_another_sum_or_map(self):
        for name, c in (("sum", self.config(SUMS["saved"])), ("map", self.config(SUMS["right"], map_sha256="0" * 64))):
            with self.subTest(name), self.assertRaises(Exception):
                self.go(O.main, c, name, f"universe:{':'.join(PLAIN)}")
            self.assertEqual(self.made(name), [])


if __name__ == "__main__":
    unittest.main()
