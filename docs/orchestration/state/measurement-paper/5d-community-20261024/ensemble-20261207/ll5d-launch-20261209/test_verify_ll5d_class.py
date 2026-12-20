"""verify_ll5d_class.py end to end: a fake RS5 production PW, fetched by the REAL ll5d_fetch.sh (as the Fetch tests
run it), read by the verifier, whose verdict the REAL run_ll5d_launch.validation_gate accepts, purge check included,
against the same PW. Then each failure the verifier must name, and each input it must refuse.

    python3 -B test_verify_ll5d_class.py
"""
import contextlib
import hashlib
import io
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_ll5d_launch as rl  # noqa: E402
import verify_ll5d_class as vc  # noqa: E402
from test_ll5d_scripts import FIND_SHIM, fake_bin  # noqa: E402

# the code digest map also names the three files set new's argv check re-derives with, at their bytes here (the
# director, 12-19 (a): the verifier's derivation code must be the code that ran)
DERIVE = {f"{rl.PKG}/run_ll5d_launch.py": HERE / "run_ll5d_launch.py", f"{rl.PKG}/make_launch_tables.py": HERE / "make_launch_tables.py",
          rl.CODE_FILES[-1]: HERE.parent / "pilot-20261208" / "run_pilot.py"}
CODE = {"nd-unfolding/x.py": "d" * 64, **{k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in DERIVE.items()}}
CBIND_OK = "c" * 64                  # the fixture plan's one cbind_allow digest (ruling (B))
FIXV = {"member": "v1", "done": {"path": "/ps/val/main/task-2/v1/RUN-x.done", "sha256": "7" * 64},
        "fixval": {"path": "/ps/val/main/task-2/rerun/v1.json", "sha256": "8" * 64}}
PLAN_DOC = {"schema": "ensemble-ll5d-plan/1", "cbind_allow": [{"sha256": CBIND_OK, "pr": 1, "merge_commit": "f" * 40,
                                                               "read": {"path": "r.txt", "sha256": "0" * 64}}],
            # the plan's EMBEDDED copy is deliberately stale: the driver passes validation_gate's return (the
            # preflight's gates), so every set-new PASS here also shows the verifier ignores this copy (read 1, BLOCKER 1)
            "gates": {"validation_pass": {"path": "v.json", "sha256": "0" * 64,
                                          "fix_validation": {**FIXV, "done": {**FIXV["done"], "sha256": "a" * 64}}}}}
CENSUS_SHA = "e" * 64                # set new's first-step directory census (first/launch-run.json "first")
PY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"     # sbatch_ll5d.sh's PY (asserted in setUp)
PW_NAME = "ensemble-ll5d-validation-20261213T000000Z"
ARRAY = {"main": "102", "repeat": "103"}            # the arrays' job ids (main.jobid, repeat.jobid)
# GNU stat where it is GNU (Linux, NERSC); the BSD spelling on macOS
STAT = ('if /usr/bin/stat --version >/dev/null 2>&1; then exec /usr/bin/stat "$@"; fi\n'
        '[ "$1" = -c ] && [ "$2" = %s ] && exec /usr/bin/stat -f %z "$3"\n'
        '[ "$1" = -c ] && [ "$2" = %h ] && exec /usr/bin/stat -f %l "$3"; exit 1')


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jbytes(doc) -> bytes:
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


class Verify(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="ll5d-class-")).resolve()
        self.scratch = self.t / "ps"
        self.pw = self.scratch / PW_NAME
        self.members = [{"name": f"v{k}", "set": "validation", "product": p, "route": r}
                        for k, (p, r) in enumerate(sorted(rl.mlt.VALIDATION_SET.items()))]
        # set rerun has three members (one per task): the --supplement tests replace one or two of its tasks
        others = [{"name": f"r{k}", "set": "rerun", "product": f"ll5d_ar23_stat_{2 + 6 * k}.npz", "route": "fixval"}
                  for k in range(3)]
        self.news = [{"name": f"n{k}", "set": "new", "product": f"ll5d_g18_stat_{51 + k}.npz", "route": "refree",
                      "stat_reference": "n0"} for k in range(3)]
        # what step_cmd and writer_argv read for set new (DIR-RULING-LL5D-ARGV-1219's argv check)
        self.table = {"schema": "ensemble-ll5d-launch/1", "producer_commit": "p" * 40,
                      "members": [*self.members, *others, *self.news],
                      "new_set": {"validation_product": "ll5d_ar23_stat_1.npz",
                                  "inputs": {"path": "pkg/tables/new-inputs.json", "sha256": "2" * 64},
                                  "roster": {"path": "pkg/tables/new-roster.tsv", "sha256": "3" * 64}},
                      "cv": {"path": "/ps/stage/bank/cv.npz", "sha256": "1" * 64},
                      "world": {"files": {"--npz": "/ps/stage/i.npz", "--bkg": "/ps/stage/b.npz",
                                          "--flux-constraint": "/ps/stage/fc.txt", "--flux-table": "/ps/stage/ft.npz"},
                                "bank": "/ps/stage/bank", "detector_dir": "/ps/stage/det", "pins": "pkg/pins.json",
                                "prep": "/ps/stage/prep", "manifest": "pkg/inputs-sha256.txt",
                                "expect_flux_table_sha256": "4" * 64, "threads": 32},
                      "pins_pair": {"new": "5" * 64}, "manifest_new_sha256": "6" * 64}
        self.traw = json.dumps(self.table).encode()
        (self.t / "table.json").write_bytes(self.traw)
        self.praw = jbytes(PLAN_DOC)
        (self.t / "plan.json").write_bytes(self.praw)
        self.PLAN = {"path": "plan.json", "sha256": sha(self.praw)}
        self.assertTrue(any(m["route"] == "cbind" for m in self.members))      # the set exercises the cbind check
        src = (HERE / "ll5d_fetch.sh").read_text()
        for old, new in (("PS=/pscratch/sd/j/josephrb\n", f"PS={self.scratch}\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={sys.executable}")):
            self.assertEqual(src.count(old), 1)
            src = src.replace(old, new)
        (self.t / "fetch.sh").write_text(src)
        (self.t / "find.py").write_text(FIND_SHIM)
        fake_bin(self.t, "find", f'exec {sys.executable} {self.t}/find.py "$@"')
        fake_bin(self.t, "stat", STAT)
        fake_bin(self.t, "sacct", f'cat {self.t}/sacct.txt')
        fake_bin(self.t, "hostname", "echo login01")
        self.assertEqual((HERE / "sbatch_ll5d.sh").read_text().count(f"\nPY={PY} "), 1)
        self.argv_edit = None                # set new: edit(role, k, name, argv) -> the argv a row records
        self.census_sha, self.fixv = CENSUS_SHA, FIXV      # the PW being written's census and effective fix validation

    def tearDown(self):
        shutil.rmtree(self.t)

    # ------------------------------------------------------------------------------------------------ the fixture
    which = "validation"
    array = ARRAY

    def record(self, role, k, name, **kw):
        row = {"rc": 0, "verdict": "PASS", "checks": {"pass": True, "rerun": {"pass": True, "n_checked": 1}}}
        if next(m for m in self.table["members"] if m["name"] == name)["route"] == "cbind":
            row["cbind_sha256"] = CBIND_OK
            row["checks"]["cbind_sha256"] = True
        if self.which == "new":
            row["checks"] = {"pass": True, "pins_sha256": True}
            row["member"] = name
            argv = self.launched(role, k, name)
            row["argv"] = self.argv_edit(role, k, name, argv) if self.argv_edit else argv
        job, node = (f"20{k}", f"nidA{k}") if role == "main" else (f"30{k}", f"nidB{k}")
        rec = {"schema": "ensemble-ll5d-run/1", "pass": role, "set": self.which, "task": k, "pass_all": True,
               "table": {"path": "tables/ll5d-launch.json", "sha256": sha(self.traw)}, "plan": self.PLAN,
               "producer_commit": "p" * 40, "code": CODE, "members": [name], "attempts": {name: row},
               "slurm_job": job, "node": node, "array_job": self.array[role]}
        if role == "repeat":
            rec["c_repeat"] = {"pass": True, "attempts": {name: {"pass": True, "jobs": [f"20{k}", job],
                                                                 "nodes": [f"nidA{k}", node]}}}
        for key, edit in kw.items():
            edit(rec)
        return rec

    def launched(self, role, k, name, pw=None):
        """The argv the REAL driver launches a set-new member with in ``pw`` (default: the PW being written): its own
        step_cmd and run_pilot.launch, with Popen stubbed; the inputs as sbatch_ll5d.sh and main_pass give them."""
        pw = pw or self.pw
        m = next(x for x in self.table["members"] if x["name"] == name)
        root, w = pw / role / f"task-{k}", pw / "deploy" / "wrapper"
        cmd = rl.step_cmd(self.table, w, pw / "deploy" / f"producer-{'p' * 40}", pw / "refs", m, root / name,
                          root / "stat-reference" / f"{m['stat_reference']}.json",
                          free={"census": {"path": str(pw / "first" / rl.CENSUS), "sha256": self.census_sha},
                                "validation": self.fixv})
        log = Path(tempfile.mkdtemp(dir=self.t, prefix="launch-")) / name
        with mock.patch.object(rl.rp.subprocess, "Popen"):
            _, argv, fhs = rl.launch(cmd, log, rl.SRUN, PY, name)
        for fh in fhs:
            fh.close()
        return argv

    def write_pw(self, edit=None, tasks=None):
        """The PW as the launcher leaves it; ``edit(files)`` changes {rel: doc or bytes or None (absent)} first.
        ``tasks``: only these tasks' main and repeat files (a login ``tasks=`` submit's PW)."""
        tref = {"path": "tables/ll5d-launch.json", "sha256": sha(self.traw)}
        members = [m for m in self.table["members"] if m["set"] == self.which]
        ran = range(len(members)) if tasks is None else tasks
        first_id = self.array.get("first", "101")
        files = {"preflight/preflight.json": {"schema": "ensemble-ll5d-run/1", "pass": "preflight", "set": self.which,
                                              "plan": self.PLAN, "pass_all": True, "table": tref, "code": CODE,
                                              "producer_commit": "p" * 40,
                                              "plan_summary": {"n_tasks": len(members), "members_per_task": 1,
                                                               "n_members": len(members)},
                                              **({"gates": {"validation_pass": {"pass": True, "fix_validation": self.fixv}}}
                                                 if self.which == "new" else {})},
                 "first/launch-run.json": {"schema": "ensemble-ll5d-run/1", "pass": "first", "set": self.which,
                                           "plan": self.PLAN, "pass_all": True, "table": tref, "code": CODE,
                                           "producer_commit": "p" * 40, "slurm_job": first_id,
                                           **({"first": {"dir_census": {"pass": True, "sha256": self.census_sha,
                                                                        "path": f"{self.pw}/first/dir-census.json"}}}
                                              if self.which == "new" else {})},
                 "main.jobid": f"{self.array['main']}\n".encode(), "repeat.jobid": f"{self.array['repeat']}\n".encode(),
                 "first.jobid": f"{first_id}\n".encode()}
        files[f"logs/env-first-{first_id}.log"] = b"setup ok\n"
        for k, m in enumerate(members):
            if k not in ran:
                continue
            for role in ("main", "repeat"):
                files[f"{role}/task-{k}/launch-run.json"] = self.record(role, k, m["name"])
                files[f"logs/env-{role}-{files[f'{role}/task-{k}/launch-run.json']['slurm_job']}.log"] = b"setup ok\n"
                product = f"{role}-{m['name']}".encode()
                files[f"{role}/task-{k}/{m['name']}/{m['product']}"] = product
                # each member's done marker (ens_capture.finish_run: <out>/<record stem>.done)
                files[f"{role}/task-{k}/{m['name']}/RUN-x-{role}-{m['name']}.done"] = f"done-{role}-{m['name']}".encode()
                if self.which == "new":
                    continue
                files[f"{role}/task-{k}/rerun/{m['name']}.json"] = {
                    "pass": True, "n_checked": 1, "member_set": {"missing": [], "extra": []},
                    "rows": [{"product": m["product"], "pass": True, "remade_sha256": sha(product),
                              "saved_sha256": "5" * 64}]}
        self.sacct = {f"{self.array[r]}_{k}": ("COMPLETED", "0:0") for r in ("main", "repeat") for k in ran}
        self.sacct[first_id] = ("COMPLETED", "0:0")
        roles = {self.array["main"]: "main", self.array["repeat"]: "repeat", first_id: "first"}
        if edit:
            edit(files)
        (self.t / "sacct.txt").write_text(
            "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES\n"
            + "".join(f"{j}|{v[2] if len(v) > 2 else 'ensll5d_' + self.which + '_' + roles.get(re.split('[_.]', j)[0], 'x')}"
                      f"|{v[0]}|{v[1]}|2026-12-13T00:00:00|2026-12-13T00:10:00|600|nid1||node=1\n"
                      for j, v in self.sacct.items()))
        for rel, doc in files.items():
            if doc is None:
                continue
            p = self.pw / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(doc if isinstance(doc, bytes) else jbytes(doc))
        (self.pw / "logs").mkdir(exist_ok=True)

    def fetch(self) -> Path:
        e = dict(os.environ, PATH=f"{self.t}/bin:/usr/bin:/bin:/sbin")
        r = subprocess.run(["bash", str(self.t / "fetch.sh"), "fetch", self.pw.name], capture_output=True, env=e,
                           timeout=60)
        out = self.t / "s.out"
        out.write_bytes(r.stdout)
        return out

    def verify(self, out=None, which="validation", fetch_spec=None, table_spec=None, plan_spec=None, extra=()):
        out = out or self.fetch()
        v = self.t / "verdict.json"
        if v.exists():
            v.unlink()
        argv = ["--set", which, "--fetch", fetch_spec or f"{out}:{sha(out.read_bytes())}",
                "--table", table_spec or f"{self.t / 'table.json'}:{sha(self.traw)}",
                "--plan", plan_spec or f"{self.t / 'plan.json'}:{sha(self.praw)}", "--out", str(v), *extra]
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = vc.main(argv)
        return rc, (json.loads(v.read_text()) if v.exists() else None), so.getvalue() + se.getvalue()

    def gate(self, scratch=None):
        raw = (self.t / "verdict.json").read_bytes()
        # KNOWN_ISSUES 121: the plan carries its own copy of the verdict's fix_validation; the gate compares them
        fv = json.loads(raw).get("fix_validation") or {}
        copy = {k: {"path": fv[k]["path"], "sha256": fv[k]["sha256"]} for k in ("done", "fixval") if k in fv}
        with mock.patch.object(rl, "code_digests", lambda w: CODE):
            return rl.validation_gate({"path": "verdict.json", "sha256": sha(raw), "fix_validation": copy},
                                      self.t, self.table,
                                      {"sha256": sha(self.traw)}, scratch=scratch)

    # ------------------------------------------------------------------------------------------------ the tests
    def test_a_passing_pw_gives_a_pass_the_launchers_gate_accepts_with_the_purge_check(self):
        self.write_pw()
        rc, v, out = self.verify()
        self.assertEqual(rc, 0, out)
        self.assertEqual((v["verdict"], v["failed"], v["set"]), ("PASS", [], "validation"))
        self.assertEqual(sorted(v["products"]), [m["name"] for m in self.members])
        self.assertEqual(len(v["records"]), 10)
        g = self.gate(scratch=self.scratch)
        self.assertTrue(g["pass"] and g["purge_checked"])
        # set new's C-SAMECODE references: stat-1's (v2, task 2) MAIN done marker and fixval-check record, real bytes
        fv = v["fix_validation"]
        self.assertEqual(fv["member"], "v2")
        self.assertEqual(Path(fv["done"]["path"]).read_bytes(), b"done-main-v2")
        self.assertEqual(fv["fixval"]["path"], f"{self.pw}/main/task-2/rerun/v2.json")
        self.assertEqual(g["fix_validation"], {k: {"path": fv[k]["path"], "sha256": fv[k]["sha256"]}
                                               for k in ("done", "fixval")})
        for k in ("done", "fixval"):
            self.assertEqual(sha(Path(fv[k]["path"]).read_bytes()), fv[k]["sha256"])
        # the products named are the MAIN products, with their real sha256
        for m in self.members:
            p = Path(v["products"][m["name"]]["path"])
            self.assertEqual(p.read_bytes(), f"main-{m['name']}".encode())
        # and a purge after the verdict is caught by the gate at submit
        Path(v["products"]["v0"]["path"]).unlink()
        with self.assertRaisesRegex(rl.Refused, "purge gate"):
            self.gate(scratch=self.scratch)

    def test_each_failure_is_named(self):
        def att(rel, name, **kw):
            return lambda f: f[rel]["attempts"][name].update(kw)
        cases = {
            "a member's verdict": (att("main/task-2/launch-run.json", "v2", verdict="STOP"), "v2 is not rc 0, PASS"),
            "a member's rc": (att("main/task-0/launch-run.json", "v0", rc=3), "v0 is not rc 0, PASS"),
            "fixval-check checked none": (lambda f: f["main/task-1/launch-run.json"]["attempts"]["v1"]["checks"]["rerun"]
                                          .update(n_checked=0), "v1 is not rc 0"),
            "C-REPEAT": (lambda f: f["repeat/task-3/launch-run.json"]["c_repeat"].update({"pass": False}),
                         "repeat/task-3/launch-run.json: C-REPEAT of ['v3'] did not pass"),
            "a repeat absent": (lambda f: f.update({"repeat/task-4/launch-run.json": None}),
                                "repeat/task-4/launch-run.json: no verified block"),
            "another table": (lambda f: f["main/task-0/launch-run.json"]["table"].update(sha256="0" * 64),
                              "main/task-0/launch-run.json: not a PASS main record"),
            "another producer": (lambda f: f["repeat/task-0/launch-run.json"].update(producer_commit="q" * 40),
                                 "repeat/task-0/launch-run.json: not a PASS repeat record"),
            "another plan": (lambda f: f["main/task-1/launch-run.json"].update(plan={"path": "x", "sha256": "1" * 64}),
                             "main/task-1/launch-run.json: not a PASS"),
            "two code maps": (lambda f: f["repeat/task-2/launch-run.json"].update(code={"nd-unfolding/x.py": "0" * 64}),
                              "ONE code digest map"),
            "a task's members": (lambda f: f["main/task-3/launch-run.json"].update(members=["v4"]), "members ['v4']"),
            "a product absent": (lambda f: f.update({f"main/task-0/v0/{self.members[0]['product']}": None}),
                                 "not in the fetch's MANIFEST"),
            "preflight not PASS": (lambda f: f["preflight/preflight.json"].update(pass_all=False),
                                   "preflight/preflight.json is not a PASS"),
            "two members a task": (lambda f: f["preflight/preflight.json"]["plan_summary"].update(members_per_task=5,
                                                                                                n_tasks=1),
                                   "one member per task"),
            "a witness row failed (aggregate says pass)": (lambda f: f["repeat/task-1/launch-run.json"]["c_repeat"]["attempts"]["v1"]
                                                          .update({"pass": False}), "C-REPEAT of ['v1'] did not pass"),
            "the witness on the same node": (lambda f: f["repeat/task-2/launch-run.json"].update(node="nidA2"),
                                             "C-REPEAT of ['v2'] did not pass"),
            "the witness row's jobs equal": (lambda f: f["repeat/task-0/launch-run.json"]["c_repeat"]["attempts"]["v0"]
                                             .update(jobs=["200", "200"]), "C-REPEAT of ['v0'] did not pass"),
            "a checker output failed": (lambda f: f["main/task-3/rerun/v3.json"].update({"pass": False}),
                                        "main/task-3/rerun/v3.json: not a verified PASS"),
            "a checker output absent": (lambda f: f.update({"repeat/task-4/rerun/v4.json": None}),
                                        "repeat/task-4/rerun/v4.json: not a verified PASS"),
            "the product replaced after its check": (lambda f: f.update({f"main/task-0/v0/{self.members[0]['product']}": b"swapped"}),
                                                     "main/task-0/rerun/v0.json: not a verified PASS"),
            "a Slurm task failed": (lambda f: self.sacct.update({"102_3": ("FAILED", "1:0")}),
                                    "its Slurm task 102_3 is not COMPLETED 0:0"),
            "the first record on another table": (lambda f: f["first/launch-run.json"]["table"].update(sha256="0" * 64),
                                                  "first/launch-run.json is not a PASS first record"),
            "a task never read": (lambda f: f["preflight/preflight.json"]["plan_summary"].update(n_tasks=4),
                                  "every member of the set exactly once"),
            "first not PASS": (lambda f: f["first/launch-run.json"].update(pass_all=False), "first/launch-run.json"),
            "stat-1's done marker absent": (lambda f: f.update({"main/task-2/v2/RUN-x-main-v2.done": None}),
                                            "main/task-2/v2/: 0 done markers"),
            "two done markers": (lambda f: f.update({"main/task-2/v2/RUN-y.done": b"other"}),
                                 "main/task-2/v2/: 2 done markers"),
            "stat-1's fixval record absent": (lambda f: f.update({"main/task-2/rerun/v2.json": None}),
                                              "main/task-2/rerun/v2.json: not in the fetch's MANIFEST with a sha256"),
            # ruling (B): each cbind member's ens_ll5d_cbind.py digest is a plan cbind_allow row, its check passed
            "a cbind digest not allowed": (att("main/task-0/launch-run.json", "v0", cbind_sha256="d" * 64),
                                           f"v0 ran ens_ll5d_cbind.py {'d' * 64}, not a plan cbind_allow digest"),
            "a repeat's cbind digest absent": (lambda f: f["repeat/task-1/launch-run.json"]["attempts"]["v1"]
                                               .pop("cbind_sha256"), "v1 ran ens_ll5d_cbind.py None"),
            "a cbind digest check failed": (lambda f: f["main/task-1/launch-run.json"]["attempts"]["v1"]["checks"]
                                            .update(cbind_sha256=False), "v1 ran ens_ll5d_cbind.py"),
            "the run on another plan than --plan": (lambda f: [f[r].update(plan={"path": "plan.json", "sha256": "1" * 64})
                                                              for r in f if r.endswith(".json") and isinstance(f[r], dict)
                                                              and "plan" in f[r]],
                                                    "is not --plan"),
        }
        for what, (edit, msg) in cases.items():
            with self.subTest(what):
                shutil.rmtree(self.pw, ignore_errors=True)
                self.write_pw(edit)
                rc, v, out = self.verify()
                self.assertEqual(rc, 1, out)
                self.assertEqual(v["verdict"], "FAIL")
                self.assertTrue(any(msg in f for f in v["failed"]), (msg, v["failed"]))
                with self.assertRaises(rl.Refused):
                    self.gate()

    def test_a_plan_that_does_not_rehash_or_is_not_a_plan_refuses(self):
        self.write_pw()
        out = self.fetch()
        rc, v, msg = self.verify(out, plan_spec=f"{self.t / 'plan.json'}:{'0' * 64}")
        self.assertEqual((rc, v), (2, None), msg)
        (self.t / "other.json").write_bytes(jbytes({"schema": "x"}))
        rc, v, msg = self.verify(out, plan_spec=f"{self.t / 'other.json'}:{sha(jbytes({'schema': 'x'}))}")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("--plan: schema", msg)

    def test_set_new_is_verified_by_its_pins_check(self):
        """Set new (no saved product, no reference check): PASS needs each member's pins check, and its verdict names
        no products, records or fix validation."""
        self.which = "new"
        self.pw = self.scratch / "ensemble-ll5d-new-20261214T000000Z"
        self.write_pw()
        rc, v, out = self.verify(which="new")
        self.assertEqual((rc, v["verdict"], v["failed"]), (0, "PASS", []), out)
        self.assertNotIn("fix_validation", v)
        for what, edit in (("a pins check failed", lambda f: f["main/task-1/launch-run.json"]["attempts"]["n1"]["checks"]
                            .update(pins_sha256=False)),
                           ("a member's rc", lambda f: f["main/task-0/launch-run.json"]["attempts"]["n0"].update(rc=3)),
                           ("a reference check where none belongs", lambda f: f["main/task-0/launch-run.json"]["attempts"]
                            ["n0"]["checks"].update(rerun={"pass": True, "n_checked": 1}))):
            with self.subTest(what):
                shutil.rmtree(self.pw, ignore_errors=True)
                self.write_pw(edit)
                rc, v, out = self.verify(which="new")
                self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
                self.assertTrue(any("is not rc 0, PASS, with its pins check PASS" in f for f in v["failed"]), v["failed"])

    # ---------------------------------------------------- set new's argv check (DIR-RULING-LL5D-ARGV-1219)
    def new_pw(self, name="ensemble-ll5d-new-20261214T000000Z"):
        self.which = "new"
        self.pw = self.scratch / name
        self.PLAN = {"path": f"{self.pw}/deploy/wrapper/plan.json", "sha256": sha(self.praw)}

    @staticmethod
    def swap(argv, flag, value):
        out = list(argv)
        out[out.index(flag) + 1] = value
        return out

    def test_set_new_passes_only_when_every_row_ran_the_argv_the_driver_builds(self):
        """RED cases: a row whose argv names another definition, seed, item, member, route, PW, role, interpreter or
        step launcher FAILS by name; so does a row naming another member, or with no argv at all."""
        self.new_pw()
        self.write_pw()
        rc, v, out = self.verify(which="new")
        self.assertEqual((rc, v["verdict"], v["failed"]), (0, "PASS", []), out)
        other_pw = self.scratch / "ensemble-ll5d-new-20261215T000000Z"
        cases = {
            "another definition": lambda r, k, n, a: self.swap(a, "--definition", "139"),
            "another seed/item": lambda r, k, n, a: self.swap(a, "--items", "99"),
            "another truth": lambda r, k, n, a: self.swap(a, "--truth", "ar23"),
            "another member's argv": lambda r, k, n, a: self.launched(r, k, "n2") if n == "n1" else a,
            "not reference-free (another class route)": lambda r, k, n, a: [x for x in a if x != "--reference-free"],
            "another roster": lambda r, k, n, a: self.swap(a, "--expect-roster-sha256", "9" * 64),
            "another census": lambda r, k, n, a: self.swap(a, "--expect-dir-census-sha256", "9" * 64),
            "another fix validation": lambda r, k, n, a: self.swap(a, "--expect-validation-sha256", "9" * 64),
            "another PW": lambda r, k, n, a: self.launched(r, k, n, pw=other_pw),
            "the other role's directory": lambda r, k, n, a: [x.replace("/repeat/", "/main/") for x in a],
            "another interpreter": lambda r, k, n, a: [("/usr/bin/python3" if x == PY else x) for x in a],
            "a launcher without --gres=none": lambda r, k, n, a: [x for x in a if x != "--gres=none"],
            "a dry run": lambda r, k, n, a: self.swap(a, "--dry-run", "1"),
            "no argv": lambda r, k, n, a: None,
            "argv not a list": lambda r, k, n, a: " ".join(a),
        }
        for what, change in cases.items():
            with self.subTest(what):
                shutil.rmtree(self.pw, ignore_errors=True)
                target = ("repeat", 1, "n1")
                self.argv_edit = lambda r, k, n, a: change(r, k, n, a) if (r, k, n) == target else a
                self.write_pw()
                self.argv_edit = None
                rc, v, out = self.verify(which="new")
                self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
                self.assertEqual([f for f in v["failed"] if "did not run the argv" in f],
                                 ["repeat/task-1/launch-run.json: n1 did not run the argv the driver's step_cmd builds "
                                  "from its table row, the plan and this PW (another definition, class, seed, item, "
                                  "input, PW or interpreter)"], v["failed"])
        with self.subTest("a row naming another member"):
            shutil.rmtree(self.pw, ignore_errors=True)
            self.write_pw(lambda f: f["main/task-2/launch-run.json"]["attempts"]["n2"].update(member="n1"))
            rc, v, out = self.verify(which="new")
            self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
            self.assertTrue(any(f.startswith("main/task-2/launch-run.json: n2 did not run the argv") for f in v["failed"]),
                            v["failed"])

    def test_set_new_needs_the_first_records_census_and_the_plans_fix_validation(self):
        self.new_pw()
        for what, edit, msg in (
                ("no census", lambda f: f["first/launch-run.json"].pop("first"), "holds no passing directory census"),
                ("a failed census", lambda f: f["first/launch-run.json"]["first"]["dir_census"].update({"pass": False}),
                 "holds no passing directory census"),
                ("a census elsewhere", lambda f: f["first/launch-run.json"]["first"]["dir_census"].update(path="/x/dir-census.json"),
                 "holds no passing directory census")):
            with self.subTest(what):
                shutil.rmtree(self.pw, ignore_errors=True)
                self.write_pw(edit)
                rc, v, out = self.verify(which="new")
                self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
                self.assertTrue(any(f.startswith("set new's argv check: ") and msg in f for f in v["failed"]), v["failed"])
                self.assertEqual(sum("did not run the argv" in f for f in v["failed"]), 6, v["failed"])
        with self.subTest("a preflight whose gates name no fix validation"):
            shutil.rmtree(self.pw, ignore_errors=True)
            self.write_pw(lambda f: f["preflight/preflight.json"].pop("gates"))
            rc, v, out = self.verify(which="new")
            self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
            self.assertIn(f"set new's argv check: {self.pw}/preflight/preflight.json's gates name no "
                          "validation_pass.fix_validation (done, fixval)", v["failed"])
        with self.subTest("rows built from the plan's stale embedded copy, not the preflight's effective gate"):
            shutil.rmtree(self.pw, ignore_errors=True)
            stale = PLAN_DOC["gates"]["validation_pass"]["fix_validation"]
            self.argv_edit = lambda r, k, n, a: self.swap(a, "--expect-validation-sha256", stale["done"]["sha256"]) if (r, k, n) == ("main", 0, "n0") else a
            self.write_pw()
            self.argv_edit = None
            rc, v, out = self.verify(which="new")
            self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
            self.assertTrue(any(f.startswith("main/task-0/launch-run.json: n0 did not run the argv") for f in v["failed"]), v["failed"])

    def test_set_new_attempts_are_exactly_the_records_members(self):
        """An extra attempt (here carrying another member's argv) next to a correct member list FAILS (read 1, MAJOR 2)."""
        self.new_pw()
        self.write_pw(lambda f: f["main/task-0/launch-run.json"]["attempts"].update(
            n9=dict(f["main/task-0/launch-run.json"]["attempts"]["n0"], member="n9")))
        rc, v, out = self.verify(which="new")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertIn("main/task-0/launch-run.json: its attempts ['n0', 'n9'] are not exactly its members", v["failed"])

    def new_pair(self, sup_argv_pw=None, sup_edit=None, sup_own=False):
        """A set-new main fetch whose task 1 crashed (rc 129, no repeat), and a fresh PW that reran task 1."""
        self.new_pw()

        def crash(f):
            f["main/task-1/launch-run.json"]["attempts"]["n1"].update(rc=129, verdict="STOP")
            f["main/task-1/launch-run.json"]["pass_all"] = False
            f[f"logs/env-repeat-{f['repeat/task-1/launch-run.json']['slurm_job']}.log"] = None
            for rel in [r for r in f if r.startswith("repeat/task-1/")]:
                f[rel] = None
            self.sacct[f"{ARRAY['main']}_1"] = ("FAILED", "3:0")
            self.sacct.pop(f"{ARRAY['repeat']}_1")
        self.write_pw(crash)
        main = self.t / "main.out"
        main.write_bytes(self.fetch().read_bytes())
        main_pw = self.pw
        self.new_pw("ensemble-ll5d-new-20261219T000000Z")
        self.array = {"main": "202", "repeat": "203", "first": "251"}
        if sup_argv_pw == "main":
            self.argv_edit = lambda r, k, n, a: self.launched(r, k, n, pw=main_pw)
        if sup_own:                         # the supplement's own census and its preflight's own effective gate
            self.census_sha, self.fixv = "b" * 64, {**FIXV, "fixval": {**FIXV["fixval"], "sha256": "c" * 64}}
        self.write_pw(sup_edit, tasks=(1,))
        self.argv_edit = None
        self.census_sha, self.fixv = CENSUS_SHA, FIXV
        sup = self.t / "sup.out"
        sup.write_bytes(self.fetch().read_bytes())
        self.array = ARRAY
        return main, sup

    def test_a_set_new_supplement_is_argv_checked_against_its_own_pw(self):
        main, sup = self.new_pair()
        rc, v, out = self.sverify(main, sup, "1", which="new")
        self.assertEqual((rc, v["verdict"], v["failed"]), (0, "PASS", []), out)
        main, sup = self.new_pair(sup_argv_pw="main")
        rc, v, out = self.sverify(main, sup, "1", which="new")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertEqual(sorted(f.split(":")[1].strip() for f in v["failed"] if "did not run the argv" in f),
                         ["main/task-1/launch-run.json", "repeat/task-1/launch-run.json"], v["failed"])
        self.assertTrue(all(f.startswith("supplement: ") for f in v["failed"]), v["failed"])
        main, sup = self.new_pair(sup_own=True)     # its census sha and fix validation differ from the main fetch's
        rc, v, out = self.sverify(main, sup, "1", which="new")
        self.assertEqual((rc, v["verdict"], v["failed"]), (0, "PASS", []), out)
        main, sup = self.new_pair(sup_edit=lambda f: f["first/launch-run.json"].pop("first"))
        rc, v, out = self.sverify(main, sup, "1", which="new")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertTrue(any(f.startswith("supplement: set new's argv check: ") and "no passing directory census" in f
                            for f in v["failed"]), v["failed"])

    def test_set_new_argv_is_rederived_only_by_the_code_that_ran(self):
        """A record (or the first record) whose code digest map names other bytes for run_ll5d_launch.py,
        make_launch_tables.py or run_pilot.py FAILS: the argv would be re-derived by code that did not run."""
        self.assertTrue(DERIVE[rl.CODE_FILES[-1]].is_file() and rl.CODE_FILES[-1].endswith("/run_pilot.py"))
        self.new_pw()
        for key in DERIVE:
            other = {**CODE, key: "0" * 64}
            with self.subTest(f"task 1's records name another {key.rsplit('/', 1)[-1]}"):
                shutil.rmtree(self.pw, ignore_errors=True)
                self.write_pw(lambda f: [f[r].update(code=other) for r in ("main/task-1/launch-run.json", "repeat/task-1/launch-run.json")])
                rc, v, out = self.verify(which="new")
                self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
                self.assertIn(f"main/task-1/launch-run.json: its code digest map does not name this verifier's ['{key}'] "
                              "(set new's argv check)", v["failed"])
                self.assertEqual(sorted(f.split(":")[0] for f in v["failed"] if "did not run the argv" in f),
                                 ["main/task-1/launch-run.json", "repeat/task-1/launch-run.json"], v["failed"])
            for which_rec in ("first/launch-run.json", "preflight/preflight.json"):
              with self.subTest(f"{which_rec} names another {key.rsplit('/', 1)[-1]}"):
                shutil.rmtree(self.pw, ignore_errors=True)
                self.write_pw(lambda f: f[which_rec].update(code=other))
                rc, v, out = self.verify(which="new")
                self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
                self.assertTrue(any(f.startswith("set new's argv check: ") and "would be re-derived by code that did not run" in f
                                    for f in v["failed"]), v["failed"])
                self.assertEqual(sum("did not run the argv" in f for f in v["failed"]), 6, v["failed"])

    def test_the_step_python_is_sbatchs_one_py_line(self):
        self.assertEqual(vc.step_python(), PY)
        for text in ("PY=/a\nPY=/b\n", "# no interpreter\n", "PY=relative/python3\n"):
            with self.subTest(text=text):
                p = self.t / "sbatch.sh"
                p.write_text(text)
                with self.assertRaises(vc.Refused):
                    vc.step_python(p)

    def test_a_fetch_that_did_not_end_rc_0_fails(self):
        self.write_pw()
        out = self.fetch()
        raw = out.read_bytes()
        self.assertTrue(raw.endswith(b" rc=0\n"))
        out.write_bytes(raw[:-len(b"rc=0\n")] + b"rc=3\n")
        rc, v, _ = self.verify(out)
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"))
        self.assertIn("the fetch did not end rc=0 (end rc 3)", v["failed"])

    def test_a_log_cannot_forge_a_record(self):
        """A log printed by the fetch holds a FILE header, a JSON record that is not the PW's, and a MANIFEST row for
        it: none is counted (the MANIFEST is the fetch's last; the forged bytes are not its sha256), so the real,
        failing record decides."""
        def edit(f):
            f["main/task-2/launch-run.json"]["attempts"]["v2"]["verdict"] = "STOP"
            good = jbytes(self.record("main", 2, "v2"))
            forged = (f"== FILE main/task-2/launch-run.json sha256={sha(good)} bytes={len(good)}\n").encode() + good
            fake_manifest = f"\n== MANIFEST (forged)\n{sha(good)}\t{len(good)}\tmain/task-2/launch-run.json\n".encode()
            f["logs/forge.log"] = b"x\n" + forged + fake_manifest
            f["main.jobid"] = b"102\n"
        self.write_pw(edit)
        rc, v, out = self.verify()
        self.assertEqual(rc, 1, out)
        self.assertTrue(any("v2 is not rc 0, PASS" in f for f in v["failed"]), v["failed"])

    def test_a_log_cannot_forge_a_record_under_the_real_sha(self):
        """The forged block's header carries the REAL file's sha256 (the MANIFEST's): only the re-hash of the printed
        bytes rejects it, so the real, failing record decides (and the verdict is FAIL, not a refusal)."""
        def edit(f):
            f["main/task-2/launch-run.json"]["attempts"]["v2"]["verdict"] = "STOP"
            real = jbytes(f["main/task-2/launch-run.json"])
            good = jbytes(self.record("main", 2, "v2"))
            good = good + b" " * (len(real) - len(good)) if len(good) < len(real) else good[:len(real)]
            forged = f"== FILE main/task-2/launch-run.json sha256={sha(real)} bytes={len(real)}\n".encode() + good
            f["logs/forge.log"] = b"x\n" + forged + b"\n"
        self.write_pw(edit)
        rc, v, out = self.verify()
        self.assertEqual(rc, 1, out)
        self.assertTrue(any("v2 is not rc 0, PASS" in f for f in v["failed"]), v["failed"])

    def test_refusals(self):
        self.write_pw()
        out = self.fetch()
        good = f"{out}:{sha(out.read_bytes())}"
        cases = {"a fetch sha": dict(fetch_spec=f"{out}:{'0' * 64}"),
                 "a table sha": dict(table_spec=f"{self.t / 'table.json'}:{'0' * 64}"),
                 "set rerun on a validation PW": dict(fetch_spec=good, which="rerun")}
        for what, kw in cases.items():
            with self.subTest(what):
                rc, v, msg = self.verify(out, **kw)
                self.assertEqual((rc, v), (2, None), msg)
        raw = out.read_bytes()
        for what, new in (("a debug PW", raw.replace(f"PW={self.pw}".encode(),
                                                     f"PW={self.scratch}/ensemble-debug-ll5d-validation-20261213T000000Z"
                                                     .encode(), 1)),
                          ("no header first", b"noise\n" + raw)):
            with self.subTest(what):
                bad = self.t / "bad.out"
                bad.write_bytes(new)
                rc, v, msg = self.verify(bad)
                self.assertEqual((rc, v), (2, None), msg)

    # ------------------------------------------------------------- --supplement (the director's ruling (A), 12-16)
    MAIN_PW = "ensemble-ll5d-rerun-20261215T000000Z"
    SUP_PW = "ensemble-ll5d-rerun-20261217T070000Z"

    @staticmethod
    def crash(k):
        """Task k's main pass as 169 and 224 left it: one member rc 129 STOP, the Slurm task FAILED, no repeat."""
        def edit(f):
            f[f"main/task-{k}/launch-run.json"]["attempts"][f"r{k}"].update(rc=129, verdict="STOP")
            f[f"main/task-{k}/launch-run.json"]["pass_all"] = False
            f[f"logs/env-repeat-{f[f'repeat/task-{k}/launch-run.json']['slurm_job']}.log"] = None   # it never ran
            for rel in [r for r in f if r.startswith(f"repeat/task-{k}/")]:
                f[rel] = None
        return edit

    def pair(self, failed=(1,), sup_tasks=(1,), sup_edit=None, sup_name=None, sup_after=None, main_more=None):
        """A set-rerun main fetch whose ``failed`` tasks crashed, and the fetch of a fresh PW that ran ``sup_tasks``."""
        self.which = "rerun"
        self.pw = self.scratch / self.MAIN_PW
        self.PLAN = {"path": f"{self.pw}/deploy/wrapper/plan.json", "sha256": sha(self.praw)}

        def main_edit(f):
            for k in failed:
                self.crash(k)(f)
                self.sacct[f"{ARRAY['main']}_{k}"] = ("FAILED", "3:0")
                self.sacct.pop(f"{ARRAY['repeat']}_{k}")
            if main_more:
                main_more(f)
        self.write_pw(main_edit)
        main = self.t / "main.out"
        main.write_bytes(self.fetch().read_bytes())
        self.pw = self.scratch / (sup_name or self.SUP_PW)
        self.PLAN = {"path": f"{self.pw}/deploy/wrapper/plan.json", "sha256": sha(self.praw)}
        self.array = {"main": "202", "repeat": "203", "first": "251"}
        self.write_pw(sup_edit, tasks=sup_tasks)
        if sup_after:
            sup_after(self.pw)
        sup = self.t / "sup.out"
        sup.write_bytes(self.fetch().read_bytes())
        self.array = ARRAY
        return main, sup

    def sverify(self, main, sup, tasks, which="rerun"):
        return self.verify(main, which=which, extra=("--supplement", f"{sup}:{sha(sup.read_bytes())}",
                                                     "--supplement-tasks", tasks))

    def test_a_supplement_of_exactly_the_failed_tasks_gives_a_pass(self):
        main, sup = self.pair(failed=(1,), sup_tasks=(1,))
        rc, v, out = self.verify(main, which="rerun")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertTrue(v["failed"] and all("task-1/" in f or "_1 " in f for f in v["failed"]), v["failed"])
        rc, v, out = self.sverify(main, sup, "1")
        self.assertEqual((rc, v["verdict"], v["failed"]), (0, "PASS", []), out)
        self.assertEqual(v["supplement"]["pw"], str(self.scratch / self.SUP_PW))
        self.assertEqual(v["supplement"]["tasks"], [1])
        self.assertEqual(v["supplement"]["fetch"]["sha256"], sha(sup.read_bytes()))
        self.assertTrue(v["supplement"]["main_failed"], v)
        self.assertEqual(v["pw"], str(self.scratch / self.MAIN_PW))
        self.assertEqual((v["n_tasks"], v["n_members"], v["code"]), (3, 3, CODE))
        # the launcher's class gate (set new's rerun_class_pass) reads the same fields it did
        for k in ("schema", "set", "verdict", "table_sha256", "producer_commit", "code"):
            self.assertIn(k, v)
        # two failed tasks, both replaced
        shutil.rmtree(self.scratch)
        main, sup = self.pair(failed=(0, 2), sup_tasks=(0, 2))
        rc, v, out = self.sverify(main, sup, "0,2")
        self.assertEqual((rc, v["verdict"], v["failed"]), (0, "PASS", []), out)

    def test_a_supplement_task_that_fails_is_named(self):
        main, sup = self.pair(sup_edit=lambda f: self.crash(1)(f))
        rc, v, out = self.sverify(main, sup, "1")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertTrue(v["failed"] and all(f.startswith("supplement: ") for f in v["failed"]), v["failed"])
        self.assertTrue(any("r1 is not rc 0, PASS" in f for f in v["failed"]), v["failed"])

    def test_a_listed_task_that_passed_refuses(self):
        main, sup = self.pair(failed=(1,), sup_tasks=(0, 1))
        rc, v, msg = self.sverify(main, sup, "0,1")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("that PASS in the main fetch", msg)

    def test_a_failed_task_left_out_refuses(self):
        main, sup = self.pair(failed=(1, 2), sup_tasks=(1,))
        rc, v, msg = self.sverify(main, sup, "1")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("FAIL in the main fetch but are not in --supplement-tasks", msg)

    def test_a_supplement_with_no_failed_task_refuses(self):
        main, sup = self.pair(failed=(), sup_tasks=(1,))
        rc, v, msg = self.sverify(main, sup, "1")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("that PASS in the main fetch", msg)

    def test_a_supplement_from_the_main_pw_refuses(self):
        main, sup = self.pair()
        raw = sup.read_bytes()
        self.assertEqual(raw.count(f"PW={self.scratch / self.SUP_PW}".encode()), 1)
        sup.write_bytes(raw.replace(f"PW={self.scratch / self.SUP_PW}".encode(),
                                    f"PW={self.scratch / self.MAIN_PW}".encode(), 1))
        rc, v, msg = self.sverify(main, sup, "1")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("it must be a fresh PW", msg)
        # and the main fetch itself as its own supplement
        rc, v, msg = self.sverify(main, main, "1")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("it must be a fresh PW", msg)

    def test_a_supplement_holding_an_unlisted_tasks_record_refuses(self):
        for what, edit in (("a whole extra task", None),
                           ("one extra record", lambda f: f.update({"repeat/task-2/launch-run.json": {"x": 1}}))):
            with self.subTest(what):
                shutil.rmtree(self.scratch, ignore_errors=True)
                main, sup = self.pair(sup_tasks=(0, 1) if edit is None else (1,), sup_edit=edit)
                rc, v, msg = self.sverify(main, sup, "1")
                self.assertEqual((rc, v), (2, None), msg)
                self.assertIn("holds files or Slurm tasks of unlisted task(s)", msg)

    def test_a_supplement_pw_of_another_set_or_a_debug_pw_refuses(self):
        for name in ("ensemble-ll5d-new-20261217T070000Z", "ensemble-debug-ll5d-rerun-20261217T070000Z"):
            with self.subTest(name):
                shutil.rmtree(self.scratch, ignore_errors=True)
                main, sup = self.pair(sup_name=name)
                rc, v, msg = self.sverify(main, sup, "1")
                self.assertEqual((rc, v), (2, None), msg)
                self.assertIn("is not a production PW of set rerun", msg)

    def test_malformed_supplement_tasks_refuse(self):
        main, sup = self.pair()
        for tasks in ("", "1,1", "2,1", "01", "1,", " 1", "a", "-1", "3", "1,2,3,4,5,6,7,8,9", "12345"):
            with self.subTest(tasks=tasks):
                rc, v, msg = self.sverify(main, sup, tasks)
                self.assertEqual((rc, v), (2, None), msg)
                if tasks == "3":
                    self.assertIn("not tasks of this set", msg)
        for argv in (("--supplement", f"{sup}:{sha(sup.read_bytes())}"), ("--supplement-tasks", "1"),
                     ("--supplement", f"{sup}:{'0' * 64}", "--supplement-tasks", "1")):
            with self.subTest(argv=argv):
                rc, v, msg = self.verify(main, which="rerun", extra=argv)
                self.assertEqual((rc, v), (2, None), msg)

    def test_a_record_naming_another_roles_array_fails(self):
        """Each record's Slurm row must be its OWN role's array (subset-rerun read r1, blocker 4): a main record that
        names the repeat array, whose row is COMPLETED, still fails."""
        self.write_pw(lambda f: f["main/task-0/launch-run.json"].update(array_job=ARRAY["repeat"]))
        rc, v, out = self.verify()
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertIn("main/task-0/launch-run.json: its Slurm task 103_0 is job 'ensll5d_validation_repeat', "
                      "not ensll5d_validation_main", v["failed"])

    def test_the_supplements_records_name_their_own_pws_plan_copy(self):
        """Read r1, blocker 1: the plan reference is {the PW's own deploy copy, sha256}, so the two fetches' records
        differ in path and agree in sha256; the pair passes, and a supplement on another plan sha256 fails."""
        main, sup = self.pair()
        mp = json.loads(main.read_bytes().split(b"== FILE main/task-0/launch-run.json ", 1)[1].split(b"\n", 1)[1]
                        .split(b"\n== ", 1)[0])["plan"]
        sp = json.loads(sup.read_bytes().split(b"== FILE main/task-1/launch-run.json ", 1)[1].split(b"\n", 1)[1]
                        .split(b"\n== ", 1)[0])["plan"]
        self.assertNotEqual(mp["path"], sp["path"])
        self.assertEqual(mp["sha256"], sp["sha256"])
        rc, v, out = self.sverify(main, sup, "1")
        self.assertEqual((rc, v["verdict"]), (0, "PASS"), out)
        self.assertEqual(v["plan"], mp)                          # the verdict names the MAIN fetch's plan reference

    def test_replacing_every_task_on_another_code_map_fails(self):
        """Read r1, blocker 3: with all three tasks failed and replaced, the supplement's records still answer to the
        main fetch's code map (its preflight's), not only to one another."""
        other = {"nd-unfolding/x.py": "9" * 64}

        def recode(f):
            for rel, d in f.items():
                if isinstance(d, dict) and "code" in d:
                    d["code"] = other
        main, sup = self.pair(failed=(0, 1, 2), sup_tasks=(0, 1, 2), sup_edit=recode)
        rc, v, out = self.sverify(main, sup, "0,1,2")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        for want in ("supplement: preflight/preflight.json is not on the main fetch's code digest map",
                     "supplement: first/launch-run.json is not on the main fetch's code digest map",
                     "supplement: task 0's records are not on the main fetch's code digest map"):
            self.assertTrue(any(f.startswith(want) for f in v["failed"]), (want, v["failed"]))

    def test_a_supplement_naming_an_unlisted_task_anywhere_refuses(self):
        """Read r1, blocker 2: an array log of an unlisted task, a Slurm row of one, or a symlink the fetch prints only
        as SKIPPED, each refuses."""
        def symlink(pw):
            (pw / "main/task-0").mkdir(parents=True)
            os.symlink(pw / "first/launch-run.json", pw / "main/task-0/launch-run.json")
        cases = {"an array log": dict(sup_edit=lambda f: f.update({"logs/ensll5d_rerun_main_202_0.out": b"x\n"})),
                 "a Slurm row": dict(sup_edit=lambda f: self.sacct.update({"202_0": ("COMPLETED", "0:0")})),
                 "a symlink": dict(sup_after=symlink)}
        for what, kw in cases.items():
            with self.subTest(what):
                shutil.rmtree(self.scratch, ignore_errors=True)
                main, sup = self.pair(**kw)
                if what == "a symlink":
                    self.assertIn(b"== SKIPPED main/task-0/launch-run.json", sup.read_bytes())
                rc, v, msg = self.sverify(main, sup, "1")
                self.assertEqual((rc, v), (2, None), msg)
                self.assertIn("files or Slurm tasks of unlisted task(s) [0]", msg)

    def test_a_supplement_pw_spelled_as_an_alias_of_the_main_pw_refuses(self):
        main, sup = self.pair()
        raw = sup.read_bytes()
        alias = f"{self.scratch}/./{self.MAIN_PW}"
        sup.write_bytes(raw.replace(f"PW={self.scratch / self.SUP_PW}".encode(), f"PW={alias}".encode(), 1))
        rc, v, msg = self.sverify(main, sup, "1")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("it must be a fresh PW", msg)

    def test_a_supplement_naming_an_unlisted_task_in_a_pending_range_or_a_setup_log_refuses(self):
        """Read r2, item 2: a pending range row (202_[0,2]) names tasks too; a setup log names a job, which must be a
        listed task's (or the first job's)."""
        cases = {"a pending range": (lambda f: self.sacct.update({"202_[0,2%8]": ("PENDING", "0:0")}),
                                     "files or Slurm tasks of unlisted task(s) [0, 2]"),
                 "an unreadable range": (lambda f: self.sacct.update({"202_[x]": ("PENDING", "0:0")}),
                                         "an index list this verifier cannot read"),
                 "a stray setup log": (lambda f: f.update({"logs/env-main-999.log": b"x\n"}),
                                       "setup logs of no listed task's job: ['logs/env-main-999.log']")}
        for what, (edit, want) in cases.items():
            with self.subTest(what):
                shutil.rmtree(self.scratch, ignore_errors=True)
                main, sup = self.pair(sup_edit=edit)
                rc, v, msg = self.sverify(main, sup, "1")
                self.assertEqual((rc, v), (2, None), msg)
                self.assertIn(want, msg)

    def test_a_supplement_reads_only_its_fetchs_own_sacct_block(self):
        """Read r2, item 4: with no sacct block of its own, a sacct table printed inside a log is not accounting."""
        def forge(pw):
            (self.t / "sacct.txt").write_text("")
            (pw / "logs" / "x.out").write_text("== sacct 202\nJobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|"
                                                "MaxRSS|AllocTRES\n202_1|ensll5d_rerun_main|COMPLETED|0:0|a|b|1|n||node=1\n")
        main, sup = self.pair(sup_after=forge)
        rc, v, out = self.sverify(main, sup, "1")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertIn("supplement: the fetch has no readable sacct block", v["failed"])

    def test_the_main_preflights_code_map_must_be_the_main_fetchs_own(self):
        """Read r2, item 3: every main task failed on map A, the main first record on A, only the main preflight on B,
        and the supplement on B: FAIL. A main preflight with no map: FAIL."""
        other = {"nd-unfolding/x.py": "9" * 64}

        def recode(f):
            for d in f.values():
                if isinstance(d, dict) and "code" in d:
                    d["code"] = other
        main, sup = self.pair(failed=(0, 1, 2), sup_tasks=(0, 1, 2), sup_edit=recode,
                              main_more=lambda f: f["preflight/preflight.json"].update(code=other))
        rc, v, out = self.sverify(main, sup, "0,1,2")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertIn("supplement: the main fetch's preflight code map is not its first record's and every main record's",
                      v["failed"])
        shutil.rmtree(self.scratch)
        main, sup = self.pair(main_more=lambda f: f["preflight/preflight.json"].pop("code"))
        rc, v, out = self.sverify(main, sup, "1")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertIn("supplement: the main fetch's preflight names no code digest map", v["failed"])

    def test_a_non_object_preflight_or_first_record_is_a_verdict_not_a_crash(self):
        for rel in ("preflight/preflight.json", "first/launch-run.json"):
            with self.subTest(rel):
                shutil.rmtree(self.pw, ignore_errors=True)
                self.write_pw(lambda f: f.update({rel: ["bad"]}))
                rc, v, out = self.verify()
                self.assertIn(rc, (1, 2), out)
                self.assertNotIn("Traceback", out)

    def test_a_supplement_with_no_sacct_fails_by_name(self):
        main, sup = self.pair(sup_after=lambda pw: (self.t / "sacct.txt").write_text(""))
        rc, v, out = self.sverify(main, sup, "1")
        self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
        self.assertIn("supplement: the fetch has no readable sacct block", v["failed"])

    def test_verdict_refuses_a_bad_task_list_given_directly(self):
        """verdict() re-checks the list the CLI parsed (a caller that is not main() gets the same refusals)."""
        main, sup = self.pair()
        mraw, sraw = main.read_bytes(), sup.read_bytes()
        for listed, want in (([], "not 1 to 8 sorted, unique"), ([1, 1], "not 1 to 8 sorted, unique"),
                             ([2, 1], "not 1 to 8 sorted, unique"), (list(range(9)), "not 1 to 8 sorted, unique"),
                             (["1"], "not 1 to 8 sorted, unique"), ([3], "not tasks of this set"),
                             ([-1, 1], "not tasks of this set")):
            with self.subTest(listed=listed):
                with self.assertRaisesRegex(vc.Refused, want):
                    vc.verdict("rerun", mraw, {}, self.table, sha(self.traw), PLAN_DOC, sha(self.praw),
                               (sraw, {}, listed))

    def test_a_supplement_is_refused_for_set_validation(self):
        self.write_pw(lambda f: f["main/task-1/launch-run.json"]["attempts"]["v1"].update(verdict="STOP"))
        main = self.t / "main.out"
        main.write_bytes(self.fetch().read_bytes())
        rc, v, msg = self.sverify(main, main, "1", which="validation")
        self.assertEqual((rc, v), (2, None), msg)
        self.assertIn("not for set validation", msg)

    def test_a_supplement_on_other_digests_or_its_own_prelude_failing_fails(self):
        def rec(edit):
            return lambda f: [edit(f[rel]) for rel in ("main/task-1/launch-run.json", "repeat/task-1/launch-run.json")]
        other_tref = {"path": "tables/ll5d-launch.json", "sha256": "e" * 64}
        cases = {
            "a code digest map": (rec(lambda r: r.update(code={"nd-unfolding/x.py": "9" * 64})),
                                  "the records do not share ONE code digest map"),
            "a producer": (rec(lambda r: r.update(producer_commit="q" * 40)), "supplement: main/task-1/launch-run.json"),
            "a table": (rec(lambda r: r.update(table=other_tref)), "supplement: main/task-1/launch-run.json"),
            "a plan": (rec(lambda r: r.update(plan={"path": "plan.json", "sha256": "7" * 64})),
                       "supplement: main/task-1/launch-run.json"),
            "its preflight's plan": (lambda f: f["preflight/preflight.json"].update(plan={"path": "p", "sha256": "7" * 64}),
                                     "supplement: preflight/preflight.json"),
            "its preflight's n_tasks": (lambda f: f["preflight/preflight.json"]["plan_summary"].update(n_tasks=1),
                                        "supplement: the preflight's plan has n_tasks 1"),
            "its preflight's members_per_task": (lambda f: f["preflight/preflight.json"]["plan_summary"].update(
                members_per_task=2), "supplement: the preflight's plan has members_per_task 2"),
            "its preflight's n_members": (lambda f: f["preflight/preflight.json"]["plan_summary"].update(n_members=9),
                                          "supplement: the preflight's plan has n_members 9"),
            "its preflight not PASS": (lambda f: f["preflight/preflight.json"].update(pass_all=False),
                                       "supplement: preflight/preflight.json is not a PASS preflight"),
            "its preflight of another set": (lambda f: f["preflight/preflight.json"].update(set="new"),
                                             "supplement: preflight/preflight.json is not a PASS preflight"),
            "its preflight on another table": (lambda f: f["preflight/preflight.json"].update(table=other_tref),
                                               "supplement: preflight/preflight.json is not a PASS preflight"),
            "its first job failed": (lambda f: self.sacct.update({"251": ("FAILED", "129:0")}),
                                     "supplement: its first job 251 is not a COMPLETED 0:0"),
            "its first record naming a step": (
                lambda f: (f["first/launch-run.json"].update(slurm_job="251.0"), self.sacct.update(
                    {"251": ("FAILED", "129:0"), "251.0": ("COMPLETED", "0:0")}),
                    f.update({"logs/env-first-251.log": None, "logs/env-first-251.0.log": b"x\n"})),
                "supplement: its first job 251.0 is not a COMPLETED 0:0"),
            "its first record naming another job": (
                lambda f: (f["first/launch-run.json"].update(slurm_job="252"),
                           self.sacct.update({"252": ("COMPLETED", "0:0", "ensll5d_rerun_first")}),
                           f.update({"logs/env-first-252.log": b"x\n", "logs/env-first-251.log": None})),
                "supplement: its first job 252 is not a COMPLETED 0:0"),
            "a non-object first record": (lambda f: f.update({"first/launch-run.json": ["bad"], "logs/env-first-251.log": None}),
                                          "supplement: first/launch-run.json is not a PASS first record"),
            "a non-object preflight": (lambda f: f.update({"preflight/preflight.json": ["bad"]}),
                                       "supplement: preflight/preflight.json is not a PASS preflight"),
            "its preflight's code map": (lambda f: f["preflight/preflight.json"].update(code={"nd-unfolding/x.py": "9" * 64}),
                                         "supplement: preflight/preflight.json is not on the main fetch's code digest map"),
            "its first record's producer": (lambda f: f["first/launch-run.json"].update(producer_commit="q" * 40),
                                            "supplement: first/launch-run.json is not on the main fetch's code digest map"),
            "a main record naming the repeat array": (
                lambda f: (f["main/task-1/launch-run.json"].update(array_job="203"),
                           self.sacct.update({"202_1": ("FAILED", "129:0")})),
                "supplement: main/task-1/launch-run.json: its Slurm task 203_1 is job 'ensll5d_rerun_repeat'"),
            "its first record": (lambda f: f["first/launch-run.json"].update(pass_all=False),
                                 "supplement: first/launch-run.json"),
            "its Slurm task": (lambda f: self.sacct.update({"202_1": ("FAILED", "129:0")}),
                               "supplement: main/task-1/launch-run.json: its Slurm task 202_1"),
        }
        for what, (edit, want) in cases.items():
            with self.subTest(what):
                shutil.rmtree(self.scratch, ignore_errors=True)
                main, sup = self.pair(sup_edit=edit)
                rc, v, out = self.sverify(main, sup, "1")
                self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
                self.assertTrue(any(f.startswith(want) for f in v["failed"]), v["failed"])
        with self.subTest("its end rc"):
            shutil.rmtree(self.scratch, ignore_errors=True)
            main, sup = self.pair()
            raw = sup.read_bytes()
            self.assertTrue(raw.endswith(b" rc=0\n"))
            sup.write_bytes(raw[:-len(b"rc=0\n")] + b"rc=3\n")
            rc, v, out = self.sverify(main, sup, "1")
            self.assertEqual((rc, v["verdict"]), (1, "FAIL"), out)
            self.assertIn("supplement: the fetch did not end rc=0 (end rc 3)", v["failed"])

    def test_the_verdict_is_written_once(self):
        self.write_pw()
        out = self.fetch()
        (self.t / "verdict.json").write_text("{}")
        with self.assertRaises(FileExistsError):
            vc.main(["--set", "validation", "--fetch", f"{out}:{sha(out.read_bytes())}",
                     "--table", f"{self.t / 'table.json'}:{sha(self.traw)}",
                     "--plan", f"{self.t / 'plan.json'}:{sha(self.praw)}", "--out", str(self.t / "verdict.json")])


if __name__ == "__main__":
    unittest.main()
