"""Tests for v2_f2d_adapter: the pin manifest's formats (PIN-MANIFEST-SCHEMA-DRAFT.md rev 3), on synthetic tables and
a synthetic stage. The schema requires tests on the producers' own writers' outputs before binding; those fixtures
are added when ens-build's ensemble-class-manifest/2 and LR's records exist."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_adapter as va  # noqa: E402  (first, so the module under test is the one beside these tests)
import v2_f2d_admit as ad  # noqa: E402

H = "a" * 64


def tsv(fmt, header, rows):
    return "\n".join(([fmt] if fmt else []) + ["\t".join(header)] + ["\t".join(r) for r in rows]) + "\n"


def receipts(rows, dtype="float32"):
    return tsv(va.RECEIPTS[0], va.RECEIPTS[1], [("dtype", "-", "-", dtype)] + list(rows))


def manifest_row(member, attempt, rejected="-", rerun="-"):
    return (member, H, f"{attempt}/done", H, member, H, f"{member}.side", H, "col", H, attempt, rejected, rerun)


RESP = [f"resp-s{i}.npz" for i in range(1, 9)]


def mapping_rows():
    rows = [("saved/central.npz", "central.npz", "-", "required", "no", "-")]
    for i, m in enumerate(RESP):
        rows.append((f"reruns/resp/A{i}/{m}", m, f"A{i}", "C_resp", "no", "saved-reference"))
    rows.append(("reruns/resp/R0/STOP.json", RESP[0], "R0", "C_resp", "no", "saved-reference"))
    rows.append(("reruns/resp/report.json", "C_resp:class", "-", "C_resp", "yes", "-"))
    for m in ("saved/nuwro-a.npz", "saved/nuwro-b.npz"):
        rows.append((m, Path(m).name, "-", "nuwro-saved", "no", "-"))
    return rows


class Tables(unittest.TestCase):
    def test_receipts(self):
        r = va.read_receipts(receipts([("class-manifest", "C_resp", "reruns/resp/manifest.tsv", H)]))
        self.assertEqual(r["dtype"], "float32")
        self.assertEqual(r["rows"][0]["path"], "reruns/resp/manifest.tsv")
        for why, text in (
                ("no dtype row", tsv(va.RECEIPTS[0], va.RECEIPTS[1], [])),
                ("two dtype rows", receipts([("dtype", "-", "-", "float64")])),
                ("an unknown dtype", receipts([], dtype="float16")),
                ("an unknown kind", receipts([("class-other", "x", "p", H)])),
                ("a duplicate path", receipts([("class-manifest", "a", "p", H), ("class-report", "a", "p", H)])),
                ("a bad sha", receipts([("class-manifest", "a", "p", "abc")])),
                ("an absolute path", receipts([("class-manifest", "a", "/p", H)])),
                ("a dotdot path", receipts([("class-manifest", "a", "x/../p", H)])),
                ("no format line", "\t".join(va.RECEIPTS[1]) + "\n"),
                ("a wrong header", receipts([]).replace("sha256\n", "sha\n", 1)),
                ("a short row", receipts([]) + "class-manifest\ta\tp\n"),
                ("an empty cell", receipts([("class-manifest", "", "p", H)])),
                ("a blank line", receipts([]) + "\n")):
            with self.subTest(why), self.assertRaises(va.AdapterRefusal):
                va.read_receipts(text)
        for why, text in (("no dtype row", tsv(va.RECEIPTS[0], va.RECEIPTS[1], [])),
                          ("two dtype rows", receipts([("dtype", "-", "-", "float64")]))):
            with self.subTest(f"{why}: refused for the dtype count"), \
                    self.assertRaisesRegex(va.AdapterRefusal, "not exactly one dtype row"):
                va.read_receipts(text)

    def test_class_manifest(self):
        text = tsv(va.CLASS_MANIFEST_FMT, va.CLASS_MANIFEST_2, [manifest_row("m1.npz", "A1", "R0,R1", "b" * 64),
                                                manifest_row("m2.npz", "B1")])
        rows = va.read_class_manifest(text)
        self.assertEqual(rows[0]["rejected_attempts"], ["R0", "R1"])
        self.assertEqual(rows[1]["rejected_attempts"], [])
        acc, rej = va.class_attempts([rows])
        self.assertEqual(acc, {"m1.npz": "A1", "m2.npz": "B1"})
        self.assertEqual(rej, {"m1.npz": {"R0", "R1"}})
        dup = va.read_class_manifest(tsv(va.CLASS_MANIFEST_FMT, va.CLASS_MANIFEST_2, [manifest_row("m1.npz", "A1", "R0,R0")]))
        self.assertEqual(va.class_attempts([dup])[1], {"m1.npz": ["R0", "R0"]})   # conflicting: classify's rule
        bad_done = list(manifest_row("m1.npz", "A1"))
        bad_done[2] = "A2/done"
        for why, rows_ in (("done outside its attempt", [tuple(bad_done)]),
                           ("a member twice", [manifest_row("m1.npz", "A1"), manifest_row("m1.npz", "A2")]),
                           ("an empty rejected id", [manifest_row("m1.npz", "A1", "R0,")]),
                           ("a bad rerun sha", [manifest_row("m1.npz", "A1", "-", "xyz")]),
                           ("a dotdot attempt", [manifest_row("m1.npz", "../A1")])):
            with self.subTest(why), self.assertRaises(va.AdapterRefusal):
                va.read_class_manifest(tsv(va.CLASS_MANIFEST_FMT, va.CLASS_MANIFEST_2, rows_))
        with self.assertRaises(ad.Stop):
            va.class_attempts([rows, va.read_class_manifest(tsv(va.CLASS_MANIFEST_FMT, va.CLASS_MANIFEST_2,
                                                                [manifest_row("m1.npz", "C1")]))])

    def test_mapping(self):
        m = va.read_mapping(tsv(va.MAPPING[0], va.MAPPING[1], mapping_rows()))
        self.assertEqual(m["owners"]["C_resp:class"], ad.Owner("block", "C_resp:class", "C_resp", True))
        self.assertEqual(m["owners"]["central.npz"].kind, "required")
        self.assertEqual(m["mapping"]["reruns/resp/A0/resp-s1.npz"], ad.Located("resp-s1.npz", "A0"))
        self.assertIsNone(m["mapping"]["saved/central.npz"].attempt)
        self.assertEqual(m["modes"]["resp-s1.npz"], "saved-reference")
        self.assertIn("saved/nuwro-a.npz", m["mapped"])
        base = mapping_rows()
        for why, change in (("an unknown owner", (1, 3, "C_other")),
                            ("evidence not yes/no", (1, 4, "maybe")),
                            ("an unknown mode", (1, 5, "fast")),
                            ("evidence on a member file", (1, 4, "yes")),
                            ("a class output not marked evidence", (10, 4, "no")),
                            ("evidence owned by a required file", (0, 4, "yes")),
                            ("a member with two owners", (9, 3, "shared")),
                            ("a member with two modes", (9, 5, "reference-free")),
                            ("a dotdot path", (0, 0, "saved/../x"))):
            rows = [list(r) for r in base]
            i, j, v = change
            rows[i][j] = v
            with self.subTest(why), self.assertRaises(va.AdapterRefusal):
                va.read_mapping(tsv(va.MAPPING[0], va.MAPPING[1], rows))
        with self.assertRaises(va.AdapterRefusal):
            va.read_mapping(tsv(va.MAPPING[0], va.MAPPING[1], base + [base[0]]))     # a path twice

    def test_comparator(self):
        good = {"writer": "ens_s5p_nullexp", "role": "null", "meta_field": "meta", "arrays": ["xsec", "meta"],
                "per_run": list(va.ec.PER_RUN), "relocation": {},
                "beside_sha": {"hypothesis.path": "hypothesis.sha256"}, "lateral_exception": [], "pins_pair": None}
        got = va.read_comparators(json.dumps([good, {**good, "role": "alt"}]))
        self.assertEqual(sorted(got), [("ens_s5p_nullexp", "alt"), ("ens_s5p_nullexp", "null")])
        self.assertEqual(va.read_comparator({**good, "pins_pair": {"old": H, "new": "b" * 64}})["pins_pair"]["old"], H)
        for why, bad in (("an extra key", {**good, "x": 1}), ("a missing key", {k: v for k, v in good.items()
                                                                                  if k != "pins_pair"}),
                         ("meta_field", {**good, "meta_field": "meta2"}),
                         ("per_run reordered", {**good, "per_run": list(reversed(va.ec.PER_RUN))}),
                         ("per_run short", {**good, "per_run": list(va.ec.PER_RUN)[:-1]}),
                         ("arrays empty", {**good, "arrays": []}), ("arrays repeated", {**good, "arrays": ["a", "a"]}),
                         ("beside_sha a list", {**good, "beside_sha": ["x"]}),
                         ("relocation a bad pair", {**good, "relocation": {"a": ["x"]}}),
                         ("lateral_exception a map", {**good, "lateral_exception": {}}),
                         ("pins_pair short", {**good, "pins_pair": {"old": H}}),
                         ("pins_pair not hex", {**good, "pins_pair": {"old": H, "new": "z" * 64}}),
                         ("an empty writer", {**good, "writer": ""})):
            with self.subTest(why), self.assertRaises(va.AdapterRefusal):
                va.read_comparator(bad)
        for text in ("[]", "{}", "not json", json.dumps([good, good])):
            with self.subTest(text=text[:10]), self.assertRaises(va.AdapterRefusal):
                va.read_comparators(text)

    def test_saved_schema(self):
        text = tsv(va.SAVED_SCHEMA[0], va.SAVED_SCHEMA[1],
                   [("central.npz", "s1", "3", "xsec:float64:224;meta:<U1:", "definition;stem")])
        s = va.read_saved_schema(text)
        self.assertEqual(s["central.npz"]["arrays"], [("xsec", "float64", (224,)), ("meta", "<U1", ())])
        self.assertEqual(s["central.npz"]["meta_keys"], ["definition", "stem"])
        for why, arrays, keys in (("not name:dtype:shape", "xsec:float64", "a"), ("a bad shape", "x:f8:2,y", "a"),
                                  ("a negative extent", "x:f8:-1", "a"), ("an array twice", "x:f8:1;x:f8:1", "a"),
                                  ("an empty key", "x:f8:1", "a;;b"), ("a key twice", "x:f8:1", "a;a")):
            with self.subTest(why), self.assertRaises(va.AdapterRefusal):
                va.read_saved_schema(tsv(va.SAVED_SCHEMA[0], va.SAVED_SCHEMA[1], [("f.npz", "w", "1", arrays, keys)]))
        with self.assertRaises(va.AdapterRefusal):
            va.read_saved_schema(text + "central.npz\ts1\t3\tx:f8:1\ta\n")


class Admission(unittest.TestCase):
    """admission_inputs on a synthetic stage: the receipt manifest authenticated by its pin, each listed file by
    its sha256, the class manifest read from those bytes, then classify."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.stage = Path(self.tmp.name) / "stage"
        self.files = [r[0] for r in mapping_rows()]
        for f in self.files:
            p = self.stage / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(f.encode())
        rows = [manifest_row(m, f"A{i}", "R0" if i == 0 else "-") for i, m in enumerate(RESP)]
        self.cm = self.stage / "reruns" / "resp" / "manifest.tsv"
        self.cm.write_text(tsv(va.CLASS_MANIFEST_FMT, va.CLASS_MANIFEST_2, rows))
        self.write_receipts()
        self.map_text = tsv(va.MAPPING[0], va.MAPPING[1], mapping_rows()
                            + [("reruns/resp/manifest.tsv", "C_resp:class", "-", "C_resp", "yes", "-")])

    def write_receipts(self):
        sha = hashlib.sha256(self.cm.read_bytes()).hexdigest()
        self.rc = Path(self.tmp.name) / "RECEIPTS.tsv"
        self.rc.write_text(receipts([("class-manifest", "C_resp", "reruns/resp/manifest.tsv", sha)]))
        self.pin = hashlib.sha256(self.rc.read_bytes()).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def run_it(self, **kw):
        args = dict(stage=self.stage, receipts=self.rc, receipts_sha256=self.pin, mapping_text=self.map_text,
                    fetched=self.files)
        args.update(kw)
        return va.admission_inputs(**args)

    def test_the_rejected_attempt_is_set_aside_on_its_authenticated_receipt(self):
        out = self.run_it()
        self.assertEqual(out["aside"], ["reruns/resp/R0/STOP.json"])
        self.assertEqual(out["conflicts"], {})
        self.assertEqual(out["dtype"], "float32")
        self.assertIn("reruns/resp/A0/resp-s1.npz", out["kept"])
        a = ad.Admission(out["owners"])                         # the owners make a valid admission ledger
        self.assertEqual(len(a.block_members("C_resp")), 8)

    def test_the_receipt_manifest_must_be_the_pinned_one(self):
        with self.assertRaisesRegex(ad.Stop, "pinned"):
            self.run_it(receipts_sha256="0" * 64)

    def test_a_listed_file_must_have_its_sha256(self):
        self.cm.write_text(self.cm.read_text() + "")
        with open(self.cm, "a") as fh:
            fh.write(f"{chr(9).join(manifest_row('resp-extra.npz', 'A9'))}\n")
        with self.assertRaisesRegex(ad.Stop, "not the receipt manifest's"):
            self.run_it()

    def test_a_symlinked_listed_file_is_refused(self):
        real = self.stage / "elsewhere.tsv"
        real.write_bytes(self.cm.read_bytes())
        self.cm.unlink()
        os.symlink(real, self.cm)
        with self.assertRaises(va.AdapterRefusal):
            self.run_it()

    def test_a_symlinked_directory_on_a_listed_path_is_refused(self):
        real = self.stage / "real-resp"
        (self.stage / "reruns" / "resp").rename(real)
        os.symlink(real, self.stage / "reruns" / "resp")
        with self.assertRaisesRegex(va.AdapterRefusal, "symlink"):
            self.run_it()

    def test_a_listed_path_that_is_a_directory_is_refused(self):
        self.cm.unlink()
        self.cm.mkdir()
        with self.assertRaisesRegex(va.AdapterRefusal, "not a regular file"):
            self.run_it()

    def test_an_unparsable_authenticated_manifest_stops(self):
        self.cm.write_text("not a manifest\n")
        self.write_receipts()
        with self.assertRaisesRegex(ad.Stop, "does not parse"):
            self.run_it()

    def test_an_unmapped_fetched_file_stops(self):
        with self.assertRaises(ad.Stop):
            self.run_it(fetched=self.files + ["reruns/resp/stray.npz"])


# ------------------------------------------------------------------ fixtures from the producer's real verifier
_CV_DIR = (_ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
           / "class-verifier-20261209")


def _verifier_tests():
    """ens-build's own test module (#1918): its Fixture lays each member out as ensemble_data.run_member publishes
    it, writes the ensemble-class-manifest/2 the arrays package writes, and runs the real verifier."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("cv_tests_for_adapter", _CV_DIR / "test_ensemble_class_verify.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ProducerOutputs(unittest.TestCase):
    """The adapter on manifests, reports and repeats from ensemble_class_verify.py itself (schema rev 3's rule:
    tests on the producers' own outputs before binding)."""

    @classmethod
    def setUpClass(cls):
        cls.cv = _verifier_tests()

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="adapter-cv-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.d)

    def fixture(self, sub, **kw):
        (self.d / sub).mkdir()
        return self.cv.Fixture(self.d / sub, **kw)

    def verified(self, f, **kw):
        r, rep = f.run(**kw)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"] and rep["C-REPEAT"]["pass"])
        return rep

    def test_the_formats_are_the_verifiers(self):
        v = self.cv.v
        self.assertEqual(va.CLASS_MANIFEST_2, tuple(v.MANIFEST_COLUMNS))
        self.assertEqual(va.CLASS_MANIFEST_FMT, f"# {v.MANIFEST_SCHEMA}")

    def test_a_manifest_without_its_format_line_is_refused(self):
        f = self.fixture("nofmt", klass="laterals", n=2, kind="A")
        text = f.manifest.read_text()
        self.assertTrue(text.startswith(va.CLASS_MANIFEST_FMT + "\n"))
        with self.assertRaisesRegex(va.AdapterRefusal, "first line"):
            va.read_class_manifest(text.split("\n", 1)[1])
        with self.assertRaisesRegex(va.AdapterRefusal, "first line"):
            va.read_class_manifest(text.replace("manifest/2", "manifest/1", 1))

    def test_a_verified_a_class_gives_the_verifiers_attempts(self):
        f = self.fixture("a", klass="laterals", n=3, kind="A")
        rep = self.verified(f)
        rows = va.read_class_manifest(f.manifest.read_text())
        accepted, rejected = va.class_attempts([rows])
        self.assertEqual(set(accepted), set(rep["members"]))
        for m, got in rep["members"].items():
            self.assertEqual(accepted[m], got["attempt"])
            self.assertEqual(next(r["rerun_sha256"] for r in rows if r["member"] == m), got["rerun_sha256"])
        self.assertEqual(rejected, {})

    def test_rejected_attempts_the_verifier_accepts_reach_classify(self):
        f = self.fixture("r", klass="laterals", n=3, kind="A")
        for rel, stop, verdict in (("retry/lat_E1_a1", True, None), ("retry/lat_E1_a2", False, "FAIL")):
            where = f.root / rel
            where.mkdir(parents=True)
            if stop:
                (where / "STOP.json").write_text(json.dumps({"error": "C-BIND failed"}))
            if verdict:
                (where / self.cv.data.DONE).write_text(json.dumps({"schema": self.cv.data.SCHEMA, "verdict": verdict,
                                                                   "products": {}}))
        rows = [dict(r) for r in f.rows]
        rows[1]["rejected_attempts"] = "retry/lat_E1_a1,retry/lat_E1_a2"
        f.write(rows=rows)
        rep = self.verified(f)
        accepted, rejected = va.class_attempts([va.read_class_manifest(f.manifest.read_text())])
        self.assertEqual(rejected, {"lat_E1_b-_j-.npz": set(rep["members"]["lat_E1_b-_j-.npz"]["rejected_attempts"])})

    def test_a_reproduction_b_class_carries_its_rerun_digest(self):
        f = self.fixture("b", klass="model spread", n=3, kind="B", mode="reproduction")
        rep = self.verified(f)
        rows = va.read_class_manifest(f.manifest.read_text())
        self.assertTrue(all(len(r["rerun_sha256"]) == 64 for r in rows))
        for r in rows:
            self.assertEqual(r["rerun_sha256"], rep["members"][r["member"]]["rerun_sha256"])
            self.assertEqual(r["attempt"], rep["members"][r["member"]]["attempt"])

    def test_the_verifiers_three_outputs_authenticate_as_receipts(self):
        f = self.fixture("rf", klass="model spread", n=3, kind="B", mode="reference-free")
        w = f.add_b_members(["lat_E1_b-_j-.npz"], 1, node="nid00200", task="repeat-1-nid00200", job="2000",
                            register=False)[0]
        rep = self.verified(f, repeats=f.write_repeats([w]))
        self.assertEqual(len(rep["repeats"]), 1)
        stage = self.d / "stage"
        (stage / "reruns" / "spread").mkdir(parents=True)
        files = {"class-manifest": f.manifest, "class-report": f.d / "report.json", "class-repeats": f.repeats}
        rows = []
        for kind, src in files.items():
            rel = f"reruns/spread/{src.name}"
            (stage / rel).write_bytes(src.read_bytes())
            rows.append((kind, "model spread", rel, hashlib.sha256(src.read_bytes()).hexdigest()))
        rec = self.d / "receipts.tsv"
        rec.write_text(receipts(rows))
        pin = hashlib.sha256(rec.read_bytes()).hexdigest()
        got = va.authenticate_receipts(stage, rec, pin)
        self.assertEqual(sorted(r["kind"] for r in got["rows"]), sorted(files))
        man = next(r for r in got["rows"] if r["kind"] == "class-manifest")
        parsed = va.read_class_manifest((stage / man["path"]).read_text())
        self.assertTrue(all(r["rerun_sha256"] == "-" for r in parsed))
        rp = stage / "reruns/spread/report.json"
        rp.write_bytes(rp.read_bytes().replace(b"model spread", b"model_spread", 1))
        with self.assertRaises(ad.Stop):
            va.authenticate_receipts(stage, rec, pin)


if __name__ == "__main__":
    unittest.main()
