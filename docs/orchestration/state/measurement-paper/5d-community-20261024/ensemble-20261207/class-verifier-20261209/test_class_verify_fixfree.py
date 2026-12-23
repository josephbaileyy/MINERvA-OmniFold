"""Tests of class_verify_fixfree.py, the class verifier's DEF-135 FixFree (B) roster mode.

NO committed FixFree run record exists yet (2026-12-18): the set-new smoke rerun's fetch (2ec2cc96) is a debug gate
that wrote no product and no member record, and the 12-17 rerun fetch holds fix-validation and cbind records only
(ens-build confirmed both). So the fixtures are written by the REAL code at this checkout: the record's mode fields
are ens_ll5d_fix.FixFreeMode.record()'s (RunMode.record() plus validation_kind, fixval_code_sha256 and
completeness_forwarding, computed by fixval_core), the rest is ens_ll5d_b.run's key set, code_guard has
fixval_core.fix_samecode_guard's return shape, ens_capture.finish_run lays out each invocation, and
ens_capture.argv_sha256 gives the roster's task_argv_sha256. REAL inputs: the committed set-new roster
(ll5d-launch-20261209/tables/new-roster.tsv) passes the roster checks against the real release roster.

    python3 -B test_class_verify_fixfree.py
"""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_ensemble_class_verify as base  # noqa: E402  (its Fixture and the release verifier's imports)
import class_verify_roster139 as r  # noqa: E402
import class_verify_fixfree as x  # noqa: E402

v, common, data, sha, committed, cap, np = base.v, base.common, base.data, base.sha, base.committed, base.cap, base.np
sys.path.insert(0, str(base.REPO / "nd-unfolding/ensemble/fixval"))
import ens_ll5d_fix as fix  # noqa: E402
import fixval_core as fv  # noqa: E402

KLASS = "LL5D null roles"
STEMS = ("ll5d_ar23_stat_51", "ll5d_ar23_stat_52", "ll5d_g18_stat_51", "ll5d_g18_stat_52")
VALIDATION, RERUN = "7" * 64, "8" * 64
P = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/"
PINS_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/a3-relocation-20261209/pins.json"
DEPLOY = "/pscratch/sd/j/josephrb/ensemble-ll5d-new-20261218T164931Z/deploy/wrapper/"
F_INPUTS = {"ensemble-stage-20261208/of_inputs_5d_v2.npz": "1" * 64, "ensemble-stage-20261208/bkg_dump.npz": "2" * 64,
            "ensemble-stage-20261208/flux_table.json": "3" * 64, PINS_REL: "4" * 64}
REAL_ROSTER = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/new-roster.tsv"
SHIM = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import ensemble_class_verify as v; "
        "import class_verify_roster139 as r; import class_verify_fixfree as x; v.ROSTER, v.ROSTER_SHA = "
        "Path(sys.argv[2]), sys.argv[3]; r.TRACKED_REPO = Path(sys.argv[4]); sys.exit(x.main(sys.argv[5:]))")


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def parts(stem):
    m = re.fullmatch(r"ll5d_([a-z0-9]+)_([a-z]+)_(.+)", stem)
    return m.group(1), m.group(2), m.group(3)


def f_argv(stem, out, items=None, role=None, extra=()):
    """An ens_ll5d_b writer argv (make_launch_tables.writer_argv's form: unfold, the world files, --truth --role
    --items, --out the member's directory, --threads)."""
    truth, r_, item = parts(stem)
    return ["unfold", "--npz", P + "of_inputs_5d_v2.npz", "--bkg", P + "bkg_dump.npz",
            "--flux-table", P + "flux_table.json", "--expect-flux-table-sha256", "3" * 64,
            "--pins", PINS_REL, "--expect-pins-sha256", "4" * 64,
            "--truth", truth, "--role", role or r_, "--items", items or item, *extra,
            "--out", str(out), "--threads", "32"]


def matched():
    """ens_capture's C-INPUT keys: absolute, in the wrapper's working directory (the deploy's wrapper checkout for
    a repo-relative argv value; the stage for the absolute ones)."""
    return {(DEPLOY + n) if n.startswith("docs/") else (P + n.split("/", 1)[1]): s for n, s in F_INPUTS.items()}


def guard(**changes):
    """fixval_core.fix_samecode_guard's return: pass, validation, rerun (check_fixval_doc's), files, kind."""
    g = {"pass": True, "validation": {"done": "/pscratch/sd/j/josephrb/val/RUN-ar23-stat.done", "sha256": VALIDATION},
         "rerun": {"path": "/pscratch/sd/j/josephrb/val/fixval.json", "sha256": RERUN, "n_rows": 1,
                   "products": ["ll5d_ar23_stat_1.npz"], "relocation_pins_pair": {"old": "a" * 64, "new": "b" * 64}},
         "files": {"nd-unfolding/ll5d_b.py": "4" * 64, "nd-unfolding/s5c_unfold.py": "5" * 64}, "kind": fv.MODE}
    g.update(changes)
    return g


class FixtureF(base.Fixture):
    """Set new in miniature: one ens_ll5d_b invocation per member at main/task-<k>/<stem>/, the roster tracked in its
    own repository, the input manifest pinned, a release roster that lists other LL5D products only."""

    def __init__(self, d, stems=STEMS, klass=KLASS):
        self.d, self.klass, self.kind, self.mode = d, klass, "B", "reference-free"
        self.code = data.wrapper_code_digests()
        self.fixval = fv.fixval_code_digests()
        self.root = d / "root"
        self.root.mkdir()
        self.stems = list(stems)
        self.repo = d / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        self.roster_path = self.repo / "tables" / "new-roster.tsv"
        self.roster_path.parent.mkdir()
        self.inputs_path = d / "new-inputs.json"
        self.inputs_path.write_text(json.dumps({"schema": "ensemble-inputs/1", "definition": "135", "inputs": [
            {"name": n, "sha256": s, "receipt": "docs/receipts/x.txt"} for n, s in F_INPUTS.items()]}, indent=1) + "\n")
        self.inputs = sha(self.inputs_path.read_bytes())
        self.entries = json.loads(self.inputs_path.read_text())["inputs"]
        self.set_roster(self.synthetic_roster())
        self.rows = [self.invocation(s, k, f"main/task-{k}/{s}") for k, s in enumerate(self.stems)]
        self.roster_rows = [dict(ensemble=klass, set="ll5d", replica_id="1", content="fine-grid unfold",
                                 file_name="ll5d_ar23_stat_1.npz", sha256=sha(b"135 stat 1"), bytes="1", location="x",
                                 verification="v", pin="p", bytes_record="r"),
                            dict(ensemble="LL5D toys", set="ll5d", replica_id="2", content="fine-grid unfold",
                                 file_name="ll5d_ar23_toy_all_9.npz", sha256=sha(b"135 toy"), bytes="1",
                                 location="x", verification="v", pin="p", bytes_record="r")]
        self.write()

    def synthetic_roster(self, extra=(), rows=None):
        lines = [f"# {common.SCHEMA_ROSTER}", "\t".join(common.ROSTER_COLUMNS)]
        lines += rows if rows is not None else [
            f"135\t{self.klass}\tll5d_b\t{s}\t{cap.argv_sha256(f_argv(s, '/w/' + s))}" for s in self.stems]
        lines += list(extra)
        return ("\n".join(lines) + "\n").encode()

    def set_roster(self, raw, add=True):
        self.roster_path.write_bytes(raw)
        if add:
            git(self.repo, "add", "tables/new-roster.tsv")
        self.roster_raw = raw

    def row_of(self, stem):
        rows = r.roster_rows_139(self.roster_raw, "135", self.klass)
        if f"{stem}.npz" in rows:
            return rows[f"{stem}.npz"]
        return {"definition": "135", "class": self.klass, "writer": "ll5d_b", "stem": stem,
                "task_argv_sha256": cap.argv_sha256(f_argv(stem, "/w/" + stem))}

    def fixmode(self, stem, guard_changes=None):
        """A FixFreeMode as its _guard leaves it (the attributes RunMode.record() and side_meta_extra() read)."""
        mode = fix.FixFreeMode.__new__(fix.FixFreeMode)
        mode.free, mode.definition, mode.role, mode.klass = True, "135", parts(stem)[1], self.klass
        mode.manifest_sha256, mode.rows, mode.census = self.inputs, [self.row_of(stem)], {"sha256": "c" * 64}
        mode.opts, mode.matched = {"expect_roster_sha256": sha(self.roster_raw)}, matched()
        mode.samecode = guard(**(guard_changes or {}))
        return mode

    def record(self, stem, where, written, node, job, argv=None, guard_changes=None, **fields):
        """ens_ll5d_b.run's record with ens_ll5d_fix.FixFreeMode.record()'s fields (the real method)."""
        mode = self.fixmode(stem, guard_changes)
        rec = {"schema": "ensemble-run/1", "writer": "ll5d_b", "writer_argv": argv or f_argv(stem, where), "a2": {},
               "definition": "135", "producer_repo": "/prod", "module_origins": {"pass": True}, "slurm_job": job,
               "node": node, "code_sha256": dict(self.code), "code_guard": copy.deepcopy(mode.samecode),
               **mode.record(), "input_check": {}, "normalization": {}, "writer_rc": 0, "atime_moved": False,
               "refused": None, "side_files": [written], "stat_replicas_after": [],
               "complete": {"pass": True, "n_pass": 1, "n_expected": 1}, "inputs_after": {"pass": True},
               "stat_meta": {"pass": True}}
        rec.update(fields)
        return rec

    def invocation(self, stem, k, attempt, node="nid00100", job="1000", side_meta=None, product_meta=None,
                   register=True, values_k=None, **fields):
        where = self.root / attempt
        where.mkdir(parents=True)
        name = f"{stem}.npz"
        pmeta = dict({"tag": stem, "slurm_job": job}, **(product_meta or {}))
        product = {"xsec_flat": np.arange(6, dtype=np.float64) + (k if values_k is None else values_k),
                   "shape": np.array([2, 3]),
                   "meta": data.meta_array(pmeta)}
        p_sha = common.write_npz_x(where / name, product)
        identity = common.product_identity_sha256(product)
        smeta = dict({"schema": common.SCHEMA_UNION, "definition": "135", "product_identity_sha256": identity,
                      "code_sha256": dict(self.code), **self.fixmode(stem).side_meta_extra()}, **(side_meta or {}))
        (where / cap.SIDE_DIR).mkdir()
        s_sha = common.write_npz_x(where / cap.SIDE_DIR / f"{stem}.union.npz",
                                   {"union_xsec": np.ones(4) + k, "meta": data.meta_array(smeta)})
        written = {"product": name, "stem": stem, "product_sha256": p_sha, "product_identity_sha256": identity,
                   "side": f"{stem}.union.npz", "side_sha256": s_sha, "controls": {}}
        truth, role, _ = parts(stem)
        rec_name = f"RUN-{truth}-{role}-{job}-{k + 1}.json"
        assert cap.finish_run(where, rec_name, self.record(stem, str(where), written, node, job, **fields), True,
                              [name])
        done = where / f"{rec_name[:-5]}.done"
        row = {"member": name, "reference_sha256": "-", "done": f"{attempt}/{done.name}",
               "done_sha256": sha(done.read_bytes()), "product": f"{attempt}/{name}", "product_sha256": p_sha,
               "side": f"{attempt}/{cap.SIDE_DIR}/{stem}.union.npz", "side_sha256": s_sha, "column": "-",
               "column_sha256": "-", "attempt": attempt, "rejected_attempts": "-", "rerun_sha256": "-"}
        if not register:
            return {"member": name, "attempt": attempt, "done": row["done"], "done_sha256": row["done_sha256"],
                    "product_sha256": p_sha, "side_sha256": s_sha, "column_sha256": "-"}
        return row

    def redo(self, stem, **kw):
        """Re-make ``stem``'s main invocation with changed fields (a new attempt dir; the manifest row replaced)."""
        k = self.stems.index(stem)
        n = len(list(self.root.glob(f"main/task-{k}-redo*")))
        self.rows[k] = self.invocation(stem, k, f"main/task-{k}-redo{n}/{stem}", **kw)
        self.write()

    def witness(self, stem, node="nid00200", tag="", **kw):
        k = self.stems.index(stem)
        return self.invocation(stem, k, f"repeat/task-{k}{tag}/{stem}", node=node, job="2000", register=False, **kw)

    def run(self, report=None, manifest_sha=None, expect_code="wrapper", expect_fixval="fixval", repeats=None,
            repeats_sha=None, fresh=True, raw=(), **opts):
        report = report or self.d / "report.json"
        if fresh and report.exists():
            report.unlink()
        o = {"kind": "B", "class": self.klass, "definition": "135", "roster": str(self.roster_path),
             "expect-roster-sha256": sha(self.roster_raw), "input-manifest": str(self.inputs_path),
             "expect-input-manifest-sha256": self.inputs, "expect-validation-sha256": VALIDATION,
             "expect-validation-rerun-sha256": RERUN}
        o.update({k.replace("_", "-"): val for k, val in opts.items()})
        argv = ["--manifest", str(self.manifest), "--expect-manifest-sha256",
                manifest_sha or sha(self.manifest.read_bytes()), "--root", str(self.root), "--report", str(report)]
        for k, val in o.items():
            if val is not None:
                argv += [f"--{k}", val]
        for flag, pin, default, name in (("--expect-code-sha256", expect_code, "wrapper", "expect-code.json"),
                                         ("--expect-fixval-code-sha256", expect_fixval, "fixval", "expect-fixval.json")):
            if pin is None:
                continue
            value = {"wrapper": self.code, "fixval": self.fixval}[pin] if isinstance(pin, str) else pin
            path = self.d / name
            path.write_text(json.dumps(value))
            argv += [flag, str(path)]
        if repeats is not None:
            argv += ["--repeats", str(repeats), "--expect-repeats-sha256", repeats_sha or sha(Path(repeats).read_bytes())]
        argv += list(raw)
        p = subprocess.run([sys.executable, "-I", "-B", "-c", SHIM, str(HERE), str(self.roster),
                            sha(self.roster.read_bytes()), str(self.repo), *argv],
                           capture_output=True, text=True, timeout=120)
        rep = json.loads(report.read_text()) if report.exists() else None
        return p, rep

    def a(self, **kw):
        """The pins as verify() holds them, for the in-process check_free_fixfree tests."""
        ns = argparse.Namespace(klass=self.klass, definition="135", expect_roster_sha256=sha(self.roster_raw),
                                expect_input_manifest_sha256=self.inputs, expect_validation_sha256=VALIDATION,
                                expect_validation_rerun_sha256=RERUN, _fixval_code=dict(self.fixval))
        for k, val in kw.items():
            setattr(ns, k, val)
        return ns

    def main_record(self, stem):
        row = self.rows[self.stems.index(stem)]
        return r.b_record(v.Root(self.root), row["done"], row["done_sha256"], "the run record")


class BaseF(unittest.TestCase):
    member = "ll5d_ar23_stat_52"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classverF-"))
        self.f = FixtureF(self.d)
        self.reps = self.f.write_repeats([self.f.witness("ll5d_ar23_stat_51"), self.f.witness("ll5d_g18_stat_51")])

    def tearDown(self):
        shutil.rmtree(self.d)

    def ok(self, **kw):
        p, rep = self.f.run(repeats=self.reps, **kw)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return rep

    def failed(self, needle, member=None, n_failed=1, **kw):
        member = member or f"{self.member}.npz"
        p, rep = self.f.run(repeats=self.reps, **kw)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        self.assertIn(member, rep["failed"], rep["failed"])
        self.assertIn(needle, rep["failed"][member])
        self.assertEqual(len(rep["failed"]), n_failed, rep["failed"])
        return rep

    def refused(self, needle, repeats=True, **kw):
        p, rep = self.f.run(repeats=self.reps if repeats else None, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(needle, p.stderr)
        self.assertIsNone(rep)
        self.assertFalse((self.d / "report.json").exists())

    def in_process(self, needle, run, row=None, a=None):
        with self.assertRaises(v.Incomplete) as cm:
            x.check_free_fixfree(run, row or self.f.row_of(self.member), a or self.f.a(), self.f.entries)
        self.assertIn(needle, str(cm.exception))

    def rec(self):
        return self.f.main_record(self.member)


class T1Complete(BaseF):
    def test_a_complete_fixfree_class_passes(self):
        rep = self.ok()
        self.assertEqual((rep["kind"], rep["mode"]), ("B", "fixfree-135"))
        self.assertEqual(rep["C-COMPLETE"]["n_verified"], 4)
        self.assertEqual((rep["validation_sha256"], rep["validation_rerun_sha256"]), (VALIDATION, RERUN))
        self.assertEqual(rep["fixval_code_sha256"], self.f.fixval)
        self.assertEqual({m["definition"] for m in rep["members"].values()}, {"135"})
        self.assertEqual({m["mode"] for m in rep["members"].values()}, {"reference-free"})
        self.assertTrue(rep["C-REPEAT"]["pass"], rep["C-REPEAT"])
        self.assertEqual(len(rep["repeats"]), 2)
        self.assertEqual(rep["code_sha256"], self.f.code)

    def test_the_fixture_record_is_fixfreemodes_and_ens_ll5d_bs(self):
        """Every key R3-R5 read is in the record the real FixFreeMode.record() and finish_run wrote."""
        run = self.rec()
        for key in ("mode", "definition", "class", "role", "writer", "writer_argv", "roster_sha256", "roster_rows",
                    "input_manifest_sha256", "inputs", "validation", "code_guard", "inputs_after", "side_files",
                    "validation_kind", "fixval_code_sha256", "completeness_forwarding", "dir_census"):
            self.assertIn(key, run)
        self.assertEqual(run["fixval_code_sha256"], fv.fixval_code_digests())
        self.assertEqual((run["validation_kind"], run["completeness_forwarding"]), (fv.MODE, fv.FORWARDING))
        x.check_free_fixfree(run, self.f.row_of(self.member), self.f.a(), self.f.entries)

    def test_the_modules_constants_are_fixval_cores(self):
        self.assertEqual((x.FIX_KIND, x.FORWARDING), (fv.MODE, fv.FORWARDING))
        self.assertEqual(x.FIX_KIND, fix.fv.MODE)

    def test_without_a_witness_c_repeat_fails(self):
        p, rep = self.f.run(repeats=None)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertFalse(rep["C-REPEAT"]["pass"])

    def test_a_missing_member_is_incomplete_never_substituted(self):
        self.f.write(rows=self.f.rows[:3])
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(rep["missing"], ["ll5d_g18_stat_52.npz"])
        self.assertFalse(rep["C-COMPLETE"]["pass"])

    def test_a_member_outside_the_roster_is_refused(self):
        extra = self.f.invocation("ll5d_ar23_stat_99", 9, "main/task-9/ll5d_ar23_stat_99")
        self.f.write(rows=self.f.rows + [extra])
        self.refused("are not roster members of LL5D null roles")

    def test_the_report_is_exclusive_and_a_refusal_writes_none(self):
        (self.d / "report.json").write_text("{}")
        p, _ = self.f.run(repeats=self.reps, fresh=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("exists", p.stderr)
        self.assertEqual((self.d / "report.json").read_text(), "{}")


class T6Report(BaseF):
    """Read 1, MAJOR 1: no report is left after REFUSED, and an existing report is never replaced."""

    def main(self, *patches):
        code, fixv = self.d / "c.json", self.d / "f.json"
        code.write_text(json.dumps(self.f.code))
        fixv.write_text(json.dumps(self.f.fixval))
        argv = ["--kind", "B", "--class", KLASS, "--definition", "135", "--manifest", str(self.f.manifest),
                "--expect-manifest-sha256", sha(self.f.manifest.read_bytes()), "--root", str(self.f.root),
                "--roster", str(self.f.roster_path), "--expect-roster-sha256", sha(self.f.roster_raw),
                "--input-manifest", str(self.f.inputs_path), "--expect-input-manifest-sha256", self.f.inputs,
                "--expect-validation-sha256", VALIDATION, "--expect-validation-rerun-sha256", RERUN,
                "--expect-code-sha256", str(code), "--expect-fixval-code-sha256", str(fixv),
                "--repeats", str(self.reps), "--expect-repeats-sha256", sha(self.reps.read_bytes()),
                "--report", str(self.out)]
        with base.mock.patch.object(v, "ROSTER", self.f.roster), \
                base.mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                base.mock.patch.object(r, "TRACKED_REPO", self.f.repo), base.mock.patch("sys.stdout"), \
                base.mock.patch("sys.stderr"):
            for pt in patches:
                pt.start()
            try:
                return x.main(argv)
            finally:
                for pt in patches:
                    pt.stop()

    def setUp(self):
        super().setUp()
        self.out_dir = self.d / "reports"
        self.out_dir.mkdir()
        self.out = self.out_dir / "report.json"

    def test_in_process_main_passes(self):
        self.assertEqual(self.main(), 0)
        self.assertEqual(json.loads(self.out.read_text())["C-COMPLETE"]["n_verified"], 4)
        self.assertEqual(sorted(p.name for p in self.out_dir.iterdir()), ["report.json"])

    def test_a_close_failure_leaves_no_report(self):
        """Only the report's exclusive open is wrapped; its close fails after a complete write."""
        real, closed = open, []

        class CloseFails:
            def __init__(self, fh):
                self.fh = fh

            def __enter__(self):
                return self

            def write(self, text):
                return self.fh.write(text)

            def flush(self):
                return self.fh.flush()

            def fileno(self):
                return self.fh.fileno()

            def __exit__(self, *exc):
                self.fh.close()
                closed.append(1)
                raise OSError("close failed")

        def opener(path, mode="r", *a, **kw):
            fh = real(path, mode, *a, **kw)
            return CloseFails(fh) if "x" in mode else fh
        self.assertEqual(self.main(base.mock.patch.object(x, "open", opener, create=True)), 2)
        self.assertEqual(closed, [1])                                    # the report's close was reached and failed
        self.assertEqual(list(self.out_dir.iterdir()), [])

    def test_an_fsync_failure_leaves_no_report(self):
        seen = []

        def fsync(fd):
            seen.append(fd)
            raise OSError("fsync failed")
        self.assertEqual(self.main(base.mock.patch.object(x.os, "fsync", fsync)), 2)
        self.assertEqual(len(seen), 1)
        self.assertEqual(list(self.out_dir.iterdir()), [])

    def test_a_report_appearing_after_the_check_is_never_replaced(self):
        """main's lexists check passes, then the path appears before the write: the exclusive open refuses and the
        other file stays as it was."""
        real_verify = x.verify

        def verify(a):
            report = real_verify(a)
            self.out.write_text("other")
            return report
        self.assertEqual(self.main(base.mock.patch.object(x, "verify", verify)), 2)
        self.assertEqual(self.out.read_text(), "other")
        self.assertEqual(sorted(p.name for p in self.out_dir.iterdir()), ["report.json"])

    def test_the_writer_passes_verify_guards_audit_hook(self):
        """set new's class verdict runs in process under verify_guard's sys.addaudithook, which refuses os.link and
        process launch outright and any write outside VDIR/out (read 1's first fix used os.link: every guarded run
        would have exited 4). The guard as COMMITTED at this checkout's HEAD runs its own hook, with its OUT_ROOT on a
        temporary out directory, over publish_report's three paths: a write, an existing report, a failed write."""
        top = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             check=True).stdout.strip()
        rel = Path(HERE).resolve().relative_to(Path(top).resolve()).parent / "verify-arrays-20261211" / "verify_guard.py"
        guard = subprocess.run(["git", "-C", top, "show", f"HEAD:{rel.as_posix()}"], capture_output=True, check=True).stdout
        gdir, out = self.d / "guard", self.d / "vdir" / "out"
        gdir.mkdir()
        out.mkdir(parents=True)
        (gdir / "verify_guard.py").write_bytes(guard)
        probe = (
            "import json, os, sys; from pathlib import Path\n"
            "sys.path.insert(0, sys.argv[1]); import class_verify_fixfree as x\n"
            "sys.path.insert(0, sys.argv[2]); import verify_guard as g\n"
            "out = Path(os.path.realpath(sys.argv[3])); g.OUT_ROOT.append(str(out)); sys.addaudithook(g.hook)\n"
            "res = {}\n"
            "x.publish_report(out / 'a.json', '{}\\n')\n"
            "try:\n    x.publish_report(out / 'a.json', 'other')\nexcept FileExistsError:\n    res['exists'] = 'refused'\n"
            "try:\n    x.publish_report(out / 'b.json', '\\ud800')\nexcept UnicodeEncodeError:\n    res['bad'] = 'refused'\n"
            "res['blocked'] = list(g.BLOCKED); res['files'] = sorted(os.listdir(out))\n"
            "res['a'] = (out / 'a.json').read_text(); print(json.dumps(res))\n")
        p = subprocess.run([sys.executable, "-I", "-B", "-c", probe, str(HERE), str(gdir), str(out)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual(res, {"exists": "refused", "bad": "refused", "blocked": [], "files": ["a.json"], "a": "{}\n"})
        self.assertIn('"os.link"', guard.decode())                     # the hook this test runs does refuse links


class T0Options(BaseF):
    def test_the_kind_must_be_b_and_the_declarations(self):
        self.refused("the FixFree mode verifies (B) classes only", kind="A")
        self.refused("the FixFree mode verifies (B) classes only", **{"class": "laterals"})
        self.refused("is not one of the declaration's", **{"class": "no such class"})

    def test_the_definition_must_be_135(self):
        self.refused("the FixFree mode is for definition 135, not '139'", definition="139")

    def test_every_option_but_repeats_is_required(self):
        base_argv = ["--kind", "B", "--class", KLASS, "--definition", "135", "--manifest", "m",
                     "--expect-manifest-sha256", "0" * 64, "--root", "r", "--roster", "t", "--expect-roster-sha256",
                     "0" * 64, "--input-manifest", "i", "--expect-input-manifest-sha256", "0" * 64,
                     "--expect-validation-sha256", "0" * 64, "--expect-validation-rerun-sha256", "0" * 64,
                     "--expect-code-sha256", "c", "--expect-fixval-code-sha256", "f", "--report", "o"]
        x.parse(base_argv)
        for k in range(0, len(base_argv), 2):
            with self.subTest(option=base_argv[k]):
                with self.assertRaises(SystemExit):
                    with base.mock.patch("sys.stderr"):
                        x.parse(base_argv[:k] + base_argv[k + 2:])

    def test_each_pin_must_be_64_hex(self):
        for opt in ("expect_roster_sha256", "expect_input_manifest_sha256", "expect_validation_sha256",
                    "expect_validation_rerun_sha256"):
            with self.subTest(opt=opt):
                self.refused(f"--{opt.replace('_', '-')} is not 64 hex", **{opt: "7" * 63})

    def test_the_code_pins_must_be_maps_of_digests(self):
        for kw, needle in ((dict(expect_code={}), "--expect-code-sha256 is not"),
                           (dict(expect_code={"a.py": "xyz"}), "--expect-code-sha256 is not"),
                           (dict(expect_fixval=[]), "--expect-fixval-code-sha256 is not"),
                           (dict(expect_fixval={"fixval_core.py": "1" * 63}), "--expect-fixval-code-sha256 is not")):
            with self.subTest(kw=kw):
                self.refused(needle, **kw)

    def test_repeats_and_its_pin_go_together(self):
        """Read 1, MINOR 3: both directions, and a table at another digest."""
        p, rep = self.f.run(repeats=None, expect_repeats_sha256="0" * 64)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("--repeats and --expect-repeats-sha256 go together", p.stderr)
        p, rep = self.f.run(repeats=None, raw=["--repeats", str(self.reps)])
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("--repeats and --expect-repeats-sha256 go together", p.stderr)
        self.refused("the repeats table", repeats_sha="9" * 64)

    def test_verify_leaves_the_callers_namespace_alone(self):
        a = argparse.Namespace(klass=KLASS, kind="B", definition="139")
        before = dict(vars(a))
        with self.assertRaises(v.Refused):
            x.verify(a)
        self.assertEqual(vars(a), before)

    def test_verify_sets_its_own_fields_on_a_copy(self):
        """Refused at the manifest pin, after verify() has set its private fields (_entries, _fixval_code,
        _release_rows): the caller's namespace still holds none of them."""
        code, fixv = self.d / "c.json", self.d / "f.json"
        code.write_text(json.dumps(self.f.code))
        fixv.write_text(json.dumps(self.f.fixval))
        a = x.parse(["--kind", "B", "--class", KLASS, "--definition", "135", "--manifest", str(self.f.manifest),
                     "--expect-manifest-sha256", "9" * 64, "--root", str(self.f.root), "--roster",
                     str(self.f.roster_path), "--expect-roster-sha256", sha(self.f.roster_raw), "--input-manifest",
                     str(self.f.inputs_path), "--expect-input-manifest-sha256", self.f.inputs,
                     "--expect-validation-sha256", VALIDATION, "--expect-validation-rerun-sha256", RERUN,
                     "--expect-code-sha256", str(code), "--expect-fixval-code-sha256", str(fixv),
                     "--report", str(self.d / "r.json")])
        before = dict(vars(a))
        with base.mock.patch.object(v, "ROSTER", self.f.roster), \
                base.mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                base.mock.patch.object(r, "TRACKED_REPO", self.f.repo):
            with self.assertRaises(v.Refused) as cm:
                x.verify(a)
        self.assertIn("the manifest", str(cm.exception))
        self.assertEqual(vars(a), before)

    def test_the_input_manifest_and_manifest_pins_bind(self):
        self.refused("the input manifest", expect_input_manifest_sha256="9" * 64)
        self.refused("the manifest", manifest_sha="9" * 64)
        doc = json.loads(self.f.inputs_path.read_text())
        doc["definition"] = "139"                                  # read 1, MINOR 3: the definition alone changed
        bad = self.d / "bad-inputs.json"
        bad.write_text(json.dumps(doc, indent=1) + "\n")
        p, _ = self.f.run(repeats=self.reps, input_manifest=str(bad), expect_input_manifest_sha256=sha(bad.read_bytes()))
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("REFUSED: Refused: the input manifest: ", p.stderr)
        self.assertIn("139", p.stderr)


class T1Roster(BaseF):
    def test_the_roster_pin_binds(self):
        self.refused(f"not {'7' * 64}", expect_roster_sha256="7" * 64)

    def test_the_roster_must_be_tracked_at_its_blob(self):
        self.f.roster_path.write_bytes(self.f.roster_raw + b"135\tLL5D null roles\tll5d_b\tll5d_g18_stat_7\t" +
                                       b"a" * 64 + b"\n")
        raw = self.f.roster_path.read_bytes()
        p, rep = self.f.run(repeats=self.reps, expect_roster_sha256=sha(raw))
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("C-PINS: the roster tables/new-roster.tsv is not a regular file tracked", p.stderr)
        self.assertNotIn("139", p.stderr)

    def test_a_linked_roster_is_refused_in_this_modes_words(self):
        """roster139's O_NOFOLLOW refusal, worded --roster (this module's option), never --roster-139."""
        real = self.f.roster_path.with_name("real-roster.tsv")
        self.f.roster_path.rename(real)
        self.f.roster_path.symlink_to(real.name)
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("REFUSED: Refused: --roster ", p.stderr)
        self.assertIn("without following a link", p.stderr)
        self.assertNotIn("139", p.stderr)

    def test_a_row_naming_a_release_product_is_refused_whatever_its_class(self):
        for line in (f"135\t{KLASS}\tll5d_b\tll5d_ar23_stat_1\t{'a' * 64}",       # the validation's own product
                     f"139\tC_seed\ts5p_numerics\tll5d_ar23_toy_all_9\t{'b' * 64}"):
            with self.subTest(line=line):
                self.f.set_roster(self.f.synthetic_roster(extra=[line]))
                self.refused("name a product the release roster lists")

    def test_a_roster_without_the_class_is_refused(self):
        self.f.set_roster(self.f.synthetic_roster(rows=[f"135\tLL5D toys\tll5d_b\tll5d_ar23_toy_9\t{'a' * 64}"]))
        self.refused("the roster has no rows of 'LL5D null roles' at definition 135")

    def test_the_rows_of_another_definition_are_not_members(self):
        self.f.set_roster(self.f.synthetic_roster(rows=[
            f"139\t{KLASS}\tll5d_b\t{s}\t{cap.argv_sha256(f_argv(s, '/w/' + s))}" for s in STEMS]
            + [f"135\t{KLASS}\tll5d_b\tll5d_ar23_stat_51\t{cap.argv_sha256(f_argv('ll5d_ar23_stat_51', '/w'))}"]))
        self.refused("are not roster members of LL5D null roles")

    def test_a_stem_listed_twice_is_refused(self):
        s = STEMS[0]
        self.f.set_roster(self.f.synthetic_roster(extra=[
            f"135\t{KLASS}\tll5d_c\t{s}\t{cap.argv_sha256(f_argv(s, '/w'))}"]))
        self.refused("the roster lists ll5d_ar23_stat_51 twice")

    def test_a_manifest_row_with_a_reference_or_a_column_is_refused(self):
        for key, needle in (("reference_sha256", "manifest line 3: a FixFree member has no saved reference"),
                            ("column_sha256", "manifest line 3: a (B) member has no column"),
                            ("column", "manifest line 3: a (B) member has no column")):
            with self.subTest(key=key):
                rows = copy.deepcopy(self.f.rows)
                rows[0][key] = "a" * 64
                self.f.write(rows=rows)
                p, rep = self.f.run(repeats=self.reps)
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                self.assertIn(needle, p.stderr)
                self.f.write()


class T3Record(BaseF):
    def test_each_record_field_fails_alone(self):
        row = self.f.row_of(self.member)
        cases = {"mode": ("reproduction", "not 'reference-free'"),
                 "definition": ("139", "definition is '139'"),
                 "class": ("LL5D toys", "class is 'LL5D toys'"),
                 "writer": ("ll5d_c", "writer is 'll5d_c'"),
                 "roster_sha256": ("9" * 64, "roster_sha256"),
                 "input_manifest_sha256": ("9" * 64, "input_manifest_sha256"),
                 "roster_rows": ([row, row], "roster_rows"),
                 "role": ("control", "role is 'control'"),
                 "inputs_after": ({"pass": False}, "inputs_after did not pass")}
        for key, (value, needle) in cases.items():
            with self.subTest(key=key):
                run = self.rec()
                run[key] = value
                self.in_process(needle, run)

    def test_a_saved_reference_at_any_depth_fails(self):
        for where in ("top", "code_guard", "side"):
            with self.subTest(where=where):
                run = self.rec()
                {"top": run, "code_guard": run["code_guard"], "side": run["side_files"][0]}[where][
                    "reference_sha256"] = "a" * 64
                self.in_process("names a saved reference", run)

    def test_one_invocation_one_member(self):
        run = self.rec()
        run["side_files"] = run["side_files"] * 2
        self.in_process("is not ONE entry", run)
        run = self.rec()
        run["side_files"][0]["product"] = "ll5d_ar23_stat_51.npz"
        self.in_process("is not ONE entry", run)

    def test_the_argv_is_bound_by_its_recomputed_digest(self):
        run = self.rec()
        run["writer_argv"] = [a if a != "32" else "16" for a in run["writer_argv"]]
        self.in_process("writer_argv hashes to", run)
        run = self.rec()
        run["writer_argv"] = "unfold"
        self.in_process("is not a list of strings", run)

    def test_the_out_directory_is_the_members(self):
        """argv_sha256 replaces --out: the directory's basename is bound here."""
        run = self.rec()
        run["writer_argv"] = f_argv(self.member, "/pscratch/x/main/task-1/ll5d_ar23_stat_51")
        self.in_process("--out is not the member's directory ll5d_ar23_stat_52", run)
        run["writer_argv"] = f_argv(self.member, "/pscratch/x/main/task-1/ll5d_ar23_stat_52") + ["--out=/y"]
        self.in_process("names --out 2 times", run)

    def test_truth_role_and_items_write_the_member(self):
        """A roster row whose argv digest is of ANOTHER item (a roster bug): the digest passes, the item fails."""
        stem = self.member
        for kw, needle in ((dict(items="53"), "writes ll5d_ar23_stat_53, not ll5d_ar23_stat_52"),
                           (dict(role="control"), "writes ll5d_ar23_control_52"),
                           (dict(extra=("--role", "stat")), "does not name ONE --role"),
                           (dict(extra=("--items=52",)), "does not name ONE --items")):
            with self.subTest(kw=kw):
                argv = f_argv(stem, f"/w/main/task-1/{stem}", **kw)
                row = dict(self.f.row_of(stem), task_argv_sha256=cap.argv_sha256(argv))
                run = self.rec()
                run["writer_argv"], run["roster_rows"] = argv, [row]
                self.in_process(needle, run, row=row)

    def test_c_input(self):
        run = self.rec()
        run["inputs"] = {}
        self.in_process("matched no inputs", run)
        run = self.rec()
        run["inputs"][P + "bkg_dump.npz"] = "9" * 64
        self.in_process("is not the pinned input manifest's", run)
        run = self.rec()
        del run["inputs"][P + "flux_table.json"]
        self.in_process("which its inputs do not record", run)

    def test_a_repo_relative_argv_input_needs_its_absolute_key(self):
        """Read 1, MINOR 2: set new's argv names wrapper files repo-relative (argv_root None) and the wrapper records
        them by absolute path; the fixture's --pins is one. Its key removed, C-INPUT fails."""
        run = self.rec()
        self.assertIn(PINS_REL, run["writer_argv"])
        self.assertIn(DEPLOY + PINS_REL, run["inputs"])
        x.check_free_fixfree(run, self.f.row_of(self.member), self.f.a(), self.f.entries)
        del run["inputs"][DEPLOY + PINS_REL]
        self.in_process(f"names the pinned input {PINS_REL}, which its inputs do not record", run)

    def test_the_side_meta_is_fixfreemodes(self):
        """The fixture's side meta takes the input pin from FixFreeMode.side_meta_extra(), as UnionCapture does."""
        self.assertEqual(self.f.fixmode(self.member).side_meta_extra(), {"input_manifest_sha256": self.f.inputs})

    def test_a_record_field_fails_its_member_end_to_end(self):
        self.f.redo(self.member, role="seed")
        self.failed("role is 'seed'")

    def test_the_side_meta_carries_135_and_the_pin(self):
        for changes, needle in (({"definition": "139"}, "the side's meta definition is '139'"),
                                ({"input_manifest_sha256": "9" * 64}, "the side's meta input_manifest_sha256"),
                                ({"reference_sha256": "a" * 64}, "names a saved reference")):
            with self.subTest(changes=changes):
                self.f.redo(self.member, side_meta=changes)
                self.failed(needle)
                self.setUp()

    def test_a_product_whose_meta_says_another_definition_fails(self):
        self.f.redo(self.member, product_meta={"definition": "139"})
        self.failed("the product's meta definition is '139'")


class T2OneRunOneMember(BaseF):
    def test_one_side_file_cannot_count_for_two_members(self):
        rows = [dict(row) for row in self.f.rows]
        rows[1]["side"], rows[1]["side_sha256"] = rows[0]["side"], rows[0]["side_sha256"]
        self.f.write(rows=rows)
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("its side_sha256 is also member(s) ['ll5d_ar23_stat_52.npz']'s",
                      rep["failed"]["ll5d_ar23_stat_51.npz"])

    def test_one_product_cannot_count_for_two_members(self):
        rows = [dict(row) for row in self.f.rows]
        rows[1]["product_sha256"] = rows[0]["product_sha256"]
        self.f.write(rows=rows)
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("its product_sha256 is also member(s)", rep["failed"]["ll5d_ar23_stat_51.npz"])

    def test_one_product_identity_cannot_count_for_two_members(self):
        """A member re-made with another member's arrays (another file, the same identity) fails with it."""
        self.f.redo(self.member, values_k=0, job="1001", product_meta={"tag": "ll5d_ar23_stat_51"})
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("its product_identity_sha256 is also member(s) ['ll5d_ar23_stat_52.npz']'s",
                      rep["failed"]["ll5d_ar23_stat_51.npz"])


class T5FixSamecode(BaseF):
    def test_each_code_guard_field_fails_alone(self):
        cases = {"pass": (False, "code_guard did not pass"),
                 "kind": ("reference-free", "not a FIX validation's C-SAMECODE"),
                 "validation": ({"done": "/x", "sha256": VALIDATION}, "is not code_guard's"),
                 "rerun": ({"sha256": "9" * 64, "products": ["a.npz"]}, "--expect-validation-rerun-sha256"),
                 "files": ({}, "names no producer file set")}
        for key, (value, needle) in cases.items():
            with self.subTest(key=key):
                run = self.rec()
                run["code_guard"][key] = value
                self.in_process(needle, run)
        for missing in ("kind", "rerun", "files"):
            with self.subTest(missing=missing):
                run = self.rec()
                del run["code_guard"][missing]
                self.in_process("", run)
        run = self.rec()
        run["code_guard"] = None
        self.in_process("code_guard did not pass", run)

    def test_the_rerun_must_have_compared_products_and_files_be_digests(self):
        for rerun_products in ([], None, [1]):
            with self.subTest(products=rerun_products):
                run = self.rec()
                run["code_guard"]["rerun"]["products"] = rerun_products
                self.in_process("compared no products", run)
        run = self.rec()
        run["code_guard"]["files"] = {"nd-unfolding/ll5d_b.py": "abc"}
        self.in_process("names no producer file set", run)

    def test_the_validation_pins_bind(self):
        run = self.rec()
        self.in_process("at --expect-validation-sha256", run, a=self.f.a(expect_validation_sha256="9" * 64))
        self.in_process("at --expect-validation-rerun-sha256", run, a=self.f.a(expect_validation_rerun_sha256="9" * 64))
        run["validation"] = dict(run["validation"], done="/elsewhere")
        self.in_process("is not code_guard's", run)

    def test_fixfreemodes_own_fields_fail_alone(self):
        for key, value in (("validation_kind", None), ("validation_kind", "reproduction"),
                           ("fixval_code_sha256", {}), ("completeness_forwarding", "s5c_unfold.unfold")):
            with self.subTest(key=key, value=value):
                run = self.rec()
                run[key] = value
                self.in_process(f"{key} is", run)

    def test_the_fixval_pin_trap_a_full_tree_map_is_not_the_deployed_one(self):
        """ens-build, 2026-12-18 (KNOWN_ISSUES 156): the sparse deploy negates fixval/ens_data_fix.py, so a real
        record's fixval_code_sha256 has 4 files. A pin with one file more or fewer than the record's fails."""
        run = self.rec()
        fewer = {k: val for k, val in self.f.fixval.items() if k != "ens_data_fix.py"}
        self.assertEqual(len(fewer), len(self.f.fixval) - 1)
        self.in_process("fixval_code_sha256 is", run, a=self.f.a(_fixval_code=fewer))
        p, rep = self.f.run(repeats=self.reps, expect_fixval=fewer)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(len(rep["failed"]), 4, rep["failed"])

    def test_a_guard_change_fails_its_member_end_to_end(self):
        self.f.redo(self.member, guard_changes={"kind": None})
        self.failed("not a FIX validation's C-SAMECODE")

    def test_samecode_uniform_and_expected(self):
        code = dict(self.f.code)
        code[next(iter(code))] = "9" * 64
        p, rep = self.f.run(repeats=self.reps, expect_code=code)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("is not --expect-code-sha256's", rep["code_error"])
        self.f.redo(self.member, side_meta={"code_sha256": code})
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("more than one code set", rep["code_error"])


class T6Repeat(BaseF):
    def test_a_witness_whose_record_fails_covers_nothing(self):
        bad = self.f.witness("ll5d_g18_stat_52", guard_changes={"kind": None})
        reps = self.f.write_repeats([self.f.witness("ll5d_ar23_stat_51", tag="-b"), bad])
        p, rep = self.f.run(repeats=reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertIn("ll5d_g18_stat_52.npz@repeat/task-3/ll5d_g18_stat_52", rep["C-REPEAT"]["failed"])
        self.assertIn("not a FIX validation's", rep["C-REPEAT"]["failed"]["ll5d_g18_stat_52.npz@repeat/task-3/"
                                                                          "ll5d_g18_stat_52"])
        self.assertFalse(rep["C-REPEAT"]["pass"])
        self.assertNotIn("ll5d_g18_stat_52.npz", [w["member"] for w in rep["repeats"]])

    def test_a_witness_product_with_another_definition_fails(self):
        """F51 is equivalent: the release check_witness already rejects this witness (its side meta differs)."""
        bad = self.f.witness("ll5d_g18_stat_52", product_meta={"definition": "139"})
        reps = self.f.write_repeats([self.f.witness("ll5d_ar23_stat_51", tag="-b"), bad])
        p, rep = self.f.run(repeats=reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(len(rep["C-REPEAT"]["failed"]), 1, rep["C-REPEAT"])
        self.assertIn("the witness's side file or column is not the member's bit for bit",
                      next(iter(rep["C-REPEAT"]["failed"].values())))

    def test_a_failed_witness_on_the_only_path_of_a_node_leaves_it_missing(self):
        """Read 1, MINOR 3: one member alone on its node, its only witness failing R5: coverage is recomputed and
        names that node."""
        self.f.redo("ll5d_g18_stat_52", node="nid00300")
        bad = self.f.witness("ll5d_g18_stat_52", node="nid00400", tag="-c", guard_changes={"kind": None})
        reps = self.f.write_repeats([self.f.witness("ll5d_ar23_stat_51", tag="-b"), bad])
        p, rep = self.f.run(repeats=reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertEqual(rep["C-REPEAT"]["missing_nodes"], ["nid00300"])

    def test_a_witness_on_the_members_node_fails(self):
        reps = self.f.write_repeats([self.f.witness("ll5d_ar23_stat_51", node="nid00100", tag="-b")])
        p, rep = self.f.run(repeats=reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertFalse(rep["C-REPEAT"]["pass"])


@unittest.skipUnless((base.REPO / REAL_ROSTER).exists() and v.ROSTER.exists(),
                     "the set-new or release roster is not at its repository path (a mutant mirror)")
class RealInputs(unittest.TestCase):
    """The committed set-new roster against the real release roster, through the module's own reads."""

    def test_the_real_set_new_roster_passes_r1(self):
        raw = committed(REAL_ROSTER)
        got = x.tracked_roster(base.REPO / REAL_ROSTER, sha(raw))
        self.assertEqual(got, raw)
        members = x.roster_rows(raw, KLASS)
        self.assertEqual(len(members), 3900)
        release = v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster")
        self.assertEqual({f"{s}.npz" for s in r.roster_stems(raw)} & r.release_names(release), set())
        self.assertEqual({m["writer"] for m in members.values()}, {"ll5d_b"})
        self.assertEqual({parts(m["stem"])[1] for m in members.values()}, {"stat"})
        self.assertEqual(len({m["task_argv_sha256"] for m in members.values()}), 3900)
        self.assertEqual(v.KIND[KLASS], "B")

    def test_the_validation_product_is_a_release_product_so_c_noref_would_refuse_it(self):
        release = v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster")
        self.assertIn("ll5d_ar23_stat_1.npz", r.release_names(release))

    def test_the_imported_modules_are_unchanged(self):
        """This module changes neither verifier: their bytes are main's at the branch base."""
        for name in ("class_verify_roster139.py", "ensemble_class_verify.py"):
            with self.subTest(name=name):
                rel = HERE.relative_to(base.REPO).as_posix() + f"/{name}"
                self.assertEqual((HERE / name).read_bytes(), committed(rel))


if __name__ == "__main__":
    unittest.main()
