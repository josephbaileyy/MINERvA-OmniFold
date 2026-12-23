#!/usr/bin/env python3
"""Tests of the §7 (A) array driver's gates, run_arrays_a.py (local; no NERSC). Run: python3 -B tests/test_run_arrays_a.py [-v]

Ported from ll5d-launch-20261209/test_ll5d_launch.py onto the interfaces ibu-chi froze at 66732ff3 (the module
docstring is the contract). Expected values are computed here, apart from the code under test; every refusal is
asserted as run_pilot.Refused (a crash is a failure, not a refusal); no assertion reads log wording beyond the name of
the failed check a refusal lists.

The director's requirement (2026-12-10, assigned to eav139): production's table and roots cannot name the debug PW --
the committed table and plan hold no debug-PW token, first/main/repeat/preflight refuse a debug PW, and the debug pass
refuses a production PW (class DebugPwIsolation).
"""
import copy
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PKG_DIR = Path(__file__).resolve().parent.parent
REPO = PKG_DIR.parents[6]
sys.path.insert(0, str(PKG_DIR))
import run_arrays_a as ra  # noqa: E402

CLS = "universes"
TABLE_FILE = PKG_DIR / "tables" / ra.table_name(CLS)
PLAN_FILE = PKG_DIR / "plan.json"
N_MEMBERS = 175


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def put(root: Path, rel: str, raw: bytes) -> dict:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)
    return {"path": rel, "sha256": sha(raw)}


def json_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from json_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from json_strings(v)


def write_member(out: Path, files: dict, *, run_verdict="PASS", done_verdict="PASS", products=None,
                 schema="ensemble-data/1", sums=True) -> Path:
    """An attempt dir as ensemble_data.publish_verdict leaves it: ``files`` (rel -> bytes, under ``out``), run.json,
    SHA256SUMS of the products, and the done marker (schema, verdict, products = every file and run.json -> sha256,
    sha256sums_sha256); ``products`` replaces that map."""
    out.mkdir(parents=True, exist_ok=True)
    digests = {}
    for rel, raw in files.items():
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_bytes(raw)
        digests[rel] = sha(raw)
    if run_verdict is not None:
        raw = json.dumps({"verdict": run_verdict, "node": "nid1"}).encode()
        (out / "run.json").write_bytes(raw)
        digests["run.json"] = sha(raw)
    raw = "".join(f"{d}  {k}\n" for k, d in sorted(digests.items())).encode()
    if sums:
        (out / "SHA256SUMS").write_bytes(raw)
    if done_verdict is not None:
        (out / ra.DONE_MARKER).write_text(json.dumps({"schema": schema, "verdict": done_verdict,
                                                      "products": digests if products is None else products,
                                                      "sha256sums_sha256": sha(raw)}))
    return out


def member_files(name: str) -> dict:
    return {f"product/{name}.npz": b"ref", "product/ensemble-columns/c.npz": b"col",
            "product/ensemble-union/u.npz": b"uni"}


def real_table() -> tuple[dict, dict]:
    raw = TABLE_FILE.read_bytes()
    return json.loads(raw), {"path": str(TABLE_FILE), "sha256": sha(raw)}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def refuses(self, fn, *a, contains=None, **kw):
        try:
            with self.assertRaises(ra.Refused) as cm:
                fn(*a, **kw)
        except Exception as e:                       # a crash is not a refusal
            if isinstance(e, self.failureException):
                raise
            self.fail(f"{getattr(fn, '__name__', fn)} crashed instead of refusing: {e!r}")
        if contains is not None:
            self.assertIn(contains, str(cm.exception))
        return cm.exception


# ------------------------------------------------------------------------------------------- the layout

class Layout(Base):
    def test_the_package_path_is_this_directory(self):
        self.assertEqual((REPO / ra.PKG).resolve(), PKG_DIR)
        self.assertTrue((REPO / ra.PILOT_REL).is_file())

    def test_the_class_is_frozen(self):
        self.assertEqual(ra.CLASSES, {CLS: {"n_members": N_MEMBERS, "writer": "s5p_universe",
                                            "manifest_ensemble": "universes"},
                                      "seeds": {"n_members": 80, "writer": "s5p_numerics", "manifest_ensemble": "C_seed",
                                                "fixval": True},
                                      "universes139": {"n_members": 175, "writer": "s5p_universe",
                                                       "roster_class": "universes", "definition": "139",
                                                       "job_tag": "u39", "n_anchors": 7},
                                      "cresp135": {"n_members": 1, "writer": "s5p_numerics", "manifest_ensemble": "C_resp",
                                                   "census": True, "roster_members": ("mp1s1_zero_b-_j-.npz",),
                                                   "attempts": "attempts-cresp"},
                                      "periods139r": {"n_members": 30, "writer": "s5p_numerics",
                                                      "roster_class": "C_PL,5D", "definition": "139", "job_tag": "p39r",
                                                      "validations": ("periodsfix",), "per_member_tables": True,
                                                      "fixval_free": True, "roster_only": r"5b_P[ABC]_b[0-9]+_j-",
                                                      "fix_route": "nd-unfolding/ensemble/periodfix/ens_period_fix.py"},
                                      "periodsfix": {"n_members": 1, "writer": "s5p_numerics",
                                                     "manifest_ensemble": "C_PL,5D", "fixval": True,
                                                     "roster_members": ("5b_PC_b3001_j-.npz",),
                                                     "attempts": "attempts-periodsfix", "job_tag": "pfx",
                                                     "fix_route": "nd-unfolding/ensemble/periodfix/ens_period_fix.py",
                                                     "staged_reference": "/pscratch/sd/j/josephrb/ensemble-periodsfix-"
                                                                         "stage-20261222/5b_PC_b3001_j-.npz"},
                                      "setA": {"n_members": 1, "writer": "s5p_numerics",
                                               "manifest_ensemble": "C_stat set A", "fixval": True,
                                               "roster_members": ("data_b1_j101.npz",), "attempts": "attempts-setA"},
                                      "cresp139": {"n_members": 11, "writer": "s5p_numerics", "manifest_ensemble": "C_resp",
                                                   "census": True, "roster139": True, "per_member_tables": True,
                                                   "job_tag": "c39", "member_budget_s": 1292,
                                                   "attempts": "attempts-cresp139"},
                                      "setA139": {"n_members": 50, "writer": "s5p_numerics",
                                                  "roster_class": "C_stat set A", "definition": "139",
                                                  "job_tag": "a39", "validations": ("setA",), "fixval_free": True},
                                      "setA139b2": {"n_members": 640, "writer": "s5p_numerics",
                                                    "roster_class": "C_stat set A", "definition": "139",
                                                    "job_tag": "a39b2", "validations": ("setA",), "fixval_free": True,
                                                    "argv_rule": True},
                                      "setA139b3": {"n_members": 640, "writer": "s5p_numerics",
                                                    "roster_class": "C_stat set A", "definition": "139",
                                                    "job_tag": "a39b3", "validations": ("setA",), "fixval_free": True,
                                                    "argv_rule": True},
                                      "setA139b4": {"n_members": 670, "writer": "s5p_numerics",
                                                    "roster_class": "C_stat set A", "definition": "139",
                                                    "job_tag": "a39b4", "validations": ("setA",), "fixval_free": True,
                                                    "argv_rule": True},
                                      # DIR-RULING-INPUTS-139-REBIND-20261216 / DIR-RULING-PERIODS-P-VALIDATION-20261216
                                      "laterals139": {"n_members": 10, "writer": "s5p_numerics",
                                                      "roster_class": "laterals", "definition": "139",
                                                      "job_tag": "l39", "validations": ("laterals",),
                                                      "per_member_tables": True, "member_budget_s": 1050},
                                      "periods139": {"n_members": 33, "writer": "s5p_numerics",
                                                     "roster_class": "C_PL,5D", "definition": "139", "job_tag": "p39",
                                                     "n_anchors": 1, "anchor_read_pins": False,
                                                     "validations": ("periodP",), "per_member_tables": True},
                                      "seeds139": {"n_members": 80, "writer": "s5p_numerics", "roster_class": "C_seed",
                                                   "definition": "139", "job_tag": "s39", "validations": ("seeds",),
                                                   "fixval_free": True}})
        self.assertEqual(ra.PENDING_TABLES, ())        # seeds139 LANDED 2026-12-19, setA139, its batches and periods139r 2026-12-22
        self.assertEqual(ra.SET_FIELDS, ("members_per_task", "time_limit", "repeat_time_limit", "first_time_limit",
                                         "array_max_concurrent", "reservation_node_h", "cap_node_h",
                                         "scratch_need_kib", "run_tag", "basis"))

    def test_each_class_has_its_table_and_debug_members(self):
        for cls, spec in ra.CLASSES.items():
            with self.subTest(cls=cls):
                self.assertEqual(ra.table_name(cls), f"arrays-a-{cls}.json")
                if cls in ra.PENDING_TABLES:           # no table until its validation's fetch is committed
                    self.assertFalse((PKG_DIR / "tables" / ra.table_name(cls)).exists())
                    self.assertEqual(ra.DEBUG_MEMBERS[cls], {     # each a member of its class (the builders' tests)
                        "periods139r": ("5b_PA_b1001_j-", "5b_PB_b2001_j-", "5b_PC_b3001_j-"),
                        "setA139": ("data_b1_j101",), "setA139b2": ("data_b51_j151",),
                        "setA139b3": ("data_b691_j791",), "setA139b4": ("data_b1331_j1431",),
                        "seeds139": ("S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120"),
                        "laterals139": ("lat_Muon_Energy_MINOS_1_b-_j-", "lat_BeamAngleX_1_b-_j-"),
                        "periods139": ("5b_PA_b-_j-", "5b_PB_b2001_j-", "5b_PC_b3010_j-")}[cls])
                    continue
                table = json.loads((PKG_DIR / "tables" / ra.table_name(cls)).read_text())
                names = [m["name"] for m in table["members"]]
                self.assertEqual((table["class"], len(names)), (cls, spec["n_members"]))
                dbg = ra.DEBUG_MEMBERS[cls]
                # a validation class debugs its whole (one-member) table; cresp139 its slowest U-B member (the budget's basis)
                want = 1 if cls in ("cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "periodsfix") else 2 if cls == "laterals139" else 3 if cls in ("periods139", "periods139r") else 4
                self.assertEqual(len(dbg), want)
                self.assertEqual(len(set(dbg)), want)
                self.assertTrue(set(dbg) <= set(names), set(dbg) - set(names))
                if "roster_members" in spec:
                    self.assertEqual(sorted(f"{n}.npz" for n in names), sorted(spec["roster_members"]))
        # seeds: one debug member per estimator seed (tasks-seed.tsv: 4 seeds x 2 lines)
        seeds = [re.fullmatch(r"S1seed(\d+)_b\d+_j\d+", n).group(1) for n in ra.DEBUG_MEMBERS["seeds"]]
        self.assertEqual(sorted(seeds), ["45", "48", "51", "54"])
        # cresp139 debugs U-B's slowest 2e step, the member budget's basis (read-cresp139-1 MAJOR 3)
        self.assertEqual(ra.DEBUG_MEMBERS["cresp139"], ("mp1s1_other_p1_b-_j-",))

    def test_every_class_committed_plan_passes_plan_fields(self):
        """read-cresp139-1 BLOCKER: time limits whose held node-h is not exact at 3 decimals refuse at every pass and in
        the login's debug_plan, so each class's COMMITTED plan must pass plan_fields as the login runs it."""
        plan = json.loads(PLAN_FILE.read_text())["classes"]
        for cls, spec in ra.CLASSES.items():
            with self.subTest(cls=cls):
                got = ra.debug_plan(REPO, cls, spec["n_members"])
                self.assertEqual(got["n_tasks"], math.ceil(spec["n_members"] / plan[cls]["members_per_task"]))
                self.assertLessEqual(got["held_node_h"], plan[cls]["cap_node_h"])
        self.assertEqual(ra.debug_plan(REPO, "cresp139", 11)["held_node_h"], 2.7)

    def test_seeds_job_names_end_see_and_differ_from_universes(self):
        see, uni = ra.job_names("seeds"), ra.job_names(CLS)
        self.assertEqual(see, {"debug": "ensarradbg_see", "first": "ensarra_first_see", "main": "ensarra_main_see",
                               "repeat": "ensarra_rep_see"})
        self.assertFalse(set(see.values()) & set(uni.values()))

    def test_job_names_are_four_distinct_names_of_a_new_family(self):
        names = ra.job_names(CLS)
        self.assertEqual(set(names), {"debug", "first", "main", "repeat"})
        self.assertEqual(len(set(names.values())), 4)
        for n in names.values():
            self.assertTrue(n.startswith("ensarra"), n)
            self.assertFalse(n.startswith(("eav139", "ens_", "ensll5d")), n)


# ---------------------------------------------------------------------------------------- the committed table

class CommittedTable(Base):
    def test_each_class_table_is_its_one_line_of_SHA256SUMS(self):
        lines = [l.split() for l in (PKG_DIR / "tables" / "SHA256SUMS").read_text().splitlines() if l.strip()]
        self.assertEqual(sorted(n for _, n in lines),
                         sorted(ra.table_name(c) for c in ra.CLASSES if c not in ra.PENDING_TABLES))
        for cls in [c for c in ra.CLASSES if c not in ra.PENDING_TABLES]:
            with self.subTest(cls=cls):
                raw = (PKG_DIR / "tables" / ra.table_name(cls)).read_bytes()
                ref = {"sha256": sha(raw)}
                self.assertIn([ref["sha256"], ra.table_name(cls)], lines)
                ra.committed_table(REPO, ref, cls)
                self.refuses(ra.committed_table, REPO, {"sha256": "0" * 64}, cls)
                other = next(c for c in ra.CLASSES if c != cls)       # the other class's line never stands in
                self.refuses(ra.committed_table, REPO, ref, other)

    def test_a_class_with_no_line_refuses_even_a_missing_digest(self):
        """read 2 of setA139: committed_table refuses a class SHA256SUMS does not name, whatever the digest given (a
        missing entry once compared equal to {"sha256": None}); the committed file less setA139's line (LANDED 2026-12-22)"""
        good = (PKG_DIR / "tables" / "SHA256SUMS").read_text().splitlines(keepends=True)
        short = [l for l in good if not l.endswith("  arrays-a-setA139.json\n")]
        self.assertEqual(len(good) - len(short), 1)
        put(self.t, f"{ra.PKG}/tables/SHA256SUMS", "".join(short).encode())
        for ref in ({"sha256": None}, {"sha256": "0" * 64}):
            with self.subTest(ref=ref):
                with self.assertRaises(ra.Refused) as cm:
                    ra.committed_table(self.t, ref, "setA139")
                self.assertIn("tables/SHA256SUMS does not name arrays-a-setA139.json", str(cm.exception))

    def test_a_second_line_for_the_table_refuses(self):
        table, ref = real_table()
        put(self.t, f"{ra.PKG}/tables/SHA256SUMS",
            f"{ref['sha256']}  {ra.table_name(CLS)}\n{'1' * 64}  {ra.table_name(CLS)}\n".encode())
        self.refuses(ra.committed_table, self.t, ref, CLS)

    def test_the_sums_file_is_one_strict_line_per_table(self):
        """read 1 (MINOR 3): every line is '<sha256>  <name>', each name once, as the login checks it"""
        table, ref = real_table()
        good = (PKG_DIR / "tables" / "SHA256SUMS").read_text()
        rel = f"{ra.PKG}/tables/SHA256SUMS"
        put(self.t, rel, good.encode())
        ra.committed_table(self.t, ref, CLS)
        oline = next(l for l in good.splitlines() if not l.endswith(ra.table_name(CLS)))
        mine = f"{ref['sha256']}  {ra.table_name(CLS)}"
        for what, text in {"a trailing field": good.replace(mine, mine + " x"),
                           "a one-space separator": good.replace(mine, mine.replace("  ", " ")),
                           "the other class's line twice": good + oline + "\n",
                           "a blank line": good.replace("\n", "\n\n", 1),
                           "a tab separator": good.replace(mine, mine.replace("  ", "\t")),
                           "an upper-case digest": good.replace(oline, oline.upper().replace("  ARRAYS", "  arrays")),
                           "an empty file": ""}.items():
            with self.subTest(what):
                put(self.t, rel, text.encode())
                self.refuses(ra.committed_table, self.t, ref, CLS)

    def test_no_line_for_the_class_refuses(self):
        table, ref = real_table()
        put(self.t, f"{ra.PKG}/tables/SHA256SUMS", f"{ref['sha256']}  {ra.table_name('seeds')}\n".encode())
        self.refuses(ra.committed_table, self.t, ref, CLS)

    def test_load_named_needs_path_sha_and_schema(self):
        table, ref = real_table()
        doc, got = ra.load_named(f"{TABLE_FILE}:{ref['sha256']}", ra.TABLE_SCHEMA)
        self.assertEqual((doc, got["sha256"]), (table, ref["sha256"]))
        for bad in (str(TABLE_FILE), f"{TABLE_FILE}:{'0' * 64}", f"{TABLE_FILE}:{ref['sha256'][:-1]}"):
            with self.subTest(spec=bad[-12:]):
                self.refuses(ra.load_named, bad, ra.TABLE_SCHEMA)
        self.refuses(ra.load_named, f"{TABLE_FILE}:{ref['sha256']}", ra.PLAN_SCHEMA, contains="schema")

    def test_the_real_table_is_the_frozen_roster(self):
        table, _ = real_table()
        members = ra.check_table(table, CLS, REPO)
        self.assertEqual(len(members), N_MEMBERS)
        # computed here from the manifest, apart from check_table
        rows = (REPO / table["manifest"]["path"]).read_text().splitlines()
        head = rows[0].split("\t")
        want = {f[head.index("file_name")]: f[head.index("sha256")] for f in (r.split("\t") for r in rows[1:])
                if f[head.index("ensemble")] == "universes" and f[head.index("content")] == "fine-grid unfold"}
        self.assertEqual(len(want), N_MEMBERS)
        self.assertEqual({Path(m["reference"]).name: m["reference_sha256"] for m in members}, want)

    def test_the_seeds_table_is_checked_as_a_fix_validation(self):
        """the KI-113 fix (the director's ruling (5)): check_table runs fixval_route on the seeds; a member run by
        plain ensemble_data refuses there, and ra.check_inputs re-hashes the fix record it pins in W"""
        seeds = json.loads((PKG_DIR / "tables" / "arrays-a-seeds.json").read_bytes())
        members = ra.check_table(seeds, "seeds", REPO)
        self.assertEqual(len(members), 80)
        ra.check_inputs(members[:2], REPO)
        plain = copy.deepcopy(seeds)
        plain["members"][3]["cmd"] = [f"{{W}}/nd-unfolding/ensemble/ensemble_data.py", *plain["members"][3]["cmd"][7:]]
        self.refuses(ra.check_table, plain, "seeds", REPO, contains="ens_data_fix.py --fix-validation")
        bad = copy.deepcopy(seeds)
        bad["members"][0]["inputs_sha256"][seeds["fix"]["path"]] = "0" * 64
        self.refuses(ra.check_inputs, bad["members"][:1], REPO, contains="is not")
        with mock.patch.dict(ra.CLASSES["seeds"], fixval=False):
            self.assertEqual(len(ra.check_table(plain, "seeds", REPO)), 80)      # the gate is the class's flag

    def test_the_setA_table_is_its_roster_members_only(self):
        """setA (LANE 2): ONE fix-validated member, exactly CLASSES["setA"]["roster_members"] of the C_stat set A rows
        (not all 50), at the frozen roster's sha256, at P''; another set A row, a second member, a changed reference
        digest or a plain ensemble_data cmd refuses"""
        setA = json.loads((PKG_DIR / "tables" / "arrays-a-setA.json").read_bytes())
        members = ra.check_table(setA, "setA", REPO)
        self.assertEqual([m["name"] for m in members], ["data_b1_j101"])
        self.assertEqual(setA["producer_commit"], "1a08792570e688c0ff428a5d0c57848559b49531")
        ra.check_inputs(members, REPO)
        other = copy.deepcopy(setA)                                   # another set A row of the roster
        m = other["members"][0]
        m["name"], m["reference"] = "data_b2_j102", m["reference"].replace("data_b1_j101", "data_b2_j102")
        self.refuses(ra.check_table, other, "setA", REPO, contains="frozen roster")
        two = copy.deepcopy(setA)
        two["members"].append(copy.deepcopy(two["members"][0]))
        self.refuses(ra.check_table, two, "setA", REPO, contains="members, not 1")
        digest = copy.deepcopy(setA)
        digest["members"][0]["reference_sha256"] = "0" * 64
        self.refuses(ra.check_table, digest, "setA", REPO, contains="frozen roster")
        plain = copy.deepcopy(setA)
        plain["members"][0]["cmd"] = [f"{{W}}/nd-unfolding/ensemble/ensemble_data.py", *plain["members"][0]["cmd"][7:]]
        self.refuses(ra.check_table, plain, "setA", REPO, contains="ens_data_fix.py --fix-validation")
        with mock.patch.dict(ra.CLASSES["setA"], roster_members=("not_a_row.npz",)):
            self.refuses(ra.check_table, setA, "setA", REPO, contains="are not 1 rows of the roster")
        with mock.patch.dict(ra.CLASSES["setA"], roster_members=("data_b1_j101.npz", "data_b1_j101.npz")):
            self.refuses(ra.check_table, setA, "setA", REPO, contains="are not 1 rows of the roster")

    def test_the_cmd_runs_the_checked_reference_argv_and_producer(self):
        """check_table binds each referenced member's cmd to what it checked (LANE 2 read 1, MAJOR): another
        --reference, --expect-reference-sha256, --writer, --argv-json or --producer-repo, a second copy of one, or
        --reference-free refuses, in every referenced class's committed table"""
        for cls in ("universes", "seeds", "setA"):
            table = json.loads((PKG_DIR / "tables" / f"arrays-a-{cls}.json").read_bytes())
            self.assertEqual(len(ra.check_table(table, cls, REPO)), ra.CLASSES[cls]["n_members"])
            cmd = table["members"][0]["cmd"]
            argv = cmd[cmd.index("--argv-json") + 1]
            moved = argv.replace("/argv.json", "/../argv.json")
            subs = {"--reference": cmd[cmd.index("--reference") + 1].replace("s1_assembly/", "s1_assembly/x/"),
                    "--expect-reference-sha256": "0" * 64, "--writer": "s5p_other", "--producer-repo": "/elsewhere",
                    "--argv-json": moved}
            for flag, value in subs.items():
                bad = copy.deepcopy(table)
                c = bad["members"][0]["cmd"]
                c[c.index(flag) + 1] = value
                self.refuses(ra.check_table, bad, cls, REPO, contains="cmd" if flag != "--argv-json" else "argv")
                twice = copy.deepcopy(table)
                twice["members"][0]["cmd"] += [flag, value]
                self.refuses(ra.check_table, twice, cls, REPO, contains="times")
            alternate = copy.deepcopy(table)                     # another path to a same-named argv, pinned too
            a = alternate["members"][0]
            alt = f"alternate/{a['name']}/argv.json"
            a["cmd"][a["cmd"].index("--argv-json") + 1] = f"{{W}}/{alt}"
            a["inputs_sha256"][alt] = a["inputs_sha256"][argv[4:]]
            self.refuses(ra.check_table, alternate, cls, REPO, contains="argv")
            for flag, value in subs.items():     # the --x=v form: one option, as its parser reads it (read-cresp-2)
                eq = copy.deepcopy(table)
                c = eq["members"][0]["cmd"]
                i = c.index(flag)
                c[i:i + 2] = [f"{flag}={c[i + 1]}"]
                self.assertEqual(len(ra.check_table(eq, cls, REPO)), ra.CLASSES[cls]["n_members"], flag)
                c[i] = f"{flag}={value}"                         # bound in that spelling too
                self.refuses(ra.check_table, eq, cls, REPO, contains="cmd" if flag != "--argv-json" else "argv")
                both = copy.deepcopy(table)                      # the two spellings are counted together
                both["members"][0]["cmd"] += [f"{flag}={both['members'][0]['cmd'][i + 1]}"]
                self.refuses(ra.check_table, both, cls, REPO, contains="times")
            unpinned = copy.deepcopy(table)                              # the argv is not in the member's inputs
            del unpinned["members"][0]["inputs_sha256"][argv[4:]]
            self.refuses(ra.check_table, unpinned, cls, REPO, contains="argv")
            other = copy.deepcopy(table)                                 # another member's pinned argv
            o = other["members"][0]
            o["cmd"][o["cmd"].index("--argv-json") + 1] = argv.replace(f"/{o['name']}/", "/other/")
            o["inputs_sha256"][argv[4:].replace(f"/{o['name']}/", "/other/")] = "0" * 64
            self.refuses(ra.check_table, other, cls, REPO, contains="argv")
            free = copy.deepcopy(table)
            free["members"][0]["cmd"].append("--reference-free")
            self.refuses(ra.check_table, free, cls, REPO, contains="cmd")

    def test_the_fix_validations_code_is_the_drivers_code(self):
        """code_files (the run record's code, and the deploy check) holds every fixval/*.py the seeds run, the module
        the seeds' cmd names among them"""
        want = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble/fixval").glob("*.py")
                      if not p.name.startswith("test_"))
        self.assertIn(ra.FIXVAL, want)
        self.assertTrue(set(want) <= set(ra.code_files(REPO)))
        seeds = json.loads((PKG_DIR / "tables" / "arrays-a-seeds.json").read_bytes())
        self.assertEqual({m["cmd"][0] for m in seeds["members"]}, {f"{{W}}/{ra.FIXVAL}"})

    def test_every_edit_of_the_roster_refuses(self):
        table, _ = real_table()
        edits = {
            "a member dropped": lambda t: t["members"].pop(),
            "a member repeated": lambda t: t["members"].__setitem__(1, copy.deepcopy(t["members"][0])),
            "an unsafe name": lambda t: t["members"][0].__setitem__("name", "S1/Flux_0"),
            "another class": lambda t: t.__setitem__("class", "seeds"),
            "another writer": lambda t: t.__setitem__("writer", "s5p_numerics"),
            "a member's writer": lambda t: t["members"][3].__setitem__("writer", "s5p_numerics"),
            "a member's producer": lambda t: t["members"][3].__setitem__("producer_commit", "f" * 40),
            "a short producer": lambda t: t.__setitem__("producer_commit", "f" * 39),
            "a reference not its name": lambda t: t["members"][0].__setitem__("name", "S1_Flux_98"),
            "a reference sha": lambda t: t["members"][0].__setitem__("reference_sha256", "0" * 64),
            "a cmd string": lambda t: t["members"][0].__setitem__("cmd", " ".join(t["members"][0]["cmd"])),
            "an empty cmd": lambda t: t["members"][0].__setitem__("cmd", []),
            "a table path outside table/": lambda t: t["table"].__setitem__("path", "../x.npz"),
            "a table path with a slash": lambda t: t["table"].__setitem__("path", "table/a/b.npz"),
            "another manifest": lambda t: t["manifest"].__setitem__("sha256", "0" * 64),
        }
        for what, edit in edits.items():
            with self.subTest(what=what):
                t = copy.deepcopy(table)
                edit(t)
                self.refuses(ra.check_table, t, CLS, REPO)

    def test_each_roster_gate_fires_on_its_own_edit(self):
        """The layered roster checks, each named by the refusal it gives (a later gate would also refuse most of these
        edits; the first one must be the gate that owns the defect)."""
        table, _ = real_table()
        names = [m["name"] for m in table["members"]]
        def swap(t):
            t["members"][0]["name"], t["members"][1]["name"] = t["members"][1]["name"], t["members"][0]["name"]
        def every_producer(t, v):
            t["producer_commit"] = v
            for m in t["members"]:
                m["producer_commit"] = v
        edits = {
            "a member added": (lambda t: t["members"].append(copy.deepcopy(t["members"][0])), "members, not 175"),
            "a repeated name": (lambda t: t["members"][1].__setitem__("name", names[0]), "repeated or unsafe"),
            "an unsafe name": (lambda t: t["members"][0].__setitem__("name", "S1 Flux 0"), "repeated or unsafe"),
            "two names swapped": (swap, "its reference is"),
            "a new safe name": (lambda t: t["members"][0].__setitem__("name", "S1_Flux_9999"), "its reference is"),
            "a producer not hex": (lambda t: every_producer(t, "g" * 40), "not 40-hex"),
        }
        for what, (edit, why) in edits.items():
            with self.subTest(what=what):
                t = copy.deepcopy(table)
                edit(t)
                self.refuses(ra.check_table, t, CLS, REPO, contains=why)

    def test_a_committed_ref_of_another_shape_refuses_not_crashes(self):
        good = put(self.t, "x.txt", b"x")
        self.assertEqual(ra.committed(self.t, good, "x"), b"x")
        for ref in (None, [], "x.txt", {"path": 5, "sha256": good["sha256"]}, {"path": "x.txt"},
                    {"path": "x.txt", "sha256": "abc"}, {"path": "x.txt", "sha256": good["sha256"].upper()},
                    {"path": str(self.t / "x.txt"), "sha256": good["sha256"]},
                    {"path": "../x.txt", "sha256": good["sha256"]}, {"path": "missing.txt", "sha256": "0" * 64}):
            with self.subTest(ref=ref):
                self.assertRaises((ra.Refused, OSError), ra.committed, self.t, ref, "x")
                if not (isinstance(ref, dict) and ref.get("path") == "missing.txt"):
                    self.refuses(ra.committed, self.t, ref, "x")

    def test_the_real_inputs_and_references_rehash(self):
        table, _ = real_table()
        ra.check_inputs(table["members"], REPO)

    def test_a_changed_input_or_reference_refuses(self):
        a = put(self.t, "in/argv.json", b"{}")
        r = put(self.t, "ref/m.npz", b"npz")
        m = {"name": "m", "inputs_sha256": {a["path"]: a["sha256"]}, "reference": r["path"],
             "reference_sha256": r["sha256"]}
        ra.check_inputs([m], self.t)
        (self.t / "in/argv.json").write_bytes(b"{ }")
        self.refuses(ra.check_inputs, [m], self.t)
        put(self.t, "in/argv.json", b"{}")
        (self.t / "ref/m.npz").write_bytes(b"npy")
        self.refuses(ra.check_inputs, [m], self.t)

    def test_an_input_or_reference_reached_by_a_link_refuses_before_it_is_read(self):
        """9e168906 (read 4, #1): each input and the reference is a plain committed file of the deploy, checked by path
        before hashing: a link to the right bytes refuses."""
        a = put(self.t, "in/argv.json", b"{}")
        r = put(self.t, "ref/m.npz", b"npz")
        m = {"name": "m", "inputs_sha256": {a["path"]: a["sha256"]}, "reference": r["path"],
             "reference_sha256": r["sha256"]}
        ra.check_inputs([m], self.t)
        for rel, data in (("in/argv.json", b"{}"), ("ref/m.npz", b"npz")):
            with self.subTest(rel=rel):
                put(self.t, "real/" + rel, data)
                (self.t / rel).unlink()
                (self.t / rel).symlink_to(self.t / "real" / rel)
                self.refuses(ra.check_inputs, [m], self.t)
                (self.t / rel).unlink()
                put(self.t, rel, data)
        put(self.t, "real/in/argv.json", b"{}")
        (self.t / "in").rename(self.t / "in-real")
        (self.t / "in").symlink_to(self.t / "in-real")                # a link in a parent directory
        self.refuses(ra.check_inputs, [m], self.t, contains="not a plain committed file")

    def test_the_producer_clone_is_one_commit(self):
        f = put(self.t, "prod/x.py", b"x")
        g = put(self.t, "prod/y.py", b"y")
        prod = self.t / "prod"
        ms = [{"name": "a", "code_sha256": {"x.py": f["sha256"]}},
              {"name": "b", "code_sha256": {"x.py": f["sha256"], "y.py": g["sha256"]}}]
        ra.check_producer(ms, prod)
        self.refuses(ra.check_producer, [*ms, {"name": "c", "code_sha256": {"x.py": g["sha256"]}}], prod)
        self.refuses(ra.check_producer, [{"name": "a", "code_sha256": {}}], prod)
        (prod / "y.py").write_bytes(b"z")
        self.refuses(ra.check_producer, ms, prod)

    def test_the_producer_clones_truths_module_is_its_commits(self):
        """KI 152: s5p_numerics imports s5p_truths.py and no table's code_sha256 lists it"""
        prod, have, none = self.t / "prod", "a" * 40, "b" * 40
        f = put(self.t, f"prod/{ra.TRUTHS}", b"truths")
        with mock.patch.object(ra, "TRUTHS_SHA", {have: f["sha256"], none: None}):
            ra.check_truths(have, prod)
            self.refuses(ra.check_truths, "c" * 40, prod, contains="no nd-unfolding/s5p_truths.py digest is recorded")
            self.refuses(ra.check_truths, none, prod, contains="has no such file")
            (prod / ra.TRUTHS).write_bytes(b"other")
            self.refuses(ra.check_truths, have, prod, contains="at the producer clone is not")
            (prod / ra.TRUTHS).unlink()
            self.refuses(ra.check_truths, have, prod, contains="at the producer clone is not")
            ra.check_truths(none, prod)
            (prod / ra.TRUTHS).symlink_to(self.t / put(self.t, "elsewhere.py", b"truths")["path"])
            self.refuses(ra.check_truths, have, prod, contains="at the producer clone is not")

    def test_every_class_tables_producer_has_its_truths_digest(self):
        """each digest is the module's at that commit, by git; the commits are exactly the committed tables' producers"""
        repo = os.environ.get("ARRAYSA_TABLES_REPO", str(REPO))
        tables = [json.loads(p.read_text()) for p in sorted((PKG_DIR / "tables").glob("arrays-a-*.json"))]
        self.assertEqual({t["producer_commit"] for t in tables}, set(ra.TRUTHS_SHA))
        for commit, want in ra.TRUTHS_SHA.items():
            if subprocess.run(["git", "-C", repo, "cat-file", "-e", commit], capture_output=True).returncode:
                self.skipTest(f"{repo} lacks {commit}")
            got = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{commit}:{ra.TRUTHS}"], capture_output=True)
            with self.subTest(commit):
                self.assertEqual(hashlib.sha256(got.stdout).hexdigest() if got.returncode == 0 else None, want)

    def test_one_producer_for_the_real_table(self):
        table, _ = real_table()
        pins = {}
        for m in table["members"]:
            for rel, d in m["code_sha256"].items():
                self.assertEqual(pins.setdefault(rel, d), d)
        self.assertTrue(pins)

    @staticmethod
    def shape(m):
        """A member's argv shape: read pins or not, the producer's option names, and its --weights-dir root."""
        pa = m["producer_argv"]
        return (bool(m.get("read_pins")), tuple(a for a in pa if a.startswith("--")),
                pa[pa.index("--weights-dir") + 1] if "--weights-dir" in pa else None)

    def test_the_debug_members_cover_every_argv_shape_of_the_table(self):
        """Measured at 66732ff3: three shapes (100 Flux with read pins, 67 plain bank, 8 on --weights-dir
        bank_detector); the four debug members cover all three (GEANT_Neutron_1 and MinosEfficiency_0 share one)."""
        table, _ = real_table()
        by = {m["name"]: m for m in table["members"]}
        names = ra.DEBUG_MEMBERS[CLS]
        self.assertEqual(len(set(names)), 4)
        self.assertTrue(set(names) <= set(by))
        every = {self.shape(m) for m in table["members"]}
        self.assertEqual({self.shape(by[n]) for n in names}, every)
        self.assertEqual(sorted(sum(self.shape(m) == s for m in table["members"]) for s in every), [8, 67, 100])


# ------------------------------------------------------------------------------------------- tasks, members

class CrespTable(Base):
    """cresp135: ONE row of C_resp's 11, by C-BIND; the census re-hashes its staged reads (no receipt row exists)."""

    def setUp(self):
        super().setUp()
        self.table = json.loads((PKG_DIR / "tables" / "arrays-a-cresp135.json").read_bytes())

    def test_the_real_table_is_its_roster_row(self):
        members = ra.check_table(self.table, "cresp135", REPO)
        self.assertEqual([m["name"] for m in members], ["mp1s1_zero_b-_j-"])
        # computed here from the manifest, apart from check_table: the member is one of the 11 C_resp rows
        rows = (REPO / self.table["manifest"]["path"]).read_text().splitlines()
        head = rows[0].split("\t")
        want = {f[head.index("file_name")]: f[head.index("sha256")] for f in (r.split("\t") for r in rows[1:])
                if f[head.index("ensemble")] == "C_resp" and f[head.index("content")] == "fine-grid unfold"}
        self.assertEqual(len(want), 11)
        self.assertEqual(members[0]["reference_sha256"], want["mp1s1_zero_b-_j-.npz"])
        ra.check_inputs(members, REPO)

    def test_a_member_other_than_the_classs_row_refuses(self):
        rows = (REPO / self.table["manifest"]["path"]).read_text().splitlines()
        head = rows[0].split("\t")
        other = next(f for f in (r.split("\t") for r in rows[1:]) if f[head.index("ensemble")] == "C_resp"
                     and f[head.index("content")] == "fine-grid unfold" and f[head.index("file_name")] != "mp1s1_zero_b-_j-.npz")
        t = copy.deepcopy(self.table)
        m = t["members"][0]
        m["name"] = other[head.index("file_name")][:-len(".npz")]
        m["reference"] = str(Path(m["reference"]).with_name(other[head.index("file_name")]))
        m["reference_sha256"] = other[head.index("sha256")]
        self.refuses(ra.check_table, t, "cresp135", REPO, contains="frozen roster")

    def test_the_roster_subset_must_be_n_rows_of_the_roster(self):
        for what, subset in {"a row not in the roster": ("mp1s1_nope_b-_j-.npz",),
                             "two rows for one member": ("mp1s1_zero_b-_j-.npz", "mp1s1_zero_b-_j-.npz")}.items():
            with self.subTest(what), mock.patch.dict(ra.CLASSES["cresp135"], roster_members=subset):
                self.refuses(ra.check_table, self.table, "cresp135", REPO, contains="roster members")
        with mock.patch.dict(ra.CLASSES["cresp135"]):        # without the subset, the 11 rows stand: 1 != 11
            del ra.CLASSES["cresp135"]["roster_members"]
            self.refuses(ra.check_table, self.table, "cresp135", REPO, contains="frozen roster")

    def test_a_census_member_needs_plain_reads(self):
        good = self.table["members"][0]["reads"]
        p0 = sorted(good)[0]
        cases = {"no reads": None, "empty reads": {}, "a list": sorted(good),
                 "a relative path": {p0.lstrip("/"): good[p0]}, "a short digest": {p0: good[p0][:-1]},
                 "an upper-case digest": {p0: good[p0].upper()}}
        for what, reads in cases.items():
            t = copy.deepcopy(self.table)
            if reads is None:
                del t["members"][0]["reads"]
            else:
                t["members"][0]["reads"] = reads
            with self.subTest(what):
                self.refuses(ra.check_table, t, "cresp135", REPO, contains="census class member")
        t = copy.deepcopy(self.table)
        t["members"][0]["reads_receipted"] = {p0: {"size": 1, "mtime_ns": 1}}
        self.refuses(ra.check_table, t, "cresp135", REPO, contains="no reads_receipted")
        with mock.patch.dict(ra.CLASSES["cresp135"], census=False):     # the gate is the class's flag
            t = copy.deepcopy(self.table)
            del t["members"][0]["reads"]
            self.assertEqual(len(ra.check_table(t, "cresp135", REPO)), 1)

    def test_the_reads_are_exactly_the_argv_inputs(self):
        """read-cresp-1 (MAJOR): reads == the pinned argv file's --npz/--bkg at their --expect-*-sha256; the argv file is
        the pinned one and the table's producer_argv; the table step reads it with the members' --input-root set"""
        m0 = self.table["members"][0]
        npz, bkg = sorted(m0["reads"])[0], sorted(m0["reads"])[1]

        def edit(f):
            t = copy.deepcopy(self.table)
            f(t, t["members"][0])
            return t

        def set_(d, k, v):
            d[k] = v
        cases = {
            "the background left out of reads": lambda t, m: m["reads"].pop(bkg),
            "a read at another digest": lambda t, m: set_(m["reads"], npz, "0" * 64),
            "an extra read": lambda t, m: set_(m["reads"], "/pscratch/x.npz", "1" * 64),
            "a producer_argv not the argv file": lambda t, m: set_(m, "producer_argv", m["producer_argv"] + ["--x"]),
            "an argv file not pinned": lambda t, m: set_(m, "inputs_sha256", {}),
            "an argv file at another pin": lambda t, m: set_(m, "inputs_sha256",
                                                             {k: "0" * 64 for k in m["inputs_sha256"]}),
            "an argv file outside W": lambda t, m: set_(m, "cmd", [x.replace("{W}/", "/abs/") if x.endswith("argv.json")
                                                                   else x for x in m["cmd"]]),
            "the table step on another root": lambda t, m: set_(t["table"], "cmd", t["table"]["cmd"] + ["--input-root", "/x"]),
            "the table step on another argv file": lambda t, m: set_(t["table"], "cmd", [
                x.replace("argv.json", "argv2.json") for x in t["table"]["cmd"]]),
        }
        for what, f in cases.items():
            with self.subTest(what):
                self.refuses(ra.check_table, edit(f), "cresp135", REPO)
        self.assertEqual(len(ra.check_table(self.table, "cresp135", REPO)), 1)

    def test_the_census_argv_refusals_of_read_2(self):
        """read-cresp-2 (MAJOR): --argv-json counted in both spellings; the argv file opened only as a plain committed
        file under W; only the MP-1 S1 options; malformed shapes refuse (never crash)"""
        m0 = self.table["members"][0]
        rel = m0["cmd"][m0["cmd"].index("--argv-json") + 1]

        def edit(f):
            t = copy.deepcopy(self.table)
            f(t, t["members"][0])
            return t
        cases = {
            "--argv-json split then =": lambda t, m: m["cmd"].extend([f"--argv-json={rel}"]),
            "--argv-json = then split": lambda t, m: m["cmd"].__setitem__(m["cmd"].index("--argv-json"), f"--argv-json={rel}")
            or m["cmd"].extend(["--argv-json", rel]),
            "a traversal under {W}": lambda t, m: [m["cmd"].__setitem__(m["cmd"].index(rel), "{W}/../x/argv.json"),
                                                   m["inputs_sha256"].__setitem__("../x/argv.json", "0" * 64)],
            "inputs_sha256 not a map": lambda t, m: m.__setitem__("inputs_sha256", ["x"]),
            "a table step cmd not a list": lambda t, m: t["table"].__setitem__("cmd", "x"),
            "a table step --argv-json twice": lambda t, m: t["table"]["cmd"].extend([f"--argv-json={rel}"]),
            # the VM campaign cresp135-mut-fe574e67's survivors: a 4-character prefix that is not {W}/, and a table
            # cmd list holding a non-string
            # member AND table step, so the table step's own check (targ in files) cannot be the one that refuses
            "an --argv-json not under {W}": lambda t, m: [c.__setitem__(c.index(rel), "{X}/" + rel[4:])
                                                         for c in (m["cmd"], t["table"]["cmd"])],
            "a table step cmd with a non-string": lambda t, m: t["table"]["cmd"].insert(0, 1),
        }
        for what, f in cases.items():
            with self.subTest(what):
                self.refuses(ra.check_table, edit(f), "cresp135", REPO)
        # an argv with an extra input option (pinned and equal to producer_argv, so only the option check can refuse)
        bad = m0["producer_argv"] + ["--eavail-ratio", "/pscratch/r.npz"]
        t = edit(lambda t, m: m.__setitem__("producer_argv", bad))
        with mock.patch.object(ra, "plain_committed", lambda *a: json.dumps(bad).encode()):
            self.refuses(ra.check_table, t, "cresp135", REPO, contains="outside the census class's MP-1 S1 options")
        with mock.patch.object(ra, "plain_committed", lambda *a: json.dumps(m0["producer_argv"]).encode()):
            self.assertEqual(len(ra.check_table(self.table, "cresp135", REPO)), 1)       # the control
        # the --argv-json=<path> spelling alone is one option, as the wrapper's parser reads it (kills
        # CR-census-one-option-split-only: counting only the split form would refuse it)
        t = edit(lambda t, m: [m["cmd"].__setitem__(m["cmd"].index("--argv-json"), f"--argv-json={rel}"),
                               m["cmd"].remove(rel)])
        self.assertEqual(len(ra.check_table(t, "cresp135", REPO)), 1)

    def test_the_census_runs_for_the_class(self):
        """gates() calls census_139 for a census class: the debug pass re-hashes the member's two staged reads"""
        self.assertTrue(ra.census_class("cresp135"))
        with mock.patch.dict(ra.CLASSES["cresp135"], census=False):
            self.assertFalse(ra.census_class("cresp135"))
        for cls in ("universes", "seeds"):
            self.assertFalse(ra.census_class(cls))
        self.assertTrue(ra.census_class("universes139"))
        want = ra.census_pins(self.table["members"], [], None)
        self.assertEqual(want, self.table["members"][0]["reads"])


class Tasks(Base):
    MS = [{"name": f"m{i}"} for i in range(N_MEMBERS)]

    def test_ten_tasks_of_sixteen_and_one_of_fifteen(self):
        n = 16
        n_tasks = math.ceil(N_MEMBERS / n)
        self.assertEqual(n_tasks, 11)
        seen = []
        for k in range(n_tasks):
            got = ra.task_members(self.MS, n, k)
            self.assertEqual(len(got), 15 if k == 10 else 16)
            seen += [m["name"] for m in got]
        self.assertEqual(seen, [m["name"] for m in self.MS])        # table order, every member once

    def test_a_task_outside_the_class_refuses(self):
        for k in (11, 12, -1, 1.0, "0", None):
            with self.subTest(k=k):
                self.refuses(ra.task_members, self.MS, 16, k)

    def test_member_checks_need_exactly_the_reference_and_its_side_files(self):
        """5821e766 (read 1, F8): the evidence is bound through ensemble_data.done -- verdict PASS, a products map naming
        run.json, exactly product/<ref> as the only product npz (also the only one on disk), ONE column and ONE union;
        every named file regular, one link, no symlink, sha256 = the marker's; run.json PASS."""
        m = {"reference": "x/S1_Flux_0.npz"}
        good = member_files("S1_Flux_0")
        self.n = 0

        def world(**kw):
            self.n += 1
            return write_member(self.t / f"o{self.n}", kw.pop("files", good), **kw)
        out = world()
        res = ra.member_checks(m, out)
        self.assertTrue(res["pass"], res)
        self.assertEqual(set(res), {"done", "exact_product", "column", "union", "listing", "sums", "run_json", "digests",
                                    "pass"})
        self.assertEqual(ra.DONE_SCHEMA, "ensemble-data/1")
        cases = {"no attempt dir": (self.t / "none", "done"),
                 "no done marker": (world(done_verdict=None), "done"),
                 "a STOP marker": (world(done_verdict="STOP"), "done"),
                 "products not a map": (world(products=["run.json"]), "done"),
                 "another schema": (world(schema="ensemble-data/2"), "done"),
                 "a digest not hex64": (world(products={**{k: sha(v) for k, v in good.items()}, "run.json": "X" * 64}),
                                        "done"),
                 "no npz": (world(files={k: v for k, v in good.items() if "/ensemble-" in k}), "exact_product"),
                 "another npz": (world(files={**{k: v for k, v in good.items() if "/ensemble-" in k},
                                              "product/S1_Flux_1.npz": b"r"}), "exact_product"),
                 "two npz": (world(files={**good, "product/extra.npz": b"e"}), "listing"),
                 "a fifth product of another kind": (world(files={**good, "product/notes.txt": b"n"}), "listing"),
                 "a product outside product/": (world(files={**good, "extra.npz": b"e"}), "listing"),
                 "no SHA256SUMS": (world(sums=False), "sums"),
                 "no column": (world(files={k: v for k, v in good.items() if "columns" not in k}), "column"),
                 "two columns": (world(files={**good, "product/ensemble-columns/d.npz": b"d"}), "column"),
                 "no union": (world(files={k: v for k, v in good.items() if "union" not in k}), "union"),
                 "two unions": (world(files={**good, "product/ensemble-union/v.npz": b"v"}), "union"),
                 "run.json STOP": (world(run_verdict="STOP"), "run_json"),
                 "no run.json": (world(run_verdict=None), "run_json")}
        o = world()                                                  # an npz on disk the marker does not name
        (o / "product" / "stray.npz").write_bytes(b"s")
        cases["an unnamed npz on disk"] = (o, "listing")
        o = world()                                                  # any unnamed file under product/
        (o / "product" / "ensemble-union" / "README").write_bytes(b"s")
        cases["an unnamed file deep in product/"] = (o, "listing")
        o = world()                                                  # the marker's digest kept: the CONTENT differs
        (o / "SHA256SUMS").write_bytes(b"changed\n")
        cases["a changed SHA256SUMS"] = (o, "sums")
        o = world()                                                  # the content right: the marker's DIGEST differs
        mk = json.loads((o / ra.DONE_MARKER).read_text())
        (o / ra.DONE_MARKER).write_text(json.dumps({**mk, "sha256sums_sha256": "0" * 64}))
        cases["the marker naming another SHA256SUMS"] = (o, "sums")
        o = world()                                                  # SHA256SUMS consistent with the marker, wrong list
        raw = (o / "SHA256SUMS").read_bytes() + b"0" * 64 + b"  extra\n"
        (o / "SHA256SUMS").write_bytes(raw)
        (o / ra.DONE_MARKER).write_text(json.dumps({**json.loads((o / ra.DONE_MARKER).read_text()),
                                                    "sha256sums_sha256": sha(raw)}))
        cases["a SHA256SUMS listing more"] = (o, "sums")
        o = world()
        (self.t / f"sums{self.n}").write_bytes((o / "SHA256SUMS").read_bytes())
        (o / "SHA256SUMS").unlink()
        (o / "SHA256SUMS").symlink_to(self.t / f"sums{self.n}")
        cases["a symlinked SHA256SUMS"] = (o, "sums")
        o = world()                                                  # run.json a symlink to a PASS elsewhere
        (self.t / f"run{self.n}.json").write_bytes((o / "run.json").read_bytes())
        (o / "run.json").unlink()
        (o / "run.json").symlink_to(self.t / f"run{self.n}.json")
        cases["a symlinked run.json"] = (o, "run_json")
        o = world()                                                  # a product changed after the marker
        (o / "product" / "S1_Flux_0.npz").write_bytes(b"changed")
        cases["a changed product"] = (o, "digests")
        o = world()                                                  # a named file gone
        (o / "product" / "ensemble-union" / "u.npz").unlink()
        cases["a named file missing"] = (o, "digests")
        o = world()                                                  # the product a symlink to identical bytes
        (self.t / "same.npz").write_bytes(b"ref")
        (o / "product" / "S1_Flux_0.npz").unlink()
        (o / "product" / "S1_Flux_0.npz").symlink_to(self.t / "same.npz")
        cases["a symlinked product"] = (o, "digests")
        o = world()                                                  # a hard link elsewhere
        os.link(o / "product" / "ensemble-columns" / "c.npz", self.t / f"hard{self.n}")
        cases["a hard-linked column"] = (o, "digests")
        o = world()                                                  # a symlinked directory component
        real = self.t / "realdir"
        (o / "product" / "ensemble-union").rename(real)
        (o / "product" / "ensemble-union").symlink_to(real)
        cases["a symlinked directory"] = (o, "digests")
        o = world()                                                  # the marker itself a symlink
        (self.t / "m.done").write_bytes((o / ra.DONE_MARKER).read_bytes())
        (o / ra.DONE_MARKER).unlink()
        (o / ra.DONE_MARKER).symlink_to(self.t / "m.done")
        cases["a symlinked marker"] = (o, "done")
        o = world()
        (o / ra.DONE_MARKER).write_text("{not json")
        cases["a marker not JSON"] = (o, "done")
        for what, (out, check) in cases.items():
            with self.subTest(what=what):
                res = ra.member_checks(m, out)
                self.assertFalse(res["pass"], res)
                self.assertFalse(res[check], res)

    def test_regular_refuses_every_path_that_is_not_a_plain_file_below_base(self):
        write_member(self.t / "o", member_files("S1_Flux_0"))
        self.assertEqual(ra.regular(self.t / "o", "run.json"), self.t / "o" / "run.json")
        for rel in ("", "/etc/passwd", "../o/run.json", "product/../run.json", "./run.json", "product//x.npz",
                    "product", "missing.json"):
            with self.subTest(rel=rel):
                self.assertIsNone(ra.regular(self.t / "o", rel))


# ------------------------------------------------------------------------------- the director's requirement

class DebugPwIsolation(Base):
    """Production's table and roots cannot name the debug PW; the passes refuse the other kind of PW."""

    STAMP = "20261210T120000Z"

    def pw(self, name, marker=True, schema="ensemble-debug-pw/1", link=False):
        d = self.t / name
        d.mkdir()
        if marker:
            if link:
                (self.t / f"{name}.m").write_text(json.dumps({"schema": schema}))
                (d / ra.DEBUG_MARKER).symlink_to(self.t / f"{name}.m")
            else:
                (d / ra.DEBUG_MARKER).write_text(json.dumps({"schema": schema}))
        return d

    def guard(self, which, pw, env=None, cls="universes"):
        with mock.patch.dict(os.environ, env or {}):
            if env is None:
                os.environ.pop(ra.DRY_ENV, None)
            ra.mode_guard(SimpleNamespace(which=which, pw=pw, cls=cls))

    def test_a_superseded_class_never_runs_again(self):
        """periods139's 30 replicas ran without the KI-113 fix (DIR-RULING-PERIODFIX-NOATIME-1222): no pass of it starts;
        its table still passes check_table, which periods139r's own check needs."""
        self.assertEqual(ra.SUPERSEDED, {"periods139": "periods139r"})
        dbg, prod = (self.pw(f"ensemble-{k}arraysa-periods139-{self.STAMP}", marker=bool(k)) for k in ("debug-", ""))
        for which in ("debug", "preflight", "first", "main", "repeat"):
            with self.subTest(which), self.assertRaisesRegex(ra.Refused, "periods139 is superseded by periods139r"):
                self.guard(which, dbg if which == "debug" else prod, cls="periods139")
        self.guard("debug", self.pw(f"ensemble-debug-arraysa-periods139r-{self.STAMP}"), cls="periods139r")

    def test_the_committed_table_names_no_debug_pw(self):
        table, _ = real_table()
        bad = [s for s in json_strings(table) if ra.DEBUG_PW.search(s) or "ensemble-debug" in s]
        self.assertEqual(bad, [])
        # nor does any committed input a member names (argv.json, relocation.json, read-pins.json)
        for m in table["members"]:
            for rel in m["inputs_sha256"]:
                text = (REPO / rel).read_text()
                self.assertNotIn("ensemble-debug", text, rel)

    def test_the_committed_plan_names_no_debug_pw(self):
        plan = json.loads(PLAN_FILE.read_text())
        self.assertEqual([s for s in json_strings(plan) if "ensemble-debug" in s or ra.DEBUG_PW.search(s)], [])

    def test_the_debug_pw_pattern(self):
        for cls in ra.CLASSES:                       # each class's login name, setA's capital included (LANE 2 read 1)
            self.assertTrue(ra.DEBUG_PW.fullmatch(f"ensemble-debug-arraysa-{cls}-{self.STAMP}"), cls)
        self.assertTrue(ra.DEBUG_PW.fullmatch(f"ensemble-debug-arraysa-setA-{self.STAMP}"))
        for bad in ("ensemble-debug-arraysa-universes-20261210T1200Z", "ensemble-debug-arraysa-Universes-" + self.STAMP,
                    "ensemble-debug-arraysa-seta-" + self.STAMP, "ensemble-debug-arraysa-x-" + self.STAMP,
                    "ensemble-debug-ll5d-rerun-" + self.STAMP, "ensemble-arraysa-universes-" + self.STAMP):
            self.assertFalse(ra.DEBUG_PW.fullmatch(bad), bad)

    def test_production_passes_refuse_a_debug_pw(self):
        prod = self.pw("ensemble-arraysa-universes-prod", marker=False)
        dbg = [self.pw(f"ensemble-debug-arraysa-universes-{self.STAMP}"),          # name and marker
               self.pw("ensemble-debug-arraysa-x", marker=False),                   # the name alone
               self.pw("ensemble-debug-other", marker=False),                       # any ensemble-debug- name
               self.pw("ensemble-prod-marked"),                                    # the marker alone
               self.pw("ensemble-prod-badmarker", schema="other/1")]               # any marker file
        for which in ("preflight", "first", "main", "repeat"):
            self.guard(which, prod)
            for d in dbg:
                with self.subTest(which=which, pw=d.name):
                    self.refuses(self.guard, which, d)

    def test_the_debug_pass_refuses_a_production_pw(self):
        self.guard("debug", self.pw(f"ensemble-debug-arraysa-universes-{self.STAMP}"))
        for d in (self.pw("ensemble-arraysa-universes-prod", marker=False),
                  self.pw("ensemble-arraysa-universes-marked"),
                  self.pw(f"ensemble-debug-arraysa-universes-{self.STAMP[:-1]}"),
                  self.pw("ensemble-debug-arraysa-universes-20261210T120001Z-x"),
                  self.pw("ensemble-debug-arraysa-universes-20261210T120002Z", marker=False),
                  self.pw("ensemble-debug-arraysa-universes-20261210T120003Z", schema="other/1"),
                  self.pw("ensemble-debug-arraysa-universes-20261210T120004Z", link=True)):
            with self.subTest(pw=d.name):
                self.refuses(self.guard, "debug", d)

    def test_the_debug_pass_runs_only_in_its_own_classs_pw(self):
        """a marked debug PW of another class refuses a direct --class X --pass debug (delta read of LANE 2, MINOR)"""
        seta = self.pw(f"ensemble-debug-arraysa-setA-{self.STAMP}")
        self.guard("debug", seta, cls="setA")
        self.refuses(self.guard, "debug", seta, cls="universes", contains="ensemble-debug-arraysa-universes-<UTC>")
        uni = self.pw(f"ensemble-debug-arraysa-universes-{self.STAMP[:-2]}9Z")
        self.refuses(self.guard, "debug", uni, cls="setA", contains="ensemble-debug-arraysa-setA-<UTC>")
        self.refuses(self.guard, "debug", uni, cls="universes139")      # a class whose name extends another's

    def test_an_inherited_dry_run_switch_refuses_every_pass(self):
        dbg = self.pw(f"ensemble-debug-arraysa-universes-{self.STAMP}")
        prod = self.pw("ensemble-arraysa-universes-prod", marker=False)
        for which in ("preflight", "first", "main", "repeat", "debug"):
            for v in ("1", "0", "", "true"):
                with self.subTest(which=which, v=v):
                    self.refuses(self.guard, which, dbg if which == "debug" else prod, env={ra.DRY_ENV: v})

    def test_main_refuses_a_debug_pw_before_writing(self):
        """End to end: rc 2 and nothing written in the debug PW, for every production pass."""
        d = self.pw(f"ensemble-debug-arraysa-universes-{self.STAMP}")
        before = sorted(p.name for p in d.iterdir())
        spec = "/x:" + "a" * 64
        for which, extra in (("preflight", []), ("first", []), ("main", ["--task", "0"]), ("repeat", ["--task", "0"])):
            argv = ["--pass", which, "--class", CLS, "--pw", str(d), "--wrapper", str(REPO), "--producer", str(self.t),
                    "--table", f"{TABLE_FILE}:{'a' * 64}", "--plan", spec, "--debug-receipt", spec, *extra]
            with self.subTest(which=which), mock.patch.dict(os.environ, {}):
                os.environ.pop(ra.DRY_ENV, None)
                with mock.patch("sys.stderr"):
                    self.assertEqual(ra.main(argv), 2)
            self.assertEqual(sorted(p.name for p in d.iterdir()), before)

    def test_the_receipt_gate_takes_only_a_debug_pw_under_the_scratch_root(self):
        """The production passes read the debug receipt only from ensemble-debug-arraysa-<class>-<UTC> directly under
        the PW's parent (the scratch root)."""
        scratch = self.t / "ps"
        scratch.mkdir()
        good = scratch / f"ensemble-debug-arraysa-universes-{self.STAMP}"
        raw = b"{}"
        for d in (good, self.t / f"ensemble-debug-arraysa-universes-{self.STAMP}",
                  scratch / "deeper" / f"ensemble-debug-arraysa-universes-{self.STAMP}"):
            d.mkdir(parents=True)
            (d / ra.DEBUG_MARKER).write_text(json.dumps({"schema": "ensemble-debug-pw/1"}))
            put(d, "debug/debug-run.json", raw)
        got, ref = ra.debug_receipt_bytes(f"{good}/debug/debug-run.json:{sha(raw)}", CLS, scratch)
        self.assertEqual(got, raw)
        for d in (self.t / f"ensemble-debug-arraysa-universes-{self.STAMP}",
                  scratch / "deeper" / f"ensemble-debug-arraysa-universes-{self.STAMP}"):
            with self.subTest(pw=str(d.relative_to(self.t))):
                self.refuses(ra.debug_receipt_bytes, f"{d}/debug/debug-run.json:{sha(raw)}", CLS, scratch)


# ------------------------------------------------------------------------------------------------- parse

class Parse(Base):
    def base(self):
        return ["--class", CLS, "--pw", str(self.t), "--wrapper", str(self.t), "--producer", str(self.t),
                "--table", "t:" + "a" * 64]

    PLAN, REC = ["--plan", "p:" + "a" * 64], ["--debug-receipt", "/r:" + "a" * 64]

    def usage_error(self, argv, env=None):
        with mock.patch.dict(os.environ, env or {}), mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            if env is None:
                os.environ.pop("SLURM_ARRAY_TASK_ID", None)
            ra.parse(argv)

    def test_plan_and_receipt_on_every_pass_but_debug(self):
        b = self.base()
        for bad in (["--pass", "debug", *self.PLAN, *b], ["--pass", "debug", *self.REC, *b],
                    ["--pass", "preflight", *b], ["--pass", "preflight", *self.PLAN, *b],
                    ["--pass", "first", *self.REC, *b]):
            with self.subTest(argv=bad[:4]):
                self.usage_error(bad)
        self.assertIsNone(ra.parse(["--pass", "debug", *b]).plan)
        self.assertEqual(ra.parse(["--pass", "preflight", *self.PLAN, *self.REC, *b]).debug_receipt, "/r:" + "a" * 64)

    def test_the_task_only_on_main_and_repeat(self):
        b = [*self.base(), *self.PLAN, *self.REC]
        for which in ("preflight", "first"):
            self.usage_error(["--pass", which, "--task", "0", *b])
        self.usage_error(["--pass", "debug", "--task", "0", *self.base()])
        for which in ("main", "repeat"):
            self.usage_error(["--pass", which, *b])                               # no --task, no array id
            for v in ("", "x", "-1", "1.5"):
                self.usage_error(["--pass", which, *b], env={"SLURM_ARRAY_TASK_ID": v})
            with mock.patch.dict(os.environ, {"SLURM_ARRAY_TASK_ID": "7"}):
                self.assertEqual(ra.parse(["--pass", which, *b]).task, 7)
                self.assertEqual(ra.parse(["--pass", which, "--task", "3", *b]).task, 3)   # --task wins

    def test_the_launcher_needs_gres_none(self):
        b = ["--pass", "debug", *self.base()]
        self.assertEqual(ra.parse(b).srun, [*ra.rp.SRUN, "--gres=none"])
        self.assertNotIn("--gres=none", ra.rp.SRUN)                               # run_pilot stays FROZEN
        for bad in (json.dumps(ra.rp.SRUN), "[]", '"srun"', '["srun", 1]'):
            with self.subTest(srun=bad):
                self.usage_error([*b, "--srun-json", bad])

    def test_launch_refuses_a_launcher_without_gres_none_before_any_step(self):
        with mock.patch.object(ra.rp, "launch", side_effect=AssertionError("launched")):
            self.refuses(ra.launch, ["x"], self.t / "log", list(ra.rp.SRUN), "py", "m")

    def test_an_unknown_class_or_pass_is_a_usage_error(self):
        b = self.base()
        self.usage_error(["--pass", "debug", *[x if x != CLS else "spectators" for x in b]])
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("SLURM_ARRAY_TASK_ID", None)
            self.assertEqual(ra.parse(["--pass", "debug", *[x if x != CLS else "seeds" for x in b]]).cls, "seeds")
        self.usage_error(["--pass", "fetch", *b])
        self.usage_error(["--pas", "debug", *b])                                  # no abbreviations


# -------------------------------------------------------------------------------------------------- the plan

class Plan(Base):
    def setUp(self):
        super().setUp()
        self.basis = put(self.t, "basis.txt", b"pilot-c REAL SUBMIT VERDICT (the test's reading): PASS by the stated rule (2026-12-10).\n")
        self.members = [{"name": f"m{i}"} for i in range(N_MEMBERS)]

    def plan(self, **over):
        plan = json.loads(PLAN_FILE.read_text())
        s = plan["classes"][CLS]
        s.update(cap_node_h=19.5, array_max_concurrent=4, scratch_need_kib=1000, basis=self.basis)
        s.update(over)
        plan["gates"] = {"pilot_pass": self.basis}
        return plan

    def check(self, plan):
        with mock.patch.object(ra, "debug_gate", lambda *a, **k: {"pass": True}):
            return ra.check_plan(plan, CLS, self.members, {"sha256": "t"}, {}, self.t, "R")

    def test_the_committed_plan_passes_with_its_real_basis_and_pilot_gate(self):
        """The plan as committed (filled at the director's ruling, 6decb706): every field bound, the basis and the pilot
        verdict re-hash in the repository, held 19.5 node-h of 11 tasks within the 20.0 reservation and cap."""
        plan = json.loads(PLAN_FILE.read_text())
        with mock.patch.object(ra, "debug_gate", lambda *a, **k: {"pass": True}):
            out = ra.check_plan(plan, CLS, self.members, {"sha256": "t"}, {}, REPO, "R")
        self.assertEqual((out["n_tasks"], out["held_node_h"]), (11, 19.5))
        self.assertTrue(out["gates"]["pilot_pass"]["pass"])
        self.assertEqual([k for k in ra.SET_FIELDS if plan["classes"][CLS][k] is None], [])

    def test_a_filled_plan_holds_the_full_limits_of_eleven_tasks(self):
        out = self.check(self.plan())
        s = json.loads(PLAN_FILE.read_text())["classes"][CLS]
        secs = {k: sum(int(x) * f for x, f in zip(s[k].split(":"), (3600, 60, 1)))
                for k in ("time_limit", "repeat_time_limit", "first_time_limit")}
        self.assertEqual(out["n_tasks"], 11)
        self.assertEqual(out["n_members"], N_MEMBERS)
        self.assertEqual(out["held_node_h"],
                         round((secs["first_time_limit"] + 11 * (secs["time_limit"] + secs["repeat_time_limit"])) / 3600,
                               3))
        self.assertEqual(out["held_node_h"], 19.5)

    def test_check_plan_applies_the_cap(self):
        self.refuses(self.check, self.plan(cap_node_h=19.499), contains="cap")
        self.refuses(self.check, self.plan(reservation_node_h=19.4), contains="reservation")
        self.refuses(self.check, self.plan(members_per_task=15, reservation_node_h=30), contains="cap")  # 12 tasks

    def test_every_null_field_refuses(self):
        for k in ra.SET_FIELDS:
            with self.subTest(field=k):
                self.refuses(self.check, self.plan(**{k: None}), contains="UNBOUND")

    def test_a_field_of_the_wrong_type_or_form_refuses(self):
        for k, bad in (("members_per_task", 0), ("members_per_task", "16"), ("members_per_task", 16.0),
                       ("array_max_concurrent", 0), ("array_max_concurrent", "4"),
                       ("scratch_need_kib", 0), ("scratch_need_kib", -1), ("scratch_need_kib", 1.5),
                       ("run_tag", "UNI"), ("run_tag", "u-n"), ("run_tag", ""), ("run_tag", "a" * 17),
                       ("time_limit", "75:00"), ("repeat_time_limit", 1800)):
            with self.subTest(field=k, value=bad):
                self.refuses(self.check, self.plan(**{k: bad}))

    def test_the_plan_schema_note_and_exact_held(self):
        """a799b536 (read 3): the plan's schema and a string note; the held node-h exact at 3 decimals."""
        plan = self.plan()
        plan["schema"] = "ensemble-arrays-a-plan/0"
        self.refuses(self.check, plan, contains="wrong type or form")
        plan = self.plan()
        plan["note"] = None
        self.refuses(self.check, plan, contains="wrong type or form")
        room = dict(cap_node_h=20.0, reservation_node_h=20.0)
        self.refuses(self.check, self.plan(first_time_limit="00:15:01", **room), contains="exact")
        self.refuses(self.check, self.plan(time_limit="01:15:01", **room), contains="exact")
        self.assertEqual(self.check(self.plan(first_time_limit="00:15:36", **room))["held_node_h"], 19.51)  # 36 s

    def test_a_boolean_is_not_a_count(self):
        """FINDING F1 (66732ff3): check_plan's isinstance(x, int) admits True as 1 for members_per_task,
        array_max_concurrent and scratch_need_kib (cap_gate refuses a bool n_tasks; the plan check should too)."""
        for k in ("members_per_task", "array_max_concurrent", "scratch_need_kib"):
            with self.subTest(field=k):
                self.refuses(self.check, self.plan(**{k: True}), contains="wrong type")

    def test_the_gates_are_exactly_pilot_pass(self):
        for gates in ({}, {"pilot_pass": self.basis, "other": self.basis}, {"other": self.basis}):
            plan = self.plan()
            plan["gates"] = gates
            with self.subTest(gates=sorted(gates)):
                self.refuses(self.check, plan)

    def test_the_basis_must_be_committed(self):
        self.refuses(self.check, self.plan(basis={"path": "basis.txt", "sha256": "0" * 64}))
        self.refuses(self.check, self.plan(basis={"path": str(self.t / "basis.txt"), "sha256": self.basis["sha256"]}))
        self.refuses(self.check, self.plan(basis={"path": "../basis.txt", "sha256": self.basis["sha256"]}))

    def test_the_pilot_gate_reads_the_committed_verdict(self):
        ref = json.loads(PLAN_FILE.read_text())["gates"]["pilot_pass"]
        self.assertTrue(ra.pilot_gate(ref, REPO)["pass"])
        self.refuses(ra.pilot_gate, {**ref, "sha256": "0" * 64}, REPO)
        for i, text in enumerate((b"pilot-c REAL SUBMIT VERDICT: STOP\n", b"PASS by the stated rule\n", b"",
                                  b"x\npilot-c REAL SUBMIT VERDICT: PASS by the stated rule\n",
                                  # a799b536 (read 3, #9): line 1 is exactly the affirmative verdict
                                  b"pilot-c REAL SUBMIT VERDICT: PASS by the stated rule\n",
                                  b"pilot-c REAL SUBMIT VERDICT (x): PASS by the stated rule (2026-12-10). not\n",
                                  b"pilot-c REAL SUBMIT VERDICT (x): NOT PASS by the stated rule (2026-12-10).\n",
                                  b"pilot-c REAL SUBMIT VERDICT (x): PASS by the stated rule (12/10/2026).\n")):
            with self.subTest(text=text[:30]):
                self.refuses(ra.pilot_gate, put(self.t, f"v{i}.txt", text), self.t)

    def test_check_plan_applies_the_pilot_and_debug_gates(self):
        seen = []
        with mock.patch.object(ra, "debug_gate", lambda ref, *a, **k: seen.append((ref, k)) or {"pass": True}):
            out = ra.check_plan(self.plan(), CLS, self.members, {"sha256": "t"}, {}, self.t, "R", scratch=self.t,
                                slurm=True)
        self.assertEqual(out["gates"], {"pilot_pass": {"pass": True, "path": "basis.txt"}, "debug_run": {"pass": True}})
        self.assertEqual(seen, [("R", {"scratch": self.t, "slurm": True, "plan_sha256": None})])
        seen.clear()
        with mock.patch.object(ra, "debug_gate", lambda ref, *a, **k: seen.append((ref, k)) or {"pass": True}):
            ra.check_plan(self.plan(), CLS, self.members, {"sha256": "t"}, {}, self.t, "R", plan_sha256="p" * 64)
        self.assertEqual(seen[0][1]["plan_sha256"], "p" * 64)
        plan = self.plan()
        plan["gates"]["pilot_pass"] = put(self.t, "stop.txt", b"pilot-c REAL SUBMIT VERDICT: STOP\n")
        self.refuses(self.check, plan)

    @property
    def W(self):
        return self.t / "ps" / "pw" / "deploy" / "wrapper"

    @property
    def P(self):
        return self.t / "ps" / "pw" / "deploy" / f"producer-{'p' * 40}"

    def gates_world(self, table_path=None, plan_path=None, wrapper=None, producer=None, cls=CLS):
        """ra.gates with every check but the path bindings mocked; returns (call, seen). self.table_classes collects
        the class each committed_table call checks."""
        seen = []
        self.table_classes = []
        self.P.mkdir(parents=True, exist_ok=True)
        pw = self.t / "ps" / "pw"
        for f in (pw / "tables" / ra.table_name(cls), self.W / ra.PKG / "plan.json"):
            if not f.exists() and not f.parent.is_symlink():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("{}")
        tp = table_path or pw / "tables" / ra.table_name(cls)
        pp = plan_path or self.W / ra.PKG / "plan.json"

        def load(spec, schema):
            return ({"members": [], "producer_commit": "p" * 40}, {"path": str(tp), "sha256": "t" * 64}) \
                if schema == ra.TABLE_SCHEMA else \
                ({}, {"path": str(pp), "sha256": "p" * 64})
        patches = [mock.patch.object(ra, "load_named", load),
                   mock.patch.object(ra, "committed_table", lambda *x: seen.append("TABLE") or self.table_classes.append(x[2])),
                   mock.patch.object(ra, "check_table", lambda *x: []),
                   mock.patch.object(ra, "check_inputs", lambda *x: None),
                   mock.patch.object(ra, "check_producer", lambda *x: None),
                   mock.patch.object(ra, "TRUTHS_SHA", {"p" * 40: None}),
                   mock.patch.object(ra, "check_reads", lambda *x: 0),
                   mock.patch.object(ra, "debug_plan", lambda *x: seen.append(("DEBUG_PLAN", x)) or {"sha256": "c"}),
                   mock.patch.object(ra, "check_plan", lambda *x, **k: seen.append((x[-1], k)) or {})]

        def call(which, receipt="SPEC"):
            for p in patches:
                p.start()
            try:
                return ra.gates(SimpleNamespace(table=f"{tp}:{'t' * 64}", plan=f"{pp}:{'p' * 64}" if which != "debug"
                                                else None, which=which, cls=cls, wrapper=wrapper or self.W,
                                                producer=producer or self.P,
                                                debug_receipt=receipt, pw=pw))
            finally:
                for p in patches:
                    p.stop()
        return call, seen

    def test_gates_hands_check_plan_the_receipt_and_sacct_only_at_the_preflight(self):
        call, seen = self.gates_world()
        for which in ("preflight", "first", "main", "repeat"):
            call(which)
        g = call("debug", receipt=None)
        self.assertIsNone(g["plan"])
        self.assertEqual(g["debug_plan"], {"sha256": "c"})
        self.assertEqual(seen, [x for w in ("preflight", "first", "main", "repeat")
                                for x in ("TABLE", ("SPEC", {"scratch": self.t / "ps", "slurm": w == "preflight",
                                                             "plan_sha256": "p" * 64}))]
                         + ["TABLE", ("DEBUG_PLAN", (self.W, CLS, 0))])

    def test_gates_run_the_census_for_a_census_class_on_every_pass(self):
        """read-cresp-1 (MINOR): gates() itself calls census_139 for cresp135 (its debug, preflight and later passes) and
        adds its rows to n_reads; never for a receipted DEF 135 class"""
        for cls, want in (("cresp135", True), ("seeds", False), ("universes", False)):
            for which in ("debug", "preflight", "first", "main", "repeat"):
                with self.subTest(cls=cls, which=which):
                    calls = []
                    call, seen = self.gates_world(cls=cls)
                    with mock.patch.object(ra, "census_139", lambda a, *x: calls.append(a.which) or {"/r": {}, "/s": {}}):
                        g = call(which, receipt=None if which == "debug" else "SPEC")
                    self.assertEqual(calls, [which] if want else [])
                    self.assertEqual((g["census"] is not None, g["n_reads"]), (want, 2 if want else 0))

    def test_gates_bind_the_seeds_class_to_its_own_table(self):
        """VM seeds-mut (fda47cdb): the gates for class seeds take the PW's tables/arrays-a-seeds.json and check it
        against the seeds line of the committed SHA256SUMS; the universes table never stands in"""
        for which in ("debug", "preflight", "main"):
            with self.subTest(which=which):
                call, seen = self.gates_world(cls="seeds")
                call(which, receipt=None if which == "debug" else "SPEC")
                self.assertEqual(self.table_classes, ["seeds"])
                uni = self.t / "ps" / "pw" / "tables" / ra.table_name(CLS)
                uni.write_text("{}")
                call, seen = self.gates_world(cls="seeds", table_path=uni)
                self.refuses(call, which, contains="table")
                self.assertEqual(self.table_classes, [])

    def test_gates_take_only_the_pws_table_and_the_deploys_plan(self):
        """5821e766: --table must be <pw>/tables/<TABLE_NAME> (the login's copy); off the debug pass --plan must be
        <wrapper>/<PKG>/plan.json (the deploy's committed plan)."""
        for which in ("debug", "preflight", "first", "main", "repeat"):
            for tp in (self.t / "elsewhere" / ra.table_name(CLS), self.t / "ps" / "pw" / "tables" / "other.json",
                       self.t / "ps" / "pw" / ra.table_name(CLS), self.t / "ps" / "pw2" / "tables" / ra.table_name(CLS)):
                with self.subTest(which=which, table=str(tp)):
                    call, seen = self.gates_world(table_path=tp)
                    self.refuses(call, which, contains="table")
                    self.assertEqual(seen, [])
        for which in ("preflight", "first", "main", "repeat"):
            for pp in (self.t / "plan.json", self.W / ra.PKG / "plan2.json", self.t / "x" / ra.PKG / "plan.json"):
                with self.subTest(which=which, plan=str(pp)):
                    call, seen = self.gates_world(plan_path=pp)
                    self.refuses(call, which, contains="plan")
                    self.assertNotIn("SPEC", [x[0] for x in seen if isinstance(x, tuple)])
        # 97cc04d2 (read 2): checked by path BEFORE any read; a symlink at or below either base refuses
        call, seen = self.gates_world()
        self.assertIsNotNone(call("debug", receipt=None))
        tab = self.t / "ps" / "pw" / "tables" / ra.table_name(CLS)
        (self.t / "elsewhere.json").write_text("{}")
        tab.unlink()
        tab.symlink_to(self.t / "elsewhere.json")
        for which in ("debug", "first"):
            with self.subTest(link="the table", which=which):
                call, seen = self.gates_world()
                self.refuses(call, which, contains="table")
                self.assertEqual(seen, [])
        tab.unlink()
        tab.write_text("{}")
        plan = self.W / ra.PKG / "plan.json"
        plan.unlink()
        plan.symlink_to(self.t / "elsewhere.json")
        call, seen = self.gates_world()
        self.refuses(call, "main", contains="plan")
        self.assertEqual(seen, [])
        plan.unlink()
        plan.write_text("{}")
        tables = self.t / "ps" / "pw" / "tables"
        (self.t / "real-tables").mkdir()
        tab.rename(self.t / "real-tables" / ra.table_name(CLS))
        tables.rmdir()
        tables.symlink_to(self.t / "real-tables")            # a symlinked tables/ dir
        call, seen = self.gates_world()
        self.refuses(call, "debug", contains="table")
        self.assertEqual(seen, [])

    def test_a_table_or_plan_with_a_second_link_refuses_before_any_read(self):
        """regular(): a table or plan with a second hard link resolves to the right path, yet is not a plain file of
        its base (its bytes can change through the other name); it refuses before any read."""
        call, seen = self.gates_world()
        self.assertIsNotNone(call("debug", receipt=None))
        tab = self.t / "ps" / "pw" / "tables" / ra.table_name(CLS)
        os.link(tab, self.t / "table-2nd-link")
        for which in ("debug", "first"):
            with self.subTest(link="the table", which=which):
                call, seen = self.gates_world()
                self.refuses(call, which, contains="table")
                self.assertEqual(seen, [])
        (self.t / "table-2nd-link").unlink()
        plan = self.W / ra.PKG / "plan.json"
        os.link(plan, self.t / "plan-2nd-link")
        call, seen = self.gates_world()
        self.refuses(call, "main", contains="plan")
        self.assertEqual(seen, [])

    def test_gates_take_only_this_pws_own_deploy(self):
        """a799b536 (read 3, #7): --wrapper resolves to <pw>/deploy/wrapper; --producer is <pw>/deploy/producer-<the
        table's producer commit>; both before any read."""
        other = self.t / "ps" / "pw2" / "deploy"
        (other / "wrapper").mkdir(parents=True)
        (other / f"producer-{'p' * 40}").mkdir()
        cases = {"another PW's wrapper": dict(wrapper=other / "wrapper"),
                 "another PW's producer": dict(producer=other / f"producer-{'p' * 40}"),
                 "a producer of another commit": dict(producer=self.P.parent / f"producer-{'q' * 40}"),
                 "a producer not so named": dict(producer=self.P.parent / ("x" * 40)),
                 "the wrapper as producer": dict(producer=self.W)}
        for what, kw in cases.items():
            for which in ("debug", "main"):
                with self.subTest(what=what, which=which):
                    call, seen = self.gates_world(**kw)
                    self.refuses(call, which)
                    self.assertEqual(seen, [])
        link = self.t / "ps" / "pw" / "deploy" / "wlink"
        call, _ = self.gates_world()
        link.symlink_to(other / "wrapper")
        call, seen = self.gates_world(wrapper=link)
        self.refuses(call, "debug", contains="wrapper")
        call, seen = self.gates_world()
        self.assertIsNotNone(call("debug", receipt=None))

    def test_every_pass_checks_the_producers_truths_module(self):
        """KI 152: gates holds the clone to the digest recorded for the table's producer"""
        for which in ("debug", "preflight", "main"):
            with self.subTest(which):
                call, _ = self.gates_world()
                put(self.P, ra.TRUTHS, b"not in this commit")
                self.refuses(call, which, contains="has no such file")
                (self.P / ra.TRUTHS).unlink()

    def test_a_symlinked_producer_of_this_pw_refuses(self):
        """NIT (a799b536): the comment says wrapper AND producer are compared RESOLVED, but --producer is compared by
        its parent and name only: <pw>/deploy/producer-<c> may be a link to another tree's clone (check_producer then
        re-hashes the pinned files through it, so only the comment's claim is at stake)."""
        call, _ = self.gates_world()
        elsewhere = self.t / "other-clone"
        elsewhere.mkdir()
        self.P.rmdir()
        self.P.symlink_to(elsewhere)
        call, seen = self.gates_world()
        self.refuses(call, "debug", contains="producer")

    def test_the_plan_has_exactly_its_keys_and_the_class_exactly_its_fields(self):
        """5821e766 (read 1, F3): an extra class field (n_tasks, held_node_h) could shadow a computed value."""
        for extra in ("n_tasks", "held_node_h", "n_members", "gates", "x"):
            with self.subTest(extra=extra):
                self.refuses(self.check, self.plan(**{extra: 1}), contains="fields")
        plan = self.plan()
        del plan["classes"][CLS]["run_tag"]
        self.refuses(self.check, plan, contains="fields")
        for k in ("schema", "note"):
            plan = self.plan()
            del plan[k]
            with self.subTest(missing=k):
                self.refuses(self.check, plan, contains="keys")
        plan = self.plan()
        plan["extra"] = 1
        self.refuses(self.check, plan, contains="keys")
        out = self.check(self.plan())
        self.assertEqual(set(out), {*ra.SET_FIELDS, "n_members", "n_tasks", "held_node_h", "gates"})

    def test_the_debug_pass_prices_the_committed_plan(self):
        """5821e766: the smoke never runs at an M whose committed plan could not be submitted."""
        out = ra.debug_plan(REPO, CLS, N_MEMBERS)
        self.assertEqual(out, {"path": str(REPO / ra.PKG / "plan.json"), "sha256": sha(PLAN_FILE.read_bytes()),
                               "n_tasks": 11, "held_node_h": 19.5})

        def wrapper(n, **over):
            plan = json.loads(PLAN_FILE.read_text())
            plan["classes"][CLS].update(over)
            put(self.t / f"w{n}", f"{ra.PKG}/plan.json", json.dumps(plan).encode())
            for ref in (plan["gates"]["pilot_pass"], json.loads(PLAN_FILE.read_text())["classes"][CLS]["basis"]):
                put(self.t / f"w{n}", ref["path"], (REPO / ref["path"]).read_bytes())
            return self.t / f"w{n}"
        for i, (over, why) in enumerate((({"time_limit": None}, "UNBOUND"), ({"cap_node_h": 19.4}, "cap"),
                                         ({"members_per_task": 15}, "over"), ({"n_tasks": 1}, "fields"),
                                         ({"members_per_task": True}, None)), start=1):
            with self.subTest(over=over):
                self.assertRaises((ra.Refused, TypeError, ValueError), ra.debug_plan, wrapper(i, **over), CLS,
                                  N_MEMBERS)
                if why:
                    self.refuses(ra.debug_plan, wrapper(i, **over), CLS, N_MEMBERS, contains=why)
        w = wrapper(9)
        plan = json.loads((w / ra.PKG / "plan.json").read_text())
        plan["schema"] = "other/1"
        (w / ra.PKG / "plan.json").write_text(json.dumps(plan))
        self.refuses(ra.debug_plan, w, CLS, N_MEMBERS, contains="schema")
        self.assertEqual(ra.debug_plan(wrapper(10), CLS, N_MEMBERS)["n_tasks"], 11)   # the fixture itself passes

    def test_the_debug_pass_runs_every_plan_check_but_the_receipt(self):
        """97cc04d2 (read 2, #8): debug_plan and check_plan share plan_fields -- types, the basis committed, the pilot
        gate -- and the plan must be a plain committed file of the deploy."""
        def wrapper(n, pilot=None, basis=None, **over):
            plan = json.loads(PLAN_FILE.read_text())
            plan["classes"][CLS].update(over)
            w = self.t / f"v{n}"
            for ref, text in ((plan["gates"]["pilot_pass"], None), (plan["classes"][CLS]["basis"], basis)):
                put(w, ref["path"], text if text is not None else (REPO / ref["path"]).read_bytes())
            if pilot is not None:                     # a committed verdict file (its sha matches) that is not a PASS
                plan["gates"]["pilot_pass"] = put(w, "pilot-verdict.txt", pilot)
            put(w, f"{ra.PKG}/plan.json", json.dumps(plan).encode())
            return w
        for i, (kw, why) in enumerate(((dict(members_per_task=True), "type"), (dict(array_max_concurrent="4"), None),
                                       (dict(run_tag="UNI"), None),
                                       (dict(pilot=b"pilot-c REAL SUBMIT VERDICT: STOP\n"), None),
                                       (dict(basis=b"another basis\n"), None)), start=1):
            with self.subTest(kw=list(kw)):
                self.refuses(ra.debug_plan, wrapper(i, **kw), CLS, N_MEMBERS, contains=why)
        w = wrapper(20)
        real = w / ra.PKG / "plan.json"
        (self.t / "plan-elsewhere.json").write_bytes(real.read_bytes())
        real.unlink()
        real.symlink_to(self.t / "plan-elsewhere.json")
        self.refuses(ra.debug_plan, w, CLS, N_MEMBERS, contains="plain")


# --------------------------------------------------------------------------------------------------- reads

class Reads(Base):
    """check_reads: every receipted read, read pin and absolute cmd token against the 36 protected paths; the
    receipted reads' size and mtime_ns; the blinding rule."""

    def setUp(self):
        super().setUp()
        self.prot = self.t / "prot"
        self.roots = [str(self.prot / f"p{i}") for i in range(36)]
        f = self.t / "inputs" / "a.npz"
        f.parent.mkdir()
        f.write_bytes(b"a")
        st = os.lstat(f)
        self.read = {str(f): {"size": st.st_size, "mtime_ns": st.st_mtime_ns}}
        self.table = {"fence": {"path": "f", "sha256": "0" * 64},
                      "table": {"cmd": ["{W}/e.py", "--table", "{TABLE}", "--out-root", "{ROOT}"]}}

    def member(self, **over):
        m = {"name": "m", "cmd": ["{W}/e.py", "--out", "{OUT}", "--input-root", str(self.t / "inputs")],
             "reads_receipted": dict(self.read), "read_pins": {}}
        m.update(over)
        return m

    def check(self, *members):
        with mock.patch.object(ra.rp, "fence_roots", lambda w, f: self.roots):
            return ra.check_reads(self.table, list(members), self.t, self.t, CLS)

    def test_a_clean_member_passes_and_counts_its_reads(self):
        self.assertEqual(self.check(self.member(), self.member(name="n")), 2)

    def test_a_protected_read_pin_or_absolute_token_refuses(self):
        p = str(self.prot / "p7" / "x.npz")
        self.refuses(self.check, self.member(read_pins={p: "0" * 64}), contains="protected")
        self.refuses(self.check, self.member(cmd=["{W}/e.py", "--in", p]), contains="protected")
        self.refuses(self.check, self.member(cmd=["{W}/e.py", "--in", str(self.prot / "p7")]), contains="protected")

    def test_read_pins_of_another_type_refuse(self):
        """a799b536 (F4 follow-up): a non-map read_pins is refused, never read as absent (that would drop pins)."""
        for pins in ([str(self.prot / "p7")], "x", 5):
            with self.subTest(pins=pins):
                self.refuses(self.check, self.member(read_pins=pins), contains="not a map")

    def test_a_protected_receipted_read_refuses_before_it_is_stat(self):
        p = str(self.prot / "p7" / "x.npz")                           # never stat: it does not exist here
        self.refuses(self.check, self.member(reads_receipted={p: {"size": 1, "mtime_ns": 1}}), contains="protected")

    def test_a_protected_path_spelled_another_way_refuses(self):
        """fence_hit normalizes a path token and its --opt=value value: '..', '.', '//' spellings of a protected path
        are hits though the root's text does not appear in them."""
        for spelled in (f"{self.t}/inputs/../prot/p7/x.npz", f"{self.t}/prot/./p7/x.npz", f"{self.t}/prot//p7",
                        f"{self.t}/inputs/../prot/p7"):
            for tok in (spelled, f"--in={spelled}"):
                with self.subTest(tok=tok[-40:]):
                    self.assertTrue(ra.fence_hit(tok, self.roots))
                    self.refuses(self.check, self.member(cmd=["{W}/e.py", tok]), contains="protected")

    def test_a_protected_path_as_an_option_value_refuses(self):
        """FINDING F2 (66732ff3): check_reads tests only tokens that START with '/', so '--in=<protected path>' is
        never fence-checked (the cov2d substring rule binding 2 adopted, 2026-12-09, refuses it)."""
        p = str(self.prot / "p7" / "x.npz")
        self.refuses(self.check, self.member(cmd=["{W}/e.py", f"--in={p}"]), contains="protected")

    def test_a_protected_path_inside_a_list_value_refuses(self):
        """FINDING F2b (6decb706): fence_hit's embedded rule takes a root only before '/' or the end, so a root ended by
        ',', ':', ';', whitespace or a quote (a list value) is missed; binding 2's rule (cov2d, 2026-12-09) refuses
        all of these."""
        p = str(self.prot / "p7")
        for tok in (f"--in={p},/other", f"--in={p}:/other", f"--in={p};x", f"--in='{p}'", f'"{p}"', f"a {p} b",
                    f"{p},", f"{p}:"):
            with self.subTest(tok=tok):
                self.refuses(self.check, self.member(cmd=["{W}/e.py", tok]), contains="protected")

    def test_a_sibling_name_of_a_root_is_not_a_hit(self):
        for tok in (str(self.prot / "p1x" / "y"), f"--in={self.prot / 'p1x'}", str(self.prot / "p1") + "x", "/OUT/x"):
            with self.subTest(tok=tok):
                self.assertEqual(self.check(self.member(cmd=["{W}/e.py", tok])), 1)

    def test_a_token_that_only_starts_like_a_dummy_is_still_checked(self):
        """FINDING F3 (66732ff3): the dummy exclusion is a string prefix, not a path component: an absolute token
        '/ROOTS/...' or '/OUTPUT/...' skips the fence check because it starts with '/ROOT' or '/OUT'."""
        self.roots[0] = "/OUTPUT"
        self.refuses(self.check, self.member(cmd=["{W}/e.py", "--in", "/OUTPUT/x.npz"]), contains="protected")

    def json_member(self, rel, doc, raw=None):
        f = self.t / "w" / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(raw if raw is not None else json.dumps(doc).encode())
        return f

    def test_a_protected_path_inside_a_committed_json_the_cmd_names_refuses(self):
        """5821e766: the producer's real arguments live in the argv/read-pin JSON a cmd token names, so every string of
        it is fence-checked, through --opt=value too."""
        p = str(self.prot / "p3" / "x.npz")
        for i, doc in enumerate(([p], {"in": p}, {"a": {"b": [1, f"--in={p}"]}}, {p: 1}, {"x": f"a,{p}"})):
            f = self.json_member(f"argv{i}.json", doc)
            for tok in (str(f), f"--argv-json={f}"):
                with self.subTest(doc=doc, tok=tok[:12]):
                    self.refuses(self.check, self.member(cmd=["{W}/e.py", tok]), contains="protected")
        g = self.json_member("cfg.json", {"in": p})                 # any other --opt=<x>.json takes its value
        self.refuses(self.check, self.member(cmd=["{W}/e.py", f"--config={g}"]), contains="protected")
        clean = self.json_member("clean.json", {"in": "/elsewhere/x", "n": 1})
        self.assertEqual(self.check(self.member(cmd=["{W}/e.py", str(clean)])), 1)

    def test_a_json_argument_outside_the_deploy_or_not_plain_refuses(self):
        """97cc04d2 (read 2, #1): an absolute *.json token must be a regular file below the wrapper, no symlink, else
        Refused -- checked by path before it is opened. A relative or non-.json token is not a JSON argument."""
        p = str(self.prot / "p3" / "x.npz")
        w = self.t / "w"
        out = self.t / "outside.json"
        out.write_text(json.dumps(["/clean"]))
        inside = self.json_member("in.json", ["/clean"])
        (w / "link.json").symlink_to(out)
        (w / "d").mkdir()
        (w / "dlink").symlink_to(w / "d")
        (w / "d" / "x.json").write_text("[]")
        os.link(inside, self.t / "hard.json")
        for tok in (str(out), f"--argv-json={out}", str(w / "link.json"), str(w / "dlink" / "x.json"),
                    str(w / "missing.json"), str(w / ".." / "outside.json"), str(inside)):
            with self.subTest(tok=tok[-24:]):
                self.refuses(ra.json_named, [tok], w)
        self.assertEqual(ra.json_named([str(w / "d" / "x.json")], w), [])
        self.refuses(ra.json_named, ["rel/x.json"], w)               # a799b536: absolute only
        self.json_member("argv.txt", None, raw=p.encode())
        self.assertEqual(ra.json_named([str(w / "argv.txt")], w), [])    # not a .json token, no JSON option

    def test_every_json_options_value_is_read_in_either_form(self):
        """a799b536 (read 3, #1): every value of --argv-json, --relocation and --read-pins, as `--opt v` or `--opt=v`,
        whatever its suffix; a value is not counted twice; a JSON object with a repeated key refuses."""
        p = str(self.prot / "p3" / "x.npz")
        w = self.t / "w"
        f = self.json_member("argv.txt", {"in": p})                      # no .json suffix: read as an option's value
        for opt in ra.JSON_OPTS:
            for toks in ([opt, str(f)], [f"{opt}={f}"]):
                with self.subTest(toks=toks):
                    self.assertIn(p, ra.json_named(toks, w))
        clean = self.json_member("c.json", {"in": "/x"})
        self.assertEqual(ra.json_named(["--argv-json", str(clean)], w).count("/x"), 1)   # once, not twice
        for opt in ra.JSON_OPTS:
            with self.subTest(dangling=opt):
                self.refuses(ra.json_named, ["e.py", opt], w)
        dup = self.json_member("dup.json", None, raw=b'{"in": "/x", "in": "' + p.encode() + b'"}')
        self.refuses(ra.json_named, [str(dup)], w)
        deep = self.json_member("deep.json", None, raw=b'{"a": {"k": 1, "k": 2}}')
        self.refuses(ra.json_named, ["--read-pins", str(deep)], w)

    def test_a_relocation_maps_keys_are_excepted_and_its_values_tested(self):
        p = str(self.prot / "p3" / "x.npz")
        f = self.json_member("m/relocation.json", {"reference": {p: "/staged/x.npz"}})
        self.assertEqual(self.check(self.member(cmd=["{W}/e.py", str(f)])), 1)         # a key: never opened
        f = self.json_member("n/relocation.json", {"reference": {"/orig/x.npz": p}})
        self.refuses(self.check, self.member(cmd=["{W}/e.py", str(f)]), contains="protected")
        for i, doc in enumerate(([p], {"reference": [p]}, {"reference": {"/o": 1}}, {"reference": "x"},
                                 {"reference": {"/o": {"nested": p}}}, "x")):
            g = self.json_member(f"bad{i}/relocation.json", doc)
            with self.subTest(doc=doc):
                self.refuses(self.check, self.member(cmd=["{W}/e.py", str(g)]), contains="relocation")

    def test_the_table_steps_command_is_fence_checked(self):
        """97cc04d2 (read 2, #1): the table step reads too -- its cmd and the JSON it names go through fence_hit."""
        p = str(self.prot / "p4")
        for i, extra in enumerate(([f"--in={p}"], [f"{p},x"])):
            with self.subTest(extra=extra):
                self.table["table"]["cmd"] = ["{W}/e.py", "--table", "{TABLE}", *extra]
                self.refuses(self.check, self.member(), contains="protected")
        f = self.json_member("t/argv.json", {"in": p})
        self.table["table"]["cmd"] = ["{W}/e.py", str(f)]
        self.refuses(self.check, self.member(), contains="protected")
        self.table["table"]["cmd"] = ["{W}/e.py", "--table", "{TABLE}"]
        self.assertEqual(self.check(self.member()), 1)

    def test_binding_2s_name_characters(self):
        """5821e766's fence_hit = binding 2's embeds rule: a root anywhere, unless the next character continues a name."""
        r = str(self.prot / "p5")
        self.assertEqual(ra.NAME_CHARS, frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._+~-"))
        for tok in (f"-I{r}", f"root://h/{r}", f"{r}?q", f"{r}#x", f"{r}@1", f"{r}=1", f"{r}\t", f"{r})", f"x{r}x,{r}"):
            with self.subTest(hit=tok):
                self.assertTrue(ra.fence_hit(tok, self.roots))
        for tok in (f"{r}.bak", f"{r}x", f"{r}_1", f"{r}-2", f"{r}+", f"{r}~", f"{r}0"):
            with self.subTest(miss=tok):
                self.assertFalse(ra.fence_hit(tok, self.roots))

    def test_the_real_table_names_no_protected_path(self):
        """The committed table and every committed JSON its members name, against the real 36-root fence: 0 hits once
        the relocation maps' KEYS (recorded original paths, never opened) are excepted as json_named excepts them; the
        exception covers exactly those keys (350 = 175 members x bank + flux_universe_file)."""
        table, _ = real_table()
        roots = ra.rp.fence_roots(REPO, table["fence"])
        self.assertEqual(len(roots), 36)
        reloc_keys = [k for m in table["members"] for v in (m.get("relocation") or {}).values() for k in v]
        self.assertEqual(len(reloc_keys), 350)
        bare = copy.deepcopy(table)
        for m in bare["members"]:
            m["relocation"] = {f: list(v.values()) for f, v in (m.get("relocation") or {}).items()}
        toks = list(json_strings(bare))
        for m in table["members"]:
            toks += ra.json_named([str(t).replace("{W}", str(REPO)) for t in m["cmd"]], REPO)
        self.assertGreater(len(toks), 5000)
        self.assertEqual([t for t in toks if ra.fence_hit(t, roots)], [])
        self.assertEqual(len([k for k in json_strings(table) if ra.fence_hit(k, roots)]), len(reloc_keys))

    def test_a_changed_receipted_read_refuses(self):
        (path, row), = self.read.items()
        self.refuses(self.check, self.member(reads_receipted={path: {**row, "size": row["size"] + 1}}))
        self.refuses(self.check, self.member(reads_receipted={path: {**row, "mtime_ns": row["mtime_ns"] + 1}}))
        with self.assertRaises((ra.Refused, OSError)):          # OSError is a STOP (rc 2) by the contract
            self.check(self.member(reads_receipted={str(self.t / "missing"): row}))

    def test_the_blinding_rule_covers_every_scanned_string(self):
        """9e168906 (read 4, #1): names_tape runs on every scanned string: a decoded JSON string, a read pin, a
        receipted read, for the table step and each member; a link spelling of the tape is resolved."""
        tape = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/.tape/x"
        f = self.json_member("argv-tape.json", {"in": tape})
        g = self.json_member("argv-tape-eq.json", [f"--in={tape}"])
        # the frozen check_blinding says ".tape"; the driver's own names_tape says "a blinded staged path" (3b0b01a1)
        blind = r"\.tape|a blinded staged path"
        for what, m in (("a JSON string", self.member(cmd=["{W}/e.py", f"--argv-json={f}"])),
                        ("a JSON --opt=value", self.member(cmd=["{W}/e.py", str(g)])),
                        ("a read pin", self.member(read_pins={tape: "0" * 64})),
                        ("a receipted read", self.member(reads_receipted={tape: {"size": 1, "mtime_ns": 1}}))):
            with self.subTest(what=what):
                self.assertRegex(str(self.refuses(self.check, m)), blind)
        link = self.t / "tl"
        link.symlink_to(ra.rp.TAPE)                                  # need not exist: realpath follows the link text
        self.assertRegex(str(self.refuses(self.check, self.member(read_pins={str(link / "y"): "0" * 64}))), blind)
        self.table["table"]["cmd"].append(str(f))
        self.refuses(self.check, self.member(), contains=".tape")       # the frozen check_blinding sees it first

    def test_a_relocation_key_naming_the_tape_refuses_by_the_frozen_rule(self):
        """json_named excepts a relocation map's KEYS (recorded originals, never opened), so the driver's own scan
        does not see them; run_pilot's frozen check_blinding reads every string of a committed JSON the cmd names,
        keys included, so a key under the staged root's .tape still refuses, for a member and for the table step."""
        tape = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/.tape/x"
        f = self.json_member("k/relocation.json", {"reference": {tape: "/staged/x.npz"}})
        self.refuses(self.check, self.member(cmd=["{W}/e.py", str(f)]), contains="the blinding rule")
        self.table["table"]["cmd"].append(str(f))
        self.refuses(self.check, self.member(), contains="the blinding rule")

    def test_an_equals_form_option_does_not_hide_the_next_token(self):
        """9e168906 (read 4, #1): --argv-json=v consumes no next token, so a following *.json is still named."""
        ok = self.json_member("a.json", {"n": 1})
        outside = self.t.parent / f"{self.t.name}-r.json"
        outside.write_text("{}")
        self.addCleanup(outside.unlink)
        for nxt in (str(outside), f"--roster={outside}"):
            with self.subTest(nxt=nxt[:10]):
                self.refuses(self.check, self.member(cmd=["{W}/e.py", f"--argv-json={ok}", nxt]),
                             contains="not an absolute plain file of the deploy")
        self.assertEqual(self.check(self.member(cmd=["{W}/e.py", "--argv-json", str(ok)])), 1)

    def test_the_blinding_rule_covers_the_table_step_and_members(self):
        tape = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/.tape/x"
        self.refuses(self.check, self.member(cmd=["{W}/e.py", "--in", tape]), contains=".tape")
        self.refuses(self.check, self.member(cmd=["{W}/e.py", f"--in={tape}"]), contains=".tape")
        self.table["table"]["cmd"].append(tape)
        self.refuses(self.check, self.member(), contains=".tape")


# ---------------------------------------------------------------------------------------- the debug receipt

class DebugReceipt(Base):
    STAMP = "20261210T120000Z"
    CODE = {"x.py": "d" * 64}
    MEMBERS = [{"name": n} for n in ra.DEBUG_MEMBERS[CLS]]
    TABLE = {"producer_commit": "p" * 40}
    ROW = {"JobID": "201", "JobName": "ensarradbg_uni", "Account": "m3246_g", "QOS": "gpu_debug",
           "TimelimitRaw": "30", "State": "COMPLETED", "ExitCode": "0:0", "NodeList": "nid004242", "SubmitLine": "AUTO"}

    def receipt(self, n=0, jobid="201", copy_script=True, script=None, **over):
        ps = self.t / "ps"
        d = ps / f"ensemble-debug-arraysa-{CLS}-20261210T1200{n:02d}Z"
        (d / "job").mkdir(parents=True)
        (d / ra.DEBUG_MARKER).write_text(json.dumps({"schema": "ensemble-debug-pw/1"}))
        if jobid is not None:
            (d / "debug.jobid").write_text(jobid + "\n")
        src = (PKG_DIR / "sbatch_arrays_a.sh").read_bytes()
        put(self.t, f"{ra.PKG}/sbatch_arrays_a.sh", src)
        if copy_script:
            (d / "job" / "sbatch_arrays_a.sh").write_bytes(script if script is not None else src)
        doc = {"schema": ra.DEBUG_RECEIPT, "class": CLS, "pass_all": True, "table": {"sha256": "t" * 64},
               "producer_commit": "p" * 40, "code": self.CODE, "deploy_commit": "m" * 40, "table_step": {"rc": 0},
               "slurm_job": "201", "array_job": None, "node": "nid004242",
               "committed_plan": {"sha256": "c" * 64},
               "attempts": {m["name"]: {"rc": 0, "verdict": "PASS", "seconds": 412.5} for m in self.MEMBERS}}
        doc.update(over)
        raw = json.dumps(doc).encode()
        put(d, "debug/debug-run.json", raw)
        return f"{d}/debug/debug-run.json:{sha(raw)}"

    def gate(self, ref, rows=None, slurm=False, line=None, plan_sha256=None):
        auto = line or (self.submit_line(Path(ref.rsplit(":", 1)[0]).parent.parent) if ref else "")
        with mock.patch.object(ra, "code_digests", lambda w: self.CODE), \
                mock.patch.object(ra, "deploy_head", lambda w: "m" * 40), \
                mock.patch.object(ra, "sacct_job", lambda jid: [[auto if x == "AUTO" else x for x in r]
                                                                 for r in (rows or [])]):
            return ra.debug_gate(ref, self.t, CLS, self.MEMBERS, self.TABLE, {"sha256": "t" * 64},
                                 scratch=self.t / "ps", slurm=slurm, plan_sha256=plan_sha256)

    @staticmethod
    def submit_line(pw, m="m" * 40, tsha="t" * 64, q="debug", name="ensarradbg_uni", script=None, pas="debug"):
        return (f"sbatch --parsable -A m3246_g -C gpu -N 1 --exclusive --no-requeue -q {q} -t 00:30:00 -J {name} "
                f"-o {pw}/logs/%x_%j.out {script or f'{pw}/job/sbatch_arrays_a.sh'} {pw} {m} {CLS} {pas} "
                f"{pw}/tables/{ra.table_name(CLS)}:{tsha}")

    def row(self, **over):
        return [[{**self.ROW, **over}[k] for k in ra.SACCT_FIELDS]]

    def failed_check(self, ref, check):
        e = self.refuses(self.gate, ref)
        self.assertIn(f"'{check}'", str(e))

    def test_a_pass_at_this_class_table_producer_code_and_deploy(self):
        self.assertTrue(self.gate(self.receipt())["pass"])

    def test_every_other_receipt_refuses_naming_its_check(self):
        self.refuses(self.gate, None, contains="UNBOUND")
        names = list(ra.DEBUG_MEMBERS[CLS])
        bad = {"schema": dict(schema="ensemble-arrays-a-run/1"), "class": dict(**{"class": "seeds"}),
               "pass_all": dict(pass_all=False), "table": dict(table={"sha256": "u" * 64}),
               "producer": dict(producer_commit="q" * 40), "code": dict(code={"x.py": "e" * 64}),
               "deploy": dict(deploy_commit="n" * 40), "table_step": dict(table_step={"rc": 1}),
               }
        attempts = {
            "a member missing": {n: {"rc": 0, "verdict": "PASS", "seconds": 1} for n in names[:3]},
            "an extra member": {**{n: {"rc": 0, "verdict": "PASS", "seconds": 1} for n in names}, "S1_Flux_1": {"rc": 0,
                                                                                                "verdict": "PASS"}},
            "a member rc": {**{n: {"rc": 0, "verdict": "PASS", "seconds": 1} for n in names},
                            names[2]: {"rc": 3, "verdict": "PASS", "seconds": 1}},
            "a member STOP": {**{n: {"rc": 0, "verdict": "PASS", "seconds": 1} for n in names},
                              names[1]: {"rc": 0, "verdict": "STOP", "seconds": 1}},
        }
        i = 1
        for check, over in bad.items():
            with self.subTest(check=check):
                self.failed_check(self.receipt(n=i, **over), check)
            i += 1
        for what, att in attempts.items():
            with self.subTest(members=what):
                self.failed_check(self.receipt(n=i, attempts=att), "members")
            i += 1

    def test_every_member_step_is_under_the_budget(self):
        """5821e766: the smoke confirms the plan's limits -- every row's seconds a number, 0 < s < MEMBER_BUDGET_S
        (pilot-c's longest member step 799 s x 1.25 = 999)."""
        self.assertEqual(ra.MEMBER_BUDGET_S, 999)
        names = list(ra.DEBUG_MEMBERS[CLS])
        ok = {n: {"rc": 0, "verdict": "PASS", "seconds": 998.9} for n in names}
        self.assertTrue(self.gate(self.receipt(n=1, attempts=ok))["pass"])
        for i, bad in enumerate((999, 999.0, 1500, 0, -1, None, "100", True, float("nan")), start=2):
            with self.subTest(seconds=bad):
                att = {**ok, names[3]: {"rc": 0, "verdict": "PASS", "seconds": bad}}
                self.failed_check(self.receipt(n=i, attempts=att), "member_time")
        att = {**ok, names[0]: {"rc": 0, "verdict": "PASS"}}
        self.failed_check(self.receipt(n=20, attempts=att), "member_time")

    def test_the_receipt_names_the_plan_the_submit_binds(self):
        ref = self.receipt()
        self.assertTrue(self.gate(ref, plan_sha256="c" * 64)["pass"])
        e = self.refuses(self.gate, ref, plan_sha256="d" * 64)
        self.assertIn("'plan'", str(e))
        for i, over in enumerate(({"committed_plan": None}, {"committed_plan": {}}, {"committed_plan": {"sha": "c"}}),
                                 start=1):
            with self.subTest(over=over):
                self.assertRaises(ra.Refused, self.gate, self.receipt(n=i, **over), plan_sha256="c" * 64)

    def test_a_receipt_field_of_another_type_refuses_not_crashes(self):
        """FINDING F4 MINOR (5821e766): debug_gate reads ``(d.get(k) or {}).get(...)``, so a truthy non-dict
        committed_plan / table / table_step raises AttributeError -- outside the STOP set (Refused, OSError, ValueError,
        KeyError, TypeError), so main() would crash rc 1, not STOP rc 2."""
        for i, over in enumerate(({"committed_plan": "c" * 64}, {"table_step": "x"}, {"table": ["t"]}), start=1):
            with self.subTest(over=list(over)):
                self.refuses(self.gate, self.receipt(n=i, **over), plan_sha256="c" * 64)

    def test_the_debug_pass_records_the_committed_plan(self):
        """main() on the debug pass writes debug/debug-run.json with committed_plan = gates' debug_plan (the value the
        submit's debug_gate compares with its plan sha), and rc 0 only on a pass."""
        for rc_want, ok in ((0, True), (3, False)):
            with self.subTest(ok=ok):
                pw = self.t / "ps" / f"ensemble-debug-arraysa-{CLS}-20261210T1300{rc_want:02d}Z"
                pw.mkdir(parents=True)
                (pw / ra.DEBUG_MARKER).write_text(json.dumps({"schema": "ensemble-debug-pw/1"}))
                dplan = {"path": "w/plan.json", "sha256": "c" * 64, "n_tasks": 11, "held_node_h": 19.5}
                g = {"table": {"producer_commit": "p" * 40}, "table_ref": {"path": "t", "sha256": "t" * 64},
                     "plan": None, "plan_ref": None, "wrapper": self.t, "debug_plan": dplan, "n_reads": 0,
                     "members": [{"name": n} for n in ra.DEBUG_MEMBERS[CLS]]}
                argv = ["--pass", "debug", "--class", CLS, "--pw", str(pw), "--wrapper", str(self.t), "--producer",
                        str(self.t), "--table", f"{pw}/tables/{ra.table_name(CLS)}:{'t' * 64}"]
                with mock.patch.object(ra, "gates", lambda a: g), mock.patch.object(ra, "mode_guard", lambda a: None), \
                        mock.patch.object(ra, "code_digests", lambda w: self.CODE), \
                        mock.patch.object(ra, "deploy_head", lambda w: "m" * 40), \
                        mock.patch.object(ra, "table_step", lambda *x: self.t / "table.npz"), \
                        mock.patch.object(ra, "run_members", lambda *x: ok), mock.patch("builtins.print"), \
                        mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if k != ra.DRY_ENV}, clear=True):
                    self.assertEqual(ra.main(argv), rc_want)
                rec = json.loads((pw / "debug" / "debug-run.json").read_text())
                self.assertEqual((rec["schema"], rec["committed_plan"], rec["members"], rec["pass_all"]),
                                 (ra.DEBUG_RECEIPT, dplan, list(ra.DEBUG_MEMBERS[CLS]), ok))

    def test_the_receipt_path_rules(self):
        good = self.receipt()
        path, digest = good.rsplit(":", 1)
        raw = Path(path).read_bytes()
        pw = Path(path).parent.parent
        for what, rel in (("another file name", "debug/receipt.json"), ("not under debug/", "debug-run.json"),
                          ("a deeper debug/", "x/debug/debug-run.json")):
            put(pw, rel, raw)
            with self.subTest(what=what):
                self.refuses(self.gate, f"{pw}/{rel}:{digest}")
        link = self.t / "ps" / "elsewhere" / "debug" / "debug-run.json"
        link.parent.mkdir(parents=True)
        link.symlink_to(path)
        self.refuses(self.gate, f"{link}:{digest}")
        for bad in (f"debug/debug-run.json:{digest}", path, f"{path}:{digest[:-1]}", f"{path}:{'0' * 64}"):
            with self.subTest(spec=bad[-16:]):
                self.refuses(self.gate, bad)

    def test_the_receipts_pw_is_a_marked_debug_pw_of_this_class_reached_without_links(self):
        good = self.receipt()
        pw = Path(good.rsplit(":", 1)[0]).parent.parent
        raw = (pw / "debug" / "debug-run.json").read_bytes()
        # another class's debug PW (the pattern takes any [a-z]+ class)
        other = self.t / "ps" / "ensemble-debug-arraysa-seeds-20261210T120000Z"
        shutil.copytree(pw, other)
        self.refuses(self.gate, f"{other}/debug/debug-run.json:{sha(raw)}", contains="ensemble-debug-arraysa-universes")
        # a debug-named PW with no marker
        bare = self.t / "ps" / f"ensemble-debug-arraysa-{CLS}-20261210T130000Z"
        shutil.copytree(pw, bare)
        (bare / ra.DEBUG_MARKER).unlink()
        self.refuses(self.gate, f"{bare}/debug/debug-run.json:{sha(raw)}")
        # the PW directory itself a link to a real debug PW elsewhere
        real = self.t / "elsewhere" / f"ensemble-debug-arraysa-{CLS}-20261210T140000Z"
        shutil.copytree(pw, real)
        link = self.t / "ps" / f"ensemble-debug-arraysa-{CLS}-20261210T140000Z"
        link.symlink_to(real)
        self.refuses(self.gate, f"{link}/debug/debug-run.json:{sha(raw)}", contains="symlink")

    def test_the_receipts_job_is_the_pws_debug_jobid_in_digits(self):
        for i, (jid, claim, rowid) in enumerate((("201", "999", "201"), ("abc", "abc", "abc"), ("2 01", "2 01", "2 01")),
                                                start=30):
            with self.subTest(jobid=jid, claim=claim):
                ref = self.receipt(n=i, jobid=jid, slurm_job=claim)
                self.refuses(self.gate, ref, rows=self.row(JobID=rowid), slurm=True, contains="debug.jobid")

    def test_a_hand_written_receipt_with_no_slurm_job_refuses(self):
        ref = self.receipt()
        self.assertTrue(self.gate(ref)["pass"])                  # the content checks alone pass it
        self.refuses(self.gate, ref, rows=[], slurm=True, contains="0 rows")
        out = self.gate(ref, rows=self.row(), slurm=True)
        self.assertEqual((out["pass"], out["job"]["job"]), (True, "201"))

    def test_every_sacct_field_is_checked(self):
        ref = self.receipt()
        for field, bad in (("JobID", "202"), ("JobName", "ensarra_main_uni"), ("Account", "m3246"),
                           ("QOS", "regular"), ("TimelimitRaw", "31"), ("TimelimitRaw", "0"),
                           ("TimelimitRaw", "UNLIMITED"), ("State", "FAILED"), ("State", "COMPLETED+"),
                           ("ExitCode", "0:15"), ("NodeList", "nid004243")):
            with self.subTest(field=field, value=bad):
                e = self.refuses(self.gate, ref, rows=self.row(**{field: bad}), slurm=True)
                self.assertIn(f"'{field}'", str(e))
        self.refuses(self.gate, ref, rows=self.row() * 2, slurm=True)

    def test_the_submit_line_is_the_smoke_of_this_pw_deploy_class_and_table(self):
        ref = self.receipt()
        pw = Path(ref.rsplit(":", 1)[0]).parent.parent
        for what, line in (("another deploy", self.submit_line(pw, m="n" * 40)),
                           ("another table", self.submit_line(pw, tsha="u" * 64)),
                           ("regular QOS", self.submit_line(pw, q="regular")),
                           ("another name", self.submit_line(pw, name="ensarra_main_uni")),
                           ("the deploy's script", self.submit_line(pw, script=f"/w/{ra.PKG}/sbatch_arrays_a.sh")),
                           ("a production pass", self.submit_line(pw, pas="main")),
                           ("not sbatch", "salloc " + self.submit_line(pw)[7:])):
            with self.subTest(what=what):
                e = self.refuses(self.gate, ref, rows=self.row(), slurm=True, line=line)
                self.assertIn("'SubmitLine'", str(e))

    def test_the_smoke_line_names_its_own_classs_table(self):
        """VM seeds-mut (fda47cdb): a seeds smoke's submit line is accepted with the seeds table and job name, and
        refused when it names the universes table"""
        pw, m, tsha = self.t / "pw", "m" * 40, "t" * 64
        d = {"deploy_commit": m, "table": {"sha256": tsha}}

        def line(cls, tcls):
            return (f"sbatch --parsable -A m3246_g -C gpu -N 1 --exclusive --no-requeue -q debug -t 00:30:00 "
                    f"-J {ra.job_names(cls)['debug']} -o {pw}/logs/%x_%j.out {pw}/job/sbatch_arrays_a.sh {pw} {m} "
                    f"{cls} debug {pw}/tables/{ra.table_name(tcls)}:{tsha}")
        self.assertTrue(ra.smoke_submit_line_ok(line("seeds", "seeds"), pw, d, "seeds"))
        self.assertFalse(ra.smoke_submit_line_ok(line("seeds", CLS), pw, d, "seeds"))
        self.assertTrue(ra.smoke_submit_line_ok(line(CLS, CLS), pw, d, CLS))
        self.assertFalse(ra.smoke_submit_line_ok(line(CLS, "seeds"), pw, d, CLS))

    def test_the_job_is_the_pws_debug_jobid_and_its_script_copy(self):
        for i, kw in enumerate(({"jobid": None}, {"jobid": "x"}, {"jobid": "202"}, {"array_job": "199"},
                                {"copy_script": False}, {"script": b"#!/bin/bash\n"}), start=1):
            with self.subTest(kw=list(kw)):
                ref = self.receipt(n=i, **kw)
                self.assertRaises((ra.Refused, OSError), self.gate, ref, self.row(), True)


# ----------------------------------------------------------------------------------------------- run path

class Members(Base):
    """run_members: waves of run_pilot.LANES, a PASS only from rc 0, run.json PASS and the product checks."""

    def members(self, n):
        return [{"name": f"S1_M_{i}", "writer": "s5p_universe", "reference": f"x/S1_M_{i}.npz",
                 "repeat": {"record": "run.json"}, "cmd": ["{W}/e.py", "--out", "{OUT}"]} for i in range(n)]

    def run_them(self, members, behave=None, srun=None):
        root = self.t / "root"
        root.mkdir()
        launched = []

        def fake(cmd, log, srun, python, name):
            launched.append((name, list(srun)))
            m = next(x for x in members if x["name"] == name)
            rc, verdict, files = (behave or (lambda m: (0, "PASS", None)))(m)
            write_member(root / name, member_files(name) if files is None else
                         {f"product/{f}": b"x" for f in files}, run_verdict=verdict,
                         done_verdict=None if verdict is None else verdict)
            log.with_suffix(".out").write_text("")
            return SimpleNamespace(wait=lambda: rc, poll=lambda: rc), ["fake", name], []

        record = {"attempts": {}}
        g = {"wrapper": self.t}
        a = SimpleNamespace(producer=self.t, srun=list(ra.SRUN) if srun is None else srun, python="py")
        with mock.patch.object(ra.rp, "launch", fake), mock.patch("builtins.print"), \
                mock.patch.object(ra, "POLL_S", 0.0):
            ok = ra.run_members(g, a, root, members, self.t / "table.npz", record)
        return ok, record, launched

    def test_sixteen_members_run_in_four_waves_of_four_with_gres_none(self):
        ms = self.members(16)
        ok, record, launched = self.run_them(ms)
        self.assertTrue(ok)
        self.assertEqual([r["wave"] for r in record["attempts"].values()], [i // ra.rp.LANES + 1 for i in range(16)])
        self.assertEqual(ra.rp.LANES, 4)
        self.assertEqual([n for n, _ in launched], [m["name"] for m in ms])
        self.assertTrue(all("--gres=none" in s for _, s in launched))
        for r in record["attempts"].values():
            self.assertEqual(r["argv_sha256"], sha(json.dumps(r["argv"]).encode()))
            self.assertEqual((r["rc"], r["verdict"]), (0, "PASS"))

    def test_a_launcher_without_gres_none_refuses_before_any_member_runs(self):
        ms = self.members(5)
        launched = []
        with mock.patch.object(ra.rp, "launch", side_effect=lambda *x: launched.append(x)):
            self.refuses(self.run_them, ms, srun=list(ra.rp.SRUN))
        self.assertEqual(launched, [])

    def test_each_failure_shape_is_a_stop_of_that_member_only(self):
        shapes = {"rc 1": (1, "PASS", None), "run.json STOP": (0, "STOP", None), "no run.json": (0, None, None),
                  "no product": (0, "PASS", ["ensemble-columns/c.npz", "ensemble-union/u.npz"]),
                  "an extra npz": (0, "PASS", ["S1_M_1.npz", "x.npz", "ensemble-columns/c.npz",
                                               "ensemble-union/u.npz"]),
                  "no column": (0, "PASS", ["S1_M_1.npz", "ensemble-union/u.npz"]),
                  "no union": (0, "PASS", ["S1_M_1.npz", "ensemble-columns/c.npz"])}
        for what, bad in shapes.items():
            with self.subTest(what=what):
                self.tearDown()
                self.setUp()
                ms = self.members(3)
                ok, record, _ = self.run_them(ms, lambda m: bad if m["name"] == "S1_M_1" else (0, "PASS", None))
                self.assertFalse(ok)
                r = record["attempts"]["S1_M_1"]
                self.assertFalse(r["rc"] == 0 and r["verdict"] == "PASS", r)
                self.assertEqual(record["attempts"]["S1_M_0"]["verdict"], "PASS")
                self.assertEqual(record["attempts"]["S1_M_2"]["verdict"], "PASS")


class Chain(Base):
    """first/main/repeat read only a PASSING preflight and first of this PW on the same table and plan; the witness
    runs on another known node."""

    TABLE_REF = {"path": "/t.json", "sha256": "t" * 64}
    PLAN_REF = {"path": "/p.json", "sha256": "p" * 64}
    DEBUG = {"pass": True, "path": "/r", "sha256": "r" * 64}

    def setUp(self):
        super().setUp()
        self.pw = self.t / "pw"
        (self.pw / "preflight").mkdir(parents=True)
        (self.pw / "first" / "table").mkdir(parents=True)
        self.tbl = self.pw / "first" / "table" / "k.npz"
        self.tbl.write_bytes(b"kin")

    def write(self, pre=None, first=None):
        pre_doc = {"pass": "preflight", "pass_all": True, "table": self.TABLE_REF, "plan": self.PLAN_REF,
                   "gates": {"debug_run": {**self.DEBUG, "job": {"pass": True, "job": "201"}}}}
        pre_doc.update(pre or {})
        raw = json.dumps(pre_doc).encode()
        (self.pw / "preflight" / "preflight.json").write_bytes(raw)
        self.pre_sha = sha(raw)
        first_doc = {"pass_all": True, "table": self.TABLE_REF, "plan": self.PLAN_REF,
                     "preflight": {"pass": True, "job": "201", "sha256": sha(raw)}, "table_step": {"sha256": sha(b"kin")}}
        first_doc.update(first or {})
        (self.pw / "first" / "arrays-run.json").write_text(json.dumps(first_doc))

    def first_table(self, which):
        a = SimpleNamespace(pw=self.pw, which=which)
        g = {"table_ref": self.TABLE_REF, "plan_ref": self.PLAN_REF, "plan": {"gates": {"debug_run": self.DEBUG}},
             "table": {"class": CLS, "table": {"path": "table/k.npz"}}}
        record = {}
        return ra.first_table(a, g, record), record

    def test_a_passing_chain_gives_the_recorded_table(self):
        self.write()
        path, record = self.first_table("main")
        self.assertEqual(path, self.tbl)
        self.assertEqual(record["kinematics_table"], {"path": str(self.tbl), "sha256": sha(b"kin")})
        self.assertEqual(record["preflight"], {"pass": True, "job": "201", "sha256": self.pre_sha})

    def test_a_preflight_rewritten_after_first_refuses(self):
        """Read 1 of universes139, #3: main and repeat bind the preflight BYTES first saw (its census included)."""
        self.write()
        p = self.pw / "preflight" / "preflight.json"
        doc = json.loads(p.read_bytes())
        doc["input_census"] = {"/x": {"sha256": "a" * 64, "size": 1, "mtime_ns": 2}}
        p.write_text(json.dumps(doc))
        for which in ("main", "repeat"):
            with self.subTest(which=which):
                self.refuses(self.first_table, which)

    def test_a_preflight_that_is_not_this_pass_refuses(self):
        bad = {"not PASS": {"pass_all": False}, "another table": {"table": {**self.TABLE_REF, "sha256": "u" * 64}},
               "another plan": {"plan": {**self.PLAN_REF, "sha256": "q" * 64}},
               "another receipt": {"gates": {"debug_run": {**self.DEBUG, "sha256": "s" * 64,
                                                           "job": {"pass": True, "job": "201"}}}},
               "no sacct job": {"gates": {"debug_run": dict(self.DEBUG)}},
               "a failed sacct job": {"gates": {"debug_run": {**self.DEBUG, "job": {"pass": False, "job": "201"}}}},
               "another pass": {"pass": "first"}}
        for what, over in bad.items():
            for which in ("first", "main", "repeat"):
                with self.subTest(what=what, which=which):
                    self.write(pre=over)
                    self.refuses(self.first_table, which)

    def test_a_first_step_that_is_not_this_chain_refuses(self):
        bad = {"not PASS": {"pass_all": False}, "another plan": {"plan": {**self.PLAN_REF, "sha256": "q" * 64}},
               "another preflight": {"preflight": {"pass": True, "job": "202"}},
               "a preflight without its digest": {"preflight": {"pass": True, "job": "201"}},
               "no table sha": {"table_step": {"sha256": None}},
               "another table sha": {"table_step": {"sha256": "0" * 64}}}
        for what, over in bad.items():
            with self.subTest(what=what):
                self.write(first=over)
                self.refuses(self.first_table, "main")
        self.write()
        self.tbl.write_bytes(b"kim")                                    # the table edited after the first step
        self.refuses(self.first_table, "repeat")

    def test_the_witness_needs_two_known_different_nodes(self):
        ra.witness_gate({"node": "a"}, {"node": "b"}, 0)
        for main, mine in (({"node": "a"}, {"node": "a"}), ({"node": None}, {"node": "b"}),
                           ({"node": "a"}, {"node": None}), ({}, {"node": "b"}), ({"node": ""}, {"node": ""})):
            with self.subTest(main=main, mine=mine):
                self.refuses(ra.witness_gate, main, mine, 0)



# ---------------------------------------------------------------------------------------------------- cresp139
C139 = "cresp139"


def c139_table() -> dict:
    return json.loads((PKG_DIR / "tables" / "arrays-a-cresp139.json").read_bytes())


class Cresp139Table(Base):
    """cresp139: the 11 C_resp rows by DEF 139 C-BIND, references the committed 139 roster's, one table per member."""

    def setUp(self):
        super().setUp()
        self.table = c139_table()

    def w(self, roster_text=None):
        """A W holding the committed files check_table reads (the frozen roster, the 139 roster, the argv files);
        the 139 roster replaced by ``roster_text`` if given (and the table's pin moved to it)."""
        t = self.table
        rels = [t["manifest"]["path"], t["roster"]["path"],
                *(m["cmd"][m["cmd"].index("--argv-json") + 1][len("{W}/"):] for m in t["members"])]
        for rel in rels:
            put(self.t, rel, (REPO / rel).read_bytes())
        if roster_text is not None:
            ref = put(self.t, t["roster"]["path"], roster_text.encode())
            t["roster"]["sha256"] = ref["sha256"]
            for m in t["members"]:
                m["cmd"][m["cmd"].index("--expect-roster-sha256") + 1] = ref["sha256"]
        return self.t

    def test_the_real_table_is_the_roster_by_name_and_the_139_roster_by_digest(self):
        members = ra.check_table(self.table, C139, REPO)
        ra.check_inputs(members, REPO)
        # computed here apart from check_table: the frozen roster's 11 C_resp names, the 139 roster's digests
        rows = (REPO / self.table["manifest"]["path"]).read_text().splitlines()
        head = rows[0].split("\t")
        names = {f[head.index("file_name")] for f in (r.split("\t") for r in rows[1:])
                 if f[head.index("ensemble")] == "C_resp" and f[head.index("content")] == "fine-grid unfold"}
        r139 = [l.split("\t") for l in (REPO / self.table["roster"]["path"]).read_text().splitlines()[1:]]
        self.assertEqual({f"{m['name']}.npz" for m in members}, names)
        self.assertEqual({f"{m['name']}.npz": (m["reference_sha256"], "pscratch:" + m["reference"]) for m in members},
                         {f[3]: (f[4], f[5]) for f in r139})
        self.assertEqual(len(members), 11)

    def test_a_member_whose_reference_is_not_its_139_row_refuses(self):
        for what, edit in (("another digest", lambda m: m.update(reference_sha256="0" * 64)),
                           ("another path", lambda m: m.update(reference=m["reference"].replace("/out/", "/out2/")))):
            with self.subTest(what):
                t = copy.deepcopy(self.table)
                edit(t["members"][0])
                self.refuses(ra.check_table, t, C139, REPO, contains="DEF 139 roster row")

    def test_a_cmd_that_is_not_def_139_c_bind_on_the_roster_refuses(self):
        def opt(name, value):
            def f(m):
                m["cmd"][m["cmd"].index(name) + 1] = value
            return f

        def twice(m):
            m["cmd"] += ["--definition", "139"]
        for what, edit in (("DEF 135", opt("--definition", "135")), ("another roster", opt("--roster", "{W}/r.tsv")),
                           ("another roster pin", opt("--expect-roster-sha256", "0" * 64)),
                           ("another reference", opt("--reference", "/pscratch/x.npz")),
                           ("another reference pin", opt("--expect-reference-sha256", "0" * 64)),
                           ("the definition twice", twice)):
            with self.subTest(what):
                t = copy.deepcopy(self.table)
                edit(t["members"][3])
                self.refuses(ra.check_table, t, C139, REPO)

    def test_a_139_roster_that_is_not_the_frozen_rows_refuses(self):
        text = (REPO / self.table["roster"]["path"]).read_text()
        lines = text.splitlines(keepends=True)
        for what, new, msg in (("a row dropped", "".join(lines[:-1]), "frozen roster"),
                               ("another header", "x" + text, "header"),
                               ("another ensemble", text.replace("C_resp\t", "C_seed\t", 1), "malformed"),
                               ("a repeated row", text + lines[1], "malformed or repeated"),
                               ("not pscratch", text.replace("pscratch:/", "repo:/", 1), "malformed"),
                               # read-cresp139-1 MINOR 3: LF framing, as roster_139 has it
                               ("CRLF", text.replace("\n", "\r\n"), "LF-terminated"),
                               ("no final LF", text[:-1], "LF-terminated")):
            with self.subTest(what):
                self.table = c139_table()
                w = self.w(new)
                self.refuses(ra.check_table, self.table, C139, w, contains=msg)

    def test_the_census_pins_the_in_place_references(self):
        """read-cresp139-1 MAJOR 2: the 11 U-B references are in-place files the wrapper reads, so the census hashes
        them (with the 22 reads) before any charge, and checks size and mtime_ns on every later pass."""
        pins = ra.census_pins(self.table["members"], [])
        want = {p: d for m in self.table["members"] for p, d in m["reads"].items()}
        want.update({m["reference"]: m["reference_sha256"] for m in self.table["members"]})
        self.assertEqual(pins, want)
        self.assertEqual(len(pins), 33)
        t = copy.deepcopy(self.table)
        t["members"][0]["reference_sha256"] = "x"
        self.refuses(ra.census_pins, t["members"], [])

    def test_a_repinned_139_roster_refuses(self):
        t = copy.deepcopy(self.table)
        t["roster"]["sha256"] = "0" * 64
        self.refuses(ra.check_table, t, C139, REPO, contains="139 roster")

    def test_the_per_member_tables_refuse_each_corruption(self):
        def opt(name, value):
            def f(t):
                c = t["tables"][2]["cmd"]
                c[c.index(name) + 1] = value
            return f

        def drop_root(t):
            c = t["tables"][2]["cmd"]
            i = c.index("--input-root")
            del c[i:i + 2]

        def swap(t):
            t["tables"][0], t["tables"][1] = t["tables"][1], t["tables"][0]
        bad = {"no tables": lambda t: t.pop("tables"),
               "a shared table as well": lambda t: t.update(table=t["tables"][0]),
               "one table short": lambda t: t["tables"].pop(),
               "a repeated path": lambda t: t["tables"][1].update(path=t["tables"][0]["path"]),
               # only the distinct-paths check can refuse this one: the member's own table path moves with its step
               # (CR139-pm-paths-distinct-any survived "a repeated path", which the member-path check also refuses)
               "a repeated path, the member's table there too": lambda t: (
                   t["tables"][1].update(path=t["tables"][0]["path"]), t["members"][1].update(table=t["tables"][0]["path"])),
               # only the member-name check: the step keeps its member's path but names another member
               # (CR139-pm-member-any survived "out of member order", whose swapped paths also refuse)
               "another member's name at the right path": lambda t: t["tables"][1].update(member=t["tables"][0]["member"]),
               "a path outside table/": lambda t: t["tables"][1].update(path="../x.npz"),
               "an extra key": lambda t: t["tables"][1].update(extra=1),
               "out of member order": swap,
               "another member's argv": opt("--argv-json", "{W}/x/argv.json"),
               "DEF 135": opt("--definition", "135"),
               "an --input-root fewer": drop_root,
               "no --make-table": lambda t: t["tables"][2]["cmd"].remove("--make-table"),
               "a member's table path elsewhere": lambda t: t["members"][2].update(table="table/x.npz")}
        for what, edit in bad.items():
            with self.subTest(what):
                t = copy.deepcopy(self.table)
                edit(t)
                self.refuses(ra.check_table, t, C139, REPO)

    def test_the_read_check_covers_every_table_step(self):
        roots = ["/pscratch/sd/j/josephrb/eav139-u1b/lane6/out/mp1s1_xtalk_m1"]
        members = ra.check_table(self.table, C139, REPO)
        with mock.patch.object(ra.rp, "fence_roots", lambda w, f: []):
            self.assertEqual(ra.check_reads(self.table, members, REPO, REPO, C139), 0)
        t = copy.deepcopy(self.table)
        t["tables"][9]["cmd"].append("/pscratch/sd/j/josephrb/eav139-u1b/lane6/out/mp1s1_xtalk_m1/y")
        with mock.patch.object(ra.rp, "fence_roots", lambda w, f: roots):
            self.refuses(ra.check_reads, t, members, REPO, REPO, C139, contains="table step")


class FakeProc:
    def __init__(self, rc):
        self.rc = rc

    def wait(self):
        return self.rc

    def poll(self):
        return self.rc


class Cresp139Tables(Base):
    """table_step and first_table on a per-dump class: one step per member's table, each re-hashed."""

    def setUp(self):
        super().setUp()
        self.table = c139_table()
        self.names = [m["name"] for m in self.table["members"]]
        self.a = SimpleNamespace(cls=C139, producer=self.t / "prod", srun=[], python="python3", pw=self.t / "pw")
        self.g = {"table": self.table, "wrapper": self.t / "w"}

    def fake_launch(self, fail=()):
        calls = []

        def launch(cmd, log, srun, python, name):
            path = Path(cmd[cmd.index("--table") + 1])
            calls.append((name, path))
            rc = 1 if any(path.name.startswith(f"mp1_{f}_v2") for f in fail) else 0
            if rc == 0:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(path.name.encode())
            Path(str(log) + ".out").write_text("")
            return FakeProc(rc), list(cmd), ()
        return launch, calls

    def test_a_debug_pass_builds_only_its_members_tables_and_first_builds_all(self):
        launch, calls = self.fake_launch()
        root = self.t / "debug"
        root.mkdir()
        record = {}
        with mock.patch.object(ra, "launch", launch):
            got = ra.table_step(self.g, self.a, root, record, [{"name": "mp1s1_other_p1_b-_j-"}])
        self.assertEqual(set(got), {"mp1s1_other_p1_b-_j-"})
        self.assertEqual(got["mp1s1_other_p1_b-_j-"], root / "table" / "mp1_other_p1_v2.table.npz")
        self.assertEqual([c[0] for c in calls], ["make-table"])          # the sacct step name packing expects
        self.assertEqual(set(record["table_steps"]), {"mp1s1_other_p1_b-_j-"})
        self.assertNotIn("table_step", record)
        launch, calls = self.fake_launch()
        root = self.t / "first"
        root.mkdir()
        record = {}
        with mock.patch.object(ra, "launch", launch):
            got = ra.table_step(self.g, self.a, root, record)
        self.assertEqual(list(got), self.names)
        self.assertEqual(len(calls), 11)
        self.assertEqual({v["sha256"] for v in record["table_steps"].values()} - {None}, {sha(p.name.encode())
                                                                                          for p in got.values()})

    def test_a_failed_table_step_stops_the_pass(self):
        launch, calls = self.fake_launch(fail=("em_p1",))
        root = self.t / "first"
        root.mkdir()
        record = {}
        with mock.patch.object(ra, "launch", launch):
            self.assertIsNone(ra.table_step(self.g, self.a, root, record))
        self.assertEqual(len(calls), 2)                     # em_m1 built, em_p1 failed, nothing after it
        self.assertIsNone(record["table_steps"]["mp1s1_em_p1_b-_j-"]["sha256"])

    def write_chain(self, steps):
        pw = self.a.pw
        (pw / "preflight").mkdir(parents=True)
        dbg = {"pass": True, "path": "/r", "sha256": "r" * 64}
        tref, pref = {"path": "/t.json", "sha256": "t" * 64}, {"path": "/p.json", "sha256": "p" * 64}
        raw = json.dumps({"pass": "preflight", "pass_all": True, "table": tref, "plan": pref,
                          "gates": {"debug_run": {**dbg, "job": {"pass": True, "job": "201"}}}}).encode()
        (pw / "preflight" / "preflight.json").write_bytes(raw)
        (pw / "first").mkdir(exist_ok=True)
        (pw / "first" / "arrays-run.json").write_text(json.dumps(
            {"pass_all": True, "table": tref, "plan": pref, "preflight": {"pass": True, "job": "201", "sha256": sha(raw)},
             "table_steps": steps}))
        self.g.update(table_ref=tref, plan_ref=pref, plan={"gates": {"debug_run": dbg}})

    def tables(self):
        out = {}
        for t in self.table["tables"]:
            p = self.a.pw / "first" / t["path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(t["member"].encode())
            out[t["member"]] = {"rc": 0, "sha256": sha(t["member"].encode())}
        return out

    def test_main_gets_every_members_table_re_hashed(self):
        steps = self.tables()
        self.write_chain(steps)
        self.a.which = "main"
        record = {}
        got = ra.first_table(self.a, self.g, record)
        self.assertEqual(list(got), self.names)
        self.assertEqual(record["kinematics_table"], {n: {"path": str(got[n]), "sha256": steps[n]["sha256"]}
                                                      for n in self.names})
        cmd = ra.step_cmd(self.table["members"][4], self.t, self.t, got, self.t / "o", self.t)
        self.assertEqual(cmd[cmd.index("--table") + 1], str(got[self.names[4]]))

    def test_a_first_record_that_is_not_one_step_per_member_refuses(self):
        self.a.which = "main"
        steps = self.tables()
        n0 = self.names[0]
        for what, bad in (("a member missing", {k: v for k, v in steps.items() if k != n0}),
                          ("an extra step", {**steps, "x": {"sha256": "0" * 64}}),
                          ("another digest", {**steps, n0: {"sha256": "0" * 64}}),
                          ("no digest", {**steps, n0: {}}),
                          ("a failed step", {**steps, n0: {**steps[n0], "rc": 1}}),   # read-cresp139-1 MINOR 2
                          ("no rc", {**steps, n0: {"sha256": steps[n0]["sha256"]}}),
                          ("the shared form", {})):
            with self.subTest(what):
                shutil.rmtree(self.a.pw)
                self.tables()
                self.write_chain(bad)
                self.refuses(ra.first_table, self.a, self.g, {})
        shutil.rmtree(self.a.pw)
        self.write_chain(self.tables())
        (self.a.pw / "first" / self.table["tables"][5]["path"]).write_bytes(b"edited")
        self.refuses(ra.first_table, self.a, self.g, {}, contains="recorded")


class Cresp139Debug(Base):
    """The cresp139 smoke: its member's table step, and U-B's measured budget (1,292 s) instead of pilot-c's 999 s.
    DebugReceipt's fixture, with this module's CLS patched to cresp139 (its paths and the gate read CLS at call time)."""

    STAMP, CODE, ROW = DebugReceipt.STAMP, DebugReceipt.CODE, DebugReceipt.ROW
    MEMBERS = [{"name": n} for n in ra.DEBUG_MEMBERS[C139]]
    # the table's per-dump steps (cresp139: one per member, keyed by the member's name); a non-debug member's step is
    # not built by the debug job, so the receipt names only the debug member's
    TABLE = {**DebugReceipt.TABLE, "tables": [*({"member": n, "path": f"table/{n}.table.npz"} for n in ra.DEBUG_MEMBERS[C139]),
                                              {"member": "mp1s1_zero_b-_j-", "path": "table/mp1s1_zero_b-_j-.table.npz"}]}
    gate, submit_line, failed_check = DebugReceipt.gate, DebugReceipt.submit_line, DebugReceipt.failed_check

    def setUp(self):
        super().setUp()
        p = mock.patch.object(sys.modules[__name__], "CLS", C139)
        p.start()
        self.addCleanup(p.stop)

    def receipt(self, n=0, **over):
        steps = {m["name"]: {"rc": 0, "sha256": "a" * 64} for m in self.MEMBERS}
        return DebugReceipt.receipt(self, n=n, **{"table_steps": steps, "table_step": None, **over})

    def test_a_pass_at_this_class_table_producer_code_and_deploy(self):
        self.assertTrue(self.gate(self.receipt())["pass"])

    def test_every_other_receipt_refuses_naming_its_check(self):
        name = self.MEMBERS[0]["name"]
        for i, steps in enumerate(({}, {name: {"rc": 1, "sha256": "a" * 64}}, {name: {"rc": 0, "sha256": None}},
                                   {name: {"rc": 0, "sha256": "a" * 64}, "x": {"rc": 0, "sha256": "a" * 64}}), start=1):
            with self.subTest(steps=steps):
                self.failed_check(self.receipt(n=i, table_steps=steps), "table_step")
        self.failed_check(self.receipt(n=9, table_steps=None, table_step={"rc": 0}), "table_step")

    def test_every_member_step_is_under_the_budget(self):
        self.assertEqual(ra.member_budget_s(C139), 1292)
        name = self.MEMBERS[0]["name"]
        for i, secs in enumerate((999.5, 1291.9), start=1):
            with self.subTest(seconds=secs):
                self.assertTrue(self.gate(self.receipt(n=i, attempts={name: {"rc": 0, "verdict": "PASS",
                                                                              "seconds": secs}}))["pass"])
        for i, secs in enumerate((1292, 1500, 0), start=5):
            with self.subTest(seconds=secs):
                self.failed_check(self.receipt(n=i, attempts={name: {"rc": 0, "verdict": "PASS", "seconds": secs}}),
                                  "member_time")

    def test_the_receipt_names_the_plan_the_submit_binds(self):
        ref = self.receipt()
        self.assertTrue(self.gate(ref, plan_sha256="c" * 64)["pass"])


if __name__ == "__main__":
    unittest.main()
