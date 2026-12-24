"""Tests of verify_ll5d_class.py on a production-PW fixture laid out as run_ll5d_launch writes it: the preflight,
first, main and repeat records (``ensemble-ll5d-run/1``), each member's out directory ended by ens_capture's own
finish_run (product, ensemble-union/1 side file with the wrapper's real code_sha256, run record, SHA256SUMS, done
marker), and each member's C-RERUN result at main/task-K/rerun/<name>.json. The class verifier runs in process with
its ROSTER pointed at the fixture's roster. Every refusal and failure asserts its reason.

    python3 -B test_verify_ll5d_class.py
"""
import contextlib
import csv
import hashlib
import io
import json
import os
import shutil
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
import ens_capture as cap  # noqa: E402
import ensemble_common as common  # noqa: E402
import ensemble_data as data  # noqa: E402
import verify_ll5d_class as vl  # noqa: E402

ENSDIR = REPO / "nd-unfolding/ensemble"
LAUNCH_PKG = HERE.parent / "ll5d-launch-20261209"
# (product, class); per task of 3: [toy, toy, block] [stat, seed, clipmean] [control, toy]
MEMBERS = [("ll5d_g18_toy_all_1.npz", "LL5D toys"), ("ll5d_ar23_toy_minus1_2.npz", "LL5D toys"),
           ("ll5d_g18_block_Flux_0.npz", "LL5D null roles"), ("ll5d_g18_stat_7.npz", "LL5D null roles"),
           ("ll5d_ar23_seed_T.npz", "LL5D null roles"), ("ll5d_g18_clipmean_all.npz", "LL5D extras"),
           ("ll5d_data_control_1.npz", "LL5D extras"), ("ll5d_g18_toy_all_3.npz", "LL5D toys")]
PER = 3
JOB = "63000001"
IDS = {"first": "63000002", "main": "63000003", "repeat": "63000004"}
sys.path.insert(0, str(LAUNCH_PKG))
import run_ll5d_launch as rll  # noqa: E402


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fsha(p):
    return sha(Path(p).read_bytes())


def driver_pass_all(d):
    """run_ll5d_launch.run_members' rule: pass_all is every attempt rc 0 with verdict PASS."""
    d["pass_all"] = all(r.get("rc") == 0 and r.get("verdict") == "PASS" for r in d["attempts"].values())


def unit_codes():
    """A side code map with every SIDE_REQUIRED file and a launch map naming the SHARED_REQUIRED ones alike."""
    side = {f: f"{i:x}" * 64 for i, f in enumerate(vl.SIDE_REQUIRED, 1)}
    return side, {"nd-unfolding/ensemble/" + f: side[f] for f in vl.SHARED_REQUIRED}


def dump(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")


class Fixture:
    def __init__(self, d, per=PER, members=MEMBERS):
        self.d, self.per, self.members = d, per, members
        # what the LL5D run records and side files carry (ens_capture RunMode.record, UnionCapture.side): the release
        # (B) bindings read them (DIR-RULING-RELEASE-B-GAP-1218)
        self.input_npz, self.mode, self.definition = vl.INPUT_NPZ_SHA256, "reproduction", "135"
        self.pw = d / "ensemble-ll5d-rerun-20261211T150000Z"
        self.pw.mkdir()
        self.launch_code = rll.code_digests(REPO)   # the driver's own CODE_FILES map (read 1, finding 8)
        for step, i in IDS.items():
            (self.pw / f"{step}.jobid").write_text(i + "\n")
        self.side_code = cap.code_digests({"ens_ll5d_b.py": ENSDIR / "ens_ll5d_b.py"})
        self.refs = {p: sha(f"reference {p}".encode()) for p, _ in members}
        self.write_roster()
        self.write_table_plan()
        self.ident = {"schema": vl.RUN_SCHEMA, "set": "rerun", "table": self.table_ref, "plan": self.plan_ref,
                      "producer_commit": "c" * 40, "code": self.launch_code, "deploy_commit": "d" * 40,
                      "relocation_verdict": "PASS"}
        self.n_tasks = -(-len(members) // per)
        dump(self.pw / "preflight" / "preflight.json",
             {**self.ident, "pass": "preflight", "task": None, "pass_all": True,
              "gates": {"debug_run": {"pass": True, "job": {"pass": True, "job": JOB}}},
              "plan_summary": {"n_tasks": self.n_tasks}})
        self.pf = {"pass": True, "job": JOB}
        dump(self.pw / "first" / "launch-run.json", {**self.ident, "preflight": self.pf, "pass": "first",
                                                     "task": None, "pass_all": True, "slurm_job": IDS["first"],
                                                     "array_job": None})
        for k in range(self.n_tasks):
            self.write_task(k)

    # ------------------------------------------------------------------ inputs
    def write_roster(self, extra_rows=()):
        cols = ("ensemble", "set", "replica_id", "content", "file_name", "sha256", "bytes", "location",
                "verification", "pin", "bytes_record")
        rows = [{"ensemble": k, "set": "s", "replica_id": str(i), "content": "fine-grid unfold", "file_name": p,
                 "sha256": self.refs[p], "bytes": "1", "location": "x", "verification": "v", "pin": "p",
                 "bytes_record": "r"} for i, (p, k) in enumerate(self.members)]
        rows.append({"ensemble": "laterals", "set": "s", "replica_id": "0", "content": "fine-grid unfold",
                     "file_name": "lat_x.npz", "sha256": "e" * 64, "bytes": "1", "location": "x",
                     "verification": "v", "pin": "p", "bytes_record": "r"})
        rows += list(extra_rows)
        buf = io.StringIO()
        w = csv.DictWriter(buf, cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        self.roster = self.d / "roster.tsv"
        self.roster.write_text(buf.getvalue())

    def write_table_plan(self, per=None, table_extra=None):
        t = self.pw / "tables" / "ll5d-launch.json"
        members = [{"name": p[:-4], "set": "rerun", "product": p, "reference_tape": {"sha256": self.refs[p]},
                    "code_reference": f"x/{p}"} for p, _ in self.members]
        members.append({"name": "ll5d_g18_stat_51", "set": "new", "product": "ll5d_g18_stat_51.npz"})
        npz = "/stage/inputs/of_inputs_5d.npz"          # make_launch_tables: world files and their receipts
        doc = {"schema": vl.TABLE_SCHEMA, "producer_commit": "c" * 40, "members": members,
               "world": {"files": {"--npz": npz, "--bkg": "/stage/inputs/bkg_dump.npz"}},
               "reads_receipted": {npz: {"sha256": vl.INPUT_NPZ_SHA256}, "/stage/inputs/bkg_dump.npz": {"sha256": "b" * 64}},
               **(table_extra or {})}
        if t.exists():
            t.unlink()
        dump(t, doc)
        p = self.pw / "deploy" / "plan.json"
        if p.exists():
            p.unlink()
        dump(p, {"schema": vl.PLAN_SCHEMA, "sets": {"rerun": {"members_per_task": self.per if per is None else per},
                                                     "new": {"members_per_task": None}}})
        self.table_ref = {"path": str(t), "sha256": fsha(t)}
        self.plan_ref = {"path": str(p), "sha256": fsha(p)}

    # ------------------------------------------------------------------ one member's out directory
    def write_member(self, where: Path, product: str, i: int, node: str, source: Path | None = None):
        truth, role, _ = vl.PRODUCT_RE.fullmatch(product).groups()
        stem = product[:-4]
        where.mkdir(parents=True)
        (where / cap.SIDE_DIR).mkdir()
        if source is None:
            arrays = {"xsec_flat": np.arange(6, dtype=np.float64) + i, "shape": np.array([2, 3]),
                      "meta": data.meta_array({"tag": stem, "slurm_job": JOB})}
            p_sha = common.write_npz_x(where / product, arrays)
            identity = common.product_identity_sha256(arrays)
            side_meta = {"schema": common.SCHEMA_UNION, "definition": "135", "product_identity_sha256": identity,
                         "input_npz_sha256": self.input_npz, "code_sha256": dict(self.side_code)}
            s_sha = common.write_npz_x(where / cap.SIDE_DIR / f"{stem}.union.npz",
                                       {"union_xsec": np.ones(4), "meta": data.meta_array(side_meta)})
        else:                                   # a C-REPEAT witness: the member's product and side file, bit for bit
            shutil.copyfile(source / product, where / product)
            shutil.copyfile(source / cap.SIDE_DIR / f"{stem}.union.npz", where / cap.SIDE_DIR / f"{stem}.union.npz")
            p_sha, s_sha = fsha(where / product), fsha(where / cap.SIDE_DIR / f"{stem}.union.npz")
            with np.load(where / product, allow_pickle=False) as z:
                identity = common.product_identity_sha256({k: z[k] for k in z.files})
        entry = {"product": product, "stem": stem, "product_sha256": p_sha, "product_identity_sha256": identity,
                 "side": f"{stem}.union.npz", "side_sha256": s_sha, "controls": {}}
        record = {"schema": "ens-capture-run", "writer": "ll5d_b", "node": node, "slurm_job": JOB,
                  "mode": self.mode, "definition": self.definition, "class": dict(self.members)[product],
                  "side_files": [entry], "complete": {"pass": True}}
        assert cap.finish_run(where, f"RUN-{truth}-{role}-{JOB}-{100 + i}.json", record, True, [product])
        return p_sha

    def controls(self, product):
        _, role, _ = vl.PRODUCT_RE.fullmatch(product).groups()
        return [*vl.RESULT_CONTROLS, *(vl.TRUTH_CONTROLS if role in vl.XTRUE_ROLES else ())]

    def write_task(self, k):
        task = self.members[k * self.per:(k + 1) * self.per]
        root = self.pw / "main" / f"task-{k}"
        attempts = {}
        for j, (product, _) in enumerate(task):
            name = product[:-4]
            p_sha = self.write_member(root / name, product, k * self.per + j, f"nid{1000 + k:06d}")
            attempts[name] = self.attempt_row(name, product)
            dump(root / "rerun" / f"{name}.json",
                 {"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1,
                  "member_set": {"missing": [], "extra": []},
                  "rows": [{"product": product, "pass": True, "saved_sha256": self.refs[product],
                            "remade_sha256": p_sha}]})
        dump(root / "launch-run.json", {**self.ident, "preflight": self.pf, "pass": "main", "task": k,
                                        "members": [p[:-4] for p, _ in task], "attempts": attempts, "pass_all": True,
                                        "slurm_job": str(63000100 + k), "array_job": IDS["main"]})
        first = task[0][0]
        rroot = self.pw / "repeat" / f"task-{k}"
        self.write_member(rroot / first[:-4], first, k * self.per, f"nid{2000 + k:06d}", source=root / first[:-4])
        dump(rroot / "launch-run.json", {**self.ident, "preflight": self.pf, "pass": "repeat", "task": k,
                                         "members": [first[:-4]], "pass_all": True,
                                         "attempts": {first[:-4]: self.attempt_row(first[:-4], first)},
                                         "c_repeat": {"pass": True, "attempts": {first[:-4]: {
                                             "jobs": [str(63000100 + k), str(63000200 + k)], "pass": True}}},
                                         "slurm_job": str(63000200 + k), "array_job": IDS["repeat"]})

    def attempt_row(self, name, product):
        """run_ll5d_launch.run_members' row: member, rc, verdict and member_checks' checks."""
        return {"member": name, "rc": 0, "verdict": "PASS",
                "checks": {"exact_products": True, "zip_members": True, "pass": True,
                           "side_controls": {"pass": True, "required": self.controls(product),
                                             "failed_or_missing": []},
                           "rerun": {"rc": 0, "n_checked": 1, "pass": True, "stdout": ""}}}

    # ------------------------------------------------------------------ edits and running
    def edit(self, rel, fn):
        path = self.pw / rel
        doc = json.loads(path.read_text())
        fn(doc)
        path.unlink()
        dump(path, doc)

    def verifier(self):
        v = vl.load_verifier()
        v.ROSTER, v.ROSTER_SHA = self.roster, fsha(self.roster)
        return v

    def run(self, out=None, plan_sha=None):
        out = out or self.d / "out"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            try:
                rc, rec = vl.run(self.pw, plan_sha or self.plan_ref["sha256"], out, self.verifier())
            except vl.Refused as exc:
                return 2, None, str(exc)
        return rc, rec, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name).resolve()     # canonical, as run_ll5d_launch records its paths
        self.f = Fixture(self.d)

    def tearDown(self):
        self._tmp.cleanup()

    def refused(self, needle, **kw):
        rc, rec, msg = self.f.run(**kw)
        self.assertEqual(2, rc, msg)
        self.assertIn(needle, msg)

    def verdict(self, want, **kw):
        rc, rec, msg = self.f.run(**kw)
        self.assertIsNotNone(rec, msg)
        self.assertEqual((3 if want != "PASS" else 0, want), (rc, rec["verdict"]), json.dumps(rec, indent=1)[:3000])
        return rec


class Clean(Base):
    def test_a_clean_class_passes_with_every_count(self):
        rec = self.verdict("PASS")
        self.assertEqual((8, 3, 3), (rec["n_members"], rec["n_tasks"], rec["members_per_task"]))
        n = {s: rec["classes"][s]["C-COMPLETE"]["n_verified"] for s in vl.CLASSES}
        self.assertEqual({"toys": 3, "null-roles": 3, "extras": 2}, n)
        self.assertEqual(8, rec["C-RERUN"]["n_checked"])
        self.assertEqual(8, rec["driver_attested"]["n_attested"])
        self.assertEqual(3, rec["C-REPEAT"]["n_witnesses"])
        self.assertEqual(3, sum(rec["classes"][s]["C-REPEAT"]["witnesses"] for s in vl.CLASSES))
        self.assertTrue(rec["C-SAMECODE"]["pass"])
        self.assertEqual(["ens_capture.py", "ens_ll5d_b.py", "ensemble_common.py", "ensemble_data.py"],
                         rec["C-SAMECODE"]["shared_files"])

    def test_the_record_carries_class_gates_fields_and_the_scope_limit(self):
        rec = self.verdict("PASS")
        self.assertEqual(("ensemble-ll5d-class/1", "rerun", self.f.table_ref["sha256"], "c" * 40,
                          self.f.launch_code), (rec["schema"], rec["set"], rec["table_sha256"],
                                                rec["producer_commit"], rec["code"]))
        self.assertEqual(vl.SCOPE_LIMIT, rec["scope_limit"])
        on_disk = json.loads((self.d / "out" / "ll5d-class.json").read_text())
        self.assertEqual(rec, on_disk)

    def test_class_gate_accepts_the_record(self):
        """run_ll5d_launch.class_gate, the consumer, reads this record as a PASS of set rerun on this table, producer
        and code (C-SAMECODE across sets)."""
        self.verdict("PASS")
        wrapper = self.d / "wrapper"        # a deploy holding the driver's CODE_FILES, as the wrapper clone does
        for f in rll.CODE_FILES:            # (read 1, finding 8: no mock; class_gate hashes these itself)
            (wrapper / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / f, wrapper / f)
        rel = "class/ll5d-class.json"
        (wrapper / "class").mkdir(parents=True)
        shutil.copyfile(self.d / "out" / "ll5d-class.json", wrapper / rel)
        ref = {"path": rel, "sha256": fsha(wrapper / rel)}
        tref = {"sha256": self.f.table_ref["sha256"]}
        self.assertEqual({"pass": True}, rll.class_gate(ref, wrapper, {"producer_commit": "c" * 40}, tref))
        with self.assertRaises(rll.Refused):
            rll.class_gate(ref, wrapper, {"producer_commit": "f" * 40}, tref)
        with self.assertRaises(rll.Refused):
            rll.class_gate(ref, wrapper, {"producer_commit": "c" * 40}, {"sha256": "0" * 64})
        changed = wrapper / "nd-unfolding/ensemble/ensemble_data.py"
        changed.write_bytes(changed.read_bytes() + b"\n")
        with self.assertRaises(rll.Refused):          # another code set than the record's: C-SAMECODE across sets
            rll.class_gate(ref, wrapper, {"producer_commit": "c" * 40}, tref)

    def test_the_constants_are_the_drivers_and_the_producers(self):
        """The copies this verifier holds (read 1, finding 8): XTRUE_ROLES, the controls, the product pattern."""
        import ens_ll5d_b
        import make_launch_tables as mlt
        self.assertEqual(rll.XTRUE_ROLES, vl.XTRUE_ROLES)
        self.assertEqual(ens_ll5d_b.XTRUE_ROLES, vl.XTRUE_ROLES)
        self.assertEqual(rll.RESULT_CONTROLS, vl.RESULT_CONTROLS)
        self.assertEqual(rll.TRUTH_CONTROLS, vl.TRUTH_CONTROLS)
        self.assertEqual(mlt.PRODUCT.pattern, vl.PRODUCT_RE.pattern)
        self.assertEqual(rll.HEX64.pattern, vl.HEX.pattern)

    def test_the_summary_prints_only_clauses_that_apply(self):
        rec = self.verdict("PASS")
        line = vl.summary(rec)
        self.assertEqual("ll5d class rerun: PASS 8 of 8 members verified (C-COMPLETE in 3 classes, C-RERUN 8 re-read, "
                         "C-REPEAT 3 witnesses)", line)
        rec["driver_attested"]["failed"] = {"x": ["rc 1"]}
        rec["tasks_missing"] = [2]
        self.assertTrue(vl.summary(rec).endswith(": 1 tasks missing, 1 driver-attested failures"))

    def test_main_takes_a_pw_reached_through_an_ancestor_symlink(self):
        """ll5d read 2, new finding 1: the records hold canonical paths (run_ll5d_launch resolves them); a --pw spelt
        through a symlinked ancestor is canonicalized once, so it is not refused as outside the PW."""
        alias = self.d / "alias"
        alias.symlink_to(self.d, target_is_directory=True)
        with mock.patch.object(vl, "load_verifier", return_value=self.f.verifier()), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = vl.main(["--pw", str(alias / self.f.pw.name), "--expect-plan-sha256", self.f.plan_ref["sha256"],
                          "--out", str(self.d / "out3")])
        self.assertEqual(0, rc, err.getvalue())

    def test_main_refuses_a_pw_that_is_itself_a_symlink(self):
        """ll5d read 3: a symlinked PW leaf (an earlier PW name pointing at a complete one) is refused, not resolved."""
        link = self.d / "ensemble-ll5d-rerun-20261211T100000Z"
        link.symlink_to(self.f.pw, target_is_directory=True)
        with mock.patch.object(vl, "load_verifier", return_value=self.f.verifier()), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = vl.main(["--pw", str(link), "--expect-plan-sha256", self.f.plan_ref["sha256"],
                          "--out", str(self.d / "out4")])
        self.assertEqual(2, rc)
        self.assertIn("is a symlink", err.getvalue())
        self.assertFalse((self.d / "out4").exists())

    def test_run_records_the_bytes_it_wrote(self):
        """WRITTEN holds the record's path and the sha256 of its bytes, for verify_guard.py's comparison."""
        self.verdict("PASS")
        self.assertEqual({"path": str(self.d / "out" / "ll5d-class.json"),
                          "sha256": fsha(self.d / "out" / "ll5d-class.json")}, vl.WRITTEN)

    def test_main_prints_the_summary_and_the_scope_limit(self):
        v = self.f.verifier()
        buf = io.StringIO()
        with mock.patch.object(vl, "load_verifier", return_value=v), contextlib.redirect_stdout(buf):
            rc = vl.main(["--pw", str(self.f.pw), "--expect-plan-sha256", self.f.plan_ref["sha256"],
                          "--out", str(self.d / "out2")])
        lines = buf.getvalue().splitlines()
        self.assertEqual(0, rc)
        self.assertTrue(lines[-2].startswith("ll5d class rerun: PASS 8 of 8"))
        self.assertEqual(vl.SCOPE_LIMIT, lines[-1])


class Refusals(Base):
    def test_a_null_members_per_task_refuses_n_tasks_unknown(self):
        self.f.write_table_plan(per=None)
        self.f.per = None
        self.f.edit("preflight/preflight.json", lambda d: d.update(plan=self.f.plan_ref))
        self.f.write_table_plan(per=0)
        self.f.edit("preflight/preflight.json", lambda d: d.update(plan=self.f.plan_ref))
        self.refused("n_tasks unknown", plan_sha=self.f.plan_ref["sha256"])

    def test_a_null_plan_field_refuses(self):
        p = self.f.pw / "deploy" / "plan.json"
        p.unlink()
        dump(p, {"schema": vl.PLAN_SCHEMA, "sets": {"rerun": {"members_per_task": None}}})
        ref = {"path": str(p), "sha256": fsha(p)}
        self.f.edit("preflight/preflight.json", lambda d: d.update(plan=ref))
        self.refused("n_tasks unknown: the plan's members_per_task for rerun is None", plan_sha=ref["sha256"])

    def test_the_gos_plan_sha_must_be_the_preflights(self):
        self.refused("not the GO's", plan_sha="f" * 64)

    def test_a_plan_whose_bytes_changed_refuses(self):
        p = self.f.pw / "deploy" / "plan.json"
        p.write_text(p.read_text() + " ")
        self.refused("is " + fsha(p))

    def test_the_preflights_n_tasks_must_be_the_plans(self):
        self.f.edit("preflight/preflight.json", lambda d: d["plan_summary"].update(n_tasks=4))
        self.refused("n_tasks 4 is not the plan's 3")

    def test_a_debug_pw_refuses(self):
        (self.f.pw / "ENS-DEBUG-PW.json").write_text("{}")
        self.refused("not a production set rerun PW")

    def test_another_pw_name_refuses(self):
        new = self.d / "ensemble-ll5d-new-20261211T150000Z"
        self.f.pw.rename(new)
        self.f.pw = new
        self.refused("not a production set rerun PW")

    def test_an_existing_out_refuses(self):
        (self.d / "out").mkdir()
        self.refused("exists")

    def test_a_preflight_of_another_set_refuses(self):
        self.f.edit("preflight/preflight.json", lambda d: d.update(set="new"))
        self.refused("not a passing set rerun preflight")

    def test_a_relocation_verdict_other_than_pass_refuses(self):
        for rel in ("preflight/preflight.json",):
            self.f.edit(rel, lambda d: d.update(relocation_verdict="FAIL"))
        self.refused("relocation verdict is 'FAIL'")

    def test_a_producer_commit_other_than_the_tables_refuses(self):
        self.f.edit("preflight/preflight.json", lambda d: d.update(producer_commit="b" * 40))
        self.refused("producer_commit is not the table's")

    def test_a_failed_first_step_refuses(self):
        self.f.edit("first/launch-run.json", lambda d: d.update(pass_all=False))
        self.refused("first step's record is not a PASS")

    def test_a_main_record_with_another_code_set_refuses(self):
        def bump(d):
            d["code"] = {**d["code"], "nd-unfolding/ensemble/ens_capture.py": "0" * 64}
        self.f.edit("main/task-1/launch-run.json", bump)
        self.refused("main task 1 record differs from the PW's own ['code']")

    def test_a_main_record_with_another_preflight_job_refuses(self):
        self.f.edit("main/task-0/launch-run.json", lambda d: d.update(preflight={"pass": True, "job": "1"}))
        self.refused("differs from the PW's own ['preflight']")

    def test_a_main_record_whose_members_are_not_its_slice_refuses(self):
        self.f.edit("main/task-0/launch-run.json", lambda d: d["members"].reverse())
        self.refused("not the table's slice for task 0")

    def test_a_missing_repeat_record_refuses(self):
        (self.f.pw / "repeat" / "task-2" / "launch-run.json").unlink()
        self.refused("main task 2 has no repeat record")

    def test_a_failed_c_repeat_refuses(self):
        self.f.edit("repeat/task-0/launch-run.json", lambda d: d["c_repeat"].update(**{"pass": False}))
        self.refused("not a passing C-REPEAT of main task 0")

    def test_a_product_outside_the_ll5d_roster_classes_refuses(self):
        self.f.members = [*MEMBERS[:-1]]
        self.f.write_roster()
        self.refused("is in no LL5D roster class")

    def test_a_product_in_two_ll5d_classes_refuses(self):
        p = MEMBERS[0][0]
        self.f.write_roster(extra_rows=[{"ensemble": "LL5D extras", "set": "s", "replica_id": "9",
                                         "content": "fine-grid unfold", "file_name": p, "sha256": self.f.refs[p],
                                         "bytes": "1", "location": "x", "verification": "v", "pin": "p",
                                         "bytes_record": "r"}])
        self.refused("is in two LL5D roster classes")

    def test_a_table_reference_other_than_the_rosters_refuses(self):
        self.f.refs[MEMBERS[1][0]] = "9" * 64
        self.f.write_table_plan()
        self.f.refs[MEMBERS[1][0]] = sha(f"reference {MEMBERS[1][0]}".encode())
        self.f.edit("preflight/preflight.json", lambda d: d.update(table=self.f.table_ref, plan=self.f.plan_ref))
        self.refused("the table's reference")

    def test_a_symlinked_record_refuses(self):
        p = self.f.pw / "first" / "launch-run.json"
        real = self.d / "first.json"
        shutil.move(p, real)
        os.symlink(real, p)
        self.refused("first/launch-run.json")

    def test_a_first_record_with_another_code_set_refuses(self):
        self.f.edit("first/launch-run.json",
                    lambda d: d.update(code={**d["code"], "nd-unfolding/ensemble/ens_capture.py": "0" * 64}))
        self.refused("the first record differs from the PW's own ['code']")

    def test_a_preflight_without_a_passing_debug_job_refuses(self):
        self.f.edit("preflight/preflight.json", lambda d: d["gates"]["debug_run"]["job"].update(**{"pass": False}))
        self.refused("no passing debug sacct job")

    def test_a_deploy_commit_that_is_not_40_hex_refuses(self):
        for rel in ["preflight/preflight.json", "first/launch-run.json",
                    *[f"{p}/task-{k}/launch-run.json" for p in ("main", "repeat") for k in range(3)]]:
            self.f.edit(rel, lambda d: d.update(deploy_commit="HEAD"))
        self.refused("no deploy commit")

    def test_a_repeat_of_another_member_refuses(self):
        self.f.edit("repeat/task-0/launch-run.json", lambda d: d.update(members=["ll5d_ar23_toy_minus1_2"]))
        self.refused("not a passing C-REPEAT of main task 0's first member")

    def test_a_repeat_record_with_another_code_set_refuses(self):
        self.f.edit("repeat/task-1/launch-run.json",
                    lambda d: d.update(code={**d["code"], "nd-unfolding/ensemble/ens_capture.py": "0" * 64}))
        self.refused("the repeat task 1 record differs from the PW's own ['code']")

    def test_a_table_naming_a_member_twice_refuses(self):
        t = self.f.pw / "tables" / "ll5d-launch.json"
        doc = json.loads(t.read_text())
        doc["members"].insert(1, dict(doc["members"][0]))
        t.unlink()
        dump(t, doc)
        ref = {"path": str(t), "sha256": fsha(t)}
        self.f.edit("preflight/preflight.json", lambda d: d.update(table=ref))
        self.refused("names a rerun member twice")

    def test_a_bad_plan_sha_on_the_command_line_refuses(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, vl.main(["--pw", str(self.f.pw), "--expect-plan-sha256", "x",
                                         "--out", str(self.d / "o")]))


class Verdicts(Base):
    def test_a_missing_main_task_is_incomplete(self):
        shutil.rmtree(self.f.pw / "main" / "task-2")
        shutil.rmtree(self.f.pw / "repeat" / "task-2")
        rec = self.verdict("INCOMPLETE")
        self.assertEqual([2], rec["tasks_missing"])
        self.assertEqual(6, sum(rec["classes"][s]["C-COMPLETE"]["n_verified"] for s in vl.CLASSES))
        self.assertTrue(vl.summary(rec).endswith(": 1 tasks missing"))

    def test_a_member_whose_driver_check_failed_fails(self):
        self.f.edit("main/task-0/launch-run.json",
                    lambda d: (d["attempts"]["ll5d_g18_toy_all_1"].update(verdict="STOP"), driver_pass_all(d)))
        rec = self.verdict("FAIL")
        self.assertEqual({"ll5d_g18_toy_all_1.npz": ["verdict 'STOP'"]}, rec["driver_attested"]["failed"])
        self.assertEqual(["ll5d_g18_toy_all_1.npz"], rec["C-REPEAT"]["witness_dropped"])   # task 0's first member
        self.assertTrue(vl.summary(rec).endswith(": 1 driver-attested failures, 1 witnesses of unaccepted members"))

    def test_a_dropped_witness_alone_fails(self):
        """A witness whose member was not accepted fails the class even if everything else would pass."""
        b = {"driver_failed": {}, "rerun_failed": {}, "member_refused": {}, "witness_dropped": ["x.npz"],
             "n_witnesses": 0}
        rep = {"C-COMPLETE": {"pass": True, "n_missing": 0, "n_failed": 0},
               "C-REPEAT": {"pass": True, "witnesses": []}, "code_sha256": unit_codes()[0],
               "code_uniform": True, "members": {"m": {}}}
        code = unit_codes()[1]
        self.assertEqual("FAIL", vl.verdict_of(b, {"toys": rep}, {"toys": 0}, code)[0])
        b["witness_dropped"] = []
        self.assertEqual("PASS", vl.verdict_of(b, {"toys": rep}, {"toys": 0}, code)[0])

    def test_an_xtrue_member_without_its_truth_controls_fails(self):
        def drop(d):
            d["attempts"]["ll5d_g18_block_Flux_0"]["checks"]["side_controls"]["required"] = list(vl.RESULT_CONTROLS)
        self.f.edit("main/task-0/launch-run.json", drop)
        rec = self.verdict("FAIL")
        self.assertIn("side controls", rec["driver_attested"]["failed"]["ll5d_g18_block_Flux_0.npz"][0])

    def test_a_stat_member_held_to_truth_controls_fails(self):
        def add(d):
            d["attempts"]["ll5d_g18_stat_7"]["checks"]["side_controls"]["required"] = \
                [*vl.RESULT_CONTROLS, *vl.TRUTH_CONTROLS]
        self.f.edit("main/task-1/launch-run.json", add)
        self.verdict("FAIL")

    def test_side_controls_that_did_not_pass_fail(self):
        self.f.edit("main/task-1/launch-run.json",
                    lambda d: d["attempts"]["ll5d_g18_stat_7"]["checks"]["side_controls"].update(**{"pass": False}))
        rec = self.verdict("FAIL")
        self.assertIn("side controls", rec["driver_attested"]["failed"]["ll5d_g18_stat_7.npz"][0])

    def test_a_failed_or_missing_side_control_fails(self):
        def miss(d):
            d["attempts"]["ll5d_g18_stat_7"]["checks"]["side_controls"]["failed_or_missing"] = ["link"]
        self.f.edit("main/task-1/launch-run.json", miss)
        self.verdict("FAIL")

    def test_each_driver_field_is_required(self):
        for key, value in (("rc", 1), ("checks.pass", False), ("checks.exact_products", False),
                           ("checks.zip_members", False), ("checks.rerun.n_checked", 2), ("checks.rerun.rc", 1),
                           ("checks.rerun.pass", False)):
            with self.subTest(key=key):
                f = Fixture(Path(tempfile.mkdtemp(dir=self.d)))
                parts = key.split(".")

                def set_(d, parts=parts, value=value):
                    cur = d["attempts"]["ll5d_g18_toy_all_1"]
                    for p in parts[:-1]:
                        cur = cur[p]
                    cur[parts[-1]] = value
                    driver_pass_all(d)
                f.edit("main/task-0/launch-run.json", set_)
                rc, rec, msg = f.run()
                self.assertEqual((3, "FAIL"), (rc, rec["verdict"]), msg)
                self.assertIn("ll5d_g18_toy_all_1.npz", rec["driver_attested"]["failed"])

    def rerun_edit(self, fn, k=1, name="ll5d_g18_seed_T"):
        name = name if name != "ll5d_g18_seed_T" else "ll5d_ar23_seed_T"
        self.f.edit(f"main/task-{k}/rerun/{name}.json", fn)
        return f"{name}.npz"

    def test_a_rerun_whose_remade_sha_is_not_the_product_fails(self):
        p = self.rerun_edit(lambda d: d["rows"][0].update(remade_sha256="0" * 64))
        rec = self.verdict("FAIL")
        self.assertEqual(["its remade sha256 is not the product the done marker lists"], rec["C-RERUN"]["failed"][p])

    def test_a_rerun_against_another_reference_fails(self):
        p = self.rerun_edit(lambda d: d["rows"][0].update(saved_sha256="0" * 64))
        rec = self.verdict("FAIL")
        self.assertEqual(["its saved sha256 is not the member's reference"], rec["C-RERUN"]["failed"][p])

    def test_a_failed_rerun_fails(self):
        p = self.rerun_edit(lambda d: d.update(**{"pass": False}))
        rec = self.verdict("FAIL")
        self.assertIn("not a passing ensemble-rerun/1", rec["C-RERUN"]["failed"][p][0])

    def test_a_rerun_of_another_product_fails(self):
        p = self.rerun_edit(lambda d: d["rows"][0].update(product="ll5d_g18_stat_7.npz"))
        rec = self.verdict("FAIL")
        self.assertIn("its row is 'll5d_g18_stat_7.npz'", rec["C-RERUN"]["failed"][p][0])

    def test_a_rerun_with_an_extra_member_fails(self):
        p = self.rerun_edit(lambda d: d["member_set"].update(extra=["x.npz"]))
        self.assertIn("missing or extra", self.verdict("FAIL")["C-RERUN"]["failed"][p][0])

    def test_a_rerun_of_two_products_fails(self):
        p = self.rerun_edit(lambda d: d.update(n_checked=2))
        self.assertIn("of one product", self.verdict("FAIL")["C-RERUN"]["failed"][p][0])

    def test_a_missing_rerun_result_fails_the_member(self):
        (self.f.pw / "main" / "task-1" / "rerun" / "ll5d_g18_stat_7.json").unlink()
        rec = self.verdict("FAIL")
        self.assertIn("ll5d_g18_stat_7.npz", rec["member_refused"])

    def test_a_symlinked_rerun_result_fails_the_member(self):
        p = self.f.pw / "main" / "task-1" / "rerun" / "ll5d_g18_stat_7.json"
        real = self.d / "r.json"
        shutil.move(p, real)
        os.symlink(real, p)
        rec = self.verdict("FAIL")
        self.assertIn("ll5d_g18_stat_7.npz", rec["member_refused"])

    def test_two_done_markers_in_one_attempt_fail_the_member(self):
        a = self.f.pw / "main" / "task-0" / "ll5d_g18_toy_all_1"
        done = next(a.glob("*.done"))
        shutil.copyfile(done, a / "RUN-again.done")
        rec = self.verdict("FAIL")
        self.assertIn("2 done markers", rec["member_refused"]["ll5d_g18_toy_all_1.npz"])

    def test_a_changed_product_fails_c_complete(self):
        a = self.f.pw / "main" / "task-2" / "ll5d_data_control_1" / "ll5d_data_control_1.npz"
        a.write_bytes(a.read_bytes() + b"x")
        rec = self.verdict("FAIL")
        self.assertEqual(1, rec["classes"]["extras"]["C-COMPLETE"]["n_failed"])

    def test_a_witness_on_its_members_node_fails_c_repeat(self):
        rec_path = self.f.pw / "repeat" / "task-1"
        rec = next((rec_path / "ll5d_g18_stat_7" / "ensemble-union").glob("RUN-*.json"))
        self.assertIsNotNone(rec)
        shutil.rmtree(rec_path / "ll5d_g18_stat_7")
        self.f.write_member(rec_path / "ll5d_g18_stat_7", "ll5d_g18_stat_7.npz", 3, "nid001001",
                            source=self.f.pw / "main" / "task-1" / "ll5d_g18_stat_7")
        out = self.verdict("FAIL")
        self.assertFalse(out["classes"]["null-roles"]["C-REPEAT"]["pass"])

    def test_a_side_file_with_another_code_set_fails_c_samecode(self):
        f = Fixture.__new__(Fixture)
        self.f.side_code = {**self.f.side_code, "ens_capture.py": "0" * 64}
        shutil.rmtree(self.f.pw / "main")
        shutil.rmtree(self.f.pw / "repeat")
        for k in range(self.f.n_tasks):
            self.f.write_task(k)
        rec = self.verdict("FAIL")
        self.assertEqual((True, False), (rec["C-SAMECODE"]["side_code_uniform"],
                                         rec["C-SAMECODE"]["shared_files_agree"]))
        del f

    def clean_inputs(self):
        b = {"driver_failed": {}, "rerun_failed": {}, "member_refused": {}, "witness_dropped": [], "n_witnesses": 1}
        rep = {"C-COMPLETE": {"pass": True, "n_missing": 0, "n_failed": 0},
               "C-REPEAT": {"pass": True, "witnesses": [{"member": "m"}]},
               "code_sha256": unit_codes()[0],
               "code_uniform": True, "members": {"m": {}}}
        code = unit_codes()[1]
        self.assertEqual("PASS", vl.verdict_of(b, {"toys": rep}, {"toys": 0}, code)[0])
        return b, rep, code

    def test_a_witness_count_other_than_the_repeat_records_fails(self):
        """Defence in depth behind the class verifier: a listed witness it neither passed nor failed is a FAIL."""
        b, rep, code = self.clean_inputs()
        rep["C-REPEAT"]["witnesses"] = []
        self.assertEqual("FAIL", vl.verdict_of(b, {"toys": rep}, {"toys": 0}, code)[0])

    def test_a_class_report_not_code_uniform_fails(self):
        """Defence in depth behind the class verifier's own C-SAMECODE (its code_error fails C-COMPLETE too)."""
        b, rep, code = self.clean_inputs()
        rep["code_uniform"] = False
        verdict, same = vl.verdict_of(b, {"toys": rep}, {"toys": 0}, code)
        self.assertEqual(("FAIL", False), (verdict, same["side_code_uniform"]))

    def test_a_launch_code_set_without_the_shared_floor_fails_c_samecode(self):
        code = {k: v for k, v in self.f.launch_code.items() if not k.endswith("ensemble_common.py")}
        for rel in ["preflight/preflight.json", "first/launch-run.json",
                    *[f"main/task-{k}/launch-run.json" for k in range(3)],
                    *[f"repeat/task-{k}/launch-run.json" for k in range(3)]]:
            self.f.edit(rel, lambda d: d.update(code=code))
        rec = self.verdict("FAIL")
        self.assertNotIn("ensemble_common.py", rec["C-SAMECODE"]["shared_files"])


class ReadOne(Base):
    """Each read-1 (ll5d-rerun read 1, 2026-12-11) finding fixed in the verifier, planted once."""

    # finding 1: the PW binding, symlinked parents, the Slurm ids
    def test_a_symlinked_task_directory_refuses(self):
        real = self.d / "elsewhere"
        shutil.move(self.f.pw / "main" / "task-1", real)
        (self.f.pw / "main" / "task-1").symlink_to(real)
        self.refused("main/task-1 is a symlink")

    def test_a_table_outside_the_pw_refuses(self):
        copy = self.d / "ll5d-launch.json"
        shutil.copyfile(self.f.pw / "tables" / "ll5d-launch.json", copy)
        self.f.edit("preflight/preflight.json", lambda d: d.update(table={**d["table"], "path": str(copy)}))
        self.refused("is not a path inside the PW")

    def test_a_table_path_climbing_out_of_the_pw_refuses(self):
        self.f.edit("preflight/preflight.json",
                    lambda d: d.update(table={**d["table"], "path": str(self.f.pw / "tables" / ".." / ".." / "x")}))
        self.refused("is not a path inside the PW")

    def test_a_dotdot_path_that_normalizes_inside_the_pw_refuses(self):
        """The walk checks the normalized path but the open would take the raw one: '..' after a symlinked directory
        lands outside, so any '..' refuses."""
        p = self.f.pw / "deploy" / ".." / "tables" / "ll5d-launch.json"
        self.f.edit("preflight/preflight.json", lambda d: d.update(table={**d["table"], "path": str(p)}))
        self.refused("is not a path inside the PW")

    def test_read_regular_refuses_a_symlink_leaf_without_a_pw(self):
        """The class reports are read with no PW walk: O_NOFOLLOW alone refuses a symlinked leaf."""
        link = self.d / "link.json"
        link.symlink_to(self.f.pw / "first" / "launch-run.json")
        with self.assertRaises(vl.Refused):
            vl.read_regular(link)

    def test_a_first_record_of_another_job_refuses(self):
        self.f.edit("first/launch-run.json", lambda d: d.update(slurm_job="63009999"))
        self.refused("is not first.jobid's 63000002")

    def test_a_main_record_of_another_array_refuses(self):
        self.f.edit("main/task-2/launch-run.json", lambda d: d.update(array_job="63009999"))
        self.refused("is not main.jobid's 63000003")

    def test_a_repeat_record_of_another_array_refuses(self):
        self.f.edit("repeat/task-0/launch-run.json", lambda d: d.update(array_job="63009999"))
        self.refused("the repeat array 63000004")

    def test_a_jobid_that_is_not_decimal_refuses(self):
        (self.f.pw / "main.jobid").write_text("63000003_1\n")
        self.refused("main.jobid holds '63000003_1', not a job id")

    def test_two_equal_jobids_refuse(self):
        (self.f.pw / "repeat.jobid").write_text(IDS["main"] + "\n")
        self.refused("three job ids are not distinct")

    def test_a_missing_jobid_refuses(self):
        (self.f.pw / "repeat.jobid").unlink()
        self.refused("repeat.jobid")

    # finding 4: a record that contradicts itself
    def test_a_main_record_missing_an_attempt_refuses(self):
        self.f.edit("main/task-1/launch-run.json",
                    lambda d: (d["attempts"].pop("ll5d_ar23_seed_T"), driver_pass_all(d)))
        self.refused("its attempts are not exactly its members")

    def test_an_attempt_naming_another_member_refuses(self):
        self.f.edit("main/task-1/launch-run.json",
                    lambda d: d["attempts"]["ll5d_ar23_seed_T"].update(member="ll5d_g18_stat_7"))
        self.refused("its attempts are not exactly its members")

    def test_pass_all_false_over_passing_attempts_refuses(self):
        self.f.edit("main/task-1/launch-run.json", lambda d: d.update(pass_all=False))
        self.refused("pass_all False contradicts its attempts")

    def test_a_repeat_whose_own_attempt_failed_refuses(self):
        self.f.edit("repeat/task-1/launch-run.json",
                    lambda d: d["attempts"]["ll5d_g18_stat_7"].update(verdict="STOP"))
        self.refused("is not a passing C-REPEAT of main task 1")

    def test_a_repeat_whose_c_repeat_names_another_member_refuses(self):
        self.f.edit("repeat/task-1/launch-run.json",
                    lambda d: d["c_repeat"].update(attempts={"ll5d_ar23_seed_T": {"jobs": ["a", "b"]}}))
        self.refused("is not a passing C-REPEAT of main task 1")

    # finding 5: no members at all is missing evidence, not a code failure
    def test_no_main_record_at_all_is_incomplete(self):
        for k in range(self.f.n_tasks):
            shutil.rmtree(self.f.pw / "main" / f"task-{k}")
            shutil.rmtree(self.f.pw / "repeat" / f"task-{k}")
        rec = self.verdict("INCOMPLETE")
        self.assertEqual(list(range(self.f.n_tasks)), rec["tasks_missing"])
        self.assertEqual(0, sum(rec["classes"][s]["C-COMPLETE"]["n_verified"] for s in vl.CLASSES))
        self.assertFalse(rec["C-SAMECODE"]["pass"])     # no side code: not passed, but not a FAIL either

    # finding 7: a FIFO cannot block the read
    def test_a_fifo_record_refuses_without_blocking(self):
        p = self.f.pw / "first" / "launch-run.json"
        p.unlink()
        os.mkfifo(p)

        class Hung(Exception):
            pass

        def hung(*_):
            raise Hung("the open blocked on the FIFO")
        old = signal.signal(signal.SIGALRM, hung)
        signal.alarm(20)
        try:
            self.refused("is not a regular file")
        except Hung as exc:
            self.fail(str(exc))
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)

    def test_a_c_repeat_row_that_did_not_pass_refuses(self):
        """ll5d read 2, finding 4: the witness's own c_repeat row must pass, not only c_repeat.pass."""
        for row in ({"jobs": ["63000101", "63000201"], "pass": False}, None, {"jobs": ["63000101", "63000201"]}):
            with self.subTest(row=row):
                self.f.edit("repeat/task-1/launch-run.json",
                            lambda d, row=row: d["c_repeat"]["attempts"].update(ll5d_g18_stat_7=row))
                self.refused("is not a passing C-REPEAT of main task 1")

    def test_a_c_repeat_with_an_extra_row_refuses(self):
        """c_repeat.attempts must be exactly the witness: a second (passing) row beside it refuses."""
        def add(d):
            row = d["c_repeat"]["attempts"]["ll5d_g18_stat_7"]
            d["c_repeat"]["attempts"]["ll5d_ar23_seed_T"] = dict(row)
        self.f.edit("repeat/task-1/launch-run.json", add)
        self.refused("is not a passing C-REPEAT of main task 1")

    def test_a_c_repeat_row_of_other_jobs_refuses(self):
        self.f.edit("repeat/task-1/launch-run.json",
                    lambda d: d["c_repeat"]["attempts"]["ll5d_g18_stat_7"].update(jobs=["63000101", "63000101"]))
        self.refused("is not a passing C-REPEAT of main task 1")

    def test_a_repeat_record_not_pass_all_refuses(self):
        self.f.edit("repeat/task-1/launch-run.json", lambda d: d.update(pass_all=False))
        self.refused("is not a passing C-REPEAT of main task 1")

    def test_a_repeat_record_with_an_extra_attempt_refuses(self):
        self.f.edit("repeat/task-1/launch-run.json",
                    lambda d: d["attempts"].update(ll5d_ar23_seed_T={**d["attempts"]["ll5d_g18_stat_7"],
                                                                     "member": "ll5d_ar23_seed_T"}))
        self.refused("is not a passing C-REPEAT of main task 1")

    # finding 2: an omission from either code set is a C-SAMECODE failure
    def test_a_side_code_set_without_a_required_file_fails(self):
        b = {"driver_failed": {}, "rerun_failed": {}, "member_refused": {}, "witness_dropped": [], "n_witnesses": 1}
        side, code = unit_codes()
        for f in vl.SIDE_REQUIRED:
            with self.subTest(f=f):
                rep = {"C-COMPLETE": {"pass": True, "n_missing": 0, "n_failed": 0},
                       "C-REPEAT": {"pass": True, "witnesses": [{"member": "m"}]},
                       "code_sha256": {k: v for k, v in side.items() if k != f}, "code_uniform": True,
                       "members": {"m": {}}}
                verdict, same = vl.verdict_of(b, {"toys": rep}, {"toys": 0}, code)
                self.assertEqual("FAIL", verdict)
                self.assertFalse(same["side_files_complete"] and same["shared_files_agree"])

    def test_a_launch_code_set_without_a_shared_file_fails(self):
        b = {"driver_failed": {}, "rerun_failed": {}, "member_refused": {}, "witness_dropped": [], "n_witnesses": 1}
        side, code = unit_codes()
        rep = {"C-COMPLETE": {"pass": True, "n_missing": 0, "n_failed": 0},
               "C-REPEAT": {"pass": True, "witnesses": [{"member": "m"}]},
               "code_sha256": side, "code_uniform": True, "members": {"m": {}}}
        for f in vl.SHARED_REQUIRED:
            with self.subTest(f=f):
                verdict, same = vl.verdict_of(b, {"toys": rep}, {"toys": 0},
                                              {k: v for k, v in code.items() if not k.endswith("/" + f)})
                self.assertEqual(("FAIL", False), (verdict, same["shared_files_agree"]))

    def test_zero_members_with_disagreeing_code_is_incomplete_not_fail(self):
        b = {"driver_failed": {}, "rerun_failed": {}, "member_refused": {}, "witness_dropped": [], "n_witnesses": 0}
        rep = {"C-COMPLETE": {"pass": False, "n_missing": 3, "n_failed": 0}, "C-REPEAT": {"pass": True, "witnesses": []},
               "code_sha256": {}, "code_uniform": False, "members": {}}
        self.assertEqual("INCOMPLETE", vl.verdict_of(b, {"toys": rep}, {"toys": 3}, unit_codes()[1])[0])

    def test_the_required_sets_are_the_drivers_and_the_wrappers(self):
        """SHARED_REQUIRED is exactly the driver's nd-unfolding/ensemble CODE_FILES, SIDE_REQUIRED exactly the keys the
        wrapper's code_digests writes, both pinned as literals too (ll5d read 2: a subset test let the lists shrink)."""
        # the files directly in nd-unfolding/ensemble/: the driver's fixval/ files (5f512095) are not side code
        launch = {p[len(vl.ENSEMBLE_DIR):] for p in rll.CODE_FILES
                  if p.startswith(vl.ENSEMBLE_DIR) and "/" not in p[len(vl.ENSEMBLE_DIR):]}
        self.assertEqual(launch, set(vl.SHARED_REQUIRED))
        self.assertEqual(set(self.f.side_code), set(vl.SIDE_REQUIRED))
        self.assertEqual(("ens_capture.py", "ensemble_common.py", "ensemble_data.py", "evw5d.py", "ess_capture.py",
                          "ens_ll5d_b.py"), vl.SIDE_REQUIRED)
        self.assertEqual(("ens_capture.py", "ensemble_common.py", "ensemble_data.py", "ens_ll5d_b.py"),
                         vl.SHARED_REQUIRED)


class InputTable(Base):
    """The release verifier's (B) branch (DIR-RULING-RELEASE-B-GAP-1218) through run(): the caller-pinned
    ensemble-class-inputs/1 table per class, and the bindings the real callee then makes on the members."""

    def rebuild(self):
        shutil.rmtree(self.f.pw / "main")
        shutil.rmtree(self.f.pw / "repeat")
        for k in range(self.f.n_tasks):
            self.f.write_task(k)

    def class_failed(self, slug):
        return json.loads((self.d / "out" / slug / "class-verify.json").read_text())["failed"]

    def test_each_class_gets_exactly_its_manifest_members_with_the_one_input_and_their_rerun(self):
        rec = self.verdict("PASS")
        for slug, klass in vl.CLASSES.items():
            d = self.d / "out" / slug
            raw = (d / vl.INPUTS_FILE).read_bytes()
            self.assertNotIn(b"\r", raw)
            lines = raw.decode().split("\n")
            self.assertEqual(["# ensemble-class-inputs/1", "member\tinput_npz_sha256\trerun"], lines[:2])
            self.assertEqual("", lines[-1])
            rows = [line.split("\t") for line in lines[2:-1]]
            with open(d / "class-manifest.tsv") as fh:
                manifest = [r["member"] for r in csv.DictReader((x for x in fh if not x.startswith("#")),
                                                               delimiter="\t")]
            self.assertEqual(manifest, [r[0] for r in rows])
            self.assertEqual(sorted(p for p, k in MEMBERS if k == klass), sorted(manifest))
            self.assertEqual({vl.INPUT_NPZ_SHA256}, {r[1] for r in rows})
            for member, _, rerun in rows:
                k = next(i for i, (p, _) in enumerate(MEMBERS) if p == member) // PER
                self.assertEqual(f"main/task-{k}/rerun/{member[:-4]}.json", rerun)
            self.assertEqual(fsha(d / vl.INPUTS_FILE), rec["classes"][slug]["inputs_sha256"])
            report = json.loads((d / "class-verify.json").read_text())
            self.assertEqual({"path": str(d / vl.INPUTS_FILE), "sha256": fsha(d / vl.INPUTS_FILE),
                              "rows": len(rows)}, report["input_table"])

    def test_the_input_digest_is_the_producers_and_the_committed_input_manifests(self):
        sys.path.insert(0, str(REPO / "nd-unfolding"))
        import s1_assemble
        import make_launch_tables as mlt
        self.assertEqual(s1_assemble.INPUT_NPZ_SHA256, vl.INPUT_NPZ_SHA256)
        self.assertEqual("inputs/of_inputs_5d.npz", mlt.WORLD_FILES[vl.NPZ_FLAG])
        man = json.loads((LAUNCH_PKG / "tables" / "new-inputs.json").read_text())
        hits = [r["sha256"] for r in man["inputs"] if r["name"].endswith("/" + mlt.WORLD_FILES[vl.NPZ_FLAG])]
        self.assertEqual([vl.INPUT_NPZ_SHA256], hits)

    def test_the_rerun_schemas_are_the_release_verifiers(self):
        self.assertEqual(self.f.verifier().RERUN_SCHEMAS, vl.RERUN_SCHEMAS)
        self.assertEqual(self.f.verifier().INPUTS_SCHEMA, "ensemble-class-inputs/1")

    def test_a_table_whose_npz_is_receipted_at_another_digest_refuses(self):
        self.f.write_table_plan(table_extra={"reads_receipted": {"/stage/inputs/of_inputs_5d.npz": {"sha256": "0" * 64}}})
        self.f.edit("preflight/preflight.json", lambda d: d.update(table=self.f.table_ref))
        self.refused("is receipted at '" + "0" * 64 + "', not the LL5D input " + vl.INPUT_NPZ_SHA256)

    def test_a_table_with_no_world_npz_refuses(self):
        self.f.write_table_plan(table_extra={"world": {"files": {}}})
        self.f.edit("preflight/preflight.json", lambda d: d.update(table=self.f.table_ref))
        self.refused("the table's --npz None is receipted at None")

    def test_a_side_file_with_another_input_digest_fails_its_member(self):
        self.f.input_npz = "a" * 64
        self.rebuild()
        self.verdict("FAIL")
        for slug in vl.CLASSES:
            failed = self.class_failed(slug)
            self.assertTrue(failed)
            self.assertTrue(all("input_npz_sha256" in why for why in failed.values()), failed)

    def test_a_run_record_of_another_definition_fails_its_member(self):
        self.f.definition = "139"
        self.rebuild()
        self.verdict("FAIL")
        self.assertTrue(all("definition '139'" in why for why in self.class_failed("toys").values()))

    def test_a_run_record_of_another_class_fails_its_member(self):
        self.f.members = [(p, "LL5D extras" if k == "LL5D toys" else k) for p, k in MEMBERS]
        self.rebuild()
        self.f.members = MEMBERS
        self.verdict("FAIL")
        self.assertTrue(all("class 'LL5D extras'" in why for why in self.class_failed("toys").values()))

    def test_the_ll5d_checkers_schemas_pass(self):
        for k, schema in ((0, "ensemble-fixval/1"), (1, "ensemble-cbind/1")):
            for p, _ in MEMBERS[k * PER:(k + 1) * PER]:
                self.f.edit(f"main/task-{k}/rerun/{p[:-4]}.json", lambda d, s=schema: d.update(schema=s))
        rec = self.verdict("PASS")
        self.assertEqual(8, rec["C-RERUN"]["n_checked"])

    def test_the_ll5d_run_modes_pass_and_bind_their_rerun(self):
        """The modes the LL5D rerun set's wrappers record (fixval_core.MODE, ens_ll5d_cbind.MODE), each with its
        checker's schema: PASS; and the release verifier's (c) reads the rerun at the input table's path, so a wrong
        saved sha256 there FAILS the member in the class report as well as here."""
        for mode, schema in (("fix-validation", "ensemble-fixval/1"), ("cbind-code-delta", "ensemble-cbind/1")):
            with self.subTest(mode=mode):
                self.f.mode = mode
                self.rebuild()
                for k in range(self.f.n_tasks):
                    for p, _ in MEMBERS[k * PER:(k + 1) * PER]:
                        self.f.edit(f"main/task-{k}/rerun/{p[:-4]}.json", lambda d, s=schema: d.update(schema=s))
                out = self.d / f"out-{mode}"
                rc, rec, msg = self.f.run(out=out)
                self.assertEqual((0, "PASS"), (rc, rec and rec["verdict"]), msg)

    def test_an_unknown_run_mode_fails_its_member(self):
        self.f.mode = "some-other-mode"
        self.rebuild()
        self.verdict("FAIL")
        self.assertTrue(all("some-other-mode" in why for why in self.class_failed("toys").values()),
                        self.class_failed("toys"))

    def test_a_rerun_of_another_schema_fails(self):
        p = MEMBERS[0][0]
        self.f.edit(f"main/task-0/rerun/{p[:-4]}.json", lambda d: d.update(schema="ensemble-other/1"))
        rec = self.verdict("FAIL")
        self.assertEqual(["not a passing ensemble-rerun/1/ensemble-fixval/1/ensemble-cbind/1 of one product"],
                         rec["C-RERUN"]["failed"][p])

    def test_a_rerun_whose_n_checked_is_true_fails(self):
        p = MEMBERS[0][0]
        self.f.edit(f"main/task-0/rerun/{p[:-4]}.json", lambda d: d.update(n_checked=True))
        rec = self.verdict("FAIL")
        self.assertIn(p, rec["C-RERUN"]["failed"])

    def test_a_subdirectory_file_never_stands_in_for_the_top_level_one(self):
        """verdict_of compares the side code with the launch code on the files directly in nd-unfolding/ensemble/: a
        fixval/ file of the same name (after it, so a by-name map would keep it) is not compared."""
        side, launch = unit_codes()
        launch = {**launch, "nd-unfolding/ensemble/fixval/ens_capture.py": "0" * 64}
        b = {"driver_failed": {}, "rerun_failed": {}, "member_refused": {}, "witness_dropped": [], "n_witnesses": 0}
        rep = {"C-COMPLETE": {"pass": True, "n_missing": 0, "n_failed": 0}, "C-REPEAT": {"pass": True, "witnesses": []},
               "code_sha256": side, "code_uniform": True, "members": {"m": {}}}
        verdict, same = vl.verdict_of(b, {"toys": rep}, {"toys": 0}, launch)
        self.assertEqual(("PASS", True), (verdict, same["shared_files_agree"]))
        self.assertEqual(sorted(vl.SHARED_REQUIRED), same["shared_files"])


if __name__ == "__main__":
    unittest.main()
