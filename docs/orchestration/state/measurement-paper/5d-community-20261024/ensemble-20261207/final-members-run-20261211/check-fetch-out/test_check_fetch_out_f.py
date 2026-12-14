#!/usr/bin/env python3
"""Tests of check_fetch_out_f.py: the committed smoke fetch OUT passes, and each clause has planted negatives built from
those same real bytes, each changing only what its clause reads. Run: python3 -B test_check_fetch_out_f.py"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check_fetch_out_f.py"
SMOKE = HERE.parent / "fetch-20261211T073740Z" / "s.out"
SMOKE_SHA = "d948cc761d403d2f73d937f1608ffa9003cce742d507bb6a4c683cb6e551831e"   # smoke-pass.txt's RECEIPT sha256
PW = "/pscratch/sd/j/josephrb/ensemble-final-smoke-20261211"
ROSTER = "m5,m6,m7g"


def drop_section(blob: bytes, path_re: str) -> bytes:
    """blob without the one FILE section whose path matches path_re (header, body and the fetch's newline)."""
    m = re.search(rb"^== FILE (" + path_re.encode() + rb") sha256=[0-9a-f]{64} bytes=(\d+)\n", blob, re.M)
    assert m, path_re
    end = m.end() + int(m.group(2)) + 1
    return blob[:m.start()] + blob[end:]


def manifest_edit(blob: bytes, rel: str, new_row: bytes | None) -> bytes:
    m = re.search(rb"^[0-9a-f]{64}\t\d+\t" + re.escape(rel.encode()) + rb"\n", blob, re.M)
    assert m, rel
    return blob[:m.start()] + (new_row if new_row is not None else m.group(0)) + blob[m.end():]


def manifest_row(blob: bytes, rel: str) -> bytes:
    m = re.search(rb"^[0-9a-f]{64}\t\d+\t" + re.escape(rel.encode()) + rb"\n", blob, re.M)
    assert m, rel
    return m.group(0)


class CheckFetchOut(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.blob = SMOKE.read_bytes()
        assert hashlib.sha256(cls.blob).hexdigest() == SMOKE_SHA

    def run_on(self, blob: bytes, roster=ROSTER):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.out"
            p.write_bytes(blob)
            r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(p), PW, roster], capture_output=True,
                               text=True, timeout=60)
        return r.returncode, r.stdout

    def assertFails(self, blob, clause, roster=ROSTER):
        rc, out = self.run_on(blob, roster)
        self.assertEqual(rc, 1, out)
        self.assertIn("RESULT FAIL", out)
        self.assertIn(f"{clause} FAIL", out)
        return out

    def test_the_real_smoke_receipt_passes(self):
        rc, out = self.run_on(self.blob)
        self.assertEqual(rc, 0, out)
        self.assertIn("framed: 14 FILE sections, 62 MANIFEST rows, 6 attempts", out)
        self.assertIn("RESULT PASS", out)

    # (a) ------------------------------------------------------------------------------------------------------------
    def test_a_missing_run_section_fails_a(self):
        for pas, att in (("repeat", "m6"), ("main", "m7g")):
            with self.subTest(attempt=f"{pas}/{att}"):
                b = drop_section(self.blob, re.escape(f"{PW}/{pas}/{att}/ensemble-union/") + r"RUN-[^ ]*\.json")
                out = self.assertFails(b, "(a)")
                self.assertIn(f"(a) {pas}/{att}: no RUN-*.json or STOP-*.json FILE section", out)

    def test_a_roster_attempt_never_seen_fails_a(self):
        out = self.assertFails(self.blob, "(a)", roster=ROSTER + ",m7")
        self.assertIn("(a) main/m7: no RUN", out)
        self.assertIn("(a) repeat/m7: no RUN", out)

    def test_a_regular_file_where_ensemble_union_is_expected_fails_a(self):
        """fetch_f.sh:42's fail-open: the RUN section is gone and the MANIFEST lists ensemble-union as a file."""
        rel = next(r for r in re.findall(rb"\tmain/m5/ensemble-union/RUN-[^\n]*", self.blob)).decode()[1:]
        b = drop_section(self.blob, re.escape(f"{PW}/{rel}"))
        b = manifest_edit(b, rel, b"0" * 64 + b"\t5\tmain/m5/ensemble-union\n")
        out = self.assertFails(b, "(a)")
        self.assertIn("(a) main/m5: the MANIFEST lists ensemble-union or product as a regular file", out)

    def test_a_product_stop_section_counts(self):
        """The third glob of :42: a product/ensemble-union/STOP-*.json section satisfies (a) for its attempt."""
        m = re.search(rb"^== FILE (" + re.escape(f"{PW}/main/m6/ensemble-union/").encode()
                      + rb")RUN-([^ ]*\.json) ", self.blob, re.M)
        b = self.blob[:m.start(1)] + f"{PW}/main/m6/product/ensemble-union/".encode() + b"STOP-" + m.group(2) + b" " + \
            self.blob[m.end():]
        rc, out = self.run_on(b)
        self.assertNotIn("(a) main/m6", out)

    # (b) ------------------------------------------------------------------------------------------------------------
    def test_an_empty_manifest_digest_fails_b(self):
        """fetch_f.sh:58's fail-open: a failed sha256sum prints an empty digest with rc 0."""
        rel = "main/pilot-run.json"
        row = manifest_row(self.blob, rel)
        out = self.assertFails(manifest_edit(self.blob, rel, row[64:]), "(b)")
        self.assertIn(f"(b) MANIFEST row", out)
        self.assertIn("digest '' is not 64 hex", out)

    def test_a_non_hex_manifest_digest_fails_b(self):
        rel = "repeat/c-repeat.json"
        row = manifest_row(self.blob, rel)
        self.assertFails(manifest_edit(self.blob, rel, b"Z" * 64 + row[64:]), "(b)")
        self.assertFails(manifest_edit(self.blob, rel, row[:63] + row[64:]), "(b)")     # 63 hex

    def test_an_empty_file_header_digest_fails_b(self):
        """fetch_f.sh:32's fail-open: show() prints sha256= empty."""
        b = re.sub(rb"(== FILE " + re.escape(f"{PW}/main/pilot-run.json").encode() + rb" sha256=)[0-9a-f]{64}",
                   rb"\1", self.blob, count=1)
        self.assertNotEqual(b, self.blob)
        out = self.assertFails(b, "(b)")
        self.assertIn("(b) FILE", out)

    # (c) ------------------------------------------------------------------------------------------------------------
    def test_a_tab_in_a_manifest_name_fails_c(self):
        """fetch_f.sh:55-60's fail-open: a tab in a name splits the row."""
        rel = "repeat/c-repeat.json"
        row = manifest_row(self.blob, rel)
        out = self.assertFails(manifest_edit(self.blob, rel, row.replace(b"c-repeat", b"c-\trepeat")), "(c)")
        self.assertIn("4 tab-separated fields", out)

    def test_a_control_character_in_a_manifest_name_fails_c(self):
        rel = "repeat/c-repeat.json"
        row = manifest_row(self.blob, rel)
        for ch in (b"\x01", b"\x1b", b"\x7f"):
            with self.subTest(ch=ch):
                self.assertFails(manifest_edit(self.blob, rel, row.replace(b"c-repeat", b"c-" + ch + b"repeat")),
                                 "(c)")

    def test_a_newline_in_a_manifest_name_fails(self):
        rel = "repeat/c-repeat.json"
        row = manifest_row(self.blob, rel)
        rc, out = self.run_on(manifest_edit(self.blob, rel, row.replace(b"c-repeat", b"c-\nrepeat")))
        self.assertEqual(rc, 1, out)

    def test_a_control_character_in_a_file_header_path_fails_c(self):
        b = self.blob.replace(f"== FILE {PW}/main/pilot-run.json ".encode(),
                              f"== FILE {PW}/main/pilot\x01run.json ".encode(), 1)
        self.assertNotEqual(b, self.blob)
        out = self.assertFails(b, "(c)")
        self.assertIn("(c) FILE", out)

    # framing: fail closed ---------------------------------------------------------------------------------------------
    def test_unframeable_receipts_fail(self):
        hdr = f"== FILE {PW}/main/pilot-run.json ".encode()
        cases = {"no byte count": re.sub(rb"(" + re.escape(hdr) + rb"sha256=[0-9a-f]{64} bytes=)\d+", rb"\1",
                                         self.blob, count=1),
                 "wrong byte count": re.sub(rb"(" + re.escape(hdr) + rb"sha256=[0-9a-f]{64} bytes=)(\d+)",
                                            lambda m: m.group(1) + str(int(m.group(2)) - 1).encode(), self.blob,
                                            count=1),
                 "no manifest": self.blob.replace(b"== MANIFEST (every file under PW except the deploy)\n",
                                                  b"== NOT A MANIFEST\n"),
                 "no end line": self.blob[:self.blob.rindex(b"end=")],
                 "truncated": self.blob[:-1]}
        for name, b in cases.items():
            with self.subTest(case=name):
                self.assertNotEqual(b, self.blob)
                rc, out = self.run_on(b)
                self.assertEqual(rc, 1, f"{name}: {out}")

    def test_usage(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(SMOKE)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(SMOKE), "relative/pw", ROSTER],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
