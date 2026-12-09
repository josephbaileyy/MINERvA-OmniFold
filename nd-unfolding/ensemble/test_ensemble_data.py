"""Small, cluster-free controls for the data capture wrapper."""
import contextlib
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

import ensemble_data as data

# Exercise the actual binning and extraction with fake unfolding weights.
with patch.object(data.sys, "dont_write_bytecode", True):
    import s5c_unfold
    import s5e_trace
    import s5p_numerics
    import s5p_stage1_inspect as s1
    import xsec_nd


class DataTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def cli(self, out):
        return ["--writer", "s5p_numerics", "--argv-json", str(self.root / "argv.json"),
                "--reference", str(self.root / "reference.npz"), "--expect-reference-sha256", "a" * 64,
                "--table", str(self.root / "table.npz"), "--out", str(out), "--out-root", str(self.root)]

    def test_existing_out_is_untouched(self):
        out = self.root / "attempt"
        out.mkdir()
        old = out / "existing"
        old.write_text("keep")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(data.main(self.cli(out)), 8)
        self.assertEqual(list(out.iterdir()), [old])
        self.assertEqual(old.read_text(), "keep")

    def test_dangling_out_and_outside_root_are_refused(self):
        out = self.root / "dangling"
        out.symlink_to(self.root / "not-created")
        with self.assertRaises(data.Stop):
            data.create_out(out, self.root)
        with self.assertRaises(data.Stop):
            data.create_out(self.root / "outside", self.root / "inside")
        self.assertFalse((self.root / "outside").exists())

    def test_fresh_product_must_be_absent_before_and_written_after_start(self):
        target = self.root / "product.npz"
        data.absent(target)
        start = time.time_ns()
        data.common.write_npz_x(target, {"x": np.array([1.0])})
        self.assertTrue(data.fresh_product(target, self.root, start)["pass"])
        with self.assertRaisesRegex(data.Stop, "already exists"):
            data.absent(target)
        os.utime(target, ns=(start - 1, start - 1))
        with self.assertRaisesRegex(data.Stop, "not a fresh regular file"):
            data.fresh_product(target, self.root, start)

    def test_fresh_product_must_be_regular_and_contained(self):
        out = self.root / "out"
        out.mkdir()
        target = self.root / "other.npz"
        target.write_bytes(b"fresh")
        link = out / "product.npz"
        link.symlink_to(target)
        with self.assertRaises(data.Stop):
            data.fresh_product(link, out, 0)
        inner = out / "ordinary.npz"
        inner.write_bytes(b"fresh")
        link.unlink()
        link.symlink_to(inner)
        with self.assertRaises(data.Stop):
            data.fresh_product(link, out, 0)

    def test_hooks_count_both_calls_and_restore_after_refusal(self):
        def loop():
            return None, np.array([1.0])

        onc = SimpleNamespace(omnifold_loop=loop)

        def unfold(inputs):
            _, pushes = onc.omnifold_loop()
            return pushes, {}

        driver = SimpleNamespace(onc=onc, unfold=unfold)
        writer = SimpleNamespace(__name__="writer", main=lambda argv: 0)
        with self.assertRaisesRegex(data.Stop, "0 loops and 0 unfolds"):
            data.capture_unfold(writer, driver, [])
        self.assertIs(onc.omnifold_loop, loop)
        self.assertIs(driver.unfold, unfold)

        def twice(argv):
            driver.unfold({})
            driver.unfold({})
            return 0

        writer.main = twice
        with self.assertRaisesRegex(data.Stop, "2 loops and 2 unfolds"):
            data.capture_unfold(writer, driver, [])
        self.assertIs(onc.omnifold_loop, loop)
        self.assertIs(driver.unfold, unfold)

    def test_column_meta_dtype_and_readback(self):
        path = self.root / "column.npz"
        entry = np.arange(3, dtype=np.uint32)
        weights = np.array([0., 2., 1.], dtype=np.float32)
        table_meta = {"definition": "135", "input_npz_sha256": "a" * 64, "n_rows": 3,
                      "entry_sha256": data.common.entry_sha256(entry)}
        meta = data.common.column_meta(entry, entry, "float32", definition="135", input_npz_sha256="a" * 64,
                                       table_sha256="b" * 64)
        args = (entry, table_meta, "b" * 64)
        variants = [
            ("valid", weights, meta, None),
            ("dtype", weights.astype(np.float64), meta, "dtype"),
            ("declared dtype", weights, {**meta, "dtype": "float64"}, "dtype"),
            ("row count", weights, {**meta, "n_rows": 2}, "C-ROW"),
            ("table pin", weights, {**meta, "table_sha256": "c" * 64}, "C-ROW: the table_sha256"),
            ("definition", weights, {**meta, "definition": "139"}, "C-ROW: definition"),
            ("no definition", weights, {k: v for k, v in meta.items() if k != "definition"}, "C-ROW: definition"),
            ("signal dump", weights, {**meta, "input_npz_sha256": "d" * 64}, "C-ROW: the input_npz"),
            ("signed zero", np.array([-0., 2., 1.], dtype=np.float32), meta, "bytes"),
        ]
        for case, arr, header, error in variants:
            with self.subTest(case=case):
                digest = data.common.write_npz_x(path, {"w": arr, "meta": data.meta_array(header)})
                if error is None:
                    got, stored = data.read_column(path, digest, weights, meta, *args)
                    self.assertEqual(got, digest)
                    self.assertEqual(stored.dtype, np.dtype("float32"))
                    with self.assertRaisesRegex(data.common.Refused, "digest"):
                        data.read_column(path, "c" * 64, weights, meta, *args)
                else:
                    with self.assertRaisesRegex(data.common.Refused, error):
                        data.read_column(path, digest, weights, meta, *args)
                path.unlink()

    def test_row_check_refuses_a_column_from_another_table_with_equal_entries(self):
        # Second read 3, finding 4: a 135 column and the 139 table can share entries; C-ROW must still refuse.
        entry = np.array([0, 2, 5], dtype=np.uint32)
        t135 = {"definition": "135", "input_npz_sha256": "a" * 64, "n_rows": 3,
                "entry_sha256": data.common.entry_sha256(entry)}
        t139 = {**t135, "definition": "139", "input_npz_sha256": "e" * 64}
        col = data.common.column_meta(entry, entry, "float32", definition="135", input_npz_sha256="a" * 64,
                                      table_sha256="b" * 64)
        data.common.check_row(col, t135, "b" * 64, entry)
        for table_meta, table_sha, error in ((t139, "b" * 64, "definition"), (t135, "f" * 64, "table_sha256"),
                                             ({**t135, "input_npz_sha256": "e" * 64}, "b" * 64, "input_npz")):
            with self.subTest(error=error), self.assertRaisesRegex(data.common.Refused, error):
                data.common.check_row(col, table_meta, table_sha, entry)

    def test_row_check_refuses_missing_or_malformed_digests(self):
        # Second read 4, non-blocking 3(b): two metas without input_npz_sha256 must not pass as None == None.
        entry = np.array([0, 2], dtype=np.uint32)
        table = {"definition": "135", "n_rows": 2, "entry_sha256": data.common.entry_sha256(entry)}
        col = data.common.column_meta(entry, entry, "float32", definition="135", table_sha256="b" * 64)
        for case, c, tm, tsha in (("both missing", col, table, "b" * 64),
                                  ("table sha", {**col, "input_npz_sha256": "a" * 64},
                                   {**table, "input_npz_sha256": "a" * 64}, None),
                                  ("upper case", {**col, "input_npz_sha256": "A" * 64},
                                   {**table, "input_npz_sha256": "A" * 64}, "b" * 64)):
            with self.subTest(case=case), self.assertRaisesRegex(data.common.Refused, "is not a sha256"):
                data.common.check_row(c, tm, tsha, entry)

    def test_split_producer_checkout_is_pinned_and_origins_checked(self):
        # Second read 4, non-blocking 3(a): the wrapper's own checkout and a separate --producer-repo.
        producer = self.root / "producer"
        names = ("s5p_numerics.py", "s5c_unfold.py", "s5e_trace.py", "omnifold_nn_core.py", "xsec_nd.py")
        nd = Path(data.REPO) / "nd-unfolding"
        (producer / "nd-unfolding").mkdir(parents=True)
        (producer / "2d-unfolding").mkdir()
        digests = {}
        for name in names + ("s5p_stage1_inspect.py",):
            (producer / "nd-unfolding" / name).write_bytes((nd / name).read_bytes())
            digests[name] = data.common.sha256_file(nd / name)
        twod = Path(data.REPO) / "2d-unfolding" / "unfold_2d_omnifold_unbinned.py"
        (producer / "2d-unfolding" / twod.name).write_bytes(twod.read_bytes())
        digests[twod.name] = data.common.sha256_file(twod)
        digests.pop("s5p_stage1_inspect.py")
        pins = data.code_pins({"code_sha256": digests}, producer, "s5p_numerics")
        self.assertTrue(all(producer in path.parents for path in pins))
        data.verify_pins(pins)
        (producer / "nd-unfolding" / "s5e_trace.py").write_bytes(b"# changed\n" + (nd / "s5e_trace.py").read_bytes())
        with self.assertRaisesRegex(data.Stop, "s5e_trace.py differs"):
            data.verify_pins(pins)
        # s5e_trace is already imported from the wrapper's checkout, so a pin into the producer clone is refused.
        with self.assertRaisesRegex(data.Stop, "s5e_trace was loaded from"):
            data.check_module_origins({producer / "nd-unfolding" / "s5e_trace.py": digests["s5e_trace.py"]})

    def test_product_identity_is_unchanged_by_meta_field(self):
        """The default (meta_field="meta") gives every identity as before: this one was computed with main's function
        at b3e7373b, before meta_field existed."""
        a = {"xsec_flat": np.arange(6, dtype=np.float64), "shape": np.array([2, 3]),
             "meta": np.array(json.dumps({"tag": "t", "slurm_job": "1000", "seconds_unfold": 1.5}))}
        self.assertEqual(data.common.product_identity_sha256(a),
                         "4c312bf33931d74ea35ad86d2e7fe3854595de949257a7ed98f09073ed22d087")

    def test_a_meta_json_product_hashes_its_parsed_meta_under_the_same_tag(self):
        """V2-F2D §3.5 (tier3-design, 2026-12-09): the period-truth writer's meta is meta_json. With
        meta_field="meta_json" it is parsed, its per-run fields removed, and hashed under b"meta\\0": its identity is
        the identity of the same product with the member named "meta". Its npz path is not per-run, so it stays."""
        ident = data.common.product_identity_sha256
        meta = {"npz": "/stage/of_inputs_5d.npz", "slurm_job": "1", "seconds_unfold": 1.0, "seed": 7}
        arrays = {"pred": np.arange(5.0), "truth": np.ones(3)}
        as_json = {**arrays, "meta_json": data.meta_array(meta)}
        self.assertEqual(ident(as_json, "meta_json"), ident({**arrays, "meta": data.meta_array(meta)}))
        rerun = {**arrays, "meta_json": data.meta_array({**meta, "slurm_job": "2", "seconds_unfold": 9.0})}
        self.assertEqual(ident(as_json, "meta_json"), ident(rerun, "meta_json"))
        for case, other in (("npz", {**meta, "npz": "/other.npz"}), ("seed", {**meta, "seed": 8})):
            with self.subTest(case=case):
                self.assertNotEqual(ident(as_json, "meta_json"), ident({**arrays, "meta_json": data.meta_array(other)},
                                                                       "meta_json"))
        self.assertNotEqual(ident(as_json), ident(as_json, "meta_json"))     # by default meta_json is a raw array
        self.assertNotEqual(ident(as_json), ident(rerun))                     # ... per-run fields included
        side = {"product_identity_sha256": ident(as_json, "meta_json")}
        data.common.check_product_link(side, rerun, "meta_json")
        with self.assertRaisesRegex(data.common.Refused, "C-LINK"):
            data.common.check_product_link(side, rerun)

    def test_product_identity_ignores_exactly_the_per_run_fields(self):
        # Second read 3, finding 1: two jobs reproduce a product bit for bit except slurm_job; the side files'
        # link must be equal, and any other change must move it.
        def product(**meta):
            base = {"seconds_unfold": 1.0, "slurm_job": "1", "argv": ["x"], "refinement": {"seconds": 2.0, "k": 3}}
            base.update(meta)
            return {"xsec_flat": np.arange(4.0), "shape": np.array([2, 2]), "meta": data.meta_array(base)}
        ident = data.common.product_identity_sha256
        a = product()
        self.assertNotEqual(data.common.sha256_bytes(str(a["meta"]).encode()),
                            data.common.sha256_bytes(str(product(slurm_job="2")["meta"]).encode()))
        self.assertEqual(ident(a), ident(product(slurm_job="2", seconds_unfold=9.0, refinement={"seconds": 7.0, "k": 3})))
        moved = {**a, "xsec_flat": np.array([0.0, 1.0, 2.0, 3.0 + 2 ** -50])}
        for case, other in (("argv", product(argv=["y"])), ("nested", product(refinement={"seconds": 2.0, "k": 4})),
                            ("array", moved), ("dtype", {**a, "shape": np.array([2, 2], np.int32)}),
                            ("member", {**a, "extra": np.zeros(1)})):
            with self.subTest(case=case):
                self.assertNotEqual(ident(a), ident(other))
        data.common.check_product_link({"product_identity_sha256": ident(a)}, product(slurm_job="2"))
        with self.assertRaisesRegex(data.common.Refused, "C-LINK"):
            data.common.check_product_link({"product_identity_sha256": ident(a)}, moved)

    def test_rerun_refuses_a_per_run_key_present_on_one_side_only(self):
        # tier3-design, 2026-12-08 (A3 §6; V2-F2D control 9 (a)): a per-run VALUE may differ, its KEY may not appear
        # or vanish. Stripping each side independently let a rerun that adds slurm_job pass.
        def product(**meta):
            return {"xsec_flat": np.arange(4.0), "shape": np.array([2, 2]), "meta": data.meta_array(meta)}
        base = {"argv": ["x"], "seconds_unfold": 1.0, "refinement": {"seconds": 2.0, "k": 3}}
        check = data.common.check_rerun
        self.assertTrue(check(product(**base), product(**base))["pass"])
        changed = {**base, "seconds_unfold": 9.0, "refinement": {"seconds": 7.0, "k": 3}}
        self.assertTrue(check(product(**changed), product(**base))["pass"])
        both = {**base, "slurm_job": "1"}
        self.assertTrue(check(product(**{**both, "slurm_job": "2"}), product(**both))["pass"])
        for case, remade, saved, key in (
                ("added", both, base, "slurm_job"),
                ("dropped", base, both, "slurm_job"),
                ("nested dropped", {**base, "refinement": {"k": 3}}, base, "refinement.seconds"),
                ("nested added", base, {**base, "refinement": {"k": 3}}, "refinement.seconds")):
            with self.subTest(case=case):
                result = check(product(**remade), product(**saved))
                self.assertFalse(result["pass"])
                self.assertFalse(result["meta_equal_minus_per_run"])
                self.assertEqual(result["per_run_presence_differs"], [key])

    def test_union_published_catches_sliver_move_with_hadronic_cancellation(self):
        fine = [np.array(data.common.OUR_PT), np.array([0., 5.]), np.array([0., 1., 2.]),
                np.array([0., 1.]), np.array([0., 1.])]
        coords = np.array([[.072, 2., .5, .5, .5], [.080, 2., .5, .5, .5],
                           [.072, 2., 1.5, .5, .5], [.080, 2., 1.5, .5, .5],
                           [4.5, 5., 2., 1., 1.], [5., 2., .5, .5, .5]])
        weights = np.array([1., 2., 3., 2., 4., 7.])
        fine_index = s5e_trace.flat_index(coords, fine)
        counts, _ = np.histogramdd(coords, bins=fine, weights=weights)
        fine_xsec = (counts / data.common.volume(fine)).ravel()
        union, edges = data.common.union_histogram(coords, weights, fine_index, fine_xsec, fine,
                                                   s5e_trace.flat_index)
        self.assertTrue(data.check_union_published(union, edges, coords, weights, fine_index, fine_xsec, fine)["pass"])
        vol = data.common.volume(edges)
        left = np.searchsorted(edges[0], 0.07)
        right = np.searchsorted(edges[0], 0.075)
        moved = union.copy()
        delta = np.array([.25, -.25])  # Cancels after summing the two Eavail bins.
        moved[left, 0, :, 0, 0] += delta / vol[left, 0, :, 0, 0]
        moved[right, 0, :, 0, 0] -= delta / vol[right, 0, :, 0, 0]
        self.assertTrue(data.common.check_union(moved, edges, fine_xsec, fine)["pass"])
        np.testing.assert_allclose(data.common.project_pt_pz(union, edges, data.common.PUB_PT),
                                   data.common.project_pt_pz(moved, edges, data.common.PUB_PT), atol=0, rtol=1e-12)
        self.assertFalse(data.check_union_published(moved, edges, coords, weights, fine_index, fine_xsec, fine)["pass"])

    def test_relocation_is_explicit_and_comparison_remains_bitwise(self):
        xs = np.array([1.0, 0.0])
        arrays = {"xsec_flat": xs, "shape": np.array(xs.shape)}
        before = {"bank": "/original/bank", "flux_universe_file": "/original/flux",
                  "refinement": {"seconds": 4, "parameter": "/original/bank"}, "slurm_job": "a"}
        after = {**before, "bank": "/staged/bank", "flux_universe_file": "/staged/flux",
                 "refinement": {**before["refinement"], "seconds": 7}, "slurm_job": "b"}
        saved = {**arrays, "meta": data.meta_array(before)}
        remade = {**arrays, "meta": data.meta_array(after)}
        relocation = {"bank": {before["bank"]: after["bank"]},
                      "flux_universe_file": {before["flux_universe_file"]: after["flux_universe_file"]}}
        self.assertFalse(data.check_binding("s5p_universe", remade, saved, xs, {})["pass"])
        self.assertTrue(data.check_binding("s5p_universe", remade, saved, xs, relocation)["pass"])
        self.assertEqual(data.metadata(saved), before)
        after["refinement"]["parameter"] = "/staged/bank"
        changed = {**remade, "meta": data.meta_array(after)}
        self.assertFalse(data.check_binding("s5p_universe", changed, saved, xs, relocation)["pass"])
        self.assertFalse(data.check_binding("s5p_universe", {**remade, "xsec_flat": np.array([1., -0.])},
                                            saved, xs, relocation)["pass"])
        with self.assertRaises(ValueError):
            data.check_binding("s5p_universe", remade, saved, xs, {"refinement.parameter": {}})

    def test_input_digest_exception_is_lateral_only(self):
        xs = np.array([1.0])
        result = {"xsec_flat": xs, "shape": np.array(xs.shape)}
        saved = {**result, "meta": data.meta_array(dict.fromkeys(data.INPUT_DIGESTS, "a" * 64))}
        rerun = {**result, "meta": data.meta_array(dict.fromkeys(data.INPUT_DIGESTS, "b" * 64))}
        self.assertFalse(data.check_binding("s5p_numerics", rerun, saved, xs, {})["pass"])
        control = data.check_binding("s5p_numerics", rerun, saved, xs, {}, lateral=True)
        self.assertTrue(control["pass"])
        self.assertEqual(set(control["lateral_pin_changes"]), set(data.INPUT_DIGESTS))

    def test_universe_read_pins_follow_writer_denominator_choice(self):
        bank = self.root / "bank"
        bank.mkdir()
        weights = self.root / "detector"
        weights.mkdir()
        (weights / "Detector_0_denom_nd.npy").touch()
        args = SimpleNamespace(npz=self.root / "signal.npz", bkg=self.root / "background.npz",
                               expect_npz_sha256="a" * 64, expect_bkg_sha256="b" * 64,
                               bank=bank, weights_dir=weights, universes="Detector:0")
        keys = ("wt", "wr", "denom_nd", "bkgw")
        metadata = {"bank_weight_sha256": dict.fromkeys(keys, "c" * 64)}
        pins = data.read_pins("s5p_universe", args, metadata, {}, ())
        self.assertEqual(pins[bank / "cv.npz"], data.S1_BANK_CV_SHA)
        self.assertEqual({p.name for p in pins if p.parent == weights},
                         {f"Detector_0_{key}.npy" for key in keys})
        with self.assertRaisesRegex(data.Stop, "cov2d protected"):
            data.read_pins("s5p_universe", args, metadata, {}, (weights,))

    def synthetic_attempt(self, out, dtype, changed_ref=False, lossy=False):
        edges = [np.asarray(s1.FINE[axis], float) for axis in s1.AXES]
        coords = np.array([[.072, 2.3, .05, .1, .5], [1., 2.3, .05, .1, .5],
                           [.080, 2.3, .05, .1, .5]], dtype=np.float32)
        mask = np.array([True, False, True])
        prior = np.array([1.25, 0., 2.5])
        pushes = np.array([1.123456789, 2.547831012] if lossy else [1.5, 2.5])
        shape = tuple(len(edge) - 1 for edge in edges)
        inputs = {"MCgen": coords, "pass_truth": mask, "pass_reco": mask, "w_truth": prior,
                  "edges": edges, "denom_nd": np.ones(shape), "flux": np.ones(shape[0]),
                  "data_pot": 1., "n_nucleons": 1.}
        maps = data.evw.driver_maps(inputs, pushes * prior[mask], prior[mask], coords[mask],
                                    xsec_nd.extract_cross_section_nd)
        signal, table_path, reference = [self.root / f"{name}.npz" for name in ("input", "table", "reference")]
        signal_sha = data.common.write_npz_x(signal, {
            "MCgen": coords, "pass_truth": mask, "pass_reco": mask, "w_truth": prior, "nedges": np.array(len(edges)),
            **{f"edges_{i}": edge for i, edge in enumerate(edges)},
        })
        background = self.root / "background.npz"
        bkg_sha = data.common.write_npz_x(background, {"x": np.array([0.])})
        task = self.root / "argv.json"
        task.write_text(json.dumps(["--npz", str(signal), "--bkg", str(background),
                                    "--expect-npz-sha256", signal_sha, "--expect-bkg-sha256", bkg_sha,
                                    "--construction", "data", "--pairs=-:-", "--tag", "data",
                                    "--out", str(self.root / "unused-out")]))
        table_cli = ["--writer", "s5p_numerics", "--argv-json", str(task), "--make-table",
                     "--table", str(table_path), "--out-root", str(self.root)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(data.main(table_cli), 0)
            digest = data.common.sha256_file(table_path)
            self.assertEqual(data.main(table_cli), 8)
            self.assertEqual(data.common.sha256_file(table_path), digest)
        with np.load(table_path, allow_pickle=False) as arrays:
            # EVW5D's key: the MCgen index of each pass_truth row (mask [T, F, T]).
            np.testing.assert_array_equal(arrays["entry"], [0, 2])
        xs = maps["xs"]
        code = {**s5p_numerics.s5n_pseudo.code_digests(),
                "s5e_trace.py": data.common.sha256_file(Path(s5e_trace.__file__)),
                "s5p_numerics.py": data.common.sha256_file(Path(s5p_numerics.__file__))}
        meta = data.meta_array({"seconds_unfold": 1, "input_npz_sha256": signal_sha,
                                "bkg_dump_sha256": bkg_sha, "code_sha256": code})
        product = {"xsec_flat": xs.ravel(), "shape": np.array(shape), "meta": meta}
        ref = {**product, "xsec_flat": 2 * xs.ravel()} if changed_ref else product
        ref_sha = data.common.write_npz_x(reference, ref)
        name = "data_b-_j-.npz"
        roster = self.root / "roster.tsv"
        roster.write_text("ensemble\tcontent\tfile_name\tsha256\n"
                          f"central (CV) result\tfine-grid unfold\t{name}\t{ref_sha}\n")

        def unfold(d):
            return xs, s5c_unfold.onc.omnifold_loop()[1]

        def writer(argv):
            s5c_unfold.unfold(inputs)
            writer_out = Path(argv[argv.index("--out") + 1])
            data.common.write_npz_x(writer_out / name, product)
            return 0

        cli = self.cli(out)
        cli[cli.index("--expect-reference-sha256") + 1] = ref_sha
        cli.extend(["--roster", str(roster), "--expect-roster-sha256", data.common.sha256_file(roster)])
        with patch.object(s5p_numerics, "main", writer), \
                patch.object(s5c_unfold, "unfold", unfold), \
                patch.object(s5c_unfold.onc, "omnifold_loop", return_value=(None, pushes)), \
                contextlib.redirect_stderr(io.StringIO()):
            return data.main([*cli, "--dtype", dtype])

    def test_binding_mismatch_leaves_only_stop(self):
        out = self.root / "out"
        self.assertEqual(self.synthetic_attempt(out, "float32", changed_ref=True), 8)
        self.assertEqual([path.name for path in out.iterdir()], ["STOP.json"])
        receipt = json.loads((out / "STOP.json").read_text())
        self.assertEqual(receipt["verdict"], "STOP")
        self.assertFalse(receipt["controls"]["C-BIND"]["pass"])

    # tier3-design, 2026-12-08: C-REPEAT ("on ANOTHER node") and V2-F2D §3.4 need each attempt's node in its record,
    # passing or stopped. Off Slurm the field is present and null, so the class verifier can refuse it.
    NODE_ENV = {"SLURMD_NODENAME": "nid001234", "SLURM_JOB_ID": "77", "SLURM_STEP_ID": "0"}

    def assert_node(self, record):
        import socket
        self.assertEqual((record["node"], record["hostname"], record["slurm_job"]),
                         ("nid001234", socket.gethostname(), "77"))

    def test_run_record_names_the_node_of_a_passing_attempt(self):
        out = self.root / "out"
        with patch.dict(os.environ, self.NODE_ENV):
            self.assertEqual(self.synthetic_attempt(out, "float64"), 0)
        self.assert_node(json.loads((out / "run.json").read_text()))

    def test_stop_receipt_names_the_node_of_a_stopped_attempt(self):
        out = self.root / "out"
        with patch.dict(os.environ, self.NODE_ENV):
            self.assertEqual(self.synthetic_attempt(out, "float32", changed_ref=True), 8)
        self.assert_node(json.loads((out / "STOP.json").read_text()))

    def test_off_slurm_the_node_field_is_present_and_null(self):
        out = self.root / "out"
        with patch.dict(os.environ):
            os.environ.pop("SLURMD_NODENAME", None)
            self.assertEqual(self.synthetic_attempt(out, "float64"), 0)
        run = json.loads((out / "run.json").read_text())
        self.assertIn("node", run)
        self.assertIsNone(run["node"])

    def test_passing_run_writes_verified_artifacts(self):
        out = self.root / "out"
        self.assertEqual(self.synthetic_attempt(out, "float64"), 0)
        run = json.loads((out / "run.json").read_text())
        marker = json.loads((out / data.DONE).read_text())
        self.assertEqual(marker["verdict"], "PASS")
        self.assertTrue(run["controls"]["C-SELF"]["xsec_bit_for_bit"])
        self.assertEqual(len(marker["products"]), 4)
        for name, digest in marker["products"].items():
            self.assertEqual(data.common.sha256_file(out / name), digest)
        self.assertEqual(marker["sha256sums_sha256"], data.common.sha256_file(out / "SHA256SUMS"))
        self.assertTrue(run["controls"]["C-IDX"]["pass"])
        self.assertTrue(run["controls"]["C-READBACK"]["pass"])
        # C-SELF's second path (row contributions) ran and agrees at the float64 16-cell bound.
        self.assertLessEqual(run["controls"]["C-SELF"]["f_from_rows_max_rel"], 1e-14)
        self.assertTrue(run["controls"]["C-KEY"]["row_set_equal"])
        side = sorted(name for name in marker["products"] if name.endswith((".w.npz", ".union.npz")))
        self.assertEqual(side, ["product/ensemble-columns/data_b-_j-.w.npz",
                                "product/ensemble-union/data_b-_j-.union.npz"])
        with np.load(out / side[1], allow_pickle=False) as arrays:
            meta = json.loads(str(arrays["meta"]))
        self.assertFalse({"slurm_job", "slurm_step", "seconds_write_union", "product_sha256"} & meta.keys())
        self.assertEqual(meta["definition"], "135")
        self.assertEqual(meta["product_identity_sha256"], run["product_identity_sha256"])
        self.assertTrue(run["controls"]["C-LINK"]["pass"])
        product = out / "product" / "data_b-_j-.npz"
        with np.load(product, allow_pickle=False) as arrays:
            self.assertEqual(data.common.product_identity_sha256(dict(arrays)), meta["product_identity_sha256"])
        self.assertEqual(data.common.sha256_file(product), run["product_sha256"])
        with np.load(out / side[0], allow_pickle=False) as arrays:
            column_meta = json.loads(str(arrays["meta"]))
        self.assertEqual(column_meta["definition"], "135")
        self.assertEqual(column_meta["product_identity_sha256"], run["product_identity_sha256"])
        self.assertEqual(set(meta["code_sha256"]), {"ensemble_data.py", "ensemble_common.py"})

    def test_fine_index_check_catches_a_moved_row(self):
        edges = [np.array([0., 1., 2.]), np.array([0., 1.])]
        coords = np.array([[.5, .5], [1.5, .5], [1.5, .5]])
        self.assertTrue(data.check_fine_index(coords, np.array([0, 1, 1]), edges)["pass"])
        self.assertFalse(data.check_fine_index(coords, np.array([0, 0, 1]), edges)["pass"])
        self.assertFalse(data.check_fine_index(coords, np.array([0, 1, -1]), edges)["pass"])

    def test_float32_precision_failure_does_not_publish_side_files(self):
        out = self.root / "out"
        self.assertEqual(self.synthetic_attempt(out, "float32", lossy=True), 3)
        run = json.loads((out / "run.json").read_text())
        marker = json.loads((out / data.DONE).read_text())
        self.assertEqual(marker["verdict"], "FAIL")
        self.assertFalse(run["controls"]["C-F"]["pass"])
        self.assertTrue(run["controls"]["C-FLOW"]["pass"])
        self.assertEqual([path.name for path in (out / "product").iterdir()], ["data_b-_j-.npz"])


if __name__ == "__main__":
    unittest.main()
