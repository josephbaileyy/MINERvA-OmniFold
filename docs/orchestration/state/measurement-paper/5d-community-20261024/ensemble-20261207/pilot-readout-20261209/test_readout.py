"""Tests for readout_pilot.py on SYNTHETIC receipts in pilot_fetch.sh's exact print format (no pilot result exists
when these are written). A fully passing fixture must read members 1-4 PASS, members 5-7 INCOMPLETE and exit 4; each
single defect must flip its gate to FAIL (exit 3); a receipt whose printed bytes do not hash to the printed digest is
refused (exit 2).

    python3 -B test_readout.py
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import readout_pilot as R  # noqa: E402

PW = R.PW
TABLES = HERE.parent / "pilot-20261208" / "tables"
JOBS = {"main": "62899491", "repeat": "62899492"}
NODES = {"main": "nid001001", "repeat": "nid002002"}
LR = {a["attempt"]: a for a in json.loads((TABLES / "lr-members.json").read_text())["attempts"]}
PM = {a["attempt"]: a for a in json.loads((TABLES / "pilot-members.json").read_text())["attempts"]}


def h(s: bytes) -> str:
    return hashlib.sha256(s).hexdigest()


def data_record(dtype, node, job):
    rerun = {"pass": True, "members_equal": True, "arrays": {"xsec_flat": True, "shape": True},
             "meta_equal_minus_per_run": True, "per_run_presence_differs": [], "captured_equals_remade": True,
             "captured_shape_equals_remade": True, "lateral_pin_changes": {}}
    c = {"C-FRESH": {"pass": True, "omnifold_loops": 1, "unfolds": 1}, "C-BIND": rerun,
         "C-F": {"pass": True, "dtype": dtype, "rtol_fine": R.F_FINE[dtype], "rtol_16": R.F_16[dtype],
                 "fine_max_rel": R.F_FINE[dtype] / 20, "cells16_max_rel": R.F_16[dtype] / 30, "zero_cells_exact": True},
         "C-SELF": {"pass": True, "rtol": R.F_16[dtype], "f_from_rows_max_rel": R.F_16[dtype] / 10,
                    **({"xsec_bit_for_bit": True} if dtype == "float64" else {})},
         "C-FLOW": {"pass": True, "n_rows_equal_pass_truth": True, "fine_index_in_range": True,
                    "unfolded_max_rel": 1e-15, "prior_max_rel": 1e-15},
         "C-KEY": {"pass": True, "row_set_equal": True, "ordered_weights_equal": True, "rtol": R.F_FINE[dtype],
                   "fine_weight_max_rel": R.F_FINE[dtype] / 10},
         "C-UNION (a)": {"pass": True, "rtol": 1e-12, "max_rel": 3e-14, "zero_cells_exact": True,
                         "sliver_pairs_max_rel": {"a": 1e-14, "b": 2e-14, "c": 0.0}},
         "C-UNION (b)": {"pass": True, "rtol": 1e-12, "max_rel": 6e-14},
         "C-IDX": {"pass": True, "n_inside": 1000}, "C-READBACK": {"pass": True, "side_file_sha256": "ab" * 32},
         **{k: {"pass": True} for k in R.DATA_PASS_CONTROLS}}
    return {"verdict": "PASS", "dtype": dtype, "controls": c, "node": node, "slurm_job": job,
            "seconds_unfold": 411.0, "seconds_producer": 500.0, "seconds_write_column": 1.0,
            "seconds_write_union": 0.5, "peak_rss_kib": 9_000_000}


def lr_record(att):
    spec = LR[att]
    ctl = {"result_idx": {"pass": True}, "result_union_a": {"pass": True, "rtol": 1e-12, "max_rel": 1e-14,
                                                           "zero_cells_exact": True},
           "truth_idx": {"pass": True}, "truth_union_a": {"pass": True, "rtol": 1e-12, "max_rel": 1e-14,
                                                          "zero_cells_exact": True},
           "link": {"pass": True, "product_identity_sha256": "cd" * 32}}
    side = {"product": spec["product"], "product_sha256": None, "side": spec["product"] + ".union.npz",
            "side_sha256": None, "controls": ctl, "n_result_rows": 10, "n_truth_rows": 5}
    return {"refused": None, "writer_rc": 0, "definition": "135", "side_files": [side],
            "complete": {"pass": True, "n_expected": 1, "n_pass": 1}, "module_origins_after": {"pass": True}}


class Fixture:
    """Builds a fetch OUT, a submit OUT and a rerun OUT. Mutate .files (rel -> object or bytes) before .write()."""

    def __init__(self):
        self.files, self.tails, self.blobs = {}, {}, {}
        self.sacct = [["JobID", "JobName", "State", "ExitCode", "Start", "End", "ElapsedRaw", "NodeList", "MaxRSS",
                       "AllocTRES"]]
        times = {"main": ("2026-12-09T03:10:00", "2026-12-09T03:40:00"),
                 "repeat": ("2026-12-09T03:50:00", "2026-12-09T04:20:00")}
        for p in R.PASSES:
            self.sacct.append([JOBS[p], f"enspilot_{p}", "COMPLETED", "0:0", *times[p], "1800", NODES[p], "",
                               "billing=1,cpu=128,gres/gpu=4,mem=228G,node=1"])
            run = {"pass": p, "slurm_job": JOBS[p], "node": NODES[p], "pass_all": True, "attempts": {}}
            for att in R.ROSTER:
                wave = (PM.get(att) or LR[att])["wave"]
                run["attempts"][att] = {"wave": wave, "argv": [*R.SRUN, "--job-name", att, "python3"],
                                        "start_utc": f"2026-12-09T03:{10 + 10 * wave}:00Z",
                                        "end_utc": f"2026-12-09T03:{19 + 10 * wave}:00Z", "seconds": 520.0,
                                        "rc": 0, "verdict": "PASS", "node": NODES[p]}
                base = f"{p}/{att}"
                if att in PM:
                    self.files[f"{base}/run.json"] = data_record(PM[att]["dtype"], NODES[p], JOBS[p])
                    stem = PM[att]["name"] if "name" in PM[att] else att
                    for rel in (f"product/{stem}.npz", f"product/ensemble-columns/{stem}.w.npz",
                                f"product/ensemble-union/{stem}.union.npz"):
                        self.blobs[f"{base}/{rel}"] = (rel + ("" if "union" in rel or "columns" in rel else p)).encode()
                else:
                    rec = lr_record(att)
                    prod = LR[att]["product"]
                    self.blobs[f"{base}/{prod}"] = (prod + p).encode()
                    self.blobs[f"{base}/ensemble-union/{prod}.union.npz"] = (prod + "side").encode()
                    rec["side_files"][0]["product_sha256"] = h(self.blobs[f"{base}/{prod}"])
                    rec["side_files"][0]["side_sha256"] = h(self.blobs[f"{base}/ensemble-union/{prod}.union.npz"])
                    self.files[f"{base}/ensemble-union/RUN-{LR[att]['writer']}-{JOBS[p]}-77.json"] = rec
                    self.tails[f"{p}/logs/{att}.out"] = ["writer chatter", json.dumps({f"ens_{LR[att]['writer']}": "PASS"})]
            self.files[f"{p}/pilot-run.json"] = run
        rep = {"pass": True, "attempts": {}}
        for att in R.ROSTER:
            spec = PM.get(att) or LR[att]
            bits = sorted(r[len(f"main/{att}/"):] for r in self.blobs if r.startswith(f"main/{att}/")
                          and ("ensemble-union" in r or "ensemble-columns" in r))
            rep["attempts"][att] = {"pass": True, "steps": [[0, "PASS"], [0, "PASS"]], "jobs": [JOBS["main"], JOBS["repeat"]],
                                    "nodes": [NODES["main"], NODES["repeat"]],
                                    "products": {"p.npz": {"pass": True, "meta_equal_minus_per_run": True}},
                                    "bitwise": {b: [h(self.blobs[f"main/{att}/{b}"])] * 2 for b in bits}}
        self.files["repeat/c-repeat.json"] = rep
        self.rerun = {att: {"pass": True, "n_checked": 1, "rows": [{
            "product": LR[att]["product"], "pass": True, "members_equal": True, "arrays": {"xsec_flat": True},
            "meta_equal_minus_per_run": True, "per_run_presence_differs": [], "path_content": {},
            "saved_sha256": LR[att]["reference_tape"]["sha256"]}]} for att in R.ROSTER_57}
        self.end_rc, self.ssh_rc = 0, "0"
        self.rerun_remade, self.loaded = {}, {}

    def finish_sums(self):
        for p in R.PASSES:
            for att in PM:
                base = f"{p}/{att}"
                if f"{base}/run.json" not in self.files:
                    continue
                run_b = self.files[f"{base}/run.json"]
                run_b = run_b if isinstance(run_b, bytes) else json.dumps(run_b).encode()
                self.files[f"{base}/run.json"] = run_b
                rows = {r[len(base) + 1:]: h(b) for r, b in self.blobs.items() if r.startswith(base + "/")}
                rows["run.json"] = h(run_b)
                sums = "".join(f"{rows[k]}  {k}\n" for k in sorted(rows)).encode()
                self.files.setdefault(f"{base}/SHA256SUMS", sums)
                self.files.setdefault(f"{base}/ensemble_data.done",
                                      {"verdict": "PASS", "sha256sums_sha256": h(self.files[f"{base}/SHA256SUMS"])})

    def write(self, d: Path, tamper=False):
        self.finish_sums()
        fetch, sub, rer = d / "fetch", d / "submit", d / "rerun"
        for x in (fetch, sub, rer):
            x.mkdir()
        out = [b"host=login03 start=2026-12-09T05:00:00Z", f"main job {JOBS['main']}".encode(),
               f"repeat job {JOBS['repeat']}".encode(), f"== sacct {JOBS['main']},{JOBS['repeat']}".encode(),
               *["|".join(r).encode() for r in self.sacct]]
        body = b"\n".join(out) + b"\n"
        allb = dict(self.blobs)
        for rel, obj in sorted(self.files.items()):
            b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
            allb[rel] = b
            # tamper: the same length and still valid JSON, so only the digest can tell
            shown = (b.replace(b'"pass_all": true', b'"pass_all": 1   ')
                     if tamper and rel == "main/pilot-run.json" else b)
            body += f"== FILE {PW}/{rel} sha256={h(b)} bytes={len(shown)}\n".encode() + shown + b"\n"
        for k, lines in self.tails.items():
            body += f"== TAIL {k}\n".encode() + "".join(l + "\n" for l in lines).encode()
        body += b"== MANIFEST (every file under PW except the deploy)\n"
        for rel in sorted(allb):
            body += f"{h(allb[rel])}\t{len(allb[rel])}\t{rel}\n".encode()
        body += f"end=2026-12-09T05:01:00Z rc={self.end_rc}\n".encode()
        (fetch / "s.out").write_bytes(body)
        (fetch / "s-rc.txt").write_text(self.ssh_rc + "\n")
        (sub / "s.out").write_text(
            f"JobId={JOBS['main']} JobName=enspilot_main Account=m3246_g QOS=gpu_regular JobState=PENDING \n"
            f"JobId={JOBS['repeat']} JobName=enspilot_repeat Account=m3246_g QOS=gpu_regular JobState=PENDING \n"
            f"SUBMITTED main={JOBS['main']} repeat={JOBS['repeat']}\nend=2026-12-09T00:59:02Z\n")
        rb = b""
        w = f"{R.PW}/deploy/wrapper/nd-unfolding/ensemble"
        for att, row in self.rerun.items():
            b = json.dumps(row).encode()
            prod = LR[att]["product"]
            rb += (f"rerun-input {att} remade={self.rerun_remade.get(att, h(allb[f'main/{att}/{prod}']))} "
                   f"saved={LR[att]['reference_tape']['sha256']}\n").encode()
            rb += f"== FILE {R.PW}/rerun/{att}.json sha256={h(b)} bytes={len(b)}\n".encode() + b + b"\n"
            rb += (f"== TAIL rerun/{att}.log\n" + '{"rerun": "PASS", "n_checked": 1}\n'
                   + "".join(f"loaded {m} {self.loaded.get(m, f'{w}/{m}.py')}\n" for m in ("ens_capture", "ensemble_common"))
                   + "loaded numpy /x/numpy/__init__.py\n").encode()
        (rer / "s.out").write_bytes(rb + b"end=2026-12-09T05:02:00Z rc=0\n")
        (rer / "s-rc.txt").write_text("0\n")
        return fetch, sub, rer


class Readout(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="readout-test-"))
        self.fx = Fixture()

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_ro(self, rerun=False, tamper=False):
        fetch, sub, rer = self.fx.write(self.d, tamper=tamper)
        out = self.d / "readout.json"
        rc = R.main(["--fetch", str(fetch), "--submit", str(sub), "--tables", str(TABLES), "--out", str(out),
                     *(["--rerun", str(rer)] if rerun else [])])
        return rc, (json.loads(out.read_text()) if out.exists() else None)

    def g(self, res, att, p, name):
        return res["gates"][att][p][name]["status"]

    # --- the clean fixture
    def test_clean_reads_14_pass_57_incomplete(self):
        rc, res = self.run_ro()
        self.assertEqual(rc, 4)
        self.assertEqual(res["verdict"], {"members 1-4": "PASS", "members 5-7": "INCOMPLETE", "pilot": "INCOMPLETE"})
        self.assertEqual(self.g(res, "m5", "main", "C-RERUN"), "NOT-RUN")
        self.assertEqual(self.g(res, "m6", "main", "C-UNION (b)"), "NOT-RUN")
        self.assertEqual(res["precision"]["store"], ["float32"])
        self.assertEqual(res["measures"]["queue_wait_fallback_s"]["main (Start - login end=)"], 7858.0)

    def test_rerun_passes_but_union_b_keeps_57_incomplete(self):
        rc, res = self.run_ro(rerun=True)
        self.assertEqual(rc, 4)
        for att in R.ROSTER_57:
            self.assertEqual(self.g(res, att, "main", "C-RERUN"), "PASS")
            self.assertEqual(self.g(res, att, "main", "C-DRIFT"), "PASS")
        self.assertEqual(res["verdict"]["members 5-7"], "INCOMPLETE")

    def test_tampered_bytes_refused(self):
        rc, res = self.run_ro(tamper=True)
        self.assertEqual((rc, res), (2, None))

    # --- single defects, each must FAIL its gate
    def defect(self, mutate, att, p, name, rerun=False):
        mutate(self.fx)
        rc, res = self.run_ro(rerun=rerun)
        self.assertEqual(rc, 3, name)
        got = (self.g(res, att, p, name) if p else res["gates"][att][name]["status"] if name
               else res["gates"][att]["status"])
        self.assertEqual(got, "FAIL", name)
        return res

    def ctl(self, att, p, name):
        return self.fx.files[f"{p}/{att}/run.json"]["controls"][name]

    def test_cf_float32_over_1e9_fails_and_sets_float64(self):
        res = self.defect(lambda f: self.ctl("m1-float32", "main", "C-F").update(cells16_max_rel=2e-9),
                          "m1-float32", "main", "C-F")
        self.assertIn("float64", res["precision"]["store"])

    def test_cf_record_rtol_moved(self):
        self.defect(lambda f: self.ctl("m2-float32", "main", "C-F").update(rtol_16=1e-8), "m2-float32", "main", "C-F")

    def test_cf_float64_fine_bound(self):
        self.defect(lambda f: self.ctl("m1-float64", "repeat", "C-F").update(fine_max_rel=2e-12),
                    "m1-float64", "repeat", "C-F")

    def test_bind_meta_none_is_not_pass(self):
        self.defect(lambda f: self.ctl("m3-float32", "main", "C-BIND").update(meta_equal_minus_per_run=None),
                    "m3-float32", "main", "C-BIND")

    def test_bind_array_differs(self):
        self.defect(lambda f: self.ctl("m4-float32", "main", "C-BIND")["arrays"].update(xsec_flat=False),
                    "m4-float32", "main", "C-BIND")

    def test_self_float64_not_bitwise(self):
        self.defect(lambda f: self.ctl("m1-float64", "main", "C-SELF").update(xsec_bit_for_bit=False),
                    "m1-float64", "main", "C-SELF")

    def test_flow_bound(self):
        self.defect(lambda f: self.ctl("m2-float32", "repeat", "C-FLOW").update(prior_max_rel=2e-12),
                    "m2-float32", "repeat", "C-FLOW")

    def test_key_permutation(self):
        self.defect(lambda f: self.ctl("m3-float32", "repeat", "C-KEY").update(ordered_weights_equal=False),
                    "m3-float32", "repeat", "C-KEY")

    def test_union_a_sliver(self):
        self.defect(lambda f: self.ctl("m4-float32", "repeat", "C-UNION (a)")["sliver_pairs_max_rel"].update(b=2e-12),
                    "m4-float32", "repeat", "C-UNION (a)")

    def test_union_b_bound(self):
        self.defect(lambda f: self.ctl("m1-float32", "repeat", "C-UNION (b)").update(max_rel=1.5e-12),
                    "m1-float32", "repeat", "C-UNION (b)")

    def test_fresh_two_loops(self):
        self.defect(lambda f: self.ctl("m2-float32", "main", "C-FRESH").update(omnifold_loops=2),
                    "m2-float32", "main", "C-FRESH")

    def test_data_verdict_fail(self):
        self.defect(lambda f: f.files["main/m1-float32/run.json"].update(verdict="FAIL"), "m1-float32", "main", "record")

    def test_missing_run_json_is_fail_not_notrun(self):
        def m(f):
            del f.files["repeat/m2-float32/run.json"]
            f.files["repeat/m2-float32/SHA256SUMS"] = b""
        self.defect(m, "m2-float32", "repeat", "record")

    def test_complete_manifest_mismatch(self):
        def m(f):   # the side file's bytes differ from the digest SHA256SUMS recorded for it
            f.finish_sums()
            k = next(k for k in f.blobs if k.startswith("main/m3-float32/product/ensemble-union/"))
            f.blobs[k] = b"changed after SHA256SUMS"
        self.defect(m, "m3-float32", "main", "C-COMPLETE")

    def test_drift_wrong_packing(self):
        self.defect(lambda f: f.files["main/pilot-run.json"]["attempts"]["m4-float32"].update(
            argv=["srun", "--exact", "-n1", "-c", "16", "--mem", "56G"]), "m4-float32", "main", "C-DRIFT")

    def test_drift_no_gpu(self):
        def m(f):
            f.sacct[1][-1] = "billing=1,cpu=128,mem=228G,node=1"
        self.defect(m, "m1-float32", "main", "C-DRIFT")

    def test_repeat_same_node(self):
        self.defect(lambda f: f.files["repeat/c-repeat.json"]["attempts"]["m1-float64"].update(
            nodes=[NODES["main"], NODES["main"]]), "m1-float64", None, "C-REPEAT")

    def test_repeat_bitwise_not_manifest(self):
        def m(f):
            row = f.files["repeat/c-repeat.json"]["attempts"]["m6"]
            k = next(iter(row["bitwise"]))
            row["bitwise"][k] = ["ee" * 32, "ee" * 32]
        self.defect(m, "m6", None, "C-REPEAT")

    def test_lr_stdout_stop(self):
        def m(f):
            f.tails["main/logs/m5.out"][-1] = json.dumps({"ens_s5p_nullexp": "STOP"})
        self.defect(m, "m5", "main", "record")

    def test_lr_union_a_truth(self):
        def m(f):
            rec = f.files[f"repeat/m7/ensemble-union/RUN-pvl_unfold-{JOBS['repeat']}-77.json"]
            rec["side_files"][0]["controls"]["truth_union_a"]["max_rel"] = 2e-12
        self.defect(m, "m7", "repeat", "C-UNION (a) truth")

    def test_lr_two_records(self):
        def m(f):
            f.files[f"main/m6/ensemble-union/RUN-s5n_pseudo-{JOBS['main']}-78.json"] = lr_record("m6")
        self.defect(m, "m6", "main", "record")

    def test_rerun_wrong_reference(self):
        self.defect(lambda f: f.rerun["m5"]["rows"][0].update(saved_sha256="00" * 32), "m5", "main", "C-RERUN",
                    rerun=True)

    def test_rerun_path_field(self):
        self.defect(lambda f: f.rerun["m7"]["rows"][0].update(path_content={"ratio_file": {"pass": False}}),
                    "m7", "main", "C-RERUN", rerun=True)

    def test_rerun_on_another_product_fails(self):
        self.defect(lambda f: f.rerun_remade.__setitem__("m6", "ab" * 32), "m6", "main", "C-RERUN", rerun=True)

    def test_rerun_helpers_loaded_elsewhere_fails(self):
        self.defect(lambda f: f.loaded.__setitem__("ensemble_common", "/tmp/ensemble_common.py"), "m7", "main",
                    "C-RERUN", rerun=True)

    def test_rerun_missing_row_fails(self):
        self.defect(lambda f: f.rerun.pop("m6"), "m6", "main", "C-RERUN", rerun=True)

    def test_sacct_not_completed(self):
        def m(f):
            f.sacct[2][2] = "TIMEOUT"
        self.defect(m, "sacct", None, None)

    def test_fetch_rc_nonzero(self):
        def m(f):
            f.end_rc = 3
        self.defect(m, "receipts", None, None)

    def test_pilot_run_pass_all_false(self):
        self.defect(lambda f: f.files["main/pilot-run.json"].update(pass_all=False), "pilot-run", None, None)

    # --- --out is written all at once or not at all (KNOWN_ISSUES row 160)
    def main_rc(self, out):
        fetch, sub, _ = self.fx.write(self.d)
        return R.main(["--fetch", str(fetch), "--submit", str(sub), "--tables", str(TABLES), "--out", str(out)])

    def leftovers(self, out):
        return sorted(x.name for x in out.parent.iterdir() if x.name.startswith(f".{out.name}."))

    def test_out_is_written_whole_and_no_temp_remains(self):
        out = self.d / "o" / "readout.json"
        out.parent.mkdir()
        rc = self.main_rc(out)
        self.assertEqual(rc, 4)
        self.assertEqual(json.loads(out.read_text())["verdict"]["pilot"], "INCOMPLETE")
        self.assertEqual(self.leftovers(out), [])
        self.assertEqual(sorted(x.name for x in out.parent.iterdir()), ["readout.json"])

    def test_an_existing_out_is_refused_and_kept(self):
        out = self.d / "o" / "readout.json"
        out.parent.mkdir()
        out.write_text("earlier\n")
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as so:
            rc = self.main_rc(out)
        self.assertEqual(rc, 2)
        self.assertIn("REFUSED: cannot write --out", err.getvalue())
        self.assertEqual(so.getvalue(), "")
        self.assertEqual(out.read_text(), "earlier\n")
        self.assertEqual(self.leftovers(out), [])

    def failing(self, where):
        out = self.d / "o" / "readout.json"
        out.parent.mkdir()
        real_fdopen, real_link = R.os.fdopen, R.os.link

        class Half:
            def __init__(self, fh):
                self.fh = fh

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.fh.close()
                if where == "close" and exc[0] is None:
                    raise OSError(28, "No space left on device (test)")
                return False

            def write(self, text):
                self.fh.write(text[: len(text) // 2])
                self.fh.flush()
                if where == "write":
                    raise OSError(28, "No space left on device (test)")

        def fdopen(fd, *a, **k):
            return Half(real_fdopen(fd, *a, **k))

        def link(src, dst, *a, **k):
            if where == "link":
                raise OSError(5, "Input/output error (test)")
            return real_link(src, dst, *a, **k)

        with mock.patch.object(R.os, "fdopen", fdopen), mock.patch.object(R.os, "link", link), \
                redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as so:
            rc = self.main_rc(out)
        return rc, out, err.getvalue(), so.getvalue()

    def test_a_failed_write_close_or_link_leaves_nothing_and_refuses(self):
        base = self.d
        try:
            for where in ("write", "close", "link"):
                with self.subTest(where=where):
                    self.d = base / where
                    self.d.mkdir()
                    rc, out, err, so = self.failing(where)
                    self.assertEqual(rc, 2)
                    self.assertIn("REFUSED: cannot write --out", err)
                    self.assertEqual(so, "", "the verdict lines must not print after a failed write")
                    self.assertFalse(out.exists(), "a partial readout was left in place")
                    self.assertEqual(self.leftovers(out), [])
        finally:
            self.d = base


class RealFetchFormat(unittest.TestCase):
    """The parser against the REAL pilot_fetch.sh (its PW= line re-pointed to a temp tree, nothing else changed),
    with shims only for what the laptop lacks: sacct, GNU `stat -c %s` and `find -printf '%P\\t%s\\n'`."""

    def test_real_fetch_script_output_parses_to_the_same_verdict(self):
        d = Path(tempfile.mkdtemp(prefix="readout-real-"))
        old = R.PW
        try:
            fx = Fixture()
            fx.finish_sums()
            pw = d / "pw"
            for rel, obj in {**fx.blobs, **fx.files}.items():
                f = pw / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(obj if isinstance(obj, bytes) else json.dumps(obj).encode())
            for k, lines in fx.tails.items():
                f = pw / k
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("".join(l + "\n" for l in lines))
            for p in R.PASSES:
                (pw / f"{p}.jobid").write_text(JOBS[p] + "\n")
            (pw / "deploy").mkdir()
            (pw / "deploy" / "ignored.txt").write_text("deploy is pruned\n")
            src = (HERE.parent / "pilot-20261208" / "pilot_fetch.sh").read_text()
            line = "PW=/pscratch/sd/j/josephrb/ensemble-pilot-20261208\n"
            self.assertEqual(src.count(line), 1)
            script = d / "fetch.sh"
            script.write_text(src.replace(line, f"PW={pw}\n"))
            bin_ = d / "bin"
            bin_.mkdir()
            py = sys.executable
            sacct = "\n".join("|".join(r) for r in fx.sacct)
            shims = {
                "sacct": f"#!/bin/bash\ncat <<'X'\n{sacct}\nX\n",
                "stat": f'#!/bin/bash\n[ "$1" = -c ] && [ "$2" = %s ] || exit 9\nexec {py} -c "import os,sys;print(os.path.getsize(sys.argv[1]))" "$3"\n',
                "find": (f"#!/bin/bash\n[ \"$2 $3 $5 $6 $7 $8 $9\" = \"-path $1/deploy -o -type f -printf %P\\t%s\\n\" ] || exit 9\n"
                         f"exec {py} -c \"import os,sys\nr=sys.argv[1]\nfor a,ds,fs in os.walk(r):\n"
                         f" ds[:]=[x for x in ds if os.path.join(a,x)!=os.path.join(r,'deploy')]\n"
                         f" [print(os.path.relpath(os.path.join(a,f),r)+chr(9)+str(os.path.getsize(os.path.join(a,f)))) for f in fs]\" \"$1\"\n"),
            }
            for name, body in shims.items():
                (bin_ / name).write_text(body)
                (bin_ / name).chmod(0o755)
            env = {"PATH": f"{bin_}:/usr/bin:/bin:/sbin", "HOME": str(d)}
            fetch = d / "fetch-out"
            fetch.mkdir()
            with open(fetch / "s.out", "wb") as out:
                rc = subprocess.run(["/bin/bash", "-s", "fetch"], stdin=open(script), stdout=out, env=env).returncode
            self.assertEqual(rc, 0, (fetch / "s.out").read_text()[-2000:])
            (fetch / "s-rc.txt").write_text("0\n")
            text = (fetch / "s.out").read_text()
            self.assertNotIn("deploy is pruned", text)
            self.assertIn("== MANIFEST", text)
            (d / "other").mkdir()
            _, sub, _ = Fixture().write(d / "other")
            R.PW = str(pw)
            out = d / "readout.json"
            rc = R.main(["--fetch", str(fetch), "--submit", str(sub), "--tables", str(TABLES), "--out", str(out)])
            res = json.loads(out.read_text())
            self.assertEqual(rc, 4, json.dumps(res["verdict"]))
            self.assertEqual(res["verdict"], {"members 1-4": "PASS", "members 5-7": "INCOMPLETE", "pilot": "INCOMPLETE"})
        finally:
            R.PW = old
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main(verbosity=1)
