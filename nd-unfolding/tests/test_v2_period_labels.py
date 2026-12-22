"""v2_period_labels.py on the readout of a whole made-up audit (test_v2_period_audit's), with made-up numbers. No real value is read."""
import contextlib
import copy
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import test_v2_period_audit as T  # noqa: E402
import v2_period_labels as L  # noqa: E402


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Labels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = type("Run", (T.Audit,), {"runTest": lambda self: None})
        t.setUpClass()
        cls.addClassCleanup(t.doClassCleanups)
        r = t()
        r.setUp()
        r.run_it()
        cls.audit = json.loads(r.out.read_text())            # as v2_period_audit.py writes it

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.au = au = copy.deepcopy(self.audit)
        au["stop_condition"].update(stop=False, which=[])
        au["item4_rank_two"]["rank"] = 2
        au["inputs_sha256"]["playlist_npz"] = L.ct.PINS["playlist_npz"]
        au["item1_overlap"]["identification"]["best_pair_in_DR"] = {
            "candidates": ["band:GEANT_Pion#1", "C_resp:meson#2"], "PA": {"E": 0.1234, "a": [0.5, -1.777], "chi2_res": 21.06},
            "PB": {"E": 0.2345, "a": [0.1, 0.2], "chi2_res": 11.14}, "PC": {"E": 0.3456, "a": [0.3, 0.4], "chi2_res": 12.25}}
        au["item2_stability"]["noise_dominated_cells"] = ["R03", "R11"]
        au["item2_stability"]["three_periods"]["sigma_ratio_68"] = [0.7349, 2.5551]
        for X, a, b, c in (("PB", -0.0312345, -0.0298765, 45.67), ("PC", 0.0501234, 0.0487654, 0.04)):
            au["item3_5a_vs_5b"]["periods"][X].update(mean_offset={"5A": b, "5B": a}, difference_chi2_combined_diagonal=c)
        self.prof = {"name": "x", "modules": {"fd_cpl_addition": {"LABELS": "$todo", "PINS": {"a": "b"}}, "other": {"k": "$carry"}}, "é": 1}

    def go(self, **kw):
        a, p = json.dumps(self.au).encode(), self.d / "in.json"
        (self.d / "audit.json").write_bytes(a)
        p.write_text(json.dumps(self.prof))
        self.given = p.read_bytes()
        self.said = io.StringIO()
        with contextlib.redirect_stdout(self.said):
            L.main(["--audit", str(self.d / "audit.json"), kw.get("sha", sha(a)), "--profile", str(p), "--out", str(self.d / "out.json")])
        return json.loads((self.d / "out.json").read_text())

    def refused(self, why, **kw):
        with self.assertRaisesRegex(SystemExit, why):
            self.go(**kw)
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["audit.json", "in.json"])

    def test_the_whole_texts(self):
        got = self.go()
        self.assertEqual((self.d / "in.json").read_bytes(), self.given)
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["audit.json", "in.json", "out.json"])
        labels = got["modules"]["fd_cpl_addition"].pop("LABELS")
        self.prof["modules"]["fd_cpl_addition"].pop("LABELS")
        self.assertEqual(got, self.prof)                      # nothing else of the profile changed
        want = {"block_report": "V2-RUN-PERIOD-BLOCK-REPORT.md", "audit_report": "V2-RUN-PERIOD-AUDIT-REPORT.md", "ratio_low": "0.73", "ratio_high": "2.56",
                "noise_cells": "R03, R11", "pair_1": "band:GEANT_Pion#1", "pair_2": "C_resp:meson#2", "E_PA": "0.123", "E_PB": "0.234", "E_PC": "0.346",
                "a_max": "1.78", "res_PA": "21.1", "res_PB": "11.1", "res_PC": "12.2", "PB_5B": "-3.123%", "PB_5A": "-2.988%", "PC_5B": "+5.012%",
                "PC_5A": "+4.877%", "sum_PB": "45.7", "sum_PC": "0.0", "playlist_sha8": "c1723cb5"}
        text = json.loads(L.TEXT.read_text())
        self.assertEqual(set(want), set(text["sources"]))
        for k, t in text["labels"].items():
            for name, v in want.items():
                t = [x.replace("{%s}" % name, v) for x in t] if isinstance(t, list) else t.replace("{%s}" % name, v)
            self.assertEqual(labels[k], t, k)
        self.assertNotRegex(json.dumps(list(labels.values())), r"[{}$]")
        self.assertEqual(set(labels), set(L.A.LABELS))
        self.assertRegex(self.said.getvalue(), r"\APASS v2_period_labels: wrote \S+ [0-9a-f]{64}\n\Z")
        self.assertIn(sha((self.d / "out.json").read_bytes()), self.said.getvalue())

    def test_the_made_up_audit_needs_no_change_to_its_fields(self):
        """Every field the texts take exists in what the audit program really writes, with the type this program wants."""
        au = self.audit
        if au["item1_overlap"]["identification"]["best_pair_in_DR"] is None:
            self.fail("the fixture has no pair")
        self.assertEqual(set(L.values(au)), set(json.loads(L.TEXT.read_text())["sources"]))
        self.assertEqual(au["stop_condition"]["thresholds"], L.THRESHOLDS)
        self.assertEqual((au["definition"], au["schema"]), ("139", "fd-ct-5b-audit/1"))
        self.assertIn("rank", au["item4_rank_two"])

    def test_each_blank_is_what_sources_says(self):
        """The text file's own statement of field and format, followed step by step."""
        def at(path):
            x = self.au
            for k in re.findall(r"[^.\[\]]+", path):
                x = x[int(k)] if isinstance(x, list) else x[k]
            return x
        got, seen = L.values(self.au), 0
        for name, (source, form) in json.loads(L.TEXT.read_text())["sources"].items():
            if source.startswith("the name "):
                want = source.removeprefix("the name ")
            elif source == "fd_ct_readers.PINS['playlist_npz'][:8]":
                want = L.ct.PINS["playlist_npz"][:8]
            elif source.startswith("max |a| over "):
                base = source.removeprefix("max |a| over ").removesuffix(".{PA,PB,PC}.a")
                want = format(max(abs(a) for X in ("PA", "PB", "PC") for a in at(f"{base}.{X}.a")), form)
            elif form.startswith("joined by"):
                want = ", ".join(at(source)) or "none"
            elif form == "as in the readout":
                want = at(source)
            else:
                x = 100 * at(source.removeprefix("100 * ")) if source.startswith("100 * ") else at(source)
                want = format(x, form.removesuffix(", then %")) + "%" * form.endswith("then %")
                seen += 1
            self.assertEqual(got[name], want, name)
        self.assertEqual(seen, 14)

    def test_no_noisy_cell(self):
        self.au["item2_stability"]["noise_dominated_cells"] = []
        self.assertIn("less than twice its noise: none.", self.go()["modules"]["fd_cpl_addition"]["LABELS"]["block"])

    def test_the_texts_claims_are_confirmed(self):
        def pair(au):
            return au["item1_overlap"]["identification"]["best_pair_in_DR"]
        for why, change in (("director", lambda a: a["stop_condition"].update(stop=True, which=["N"])), ("director", lambda a: a["stop_condition"].update(which=["O"])),
                            ("director", lambda a: a["stop_condition"].update(stop=0)), ("rank is not 2", lambda a: a["item4_rank_two"].update(rank=1)),
                            *(("thresholds", lambda a, k=k: a["stop_condition"]["thresholds"].update({k: 0.6})) for k in L.THRESHOLDS),
                            ("no best pair", lambda a: a["item1_overlap"]["identification"].update(best_pair_in_DR=None)),
                            *(("no best pair", lambda a, X=X: pair(a)[X].update(a=[0.1])) for X in L.PERIODS),
                            ("no best pair", lambda a: pair(a).update(candidates=["band:x"])), ("no best pair", lambda a: pair(a).update(candidates=["band:x"] * 2)), ("run-period term", lambda a: a["inputs_sha256"].update(playlist_npz="0" * 64)),
                            ("version 2's audit", lambda a: a.update(definition="135")), ("version 2's audit", lambda a: a.pop("definition")),
                            ("version 2's audit", lambda a: a.update(schema="x")), ("version 2's audit", lambda a: a["code_sha256"].pop("v2_period_audit.py")),
                            *(("version 2's audit", lambda a, v=v: a["code_sha256"].update({"v2_period_audit.py": v})) for v in (None, "0" * 64))):
            keep = self.au
            self.au = copy.deepcopy(keep)
            change(self.au)
            with self.subTest(why):
                self.refused(why)
            self.au = keep

    def test_a_number_that_is_none_refuses(self):
        for bad in (float("nan"), float("inf"), None, "1", 1):
            self.au["item2_stability"]["three_periods"]["sigma_ratio_68"] = [0.7, bad]
            self.refused("not a finite number")
        self.au["item2_stability"]["three_periods"]["sigma_ratio_68"] = [0.7, 2.5]
        for X in L.PERIODS:                                 # max() can pass over a NaN
            a = self.au["item1_overlap"]["identification"]["best_pair_in_DR"][X]["a"]
            for i in (0, 1):
                keep, a[i] = a[i], float("nan")
                self.refused("not a finite number")
                a[i] = keep

    def test_other_bytes_refuse(self):
        self.refused("not the pinned file", sha="0" * 64)
        with mock.patch.object(L, "TEXT_SHA256", "0" * 64):
            self.refused("not the pinned file")

    def test_a_text_with_other_blanks_refuses(self):
        text = json.loads(L.TEXT.read_text())
        for change in (lambda t: t["sources"].pop("E_PA"), lambda t: t["labels"].update(block=t["labels"]["block"] + " {new}"),
                       lambda t: t["labels"].update(block=t["labels"]["block"].replace("{ratio_low}", "0.73"))):
            t = copy.deepcopy(text)
            change(t)
            with self.assertRaisesRegex(SystemExit, "blanks"):
                L.fill(t, self.au)
        for change in (lambda t: t["labels"].update(extra="x"), lambda t: t["labels"].update(not_citable_for="x")):
            t = copy.deepcopy(text)
            change(t)
            with self.assertRaisesRegex(SystemExit, "not the ones fd_cpl_addition has"):
                L.fill(t, self.au)

    def test_the_chains_control_is_asked(self):
        t = json.loads(L.TEXT.read_text())
        t["labels"]["context_5a_5b"] = re.sub(r"\{PB_5B\}(.*)\{PB_5A\}", r"{PB_5A}\1{PB_5B}", t["labels"]["context_5a_5b"])
        before = dict(L.A.LABELS)
        with self.assertRaisesRegex(SystemExit, "control would refuse"):
            L.fill(t, self.au)
        self.assertEqual(L.A.LABELS, before)

    def test_a_filled_profile_and_an_old_output_stay(self):
        for now in ({"block": "$todo", "decision": "words"}, "$carry", {}, {"unrelated": "$todo"}, {"block": "$todo"}, ["$todo"]):
            self.prof["modules"]["fd_cpl_addition"]["LABELS"] = now
            self.refused("not all \\$todo")
        self.prof["modules"]["fd_cpl_addition"].pop("LABELS")
        self.refused("not all \\$todo")
        (self.d / "out.json").write_text("old")
        with self.assertRaisesRegex(SystemExit, "exists already"):
            self.go()
        self.assertEqual((self.d / "out.json").read_text(), "old")

    def test_the_form_the_driver_writes_and_the_long_form_are_filled(self):
        for now in ("$todo", {k: "$todo" for k in L.A.LABELS}):
            self.prof["modules"]["fd_cpl_addition"]["LABELS"] = now
            self.assertEqual(set(self.go()["modules"]["fd_cpl_addition"]["LABELS"]), set(L.A.LABELS))
            (self.d / "out.json").unlink()

    def test_a_write_that_fails_or_comes_late_leaves_nothing(self):
        real = L.P.dump

        def late(p):
            (self.d / "out.json").write_text("someone else's")
            return real(p)
        with mock.patch.object(L.P, "dump", late), self.assertRaises(FileExistsError):
            self.go()
        self.assertEqual((self.d / "out.json").read_text(), "someone else's")
        self.assertFalse((self.d / "out.json.part").exists())
        (self.d / "out.json").unlink()
        with mock.patch.object(L.os, "link", side_effect=OSError("no space left")), self.assertRaisesRegex(OSError, "no space"):
            self.go()
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["audit.json", "in.json"])


if __name__ == "__main__":
    unittest.main()
