#!/usr/bin/env python3
"""Tests of make_samecode.py on the committed receipt and map; each fault changes one record.

    python3 -B test_make_samecode.py
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_samecode as ms  # noqa: E402

BLOB = ms.RECEIPT.read_bytes()
RECS = ms.records(BLOB)
#: the director's C2 on #2452: exactly these four, nothing else
FOUR = {("s5p_nullexp", "null"), ("s5n_pseudo", "pseudo"), ("pvl_unfold", "closure"), ("s5p_nullexp", "expectation")}


class TheMap(unittest.TestCase):
    def test_the_committed_map_holds_exactly_the_four_pairs(self):
        doc = json.loads(ms.MAP.read_text())
        self.assertEqual({(w, r) for w, roles in doc.items() for r in roles}, FOUR)

    def test_the_committed_map_and_its_pin_are_what_the_records_give(self):
        self.assertEqual(ms.main(["--check"]), 0)

    def test_each_entry_is_the_code_set_of_both_of_its_records(self):
        doc = json.loads(ms.MAP.read_text())
        self.assertEqual(len(RECS), 8)
        for p, r in RECS:
            self.assertEqual(doc[r["writer"]][r["role"]], r["code_sha256"], p)


class Refusals(unittest.TestCase):
    def refused(self, text, edit):
        recs = copy.deepcopy(RECS)
        edit(recs)
        with self.assertRaises(ms.Refused) as c:
            ms.samecode(recs)
        self.assertIn(text, str(c.exception))

    def test_a_receipt_the_pass_rule_refuses_gives_no_map(self):
        with self.assertRaises(Exception) as c:
            ms.records(BLOB.replace(b'"verdict": "PASS"', b'"verdict": "FAIL"'))
        self.assertNotIsInstance(c.exception, ms.Refused)        # the pass rule's own refusal, before any map

    def test_the_writer_and_role_are_the_records_own(self):
        recs = copy.deepcopy(RECS)
        old = (recs[0][1]["writer"], recs[0][1]["role"])
        for _, r in recs:
            if (r["writer"], r["role"]) == old:
                r["writer"], r["role"] = "w_other", "r_other"
        got = {(w, r) for w, roles in ms.samecode(recs).items() for r in roles}
        self.assertEqual(got, FOUR - {old} | {("w_other", "r_other")})

    def test_a_record_that_did_not_pass(self):
        self.refused("verdict FAIL", lambda x: x[0][1].update(verdict="FAIL"))

    def test_an_empty_code_set(self):
        self.refused("0 code files", lambda x: x[0][1].update(code_sha256={}))

    def test_passes_with_different_code(self):
        self.refused("their code sets differ", lambda x: x[0][1]["code_sha256"].update({"ens_capture.py": "0" * 64}))

    def test_a_missing_pass(self):
        self.refused("passes", lambda x: x.pop(0))

    def test_two_records_of_one_pair_in_a_pass(self):
        self.refused("two records", lambda x: x.append(x[0]))

    def test_a_fifth_pair(self):
        def edit(recs):
            for p in ms.PASSES:
                recs.append((p, {**recs[0][1], "role": "another"}))
        self.refused("5 (writer, role) pairs, not 4", edit)

    def test_a_missing_pair(self):
        def edit(recs):
            pair = (recs[0][1]["writer"], recs[0][1]["role"])
            recs[:] = [x for x in recs if (x[1]["writer"], x[1]["role"]) != pair]
        self.refused("3 (writer, role) pairs, not 4", edit)


if __name__ == "__main__":
    unittest.main()
