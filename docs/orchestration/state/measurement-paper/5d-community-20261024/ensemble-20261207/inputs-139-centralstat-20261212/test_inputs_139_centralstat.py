"""inputs-139-centralstat.json against the REAL consumers (ensemble_common.input_manifest, match_input,
check_receipts), alone and read together with inputs-139.json, as the central-stat139 census reads both.

Run from anywhere: python3 -m unittest <this file>. The repository is this file's checkout and the revision is HEAD.
"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
TOP = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True).stdout.strip())
sys.path.insert(0, str(TOP / "nd-unfolding" / "ensemble"))
sys.path.insert(0, str(HERE))
import ensemble_common as ec                    # noqa: E402
import make_inputs_139_centralstat as mk        # noqa: E402

RAW = (HERE / "inputs-139-centralstat.json").read_bytes()
ENTRIES = ec.input_manifest(RAW, "139")
BASE_RAW = (TOP / mk.BASE).read_bytes()
BASE = ec.input_manifest(BASE_RAW, "139")
P = "/pscratch/sd/j/josephrb/"


def manifest_line(lane):
    """(sha256, bytes) from the U-A fetch manifest line for laneN's dump, parsed independently of the builder."""
    want = f"./out/lane{lane}/out/bkg/bkg_dump.npz"
    rows = [ln.split() for ln in (TOP / mk.UA_MANIFEST).read_text().splitlines() if ln.endswith("  " + want)]
    assert len(rows) == 1, (lane, rows)
    return rows[0][0], int(rows[0][1])


class Manifest(unittest.TestCase):
    def test_the_committed_file_is_the_build_at_head(self):
        self.assertEqual(mk.build("HEAD"), RAW)

    def test_the_binding_row_each_entry_is_its_lanes_fetch_manifest_line(self):
        lanes = (0, 1, 2, 3, 5)
        self.assertEqual([e["name"] for e in ENTRIES], [f"eav139-u1a/lane{k}/out/bkg/bkg_dump.npz" for k in lanes])
        for lane, e in zip(lanes, ENTRIES):
            sha, size = manifest_line(lane)
            self.assertEqual((e["sha256"], e["receipt"]), (sha, mk.UA_MANIFEST))
            self.assertIn(size, (16017221, 16017222))
        self.assertEqual([e["sha256"][:8] for e in ENTRIES],                       # ibu-chi's request
                         ["6c7bebc5", "61f1da35", "d1ea28f5", "18f3088b", "18f3088b"])

    def test_lanes_2_3_5_hold_the_bytes_of_pinned_dumps_at_their_own_paths(self):
        self.assertEqual(manifest_line(2), manifest_line(4))
        self.assertEqual(manifest_line(3), manifest_line(6))
        self.assertEqual(manifest_line(5), manifest_line(6))

    def test_the_wrapper_parses_it_on_139_and_refuses_it_on_135(self):
        self.assertEqual(len(ENTRIES), 5)
        with self.assertRaises(ec.Refused):
            ec.input_manifest(RAW, "135")

    def test_every_receipt_is_tracked_and_records_its_pin(self):
        self.assertEqual(set(ec.check_receipts(ENTRIES, TOP)), {e["name"] for e in ENTRIES})

    def test_the_base_manifest_is_unchanged_from_main(self):
        r = subprocess.run(["git", "-C", str(TOP), "merge-base", "HEAD", "origin/main"], capture_output=True,
                           text=True)
        base = r.stdout.strip() if r.returncode == 0 else "HEAD"
        at_base = subprocess.run(["git", "-C", str(TOP), "show", f"{base}:{mk.BASE}"], capture_output=True).stdout
        self.assertEqual(hashlib.sha256(BASE_RAW).hexdigest(), hashlib.sha256(at_base).hexdigest())
        self.assertEqual(len(BASE), 706)


class BothManifests(unittest.TestCase):
    """The central-stat139 census reads entries from BOTH documents: each U-A lane's dump path matches exactly one
    entry, at its own lane's U-A sha256."""
    ALL = BASE + ENTRIES

    def test_the_two_documents_are_disjoint_by_name(self):
        self.assertFalse({e["name"] for e in BASE} & {e["name"] for e in ENTRIES})

    def test_every_u_a_lanes_dump_matches_exactly_its_own_entry_in_place_and_staged(self):
        for lane in range(8):
            sha, _ = manifest_line(lane)
            rel = f"eav139-u1a/lane{lane}/out/bkg/bkg_dump.npz"
            for root in (P, P + "ensemble-stage139-X/"):
                e = ec.match_input(root + rel, self.ALL)
                self.assertEqual((e["name"], e["sha256"]), (rel, sha))

    def test_a_dump_outside_the_eight_u_a_lanes_matches_no_entry(self):
        for path in ("eav139-u1a/lane8/out/bkg/bkg_dump.npz", "eav139-u1c/lane0/out/bkg/bkg_dump.npz",
                     "eav139-u1a/lane0/out/rep0/bkg_dump.npz"):
            with self.assertRaises(ec.Refused):
                ec.match_input(P + path, self.ALL)

    def test_the_addendum_alone_still_refuses_another_lanes_dump(self):
        with self.assertRaises(ec.Refused):
            ec.match_input(f"{P}eav139-u1a/lane4/out/bkg/bkg_dump.npz", ENTRIES)


class BuildRefuses(unittest.TestCase):
    def manifest(self, edit):
        real = mk.show

        def show(rev, path, text=True):       # both views edited: the receipt check sees the same bytes
            out = real(rev, path, text)
            if path != mk.UA_MANIFEST:
                return out
            return edit(out) if text else edit(out.decode()).encode()
        return mock.patch.object(mk, "show", show)

    def test_a_missing_line_refuses(self):
        with self.manifest(lambda s: "\n".join(ln for ln in s.splitlines() if "lane1/out/bkg/" not in ln)):
            with self.assertRaises(mk.Refused):
                mk.build("HEAD")

    def test_a_repeated_line_refuses(self):
        def dup(s):
            line = next(ln for ln in s.splitlines() if ln.endswith("./out/lane0/out/bkg/bkg_dump.npz"))
            return s + "\n" + line.replace(line[:64], "e" * 64)
        with self.manifest(dup):
            with self.assertRaises(mk.Refused):
                mk.build("HEAD")

    def test_a_malformed_sha_refuses(self):
        def bad(s):
            line = next(ln for ln in s.splitlines() if ln.endswith("./out/lane0/out/bkg/bkg_dump.npz"))
            return s.replace(line, "Z" * 64 + line[64:])
        with self.manifest(bad):
            with self.assertRaisesRegex(mk.Refused, "well-formed lines"):
                mk.build("HEAD")

    def test_a_dump_already_in_the_base_refuses(self):
        real = mk.LANES
        try:
            mk.LANES = (0, 6)
            with self.assertRaises(mk.Refused):
                mk.build("HEAD")
        finally:
            mk.LANES = real

    def test_a_receipt_lacking_the_pin_refuses(self):
        real = mk.show

        def show(rev, path, text=True):
            out = real(rev, path, text)
            if path == mk.UA_MANIFEST and not text:
                return out.replace(b"6c7bebc5", b"00000000")
            return out
        with mock.patch.object(mk, "show", show):
            with self.assertRaises(mk.Refused):
                mk.build("HEAD")


if __name__ == "__main__":
    unittest.main()
