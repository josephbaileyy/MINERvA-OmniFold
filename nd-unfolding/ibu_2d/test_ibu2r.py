#!/usr/bin/env python3
"""Tests of ibu2r.py and moved_rows.py on made-up events: rule R against test_ibu2.py's textbook unfolding, which gets the moved events as ordinary simulated ones.
Needs lightgbm; no ROOT (moved_dump's trees are given as arrays), no real input, no NERSC.

    python3 -I -B test_ibu2r.py"""
import contextlib
import importlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu2  # noqa: E402
import ibu2r  # noqa: E402
import moved_rows  # noqa: E402
import test_ibu2 as T  # noqa: E402

cm, common, DATA, EDGES, PZ = moved_rows.cm, ibu2.common, T.DATA, T.EDGES, T.PZ
MOVED = np.arange(T.N_BKG) % 3 == 1


class Base(T.Base):
    """test_ibu2.py's events; every third background event is a signal event outside the phase space."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rng = np.random.default_rng(11)
        cls.true = np.column_stack([rng.gamma(2.0, 0.4, T.N_BKG).clip(0, 4.4), (1.5 + rng.gamma(1.5, 6.0, T.N_BKG)).clip(1.5, 59)])
        cls.true[np.flatnonzero(MOVED)[:20], 0] = 0.325                          # on an edge
        cls.rows = np.flatnonzero(MOVED)
        cls.tables = cls.base / "moved-rows.npz"
        arrays, facts = {}, {}
        for f in (cls.five, cls.two):
            arrays |= {f"{f[3]}/rows": cls.rows, f"{f[3]}/true": cls.true[cls.rows]}
            facts[f[3]] = {"rows": T.N_BKG}
        np.savez(cls.tables, meta=np.array(json.dumps({"schema": "moved-rows/1", "targets": facts})), **arrays)

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(os.environ, {"IBU2R_ROWS": str(self.tables), "IBU2R_ROWS_SHA256": T.file_sha(self.tables)})
        p.start()
        self.addCleanup(p.stop)

    def plain(self, name, argv, **k):
        return super().variation(name, argv, **k)

    def variation(self, name, argv, **k):
        with mock.patch.object(ibu2, "main", self.through(ibu2.main)):
            return super().variation(name, argv, **k)

    @staticmethod
    def through(real):
        def main(argv):
            ibu2.main = real                                         # ibu2r calls the real one
            return ibu2r.main(argv)
        return main

    def rule_r(self, w=None, wr=None, bw=None, n_data=None, comp=None, ratio=1.0, counts=None):
        """The textbook with the moved events as reconstructed simulated events that have no truth weight."""
        a, b = self.a, self.b
        w, wr, bw = a["w_truth"] if w is None else w, a["w_reco"] if wr is None else wr, b["bkg_w"] if bw is None else bw
        k = int(MOVED.sum())
        gen, reco = (np.full((k, 5), 1.0, np.float32) for _ in range(2))
        gen[:, :2], reco[:, :2] = self.true[MOVED], b["bkg_reco"][MOVED][:, :2]
        with_moved = a | {"MCgen": np.concatenate([a["MCgen"], gen]), "MCreco": np.concatenate([a["MCreco"], reco])} \
            | {k_: np.concatenate([a[k_], np.ones(k, bool)]) for k_ in ("pass_truth", "pass_reco")} | ({} if counts is None else {"true_counts": counts})
        none = np.zeros(k)
        return T.textbook(with_moved, {"bkg_reco": b["bkg_reco"][~MOVED]}, np.concatenate([w, none]), np.concatenate([wr, bw[MOVED] * ratio]), np.ones(T.N_DATA) if n_data is None else n_data,
                          bw[~MOVED], comp=None if comp is None else np.concatenate([comp, none]))


class One(Base):
    def test_the_central_value_is_the_textbook_one(self):
        rc, rec, got = self.variation("central", DATA)
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"), rec)
        self.same(got, self.rule_r())
        self.assertTrue(np.array_equal(np.load(self.d / "central/record.side.npz")["xsec"], got["xsec"][0, 1]))
        old = self.want["subtracted", 10]
        self.assertGreater(np.abs(got["xsec"][0, 1][old > 0] / old[old > 0] - 1).max(), 0.01)          # the rule makes a difference here
        reco = self.b["bkg_reco"].astype(float)
        inside = (reco[:, 0] < 4.5) & (reco[:, 1] < 60) & (reco[:, 0] >= 0) & (reco[:, 1] >= 1.5)
        facts, w = rec["facts"], self.b["bkg_w"]
        self.assertEqual((facts["moved events"]["number"], facts["events"]["background"]), (int((MOVED & inside).sum()), int((~MOVED & inside).sum())))
        self.assertAlmostEqual(facts["moved events"]["weight"], w[MOVED & inside].sum())
        self.assertAlmostEqual(facts["moved events"]["background that stays"], w[~MOVED & inside].sum())
        self.assertEqual(facts["background events without a positive weight"], {"number": 0, "weight": 0.0})
        self.assertEqual((rec["counting"], rec["moved_rows_sha256"]), (ibu2r.COUNTING, T.file_sha(self.tables)))
        self.assertNotIn("xsec_ratio_1", got)

    def test_ibu2_itself_stays_as_it_is(self):
        before = self.plain("before", DATA)[2]
        self.variation("r", DATA)
        after = self.plain("after", DATA)[2]
        self.assertTrue(np.array_equal(before["xsec"], after["xsec"]))
        self.same(after, self.want)

    def test_a_file_with_two_variables(self):
        five, (rc, rec, two) = self.variation("five", DATA)[2], self.variation("two", DATA, rows=T.N_MC, files=self.two)
        self.assertEqual(rc, 0, rec)
        self.assertTrue(np.array_equal(five["xsec"], two["xsec"]))

    def test_a_weight_variation_moves_events_with_its_own_weights(self):
        rng = np.random.default_rng(5)
        rb = rng.uniform(0.8, 1.2, T.N_BKG)
        rb[MOVED] *= 1.5
        rb[:6] = 0.0
        w, bank, argv = T.One.universe(self, "u", rng.uniform(0.8, 1.2, T.N_MC), rb)
        rc, rec, got = self.variation("S1_Band_0", argv, writer="s5p_universe")
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"), rec)
        dn = np.histogramdd(self.a["MCgen"][:, :2].astype(float), bins=EDGES[:2], weights=w["wt"])[0]
        self.same(got, self.rule_r(w["wt"], w["wr"], w["bkgw"], counts=dn))
        self.assertEqual(rec["facts"]["background events without a positive weight"]["number"], 6)

    def test_another_generator(self):
        cells = [len(e) - 1 for e in EDGES]
        central, one = self.variation("central", DATA)[2], T.One.generator(self, "one", np.ones(cells))
        self.assertEqual(one[0], 0, one[1])
        self.assertTrue(np.array_equal(one[2]["xsec"], central["xsec"]))         # Tune v1 must be the central value, bit for bit
        r = np.random.default_rng(7).uniform(0.5, 2.0, cells)
        rc, rec, got = T.One.generator(self, "other", r)
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"), rec)
        a, at = self.a, [T.place(self.a["MCgen"][:, k], e, True) for k, e in enumerate(EDGES)]
        inside = np.logical_and.reduce([i >= 0 for i in at])
        f = np.ones(T.N_MC)
        f[inside] = r[tuple(i[inside] for i in at)]

        def average(i, j):
            same = inside & (at[0] == i) & (at[1] == j)
            return np.sum(f[same] * a["w_truth"][same]) / np.sum(a["w_truth"][same]) if same.any() else None
        full = f.copy()
        for i in range(1000, 1000 + T.NONE):
            if at[0][i] >= 0 and at[1][i] >= 0:
                full[i] = average(at[0][i], at[1][i]) or 1.0
        x = self.true[MOVED].astype(np.float32)
        mine = [average(i, j) for i, j in zip(T.place(x[:, 0], EDGES[0], True), T.place(x[:, 1], PZ, True))]
        ratio = np.array([1.0 if m is None else m for m in mine])
        self.assertGreater(np.ptp(ratio), 0.2)
        wt, wr = a["w_truth"] * full, a["w_reco"] * full
        dn = np.histogramdd(a["MCgen"][:, :2].astype(float), bins=EDGES[:2], weights=wt)[0]
        self.same(got, self.rule_r(wt, wr, ratio=ratio, counts=dn))
        self.same({"xsec": got["xsec_ratio_1"]}, self.rule_r(wt, wr, counts=dn))
        self.assertEqual(rec["ratio_rule"]["events without a true value"], T.NONE)      # the moved ones aren't counted among them
        self.assertEqual(rec["ratio_rule"]["moved events without another event in their bin, ratio 1"], sum(m is None for m in mine))
        used = np.flatnonzero((self.b["bkg_reco"][MOVED][:, 0] < 4.5) & (self.b["bkg_reco"][MOVED][:, 1] < 60))
        self.assertAlmostEqual(rec["facts"]["moved events"]["mean ratio"], np.average(ratio[used], weights=self.b["bkg_w"][MOVED][used]))
        plain = {"the simulation gives itself back", "shared events add up", "finite"}
        self.assertLessEqual(plain | {f"ratio 1 for the moved events: {x}" for x in plain}, set(rec["controls"]))

    def test_a_bin_without_another_event(self):
        rule = importlib.import_module("generator_ratio")
        inputs = {"MCgen": np.array([[0.1, 2.2, 0.1, 0.1, 1.0], [0.1, 2.2, 1.0, 1.0, 2.0], [0.1, 2.2, -9999, -9999, -9999]], np.float32), "pass_truth": np.ones(3, bool), "w_truth": np.array([1.0, 3.0, 1.0]), "edges": EDGES}
        found, muon = [], np.array([[1.0, 5.5], [0.1, 2.3], [2.0, 30.0]])
        with ibu2r.generator_ratios(muon, found):
            r, facts = rule.fill(inputs, np.array([2.0, 1.2, 1.0]))
        np.testing.assert_allclose(r, [2.0, 1.2, 1.4])
        np.testing.assert_allclose(found[0], [1.0, 1.4, 1.0])
        self.assertEqual((found[1], facts["no other event in the bin, ratio 1"], facts["events without a true value"]), (2, 0, 1))

    def refused(self, argv=("run",), **env):
        with mock.patch.dict(os.environ, env), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(ibu2r.main(list(argv)), 1)
        return err.getvalue()

    def test_refusals(self):
        self.assertIn("isn't the table", self.refused(IBU2R_ROWS_SHA256="0" * 64))
        self.assertIn("must name the table", self.refused(IBU2R_ROWS=""))
        self.assertIn("for the replicas", self.refused(["run", "--vary", "data"]))
        self.assertIn("not one or more", self.refused(["replicas", "--vary", "measured"]))
        other = self.inputs("other", 2, 1.1)
        self.assertIn("no table for the background file", self.variation("none", DATA, rows=T.N_MC, files=other[:3] + (T.file_sha(other[1]),))[1])
        meta = {"schema": "moved-rows/1", "targets": {self.five[3]: {"rows": T.N_BKG - 1}}}
        np.savez(self.d / "short.npz", meta=np.array(json.dumps(meta)))
        with mock.patch.dict(os.environ, {"IBU2R_ROWS": str(self.d / "short.npz"), "IBU2R_ROWS_SHA256": T.file_sha(self.d / "short.npz")}):
            self.assertIn("its table is for", self.variation("short", DATA)[1])
        np.savez(self.d / "old.npz", meta=np.array(json.dumps({"schema": "moved-rows/0", "targets": {}})))
        self.assertIn("moved-rows/0", self.refused(IBU2R_ROWS=str(self.d / "old.npz"), IBU2R_ROWS_SHA256=T.file_sha(self.d / "old.npz")))


class Replicas(Base):
    runs, read = T.Replicas.runs, T.Replicas.read

    def go(self, *more):
        out = Path(tempfile.mkdtemp(dir=self.d))
        with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()) as err:
            rc = ibu2r.main(["replicas", *more, "--runs", str(self.runs()), "--numbers", "1-2", "--workers", "2", "--out", str(out), "--memory", str(self.d)])
        self.assertEqual(rc, 0, said.getvalue() + err.getvalue())
        return out / "part-replicas-1-2.tar"

    def draws(self, b):
        paired = importlib.import_module("paired_replica")
        used = paired.used_rows({"edges": EDGES, "measured": self.a["measured"]}, self.b, [0, 1])
        return {k: np.maximum(v, 0).astype(float) for k, v in paired.numbers(b, used, T.N_MC).items()}

    def test_a_moved_event_keeps_its_own_number(self):
        tar, a = self.go(), self.a
        self.same(self.read(tar, "central")[2], self.rule_r())
        for b in (1, 2):
            rec, _, got = self.read(tar, f"data_b{b}_j{100 + b}")
            n = self.draws(b)
            self.same(got, self.rule_r(a["w_truth"] * n["simulation"], a["w_reco"] * n["simulation"], self.b["bkg_w"] * n["background"], n["data"], comp=a["w_truth"]))
            self.assertNotIn("varied", rec["replica"])
            self.assertEqual(rec["counting"], ibu2r.COUNTING)

    def test_only_the_measured_or_only_the_simulated_events(self):
        a, w = self.a, self.b["bkg_w"]
        data, simulated = self.go("--vary", "data"), self.go("--vary", "simulation,background")
        for b in (1, 2):
            n, name = self.draws(b), f"data_b{b}_j{100 + b}"
            rec, _, got = self.read(data, name)
            self.same(got, self.rule_r(n_data=n["data"]))
            self.assertEqual(rec["replica"]["varied"], ["data"])
            rec, _, got = self.read(simulated, name)
            self.same(got, self.rule_r(a["w_truth"] * n["simulation"], a["w_reco"] * n["simulation"], w * n["background"], comp=a["w_truth"]))
            self.assertEqual(rec["replica"]["varied"], ["simulation", "background"])

    def test_one_variation_through_the_batch_program(self):
        """As the job starts it: fv_batch.py copies the files into memory, and the table comes through the environment."""
        out, store, runs = self.d / "batch", self.d / "store", self.runs()
        out.mkdir()
        store.mkdir()
        runs.write_text("".join(runs.read_text().splitlines(True)[:2]))        # the replicas have their own way
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = ibu2.fv_batch.main(["--runs", str(runs), "--select", "first", "--part", "0/1", "--out", str(out), "--store", str(store), "--lanes", "1", "--last-start", "100", "--memory", str(self.d),
                                     "--member", str(HERE / "ibu2r.py"), "--launcher-json", "[]", "--poll", "0.1"])
        self.assertEqual(rc, 0, said.getvalue())
        with np.load(store / "shifted" / "lat_Shift_0_b-_j-.w.npz") as z:
            self.same(z, self.rule_r())


def tree(rng, n):
    """moved_dump's rows of one run period: some outside the measured range, some without a measured E_avail, true muons on every edge of rule R."""
    t = {"reco_pt": rng.uniform(0, 4.5, n), "reco_pz": rng.uniform(1.5, 60, n), **{f"reco_{x}": rng.uniform(0, 3, n) for x in ("eavail", "q3", "W")}, "w_reco": rng.uniform(0.2, 1.5, n),
         "true_pt": rng.uniform(0, 4.4, n), "true_pz": rng.uniform(1.5, 59, n), "nu_pdg": np.full(n, 14), "current": np.ones(n, int)}
    for i, (k, v) in enumerate((("reco_pz", 61.0), ("reco_eavail", np.nan), ("nu_pdg", -14), ("current", 2), ("true_pt", 4.5), ("true_pt", 0.0), ("true_pz", 60.0), ("true_pz", 1.5), ("true_pt", 4.6),
                                ("true_pz", 1.4), ("w_reco", 0.0), ("w_reco", -0.5), ("nu_pdg", 12), ("reco_pt", 4.5), ("w_reco", 2e6))):
        t[k][i::20] = v
    return t


class Rows(unittest.TestCase):
    """moved_rows.py: the trees are arrays here, the saved files are real ones."""
    PERIODS, FACTOR = ("1A", "1B", "1L"), 0.2131

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(2)
        self.bkg = {p: tree(rng, 200 + 20 * i) for i, p in enumerate(self.PERIODS)}
        self.lat = {}
        for p in self.PERIODS:
            two = [tree(rng, 100), tree(rng, 120)]
            self.lat[p] = {k: np.concatenate([x[k] for x in two]) for k in two[0]} | {"u": np.repeat([0, 1], [100, 120])}
        self.files = {p: self.d / f"{p}.root" for p in self.PERIODS}
        for p, f in self.files.items():
            f.write_text(p)
        self.report = {"pass": True, "partial": False, "bkg": {"first_row": dict.fromkeys(self.PERIODS, 0)}, "sha256": {str(f): T.file_sha(f) for f in self.files.values()}}
        self.targets = []
        for q in (mock.patch.object(cm, "tree", lambda f, name, columns: {k: getattr(self, name)[Path(f).stem][k] for k in columns}),
                  mock.patch.object(cm, "values", lambda f, names: ["Beam_0,Beam_1"])):
            q.start()
            self.addCleanup(q.stop)

    def want(self, t, axes):
        """Row by row, in loops: is the row in the file, and does it move?"""
        out = []
        for i in range(len(t["reco_pt"])):
            x = [float(t[f"reco_{a}"][i]) for a in ("pt", "pz", "eavail", "q3", "W")[:axes]]
            w = float(t["w_reco"][i])
            if all(np.isfinite(x)) and 0 <= w < 1e6 and 0 <= x[0] <= 4.5 and 1.5 <= x[1] <= 60:
                pt, pz = float(t["true_pt"][i]), float(t["true_pz"][i])
                out.append((x, w, (pt, pz) if t["nu_pdg"][i] == 14 and t["current"][i] == 1 and 0 <= pt < 4.5 and 1.5 <= pz < 60 else None))
        return out

    def target(self, name, axes=5, order=("1L", "1A", "1B"), version="central", change=lambda x, w: None, factor=None, form=None):
        """``form``: version 2's programs save the central file's rows in 32 bits (s5c_dump_bkg.py) and those of the shifted versions in 64 (s5p_input_dumps.py)."""
        form = form or (np.float32 if version == "central" else np.float64)
        kept = []
        for p in order:
            t = self.bkg[p] if version == "central" else {k: v[self.lat[p]["u"] == int(version[-1])] for k, v in self.lat[p].items()}
            kept += self.want(t, axes)
        x, w = np.array([k[0] for k in kept], form), np.array([k[1] for k in kept]) * (factor or self.FACTOR)
        change(x, w)
        f = self.d / f"{name}.npz"
        np.savez(f, bkg_reco=x, bkg_w=w)
        self.targets.append([name, version, str(f), T.file_sha(f)])
        return kept, w

    def go(self, files=None, columns=None):
        (self.d / "targets.tsv").write_text("\n".join("\t".join(r) for r in [columns or moved_rows.COLUMNS, *self.targets]) + "\n")
        (self.d / "report.json").write_text(json.dumps(self.report))
        out = self.d / f"out-{len(list(self.d.glob('out-*')))}.npz"
        with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                rc = moved_rows.main(["--report", str(self.d / "report.json"), "--targets", str(self.d / "targets.tsv"), "--out", str(out), *(files or [f"{p}={f}" for p, f in self.files.items()])])
            except SystemExit as e:
                rc = e.code
        return rc, out, said.getvalue() + err.getvalue()

    def test_every_kind_of_file(self):
        want = {"central": self.target("central"), "two": self.target("two", axes=2), "period": self.target("period", axes=2, order=("1B",), factor=0.9), "Beam_1": self.target("Beam_1", version="Beam_1"),
                "Beam_0": self.target("Beam_0", axes=2, version="Beam_0")}
        rc, out, said = self.go()
        self.assertEqual(rc, 0, said)
        self.assertGreater(len(want["two"][0]), len(want["central"][0]))
        table = ibu2r.Table(out, T.file_sha(out))
        for name, _, _, digest in self.targets:
            kept, w = want[name]
            got = table.true(digest, len(kept))
            for row, (_, _, true) in zip(got, kept, strict=True):
                np.testing.assert_array_equal(row, (np.nan, np.nan) if true is None else true)
            facts = table.targets[digest]
            moves = np.array([k[2] is not None for k in kept])
            self.assertEqual((facts["name"], facts["signal"]), (name, int(moves.sum())))
            self.assertAlmostEqual(facts["signal_weight"], w[moves].sum())
            self.assertAlmostEqual(facts["exposure"], 0.9 if name == "period" else self.FACTOR)
            self.assertIn(f"{name}: {moves.sum()} of {len(kept)} rows are signal", said)
        self.assertEqual(table.targets[self.targets[0][3]]["periods"], ["1L", "1A", "1B"])

    def test_a_file_that_does_not_match_gets_no_table(self):
        def near(x, w):
            x[7, 0] = np.nextafter(x[7, 0], x.dtype.type(9))

        def heavier(x, w):
            w[5] *= 1 + 1e-9

        def none(x, w):
            w[5] = 0
        self.target("good")
        for name, change in (("one value", near), ("one weight", heavier), ("no weight", none)):
            self.target(name, change=change)
        self.target("one shifted value", version="Beam_0", change=near)
        self.target("rounded", version="Beam_0", change=lambda x, w: np.copyto(x, x.astype(np.float32)))
        self.target("mixed", version="Beam_0")
        self.targets[-1][1] = "Beam_1"
        self.target("short")
        with np.load(self.d / "short.npz") as z:
            x, w = z["bkg_reco"][:-1], z["bkg_w"][:-1]
        np.savez(self.d / "short.npz", bkg_reco=x, bkg_w=w)
        self.targets[-1][3] = T.file_sha(self.d / "short.npz")
        rc, out, said = self.go()
        self.assertEqual(rc, 1, said)
        for name, why in (("one value", "0 periods fit"), ("one weight", "the weights' ratio goes"), ("no weight", "other rows have no weight"), ("one shifted value", "0 periods fit"), ("rounded", "0 periods fit"), ("mixed", "0 periods fit"), ("short", "0 periods fit")):
            self.assertRegex(said, f"{name}: NO TABLE: {why}")
        table = ibu2r.Table(out, T.file_sha(out))
        self.assertEqual([t["name"] for t in table.targets.values()], ["good"])
        self.assertEqual(json.loads(str(np.load(out)["meta"]))["without_table"], ["one value", "one weight", "no weight", "one shifted value", "rounded", "mixed", "short"])

    def test_refusals(self):
        self.target("central")
        for key, value, why in (("pass", False, "hasn't passed"), ("partial", True, "hasn't passed")):
            with mock.patch.dict(self.report, {key: value}):
                rc, out, said = self.go()
                self.assertEqual((rc, out.exists()), (2, False))
                self.assertIn(why, said)
        self.assertIn("the report is about", self.go([f"1A={self.files['1A']}"])[2])
        self.assertIn("needs the columns", self.go(columns=["name", "path", "version", "sha256"])[2])
        self.targets.append(self.targets[0])
        self.assertIn("each file once", self.go()[2])
        self.targets.pop()
        self.targets[0][1] = "Beam_7"
        self.assertIn("no version Beam_7", self.go()[2])
        self.targets[0][1:] = ["central", self.targets[0][2], "0" * 64]
        self.assertIn("isn't the pinned file", self.go()[2])
        self.targets[0][3] = T.file_sha(self.targets[0][2])
        self.assertEqual(self.go()[0], 0)
        self.files["1A"].write_text("another")
        self.assertIn("isn't the pinned file", self.go()[2])


def load_tests(loader, tests, pattern):
    """Only this file's classes: test_ibu2.py has its own run."""
    suite = unittest.TestSuite()
    for c in (One, Replicas, Rows):
        suite.addTests(loader.loadTestsFromTestCase(c))
    return suite


if __name__ == "__main__":
    unittest.main()
