#!/usr/bin/env python3
"""Unit tests for recompute.py v2: the product read (allow-list, pin, identity, strict-A), the meta checks per producer
kind, and the recorded-code checks. Synthetic products in a temporary directory; the real replay.json.

Run: python3 -I test_recompute.py        (RECOMPUTE_PATH=<copy> for the mutant receipt)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("recompute", os.environ.get("RECOMPUTE_PATH", HERE / "recompute.py"))
RC = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RC)
REPLAY = json.loads((HERE / "replay.json").read_text())
SK = lambda s: (s * 0x9E3779B1 + 0x5C5C) % (2**61 - 1)   # noqa: E731  s5c_pseudo.split_key_for, as committed
NPZ = REPLAY["input_npz_sha256"]
CODE_OK = {k: [d for d in v if d not in REPLAY["code_refused"].get(k, [])][0]
           for k, v in REPLAY["code_versions"].items() if k in ("s5n_pseudo.py", "s5c_pseudo.py", "xsec_nd.py")}
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())


def meta_s5n(truth="W1", **kw):
    e = REPLAY["truths"][truth]
    m = {"truth": e["truth"], "amplitude": e["amplitude"], "eavail_ratio_sha256": e["eavail_ratio_sha256"],
         "pseudo_seed": 803000, "split_key": SK(803000), "input_npz_sha256": NPZ, "code_sha256": dict(CODE_OK)}
    m.update(kw)
    return m


def meta_hyp(truth="A7_nuwro", **kw):
    m = {"hypothesis": {"sha256": REPLAY["truths"][truth]["hypothesis_sha256"]}, "alternative": None,
         "nuisance_draw": None, "pseudo_seed": 970003, "split_key": SK(970003), "input_npz_sha256": NPZ,
         "code_sha256": dict(CODE_OK)}
    m.update(kw)
    return m


class TestRead(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.d = Path(self.td.name)
        self.x = np.linspace(0, 1, RC.N_FINE)

    def product(self, name="p.npz", meta=None, drop=None):
        p = self.d / name
        arrays = {"xtrue_flat": self.x, "xsec_flat": self.x * 2, "meta": json.dumps(meta or meta_s5n()),
                  "r_cell": np.ones(3)}
        if drop:
            arrays.pop(drop)
        np.savez_compressed(p, **arrays)
        return p, hashlib.sha256(p.read_bytes()).hexdigest()

    def test_reads_only_allowed_members(self):
        p, s = self.product()
        opened = []
        keep = zipfile.ZipFile.open
        try:
            zipfile.ZipFile.open = lambda zf, name, *a, **k: opened.append(name) or keep(zf, name, *a, **k)
            x, meta = RC.read_product(str(p), s, False)
        finally:
            zipfile.ZipFile.open = keep
        self.assertEqual(sorted(opened), ["meta.npy", "xtrue_flat.npy"])
        np.testing.assert_array_equal(x, self.x)
        self.assertEqual(meta["truth"], "eavail_shape")

    def test_pin_and_missing(self):
        p, _ = self.product()
        with self.assertRaisesRegex(RC.Refusal, "!= pin"):
            RC.read_product(str(p), "0" * 64, False)
        p, s = self.product("q.npz", drop="meta")
        with self.assertRaisesRegex(RC.Refusal, "has no meta"):
            RC.read_product(str(p), s, False)
        with self.assertRaises(FileNotFoundError):
            RC.read_product(str(self.d / "gone.npz"), "0" * 64, False)

    def test_strict(self):
        p, s = self.product()
        keep = RC.O_NOATIME
        try:
            RC.O_NOATIME = 0
            with self.assertRaisesRegex(RC.Refusal, "O_NOATIME is not available"):
                RC.read_product(str(p), s, True)
            RC.O_NOATIME = os.O_CLOEXEC
            os.link(p, self.d / "hard.npz")
            with self.assertRaisesRegex(RC.Refusal, "st_nlink 2"):
                RC.read_product(str(p), s, True)
            os.unlink(self.d / "hard.npz")
            real = os.open

            def deny(path, flags, *a):
                if flags & RC.O_NOATIME:
                    raise PermissionError("EPERM")
                return real(path, flags, *a)
            os.open = deny
            try:
                with self.assertRaisesRegex(RC.Refusal, "O_NOATIME refused"):
                    RC.read_product(str(p), s, True)
                RC.read_product(str(p), s, False)             # a plain row falls back
            finally:
                os.open = real
        finally:
            RC.O_NOATIME = keep

    def _bumped(self, attr, after_first):
        class St:
            def __init__(self, st, bump):
                self._st, self._b = st, bump

            def __getattr__(self, k):
                v = getattr(self._st, k)
                return v + 1 if (k == attr and self._b) else v
        calls = []

        def wrap(real):
            def f(x):
                calls.append(1)
                return St(real(x), len(calls) > 1 if after_first else True)
            return f
        return wrap

    def test_fstat_must_equal_lstat(self):
        p, s = self.product()
        real = RC.os.fstat
        try:
            RC.os.fstat = self._bumped("st_ino", False)(real)
            with self.assertRaisesRegex(RC.Refusal, "fstat differs"):
                RC.read_product(str(p), s, False)
        finally:
            RC.os.fstat = real

    def test_identity_after_and_strict_atime(self):
        p, s = self.product()
        real = RC.os.lstat
        keep = RC.O_NOATIME
        try:
            RC.os.lstat = self._bumped("st_mtime_ns", True)(real)
            with self.assertRaisesRegex(RC.Refusal, "identity changed during the read"):
                RC.read_product(str(p), s, False)
            RC.os.lstat = self._bumped("st_atime_ns", True)(real)
            RC.O_NOATIME = os.O_CLOEXEC
            with self.assertRaisesRegex(RC.Refusal, "st_atime_ns changed"):
                RC.read_product(str(p), s, True)
            RC.read_product(str(p), s, False)          # a plain row does not check atime
        finally:
            RC.os.lstat = real
            RC.O_NOATIME = keep

    def test_length_and_finite(self):
        self.x = np.linspace(0, 1, RC.N_FINE + 1)
        p, s = self.product("long.npz")
        with self.assertRaisesRegex(RC.Refusal, "shape"):
            RC.read_product(str(p), s, False)
        self.x = np.linspace(0, 1, RC.N_FINE)
        self.x[7] = np.nan
        p, s = self.product("nan.npz")
        with self.assertRaisesRegex(RC.Refusal, "not finite"):
            RC.read_product(str(p), s, False)

    def test_symlink_refused(self):
        p, s = self.product()
        (self.d / "l.npz").symlink_to(p)
        with self.assertRaisesRegex(RC.Refusal, "not a regular file"):
            RC.read_product(str(self.d / "l.npz"), s, False)


class TestMeta(unittest.TestCase):
    def test_s5n_ok_and_each_field(self):
        self.assertEqual(RC.check_meta("W1", meta_s5n(), REPLAY, SK, 803000), (803000, SK(803000)))
        for k, v in (("truth", "nominal"), ("amplitude", 0.5), ("eavail_ratio_sha256", "0" * 64)):
            with self.subTest(k=k), self.assertRaisesRegex(RC.Refusal, f"meta {k}"):
                RC.check_meta("W1", meta_s5n(**{k: v}), REPLAY, SK, 803000)

    def test_seed_tied_to_row_and_block(self):
        with self.assertRaisesRegex(RC.Refusal, "not the readset row's seed"):
            RC.check_meta("W1", meta_s5n(), REPLAY, SK, 803001)          # a self-consistent wrong seed
        with self.assertRaisesRegex(RC.Refusal, "not the readset row's seed"):
            RC.check_meta("W1", meta_s5n(), REPLAY, SK, None)
        with self.assertRaisesRegex(RC.Refusal, "outside FD-F0's block 803000-803019"):
            RC.check_meta("W1", meta_s5n(pseudo_seed=803020, split_key=SK(803020)), REPLAY, SK, 803020)
        self.assertEqual(RC.file_seed("/x/eavail_shape_a1_s803007.npz"), 803007)
        self.assertIsNone(RC.file_seed("/x/L-5D-PV_e_closure_nuwro.npz"))

    def test_split_key_and_npz(self):
        with self.assertRaisesRegex(RC.Refusal, "split_key"):
            RC.check_meta("W1", meta_s5n(split_key=SK(803000) + 1), REPLAY, SK, 803000)
        with self.assertRaisesRegex(RC.Refusal, "input_npz_sha256"):
            RC.check_meta("W1", meta_s5n(input_npz_sha256="0" * 64), REPLAY, SK, 803000)

    def test_hypothesis(self):
        self.assertEqual(RC.check_meta("A7_nuwro", meta_hyp(), REPLAY, SK, 970003)[0], 970003)
        with self.assertRaisesRegex(RC.Refusal, "hypothesis sha256"):
            RC.check_meta("A7_nuwro", meta_hyp(hypothesis={"sha256": "0" * 64}), REPLAY, SK, 970003)
        with self.assertRaisesRegex(RC.Refusal, "alternative or a nuisance"):
            RC.check_meta("A7_nuwro", meta_hyp(alternative={"truth": "x"}), REPLAY, SK, 970003)
        with self.assertRaisesRegex(RC.Refusal, "alternative or a nuisance"):
            RC.check_meta("A7_nuwro", meta_hyp(nuisance_draw={"flux": 3}), REPLAY, SK, 970003)
        with self.assertRaisesRegex(RC.Refusal, "outside"):
            RC.check_meta("A7_nuwro", meta_hyp(pseudo_seed=970016, split_key=SK(970016)), REPLAY, SK, 970016)

    def test_pvl(self):
        e = REPLAY["truths"]["closure_nuwro"]
        ok = {"closure": True, "ratio_sha256": e["ratio_sha256"], "input_npz_sha256": NPZ}
        self.assertEqual(RC.check_meta("closure_nuwro", ok, REPLAY, SK), (None, None))
        with self.assertRaisesRegex(RC.Refusal, "pinned closure"):
            RC.check_meta("closure_nuwro", dict(ok, ratio_sha256="0" * 64), REPLAY, SK)
        with self.assertRaisesRegex(RC.Refusal, "pinned closure"):
            RC.check_meta("closure_nuwro", dict(ok, closure=False), REPLAY, SK)


class TestCode(unittest.TestCase):
    def test_known_versions_pass_and_skip_non_digests(self):
        m = {"code_sha256": dict(CODE_OK, versions={"numpy": "1.26"})}
        self.assertEqual(RC.check_code(m, REPLAY, "W1"), sorted(CODE_OK))

    def test_candidate_r_meta_passes(self):
        """B1: s5e_candidate's non-digest entries ("candidate": "R", its override) are skipped, not refused."""
        cand = REPLAY["code_versions"]["s5e_candidate.py"][0]
        deform = REPLAY["code_versions"]["s5e_deform.py"][0]
        m = {"code_sha256": dict(CODE_OK, candidate="R", candidate_refine_override={"n_estimators": 400,
                                 "num_leaves": 31}, **{"s5e_candidate.py": cand, "s5e_deform.py": deform})}
        self.assertEqual(RC.check_code(m, REPLAY, "W2"), sorted(list(CODE_OK) + ["s5e_candidate.py", "s5e_deform.py"]))

    def test_required_digests_per_kind(self):
        with self.assertRaisesRegex(RC.Refusal, r"lacks the required \['s5e_deform.py'\]"):
            RC.check_code({"code_sha256": dict(CODE_OK)}, REPLAY, "W2")
        with self.assertRaisesRegex(RC.Refusal, r"lacks the required \['s5p_nullexp.py'\]"):
            RC.check_code({"code_sha256": dict(CODE_OK)}, REPLAY, "A7_genie_cv")
        with self.assertRaisesRegex(RC.Refusal, "lacks the required"):
            RC.check_code({"code_sha256": {"versions": {"numpy": "1"}}}, REPLAY, "W1")
        with self.assertRaisesRegex(RC.Refusal, "pvl_lib.py"):
            RC.check_code({"code_sha256": {"xsec_nd.py": CODE_OK["xsec_nd.py"]}}, REPLAY, "closure_nuwro")

    def test_py_entry_must_be_a_digest(self):
        with self.assertRaisesRegex(RC.Refusal, "is not a sha256"):
            RC.check_code({"code_sha256": dict(CODE_OK, **{"s5n_pseudo.py": "R"})}, REPLAY, "W1")

    def test_unknown_unresolvable_refused(self):
        with self.assertRaisesRegex(RC.Refusal, "no code_sha256"):
            RC.check_code({}, REPLAY, "W1")
        with self.assertRaisesRegex(RC.Refusal, "not a known producer file"):
            RC.check_code({"code_sha256": {"mystery.py": "0" * 64}}, REPLAY, "W1")
        with self.assertRaisesRegex(RC.Refusal, "resolves to no git version"):
            RC.check_code({"code_sha256": {"s5n_pseudo.py": "0" * 64}}, REPLAY, "W1")
        for name, bad in REPLAY["code_refused"].items():
            for digest in bad:
                with self.subTest(name=name), self.assertRaisesRegex(RC.Refusal, "refused version"):
                    RC.check_code({"code_sha256": {name: digest}}, REPLAY, "W1")

    def test_refused_versions_are_the_expected_ones(self):
        self.assertEqual(len(REPLAY["code_refused"]["s5c_pseudo.py"]), 1)
        self.assertEqual(len(REPLAY["code_refused"]["s5p_nullexp.py"]), 1)


class TestPairedGuards(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("a0n_truth", HERE / "a0n_truth.py")
        self.T = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.T)
        self.fmap = list(np.frombuffer((HERE / "fine_map_int32le.bin").read_bytes(), "<i4"))
        self.vol = list(np.frombuffer((HERE / "fine_volume_f64le.bin").read_bytes(), "<f8"))
        self.x = np.linspace(1, 2, RC.N_FINE)

    def test_pass_and_guards(self):
        self.assertEqual(RC.paired(self.T, self.x, self.x.copy(), self.fmap, self.vol)["verdict"], "PASS")
        with self.assertRaisesRegex(RC.Refusal, "shapes"):
            RC.paired(self.T, np.append(self.x, 0.0), self.x, self.fmap, self.vol)
        bad = self.x.copy()
        bad[3] = np.inf
        with self.assertRaisesRegex(RC.Refusal, "not finite"):
            RC.paired(self.T, self.x, bad, self.fmap, self.vol)

    def test_canary_stop(self):
        self.assertFalse(RC.canary_stop({"W1": "PASS", "A7_nuwro": "PASS"}))
        self.assertTrue(RC.canary_stop({"W1": "PASS", "A7_nuwro": "FAIL"}))
        self.assertTrue(RC.canary_stop({"W1": "REFUSED"}))


class TestInputsPin(unittest.TestCase):
    def test_unpinned_npz_refused_pinned_loads(self):
        P = RC.producers(REPO)
        import s5p_stage1_inspect as s5p
        with tempfile.TemporaryDirectory() as t:
            npz = Path(t) / "in.npz"
            edges = [np.asarray(s5p.FINE[a], float) for a in s5p.AXES]
            n = 10
            arrays = {"MCgen": np.zeros((n, 5), np.float32), "MCreco": np.zeros((n, 5), np.float32),
                      "measured": np.zeros((2, 5)), "pass_reco": np.ones(n, bool), "pass_truth": np.ones(n, bool),
                      "w_truth": np.ones(n), "w_reco": np.ones(n), "measured_weights": np.ones(2),
                      "denom_nd": np.ones(1), "flux": np.ones(1), "data_pot": np.float64(1), "n_nucleons": np.float64(1),
                      "nedges": np.int64(5), "axes": np.array(["eavail", "q3", "W"])}
            arrays.update({f"edges_{i}": e for i, e in enumerate(edges)})
            np.savez(npz, **arrays)
            pin = hashlib.sha256(npz.read_bytes()).hexdigest()
            with self.assertRaisesRegex(RC.Refusal, "is not the pinned"):
                RC.load_inputs(P, npz, "0" * 64)
            inputs, names = RC.load_inputs(P, npz, pin)
            self.assertEqual(names, ("pt", "pz", "eavail", "q3", "W"))
            self.assertEqual(inputs["MCgen"].shape, (n, 5))


class TestRatio(unittest.TestCase):
    def test_load_ratio_checks_digest(self):
        repo = REPO
        for t in ("W1", "W2", "W3", "stage0c_gibuu", "A7_genie_cv", "closure_nuwro"):
            self.assertIsInstance(RC.load_ratio(repo, REPLAY["truths"][t]), dict)
        self.assertIsNone(RC.load_ratio(repo, REPLAY["truths"]["nominal"]))
        with self.assertRaisesRegex(RC.Refusal, "is not"):
            RC.load_ratio(repo, dict(REPLAY["truths"]["W1"], eavail_ratio_sha256="0" * 64))


if __name__ == "__main__":
    unittest.main(verbosity=2)
