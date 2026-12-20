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
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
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

    def __init__(self, d, klass="laterals", n=3, kind="A", mode="reproduction", record_changes=None,
                 side_changes=None):
        self.d, self.klass, self.kind, self.mode = d, klass, kind, mode
        self.record_changes, self.side_changes = dict(record_changes or {}), dict(side_changes or {})  # (B) plants
        self.code = data.wrapper_code_digests()
        self.root = d / "root"
        self.root.mkdir()
        self.rows, self.roster_rows = [], []
        for i in range(n):
            self.add_member(f"lat_E{i}_b-_j-.npz", i)
        self.write()

    def add_member(self, name, i, node="nid00100", attempt=None, job="1000", register=True, writer=None,
                   per_run=True):
        """One (A) member's out dir, or (register=False) a separate attempt of it: a C-REPEAT witness, whose
        ensemble-class-repeats/1 row is returned. ``job`` is a per-run field; per_run=False drops slurm_job."""
        if self.kind == "B":
            return self.add_b_members([name], i, node=node, task=attempt, job=job, register=register,
                                      writer=writer or "pvl_unfold", per_run=per_run)
        stem = name[:-4]
        attempt = attempt or stem
        out = self.root / attempt
        prod_dir = out / "product"
        prod_dir.mkdir(parents=True)
        pmeta = {"tag": stem, "slurm_job": job, "seconds_unfold": 1.5 + i + int(job) % 7}
        if not per_run:
            pmeta.pop("slurm_job")
        product = {"xsec_flat": np.arange(6, dtype=np.float64) + i, "shape": np.array([2, 3]),
                   "meta": data.meta_array(pmeta)}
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
        record = {"schema": data.SCHEMA, "writer": writer or "s5p_numerics", "dtype": "float32", "controls": {},
                  "mode": "reproduction", "slurm_job": job, "node": node, "product_sha256": p_sha, "product_identity_sha256": identity,
                  "stem": stem, "reference_sha256": sha(f"reference {name}".encode())}   # ensemble_data's C-BIND
        record.update(getattr(self, "record_changes", {}))
        assert data.publish_verdict(out, record, digests, "PASS") == 0
        ref = sha(f"reference {name}".encode())
        done = out / data.DONE
        if not register:
            return {"member": name, "attempt": attempt, "done": f"{attempt}/{data.DONE}",
                    "done_sha256": sha(done.read_bytes()), "product_sha256": p_sha, "side_sha256": s_sha,
                    "column_sha256": c_sha}
        self.rows.append({"member": name, "reference_sha256": ref, "done": f"{stem}/{data.DONE}",
                          "done_sha256": sha(done.read_bytes()), "product": f"{stem}/product/{name}",
                          "product_sha256": p_sha, "side": f"{stem}/product/ensemble-union/{stem}.union.npz",
                          "side_sha256": s_sha, "column": col, "column_sha256": c_sha, "attempt": stem,
                          "rejected_attempts": "-", "rerun_sha256": "-"})
        self.roster_rows.append({"ensemble": self.klass, "set": "s", "replica_id": str(i), "content": "fine-grid unfold",
                                 "file_name": name, "sha256": ref, "bytes": "1", "location": "x", "verification": "v",
                                 "pin": "p", "bytes_record": "r"})

    def b_product(self, where, name, i, job="1000", per_run=True):
        stem = name[:-4]
        pmeta = {"tag": stem, "slurm_job": job} if per_run else {"tag": stem}
        product = {"xsec_flat": np.arange(6, dtype=np.float64) + i, "shape": np.array([2, 3]),
                   "meta": data.meta_array(pmeta)}
        p_sha = common.write_npz_x(where / name, product)
        identity = common.product_identity_sha256(product)
        side_meta = {"schema": common.SCHEMA_UNION, "definition": "135", "product_identity_sha256": identity,
                     "input_npz_sha256": "a" * 64, "code_sha256": dict(self.code)}
        side_meta.update(getattr(self, "side_changes", {}))
        side_meta = {k: x for k, x in side_meta.items() if x is not None}
        (where / cap.SIDE_DIR).mkdir(exist_ok=True)
        s_sha = common.write_npz_x(where / cap.SIDE_DIR / f"{stem}.union.npz",
                                   {"union_xsec": np.ones(4), "meta": data.meta_array(side_meta)})
        return {"product": name, "stem": stem, "product_sha256": p_sha, "product_identity_sha256": identity,
                "side": f"{stem}.union.npz", "side_sha256": s_sha, "controls": {}}

    def add_b_members(self, names, i, node="nid00100", task=None, job="1000", register=True, writer="pvl_unfold",
                      per_run=True):
        """ONE (B) invocation writing ``names`` into one out directory, ended by finish_run: its record, SUMS and
        marker hold every product of the invocation (ens_capture.finish_run). register=False: a separate attempt
        (a C-REPEAT witness), returning its ensemble-class-repeats/1 rows."""
        task = task or names[0][:-4]
        where = self.root / task
        where.mkdir()
        written = [self.b_product(where, n, i + k, job, per_run) for k, n in enumerate(names)]
        record = {"schema": "ens-capture-run", "writer": writer, "node": node, "slurm_job": job,
                  "mode": self.mode, "definition": "135", "class": self.klass,       # RunMode.record()'s fields
                  "side_files": written, "complete": {"pass": True}}
        record.update(getattr(self, "record_changes", {}))
        record = {k: x for k, x in record.items() if x is not None}
        rec_name = f"RUN-pvl_unfold-{task}.json"
        assert FINISH_RUN(where, rec_name, record, True, list(names))
        done = where / f"RUN-pvl_unfold-{task}.done"
        if not register:
            return [{"member": n, "attempt": task, "done": f"{task}/{done.name}", "done_sha256": sha(done.read_bytes()),
                     "product_sha256": w["product_sha256"], "side_sha256": w["side_sha256"], "column_sha256": "-"}
                    for n, w in zip(names, written)]
        for k, (n, w) in enumerate(zip(names, written)):
            ref = sha(f"reference {n}".encode())
            rerun = self.rerun_result(n, ref, w["product_sha256"]) if self.mode == "reproduction" else "-"
            self.rows.append({"member": n, "reference_sha256": ref, "done": f"{task}/{done.name}",
                              "done_sha256": sha(done.read_bytes()), "product": f"{task}/{n}",
                              "product_sha256": w["product_sha256"], "side": f"{task}/{cap.SIDE_DIR}/{w['side']}",
                              "side_sha256": w["side_sha256"], "column": "-", "column_sha256": "-",
                              "attempt": task, "rejected_attempts": "-",
                              "rerun_sha256": sha((self.root / rerun).read_bytes()) if rerun != "-" else "-",
                              "rerun": rerun})
            self.roster_rows.append({"ensemble": self.klass, "set": "s", "replica_id": str(i + k),
                                     "content": "fine-grid unfold", "file_name": n, "sha256": ref, "bytes": "1",
                                     "location": "x", "verification": "v", "pin": "p", "bytes_record": "r"})
        return done

    def rerun_result(self, member, saved, remade, **changes):
        """An ensemble-rerun/1 result of ONE product, as the wrapper's rerun-check writes it, under root/reruns/."""
        doc = {"schema": v.RERUN_SCHEMA, "pass": True, "n_checked": 1, "member_set": {"missing": [], "extra": []},
               "rows": [{"product": member, "pass": True, "saved_sha256": saved, "remade_sha256": remade,
                         "a3": {}}]}
        doc.update(changes)
        (self.root / "reruns").mkdir(exist_ok=True)
        rel = f"reruns/{member[:-4]}.json"
        (self.root / rel).write_text(json.dumps(doc, indent=1) + "\n")
        return rel

    def write_inputs(self, rows=None, header=None):
        """The caller's ensemble-class-inputs/1 table: each member's input_npz_sha256 and rerun path."""
        rows = [r for r in (self.rows if rows is None else rows)]
        lines = [f"# {v.INPUTS_SCHEMA}", "\t".join(header or v.INPUTS_COLUMNS)]
        lines += [f"{r['member']}\t{r.get('input_npz_sha256', 'a' * 64)}\t{r.get('rerun', '-')}" for r in rows]
        self.inputs_table = self.d / "inputs.tsv"
        self.inputs_table.write_text("\n".join(lines) + "\n")
        return self.inputs_table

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
        if self.kind == "B":
            self.write_inputs(rows)

    def write_repeats(self, rows, header=None, final_newline=True):
        lines = [f"# {v.REPEATS_SCHEMA}", "\t".join(header or v.REPEATS_COLUMNS)]
        lines += ["\t".join(r[c] for c in v.REPEATS_COLUMNS) for r in rows]
        self.repeats = self.d / "repeats.tsv"
        self.repeats.write_text("\n".join(lines) + ("\n" if final_newline else ""))
        return self.repeats

    def run(self, klass=None, report=None, manifest_sha=None, roster_sha=None, expect_code=None, fresh=True,
            repeats=None, repeats_sha=None, inputs="table", inputs_sha=None):
        report = report or self.d / "report.json"
        if fresh and report.exists():
            report.unlink()
        argv = ["--class", klass or self.klass, "--manifest", str(self.manifest),
                "--expect-manifest-sha256", manifest_sha or sha(self.manifest.read_bytes()), "--root", str(self.root),
                "--report", str(report)]
        if repeats is not None:
            argv += ["--repeats", str(repeats), "--expect-repeats-sha256", repeats_sha or sha(Path(repeats).read_bytes())]
        if inputs == "table" and self.kind == "B":
            inputs = self.inputs_table
        if inputs not in (None, "table"):
            argv += ["--input-table", str(inputs), "--expect-input-table-sha256",
                     inputs_sha or sha(Path(inputs).read_bytes())]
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

    def test_bad_deflate_data_fails_its_member(self):
        """KNOWN_ISSUES 170: a digest-matching compressed npz whose first deflate block has the reserved type raises
        zlib.error when an array is read. It fails its member (exit 3, no traceback), as a broken ZIP does."""
        p = self.out() / "product/lat_E1_b-_j-.npz"
        with np.load(p, allow_pickle=False) as d:
            arrays = {k: d[k] for k in d.files}
        buf = io.BytesIO()
        np.savez_compressed(buf, **arrays)
        raw = bytearray(buf.getvalue())
        for info in zipfile.ZipFile(io.BytesIO(bytes(raw))).infolist():
            n, e = struct.unpack("<HH", raw[info.header_offset + 26:info.header_offset + 30])
            raw[info.header_offset + 30 + n + e] = 0x07          # BFINAL 1, BTYPE 11: "invalid block type"
        with self.assertRaises(zlib.error):
            with np.load(io.BytesIO(bytes(raw)), allow_pickle=False) as d:
                d[d.files[0]]
        self._replace(1, "product", p, bytes(raw))
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("error", rep["failed"]["lat_E1_b-_j-.npz"])

    def test_a_deeply_nested_done_marker_fails_its_member(self):
        """KNOWN_ISSUES 170: json raises RecursionError on a digest-matching marker nested past the recursion limit.
        It fails its member (exit 3, no traceback)."""
        self._replace(1, "done", self.out() / data.DONE, b"[" * 100000 + b"]" * 100000)
        self.failed("RecursionError")

    def test_a_deeply_nested_code_map_is_refused(self):
        """KNOWN_ISSUES 170: the same at the class level (--expect-code-sha256) is REFUSED, exit 2, no traceback."""
        code = self.d / "deep-code.json"
        code.write_text("[" * 100000 + "]" * 100000)
        report = self.d / "deep.json"
        err = io.StringIO()
        with mock.patch.object(v, "ROSTER", self.f.roster), \
                mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), mock.patch("sys.stderr", err):
            rc = v.main(["--class", self.klass, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                         sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--expect-code-sha256",
                         str(code), "--report", str(report)])
        self.assertEqual(rc, 2)
        self.assertIn("REFUSED: RecursionError", err.getvalue())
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
        for k in ("done", "done_sha256", "product", "product_sha256", "side", "side_sha256", "column", "column_sha256",
                  "attempt"):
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


class Manifest2(Base):
    """ensemble-class-manifest/2 (the V2-F2D pin-manifest schema rev 3, (1); DECISION-20261209c): attempt,
    rejected_attempts and rerun_sha256, and the report's per-member additions of (2)."""
    out = MemberFailures.out
    _rewrite_run = MemberFailures._rewrite_run

    def rows_with(self, i, **cells):
        rows = [dict(r) for r in self.f.rows]
        rows[i].update(cells)
        self.f.write(rows=rows)

    def test_m2_the_report_carries_attempt_record_writer_and_mode(self):
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = rep["members"]["lat_E1_b-_j-.npz"]
        listed = json.loads((self.out(1) / data.DONE).read_text())["products"]["run.json"]
        self.assertEqual((m["attempt"], m["run_record_sha256"], m["writer"], m["mode"], m["reference_free"]),
                         ("lat_E1_b-_j-", listed, "s5p_numerics", "reproduction", False))
        self.assertEqual(m["run_record_sha256"], sha((self.out(1) / "run.json").read_bytes()))
        self.assertEqual((m["rejected_attempts"], m["rerun_sha256"], m["rejected"]), ([], "-", {}))
        c = rep["C-REPEAT"]
        self.assertEqual((c["pass"], c["n_reference_free"], c["witnesses"], rep["repeats"]), (True, 0, [], []))
        self.assertIn("C-REPEAT PASS: 0 witness(es)", r.stdout)

    def test_m2_the_header_is_version_2s(self):
        lines = self.f.manifest.read_text().split("\n")
        self.f.manifest.write_text("\n".join(["# ensemble-class-manifest/1"] + lines[1:]))
        self.refused("does not start with '# ensemble-class-manifest/2'")
        self.f.write(header=list(v.MANIFEST_COLUMNS[:10]) + ["attempt", "rejected", "rerun_sha256"])
        self.refused("the manifest's header is not")

    def test_m2_the_attempt_is_the_done_markers_directory(self):
        self.rows_with(1, attempt="lat_E0_b-_j-")
        self.refused("is not the directory of done")
        self.rows_with(1, attempt="lat_E1_b-_j-/.")
        self.refused("is not a plain relative path")
        rows = [dict(r) for r in self.f.rows]
        rows[1].update(done=data.DONE)
        self.f.write(rows=rows)
        self.refused("is not inside an attempt directory")

    def test_m2_rerun_sha256_form_and_kind(self):
        self.rows_with(1, rerun_sha256="xyz")
        self.refused("rerun_sha256 is neither 64 hex nor -")
        self.rows_with(1, rerun_sha256="c" * 64)              # (A): control 9 is in the run record, never a rerun file
        self.failed("a (B) reproduction member binds its ensemble-rerun/1 result")

    def test_m2_a_run_record_without_a_known_mode_fails(self):
        self._rewrite_run(1, mode="saved")
        self.failed("the run record's mode is 'saved'")
        self._rewrite_run(1, mode=None)
        self.failed("the run record's mode is None")

    def stop_dir(self, rel, stop=True, verdict=None):
        where = self.f.root / rel
        where.mkdir(parents=True)
        if stop:
            (where / "STOP.json").write_text(json.dumps({"error": "C-BIND failed"}))
        if verdict is not None:
            (where / data.DONE).write_text(json.dumps({"schema": data.SCHEMA, "verdict": verdict, "products": {}}))
        return rel

    def test_m2_rejected_attempts_pass_when_each_is_a_rejected_directory(self):
        self.stop_dir("retry/lat_E1_a1")
        self.stop_dir("retry/lat_E1_a2", stop=False, verdict="FAIL")
        self.rows_with(1, rejected_attempts="retry/lat_E1_a1,retry/lat_E1_a2")
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = rep["members"]["lat_E1_b-_j-.npz"]
        self.assertEqual(m["rejected_attempts"], ["retry/lat_E1_a1", "retry/lat_E1_a2"])
        self.assertEqual(m["rejected"]["retry/lat_E1_a1"], {"stop": True, "markers": {}})
        self.assertEqual(m["rejected"]["retry/lat_E1_a2"], {"stop": False, "markers": {data.DONE: "FAIL"}})

    def test_m2_a_rejected_attempt_that_is_not_rejected_fails(self):
        self.stop_dir("retry/a1", stop=True, verdict="PASS")
        self.rows_with(1, rejected_attempts="retry/a1")
        self.failed("holds a PASS done marker")
        self.stop_dir("retry/a2", stop=False)
        self.rows_with(1, rejected_attempts="retry/a2")
        self.failed("holds neither STOP.json nor a non-PASS done marker")
        self.rows_with(1, rejected_attempts="retry/gone")
        self.failed("retry/gone is not a directory")
        self.stop_dir("elsewhere/a3")
        os.symlink(self.f.root / "elsewhere", self.f.root / "linked")
        self.rows_with(1, rejected_attempts="linked/a3")
        self.failed("passes through a symlink")
        (self.f.root / "retry" / "a4").mkdir()
        os.symlink(self.f.root / "elsewhere" / "a3" / "STOP.json", self.f.root / "retry" / "a4" / "STOP.json")
        self.rows_with(1, rejected_attempts="retry/a4")
        self.failed("holds neither STOP.json")                # a linked STOP.json is not a regular file
        (self.f.root / "retry" / "a5").mkdir()
        self.stop_dir("elsewhere/a6", stop=False, verdict="FAIL")
        os.symlink(self.f.root / "elsewhere" / "a6" / data.DONE, self.f.root / "retry" / "a5" / data.DONE)
        self.rows_with(1, rejected_attempts="retry/a5")
        self.failed(f"rejected attempt retry/a5: {data.DONE} is not a regular file")

    def test_m2_conflicting_attempts_are_refused(self):
        self.stop_dir("retry/a1")
        self.rows_with(1, rejected_attempts="retry/a1,retry/a1")
        self.refused("a rejected attempt is named twice")
        self.rows_with(1, rejected_attempts="lat_E1_b-_j-")
        self.refused("the accepted attempt is also rejected")
        self.rows_with(1, rejected_attempts="lat_E0_b-_j-")    # another member's accepted attempt
        self.refused("are also an accepted attempt (conflicting evidence)")
        self.rows_with(1, rejected_attempts="retry/../x")
        self.refused("is not a plain relative path")

    def test_m2_an_a_witness_is_verified_though_no_member_is_reference_free(self):
        """(A) members are all reproduction under the frozen roster, so coverage asks for none; a listed witness is
        still verified, column included."""
        w = self.f.add_member("lat_E1_b-_j-.npz", 1, node="nid00200", attempt="repeat/lat_E1", job="2000",
                              register=False)
        rep_path = self.f.write_repeats([w])
        r, rep = self.f.run(repeats=rep_path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotEqual(w["product_sha256"], self.f.rows[1]["product_sha256"])   # slurm_job differs
        self.assertEqual(rep["repeats"], [{"member": "lat_E1_b-_j-.npz", "node": "nid00100", "witness_node": "nid00200",
                                           "attempt": "repeat/lat_E1"}])
        bad = dict(w, column_sha256=self.f.rows[0]["column_sha256"])
        r, rep = self.f.run(repeats=self.f.write_repeats([bad]))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertIn("lists 0 columns", rep["C-REPEAT"]["failed"]["lat_E1_b-_j-.npz@repeat/lat_E1"])


class Repeat(Base):
    """C-REPEAT (ENSEMBLE §0.1; schema rev 3, (2)) on a reference-free (B) class."""
    kind, klass = "B", "model spread"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classver-"))
        self.f = Fixture(self.d, self.klass, 3, self.kind, mode="reference-free")

    def witness(self, i=1, node="nid00200", **kw):
        return self.f.add_b_members([f"lat_E{i}_b-_j-.npz"], i, node=node, task=f"repeat-{i}-{node}",
                                    job=kw.pop("job", "2000"), register=False, **kw)[0]

    def run_with(self, rows, **kw):
        return self.f.run(repeats=self.f.write_repeats(rows), **kw)

    def assert_repeat_fails(self, rows, needle, key="lat_E1_b-_j-.npz@repeat-1-nid00200"):
        r, rep = self.run_with(rows)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertFalse(rep["C-REPEAT"]["pass"])
        self.assertIn(needle, rep["C-REPEAT"]["failed"][key])
        return rep

    def test_without_witnesses_a_reference_free_class_fails_c_repeat(self):
        r, rep = self.f.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertTrue(all(m["reference_free"] for m in rep["members"].values()))
        self.assertEqual((rep["C-REPEAT"]["missing_nodes"], rep["C-REPEAT"]["missing_writers"]),
                         (["nid00100"], ["pvl_unfold"]))
        self.assertIn("C-REPEAT FAIL", r.stdout)

    def test_a_witness_on_another_node_covers_its_node_and_writer(self):
        r, rep = self.run_with([self.witness()])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["repeats"], [{"member": "lat_E1_b-_j-.npz", "node": "nid00100",
                                           "witness_node": "nid00200", "attempt": "repeat-1-nid00200"}])
        self.assertEqual((rep["C-REPEAT"]["missing_nodes"], rep["C-REPEAT"]["missing_writers"]), ([], []))

    def test_every_node_needs_its_witness(self):
        self.f.add_b_members(["lat_E7_b-_j-.npz"], 7, node="nid00300")
        self.f.write()
        r, rep = self.run_with([self.witness()])
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(rep["C-REPEAT"]["missing_nodes"], ["nid00300"])
        self.assertEqual(rep["C-REPEAT"]["failed"], {})

    def test_every_writer_needs_its_witness(self):
        self.f.add_b_members(["lat_E7_b-_j-.npz"], 7, writer="s5n_pseudo")
        self.f.write()
        r, rep = self.run_with([self.witness()])
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual((rep["C-REPEAT"]["missing_nodes"], rep["C-REPEAT"]["missing_writers"]), ([], ["s5n_pseudo"]))

    def test_a_witness_on_the_members_own_node_fails(self):
        self.assert_repeat_fails([self.witness(node="nid00100")], "ran on the member's own node",
                                 key="lat_E1_b-_j-.npz@repeat-1-nid00100")

    def test_a_witness_by_another_writer_fails(self):
        self.assert_repeat_fails([self.witness(writer="s5n_pseudo")], "the witness is s5n_pseudo/reference-free")

    def test_a_witness_whose_per_run_fields_differ_in_presence_fails_check_rerun(self):
        """Same identity (strip_per_run), so the side file is the member's bit for bit; check_rerun still requires
        each PER_RUN field on both sides or neither."""
        w = self.witness(per_run=False)
        self.assertEqual(w["side_sha256"], self.f.rows[1]["side_sha256"])
        self.assertIn("check_rerun fails", self.assert_repeat_fails([w], "check_rerun fails")["C-REPEAT"]["failed"][
            "lat_E1_b-_j-.npz@repeat-1-nid00200"])

    def test_a_witness_of_another_product_fails(self):
        w = self.f.add_b_members(["lat_E1_b-_j-.npz"], 9, node="nid00200", task="repeat-1-nid00200", job="2000",
                                 register=False)[0]
        self.assert_repeat_fails([w], "is not the member's bit for bit")

    def test_a_witness_at_another_digest_fails(self):
        w = dict(self.witness(), done_sha256="d" * 64)
        self.assert_repeat_fails([w], "the witness's done marker")
        w = dict(self.witness(i=2), product_sha256="e" * 64)
        self.assert_repeat_fails([w], "lists 0 products", key="lat_E2_b-_j-.npz@repeat-2-nid00200")

    def test_a_witness_of_a_failed_member_does_not_count(self):
        w = self.witness()
        rows = [dict(r) for r in self.f.rows]
        rows[1]["side_sha256"] = "f" * 64
        self.f.write(rows=rows)
        r, rep = self.run_with([dict(w, side_sha256="f" * 64)])
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(rep["C-REPEAT"]["failed"], {"lat_E1_b-_j-.npz@repeat-1-nid00200": "its member did not verify"})

    def test_a_witness_of_a_saved_reference_member_covers_no_reference_free_node(self):
        """Coverage counts witnesses of reference-free members only: a reproduction member on the same node, with a
        passing witness, leaves the node uncovered."""
        self.f.mode = "reproduction"
        self.f.add_b_members(["lat_E7_b-_j-.npz"], 7)
        w = self.witness(i=7)
        self.f.mode = "reference-free"
        self.f.write()
        r, rep = self.run_with([w])
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertEqual(rep["C-REPEAT"]["failed"], {})
        self.assertEqual(len(rep["repeats"]), 1)
        self.assertEqual(rep["C-REPEAT"]["missing_nodes"], ["nid00100"])

    def test_a_witness_of_a_member_failing_the_one_run_check_does_not_count(self):
        """C-REPEAT runs after the one-run check: member 1's row names member 0's run, so both fail, and a witness of
        member 0 then has no verified member."""
        w = self.witness(i=0)
        rows = [dict(r) for r in self.f.rows]
        for k in ("done", "done_sha256", "product", "product_sha256", "side", "side_sha256", "attempt"):
            rows[1][k] = rows[0][k]
        self.f.write(rows=rows)
        r, rep = self.run_with([w])
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("lat_E0_b-_j-.npz", rep["failed"])
        self.assertEqual(rep["C-REPEAT"]["failed"], {"lat_E0_b-_j-.npz@repeat-0-nid00200": "its member did not verify"})

    def test_an_attempt_shared_by_two_invocations_is_refused(self):
        """One invocation per --out: a second finish_run in member 1's directory (a retry beside the accepted run)
        refuses the class; so does a rejected attempt or a witness holding two markers."""
        where = self.f.root / "lat_E1_b-_j-"
        retry = {"schema": "ens-capture-run", "writer": "pvl_unfold", "node": "nid00100", "slurm_job": "1001",
                 "mode": "reference-free", "side_files": [], "complete": {"pass": False}}
        FINISH_RUN(where, "RUN-pvl_unfold-retry.json", retry, False, [])
        self.refused("attempt lat_E1_b-_j- holds 2 done markers")
        (where / "RUN-pvl_unfold-retry.done").unlink()
        (self.f.root / "rej" / "a").mkdir(parents=True)
        for name in ("x.done", "y.done"):
            (self.f.root / "rej" / "a" / name).write_text(json.dumps({"verdict": "FAIL"}))
        rows = [dict(r) for r in self.f.rows]
        rows[1]["rejected_attempts"] = "rej/a"
        self.f.write(rows=rows)
        self.refused("attempt rej/a holds 2 done markers")
        self.f.write()
        w = self.witness()
        (self.f.root / w["attempt"] / "z.done").write_text(json.dumps({"verdict": "FAIL"}))
        r, rep = self.run_with([w])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(f"attempt {w['attempt']} holds 2 done markers", r.stderr)

    def test_a_b_reproduction_member_needs_its_rerun_result(self):
        (self.d / "x").mkdir()
        f = Fixture(self.d / "x", self.klass, 2, "B")                  # the reproduction mode
        self.assertTrue(all(len(r["rerun_sha256"]) == 64 for r in f.rows))
        r, rep = f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["C-REPEAT"]["n_reference_free"], 0)
        rows = [dict(row) for row in f.rows]
        rows[1]["rerun_sha256"] = "-"
        f.write(rows=rows)
        r, rep = f.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("a (B) reproduction member binds", rep["failed"]["lat_E1_b-_j-.npz"])
        rows = [dict(row) for row in self.f.rows]          # and a reference-free member names none
        rows[1]["rerun_sha256"] = "c" * 64
        self.f.write(rows=rows)
        r, rep = self.run_with([self.witness()])
        self.assertIn("any other member has none", rep["failed"]["lat_E1_b-_j-.npz"])

    def test_the_repeats_table_form(self):
        w = self.witness()
        self.f.write_repeats([w])
        r, rep = self.f.run(repeats=self.f.repeats, repeats_sha="0" * 64)
        self.assertEqual(r.returncode, 2)
        self.assertIn("the repeats table", r.stderr)
        cases = [
            ([dict(w, member="nope.npz")], {}, "is not a manifest member"),
            ([dict(w, attempt="lat_E0_b-_j-", done="lat_E0_b-_j-/" + w["done"].split("/")[1])], {},
             "is a manifest row's own attempt"),
            ([dict(w, attempt="elsewhere")], {}, "is not the directory of done"),
            ([w, w], {}, "is listed twice"),
            ([dict(w, product_sha256="x")], {}, "product_sha256 is not 64 hex"),
            ([dict(w, column_sha256="a" * 64)], {}, "column_sha256 is 64 hex for an (A) class and - for a (B)"),
            ([w], {"header": list(v.REPEATS_COLUMNS[:-1]) + ["col"]}, "the repeats table's header is not"),
            ([w], {"final_newline": False}, "is not LF-terminated"),
        ]
        for rows, kw, needle in cases:
            with self.subTest(needle=needle):
                r, rep = self.f.run(repeats=self.f.write_repeats(rows, **kw))
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(needle, r.stderr)
                self.assertIsNone(rep)

    def test_repeats_and_its_pin_go_together(self):
        self.f.write_repeats([self.witness()])
        argv = ["--class", self.klass, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(self.d / "x.json"),
                "--repeats", str(self.f.repeats)]
        with mock.patch.object(v, "ROSTER", self.f.roster), \
                mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())):
            with self.assertRaisesRegex(v.Refused, "go together"):
                v.verify(v.parse(argv))
            with self.assertRaisesRegex(v.Refused, "go together"):
                v.verify(v.parse(argv[:-2] + ["--expect-repeats-sha256", "a" * 64]))


class CloseFails:
    """A real exclusive handle whose close fails after a complete write (KNOWN_ISSUES 159)."""

    def __init__(self, fh, closed):
        self.fh, self.closed = fh, closed

    def __enter__(self):
        return self

    def write(self, text):
        return self.fh.write(text)

    def flush(self):
        return self.fh.flush()

    def fileno(self):
        return self.fh.fileno()

    def __exit__(self, *exc):
        self.fh.close()
        self.closed.append(1)
        raise OSError("close failed")


def close_fails(closed):
    """An ``open`` for a verifier module's globals: only an exclusive ("x") open is wrapped."""
    def opener(path, mode="r", *a, **kw):
        fh = io.open(path, mode, *a, **kw)
        return CloseFails(fh, closed) if "x" in mode else fh
    return opener


def guard_probe(case, module, call):
    """Run ``<module>.<call>`` over a write, an existing report and a failed write under verify_guard's own audit hook
    (the guard as COMMITTED at this checkout's HEAD, its OUT_ROOT on a temporary out directory). set new's and the 139
    classes' verdicts run in process under that hook, which refuses os.link, descriptor paths and process launch
    outright: a writer it blocks makes every guarded verdict exit 4 (FixFree read 1's first fix; KNOWN_ISSUES 159)."""
    top = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip()
    rel = HERE.resolve().relative_to(Path(top).resolve()).parent / "verify-arrays-20261211" / "verify_guard.py"
    guard = subprocess.run(["git", "-C", top, "show", f"HEAD:{rel.as_posix()}"], capture_output=True, check=True).stdout
    case.assertIn(b'"os.link"', guard)                          # the hook this probe runs does refuse links
    d = Path(tempfile.mkdtemp(prefix="guard-"))
    try:
        gdir, out = d / "guard", d / "vdir" / "out"
        gdir.mkdir()
        out.mkdir(parents=True)
        (gdir / "verify_guard.py").write_bytes(guard)
        probe = (
            "import json, os, sys; from pathlib import Path\n"
            f"sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[4]); import {module} as m\n"
            "sys.path.insert(0, sys.argv[2]); import verify_guard as g\n"
            "out = Path(os.path.realpath(sys.argv[3])); g.OUT_ROOT.append(str(out)); sys.addaudithook(g.hook)\n"
            f"w = m.{call}\n"
            "res = {}\n"
            "w(out / 'a.json', '{}\\n')\n"
            "try:\n    w(out / 'a.json', 'other')\nexcept FileExistsError:\n    res['exists'] = 'refused'\n"
            "try:\n    w(out / 'b.json', '\\ud800')\nexcept UnicodeEncodeError:\n    res['bad'] = 'refused'\n"
            "res['blocked'] = list(g.BLOCKED); res['files'] = sorted(os.listdir(out))\n"
            "res['a'] = (out / 'a.json').read_text(); print(json.dumps(res))\n")
        p = subprocess.run([sys.executable, "-I", "-B", "-c", probe, str(HERE), str(gdir), str(out),
                            str(REPO / "nd-unfolding/ensemble")], capture_output=True, text=True, timeout=120)
        case.assertEqual(p.returncode, 0, p.stderr)
        case.assertEqual(json.loads(p.stdout),
                         {"exists": "refused", "bad": "refused", "blocked": [], "files": ["a.json"], "a": "{}\n"})
    finally:
        shutil.rmtree(d)


class ReportWriter(Base):
    """KNOWN_ISSUES 159: no report is left after REFUSED, the close included, and an existing report is never
    replaced; verify_guard admits the writer."""

    def main(self, *patches):
        self.out_dir = self.d / "reports"
        self.out_dir.mkdir()
        self.report = self.out_dir / "report.json"
        argv = ["--class", self.klass, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(self.report)]
        with mock.patch.object(v, "ROSTER", self.f.roster), \
                mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            for pt in patches:
                pt.start()
            try:
                return v.main(argv)
            finally:
                for pt in patches:
                    pt.stop()

    def test_in_process_main_passes(self):
        self.assertEqual(self.main(), 0)
        self.assertEqual(json.loads(self.report.read_text())["C-COMPLETE"]["n_verified"], 3)
        self.assertEqual(sorted(q.name for q in self.out_dir.iterdir()), ["report.json"])

    def test_a_close_failure_leaves_no_report(self):
        closed = []
        self.assertEqual(self.main(mock.patch.object(v, "open", close_fails(closed), create=True)), 2)
        self.assertEqual(closed, [1])                                # the report's close was reached and failed
        self.assertEqual(list(self.out_dir.iterdir()), [])

    def test_an_fsync_failure_leaves_no_report(self):
        seen = []

        def fsync(fd):
            seen.append(fd)
            raise OSError("fsync failed")
        self.assertEqual(self.main(mock.patch.object(v.os, "fsync", fsync)), 2)
        self.assertEqual(len(seen), 1)
        self.assertEqual(list(self.out_dir.iterdir()), [])

    def test_a_report_appearing_after_the_check_is_never_replaced(self):
        real = v.verify

        def verify(a):
            out = real(a)
            self.report.write_text("other")
            return out
        self.assertEqual(self.main(mock.patch.object(v, "verify", verify)), 2)
        self.assertEqual(self.report.read_text(), "other")

    def test_the_writer_passes_verify_guards_audit_hook(self):
        guard_probe(self, "ensemble_class_verify", "publish_report")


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


F0 = "closure and coverage (F0, 8,545)"


class ReleaseBBindings(unittest.TestCase):
    """DIR-RULING-RELEASE-B-GAP-1218: the release verifier's (B) branch binds (a) the record's definition 135 and class
    and the side meta's definition, (b) the side meta's input_npz_sha256 to the caller-pinned input table, and (c) a
    reproduction member's ensemble-rerun/1 result at rerun_sha256. eav139's plant (test_release_b_gap.py) passed
    before; each field below is planted alone."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classverRB-"))

    def tearDown(self):
        shutil.rmtree(self.d)

    def fixture(self, mode="reproduction", **kw):
        d = Path(tempfile.mkdtemp(dir=self.d))
        return Fixture(d, F0, 2, "B", mode, **kw)

    def assert_member_fails(self, f, needle, repeats=None):
        r, rep = f.run(repeats=repeats)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        self.assertTrue(rep["failed"], rep)
        for why in rep["failed"].values():
            self.assertIn(needle, why)

    def assert_refused(self, f, needle, **kw):
        r, rep = f.run(**kw)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)
        self.assertIsNone(rep)

    def test_genuine_b_classes_pass(self):
        f = self.fixture()
        r, rep = f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["input_table"]["rows"], 2)
        f = self.fixture("reference-free")
        reps = f.write_repeats(f.add_member(f.rows[0]["member"], 0, node="nid00200", attempt="w0", register=False))
        r, rep = f.run(repeats=reps)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(rep["C-REPEAT"]["pass"])

    def test_a_record_not_135_or_of_another_class_fails(self):
        for change in ({"definition": "139"}, {"definition": None}, {"class": "model spread"}, {"class": None}):
            with self.subTest(change=change):
                self.assert_member_fails(self.fixture(record_changes=change), "is definition")

    def test_a_side_meta_not_the_records_definition_fails(self):
        for change in ({"definition": "139"}, {"definition": None}):
            with self.subTest(change=change):
                self.assert_member_fails(self.fixture(side_changes=change), "the side file's definition")

    def test_a_side_input_digest_not_the_tables_fails(self):
        self.assert_member_fails(self.fixture(side_changes={"input_npz_sha256": "f" * 64}), "input_npz_sha256")
        self.assert_member_fails(self.fixture(side_changes={"input_npz_sha256": None}), "input_npz_sha256")
        f = self.fixture()
        f.write_inputs([dict(r, input_npz_sha256="e" * 64) for r in f.rows])
        self.assert_member_fails(f, "is not the input table's")

    def rerun_plant(self, member_changes=None, **changes):
        f = self.fixture()
        rows = [dict(r) for r in f.rows]
        for r in rows:
            row = {"product": r["member"], "pass": True, "saved_sha256": r["reference_sha256"],
                   "remade_sha256": r["product_sha256"], "a3": {}}
            row.update(member_changes or {})
            rel = f.rerun_result(r["member"], r["reference_sha256"], r["product_sha256"],
                                 **dict({"rows": [row]}, **changes))
            r["rerun_sha256"] = sha((f.root / rel).read_bytes())
        f.write(rows=rows)
        return f

    def test_the_genuine_rerun_plant_passes(self):
        r, rep = self.rerun_plant().run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_ll5d_route_checkers_schemas_pass(self):
        """The real LL5D set-rerun results are ensemble-fixval/1 and ensemble-cbind/1 (ens-build, 2026-12-18; the
        committed fetch ll5d-launch-run-20261217 holds 4 of each and no ensemble-rerun/1)."""
        self.assertEqual(v.RERUN_SCHEMAS, ("ensemble-rerun/1", "ensemble-fixval/1", "ensemble-cbind/1"))
        for schema in v.RERUN_SCHEMAS[1:]:
            with self.subTest(schema=schema):
                r, rep = self.rerun_plant(schema=schema).run()
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_rerun_result_that_does_not_bind_the_member_fails(self):
        cases = [({}, {"schema": "ensemble-rerun/0"}, "passing ensemble-rerun/1"),
                 ({}, {"schema": "ensemble-fixval/2"}, "passing ensemble-rerun/1"),
                 ({}, {"schema": None}, "passing ensemble-rerun/1"),
                 ({}, {"pass": False}, "passing ensemble-rerun/1"),
                 ({}, {"n_checked": 2}, "passing ensemble-rerun/1"),
                 ({}, {"member_set": {"missing": ["x"], "extra": []}}, "passing ensemble-rerun/1"),
                 ({}, {"member_set": {"missing": [], "extra": ["x"]}}, "passing ensemble-rerun/1"),
                 ({"product": "other.npz"}, {}, "the rerun result's row"),
                 ({"pass": False}, {}, "the rerun result's row"),
                 ({"saved_sha256": "1" * 64}, {}, "the rerun result's row"),
                 ({"remade_sha256": "2" * 64}, {}, "the rerun result's row")]
        for member_changes, changes, needle in cases:
            with self.subTest(member=member_changes, doc=changes):
                self.assert_member_fails(self.rerun_plant(member_changes, **changes), needle)
        with self.subTest("two rows"):
            f = self.fixture()
            rows = [dict(r) for r in f.rows]
            for r in rows:
                one = {"product": r["member"], "pass": True, "saved_sha256": r["reference_sha256"],
                       "remade_sha256": r["product_sha256"], "a3": {}}
                rel = f.rerun_result(r["member"], "", "", rows=[one, dict(one)])
                r["rerun_sha256"] = sha((f.root / rel).read_bytes())
            f.write(rows=rows)
            self.assert_member_fails(f, "passing ensemble-rerun/1")

    def test_a_rerun_result_at_another_digest_or_unnamed_fails(self):
        f = self.fixture()
        rows = [dict(r, rerun_sha256="c" * 64) for r in f.rows]
        f.write(rows=rows)
        self.assert_member_fails(f, "rerun result")
        f = self.fixture()
        f.write_inputs([dict(r, rerun="-") for r in f.rows])
        self.assert_member_fails(f, "names no rerun result")

    def test_a_witness_record_not_135_fails_the_witness(self):
        f = self.fixture("reference-free")
        f.record_changes = {"definition": "139"}
        reps = f.write_repeats(f.add_member(f.rows[0]["member"], 0, node="nid00200", attempt="w0", register=False))
        r, rep = f.run(repeats=reps)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertFalse(rep["C-REPEAT"]["pass"])
        self.assertIn("is definition '139'", " ".join(rep["C-REPEAT"]["failed"].values()))

    def test_the_input_table_is_required_pinned_and_well_formed(self):
        f = self.fixture()
        self.assert_refused(f, "needs --input-table", inputs=None)
        self.assert_refused(f, "the input table", inputs_sha="0" * 64)
        good = f.inputs_table.read_text()
        lines = good.split("\n")
        bad = {"schema": "\n".join(["# ensemble-class-inputs/0"] + lines[1:]),
               "header": "\n".join(lines[:1] + ["member\tinput\trerun"] + lines[2:]),
               "no final newline": good[:-1],
               "cells": "\n".join(lines[:2] + [lines[2] + "\tx"] + lines[3:]),
               "twice": "\n".join(lines[:3] + [lines[2]] + lines[3:]),
               "hex": "\n".join(lines[:2] + [lines[2].replace("a" * 64, "A" * 64)] + lines[3:]),
               "missing member": "\n".join(lines[:3] + lines[4:]),
               "extra member": "\n".join(lines[:-1] + [f"x.npz\t{'a' * 64}\t-", ""]),
               "dotted rerun": "\n".join(lines[:2] + [lines[2].rsplit("\t", 1)[0] + "\t../x.json"] + lines[3:])}
        needles = {"schema": "ensemble-class-inputs/1", "header": "header", "no final newline": "newline",
                   "cells": "cells", "twice": "listed twice", "hex": "64 hex", "missing member": "missing",
                   "extra member": "extra", "dotted rerun": "is not a plain relative path"}
        for what, text in bad.items():
            with self.subTest(what):
                p = f.d / f"bad-{what.replace(' ', '-')}.tsv"
                p.write_text(text)
                self.assert_refused(f, needles[what], inputs=p)

    def test_read1_major_a_carriage_return_anywhere_in_the_table_is_refused(self):
        """Read 1 (b07ffa70) MAJOR: a CRLF table, or one CRLF data row, must be refused, never parsed. A reference-free
        row ending "-\\r" passed with its rerun field malformed; a reproduction row's rerun path kept its "\\r"."""
        for mode in ("reproduction", "reference-free"):
            f = self.fixture(mode)
            reps = None
            if mode == "reference-free":
                reps = f.write_repeats(f.add_member(f.rows[0]["member"], 0, node="nid00200", attempt="w0",
                                                    register=False))
            r, rep = f.run(repeats=reps)                                  # the LF table passes
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            good = f.inputs_table.read_text()
            lines = good.split("\n")
            for what, text in (("CRLF throughout", good.replace("\n", "\r\n")),
                               ("one CRLF data row", "\n".join(lines[:2] + [lines[2] + "\r"] + lines[3:]))):
                with self.subTest(mode=mode, what=what):
                    p = f.d / "crlf.tsv"
                    p.write_bytes(text.encode())
                    self.assert_refused(f, "carriage return", inputs=p, repeats=reps)

    def test_read1_minor_a_bool_count_or_an_int_row_pass_fails(self):
        """Read 1 (b07ffa70) MINOR: True == 1 in Python, so n_checked true and a row pass of 1 passed (c)."""
        self.assert_member_fails(self.rerun_plant(n_checked=True), "passing ensemble-rerun/1")
        self.assert_member_fails(self.rerun_plant({"pass": 1}), "the rerun result's row")

    def test_read1_minor_rerun_containers_of_the_wrong_type_fail(self):
        f = self.fixture()
        rows = [dict(r) for r in f.rows]
        for what, doc_rows in (("rows a dict", {"0": {}}), ("a row not an object", [None])):
            with self.subTest(what):
                for r in rows:
                    rel = f.rerun_result(r["member"], r["reference_sha256"], r["product_sha256"], rows=doc_rows)
                    r["rerun_sha256"] = sha((f.root / rel).read_bytes())
                f.write(rows=rows)
                self.assert_member_fails(f, "passing ensemble-rerun/1")

    def test_ens_build_the_ll5d_rerun_modes_pass_and_run_c(self):
        """ens-build (2026-12-18, at 50c996c5): the LL5D writers' records say mode "fix-validation"
        (ens_ll5d_fix.FixValidationMode.record, fixval_core.MODE) or "cbind-code-delta" (ens_ll5d_cbind.MODE), never
        "reproduction". A genuine member of either mode must pass, and (c) must run on it: a wrong saved_sha256 fails."""
        for mode in ("fix-validation", "cbind-code-delta"):
            with self.subTest(mode=mode, what="genuine"):
                f = self.rerun_plant_with(mode)
                r, rep = f.run()
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(all(m["mode"] == mode for m in rep["members"].values()), rep["members"])
            with self.subTest(mode=mode, what="(c) runs"):
                self.assert_member_fails(self.rerun_plant_with(mode, {"saved_sha256": "1" * 64}), "the rerun result's row")
            with self.subTest(mode=mode, what="no rerun path"):
                f = self.rerun_plant_with(mode)
                f.write_inputs([dict(r, rerun="-") for r in f.rows])
                self.assert_member_fails(f, "names no rerun result")

    def test_ens_build_another_mode_fails_and_a_stays_closed(self):
        f = self.fixture(record_changes={"mode": "fix-validation-2"})
        self.assert_member_fails(f, "the run record's mode is 'fix-validation-2'")
        d = Path(tempfile.mkdtemp(dir=self.d))
        a = Fixture(d, record_changes={"mode": "fix-validation"})                   # (A) keeps its two modes
        r, rep = a.run()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)

    def rerun_plant_with(self, mode, member_changes=None):
        f = self.fixture(record_changes={"mode": mode})
        rows = [dict(r) for r in f.rows]
        for r in rows:
            row = {"product": r["member"], "pass": True, "saved_sha256": r["reference_sha256"],
                   "remade_sha256": r["product_sha256"], "a3": {}}
            row.update(member_changes or {})
            rel = f.rerun_result(r["member"], r["reference_sha256"], r["product_sha256"], rows=[row])
            r["rerun_sha256"] = sha((f.root / rel).read_bytes())
        f.write(rows=rows)
        return f

    def test_an_a_class_takes_no_input_table(self):
        d = Path(tempfile.mkdtemp(dir=self.d))
        f = Fixture(d)
        p = f.write_inputs()
        self.assert_refused(f, "--input-table is for a (B) class", inputs=p)
        r, rep = f.run()                                            # and without it, unchanged
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("input_table", rep)


if __name__ == "__main__":
    unittest.main()
