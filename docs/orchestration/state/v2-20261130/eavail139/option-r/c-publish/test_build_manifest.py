#!/usr/bin/env python3
"""Tests for build_manifest.py: the pattern expansion, the exactly-once anchors, the section-5 prefixes, the coverage
and refusal rules, that the committed manifest is a fresh build (--check), and that GROUPS is the input
closure of the two drivers."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_manifest as bm  # noqa: E402


class TestExpand(unittest.TestCase):
    names = {"sig-stat-R00", "sig-stat-R15", "sig-stat-R16", "sig-flux-R03", "f0b-a", "f0b-a-nopl", "x"}

    def test_braces_ranges_and_placeholders(self):
        self.assertEqual(bm.expand("sig-{stat,flux}-R00…R15", self.names), {"sig-stat-R00", "sig-stat-R15", "sig-flux-R03"})
        self.assertEqual(bm.expand("sig-{G}-R00…R15", self.names), {"sig-stat-R00", "sig-stat-R15", "sig-flux-R03"})
        self.assertEqual(bm.expand("f0b-*", self.names), {"f0b-a", "f0b-a-nopl"})
        self.assertEqual(bm.expand("nothing", self.names), set())


class TestAnchors(unittest.TestCase):
    def test_a_repeated_call_is_widened_until_unique(self):
        t = r"alpha \fvval{k} beta. gamma \fvval{k} delta."
        a = bm.unique_anchor(t, t.index(r"\fvval{k}"), len(r"\fvval{k}"))
        self.assertEqual(t.count(a), 1)
        self.assertIn(r"\fvval{k}", a)

    def test_the_emitted_anchor_itself_is_unique(self):
        """JE 2026-12-05: a window unique only with its edge spaces must keep growing"""
        t = r"x ``Shrink the \fvval{a} by 5 y z. Shrink the \fvval{a} by 5 w"
        pos = t.rindex(r"\fvval{a}")
        a = bm.unique_anchor(t, pos, len(r"\fvval{a}"))
        self.assertEqual(t.count(a), 1, a)

    def test_text_strips_comments_and_collapses_space(self):
        self.assertEqual(bm.text("a % c\n  b \\% d"), "a b \\% d")

    def test_label_before(self):
        t = r"\label{sec:one} x \label{app:two} y"
        self.assertEqual(bm.label_before(t, t.index("y")), "app:two")


class TestBuild(unittest.TestCase):
    def test_the_committed_manifest_is_a_fresh_build(self):
        p = subprocess.run([sys.executable, "-B", str(HERE / "build_manifest.py"), "--check"], capture_output=True,
                           text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_section5_prefixes_are_unique(self):
        s5 = bm.s5_rows()
        self.assertEqual(len(set(s5.values())), len(s5))
        self.assertEqual(len(s5), 26)

    def _items(self, mutate):
        lines = (HERE / "items.tsv").read_text().splitlines()
        cols = lines[0].split("\t")
        rows = [dict(zip(cols, l.split("\t"))) for l in lines[1:]]
        mutate(rows)
        td = tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        p = Path(td.name) / "items.tsv"
        p.write_text("\t".join(cols) + "\n" + "".join("\t".join(r[c] for c in cols) + "\n" for r in rows))
        return p

    def test_a_missing_generator_key_refuses(self):
        p = self._items(lambda rows: rows.remove(next(r for r in rows if r["item_id"] == "fived16:with:h2")))
        with self.assertRaisesRegex(bm.Fail, "generator keys with no item"):
            bm.build(p, strict=False)

    def test_a_withhold_row_needs_its_anchor(self):
        def m(rows):   # the live items.tsv has no WITHHOLD row since DECISION-20261206; plant one with no anchor
            r = next(r for r in rows if r["item_id"] == "literal:09")
            r["disposition"], r["withheld_text"] = "WITHHOLD", "-"
        with self.assertRaisesRegex(bm.Fail, "names no withheld anchor"):
            bm.build(self._items(m), strict=False)

    def test_an_unknown_disposition_refuses(self):
        def m(rows):
            rows[0]["disposition"] = "MAYBE"
        with self.assertRaisesRegex(bm.Fail, "disposition"):
            bm.build(self._items(m), strict=False)

    def test_a_pattern_matching_nothing_refuses(self):
        def m(rows):
            rows[0]["macros"] = "no-such-macro-anywhere"
        with self.assertRaisesRegex(bm.Fail, "matches nothing defined"):
            bm.build(self._items(m), strict=False)


class TestGroupsClosure(unittest.TestCase):
    """GROUPS["note"] / GROUPS["records"] equal the .tex input closure of main_note.tex / main_records.tex
    (check_frozen_numbers.input_closure: comments stripped, recursive, every input must exist), minus the files that
    print no prose of their own. The exclusions are listed here, and each must still be in a closure, so the list
    cannot rot into covering a file that left. A part wrapper is excluded only if its uncommented text is \\input lines
    alone. Added for the restructure PRs (#2 moves, #3/#4 cuts; laptop director's condition, 2026-12-07)."""
    NO_PROSE = {"preamble", "estimator_names", "records_entry_numbers", "values", "values_fived16", "values_inference",
                "values_landed"}
    DRIVER_NOT_LISTED = {"note": set(), "records": {"main_records"}}  # as GROUPS was built: main_note listed, main_records not
    WRAPPER = re.compile(r"part\d+_\w+")
    INPUT_ONLY = re.compile(r"\s*(\\input\{[^}]+\}\s*)*")

    def closure(self, driver):
        sys.path.insert(0, str(bm.AN))
        import check_frozen_numbers as cfn
        missing = []
        names = {p.stem for p in cfn.input_closure(bm.AN, driver, missing)}
        self.assertEqual(missing, [], f"{driver}: inputs that do not exist")
        return names

    def expected(self, group, driver):
        names = self.closure(driver)
        wrappers = set()
        for n in names:
            if self.WRAPPER.fullmatch(n):
                text = re.sub(r"(?<!\\)%.*", "", (bm.AN / f"{n}.tex").read_text(encoding="utf-8"))
                self.assertTrue(self.INPUT_ONLY.fullmatch(text), f"{n}.tex holds more than \\input lines")
                wrappers.add(n)
        return names - self.NO_PROSE - wrappers - self.DRIVER_NOT_LISTED[group]

    def test_the_exclusions_are_still_in_a_closure(self):
        both = self.closure("main_note") | self.closure("main_records")
        self.assertEqual(self.NO_PROSE - both, set())

    def test_note_group_is_the_note_closure(self):
        self.assertEqual(set(bm.GROUPS["note"]), self.expected("note", "main_note"))
        self.assertEqual(len(bm.GROUPS["note"]), len(set(bm.GROUPS["note"])), "a name listed twice")

    def test_records_group_is_the_records_closure(self):
        self.assertEqual(set(bm.GROUPS["records"]), self.expected("records", "main_records"))
        self.assertEqual(len(bm.GROUPS["records"]), len(set(bm.GROUPS["records"])), "a name listed twice")


if __name__ == "__main__":
    unittest.main(verbosity=2)
