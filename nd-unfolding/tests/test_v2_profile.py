#!/usr/bin/env python3
"""v2_profile.py: version 2's chain profile derived from version 1's. Made-up files stand in for the inputs outside the repository."""
import contextlib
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
WORDS = {m: BASE["modules"][m]["LABELS"] for m in M.WORDS}
READ = [ln.split("\t") for ln in (P.REPO / "docs/orchestration/state/v2-profile-20261222/read-by-planned-steps.tsv").read_text().splitlines()]
V1C = "nd-unfolding/pv-ladder/readouts/cmodel_5d.json"
# read by a planned step and still version 1's file: the definition and its folder, the stage-1 record, and the closure grades, of which
# the chains only check the sha256; and the folders and root that hold both kinds
SAME = {"nd-unfolding/pv-ladder", "nd-unfolding/pv-ladder/readouts/h2_definition.json", "docs/orchestration/state/s5p/stage1/stage1_inspect.json",
        M.B5D, P.SCRATCH.rstrip("/"), *(f"{M.V1}/fd/{x}_readout.json" for x in ("readout/fd_f0", "readout/fd_f0b", "readout/fd_f1",
                                                                              "with-cpl/readout/fd_f0b", "with-cpl/readout/fd_f1"))}


class V2Profile(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name).resolve()
        (self.tmp / "scratch").mkdir()

    def load(self, texts=WORDS, change=None):
        d = M.derive(BASE, self.tmp / "scratch", texts, {})
        if change:
            change(d)
        (self.tmp / "v2.json").write_text(P.dump(d))
        return P.load(self.tmp / "v2.json")

    def test_loads_and_every_value_is_stated(self):
        p = self.load()
        self.assertEqual((p["name"], p["split"]), ("v2", {}))
        self.assertEqual(set(p["omit"]), {"f0", "f0b", "f1", "vatlas", "prr", "rsn", "xk", "eav", "e2", "e2sens", "gover", "cr"})
        self.assertNotIn("figures", p["omit"])

    def test_without_the_words_the_driver_refuses(self):
        for texts in ({}, {k: WORDS[k] for k in M.WORDS[:1]}, {k: WORDS[k] for k in M.WORDS[1:]}):
            with self.assertRaises(SystemExit) as e:
                self.load(texts)
            self.assertIn("$todo", str(e.exception))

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
        old = BASE["modules"]["fd_g_compare"]["PREDICTIONS"]["$tuple"]
        self.assertEqual([(x["name"], x["cells"]) for x in five], [(x["name"], x["cells"]) for x in old])

    def test_no_text_still_says_the_papers_chi2(self):
        p = self.load()
        text = json.dumps({"m": p["modules"], "i": [list(x.values()) for x in p["inline"].values()]})
        self.assertNotIn("paper's chi2", text)
        self.assertEqual(text.count("The chi2 for a prediction g"), json.dumps({"m": BASE["modules"], "i": [list(x.values()) for x in BASE["inline"].values()]})
                         .count("The paper's chi2 for a prediction g"))
        self.assertEqual(p["modules"]["fd_deposit_candidate"]["REFERENCE_LABEL"], M.REFERENCE)

    def test_a_table_entry_the_base_does_not_name_stops(self):
        for table, key in ((M.MOVED, "docs/not/there.json"), (M.OUTSIDE, "12345678")):
            with self.subTest(key), unittest.mock.patch.dict(table, {key: "x/y"}), self.assertRaises(SystemExit) as e:
                self.load()
            self.assertIn(key, str(e.exception))

    def main(self, core):
        out, err = io.StringIO(), None
        with unittest.mock.patch.object(P, "this_machine", lambda: {k: "x" for k in P.MACHINE_KEYS} | {"core": core}), contextlib.redirect_stdout(out):
            try:
                M.main(["--scratch", str(self.tmp / "scratch")])
            except SystemExit as e:
                err = str(e)
        return out.getvalue(), err

    def test_the_program_records_the_machine_and_only_zen(self):
        text, err = self.main("Zen")
        self.assertIsNone(err)
        self.assertEqual({c: sorted(v) for c, v in json.loads(text)["machine"].items()},
                         {c: ["runs_on"] if c in P.FIRST else ["runs_on", "upstream_made_on"] for c in P.COMMANDS})
        self.assertEqual(json.loads(text)["modules"]["fd_vf_addition"]["LABELS"], "$todo")
        text, err = self.main("Haswell")
        self.assertEqual(text, "")
        self.assertIn("not on Zen", err)


if __name__ == "__main__":
    unittest.main()
