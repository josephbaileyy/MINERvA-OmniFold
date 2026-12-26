"""Synthetic-bank tests for the missed-event CLI."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from io import StringIO
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import miss_map as mm  # noqa: E402


class MissMapTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.bank = self.root / "bank"
        self.bank.mkdir()
        self.manifest = self.root / "inputs.json"
        self.out = self.root / "out"
        self.playlists = {"1A": 4, "1B": 4}
        self.gen = np.array([
            [+0.0, 3, 0.1, 0.5, 1],
            [-0.0, 3, 0.1, 0.5, 1],
            [0.2, 3, 0.1, 0.5, 1],
            [0.8, 3, 0.1, 0.5, 2],
            [+0.0, 3, 0.1, 0.5, 1],
            [0.9, 3, 0.2, 2.2, 1],
            [4.5, 60, 100, 100, 100],
            [0.2, 3, 0.2, 2.2, 1],
        ], dtype=np.float32)
        self.order = np.array([2, 0, 3, 1, 6, 7, 5, 4])
        self.partner = np.argsort(self.order)
        self.missed = np.array([False, False, True, True, False, False, True, True])
        # Row 1 was seen by the reconstruction loop but failed the reconstruction cuts.
        self.passed = np.array([True, False, False, False, True, True, False, False])
        self.truth_selected = np.ones(len(self.gen), dtype=bool)
        self.edges = [np.array(mm.FINE[axis]) for axis in mm.AXES]
        self.cv = self.bank / "cv.npz"
        central = np.array([2, 3, 5, 7, 11, np.nan, 17, 19], dtype=np.float32)
        flux = np.array([4, 6, 10, 14, 22, np.inf, 34, 38], dtype=np.float32)
        model = np.array([8, 3, 5, 21, 11, -np.inf, 0, 19], dtype=np.float32)
        self.pairs = {
            mm.CENTRAL: (central, central[self.order]),
            "Flux_0": (np.where(self.missed, central, flux), flux[self.order]),
            "Model_0": (np.where(self.missed, central, model), model[self.order]),
        }

    def write_cv(self, **replacements):
        payload = {
            "MCgen": self.gen,
            "pass_reco": self.passed,
            "pass_truth": self.truth_selected,
            # Loading this member with allow_pickle=False would fail.
            "measured": np.array([object()], dtype=object),
            **dict(zip(mm.TRUTH_KEYS, self.gen[self.order].T)),
            **{f"edges_{i}": edge for i, edge in enumerate(self.edges)},
        }
        np.savez(self.cv, **(payload | replacements))

    def write_bank(self, **cv_replacements):
        self.write_cv(**cv_replacements)
        for name, (wt, tdw) in self.pairs.items():
            np.save(self.bank / f"{name}_wt.npy", wt)
            np.save(self.bank / f"{name}_tdw.npy", tdw)
        self.write_manifest()

    def write_manifest(self, omit=()):
        listing = {"schema": "test", "inputs": [
            {"name": f"bank_v2/{p.name}", "sha256": mm.sha256(p)}
            for p in sorted(self.bank.iterdir()) if p.name not in omit
        ]}
        self.manifest.write_text(json.dumps(listing), encoding="utf-8")

    def expected(self, **changes):
        return {
            "MANIFEST_SHA256": mm.sha256(self.manifest),
            "PLAYLIST_ROWS": self.playlists,
            "EXPECTED_MISSED": int(self.missed.sum()),
            "EXPECTED_VARIATIONS": len(self.pairs),
            **changes,
        }

    def arguments(self):
        return [
            "--bank", str(self.bank), "--manifest", str(self.manifest),
            "--out", str(self.out), "--workers", "2",
        ]

    def cli(self, **changes):
        stderr = StringIO()
        with patch.multiple(mm, **self.expected(**changes)), redirect_stderr(stderr):
            status = mm.main(self.arguments())
        return status, stderr.getvalue()

    def report(self):
        return json.loads((self.out / "report.json").read_text(encoding="utf-8"))

    def assert_refused(self, message, **changes):
        status, stderr = self.cli(**changes)
        self.assertNotEqual(status, 0)
        self.assertIn(message, stderr)
        self.assertFalse((self.out / "miss_map.npz").exists())

    def test_full_command_outputs_bijection_and_completeness(self):
        for i in range(mm.EXPECTED_VARIATIONS - len(self.pairs)):
            self.pairs[f"Toy_{i:03d}"] = self.pairs[mm.CENTRAL]
        self.write_bank()
        expected = self.expected()
        del expected["EXPECTED_VARIATIONS"]
        # Exercise the real argv parsing and entry point in a fresh Python process.
        bootstrap = (
            "import sys; "
            f"sys.path.insert(0, {str(HERE)!r}); "
            "import miss_map; "
            f"vars(miss_map).update({expected!r}); "
            "sys.exit(miss_map.main())"
        )
        proc = subprocess.run([sys.executable, "-B", "-c", bootstrap, *self.arguments()],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual({p.name for p in self.out.iterdir()}, {"miss_map.npz", "report.json"})
        map_path = self.out / "miss_map.npz"
        with np.load(map_path, allow_pickle=False) as result:
            self.assertEqual(set(result.files), {"truth_row", "missed"})
            partner = result["truth_row"]
            self.assertTrue(np.issubdtype(partner.dtype, np.integer))
            np.testing.assert_array_equal(partner, self.partner)
            np.testing.assert_array_equal(np.sort(partner), np.arange(len(self.gen)))
            np.testing.assert_array_equal(partner // 4, np.arange(len(self.gen)) // 4)
            np.testing.assert_array_equal(self.gen[self.order][partner].view(np.uint32), self.gen.view(np.uint32))
            self.assertEqual(result["missed"].dtype, np.dtype(bool))
            np.testing.assert_array_equal(result["missed"], self.missed)

        report = self.report()
        self.assertTrue(report["passed"])
        self.assertEqual(report["rows"], len(self.gen))
        self.assertEqual(report["missed"], int(self.missed.sum()))
        self.assertEqual(report["playlists"], {p: {"rows": 4, "missed": 2} for p in self.playlists})
        files = (Path(mm.__file__), self.cv, map_path)
        self.assertEqual(report["sha256"], {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
        self.assertEqual(set(report["variations"]), set(self.pairs))
        for tag in self.pairs:
            if tag.startswith("Toy_"):
                self.assertEqual(report["variations"][tag], report["variations"][mm.CENTRAL])
        regions = mm.fine_map(mm.H2_DEFINITION)
        for tag, expected_changes in ((mm.CENTRAL, 0), ("Flux_0", 4), ("Model_0", 2)):
            with self.subTest(tag=tag):
                variation = report["variations"][tag]
                self.assertTrue(variation["passed"])
                self.assertTrue(all(variation["checks"].values()))
                self.assertEqual(variation["missed_weights_changed"], expected_changes)
                wt, tdw = self.pairs[tag]
                corrected = np.where(self.missed, tdw[self.partner], wt)
                denominator = self.histogram(self.gen[self.order], tdw)
                for stage, weights in (("before", wt), ("after", corrected)):
                    hist = self.histogram(self.gen, weights)
                    summary = variation[stage]
                    occupied = denominator != 0
                    self.assertAlmostEqual(summary["global"], hist.sum() / denominator.sum())
                    self.assertAlmostEqual(summary["max_cell_deviation"],
                                           np.max(np.abs(hist[occupied] / denominator[occupied] - 1)))
                    self.assertEqual(set(summary["regions"]), {f"R{i:02d}" for i in range(16)})
                    for i in range(16):
                        den = denominator[regions == i].sum()
                        expected = hist[regions == i].sum() / den if den else None
                        self.assertEqual(summary["regions"][f"R{i:02d}"], expected)
                self.assertLessEqual(variation["after"]["max_cell_deviation"], 1e-6)

    def histogram(self, values, weights):
        finite_weights = np.where(np.isfinite(weights), weights, 0)
        return np.histogramdd(values, bins=self.edges, weights=finite_weights)[0].ravel()

    def test_duplicate_rows_are_counted_by_playlist_and_refused(self):
        self.gen[1:3] = self.gen[0]
        self.gen[7] = self.gen[6]
        self.write_bank()
        status, stderr = self.cli()
        self.assertNotEqual(status, 0)
        self.assertIn("indistinguishable", stderr)
        self.assertIn("1A: signal=3, truth=3", stderr)
        self.assertIn("1B: signal=2, truth=2", stderr)
        self.assertFalse(self.out.exists())

    def test_one_sided_duplicate_is_refused(self):
        self.write_bank()
        self.gen[2] = self.gen[1]
        with np.load(self.cv, allow_pickle=False) as cv:
            truth_col = cv[mm.TRUTH_KEYS[0]]
        self.write_cv(**{mm.TRUTH_KEYS[0]: truth_col})
        self.write_manifest()
        self.assert_refused("1A: signal=2, truth=0")

    def test_signed_zero_bit_mismatch_is_refused(self):
        # Row 3 becomes +0 in signal and -0 in truth, without creating a duplicate.
        self.gen[3, 0] = 0.0
        truth_pt = self.gen[self.order, 0].copy()
        truth_pt[self.partner[3]] = -0.0
        self.write_bank(td_pt=truth_pt)
        self.assert_refused("bit patterns differ by playlist: 1A")

    def test_global_multiset_cannot_hide_cross_playlist_mismatch(self):
        order = self.order.copy()
        order[[0, 4]] = order[[4, 0]]
        self.write_bank(**dict(zip(mm.TRUTH_KEYS, self.gen[order].T)))
        self.assert_refused("bit patterns differ by playlist: 1A, 1B")

    def test_coordinate_nan_payload_is_part_of_the_key(self):
        signal = self.gen.copy()
        signal.view(np.uint32)[2, 4] = 0x7FC00001
        truth = signal[self.order].copy()
        with ThreadPoolExecutor(max_workers=2) as pool:
            blocks = mm.slices(self.playlists)
            np.testing.assert_array_equal(mm.match_rows(signal, tuple(truth.T), blocks, pool), self.partner)
            truth.view(np.uint32)[self.partner[2], 4] = 0x7FC00002
            with self.assertRaisesRegex(ValueError, "bit patterns differ"):
                mm.match_rows(signal, tuple(truth.T), blocks, pool)

    def test_row_counts_and_types(self):
        wt, tdw = self.pairs["Model_0"]
        for replacement, message in (
            ({"MCgen": self.gen[:-1]}, "MCgen: expected shape"),
            ({"td_w": self.gen[:-1, 4]}, "td_w: expected shape"),
            ({"MCgen": self.gen.astype(np.float64)}, "MCgen: expected float32"),
            ({"pass_reco": self.passed.astype(np.uint8)}, "pass_reco: expected"),
            ({"pass_truth": np.zeros_like(self.truth_selected)}, "pass_truth: all signal rows"),
            ({"edges_3": self.edges[3] + 0.1}, "grid edges for q3"),
        ):
            with self.subTest(message=message):
                self.write_bank(**replacement)
                self.assert_refused(message)
        self.pairs["Model_0"] = (wt[:-1], tdw)
        self.write_bank()
        self.assert_refused("Model_0_wt.npy: expected shape")
        self.pairs["Model_0"] = (wt, tdw.astype(np.float64))
        self.write_bank()
        self.assert_refused("Model_0_tdw.npy: expected float32")

    def test_wrong_total_and_interior_miss_are_refused(self):
        self.write_bank()
        self.assert_refused("missed count or suffix position", EXPECTED_MISSED=6)
        self.passed[3] = True
        self.write_bank()
        self.assert_refused("missed count or suffix position")

    def test_unresolved_suffix_boundaries_are_refused(self):
        self.passed[:] = False
        self.pairs = {mm.CENTRAL: self.pairs[mm.CENTRAL]}
        self.write_bank()
        self.assert_refused("suffix boundaries are ambiguous")

    def test_changed_missed_weight_must_have_been_stored_at_cv(self):
        self.pairs["Model_0"][0][2] = 99
        self.write_bank()
        self.assert_refused("Checks failed for Model_0")
        variation = self.report()["variations"]["Model_0"]
        self.assertFalse(variation["passed"])
        self.assertFalse(variation["checks"]["missed_weights_are_central"])
        self.assertFalse(self.report()["passed"])

    def test_central_and_seen_weights_must_agree_with_their_partners(self):
        self.pairs[mm.CENTRAL][1][self.partner[2]] *= 2
        # A seen row with only one non-finite weight must also fail.
        self.pairs["Model_0"][1][self.partner[5]] = 1
        self.write_bank()
        self.assert_refused("Checks failed for EtaNCEL_0, Model_0")
        for tag in (mm.CENTRAL, "Model_0"):
            self.assertFalse(self.report()["variations"][tag]["checks"]["matched_weights"])

    def test_relative_tolerance_without_an_absolute_floor(self):
        reference = np.array([1, 1, 1e-25, 0, np.nan, np.inf, -np.inf], dtype=np.float32)
        signal = np.array([1 + 2**-22, 1 + 3 * 2**-23, 2e-25, 1e-45, -np.inf, np.nan, 0],
                          dtype=np.float32)
        np.testing.assert_array_equal(mm.equal_weights(signal, reference, mm.WEIGHT_RTOL),
                                      [True, False, False, False, True, True, False])

    def test_completeness_is_enforced_cell_by_cell_after_correction(self):
        # A tolerated row difference can dominate a small net cell denominator.
        wt, tdw = self.pairs["Model_0"]
        wt[[0, 1, 4]] = [1 + 2**-23, -1 + 2**-23, 0]
        tdw[self.partner[[0, 1, 4]]] = [1, -1 + 2**-23, 0]
        self.write_bank()
        self.assert_refused("Checks failed for Model_0")
        variation = self.report()["variations"]["Model_0"]
        self.assertTrue(variation["checks"]["matched_weights"])
        self.assertTrue(variation["checks"]["missed_weights_are_central"])
        self.assertFalse(variation["checks"]["cell_completeness"])
        self.assertEqual(variation["after"]["max_cell_deviation"], 1.0)
        self.assertAlmostEqual(variation["after"]["global"], 1.0, places=7)

    def test_manifest_and_bank_files_are_verified(self):
        self.write_bank()
        self.assert_refused("manifest sha256 mismatch", MANIFEST_SHA256="0" * 64)
        for name in ("cv.npz", "Flux_0_wt.npy", "Model_0_tdw.npy"):
            with self.subTest(name=name):
                path = self.bank / name
                original = path.read_bytes()
                path.write_bytes(original + b"extra")
                self.assert_refused(f"{name}: sha256 mismatch")
                path.write_bytes(original)
        self.write_manifest(omit=("Flux_0_tdw.npy",))
        self.assert_refused("manifest weight pairs do not match")
        self.write_manifest()
        self.assert_refused("expected 4 variations", EXPECTED_VARIATIONS=4)

    def test_existing_output_is_refused_without_changes(self):
        self.write_bank()
        self.out.mkdir()
        sentinel = self.out / "report.json"
        sentinel.write_bytes(b"existing output")
        self.assert_refused("output folder already exists")
        self.assertEqual(sentinel.read_bytes(), b"existing output")
        self.assertEqual(list(self.out.iterdir()), [sentinel])


if __name__ == "__main__":
    unittest.main()
