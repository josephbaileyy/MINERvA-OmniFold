#!/usr/bin/env python3
"""Harness for eavail139_b3_job.py (binding 2's cases carried, plus verify and redump): every step kind, its STOPs, and the pre-flight's binding-2 additions.

Each case builds a namespace under a temp dir with a fake JSON-contract tool, a fake dump script and a fake
protected path, then runs the driver's main() in-process with SLURM_JOB_ID set and a compute-like host. No NERSC.
"""
import hashlib
import json
import os
import platform
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eavail139_b3_job as job  # noqa: E402

ENV = {"SLURM_JOB_ID": "1"}
HOST = "nid001"

FAKE_TOOL = textwrap.dedent('''
    import json, os, sys
    sc = json.loads(os.environ["B2_SCENARIO"])
    a = sys.argv[1:]
    mode = a[0]
    def arg(k):
        return a[a.index(k) + 1]
    if mode == "copy":
        src, dst = arg("--src"), arg("--dst")
        data = open(src, "rb").read()
        open(dst, "wb").write(data)
        import hashlib
        sha = hashlib.sha256(data).hexdigest()
        moved = sc.get("copy_moved", False)
        rec = {"mode": "copy", "dst": dst, "sha256": sha, "atime_changed": [src] if moved else [],
               "reads": [{"path": src, "atime_changed": moved, "opener": "read_noatime",
                          "before": {"atime_ns": 1}, "after": {"atime_ns": 2 if moved else 1}}]}
        open(dst + ".eavail139.json", "w").write(json.dumps(rec))
        print(json.dumps({"mode": "copy", "sha256": sha, "atime_changed": rec["atime_changed"]}))
    elif mode == "npz":
        dump, omni, out = arg("--dump"), arg("--omnifile"), arg("--out")
        open(out, "wb").write(b"v2:" + open(dump, "rb").read())
        import hashlib
        sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
        g = {"mtime_ns": 1, "ctime_ns": 1, "size": 1, "ino": 1, "dev": 1}
        rp = sc.get("patch_read_path", omni)
        r = {"path": rp, "atime_changed": True, "opener": sc.get("opener", "ROOT"),
             "before": dict(g, atime_ns=1), "after": dict(g, atime_ns=2)}
        rec = {"mode": "npz", "out": out, "out_sha256": sha, "atime_changed": [rp], "reads": [r]}
        open(out + ".eavail139.json", "w").write(json.dumps(rec))
        print(json.dumps({"mode": "npz", "out": out, "out_sha256": sha, "atime_changed": [rp]}))
    elif mode == "check":
        pins = json.load(open(arg("--pins")))
        print(json.dumps({"mode": "check", "pins": pins, "atime_changed": []}))
    elif mode == "sigkill":
        import signal
        os.kill(os.getpid(), signal.SIGKILL)
    elif mode == "badrc":
        print(json.dumps({"verdict": "EQUAL", "atime_changed": []}))
        sys.exit(4)
    else:   # cexact
        out = arg("--out")
        verdict = sc.get("verdict", "EQUAL")
        rec = {"verdict": verdict, "atime_changed": [], "reads": [{"path": arg("--cv"), "atime_changed": False,
                                                                   "before": {}, "after": {}}]}
        open(out, "w").write(json.dumps(rec))
        print(json.dumps({"verdict": verdict, "atime_changed": []}))
        sys.exit(0 if verdict == "EQUAL" else 3)
''')

FAKE_DUMP = textwrap.dedent('''
    import hashlib, json, os, sys
    import numpy as np
    sc = json.loads(os.environ["B2_SCENARIO"])
    a = sys.argv[1:]
    def arg(k):
        return a[a.index(k) + 1]
    open(os.environ["B2_MARK"], "w").write("ran")
    out, bkg = arg("--out"), arg("--out-bkg")
    np.savez_compressed(out, MCgen=np.arange(6, dtype=np.float32).reshape(2, 3))
    npz_sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
    arrs = dict(bkg_reco=np.ones((2, 5)), bkg_w=np.ones(2), bkg_nd=np.zeros(3),
                meta=json.dumps({"seconds": 1.0, "npz_sha256": "0" * 64 if sc.get("bad_meta") else npz_sha}))
    if sc.get("drop_bkg_reco"):
        arrs.pop("bkg_reco")
    np.savez_compressed(bkg, **arrs)
    if sc.get("touch_input"):
        os.utime(arg("--omnifile"), ns=(1, 1))
    sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
    print(json.dumps({"npz": out, "npz_sha256": "0" * 64 if sc.get("bad_sha") else sha}))
''')


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


class Rig:
    def __init__(self, scenario=None):
        self.root = Path(tempfile.mkdtemp()).resolve()
        r = self.root
        self.ns = r / "ns"
        for d in ("out", "stage", "deploy", "cfs", "prot"):
            (self.ns / d if d in ("out", "stage", "deploy") else r / d).mkdir(parents=True)
        self.tool = self.ns / "deploy" / "tool.py"; self.tool.write_text(FAKE_TOOL)
        self.dump = self.ns / "deploy" / "dump.py"; self.dump.write_text(FAKE_DUMP)
        self.prot = r / "prot" / "protected.npz"; self.prot.write_bytes(b"protected")
        self.pl = self.ns / "deploy" / "protected-list.txt"; self.pl.write_text(f"# list\n{self.prot}\n")
        self.cfs = r / "cfs" / "omni_E.root"; self.cfs.write_bytes(b"omnifile-bytes" * 100)
        self.mark = r / "dump-ran"
        os.environ["B2_SCENARIO"] = json.dumps(scenario or {})
        os.environ["B2_MARK"] = str(self.mark)

    def cfg(self, steps, pilot=True):
        ns = str(self.ns)
        return {"schema": "eavail139-b3/1", "pilot": pilot, "python": os.path.realpath(sys.executable),
                "python_version": platform.python_version(), "compute_host_prefix": "nid",
                "pscratch_root": str(self.root), "ns": ns, "out": f"{ns}/out", "stage_dir": f"{ns}/stage",
                "cfs_dir": str(self.root / "cfs"),
                "protected": [str(self.prot)], "protected_list_file": str(self.pl),
                "protected_list_sha256": sha(self.pl), "root_opener": "ROOT",
                "code": {str(self.tool): sha(self.tool), str(self.dump): sha(self.dump)}, "steps": steps, "env": {}}

    def staged(self):
        return f"{self.ns}/stage/omni_E.root"

    def stage_step(self, want=None):
        return {"name": "stage-E", "kind": "stage", "src": str(self.cfs), "dst": self.staged(),
                "sha256": want or sha(self.cfs), "outputs": [self.staged()]}

    def copy_step(self):
        dst = f"{self.ns}/stage/copy.npz"
        return {"name": "copy-cv", "kind": "tool", "tool": str(self.tool), "tool_cwd": str(self.root),
                "argv": ["copy", "--src", str(self.prot), "--dst", dst], "outputs": [dst],
                "receipt": dst + ".eavail139.json", "out_field": "sha256", "protected_reads": [str(self.prot)]}

    def dump_step(self, drop=None, outside=False):
        ns = str(self.ns)
        argv = ["lateral", "--omnifile", self.staged(), "--cv-npz", f"{ns}/stage/copy.npz",
                "--mcfile", f"{ns}/stage/mc.root", "--out", f"{ns}/out/lat_E.npz", "--out-bkg", f"{ns}/out/lat_E_bkg.npz"]
        if drop:
            i = argv.index(drop); del argv[i:i + 2]
        if outside:
            argv[argv.index("--mcfile") + 1] = str(self.prot)
        return {"name": "dump-E", "kind": "dump", "tool": str(self.dump), "tool_cwd": str(self.root), "argv": argv,
                "outputs": [f"{ns}/out/lat_E.npz", f"{ns}/out/lat_E_bkg.npz"]}

    def write_cfg(self, cfg):
        p = self.root / "config.json"; p.write_text(json.dumps(cfg)); return str(p)

    def run(self, steps, pilot=True, **kw):
        cfg = self.cfg(steps, pilot)
        cfg.update(kw)
        return job.main([self.write_cfg(cfg)], env=ENV, host=HOST)

    def stop(self):
        p = self.ns / "out" / "STOP.txt"
        return p.read_text() if p.exists() else ""


def input_steps(r):
    """Three stage steps that create the dump's inputs (the omnifile copy, the CV-npz and MC stand-ins)."""
    return [r.stage_step(),
            dict(r.stage_step(), name="stage-cv", dst=f"{r.ns}/stage/copy.npz", outputs=[f"{r.ns}/stage/copy.npz"]),
            dict(r.stage_step(), name="stage-mc", dst=f"{r.ns}/stage/mc.root", outputs=[f"{r.ns}/stage/mc.root"])]


class TestStage(unittest.TestCase):
    def test_stage_copies_and_checks_sha(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step()]), 0)
        self.assertEqual(sha(r.staged()), sha(r.cfs))

    def test_stage_sha_mismatch_stops_and_removes_copy(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step(want="0" * 64)]), job.STOP)
        self.assertIn("not the recorded", r.stop())
        self.assertFalse(os.path.lexists(r.staged()))

    def test_stage_never_overwrites(self):
        r = Rig()
        Path(r.staged()).write_bytes(b"old")
        self.assertEqual(r.run([r.stage_step()]), job.PREFLIGHT)      # stage dir not empty / output exists
        self.assertEqual(Path(r.staged()).read_bytes(), b"old")

    def test_stage_code_never_lists_or_walks(self):
        src = (HERE / "eavail139_b3_job.py").read_text()
        body = src[src.index("def step_stage"):src.index("def step_dump")]
        for bad in ("listdir", "scandir", "glob", "walk("):
            self.assertNotIn(bad, body)


class TestCopy(unittest.TestCase):
    def test_copy_clean(self):
        r = Rig()
        self.assertEqual(r.run([r.copy_step()]), 0)

    def test_copy_moved_atime_is_an_incident_stop(self):
        r = Rig({"copy_moved": True})
        self.assertEqual(r.run([r.copy_step()]), job.STOP)
        self.assertIn("INCIDENT", r.stop())


class TestDump(unittest.TestCase):
    def _with_inputs(self, r, dump):
        """The stage dir must be empty at pre-flight, so the dump's three inputs come from stage steps in the run."""
        return r.run(input_steps(r) + [dump])

    def test_dump_clean(self):
        r = Rig()
        self.assertEqual(self._with_inputs(r, r.dump_step()), 0, r.stop())
        self.assertTrue(r.mark.exists())

    def test_missing_mcfile_refuses_before_exec(self):
        r = Rig()
        self.assertEqual(self._with_inputs(r, r.dump_step(drop="--mcfile")), job.STOP)
        self.assertIn("protected defaults must never be reached", r.stop())
        self.assertFalse(r.mark.exists())

    def test_missing_cv_npz_refuses_before_exec(self):
        r = Rig()
        self.assertEqual(self._with_inputs(r, r.dump_step(drop="--cv-npz")), job.STOP)
        self.assertFalse(r.mark.exists())

    def test_path_outside_namespace_refuses_before_exec(self):
        r = Rig()
        self.assertEqual(self._with_inputs(r, r.dump_step(outside=True)), job.STOP)
        self.assertIn("not under the namespace", r.stop())
        self.assertFalse(r.mark.exists())

    def test_printed_sha_must_match_file(self):
        r = Rig({"bad_sha": True})
        self.assertEqual(self._with_inputs(r, r.dump_step()), job.STOP)
        self.assertIn("printed npz_sha256", r.stop())

    def test_input_changed_during_dump_stops(self):
        r = Rig({"touch_input": True})
        self.assertEqual(self._with_inputs(r, r.dump_step()), job.STOP)
        self.assertIn("changed during the dump", r.stop())


class TestCnullBkg(unittest.TestCase):
    def test_cnull_pass_and_pilot_stop(self):
        r = Rig()
        st = r.stage_step()
        ok = {"name": "cnull", "kind": "cnull", "npz": r.staged(), "expect_sha256": sha(r.cfs)}
        self.assertEqual(r.run([st, ok]), 0)
        r = Rig()
        bad = dict(ok, expect_sha256="1" * 64, npz=r.staged())
        self.assertEqual(r.run([r.stage_step(), bad], pilot=True), job.STOP)
        self.assertIn("PILOT C-NULL FAILED", r.stop())
        r = Rig()
        self.assertEqual(r.run([r.stage_step(), dict(bad, npz=r.staged())], pilot=False), job.STOP)
        self.assertNotIn("PILOT", r.stop())

    def test_bkgrec_records_arrays(self):
        r = Rig()
        steps = input_steps(r) + [
                 r.dump_step(),
                 {"name": "bkg-E", "kind": "bkgrec", "bkg": f"{r.ns}/out/lat_E_bkg.npz", "npz": f"{r.ns}/out/lat_E.npz",
                  "out_json": f"{r.ns}/out/lat_E_bkg.arrays.json", "outputs": [f"{r.ns}/out/lat_E_bkg.arrays.json"]}]
        self.assertEqual(r.run(steps), 0, r.stop())
        rec = json.loads(Path(f"{r.ns}/out/lat_E_bkg.arrays.json").read_text())
        self.assertEqual(sorted(rec["arrays"]), ["bkg_nd", "bkg_reco", "bkg_w", "meta"])
        self.assertIn("R1", rec["reason"])


class TestPatchExemptAndCexact(unittest.TestCase):
    def _patch(self, r):
        ns = str(r.ns)
        steps = [r.stage_step(),
                 {"name": "patch-E", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                  "argv": ["npz", "--dump", r.staged(), "--omnifile", r.staged(), "--out", f"{ns}/out/lat_E_v2.npz"],
                  "outputs": [f"{ns}/out/lat_E_v2.npz"], "receipt": f"{ns}/out/lat_E_v2.npz.eavail139.json",
                  "out_field": "out_sha256", "exempt_root_inputs": [r.staged()]}]
        return r, steps

    def test_exempt_staged_root_read_passes(self):
        r, steps = self._patch(Rig())
        self.assertEqual(r.run(steps), 0, r.stop())
        log = json.loads((r.ns / "out" / "steps.json").read_text())
        self.assertTrue(log[-1].get("root_atime_moved"))

    def test_non_exempt_root_read_stops(self):
        r, steps = self._patch(Rig({"patch_read_path": "/elsewhere/file.root"}))
        self.assertEqual(r.run(steps), job.STOP)

    def test_wrong_opener_stops(self):
        r, steps = self._patch(Rig({"opener": "uproot"}))
        self.assertEqual(r.run(steps), job.STOP)

    def test_exempt_input_outside_stage_refused_at_preflight(self):
        r, steps = self._patch(Rig())
        steps[1]["exempt_root_inputs"] = [str(r.cfs)]
        self.assertEqual(r.run(steps), job.PREFLIGHT)

    def test_check_pins_come_from_patch_receipt(self):
        r, steps = self._patch(Rig())
        v2 = f"{r.ns}/out/lat_E_v2.npz"
        steps.append({"name": "check", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                      "argv": ["check", "--pins", f"{r.ns}/out/pins-check.json", v2],
                      "pins": {v2: {"from_step": "patch-E", "field": "out_sha256"}},
                      "pins_file": f"{r.ns}/out/pins-check.json",
                      "consumes": [{"step": "patch-E", "field": "out", "out": v2}]})
        self.assertEqual(r.run(steps), 0, r.stop())
        self.assertEqual(json.loads(Path(f"{r.ns}/out/pins-check.json").read_text())[v2], sha(v2))

    def test_cexact_differ_stops(self):
        r = Rig({"verdict": "DIFFER"})
        step = {"name": "cexact-E", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                "argv": ["cexact", "--cv", "/x", "--out", f"{r.ns}/out/cexact-E.json"],
                "receipt": f"{r.ns}/out/cexact-E.json", "require_verdict": "EQUAL"}
        self.assertEqual(r.run([step]), job.STOP)


class TestUnstage(unittest.TestCase):
    def test_unstage_removes_the_stage_steps_copy(self):
        r = Rig()
        un = {"name": "unstage-E", "kind": "unstage", "path": r.staged(), "of_step": "stage-E"}
        self.assertEqual(r.run([r.stage_step(), un]), 0, r.stop())
        self.assertFalse(os.path.lexists(r.staged()))
        self.assertTrue(r.cfs.exists())                       # the CFS source is never touched

    def test_unstage_without_a_clean_stage_stops(self):
        r = Rig()
        other = dict(r.stage_step(), name="stage-X", dst=f"{r.ns}/stage/other.root", outputs=[f"{r.ns}/stage/other.root"])
        un = {"name": "unstage-E", "kind": "unstage", "path": r.staged(), "of_step": "stage-E"}
        self.assertEqual(r.run([other, un]), job.STOP)
        self.assertIn("not the copy", r.stop())

    def test_unstage_refuses_a_replaced_file_and_keeps_it(self):
        r = Rig()
        # replace the staged copy between stage and unstage: a new inode at the same path
        steps = input_steps(r)
        cfg = r.cfg(steps + [{"name": "unstage-E", "kind": "unstage", "path": r.staged(), "of_step": "stage-E"}])
        orig = job.step_unstage

        def swapped(cfg_, s_, produced, log):
            os.unlink(r.staged()); Path(r.staged()).write_bytes(b"omnifile-bytes" * 100)
            return orig(cfg_, s_, produced, log)
        job.step_unstage = swapped
        try:
            rc = job.main([r.write_cfg(cfg)], env=ENV, host=HOST)
        finally:
            job.step_unstage = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("ino/dev/size/mtime/ctime differ", r.stop())
        self.assertTrue(os.path.lexists(r.staged()))


class TestGapsFromMutation(unittest.TestCase):
    """Cases added for mutants that survived the first mutation run."""

    def test_a_stray_file_in_the_stage_dir_refuses(self):
        r = Rig()
        (r.ns / "stage" / "stray.txt").write_text("x")             # not a planned output
        self.assertEqual(r.run([r.stage_step()]), job.PREFLIGHT)

    def test_stage_never_truncates_an_existing_destination(self):
        r = Rig()
        Path(r.staged()).write_bytes(b"old")
        log = [{}]
        with self.assertRaises(FileExistsError):
            job.step_stage(r.cfg([]), r.stage_step(), log)
        self.assertEqual(Path(r.staged()).read_bytes(), b"old")

    def test_a_non_zero_tool_exit_stops_even_with_good_json(self):
        r = Rig()
        step = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root), "argv": ["badrc"]}
        self.assertEqual(r.run([step]), job.STOP)
        self.assertIn("exited 4", r.stop())

    def test_the_verdict_is_checked_when_its_rc_is_allowed(self):
        r = Rig({"verdict": "DIFFER"})
        step = {"name": "cexact-E", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                "argv": ["cexact", "--cv", "/x", "--out", f"{r.ns}/out/cexact-E.json"],
                "receipt": f"{r.ns}/out/cexact-E.json", "require_verdict": "EQUAL", "ok_rc": [0, 3]}
        self.assertEqual(r.run([step]), job.STOP)
        self.assertIn("verdict 'DIFFER'", r.stop())

    def test_a_from_step_pin_without_consumes_stops(self):
        r = Rig()
        ns = str(r.ns)
        v2 = f"{ns}/out/lat_E_v2.npz"
        steps = [r.stage_step(),
                 {"name": "patch-E", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                  "argv": ["npz", "--dump", r.staged(), "--omnifile", r.staged(), "--out", v2],
                  "outputs": [v2], "receipt": v2 + ".eavail139.json", "out_field": "out_sha256",
                  "exempt_root_inputs": [r.staged()]},
                 {"name": "check", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                  "argv": ["check", "--pins", f"{ns}/out/pins-check.json", v2],
                  "pins": {v2: {"from_step": "patch-E", "field": "out_sha256"}},
                  "pins_file": f"{ns}/out/pins-check.json"}]          # no "consumes"
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("needs patch-E's checked receipt", r.stop())


class TestRead1Fixes(unittest.TestCase):
    """Cases for read b2-r1's blockers B1, B2 and B6."""

    def test_b2_stage_carries_the_source_mtime(self):
        r = Rig()
        os.utime(r.cfs, ns=(1_700_000_000_000_000_000, 1_600_000_000_000_000_000))
        self.assertEqual(r.run([r.stage_step()]), 0, r.stop())
        self.assertEqual(os.stat(r.staged()).st_mtime_ns, 1_600_000_000_000_000_000)
        log = json.loads((r.ns / "out" / "steps.json").read_text())
        self.assertEqual(log[0]["mtime_ns_carried"], 1_600_000_000_000_000_000)

    def test_b6_dump_refuses_an_input_no_step_produced(self):
        r = Rig()
        # only the omnifile is staged in this run; the CV-npz and MC paths are files nobody produced
        steps = [r.stage_step(), r.dump_step()]
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("not a file a clean earlier step of this run produced", r.stop())
        self.assertFalse(r.mark.exists())

    def test_b1_preflight_refusal_writes_nothing_into_an_unvalidated_out(self):
        r = Rig()
        target = r.root / "elsewhere"; target.mkdir()
        os.rmdir(r.ns / "out"); os.symlink(target, r.ns / "out")      # out resolves through a symlink
        self.assertEqual(r.run([r.stage_step()]), job.PREFLIGHT)
        self.assertEqual(os.listdir(target), [])                      # no STOP.txt / steps.json written there


class TestRead1Majors(unittest.TestCase):
    def test_m10_a_bare_read_row_is_refused(self):
        r = Rig({"verdict": "EQUAL"})
        step = {"name": "cexact-E", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                "argv": ["cexact", "--cv", "/x", "--out", f"{r.ns}/out/cexact-E.json"],
                "receipt": f"{r.ns}/out/cexact-E.json", "require_verdict": "EQUAL"}
        orig = job.receipt_checks

        def bare(cfg, s_, body):
            rec = json.loads(Path(s_["receipt"]).read_text()); rec["reads"] = [{"atime_changed": False}]
            Path(s_["receipt"]).unlink(); Path(s_["receipt"]).write_text(json.dumps(rec))
            return orig(cfg, s_, body)
        job.receipt_checks = bare
        try:
            self.assertEqual(r.run([step]), job.STOP)
        finally:
            job.receipt_checks = orig
        self.assertIn("lacks its path or before/after", r.stop())

    def test_m16_bkg_meta_must_name_the_npz(self):
        r = Rig({"bad_meta": True})
        steps = input_steps(r) + [r.dump_step(),
                 {"name": "bkg-E", "kind": "bkgrec", "bkg": f"{r.ns}/out/lat_E_bkg.npz", "npz": f"{r.ns}/out/lat_E.npz",
                  "out_json": f"{r.ns}/out/lat_E_bkg.arrays.json", "outputs": [f"{r.ns}/out/lat_E_bkg.arrays.json"]}]
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("is not the sha of", r.stop())


class TestStageBinding(unittest.TestCase):
    def test_m7_dst_must_be_a_declared_output(self):
        r = Rig()
        st = dict(r.stage_step(), outputs=[])
        self.assertEqual(r.run([st]), job.PREFLIGHT)

    def test_m7_src_must_be_a_literal_file_in_the_cfs_dir(self):
        for bad in ("relative.root", "/elsewhere/omni_E.root", None):
            r = Rig()
            st = r.stage_step()
            st["src"] = bad if bad != "/elsewhere/omni_E.root" else str(r.root / "other" / "omni_E.root")
            self.assertEqual(r.run([st]), job.PREFLIGHT, bad)
        r = Rig()
        st = r.stage_step(); st["src"] = str(r.root / "cfs" / ".." / "cfs" / "omni_E.root")
        self.assertEqual(r.run([st]), job.PREFLIGHT)


class TestRead1Grok(unittest.TestCase):
    def test_g5_meta_sha_is_of_the_utf8_text(self):
        r = Rig()
        steps = input_steps(r) + [r.dump_step(),
                 {"name": "bkg-E", "kind": "bkgrec", "bkg": f"{r.ns}/out/lat_E_bkg.npz", "npz": f"{r.ns}/out/lat_E.npz",
                  "out_json": f"{r.ns}/out/lat_E_bkg.arrays.json", "outputs": [f"{r.ns}/out/lat_E_bkg.arrays.json"]}]
        self.assertEqual(r.run(steps), 0, r.stop())
        rec = json.loads(Path(f"{r.ns}/out/lat_E_bkg.arrays.json").read_text())
        with np.load(f"{r.ns}/out/lat_E_bkg.npz", allow_pickle=False) as z:
            text = str(np.asarray(z["meta"]).item())
        self.assertEqual(rec["arrays"]["meta"]["text_sha256_utf8"], hashlib.sha256(text.encode()).hexdigest())

    def test_g10_a_missing_bkg_array_stops(self):
        r = Rig({"drop_bkg_reco": True})
        steps = input_steps(r) + [r.dump_step(),
                 {"name": "bkg-E", "kind": "bkgrec", "bkg": f"{r.ns}/out/lat_E_bkg.npz", "npz": f"{r.ns}/out/lat_E.npz",
                  "out_json": f"{r.ns}/out/lat_E_bkg.arrays.json", "outputs": [f"{r.ns}/out/lat_E_bkg.arrays.json"]}]
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("not exactly bkg_nd, bkg_reco, bkg_w, meta", r.stop())

    def test_g6_stage_records_a_matching_readback(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step()]), 0, r.stop())
        log = json.loads((r.ns / "out" / "steps.json").read_text())
        self.assertEqual(log[0]["readback_sha256"], log[0]["sha256"])

    def test_g6_a_bad_readback_stops_and_removes(self):
        r = Rig()
        orig = job.sha256_nofollow

        def lying(p, code=job.STOP):
            return "f" * 64 if str(p).endswith("omni_E.root") else orig(p, code)
        job.sha256_nofollow = lying
        try:
            self.assertEqual(r.run([r.stage_step()]), job.STOP)
        finally:
            job.sha256_nofollow = orig
        self.assertIn("read back", r.stop())
        self.assertFalse(os.path.lexists(r.staged()))


FAKE_REDUMP = textwrap.dedent('''
    import sys, numpy as np
    a = sys.argv[1:]
    out = a[a.index("--out") + 1]
    np.savez_compressed(out, MCgen=np.zeros((2, 5), np.float32), eavail_pion_mass_mev=np.float64(139.57))
''')


class TestVerifyRedump(unittest.TestCase):
    def rig(self):
        r = Rig()
        self.reused = r.root / "reused" ; self.reused.mkdir()
        self.dump = self.reused / "lat_x.npz"; self.dump.write_bytes(b"old-dump")
        self.omni = self.reused / "omni_x.root"; self.omni.write_bytes(b"omni")
        self.redump = r.ns / "deploy" / "nn_dump.py"; self.redump.write_text(FAKE_REDUMP)
        return r

    def verify(self, p, want=None):
        return {"name": f"verify-{p.name}", "kind": "verify", "path": str(p), "sha256": want or sha(p)}

    def redump_step(self, r, mc, drop=None, mass="139.57"):
        argv = ["--omnifile", str(self.omni), "--mcfile", mc, "--axes", "eavail,q3,W",
                "--out", f"{r.ns}/out/redump.npz", "--eavail-pion-mass-mev", mass]
        if drop:
            i = argv.index(drop); del argv[i:i + 2]
        return {"name": "redump-x", "kind": "redump", "tool": str(self.redump), "tool_cwd": str(r.root), "argv": argv}

    def test_verify_passes_and_mismatch_or_missing_refuses(self):
        r = self.rig()
        self.assertEqual(r.run([self.verify(self.dump)]), 0, r.stop())
        r = self.rig()
        self.assertEqual(r.run([self.verify(self.dump, "0" * 64)]), job.STOP)
        self.assertIn("not its pinned", r.stop())
        r = self.rig()
        gone = self.reused / "gone.npz"
        self.assertEqual(r.run([{"name": "v", "kind": "verify", "path": str(gone), "sha256": "1" * 64}]), job.STOP)
        self.assertIn("never a fallback", r.stop())

    def test_redump_needs_verified_inputs_and_explicit_mcfile(self):
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [self.verify(self.omni), dict(r.stage_step(), name="stage-mc", dst=mc, outputs=[mc]),
                 self.redump_step(r, mc)]
        self.assertEqual(r.run(steps), 0, r.stop())
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [dict(r.stage_step(), name="stage-mc", dst=mc, outputs=[mc]), self.redump_step(r, mc)]   # omni unverified
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("not a file this run verified or produced", r.stop())
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [self.verify(self.omni), dict(r.stage_step(), name="stage-mc", dst=mc, outputs=[mc]),
                 self.redump_step(r, mc, drop="--mcfile")]
        self.assertEqual(r.run(steps), job.STOP)
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [self.verify(self.omni), dict(r.stage_step(), name="stage-mc", dst=mc, outputs=[mc]),
                 self.redump_step(r, mc, mass="135")]
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("at 139.57", r.stop())


    def test_unit_shas_are_resolved_from_earlier_steps_or_refused(self):
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [self.verify(self.omni), dict(r.stage_step(), name="stage-mc", dst=mc, outputs=[mc]),
                 self.redump_step(r, mc),
                 {"name": "equiv-x", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                  "argv": ["cexact", "--cv", "__PATCHED_SHA__", "--x", "__REDUMP_SHA__", "--out", f"{r.ns}/out/eq.json"],
                  "receipt": f"{r.ns}/out/eq.json", "require_verdict": "EQUAL",
                  "unit": {"patched_sha": "a" * 64, "redump_from": "redump-x"}}]
        self.assertEqual(r.run(steps), 0, r.stop())
        r = self.rig()
        steps = [{"name": "equiv-x", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                  "argv": ["cexact", "--cv", "__PATCHED_SHA__", "--out", f"{r.ns}/out/eq.json"],
                  "receipt": f"{r.ns}/out/eq.json", "unit": {"patched_sha": "a" * 64, "redump_from": "redump-missing"}}]
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("is not available", r.stop())


    def test_a_signal_killed_step_is_a_family_refusal(self):
        r = Rig()
        step = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root), "argv": ["sigkill"]}
        self.assertEqual(r.run([step]), job.STOP)
        self.assertIn("killed by signal 9", r.stop())
        self.assertFalse((r.ns / "out" / "SHA256SUMS").exists())


class TestPreflight(unittest.TestCase):
    def test_namespace_related_to_protected_refused(self):
        r = Rig()
        cfg = r.cfg([r.stage_step()])
        cfg["protected"] = [str(r.ns)]
        r.pl.write_text(f"{r.ns}\n"); cfg["protected_list_sha256"] = sha(r.pl)
        self.assertEqual(job.main([r.write_cfg(cfg)], env=ENV, host=HOST), job.PREFLIGHT)

    def test_unknown_kind_refused(self):
        r = Rig()
        self.assertEqual(r.run([{"name": "x", "kind": "shell"}]), job.PREFLIGHT)

    def test_not_in_slurm_refused(self):
        r = Rig()
        self.assertEqual(job.main([r.write_cfg(r.cfg([r.stage_step()]))], env={}, host=HOST), job.PREFLIGHT)

    def test_config_stage_sha_must_be_hex(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step(want="nothex")]), job.USAGE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
