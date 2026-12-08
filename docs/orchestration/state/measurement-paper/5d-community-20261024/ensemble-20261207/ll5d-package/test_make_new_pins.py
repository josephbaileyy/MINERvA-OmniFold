#!/usr/bin/env python3
"""Tests of make_new_pins rev 2. Every case runs on the REAL committed pins.json and sf1 manifest at the FIXED commit
96071ad3 (git show; no skip), with a full simulated staging receipt (the 751 rows of the staging package's
tables/stage-tables.json at $S, in stage_receipt_login.py's output format), through the CLI.
Run: python3 -B test_make_new_pins.py   (MNV_REPO: a checkout holding commit 96071ad3)"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("MNV_REPO") or subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
                                                         capture_output=True, text=True, check=True).stdout.strip())
COMMIT = "96071ad395440d68618766fe12cd477145422f14"
PINS = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/stage2/pins.json"
MAN = "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt"
TABLES = Path(os.environ.get("STAGE_TABLES") or HERE.parent / "staging-20261208" / "tables" / "stage-tables.json")
PROT = Path("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt")
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
NB, ND = S + "/bank", S + "/bank_detector"
OB = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
OD = "/pscratch/sd/j/josephrb/s5p-20260926/bank_detector"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{COMMIT}:{path}"], capture_output=True, check=True).stdout


class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pins_b, cls.man_b, cls.prot_b = git(PINS), git(MAN), PROT.read_bytes()
        assert sha(cls.pins_b).startswith("5adcd576") and sha(cls.man_b).startswith("3a50f502")
        t = json.loads(TABLES.read_text())
        rows = [(f"{NB}/{n}", size, h) for n, size, h, _k in t["bank"]]
        rows += [(r["dest"], r["size"], r["sha256"]) for r in t["tape"]]
        rows.append((t["flux_text"]["dest"], t["flux_text"]["size"], t["flux_text"]["sha256"]))
        cls.rows = rows

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="mnp-"))

    def receipt(self, rows=None, done=True, extra=""):
        lines = ['{"step": "start"}']
        lines += [f"RECEIPT\t{p}\t{s}\t{1797000000000000000 + i}\t{h}" for i, (p, s, h) in enumerate(rows or self.rows)]
        lines.append("ENS-STAGE-C DONE files=751 equal=751 exist_present=8/8" if done else "ENS-STAGE-C FAIL x")
        return "\n".join(lines) + "\n" + extra

    def run_cli(self, receipt=None, pins=None, man=None, prot=None, **over):
        f = {}
        for k, data in (("pins", pins or self.pins_b), ("man", man or self.man_b), ("prot", prot or self.prot_b),
                        ("staged", (receipt if receipt is not None else self.receipt()).encode())):
            f[k] = self.d / k
            f[k].write_bytes(data)
        args = {"old-pins": f["pins"], "old-manifest": f["man"], "staged": f["staged"], "protected": f["prot"],
                "out": self.d / "out", "expect-old-pins-sha256": sha(self.pins_b),
                "expect-old-manifest-sha256": sha(self.man_b), "expect-protected-sha256": sha(self.prot_b),
                "stage-root": S, "new-bank": NB, "new-detector-dir": ND}
        args.update({k.replace("_", "-"): v for k, v in over.items()})
        argv = [sys.executable, "-B", str(HERE / "make_new_pins.py")]
        for k, v in args.items():
            argv += [f"--{k}", str(v)]
        r = subprocess.run(argv, capture_output=True, text=True)
        return r, json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}

    def stop(self, msg, **kw):
        r, j = self.run_cli(**kw)
        self.assertEqual((r.returncode, j.get("new_pins")), (9, "STOP"), r.stdout + r.stderr)
        self.assertIn(msg, j["refused"])
        self.assertFalse((self.d / "out").exists())

    def test_full_receipt_passes(self):
        r, j = self.run_cli()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((j["n_files"], j["n_staged_unpinned"], j["receipt_inputs_part"]), (701, 32, 18))
        new = json.loads((self.d / "out/pins.json").read_text())
        old = json.loads(self.pins_b)
        rel = json.loads((self.d / "out/relocation.json").read_text())
        for o, n in rel["files"].items():
            self.assertEqual((new["files"][n]["sha256"], new["files"][n]["size"]),
                             (old["files"][o]["sha256"], old["files"][o]["size"]))
        man = (self.d / "out/inputs-sha256.txt").read_bytes()
        self.assertEqual(new["manifest_sha256"], sha(man))
        self.assertEqual(man, self.man_b.replace((OB + "/").encode(), (NB + "/").encode()))
        self.assertEqual(rel["old_manifest_sha256"], sha(self.man_b))
        self.assertEqual(len(rel["receipt_inputs_part"]), 18)
        self.assertEqual([x for x in os.listdir(self.d) if ".tmp." in x], [])

    def test_directory_part_alone_also_passes(self):
        rows = [r for r in self.rows if r[0].startswith((NB + "/", ND + "/"))]
        r, j = self.run_cli(receipt=self.receipt(rows))
        self.assertEqual((r.returncode, j["receipt_inputs_part"]), (0, 0))

    def test_only_the_701_pinned(self):
        pinned = set(json.loads(self.pins_b)["files"])
        rows = [r for r in self.rows if not r[0].startswith(NB + "/")
                or OB + r[0][len(NB):] in pinned]
        self.stop("not pinned) was not staged", receipt=self.receipt(rows))

    def test_receipt_not_done(self):
        self.stop("last ENS-STAGE-C line", receipt=self.receipt(done=False))

    def test_receipt_garbage_line(self):
        self.stop("neither a RECEIPT row", receipt=self.receipt(extra="hello\n"))

    def test_receipt_duplicate_row(self):
        self.stop("appears twice", receipt=self.receipt(self.rows + [self.rows[0]]))

    def test_row_outside_stage_root(self):
        self.stop("outside --stage-root", receipt=self.receipt(self.rows + [("/pscratch/x/y", 1, "a" * 64)]))

    def test_digest_differs(self):
        rows = list(self.rows)
        p, s, h = rows[5]
        rows[5] = (p, s, "0" * 64)
        self.stop("is not the pinned", receipt=self.receipt(rows))

    def test_bound_digests(self):
        self.stop("--pins: sha256", expect_old_pins_sha256="0" * 64)
        self.stop("--man: sha256", expect_old_manifest_sha256="0" * 64)
        self.stop("--prot: sha256", expect_protected_sha256="0" * 64)

    def test_pins_manifest_link(self):
        p = json.loads(self.pins_b)
        p["manifest_sha256"] = "0" * 64
        b = json.dumps(p).encode()
        self.stop("manifest_sha256 is not", pins=b, expect_old_pins_sha256=sha(b))

    def test_roots_protected_and_shape(self):
        self.stop("not a canonical absolute path", new_bank="stage/bank")
        self.stop("not a canonical absolute path", new_bank=S + "/bank/")
        self.stop("not a canonical absolute path", new_bank=S + "/x/../bank")
        self.stop("not disjoint", new_detector_dir=NB + "/det")
        self.stop("not under --stage-root", new_bank="/pscratch/sd/j/josephrb/other/bank")
        self.stop("equal to, under or above the protected", stage_root=OB, new_bank=OB + "/s/bank",
                  new_detector_dir=OB + "/s/det")
        self.stop("equal to, under or above the protected", stage_root="/pscratch/sd/j/josephrb",
                  new_bank="/pscratch/sd/j/josephrb/ensemble-stage-20261208/bank")

    def test_31_detector_pins(self):
        p = json.loads(self.pins_b)
        k = next(x for x in p["files"] if x.startswith(OD + "/"))
        del p["files"][k]
        b = json.dumps(p).encode()
        rows = [r for r in self.rows if r[0] != ND + k[len(OD):]]
        self.stop("31 pinned detector files", pins=b, expect_old_pins_sha256=sha(b), receipt=self.receipt(rows))

    def test_manifest_duplicate_and_malformed(self):
        lines = self.man_b.splitlines(keepends=True)
        bank_line = next(l for l in lines if (OB + "/").encode() in l)
        dup = self.man_b + bank_line
        p = json.loads(self.pins_b); p["manifest_sha256"] = sha(dup); b = json.dumps(p).encode()
        self.stop("duplicate path", man=dup, expect_old_manifest_sha256=sha(dup), pins=b,
                  expect_old_pins_sha256=sha(b))
        bad = self.man_b + b"not a line\n"
        p = json.loads(self.pins_b); p["manifest_sha256"] = sha(bad); b = json.dumps(p).encode()
        self.stop("malformed", man=bad, expect_old_manifest_sha256=sha(bad), pins=b, expect_old_pins_sha256=sha(b))

    def test_crlf_bytes_preserved(self):
        crlf = self.man_b.replace(b"\n", b"\r\n")
        p = json.loads(self.pins_b); p["manifest_sha256"] = sha(crlf); b = json.dumps(p).encode()
        r, j = self.run_cli(man=crlf, expect_old_manifest_sha256=sha(crlf), pins=b, expect_old_pins_sha256=sha(b))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual((self.d / "out/inputs-sha256.txt").read_bytes(),
                         crlf.replace((OB + "/").encode(), (NB + "/").encode()))

    def test_out_exists(self):
        (self.d / "out").mkdir()
        r, j = self.run_cli()
        self.assertEqual(r.returncode, 9)
        self.assertIn("exists", j["refused"])

    def test_tdw_missing_from_receipt(self):
        rows = [r for r in self.rows if r[0] != NB + "/GEANT_Pion_1_tdw.npy"]
        self.stop("was not staged", receipt=self.receipt(rows))


if __name__ == "__main__":
    unittest.main()
