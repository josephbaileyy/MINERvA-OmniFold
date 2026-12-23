#!/usr/bin/env python3
"""Tests of the class verifier hook, class_manifest_arrays_a.py (local; no NERSC).
Run: python3 -B tests/test_class_manifest_arrays_a.py [-v]

A fake production PW (preflight, main and repeat records, members' attempts as ensemble_data.publish_verdict leaves
them) goes through the hook; its two TSVs are then parsed by the verifier's OWN readers
(ensemble_class_verify.manifest_rows / repeats_rows, class (A)), so the hook and the verifier are held to one format.
Every refusal is exit 2 with nothing written; a crash (a traceback, exit 1) is a failure, not a refusal.
"""
import contextlib
import copy
import hashlib
import io
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PKG_DIR = Path(__file__).resolve().parent.parent
REL = PKG_DIR.relative_to(PKG_DIR.parents[6]).as_posix()     # the package's path in the checkout
sys.path.insert(0, str(PKG_DIR))
sys.path.insert(0, str(PKG_DIR / "tests"))
import class_manifest_arrays_a as cm  # noqa: E402
import run_arrays_a as ra  # noqa: E402
from test_run_arrays_a import member_files, write_member  # noqa: E402

sys.path.insert(0, str(cm.VERIFIER.parent))
import ensemble_class_verify as ecv  # noqa: E402

CLS = "universes"
REAL_VALIDATION_MEMBERS = copy.deepcopy(cm.VALIDATION_MEMBERS)     # before any test patches it
NAMES = [f"S1_Flux_{i}" for i in range(5)]           # 5 members, 2 per task -> tasks of 2, 2, 1


def other() -> str:
    """A class that is not this run's (the hook takes universes or seeds)."""
    return "seeds" if CLS == "universes" else "universes"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()



SHALLOW_IMPORT = r"""
import sys, types
src = open(sys.argv[1], encoding="utf-8").read()
fake = sys.argv[2]
m = types.ModuleType("shallow")
m.__file__ = fake
sys.modules["shallow"] = m
exec(compile(src, fake, "exec"), m.__dict__)
try:
    getattr(m, sys.argv[3])()
except m.Refused as exc:
    print("REFUSED:", exc)
"""


def shallow_import(src: Path, fake: str, root_fn: str) -> subprocess.CompletedProcess:
    """Import a module's bytes as if it sat at a shallow path (fewer parents than its checkout-root lookup needs), in
    a fresh interpreter, then call its root function: the import must succeed whatever TMPDIR's depth, and the
    lookup must refuse rather than raise IndexError."""
    return subprocess.run([sys.executable, "-I", "-B", "-c", SHALLOW_IMPORT, str(src), fake, root_fn],
                          capture_output=True, text=True)

class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.n = 0
        self.pw = self.t / f"ensemble-arraysa-{CLS}-20261211T010000Z"
        self.table = {"class": CLS, "table": {"path": "table/kin.npz", "cmd": []},
                      "members": [{"name": n, "reference": f"refs/{n}.npz", "reference_sha256": sha(n.encode())}
                                  for n in NAMES]}
        self.plan = {"schema": "x", "classes": {CLS: {"members_per_task": 2}}, "gates": {}, "note": ""}
        self.build()

    def tearDown(self):
        self.tmp.cleanup()

    # ------------------------------------------------------------------------------------------------ the world
    def ref(self, name, doc):
        raw = json.dumps(doc).encode()
        p = self.t / name
        p.write_bytes(raw)
        return {"path": str(p), "sha256": sha(raw)}

    def record(self, which, k, members, **over):
        rec = {"pass": which, "task": k, "class": CLS, "table": self.pre["table"], "plan": self.pre["plan"],
               "preflight": self.pf,
               "kinematics_table": {"path": str(self.pw / "first" / "table" / "kin.npz"), "sha256": sha(b"KIN")},
               "members": members,
               "pass_all": True}
        if which == "repeat":
            rec["c_repeat"] = {"pass": True}
        rec.update(over)
        return rec

    def write(self, rel, doc):
        p = self.pw / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc))
        if rel == "preflight/preflight.json":
            self.sync_preflight()

    def sync_preflight(self):
        """The records' preflight identity carries the digest of the preflight's bytes (run_arrays_a.first_table;
        read 2 of universes139): a test that rewrites the preflight on purpose gets records that name the new bytes,
        so each test still meets the refusal it is about. A rewrite NOT followed by this is the digest test's case."""
        self.pf = {"pass": True, "job": "201", "sha256": sha((self.pw / "preflight" / "preflight.json").read_bytes())}
        if getattr(self, "first", None) is not None:
            self.first["preflight"] = self.pf
        for f in sorted(self.pw.glob("*/**/arrays-run.json")) + sorted(self.pw.glob("first/arrays-run.json")):
            d = json.loads(f.read_text())
            if isinstance(d, dict) and "preflight" in d:
                d["preflight"] = self.pf
                f.write_text(json.dumps(d))

    def build(self, tasks=None):
        self.first = None
        self.pre = {"pass": "preflight", "pass_all": True, "class": CLS,
                    "table": self.ref("table.json", self.table), "plan": self.ref("plan.json", self.plan),
                    "gates": {"debug_run": {"pass": True, "job": {"pass": True, "job": "201"}}}}
        self.write("preflight/preflight.json", self.pre)
        # a799b536 (read 3, #6): the identity comes from the preflight's debug job and the first step's record and
        # kinematics table
        self.first = {"pass": "first", "pass_all": True, "table": self.pre["table"], "plan": self.pre["plan"],
                      "preflight": self.pf, "table_step": {"rc": 0, "sha256": sha(b"KIN")}}
        self.write("first/arrays-run.json", self.first)
        (self.pw / "first" / "table").mkdir(parents=True, exist_ok=True)
        (self.pw / "first" / "table" / "kin.npz").write_bytes(b"KIN")
        self.tasks = [NAMES[i:i + 2] for i in range(0, len(NAMES), 2)] if tasks is None else tasks
        for k, ms in enumerate(self.tasks):
            self.write(f"main/task-{k}/arrays-run.json", self.record("main", k, ms))
            for m in ms:
                write_member(self.pw / f"main/task-{k}/{m}", member_files(m))
            self.write(f"repeat/task-{k}/arrays-run.json", self.record("repeat", k, [ms[0]]))
            write_member(self.pw / f"repeat/task-{k}/{ms[0]}", member_files(ms[0]))

    def run_hook(self, pw=None):
        self.n += 1
        out = self.t / f"out{self.n}"
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = cm.main(["--pw", str(pw or self.pw), "--class", CLS, "--out", str(out)])
        return rc, out, so.getvalue(), se.getvalue()

    def refused(self, contains=None, pw=None):
        try:
            rc, out, so, se = self.run_hook(pw)
        except Exception as e:                       # a crash is not a refusal
            self.fail(f"the hook crashed instead of refusing: {e!r}")
        self.assertEqual(rc, 2, so + se)
        self.assertTrue(se.startswith("STOP: "), se)
        if contains:
            self.assertIn(contains, se)
        self.assertEqual(sorted(out.glob("*.tsv")) if out.exists() else [], [])

    def test_a_preflight_that_is_a_symlink_or_not_an_object_refuses(self):
        """load_hashed (read 3 of universes139): the preflight is read once, a regular JSON object"""
        p = self.pw / "preflight" / "preflight.json"
        real = self.t / "elsewhere-preflight.json"
        real.write_bytes(p.read_bytes())
        p.unlink()
        p.symlink_to(real)
        self.refused("is not a regular file")
        p.unlink()
        p.write_text(json.dumps([self.pre]))
        self.sync_preflight()
        self.refused("is not a JSON object")

    def parsed(self, out):
        rows = ecv.manifest_rows((out / "class-manifest.tsv").read_bytes(), "A")
        reps = ecv.repeats_rows((out / "class-repeats.tsv").read_bytes(), "A", rows)
        return rows, reps

    # ------------------------------------------------------------------------------------------------ the tests
    def test_the_drivers_own_first_record_is_accepted(self):
        """Read 2 of universes139, BLOCKER: the hook's identity is the one run_arrays_a.first_table writes (the debug
        job and the preflight bytes' digest), so a driver-made first record and the records after it pass."""
        a = SimpleNamespace(pw=self.pw, which="first")
        g = {"table_ref": self.pre["table"], "plan_ref": self.pre["plan"], "plan": {"gates": {"debug_run": {}}}}
        rec = {}
        ra.first_table(a, g, rec)
        self.assertEqual(rec["preflight"], self.pf)
        self.write("first/arrays-run.json", {**self.first, "preflight": rec["preflight"]})
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)

    def test_a_preflight_rewritten_after_first_refuses(self):
        p = self.pw / "preflight" / "preflight.json"
        p.write_text(json.dumps({**self.pre, "input_census": {}}))          # NOT through write(): no re-sync
        self.refused("first step")

    def test_a_complete_pw_gives_tsvs_the_verifier_reads(self):
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual(sorted(rows), sorted(f"{n}.npz" for n in NAMES))
        self.assertEqual(len(reps), 3)                          # one witness per main task
        for k, ms in enumerate(self.tasks):
            for m in ms:
                r = rows[f"{m}.npz"]
                att = self.pw / f"main/task-{k}/{m}"
                self.assertEqual(r["attempt"], f"main/task-{k}/{m}")
                self.assertEqual(r["done_sha256"], sha((att / cm.DONE).read_bytes()))
                self.assertEqual(r["product_sha256"], sha((att / f"product/{m}.npz").read_bytes()))
                self.assertEqual(r["side_sha256"], sha((att / "product/ensemble-union/u.npz").read_bytes()))
                self.assertEqual(r["column_sha256"], sha((att / "product/ensemble-columns/c.npz").read_bytes()))
                self.assertEqual(r["reference_sha256"], sha(m.encode()))
                self.assertEqual((r["rejected"], r["rerun_sha256"]), ([], "-"))
            [w] = [x for x in reps if x["attempt"] == f"repeat/task-{k}/{ms[0]}"]
            self.assertEqual(w["member"], f"{ms[0]}.npz")
        # the printed command names exactly the files written, at their sha256
        info = json.loads(so.splitlines()[0])
        self.assertEqual(info["manifest"], f"{out / 'class-manifest.tsv'}:{sha((out / 'class-manifest.tsv').read_bytes())}")
        self.assertEqual((info["members"], info["witnesses"]), (5, 3))
        cmd = so.splitlines()[1].split()
        self.assertEqual(cmd[cmd.index("--root") + 1], str(self.pw))
        self.assertEqual(cmd[cmd.index("--expect-repeats-sha256") + 1], sha((out / "class-repeats.tsv").read_bytes()))

    def test_the_task_count_comes_from_the_table_and_plan_not_a_summary(self):
        """97cc04d2 (read 2, #7): n_tasks = ceil(members / members_per_task) of the re-hashed table and plan; a
        record beyond them is never read, and a plan_summary in the preflight is ignored."""
        self.write("main/task-3/arrays-run.json", {"pass": "main", "task": 3})       # beyond ceil(5/2) = 3
        pre = json.loads((self.pw / "preflight/preflight.json").read_text())
        pre["plan_summary"] = {"n_tasks": 1, "members_per_task": 5}
        self.write("preflight/preflight.json", pre)
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        self.assertEqual(len(self.parsed(out)[0]), 5)

    def test_a_missing_main_task_is_left_out(self):
        for p in sorted((self.pw / "main" / "task-1").rglob("*"), reverse=True):
            p.rmdir() if p.is_dir() else p.unlink()
        (self.pw / "main" / "task-1").rmdir()
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual(sorted(rows), sorted(f"{n}.npz" for n in NAMES[:2] + NAMES[4:]))
        self.assertEqual(len(reps), 2)

    def test_a_debug_pw_refuses(self):
        dbg = self.t / f"ensemble-debug-arraysa-{CLS}-20261211T010000Z"
        self.pw.rename(dbg)
        self.refused("debug PW", pw=dbg)
        dbg.rename(self.pw)
        (self.pw / "ENS-DEBUG-PW.json").write_text("{}")
        self.refused("debug PW")

    def test_the_preflight_must_pass_on_this_class(self):
        for over in ({"pass": "main"}, {"pass_all": False}, {"pass_all": 1}, {"class": other()}):
            with self.subTest(over=over):
                self.write("preflight/preflight.json", {**self.pre, **over})
                self.refused("preflight")
        self.write("preflight/preflight.json", self.pre)
        (self.pw / "preflight/preflight.json").unlink()
        (self.pw / "preflight/preflight.json").symlink_to(self.t / "table.json")
        self.refused()

    def test_the_table_and_plan_are_rehashed(self):
        for what in ("table", "plan"):                  # a readable file at another sha refuses AT the re-hash
            with self.subTest(what=what, bad="another sha"):
                self.write("preflight/preflight.json", {**self.pre, what: {**self.pre[what], "sha256": "0" * 64}})
                self.refused("is not a path at its sha256")
        for what in ("table", "plan"):
            for bad in ({**self.pre[what], "sha256": "0" * 64}, {**self.pre[what], "sha256": "x"}, None, "p",
                        {"path": str(self.t / "missing.json"), "sha256": "0" * 64}):
                with self.subTest(what=what, bad=bad):
                    self.write("preflight/preflight.json", {**self.pre, what: bad})
                    self.refused()
        self.write("preflight/preflight.json", self.pre)
        for i, plan in enumerate(({**self.plan, "classes": {CLS: {"members_per_task": 0}}},
                                  {**self.plan, "classes": {CLS: {"members_per_task": True}}},
                                  {**self.plan, "classes": {CLS: {"members_per_task": 2.0}}},
                                  {**self.plan, "classes": {other(): {"members_per_task": 2}}})):
            with self.subTest(plan=plan["classes"]):
                self.write("preflight/preflight.json", {**self.pre, "plan": self.ref(f"plan{i}.json", plan)})
                self.refused("members_per_task")
        for i, table in enumerate(({**self.table, "class": other()}, {**self.table, "members": {}}, [])):
            with self.subTest(table=str(table)[:40]):
                self.write("preflight/preflight.json", {**self.pre, "table": self.ref(f"table{i}.json", table)})
                self.refused()

    def test_a_main_record_of_another_task_pass_or_identity_refuses(self):
        cases = {"another task": dict(task=2), "another pass": dict(**{"pass": "repeat"}),
                 "another class": dict(**{"class": other()}),
                 "another table": dict(table={**self.pre["table"], "sha256": "f" * 64}),
                 "another plan": dict(plan={**self.pre["plan"], "sha256": "f" * 64}),
                 "a failed preflight": dict(preflight={"pass": False, "job": "201"}),
                 "another preflight job": dict(preflight={"pass": True, "job": "202"}),
                 "an extra preflight field": dict(preflight={"pass": True, "job": "201", "x": 1}),
                 "a preflight without its job": dict(preflight={"pass": True}),
                 "no kinematics table": dict(kinematics_table=None),
                 "a kinematics table without a sha": dict(kinematics_table={"path": "k"}),
                 "another kinematics table": dict(kinematics_table={"path": "k2", "sha256": "d" * 64}),
                 "the kinematics table at another sha": dict(kinematics_table={
                     "path": str(self.pw / "first" / "table" / "kin.npz"), "sha256": "d" * 64}),
                 "no class": dict(**{"class": None})}
        for what, over in cases.items():
            with self.subTest(what=what):
                self.write("main/task-1/arrays-run.json", self.record("main", 1, self.tasks[1], **over))
                self.refused()
        self.write("main/task-1/arrays-run.json", self.record("main", 1, self.tasks[1]))
        self.assertEqual(self.run_hook()[0], 0)

    def test_the_identity_is_the_pws_own_first_step(self):
        """a799b536 (read 3, #6): want_identity -- the preflight's passing debug job, first/arrays-run.json a PASS on
        the preflight's table, plan and job, and the kinematics table re-hashed at <pw>/first/<table.path>."""
        for over in ({"gates": {}}, {"gates": {"debug_run": {"job": {"pass": False, "job": "201"}}}},
                     {"gates": {"debug_run": {"job": {"pass": True, "job": ""}}}},
                     {"gates": {"debug_run": {"job": {"pass": True, "job": 201}}}}):
            with self.subTest(pre=over):
                self.write("preflight/preflight.json", {**self.pre, **over})
                self.refused("debug sacct job")
        self.write("preflight/preflight.json", self.pre)
        for over in ({"pass_all": False}, {"table": {**self.pre["table"], "sha256": "f" * 64}},
                     {"plan": None}, {"preflight": {"pass": True, "job": "202"}},
                     {"preflight": {"pass": True, "job": "201"}}, {"preflight": {**self.pf, "sha256": "0" * 64}},
                     {"table_step": {"rc": 0}},
                     {"table_step": {"sha256": "x"}}):
            with self.subTest(first=over):
                self.write("first/arrays-run.json", {**self.first, **over})
                self.refused("first step")
        self.write("first/arrays-run.json", self.first)
        kin = self.pw / "first" / "table" / "kin.npz"
        kin.write_bytes(b"OTHER")
        self.refused("kinematics")
        kin.unlink()
        self.refused("kinematics")
        (self.t / "kin.npz").write_bytes(b"KIN")
        kin.symlink_to(self.t / "kin.npz")
        self.refused("kinematics")
        kin.unlink()
        kin.write_bytes(b"KIN")
        (self.pw / "first" / "arrays-run.json").unlink()
        self.refused()

    def test_each_task_runs_exactly_its_roster_slice(self):
        """a799b536 (read 3, #6): main task k's members are roster[k*per:(k+1)*per], in order."""
        for members in (list(reversed(self.tasks[1])), self.tasks[1][:1], [*self.tasks[1], NAMES[4]]):
            with self.subTest(members=members):
                self.write("main/task-1/arrays-run.json", self.record("main", 1, members))
                self.refused("slice")

    def test_a_record_names_only_plain_unique_roster_members(self):
        for members in (["S1_Flux_9"], ["../x"], ["S1_Flux_2", "S1_Flux_2"], [self.tasks[0][0]], [5], ["a\tb"]):
            with self.subTest(members=members):
                self.write("main/task-1/arrays-run.json", self.record("main", 1, members))
                self.refused()

    def test_each_attempt_has_exactly_one_product_side_and_column(self):
        att = self.pw / "main/task-0" / NAMES[0]
        good = (att / cm.DONE).read_text()
        marker = json.loads(good)
        prods = marker["products"]
        col = "product/ensemble-columns/c.npz"
        cases = {"no product": {k: v for k, v in prods.items() if k != f"product/{NAMES[0]}.npz"},
                 "another product only": {**{k: v for k, v in prods.items() if k != f"product/{NAMES[0]}.npz"},
                                          "product/S1_Flux_9.npz": "a" * 64},
                 "two columns": {**prods, "product/ensemble-columns/d.npz": "a" * 64},
                 "no column": {k: v for k, v in prods.items() if k != col},
                 "two side files": {**prods, "product/ensemble-union/v.npz": "a" * 64},
                 "no side file": {k: v for k, v in prods.items() if "union" not in k},
                 "a digest not hex": {**prods, col: "X" * 64},
                 "a digest not a string": {**prods, col: 1},
                 "a side name with a tab": {**{k: v for k, v in prods.items() if "union" not in k},
                                            "product/ensemble-union/a\tb.npz": "a" * 64}}
        for what, p in cases.items():
            with self.subTest(what=what):
                (att / cm.DONE).write_text(json.dumps({**marker, "products": p}))
                self.refused()
        for bad in ([], "x", {**marker, "products": []}):
            with self.subTest(marker=str(bad)[:30]):
                (att / cm.DONE).write_text(json.dumps(bad))
                self.refused()
        (att / cm.DONE).unlink()
        self.refused()
        (self.t / "marker").write_text(good)
        (att / cm.DONE).symlink_to(self.t / "marker")
        self.refused()

    def test_every_main_task_needs_its_passing_c_repeat(self):
        first = self.tasks[2][0]
        cases = {"another task": dict(task=1), "another pass": dict(**{"pass": "main"}),
                 "another witness": dict(members=["S1_Flux_3"]), "two witnesses": dict(members=[first, first]),
                 "no witness": dict(members=[]), "not pass_all": dict(pass_all=False),
                 "a failed C-REPEAT": dict(c_repeat={"pass": False}), "no C-REPEAT": dict(c_repeat=None),
                 "pass_all 1": dict(pass_all=1),
                 "another table": dict(table={**self.pre["table"], "sha256": "f" * 64}),
                 "another kinematics table": dict(kinematics_table={"path": "k2", "sha256": "d" * 64})}
        for what, over in cases.items():
            with self.subTest(what=what):
                wit = over.pop("members", [first])
                self.write("repeat/task-2/arrays-run.json", self.record("repeat", 2, wit, **over))
                self.refused()
        (self.pw / "repeat/task-2/arrays-run.json").unlink()
        self.refused("C-REPEAT")

    def test_a_field_of_another_type_refuses_not_crashes(self):
        """FINDING F5 MINOR (97cc04d2; a799b536 too): the hook reads ``(rep.get("c_repeat") or {}).get("pass")`` and
        ``((plan.get("classes") or {}).get(cls) or {}).get(...)``; a truthy non-dict raises AttributeError, outside
        main()'s STOP set (Refused, OSError, ValueError, KeyError, TypeError): a traceback, exit 1, not STOP exit 2."""
        first = self.tasks[2][0]
        with self.subTest(c_repeat=["pass"]):
            self.write("repeat/task-2/arrays-run.json", self.record("repeat", 2, [first], c_repeat=["pass"]))
            self.refused()
        self.write("repeat/task-2/arrays-run.json", self.record("repeat", 2, [first]))
        for i, plan in enumerate(({**self.plan, "classes": ["x"]}, {**self.plan, "classes": {CLS: "x"}}, ["x"])):
            with self.subTest(plan=str(plan)[:40]):
                self.write("preflight/preflight.json", {**self.pre, "plan": self.ref(f"tplan{i}.json", plan)})
                self.refused()
        # a799b536's want_identity: the table's "table" entry read the same way
        table = {**self.table, "table": "table/kin.npz"}
        self.write("preflight/preflight.json", {**self.pre, "table": self.ref("ttable.json", table)})
        self.refused()

    def test_an_existing_output_refuses(self):
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0)
        before = (out / "class-manifest.tsv").read_bytes()
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            self.assertEqual(cm.main(["--pw", str(self.pw), "--class", CLS, "--out", str(out)]), 2)
        self.assertEqual((out / "class-manifest.tsv").read_bytes(), before)

    def failing_open(self, name, at):
        """Path.open whose file for `name` fails at `at` ("write" or "close") with OSError, after a real write."""
        real = Path.open

        def fake(path, *args, **kw):
            fh = real(path, *args, **kw)
            if path.name != name:
                return fh

            class Failing:
                def write(self, text):
                    if at == "write":
                        fh.write(text[: len(text) // 2])
                        raise OSError(28, "No space left on device (test)")
                    return fh.write(text)

                def close(self):
                    fh.close()
                    if at == "close":
                        raise OSError(5, "Input/output error at close (test)")
            return Failing()
        return mock.patch.object(Path, "open", fake)

    def test_a_failed_write_or_close_leaves_no_manifest_file(self):
        # KI 159 / D01: a partial file, or a half pair (manifest without repeats), must not be left behind
        for name in ("class-manifest.tsv", "class-repeats.tsv"):
            for at in ("write", "close"):
                with self.subTest(name=name, at=at), self.failing_open(name, at):
                    self.refused()

    def test_a_refused_second_file_leaves_neither_and_never_touches_the_existing_one(self):
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, so + se)
        (out / "class-manifest.tsv").unlink()
        before = (out / "class-repeats.tsv").read_bytes()
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            self.assertEqual(cm.main(["--pw", str(self.pw), "--class", CLS, "--out", str(out)]), 2)
        self.assertFalse((out / "class-manifest.tsv").exists(), "the first manifest was left behind")
        self.assertEqual((out / "class-repeats.tsv").read_bytes(), before)

    def test_the_verifier_and_the_hook_agree_on_the_formats(self):
        self.assertEqual((cm.MANIFEST_SCHEMA, cm.REPEATS_SCHEMA), (ecv.MANIFEST_SCHEMA, ecv.REPEATS_SCHEMA))
        self.assertEqual((cm.MANIFEST_COLUMNS, cm.REPEATS_COLUMNS), (ecv.MANIFEST_COLUMNS, ecv.REPEATS_COLUMNS))
        self.assertEqual(cm.VERIFIER.name, "ensemble_class_verify.py")
        self.assertTrue(cm.VERIFIER.is_file())


class SeedsHook(Hook):
    """Every Hook test again, on a seeds PW (C_seed member names, class seeds)."""
    def setUp(self):
        p = mock.patch.multiple(sys.modules[__name__], CLS="seeds",
                                NAMES=["S1seed45_b1_j101", "S1seed45_b2_j102", "S1seed48_b11_j111",
                                       "S1seed51_b10_j110", "S1seed54_b20_j120"])
        p.start()
        self.addCleanup(p.stop)
        super().setUp()

    def test_the_pw_and_records_name_seeds(self):
        self.assertEqual((CLS, self.pw.name, self.pre["class"]),
                         ("seeds", "ensemble-arraysa-seeds-20261211T010000Z", "seeds"))


class EveryClass(unittest.TestCase):
    def test_the_hook_accepts_every_driver_class(self):
        """--class takes each of run_arrays_a.CLASSES (setA, LANE 2, included): a missing PW then refuses inside the
        hook (an int rc), never at argparse (SystemExit 2)"""
        with tempfile.TemporaryDirectory() as t:
            for cls in ra.CLASSES:
                with self.subTest(cls=cls), contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()) as err:
                    try:
                        rc = cm.main(["--pw", f"{t}/ensemble-arraysa-{cls}-20261211T010000Z", "--class", cls,
                                      "--out", f"{t}/out-{cls}"])
                    except SystemExit as e:
                        self.fail(f"argparse refused --class {cls}: {e.code} {err.getvalue()[-200:]}")
                    self.assertIsInstance(rc, int)
                    self.assertNotEqual(rc, 0)

    def test_the_roster_classes_are_the_drivers_reference_free_ones(self):
        """every DEF 139 class but cresp139 (C-BIND, no roster 139 verifier) is keyed by its roster's class column, so
        the hook prints the roster verifier's argv for it, never the DEF 135 verifier's"""
        want = {c: s["roster_class"] for c, s in ra.CLASSES.items() if ra.reference_free(c)}
        self.assertEqual(cm.ROSTER_CLASSES, want)
        self.assertEqual(cm.ROSTER_CLASSES["periods139r"], "C_PL,5D")

    def test_the_printed_command_is_the_roster_verifiers(self):
        """review of #2638, D14: what the hook prints for each of those classes, not only the map it is keyed by"""
        rel = "KNOWN_ISSUES.md"                                       # any tracked file: only its presence is asked
        for cls, ensemble in cm.ROSTER_CLASSES.items():
            with self.subTest(cls), tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as so, \
                    mock.patch.multiple(cm, build=lambda *a: ([], []), roster_pins=lambda *a: (rel, "1" * 64, "2" * 64),
                                        part_rows=lambda *a: ([], [], {}), repo_root=lambda: Path(t)):
                (Path(t) / rel).touch()
                part = ["--part", f"{t}/part", "--expect-part-sha256", "3" * 64] if cls in cm.PART_CLASSES else []
                rc = cm.main(["--pw", f"{t}/ensemble-arraysa-{cls}-20261211T010000Z", "--class", cls, "--out", f"{t}/out", *part])
                self.assertEqual(rc, 0)
                cmd = shlex.split(so.getvalue().splitlines()[-1])
                self.assertEqual((cmd[3], cmd[cmd.index("--class") + 1], cmd[cmd.index("--definition") + 1]),
                                 (str(cm.ROSTER_VERIFIER), ensemble, "139"))

    def test_a_one_member_fix_validation_has_no_class_verifier(self):
        """review of #2581, D5: the hook refuses periodsfix by name, before it reads the PW or writes anything; so an
        existing PW with a debug marker gets this refusal, not the debug one (review of #2638, D9)"""
        for name in ("ensemble-arraysa-periodsfix-20261211T010000Z", "ensemble-debug-arraysa-periodsfix-20261211T010000Z"):
            for marker in (False, True):
                with self.subTest(name, marker=marker), tempfile.TemporaryDirectory() as t, \
                        contextlib.redirect_stdout(io.StringIO()) as so, contextlib.redirect_stderr(io.StringIO()) as se:
                    if marker:
                        (Path(t) / name).mkdir()
                        (Path(t) / name / "ENS-DEBUG-PW.json").write_text("{}\n")
                    rc = cm.main(["--pw", f"{t}/{name}", "--class", "periodsfix", "--out", f"{t}/out"])
                    self.assertFalse((Path(t) / "out").exists())
                    self.assertNotEqual(rc, 0)
                    self.assertIn("periodsfix has no class verifier and no class manifest", so.getvalue() + se.getvalue())


class CrespHook(Hook):
    """Every Hook test again, on a cresp135 PW (C_resp's DEF 135 validation): no verifier command; the hook CERTIFIES
    the validation itself (read-cresp-1 BLOCKER): every member's main attempt and witness re-hashed, C-BIND passing,
    the witness on another node."""
    CONTROLS = {"C-BIND": {"pass": True}, "C-PINS": {"pass": True}, "C-REHASH": {"pass": True}}

    def setUp(self):
        p = mock.patch.multiple(sys.modules[__name__], CLS="cresp135")
        p.start()
        self.addCleanup(p.stop)
        super().setUp()

    def validated(self, out, name, node, controls=None, verdict="PASS", **over):
        """run.json as ensemble_data writes it, bound to the member (stem, reference), its product, its pass record's
        node and a Slurm job of its own (read-cresp-2)"""
        files = member_files(name)
        refs = {m["name"]: m.get("reference_sha256") for m in self.table["members"]}
        run = {"verdict": verdict, "node": node, "controls": controls or self.CONTROLS, "stem": name,
               "reference_sha256": refs.get(name), "product_sha256": sha(files[f"product/{name}.npz"]),
               "product_identity_sha256": sha(b"identity"), "slurm_job": f"9{node}", "writer": "s5p_numerics",
               "mode": "reference", **over}
        write_member(out, {**files, "run.json": json.dumps(run).encode()}, run_verdict=None)

    def validation_members(self):
        """the hook's fixed member set, patched to this fixture's table (the real one: CrespOneMember)"""
        return {"cresp135": {m["name"]: m["reference_sha256"] for m in self.table["members"]}}

    def record(self, which, k, members, **over):
        """the driver's records carry the node each pass ran on (run_arrays_a.witness_gate)"""
        return super().record(which, k, members, **{"node": "nid2" if which == "repeat" else "nid1", **over})

    def build(self, tasks=None):
        p = mock.patch.object(cm, "VALIDATION_MEMBERS", self.validation_members())
        p.start()
        self.addCleanup(p.stop)
        super().build(tasks)
        for k, ms in enumerate(self.tasks):
            for m in ms:
                self.validated(self.pw / f"main/task-{k}/{m}", m, "nid1")
            self.validated(self.pw / f"repeat/task-{k}/{ms[0]}", ms[0], "nid2")

    def test_a_missing_main_task_is_left_out(self):
        """the base class's case, inverted: a validation class has no verifier to report it INCOMPLETE, so it refuses"""
        for p in sorted((self.pw / "main" / "task-1").rglob("*"), reverse=True):
            p.rmdir() if p.is_dir() else p.unlink()
        (self.pw / "main" / "task-1").rmdir()
        self.refused("is missing")

    def test_a_complete_pw_gives_tsvs_the_verifier_reads(self):
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual(sorted(rows), sorted(f"{n}.npz" for n in NAMES))
        self.assertEqual(len(reps), 3)                          # the C-REPEAT witnesses are still required rows
        info = json.loads(so.splitlines()[0])
        rs = sha((out / "class-repeats.tsv").read_bytes())
        self.assertEqual(info["repeats"], f"{out / 'class-repeats.tsv'}:{rs}")
        self.assertEqual(len(so.splitlines()), 2, so)
        self.assertTrue(so.splitlines()[1].startswith(f"VALIDATION PASS: cresp135, {len(NAMES)} member(s) certified"), so)
        self.assertIn(rs, so.splitlines()[1])
        self.assertNotIn(cm.VERIFIER.name, so)

    def test_the_certification_refusals(self):
        def no_main_record():
            (self.pw / "main/task-2/arrays-run.json").unlink()

        def main_failed():
            f = self.pw / "main/task-0/arrays-run.json"
            d = json.loads(f.read_text())
            d["pass_all"] = False
            f.write_text(json.dumps(d))

        def same_node():
            self.write("repeat/task-1/arrays-run.json", self.record("repeat", 1, [self.tasks[1][0]], node="nid1"))

        def no_node():
            self.write("main/task-2/arrays-run.json", self.record("main", 2, self.tasks[2], node=None))

        def changed_product():                          # the file changed after its done marker
            (self.pw / f"main/task-0/{NAMES[0]}/product/{NAMES[0]}.npz").write_bytes(b"REF2")

        def changed_witness():
            (self.pw / f"repeat/task-1/{NAMES[2]}/product/ensemble-columns/c.npz").write_bytes(b"col2")

        def changed_sums():
            (self.pw / f"main/task-1/{NAMES[3]}/SHA256SUMS").write_bytes(b"x")

        def symlinked_product():
            f = self.pw / f"main/task-0/{NAMES[1]}/product/{NAMES[1]}.npz"
            real = self.t / "elsewhere.npz"
            real.write_bytes(f.read_bytes())
            f.unlink()
            f.symlink_to(real)

        cases = {
            "a missing main record": (no_main_record, "is missing"),
            "a failed main record": (main_failed, "not a passing main record"),
            "the witness on the main node": (same_node, "node other than"),
            "a main record without its node": (no_node, "pass record's node"),
            "a product changed after its marker": (changed_product, "plain file at the done marker's digest"),
            "a witness file changed": (changed_witness, "plain file at the done marker's digest"),
            "SHA256SUMS not the marker's": (changed_sums, "SHA256SUMS"),
            "a symlinked product": (symlinked_product, "no link on its path"),
            "C-BIND failing": (lambda: self.validated(self.pw / f"main/task-0/{NAMES[0]}", NAMES[0], "nid1",
                                                      {**self.CONTROLS, "C-BIND": {"pass": False}}), "C-BIND"),
            "no C-BIND": (lambda: self.validated(self.pw / f"main/task-0/{NAMES[0]}", NAMES[0], "nid1",
                                                 {"C-PINS": {"pass": True}}), "C-BIND"),
            "another control failing": (lambda: self.validated(self.pw / f"main/task-2/{NAMES[4]}", NAMES[4], "nid1",
                                                               {**self.CONTROLS, "C-PINS": {"pass": False}}), "C-BIND"),
            "a FAIL run.json": (lambda: self.validated(self.pw / f"repeat/task-0/{NAMES[0]}", NAMES[0], "nid2",
                                                       verdict="FAIL"), "run.json is not a PASS"),
            "a FAIL done marker": (lambda: write_member(self.pw / f"main/task-1/{NAMES[2]}", member_files(NAMES[2]),
                                                        done_verdict="FAIL"), "not a PASS naming run.json"),
        }
        for what, (break_it, why) in cases.items():
            with self.subTest(what):
                self.tearDown()
                self.setUp()
                break_it()
                self.refused(why)

    def test_the_refusals_of_read_cresp_2(self):
        """read-cresp-2's BLOCKERs: run.json bound to its member, product, record node and a Slurm job; the witness
        another job on another node with the main attempt's identity, writer and bitwise side file and column;
        SHA256SUMS listing exactly the products; no link from the PW down; no "." keys; the fixed member set"""
        n0, n2 = NAMES[0], NAMES[2]
        def main0():                                    # the paths of the CURRENT world (setUp makes a new one)
            return self.pw / f"main/task-0/{n0}"

        def wit1():
            return self.pw / f"repeat/task-1/{n2}"

        def substituted_witness():                      # its run.json names the main node and another reference
            self.validated(wit1(), n2, "nid1", reference_sha256=sha(b"other"))

        def witness_run_on_main_node():
            self.validated(wit1(), n2, "nid1")

        def same_job():
            self.validated(wit1(), n2, "nid2", slurm_job="9nid1")

        def no_job():
            self.validated(main0(), n0, "nid1", slurm_job=None)

        def other_stem():
            self.validated(main0(), n0, "nid1", stem=NAMES[1])

        def other_product_digest():
            self.validated(main0(), n0, "nid1", product_sha256=sha(b"other"))

        def other_identity():
            self.validated(wit1(), n2, "nid2", product_identity_sha256=sha(b"other"))

        def other_writer():
            self.validated(wit1(), n2, "nid2", writer="s5c")

        def witness_column_differs():                   # a consistent publication, but not the main's bytes
            files = {**member_files(n2), "product/ensemble-columns/c.npz": b"col2"}
            run = json.loads((wit1() / "run.json").read_text())
            write_member(wit1(), {**files, "run.json": json.dumps(run).encode()}, run_verdict=None)

        def sums_lists_more():                          # the marker pins a listing that is not its products
            sums = wit1() / "SHA256SUMS"
            raw = sums.read_bytes() + f"{sha(b'x')}  zz-extra\n".encode()
            sums.write_bytes(raw)
            d = json.loads((wit1() / cm.DONE).read_text())
            d["sha256sums_sha256"] = sha(raw)
            (wit1() / cm.DONE).write_text(json.dumps(d))

        def dot_key():
            files = {**member_files(n0), "./run.json": (main0() / "run.json").read_bytes()}
            write_member(main0(), {**files, "run.json": (main0() / "run.json").read_bytes()}, run_verdict=None)

        def linked_attempt():                           # the attempt directory itself is a link
            real = self.t / "elsewhere-attempt"
            wit1().rename(real)
            wit1().symlink_to(real)

        def marker_not_json():
            (main0() / cm.DONE).write_text("{")

        def no_members():
            self.table["members"] = []
            self.build(tasks=[])
            cm.VALIDATION_MEMBERS = {CLS: {n: sha(n.encode()) for n in NAMES}}

        def other_reference_in_table():
            self.table["members"][0]["reference_sha256"] = sha(b"other")
            self.build()
            cm.VALIDATION_MEMBERS = {CLS: {n: sha(n.encode()) for n in NAMES}}

        def duplicate_member():                         # the fixed set's map would hide a repeated row
            self.table["members"].append(dict(self.table["members"][0]))
            self.build()
            cm.VALIDATION_MEMBERS = {CLS: {n: sha(n.encode()) for n in NAMES}}

        def unsorted_sums():
            sums = wit1() / "SHA256SUMS"
            raw = "".join(reversed(sums.read_text().splitlines(keepends=True))).encode()
            sums.write_bytes(raw)
            d = json.loads((wit1() / cm.DONE).read_text())
            d["sha256sums_sha256"] = sha(raw)
            (wit1() / cm.DONE).write_text(json.dumps(d))

        def sums_digest_not_the_markers():              # the listing is right, the marker pins other bytes
            d = json.loads((wit1() / cm.DONE).read_text())
            d["sha256sums_sha256"] = sha(b"other")
            (wit1() / cm.DONE).write_text(json.dumps(d))

        def other_reference_only():                     # node, job, product all right
            self.validated(main0(), n0, "nid1", reference_sha256=sha(b"other"))

        cases = {
            "the marker pinning other SHA256SUMS bytes": (sums_digest_not_the_markers, "SHA256SUMS is not the done"),
            "run.json at another reference only": (other_reference_only, "['reference_sha256']"),
            "a table member twice": (duplicate_member, "fixed set"),
            "SHA256SUMS not sorted": (unsorted_sums, "not sorted"),
            "a substituted witness": (substituted_witness, "bound to member"),
            "a witness run.json on the main node": (witness_run_on_main_node, "bound to member"),
            "the witness the main attempt's Slurm job": (same_job, "own Slurm job or node"),
            "no Slurm job": (no_job, "no Slurm job"),
            "another stem": (other_stem, "['stem']"),
            "run.json's product not the marker's": (other_product_digest, "['product_sha256']"),
            "another product identity": (other_identity, "product_identity_sha256 is not"),
            "another writer": (other_writer, "writer is not"),
            "the witness's column not the main's": (witness_column_differs, "bit for bit"),
            "SHA256SUMS listing more than the products": (sums_lists_more, "listing exactly its products"),
            "a ./run.json key": (dot_key, "'./run.json'"),
            "a linked attempt directory": (linked_attempt, "no link on its path"),
            "a marker that is not JSON": (marker_not_json, "not JSON"),
            "a table of no members": (no_members, "fixed set"),
            "a table member at another reference": (other_reference_in_table, "fixed set"),
        }
        for what, (break_it, why) in cases.items():
            with self.subTest(what):
                self.tearDown()
                self.setUp()
                break_it()
                self.refused(why)
        self.tearDown()
        self.setUp()
        self.assertEqual(self.run_hook()[0], 0)          # the control: the same world unbroken passes

    def test_the_row_is_the_certified_markers(self):
        """bound_row: a marker that differs between certify's read and files_of's (a swap between the two reads) refuses
        (kills CR-hook-row-unbound, a VM survivor of cresp135-mut-fe574e67)"""
        real = cm.files_of

        def swapped(pw, attempt, ref):
            row = real(pw, attempt, ref)
            return {**row, "column_sha256": sha(b"swapped")} if attempt.startswith("repeat/") else row
        with mock.patch.object(cm, "files_of", swapped):
            self.refused("the row's digests are not the certified done marker's")

    def test_the_validation_members_are_the_drivers(self):
        """the hook's fixed set is run_arrays_a's roster, the committed table's one member, at the committed MP-1
        reference's digest"""
        want = REAL_VALIDATION_MEMBERS["cresp135"]
        self.assertEqual(sorted(want), sorted(n[:-len(".npz")] for n in ra.CLASSES["cresp135"]["roster_members"]))
        table = json.loads((PKG_DIR / "tables" / "arrays-a-cresp135.json").read_bytes())
        self.assertEqual({m["name"]: m["reference_sha256"] for m in table["members"]}, want)
        for name, digest in want.items():
            ref = [m for m in table["members"] if m["name"] == name][0]["reference"]
            self.assertEqual(sha((PKG_DIR.parents[6] / ref).read_bytes()), digest)

    def test_one_real_member_end_to_end(self):
        """read-cresp-2: the real one-member world (the class's member and reference, one task, its witness on another
        node) passes against the hook's REAL fixed set; the same world with the witness's column changed refuses"""
        name, digest = next(iter(REAL_VALIDATION_MEMBERS["cresp135"].items()))
        self.table["members"] = [{"name": name, "reference": f"refs/{name}.npz", "reference_sha256": digest}]
        self.plan["classes"]["cresp135"]["members_per_task"] = 1
        self.validation_members = lambda: REAL_VALIDATION_MEMBERS
        self.build(tasks=[[name]])
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual((sorted(rows), len(reps)), ([f"{name}.npz"], 1))
        self.assertTrue(so.splitlines()[1].startswith("VALIDATION PASS: cresp135, 1 member(s) certified"), so)
        wit = self.pw / f"repeat/task-0/{name}"
        run = (wit / "run.json").read_bytes()
        write_member(wit, {**member_files(name), "product/ensemble-columns/c.npz": b"col2", "run.json": run},
                     run_verdict=None)
        self.refused("bit for bit")

    def test_a_table_member_without_a_main_attempt_refuses(self):
        """the table names a member no task ran (a 6th name): the last task's record is not its roster slice, which
        refuses before the coverage check (that check is a second guard: CR-hook-coverage-unchecked is equivalent)"""
        self.table["members"].append({"name": "mp1s1_extra_b-_j-", "reference": "refs/x.npz",
                                      "reference_sha256": sha(b"x")})
        self.build(tasks=self.tasks)
        self.refused("not the roster's slice")


class Cresp139Hook(CrespHook):
    """Every CrespHook test again, on a cresp139 PW (C_resp's DEF 139 array): certified like cresp135, with ONE
    kinematics table per member (the first step's table_steps; every record's kinematics_table holds them all)."""

    def setUp(self):
        p = mock.patch.multiple(sys.modules[__name__], CLS="cresp139")
        p.start()
        self.addCleanup(p.stop)
        Hook.setUp(self)

    def tables_of(self):
        return [{"member": m["name"], "path": f"table/{m['name']}.npz", "cmd": []} for m in self.table["members"]]

    def kin(self):
        return {t["member"]: {"path": str(self.pw / "first" / t["path"]), "sha256": sha(t["member"].encode())}
                for t in self.tables_of()}

    def validation_members(self):
        return {"cresp139": {m["name"]: m["reference_sha256"] for m in self.table["members"]}}

    def record(self, which, k, members, **over):
        return super().record(which, k, members, **{"kinematics_table": self.kin(), **over})

    def build(self, tasks=None):
        self.table.pop("table", None)
        self.table["tables"] = self.tables_of()
        super().build(tasks)
        for t in self.tables_of():
            (self.pw / "first" / t["path"]).write_bytes(t["member"].encode())
        self.first.pop("table_step", None)
        self.first["table_steps"] = {t["member"]: {"rc": 0, "sha256": sha(t["member"].encode())}
                                     for t in self.tables_of()}
        self.write("first/arrays-run.json", self.first)

    def test_a_complete_pw_gives_tsvs_the_verifier_reads(self):
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual(sorted(rows), sorted(f"{n}.npz" for n in NAMES))
        self.assertEqual(len(reps), 3)
        self.assertEqual(len(so.splitlines()), 2, so)
        self.assertTrue(so.splitlines()[1].startswith(f"CERTIFIED: cresp139, {len(NAMES)} of 11 C_resp rows"), so)
        self.assertIn(sha((out / "class-repeats.tsv").read_bytes()), so.splitlines()[1])
        self.assertNotIn(cm.VERIFIER.name, so)

    def test_the_per_member_tables_are_each_re_hashed(self):
        n0 = NAMES[0]

        def edit_first(**over):
            def f():
                self.first.update(over)
                self.write("first/arrays-run.json", self.first)
            return f
        steps = self.first["table_steps"]

        def symlink_same_bytes():
            # the target holds the table's own bytes, so only the symlink check can refuse (read-cresp139-2 MINOR 1:
            # a dangling target was refused by is_file() too, and CR139-hook-pm-symlink-ok survived)
            p = self.pw / "first" / f"table/{n0}.npz"
            (self.t / "x").write_bytes(p.read_bytes())
            p.unlink()
            p.symlink_to(self.t / "x")
        bad = {"a member's step missing": edit_first(table_steps={k: v for k, v in steps.items() if k != n0}),
               "an extra step": edit_first(table_steps={**steps, "x": {"rc": 0, "sha256": "0" * 64}}),
               "another digest": edit_first(table_steps={**steps, n0: {"rc": 0, "sha256": "0" * 64}}),
               "a failed step": edit_first(table_steps={**steps, n0: {**steps[n0], "rc": 1}}),   # read-cresp139-1 MINOR 2
               "the shared form only": edit_first(table_steps=None, table_step={"rc": 0, "sha256": sha(b"KIN")}),
               "a table edited": lambda: (self.pw / "first" / f"table/{n0}.npz").write_bytes(b"edited"),
               "a table a symlink": symlink_same_bytes}
        for what, corrupt in bad.items():
            with self.subTest(what):
                self.build()
                corrupt()
                self.refused("kinematics table" if what.startswith("a table") or what in ("another digest", "a failed step")
                             else "table step")

    def test_the_identity_is_the_pws_own_first_step(self):
        """the base case on the per-dump identity: the preflight's passing debug job, then first/arrays-run.json a PASS
        on the preflight's table, plan and job, with one table step per member (each table: the case above)"""
        for over in ({"gates": {}}, {"gates": {"debug_run": {"job": {"pass": False, "job": "201"}}}}):
            with self.subTest(pre=over):
                self.write("preflight/preflight.json", {**self.pre, **over})
                self.refused("debug sacct job")
        self.write("preflight/preflight.json", self.pre)
        for over in ({"pass_all": False}, {"table": {**self.pre["table"], "sha256": "f" * 64}},
                     {"plan": None}, {"preflight": {"pass": True, "job": "202"}},
                     {"preflight": {**self.pf, "sha256": "0" * 64}}, {"table_steps": None}, {"table_steps": {}}):
            with self.subTest(first=over):
                self.write("first/arrays-run.json", {**self.first, **over})
                self.refused("first step")

    def test_a_record_with_another_members_table_refuses(self):
        kin = self.kin()
        kin[NAMES[1]] = kin[NAMES[0]]
        self.write("main/task-1/arrays-run.json", self.record("main", 1, self.tasks[1], kinematics_table=kin))
        self.refused("differs from the PW's own")

    def test_one_real_member_end_to_end(self):
        """the real 11-member world (the class's members and U-B references, tasks of 4, each witness on another node)
        passes against the hook's REAL fixed set; the same world with a witness's column changed refuses"""
        real = REAL_VALIDATION_MEMBERS["cresp139"]
        names = list(real)
        self.table["members"] = [{"name": n, "reference": f"/pscratch/u1b/{n}.npz", "reference_sha256": real[n]}
                                 for n in names]
        self.plan["classes"]["cresp139"]["members_per_task"] = 4
        self.validation_members = lambda: REAL_VALIDATION_MEMBERS
        self.build(tasks=[names[i:i + 4] for i in range(0, 11, 4)])
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual((sorted(rows), len(reps)), (sorted(f"{n}.npz" for n in names), 3))
        self.assertTrue(so.splitlines()[1].startswith("CERTIFIED: cresp139, 11 of 11 C_resp rows"), so)
        wit = self.pw / f"repeat/task-2/{names[8]}"
        run = (wit / "run.json").read_bytes()
        write_member(wit, {**member_files(names[8]), "product/ensemble-columns/c.npz": b"col2", "run.json": run},
                     run_verdict=None)
        self.refused("bit for bit")

    def test_the_validation_members_are_the_drivers(self):
        """the hook's fixed set is the committed table's 11 members at the committed DEF 139 roster's digests"""
        want = REAL_VALIDATION_MEMBERS["cresp139"]
        table = json.loads((PKG_DIR / "tables" / "arrays-a-cresp139.json").read_bytes())
        self.assertEqual({m["name"]: m["reference_sha256"] for m in table["members"]}, want)
        roster = (PKG_DIR / "tables" / "rosters" / "cresp-139.tsv").read_text().splitlines()[1:]
        self.assertEqual({l.split("\t")[3][:-len(".npz")]: l.split("\t")[4] for l in roster}, want)
        self.assertEqual(len(want), ra.CLASSES["cresp139"]["n_members"])
        self.assertEqual(cm.PER_MEMBER_TABLES, tuple(c for c, v in ra.CLASSES.items() if v.get("per_member_tables")))


class U139Hook(Hook):
    """Every Hook test again, on a universes139 PW (DEF 139: reference-free members, roster-keyed rows)."""
    CLS139, ROSTER139, KEY139 = "universes139", "tables/rosters/universes-139.tsv", "universes"

    def setUp(self):
        p = mock.patch.multiple(sys.modules[__name__], CLS=self.CLS139)
        p.start()
        self.addCleanup(p.stop)
        super().setUp()
        for m in self.table["members"]:                     # reference-free: reads instead of a reference
            m.pop("reference")
            m.pop("reference_sha256")
            m["reads"] = {f"/pscratch/in/{m['name']}.npy": sha(m["name"].encode())}
        self.table["roster"] = {"path": f"{REL}/{self.ROSTER139}", "sha256": sha(b"the 139 roster")}
        self.table["input_manifest"] = {"path": f"{REL}/inputs-139.json", "sha256": sha(b"the 139 inputs")}
        self.table["definition"] = {"def": "139", "run": "production: reference-free"}
        self.build()

    def want_line(self, out):
        """The hook's second line, built here from the fixture and the fixed template (fs4-readout's answers,
        2026-12-18): the roster-139 verifier's (A) argv when the roster is in the checkout, else the stated wait."""
        if not (cm.repo_root() / REL / self.ROSTER139).is_file():
            return None
        man, rep = out / "class-manifest.tsv", out / "class-repeats.tsv"
        return shlex.join(["python3", "-I", "-B", str(PKG_DIR.parent / "class-verifier-20261209" / "class_verify_roster139.py"),
                           "--kind", "A", "--class", self.KEY139, "--manifest", str(man),
                           "--expect-manifest-sha256", sha(man.read_bytes()), "--root", str(self.pw),
                           "--roster-139", str(cm.repo_root() / REL / self.ROSTER139),
                           "--expect-roster-sha256", sha(b"the 139 roster"), "--definition", "139",
                           "--expect-input-manifest-sha256", sha(b"the 139 inputs"), "--repeats", str(rep),
                           "--expect-repeats-sha256", sha(rep.read_bytes()), "--report", str(out / "class-verify.json")])

    def parsed(self, out):
        """the verifier's readers with the one 139 difference undone: its reference_sha256 "-" (the verifier has no
        --roster mode yet; test_the_verifier_does_not_yet_read_139_rows pins that) read as a placeholder digest"""
        lines, col = (out / "class-manifest.tsv").read_text().split("\n"), None
        for i, l in enumerate(lines):
            f = l.split("\t")
            if col is None and "reference_sha256" in f:
                col = f.index("reference_sha256")
            elif col is not None and len(f) > col and not l.startswith("#"):
                self.assertEqual(f[col], "-")
                f[col] = "0" * 64
                lines[i] = "\t".join(f)
        rows = ecv.manifest_rows("\n".join(lines).encode(), "A")
        return rows, ecv.repeats_rows((out / "class-repeats.tsv").read_bytes(), "A", rows)

    def test_a_complete_pw_gives_tsvs_the_verifier_reads(self):
        """the base test, but with the 139 differences: no reference digest, and the roster printed instead of a verifier command"""
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual(sorted(rows), sorted(f"{n}.npz" for n in NAMES))
        self.assertEqual(len(reps), 3)                          # one witness per main task
        for k, ms in enumerate(self.tasks):
            for m in ms:
                r = rows[f"{m}.npz"]
                att = self.pw / f"main/task-{k}/{m}"
                self.assertEqual(r["attempt"], f"main/task-{k}/{m}")
                self.assertEqual(r["done_sha256"], sha((att / cm.DONE).read_bytes()))
                self.assertEqual(r["product_sha256"], sha((att / f"product/{m}.npz").read_bytes()))
                self.assertEqual(r["side_sha256"], sha((att / "product/ensemble-union/u.npz").read_bytes()))
                self.assertEqual(r["column_sha256"], sha((att / "product/ensemble-columns/c.npz").read_bytes()))
                self.assertEqual(r["reference_sha256"], "0" * 64)   # the hook's "-", via parsed()
                self.assertEqual((r["rejected"], r["rerun_sha256"]), ([], "-"))
            [w] = [x for x in reps if x["attempt"] == f"repeat/task-{k}/{ms[0]}"]
            self.assertEqual(w["member"], f"{ms[0]}.npz")
        # the printed command names exactly the files written, at their sha256
        info = json.loads(so.splitlines()[0])
        self.assertEqual(info["manifest"], f"{out / 'class-manifest.tsv'}:{sha((out / 'class-manifest.tsv').read_bytes())}")
        self.assertEqual((info["members"], info["witnesses"]), (5, 3))
        want = self.want_line(out)
        if want is None:                                        # setA139 at M: its roster is not in the checkout
            self.assertTrue(so.splitlines()[1].startswith(
                f"VERIFIER: class_verify_roster139.py (fs4-readout) --kind A; waits on a tracked 139 roster for "
                f"{self.CLS139} ("), so)
        else:
            self.assertEqual(so.splitlines()[1], want)
        self.assertEqual(len(so.splitlines()), 2, so)

    def test_the_release_verifier_refuses_139_rows_so_the_roster_verifier_is_named(self):
        """the release (A) verifier refuses a reference-free row, which is why these classes name
        class_verify_roster139.py, never ensemble_class_verify.py"""
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        with self.assertRaises(ecv.Refused):
            ecv.manifest_rows((out / "class-manifest.tsv").read_bytes(), "A")

    def test_rows_are_keyed_by_the_roster_stem_with_no_reference(self):
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows = [l.split("\t") for l in (out / "class-manifest.tsv").read_text().splitlines() if l and not l.startswith("#")]
        head, body = rows[0], rows[1:]
        self.assertEqual(sorted(r[head.index("member")] for r in body), sorted(f"{n}.npz" for n in NAMES))
        self.assertEqual({r[head.index("reference_sha256")] for r in body}, {"-"})
        self.assertNotIn("ensemble_class_verify.py", so.splitlines()[1])
        self.assertIn("class_verify_roster139.py", so.splitlines()[1])

    def test_a_member_with_a_reference_is_not_reference_free(self):
        """a 139 table member that names a reference keys its row by the reference (the 135 form): pinned so a mixed
        table is visible (check_table_139 refuses such a table before any job runs)"""
        self.table["members"][0]["reference"] = f"refs/{NAMES[0]}.npz"
        self.table["members"][0]["reference_sha256"] = sha(NAMES[0].encode())
        self.build()
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        man = (out / "class-manifest.tsv").read_text()
        self.assertIn(sha(NAMES[0].encode()), man)

    def test_the_roster_pins_come_from_the_preflight_table_or_refuse(self):
        """roster_pins reads the table the passing preflight names, at its sha256, and refuses a table of another
        class or definition, a roster path that is not a plain tracked-tree path, or a missing digest"""
        cases = {
            "definition 135": lambda t: t.__setitem__("definition", {"def": "135"}),
            "no definition": lambda t: t.pop("definition"),
            "another class": lambda t: t.__setitem__("class", "laterals139" if self.CLS139 != "laterals139" else "x"),
            "a .. path": lambda t: t["roster"].__setitem__("path", f"{REL}/../../x.tsv"),
            "an absolute path": lambda t: t["roster"].__setitem__("path", f"/{REL}/{self.ROSTER139}"),
            "outside docs/orchestration/state": lambda t: t["roster"].__setitem__("path", "nd-unfolding/x.tsv"),
            "a roster digest that is not hex": lambda t: t["roster"].__setitem__("sha256", "r" * 64),
            "no input manifest digest": lambda t: t["input_manifest"].pop("sha256"),
            "a dot segment": lambda t: t["roster"].__setitem__("path", f"{REL}/./{self.ROSTER139}"),
            "an empty segment": lambda t: t["roster"].__setitem__("path", f"{REL}//{self.ROSTER139}"),
            "a roster digest as a JSON number": lambda t: t["roster"].__setitem__("sha256", int("1" * 64)),
        }
        for why, edit in cases.items():
            with self.subTest(why):
                t = copy.deepcopy(self.table)
                edit(t)
                pre = dict(self.pre, table=self.ref(f"t-{len(why)}-{why[:3]}.json", t))
                self.write("preflight/preflight.json", pre)
                with self.assertRaises(cm.Refused):
                    cm.roster_pins(self.pw, self.CLS139)
        pre = dict(self.pre, table=dict(self.pre["table"], sha256="0" * 64))     # the table not at its digest
        self.write("preflight/preflight.json", pre)
        with self.assertRaises(cm.Refused):
            cm.roster_pins(self.pw, self.CLS139)
        self.write("preflight/preflight.json", self.pre)
        self.assertEqual(cm.roster_pins(self.pw, self.CLS139),
                         (f"{REL}/{self.ROSTER139}", sha(b"the 139 roster"), sha(b"the 139 inputs")))

    def test_a_roster_pin_refusal_writes_no_manifest(self):
        """read r139-1 M7: the roster pins are checked before either manifest is written"""
        for cls in cm.ROSTER_CLASSES:
            with self.subTest(cls):
                pw = self.t / f"pins-{cls}"
                (pw / "preflight").mkdir(parents=True)
                (pw / "preflight" / "preflight.json").write_text(json.dumps({"pass": "preflight", "pass_all": True,
                                                                             "class": "another"}))
                out = self.t / f"pins-out-{cls}"
                part = ["--part", "p.json", "--expect-part-sha256", "0" * 64] if cls in cm.PART_CLASSES else []
                with mock.patch.object(cm, "build", return_value=([], [])), \
                        mock.patch.object(cm, "part_rows", return_value=([], [], {})):
                    so, se = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
                        rc = cm.main(["--pw", str(pw), "--class", cls, "--out", str(out), *part])
                self.assertEqual(rc, 2, so.getvalue() + se.getvalue())
                self.assertIn("not a passing class", se.getvalue())
                self.assertEqual(sorted(out.glob("*.tsv")) if out.exists() else [], [])

    def test_each_roster_class_is_an_A_class_named_by_its_roster(self):
        """ROSTER_CLASSES: every --class is an (A) key of the release declaration (ensemble_class_verify.KIND), and
        equals the class column of that class's committed roster where the roster is tracked"""
        for cls, key in cm.ROSTER_CLASSES.items():
            self.assertEqual(ecv.KIND.get(key), "A", key)
            table = PKG_DIR / "tables" / f"arrays-a-{cls}.json"
            if table.is_file():
                rel = json.loads(table.read_bytes())["roster"]["path"]
                if (cm.repo_root() / rel).is_file():
                    lines = (cm.repo_root() / rel).read_text().splitlines()[2:]
                    head = (cm.repo_root() / rel).read_text().splitlines()[1].split("\t")
                    self.assertEqual({l.split("\t")[head.index("class")] for l in lines if l}, {key}, cls)


class A139Hook(U139Hook):
    """Every universes139 Hook test again, on a setA139 PW (set A's DEF 139 production, DIR-RULING-SETA139-SCOPE-20261215
    (a)): reference-free and roster-keyed the same way, so the hook prints its roster, not a verifier command."""
    CLS139, ROSTER139, KEY139 = "setA139", "tables/rosters/setA-139.tsv", "C_stat set A"


class PeriodsHook(U139Hook):
    """Every universes139 Hook test again, on a periods139 PW run with a part file (PERIODS-PARTS-1222), then the part's
    own cases. The PW has the real shape: each central first in its task, one kinematics table per period."""
    CLS139, ROSTER139, KEY139 = "periods139", "tables/rosters/periods-139.tsv", "C_PL,5D"
    PERIODS = ["5b_PA_b-_j-", "5b_PA_b1001_j-", "5b_PB_b-_j-", "5b_PB_b2001_j-", "5b_PC_b-_j-"]
    CENTRALS = [f"5b_P{p}_b-_j-.npz" for p in "ABC"]

    def setUp(self):
        p = mock.patch.multiple(sys.modules[__name__], NAMES=self.PERIODS)
        p.start()
        self.addCleanup(p.stop)
        self.part_args = None
        super().setUp()

    def tables_of(self):
        return [{"member": g, "path": f"table/{g}.npz", "cmd": []} for g in ("PA", "PB", "PC", "5b_ALL")]

    def kin(self):
        return {t["member"]: {"path": str(self.pw / "first" / t["path"]), "sha256": sha(t["member"].encode())}
                for t in self.tables_of()}

    def record(self, which, k, members, **over):
        return super().record(which, k, members, **{"kinematics_table": self.kin(), **over})

    def build(self, tasks=None):
        self.table.pop("table", None)
        self.table["tables"] = self.tables_of()
        super().build(tasks)
        for t in self.tables_of():
            (self.pw / "first" / t["path"]).write_bytes(t["member"].encode())
        self.first.pop("table_step", None)
        self.first["table_steps"] = {t["member"]: {"rc": 0, "sha256": sha(t["member"].encode())}
                                     for t in self.tables_of()}
        self.write("first/arrays-run.json", self.first)

    def part(self, members=None, **over):
        """The arguments of a part file naming ``members`` (all of the run's by default)."""
        doc = {"schema": "ensemble-class-part/1", "class": "C_PL,5D", "part": "p", "pw": self.pw.name,
               "members": sorted(f"{n}.npz" for n in NAMES) if members is None else members, **over}
        raw = json.dumps(doc).encode()
        path = self.t / f"part-{sha(raw)[:12]}.json"
        path.write_bytes(raw)
        return ["--part", str(path), "--expect-part-sha256", sha(raw)]

    def run_hook(self, pw=None):
        self.n += 1
        out = self.t / f"out{self.n}"
        self.used = self.part() if self.part_args is None else self.part_args
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = cm.main(["--pw", str(pw or self.pw), "--class", CLS, "--out", str(out), *self.used])
        return rc, out, so.getvalue(), se.getvalue()

    def want_line(self, out):
        return super().want_line(out) + " " + shlex.join(self.used)

    def test_a_missing_main_task_is_left_out(self):
        """here the missing task's members are the part's, so the hook refuses rather than leave them to the verifier"""
        for d in ("main/task-1", "repeat/task-1"):
            (self.pw / d / "arrays-run.json").unlink()
        self.refused("2 part member(s) have no row in this run: ['5b_PB_b-_j-.npz', '5b_PB_b2001_j-.npz']")

    # the shared kinematics table's own case, and the ones that rebuild its first step: Cresp139Hook has their
    # per-member forms
    test_the_identity_is_the_pws_own_first_step = None

    def test_the_part_alone_is_written_with_its_witnesses(self):
        self.part_args = self.part(self.CENTRALS)
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual(sorted(rows), self.CENTRALS)
        self.assertEqual(sorted(w["member"] for w in reps), self.CENTRALS)
        info = json.loads(so.splitlines()[0])
        self.assertEqual({k: info[k] for k in ("members", "witnesses", "part", "part_sha256", "left_out_members",
                                               "left_out_witnesses")},
                         {"members": 3, "witnesses": 3, "part": "p", "part_sha256": self.part_args[3],
                          "left_out_members": 2, "left_out_witnesses": 0})
        self.assertEqual(so.splitlines()[1], self.want_line(out))

    def test_the_witnesses_of_members_left_out_are_left_out(self):
        self.part_args = self.part(["5b_PA_b1001_j-.npz", "5b_PC_b-_j-.npz"])
        rc, out, so, se = self.run_hook()
        self.assertEqual(rc, 0, se)
        rows, reps = self.parsed(out)
        self.assertEqual((sorted(rows), [w["member"] for w in reps]),
                         (["5b_PA_b1001_j-.npz", "5b_PC_b-_j-.npz"], ["5b_PC_b-_j-.npz"]))
        info = json.loads(so.splitlines()[0])
        self.assertEqual((info["left_out_members"], info["left_out_witnesses"]), (3, 2))

    def test_a_member_left_out_is_still_judged(self):
        """the part chooses what is written, not what is read: a bad record of a member outside it refuses"""
        self.part_args = self.part(self.CENTRALS)
        self.write("repeat/task-0/arrays-run.json", self.record("repeat", 0, [NAMES[0]], pass_all=False))
        self.refused("is not a passing C-REPEAT")

    def test_a_part_that_is_not_this_runs_refuses(self):
        mine = self.part(self.CENTRALS)
        not_mine = "is not an ensemble-class-part/1 file of class C_PL,5D on ensemble-arraysa-periods139-"
        cases = {"a member the run lacks": (self.part([*self.CENTRALS, "5b_PD_b-_j-.npz"]),
                                            "1 part member(s) have no row in this run: ['5b_PD_b-_j-.npz']"),
                 "another PW": (self.part(self.CENTRALS, pw="ensemble-arraysa-periods139-20261211T010001Z"), not_mine),
                 "another class": (self.part(self.CENTRALS, **{"class": "C_seed"}), not_mine),
                 "another schema": (self.part(self.CENTRALS, schema="ensemble-class-part/2"), not_mine),
                 "no members": (self.part([]), "sorted list of distinct names"),
                 "members out of order": (self.part(self.CENTRALS[::-1]), "sorted list of distinct names"),
                 "a member twice": (self.part([self.CENTRALS[0], *self.CENTRALS]), "sorted list of distinct names"),
                 "members not a list": (self.part("5b_PA_b-_j-.npz"), "sorted list of distinct names"),
                 "a member that is not a name": (self.part([1]), "sorted list of distinct names"),
                 "another digest": ([*mine[:3], "0" * 64], f"is {mine[3]}, not {'0' * 64}")}
        for why, (args, said) in cases.items():
            with self.subTest(why):
                self.part_args = args
                self.refused(said)

    def test_the_run_periods_need_a_part_and_no_other_class_takes_one(self):
        said = "exactly ('periods139', 'periods139r') take them"
        for why, args in (("no part", []), ("no digest", self.part()[:2]), ("a digest alone", self.part()[2:])):
            with self.subTest(why):
                self.part_args = args
                self.refused(said)
        for cls in sorted(set(cm.ROSTER_CLASSES) | {"universes", "cresp139"}):
            with self.subTest(cls):
                takes = cls in ("periods139", "periods139r")
                se = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(se):
                    rc = cm.main(["--pw", str(self.pw), "--class", cls, "--out", str(self.t / f"x-{cls}"), *self.part()])
                self.assertEqual((rc, said in se.getvalue()), (0 if cls == "periods139" else 2, not takes), se.getvalue())


class ShallowImport(unittest.TestCase):
    """D01 sweep after the guard's import-time CLONE (2026-12-18): this module's checkout root (HERE.parents[6]) is
    resolved only when a roster class needs it, so a copy at a shallow path still imports."""

    def test_the_module_imports_from_a_shallow_root_and_its_repo_lookup_refuses(self):
        r = shallow_import(PKG_DIR / "class_manifest_arrays_a.py", "/ens/arrays-a-20261210/class_manifest_arrays_a.py",
                           "repo_root")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("IndexError", r.stderr)
        self.assertIn("REFUSED: no checkout root above /ens", r.stdout)


if __name__ == "__main__":
    unittest.main()
