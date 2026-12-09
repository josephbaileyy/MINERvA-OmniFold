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
import ensemble_class_verify as v  # noqa: E402
import ensemble_common as common  # noqa: E402
import ensemble_data as data  # noqa: E402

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
                  "stem": stem}
        assert data.publish_verdict(out, record, digests, "PASS") == 0
        ref = sha(f"reference {name}".encode())
        done = out / data.DONE
        if self.kind == "B":                    # the capture's marker: ensemble_data's shape, its own schema
            marker = json.loads(done.read_text())
            marker["schema"] = "ensemble-capture/1"
            done.write_text(json.dumps(marker))
        self.rows.append({"member": name, "reference_sha256": ref, "done": f"{stem}/{data.DONE}",
                          "done_sha256": sha(done.read_bytes()), "product": f"{stem}/product/{name}",
                          "product_sha256": p_sha, "side": f"{stem}/product/ensemble-union/{stem}.union.npz",
                          "side_sha256": s_sha, "column": col, "column_sha256": c_sha})
        self.roster_rows.append({"ensemble": self.klass, "set": "s", "replica_id": str(i), "content": "fine-grid unfold",
                                 "file_name": name, "sha256": ref, "bytes": "1", "location": "x", "verification": "v",
                                 "pin": "p", "bytes_record": "r"})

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

    def run(self, klass=None, report=None, manifest_sha=None, roster_sha=None, expect_code=None):
        report = report or self.d / "report.json"
        if report.exists():
            report.unlink()
        argv = ["--class", klass or self.klass, "--manifest", str(self.manifest),
                "--expect-manifest-sha256", manifest_sha or sha(self.manifest.read_bytes()), "--root", str(self.root),
                "--roster", str(self.roster), "--expect-roster-sha256", roster_sha or sha(self.roster.read_bytes()),
                "--report", str(report)]
        if expect_code is not None:
            code = self.d / "expect-code.json"
            code.write_text(json.dumps(expect_code))
            argv += ["--expect-code-sha256", str(code)]
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ensemble_class_verify.py"), *argv],
                           capture_output=True, text=True, timeout=120)
        rep = json.loads(report.read_text()) if report.exists() else None
        return r, rep


class Base(unittest.TestCase):
    kind, klass = "A", "laterals"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classver-"))
        self.f = Fixture(self.d, self.klass, 3, self.kind)

    def tearDown(self):
        shutil.rmtree(self.d)

    def failed(self, needle, member="lat_E1_b-_j-.npz"):
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        self.assertIn(member, rep["failed"], rep["failed"])
        self.assertIn(needle, rep["failed"][member])
        self.assertEqual(len(rep["members"]), 2)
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
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ensemble_class_verify.py"), "--class", "laterals",
                            "--manifest", str(self.f.manifest), "--expect-manifest-sha256", sha(self.f.manifest.read_bytes()),
                            "--root", str(self.f.root), "--roster", str(self.f.roster), "--expect-roster-sha256",
                            sha(self.f.roster.read_bytes()), "--report", str(rep)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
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


class MemberFailures(Base):
    def out(self, i=1):
        return self.f.root / f"lat_E{i}_b-_j-"

    def test_a_file_at_another_digest(self):
        rows = [dict(r) for r in self.f.rows]
        rows[1]["side_sha256"] = "d" * 64
        self.f.write(rows=rows)
        self.failed("not the manifest's")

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
        self.failed("C-LINK")

    def test_a_column_of_another_product(self):
        p = self.out() / "product/ensemble-columns/lat_E1_b-_j-.w.npz"
        q = self.out(0) / "product/ensemble-columns/lat_E0_b-_j-.w.npz"
        self._replace(1, "column", p, q.read_bytes())
        self.failed("C-LINK")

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
        stray = self.f.root / "stray.npz"
        shutil.copy(self.out() / "product/lat_E1_b-_j-.npz", stray)
        rows = [dict(r) for r in self.f.rows]
        rows[1]["product"] = "stray.npz"
        self.f.write(rows=rows)
        self.failed("not in the done marker's directory")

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

    def test_a_b_class_has_no_column(self):
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["kind"], "B")
        done = self.f.root / "lat_E1_b-_j-" / data.DONE        # a (B) member with the data wrapper's marker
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
