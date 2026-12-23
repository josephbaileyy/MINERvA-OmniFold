"""Tests of v2_cresp: version 1's builder on synthetic products under version-2 pins, every refusal by its message, and
the real definition 139 record and table (their names and digests only). No real product is read.

    python3 -I -B nd-unfolding/tests/test_v2_cresp.py"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
import test_build_cresp as tb  # noqa: E402  (its synthetic products and assembly)
import build_cresp as bc  # noqa: E402
import fd_data_product as dp  # noqa: E402  (report_table)
import v2_cresp as vc  # noqa: E402

E = ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
RECORD = E / "cresp-hook-20261222/out/cresp139-hook-20261222T070426Z/s.out.txt"
TABLE = E / "arrays-a-20261210/tables/arrays-a-cresp139.json"
SOURCE = "5" * 64


def sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else Path(b).read_bytes()).hexdigest()


class World(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v2cresp-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp)
        cls.fx = tb.Fixture(cls.tmp)
        cls.fx.run("v1.npz")                                   # version 1's own run, the reference
        cls.root = cls.tmp / "class"
        cls.rows = []
        for k, v in enumerate(vc.VARIANTS):
            s = vc.stem(v)
            rel = f"main/task-{k}/{s}/product/{s}.npz"
            (cls.root / rel).parent.mkdir(parents=True)
            shutil.copy(bc.product_path(cls.fx.products, v), cls.root / rel)
            cls.rows.append({**{c: "-" for c in vc.va.MANIFEST_COLUMNS}, "member": f"{s}.npz", "product": rel,
                             "product_sha256": cls.fx.pins[v][0]})
        cls.members = [{"name": vc.stem(v), "producer_argv": ["--npz", "x", "--expect-npz-sha256", cls.fx.pins[v][1],
                                                               "--expect-bkg-sha256", cls.fx.pins[v][2]]} for v in vc.VARIANTS]

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="t-", dir=self.tmp))

    def manifest(self, rows=None) -> bytes:
        cols = vc.va.MANIFEST_COLUMNS
        return "\n".join([vc.va.MANIFEST_HEADER, "\t".join(cols), *("\t".join(r[c] for c in cols) for r in rows or self.rows), ""]).encode()

    def record(self, body=None, n=11, says=None, klass="cresp139", rc=0, stated=None) -> bytes:
        body = self.manifest() if body is None else body
        m = {"members": n, "manifest": f"/x/class-manifest.tsv:{says or sha(body)}"}
        return (f"hook\n== HOOK STDOUT\n{json.dumps(m)}\nCERTIFIED: {klass}, {n} of 11 C_resp rows certified here\n== HOOK STDERR\n"
                f"== HOOK RC {rc}\n== FILE class-manifest.tsv sha256={stated or sha(body)} bytes={len(body)}\n").encode() + body + b"== END\n"

    def assembly(self, **meta) -> Path:
        with np.load(self.fx.s1_path) as z:
            a = {k: z[k] for k in z.files if k != "meta"}
        a.update(meta.pop("arrays", {}))
        m = {"schema": "s1-assembly/1", "definition": "139", "converted_from": {"schema": "v2-s1-assembly/1", "npz_sha256": SOURCE}, **meta}
        np.savez_compressed(self.d / "s1.npz", **a, meta=json.dumps(m))
        return self.d / "s1.npz"

    def go(self, out="out", record=None, members=None, assembly=None, table=None, **change):
        (self.d / "record.txt").write_bytes(self.record() if record is None else record)
        t = {"schema": "ensemble-arrays-a/1", "class": "cresp139", "members": self.members if members is None else members, **(table or {})}
        (self.d / "table.json").write_text(json.dumps(t))
        pin = lambda p: {"path": str(p), "sha256": sha(p)}
        doc = {"schema": "v2-cresp-inputs/1", "definition": "139", "h2_definition": pin(tb.DEFINITION),
               "assembly": pin(assembly or self.assembly()), "source_assembly_sha256": SOURCE,
               "members_table": {"path": "table.json", "sha256": sha(self.d / "table.json")}, "record": pin(self.d / "record.txt"),
               "root": str(self.root)}
        doc.update(change)
        doc = {k: v for k, v in doc.items() if v is not None}
        (self.d / "in.json").write_text(json.dumps(doc))
        return vc.run(self.d / "in.json", sha(self.d / "in.json"), self.d / out)

    def refused(self, text, **kw):
        with self.assertRaises(SystemExit) as c:
            self.go(**kw)
        self.assertIn(text, str(c.exception))
        self.assertEqual([p.name for p in self.d.iterdir() if p.is_dir()], [], "something was left behind")

    def test_it_is_version_1s_result(self):
        got = self.go()
        out = self.d / "out"
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["CRESP-TABLE.md", "cresp.json", "cresp.npz", "run.json"])
        with np.load(out / "cresp.npz") as z, np.load(self.tmp / "v1.npz") as ref:
            self.assertEqual(sorted(z.files), sorted(ref.files))
            for k in set(z.files) - {"meta"}:
                np.testing.assert_array_equal(z[k], ref[k])
            m = json.loads(str(z["meta"]))
        a, b = (json.loads(p.read_text()) for p in (out / "cresp.json", self.tmp / "v1.json"))
        self.assertEqual(a["assembly_sha256"], sha(out / "cresp.npz"))
        self.assertEqual({k: v for k, v in a.items() if k not in ("meta", "assembly_sha256")},
                         {k: v for k, v in b.items() if k not in ("meta", "assembly_sha256")})
        self.assertEqual(m["inputs_sha256"], {**{v: self.fx.pins[v][0] for v in vc.VARIANTS}, "s1_assembly": sha(self.d / "s1.npz"),
                                              "definition": bc.sa.DEFINITION_SHA256})
        r = json.loads((out / "run.json").read_text())
        self.assertEqual((r["status"], r["source_assembly_sha256"], r["class_manifest_sha256"]), ("PRELIMINARY", SOURCE, sha(self.manifest())))
        self.assertEqual(r["outputs_sha256"], {n: sha(out / n) for n in ("cresp.npz", "cresp.json", "CRESP-TABLE.md")})
        self.assertEqual(got["outputs_sha256"], r["outputs_sha256"])
        self.assertNotEqual(bc.S1_ASSEMBLY_SHA256, sha(self.d / "s1.npz"))      # version 1's pins are back
        self.assertEqual(bc.PRODUCTS["zero"][0][:8], "f1d5178a")

    def test_the_table_is_the_one_the_data_product_reads(self):
        self.go()
        t = dp.report_table((self.d / "out/CRESP-TABLE.md").read_text())
        r = json.loads((self.d / "out/cresp.json").read_text())
        self.assertEqual(t["cells"], r["cells"])
        for k in dp.REPORT_COLUMNS:
            np.testing.assert_allclose(t[k], 100 * np.array(r["relative_sigma"][k]), atol=0.005 + 1e-9)
        self.assertFalse(np.allclose(t["C_resp"], t["C_total"]))

    def test_the_record(self):
        self.refused("does not hash to the sha256 the record states", record=self.record(stated="0" * 64))
        self.refused("certificate is for another manifest", record=self.record(says="0" * 64))
        self.refused("does not certify 11 of 11", record=self.record(n=10))
        self.refused("does not certify 11 of 11", record=self.record(klass="cresp135"))
        self.refused("does not certify 11 of 11", record=self.record(rc=2))
        self.refused("prints 2 class manifests", record=self.record() * 2)
        self.refused("prints 0 class manifests", record=b"nothing\n")
        self.refused("certificate is for another manifest",
                     record=self.record().replace(b'"members": 11', b'"members": 12'))

    def test_the_members(self):
        self.refused("exactly the 11 response members", record=self.record(self.manifest(self.rows[:-1])))
        self.refused("exactly the 11 response members", record=self.record(self.manifest(self.rows + self.rows[:1])))
        self.refused("exactly the 11 response members", members=self.members[:-1])
        self.refused("is repeated or has no input digests", members=self.members + self.members[:1])
        self.refused("is repeated or has no input digests",
                     members=[{"name": "mp1s1_zero_b-_j-", "producer_argv": ["--expect-npz-sha256", "1" * 64]}, *self.members[1:]])
        self.refused("not cresp139's", table={"class": "cresp135"})
        two = [dict(r) for r in self.rows]
        two[2].update(product=two[1]["product"], product_sha256=two[1]["product_sha256"])
        self.refused("product row is malformed", record=self.record(self.manifest(two)))
        two[2].update(product=self.rows[2]["product"])
        self.refused("the same product or the same input", record=self.record(self.manifest(two)))
        out = [dict(r) for r in self.rows]
        out[0]["product"] = "../" + out[0]["product"]
        self.refused("not a plain relative path", record=self.record(self.manifest(out)))
        swapped = [dict(m) for m in self.members]              # the +1 and -1 inputs exchanged
        swapped[1]["producer_argv"], swapped[2]["producer_argv"] = swapped[2]["producer_argv"], swapped[1]["producer_argv"]
        self.refused("input_npz_sha256", members=swapped)

    def test_the_product_bytes(self):
        bad = [dict(r) for r in self.rows]
        bad[3]["product_sha256"] = "a" * 64
        self.refused("sha256", record=self.record(self.manifest(bad)))

    def test_the_assembly(self):
        for bad in ({"schema": "v2-s1-assembly/1"}, {"definition": "135"}, {"converted_from": None},
                    {"converted_from": {"schema": "v2-s1-assembly/1", "npz_sha256": "6" * 64}},
                    {"converted_from": {"schema": "s1-assembly/1", "npz_sha256": SOURCE}}):
            self.refused("not definition 139's, converted from", assembly=self.assembly(**bad))
        self.refused("U is not this definition's", assembly=self.assembly(arrays={"U": 2 * self.fx.s1["U"]}))
        self.refused("C_total is not C_e + C_model_abs", assembly=self.assembly(arrays={"C_total": 2 * self.fx.s1["C_total"]}))

    def test_the_inputs_file(self):
        self.refused("the inputs file has keys", extra=1)
        self.refused("the inputs file has keys", root=None)
        self.refused("schema 'other'", schema="other")
        self.refused("definition 139", definition=139)
        self.refused("not the definition of the 16 cells", h2_definition={"path": "table.json", "sha256": "0" * 64})
        self.go()
        with self.assertRaises(SystemExit) as c:
            self.go()
        self.assertIn("exists", str(c.exception))

    def test_the_real_record_and_table(self):
        """The definition 139 class: 11 products and 11 input pairs, and the manifest's sha256 as FORMAT.md states it."""
        digest, rows = vc.certified_manifest(RECORD.read_bytes(), "cresp139")
        self.assertEqual(digest, "be3aaa0703255a887863f12003b4b4f57389ce53909cf9881aac9685ca407b97")
        pins = vc.table_pins(TABLE.read_bytes(), "cresp139")
        self.assertEqual(len(rows), 11)
        self.assertEqual({r["member"].removesuffix(".npz") for r in rows}, set(pins))
        self.assertEqual(set(pins), {vc.stem(v) for v in vc.VARIANTS})
        self.assertEqual(len({p for pair in pins.values() for p in pair}), 22)
        self.assertEqual(pins["mp1s1_em_m1_b-_j-"][0], "6076dfacd4aac5e671097cc3d0fc1c43ec4cf878eff03e6d42dd3f35e81be104")
        with self.assertRaises(SystemExit):
            vc.table_pins(TABLE.read_bytes(), "cresp135")


if __name__ == "__main__":
    unittest.main()
