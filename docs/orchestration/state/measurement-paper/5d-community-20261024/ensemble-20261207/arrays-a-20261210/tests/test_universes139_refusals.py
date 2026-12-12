#!/usr/bin/env python3
"""Adversarial tests of the DEF 139 production mode (class universes139), beyond tests/test_universes139.py
(ibu-chi's: plan, identity, roster, inputs, validations, anchors, and one refusal each). Local; no NERSC.
Run: python3 -B tests/test_universes139_refusals.py

(a) check_table_139: each check, on the committed table with ONE edit (the committed table passes: the control);
(b) census_139: the preflight/debug re-hash (a symlink or FIFO read, a pin off) and the later passes' comparison with
    the preflight census (a size or mtime change, a file swapped for a symlink, a census missing or adding a path, a
    pin that differs); the debug pass hashes only its own members' reads;
(c) member_checks: run.json's reads must EQUAL the table's (a changed digest, a read missing);
(d) the first pass: a failing anchor makes the pass rc 3 with pass_all false (afterok then blocks main); a passing one
    rc 0; a class without anchors runs none.
"""
import copy
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PKG_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG_DIR))
import run_arrays_a as ra  # noqa: E402

CLS = "universes139"
TOP = PKG_DIR.parents[6]
TABLE = json.loads((PKG_DIR / "tables" / f"arrays-a-{CLS}.json").read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def opt_set(cmd, name, value):
    cmd[cmd.index(name) + 1] = value


class CheckTable139(unittest.TestCase):
    def refuses(self, edit):
        t = copy.deepcopy(TABLE)
        edit(t)
        with self.assertRaises(ra.Refused):
            ra.check_table(t, CLS, TOP)

    def test_the_committed_table_passes(self):
        self.assertEqual(len(ra.check_table(copy.deepcopy(TABLE), CLS, TOP)), ra.CLASSES[CLS]["n_members"])

    def test_roster_row_edits_refuse(self):
        def rename(t):
            t["members"][5]["name"] = t["members"][5]["name"] + "x"
        def duplicate(t):
            t["members"][6] = copy.deepcopy(t["members"][7])
        def drop(t):
            t["members"].pop()
        def extra(t):
            t["members"].append(copy.deepcopy(t["members"][0]) | {"name": "S1_Extra_0"})
        for edit in (rename, duplicate, drop, extra):
            with self.subTest(edit.__name__):
                self.refuses(edit)

    def test_a_swapped_validation_refuses(self):
        m = TABLE["members"][0]
        other = next(k for k in TABLE["validations"] if k != m["validation"])
        # the member's validation key moved (cmd unchanged), and the cmd's validation moved (key unchanged)
        self.refuses(lambda t: t["members"][0].update(validation=other))
        self.refuses(lambda t: opt_set(t["members"][0]["cmd"], "--expect-validation-sha256",
                                       TABLE["validations"][other]["sha256"]))

    def test_cmd_option_edits_refuse(self):
        cases = {
            "an extra --reference": lambda t: t["members"][2]["cmd"].extend(["--reference", "x.npz"]),
            "a --relocation": lambda t: t["members"][2]["cmd"].extend(["--relocation", "x"]),
            "a --read-pins": lambda t: t["members"][2]["cmd"].extend(["--read-pins", "x"]),
            "--reference-free twice": lambda t: t["members"][2]["cmd"].append("--reference-free"),
            "no --reference-free": lambda t: t["members"][2]["cmd"].remove("--reference-free"),
            "--definition twice": lambda t: t["members"][2]["cmd"].extend(["--definition", "139"]),
            "--definition 135": lambda t: opt_set(t["members"][2]["cmd"], "--definition", "135"),
            "another input manifest sha": lambda t: opt_set(t["members"][2]["cmd"], "--expect-input-manifest-sha256", "0" * 64),
            "another roster sha": lambda t: opt_set(t["members"][2]["cmd"], "--expect-roster-sha256", "0" * 64),
            "a cmd token not a string": lambda t: t["members"][2]["cmd"].append(5),
        }
        for what, edit in cases.items():
            with self.subTest(what):
                self.refuses(edit)

    def test_member_field_edits_refuse(self):
        def code_off(t):
            m = t["members"][3]
            k = next(iter(m["code_sha256"]))
            m["code_sha256"] = {**m["code_sha256"], k: "0" * 64}
        def argv_off(t):
            m = t["members"][3]
            k = next(k for k in m["inputs_sha256"] if k.endswith("argv.json"))
            m["inputs_sha256"] = {**m["inputs_sha256"], k: "0" * 64}
        def read_relative(t):
            m = t["members"][3]
            p, d = next(iter(m["reads"].items()))
            m["reads"] = {**{q: e for q, e in m["reads"].items() if q != p}, p.lstrip("/"): d}
        def read_pin_not_hex(t):
            m = t["members"][3]
            p = next(iter(m["reads"]))
            m["reads"] = {**m["reads"], p: "Z" * 64}
        def no_reads(t):
            t["members"][3]["reads"] = {}
        def producer_off(t):
            t["members"][3]["producer_commit"] = "0" * 40
        def writer_off(t):
            t["members"][3]["writer"] = "s5p_numerics"
        for edit in (code_off, argv_off, read_relative, read_pin_not_hex, no_reads, producer_off, writer_off):
            with self.subTest(edit.__name__):
                self.refuses(edit)

    def test_anchors_off_the_roster_refuse(self):
        def sha_off(t):
            t["anchors"]["members"][0]["reference_sha256"] = "0" * 64
        def six(t):
            t["anchors"]["members"].pop()
        def not_pscratch(t):
            a = t["anchors"]["members"][1]
            a["reference"] = "/tmp/" + Path(a["reference"]).name
            opt_set(a["cmd"], "--reference", a["reference"])
        def other_name(t):
            a = t["anchors"]["members"][1]
            a["reference"] = str(Path(a["reference"]).with_name("S1_Other_0.npz"))
            opt_set(a["cmd"], "--reference", a["reference"])
        def reference_free(t):
            t["anchors"]["members"][2]["cmd"].append("--reference-free")
        def cmd_ref_off(t):
            opt_set(t["anchors"]["members"][2]["cmd"], "--expect-reference-sha256", "0" * 64)
        def anchor_dup(t):
            t["anchors"]["members"][3] = copy.deepcopy(t["anchors"]["members"][4])
        def roster_sha_off(t):
            t["anchors"]["roster"]["sha256"] = "0" * 64
        for edit in (sha_off, six, not_pscratch, other_name, reference_free, cmd_ref_off, anchor_dup, roster_sha_off):
            with self.subTest(edit.__name__):
                self.refuses(edit)

    def test_the_table_header_refuses(self):
        cases = {
            "def 135": lambda t: t["definition"].update({"def": "135"}),
            "class universes": lambda t: t.update({"class": "universes"}),
            "producer not 40-hex": lambda t: t.update(producer_commit="abc"),
            "table step path": lambda t: t["table"].update(path="tables/x.npz"),
        }
        for what, edit in cases.items():
            with self.subTest(what):
                self.refuses(edit)


class Census139(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name).resolve()
        self.pw = self.d / "pw"
        (self.pw / "preflight").mkdir(parents=True)
        self.files = {}
        for i in range(3):
            p = self.d / f"r{i}.npy"
            p.write_bytes(b"read%d" % i)
            self.files[str(p)] = sha(p.read_bytes())
        names = list(ra.DEBUG_MEMBERS[CLS])
        paths = list(self.files)
        root = ["w", "--input-root", str(self.d)]          # census_roots (read 1 of universes139): a real directory
        self.members = [{"name": names[0], "reads": {paths[0]: self.files[paths[0]]}, "cmd": root},
                        {"name": "S1_NotDebug_0", "reads": {paths[1]: self.files[paths[1]], paths[2]: self.files[paths[2]]},
                         "cmd": root}]

    def tearDown(self):
        self.tmp.cleanup()

    def a(self, which):
        return SimpleNamespace(which=which, cls=CLS, pw=self.pw)

    def preflight(self):
        cen = ra.census_139(self.a("preflight"), self.members, [])
        (self.pw / "preflight" / "preflight.json").write_text(json.dumps({"input_census": cen}))
        return cen

    def test_preflight_records_every_read_and_a_later_pass_accepts_it(self):
        cen = self.preflight()
        self.assertEqual(set(cen), set(self.files))
        self.assertEqual(ra.census_139(self.a("main"), self.members, []), cen)

    def test_a_symlink_or_fifo_read_refuses_at_the_preflight(self):
        p = list(self.files)[1]
        os.rename(p, p + ".real")
        os.symlink(p + ".real", p)
        with self.assertRaises((ra.Refused, OSError)):
            ra.census_139(self.a("preflight"), self.members, [])
        os.remove(p)
        os.mkfifo(p)
        with self.assertRaises(ra.Refused):
            ra.census_139(self.a("preflight"), self.members, [])

    def test_a_later_pass_refuses_a_changed_file(self):
        p = list(self.files)[2]
        cases = {
            "size": lambda: Path(p).write_bytes(b"read2-longer"),
            "mtime": lambda: os.utime(p, ns=(1, 1)),
            "symlink to identical bytes": lambda: (os.rename(p, p + ".real"), os.symlink(p + ".real", p)),
        }
        for what, change in cases.items():
            with self.subTest(what):
                for q in list(self.pw.glob("preflight/*")):
                    q.unlink()
                if os.path.islink(p):
                    os.remove(p)
                    os.rename(p + ".real", p)
                Path(p).write_bytes(b"read2")
                self.preflight()
                change()
                with self.assertRaises(ra.Refused):
                    ra.census_139(self.a("main"), self.members, [])

    def test_a_census_missing_or_adding_a_path_or_off_its_pin_refuses(self):
        cen = self.preflight()
        p = list(self.files)[0]
        for what, doc in (("missing", {k: v for k, v in cen.items() if k != p}),
                          ("extra", {**cen, "/x/extra.npy": cen[p]}),
                          ("pin off", {**cen, p: {**cen[p], "sha256": "0" * 64}})):
            with self.subTest(what):
                (self.pw / "preflight" / "preflight.json").write_text(json.dumps({"input_census": doc}))
                with self.assertRaises(ra.Refused):
                    ra.census_139(self.a("repeat"), self.members, [])

    def test_the_debug_pass_hashes_only_its_own_members_reads(self):
        broken = list(self.files)[2]                         # a non-debug member's read, off its pin
        Path(broken).write_bytes(b"changed")
        cen = ra.census_139(self.a("debug"), self.members, [])
        self.assertEqual(set(cen), {list(self.files)[0]})
        with self.assertRaises(ra.Refused):
            ra.census_139(self.a("preflight"), self.members, [])


class MemberReads(unittest.TestCase):
    """run.json's reads must EQUAL the member's (ibu-chi's test covers an extra pin; here a changed and a missing one)"""

    def world(self, reads):
        m = TABLE["members"][0]
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        out = Path(d)
        files = {f"product/{m['name']}.npz": b"p", "product/ensemble-columns/c.npz": b"c",
                 "product/ensemble-union/u.npz": b"u", "run.json": json.dumps({"verdict": "PASS", "reads": reads}).encode()}
        for rel, data in files.items():
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            (out / rel).write_bytes(data)
        prods = {k: sha(v) for k, v in files.items()}
        sums = "".join(f"{prods[k]}  {k}\n" for k in sorted(prods)).encode()
        (out / "SHA256SUMS").write_bytes(sums)
        (out / ra.DONE_MARKER).write_text(json.dumps({"schema": ra.DONE_SCHEMA, "verdict": "PASS", "products": prods,
                                                     "sha256sums_sha256": sha(sums)}))
        return ra.member_checks(m, out)

    def test_the_tables_reads_pass_and_any_difference_fails(self):
        reads = dict(TABLE["members"][0]["reads"])
        self.assertTrue(self.world(reads)["pass"])
        p = next(iter(reads))
        for what, r in (("a changed digest", {**reads, p: "0" * 64}),
                        ("a read missing", {k: v for k, v in reads.items() if k != p}),
                        ("reads absent", None)):
            with self.subTest(what):
                res = self.world(r)
                self.assertFalse(res["reads"])
                self.assertFalse(res["pass"])


class FirstPassAnchors(unittest.TestCase):
    """main() on the first pass: the table step, then the anchors; their verdict is the pass's (rc 3 on a fail)."""

    def run_first(self, anchors, anchors_ok):
        d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        a = SimpleNamespace(which="first", pw=d, cls=CLS, task=None)
        g = {"anchors": anchors, "plan": {"n_members": 175, "n_tasks": 11, "members_per_task": 16,
                                          "held_node_h": 20.0}, "n_reads": 0}
        calls = []

        def run_members(g_, a_, root, members, table_path, record):
            calls.append([m["name"] for m in members])
            return anchors_ok
        with mock.patch.object(ra, "parse", lambda argv: a), mock.patch.object(ra, "mode_guard", lambda a: None), \
                mock.patch.object(ra, "gates", lambda a: g), mock.patch.object(ra, "base_record", lambda g, a: {}), \
                mock.patch.object(ra, "first_table", lambda a, g, r: d / "table"), \
                mock.patch.object(ra, "table_step", lambda g, a, root, r: d / "first" / "table" / "t.npz"), \
                mock.patch.object(ra, "run_members", run_members):
            rc = ra.main([])
        rec = json.loads((d / "first" / "arrays-run.json").read_text())
        return rc, rec, calls

    def test_a_failing_anchor_fails_the_first_pass(self):
        anchors = [{"name": m["name"]} for m in TABLE["anchors"]["members"]]
        rc, rec, calls = self.run_first(anchors, False)
        self.assertEqual(rc, 3)
        self.assertIs(rec["pass_all"], False)
        self.assertEqual(rec["anchors"], [m["name"] for m in anchors])
        self.assertEqual(calls, [[m["name"] for m in anchors]])

    def test_passing_anchors_pass_it(self):
        anchors = [{"name": m["name"]} for m in TABLE["anchors"]["members"]]
        rc, rec, _ = self.run_first(anchors, True)
        self.assertEqual((rc, rec["pass_all"]), (0, True))

    def test_a_class_without_anchors_runs_none(self):
        rc, rec, calls = self.run_first([], False)
        self.assertEqual((rc, rec["pass_all"], calls), (0, True, []))
        self.assertNotIn("anchors", rec)


if __name__ == "__main__":
    unittest.main()
