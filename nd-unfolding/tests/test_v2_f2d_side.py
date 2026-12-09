"""Tests for v2_f2d_side.read_side: a side file built with ensemble_common's own digests passes, and each refusal of
the side-file checks fires (control 10's member and conservation checks; section 7.2, "The union side files")."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_side as sd  # noqa: E402  (first, so the module under test is the one beside these tests)
import v2_f2d_grade as g  # noqa: E402

sys.path.insert(0, str(_ND / "ensemble"))
import ensemble_common as ec  # noqa: E402

FINE_SHAPE = tuple(len(g.FINE[a]) - 1 for a in g.AXES)
CODE = {"ensemble_data.py": "a" * 64, "ensemble_common.py": "b" * 64}


def c16_stand_in() -> np.ndarray:
    """A 16-cell map with Omega's domain (the real map comes from s1_assemble.fine_map with its digests)."""
    idx = g.axis_indices(g.FINE)
    return np.where(g.omega_mask(g.FINE), (idx[0] % 4) * 4 + (idx[1] % 4), -1)


FM = c16_stand_in()


def read(path, digest, prod, mode="saved-reference", **kw):
    return sd.read_side(path, digest, prod, FM, mode, **kw)


def product(seed=0, xtrue=True, meta=None):
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.5, 2.0, FINE_SHAPE)
    x[0, 0, 0, 0, 0] = 0.0                                   # a zero parent
    arrays = {"xsec_flat": x.ravel()}
    if xtrue:
        arrays["xtrue_flat"] = (x * 1.1).ravel()
    arrays["meta"] = np.array(json.dumps(meta or {"writer": "w", "slurm_job": 7, "refinement": {"seconds": 1.5}},
                                         sort_keys=True))
    return arrays


def daughters(fine_flat):
    """Each union bin takes its parent fine bin's density, so the daughters' integrals sum to the parent's."""
    return np.asarray(fine_flat)[g.union_to_fine()].reshape(sd.UNION_SHAPE).astype(np.float64)


def side(prod, meta_field="meta", **over):
    edges = [np.asarray(g.UNION[a], np.float64) for a in g.AXES]
    meta = {"schema": ec.SCHEMA_UNION, "definition": "135",
            "product_identity_sha256": (ec.product_identity_sha256(prod) if meta_field == "meta"
                                        else sd.product_identity(prod, meta_field)),
            "fine_edges_sha256": ec.edges_sha256([g.FINE[a] for a in g.AXES]),
            "union_edges_sha256": ec.edges_sha256(edges), "input_npz_sha256": "0" * 64, "code_sha256": CODE}
    meta.update(over.pop("meta", {}))
    arrays = {f"union_edges_{i}": e for i, e in enumerate(edges)}
    arrays["union_xsec"] = daughters(prod["xsec_flat"])
    if "xtrue_flat" in prod:
        arrays["union_xtrue"] = daughters(prod["xtrue_flat"])
    arrays["meta"] = np.array(json.dumps(meta, sort_keys=True))
    for k, v in over.items():
        if v is None:
            arrays.pop(k)
        else:
            arrays[k] = v
    return arrays


class Side(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.prod = product()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, arrays, name="p.union.npz"):
        buf = io.BytesIO()
        np.savez(buf, **arrays)
        path = self.dir / name
        path.write_bytes(buf.getvalue())
        return path, hashlib.sha256(buf.getvalue()).hexdigest()

    def refuses(self, arrays, prod=None, sha=None):
        path, digest = self.write(arrays)
        with self.assertRaises(sd.SideRefusal):
            read(path, sha or digest, prod or self.prod)

    def test_a_good_side_file_passes(self):
        for xtrue in (True, False):
            prod = product(xtrue=xtrue)
            path, digest = self.write(side(prod))
            out = read(path, digest, prod)
            self.assertEqual(out["sha256"], digest)
            self.assertEqual(set(out["conservation"]), {"union_xsec", "union_xtrue"} if xtrue else {"union_xsec"})
            self.assertTrue(all(c["pass"] and c["zero_ok"] for c in out["conservation"].values()))

    def test_identity_and_digests_equal_ensemble_common(self):
        for seed in range(3):
            prod = product(seed, meta={"a": [1, 2], "slurm_step": 3, "refinement": {"seconds": 2, "n": 4}})
            self.assertEqual(sd.product_identity(prod), ec.product_identity_sha256(prod))
        self.assertEqual(sd.edges_digest(sd.UNION_EDGES), ec.edges_sha256([g.UNION[a] for a in g.AXES]))
        self.assertEqual(sd.PER_RUN, ec.PER_RUN)
        self.assertEqual(sd.SCHEMA, ec.SCHEMA_UNION)

    def test_identity_ignores_only_per_run_fields(self):
        a = product(meta={"writer": "w", "slurm_job": 1, "refinement": {"seconds": 1, "n": 2}})
        b = product(meta={"writer": "w", "slurm_job": 9, "refinement": {"seconds": 5, "n": 2}})
        c = product(meta={"writer": "w", "slurm_job": 1, "refinement": {"seconds": 1, "n": 3}})
        self.assertEqual(sd.product_identity(a), sd.product_identity(b))
        self.assertNotEqual(sd.product_identity(a), sd.product_identity(c))

    def test_paired_with_another_product(self):
        self.refuses(side(product(seed=1)))
        other = dict(self.prod)
        other["xsec_flat"] = other["xsec_flat"].astype(np.float32)          # same values, another dtype
        self.refuses(side(self.prod), prod=other)

    def test_wrong_sha_members_and_pickle(self):
        self.refuses(side(self.prod), sha="0" * 64)
        self.refuses(side(self.prod, union_xtrue=None))
        self.refuses(side(self.prod, extra=np.zeros(1)))
        self.refuses(side(product(xtrue=False)), prod=self.prod)              # the product has xtrue_flat
        good = side(self.prod)
        path, digest = self.write({**good, "meta": np.array(str(good["meta"]), dtype=object)})
        with self.assertRaises(sd.SideRefusal):                 # a pickled meta that would otherwise pass
            read(path, digest, self.prod)

    def test_wrong_edge_member(self):
        e = np.asarray(g.UNION[g.AXES[0]], np.float64).copy()
        e[2] = np.nextafter(e[2], 1.0)
        self.refuses(side(self.prod, union_edges_0=e))
        self.refuses(side(self.prod, union_edges_1=np.asarray(g.UNION[g.AXES[1]], np.float32)))
        self.refuses(side(self.prod, union_edges_0=np.asarray(g.FINE[g.AXES[0]], np.float64)))

    def test_meta_checks(self):
        for over in ({"schema": "ensemble-union/2"}, {"definition": "139"}, {"slurm_job": None},
                     {"refinement": {"seconds": 1.0}}, {"fine_edges_sha256": "0" * 64},
                     {"union_edges_sha256": "0" * 64}, {"product_identity_sha256": None}):
            with self.subTest(over=over):
                self.refuses(side(self.prod, meta=over))
        good = str(side(self.prod)["meta"])
        self.assertTrue(good.startswith("{") and good.endswith("}"))
        bad = side(self.prod)
        bad["meta"] = np.array('{"definition": "139", ' + good[1:])        # a duplicate key whose last value passes
        self.refuses(bad)
        bad["meta"] = np.array(good[:-1] + ', "x": NaN}')                   # NaN beside an otherwise valid meta
        self.refuses(bad)
        bad["meta"] = np.array("[1, 2]")
        self.refuses(bad)

    def test_array_dtype_shape_order_finite(self):
        u = daughters(self.prod["xsec_flat"])
        p32 = dict(self.prod)                                     # float32-exact values: only the dtype differs
        p32["xsec_flat"] = p32["xsec_flat"].astype(np.float32).astype(np.float64)
        u32 = daughters(p32["xsec_flat"]).astype(np.float32)
        self.assertTrue(np.array_equal(u32.astype(np.float64), daughters(p32["xsec_flat"])))
        path, digest = self.write(side(p32))
        read(path, digest, p32)
        self.refuses(side(p32, union_xsec=u32), prod=p32)
        self.refuses(side(self.prod, union_xsec=u.reshape(-1)))
        self.refuses(side(self.prod, union_xsec=np.asfortranarray(u)))
        v = u.copy()
        v[5, 3, 2, 1, 1] = np.inf
        self.refuses(side(self.prod, union_xsec=v))

    def test_conservation(self):
        u = daughters(self.prod["xsec_flat"])
        v = u.copy()
        v[3, 2, 2, 2, 2] *= 1 + 1e-9                            # a parent-conservation miss above 1e-12
        self.refuses(side(self.prod, union_xsec=v))
        w = u.copy()
        w[0, 0, 0, 0, 0] = 1e-300                              # weight under a zero parent
        self.refuses(side(self.prod, union_xsec=w))
        t = daughters(self.prod["xtrue_flat"])
        t[1, 1, 1, 1, 1] *= 1.001
        self.refuses(side(self.prod, union_xtrue=t))
        # moving weight between the two slivers of a split bin conserves the parent: that is C-UNION (b)'s, not this
        s = u.copy()
        i = int(np.searchsorted(g.UNION[g.AXES[0]], 0.07))
        vol = sd.UNION_EDGES[0][i + 1] - sd.UNION_EDGES[0][i], sd.UNION_EDGES[0][i + 2] - sd.UNION_EDGES[0][i + 1]
        s[i, 4, 3, 3, 3] += 0.25 / vol[0]
        s[i + 1, 4, 3, 3, 3] -= 0.25 / vol[1]
        path, digest = self.write(side(self.prod, union_xsec=s))
        self.assertTrue(read(path, digest, self.prod)["conservation"]["union_xsec"]["pass"])

    def test_a_zero_parent_split_into_plus_and_minus_is_refused(self):
        """The read's counterexample: daughters +1 and -1 (equal integrals) under a zero parent sum to zero."""
        prod = product()
        i = int(np.searchsorted(g.FINE[g.AXES[0]], 0.07))              # the fine bin split at 0.075
        x = prod["xsec_flat"].reshape(FINE_SHAPE).copy()
        x[i, 4, 3, 3, 3] = 0.0
        prod["xsec_flat"] = x.ravel()
        s = daughters(prod["xsec_flat"])
        j = int(np.searchsorted(g.UNION[g.AXES[0]], 0.07))
        e = sd.UNION_EDGES[0]
        s[j, 4, 3, 3, 3], s[j + 1, 4, 3, 3, 3] = 1.0 / (e[j + 1] - e[j]), -1.0 / (e[j + 2] - e[j + 1])
        self.assertEqual(s[j, 4, 3, 3, 3] * (e[j + 1] - e[j]) + s[j + 1, 4, 3, 3, 3] * (e[j + 2] - e[j + 1]), 0.0)
        self.refuses(side(prod, union_xsec=s), prod=prod)

    def test_the_16_cell_check_is_applied(self):
        """Signed products whose parents cancel inside each cell: daughters moved by 5e-13 of each parent, with the
        sign of the parent, pass conservation and fail the 16-cell bound."""
        vf = g.volume(g.FINE)
        f = np.zeros(vf.size)
        for c in range(16):                                   # contributions +-10 alternating, each cell about 1
            ks = np.flatnonzero(FM == c)
            f[ks[: 2 * (len(ks) // 2)]] = np.where(np.arange(2 * (len(ks) // 2)) % 2 == 0, 10.0, -10.0)
            f[ks[0]] += 1.0
        prod = product()
        prod["xsec_flat"] = f / vf
        prod["xtrue_flat"] = 2.0 * f / vf
        path, digest = self.write(side(prod))
        out = read(path, digest, prod)
        self.assertTrue(out["c16"]["union_xsec"]["pass"] and out["c16"]["union_xtrue"]["pass"])
        u = daughters(prod["xsec_flat"])
        moved = u * (1 + 5e-13 * np.sign(u))
        self.assertTrue(g.cf_check(moved, prod["xsec_flat"], sd.RTOL)["pass"])
        self.refuses(side(prod, union_xsec=moved), prod=prod)

    def test_mode_and_pins(self):
        man = {"input_manifest_sha256": "c" * 64}
        path, digest = self.write(side(self.prod, meta=man))
        read(path, digest, self.prod, "reference-free")
        with self.assertRaises(sd.SideRefusal):
            read(path, digest, self.prod)                          # saved-reference: the manifest digest is out
        path, digest = self.write(side(self.prod))
        read(path, digest, self.prod)
        for mode in ("reference-free", "reproduction", None):
            with self.subTest(mode=mode), self.assertRaises(sd.SideRefusal):
                read(path, digest, self.prod, mode)
        for over in ({"code_sha256": {}}, {"code_sha256": None}, {"code_sha256": {"w.py": "A" * 64}},
                     {"code_sha256": ["a" * 64]}, {"input_npz_sha256": "0" * 63}, {"table_sha256": 7},
                     {"input_manifest_sha256": "c" * 63}):
            with self.subTest(over=over):
                path, digest = self.write(side(self.prod, meta=over))
                for mode in ("saved-reference", "reference-free"):
                    with self.assertRaises(sd.SideRefusal):
                        read(path, digest, self.prod, mode)
        path, digest = self.write(side(self.prod))
        read(path, digest, self.prod, expect={"input_npz_sha256": "0" * 64, "code_sha256": CODE})
        for expect in ({"input_npz_sha256": "1" * 64}, {"table_sha256": "0" * 64},
                       {"code_sha256": {**CODE, "extra.py": "d" * 64}}):
            with self.subTest(expect=expect), self.assertRaises(sd.SideRefusal):
                read(path, digest, self.prod, expect=expect)


class PeriodTruth(unittest.TestCase):
    """The period-truth writer's metadata is ``meta_json``, parsed (section 3.5): its per-run fields are removed and
    its ``npz`` path stays in the identity."""

    def prod(self, **meta):
        p = product(xtrue=False)
        del p["meta"]
        p["meta_json"] = np.array(json.dumps({"npz": "/a/in.npz", "npz_sha256": "e" * 64, **meta}, sort_keys=True))
        return p

    def test_identity(self):
        a, b, c = self.prod(slurm_job=1), self.prod(slurm_job=2), self.prod(npz_sha256="f" * 64)
        self.assertEqual(sd.product_identity(a, "meta_json"), sd.product_identity(b, "meta_json"))
        self.assertNotEqual(sd.product_identity(a, "meta_json"), sd.product_identity(c, "meta_json"))
        moved = self.prod(slurm_job=1)
        moved["meta_json"] = np.array(str(moved["meta_json"]).replace("/a/in.npz", "/b/in.npz"))
        self.assertNotEqual(sd.product_identity(a, "meta_json"), sd.product_identity(moved, "meta_json"))
        reordered = self.prod(slurm_job=1)
        reordered["meta_json"] = np.array(json.dumps(json.loads(str(a["meta_json"])), sort_keys=False, indent=2))
        self.assertEqual(sd.product_identity(a, "meta_json"), sd.product_identity(reordered, "meta_json"))
        with self.assertRaises(sd.SideRefusal):
            sd.product_identity(a, "metadata")

    def test_read_side(self):
        with tempfile.TemporaryDirectory() as d:
            prod = self.prod(slurm_job=4)
            buf = io.BytesIO()
            np.savez(buf, **side(prod, meta_field="meta_json"))
            path = Path(d) / "t.union.npz"
            path.write_bytes(buf.getvalue())
            digest = hashlib.sha256(buf.getvalue()).hexdigest()
            out = read(path, digest, prod, meta_field="meta_json")
            self.assertEqual(set(out["conservation"]), {"union_xsec"})
            with self.assertRaises(sd.SideRefusal):
                read(path, digest, prod)                           # read as meta: the identity differs


if __name__ == "__main__":
    unittest.main()
