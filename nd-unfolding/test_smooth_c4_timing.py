"""Exercise the actual K1 entry point with synthetic archives."""

import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from unittest import mock

import numpy as np

import s5n_pseudo as pseudo
import smooth_candidate as candidate
import smooth_c4_timing as timing


HERE = Path(__file__).resolve().parent
PLANT = 0.12345678
REFUSAL = f"planted refusal {PLANT}"
THREAD_ENV = dict(OMP_NUM_THREADS="32", OPENBLAS_NUM_THREADS="32", MKL_NUM_THREADS="32")
HAS_TORCH = importlib.util.find_spec("torch") is not None


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TimingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.npz = self.dir / "in.npz"
        self.bkg = self.dir / "bkg.npz"
        self.config = self.dir / "config:manifest.json"
        self.out = self.dir / "timing.json"
        rng = np.random.default_rng(9)
        signal = rng.uniform(0.1, 0.9, size=(60, 5))
        self.template = rng.uniform(0.1, 0.9, size=(40, 5))
        shape = (1,) * 5
        np.savez(self.npz, MCgen=signal, MCreco=signal, measured=np.empty((0, 5)),
                 pass_reco=np.ones(60, bool), pass_truth=np.ones(60, bool),
                 w_truth=np.full(60, 7.0), w_reco=np.full(60, 7.0), measured_weights=np.empty(0),
                 denom_nd=np.ones(shape), flux=[1.0], data_pot=1.0, n_nucleons=1.0, nedges=5,
                 **{f"edges_{i}": [0.0, 1.0] for i in range(5)})
        self.write_background(sha(self.npz))
        self.doc = candidate.build_c4_manifest(self.template, 3, 128)
        candidate.write_manifest(self.doc, self.config)
        self.original_files = {p.name for p in self.dir.iterdir()}
        self.patch(mock.patch.dict(os.environ, THREAD_ENV))
        self.unfold = self.patch(mock.patch.object(pseudo.s5c_unfold, "unfold",
                                                   side_effect=AssertionError("unfold reached")))
        self.product = self.patch(mock.patch.object(pseudo, "write_product",
                                                    side_effect=AssertionError("product reached")))
        self.observed = self.patch(mock.patch.object(pseudo, "build_data",
                                                     side_effect=AssertionError("observed path reached")))
        self.pseudo_main = self.patch(mock.patch.object(pseudo, "main", wraps=pseudo.main))
        self.clock = self.patch(mock.patch.object(candidate, "time",
                                                  types.SimpleNamespace(perf_counter=mock.Mock(return_value=0.0))))

    def patch(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def write_background(self, input_sha):
        np.savez(self.bkg, bkg_reco=self.template, bkg_w=np.ones(len(self.template)),
                 bkg_nd=np.ones((1,) * 5), meta=json.dumps({"npz_sha256": input_sha}))

    def argv(self, **overrides):
        options = {"config": f"{self.config}:{sha(self.config)}", "npz": str(self.npz), "bkg": str(self.bkg),
                   "expect-npz-sha256": sha(self.npz), "expect-bkg-sha256": sha(self.bkg),
                   "pseudo-seed": "700000", "out": str(self.out)}
        options.update(overrides)
        return [arg for name, value in options.items() if value is not None for arg in (f"--{name}", value)]

    def run_timing(self, argv=None):
        before = vars(candidate).copy(), vars(pseudo).copy(), pseudo.s5c_unfold.unfold
        self.stdout, self.stderr = io.StringIO(), io.StringIO()
        with tempfile.TemporaryFile() as native, redirect_stdout(self.stdout), redirect_stderr(self.stderr):
            saved = [os.dup(fd) for fd in (1, 2)]
            try:
                for fd in (1, 2):
                    os.dup2(native.fileno(), fd)
                try:
                    status = timing.main(self.argv() if argv is None else argv)
                except SystemExit as exc:
                    status = exc.code
            finally:
                for fd, original in enumerate(saved, 1):
                    os.dup2(original, fd)
                    os.close(original)
            native.seek(0)
            self.assertEqual(native.read(), b"")
        self.assertEqual(before, (vars(candidate), vars(pseudo), pseudo.s5c_unfold.unfold))
        self.unfold.assert_not_called()
        self.product.assert_not_called()
        self.observed.assert_not_called()
        return status

    def stand_ins(self):
        self.torch = types.ModuleType("torch")
        self.torch.get_num_threads = mock.Mock(return_value=32)
        self.torch.get_num_interop_threads = mock.Mock(return_value=7)
        self.torch.__version__ = "test-torch"
        self.mlp = types.ModuleType("mlp_refine")
        self.mlp.MLPRefusal = type("MLPRefusal", (ValueError,), {})
        self.mlp._minibatch_loss = object()
        self.original_loss = self.mlp._minibatch_loss
        self.fit = mock.Mock(side_effect=self.planted_fit)
        self.mlp.refine_stay_positive_mlp = self.fit
        self.patch(mock.patch.dict(sys.modules, torch=self.torch, mlp_refine=self.mlp))
        self.clock.perf_counter.side_effect = (10.0, 10.25123456789)

    def planted_fit(self, feat, signed, **settings):
        self.assertIs(self.mlp._minibatch_loss, self.original_loss)
        self.assertIn("torch.get_num_threads() = 32", self.stdout.getvalue())
        self.assertIn("torch.get_num_interop_threads() = 7", self.stdout.getvalue())
        print(PLANT)
        print(PLANT, file=sys.stderr)
        for fd in (1, 2):
            os.write(fd, f"{PLANT}\n".encode())
        return np.full(len(signed), PLANT), np.full(len(signed), PLANT), PLANT

    def check_private(self):
        printed = self.stdout.getvalue() + self.stderr.getvalue()
        self.assertNotIn(str(PLANT), printed)
        self.assertNotIn(REFUSAL, printed)
        if self.out.exists():
            self.assertNotIn(str(PLANT), self.out.read_text())
            self.assertNotIn(REFUSAL, self.out.read_text())

    def check_files(self, *added):
        self.assertEqual({p.name for p in self.dir.iterdir()}, self.original_files | set(added))

    def check_receipt(self, doc, torch_version, interop, packages=version):
        expected = {
            "schema": "smooth-c4-timing/1", "config_sha256": sha(self.config),
            "layers": 3, "width": 128, "epochs": 20, "batch_size": 4096,
            "threads": 32, "torch_num_threads": 32, "torch_num_interop_threads": interop,
        }
        for key, value in expected.items():
            self.assertEqual(doc[key], value)
        self.assertEqual(set(doc), set(expected) | {
            "seconds", "seconds_total", "rows", "versions", "cpu_model", "code_sha256",
        })
        self.assertGreater(doc["rows"], 0)
        self.assertGreaterEqual(doc["seconds"], 0)
        self.assertGreaterEqual(doc["seconds_total"], 0)
        self.assertTrue(doc["cpu_model"])
        self.assertEqual(doc["versions"]["torch"], torch_version)
        self.assertEqual(doc["versions"]["numpy"], np.__version__)
        self.assertEqual(set(doc["versions"]), {"python", "numpy", "torch", "sympy", "mpmath"})
        self.assertEqual(doc["versions"]["python"], sys.version.split()[0])
        for name in ("sympy", "mpmath"):
            try:
                expected_version = packages(name)
            except PackageNotFoundError:
                expected_version = None
            self.assertEqual(doc["versions"][name], expected_version)
        names = ("smooth_c4_timing", "smooth_candidate", "s5e_candidate", "s5e_deform",
                 "s5n_pseudo", "s5c_pseudo", "s5c_unfold", "xsec_nd", "omnifold_nn_core", "writer_temp")
        refinements = ("mlp_refine", "spl_refine", "srff_refine", "unfold_2d_omnifold_unbinned")
        paths = [HERE / f"{name}.py" for name in names]
        paths += [HERE.parent / "2d-unfolding" / f"{name}.py" for name in refinements]
        self.assertEqual(doc["code_sha256"], {p.name: sha(p) for p in paths})

    def test_one_fit_and_only_timing_receipt(self):
        self.stand_ins()
        # Observe the output right before publication to check that it is already whole.
        link = os.link

        def check_link(src, dst):
            self.assertFalse(self.out.exists())
            self.assertEqual(Path(dst), self.out)
            self.assertEqual(json.loads(Path(src).read_text())["schema"], "smooth-c4-timing/1")
            link(src, dst)

        now = types.SimpleNamespace(perf_counter=mock.Mock(side_effect=(100.0, 104.5)))
        packages = {"sympy": "test-sympy", "mpmath": "test-mpmath"}
        with (mock.patch.object(timing, "time", now),
              mock.patch.object(timing, "version", side_effect=packages.__getitem__),
              mock.patch.object(timing, "_cpu_model", return_value="test CPU model"),
              mock.patch.object(timing.os, "link", side_effect=check_link) as publish):
            self.assertEqual(self.run_timing(), 0)
        publish.assert_called_once()
        self.fit.assert_called_once()
        self.assertIs(self.mlp._minibatch_loss, self.original_loss)
        self.assertEqual(self.stdout.getvalue().splitlines(), [
            "torch.get_num_threads() = 32", "torch.get_num_interop_threads() = 7",
        ])
        self.assertEqual(self.stderr.getvalue(), "")
        self.pseudo_main.assert_called_once_with([
            "--npz", str(self.npz), "--bkg", str(self.bkg),
            "--expect-npz-sha256", sha(self.npz), "--expect-bkg-sha256", sha(self.bkg),
            "--bkg-mode", "negweight-refined", "--truth", "nominal", "--amplitude", "0",
            "--pseudo-seed", "700000", "--threads", "32", "--out", str(self.out),
        ])
        feat, signed = self.fit.call_args.args
        fit_options = self.fit.call_args.kwargs
        self.assertEqual((fit_options["n_hidden"], fit_options["width"]), (3, 128))
        self.assertEqual((fit_options["epochs"], fit_options["batch_size"]), (20, 4096))
        self.assertTrue(np.any(signed > 0) and np.any(signed < 0))
        receipt = json.loads(self.out.read_text())
        self.check_receipt(receipt, "test-torch", 7, packages.__getitem__)
        self.assertEqual(receipt["cpu_model"], "test CPU model")
        self.assertEqual(receipt["rows"], len(feat))
        self.assertEqual(receipt["seconds"], 10.25123456789 - 10.0)
        self.assertEqual(receipt["seconds_total"], 4.5)
        self.check_private()
        self.check_files(self.out.name)

    def test_cli_rejects_bad_options_before_importing_torch(self):
        self.stand_ins()
        bad = [
            self.argv() + tail for tail in (["--data"], ["--data=false"], ["--dat"], ["--help"],
                                          ["--threads", "32"], ["--truth", "nominal"], ["--", "--data"],
                                          ["--pseudo-seed", "700000"], ["unexpected"])
        ] + [self.argv(**overrides) for overrides in (
            {"pseudo-seed": "700001"}, {"pseudo-seed": None}, {"out": None},
            {"config": str(self.config)}, {"config": f"{self.config}:bad"},
            {"expect-npz-sha256": "bad"}, {"expect-bkg-sha256": "bad"},
        )]
        bad.append(["--pseudo-s" if arg == "--pseudo-seed" else arg for arg in self.argv()])
        for argv in bad:
            with self.subTest(argv=argv):
                self.assertEqual(self.run_timing(argv), 2)
        self.torch.get_num_threads.assert_not_called()
        self.fit.assert_not_called()
        self.check_files()

    def test_refuses_existing_out_even_dangling_symlink(self):
        self.stand_ins()
        self.out.write_text("old receipt")
        self.assertEqual(self.run_timing(), 2)
        self.assertEqual(self.out.read_text(), "old receipt")
        self.out.unlink()
        self.out.symlink_to(self.dir / "absent")
        self.assertEqual(self.run_timing(), 2)
        self.assertTrue(self.out.is_symlink())
        self.fit.assert_not_called()
        self.check_files(self.out.name)

    def test_thread_environment_and_readback(self):
        self.stand_ins()
        for name in THREAD_ENV:
            for value in (None, "1", "032"):
                with self.subTest(name=name, value=value), mock.patch.dict(os.environ):
                    if value is None:
                        del os.environ[name]
                    else:
                        os.environ[name] = value
                    self.assertEqual(self.run_timing(), 2)
        self.torch.get_num_threads.assert_not_called()
        self.torch.get_num_threads.return_value = 31
        self.assertEqual(self.run_timing(), 3)
        self.assertEqual(self.stdout.getvalue().splitlines(), [
            "torch.get_num_threads() = 31", "torch.get_num_interop_threads() = 7",
        ])
        self.pseudo_main.assert_not_called()
        self.fit.assert_not_called()
        self.check_files()

    def test_refuses_wrong_config(self):
        self.stand_ins()
        for doc in (
            candidate.build_c4_manifest(self.template, 2, 128),
            candidate.build_c4_manifest(self.template, 3, 64),
            dict(self.doc, epochs=19), dict(self.doc, batch_size=128),
            dict(candidate.build_c2_manifest(self.template, candidate.N_ROWS, 64, 1e-3, 5, 1e-10, 10, 32),
                 n_hidden=3, width=128),
        ):
            with self.subTest(schema=doc["schema"], width=doc.get("width"), layers=doc.get("n_hidden")):
                candidate.write_manifest(doc, self.config)
                self.assertEqual(self.run_timing(), 2)
        candidate.write_manifest(self.doc, self.config)
        self.assertEqual(self.run_timing(self.argv(config=f"{self.config}:{'0' * 64}")), 2)
        self.pseudo_main.assert_not_called()
        self.fit.assert_not_called()
        self.check_files()

    def test_input_errors_have_no_receipt(self):
        self.stand_ins()
        for key in ("expect-npz-sha256", "expect-bkg-sha256"):
            self.assertEqual(self.run_timing(self.argv(**{key: "0" * 64})), 1)
        bad_template = candidate.build_c4_manifest(self.template + 1, 3, 128)
        candidate.write_manifest(bad_template, self.config)
        self.assertEqual(self.run_timing(), 1)
        candidate.write_manifest(self.doc, self.config)
        self.write_background("0" * 64)
        self.assertEqual(self.run_timing(), 4)
        self.fit.assert_not_called()
        self.check_files()

    def test_fit_refusal_is_private_and_minimal(self):
        self.stand_ins()

        def refuse(*args, **kwargs):
            print(REFUSAL, file=sys.stderr)
            raise self.mlp.MLPRefusal(REFUSAL)

        self.fit.side_effect = refuse
        now = types.SimpleNamespace(perf_counter=mock.Mock(side_effect=(30.0, 32.5)))
        with mock.patch.object(timing, "time", now):
            self.assertEqual(self.run_timing(), 4)
        self.fit.assert_called_once()
        self.assertEqual(json.loads(self.out.read_text()), {"refused": True, "seconds": 2.5})
        self.check_private()
        self.check_files(self.out.name)

    def test_unexpected_failures_keep_status_and_drop_output(self):
        self.stand_ins()
        failures = ((RuntimeError(REFUSAL), 1), (SystemExit(17), 17),
                    (SystemExit(REFUSAL), 1), (SystemExit(0), 1), (KeyboardInterrupt(REFUSAL), 130))
        for exc, code in failures:
            with self.subTest(error=type(exc), code=code):
                self.clock.perf_counter.side_effect = (5.0,)
                self.fit.side_effect = exc
                self.assertEqual(self.run_timing(), code)
                self.assertEqual(self.stderr.getvalue(), f"smooth_c4_timing: no timing, stopped by {type(exc).__name__}, exit code {code}\n")
                self.check_private()
                self.check_files()
        self.assertEqual(self.fit.call_count, len(failures))

    def test_no_template_cannot_start_an_unfold(self):
        self.stand_ins()
        build = pseudo.build_pseudo

        def signal_only(*args, **kwargs):
            exp, truth, info = build(*args, **kwargs)
            exp["tmpl_w"][:] = 0
            return exp, truth, info

        with mock.patch.object(pseudo, "build_pseudo", side_effect=signal_only):
            self.assertEqual(self.run_timing(), 1)
        self.fit.assert_not_called()
        self.check_files()

    def test_output_race_and_serialization_error_leave_no_partial(self):
        self.stand_ins()
        with mock.patch.object(timing.json, "dump", side_effect=ValueError):
            self.assertEqual(self.run_timing(), 1)
        self.check_files()

        link = os.link

        def race(src, dst):
            Path(dst).write_text("another writer")
            link(src, dst)

        self.clock.perf_counter.side_effect = (1.0, 2.0)
        with mock.patch.object(timing.os, "link", side_effect=race):
            self.assertEqual(self.run_timing(), 1)
        self.assertEqual(self.out.read_text(), "another writer")
        self.check_files(self.out.name)

    def test_product_guard_and_success_without_a_fit(self):
        self.stand_ins()
        self.pseudo_main.side_effect = lambda argv: pseudo.write_product(self.out, {}, {})
        self.assertEqual(self.run_timing(), 1)
        self.pseudo_main.side_effect = None
        self.pseudo_main.return_value = 0
        self.assertEqual(self.run_timing(), 1)
        self.fit.assert_not_called()
        self.check_files()

    @unittest.skipUnless(HAS_TORCH, "torch is not installed")
    def test_real_torch_small_fit(self):
        import torch

        self.clock.perf_counter.side_effect = time.perf_counter
        threads = torch.get_num_threads()
        try:
            torch.set_num_threads(32)
            self.assertEqual(self.run_timing(), 0)
        finally:
            torch.set_num_threads(threads)
        doc = json.loads(self.out.read_text())
        self.check_receipt(doc, torch.__version__, torch.get_num_interop_threads())
        self.assertGreater(doc["seconds"], 0)
        self.check_files(self.out.name)


if __name__ == "__main__":
    unittest.main()
