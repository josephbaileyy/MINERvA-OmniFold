"""Synthetic tests for the C4 development loss record."""

import ast
import builtins
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from types import ModuleType
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
MLP = HERE.parent / "2d-unfolding" / "mlp_refine.py"
sys.path.insert(0, str(HERE))
import smooth_c4_dev as dev

CONFIG_SHA = hashlib.sha256(b"synthetic config").hexdigest()
CONFIG_ARGS = ["--candidate", "C4", "--config", f"config.json:{CONFIG_SHA}", "--"]
PRODUCT_BYTES = b"synthetic unfold product\n"
BATCHES = [(4, 1.0), (4, 2.0), (2, 4.0),
           (4, 9.0), (4, 3.0), (2, 1.0),
           (4, 2.0), (4, 3.0), (2, 1.0)]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FakeTensor:
    def __init__(self, shape=(), value=None):
        self.shape = shape
        self.value = value

    def detach(self):
        return self.value


class SmoothRefusal(ValueError):
    pass


class DevelopmentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.product = self.tmp / "product.npz"
        self.record = self.tmp / "product.npz.loss.json"
        self.argv = [*CONFIG_ARGS, "--pseudo-seed", "7", "--out", str(self.product)]
        self.feat = np.arange(50, dtype=np.float64).reshape(10, 5)
        self.weights = np.array([2.0, -1.0] * 5)
        self.fit_settings = dict(epochs=3, batch_size=4, mean=self.feat.mean(axis=0))
        self.result = (object(), object(), object())
        self.batches = BATCHES.copy()
        self.n_fits = 1
        self.write_product = True
        self.code = 0
        self.error = None
        self.keyword_fit = False

        self.mlp = ModuleType("mlp_refine")
        self.original_fit = self.mlp.refine_stay_positive_mlp = mock.Mock(side_effect=self.fake_fit)
        self.original_loss = self.mlp._minibatch_loss = mock.Mock()
        self.smooth = ModuleType("smooth_candidate")
        self.smooth.SmoothRefusal = SmoothRefusal
        self.smooth.main = mock.Mock(side_effect=self.fake_main)
        self.enterContext(mock.patch.dict(sys.modules, smooth_candidate=self.smooth, mlp_refine=self.mlp))

    def fake_fit(self, feat, signed_w, **settings):
        for rows, value in self.batches:
            loss = FakeTensor(value=value)
            self.original_loss.return_value = loss
            logits, targets, weights = FakeTensor((rows,)), FakeTensor((rows,)), FakeTensor((rows,))
            self.assertIs(self.mlp._minibatch_loss(logits, targets, weights), loss)
            self.original_loss.assert_called_with(logits, targets, weights)
        return self.result

    def fake_main(self, argv):
        if argv[3] != CONFIG_ARGS[3]:
            raise SmoothRefusal("bad config digest")
        for _ in range(self.n_fits):
            if self.keyword_fit:
                fit = self.mlp.refine_stay_positive_mlp(feat=self.feat, signed_w=self.weights, **self.fit_settings)
            else:
                fit = self.mlp.refine_stay_positive_mlp(self.feat, self.weights, **self.fit_settings)
            self.assertIs(fit, self.result)
        if self.error is not None:
            raise self.error
        if self.write_product:
            self.product.write_bytes(PRODUCT_BYTES)
        return self.code

    def invoke(self, argv=None):
        with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr:
            code = dev.main(self.argv if argv is None else argv)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIs(self.mlp.refine_stay_positive_mlp, self.original_fit)
        self.assertIs(self.mlp._minibatch_loss, self.original_loss)
        return code, stderr.getvalue()

    def assert_files(self, *paths):
        self.assertEqual(set(self.tmp.iterdir()), set(paths))

    def test_record_bytes_and_unchanged_arguments(self):
        for equals in (False, True):
            with self.subTest(equals=equals):
                self.keyword_fit = equals
                argv = self.argv[:-2] + [f"--out={self.product}"] if equals else self.argv
                before = argv.copy()
                self.assertEqual(self.invoke(argv), (0, ""))
                self.smooth.main.assert_called_once_with(before)
                self.assertIs(self.smooth.main.call_args.args[0], argv)
                self.assertEqual(argv, before)
                call = self.original_fit.call_args
                self.assertEqual(self.original_fit.call_count, 1)
                if equals:
                    self.assertEqual(call.args, ())
                    self.assertIs(call.kwargs["feat"], self.feat)
                    self.assertIs(call.kwargs["signed_w"], self.weights)
                    self.assertEqual(set(call.kwargs), {*self.fit_settings, "feat", "signed_w"})
                else:
                    self.assertEqual(len(call.args), 2)
                    self.assertIs(call.args[0], self.feat)
                    self.assertIs(call.args[1], self.weights)
                    self.assertEqual(set(call.kwargs), set(self.fit_settings))
                for name, value in self.fit_settings.items():
                    self.assertIs(call.kwargs[name], value)
                self.assertEqual(self.original_loss.call_count, len(BATCHES))
                self.assertEqual(self.product.read_bytes(), PRODUCT_BYTES)
                expected = f'''{{
 "batch_size": 4,
 "candidate": "C4",
 "code_sha256": {{
  "mlp_refine.py": "{sha(MLP)}",
  "smooth_c4_dev.py": "{sha(HERE / 'smooth_c4_dev.py')}",
  "smooth_candidate.py": "{sha(HERE / 'smooth_candidate.py')}"
 }},
 "config_sha256": "{CONFIG_SHA}",
 "epochs": 3,
 "loss_per_epoch": [
  2.0,
  5.0,
  2.2
 ],
 "n_rows_fit": 10,
 "product": "product.npz",
 "product_sha256": "{hashlib.sha256(PRODUCT_BYTES).hexdigest()}",
 "schema": "smooth-c4-loss/1"
}}
'''
                self.assertEqual(self.record.read_bytes(), expected.encode("utf-8"))
                self.assert_files(self.product, self.record)
                self.product.unlink()
                self.record.unlink()
                for call_mock in (self.smooth.main, self.original_fit, self.original_loss):
                    call_mock.reset_mock()

    def test_observed_data_precedes_other_failures(self):
        routes = (["--data"], ["--dat"], ["--d"], ["--data=1"],
                  ["--data", "--bootstrap-seeds", "0:9"])
        failures = ("wrong digest", "malformed config", "existing product", "existing record",
                    "missing out", "no mlp")
        combinations = [(), *((failure,) for failure in failures), failures]
        real_import = builtins.__import__
        blocked_imports = {"smooth_candidate", "mlp_refine", "torch"}

        def guard_import(name, *args, **kwargs):
            if name.split(".", 1)[0] in blocked_imports:
                self.fail(f"unexpected import of {name}")
            return real_import(name, *args, **kwargs)

        for route in routes:
            for problems in combinations:
                with self.subTest(route=route, problems=problems), ExitStack() as stack:
                    argv = self.argv[:-2] if "missing out" in problems else self.argv.copy()
                    if "wrong digest" in problems:
                        argv[3] = "config.json:" + "0" * 64
                    if "malformed config" in problems:
                        argv[3] = "config.json"
                    existing = []
                    for failure, path in (("existing product", self.product), ("existing record", self.record)):
                        if failure in problems:
                            path.write_bytes(b"existing")
                            existing.append(path)
                            stack.callback(path.unlink)
                    if "no mlp" in problems:
                        stack.enter_context(mock.patch.dict(sys.modules, mlp_refine=None))
                    with ExitStack() as blocked:
                        opens = [blocked.enter_context(mock.patch.object(
                            obj, "open", side_effect=AssertionError("unexpected open")))
                            for obj in (builtins, os, Path)]
                        imports = blocked.enter_context(mock.patch.object(
                            builtins, "__import__", side_effect=guard_import))
                        self.assertEqual(self.invoke(argv + route), (2, "refusing: observed data\n"))
                        for opened in opens:
                            opened.assert_not_called()
                        used = {call.args[0].split(".", 1)[0] for call in imports.call_args_list}
                        self.assertFalse(used & blocked_imports)
                    self.smooth.main.assert_not_called()
                    self.assert_files(*existing)

    def test_usage(self):
        cases = ([], ["--other", *self.argv[1:]], ["--candidate", "C2", *self.argv[2:]],
                 [*self.argv[:2], "--other", *self.argv[3:]], [*self.argv[:4], *self.argv[5:]],
                 [*self.argv[:3], "config.json", *self.argv[4:]],
                 [*self.argv[:3], f":{CONFIG_SHA}", *self.argv[4:]])
        for argv in cases:
            with self.subTest(argv=argv):
                code, stderr = self.invoke(argv)
                self.assertEqual(code, 2)
                self.assertTrue(stderr.startswith("usage: "))
                self.smooth.main.assert_not_called()
                self.assert_files()

    def test_invalid_out(self):
        cases = ([], ["--out"], ["--out", "--pseudo-seed", "7"], ["--out="],
                 ["--out", ""], ["--out", "-x"], ["--ou", str(self.product)],
                 ["--out", str(self.product), f"--out={self.product}"],
                 [f"--out={self.product}", "--ou", str(self.product)])
        for out in cases:
            with self.subTest(out=out):
                self.assertEqual(self.invoke(self.argv[:-2] + out), (2, "refusing: give exactly one --out PATH\n"))
                self.smooth.main.assert_not_called()
                self.assert_files()

    def test_existing_paths(self):
        for path in (self.product, self.record):
            with self.subTest(path=path):
                path.write_bytes(b"existing")
                self.assertEqual(self.invoke(), (3, f"refusing: {path} already exists\n"))
                self.smooth.main.assert_not_called()
                self.assertEqual(path.read_bytes(), b"existing")
                self.assert_files(path)
                path.unlink()

    def test_import_refusal(self):
        real_import = builtins.__import__
        imports = []

        def no_mlp(name, *args, **kwargs):
            if name in {"smooth_candidate", "mlp_refine"}:
                imports.append(name)
            if name == "mlp_refine":
                raise ImportError("synthetic missing dependency")
            return real_import(name, *args, **kwargs)

        with mock.patch.object(builtins, "__import__", side_effect=no_mlp):
            self.assertEqual(self.invoke(), (4, "refusing: unable to import mlp_refine: synthetic missing dependency\n"))
        self.assertEqual(imports, ["smooth_candidate", "mlp_refine"])
        self.smooth.main.assert_not_called()
        self.assert_files()

    def test_main_refusal(self):
        for failure in ("bad config digest", "fit refused"):
            with self.subTest(failure=failure):
                argv = self.argv.copy()
                if failure == "bad config digest":
                    argv[3] = "config.json:" + "0" * 64
                else:
                    self.error = SmoothRefusal(failure)
                self.assertEqual(self.invoke(argv), (4, f"refusing: {failure}\n"))
                self.assert_files()

    def test_main_exception_restores_wrappers(self):
        self.error = RuntimeError("synthetic exception")
        with self.assertRaisesRegex(RuntimeError, "synthetic exception"):
            dev.main(self.argv)
        self.original_fit.assert_called_once()
        self.assertIs(self.mlp.refine_stay_positive_mlp, self.original_fit)
        self.assertIs(self.mlp._minibatch_loss, self.original_loss)
        self.assert_files()

    def test_main_nonzero_is_returned(self):
        self.code = 19
        self.assertEqual(self.invoke(), (19, ""))
        self.assert_files(self.product)

    def test_invalid_product_or_fit_trace(self):
        cases = (
            ("missing product", 1, BATCHES, "expected a product file"),
            ("no fit", 0, BATCHES, "expected one fit, saw 0"),
            ("two fits", 2, BATCHES, "expected one fit, saw 2"),
            ("zero epochs", 1, [], "expected positive rows, epochs and batch size"),
            ("too few batches", 1, BATCHES[:-1], "unexpected minibatch count"),
            ("too many batches", 1, BATCHES + [(2, 1.0)], "unexpected minibatch count"),
            ("wrong epoch rows", 1, [(5, 1.0), *BATCHES[1:3], (3, 9.0), *BATCHES[4:]],
             "unexpected row count in an epoch"),
            ("nan", 1, [*BATCHES[:-1], (2, float("nan"))], "non-finite loss"),
            ("overflow", 1, [(4, 1e308), *BATCHES[1:]], "non-finite loss"),
        )
        for name, fits, batches, reason in cases:
            with self.subTest(name=name):
                self.write_product = name != "missing product"
                self.fit_settings["epochs"] = 0 if name == "zero epochs" else 3
                self.n_fits, self.batches = fits, batches
                self.assertEqual(self.invoke(), (5, f"refusing: {reason}\n"))
                self.assert_files(*([self.product] if self.write_product else []))
                self.product.unlink(missing_ok=True)

    def test_record_race_and_write_error_remove_temporary_file(self):
        link = os.link
        winner = b"already published by another run"

        def publish(source, target):
            self.assertEqual(Path(source).parent, self.record.parent)
            self.assertTrue(Path(source).is_file())
            self.assertEqual(target, self.record)
            self.record.write_bytes(winner)
            return link(source, target)

        with self.subTest("record race"), mock.patch.object(os, "link", side_effect=publish):
            self.assertEqual(self.invoke(), (3, f"refusing: {self.record} already exists\n"))
            self.assertEqual(self.record.read_bytes(), winner)
            self.assertEqual(self.product.read_bytes(), PRODUCT_BYTES)
            self.assert_files(self.product, self.record)
        self.product.unlink()
        self.record.unlink()
        with self.subTest("write error"), mock.patch.object(os, "link", side_effect=OSError("synthetic error")):
            self.assertEqual(self.invoke(), (5, "refusing: unable to write loss record: synthetic error\n"))
            self.assert_files(self.product)


class MLPContractTest(unittest.TestCase):
    def test_frozen_call_sites(self):
        tree = ast.parse(MLP.read_text(encoding="utf-8"))
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        fit = functions["refine_stay_positive_mlp"]
        loss = functions["_minibatch_loss"]

        def names(arguments):
            return [arg.arg for arg in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)]

        self.assertTrue({"signed_w", "epochs", "batch_size"} <= set(names(fit.args)))
        self.assertEqual(names(loss.args), ["logits", "targets", "weights"])
        self.assertIsNone(loss.args.vararg)
        self.assertIsNone(loss.args.kwarg)
        calls = [node for node in ast.walk(fit) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == "_minibatch_loss"]
        self.assertEqual(len(calls), 1)

    def test_real_fit_in_fresh_process(self):
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--real-mlp"],
                                env=env, capture_output=True, text=True, timeout=45)
        if result.returncode == 77:
            self.skipTest(result.stderr.strip())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def check_real_mlp():
    try:
        import torch
    except Exception as exc:
        print(f"torch cannot be imported: {exc}", file=sys.stderr)
        return 77

    sys.path.insert(0, str(MLP.parent))
    import mlp_refine

    rng = np.random.default_rng(17)
    feat = rng.normal(size=(1003, 5))
    signed_w = rng.uniform(0.3, 2.0, len(feat))
    signed_w[::2] *= -1
    original_fit = mlp_refine.refine_stay_positive_mlp
    original_loss = mlp_refine._minibatch_loss
    options = dict(mean=feat.mean(axis=0), sd=feat.std(axis=0), width=32, betas=(0.9, 0.999),
                   eps=1e-8, epochs=3, batch_size=128, seed=2042, device="cpu")
    smooth = ModuleType("smooth_candidate")
    smooth.SmoothRefusal = SmoothRefusal
    sys.modules["smooth_candidate"] = smooth

    with tempfile.TemporaryDirectory() as tmp:
        for n_hidden in (2, 3):
            for lr, decay in ((1e-3, 1e-2), (1e-300, 0.0)):
                settings = dict(options, n_hidden=n_hidden, lr=lr, weight_decay=decay)
                direct = original_fit(feat, signed_w, **settings)
                product = Path(tmp) / f"product-{n_hidden}-{lr}.npz"
                record = product.with_suffix(".npz.loss.json")
                wrapped = []

                def run(_):
                    wrapped.extend(mlp_refine.refine_stay_positive_mlp(feat, signed_w, **settings))
                    product.write_bytes(PRODUCT_BYTES)
                    return 0

                smooth.main = run
                assert dev.main([*CONFIG_ARGS, "--out", str(product)]) == 0
                assert mlp_refine.refine_stay_positive_mlp is original_fit
                assert mlp_refine._minibatch_loss is original_loss
                assert len(direct) == len(wrapped) == 3
                for expected, actual in zip(direct, wrapped):
                    assert actual.shape == expected.shape and actual.dtype == expected.dtype
                    assert actual.tobytes() == expected.tobytes(), (n_hidden, lr)
                if lr == 1e-300:
                    g = wrapped[1]
                    assert np.all((g > 1e-6) & (g < 1.0 - 1e-6))
                    v = np.abs(signed_w) / np.abs(signed_w).mean()
                    expected = np.mean(v * np.where(signed_w > 0, -np.log(g), -np.log1p(-g)))
                    losses = json.loads(record.read_text(encoding="utf-8"))["loss_per_epoch"]
                    assert len(losses) == settings["epochs"]
                    np.testing.assert_allclose(losses, expected, atol=1e-9, rtol=0)
                product.unlink()
                record.unlink()
        assert not list(Path(tmp).iterdir())
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--real-mlp"]:
        sys.exit(check_real_mlp())
    unittest.main(verbosity=2)
