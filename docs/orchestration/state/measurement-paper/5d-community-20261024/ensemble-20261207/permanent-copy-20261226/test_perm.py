#!/usr/bin/env python3
"""Tests of the permanent copies' scripts. Local: no NERSC, no real input.

    python3 -B test_perm.py

For each copy: the committed files are what mk_perm.py writes; the derived package passes the tests of the package it comes from, from the submit to the
fetch; the program that copies is byte for byte the one that copied the 62 input files; and the fetched reports fit the lists."""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import check_report as CR  # noqa: E402
import mk_perm as MP  # noqa: E402

COPY_INPUTS = "f1a09193d2a62bac966cfe9c503b87a43483b904d9b09f999f5e74e4ce6604b2"


class Perm(unittest.TestCase):
    def test_the_committed_files_and_the_derived_tests(self):
        self.assertEqual(sorted(p.name for p in PKG.iterdir() if p.is_dir() and p.name.startswith("permcopy")), sorted(MP.COPIES))
        for copy in MP.COPIES:
            with self.subTest(copy=copy), tempfile.TemporaryDirectory() as d:
                made = MP.package(REPO, copy)
                self.assertEqual(hashlib.sha256(made["copy_inputs.py"]).hexdigest(), COPY_INPUTS)
                for n in ("files.tsv", "submit_remote.sh", "fetch_remote.sh", f"connect_{copy}.sh"):
                    self.assertEqual((PKG / copy / n).read_bytes(), made[n], n)
                for n, b in made.items():
                    (Path(d) / n).write_bytes(b)
                r = subprocess.run([sys.executable, "-B", f"{d}/test_launch.py"], capture_output=True, text=True, timeout=600, env={**os.environ, "IC_REPO": REPO})
                self.assertEqual(r.returncode, 0, r.stderr[-3000:])
                self.assertRegex(r.stderr, r"Ran 7 tests in ")

    def test_a_wrong_size_or_sum_stops_the_list(self):
        real = MP.show
        self.addCleanup(setattr, MP, "show", real)
        sha = b"587358a997860d61533dac0610c2098ad2e999b861858c8756714cdb440518d3"       # the first file of the set pool
        zero = b"0" * 64
        for copy, where, old, new in (
                ("permcopy1", "/pool-", b"75162272", b"75162273"), ("permcopy1", "/pool-", sha, zero), ("permcopy1", "copyhome-20261222/files.tsv", sha, zero),
                ("permcopy1", "/pool-", b"pool_b5.npy", b"pool_b6.npy"),
                ("permcopy2", "/fetch_v2batches.sh", b"f270f61dfa67711285816666d1ae7b4558f516b218b5ed77fa394de54c2b4a76", zero),
                ("permcopy2", "/v2b2-", b"b4a76 94055 ", b"b4a76 94056 "),
                ("permcopy2", "/gencmp-20261222T050823Z/s.err", b"150af9161bf79e442941271292fdc3b0d9237f19551c972eff53a49df6a6c267", zero),
                ("permcopy2", "/gencmp-20261222T050823Z/s.err", b" 3094 ", b" 3095 "),
                ("permcopy2", "/gencmpN-20261222T081524Z/remote-commands", b"826959222a5f2f5aaa50eb32cac801e34ffda269bbfb7375b58b845aa37ea3b9", zero),
                ("permcopy2", "/small139-20261223T070045Z/s.err", b"SIZE 95602 out/num/data_b-_j1.npz", b"SIZE 95603 out/num/data_b-_j1.npz"),
                ("permcopy2", "/purity139-20261223T065220Z/s.err", b"a6ee0b10dedbca661732182f4ce9763df167a9609079b9f263aeafb4b4ff051c", zero),
                ("permcopy2", "/fetch_events139.sh", b"3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", zero),
                ("permcopy2", "/stage139.sh", b"aff31b77096f9e88870fa5dbfc303c9b7da4f3b01270112c0709d465580737e0", zero),
                ("permcopy2", "/stage-20261223T135807Z/s.err", b" 12926 ", b" 12927 "),
                ("permcopy3", "/config-p-b5.json", b"9fcc8dee823d901f94bcbb018b31f37a3b430fb056cbcd56eec75119a6218129", zero),
                ("permcopy3", "/inventory.jsonl", b"\"size\": 850424490", b"\"size\": 850424491")):
            hits = []

            def changed(repo, path):
                b = real(repo, path)
                if where not in path:
                    return b
                hits.append(path)
                self.assertIn(old, b)
                return b.replace(old, new)
            MP.show = changed
            with self.subTest(copy=copy, where=where, old=old):
                self.assertRaises(SystemExit, MP.table, REPO, copy)
                self.assertTrue(hits)

    def test_what_the_lists_name(self):
        rows = {c: [x.split("\t") for x in (PKG / c / "files.tsv").read_text().splitlines()[1:]] for c in MP.COPIES}
        paths = [r[2] for c in rows for r in rows[c]]
        self.assertEqual((len(paths), len(set(paths))), (49 + 5070 + 14, 49 + 5070 + 14))      # no file is in two copies
        self.assertEqual([p for p in paths if p.startswith("ll5d139-staged-")], ["ll5d139-staged-20261224/s1/s1_assembly.npz", "ll5d139-staged-20261224/cresp.npz"])
        self.assertEqual([p for p in paths if p.startswith("s5p-20260926/")], ["s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"])
        self.assertFalse([p for p in paths if "_ALL_" in p])
        for i in (1, 2):                                                                       # names of jobs, folders and copies are all different
            self.assertEqual(len({v[i] for v in MP.COPIES.values()}), len(MP.COPIES))
        self.assertTrue(all(v[1].startswith("enscopy_") for v in MP.COPIES.values()))



class Report(unittest.TestCase):
    def test_the_fetched_reports_fit_the_lists_and_each_fault_is_noticed(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "check_report.py")], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, (PKG / "receipts/COMPARED.txt").read_text()), r.stderr)
        copy, raw = "permcopy3", (PKG / CR.FETCHES["permcopy3"] / "s.out.txt").read_bytes()
        listed, dest = (PKG / copy / "files.tsv").read_bytes(), CR.TARGET + MP.COPIES[copy][2]
        self.assertEqual(CR.problems(raw, b"0\n", listed, dest)[0], [])
        head, body = re.search(rb"== cat run/REPORT-63991164\.tsv sha256=(\w{64}) bytes=\d+\n", raw), CR.block(raw, b"run/REPORT-63991164.tsv")
        sums = body.splitlines()[5].split(b"\t")[6]

        def put(new):                                                     # another report, with the right size and sum of its own
            digest = hashlib.sha256(new).hexdigest().encode()
            line = b"== cat run/REPORT-63991164.tsv sha256=%s bytes=%d\n" % (digest, len(new))
            return raw[:head.start()] + line + new + raw[head.end() + len(body):]
        rows = body.splitlines(keepends=True)
        for why, out, code, want in (("a sum read at the source", put(body.replace(sums, b"0" * 64, 1)), b"0", "the sums differ"),
                                     ("a missing row", put(b"".join(rows[:-1])), b"0", "rows are not the list's"),
                                     ("a swapped pair", put(b"".join([*rows[:-2], rows[-1], rows[-2]])), b"0", "rows are not the list's"),
                                     ("another target", put(body.replace(b"\t/global/cfs", b"\t/global/xfs", 1)), b"0", "another source, target or result"),
                                     ("a moved access time", raw.replace(b"access_times_moved=0", b"access_times_moved=1"), b"0", None),
                                     ("a STOP file", raw.replace(b"== ABSENT run/STOP", b"== cat run/STOP"), b"0", "STOP file"),
                                     ("a failed job", raw.replace(b"|COMPLETED|0:0|", b"|FAILED|1:0|"), b"0", "COMPLETED"),
                                     ("a failed fetch", raw, b"3", "didn't end with 0")):
            with self.subTest(why):
                self.assertNotEqual((out, code), (raw, b"0"))
                try:
                    bad = CR.problems(out, code, listed, dest)[0]
                except ValueError as e:
                    bad = [str(e)]
                self.assertTrue(bad and (want is None or any(want in b for b in bad)), bad)
        self.assertTrue(CR.problems(raw, b"0", listed + b"\n", dest)[0])


if __name__ == "__main__":
    unittest.main()
