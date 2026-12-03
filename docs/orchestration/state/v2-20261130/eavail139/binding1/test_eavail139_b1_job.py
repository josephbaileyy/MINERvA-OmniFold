"""Harness for eavail139_b1_job.py: one case per pre-flight condition and per STOP trigger (the director, 12-01/12-02;
cov2d, 12-01). A stub stands in for eavail139_patch.py: each step's behaviour comes from a JSON file the test writes.

The module under test is $EAVAIL139_B1_JOB if set (the mutant harness points it at a mutated copy), else the
eavail139_b1_job.py beside this file. Likewise $EAVAIL139_B1_CONNECT (the connect script) and $EAVAIL139_B1_FILL
(fill_connect.py) for the TestConnectFill cases.
"""
import hashlib
import importlib.util
import json
import os
import platform
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = Path(os.environ.get("EAVAIL139_B1_JOB") or HERE / "eavail139_b1_job.py")
_spec = importlib.util.spec_from_file_location("eavail139_b1_job_under_test", MOD)
job = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(job)

STUB = r'''
import json, os, sys
plan = json.load(open(os.environ["B1_STUB_PLAN"]))
mode = sys.argv[1]
argv = sys.argv[2:]
name = {"copy": "copy", "npz": "A1", "bank": "A2", "detector": "A3", "size": "size", "check": "check"}[mode]
b = plan.get(name, {})
with open(os.environ["B1_STUB_LOG"], "a") as f:
    f.write(name + "\n")
def arg(k):
    return argv[argv.index(k) + 1]
body = {"mode": mode, "atime_changed": []}
reads = [{"path": "/x", "atime_changed": False}]
if mode == "copy":
    out = arg("--dst"); open(out, "w").write("payload"); body.update(dst=out, sha256="a" * 64)
    rec_path = out + ".eavail139.json"
elif mode == "npz":
    out = arg("--out"); open(out, "w").write("npz"); body.update(out=out, out_sha256="b" * 64)
    rec_path = out + ".eavail139.json"
elif mode in ("bank", "detector"):
    d = arg("--out-dir"); os.mkdir(d)
    key = "cv_sha256" if mode == "bank" else "source_receipt_sha256"
    body.update(out_dir=d, **{key: "c" * 64})
    rec_path = os.path.join(d, "cv.npz.eavail139.json" if mode == "bank" else "detector-dump.json.eavail139.json")
else:
    rec_path = None
rec = dict(body, reads=reads)
rec.update(b.get("receipt_over", {}))
for k in b.get("receipt_drop", []):
    rec.pop(k, None)
if "reads" in b:
    rec["reads"] = b["reads"]
if "read_atime" in b:
    rec["reads"] = [{"path": "/x", "atime_changed": b["read_atime"]}] if b["read_atime"] != "MISSING" else [{"path": "/x"}]
if rec_path and not b.get("no_receipt"):
    if b.get("receipt_link"):
        os.symlink("/nonexistent", rec_path)
    else:
        open(rec_path, "w").write(b.get("receipt_text") or json.dumps(rec))
body.update(b.get("body_over", {}))
for k in b.get("body_drop", []):
    body.pop(k, None)
if b.get("tamper"):
    t = b["tamper"]; open(t, "a").write(" ")
sys.stderr.write(b.get("stderr", ""))
sys.stdout.write(b.get("stdout") if "stdout" in b else json.dumps(body, sort_keys=True))
sys.exit(b.get("rc", 0))
'''


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


ROOT_OPENER_T = "ROOT TFile.Open (test opener)"


class Case(unittest.TestCase):
    def setUp(self):
        self.t = Path(os.path.realpath(tempfile.mkdtemp(prefix="b1-")))
        self.addCleanup(shutil.rmtree, self.t, True)
        t = self.t
        self.root = t / "pscratch"
        self.ns = self.root / "ns"
        self.out = self.ns / "out"
        self.out.mkdir(parents=True)
        prot_dir = t / "cov2d"
        prot_dir.mkdir()
        self.prot = [str(prot_dir / "a.npz"), str(prot_dir / "b_dir"), str(prot_dir / "absent.npz")]
        Path(self.prot[0]).write_bytes(b"PROTECTED")
        Path(self.prot[1]).mkdir()
        self.pl = t / "protected-list.txt"
        self.pl.write_text("# list\n" + "".join(p + "\n" for p in self.prot))
        code = t / "code"
        code.mkdir()
        (code / "tool.py").write_text(STUB)
        (code / "lib.py").write_text("x = 1\n")
        self.inp = t / "inputs"
        self.inp.mkdir()
        for n in ("bkg.npz", "ofi.npz", "omni.root"):
            (self.inp / n).write_text(n)
        o, i = str(self.out), str(self.inp)
        a1 = f"{o}/v2.npz"
        steps = [
            {"name": "copy", "argv": ["copy", "--dst", f"{o}/bkg.npz"], "inputs": [f"{i}/bkg.npz"],
             "outputs": [f"{o}/bkg.npz"], "receipt": f"{o}/bkg.npz.eavail139.json", "out_field": "sha256",
             "pins": None},
            {"name": "A1", "argv": ["npz", "--out", a1], "inputs": [f"{i}/ofi.npz", f"{i}/omni.root"],
             "outputs": [a1, f"{o}/pins-A1.json"], "receipt": a1 + ".eavail139.json", "out_field": "out_sha256",
             "pins": {f"{i}/ofi.npz": "0" * 64}, "pins_file": f"{o}/pins-A1.json"},
            {"name": "A2", "argv": ["bank", "--out-dir", f"{o}/bank_v2"], "inputs": [f"{i}/omni.root"],
             "outputs": [f"{o}/bank_v2"], "receipt": f"{o}/bank_v2/cv.npz.eavail139.json",
             "out_field": "cv_sha256", "pins": None},
            {"name": "A3", "argv": ["detector", "--out-dir", f"{o}/det_v2"], "inputs": [a1],
             "outputs": [f"{o}/det_v2", f"{o}/pins-A3.json"],
             "receipt": f"{o}/det_v2/detector-dump.json.eavail139.json", "out_field": "source_receipt_sha256",
             "consumes": [{"step": "A1", "out": a1}], "pins": {a1: {"receipt": a1 + ".eavail139.json"}},
             "pins_file": f"{o}/pins-A3.json"},
            {"name": "size", "argv": ["size"], "inputs": [a1], "outputs": [], "consumes": [{"step": "A1", "out": a1}],
             "pins": None},
            {"name": "check", "argv": ["check"], "inputs": [a1, f"{o}/bank_v2/cv.npz"], "outputs": [f"{o}/pins-check.json"],
             "consumes": [{"step": "A1", "out": a1}, {"step": "A2", "field": "out_dir", "out": f"{o}/bank_v2"}],
             "pins": {a1: {"receipt": a1 + ".eavail139.json"},
                      f"{o}/bank_v2/cv.npz": {"from_step": "A2", "field": "cv_sha256"}},
             "pins_file": f"{o}/pins-check.json"},
        ]
        self.plan_path = t / "plan.json"
        self.log_path = t / "stub.log"
        self.root_in = str(self.inp / "omni.root")
        self.cfg = {"schema": "eavail139-b1/2", "ns": str(self.ns), "out": o, "deploy": str(code),
                    "pscratch_root": str(self.root), "compute_host_prefix": "nid", "python": sys.executable,
                    "python_version": platform.python_version(),
                    "tool": str(code / "tool.py"), "tool_cwd": str(code),
                    "env": {"B1_STUB_PLAN": str(self.plan_path), "B1_STUB_LOG": str(self.log_path)},
                    "protected": self.prot, "protected_list_file": str(self.pl),
                    "protected_list_sha256": sha(self.pl),
                    "code": {str(code / "tool.py"): sha(code / "tool.py"), str(code / "lib.py"): sha(code / "lib.py")},
                    "steps": steps, "root_unprotected_inputs": [self.root_in], "root_opener": ROOT_OPENER_T}
        self.plan = {}
        self.env = {"SLURM_JOB_ID": "123"}
        self.host = "nid001234"

    def run_job(self):
        self.plan_path.write_text(json.dumps(self.plan))
        cp = self.t / "config.json"
        if cp.exists():
            cp.unlink()
        cp.write_text(json.dumps(self.cfg))
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = job.main([str(cp)], env=self.env, host=self.host)
        self.stdout = buf.getvalue()
        return rc

    def ran(self):
        return self.log_path.read_text().split() if self.log_path.exists() else []

    def stop_text(self):
        p = Path(self.cfg["out"]) / "STOP.txt"
        return p.read_text() if p.exists() else ""

    def assertStop(self, rc, code, pattern, ran=None):
        self.assertEqual(rc, code, self.stdout)
        self.assertRegex(self.stop_text(), pattern)
        self.assertIn("[STOP]", self.stdout)
        self.assertNotIn("RESULT ok", self.stdout)
        self.assertFalse((self.out / "SHA256SUMS").exists())
        if ran is not None:
            self.assertEqual(self.ran(), ran)


class TestClean(Case):
    def test_a_clean_run_runs_every_step_in_order_and_prints_result(self):
        rc = self.run_job()
        self.assertEqual(rc, 0, self.stdout)
        self.assertEqual(self.ran(), ["copy", "A1", "A2", "A3", "size", "check"])
        self.assertIn("RESULT ok copy A1 A2 A3 size check", self.stdout)
        sums = (self.out / "SHA256SUMS").read_text()
        self.assertIn("preflight.json", sums)
        self.assertIn("A1.stdout.txt", sums)
        self.assertEqual(json.loads((self.out / "pins-A3.json").read_text()),
                         {str(self.out / "v2.npz"): {"receipt": str(self.out / "v2.npz.eavail139.json")}})
        self.assertEqual(json.loads((self.out / "pins-check.json").read_text()),
                         {str(self.out / "v2.npz"): {"receipt": str(self.out / "v2.npz.eavail139.json")},
                          str(self.out / "bank_v2" / "cv.npz"): "c" * 64})
        pf = json.loads((self.out / "preflight.json").read_text())
        self.assertEqual([r["path"] for r in pf["protected_lstat"]], self.prot)
        self.assertFalse(pf["protected_lstat"][2]["exists"])

    def test_the_driver_never_opens_a_protected_path(self):
        real, seen = os.open, []

        def spy(p, *a, **k):
            seen.append(os.fspath(p))
            return real(p, *a, **k)
        job.os.open = spy
        try:
            self.assertEqual(self.run_job(), 0, self.stdout)
        finally:
            job.os.open = real
        self.assertTrue(seen)
        for p in self.prot:
            self.assertFalse(any(s == p or s.startswith(p + "/") for s in seen), p)


class TestPreflight(Case):
    def refused(self, pattern):
        rc = self.run_job()
        self.assertStop(rc, job.PREFLIGHT, pattern, ran=[])

    def test_p8_another_python_version(self):
        self.cfg["python_version"] = "3.11.14" if platform.python_version() != "3.11.14" else "3.11.13"
        self.refused("P8 python .* is not 3.11")

    def test_p8_another_interpreter(self):
        self.cfg["python"] = "/nonexistent/bin/python3"
        self.refused("P8 the driver runs under .*, not /nonexistent/bin/python3")

    def test_p5_outside_a_slurm_job(self):
        self.env = {}
        self.refused("P5 not inside a Slurm job")

    def test_p5_on_a_login_node(self):
        self.host = "login31"
        self.refused("P5 host 'login31' is not a compute node")

    def test_p1_a_protected_symlink(self):
        os.symlink(self.prot[0], self.prot[2])
        self.refused("P1 protected .*absent.npz is a symlink")

    def test_p1_an_lstat_error_other_than_enoent(self):
        real = job.os.lstat

        def eacces(p, *a, **k):
            if os.fspath(p) == self.prot[1]:
                raise PermissionError(13, "denied")
            return real(p, *a, **k)
        job.os.lstat = eacces
        try:
            self.refused("P1 protected .*b_dir: lstat failed")
        finally:
            job.os.lstat = real

    def test_p7_the_namespace_under_the_directory_of_a_listed_file(self):
        held = self.root / "held.npz"
        held.write_bytes(b"P")
        self.prot.append(str(held))
        self.pl.write_text("".join(p + "\n" for p in self.prot))
        self.cfg.update(protected=self.prot, protected_list_sha256=sha(self.pl))
        self.refused("P7 the namespace .* is under the directory that holds the listed file .*held.npz")

    def test_p6_the_list_file_at_another_sha(self):
        self.cfg["protected_list_sha256"] = "0" * 64
        self.refused("P6 .* is not at its configured sha256")

    def test_p6_the_list_file_naming_other_paths(self):
        self.pl.write_text("".join(p + "\n" for p in self.prot[:2]))
        self.cfg["protected_list_sha256"] = sha(self.pl)
        self.refused("P6 the protected-list file does not name exactly")

    def test_p3_a_code_file_that_is_a_symlink(self):
        code = Path(self.cfg["deploy"])
        (code / "lib.py").unlink()
        os.symlink(code / "tool.py", code / "lib.py")
        self.refused("P2 code file .*lib.py: is not its realpath")

    def test_p3_a_code_file_with_two_links(self):
        code = Path(self.cfg["deploy"])
        os.link(code / "lib.py", self.t / "second-link")
        self.refused("P3 code file .*lib.py: not a regular file with one link")

    def test_p3_a_code_file_at_another_sha(self):
        code = Path(self.cfg["deploy"])
        (code / "lib.py").write_text("x = 2\n")
        self.refused("P3 code file .*lib.py: not at its configured sha256")

    def test_p2_a_relative_path(self):
        self.cfg["steps"][1]["inputs"][0] = "inputs/ofi.npz"
        self.refused("P2 A1 input 'inputs/ofi.npz': not an absolute path")

    def test_p2_a_double_slash(self):
        self.cfg["steps"][1]["inputs"][0] = str(self.inp) + "//ofi.npz"
        self.refused("P2 A1 input .*: contains '//'")

    def test_p2_a_symlink_in_a_component(self):
        os.symlink(self.inp, self.t / "alias")
        self.cfg["steps"][1]["inputs"][1] = str(self.t / "alias" / "omni.root")
        self.refused("P2 A1 input .*alias/omni.root: is not its realpath")

    def test_p4_the_namespace_off_pscratch(self):
        self.cfg["pscratch_root"] = str(self.t / "elsewhere")
        self.refused("P4 the namespace .* is not under")

    def test_p4_the_output_dir_outside_the_namespace(self):
        other = self.t / "other_out"
        other.mkdir()
        self.cfg["out"] = str(other)
        self.refused("P4 the output dir .* is not under the namespace")

    def test_p4_a_non_empty_output_dir(self):
        (self.out / "stale").write_text("x")
        self.assertEqual(self.run_job(), job.PREFLIGHT, self.stdout)
        self.assertIn("P4 the output dir", self.stdout)
        self.assertEqual(self.ran(), [])

    def test_p4_an_output_outside_the_output_dir(self):
        self.cfg["steps"][0]["outputs"] = [str(self.ns / "bkg.npz")]
        self.refused("P4 copy output .* is not under")

    def test_p4_a_planned_output_already_present(self):
        target = self.ns / "pre"
        target.mkdir()
        self.cfg["out"] = str(target)
        self.cfg["steps"][0]["outputs"] = [str(target / "bkg.npz")]
        self.cfg["steps"][0]["receipt"] = str(target / "bkg.npz.eavail139.json")
        real = job.os.path.lexists
        job.os.path.lexists = lambda p: True if os.fspath(p) == str(target / "bkg.npz") else real(p)
        try:
            self.refused("P4 copy output .*bkg.npz already exists")
        finally:
            job.os.path.lexists = real

    def test_p4_a_receipt_outside_the_output_dir(self):
        self.cfg["steps"][0]["receipt"] = str(self.ns / "r.json")
        self.refused("P4 copy receipt .* is not under")


class TestStops(Case):
    def test_exit_5_writes_the_cov2d_lines_verbatim_and_stops(self):
        lines = "[REFUSED] x\n[LEFT-IN-PLACE] /p/a.partial\n[LEFT-IN-PLACE] /p/b.partial\n[COV2D] a possible event\n"
        self.plan = {"A1": {"rc": 5, "stderr": lines}}
        rc = self.run_job()
        self.assertStop(rc, job.COV2D, "exit 5", ran=["copy", "A1"])
        self.assertEqual((self.out / "STOP-COV2D.txt").read_text(),
                         "[LEFT-IN-PLACE] /p/a.partial\n[LEFT-IN-PLACE] /p/b.partial\n[COV2D] a possible event\n")

    def test_exit_1_lists_the_namespace_first_and_stops(self):
        self.plan = {"A2": {"rc": 1, "stderr": "Traceback\nOSError: EIO\n"}}
        rc = self.run_job()
        self.assertStop(rc, job.OSERR, "outputs are unknown", ran=["copy", "A1", "A2"])
        listing = json.loads((self.out / "NS-LISTING.json").read_text())
        self.assertIn(str(self.out / "bank_v2"), [r["path"] for r in listing])

    def test_an_atime_line_stops_even_with_a_clean_receipt(self):
        self.plan = {"A1": {"stderr": "[ATIME] atime changed during these reads (report to cov2d): ['/x']\n"}}
        rc = self.run_job()
        self.assertStop(rc, job.STOP, r"A1: \[ATIME\]", ran=["copy", "A1"])

    def test_a_refusal_exit_stops(self):
        self.plan = {"copy": {"rc": 3, "stderr": "[REFUSED] something\n"}}
        self.assertStop(self.run_job(), job.STOP, "copy: the tool exited 3", ran=["copy"])

    def test_stdout_that_is_not_json_stops(self):
        self.plan = {"A2": {"stdout": "not json"}}
        self.assertStop(self.run_job(), job.STOP, "A2: stdout is not one JSON object", ran=["copy", "A1", "A2"])

    def test_stdout_atime_changed_not_empty_stops(self):
        self.plan = {"size": {"body_over": {"atime_changed": ["/x"]}}}
        self.assertStop(self.run_job(), job.STOP, "size: stdout's atime_changed is", ran=["copy", "A1", "A2", "A3", "size"])

    def test_stdout_without_atime_changed_stops(self):
        self.plan = {"check": {"body_drop": ["atime_changed"]}}
        self.assertStop(self.run_job(), job.STOP, "check: stdout's atime_changed is None")

    def test_a_missing_receipt_stops(self):
        self.plan = {"copy": {"no_receipt": True}}
        self.assertStop(self.run_job(), job.STOP, "the receipt .* is missing", ran=["copy"])

    def test_a_receipt_that_is_a_symlink_stops(self):
        self.plan = {"copy": {"receipt_link": True}}
        self.assertStop(self.run_job(), job.STOP, "is not a regular file", ran=["copy"])

    def test_a_receipt_that_is_not_json_stops(self):
        self.plan = {"A1": {"receipt_text": "{oops"}}
        self.assertStop(self.run_job(), job.STOP, "is not JSON", ran=["copy", "A1"])

    def test_a_receipt_atime_changed_list_not_empty_stops(self):
        self.plan = {"A2": {"receipt_over": {"atime_changed": ["/x"]}}}
        self.assertStop(self.run_job(), job.STOP, r"atime_changed is \['/x'\], not its exempt ROOT reads \[\]")

    def test_a_receipt_without_atime_changed_stops(self):
        self.plan = {"A2": {"receipt_drop": ["atime_changed"]}}
        self.assertStop(self.run_job(), job.STOP, "atime_changed is None, not")

    def test_a_read_whose_atime_moved_stops(self):
        self.plan = {"A3": {"read_atime": True}}
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is True", ran=["copy", "A1", "A2", "A3"])

    def test_a_read_whose_atime_is_unobserved_stops(self):
        self.plan = {"A3": {"read_atime": None}}
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is None")

    def test_a_read_without_atime_changed_stops(self):
        self.plan = {"A1": {"read_atime": "MISSING"}}
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is None")

    def test_a_receipt_with_no_reads_stops(self):
        self.plan = {"copy": {"receipt_over": {"reads": []}}}
        self.assertStop(self.run_job(), job.STOP, "has no reads")

    def test_v_f_the_receipt_digest_differs_from_the_printed_one(self):
        self.plan = {"A1": {"receipt_over": {"out_sha256": "e" * 64}}}
        self.assertStop(self.run_job(), job.STOP, "out_sha256 .* is not the step's printed", ran=["copy", "A1"])

    def test_v_f_the_printed_digest_missing(self):
        self.plan = {"A2": {"body_drop": ["cv_sha256"]}}
        self.assertStop(self.run_job(), job.STOP, "cv_sha256 .* is not the step's printed")

    def test_v_f_a_receipt_changed_before_it_is_consumed(self):
        self.plan = {"A2": {"tamper": str(self.out / "v2.npz.eavail139.json")}}
        self.assertStop(self.run_job(), job.STOP, "A3: .*v2.npz.eavail139.json changed since A1 wrote it",
                        ran=["copy", "A1", "A2"])

    def test_v_g_a_receipt_out_that_is_not_the_planned_path(self):
        self.plan = {"A1": {"receipt_over": {"out": "v2.npz"}}}
        self.assertStop(self.run_job(), job.STOP, "A3: .*'s out 'v2.npz' is not the planned", ran=["copy", "A1", "A2"])

    def test_the_bank_pin_handed_off_must_be_a_sha256(self):
        self.plan = {"A2": {"receipt_over": {"cv_sha256": "not-a-sha"}, "body_over": {"cv_sha256": "not-a-sha"}}}
        self.assertStop(self.run_job(), job.STOP, "check: A2's cv_sha256 'not-a-sha' is not a sha256",
                        ran=["copy", "A1", "A2", "A3", "size"])
        self.assertFalse((self.out / "pins-check.json").exists())

    def test_a_handed_off_pin_needs_its_step_consumed(self):
        self.cfg["steps"][5]["consumes"] = [{"step": "A1", "out": str(self.out / "v2.npz")}]
        self.assertStop(self.run_job(), job.STOP, "check: the pin for .*cv.npz needs A2's checked receipt",
                        ran=["copy", "A1", "A2", "A3", "size"])

    def test_v_g_the_bank_receipt_out_dir_that_is_not_the_planned_path(self):
        self.plan = {"A2": {"receipt_over": {"out_dir": "/elsewhere"}}}
        self.assertStop(self.run_job(), job.STOP, "check: .*'s out_dir '/elsewhere' is not the planned",
                        ran=["copy", "A1", "A2", "A3", "size"])

    def test_v_f_the_bank_receipt_changed_before_check_consumes_it(self):
        self.plan = {"size": {"tamper": str(self.out / "bank_v2" / "cv.npz.eavail139.json")}}
        self.assertStop(self.run_job(), job.STOP, "check: .*cv.npz.eavail139.json changed since A2 wrote it",
                        ran=["copy", "A1", "A2", "A3", "size"])

    def test_a_consumer_whose_producer_did_not_run_clean_stops(self):
        self.cfg["steps"][3]["consumes"] = [{"step": "never", "out": "/x"}]
        self.assertStop(self.run_job(), job.STOP, "A3: needs never's receipt", ran=["copy", "A1", "A2"])


class TestWrites(unittest.TestCase):
    def test_the_driver_never_writes_through_a_link_or_over_a_file(self):
        with tempfile.TemporaryDirectory() as t:
            target = Path(t) / "protected.npz"
            target.write_bytes(b"PROTECTED")
            link = Path(t) / "STOP.txt"
            link.symlink_to(target)
            with self.assertRaises(OSError):
                job.write_new(str(link), "x")
            self.assertEqual(target.read_bytes(), b"PROTECTED")
            plain = Path(t) / "steps.json"
            plain.write_text("old")
            with self.assertRaises(FileExistsError):
                job.write_new(str(plain), "new")
            self.assertEqual(plain.read_text(), "old")


class TestConfig(unittest.TestCase):
    def test_a_config_of_another_schema_refuses(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "c.json"
            p.write_text(json.dumps({"schema": "other"}))
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(job.main([str(p)], env={"SLURM_JOB_ID": "1"}, host="nid1"), job.USAGE)


def st4(atime, **over):
    d = {"atime_ns": atime, "ctime_ns": 2, "dev": 3, "ino": 4, "mtime_ns": 5, "size": 6}
    d.update(over)
    return d


class TestRootAtime(Case):
    """Amendment 2 (the director, 12-02): a ROOT read of a DECLARED unprotected omnifile may move atime, recorded; nothing
    else may. Each case below is the one a named mutant must fail."""

    def root_read(self, path=None, opener=None, after_over=None, moved=True):
        return {"path": path or self.root_in, "opener": opener or ROOT_OPENER_T, "atime_changed": moved,
                "before": st4(100), "after": st4(200 if moved else 100, **(after_over or {}))}

    def plan_a1(self, read, receipt_list=None, stdout_list=None):
        noat = {"path": str(self.inp / "ofi.npz"), "opener": "O_NOATIME fd", "atime_changed": False,
                "before": st4(1), "after": st4(1)}
        lst = [read["path"]] if read["atime_changed"] else []
        self.plan = {"A1": {"reads": [noat, read],
                            "receipt_over": {"atime_changed": lst if receipt_list is None else receipt_list},
                            "body_over": {"atime_changed": lst if stdout_list is None else stdout_list}}}

    def test_a_declared_root_input_whose_atime_moved_passes_and_is_recorded(self):
        self.plan_a1(self.root_read())
        rc = self.run_job()
        self.assertEqual(rc, 0, self.stdout)
        self.assertIn("RESULT ok copy A1 A2 A3 size check", self.stdout)
        steps = json.loads((self.out / "steps.json").read_text())
        a1 = [s for s in steps if s["step"] == "A1"][0]
        self.assertEqual(a1["root_atime_moved"], [{"path": self.root_in, "opener": ROOT_OPENER_T,
                                                   "atime_ns_before": 100, "atime_ns_after": 200}])
        self.assertIn(f"[b1] A1: ROOT input atime moved (recorded; declared unprotected): {self.root_in} 100 -> 200",
                      self.stdout)
        self.assertNotIn("root_atime_moved", json.dumps([s for s in steps if s["step"] != "A1"]))

    def test_a_declared_root_input_whose_atime_did_not_move_records_nothing(self):
        self.plan_a1(self.root_read(moved=False))
        self.assertEqual(self.run_job(), 0, self.stdout)
        self.assertNotIn("root_atime_moved", (self.out / "steps.json").read_text())

    def test_a_protected_path_is_never_exempt_even_if_declared(self):
        self.cfg["root_unprotected_inputs"] = [self.root_in, self.prot[0]]
        self.plan_a1(self.root_read(path=self.prot[0]))
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is True", ran=["copy", "A1"])

    def test_a_declared_path_under_a_protected_directory_is_never_exempt(self):
        under = self.prot[1] + "/omni.root"      # self.prot[1] is a protected DIRECTORY (cov2d, 12-02: FLUXU)
        self.cfg["root_unprotected_inputs"] = [self.root_in, under]
        self.plan_a1(self.root_read(path=under))
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is True", ran=["copy", "A1"])

    def test_a_sibling_of_a_protected_directory_is_still_exempt(self):
        sib = self.prot[1] + "2/omni.root"       # b_dir2 is not under b_dir
        self.cfg["root_unprotected_inputs"] = [self.root_in, sib]
        self.plan_a1(self.root_read(path=sib))
        self.assertEqual(self.run_job(), 0, self.stdout)
        self.assertIn(sib, (self.out / "steps.json").read_text())

    def test_the_same_basename_in_another_directory_is_not_exempt(self):
        other = self.t / "elsewhere"
        other.mkdir()
        self.plan_a1(self.root_read(path=str(other / "omni.root")))
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is True", ran=["copy", "A1"])

    def test_a_path_that_only_starts_with_a_declared_one_is_not_exempt(self):
        self.plan_a1(self.root_read(path=self.root_in + ".old"))
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is True", ran=["copy", "A1"])

    def test_a_guarded_field_change_stops_even_on_a_declared_root_input(self):
        for k in ("mtime_ns", "ctime_ns", "size", "ino", "dev"):
            with self.subTest(field=k):
                for f in self.out.iterdir():
                    shutil.rmtree(f) if f.is_dir() else f.unlink()
                if self.log_path.exists():
                    self.log_path.unlink()
                self.plan_a1(self.root_read(after_over={k: 999}))
                self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is True", ran=["copy", "A1"])

    def test_another_opener_is_not_exempt(self):
        self.plan_a1(self.root_read(opener="O_NOATIME fd"))
        self.assertStop(self.run_job(), job.STOP, "a read's atime_changed is True", ran=["copy", "A1"])

    def test_the_receipt_list_must_name_exactly_the_exempt_reads(self):
        self.plan_a1(self.root_read(), receipt_list=[])
        self.assertStop(self.run_job(), job.STOP, "not its exempt ROOT reads", ran=["copy", "A1"])

    def test_stdout_must_agree_with_the_receipt(self):
        self.plan_a1(self.root_read(), stdout_list=[])
        self.assertStop(self.run_job(), job.STOP, "is not the receipt's", ran=["copy", "A1"])

    def test_a_step_without_a_receipt_may_not_report_a_move(self):
        self.plan = {"size": {"body_over": {"atime_changed": [self.root_in]}}}
        self.assertStop(self.run_job(), job.STOP, "has no receipt to check it against",
                        ran=["copy", "A1", "A2", "A3", "size"])

    def test_a_config_without_the_root_keys_refuses(self):
        for drop in ("root_unprotected_inputs", "root_opener"):
            with self.subTest(drop=drop):
                cfg = dict(self.cfg)
                cfg.pop(drop)
                self.cfg = cfg
                self.assertEqual(self.run_job(), job.USAGE, self.stdout)
                self.setUp()


_mspec = importlib.util.spec_from_file_location(
    "make_config_under_test", Path(os.environ.get("EAVAIL139_B1_MAKE_CONFIG") or HERE / "make_config.py"))
make_config = importlib.util.module_from_spec(_mspec)
_mspec.loader.exec_module(make_config)


class TestMakeConfigClash(unittest.TestCase):
    """make_config.py refuses a declared ROOT input that is a protected path or lies under one (cov2d, 12-02)."""

    def test_a_path_under_a_protected_directory_clashes(self):
        for q in ("/p/cov2d/dir", "/p/cov2d/dir/"):
            with self.subTest(q=q):
                self.assertEqual(make_config.protected_clash(["/p/cov2d/dir/x.root", "/p/ok.root"], [q]),
                                 ["/p/cov2d/dir/x.root"])

    def test_an_exact_protected_path_clashes(self):
        self.assertEqual(make_config.protected_clash(["/p/a.root"], ["/p/a.root"]), ["/p/a.root"])

    def test_a_sibling_directory_does_not_clash(self):
        self.assertEqual(make_config.protected_clash(["/p/cov2d/dir2/x.root", "/p/cov2d/dirx.root"], ["/p/cov2d/dir"]), [])

    def test_the_three_declared_omnifiles_do_not_clash_with_the_bound_protected_list(self):
        prot = [ln.strip() for ln in (HERE / "protected-list.txt").read_text().splitlines()
                if ln.strip() and not ln.startswith("#")]
        cfg = json.loads((HERE / "config.json").read_text())
        self.assertEqual(len(prot), 36)
        self.assertEqual(make_config.protected_clash(cfg["root_unprotected_inputs"], prot), [])


CONNECT = Path(os.environ.get("EAVAIL139_B1_CONNECT") or HERE / "eavail139_b1_connect.sh")
SBT_REAL = HERE / "eavail139_b1.sbatch.template"
_fspec = importlib.util.spec_from_file_location(
    "fill_connect_under_test", Path(os.environ.get("EAVAIL139_B1_FILL") or HERE / "fill_connect.py"))
fill_connect = importlib.util.module_from_spec(_fspec)
_fspec.loader.exec_module(fill_connect)
fill_connect.HERE, fill_connect.TEMPLATE = HERE, HERE / "eavail139_b1_connect.template.sh"  # a mutant copy runs elsewhere


def connect_value(text, name):
    """The value of a top-level NAME=value line in the connect script; exactly one such line must exist."""
    import re
    hits = re.findall(rf"^{name}=(\S+)$", text, re.M)
    if len(hits) != 1:
        raise AssertionError(f"{name}= occurs {len(hits)} times in {CONNECT.name}")
    return hits[0]


class TestConnectFill(unittest.TestCase):
    """The 2026-12-02 refusal: connect :122 substituted pinned sha VALUES, so the job template kept __JOB_SHA__."""

    def test_the_runtime_sed_fills_the_real_bound_template_completely(self):
        # (c): the connect's own sed block at :121-123, run through bash on the REAL sbatch template
        import re
        import subprocess
        text = CONNECT.read_text()
        lines = text.split("\n")
        start = [i for i, ln in enumerate(lines) if ln.startswith('  sed -e "s|__LIMIT__|')]
        self.assertEqual(len(start), 1, "the runtime sed block's first line")
        end = [i for i in range(start[0], len(lines)) if '"$SBT" > "$OUT/$NAME.sbatch"' in lines[i]]
        self.assertTrue(end, "the runtime sed block's last line")
        block = "\n".join(lines[start[0]:end[0] + 1])
        v = {k: connect_value(text, k) for k in ("JOB_SHA", "CONFIG_SHA", "PL_SHA", "LIMIT", "NS", "PYTHON", "B", "NAME")}
        with tempfile.TemporaryDirectory() as t:
            script = "\n".join([f"{k}={v[k]}" for k in v] + [
                f"SBT={SBT_REAL}", f"OUT={t}", "M=" + "ab" * 20,
                'refuse() { echo "REFUSED: $2"; exit "$1"; }', block, "exit 0"])
            r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            filled = (Path(t) / f"{v['NAME']}.sbatch").read_text()
        left = sorted(set(re.findall(r"__[A-Z_]*__", filled)))
        self.assertEqual(left, [], f"unfilled placeholders: {left}")
        for k, f in (("JOB_SHA", "eavail139_b1_job.py"), ("CONFIG_SHA", "config.json"),
                     ("PL_SHA", "protected-list.txt")):
            self.assertIn(f"{v[k]} {v['B']}/{f}", filled.replace("  ", " "), f"{k} is not filled into the sha256sum -c line")

    def test_the_connect_is_its_template_plus_exactly_the_four_pins(self):
        # (b): a positive diff against the template, not an absence grep
        errors = fill_connect.check(CONNECT.read_text(), fill_connect.TEMPLATE.read_text(), fill_connect.shas())
        self.assertEqual(errors, [])

    def test_the_fill_tool_refuses_a_placeholder_outside_its_allowed_lines(self):
        t = fill_connect.TEMPLATE.read_text()
        with self.assertRaises(fill_connect.Refused):
            fill_connect.fill(t + "\necho __JOB_SHA__\n", fill_connect.shas())
        with self.assertRaises(fill_connect.Refused):
            fill_connect.fill(t.replace("SBT_SHA=__SBT_SHA__", "SBT_SHA=__SBT_SHA__ "), fill_connect.shas())

    def test_the_fill_tool_rewrites_only_the_four_assignment_lines(self):
        t = fill_connect.TEMPLATE.read_text()
        f = fill_connect.fill(t, fill_connect.shas())
        changed = [i for i, (a, b) in enumerate(zip(t.split("\n"), f.split("\n"))) if a != b]
        self.assertEqual(len(changed), 4)
        self.assertEqual(fill_connect.check(f, t, fill_connect.shas()), [])

    def test_the_check_rejects_the_old_global_fill(self):
        # the 02:05Z defect itself: every occurrence replaced, runtime sed patterns included
        t, v = fill_connect.TEMPLATE.read_text(), fill_connect.shas()
        bad = t
        for k in fill_connect.FILES:
            bad = bad.replace(f"__{k}_SHA__", v[k])
        self.assertNotIn("__JOB_SHA__", bad)
        self.assertNotEqual(fill_connect.check(bad, t, v), [])


class TestFetchGate(unittest.TestCase):
    """The 2026-12-03 rc 7: the fetch's COMPLETED gate wanted QOS "regular", and sacct recorded "regular_1" for job
    62487548. The director's ruling: accept exactly the declared QOS and Perlmutter's recorded spelling of it
    (2d-unfolding/ibub/ibub_readout.py:421). Each case runs the connect's OWN gate block through bash."""
    JID, NAME = "62487548", "eav139_b1"
    TAIL = "|3334|billing=256,cpu=256,energy=1087853,mem=487802M,node=1|{qos}|m3246"

    def gate(self, row):
        import subprocess
        lines = CONNECT.read_text().split("\n")
        end = [i for i, ln in enumerate(lines) if '|| refuse 7 "job $JID is not one COMPLETED 0:0' in ln]
        self.assertEqual(len(end), 1, "the fetch gate's last line")
        start = [i for i in range(end[0], -1, -1) if lines[i].startswith("  python3 -I -B -c '")]
        self.assertTrue(start, "the fetch gate's first line")
        block = "\n".join(lines[start[0]:end[0] + 1])
        self.assertIn("rows[0][6]", block)
        with tempfile.TemporaryDirectory() as t:
            Path(t, "sacct-job.txt").write_text(row + "\n")
            script = "\n".join([f"OUT={t}", f"JID={self.JID}", f"NAME={self.NAME}",
                                'refuse() { echo "REFUSED: $2"; exit "$1"; }', block, "exit 0"])
            r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        return r.returncode, r.stdout

    def row(self, qos, state="COMPLETED", account="m3246"):
        return f"{self.JID}|{self.NAME}|{state}|0:0" + self.TAIL.format(qos=qos).replace("|m3246", f"|{account}")

    def test_the_fetch_gate_accepts_the_recorded_regular_1_row(self):
        # 62487548's row, verbatim from receipts/fetch-run2-20261203/fetch-run2-20261203/sacct-job.txt (#1673)
        row = "62487548|eav139_b1|COMPLETED|0:0|3334|billing=256,cpu=256,energy=1087853,mem=487802M,node=1|regular_1|m3246"
        self.assertEqual(self.gate(row), (0, ""))

    def test_the_fetch_gate_accepts_regular(self):
        self.assertEqual(self.gate(self.row("regular")), (0, ""))

    def test_the_fetch_gate_refuses_regular_2(self):
        rc, out = self.gate(self.row("regular_2"))
        self.assertEqual(rc, 7, out)
        self.assertIn("REFUSED: job 62487548 is not one COMPLETED 0:0 regular m3246", out)

    def test_the_fetch_gate_refuses_regular_x(self):
        rc, out = self.gate(self.row("regular_x"))
        self.assertEqual(rc, 7, out)

    def test_the_fetch_gate_still_refuses_a_wrong_account_or_state(self):
        self.assertEqual(self.gate(self.row("regular_1", account="m9999"))[0], 7)
        self.assertEqual(self.gate(self.row("regular_1", state="FAILED"))[0], 7)


if __name__ == "__main__":
    unittest.main()
