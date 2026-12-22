"""Tests of class_join_roster139.py: the class verdict over parts verified in several PWs.

The two set A parts are REAL reports: class_verify_roster139.py run on two of its own test fixtures (whose records are
the refree leg's real run.json, see test_class_verify_roster139.py), then committed to one repository with their
rosters. The run-period parts are the same reports re-labelled. The real rosters of the four set A batches and of the
run periods are read from this checkout.

    python3 -B test_class_join_roster139.py
"""
import copy
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_class_verify_roster139 as t  # noqa: E402
import class_join_roster139 as j  # noqa: E402

r, sha = j.r, t.sha
KLASS = "C_stat set A"
PERIODS = "C_PL,5D"
ROSTERS = HERE.parent / "arrays-a-20261210" / "tables" / "rosters"
BATCHES = (("setA-139.tsv", 1, 50), ("setA-139-b2.tsv", 51, 690), ("setA-139-b3.tsv", 691, 1330),
           ("setA-139-b4.tsv", 1331, 2000))
PARTS = (("b1", ("data_b51_j151", "data_b52_j152", "data_b53_j153")), ("b2", ("data_b54_j154", "data_b55_j155")))
RULES = {KLASS: {"pairs": (51, 55), "one_code": True}}


def relabel(report, k):
    """A second fixture's identities start from the same synthetic products: make this report's its own."""
    for n, m in enumerate(report["members"].values()):
        m["product_identity_sha256"] = sha(f"{k}-{n}".encode())
    return report


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Both parts verified end to end, once."""
        cls.made = {}
        for k, (name, stems) in enumerate(PARTS):
            d = Path(tempfile.mkdtemp(prefix="classjoin-"))
            cls.addClassCleanup(shutil.rmtree, d)
            f = t.Fixture139(d, stems=stems)
            p, rep = f.run(repeats=f.write_repeats([f.witness(stems[0])]))
            assert p.returncode == 0, p.stdout + p.stderr
            cls.made[name] = (relabel(rep, k), f.roster_raw)

    def setUp(self):
        self.repo = Path(tempfile.mkdtemp(prefix="classjoin-repo-"))
        self.addCleanup(shutil.rmtree, self.repo)
        t.git(self.repo, "init", "-q")
        self.reports = {n: copy.deepcopy(rep) for n, (rep, _) in self.made.items()}
        self.rosters = {n: raw for n, (_, raw) in self.made.items()}
        self.partfiles = {}
        self.klass, self.rules, self.over = KLASS, RULES, {}
        for m in (mock.patch.object(r, "TRACKED_REPO", self.repo),):
            m.start()
            self.addCleanup(m.stop)

    def put(self, name, raw, add=True):
        (self.repo / name).write_bytes(raw)
        if add:
            t.git(self.repo, "add", name)
        return {"path": name, "sha256": sha(raw)}

    def spec(self, **over):
        parts = []
        for n, rep in self.reports.items():
            part = self.partfiles.get(n)
            parts.append({"name": n, "report": self.put(f"{n}.json", json.dumps(rep).encode()),
                          "roster": self.put(f"{n}.tsv", self.rosters[n]),
                          "part": None if part is None else self.put(f"{n}.part.json", json.dumps(part).encode())})
        return {"schema": j.SCHEMA, "class": self.klass, "definition": "139", "parts": parts, **over}

    def run_join(self, spec=None, add=True, digest=None):
        raw = json.dumps(self.spec() if spec is None else spec).encode()
        self.put("join.json", raw, add=add)
        out = self.repo / "verdict.json"
        out.unlink(missing_ok=True)
        so, se = io.StringIO(), io.StringIO()
        with mock.patch.object(j, "RULES", self.rules), contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = j.main(["--spec", str(self.repo / "join.json"), "--expect-spec-sha256", digest or sha(raw), "--out", str(out)])
        return rc, so.getvalue(), se.getvalue(), json.loads(out.read_text()) if out.exists() else None

    def incomplete(self, needle, n=None):
        rc, so, se, verdict = self.run_join()
        self.assertEqual(rc, 3, so + se)
        self.assertFalse(verdict["pass"])
        self.assertTrue(any(needle in p for p in verdict["problems"]), verdict["problems"])
        if n is not None:
            self.assertEqual(len(verdict["problems"]), n, verdict["problems"])
        self.assertIn("C-JOIN INCOMPLETE", so)

    def refused(self, needle, **kw):
        rc, so, se, verdict = self.run_join(**kw)
        self.assertEqual(rc, 2, so + se)
        self.assertIn(needle, se)
        self.assertIsNone(verdict)


class Passes(Base):
    def test_two_verified_parts_join_to_the_class(self):
        rc, so, se, verdict = self.run_join()
        self.assertEqual(rc, 0, so + se)
        self.assertEqual((verdict["pass"], verdict["n_expected"], verdict["n_members"], verdict["problems"]), (True, 5, 5, []))
        self.assertEqual([p["n_members"] for p in verdict["parts"]], [3, 2])
        self.assertEqual({p["validation_sha256"] for p in verdict["parts"]}, {t.REAL_RUN["validation"]["sha256"]})
        self.assertIn(f"validation {t.REAL_RUN['validation']['sha256']}, producer {verdict['parts'][0]['producer_commit']}", so)
        self.assertIn("C-JOIN PASS: C_stat set A at 139, 5 of 5 members in 2 part(s)", so)

    def test_the_verdict_is_never_overwritten(self):
        self.assertEqual(self.run_join()[0], 0)
        spec = self.repo / "join.json"
        with mock.patch.object(j, "RULES", self.rules), contextlib.redirect_stderr(io.StringIO()):
            rc = j.main(["--spec", str(spec), "--expect-spec-sha256", sha(spec.read_bytes()), "--out", str(self.repo / "verdict.json")])
        self.assertEqual(rc, 2)


class Problems(Base):
    def test_a_missing_member_is_incomplete(self):
        self.rules = {KLASS: {"pairs": (51, 56), "one_code": True}}
        self.incomplete("1 missing ['data_b56_j156.npz'], 0 extra", 1)

    def test_an_extra_member_is_incomplete(self):
        self.rules = {KLASS: {"pairs": (51, 54), "one_code": True}}
        self.incomplete("0 missing [], 1 extra ['data_b55_j155.npz']", 1)

    def test_a_member_in_two_parts(self):
        self.reports["b2"], self.rosters["b2"] = copy.deepcopy(self.reports["b1"]), self.rosters["b1"]
        for n, m in enumerate(self.reports["b2"]["members"].values()):
            m["product_identity_sha256"] = sha(f"other-{n}".encode())
        self.rules = {KLASS: {"pairs": (51, 53), "one_code": True}}
        self.incomplete("3 member(s) in more than one part", 1)

    def test_one_product_under_two_names(self):
        a = self.reports["b1"]["members"]["data_b51_j151.npz"]
        self.reports["b2"]["members"]["data_b54_j154.npz"]["product_identity_sha256"] = a["product_identity_sha256"]
        self.incomplete("1 product identit(ies) held by more than one member", 1)

    def other_code(self, rep):
        code = dict(next(iter(rep["producer_code"].values())))
        code[sorted(code)[0]] = "e" * 64
        rep["producer_code"] = {r.code_digest(code): code}
        for m in rep["members"].values():
            m["producer_code_sha256"] = r.code_digest(code)

    def test_set_a_needs_one_producer_code_set(self):
        self.other_code(self.reports["b2"])
        self.incomplete("2 values of producer_code_sha256", 1)

    def test_set_a_needs_one_wrapper_code_set(self):
        self.reports["b2"]["code_sha256"] = {"x.py": "e" * 64}
        self.incomplete("2 values of wrapper_code_sha256", 1)

    def test_a_class_without_the_one_code_rule_may_differ(self):
        self.other_code(self.reports["b2"])
        self.reports["b2"]["code_sha256"] = {"x.py": "e" * 64}
        self.rules = {KLASS: {"pairs": (51, 55), "one_code": False}}
        rc, so, se, verdict = self.run_join()
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(len({p["producer_code_sha256"] for p in verdict["parts"]}), 2)

    def test_parts_on_two_input_manifests(self):
        self.reports["b2"]["input_manifest_sha256"] = "e" * 64
        self.incomplete("2 values of input_manifest_sha256", 1)

    def test_parts_on_two_release_rosters(self):
        self.reports["b2"]["release_roster"]["sha256"] = "e" * 64
        self.incomplete("2 values of release_roster_sha256", 1)

    def test_an_unrecorded_input_manifest(self):
        for rep in self.reports.values():
            del rep["input_manifest_sha256"]
        self.incomplete("1 values of input_manifest_sha256, not one recorded value", 1)

    def test_each_report_field_that_makes_it_another_verdict(self):
        for key, bad in (("schema", "ensemble-class-verify/2"), ("class", "C_seed"), ("kind", "B"), ("mode", "release")):
            with self.subTest(key):
                self.reports["b2"] = dict(copy.deepcopy(self.made["b2"][0]), **{key: bad})
                self.incomplete(f"part b2: the report's {key} is {bad!r}")

    def test_a_part_that_did_not_pass(self):
        for key, needle in (("C-COMPLETE", "C-COMPLETE is False"), ("C-REPEAT", "C-REPEAT is False")):
            with self.subTest(key):
                self.reports["b2"] = copy.deepcopy(self.made["b2"][0])
                self.reports["b2"][key]["pass"] = False
                self.incomplete(needle)

    def test_a_part_that_lists_a_failure_beside_its_pass(self):
        for key, bad in (("missing", ["x.npz"]), ("failed", {"x.npz": "why"}), ("code_error", "two sets")):
            with self.subTest(key):
                self.reports["b2"] = dict(copy.deepcopy(self.made["b2"][0]), **{key: bad})
                self.incomplete("lists missing members, failed members or a code error")

    def test_a_member_dropped_from_a_report(self):
        del self.reports["b2"]["members"]["data_b55_j155.npz"]
        self.incomplete("part b2: the report's members are not the part's: 1 name(s) differ")

    def test_counts_that_are_not_the_members(self):
        self.reports["b2"]["C-COMPLETE"]["n_verified"] = 3
        self.incomplete("counts are not its members'")

    def test_a_member_with_another_roster_row(self):
        self.reports["b2"]["members"]["data_b55_j155.npz"]["roster_row"]["task_argv_sha256"] = "e" * 64
        self.incomplete("1 member(s) do not carry their roster row: ['data_b55_j155.npz']")

    def test_a_report_on_another_roster(self):
        self.reports["b2"]["roster"]["sha256"] = "e" * 64
        self.incomplete("the report's roster is not the part's roster")

    def test_one_part_on_two_of_anything(self):
        for key, bad, needle in (("validation_sha256", "e" * 64, "2 validations in the part"),
                                 ("producer_commit", "e" * 40, "2 producer commits in the part"),
                                 ("producer_code_sha256", "e" * 64, "2 producer code sets in the part")):
            with self.subTest(key):
                self.reports["b2"] = copy.deepcopy(self.made["b2"][0])
                self.reports["b2"]["members"]["data_b55_j155.npz"][key] = bad
                self.incomplete(needle)

    def test_a_member_without_its_binding(self):
        self.reports["b2"]["members"]["data_b55_j155.npz"]["validation_sha256"] = None
        self.incomplete("data_b55_j155.npz has no validation_sha256")

    def test_a_producer_commit_that_is_no_commit(self):
        for m in self.reports["b2"]["members"].values():
            m["producer_commit"] = "main"
        self.incomplete("the part's producer commit is not 40 hex")

    def test_a_code_set_not_at_its_digest(self):
        code = next(iter(self.reports["b2"]["producer_code"].values()))
        code[sorted(code)[0]] = "e" * 64
        self.incomplete("producer code sets are not at their digests")

    def test_a_code_set_no_member_has(self):
        code = {"x.py": "e" * 64}
        self.reports["b2"]["producer_code"][r.code_digest(code)] = code
        self.incomplete("producer code sets are not its members'")

    def test_no_uniform_wrapper_code(self):
        self.reports["b2"]["code_uniform"] = False
        self.incomplete("no uniform wrapper code set")


class PartFiles(Base):
    """A part file's report: b2 verified as a part of a roster that holds more rows."""

    def setUp(self):
        super().setUp()
        rep = self.reports["b2"]
        extra = "139\tC_stat set A\ts5p_numerics\tdata_b51_j151\t" + "a" * 64 + "\n"
        self.rosters["b2"] = self.rosters["b2"] + extra.encode()
        m = next(iter(rep["members"].values()))
        self.partfiles["b2"] = {"schema": r.PART_SCHEMA, "class": KLASS, "definition": "139",
                                "roster_sha256": sha(self.rosters["b2"]), "part": "late", "pw": "PW-late",
                                "members": sorted(rep["members"]), "validation": {"done": "v/d", "sha256": m["validation_sha256"]},
                                "producer_commit": m["producer_commit"],
                                "producer_code": next(iter(rep["producer_code"].values()))}
        rep["schema"] = r.PART_SCHEMA_REPORT
        rep["roster"]["sha256"] = sha(self.rosters["b2"])

    def bind(self):
        self.reports["b2"]["part"] = {"name": "late", "pw": "PW-late", "members": 2,
                                      "sha256": sha(json.dumps(self.partfiles["b2"]).encode())}

    def test_a_part_report_joins(self):
        self.bind()
        rc, so, se, _ = self.run_join()
        self.assertEqual(rc, 0, so + se)

    def test_a_part_report_without_its_part_file(self):
        self.bind()
        del self.partfiles["b2"]
        self.incomplete("the report's schema is 'ensemble-class-verify-part/1'")

    def test_a_part_block_under_the_class_schema(self):
        self.bind()
        del self.partfiles["b2"]
        self.reports["b2"]["schema"] = "ensemble-class-verify/1"
        self.incomplete("the report is a part's, and the spec names no part file")

    def test_a_report_of_another_part(self):
        for key, bad in (("name", "early"), ("pw", "PW-early"), ("sha256", "e" * 64)):
            with self.subTest(key):
                self.bind()
                self.reports["b2"]["part"][key] = bad
                self.incomplete("the report's part is not the spec's part file")

    def test_a_part_file_of_another_class_or_roster(self):
        for key, bad in (("class", "C_seed"), ("definition", "135"), ("roster_sha256", "e" * 64)):
            with self.subTest(key):
                good = self.partfiles["b2"]
                self.partfiles["b2"] = dict(good, **{key: bad})
                self.bind()
                self.incomplete(f"the part file's {key} is {bad!r}")
                self.partfiles["b2"] = good

    def test_a_part_file_naming_a_member_off_its_roster(self):
        self.partfiles["b2"]["members"] = sorted([*self.partfiles["b2"]["members"], "data_b99_j199.npz"])
        self.bind()
        self.incomplete("1 member(s) outside its roster")

    def test_a_report_whose_binding_is_not_the_part_files(self):
        for key, bad in (("validation", {"done": "v/d", "sha256": "e" * 64}), ("producer_commit", "e" * 40),
                         ("producer_code", {"x.py": "e" * 64})):
            with self.subTest(key):
                good = self.partfiles["b2"]
                self.partfiles["b2"] = dict(good, **{key: bad})
                self.bind()
                self.incomplete("validation, producer commit or code set is not the part file's")
                self.partfiles["b2"] = good


class RunPeriods(Base):
    """C_PL,5D as it will be joined, on the real roster and rule: the three centrals from periods139 and the thirty
    replicas from its fixed rerun, periods139r, each PW verified with its own part file. The reports are set A's b1
    report re-labelled, its member record copied under each name."""
    CENTRALS = ["5b_PA_b-_j-.npz", "5b_PB_b-_j-.npz", "5b_PC_b-_j-.npz"]

    def setUp(self):
        super().setUp()
        self.klass, self.rules = PERIODS, j.RULES
        self.raw = (ROSTERS / "periods-139.tsv").read_bytes()
        self.rows = r.roster_rows_139(self.raw, "139", PERIODS)
        self.base = self.reports["b1"]
        self.replicas = sorted(set(self.rows) - set(self.CENTRALS))
        self.parts(centrals=self.CENTRALS, rerun=self.replicas)

    def parts(self, **members):
        self.reports, self.rosters, self.partfiles = {}, {}, {}
        for name, names in members.items():
            rep = copy.deepcopy(self.base)
            m = next(iter(rep["members"].values()))
            self.rosters[name] = self.raw
            self.partfiles[name] = {"schema": r.PART_SCHEMA, "class": PERIODS, "definition": "139",
                                    "roster_sha256": sha(self.raw), "part": name, "pw": f"PW-{name}", "members": sorted(names),
                                    "validation": {"done": "v/d", "sha256": m["validation_sha256"]},
                                    "producer_commit": m["producer_commit"],
                                    "producer_code": next(iter(rep["producer_code"].values()))}
            rep.update({"schema": r.PART_SCHEMA_REPORT, "class": PERIODS})
            rep["roster"]["sha256"] = sha(self.raw)
            rep["members"] = {n: dict(copy.deepcopy(m), roster_row=self.rows[n], product_identity_sha256=sha(f"{name} {n}".encode()))
                              for n in sorted(names)}
            rep["C-COMPLETE"].update(n_expected=len(names), n_verified=len(names))
            rep["part"] = {"name": name, "pw": f"PW-{name}", "members": len(names),
                           "sha256": sha(json.dumps(self.partfiles[name]).encode())}
            self.reports[name] = rep

    def test_the_three_centrals_and_the_thirty_replicas_are_the_class(self):
        self.assertEqual((len(self.rows), len(self.replicas)), (33, 30))
        rc, so, se, verdict = self.run_join()
        self.assertEqual(rc, 0, so + se)
        self.assertEqual((verdict["pass"], verdict["n_expected"], verdict["n_members"]), (True, 33, 33))

    def test_the_rerun_alone_is_refused(self):
        self.parts(rerun=self.replicas)
        self.refused("the join spec's parts are not two or more")

    def test_the_thirty_replicas_lack_exactly_the_three_centrals(self):
        self.parts(rerun=self.replicas[:15], rerun2=self.replicas[15:])
        self.incomplete(f"the union is not the class: 3 missing {self.CENTRALS}, 0 extra []", n=1)

    def test_no_other_member_may_be_missing(self):
        for gone in (self.replicas[0], self.replicas[-1]):
            with self.subTest(gone):
                self.parts(centrals=self.CENTRALS, rerun=[n for n in self.replicas if n != gone])
                self.incomplete(f"the union is not the class: 1 missing ['{gone}'], 0 extra []", n=1)

    def test_a_central_or_a_replica_in_both_parts(self):
        for c, extra in (([*self.CENTRALS], [self.CENTRALS[0]]), ([*self.CENTRALS, self.replicas[0]], [])):
            with self.subTest(centrals=len(c)):
                self.parts(centrals=c, rerun=[*self.replicas, *extra])
                self.incomplete("1 member(s) in more than one part")

    def test_the_reruns_report_is_never_the_classs(self):
        """Offered beside the centrals as a whole class's report, with no part file, under either schema."""
        for schema, why in ((r.PART_SCHEMA_REPORT, "the report's schema is 'ensemble-class-verify-part/1'"),
                            ("ensemble-class-verify/1", "the report is a part's, and the spec names no part file")):
            with self.subTest(schema):
                self.parts(centrals=self.CENTRALS, rerun=self.replicas)
                self.reports["rerun"]["schema"] = schema
                del self.partfiles["rerun"]
                self.incomplete(why)

    def test_a_rerun_that_ended_incomplete(self):
        rep = self.reports["rerun"]
        gone = self.replicas[0]
        del rep["members"][gone]
        rep["missing"] = [gone]
        rep["C-COMPLETE"].update({"pass": False, "n_verified": 29, "n_missing": 1})
        self.incomplete("C-COMPLETE is False and C-REPEAT is True: both must pass")


class Refusals(Base):
    def test_a_spec_not_at_its_pin(self):
        self.refused("the join spec", digest="e" * 64)

    def test_an_untracked_spec(self):
        self.refused("C-PINS", add=False)

    def test_an_untracked_report(self):
        spec = self.spec()
        t.git(self.repo, "rm", "-q", "--cached", "b2.json")
        self.refused("part b2's report", spec=spec)

    def test_a_report_not_at_its_pin(self):
        spec = self.spec()
        spec["parts"][1]["report"]["sha256"] = "e" * 64
        self.refused("part b2's report", spec=spec)

    def test_a_path_out_of_the_checkout(self):
        for bad in ("/etc/passwd", "../x.json", "./b2.json"):
            with self.subTest(bad):
                spec = self.spec()
                spec["parts"][1]["report"]["path"] = bad
                self.refused("is not a plain path", spec=spec)

    def test_a_reference_with_another_key(self):
        spec = self.spec()
        spec["parts"][1]["roster"]["note"] = "x"
        self.refused("is not {path, sha256}", spec=spec)

    def test_the_spec_form(self):
        good = self.spec()
        for bad, needle in ((dict(good, schema="x"), "exactly the keys"), (dict(good, note="x"), "exactly the keys"),
                            (dict(good, definition="135"), "definition is '135'"),
                            (dict(good, **{"class": "universes"}), "no join rule for class 'universes'"),
                            (dict(good, parts=good["parts"][:1]), "two or more"),
                            (dict(good, parts=[good["parts"][0], dict(good["parts"][1], n=1)]), "two or more"),
                            (dict(good, parts=[good["parts"][0], dict(good["parts"][1], name="b1")]), "distinct plain names"),
                            (dict(good, parts=[good["parts"][0], dict(good["parts"][1], name="b/2")]), "distinct plain names")):
            with self.subTest(needle):
                self.refused(needle, spec=bad)

    def test_a_roster_rule_refuses_another_roster(self):
        self.rules = {KLASS: {"roster": sha(self.rosters["b1"]), "one_code": True}}
        self.refused("must all use the roster")


class RealRosters(unittest.TestCase):
    """The rules against the committed rosters: what the four batches and the run periods must add up to."""

    def test_the_four_batches_are_the_2000_replicas_once_each(self):
        want, seen = j.expected_members(KLASS, {}), []
        for name, lo, hi in BATCHES:
            rows = r.roster_rows_139((ROSTERS / name).read_bytes(), "139", KLASS)
            self.assertEqual(set(rows), {f"data_b{b}_j{b + 100}.npz" for b in range(lo, hi + 1)}, name)
            seen += rows
        self.assertEqual((len(seen), len(set(seen)), set(seen) == want), (2000, 2000, True))

    def test_the_periods_rule_is_the_committed_roster(self):
        raw = (ROSTERS / "periods-139.tsv").read_bytes()
        self.assertEqual(sha(raw), j.PERIODS_ROSTER_SHA)
        self.assertEqual(len(j.expected_members(PERIODS, {sha(raw): raw})), 33)

    def test_the_rules(self):
        self.assertEqual(j.RULES, {KLASS: {"pairs": (1, 2000), "one_code": True},
                                   PERIODS: {"roster": j.PERIODS_ROSTER_SHA, "one_code": False}})


if __name__ == "__main__":
    unittest.main()
