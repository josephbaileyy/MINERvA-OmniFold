"""Tests of imd_readout.py. Run: python3 -I -B test_imd_readout.py (stdlib unittest + numpy; local, synthetic data).

The expected values come from an independent per-row loop (oracle), not from the code under test.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("imd_readout", HERE / "imd_readout.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
REAL_PIN = R.ROW_PIN


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def file_sha(p: Path) -> str:
    return sha(p.read_bytes())


def oracle(rows, pt, pz, w, flux, n_nuc, pot):
    """Per-row loop: the fine pT bin picks the flux; the published bin collects; divide by its area."""
    our, pub_pt, pub_pz = R.OUR_PT, R.PUB_PT, R.PUB_PZ
    dens = [[0.0] * (len(pub_pz) - 1) for _ in range(len(pub_pt) - 1)]
    for r in rows:
        x, y, ww = float(pt[r]), float(pz[r]), float(w[r])
        fi = max(i for i in range(len(our) - 1) if our[i] <= x)
        i = max(i for i in range(len(pub_pt) - 1) if pub_pt[i] <= x)
        j = max(j for j in range(len(pub_pz) - 1) if pub_pz[j] <= y)
        dens[i][j] += 1e4 * ww / (flux[fi] * n_nuc * pot)
    for i in range(len(pub_pt) - 1):
        for j in range(len(pub_pz) - 1):
            dens[i][j] /= (pub_pt[i + 1] - pub_pt[i]) * (pub_pz[j + 1] - pub_pz[j])
    return dens


class Data:
    """A synthetic sample: 300 rows, 7 IMD rows (q3 sentinel), 5 W-sentinel rows, the rest in fine cells."""

    def __init__(self, seed=1):
        g = np.random.default_rng(seed)
        n = 300
        self.pt = g.uniform(0.0, 4.4, n).astype(np.float32)
        self.pz = g.uniform(1.5, 59.0, n).astype(np.float32)
        self.q3 = g.uniform(0.0, 5.0, n).astype(np.float32)
        self.W = g.uniform(0.5, 5.0, n).astype(np.float32)
        self.fine = g.integers(0, 1000, n).astype(np.int64)
        self.rows = np.array([3, 17, 40, 41, 150, 222, 299], dtype="<i8")
        self.pt[self.rows] = np.array([0.01, 0.072, 0.075, 0.02, 0.25, 0.03, 0.05], np.float32)
        self.pz[self.rows] = np.array([12.0, 18.0, 25.0, 41.0, 15.0, 9.5, 59.9], np.float32)
        self.q3[self.rows] = R.SENTINEL
        self.fine[self.rows] = -1
        wrows = np.array([5, 6, 60, 61, 200])
        self.W[wrows] = R.SENTINEL
        self.fine[wrows] = -1
        self.w = g.uniform(0.5, 2.0, n)
        self.flux = np.linspace(6.0e-4, 7.3e-4, 14)
        self.n_nuc, self.pot = 3.2e30, 1.05e21

    def pin(self):
        pp = np.column_stack([self.pt[self.rows], self.pz[self.rows]]).astype("<f4")
        return (int(self.rows.size), sha(self.rows.tobytes()), sha(pp.tobytes()))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.d = Data()
        R.ROW_PIN = self.d.pin()
        self.addCleanup(setattr, R, "ROW_PIN", REAL_PIN)

    def write_rows(self, rows=None, text=None):
        p = self.tmp / "rows.txt"
        p.write_text(text if text is not None else "".join(f"{int(x)}\n" for x in (self.d.rows if rows is None else rows)))
        return p

    def write_constants(self, **over):
        k = dict(edges_0=np.array(R.OUR_PT), edges_1=np.array(R.PUB_PZ), flux=self.d.flux,
                 n_nucleons=np.float64(self.d.n_nuc), data_pot=np.float64(self.d.pot), cm2_per_m2=np.float64(1e4))
        k.update(over)
        p = self.tmp / "constants.npz"
        np.savez(p, **k)
        return p

    def write_evw5d(self, **over):
        d = self.d
        a = dict(entry=np.arange(d.pt.size, dtype=np.uint32), truth_pt=d.pt, truth_pz=d.pz, truth_q3=d.q3,
                 truth_W=d.W, fine_index=d.fine, w_unfolded=d.w)
        a.update(over)
        p = self.tmp / "weights.npz"
        np.savez(p, **a)
        return p

    def write_table(self, **meta_over):
        d = self.d
        entry = np.arange(d.pt.size, dtype=np.uint32)
        meta = {"schema": R.TABLE_SCHEMA, "n_rows": int(entry.size), "definition": "135",
                "entry_sha256": sha(entry.astype("<u4").tobytes())}
        meta.update(meta_over)
        p = self.tmp / "table.npz"
        np.savez(p, entry=entry, truth_pt=d.pt, truth_pz=d.pz, truth_eavail=d.q3, truth_q3=d.q3, truth_W=d.W,
                 fine_index=d.fine, reco_partner=entry, w_prior=d.w, meta=np.array(json.dumps(meta, sort_keys=True)))
        return p

    def write_column(self, name, w, dtype="float32", members=None, **meta_over):
        n = self.d.pt.size
        entry = np.arange(n, dtype=np.uint32)
        es = sha(entry.astype("<u4").tobytes())
        meta = {"schema": R.COLUMN_SCHEMA, "n_rows": n, "entry_sha256": es, "row_set_sha256": es,
                "n_rows_present": n, "dtype": dtype, "definition": "135"}
        meta.update(meta_over)
        p = self.tmp / name
        arrays = {"w": np.asarray(w).astype(dtype), "meta": np.array(json.dumps(meta, sort_keys=True))}
        if members is not None:
            arrays = members
        np.savez(p, **arrays)
        return p

    def call(self, argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = R.main([str(x) for x in argv])
        return rc, err.getvalue()

    def evw_argv(self, rows=None, const=None, weights=None, out="out.json"):
        rows = rows or self.write_rows()
        const = const or self.write_constants()
        weights = weights or self.write_evw5d()
        return ["--rows", rows, "--constants", const, "--constants-sha", file_sha(const),
                "--evw5d", weights, "--weights-sha", file_sha(weights), "--out", self.tmp / out]

    def ens_argv(self, columns, table=None, const=None, out="out.json"):
        rows = self.write_rows()
        const = const or self.write_constants()
        table = table or self.write_table()
        argv = ["--rows", rows, "--constants", const, "--constants-sha", file_sha(const),
                "--table", table, "--table-sha", file_sha(table), "--out", self.tmp / out]
        for c in columns:
            argv += ["--column", f"{c}={file_sha(c)}"]
        return argv

    def assert_refused(self, argv, needle):
        rc, err = self.call(argv)
        self.assertEqual(rc, 3, err)
        self.assertIn(needle, err)
        self.assertFalse((self.tmp / "out.json").exists())


class TestValues(Base):
    def test_evw5d_matches_oracle(self):
        rc, err = self.call(self.evw_argv())
        self.assertEqual(rc, 0, err)
        res = json.loads((self.tmp / "out.json").read_text())
        got = np.array(res["terms"][0]["density_cm2_per_GeV2_per_nucleon"])
        want = np.array(oracle(self.d.rows, self.d.pt, self.d.pz, self.d.w, self.d.flux, self.d.n_nuc, self.d.pot))
        np.testing.assert_allclose(got, want, rtol=1e-13, atol=0)
        self.assertEqual(res["terms"][0]["n_rows"], 7)
        self.assertAlmostEqual(res["terms"][0]["sum_w"], float(self.d.w[self.d.rows].sum()), places=12)
        self.assertEqual(int(np.array(res["terms"][0]["rows_per_bin"]).sum()), 7)
        self.assertEqual(res["schema"], "imd-term/1")

    def test_ensemble_two_columns_match_oracle(self):
        w2 = self.d.w * 1.7
        c1 = self.write_column("c1.npz", self.d.w, "float64")
        c2 = self.write_column("c2.npz", w2, "float32")
        rc, err = self.call(self.ens_argv([c1, c2]))
        self.assertEqual(rc, 0, err)
        res = json.loads((self.tmp / "out.json").read_text())
        self.assertEqual([t["column"] for t in res["terms"]], ["c1.npz", "c2.npz"])
        for t, w in zip(res["terms"], (self.d.w, w2.astype(np.float32))):
            want = oracle(self.d.rows, self.d.pt, self.d.pz, w, self.d.flux, self.d.n_nuc, self.d.pot)
            np.testing.assert_allclose(np.array(t["density_cm2_per_GeV2_per_nucleon"]), np.array(want), rtol=1e-6)

    def test_flux_uses_the_fine_pt_bin(self):
        # row 17 has pT 0.072: published bin 0 (0-0.075) but fine bin 1 (0.07-0.15). Only fine-bin-1 flux changes.
        rc, _ = self.call(self.evw_argv())
        base = np.array(json.loads((self.tmp / "out.json").read_text())["terms"][0]["density_cm2_per_GeV2_per_nucleon"])
        flux = self.d.flux.copy()
        flux[1] *= 2.0
        c = self.write_constants(flux=flux)
        rc, err = self.call(self.evw_argv(const=c, out="out2.json"))
        self.assertEqual(rc, 0, err)
        new = np.array(json.loads((self.tmp / "out2.json").read_text())["terms"][0]["density_cm2_per_GeV2_per_nucleon"])
        iz = np.searchsorted(R.PUB_PZ, 18.0, side="right") - 1
        self.assertAlmostEqual(new[0, iz] / base[0, iz], 0.5, places=12)

    def test_bin_edges_half_open(self):
        # row 40 has pT exactly 0.075: it belongs to published bin 1, not bin 0.
        rc, _ = self.call(self.evw_argv())
        cnt = np.array(json.loads((self.tmp / "out.json").read_text())["terms"][0]["rows_per_bin"])
        iz = np.searchsorted(R.PUB_PZ, 25.0, side="right") - 1
        self.assertEqual(cnt[1, iz], 1)
        self.assertEqual(cnt[0, iz], 0)
        # row 150 has pT exactly 0.25 (exact in float32 and float64), a published edge: it belongs to bin 3, not 2.
        jz = np.searchsorted(R.PUB_PZ, 15.0, side="right") - 1
        self.assertEqual(cnt[3, jz], 1)
        self.assertEqual(cnt[2, jz], 0)

    def test_w_sentinel_rows_are_not_used(self):
        w = self.d.w.copy()
        w[[5, 6, 60, 61, 200]] = 1e9
        rc, _ = self.call(self.evw_argv(weights=self.write_evw5d(w_unfolded=w)))
        self.assertEqual(rc, 0)
        res = json.loads((self.tmp / "out.json").read_text())
        self.assertAlmostEqual(res["terms"][0]["sum_w"], float(self.d.w[self.d.rows].sum()), places=12)

    def test_real_rows_file_reproduces_the_real_pin(self):
        R.ROW_PIN = REAL_PIN
        rows = R.load_rows(HERE / "imd-rows.txt")
        self.assertEqual(rows.size, 1327)

    def test_pin_equals_imd_remote(self):
        s = importlib.util.spec_from_file_location("imd_remote", HERE.parent / "imd-query" / "imd_remote.py")
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        self.assertEqual(tuple(m.ROW_PINS["q3_undefined"]), REAL_PIN)

    def test_grid_constants(self):
        s = (HERE.parents[4] / "nd-unfolding" / "ensemble" / "ensemble_common.py").read_text()
        self.assertIn(f"OUR_PT = {R.OUR_PT}", s)
        self.assertIn(f"PUB_PT = {R.PUB_PT}", s)
        self.assertEqual(len(R.PUB_PZ), 17)


class TestRefusals(Base):
    def test_rows_wrong_pin(self):
        rows = self.d.rows.copy()
        rows[0] = 4
        self.assert_refused(self.evw_argv(rows=self.write_rows(rows)), "does not reproduce ROW_PINS")

    def test_rows_not_increasing(self):
        self.assert_refused(self.evw_argv(rows=self.write_rows(text="3\n3\n17\n40\n41\n150\n222\n")), "strictly increasing")

    def test_rows_bad_line(self):
        self.assert_refused(self.evw_argv(rows=self.write_rows(text="3\n-17\n")), "one non-negative integer")

    def test_rows_no_trailing_newline(self):
        self.assert_refused(self.evw_argv(rows=self.write_rows(text="3\n17\n40\n41\n150\n222\n299")), "one non-negative integer")

    def test_constants_edges(self):
        e = np.array(R.PUB_PT)
        self.assert_refused(self.evw_argv(const=self.write_constants(edges_0=e)), "edges are not the fine grid's")

    def test_constants_flux_nonpositive(self):
        f = self.d.flux.copy()
        f[3] = 0.0
        self.assert_refused(self.evw_argv(const=self.write_constants(flux=f)), "flux must be finite and positive")

    def test_constants_cm2(self):
        self.assert_refused(self.evw_argv(const=self.write_constants(cm2_per_m2=np.float64(1.0))), "cm2_per_m2")

    def test_constants_pot(self):
        self.assert_refused(self.evw_argv(const=self.write_constants(data_pot=np.float64(np.nan))), "data_pot")

    def test_pinned_row_without_sentinel(self):
        q3 = self.d.q3.copy()
        q3[17] = 1.0
        self.assert_refused(self.evw_argv(weights=self.write_evw5d(truth_q3=q3)), "does not carry the q3 sentinel")

    def test_extra_sentinel_row(self):
        q3 = self.d.q3.copy()
        q3[100] = R.SENTINEL
        self.assert_refused(self.evw_argv(weights=self.write_evw5d(truth_q3=q3)), "not exactly the pinned rows")

    def test_pinned_row_with_fine_cell(self):
        f = self.d.fine.copy()
        f[40] = 7
        self.assert_refused(self.evw_argv(weights=self.write_evw5d(fine_index=f)), "has a fine cell")

    def test_pinned_ptpz_digest(self):
        pz = self.d.pz.copy()
        pz[150] = 15.5
        self.assert_refused(self.evw_argv(weights=self.write_evw5d(truth_pz=pz)), "do not reproduce ROW_PINS")

    def test_negative_weight(self):
        w = self.d.w.copy()
        w[222] = -0.1
        self.assert_refused(self.evw_argv(weights=self.write_evw5d(w_unfolded=w)), "finite and non-negative")

    def test_nan_weight(self):
        w = self.d.w.copy()
        w[3] = np.nan
        self.assert_refused(self.evw_argv(weights=self.write_evw5d(w_unfolded=w)), "finite and non-negative")

    def test_row_outside_published_grid(self):
        self.d.pz[299] = 60.0
        R.ROW_PIN = self.d.pin()
        self.assert_refused(self.evw_argv(), "outside the published")

    def test_row_on_a_float32_shifted_edge(self):
        # float32(0.325) = 0.32499998...: below the float64 edge 0.325 (bin 2) but equal to the float32 edge (bin 3).
        self.d.pt[222] = 0.325
        R.ROW_PIN = self.d.pin()
        self.assert_refused(self.evw_argv(), "float32 or float64")

    def test_row_beyond_table(self):
        self.d.rows = np.array([3, 17, 40, 41, 150, 222, 300], dtype="<i8")
        R.ROW_PIN = (7, sha(self.d.rows.tobytes()), "0" * 64)
        self.assert_refused(self.evw_argv(), "beyond the")

    def test_entry_not_position(self):
        e = np.arange(self.d.pt.size, dtype=np.uint32)
        e[[0, 1]] = e[[1, 0]]
        self.assert_refused(self.evw_argv(weights=self.write_evw5d(entry=e)), "entry is not its row position")

    def test_weights_sha_mismatch(self):
        argv = self.evw_argv()
        argv[argv.index("--weights-sha") + 1] = "0" * 64
        self.assert_refused(argv, "not the pinned")

    def test_constants_sha_mismatch(self):
        argv = self.evw_argv()
        argv[argv.index("--constants-sha") + 1] = "1" * 64
        self.assert_refused(argv, "not the pinned")

    def test_dumper_column_refused(self):
        c = self.write_column("lat.npz", self.d.w, n_rows_present=self.d.pt.size - 12, row_set_sha256="a" * 64)
        self.assert_refused(self.ens_argv([c]), "dumper-class member")

    def test_column_rows_present_short_only(self):
        c = self.write_column("c.npz", self.d.w, n_rows_present=self.d.pt.size - 1)
        self.assert_refused(self.ens_argv([c]), "lacks rows of the table")

    def test_table_sha_mismatch(self):
        c = self.write_column("c.npz", self.d.w)
        argv = self.ens_argv([c])
        argv[argv.index("--table-sha") + 1] = "3" * 64
        self.assert_refused(argv, "not the pinned")

    def test_constants_pz_edges(self):
        e = np.array(R.PUB_PZ)
        e[5] = 4.1
        self.assert_refused(self.evw_argv(const=self.write_constants(edges_1=e)), "edges are not the fine grid's")

    def test_column_row_set_differs(self):
        c = self.write_column("c.npz", self.d.w, row_set_sha256="b" * 64)
        self.assert_refused(self.ens_argv([c]), "lacks rows of the table")

    def test_column_entry_digest(self):
        c = self.write_column("c.npz", self.d.w, entry_sha256="c" * 64)
        self.assert_refused(self.ens_argv([c]), "not over this table's rows")

    def test_column_schema(self):
        c = self.write_column("c.npz", self.d.w, schema="ensemble-union/1")
        self.assert_refused(self.ens_argv([c]), "not over this table's rows")

    def test_column_dtype_meta(self):
        n = self.d.pt.size
        es = sha(np.arange(n, dtype=np.uint32).astype("<u4").tobytes())
        meta = {"schema": R.COLUMN_SCHEMA, "n_rows": n, "entry_sha256": es, "row_set_sha256": es,
                "n_rows_present": n, "dtype": "float64"}
        c = self.write_column("c.npz", self.d.w, members={"w": self.d.w.astype("float32"),
                                                          "meta": np.array(json.dumps(meta, sort_keys=True))})
        self.assert_refused(self.ens_argv([c]), "is not its meta's")

    def test_column_members(self):
        c = self.write_column("c.npz", self.d.w, members={"w": self.d.w, "meta": np.array("{}"), "x": np.zeros(1)})
        self.assert_refused(self.ens_argv([c]), "exactly w and meta")

    def test_column_sha_mismatch(self):
        c = self.write_column("c.npz", self.d.w)
        argv = self.ens_argv([c])
        argv[argv.index("--column") + 1] = f"{c}={'2' * 64}"
        self.assert_refused(argv, "not the pinned")

    def test_table_schema(self):
        t = self.write_table(schema="ensemble-column/1")
        c = self.write_column("c.npz", self.d.w)
        self.assert_refused(self.ens_argv([c], table=t), "ensemble-kinematics/1")

    def test_table_entry_digest(self):
        t = self.write_table(entry_sha256="d" * 64)
        c = self.write_column("c.npz", self.d.w)
        self.assert_refused(self.ens_argv([c], table=t), "entry digest differs")

    def test_meta_not_string(self):
        self.assertRaises(R.Refused, R.read_meta, np.zeros(3))

    def test_out_exists(self):
        (self.tmp / "out.json").write_text("x")
        rc, err = self.call(self.evw_argv())
        self.assertEqual(rc, 3)
        self.assertIn("exists", err)
        self.assertEqual((self.tmp / "out.json").read_text(), "x")

    def test_usage_both_sources(self):
        argv = self.evw_argv() + ["--table", "t.npz"]
        rc, _ = self.call(argv)
        self.assertEqual(rc, 2)

    def test_usage_missing_sha(self):
        argv = self.evw_argv()
        i = argv.index("--weights-sha")
        del argv[i:i + 2]
        rc, _ = self.call(argv)
        self.assertEqual(rc, 2)

    def test_column_spec_without_sha(self):
        c = self.write_column("c.npz", self.d.w)
        argv = self.ens_argv([c])
        argv[argv.index("--column") + 1] = str(c)
        self.assert_refused(argv, "PATH=SHA256")


if __name__ == "__main__":
    unittest.main(verbosity=1)
