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

ENV = {"SLURM_JOB_ID": "1", "EAV139_EXPECT_ENV_SHA256": "none"}
HOST = "nid001"

FAKE_TOOL = textwrap.dedent('''
    import json, os, sys
    sc = json.loads(os.environ["B2_SCENARIO"])
    a = sys.argv[1:]
    mode = a[0]
    def arg(k):
        return a[a.index(k) + 1]
    def ident(p, at):
        try:
            st = os.lstat(p)
            return {"ino": st.st_ino, "dev": st.st_dev, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                    "ctime_ns": st.st_ctime_ns, "atime_ns": at}
        except FileNotFoundError:
            return {"ino": 1, "dev": 1, "size": 1, "mtime_ns": 1, "ctime_ns": 1, "atime_ns": at}
    if mode == "copy":
        src, dst = arg("--src"), arg("--dst")
        data = open(src, "rb").read()
        open(dst, "wb").write(data)
        import hashlib
        sha = hashlib.sha256(data).hexdigest()
        moved = sc.get("copy_moved", False)
        rec = {"mode": "copy", "dst": dst, "sha256": sha, "atime_changed": [src] if moved else [],
               "reads": [{"path": src, "atime_changed": moved, "opener": "read_noatime",
                          "before": ident(src, 1), "after": ident(src, 2 if moved else 1)}]}
        open(dst + ".eavail139.json", "w").write(json.dumps(rec))
        print(json.dumps({"mode": "copy", "sha256": sha, "atime_changed": rec["atime_changed"]}))
    elif mode == "npz":
        dump, omni, out = arg("--dump"), arg("--omnifile"), arg("--out")
        open(out, "wb").write(b"v2:" + open(dump, "rb").read())
        import hashlib
        sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
        rp = sc.get("patch_read_path", omni)
        b = ident(rp, 1)
        if sc.get("patch_fake_ident"):
            b = dict(b, ino=b["ino"] + 12345)
        r = {"path": rp, "atime_changed": True, "opener": sc.get("opener", "ROOT"),
             "before": b, "after": dict(b, atime_ns=2)}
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
    elif mode == "equiv":
        out = arg("--out")
        rec = {"mode": "equiv", "verdict": "PASS", "argv": a, "atime_changed": [],
               "reads": [{"path": out, "atime_changed": False, "before": ident(out, 1), "after": ident(out, 1)}]}
        open(out, "w").write(json.dumps(rec))
        print(json.dumps({"verdict": "PASS", "atime_changed": []}))
    elif mode == "rc5":
        sys.stderr.write("[COV2D] left something" + chr(10) + "[ATIME] /p moved" + chr(10))
        sys.exit(5)
    elif mode == "envdump":
        print(json.dumps({"atime_changed": [], "env": {k: v for k, v in os.environ.items() if k.startswith("PYTHON")}}))
    else:   # cexact
        out = arg("--out")
        verdict = sc.get("verdict", "EQUAL")
        dg = {t: {"rows": 3, "sha256": "ab" * 32} for t in ("mc_signal_reco", "mc_truth_denom")}
        paths = [p for p in (arg("--lateral") if "--lateral" in a else None, arg("--cv")) if p]
        reads = [{"path": p, "atime_changed": False, "before": ident(p, 1), "after": ident(p, 1)} for p in paths]
        if sc.get("cexact_drop_lateral_read"):
            reads = reads[1:]
        if sc.get("cexact_extra_read"):
            reads = reads + [dict(reads[0], path="/elsewhere/extra.root")]
        if sc.get("cexact_empty_identity"):
            reads = [dict(r, before={}, after={}) for r in reads]
        rec = {"mode": "cexact", "lateral": arg("--lateral") if "--lateral" in a else None,
               "verdict": sc.get("receipt_verdict", verdict), "atime_changed": [], "reads": reads,
               "cv_digest": dg, "lateral_digest": dg}
        open(out, "w").write(json.dumps(rec))
        pd = dict(dg, mc_truth_denom={"rows": 4, "sha256": "cd" * 32}) if sc.get("cexact_stdout_digest_differs") else dg
        print(json.dumps({"verdict": verdict, "atime_changed": [], "cv_digest": pd, "lateral_digest": dg}))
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
    if sc.get("multi_meta"):
        arrs["meta"] = np.array(["{}", "{}"])
    np.savez_compressed(bkg, **arrs)
    if sc.get("dup_member"):
        import io, warnings, zipfile
        buf = io.BytesIO(); np.save(buf, np.ones(2))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(bkg, "a") as zf:
                zf.writestr("bkg_w.npy", buf.getvalue())
    if sc.get("touch_input"):
        os.utime(arg("--omnifile"), ns=(1, 1))
    sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
    bsha = hashlib.sha256(open(bkg, "rb").read()).hexdigest()
    print(json.dumps({"npz": out, "npz_sha256": "0" * 64 if sc.get("bad_sha") else sha,
                      "bkg_sha256": "0" * 64 if sc.get("bad_bkg_sha") else bsha}))
''')


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


class Rig:
    def __init__(self, scenario=None):
        self.reused = []                                   # paths a verify step may read (cfg reused_unprotected)
        # the director (2026-12-09): a bare mkdtemp leaked one dir per Rig; the TemporaryDirectory is removed when the
        # Rig is collected (and at interpreter exit at the latest)
        self._td = tempfile.TemporaryDirectory(prefix="eav139-rig-", ignore_cleanup_errors=True)
        self.root = Path(self._td.name).resolve()
        r = self.root
        self.ns = r / "ns"
        for d in ("out", "stage", "deploy", "cfs", "prot"):
            (self.ns / d if d in ("out", "stage", "deploy") else r / d).mkdir(parents=True)
        self.tool = self.ns / "deploy" / "tool.py"; self.tool.write_text(FAKE_TOOL)
        self.dump = self.ns / "deploy" / "dump.py"; self.dump.write_text(FAKE_DUMP)
        self.prot = r / "prot" / "protected.npz"; self.prot.write_bytes(b"protected")
        self.pl = self.ns / "deploy" / "protected-list.txt"; self.pl.write_text(f"# list\n{self.prot}\n")
        self.cfs = r / "cfs" / "runEventLoopOmniFold_5D_MEFHC_active_E.root"; self.cfs.write_bytes(b"omnifile-bytes" * 100)
        self.mark = r / "dump-ran"
        (r / "env" / "conda-meta").mkdir(parents=True)
        for n in ("numpy-2.1.0-py311.json", "root-6.28.10-py311.json", "zlib-1.3.1-0.json"):
            (r / "env" / "conda-meta" / n).write_text("{}")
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
                "code": {str(self.tool): sha(self.tool), str(self.dump): sha(self.dump)}, "steps": steps, "env": {},
                "endpoint": "E", "env_prefix": str(self.root / "env"), "reused_unprotected": list(self.reused)}

    def env_sha(self):
        return hashlib.sha256(("\n".join(sorted(os.listdir(self.root / "env" / "conda-meta"))) + "\n").encode()).hexdigest()

    def env(self, pilot=True):
        return dict(ENV, EAV139_EXPECT_ENV_SHA256="none" if pilot else self.env_sha())

    def staged(self):
        return f"{self.ns}/stage/runEventLoopOmniFold_5D_MEFHC_active_E.root"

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

    def run(self, steps, pilot=True, env=None, **kw):
        cfg = self.cfg(steps, pilot)
        cfg.update(kw)
        return job.main([self.write_cfg(cfg)], env=self.env(pilot) if env is None else env, host=HOST)

    def mc_copy_step(self):
        dst = f"{self.ns}/stage/mc.root"
        return dict(self.copy_step(), name="copy-mc", argv=["copy", "--src", str(self.prot), "--dst", dst],
                    outputs=[dst], receipt=dst + ".eavail139.json")

    def cexact_step(self, ok_rc=None):
        out = f"{self.ns}/out/cexact-E.json"
        st = {"name": "cexact-E", "kind": "tool", "tool": str(self.tool), "tool_cwd": str(self.root),
              "argv": ["cexact", "--lateral", self.staged(), "--cv", str(self.cfs), "--out", out],
              "inputs": [self.staged(), str(self.cfs)], "receipt": out, "require_verdict": "EQUAL"}
        if ok_rc:
            st["ok_rc"] = ok_rc
        return st

    def stop(self):
        p = self.ns / "out" / "STOP.txt"
        return p.read_text() if p.exists() else ""


def input_steps(r):
    """The steps that create the dump's inputs: the omnifile's stage, and the CV-npz and MC copies (as production)."""
    return [r.stage_step(), r.copy_step(), r.mc_copy_step()]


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
        self.assertEqual(r.run([r.stage_step(), r.cexact_step()]), job.STOP)


class TestUnstage(unittest.TestCase):
    def test_unstage_removes_the_stage_steps_copy(self):
        r = Rig()
        un = {"name": "unstage-E", "kind": "unstage", "path": r.staged(), "of_step": "stage-E"}
        self.assertEqual(r.run([r.stage_step(), r.cexact_step(), un]), 0, r.stop())
        self.assertFalse(os.path.lexists(r.staged()))
        self.assertTrue(r.cfs.exists())                       # the CFS source is never touched

    def test_unstage_without_a_clean_stage_stops(self):
        r = Rig()
        un = {"name": "unstage-E", "kind": "unstage", "path": r.staged(), "of_step": "stage-E"}
        self.assertEqual(r.run([r.copy_step(), un]), job.STOP)
        self.assertIn("not the copy", r.stop())

    def test_unstage_refuses_a_replaced_file_and_keeps_it(self):
        r = Rig()
        # replace the staged copy between stage and unstage: a new inode at the same path
        steps = input_steps(r) + [r.cexact_step()]
        cfg = r.cfg(steps + [{"name": "unstage-E", "kind": "unstage", "path": r.staged(), "of_step": "stage-E"}])
        orig = job.step_unstage

        def swapped(cfg_, s_, produced, log):
            os.unlink(r.staged()); Path(r.staged()).write_bytes(b"omnifile-bytes" * 100)
            return orig(cfg_, s_, produced, log)
        job.step_unstage = swapped
        try:
            rc = job.main([r.write_cfg(cfg)], env=r.env(), host=HOST)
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
        self.assertEqual(r.run([r.stage_step(), r.cexact_step(ok_rc=[0, 3])]), job.STOP)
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
        for bad in ("relative.root", "/elsewhere/runEventLoopOmniFold_5D_MEFHC_active_E.root", None):
            r = Rig()
            st = r.stage_step()
            st["src"] = bad if bad != "/elsewhere/runEventLoopOmniFold_5D_MEFHC_active_E.root" else str(r.root / "other" / "runEventLoopOmniFold_5D_MEFHC_active_E.root")
            self.assertEqual(r.run([st]), job.PREFLIGHT, bad)
        r = Rig()
        st = r.stage_step(); st["src"] = str(r.root / "cfs" / ".." / "cfs" / "runEventLoopOmniFold_5D_MEFHC_active_E.root")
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
            return "f" * 64 if str(p).endswith("runEventLoopOmniFold_5D_MEFHC_active_E.root") else orig(p, code)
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
        r.reused = [str(self.dump), str(self.omni), str(self.reused / "gone.npz")]
        return r

    def test_verify_refuses_an_undeclared_path(self):
        r = self.rig(); r.reused = [str(self.omni)]
        self.assertEqual(r.run([self.verify(self.dump)]), job.STOP)
        self.assertIn("not a declared reused unprotected input", r.stop())

    def test_verify_never_opens_a_hard_link_to_a_protected_file(self):
        """read b3-p-r1 BLOCKER 2: a reused path that is the protected file's inode refuses before any open"""
        r = self.rig()
        link = self.reused / "a1_link.npz"; os.link(r.prot, link); r.reused.append(str(link))
        before = os.stat(r.prot).st_atime_ns
        self.assertEqual(r.run([self.verify(link, "0" * 64)]), job.STOP)
        self.assertRegex(r.stop(), r"links|same inode")
        self.assertEqual(os.stat(r.prot).st_atime_ns, before)

    def test_verify_refuses_a_file_with_two_links(self):
        r = self.rig()
        twin = self.reused / "twin.npz"; os.link(self.dump, twin); r.reused.append(str(twin))
        self.assertEqual(r.run([self.verify(twin)]), job.STOP)
        self.assertIn("has 2 links", r.stop())

    def test_verify_refuses_a_symlinked_path(self):
        r = self.rig()
        link = self.reused / "via_link.npz"; os.symlink(self.dump, link); r.reused.append(str(link))
        self.assertEqual(r.run([self.verify(self.dump), {"name": "v2", "kind": "verify", "path": str(link),
                                                         "sha256": sha(self.dump)}]), job.STOP)
        self.assertIn("not a regular file at its realpath", r.stop())

    def test_redump_out_must_be_new_under_out(self):
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        st = self.redump_step(r, mc)
        st["argv"][st["argv"].index("--out") + 1] = f"{r.ns}/stage/redump.npz"
        self.assertEqual(r.run([self.verify(self.omni), r.mc_copy_step(), st]), job.STOP)
        self.assertIn("is not a new file under", r.stop())

    def test_a_reused_input_related_to_a_protected_path_refuses(self):
        r = self.rig(); r.reused.append(str(r.prot))
        self.assertEqual(r.run([self.verify(self.dump)]), job.PREFLIGHT)

    def test_redump_input_changed_during_the_redump_refuses(self):
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        orig = job.run_proc

        def touching(cfg_, s_, argv, cwd):
            out = orig(cfg_, s_, argv, cwd)
            if s_["kind"] == "redump":
                os.utime(self.omni, ns=(1, 1))
            return out
        job.run_proc = touching
        try:
            rc = r.run([self.verify(self.omni), r.mc_copy_step(), self.redump_step(r, mc)])
        finally:
            job.run_proc = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("changed during the re-dump", r.stop())

    def _verified_patch(self, scenario=None):
        r = Rig(scenario or {})
        self.reused = r.root / "reused"; self.reused.mkdir()
        self.dump = self.reused / "lat_x.npz"; self.dump.write_bytes(b"old-dump")
        self.omni = self.reused / "omni_x.root"; self.omni.write_bytes(b"omni")
        r.reused = [str(self.dump), str(self.omni)]
        out = f"{r.ns}/out/lat_x_v2.npz"
        patch = {"name": "patch-x", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                 "argv": ["npz", "--dump", str(self.dump), "--omnifile", str(self.omni), "--out", out],
                 "inputs": [str(self.omni)], "outputs": [out], "receipt": out + ".eavail139.json",   # the fake records one read
                 "out_field": "out_sha256", "exempt_root_inputs": [str(self.omni)]}
        return r, [self.verify(self.dump), self.verify(self.omni), patch]

    def test_r4_a_verified_input_read_at_its_verified_identity_passes(self):
        r, steps = self._verified_patch()
        self.assertEqual(r.run(steps), 0, r.stop())

    def test_r4_a_verified_reader_without_a_receipt_refuses_before_it_runs(self):
        """the director's closure review: no receipt, no recorded read identity, so no run"""
        r, steps = self._verified_patch()
        for k in ("receipt", "out_field"):
            del steps[-1][k]
        orig, ran = job.run_proc, []

        def spy(cfg_, s_, argv, cwd):
            ran.append(s_["name"])
            return orig(cfg_, s_, argv, cwd)
        job.run_proc = spy
        try:
            rc = r.run(steps)
        finally:
            job.run_proc = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("declares no receipt", r.stop())
        self.assertNotIn("patch-x", ran)

    def test_r4_a_receipt_read_of_another_inode_at_a_verified_path_refuses(self):
        """read b3-p-r4 (STOP rule a): the directory swapped and restored around the read; the tool's own recorded
        identity is another inode, though both endpoint checks see the verified one"""
        r, steps = self._verified_patch({"patch_fake_ident": True})
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("is not the file this run verified", r.stop())

    def _patch_reader(self, r):
        return {"name": "t-patch", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root), "argv": ["badrc"],
                "inputs": [str(self.omni)], "receipt": f"{r.ns}/out/t-patch.json"}    # a verified reader needs one

    def test_r3_a_verified_input_rewritten_before_its_reader_refuses(self):
        """read b3-p-r3 item 1: a same-size rewrite after verify, before the patch tool reads it"""
        r = self.rig()
        orig = job.verified_idents

        def rewrite(s_, produced):
            got = orig(s_, produced)
            self.omni.write_bytes(b"OMNI")                          # same size; ctime moves
            return got
        job.verified_idents = rewrite
        try:
            rc = r.run([self.verify(self.omni), self._patch_reader(r)])
        finally:
            job.verified_idents = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("changed since this run verified it", r.stop())

    def test_r3_a_verified_input_changed_while_its_reader_ran_refuses(self):
        r = self.rig()
        orig = job.run_proc

        def touching(cfg_, s_, argv, cwd):
            out = orig(cfg_, s_, argv, cwd)
            if s_["name"] == "t-patch":
                os.utime(self.omni, ns=(1, 1))
            return out
        job.run_proc = touching
        try:
            rc = r.run([self.verify(self.omni), self._patch_reader(r)])
        finally:
            job.run_proc = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("changed while the tool read it", r.stop())

    def test_r3_a_same_size_rewrite_with_mtime_restored_before_the_redump_refuses(self):
        """read b3-p-r2/r3 item 8: only ctime records the rewrite, so the pre-read compare must include it"""
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        orig = job.step_redump

        def rewrite_first(cfg_, s_, produced, log):
            st = os.stat(self.omni)
            self.omni.write_bytes(b"OMNI")
            os.utime(self.omni, ns=(st.st_atime_ns, st.st_mtime_ns))
            return orig(cfg_, s_, produced, log)
        job.step_redump = rewrite_first
        try:
            rc = r.run([self.verify(self.omni), r.mc_copy_step(), self.redump_step(r, mc)])
        finally:
            job.step_redump = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("is not a file this run verified or produced", r.stop())

    def test_a_null_config_is_a_config_refusal(self):
        r = self.rig()
        p = r.root / "null.json"; p.write_text("null")
        try:
            rc = job.main([str(p)], env=r.env(), host=HOST)
        except Exception as e:
            raise self.failureException(f"main let {e!r} escape") from None
        self.assertEqual(rc, job.USAGE)

    def test_verify_records_the_full_identity(self):
        r = self.rig()
        self.assertEqual(r.run([self.verify(self.dump)]), 0, r.stop())
        log = json.loads((r.ns / "out" / "steps.json").read_text())
        self.assertEqual(log[0]["sha256"], sha(self.dump))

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
        steps = [self.verify(self.omni), r.mc_copy_step(),
                 self.redump_step(r, mc)]
        self.assertEqual(r.run(steps), 0, r.stop())
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [r.mc_copy_step(), self.redump_step(r, mc)]   # omni unverified
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("not a file this run verified or produced", r.stop())
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [self.verify(self.omni), r.mc_copy_step(),
                 self.redump_step(r, mc, drop="--mcfile")]
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("argv must be exactly", r.stop())
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [self.verify(self.omni), r.mc_copy_step(),
                 self.redump_step(r, mc, mass="135")]
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("at 139.57", r.stop())


    def test_unit_shas_are_resolved_from_earlier_steps_or_refused(self):
        r = self.rig()
        mc = f"{r.ns}/stage/mc.root"
        steps = [self.verify(self.omni), r.mc_copy_step(),
                 self.redump_step(r, mc),
                 {"name": "equiv-x", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                  "argv": ["equiv", "--patched-sha256", "__PATCHED_SHA__", "--redump-sha256", "__REDUMP_SHA__",
                           "--out", f"{r.ns}/out/eq.json"],
                  "receipt": f"{r.ns}/out/eq.json", "require_verdict": "PASS",
                  "unit": {"patched_sha": "a" * 64, "redump_from": "redump-x"}}]
        self.assertEqual(r.run(steps), 0, r.stop())
        argv = json.loads(Path(f"{r.ns}/out/eq.json").read_text())["argv"]        # the shas reached the tool
        self.assertEqual(argv[argv.index("--patched-sha256") + 1], "a" * 64)
        self.assertEqual(argv[argv.index("--redump-sha256") + 1], sha(f"{r.ns}/out/redump.npz"))
        r = self.rig()
        steps = [{"name": "equiv-x", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                  "argv": ["equiv", "--patched-sha256", "__PATCHED_SHA__", "--out", f"{r.ns}/out/eq.json"],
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
        env = {"EAV139_EXPECT_ENV_SHA256": "none"}                    # everything but the Slurm job id
        self.assertEqual(job.main([r.write_cfg(r.cfg([r.stage_step()]))], env=env, host=HOST), job.PREFLIGHT)
        self.assertFalse((r.ns / "out" / "preflight.json").exists())

    def test_config_stage_sha_must_be_hex(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step(want="nothex")]), job.USAGE)


class TestRead2Fixes(unittest.TestCase):
    """Cases for read b2-r2 (codex's delta closure check): the (A) and (B) items it found OPEN or new."""

    def dump_run(self, scenario=None, extra=()):
        r = Rig(scenario)
        return r, r.run(input_steps(r) + [r.dump_step()] + list(extra))

    def bkg_step(self, r):
        return {"name": "bkg-E", "kind": "bkgrec", "bkg": f"{r.ns}/out/lat_E_bkg.npz", "npz": f"{r.ns}/out/lat_E.npz",
                "out_json": f"{r.ns}/out/lat_E_bkg.arrays.json", "outputs": [f"{r.ns}/out/lat_E_bkg.arrays.json"]}

    # B6: the dump's inputs by full identity, and the copies re-hashed
    def test_b6_a_copy_rewritten_in_place_with_the_same_size_refuses(self):
        r = Rig()
        orig = job.step_dump

        def rewrite(cfg_, s_, log, produced):
            p = Path(f"{r.ns}/stage/copy.npz"); b = p.read_bytes(); p.write_bytes(bytes([b[0] ^ 1]) + b[1:])
            os.utime(p, ns=(os.stat(p).st_atime_ns, produced["copy-cv"]["copy_mtime_ns"]))   # mtime restored
            return orig(cfg_, s_, log, produced)
        job.step_dump = rewrite
        try:
            rc = r.run(input_steps(r) + [r.dump_step()])
        finally:
            job.step_dump = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("not the file its producing step wrote", r.stop())
        self.assertFalse(r.mark.exists())

    def test_b6_a_copy_not_at_its_receipt_sha_refuses(self):
        r = Rig()
        orig = job.step_dump

        def lie(cfg_, s_, log, produced):
            produced["copy-cv"]["copy_sha256"] = "0" * 64
            return orig(cfg_, s_, log, produced)
        job.step_dump = lie
        try:
            rc = r.run(input_steps(r) + [r.dump_step()])
        finally:
            job.step_dump = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("not at its copy receipt's sha256", r.stop())

    # M7: the stage names, and readers bound to the staged inode
    def test_m7_a_stage_src_with_another_basename_refuses(self):
        r = Rig()
        other = r.root / "cfs" / "runEventLoopOmniFold_5D_MEFHC_active_F.root"; other.write_bytes(r.cfs.read_bytes())
        self.assertEqual(r.run([dict(r.stage_step(), src=str(other))]), job.PREFLIGHT)

    def test_m7_a_stage_dst_with_another_name_refuses(self):
        r = Rig()
        dst = f"{r.ns}/stage/other.root"
        self.assertEqual(r.run([dict(r.stage_step(), dst=dst, outputs=[dst])]), job.PREFLIGHT)

    def test_m7_a_read_of_another_inode_at_the_staged_path_refuses(self):
        r, steps = TestPatchExemptAndCexact()._patch(Rig({"patch_fake_ident": True}))
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("not of the file the stage step wrote", r.stop())

    # M10: the C-EXACT record, not stdout alone
    def test_m10_a_receipt_verdict_differ_with_exit_zero_refuses(self):
        r = Rig({"receipt_verdict": "DIFFER"})
        self.assertEqual(r.run([r.stage_step(), r.cexact_step()]), job.STOP)
        self.assertIn("(receipt 'DIFFER')", r.stop())

    def test_m10_a_receipt_missing_the_lateral_read_refuses(self):
        r = Rig({"cexact_drop_lateral_read": True})
        self.assertEqual(r.run([r.stage_step(), r.cexact_step()]), job.STOP)
        self.assertRegex(r.stop(), "not exactly its inputs|records no read of its declared inputs")

    def test_m10_a_receipt_with_an_extra_read_refuses(self):
        r = Rig({"cexact_extra_read": True})
        self.assertEqual(r.run([r.stage_step(), r.cexact_step()]), job.STOP)
        self.assertIn("not exactly its inputs", r.stop())

    def test_m10_empty_identity_records_refuse(self):
        r = Rig({"cexact_empty_identity": True})
        self.assertEqual(r.run([r.stage_step(), r.cexact_step()]), job.STOP)
        self.assertIn("lacks", r.stop())

    def test_m10_a_stdout_differ_with_a_receipt_equal_refuses(self):
        r = Rig({"verdict": "DIFFER", "receipt_verdict": "EQUAL"})
        self.assertEqual(r.run([r.stage_step(), r.cexact_step(ok_rc=[0, 3])]), job.STOP)
        self.assertIn("verdict 'DIFFER' (receipt 'EQUAL')", r.stop())

    def test_m10_printed_and_recorded_digests_must_agree(self):
        r = Rig({"cexact_stdout_digest_differs": True})
        self.assertEqual(r.run([r.stage_step(), r.cexact_step()]), job.STOP)
        self.assertIn("not the printed one", r.stop())

    # M12: unstage needs a clean EQUAL C-EXACT of the same copy
    def test_m12_unstage_without_a_cexact_refuses_and_keeps_the_copy(self):
        r = Rig()
        un = {"name": "unstage-E", "kind": "unstage", "path": r.staged(), "of_step": "stage-E"}
        self.assertEqual(r.run([r.stage_step(), un]), job.STOP)
        self.assertIn("no clean, EQUAL C-EXACT", r.stop())
        self.assertTrue(os.path.lexists(r.staged()))

    # M14: auxiliary STOP files, unexpected exceptions, the OSError listing
    def test_m14_a_failed_stop_cov2d_write_keeps_the_atime_line(self):
        r = Rig()
        orig = job.write_new

        def fail_cov2d(path, text):
            if path.endswith("STOP-COV2D.txt"):
                raise OSError("disk full")
            return orig(path, text)
        job.write_new = fail_cov2d
        try:
            rc = r.run([{"name": "t5", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root), "argv": ["rc5"]}])
        finally:
            job.write_new = orig
        self.assertEqual(rc, job.COV2D)
        self.assertIn("[ATIME] /p moved", r.stop())
        self.assertIn("writing STOP-COV2D.txt failed", r.stop())

    def test_m14_an_unexpected_exception_is_a_stop(self):
        r = Rig()
        orig = job.step_cnull

        def boom(cfg_, s_, log):
            raise RuntimeError("boom")
        job.step_cnull = boom
        try:
            rc = r.run([r.stage_step(), {"name": "cnull", "kind": "cnull", "npz": r.staged(), "expect_sha256": sha(r.cfs)}])
        except RuntimeError as e:                              # escaping main is the defect: a failure, not an ERROR
            raise self.failureException(f"main let {e!r} escape") from None
        finally:
            job.step_cnull = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("unexpected RuntimeError", r.stop())

    def test_m14_an_oserror_outside_a_tool_lists_the_namespace(self):
        r = Rig()
        orig = job.step_cnull

        def oserr(cfg_, s_, log):
            raise OSError("gone")
        job.step_cnull = oserr
        try:
            rc = r.run([r.stage_step(), {"name": "cnull", "kind": "cnull", "npz": r.staged(), "expect_sha256": sha(r.cfs)}])
        finally:
            job.step_cnull = orig
        self.assertEqual(rc, job.OSERR)
        self.assertTrue((r.ns / "out" / "NS-LISTING.json").is_file())

    # M16: the dump's printed bkg sha; duplicate members; N4: a multi-element meta
    def test_m16_a_wrong_printed_bkg_sha_refuses(self):
        r, rc = self.dump_run({"bad_bkg_sha": True})
        self.assertEqual(rc, job.STOP)
        self.assertIn("printed bkg_sha256", r.stop())

    def test_m16_a_bkg_no_dump_printed_refuses(self):
        r = Rig()
        steps = input_steps(r) + [r.dump_step()]
        orig = job.step_bkgrec

        def swapped(cfg_, s_, log, produced=None):
            p = Path(s_["bkg"]); p.write_bytes(p.read_bytes() + b"x")
            return orig(cfg_, s_, log, produced)
        job.step_bkgrec = swapped
        try:
            rc = r.run(steps + [self.bkg_step(r)])
        finally:
            job.step_bkgrec = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("not the bkg a clean dump step of this run printed", r.stop())

    def test_m16_duplicate_bkg_members_refuse(self):
        r = Rig({"dup_member": True})
        self.assertEqual(r.run(input_steps(r) + [r.dump_step(), self.bkg_step(r)]), job.STOP)
        self.assertIn("duplicate members", r.stop())

    def test_n4_a_multi_element_meta_is_a_stop_not_a_crash(self):
        r = Rig({"multi_meta": True})
        self.assertEqual(r.run(input_steps(r) + [r.dump_step(), self.bkg_step(r)]), job.STOP)
        self.assertIn("not a single text", r.stop())

    # B3: the child environment
    def test_b3_startup_hooks_never_reach_a_child(self):
        r = Rig()
        os.environ["PYTHONSTARTUP"] = "/elsewhere/hook.py"
        try:
            rc = r.run([{"name": "envdump", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                         "argv": ["envdump"]}])
        finally:
            del os.environ["PYTHONSTARTUP"]
        self.assertEqual(rc, 0, r.stop())
        env = json.loads((r.ns / "out" / "envdump.stdout.txt").read_text())["env"]
        self.assertNotIn("PYTHONSTARTUP", env)
        self.assertEqual(env.get("PYTHONNOUSERSITE"), "1")

    def test_b3_a_pythonpath_outside_the_env_refuses(self):
        r = Rig()
        os.environ["PYTHONPATH"] = "/elsewhere/site"
        try:
            rc = r.run([r.stage_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, job.PREFLIGHT)

    def test_p_r1_a_startup_hook_on_pythonpath_refuses(self):
        """read b3-p-r1: a sitecustomize.py inside the env, reached through PYTHONPATH, would run before any tool"""
        r = Rig()
        d = r.root / "env" / "lib" / "hooks"; d.mkdir(parents=True); (d / "sitecustomize.py").write_text("x = 1\n")
        os.environ["PYTHONPATH"] = str(d)
        try:
            rc = r.run([r.stage_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, job.PREFLIGHT)

    def test_r4_a_sitecustomize_package_on_pythonpath_refuses(self):
        """read b2-r4 (ported): a sitecustomize package is a startup hook too"""
        import contextlib, io
        r = Rig()
        d = r.root / "env" / "lib" / "hooks"; (d / "sitecustomize").mkdir(parents=True)
        (d / "sitecustomize" / "__init__.py").write_text("x = 1\n")
        os.environ["PYTHONPATH"] = str(d)
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = r.run([r.stage_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("holds ['sitecustomize']", buf.getvalue())

    def test_r4_a_config_that_restores_a_scrubbed_variable_refuses(self):
        r = Rig()
        cfg = r.cfg([r.stage_step()], True)
        cfg["env"] = {"PYTHONSTARTUP": str(r.root / "hook.py")}
        self.assertEqual(job.main([r.write_cfg(cfg)], env=r.env(True), host=HOST), job.PREFLIGHT)

    def test_r3_enospc_on_the_manifest_is_a_stop_with_no_manifest(self):
        r = Rig()
        orig = job.write_new

        def full(path, text):
            if path.endswith("SHA256SUMS.eavail139-partial"):
                raise OSError(28, "No space left on device")
            return orig(path, text)
        job.write_new = full
        try:
            rc = r.run([r.stage_step()])
        finally:
            job.write_new = orig
        self.assertEqual(rc, job.STOP)
        self.assertFalse((r.ns / "out" / "SHA256SUMS").exists())
        self.assertIn("SHA256SUMS could not be written", r.stop())

    def test_r3_a_failed_unlink_after_publication_is_not_a_stop(self):
        r = Rig()
        orig = job.os.unlink

        def no_unlink(path, *a, **k):
            if str(path).endswith("SHA256SUMS.eavail139-partial"):
                raise OSError(5, "Input/output error")
            return orig(path, *a, **k)
        job.os.unlink = no_unlink
        try:
            rc = r.run([r.stage_step()])
        finally:
            job.os.unlink = orig
        self.assertEqual(rc, 0, r.stop())
        self.assertTrue((r.ns / "out" / "SHA256SUMS").exists())

    def test_r2_a_manifest_made_by_another_writer_is_never_replaced(self):
        """read b3-p-r2: publication is exclusive; a SHA256SUMS that appears before it is kept and the run STOPs"""
        r = Rig()
        orig = job.write_new
        seen = []

        def racing(path, text):
            if path.endswith("SHA256SUMS.eavail139-partial"):
                seen.append(path)
                orig(os.path.join(os.path.dirname(path), "SHA256SUMS"), "other\n")
            return orig(path, text)
        job.write_new = racing
        try:
            rc = r.run([r.stage_step()])
        finally:
            job.write_new = orig
        self.assertTrue(seen)
        self.assertEqual(rc, job.STOP)
        self.assertEqual((r.ns / "out" / "SHA256SUMS").read_text(), "other\n")

    def test_p_r1_a_receipt_must_record_reading_every_declared_input(self):
        """read b3-p-r1: a receipt whose only read is its own output is no evidence of its step"""
        r = Rig()
        eq = f"{r.ns}/out/eq.json"
        step = {"name": "equiv-x", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.root),
                "argv": ["equiv", "--out", eq], "receipt": eq, "require_verdict": "PASS", "inputs": [str(r.cfs)]}
        self.assertEqual(r.run([step]), job.STOP)
        self.assertIn("records no read of its declared inputs", r.stop())

    def test_b3_a_pythonpath_inside_the_env_passes(self):
        r = Rig()
        os.environ["PYTHONPATH"] = str(r.root / "env" / "lib")
        try:
            rc = r.run([r.stage_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, 0, r.stop())

    # M15: the conda package set
    def test_m15_the_pilot_records_the_env_sha(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step()]), 0, r.stop())
        pf = json.loads((r.ns / "out" / "preflight.json").read_text())
        self.assertEqual((pf.get("env_sha256"), pf.get("env_packages"), pf.get("job")), (r.env_sha(), 3, "1"))

    def test_m15_prod_with_the_pilots_sha_passes(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step()], pilot=False), 0, r.stop())

    def test_m15_prod_with_another_sha_or_none_refuses(self):
        for v in ("1" * 64, "none", ""):
            r = Rig()
            self.assertEqual(r.run([r.stage_step()], pilot=False, env=dict(ENV, EAV139_EXPECT_ENV_SHA256=v)),
                             job.PREFLIGHT, v)

    def test_m15_a_pilot_given_a_sha_refuses(self):
        r = Rig()
        self.assertEqual(r.run([r.stage_step()], env=dict(ENV, EAV139_EXPECT_ENV_SHA256=r.env_sha())), job.PREFLIGHT)

class TestRigLeavesNoDirectory(unittest.TestCase):
    def test_one_rig_lifecycle_leaves_the_temp_dir_empty(self):
        """the director (2026-12-09): ~57,800 leaked rig dirs filled the laptop; a Rig built, run and dropped under a
        private tempfile.tempdir must leave that dir empty"""
        import gc
        saved = tempfile.tempdir
        with tempfile.TemporaryDirectory(prefix="eav139-noleak-") as private:
            tempfile.tempdir = private
            try:
                r = Rig()
                self.assertEqual(r.run([r.stage_step()]), 0)
                del r
                gc.collect()
            finally:
                tempfile.tempdir = saved
            self.assertEqual(sorted(os.listdir(private)), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
