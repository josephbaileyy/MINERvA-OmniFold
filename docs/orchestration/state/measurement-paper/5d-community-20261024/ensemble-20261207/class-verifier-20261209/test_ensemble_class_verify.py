"""Tests of ensemble_class_verify.py on §3-format fixtures: each member's out dir is written by the data wrapper's own
publish_verdict (run.json, SHA256SUMS, ensemble_data.done), with a product, an ensemble-union/1 side file and an
ensemble-column/1 column linked to it by ensemble_common.product_identity_sha256, as ensemble_data.run_member lays
them out. Every refusal and failure test asserts its reason as well as its exit code.

    python3 -B test_ensemble_class_verify.py
"""
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
import ens_capture as cap  # noqa: E402
import ensemble_class_verify as v  # noqa: E402
import ensemble_common as common  # noqa: E402
import ensemble_data as data  # noqa: E402
from unittest import mock  # noqa: E402

# The verifier's CLI has no roster option (#1899 read 1, B3); the tests run its main with ROSTER and ROSTER_SHA set to
# a fixture's roster, as a separate isolated process.
SHIM = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import ensemble_class_verify as v; "
        "v.ROSTER, v.ROSTER_SHA = Path(sys.argv[2]), sys.argv[3]; sys.exit(v.main(sys.argv[4:]))")


def finish_run_like(where, rec_name, record, ok, expected):
    """ens_capture.finish_run as #1900 writes it (its read-1 fix head): the record at ensemble-union/<rec_name>,
    <stem>.SHA256SUMS, <stem>.done. Used until finish_run is on main; test_the_b_fixture_is_finish_runs_layout binds
    the two byte for byte once it is."""
    where = Path(where)
    rec_path = where / cap.SIDE_DIR / rec_name
    stem = rec_name[:-len(".json")] if rec_name.endswith(".json") else rec_name
    sums, marker = where / f"{stem}.SHA256SUMS", where / f"{stem}.done"
    record["verdict"] = "PASS" if ok and record.get("complete", {}).get("pass") else "FAIL"
    products = {}
    for rec in record.get("side_files") or ():
        if rec.get("product") in expected:
            products[rec["product"]] = rec["product_sha256"]
            products[f"{cap.SIDE_DIR}/{rec['side']}"] = rec["side_sha256"]
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    common.write_json_atomic(rec_path, record)
    products[f"{cap.SIDE_DIR}/{rec_name}"] = common.sha256_file(rec_path)
    with sums.open("x", encoding="ascii") as fh:
        fh.write("".join(f"{d}  {n}\n" for n, d in sorted(products.items())))
    common.write_json_atomic(marker, {"schema": "ensemble-capture/1", "verdict": record["verdict"],
                                      "products": products, "sha256sums": sums.name,
                                      "sha256sums_sha256": common.sha256_file(sums),
                                      "run_record": f"{cap.SIDE_DIR}/{rec_name}"})
    return record["verdict"] == "PASS"


FINISH_RUN = getattr(cap, "finish_run", None) or finish_run_like

HEADER = ("ensemble", "set", "replica_id", "content", "file_name", "sha256", "bytes", "location", "verification",
          "pin", "bytes_record")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def committed(rel):
    return subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel}"], capture_output=True, check=True).stdout


class Fixture:
    """A class of n members under root, each laid out as ensemble_data.run_member publishes it."""

    def __init__(self, d, klass="laterals", n=3, kind="A"):
        self.d, self.klass, self.kind = d, klass, kind
        self.code = data.wrapper_code_digests()
        self.root = d / "root"
        self.root.mkdir()
        self.rows, self.roster_rows = [], []
        for i in range(n):
            self.add_member(f"lat_E{i}_b-_j-.npz", i)
        self.write()

    def add_member(self, name, i, node="nid00100"):
        if self.kind == "B":
            return self.add_b_members([name], i, node=node)
        stem = name[:-4]
        out = self.root / stem
        prod_dir = out / "product"
        prod_dir.mkdir(parents=True)
        product = {"xsec_flat": np.arange(6, dtype=np.float64) + i, "shape": np.array([2, 3]),
                   "meta": data.meta_array({"tag": stem, "slurm_job": "1000", "seconds_unfold": 1.5 + i})}
        p_sha = common.write_npz_x(prod_dir / name, product)
        identity = common.product_identity_sha256(product)
        side_meta = {"schema": common.SCHEMA_UNION, "definition": "135", "product_identity_sha256": identity,
                     "input_npz_sha256": "a" * 64, "table_sha256": "b" * 64, "code_sha256": dict(self.code)}
        (prod_dir / "ensemble-union").mkdir()
        side = prod_dir / "ensemble-union" / f"{stem}.union.npz"
        s_sha = common.write_npz_x(side, {"union_xsec": np.ones(4), "union_edges_0": np.arange(3.0),
                                          "meta": data.meta_array(side_meta)})
        digests = {f"product/{name}": p_sha, f"product/ensemble-union/{stem}.union.npz": s_sha}
        col, c_sha = "-", "-"
        if self.kind == "A":
            entry = np.arange(5)
            w = common.make_column(entry, entry, np.linspace(0.5, 1.0, 5), "float32")
            meta = common.column_meta(entry, entry, "float32", definition="135", input_npz_sha256="a" * 64,
                                      table_sha256="b" * 64, product_identity_sha256=identity)
            (prod_dir / "ensemble-columns").mkdir()
            c_sha = common.write_npz_x(prod_dir / "ensemble-columns" / f"{stem}.w.npz", {"w": w, "meta": data.meta_array(meta)})
            digests[f"product/ensemble-columns/{stem}.w.npz"] = c_sha
            col = f"{stem}/product/ensemble-columns/{stem}.w.npz"
        record = {"schema": data.SCHEMA, "writer": "s5p_numerics", "dtype": "float32", "controls": {},
                  "slurm_job": "1000", "node": node, "product_sha256": p_sha, "product_identity_sha256": identity,
                  "stem": stem, "reference_sha256": sha(f"reference {name}".encode())}   # ensemble_data's C-BIND
        assert data.publish_verdict(out, record, digests, "PASS") == 0
        ref = sha(f"reference {name}".encode())
        done = out / data.DONE
        self.rows.append({"member": name, "reference_sha256": ref, "done": f"{stem}/{data.DONE}",
                          "done_sha256": sha(done.read_bytes()), "product": f"{stem}/product/{name}",
                          "product_sha256": p_sha, "side": f"{stem}/product/ensemble-union/{stem}.union.npz",
                          "side_sha256": s_sha, "column": col, "column_sha256": c_sha})
        self.roster_rows.append({"ensemble": self.klass, "set": "s", "replica_id": str(i), "content": "fine-grid unfold",
                                 "file_name": name, "sha256": ref, "bytes": "1", "location": "x", "verification": "v",
                                 "pin": "p", "bytes_record": "r"})

    def b_product(self, where, name, i):
        stem = name[:-4]
        product = {"xsec_flat": np.arange(6, dtype=np.float64) + i, "shape": np.array([2, 3]),
                   "meta": data.meta_array({"tag": stem, "slurm_job": "1000"})}
        p_sha = common.write_npz_x(where / name, product)
        identity = common.product_identity_sha256(product)
        side_meta = {"schema": common.SCHEMA_UNION, "definition": "135", "product_identity_sha256": identity,
                     "input_npz_sha256": "a" * 64, "code_sha256": dict(self.code)}
        (where / cap.SIDE_DIR).mkdir(exist_ok=True)
        s_sha = common.write_npz_x(where / cap.SIDE_DIR / f"{stem}.union.npz",
                                   {"union_xsec": np.ones(4), "meta": data.meta_array(side_meta)})
        return {"product": name, "stem": stem, "product_sha256": p_sha, "product_identity_sha256": identity,
                "side": f"{stem}.union.npz", "side_sha256": s_sha, "controls": {}}

    def add_b_members(self, names, i, node="nid00100", task=None):
        """ONE (B) invocation writing ``names`` into one out directory, ended by finish_run: its record, SUMS and
        marker hold every product of the invocation (ens_capture.finish_run)."""
        task = task or names[0][:-4]
        where = self.root / task
        where.mkdir()
        written = [self.b_product(where, n, i + k) for k, n in enumerate(names)]
        record = {"schema": "ens-capture-run", "writer": "pvl_unfold", "node": node, "slurm_job": "1000",
                  "side_files": written, "complete": {"pass": True}}
        rec_name = f"RUN-pvl_unfold-{task}.json"
        assert FINISH_RUN(where, rec_name, record, True, list(names))
        done = where / f"RUN-pvl_unfold-{task}.done"
        for k, (n, w) in enumerate(zip(names, written)):
            ref = sha(f"reference {n}".encode())
            self.rows.append({"member": n, "reference_sha256": ref, "done": f"{task}/{done.name}",
                              "done_sha256": sha(done.read_bytes()), "product": f"{task}/{n}",
                              "product_sha256": w["product_sha256"], "side": f"{task}/{cap.SIDE_DIR}/{w['side']}",
                              "side_sha256": w["side_sha256"], "column": "-", "column_sha256": "-"})
            self.roster_rows.append({"ensemble": self.klass, "set": "s", "replica_id": str(i + k),
                                     "content": "fine-grid unfold", "file_name": n, "sha256": ref, "bytes": "1",
                                     "location": "x", "verification": "v", "pin": "p", "bytes_record": "r"})
        return done

    def write(self, rows=None, roster_rows=None, header=None):
        lines = [f"# {v.MANIFEST_SCHEMA}", "\t".join(header or v.MANIFEST_COLUMNS)]
        lines += ["\t".join(r[c] for c in v.MANIFEST_COLUMNS) for r in (self.rows if rows is None else rows)]
        self.manifest = self.d / "manifest.tsv"
        self.manifest.write_text("\n".join(lines) + "\n")
        buf = io.StringIO()
        w = csv.DictWriter(buf, HEADER, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(self.roster_rows if roster_rows is None else roster_rows)
        self.roster = self.d / "roster.tsv"
        self.roster.write_text(buf.getvalue())

    def run(self, klass=None, report=None, manifest_sha=None, roster_sha=None, expect_code=None, fresh=True):
        report = report or self.d / "report.json"
        if fresh and report.exists():
            report.unlink()
        argv = ["--class", klass or self.klass, "--manifest", str(self.manifest),
                "--expect-manifest-sha256", manifest_sha or sha(self.manifest.read_bytes()), "--root", str(self.root),
                "--report", str(report)]
        if expect_code is not None:
            code = self.d / "expect-code.json"
            code.write_text(json.dumps(expect_code))
            argv += ["--expect-code-sha256", str(code)]
        r = subprocess.run([sys.executable, "-I", "-B", "-c", SHIM, str(HERE), str(self.roster),
                            roster_sha or sha(self.roster.read_bytes()), *argv],
                           capture_output=True, text=True, timeout=120)
        rep = json.loads(report.read_text()) if report.exists() else None
        return r, rep


class _Writer:
    """open(path, "x") that really creates the file, with a write object standing in for the handle's writes."""

    def __init__(self, path, writer):
        self.fh = io.open(path, "x")
        self.writer = writer

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.fh.close()

    def write(self, text):
        return self.writer.write(text)

    def flush(self):
        return None


class Base(unittest.TestCase):
    kind, klass = "A", "laterals"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classver-"))
        self.f = Fixture(self.d, self.klass, 3, self.kind)

    def tearDown(self):
        shutil.rmtree(self.d)

    def failed(self, needle, member="lat_E1_b-_j-.npz", shared=()):
        """``shared``: members that also fail because the tested member's row names an artifact of theirs (one run,
        one member: #1899 read 2, BLOCKER 1)."""
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        self.assertIn(member, rep["failed"], rep["failed"])
        self.assertIn(needle, rep["failed"][member])
        for other in shared:
            self.assertIn(f"is also member(s) ['{member}']'s", rep["failed"][other])
        self.assertEqual(len(rep["members"]), 2 - len(shared))
        return rep

    def refused(self, needle, **kw):
        r, rep = self.f.run(**kw)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)
        self.assertIsNone(rep)


class Complete(Base):
    def test_a_complete_class_passes(self):
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertEqual((rep["C-COMPLETE"]["n_roster"], rep["C-COMPLETE"]["n_verified"]), (3, 3))
        self.assertEqual(rep["kind"], "A")
        self.assertEqual(rep["members"]["lat_E0_b-_j-.npz"]["dtype"], "float32")
        self.assertIn("C-COMPLETE PASS: laterals 3/3", r.stdout)

    def test_samecode_uniform_and_expected(self):
        r, rep = self.f.run(expect_code=self.f.code)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["code_sha256"], self.f.code)
        self.assertTrue(rep["code_uniform"])
        other = dict(self.f.code, **{"ensemble_data.py": "9" * 64})
        r, rep = self.f.run(expect_code=other)
        self.assertEqual(r.returncode, 3)
        self.assertIn("not --expect-code-sha256's", rep["code_error"])
        r, rep = self.f.run(expect_code={"x": "nothex"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("not a JSON object of path -> sha256", r.stderr)

    def test_a_missing_member_is_incomplete_never_substituted(self):
        self.f.write(rows=self.f.rows[:2])
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3)
        self.assertEqual(rep["missing"], ["lat_E2_b-_j-.npz"])
        self.assertEqual(rep["failed"], {})

    def test_the_report_is_exclusive(self):
        rep = self.d / "taken.json"
        rep.write_text("{}")
        r, _ = self.f.run(report=rep, fresh=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("REFUSED: Refused: ", r.stderr)              # refused before any read, not by open("x")
        self.assertIn("exists", r.stderr)
        self.assertEqual(rep.read_text(), "{}")


class Refusals(Base):
    def test_a_member_outside_the_roster(self):
        self.f.write(roster_rows=self.f.roster_rows[:2])
        self.refused("not roster members of laterals")

    def test_a_reference_digest_not_the_roster_s(self):
        rows = [dict(r) for r in self.f.rows]
        rows[0]["reference_sha256"] = "c" * 64
        self.f.write(rows=rows)
        self.refused("not roster members of laterals")

    def test_another_class_s_roster_row(self):
        rr = [dict(r) for r in self.f.roster_rows]
        rr[1]["ensemble"] = "C_resp"
        self.f.write(roster_rows=rr)
        self.refused("not roster members of laterals")

    def test_pins(self):
        self.refused("the manifest", manifest_sha="0" * 64)
        self.refused("the roster", roster_sha="0" * 64)

    def test_unknown_class_and_a_class_with_no_rows(self):
        self.refused("is not one of the declaration's", klass="lateral")
        self.refused("no 'fine-grid unfold' rows", klass="C_resp")

    def test_manifest_form(self):
        self.f.write(header=list(v.MANIFEST_COLUMNS[:-1]) + ["col_sha"])
        self.refused("header")
        self.f.write(rows=self.f.rows + [self.f.rows[0]])
        self.refused("listed twice")
        rows = [dict(r) for r in self.f.rows]
        rows[1]["column"], rows[1]["column_sha256"] = "-", "-"
        self.f.write(rows=rows)
        self.refused("an (A) member needs its column")
        self.f.write()
        self.f.manifest.write_text(self.f.manifest.read_text().replace("\n", "\r\n"))
        self.refused("LF-terminated")

    def test_a_duplicate_roster_row(self):
        self.f.write(roster_rows=self.f.roster_rows + [self.f.roster_rows[0]])
        self.refused("twice")

    def test_roster_form(self):
        """Q3: the frozen roster's header, LF and cells, and one file_name across all its fine-grid rows."""
        text = self.f.roster.read_text()
        self.f.roster.write_text(text.replace("\n", "\r\n"))
        self.refused("LF-terminated")
        self.f.write()
        self.f.roster.write_text(text.replace("bytes_record", "bytes_rec", 1))
        self.refused("roster's header")
        self.f.write()
        rr = [dict(r) for r in self.f.roster_rows] + [dict(self.f.roster_rows[0], ensemble="C_resp")]
        self.f.write(roster_rows=rr)                       # one product in two classes is the roster's own form
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rr = [dict(r) for r in self.f.roster_rows]
        rr[0]["file_name"] = "sub/lat_E0_b-_j-.npz"
        self.f.write(roster_rows=rr)
        self.refused("is not a product file name")


class MemberFailures(Base):
    def out(self, i=1):
        return self.f.root / f"lat_E{i}_b-_j-"

    def verify_here(self, read=None):
        """verify() in this process against the fixture's roster, with read_inside optionally replaced."""
        argv = ["--class", self.klass, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(self.d / "x.json")]
        with mock.patch.object(v, "ROSTER", self.f.roster), \
                mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                mock.patch.object(v, "read_inside", read or v.read_inside):
            return v.verify(v.parse(argv))

    def test_delta_b1_a_copied_run_regenerated_for_another_member_fails_both(self):
        """#1899 read 2, BLOCKER 1, the reader's reproduction: member 0's product, side file and column copied under
        member 1's names, member 1's run record and row regenerated to agree. Both rows would count the same bytes;
        both fail."""
        rels = {"product": "product/lat_E{}_b-_j-.npz", "side": "product/ensemble-union/lat_E{}_b-_j-.union.npz",
                "column": "product/ensemble-columns/lat_E{}_b-_j-.w.npz"}
        rows = [dict(r) for r in self.f.rows]
        digest = {}
        for key, rel in rels.items():
            raw = (self.out(0) / rel.format(0)).read_bytes()
            (self.out(1) / rel.format(1)).write_bytes(raw)
            rows[1][f"{key}_sha256"] = digest[rel.format(1)] = sha(raw)
        self.f.rows = rows
        run0 = json.loads((self.out(0) / "run.json").read_text())
        self._rewrite_run(1, digest=digest, product_sha256=run0["product_sha256"],
                          product_identity_sha256=run0["product_identity_sha256"])
        rep = self.verify_here()
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        for name, other in (("lat_E0_b-_j-.npz", "lat_E1_b-_j-.npz"), ("lat_E1_b-_j-.npz", "lat_E0_b-_j-.npz")):
            self.assertIn(f"is also member(s) ['{other}']'s", rep["failed"][name])
        self.assertEqual(sorted(rep["members"]), ["lat_E2_b-_j-.npz"])

    def test_delta_b1_a_rerun_of_another_member_under_this_name_fails_both(self):
        """BLOCKER 1, by identity (run 4: V50 survived): member 0's product re-run (another slurm_job, so other
        bytes, the same product identity), with its side file and column re-written (other bytes, the same links),
        under member 1's names and with member 1's record regenerated. No digest is shared; the identity is."""
        rels = {"product": "product/lat_E{}_b-_j-.npz", "side": "product/ensemble-union/lat_E{}_b-_j-.union.npz",
                "column": "product/ensemble-columns/lat_E{}_b-_j-.w.npz"}
        rows = [dict(r) for r in self.f.rows]
        digest = {}
        for key, rel in rels.items():
            arrays = dict(common.read_npz_hashed(self.out(0) / rel.format(0))[1])
            meta = json.loads(str(arrays["meta"]))
            meta["slurm_job" if key == "product" else "rewritten"] = "2000"
            arrays["meta"] = data.meta_array(meta)
            q = self.out(1) / rel.format(1)
            q.unlink()
            rows[1][f"{key}_sha256"] = digest[rel.format(1)] = common.write_npz_x(q, arrays)
            self.assertNotEqual(digest[rel.format(1)], rows[0][f"{key}_sha256"])
        self.f.rows = rows
        run0 = json.loads((self.out(0) / "run.json").read_text())
        self._rewrite_run(1, digest=digest, product_sha256=digest[rels["product"].format(1)],
                          product_identity_sha256=run0["product_identity_sha256"])
        rep = self.verify_here()
        for name, other in (("lat_E0_b-_j-.npz", "lat_E1_b-_j-.npz"), ("lat_E1_b-_j-.npz", "lat_E0_b-_j-.npz")):
            self.assertIn(f"its product_identity_sha256 is also member(s) ['{other}']'s", rep["failed"][name])
        self.assertEqual(sorted(rep["members"]), ["lat_E2_b-_j-.npz"])

    def test_delta_b1_an_a_run_of_another_members_reference_fails(self):
        """BLOCKER 1, (A): the run record's C-BIND reference must be the member's roster reference."""
        ref0 = json.loads((self.out(0) / "run.json").read_text())["reference_sha256"]
        self._rewrite_run(1, reference_sha256=ref0)
        self.failed("is not the member's roster reference")

    def test_delta_b2_the_run_record_is_parsed_from_the_bytes_it_was_hashed_in(self):
        """#1899 read 2, BLOCKER 2, the reader's reproduction: the run record changes between the open that hashes
        it and a later open. The verdict never rests on unhashed record bytes: the member fails."""
        real, seen = v.read_inside, {}
        rel = "lat_E1_b-_j-/run.json"

        def read(root, r):
            raw = real(root, r)
            if r == rel:
                seen[r] = seen.get(r, 0) + 1
                if seen[r] > 1:                                  # every open after the first sees other bytes
                    doc = json.loads(raw)
                    doc["node"] = "nid99999"
                    return json.dumps(doc).encode()
            return raw
        rep = self.verify_here(read)
        self.assertGreater(seen[rel], 1)
        self.assertIn("lat_E1_b-_j-.npz", rep["failed"])
        self.assertIn("the run record", rep["failed"]["lat_E1_b-_j-.npz"])
        self.assertNotIn("nid99999", json.dumps(rep["members"]))

    def test_delta_q4_a_malformed_zip_and_a_failed_report_write(self):
        """#1899 read 2, Q4: a digest-matching npz whose ZIP central directory is broken fails its member (exit 3, no
        traceback); a report write that fails after the exclusive open leaves no file (exit 2)."""
        p = self.out() / "product/lat_E1_b-_j-.npz"
        raw = p.read_bytes()
        self._replace(1, "product", p, raw[:-30])
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("lat_E1_b-_j-.npz", rep["failed"])
        report = self.d / "partial.json"

        class Boom:
            def write(self, text):
                raise OSError("disk full")
        with mock.patch.object(v, "ROSTER", self.f.roster), \
                mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                mock.patch("builtins.open", side_effect=lambda *a, **k: _Writer(a[0], Boom())):
            rc = v.main(["--class", self.klass, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                         sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(report)])
        self.assertEqual(rc, 2)
        self.assertFalse(os.path.lexists(report))

    def test_delta_q2_a_root_given_as_a_symlink_is_refused(self):
        """#1899 read 2, Q2: --root is never resolved through a symlink."""
        link = self.d / "root-link"
        link.symlink_to(self.f.root)
        argv = ["--class", self.klass, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                sha(self.f.manifest.read_bytes()), "--root", str(link), "--report", str(self.d / "y.json")]
        with mock.patch.object(v, "ROSTER", self.f.roster), \
                mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                self.assertRaises(v.Refused) as cm:
            v.verify(v.parse(argv))
        self.assertIn("is a symlink", str(cm.exception))

    def test_a_file_at_another_digest(self):
        rows = [dict(r) for r in self.f.rows]
        rows[1]["side_sha256"] = "d" * 64
        self.f.write(rows=rows)
        self.failed("not the manifest's")

    def test_an_a_marker_under_another_name_fails(self):
        """B2 (run 3, V35): an (A) member's marker must be publish_verdict's ensemble_data.done; the same bytes under
        another name are not its layout."""
        src = self.out() / data.DONE
        moved = self.out() / "other.done"
        moved.write_bytes(src.read_bytes())
        src.unlink()
        rows = [dict(r) for r in self.f.rows]
        rows[1].update(done="lat_E1_b-_j-/other.done", done_sha256=sha(moved.read_bytes()))
        self.f.write(rows=rows)
        self.failed(f"an (A) done marker is {data.DONE}, not other.done")

    def test_files_altered_after_their_record_fail(self):
        """A side file or product changed after the job (the director's binding requirement, 2026-12-09): its bytes
        are re-hashed against the digest its run record names, and the class FAILS, whether or not the manifest was
        re-made from the altered bytes."""
        for key, rel in (("side", "product/ensemble-union/lat_E1_b-_j-.union.npz"),
                         ("product", "product/lat_E1_b-_j-.npz")):
            p = self.out() / rel
            orig = p.read_bytes()
            p.write_bytes(orig + b"\0")                            # the record and the manifest are unchanged
            self.failed("not the manifest's")
            rows = [dict(r) for r in self.f.rows]
            rows[1][f"{key}_sha256"] = sha(p.read_bytes())        # a manifest re-made from the altered bytes
            self.f.write(rows=rows)
            self.failed("does not list the " + key)
            p.write_bytes(orig)
            self.f.write()

    def test_a_side_file_of_another_product(self):
        p = self.out() / "product/ensemble-union/lat_E1_b-_j-.union.npz"
        q = self.out(0) / "product/ensemble-union/lat_E0_b-_j-.union.npz"
        self._replace(1, "side", p, q.read_bytes())
        self.failed("C-LINK", shared=("lat_E0_b-_j-.npz",))

    def test_a_column_of_another_product(self):
        p = self.out() / "product/ensemble-columns/lat_E1_b-_j-.w.npz"
        q = self.out(0) / "product/ensemble-columns/lat_E0_b-_j-.w.npz"
        self._replace(1, "column", p, q.read_bytes())
        self.failed("C-LINK", shared=("lat_E0_b-_j-.npz",))

    def test_a_column_whose_dtype_is_not_its_meta_s(self):
        p = self.out() / "product/ensemble-columns/lat_E1_b-_j-.w.npz"
        arrays = common.read_npz_hashed(p)[1]
        arrays["w"] = arrays["w"].astype(np.float64)
        buf = io.BytesIO()
        np.savez(buf, **arrays)
        self._replace(1, "column", p, buf.getvalue())
        self.failed("meta says float32")

    def test_a_done_marker_with_verdict_fail(self):
        done = self.out() / data.DONE
        d = json.loads(done.read_text())
        d["verdict"] = "FAIL"
        self._replace(1, "done", done, json.dumps(d).encode())
        self.failed("verdict 'FAIL'")

    def _remeta(self, rel, **changes):
        p = self.out() / rel
        arrays = common.read_npz_hashed(p)[1]
        meta = json.loads(str(arrays["meta"]))
        meta.update(changes)
        arrays["meta"] = data.meta_array(meta)
        buf = io.BytesIO()
        np.savez(buf, **arrays)
        self._replace(1, "side" if "union" in rel else "column", p, buf.getvalue())

    def test_a_side_file_of_another_schema(self):
        self._remeta("product/ensemble-union/lat_E1_b-_j-.union.npz", schema="ensemble-union/0")
        self.failed("not an ensemble-union/1 file")

    def test_a_column_of_another_schema(self):
        self._remeta("product/ensemble-columns/lat_E1_b-_j-.w.npz", schema="ensemble-column/0")
        self.failed("not an ensemble-column/1 file")

    def test_a_member_on_another_code_set(self):
        self._remeta("product/ensemble-union/lat_E1_b-_j-.union.npz",
                     code_sha256=dict(self.f.code, **{"ensemble_common.py": "8" * 64}))
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3)
        self.assertEqual(rep["failed"], {})
        self.assertIn("more than one code set", rep["code_error"])
        self._remeta("product/ensemble-union/lat_E1_b-_j-.union.npz", code_sha256=None)
        self.failed("records no code_sha256")

    def test_a_column_on_another_table_than_its_side_file(self):
        self._remeta("product/ensemble-columns/lat_E1_b-_j-.w.npz", table_sha256="9" * 64)
        self.failed("disagree on table_sha256")

    def test_a_done_marker_of_another_schema(self):
        done = self.out() / data.DONE
        d = json.loads(done.read_text())
        d["schema"] = "ensemble-capture/1"
        self._replace(1, "done", done, json.dumps(d).encode())
        self.failed("'ensemble-capture/1'")

    def test_sha256sums_not_the_done_marker_s(self):
        sums = self.out() / "SHA256SUMS"
        sums.write_text(sums.read_text() + f"{'e' * 64}  extra\n")
        self.failed("SHA256SUMS")

    def test_sha256sums_listing_another_set_than_the_done_marker(self):
        # SHA256SUMS, the done marker's digest of it and the manifest's digest of the marker all agree; only the
        # SUMS listing has one more file than the marker's products.
        out = self.out()
        sums = out / "SHA256SUMS"
        sums.write_text(sums.read_text() + f"{'e' * 64}  zz-extra\n")
        done = json.loads((out / data.DONE).read_text())
        done["sha256sums_sha256"] = sha(sums.read_bytes())
        self._replace(1, "done", out / data.DONE, json.dumps(done).encode())
        self.failed("does not list exactly")

    def test_a_manifest_without_its_final_newline(self):
        # Unterminated, the last row would be dropped by the line split: refused, never read as one member fewer.
        self.f.manifest.write_text(self.f.manifest.read_text()[:-1])
        self.refused("LF-terminated")

    def test_run_json_with_no_node(self):
        self._rewrite_run(1, node=None)
        self.failed("names no node")

    def test_run_json_naming_another_product(self):
        self._rewrite_run(1, product_identity_sha256="f" * 64)
        self.failed("product_identity_sha256")

    def test_a_symlinked_or_dotted_path(self):
        rows = [dict(r) for r in self.f.rows]
        link = self.f.root / "alias"
        os.symlink(self.out(), link)
        rows[1]["product"] = rows[1]["product"].replace("lat_E1_b-_j-/", "alias/", 1)
        self.f.write(rows=rows)
        self.failed("symlink")
        rows[1]["product"] = "lat_E1_b-_j-/../lat_E1_b-_j-/product/lat_E1_b-_j-.npz"
        self.f.write(rows=rows)
        self.failed("not a plain relative path")

    def test_a_product_outside_the_done_marker_s_directory(self):
        (self.f.root / "stray").mkdir()
        shutil.copy(self.out() / "product/lat_E1_b-_j-.npz", self.f.root / "stray" / "lat_E1_b-_j-.npz")
        rows = [dict(r) for r in self.f.rows]
        rows[1]["product"] = "stray/lat_E1_b-_j-.npz"
        self.f.write(rows=rows)
        self.failed("not in the done marker's directory")

    # ------------------------------------------------------------------------------- #1899 read 1 (codex-school)

    def test_one_run_cannot_satisfy_two_rows(self):
        """B1, the reader's reproduction: member 1's row keeps its name and reference but names member 0's four
        artifacts at their digests, and member 1's output is gone."""
        shutil.rmtree(self.out(1))
        rows = [dict(r) for r in self.f.rows]
        for k in ("done", "done_sha256", "product", "product_sha256", "side", "side_sha256", "column", "column_sha256"):
            rows[1][k] = rows[0][k]
        self.f.write(rows=rows)
        self.failed("is not the member lat_E1_b-_j-.npz", shared=("lat_E0_b-_j-.npz",))

    def test_the_cli_takes_no_roster(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ensemble_class_verify.py"), "--class", "laterals",
                            "--manifest", str(self.f.manifest), "--expect-manifest-sha256", "a" * 64,
                            "--root", str(self.f.root), "--roster", str(self.f.roster), "--expect-roster-sha256",
                            sha(self.f.roster.read_bytes()), "--report", str(self.d / "r.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("unrecognized arguments: --roster", r.stderr)

    def test_a_0d_product_array_fails(self):
        """M4: C-LINK's identity hashes np.ascontiguousarray, which makes a 0-d array (1,): a product holding a 0-d
        array is refused, so a scalar cannot stand in for a length-one array."""
        p = self.out() / "product/lat_E1_b-_j-.npz"
        arrays = common.read_npz_hashed(p)[1]
        arrays["n_sel"] = np.array(7)
        buf = io.BytesIO()
        np.savez(buf, **arrays)
        self._replace(1, "product", p, buf.getvalue())
        self.failed("are 0-d")

    def test_every_listed_file_is_opened(self):
        """M5: a file the marker and SUMS list, missing or at another digest, fails the member."""
        self._rewrite_run(1, digest={"product/extra.bin": "e" * 64})
        self.failed("is not a regular file")
        (self.out() / "product/extra.bin").write_bytes(b"x")
        self.failed("a listed file lat_E1_b-_j-/product/extra.bin")

    def test_a_marker_repeating_a_key_fails(self):
        """M5: {"verdict": "FAIL", ..., "verdict": "PASS"} is not a PASS."""
        done = self.out() / data.DONE
        text = done.read_text()
        self.assertEqual(text.count('"verdict": "PASS"'), 1)
        self._replace(1, "done", done, text.replace('"verdict": "PASS"', '"verdict": "FAIL", "verdict": "PASS"').encode())
        self.failed("repeats a key")

    def test_malformed_inputs_fail_without_a_crash(self):
        """M6: a marker that is a JSON list, and a product that is a bare .npy, each fail their member."""
        done = self.out() / data.DONE
        orig = done.read_bytes()
        self._replace(1, "done", done, b"[]")
        self.failed("is not a JSON object")
        self._replace(1, "done", done, orig)
        p = self.out() / "product/lat_E1_b-_j-.npz"
        buf = io.BytesIO()
        np.save(buf, np.arange(3.0))
        self._replace(1, "product", p, buf.getvalue())
        self.failed("not an npz archive")

    def test_a_report_that_cannot_be_written_is_a_refusal(self):
        r, rep = self.f.run(report=self.d / "no" / "such" / "dir" / "r.json")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("REFUSED: FileNotFoundError", r.stderr)

    def test_reads_never_follow_a_symlink(self):
        """M7: the bytes are read with O_NOFOLLOW at every component, so a component swapped to a symlink after the
        path check is refused, not followed outside --root."""
        outside = self.d / "outside"
        outside.mkdir()
        (outside / "f.bin").write_bytes(b"secret")
        (self.f.root / "swap").symlink_to(outside)
        with mock.patch.object(v, "inside", lambda root, rel: None), self.assertRaises(OSError):
            v.read_inside(self.f.root.resolve(), "swap/f.bin")
        (self.f.root / "leaf.bin").symlink_to(outside / "f.bin")
        with mock.patch.object(v, "inside", lambda root, rel: None), self.assertRaises(OSError):
            v.read_inside(self.f.root.resolve(), "leaf.bin")

    def _replace(self, i, key, path, raw):
        """Member i with one file's bytes replaced, its done marker and manifest row re-made to agree: a SELF-CONSISTENT
        member, so only the property under test is wrong (or, for the done marker itself, the marker alone)."""
        path.write_bytes(raw)
        rows = [dict(r) for r in self.f.rows]
        rows[i][f"{key}_sha256"] = sha(raw)
        self.f.rows = rows
        if key == "done":
            self.f.write()
        else:
            self._rewrite_run(i, digest={path.relative_to(self.out(i)).as_posix(): sha(raw)})

    def _rewrite_run(self, i, digest=None, **fields):
        """Re-publish member i through publish_verdict, with run.json fields or a product digest changed."""
        out = self.out(i)
        run = json.loads((out / "run.json").read_text())
        done = json.loads((out / data.DONE).read_text())
        digests = {k: d for k, d in done["products"].items() if k != "run.json"}
        digests.update(digest or {})
        for name in ("run.json", "SHA256SUMS", data.DONE):
            (out / name).unlink()
        run.update(fields)
        run.pop("peak_rss_kib", None)
        data.publish_verdict(out, run, digests, "PASS")
        rows = [dict(r) for r in self.f.rows]
        rows[i]["done_sha256"] = sha((out / data.DONE).read_bytes())
        self.f.rows = rows
        self.f.write()


class ClassB(Base):
    kind, klass = "B", "model spread"

    def test_delta_q3_a_b_product_listed_in_another_directory_fails(self):
        """#1899 read 2, Q3: finish_run lists the product at entry["product"] beside the marker. A marker and sums
        re-made to list it under a subdirectory, at its digest, otherwise consistent, fail the member."""
        task, name = "lat_E1_b-_j-", "lat_E1_b-_j-.npz"
        where = self.f.root / task
        done = where / f"RUN-pvl_unfold-{task}.done"
        (where / "sub").mkdir()
        (where / name).rename(where / "sub" / name)
        marker = json.loads(done.read_text())
        products = marker["products"]
        products[f"sub/{name}"] = products.pop(name)
        sums = "".join(f"{d}  {q}\n" for q, d in sorted(products.items())).encode()
        (where / marker["sha256sums"]).write_bytes(sums)
        marker["sha256sums_sha256"] = sha(sums)
        done.write_text(json.dumps(marker))
        rows = [dict(r) for r in self.f.rows]
        rows[1].update(product=f"{task}/sub/{name}", done_sha256=sha(done.read_bytes()))
        self.f.write(rows=rows)
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("not where finish_run lists them", rep["failed"][name])

    def test_a_b_class_has_no_column(self):
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["kind"], "B")
        done = self.f.root / "lat_E1_b-_j-" / "RUN-pvl_unfold-lat_E1_b-_j-.done"   # the data wrapper's schema
        marker = json.loads(done.read_text())
        marker["schema"] = "ensemble-data/1"
        done.write_text(json.dumps(marker))
        rows = [dict(r) for r in self.f.rows]
        rows[1]["done_sha256"] = sha(done.read_bytes())
        self.f.write(rows=rows)
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3)
        self.assertIn("'ensemble-data/1'", rep["failed"]["lat_E1_b-_j-.npz"])
        self.f.write()
        rows = [dict(r) for r in self.f.rows]
        rows[0]["column"], rows[0]["column_sha256"] = "x", "a" * 64
        self.f.write(rows=rows)
        self.refused("a (B) member has no column")

    # ------------------------------------------------------------------------------- #1899 read 1 (codex-school)

    def test_a_b_invocation_of_several_members_verifies_each(self):
        """B2: one finish_run marker, SUMS and record for an invocation of two members; each row is verified against
        its own side_files record."""
        self.f.add_b_members(["batch_s1.npz", "batch_s2.npz"], 10, task="task-7")
        self.f.write()
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["C-COMPLETE"]["n_verified"], 5)

    def test_an_a_shaped_bundle_relabelled_capture_fails(self):
        """B2: the (A) layout under the (B) schema is not finish_run's output."""
        (self.d / "a").mkdir()
        a = Fixture(self.d / "a", "laterals", 2, "A")
        out = self.f.root / "lat_E1_b-_j-"
        shutil.rmtree(out)
        shutil.copytree(a.root / "lat_E1_b-_j-", out)
        marker = json.loads((out / data.DONE).read_text())
        marker["schema"] = "ensemble-capture/1"
        (out / data.DONE).write_text(json.dumps(marker))
        rows = [dict(r) for r in self.f.rows]
        rows[1].update({k: a.rows[1][k] for k in ("product", "product_sha256", "side", "side_sha256")})
        rows[1].update(done=f"lat_E1_b-_j-/{data.DONE}", done_sha256=sha((out / data.DONE).read_bytes()))
        self.f.write(rows=rows)
        self.failed("not finish_run's")

    def test_the_b_fixture_is_finish_runs_layout(self):
        """The local copy of finish_run writes the bytes ens_capture.finish_run writes (binds once #1900 is on main)."""
        if getattr(cap, "finish_run", None) is None:
            self.skipTest("ens_capture.finish_run lands with #1900: this binds at the first head holding both")
        outs = []
        for k, fn in enumerate((cap.finish_run, finish_run_like)):
            where = self.d / f"cmp{k}"
            where.mkdir()
            w = self.f.b_product(where, "cmp_s1.npz", 0)
            fn(where, "RUN-x.json", {"node": "n", "side_files": [w], "complete": {"pass": True}}, True, ["cmp_s1.npz"])
            outs.append({p.relative_to(where).as_posix(): p.read_bytes() for p in sorted(where.rglob("*")) if p.is_file()})
        self.assertEqual(outs[0], outs[1])

    def republish(self, edit):
        """Member 1's (B) record edited by ``edit``, then its SUMS, marker and manifest row re-made to agree: a
        self-consistent forgery, so only the record's content is wrong."""
        out, stem = self.f.root / "lat_E1_b-_j-", "RUN-pvl_unfold-lat_E1_b-_j-"
        rec = out / cap.SIDE_DIR / f"{stem}.json"
        record = json.loads(rec.read_text())
        edit(record)
        common.write_json_atomic(rec, record)
        marker = json.loads((out / f"{stem}.done").read_text())
        marker["products"][f"{cap.SIDE_DIR}/{stem}.json"] = common.sha256_file(rec)
        sums = out / f"{stem}.SHA256SUMS"
        sums.write_text("".join(f"{d}  {n}\n" for n, d in sorted(marker["products"].items())))
        marker["sha256sums_sha256"] = common.sha256_file(sums)
        common.write_json_atomic(out / f"{stem}.done", marker)
        rows = [dict(r) for r in self.f.rows]
        rows[1]["done_sha256"] = sha((out / f"{stem}.done").read_bytes())
        self.f.write(rows=rows)

    def test_a_b_record_naming_its_member_twice_or_another_side_fails(self):
        self.republish(lambda r: r["side_files"].append(dict(r["side_files"][0])))
        self.failed("2 side_files records")
        self.f.rows, self.f.roster_rows = [], []
        shutil.rmtree(self.f.root)
        self.f.root.mkdir()
        for i in range(3):
            self.f.add_member(f"lat_E{i}_b-_j-.npz", i)
        self.f.write()
        self.republish(lambda r: r["side_files"][0].update(side="other.union.npz"))
        self.failed("the run record's side file")

    def test_a_b_record_whose_complete_failed_fails(self):
        self.republish(lambda r: r.update(complete={"pass": False}))
        self.failed("complete() did not pass")

    def test_a_b_record_without_the_members_entry_fails(self):
        out = self.f.root / "lat_E1_b-_j-"
        rec = out / cap.SIDE_DIR / "RUN-pvl_unfold-lat_E1_b-_j-.json"
        record = json.loads(rec.read_text())
        record["side_files"][0]["product_sha256"] = "f" * 64
        for name in (rec, out / "RUN-pvl_unfold-lat_E1_b-_j-.SHA256SUMS", out / "RUN-pvl_unfold-lat_E1_b-_j-.done"):
            name.unlink()
        record.pop("verdict")
        FINISH_RUN(out, rec.name, record, True, ["lat_E1_b-_j-.npz"])
        rows = [dict(r) for r in self.f.rows]
        rows[1]["done_sha256"] = sha((out / "RUN-pvl_unfold-lat_E1_b-_j-.done").read_bytes())
        self.f.write(rows=rows)
        self.failed("does not list the product")


class FrozenRoster(unittest.TestCase):
    """The pinned roster at HEAD: KIND names exactly its fine-grid classes, with the declaration's §1 counts."""

    def test_classes_and_counts(self):
        raw = committed(v.ROSTER.relative_to(REPO).as_posix())
        self.assertEqual(sha(raw), v.ROSTER_SHA)
        rows = [r for r in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t") if r["content"] == v.ROSTER_CONTENT]
        counts = {}
        for r in rows:
            counts[r["ensemble"]] = counts.get(r["ensemble"], 0) + 1
        self.assertEqual(set(counts), set(v.KIND))
        self.assertEqual(counts, {"central (CV) result": 1, "C_stat set A": 50, "C_seed": 80, "universes": 175,
                                  "laterals": 10, "C_resp": 11, "C_PL,5D": 34, "closure and coverage (F0, 8,545)": 8545,
                                  "model spread": 6, "LL5D null roles": 454, "LL5D toys": 1200, "LL5D extras": 8})
        self.assertEqual(sum(1 for k in v.KIND.values() if k == "A"), 7)
        for klass in v.KIND:
            self.assertEqual(len(v.roster_members(raw, klass)), counts[klass])


if __name__ == "__main__":
    unittest.main()
