"""Tests for v2_f2d_support.py, on a synthetic npz: the pins, the two controls, the support sums, the ledger, the
stream roots, and that a STOP writes nothing."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
# First: ll5d and others put their own resolved directory at the front of sys.path when imported, so a module imported
# after them comes from that directory, not from _ND (which matters for a mutant copy).
import v2_f2d_support as vs  # noqa: E402,I001
import ll5d  # noqa: E402
import s1_assemble as sa  # noqa: E402
import v2_f2d_grade as g  # noqa: E402

DECL = (_ND.parent / "docs" / "orchestration" / "state" / "measurement-paper" / "5d-community-20261024"
        / "v2-fine2d-closure-20261207" / "DECLARATION.md")


def synthetic_rows(n: int = 60_000, seed: int = 61) -> dict:
    rng = np.random.default_rng(seed)

    def coords():
        cols = []
        for a in g.AXES:
            e = np.asarray(g.UNION[a], float)
            x = rng.uniform(e[0], e[-1] if e[-1] < 10 else e[-2] * 1.5, n)
            hit = rng.random(n) < 0.1
            x[hit] = rng.choice(e, hit.sum())
            cols.append(x)
        return np.stack(cols, axis=1).astype(np.float32)
    # weights large enough that some bins pass the 1000 rule and some do not
    # reco weights below truth weights, so that some bins pass on truth alone (and, with pass_truth above pass_reco,
    # the rule's two sums disagree in both directions somewhere: test_receipt_end_to_end asserts it)
    return {"MCreco": coords(), "MCgen": coords(), "w_reco": rng.random(n) * 330.0, "w_truth": rng.random(n) * 300.0,
            "pass_reco": rng.random(n) < 0.8, "pass_truth": rng.random(n) < 0.9}


class Support(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.rows = synthetic_rows()
        self.npz = self.d / "of_inputs_5d.npz"
        np.savez(self.npz, **self.rows, extra=np.zeros(3))
        self.sha, self.size = vs.sha256_file(self.npz)
        cmap, n = g.s1.coarse_map(g.s1.H2_EDGES)
        reco, truth = g.support_sums(self.rows, g.Binning("H2", "fine", np.asarray(cmap, int), n))
        self.ref = {"inputs": {"npz_sha256": self.sha},
                    "mc": {"H2": {"expected_reco_signal": reco.tolist(), "truth_selected": truth.tolist()}}}
        self.stage1 = self.d / "stage1_inspect.json"
        self.stage1.write_text(json.dumps(self.ref))

    def tearDown(self):
        self.tmp.cleanup()

    def run_ok(self, **kw):
        out = self.d / "receipt.json"
        args = dict(stage1_json=self.stage1, npz_sha256=self.sha, npz_bytes=self.size)
        args.update(kw)
        return vs.run(self.npz, out, **args), out

    def test_receipt_end_to_end(self):
        self.only_reco = self.only_truth = 0
        r, out = self.run_ok()
        self.assertTrue(out.is_file())
        self.assertEqual(json.loads(out.read_text()), json.loads(json.dumps(r)))
        bs = g.binnings(sa.fine_map(g.H2_DEFINITION))
        for name in g.BINNINGS:
            reco, truth = g.support_sums(self.rows, bs[name])
            kept = (reco >= 1000.0) & (truth >= 1000.0)              # independent of g.support
            self.assertEqual(r["K"][name], int(kept.sum()), name)
            self.assertEqual(r["binnings"][name]["tested"], [int(i) for i in np.flatnonzero(kept)])
            self.assertEqual(len(r["binnings"][name]["excluded"]) + r["K"][name], bs[name].n_bins)
            self.only_reco += int(np.sum((reco >= 1000.0) & (truth < 1000.0)))
            self.only_truth += int(np.sum((reco < 1000.0) & (truth >= 1000.0)))
        self.assertGreater(self.only_reco, 0)      # the fixture separates the two sums in both directions
        self.assertGreater(self.only_truth, 0)
        self.assertTrue(0 < sum(r["K"].values()) < sum(b.n_bins for b in bs.values()))
        self.assertEqual(r["controls"]["reproduction"]["worst_relative"], 0.0)
        self.assertEqual(r["inputs"]["npz_sha256"], self.sha)

    def test_ledger_matches_family_list_and_bounds(self):
        r, _ = self.run_ok()
        fams = g.family_list(r["K"], {"50": 50, "N": 2000})
        self.assertEqual(len(r["ledger"]["families"]), len(fams))
        alpha = 0.01 / 17
        self.assertEqual(r["ledger"]["alpha_per_family"], alpha)
        prim50 = sum(1 for f in fams if f.primary and f.branch != "N")
        b = r["ledger"]["counts_and_bounds"]["primary, branch 50"]
        self.assertEqual(b["families"], prim50)
        self.assertEqual(b["union_bound"], min(1.0, prim50 * alpha))
        allN = len(fams)
        self.assertEqual(r["ledger"]["counts_and_bounds"]["both readings, with branch N"]["families"], allN)

    def test_stream_roots_pinned_without_entropy(self):
        r, out = self.run_ok()
        self.assertEqual(len(r["stream_roots"]), len(ll5d.NULL_SEED) * len(g.BINNINGS) * 2)
        e = r["stream_roots"][5]
        root = g.stream_root(ll5d.NULL_SEED[e["key"]], e["binning_index"], e["branch_index"])
        self.assertEqual(e["state_sha256"],
                         hashlib.sha256(root.generate_state(8, np.uint32).tobytes()).hexdigest())
        text = out.read_text()
        for v in ll5d.NULL_SEED.values():
            self.assertNotIn(str(v), text)
        self.assertEqual(vs.seed_tokens(text), [])

    def test_seed_pattern_is_the_census_pattern(self):
        import ast
        tree = ast.parse((Path(__file__).resolve().parent / "test_ll5d.py").read_text())
        census = [n.value.value for n in tree.body if isinstance(n, ast.Assign)
                  and any(getattr(t, "id", None) == "SEED_PATTERN" for t in n.targets)]
        self.assertEqual(census, [vs.SEED_PATTERN])
        self.assertEqual(vs.seed_tokens('{"rows": 4751234, "x": 4751234.5, "y": 14751234}'), ["4751234"])

    def test_a_seed_range_integer_refuses_the_receipt(self):
        real = vs.ledger

        def planted(K):
            out = real(K)
            out["planted"] = 4_761_234
            return out
        with mock.patch.object(vs, "ledger", planted):
            self.assert_stop_writes_nothing()

    def test_refuses_existing_out(self):
        out = self.d / "receipt.json"
        out.write_text("x")
        with self.assertRaises(g.Refusal):
            vs.run(self.npz, out, stage1_json=self.stage1, npz_sha256=self.sha, npz_bytes=self.size)
        self.assertEqual(out.read_text(), "x")

    def assert_stop_writes_nothing(self, **kw):
        out = self.d / "receipt.json"
        args = dict(stage1_json=self.stage1, npz_sha256=self.sha, npz_bytes=self.size)
        args.update(kw)
        with self.assertRaises(g.Refusal):
            vs.run(self.npz, out, **args)
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), sorted(["of_inputs_5d.npz", "stage1_inspect.json"]))

    def test_pins(self):
        # the reference names the same (wrong) pin, so only the file's own hash can catch it
        self.ref["inputs"]["npz_sha256"] = "0" * 64
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_sha256="0" * 64)
        self.ref["inputs"]["npz_sha256"] = self.sha
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_bytes=self.size + 1)

    def test_reference_from_another_npz(self):
        self.ref["inputs"]["npz_sha256"] = "f" * 64
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing()

    def test_reproduction_miss(self):
        self.ref["mc"]["H2"]["truth_selected"][7] *= 1 + 1e-10
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing()

    def test_indexer_mismatch(self):
        """fine_index is used only by the control, so a disagreement there can be caught by the control alone."""
        real = vs.s1.fine_index

        def shifted(coords):
            out = real(coords).copy()
            out[0] = out[0] + 1 if out[0] >= 0 else 0
            return out
        with mock.patch.object(vs.s1, "fine_index", shifted):
            self.assert_stop_writes_nothing()

    def test_missing_key_and_bad_shape(self):
        np.savez(self.npz, **{k: v for k, v in self.rows.items() if k != "pass_truth"})
        sha, size = vs.sha256_file(self.npz)
        self.ref["inputs"]["npz_sha256"] = sha
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_sha256=sha, npz_bytes=size)
        rows = dict(self.rows, w_reco=self.rows["w_reco"][:-1])
        np.savez(self.npz, **rows)
        sha, size = vs.sha256_file(self.npz)
        self.ref["inputs"]["npz_sha256"] = sha
        self.stage1.write_text(json.dumps(self.ref))
        self.assert_stop_writes_nothing(npz_sha256=sha, npz_bytes=size)

    def test_main_rc(self):
        out = self.d / "r.json"
        self.assertEqual(vs.main(["--npz", str(self.npz), "--out", str(out)]), 2)   # real pins: STOP
        self.assertFalse(out.exists())


class Pins(unittest.TestCase):
    def test_pins_equal_the_declaration(self):
        text = DECL.read_text()
        self.assertIn(f"Its sha256 is `{vs.NPZ_SHA256}`, and it has {vs.NPZ_BYTES:,} B.", text)

    def test_reference_is_the_committed_stage1_json(self):
        ref = json.loads(vs.STAGE1_JSON.read_text())
        self.assertEqual(ref["inputs"]["npz_sha256"], vs.NPZ_SHA256)
        self.assertEqual(len(ref["mc"]["H2"]["expected_reco_signal"]), 32)


if __name__ == "__main__":
    unittest.main()
