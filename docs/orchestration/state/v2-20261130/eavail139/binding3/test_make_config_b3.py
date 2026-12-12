#!/usr/bin/env python3
"""Tests for make_config_b3.py's family steps (P rev 3).

Job 63033192 (P rev 2) STOPped on equiv-b5_PA: E2's `flux` differed, because every family's unit re-dump took the
MEFHC copy as --mcfile while 5B's historical dumps used the period MC file. Here each unit's re-dump --mcfile must be
the one its historical dump used, with every expected value read from the records by this test's own parsing, never
from the builder:
- 5B: 5b-inputs-steps.tsv, the period's nn_dump and lateral rows (lat_<X>.npz is the lateral row's output);
- MP-1: its lateral dumps passed no --mcfile (mp1_s1_tables.py), so s5p_input_dumps.py's argparse default;
- the 5D CV unit: binding 1's A1, made with the MEFHC flux (P rev 2's equiv-cv5d PASSed on it).
The records are read from the repository this file sits in (or the mutant runner's copy of them)."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(HERE))
import make_config_b3 as mb3  # noqa: E402

B5_STEPS = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ct/5b/5b-inputs-steps.tsv"
S5P = REPO / "nd-unfolding/s5p_input_dumps.py"
INV = REPO / "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
MEFHC = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root"
P_ROOT_REV3 = "/pscratch/sd/j/josephrb/eav139-b3-p3"      # typed here on purpose: the expected value, not the code's


def tsv_flag(name, flag):
    rows = [ln.rstrip("\n").split("\t") for ln in B5_STEPS.read_text().splitlines() if ln and not ln.startswith("#")]
    hits = [r for r in rows if r[1] == name]
    assert len(hits) == 1, (name, len(hits))
    return hits[0][hits[0].index(flag) + 1]


def s5p_default_mcfile():
    m = re.findall(r'add_argument\("--mcfile", type=Path, default=Path\("([^"]+)"\)\)', S5P.read_text())
    assert len(m) == 1, m
    return m[0]


def inventory_sha(path):
    d, base = path.rsplit("/", 1)
    for line in INV.read_text().splitlines():
        rec = json.loads(line)
        if rec.get("path") == d and base in (rec.get("entries") or {}):
            return rec["entries"][base]["sha256"]
        if rec.get("path") == path and rec.get("sha256"):
            return rec["sha256"]
    raise AssertionError(f"{path} not in the inventory")


class TestFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inv = mb3.inventory(str(REPO))
        try:
            cls.fams = mb3.families(str(REPO), inv, mb3.a1_pin(str(REPO)))
        except SystemExit as e:                        # a refusal is a FAIL here, not an ERROR
            cls.fams, cls.refusal = None, str(e)

    def setUp(self):
        if self.fams is None:
            self.fail(f"families() refused: {self.refusal}")

    def steps(self, fam):
        reused, units, rest = self.fams[fam]
        try:
            return mb3.family(fam, f"{mb3.ROOT}/{fam}", f"{mb3.ROOT}/deploy", "PL", "OPENER", units, rest, "0" * 64,
                              reused)
        except SystemExit as e:
            self.fail(f"family({fam}) refused: {e}")

    def redump_mcfile(self, steps):
        """the --mcfile of the family's one redump step, followed through copy-mc to its source"""
        red = [s for s in steps if s["kind"] == "redump"]
        self.assertEqual(len(red), 1)
        mc = red[0]["argv"][red[0]["argv"].index("--mcfile") + 1]
        for s in steps:
            if s["name"] == "copy-mc" and s["argv"][s["argv"].index("--dst") + 1] == mc:
                return s["argv"][s["argv"].index("--src") + 1]
        return mc

    def test_p_rev3_every_unit_redumps_with_its_historical_dumps_mcfile(self):
        """the MEFHC-back mutant (5B's re-dump on the staged MEFHC copy again) fails here"""
        b5 = tsv_flag("ct5b_nndump_PA", "--mcfile")
        self.assertEqual(b5, tsv_flag("ct5b_lateral_PA", "--mcfile"))
        want = {"b5": b5, "mp1": s5p_default_mcfile(), "cv": MEFHC}
        self.assertNotEqual(want["b5"], MEFHC)
        self.assertEqual(want["mp1"], MEFHC)
        self.assertEqual(sorted(self.fams), sorted(want))
        for fam, mc in want.items():
            self.assertEqual(self.redump_mcfile(self.steps(fam)), mc, fam)

    def test_p_rev3_the_5b_mcfile_is_verified_in_job_at_its_inventory_pin(self):
        mc = tsv_flag("ct5b_nndump_PA", "--mcfile")
        reused = dict(self.fams["b5"][0])
        self.assertEqual(reused.get(mc), inventory_sha(mc))
        verify = [s for s in self.steps("b5") if s["kind"] == "verify" and s["path"] == mc]
        self.assertEqual([s["sha256"] for s in verify], [inventory_sha(mc)])

    def test_read_p3_r1_cv_and_mp1_redump_the_staged_copy_not_the_protected_source(self):
        """the driver accepts a --mcfile only if this run verified or produced it: cv's and mp1's must be copy-mc's dst
        in their own stage dir (a direct protected MEFHC path would resolve to the same source and pass the test above)"""
        for fam in ("cv", "mp1"):
            steps = self.steps(fam)
            red = [s for s in steps if s["kind"] == "redump"][0]
            mc = red["argv"][red["argv"].index("--mcfile") + 1]
            cp = [s for s in steps if s["name"] == "copy-mc"]
            self.assertEqual(len(cp), 1, fam)
            self.assertEqual(mc, cp[0]["argv"][cp[0]["argv"].index("--dst") + 1], fam)
            self.assertEqual(mc, f"{mb3.ROOT}/{fam}/stage/runEventLoopMC_MEFHC.root", fam)
            self.assertLess(steps.index(cp[0]), steps.index(red), fam)

    def test_read_p3_r1_the_5b_mcfile_is_verified_before_the_redump_reads_it(self):
        mc = tsv_flag("ct5b_nndump_PA", "--mcfile")
        steps = self.steps("b5")
        iv = [i for i, s in enumerate(steps) if s["kind"] == "verify" and s["path"] == mc]
        ir = [i for i, s in enumerate(steps) if s["kind"] == "redump"]
        self.assertEqual(len(iv), 1)
        self.assertEqual(len(ir), 1)
        self.assertLess(iv[0], ir[0])

    def test_p_rev3_copy_mc_only_where_a_unit_reads_the_staged_copy(self):
        for fam, want in (("cv", 1), ("mp1", 1), ("b5", 0)):
            self.assertEqual(sum(s["name"] == "copy-mc" for s in self.steps(fam)), want, fam)

    def test_p_rev3_a_new_job_root(self):
        self.assertEqual(mb3.ROOT, P_ROOT_REV3)

    def test_p_rev3_a_unit_mcfile_no_verify_step_pins_refuses(self):
        reused, units, rest = self.fams["b5"]
        mc = units[0][6]
        with self.assertRaises(SystemExit) as c:
            mb3.family("b5", "/ns", "/deploy", "PL", "OPENER", units, rest, "0" * 64, [r for r in reused if r[0] != mc])
        self.assertIn("no verify step pins", str(c.exception))


class TestHistMcfile5B(unittest.TestCase):
    """hist_mcfile_5b reads 5B's step table and refuses unless both of the period's rows agree"""
    OMNI = "/x/merged/runEventLoopOmniFold_5D_PA_zero.root"

    def table(self, nn_mc, lat_mc, lat_omni=None):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        f = Path(t.name) / mb3.B5_STEPS
        f.parent.mkdir(parents=True)
        f.write_text("# header\n"
                     f"1\tct5b_nndump_PA\tnn_dump_inputs.py\t--omnifile\t{self.OMNI}\t--mcfile\t{nn_mc}\t--out\t/x/nn.npz\n"
                     f"1\tct5b_lateral_PA\ts5p_input_dumps.py\tlateral\t--omnifile\t{lat_omni or self.OMNI}\t--mcfile\t"
                     f"{lat_mc}\t--out\t/x/lat.npz\n")
        return t.name

    def test_agreeing_rows_give_their_mcfile(self):
        self.assertEqual(mb3.hist_mcfile_5b(self.table("/f/PA.root", "/f/PA.root"), "PA", self.OMNI), "/f/PA.root")

    def test_rows_naming_different_mcfiles_refuse(self):
        with self.assertRaises(SystemExit):
            mb3.hist_mcfile_5b(self.table("/f/PA.root", "/f/MEFHC.root"), "PA", self.OMNI)

    def test_a_row_on_another_omnifile_refuses(self):
        with self.assertRaises(SystemExit):
            mb3.hist_mcfile_5b(self.table("/f/PA.root", "/f/PA.root", lat_omni="/x/other.root"), "PA", self.OMNI)


if __name__ == "__main__":
    unittest.main(verbosity=2)
