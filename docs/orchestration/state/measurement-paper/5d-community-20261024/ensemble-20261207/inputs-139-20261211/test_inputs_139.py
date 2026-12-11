"""inputs-139.json against the REAL consumers: ensemble_common.input_manifest, match_input and check_receipts.

Run from anywhere: python3 -m unittest <this file>. The repository is this file's checkout and the revision is HEAD.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True).stdout.strip())
sys.path.insert(0, str(TOP / "nd-unfolding" / "ensemble"))
sys.path.insert(0, str(HERE))
import ensemble_common as ec            # noqa: E402
import make_inputs_139 as mk            # noqa: E402

RAW = (HERE / "inputs-139.json").read_bytes()
DOC = json.loads(RAW)
ENTRIES = ec.input_manifest(RAW, "139")
REFREE = TOP / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                "refree-leg-20261210/inputs/inputs-139.json")
ANCHORS = [n for n, _, _ in mk.anchor_dumps("HEAD")]
DENOM_135 = "eb19640913f8e712b8623f6ec9c0c86c2df33d19b12466a7fe22cac6eac432f2"


def layouts():
    """Each 135 universes read as the 139 run would spell it, in place (eav139's PWs) and in a staged copy that
    keeps the relative paths under a new root."""
    need = mk.universes_135("HEAD")
    inplace = {"inputs/of_inputs_5d.npz": mk.V2 + "of_inputs_5d_v2.npz",
               "inputs/bkg_dump.npz": "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz",
               "inputs-flux/flux_integral_universes_MEFHC.root":
                   "/pscratch/sd/j/josephrb/eav139-u1a/lane6/stage/flux_integral_universes_MEFHC.root"}
    out = {"inplace": {}, "staged": {}}
    for p in need:
        rel = p[len(mk.STAGE):]
        top, base = rel.split("/", 1)
        out["inplace"][p] = inplace.get(rel) or f"{mk.V2}{top}_v2/{base}"
        rel139 = out["inplace"][p][len("/pscratch/sd/j/josephrb/"):]
        out["staged"][p] = f"/pscratch/sd/j/josephrb/ensemble-stage139-X/{rel139}"   # a copy keeping relative paths
    return need, out


class Manifest(unittest.TestCase):
    def test_the_committed_file_is_the_build_at_head(self):
        self.assertEqual(mk.build("HEAD"), RAW)

    def test_the_wrapper_parses_it_on_139_and_refuses_it_on_135(self):
        self.assertEqual(len(ENTRIES), 706)
        with self.assertRaises(ec.Refused):
            ec.input_manifest(RAW, "135")

    def test_every_receipt_is_tracked_and_records_its_pin(self):
        got = ec.check_receipts(ENTRIES, TOP)
        self.assertEqual(set(got), {e["name"] for e in ENTRIES})

    def test_a_receipt_that_lacks_the_pin_is_refused(self):
        bad = [dict(ENTRIES[0], sha256="0" * 64)]
        with self.assertRaises(ec.Refused):
            ec.check_receipts(bad, TOP)

    def test_a_null_receipt_is_refused_on_139(self):
        doc = json.loads(RAW)
        doc["inputs"][0]["receipt"] = None
        with self.assertRaises(ec.Refused):
            ec.input_manifest(json.dumps(doc).encode(), "139")

    def test_the_shared_inputs_equal_the_refree_legs_139_pins(self):
        mine = {e["name"]: e["sha256"] for e in ENTRIES}
        for e in json.loads(REFREE.read_bytes())["inputs"]:
            self.assertEqual(mine[e["name"]], e["sha256"], e["name"])


class Coverage(unittest.TestCase):
    def test_every_universes_read_matches_one_entry_in_both_layouts(self):
        need, out = layouts()
        self.assertEqual(len(need), 704)
        for layout, paths in out.items():
            hit = set()
            for p, q in paths.items():
                e = ec.match_input(q, ENTRIES)
                hit.add(e["name"])
            self.assertEqual(hit, {e["name"] for e in ENTRIES} - set(ANCHORS), layout)

    def test_copied_bank_files_keep_their_135_sha_and_the_8_denominators_do_not(self):
        need, out = layouts()
        changed = []
        for p, sha135 in need.items():
            rel = p[len(mk.STAGE):]
            if rel in mk.REPLACED:
                continue
            e = ec.match_input(out["inplace"][p], ENTRIES)
            if e["sha256"] != sha135:
                changed.append(e["name"])
        self.assertEqual(sorted(changed), sorted(f"bank_detector_v2/{k}_{i}_denom_nd.npy"
                                                 for k in ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton",
                                                           "MinosEfficiency") for i in (0, 1)))
        denoms = {e["sha256"] for e in ENTRIES if e["name"].endswith("_denom_nd.npy")}
        self.assertNotIn(DENOM_135, denoms)

    def test_a_path_matching_no_entry_is_refused(self):
        with self.assertRaises(ec.Refused):
            ec.match_input("/pscratch/x/bank/Flux_0_wt.npy", ENTRIES)

    def test_each_of_the_three_dumps_matches_exactly_its_own_entry_at_the_fetch_manifest_sha(self):
        lines = (TOP / mk.UA_MANIFEST).read_text().splitlines()
        for lane in (4, 6, 7):
            path = f"/pscratch/sd/j/josephrb/eav139-u1a/lane{lane}/out/bkg/bkg_dump.npz"
            want = [ln.split()[0] for ln in lines if ln.endswith(f"./out/lane{lane}/out/bkg/bkg_dump.npz")]
            self.assertEqual(len(want), 1)
            for root in ("/pscratch/sd/j/josephrb/", "/pscratch/sd/j/josephrb/ensemble-stage139-X/"):
                e = ec.match_input(root + path[len("/pscratch/sd/j/josephrb/"):], ENTRIES)
                self.assertEqual((e["name"], e["sha256"]), (path[len("/pscratch/sd/j/josephrb/"):], want[0]))
        self.assertEqual(ANCHORS, ["eav139-u1a/lane6/out/bkg/bkg_dump.npz", "eav139-u1a/lane7/out/bkg/bkg_dump.npz"])

    def test_another_lanes_dump_matches_no_entry(self):
        for lane in (0, 1, 2, 3, 5):
            with self.assertRaises(ec.Refused):
                ec.match_input(f"/pscratch/sd/j/josephrb/eav139-u1a/lane{lane}/out/bkg/bkg_dump.npz", ENTRIES)


class BuildRefuses(unittest.TestCase):
    def test_an_unverified_bank_file_refuses_the_build(self):
        real = mk.verified_139
        try:
            def drop(rev):
                v = real(rev)
                v.pop(mk.V2 + "bank_v2/Flux_0_wt.npy")
                return v
            mk.verified_139 = drop
            with self.assertRaises(mk.Refused):
                mk.build("HEAD")
        finally:
            mk.verified_139 = real

    def test_a_bank_file_verified_at_two_shas_refuses_the_build(self):
        real = mk.verified_139
        try:
            def twice(rev):
                v = real(rev)
                v[mk.V2 + "bank_v2/Flux_0_wt.npy"]["f" * 64].append("x")
                return v
            mk.verified_139 = twice
            with self.assertRaises(mk.Refused):
                mk.build("HEAD")
        finally:
            mk.verified_139 = real


if __name__ == "__main__":
    unittest.main()
