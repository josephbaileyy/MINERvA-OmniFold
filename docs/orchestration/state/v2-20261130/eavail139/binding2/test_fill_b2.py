#!/usr/bin/env python3
"""Tests for fill_connect_b2.py's prod gate (reads b2-r1 B4/M17 and b2-r2 B4/M15/M17/M18): the pilot evidence is one
job's, PAR and the prod wall come from it within the 2.18 node-hour cap, ENV_SHA is the pilot's, and the configs are
exactly the roster's. Each case copies the binding directory's committed files into a temporary git repository whose
path ends in the binding path, and adds a synthetic pilot fetch built in the shapes the connect's fetch writes.

binding 2 AMENDMENT 1: the committed configs predate it, so the configs are those make_config_b2.make_cfg writes from
this checkout's records with synthetic section 8 records (b2_fixture.py), written into the temporary repository.
"""
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fill_connect_b2 as fill  # noqa: E402

B = fill.B
ENV_SHA = "e" * 64
JID = "62600001"


import b2_fixture  # noqa: E402

S8REL = b2_fixture.S8REL
WT = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                    check=True).stdout.strip()


class Rig:
    def __init__(self):
        self._td = tempfile.TemporaryDirectory(prefix="b2-fill-")
        self.repo = Path(self._td.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.bdir = self.repo / B
        self.bdir.mkdir(parents=True)
        for f in fill.FIXED + ["eavail139_b2_connect.template.sh", "make_config_b2.py"]:
            shutil.copy2(HERE / f, self.bdir / f)
        b2_fixture.write_configs(WT, str(self.repo), str(self.bdir))      # AMENDMENT 1's configs (module docstring)

    def pilot_fetch(self, name="pilot-fetch", jid=JID, elapsed=1500, maxrss="100G", step_jid=None, pf_job=None,
                    start_job=None, env_sha=ENV_SHA, drop=None):
        d = self.bdir / name
        (d / "out" / "BeamAngleX_1" / "out").mkdir(parents=True)
        cfg = json.loads((self.bdir / "config-pilot-BeamAngleX_1.json").read_text())
        want = [x["expect_sha256"] for x in cfg["steps"] if x["kind"] == "cnull"][0]
        files = {
            "STOP-LINES.txt": "",
            "sacct-job.txt": f"{jid}|eav139_b2pil|COMPLETED|0:0|{elapsed}|billing=256,cpu=256,mem=487802M,node=1|"
                             f"regular_1|m3246|{maxrss}\n",
            "sacct-steps.txt": f"{step_jid or jid}.batch|{maxrss}|120G|{elapsed}\n{jid}.extern|1M|2M|{elapsed}\n",
            "job.out": "[b2] python 3.11.14\nRESULT ok copy-cv  <config-pilot-BeamAngleX_1>\n[b2] all drivers done, exit 0\n",
            "out/BeamAngleX_1/out/steps.json": json.dumps([{"step": "cnull-BeamAngleX_1", "kind": "cnull",
                                                            "sha256": want, "expect": want}]),
            "out/BeamAngleX_1/out/preflight.json": json.dumps({"job": pf_job or jid, "env_sha256": env_sha}),
            "out/driver-config-pilot-BeamAngleX_1.log":
                f"[b2] start 2026-12-05T01:00:00Z host nid001 job {start_job or jid} python 3.11.14 pilot True\n",
        }
        for rel, text in files.items():
            if rel != drop:
                (d / rel).write_text(text)
        return name

    def build(self, phase, pilot_out=None):
        return fill.build(phase, str(self.bdir), pilot_out)


def lines(text):
    return {l.split("=", 1)[0]: l.split("=", 1)[1] for l in text.splitlines() if "=" in l and not l.startswith(" ")}


class Case(unittest.TestCase):
    def rig(self):
        r = Rig()
        self.addCleanup(r._td.cleanup)
        return r

    def refuses(self, r, phase, pilot_out=None, why=None):
        try:
            with self.assertRaises(SystemExit) as cm:
                r.build(phase, pilot_out)
        except Exception as e:                       # a crash is not a refusal: a failure, never an ERROR
            if isinstance(e, self.failureException):
                raise
            raise self.failureException(f"the fill crashed instead of refusing: {e!r}") from None
        msg = str(cm.exception.code)
        self.assertTrue(msg.startswith("REFUSED"), msg)
        if why:
            self.assertIn(why, msg)


class TestPilot(Case):
    def test_the_pilot_fills_with_env_sha_none(self):
        r = self.rig()
        v = lines(r.build("pilot"))
        self.assertEqual((v["ENV_SHA"], v["LIMIT"], v["PAR"]), ("none", "02:00:00", "1"))

    def test_the_pilot_refuses_a_pilot_out(self):
        r = self.rig()
        self.refuses(r, "pilot", r.pilot_fetch(), "for prod only")


class TestProd(Case):
    def test_a_good_pilot_fills_prod(self):
        r = self.rig()
        v = lines(r.build("prod", r.pilot_fetch()))
        par = min(9, math.floor(0.80 * 487802 * 2**20 / (100 * 2**30)))
        limit = (fill.CAP_S - 1500) // 60 * 60
        self.assertEqual(v["PAR"], str(par))
        self.assertEqual(v["ENV_SHA"], ENV_SHA)
        self.assertEqual(v["LIMIT_S"], str(limit))
        self.assertEqual(v["LIMIT"], f"{limit // 3600:02d}:{limit % 3600 // 60:02d}:00")
        self.assertLessEqual(1500 + int(v["LIMIT_S"]), fill.CAP_S)                       # inside the cap

    def test_prod_needs_a_pilot_out(self):
        r = self.rig()
        self.refuses(r, "prod", None, "needs --pilot-out")

    def test_b4_steps_rows_of_another_job_refuse(self):
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(step_jid="62600999"), "not all job")

    def test_b4_a_preflight_of_another_job_refuses(self):
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(pf_job="62600999"), "is not job")

    def test_b4_a_driver_log_of_another_job_refuses(self):
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(start_job="62600999"), "is not job")

    def test_b4_a_missing_driver_log_or_preflight_refuses(self):
        for drop in ("out/driver-config-pilot-BeamAngleX_1.log", "out/BeamAngleX_1/out/preflight.json"):
            r = self.rig()
            self.refuses(r, "prod", r.pilot_fetch(drop=drop), "lacks")

    def test_m15_a_pilot_without_an_env_sha_refuses(self):
        for bad in (None, "none", "x" * 64):
            r = self.rig()
            self.refuses(r, "prod", r.pilot_fetch(env_sha=bad), "env_sha256")

    def test_m17_a_pilot_too_slow_for_the_cap_refuses(self):
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(elapsed=3000), "remain under")

    def test_m17_the_boundary(self):
        """ceil(9/PAR) * elapsed * 1.25 <= floor((CAP_S - elapsed)/60)*60, PAR 3: elapsed 1648 fits, 1649 does not"""
        r = self.rig()
        r.build("prod", r.pilot_fetch(name="a", elapsed=1648))
        self.refuses(r, "prod", r.pilot_fetch(name="b", elapsed=1649), "remain under")


class TestRoster(Case):
    def test_m18_a_config_outside_the_roster_refuses(self):
        r = self.rig()                                   # nine configs, but one endpoint is not the roster's
        (r.bdir / "config-prod-BeamAngleY_0.json").rename(r.bdir / "config-prod-BeamAngleZ_0.json")
        self.refuses(r, "prod", r.pilot_fetch(), "not the roster")

    def test_m18_an_extra_config_refuses(self):
        r = self.rig()
        shutil.copy2(r.bdir / "config-prod-BeamAngleY_0.json", r.bdir / "config-prod-BeamAngleZ_0.json")
        self.refuses(r, "prod", r.pilot_fetch())

    def test_m18_a_missing_config_refuses(self):
        r = self.rig()
        (r.bdir / "config-prod-BeamAngleY_0.json").unlink()
        self.refuses(r, "prod", r.pilot_fetch())

    def test_m18_a_config_with_another_field_refuses(self):
        for k, v in (("env_prefix", "/elsewhere"), ("ns", "/pscratch/sd/j/josephrb/x"), ("pilot", True),
                     ("endpoint", "BeamAngleY_1"), ("protected_list_sha256", "0" * 64),
                     ("stage_dir", "/pscratch/sd/j/josephrb/eav139-b2-prod/BeamAngleY_0/stage"),
                     ("s8_dump_dir", "/pscratch/sd/j/josephrb/elsewhere")):
            r = self.rig()
            p = r.bdir / "config-prod-BeamAngleY_0.json"
            c = json.loads(p.read_text()); c[k] = v; p.write_text(json.dumps(c))
            self.refuses(r, "prod", r.pilot_fetch(), "config-prod-BeamAngleY_0.json has")

    def test_m18_the_pilot_roster(self):
        r = self.rig()
        shutil.copy2(r.bdir / "config-pilot-BeamAngleX_1.json", r.bdir / "config-pilot-BeamAngleX_0.json")
        self.refuses(r, "pilot", None)


class TestAmendment1(Case):
    """binding 2 AMENDMENT 1: no stage term, one deploy clone, and the section 8 records pinned in FILES_SHA"""

    def test_keep_bytes_and_no_stage_anchor(self):
        r = self.rig()
        text = r.build("pilot")
        v = lines(text)
        self.assertEqual(v["KEEP_BYTES"], "3125732408")
        self.assertNotIn("STAGE_BYTES", v)
        self.assertNotIn("HIST", v)
        self.assertNotIn("deploy-hist", text)
        self.assertEqual(int(v["DEPLOY_BYTES"]), fill.deploy_bytes())

    def test_the_s8_record_is_in_files_sha(self):
        r = self.rig()
        rel = f"{S8REL}/BeamAngleX_1.json"
        want = hashlib.sha256((r.repo / rel).read_bytes()).hexdigest()
        self.assertIn(f"\n{want} {rel}", r.build("pilot"))

    def test_an_s8_record_not_at_its_pinned_sha_refuses(self):
        r = self.rig()
        (r.repo / S8REL / "BeamAngleX_1.json").write_text("{}\n")
        self.refuses(r, "pilot", None, "not at its pinned sha")

    def test_a_config_naming_no_s8_record_refuses(self):
        r = self.rig()
        p = r.bdir / "config-pilot-BeamAngleX_1.json"
        c = json.loads(p.read_text()); c["records"].pop("s8"); p.write_text(json.dumps(c))
        self.refuses(r, "pilot", None, "no single section 8 record")


class TestRegen(unittest.TestCase):
    """M18 (read b2-r4, the director 2026-12-05): check compares the binding's configs with the generator's bytes"""
    def setUp(self):
        td = tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.t = Path(td.name)
        self.b, g1, g2 = self.t / "b", self.t / "g-pilot", self.t / "g-prod"
        for d in (self.b, g1, g2):
            d.mkdir()
        for d, names in ((g1, ["config-pilot-A_1.json"]), (g2, ["config-prod-B_0.json", "config-prod-C_1.json"])):
            for n in names + ["protected-list.txt"]:
                (d / n).write_text(f"{n}\n" if n != "protected-list.txt" else "/p\n")
                shutil.copy(d / n, self.b / n)
        self.gens = [str(g1), str(g2)]

    def test_equal_bytes_pass(self):
        self.assertEqual(fill.regen_compare(str(self.b), self.gens), [])

    def test_a_changed_step_or_pin_refuses(self):
        (self.b / "config-prod-B_0.json").write_text('{"steps": "edited"}\n')
        self.assertIn("config-prod-B_0.json is not the generated bytes", fill.regen_compare(str(self.b), self.gens))

    def test_an_extra_or_missing_config_refuses(self):
        (self.b / "config-prod-Z_0.json").write_text("x\n")
        self.assertTrue(any("are not the generated" in x for x in fill.regen_compare(str(self.b), self.gens)))
        (self.b / "config-prod-Z_0.json").unlink(); (self.b / "config-prod-C_1.json").unlink()
        self.assertTrue(any("are not the generated" in x for x in fill.regen_compare(str(self.b), self.gens)))

    def test_a_changed_protected_list_refuses(self):
        (self.b / "protected-list.txt").write_text("/q\n")
        self.assertIn("protected-list.txt is not the generated bytes", fill.regen_compare(str(self.b), self.gens))

    def test_check_without_s8_refuses(self):
        with self.assertRaises(SystemExit) as e:
            fill.main(["check", "pilot", str(HERE)])
        self.assertIn("needs --s8", str(e.exception))
        with self.assertRaises(SystemExit) as e:                 # the retired option is refused, not ignored
            fill.main(["check", "pilot", str(HERE), "--hist", "/x"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
