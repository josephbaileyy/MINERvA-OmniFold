#!/usr/bin/env python3
"""Tests of ibu2_pairs.py on made-up records."""
import contextlib
import copy
import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ibu2_pairs as p  # noqa: E402

RESPONSE = [f"mp1s1_s{i}_b-_j-" for i in range(p.RESPONSE)]
VARIATIONS = ["S1_Band_0", "lat_X_0_b-_j-", p.TUNE, *RESPONSE]


def pin(path):
    return {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


class Pairs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        argv = ["--expect-npz-sha256", "e", "--expect-bkg-sha256", "b"]
        self.ibu = {r: {"writer_argv": argv, "n_rows": 9, "bank_weight_sha256": {"wt": "w"} if r[0] == "S" else None, "xsec_sha256": "same", "verdict": "PASS"} for r in [*VARIATIONS, p.CENTRAL]}
        self.ibu[p.TUNE]["writer_argv"] = [*argv, "--expect-ratio-sha256", "r"]
        for b in (1, 2, 3):
            self.ibu[f"data_b{b}_j{100 + b}"] = {"writer_argv": argv, "n_rows": 9, "xsec_sha256": f"x{b}", "verdict": "PASS", "replica": {
                "paired_with_five_variables": True, "replica": b, "seeds": {"data": b}, "rows": {"data": 5}, "numbers_sha256": {"data": f"n{b}"}, "rounding_shift": "not used"}}
        self.of = copy.deepcopy(self.ibu)
        for b in (1, 2, 3):
            del self.of[f"data_b{b}_j{100 + b}"]["replica"]["rounding_shift"]
            self.of[f"data_b{b}_j{100 + b}"]["xsec_sha256"] = "another"

    def go(self, n=3, twice=False):
        args = []
        for name, recs in (("ibu", self.ibu), ("omnifold", self.of)):
            runs, tar = self.d / f"{name}.tsv", self.d / f"{name}.tar"
            runs.write_text("run\tclass\n" + "".join(f"{r}\t{'weight' if r[0] == 'S' else 'shifted' if r[0] == 'l' else 'response'}\n" for r in VARIATIONS) + "five_b1\tfive-check\n")
            with tarfile.open(tar, "w") as t:
                for r, rec in [*recs.items(), ("five_b1", {}), *([("data_b1_j101", recs["data_b1_j101"])] if twice else [])]:
                    raw = json.dumps(rec).encode()
                    m = tarfile.TarInfo(f"{r}/record.json")
                    m.size = len(raw)
                    t.addfile(m, io.BytesIO(raw))
            f = self.d / f"{name}.json"
            f.write_text(json.dumps({"runs": pin(runs), "parts": [{"tar": pin(tar)}]}))
            args += [f"--{name}", str(f), pin(f)["sha256"]]
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = p.main([*args, "--replicas", str(n)])
        return rc, said.getvalue()

    def wrong(self, kind, names):
        rc, said = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("NOT THE SAME", said)
        self.assertEqual({k: v for k, v in json.loads(said[:said.rindex("}") + 1])["bad"].items() if v}, {kind: names})

    def test_the_same_events(self):
        rc, said = self.go()
        self.assertEqual((rc, said.splitlines()[-1]), (0, "THE SAME EVENTS"))
        self.assertIn('"variations": 14', said)

    def test_other_numbers(self):
        for key, value in (("numbers_sha256", {"data": "n9"}), ("seeds", {"data": 7}), ("rows", {"data": 4}), ("replica", 9)):
            with self.subTest(key):
                keep = self.of["data_b2_j102"]["replica"][key]
                self.of["data_b2_j102"]["replica"][key] = value
                self.wrong("other numbers", ["data_b2_j102"])
                self.of["data_b2_j102"]["replica"][key] = keep
        for side in (self.ibu, self.of):
            side["data_b1_j101"]["replica"]["paired_with_five_variables"] = False
        self.wrong("other numbers", ["data_b1_j101"])

    def test_other_events(self):
        self.of["S1_Band_0"]["bank_weight_sha256"] = {"wt": "v"}
        self.of["lat_X_0_b-_j-"]["n_rows"] = 8
        self.of["data_b3_j103"]["writer_argv"] = ["--expect-npz-sha256", "f", "--expect-bkg-sha256", "b"]
        self.of[RESPONSE[0]]["writer_argv"] = ["--expect-npz-sha256", "e", "--expect-bkg-sha256", "c"]
        self.wrong("other events or weights", ["S1_Band_0", "lat_X_0_b-_j-", RESPONSE[0], "data_b3_j103"])

    def test_another_generator_file(self):
        for argv in (["--expect-npz-sha256", "e", "--expect-bkg-sha256", "b", "--expect-ratio-sha256", "s"], ["--expect-npz-sha256", "e", "--expect-bkg-sha256", "b"]):
            self.of[p.TUNE]["writer_argv"] = argv
            self.wrong("other events or weights", [p.TUNE])

    def test_runs_that_failed(self):
        self.ibu["S1_Band_0"]["verdict"] = "FAIL"
        self.of["data_b2_j102"]["verdict"] = "FAIL"
        del self.of["lat_X_0_b-_j-"]["verdict"]
        self.wrong("runs that failed", ["S1_Band_0", "lat_X_0_b-_j-", "data_b2_j102"])

    def test_tune_v1_must_be_the_central_value(self):
        kind = "Tune v1 isn't the central value"
        self.ibu[p.CENTRAL]["xsec_sha256"] = "other"
        self.wrong(kind, [p.TUNE])
        self.ibu[p.CENTRAL].update(xsec_sha256="same", verdict="FAIL")
        self.wrong(kind, [p.TUNE])
        del self.ibu[p.CENTRAL]
        self.wrong(kind, [p.TUNE])

    def test_missing_and_double_runs(self):
        del self.of["lat_X_0_b-_j-"], self.ibu["data_b2_j102"]
        self.wrong("missing", ["lat_X_0_b-_j-", "data_b2_j102"])
        self.setUp()
        with self.assertRaisesRegex((SystemExit, Exception), "twice"):
            self.go(twice=True)

    def test_a_response_that_changes_ibu(self):
        self.ibu[RESPONSE[3]]["xsec_sha256"] = "other"
        self.wrong("response runs that differ", sorted(RESPONSE)[:10])   # it prints ten names


if __name__ == "__main__":
    unittest.main()
