#!/usr/bin/env python3
"""Tests of mk_records.py on a made-up log: python3 -B test_mk_records.py"""
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import mk_records as M


class Records(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.names = ["list.tsv", *M.FIRST, *(f"weights/statistics-{i:02d}.h5" for i in range(1, 41)), "factor-parts/central.h5.npz"]

    def who(self, text='[{"name": "Doe, Ann"}, {"name": "Roe, Bo", "orcid": "0"}]'):
        (self.d / "who.json").write_text(text)
        return self.d / "who.json"

    def make(self, **how):
        sums = "".join(f"{hashlib.sha256(n.encode()).hexdigest()}  {n}\n" for n in self.names)
        self.sha = hashlib.sha256(sums.encode()).hexdigest()
        sizes = "".join(f"{1000 + i} 440 {n}\n" for i, n in enumerate(self.names))
        (self.d / "log").write_text(f"before\n== cat run/STORE.sha256 sha256=x bytes=1\n{sums}== END run/STORE.sha256\n== SIZES\n{sizes}end\n")
        with mock.patch.object(M, "STORE_SUMS", self.sha):
            return M.make(self.d / "log", self.who(), **how)

    def test_every_packed_file_once(self):
        r = self.make()
        self.assertEqual([len(x["files"]) for x in r.values()], [16, 11, 11, 11])
        got = {f["path"].removeprefix(M.STORE + "/"): f for x in r.values() for f in x["files"]}
        self.assertEqual(sorted(got), sorted(n for n in self.names if n not in ("list.tsv", "factor-parts/central.h5.npz")))
        for i, n in enumerate(self.names):
            if n in got:
                self.assertEqual((got[n]["name"], got[n]["bytes"], got[n]["sha256"]), (n.split("/")[-1], 1000 + i, hashlib.sha256(n.encode()).hexdigest()))
        self.assertIn("replicas 351 to 900", r["record 2"]["metadata"]["title"]); self.assertIn("1,451 to 2,000", r["record 4"]["metadata"]["title"])
        self.assertIn("350 of the 2,000", r["record 1"]["metadata"]["description"])

    def test_it_stops(self):
        self.make()
        with self.assertRaisesRegex(SystemExit, "another SHA256SUMS"):
            M.make(self.d / "log", self.who())
        self.names.append("weights/more.h5")
        with self.assertRaisesRegex(SystemExit, "in no record"):
            self.make()

    def test_the_creators(self):
        """They come from the file alone; no name stands in the program."""
        self.assertEqual([x["metadata"]["creators"] for x in self.make().values()], [[{"name": "Doe, Ann"}, {"name": "Roe, Bo", "orcid": "0"}]] * 4)
        self.assertNotIn("creators", M.COMMON)
        args = [str(self.d / "log"), str(self.d / "out.json")]
        with mock.patch.object(M, "STORE_SUMS", self.sha):
            for more in ([], ["--creators"], ["--creators", str(self.d / "none")], ["--creators", str(self.d)]):
                with self.assertRaisesRegex(SystemExit, "creators is missing"):
                    M.main(args + more)
            for text in ("[]", "{}", '["Doe, Ann"]', '[{"name": "Doe"}]', '[{"name": "Doe, Ann", "x": 1}]', '[{"orcid": "0"}]'):
                with self.assertRaisesRegex(SystemExit, "isn't a list of creators"):
                    M.main([*args, "--creators", str(self.who(text))])
            self.assertFalse((self.d / "out.json").exists())
            self.assertEqual(M.main([*args, "--creators", str(self.who())]), 0)
            self.assertEqual(M.main([*args, "--test", "--creators", str(self.who())]), 2)

    def test_the_small_files_and_the_links(self):
        (self.d / "small").mkdir()
        for n in M.SMALL[1]:
            (self.d / "small" / n).write_text("text of " + n)
        r = self.make(small=(self.d / "small", "/far"))
        self.assertEqual([len(x["files"]) for x in r.values()], [23, 12, 12, 12])
        f = r["record 1"]["files"][-1]
        self.assertEqual((f["name"], f["path"], f["bytes"], f["sha256"]), ("comparison.zip", "/far/comparison.zip", 22, hashlib.sha256(b"text of comparison.zip").hexdigest()))
        links = lambda k: {(x["identifier"], x["relation"]) for x in r[f"record {k}"]["metadata"]["related_identifiers"]}  # noqa: E731
        self.assertLessEqual({(f"DOI of record {k}", "isSupplementedBy") for k in (2, 3, 4)}, links(1))
        self.assertEqual(links(3), {("DOI of record 1", "isSupplementTo"), (M.OPEN_DATA, "isDerivedFrom")})

    def test_the_rehearsal(self):
        self.make()
        with mock.patch.object(M, "STORE_SUMS", self.sha):
            r = M.rehearsal(self.d / "log")
            self.assertEqual(M.main([str(self.d / "log"), str(self.d / "out.json"), "--test"]), 0)
            self.assertEqual(M.main([str(self.d / "log"), str(self.d / "no.json"), "--test", "--small", "a", "b"]), 2)
        self.assertEqual(json.loads((self.d / "out.json").read_text()), r)
        self.assertEqual([[f["name"] for f in x["files"]] for x in r.values()], [["factors.h5", "starting-shapes.h5"], ["central.h5"]])
        for x in r.values():
            self.assertEqual(x["metadata"]["creators"], [{"name": "Test, Upload"}])
            self.assertTrue(x["metadata"]["title"].startswith("TEST")); self.assertIn("Please ignore", x["metadata"]["description"])
            for f in x["files"]:
                n = f["path"].removeprefix(M.STORE + "/")
                self.assertEqual((f["bytes"], f["sha256"]), (1000 + self.names.index(n), hashlib.sha256(n.encode()).hexdigest()))
        self.assertIn("DOI of record 2", json.dumps(r["record 1"])); self.assertIn("DOI of record 1", json.dumps(r["record 2"]))


if __name__ == "__main__":
    unittest.main()
