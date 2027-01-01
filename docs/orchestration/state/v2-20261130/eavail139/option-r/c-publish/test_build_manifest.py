#!/usr/bin/env python3
"""Tests for build_manifest.py: the pattern expansion, the exactly-once anchors, the section-5 prefixes, the coverage
and refusal rules, that the committed manifest is a fresh build (--check), and that GROUPS is the input
closure of the two drivers."""
import contextlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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


class TestNoteValues(TestBuild):
    """values_note.tex, the note's own values (2026-12-23): how it is read, who owns its values, and the disposition VERSION-2."""
    test_the_committed_manifest_is_a_fresh_build = test_section5_prefixes_are_unique = None      # once, in TestBuild
    test_a_missing_generator_key_refuses = test_a_withhold_row_needs_its_anchor = None
    test_an_unknown_disposition_refuses = test_a_pattern_matching_nothing_refuses = None

    def refuses(self, words, change=lambda d, rows: None, **patches):
        def m(rows):
            change({r["item_id"]: r for r in rows}, rows)
        new = {k: (lambda v=v: v) for k, v in patches.items()}
        with mock.patch.multiple(bm, **new) if new else contextlib.nullcontext():      # patch.multiple refuses an empty set
            with self.assertRaisesRegex(bm.Fail, words):
                bm.build(self._items(m), strict=True)

    def test_parse(self):
        good = "% c\n\\makeatletter\n\\@namedef{fv@a}{1 $x_{i}$}\n\\@namedef{fv@b-c}{}\n\\makeatother\n"
        self.assertEqual(bm.parse_note_values(good), {"a": "1 $x_{i}$", "b-c": ""})
        for extra in ("\\@namedef{fv@a}{2}", "\\@namedef{lr@z}{2}", "\\newcommand{\\z}{2}", "\\@namedef{fv@z}{\\fvval{a}}", "text"):
            with self.assertRaises(bm.Fail, msg=extra):
                bm.parse_note_values(good + extra + "\n")
        with self.assertRaises(bm.Fail):
            bm.parse_note_values("% nothing\n")

    def test_only_the_note_reads_it_and_last(self):
        main = r"\input{values} \input{values_fived16} \input{values_note} \input{sec_intro}"
        good = {"main_note.tex": main, "main_records.tex": r"\input{values_fived16}", "main_primer.tex": r"\input{values}", "sec_intro.tex": "x"}
        self.assertIsNone(bm.reading_problem(good))
        for f, t in (("main_note.tex", r"\input{values_note} \input{values_fived16}"), ("main_note.tex", r"\input{values}"),
                     ("main_note.tex", main + r"\input{values_note}"), ("main_records.tex", r"\input{values_note}"),
                     ("main_primer.tex", r"\input{values} \input{values_note}"), ("sec_intro.tex", r"\input{values_fived16}")):
            self.assertIsNotNone(bm.reading_problem({**good, f: t}), (f, t))

    def test_each_use_goes_to_the_file_it_prints(self):
        out, _ = bm.build(HERE / "items.tsv", strict=True)
        rows = [dict(zip(bm.OUT_COLS, l.split("\t"))) for l in out.splitlines()[1:]]
        note = {f"{n}.tex" for n in bm.GROUPS["note"]}
        both = set(bm.note_values()) & bm.defined()
        self.assertIn("f-R00", both)
        for r in rows:
            files = {s.split(":", 1)[0] for s in r["note_sites"].split(" ; ")} - {"-"}
            if r["item_id"].startswith("note:"):
                self.assertLessEqual(files, note, r["item_id"])
        old = next(r for r in rows if r["item_id"] == "fived16:with:g")
        self.assertNotIn(r"\fvval{f-R00}", " ".join(s for s in old["note_sites"].split(" ; ") if s.split(":", 1)[0] in note))
        self.assertIn("f-R00", old["macros"].split())

    def test_a_new_value_refuses(self):
        self.refuses("belongs to 0 note: items", note_values={**bm.note_values(), "vp-med-new": "1.0"})

    def test_a_value_of_two_items_refuses(self):
        self.refuses("belongs to 2 note: items", lambda d, rows: d["note:v2:q3"].update(macros=d["note:v2:q3"]["macros"] + " vp-int"))

    def test_the_text_decides_the_disposition(self):
        self.refuses("its text makes it LABEL-135", lambda d, rows: d["note:135:2p2h"].update(disposition="VERSION-2"))
        self.refuses("its text makes it VERSION-2", lambda d, rows: d["note:v2:q3"].update(disposition="LABEL-135"))

    def test_version_2_is_for_the_note_only(self):
        self.refuses("VERSION-2 is only for", lambda d, rows: d["fived16:with:g"].update(disposition="VERSION-2"))
        self.refuses("VERSION-2 is only for", lambda d, rows: d["literal:47"].update(disposition="VERSION-2"))     # it has sites in the records
        self.refuses("has no file filter", lambda d, rows: d["note:v2:q3"].update(files="records"))
        self.refuses("has no file filter", lambda d, rows: d["note:v2:q3"].update(disposition="UNAFFECTED"))

    def test_an_unknown_printed_macro_refuses(self):
        src = bm.sources()
        src["sec5_xsec.tex"] += r" \fvval{vp-no-such-value}"
        self.refuses("printed note macros owned by no item", sources=src)

    def test_an_owner_in_the_records_does_not_count_in_the_note(self):
        self.refuses("printed note macros owned by no item", lambda d, rows: d["fived16:with:h2"].update(files="records"))

    def test_an_anchor_found_twice_or_not_at_all_refuses(self):
        for change in (lambda t: t + " at most 0.04 of", lambda t: t.replace("at most 0.04 of", "at most 0.05 of")):
            src = bm.sources()
            src["appD_reproducibility.tex"] = change(src["appD_reproducibility.tex"])
            self.refuses("literal anchor 'at most 0.04 of' occurs", sources=src)

    def test_strict_refuses_an_unresolved_row(self):
        self.refuses("disposition 'UNRESOLVED'", lambda d, rows: d["literal:47"].update(disposition="UNRESOLVED"))


class TestGroupsClosure(unittest.TestCase):
    """GROUPS["note"] / GROUPS["records"] equal the .tex input closure of main_note.tex / main_records.tex
    (check_frozen_numbers.input_closure: comments stripped, recursive, every input must exist), minus the files that
    print no prose of their own. The exclusions are listed here, and each must still be in a closure, so the list
    cannot rot into covering a file that left. A part wrapper is excluded only if its uncommented text is \\input lines
    alone. Both drivers are listed: main_records.tex prints its own title, introduction, section headings and
    results-index text, as main_note.tex does. Added for the restructure PRs (#2 moves, #3/#4 cuts; laptop director's
    condition, 2026-12-07)."""
    NO_PROSE = {"preamble", "estimator_names", "records_entry_numbers", "values", "values_fived16", "values_inference",
                "values_landed", "values_note"}
    WRAPPER = re.compile(r"part\d+_\w+")
    INPUT_ONLY = re.compile(r"\s*(\\input\{[^}]+\}\s*)*")

    def closure(self, driver):
        sys.path.insert(0, str(bm.AN))
        import check_frozen_numbers as cfn
        missing = []
        names = {p.stem for p in cfn.input_closure(bm.AN, driver, missing)}
        self.assertEqual(missing, [], f"{driver}: inputs that do not exist")
        return names

    def expected(self, driver):
        names = self.closure(driver)
        wrappers = set()
        for n in names:
            if self.WRAPPER.fullmatch(n):
                text = re.sub(r"(?<!\\)%.*", "", (bm.AN / f"{n}.tex").read_text(encoding="utf-8"))
                self.assertTrue(self.INPUT_ONLY.fullmatch(text), f"{n}.tex holds more than \\input lines")
                wrappers.add(n)
        return names - self.NO_PROSE - wrappers

    def test_the_exclusions_are_still_in_a_closure(self):
        both = self.closure("main_note") | self.closure("main_records")
        self.assertEqual(self.NO_PROSE - both, set())

    def test_note_group_is_the_note_closure(self):
        self.assertEqual(set(bm.GROUPS["note"]), self.expected("main_note"))
        self.assertEqual(len(bm.GROUPS["note"]), len(set(bm.GROUPS["note"])), "a name listed twice")

    def test_records_group_is_the_records_closure(self):
        self.assertEqual(set(bm.GROUPS["records"]), self.expected("main_records"))
        self.assertEqual(len(bm.GROUPS["records"]), len(set(bm.GROUPS["records"])), "a name listed twice")


if __name__ == "__main__":
    unittest.main(verbosity=2)
