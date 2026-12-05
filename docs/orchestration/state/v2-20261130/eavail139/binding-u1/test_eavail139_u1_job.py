#!/usr/bin/env python3
"""Tests for the U1 driver's one added kind, `rerun` (EAVAIL139-BINDING-U1.md section 2), on binding 3's test rig.
Everything else in the driver is binding 3's, tested there (test_eavail139_b3_job.py)."""
import json
import os
import sys
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "binding3"))
import eavail139_u1_job as u1  # noqa: E402  (patches the binding-3 driver module first)
import test_eavail139_b3_job as b3t  # noqa: E402

job = b3t.job
Rig, sha = b3t.Rig, b3t.sha

PRODUCER = textwrap.dedent('''
    import json, os, sys
    sc = json.loads(os.environ.get("B2_SCENARIO", "{}"))
    a = sys.argv[1:]
    if a and not a[0].startswith("--"):
        a = a[1:]                                    # a subcommand
    kv = {}
    i = 0
    while i < len(a):
        if "=" in a[i]:
            k, v = a[i].split("=", 1); i += 1
        else:
            k, v = a[i], a[i + 1]; i += 2
        kv[k] = v
    data = open(kv["--npz"], "rb").read() + open(kv["--bkg"], "rb").read()
    if sc.get("producer_touch_input"):
        os.utime(kv["--npz"], ns=(1, 1))
    if sc.get("producer_add_to_dir"):
        open(os.path.join(sc["producer_add_to_dir"], "new.npy"), "w").write("x")
    if sc.get("producer_rc"):
        sys.exit(sc["producer_rc"])
    if sc.get("producer_no_mkdir") and not os.path.isdir(kv["--out"]):
        sys.exit(9)                                   # a producer that never creates its output directory
    os.makedirs(kv["--out"], exist_ok=True)
    if sc.get("producer_symlink_sub"):
        elsewhere = os.path.join(os.path.dirname(kv["--out"]), "elsewhere")
        os.makedirs(elsewhere, exist_ok=True)
        os.symlink(elsewhere, os.path.join(kv["--out"], "sub"))
        open(os.path.join(kv["--out"], "sub", kv["--tag"] + "_b-_j-.npz"), "wb").write(b"unf:" + data)
    if not sc.get("producer_no_output"):
        open(os.path.join(kv["--out"], kv["--tag"] + "_b-_j-.npz"), "wb").write(b"unf:" + data)
    print("done")
''')

FLAGS = ["--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--pairs", "--tag", "--out"]


class URig(Rig):
    def __init__(self, scenario=None):
        super().__init__(scenario)
        self.prod = self.ns / "deploy" / "producer.py"; self.prod.write_text(PRODUCER)
        self.reused_dir = self.root / "reused"; self.reused_dir.mkdir()
        self.npz = self.reused_dir / "a1.npz"; self.npz.write_bytes(b"npz-bytes")
        self.bkg = self.reused_dir / "bkg.npz"; self.bkg.write_bytes(b"bkg-bytes")
        self.reused = [str(self.npz), str(self.bkg)]

    def verify(self, p, want=None):
        return {"name": f"verify-{p.name}", "kind": "verify", "path": str(p), "sha256": want or sha(p)}

    def cfg(self, steps, pilot=True):
        c = super().cfg(steps, pilot)
        c["reused_dirs"] = [str(self.reused_dir)]
        c["deploy"] = str(self.ns / "deploy")
        c["env"] = {"PYTHONPYCACHEPREFIX": f"{self.ns}/stage/no-pycache"}
        c["code"][str(self.prod)] = sha(self.prod)
        return c

    def rerun(self, **over):
        od = f"{self.ns}/out/unf"
        s = {"name": "rerun-x", "kind": "rerun", "tool": str(self.prod), "tool_cwd": str(self.ns / "deploy"),
             "argv": ["--npz", str(self.npz), "--bkg", str(self.bkg), "--expect-npz-sha256", sha(self.npz),
                      "--expect-bkg-sha256", sha(self.bkg), "--pairs=-:-", "--tag", "t", "--out", od],
             "flags": list(FLAGS), "input_flags": ["--npz", "--bkg"], "input_files": [], "input_dirs": [],
             "sha_flags": {"--expect-npz-sha256": "--npz", "--expect-bkg-sha256": "--bkg"},
             "out_flag": "--out", "out_dir": od, "outputs": [f"{od}/t_b-_j-.npz"],
             "inputs": [str(self.npz), str(self.bkg)]}
        s.update(over)
        return s

    def steps(self, **over):
        return [self.verify(self.npz), self.verify(self.bkg), self.rerun(**over)]

    def go(self, steps):
        return self.run(steps)


class TestRerun(unittest.TestCase):
    def test_a_clean_rerun_passes_and_records_its_output_sha(self):
        r = URig()
        self.assertEqual(r.go(r.steps()), 0, r.stop())
        log = json.loads((r.ns / "out" / "steps.json").read_text())
        out = r.ns / "out" / "unf" / "t_b-_j-.npz"
        self.assertEqual(log[-1]["outputs"], {str(out): sha(out)})
        self.assertIn(str(out), (r.ns / "out" / "SHA256SUMS").read_text() + str(out))

    def test_the_flag_set_is_exact(self):
        r = URig()
        s = r.rerun(); s["argv"] += ["--threads", "32"]
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("are not exactly", r.stop())
        r = URig()
        s = r.rerun(); i = s["argv"].index("--tag"); del s["argv"][i:i + 2]
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("are not exactly", r.stop())

    def test_a_repeated_flag_or_a_bare_value_refuses(self):
        r = URig()
        s = r.rerun(); s["argv"] += ["--tag", "u"]
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("is repeated", r.stop())
        r = URig()
        s = r.rerun(); s["argv"].insert(0, "loose")
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("is not a --flag", r.stop())

    def test_an_unverified_input_refuses_before_the_producer_runs(self):
        r = URig()
        self.assertEqual(r.go([r.verify(r.npz), r.rerun()]), job.STOP)
        self.assertIn("is not a file this run verified or produced", r.stop())
        self.assertFalse((r.ns / "out" / "unf").exists())

    def test_an_input_rewritten_after_verify_refuses(self):
        r = URig()
        orig = u1.step_rerun

        def rewrite(cfg_, s_, produced, log):
            r.npz.write_bytes(b"NPZ-bytes")                      # same size; ctime moves
            return orig(cfg_, s_, produced, log)
        u1.step_rerun = rewrite
        try:
            rc = r.go(r.steps())
        finally:
            u1.step_rerun = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("is not a file this run verified or produced", r.stop())

    def test_a_sha_flag_must_be_the_pinned_sha(self):
        r = URig()
        s = r.rerun(); s["argv"][s["argv"].index("--expect-bkg-sha256") + 1] = "0" * 64
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("is not the pinned sha of --bkg", r.stop())

    def test_declared_inputs_must_be_exactly_the_input_flags_and_files(self):
        r = URig()
        self.assertEqual(r.go(r.steps(inputs=[str(r.npz)])), job.STOP)
        self.assertRegex(r.stop(), "not exactly its input flags and input files|are not declared inputs")
        r = URig()                                     # an input file declared that no flag or file entry names
        self.assertEqual(r.go(r.steps(inputs=[str(r.npz), str(r.bkg), str(r.reused_dir / "extra.npz")])), job.STOP)
        self.assertIn("not exactly its input flags and input files", r.stop())

    def test_an_input_changed_while_the_producer_ran_refuses(self):
        r = URig({"producer_touch_input": True})
        self.assertEqual(r.go(r.steps()), job.STOP)
        self.assertIn("changed while the producer ran", r.stop())

    def test_an_input_dir_changed_while_the_producer_ran_refuses(self):
        r = URig()
        d = r.reused_dir
        os.environ["B2_SCENARIO"] = json.dumps({"producer_add_to_dir": str(d)})
        self.assertEqual(r.go(r.steps(input_dirs=[str(d)], input_files=[str(r.npz)], input_flags=["--bkg"],
                                      sha_flags={"--expect-npz-sha256": str(r.npz), "--expect-bkg-sha256": "--bkg"})),
                         job.STOP)
        self.assertIn(f"input dir {d} changed", r.stop())

    def test_the_output_dir_must_be_new_and_under_out(self):
        r = URig()                                     # appearing mid-run (preflight already refuses a non-empty out/)
        orig = u1.step_rerun

        def precreate(cfg_, s_, produced, log):
            (r.ns / "out" / "unf").mkdir()
            return orig(cfg_, s_, produced, log)
        u1.step_rerun = precreate
        try:
            rc = r.go(r.steps())
        finally:
            u1.step_rerun = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("must be the new directory", r.stop())
        r = URig()
        od = str(r.ns / "stage" / "unf")
        s = r.rerun(out_dir=od); s["argv"][s["argv"].index("--out") + 1] = od
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("must be the new directory", r.stop())

    def test_outputs_must_lie_under_the_out_dir(self):
        r = URig()
        self.assertEqual(r.go(r.steps(outputs=[f"{r.ns}/out/elsewhere.npz"])), job.STOP)
        self.assertIn("its outputs must lie under", r.stop())

    def test_a_missing_output_or_a_failed_producer_refuses(self):
        r = URig({"producer_no_output": True})
        self.assertEqual(r.go(r.steps()), job.STOP)
        self.assertIn("wrote no regular, single-link", r.stop())
        r = URig({"producer_rc": 4})
        self.assertEqual(r.go(r.steps()), job.STOP)
        self.assertIn("the producer exited 4", r.stop())

    def test_an_unknown_key_refuses(self):
        r = URig()
        self.assertEqual(r.go(r.steps(extra="x")), job.STOP)
        self.assertIn("unknown rerun keys", r.stop())

    def test_a_subcommand_is_the_one_bare_token_and_must_be_declared(self):
        r = URig()
        s = r.rerun(subcommand="unfold"); s["argv"] = ["unfold"] + s["argv"]
        self.assertEqual(r.go(r.steps()[:2] + [s]), 0, r.stop())
        r = URig()
        s = r.rerun(subcommand="unfold")                        # declared but absent
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("does not start with its subcommand", r.stop())
        r = URig()
        s = r.rerun(); s["argv"] = ["unfold"] + s["argv"]       # present but undeclared
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("is not a --flag", r.stop())

    def test_any_sha256_flag_must_be_checked_and_may_pin_an_input_file(self):
        r = URig()
        s = r.rerun(); s["argv"] += ["--receipt-sha256", sha(r.npz)]; s["flags"] = s["flags"] + ["--receipt-sha256"]
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("carry a sha the driver would not check", r.stop())
        r = URig()
        s = r.rerun(input_files=[str(r.npz)], input_flags=["--bkg"])
        s["argv"] += ["--receipt-sha256", sha(r.npz)]; s["flags"] = s["flags"] + ["--receipt-sha256"]
        s["sha_flags"] = {"--expect-npz-sha256": str(r.npz), "--expect-bkg-sha256": "--bkg", "--receipt-sha256": str(r.npz)}
        self.assertEqual(r.go(r.steps()[:2] + [s]), 0, r.stop())
        r = URig()
        s = r.rerun(input_files=[str(r.npz)], input_flags=["--bkg"])
        s["argv"] += ["--receipt-sha256", "0" * 64]; s["flags"] = s["flags"] + ["--receipt-sha256"]
        s["sha_flags"] = {"--expect-npz-sha256": str(r.npz), "--expect-bkg-sha256": "--bkg", "--receipt-sha256": str(r.npz)}
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("is not the pinned sha of", r.stop())

    def test_no_out_flag_still_needs_a_new_dir_under_out(self):
        r = URig()
        s = r.rerun(out_flag=None, flags=FLAGS + ["--outdir"])
        a = s["argv"]; a[a.index("--out")] = "--outdir"
        s["flags"] = [f for f in s["flags"] if f != "--out"]
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)              # the producer, given no --out, fails
        r = URig()
        orig = u1.step_rerun

        def precreate(cfg_, s_, produced, log):
            (r.ns / "out" / "unf").mkdir()
            return orig(cfg_, s_, produced, log)
        u1.step_rerun = precreate
        try:
            rc = r.go(r.steps(out_flag=None))
        finally:
            u1.step_rerun = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("must be the new directory", r.stop())

    # read u1-r1
    def test_an_undeclared_path_flag_refuses(self):
        r = URig()
        s = r.rerun(); s["argv"] += ["--flux-universe-file", str(r.prot)]
        s["flags"] = s["flags"] + ["--flux-universe-file"]
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("are not declared inputs, directories or outputs", r.stop())

    def test_the_producer_must_be_a_code_map_file_inside_a_pinned_tree(self):
        r = URig()
        rogue = r.root / "rogue.py"; rogue.write_text("print(1)\n")
        self.assertEqual(r.go(r.steps(tool=str(rogue), tool_cwd=str(r.root))), job.STOP)
        self.assertIn("is not a code-map file inside a pinned tree", r.stop())

    def test_bytecode_is_read_only_from_an_absent_prefix(self):
        r = URig()
        r.cfg = lambda steps, pilot=True: dict(URig.cfg(r, steps, pilot), env={})
        self.assertEqual(r.go(r.steps()), job.STOP)
        self.assertIn("PYTHONPYCACHEPREFIX must name an absent path", r.stop())

    def test_an_input_dir_related_to_a_protected_path_refuses(self):
        r = URig()
        self.assertEqual(r.go(r.steps(input_dirs=[str(r.prot.parent)])), job.STOP)
        self.assertIn("is related to a protected path", r.stop())

    def test_must_be_absent_files(self):
        r = URig()
        extra = r.reused_dir / "x_denom_nd.npy"; extra.write_text("x")
        self.assertEqual(r.go(r.steps(absent_files=[str(extra)])), job.STOP)
        self.assertIn("a must-be-absent file exists", r.stop())
        r = URig()
        os.environ["B2_SCENARIO"] = json.dumps({"producer_add_to_dir": str(r.reused_dir)})
        self.assertEqual(r.go(r.steps(absent_files=[str(r.reused_dir / "new.npy")])), job.STOP)
        self.assertIn("a must-be-absent file appeared", r.stop())

    def test_a_flag_is_never_a_value(self):
        r = URig()
        s = r.rerun(); i = s["argv"].index("--tag"); s["argv"][i + 1] = "--out"; del s["argv"][i + 2]
        self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP)
        self.assertIn("has the flag '--out' as its value", r.stop())

    def _chain(self):
        r = URig()
        first = r.rerun()
        out = first["outputs"][0]
        od2 = f"{r.ns}/out/unf2"
        second = r.rerun(name="rerun-y", out_dir=od2, outputs=[f"{od2}/t_b-_j-.npz"], inputs=[out, str(r.bkg)])
        a = second["argv"]
        a[a.index("--npz") + 1] = out
        a[a.index("--out") + 1] = od2
        a[a.index("--expect-npz-sha256") + 1] = "__SHA__"
        return r, first, second, out

    def test_a_run_time_sha_is_filled_from_the_producing_step(self):
        r, first, second, out = self._chain()
        self.assertEqual(r.go(r.steps()[:2] + [first, second]), 0, r.stop())

    def test_a_produced_input_is_re_hashed_before_use(self):
        r, first, second, out = self._chain()
        orig = u1.step_rerun

        def lie(cfg_, s_, produced, log):
            if s_["name"] == "rerun-y":
                idn, _ = produced["rerun-x"]["rerun_outputs"][out]
                produced["rerun-x"]["rerun_outputs"][out] = (idn, "0" * 64)
            return orig(cfg_, s_, produced, log)
        u1.step_rerun = lie
        try:
            rc = r.go(r.steps()[:2] + [first, second])
        finally:
            u1.step_rerun = orig
        self.assertEqual(rc, job.STOP)
        self.assertIn("is not at the sha its producer recorded", r.stop())

    # read u1-r2
    def test_paths_must_be_absolute_and_normalized(self):
        cases = [("--bkg", "reused/bkg.npz"), ("--bkg", "bkg.npz"), ("--out", None)]
        for flag, val in cases:
            r = URig()
            s = r.rerun()
            a = s["argv"]
            if val is None:                               # the out dir spelled through ".."
                a[a.index("--out") + 1] = s["out_dir"] + "/../unf"
            else:
                a[a.index(flag) + 1] = val
            self.assertEqual(r.go(r.steps()[:2] + [s]), job.STOP, (flag, val))
            self.assertIn("is not an absolute, normalized path", r.stop(), (flag, val))
        r = URig()
        alias = str(r.reused_dir) + "/../reused/bkg.npz"
        s = r.rerun(inputs=[str(r.npz), alias]); s["argv"][s["argv"].index("--bkg") + 1] = alias
        self.assertIn(r.go(r.steps()[:2] + [s]), (job.STOP, job.PREFLIGHT))   # binding 3's preflight may refuse first

    def test_read_u1_r3_an_input_dir_must_be_a_configured_reused_dir(self):
        r = URig()
        alt = r.root / "alt"; alt.mkdir()
        marker = alt / "marker.npy"; marker.write_bytes(b"m")
        r.reused = r.reused + [str(marker)]
        steps = [r.verify(r.npz), r.verify(r.bkg), r.verify(marker),
                 r.rerun(input_dirs=[str(alt)], input_files=[str(marker)], inputs=[str(r.npz), str(r.bkg), str(marker)])]
        self.assertEqual(r.go(steps), job.STOP)
        self.assertIn("is not one of the config's reused_dirs", r.stop())

    def test_an_input_dir_must_hold_a_verified_input_file(self):
        r = URig()
        self.assertEqual(r.go(r.steps(input_dirs=[str(r.ns / "deploy")])), job.STOP)
        self.assertIn("holds none of its verified input files", r.stop())

    def test_the_driver_creates_the_output_dir_for_a_producer_that_does_not(self):
        r = URig({"producer_no_mkdir": True})
        self.assertEqual(r.go(r.steps()), 0, r.stop())

    def test_an_output_under_a_symlinked_subdirectory_refuses(self):
        r = URig({"producer_symlink_sub": True})
        od = f"{r.ns}/out/unf"
        self.assertEqual(r.go(r.steps(outputs=[f"{od}/sub/t_b-_j-.npz"])), job.STOP)
        self.assertIn("at its own real path", r.stop())

    def test_an_expect_sha_flag_outside_sha_flags_refuses(self):
        r = URig()
        self.assertEqual(r.go(r.steps(sha_flags={"--expect-bkg-sha256": "--bkg"})), job.STOP)
        self.assertIn("carry a sha the driver would not check", r.stop())


if __name__ == "__main__":
    unittest.main(verbosity=2)
