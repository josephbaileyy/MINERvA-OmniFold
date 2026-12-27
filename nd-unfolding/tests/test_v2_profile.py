#!/usr/bin/env python3
"""v2_profile.py: version 2's chain profile derived from version 1's. Made-up files stand in for the inputs outside the repository."""
import contextlib
import inspect
import io
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import fd_chain_profile as P  # noqa: E402
import v2_profile as M  # noqa: E402

BASE = json.loads(P.BASE.read_bytes())
PERIOD = {**BASE["modules"]["fd_cpl_addition"]["LABELS"], "decision": "made-up words"}       # v2_period_labels.py fills these in
READ = [ln.split("\t") for ln in (P.REPO / "docs/orchestration/state/v2-profile-20261222/read-by-planned-steps.tsv").read_text().splitlines()]
V1C = "nd-unfolding/pv-ladder/readouts/cmodel_5d.json"
# read by a planned step and still version 1's file: the definition and its folder, the stage-1 record, and the closure grades, of which
# the chains only check the sha256; and the folders and root that hold both kinds
V1D, V2D = "docs/orchestration/state/measurement-paper/5d-community-20261024", "docs/orchestration/state/v2-5d-own-weights-20261227"
B5D = "docs/orchestration/state/ben-b-20261124/blocks5d-20261124"
CR = "docs/orchestration/state/measurement-scoping/assigned-uncertainties/cresp"
CONSTRAINT = "sorted_NuEConstraint_FHC_RHC_IMD.txt"
# version 2's places as the README gives them, written out here and not taken from the program
PLACES = {
    V1C: f"{V1D}/ensemble-20261207/cmodel139-20261222/readout/cmodel_5d_139.json",
    f"{CR}/cresp.json": f"{V2D}/cresp/cresp.json",
    f"{CR}/CRESP-REPORT.md": f"{V2D}/cresp/CRESP-REPORT.md",
    f"{B5D}/record/V_F.csv": f"{V2D}/fd/with-vf/inputs/V_F.csv",
    f"{B5D}/record/blocks5d.json": f"{V2D}/fd/with-vf/inputs/vf_inputs.json",
    "docs/orchestration/state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt": f"{V2D}/predictions/fig10-SHA256SUMS",
    "$P/s5p-20260926": "$P/predictions/fig10",
    "$P/s1-20261024/s1_assembly.npz": "$P/s1/s1_assembly.npz",
    "$P/cresp-20261026/out/cresp.npz": "$P/cresp/cresp.npz",
    "$P/gencmp-e-20261101/rerun1": "$P/run-e",
    f"$P/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/{CONSTRAINT}":
        f"$D/{B5D}/run-20261124/session/records/fetch-b5d/{CONSTRAINT}",
    f"{V1D}/fd/readout/fd_g_readout.json": f"{V2D}/fd/readout/fd_g_readout.json",
    f"{V1D}/fd/gencmp-e/rerun1/chain/chdefs/nopl/fd_g_readout.json": f"{V2D}/fd/gencmp-e/rerun1/chain/chdefs/nopl/fd_g_readout.json",
    f"{V1D}/s1/readout/s1_assembly": f"{V2D}/s1/readout/s1_assembly",
}
SAME = {"nd-unfolding/pv-ladder", "nd-unfolding/pv-ladder/readouts/h2_definition.json", "docs/orchestration/state/s5p/stage1/stage1_inspect.json",
        M.B5D, P.SCRATCH.rstrip("/"), *(f"{M.V1}/fd/{x}_readout.json" for x in ("readout/fd_f0", "readout/fd_f0b", "readout/fd_f1",
                                                                              "with-cpl/readout/fd_f0b", "with-cpl/readout/fd_f1"))}


class V2Profile(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name).resolve()
        (self.tmp / "scratch").mkdir()

    def load(self, words=PERIOD):
        d = M.derive(BASE, self.tmp / "scratch", {})
        self.assertEqual(d["modules"]["fd_cpl_addition"]["LABELS"], "$todo")
        d["modules"]["fd_cpl_addition"]["LABELS"] = words
        (self.tmp / "v2.json").write_text(P.dump(d))
        return P.load(self.tmp / "v2.json")

    def test_loads_and_every_value_is_stated(self):
        p = self.load()
        self.assertEqual((p["name"], p["split"]), ("v2", {}))
        self.assertEqual(set(p["omit"]), {"f0", "f0b", "f1", "vatlas", "prr", "rsn", "xk", "eav", "e2", "e2sens", "gover", "cr"})
        self.assertNotIn("figures", p["omit"])

    def test_without_the_period_blocks_words_the_driver_refuses(self):
        with self.assertRaises(SystemExit) as e:
            self.load("$todo")
        self.assertIn("$todo", str(e.exception))

    def test_v_fs_label_is_director_notes_text_and_no_other(self):
        got = self.load()["modules"]["fd_vf_addition"]["LABELS"]
        self.assertIn("pseudo-experiments run on the 135 MeV version of this analysis", got["block"])
        text = json.loads((P.REPO / M.VF_LABEL[0]).read_bytes())
        self.assertEqual((got["block"], "; ".join(got["not_citable_for"])), (text["block"], "; ".join(text["not_citable_for"])))
        other = self.tmp / "vf_label.json"
        other.write_text(json.dumps(BASE["modules"]["fd_vf_addition"]["LABELS"]))
        with unittest.mock.patch.object(M, "VF_LABEL", (str(other), M.VF_LABEL[1])), self.assertRaises(SystemExit) as e:
            self.load()
        self.assertIn("director-note", str(e.exception))

    def test_each_file_goes_to_the_place_the_readme_gives(self):
        for old, new in PLACES.items():
            self.assertEqual(M.moved(old), new)
        now = [M.moved(x) for _, x in READ if x not in SAME]
        self.assertNotIn(None, now)
        self.assertEqual(len(set(now)), len(now), "two files of version 1 have one place in version 2")
        for _, x in READ:
            if x.startswith(V1D + "/") and x not in SAME:
                self.assertEqual(M.moved(x), V2D + x[len(V1D):])
        p = self.load()
        self.assertEqual(p["inline"]["fd_vf_addition.deposit_variant"]["fd/with-vf/readout/S/vf-with/fd_g_readout.json"],
                         "fd/with-vf/readout/vf-with-S/fd_g_readout.json")
        self.assertTrue((P.REPO / V1D / "fd/with-vf/readout/vf-with-S/fd_g_readout.json").is_file(), "version 1's layout has it there")

    def test_version_1s_file_in_a_new_place_stops(self):
        """Its CH predictions have the same names, cells and labels as version 2's, so nothing after this would notice."""
        s, v1 = self.tmp / "scratch", P.REPO / V1D / "fd/gencmp-e/rerun1/pred"
        self.assertEqual(M.sha(v1 / "SHA256SUMS")[:8], "a45438fa")
        d = s / "run-e/pred"
        d.mkdir(parents=True)
        for given, good in (({"set": "ch", "def": "139"}, True), ({"set": "ch"}, False), ({"set": "fig10", "def": "139"}, False),
                            ({"set": "ch", "def": "135"}, False), (None, False)):
            (d / "predictions.json").unlink(missing_ok=True)
            if given is not None:
                (d / "predictions.json").write_text(json.dumps(given))
            with contextlib.nullcontext() if good else self.assertRaises(SystemExit):
                self.load()
        (d / "predictions.json").write_text(json.dumps({"set": "ch", "def": "139"}))
        (d / "SHA256SUMS").write_bytes((v1 / "SHA256SUMS").read_bytes())
        with self.assertRaises(SystemExit) as e:
            self.load()
        self.assertIn("version 1's file", str(e.exception))
        (d / "SHA256SUMS").unlink()
        f = s / "predictions/fig10"
        f.mkdir(parents=True)
        with self.assertRaises(SystemExit) as e:
            self.load()
        self.assertIn("set fig10 at 139", str(e.exception))

    def test_the_v_f_product_and_deposit_name_the_period_block(self):
        self.assertIs(self.load()["period_labels_in_vf"], True)

    def test_the_data_products_carry_the_two_authors_notes(self):
        """The sha256 of each author's own file, which is the text and a newline."""
        notes = self.load()["_notes"]
        self.assertEqual({k: M.hashlib.sha256((v + "\n").encode()).hexdigest() for k, v in notes.items()},
                         {"cells_note": "ed1f5af412e9f8e2314b9dcc4d8e6854fe38d0d8ffaf003f8e0261b7f5d08e78",          # director-note
                          "limitation_note": "7413d50bc32337f66cc6dbebd1da160852d59d349a575a692c03c5c0715f5d58"})    # tier3-design

    def test_a_band_factor_that_is_not_applied_stops(self):
        """V_F's label says that all three are applied. The record is version 1's, in a made-up repository."""
        base = json.loads(json.dumps(BASE["modules"]["fd_vf_addition"]))
        raw = (P.REPO / base["SOURCES"]["blocks5d_json"]).read_text()
        rec = json.loads(raw)
        off, two, one = (json.loads(raw) for _ in range(3))
        off["fluctuation"]["trigger"]["R2"]["active"] = False
        del two["fluctuation"]["trigger"]["R3"]
        one["fluctuation"]["trigger"]["R1"]["active"] = 1
        to = self.tmp / base["SOURCES"]["blocks5d_json"]
        to.parent.mkdir(parents=True)
        with unittest.mock.patch.object(M, "REPO", self.tmp):
            for d, pinned, good in ((rec, True, True), (rec, False, False), (off, True, False), (two, True, False), (one, True, False)):
                to.write_text(json.dumps(d))
                base["PINS"]["blocks5d_json"] = M.sha(to) if pinned else "0" * 64
                if good:
                    M.factors_applied(base)
                    continue
                with self.assertRaises(SystemExit) as e:
                    M.factors_applied(base)
                self.assertIn("all three band factors", str(e.exception))
        with unittest.mock.patch.object(M, "factors_applied", side_effect=SystemExit("asked")), self.assertRaises(SystemExit) as e:
            self.load()
        self.assertEqual(str(e.exception), "asked")

    def test_every_file_a_planned_step_reads_is_replaced_or_meant_to_stay(self):
        root = str(P.REPO) + "/"
        now = {x.removeprefix(root) for x in P.named(self.load())}
        read = {x for _, x in READ}
        self.assertEqual(len(read), 70)
        self.assertEqual(read & now, SAME)

    def test_a_replaced_file_never_keeps_its_digest(self):
        p, by = self.load(), M.by_digest(BASE)
        self.assertGreater(len(by), 60)
        both = list(zip(P.leaves({k: BASE[k] for k in P.PARTS}), P.leaves({k: p[k] for k in P.PARTS}), strict=True))
        kept = later = 0
        for (at, o), (_, n) in both:
            if isinstance(o, str) and P.HEX.fullmatch(o) and o[:8] in by:
                gone = M.moved(by[o[:8]])
                self.assertEqual(n == o, gone is None, f"{at} {by[o[:8]]}")
                self.assertTrue(gone in (None, M.CMODEL) or P.unmade(n), at)
                kept, later = kept + (gone is None), later + (gone is not None)
        self.assertGreater(min(kept, later), 20)

    def test_the_cmodel_record_is_the_139_one_everywhere(self):
        p, want = self.load(), M.sha(P.REPO / M.CMODEL)
        self.assertEqual(p["modules"]["fd_g_compare"]["PINS"]["cmodel_json"], want)
        text = json.dumps({k: p[k] for k in ("modules", "paths", "flags")})
        self.assertNotIn(V1C, text)
        self.assertEqual(p["inline"]["prr_read.grade_matrices"][V1C], M.CMODEL)
        rec = json.loads((P.REPO / M.CMODEL).read_bytes())
        self.assertEqual(rec["schema"], json.loads((P.REPO / V1C).read_bytes())["schema"])
        self.assertEqual(rec["inputs"]["definition_sha256"], M.sha(ND / "pv-ladder/readouts/h2_definition.json"))
        self.assertTrue({"x", "S", "vertices"} <= set(rec))

    def test_files_outside_the_repository_give_their_own_digest(self):
        pins = self.load()["modules"]
        for x in (pins["fd_data_product"]["PINS"]["s1_npz"], pins["fd_data_product"]["PINS"]["cresp_npz"], pins["fd_vf_addition"]["CHDEFS_SUMS"]):
            self.assertTrue(P.unmade(x), "no file yet, so no digest")
        s = self.tmp / "scratch"
        for i, rel in enumerate((*M.OUTSIDE.values(), "predictions/fig10/g139/nuwro_carbon_ana.npz")):
            (s / rel).parent.mkdir(parents=True, exist_ok=True)
            (s / rel).write_bytes(b"made up %d" % i)
        for d, which in (("run-e/pred", "ch"), ("predictions/fig10", "fig10")):
            (s / d / "predictions.json").write_text(json.dumps({"set": which, "def": "139"}))
        p = self.load()
        for k, rel in (("s1_npz", "s1/s1_assembly.npz"), ("cresp_npz", "cresp/cresp.npz")):
            self.assertEqual(p["modules"]["fd_data_product"]["PINS"][k], M.sha(s / rel))
        self.assertEqual(p["paths"]["s1_npz"], "$P/s1/s1_assembly.npz")
        self.assertEqual(p["modules"]["fd_vf_addition"]["CHDEFS_SUMS"], M.sha(s / "run-e/pred/SHA256SUMS"))
        got = {x["name"]: x["sha256"] for x in p["modules"]["fd_g_compare"]["PREDICTIONS"]["$tuple"]}
        self.assertEqual(got["nuwro"], M.sha(s / "predictions/fig10/g139/nuwro_carbon_ana.npz"))
        self.assertTrue(P.unmade(got["gibuu"]))

    def test_the_predictions_are_the_figures_and_tune_v1_is_one_file(self):
        p = self.load()["modules"]
        five = p["fd_g_compare"]["PREDICTIONS"]["$tuple"]
        self.assertEqual([x["path"] for x in five], [*(x["path"] for x in M.G.SETS["fig10"]), M.TUNE["path"]])
        self.assertEqual([x["meta"]["$tuple"] for x in five[:4]], [["prediction", n] for n in ("genie_cv", "genie_mec", "nuwro", "gibuu")])
        self.assertEqual(five[4], p["fd_gencmp_e"]["TUNE"])
        self.assertEqual(five[4]["sha256"], M.G.TUNE_SHA256)
        self.assertIn(f'"path": "{five[4]["path"]}"', inspect.getsource(M.G.make), "where the predictions' program puts it")
        old = BASE["modules"]["fd_g_compare"]["PREDICTIONS"]["$tuple"]
        self.assertEqual([(x["name"], x["cells"]) for x in five], [(x["name"], x["cells"]) for x in old])

    def test_no_text_still_says_the_papers_chi2(self):
        p = self.load()
        text = json.dumps({"m": p["modules"], "i": [list(x.values()) for x in p["inline"].values()]})
        self.assertNotIn("paper's chi2", text)
        self.assertEqual(text.count("The chi2 for a prediction g"), json.dumps({"m": BASE["modules"], "i": [list(x.values()) for x in BASE["inline"].values()]})
                         .count("The paper's chi2 for a prediction g"))
        label = p["modules"]["fd_deposit_candidate"]["REFERENCE_LABEL"]
        for words in ("GENIE, GENIE + MEC and MINERvA Tune v1 on hydrocarbon", "NuWro and GiBUU on carbon (GiBUU in eight cells)",
                      "not part of the measurement"):
            self.assertIn(words, label)

    def test_a_table_entry_the_base_does_not_name_stops(self):
        for table, key in ((M.MOVED, "docs/not/there.json"), (M.OUTSIDE, "12345678")):
            with self.subTest(key), unittest.mock.patch.dict(table, {key: "x/y"}), self.assertRaises(SystemExit) as e:
                self.load()
            self.assertIn(key, str(e.exception))

    def main(self, core):
        out, err, self.err = io.StringIO(), None, io.StringIO()
        with unittest.mock.patch.object(P, "this_machine", lambda: {k: "x" for k in P.MACHINE_KEYS} | {"core": core}), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(self.err):
            try:
                M.main(["--scratch", str(self.tmp / "scratch")])
            except SystemExit as e:
                err = str(e)
        return out.getvalue(), err

    def test_the_program_records_the_machine_and_only_zen(self):
        text, err = self.main("Zen")
        self.assertIsNone(err)
        self.assertEqual({c: sorted(v) for c, v in json.loads(text)["machine"].items()},
                         {c: ["runs_on"] if c in P.FRESH else ["runs_on", "upstream_made_on"] for c in P.COMMANDS})
        self.assertEqual(json.loads(text)["modules"]["fd_cpl_addition"]["LABELS"], "$todo")
        want = ("s1/s1_assembly.npz", "cresp/cresp.npz", "predictions/fig10/SHA256SUMS", "predictions/fig10/predictions.json",
                "run-e/pred/SHA256SUMS", "run-e/pred/predictions.json", "run-e/inputs/s1/s1_assembly.npz", "run-e/inputs/cresp/cresp.npz")
        self.assertEqual([x.split("/scratch/")[1] for x in self.err.getvalue().splitlines()], list(want))
        (self.tmp / "scratch/cresp").mkdir()
        (self.tmp / "scratch/cresp/cresp.npz").write_bytes(b"made up")
        self.main("Zen")
        self.assertEqual([x.split("/scratch/")[1] for x in self.err.getvalue().splitlines()], [x for x in want if x != "cresp/cresp.npz"])
        text, err = self.main("Haswell")
        self.assertEqual(text, "")
        self.assertIn("not on Zen", err)


if __name__ == "__main__":
    unittest.main()
