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


class World:
    """The synthetic data world the end-to-end tests run attempts on."""

    def setUp(self):
        work = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def cli(self, out):
        return ["--writer", "s5p_numerics", "--argv-json", str(self.root / "argv.json"),
                "--reference", str(self.root / "reference.npz"), "--expect-reference-sha256", "a" * 64,
                "--table", str(self.root / "table.npz"), "--out", str(out), "--out-root", str(self.root)]

    def synthetic_attempt(self, out, dtype, changed_ref=False, lossy=False, pushes=None):
        edges = [np.asarray(s1.FINE[axis], float) for axis in s1.AXES]
        coords = np.array([[.072, 2.3, .05, .1, .5], [1., 2.3, .05, .1, .5],
                           [.080, 2.3, .05, .1, .5]], dtype=np.float32)
        mask = np.array([True, False, True])
        prior = np.array([1.25, 0., 2.5])
        pushes = np.array(pushes if pushes is not None else [1.123456789, 2.547831012] if lossy else [1.5, 2.5])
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

        # The world, for tests that run a second attempt on it (the reference-free tests).
        self.world = SimpleNamespace(signal=signal, signal_sha=signal_sha, background=background, bkg_sha=bkg_sha,
                                     task=task, product=product, name=name, xs=xs, pushes=pushes, inputs=inputs,
                                     code=code, writer_calls=0)
        cli = self.cli(out)
        cli[cli.index("--expect-reference-sha256") + 1] = ref_sha
        cli.extend(["--roster", str(roster), "--expect-roster-sha256", data.common.sha256_file(roster)])
        return self.run_world(cli, dtype)

    def run_world(self, cli, dtype, product=None):
        w = self.world

        def unfold(d):
            return w.xs, s5c_unfold.onc.omnifold_loop()[1]

        def writer(argv):
            w.writer_calls += 1
            s5c_unfold.unfold(w.inputs)
            writer_out = Path(argv[argv.index("--out") + 1])
            data.common.write_npz_x(writer_out / w.name, w.product if product is None else product)
            return 0

        with patch.object(s5p_numerics, "main", writer), \
                patch.object(s5c_unfold, "unfold", unfold), \
                patch.object(s5c_unfold.onc, "omnifold_loop", return_value=(None, w.pushes)), \
                contextlib.redirect_stderr(io.StringIO()):
            return data.main([*cli, "--dtype", dtype])



class DataTests(World, unittest.TestCase):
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



    def test_the_normalization_is_recorded_in_the_run_and_the_side(self):
        """LR's spec (the director, 2026-12-09), (A): data_pot, n_nucleons and the flux digest from the writer's own
        load_inputs dict, bound to the pinned --npz digest, in run.json and the union side file. Expected values are
        computed here from the fixture's inputs (flux = ones, data_pot = n_nucleons = 1)."""
        import hashlib
        out = self.root / "out"
        self.assertEqual(self.synthetic_attempt(out, "float64"), 0)
        n_flux = len(self.world.inputs["edges"][0]) - 1
        want = {"source": "--npz", "input_npz_sha256": self.world.signal_sha, "data_pot": 1.0, "n_nucleons": 1.0,
                "flux_cv_sha256": hashlib.sha256(np.ones(n_flux, "<f8").tobytes()).hexdigest(), "flux_cv_dtype": "<f8",
                "flux_cv_shape": [n_flux], "extraction": data.common.NPZ_EXTRACTION}
        run = json.loads((out / "run.json").read_text())
        self.assertEqual(run["normalization"], want)
        with np.load(out / "product/ensemble-union/data_b-_j-.union.npz", allow_pickle=False) as z:
            self.assertEqual(json.loads(str(z["meta"]))["normalization"], want)

    def test_the_side_is_built_from_the_stored_column(self):
        """C-UNION (b) from the stored column (Codex A TASK-6; the director's ruling, 2026-12-09): with --dtype float32
        and weights the cast rounds, the side and C-UNION (b) get the column as read back from disk, promoted to
        float64, bit for bit, never the pre-cast float64 weights."""
        seen = []
        real = data.union_controls

        def spy(work, coords, weights, *rest):
            seen.append(np.array(weights, copy=True))
            return real(work, coords, weights, *rest)
        out = self.root / "out"
        with patch.object(data, "union_controls", spy):
            # weights 1.375 + 1e-12 and 5.75 + 1e-12: the cast rounds them (to 1.375, 5.75) within C-F's tolerances
            pushes = [(1.375 + 1e-12) / 1.25, (5.75 + 1e-12) / 2.5]
            rc = self.synthetic_attempt(out, "float32", pushes=pushes)
        self.assertEqual(rc, 0)
        (col,) = (out / "product" / "ensemble-columns").glob("*.w.npz")
        with np.load(col, allow_pickle=False) as z:
            stored = z["w"]
        self.assertEqual(stored.dtype, np.dtype("float32"))
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].dtype, np.dtype("float64"))
        self.assertEqual(seen[0].tobytes(), np.asarray(stored, np.float64).tobytes())
        pre = np.array(pushes) * np.array([1.25, 2.5])              # the pre-cast weights differ from the column
        self.assertNotEqual(pre.tobytes(), np.asarray(stored, np.float64).tobytes())


class ReferenceFreeTests(World, unittest.TestCase):
    """The reference-free mode (declaration §0.1, §7 item 5; design note reference-free-20261209/DESIGN.md)."""

    def setUp(self):
        super().setUp()
        self.free_world()

    def free_world(self):
        val = self.root / "validation"
        self.assertEqual(self.synthetic_attempt(val, "float64"), 0)   # the class's passing 135 validation
        self.val_done = val / data.DONE
        # C-INPUT's receipts are tracked files of the wrapper checkout: a small git repository stands in for it.
        self.repo = self.root / "repo"
        (self.repo / "receipts").mkdir(parents=True)
        self.receipt = self.repo / "receipts" / "binding.txt"
        self.receipt.write_text(f"{self.world.signal_sha}  input.npz\n{self.world.bkg_sha}  background.npz\n")
        import subprocess
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "add", "receipts/binding.txt"], check=True)
        self.table = self.root / "table139.npz"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(data.main(["--writer", "s5p_numerics", "--argv-json", str(self.world.task),
                                        "--make-table", "--definition", "139", "--table", str(self.table),
                                        "--out-root", str(self.root)]), 0)
        self.entries = [{"name": "input.npz", "sha256": self.world.signal_sha, "receipt": "receipts/binding.txt"},
                        {"name": "background.npz", "sha256": self.world.bkg_sha, "receipt": "receipts/binding.txt"}]
        self.rows = [("139", "central (CV) result", "s5p_numerics", "data_b-_j-", self.argv_sha())]

    def argv_sha(self):
        return data.common.sha256_file(self.world.task)

    def free_cli(self, out, definition="139", manifest_doc=None, rows=None, val_sha=None, extra=()):
        manifest = self.root / "inputs.json"
        manifest.write_text(json.dumps(manifest_doc or {"schema": "ensemble-inputs/1", "definition": definition,
                                                        "inputs": self.entries}))
        roster = self.root / "free-roster.tsv"
        lines = ["# ensemble-roster/1", "\t".join(data.common.ROSTER_COLUMNS)]
        lines += ["\t".join(row) for row in (self.rows if rows is None else rows)]
        roster.write_text("\n".join(lines) + "\n")
        return ["--writer", "s5p_numerics", "--argv-json", str(self.world.task), "--reference-free",
                "--definition", definition, "--input-manifest", str(manifest),
                "--expect-input-manifest-sha256", data.common.sha256_file(manifest),
                "--validation", str(self.val_done),
                "--expect-validation-sha256", val_sha or data.common.sha256_file(self.val_done),
                "--roster", str(roster), "--expect-roster-sha256", data.common.sha256_file(roster),
                "--table", str(self.table), "--out", str(out), "--out-root", str(self.root),
                "--producer-repo", str(data.REPO), *extra]

    def run_free(self, cli, dtype="float64", product=None):
        with patch.object(data, "RECEIPT_REPO", self.repo):
            return self.run_world(cli, dtype, product)

    def stopped_before_the_writer(self, cli, needle):
        out = Path(cli[cli.index("--out") + 1])
        calls = self.world.writer_calls
        self.assertEqual(self.run_free(cli), 8)
        self.assertEqual([p.name for p in out.iterdir()], ["STOP.json"])
        self.assertIn(needle, json.loads((out / "STOP.json").read_text())["error"])
        self.assertEqual(self.world.writer_calls, calls, "the writer ran before the refusal")

    def forge_validation(self, verdict="PASS", **fields):
        """Re-publish the validation through publish_verdict with run.json fields changed: a self-consistent chain."""
        out = self.val_done.parent
        run = json.loads((out / "run.json").read_text())
        marker = json.loads(self.val_done.read_text())
        digests = {k: d for k, d in marker["products"].items() if k != "run.json"}
        for name in ("run.json", "SHA256SUMS", data.DONE):
            (out / name).unlink()
        run.update(fields)
        run.pop("peak_rss_kib", None)
        data.publish_verdict(out, run, digests, verdict)

    def test_a_reference_free_member_passes_with_its_records(self):
        out = self.root / "free"
        cli = self.free_cli(out)
        self.assertEqual(self.run_free(cli), 0)
        run = json.loads((out / "run.json").read_text())
        self.assertEqual((run["mode"], run["definition"], run["verdict"]), ("reference-free", "139", "PASS"))
        manifest_sha = cli[cli.index("--expect-input-manifest-sha256") + 1]
        self.assertEqual(run["input_manifest_sha256"], manifest_sha)
        self.assertEqual(run["validation"]["sha256"], data.common.sha256_file(self.val_done))
        self.assertNotIn("C-BIND", run["controls"])
        for control in ("C-CAPTURE", "C-SAMECODE", "C-INPUT", "C-REHASH", "C-F", "C-UNION (b)", "C-LINK"):
            self.assertTrue(run["controls"][control]["pass"], control)
        self.assertEqual(run["input_receipts"], {"input.npz": "receipts/binding.txt",
                                                 "background.npz": "receipts/binding.txt"})
        marker = json.loads((out / data.DONE).read_text())
        for rel in ("product/ensemble-columns/data_b-_j-.w.npz", "product/ensemble-union/data_b-_j-.union.npz"):
            with np.load(out / rel, allow_pickle=False) as arrays:
                meta = json.loads(str(arrays["meta"]))
            self.assertEqual((meta["definition"], meta["input_manifest_sha256"]), ("139", manifest_sha), rel)
            self.assertEqual(data.common.sha256_file(out / rel), marker["products"][rel])

    def test_the_reproduction_mode_writes_no_manifest_digest(self):
        val = self.val_done.parent
        run = json.loads((val / "run.json").read_text())
        self.assertEqual((run["mode"], run["definition"]), ("reproduction", "135"))
        self.assertEqual(run["wrapper_code_sha256"], data.wrapper_code_digests())
        self.assertEqual(run["reference_code_sha256"], self.world.code)
        for rel in ("product/ensemble-columns/data_b-_j-.w.npz", "product/ensemble-union/data_b-_j-.union.npz"):
            with np.load(val / rel, allow_pickle=False) as arrays:
                self.assertNotIn("input_manifest_sha256", json.loads(str(arrays["meta"])))

    def test_c_input_refusals_stop_before_the_writer(self):
        e = self.entries
        cases = [
            ("another definition", dict(manifest_doc={"schema": "ensemble-inputs/1", "definition": "135",
                                                      "inputs": e}), "definition '135'"),
            ("a read with no entry", dict(manifest_doc={"schema": "ensemble-inputs/1", "definition": "139",
                                                        "inputs": e[:1]}), "matches 0"),
            ("two entries for one read", dict(manifest_doc={"schema": "ensemble-inputs/1", "definition": "139",
                                                            "inputs": [*e, {**e[1], "name": f"{self.root.name}/"
                                                                            "background.npz"}]}), "matches 2"),
            ("a 139 pin with no receipt", dict(manifest_doc={"schema": "ensemble-inputs/1", "definition": "139",
                                                             "inputs": [e[0], {**e[1], "receipt": None}]}),
             "cites no binding receipt"),
            ("an untracked receipt", dict(manifest_doc={"schema": "ensemble-inputs/1", "definition": "139",
                                                        "inputs": [e[0], {**e[1], "receipt": "receipts/x.txt"}]}),
             "not a tracked regular file"),
            ("a manifest digest not the argv's", dict(manifest_doc={"schema": "ensemble-inputs/1", "definition": "139",
                                                                    "inputs": [e[0], {**e[1], "sha256": "c" * 64}]}),
             "C-INPUT: the producer argv"),
        ]
        (self.repo / "receipts" / "x.txt").write_text(self.world.bkg_sha)
        for case, kw, needle in cases:
            with self.subTest(case=case):
                self.stopped_before_the_writer(self.free_cli(self.root / case.replace(" ", "-"), **kw), needle)

    def test_a_receipt_that_does_not_record_the_pin(self):
        self.receipt.write_text(f"{self.world.signal_sha}  input.npz\n")
        self.stopped_before_the_writer(self.free_cli(self.root / "free"), "does not record background.npz")

    def test_a_wrong_manifest_digest(self):
        cli = self.free_cli(self.root / "free")
        cli[cli.index("--expect-input-manifest-sha256") + 1] = "c" * 64
        self.stopped_before_the_writer(cli, "C-PINS")

    def test_c_samecode_refusals_stop_before_the_writer(self):
        cases = [
            ("another wrapper sha", dict(wrapper_code_sha256={"ensemble_data.py": "c" * 64}), "wrapper sha256"),
            ("another writer", dict(writer="s5p_universe"), "writer"),
            ("a 139 validation", dict(definition="139"), "definition"),
            ("a reference-free validation", dict(mode="reference-free"), "mode"),
            ("a failed C-BIND", dict(controls={"C-BIND": {"pass": False}}), "C-BIND"),
            ("a run before this revision", dict(wrapper_code_sha256=None), "wrapper sha256"),
            ("no producer code set", dict(reference_code_sha256={}), "no producer code set"),
            ("another class", dict(data_classes=["C_stat set A"]), "not of the class"),
            ("a class string holding the class", dict(data_classes="the central (CV) result's"), "not of the class"),
        ]
        original = {name: (self.val_done.parent / name).read_bytes() for name in ("run.json", "SHA256SUMS", data.DONE)}
        for case, fields, needle in cases:
            with self.subTest(case=case):
                self.forge_validation(**fields)
                self.stopped_before_the_writer(self.free_cli(self.root / case.replace(" ", "-")), needle)
                for name, raw in original.items():
                    (self.val_done.parent / name).write_bytes(raw)

    def test_a_member_runs_the_code_set_the_validation_executed(self):
        """#1900 read 1, M5: the validation's record ``code`` (what it ran), not its product's metadata; e.g. a Flux
        reader the validation never loaded."""
        run = json.loads((self.val_done.parent / "run.json").read_text())
        flux = str(data.REPO / "nd-unfolding/flux_universe.py")
        for case, code in (("one more file", {**run["code"], flux: data.FLUX_READER_SHA}),
                           ("one file fewer", dict(list(run["code"].items())[1:])),
                           ("no record", None)):
            with self.subTest(case=case):
                original = {n: (self.val_done.parent / n).read_bytes() for n in ("run.json", "SHA256SUMS", data.DONE)}
                self.forge_validation(code=code)
                self.stopped_before_the_writer(self.free_cli(self.root / case.replace(" ", "-")),
                                               "not the one the validation executed")
                for name, raw in original.items():
                    (self.val_done.parent / name).write_bytes(raw)

    def test_an_untracked_producer_copy_stops_before_the_writer(self):
        """#1900 read 1, M5: byte-equal producer files that the producer checkout does not track are refused."""
        import shutil
        import subprocess
        prod = self.root / "untracked-producer"
        for sub in ("nd-unfolding", "2d-unfolding"):
            (prod / sub).mkdir(parents=True)
            for f in (data.REPO / sub).glob("*.py"):
                shutil.copy2(f, prod / sub / f.name)
        subprocess.run(["git", "init", "-q", str(prod)], check=True)
        cli = self.free_cli(self.root / "untracked")
        cli[cli.index("--producer-repo") + 1] = str(prod)
        self.stopped_before_the_writer(cli, "is not a tracked file")

    def test_check_tracked_refuses_an_untracked_or_changed_file(self):
        import subprocess
        repo = self.root / "tracked"
        (repo / "nd-unfolding").mkdir(parents=True)
        f = repo / "nd-unfolding" / "w.py"
        f.write_text("A = 1\n")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "nd-unfolding/w.py"], check=True)
        data.common.check_tracked([f], repo)
        g = repo / "nd-unfolding" / "u.py"
        g.write_text("A = 1\n")
        with self.assertRaisesRegex(data.common.Refused, "u.py is not a tracked file"):
            data.common.check_tracked([f, g], repo)
        f.write_text("A = 2\n")
        with self.assertRaisesRegex(data.common.Refused, "w.py is not a tracked file"):
            data.common.check_tracked([f], repo)

    def test_a_second_product_from_the_writer_stops(self):
        """#1900 read 1, M6: one captured unfold and the expected product, plus another NPZ, is a STOP."""
        real = data.common.write_npz_x

        def write(path, arrays):
            sha = real(path, arrays)
            if Path(path).parent.name == "product":
                real(Path(path).with_name("another.npz"), arrays)
            return sha
        out = self.root / "free"
        with patch.object(data.common, "write_npz_x", write):
            rc = self.run_free(self.free_cli(out))
        self.assertEqual(rc, 8)
        self.assertIn("beside its product", json.loads((out / "STOP.json").read_text())["error"])

    def test_a_file_appearing_beside_the_published_outputs_fails_c_rehash(self):
        """#1900 read 1, M6: C-REHASH covers the published set exactly; a late extra file FAILS."""
        real = data.union_controls

        def union_controls(work, *args, **kwargs):
            (Path(work).parent / "product" / "late.npz").write_bytes(b"x")
            return real(work, *args, **kwargs)
        out = self.root / "free"
        with patch.object(data, "union_controls", union_controls):
            self.assertEqual(self.run_free(self.free_cli(out)), 3)
        run = json.loads((out / "run.json").read_text())
        self.assertEqual(run["controls"]["C-REHASH"]["extra"], ["product/late.npz"])
        self.assertEqual(json.loads((out / data.DONE).read_text())["verdict"], "FAIL")

    def test_a_validation_that_failed_or_is_not_the_pinned_one(self):
        self.stopped_before_the_writer(self.free_cli(self.root / "pin", val_sha="c" * 64), "not the pinned done marker")
        self.forge_validation(verdict="FAIL")
        self.stopped_before_the_writer(self.free_cli(self.root / "fail"), "verdict PASS")

    def test_roster_refusals_stop_before_the_writer(self):
        row = self.rows[0]
        cases = [
            ("an argv not frozen", [(*row[:4], "c" * 64)], "not exactly one row"),
            ("a repeated row", [row, row], "malformed or repeated"),
            ("a row of another definition", [("135", *row[1:])], "not exactly one row"),
            ("a class the writer does not serve", [(row[0], "universes", *row[2:])], "not a data class"),
        ]
        for case, rows, needle in cases:
            with self.subTest(case=case):
                self.stopped_before_the_writer(self.free_cli(self.root / case.replace(" ", "-"), rows=rows), needle)

    def test_a_135_member_with_a_saved_reference_is_refused(self):
        # data_b-_j-.npz is the 135 release's central value (RELEASE-MANIFEST.tsv): it runs C-BIND.
        self.rows = [("135", *self.rows[0][1:])]
        entries = [{**entry, "receipt": None} for entry in self.entries]
        cli = self.free_cli(self.root / "free", definition="135",
                            manifest_doc={"schema": "ensemble-inputs/1", "definition": "135", "inputs": entries})
        self.stopped_before_the_writer(cli, "C-NOREF")

    def test_a_product_on_another_code_set_or_inputs_stops(self):
        for case, change, needle in (("code", {"code_sha256": {**self.world.code, "s5p_numerics.py": "c" * 64}},
                                      "C-SAMECODE"),
                                     ("inputs", {"bkg_dump_sha256": "c" * 64}, "C-INPUT")):
            with self.subTest(case=case):
                meta = {**json.loads(str(self.world.product["meta"])), **change}
                product = {**self.world.product, "meta": data.meta_array(meta)}
                out = self.root / case
                self.assertEqual(self.run_free(self.free_cli(out), product=product), 8)
                self.assertIn(needle, json.loads((out / "STOP.json").read_text())["error"])

    def test_a_side_file_changed_after_its_record_fails(self):
        """C-REHASH covers both published files: the side file and (#1900 read 1, Q5) the column."""
        real = Path.rename
        for suffix, rel in ((".union.npz", "product/ensemble-union/data_b-_j-.union.npz"),
                            (".w.npz", "product/ensemble-columns/data_b-_j-.w.npz")):
            def rename(path, target):
                result = real(path, target)
                if str(target).endswith(suffix):
                    with open(target, "ab") as stream:
                        stream.write(b"\0")
                return result

            out = self.root / ("free" + suffix)
            with self.subTest(rel=rel), patch.object(data.Path, "rename", rename):
                self.assertEqual(self.run_free(self.free_cli(out)), 3)
                run = json.loads((out / "run.json").read_text())
                self.assertEqual(run["verdict"], "FAIL")
                self.assertEqual(run["controls"]["C-REHASH"]["changed"], [rel])

    def test_the_cli_keeps_the_modes_apart(self):
        free = self.free_cli(self.root / "free")
        cases = [
            ("a reference", [*free, "--reference", "r.npz", "--expect-reference-sha256", "a" * 64]),
            ("a relocation", [*free, "--relocation", "r.json"]),
            ("no definition", [arg for i, arg in enumerate(free)
                               if arg != "--definition" and free[i - 1] != "--definition"]),
            ("manifest options without the mode", [*self.cli(self.root / "x"), "--input-manifest", "m.json"]),
            ("a 139 reproduction on the default roster", [*self.cli(self.root / "y"), "--definition", "139"]),
        ]
        for case, argv in cases:
            with self.subTest(case=case), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as raised:
                data.parse_cli(argv)
            self.assertEqual(raised.exception.code, 2)


class ProtectedRootTests(World, unittest.TestCase):
    """The production layout under the ESS read guard (the pilot's jobs 62899491/2 stopped here, 2026-12-09).

    On the cluster ess.PROTECTED is /pscratch and /global/cfs, and the wrapper checkout, the producer clone, the staged
    inputs and the output root all sit under /pscratch. Here ess.PROTECTED is one temporary directory P, which holds
    a wrapper checkout (data.REPO), a producer clone, a stage of inputs, an output root and one unrelated file. Off
    Linux there is no O_NOATIME, so every read under P outside the allowed roots is refused, as a plain read is on
    the cluster. The world is built first, unguarded, by ReferenceFreeTests.setUp, then copied into P."""

    free_world, free_cli, run_free, argv_sha = (ReferenceFreeTests.free_world, ReferenceFreeTests.free_cli,
                                                ReferenceFreeTests.run_free, ReferenceFreeTests.argv_sha)

    def setUp(self):
        super().setUp()
        self.free_world()
        top = tempfile.TemporaryDirectory()
        self.addCleanup(top.cleanup)
        self.top = Path(top.name).resolve()
        repo, w = Path(data.REPO), self.world
        self.deploy, self.producer = self.top / "deploy", self.top / "producer"
        self.stage, self.out_root = self.top / "stage" / "inputs", self.top / "out"
        self.elsewhere = self.top / "elsewhere" / "unrelated.npz"
        for d in (self.deploy / "attempt", self.producer / "nd-unfolding", self.stage, self.out_root,
                  self.elsewhere.parent):
            d.mkdir(parents=True)
        self.elsewhere.write_bytes(b"not an input")
        # The wrapper checkout: the files a run reads from data.REPO under the guard.
        h2 = data.evw.ess.REPO["h2"][0]
        (self.deploy / h2).parent.mkdir(parents=True)
        (self.deploy / h2).write_bytes((repo / h2).read_bytes())
        # The producer clone: the files --make-table pins.
        for name in ("s5e_trace.py", "s5p_stage1_inspect.py", "xsec_nd.py"):
            (self.producer / "nd-unfolding" / name).write_bytes((repo / "nd-unfolding" / name).read_bytes())
        for src in (w.signal, w.background):
            (self.stage / src.name).write_bytes(src.read_bytes())
        argv = json.loads(w.task.read_text())
        argv[argv.index("--npz") + 1] = str(self.stage / w.signal.name)
        argv[argv.index("--bkg") + 1] = str(self.stage / w.background.name)
        self.task = self.deploy / "attempt" / "argv.json"
        self.task.write_text(json.dumps(argv))
        for name in ("reference.npz", "roster.tsv"):
            (self.deploy / "attempt" / name).write_bytes((self.root / name).read_bytes())
        val = self.deploy / "validation"
        val.mkdir()
        for f in self.val_done.parent.iterdir():
            if f.is_file():
                (val / f.name).write_bytes(f.read_bytes())
        self.val_done = val / data.DONE
        self.table = self.out_root / "table.npz"
        self.guard = (patch.object(data.evw.ess, "PROTECTED", (str(self.top),)),
                      patch.object(data, "REPO", self.deploy))

    def guarded(self, fn, *args):
        with self.guard[0], self.guard[1], contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            return fn(*args), err.getvalue()

    def table_cli(self, *extra, out_root=None, producer=None):
        return ["--writer", "s5p_numerics", "--argv-json", str(self.task), "--make-table", "--table", str(self.table),
                "--out-root", str(out_root or self.out_root), "--producer-repo", str(producer or self.producer), *extra]

    def make_table(self, *extra, **kw):
        return self.guarded(data.main, self.table_cli(*extra, **kw))

    def member_cli(self, out, *extra):
        ref = self.deploy / "attempt" / "reference.npz"
        roster = self.deploy / "attempt" / "roster.tsv"
        return ["--writer", "s5p_numerics", "--argv-json", str(self.task), "--reference", str(ref),
                "--expect-reference-sha256", data.common.sha256_file(ref), "--table", str(self.table),
                "--out", str(out), "--out-root", str(self.out_root), "--producer-repo", str(repo_of(data)),
                "--roster", str(roster), "--expect-roster-sha256", data.common.sha256_file(roster), *extra]

    def run_guarded(self, cli, run=None):
        return self.guarded(run or self.run_world, cli, "float64")[0]

    def test_make_table_and_both_member_modes_pass_with_the_package_roots(self):
        rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 0, err)
        out = self.out_root / "m1"
        self.assertEqual(self.run_guarded(self.member_cli(out, "--input-root", str(self.stage))), 0)
        self.assertEqual(json.loads((out / "run.json").read_text())["verdict"], "PASS")
        self.assertEqual(self.make_table("--input-root", str(self.stage), "--definition", "139")[0], 8)  # exists
        table139 = self.out_root / "table139.npz"
        self.table = table139
        self.assertEqual(self.make_table("--input-root", str(self.stage), "--definition", "139")[0], 0)
        free = self.out_root / "free"
        self.assertEqual(self.run_guarded(self.guarded_free_cli(free, table139), self.run_free), 0)
        self.assertEqual(json.loads((free / "run.json").read_text())["verdict"], "PASS")

    def guarded_free_cli(self, free, table139, val_done=None):
        """A reference-free member in the guarded layout: its records in the wrapper checkout, its inputs staged."""
        val_done = val_done or self.val_done
        cli = self.free_cli(free, extra=("--input-root", str(self.stage)))
        cli[cli.index("--argv-json") + 1] = str(self.task)
        cli[cli.index("--out-root") + 1] = str(self.out_root)
        cli[cli.index("--validation") + 1] = str(val_done)
        cli[cli.index("--expect-validation-sha256") + 1] = data.common.sha256_file(val_done)
        cli[cli.index("--table") + 1] = str(table139)
        for opt in ("--input-manifest", "--roster"):     # copied into the wrapper checkout, with their pins
            src = Path(cli[cli.index(opt) + 1])
            dst = self.deploy / "attempt" / src.name
            dst.write_bytes(src.read_bytes())
            cli[cli.index(opt) + 1] = str(dst)
        self.rows = [("139", "central (CV) result", "s5p_numerics", "data_b-_j-",
                      data.common.sha256_file(self.task))]
        roster = self.deploy / "attempt" / "free-roster.tsv"
        lines = ["# ensemble-roster/1", "\t".join(data.common.ROSTER_COLUMNS), "\t".join(self.rows[0])]
        roster.write_text("\n".join(lines) + "\n")
        cli[cli.index("--roster") + 1] = str(roster)
        cli[cli.index("--expect-roster-sha256") + 1] = data.common.sha256_file(roster)
        return cli

    def test_the_inputs_need_their_declared_root(self):
        # Without --input-root the static check refuses before any read; no table is written.
        rc, err = self.make_table()
        self.assertEqual(rc, 8)
        self.assertIn("outside the allowed roots", err)
        self.assertFalse(self.table.exists())

    def test_an_argv_path_outside_the_roots_is_refused_before_the_guard(self):
        # A file a compiled library would open (ROOT) never meets the audit hook: the static check must catch it.
        argv = json.loads(self.task.read_text())
        self.task.write_text(json.dumps([*argv, "--truth", str(self.elsewhere)]))
        rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn(f"outside the allowed roots (out-root, wrapper, producer, --input-root): {self.elsewhere}", err)

    def test_a_plain_read_outside_the_roots_is_refused_by_the_guard(self):
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        out = self.out_root / "m1"
        verify = data.verify_pins

        def snooping(pins):
            self.elsewhere.read_bytes()              # a plain read under P, outside every allowed root
            return verify(pins)

        with patch.object(data, "verify_pins", snooping):
            rc = self.run_guarded(self.member_cli(out, "--input-root", str(self.stage)))
        self.assertEqual(rc, 8)
        self.assertIn("a plain read of", json.loads((out / "STOP.json").read_text())["error"])

    def test_a_root_that_is_or_contains_the_protected_tree_is_refused(self):
        for root in (self.top, self.top.parent):
            rc, err = self.make_table("--input-root", str(root))
            self.assertEqual(rc, 8, root)
            self.assertIn("may not be or contain the protected tree", err)

    def test_a_cli_file_outside_the_roots_is_refused_before_it_is_read(self):
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        out = self.out_root / "m1"
        self.elsewhere.write_text("{not json")          # parsing it would raise a different error
        reads, read_bytes = [], Path.read_bytes

        def snooping(path):
            reads.append(Path(path))
            return read_bytes(path)

        with patch.object(Path, "read_bytes", snooping):
            rc, err = self.guarded(data.main, self.member_cli(out, "--input-root", str(self.stage), "--read-pins",
                                                              str(self.elsewhere)))
        self.assertNotIn(self.elsewhere, reads, "the file outside the roots was read before the refusal")
        self.assertEqual(rc, 8)
        self.assertIn(f"outside the allowed roots (out-root, wrapper, producer, --input-root): {self.elsewhere}", err)
        self.assertFalse(out.exists(), "the refusal comes before the attempt directory is made")

    def test_a_symlink_out_of_a_root_is_refused(self):
        link = self.stage / "linked.npz"
        link.symlink_to(self.elsewhere)
        argv = json.loads(self.task.read_text())
        self.task.write_text(json.dumps([*argv, "--truth", str(link)]))
        rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn("outside the allowed roots", err)

    def test_an_input_root_on_a_cov2d_path_is_refused_before_any_open(self):
        fenced = self.top / "fenced"
        fenced.mkdir()
        fence = self.top / "fence.json"
        fence.write_text(json.dumps({"cov2d_protected_paths": [str(fenced)]}))
        with patch.object(data, "FENCE", fence), patch.object(data, "FENCE_SHA", data.common.sha256_file(fence)):
            rc, err = self.make_table("--input-root", str(self.stage), "--input-root", str(fenced))
        self.assertEqual(rc, 8)
        self.assertIn(f"intersects a cov2d protected path: {fenced}", err)
        self.assertFalse(self.table.exists())

    def test_a_tape_component_is_refused(self):
        tape = self.top / "stage" / ".tape"
        tape.mkdir()
        rc, err = self.make_table("--input-root", str(self.stage), "--input-root", str(tape))
        self.assertEqual(rc, 8)
        self.assertIn(".tape", err)

    # ---- read 1 of #1913 at 125bfe45 and cov2d's fence review: each reproduction is a test here, RED at 125bfe45
    def fence(self, *paths):
        """The cov2d fence replaced by ``paths`` (pinned, as the real one is)."""
        fence = self.top / "fence.json"
        fence.write_text(json.dumps({"cov2d_protected_paths": [str(p) for p in paths]}))
        return patch.multiple(data, FENCE=fence, FENCE_SHA=data.common.sha256_file(fence))

    def add_argv(self, *tokens):
        argv = json.loads(self.task.read_text())
        self.task.write_text(json.dumps([*argv, *tokens]))

    def planted(self, *parts):
        path = self.top.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"a cov2d protected file")
        return path

    def test_an_out_root_spelled_through_a_symlink_alias_passes(self):
        # B1a: the alias spelling of --out-root is a root, so --table and --out spelled through it pass
        real, alias = self.out_root, self.top / "alias"
        alias.symlink_to(real)
        self.out_root, self.table = alias, alias / "table.npz"
        rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.run_guarded(self.member_cli(alias / "m1", "--input-root", str(self.stage))), 0)
        self.assertEqual(json.loads((real / "m1" / "run.json").read_text())["verdict"], "PASS")

    def test_relative_empty_or_dotdot_roots_are_refused_before_they_are_resolved(self):
        # B2: a root is validated as written, before resolve() could make it absolute or erase a '..'
        with contextlib.chdir(self.top):
            for kw in ({"producer": "producer"}, {"out_root": "out"},
                       {"out_root": str(self.top / "missing" / ".." / "out")},
                       {"producer": str(self.top / "missing" / ".." / "producer")}):
                rc, err = self.make_table("--input-root", str(self.stage), **kw)
                self.assertEqual(rc, 8, kw)
                self.assertIn("must be absolute, with no '..' or '.tape' component", err)
                self.assertFalse(self.table.exists(), kw)
            rc, err = self.make_table("--input-root", "stage/inputs")
            self.assertEqual(rc, 8)
            self.assertIn("must be absolute", err)
            with self.assertRaises(SystemExit) as raised:        # Path('') is '.': argparse refuses the empty spelling
                self.make_table("--input-root", "")
            self.assertEqual(raised.exception.code, 2)

    def test_a_tape_component_erased_by_dotdot_is_refused(self):
        # B2: abspath() and resolve() both erase '.tape/..': the rule reads the spelling as written
        (self.stage / ".tape").mkdir()                  # so the spelling opens, as it would on the cluster
        argv = json.loads(self.task.read_text())
        argv[argv.index("--npz") + 1] = str(self.stage / ".tape" / ".." / self.world.signal.name)
        self.task.write_text(json.dumps(argv))
        rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn(".tape", err)
        self.assertFalse(self.table.exists())

    def test_relative_or_listed_argv_paths_are_refused(self):
        # B2 + cov2d item 2: a producer file option's value must be absolute even with no '/', a path-like value must
        # be absolute, and one value names one path (no ':' or ',' list), so ROOT can open nothing the check missed
        listed = f"--truth={self.stage / self.world.signal.name}:{self.elsewhere}"
        for tokens, needle in ((["--flux-universe-file=x.root"], "must be absolute"),
                               (["--flux-universe-file", "x.root"], "must be absolute"),
                               (["--eavail-ratio", "inputs/x.json"], "must be absolute"),
                               (["-I/usr/include"], "must be absolute"),
                               ([listed], "names a list of paths")):
            original = self.task.read_text()
            self.add_argv(*tokens)
            rc, err = self.make_table("--input-root", str(self.stage))
            self.task.write_text(original)
            self.assertEqual(rc, 8, tokens)
            self.assertIn(needle, err, tokens)
            self.assertFalse(self.table.exists(), tokens)

    def test_an_option_value_outside_the_roots_is_refused(self):
        # M5b, made semantic: an --option=value's value is scanned like a separate token
        self.add_argv(f"--truth={self.elsewhere}")
        rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn(f"outside the allowed roots (out-root, wrapper, producer, --input-root): {self.elsewhere}", err)

    def test_a_flux_universe_file_outside_the_roots_is_refused(self):
        # REPORT-11 pt 3: ROOT opens --flux-universe-file where the audit hook cannot see it; the static check pins it
        flux = self.top / "elsewhere" / "flux.root"
        flux.write_bytes(b"not a ROOT file")
        self.add_argv(f"--flux-universe-file={flux}")
        rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn(f"outside the allowed roots (out-root, wrapper, producer, --input-root): {flux}", err)

    def test_empty_relocation_values_and_read_pin_keys_are_refused(self):
        # B2: an empty spelling is the working directory, which can lie inside a root
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        for n, (opt, doc) in enumerate((("--relocation", {"bank": {"/saved/cv.npz": ""}}),
                                        ("--read-pins", {"": "a" * 64}))):
            spec = self.deploy / "attempt" / f"spec{n}.json"
            spec.write_text(json.dumps(doc))
            out, calls = self.out_root / f"m{n}", self.world.writer_calls
            with contextlib.chdir(self.deploy):
                rc, err = self.guarded(self.run_world, self.member_cli(out, "--input-root", str(self.stage), opt,
                                                                       str(spec)), "float64")
            self.assertEqual(rc, 8, opt)
            self.assertFalse(out.exists(), opt)
            self.assertEqual(self.world.writer_calls, calls, opt)

    def test_a_fenced_root_is_refused_before_any_path_is_resolved_or_probed(self):
        # B3a/b: the fence loads first, and check_paths tests the spelling before it resolves anything
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        calls, resolve, lexists = [], Path.resolve, os.path.lexists

        def resolving(path, *args, **kw):
            calls.append(Path(path))
            return resolve(path, *args, **kw)

        def probing(path):
            calls.append(Path(path))
            return lexists(path)

        alias = self.top / "fence-alias"
        alias.symlink_to(self.out_root)
        # The fence's own entries are resolved once each (a metadata lookup on the entry, cov2d's note 3), so the
        # canonical spelling allows exactly that one call under the out-root; spelled through an alias, none.
        for entry, allowed in ((self.out_root, [self.out_root]), (alias, [])):
            for cli in (self.table_cli("--input-root", str(self.stage)),
                        self.member_cli(self.out_root / "m1", "--input-root", str(self.stage))):
                calls.clear()
                with self.fence(entry), patch.object(Path, "resolve", resolving), \
                        patch.object(data.os.path, "lexists", probing):
                    rc, err = self.guarded(data.main, cli)
                self.assertEqual(rc, 8, entry)
                self.assertIn(f"intersects a cov2d protected path: {self.out_root}", err)
                self.assertEqual([p for p in calls if p.is_relative_to(self.out_root)], allowed, entry)

    def test_a_root_that_contains_a_cov2d_path_is_refused(self):
        # cov2d MAJOR: a root above a fenced path would let the guard pass every plain read below it
        fenced = self.planted("stage", "inputs", "sub", "fenced.npz")
        with self.fence(fenced):
            rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn(f"contains the cov2d protected path {fenced}", err)
        self.assertFalse(self.table.exists())

    def test_an_argv_token_naming_a_cov2d_path_is_refused(self):
        # cov2d item 2: a fenced path anywhere in a token, at a path boundary
        fenced = self.planted("fenced", "x.npz")
        self.add_argv(f"--truth=nominal:{fenced}")
        with self.fence(fenced):
            rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn(f"names the cov2d protected path {fenced}", err)
        self.assertFalse(self.table.exists())

    def test_an_o_noatime_open_of_a_cov2d_path_is_refused_by_the_guard(self):
        # cov2d item 1: ess lets an O_NOATIME open through anywhere; the 36 are refused for every open
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        fenced, out, verify = self.planted("fenced", "x.npz"), self.out_root / "m1", data.verify_pins

        def snooping(pins):
            os.close(os.open(fenced, os.O_RDONLY | os.O_NONBLOCK))     # the stand-in O_NOATIME open
            return verify(pins)

        with self.fence(fenced), patch.object(data.os, "O_NOATIME", os.O_NONBLOCK, create=True), \
                patch.object(data, "verify_pins", snooping):
            rc = self.run_guarded(self.member_cli(out, "--input-root", str(self.stage)))
        self.assertEqual(rc, 8)
        self.assertIn(f"an open of the cov2d protected path {fenced}", json.loads((out / "STOP.json").read_text())["error"])

    def test_a_listing_of_a_cov2d_directory_is_refused_by_the_guard(self):
        # cov2d note 1: os.listdir / os.scandir are audited; a listing through a symlinked directory is refused too
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        fenced = self.planted("fenced", "dir", "x.npz").parent
        link = self.stage / "linked-dir"
        link.symlink_to(fenced)
        for n, lister in enumerate((os.listdir, lambda p: list(os.scandir(p)))):
            out, verify = self.out_root / f"m{n}", data.verify_pins

            def snooping(pins):
                lister(link)
                return verify(pins)

            with self.fence(fenced), patch.object(data, "verify_pins", snooping):
                rc = self.run_guarded(self.member_cli(out, "--input-root", str(self.stage)))
            self.assertEqual(rc, 8)
            self.assertIn(f"a listing of the cov2d protected path {fenced}",
                          json.loads((out / "STOP.json").read_text())["error"])

    def test_a_cov2d_path_spelled_through_a_symlink_is_still_contained(self):
        # cov2d note 3: the fence spelled through a symlinked component; the root spelled by the real path
        real = self.planted("stage", "inputs", "sub", "fenced.npz")
        alias = self.top / "fence-alias"
        alias.symlink_to(real.parent)
        with self.fence(alias / real.name):
            rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 8)
        self.assertIn(f"contains the cov2d protected path {real}", err)
        self.assertFalse(self.table.exists())

    def test_a_member_reads_a_table_under_another_pass_root(self):
        # NB4 (i): the repeat layout; dropping the table-directory root fails this test
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        self.out_root = self.top / "repeat"
        self.out_root.mkdir()
        out = self.out_root / "m1"
        self.assertEqual(self.run_guarded(self.member_cli(out, "--input-root", str(self.stage))), 0)
        self.assertEqual(json.loads((out / "run.json").read_text())["verdict"], "PASS")

    def free_member(self, val_done=None, receipts=None, before_out=False):
        """make-table 139, then one reference-free member; returns (rc, its out directory), or (rc, stderr) for a
        refusal expected before the attempt directory is made (before_out)."""
        self.table = self.out_root / "table139.npz"
        self.assertEqual(self.make_table("--input-root", str(self.stage), "--definition", "139")[0], 0)
        free = self.out_root / "free"
        cli = self.guarded_free_cli(free, self.table, val_done)

        def run(cli, dtype):
            with patch.object(data, "RECEIPT_REPO", receipts or self.repo):
                if before_out:              # refused before the writer: no writer patches, and stderr is kept
                    return data.main([*cli, "--dtype", dtype])
                return self.run_world(cli, dtype)

        if before_out:
            rc, err = self.guarded(run, cli, "float64")
            self.assertFalse(free.exists(), "the refusal comes before the attempt directory is made")
            return rc, err
        return self.run_guarded(cli, run), free

    def test_a_validation_under_another_pass_root_passes(self):
        # REPORT-11 pt 2: the validation pass's output is a root of a reference-free member
        val = self.top / "mainpass" / "validation"
        val.mkdir(parents=True)
        for f in self.val_done.parent.iterdir():
            (val / f.name).write_bytes(f.read_bytes())
        rc, free = self.free_member(val / data.DONE)
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads((free / "run.json").read_text())["verdict"], "PASS")

    def test_a_validation_record_on_a_cov2d_path_is_refused_before_it_is_opened(self):
        # B3c: the done chain's derived SHA256SUMS and run record are checked before they are opened
        fenced = self.planted("fenced", "SHA256SUMS")
        sums = self.val_done.parent / "SHA256SUMS"
        fenced.write_bytes(sums.read_bytes())
        sums.unlink()
        sums.symlink_to(fenced)
        with self.fence(fenced):
            rc, free = self.free_member()
        self.assertEqual(rc, 8)
        self.assertIn(f"intersects a cov2d protected path: {sums}", json.loads((free / "STOP.json").read_text())["error"])

    def git(self, *args):
        import subprocess
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)

    def receipts_worktree(self):
        """The receipts as a linked worktree inside the wrapper checkout (a root) of a repository outside the roots."""
        main = self.top / "elsewhere" / "gitmain"
        (main / "receipts").mkdir(parents=True)
        (main / "receipts" / "binding.txt").write_bytes(self.receipt.read_bytes())
        self.git("init", "-q", str(main))
        self.git("-C", str(main), "add", "receipts")
        self.git("-C", str(main), "commit", "-qm", "receipts")
        wt = self.deploy / "receipts-wt"
        self.git("-C", str(main), "worktree", "add", "-q", "--detach", str(wt))
        return main, wt

    def test_a_git_directory_outside_the_roots_is_refused(self):
        # B1b: git reads its metadata in a child process the audit hook never sees
        _, wt = self.receipts_worktree()
        rc, err = self.free_member(receipts=wt, before_out=True)
        self.assertEqual(rc, 8)
        self.assertIn(f"the git directory of {wt} lies on a protected tree outside the allowed roots", err)

    def test_a_git_common_directory_outside_the_roots_is_refused(self):
        # B1b: the per-worktree git directory inside a root, its common directory outside
        main, wt = self.receipts_worktree()
        admin = self.deploy / "receipts-admin"
        (main / ".git" / "worktrees" / wt.name).rename(admin)
        (admin / "commondir").write_text(f"{main / '.git'}\n")
        (wt / ".git").write_text(f"gitdir: {admin}\n")
        rc, err = self.free_member(receipts=wt, before_out=True)
        self.assertEqual(rc, 8)
        self.assertIn(f"the git common directory of {wt} lies on a protected tree outside the allowed roots", err)


    # ---- read 2 of #1913 (at 9418894e), item 1: git's own files and environment
    def receipts_in_root(self, linked=False):
        """The receipts repository inside the wrapper checkout (a root); with ``linked``, a linked worktree of it."""
        main = self.deploy / "gitmain"
        (main / "receipts").mkdir(parents=True)
        (main / "receipts" / "binding.txt").write_bytes(self.receipt.read_bytes())
        self.git("init", "-q", str(main))
        self.git("-C", str(main), "add", "receipts")
        self.git("-C", str(main), "commit", "-qm", "receipts")
        if not linked:
            return main
        wt = self.deploy / "receipts-wt"
        self.git("-C", str(main), "worktree", "add", "-q", "--detach", str(wt))
        return wt

    def test_receipts_in_a_worktree_linked_inside_a_root_pass(self):
        # the production topology (pilot_login.sh:109): a linked worktree whose git and common directories lie in the
        # wrapper checkout, a root
        rc, free = self.free_member(receipts=self.receipts_in_root(linked=True))
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads((free / "run.json").read_text())["verdict"], "PASS")

    def test_a_git_metadata_file_on_a_cov2d_path_is_refused_before_it_is_read(self):
        # read 2, item 1: commondir symlinked to a fenced file holding the legitimate pointer
        wt = self.receipts_in_root(linked=True)
        commondir = self.deploy / "gitmain" / ".git" / "worktrees" / wt.name / "commondir"
        fenced = self.planted("fenced", "commondir")
        fenced.write_bytes(commondir.read_bytes())
        commondir.unlink()
        commondir.symlink_to(fenced)
        reads, read_text = [], Path.read_text

        def snooping(path, *args, **kw):
            reads.append(Path(path))
            return read_text(path, *args, **kw)

        with self.fence(fenced), patch.object(Path, "read_text", snooping):
            rc, err = self.free_member(receipts=wt, before_out=True)
        self.assertEqual(rc, 8)
        self.assertIn(f"intersects a cov2d protected path: {commondir}", err)
        self.assertNotIn(commondir, reads, "the fenced commondir was read")

    def test_git_runs_with_no_inherited_git_variable(self):
        # read 2, item 1: GIT_INDEX_FILE / GIT_DIR would point git's reads elsewhere; the wrapper removes them
        repo = self.receipts_in_root()
        decoy = self.top / "elsewhere" / "decoy-index"
        decoy.write_bytes(b"not an index")
        before = dict(os.environ)
        with patch.dict(os.environ, {"GIT_INDEX_FILE": str(decoy), "GIT_DIR": str(self.top / "elsewhere")}):
            rc, free = self.free_member(receipts=repo)
            self.assertEqual(os.environ["GIT_INDEX_FILE"], str(decoy), "the environment is restored afterwards")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads((free / "run.json").read_text())["verdict"], "PASS")
        self.assertEqual(dict(os.environ), before)

    def test_a_git_config_include_or_alternates_is_refused(self):
        # read 2, item 1: a config include, and a dangling alternates symlink (exists() calls it absent)
        repo = self.receipts_in_root()
        config = repo / ".git" / "config"
        original = config.read_text()
        alternates = repo / ".git" / "objects" / "info" / "alternates"
        for setup, needle in ((lambda: config.write_text(original + f"[include]\n\tpath = {self.elsewhere}\n"),
                               "includes another file"),
                              (lambda: alternates.symlink_to(self.top / "missing"), "borrows from elsewhere")):
            config.write_text(original)
            setup()
            rc, err = self.free_member(receipts=repo, before_out=True)
            self.assertEqual(rc, 8, needle)
            self.assertIn(needle, err)
            self.table.unlink()


    def test_a_legitimate_path_that_ends_in_a_cov2d_spelling_passes(self):
        # read 2, item 3: the fence match has a boundary on both sides; a staged path whose tail spells a fenced
        # path is not that path
        fenced = self.planted("fenced", "x.npz")
        legit = Path(str(self.stage) + str(fenced))
        legit.parent.mkdir(parents=True)
        legit.write_bytes(b"a staged file")
        self.add_argv(f"--truth={legit}")
        with self.fence(fenced):
            rc, err = self.make_table("--input-root", str(self.stage))
        self.assertEqual(rc, 0, err)

    def test_an_open_through_a_tape_path_is_refused_by_the_guard(self):
        # read 2, item 3: a derived file symlinked into a .tape directory inside a root
        self.assertEqual(self.make_table("--input-root", str(self.stage))[0], 0)
        tape = self.stage / ".tape"
        tape.mkdir()
        (tape / "cv.npz").write_bytes(b"recalled from tape")
        link = self.stage / "cv.npz"
        link.symlink_to(tape / "cv.npz")
        out, verify = self.out_root / "m1", data.verify_pins

        def snooping(pins):
            link.read_bytes()
            return verify(pins)

        with patch.object(data, "verify_pins", snooping):
            rc = self.run_guarded(self.member_cli(out, "--input-root", str(self.stage)))
        self.assertEqual(rc, 8)
        self.assertIn("an open of a .tape path", json.loads((out / "STOP.json").read_text())["error"])


def repo_of(module):
    """The real wrapper checkout (the producer of the modules this test imported), whatever data.REPO is patched to."""
    return Path(module.__file__).resolve().parents[2]


if __name__ == "__main__":
    unittest.main()
