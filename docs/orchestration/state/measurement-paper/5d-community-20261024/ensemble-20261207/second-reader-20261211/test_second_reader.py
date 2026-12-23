"""Tests for second_reader.py. The fixtures are built with the WRITER's code (ensemble_common.union_histogram,
s5e_trace.flat_index), and the reader's results are compared with the writers' and graders' own functions
(s1_assemble's U16, ensemble_common.project_pt_pz). The reader itself imports none of them (test_imports).

Run: python3 -I -B test_second_reader.py (from any directory)."""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
# The mutation harness runs a copy of this file elsewhere and names the repo.
REPO = Path(os.environ.get("SECOND_READER_REPO", HERE.parents[6]))
sys.path[:0] = [str(HERE), str(REPO / "nd-unfolding"), str(REPO / "nd-unfolding" / "ensemble")]

import ensemble_common as ec  # noqa: E402
import s1_assemble as sa  # noqa: E402
import s5e_trace  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402
import second_reader as r  # noqa: E402

DEFINITION = REPO / "nd-unfolding" / "pv-ladder" / "readouts" / "h2_definition.json"
FINE = [np.asarray(s1.FINE[a], float) for a in s1.AXES]
UNION = ec.union_edges(FINE)


def meta_array(meta: dict) -> np.ndarray:
    return np.array(json.dumps(meta, sort_keys=True))


def rows(n=40_000, seed=7):
    """Rows spread over the grid, plus rows exactly on interior and last edges."""
    rng = np.random.default_rng(seed)
    cols = []
    for e in UNION:
        lo, hi = e[0], min(e[-1], 3 * e[-2] if e[-1] > 10 * e[-2] else e[-1])
        cols.append(rng.uniform(lo, hi, n))
    x = np.stack(cols, axis=1)
    edge_rows = []
    for k, e in enumerate(UNION):
        for v in (e[1], e[2], e[-1], e[0]):
            row = x[k * 4 + len(edge_rows) % 4].copy()
            row[k] = v
            edge_rows.append(row)
    for v in (0.075, 0.325, 0.475, 0.07, 0.33, 0.47, 4.5):
        row = x[100].copy()
        row[0] = v
        edge_rows.append(row)
    x = np.vstack([x, np.asarray(edge_rows)])
    w = rng.uniform(0.2, 3.0, x.shape[0])
    return x.astype(np.float32), w.astype(np.float32)


class Member:
    """One member's four files, written as the data writer writes them."""

    def __init__(self, root: Path, n=40_000, seed=7, xtrue=False, xseed=None, table_meta=None, dtype="float32"):
        self.root = root
        coords, w = rows(n, seed)
        if dtype == "float64":      # weights a float32 cast would change (the writer's --dtype float64)
            w = np.random.default_rng(seed + 2).uniform(0.2, 3.0, coords.shape[0])
        self.coords, self.w = coords, w
        c64 = coords.astype(np.float64)
        fi = s5e_trace.flat_index(c64, FINE)
        self.fine_index = fi
        rng = np.random.default_rng(seed + 1 if xseed is None else xseed)
        S = np.bincount(fi[fi >= 0], weights=w[fi >= 0].astype(float), minlength=int(np.prod([len(e) - 1 for e in FINE])))
        xs = np.where(S > 0, rng.uniform(0.5, 2.0, S.size), 0.0)
        self.xsec_flat = xs
        H, ue = ec.union_histogram(c64, w.astype(np.float64), fi, xs, FINE, s5e_trace.flat_index)
        self.union = H
        self.paths = {k: root / f"{k}.npz" for k in ("table", "column", "side", "product")}
        entry = np.arange(coords.shape[0], dtype=np.uint32) * 3
        table = {"entry": entry, **{f"truth_{a}": coords[:, k] for k, a in enumerate(r.AXES)},
                 "fine_index": fi.astype(np.int64), "reco_partner": np.zeros(entry.size, bool),
                 "w_prior": np.ones(entry.size, np.float32)}
        own = {"n_rows": int(entry.size), "entry_sha256": ec.entry_sha256(entry), "edges_sha256": ec.edges_sha256(FINE)}
        self.table_meta = {**own, **({"definition": "135", "input_npz_sha256": "a" * 64} if table_meta is None
                                     else table_meta)}
        np.savez(self.paths["table"], meta=meta_array(self.table_meta), **table)
        ident = None     # set by write() from the product, as the writer does
        self.column_meta = {"schema": ec.SCHEMA_COLUMN, "n_rows": int(entry.size), "dtype": dtype,
                            "entry_sha256": ec.entry_sha256(entry), "table_sha256": ec.sha256_file(self.paths["table"]),
                            "definition": "135", "input_npz_sha256": "a" * 64, "product_identity_sha256": ident}
        self.column_w = w
        self.side_meta = {"schema": ec.SCHEMA_UNION, "product_identity_sha256": ident,
                          **{k: self.table_meta[k] for k in ("definition", "input_npz_sha256") if k in self.table_meta},
                          "fine_edges_sha256": ec.edges_sha256(FINE), "union_edges_sha256": ec.edges_sha256(ue)}
        self.side_arrays = {"union_xsec": H, **{f"union_edges_{i}": e for i, e in enumerate(ue)}}
        self.product = {"xsec_flat": xs, "shape": np.asarray([len(e) - 1 for e in FINE]),
                        "meta": meta_array({"definition": "135", "slurm_job": 1, "refinement": {"seconds": 2.5, "n": 3}})}
        self.keep_identity = False
        if xtrue:
            xt = np.where(S > 0, rng.uniform(0.5, 2.0, S.size), 0.0)
            Ht, _ = ec.union_histogram(c64, np.ones(w.size), fi, xt, FINE, s5e_trace.flat_index)
            self.product["xtrue_flat"] = xt
            self.side_arrays["union_xtrue"] = Ht
        self.write()

    def write(self):
        """Write the files. The product identity in the side file and the column is the product's, recomputed by the
        writer's own function, unless keep_identity (a stale link, for the C-LINK tests)."""
        if not self.keep_identity:
            ident = ec.product_identity_sha256(self.product)
            self.side_meta["product_identity_sha256"] = ident
            self.column_meta["product_identity_sha256"] = ident
        self.side_meta["table_sha256"] = self.column_meta["table_sha256"]
        for k in ("column", "side", "product"):
            self.paths[k].unlink(missing_ok=True)
        np.savez(self.paths["column"], w=self.column_w, meta=meta_array(self.column_meta))
        np.savez(self.paths["side"], meta=meta_array(self.side_meta), **self.side_arrays)
        np.savez(self.paths["product"], **self.product)

    def read(self, with_rows=True, tables=None):
        p = self.paths
        if tables is None:
            tables = {ec.sha256_file(p["table"]): p["table"]}
        return r.read_member(p["side"], p["product"], DEFINITION, p["column"] if with_rows else None,
                             tables if with_rows else None)

    def attest(self, root: Path, tag="RUN", entry=None, record=None, done=None, extra_entries=()):
        """A (B) writer's done marker and run record (ens_capture.finish_run's shape) naming this member; returns the
        done marker's path relative to root and its sha256. entry/record/done update the defaults."""
        side_sha, product_sha = ec.sha256_file(self.paths["side"]), ec.sha256_file(self.paths["product"])
        controls = {"result_union_b": {"max_rel": 7e-15, "pass": True, "rtol": 1e-12}}
        if "union_xtrue" in self.side_arrays:
            controls["truth_union_b"] = {"max_rel": 5e-15, "pass": True, "rtol": 1e-12}
        e = {"product": "p.npz", "product_sha256": product_sha, "side": "s.union.npz", "side_sha256": side_sha,
             "product_identity_sha256": ec.product_identity_sha256(self.product), "controls": controls}
        e.update(entry or {})
        rec = {"schema": "ensemble-run/1", "verdict": "PASS", "side_files": [e, *extra_entries]}
        rec.update(record or {})
        rr = f"ensemble-union/{tag}.json"
        (self.root / "ensemble-union").mkdir(exist_ok=True)
        (self.root / rr).unlink(missing_ok=True)
        (self.root / rr).write_text(json.dumps(rec) if not isinstance(rec.get("raw"), str) else rec["raw"])
        d = {"schema": "ensemble-capture/1", "verdict": "PASS", "run_record": rr,
             "products": {rr: ec.sha256_file(self.root / rr)}}
        d.update(done or {})
        path = self.root / f"{tag}.done"
        path.unlink(missing_ok=True)
        path.write_text(json.dumps(d))
        return str(path.relative_to(root)), ec.sha256_file(path)

    def manifest_row(self, name, root: Path, column=True, done=("x/done", "f" * 64)):
        rel = {k: str(v.relative_to(root)) for k, v in self.paths.items()}
        sha = {k: ec.sha256_file(v) for k, v in self.paths.items()}
        cells = [name, "e" * 64, done[0], done[1], rel["product"], sha["product"], rel["side"], sha["side"],
                 rel["column"] if column else "-", sha["column"] if column else "-", "x", "-", "-"]
        return "\t".join(cells)


def write_manifest(path: Path, lines) -> str:
    path.write_text("# ensemble-class-manifest/2\n" + "\t".join(r.MANIFEST_COLUMNS) + "\n"
                    + "".join(x + "\n" for x in lines))
    return ec.sha256_file(path)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.m = Member(Path(cls.tmp.name))
        cls.good = cls.m.read()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def fresh(self, **kw):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return Member(Path(d.name), **kw)


class Independence(unittest.TestCase):
    def test_imports(self):
        tree = ast.parse(Path(r.__file__).read_text())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        self.assertEqual({"__future__", "argparse", "hashlib", "io", "json", "sys", "pathlib", "numpy"}, names)

    def test_no_dynamic_import(self):
        text = Path(r.__file__).read_text()
        for word in ("importlib", "__import__", "exec(", "eval(", "sys.path"):
            self.assertNotIn(word, text)

    def test_its_grids_are_the_declared_ones(self):
        self.assertEqual(tuple(ec.UNION_PT), r.UNION_PT)
        self.assertEqual(tuple(ec.OUR_PT), r.OUR_PT)
        self.assertEqual(tuple(ec.PUB_PT), r.PUB_PT)
        self.assertEqual(tuple(tuple(s1.FINE[a]) for a in s1.AXES[1:]), r.FINE_REST)
        self.assertEqual(tuple(ec.PER_RUN), r.PER_RUN)
        self.assertEqual(tuple(ec.DEFINITIONS), r.DEFINITIONS)
        self.assertEqual(sa.DEFINITION_SHA256, r.DEFINITION_SHA256)


class Binning(unittest.TestCase):
    def test_it_bins_as_histogramdd_on_both_grids(self):
        x, _ = rows()
        x = x.astype(np.float64)
        for edges in (FINE, UNION):
            mine = r.flat_bins(x, edges)
            shape = tuple(len(e) - 1 for e in edges)
            ref, _ = np.histogramdd(x, bins=edges)
            self.assertTrue(np.array_equal(np.bincount(mine[mine >= 0], minlength=int(np.prod(shape))),
                                           ref.ravel().astype(int)))

    def test_it_equals_the_writers_fine_index(self):
        x, _ = rows()
        x = x.astype(np.float64)
        for edges in (FINE, UNION):
            self.assertTrue(np.array_equal(r.flat_bins(x, edges), s5e_trace.flat_index(x, edges)))

    def test_the_last_edge_is_inside_and_beyond_it_is_outside(self):
        e = np.array([0.0, 1.0, 2.0])
        self.assertEqual([0, 1, 1, 1, -1, -1], r.bin_axis(np.array([0.0, 1.0, 1.5, 2.0, 2.0001, -0.1]), e).tolist())

    def test_its_reporting_map_is_s1_assembles(self):
        self.assertTrue(np.array_equal(r.reporting_map(DEFINITION, FINE), sa.fine_map(DEFINITION)))

    def test_a_moved_box_is_refused_by_the_map_digest(self):
        d = json.loads(DEFINITION.read_text())
        d["reporting_cells"][0]["box"]["pz"] = [1.5, 4.0]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "h2.json"
            p.write_text(json.dumps(d))
            saved = r.DEFINITION_SHA256
            r.DEFINITION_SHA256 = ec.sha256_file(p)
            try:
                with self.assertRaisesRegex(r.Refused, "fine_map_sha256_int32le"):
                    r.reporting_map(p, FINE)
            finally:
                r.DEFINITION_SHA256 = saved

    def test_compare_holds_at_the_bound_and_not_past_it(self):
        self.assertTrue(r.compare([1.0, 0.0], [1.0 + 5e-13, 0.0])["pass"])
        self.assertFalse(r.compare([1.0], [1.0 + 2e-12])["pass"])
        # read 1's case: |x/ref - 1| = 1.00009e-12 against the reference (the writer's form) fails
        self.assertFalse(r.compare([1.7250747783726372], [1.7250747783709122])["pass"])
        self.assertFalse(r.compare([1e-300, 1.0], [0.0, 1.0])["pass"])
        self.assertTrue(r.compare([0.0, 1.0], [0.0, 1.0])["pass"])
        self.assertFalse(r.compare([np.nan], [np.nan])["pass"])
        self.assertFalse(r.compare([1.0, 2.0], [1.0])["pass"])

    def test_a_changed_definition_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "h2.json"
            p.write_bytes(DEFINITION.read_bytes() + b" ")
            with self.assertRaisesRegex(r.Refused, "H2 definition"):
                r.reporting_map(p, FINE)


class Faithful(Base):
    def test_a_faithful_member_passes(self):
        self.assertTrue(self.good["pass"], {k: v for k, v in self.good["checks"].items() if not v["pass"]})
        self.assertEqual({"C-LINK side", "FINE-CELLS side vs product", "IDENTITY column", "FINE-INDEX",
                          "UNION-ROWS rows vs side", "CELLS-16 side vs product",
                          "CELLS-16 rows vs product", "PUBLISHED-2D rows vs side", "PUBLISHED-5D rows vs side"},
                         set(self.good["checks"]))

    def test_its_16_cells_are_s1_assembles(self):
        U = sa.functional_matrix(sa.fine_map(DEFINITION))
        ref = U @ self.m.xsec_flat
        for key in ("product", "side", "rows"):
            got = np.asarray(self.good["cells16"][key])
            self.assertLessEqual(float(np.max(np.abs(got - ref) / np.abs(ref))), 1e-12, key)

    def test_its_projection_is_the_writers(self):
        ref = ec.project_pt_pz(self.m.union, UNION, ec.PUB_PT)
        for key in ("side", "rows"):
            got = np.asarray(self.good["published_2d"][key])
            nz = ref != 0
            self.assertLessEqual(float(np.max(np.abs(got - ref)[nz] / np.abs(ref)[nz])), 1e-12, key)
            self.assertTrue(np.array_equal(got == 0, ref == 0))

    def test_the_5d_grid_integrates_to_the_2d_projection(self):
        pub = [np.asarray(ec.PUB_PT, float)] + list(UNION[1:])
        five = r.published_5d(self.m.union, UNION) * ec.volume(pub)
        two = five.sum(axis=(2, 3, 4)) / np.outer(np.diff(pub[0]), np.diff(pub[1]))
        ref = ec.project_pt_pz(self.m.union, UNION, ec.PUB_PT)
        nz = ref != 0
        self.assertLessEqual(float(np.max(np.abs(two - ref)[nz] / np.abs(ref)[nz])), 1e-12)

    def test_without_rows_it_checks_the_side_alone(self):
        rec = self.m.read(with_rows=False)
        self.assertTrue(rec["pass"])
        self.assertEqual({"C-LINK side", "FINE-CELLS side vs product", "CELLS-16 side vs product"}, set(rec["checks"]))

    def test_the_truth_pair_is_checked_where_saved(self):
        rec = self.fresh(n=8_000, xtrue=True).read()
        self.assertTrue(rec["pass"])
        self.assertIn("CELLS-16 xtrue side vs product", rec["checks"])


class Fires(Base):
    """Each tamper is caught by the named check, and only the checks it should reach fail."""

    def failing(self, m, **kw):
        rec = m.read(**kw)
        self.assertFalse(rec["pass"])
        return sorted(k for k, c in rec["checks"].items() if not c["pass"])

    def test_a_shift_between_slivers_fails_the_rows_and_the_published_grid(self):
        m = self.fresh(n=8_000)
        H = m.side_arrays["union_xsec"].copy()
        vol = ec.volume(UNION)
        idx = np.argwhere(H[1] > 0)[0]
        d = 1e-6 * H[(1, *idx)] * vol[(1, *idx)]
        H[(1, *idx)] += d / vol[(1, *idx)]
        H[(2, *idx)] -= d / vol[(2, *idx)]
        m.side_arrays["union_xsec"] = H
        m.write()
        self.assertEqual(["PUBLISHED-2D rows vs side", "PUBLISHED-5D rows vs side", "UNION-ROWS rows vs side"],
                         self.failing(m))

    def test_a_changed_side_cell_fails_the_16_cells(self):
        m = self.fresh(n=8_000)
        H = m.side_arrays["union_xsec"].copy()
        H[np.unravel_index(int(np.argmax(H)), H.shape)] *= 1 + 1e-6
        m.side_arrays["union_xsec"] = H
        m.write()
        self.assertIn("CELLS-16 side vs product", self.failing(m, with_rows=False))

    def test_a_changed_product_cell_fails_the_16_cells(self):
        m = self.fresh(n=8_000)
        xs = m.product["xsec_flat"].copy()
        xs[int(np.argmax(xs))] *= 1 + 1e-6
        m.product["xsec_flat"] = xs
        m.write()
        # The rows carry the changed product into their union, so rows-vs-product still agree; the side does not.
        self.assertEqual(["CELLS-16 side vs product", "FINE-CELLS side vs product", "PUBLISHED-2D rows vs side",
                          "PUBLISHED-5D rows vs side", "UNION-ROWS rows vs side"], self.failing(m))

    def test_a_wrong_fine_index_fails(self):
        m = self.fresh(n=8_000)
        fi = m.fine_index.copy()
        fi[0] = fi[1] if fi[1] != fi[0] else fi[0] + 1
        with np.load(m.paths["table"]) as z:
            table = {k: z[k] for k in z.files}
        table["fine_index"] = fi
        m.paths["table"].unlink()
        np.savez(m.paths["table"], **table)
        m.column_meta["table_sha256"] = ec.sha256_file(m.paths["table"])
        m.write()
        self.assertEqual(["FINE-INDEX"], self.failing(m))

    def test_each_identity_field_fails(self):
        for key, value in (("entry_sha256", "0" * 64), ("n_rows", 3),
                           ("definition", "139"), ("input_npz_sha256", "c" * 64), ("dtype", "float64"),
                           ("product_identity_sha256", "d" * 64)):
            with self.subTest(key=key):
                m = self.fresh(n=2_000)
                m.column_meta[key] = value
                m.keep_identity = key == "product_identity_sha256"
                m.write()
                rec = m.read()
                self.assertFalse(rec["checks"]["IDENTITY column"]["fields"][key])
                self.assertEqual(["IDENTITY column"], sorted(k for k, c in rec["checks"].items() if not c["pass"]))

    def test_absent_fields_never_compare_equal(self):
        for key in ("definition", "input_npz_sha256"):
            with self.subTest(key=key):
                m = self.fresh(n=2_000)
                del m.column_meta[key]
                m.write()
                self.assertFalse(m.read()["checks"]["IDENTITY column"]["fields"][key])

    def test_a_definition_outside_the_declared_two_fails_even_when_both_say_it(self):
        m = self.fresh(n=2_000, table_meta={"definition": "nominal", "input_npz_sha256": "a" * 64})
        m.column_meta["definition"] = "nominal"
        m.write()
        self.assertFalse(m.read()["checks"]["IDENTITY column"]["fields"]["definition"])

    def test_an_input_digest_absent_from_both_fails(self):
        m = self.fresh(n=2_000, table_meta={"definition": "135"})
        del m.column_meta["input_npz_sha256"]
        m.write()
        self.assertFalse(m.read()["checks"]["IDENTITY column"]["fields"]["input_npz_sha256"])

    def test_a_float64_column_is_re_derived_at_its_own_precision(self):
        """The writer's --dtype float64 (pilot-c's m1-float64): every check passes on a float64 column whose weights a
        float32 cast changes, so a reader that read the column at float32 would miss the union by about 1e-8."""
        m = self.fresh(n=8_000, dtype="float64")
        self.assertEqual(np.load(m.paths["column"])["w"].dtype, np.float64)
        self.assertGreater(np.mean(m.w.astype(np.float32).astype(np.float64) != m.w), 0.99)
        rec = m.read()
        self.assertTrue(rec["pass"], {k: v for k, v in rec["checks"].items() if not v["pass"]})
        self.assertEqual((rec["scope"], set(rec["checks"])), ("rows", set(self.good["checks"])))

    def test_a_truth_shift_between_fine_cells_fails_its_fine_cells(self):
        m = self.fresh(n=8_000, xtrue=True)
        H = m.side_arrays["union_xtrue"].copy()
        vol = ec.volume(UNION)
        cell_of = r.reporting_map(DEFINITION, FINE)[r.union_parent(FINE, UNION)].reshape(H.shape)
        parent = r.union_parent(FINE, UNION).reshape(H.shape)
        hot = np.argwhere((H > 0) & (cell_of == 0))
        a = tuple(hot[0])
        b = next(tuple(x) for x in hot if parent[tuple(x)] != parent[a])
        d = 1e-6 * H[a] * vol[a]
        H[a] += d / vol[a]
        H[b] -= d / vol[b]
        m.side_arrays["union_xtrue"] = H
        m.write()
        rec = m.read(with_rows=False)
        self.assertEqual(["FINE-CELLS xtrue side vs product"],
                         sorted(k for k, c in rec["checks"].items() if not c["pass"]))

    def test_a_changed_product_breaks_the_link(self):
        m = self.fresh(n=2_000)
        m.keep_identity = True
        m.write()
        m.product["meta"] = meta_array({"definition": "135", "note": "changed"})
        m.write()
        rec = m.read()
        self.assertFalse(rec["checks"]["C-LINK side"]["pass"])
        self.assertFalse(rec["checks"]["IDENTITY column"]["fields"]["product_identity_sha256"])

    def test_a_per_run_field_does_not_break_the_link(self):
        m = self.fresh(n=2_000)
        m.keep_identity = True
        m.write()
        m.product["meta"] = meta_array({"definition": "135", "slurm_job": 99, "refinement": {"seconds": 9.0, "n": 3}})
        m.write()
        self.assertTrue(m.read()["pass"])

    def test_its_identity_is_the_writers(self):
        for meta in ({}, {"a": 1, "peak_rss_kib": 5, "refinement": {"seconds": 1, "x": [1, 2]}},
                     {"refinement": 3, "slurm_step": "0"}):
            arrays = {"xsec_flat": np.arange(5.0), "shape": np.asarray([5]), "z": np.zeros((2, 3), np.float32),
                      "meta": meta_array(meta)}
            self.assertEqual(ec.product_identity_sha256(arrays), r.product_identity(arrays))
        self.assertEqual(ec.product_identity_sha256({"x": np.ones(3)}), r.product_identity({"x": np.ones(3)}))

    def test_a_table_given_under_another_sha_is_refused(self):
        m = self.fresh(n=2_000)
        m.column_meta["table_sha256"] = "0" * 64
        m.write()
        with self.assertRaisesRegex(r.Refused, "it was found under"):
            m.read(tables={"0" * 64: m.paths["table"]})

    def test_the_side_and_table_headers_bind(self):
        for where, key, value, field in (("side", "table_sha256", "0" * 64, "side_table_sha256"),
                                         ("side", "input_npz_sha256", "c" * 64, "side_input_npz_sha256"),
                                         ("side", "definition", "139", "side_definition"),
                                         ("table", "n_rows", 3, "table_n_rows"),
                                         ("table", "entry_sha256", "0" * 64, "table_entry_sha256"),
                                         ("table", "edges_sha256", "0" * 64, "table_edges_sha256")):
            with self.subTest(field=field):
                m = self.fresh(n=2_000)
                if where == "table":
                    with np.load(m.paths["table"]) as z:
                        table = {k: z[k] for k in z.files}
                    m.table_meta[key] = value
                    table["meta"] = meta_array(m.table_meta)
                    m.paths["table"].unlink()
                    np.savez(m.paths["table"], **table)
                    m.column_meta["table_sha256"] = ec.sha256_file(m.paths["table"])
                    m.write()
                else:
                    m.write()
                    m.side_meta[key] = value
                    m.paths["side"].unlink()
                    np.savez(m.paths["side"], meta=meta_array(m.side_meta), **m.side_arrays)
                rec = m.read()
                fields = rec["checks"]["IDENTITY column"]["fields"]
                self.assertEqual([field], [k for k, v in fields.items() if not v])
                self.assertEqual(["IDENTITY column"], sorted(k for k, c in rec["checks"].items() if not c["pass"]))

    def test_moving_mass_between_fine_cells_of_one_reporting_cell_fails_side_only(self):
        m = self.fresh(n=8_000)
        H = m.side_arrays["union_xsec"].copy()
        vol = ec.volume(UNION)
        cell_of = r.reporting_map(DEFINITION, FINE)[r.union_parent(FINE, UNION)].reshape(H.shape)
        parent = r.union_parent(FINE, UNION).reshape(H.shape)
        hot = np.argwhere((H > 0) & (cell_of == 0))
        a = tuple(hot[0])
        b = next(tuple(x) for x in hot if parent[tuple(x)] != parent[a])
        d = 1e-6 * H[a] * vol[a]
        H[a] += d / vol[a]
        H[b] -= d / vol[b]
        m.side_arrays["union_xsec"] = H
        m.write()
        rec = m.read(with_rows=False)
        self.assertEqual(["FINE-CELLS side vs product"], sorted(k for k, c in rec["checks"].items() if not c["pass"]))

    def test_a_changed_weight_fails_the_rows(self):
        m = self.fresh(n=8_000)
        w = m.column_w.copy()
        sliver = np.flatnonzero((m.coords[:, 0] >= 0.07) & (m.coords[:, 0] < 0.075))
        w[sliver[0]] *= 2
        m.column_w = w
        m.write()
        self.assertIn("UNION-ROWS rows vs side", self.failing(m))


class Refusals(Base):
    def refused(self, m, pattern):
        with self.assertRaisesRegex(r.Refused, pattern):
            m.read()

    def test_edges_that_do_not_hash_to_the_meta(self):
        m = self.fresh(n=2_000)
        m.side_meta["fine_edges_sha256"] = "0" * 64
        m.write()
        self.refused(m, "fine edges hash")

    def test_a_moved_fine_edge_with_matching_digests(self):
        m = self.fresh(n=2_000)
        e = m.side_arrays["union_edges_1"].copy()
        e[1] = 2.125
        m.side_arrays["union_edges_1"] = e
        fine = [np.asarray(ec.OUR_PT, float)] + [m.side_arrays[f"union_edges_{k}"] for k in range(1, 5)]
        m.side_meta["fine_edges_sha256"] = ec.edges_sha256(fine)
        m.side_meta["union_edges_sha256"] = ec.edges_sha256([m.side_arrays[f"union_edges_{k}"] for k in range(5)])
        m.write()
        self.refused(m, "pz edges are not the fine grid")

    def test_a_pin_that_is_not_the_parsed_bytes(self):
        p = self.m.paths
        for key in ("side", "product", "column"):
            with self.subTest(key=key):
                with self.assertRaisesRegex(r.Refused, "expected"):
                    r.read_member(p["side"], p["product"], DEFINITION, p["column"],
                                  {ec.sha256_file(p["table"]): p["table"]}, {key: "0" * 64})

    def test_union_pt_edges_that_are_not_declared(self):
        m = self.fresh(n=2_000)
        e = m.side_arrays["union_edges_0"].copy()
        e[2] = 0.076
        m.side_arrays["union_edges_0"] = e
        m.write()
        self.refused(m, "union pT edges")

    def test_a_column_with_another_array(self):
        m = self.fresh(n=2_000)
        m.paths["column"].unlink()
        np.savez(m.paths["column"], w=m.column_w, x=m.column_w, meta=meta_array(m.column_meta))
        self.refused(m, "not w and meta")

    def test_a_column_without_its_table(self):
        with self.assertRaisesRegex(r.Refused, "needs its table"):
            self.m.read(tables={})
        with self.assertRaisesRegex(r.Refused, "no table given"):
            self.m.read(tables={"0" * 64: self.m.paths["table"]})

    def test_a_value_with_no_row_weight(self):
        m = self.fresh(n=2_000)
        xs = m.product["xsec_flat"].copy()
        xs[int(np.flatnonzero(xs == 0)[0])] = 1.0
        m.product["xsec_flat"] = xs
        m.write()
        self.refused(m, "no row weight")


class Klass(unittest.TestCase):
    """The class run: two (A) members on one table, one (B) member, through the manifest."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / "root"
        a, b = cls.root / "a", cls.root / "b"
        a.mkdir(parents=True)
        b.mkdir()
        cls.ma = Member(a, n=6_000)
        # member b: the same rows (so the same table content) with another product; its column names a's table
        cls.mb = Member(b, n=6_000, xseed=99)
        cls.mb.column_meta["table_sha256"] = ec.sha256_file(cls.ma.paths["table"])
        cls.mb.paths["table"].unlink()
        cls.mb.paths["table"] = cls.ma.paths["table"]
        cls.mb.write()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_main(self, lines, tables=None, expect=None, out_name="rec.json", extra=(), kind="A"):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        man = d / "m.tsv"
        sha = write_manifest(man, lines)
        out = d / out_name
        argv = ["--manifest", str(man), "--expect-manifest-sha256", expect or sha, "--root", str(self.root),
                "--kind", kind,
                "--definition", str(DEFINITION), "--out", str(out), "--tables",
                *[str(t) for t in (tables if tables is not None else [self.ma.paths["table"]])], *extra]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = r.main(argv)
        return rc, buf.getvalue(), (json.loads(out.read_text()) if out.exists() else None), out

    def rows(self):
        return [self.ma.manifest_row("m-a", self.root), self.mb.manifest_row("m-b", self.root)]

    def test_a_class_passes_and_reads_its_table_once(self):
        rc, text, rec, _ = self.run_main(self.rows())
        self.assertEqual((0, "second reader: PASS 2 of 2 members (2 re-derived from rows, 0 side-only)\n"), (rc, text))
        self.assertNotIn("attested", text)   # an (A) class re-derives the projection; the line must not say otherwise
        self.assertEqual(1, len(rec["tables"]))
        self.assertNotEqual(rec["members"]["m-a"]["cells16"]["rows"], rec["members"]["m-b"]["cells16"]["rows"])
        self.assertIn("UNION-ROWS rows vs side", rec["members"]["m-a"]["checks"])

    def b_rows(self, **kw):
        return [self.ma.manifest_row("m-a", self.root, column=False, done=self.ma.attest(self.root, **kw)),
                self.mb.manifest_row("m-b", self.root, column=False, done=self.mb.attest(self.root))]

    def test_a_b_class_is_side_only_and_says_so(self):
        rc, text, rec, _ = self.run_main(self.b_rows(), kind="B")
        self.assertEqual((0, "second reader: PASS 2 of 2 members (0 re-derived from rows, 2 side-only: 16 cells "
                          "re-derived, C-UNION(b) attested by writer, not re-derived)\n"), (rc, text))
        self.assertEqual({"C-LINK side", "FINE-CELLS side vs product", "CELLS-16 side vs product", r.ATTESTED},
                         set(rec["members"]["m-a"]["checks"]))
        self.assertEqual("side-only", rec["members"]["m-a"]["scope"])
        att = rec["members"]["m-a"]["checks"][r.ATTESTED]
        self.assertEqual(("writer", False, {"result_union_b": 7e-15}), (att["attested_by"], att["re_derived"],
                                                                         att["writer_max_rel"]))

    def test_each_attested_field_fails_alone(self):
        ident = {"product_identity_sha256": "0" * 64}
        for field, kw in (("done_verdict", {"done": {"verdict": "FAIL"}}),
                          ("run_verdict", {"record": {"verdict": "FAIL"}}),
                          ("product_identity_sha256", {"entry": ident}),
                          ("result_union_b", {"entry": {"controls": {"result_union_b": {"pass": False}}}}),
                          ("truth_union_b", {"entry": {"controls": {"result_union_b": {"pass": True},
                                                                    "truth_union_b": {"pass": True}}}})):
            with self.subTest(field=field):
                rc, _, rec, _ = self.run_main(self.b_rows(**kw), kind="B")
                self.assertEqual(1, rc)
                att = rec["members"]["m-a"]["checks"][r.ATTESTED]
                self.assertEqual([field], [k for k, v in att["fields"].items() if not v])
                self.assertEqual(["m-a"], rec["failed"])

    def test_a_truth_side_needs_its_truth_verdict(self):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        root = d / "root"
        (root / "t").mkdir(parents=True)
        m = Member(root / "t", n=4_000, xtrue=True)
        ok = m.manifest_row("m-t", root, column=False, done=m.attest(root))
        bad = m.attest(root, tag="RUN2", entry={"controls": {"result_union_b": {"pass": True}}})
        for row, want in ((ok, True), (m.manifest_row("m-t", root, column=False, done=bad), False)):
            man = d / f"m{want}.tsv"
            sha = write_manifest(man, [row])
            rec = r.read_class(man, sha, root, DEFINITION, [], "B")
            self.assertEqual(want, rec["pass"], rec["members"]["m-t"])

    def test_the_attestation_chain_refuses(self):
        a = self.ma
        other = {"product_sha256": "0" * 64}
        cases = {
            "expected": lambda: a.manifest_row("m-a", self.root, column=False,
                                               done=(a.attest(self.root)[0], "0" * 64)),
            "the done marker lists": lambda: a.manifest_row("m-a", self.root, column=False, done=a.attest(
                self.root, done={"products": {"ensemble-union/RUN.json": "0" * 64}})),
            "0 side_files entries": lambda: a.manifest_row("m-a", self.root, column=False,
                                                           done=a.attest(self.root, entry=other)),
            "0 side_files entries name": lambda: a.manifest_row("m-a", self.root, column=False,
                                                                done=a.attest(self.root, entry={"side_sha256": "0" * 64})),
            "2 side_files entries": lambda: a.manifest_row("m-a", self.root, column=False, done=a.attest(
                self.root, extra_entries=[{"product_sha256": ec.sha256_file(a.paths["product"]),
                                           "side_sha256": ec.sha256_file(a.paths["side"])}])),
            "repeats a key": lambda: a.manifest_row("m-a", self.root, column=False, done=a.attest(
                self.root, record={"raw": '{"schema": "ensemble-run/1", "schema": "x"}'})),
            "not an ensemble-capture/1": lambda: a.manifest_row("m-a", self.root, column=False,
                                                                 done=a.attest(self.root, done={"schema": "x"})),
            "not an ensemble-run/1": lambda: a.manifest_row("m-a", self.root, column=False,
                                                             done=a.attest(self.root, record={"schema": "x"})),
            "needs its done marker": lambda: a.manifest_row("m-a", self.root, column=False, done=("-", "-")),
        }
        for want, make in cases.items():
            with self.subTest(want=want):
                rc, _, rec, _ = self.run_main([make()], kind="B")
                self.assertEqual(1, rc)
                self.assertIn(want, rec["members"]["m-a"]["refused"])

    def test_the_kind_binds_the_columns(self):
        for lines, kind in (([self.ma.manifest_row("m-a", self.root, column=False)], "A"), (self.rows()[:1], "B")):  # noqa
            with self.subTest(kind=kind):
                rc, _, rec, _ = self.run_main(lines, kind=kind)
                self.assertEqual(1, rc)
                self.assertIn("column", rec["refused"])

    def test_one_product_identity_twice_fails_the_second(self):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        root = d / "root"
        (root / "c").mkdir(parents=True)
        (root / "e").mkdir()
        c = Member(root / "c", n=3_000)
        e = Member(root / "e", n=3_000)        # the same rows, product and side content as c
        e.product["meta"] = meta_array({"definition": "135", "slurm_job": 2, "refinement": {"seconds": 2.5, "n": 3}})
        e.side_meta["note"] = "repackaged"
        e.write()
        self.assertEqual(ec.product_identity_sha256(c.product), ec.product_identity_sha256(e.product))
        rows = [c.manifest_row("m-c", root, column=False, done=c.attest(root)),
                e.manifest_row("m-e", root, column=False, done=e.attest(root))]
        man = d / "m.tsv"
        rec = r.read_class(man, write_manifest(man, rows), root, DEFINITION, [], "B")
        self.assertEqual(["m-e"], rec["failed"])
        self.assertIn("also member m-c", rec["members"]["m-e"]["refused"])

    def test_one_name_twice_is_refused(self):
        rc, _, rec, _ = self.run_main([self.ma.manifest_row("m-x", self.root), self.mb.manifest_row("m-x", self.root)])
        self.assertEqual(1, rc)
        self.assertIn("listed twice", rec["refused"])

    def test_one_file_under_two_names_is_refused(self):
        a = self.ma.manifest_row("m-a", self.root)
        rc, _, rec, _ = self.run_main([a, a.replace("m-a", "m-a2", 1)])
        self.assertEqual(1, rc)
        self.assertIn("is also line 3", rec["refused"])

    def test_verdicts_only_keeps_the_verdicts_and_drops_every_value(self):
        _, _, full, _ = self.run_main(self.rows())
        rc, _, rec, _ = self.run_main(self.rows(), extra=["--verdicts-only"])
        self.assertEqual(0, rc)
        self.assertEqual("omitted (--verdicts-only)", rec["values"])
        self.assertEqual(set(full["members"]), set(rec["members"]))
        for name, member in full["members"].items():
            self.assertTrue(set(r.VALUES) <= set(member), name)
            self.assertEqual({k: v for k, v in member.items() if k not in r.VALUES}, rec["members"][name], name)

    def test_a_column_on_a_table_not_given_fails_that_member_only(self):
        rc, text, rec, _ = self.run_main(self.rows(), tables=[])
        self.assertEqual(1, rc)
        self.assertEqual(["m-a", "m-b"], rec["failed"])
        self.assertIn("needs its table", rec["members"]["m-a"]["refused"])

    def test_a_file_that_is_not_the_manifests_fails_that_member(self):
        row = self.ma.manifest_row("m-a", self.root).split("\t")
        row[5] = "0" * 64
        rc, _, rec, _ = self.run_main(["\t".join(row)])
        self.assertEqual(1, rc)
        self.assertIn("expected " + "0" * 64, rec["members"]["m-a"]["refused"])

    def test_paths_outside_the_root_or_through_a_link_fail(self):
        link = self.root / "link"
        if not link.exists():
            link.symlink_to(self.root / "a")
        for bad in ("../root/a/side.npz", "/abs/side.npz", "link/side.npz", "a//side.npz"):
            with self.subTest(bad=bad):
                row = self.ma.manifest_row("m-a", self.root).split("\t")
                row[6] = bad
                rc, _, rec, _ = self.run_main(["\t".join(row)])
                self.assertEqual(1, rc)
                self.assertIn("refused", rec["members"]["m-a"])

    def test_the_manifest_digest_is_required(self):
        rc, text, rec, _ = self.run_main(self.rows(), expect="0" * 64)
        self.assertEqual(1, rc)
        self.assertIn("not the expected", rec["refused"])

    def test_the_manifest_form(self):
        for bad in (["m-a"], [], self.rows() + [self.rows()[0]]):
            with self.subTest(bad=bad[:1]):
                rc, _, rec, _ = self.run_main(bad)
                self.assertEqual(1, rc)
                self.assertIn("refused", rec)

    def test_a_reordered_header_is_refused(self):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        man = d / "m.tsv"
        cols = list(r.MANIFEST_COLUMNS)
        cols[4], cols[6] = cols[6], cols[4]
        man.write_text("# ensemble-class-manifest/2\n" + "\t".join(cols) + "\n" + self.rows()[0] + "\n")
        with self.assertRaisesRegex(r.Refused, "header"):
            r.read_class(man, ec.sha256_file(man), self.root, DEFINITION, [self.ma.paths["table"]], "A")

    def test_an_existing_out_exits_2(self):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        out = d / "rec.json"
        out.write_text("{}")
        man = d / "m.tsv"
        sha = write_manifest(man, self.rows())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = r.main(["--manifest", str(man), "--expect-manifest-sha256", sha, "--root", str(self.root),
                         "--kind", "A", "--definition", str(DEFINITION), "--out", str(out)])
        self.assertEqual(2, rc)
        self.assertEqual("{}", out.read_text())


if __name__ == "__main__":
    unittest.main()
