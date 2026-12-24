"""Tests of class_verify_ms139.py. The runs are made by the wrapper's own finish_run (test_class_verify_roster139.FixtureB) and
packed into made-up fetches. RealFiles checks the committed files and the 12 real run records; it opens no result.

    python3 -B test_class_verify_ms139.py
"""
import base64
import contextlib
import copy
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
import class_verify_ms139 as m  # noqa: E402
import test_class_verify_roster139 as t  # noqa: E402

v, sha = m.v, m.sha
DATA, CLOSURE = "7" * 64, "8" * 64
NUWRO, CLOSED = "L-5D-PV_e_nuwro", "L-5D-PV_e_closure_nuwro"


def pin_of(stem):
    return CLOSURE if "closure" in stem else DATA


def head(path, raw, name=""):
    return f"== FILE {path}{name} sha256={sha(raw)} bytes={len(raw)}\n".encode()


class Fixture(t.FixtureB):
    """The class with each member's own validation, and its six repeats."""
    record_pins, repeat_changes, main_changes = {}, {}, {}

    def record(self, stem, *a, **fields):
        self.validation = self.record_pins.get(stem, pin_of(stem))
        return super().record(stem, *a, **fields)

    def __init__(self, d, **changes):
        self.record_pins = changes.get("record_pins", {})
        self.main_changes = changes.get("main_changes", {})
        super().__init__(d)
        self.reps = [self.witness(s, **changes.get("repeat_changes", {}).get(s, {})) for s in self.stems]

    def invocation(self, stem, k, attempt, **kw):
        if attempt.startswith("main/"):
            kw = {**kw, **self.main_changes.get(stem, {})}
        return super().invocation(stem, k, attempt, **kw)


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ms139-"))
        self.addCleanup(shutil.rmtree, self.d)
        self.n = 0
        self.pack = {}

    def make(self, **changes):
        self.f = f = Fixture(self.d, **changes)
        self.files = {p.relative_to(f.root).as_posix(): p.read_bytes() for p in sorted(f.root.rglob("*")) if p.is_file()}
        self.assertEqual(len(self.files), 60)
        self.table = {"attempts": [{"attempt": f"ms139_{k}", "product": f"{s}.npz", "cmd":
                                    ["run", "--expect-validation-sha256", pin_of(s), "--", "--out", "x"]}
                                   for k, s in enumerate(f.stems)]}
        self.listed = {**{p: (sha(b), len(b)) for p, b in self.files.items()}, "logs/login.log": ("a" * 64, 3)}
        self.printed = {p: b for p, b in self.files.items() if "/ensemble-union/RUN-" in p}
        self.products = {p: b for p, b in self.files.items() if p.startswith("main/") and p.count("/") == 2 and p.endswith(".npz")}
        self.repeat_sides = {p for p in self.files if p.startswith("repeat/") and p.endswith(".union.npz")}
        self.home = {p: b for p, b in self.files.items()
                     if p not in self.printed and p not in self.products and p not in self.repeat_sides}
        self.assertEqual((len(self.printed), len(self.products), len(self.repeat_sides), len(self.home)), (12, 6, 6, 36))
        self.end = "end=2026-12-20T11:50:52Z rc=0\n"

    def run_it(self, **patch):
        self.n += 1
        d = self.d / f"run{self.n}"
        d.mkdir()
        fetch = b"start\n" + b"".join(head("/x/", b, p) + b + b"\n" for p, b in self.printed.items())
        fetch += b"== MANIFEST (every file under PW except the deploy)\n"
        fetch += "".join(f"{s}\t{n}\t{p}\n" for p, (s, n) in self.listed.items()).encode() + self.end.encode()
        (d / "fetch").write_bytes(fetch)
        (d / "cmodel").write_bytes(b"".join(head("139 ", b, Path(p).name) + base64.encodebytes(b) + b"== END\n"
                                            for p, b in self.products.items()))
        (d / "table").write_text(json.dumps(self.table))
        self.copy = d / "copy"
        self.copy.mkdir()
        for p, b in self.home.items():
            (self.copy / p).parent.mkdir(parents=True, exist_ok=True)
            (self.copy / p).write_bytes(b)
        for change in self.pack.values():
            change(self.copy)
        self.root, self.out = d / "root", d / "out"
        pins = {"FETCH": d / "fetch", "CMODEL": d / "cmodel", "TABLE": d / "table", "ROSTER": self.f.roster139,
                "INPUTS": self.f.inputs_path}
        pins.update({k + "_SHA": sha(p.read_bytes()) for k, p in list(pins.items())})
        pins.update({"CODE": dict(self.f.code), **patch})
        so, se = io.StringIO(), io.StringIO()
        real = m.r139.check_free_b
        with mock.patch.multiple(m, **pins), mock.patch.object(m.r139, "TRACKED_REPO", self.f.repo), \
                mock.patch.multiple(v, ROSTER=self.f.roster, ROSTER_SHA=sha(self.f.roster.read_bytes())), \
                contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = m.main(["--copy", str(self.copy), "--root", str(self.root), "--out", str(self.out)])
        self.assertIs(m.r139.check_free_b, real, "the verifier's own check is put back")
        self.said, self.err = so.getvalue(), se.getvalue()
        p = self.out / "class-verify.json"
        self.report = json.loads(p.read_text()) if p.exists() else None
        return rc

    def refused(self, why, **patch):
        self.assertEqual(self.run_it(**patch), 2, self.said + self.err)
        self.assertIn(why, self.err)
        self.assertIsNone(self.report)
        self.assertEqual(self.said, "")

    def failed(self, member, why, only=True):
        self.assertEqual(self.run_it(), 3, self.said + self.err)
        self.assertIn("MS139 FAIL", self.said)
        both = {**self.report["failed"], **self.report["C-REPEAT"]["failed"]}
        self.assertIn(why, both[member])
        if only:
            self.assertEqual(self.report["C-COMPLETE"]["n_verified"], 6 - len(self.report["failed"]))


class Passes(Case):
    def test_six_members_and_six_repeats(self):
        self.make()
        self.assertEqual(self.run_it(), 0, self.said + self.err)
        self.assertEqual(self.said, "MS139 PASS: C-COMPLETE PASS 6/6, C-REPEAT PASS 6/6\n")
        r = self.report
        self.assertEqual((r["schema"], r["class"], r["kind"]), ("ensemble-class-verify/1", "model spread", "B"))
        self.assertEqual(r["validation_sha256"], {f"{s}.npz": pin_of(s) for s in self.f.stems})
        self.assertEqual(r["ms139"]["files"], 60)
        self.assertEqual(r["ms139"]["repeat_files_taken_from_the_main_run"], sorted(self.repeat_sides))
        self.assertEqual({w["member"] for w in r["repeats"]}, set(r["members"]))
        self.assertEqual({p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()},
                         self.files)
        self.assertEqual((self.out / "class-manifest.tsv").read_bytes(), self.f.manifest.read_bytes())

    def test_a_repeats_side_file_in_the_copy_is_used(self):
        self.make()
        p = sorted(self.repeat_sides)[0]
        self.home[p] = self.files[p]
        self.assertEqual(self.run_it(), 0, self.said + self.err)
        self.assertEqual(self.report["ms139"]["repeat_files_taken_from_the_main_run"], sorted(self.repeat_sides - {p}))


class Fails(Case):
    def test_a_data_member_run_against_the_closures_validation(self):
        self.make(record_pins={NUWRO: CLOSURE})
        self.failed(f"{NUWRO}.npz", "(C-SAMECODE)")
        self.assertEqual(list(self.report["failed"]), [f"{NUWRO}.npz"])

    def test_a_closure_member_run_against_the_data_validation(self):
        self.make(record_pins={CLOSED: DATA})
        self.failed(f"{CLOSED}.npz", "(C-SAMECODE)")
        self.assertEqual(list(self.report["failed"]), [f"{CLOSED}.npz"])

    def test_a_repeat_run_against_the_other_validation(self):
        real = Fixture.record

        def record(fx, stem, where, *a, **k):
            fx.record_pins = {CLOSED: DATA} if "/repeat/" in where else {}
            return real(fx, stem, where, *a, **k)

        with mock.patch.object(Fixture, "record", record):
            self.make()
        self.failed(f"{CLOSED}.npz@repeat/ms139_4", "(C-SAMECODE)")
        self.assertEqual((self.report["failed"], len(self.report["repeats"])), ({}, 5))

    def test_a_repeat_on_the_main_runs_node(self):
        self.make(repeat_changes={NUWRO: {"node": "nid00100"}})
        self.failed(f"{NUWRO}.npz@repeat/ms139_1", "node")

    def test_a_repeat_with_another_product(self):
        self.make(repeat_changes={NUWRO: {"product_meta": {"tag": "other"}}})
        p = f"repeat/ms139_1/ensemble-union/{NUWRO}.union.npz"      # its side file differs too, so the copy must hold it
        self.refused("the main run's side file is not the same file")
        self.home[p] = self.files[p]
        self.failed(f"{NUWRO}.npz@repeat/ms139_1", "not the member's bit for bit")
        self.assertEqual((self.report["failed"], len(self.report["repeats"])), ({}, 5))

    def test_another_code_set_than_the_pinned_one(self):
        self.make()
        self.assertEqual(self.run_it(CODE={**self.f.code, "ens_capture.py": "0" * 64}), 3, self.said + self.err)
        self.assertIn("not --expect-code-sha256's", self.said)

    def test_a_member_of_another_definition(self):
        self.make(main_changes={NUWRO: {"definition": "135"}})
        self.failed(f"{NUWRO}.npz", "definition is '135'")


class Refusals(Case):
    def setUp(self):
        super().setUp()
        self.make()

    def test_the_copy(self):
        p = sorted(self.home)[0]
        for why, change in (
                ("not one of the class's files", lambda c: (c / "extra.txt").write_text("x")),
                ("not the fetch's", lambda c: (c / p).write_bytes(b"x")),
                ("not a plain file", lambda c: (c / "link").symlink_to(c / p)),
                (f"{p} is in none of the sources", lambda c: (c / p).unlink())):
            with self.subTest(why):
                self.pack = {"change": change}
                self.refused(why)
                self.assertFalse(self.root.exists() or self.out.exists())

    def test_every_missing_source_file_is_named(self):
        for part, dic in (("a record", self.printed), ("a main product", self.products)):
            with self.subTest(part):
                p, raw = sorted(dic.items())[0]
                del dic[p]
                self.refused("not one")
                dic[p] = raw

    def test_a_repeats_product_comes_from_the_copy_only(self):
        p = next(p for p in sorted(self.home) if p.startswith("repeat/") and p.endswith(".npz"))
        del self.home[p]
        self.refused(f"{p} is in none of the sources")

    def test_a_printed_record_at_another_sha256_than_the_listing(self):
        p = sorted(self.printed)[0]
        self.printed[p] = self.printed[p] + b" "
        self.refused("not the listing's")

    def test_a_size_that_is_not_the_listings(self):
        p = sorted(self.home)[0]
        self.listed[p] = (self.listed[p][0], self.listed[p][1] + 1)
        self.refused("not the listing's")

    def test_a_repeats_side_file_that_is_not_the_main_runs(self):
        p = sorted(self.repeat_sides)[0]
        self.listed[p] = ("b" * 64, self.listed[p][1])
        self.refused("the main run's side file is not the same file")

    def test_neither_side_file(self):
        p = sorted(self.repeat_sides)[0].replace("repeat/", "main/")
        del self.home[p]
        self.refused(f"{p} is in none of the sources")

    def test_the_listing(self):
        listed = dict(self.listed)
        p = sorted(self.home)[0]
        for why, change in (("not the 5 files of one run", lambda x: x.pop(p)),
                            ("not the 5 files of one run", lambda x: x.update({f"{p.rsplit('/', 1)[0]}/more": ("c" * 64, 1)})),
                            ("not one new file", lambda x: x.update({"a b": ("c" * 64, 1)}))):
            with self.subTest(why):
                self.listed = dict(listed)
                change(self.listed)
                self.refused(why)
        self.listed = dict(listed)
        end = self.end
        self.end = "{}\t{}\t{}\n".format(*listed[p], p) + end
        self.refused("not one new file")
        self.end = "end=2026-12-20T11:50:52Z rc=3\n"
        self.refused("does not end with rc=0")

    def test_the_table(self):
        table = copy.deepcopy(self.table)
        for why, change in (
                ("6 attempts of 6 members", lambda a: a.pop()),
                ("6 attempts of 6 members", lambda a: a[1].update(product=a[0]["product"])),
                ("does not have one --expect-validation-sha256", lambda a: a[0]["cmd"].insert(0, "--expect-validation-sha256")),
                ("6 attempts of 6 members", lambda a: a.append({**a[0], "attempt": "ms139_6"})),
                ("ms139_4: its validation pin is not 64 hex", lambda a: a[4]["cmd"].__setitem__(2, "x"))):
            with self.subTest(why):
                self.table = copy.deepcopy(table)
                change(self.table["attempts"])
                self.refused(why)

    def test_each_committed_file_is_pinned(self):
        for k in ("FETCH", "CMODEL", "TABLE", "ROSTER", "INPUTS"):
            with self.subTest(k):
                self.refused("0" * 64, **{k + "_SHA": "0" * 64})

    def test_a_pass_with_fewer_repeats_or_other_members(self):
        real = m.r139.verify

        def fewer(a):
            r = real(a)
            r["C-REPEAT"]["witnesses"].pop()
            return r

        def other(a):
            r = real(a)
            r["members"].pop(f"{NUWRO}.npz")
            return r

        with mock.patch.object(m.r139, "verify", fewer):
            self.refused("C-REPEAT passed with 5 repeats")
        with mock.patch.object(m.r139, "verify", other):
            self.refused("other members than the table's")

    def test_an_existing_folder_is_never_written(self):
        for k in ("--root", "--out"):
            with self.subTest(k):
                old = self.d / f"old{k}"
                old.mkdir()
                args = {"--copy": self.d, "--root": self.d / "new1", "--out": self.d / "new2", k: old}
                se = io.StringIO()
                with contextlib.redirect_stderr(se):
                    self.assertEqual(m.main([str(x) for kv in args.items() for x in kv]), 2)
                self.assertIn("exists", se.getvalue())
                self.assertEqual(list(old.iterdir()), [])


class RealFiles(unittest.TestCase):
    """The committed files at their pins, and the run records the fetch prints. No product or side file is opened."""

    @classmethod
    def setUpClass(cls):
        cls.fetch = v.pinned(m.FETCH, m.FETCH_SHA, "the run's fetch")
        cls.table = m.table_rows(v.pinned(m.TABLE, m.TABLE_SHA, "the table"))
        cls.files = m.listing(cls.fetch)
        cls.members = m.r139.roster_rows_139(v.pinned(m.ROSTER, m.ROSTER_SHA, "the roster"), "139", m.CLASS)
        cls.entries = m.r139.common.input_manifest(v.pinned(m.INPUTS, m.INPUTS_SHA, "the inputs"), "139")

    def test_the_table_the_roster_and_the_listing_agree(self):
        self.assertEqual({x for x, _ in self.table.values()}, set(self.members))
        self.assertEqual(sorted(n for n, (_, p) in self.table.items() if p.startswith("d61aae83")),
                         ["ms139_closure_nuwro", "ms139_closure_tune_v1"])
        self.assertEqual(len({p for _, p in self.table.values()}), 2)
        n = sum(len(m.run_files(self.files, f"{w}/{a}", x)) for w in m.PASSES for a, (x, _) in self.table.items())
        self.assertEqual(n, 60)

    def test_the_twelve_real_records_pass_with_their_own_pin_only(self):
        import argparse
        pins = [p for _, p in self.table.values()]
        for w in m.PASSES:
            for a, (member, pin) in self.table.items():
                path = m.run_files(self.files, f"{w}/{a}", member)["record"]
                raw = m.c139.block(self.fetch, f"{w}/{a}", path[len(f"{w}/{a}/"):])
                self.assertEqual(sha(raw), self.files[path][0])
                run = json.loads(raw)
                self.assertEqual(run["code_sha256"], m.CODE)
                ns = argparse.Namespace(klass=m.CLASS, definition="139", expect_roster_sha256=m.ROSTER_SHA,
                                        expect_input_manifest_sha256=m.INPUTS_SHA, expect_validation_sha256=pin)
                m.r139.check_free_b(run, self.members[member], ns, self.entries)
                ns.expect_validation_sha256 = next(p for p in pins if p != pin)
                with self.assertRaisesRegex(v.Incomplete, "C-SAMECODE"):
                    m.r139.check_free_b(run, self.members[member], ns, self.entries)

    def test_the_code_pins_are_the_launchers(self):
        text = (m.MS / "login_ms.sh").read_text()
        for name, digest in m.CODE.items():
            self.assertRegex(text, rf"(?m)^{digest}  nd-unfolding/\S*{name}$")

    def test_the_main_products_fetch_is_at_its_pin(self):
        raw = v.pinned(m.CMODEL, m.CMODEL_SHA, "the main products' fetch")
        for a, (member, _) in self.table.items():
            digest = self.files[f"main/{a}/{member}"][0]
            self.assertEqual(raw.count(f"{member} sha256={digest} ".encode()), 1)


if __name__ == "__main__":
    unittest.main()
