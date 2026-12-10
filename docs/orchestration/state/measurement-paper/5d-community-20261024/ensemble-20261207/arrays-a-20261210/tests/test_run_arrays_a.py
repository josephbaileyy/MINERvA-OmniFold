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
import sys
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
TABLE_FILE = PKG_DIR / "tables" / ra.TABLE_NAME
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
                                            "manifest_ensemble": "universes"}})
        self.assertEqual(ra.SET_FIELDS, ("members_per_task", "time_limit", "repeat_time_limit", "first_time_limit",
                                         "array_max_concurrent", "reservation_node_h", "cap_node_h",
                                         "scratch_need_kib", "run_tag", "basis"))

    def test_job_names_are_four_distinct_names_of_a_new_family(self):
        names = ra.job_names(CLS)
        self.assertEqual(set(names), {"debug", "first", "main", "repeat"})
        self.assertEqual(len(set(names.values())), 4)
        for n in names.values():
            self.assertTrue(n.startswith("ensarra"), n)
            self.assertFalse(n.startswith(("eav139", "ens_", "ensll5d")), n)


# ---------------------------------------------------------------------------------------- the committed table

class CommittedTable(Base):
    def test_the_table_is_the_one_line_of_SHA256SUMS(self):
        lines = [l.split() for l in (PKG_DIR / "tables" / "SHA256SUMS").read_text().splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        table, ref = real_table()
        self.assertEqual(lines[0], [ref["sha256"], ra.TABLE_NAME])
        ra.committed_table(REPO, ref)
        self.refuses(ra.committed_table, REPO, {**ref, "sha256": "0" * 64})

    def test_a_second_line_for_the_table_refuses(self):
        table, ref = real_table()
        put(self.t, f"{ra.PKG}/tables/SHA256SUMS",
            f"{ref['sha256']}  {ra.TABLE_NAME}\n{'1' * 64}  {ra.TABLE_NAME}\n".encode())
        self.refuses(ra.committed_table, self.t, ref)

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
        m = {"reference": "x/S1_Flux_0.npz"}

        def world(npz=("S1_Flux_0.npz",), cols=1, unions=1):
            out = self.t / f"o{self.n}"
            self.n += 1
            (out / "product" / "ensemble-columns").mkdir(parents=True)
            (out / "product" / "ensemble-union").mkdir()
            for f in npz:
                (out / "product" / f).write_bytes(b"x")
            for i in range(cols):
                (out / "product" / "ensemble-columns" / f"c{i}.npz").write_bytes(b"c")
            for i in range(unions):
                (out / "product" / "ensemble-union" / f"u{i}.npz").write_bytes(b"u")
            return out
        self.n = 0
        self.assertTrue(ra.member_checks(m, world())["pass"])
        for what, out in {"no product dir": self.t / "none",
                          "no npz": world(npz=()),
                          "another npz": world(npz=("S1_Flux_1.npz",)),
                          "two npz": world(npz=("S1_Flux_0.npz", "extra.npz")),
                          "no column": world(cols=0), "two columns": world(cols=2),
                          "no union": world(unions=0)}.items():
            with self.subTest(what=what):
                self.assertFalse(ra.member_checks(m, out)["pass"])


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

    def guard(self, which, pw, env=None):
        with mock.patch.dict(os.environ, env or {}):
            if env is None:
                os.environ.pop(ra.DRY_ENV, None)
            ra.mode_guard(SimpleNamespace(which=which, pw=pw))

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
        ok = f"ensemble-debug-arraysa-universes-{self.STAMP}"
        self.assertTrue(ra.DEBUG_PW.fullmatch(ok))
        for bad in ("ensemble-debug-arraysa-universes-20261210T1200Z", "ensemble-debug-arraysa-Universes-" + self.STAMP,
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
        self.usage_error(["--pass", "debug", *[x if x != CLS else "seeds" for x in b]])
        self.usage_error(["--pass", "fetch", *b])
        self.usage_error(["--pas", "debug", *b])                                  # no abbreviations


# -------------------------------------------------------------------------------------------------- the plan

class Plan(Base):
    def setUp(self):
        super().setUp()
        self.basis = put(self.t, "basis.txt", b"pilot-c REAL SUBMIT VERDICT: PASS by the stated rule\n")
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
                                  b"x\npilot-c REAL SUBMIT VERDICT: PASS by the stated rule\n")):
            with self.subTest(text=text[:30]):
                self.refuses(ra.pilot_gate, put(self.t, f"v{i}.txt", text), self.t)

    def test_check_plan_applies_the_pilot_and_debug_gates(self):
        seen = []
        with mock.patch.object(ra, "debug_gate", lambda ref, *a, **k: seen.append((ref, k)) or {"pass": True}):
            out = ra.check_plan(self.plan(), CLS, self.members, {"sha256": "t"}, {}, self.t, "R", scratch=self.t,
                                slurm=True)
        self.assertEqual(out["gates"], {"pilot_pass": {"pass": True, "path": "basis.txt"}, "debug_run": {"pass": True}})
        self.assertEqual(seen, [("R", {"scratch": self.t, "slurm": True})])
        plan = self.plan()
        plan["gates"]["pilot_pass"] = put(self.t, "stop.txt", b"pilot-c REAL SUBMIT VERDICT: STOP\n")
        self.refuses(self.check, plan)

    def test_gates_hands_check_plan_the_receipt_and_sacct_only_at_the_preflight(self):
        seen = []
        with mock.patch.object(ra, "load_named", lambda spec, schema: ({"members": []}, {"sha256": "t"})), \
                mock.patch.object(ra, "committed_table", lambda *x: seen.append("TABLE")), \
                mock.patch.object(ra, "check_table", lambda *x: []), \
                mock.patch.object(ra, "check_inputs", lambda *x: None), \
                mock.patch.object(ra, "check_producer", lambda *x: None), \
                mock.patch.object(ra, "check_reads", lambda *x: 0), \
                mock.patch.object(ra, "check_plan", lambda *x, **k: seen.append((x[-1], k)) or {}):
            for which in ("preflight", "first", "main", "repeat"):
                a = SimpleNamespace(table="T", plan="P", which=which, cls=CLS, wrapper=self.t, producer=self.t,
                                    debug_receipt="SPEC", pw=self.t / "ps" / "pw")
                ra.gates(a)
            a = SimpleNamespace(table="T", plan=None, which="debug", cls=CLS, wrapper=self.t, producer=self.t,
                                debug_receipt=None, pw=self.t / "ps" / "pw")
            self.assertIsNone(ra.gates(a)["plan"])
        self.assertEqual(seen, [x for w in ("preflight", "first", "main", "repeat")
                                for x in ("TABLE", ("SPEC", {"scratch": self.t / "ps", "slurm": w == "preflight"}))]
                         + ["TABLE"])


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
            return ra.check_reads(self.table, list(members), self.t, self.t)

    def test_a_clean_member_passes_and_counts_its_reads(self):
        self.assertEqual(self.check(self.member(), self.member(name="n")), 2)

    def test_a_protected_read_pin_or_absolute_token_refuses(self):
        p = str(self.prot / "p7" / "x.npz")
        self.refuses(self.check, self.member(read_pins={p: "0" * 64}), contains="protected")
        self.refuses(self.check, self.member(cmd=["{W}/e.py", "--in", p]), contains="protected")
        self.refuses(self.check, self.member(cmd=["{W}/e.py", "--in", str(self.prot / "p7")]), contains="protected")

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

    def test_a_changed_receipted_read_refuses(self):
        (path, row), = self.read.items()
        self.refuses(self.check, self.member(reads_receipted={path: {**row, "size": row["size"] + 1}}))
        self.refuses(self.check, self.member(reads_receipted={path: {**row, "mtime_ns": row["mtime_ns"] + 1}}))
        with self.assertRaises((ra.Refused, OSError)):          # OSError is a STOP (rc 2) by the contract
            self.check(self.member(reads_receipted={str(self.t / "missing"): row}))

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
               "attempts": {m["name"]: {"rc": 0, "verdict": "PASS"} for m in self.MEMBERS}}
        doc.update(over)
        raw = json.dumps(doc).encode()
        put(d, "debug/debug-run.json", raw)
        return f"{d}/debug/debug-run.json:{sha(raw)}"

    def gate(self, ref, rows=None, slurm=False, line=None):
        auto = line or (self.submit_line(Path(ref.rsplit(":", 1)[0]).parent.parent) if ref else "")
        with mock.patch.object(ra, "code_digests", lambda w: self.CODE), \
                mock.patch.object(ra, "deploy_head", lambda w: "m" * 40), \
                mock.patch.object(ra, "sacct_job", lambda jid: [[auto if x == "AUTO" else x for x in r]
                                                                 for r in (rows or [])]):
            return ra.debug_gate(ref, self.t, CLS, self.MEMBERS, self.TABLE, {"sha256": "t" * 64},
                                 scratch=self.t / "ps", slurm=slurm)

    @staticmethod
    def submit_line(pw, m="m" * 40, tsha="t" * 64, q="debug", name="ensarradbg_uni", script=None, pas="debug"):
        return (f"sbatch --parsable -A m3246_g -C gpu -N 1 --exclusive --no-requeue -q {q} -t 00:30:00 -J {name} "
                f"-o {pw}/logs/%x_%j.out {script or f'{pw}/job/sbatch_arrays_a.sh'} {pw} {m} {CLS} {pas} "
                f"{pw}/tables/{ra.TABLE_NAME}:{tsha}")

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
            "a member missing": {n: {"rc": 0, "verdict": "PASS"} for n in names[:3]},
            "an extra member": {**{n: {"rc": 0, "verdict": "PASS"} for n in names}, "S1_Flux_1": {"rc": 0,
                                                                                                "verdict": "PASS"}},
            "a member rc": {**{n: {"rc": 0, "verdict": "PASS"} for n in names}, names[2]: {"rc": 3, "verdict": "PASS"}},
            "a member STOP": {**{n: {"rc": 0, "verdict": "PASS"} for n in names}, names[1]: {"rc": 0, "verdict": "STOP"}},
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
            out = root / name
            prod = out / "product"
            (prod / "ensemble-columns").mkdir(parents=True)
            (prod / "ensemble-union").mkdir()
            for f in (files if files is not None else [f"{name}.npz", "ensemble-columns/c.npz",
                                                       "ensemble-union/u.npz"]):
                (prod / f).write_bytes(b"x")
            if verdict is not None:
                (out / "run.json").write_text(json.dumps({"verdict": verdict, "node": "nid1"}))
            log.with_suffix(".out").write_text("")
            return SimpleNamespace(wait=lambda: rc), ["fake", name], []

        record = {"attempts": {}}
        g = {"wrapper": self.t}
        a = SimpleNamespace(producer=self.t, srun=list(ra.SRUN) if srun is None else srun, python="py")
        with mock.patch.object(ra.rp, "launch", fake), mock.patch("builtins.print"):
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
        (self.pw / "preflight" / "preflight.json").write_text(json.dumps(pre_doc))
        first_doc = {"pass_all": True, "table": self.TABLE_REF, "plan": self.PLAN_REF,
                     "preflight": {"pass": True, "job": "201"}, "table_step": {"sha256": sha(b"kin")}}
        first_doc.update(first or {})
        (self.pw / "first" / "arrays-run.json").write_text(json.dumps(first_doc))

    def first_table(self, which):
        a = SimpleNamespace(pw=self.pw, which=which)
        g = {"table_ref": self.TABLE_REF, "plan_ref": self.PLAN_REF, "plan": {"gates": {"debug_run": self.DEBUG}},
             "table": {"table": {"path": "table/k.npz"}}}
        record = {}
        return ra.first_table(a, g, record), record

    def test_a_passing_chain_gives_the_recorded_table(self):
        self.write()
        path, record = self.first_table("main")
        self.assertEqual(path, self.tbl)
        self.assertEqual(record["kinematics_table"], {"path": str(self.tbl), "sha256": sha(b"kin")})
        self.assertEqual(record["preflight"], {"pass": True, "job": "201"})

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


if __name__ == "__main__":
    unittest.main()
