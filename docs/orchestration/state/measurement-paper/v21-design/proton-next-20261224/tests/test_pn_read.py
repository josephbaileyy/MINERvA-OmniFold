"""Tests of pn_read.py on small ROOT files written with uproot.   python3 -B tests/test_pn_read.py [-v]    (numpy, awkward, uproot)

The shapes of the made-up AnaTuples come from the committed survey, never from the program. uproot can't write a std::vector, so the two
particle lists are ordinary lists here, and Vectors gives them the type name that uproot reports for the real ones."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import awkward as ak
import numpy as np
import uproot

PKG = Path(__file__).resolve().parents[1]
G0 = PKG.parent / "proton-mult-g0-20261220"
sys.path[:0] = [str(PKG), str(G0)]
import pn_read as R  # noqa: E402

P = R.load_g0(str(G0))
import test_g0_produce as T  # noqa: E402  (the second run's made-up files)

for line in (PKG / "survey_shapes_new.tsv").read_text().splitlines():
    if not line.startswith("#"):
        s, b, *rest = line.split("\t")
        T.SHAPES[s][b] = tuple(rest)
ROWS, NAMES = T.ROWS, {"mc": "mc_run{:08d}_x.root", "data": "data_run{:08d}_x.root"}
MC_RUNS, DATA_RUNS = (111000, 111001), (10068, 10069)


class Vectors:
    """an open file whose two particle lists carry a std::vector's type name"""
    NAMES = {"part_gen_E": "std::vector<double>", "part_gen_pdg": "std::vector<int32_t>"}

    def __init__(self, obj, name=None):
        self.obj, self.name = obj, name

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.obj.close()

    HIDE = ()          # uproot always writes a list's length; a test that needs a file without it hides it here

    def __contains__(self, k):
        return k in self.obj and k not in self.HIDE

    def __getitem__(self, k):
        return Vectors(self.obj[k], k)

    def __getattr__(self, k):
        return self.NAMES[self.name] if k == "typename" and self.name in self.NAMES else getattr(self.obj, k)


def particles(rng, n):
    """lists of 1 to 16 true particles"""
    size = rng.integers(1, 17, n)
    return (ak.unflatten(rng.uniform(100, 5000, size.sum()), size),
            ak.unflatten(rng.choice([2212, 2112, 211, 22], size.sum()).astype(np.int32), size))


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.sig = [(r, 1, i) for r in MC_RUNS for i in range(0, 30)]
        self.fail = [(r, 1, i) for r in MC_RUNS for i in range(30, 38)]
        self.bkg = [(r, 1, i) for r in MC_RUNS for i in range(38, 40)]
        self.dat = [(r, 1, i) for r in DATA_RUNS for i in range(0, 40, 2)]
        self.paths = {"mc": [], "data": []}
        for s, runs in (("mc", MC_RUNS), ("data", DATA_RUNS)):
            for r in runs:
                self.ana(s, r)
        self.selset()

    def ana(self, sample, run, **kw):
        p = self.d / NAMES[sample].format(run)
        T.write_anatuple(p, sample, run, **kw)
        if str(p) not in self.paths[sample]:
            self.paths[sample].append(str(p))

    def empty(self, run, **branches):
        p = self.d / NAMES["data"].format(run)
        with uproot.recreate(p) as f:
            f.mktree(P.TREE, branches or {"something": "int32"})
        self.paths["data"].append(str(p))

    def selset(self, change=None, drop=()):
        """mc_signal_reco in the order of the merged file: another playlist, 1B passed and missed, another playlist"""
        rng = np.random.default_rng(3)
        ids = np.array([(99, 1, i) for i in range(5)] + self.sig + self.fail + [(200000, 1, i) for i in range(7)], np.int32)
        n = len(ids)
        e, pdg = particles(rng, n)
        c = {k: ids[:, i] for i, k in enumerate(P.IDENTITY["mc"])}
        c.update({b: rng.uniform(0.1, 3, n) for b in ("w_truth", "w_reco") + R.SIM5 + R.TRUE5})
        c["sim_pass"] = np.array([(i[0], 1, i[2]) not in set(self.fail) for i in ids.tolist()], np.uint8)
        c["MC_nproton"] = rng.integers(0, 4, n).astype(np.int32)
        c.update(part_gen_E=e, part_gen_pdg=pdg)
        c.update(change(c) if change else {})
        for b in drop:
            c.pop(b)
        self.cols, self.path = c, self.d / "selset.root"
        dv = [T.vertex(r[0])[r[2], :3] for r in self.dat]
        with uproot.recreate(self.path) as f:
            f.mktree("mc_signal_reco", {k: (v.dtype, v.shape[1:]) if isinstance(v, np.ndarray) else str(ak.type(v)).split(" * ", 1)[1]
                                        for k, v in c.items()}, counter_name=lambda b: "n_" + b)
            f["mc_signal_reco"].extend(c)
            f["mc_background"] = T_ids(self.bkg, P.IDENTITY["mc"])
            f["data"] = dict(T_ids(self.dat, P.IDENTITY["data"]), **{k: np.array(dv)[:, i] for i, k in enumerate(P.SEL_VERTEX)})

    def go(self, n_expected=None, sha=None):
        m = self.d / "man"
        m.mkdir(exist_ok=True)
        for s in ("mc", "data"):
            (m / P.MANIFEST[s].format("1B")).write_text("".join(p + "\n" for p in self.paths[s]))
        for f in ("out.txt", "ev.npz"):
            (self.d / f).unlink(missing_ok=True)
        self.log = []
        rc = R.run(str(self.d / "out.txt"), str(self.d / "ev.npz"), str(m), str(self.path), P, lambda p: Vectors(uproot.open(p)),
                   n_expected=n_expected or len(self.sig + self.bkg), selset_sha=sha or P.sha256_file(str(self.path)), log=self.log.append)
        self.text = (self.d / "out.txt").read_text()
        self.assertTrue(self.text.endswith("== PN-READ-END rc=%d\n" % rc))
        return rc

    def stops(self, words, rc=1):
        self.assertEqual(self.go(), rc, self.text)
        self.assertIn(words, self.text)
        self.assertEqual((self.d / "ev.npz").exists(), rc != 1)


def T_ids(ids, names):
    a = np.asarray(ids, np.int32).reshape(-1, 3)
    return {n: a[:, i] for i, n in enumerate(names)}


class Good(Base):
    def test_every_event_keeps_its_own_candidates_and_particles(self):
        self.paths["mc"].reverse()                           # the AnaTuples' order isn't the selected events' order
        self.assertEqual(self.go(), 0, self.text)
        ev = np.load(self.d / "ev.npz")
        self.assertEqual((ev["mc_run"].size, int(ev["sim_pass"].sum())), (76, 60))
        self.assertFalse(set(ev["mc_run"].tolist()) - set(MC_RUNS))
        raw = {r: T.branch_values("mc", ROWS, r) for r in MC_RUNS}
        start = np.concatenate([[0], np.cumsum(ev["n_secondary"])])
        self.assertEqual([ev[b].size for b in (R.SEC, R.SEC_PION, R.SEC_PDG)], [start[-1]] * 3)      # none of the background's
        ok = ev["sim_pass"]
        for i, (r, n) in enumerate(zip(ev["mc_run"][ok], ev["mc_nthEvtInFile"][ok])):
            for b in (R.LEAD, R.LEAD_PION, R.LEAD_PDG):
                self.assertEqual(ev[b][i], raw[r][b][n])
            for b in (R.SEC, R.SEC_PION, R.SEC_PDG):
                self.assertEqual(ev[b][start[i]:start[i + 1]].tolist(), raw[r][b][n].tolist())
        for b in R.SIM5 + R.TRUE5 + ("w_truth", "w_reco", "MC_nproton"):
            np.testing.assert_array_equal(ev[b], self.cols[b][5:81])
        want = []
        for e, p in zip(self.cols["part_gen_E"][5:81].tolist(), self.cols["part_gen_pdg"][5:81].tolist()):
            top = sorted(range(len(e)), key=lambda i: -np.float32(e[i]))[:12]
            want.append(sum(p[i] == 2212 for i in top))
        self.assertEqual(ev["stored_protons"].tolist(), want)
        self.assertIn("N\trows=76\tread=76\tpassed=60\tmissed=16\tempty_passed=0\tempty_missed=0\tlonger_than_12=", self.text)
        self.assertIn("R\tmc\tsig_pass=60\tbkg=4\n", self.text)

    def test_the_data_lines_have_the_new_scores(self):
        self.go()
        for b in (R.LEAD, R.LEAD_PION, "VertexTrackMultiplicity"):
            self.assertRegex(self.text, r"(?m)^B\t1B\tdata\t%s\tn_sel=40\t" % b)
        for b in (R.SEC, R.SEC_PION):
            self.assertRegex(self.text, r"(?m)^C\t1B\tdata\t%s\tn_sel=40\tn_len_mismatch=0\tn_cross_mismatch=0\t" % b)
        self.assertIn("n_unmatched=0", self.text.split("U\t1B\tdata")[1].split("\n")[0])

    def test_the_log_has_no_number_but_the_time(self):
        self.go()
        self.assertEqual([x.rsplit(",", 1)[0] for x in self.log], ["sums: ok", "simulation: ok", "data: ok"])

    def test_the_sort_is_the_builders(self):
        # equal in single precision: the file's order decides, though the second is larger in double precision
        e = ak.Array([[1.0] * 11 + [0.5, 0.5 + 1e-12], [], [9.0]])
        pdg = ak.Array([[22] * 11 + [2112, 2212], [], [2212]])
        self.assertEqual(R.stored_protons(e, pdg).tolist(), [0, 0, 1])

    def test_no_pdg_branch_leaves_out_the_table_only(self):
        self.ana("mc", MC_RUNS[1], drop=(R.SEC_PDG,))
        self.assertEqual(self.go(), 0, self.text)
        self.assertIn("pdg_left_out=yes", self.text)
        ev = np.load(self.d / "ev.npz")
        self.assertFalse(set(R.PDGS) & set(ev.files))
        self.assertIn(R.SEC_PION, ev.files)


class Simulation(Base):
    def test_another_file_of_selected_events(self):
        self.assertEqual(self.go(sha="0" * 64), 1)
        self.assertNotIn("\nS\t", self.text)

    def test_shapes(self):
        for b in (R.LEAD, R.SEC, R.SEC_PION, "mc_run"):
            with self.subTest(b):
                self.ana("mc", MC_RUNS[1], drop=(b,))
                self.stops("S\tmc_run00111001_x.root\tMasterAnaDev\t%s\twant=" % b)
        self.ana("mc", MC_RUNS[1])
        with mock.patch.object(Vectors, "HIDE", (R.SEC_PION + "_sz",)):
            self.stops("%s_sz\twant=one\tgot=MISSING" % R.SEC_PION)
        self.ana("mc", MC_RUNS[1], override={R.LEAD: ak.unflatten(np.zeros(ROWS), np.ones(ROWS, int))})
        self.stops("%s\twant=one\tgot=var:" % R.LEAD)

    def test_selected_events_without_a_branch(self):
        for b in ("MC_nproton", "part_gen_pdg", "part_gen_E", "sim_W"):
            with self.subTest(b):
                self.selset(drop=(b,))
                self.stops("\t%s\twant=" % b)

    def test_truth_that_does_not_vary(self):
        self.selset(lambda c: {"MC_nproton": np.zeros_like(c["MC_nproton"])})
        self.stops("MC_nproton is the same number everywhere")
        self.selset(lambda c: {"part_gen_pdg": ak.full_like(c["part_gen_pdg"], 22)})
        self.stops("the stored protons is the same number everywhere")

    def test_empty_particle_lists(self):
        def cut(rows):
            def f(c):
                keep = np.ones(len(c["mc_run"]), bool)
                keep[rows] = False
                return {b: ak.where(keep, c[b], c[b][:, :0]) for b in ("part_gen_E", "part_gen_pdg")}
            return f
        self.selset(cut([7]))                                # one of 60 selected events
        self.stops("1 of 60 selected signal events have no stored particle")
        self.assertIn("empty_passed=1\tempty_missed=0", self.text)
        self.selset(cut([65, 66, 67]))                       # three missed events are only counted
        self.assertEqual(self.go(), 0, self.text)
        self.assertIn("empty_passed=0\tempty_missed=3", self.text)
        self.assertEqual(int(np.load(self.d / "ev.npz")["no_particle"].sum()), 3)

    def test_particle_lists_of_different_length(self):
        self.selset(lambda c: {"part_gen_pdg": ak.concatenate([c["part_gen_pdg"][:9], c["part_gen_pdg"][9:10][:, 1:], c["part_gen_pdg"][10:]])})
        self.stops("different lengths")

    def test_a_number_that_is_not_finite(self):
        for b, row in (("w_reco", 7), ("w_truth", 7), ("w_truth", 70)):
            def bad(c, b=b, row=row):
                v = c[b].copy()
                v[row] = np.nan
                return {b: v}
            self.selset(bad)
            self.stops("%s is not finite" % b)

    def test_undefined_values_are_counted_and_stay(self):
        """rows 5 to 64 are 1B's passed events, 65 to 80 its missed ones; the others belong to other playlists"""
        rows = {"MC_W": [6, 70, 71], "MC_q3": [7, 8, 72], "MC_eavail": [], "sim_W": [9, 73], "sim_pz": [10, 11]}

        def bad(c):
            new = {b: c[b].copy() for b in rows}
            for b, r in rows.items():
                new[b][r + [0, 85]] = np.nan
            new["MC_W"][12] = np.inf
            return new
        self.selset(bad)
        self.assertEqual(self.go(), 0, self.text)
        want = dict.fromkeys(R.TRUE5, (0, 0)) | {"MC_W": (2, 2), "MC_q3": (2, 1)}
        for b, (passed, missed) in want.items():
            self.assertIn("N\tundefined\t%s\tpassed=%d\tmissed=%d\n" % (b, passed, missed), self.text)
        for b in R.SIM5:
            self.assertIn("N\tundefined\t%s\tpassed=%d\n" % (b, {"sim_W": 1, "sim_pz": 2}.get(b, 0)), self.text)
        with np.load(self.d / "ev.npz") as ev:
            self.assertEqual(ev["MC_W"].size, 76)
            self.assertEqual((~np.isfinite(ev["MC_W"])).sum(), 4)

    def test_the_match(self):
        self.assertEqual(self.go(n_expected=65), 1)
        self.assertIn("the match differs", self.text)
        self.bkg.pop()                                       # row 39 of the second file isn't selected; its number repeats row 38's
        self.selset()
        self.ana("mc", MC_RUNS[1], dup_last=True)
        self.stops("n_dup_anatuple=1\tn_unmatched=0")
        self.ana("mc", MC_RUNS[1])
        self.sig[-1] = (MC_RUNS[1], 1, 900)
        self.selset()
        self.stops("n_unmatched=1")

    def test_undefined_scores_are_counted_and_scores_that_do_not_vary_stop(self):
        for b in (R.LEAD, R.LEAD_PION, R.SEC, R.SEC_PION):
            one = b in (R.LEAD, R.LEAD_PION)
            with self.subTest(b):
                v = [T.branch_values("mc", ROWS, r)[b] for r in MC_RUNS]
                nan = np.where(np.arange(ROWS) == 3, np.nan, v[1]) if one else ak.where(ak.local_index(v[1]) == 0, np.nan, v[1])
                self.ana("mc", MC_RUNS[1], override={b: nan})
                self.assertEqual(self.go(), 0, self.text)
                self.assertRegex(self.text, "N\tundefined\t%s\tvalues=[1-9]" % b)
                with np.load(self.d / "ev.npz") as ev:
                    self.assertTrue(np.isnan(ev[b]).any())
                for run in MC_RUNS:
                    self.ana("mc", run, override={b: np.full(ROWS, np.nan) if one else ak.full_like(v[0], np.nan)})
                self.stops("%s is the same number everywhere" % b)
                for run, w in zip(MC_RUNS, v):
                    self.ana("mc", run, override={b: np.full(ROWS, -9999.0) if one else ak.full_like(w, 0.5)})
                self.stops("%s is the same number everywhere" % b)
                for run in MC_RUNS:
                    self.ana("mc", run)

    def test_candidate_lists_of_different_length(self):
        v = T.branch_values("mc", ROWS, MC_RUNS[1])[R.SEC_PION]
        self.ana("mc", MC_RUNS[1], override={R.SEC_PION: ak.concatenate([v[:3], v[3:4][:, 1:], v[4:]])})
        self.stops("the lists of secondary candidates have different lengths")

    def test_a_pdg_list_of_another_length_leaves_out_the_table_only(self):
        v = T.branch_values("mc", ROWS, MC_RUNS[1])[R.SEC_PDG]
        self.ana("mc", MC_RUNS[1], override={R.SEC_PDG: ak.concatenate([v[:3], v[3:4][:, 1:], v[4:]])})
        self.assertEqual(self.go(), 0, self.text)
        self.assertIn("the PDG list has another length: left out", self.text)
        self.assertIn("pdg=no", self.text)
        with np.load(self.d / "ev.npz") as ev:
            self.assertFalse(set(R.PDGS) & set(ev.files))
            self.assertTrue({R.LEAD, R.LEAD_PION, R.SEC, R.SEC_PION} <= set(ev.files))


class Data(Base):
    def test_a_file_without_an_event_is_skipped_and_named(self):
        self.empty(10101)
        self.empty(10106)
        self.assertEqual(self.go(), 0, self.text)
        self.assertIn("E\tdata_run00010101_x.root\tno event: skipped\nE\tdata_run00010106_x.root\tno event: skipped\n", self.text)
        self.assertIn("without_event=2", self.text)

    def test_events_without_event_numbers_stop_the_data_part_only(self):
        self.ana("data", 10101, drop=("ev_gate",))
        self.stops("data_run00010101_x.root\tMasterAnaDev\tev_gate\twant=one\tgot=MISSING", rc=3)
        self.assertIn("what the match needs has another shape than expected", self.text)
        self.assertEqual([x.split(",")[0] for x in self.log], ["sums: ok", "simulation: ok", "data: stopped"])

    def test_a_selected_event_of_a_skipped_file(self):
        self.empty(10101)
        self.dat.append((10101, 1, 1))
        self.selset()
        self.stops("1 selected data events belong to a file without an event", rc=3)

    def test_a_missing_score_stops_the_data_part(self):
        self.ana("data", DATA_RUNS[1], drop=(R.LEAD_PION,))
        self.stops("%s\twant=one\tgot=MISSING" % R.LEAD_PION, rc=3)


class Survey(unittest.TestCase):
    def test_the_new_rows_are_the_surveys(self):
        d = PKG.parents[2] / "data-survey-20261022/outputs/followup"
        if not d.is_dir():
            self.skipTest("the survey is not in this checkout")
        for s in ("mc", "data"):
            flat, names = json.loads((d / ("branches_fhc_%s_1B.json" % s)).read_text()), {}

            def walk(o):
                if isinstance(o, list) and len(o) == 3 and isinstance(o[0], str) and isinstance(o[1], str):
                    names[o[0]] = o[1]
                elif isinstance(o, (list, dict)):
                    for v in o.values() if isinstance(o, dict) else o:
                        walk(v)
            walk(flat)
            for ln in (PKG / "survey_shapes_new.tsv").read_text().splitlines():
                if ln.startswith(s + "\t"):
                    _, b, t, kind = ln.split("\t")
                    self.assertEqual((names[b], b + "_sz" in names), (t, kind == "list"), b)


if __name__ == "__main__":
    unittest.main()
