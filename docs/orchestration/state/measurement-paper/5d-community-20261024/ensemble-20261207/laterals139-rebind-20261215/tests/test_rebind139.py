#!/usr/bin/env python3
"""laterals139 stage 1 (laterals139-rebind-20261215): the table generator, the driver, the scripts and the pins.

    python3 -B -m unittest discover -s <this dir> -p 'test_*.py'

- Table: the committed table regenerates byte for byte at its commit; every refusal of make_rebind_table fires on a
  planted record (a receipt is overlaid on `git show`, never edited in the repo).
- Driver: rebind_139.py runs U-B's REAL rebind tool on synthetic binding-2 outputs (thirteen endpoints): PASS writes the
  thirteen rebound backgrounds, SHA256SUMS and run.json LAST; each refusal leaves no run.json. Two independent runs give
  the same arrays and the same meta (the U-B form: only the zip member timestamps can differ), and the arrays are the
  input background's, bit for bit.
- Scripts: connect_rebind.sh differs from arrays-a's connect_arrays_a.sh exactly by the committed diff; the login
  carries login_verify.sh's ranges verbatim and arrays-a's SB line verbatim; the job script accepts QOS debug and
  gpu_debug and nothing else; the fetch prints the records and lists each npz by digest only.
- Pins: fill_rebind_pins --check is OK; binding-u1's closed U-A/U-B/U-C files are byte-identical (u1-pins.sha256).
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
ENS = PKG.parent
#: the table tests read committed history (git show); a mutant copy has none, so its runner names the real checkout
HIST = Path(os.environ.get("REBIND139_HISTORY_REPO", REPO))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mt = load("make_rebind_table", PKG / "make_rebind_table.py")
rb = load("rebind_139", PKG / "rebind_139.py")
TABLE = PKG / "tables" / "rebind139.json"
T = json.loads(TABLE.read_text())
COMMIT = T["commit"]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Overlay:
    """make_rebind_table reads every record through mpt.show; an overlay replaces chosen paths' bytes."""

    def __init__(self, **files):
        self.files = files
        self.real = mt.mpt.show

    def __call__(self, repo, commit, path, binary=False):
        if path in self.files:
            b = self.files[path]
            b = b if isinstance(b, bytes) else b.encode()
            return b if binary else b.decode()
        return self.real(repo, commit, path, binary=binary)


def real(path, binary=False):
    return mt.mpt.show(HIST, COMMIT, path, binary=binary)


class Table(unittest.TestCase):
    def test_the_table_regenerates_byte_for_byte_at_its_commit(self):
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            mt.main(["--repo", str(HIST), "--commit", COMMIT, "--out", d])
            self.assertEqual((Path(d) / "rebind139.json").read_bytes(), TABLE.read_bytes())

    def test_the_table_names_thirteen_endpoints_with_the_135_dumps_as_sources(self):
        exp = mt.latunf_expect(HIST, COMMIT)
        self.assertEqual([r["endpoint"] for r in T["endpoints"]], list(mt.ENDPOINTS))
        self.assertEqual(list(mt.ENDPOINTS), list(rb.ENDPOINTS))
        self.assertEqual(len(T["endpoints"]), 13)
        for r in T["endpoints"][:10]:
            self.assertEqual(r["source_sha256"], exp[r["endpoint"]])
        for r in T["endpoints"][10:]:                                       # the periods: the 135 class's check_<P>.json
            files = json.loads(real(f"{mt.CT5B_INPUTS}/check_{r['endpoint']}.json"))["files"]
            self.assertEqual(files["lat_npz"][1], r["source_sha256"])
            self.assertEqual(files["lat_bkg"], [r["bkg"]["path"], r["bkg"]["sha256"]])
            self.assertTrue(r["patched"]["path"].endswith(f"/b5_{r['endpoint']}_v2.npz"))
        self.assertEqual(T["tool"]["sha256"], sha((REPO / mt.TOOL).read_bytes()))

    def refuses(self, needle, **files):
        with mock.patch.object(mt.mpt, "show", Overlay(**files)):
            with self.assertRaises(mt.Refused) as cm:
                mt.build(HIST, COMMIT)
        self.assertIn(needle, str(cm.exception))

    def steps_path(self, E):
        return f"{mt.JOBS[E][0]}/out/{E}/out/steps.json"

    def planted_steps(self, E, edit):
        rows = json.loads(real(self.steps_path(E)))
        edit({r["step"]: r for r in rows})
        raw = json.dumps(rows).encode()
        return raw, mock.patch.dict(mt.STEPS_SHA, {E: sha(raw)})

    def test_a_changed_steps_record_refuses_by_its_pin(self):
        raw = real(self.steps_path("BeamAngleY_0"), binary=True) + b" "
        self.refuses("not the pinned", **{self.steps_path("BeamAngleY_0"): raw})

    def test_a_consumed_copy_that_was_not_read_back_refuses(self):
        raw, pin = self.planted_steps("BeamAngleY_1", lambda s: s["consume-bkg-BeamAngleY_1"].update(readback_sha256="0" * 64))
        with pin:
            self.refuses("consume-bkg is not a read-back copy", **{self.steps_path("BeamAngleY_1"): raw})

    def test_a_consumed_dump_from_another_path_refuses(self):
        raw, pin = self.planted_steps("MuonResolution_0", lambda s: s["consume-npz-MuonResolution_0"].update(
            source="/pscratch/sd/j/josephrb/elsewhere/lat_MuonResolution_0.npz"))
        with pin:
            self.refuses("consume-npz is not a read-back copy", **{self.steps_path("MuonResolution_0"): raw})

    def test_a_failed_cnull_refuses(self):
        raw, pin = self.planted_steps("BeamAngleX_0", lambda s: s["cnull-BeamAngleX_0"].update(expect="1" * 64))
        with pin:
            self.refuses("C-NULL does not pass", **{self.steps_path("BeamAngleX_0"): raw})

    def test_a_patch_that_did_not_exit_0_refuses(self):
        raw, pin = self.planted_steps("Muon_Energy_MINERvA_0", lambda s: s["patch-Muon_Energy_MINERvA_0"].update(rc=1))
        with pin:
            self.refuses("patch step is not rc 0", **{self.steps_path("Muon_Energy_MINERvA_0"): raw})

    def test_a_failed_cexact_on_a_non_minos_band_refuses(self):
        raw, pin = self.planted_steps("Muon_Energy_MINERvA_1", lambda s: s["cexact-Muon_Energy_MINERvA_1"].update(rc=3))
        with pin:
            self.refuses("cexact-Muon_Energy_MINERvA_1 step is not rc 0", **{self.steps_path("Muon_Energy_MINERvA_1"): raw})

    def test_a_minos_band_whose_cexact_is_not_the_recorded_differ_refuses(self):
        raw, pin = self.planted_steps("Muon_Energy_MINOS_1", lambda s: s["cexact-Muon_Energy_MINOS_1"].update(rc=0))
        with pin:
            self.refuses("not the recorded DIFFER", **{self.steps_path("Muon_Energy_MINOS_1"): raw})

    def test_a_135_task_line_with_another_dump_refuses(self):
        s0 = T["endpoints"][0]["source_sha256"]
        self.assertEqual(real(mt.LATUNF).count(s0), 1)
        text = real(mt.LATUNF).replace(s0, "2" * 64)
        self.refuses("is not the 135 task line's", **{mt.LATUNF: text})

    def test_a_minos_band_withheld_again_refuses(self):
        text = real(mt.LEDGER) + "Muon_Energy_MINOS_0  WITHHELD  " + "3" * 64 + "  planted\n"
        self.refuses("not RELEASED", **{mt.LEDGER: text})

    def test_a_release_pins_check_at_another_digest_refuses(self):
        p = f"{mt.RELEASE}/out/Muon_Energy_MINOS_1/out/pins-check.json"
        d = json.loads(real(p))
        d = {k: "4" * 64 for k in d}
        self.refuses("pins-check is not exactly", **{p: json.dumps(d)})

    def test_a_release_pins_check_of_another_file_refuses(self):
        p = f"{mt.RERUN}/out/Muon_Energy_MINOS_0/out/pins-check.json"
        d = {k.replace("eav139-b2-prod", "eav139-b2-elsewhere"): v for k, v in json.loads(real(p)).items()}
        self.refuses("pins-check is not exactly", **{p: json.dumps(d)})

    def test_a_prod_band_without_its_result_ok_line_refuses(self):
        p = f"{mt.PROD}/out/driver-config-prod-BeamAngleY_0.log"
        text = "\n".join(l for l in real(p).splitlines() if not l.startswith("RESULT ok"))
        self.refuses("no RESULT ok line", **{p: text})

    def test_a_prod_log_whose_one_result_line_is_not_ok_refuses(self):
        """one RESULT line that is not `RESULT ok verify-<E>` (mutant MT-result-ok): only the prefix check refuses"""
        p = f"{mt.PROD}/out/driver-config-prod-BeamAngleY_0.log"
        text = real(p).replace("RESULT ok verify-BeamAngleY_0 ", "RESULT fail verify-BeamAngleY_0 ")
        self.assertNotEqual(text, real(p))
        self.refuses("no RESULT ok line", **{p: text})

    def test_a_prod_log_with_a_second_result_line_refuses(self):
        p = f"{mt.PROD}/out/driver-config-prod-MuonResolution_0.log"
        self.refuses("more than one RESULT line", **{p: real(p) + "RESULT fail verify-MuonResolution_0 planted\n"})

    def test_a_135_task_line_with_the_equals_spelling_refuses(self):
        lines = real(mt.LATUNF).split("\n")
        lines[3] = lines[3] + " --expect-npz-sha256=" + "9" * 64
        self.refuses("spells --expect-npz-sha256 with '='", **{mt.LATUNF: "\n".join(lines)})

    def test_pilot_2_accounting_with_a_second_row_refuses(self):
        p = f"{mt.PILOT2}/sacct-job.txt"
        self.refuses("pilot 2's job is not", **{p: real(p).strip() + "\n" + real(p).strip() + "\n"})

    def test_pilot_2_not_completed_refuses(self):
        p = f"{mt.PILOT2}/sacct-job.txt"
        self.refuses("pilot 2's job is not", **{p: real(p).replace("COMPLETED", "FAILED", 1)})

    def test_a_sums_row_that_is_not_the_consumed_background_refuses(self):
        p = f"{mt.PROD}/out/MuonResolution_1/out/SHA256SUMS"
        rows = [("5" * 64 + l[64:]) if l.endswith("lat_MuonResolution_1_bkg.npz") else l for l in real(p).splitlines()]
        self.refuses("does not hold the consumed dump and background", **{p: "\n".join(rows) + "\n"})

    def test_a_different_rebind_tool_blob_refuses(self):
        self.refuses("not U-B's", **{mt.TOOL: real(mt.TOOL) + "\n# planted\n"})

    def test_a_ub_config_that_records_another_tool_digest_refuses(self):
        cfg = mt.UB_CONFIGS[3]
        self.refuses("does not name", **{cfg: real(cfg).replace(mt.TOOL_SHA, "6" * 64)})

    def test_an_input_under_a_protected_path_refuses(self):
        roots = mt.mpt.fence(HIST, COMMIT) + ["/pscratch/sd/j/josephrb/eav139-b2-pilot2"]
        with mock.patch.object(mt.mpt, "fence", lambda repo, commit: roots):
            with self.assertRaises(mt.Refused) as cm:
                mt.build(HIST, COMMIT)
        self.assertIn("protected path", str(cm.exception))

    def test_main_refuses_an_existing_table_and_a_short_commit(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "rebind139.json").write_text("x")
            with self.assertRaises(SystemExit) as cm:
                mt.main(["--repo", str(HIST), "--commit", COMMIT, "--out", d])
            self.assertIn("exists", str(cm.exception))
            with self.assertRaises(SystemExit) as cm:
                mt.main(["--repo", str(HIST), "--commit", COMMIT[:12], "--out", d])
            self.assertIn("40-hex", str(cm.exception))


# --------------------------------------------------------------------------------------------- the driver
def savez(path: Path, **arrays):
    with open(path, "wb") as f:
        np.savez_compressed(f, **arrays)


class Periods(unittest.TestCase):
    """The three run-period rows (option A, 2026-12-16): each pin refuses when its record says otherwise. Every test
    here plants a fault in a record the 10-endpoint generator never read, so each fails before the change."""

    def refuses(self, needle, pins=None, **files):
        with mock.patch.object(mt.mpt, "show", Overlay(**files)), mock.patch.multiple(mt, **(pins or {"UB_STEPS0_SHA": mt.UB_STEPS0_SHA})):
            with self.assertRaises(mt.Refused) as cm:
                mt.build(HIST, COMMIT)
        self.assertIn(needle, str(cm.exception))

    def planted_steps0(self, edit):
        rows = json.loads(real(mt.UB_STEPS0))
        edit(rows)
        raw = json.dumps(rows).encode()
        return {mt.UB_STEPS0: raw}, {"UB_STEPS0_SHA": sha(raw)}

    def verify_row(self, rows, path):
        return [r for r in rows if r.get("kind") == "verify" and r.get("path") == path][0]

    def test_the_period_rows_pin_exactly_u_b_lane_0s_verified_digests(self):
        rows = json.loads(real(mt.UB_STEPS0))
        for r in T["endpoints"][10:]:
            P = r["endpoint"]
            self.assertEqual((r["receipt"], r["steps_sha256"]), (mt.UB_STEPS0, mt.UB_STEPS0_SHA))
            for path, got in ((f"{mt.CT5B_DUMPS}/lat_{P}.npz", r["source_sha256"]),
                              (r["bkg"]["path"], r["bkg"]["sha256"]), (r["patched"]["path"], r["patched"]["sha256"])):
                v = self.verify_row(rows, path)
                self.assertEqual((v["sha256"], v["expect"]), (got, got), path)
        self.assertEqual(sha(real(mt.UB_STEPS0, binary=True)), mt.UB_STEPS0_SHA)

    def test_the_readme_cites_the_period_pins_at_their_lines(self):
        """Each file:line the README's period table cites holds what it says, at the table's commit."""
        steps = real(mt.UB_STEPS0).splitlines()
        cfg = real(mt.UB_CONFIG0).splitlines()
        readme = (PKG / "README.md").read_text()
        cites = {"steps": [(28, "b5_PA_v2.npz"), (50, "b5_PB_v2.npz"), (72, "b5_PC_v2.npz"), (138, "lat_PA.npz"),
                           (160, "lat_PB.npz"), (182, "lat_PC.npz"), (149, "lat_PA_bkg.npz"), (171, "lat_PB_bkg.npz"),
                           (193, "lat_PC_bkg.npz"), (410, "rerun-check_PA"), (422, "rerun-check_PB"), (434, "rerun-check_PC")],
                 "cfg": [(479, "rerun-check_PA"), (574, "rerun-check_PB"), (669, "rerun-check_PC")]}
        for n, what in cites["steps"]:
            self.assertIn(f'"{what}"' if what.startswith("rerun") else f'/{what}"', steps[n - 1], (n, what))
        for n, what in cites["cfg"]:
            self.assertIn(f'"name": "{what}"', cfg[n - 1], (n, what))
        for P, (a, b) in zip(mt.PERIODS, ((26, 30), (23, 27), (23, 27))):
            ct = real(f"{mt.CT5B_INPUTS}/check_{P}.json").splitlines()
            self.assertIn(f"/lat_{P}.npz\"", ct[a - 1])
            self.assertIn(f"/lat_{P}_bkg.npz\"", ct[b - 1])
            self.assertIn(f"check_{P}.json:{a},{b}", readme)
        for row in ("path lines 28, 50, 72", "lines 138, 160, 182", "lines 149, 171, 193", "(lines 410, 422, 434)",
                    "lines 479, 574, 669", "`a2122326"):
            self.assertIn(row, readme)
        self.assertTrue(mt.UB_STEPS0_SHA.startswith("a2122326"))
        for n, P in ((39, "PA"), (61, "PB"), (83, "PC")):
            self.assertIn(f'/b5_{P}_v2.npz.eavail139.json"', steps[n - 1])
        for n, P in ((415, "PA"), (427, "PB"), (439, "PC")):
            self.assertIn(f'/check_{P}/check_{P}.json": "', steps[n - 1])
        for n in (493, 588, 683):
            self.assertIn(f'"tool": "{mt.UB_CHECK_TOOL}"', cfg[n - 1])
        self.assertIn('"rerun-unfold_ALL"', steps[469 - 1])
        self.assertIn('/5b_ALL_b-_j-.npz": "1065176a', steps[474 - 1])
        u1 = (PKG / "u1-pins.sha256").read_text().splitlines()
        self.assertEqual(u1[10 - 1], f"{mt.UB_CONFIG0_SHA}  {mt.UB_CONFIG0}")
        remote = real(f"{mt.UB}/receipts/submit-20261212-ub/remote-sha.txt").splitlines()
        self.assertEqual(remote[6 - 1], f"{mt.UB_CONFIG0_SHA}  {mt.UB_CONFIG0}")
        self.assertEqual(sha(real(mt.UB_CONFIG0, binary=True)), mt.UB_CONFIG0_SHA)
        md = real("docs/orchestration/state/v2-20261130/eavail139/binding-u1/EAVAIL139-BINDING-U1.md").splitlines()
        self.assertEqual(md[94 - 1], "## 4. U-B (built after P's fetch)")
        self.assertIn("re-paired", md[96 - 1])
        self.assertIn("names the ORIGINAL dump", md[97 - 1])
        for row in ("path lines 39, 61, 83", "lines 415, 427, 439", "lines 493, 588, 683", "`u1-pins.sha256:10`", "remote-sha.txt:6`",
                    "steps.json:469–474", "§4, lines 96–97", "14 verified"):
            self.assertIn(row, readme)

    def test_a_changed_lane_0_steps_record_refuses_by_its_pin(self):
        self.refuses("not the pinned", **{mt.UB_STEPS0: real(mt.UB_STEPS0, binary=True) + b" "})

    def test_each_periods_patched_npz_off_its_expectation_refuses(self):
        for P in mt.PERIODS:
            with self.subTest(P=P):
                files, pins = self.planted_steps0(lambda rows: self.verify_row(rows, f"{mt.B5_OUT}/b5_{P}_v2.npz").update(
                    sha256="5" * 64))
                self.refuses(f"b5_{P}_v2.npz 1 time(s), or not at its expectation", pins, **files)

    def test_each_periods_background_off_its_expectation_refuses(self):
        for P in mt.PERIODS:
            with self.subTest(P=P):
                files, pins = self.planted_steps0(lambda rows: self.verify_row(rows, f"{mt.CT5B_DUMPS}/lat_{P}_bkg.npz").update(
                    expect="6" * 64))
                self.refuses(f"lat_{P}_bkg.npz 1 time(s), or not at its expectation", pins, **files)

    def test_each_periods_135_dump_verified_twice_refuses(self):
        for P in mt.PERIODS:
            with self.subTest(P=P):
                def dup(rows, P=P):
                    v = dict(self.verify_row(rows, f"{mt.CT5B_DUMPS}/lat_{P}.npz"), step=f"verify-dup-{P}")
                    rows.append(v)
                files, pins = self.planted_steps0(dup)
                self.refuses(f"lat_{P}.npz 2 time(s)", pins, **files)

    def test_each_periods_check_v2_not_rc_0_refuses(self):
        for P in mt.PERIODS:
            with self.subTest(P=P):
                files, pins = self.planted_steps0(lambda rows: [r for r in rows if r["step"] == f"rerun-check_{P}"][0].update(rc=1))
                self.refuses(f"rerun-check_{P} is not one rc-0 rerun", pins, **files)

    def test_each_periods_check_v2_given_another_input_refuses(self):
        for P, flag in zip(mt.PERIODS, ("--patched", "--source-sha256", "--lat-bkg-sha256")):
            with self.subTest(P=P, flag=flag):
                cfg = json.loads(real(mt.UB_CONFIG0))
                st = [s for s in cfg["steps"] if s.get("name") == f"rerun-check_{P}"][0]
                i = st["argv"].index(flag)
                st["argv"][i + 1] = "/pscratch/sd/j/josephrb/elsewhere/x.npz" if flag == "--patched" else "8" * 64
                self.refuses(f"rerun-check_{P} was not given period {P}, these inputs", {"UB_CONFIG0_SHA": sha(json.dumps(cfg).encode())},
                             **{mt.UB_CONFIG0: json.dumps(cfg)})

    def test_each_periods_135_receipt_with_another_background_refuses(self):
        for P in mt.PERIODS:
            with self.subTest(P=P):
                p = f"{mt.CT5B_INPUTS}/check_{P}.json"
                d = json.loads(real(p))
                d["files"]["lat_bkg"][1] = "9" * 64
                self.refuses(f"check_{P}.json does not hold lat_{P}.npz", **{p: json.dumps(d)})

    def test_a_135_receipt_of_another_period_refuses(self):
        p = f"{mt.CT5B_INPUTS}/check_PB.json"
        d = json.loads(real(p))
        d["period"] = "PC"
        self.refuses("check_PB.json does not hold", **{p: json.dumps(d)})

    def test_a_period_input_under_a_protected_path_refuses(self):
        real_fence = mt.mpt.fence
        for P, path in (("PA", f"{mt.B5_OUT}/b5_PA_v2.npz"), ("PC", f"{mt.CT5B_DUMPS}/lat_PC_bkg.npz")):
            with self.subTest(P=P), mock.patch.object(mt.mpt, "fence", lambda r, c, p=path: list(real_fence(r, c)) + [p]):
                with self.assertRaises(mt.Refused) as cm:
                    mt.build(HIST, COMMIT)
                self.assertIn(f"{P}: {path} lies under a cov2d protected path", str(cm.exception))

    def test_a_u_b_fetch_that_is_not_a_pass_refuses(self):
        F = mt.UB_FETCH
        job = real(f"{F}/sacct-job.txt")
        for needle, files in (
                ("rc.txt is not 0", {f"{F}/rc.txt": "1\n"}),
                ("COMPLETED 0:0", {f"{F}/sacct-job.txt": job.replace("COMPLETED|0:0", "FAILED|1:0")}),
                ("COMPLETED 0:0", {f"{F}/sacct-job.txt": job + job}),
                ("STOP-LINES.txt is not empty", {f"{F}/STOP-LINES.txt": "STOP x\n"}),
                ("evidence is not exactly EVIDENCE OK", {f"{F}/evidence-lane0.txt": "EVIDENCE FAIL\n"}),
                ("SHA256SUMS check is not OK", {f"{F}/sums-check-lane0.txt": "SUMS FAIL\n"}),
                ("SHA256SUMS check is not OK on all 14", {f"{F}/sums-check-lane0.txt": "SUMS OK (0 verified)\n"}),
                ("SHA256SUMS check is not OK on all 14", {f"{F}/sums-check-lane0.txt": "SUMS OK (13 verified)\n"})):
            with self.subTest(needle=needle):
                self.refuses(needle, **files)


    # ----- read 2 (d64169ba): the whole check_v2 chain, the patch receipt, strict shapes
    def plant(self, P, steps_edit=None, cfg_edit=None, prc_edit=None, chk_edit=None, ct_edit=None):
        """A self-consistent re-serialisation of P's records (P rev 3 receipt -> U-B verify row, config and check_P.json
        -> steps.json's logged digest), with one edit applied; pins follow. With no edit it builds (test below)."""
        prc_path = f"{mt.B5_OUT}/b5_{P}_v2.npz.eavail139.json"
        out_json = f"{mt.UB_OUT0}/check_{P}/check_{P}.json"
        p3 = f"{mt.P3_OUT}/b5_{P}_v2.npz.eavail139.json"
        chk_p = f"{mt.UB_FETCH}/out/lane0/out/check_{P}/check_{P}.json"
        ct_p = f"{mt.CT5B_INPUTS}/check_{P}.json"
        rec = json.loads(real(p3))
        (prc_edit or (lambda d: None))(rec)
        rec_raw = json.dumps(rec).encode()
        chk = json.loads(real(chk_p))
        chk["eavail139"]["patch_receipt"][1] = sha(rec_raw)
        (chk_edit or (lambda d: None))(chk)
        chk_raw = json.dumps(chk).encode()
        rows = json.loads(real(mt.UB_STEPS0))
        self.verify_row(rows, prc_path).update(sha256=sha(rec_raw), expect=sha(rec_raw))
        [r for r in rows if r["step"] == f"rerun-check_{P}"][0]["outputs"][out_json] = sha(chk_raw)
        (steps_edit or (lambda d: None))(rows)
        steps_raw = json.dumps(rows).encode()
        cfg = json.loads(real(mt.UB_CONFIG0))
        st = [s for s in cfg["steps"] if s.get("name") == f"rerun-check_{P}"][0]
        st["argv"][st["argv"].index("--patch-receipt-sha256") + 1] = sha(rec_raw)
        (cfg_edit or (lambda d: None))(st)
        cfg_raw = json.dumps(cfg).encode()
        ct = json.loads(real(ct_p))
        (ct_edit or (lambda d: None))(ct)
        files = {p3: rec_raw, chk_p: chk_raw, mt.UB_STEPS0: steps_raw, mt.UB_CONFIG0: cfg_raw, ct_p: json.dumps(ct)}
        return files, {"UB_STEPS0_SHA": sha(steps_raw), "UB_CONFIG0_SHA": sha(cfg_raw)}

    def test_the_consistent_plant_builds_so_each_refusal_below_is_its_edits(self):
        for P in mt.PERIODS:
            files, pins = self.plant(P)
            with mock.patch.object(mt.mpt, "show", Overlay(**files)), mock.patch.multiple(mt, **pins):
                t = mt.build(HIST, COMMIT)
            self.assertEqual(t["endpoints"][:10], T["endpoints"][:10])
            for got, want in zip(t["endpoints"][10:], T["endpoints"][10:]):
                self.assertEqual(dict(got, steps_sha256=pins["UB_STEPS0_SHA"]), dict(want, steps_sha256=pins["UB_STEPS0_SHA"]))

    def test_a_config_that_is_not_the_submitted_bytes_refuses(self):
        self.refuses("not the submitted", **{mt.UB_CONFIG0: real(mt.UB_CONFIG0, binary=True) + b" "})

    def test_a_check_step_running_another_tool_or_not_a_rerun_refuses(self):
        for k, v in (("tool", mt.UB_CHECK_TOOL.replace("fd_ct_check_v2", "fd_ct_check_v1")), ("kind", "verify")):
            with self.subTest(k=k):
                files, pins = self.plant("PB", cfg_edit=lambda st: st.update({k: v}))
                self.refuses("has no one rerun-check_PB step running", pins, **files)

    def test_a_check_step_given_another_period_out_or_receipt_refuses(self):
        def setarg(flag, val):
            def f(st):
                st["argv"][st["argv"].index(flag) + 1] = val
            return f
        cases = [("--period", "PB"), ("--out", "/pscratch/sd/j/josephrb/elsewhere/check_PA.json"),
                 ("--source", "/pscratch/sd/j/josephrb/elsewhere/lat_PA.npz"),
                 ("--lat-bkg", "/pscratch/sd/j/josephrb/elsewhere/lat_PA_bkg.npz"), ("--patch-receipt-sha256", "7" * 64)]
        for flag, val in cases:
            with self.subTest(flag=flag):
                files, pins = self.plant("PA", cfg_edit=setarg(flag, val))
                self.refuses("rerun-check_PA was not given period PA", pins, **files)
        for name, edit in (("sha_flags", lambda st: st["sha_flags"].update({"--patch-receipt-sha256": "--patched"})),
                           ("input_files", lambda st: st["input_files"].pop(0))):
            with self.subTest(name=name):
                files, pins = self.plant("PA", cfg_edit=edit)
                self.refuses("rerun-check_PA was not given period PA", pins, **files)

    def test_a_check_argv_that_is_not_complete_unique_pairs_refuses(self):
        for name, extra, needle in (("bare", ["--bare"], "not a list of --flag value pairs"),
                                    ("eq", ["--period=PA", "x"], "malformed or repeated flag at '--period=PA'"),
                                    ("dup", ["--patched", "/pscratch/sd/j/josephrb/x.npz"], "malformed or repeated flag at '--patched'"),
                                    ("flagval", ["--a", "--b"], "malformed or repeated flag at '--a'"),
                                    ("noflag", ["period", "PA"], "malformed or repeated flag at 'period'")):
            with self.subTest(name=name):
                files, pins = self.plant("PC", cfg_edit=lambda st: st["argv"].extend(extra))
                self.refuses(needle, pins, **files)
        files, pins = self.plant("PC", cfg_edit=lambda st: st.update(argv=["--period", 7]))
        self.refuses("not a list of --flag value pairs", pins, **files)

    def test_a_patch_receipt_off_its_verified_bytes_refuses(self):
        p3 = f"{mt.P3_OUT}/b5_PA_v2.npz.eavail139.json"
        self.refuses("patch receipt is not the verified", **{p3: real(p3, binary=True) + b" "})

    def test_a_patch_receipt_for_another_output_or_source_or_failing_c_null_refuses(self):
        for name, edit in (("out", lambda d: d.update(out=d["out"].replace("b5_PB", "b5_PC"))),
                           ("out_sha256", lambda d: d.update(out_sha256="4" * 64)),
                           ("source", lambda d: d.update(source=d["source"] + ".x")),
                           ("source_sha256", lambda d: d.update(source_sha256="4" * 64)),
                           ("c_null", lambda d: d["attempts"].append({"c_null": "fail"})),
                           ("empty", lambda d: d.update(attempts=[])),
                           ("notlist", lambda d: d.update(attempts={"c_null": "pass"}))):
            with self.subTest(name=name):
                files, pins = self.plant("PB", prc_edit=edit)
                self.refuses("PB: P rev 3's patch receipt is not the verified", pins, **files)

    def test_a_check_step_not_logging_its_output_or_with_a_false_rc_refuses(self):
        out_json = f"{mt.UB_OUT0}/check_PA/check_PA.json"
        step = lambda rows: [r for r in rows if r["step"] == "rerun-check_PA"][0]
        for name, edit in (("missing", lambda rows: step(rows)["outputs"].pop(out_json)),
                           ("notdict", lambda rows: step(rows).update(outputs=[])),
                           ("rcfalse", lambda rows: step(rows).update(rc=False)),
                           ("notrerun", lambda rows: step(rows).update(kind="verify"))):
            with self.subTest(name=name):
                files, pins = self.plant("PA", steps_edit=edit)
                self.refuses("rerun-check_PA is not one rc-0 rerun", pins, **files)

    def test_a_check_output_off_its_logged_digest_refuses(self):
        files, pins = self.plant("PC")
        chk_p = f"{mt.UB_FETCH}/out/lane0/out/check_PC/check_PC.json"
        files[chk_p] = files[chk_p] + b" "
        self.refuses("check_PC.json is not the logged C-NULL pass", pins, **files)

    def test_a_check_output_that_is_not_the_c_null_pass_on_these_inputs_refuses(self):
        def ev(k, v):
            return lambda d: d["eavail139"].update({k: v})
        def fl(k, i, v):
            return lambda d: d["files"][k].__setitem__(i, v)
        for name, edit in (("period", lambda d: d.update(period="PA")),
                           ("receipt", ev("patch_receipt", ["/pscratch/sd/j/josephrb/x.json", "3" * 64])),
                           ("source", ev("source", ["/pscratch/sd/j/josephrb/x.npz", "3" * 64])),
                           ("c_null", lambda d: d["eavail139"]["attempts"].append({"c_null": "fail"})),
                           ("empty", ev("attempts", [])),
                           ("notlist", ev("attempts", None)),
                           ("lat_npz", fl("lat_npz", 1, "3" * 64)),
                           ("lat_bkg", fl("lat_bkg", 1, "3" * 64)),
                           ("files", lambda d: d.update(files=[])),
                           ("eav", lambda d: d.update(eavail139=[]))):
            with self.subTest(name=name):
                files, pins = self.plant("PB", chk_edit=edit)
                self.refuses("check_PB.json is not the logged C-NULL pass", pins, **files)

    def test_a_135_receipt_with_another_dump_only_refuses(self):
        files, pins = self.plant("PC", ct_edit=lambda d: d["files"]["lat_npz"].__setitem__(1, "2" * 64))
        self.refuses("check_PC.json does not hold lat_PC.npz", pins, **files)

    def test_a_135_receipt_or_check_output_that_is_not_a_json_object_refuses(self):
        p = f"{mt.CT5B_INPUTS}/check_PA.json"
        self.refuses("the 135 receipt check_PA.json is not a JSON object", **{p: "[1]"})
        self.refuses("the 135 receipt check_PA.json is not JSON", **{p: "{"})
        files, pins = self.plant("PA")
        files[f"{mt.P3_OUT}/b5_PA_v2.npz.eavail139.json"] = b"[]"
        self.refuses("patch receipt is not a JSON object", pins, **files)

    def test_a_verify_digest_that_is_not_a_hex_string_refuses(self):
        n = int("1" * 64)
        files, pins = self.planted_steps0(lambda rows: self.verify_row(rows, f"{mt.CT5B_DUMPS}/lat_PA.npz").update(
            sha256=n, expect=n))
        self.refuses("lat_PA.npz 1 time(s), or not at its expectation", pins, **files)

    def test_a_repeated_step_name_refuses_even_with_distinct_paths(self):
        def dup(rows):
            v = dict(self.verify_row(rows, f"{mt.CT5B_DUMPS}/lat_PB.npz"))
            v["path"] = f"{mt.CT5B_DUMPS}/lat_PB_other.npz"
            rows.append(v)
        files, pins = self.planted_steps0(dup)
        self.refuses("repeats a step", pins, **files)


class Rig:
    """A fake wrapper (the real tool and fence at their repo paths) and thirteen synthetic outputs under a fake
    pscratch prefix; a table for them, written beside."""

    def __init__(self, base: Path):
        self.base = base
        self.ps = base / "ps" / "sd" / "j" / "josephrb"
        self.wrapper = base / "wrapper"
        for rel in (rb.TOOL, rb.FENCE):
            (self.wrapper / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, self.wrapper / rel)
        rows, rng = [], np.random.default_rng(7)
        for i, E in enumerate(rb.ENDPOINTS):
            d = self.ps / "eav139-b2-prod" / E / "out"
            d.mkdir(parents=True)
            src = d / f"lat_{E}.npz"
            savez(src, MCreco=rng.random((5, 3)).astype(np.float32))
            s0 = sha(src.read_bytes())
            v2 = d / rb.patched_name(E)
            savez(v2, MCreco=rng.random((5, 3)).astype(np.float32), eavail139_source_sha256=np.str_(s0))
            bkg = d / f"lat_{E}_bkg.npz"
            meta = {"npz_sha256": s0, "endpoint": E, "path": str(src)}
            savez(bkg, bkg_reco=rng.random((4, 3)), bkg_w=rng.random(4), bkg_nd=np.zeros((2, 2, 2)),
                  meta=np.str_(json.dumps(meta)))
            rows.append({"endpoint": E, "receipt": "r", "steps_sha256": "0" * 64, "source_sha256": s0,
                         "bkg": {"path": str(bkg), "sha256": sha(bkg.read_bytes())},
                         "patched": {"path": str(v2), "sha256": sha(v2.read_bytes())},
                         "out": f"{E}/lat_{E}_bkg.npz"})
        self.table = {"schema": rb.SCHEMA, "commit": "c" * 40,
                      "tool": {"path": rb.TOOL, "sha256": rb.TOOL_SHA, "ub_configs": []},
                      "fence": {"path": rb.FENCE, "sha256": rb.FENCE_SHA}, "endpoints": rows}
        # the driver holds the admitted period rows exactly; the rig's synthetic ones stand in for them
        self.period_rows = {r["endpoint"]: json.loads(json.dumps(r)) for r in rows if r["endpoint"] in rb.PERIODS}
        self.write_table()

    def write_table(self):
        raw = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        p = self.base / "rebind139.json"
        p.write_bytes(raw)
        self.spec = f"{p}:{sha(raw)}"

    def main(self, mode, root):
        out = io.StringIO()
        with mock.patch.object(rb, "PS", str(self.ps) + "/"), mock.patch.object(rb, "PERIOD_ROWS", self.period_rows), \
                redirect_stdout(out):
            rc = rb.main(["--pass", mode, "--wrapper", str(self.wrapper), "--table", self.spec, "--root", str(root),
                          "--head", "d" * 40])
        return rc, out.getvalue()


class Driver(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="rb139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.rig = Rig(self.d)
        self.root = self.d / "pw" / "out"
        (self.d / "pw").mkdir()

    def test_preflight_passes_and_writes_nothing(self):
        rc, out = self.rig.main("preflight", self.root)
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.root.exists())

    def test_run_rebinds_thirteen_backgrounds_with_the_arrays_unchanged_and_writes_run_json_last(self):
        self.assertEqual(rb.ENDPOINTS[10:], ("PA", "PB", "PC"))
        self.assertEqual(len(self.rig.table["endpoints"]), 13)
        self.assertTrue(self.rig.table["endpoints"][10]["patched"]["path"].endswith("/b5_PA_v2.npz"))
        rc, out = self.rig.main("run", self.root)
        self.assertEqual(rc, 0, out)
        run = json.loads((self.root / "run.json").read_text())
        self.assertEqual(run["verdict"], "PASS")
        self.assertFalse((self.root / "run.json.partial").exists())          # published by link, the partial gone
        self.assertEqual(set(run["versions"]), {"python", "numpy", "zlib"})
        self.assertEqual(run["versions"]["numpy"], np.__version__)
        self.assertEqual(run["sums_sha256"], sha((self.root / "SHA256SUMS").read_bytes()))
        sums = dict(reversed(l.split("  ")) for l in (self.root / "SHA256SUMS").read_text().splitlines())
        self.assertEqual(sorted(sums), sorted(r["out"] for r in self.rig.table["endpoints"]))
        for r in self.rig.table["endpoints"]:
            out_p = self.root / r["out"]
            self.assertEqual(sums[r["out"]], sha(out_p.read_bytes()))
            with np.load(r["bkg"]["path"]) as a, np.load(out_p) as b:
                for k in ("bkg_reco", "bkg_w", "bkg_nd"):
                    self.assertEqual((a[k].dtype, a[k].shape, a[k].tobytes()), (b[k].dtype, b[k].shape, b[k].tobytes()))
                m0, m1 = json.loads(str(a["meta"].item())), json.loads(str(b["meta"].item()))
            self.assertEqual(m1, dict(m0, npz_sha256=r["patched"]["sha256"], eavail139_rebound_from=r["bkg"]["sha256"],
                                      eavail139_rebind_code_sha256=rb.TOOL_SHA))

    def test_two_runs_give_the_same_arrays_and_meta_only_the_zip_timestamps_may_differ(self):
        """The U-B form: what U-B 2e's rebind wrote for an endpoint is reproduced up to the zip member timestamps,
        which np.savez_compressed takes from the clock (so stage 2 pins the fetched digest, never a prediction)."""
        r1, r2 = self.d / "pw" / "a", self.d / "pw" / "b"
        self.assertEqual(self.rig.main("run", r1)[0], 0)
        self.assertEqual(self.rig.main("run", r2)[0], 0)
        for r in self.rig.table["endpoints"]:
            z1, z2 = zipfile.ZipFile(r1 / r["out"]), zipfile.ZipFile(r2 / r["out"])
            self.assertEqual([i.filename for i in z1.infolist()], [i.filename for i in z2.infolist()])
            for i1, i2 in zip(z1.infolist(), z2.infolist()):
                self.assertEqual(z1.read(i1), z2.read(i2), i1.filename)

    def test_a_wrong_background_pin_stops_at_that_endpoint_with_no_run_json(self):
        self.rig.table["endpoints"][3]["bkg"]["sha256"] = "7" * 64
        self.rig.write_table()
        rc, out = self.rig.main("run", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("not its pinned " + "7" * 64, out)                  # the driver's own pinned read, before the tool
        self.assertFalse((self.root / rb.ENDPOINTS[3] / "rebind.out").exists())
        self.assertFalse((self.root / "run.json").exists())
        self.assertFalse((self.root / rb.ENDPOINTS[4]).exists())

    def test_a_patched_npz_that_names_another_source_stops(self):
        self.rig.table["endpoints"][0]["source_sha256"] = "8" * 64
        self.rig.write_table()
        rc, out = self.rig.main("run", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("STOP " + rb.ENDPOINTS[0] + ": the rebind tool exited 2", out)    # the TOOL's own refusal
        self.assertFalse((self.root / "run.json").exists())

    def test_an_existing_root_refuses_both_passes(self):
        self.root.mkdir()
        self.assertEqual(self.rig.main("preflight", self.root)[0], 2)
        self.assertEqual(self.rig.main("run", self.root)[0], 2)

    def test_a_table_not_at_its_pinned_digest_refuses(self):
        self.rig.spec = self.rig.spec[:-64] + "9" * 64
        rc, out = self.rig.main("preflight", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("not the pinned table", out)

    def test_a_tool_that_is_not_ubs_blob_refuses(self):
        with open(self.rig.wrapper / rb.TOOL, "a") as f:
            f.write("# planted\n")
        rc, out = self.rig.main("run", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("not U-B's rebind blob", out)
        self.assertFalse(self.root.exists())

    def test_an_input_behind_a_symlink_or_with_two_links_refuses_preflight(self):
        r = self.rig.table["endpoints"][5]
        p = Path(r["patched"]["path"])
        alias = p.parent.parent / "alias"
        alias.symlink_to(p.parent)
        r["patched"]["path"] = str(alias / p.name)
        self.rig.write_table()
        self.assertEqual(self.rig.main("preflight", self.root)[0], 2)
        r["patched"]["path"] = str(p)
        self.rig.write_table()
        os.link(r["bkg"]["path"], self.d / "second-link")
        rc, out = self.rig.main("preflight", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("one link", out)

    def test_an_input_under_a_protected_path_refuses(self):
        prot = str(self.rig.ps / "eav139-b2-prod" / rb.ENDPOINTS[2])
        with mock.patch.object(rb, "fence_roots", lambda w: [prot]):
            rc, out = self.rig.main("preflight", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("protected path", out)

    def test_endpoints_out_of_order_refuse(self):
        rows = self.rig.table["endpoints"]
        rows[0], rows[1] = rows[1], rows[0]
        self.rig.write_table()
        rc, out = self.rig.main("preflight", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("not the thirteen (ten laterals, then PA, PB, PC), in order", out)

    def test_a_period_row_whose_patched_file_is_not_b5_refuses(self):
        r = self.rig.table["endpoints"][11]
        r["patched"]["path"] = r["patched"]["path"].replace("/b5_PB_v2.npz", "/lat_PB_v2.npz")
        self.rig.write_table()
        rc, out = self.rig.main("preflight", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("PB: a malformed table row", out)

    def test_a_repinned_table_with_a_coherently_wrong_period_row_refuses(self):
        """Read 2: a table whose period row is well formed and repinned, but not the admitted one, refuses."""
        for name, edit in (("dir", lambda r: r["patched"].update(path=r["patched"]["path"].replace("eav139-b2-prod", "elsewhere"))),
                           ("digest", lambda r: r["bkg"].update(sha256="e" * 64)),
                           ("receipt", lambda r: r.update(receipt=None)),
                           ("steps", lambda r: r.update(steps_sha256=None))):
            with self.subTest(name=name):
                rig = Rig(self.d / name)
                edit(rig.table["endpoints"][12])
                rig.write_table()
                rc, out = rig.main("preflight", self.d / name / "pw-out")
                self.assertEqual(rc, 2)
                self.assertIn("PC: the table's period row is not the admitted one", out)

    def test_the_drivers_period_rows_are_the_committed_tables(self):
        self.assertEqual([rb.PERIOD_ROWS[P] for P in rb.PERIODS], T["endpoints"][10:])
        self.assertEqual(rb._UB0, mt.UB_STEPS0)

    def test_a_malformed_table_row_refuses(self):
        self.rig.table["endpoints"][1]["out"] = "elsewhere/x.npz"
        self.rig.write_table()
        self.assertEqual(self.rig.main("preflight", self.root)[0], 2)

    def test_check_output_refuses_a_record_or_meta_that_is_not_this_endpoints(self):
        rc, _ = self.rig.main("run", self.root)
        self.assertEqual(rc, 0)
        r = self.rig.table["endpoints"][0]
        out = self.root / r["out"]
        bkg = Path(r["bkg"]["path"]).read_bytes()
        body = json.loads((self.root / rb.ENDPOINTS[0] / "rebind.out").read_text())
        self.assertEqual(rb.check_output(out, r, body, 0, bkg), body["out_sha256"])
        for bad, rcode, needle in ((dict(body, out_sha256="a" * 64), 0, "not its pinned"),
                                   (dict(body, patched_sha256="b" * 64), 0, "not this endpoint's"),
                                   (dict(body, extra=1), 0, "not this endpoint's"),
                                   (body, 1, "exited 1")):
            with self.assertRaises(rb.Refused) as cm:
                rb.check_output(out, r, bad, rcode, bkg)
            self.assertIn(needle, str(cm.exception))
        with np.load(out) as z:
            arrays = {k: z[k] for k in ("bkg_reco", "bkg_w", "bkg_nd")}
            meta = json.loads(str(z["meta"].item()))

        def planted(needle, arr=None, **meta_edit):
            os.unlink(out)
            savez(out, **dict(arrays, **(arr or {})), meta=np.str_(json.dumps(dict(meta, **meta_edit))))
            with self.assertRaises(rb.Refused) as cm:
                rb.check_output(out, r, dict(body, out_sha256=sha(out.read_bytes())), 0, bkg)
            self.assertIn(needle, str(cm.exception))

        planted("three rebind fields", npz_sha256="c" * 64)                   # not paired with its patched npz
        planted("three rebind fields", eavail139_rebound_from="d" * 64)       # names another background
        planted("three rebind fields", eavail139_rebind_code_sha256="e" * 64) # names another tool
        planted("three rebind fields", extra="x")                             # any other meta change
        w = arrays["bkg_w"].copy()
        w[0] += 1
        planted("bkg_w is not the pinned background's", arr={"bkg_w": w})     # an array that is not the input's
        planted("bkg_reco is not the pinned background's", arr={"bkg_reco": arrays["bkg_reco"].astype(np.float32)})
        # same bytes and shape, another dtype: only the dtype comparison can refuse it (mutant RB-array-dtype)
        planted("bkg_w is not the pinned background's", arr={"bkg_w": arrays["bkg_w"].view(np.int64)})

    def test_run_rechecks_inputs_at_compute_and_stops_on_a_symlinked_directory(self):
        """preflight passes; a directory swapped for a link before the job is caught by the run pass itself"""
        self.assertEqual(self.rig.main("preflight", self.root)[0], 0)
        r = self.rig.table["endpoints"][4]
        d = Path(r["patched"]["path"]).parent
        moved = d.parent / "moved"
        d.rename(moved)
        d.symlink_to(moved)
        rc, out = self.rig.main("run", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("is not a directory (a link?)", out)
        self.assertTrue((self.root / "records" / f"{rb.ENDPOINTS[3]}.json").exists())
        self.assertFalse((self.root / "records" / f"{rb.ENDPOINTS[4]}.json").exists())
        self.assertFalse((self.root / "run.json").exists())

    def test_run_stops_on_a_patched_input_reached_through_a_link_even_with_a_plain_background(self):
        """the compute-time check of the PATCHED path itself (mutant RB-compute-plain): the tool's O_NOFOLLOW guards
        only the last component, and the background here is plain, so only the driver's plain_path can refuse"""
        r = self.rig.table["endpoints"][7]
        v2 = Path(r["patched"]["path"])
        alias = self.rig.ps / "alias-dir"
        alias.symlink_to(v2.parent)
        r["patched"]["path"] = str(alias / v2.name)
        self.rig.write_table()
        rc, out = self.rig.main("run", self.root)
        self.assertEqual(rc, 2, out)
        self.assertIn("is not a directory (a link?)", out)
        self.assertFalse((self.root / rb.ENDPOINTS[7] / "rebind.out").exists())
        self.assertFalse((self.root / "run.json").exists())

    def test_an_input_outside_the_pscratch_prefix_is_a_malformed_row(self):
        r = self.rig.table["endpoints"][2]
        r["bkg"]["path"] = "/elsewhere/" + Path(r["bkg"]["path"]).name
        self.rig.write_table()
        rc, out = self.rig.main("preflight", self.root)
        self.assertEqual(rc, 2)
        self.assertIn("a malformed table row", out)

    def test_table_fields_beyond_the_rows_are_checked(self):
        for edit, needle in ((lambda t: t.update(fence={"path": rb.FENCE, "sha256": "f" * 64}), "pinned fence"),
                             (lambda t: t.update(commit="c" * 12), "40-hex commit"),
                             (lambda t: t["endpoints"][6].update(extra=1), "a table row with fields")):
            rig = Rig(Path(tempfile.mkdtemp(prefix="rbt-", dir=self.d)))
            edit(rig.table)
            rig.write_table()
            rc, out = rig.main("preflight", self.d / "none" / "out")
            self.assertEqual(rc, 2, out)
            self.assertIn(needle, out)
        p = self.d / "notjson.json"
        p.write_bytes(b"{")
        self.rig.spec = f"{p}:{sha(b'{')}"
        rc, out = self.rig.main("preflight", self.root)
        self.assertEqual((rc, "is not JSON" in out), (2, True), out)


# --------------------------------------------------------------------------------------------- the scripts
BASH = shutil.which("bash")                      # resolved once: a test may give the script an empty PATH


def run_bash(script: Path, args, env_extra=None, cwd=None):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp")}
    env.update(env_extra or {})
    return subprocess.run([BASH, str(script), *args], capture_output=True, text=True, env=env, cwd=cwd,
                          stdin=subprocess.DEVNULL, timeout=120)


class Scripts(unittest.TestCase):
    def test_the_connect_differs_from_arrays_as_exactly_by_the_committed_diff(self):
        p = subprocess.run(["diff", "-u", "--label", "connect_arrays_a.sh", "--label", "connect_rebind.sh",
                            str(ENS / "arrays-a-20261210/connect_arrays_a.sh"), str(PKG / "connect_rebind.sh")],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, (PKG / "connect-vs-arrays-a.diff").read_text())

    def test_the_login_carries_login_verifys_ranges_verbatim(self):
        mk = (PKG / "mk_login.py").read_text()
        blob = re.search(r'^LV_BLOB = "([0-9a-f]{40})"$', mk, re.M).group(1)
        want = re.search(r'^LV_SHA256 = "([0-9a-f]{64})"$', mk, re.M).group(1)
        raw = subprocess.run(["git", "-C", str(ENS), "cat-file", "blob", blob], capture_output=True, check=True).stdout
        self.assertEqual(hashlib.sha256(raw).hexdigest(), want)
        v = raw.decode().split("\n")
        login = (PKG / "login_rebind.sh").read_text()
        ranges = re.findall(r"^\w+ = rng\((\d+), (\d+)(, rename=True)?\)", mk, re.M)
        self.assertEqual(len(ranges), 4)
        for a, b, ren in ranges:
            block = "\n".join(v[int(a) - 1:int(b)])
            self.assertIn(block.replace("VDIR", "PW") if ren else block, login)

    def test_the_sb_flags_are_arrays_as_line_verbatim(self):
        a = [l for l in (ENS / "arrays-a-20261210/login_arrays_a.sh").read_text().splitlines() if l.startswith("SB=(")]
        b = [l for l in (PKG / "login_rebind.sh").read_text().splitlines() if l.startswith("SB=(")]
        self.assertEqual(len(a), 1)
        self.assertEqual(b, a)
        self.assertEqual(a[0], "SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue)")

    def test_the_login_asks_for_qos_debug_and_reads_back_debug_or_gpu_debug(self):
        login = (PKG / "login_rebind.sh").read_text()
        self.assertIn('vj=$(sbatch --parsable --hold "${SB[@]}" -q debug -t "$TL" -J "$JN"', login)
        self.assertIn('jobcheck "$vj" debug "$TL" "$JN"', login)
        self.assertIn('[[ $kv == *" QOS=$2 "* || $kv == *" QOS=gpu_$2 "* ]]', login)

    #: a RUNNING GPU debug job's record in Perlmutter's shape: the held record of arrays-a's 62989600
    #: (arrays-a-run-20261211/fetch-20261211T024754Z/s.out:101: QOS=gpu_debug, NumNodes=1-1, TresPerNode=gres/gpu:4)
    #: and its sacct AllocTRES (same file :5: gres/gpu=4); ReqTRES/AllocTRES, no bare TRES (read 1's BLOCKER)
    RECORD = ("JobId=123 JobName=ensrbd_lat\n"
              "   UserId=josephrb(112498) GroupId=josephrb(112498) MCS_label=N/A\n"
              "   Priority=1 Nice=0 Account=m3246_g QOS=gpu_debug\n"
              "   JobState=RUNNING Reason=None Dependency=(null)\n"
              "   RunTime=00:00:05 TimeLimit=00:30:00 TimeMin=N/A\n"
              "   Partition=gpu_ss11 AllocNode:Sid=login31:1234\n"
              "   NumNodes=1 NumCPUs=128 NumTasks=1 CPUs/Task=128 ReqB:S:C:T=0:0:*:*\n"
              "   ReqTRES=cpu=1,mem=1G,node=1,billing=1,gres/gpu=4\n"
              "   AllocTRES=cpu=128,mem=229802M,node=1,billing=128,gres/gpu=4\n"
              "   OverSubscribe=NO Contiguous=0 Licenses=(null) Network=(null)\n"
              "   TresPerNode=gres/gpu:4\n")

    def job_rig(self, record):
        d = Path(tempfile.mkdtemp(prefix="rbj-")).resolve()
        self.addCleanup(shutil.rmtree, d)
        P = d / "ps"
        pw = P / "ensemble-rebind139-20261217T070000Z"
        pw.mkdir(parents=True)
        job = d / "sbatch_rebind.sh"
        text = (PKG / "sbatch_rebind.sh").read_text()
        self.assertEqual(text.count("P=/pscratch/sd/j/josephrb\n"), 1)
        job.write_text(text.replace("P=/pscratch/sd/j/josephrb\n", f"P={P}\n"))
        fake = d / "bin"
        fake.mkdir()
        (d / "record.txt").write_text(record)
        (fake / "scontrol").write_text(f"#!/bin/bash\n[ \"$1 $2 $3\" = 'show job 123' ] || exit 9\ncat {d}/record.txt\n")
        (fake / "scontrol").chmod(0o755)
        return job, pw, fake

    def self_check(self, record):
        """the job's one STOP line on this record; the self-check passed if it is the next gate's (no clone here)"""
        job, pw, fake = self.job_rig(record)
        p = run_bash(job, [str(pw), "e" * 40, "/x/t.json:" + "f" * 64],
                     {"PATH": f"{fake}:/usr/bin:/bin", "SLURM_JOB_ID": "123"})
        self.assertEqual(p.returncode, 2, p.stdout)
        stop = [l for l in p.stdout.splitlines() if l.startswith("STOP ")]
        self.assertEqual(len(stop), 1, p.stdout)
        return stop[0]

    def test_the_job_script_passes_a_real_shaped_record_with_qos_debug_or_gpu_debug(self):
        for qos in ("debug", "gpu_debug"):
            self.assertEqual(self.self_check(self.RECORD.replace("QOS=gpu_debug", f"QOS={qos}")), "STOP git rev-parse")
        self.assertEqual(self.self_check(self.RECORD.replace("NumNodes=1 ", "NumNodes=1-1 ")), "STOP git rev-parse")

    def test_the_job_script_refuses_any_other_qos(self):
        for qos in ("regular", "gpu_regular", "debug_preempt", "gpu_debug_x", ""):
            self.assertEqual(self.self_check(self.RECORD.replace("QOS=gpu_debug", f"QOS={qos}")),
                             "STOP this job's QOS is not debug or gpu_debug", qos)

    def test_the_job_script_refuses_each_planted_record_fault(self):
        R = self.RECORD
        for rec, want in (
                (R.replace("Account=m3246_g", "Account=m3246"), "STOP this job is not on m3246_g"),
                (R.replace("JobId=123", "JobId=999"), "STOP the record is job 999, not 123"),
                (R.replace("NumNodes=1 ", "NumNodes=2 "), "STOP this job is not one node"),
                (R.replace("TresPerNode=gres/gpu:4", "TresPerNode=gres/gpu:0"),
                 "STOP this job does not ask for gres/gpu:4 per node"),
                (R.replace("billing=128,gres/gpu=4", "billing=128,gres/gpu=0"),
                 "STOP this job's AllocTRES is not exactly one gres/gpu=4"),
                (R.replace("billing=128,gres/gpu=4", "billing=128"),
                 "STOP this job's AllocTRES is not exactly one gres/gpu=4"),
                (R.replace("billing=128,gres/gpu=4", "billing=128,gres/gpu=4,gres/gpu=4"),
                 "STOP this job's AllocTRES is not exactly one gres/gpu=4"),
                (R.replace("   AllocTRES=cpu=128,mem=229802M,node=1,billing=128,gres/gpu=4\n", ""),
                 "STOP this job's record does not hold exactly one AllocTRES"),
                (R + "   Account=m3246_g\n", "STOP this job's record does not hold exactly one Account"),
                (R.replace("   TresPerNode=gres/gpu:4\n", ""),
                 "STOP this job's record does not hold exactly one TresPerNode"),
                (R + "JobId=124 JobName=ensrbd_lat\n", "STOP scontrol printed not exactly one job record"),
                (R.replace("   ReqTRES", "   TRES=cpu=1,gres/gpu=4\n   ReqTRES"), "STOP git rev-parse")):
            self.assertEqual(self.self_check(rec), want)

    def test_the_job_script_refuses_a_pw_outside_the_rebind_names(self):
        job, pw, fake = self.job_rig(self.RECORD)
        bad = pw.parent / "ensemble-arraysa-seeds-20261217T070000Z"
        bad.mkdir()
        p = run_bash(job, [str(bad), "e" * 40, "/x/t.json:" + "f" * 64], {"PATH": f"{fake}:/usr/bin:/bin", "SLURM_JOB_ID": "123"})
        self.assertEqual(p.returncode, 2)
        self.assertIn("is not a rebind139 PW directory", p.stdout)

    def test_the_login_checks_iris_and_quota_before_the_pw_and_rechecks_the_queue_before_release(self):
        login = (PKG / "login_rebind.sh").read_text()
        at = lambda s: (login.count(s), login.index(s))
        self.assertEqual(at('ir=$(iris 2>&1)')[0], 1)
        self.assertLess(at('[ "$head" -ge "$NEED_KIB" ]')[1], at('mkdir -m 0700 "$PW"')[1])
        self.assertLess(at('ir=$(iris 2>&1)')[1], at('mkdir -m 0700 "$PW"')[1])
        self.assertLess(at('jobcheck "$vj" debug "$TL" "$JN"')[1], at("sq2=$(squeue --me -a -h -o '%i %j')")[1])
        self.assertLess(at("sq2=$(squeue --me -a -h -o '%i %j')")[1], at('scontrol release "$vj"')[1])
        self.assertIn('[ -z "$others" ] || stop "another $J job is queued beside $vj', login)
        self.assertIn("sq=$(squeue --me -a -h -o '%i %j %T %l %D')", login)
        self.assertIn('timeout 20 scancel -M "$cl" "$cid"', login)

    def test_the_login_refuses_bad_arguments_before_any_command(self):
        for args in ([], ["e" * 40], ["e" * 40, "submit"], ["e" * 39, "run"], ["e" * 40, "run", "x"]):
            p = run_bash(PKG / "login_rebind.sh", args, {"PATH": "/nonexistent"})
            self.assertEqual(p.returncode, 2, (args, p.stdout))
            self.assertTrue(p.stdout.startswith("STOP "), p.stdout)

    def test_the_login_refuses_an_unfilled_table_digest(self):
        d = Path(tempfile.mkdtemp(prefix="rbl-")).resolve()
        self.addCleanup(shutil.rmtree, d)
        text = re.sub(r'(TSPEC="\$HERE/tables/rebind139\.json:)[0-9a-f]{64}"', r'\g<1>' + "0" * 64 + '"',
                      (PKG / "login_rebind.sh").read_text())
        (d / "l.sh").write_text(text)
        p = run_bash(d / "l.sh", ["e" * 40, "run"], {"PATH": "/nonexistent"})
        self.assertEqual(p.returncode, 2)
        self.assertIn("table digest is not filled", p.stdout)

    def slurm_rig(self, squeue_out, sacct_out):
        d = Path(tempfile.mkdtemp(prefix="rbs-")).resolve()
        self.addCleanup(shutil.rmtree, d)
        fake = d / "bin"
        fake.mkdir()
        for name, out in (("squeue", squeue_out), ("sacct", sacct_out)):
            (fake / name).write_text("#!/bin/bash\ncat <<'EOF'\n" + out + "EOF\n")
            (fake / name).chmod(0o755)
        (fake / "mkdir").write_text("#!/bin/bash\necho MKDIR-CALLED; exit 1\n")
        (fake / "mkdir").chmod(0o755)
        return fake

    def test_the_login_refuses_a_queued_ensrbd_job_or_an_unended_cov2d_job_before_the_pw(self):
        for sq, sa, needle in (("77 ensrbd_lat PENDING 30:00 1\n", "", "an ensrbd job is queued"),
                               ("", "88|cov2d_x|RUNNING\n", "a cov2d job is unended")):
            fake = self.slurm_rig(sq, sa)
            p = run_bash(PKG / "login_rebind.sh", ["e" * 40, "run"], {"PATH": f"{fake}:/usr/bin:/bin"})
            self.assertEqual(p.returncode, 2, p.stdout)
            self.assertIn(needle, p.stdout)
            self.assertNotIn("MKDIR-CALLED", p.stdout)

    def test_the_fetch_prints_the_records_and_lists_each_npz_by_digest_only(self):
        d = Path(tempfile.mkdtemp(prefix="rbf-")).resolve()
        self.addCleanup(shutil.rmtree, d)
        ps = d / "ps"
        pw = ps / "ensemble-rebind139-20261217T070000Z"
        (pw / "out" / "records").mkdir(parents=True)
        (pw / "deploy").mkdir()
        (pw / "deploy" / "secret.txt").write_text("never printed\n")
        (pw / "out" / "run.json").write_text('{"verdict": "PASS"}\n')
        (pw / "out" / "SHA256SUMS").write_text("ab  X/lat_X_bkg.npz\n")
        (pw / "out" / "X").mkdir()
        (pw / "out" / "X" / "lat_X_bkg.npz").write_bytes(b"NPZBYTES-NOT-PRINTED")
        (pw / "out" / "link.json").symlink_to(pw / "out" / "run.json")
        f = d / "fetch.sh"
        text = (PKG / "fetch_rebind.sh").read_text()
        self.assertEqual(text.count("PS=/pscratch/sd/j/josephrb\n"), 1)
        f.write_text(text.replace("PS=/pscratch/sd/j/josephrb\n", f"PS={ps}\n"))
        p = run_bash(f, ["fetch", pw.name])
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("== FILE out/run.json sha256=", p.stdout)
        self.assertIn("== FILE out/SHA256SUMS sha256=", p.stdout)
        self.assertNotIn("NPZBYTES-NOT-PRINTED", p.stdout)
        self.assertNotIn("never printed", p.stdout)
        self.assertNotIn("secret.txt", p.stdout)                 # deploy/ is never listed, not even as SKIPPED
        self.assertIn(f"{sha(b'NPZBYTES-NOT-PRINTED')}\t20\tout/X/lat_X_bkg.npz", p.stdout)
        self.assertIn("SKIPPED\t-\tout/link.json", p.stdout)
        other = ps / "ensemble-arraysa-seeds-20261217T070000Z"          # a real PW of another name: the NAME refuses
        other.mkdir()
        for bad, needle in ((["fetch"], "STOP usage"), (["fetch", other.name], "STOP not a rebind139 PW name"),
                            (["x", pw.name], "STOP usage"), (["fetch", pw.name, "x"], "STOP usage")):
            q = run_bash(f, bad)
            self.assertEqual(q.returncode, 2, bad)
            self.assertTrue(q.stdout.startswith(needle), (bad, q.stdout))


class Pins(unittest.TestCase):
    def test_fill_rebind_pins_check_is_ok(self):
        p = subprocess.run([sys.executable, "-B", str(PKG / "fill_rebind_pins.py"), "--check"], capture_output=True,
                           text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("OK", p.stdout)

    def test_the_login_binds_the_driver_job_table_tool_and_fence(self):
        login = (PKG / "login_rebind.sh").read_text()
        rows = re.findall(r"^([0-9a-f]{64})  (\S+)$", login, re.M)
        self.assertEqual({f for _, f in rows}, {
            str((PKG / "rebind_139.py").relative_to(REPO)), str((PKG / "sbatch_rebind.sh").relative_to(REPO)),
            str(TABLE.relative_to(REPO)), rb.TOOL, rb.FENCE})
        for digest, f in rows:
            self.assertEqual(digest, sha((REPO / f).read_bytes()), f)


class U1Untouched(unittest.TestCase):
    """The director's condition (2026-12-15): binding-u1's closed U-A/U-B/U-C launch files stay byte-identical."""

    def test_every_listed_binding_u1_file_is_byte_identical(self):
        rows = [l.split("  ") for l in (PKG / "u1-pins.sha256").read_text().splitlines() if l and not l.startswith("#")]
        self.assertGreater(len(rows), 50)
        for digest, f in rows:
            self.assertEqual(sha((REPO / f).read_bytes()), digest, f)

    def test_every_row_is_the_blob_at_the_baseline_commit_its_header_names(self):
        """read 1: editing a closed file AND its pin together must still fail: rows are judged against history"""
        text = (PKG / "u1-pins.sha256").read_text()
        base = re.search(r"written by command at ([0-9a-f]{40})", text).group(1)
        rows = [l.split("  ") for l in text.splitlines() if l and not l.startswith("#")]
        names = set(mt.mpt.git(HIST, "ls-tree", "--name-only", base,
                               "docs/orchestration/state/v2-20261130/eavail139/binding-u1/").split("\n")) - {""}
        tops = {n for n in names if mt.mpt.git(HIST, "cat-file", "-t", f"{base}:{n}").strip() == "blob"}
        self.assertEqual({f for _, f in rows}, tops - {"docs/orchestration/state/v2-20261130/eavail139/binding-u1/EAVAIL139-BINDING-U1.md"})
        for digest, f in rows:
            self.assertEqual(sha(mt.mpt.show(HIST, base, f, binary=True)), digest, f)

    def test_the_list_is_every_top_level_binding_u1_file_but_its_prose(self):
        rows = {l.split("  ")[1] for l in (PKG / "u1-pins.sha256").read_text().splitlines() if l and not l.startswith("#")}
        u1 = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
        want = {str(p.relative_to(REPO)) for p in u1.iterdir() if p.is_file() and p.name != "EAVAIL139-BINDING-U1.md"}
        self.assertEqual(want, rows)
        self.assertIn(rb.TOOL, rows)


if __name__ == "__main__":
    unittest.main()
