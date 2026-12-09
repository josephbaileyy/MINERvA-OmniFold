"""Tests for uc_receipt.py on synthetic fetch OUT directories in a temporary repository root."""
import contextlib
import hashlib
import importlib.util
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("uc_receipt", HERE / "uc_receipt.py")
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)
RECEIPT = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-20261210"
STEM = "fetch-20261210"


class TestReceipt(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ucr-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo, self.out, self.launch = self.tmp / "repo", self.tmp / "launch" / STEM, self.tmp / "launch"
        (self.repo / RECEIPT).parent.mkdir(parents=True)
        files = {"sacct-job.txt": "1|eav139_u1c|COMPLETED|0:0|5|node=1|r|m|\n", "job.err": "e\n", "job.out": "o\n",
                 "start_utc.txt": "2026-12-10T01:00:10Z\n", "end_utc.txt": "2026-12-10T01:04:50Z\n",
                 "out/lane0/out/steps.json": "[]\n", "out/lane0/out/rerun-bkg.stderr.txt": "x\n",
                 "out/driver-config-uc-lane0.log": "log\n", "out/lane0/out/SHA256SUMS": "s\n"}
        for rel, text in files.items():
            (self.out / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.out / rel).write_text(text)
        (self.out / "out/lane0/out/bkg").mkdir(parents=True)
        (self.out / "out/lane0/out/bkg/bkg_dump.npz").write_bytes(b"bkg-bytes")
        (self.out / "out/lane16/out/s1_seed45_0").mkdir(parents=True)
        (self.out / "out/lane16/out/s1_seed45_0/S1seed45_b1_j101.npz").write_bytes(b"seed-bytes")
        (self.out / "out.tar").write_bytes(b"tar-bytes")
        (self.launch / f"{STEM}.rc.txt").write_text("rc=0\n")
        (self.launch / "fetch-start-utc.txt").write_text("2026-12-10T01:00:00Z\n")
        (self.launch / "fetch-end-utc.txt").write_text("2026-12-10T01:05:00Z\n")
        (self.launch / f"{STEM}.driver.txt").write_text("driver out\n")
        (self.launch / f"{STEM}.driver.err.txt").write_text("")

    def run_main(self, receipt=RECEIPT):
        buf = io.StringIO()
        with mock.patch.object(u, "REPO", self.repo), contextlib.redirect_stdout(buf):
            rc = u.main(["--out", str(self.out), "--launcher-dir", str(self.launch), "--stem", STEM,
                         "--receipt", receipt])
        return rc, buf.getvalue()

    def refused(self, needle, receipt=RECEIPT):
        rc, out = self.run_main(receipt)
        self.assertEqual(rc, 1, out)
        self.assertIn(f"REFUSED", out)
        self.assertIn(needle, out)
        if receipt == RECEIPT and "exists" not in needle:
            self.assertFalse((self.repo / RECEIPT).exists())
        self.assertEqual([p.name for p in (self.repo / RECEIPT).parent.iterdir() if p.name.startswith(".uc-")], [])

    def test_a_fetch_out_becomes_its_receipt(self):
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertIn("9 files copied, 2 products listed, fetch rc 0", out)
        d = self.repo / RECEIPT
        got = sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())
        self.assertEqual(got, sorted([
            "sacct-job.txt", "job.err.txt", "job.out.txt", "out/lane0/out/steps.json", "out/lane0/out/rerun-bkg.stderr.txt",
            "out/driver-config-uc-lane0.log.txt", "out/lane0/out/SHA256SUMS", "npz.manifest.txt",
            "out.tar.manifest.txt", "rc.txt", "start_utc.txt", "end_utc.txt", "launcher-start_utc.txt",
            "launcher-end_utc.txt", "launcher-driver.txt", "launcher-driver.err.txt"]))
        self.assertEqual((d / "job.err.txt").read_bytes(), b"e\n")
        self.assertEqual((d / "rc.txt").read_text(), "0\n")
        self.assertEqual((d / "start_utc.txt").read_text(), "2026-12-10T01:00:10Z\n")   # the connect's own
        self.assertEqual((d / "launcher-start_utc.txt").read_text(), "2026-12-10T01:00:00Z\n")
        self.assertEqual((d / "launcher-driver.txt").read_text(), "driver out\n")
        rows = (d / "npz.manifest.txt").read_text().splitlines()
        self.assertEqual(rows[0], u.HEADER)
        sha = lambda b: hashlib.sha256(b).hexdigest()
        self.assertEqual(rows[1:], [f"{sha(b'bkg-bytes')}  9  ./out/lane0/out/bkg/bkg_dump.npz",
                                    f"{sha(b'seed-bytes')}  10  ./out/lane16/out/s1_seed45_0/S1seed45_b1_j101.npz"])
        self.assertIn(f"{sha(b'tar-bytes')}  out.tar", (d / "out.tar.manifest.txt").read_text())
        self.assertFalse(any(p.suffix == ".npz" or p.name == "out.tar" for p in d.rglob("*")))

    def test_the_manifest_matches_the_2b_gates_parser(self):
        self.assertEqual(self.run_main()[0], 0)
        spec2 = importlib.util.spec_from_file_location("g2b", HERE / "eavail139_2b_gates.py")
        g = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(g)
        man, size = g.strict_manifest((self.repo / RECEIPT / "npz.manifest.txt").read_text())
        self.assertEqual(size["./out/lane0/out/bkg/bkg_dump.npz"], 9)
        self.assertEqual(sorted(man), ["./out/lane0/out/bkg/bkg_dump.npz",
                                       "./out/lane16/out/s1_seed45_0/S1seed45_b1_j101.npz"])

    def test_a_nonzero_fetch_rc_is_recorded_not_hidden(self):
        (self.launch / f"{STEM}.rc.txt").write_text("rc=7\n")
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.repo / RECEIPT / "rc.txt").read_text(), "7\n")

    def test_a_malformed_launcher_rc_is_refused(self):
        for text in ("0\n", "rc=\n", "rc=0 extra\n", "rc=-1\n"):
            (self.launch / f"{STEM}.rc.txt").write_text(text)
            self.refused("not rc=N")

    def test_an_existing_receipt_or_a_bad_name_is_refused(self):
        (self.repo / RECEIPT).mkdir()
        self.refused("exists")
        self.refused("is not binding-u1/receipts/fetch-uc-YYYYMMDD", receipt=RECEIPT.replace("fetch-uc", "fetch-ua"))

    def test_a_symlink_atime_name_big_file_or_collision_is_refused_and_leaves_nothing(self):
        os.symlink("job.err", self.out / "link.txt")
        self.refused("symlink")
        (self.out / "link.txt").unlink()
        os.symlink("out", self.out / "dirlink")       # read r1 MINOR 1: rglob does not enter it
        self.refused("symlink: dirlink")
        (self.out / "dirlink").unlink()
        (self.out / "out/atime-probe.txt").write_text("a\n")
        self.refused("atime-named")
        (self.out / "out/atime-probe.txt").unlink()
        (self.out / "big.bin").write_bytes(b"0" * (u.MAX_BYTES + 1))
        self.refused("over")
        (self.out / "big.bin").unlink()
        (self.out / "job.err.txt").write_text("other\n")
        self.refused("would land on job.err.txt")
        (self.out / "job.err.txt").unlink()
        (self.out / "rc.txt").write_text("0\n")
        self.refused("would land on rc.txt")
        (self.out / "rc.txt").unlink()
        (self.out / "launcher-driver.txt").write_text("x\n")
        self.refused("would land on launcher-driver.txt")
        (self.out / "launcher-driver.txt").unlink()
        self.assertEqual(self.run_main()[0], 0)

    def test_no_product_or_missing_launcher_file_is_refused(self):
        for p in list(self.out.rglob("*.npz")):
            p.unlink()
        self.refused("no *.npz product")

    def test_a_missing_launcher_file_is_refused(self):
        (self.launch / "fetch-end-utc.txt").unlink()
        self.refused("fetch-end-utc.txt")


if __name__ == "__main__":
    unittest.main()
