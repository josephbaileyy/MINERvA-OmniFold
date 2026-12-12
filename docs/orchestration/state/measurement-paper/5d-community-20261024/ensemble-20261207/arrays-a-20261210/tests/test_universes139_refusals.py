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
    def refuses(self, edit, says=None):
        """check_table refuses the edited table; with ``says``, by THAT check's message (a weaker check that lets the
        edit through to a later refusal must not pass the test)."""
        t = copy.deepcopy(TABLE)
        edit(t)
        with self.assertRaises(ra.Refused) as cm:
            ra.check_table(t, CLS, TOP)
        if says is not None:
            self.assertIn(says, str(cm.exception))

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
                self.refuses(edit, "reads is not a map of absolute paths" if edit.__name__.startswith(("read", "no_reads"))
                             else None)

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
        def sha_off_consistently(t):
            """the anchor's reference digest AND its cmd's pin moved together: only the anchor roster refuses"""
            a = t["anchors"]["members"][0]
            a["reference_sha256"] = "0" * 64
            opt_set(a["cmd"], "--expect-reference-sha256", "0" * 64)
        for edit in (sha_off, six, not_pscratch, other_name, reference_free, cmd_ref_off, anchor_dup, roster_sha_off,
                     sha_off_consistently):
            with self.subTest(edit.__name__):
                self.refuses(edit, {"six": "the table's anchors are not",
                                    "sha_off_consistently": "the anchors are not the anchor roster's U-A products"}
                             .get(edit.__name__))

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


def roots_of(cmd):
    return [cmd[i + 1] for i, t in enumerate(cmd) if t == "--input-root"]


def set_roots(m, roots):
    """The member's --input-root pairs replaced by one pair per root (at the first pair's place)."""
    cmd = m["cmd"]
    i = cmd.index("--input-root")
    rest = [t for k, t in enumerate(cmd) if k >= i and not (t == "--input-root" or (k > 0 and cmd[k - 1] == "--input-root"))]
    m["cmd"] = cmd[:i] + [x for r in roots for x in ("--input-root", r)] + rest


def set_table_roots(t, roots):
    cmd = t["table"]["cmd"]
    kept = [x for k, x in enumerate(cmd) if not (x == "--input-root" or (k and cmd[k - 1] == "--input-root"))]
    t["table"]["cmd"] = kept + [x for q in roots for x in ("--input-root", q)]


def roots_everywhere(roots):
    """the table's input_roots, every member's --input-root values and the table step's, all set to ``roots``"""
    def edit(t):
        t["input_roots"] = list(roots)
        for m in t["members"]:
            set_roots(m, roots)
        set_table_roots(t, roots)
    return edit


class Read1Refusals(unittest.TestCase):
    """(e) read 1 of universes139's refusals (ibu-chi 8ec41bf1), each on the committed table with ONE edit: the
    validations set and its fields, the input roots, the reads against the argv's pins and the roots, the cmd's
    --input-root values, a reference-free member's reference fields, an anchor's three inputs; census_roots; the
    argv shape."""

    refuses = CheckTable139.refuses

    def test_the_validations_set_and_fields_refuse(self):
        def field(k, v):
            """the plain validation's field AND every plain member's copy of it (cmd pin or code set), so only the
            validations check can refuse"""
            def edit(t):
                t["validations"]["plain"][k] = copy.deepcopy(v)
                for m in t["members"]:
                    if m["validation"] == "plain":
                        if k == "done":
                            opt_set(m["cmd"], "--validation", v)
                        elif k == "sha256":
                            opt_set(m["cmd"], "--expect-validation-sha256", v)
                        else:
                            m["code_sha256"] = copy.deepcopy(v)
            return edit
        pv = TABLE["validations"]["plain"]
        ex = dict(pv["executed"])
        ex[next(iter(ex))] = "q" * 64
        cases = {
            "an extra shape": lambda t: t["validations"].update(other=copy.deepcopy(t["validations"]["plain"])),
            "a done not under /pscratch": field("done", "/global/x/ensemble_data.done"),
            "a done not the done marker": field("done", pv["done"].replace("ensemble_data.done", "ensemble_data.json")),
            "a sha not hex": field("sha256", "z" * 64),
            "no executed set": field("executed", {}),
            "executed not a map": field("executed", ["a" * 64]),
            "an executed digest not hex": field("executed", ex),
        }
        for what, edit in cases.items():
            with self.subTest(what):
                self.refuses(edit, "the table's validations are not exactly")
        # the helper re-pins consistently: the same values everywhere pass
        t = copy.deepcopy(TABLE)
        for k in ("done", "sha256", "executed"):
            field(k, pv[k])(t)
        self.assertEqual(len(ra.check_table(t, CLS, TOP)), 175)

    def test_the_input_roots_refuse(self):
        everywhere = roots_everywhere
        r = TABLE["input_roots"]
        says = "input_roots are not a list of /pscratch directories"
        cases = {
            "no roots": (everywhere([]), says),
            "roots not a list": (lambda t: t.update(input_roots=r[0]), says),
            "a root not under /pscratch": (everywhere(["/global" + r[0][len("/pscratch"):], *r[1:]]), says),
            "/pscratch itself (covers every read)": (everywhere(["/pscratch"]), says),
            "a root ending in /": (everywhere([r[0] + "/", *r[1:]]), says),
            "a root not a string": (lambda t: t.update(input_roots=[5, *r[1:]]), says),
            "roots no read lies under": (everywhere(["/pscratch/sd/j/josephrb/elsewhere"]),
                                         "a read is not a file under the table's input roots"),
        }
        for what, (edit, msg) in cases.items():
            with self.subTest(what):
                self.refuses(edit, msg)
        # the same roots, re-written everywhere, pass (the helper is not what refuses)
        self.assertEqual(len(ra.check_table(everywhere(list(r))(t := copy.deepcopy(TABLE)) or t, CLS, TOP)), 175)

    def test_one_members_input_roots_off_the_tables_refuse(self):
        r = TABLE["input_roots"]
        cases = {"one root dropped": r[:-1], "one root extra": [*r, r[0] + "/x"], "the order swapped": r[::-1],
                 "one root another dir": [r[0] + "x", *r[1:]]}
        for what, roots in cases.items():
            with self.subTest(what):
                self.refuses(lambda t: set_roots(t["members"][7], roots),
                             "its --input-root values are not the table's input_roots")

    def test_a_read_off_the_roots_or_a_root_itself_refuses(self):
        def move_extra(t):
            m = t["members"][4]
            argv_pins = {option_once(m["producer_argv"], k) for k in ("--npz", "--bkg")}
            p = next(p for p in m["reads"] if p not in argv_pins)
            m["reads"] = {**{q: d for q, d in m["reads"].items() if q != p},
                          "/pscratch/sd/j/josephrb/elsewhere/" + Path(p).name: m["reads"][p]}
        def a_root_as_read(t):
            m = t["members"][4]
            m["reads"] = {**m["reads"], t["input_roots"][0]: "a" * 64}
        def a_root_as_read_under_another(t):
            """roots nested: the read IS a root and lies under another (only `p in roots` refuses it)"""
            outer = t["input_roots"][0]
            roots_everywhere([*t["input_roots"], outer + "/bank_v2"])(t)
            m = t["members"][4]
            m["reads"] = {**m["reads"], outer + "/bank_v2": "a" * 64}
        def a_read_beside_a_root(t):
            """a read in a sibling directory whose name starts with a root's (only the "/" after the root refuses)"""
            m = t["members"][4]
            argv_pins = {option_once(m["producer_argv"], k) for k in ("--npz", "--bkg")}
            p = next(p for p in m["reads"] if p not in argv_pins)
            m["reads"] = {**{q: d for q, d in m["reads"].items() if q != p},
                          t["input_roots"][0] + "x/" + Path(p).name: m["reads"][p]}
        for edit in (move_extra, a_root_as_read, a_root_as_read_under_another, a_read_beside_a_root):
            with self.subTest(edit.__name__):
                self.refuses(edit, "a read is not a file under the table's input roots")
        t = copy.deepcopy(TABLE)                                        # nested roots alone pass
        roots_everywhere([*t["input_roots"], t["input_roots"][0] + "/bank_v2"])(t)
        self.assertEqual(len(ra.check_table(t, CLS, TOP)), 175)

    def test_the_reads_must_hold_the_argvs_pins(self):
        def pin_off(k):
            def edit(t):
                m = t["members"][9]
                p = option_once(m["producer_argv"], k)
                m["reads"] = {**m["reads"], p: "a" * 64}
            return edit
        def npz_dropped(t):
            m = t["members"][9]
            p = option_once(m["producer_argv"], "--npz")
            m["reads"] = {q: d for q, d in m["reads"].items() if q != p}
        for what, edit in (("--npz pin off", pin_off("--npz")), ("--bkg pin off", pin_off("--bkg")),
                           ("--npz dropped", npz_dropped)):
            with self.subTest(what):
                self.refuses(edit, "its reads do not hold its argv's")

    def test_a_member_with_reference_fields_refuses(self):
        self.refuses(lambda t: t["members"][11].update(reference_sha256="a" * 64))
        self.refuses(lambda t: t["members"][11].update(reference="/pscratch/x.npz"))

    def test_an_anchor_without_three_inputs_refuses(self):
        def two(t):
            a = t["anchors"]["members"][2]
            a["inputs_sha256"] = dict(list(a["inputs_sha256"].items())[:2])
        def four(t):
            a = t["anchors"]["members"][2]
            a["inputs_sha256"] = {**a["inputs_sha256"], "x/y.json": "a" * 64}
        def a_list(t):
            a = t["anchors"]["members"][2]
            a["inputs_sha256"] = list(a["inputs_sha256"].values())
        for edit in (two, four, a_list):
            with self.subTest(edit.__name__):
                self.refuses(edit)

    def test_the_argv_shape(self):
        self.assertEqual(ra.SHAPES_139, ("flux", "detector", "plain"))
        cases = {("--universes", "Flux:3"): "flux", ("--universes", "Flux:3", "--weights-dir", "/w"): "flux",
                 ("--universes", "GENIE:1", "--weights-dir", "/w"): "detector", ("--weights-dir", "/w"): "detector",
                 ("--universes", "GENIE:Flux:1"): "plain", ("--universes", "flux:1"): "plain", (): "plain"}
        for argv, want in cases.items():
            with self.subTest(argv=argv):
                self.assertEqual(ra.shape_139(list(argv)), want)
        got = {ra.shape_139(json.loads((TOP / opt_rel(m)).read_bytes())) for m in TABLE["members"]}
        self.assertEqual(got, set(ra.SHAPES_139))

    def test_census_roots(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            (d / "real").mkdir()
            (d / "f").write_bytes(b"x")
            (d / "alias").symlink_to(d / "real")
            def member(*roots):
                return {"name": "S1_X_0", "cmd": ["w", *[x for r in roots for x in ("--input-root", str(r))]]}
            self.assertEqual(ra.census_roots([member(d / "real")], [member(d / "real", d / "real")]), [str(d / "real")])
            self.assertEqual(ra.census_roots([], []), [])
            cases = {"missing": d / "missing", "under a file (ENOTDIR)": d / "f" / "sub", "a file": d / "f",
                     "a symlink to a dir": d / "alias", "under a symlink": f"{d}/alias/.",
                     "a trailing slash": f"{d}/real/", "a dot segment": f"{d}/real/../real"}
            for what, root in cases.items():
                for side in ("member", "anchor"):
                    with self.subTest(what, side=side):
                        ms, an = ([member(root)], []) if side == "member" else ([member(d / "real")], [member(root)])
                        with self.assertRaises(ra.Refused):
                            ra.census_roots(ms, an)
            # the census itself runs census_roots first: a bad root refuses before a byte is hashed
            a = SimpleNamespace(which="preflight", cls=CLS, pw=d)
            (d / "real" / "x.npy").write_bytes(b"abc")
            m = {"name": "S1_X_0", "reads": {str(d / "real" / "x.npy"): sha(b"abc")},
                 "cmd": ["w", "--input-root", str(d / "f")]}
            with mock.patch.object(ra, "hash_plain", side_effect=AssertionError("hashed")):
                with self.assertRaises(ra.Refused):
                    ra.census_139(a, [m], [])


class Read2Refusals(unittest.TestCase):
    """(f) read 2 of universes139's refusals (ibu-chi eb0b9dd4), beyond test_universes139.Driver's: producer_option
    inside check_table_139 (either form, a pin missing, given twice), the argv read's OSError, plain_committed's
    non-regular leaf and unsafe paths, an anchor's inputs (the roster's digest, a cmd naming one file twice),
    validation_chains' fields and the preflight-only call, the debug pass's census_roots subset, and the census's
    OSError branches."""

    refuses = CheckTable139.refuses

    def with_argv(self, k, edit, table_edit=None):
        """check_table_139 on the committed table, member k's committed argv bytes edited as plain_committed returns
        them (the pin check already passed on the real bytes)."""
        real, name = ra.plain_committed, TABLE["members"][k]["name"]

        def fake(w, rel, d, what):
            raw = real(w, rel, d, what)
            if what.startswith(name + "'"):
                argv = json.loads(raw)
                edit(argv)
                return json.dumps(argv).encode()
            return raw
        t = copy.deepcopy(TABLE)
        if table_edit:
            table_edit(t)
        with mock.patch.object(ra, "plain_committed", fake):
            return ra.check_table(t, CLS, TOP)

    def test_producer_options_inside_check_table(self):
        def eq_form(opt):
            def edit(argv):
                i = argv.index(opt)
                argv[i:i + 2] = [f"{opt}={argv[i + 1]}"]
            return edit
        for opt in ("--npz", "--expect-npz-sha256", "--bkg", "--expect-bkg-sha256"):
            with self.subTest(form=opt):
                self.assertEqual(len(self.with_argv(9, eq_form(opt))), 175)
        def drop(opt):
            def edit(argv):
                i = argv.index(opt)
                del argv[i:i + 2]
            return edit
        def twice(opt):
            def edit(argv):
                argv += [f"{opt}={argv[argv.index(opt) + 1]}"]
            return edit
        def last_no_value(argv):
            i = argv.index("--bkg")
            v = argv[i + 1]
            del argv[i:i + 2]
            argv.append("--bkg")
        def drop_both(argv):
            drop("--bkg")(argv)
            drop("--expect-bkg-sha256")(argv)
        cases = {"no --bkg and no pin": drop_both,
                 "no --bkg": drop("--bkg"), "no --npz": drop("--npz"), "no --expect-bkg-sha256": drop("--expect-bkg-sha256"),
                 "--npz twice (=form)": twice("--npz"), "--expect-npz-sha256 twice": twice("--expect-npz-sha256"),
                 "--bkg with no value": last_no_value}
        for what, edit in cases.items():
            with self.subTest(what):
                with self.assertRaises(ra.Refused):
                    self.with_argv(9, edit)

    def test_an_unreadable_argv_refuses_not_raises(self):
        for err in (FileNotFoundError(2, "gone"), PermissionError(13, "denied"), IsADirectoryError(21, "dir")):
            with self.subTest(err=type(err).__name__), mock.patch.object(ra, "plain_committed", side_effect=err):
                with self.assertRaises(ra.Refused):
                    ra.check_table(copy.deepcopy(TABLE), CLS, TOP)

    def test_plain_committed_refuses_a_non_regular_leaf_and_unsafe_paths(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(os.path.realpath(d))
            (w / "real" / "sub").mkdir(parents=True)
            (w / "real" / "sub" / "a.json").write_bytes(b"[1]")
            self.assertEqual(ra.plain_committed(w, "real/sub/a.json", sha(b"[1]"), "t"), b"[1]")
            os.mkfifo(w / "real" / "fifo.json")
            (w / "real" / "dir.json").mkdir()
            (w / "file").write_bytes(b"x")
            (w / "deep").mkdir()
            (w / "deep" / "alias").symlink_to(w / "real" / "sub")
            for rel in ("real/fifo.json", "real/dir.json", "/etc/hosts", "../x", "real/../real/sub/a.json", "",
                        "file/a.json", "deep/alias/a.json"):
                with self.subTest(rel=rel):
                    with self.assertRaises((ra.Refused, OSError)) as cm:
                        ra.plain_committed(w, rel, sha(b"[1]"), "t")
                    if rel in ("real/fifo.json", "/etc/hosts", "../x", "real/../real/sub/a.json", ""):
                        self.assertIsInstance(cm.exception, ra.Refused, rel)
            # cases a weaker check would PASS: the digest matches what an unchecked read returns
            os.link(w / "real/sub/a.json", w / "real/hard.json")         # read 3: one link only
            for rel, digest in (("real/fifo.json", sha(b"")), (str(w / "real/sub/a.json"), sha(b"[1]")),
                                ("real/../real/sub/a.json", sha(b"[1]")), ("real/hard.json", sha(b"[1]"))):
                with self.subTest(rel=rel, digest="matching"), self.assertRaises(ra.Refused):
                    ra.plain_committed(w, rel, digest, "t")

    def test_an_anchors_inputs_must_pin_the_roster_and_name_three_files(self):
        def roster_digest_off(t):
            a, rp = t["anchors"]["members"][1], t["anchors"]["roster"]["path"]
            a["inputs_sha256"] = {**a["inputs_sha256"], rp: "0" * 64}
        def read_pins_is_the_argv(t):
            """the cmd names the argv twice: two named files, two inputs (only len(named) == 3 refuses)"""
            a = t["anchors"]["members"][1]
            argv = ra.option_once(a["cmd"], "--argv-json")
            rpins = ra.option_once(a["cmd"], "--read-pins")
            opt_set(a["cmd"], "--read-pins", argv)
            a["inputs_sha256"] = {k: v for k, v in a["inputs_sha256"].items() if k != rpins[4:]}
        def no_argv_json(t):
            a = t["anchors"]["members"][1]
            i = a["cmd"].index("--argv-json")
            del a["cmd"][i:i + 2]
        for edit in (roster_digest_off, read_pins_is_the_argv, no_argv_json):
            with self.subTest(edit.__name__):
                self.refuses(edit)

    def chain(self, d, marker=None, sums=b"sums\n", run=b'{"verdict": "PASS"}'):
        (d / "SHA256SUMS").write_bytes(sums) if sums is not None else None
        (d / "run.json").write_bytes(run) if run is not None else None
        m = {"sha256sums_sha256": sha(b"sums\n"), "products": {"run.json": sha(b'{"verdict": "PASS"}')}}
        raw = marker if isinstance(marker, bytes) else json.dumps(m if marker is None else marker).encode()
        (d / "ensemble_data.done").write_bytes(raw)
        return {"plain": {"done": str(d / "ensemble_data.done"), "sha256": sha(raw)}}

    def test_validation_chains(self):
        good = {"sha256sums_sha256": sha(b"sums\n"), "products": {"run.json": sha(b'{"verdict": "PASS"}')}}
        cases = {
            "the sums differ": dict(sums=b"other\n"),
            "no SHA256SUMS": dict(sums=None),
            "no run.json": dict(run=None),
            "a marker naming other sums": dict(marker={**good, "sha256sums_sha256": "0" * 64}),
            "a marker with no sums field": dict(marker={"products": good["products"]}),
            "a marker naming another run.json": dict(marker={**good, "products": {"run.json": "0" * 64}}),
            "a marker with no products": dict(marker={"sha256sums_sha256": good["sha256sums_sha256"]}),
            "a marker not an object": dict(marker=[good]),
            "a marker not JSON": dict(marker=b"{not json"),
        }
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            ra.validation_chains(self.chain(d))
            ra.validation_chains(None)
            for what, kw in cases.items():
                with self.subTest(what):
                    for f in ("SHA256SUMS", "run.json"):
                        (d / f).unlink(missing_ok=True)
                    with self.assertRaises(ra.Refused):
                        ra.validation_chains(self.chain(d, **kw))
            with self.subTest("a symlinked run.json"):
                vals = self.chain(d)
                (d / "run.json").rename(d / "real.json")
                (d / "run.json").symlink_to(d / "real.json")
                with self.assertRaises(ra.Refused):
                    ra.validation_chains(vals)

    def census_world(self, d, root_for_other=None):
        (d / "in").mkdir(exist_ok=True)
        names = ra.DEBUG_MEMBERS[CLS]
        members = []
        for i, n in enumerate([names[0], "S1_Other_0"]):
            f = d / "in" / f"{i}.npy"
            f.write_bytes(bytes([i]))
            root = d / "in" if i == 0 or root_for_other is None else root_for_other
            members.append({"name": n, "reads": {str(f): sha(bytes([i]))}, "cmd": ["w", "--input-root", str(root)]})
        return members

    def test_the_debug_pass_checks_only_its_own_members_roots(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            members = self.census_world(d, root_for_other=d / "missing")
            dbg = SimpleNamespace(which="debug", cls=CLS, pw=d)
            self.assertEqual(set(ra.census_139(dbg, members, [])), {str(d / "in" / "0.npy")})
            with self.assertRaises(ra.Refused):                       # the preflight checks every root
                ra.census_139(SimpleNamespace(which="preflight", cls=CLS, pw=d), members, [])
            members[0]["cmd"][-1] = str(d / "missing")                # a debug member's bad root still refuses
            with self.assertRaises(ra.Refused):
                ra.census_139(dbg, members, [])

    def test_only_the_preflight_checks_the_validation_chains(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            members = self.census_world(d)
            (d / "v").mkdir()
            vals = self.chain(d / "v", marker={"sha256sums_sha256": "0" * 64, "products": {}})
            with self.assertRaises(ra.Refused):
                ra.census_139(SimpleNamespace(which="preflight", cls=CLS, pw=d), members, [], vals)
            with mock.patch.object(ra, "validation_chains", side_effect=AssertionError("debug ran the chains")):
                ra.census_139(SimpleNamespace(which="debug", cls=CLS, pw=d), members, [], None)

    def test_the_census_turns_an_os_error_into_a_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            members = self.census_world(d)
            pre = SimpleNamespace(which="preflight", cls=CLS, pw=d)
            cen = ra.census_139(pre, members, [])
            (d / "preflight").mkdir()
            (d / "preflight" / "preflight.json").write_text(json.dumps({"input_census": cen}))
            (d / "in" / "1.npy").unlink()                              # gone after the preflight: lstat raises
            with self.assertRaises(ra.Refused):
                ra.census_139(SimpleNamespace(which="main", cls=CLS, pw=d), members, [])
            with self.assertRaises(ra.Refused):                        # gone at the preflight: open raises
                ra.census_139(pre, members, [])
            with mock.patch.object(ra, "hash_plain", side_effect=PermissionError(13, "denied")):
                with self.assertRaises(ra.Refused):
                    ra.census_139(pre, self.census_world(d), [])


class Read3Refusals(unittest.TestCase):
    """(g) read 3 of universes139 (ibu-chi 9dd3e9bc): producer_option's empty and flag values, the table step's
    --input-root values, validation_chains' canonical marker path and marker pin, read_at's changed-while-read
    check, and the chains running only after every census path re-hashed."""

    refuses = CheckTable139.refuses

    def test_producer_option_refuses_an_empty_or_flag_value(self):
        self.assertEqual(ra.producer_option(["--npz", "/a"], "--npz"), "/a")
        self.assertEqual(ra.producer_option(["--npz=/a"], "--npz"), "/a")
        self.assertEqual(ra.producer_option(["--npz=--odd"], "--npz"), "--odd")     # an = value is whole
        self.assertIsNone(ra.producer_option(["--npzx", "/a"], "--npz"))
        for bad in (["--npz="], ["--npz", ""], ["--npz", "--bkg", "/b"], ["--npz"], ["--npz", "/a", "--npz", "/a"]):
            with self.subTest(bad=bad), self.assertRaises(ra.Refused):
                ra.producer_option(bad, "--npz")

    def test_the_table_steps_input_roots_must_be_the_tables(self):
        r = TABLE["input_roots"]

        def roots(new):
            def edit(t):
                cmd = t["table"]["cmd"]
                kept = [x for k, x in enumerate(cmd) if not (x == "--input-root" or (k and cmd[k - 1] == "--input-root"))]
                t["table"]["cmd"] = kept + [x for q in new for x in ("--input-root", q)]
            return edit
        self.assertIn("--input-root", TABLE["table"]["cmd"])
        for what, edit in {"one dropped": roots(r[:-1]), "swapped": roots(r[::-1]), "another": roots([r[0] + "x", *r[1:]]),
                           "none": roots([]), "cmd not a list": lambda t: t["table"].update(cmd="x"),
                           "no cmd": lambda t: t["table"].pop("cmd")}.items():
            with self.subTest(what):
                self.refuses(edit)

    chain = Read2Refusals.chain

    def test_validation_chains_need_a_canonical_marker_at_its_pin(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            (d / "v").mkdir()
            vals = self.chain(d / "v")
            ra.validation_chains(vals)
            (d / "alias").symlink_to(d / "v")
            cases = {"a symlinked parent": {"plain": {**vals["plain"], "done": str(d / "alias" / "ensemble_data.done")}},
                     "a dot segment": {"plain": {**vals["plain"], "done": f"{d}/v/../v/ensemble_data.done"}},
                     "a relative path": {"plain": {**vals["plain"], "done": os.path.relpath(vals["plain"]["done"])}},
                     "the marker off its pin": {"plain": {**vals["plain"], "sha256": "0" * 64}}}
            for what, bad in cases.items():
                with self.subTest(what), self.assertRaises(ra.Refused):
                    ra.validation_chains(bad)

    def test_read_at_refuses_a_file_that_changed_while_read_or_a_symlink(self):
        """read_at (read 4 of universes139 replaced read_plain_bytes: the marker and its siblings are read relative to
        one no-follow directory fd) refuses a file that changed while read, and a symlink as the final name."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            (d / "m.json").write_bytes(b"{}")
            (d / "link.json").symlink_to(d / "m.json")
            dfd = ra.open_dir_nofollow(d)
            try:
                self.assertEqual(ra.read_at(dfd, "m.json"), b"{}")
                with self.assertRaises(OSError):
                    ra.read_at(dfd, "link.json")
                real, n = os.fstat, []

                def fstat(fd):
                    st = real(fd)
                    n.append(1)
                    if len(n) == 2:
                        return SimpleNamespace(st_mode=st.st_mode, st_size=st.st_size, st_mtime_ns=st.st_mtime_ns + 1)
                    return st
                with mock.patch.object(ra.os, "fstat", fstat), self.assertRaises(ra.Refused):
                    ra.read_at(dfd, "m.json")
            finally:
                os.close(dfd)
            (d / "alias").symlink_to(d)
            with self.assertRaises(OSError):
                ra.open_dir_nofollow(d / "alias")

    def test_the_chains_run_only_after_every_census_path_rehashed(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            members = Read2Refusals.census_world(None, d)
            members[1]["reads"] = {p: "0" * 64 for p in members[1]["reads"]}
            with mock.patch.object(ra, "validation_chains", side_effect=AssertionError("chains before the census")):
                with self.assertRaises(ra.Refused):
                    ra.census_139(SimpleNamespace(which="preflight", cls=CLS, pw=d), members, [], None)


class Read3Census(unittest.TestCase):
    """(h) the census's regular-file checks where a weaker check would pass (a FIFO pinned at sha256 of empty; a
    FIFO in place of a read whose census row names the FIFO's own size and mtime), and census_pins' anchors read
    their producer argv in either form (read 3)."""

    def test_a_fifo_pinned_at_the_empty_digest_refuses_at_the_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            os.mkfifo(d / "r.npy")
            m = {"name": "S1_X_0", "reads": {str(d / "r.npy"): sha(b"")}, "cmd": ["w", "--input-root", str(d)]}
            with self.assertRaises(ra.Refused) as cm:
                ra.census_139(SimpleNamespace(which="preflight", cls=CLS, pw=d), [m], [])
            self.assertIn("not a regular file", str(cm.exception))

    def test_a_fifo_with_the_census_rows_size_and_mtime_refuses_at_a_later_pass(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            os.mkfifo(d / "r.npy")
            st = os.lstat(d / "r.npy")
            p = str(d / "r.npy")
            (d / "preflight").mkdir()
            (d / "preflight" / "preflight.json").write_text(json.dumps(
                {"input_census": {p: {"sha256": sha(b""), "size": st.st_size, "mtime_ns": st.st_mtime_ns}}}))
            m = {"name": "S1_X_0", "reads": {p: sha(b"")}, "cmd": ["w", "--input-root", str(d)]}
            with self.assertRaises(ra.Refused):
                ra.census_139(SimpleNamespace(which="main", cls=CLS, pw=d), [m], [])

    def test_census_pins_reads_an_anchors_argv_in_either_form(self):
        a = copy.deepcopy(TABLE["anchors"]["members"][0])
        want = ra.census_pins([], [a])
        argv = a["producer_argv"]
        for opt in ("--npz", "--expect-npz-sha256", "--bkg", "--expect-bkg-sha256"):
            i = argv.index(opt)
            argv[i:i + 2] = [f"{opt}={argv[i + 1]}"]
        self.assertEqual(ra.census_pins([], [a]), want)


class Read4Refusals(unittest.TestCase):
    """(i) read 4 of universes139 (ibu-chi 0d06daf8): cmd_roots' empty value, open_dir_nofollow's walk (a symlink as a
    MIDDLE component), and the npz/bkg check's hex pin (a pinless --bkg whose read is also absent)."""

    def test_cmd_roots_refuses_an_empty_value_in_either_form(self):
        self.assertEqual(ra.cmd_roots(["w"]), [])
        for bad in (["w", "--input-root", ""], ["w", "--input-root=", "--input-root", "/a"], ["w", "--input-root", "--x"]):
            with self.subTest(bad=bad), self.assertRaises(ra.Refused):
                ra.cmd_roots(bad)

    def test_open_dir_nofollow_refuses_a_symlink_anywhere_on_the_path(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(os.path.realpath(d))
            (d / "real" / "sub").mkdir(parents=True)
            (d / "alias").symlink_to(d / "real")
            fd = ra.open_dir_nofollow(d / "real" / "sub")
            try:
                self.assertEqual(os.fstat(fd).st_ino, os.stat(d / "real" / "sub").st_ino)
            finally:
                os.close(fd)
            for p in (d / "alias", d / "alias" / "sub"):
                with self.subTest(p=p.relative_to(d)), self.assertRaises(OSError):
                    ra.open_dir_nofollow(p)

    def test_a_pinless_bkg_with_no_bkg_read_refuses(self):
        """without the hex check on the pin, a missing --expect-bkg-sha256 (None) would equal reads.get(bkg) (None)"""
        m = TABLE["members"][9]
        bkg = ra.option_once(m["producer_argv"], "--bkg")

        def no_pin(argv):
            i = argv.index("--expect-bkg-sha256")
            del argv[i:i + 2]

        def no_read(t):
            t["members"][9]["reads"] = {p: d for p, d in t["members"][9]["reads"].items() if p != bkg}
        with self.assertRaises(ra.Refused) as cm:
            Read2Refusals.with_argv(self, 9, no_pin, no_read)
        self.assertIn("its reads do not hold its argv's --bkg", str(cm.exception))


def option_once(argv, name):
    return ra.option_once(argv, name)


def opt_rel(m):
    return ra.option_once(m["cmd"], "--argv-json")[len("{W}/"):]


if __name__ == "__main__":
    unittest.main()
