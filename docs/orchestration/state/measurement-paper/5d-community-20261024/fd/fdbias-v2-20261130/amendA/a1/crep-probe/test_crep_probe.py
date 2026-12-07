#!/usr/bin/env python3
"""Tests of crep_probe.py (the module under test is CREP_PROBE_PATH, default beside this file, so mutants can run
against a copy). The guard tests run in subprocesses, since an audit hook cannot be removed.
Run: python3 -I -B test_crep_probe.py
"""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = Path(os.environ.get("CREP_PROBE_PATH", HERE / "crep_probe.py"))
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
CONFIG = REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/flux4-20261126/"
                 "production-config.ready.json")
spec = importlib.util.spec_from_file_location("crep_probe_under_test", MOD)
CP = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CP)
COV2D_NINE = (       # cov2d's ruling of 2026-12-06, the 9 paths as listed in the question it answered
    "/pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in/s1/s1_assembly.npz",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
    "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware",
    "/pscratch/sd/j/josephrb/s5p-20260926/bank_detector",
    "/pscratch/sd/j/josephrb/fd-1b-20261030/pins.json",
    "/pscratch/sd/j/josephrb/fd-1b-staged-20261102/stage1/in/flux_universes.npz",
    "/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep",
)
PART_B_KEYS = ["atime_ns", "ctime_ns", "ino", "mtime_ns", "nlink", "path", "present", "size", "type"]


def rows_for(paths, size=None, atime=None):
    out = []
    for p in paths:
        st = os.lstat(p) if os.path.lexists(p) else None
        out.append({"role": "toys", "sha256": "0" * 64, "path": str(p),
                    "size": str(size if size is not None else (st.st_size if st else 0)),
                    "manifest_atime_ns": str(atime if atime is not None else (st.st_atime_ns if st else 0))})
    return out


class Static(unittest.TestCase):
    def test_protected_is_cov2ds_nine_verbatim(self):
        self.assertEqual(CP.PROTECTED, COV2D_NINE)

    def test_no_stat_listing_glob_or_walk_in_the_source(self):
        src = MOD.read_text()
        code = "\n".join(l.split("#", 1)[0] for l in src.splitlines() if not l.lstrip().startswith(("#", '"', "-")))
        for pat in (r"\bos\.stat\(", r"\.stat\(", r"listdir\(", r"scandir\(", r"\bglob\b", r"os\.walk", r"\.iterdir\(",
                    r"follow_symlinks", r"realpath", r"readlink"):
            self.assertIsNone(re.search(pat, code), pat)

    def test_refused_events(self):
        self.assertEqual(CP.REFUSED_EVENTS, ("open", "os.listdir", "os.scandir"))


class ListAndCheck(unittest.TestCase):
    def test_list_sha(self):
        raw = (HERE / "crep-list.tsv").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CP.LIST_SHA)
        rows = CP.parse_list(raw)
        self.assertEqual(len(rows), 534)
        with self.assertRaises(CP.Refusal):
            CP.parse_list(raw + b"\n")

    def test_check_passes_on_the_real_config(self):
        rows = CP.parse_list((HERE / "crep-list.tsv").read_bytes())
        res = CP.check(rows, CONFIG)
        self.assertEqual((res["part_a_hits"], res["part_b_all_protected"]), (0, True))

    def test_check_refuses_a_protected_part_a_path(self):
        rows = CP.parse_list((HERE / "crep-list.tsv").read_bytes())
        with tempfile.TemporaryDirectory() as d:
            prot = json.loads(CONFIG.read_text())["cov2d_protected_paths"]
            cfg = Path(d) / "c.json"
            cfg.write_text(json.dumps({"cov2d_protected_paths": prot[:-1] + ["/pscratch/sd/j/josephrb/ll5d-unfolds-r2"]}))
            with self.assertRaisesRegex(CP.Refusal, "Part A"):
                CP.check(rows, cfg)

    def test_check_refuses_an_unprotected_part_b_path(self):
        rows = CP.parse_list((HERE / "crep-list.tsv").read_bytes())
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "c.json"
            cfg.write_text(json.dumps({"cov2d_protected_paths": ["/x/p%d" % i for i in range(36)]}))
            with self.assertRaisesRegex(CP.Refusal, "Part B"):
                CP.check(rows, cfg)

    def test_check_needs_36(self):
        rows = CP.parse_list((HERE / "crep-list.tsv").read_bytes())
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "c.json"
            cfg.write_text(json.dumps({"cov2d_protected_paths": ["/x"]}))
            with self.assertRaisesRegex(CP.Refusal, "expected 36"):
                CP.check(rows, cfg)


class Probe(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        self.f = self.d / "f.npz"
        self.f.write_bytes(b"x" * 100)
        self.dir = self.d / "adir"
        self.dir.mkdir()
        self.link = self.d / "link"
        self.link.symlink_to(self.f)

    def tearDown(self):
        self.t.cleanup()

    def test_fields_and_types(self):
        st, rec = CP.lstat_fields(str(self.f))
        self.assertEqual((rec["present"], rec["type"], rec["size"]), (True, "file", 100))
        self.assertEqual(sorted(rec), PART_B_KEYS)
        self.assertEqual(CP.lstat_fields(str(self.dir))[1]["type"], "dir")
        self.assertEqual(CP.lstat_fields(str(self.d / "absent"))[1], {"path": str(self.d / "absent"), "present": False})

    def test_a_link_is_recorded_not_followed(self):
        _, rec = CP.lstat_fields(str(self.link))
        self.assertEqual(rec["type"], "link")
        self.assertNotEqual(rec["size"], 100)               # the link's own size, never the target's
        self.assertEqual(rec["ino"], os.lstat(self.link).st_ino)
        self.assertNotEqual(rec["ino"], os.lstat(self.f).st_ino)

    def test_probe_part_a(self):
        rows = rows_for([self.f, self.d / "absent"])
        rows += rows_for([self.f], size=99)                 # a size mismatch
        rows += rows_for([self.f], atime=1)                 # an atime moved since the manifest
        res = CP.probe(rows, now=os.lstat(self.f).st_atime_ns / 1e9 + 86400 * 2)
        a = res["part_a"]
        self.assertEqual((a["rows"], a["present"], a["absent"]), (4, 3, 1))
        self.assertEqual(a["absent_paths"], [str(self.d / "absent")])
        self.assertEqual(a["size_mismatch"], [str(self.f)])
        self.assertEqual(a["atime_moved_since_manifest"], 1)
        self.assertAlmostEqual(a["oldest_atime_age_days"], 2.0, places=3)
        self.assertEqual(a["per_path"][0]["atime_age_days"], 2.0)

    def test_probe_part_a_not_regular(self):
        res = CP.probe(rows_for([self.dir, self.link]))
        self.assertEqual(res["part_a"]["not_regular_file"], [str(self.dir), str(self.link)])

    def test_part_b_records_only_the_allowed_fields(self):
        res = CP.probe([])
        self.assertEqual([x["path"] for x in res["part_b"]["per_path"]], list(COV2D_NINE))
        for x in res["part_b"]["per_path"]:
            self.assertTrue(set(x) <= set(PART_B_KEYS), x)


GUARD_SCRIPT = textwrap.dedent("""
    import importlib.util, json, os, sys
    spec = importlib.util.spec_from_file_location("m", sys.argv[1]); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    d = sys.argv[2]
    out = {"guard": m.guard(), "trips_after_selftest": len(m.TRIPS)}
    def tries(name, fn):
        try:
            fn(); out[name] = "allowed"
        except PermissionError as e:
            out[name] = "refused" if "crep_probe guard" in str(e) else "other"
    tries("open", lambda: open(os.path.join(d, "f")))
    tries("os_open", lambda: os.open(os.path.join(d, "f"), os.O_RDONLY))
    tries("listdir", lambda: os.listdir(d))
    tries("scandir", lambda: list(os.scandir(d)))
    tries("walk", lambda: list(os.walk(d)))
    out["lstat_ok"] = os.lstat(os.path.join(d, "f")).st_size == 3
    out["trips"] = len(m.TRIPS)
    print(json.dumps(out))
""")


class Guard(unittest.TestCase):
    def test_guard_refuses_open_listdir_scandir(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "f").write_text("abc")
            s = Path(d, "g.py")
            s.write_text(GUARD_SCRIPT)
            p = subprocess.run([sys.executable, "-I", "-B", str(s), str(MOD), d], capture_output=True, text=True,
                               timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            out = json.loads(p.stdout.strip().splitlines()[-1])
            self.assertEqual(out["guard"], True)
            self.assertEqual(out["trips_after_selftest"], 0)
            for k in ("open", "os_open", "listdir", "scandir"):
                self.assertEqual(out[k], "refused", k)
            self.assertTrue(out["lstat_ok"])
            self.assertGreaterEqual(out["trips"], 4)

    def test_remote_script_runs_guarded_and_clean(self):
        p = subprocess.run([sys.executable, "-I", "-B", "-S", "-"], input=(HERE / "crep-probe-remote.py").read_text(),
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual((res["mode"], res["guard_trips"]), ("probe", 0))
        self.assertEqual((res["part_a"]["rows"], res["part_b"]["rows"]), (534, 9))


if __name__ == "__main__":
    unittest.main(verbosity=2)
