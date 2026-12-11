#!/usr/bin/env python3
"""Harness for eavail139_b2_job.py: every step kind, its STOPs, and the pre-flight's binding-2 additions.

Each case builds a namespace under a temp dir with a fake JSON-contract tool, a fake CFS omnifile, a fake ENSEMBLE
section 8 dump directory and a fake protected path, then runs the driver's main() in-process with SLURM_JOB_ID set and
a compute-like host. No NERSC. Binding 2 AMENDMENT 1: the omnifile is verified in place (no stage) and the dumps are
consumed from section 8 (no dump).
"""
import hashlib
import json
import io
import contextlib
import os
import platform
import socket
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eavail139_b2_job as job  # noqa: E402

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
        if sc.get("patch_fake_mtime"):
            b = dict(b, mtime_ns=b["mtime_ns"] + 1)
        moved = not sc.get("patch_omni_atime_unchanged")
        r = {"path": rp, "atime_changed": moved, "opener": sc.get("opener", "ROOT"),
             "before": b, "after": dict(b, atime_ns=2 if moved else 1)}
        if sc.get("patch_after_ident"):
            r["after"] = dict(r["after"], ino=r["after"]["ino"] + 1)
        dm = bool(sc.get("patch_dump_read_by_root_moved"))
        reads = [{"path": dump, "atime_changed": dm, "opener": "ROOT" if dm else "O_NOATIME fd",
                  "before": ident(dump, 1), "after": ident(dump, 2 if dm else 1)}, r]
        for x in sc.get("patch_extra_reads", []):
            reads.append({"path": x, "atime_changed": False, "opener": "O_NOATIME fd",
                          "before": ident(x, 1), "after": ident(x, 1)})
        if sc.get("patch_no_omni_read"):
            reads = reads[:1]
        ch = ([dump] if dm else []) + ([rp] if moved and not sc.get("patch_no_omni_read") else [])
        rec = {"mode": "npz", "out": out, "out_sha256": sha, "atime_changed": ch, "reads": reads}
        open(out + ".eavail139.json", "w").write(json.dumps(rec))
        print(json.dumps({"mode": "npz", "out": out, "out_sha256": sha, "atime_changed": ch}))
    elif mode == "check":
        pins = json.load(open(arg("--pins")))
        print(json.dumps({"mode": "check", "pins": pins, "atime_changed": []}))
    elif mode == "badrc":
        print(json.dumps({"verdict": "EQUAL", "atime_changed": []}))
        sys.exit(4)
    elif mode == "rc5":
        sys.stderr.write("[COV2D] left something" + chr(10) + "[ATIME] /p moved" + chr(10))
        sys.exit(5)
    elif mode == "envdump":
        print(json.dumps({"atime_changed": [], "env": {k: v for k, v in os.environ.items() if k.startswith("PYTHON")}}))
    elif mode == "whoami":
        print(json.dumps({"atime_changed": [], "executable": os.path.realpath(sys.executable),
                          "env": {k: v for k, v in os.environ.items() if k.startswith("PYTHON")}}))
    else:   # cexact
        out = arg("--out")
        verdict = sc.get("verdict", "EQUAL")
        dg = {t: {"rows": 3, "sha256": "ab" * 32} for t in ("mc_signal_reco", "mc_truth_denom")}
        paths = [p for p in (arg("--lateral") if "--lateral" in a else None, arg("--cv")) if p]
        reads = [{"path": p, "atime_changed": False, "before": ident(p, 1), "after": ident(p, 1)} for p in paths]
        if sc.get("cexact_drop_lateral_read"):
            reads = reads[1:]
        if sc.get("cexact_extra_read"):
            reads = reads + [dict(reads[0])]                    # a second read of a declared input
        if sc.get("cexact_empty_identity"):
            reads = [dict(r, before={}, after={}) for r in reads]
        rec = {"mode": "cexact", "lateral": arg("--lateral") if "--lateral" in a else None,
               "verdict": sc.get("receipt_verdict", verdict), "atime_changed": [], "reads": reads,
               "cv_digest": dg, "lateral_digest": dg}
        if sc.get("cexact_contradictory"):
            ld = {k: {"rows": 3, "sha256": "bb" * 32} for k in dg}
            rec["lateral_digest"] = ld
        if sc.get("cexact_receipt_mode"):
            rec["mode"] = sc["cexact_receipt_mode"]
        open(out, "w").write(json.dumps(rec))
        pd = dict(dg, mc_truth_denom={"rows": 4, "sha256": "cd" * 32}) if sc.get("cexact_stdout_digest_differs") else dg
        print(json.dumps({"verdict": verdict, "atime_changed": [], "cv_digest": pd, "lateral_digest": rec["lateral_digest"]}))
        sys.exit(0 if verdict == "EQUAL" else 3)
''')

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def said(fn):
    """rc and everything the driver printed (a pre-flight refusal writes nothing into out)"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        rc = fn()
    return rc, buf.getvalue()


def make_s8(d, sc):
    """The section 8 dump pair for endpoint E, as s5p_input_dumps.py lateral writes it (the bkg meta names the npz)."""
    out, bkg = d / "lat_E.npz", d / "lat_E_bkg.npz"
    np.savez_compressed(out, MCgen=np.arange(6, dtype=np.float32).reshape(2, 3))
    npz_sha = sha(out)
    arrs = dict(bkg_reco=np.ones((2, 5)), bkg_w=np.ones(2), bkg_nd=np.zeros(3),
                meta=json.dumps({"seconds": 1.0, "npz_sha256": "0" * 64 if sc.get("bad_meta") else npz_sha}))
    if sc.get("drop_bkg_reco"):
        arrs.pop("bkg_reco")
    if sc.get("multi_meta"):
        arrs["meta"] = np.array(["{}", "{}"])
    np.savez_compressed(bkg, **arrs)
    if sc.get("dup_member"):
        import warnings
        import zipfile
        buf = io.BytesIO(); np.save(buf, np.ones(2))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(bkg, "a") as zf:
                zf.writestr("bkg_w.npy", buf.getvalue())


class Rig:
    def __init__(self, scenario=None):
        # the director (2026-12-09): a bare mkdtemp leaked one dir per Rig; the TemporaryDirectory is removed when the
        # Rig is collected (and at interpreter exit at the latest)
        self._td = tempfile.TemporaryDirectory(prefix="eav139-rig-", ignore_cleanup_errors=True)
        self.root = Path(self._td.name).resolve()
        r = self.root
        self.ns = r / "ns"
        for d in ("out", "deploy"):
            (self.ns / d).mkdir(parents=True)
        for d in ("cfs", "prot", "s8", "cv"):
            (r / d).mkdir()
        self.tool = self.ns / "deploy" / "tool.py"; self.tool.write_text(FAKE_TOOL)
        self.prot = r / "prot" / "protected.npz"; self.prot.write_bytes(b"protected")
        self.pl = self.ns / "deploy" / "protected-list.txt"; self.pl.write_text(f"# list\n{self.prot}\n")
        self.cfs = r / "cfs" / "runEventLoopOmniFold_5D_MEFHC_active_E.root"; self.cfs.write_bytes(b"omnifile-bytes" * 100)
        self.cv = r / "cv" / "runEventLoopOmniFold_5D_MEFHC.root"; self.cv.write_bytes(b"cv-omnifile" * 100)
        self.s8 = r / "s8"
        make_s8(self.s8, scenario or {})
        (r / "env" / "conda-meta").mkdir(parents=True)
        for n in ("numpy-2.1.0-py311.json", "root-6.28.10-py311.json", "zlib-1.3.1-0.json"):
            (r / "env" / "conda-meta" / n).write_text("{}")
        os.environ["B2_SCENARIO"] = json.dumps(scenario or {})

    def cfg(self, steps, pilot=True):
        ns = str(self.ns)
        for st in steps:                # AMENDMENT 2: every tool step names its probe imports (stdlib json in the rig)
            if st.get("kind") == "tool":
                st.setdefault("probe_imports", ["json"])
        return {"schema": "eavail139-b2/1", "pilot": pilot, "python": os.path.realpath(sys.executable),
                "python_version": platform.python_version(), "compute_host_prefix": "nid",
                "pscratch_root": str(self.root), "ns": ns, "out": f"{ns}/out",
                "cfs_dir": str(self.root / "cfs"), "s8_dump_dir": str(self.s8),
                "protected": [str(self.prot)], "protected_list_file": str(self.pl),
                "protected_list_sha256": sha(self.pl), "root_opener": "ROOT",
                "code": {str(self.tool): sha(self.tool)}, "steps": steps, "env": {},
                "endpoint": "E", "env_prefix": str(self.root / "env")}

    def foreign_env(self, name="cxenv", wrapper=False):
        """AMENDMENT 2: a second env whose python binary lies inside it (venv --copies; the base's site packages, so
        numpy imports) with a conda-meta listing. wrapper=True makes bin/python a script that execs the base python,
        so the interpreter that runs is not the configured one."""
        d = self.root / name
        subprocess.run([sys.executable, "-m", "venv", "--copies", "--without-pip", "--system-site-packages", str(d)],
                       check=True)
        (d / "conda-meta").mkdir()
        for n in ("numpy-1.26.4-py310.json", "uproot-5.6.9-py310.json"):
            (d / "conda-meta" / n).write_text("{}")
        py = d / "bin" / "python"
        if wrapper:
            py.unlink()
            py.write_text(f"#!/bin/sh\nexec {os.path.realpath(sys.executable)} \"$@\"\n")
            py.chmod(0o755)
        return str(py), str(d)

    def env_sha(self):
        return hashlib.sha256(("\n".join(sorted(os.listdir(self.root / "env" / "conda-meta"))) + "\n").encode()).hexdigest()

    def env(self, pilot=True):
        return dict(ENV, EAV139_EXPECT_ENV_SHA256="none" if pilot else self.env_sha())

    def omni(self):
        return str(self.cfs)

    def lat(self):
        return f"{self.ns}/out/lat_E.npz"

    def bkg(self):
        return f"{self.ns}/out/lat_E_bkg.npz"

    def verify_step(self, want=None):
        return {"name": "verify-E", "kind": "verify", "src": self.omni(), "sha256": want or sha(self.cfs)}

    def consume_step(self, role, want=None):
        name = "lat_E.npz" if role == "npz" else "lat_E_bkg.npz"
        dst = f"{self.ns}/out/{name}"
        return {"name": f"consume-{role}-E", "kind": "consume", "role": role, "src": str(self.s8 / name), "dst": dst,
                "sha256": want or sha(self.s8 / name), "outputs": [dst]}

    def bkg_step(self):
        return {"name": "bkg-E", "kind": "bkgrec", "bkg": self.bkg(), "npz": self.lat(),
                "out_json": f"{self.ns}/out/lat_E_bkg.arrays.json", "outputs": [f"{self.ns}/out/lat_E_bkg.arrays.json"]}

    def patch_step(self):
        v2 = f"{self.ns}/out/lat_E_v2.npz"
        return {"name": "patch-E", "kind": "tool", "tool": str(self.tool), "tool_cwd": str(self.ns / "deploy"),
                "argv": ["npz", "--dump", self.lat(), "--omnifile", self.omni(), "--out", v2],
                "inputs": [self.lat(), self.omni()],             # as make_config_b2.endpoint_steps declares them
                "outputs": [v2], "receipt": v2 + ".eavail139.json", "out_field": "out_sha256",
                "exempt_root_inputs": [self.omni()]}

    def write_cfg(self, cfg):
        p = self.root / "config.json"; p.write_text(json.dumps(cfg)); return str(p)

    def run(self, steps, pilot=True, env=None, **kw):
        cfg = self.cfg(steps, pilot)
        cfg.update(kw)
        return job.main([self.write_cfg(cfg)], env=self.env(pilot) if env is None else env, host=HOST)

    def cexact_step(self, ok_rc=None):
        out = f"{self.ns}/out/cexact-E.json"
        st = {"name": "cexact-E", "kind": "tool", "tool": str(self.tool), "tool_cwd": str(self.ns / "deploy"),
              "argv": ["cexact", "--lateral", self.omni(), "--cv", str(self.cv), "--out", out],
              "inputs": [self.omni(), str(self.cv)], "receipt": out, "require_verdict": "EQUAL"}
        if ok_rc:
            st["ok_rc"] = ok_rc
        return st

    def stop(self):
        p = self.ns / "out" / "STOP.txt"
        return p.read_text() if p.exists() else ""

    def log(self):
        return json.loads((self.ns / "out" / "steps.json").read_text())


def input_steps(r):
    """The steps that give the endpoint its inputs: the in-place verify, and the two section 8 dumps consumed."""
    return [r.verify_step(), r.consume_step("npz"), r.consume_step("bkg")]


class TestVerify(unittest.TestCase):
    def test_verify_hashes_in_place_and_copies_nothing(self):
        r = Rig()
        before = r.cfs.read_bytes()
        self.assertEqual(r.run([r.verify_step()]), 0, r.stop())
        self.assertEqual(r.cfs.read_bytes(), before)
        self.assertEqual(sorted(os.listdir(r.ns / "out")),
                         ["SHA256SUMS", "preflight.json", "protected-end.json", "steps.json"])
        self.assertEqual(r.log()[0]["sha256"], sha(r.cfs))
        self.assertIn("source_atime_moved", r.log()[0])           # recorded, not gated

    def test_verify_sha_mismatch_stops_and_keeps_the_source(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step(want="0" * 64)]), job.STOP)
        self.assertIn("not the recorded", r.stop())
        self.assertTrue(r.cfs.is_file())                          # never deleted: it is not ours

    def test_verify_and_consume_never_list_or_walk_when_run(self):
        """MAJOR 4 (read b2-a1-r1): behavioural, not a source grep: every listing, walk and glob entry point is
        recorded while the verify and consume steps run (a helper that walked would show here)"""
        import glob as glob_mod
        r = Rig()
        calls, saved = [], []
        targets = [(os, "listdir"), (os, "scandir"), (os, "walk"), (os, "fwalk"), (glob_mod, "glob"),
                   (glob_mod, "iglob"), (Path, "iterdir"), (Path, "glob"), (Path, "rglob")]
        orig_v, orig_c = job.step_verify, job.step_consume

        def watched(fn):
            def run(*a, **k):
                for mod, name in targets:
                    f = getattr(mod, name)
                    saved.append((mod, name, f))

                    def rec(*x, _n=name, _f=f, **y):
                        calls.append(_n)
                        return _f(*x, **y)
                    setattr(mod, name, rec)
                try:
                    return fn(*a, **k)
                finally:
                    while saved:
                        mod, name, f = saved.pop()
                        setattr(mod, name, f)
            return run
        job.step_verify, job.step_consume = watched(orig_v), watched(orig_c)
        try:
            rc = r.run(input_steps(r))
        finally:
            job.step_verify, job.step_consume = orig_v, orig_c
        self.assertEqual(rc, 0, r.stop())
        self.assertEqual(calls, [])

    def test_verify_and_consume_never_list_or_walk(self):
        src = (HERE / "eavail139_b2_job.py").read_text()
        body = src[src.index("def open_source"):src.index("def step_cnull")]
        for bad in ("listdir", "scandir", "glob", "walk(", "unlink(s[\"src\"]", "utime"):
            self.assertNotIn(bad, body)

    def test_a_source_changed_during_the_read_stops(self):
        r = Rig()
        orig = job.open_source

        def touch(s_, src):
            got = orig(s_, src)
            os.utime(src, ns=(1, 1))                              # mtime and ctime move after the open
            return got
        job.open_source = touch
        try:
            self.assertEqual(r.run([r.verify_step()]), job.STOP)
        finally:
            job.open_source = orig
        self.assertIn("changed during the read", r.stop())

    def test_a_source_rewritten_with_its_mtime_restored_stops(self):
        """only the fd's identity sees this: ino, dev, size and mtime at the path are unchanged, ctime moved"""
        r = Rig()
        orig = job.open_source

        def restamp(s_, src):
            got = orig(s_, src)
            st = os.lstat(src)
            os.utime(src, ns=(st.st_atime_ns, st.st_mtime_ns))     # same times written back: ctime moves
            return got
        job.open_source = restamp
        try:
            self.assertEqual(r.run([r.verify_step()]), job.STOP)
        finally:
            job.open_source = orig
        self.assertIn("changed during the read", r.stop())

    def test_a_source_changed_between_lstat_and_open_stops(self):
        r = Rig()
        orig = job.lstat_row

        def stale(p):
            row = orig(p)
            return dict(row, mtime_ns=row["mtime_ns"] + 1) if p == r.omni() and row.get("exists") else row
        job.lstat_row = stale
        try:
            self.assertEqual(r.run([r.verify_step()]), job.STOP)
        finally:
            job.lstat_row = orig
        self.assertIn("changed between its lstat and its open", r.stop())

    def test_a_source_with_two_links_stops(self):
        r = Rig()
        os.link(r.cfs, r.root / "second-link.root")
        self.assertEqual(r.run([r.verify_step()]), job.STOP)
        self.assertIn("one link", r.stop())

    def test_a_verify_step_with_outputs_refuses(self):
        r = Rig()
        self.assertEqual(r.run([dict(r.verify_step(), outputs=[f"{r.ns}/out/x"])]), job.PREFLIGHT)

    def test_the_src_must_be_a_literal_file_in_the_cfs_dir(self):
        for bad in ("relative.root", "other", None):
            r = Rig()
            st = r.verify_step()
            st["src"] = str(r.root / "other" / "runEventLoopOmniFold_5D_MEFHC_active_E.root") if bad == "other" else bad
            self.assertEqual(r.run([st]), job.PREFLIGHT, bad)
        r = Rig()
        st = r.verify_step(); st["src"] = str(r.root / "cfs" / ".." / "cfs" / "runEventLoopOmniFold_5D_MEFHC_active_E.root")
        self.assertEqual(r.run([st]), job.PREFLIGHT)

    def test_the_src_must_be_the_endpoints_file(self):
        r = Rig()
        other = r.root / "cfs" / "runEventLoopOmniFold_5D_MEFHC_active_F.root"; other.write_bytes(r.cfs.read_bytes())
        self.assertEqual(r.run([dict(r.verify_step(), src=str(other))]), job.PREFLIGHT)


class TestConsume(unittest.TestCase):
    def test_consume_copies_both_and_keeps_the_sources(self):
        r = Rig()
        srcs = {n: (r.s8 / n).read_bytes() for n in ("lat_E.npz", "lat_E_bkg.npz")}
        self.assertEqual(r.run(input_steps(r)), 0, r.stop())
        for n, b in srcs.items():
            self.assertEqual((r.ns / "out" / n).read_bytes(), b)
            self.assertEqual((r.s8 / n).read_bytes(), b)
        self.assertEqual(r.log()[1]["readback_sha256"], r.log()[1]["sha256"])

    def test_a_sha_other_than_section_8s_stops_and_removes_our_copy(self):
        r = Rig()
        self.assertEqual(r.run([r.consume_step("npz", want="0" * 64)]), job.STOP)
        self.assertIn("not section 8's recorded", r.stop())
        self.assertFalse(os.path.lexists(r.lat()))
        self.assertTrue((r.s8 / "lat_E.npz").is_file())

    def test_a_bad_readback_stops_and_removes(self):
        r = Rig()
        orig = job.sha256_ident

        def lying(p, code=job.STOP):
            got = orig(p, code)
            return ("f" * 64 if str(p) == r.lat() else got[0]), got[1]
        job.sha256_ident = lying
        try:
            self.assertEqual(r.run([r.consume_step("npz")]), job.STOP)
        finally:
            job.sha256_ident = orig
        self.assertIn("read back", r.stop())
        self.assertFalse(os.path.lexists(r.lat()))

    def test_consume_never_truncates_an_existing_destination(self):
        r = Rig()
        Path(r.lat()).write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            job.step_consume(r.cfg([]), r.consume_step("npz"), [{}], {})
        self.assertEqual(Path(r.lat()).read_bytes(), b"old")

    def test_an_existing_destination_refuses_at_preflight(self):
        r = Rig()
        Path(r.lat()).write_bytes(b"old")
        self.assertEqual(r.run([r.consume_step("npz")]), job.PREFLIGHT)
        self.assertEqual(Path(r.lat()).read_bytes(), b"old")

    def test_the_src_must_be_the_endpoints_file_in_the_s8_dir(self):
        r = Rig()
        other = r.root / "cv" / "lat_E.npz"; other.write_bytes((r.s8 / "lat_E.npz").read_bytes())
        for st in (dict(r.consume_step("npz"), src=str(other)),
                   dict(r.consume_step("npz"), src=str(r.s8 / "lat_E_bkg.npz")),
                   dict(r.consume_step("npz"), src=str(r.s8 / ".." / "s8" / "lat_E.npz")),
                   dict(r.consume_step("npz"), src=str(r.s8) + "//lat_E.npz"),
                   dict(r.consume_step("npz"), role="other"),
                   dict(r.consume_step("npz"), dst=f"{r.ns}/out/other.npz", outputs=[f"{r.ns}/out/other.npz"]),
                   dict(r.consume_step("npz"), outputs=[])):
            rr = Rig()
            st = {k: (v.replace(str(r.root), str(rr.root)) if isinstance(v, str) else
                      [x.replace(str(r.root), str(rr.root)) for x in v] if isinstance(v, list) else v)
                  for k, v in st.items()}
            if "/cv/" in st["src"]:
                (rr.root / "cv" / "lat_E.npz").write_bytes((rr.s8 / "lat_E.npz").read_bytes())
            self.assertEqual(rr.run([st]), job.PREFLIGHT, st)

    def test_a_source_changed_during_the_copy_stops(self):
        r = Rig()
        orig = job.open_source

        def touch(s_, src):
            got = orig(s_, src)
            os.utime(src, ns=(1, 1))
            return got
        job.open_source = touch
        try:
            self.assertEqual(r.run([r.consume_step("npz")]), job.STOP)
        finally:
            job.open_source = orig
        self.assertIn("changed during the read", r.stop())

    def test_an_s8_dir_related_to_the_namespace_or_a_protected_path_refuses(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step()], s8_dump_dir=str(r.ns / "s8")), job.PREFLIGHT)
        r = Rig()
        self.assertEqual(r.run([r.verify_step()], s8_dump_dir=str(r.root / "prot")), job.PREFLIGHT)
        r = Rig()
        self.assertEqual(r.run([r.verify_step()], s8_dump_dir="relative/s8"), job.PREFLIGHT)


class TestNoProtectedReads(unittest.TestCase):
    """AMENDMENT 1: binding 2 has zero protected reads, and stages nothing."""

    def test_a_step_declaring_protected_reads_refuses(self):
        r = Rig()
        rc, out = said(lambda: r.run([dict(r.verify_step(), protected_reads=[str(r.prot)])]))
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("declares protected_reads", out)           # its own refusal, not only the path scan's

    def test_a_tool_naming_a_protected_path_refuses_before_any_run(self):
        r = Rig()
        dst = f"{r.ns}/out/copy.npz"
        copy = {"name": "copy-cv", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"),
                "argv": ["copy", "--src", str(r.prot), "--dst", dst], "outputs": [dst],
                "receipt": dst + ".eavail139.json", "out_field": "sha256"}
        self.assertEqual(r.run([copy]), job.PREFLIGHT)
        self.assertFalse(os.path.lexists(dst))
        self.assertEqual(r.run([dict(copy, argv=["copy"], inputs=[str(r.prot)])]), job.PREFLIGHT)

    def test_the_retired_kinds_refuse(self):
        for kind in ("stage", "dump", "unstage"):
            r = Rig()
            self.assertEqual(r.run([{"name": "x", "kind": kind}]), job.PREFLIGHT, kind)

    def test_a_stage_dir_in_the_config_refuses(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step()], stage_dir=str(r.ns / "stage")), job.PREFLIGHT)


class TestCnullBkg(unittest.TestCase):
    def test_cnull_pass_and_pilot_stop(self):
        r = Rig()
        ok = {"name": "cnull", "kind": "cnull", "npz": r.lat(), "expect_sha256": sha(r.s8 / "lat_E.npz")}
        self.assertEqual(r.run([r.consume_step("npz"), ok]), 0, r.stop())
        r = Rig()
        bad = dict(ok, expect_sha256="1" * 64, npz=r.lat())
        self.assertEqual(r.run([r.consume_step("npz"), bad], pilot=True), job.STOP)
        self.assertIn("PILOT C-NULL FAILED", r.stop())
        r = Rig()
        self.assertEqual(r.run([r.consume_step("npz"), dict(bad, npz=r.lat())], pilot=False), job.STOP)
        self.assertNotIn("PILOT", r.stop())

    def test_bkgrec_records_arrays(self):
        r = Rig()
        self.assertEqual(r.run(input_steps(r) + [r.bkg_step()]), 0, r.stop())
        rec = json.loads(Path(f"{r.ns}/out/lat_E_bkg.arrays.json").read_text())
        self.assertEqual(sorted(rec["arrays"]), ["bkg_nd", "bkg_reco", "bkg_w", "meta"])
        self.assertIn("R1", rec["reason"])

    def test_m16_bkg_meta_must_name_the_npz(self):
        r = Rig({"bad_meta": True})
        self.assertEqual(r.run(input_steps(r) + [r.bkg_step()]), job.STOP)
        self.assertIn("is not the sha of", r.stop())

    def test_g5_meta_sha_is_of_the_utf8_text(self):
        r = Rig()
        self.assertEqual(r.run(input_steps(r) + [r.bkg_step()]), 0, r.stop())
        rec = json.loads(Path(f"{r.ns}/out/lat_E_bkg.arrays.json").read_text())
        with np.load(r.bkg(), allow_pickle=False) as z:
            text = str(np.asarray(z["meta"]).item())
        self.assertEqual(rec["arrays"]["meta"]["text_sha256_utf8"], hashlib.sha256(text.encode()).hexdigest())

    def test_g10_a_missing_bkg_array_stops(self):
        r = Rig({"drop_bkg_reco": True})
        self.assertEqual(r.run(input_steps(r) + [r.bkg_step()]), job.STOP)
        self.assertIn("not exactly bkg_nd, bkg_reco, bkg_w, meta", r.stop())

    def test_m16_a_bkg_no_consume_copied_refuses(self):
        r = Rig()
        orig = job.step_bkgrec

        def swapped(cfg_, s_, log, produced=None):              # same inode, same size: only the sha shows it
            p = Path(s_["bkg"]); b = bytearray(p.read_bytes()); b[-1] ^= 1
            with open(p, "r+b") as f:
                f.write(bytes(b))
            return orig(cfg_, s_, log, produced)
        job.step_bkgrec = swapped
        try:
            rc = r.run(input_steps(r) + [r.bkg_step()])
        finally:
            job.step_bkgrec = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("not the bkg a clean consume step of this run copied", r.stop())

    def test_m16_a_bkg_consumed_as_the_npz_role_refuses(self):
        r = Rig()
        st = dict(r.consume_step("npz"), src=str(r.s8 / "lat_E_bkg.npz"))
        self.assertEqual(r.run([st, r.bkg_step()]), job.PREFLIGHT)
        # past pre-flight: a file consumed in the npz role is never taken as the consumed bkg
        r = Rig()
        produced = {}
        job.step_consume(r.cfg([]), r.consume_step("npz"), [{}], produced)
        with self.assertRaises(job.Refused) as cm:
            job.step_bkgrec(r.cfg([]), dict(r.bkg_step(), bkg=r.lat()), [{}], produced)
        self.assertIn("not the bkg a clean consume step of this run copied", str(cm.exception))

    def test_m16_duplicate_bkg_members_refuse(self):
        r = Rig({"dup_member": True})
        self.assertEqual(r.run(input_steps(r) + [r.bkg_step()]), job.STOP)
        self.assertIn("duplicate members", r.stop())

    def test_n4_a_multi_element_meta_is_a_stop_not_a_crash(self):
        r = Rig({"multi_meta": True})
        self.assertEqual(r.run(input_steps(r) + [r.bkg_step()]), job.STOP)
        self.assertIn("not a single text", r.stop())


class TestPatchExemptAndCexact(unittest.TestCase):
    def _patch(self, r):
        return r, [r.verify_step(), r.consume_step("npz"), r.patch_step()]

    def test_exempt_verified_root_read_passes(self):
        r, steps = self._patch(Rig())
        self.assertEqual(r.run(steps), 0, r.stop())
        self.assertTrue(r.log()[-1].get("root_atime_moved"))

    def test_non_exempt_root_read_stops(self):
        r, steps = self._patch(Rig({"patch_read_path": "/elsewhere/file.root"}))
        self.assertEqual(r.run(steps), job.STOP)
        # a DECLARED input (the dump) read through the ROOT opener with its atime moved is not exempt either
        r, steps = self._patch(Rig({"patch_dump_read_by_root_moved": True}))
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("a read's atime_changed is True", r.stop())

    def test_wrong_opener_stops(self):
        r, steps = self._patch(Rig({"opener": "uproot"}))
        self.assertEqual(r.run(steps), job.STOP)

    def test_an_exempt_input_no_verify_step_names_refuses_at_preflight(self):
        r, steps = self._patch(Rig())
        steps[2]["exempt_root_inputs"] = [str(r.cv)]
        self.assertEqual(r.run(steps), job.PREFLIGHT)
        r, steps = self._patch(Rig())
        self.assertEqual(r.run(steps[1:]), job.PREFLIGHT)        # the omnifile with no verify step

    def test_a_read_of_another_identity_at_the_verified_path_refuses(self):
        for sc in ({"patch_fake_ident": True}, {"patch_fake_mtime": True}):
            r, steps = self._patch(Rig(sc))
            self.assertEqual(r.run(steps), job.STOP, sc)
            self.assertIn("not of the file the verify step hashed", r.stop())

    def test_check_pins_come_from_patch_receipt(self):
        r, steps = self._patch(Rig())
        v2 = f"{r.ns}/out/lat_E_v2.npz"
        steps.append({"name": "check", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"),
                      "argv": ["check", "--pins", f"{r.ns}/out/pins-check.json", v2],
                      "pins": {v2: {"from_step": "patch-E", "field": "out_sha256"}},
                      "pins_file": f"{r.ns}/out/pins-check.json",
                      "consumes": [{"step": "patch-E", "field": "out", "out": v2}]})
        self.assertEqual(r.run(steps), 0, r.stop())
        self.assertEqual(json.loads(Path(f"{r.ns}/out/pins-check.json").read_text())[v2], sha(v2))

    def test_a_from_step_pin_without_consumes_stops(self):
        r, steps = self._patch(Rig())
        v2 = f"{r.ns}/out/lat_E_v2.npz"
        steps.append({"name": "check", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"),
                      "argv": ["check", "--pins", f"{r.ns}/out/pins-check.json", v2],
                      "pins": {v2: {"from_step": "patch-E", "field": "out_sha256"}},
                      "pins_file": f"{r.ns}/out/pins-check.json"})          # no "consumes"
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("needs patch-E's checked receipt", r.stop())

    def test_a_receipt_must_record_reading_every_declared_input(self):
        r, steps = self._patch(Rig())
        steps[2]["inputs"] = steps[2]["inputs"] + [str(r.cv)]     # the fake patch records no read of the cv file
        self.assertEqual(r.run(steps), job.STOP)
        self.assertIn("records no read of its declared inputs", r.stop())

    def test_cexact_differ_stops(self):
        r = Rig({"verdict": "DIFFER"})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)

    def test_cexact_clean(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), 0, r.stop())

    def test_the_verdict_is_checked_when_its_rc_is_allowed(self):
        r = Rig({"verdict": "DIFFER"})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step(ok_rc=[0, 3])]), job.STOP)
        self.assertIn("verdict 'DIFFER'", r.stop())

    def test_m10_a_receipt_verdict_differ_with_exit_zero_refuses(self):
        r = Rig({"receipt_verdict": "DIFFER"})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)
        self.assertIn("(receipt 'DIFFER')", r.stop())

    def test_m10_a_receipt_missing_the_lateral_read_refuses(self):
        r = Rig({"cexact_drop_lateral_read": True})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)
        self.assertRegex(r.stop(), "not exactly its inputs|records no read of its declared inputs")

    def test_m10_a_receipt_with_an_extra_read_refuses(self):
        r = Rig({"cexact_extra_read": True})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)
        self.assertIn("not exactly its inputs", r.stop())

    def test_m10_empty_identity_records_refuse(self):
        r = Rig({"cexact_empty_identity": True})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)
        self.assertIn("lacks", r.stop())

    def test_m10_a_stdout_differ_with_a_receipt_equal_refuses(self):
        r = Rig({"verdict": "DIFFER", "receipt_verdict": "EQUAL"})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step(ok_rc=[0, 3])]), job.STOP)
        self.assertIn("verdict 'DIFFER' (receipt 'EQUAL')", r.stop())

    def test_m10_printed_and_recorded_digests_must_agree(self):
        r = Rig({"cexact_stdout_digest_differs": True})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)
        self.assertIn("not the printed one", r.stop())

    def test_r4_an_equal_verdict_with_different_cv_and_lateral_digests_refuses(self):
        r = Rig({"cexact_contradictory": True})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)
        self.assertIn("contradicts the CV and lateral digests", r.stop())

    def test_r4_a_receipt_of_another_mode_refuses(self):
        r = Rig({"cexact_receipt_mode": "check"})
        self.assertEqual(r.run([r.verify_step(), r.cexact_step()]), job.STOP)
        self.assertIn("not 'cexact'", r.stop())

    def test_m10_a_bare_read_row_is_refused(self):
        r = Rig({"verdict": "EQUAL"})
        step = {"name": "cexact-E", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"),
                "argv": ["cexact", "--cv", str(r.cv), "--out", f"{r.ns}/out/cexact-E.json"],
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


class TestToolsAndPreflight(unittest.TestCase):
    def test_a_stray_file_in_out_refuses(self):
        r = Rig()
        (r.ns / "out" / "stray.txt").write_text("x")
        self.assertEqual(r.run([r.verify_step()]), job.PREFLIGHT)

    def test_a_non_zero_tool_exit_stops_even_with_good_json(self):
        r = Rig()
        step = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"), "argv": ["badrc"]}
        self.assertEqual(r.run([step]), job.STOP)
        self.assertIn("exited 4", r.stop())

    def test_b1_preflight_refusal_writes_nothing_into_an_unvalidated_out(self):
        r = Rig()
        target = r.root / "elsewhere"; target.mkdir()
        os.rmdir(r.ns / "out"); os.symlink(target, r.ns / "out")
        self.assertEqual(r.run([r.verify_step()]), job.PREFLIGHT)
        self.assertEqual(os.listdir(target), [])

    def test_namespace_related_to_protected_refused(self):
        r = Rig()
        cfg = r.cfg([r.verify_step()])
        cfg["protected"] = [str(r.ns)]
        r.pl.write_text(f"{r.ns}\n"); cfg["protected_list_sha256"] = sha(r.pl)
        rc, out = said(lambda: job.main([r.write_cfg(cfg)], env=ENV, host=HOST))
        self.assertEqual(rc, job.PREFLIGHT)
        # read b2-a1-r2: the whole-config scan now refuses the namespace before P4's own check (P4 stays as defence)
        self.assertIn("related to a protected path", out)
        self.assertIn(str(r.ns), out)

    def test_unknown_kind_refused(self):
        r = Rig()
        self.assertEqual(r.run([{"name": "x", "kind": "shell"}]), job.PREFLIGHT)

    def test_not_in_slurm_refused(self):
        r = Rig()
        env = {"EAV139_EXPECT_ENV_SHA256": "none"}
        self.assertEqual(job.main([r.write_cfg(r.cfg([r.verify_step()]))], env=env, host=HOST), job.PREFLIGHT)
        self.assertFalse((r.ns / "out" / "preflight.json").exists())

    def test_config_verify_and_consume_sha_must_be_hex(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step(want="nothex")]), job.USAGE)
        r = Rig()
        self.assertEqual(r.run([r.consume_step("npz", want="nothex")]), job.USAGE)

    def test_m14_a_failed_stop_cov2d_write_keeps_the_atime_line(self):
        r = Rig()
        orig = job.write_new

        def fail_cov2d(path, text):
            if path.endswith("STOP-COV2D.txt"):
                raise OSError("disk full")
            return orig(path, text)
        job.write_new = fail_cov2d
        try:
            rc = r.run([{"name": "t5", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"), "argv": ["rc5"]}])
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
            rc = r.run([r.verify_step(), {"name": "cnull", "kind": "cnull", "npz": r.omni(), "expect_sha256": sha(r.cfs)}])
        except RuntimeError as e:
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
            rc = r.run([r.verify_step(), {"name": "cnull", "kind": "cnull", "npz": r.omni(), "expect_sha256": sha(r.cfs)}])
        finally:
            job.step_cnull = orig
        self.assertEqual(rc, job.OSERR)
        self.assertTrue((r.ns / "out" / "NS-LISTING.json").is_file())

    def test_b3_startup_hooks_never_reach_a_child(self):
        r = Rig()
        os.environ["PYTHONSTARTUP"] = "/elsewhere/hook.py"
        try:
            rc = r.run([{"name": "envdump", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"),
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
            rc = r.run([r.verify_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, job.PREFLIGHT)

    def test_p_r1_a_startup_hook_on_pythonpath_refuses(self):
        r = Rig()
        d = r.root / "env" / "lib" / "hooks"; d.mkdir(parents=True); (d / "sitecustomize.py").write_text("x = 1\n")
        os.environ["PYTHONPATH"] = str(d)
        try:
            rc = r.run([r.verify_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, job.PREFLIGHT)

    def test_r4_a_sitecustomize_package_on_pythonpath_refuses(self):
        r = Rig()
        d = r.root / "env" / "lib" / "hooks"; (d / "sitecustomize").mkdir(parents=True)
        (d / "sitecustomize" / "__init__.py").write_text("x = 1\n")
        os.environ["PYTHONPATH"] = str(d)
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = r.run([r.verify_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("holds ['sitecustomize']", buf.getvalue())

    def test_r4_a_config_that_restores_a_scrubbed_variable_refuses(self):
        r = Rig()
        cfg = r.cfg([r.verify_step()], True)
        cfg["env"] = {"PYTHONSTARTUP": str(r.root / "hook.py")}
        self.assertEqual(job.main([r.write_cfg(cfg)], env=r.env(True), host=HOST), job.PREFLIGHT)

    def test_r2_a_manifest_made_by_another_writer_is_never_replaced(self):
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
            rc = r.run([r.verify_step()])
        finally:
            job.write_new = orig
        self.assertTrue(seen)
        self.assertEqual(rc, job.STOP)
        self.assertEqual((r.ns / "out" / "SHA256SUMS").read_text(), "other\n")

    def test_p_r1_a_null_config_is_a_config_refusal(self):
        r = Rig()
        p = r.root / "null.json"; p.write_text("null")
        try:
            rc = job.main([str(p)], env=r.env(), host=HOST)
        except Exception as e:
            raise self.failureException(f"main let {e!r} escape") from None
        self.assertEqual(rc, job.USAGE)

    def test_b3_a_pythonpath_inside_the_env_passes(self):
        r = Rig()
        os.environ["PYTHONPATH"] = str(r.root / "env" / "lib")
        try:
            rc = r.run([r.verify_step()])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, 0, r.stop())

    def test_m15_the_pilot_records_the_env_sha(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step()]), 0, r.stop())
        pf = json.loads((r.ns / "out" / "preflight.json").read_text())
        self.assertEqual((pf.get("env_sha256"), pf.get("env_packages"), pf.get("job")), (r.env_sha(), 3, "1"))

    def test_m15_prod_with_the_pilots_sha_passes(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step()], pilot=False), 0, r.stop())

    def test_m15_prod_with_another_sha_or_none_refuses(self):
        for v in ("1" * 64, "none", ""):
            r = Rig()
            self.assertEqual(r.run([r.verify_step()], pilot=False, env=dict(ENV, EAV139_EXPECT_ENV_SHA256=v)),
                             job.PREFLIGHT, v)

    def test_m15_a_pilot_given_a_sha_refuses(self):
        r = Rig()
        self.assertEqual(r.run([r.verify_step()], env=dict(ENV, EAV139_EXPECT_ENV_SHA256=r.env_sha())), job.PREFLIGHT)


class TestEndpointChain(unittest.TestCase):
    """The production step chain for one endpoint, as make_config_b2.py writes it, end to end."""

    def test_the_generated_plan_runs_clean_through_its_check_step(self):
        """MAJOR 4 (read b2-a1-r1): the plan make_config_b2 itself writes (endpoint_steps and make_cfg's check step,
        with the patch's declared inputs, pins and --protected-list), not a hand-built one, run end to end with the
        fake tools at the deploy paths the plan names; only the NERSC roots are repointed into the rig"""
        import make_config_b2 as mk
        r = Rig()
        keep = {k: getattr(mk, k) for k in ("CFSDIR", "S8_DUMPS", "CVOMNI")}
        mk.CFSDIR, mk.S8_DUMPS, mk.CVOMNI = str(r.root / "cfs"), str(r.s8), str(r.cv)
        try:
            root = r.root / "gen"
            deploy = root / "deploy"
            tool = deploy / "nd-unfolding" / "eavail139_patch.py"
            cx = deploy / mk.BINDING / "eavail139_cexact.py"
            for f in (tool, cx):
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(FAKE_TOOL)
            pl = deploy / mk.BINDING / "protected-list.txt"
            pl.write_text(f"# list\n{r.prot}\n")
            (root / "E" / "out").mkdir(parents=True)
            s8 = {"E": (sha(r.s8 / "lat_E.npz"), sha(r.s8 / "lat_E_bkg.npz"), "s8rec/E.json", "0" * 64)}
            cfg = mk.make_cfg("pilot", "E", str(root), [str(r.prot)], sha(pl), {str(tool): sha(tool), str(cx): sha(cx)},
                              "ROOT", {"E": (r.cfs.name, sha(r.cfs))}, {"E": sha(r.s8 / "lat_E.npz")}, sha(r.cv), s8)
        finally:
            for k, v in keep.items():
                setattr(mk, k, v)
        base = r.cfg([])
        cfg.update({k: base[k] for k in ("python", "python_version", "env_prefix", "compute_host_prefix")})
        cfg["pscratch_root"] = str(r.root)
        # AMENDMENT 2: the plan names C-EXACT's own interpreter and every tool's probe imports
        tools = {x["name"]: x for x in cfg["steps"] if x["kind"] == "tool"}
        self.assertEqual({n: (x.get("python"), x.get("python_env_prefix"), x["probe_imports"]) for n, x in tools.items()},
                         {"patch-E": (None, None, mk.PROBE["patch"]), "check": (None, None, mk.PROBE["patch"]),
                          "cexact-E": (mk.CX_PYTHON, mk.CX_ENV_PREFIX, mk.PROBE["cexact"])})
        # repointed like the NERSC roots: C-EXACT's env is a rig venv (numpy and uproot import from the base, as its
        # probe list asks); the rig's python has no ROOT, so the patch's probe keeps numpy only
        tools["cexact-E"]["python"], tools["cexact-E"]["python_env_prefix"] = r.foreign_env()
        for n in ("patch-E", "check"):
            tools[n]["probe_imports"] = ["numpy"]
        self.assertEqual([s["kind"] for s in cfg["steps"]],
                         ["verify", "consume", "consume", "cnull", "bkgrec", "tool", "tool", "tool"])
        rc, out = said(lambda: job.main([r.write_cfg(cfg)], env=r.env(), host=HOST))
        self.assertEqual(rc, 0, out)
        log = json.loads((root / "E" / "out" / "steps.json").read_text())
        self.assertEqual([x["step"] for x in log],
                         ["verify-E", "consume-npz-E", "consume-bkg-E", "cnull-E", "bkg-E", "patch-E", "cexact-E",
                          "check"])
        self.assertTrue((root / "E" / "out" / "protected-end.json").is_file())
        self.assertTrue(json.loads((root / "E" / "out" / "protected-end.json").read_text())["complete"])

    def test_the_full_chain_runs_clean(self):
        r = Rig()
        steps = input_steps(r) + [
            {"name": "cnull-E", "kind": "cnull", "npz": r.lat(), "expect_sha256": sha(r.s8 / "lat_E.npz")},
            r.bkg_step(), r.patch_step(), r.cexact_step()]
        self.assertEqual(r.run(steps), 0, r.stop())
        self.assertEqual([x["step"] for x in r.log()],
                         ["verify-E", "consume-npz-E", "consume-bkg-E", "cnull-E", "bkg-E", "patch-E", "cexact-E"])
        self.assertTrue(r.cfs.is_file())



class TestAmendment2(unittest.TestCase):
    """AMENDMENT 2 (the director, 2026-12-10; pilot 62948219 STOPped in C-EXACT on "No module named 'uproot'"): a tool
    step may run under its own interpreter in its own env, and P11 imports every tool's probe list on the node before
    step 1."""

    def tool(self, r, name="t", argv=("whoami",), **kw):
        return dict({"name": name, "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"),
                     "argv": list(argv)}, **kw)

    def test_p11_a_module_the_interpreter_lacks_refuses_before_any_step(self):
        r = Rig()
        rc, out = said(lambda: r.run([r.verify_step(), self.tool(r, probe_imports=["json", "no_such_module_b2x"])]))
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("P11", out)
        self.assertIn("no_such_module_b2x", out)
        self.assertEqual(os.listdir(r.ns / "out"), [])          # refused before out/ is touched: no step ran

    def test_p11_records_each_interpreter_and_its_modules(self):
        r = Rig()
        py, prefix = r.foreign_env()
        steps = [self.tool(r, "a", probe_imports=["json"]),
                 self.tool(r, "b", probe_imports=["numpy"], python=py, python_env_prefix=prefix)]
        rc, out = said(lambda: r.run(steps))
        self.assertEqual(rc, 0, out + r.stop())
        pf = json.loads((r.ns / "out" / "preflight.json").read_text())
        got = {x["python"]: (x["steps"], sorted(x["modules"])) for x in pf["tool_pythons"]}
        self.assertEqual(got, {os.path.realpath(sys.executable): (["a"], ["json"]), py: (["b"], ["numpy"])})
        import numpy
        self.assertEqual([x for x in pf["tool_pythons"] if x["python"] == py][0]["modules"]["numpy"], numpy.__version__)
        self.assertIn(f"[b2] P11 {py}", out)

    def test_a_step_with_its_own_python_runs_under_it_without_the_drivers_pythonpath(self):
        r = Rig()
        py, prefix = r.foreign_env()
        inside = r.root / "env" / "lib"
        inside.mkdir()
        os.environ["PYTHONPATH"] = str(inside)                  # a search path of the driver's env (P9 allows it)
        try:
            rc = r.run([self.tool(r, "own", python=py, python_env_prefix=prefix), self.tool(r, "drv")])
        finally:
            del os.environ["PYTHONPATH"]
        self.assertEqual(rc, 0, r.stop())
        own = json.loads((r.ns / "out" / "own.stdout.txt").read_text())
        drv = json.loads((r.ns / "out" / "drv.stdout.txt").read_text())
        self.assertEqual(own["executable"], os.path.realpath(py))
        self.assertEqual(drv["executable"], os.path.realpath(sys.executable))
        self.assertNotIn("PYTHONPATH", own["env"])
        self.assertEqual(drv["env"].get("PYTHONPATH"), str(inside))

    def test_p11_imports_from_the_tools_directory_not_the_working_directory(self):
        """read b2-a2-r1: script mode puts the script's directory first, not the cwd; the probe must do the same"""
        r = Rig()
        wd = r.root / "wd"
        wd.mkdir()
        (wd / "b2x_cwd_only.py").write_text("")
        rc, out = said(lambda: r.run([self.tool(r, tool_cwd=str(wd), probe_imports=["json", "b2x_cwd_only"])]))
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("b2x_cwd_only", out)
        r2 = Rig()
        (r2.tool.parent / "b2x_by_the_script.py").write_text("")
        wd2 = r2.root / "wd"
        wd2.mkdir()
        rc, out = said(lambda: r2.run([self.tool(r2, tool_cwd=str(wd2), probe_imports=["json", "b2x_by_the_script"])]))
        self.assertEqual(rc, 0, out + r2.stop())

    def test_p11_imports_its_own_modules_only_after_the_path_is_the_scripts(self):
        """read b2-a2-r2: a json.py in the cwd (not by the script) must not be what the probe imports"""
        r = Rig()
        wd = r.root / "wd"
        wd.mkdir()
        (wd / "json.py").write_text("raise ImportError('the cwd json.py was imported')\n")
        rc, out = said(lambda: r.run([self.tool(r, tool_cwd=str(wd), probe_imports=["json"])]))
        self.assertEqual(rc, 0, out + r.stop())

    def test_a_foreign_step_gets_no_python_variable_but_nousersite(self):
        """read b2-a2-r1: PYTHONPYCACHEPREFIX (and any PYTHON* setting) never reaches a foreign env; the driver's own
        steps lose the scrubbed ones only"""
        r = Rig()
        py, prefix = r.foreign_env()
        cache = r.root / "pyc"
        cache.mkdir()
        set_ = {"PYTHONPYCACHEPREFIX": str(cache), "PYTHONWARNINGS": "ignore", "PYTHONSAFEPATH": "1"}
        os.environ.update(set_)
        try:
            rc = r.run([self.tool(r, "own", python=py, python_env_prefix=prefix), self.tool(r, "drv")])
        finally:
            for k in set_:
                del os.environ[k]
        self.assertEqual(rc, 0, r.stop())
        own = json.loads((r.ns / "out" / "own.stdout.txt").read_text())["env"]
        drv = json.loads((r.ns / "out" / "drv.stdout.txt").read_text())["env"]
        self.assertEqual(own, {"PYTHONNOUSERSITE": "1"})
        self.assertNotIn("PYTHONPYCACHEPREFIX", drv)
        self.assertNotIn("PYTHONSAFEPATH", drv)
        self.assertEqual(drv.get("PYTHONWARNINGS"), "ignore")

    def test_the_step_runs_the_interpreter_p11_resolved_even_if_its_link_moves(self):
        """read b2-a2-r1: bin/python is a link; retargeted after P11 it must not change what the step runs"""
        r = Rig()
        py, prefix = r.foreign_env()
        real = Path(prefix) / "bin" / "python-real"
        os.rename(py, real)
        os.symlink("python-real", py)
        orig = job.subprocess.run
        calls = []

        def run(argv, *a, **kw):
            calls.append(list(argv))
            res = orig(argv, *a, **kw)
            if "-c" in argv and os.path.islink(py):              # right after the probe: move the link elsewhere
                os.unlink(py)
                os.symlink(os.path.realpath(sys.executable), py)
            return res
        job.subprocess.run = run
        try:
            rc = r.run([self.tool(r, "own", python=py, python_env_prefix=prefix)])
        finally:
            job.subprocess.run = orig
        self.assertEqual(rc, 0, r.stop())
        own = json.loads((r.ns / "out" / "own.stdout.txt").read_text())
        self.assertEqual(own["executable"], str(real))
        self.assertTrue(any(c[0] == str(real) and "-c" in c for c in calls), calls)
        self.assertTrue(any(c[0] == str(real) and str(r.tool) in c for c in calls), calls)

    def test_p11_a_python_outside_its_env_refuses(self):
        r = Rig()
        _, prefix = r.foreign_env()
        rc, out = said(lambda: r.run([self.tool(r, python=os.path.realpath(sys.executable), python_env_prefix=prefix)]))
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("is not inside its env", out)

    def test_p11_an_interpreter_that_runs_another_python_refuses(self):
        r = Rig()
        py, prefix = r.foreign_env(wrapper=True)
        rc, out = said(lambda: r.run([self.tool(r, python=py, python_env_prefix=prefix)]))
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("the probe ran", out)

    def test_p10_a_foreign_env_joins_the_package_set(self):
        r = Rig()
        py, prefix = r.foreign_env()
        rc = r.run([self.tool(r, python=py, python_env_prefix=prefix)])
        self.assertEqual(rc, 0, r.stop())
        pf = json.loads((r.ns / "out" / "preflight.json").read_text())
        names = sorted(os.listdir(r.root / "env" / "conda-meta"))
        more = sorted(os.listdir(Path(prefix) / "conda-meta"))
        want = hashlib.sha256(("\n".join(names) + "\n" + f"# {prefix}\n" + "\n".join(more) + "\n").encode()).hexdigest()
        self.assertEqual((pf.get("env_sha256"), pf.get("env_packages")), (want, len(names) + len(more)))
        self.assertNotEqual(pf.get("env_sha256"), r.env_sha())        # the foreign env changes the set; prod must match it

    def test_the_config_names_interpreters_on_tool_steps_only(self):
        r = Rig()
        py, prefix = r.foreign_env()
        bad = [self.tool(r, probe_imports=[]), self.tool(r, probe_imports=["json", "json"]),
               self.tool(r, probe_imports=["no space"]), self.tool(r, python=py),
               self.tool(r, python_env_prefix=prefix), self.tool(r, python="rel/python", python_env_prefix=prefix),
               dict(r.verify_step(), python=py, python_env_prefix=prefix), dict(r.verify_step(), probe_imports=["json"])]
        for st in bad:
            cfg = r.cfg([st])
            rc, out = said(lambda: job.main([r.write_cfg(cfg)], env=r.env(), host=HOST))
            self.assertEqual(rc, job.USAGE, (st, out))
        st = self.tool(r)
        cfg = r.cfg([st])
        del cfg["steps"][0]["probe_imports"]
        rc, out = said(lambda: job.main([r.write_cfg(cfg)], env=r.env(), host=HOST))
        self.assertEqual(rc, job.USAGE, out)


class TestReadA1R1(unittest.TestCase):
    """read b2-a1-r1 (codex-school, 2026-12-09): the reader's reproductions of B1 and B2, each a refusal or a STOP"""

    def said(self, fn):
        """rc and everything the driver printed (a pre-flight refusal writes nothing into out)"""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = fn()
        return rc, buf.getvalue()

    def _chain(self, r, **patch):
        """verify, both consumes, then the patch step (with overrides)"""
        return input_steps(r) + [dict(r.patch_step(), **patch)]

    def test_b1_a_protected_code_key_is_refused_before_it_is_read(self):
        r = Rig()
        opened = []
        orig = job.sha256_nofollow

        def spy(p, code=job.STOP):
            opened.append(str(p))
            return orig(p, code)
        job.sha256_nofollow = spy
        try:
            cfg = r.cfg([r.verify_step()])
            cfg["code"][str(r.prot)] = "0" * 64
            rc, out = self.said(lambda: job.main([r.write_cfg(cfg)], env=r.env(), host=HOST))
        finally:
            job.sha256_nofollow = orig
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("related to a protected path", out)
        self.assertNotIn(str(r.prot), opened)

    def test_b1_relative_operands_after_eq_or_colon_refuse(self):
        """the pre-GO item 4 (2026-12-09): a relative protected path after '=' or ':' is seen by that parser alone (the
        whole word resolves elsewhere and holds no absolute protected path); the step must refuse at pre-flight and the
        protected file stay as it was"""
        for form in ("--src={}", "x:{}"):
            r = Rig()
            cwd = str(r.ns / "deploy")
            word = form.format(os.path.relpath(r.prot, cwd))
            st = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": cwd, "argv": ["copy", word]}
            before = os.stat(r.prot)
            rc, out = self.said(lambda: r.run([st]))
            self.assertEqual(rc, job.PREFLIGHT, (word, out))
            self.assertIn("related to a protected path", out, word)
            after = os.stat(r.prot)
            self.assertEqual((r.prot.read_bytes(), after.st_mtime_ns, after.st_ino), (b"protected", before.st_mtime_ns,
                                                                                    before.st_ino))

    def test_b1_protected_operands_in_any_spelling_refuse(self):
        def variants(r):
            cwd = str(r.ns / "deploy")
            base = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": cwd, "argv": ["check"]}
            pf = f"{r.ns}/out/pins-t.json"
            return [dict(base, argv=["copy", f"--src={r.prot}"]),                   # --flag=/path
                    dict(base, argv=["copy", "--src", os.path.relpath(r.prot, cwd)]),   # relative to tool_cwd
                    dict(base, tool_cwd=str(r.prot.parent)),                            # a cwd containing it
                    dict(base, pins={str(r.prot): "0" * 64}, pins_file=pf),             # a pin-map key
                    dict(base, pins={}, pins_file=str(r.prot)),                         # the pins file
                    dict(base, env_extra=f"PYTHONPATH={r.prot.parent}")]                # any string in the step
        for i in range(6):
            r = Rig()
            st = variants(r)[i]
            rc, out = self.said(lambda: r.run([st]))
            self.assertEqual(rc, job.PREFLIGHT, st)
            self.assertIn("related to a protected path", out, st)
            self.assertEqual(r.prot.read_bytes(), b"protected")

    def test_b1_a_relative_path_in_a_step_without_tool_cwd_resolves_against_the_drivers_cwd(self):
        r = Rig()
        st = {"name": "c", "kind": "cnull", "npz": os.path.relpath(r.prot, os.getcwd()), "expect_sha256": "0" * 64}
        rc, out = self.said(lambda: r.run([r.verify_step(), st]))
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("related to a protected path", out)

    def test_b1_a_protected_path_inside_a_word_refuses(self):
        """cov2d's fence review probes: a protected path inside a word, in syntaxes the parse does not split"""
        for fmt in ("--in={}:/other", "--in={},/other", "-I{}", "root://h/{}"):
            r = Rig()
            w = fmt.format(r.prot)
            st = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"), "argv": ["copy", w]}
            rc, out = self.said(lambda: r.run([st]))
            self.assertEqual(rc, job.PREFLIGHT, w)
            self.assertIn("related to a protected path", out, w)

    def test_b1_a_protected_path_then_any_non_name_character_refuses(self):
        """cov2d's re-check 1a: the boundary is inverted; a protected path followed by anything that cannot continue a
        file name (a URL query, a '#member', a ')') is a hit, and only a name character ('Q.bak') makes another file"""
        for fmt in ("root://h//{}?svcClass=a", "{}#tree", "--in={})", "{}&", "({})"):
            r = Rig()
            w = fmt.format(r.prot)
            st = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(r.ns / "deploy"), "argv": ["copy", w]}
            rc, out = self.said(lambda: r.run([st]))
            self.assertEqual(rc, job.PREFLIGHT, w)
            self.assertIn("related to a protected path", out, w)
        r = Rig()
        cfg = r.cfg([r.verify_step()])
        for w in (f"{r.prot}.bak", f"{r.prot}-old", f"{r.prot}~"):
            self.assertEqual(job.protected_hits(cfg, [w], str(r.ns / "deploy")), [], w)

    def test_b1_a_path_glob_refuses(self):
        """cov2d's re-check 1b: a path-like word with a glob character can match a protected path without containing
        it, so every such word refuses; a '?' after a URL's path is a query, not a glob"""
        r = Rig()
        q = str(r.prot)
        d, b = os.path.split(q)
        pd, dn = os.path.split(d)
        for w in (q[:-2] + "*", os.path.join(d, "*" + os.path.splitext(b)[1]), os.path.join(pd, dn[:-1] + "?", b),
                  q[:-1] + "[" + q[-1] + "]", "/elsewhere/*", "--in=/elsewhere/a?.root"):
            rr = Rig()
            st = {"name": "t", "kind": "tool", "tool": str(rr.tool), "tool_cwd": str(rr.ns / "deploy"),
                  "argv": ["copy", w.replace(q, str(rr.prot)).replace(d, os.path.dirname(str(rr.prot)))]}
            rc, out = self.said(lambda: rr.run([st]))
            self.assertEqual(rc, job.PREFLIGHT, w)
            self.assertIn("(or a path glob)", out, w)
        cfg = r.cfg([r.verify_step()])
        self.assertEqual(job.protected_hits(cfg, ["root://h//elsewhere/a.root?svcClass=a"], str(r.ns / "deploy")), [])
        for w in ("a?b", "*.txt", "*", "l*", "x[ab]"):                 # cov2d: bare globs refuse too
            self.assertEqual(job.protected_hits(cfg, [w], str(r.ns / "deploy")), [w], w)
        self.assertEqual(job.protected_hits(cfg, ["root://h//elsewhere/*.root?x=1"], str(r.ns / "deploy")),
                         ["root://h//elsewhere/*.root?x=1"])

    def test_b1_a_bare_glob_in_a_cwd_with_a_link_into_a_protected_dir_refuses(self):
        """cov2d's re-check fixture: tool_cwd is a clean directory holding lnk -> the protected directory. The explicit
        'lnk/<name>' is caught by its realpath; a bare glob cannot be resolved before the tool expands it, so it
        refuses as a glob"""
        for w in ("*", "l*", "ln?", "[l]nk"):
            r = Rig()
            cwd = r.ns / "deploy" / "clean"
            cwd.mkdir()
            os.symlink(os.path.dirname(r.prot), cwd / "lnk")
            st = {"name": "t", "kind": "tool", "tool": str(r.tool), "tool_cwd": str(cwd), "argv": ["copy", w]}
            rc, out = self.said(lambda: r.run([st]))
            self.assertEqual(rc, job.PREFLIGHT, w)
            self.assertIn("(or a path glob)", out, w)
        r = Rig()
        cwd = r.ns / "deploy" / "clean"
        cwd.mkdir()
        os.symlink(os.path.dirname(r.prot), cwd / "lnk")
        w = "lnk/" + os.path.basename(r.prot)
        self.assertEqual(job.protected_hits(r.cfg([r.verify_step()]), [w], str(cwd)), [w])

    def test_b1_a_clean_run_writes_the_end_record_in_the_manifest(self):
        """cov2d's re-check (i): the end snapshot is a record whose absence a reader refuses: written on every run whose
        out/ is valid, listed in SHA256SUMS, with changed == [] and each path's atime mode"""
        r = Rig()
        rc, out = self.said(lambda: r.run([r.verify_step()]))
        self.assertEqual(rc, job.OK, out)
        self.assertTrue((r.ns / "out" / "protected-end.json").is_file(), out)
        rec = json.loads((r.ns / "out" / "protected-end.json").read_text())
        self.assertEqual(rec["changed"], [])
        self.assertTrue(rec["complete"])
        self.assertEqual([x["path"] for x in rec["before"]], [x["path"] for x in rec["after"]])
        self.assertIn(str(r.prot), rec["atime_visibility"])
        self.assertIn(f"/proc/self/mountinfo on {socket.gethostname()}", rec["atime_flags_source"])
        self.assertIn("protected-end.json", (r.ns / "out" / "SHA256SUMS").read_text())

    def test_b1_a_atime_visibility_follows_the_mount_mode(self):
        """cov2d's re-check (ii): noatime never shows a read; strictatime always; relatime only if the atime is not
        after mtime and ctime, or is a day old; no mount row is unknown (None)"""
        t0 = 100 * 24 * 3600 * 10**9
        row = lambda p, a, m, c: {"path": p, "atime_ns": a, "mtime_ns": m, "ctime_ns": c}
        mounts = [("/", "apfs", "rw"), ("/n", "gpfs", "rw,noatime"), ("/s", "nfs", "rw,strictatime"),
                  ("/r", "gpfs", "rw,nosuid,relatime")]
        rows = [row("/n/a", 4, 5, 5), row("/s/a", t0 - 10, 5, 5), row("/r/new", t0 - 10, 5, 5),
                row("/r/stale", t0 - 20, t0 - 10, t0 - 10), row("/r/old", t0 - 24 * 3600 * 10**9, 5, 5),
                row("/r/ctime", t0 - 10, 5, t0 - 5)]
        v = job.atime_visibility(rows, t0, mounts)
        self.assertEqual({p: x["read_visible"] for p, x in v.items()},
                         {"/n/a": False, "/s/a": True, "/r/new": False, "/r/stale": True, "/r/old": True,
                          "/r/ctime": True})
        self.assertEqual(v["/r/new"]["mount"], "/r")
        self.assertIsNone(job.atime_visibility([row("/x", 1, 1, 1)], t0, [])["/x"]["read_visible"])
        self.assertEqual(job.atime_visibility([row("/rx/a", 1, 5, 5)], t0, mounts)["/rx/a"]["mount"], "/")

    def test_b1_a_protected_path_touched_during_the_job_is_a_cov2d_stop(self):
        """cov2d's fence review: a read no receipt records (here: an atime moved behind the tools' backs) is seen by the
        driver's end-of-job lstat of every protected path, on a clean run and after a STOP alike"""
        for fail in (False, True):
            r = Rig()
            orig = job.run_step

            def touching(cfg_, s_, produced, log):
                st = os.lstat(r.prot)
                os.utime(r.prot, ns=(st.st_atime_ns + 10**9, st.st_mtime_ns))
                if fail:
                    raise job.Refused(job.STOP, "a stand-in STOP")
                return orig(cfg_, s_, produced, log)
            job.run_step = touching
            try:
                rc, out = self.said(lambda: r.run([r.verify_step()]))
            finally:
                job.run_step = orig
            self.assertEqual(rc, job.COV2D, (fail, out))
            self.assertIn("protected path(s) changed during the job", out)
            self.assertIn(str(r.prot), (r.ns / "out" / "STOP-COV2D.txt").read_text())
            self.assertTrue((r.ns / "out" / "protected-end.json").is_file(), out)
            self.assertEqual([c[0] for c in json.loads((r.ns / "out" / "protected-end.json").read_text())["changed"]],
                             [str(r.prot)])

    def test_b1_a_protected_env_value_refuses(self):
        r = Rig()
        cfg = dict(r.cfg([r.verify_step()]), env={"X": f"a:{r.prot}"})
        rc, out = self.said(lambda: job.main([r.write_cfg(cfg)], env=r.env(), host=HOST))
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("related to a protected path", out)

    def test_b1_an_undeclared_read_in_a_receipt_stops_whatever_its_atime(self):
        """the patch's receipt records an extra read with atime unchanged: of a protected file, or of any other"""
        for extra in ("protected", "other"):
            r = Rig()
            x = str(r.prot) if extra == "protected" else str(r.cv)
            os.environ["B2_SCENARIO"] = json.dumps({"patch_extra_reads": [x]})
            self.assertEqual(r.run(self._chain(r)), job.STOP, extra)
            self.assertIn(f"a read of {x}", r.stop(), extra)

    def test_b2_a_verify_after_the_patch_refuses(self):
        r = Rig()
        steps = [r.consume_step("npz"), r.consume_step("bkg"), r.patch_step(), r.verify_step()]
        rc, out = self.said(lambda: r.run(steps))
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("verified by an earlier step", out)

    def test_b2_an_unchanged_atime_read_whose_after_identity_differs_stops(self):
        r = Rig({"patch_omni_atime_unchanged": True, "patch_after_ident": True})
        self.assertEqual(r.run(self._chain(r)), job.STOP)
        self.assertIn("(after) is not of the file the verify step hashed", r.stop())

    def test_b2_an_exempt_input_the_receipt_never_reads_stops(self):
        r = Rig({"patch_no_omni_read": True})
        self.assertEqual(r.run(self._chain(r, inputs=[r.lat()])), job.STOP)
        self.assertIn("records no read of its exempt input", r.stop())

    def test_b2_an_exempt_input_without_a_receipt_refuses(self):
        r = Rig()
        st = {k: v for k, v in r.patch_step().items() if k not in ("receipt", "out_field")}
        rc, out = self.said(lambda: r.run(input_steps(r) + [st]))
        self.assertEqual(rc, job.PREFLIGHT)
        self.assertIn("needs a receipt", out)


class TestSourceBracket(unittest.TestCase):
    """MAJOR 1 (read b2-a1-r1): O_NOFOLLOW guards the leaf only; the bracket's two ends"""

    said = staticmethod(said)

    def linked(self, r, real):
        lnk = r.root / ("lnk-" + real.name)
        os.symlink(real, lnk)
        return lnk

    def test_m1_a_src_under_a_symlinked_ancestor_refuses_at_preflight(self):
        r = Rig()
        lnk = self.linked(r, r.root / "cfs")
        st = dict(r.verify_step(), src=str(lnk / r.cfs.name))
        rc, out = self.said(lambda: r.run([st], cfs_dir=str(lnk)))
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("verify-E src", out)
        self.assertIn("is not its realpath", out)
        r = Rig()
        lnk = self.linked(r, r.s8)
        st = dict(r.consume_step("npz"), src=str(lnk / "lat_E.npz"))
        rc, out = self.said(lambda: r.run([st], s8_dump_dir=str(lnk)))
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("consume-npz-E src", out)
        self.assertIn("is not its realpath", out)

    def test_m1_an_ancestor_that_became_a_symlink_after_the_preflight_stops_at_the_open(self):
        r = Rig()
        lnk = self.linked(r, r.root / "cfs")
        with self.assertRaises(job.Refused) as e:
            job.open_source({"name": "v"}, str(lnk / r.cfs.name))
        self.assertEqual(e.exception.code, job.STOP)
        self.assertIn("is not its realpath at the open", str(e.exception))

    def bracket(self, r, during=None):
        src = str(r.cfs)
        fi, before, st0 = job.open_source({"name": "v"}, src)
        if during:
            during(src)
        log = [{}]
        job.close_source({"name": "v"}, src, fi, st0, before, log)
        return log

    def test_m1_the_path_is_lstatted_while_the_fd_is_still_open(self):
        r = Rig()
        calls, orig_close, orig_row = [], job.os.close, job.lstat_row

        def rec_close(fd):
            calls.append("close")
            return orig_close(fd)

        def rec_row(pth):
            calls.append("lstat")
            return orig_row(pth)
        src = str(r.cfs)
        fi, before, st0 = job.open_source({"name": "v"}, src)
        job.os.close, job.lstat_row = rec_close, rec_row
        try:
            job.close_source({"name": "v"}, src, fi, st0, before, [{}])
        finally:
            job.os.close, job.lstat_row = orig_close, orig_row
        self.assertEqual(calls, ["lstat", "close"])

    def test_m1_a_path_row_with_another_ctime_stops(self):
        """a same-size rewrite with its mtime restored still moves ctime: the path's row must carry it"""
        r = Rig()
        orig = job.lstat_row
        job.lstat_row = lambda pth: dict(orig(pth), ctime_ns=orig(pth)["ctime_ns"] + 1)
        try:
            src = str(r.cfs)
            fi, before, st0 = job.os.open(src, os.O_RDONLY), orig(src), os.stat(src)
            with self.assertRaises(job.Refused) as e:
                job.close_source({"name": "v"}, src, fi, st0, before, [{}])
        finally:
            job.lstat_row = orig
        self.assertIn("changed during the read", str(e.exception))
        self.bracket(Rig())                                    # and an untouched source passes

    def test_m1_a_hard_link_made_during_the_read_stops(self):
        r = Rig()
        with self.assertRaises(job.Refused) as e:
            self.bracket(r, lambda src: os.link(src, str(r.root / "second-name")))
        self.assertIn("changed during the read", str(e.exception))

    def test_m1_a_path_row_or_fd_with_two_links_at_the_close_stops(self):
        """nlink is checked at the close by itself (a real link also moves ctime, which would hide a missing check)"""
        for side in ("path", "fd"):
            r = Rig()
            src = str(r.cfs)
            fi, before, st0 = job.open_source({"name": "v"}, src)
            orig_row, orig_fstat = job.lstat_row, job.os.fstat

            class Two:
                def __init__(self, st):
                    self._st = st

                def __getattr__(self, k):
                    return 2 if k == "st_nlink" else getattr(self._st, k)
            if side == "path":
                job.lstat_row = lambda pth: dict(orig_row(pth), nlink=2)
            else:
                job.os.fstat = lambda fd: Two(orig_fstat(fd))
            try:
                with self.assertRaises(job.Refused) as e:
                    job.close_source({"name": "v"}, src, fi, st0, before, [{}])
            finally:
                job.lstat_row, job.os.fstat = orig_row, orig_fstat
            self.assertIn("changed during the read", str(e.exception), side)

    def test_m1_a_write_between_the_closes_lstat_and_fstat_stops(self):
        """the path row matches the open, then a write lands before the fd's fstat: only the fd's identity shows it"""
        r = Rig()
        src = str(r.cfs)
        fi, before, st0 = job.open_source({"name": "v"}, src)
        orig = job.os.fstat

        class Later:
            def __init__(self, st):
                self._st = st

            def __getattr__(self, k):
                return getattr(self._st, k) + (1 if k == "st_ctime_ns" else 0)
        job.os.fstat = lambda fd: Later(orig(fd))
        try:
            with self.assertRaises(job.Refused) as e:
                job.close_source({"name": "v"}, src, fi, st0, before, [{}])
        finally:
            job.os.fstat = orig
        self.assertIn("changed during the read", str(e.exception))

    def test_m1_the_path_must_still_be_its_realpath_at_the_close(self):
        r = Rig()
        orig, n = job.resolves_to_itself, []

        def flips(pth):
            n.append(pth)
            return len(n) <= 2                                 # true at the open (twice), false at the close
        job.resolves_to_itself = flips
        try:
            with self.assertRaises(job.Refused) as e:
                self.bracket(r)
        finally:
            job.resolves_to_itself = orig
        self.assertEqual(len(n), 3)
        self.assertIn("changed during the read", str(e.exception))



class TestConsumeAndBkgIdentity(unittest.TestCase):
    """MAJOR 2 (read b2-a1-r1): consume removes only while its fd holds the inode, never leaves a failed copy, and
    records its own fd's identity; bkgrec hashes and loads ONE fd whose identity is the consume step's copy"""

    def swap_in_same_bytes(self, path):
        tmp = path + ".swap"
        Path(tmp).write_bytes(Path(path).read_bytes())
        os.replace(tmp, path)

    def test_m2_a_readback_from_another_inode_stops_and_leaves_it(self):
        r = Rig()
        orig = job.sha256_ident

        def swapped(pth, code=job.STOP):
            if str(pth) == r.lat():
                self.swap_in_same_bytes(r.lat())
            return orig(pth, code)
        job.sha256_ident = swapped
        try:
            self.assertEqual(r.run([r.consume_step("npz")]), job.STOP)
        finally:
            job.sha256_ident = orig
        self.assertIn("ANOTHER inode at the path", r.stop())
        self.assertIn("left in place (not provably ours)", r.stop())
        self.assertTrue(os.path.lexists(r.lat()))             # not ours: never unlinked

    def test_m2_a_failure_after_the_copy_removes_our_copy(self):
        """an exception in close_source or in the readback used to leave the destination behind"""
        for where in ("close_source", "sha256_ident"):
            r = Rig()
            orig = getattr(job, where)

            def boom(*a, **k):
                if where == "close_source":
                    os.close(a[2])
                raise OSError("boom")
            setattr(job, where, boom)
            try:
                with self.assertRaises(OSError):
                    job.step_consume(r.cfg([]), r.consume_step("npz"), [{}], {})
            finally:
                setattr(job, where, orig)
            self.assertFalse(os.path.lexists(r.lat()), where)

    def test_m2_cleanup_runs_while_our_fd_is_still_open(self):
        r = Rig()
        orig, seen = job.drop_if_mine, []

        def check(dst, fo, mine):
            seen.append(os.fstat(fo).st_ino == mine.st_ino)    # EBADF here if fo were already closed
            return orig(dst, fo, mine)
        job.drop_if_mine = check
        try:
            self.assertEqual(r.run([r.consume_step("npz", want="0" * 64)]), job.STOP)
        finally:
            job.drop_if_mine = orig
        self.assertEqual(seen, [True])
        self.assertFalse(os.path.lexists(r.lat()))
        self.assertIn("the copy was removed", r.stop())

    def test_m2_a_final_name_swapped_after_the_readback_stops(self):
        """read b2-a1-r2: the readback matched our inode, then the name was swapped for the same bytes: consume must
        not return clean with a final name that is not the copy it verified (and must not unlink the stranger)"""
        r = Rig()
        orig, ino = job.sha256_ident, []

        def then_swap(pth, code=job.STOP):
            got = orig(pth, code)
            if str(pth) == r.lat():
                ino.append(os.lstat(pth).st_ino)
                self.swap_in_same_bytes(r.lat())
            return got
        produced, log = {}, [{}]
        job.sha256_ident = then_swap
        try:
            with self.assertRaises(job.Refused) as e:
                job.step_consume(r.cfg([]), r.consume_step("npz"), log, produced)
        finally:
            job.sha256_ident = orig
        self.assertIn("no longer names the copy", str(e.exception))
        self.assertEqual(produced, {})
        self.assertTrue(os.path.lexists(r.lat()), "the stranger at the final name was unlinked")
        self.assertNotEqual(os.lstat(r.lat()).st_ino, ino[0])     # the stranger is left in place
        self.assertEqual(log[-1]["partial"], "left in place (not provably ours)")

    def test_m2_a_bkg_swapped_for_the_same_bytes_refuses(self):
        r = Rig()
        orig = job.step_bkgrec

        def swapped(cfg_, s_, log, produced=None):
            self.swap_in_same_bytes(s_["bkg"])
            return orig(cfg_, s_, log, produced)
        job.step_bkgrec = swapped
        try:
            self.assertEqual(r.run(input_steps(r) + [r.bkg_step()]), job.STOP)
        finally:
            job.step_bkgrec = orig
        self.assertIn("is not the inode the consume step wrote", r.stop())

    def test_m2_bkgrec_loads_the_hashed_fd_and_sees_a_change_during_the_load(self):
        import numpy as np
        r = Rig()
        orig, args = np.load, []

        def rec_load(f, *a, **k):
            args.append(f)
            z = orig(f, *a, **k)
            if not isinstance(f, (str, os.PathLike)):
                os.utime(r.bkg(), ns=(1, 1))
            return z
        np.load = rec_load
        try:
            rc = r.run(input_steps(r) + [r.bkg_step()])
        finally:
            np.load = orig
        self.assertTrue(args and all(not isinstance(a, (str, os.PathLike)) for a in args), args)
        self.assertEqual(rc, job.STOP)
        self.assertIn("changed while it was read", r.stop())



class TestReadA1R2(unittest.TestCase):
    """read b2-a1-r2 (codex-school, the one delta re-check, 2026-12-09): its new BLOCKER and MAJORs, as STOPs"""

    said = staticmethod(said)

    def test_r2_a_driver_operand_relative_to_the_drivers_cwd_refuses_whatever_tool_cwd_says(self):
        """the BLOCKER: a cnull step's npz is opened by the driver in ITS cwd; a tool_cwd on that step must not make
        the scan resolve the word somewhere harmless"""
        r = Rig()
        drv, deep = r.root / "drv", r.root / "a" / "b" / "c"
        drv.mkdir(); deep.mkdir(parents=True)
        w = "../prot/" + r.prot.name                            # from drv: the protected file; from deep: nothing
        st = {"name": "c", "kind": "cnull", "npz": w, "expect_sha256": "0" * 64, "tool_cwd": str(deep)}
        here = os.getcwd()
        os.chdir(drv)
        try:
            self.assertEqual(job.protected_hits(r.cfg([]), [w], str(deep)), [])  # the tool_cwd form alone misses
            rc, out = self.said(lambda: r.run([r.verify_step(), st]))
        finally:
            os.chdir(here)
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("related to a protected path", out)

    def test_r2_a_driver_operand_must_be_literal(self):
        r = Rig()
        for k, st in (("npz", {"name": "c", "kind": "cnull", "npz": "rel/lat_E.npz", "expect_sha256": "0" * 64}),
                      ("bkg", dict(r.bkg_step(), bkg="rel/lat_E_bkg.npz"))):
            rc, out = self.said(lambda: r.run([r.verify_step(), st]))
            self.assertEqual(rc, job.PREFLIGHT, out)
            self.assertIn(f"{st['name']} {k}", out)
            self.assertIn("not an absolute path", out)

    def test_r2_a_url_with_a_dot_component_and_a_query_is_a_hit(self):
        r = Rig()
        d, b = os.path.split(str(r.prot))
        for w in (f"root://h/{d}/./{b}?svcClass=a", f"root://h/{d}//{b}#t", f"xroot://h:1094//{d}/./{b}",
                  f"{d}/./{b}?svcClass=a", f"--in={d}/./{b}#tree"):
            self.assertEqual(job.protected_hits(r.cfg([]), [w]), [w], w)
        self.assertEqual(job.protected_hits(r.cfg([]), [f"root://h/{d}/./{b}.bak?svcClass=a"]), [])

    def test_r2_every_non_step_config_string_is_scanned_before_any_read(self):
        """the protected-list file (or python, env_prefix, ...) naming a protected path refuses before it is hashed"""
        r = Rig()
        hashed, orig = [], job.sha256_nofollow
        job.sha256_nofollow = lambda pth, code=job.STOP: (hashed.append(str(pth)), orig(pth, code))[1]
        try:
            for k in ("protected_list_file", "env_prefix", "deploy"):
                cfg = dict(r.cfg([r.verify_step()]), **{k: str(r.prot)})
                rc, out = self.said(lambda: job.main([r.write_cfg(cfg)], env=r.env(), host=HOST))
                self.assertEqual(rc, job.PREFLIGHT, (k, out))
                self.assertIn("P3 config", out, k)
        finally:
            job.sha256_nofollow = orig
        self.assertNotIn(str(r.prot), hashed)

    def test_r2_p5_comes_before_any_config_word_is_resolved(self):
        r = Rig()
        cp = r.write_cfg(r.cfg([r.verify_step()]))             # built before the spy: Rig.cfg resolves python itself
        seen, orig = [], job.os.path.realpath
        job.os.path.realpath = lambda pth, *a, **k: (seen.append(pth), orig(pth, *a, **k))[1]
        try:
            rc, out = self.said(lambda: job.main([cp], env={}, host=HOST))
        finally:
            job.os.path.realpath = orig
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("P5 not inside a Slurm job", out)
        self.assertEqual(seen, [])

    def test_r2_duplicate_step_names_refuse(self):
        r = Rig()
        steps = input_steps(r) + [dict(r.cexact_step(), name="verify-E")]
        rc, out = self.said(lambda: r.run(steps))
        self.assertEqual(rc, job.PREFLIGHT, out)
        self.assertIn("are not distinct", out)

    def test_r2_an_lstat_error_at_the_end_is_a_cov2d_stop_with_its_record(self):
        r = Rig()
        orig_row, orig_step, done = job.lstat_row, job.run_step, []

        def row(pth):
            if done and str(pth) == str(r.prot):
                raise OSError(5, "Input/output error")
            return orig_row(pth)

        def step(*a, **k):
            got = orig_step(*a, **k)
            done.append(1)
            return got
        job.lstat_row, job.run_step = row, step
        try:
            rc, out = self.said(lambda: r.run([r.verify_step()]))
        except OSError as e:
            self.fail(f"the closing lstat error escaped the driver: {e!r}")
        finally:
            job.lstat_row, job.run_step = orig_row, orig_step
        self.assertEqual(rc, job.COV2D, out)
        pe = r.ns / "out" / "protected-end.json"
        self.assertTrue(pe.is_file(), f"no end record: {out}")
        rec = json.loads(pe.read_text())
        self.assertEqual([c[0] for c in rec["changed"]], [str(r.prot)])
        self.assertIn("lstat_error", rec["after"][0])
        self.assertTrue((r.ns / "out" / "steps.json").is_file())

    def test_r2_an_atime_only_change_at_the_end_is_a_cov2d_stop(self):
        """isolates the atime comparison (os.utime would move ctime too)"""
        r = Rig()
        orig_row, orig_step, done = job.lstat_row, job.run_step, []

        def row(pth):
            got = orig_row(pth)
            return dict(got, atime_ns=got["atime_ns"] + 1) if done and str(pth) == str(r.prot) else got

        def step(*a, **k):
            got = orig_step(*a, **k)
            done.append(1)
            return got
        job.lstat_row, job.run_step = row, step
        try:
            rc, out = self.said(lambda: r.run([r.verify_step()]))
        finally:
            job.lstat_row, job.run_step = orig_row, orig_step
        self.assertEqual(rc, job.COV2D, out)
        pe = r.ns / "out" / "protected-end.json"
        self.assertTrue(pe.is_file(), f"no end record: {out}")
        self.assertEqual(json.loads(pe.read_text())["changed"], [[str(r.prot), ["atime_ns"]]])

    def test_r2_a_file_written_while_it_is_hashed_stops(self):
        r = Rig()
        orig, n = job.os.fstat, []

        class Later:
            def __init__(self, st):
                self._st = st

            def __getattr__(self, k):
                return getattr(self._st, k) + (1 if k == "st_mtime_ns" else 0)

        def fstat(fd):
            n.append(fd)
            return orig(fd) if len(n) == 1 else Later(orig(fd))
        job.os.fstat = fstat
        try:
            with self.assertRaises(job.Refused) as e:
                job.sha256_ident(str(r.cfs))
        finally:
            job.os.fstat = orig
        self.assertIn("changed while it was hashed", str(e.exception))

    def test_r2_open_source_refuses_a_leaf_symlink_by_o_nofollow_alone(self):
        """isolates O_NOFOLLOW: the realpath checks are bypassed, so only the open's flag refuses the link"""
        r = Rig()
        lnk = r.root / "cfs" / "lnk.root"
        os.symlink(r.cfs, lnk)
        orig = job.resolves_to_itself
        job.resolves_to_itself = lambda pth: True
        try:
            with self.assertRaises(Exception) as e:
                fi, _, _ = job.open_source({"name": "v"}, str(lnk))
                os.close(fi)
        finally:
            job.resolves_to_itself = orig
        self.assertIsInstance(e.exception, OSError)            # the open's ELOOP, not a later identity STOP

    def test_r2_atime_modes_nodiratime_and_strict_by_default(self):
        t0 = 100 * 24 * 3600 * 10**9
        mounts = [("/d", "gpfs", "rw,nodiratime,relatime"), ("/s", "ext4", "rw")]
        rows = [{"path": "/d/dir", "type": "dir", "atime_ns": 4, "mtime_ns": 5, "ctime_ns": 5},
                {"path": "/d/file", "type": "file", "atime_ns": 4, "mtime_ns": 5, "ctime_ns": 5},
                {"path": "/s/a", "type": "file", "atime_ns": t0 - 10, "mtime_ns": 5, "ctime_ns": 5}]
        v = job.atime_visibility(rows, t0, mounts)
        self.assertEqual({p: x["read_visible"] for p, x in v.items()}, {"/d/dir": False, "/d/file": True, "/s/a": True})

    def test_r2_pscratch_root_is_never_resolved_opened_or_listed(self):
        """cov2d (fence review of the read-2 delta, 2026-12-09): pscratch_root is left out of the config scan ONLY
        because it is compared lexically; a whole run records every resolve, stat, open and listing of that path
        itself (an lstat is left out: realpath of any path under the root lstats each ancestor)"""
        import builtins
        import glob as glob_mod
        r = Rig()
        root = os.path.normpath(str(r.root))
        calls, saved = [], []
        targets = [(os.path, "realpath"), (os.path, "abspath"), (os, "stat"), (os, "open"), (builtins, "open"),
                   (os, "listdir"), (os, "scandir"), (os, "walk"), (os, "fwalk"), (glob_mod, "glob"),
                   (glob_mod, "iglob"), (os.path, "exists"), (os.path, "isdir"), (os, "access")]
        for mod, name in targets:
            f = getattr(mod, name)
            saved.append((mod, name, f))

            def rec(*a, _n=name, _f=f, **k):
                if a and isinstance(a[0], (str, bytes, os.PathLike)) and \
                        os.path.normpath(os.fsdecode(a[0])) == root:
                    calls.append(_n)
                return _f(*a, **k)
            setattr(mod, name, rec)
        try:
            rc = r.run(input_steps(r))
        finally:
            while saved:
                mod, name, f = saved.pop()
                setattr(mod, name, f)
        self.assertEqual(rc, 0, r.stop())
        self.assertEqual(calls, [])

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
                self.assertEqual(r.run(input_steps(r)), 0, r.stop())
                del r
                gc.collect()
            finally:
                tempfile.tempdir = saved
            self.assertEqual(sorted(os.listdir(private)), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
