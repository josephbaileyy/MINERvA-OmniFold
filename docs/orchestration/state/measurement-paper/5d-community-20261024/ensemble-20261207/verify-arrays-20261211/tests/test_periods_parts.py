#!/usr/bin/env python3
"""The run periods verified in parts (PERIODS-PARTS-1222; eav139, 2026-12-22): the committed part file, the names the
hook, the guard, the bound list and the login share, and the login's check, cut from the shipped login under bash.
The hook's own cases are PeriodsHook (arrays-a-20261210/tests/test_class_manifest_arrays_a.py) and the guard's
PartSandbox (test_verify_guard.py). Run: python3 -B tests/test_periods_parts.py [-v]"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts_verify import PKG, Shell  # noqa: E402
from test_scripts_second_reader import q  # noqa: E402

ENS = PKG.parent
REPO = ENS.parents[5]
LOGIN = (PKG / "login_verify.sh").read_text()
PART = PKG / "parts" / "periods139.json"
FETCH = ENS / "arrays-a-run-20261211" / "fetch-20261219T130251Z" / "s.out"      # periods139's production fetch
RERUN = PKG / "parts" / "periods139r.json"
SUBMIT = ENS / "arrays-a-run-20261211" / "periods139r-submit-20261222T215540Z" / "s.out.txt"      # periods139r's production submit


def module(path: Path):
    spec = importlib.util.spec_from_file_location("pp_" + path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sys.path.insert(0, str(ENS / "class-verifier-20261209"))
cv = module(ENS / "class-verifier-20261209" / "class_verify_roster139.py")
cm = module(ENS / "arrays-a-20261210" / "class_manifest_arrays_a.py")
vg = module(PKG / "verify_guard.py")
fp = module(PKG / "fill_verify_pins.py")


class ThePartFile(unittest.TestCase):
    """parts/periods139.json holds what the committed records say, and the class verifier accepts it."""

    def setUp(self):
        self.doc = cv.part_doc(PART.read_bytes())
        self.table = json.loads((ENS / "arrays-a-20261210" / "tables" / "arrays-a-periods139.json").read_bytes())
        self.roster = REPO / self.table["roster"]["path"]

    def test_the_verifier_reads_it_for_the_production_pw(self):
        members = cv.roster_rows_139(self.roster.read_bytes(), "139", "C_PL,5D")
        pw = re.search(r"^host=\S+ start=\S+ PW=(\S+)$", FETCH.read_text(), re.M)[1]
        a = argparse.Namespace(part=PART, expect_part_sha256=hashlib.sha256(PART.read_bytes()).hexdigest(),
                               klass="C_PL,5D", definition="139", root=pw,
                               expect_roster_sha256=hashlib.sha256(self.roster.read_bytes()).hexdigest())
        self.assertEqual(cv.read_part(a, members), self.doc)

    def test_it_names_the_three_centrals_and_no_replica(self):
        names = [m["name"] for m in self.table["members"]]
        centrals = sorted(f"{n}.npz" for n in names if not re.search(r"_b\d", n))
        self.assertEqual((len(names), self.doc["members"]), (33, centrals))
        self.assertEqual(centrals, ["5b_PA_b-_j-.npz", "5b_PB_b-_j-.npz", "5b_PC_b-_j-.npz"])

    def test_its_producer_is_the_tables(self):
        [val] = self.table["validations"].values()
        self.assertEqual(self.doc["validation"], {"done": val["done"], "sha256": val["sha256"]})
        self.assertEqual(self.doc["producer_code"], val["executed"])
        self.assertEqual(self.doc["producer_commit"], self.table["producer_commit"])
        for m in self.table["members"]:
            if f"{m['name']}.npz" in self.doc["members"]:
                self.assertEqual((m["producer_commit"], m["validation"]), (self.table["producer_commit"], "periodP"))


class TheRerunsPartFile(unittest.TestCase):
    """parts/periods139r.json, the same way: the 30 replicas of the rerun on its own validation, producer and code."""

    def setUp(self):
        self.doc = cv.part_doc(RERUN.read_bytes())
        self.table = json.loads((ENS / "arrays-a-20261210" / "tables" / "arrays-a-periods139r.json").read_bytes())
        self.roster = REPO / self.table["roster"]["path"]

    def test_the_verifier_reads_it_for_the_production_pw(self):
        members = cv.roster_rows_139(self.roster.read_bytes(), "139", "C_PL,5D")
        [pw] = set(re.findall(r"^SUBMITTED .*\bPW=(\S+)", SUBMIT.read_text(), re.M))
        a = argparse.Namespace(part=RERUN, expect_part_sha256=hashlib.sha256(RERUN.read_bytes()).hexdigest(),
                               klass="C_PL,5D", definition="139", root=pw,
                               expect_roster_sha256=hashlib.sha256(self.roster.read_bytes()).hexdigest())
        self.assertEqual(cv.read_part(a, members), self.doc)

    def test_it_names_the_tables_thirty_replicas(self):
        names = sorted(f"{m['name']}.npz" for m in self.table["members"])
        self.assertEqual((len(names), self.doc["members"]), (30, names))

    def test_the_two_parts_are_the_class_and_share_no_member(self):
        first = cv.part_doc(PART.read_bytes())
        self.assertEqual(set(first["members"]) & set(self.doc["members"]), set())
        self.assertEqual(set(first["members"]) | set(self.doc["members"]),
                         set(cv.roster_rows_139(self.roster.read_bytes(), "139", "C_PL,5D")))
        self.assertEqual(first["roster_sha256"], self.doc["roster_sha256"])
        for key in ("part", "pw", "validation", "producer_commit", "producer_code"):
            self.assertNotEqual(first[key], self.doc[key], key)

    def test_its_producer_is_the_tables(self):
        [val] = self.table["validations"].values()
        self.assertEqual(self.doc["validation"], {"done": val["done"], "sha256": val["sha256"]})
        self.assertEqual((self.doc["producer_code"], self.doc["producer_commit"]), (val["executed"], self.table["producer_commit"]))
        for m in self.table["members"]:
            self.assertEqual((m["producer_commit"], m["code_sha256"]), (self.doc["producer_commit"], self.doc["producer_code"]))


class OneSetOfNames(unittest.TestCase):
    def test_the_hook_and_the_guard_agree(self):
        self.assertEqual(cm.PART_CLASSES, vg.PART_CLASSES)
        self.assertEqual(cm.PART_SCHEMA, cv.PART_SCHEMA)
        self.assertEqual({c for c, k in cm.ROSTER_CLASSES.items() if k == "C_PL,5D"}, set(cm.PART_CLASSES))
        self.assertLessEqual(set(vg.PART_FILES), set(vg.PART_CLASSES))

    def test_every_part_file_is_committed_and_bound_under_its_class_name(self):
        bound = {f for f in fp.bound_files() if "/parts/" in f}
        self.assertEqual(vg.PART_FILES, {c: f"parts/{c}.json" for c in vg.PART_FILES})
        self.assertEqual(bound, {f"{fp.PKG}/{rel}" for rel in vg.PART_FILES.values()})
        self.assertEqual({p.name for p in (PKG / "parts").iterdir()}, {f"{c}.json" for c in vg.PART_FILES})

    def test_the_login_offers_no_run_period_class_without_a_part_file(self):
        offered = LOGIN.split('SUPPORTED="', 1)[1].split('"', 1)[0].split()
        self.assertEqual(set(offered) & set(cm.PART_CLASSES), set(vg.PART_FILES))


class TheLoginsCheck(Shell):
    FIRST, LAST = 'case "$CLS" in periods139|periods139r)', "esac\n"
    HERE = "docs/v"
    PWN = "ensemble-arraysa-periods139-20261219T061733Z"

    def check(self, cls="periods139", pwn=PWN, bound=("periods139",), part=None):
        i = LOGIN.index(self.FIRST)
        block = LOGIN[i:LOGIN.index(self.LAST, i) + len(self.LAST)]
        d = self.t / "W" / self.HERE / "parts"
        d.mkdir(parents=True, exist_ok=True)
        for c in ("periods139", "periods139r"):
            (d / f"{c}.json").write_bytes((PKG / "parts" / f"{c}.json").read_bytes() if part is None else part)
        (self.t / "bound.sha256").write_text("".join(f"{'a' * 64}  {self.HERE}/parts/{c}.json\n" for c in bound)
                                             + f"{'b' * 64}  {self.HERE}/verify_guard.py\n")
        return self.bash(f'stop() {{ echo "STOP $1"; exit 2; }}\nVDIR={q(str(self.t))}; W={q(str(self.t / "W"))}; '
                         f"HERE={self.HERE}; CLS={cls}; PWN={pwn}\n{block}echo PASSED\n")

    def test_the_centrals_pass_on_their_pw(self):
        self.assertEqual(self.check()[:2], (0, "PASSED\n"))

    def test_the_rerun_passes_on_its_own_pw_only(self):
        pw = json.loads(RERUN.read_bytes())["pw"]
        self.assertEqual(self.check("periods139r", pw, ("periods139", "periods139r"))[:2], (0, "PASSED\n"))
        rc, so, _ = self.check("periods139r", self.PWN, ("periods139", "periods139r"))
        self.assertEqual((rc, so), (2, f"STOP {self.HERE}/parts/periods139r.json is not the part file of {self.PWN}\n"))

    def test_the_check_runs_after_the_bound_files_are_verified_and_before_the_job(self):
        at = [LOGIN.index(x) for x in ('sha256sum -c "$VDIR/bound.sha256"', self.FIRST, "SB=(-A m3246_g")]
        self.assertEqual(at, sorted(at))

    def test_a_run_period_class_whose_part_is_not_bound_stops(self):
        for cls, bound in (("periods139", ()), ("periods139r", ("periods139",)), ("periods139", ("periods139r",))):
            with self.subTest(cls=cls, bound=bound):
                rc, so, _ = self.check(cls, bound=bound)
                self.assertEqual((rc, so), (2, f"STOP {cls} is verified only with its bound part file "
                                               f"{self.HERE}/parts/{cls}.json\n"))

    def test_another_pw_stops(self):
        """also when the name asked for is only the start of the file's"""
        for pwn in ("ensemble-arraysa-periods139-20261219T061734Z", self.PWN[:-1]):
            with self.subTest(pwn):
                rc, so, _ = self.check(pwn=pwn)
                self.assertEqual((rc, so), (2, f"STOP {self.HERE}/parts/periods139.json is not the part file of {pwn}\n"))

    def test_other_classes_need_no_part(self):
        for cls in ("seeds139", "setA139", "periods"):
            with self.subTest(cls):
                self.assertEqual(self.check(cls, bound=())[:2], (0, "PASSED\n"))


if __name__ == "__main__":
    unittest.main()
