#!/usr/bin/env python3
"""Tests for fill_connect_b2.py's prod gate (reads b2-r1 B4/M17 and b2-r2 B4/M15/M17/M18): the pilot evidence is one
job's, PAR and the prod wall come from it within the 2.18 node-hour cap, ENV_SHA is the pilot's, and the configs are
exactly the roster's. Each case copies the binding directory's committed files into a temporary git repository whose
path ends in the binding path, and adds a synthetic pilot fetch built in the shapes the connect's fetch writes.

binding 2 AMENDMENT 1: the committed configs predate it, so the configs are those make_config_b2.make_cfg writes from
this checkout's records with synthetic section 8 records (b2_fixture.py), written into the temporary repository.
"""
import ast
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fill_connect_b2 as fill  # noqa: E402
import make_config_b2 as mk  # noqa: E402

B = fill.B
ENV_SHA = "e" * 64
JID = "62600001"


import b2_fixture  # noqa: E402

S8REL = b2_fixture.S8REL
# the checkout the fixture reads its committed records from; mutants_eavail139_b2.py runs this file in a temporary
# copy (no git) and names the checkout in B2_SRC_REPO, read-only
WT = os.environ.get("B2_SRC_REPO") or subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
                                                     capture_output=True, text=True, check=True).stdout.strip()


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
        # the fill validates each embedded section 8 record (read b2-a1-r1): it needs the latunf pins and tracked records
        lu = self.repo / mk.LATUNF
        lu.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(WT) / mk.LATUNF, lu)
        subprocess.run(["git", "-C", str(self.repo), "add", "--", S8REL], check=True)
        for rel in fill.SPENT_RECEIPTS:                  # AMENDMENT 2: the earlier jobs' committed sacct rows
            (self.bdir / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(WT) / B / rel, self.bdir / rel)

    def pilot_fetch(self, name="pilot-fetch", jid=JID, elapsed=1200, maxrss="100G", step_jid=None, pf_job=None,
                    start_job=None, env_sha=ENV_SHA, drop=None, pend=None, sums=None):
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
            "out/BeamAngleX_1/out/protected-end.json": json.dumps(
                pend(cfg["protected"]) if pend else
                {"complete": True, "changed": [], "before": [{"path": q, "atime_ns": 1} for q in cfg["protected"]],
                 "after": [{"path": q, "atime_ns": 1} for q in cfg["protected"]]}),
            "out/driver-config-pilot-BeamAngleX_1.log":
                f"[b2] start 2026-12-05T01:00:00Z host nid001 job {start_job or jid} python 3.11.14 pilot True\n",
        }
        pe = files["out/BeamAngleX_1/out/protected-end.json"]
        files["out/BeamAngleX_1/out/SHA256SUMS"] = (sums if sums is not None else
                                                    f"{hashlib.sha256(pe.encode()).hexdigest()}  protected-end.json\n")
        for rel, text in files.items():
            if rel != drop:
                (d / rel).write_text(text)
        return name

    def build(self, phase, pilot_out=None):
        return fill.build(phase, str(self.bdir), pilot_out)

    def diag(self):
        """the diag phase's inputs: its tool, the two later spent rows, and the two configs make_diag_cfg writes"""
        shutil.copy2(HERE / "eavail139_cexact_diag.py", self.bdir / "eavail139_cexact_diag.py")
        for rel in sorted({*fill.DIAG_SPENT_RECEIPTS, PILOT2_ROW, PROD_ROW}):
            (self.bdir / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(WT) / B / rel, self.bdir / rel)
        prot = mk.protected(WT)
        active, _, cvomni_sha = mk.records(WT)
        root = mk.job_root("diag")
        code = {f"{root}/deploy/{r}": mk.sha256(os.path.join(WT, r)) for r in mk.closure(WT, mk.ROOTS["diag"])}
        pl_sha = mk.sha256(str(self.bdir / "protected-list.txt"))
        for e in mk.DIAG_ENDPOINTS:
            cfg = mk.make_diag_cfg(e, root, prot, pl_sha, code, mk.root_opener(WT), active, cvomni_sha)
            (self.bdir / f"config-diag-{e}.json").write_text(json.dumps(cfg, indent=1, sort_keys=True) + "\n")
        return self


DIAG_STEPS = "receipts/diag-fetch-20261211T044301Z/sacct-steps.txt"


def _release(self):
    """the release phase's inputs: its tool, the spent rows and the diag job's rows, the committed records and code
    make_config_b2.release_cfg reads (the fill rebuilds each config whole from them, reads r2-r3), and its configs"""
    shutil.copy2(HERE / "eavail139_release_ratio.py", self.bdir / "eavail139_release_ratio.py")
    for rel in sorted({*fill.RELEASE_SPENT_RECEIPTS, DIAG_STEPS, f"{fill.DIAG_JOB}/sacct-job.txt"}):
        (self.bdir / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(WT) / B / rel, self.bdir / rel)
    for rel in (mk.ACTIVE, mk.STEP0, mk.MP2, mk.LATUNF, mk.PROD_KEPT, mk.PROTECTED_JSON, *mk.closure(WT, mk.ROOTS["release"]),
                *(f"{mk.DIAG_REPORTS}/{e}/out/diag-{e}.json" for e in mk.RELEASE_ENDPOINTS)):
        (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(WT) / rel, self.repo / rel)
        subprocess.run(["git", "-C", str(self.repo), "add", "--", rel], check=True)
    pl_sha = mk.sha256(str(self.bdir / "protected-list.txt"))
    for e in mk.RELEASE_ENDPOINTS:
        cfg = mk.release_cfg(str(self.repo), e, pl_sha)
        (self.bdir / f"config-release-{e}.json").write_text(json.dumps(cfg, indent=1, sort_keys=True) + "\n")
    return self


Rig.release = _release


def lines(text):
    return {l.split("=", 1)[0]: l.split("=", 1)[1] for l in text.splitlines() if "=" in l and not l.startswith(" ")}


class Case(unittest.TestCase):
    def rig(self):
        r = Rig()
        self.addCleanup(r._td.cleanup)
        return r

    def built(self, r, phase, pilot_out=None):
        """a fill that must succeed: a refusal is a test FAILURE, never an ERROR (the mutant runner scores an
        ERROR as INVALID)"""
        try:
            return r.build(phase, pilot_out)
        except SystemExit as e:
            raise self.failureException(f"the fill refused: {e.code}") from None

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
        v = lines(self.built(r, "pilot"))
        self.assertEqual((v["ENV_SHA"], v["LIMIT"], v["PAR"]), ("none", "01:00:00", "1"))

    def test_the_pilot_refuses_a_pilot_out(self):
        r = self.rig()
        self.refuses(r, "pilot", r.pilot_fetch(), "for prod only")


class TestProd(Case):
    def test_a_good_pilot_fills_prod(self):
        r = self.rig()
        v = lines(self.built(r, "prod", r.pilot_fetch()))
        par = min(9, math.floor(0.80 * 487802 * 2**20 / (100 * 2**30)))
        limit = (fill.CAP_S - SPENT_PILOT1 - 1200) // 60 * 60
        self.assertEqual(v["PAR"], str(par))
        self.assertEqual(v["ENV_SHA"], ENV_SHA)
        self.assertEqual(v["LIMIT_S"], str(limit))
        self.assertEqual(v["LIMIT"], f"{limit // 3600:02d}:{limit % 3600 // 60:02d}:00")
        self.assertLessEqual(SPENT_PILOT1 + 1200 + int(v["LIMIT_S"]), fill.CAP_S)        # inside the cap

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

    def test_a_pilot_without_a_clean_protected_end_record_refuses(self):
        """cov2d's re-check (i): the pilot's end snapshot must be present, complete, unchanged, and cover exactly the
        config's protected paths; its absence is a refusal, never a pass"""
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(drop="out/BeamAngleX_1/out/protected-end.json"), "lacks")
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(drop="out/BeamAngleX_1/out/SHA256SUMS"), "lacks")
        for sums in ("", "0" * 64 + "  protected-end.json\n"):          # read b2-a1-r2: unlisted, or another sha
            r = self.rig()
            self.refuses(r, "prod", r.pilot_fetch(sums=sums), "not listed at its sha")
        rows = lambda ps: [{"path": q} for q in ps]
        for pend in (lambda ps: {"complete": True, "changed": [],               # read b2-a1-r2: contradictory rows
                                 "before": [dict(x, atime_ns=1) for x in rows(ps)],
                                 "after": [dict(x, atime_ns=2) for x in rows(ps)]},lambda ps: {"complete": True, "changed": [[ps[0], ["atime_ns"]]], "before": rows(ps), "after": rows(ps)},
                     lambda ps: {"changed": [], "before": rows(ps), "after": rows(ps)},
                     lambda ps: {"complete": True, "changed": [], "before": rows(ps[1:]), "after": rows(ps[1:])},
                     lambda ps: {"complete": True, "changed": [], "before": rows(ps), "after": rows(ps[:-1])},
                     lambda ps: {"complete": True, "before": rows(ps), "after": rows(ps)},
                     lambda ps: [1]):
            r = self.rig()
            self.refuses(r, "prod", r.pilot_fetch(pend=pend), "protected-end.json")

    def test_m15_a_pilot_without_an_env_sha_refuses(self):
        for bad in (None, "none", "x" * 64):
            r = self.rig()
            self.refuses(r, "prod", r.pilot_fetch(env_sha=bad), "env_sha256")

    def test_m17_a_pilot_too_slow_for_the_cap_refuses(self):
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(elapsed=3000), "remain under")

    def test_m17_the_boundary(self):
        """ceil(9/PAR) * elapsed * 1.25 <= floor((CAP_S - SPENT - elapsed)/60)*60, PAR 3, SPENT 759 (pilot 1):
        elapsed 1488 fits, 1489 does not (without the charge the boundary was 1648)"""
        r = self.rig()
        self.built(r, "prod", r.pilot_fetch(name="a", elapsed=1488))
        self.refuses(r, "prod", r.pilot_fetch(name="b", elapsed=1489), "remain under")


# pilot 1 (job 62948219): its committed sacct row's ElapsedRaw x node=, read here with csv, apart from the fill's parser
def _spent_pilot1():
    import csv
    with open(Path(WT) / B / "receipts/pilot-fetch-20261210T080522Z/sacct-job.txt", newline="") as f:
        (row,) = [r for r in csv.reader(f, delimiter="|") if r]
    tres = dict(kv.split("=", 1) for kv in row[5].split(","))
    return row[0], int(row[4]) * int(tres["node"])


PILOT1_JID, SPENT_PILOT1 = _spent_pilot1()


class TestSpentCharge(Case):
    """AMENDMENT 2: pilot 1's node-seconds are charged to the 2.18 node-hour cap before production is priced."""

    def test_pilot_1_is_the_charged_job(self):
        self.assertEqual(fill.SPENT_RECEIPTS, ["receipts/pilot-fetch-20261210T080522Z/sacct-job.txt"])
        self.assertEqual((PILOT1_JID, SPENT_PILOT1), ("62948219", 759))      # the committed row: 759 s on 1 node

    def test_the_spent_node_seconds_lower_the_prod_wall(self):
        r = self.rig()
        v = lines(self.built(r, "prod", r.pilot_fetch()))
        self.assertEqual(v["LIMIT_S"], str((fill.CAP_S - 759 - 1200) // 60 * 60))

    def test_a_spent_job_on_two_nodes_is_charged_twice_its_elapsed(self):
        r = self.rig()
        p = r.bdir / fill.SPENT_RECEIPTS[0]
        p.write_text(p.read_text().replace(",node=1|", ",node=2|"))
        v = lines(self.built(r, "prod", r.pilot_fetch()))
        self.assertEqual(v["LIMIT_S"], str((fill.CAP_S - 2 * 759 - 1200) // 60 * 60))

    def test_the_pilot_being_priced_cannot_be_a_spent_job(self):
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(jid=PILOT1_JID), "already charged")

    def test_a_spent_receipt_that_is_missing_or_unreadable_refuses(self):
        for bad in (None, "", "62948219|eav139_b2pil|FAILED|11:0|759|billing=256,cpu=256|regular_1|m3246|\n",
                    "62948219|eav139_b2pil|FAILED|11:0|x|billing=256,node=1|regular_1|m3246|\n",
                    "a|b\n", "62948219|eav139_b2pil|FAILED|11:0|759|node=1|r|m|\n62948219|e|F|1|759|node=1|r|m|\n"):
            r = self.rig()
            p = r.bdir / fill.SPENT_RECEIPTS[0]
            if bad is None:
                p.unlink()
            else:
                p.write_text(bad)
            self.refuses(r, "prod", r.pilot_fetch(), "spent job" if bad is None else None)

    def test_the_pilot_limit_fits_the_cap_left_and_the_boundary(self):
        lim = int(fill.PHASES["pilot"]["LIMIT_S"])           # the 01:00:00 value itself is pinned by TestPilot
        self.assertLessEqual(SPENT_PILOT1 + lim, fill.CAP_S)
        for elapsed, ok in ((fill.CAP_S - lim, True), (fill.CAP_S - lim + 1, False)):
            r = self.rig()
            p = r.bdir / fill.SPENT_RECEIPTS[0]
            p.write_text(p.read_text().replace("|759|", f"|{elapsed}|"))
            if ok:
                try:
                    v = r.build("pilot")
                except SystemExit as e:
                    self.fail(f"the pilot at the boundary refused: {e.code}")
                self.assertIn(f"LIMIT_S={lim}", v)
            else:
                self.refuses(r, "pilot", None, "remaining cap")

    def test_the_pins_are_the_bytes_that_were_priced(self):
        """read b2-a2-r1: a file changed after the fill parsed it must not be what the connect pins"""
        for phase in ("pilot", "prod"):
            r = self.rig()
            out = r.pilot_fetch() if phase == "prod" else None
            sp = r.bdir / fill.SPENT_RECEIPTS[0]
            sj = r.bdir / out / "sacct-job.txt" if out else None
            before = {sp: hashlib.sha256(sp.read_bytes()).hexdigest()}
            if sj:
                before[sj] = hashlib.sha256(sj.read_bytes()).hexdigest()
            orig_spent, orig_par = fill.spent_s, fill.pilot_par

            def swap_after(fn):
                def w(*a, **kw):
                    res = fn(*a, **kw)
                    for f in before:
                        f.write_text(f.read_text() + "# changed after the read\n")
                    return res
                return w
            if phase == "pilot":
                fill.spent_s = swap_after(orig_spent)
            else:
                fill.pilot_par = swap_after(orig_par)
            try:
                v = self.built(r, phase, out)
            finally:
                fill.spent_s, fill.pilot_par = orig_spent, orig_par
            for f, h in before.items():
                self.assertIn(f"{h} {B}/{f.relative_to(r.bdir)}", v, (phase, f))

    def test_a_signed_pilot_elapsed_refuses(self):
        r = self.rig()
        self.refuses(r, "prod", r.pilot_fetch(elapsed=-1200), "ElapsedRaw")

    def test_a_pilot_not_on_one_node_refuses(self):
        r = self.rig()
        out = r.pilot_fetch()
        p = r.bdir / out / "sacct-job.txt"
        p.write_text(p.read_text().replace(",node=1|", ",node=2|"))
        self.refuses(r, "prod", out, "not node=1")

    def test_a_contradictory_node_count_refuses(self):
        """read b2-a2-r2: node=1,node=2 is not one node, for the pilot or for a spent job"""
        r = self.rig()
        out = r.pilot_fetch()
        p = r.bdir / out / "sacct-job.txt"
        p.write_text(p.read_text().replace(",node=1|", ",node=1,node=2|"))
        self.refuses(r, "prod", out, "not node=1")
        r = self.rig()
        p = r.bdir / fill.SPENT_RECEIPTS[0]
        p.write_text(p.read_text().replace(",node=1|", ",node=1,node=2|"))
        self.refuses(r, "prod", r.pilot_fetch(), "no single node=")

    def test_one_job_in_two_spent_receipts_is_refused(self):
        r = self.rig()
        second = "receipts/pilot-fetch-copy/sacct-job.txt"
        (r.bdir / second).parent.mkdir(parents=True)
        shutil.copy2(r.bdir / fill.SPENT_RECEIPTS[0], r.bdir / second)
        orig = list(fill.SPENT_RECEIPTS)
        fill.SPENT_RECEIPTS[:] = orig + [second]
        try:
            self.refuses(r, "prod", r.pilot_fetch(), "charged twice")
        finally:
            fill.SPENT_RECEIPTS[:] = orig

    def test_the_pilot_connect_pins_the_spent_receipt(self):
        r = self.rig()
        v = self.built(r, "pilot")
        want = hashlib.sha256((r.bdir / fill.SPENT_RECEIPTS[0]).read_bytes()).hexdigest()
        self.assertIn(f"{want} {B}/{fill.SPENT_RECEIPTS[0]}", v)

    def test_the_prod_connect_pins_the_spent_receipt(self):
        r = self.rig()
        v = self.built(r, "prod", r.pilot_fetch())
        want = hashlib.sha256((r.bdir / fill.SPENT_RECEIPTS[0]).read_bytes()).hexdigest()
        self.assertIn(f"{want} {B}/{fill.SPENT_RECEIPTS[0]}", v)


PILOT2_FETCH = "receipts/pilot2-fetch-20261210T161657Z"


def _pilot2():
    """pilot 2 (job 62962198): its committed sacct row, read with csv apart from the fill's parser"""
    import csv
    with open(Path(WT) / B / PILOT2_FETCH / "sacct-job.txt", newline="") as f:
        (row,) = [r for r in csv.reader(f, delimiter="|") if r]
    tres = dict(kv.split("=", 1) for kv in row[5].split(","))
    return row[0], int(row[4]), int(tres["node"])


class TestCapGate(Case):
    """The director (2026-12-10, prod pricing): pilot 2 prices prod and is charged once, through the pilot term; the
    worst case is 7,841 of 7,848 node-s, so a LIMIT_S that would carry the total past the cap is REFUSED at fill time."""

    def gate_passes(self, spent, elapsed, limit_s):
        try:
            fill.cap_gate(spent, elapsed, limit_s)
        except SystemExit as e:                          # a refusal is a FAILURE here, never an ERROR
            self.fail(f"the cap gate refused {(spent, elapsed, limit_s)}: {e.code}")

    def gate_refuses(self, spent, elapsed, limit_s, why):
        with self.assertRaises(SystemExit) as cm:
            fill.cap_gate(spent, elapsed, limit_s)
        self.assertTrue(str(cm.exception.code).startswith("REFUSED"), cm.exception.code)
        self.assertIn(why, str(cm.exception.code))

    def test_the_real_pilot_2_prices_prod_inside_the_cap(self):
        jid, elapsed, nodes = _pilot2()
        self.assertEqual((jid, elapsed, nodes), ("62962198", 1202, 1))
        try:
            pp = fill.pilot_par(str(Path(WT) / B), PILOT2_FETCH)   # read-only, on the committed receipt
        except SystemExit as e:                          # a refusal is a FAILURE here, never an ERROR
            self.fail(f"pilot 2's committed fetch was refused: {e.code}")
        self.assertEqual((pp["par"], pp["elapsed"], pp["spent_s"]), (9, 1202, SPENT_PILOT1))
        self.assertEqual(pp["limit_s"], (7848 - 759 - 1202) // 60 * 60)                  # 5880
        self.assertEqual(fill.CAP_S - (SPENT_PILOT1 + elapsed + pp["limit_s"]), 7)       # the 7 s margin
        self.assertNotIn(f"{B}/{PILOT2_FETCH}/sacct-job.txt", [f"{B}/{r}" for r in fill.SPENT_RECEIPTS])

    def test_a_limit_past_the_cap_is_refused(self):
        lim = (fill.CAP_S - SPENT_PILOT1 - 1202) // 60 * 60
        self.gate_passes(SPENT_PILOT1, 1202, lim)
        self.gate_refuses(SPENT_PILOT1, 1202, lim + 60, "over the")

    def test_the_boundary_is_the_cap_itself(self):
        self.gate_passes(0, fill.CAP_S - 60, 60)
        self.gate_refuses(1, fill.CAP_S - 60, 60, "over the")

    def test_a_limit_that_is_not_whole_minutes_refuses(self):
        for bad in (0, -60, 5881, 5880.0, "5880", None, True):
            self.gate_refuses(SPENT_PILOT1, 1202, bad, "whole number of minutes")
        for spent, elapsed in ((-1, 1202), (759, 0), (759.0, 1202), (759, "1202")):
            self.gate_refuses(spent, elapsed, 60, "whole node-seconds")

    def test_the_fill_refuses_a_priced_limit_past_the_cap(self):
        """a pricing change that hands the anchors a LIMIT_S past the cap refuses at the fill's own gate"""
        orig = fill.pilot_par

        def bumped(*a):
            d = orig(*a)
            d["limit_s"] += 60                    # one minute more than the cap leaves (the margin is under 60 s)
            return d
        fill.pilot_par = bumped
        try:
            r = self.rig()
            self.refuses(r, "prod", r.pilot_fetch(), "over the")
        finally:
            fill.pilot_par = orig

    def test_prod_never_fills_the_unpriced_default(self):
        with self.assertRaises(SystemExit) as cm:
            fill.anchors("prod", [], [], 9, ENV_SHA, None)
        self.assertIn("no priced LIMIT_S", str(cm.exception.code))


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
        text = self.built(r, "pilot")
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
        self.assertIn(f"\n{want} {rel}", self.built(r, "pilot"))

    def test_the_fill_reads_each_config_once(self):
        """read b2-a1-r2: the bytes pinned in FILES_SHA are the bytes validated: no second open of a config in which
        it could be replaced"""
        import builtins
        r = self.rig()
        opened, real = [], builtins.open

        def counting(f, *a, **k):
            opened.append(os.path.basename(str(f)))
            return real(f, *a, **k)
        fill.open = counting                                   # module globals shadow the builtin
        try:
            text = self.built(r, "pilot")
        finally:
            del fill.open
        self.assertEqual(opened.count("config-pilot-BeamAngleX_1.json"), 1, opened)
        raw = (r.bdir / "config-pilot-BeamAngleX_1.json").read_bytes()
        self.assertIn(hashlib.sha256(raw).hexdigest(), text)

    def s8_files(self, r):
        """fill.s8_files on the rig's configs: its rows, or the refusal (a crash is a failure, never an ERROR)"""
        names = sorted(x.name for x in r.bdir.glob("config-*.json"))
        try:
            return fill.s8_files(str(r.bdir), names), None
        except SystemExit as e:
            return None, str(e.code)
        except Exception as e:
            self.fail(f"s8_files crashed instead of refusing: {e!r}")

    def test_an_s8_record_not_at_its_pinned_sha_refuses(self):
        """the pre-GO item 4 (2026-12-09): the record's bytes change and its meaning does not (re-serialised), so the
        record-pin check alone refuses; s8_files returns no rows"""
        r = self.rig()
        p = r.repo / S8REL / "BeamAngleX_1.json"
        p.write_text(json.dumps(json.loads(p.read_text()), indent=3, sort_keys=True) + "\n")
        rows, why = self.s8_files(r)
        self.assertIsNone(rows, "s8_files accepted a record whose bytes are not the pinned ones")
        self.assertTrue(why.startswith("REFUSED"), why)
        self.refuses(r, "pilot", None, "record pin")

    def test_a_missing_s8_record_refuses_and_does_not_crash(self):
        r = self.rig()
        (r.repo / S8REL / "BeamAngleX_1.json").unlink()
        rows, why = self.s8_files(r)
        self.assertIsNone(rows)
        self.assertIn("not a tracked regular file", why)

    def test_a_record_file_named_for_no_endpoint_holding_this_endpoints_bytes_refuses(self):
        """the pre-GO item 4 (2026-12-09): a byte copy of BeamAngleX_1's record under another name, pinned at its sha;
        every other check reads BeamAngleX_1.json itself and passes, so only the name check refuses"""
        r = self.rig()
        src = r.repo / S8REL / "BeamAngleX_1.json"
        cp = r.repo / S8REL / "elsewhere.json"
        cp.write_bytes(src.read_bytes())
        p = r.bdir / "config-pilot-BeamAngleX_1.json"
        c = json.loads(p.read_text())
        c["records"]["s8"] = {f"{S8REL}/elsewhere.json": hashlib.sha256(cp.read_bytes()).hexdigest()}
        p.write_text(json.dumps(c))
        rows, why = self.s8_files(r)
        self.assertIsNone(rows, f"s8_files accepted a record not named for its endpoint: {rows}")
        self.assertIn("is not endpoint BeamAngleX_1's", why)

    def test_a_config_naming_no_s8_record_refuses(self):
        r = self.rig()
        p = r.bdir / "config-pilot-BeamAngleX_1.json"
        c = json.loads(p.read_text()); c["records"].pop("s8"); p.write_text(json.dumps(c))
        self.refuses(r, "pilot", None, "no single section 8 record")

    def test_the_generated_plan_names_no_protected_path_in_any_form(self):
        """read b2-a1-r1 B1: the driver's pre-flight scan (every string of every step, relative words resolved against
        tool_cwd; code keys; env values) finds nothing in the generated configs, against the real 36-path list"""
        import eavail139_b2_job as job
        r = self.rig()
        names = sorted(x.name for x in r.bdir.glob("config-*.json"))
        self.assertEqual(len(names), 10)
        for n in names:
            c = json.loads((r.bdir / n).read_text())
            self.assertEqual(len(c["protected"]), 36, n)
            self.assertEqual(job.protected_hits(c, list(c["code"]) + list(job.strings_in(c.get("env", {})))), [], n)
            for s in c["steps"]:
                self.assertEqual(job.protected_hits(c, list(job.strings_in(s)), s.get("tool_cwd")), [], (n, s["name"]))
            i = {s["name"]: k for k, s in enumerate(c["steps"])}
            for s in c["steps"]:
                for x in s.get("exempt_root_inputs", []):
                    v = [k for k, w in enumerate(c["steps"]) if w.get("kind") == "verify" and w.get("src") == x]
                    self.assertTrue(v and v[0] < i[s["name"]], (n, s["name"]))
                    self.assertTrue(s.get("receipt"), (n, s["name"]))

    def test_a_config_repointed_at_another_endpoints_record_refuses(self):
        """read b2-a1-r1 MAJOR: the fill validated only a record's name and digest"""
        r = self.rig()
        p = r.bdir / "config-pilot-BeamAngleX_1.json"
        c = json.loads(p.read_text())
        rel = f"{S8REL}/BeamAngleY_0.json"
        c["records"]["s8"] = {rel: hashlib.sha256((r.repo / rel).read_bytes()).hexdigest()}
        p.write_text(json.dumps(c))
        self.refuses(r, "pilot", None, "is not endpoint BeamAngleX_1's")

    def test_a_config_whose_consume_sha_is_not_its_records_refuses(self):
        r = self.rig()
        p = r.bdir / "config-pilot-BeamAngleX_1.json"
        c = json.loads(p.read_text())
        [x for x in c["steps"] if x.get("kind") == "consume" and x["role"] == "bkg"][0]["sha256"] = "0" * 64
        p.write_text(json.dumps(c))
        self.refuses(r, "pilot", None, "are not section 8's record")

    def test_an_embedded_record_failing_the_bind_time_cnull_refuses(self):
        r = self.rig()
        q = r.repo / S8REL / "BeamAngleX_1.json"
        rec = json.loads(q.read_text()); rec["test_ii"]["equal"] = False
        q.write_text(json.dumps(rec)); subprocess.run(["git", "-C", str(r.repo), "add", "--", str(q)], check=True)
        p = r.bdir / "config-pilot-BeamAngleX_1.json"
        c = json.loads(p.read_text()); c["records"]["s8"] = {f"{S8REL}/BeamAngleX_1.json": hashlib.sha256(q.read_bytes()).hexdigest()}
        p.write_text(json.dumps(c))
        self.refuses(r, "pilot", None, "BIND-TIME C-NULL fails")

    def test_a_config_naming_two_s8_records_refuses(self):
        r = self.rig()
        p = r.bdir / "config-pilot-BeamAngleX_1.json"
        c = json.loads(p.read_text()); c["records"]["s8"]["s8rec/BeamAngleY_0.json"] = "0" * 64; p.write_text(json.dumps(c))
        self.refuses(r, "pilot", None, "no single section 8 record")


PILOT2_ROW = "receipts/pilot2-fetch-20261210T161657Z/sacct-job.txt"
PROD_ROW = "receipts/prod-fetchend-20261210T235317Z/sacct-job.txt"


def _sacct_node_s(rel):
    """a committed sacct row's (JobID, ElapsedRaw x node=), read with csv, apart from the fill's parser"""
    import csv
    with open(Path(WT) / B / rel, newline="") as f:
        (row,) = [r for r in csv.reader(f, delimiter="|") if r]
    tres = dict(kv.split("=", 1) for kv in row[5].split(","))
    return row[0], int(row[4]) * int(tres["node"])


class TestDiag(Case):
    """The director (2026-12-10, route (A)): a READ-ONLY diag phase after prod 62979872's C-EXACT DIFFER on the two
    MINOS endpoints: PAR 1, LIMIT 00:35:00, NAME eav139_b2dg, ENV_SHA the pilot's, its cap gate over SPENT = pilot 1 +
    pilot 2 + prod, the diag tool pinned; the pilot and prod connects unchanged."""
    PROD_LINES = list(fill.DIAG_LINES)

    def drig(self):
        return self.rig().diag()

    def test_the_diag_phase_is_the_directors(self):
        self.assertEqual(fill.PHASES["diag"], {"NAME": "eav139_b2dg", "LIMIT": "00:35:00", "LIMIT_S": "2100"})
        self.assertEqual(mk.DIAG_ENDPOINTS, ["Muon_Energy_MINOS_0", "Muon_Energy_MINOS_1"])
        self.assertEqual(mk.ROOT_NAMES["diag"], "eav139-b2-diag")
        self.assertEqual(fill.COUNT, {"pilot": 1, "prod": 9, "diag": 2, "release": 2, "rerun": 1})

    def test_the_diag_spent_is_pilot_1_pilot_2_and_prod(self):
        self.assertEqual(fill.DIAG_SPENT_RECEIPTS, ["receipts/pilot-fetch-20261210T080522Z/sacct-job.txt",
                                                   "receipts/pilot2-fetch-20261210T161657Z/sacct-job.txt",
                                                   "receipts/prod-fetchend-20261210T235317Z/sacct-job.txt"])
        rows = [_sacct_node_s(r) for r in fill.DIAG_SPENT_RECEIPTS]
        self.assertEqual(rows, [("62948219", 759), ("62962198", 1202), ("62979872", 1901)])
        spent, pins = fill.spent_s(str(Path(WT) / B), None, fill.DIAG_SPENT_RECEIPTS)
        self.assertEqual(spent, 3862)
        self.assertEqual([r for r, _ in pins], fill.DIAG_SPENT_RECEIPTS)
        self.assertEqual(fill.diag_cap_gate(spent, 2100), 7848 - 3862 - 2100)       # 1886 node-s would remain

    def test_diag_fills_par_1_its_limit_and_the_pilots_env_sha(self):
        r = self.drig()
        v = lines(self.built(r, "diag", r.pilot_fetch()))
        self.assertEqual((v["PHASE"], v["NAME"], v["LIMIT"], v["LIMIT_S"], v["PAR"], v["ENV_SHA"]),
                         ("diag", "eav139_b2dg", "00:35:00", "2100", "1", ENV_SHA))
        self.assertEqual(v["ROOT"], "/pscratch/sd/j/josephrb/eav139-b2-diag")

    def test_diag_needs_a_pilot_out(self):
        self.refuses(self.drig(), "diag", None, "needs --pilot-out")

    def test_diag_pins_its_tool_its_configs_the_spent_rows_and_no_section_8_record(self):
        r = self.drig()
        out = r.pilot_fetch()
        t = self.built(r, "diag", out)
        for n in fill.DIAG_FIXED + [f"config-diag-{e}.json" for e in mk.DIAG_ENDPOINTS] + fill.DIAG_SPENT_RECEIPTS \
                + [f"{out}/sacct-job.txt", f"{out}/out/BeamAngleX_1/out/preflight.json"]:
            self.assertIn(f"{hashlib.sha256((r.bdir / n).read_bytes()).hexdigest()} {B}/{n}", t, n)
        self.assertNotIn("config-prod-", t)
        self.assertNotIn(S8REL, t)
        for rel in fill.DIAG_SPENT_RECEIPTS:
            self.assertEqual(t.count(f" {B}/{rel}"), 1, rel)

    def test_only_diag_gets_the_diag_lines(self):
        r = self.drig()
        texts = {"pilot": self.built(r, "pilot"), "prod": self.built(r, "prod", r.pilot_fetch(name="p")),
                 "diag": self.built(r, "diag", r.pilot_fetch(name="d"))}
        tmpl = (r.bdir / "eavail139_b2_connect.template.sh").read_text().split("\n")
        for old, new in fill.DIAG_LINES.items():
            self.assertEqual(tmpl.count(old), 1)
            for ph in ("pilot", "prod"):
                self.assertIn(old, texts[ph].split("\n"), ph)
                self.assertNotIn(new, texts[ph].split("\n"), ph)
            self.assertIn(new, texts["diag"].split("\n"))
            self.assertNotIn(old, texts["diag"].split("\n"))
        d = texts["diag"]
        self.assertIn('"diag-$e.json"', d)
        self.assertNotIn("cexact-$e.json", d)
        self.assertIn("diag:*)", d)

    def test_the_diag_connects_m15_case_admits_diag_with_a_sha_only(self):
        r = self.drig()
        d = self.built(r, "diag", r.pilot_fetch())
        case = d[d.index('case "$PHASE:$ENV_SHA" in'):]
        case = case[:case.index("esac")]
        for env, ok in (("none", False), ("e" * 64, True), ("E" * 64, False), ("e" * 63, False)):
            p = subprocess.run(["bash", "-c", 'refuse() { exit "$1"; }\nPHASE=diag\nENV_SHA="$1"\n' + case + "esac\n",
                                "x", env], capture_output=True, text=True)
            self.assertEqual(p.returncode == 0, ok, (env, p.returncode, p.stderr))

    def test_the_diag_cap_gate_boundary(self):
        lim = int(fill.PHASES["diag"]["LIMIT_S"])
        self.assertEqual(fill.diag_cap_gate(fill.CAP_S - lim, lim), 0)
        for spent, limit_s, why in ((fill.CAP_S - lim + 1, lim, "over the"), (3862, 2101, "whole number of minutes"),
                                    (3862, 0, "whole number"), (3862, "2100", "whole number"), (3862, True, "whole"),
                                    (0, 2100, "whole node-seconds"), (3862.0, 2100, "whole node-seconds")):
            with self.assertRaises(SystemExit) as cm:
                fill.diag_cap_gate(spent, limit_s)
            self.assertTrue(str(cm.exception.code).startswith("REFUSED"), cm.exception.code)
            self.assertIn(why, str(cm.exception.code))

    def test_a_diag_past_the_cap_refuses_and_the_boundary_fills(self):
        """prod's row raised until SPENT + 2100 meets the cap (fills), then one second more (refuses)"""
        top = fill.CAP_S - 2100 - 759 - 1202
        for elapsed, ok in ((top, True), (top + 1, False)):
            r = self.drig()
            p = r.bdir / PROD_ROW
            p.write_text(p.read_text().replace("|1901|", f"|{elapsed}|"))
            if ok:
                self.built(r, "diag", r.pilot_fetch())
            else:
                self.refuses(r, "diag", r.pilot_fetch(), "over the")

    def test_a_missing_or_doubled_diag_spent_row_refuses(self):
        r = self.drig()
        (r.bdir / PROD_ROW).unlink()
        self.refuses(r, "diag", r.pilot_fetch(), "spent job")
        r = self.drig()
        shutil.copy2(r.bdir / PILOT2_ROW, r.bdir / PROD_ROW)
        self.refuses(r, "diag", r.pilot_fetch(), "charged twice")

    def test_a_pin_read_twice_with_different_bytes_refuses(self):
        r = self.drig()
        out = r.pilot_fetch()
        orig = fill.spent_s

        def other(bdir, jid, receipts=None):       # pilot 1's row, as pilot_par read it, then other bytes for diag
            total, pins = orig(bdir, jid, receipts)
            return total, (pins if receipts is None else [(n, "0" * 64) for n, _ in pins])
        fill.spent_s = other
        try:
            self.refuses(r, "diag", out, "read twice with different bytes")
        finally:
            fill.spent_s = orig

    def test_the_diag_roster(self):
        r = self.drig()
        (r.bdir / "config-diag-Muon_Energy_MINOS_1.json").unlink()
        self.refuses(r, "diag", r.pilot_fetch(), "not 2")
        r = self.drig()
        (r.bdir / "config-diag-Muon_Energy_MINOS_1.json").rename(r.bdir / "config-diag-Muon_Energy_MINERvA_1.json")
        self.refuses(r, "diag", r.pilot_fetch(), "not the roster")
        for k, v in (("pilot", True), ("ns", "/pscratch/sd/j/josephrb/eav139-b2-prod/Muon_Energy_MINOS_0"),
                     ("env_prefix", "/elsewhere"), ("protected_list_sha256", "0" * 64)):
            r = self.drig()
            p = r.bdir / "config-diag-Muon_Energy_MINOS_0.json"
            c = json.loads(p.read_text()); c[k] = v; p.write_text(json.dumps(c))
            self.refuses(r, "diag", r.pilot_fetch(), "config-diag-Muon_Energy_MINOS_0.json has")


class TestDiagConfigs(unittest.TestCase):
    """make_config_b2's diag configs: verify the CFS lateral, then the read-only diag tool under C-EXACT's interpreter;
    no consume, no patch, no C-EXACT, nothing written but the report; each loads through the driver's own loader."""

    @classmethod
    def setUpClass(cls):
        import eavail139_b2_job as job
        cls.job = job
        cls.td = tempfile.TemporaryDirectory(prefix="b2-diagcfg-")
        cls.r = Rig().diag()
        cls.cfgs = {e: json.loads((cls.r.bdir / f"config-diag-{e}.json").read_text()) for e in mk.DIAG_ENDPOINTS}

    @classmethod
    def tearDownClass(cls):
        cls.r._td.cleanup()
        cls.td.cleanup()

    def test_each_diag_config_is_verify_then_the_diag_tool(self):
        active, _, cvomni_sha = mk.records(WT)
        for e, c in self.cfgs.items():
            p = Path(self.td.name) / f"{e}.json"
            p.write_text(json.dumps(c))
            self.job.load_config(str(p))                         # the driver's own config loader accepts it
            self.assertEqual([(s["kind"], s["name"]) for s in c["steps"]], [("verify", f"verify-{e}"),
                                                                           ("tool", f"diag-{e}")])
            v, t = c["steps"]
            omni = f"{mk.CFSDIR}/runEventLoopOmniFold_5D_MEFHC_active_{e}.root"
            self.assertEqual((v["src"], v["sha256"]), (omni, active[e][1]))
            self.assertEqual(os.path.basename(omni), active[e][0])
            root = "/pscratch/sd/j/josephrb/eav139-b2-diag"
            self.assertEqual((c["ns"], c["out"], c["pilot"], c["endpoint"]), (f"{root}/{e}", f"{root}/{e}/out", False, e))
            self.assertEqual(t["tool"], f"{root}/deploy/{mk.DIAG_TOOL}")
            self.assertEqual((t["python"], t["python_env_prefix"], t["probe_imports"]),
                             (mk.CX_PYTHON, mk.CX_ENV_PREFIX, ["numpy", "uproot"]))
            self.assertEqual(t["inputs"], [omni, mk.CVOMNI])
            self.assertEqual(t["receipt"], f"{root}/{e}/out/diag-{e}.json")
            self.assertEqual(t["argv"], ["--cv", mk.CVOMNI, "--cv-sha256", cvomni_sha, "--lateral", omni,
                                         "--out", t["receipt"]])
            self.assertNotIn("outputs", t)
            self.assertNotIn("require_verdict", t)
            self.assertNotIn("s8", c["records"])

    def test_the_diag_configs_pin_the_diag_tool_and_c_exact(self):
        root = "/pscratch/sd/j/josephrb/eav139-b2-diag/deploy"
        for c in self.cfgs.values():
            for rel in (mk.DIAG_TOOL, f"{mk.BINDING}/eavail139_cexact.py", f"{mk.BINDING}/eavail139_b2_job.py"):
                self.assertEqual(c["code"].get(f"{root}/{rel}"), mk.sha256(os.path.join(WT, rel)), rel)

    def test_pilot_and_prod_pin_no_diag_tool(self):
        self.assertEqual(mk.ROOTS["pilot"], mk.ROOTS_M)
        self.assertEqual(mk.ROOTS["prod"], mk.ROOTS_M)
        self.assertNotIn(mk.DIAG_TOOL, mk.closure(WT, mk.ROOTS_M))


class TestS8Records(unittest.TestCase):
    """make_config_b2.s8_records, the BIND-TIME C-NULL: each endpoint's committed section 8 record must show the dump
    passed, its signal npz equal to the latunf pin, and both outputs written into S8_DUMPS"""
    EPS = ["BeamAngleX_1", "MuonResolution_0"]

    @classmethod
    def setUpClass(cls):
        cls.ref = mk.records(WT)[1]

    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="b2-s8rec-")
        self.repo = Path(self._td.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        (self.repo / S8REL).mkdir()
        for e in self.EPS:
            self.write(e, self.good(e))

    def tearDown(self):
        self._td.cleanup()

    def good(self, e):
        return b2_fixture.s8_record(e, self.ref[e], hashlib.sha256(f"bkg-{e}".encode()).hexdigest())

    def write(self, e, rec, add=True):
        p = self.repo / S8REL / f"{e}.json"
        p.write_text(json.dumps(rec) if not isinstance(rec, str) else rec)
        if add:
            subprocess.run(["git", "-C", str(self.repo), "add", "--", str(p)], check=True)

    def bind(self, rel_dir=S8REL):
        return mk.s8_records(str(self.repo), rel_dir, self.EPS, self.ref)

    def refuses(self, why, rel_dir=S8REL):
        with self.assertRaises(SystemExit) as cm:
            self.bind(rel_dir)
        self.assertIn(why, str(cm.exception.code))

    def variant(self, why, change):
        e = self.EPS[0]
        rec = self.good(e)
        change(rec)
        self.write(e, rec)
        self.refuses(why)
        self.write(e, self.good(e))

    def test_good_records_bind(self):
        got = self.bind()
        for e in self.EPS:
            rel = f"{S8REL}/{e}.json"
            self.assertEqual(got[e], (self.ref[e], hashlib.sha256(f"bkg-{e}".encode()).hexdigest(), rel,
                                      hashlib.sha256((self.repo / rel).read_bytes()).hexdigest()))

    def test_an_untracked_record_refuses(self):
        self.write(self.EPS[1], self.good(self.EPS[1]), add=False)
        subprocess.run(["git", "-C", str(self.repo), "rm", "-q", "--cached", "--", f"{S8REL}/{self.EPS[1]}.json"],
                       check=True)
        self.refuses("not a tracked regular file")

    def test_a_symlinked_or_missing_record_refuses(self):
        p = self.repo / S8REL / f"{self.EPS[1]}.json"
        q = self.repo / "elsewhere.json"
        q.write_bytes(p.read_bytes())
        p.unlink(); p.symlink_to(q)
        self.refuses("not a tracked regular file")
        p.unlink()
        self.refuses("not a tracked regular file")

    def test_a_record_that_is_not_json_refuses(self):
        self.write(self.EPS[0], "{not json")
        self.refuses("is not JSON")

    def test_a_non_relative_records_dir_refuses(self):
        self.refuses("REPO-relative", rel_dir=str(self.repo / S8REL))
        self.refuses("REPO-relative", rel_dir=f"x/../{S8REL}")

    def test_outputs_must_be_exactly_the_two_names_with_sha256s(self):
        e = self.EPS[0]
        self.variant("outputs_sha256 is not exactly", lambda r: r["outputs_sha256"].update({"extra.npz": "0" * 64}))
        self.variant("outputs_sha256 is not exactly", lambda r: r["outputs_sha256"].pop(f"lat_{e}_bkg.npz"))
        self.variant("outputs_sha256 is not exactly", lambda r: r["outputs_sha256"].update({f"lat_{e}_bkg.npz": "X"}))
        self.variant("outputs_sha256 is not exactly", lambda r: r.pop("outputs_sha256"))

    def test_a_failed_or_foreign_record_refuses(self):
        self.variant("not BeamAngleX_1, PASS, true", lambda r: r.update(verdict="FAIL"))
        self.variant("not BeamAngleX_1, PASS, true", lambda r: r.update(endpoint=self.EPS[1]))
        self.variant("not BeamAngleX_1, PASS, true", lambda r: r["test_i"].update({"pass": False}))
        self.variant("not BeamAngleX_1, PASS, true", lambda r: r["test_i"].update({"pass": "true"}))

    def test_the_bind_time_cnull(self):
        other = "a" * 64
        e = self.EPS[0]

        def all_other(r):                                    # self-consistent, but not the latunf pin
            r["test_ii"].update(new=other, pin=other)
            r["outputs_sha256"][f"lat_{e}.npz"] = other
        self.variant("BIND-TIME C-NULL fails", lambda r: r["test_ii"].update(equal=False))
        self.variant("BIND-TIME C-NULL fails", lambda r: r["test_ii"].update(new=other))
        self.variant("BIND-TIME C-NULL fails", lambda r: r["test_ii"].update(pin=other))
        self.variant("BIND-TIME C-NULL fails", lambda r: r["outputs_sha256"].update({f"lat_{e}.npz": other}))
        self.variant("BIND-TIME C-NULL fails", all_other)

    def test_the_dumper_wrote_into_s8_dumps(self):
        e = self.EPS[0]
        out, bkg = f"{mk.S8_DUMPS}/lat_{e}.npz", f"{mk.S8_DUMPS}/lat_{e}_bkg.npz"
        self.variant("are not", lambda r: r.update(cmd=["x", "--out", "/elsewhere/lat.npz", "--out-bkg", bkg]))
        self.variant("are not", lambda r: r.update(cmd=["x", "--out", out]))
        self.variant("are not", lambda r: r.update(cmd=["x", "--out", "/elsewhere/lat.npz", "--out", out,
                                                        "--out-bkg", bkg]))
        self.variant("are not", lambda r: r.pop("cmd"))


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
        # the refusal comes first: a check that goes on without --s8 is a failure whatever it then does (with the
        # refilled configs it reaches s8_files, which raises in a checkout without git; that is not a refusal)
        try:
            fill.main(["check", "pilot", str(HERE)])
        except SystemExit as e:
            self.assertIn("needs --s8", str(e))
        except Exception as e:                                    # noqa: BLE001 (any other outcome is the defect)
            self.fail(f"check without --s8 went on instead of refusing: {e!r}")
        else:
            self.fail("check without --s8 returned instead of refusing")
        with self.assertRaises(SystemExit) as e:                 # the retired option is refused, not ignored
            fill.main(["check", "pilot", str(HERE), "--hist", "/x"])



def is_main_guard(n):
    """`if __name__ == "__main__":` -- its body does not run when the module is imported (its else branch does)"""
    return (isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name)
            and n.test.left.id == "__name__" and len(n.test.comparators) == 1
            and isinstance(n.test.comparators[0], ast.Constant) and n.test.comparators[0].value == "__main__")


DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def import_time(tree):
    """What runs when the module is imported: every top-level statement but a def's or class's body (a class's own
    statements that are not defs DO run), a __main__ guard's body excluded (its else kept); plus each def's and
    class's decorators, argument defaults and bases (read b2-a2-r2)."""
    out = []

    def stmts(body):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.extend(n.decorator_list + n.args.defaults + [d for d in n.args.kw_defaults if d is not None])
            elif isinstance(n, ast.ClassDef):
                out.extend(n.decorator_list + n.bases + n.keywords)
                stmts(n.body)
            elif is_main_guard(n):
                stmts(n.orelse)
            else:
                out.append(n)
    stmts(tree.body)
    return out


def reachable_imports(wt, rel, files):
    """Third-party candidates: (module, file, def) for every import the tool can reach. Seeds: the tool file at every
    level, and each closure file's import-time code. Edges: a bare name that is a top-level def or class of the same
    file; a name bound by `from <local module> import <def>`; and alias.attr where alias names a local module. A
    reached class is walked whole (every method). Not followed: a getattr by a computed name."""
    local = {f.rsplit("/", 1)[-1][:-3]: f for f in files}
    info = {}
    for f in files:
        tree = ast.parse(open(os.path.join(wt, f)).read())
        info[f] = (tree, {n.name: n for n in tree.body if isinstance(n, DEFS)})

    def aliases(node):
        mods, names = {}, {}
        for ch in ast.walk(node):
            if isinstance(ch, ast.Import):
                for a in ch.names:
                    if a.name in local:
                        mods[a.asname or a.name] = local[a.name]
            elif isinstance(ch, ast.ImportFrom) and ch.level == 0 and ch.module in local:
                for a in ch.names:
                    names[a.asname or a.name] = (local[ch.module], a.name)
        return mods, names

    def refs(f, nodes, al):
        mods, names = al
        got = set()
        for node in nodes:
            for ch in ast.walk(node):
                if isinstance(ch, ast.Name):
                    if ch.id in info[f][1]:
                        got.add((f, ch.id))
                    if ch.id in names and names[ch.id][1] in info[names[ch.id][0]][1]:
                        got.add(names[ch.id])
                elif isinstance(ch, ast.Attribute) and isinstance(ch.value, ast.Name) and ch.value.id in mods:
                    if ch.attr in info[mods[ch.value.id]][1]:
                        got.add((mods[ch.value.id], ch.attr))
        return got

    def imports(nodes):
        got = []
        for node in nodes:
            for ch in ast.walk(node):
                if isinstance(ch, ast.Import):
                    got += [a.name for a in ch.names]
                elif isinstance(ch, ast.ImportFrom) and ch.level == 0 and ch.module:
                    got.append(ch.module)
        return got

    found, todo, seen = [], [], set()
    tree, _ = info[rel]
    found += [(m, rel, "*") for m in imports([tree])]
    todo += list(refs(rel, [tree], aliases(tree)))
    for f in files:
        if f == rel:
            continue
        t, _ = info[f]
        seed = import_time(t)
        found += [(m, f, "<import>") for m in imports(seed)]
        todo += list(refs(f, seed, aliases(t)))
    while todo:
        f, fn = todo.pop()
        if (f, fn) in seen:
            continue
        seen.add((f, fn))
        node = info[f][1][fn]
        found += [(m, f, fn) for m in imports([node])]
        todo += list(refs(f, [node], aliases(info[f][0])))
    return found, seen


class TestRelease(Case):
    """The director (2026-12-11): the READ-ONLY release check of the two WITHHELD MINOS bands: PAR 2 (memory-gated on
    the diag job's MaxRSS), LIMIT 00:20:00, NAME eav139_b2rl, ENV_SHA the pilot's, SPENT = pilot 1 + pilot 2 + prod +
    diag, KEEP_BYTES its own measured bound, the ratio tool pinned, a read-only du of the diag root at submit."""

    def rrig(self):
        return self.rig().release()

    def test_the_release_phase_is_the_directors(self):
        self.assertEqual(fill.PHASES["release"], {"NAME": "eav139_b2rl", "LIMIT": "00:20:00", "LIMIT_S": "1200"})
        self.assertEqual(mk.RELEASE_ENDPOINTS, ["Muon_Energy_MINOS_0", "Muon_Energy_MINOS_1"])
        self.assertEqual(mk.ROOT_NAMES["release"], "eav139-b2-rel")
        self.assertEqual((fill.RELEASE_PAR, fill.RELEASE_KEEP_BYTES), (2, "153600"))
        self.assertEqual(os.path.getsize(Path(WT) / B / fill.DIAG_JOB / "out.tar"), 153600)   # the measured bound

    def test_the_release_spent_is_every_job_so_far(self):
        self.assertEqual(fill.RELEASE_SPENT_RECEIPTS, [*fill.DIAG_SPENT_RECEIPTS, f"{fill.DIAG_JOB}/sacct-job.txt"])
        rows = [_sacct_node_s(r) for r in fill.RELEASE_SPENT_RECEIPTS]
        self.assertEqual(rows[-1], ("62991871", 1483))
        spent, _ = fill.spent_s(str(Path(WT) / B), None, fill.RELEASE_SPENT_RECEIPTS)
        self.assertEqual(spent, sum(n for _, n in rows))
        self.assertEqual(spent, 5345)
        self.assertEqual(fill.diag_cap_gate(spent, 1200), 1303)

    def test_release_fills_par_2_its_limit_keep_bytes_and_the_pilots_env_sha(self):
        r = self.rrig()
        v = lines(self.built(r, "release", r.pilot_fetch()))
        self.assertEqual((v["PHASE"], v["NAME"], v["LIMIT"], v["LIMIT_S"], v["PAR"], v["ENV_SHA"], v["KEEP_BYTES"]),
                         ("release", "eav139_b2rl", "00:20:00", "1200", "2", ENV_SHA, "153600"))
        self.assertEqual(v["ROOT"], "/pscratch/sd/j/josephrb/eav139-b2-rel")

    def test_release_needs_a_pilot_out(self):
        self.refuses(self.rrig(), "release", None, "needs --pilot-out")

    def test_release_pins_its_tool_configs_spent_rows_and_the_diag_memory_rows(self):
        r = self.rrig()
        out = r.pilot_fetch()
        t = self.built(r, "release", out)
        for n in fill.RELEASE_FIXED + [f"config-release-{e}.json" for e in mk.RELEASE_ENDPOINTS] \
                + fill.RELEASE_SPENT_RECEIPTS + [DIAG_STEPS, f"{out}/sacct-job.txt"]:
            self.assertIn(f"{hashlib.sha256((r.bdir / n).read_bytes()).hexdigest()} {B}/{n}", t, n)
        self.assertNotIn("eavail139_cexact_diag.py", t)
        tool = "eavail139_release_ratio.py"            # named here, not through RELEASE_FIXED
        self.assertIn(f"{hashlib.sha256((r.bdir / tool).read_bytes()).hexdigest()} {B}/{tool}", t)
        self.assertNotIn(S8REL, t)
        for rel in [*fill.RELEASE_SPENT_RECEIPTS, DIAG_STEPS]:
            self.assertEqual(t.count(f" {B}/{rel}"), 1, rel)

    def test_only_release_gets_the_release_lines(self):
        r = self.rrig()
        r.diag()
        texts = {"pilot": self.built(r, "pilot"), "prod": self.built(r, "prod", r.pilot_fetch(name="p")),
                 "diag": self.built(r, "diag", r.pilot_fetch(name="d")),
                 "release": self.built(r, "release", r.pilot_fetch(name="r"))}
        tmpl = (r.bdir / "eavail139_b2_connect.template.sh").read_text().split("\n")
        self.assertEqual(len(fill.RELEASE_LINES), 4)
        for old, new in fill.RELEASE_LINES.items():
            self.assertEqual(tmpl.count(old), 1)
            for ph in ("pilot", "prod", "diag"):
                self.assertNotIn(new, texts[ph].split("\n"), ph)
            self.assertIn(new, texts["release"].split("\n"))
        d = texts["release"]
        self.assertIn('"ratio-$e.json" pins-check.json', d)
        self.assertNotIn('"diag-$e.json"', d)
        self.assertIn("release:*)", d)
        du = [l for l in d.split("\n") if "du -sb" in l]
        self.assertEqual(len(du), 1)
        self.assertIn("'du -sb /pscratch/sd/j/josephrb/eav139-b2-diag'", du[0])
        self.assertIn("(recorded, not a gate)", du[0])
        for ph in ("pilot", "prod", "diag"):
            self.assertNotIn("du -sb", texts[ph], ph)
        p = subprocess.run(["bash", "-n"], input=d, text=True, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_the_memory_gate_boundary(self):
        """PAR 2 fills while floor(0.80 * 487802M / RSS) >= 2 and refuses at 1 (RSS written into the diag rows)"""
        for rss, ok in (("195120M", True), ("195130M", False)):
            r = self.rrig()
            p = r.bdir / DIAG_STEPS
            p.write_text(p.read_text().replace("14527384K", rss))
            if ok:
                self.built(r, "release", r.pilot_fetch())
            else:
                self.refuses(r, "release", r.pilot_fetch(), "release PAR 2 >")

    def test_memory_rows_of_another_job_or_an_unfinished_diag_refuse(self):
        r = self.rrig()
        p = r.bdir / DIAG_STEPS
        p.write_text(p.read_text().replace("62991871.batch", "62991870.batch"))
        self.refuses(r, "release", r.pilot_fetch(), "a job other than")
        r = self.rrig()
        p = r.bdir / fill.DIAG_JOB / "sacct-job.txt"
        p.write_text(p.read_text().replace("COMPLETED|0:0", "FAILED|1:0"))
        self.refuses(r, "release", r.pilot_fetch(), "COMPLETED 0:0")
        r = self.rrig()
        p = r.bdir / fill.DIAG_JOB / "sacct-job.txt"
        p.write_text(p.read_text().replace("mem=487802M,", ""))
        self.refuses(r, "release", r.pilot_fetch(), "no mem=")

    def test_untracked_code_or_a_shell_character_in_pilot_out_refuses(self):
        """read r4: an untracked module beside the closure's code, and a --pilot-out name holding a shell character
        (it is filled into the connect's shell source)"""
        r = self.rrig()
        (r.repo / "nd-unfolding" / "json.py").write_text("")   # the closure resolves 'import json' to it
        self.refuses(r, "release", r.pilot_fetch(), "untracked")
        r = self.rrig()
        for name in ("pilot$review", "pilot`x`", 'pilot"q'):
            with self.subTest(name=name):
                self.refuses(r, "release", r.pilot_fetch(name=name), "is not a directory inside the binding directory")

    def test_the_memory_rows_are_the_diag_jobs_batch_step(self):
        """read r1 (MAJOR): another job id in both receipts, a missing .batch row (the extern given a MaxRSS), or a
        two-node allocation all refuse"""
        job, steps = f"{fill.DIAG_JOB}/sacct-job.txt", DIAG_STEPS
        cases = {
            "not the diag job": {job: lambda s: s.replace("62991871", "62991872"),
                                 steps: lambda s: s.replace("62991871", "62991872")},
            ".batch row": {steps: lambda s: "\n".join(l if not l.startswith("62991871.extern") else
                                                      "62991871.extern|1K||1485"
                                                      for l in s.splitlines() if ".batch" not in l) + "\n"},
            "exactly one node": {job: lambda s: s.replace("node=1", "node=2")},
            "is zero or missing": {steps: lambda s: "\n".join(  # read r2 (MINOR): a zero .batch MaxRSS
                "62991871.batch|0K" + l[l.index("|", 15):] if l.startswith("62991871.batch|") else l
                for l in s.splitlines()) + "\n"},
        }
        for why, edits in cases.items():
            with self.subTest(why=why):
                r = self.rrig()
                for rel, ed in edits.items():
                    q = r.bdir / rel
                    q.write_text(ed(q.read_text()))
                self.refuses(r, "release", r.pilot_fetch(), why)

    def test_a_release_config_outside_the_release_shape_refuses(self):
        """read r1 (MAJOR): a refilled config cannot widen the accepted exits, declare outputs, move the pins file or
        the report out of out/, add a step, or point the ratio at another product sha"""
        def ratio(c):
            return c["steps"][2]

        def check(c):
            return c["steps"][1]
        cases = {
            "ok_rc": lambda c: ratio(c).update(ok_rc=[0, 3]),
            "outputs": lambda c: check(c).update(outputs=[c["out"] + "/x"]),
            "pins_file": lambda c: check(c).update(pins_file="/pscratch/sd/j/josephrb/eav139-b2-diag/p.json"),
            "receipt": lambda c: ratio(c).update(receipt="/pscratch/sd/j/josephrb/eav139-b2-diag/r.json"),
            "extra step": lambda c: c["steps"].append(dict(c["steps"][0], name="verify-again")),
            "npz sha": lambda c: ratio(c)["argv"].__setitem__(ratio(c)["argv"].index("--npz-sha256") + 1, "0" * 64),
            # read r2 (MAJOR): values the generator derives from the committed records, each changed consistently
            "digest": lambda c: ratio(c)["argv"].__setitem__(ratio(c)["argv"].index("--expect-digest") + 3, "0" * 64),
            "extreme": lambda c: ratio(c)["argv"].__setitem__(ratio(c)["argv"].index("--expect-extremes") + 1,
                                                              "1.00000"),
            "product sha, both pins": lambda c: (
                check(c)["pins"].update({k: "0" * 64 for k in check(c)["pins"]}),
                ratio(c)["argv"].__setitem__(ratio(c)["argv"].index("--npz-sha256") + 1, "0" * 64)),
            "records": lambda c: c["records"]["diag"].update({k: "0" * 64 for k in c["records"]["diag"]}),
            # read r3 (MAJOR): a loader override, and the other top-level fields the generator fixes
            "env": lambda c: c["env"].update(LD_PRELOAD="/nonexistent/library.so"),
            "env_check": lambda c: c.update(env_check="record"),
            "host prefix": lambda c: c.update(compute_host_prefix=""),
            "code": lambda c: c["code"].update({c["deploy"] + "/extra.py": "0" * 64}),
            # read r4 (MINOR): a JSON null is not an absent key, and 0 is not false
            "unknown null": lambda c: c.update(unknown=None),
            "pilot 0": lambda c: c.update(pilot=0),
        }
        for name, ed in cases.items():
            with self.subTest(case=name):
                r = self.rrig()
                q = r.bdir / "config-release-Muon_Energy_MINOS_1.json"
                c = json.loads(q.read_text()); ed(c); q.write_text(json.dumps(c))
                self.refuses(r, "release", r.pilot_fetch(), "REFUSED: config-release-Muon_Energy_MINOS_1.json is not "
                                                             "what make_config_b2.py writes")

    def test_a_release_past_the_cap_refuses_and_the_boundary_fills(self):
        top = fill.CAP_S - 1200 - 3862
        for elapsed, ok in ((top, True), (top + 1, False)):
            r = self.rrig()
            p = r.bdir / fill.DIAG_JOB / "sacct-job.txt"
            p.write_text(p.read_text().replace("|1483|", f"|{elapsed}|"))
            if ok:
                self.built(r, "release", r.pilot_fetch())
            else:
                self.refuses(r, "release", r.pilot_fetch(), "over the")

    def test_the_release_roster(self):
        r = self.rrig()
        (r.bdir / "config-release-Muon_Energy_MINOS_1.json").unlink()
        self.refuses(r, "release", r.pilot_fetch(), "not 2")
        r = self.rrig()
        p = r.bdir / "config-release-Muon_Energy_MINOS_0.json"
        c = json.loads(p.read_text()); c["ns"] = "/pscratch/sd/j/josephrb/eav139-b2-prod/Muon_Energy_MINOS_0"
        p.write_text(json.dumps(c))
        self.refuses(r, "release", r.pilot_fetch(), "not (")


class TestMakeRelease(unittest.TestCase):
    """make_config_b2's release mode: every pin from a committed receipt, checked here against an independent read."""

    def test_main_writes_release_cfg(self):
        """read r3: make_config_b2.main's release configs are release_cfg's, byte for byte, the function the fill
        compares each release config to; the two cannot drift"""
        import contextlib, io, unittest.mock
        with tempfile.TemporaryDirectory(prefix="b2-main-") as td:
            out = os.path.join(td, "gen")
            with unittest.mock.patch.object(mk, "clean_at", lambda repo: None), \
                    contextlib.redirect_stdout(io.StringIO()):
                mk.main(["release", WT, "unused-for-release", out])
            pl_sha = mk.sha256(os.path.join(out, "protected-list.txt"))
            for e in mk.RELEASE_ENDPOINTS:
                with self.subTest(e=e):
                    got = Path(out, f"config-release-{e}.json").read_text()
                    self.assertEqual(got, json.dumps(mk.release_cfg(WT, e, pl_sha), indent=1, sort_keys=True) + "\n")

    def test_the_withheld_pins_are_prod_kepts(self):
        text = (Path(WT) / mk.PROD_KEPT).read_text()
        want = {}
        for l in text.splitlines():                     # an independent parse: whitespace fields of the data rows
            f = l.split()
            if f[:1] == ["WITHHELD"] and f[1].startswith("Muon_Energy_MINOS_"):
                want[f[1]] = (f[2], f[f.index("sha256") + 1])
        self.assertEqual(mk.withheld(WT), want)
        self.assertEqual({e: s[:8] for e, (_, s) in want.items()},
                         {"Muon_Energy_MINOS_0": "5e091b83", "Muon_Energy_MINOS_1": "e4f5269b"})

    def test_the_diag_pins_are_the_committed_analysis(self):
        """the extremes against analysis.txt's printed q0.0 and q1.0 (another file, another producer)"""
        ana = (Path(WT) / B / "receipts/diag-analysis-20261211/analysis.txt").read_text()
        active, _, _ = mk.records(WT)
        for e in mk.RELEASE_ENDPOINTS:
            omni = f"{mk.CFSDIR}/{active[e][0]}"
            digests, ext, rel, _ = mk.diag_pins(WT, e, omni, mk.records(WT)[2])
            block = ana[ana.index(f"{e}: reader"):]
            q = re.search(r"ratio lateral/CV quantiles: q0\.0 ([0-9.]+),.* q1\.0 ([0-9.]+)", block)
            self.assertEqual(ext, ["--expect-extremes", q.group(1), q.group(2)], e)
            gate = [l for l in ana.splitlines() if l.startswith(f"{e} mc_")]
            self.assertEqual(len(gate), 2)
            for l in gate:
                tree = l.split()[1].rstrip(":")
                m = re.search(r"cv ([0-9a-f]{64}) rows (\d+) \| lateral ([0-9a-f]{64}) rows (\d+)", l)
                for role, sha, rows in (("cv", m.group(1), m.group(2)), ("lateral", m.group(3), m.group(4))):
                    i = [k for k in range(0, len(digests), 5) if digests[k + 1:k + 3] == [tree, role]]
                    self.assertEqual(len(i), 1, (e, tree, role))
                    self.assertEqual(digests[i[0] + 3:i[0] + 5], [sha, rows], (e, tree, role))

    def test_a_release_config_reads_the_kept_file_in_place_and_writes_only_its_namespace(self):
        kept = mk.withheld(WT)
        active, _, cvomni_sha = mk.records(WT)
        root = mk.job_root("release")
        for e in mk.RELEASE_ENDPOINTS:
            c = mk.make_release_cfg(WT, e, root, mk.protected(WT), "0" * 64, {}, "x", active, cvomni_sha, kept)
            v2, sha = kept[e]
            names = [s["name"] for s in c["steps"]]
            self.assertEqual(names, [f"verify-{e}", f"check-{e}", f"ratio-{e}"])
            chk, rat = c["steps"][1], c["steps"][2]
            self.assertEqual(chk["argv"][:3], ["check", "--target-mev", "139.57"])
            self.assertEqual(chk["argv"][-1], v2)
            self.assertEqual(chk["pins"], {v2: sha})
            a = rat["argv"]
            self.assertEqual(a[a.index("--npz") + 1], v2)
            self.assertEqual(a[a.index("--npz-sha256") + 1], sha)
            self.assertEqual(a[a.index("--cv-sha256") + 1], cvomni_sha)
            self.assertEqual(a.count("--expect-digest"), 4)
            _, ext, _, _ = mk.diag_pins(WT, e, f"{mk.CFSDIR}/{active[e][0]}", mk.records(WT)[2])
            self.assertIn("--expect-extremes", a)
            i = a.index("--expect-extremes")
            self.assertEqual(a[i:i + 3], ext)
            self.assertEqual(a.count("--expect-extremes"), 1)
            self.assertTrue(rat["receipt"].startswith(c["out"] + "/"))
            self.assertEqual(sorted(rat["inputs"]), sorted([f"{mk.CFSDIR}/{active[e][0]}", mk.CVOMNI, v2]))
            self.assertTrue(v2.startswith(mk.job_root("prod") + "/"))
            for s in c["steps"]:
                self.assertFalse(s.get("outputs"), s["name"])          # read-only: no step declares an output

    def test_every_release_tool_is_deployed_code(self):
        """each tool step's file is a key of the deploy code map built from ROOTS["release"], as the Rig builds it"""
        root = mk.job_root("release")
        code = {f"{root}/deploy/{r}" for r in mk.closure(WT, mk.ROOTS["release"])}
        active, _, cvomni_sha = mk.records(WT)
        for e in mk.RELEASE_ENDPOINTS:
            c = mk.make_release_cfg(WT, e, root, mk.protected(WT), "0" * 64, {}, "x", active, cvomni_sha,
                                    mk.withheld(WT))
            tools = [s["tool"] for s in c["steps"] if s["kind"] == "tool"]
            self.assertEqual(len(tools), 2)
            for tl in tools:
                self.assertIn(tl, code, e)

    def test_diag_pins_refuse_another_omnifile_and_differing_tree_extremes(self):
        active, _, _ = mk.records(WT)
        e = "Muon_Energy_MINOS_0"
        try:
            with self.assertRaises(SystemExit) as cm:
                mk.diag_pins(WT, e, f"{mk.CFSDIR}/{active['Muon_Energy_MINOS_1'][0]}", mk.records(WT)[2])
        except Exception as x:                       # a crash is not a refusal
            if isinstance(x, self.failureException):
                raise
            self.fail(f"crashed: {x!r}")
        self.assertIn("is not the diag of", str(cm.exception.code))
        rel = f"{mk.DIAG_REPORTS}/{e}/out/diag-{e}.json"

        def bump(text):
            d = json.loads(text)
            (lat,) = d["laterals"].values()
            q = lat["mc_truth_denom"]["columns"]["w_truth"]["ratio_lateral_over_cv_quantiles"]
            q["1.0"] += 0.001
            return json.dumps(d)
        repo = self.tampered(lambda t: t, extra={rel: bump})
        with self.assertRaises(SystemExit) as cm:
            mk.diag_pins(repo, e, f"{mk.CFSDIR}/{active[e][0]}", mk.records(WT)[2])
        self.assertIn("extremes differ", str(cm.exception.code))
        for key, val in (("cv", "/elsewhere/cv.root"), ("cv_sha256", "0" * 64)):   # read r1: the CV is checked too
            repo = self.tampered(lambda t: t, extra={rel: lambda s, k=key, v=val: json.dumps({**json.loads(s), k: v})})
            with self.assertRaises(SystemExit) as cm:
                mk.diag_pins(repo, e, f"{mk.CFSDIR}/{active[e][0]}", mk.records(WT)[2])
            self.assertIn("is not", str(cm.exception.code))

    def tampered(self, edit, extra=None):
        """a throwaway git repo holding prod-kept (edited) and the diag reports, tracked"""
        td = tempfile.TemporaryDirectory(prefix="b2-mkrel-")
        self.addCleanup(td.cleanup)
        repo = Path(td.name)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        for rel in [mk.PROD_KEPT] + [f"{mk.DIAG_REPORTS}/{e}/out/diag-{e}.json" for e in mk.RELEASE_ENDPOINTS]:
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(WT) / rel, repo / rel)
        (repo / mk.PROD_KEPT).write_text(edit((repo / mk.PROD_KEPT).read_text()))
        for rel, ed in (extra or {}).items():
            (repo / rel).write_text(ed((repo / rel).read_text()))
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
        return str(repo)

    def test_a_bad_prod_kept_refuses(self):
        row = [l for l in (Path(WT) / mk.PROD_KEPT).read_text().splitlines() if l.startswith("  WITHHELD Muon_Energy_MINOS_1")][0]
        cases = {
            "malformed": lambda t: t.replace(row, row.replace("  sha256 ", "  sha-256 ")),
            "repeated": lambda t: t.replace(row, row.replace("MINOS_1  /", "MINOS_0  /", 1)),
            "a third": lambda t: t + row.replace("Muon_Energy_MINOS_1", "BeamAngleX_0") + "\n",
            "elsewhere": lambda t: t.replace(row, row.replace("eav139-b2-prod/", "eav139-b2-diag/")),
            "missing": lambda t: t.replace(row + "\n", ""),
            "duplicated": lambda t: t + row + "\n",
        }
        for name, edit in cases.items():
            with self.subTest(name=name):
                with self.assertRaises(SystemExit) as cm:
                    mk.withheld(self.tampered(edit))
                self.assertTrue(str(cm.exception.code).startswith("REFUSED"), cm.exception.code)

    def test_an_untracked_prod_kept_or_diag_report_refuses(self):
        repo = self.tampered(lambda t: t)
        subprocess.run(["git", "-C", repo, "rm", "-q", "--cached", mk.PROD_KEPT], check=True)
        with self.assertRaises(SystemExit) as cm:
            mk.withheld(repo)
        self.assertIn("not tracked", str(cm.exception.code))
        repo = self.tampered(lambda t: t)
        rel = f"{mk.DIAG_REPORTS}/Muon_Energy_MINOS_0/out/diag-Muon_Energy_MINOS_0.json"
        subprocess.run(["git", "-C", repo, "rm", "-q", "--cached", rel], check=True)
        active, _, _ = mk.records(WT)
        with self.assertRaises(SystemExit) as cm:
            mk.diag_pins(repo, "Muon_Energy_MINOS_0", f"{mk.CFSDIR}/{active['Muon_Energy_MINOS_0'][0]}", mk.records(WT)[2])
        self.assertIn("not tracked", str(cm.exception.code))


RELEASE_LOG0 = "receipts/release-fetch-20261211T102940Z/out/driver-config-release-Muon_Energy_MINOS_0.log"
RELEASE_ROW = "receipts/release-fetch-20261211T102940Z/sacct-job.txt"


def _rerun(self):
    """the rerun phase's inputs: release's, the lstat tool, the release job's sacct row, and its one config"""
    self.release()
    shutil.copy2(HERE / "eavail139_lstat.py", self.bdir / "eavail139_lstat.py")
    for rel in sorted({*fill.RERUN_SPENT_RECEIPTS, RELEASE_ROW}):  # named here too: a mutant may edit the list
        (self.bdir / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(WT) / B / rel, self.bdir / rel)
    for rel in mk.closure(WT, mk.ROOTS["rerun"]):
        (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(WT) / rel, self.repo / rel)
        subprocess.run(["git", "-C", str(self.repo), "add", "--", rel], check=True)
    pl_sha = mk.sha256(str(self.bdir / "protected-list.txt"))
    for e in mk.RERUN_ENDPOINTS:
        cfg = mk.release_cfg(str(self.repo), e, pl_sha, "rerun")
        (self.bdir / f"config-rerun-{e}.json").write_text(json.dumps(cfg, indent=1, sort_keys=True) + "\n")
    return self


Rig.rerun = _rerun


class TestRerun(Case):
    """The director (2026-12-11, EAVAIL139-BINDING-2.md 10.13): after release 63009841 ended TIMEOUT, a MINOS_0-only
    rerun: PAR 1, LIMIT 00:50:00 sized from that job's measured verify, NAME eav139_b2r0, root eav139-b2-rr0, the cap
    raised 7848 -> 9900 node-s with the release job charged, and an lstat of the kept npz before and after."""

    def rrig(self):
        return self.rig().rerun()

    def test_the_rerun_phase_is_the_directors(self):
        self.assertEqual(fill.PHASES["rerun"], {"NAME": "eav139_b2r0", "LIMIT": "00:50:00", "LIMIT_S": "3000"})
        self.assertEqual(mk.RERUN_ENDPOINTS, ["Muon_Energy_MINOS_0"])
        self.assertEqual(mk.ROOT_NAMES["rerun"], "eav139-b2-rr0")
        self.assertEqual((fill.RERUN_PAR, fill.RERUN_CAP_S, fill.CAP_S, fill.RERUN_OVERRUN_S), (1, 9900, 7848, 120))
        self.assertEqual(fill.RERUN_FIXED, [*fill.RELEASE_FIXED, "eavail139_lstat.py"])

    def test_the_limit_is_sized_from_the_release_jobs_measured_verify(self):
        """1092.0 s verify (the committed release fetch's driver log) + 6 s check + the diag's 885 s ratio bound,
        with at least 40% margin, in whole minutes"""
        log = (Path(WT) / B / RELEASE_LOG0).read_text()
        verify = float(re.search(r"verify-Muon_Energy_MINOS_0 clean \(([\d.]+) s\)", log).group(1))
        self.assertEqual(verify, 1092.0)
        need = (verify + 6 + 885) * 1.4
        limit = int(fill.PHASES["rerun"]["LIMIT_S"])
        self.assertGreaterEqual(limit, need)
        self.assertEqual(limit % 60, 0)
        self.assertEqual(fill.PHASES["rerun"]["LIMIT"], f"{limit // 3600:02d}:{limit % 3600 // 60:02d}:00")

    def test_the_rerun_spent_is_every_job_so_far_and_needs_the_raised_cap(self):
        self.assertEqual(fill.RERUN_SPENT_RECEIPTS, [*fill.RELEASE_SPENT_RECEIPTS,
                                                     "receipts/release-fetch-20261211T102940Z/sacct-job.txt"])
        rows = [_sacct_node_s(r) for r in fill.RERUN_SPENT_RECEIPTS]
        self.assertEqual(rows[-1], ("63009841", 1220))
        spent, _ = fill.spent_s(str(Path(WT) / B), None, fill.RERUN_SPENT_RECEIPTS)
        self.assertEqual(spent, sum(n for _, n in rows))
        self.assertEqual(spent, 6565)
        try:                                             # FAIL, never an ERROR (read rr0-8: RR_CAP_NOT_RAISED)
            room = fill.rerun_cap_gate(spent, 3000)
        except SystemExit as e:
            self.fail(f"the rerun's own limit refuses: {e}")
        self.assertEqual(room, 335)                      # 9900 - 6565 - 3000; the 120 s overrun room is inside it
        with self.assertRaises(SystemExit):              # read rr0-8 (BLOCKER): the overrun room is enforced
            fill.rerun_cap_gate(9900 - 3000 - 120 + 1, 3000)
        self.assertEqual(fill.rerun_cap_gate(9900 - 3000 - 120, 3000), 120)
        with self.assertRaises(SystemExit):
            fill.diag_cap_gate(spent, 3000)              # the old cap cannot hold it
        self.assertEqual(fill.rerun_cap_gate(spent, 3180), 155)  # the largest whole-minute limit that fits (120 inside)
        for bad in (3240, 2999, 0, "3000"):               # 3240: 6565 + 3240 + 120 = 9925 > 9900
            with self.subTest(limit=bad), self.assertRaises(SystemExit):
                fill.rerun_cap_gate(spent, bad)

    def test_rerun_fills_par_1_its_limit_keep_bytes_and_the_pilots_env_sha(self):
        r = self.rrig()
        v = lines(self.built(r, "rerun", r.pilot_fetch()))
        self.assertEqual((v["PHASE"], v["NAME"], v["LIMIT"], v["LIMIT_S"], v["PAR"], v["ENV_SHA"], v["KEEP_BYTES"]),
                         ("rerun", "eav139_b2r0", "00:50:00", "3000", "1", ENV_SHA, "153600"))
        self.assertEqual(v["ROOT"], "/pscratch/sd/j/josephrb/eav139-b2-rr0")
        self.assertEqual(v["CONFIGS"], '"config-rerun-Muon_Energy_MINOS_0.json"')

    def test_rerun_needs_a_pilot_out(self):
        self.refuses(self.rrig(), "rerun", None, "needs --pilot-out")

    def test_rerun_pins_both_tools_its_config_and_every_spent_row(self):
        r = self.rrig()
        out = r.pilot_fetch()
        t = self.built(r, "rerun", out)
        for n in ["eavail139_lstat.py", "eavail139_release_ratio.py", "config-rerun-Muon_Energy_MINOS_0.json",
                  *fill.RERUN_SPENT_RECEIPTS, DIAG_STEPS, f"{out}/sacct-job.txt"]:
            self.assertIn(f"{hashlib.sha256((r.bdir / n).read_bytes()).hexdigest()} {B}/{n}", t, n)
        self.assertNotIn("config-release-", t)
        self.assertNotIn(S8REL, t)
        for rel in fill.RERUN_SPENT_RECEIPTS:
            self.assertEqual(t.count(f" {B}/{rel}"), 1, rel)

    def test_only_rerun_gets_the_rerun_lines_and_release_is_unchanged(self):
        r = self.rrig()
        texts = {"release": self.built(r, "release", r.pilot_fetch(name="r")),
                 "rerun": self.built(r, "rerun", r.pilot_fetch(name="q"))}
        tmpl = (r.bdir / "eavail139_b2_connect.template.sh").read_text().split("\n")
        self.assertEqual(sorted(fill.RERUN_LINES), sorted([*fill.RELEASE_LINES, fill.RERUN_SUMS_ANCHOR]))
        for old, new in fill.RERUN_LINES.items():
            self.assertEqual(tmpl.count(old), 1)
            self.assertEqual(texts["rerun"].count(new), 1)      # the lstat check's value spans lines (read rr0-6)
        d = texts["rerun"]
        self.assertIn("rerun:*)", d)
        self.assertNotIn("release:*)", d)
        for ln in [l for l in d.split("\n") if '"ratio-$e.json" pins-check.json' in l]:
            self.assertIn('"lstat-before-$e.json" "lstat-after-$e.json"', ln)
        self.assertEqual(d.count('"lstat-before-$e.json" "lstat-after-$e.json"'), 3)   # file list, sums, lstat check
        self.assertNotIn("lstat-", texts["release"])
        p = subprocess.run(["bash", "-n"], input=d, text=True, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_a_rerun_past_the_raised_cap_refuses_and_the_boundary_fills(self):
        for elapsed, ok in ((1435, True), (1436, False)):    # 6565 - 1220 + elapsed + 3000 + 120 vs 9900
            r = self.rrig()
            p = r.bdir / RELEASE_ROW
            p.write_text(p.read_text().replace("|1220|", f"|{elapsed}|"))
            if ok:
                self.built(r, "rerun", r.pilot_fetch())
            else:
                self.refuses(r, "rerun", r.pilot_fetch(), "over the 9900 s raised cap")

    def test_the_rerun_memory_gate_is_releases(self):
        """release's own gate (PAR 2 fits the diag job's measured memory, so PAR 1 does), with release's boundary"""
        for rss, ok in (("195120M", True), ("195130M", False)):
            r = self.rrig()
            p = r.bdir / DIAG_STEPS
            p.write_text(p.read_text().replace("14527384K", rss))
            if ok:
                self.built(r, "rerun", r.pilot_fetch())
            else:
                self.refuses(r, "rerun", r.pilot_fetch(), "release PAR 2 >")

    def test_a_rerun_config_outside_the_rerun_shape_refuses(self):
        """the config is, whole, release_cfg(..., "rerun"): no lstat step can be dropped, reordered, repointed, or
        lose its --before"""
        def step(c, name):            # a missing step is a FAIL, never an ERROR (the VM campaign, RRM_NO_LSTAT_STEPS)
            got = [x for x in c["steps"] if x["name"].startswith(name)]
            if not got:
                raise self.failureException(f"the generated config has no {name} step")
            return got[0]
        cases = {
            "no before step": lambda c: c["steps"].pop(0),
            "no after step": lambda c: c["steps"].pop(),
            "after before the ratio": lambda c: c["steps"].insert(3, c["steps"].pop()),
            "no --before": lambda c: step(c, "lstat-after")["argv"].__delitem__(slice(4, 6)),
            "another npz": lambda c: step(c, "lstat-before")["argv"].__setitem__(1, c["out"] + "/x.npz"),
            "ok_rc 3": lambda c: step(c, "lstat-after").update(ok_rc=[0, 3]),
            "release root": lambda c: c.update(out=c["out"].replace("eav139-b2-rr0", "eav139-b2-rel")),
        }
        for name, ed in cases.items():
            with self.subTest(case=name):
                r = self.rrig()
                q = r.bdir / "config-rerun-Muon_Energy_MINOS_0.json"
                c = json.loads(q.read_text()); ed(c); q.write_text(json.dumps(c))
                self.refuses(r, "rerun", r.pilot_fetch(), "config-rerun-Muon_Energy_MINOS_0.json")

    def test_the_fetch_refuses_contradictory_lstat_receipts(self):
        """read rr0-5 + rr0-6 (MAJOR): the rerun fetch runs fill.LSTAT_FETCH_CHECK on the hash-verified receipts. Real
        tool receipts pass. A receipt swapped for the other one, one whose samples or stdout disagree with it, a stale
        inode, a reported difference, another path, a non-regular file or a missing field all refuse."""
        r = self.rrig()
        d = self.built(r, "rerun", r.pilot_fetch())
        self.assertEqual(d.count(fill.LSTAT_FETCH_CHECK), 1)          # a missing check FAILs here (never an ERROR)
        self.assertIn(fill.RERUN_SUMS_ANCHOR + "; (cd \"$OUT/out/$e/out\" && python3 -I -B -c '", d)
        self.assertIn('refuse 7 "the lstat receipts of $e disagree', d)
        self.assertIn("sys.exit(1 if bad else 0)' steps.json preflight.json", d)     # read rr0-5 (MINOR)
        self.assertEqual(d.count('"lstat-before-$e.stdout.txt" "lstat-after-$e.stdout.txt" "lstat-before-$e.stderr.txt" '
                                 '"lstat-after-$e.stderr.txt"'), 2)        # read rr0-6 + rr0-7 (MINOR): required + verified
        rel = self.built(r, "release", r.pilot_fetch(name="r"))
        self.assertNotIn("sys.exit(1 if bad else 0)' steps.json", rel)
        self.assertNotIn("lstat-", rel)
        # a copy of the generated config, its kept npz and out/ moved under the test dir; the real tool writes the
        # receipts with the config steps' own argv, and its stdout is kept as the driver keeps it
        cfg = json.loads((r.bdir / "config-rerun-Muon_Energy_MINOS_0.json").read_text())
        steps = [s for s in cfg["steps"] if s["name"].startswith("lstat-")]
        self.assertEqual([s["name"] for s in steps],                 # FAIL, never an IndexError (RRM_NO_LSTAT_STEPS)
                         ["lstat-before-Muon_Energy_MINOS_0", "lstat-after-Muon_Energy_MINOS_0"])
        kept, out = steps[0]["argv"][1], cfg["out"]
        base = r.repo.resolve()                       # the tool refuses a link in a receipt's directory (/var on macOS)
        (base / "jobout").mkdir()
        (base / "kept.npz").write_bytes(b"x")
        txt = json.dumps(cfg).replace(kept, str(base / "kept.npz")).replace(out, str(base / "jobout"))
        cfgp = base / "cfg.json"; cfgp.write_text(txt)
        steps = [s for s in json.loads(txt)["steps"] if s["name"].startswith("lstat-")]
        self.assertEqual([s["name"] for s in steps], ["lstat-before-Muon_Energy_MINOS_0", "lstat-after-Muon_Energy_MINOS_0"])
        real = {}
        for w, s in zip(("before", "after"), steps):
            q = subprocess.run([sys.executable, "-I", "-B", str(HERE / "eavail139_lstat.py"), *s["argv"]],
                               capture_output=True, text=True)
            self.assertEqual(q.returncode, 0, q.stderr)
            real[w] = (json.loads(Path(s["receipt"]).read_text()), q.stdout)
        self.assertEqual(real["before"][0]["lstat"], real["after"][0]["lstat"])   # nothing touched the file
        n = 0
        def run(case):
            nonlocal n
            n += 1
            dd = base / f"case{n}"; dd.mkdir()
            for w, s in zip(("before", "after"), steps):
                rec, so = case[w]
                (dd / Path(s["receipt"]).name).write_text(json.dumps(rec))
                if so is not None:
                    (dd / (s["name"] + ".stdout.txt")).write_text(so)
            return subprocess.run([sys.executable, "-I", "-B", "-c", fill.LSTAT_FETCH_CHECK, Path(steps[0]["receipt"]).name,
                                   Path(steps[1]["receipt"]).name, str(cfgp)], capture_output=True, text=True, cwd=dd)
        def cp():
            return {w: (json.loads(json.dumps(rec)), so) for w, (rec, so) in real.items()}
        def relst(case, w, **kw):                     # a consistent receipt AND stdout with changed lstat fields
            rec, so = case[w]
            lst = {k: v for k, v in dict(rec["lstat"], **kw).items() if v is not None}
            rec["lstat"] = lst; rec["reads"][0]["after"] = lst
            rec["reads"][0]["before"] = {k: v for k, v in dict(rec["reads"][0]["before"], **kw).items() if v is not None}
            s = json.loads(so); s["lstat"] = lst
            case[w] = (rec, json.dumps(s, sort_keys=True) + "\n")
            return case
        p = run(cp())
        self.assertEqual((p.returncode, p.stdout.strip()), (0, "LSTAT OK (before == after on 7 fields)"), p.stderr)
        c = relst(cp(), "after", atime_ns=real["after"][0]["lstat"]["atime_ns"] + 1)
        p = run(c)                                    # atime between the steps is not compared
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        def case(f):
            c = cp(); f(c); return c
        ino = real["before"][0]["lstat"]["ino"]
        def row(c, w, part):
            c[w][0]["reads"][0][part]["ino"] = ino + 1
        def stdout_ino(c):
            s = json.loads(c["before"][1]); s["lstat"]["ino"] = ino + 1; c["before"] = (c["before"][0], json.dumps(s))
        def diff(c):
            c["after"][0]["differ"] = ["ino"]
            s = json.loads(c["after"][1]); s["differ"] = ["ino"]; c["after"] = (c["after"][0], json.dumps(s))
        def path(c):
            for w in c:
                c[w][0]["path"] = "/x.npz"; c[w][0]["reads"][0]["path"] = "/x.npz"
        cases = {
            # the receipt alone swapped (its own stdout kept): only before_receipt tells them apart, since the two
            # real lstats are equal (asserted above)
            "after's receipt over before's": case(lambda c: c.update(before=(c["after"][0], c["before"][1]))),
            "before's receipt over after's": case(lambda c: c.update(after=(c["before"][0], c["after"][1]))),
            "after's receipt and stdout over before's": case(lambda c: c.update(before=c["after"])),
            "stale inode, consistent in itself": relst(cp(), "before", ino=ino + 1),
            "sample row disagrees with the lstat": case(lambda c: row(c, "before", "after")),
            "the first sample disagrees": case(lambda c: row(c, "before", "before")),
            # read rr0-7 (MAJOR): the first sample's atime moved (row flagged), or it is not a regular file
            "atime moved within the step": case(lambda c: c["before"][0]["reads"][0].update(
                before=dict(c["before"][0]["reads"][0]["before"], atime_ns=c["before"][0]["lstat"]["atime_ns"] + 1),
                atime_changed=True)),
            "first sample not regular": case(lambda c: c["before"][0]["reads"][0].update(
                before=dict(c["before"][0]["reads"][0]["before"], regular=False))),
            "another opener": case(lambda c: c["after"][0]["reads"][0].update(opener="open")),
            "stdout missing": case(lambda c: c.update(before=(c["before"][0], None))),
            "stdout of another lstat": case(stdout_ino),
            "after reports a difference": case(diff),
            "another path": case(path),
            "not a regular file": relst(relst(cp(), "before", regular=False), "after", regular=False),
            "a field missing": relst(relst(cp(), "before", ctime_ns=None), "after", ctime_ns=None),
            "two sample rows": case(lambda c: c["before"][0].update(reads=c["before"][0]["reads"] * 2)),
            "another mode": case(lambda c: c["before"][0].update(mode="x")),
            "not an object": case(lambda c: c.update(before=([], c["before"][1]))),
        }
        for name, c in cases.items():
            with self.subTest(case=name):
                p = run(c)
                self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                self.assertIn("LSTAT REFUSED", p.stdout)

    def test_the_release_row_must_be_the_release_job(self):
        """read rr0-1 (MINOR): the row charged at RELEASE_JOB is job 63009841's, eav139_b2rl"""
        for old, new in (("63009841|", "63009842|"), ("|eav139_b2rl|", "|eav139_b2dg|")):
            with self.subTest(new=new):
                r = self.rrig()
                p = r.bdir / RELEASE_ROW
                p.write_text(p.read_text().replace(old, new))
                self.refuses(r, "rerun", r.pilot_fetch(), "not the release job 63009841 eav139_b2rl")

    def test_the_release_row_is_checked_on_the_bytes_that_were_priced(self):
        """read rr0-2 (MINOR): a row swapped between spent_s's read and the identity check refuses"""
        import unittest.mock
        r = self.rrig()
        p = r.bdir / RELEASE_ROW
        real = fill.spent_s
        def swap_after(bdir, jid, receipts=None):
            got = real(bdir, jid, receipts)
            if receipts is not None and RELEASE_ROW in receipts:     # after the rerun's own pricing read only
                p.write_text(p.read_text().replace("|1220|", "|1200|"))
            return got
        with unittest.mock.patch.object(fill, "spent_s", swap_after):
            self.refuses(r, "rerun", r.pilot_fetch(), "changed between the pricing and the identity check")

    def test_the_rerun_roster(self):
        r = self.rrig()
        q = r.bdir / "config-rerun-Muon_Energy_MINOS_0.json"
        (r.bdir / "config-rerun-Muon_Energy_MINOS_1.json").write_text(q.read_text())
        self.refuses(r, "rerun", r.pilot_fetch(), "not 1")


class TestMakeRerun(unittest.TestCase):
    """make_config_b2's rerun mode against an independent reading of the committed release config and prod-kept."""

    def cfg(self):
        pl_sha = mk.sha256(os.path.join(WT, B, "protected-list.txt"))
        return mk.release_cfg(WT, "Muon_Energy_MINOS_0", pl_sha, "rerun")

    def test_main_writes_the_rerun_cfg(self):
        import contextlib, io, unittest.mock
        with tempfile.TemporaryDirectory(prefix="b2-main-") as td:
            out = os.path.join(td, "gen")
            with unittest.mock.patch.object(mk, "clean_at", lambda repo: None), \
                    contextlib.redirect_stdout(io.StringIO()):
                mk.main(["rerun", WT, "unused-for-rerun", out])
            self.assertEqual(sorted(os.listdir(out)), ["config-rerun-Muon_Energy_MINOS_0.json", "protected-list.txt"])
            got = Path(out, "config-rerun-Muon_Energy_MINOS_0.json").read_text()
            self.assertEqual(got, json.dumps(self.cfg(), indent=1, sort_keys=True) + "\n")

    def test_the_rerun_is_the_committed_release_config_with_its_own_root_and_the_lstat_steps(self):
        rel = (Path(WT) / B / "config-release-Muon_Energy_MINOS_0.json").read_text()
        c = self.cfg()
        names = [x["name"] for x in c["steps"]]
        self.assertEqual(names, ["lstat-before-Muon_Energy_MINOS_0", "verify-Muon_Energy_MINOS_0",
                                 "check-Muon_Energy_MINOS_0", "ratio-Muon_Energy_MINOS_0",
                                 "lstat-after-Muon_Energy_MINOS_0"])
        lst = c["code"].pop("/pscratch/sd/j/josephrb/eav139-b2-rr0/deploy/" + mk.LSTAT_TOOL, None)   # FAIL, not ERROR
        self.assertEqual(lst, hashlib.sha256((Path(WT) / mk.LSTAT_TOOL).read_bytes()).hexdigest())
        mid = dict(c, steps=c["steps"][1:-1])
        self.assertEqual(json.dumps(mid, indent=1, sort_keys=True).replace("eav139-b2-rr0", "eav139-b2-rel") + "\n",
                         rel)

    def test_the_lstat_steps_name_the_kept_npz_and_write_only_in_out(self):
        kept = None
        for l in (Path(WT) / mk.PROD_KEPT).read_text().splitlines():
            f = l.split()
            if f[:2] == ["WITHHELD", "Muon_Energy_MINOS_0"]:
                kept = f[2]
        self.assertEqual(kept, "/pscratch/sd/j/josephrb/eav139-b2-prod/Muon_Energy_MINOS_0/out/"
                               "lat_Muon_Energy_MINOS_0_v2.npz")
        c = self.cfg()
        self.assertEqual([c["steps"][0]["name"], c["steps"][-1]["name"]],
                         ["lstat-before-Muon_Energy_MINOS_0", "lstat-after-Muon_Energy_MINOS_0"])
        b, a = c["steps"][0], c["steps"][-1]
        out = "/pscratch/sd/j/josephrb/eav139-b2-rr0/Muon_Energy_MINOS_0/out"
        self.assertEqual(b["argv"], ["--path", kept, "--out", f"{out}/lstat-before-Muon_Energy_MINOS_0.json"])
        self.assertEqual(a["argv"], ["--path", kept, "--out", f"{out}/lstat-after-Muon_Energy_MINOS_0.json",
                                     "--before", f"{out}/lstat-before-Muon_Energy_MINOS_0.json"])
        self.assertNotIn("consumes", b)
        self.assertEqual(a.get("consumes"), [{"step": "lstat-before-Muon_Energy_MINOS_0", "field": "path", "out": kept}])
        for s in (b, a):
            self.assertEqual((s["kind"], s["inputs"], s["receipt"], s.get("outputs"), s.get("ok_rc")),
                             ("tool", [kept], s["argv"][3], None, None))
            self.assertNotIn("python", s)                # the driver's own interpreter
            self.assertEqual(s["tool"], "/pscratch/sd/j/josephrb/eav139-b2-rr0/deploy/" + mk.LSTAT_TOOL)

    def test_an_unknown_mode_refuses(self):
        with self.assertRaises(SystemExit):
            mk.release_cfg(WT, "Muon_Energy_MINOS_0", "0" * 64, "prod")


class TestProbeImports(unittest.TestCase):
    """AMENDMENT 2 (the director, 2026-12-10): pilot 62948219 STOPped because C-EXACT's function-level `import uproot`
    was never matched to its interpreter. Each tool's P11 probe list must hold, by its full dotted name, every
    third-party module the tool can REACH (read b2-a2-r1, r2): every import in the tool file; every import in a
    closure file's import-time code (a `__main__` guard's body excluded, its else kept; class bodies, decorators and
    defaults included); and every import inside a closure def or class the tool can reach, followed through bare
    names, `from <local> import <def>` names and module.attr references (a reached class is walked whole).
    Unreachable lazy imports (unfold_2d's sklearn/xgboost/lightgbm in _make_bkg_classifier, omnifold in the
    libraries' main) need no probe; a new reachable one fails this test. Not followed: getattr by a computed name."""
    TOOLS = {"patch": "nd-unfolding/eavail139_patch.py", "cexact": f"{mk.BINDING}/eavail139_cexact.py",
             "diag": mk.DIAG_TOOL, "ratio": mk.RATIO_TOOL, "lstat": mk.LSTAT_TOOL}
    # a tool's imports from its own directory, which closure() (nd-unfolding, 2d-unfolding) does not search
    SIBLINGS = {"diag": [f"{mk.BINDING}/eavail139_cexact.py"], "ratio": [f"{mk.BINDING}/eavail139_cexact.py"]}

    @staticmethod
    def third(found, files):
        local = {f.rsplit("/", 1)[-1][:-3] for f in files}
        return {m for m, _, _ in found
                if m.split(".")[0] not in sys.stdlib_module_names and m.split(".")[0] not in local and m != "__future__"}

    def test_each_tools_probe_list_holds_the_modules_it_imports(self):
        self.assertEqual(sorted(mk.PROBE), sorted(self.TOOLS))
        for key, rel in self.TOOLS.items():
            files = sorted(set(mk.closure(WT, [rel])) | set(self.SIBLINGS.get(key, [])))
            found, _ = reachable_imports(WT, rel, files)
            need = self.third(found, files)
            if key == "lstat":                          # stdlib only: its probe list is its own imports, exactly
                imps = {a.name for n in ast.walk(ast.parse((Path(WT) / rel).read_text()))
                        if isinstance(n, ast.Import) for a in n.names}
                self.assertEqual((need, sorted(imps)), (set(), mk.PROBE["lstat"]))
                continue
            self.assertTrue(need, key)
            self.assertLessEqual(need, set(mk.PROBE[key]), f"{key}: {sorted(need - set(mk.PROBE[key]))} not probed")

    def test_the_diag_tools_sibling_imports_are_pinned_code(self):
        """the diag tool imports C-EXACT from its own directory; the diag configs must pin that file's sha"""
        tree = ast.parse((Path(WT) / mk.DIAG_TOOL).read_text())
        sib = {n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.Import)
               if (Path(WT) / mk.BINDING / f"{n.names[0].name}.py").is_file()}
        self.assertEqual(sib, {"eavail139_cexact"})
        self.assertEqual(self.SIBLINGS["diag"], [f"{mk.BINDING}/{m}.py" for m in sorted(sib)])
        self.assertLessEqual(set(self.SIBLINGS["diag"]), set(mk.ROOTS["diag"]))

    def test_c_exacts_list_holds_uproot(self):
        self.assertIn("uproot", mk.PROBE["cexact"])             # the module whose absence stopped pilot 62948219

    def test_the_guard_follows_calls_into_a_library_and_skips_what_is_unreachable(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "tool.py").write_text("import os\nimport lib as L\nfrom lib import other as o\n"
                                       "def g():\n    import uproot\n    L.used()\n    o()\n    L.K().m()\n")
            (d / "lib.py").write_text(
                "import numpy\n"
                "def used():\n    helper()\n"
                "def helper():\n    from scipy.special import erf\n"
                "def other():\n    import pandas\n"
                "class K:\n    import yaml\n    def m(self):\n        import h5py\n"
                "def unused():\n    import sklearn\n"
                "def main():\n    import omnifold\n"
                "if __name__ == '__main__':\n    main()\nelse:\n    import torch\n")
            found, seen = reachable_imports(td, "tool.py", ["tool.py", "lib.py"])
            self.assertEqual(self.third(found, ["tool.py", "lib.py"]),
                             {"uproot", "numpy", "scipy.special", "pandas", "yaml", "h5py", "torch"})
            self.assertEqual(seen, {("lib.py", "used"), ("lib.py", "helper"), ("lib.py", "other"),
                                    ("lib.py", "K")})                      # the tool file is read whole


class TestFreshPilotRoot(unittest.TestCase):
    """AMENDMENT 2: the first pilot's root (job 62948219) exists on pscratch as its incident record, and the connect
    refuses an existing root, so the next pilot gets a new one: the generator's and the filled connect's alike."""
    FIRST = "/pscratch/sd/j/josephrb/eav139-b2-pilot"

    def test_the_pilot_root_is_new_and_the_fill_uses_it(self):
        self.assertEqual(mk.job_root("pilot"), "/pscratch/sd/j/josephrb/eav139-b2-pilot2")
        self.assertNotEqual(mk.job_root("pilot"), self.FIRST)
        self.assertFalse(mk.job_root("pilot").startswith(self.FIRST + "/"))
        a = fill.anchors("pilot", ["config-pilot-BeamAngleX_1.json"], [("r", "s")], 1)
        self.assertEqual(a["ROOT=/pscratch/sd/j/josephrb/eav139-b2-__PHASE__"], f"ROOT={mk.job_root('pilot')}")
        self.assertEqual(mk.job_root("prod"), "/pscratch/sd/j/josephrb/eav139-b2-prod")

if __name__ == "__main__":
    unittest.main(verbosity=2)
