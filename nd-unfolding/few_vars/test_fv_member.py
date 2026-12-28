#!/usr/bin/env python3
"""Tests of fv_member.py on made-up events, with the real unfolding programs (needs lightgbm; no real input, no NERSC).

    python3 -I -B test_fv_member.py

They need lightgbm, and are skipped without it. The login step asks for "OK" with nothing skipped."""
import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "one_program")]
import chosen_variables as CV  # noqa: E402
import fv_batch  # noqa: E402
import fv_member as FV  # noqa: E402
import pvl_lib  # noqa: E402

try:
    import s5c_unfold
    import s5n_pseudo
    import s5p_numerics
    import s5p_universe
    READY = True
except ImportError:
    READY = False
common = FV.common
N_MC, N_DATA, N_BKG = 6000, 3000, 400
EDGES = [np.asarray(common.OUR_PT), np.array([1.5, 3.0, 5.0, 60.0]), np.array([0.0, 0.4, 3.0]), np.array([0.0, 0.8, 5.0]), np.array([0.0, 1.8, 5.0])]
FIVE, TWO = "pt,pz,eavail,q3,W", "pt,pz"


def file_sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def events(rng, n):
    return np.column_stack([rng.gamma(2.0, 0.35, n), 1.5 + rng.gamma(2.0, 2.0, n), rng.exponential(0.8, n), rng.gamma(2.0, 0.6, n),
                            0.9 + rng.exponential(0.8, n)]).astype(np.float32)


@unittest.skipUnless(READY, "no lightgbm")
class Member(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        rng = np.random.default_rng(1)
        gen = events(rng, N_MC)
        gen[:500, 0] = rng.integers(20, 300, 500) * 5 / 1000        # on the steps of the fine histogram, where a replica's shift moves events
        reco = (gen * rng.normal(1.0, 0.1, gen.shape)).astype(np.float32)
        pt, pr = rng.random(N_MC) < 0.9, rng.random(N_MC) < 0.8
        gen[np.flatnonzero(pt)[600:680], 3:] = -9999.0              # events without a true q3 or W
        gen[~pt] = -9999.0
        reco[~pr] = -9999.0
        w = rng.uniform(0.2, 0.4, N_MC)
        cls.arrays = {"MCgen": gen, "MCreco": reco, "measured": events(rng, N_DATA), "pass_reco": pr, "pass_truth": pt, "w_truth": w,
                      "w_reco": w * rng.uniform(0.9, 1.1, N_MC), "measured_weights": np.ones(N_DATA), "flux": np.full(len(EDGES[0]) - 1, 6.0e-8),
                      "data_pot": 1.0e21, "n_nucleons": 3.0e30}
        cls.bkg = {"bkg_reco": events(rng, N_BKG), "bkg_w": rng.uniform(0.1, 0.3, N_BKG)}
        cls.five, cls.two = cls.inputs("five", range(5)), cls.inputs("two", range(2))
        # version 2's weight file: the writer as it is, with only the push weights caught
        pushes, loop = [], s5c_unfold.onc.omnifold_loop

        def catch(*a, **k):
            out = loop(*a, **k)
            pushes.append(np.asarray(out[1]))
            return out
        s5c_unfold.onc.omnifold_loop = catch
        try:
            cls.plain(cls.five, "v2")
        finally:
            s5c_unfold.onc.omnifold_loop = loop
        entry = np.flatnonzero(pt)
        meta = {"definition": "139", "table_sha256": "a" * 64, "n_rows": int(entry.size), "input_npz_sha256": cls.five[2],
                "entry_sha256": hashlib.sha256(entry.astype("<u4").tobytes()).hexdigest()}
        cls.released = cls.base / "released.w.npz"
        np.savez(cls.released, w=(pushes[0] * w[pt]).astype(np.float32), meta=np.array(json.dumps(meta)))

    @classmethod
    def inputs(cls, name, cols, spoil=1.0, moved=0.0):
        """An input file and its background file with the given columns, as if it had never had others. ``spoil`` is a factor on its truth
        denominator; ``moved`` of the second fullest cell's content lies in the fullest one instead."""
        cols = list(cols)
        a, edges = dict(cls.arrays), [EDGES[c] for c in cols]
        for k in ("MCgen", "MCreco", "measured"):
            a[k] = a[k][:, cols]
        m = a["pass_truth"]
        a["denom_nd"] = spoil * np.histogramdd(np.column_stack([a["MCgen"][m, i] for i in range(len(cols))]), bins=edges, weights=a["w_truth"][m])[0]
        first, second = np.argsort(-a["denom_nd"], axis=None)[:2]
        a["denom_nd"].flat[[first, second]] += moved * a["denom_nd"].flat[second] * np.array([1, -1])
        f, b = cls.base / f"{name}.npz", cls.base / f"{name}-bkg.npz"
        np.savez(f, **a, nedges=len(cols), axes=np.array(["eavail", "q3", "W"][:len(cols) - 2]), **{f"edges_{i}": e for i, e in enumerate(edges)})
        reco = cls.bkg["bkg_reco"][:, cols]
        np.savez(b, bkg_reco=reco, bkg_w=cls.bkg["bkg_w"], bkg_nd=np.histogramdd(reco, bins=edges, weights=cls.bkg["bkg_w"])[0],
                 meta=np.array(json.dumps({"npz_sha256": file_sha(f)})))
        return f, b, file_sha(f), file_sha(b)

    @classmethod
    def argv(cls, files, out, pairs="-:-", seed=42):
        f, b, fs, bs = files
        return ["--npz", str(f), "--bkg", str(b), "--expect-npz-sha256", fs, "--expect-bkg-sha256", bs, "--config", "R", "--iters", "2", "--construction",
                "data", f"--pairs={pairs}", "--estimator-seed", str(seed), "--threads", "1", "--tag", "data", "--out", str(out)]

    @classmethod
    def plain(cls, files, name, **k):
        """The product of the unchanged writer, without fv_member."""
        out = cls.base / f"plain-{name}"
        with contextlib.redirect_stdout(io.StringIO()), s5c_unfold.completeness_forwarding():
            assert s5p_numerics.main(cls.argv(files, out, **k)) == 0
        return np.load(next(out.iterdir()))["xsec_flat"]

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.store = self.d / "store"
        self.store.mkdir()

    def released_for(self, files):
        """The released weight file as if it belonged to this event file, which has the same simulated events."""
        with np.load(self.released) as z:
            w, meta = z["w"], json.loads(str(z["meta"]))
        path = files[0].with_suffix(".w.npz")
        np.savez(path, w=w, meta=np.array(json.dumps({**meta, "input_npz_sha256": files[2]})))
        return path

    def member(self, name, variables, *extra, files=None, writer="s5p_numerics", argv=None, store=True, sha=None, rows=None, released=None, **k):
        """(exit code or the reason for a stop, the record or None)"""
        rec, released = self.d / f"{name}.json", released or self.released
        args = ["run", "--variables", variables, "--writer", writer, "--record", str(rec), "--released", str(released), "--expect-released-sha256",
                sha or file_sha(released)] if rows is None else [
                "run", "--variables", variables, "--writer", writer, "--record", str(rec), "--rows", str(rows)]
        args += [*(["--weights-dir", str(self.store)] if store else []), *extra,
                "--", *(argv or self.argv(files or self.five, self.d / name, **k))]
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                rc = FV.main(args)
            except (FV.Stop, common.Refused, RuntimeError, ValueError) as exc:
                rc = str(exc)
        return rc, json.loads(rec.read_text()) if rec.exists() else None

    def batch_end(self, own_wt):
        """What fv_batch.py writes into its table for the run u-five, with the program's own record."""
        out = Path(tempfile.mkdtemp(dir=self.d))
        work = out / "work"
        work.mkdir()
        shutil.copy(self.d / "u-five.json", work / "record.json")
        with contextlib.redirect_stdout(io.StringIO()):
            fv_batch.finish(argparse.Namespace(out=out), {"run": "u-five", "class": "weight"}, 0, work, "PASS", 1.0, own_wt)
        return (out / "part-0.tsv").read_text().split("\t")[2]

    def test_five_variables_give_the_released_weights(self):
        rc, r = self.member("five", FIVE, "--must-equal-released", store=False)
        self.assertEqual((rc, r["verdict"], r["controls"]["released"]), (0, "PASS", {"different": 0, "pass": True}))
        self.assertIsNone(r["weights"])
        self.assertEqual(list(self.store.iterdir()), [])
        self.assertEqual(r["xsec_sha256"], FV.sha(np.load(self.base / "plain-v2/data_b-_j-.npz")["xsec_flat"]))

    def test_two_variables_equal_a_file_that_never_had_more(self):
        """The same bits as the unchanged program on a file with pT and p-parallel only, for the central and for a replica. The replica's data and
        background all lie inside the five-variable range: with others, the two draw different numbers, and that is what paired_replica.py is for."""
        rc, r = self.member("central", TWO)
        self.assertEqual((rc, r["verdict"]), (0, "PASS"))
        self.assertEqual(r["xsec_sha256"], FV.sha(self.plain(self.two, "central")))
        keep, keep_bkg, cls = self.arrays, self.bkg, type(self)
        inside = lambda x: np.column_stack([x[:, :2], *(np.clip(x[:, k], EDGES[k][0], EDGES[k][-1] - 0.01) for k in (2, 3, 4))]).astype(x.dtype)  # noqa: E731
        cls.arrays, cls.bkg = {**keep, "measured": inside(keep["measured"])}, {**keep_bkg, "bkg_reco": inside(keep_bkg["bkg_reco"])}
        try:
            five, two = self.inputs("inside", range(5)), self.inputs("inside-two", range(2))
        finally:
            cls.arrays, cls.bkg = keep, keep_bkg
        rc, r = self.member("replica", TWO, files=five, pairs="3:-", released=self.released_for(five))
        self.assertEqual((rc, r["verdict"], r["replica"]["rows"]["data"]["only_fewer_variables"]), (0, "PASS", 0))
        self.assertEqual(r["xsec_sha256"], FV.sha(self.plain(two, "replica", pairs="3:-")))
        a, b = (np.load(self.store / f)["w"] for f in ("data_b-_j-.w.npz", "data_b3_j-.w.npz"))
        self.assertFalse(np.array_equal(a, b))

    def test_a_replica_is_paired_with_the_five_variable_one(self):
        """With data and background that only two variables use: what the unfolding gets, by the events' own names, in both results."""
        keep, keep_bkg, cls = self.arrays, self.bkg, type(self)
        measured, reco = keep["measured"].copy(), keep_bkg["bkg_reco"].copy()
        measured[::50, 4] = reco[::40, 2] = -9999.0
        cls.arrays, cls.bkg = {**keep, "measured": measured}, {**keep_bkg, "bkg_reco": reco}
        try:
            five, two = self.inputs("gaps", range(5)), self.inputs("gaps-two", range(2))
        finally:
            cls.arrays, cls.bkg = keep, keep_bkg
        paired, plain, got = FV.importlib.import_module("paired_replica"), s5n_pseudo.bootstrap_replica, {}
        draw = paired.replica
        released = self.released_for(five)
        try:
            paired.replica = lambda *a: got.setdefault("two", draw(*a))
            s5n_pseudo.bootstrap_replica = lambda *a: got.setdefault("five", plain(*a))
            rc2, r2 = self.member("two", TWO, files=five, pairs="3:103", released=released)
            rc5, r5 = self.member("five", FIVE, files=five, pairs="3:103", store=False, released=released)
        finally:
            paired.replica, s5n_pseudo.bootstrap_replica = draw, plain
        self.assertEqual((rc2, r2["verdict"], rc5, r5["verdict"]), (0, "PASS", 0, "PASS"))
        (small, record), big = got["two"], got["five"]
        for x, n in (("obs", "obs_counts"), ("tmpl", "tmpl_w")):
            of = {tuple(e): v for e, v in zip(small[x], small[n])}
            self.assertEqual([of[tuple(e)] for e in big[x][:, :2]], big[n].tolist())
            self.assertGreater(len(small[x]), len(big[x]))
        self.assertEqual(small["w_truth"].tobytes(), big["w_truth"].tobytes())
        self.assertEqual(r2["replica"], {"paired_with_five_variables": True, **json.loads(json.dumps(record))})
        self.assertEqual(r2["replica"]["rows"]["data"]["only_fewer_variables"], len(small["obs"]) - len(big["obs"]))
        self.assertEqual(r5["replica"], {"paired_with_five_variables": True, "replica": 3})
        self.assertEqual(json.loads(str(np.load(r2["weights"]["path"])["meta"]))["replica"], r2["replica"])
        rc, r = self.member("made-again", TWO, files=two, rows=N_MC, pairs="3:-")
        self.assertEqual((rc, r["replica"]), (0, {"paired_with_five_variables": False, "replica": 3}))
        self.assertIs(s5n_pseudo.bootstrap_replica, plain)
        self.assertNotIn("replica", self.member("central", TWO)[1])

    def test_a_file_that_was_made_again_with_two_variables(self):
        """The same bits as from the five-variable file, side grid included. Another number of rows fails, and so does the option with more variables."""
        want, (rc, r) = self.member("five-file", TWO, store=False)[1], self.member("central", TWO, files=self.two, rows=N_MC)
        self.assertEqual((rc, r["verdict"], r["controls"]["rows"]), (0, "PASS", {"n": N_MC, "pass": True}))
        self.assertEqual([r[k] for k in ("w_sha256", "xsec_sha256", "fine_sha256")], [want[k] for k in ("w_sha256", "xsec_sha256", "fine_sha256")])
        a, b = (np.load(x["side"]["path"])["xsec"] for x in (r, want))
        self.assertTrue(np.array_equal(a, b))
        rc, r = self.member("other-rows", TWO, files=self.two, rows=N_MC - 1)
        self.assertEqual((rc, r["verdict"], r["weights"]), (1, "FAIL", None))
        self.assertIn("give --released", self.member("five-rows", FIVE, rows=N_MC)[0])

    def test_single_events_on_a_bin_edge_are_allowed(self):
        """As in version 2's event file: some cells of its truth denominator hold one event more or less than its rows. The 2D result doesn't use them."""
        want = self.member("exact", TWO, store=False)[1]
        r = self.member("edge", TWO, files=self.inputs("edge", range(5), moved=4e-4), store=False)[1]
        self.assertEqual((r["xsec_sha256"], r["w_sha256"]), (want["xsec_sha256"], want["w_sha256"]))
        self.assertEqual([k for k, c in r["controls"].items() if not c["pass"]], ["rows"])                 # only because the released weights name the exact file
        self.assertIn("2 cells differ", self.member("large", TWO, files=self.inputs("large", range(5), moved=2e-3))[0])

    def test_the_stored_file_and_the_side_grid(self):
        rc, r = self.member("central", TWO)
        self.assertEqual(rc, 0)
        f = self.store / "data_b-_j-.w.npz"
        self.assertEqual(sorted(x.name for x in self.store.iterdir()), ["data_b-_j-.fine.npz", f.name])
        self.assertEqual(r["weights"], {"path": str(f), "bytes": f.stat().st_size, "sha256": file_sha(f)})
        with np.load(f, allow_pickle=False) as z:
            w, meta = z["w"], json.loads(str(z["meta"]))
        pt = self.arrays["pass_truth"]
        self.assertEqual((w.dtype, w.shape), (np.dtype("float32"), (int(pt.sum()),)))
        self.assertEqual((meta["variables"], meta["table_sha256"], meta["input_npz_sha256"]), (["pt", "pz"], "a" * 64, self.five[2]))
        # the cross section again from the stored weights: weights per fine bin, times that bin's own factor
        gen, side = self.arrays["MCgen"][pt][:, :2], np.load(r["side"]["path"])
        x = np.load(self.d / "central/data_b-_j-.npz")["xsec_flat"].reshape(14, 3)
        vol = np.outer(np.diff(EDGES[0]), np.diff(EDGES[1]))
        fine = np.histogramdd(gen, bins=EDGES[:2], weights=w.astype(float))[0]
        factor = np.divide(x * vol, fine, out=np.zeros_like(x), where=fine != 0)
        i, j = (np.clip(np.searchsorted(e, gen[:, k], side="right") - 1, 0, len(e) - 2) for k, e in enumerate(EDGES[:2]))
        ue = [side["edges_pt"], side["edges_pz"]]
        want = np.histogramdd(gen, bins=ue, weights=w.astype(float) * factor[i, j])[0]
        self.assertEqual(want.shape, (17, 3))
        self.assertGreater(want.sum(), 0)
        np.testing.assert_allclose(side["xsec"] * common.volume(ue), want, rtol=1e-10, atol=0)
        np.testing.assert_allclose(want.sum(), (x * vol).sum(), rtol=1e-10)

    def test_the_fine_histogram(self):
        """For a shifted replica: again from the stored weights and the input file's own coordinates, with whole-number bins."""
        for k, v in (("ours", common.OUR_PT), ("MINERvA's", common.PUB_PT), ("literals", [0.005, 0.015, 0.075, 0.325, 0.475, 4.495, 4.5])):
            self.assertTrue(np.all(np.isin(v, FV.FINE_PT)), k)
        rc, r = self.member("shifted", TWO, pairs="3:103")
        self.assertEqual((rc, r["verdict"]), (0, "PASS"))
        with np.load(self.store / "data_b3_j103.fine.npz") as z, np.load(self.store / "data_b3_j103.w.npz") as zw:
            fine, w = z["sum"], zw["w"].astype(float)
            self.assertEqual((fine.dtype, fine.shape, z["edges_pt"].tobytes()), (np.dtype("float64"), (900, 3), FV.FINE_PT.tobytes()))
        self.assertEqual((r["fine"]["sha256"], r["fine_sha256"]), (file_sha(r["fine"]["path"]), FV.sha(fine)))
        gen = self.arrays["MCgen"][self.arrays["pass_truth"]].astype(float)
        want = np.zeros((900, 3))
        for pt, pz, x in zip(gen[:, 0], gen[:, 1], w):
            if 0 <= pt < 4.5 and 1.5 <= pz < 60:
                i = int(pt / 0.005)
                i += int(pt >= (i + 1) * 5 / 1000) - int(pt < i * 5 / 1000)
                want[i, int(pz >= 3) + int(pz >= 5)] += x
        self.assertGreater(np.count_nonzero(want), 500)
        np.testing.assert_allclose(fine, want, rtol=1e-6, atol=0)

    def test_a_wrong_fine_histogram_is_noticed(self):
        steps = FV.FINE_PT
        FV.FINE_PT = np.where(np.isclose(steps, 0.4), 0.4001, steps)               # one of our edges is off its step
        try:
            self.assertIn("isn't on the fine steps", self.member("off", TWO)[0])
        finally:
            FV.FINE_PT = steps
        rng = np.random.default_rng(3)
        c, x = events(rng, 500)[:, :2], rng.random(500)
        own = np.histogramdd(c, bins=EDGES[:2], weights=x)[0]
        self.assertTrue(FV.fine_histogram(c, x, own, EDGES[:2])[1]["pass"])
        own[tuple(np.argwhere(own)[0])] *= 1 + 1e-11
        self.assertFalse(FV.fine_histogram(c, x, own, EDGES[:2])[1]["pass"])

    def test_a_shifted_replica_and_another_seed(self):
        rc, r = self.member("shifted", TWO, pairs="3:103")
        self.assertEqual((rc, r["verdict"]), (0, "PASS"))
        for name, seed, extra in (("a", 42, []), ("b", 45, ["--must-equal-released"])):
            self.member(name, FIVE, *extra, store=False, seed=seed)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(FV.main(["equal", str(self.d / "a.json"), str(self.d / "b.json")]), 0)
            self.assertEqual(FV.main(["equal", str(self.d / "a.json"), str(self.d / "shifted.json")]), 1)
        self.assertRegex(out.getvalue(), r"^EQUAL .*\nDIFFERENT .*shifted.json: w_sha256")

    def test_a_weight_variation(self):
        """Its weights are in place before the choice of the variables, so it equals the same variation on a file with two variables."""
        rng = np.random.default_rng(5)
        a = self.arrays
        m = a["pass_truth"]
        r, rb = rng.uniform(0.8, 1.2, N_MC), rng.uniform(0.8, 1.2, N_BKG)
        got = []
        s5p_universe.SENTINEL_ROWS, keep = 0, s5p_universe.SENTINEL_ROWS
        try:
            for name, files, cols, variables in (("five", self.five, range(5), TWO), ("two", self.two, range(2), None)):
                cols, bank = list(cols), self.d / f"bank-{name}"
                bank.mkdir()
                with np.load(files[0], allow_pickle=True) as z, np.load(files[1], allow_pickle=True) as zb:
                    np.savez(bank / "cv.npz", **{k: z[k] for k in ("MCgen", "MCreco", "measured", "pass_reco", "pass_truth")}, bkg_cols=zb["bkg_reco"])
                for k, v in (("wt", a["w_truth"] * r), ("wr", a["w_reco"] * r), ("bkgw", self.bkg["bkg_w"] * rb),
                             ("denom_nd", np.histogramdd(a["MCgen"][m][:, cols], bins=[EDGES[c] for c in cols], weights=(a["w_truth"] * r)[m])[0])):
                    np.save(bank / f"Band_0_{k}.npy", v)
                argv = self.argv(files, self.d / f"u-{name}")
                del argv[argv.index("--construction"):argv.index("--estimator-seed")]
                argv += ["--bank", str(bank), "--universes", "Band:0"]
                if variables:
                    rc, rec = self.member("u-five", variables, writer="s5p_universe", argv=argv)
                    self.assertEqual((rc, rec["verdict"]), (0, "PASS"))
                    got.append(rec["xsec_sha256"])
                    own = file_sha(bank / "Band_0_wt.npy")                    # the record as the batch program reads it at the end of such a run
                    self.assertEqual((self.batch_end(own), self.batch_end("0" * 64)), ("PASS", "the run read other truth weights than the ones made for it"))
                else:
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(s5p_universe.main(argv), 0)
                    got.append(FV.sha(np.load(next((self.d / "u-two").iterdir()))["xsec_flat"]))
        finally:
            s5p_universe.SENTINEL_ROWS = keep
        self.assertEqual(*got)

    def test_another_generator(self):
        """Its weights on the prior are in place before the choice of the variables. An event without a true q3 or W gets the average weight of the others in
        its bin of pT and p-parallel. Weight 1 gives the central value, and any other weights what
        s5p_numerics gives for an input file that has them already."""
        rng = np.random.default_rng(7)
        keep, pvl_lib.FINE = pvl_lib.FINE, dict(zip(("pt", "pz", "eavail", "q3", "W"), EDGES))
        cells = [len(e) - 1 for e in EDGES]
        try:
            central = self.member("central", TWO)[1]
            self.assertNotIn("ratio_rule", central)
            for name, r in (("one", np.ones(cells)), ("other", rng.uniform(0.5, 2.0, cells))):
                ratio, out = self.d / f"{name}-ratio.json", self.d / f"out-{name}"
                ratio.write_text(json.dumps({"schema": "pvl-ratio/1", "axes": ["pt", "pz", "eavail", "q3", "W"], "r": r.ravel().tolist()}))
                out.mkdir()
                f, b, fs, bs = self.five
                rc, rec = self.member(name, TWO, writer="pvl_unfold", argv=[
                    "--rung", "L-5D-PV", "--arm", "e", "--features", "all", "--ratio", str(ratio), "--expect-ratio-sha256", file_sha(ratio), "--npz", str(f), "--expect-npz-sha256", fs,
                    "--bkg", str(b), "--expect-bkg-sha256", bs, "--estimator-seed", "42", "--threads", "1", "--iters", "2", "--out", str(out / f"{name}.npz")])
                self.assertEqual((rc, rec["verdict"]), (0, "PASS"))
                self.assertEqual(sorted(p.name for p in self.store.glob(f"{name}.*")), [f"{name}.fine.npz", f"{name}.w.npz"])
                if name == "one":
                    self.assertEqual([rec[k] for k in ("w_sha256", "xsec_sha256", "fine_sha256")], [central[k] for k in ("w_sha256", "xsec_sha256", "fine_sha256")])
            a, weight = type(self).arrays, np.ones(N_MC)
            at = [np.searchsorted(e, a["MCgen"][:, k].astype(float), side="right") - 1 for k, e in enumerate(EDGES)]
            inside = a["pass_truth"] & np.logical_and.reduce([(i >= 0) & (i < n) for i, n in zip(at, cells)])
            weight[inside] = r[tuple(i[inside] for i in at)]
            self.assertGreater(np.count_nonzero(weight != 1), N_MC // 3)
            none = np.flatnonzero(a["pass_truth"] & (a["MCgen"][:, 3] < -9000))
            for i in none:
                same = inside & (at[0] == at[0][i]) & (at[1] == at[1][i])
                if same.any():
                    weight[i] = np.sum(weight[same] * a["w_truth"][same]) / np.sum(a["w_truth"][same])
            self.assertGreater(np.count_nonzero(weight[none] != 1), 60)
            self.assertEqual((rec["ratio_rule"]["events without a true value"], rec["ratio_rule"]["given the average"]), (np.count_nonzero(a["MCgen"][:, 3] < -9000), np.count_nonzero(weight[none] != 1)))
            type(self).arrays = a | {"w_truth": a["w_truth"] * weight, "w_reco": a["w_reco"] * weight}
            try:
                want = self.plain(self.inputs("other", range(2)), "other")
            finally:
                type(self).arrays = a
            got = np.load(self.d / "out-other/other.npz")["xsec_flat"]
            np.testing.assert_allclose(got, want, rtol=1e-12, atol=0)
        finally:
            pvl_lib.FINE = keep

    def test_refusals(self):
        """Each leaves no weight file, and an existing one untouched."""
        self.assertIn("released weights have sha256", self.member("sha", TWO, sha="0" * 64)[0])
        rc, r = self.member("differs", FIVE, "--must-equal-released", pairs="3:-")
        self.assertEqual((rc, r["verdict"], r["weights"]), (1, "FAIL", None))
        self.assertGreater(r["controls"]["released"]["different"], 0)
        self.assertIn("truth denominator", self.member("spoiled", TWO, files=self.inputs("spoiled", range(5), spoil=1.0001))[0])
        self.assertIn("not a selection", self.member("order", "pt,pz,W,q3")[0])
        self.assertEqual(list(self.store.iterdir()), [])
        (self.store / "data_b-_j-.w.npz").write_text("someone else's")
        self.assertIn("exists", self.member("again", TWO)[0])
        self.assertEqual([(f.name, f.read_text()) for f in self.store.iterdir()], [("data_b-_j-.w.npz", "someone else's")])

    def test_a_file_that_reads_back_differently_gets_no_final_name(self):
        real = os.posix_fadvise

        def spoil(fd, *a):
            part, = self.store.iterdir()
            raw = bytearray(part.read_bytes())
            raw[len(raw) // 2] ^= 1
            part.write_bytes(raw)
            return real(fd, *a)
        os.posix_fadvise = spoil
        try:
            rc, r = self.member("central", TWO)
        except Exception as exc:                                    # numpy's own checksum of the zip member may speak first
            rc, r = str(exc), None
        finally:
            os.posix_fadvise = real
        self.assertNotEqual(rc, 0)
        self.assertIsNone(r)
        self.assertEqual([".part-" in f.name for f in self.store.iterdir()], [True])



class Denominator(unittest.TestCase):
    """chosen_variables.check_denominator, and select_variables with an event that lies on a bin edge in the rows alone."""

    def inputs(self, n):
        """n events in each of two cells that share the p-parallel edge 3.5. One event's exact value lies just below it; in single precision it is 3.5."""
        exact = np.tile([0.2, 3.2, 0.5, 0.7, 1.5], (2 * n, 1))
        exact[n:, 1] = 3.7
        exact[0, 1] = np.nextafter(3.5, 0)
        w, edges = np.full(2 * n, 0.25), [np.array([0, 1, 4.5]), np.array([1.5, 3.5, 60]), *[np.array([0, 1, 100.])] * 3]
        rows = exact.astype(np.float32)
        self.assertEqual((rows[0, 1], exact[0, 1] < 3.5), (3.5, True))
        return {"MCgen": rows, "MCreco": rows, "measured": rows, "pass_truth": np.ones(2 * n, bool), "w_truth": w, "edges": edges,
                "denom_nd": np.histogramdd(exact, bins=edges, weights=w)[0]}

    def select(self, inputs):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            small = CV.select_variables(inputs, {"bkg_reco": inputs["measured"][:3], "bkg_w": np.ones(3)}, CV.MUON)[0]
        return small, [json.loads(x) for x in out.getvalue().splitlines()]

    def test_an_event_on_the_edge(self):
        small, lines = self.select(self.inputs(2000))
        self.assertEqual(small["denom_nd"].tolist(), [[0.25 * 1999, 0.25 * 2001], [0, 0]])                # the 2D denominator is the rows' own
        (n, cells), (near,) = [list(x.values()) for x in lines]
        self.assertEqual(near, {"pt": 0, "pz": 1, "eavail": 0, "q3": 0, "W": 0})
        self.assertEqual((n, [c for c, _ in cells]), (2, [[0, 0, 0, 0, 1], [0, 1, 0, 0, 1]]))
        np.testing.assert_allclose([d for _, d in cells], [-1 / 2000, 1 / 2000], rtol=1e-9)
        with self.assertRaisesRegex(RuntimeError, "2 cells differ by more than 1e-06 .100 may., the largest by 0.002 "):
            self.select(self.inputs(500))

    def test_events_near_an_inner_edge_are_counted(self):
        edges = [np.array([0, 0.4, 1, 3.])] * 2
        gen = np.array([[0.4, 0], [0.4 * (1 + 9e-7), 3], [0.4 * (1 - 9e-7), 1], [0.4 * (1 + 2e-6), 1 - 2e-6], [1, 0.7], [-9999, -9999]])
        self.assertEqual(CV.on_inner_edges(gen, edges), [4, 1])                                           # the outer edges 0 and 3 don't count

    def test_nothing_is_printed_without_one(self):
        inputs = self.inputs(2000)
        inputs["denom_nd"] = np.histogramdd(inputs["MCgen"], bins=inputs["edges"], weights=inputs["w_truth"])[0]
        self.assertEqual(self.select(inputs)[1], [])
        inputs["denom_nd"][1, 1, 1, 1, 1] = 1e-9                                                          # content where no event is
        with self.assertRaisesRegex(RuntimeError, "other cells are filled"):
            self.select(inputs)
        inputs["denom_nd"][1, 1, 1, 1, 1] = np.nan
        with self.assertRaisesRegex(RuntimeError, "other cells are filled"):
            self.select(inputs)

    def test_a_wrong_total_or_no_number_is_refused(self):
        """One event of 4,000 that only the denominator has: far below the limit of a cell, but not moved."""
        inputs = self.inputs(2000)
        inputs["denom_nd"][0, 0, 0, 0, 1] += 0.25
        with self.assertRaisesRegex(RuntimeError, "the sums over all cells differ by -0.00025 "):
            self.select(inputs)
        inputs["denom_nd"][0, 0, 0, 0, 1] = np.nan
        with self.assertRaisesRegex(RuntimeError, "the sums over all cells differ by nan"):
            self.select(inputs)

    def test_the_number_of_cells(self):
        """102 cells in pairs, each pair with 1e-4 of a cell moved, are too many; 100 are not."""
        rows = np.ones((2, 100))
        for pairs in (50, 51):
            denominator = rows.copy()
            denominator[:, :pairs] += np.array([[1e-4], [-1e-4]])
            with contextlib.redirect_stdout(io.StringIO()) as out:
                if pairs == 50:
                    self.assertEqual(len(CV.check_denominator(rows, denominator)), 100)
                else:
                    with self.assertRaisesRegex(RuntimeError, "102 cells differ"):
                        CV.check_denominator(rows, denominator)
            (n, cells), = [json.loads(x).values() for x in out.getvalue().splitlines()]
            self.assertEqual((n, len(cells)), (2 * pairs, 100))


if __name__ == "__main__":
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    unittest.main(warnings="ignore")
