"""Tests of verify_ll5d_class_new.py on a set-new production-PW fixture laid out as run_ll5d_launch writes it (preflight,
first, main and repeat records of ``ensemble-ll5d-run/1``; each member's out directory with ONE done marker listing its
product and ONE ensemble-union side file), a repository holding the committed chain the plan's validation_pass gate
names (the validation class verdict, its fetch with the fixval-check record's FILE block, the new_set roster and input
manifest), and a fake class_verify_fixfree that checks every pin the caller hands it against the fixture and reports
from the tables it was given. The real verifier is fs4-readout's (class-verifier-20261209/class_verify_fixfree.py);
when that file is present the argv is also parsed by ITS parser. Every refusal asserts its reason.

    python3 -B test_verify_ll5d_class_new.py
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_ll5d_class as rc  # noqa: E402
import verify_ll5d_class_new as vn  # noqa: E402

EV = rc.load_verifier()             # the release verifier: the manifest and repeats forms the FixFree mode reads
PER = 2
PRODUCTS = ["ll5d_ar23_stat_1.npz", "ll5d_g18_stat_1.npz", "ll5d_ar23_stat_2.npz", "ll5d_g18_stat_2.npz",
            "ll5d_ar23_stat_3.npz"]
IDS = {"first": "63430489", "main": "63430490", "repeat": "63430492"}
DEBUG_JOB = "63427414"
VPW = "/pscratch/sd/j/josephrb/ensemble-ll5d-validation-20261216T000000Z"
FIXVAL_REL = "main/task-0/rerun/ll5d_ar23_stat_9.json"
FIXVAL_MAP = {f"nd-unfolding/ensemble/{f}": f"{i:x}" * 64 for i, f in enumerate(
    ("ens_identity.py", "ens_ll5d_cbind.py", "ens_ll5d_fix.py", "fixval_core.py"), 1)}
CODE = {"nd-unfolding/ensemble/ens_ll5d_fix.py": "a" * 64, "nd-unfolding/ensemble/ens_capture.py": "b" * 64}
CONTROLS = list(rc.RESULT_CONTROLS)     # every set-new member is a stat role: no truth controls


def sha(b):
    return hashlib.sha256(b).hexdigest()


def dump(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    path.write_bytes(raw)
    return sha(raw)


class FakeVerifier:
    """class_verify_fixfree's surface the caller uses: ``v`` (the release verifier: table forms) and main(argv). It
    re-checks every digest it is handed against the bytes, and the pins against the fixture's, then reports C-COMPLETE
    from the manifest against the roster's (135, LL5D null roles) rows and C-REPEAT from the repeats table."""

    def __init__(self, fx):
        self.fx, self.v, self.argv = fx, EV, None
        self.refuse, self.fail, self.rep_pass, self.no_report = False, {}, True, False
        self.rc_override, self.drop_witness, self.code_error, self.lie = None, False, False, None
        self.tamper = None                  # an argv flag whose code-map file main rewrites after reading it

    def main(self, argv):
        self.argv = list(argv)
        a = dict(zip(argv[::2], argv[1::2]))
        assert len(a) * 2 == len(argv), argv
        if self.refuse:
            return 2
        for path, want in (("--manifest", "--expect-manifest-sha256"), ("--repeats", "--expect-repeats-sha256"),
                           ("--roster", "--expect-roster-sha256"),
                           ("--input-manifest", "--expect-input-manifest-sha256")):
            assert sha(Path(a[path]).read_bytes()) == a[want], (path, a[want])
        fx = self.fx
        assert (a["--kind"], a["--class"], a["--definition"]) == ("B", "LL5D null roles", "135")
        assert a["--root"] == str(fx.pw)
        assert a["--roster"] == str(fx.repo / fx.roster_rel) and a["--expect-roster-sha256"] == fx.roster_sha
        assert a["--input-manifest"] == str(fx.repo / fx.inputs_rel) and a["--expect-input-manifest-sha256"] == fx.inputs_sha
        assert a["--expect-validation-sha256"] == fx.done_sha
        assert a["--expect-validation-rerun-sha256"] == fx.fixval_sha
        assert json.loads(Path(a["--expect-code-sha256"]).read_text()) == CODE
        assert json.loads(Path(a["--expect-fixval-code-sha256"]).read_text()) == FIXVAL_MAP
        lines = Path(a["--manifest"]).read_text().splitlines()
        assert lines[0] == f"# {EV.MANIFEST_SCHEMA}" and lines[1].split("\t") == list(EV.MANIFEST_COLUMNS), lines[:2]
        rows = [dict(zip(EV.MANIFEST_COLUMNS, x.split("\t"))) for x in lines[2:]]
        rlines = Path(a["--repeats"]).read_text().splitlines()
        assert rlines[0] == f"# {EV.REPEATS_SCHEMA}" and rlines[1].split("\t") == list(EV.REPEATS_COLUMNS)
        reps = [dict(zip(EV.REPEATS_COLUMNS, x.split("\t"))) for x in rlines[2:]]
        roster = [f"{s}.npz" for s in fx.roster_stems]
        got = {r["member"] for r in rows}
        verified = sorted(got - set(self.fail))
        report = {"members": verified, "failed": dict(self.fail), "missing": sorted(set(roster) - got),
                  "C-REPEAT": {"pass": self.rep_pass, "witnesses": reps[1:] if self.drop_witness else reps,
                               "failed": {} if self.rep_pass else {"x": "y"}}}
        if self.code_error:                 # FixFree's class-wide C-SAMECODE error: not counted in n_failed
            report["code_error"] = "the class's code set is not --expect-code-sha256's (C-SAMECODE)"
        report["C-COMPLETE"] = {"pass": not report["missing"] and not self.fail and not self.code_error,
                                "n_roster": len(roster), "n_verified": len(verified),
                                "n_missing": len(report["missing"]), "n_failed": len(self.fail)}
        if self.tamper:                     # the bytes change while the verifier holds them
            path = Path(a[self.tamper])
            path.unlink()
            path.write_text(json.dumps({"x": "0" * 64}) + "\n")
        if self.lie:                        # a report whose census contradicts the caller's own counts, rc 0
            report["C-COMPLETE"].update(self.lie)
            report["missing"] = []
            with open(a["--report"], "x") as fh:
                json.dump(report, fh)
            return 0
        if not self.no_report:
            with open(a["--report"], "x") as fh:
                json.dump(report, fh)
        if self.rc_override is not None:
            return self.rc_override
        return 0 if report["C-COMPLETE"]["pass"] and self.rep_pass else 3


class Fixture:
    """``mut`` hooks, each optional, edit a document before it is written (and so before anything pins it): dicts in
    place (verdict, fixval, table, plan, preflight); roster_rows(list)->list and fetch(bytes)->bytes by return."""

    def __init__(self, d: Path, per=PER, products=PRODUCTS, **mut):
        self.d, self.per, self.products, self.mut = d, per, list(products), mut
        self.repo = d / "repo"
        self.pw = d / "ensemble-ll5d-new-20261218T164931Z"
        self.pw.mkdir()
        self.write_chain()
        self.write_pw()

    def hook(self, name, doc):
        fn = self.mut.get(name)
        if fn is None:
            return doc
        if isinstance(doc, dict):       # a JSON document is edited in place (a hook's return, e.g. dict.pop's, is not it)
            fn(doc)
            return doc
        return fn(doc)                  # bytes and row lists are replaced by the hook's return

    # ------------------------------------------------------------------ the committed chain (repository files)
    def write_chain(self):
        pkg = self.repo / "pkg"
        pkg.mkdir(parents=True)
        self.roster_stems = [p[:-4] for p in self.products]
        rows = [f"135\tLL5D null roles\tll5d_b\t{s}\t{'c' * 64}" for s in self.roster_stems]
        rows.append(f"139\tLL5D null roles\tll5d_b\tll5d_g18_stat_99\t{'c' * 64}")     # another definition: not set new
        rows = self.hook("roster_rows", rows)
        self.roster_rel = "pkg/new-roster.tsv"
        raw = ("# ensemble-roster/1\ndefinition\tclass\twriter\tstem\ttask_argv_sha256\n" + "\n".join(rows) + "\n").encode()
        (self.repo / self.roster_rel).write_bytes(raw)
        self.roster_sha = sha(raw)
        self.inputs_rel = "pkg/new-inputs.json"
        self.inputs_sha = dump(self.repo / self.inputs_rel, {"schema": "ensemble-inputs/1", "inputs": {}})
        fixval = self.hook("fixval", {"schema": "ensemble-fixval/1", "pass": True, "fixval_code_sha256": dict(FIXVAL_MAP)})
        body = (json.dumps(fixval, indent=1, sort_keys=True) + "\n").encode()
        self.fixval_sha = sha(body)
        fetch = (b"== FETCH ensemble-ll5d-validation-20261216T000000Z\n"
                 + f"== FILE {FIXVAL_REL} sha256={self.fixval_sha} bytes={len(body)}\n".encode() + body
                 + b"== FILE other.json sha256=" + sha(b"{}\n").encode() + b" bytes=3\n{}\n")
        fetch = self.hook("fetch", fetch)
        self.fetch_rel = "pkg/validation-fetch.out"
        (self.repo / self.fetch_rel).write_bytes(fetch)
        verdict = self.hook("verdict", {"schema": rc.SCHEMA, "set": "validation", "verdict": "PASS", "pw": VPW,
                                        "fetch": {"path": self.fetch_rel, "sha256": sha(fetch)}})
        self.verdict_rel = "pkg/ll5d-class-validation.json"
        self.verdict_sha = dump(self.repo / self.verdict_rel, verdict)
        self.done_path = f"{VPW}/main/task-0/ll5d_ar23_stat_9/RUN-ar23-stat-63000001-100.done"
        self.done_sha = "d" * 64

    # ------------------------------------------------------------------ the production PW
    def write_pw(self):
        for step, i in IDS.items():
            (self.pw / f"{step}.jobid").write_text(i + "\n")
        members = [{"name": p[:-4], "set": "new", "product": p, "code_reference": f"x/{p}"} for p in self.products]
        members.insert(1, {"name": "ll5d_g18_toy_all_1", "set": "rerun", "product": "ll5d_g18_toy_all_1.npz",
                           "reference_tape": {"sha256": "e" * 64}})
        table = self.hook("table", {
            "schema": rc.TABLE_SCHEMA, "producer_commit": "c" * 40, "members": members,
            "new_set": {"roster": {"path": self.roster_rel, "sha256": self.roster_sha, "n": len(self.products)},
                        "inputs": {"path": self.inputs_rel, "sha256": self.inputs_sha, "n": 1},
                        "validation_product": "ll5d_ar23_stat_9.npz"}})
        t = self.pw / "tables" / "ll5d-launch.json"
        self.table_ref = {"path": str(t), "sha256": dump(t, table)}
        plan = self.hook("plan", {
            "schema": rc.PLAN_SCHEMA,
            "sets": {"new": {"members_per_task": self.per}, "rerun": {"members_per_task": 3}},
            "gates": {"validation_pass": {
                "path": self.verdict_rel, "sha256": self.verdict_sha,
                "fix_validation": {"done": {"path": self.done_path, "sha256": self.done_sha},
                                   "fixval": {"path": f"{VPW}/{FIXVAL_REL}", "sha256": self.fixval_sha}}}}})
        p = self.pw / "deploy" / "plan.json"
        self.plan_ref = {"path": str(p), "sha256": dump(p, plan)}
        self.ident = {"schema": rc.RUN_SCHEMA, "set": "new", "table": self.table_ref, "plan": self.plan_ref,
                      "producer_commit": "c" * 40, "code": {"run_ll5d_launch.py": "f" * 64},
                      "deploy_commit": "d" * 40, "relocation_verdict": "PASS"}
        self.n_tasks = -(-len(self.products) // self.per)
        dump(self.pw / "preflight" / "preflight.json", self.hook("preflight", {
            **self.ident, "pass": "preflight", "task": None, "pass_all": True,
            "gates": {"debug_run": {"pass": True, "job": {"pass": True, "job": DEBUG_JOB}}},
            "plan_summary": {"n_tasks": self.n_tasks}}))
        self.pf = {"pass": True, "job": DEBUG_JOB}
        dump(self.pw / "first" / "launch-run.json", {**self.ident, "preflight": self.pf, "pass": "first", "task": None,
                                                     "pass_all": True, "slurm_job": IDS["first"], "array_job": None})
        for k in range(self.n_tasks):
            self.write_task(k)

    def write_member(self, where: Path, product: str, salt: str):
        stem = product[:-4]
        (where / "ensemble-union").mkdir(parents=True)
        pb, sb = f"product {product} {salt}".encode(), f"side {product} {salt}".encode()
        (where / product).write_bytes(pb)
        (where / "ensemble-union" / f"{stem}.union.npz").write_bytes(sb)
        dump(where / f"{stem}.done", {"products": {product: sha(pb), f"ensemble-union/{stem}.union.npz": sha(sb),
                                                   f"RUN-{stem}.json": "0" * 64}})

    @staticmethod
    def attempt_row(name):
        """run_ll5d_launch.member_checks for set new: exact_products, side_controls, pins_sha256, pass."""
        return {"member": name, "rc": 0, "verdict": "PASS",
                "checks": {"exact_products": True, "pins_sha256": True, "pass": True,
                           "side_controls": {"pass": True, "required": CONTROLS, "failed_or_missing": []}}}

    def write_task(self, k):
        task = self.products[k * self.per:(k + 1) * self.per]
        root = self.pw / "main" / f"task-{k}"
        for p in task:
            self.write_member(root / p[:-4], p, "main")
        dump(root / "launch-run.json", {**self.ident, "preflight": self.pf, "pass": "main", "task": k,
                                        "members": [p[:-4] for p in task],
                                        "attempts": {p[:-4]: self.attempt_row(p[:-4]) for p in task},
                                        "pass_all": True, "slurm_job": f"{IDS['main']}_{k}", "array_job": IDS["main"]})
        first = task[0][:-4]
        rroot = self.pw / "repeat" / f"task-{k}"
        self.write_member(rroot / first, task[0], "repeat")
        dump(rroot / "launch-run.json", {**self.ident, "preflight": self.pf, "pass": "repeat", "task": k,
                                         "members": [first], "pass_all": True,
                                         "attempts": {first: self.attempt_row(first)},
                                         "c_repeat": {"pass": True, "attempts": {first: {
                                             "jobs": [f"{IDS['main']}_{k}", f"{IDS['repeat']}_{k}"], "pass": True}}},
                                         "slurm_job": f"{IDS['repeat']}_{k}", "array_job": IDS["repeat"]})

    def edit(self, rel, fn):
        path = self.pw / rel
        doc = json.loads(path.read_text())
        fn(doc)
        path.unlink()
        dump(path, doc)

    def run(self, out=None, plan_sha=None, v=None):
        out = out or self.d / "out"
        self.v = v or FakeVerifier(self)
        buf = io.StringIO()
        with mock.patch.object(vn, "REPO", self.repo), \
                contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            try:
                rcode, rec = vn.run(self.pw, plan_sha or self.plan_ref["sha256"], out, self.v,
                                    code_of=lambda done: dict(CODE) if done == {"path": self.done_path,
                                                                                "sha256": self.done_sha} else None)
            except vn.Refused as exc:
                return 2, None, str(exc)
        return rcode, rec, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def fx(self, **kw):
        self.f = Fixture(self.d, **kw)
        return self.f

    def refused(self, needle, f=None, **kw):
        rcode, rec, msg = (f or self.f).run(**kw)
        self.assertEqual(2, rcode, msg)
        self.assertIn(needle, msg)

    def verdict(self, want, f=None, **kw):
        rcode, rec, msg = (f or self.f).run(**kw)
        self.assertIsNotNone(rec, msg)
        self.assertEqual((0 if want == "PASS" else 3, want), (rcode, rec["verdict"]), json.dumps(rec, indent=1)[:3000])
        return rec


class Clean(Base):
    def setUp(self):
        super().setUp()
        self.fx()

    def test_pass(self):
        rec = self.verdict("PASS")
        self.assertEqual((5, 3, 2, []), (rec["n_members"], rec["n_tasks"], rec["members_per_task"], rec["tasks_missing"]))
        self.assertEqual((5, 3), (rec["driver_attested"]["n_attested"], rec["C-REPEAT"]["n_witnesses"]))
        self.assertEqual(("new", "ensemble-ll5d-new-20261218T164931Z"), (rec["set"], rec["pw"]))
        self.assertEqual(DEBUG_JOB, rec["preflight_job"])
        self.assertEqual(self.f.plan_ref["sha256"], rec["plan_sha256"])
        on = json.loads((self.d / "out" / "ll5d-class.json").read_text())
        self.assertEqual(rec, on)
        self.assertEqual(vn.WRITTEN["sha256"], sha((self.d / "out" / "ll5d-class.json").read_bytes()))

    def test_manifest_rows_are_reference_free(self):
        self.verdict("PASS")
        lines = (self.d / "out" / "null-roles" / "class-manifest.tsv").read_text().splitlines()
        rows = [dict(zip(EV.MANIFEST_COLUMNS, x.split("\t"))) for x in lines[2:]]
        self.assertEqual([p for p in PRODUCTS], [r["member"] for r in rows])
        for r in rows:
            self.assertEqual(["-"] * 5, [r[c] for c in ("reference_sha256", "column", "column_sha256",
                                                        "rejected_attempts", "rerun_sha256")], r)
            self.assertTrue(r["attempt"].startswith("main/task-"))
        reps = (self.d / "out" / "null-roles" / "class-repeats.tsv").read_text().splitlines()[2:]
        self.assertEqual(["ll5d_ar23_stat_1.npz", "ll5d_ar23_stat_2.npz", "ll5d_ar23_stat_3.npz"],
                         [x.split("\t")[0] for x in reps])
        self.assertTrue(all(x.split("\t")[1].startswith("repeat/task-") for x in reps))

    def test_code_pins_written_and_recorded(self):
        rec = self.verdict("PASS")
        d = self.d / "out" / "null-roles"
        self.assertEqual(CODE, json.loads((d / "code-sha256.json").read_text()))
        self.assertEqual(FIXVAL_MAP, json.loads((d / "fixval-code-sha256.json").read_text()))
        p = rec["pins"]
        self.assertEqual(sha((d / "code-sha256.json").read_bytes()), p["code_json_sha256"])
        self.assertEqual(sha((d / "fixval-code-sha256.json").read_bytes()), p["fixval_json_sha256"])
        self.assertEqual((self.f.done_sha, self.f.fixval_sha), (p["validation"]["sha256"], p["validation_rerun"]["sha256"]))
        self.assertEqual((self.f.roster_sha, self.f.inputs_sha), (p["roster"]["sha256"], p["inputs"]["sha256"]))

    def test_argv_is_fs4s_interface(self):
        self.verdict("PASS")
        flags = self.f.v.argv[::2]
        self.assertEqual(["--kind", "--class", "--definition", "--manifest", "--expect-manifest-sha256", "--root",
                          "--roster", "--expect-roster-sha256", "--input-manifest", "--expect-input-manifest-sha256",
                          "--expect-validation-sha256", "--expect-validation-rerun-sha256", "--expect-code-sha256",
                          "--expect-fixval-code-sha256", "--repeats", "--expect-repeats-sha256", "--report"], flags)
        self.assertNotIn("--input-table", flags)

    @unittest.skipUnless(vn.VERIFIER.is_file(), "class_verify_fixfree.py is not in this checkout yet")
    def test_argv_parses_with_the_real_verifier(self):
        self.verdict("PASS")
        a = vn.load_verifier().parse(self.f.v.argv)
        self.assertEqual(("B", "LL5D null roles", "135"), (a.kind, a.klass, a.definition))

    def test_out_exists_refuses(self):
        (self.d / "out").mkdir()
        self.refused("exists")

    def test_relative_out_refuses(self):
        self.refused("is not an absolute path", out=Path("out-relative"))
        self.assertFalse(os.path.lexists("out-relative"))

    def test_report_argv_is_absolute(self):
        self.verdict("PASS")
        a = self.f.v.argv
        for flag in ("--manifest", "--root", "--roster", "--input-manifest", "--expect-code-sha256",
                     "--expect-fixval-code-sha256", "--repeats", "--report"):
            self.assertTrue(os.path.isabs(a[a.index(flag) + 1]), flag)

    def test_main_makes_out_absolute(self):
        seen = {}

        def fake_run(pw, sha, out):
            seen["out"] = out
            raise vn.Refused("stop here")
        with mock.patch.object(vn, "run", fake_run), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(2, vn.main(["--pw", str(self.d), "--expect-plan-sha256", "0" * 64, "--out", "rel-out"]))
        self.assertTrue(seen["out"].is_absolute())
        self.assertEqual(Path(os.path.abspath("rel-out")), seen["out"])

    def test_wrong_plan_sha_refuses(self):
        self.refused("not the GO's", plan_sha="9" * 64)

    def test_debug_marker_refuses(self):
        (self.f.pw / "ENS-DEBUG-PW.json").write_text("{}\n")
        self.refused("not a production set new PW")

    def test_rerun_pw_name_refuses(self):
        new = self.d / "ensemble-ll5d-rerun-20261218T164931Z"
        self.f.pw.rename(new)
        self.f.pw = new
        self.refused("not a production set new PW")

    def test_verifier_refusal_refuses(self):
        v = FakeVerifier(self.f)
        v.refuse = True
        self.refused("the class verifier refused LL5D null roles (rc 2)", v=v)

    def test_verifier_rc2_with_a_report_refuses(self):
        v = FakeVerifier(self.f)
        v.rc_override = 2
        self.refused("the class verifier refused LL5D null roles (rc 2)", v=v)

    def test_verifier_witness_count_short_fails(self):
        v = FakeVerifier(self.f)
        v.drop_witness = True
        self.verdict("FAIL", v=v)

    def test_scope_limit_in_the_record(self):
        rec = self.verdict("PASS")
        self.assertEqual(vn.SCOPE_LIMIT, rec["scope_limit"])
        on = json.loads((self.d / "out" / "ll5d-class.json").read_text())
        self.assertEqual(vn.SCOPE_LIMIT, on["scope_limit"])

    def test_repeat_identity_drift_refuses(self):
        self.f.edit("repeat/task-2/launch-run.json", lambda d: d.update(deploy_commit="e" * 40))
        self.refused("repeat task 2 record differs from the PW's own ['deploy_commit']")

    def test_repeat_wrong_array_job_refuses(self):
        self.f.edit("repeat/task-0/launch-run.json", lambda d: d.update(array_job="1"))
        self.refused("is not a passing C-REPEAT of main task 0")

    def test_verifier_without_report_refuses(self):
        v = FakeVerifier(self.f)
        v.no_report = True
        self.refused("the class verifier refused", v=v)

    def test_main_record_wrong_slice_refuses(self):
        self.f.edit("main/task-1/launch-run.json", lambda d: d.update(members=["ll5d_g18_stat_2", "ll5d_ar23_stat_2"]))
        self.refused("not the table's slice for task 1")

    def test_pass_all_contradiction_refuses(self):
        self.f.edit("main/task-0/launch-run.json", lambda d: d.update(pass_all=False))
        self.refused("contradicts its attempts")

    def test_identity_drift_refuses(self):
        self.f.edit("main/task-2/launch-run.json", lambda d: d.update(deploy_commit="e" * 40))
        self.refused("main task 2 record differs from the PW's own ['deploy_commit']")

    def test_wrong_array_job_refuses(self):
        self.f.edit("main/task-0/launch-run.json", lambda d: d.update(array_job="1"))
        self.refused("is not main.jobid's")

    def test_missing_repeat_refuses(self):
        (self.f.pw / "repeat" / "task-1" / "launch-run.json").unlink()
        self.refused("main task 1 has no repeat record")

    def test_repeat_wrong_jobs_refuses(self):
        self.f.edit("repeat/task-0/launch-run.json",
                    lambda d: d["c_repeat"]["attempts"]["ll5d_ar23_stat_1"].update(jobs=["1", "2"]))
        self.refused("not a passing C-REPEAT of main task 0")

    def test_repeat_with_rerun_row_refuses(self):
        self.f.edit("repeat/task-0/launch-run.json",
                    lambda d: d["attempts"]["ll5d_ar23_stat_1"]["checks"].update(rerun={"pass": True}))
        self.refused("not a passing C-REPEAT of main task 0")

    def test_repeat_of_another_member_refuses(self):
        self.f.edit("repeat/task-0/launch-run.json", lambda d: d.update(members=["ll5d_g18_stat_1"]))
        self.refused("not a passing C-REPEAT of main task 0")

    def test_symlinked_attempt_dir_is_a_member_refusal(self):
        m = self.f.pw / "main" / "task-1" / "ll5d_ar23_stat_2"
        m.rename(self.d / "elsewhere")
        m.symlink_to(self.d / "elsewhere")
        rec = self.verdict("FAIL")
        self.assertIn("ll5d_ar23_stat_2.npz", rec["member_refused"])
        self.assertEqual(["ll5d_ar23_stat_2.npz"], rec["C-REPEAT"]["witness_dropped"])


class ChainRefusals(Base):
    def test_member_not_in_roster(self):
        self.fx(roster_rows=lambda rows: [r for r in rows if "ll5d_g18_stat_2\t" not in r])
        self.refused("ll5d_g18_stat_2.npz is not a (135, LL5D null roles) row of the new_set roster")

    def test_roster_member_under_139_only(self):
        self.fx(roster_rows=lambda rows: [r.replace("135\t", "139\t") if "ll5d_g18_stat_2\t" in r else r for r in rows])
        self.refused("ll5d_g18_stat_2.npz is not a (135, LL5D null roles) row")

    def test_roster_lists_twice(self):
        self.fx(roster_rows=lambda rows: rows + [rows[0]])
        self.refused("the roster lists ll5d_ar23_stat_1.npz twice")

    def test_table_roster_digest_wrong(self):
        self.fx(table=lambda t: t["new_set"]["roster"].update(sha256="9" * 64))
        self.refused("the new_set roster pkg/new-roster.tsv is")

    def test_table_roster_absolute_path(self):
        self.fx(table=lambda t: t["new_set"]["roster"].update(path="/etc/passwd"))
        self.refused("is not a repository-relative path")

    def test_table_without_new_set(self):
        self.fx(table=lambda t: t.pop("new_set"))
        self.refused("the table's new_set roster None is not a path with a sha256")

    def test_member_with_reference_tape(self):
        self.fx(table=lambda t: t["members"][0].update(reference_tape={"sha256": "e" * 64}))
        self.refused("a set-new member names a reference tape")

    def test_member_twice(self):
        self.fx(table=lambda t: t["members"].append(dict(t["members"][0])))
        self.refused("names a set-new member twice")

    def test_no_new_members(self):
        self.fx(table=lambda t: t.update(members=[m for m in t["members"] if m["set"] != "new"]))
        self.refused("the table has no set-new members")

    def test_preflight_of_set_rerun(self):
        self.fx(preflight=lambda p: p.update(set="rerun"))
        self.refused("not a passing set new preflight")

    def test_preflight_n_tasks_wrong(self):
        self.fx(preflight=lambda p: p["plan_summary"].update(n_tasks=4))
        self.refused("the preflight's n_tasks 4 is not the plan's 3")

    def test_plan_without_members_per_task(self):
        self.fx(plan=lambda p: p["sets"]["new"].update(members_per_task=None))
        self.refused("members_per_task for new is None")

    def test_plan_without_gate(self):
        self.fx(plan=lambda p: p["gates"].pop("validation_pass"))
        self.refused("the plan's gate validation_pass")

    def test_gate_without_fixval(self):
        self.fx(plan=lambda p: p["gates"]["validation_pass"]["fix_validation"].pop("fixval"))
        self.refused("the gate's fixval-check record None")

    def test_gate_verdict_digest_wrong(self):
        self.fx(plan=lambda p: p["gates"]["validation_pass"].update(sha256="9" * 64))
        self.refused("the validation_pass verdict pkg/ll5d-class-validation.json is")

    def test_verdict_not_pass(self):
        self.fx(verdict=lambda v: v.update(verdict="INCOMPLETE"))
        self.refused("not a PASS of set validation")

    def test_verdict_of_another_set(self):
        self.fx(verdict=lambda v: v.update(set="rerun"))
        self.refused("not a PASS of set validation")

    def test_fixval_outside_the_verdicts_pw(self):
        self.fx(verdict=lambda v: v.update(pw="/pscratch/sd/j/josephrb/ensemble-ll5d-validation-20261217T000000Z"))
        self.refused("not inside the validation verdict's PW")

    def test_fetch_digest_wrong(self):
        self.fx(verdict=lambda v: v["fetch"].update(sha256="9" * 64))
        self.refused("the validation's fetch pkg/validation-fetch.out is")

    def test_fetch_without_the_file_block(self):
        self.fx(fetch=lambda b: b.replace(FIXVAL_REL.encode(), b"main/task-0/rerun/other.json"))
        self.refused("0 FILE blocks of main/task-0/rerun/ll5d_ar23_stat_9.json")

    def test_fetch_with_two_file_blocks(self):
        def two(b):
            i = b.index(b"== FILE other.json")
            return b[:i] + b[b.index(b"== FILE " + FIXVAL_REL.encode()):i] + b[i:]
        self.fx(fetch=two)
        self.refused("2 FILE blocks of")

    def test_fixval_record_without_map(self):
        self.fx(fixval=lambda r: r.pop("fixval_code_sha256"))
        self.refused("names no fixval_code_sha256 map")

    def test_fixval_record_with_bad_digest(self):
        self.fx(fixval=lambda r: r["fixval_code_sha256"].update({"x.py": "nothex"}))
        self.refused("names no fixval_code_sha256 map")


class Verdicts(Base):
    def setUp(self):
        super().setUp()
        self.fx()

    def driver_edit(self, task, name, fn):
        def go(d):
            fn(d["attempts"][name]["checks"])
        self.f.edit(f"main/task-{task}/launch-run.json", go)

    def test_rerun_check_fails(self):
        self.driver_edit(1, "ll5d_g18_stat_2", lambda c: c.update(rerun={"rc": 0, "pass": True}))
        rec = self.verdict("FAIL")
        self.assertIn("rerun or zip_members", rec["driver_attested"]["failed"]["ll5d_g18_stat_2.npz"][0])

    def test_zip_members_check_fails(self):
        self.driver_edit(1, "ll5d_g18_stat_2", lambda c: c.update(zip_members=True))
        rec = self.verdict("FAIL")
        self.assertIn("ll5d_g18_stat_2.npz", rec["driver_attested"]["failed"])

    def test_pins_sha256_false_fails(self):
        self.driver_edit(2, "ll5d_ar23_stat_3", lambda c: c.update(pins_sha256=False))
        rec = self.verdict("FAIL")
        self.assertEqual(["checks.pins_sha256 is not true"], rec["driver_attested"]["failed"]["ll5d_ar23_stat_3.npz"])
        self.assertEqual(["ll5d_ar23_stat_3.npz"], rec["C-REPEAT"]["witness_dropped"])

    def test_pins_sha256_missing_fails(self):
        self.driver_edit(1, "ll5d_g18_stat_2", lambda c: c.pop("pins_sha256"))
        self.verdict("FAIL")

    def test_truth_controls_required_fails(self):
        self.driver_edit(1, "ll5d_g18_stat_2",
                         lambda c: c["side_controls"].update(required=CONTROLS + list(rc.TRUTH_CONTROLS)))
        self.verdict("FAIL")

    def test_exact_products_false_fails(self):
        self.driver_edit(1, "ll5d_g18_stat_2", lambda c: c.update(exact_products=False))
        self.verdict("FAIL")

    def test_driver_fail_row_fails(self):
        def go(d):
            d["attempts"]["ll5d_g18_stat_2"].update(rc=3, verdict="FAIL")
            d["pass_all"] = False
        self.f.edit("main/task-1/launch-run.json", go)
        rec = self.verdict("FAIL")
        self.assertEqual(["rc 3", "verdict 'FAIL'"], rec["driver_attested"]["failed"]["ll5d_g18_stat_2.npz"])

    def test_two_done_markers_fails(self):
        (self.f.pw / "main" / "task-1" / "ll5d_g18_stat_2" / "x.done").write_text("{}\n")
        rec = self.verdict("FAIL")
        self.assertIn("2 done markers", rec["member_refused"]["ll5d_g18_stat_2.npz"])

    def test_missing_task_is_incomplete(self):
        for step in ("main", "repeat"):
            for p in sorted((self.f.pw / step / "task-1").rglob("*"), reverse=True):
                p.rmdir() if p.is_dir() else p.unlink()
            (self.f.pw / step / "task-1").rmdir()
        rec = self.verdict("INCOMPLETE")
        self.assertEqual([1], rec["tasks_missing"])
        self.assertEqual(2, rec["class"]["C-COMPLETE"]["n_missing"])

    def drop_task(self, k):
        for step in ("main", "repeat"):
            for p in sorted((self.f.pw / step / f"task-{k}").rglob("*"), reverse=True):
                p.rmdir() if p.is_dir() else p.unlink()
            (self.f.pw / step / f"task-{k}").rmdir()

    def test_code_error_with_missing_members_fails(self):
        self.drop_task(1)
        v = FakeVerifier(self.f)
        v.code_error = True
        self.verdict("FAIL", v=v)

    def test_code_error_with_nothing_verified_is_incomplete(self):
        for k in range(self.f.n_tasks):
            self.drop_task(k)
        v = FakeVerifier(self.f)
        v.code_error = True
        rec = self.verdict("INCOMPLETE", v=v)
        self.assertEqual(0, rec["class"]["C-COMPLETE"]["n_verified"])

    def test_report_census_short_of_the_members_is_not_pass(self):
        v = FakeVerifier(self.f)
        v.lie = {"pass": True, "n_missing": 0, "n_verified": 4}
        self.verdict("FAIL", v=v)

    def test_report_roster_census_contradicting_the_members_is_not_pass(self):
        v = FakeVerifier(self.f)
        v.lie = {"pass": True, "n_missing": 0, "n_roster": 999}
        self.verdict("FAIL", v=v)

    def test_report_claiming_a_missing_task_verified_is_not_pass(self):
        self.drop_task(1)
        v = FakeVerifier(self.f)
        v.lie = {"pass": True, "n_missing": 0, "n_verified": 5}
        rec = self.verdict("FAIL", v=v)
        self.assertEqual([1], rec["tasks_missing"])

    def test_code_json_changed_during_the_verifier_refuses(self):
        v = FakeVerifier(self.f)
        v.tamper = "--expect-code-sha256"
        rcode, rec, msg = self.f.run(v=v)
        self.assertEqual((2, None), (rcode, rec))
        self.assertIn("code-sha256.json is ", msg)
        self.assertIn("after the class verifier ran", msg)

    def test_fixval_json_changed_during_the_verifier_refuses(self):
        v = FakeVerifier(self.f)
        v.tamper = "--expect-fixval-code-sha256"
        rcode, rec, msg = self.f.run(v=v)
        self.assertEqual((2, None), (rcode, rec))
        self.assertIn("fixval-code-sha256.json is ", msg)

    def test_record_holds_the_code_maps_rehashed_after_the_verifier(self):
        rec = self.verdict("PASS")
        d = self.f.d / "out" / vn.SLUG
        self.assertEqual({"code_json_sha256": sha((d / "code-sha256.json").read_bytes()),
                          "fixval_json_sha256": sha((d / "fixval-code-sha256.json").read_bytes())},
                         rec["class"]["code_maps_after_verifier"])
        self.assertEqual(rec["pins"]["code_json_sha256"], rec["class"]["code_maps_after_verifier"]["code_json_sha256"])

    def test_verifier_member_failure_fails(self):
        v = FakeVerifier(self.f)
        v.fail = {"ll5d_g18_stat_1.npz": "its code_guard did not pass (C-SAMECODE)"}
        self.verdict("FAIL", v=v)

    def test_verifier_repeat_failure_fails(self):
        v = FakeVerifier(self.f)
        v.rep_pass = False
        self.verdict("FAIL", v=v)

    def test_missing_task_and_failure_is_fail(self):
        for step in ("main", "repeat"):
            for p in sorted((self.f.pw / step / "task-2").rglob("*"), reverse=True):
                p.rmdir() if p.is_dir() else p.unlink()
            (self.f.pw / step / "task-2").rmdir()
        self.driver_edit(0, "ll5d_g18_stat_1", lambda c: c.update(pass_=True, pins_sha256=False))
        self.verdict("FAIL")


class ValidationCode(Base):
    """validation_code reads the fix validation's done marker on scratch at its pin, then its run record."""

    STEM = "RUN-ar23-stat-63000001-100"     # finish_run names the marker after the record (the 12-13 validation PW's
                                            # listing: <stem>.done beside ensemble-union/<stem>.json)

    def write(self, code=CODE, pwname="ensemble-ll5d-validation-20261216T000000Z", top="josephrb", record=None):
        d = self.d / top / pwname / "main" / "task-0" / "ll5d_ar23_stat_9"
        (d / "ensemble-union").mkdir(parents=True)
        rr = dump(d / "ensemble-union" / f"{self.STEM}.json", {"code_sha256": code})
        rel = record or f"ensemble-union/{self.STEM}.json"
        msha = dump(d / f"{self.STEM}.done", {"run_record": rel, "products": {rel: rr}})
        return {"path": str(d / f"{self.STEM}.done"), "sha256": msha}, d

    def test_reads_a_marker_the_real_finish_run_wrote(self):
        # the checkout that holds fs4's verifier (resolved: the mutant mirror links it), and its writer
        ensdir = str(vn.VERIFIER.resolve().parents[7] / "nd-unfolding" / "ensemble")
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", [ensdir] + sys.path):
            for m in ("ens_capture", "ensemble_common"):     # a copy another test imported is not this tree's
                sys.modules.pop(m, None)
            import ens_capture
            self.assertEqual((Path(ensdir) / "ens_capture.py").resolve(), Path(ens_capture.__file__).resolve())
            d = self.d / "josephrb" / "ensemble-ll5d-validation-20261216T000000Z" / "main" / "task-0" / "m"
            d.mkdir(parents=True)
            self.assertTrue(ens_capture.finish_run(d, f"{self.STEM}.json",
                                                   {"code_sha256": dict(CODE), "complete": {"pass": True},
                                                    "side_files": []}, True, []))
        marker = d / f"{self.STEM}.done"
        self.assertEqual(f"ensemble-union/{self.STEM}.json", json.loads(marker.read_text())["run_record"])
        self.assertEqual(CODE, vn.validation_code({"path": str(marker), "sha256": sha(marker.read_bytes())}))

    def test_bare_basename_run_record_refuses(self):
        done, d = self.write(record=f"{self.STEM}.json")
        os.link(d / "ensemble-union" / f"{self.STEM}.json", d / f"{self.STEM}.json")
        with self.assertRaisesRegex(vn.Refused, "finish_run's ensemble-union/<stem>.json"):
            vn.validation_code(done)

    def test_run_record_of_another_stem_refuses(self):
        done, d = self.write(record="ensemble-union/RUN-ar23-stat-63000001-999.json")
        os.link(d / "ensemble-union" / f"{self.STEM}.json", d / "ensemble-union" / "RUN-ar23-stat-63000001-999.json")
        with self.assertRaisesRegex(vn.Refused, "finish_run's ensemble-union/<stem>.json"):
            vn.validation_code(done)

    def test_reads_the_run_records_code(self):
        done, _ = self.write()
        self.assertEqual(CODE, vn.validation_code(done))

    def test_marker_digest_wrong(self):
        done, _ = self.write()
        with self.assertRaisesRegex(vn.Refused, "done marker is"):
            vn.validation_code({**done, "sha256": "9" * 64})

    def test_not_a_validation_pw(self):
        done, _ = self.write(pwname="ensemble-ll5d-new-20261218T164931Z")
        with self.assertRaisesRegex(vn.Refused, "not in an ensemble-ll5d-validation PW"):
            vn.validation_code(done)

    def test_not_under_josephrb(self):
        done, _ = self.write(top="someone")
        with self.assertRaisesRegex(vn.Refused, "not in an ensemble-ll5d-validation PW"):
            vn.validation_code(done)

    def test_relative_path(self):
        with self.assertRaisesRegex(vn.Refused, "not in an ensemble-ll5d-validation PW"):
            vn.validation_code({"path": "josephrb/ensemble-ll5d-validation-20261216T000000Z/x.done", "sha256": "0" * 64})

    def test_run_record_changed(self):
        done, d = self.write()
        p = d / "ensemble-union" / f"{self.STEM}.json"
        p.unlink()
        dump(p, {"code_sha256": {"x": "0" * 64}})
        with self.assertRaisesRegex(vn.Refused, "not at the digest its done marker lists"):
            vn.validation_code(done)

    def test_empty_code(self):
        done, _ = self.write(code={})
        with self.assertRaisesRegex(vn.Refused, "names no code_sha256 map"):
            vn.validation_code(done)

    def test_symlinked_marker(self):
        done, d = self.write()
        real = d / f"{self.STEM}.done"
        real.rename(d / "real.done")
        real.symlink_to(d / "real.done")
        with self.assertRaises(vn.Refused):
            vn.validation_code(done)


class WriteX(Base):
    """write_x: exclusive, and a failed write or close leaves no file behind."""

    def test_writes_and_returns_the_digest(self):
        p = self.d / "a.json"
        self.assertEqual(sha(b"x\n"), vn.write_x(p, "x\n"))
        self.assertEqual(b"x\n", p.read_bytes())

    def test_existing_refuses_and_keeps_it(self):
        p = self.d / "a.json"
        p.write_text("old")
        with self.assertRaises(FileExistsError):
            vn.write_x(p, "new")
        self.assertEqual("old", p.read_text())

    def test_a_failed_write_leaves_no_file(self):
        p = self.d / "a.json"
        real_open = Path.open

        class Boom(io.StringIO):
            def write(self, s):
                raise OSError(28, "No space left on device")

        def fake_open(self_, mode="r", *a, **kw):
            if self_ == p:
                real_open(self_, mode, *a, **kw).close()     # the name now exists, as a real failed write leaves it
                return Boom()
            return real_open(self_, mode, *a, **kw)
        with mock.patch.object(Path, "open", fake_open), self.assertRaises(OSError):
            vn.write_x(p, "abc")
        self.assertFalse(os.path.lexists(p))

    def test_unencodable_text_creates_nothing(self):
        p = self.d / "a.json"
        with self.assertRaises(UnicodeEncodeError):
            vn.write_x(p, "caf\u00e9")
        self.assertFalse(os.path.lexists(p))


class InputsAndHelpers(Base):
    """The new_set input manifest goes through repo_file like the roster; helper refusals (caller read 1)."""

    def test_absolute_input_manifest_refuses(self):
        self.fx(table=lambda d: d["new_set"]["inputs"].update(path=str(self.d / "repo" / "pkg" / "new-inputs.json")))
        self.refused("the new_set input manifest")
        self.refused("is not a repository-relative path")

    def test_dotdot_input_manifest_refuses(self):
        self.fx(table=lambda d: d["new_set"]["inputs"].update(path="pkg/../pkg/new-inputs.json"))
        self.refused("is not a repository-relative path")

    def test_input_manifest_digest_checked(self):
        self.fx(table=lambda d: d["new_set"]["inputs"].update(sha256="0" * 64))
        self.refused("the new_set input manifest pkg/new-inputs.json is")

    def test_header_only_roster_refuses(self):
        with self.assertRaisesRegex(vn.Refused, "not an ensemble-roster/1 file"):
            vn.roster_names(b"# ensemble-roster/1")

    def test_short_file_block_refuses(self):
        raw = b"== FILE a.json sha256=" + sha(b"abc").encode() + b" bytes=5\nabc"
        with self.assertRaisesRegex(vn.Refused, "shorter than its declared 5 bytes"):
            vn.file_block(raw, "a.json", sha(b"abc"), "x")

    def test_validation_marker_with_dotdot_refuses(self):
        done = {"path": "/pscratch/sd/j/josephrb/ensemble-ll5d-validation-20261216T000000Z/../elsewhere/x.done",
                "sha256": "d" * 64}
        with self.assertRaisesRegex(vn.Refused, "is not in an ensemble-ll5d-validation PW"):
            vn.validation_code(done)

    def test_symlinked_pw_refuses_in_main(self):
        link = self.d / "ensemble-ll5d-new-20261218T000000Z"
        link.symlink_to(self.d)
        called = []
        with mock.patch.object(vn, "run", lambda *a: called.append(a)), contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(2, vn.main(["--pw", str(link), "--expect-plan-sha256", "0" * 64, "--out", str(self.d / "o")]))
        self.assertEqual([], called)
        self.assertIn("is a symlink", buf.getvalue())


class LoadVerifier(Base):
    """load_verifier imports class_verify_fixfree by name from VERIFIER's directory and refuses another file's."""

    def stub(self, where: Path) -> Path:
        where.mkdir(parents=True)
        f = where / "class_verify_fixfree.py"
        f.write_text("MARK = 'stub'\n")
        return f

    def test_loads_the_file_at_verifier(self):
        f = self.stub(self.d / "cv")
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", list(sys.path)), \
                mock.patch.object(vn, "VERIFIER", f):
            sys.modules.pop("class_verify_fixfree", None)
            self.assertEqual("stub", vn.load_verifier().MARK)
            self.assertIs(sys.modules["class_verify_fixfree"], vn.load_verifier())    # one instance per process

    def test_a_stray_path_entry_does_not_win(self):
        f, other = self.stub(self.d / "cv"), self.stub(self.d / "elsewhere")
        other.write_text("MARK = 'other'\n")
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", [str(other.parent)] + sys.path), \
                mock.patch.object(vn, "VERIFIER", f):
            sys.modules.pop("class_verify_fixfree", None)
            self.assertEqual("stub", vn.load_verifier().MARK)

    def test_verifier_dir_already_later_on_the_path_is_moved_first(self):
        f, other = self.stub(self.d / "cv"), self.stub(self.d / "elsewhere")
        other.write_text("raise SystemExit('the stray module ran')\n")
        with mock.patch.dict(sys.modules), \
                mock.patch.object(sys, "path", [str(other.parent)] + sys.path + [str(f.parent)]), \
                mock.patch.object(vn, "VERIFIER", f):
            sys.modules.pop("class_verify_fixfree", None)
            self.assertEqual("stub", vn.load_verifier().MARK)
            self.assertEqual(str(f.parent), sys.path[0])
            self.assertEqual(1, sys.path.count(str(f.parent)))

    def test_another_files_cached_instance_refuses(self):
        f, other = self.stub(self.d / "cv"), self.stub(self.d / "elsewhere")
        spec = importlib.util.spec_from_file_location("class_verify_fixfree", other)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with mock.patch.dict(sys.modules, {"class_verify_fixfree": mod}), \
                mock.patch.object(sys, "path", list(sys.path)), mock.patch.object(vn, "VERIFIER", f):
            with self.assertRaisesRegex(vn.Refused, "is loaded from .*elsewhere"):
                vn.load_verifier()


class RealChain(unittest.TestCase):
    """The committed chain in THIS checkout: the launch plan's validation_pass gate resolves to the fix validation's
    done and fixval pins and RS5's 4-file fixval map; the new_set roster and input manifest, at the digests the
    committed tables/SHA256SUMS lists (the generated launch table itself is not tracked: make_launch_tables writes its
    new_set from these two files), give 3,900 rows of (135, LL5D null roles)."""

    PKG = vn.ENS / "ll5d-launch-20261209"

    def test_pins_of_the_committed_chain(self):
        plan = json.loads((self.PKG / "plan.json").read_text())
        sums = dict(reversed(line.split("  ", 1)) for line in (self.PKG / "tables" / "SHA256SUMS").read_text().splitlines())
        rel = self.PKG.relative_to(vn.REPO) / "tables"
        table = {"new_set": {"roster": {"path": str(rel / "new-roster.tsv"), "sha256": sums["new-roster.tsv"]},
                             "inputs": {"path": str(rel / "new-inputs.json"), "sha256": sums["new-inputs.json"]}}}
        p = vn.pins_of(table, plan)
        self.assertEqual(["ens_identity.py", "ens_ll5d_cbind.py", "ens_ll5d_fix.py", "fixval_core.py"],
                         sorted(Path(k).name for k in p["fixval_code_sha256"]))
        fv = plan["gates"]["validation_pass"]["fix_validation"]
        self.assertEqual((fv["done"]["sha256"], fv["fixval"]["sha256"]),
                         (p["validation"]["sha256"], p["validation_rerun"]["sha256"]))
        roster = vn.roster_names(vn.repo_file(p["roster"]["path"], p["roster"]["sha256"], "the roster"))
        self.assertEqual(3900, len(roster))
        self.assertTrue(all(rc.PRODUCT_RE.fullmatch(n) and rc.PRODUCT_RE.fullmatch(n).group(2) == "stat"
                            for n in roster))
        vn.repo_file(p["inputs"]["path"], p["inputs"]["sha256"], "the input manifest")


if __name__ == "__main__":
    unittest.main()
