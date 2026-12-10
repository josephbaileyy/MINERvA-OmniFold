#!/usr/bin/env python3
"""Tests of the T1 prep-cost probe (fs4_t1_prep_probe.py), on step (iii)'s synthetic experiment."""
import json
import sys
import tempfile
import unittest
import unittest.mock as um
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
sys.path.insert(0, str(Path(__file__).parent))
import fb_pilot_edges as E  # noqa: E402
import fb_pilot_probe as P  # noqa: E402
import fb_pilot_s as S  # noqa: E402
import fs4_t1_prep_probe as PP  # noqa: E402
import test_fb_pilot_s as TS  # noqa: E402
import test_fs4_t0 as T0T  # noqa: E402


def prep(e, out: Path, rec=None):
    """The probe's child path from the bound probe's unfold_one to PrepDone; rec None is the uninstrumented build."""
    state: dict = {}

    def go():
        with S.make_install(state, None)("prep", None, out) as st:
            st.update(ns=TS.NS, edges_out=out)
            state["ns"] = TS.NS
            try:
                P.s5p_numerics.unfold_one(e, np.float32, 42, 32, 5)
            except P.PrepDone:
                return
            raise AssertionError("the prep step did not stop at PrepDone")

    if rec is None:
        go()
    else:
        with PP.instrument(rec):
            go()
    return json.loads((out / "INDEX.json").read_text())


class Tmp(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name).resolve()

    def tearDown(self):
        self._t.cleanup()


class T1ProbeBuildsTheRealE1(Tmp):
    def test_the_e1_only_build_equals_the_full_builds_e1_files_and_compare_says_so(self):
        e = TS.exp(seed=3)
        full = prep(e, self.tmp / "full")
        rec: list = []
        one = prep(e, self.tmp / "one", rec)
        self.assertEqual(sorted(full["sets"]), ["E1", "E2", "E3"])
        self.assertEqual(sorted(one["sets"]), ["E1"])
        for r in E.ROLES:
            a = (self.tmp / "full" / full["sets"]["E1"]["roles"][r]["file"]).read_bytes()
            b = (self.tmp / "one" / one["sets"]["E1"]["roles"][r]["file"]).read_bytes()
            self.assertEqual(a, b, r)
        idx = self.tmp / "full" / "INDEX.json"
        cmp = PP.compare(self.tmp / "one", idx, PP.sha256_file(idx))
        self.assertTrue(cmp["equal"], cmp)

    def test_compare_refuses_a_reference_index_not_at_its_pin(self):
        e = TS.exp(seed=6)
        prep(e, self.tmp / "full")
        prep(e, self.tmp / "one", [])
        cmp = PP.compare(self.tmp / "one", self.tmp / "full" / "INDEX.json", "0" * 64)
        self.assertFalse(cmp["equal"])
        self.assertIn("not " + "0" * 64, cmp["why"])

    def test_compare_flags_a_changed_role_file(self):
        e = TS.exp(seed=4)
        prep(e, self.tmp / "full")
        one = prep(e, self.tmp / "one", [])
        f = self.tmp / "one" / one["sets"]["E1"]["roles"]["clf2"]["file"]
        f.write_text(f.read_text() + " ")
        idx = self.tmp / "full" / "INDEX.json"
        cmp = PP.compare(self.tmp / "one", idx, PP.sha256_file(idx))
        self.assertFalse(cmp["equal"])
        self.assertFalse(cmp["roles"]["clf2"]["equal"])
        self.assertTrue(cmp["roles"]["clf1"]["equal"])


class T2ProbeTimesEachPhaseAndRole(Tmp):
    def test_every_e1_role_and_feature_is_timed_once_and_the_build_and_matrices_are_timed(self):
        rec: list = []
        prep(TS.exp(seed=5), self.tmp / "one", rec)
        places = [c["key"] for c in rec if c["phase"] == "place"]
        want = sorted((r, f) for r in E.ROLES for f in range(5))
        self.assertEqual(sorted((k["role"], k["feature"]) for k in places), want)
        self.assertEqual({k["set"] for k in places}, {"E1"})
        self.assertEqual(sum(c["phase"] == "build_edges" for c in rec), 1)
        self.assertGreaterEqual(sum(c["phase"] == "role_matrices" for c in rec), 1)
        for c in rec:
            self.assertGreaterEqual(c["wall_s"], 0.0)
            self.assertGreaterEqual(c["cpu_s"], 0.0)

    def test_the_digest_load_and_construction_are_timed(self):
        import s5c_unfold
        calls = []
        with um.patch.object(P.s5n_pseudo, "sha256_path", lambda p, *a, **k: calls.append("d") or "x"), \
                um.patch.object(s5c_unfold, "load_inputs", lambda p: calls.append("l") or {}), \
                um.patch.object(P.s5n_pseudo, "build_pseudo", lambda *a, **k: calls.append("c") or ({}, None, {})):
            rec: list = []
            with PP.instrument(rec):
                P.s5n_pseudo.sha256_path(Path("/x/of_inputs_5d.npz"))
                s5c_unfold.load_inputs(Path("/x/of_inputs_5d.npz"))
                P.s5n_pseudo.build_pseudo({}, {}, "t", 1.0, 0, 0, None)
        self.assertEqual(calls, ["d", "l", "c"])
        self.assertEqual([(c["phase"], c["key"]) for c in rec],
                         [("digest", "of_inputs_5d.npz"), ("load", None), ("construction", None)])

    def test_the_rebindings_are_restored(self):
        before = (S.prep_rebindings, P.role_matrices, P.s5n_pseudo.sha256_path, P.s5n_pseudo.build_pseudo)
        with PP.instrument([]):
            self.assertIsNot(S.prep_rebindings, before[0])
        self.assertEqual((S.prep_rebindings, P.role_matrices, P.s5n_pseudo.sha256_path, P.s5n_pseudo.build_pseudo),
                         before)


STUB = """import json, os, sys, time
a = sys.argv[1:]
rec = a[a.index("--record") + 1]
def hit(var):
    return bool(os.environ.get(var)) and rec.endswith("copy-" + os.environ[var] + "/record.json")
fail = hit("PROBE_FAIL_COPY")
t = time.time(); time.sleep(0.3)
json.dump({"rc": 1 if fail else 0, "start": t, "end": time.time(), "cpu_over_wall": 0.0,
           "compare": {"equal": not hit("PROBE_UNEQUAL_COPY")}}, open(rec, "w"))
sys.exit(1 if fail else 0)
"""


class T3RunStartsTheCopiesTogether(Tmp):
    def setUp(self):
        super().setUp()
        self.stub = self.tmp / "stub.py"
        self.stub.write_text(STUB)

    def run_probe(self, copies, out):
        return PP.main(["run", "--copies", str(copies), "--out", str(out), "--compare-index", "/x/INDEX.json",
                        "--compare-index-sha256", "0" * 64, "--", "--x"], argv0=[sys.executable, str(self.stub)])

    def test_n_copies_run_at_once_and_the_summary_holds_each(self):
        out = self.tmp / "root"
        t0 = __import__("time").time()
        self.assertEqual(self.run_probe(4, out), 0)
        wall = __import__("time").time() - t0
        s = json.loads((out / "probe.json").read_text())
        self.assertTrue(s["pass"])
        self.assertEqual([c["copy"] for c in s["children"]], [0, 1, 2, 3])
        self.assertLess(wall, 4 * 0.3, "the copies ran one after another")
        self.assertLess(s["node_wall_s"], 4 * 0.3)

    def test_a_failed_copy_fails_the_run(self):
        import os
        os.environ["PROBE_FAIL_COPY"] = "2"
        try:
            self.assertEqual(self.run_probe(3, self.tmp / "root"), 1)
        finally:
            del os.environ["PROBE_FAIL_COPY"]
        s = json.loads((self.tmp / "root" / "probe.json").read_text())
        self.assertFalse(s["pass"])

    def test_a_copy_whose_files_differ_from_the_reference_fails_the_run(self):
        import os
        os.environ["PROBE_UNEQUAL_COPY"] = "1"
        try:
            self.assertEqual(self.run_probe(3, self.tmp / "root"), 1)
        finally:
            del os.environ["PROBE_UNEQUAL_COPY"]
        self.assertFalse(json.loads((self.tmp / "root" / "probe.json").read_text())["pass"])

    def test_an_existing_root_and_zero_copies_refuse(self):
        (self.tmp / "root").mkdir()
        self.assertEqual(self.run_probe(2, self.tmp / "root"), 2)
        self.assertEqual(self.run_probe(0, self.tmp / "new"), 2)
        self.assertFalse((self.tmp / "new").exists())


JOB = ND / "sbatch_fs4_t1_prep_probe.sh"


class T4JobRefusesBeforeReading(Tmp):
    """The job's checks, in order, each refusing (exit 2) before any input is read and without creating the root."""

    def setUp(self):
        super().setUp()
        import os
        import subprocess
        self.sp, self.os = subprocess, os
        b = self.tmp / "bin"
        b.mkdir()
        (b / "scontrol").write_text('#!/bin/bash\necho "JobId=1 QOS=${FS4P_QOS:-debug} TimeLimit=${FS4P_TL:-00:30:00}"\n')
        (b / "sha256sum").write_text('#!/bin/bash\nshasum -a 256 "$@"\n')
        for f in b.iterdir():
            f.chmod(0o755)
        self.bin = b
        self.d = self.tmp / "deploy"
        self.d.mkdir()
        g = ["git", "-C", str(self.d)]
        subprocess.run(g + ["init", "-q"], check=True)
        (self.d / "a.txt").write_text("a\n")
        subprocess.run(g + ["add", "a.txt"], check=True)
        subprocess.run(g + ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "a"], check=True)
        self.pin = subprocess.run(g + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()

    def job(self, pin=None, out=None, **env):
        e = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.tmp), "SLURM_JOB_ID": "1", **env}
        e = {k: v for k, v in e.items() if v is not None}
        out = out or self.tmp / "root"
        r = self.sp.run(["bash", str(JOB), str(self.d), pin or self.pin, str(out)], env=e, capture_output=True, text=True)
        return r.returncode, r.stderr

    def assert_refused(self, why, **kw):
        rc, err = self.job(**kw)
        self.assertEqual(rc, 2, err)
        self.assertIn(why, err)
        self.assertFalse((self.tmp / "root").exists())

    def test_outside_slurm(self):
        self.assert_refused("outside a Slurm job", SLURM_JOB_ID=None)

    def test_a_qos_other_than_debug(self):
        self.assert_refused("not debug", FS4P_QOS="regular")

    def test_debug_preempt_passes_the_qos_check(self):
        rc, err = self.job(FS4P_QOS="debug_preempt")
        self.assertNotIn("not debug", err)

    def test_a_timelimit_other_than_0_30(self):
        self.assert_refused("not 00:30:00", FS4P_TL="01:00:00")

    def test_another_pin(self):
        self.assert_refused("pinned", pin="0" * 40)

    def test_a_modified_tracked_file(self):
        (self.d / "a.txt").write_text("b\n")
        self.assert_refused(" M a.txt")

    def test_an_untracked_file_in_the_deploy(self):
        (self.d / "sitecustomize.py").write_text("x = 1\n")
        self.assert_refused("?? sitecustomize.py")

    def test_an_existing_root(self):
        (self.tmp / "root").mkdir()
        rc, err = self.job()
        self.assertEqual(rc, 2)
        self.assertIn("exists", err)

    def test_the_reference_index_not_at_its_sha(self):
        self.assert_refused("reference INDEX")

    def test_the_job_names_only_the_staged_inputs_and_the_reruns_index_at_its_pin(self):
        text = JOB.read_text()
        self.assertIn("NPZ=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz\n", text)
        self.assertIn("BKG=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz\n", text)
        self.assertIn("--expect-npz-sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f ", text)
        self.assertIn("--expect-bkg-sha256 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 ", text)
        self.assertIn('--compare-index-sha256 "$IDX_SHA256"', text)
        self.assertIn("/pscratch/sd/j/josephrb/pfbs-20261210/edges/INDEX.json", text)
        self.assertIn("8c9e81f5e40be6d3d08e92bd3d222c1d2b07d5957b8ef4b8c52cab68ce659927", text)
        for bad in T0T.forbidden_strings():  # the originals, built from the bound records (no literal copy here)
            self.assertNotIn(bad, text)
        self.assertEqual(self.sp.run(["bash", "-n", str(JOB)]).returncode, 0)


SETUP_SHA256 = "ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48"  # the setup the probe job 62964340 ran


class T5JobGetsPastTheSetup(Tmp):
    """The job runs under set -u, and setup_salloc_env.sh reads variables a job submitted under env -i does not have
    (job 62964340 exited 1 at the source, before any check could report). The job's own lines are run here: its
    prelude through fail(), then everything between the INDEX check and the cd into nd-unfolding (the source block),
    under an env -i environment of HOME and PATH only."""

    def run_block(self, setup_text: str, drop_set_plus_u: bool = False):
        import subprocess
        lines = JOB.read_text().splitlines(keepends=True)
        f = next(i for i, l in enumerate(lines) if l.startswith("fail() "))
        a = next(i for i, l in enumerate(lines) if l.startswith('[ "$idx" = "$IDX_SHA256" ] || fail'))
        b = next(i for i, l in enumerate(lines) if l.startswith('cd "$D/nd-unfolding"'))
        block = lines[a + 1:b]
        self.assertTrue(any(l.startswith('source "$D/setup_salloc_env.sh"') for l in block), block)
        if drop_set_plus_u:
            block = [l for l in block if l != "set +u\n"]
        d = self.tmp / "deploy"
        d.mkdir(exist_ok=True)
        (d / "setup_salloc_env.sh").write_text(setup_text)
        script = self.tmp / "block.sh"
        script.write_text("".join(lines[:f + 1]) + f'D="{d}"\n' + "".join(block)
                          + 'echo PAST\ncase $- in *u*) echo SET-U-ON ;; esac\n')
        r = subprocess.run(["bash", str(script)], env={"HOME": str(self.tmp), "PATH": "/usr/bin:/bin"},
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout, r.stderr

    def test_a_setup_reading_an_unset_variable_does_not_stop_the_job_and_set_u_comes_back(self):
        rc, out, err = self.run_block('echo STUB-STDERR >&2\nexport X_HOME=$FS4P_NEVER_SET/x\n')
        self.assertEqual((rc, out), (0, "PAST\nSET-U-ON\n"), err)
        lines = err.splitlines()
        self.assertIn("[fs4p] set -u source check: rc=1", lines)  # the evidence line, in the job's .out
        self.assertTrue(any(l.startswith("[fs4p] set -u source check: ") and "FS4P_NEVER_SET: unbound variable" in l
                            for l in lines), err)
        self.assertIn("STUB-STDERR", lines)  # the real source's own stderr is kept, unprefixed
        self.assertEqual(lines[-1], "[fs4p] setup sourced", err)
        rc, out, err = self.run_block("false\n")  # a setup that fails still refuses through fail()
        self.assertEqual(rc, 2, out)
        self.assertIn("setup_salloc_env.sh failed", err)

    def test_the_real_setup_bytes_get_past_the_source(self):
        real = ND.parent / "setup_salloc_env.sh"
        self.assertEqual(PP.sha256_file(real), SETUP_SHA256,
                         "setup_salloc_env.sh changed: rerun this test against the new bytes and re-pin SETUP_SHA256")
        text = real.read_text()
        rc, out, err = self.run_block(text, drop_set_plus_u=True)  # control: the real bytes do trip set -u
        self.assertEqual((rc, out), (1, ""), err)
        rc, out, err = self.run_block(text)
        self.assertEqual((rc, out), (0, "PAST\nSET-U-ON\n"), err)
        lines = err.splitlines()
        self.assertIn("[fs4p] set -u source check: rc=1", lines)
        self.assertTrue(any(l.startswith("[fs4p] set -u source check: ") and "SCRATCH: unbound variable" in l
                            for l in lines), err)  # the real bytes trip set -u at SCRATCH (their line 23)


if __name__ == "__main__":
    unittest.main()
