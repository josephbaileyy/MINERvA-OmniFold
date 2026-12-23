"""CPU-only unit tests for 2d-unfolding/mlp_refine.py and C-REPEAT-DET integration."""

import os
import sys

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import hashlib
import importlib
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

try:
    import torch
except ImportError as exc:
    print(f"Skipping test_mlp_refine.py: torch unavailable ({exc})", file=sys.stderr)
    if __name__ == "__main__":
        sys.exit(0)
    raise unittest.SkipTest(f"torch unavailable: {exc}") from exc

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import crepeat_det
import mlp_refine


def _kw(**overrides):
    cfg = {
        "n_hidden": 2,  # fixture value, not a selection
        "width": 32,  # fixture value, not a selection
        "lr": 1e-2,  # fixture value, not a selection
        "betas": (0.9, 0.999),  # fixture value, not a selection
        "eps": 1e-8,  # fixture value, not a selection
        "weight_decay": 1e-4,  # fixture value, not a selection
        "epochs": 2,  # fixture value, not a selection
        "batch_size": 4,  # fixture value, not a selection
        "seed": 17,  # fixture value, not a selection
        "device": "cpu",  # fixture value, not a selection
    }
    cfg.update(overrides)
    return cfg


def _synth_data(n: int = 8, d: int = 2, seed: int = 7):
    rng = np.random.default_rng(seed)  # fixture value, not a selection
    feat = rng.normal(size=(n, d)).astype(np.float64)
    signs = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    sw = (signs * (1.0 + 0.25 * np.arange(n, dtype=np.float64))).astype(np.float64)
    return feat, sw, np.zeros(d, dtype=np.float64), np.ones(d, dtype=np.float64)


def _sticky_obj(sticky_attr: str, **defaults):
    class _Obj:
        pass
    for k, v in defaults.items():
        setattr(_Obj, k, v)
    setattr(_Obj, sticky_attr, property(lambda _s: True, lambda _s, _v: None))
    return _Obj()


class TestRefusals(unittest.TestCase):
    def test_signed_w_shape_guard_and_negative_epochs_batch(self):
        f1 = np.array([[0.0], [1.0]], dtype=np.float64)
        sw2d = np.array([[1.0], [-1.0]], dtype=np.float64)
        with self.assertRaises(mlp_refine.MLPRefusal):
            mlp_refine.refine_stay_positive_mlp(f1, sw2d, mean=np.array([0.0]), sd=np.array([1.0]), **_kw())

        feat, sw, mean, sd = _synth_data()
        with self.assertRaises(mlp_refine.MLPRefusal):
            mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **_kw(epochs=-1))  # fixture value, not a selection
        with self.assertRaises(mlp_refine.MLPRefusal):
            mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **_kw(batch_size=-1))  # fixture value, not a selection

    def test_input_and_hyperparameter_refusals(self):
        feat, sw, mean, sd = _synth_data()
        sw_zero = sw.copy()
        sw_zero[0] = 0.0
        bad_cases = [
            ("zero_w", feat, sw_zero, mean, sd, _kw()),
            ("all_pos", feat, np.abs(sw), mean, sd, _kw()),
            ("all_neg", feat, -np.abs(sw), mean, sd, _kw()),
            ("nan_feat", np.where(np.arange(feat.size).reshape(feat.shape) == 0, np.nan, feat), sw, mean, sd, _kw()),
            ("inf_sw", feat, np.where(np.arange(sw.size) == 0, np.inf, sw), mean, sd, _kw()),
            ("f32_feat", feat.astype(np.float32), sw, mean, sd, _kw()),
            ("f32_sw", feat, sw.astype(np.float32), mean, sd, _kw()),
            ("f32_mean", feat, sw, mean.astype(np.float32), sd, _kw()),
            ("f32_sd", feat, sw, mean, sd.astype(np.float32), _kw()),
            ("bcast_mean", feat, sw, np.array([0.0]), sd, _kw()),
            ("bcast_sd", feat, sw, mean, np.array([1.0]), _kw()),
            ("sd_zero", feat, sw, mean, np.array([1.0, 0.0]), _kw()),
            ("sd_neg", feat, sw, mean, np.array([1.0, -1.0]), _kw()),
            ("feat_1d", feat[:, 0], sw, np.array([0.0]), np.array([1.0]), _kw()),
            ("ovf_z", np.full((2, 1), 1.7e308), np.array([1.0, -1.0]), np.array([-1.7e308]), np.array([1.0]), _kw()),
            ("ovf_w", np.array([[0.0], [1.0]]), np.array([1.5e308, -1.5e308]), np.array([0.0]), np.array([1.0]), _kw()),
            ("nh_1", feat, sw, mean, sd, _kw(n_hidden=1)),  # fixture value, not a selection
            ("nh_4", feat, sw, mean, sd, _kw(n_hidden=4)),  # fixture value, not a selection
            ("w_31", feat, sw, mean, sd, _kw(width=31)),  # fixture value, not a selection
            ("w_129", feat, sw, mean, sd, _kw(width=129)),  # fixture value, not a selection
            ("lr_0", feat, sw, mean, sd, _kw(lr=0.0)),  # fixture value, not a selection
            ("lr_inf", feat, sw, mean, sd, _kw(lr=float("inf"))),  # fixture value, not a selection
            ("eps_0", feat, sw, mean, sd, _kw(eps=0.0)),  # fixture value, not a selection
            ("eps_nan", feat, sw, mean, sd, _kw(eps=float("nan"))),  # fixture value, not a selection
            ("b_nan", feat, sw, mean, sd, _kw(betas=(0.9, float("nan")))),  # fixture value, not a selection
            ("b_1", feat, sw, mean, sd, _kw(betas=(0.9, 1.0))),  # fixture value, not a selection
            ("b_neg", feat, sw, mean, sd, _kw(betas=(-0.1, 0.99))),  # fixture value, not a selection
            ("b_f32", feat, sw, mean, sd, _kw(betas=np.array([0.9, 0.999], dtype=np.float32))),  # fixture value, not a selection
            ("wd_neg", feat, sw, mean, sd, _kw(weight_decay=-1e-5)),  # fixture value, not a selection
            ("cplx", feat, sw, mean, sd, _kw(lr=1e-2 + 0j)),  # fixture value, not a selection
            ("bool_ep", feat, sw, mean, sd, _kw(epochs=True)),  # fixture value, not a selection
            ("dev_bad", feat, sw, mean, sd, _kw(device="mps")),  # fixture value, not a selection
        ]
        for label, f_i, sw_i, m_i, s_i, kw_i in bad_cases:
            with self.subTest(case=label):
                with self.assertRaises(mlp_refine.MLPRefusal):
                    mlp_refine.refine_stay_positive_mlp(f_i, sw_i, mean=m_i, sd=s_i, **kw_i)

    def test_step2_nan_loss_executes_exactly_one_step(self):
        feat, sw, mean, sd = _synth_data(n=4)
        orig_bce, orig_step = torch.nn.functional.binary_cross_entropy_with_logits, torch.optim.AdamW.step
        calls = {"bce": 0, "step": 0}

        def bce_spy(inp, tgt, **kw):
            calls["bce"] += 1
            return torch.full_like(inp, float("nan")) if calls["bce"] >= 2 else orig_bce(inp, tgt, **kw)

        def step_spy(opt_self, *a, **kw):
            calls["step"] += 1
            return orig_step(opt_self, *a, **kw)

        with patch.object(torch.nn.functional, "binary_cross_entropy_with_logits", side_effect=bce_spy), patch.object(
            torch.optim.AdamW, "step", new=step_spy
        ):
            with self.assertRaises(mlp_refine.MLPRefusal):
                mlp_refine.refine_stay_positive_mlp(
                    feat, sw, mean=mean, sd=sd, **_kw(epochs=1, batch_size=2)  # fixture value, not a selection
                )
        self.assertEqual(calls["step"], 1)

    def test_nonfinite_eval_logits_and_sticky_flags_refuse(self):
        feat, sw, mean, sd = _synth_data(n=4)

        class _EvalNan(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.p = torch.nn.Parameter(torch.zeros(1, dtype=torch.float64))

            def forward(self, x):
                if self.training:
                    return torch.zeros((x.shape[0], 1), dtype=torch.float64) + 0.0 * self.p
                return torch.full((x.shape[0], 1), float("nan"), dtype=torch.float64)

        with patch.object(mlp_refine, "_build_mlp", return_value=_EvalNan()):
            with self.assertRaises(mlp_refine.MLPRefusal):
                mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **_kw(epochs=1))  # fixture value, not a selection

        for tgt, attr, obj in (
            (torch.backends, "cudnn", _sticky_obj("benchmark", deterministic=True, allow_tf32=False)),
            (torch.backends.cuda, "matmul", _sticky_obj("allow_tf32")),
            (torch.backends, "cudnn", _sticky_obj("allow_tf32", deterministic=True, benchmark=False)),
        ):
            with patch.object(tgt, attr, obj):
                with self.assertRaises(mlp_refine.MLPRefusal):
                    mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **_kw(epochs=1))  # fixture value, not a selection

    def test_cuda_workspace_refusals_distinct_messages(self):
        feat, sw, mean, sd = _synth_data(n=4)
        kw = _kw(device="cuda")  # fixture value, not a selection

        def _capture():
            with self.assertRaises(mlp_refine.MLPRefusal) as ctx:
                mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **kw)
            return str(ctx.exception)

        msgs = []
        try:
            with patch.object(torch.cuda, "is_available", return_value=True), patch.dict(
                os.environ, {"CUBLAS_WORKSPACE_CONFIG": ":4096:8"}
            ):
                with patch.object(torch.cuda, "is_initialized", return_value=True):
                    importlib.reload(mlp_refine)
                    msgs.append(_capture())
                with patch.object(torch.cuda, "is_initialized", return_value=False):
                    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":bad"
                    importlib.reload(mlp_refine)
                    msgs.append(_capture())
                    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
                    importlib.reload(mlp_refine)
                    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":16:8"
                    msgs.append(_capture())
                    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
                    importlib.reload(mlp_refine)
                    os.environ.pop("CUBLAS_WORKSPACE_CONFIG", None)
                    msgs.append(_capture())
        finally:
            importlib.reload(mlp_refine)

        self.assertEqual(len(set(msgs)), 4)
        for token, msg in zip(("initialized", "import", "changed", "removed"), msgs):
            self.assertIn(token, msg.lower())


class TestMechanicsAndObjectives(unittest.TestCase):
    def test_outputs_float64_bounds_and_bitwise_repeat(self):
        feat, sw, mean, sd = _synth_data()
        kw = _kw(seed=99)  # fixture value, not a selection
        w1, g1, f1 = mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **kw)
        w2, g2, f2 = mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **kw)
        self.assertEqual((w1.dtype, g1.dtype, type(f1)), (np.float64, np.float64, np.float64))
        self.assertTrue(np.all(w1 >= 0.0) and 0.0 <= float(f1) <= 1.0)
        self.assertEqual((w1.tobytes(), g1.tobytes(), np.asarray(f1).tobytes()), (w2.tobytes(), g2.tobytes(), np.asarray(f2).tobytes()))

    def test_seed_reaches_init_and_generator_and_randperm(self):
        feat, sw, mean, sd = _synth_data(n=6)
        orig_ms, orig_lin, orig_gen, orig_rp = torch.manual_seed, torch.nn.Linear, torch.Generator, torch.randperm
        events, spies, rp_gens = [], [], []

        class _GenSpy:
            def __init__(self, device="cpu"):
                self.real, self.seeds = orig_gen(device=device), []
                spies.append(self)

            def manual_seed(self, s):
                self.seeds.append(s)
                return self.real.manual_seed(s)

        def rp_spy(n_val, *, generator=None, device="cpu", **kw):
            rp_gens.append(generator)
            return orig_rp(n_val, generator=(generator.real if isinstance(generator, _GenSpy) else generator), device=device, **kw)

        with patch.object(torch, "manual_seed", side_effect=lambda s: (events.append(("ms", s)), orig_ms(s))[1]), patch.object(
            torch.nn, "Linear", side_effect=lambda *a, **k: (events.append(("lin",)), orig_lin(*a, **k))[1]
        ), patch.object(torch, "Generator", side_effect=_GenSpy), patch.object(torch, "randperm", side_effect=rp_spy):
            mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **_kw(seed=1234, epochs=3))  # fixture value, not a selection

        self.assertEqual(events[0], ("ms", 1234))
        self.assertIn(("lin",), events[1:])
        self.assertEqual((len(spies), spies[0].seeds, len(rp_gens)), (1, [1234], 3))
        self.assertTrue(all(g is spies[0] for g in rp_gens))

    def test_standardization_seen_in_training_and_eval(self):
        feat = np.array([[2.0], [6.0]], dtype=np.float64)
        sw = np.array([1.0, -1.0], dtype=np.float64)
        orig_fwd, orig_rp = torch.nn.Sequential.forward, torch.randperm
        seen, perms = [], []

        def fwd_spy(seq_self, x):
            seen.append((seq_self.training, x.detach().cpu().numpy().copy()))
            return orig_fwd(seq_self, x)

        def rp_spy(n_val, **kw):
            out = orig_rp(n_val, **kw)
            perms.append(out.detach().cpu().numpy().copy())
            return out

        with patch.object(torch.nn.Sequential, "forward", new=fwd_spy), patch.object(torch, "randperm", side_effect=rp_spy):
            mlp_refine.refine_stay_positive_mlp(
                feat, sw, mean=np.array([2.0]), sd=np.array([4.0]), **_kw(epochs=1, batch_size=2)  # fixture value, not a selection
            )

        train_x = [arr for is_tr, arr in seen if is_tr]
        eval_x = [arr for is_tr, arr in seen if not is_tr]
        expected = np.array([[0.0], [1.0]], dtype=np.float64)
        self.assertEqual((len(train_x), len(eval_x)), (1, 1))
        np.testing.assert_array_equal(train_x[0], expected[perms[0]])
        np.testing.assert_array_equal(eval_x[0], expected)

    def test_structure_n_hidden_3_width_128_float64_and_adamw_args(self):
        feat, sw, mean, sd = _synth_data(n=4, d=3)
        orig_adamw, orig_seq = torch.optim.AdamW, torch.nn.Sequential
        cap = {}

        def seq_spy(*mods):
            cap["model"] = orig_seq(*mods)
            return cap["model"]

        def adamw_spy(params, **kwargs):
            plist = list(params)
            cap["n_params"], cap["kw"] = len(plist), kwargs
            return orig_adamw(plist, **kwargs)

        kw = _kw(n_hidden=3, width=128, epochs=1)  # fixture value, not a selection
        with patch.object(torch.nn, "Sequential", side_effect=seq_spy), patch.object(torch.optim, "AdamW", side_effect=adamw_spy):
            mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **kw)

        mods = list(cap["model"].children())
        self.assertEqual(len(mods), 7)
        self.assertEqual([(mods[i].in_features, mods[i].out_features) for i in (0, 2, 4, 6)], [(3, 128), (128, 128), (128, 128), (128, 1)])
        self.assertTrue(all(isinstance(mods[i], torch.nn.SiLU) for i in (1, 3, 5)))
        self.assertTrue(all(p.dtype == torch.float64 for p in cap["model"].parameters()))
        self.assertEqual(cap["n_params"], 8)
        self.assertEqual(
            cap["kw"],
            {"lr": kw["lr"], "betas": kw["betas"], "eps": kw["eps"], "weight_decay": kw["weight_decay"], "amsgrad": False, "maximize": False, "foreach": False},
        )

    def test_objective_fixture_losses_and_gradients(self):
        feat = np.arange(5, dtype=np.float64)[:, None]
        sw = np.array([1.0, -3.0, 2.0, -6.0, 8.0], dtype=np.float64)
        losses, grads = [], []
        orig_loss = mlp_refine._minibatch_loss

        class _ZeroModel(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.p = torch.nn.Parameter(torch.zeros(1, dtype=torch.float64))

            def forward(self, x):
                out = torch.zeros((x.shape[0], 1), dtype=torch.float64) + 0.0 * self.p
                if self.training:
                    out.register_hook(lambda g: grads.append(g.squeeze(-1).detach().cpu().numpy().copy()))
                return out

        def loss_spy(lg, tg, w):
            val = orig_loss(lg, tg, w)
            losses.append(float(val.item()))
            return val

        with patch.object(torch, "randperm", side_effect=lambda n, **_: torch.arange(n, dtype=torch.long)), patch.object(
            mlp_refine, "_build_mlp", return_value=_ZeroModel()
        ), patch.object(mlp_refine, "_minibatch_loss", side_effect=loss_spy):
            mlp_refine.refine_stay_positive_mlp(
                feat, sw, mean=np.array([0.0]), sd=np.array([1.0]), **_kw(epochs=1, batch_size=2)  # fixture value, not a selection
            )

        log2 = math.log(2.0)
        np.testing.assert_allclose(losses, [0.5 * log2, 1.0 * log2, 2.0 * log2], rtol=0.0, atol=1e-15)
        np.testing.assert_allclose(grads[0], [-0.0625, 0.1875], rtol=0.0, atol=1e-15)
        np.testing.assert_allclose(grads[2], [-1.0], rtol=0.0, atol=1e-15)

    def test_boundary_logits_and_row_level_weights(self):
        class _EvalStub(torch.nn.Module):
            def __init__(self, vals):
                super().__init__()
                self.p = torch.nn.Parameter(torch.zeros(1, dtype=torch.float64))
                self.vals = torch.tensor(vals, dtype=torch.float64).unsqueeze(-1)

            def forward(self, x):
                return torch.zeros((x.shape[0], 1), dtype=torch.float64) + 0.0 * self.p if self.training else self.vals

        feat3, m1, s1 = np.array([[0.0], [1.0], [2.0]]), np.array([0.0]), np.array([1.0])
        with patch.object(mlp_refine, "_build_mlp", return_value=_EvalStub([-100.0, 0.0, 100.0])):
            w_r, g, fc = mlp_refine.refine_stay_positive_mlp(feat3, np.array([2.0, -3.0, 5.0]), mean=m1, sd=s1, **_kw(epochs=1))  # fixture value, not a selection
        np.testing.assert_allclose(g, [1e-6, 0.5, 1.0 - 1e-6], rtol=0.0, atol=1e-15)
        np.testing.assert_allclose(w_r, [0.0, 0.0, 5.0 * (1.0 - 2e-6)], rtol=0.0, atol=1e-14)
        self.assertAlmostEqual(float(fc), 1.0 / 3.0, places=15)

        with patch.object(mlp_refine, "_build_mlp", return_value=_EvalStub([0.0, 100.0, math.log(3.0)])):
            w_row, _, _ = mlp_refine.refine_stay_positive_mlp(feat3, np.array([1.0, -2.0, -3.0]), mean=m1, sd=s1, **_kw(epochs=1))  # fixture value, not a selection
        np.testing.assert_allclose(w_row, [0.0, 2.0 * (1.0 - 2e-6), 1.5], rtol=0.0, atol=1e-14)

    def test_scaling_signed_w_and_1d_density(self):
        feat, sw, mean, sd = _synth_data()
        kw = _kw(epochs=4, batch_size=4)  # fixture value, not a selection
        _, g1, _ = mlp_refine.refine_stay_positive_mlp(feat, sw, mean=mean, sd=sd, **kw)
        _, g2, _ = mlp_refine.refine_stay_positive_mlp(feat, 7.25 * sw, mean=mean, sd=sd, **kw)
        np.testing.assert_allclose(g1, g2, rtol=1e-12, atol=1e-12)  # fixture tolerance, not a selection

        # Closed form on [0, 1]: D(x)=2+x, B(x)=1 -> integral_0^1 (D - B) dx = integral_0^1 (1 + x) dx = 1.5.
        m = 100  # fixture value, not a selection
        xg = (np.arange(m, dtype=np.float64) + 0.5) / m
        f1d = np.concatenate([xg, xg])[:, None]
        sw1d = np.concatenate([(2.0 + xg) / m, -np.ones(m, dtype=np.float64) / m])
        w_ref, g1d, _ = mlp_refine.refine_stay_positive_mlp(
            f1d, sw1d, mean=np.array([0.5]), sd=np.array([0.5]),
            **_kw(lr=0.003, weight_decay=0.0, epochs=600, batch_size=200, seed=1234),  # fixture value, not a selection
        )
        g_true = (2.0 + f1d[:, 0]) / (3.0 + f1d[:, 0])
        self.assertLessEqual(float(np.max(np.abs(g1d - g_true))), 0.03)
        # Aggregate bound 0.03 is a separate, stricter requirement than the pointwise 0.03 bound
        # (pointwise <= 0.03 alone permits aggregate drift up to 2 * sum(|w|) * 0.03 = 0.21).
        self.assertLessEqual(abs(float(np.sum(w_ref)) - 1.5), 0.03)

class TestHarnessSmoke(unittest.TestCase):
    def test_repeat_in_fresh_process_pass_and_stub_flip(self):
        feat, sw, mean, sd = _synth_data(n=6)
        spec = _kw(epochs=2, batch_size=3)  # fixture value, not a selection
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            npz_p, spec_p = tdir / "inputs.npz", tdir / "spec.json"
            np.savez(npz_p, feat=feat, signed_w=sw, mean=mean, sd=sd)
            spec_p.write_text(json.dumps(spec, sort_keys=True), encoding="utf-8")
            self.assertEqual(crepeat_det.repeat_in_fresh_process(npz_p, spec_p, tdir / "w1")["status"], "PASS")

            stub = tdir / "flip_stub.py"
            stub.write_text(
                f"import sys\nfrom pathlib import Path\nsys.path.insert(0, {_HERE!r})\nimport crepeat_det\n"
                "_, npz_s, spec_s, out_s = sys.argv[1:]\ncrepeat_det._run_worker(npz_s, spec_s, out_s)\n"
                "if out_s.endswith('receipt_1.json'):\n    raw = Path(out_s).read_bytes()\n"
                "    p = raw.index(b'\"sha256\": \"', raw.index(b'\"g\": {')) + 11\n"
                "    b = b'1' if raw[p:p+1] != b'1' else b'0'\n"
                "    Path(out_s).write_bytes(raw[:p] + b + raw[p+1:])\n",
                encoding="utf-8",
            )
            with patch.object(crepeat_det, "_WORKER_SCRIPT", stub):
                self.assertEqual(crepeat_det.repeat_in_fresh_process(npz_p, spec_p, tdir / "w2")["status"], "FAIL")

    def test_receipt_shapes_sha256_fingerprint_and_compare(self):
        real = crepeat_det.fingerprint("cpu")
        self.assertEqual(
            set(real.keys()),
            {
                "gpu_model", "driver_version", "torch_cuda_build", "cudnn_version", "torch_version",
                "python_version", "deterministic_algorithms", "warn_only", "cudnn_deterministic",
                "cudnn_benchmark", "tf32_matmul", "tf32_cudnn", "cublas_workspace_config",
                "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            },
        )
        fp = dict(real, deterministic_algorithms=True, warn_only=False, cudnn_deterministic=True, cudnn_benchmark=False, tf32_matmul=False, tf32_cudnn=False)
        known = np.array([1.0, 2.0], dtype=np.float64)
        flipped = known.copy().view(np.uint8)
        flipped[0] ^= 1
        mk = lambda wr, fc: crepeat_det.receipt({"w_refined": wr, "g": np.array([0.5]), "frac_clipped": fc}, fp, "a" * 64, _kw())
        r0, r_one, r_1el = mk(known, np.float64(0.0)), mk(flipped.view(np.float64), np.float64(0.0)), mk(known, np.array([0.0]))
        self.assertEqual(r0["arrays"]["w_refined"]["sha256"], hashlib.sha256(known.tobytes()).hexdigest())
        self.assertNotEqual(r0["arrays"]["w_refined"]["sha256"], r_one["arrays"]["w_refined"]["sha256"])
        self.assertEqual((r0["arrays"]["frac_clipped"]["shape"], r_1el["arrays"]["frac_clipped"]["shape"]), ([], [1]))

        pinned = {k: fp[k] for k in crepeat_det.PINNED_KEYS}
        self.assertEqual(crepeat_det.compare(r0, json.loads(json.dumps(r0)), pinned), {"status": "PASS", "differing_keys": []})

        def _mut_fail(fn_a, fn_pin=None):
            ra, rb, pn = json.loads(json.dumps(r0)), json.loads(json.dumps(r0)), dict(pinned)
            fn_a(rb)
            if fn_pin:
                fn_pin(pn)
            self.assertEqual(crepeat_det.compare(ra, rb, pn)["status"], "FAIL")

        h0 = r0["arrays"]["w_refined"]["sha256"]
        _mut_fail(lambda b: b["arrays"]["w_refined"].__setitem__("sha256", ("1" if h0[0] != "1" else "0") + h0[1:]))
        _mut_fail(lambda b: b["arrays"]["frac_clipped"].__setitem__("sha256", "b" * 64))
        _mut_fail(lambda b: b["fingerprint"].__setitem__("driver_version", "535.104.05"))
        _mut_fail(lambda b: None, lambda p: p.__setitem__("gpu_model", "NVIDIA A100"))
        _mut_fail(lambda b: b["spec"].__setitem__("seed", 999))  # fixture value, not a selection
        for k, bad in (("deterministic_algorithms", False), ("warn_only", True), ("cudnn_deterministic", False), ("cudnn_benchmark", True), ("tf32_matmul", True), ("tf32_cudnn", True)):
            _mut_fail(lambda b, k=k, bad=bad: b["fingerprint"].__setitem__(k, bad))
        _mut_fail(lambda b: b["fingerprint"].__setitem__("gpu_model", "unknown"))

if __name__ == "__main__":
    unittest.main()
