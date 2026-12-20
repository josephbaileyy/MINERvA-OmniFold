#!/usr/bin/env python3
"""Tests of check_ms135_validation.py. The planted receipts are built in a temporary directory from THIS checkout's
real 135 table, release manifest and wrapper digests: only the fetch output is synthetic, so a PASS plant passes
exactly the repository pins the real run must meet. Each FAIL plant changes one thing and asserts the criterion it
must trip, the VERDICT and the rc. The real-format tests read final-members' committed production fetch
(``final-members-run-20261211/fetch-20261211T094714Z``), whose m7g and m7b ran ms_genie_mec's and
ms_closure_nuwro's argv at an older ens_capture (the finding behind DIR-RULING-MS139-VALIDATION-1218).

    python3 -I -B test_check_ms135_validation.py
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_ms135_validation as cv  # noqa: E402

REPO = HERE.parents[6]
FM = REPO / cv.PKG / "ensemble-20261207/final-members-run-20261211/fetch-20261211T094714Z"
FM_PW = "/pscratch/sd/j/josephrb/ensemble-final-20261211"
MAIN, REPEAT = "63500001", "63500002"
OLD_CAPTURE = "fde4651f64f8063e4df6a28cf912b3595042f951c7552b0e2be87470e47e5ef5"   # m7g's recorded ens_capture


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def dump(o) -> bytes:
    return (json.dumps(o, indent=1, sort_keys=True) + "\n").encode()


class Model:
    """A synthetic 135 submit fetch: per attempt a run record and a rerun-check, rendered as fetch_ms.sh prints."""

    def __init__(self, repo: dict, pw: str = cv.PW):
        self.pw, self.rc_file, self.extra_lines, self.end, self.main_line = pw, "0\n", [], True, MAIN
        self.manifest_extra, self.manifest_drop, self.manifest_override = {}, set(), {}
        self.body_override, self.drop_files = {}, set()
        # fetch_ms.sh: a NEW PW/rerun/<UTC>/ per fetch, announced by "== RERUN-CHECK <UTC>"; "rerun <a> rc=<r>" each
        self.stamp, self.stamp_lines, self.rc_line, self.stale = "20261218T190030Z", None, {}, {}
        self.att = {}
        for k, (a, row) in enumerate(sorted(repo["rows"].items())):
            prod, task = row["product"], row["product"][:-4]
            stem = f"RUN-pvl_unfold-{task}-{MAIN}-{100 + k}"
            psha = h(f"product {a}")
            files = {"L-5D-PV.npz": "0" * 64}
            run = {"schema": "ensemble-run/1", "verdict": "PASS", "mode": "reproduction", "definition": "135",
                   "writer": "pvl_unfold", "role": row["role"], "class": cv.CLASS, "refused": None, "writer_rc": 0,
                   "slurm_job": MAIN, "code_sha256": dict(repo["code"]),
                   "code_guard": {"pass": True, "rows": [{"pass": True, "files": files, "reference": prod,
                                                          "differ": {}, "n_files": 1}]},
                   "complete": {"pass": True, "n_expected": 1, "n_pass": 1, "unexpected_products": [],
                                "rows": [{"product": prod, "pass": True}]},
                   "side_files": [{"product": prod, "product_sha256": psha, "side": f"{task}.union.npz",
                                   "side_sha256": h(f"side {a}")}],
                   "writer_argv": [f"{pw}/main/{a}/{prod}" if x == f"{{OUT}}/{prod}" else x for x in row["argv"]]}
            rerun = {"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1,
                     "member_set": {"missing": [], "extra": []},
                     "rows": [{"product": prod, "pass": True, "members_equal": True,
                               "arrays": {"weights": True, "cells": True}, "meta_equal_minus_per_run": True,
                               "per_run_presence_differs": [],
                               "path_content": {"ratio_file": {"pass": True, "sha256": row["ratio_sha"],
                                                               "remade_sha256": row["ratio_sha"],
                                                               "remade_path": "/x/r.json", "saved_path": "/y/r.json"}},
                               "a3": {}, "saved_sha256": row["ref"], "remade_sha256": psha}]}
            self.att[a] = {"run": run, "rerun": rerun, "stem": stem, "prod": prod, "psha": psha,
                           "rman": f"{prod}\t{row['ref']}\n", "made": True, "n_done": 1}

    def render(self, d: Path) -> Path:
        files, man = [], {}
        for a, x in sorted(self.att.items()):
            if not x["made"]:
                continue
            rec = f"main/{a}/ensemble-union/{x['stem']}.json"
            rd = f"rerun/{self.stamp}"
            bodies = {rec: dump(x["run"]), f"{rd}/{a}.json": dump(x["rerun"]),
                      f"{rd}/{a}.manifest": x["rman"].encode(), f"{rd}/{a}.log": b'{"rerun": "PASS"}\n'}
            for rel, b in bodies.items():
                b = self.body_override.get(rel, b)
                if rel not in self.drop_files:
                    files.append((rel, b))
                man[rel] = (hashlib.sha256(b).hexdigest(), len(b))
            man[f"main/{a}/{x['prod']}"] = (x["psha"], 95841)
            for i in range(x["n_done"]):
                s = x["stem"] if i == 0 else x["stem"][:-3] + str(900 + i)
                man[f"main/{a}/{s}.done"] = (h(f"done {a} {i}"), 695)
                man[f"main/{a}/{s}.SHA256SUMS"] = (h(f"sums {a} {i}"), 339)
        for rel, b in self.stale.items():   # an earlier fetch's rerun directory, still under PW
            files.append((rel, b))
            man[rel] = (hashlib.sha256(b).hexdigest(), len(b))
        man.update(self.manifest_extra)
        man.update(self.manifest_override)
        for r in self.manifest_drop:
            man.pop(r, None)
        out = [b"host=login01 start=2026-12-18T19:00:00Z\n", f"main job {self.main_line}\nrepeat job {REPEAT}\n".encode()]
        for rel, b in files:
            if not rel.startswith("rerun/"):
                hdr_sha = self.body_override.get(("hdr", rel)) or hashlib.sha256(b).hexdigest()
                out.append(f"== FILE {self.pw}/{rel} sha256={hdr_sha} bytes={len(b)}\n".encode() + b + b"\n")
        for ln in (self.stamp_lines if self.stamp_lines is not None else [f"== RERUN-CHECK {self.stamp}"]):
            out.append(ln.encode() + b"\n")
        for a, x in sorted(self.att.items()):
            if x["made"]:
                out.append(self.rc_line.get(a, f"rerun {a} rc=0").encode() + b"\n")
        for rel, b in files:
            if rel.startswith("rerun/"):
                out.append(f"== FILE {self.pw}/{rel} sha256={hashlib.sha256(b).hexdigest()} bytes={len(b)}\n".encode()
                           + b + b"\n")
        out += [x.encode() for x in self.extra_lines]
        out.append(cv.MAN_HDR + b"\n")
        out += [f"{s}\t{n}\t{r}\n".encode() for r, (s, n) in sorted(man.items())]
        if self.end:
            out.append(b"end=2026-12-18T19:01:00Z rc=0\n")
        d.mkdir(parents=True, exist_ok=True)
        (d / "s.out").write_bytes(b"".join(out))
        (d / "s-rc.txt").write_text(self.rc_file)
        return d


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = cv.load_repo(REPO)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.m = Model(self.repo)

    def run_model(self, m=None):
        d = (m or self.m).render(Path(self.tmp.name) / "r")
        return cv.check(d, REPO)

    def assertFails(self, crit: str, attempt: str = "ms_genie_mec", m=None):
        rc, lines = self.run_model(m)
        self.assertEqual(rc, 1, "\n".join(lines))
        self.assertIn("VERDICT FAIL (both validations and C-BIND-CLASS)", lines)
        hit = [x for x in lines if x.startswith(f"FAIL {crit} {attempt}")]
        self.assertTrue(hit, f"no 'FAIL {crit} {attempt}' in:\n" + "\n".join(lines))
        return lines


class Pass(Base):
    def test_the_pass_plant_passes_every_criterion(self):
        rc, lines = self.run_model()
        self.assertEqual(rc, 0, "\n".join(lines))
        self.assertEqual([x for x in lines if x.startswith("FAIL")], [])
        for a in cv.VALIDATIONS:
            for c in ("R-FETCH", "R-MANIFEST", "R-RUNFILE", "R-RUN", "R-ARGV", "R-CODE", "R-PRODUCT",
                      "R-RERUNFILE", "C-BIND"):
                self.assertEqual(sum(x.startswith(f"PASS {c} {a}") for x in lines), 1, (c, a))
        self.assertTrue(any(x.startswith("PASS C-BIND-CLASS run : 6/6 rows PASS; the run produced 6/6") for x in lines))
        self.assertIn("VERDICT PASS (both validations and C-BIND-CLASS)", lines)

    def test_the_cli_prints_the_verdict_and_returns_its_rc(self):
        d = self.m.render(Path(self.tmp.name) / "cli")
        self.assertEqual(cv.main(["--receipt", str(d), "--repo", str(REPO)]), 0)

    def test_the_expected_count_cites_the_table_lines(self):
        rc, lines = self.run_model()
        cite = [x for x in lines if "C-BIND-CLASS run" in x][0]
        self.assertIn(cv.TABLE, cite)
        for a, k in self.repo["lines"].items():
            self.assertIn(f"{a}:{k}", cite)
            text = (REPO / cv.TABLE).read_text().splitlines()[k - 1]
            self.assertIn(f'"attempt": "{a}"', text)


class FetchPlants(Base):
    def test_rc_file_not_zero(self):
        self.m.rc_file = "3\n"
        self.assertFails("R-FETCH")

    def test_a_fetch_error_line(self):
        self.m.extra_lines = ["FETCH-ERROR sha256sum rerun/x.json\n"]
        self.assertFails("R-FETCH")

    def test_no_end_line(self):
        self.m.end = False
        self.assertFails("R-FETCH")

    def test_the_records_job_is_not_the_fetchs_main_job(self):
        self.m.main_line = "63500007"
        self.assertFails("R-RUN")

    def test_a_smoke_or_other_pw_receipt(self):
        self.m = Model(self.repo, pw="/pscratch/sd/j/josephrb/ensemble-ms-smoke-20261212")
        self.assertFails("R-RUNFILE")
        self.assertFails("R-ARGV")


class ManifestAndFilePlants(Base):
    def test_two_done_markers(self):
        self.m.att["ms_genie_mec"]["n_done"] = 2
        self.assertFails("R-MANIFEST")

    def test_no_rerun_manifest(self):
        self.m.manifest_drop.add(f"rerun/{self.m.stamp}/ms_closure_nuwro.manifest")
        self.m.drop_files.add(f"rerun/{self.m.stamp}/ms_closure_nuwro.manifest")
        self.assertFails("R-MANIFEST", "ms_closure_nuwro")
        self.assertFails("R-RERUNFILE", "ms_closure_nuwro")

    def test_run_record_header_digest_is_not_its_bytes(self):
        rel = f"main/ms_genie_mec/ensemble-union/{self.m.att['ms_genie_mec']['stem']}.json"
        self.m.body_override[("hdr", rel)] = "a" * 64
        self.assertFails("R-RUNFILE")

    def test_run_record_manifest_row_differs(self):
        rel = f"main/ms_genie_mec/ensemble-union/{self.m.att['ms_genie_mec']['stem']}.json"
        self.m.manifest_override[rel] = ("b" * 64, 10)
        self.assertFails("R-RUNFILE")

    def test_run_record_not_strict_json(self):
        rel = f"main/ms_closure_nuwro/ensemble-union/{self.m.att['ms_closure_nuwro']['stem']}.json"
        self.m.body_override[rel] = b'{"verdict": "PASS", "verdict": "PASS"}\n'
        self.assertFails("R-RUNFILE", "ms_closure_nuwro")


class RunPlants(Base):
    def plant(self, key, value, a="ms_genie_mec", crit="R-RUN"):
        self.m.att[a]["run"][key] = value
        return self.assertFails(crit, a)

    def test_verdict_fail(self):
        self.plant("verdict", "FAIL")

    def test_reference_free_mode(self):
        self.plant("mode", "reference-free")

    def test_definition_139(self):
        self.plant("definition", "139")

    def test_other_class(self):
        self.plant("class", "closure and coverage (F0, 8,545)")

    def test_role_swapped(self):
        self.plant("role", "data", a="ms_closure_nuwro")

    def test_other_job(self):
        self.plant("slurm_job", "63500009")

    def test_refused_present(self):
        self.plant("refused", "C-NOREF")

    def test_complete_not_one_of_one(self):
        c = copy.deepcopy(self.m.att["ms_genie_mec"]["run"]["complete"])
        c["n_pass"] = 0
        self.plant("complete", c)

    def test_argv_seed_changed(self):
        argv = list(self.m.att["ms_genie_mec"]["run"]["writer_argv"])
        argv[argv.index("--estimator-seed") + 1] = "43"
        self.plant("writer_argv", argv, crit="R-ARGV")

    def test_argv_out_elsewhere(self):
        argv = [x.replace("/main/", "/repeat/") for x in self.m.att["ms_closure_nuwro"]["run"]["writer_argv"]]
        self.plant("writer_argv", argv, a="ms_closure_nuwro", crit="R-ARGV")

    def test_old_ens_capture_digest(self):
        cs = dict(self.m.att["ms_genie_mec"]["run"]["code_sha256"], **{"ens_capture.py": OLD_CAPTURE})
        lines = self.plant("code_sha256", cs, crit="R-CODE")
        self.assertTrue(any("['ens_capture.py']" in x for x in lines if x.startswith("FAIL R-CODE")))

    def test_an_extra_code_digest(self):
        cs = dict(self.m.att["ms_genie_mec"]["run"]["code_sha256"], **{"fixval_core.py": "c" * 64})
        self.plant("code_sha256", cs, crit="R-CODE")

    def test_code_guard_two_file_sets(self):
        g = copy.deepcopy(self.m.att["ms_genie_mec"]["run"]["code_guard"])
        g["rows"].append(dict(g["rows"][0], files={"other.py": "d" * 64}))
        self.plant("code_guard", g, crit="R-CODE")

    def test_code_guard_read_from_another_reference(self):
        g = copy.deepcopy(self.m.att["ms_closure_nuwro"]["run"]["code_guard"])
        g["rows"][0]["reference"] = "L-5D-PV_e_nuwro.npz"
        self.plant("code_guard", g, a="ms_closure_nuwro", crit="R-CODE")

    def test_side_row_digest_not_the_manifest(self):
        s = copy.deepcopy(self.m.att["ms_genie_mec"]["run"]["side_files"])
        s[0]["product_sha256"] = "e" * 64
        self.plant("side_files", s, crit="R-PRODUCT")


class RerunPlants(Base):
    def row(self, a="ms_genie_mec"):
        return self.m.att[a]["rerun"]["rows"][0]

    def test_rerun_manifest_names_another_reference(self):
        self.m.att["ms_genie_mec"]["rman"] = f"{self.m.att['ms_genie_mec']['prod']}\t{'f' * 64}\n"
        self.assertFails("R-RERUNFILE")

    def test_rerun_duplicate_key(self):
        self.m.body_override[f"rerun/{self.m.stamp}/ms_closure_nuwro.json"] = b'{"pass": true, "pass": true}\n'
        self.assertFails("R-RERUNFILE", "ms_closure_nuwro")
        self.assertFails("C-BIND", "ms_closure_nuwro")

    def test_rerun_fail(self):
        self.m.att["ms_genie_mec"]["rerun"]["pass"] = False
        self.assertFails("C-BIND")

    def test_member_set_extra(self):
        self.m.att["ms_genie_mec"]["rerun"]["member_set"]["extra"] = ["x.npz"]
        self.assertFails("C-BIND")

    def test_one_array_differs(self):
        self.row()["arrays"]["cells"] = False
        self.assertFails("C-BIND")

    def test_meta_differs(self):
        self.row("ms_closure_nuwro")["meta_equal_minus_per_run"] = False
        self.assertFails("C-BIND", "ms_closure_nuwro")

    def test_ratio_digest_not_the_tables(self):
        pc = self.row()["path_content"]["ratio_file"]
        pc["sha256"] = pc["remade_sha256"] = "1" * 64
        self.assertFails("C-BIND")

    def test_a_pins_pair_relocation(self):
        self.row()["a3"] = {"pins_pair": {"pass": True}}
        self.assertFails("C-BIND")

    def test_remade_is_not_the_product(self):
        self.row()["remade_sha256"] = "2" * 64
        self.assertFails("C-BIND")

    def test_saved_is_not_the_reference(self):
        self.row("ms_closure_nuwro")["saved_sha256"] = "3" * 64
        self.assertFails("C-BIND", "ms_closure_nuwro")


class ReleaseDisagrees(Base):
    def test_saved_must_also_be_the_release_manifests_digest(self):
        # the real table and release agree (RealRepo); a repository where they did not must fail C-BIND
        a = "ms_genie_mec"
        x = self.m.att[a]
        repo = copy.deepcopy(self.repo)
        ok, _ = cv.cbind(x["rerun"], repo["rows"][a], repo, x["psha"], (x["psha"], 95841))
        self.assertTrue(ok)
        repo["saved"][x["prod"]] = "4" * 64
        ok, why = cv.cbind(x["rerun"], repo["rows"][a], repo, x["psha"], (x["psha"], 95841))
        self.assertFalse(ok)
        self.assertIn("'saved'", why)


class ClassPlants(Base):
    def test_a_non_validation_rerun_fails(self):
        self.m.att["ms_gibuu"]["rerun"]["pass"] = False
        lines = self.assertFails("C-BIND-CLASS", "run")
        self.assertIn("VALIDATION ms_genie_mec PASS (9/9 criteria)", lines)
        self.assertTrue(any(x.startswith("  FAIL rerun ms_gibuu") for x in lines))

    def test_the_run_produced_five_rows(self):
        self.m.att["ms_tune_v1"]["made"] = False
        lines = self.assertFails("C-BIND-CLASS", "run")
        self.assertTrue(any("5/6 rows PASS; the run produced 5/6" in x for x in lines), "\n".join(lines))


class Refusals(Base):
    def test_release_pin_must_hold(self):
        d = self.m.render(Path(self.tmp.name) / "r")
        with self.assertRaises(cv.Refused):
            cv.check(d, REPO, release_sha="0" * 64)

    def test_no_s_out_is_rc_2(self):
        d = Path(self.tmp.name) / "empty"
        d.mkdir()
        self.assertEqual(cv.main(["--receipt", str(d), "--repo", str(REPO)]), 2)


class RerunLayoutPlants(Base):
    """fetch_ms.sh's layout (DIR-RULING-MS135-E08-LAYOUT-1219): PW/rerun/<UTC>/<a>.{json,manifest}, chosen by the
    fetch's one "== RERUN-CHECK <UTC>" header, never by "latest"."""

    def test_the_stamped_layout_passes(self):
        rc, lines = self.run_model()
        self.assertEqual(rc, 0, "\n".join(lines))
        self.assertIn(f"PASS R-RERUNFILE ms_genie_mec : rerun/{self.m.stamp}/ms_genie_mec.json", lines)

    def test_the_old_flat_layout_fails(self):
        for a, x in self.m.att.items():
            for ext in ("json", "manifest", "log"):
                rel = f"rerun/{self.m.stamp}/{a}.{ext}"
                body = dump(x["rerun"]) if ext == "json" else (x["rman"].encode() if ext == "manifest" else b"{}\n")
                self.m.drop_files.add(rel)
                self.m.manifest_drop.add(rel)
                self.m.stale[f"rerun/{a}.{ext}"] = body
        self.assertFails("R-RERUNFILE")
        self.assertFails("C-BIND", "ms_closure_nuwro")

    def test_no_rerun_check_header(self):
        self.m.stamp_lines = []
        self.assertFails("R-RERUNFILE")

    def test_a_header_without_a_stamp(self):
        self.m.stamp_lines = ["== RERUN-CHECK"]
        self.assertFails("R-FETCH")
        self.assertFails("R-RERUNFILE")

    def test_two_rerun_check_headers(self):
        self.m.stamp_lines = [f"== RERUN-CHECK {self.m.stamp}", "== RERUN-CHECK 20261218T190100Z"]
        self.assertFails("R-FETCH")

    def test_a_stale_directory_does_not_stand_in_for_a_missing_row_file(self):
        """The stamped directory lacks ms_gibuu.json; an earlier fetch's PASS copy is still under PW and listed."""
        x, rel = self.m.att["ms_gibuu"], f"rerun/{self.m.stamp}/ms_gibuu.json"
        self.m.drop_files.add(rel)
        self.m.manifest_drop.add(rel)
        self.m.stale["rerun/20261218T180000Z/ms_gibuu.json"] = dump(x["rerun"])
        self.m.stale["rerun/20261218T180000Z/ms_gibuu.manifest"] = x["rman"].encode()
        rc, lines = self.run_model()
        self.assertEqual(rc, 1, "\n".join(lines))
        self.assertTrue(any(y.startswith("FAIL C-BIND-CLASS run") for y in lines), lines)
        self.assertTrue(any(y.startswith("  FAIL rerun ms_gibuu") for y in lines), lines)

    def test_a_later_stray_directory_is_not_read(self):
        """A directory newer than the stamp, holding a FAILing rerun, is ignored: only the stamp's directory counts."""
        bad = copy.deepcopy(self.m.att["ms_genie_mec"]["rerun"])
        bad["pass"] = False
        self.m.stale["rerun/20261218T235959Z/ms_genie_mec.json"] = dump(bad)
        rc, lines = self.run_model()
        self.assertEqual(rc, 0, "\n".join(lines))

    def test_rerun_rc_9_line(self):
        self.m.rc_line["ms_genie_mec"] = "rerun ms_genie_mec rc=9"
        self.assertFails("R-RERUNFILE")

    def test_rerun_rc_line_missing_for_a_class_row(self):
        self.m.rc_line["ms_nuwro"] = "rerun ms_nuwro: no main-pass product L-5D-PV_e_nuwro.npz"
        rc, lines = self.run_model()
        self.assertEqual(rc, 1, "\n".join(lines))
        self.assertTrue(any(y.startswith("  FAIL rerun ms_nuwro") for y in lines), lines)

    def test_wrong_reference_sha_in_the_stamped_manifest(self):
        a = "ms_genie_mec"
        self.m.att[a]["rman"] = f"{self.m.att[a]['prod']}\t{'e' * 64}\n"
        self.assertFails("R-RERUNFILE", a)


MS135_RCPT = cv.PKG + "/ensemble-20261207/model-spread-b-20261211/receipts/fetch-20261219T233328Z"
MS135_COMMIT = "87d1e9aa9f288825e52dc04213fa8fe4d830d9ad"   # receipts/ms135-submit-20261219, committed unread


def _ms135_bytes(name: str) -> bytes:
    """The committed 135 submit fetch receipt: from the tree if it is merged, else from its commit object."""
    p = REPO / MS135_RCPT / name
    if p.is_file():
        return p.read_bytes()
    import subprocess
    r = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"{MS135_COMMIT}:{MS135_RCPT}/{name}"],
                       capture_output=True)
    if r.returncode != 0:
        raise AssertionError(f"the MS135 receipt {name} is in neither the tree nor commit {MS135_COMMIT[:12]}")
    return r.stdout


class UtcStamp(unittest.TestCase):
    """utc_stamp_ok: the fixed-width form AND a real UTC time (strict datetime parse)."""

    def test_real_stamps(self):
        for st in ("20261219T233332Z", "20240229T000000Z", "20261231T235959Z"):
            self.assertTrue(cv.utc_stamp_ok(st), st)

    def test_impossible_or_malformed(self):
        for st in ("20260230T190030Z", "20250229T000000Z", "20261301T000000Z", "20261200T000000Z",
                   "20261219T240000Z", "20261219T236000Z", "20261219T235960Z", "20261219-233332",
                   "2026121T233332Z", "20261219T233332", ""):
            self.assertFalse(cv.utc_stamp_ok(st), st)


class RealMS135(unittest.TestCase):
    """The REAL 135 submit fetch (fetch-20261219T233328Z, s.out 0953bcc2): PASS, and two mutants of it FAIL."""

    @classmethod
    def setUpClass(cls):
        cls.raw, cls.rc = _ms135_bytes("s.out"), _ms135_bytes("s-rc.txt")
        assert hashlib.sha256(cls.raw).hexdigest() == "0953bcc22e5b480c2dfff04a66fb539cf504a81cfd7f2d6f3a6a9cf1bc397dcd"

    def run_raw(self, raw: bytes):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "s.out").write_bytes(raw)
            (d / "s-rc.txt").write_bytes(self.rc)
            return cv.check(d, REPO)

    @staticmethod
    def _replace_file(raw: bytes, rel: str, new: bytes | None) -> bytes:
        """Swap (or drop, new=None) PW/rel's FILE section and its MANIFEST row, keeping header and row consistent,
        so only the binding under test can fail."""
        hdr = re.compile(rb"== FILE " + re.escape(f"{cv.PW}/{rel}".encode()) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n")
        m = hdr.search(raw)
        assert m, rel
        old_sha, n = m.group(1), int(m.group(2))
        end = m.end() + n + 1
        man_old = old_sha + b"\t" + str(n).encode() + b"\t" + rel.encode() + b"\n"
        assert raw.count(man_old) == 1, rel
        if new is None:
            return raw[:m.start()] + raw[end:].replace(man_old, b"")
        ns = hashlib.sha256(new).hexdigest().encode()
        sec = b"== FILE " + f"{cv.PW}/{rel}".encode() + b" sha256=" + ns + b" bytes=" + str(len(new)).encode() + b"\n" + new + b"\n"
        return raw[:m.start()] + sec + raw[end:].replace(man_old, ns + b"\t" + str(len(new)).encode() + b"\t" + rel.encode() + b"\n")

    def test_the_real_receipt_passes(self):
        rc, lines = self.run_raw(self.raw)
        self.assertEqual(rc, 0, "\n".join(lines))
        self.assertEqual(lines[-1], "VERDICT PASS (both validations and C-BIND-CLASS)")
        self.assertTrue(any(x.startswith("PASS C-BIND-CLASS run : 6/6 rows PASS") for x in lines), lines)

    def test_mutant_wrong_reference_sha_fails(self):
        rel = "rerun/20261219T233332Z/ms_genie_mec.manifest"
        raw = self._replace_file(self.raw, rel, b"L-5D-PV_e_genie_mec.npz\t" + b"e" * 64 + b"\n")
        rc, lines = self.run_raw(raw)
        self.assertEqual(rc, 1, "\n".join(lines))
        self.assertTrue(any(x.startswith("FAIL R-RERUNFILE ms_genie_mec") and "table reference" in x for x in lines), lines)

    def test_mutant_wrong_remade_sha_fails_c_bind(self):
        rel = "rerun/20261219T233332Z/ms_closure_nuwro.json"
        m = re.search(rb"== FILE " + re.escape(f"{cv.PW}/{rel}".encode()) + rb" sha256=[0-9a-f]{64} bytes=([0-9]+)\n", self.raw)
        body = self.raw[m.end():m.end() + int(m.group(1))]
        doc = json.loads(body)
        doc["rows"][0]["remade_sha256"] = "f" * 64
        rc, lines = self.run_raw(self._replace_file(self.raw, rel, dump(doc)))
        self.assertEqual(rc, 1, "\n".join(lines))
        self.assertTrue(any(x.startswith("FAIL C-BIND ms_closure_nuwro") and "remade" in x for x in lines), lines)
        self.assertTrue(any(x.startswith("  FAIL rerun ms_closure_nuwro") for x in lines), lines)

    def test_mutant_missing_row_file_fails(self):
        rc, lines = self.run_raw(self._replace_file(self.raw, "rerun/20261219T233332Z/ms_gibuu.json", None))
        self.assertEqual(rc, 1, "\n".join(lines))
        self.assertTrue(any(x.startswith("FAIL C-BIND-CLASS run : 5/6") for x in lines), lines)
        self.assertTrue(any(x.startswith("  FAIL rerun ms_gibuu") for x in lines), lines)


class RealFormat(unittest.TestCase):
    """final-members' committed production fetch (the same fetch_src family, no RERUN-CHECK section)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = (FM / "s.out").read_bytes()
        cls.fetch = cv.parse_fetch(cls.raw)
        cls.repo = cv.load_repo(REPO)

    def test_the_real_fetch_parses_whole(self):
        f = self.fetch
        self.assertEqual((f["problems"], f["errors"], f["end_rc"], f["main_job"]), ([], [], 0, "63004281"))
        # expected counts measured independently of the parser: header lines that start a line in s.out
        heads = [x for x in self.raw.split(b"\n") if x.startswith(b"== FILE ")]
        self.assertEqual(len(f["files"]), len(heads))
        man = self.raw.split(cv.MAN_HDR + b"\n", 1)[1].split(b"\n")
        self.assertEqual(len(f["manifest"]), sum(1 for x in man if x.count(b"\t") == 2))

    def test_every_real_file_section_hashes_and_matches_its_manifest_row(self):
        n = 0
        for path, (digest, body) in self.fetch["files"].items():
            self.assertEqual(hashlib.sha256(body).hexdigest(), digest, path)
            rel = path[len(FM_PW) + 1:]
            self.assertEqual(self.fetch["manifest"].get(rel), (digest, len(body)), rel)
            n += 1
        self.assertEqual(n, sum(1 for x in self.raw.split(b"\n") if x.startswith(b"== FILE ")))

    def test_real_m7g_and_m7b_fail_only_r_code_on_ens_capture(self):
        for a, d in (("ms_genie_mec", "m7g"), ("ms_closure_nuwro", "m7b")):
            rep = cv.Report()
            cv.check_attempt(rep, self.fetch, self.repo, a, cv.VALIDATIONS[a], pw=FM_PW, attempt_dir=d)
            fails = [x for x in rep.lines if x.startswith("FAIL")]
            self.assertEqual(len(fails), 1, rep.lines)
            self.assertTrue(fails[0].startswith(f"FAIL R-CODE {a} : code_sha256 differs from the checkout at "
                                                "['ens_capture.py']"), fails)
            for c in ("R-MANIFEST", "R-RUNFILE", "R-RUN", "R-ARGV", "R-PRODUCT"):
                self.assertTrue(any(x.startswith(f"PASS {c} {a}") for x in rep.lines), (c, rep.lines))


class RealRepo(unittest.TestCase):
    def test_the_six_frozen_files_and_the_table(self):
        repo = cv.load_repo(REPO)
        self.assertEqual(sorted(repo["rows"]), sorted(["ms_tune_v1", "ms_genie_mec", "ms_nuwro", "ms_gibuu",
                                                       "ms_closure_tune_v1", "ms_closure_nuwro"]))
        self.assertEqual({a: repo["rows"][a]["role"] for a in cv.VALIDATIONS}, cv.VALIDATIONS)
        for a, row in repo["rows"].items():
            self.assertEqual(repo["saved"].get(row["product"]), row["ref"], a)
            self.assertIn(cv.CLASS, repo["classes"][row["product"]], a)


if __name__ == "__main__":
    unittest.main(verbosity=2)
