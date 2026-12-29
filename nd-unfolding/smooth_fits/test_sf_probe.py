"""Synthetic probe tests. Run from any directory with python3 -B."""
import os

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"

from contextlib import ExitStack, nullcontext, redirect_stderr, redirect_stdout
from importlib.util import find_spec
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import sf_design as D
import sf_probe as P
import smooth_fits as SF


def event_file(path, *, sentinels=True):
    """A small event file with the production field names and grid dimensions."""
    rng = np.random.default_rng(6)
    rows = rng.uniform(0.08, 0.92, (384, 5)).astype(np.float32)
    reco = (rows * 0.97 + 0.01).astype(np.float32)
    det = np.arange(len(rows)) % 5 != 0
    truth = np.arange(len(rows)) % 11 != 0
    if sentinels:
        rows[~truth] = -9999
        reco[~det] = -9999
        rows[1, 4] = -9999
        rows[2, 3:] = -9999
    shape = (14, 16, 7, 7, 6)
    edges = {f"edges_{i}": np.linspace(0, 1, dim + 1) for i, dim in enumerate(shape)}
    np.savez(path, MCgen=rows, MCreco=reco, measured=reco[det][:4], pass_reco=det, pass_truth=truth,
             w_reco=rng.uniform(0.8, 1.2, len(rows)), w_truth=rng.uniform(0.8, 1.2, len(rows)),
             measured_weights=np.ones(4), denom_nd=np.ones(shape), flux=np.ones(shape[0]),
             n_nucleons=1.0, data_pot=1.0, nedges=5, **edges)
    with np.load(path) as z:
        return {k: z[k] for k in z.files}


def knots_fixture(root, *, sentinels=True):
    event = root / "events.npz"
    arrays = event_file(event, sentinels=sentinels)
    output = root / "knots.json"
    with redirect_stdout(io.StringIO()):
        P.make_knots(event, output, P.sha256(event))
    manifest = {"knots_file_sha256": P.sha256(output), "events_sha256": P.sha256(event), "code_sha256": P.own_code()}
    return event, arrays, P.load_knots(root, event, manifest), manifest


class Recorder:
    def __init__(self):
        self.history = []

    def on_iteration(self, k, pull, push, new):
        self.history.append((k, pull.copy(), push.copy(), new.copy()))


def extract(y, completeness, flux, pot, nucleons, edges):
    result = np.divide(y, completeness, out=np.zeros_like(y), where=completeness > 0)
    return result, {}


def stub_if_missing(stack, name, **attributes):
    if find_spec(name) is None:
        module = ModuleType(name)
        vars(module).update(attributes)
        stack.enter_context(patch.dict(sys.modules, {name: module}))


def loop_fixture(stack):
    """Supply absent dependencies and keep lp_probe, the pseudo builder and recorder real."""
    for path in (D.HERE.parent, D.HERE.parent / "missed_event", D.HERE.parent / "tier3",
                 D.HERE.parent / "larger_trees"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    axes = ("pT", "p_parallel", "eavail", "q3", "W")

    def set_flag(argv, opt, value):
        argv[argv.index(opt) + 1] = value

    def argv(a, arm, truth, seed):
        return ["--npz", str(a.npz), "--bkg", str(a.bkg), "--bank", str(a.bank),
                "--expect-npz-sha256", a.expect_npz_sha256, "--expect-bkg-sha256", a.expect_bkg_sha256,
                "--hypothesis", HYPOTHESIS, "--iters", "5", "--tag", "x", "--out", str(a.runs),
                "--pseudo-seeds", f"{seed}:{seed}", "--threads", "32", "--expectation", "--no-nuisance"]

    stub_if_missing(stack, "prr_probe", Refused=P.Refused, sha256_path=P.sha256, CODE_PINS={}, LANES=8,
                    PRIMARY_SEED=991000, FLOOR_SEEDS=(994001,), GATE_FRACTION=0.95, AXES=axes,
                    runner_argv=argv, check_columns=lambda p: axes, refuse_argv=lambda a: None, check_pins=lambda *a: None)
    stub_if_missing(stack, "estimator_stability_probe", PVL_TRUTH="pvl", pvl_truth=nullcontext)
    stub_if_missing(stack, "met_partb")
    stub_if_missing(stack, "lt_shapes")
    stub_if_missing(stack, "xsec_nd", extract_cross_section_nd=extract, total_xsec=lambda *a: 0.0)
    stub_if_missing(stack, "writer_temp", temp_name=lambda p, n: p.with_suffix(f".partial-{n}"))
    stub_if_missing(stack, "s5e_candidate", install=lambda *a: None)
    stub_if_missing(stack, "s5p_truths", install=lambda *a: None, hypothesis_weight=lambda gen, *a: np.ones(len(gen)))
    loop = P.loop_environment()
    global HYPOTHESIS
    HYPOTHESIS = loop.M.HYPOTHESIS
    import s5p_nullexp
    stack.enter_context(patch.object(s5p_nullexp.s5p_universe, "check_alignment", lambda *a: None))
    stack.enter_context(patch.object(s5p_nullexp.s5p_truths, "hypothesis_weight", lambda gen, *a: np.ones(len(gen))))
    # The made-up file has neither the real one's column names nor its fine grid.
    stack.enter_context(patch.object(loop.P, "check_columns", lambda p: axes))
    stack.enter_context(patch.object(loop.T, "_set", set_flag))
    stack.enter_context(patch.object(loop.T, "_cell_matrix", lambda: np.zeros((16, loop.M.N_FINE))))
    stack.enter_context(patch.object(loop.T, "_fine_map", lambda: np.zeros(loop.M.N_FINE, dtype=np.int64)))
    return loop


class Probe(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.root = Path(tmp)

    def test_design_and_extra_sources(self):
        self.assertEqual(len(D.RUNS), 11)
        self.assertEqual(len(set(D.RUNS)), 11)
        self.assertEqual([(r.truth, r.seed) for r in D.RUNS if r.kind == "smooth"],
                         [("gibuu", 997000), ("q3", 997000), ("nuwro", 997000), ("protons", 997000),
                          ("q3", 997001), ("gibuu", 997001), ("nuwro", 997001), ("protons", 997001), ("nominal", 997000)])
        self.assertEqual(len(D.gradient_ids()), 152)
        self.assertEqual((D.LANES, D.THREADS, D.NODE_SECONDS), (4, 32, 7200))
        self.assertEqual({name: D.extra_source(name).name for name in D.EXTRAS},
                         {"sf_true_last_q3": "sf_smooth_q3_s997000", "sf_true_last_gibuu": "sf_smooth_gibuu_s997000"})

    def test_knots_full_file_frozen_both_digests(self):
        event, arrays, knots, manifest = knots_fixture(self.root)
        expected = SF.compute_knots(P.converted_truth(arrays["MCgen"]), arrays["MCreco"], arrays["pass_reco"],
                                    arrays["pass_truth"], arrays["w_reco"], arrays["w_truth"], q3_w_columns=(3, 4))
        np.testing.assert_array_equal(knots.truth, expected.truth)
        np.testing.assert_array_equal(knots.reco, expected.reco)
        with self.assertRaisesRegex(P.Refused, "already exist"):
            P.make_knots(event, self.root / "knots.json", P.sha256(event))
        np.testing.assert_array_equal(P.load_knots(self.root, None, manifest).truth, expected.truth)
        with self.assertRaisesRegex(P.Refused, "different event file checksum"):
            P.load_knots(self.root, None, {**manifest, "events_sha256": "another"})
        with event.open("ab") as f:
            f.write(b"new event bytes")
        with self.assertRaisesRegex(P.Refused, "different event file checksum"):
            P.load_knots(self.root, event, manifest)
        payload = P.read_json(self.root / "knots.json")
        payload["truth"][0][0] -= 0.01
        (self.root / "knots.json").write_text(json.dumps(payload))
        with self.assertRaisesRegex(P.Refused, "frozen before"):
            P.load_knots(self.root, event, manifest)
        manifest["knots_file_sha256"] = P.sha256(self.root / "knots.json")
        with self.assertRaisesRegex(P.Refused, "payload checksum"):
            P.load_knots(self.root, event, manifest)

    def test_sentinel_checks_and_count(self):
        event, arr, _, _ = knots_fixture(self.root)
        self.assertTrue(np.all(arr["MCgen"][~arr["pass_truth"]] == -9999))
        self.assertTrue(np.all(arr["MCreco"][~arr["pass_reco"]] == -9999))
        self.assertEqual(P.check_events(arr), 2)
        self.assertEqual(P.check_events(arr, for_knots=True), 2)
        self.assertTrue(np.isnan(P.converted_truth(arr["MCgen"])[2, 3:]).all())
        self.assertEqual(arr["MCgen"][2, 3], -9999)
        self.assertEqual(P.read_json(self.root / "job.log")["undefined_true_events"], 2)
        for name, row, col, value, why in [
            ("MCgen", 1, 0, -9999, "undefined truth"),
            ("MCreco", 1, 4, -9999, "undefined detected"),
            ("MCgen", 1, 3, -9000, "remaining value"),
            ("MCreco", 1, 0, -9001, "remaining value"),
            ("MCreco", 1, 3, np.nan, "undefined detected"),
            ("MCreco", 1, 4, np.inf, "undefined detected"),
            ("MCgen", 1, 3, np.nan, "nonfinite truth"),
        ]:
            with self.subTest(name=name, row=row, col=col):
                altered = {**arr, name: arr[name].copy()}
                altered[name][row, col] = value
                with self.assertRaisesRegex(P.Refused, why):
                    P.check_events(altered)
                with self.assertRaisesRegex(P.Refused, why):
                    P.check_events(altered, for_knots=True)
        self.assertTrue(arr["pass_reco"][11] and not arr["pass_truth"][11])
        arr["MCreco"][11] = -9999
        self.assertEqual(P.check_events(arr), 2)
        np.savez(event, **arr)
        with self.assertRaisesRegex(P.Refused, "undefined detected"):
            P.make_knots(event, self.root / "bad-knots.json", P.sha256(event))

    def test_actual_loop_fit_records_and_reverse_file_order(self):
        _, unf, knots, _ = knots_fixture(self.root)
        observed = unf["pass_reco"] & (np.arange(len(unf["MCgen"])) % 2 == 0)
        unf = {**unf, "measured": unf["MCreco"][observed], "measured_weights": unf["w_reco"][observed] * 2}
        outputs = []
        for run in (D.FIRST, D.REVERSE):
            recorder, evidence = Recorder(), {}
            with patch.object(SF, "omnifold_loop", wraps=SF.omnifold_loop) as call:
                push, trace, truth = P.smooth_unfold(run, knots, unf, recorder, evidence, 2)
            kwargs = call.call_args.kwargs
            self.assertEqual(len(recorder.history), 5)
            self.assertEqual([r["fit"] for r in evidence["fits"]], list(D.FIT_LABELS))
            self.assertEqual(len(evidence["fits"][0]["coefficients"]), 681)
            self.assertLess(max(abs(v) for v in evidence["fits"][0]["gradient"]), 1e-12)
            self.assertTrue(np.isnan(truth[2, 3]))
            self.assertEqual(kwargs["background"].shape, (0, 5))
            if run == D.REVERSE:
                self.assertEqual(len(evidence["starts"]), 15)
                expected = np.random.default_rng(1).normal(0, .1, (15, 681))
                np.testing.assert_array_equal(list(evidence["starts"].values()), expected)
                np.testing.assert_array_equal(kwargs["simulation_order"], np.arange(len(truth))[::-1])
                np.testing.assert_array_equal(kwargs["measured_order"], np.arange(len(unf["measured"]))[::-1])
            np.testing.assert_array_equal(push, recorder.history[-1][2])
            outputs.append(trace.pull)
        np.testing.assert_allclose(*outputs, rtol=1e-6, atol=0)

    def test_true_weight_fits_use_only_the_last_fit_events_at_997000(self):
        _, full, knots, manifest = knots_fixture(self.root, sentinels=False)
        (self.root / "products").mkdir()
        full["MCgen"][20:60, 3:] = -9999  # no true q3 and W: NaN in the audit file, outside the grid either way
        truth = P.converted_truth(full["MCgen"])
        full["edges"] = [full[f"edges_{i}"] for i in range(5)]
        with ExitStack() as stack:
            loop_fixture(stack)
            stack.enter_context(patch.object(D, "THREADS", 2))
            from s5c_pseudo import half_mask, split_key_for

            def source_product(hypothesis, seed, ratio):
                run = D.Run("smooth", hypothesis, seed)
                path = P.path_of(self.root, run.name)
                split_key = split_key_for(seed)
                keep = ~half_mask(len(truth), split_key)
                exp = {**full, **{k: full[k][keep] for k in ("pass_truth", "pass_reco", "MCreco", "w_truth", "w_reco")}}
                exp["w_truth"] *= 2
                audit = path.with_suffix(".audit.npz")
                digest = P.save_audit(audit, truth[keep], exp, ratio[keep])
                meta = {"sf": {"name": run.name, "audit_sha256": digest}, "pseudo_seed": seed, "split_key": split_key}
                np.savez(path, meta=json.dumps(meta))
                return path, meta, keep

            for i, hypothesis in enumerate(("q3", "gibuu")):
                name = f"sf_true_last_{hypothesis}"
                with self.subTest(name=name):
                    r = np.linspace(0.8 + i / 10, 1.2 + i / 10, len(truth))
                    wrong_path, wrong_meta, wrong_half = source_product(hypothesis, 997001, r)
                    with self.assertRaises(FileNotFoundError):
                        P.extra_fit(self.root, name, knots, manifest)
                    path, meta, half = source_product(hypothesis, 997000, r)
                    self.assertFalse(np.array_equal(half, wrong_half))
                    np.savez(path, meta=json.dumps({**meta, "split_key": wrong_meta["split_key"]}))
                    with self.assertRaisesRegex(P.Refused, "source"):
                        P.extra_fit(self.root, name, knots, manifest)
                    np.savez(path, meta=json.dumps(meta))
                    self.assertTrue(wrong_path.exists())
                    with patch.object(SF, "fit_last", wraps=SF.fit_last) as fit:
                        result = P.extra_fit(self.root, name, knots, manifest)
                    fit.assert_called_once()
                    selected = half & full["pass_truth"]
                    self.assertTrue(np.any(selected & ~full["pass_reco"]))
                    np.testing.assert_array_equal(fit.call_args.args[1], truth[selected])
                    np.testing.assert_array_equal(fit.call_args.args[2], 2 * full["w_truth"][selected])
                    np.testing.assert_array_equal(fit.call_args.args[3], (2 * full["w_truth"] * r)[selected])
                    data, result_meta = P.load_product(result)
                    self.assertEqual(result_meta["source"], f"sf_smooth_{hypothesis}_s997000")
                    self.assertEqual(data["factor"].shape, (selected.sum(),))
                    self.assertTrue(np.isnan(truth[selected]).any())
                    from s5e_trace import xs_from_push
                    as_filed = {**full, "MCgen": full["MCgen"][selected], "pass_truth": np.ones(selected.sum(), bool),
                                "w_truth": 2 * full["w_truth"][selected]}
                    np.testing.assert_array_equal(data["xtrue_flat"], xs_from_push(as_filed, r[selected]).ravel())
                    np.testing.assert_array_equal(data["xsec_flat"], xs_from_push(as_filed, data["factor"]).ravel())

    def test_made_up_control(self):
        _, _, knots, _ = knots_fixture(self.root, sentinels=False)
        with patch.object(P, "measure_fit", wraps=P.measure_fit) as measured:
            scores = P.made_up(knots, 2)
        self.assertEqual([call.args[2].shape for call in measured.call_args_list], [(20_000, 5)] * 3)
        self.assertEqual(set(scores), {"first", "missed", "last"})
        self.assertTrue(P.toy_pass(scores), scores)
        self.assertFalse(P.toy_pass({**scores, "first": .01001}))

    def test_plain_build_and_products_match_reference_entry_point(self):
        event, arr, knots, manifest = knots_fixture(self.root)
        with ExitStack() as stack:
            loop = loop_fixture(stack)
            inputs = self.root / "inputs"
            stage = inputs / "stage"
            stages = {"of_inputs_5d": event, "bkg_dump": stage / "bkg.npz", "bank_cv": stage / "bank/cv.npz"}
            stages["bank_cv"].parent.mkdir(parents=True)
            np.savez(stages["bank_cv"], unused=np.empty(0))
            np.savez(stages["bkg_dump"], bkg_reco=arr["MCreco"][:4], bkg_w=np.ones(4), bkg_nd=np.zeros(4))
            pins = {k: P.sha256(p) for k, p in stages.items()}
            hypothesis = self.root / "hyp.json"
            hypothesis.write_text("{}")
            orig_argv = loop.runner_argv

            def argv(root, task):
                line = orig_argv(root, task)
                loop.T._set(line, "--hypothesis", str(hypothesis))
                return line

            sources = [{"role": k, "name": p.name if k != "bank_cv" else "bank/cv.npz"} for k, p in stages.items()]
            sources[0]["name"] = event.name
            (stage / event.name).symlink_to(event)
            stages["of_inputs_5d"] = stage / event.name
            stage_record = {"dest": str(stage)}
            P.write_json(inputs / "stage.json", stage_record)
            for target, attr, value in (
                (loop, "SOURCES", sources), (loop, "check_stage", lambda _: stages),
                (loop, "check_files", lambda *a: None), (loop.M, "pin_of", pins.__getitem__),
                (loop, "alternative", lambda t: None), (loop, "runner_argv", argv),
                (loop, "input_pins", lambda t: pins), (loop, "code_digests", lambda: {"loop": "fixture"}),
                (loop, "check_namespace", lambda *a: None),
            ):
                stack.enter_context(patch.object(target, attr, value))
            import s5p_nullexp
            stack.enter_context(patch.object(s5p_nullexp.s5n_pseudo, "code_digests", lambda: {"fixture": "pinned"}))
            baseline = inputs / "runs"
            expected = loop.product_path(baseline, D.STARTING.plain)
            baseline_argv = argv(inputs, D.STARTING.plain)
            # The stand-in estimator supplies the same per-iteration arrays and
            # evidence to the existing plain recorder, without needing LightGBM.
            def trees(unf, rec, seed, threads, iters, r, **settings):
                from s5e_trace import xs_from_push
                w = np.ones(int(unf["pass_truth"].sum()))
                tracer = type("TreeTrace", (), {"clip": {"step1": np.zeros((5, 2)), "step2": np.zeros((5, 2))},
                              "record": lambda _: {}})()
                for i in range(1, 6):
                    rec.on_iteration(i, w, w, w)
                rec.finish(unf, tracer)
                return xs_from_push(unf, w), [], tracer

            stack.enter_context(patch.object(loop.LA, "traced_unfold", trees))
            stack.enter_context(patch.object(loop, "settings_problem", lambda *a: None))
            with loop.install(D.STARTING.plain, inputs, stage_record), redirect_stdout(io.StringIO()):
                self.assertEqual(s5p_nullexp.main(baseline_argv), 0)
            # Keep the runner's 32-thread setting, but use two solver threads in the fixture.
            original = P.smooth_unfold
            with patch.object(P, "smooth_unfold", side_effect=lambda run, k, u, r, e, t: original(run, k, u, r, e, 2)):
                smooth = P.run_plain(self.root, inputs, D.STARTING, knots, manifest)
            old, old_meta = P.load_product(expected)
            new, new_meta = P.load_product(smooth)
            self.assertEqual(set(new), set(old))
            keep = (*loop.TRUTH_KEYS, "xtrue_flat", "R16_D", "cell_of_fine", "flux", "completeness")
            self.assertTrue(P.same_bits({k: new[k] for k in keep}, {k: old[k] for k in keep}))
            self.assertEqual(new_meta["experiment"], old_meta["experiment"])
            self.assertEqual(new_meta["lp"]["background"], {"template_rows": 0, "events": 0.0})
            import s5c_pseudo
            is_b = s5c_pseudo.half_mask(len(arr["MCgen"]), s5c_pseudo.split_key_for(D.STARTING.seed))
            observed = is_b & arr["pass_reco"]
            with np.load(smooth.with_suffix(".audit.npz")) as audit:
                self.assertEqual(set(audit.files), {"MCgen", "MCreco", "measured", "r", "pass_truth", "pass_reco",
                                                    "w_reco", "w_truth", "measured_weights", "denom_nd", "flux", "data_pot",
                                                    "n_nucleons", "edges_0", "edges_1", "edges_2", "edges_3", "edges_4"})
                np.testing.assert_array_equal(audit["MCgen"], P.converted_truth(arr["MCgen"])[~is_b])
                np.testing.assert_array_equal(audit["pass_truth"], arr["pass_truth"][~is_b])
                np.testing.assert_array_equal(audit["w_truth"], 2 * arr["w_truth"][~is_b])
                np.testing.assert_array_equal(audit["r"], np.ones((~is_b).sum()))
                np.testing.assert_array_equal(audit["measured"], arr["MCreco"][observed])
                np.testing.assert_array_equal(audit["measured_weights"], 2 * arr["w_reco"][observed])
            log = (self.root / "job.log").read_text()
            self.assertIn('"undefined_true_events": 2', log)
            self.assertEqual(new_meta["lp"]["input_sha256"], old_meta["lp"]["input_sha256"])
            tree_run = D.STARTING._replace(kind="trees")
            with patch.object(D, "TREES", tree_run):
                tree = P.run_plain(self.root, inputs, tree_run, knots, manifest)
            tree_data, tree_meta = P.load_product(tree)
            self.assertTrue(P.same_bits(old, tree_data))
            self.assertNotIn("fits", tree_meta["sf"])

    def test_more_protons_control_keeps_each_half(self):
        with ExitStack() as stack:
            loop = loop_fixture(stack)
            n = 8
            half = np.array([True] * 4 + [False] * 4)
            co = np.array([.25, .25, .75, .75] * 2)
            inputs = {"MCgen": np.column_stack([co] * 5), "edges": [np.array([0, .5, 1.])] * 5,
                      "w_truth": np.arange(1, n + 1, dtype=float), "pass_truth": np.ones(n, bool)}
            ratio = loop.LA.more_protons(np.arange(n), inputs, half)
            self.assertTrue(np.any(ratio != 1))
            for side in (half, ~half):
                for c in (.25, .75):
                    keep = side & (co == c)
                    self.assertAlmostEqual(sum(inputs["w_truth"][keep]), sum((inputs["w_truth"] * ratio)[keep]))
            original = loop.MA.cell_sums
            counts = [0]

            def broken(*args):
                counts[0] += 1
                return original(*args) * (1.001 if counts[0] == 3 else 1.0)

            with patch.object(loop.MA, "cell_sums", side_effect=broken):
                with self.assertRaisesRegex(loop.LA.TraceError, "fine cell"):
                    loop.LA.more_protons(np.arange(n), inputs, half)

    def test_queue_times_first_gates_and_does_not_retry(self):
        event = self.root / "events.npz"
        event_file(event)

        def queue(out, duration, rc=0, toy_rc=0):
            events = []
            clock = [0.0]

            def launch(root, name, limit, slurm):
                events.append(name)
                if name == D.TOY:
                    return toy_rc, 1
                if name == D.FIRST.name:
                    clock[0] += duration
                    return rc, duration
                return 0, duration

            with ExitStack() as stack, redirect_stdout(io.StringIO()) as output:
                stack.enter_context(patch.object(P, "check_inputs", return_value=event))
                stack.enter_context(patch.object(P, "loop_environment", return_value=type("Loop", (), {
                    "M": type("Mass", (), {"pin_of": lambda role: P.sha256(event)})})()))
                stack.enter_context(patch.object(P, "launch", side_effect=launch))
                stack.enter_context(patch.object(P, "monotonic", side_effect=lambda: clock[0]))
                stack.enter_context(patch("sf_read.job_controls", return_value=0))
                stack.enter_context(patch("sf_read.checked_reference", return_value={}))
                ret = P.queue(out, self.root, slurm=False)
            return ret, events, output.getvalue()

        rc, events, log = queue(self.root / "over-cap", 1800)
        self.assertEqual(rc, 2)
        self.assertEqual(events, [D.TOY, D.FIRST.name])
        self.assertIn('"pass": false', log)
        rc, events, _ = queue(self.root / "failed", 50, rc=3)
        self.assertEqual((rc, events), (3, [D.TOY, D.FIRST.name]))
        self.assertEqual(queue(self.root / "failed-threads", 50, toy_rc=139)[:2], (139, [D.TOY]))
        # The batches after a first run of 1720 s would end at 6880 s: inside the limit, but not inside 95% of it.
        self.assertLess(D.price(1720, 1720, D.QUEUE[2:]), D.NODE_SECONDS)
        self.assertEqual(queue(self.root / "no-reserve", 1720)[:2], (2, [D.TOY, D.FIRST.name]))
        rc, events, _ = queue(self.root / "good", 30)
        self.assertEqual((rc, events[:2], sorted(events)), (0, [D.TOY, D.FIRST.name], sorted(D.QUEUE)))

    def test_other_loop_programs_or_clusters_stop_before_the_first_run(self):
        run = next(r for r in D.COMMON if r.truth == "protons")
        with ExitStack() as stack:
            loop = loop_fixture(stack)
            import s5c_pseudo
            task, pins = D.STARTING.plain, loop.input_pins(D.STARTING.plain)
            arrays = {n: np.zeros(shape, np.int64 if what == "i" else float) for n, (what, shape) in loop.product_arrays("plain").items()}
            meta = {"lp": loop.block(task, None, {"input_columns": list(loop.P.AXES)}), "pseudo_seed": task.seed,
                    "split_key": s5c_pseudo.split_key_for(task.seed), "iters": 5, "config": "R", "capacity": None,
                    "nuisance_draw": None, "development": {"expectation": True, "mc_fraction": "half"},
                    "input_npz_sha256": pins["of_inputs_5d"], "bkg_dump_sha256": pins["bkg_dump"],
                    "hypothesis": {"sha256": pins["hypothesis"]}, "alternative": None}
            self.assertIsNone(loop.product_problem(arrays, meta, task))
            with patch.object(loop, "code_digests", return_value={**loop.code_digests(), "one loop program": "changed"}):
                self.assertIn("code_sha256", loop.product_problem(arrays, meta, task))
        (self.root / "prep").mkdir()
        (self.root / "prep" / "extras.npz.sha256").write_text("abc  extras.npz\n")
        P.check_extras(self.root, {run: ({}, {"lp": {"extras_sha256": "abc"}})})
        stored = {run: ({}, {"lp": {"extras_sha256": "other"}})}
        with (patch("sf_read.checked_reference", return_value=stored), patch.object(P, "launch") as launch,
              redirect_stdout(io.StringIO()), self.assertRaisesRegex(P.Refused, "another cluster file")):
            P.queue(self.root / "out", self.root, slurm=False)
        launch.assert_not_called()

    def test_too_few_cores_stop_a_run_before_it_loads_anything(self):
        P.write_json(self.root / "manifest.json", {"queue": list(D.QUEUE), "code_sha256": P.own_code(), "inputs": str(self.root)})
        (self.root / "status").mkdir()
        (self.root / "status" / f"{D.TOY}.admitted").touch()
        with (patch.object(P.os, "sched_getaffinity", return_value=set(range(63))), patch.object(P, "loop_environment") as loop,
              patch.object(P, "load_knots") as knots, redirect_stdout(io.StringIO())):
            self.assertEqual(P.worker(self.root, D.TOY), 2)
        loop.assert_not_called()
        knots.assert_not_called()
        self.assertIn("63 logical CPUs, not 64", P.read_json(P.status_path(self.root, D.TOY))["why"])

    def test_the_login_check_writes_nothing_and_refuses_a_changed_folder(self):
        loop = SimpleNamespace(P=SimpleNamespace(check_pins=lambda *a: None), M=SimpleNamespace(check_139=lambda: None), CODE_PINS={}, REPO=self.root)
        line = ["preflight", "--inputs", str(self.root)]
        with (patch.object(P, "loop_environment", return_value=loop), patch.object(P, "input_stage"),
              patch("sf_read.checked_reference", return_value={}) as reference, redirect_stdout(io.StringIO()) as output):
            self.assertEqual(P.main(line), 0)
            reference.assert_called_once_with(self.root.resolve())
            reference.side_effect = P.Refused("reference D did not pass its controls")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(P.main(line), 2)
        self.assertEqual(output.getvalue(), '{"preflight": "reference D", "pass": true}\n')
        self.assertEqual(list(self.root.iterdir()), [])

    def test_queue_cli_never_needs_a_reference_reading(self):
        out = self.root / "out"
        inputs = self.root / "D"
        with patch.object(P, "queue", return_value=0) as queue:
            self.assertEqual(P.main(["queue", "--slurm", "--run-dir", str(out), "--inputs", str(inputs)]), 0)
        queue.assert_called_once_with(out, inputs, slurm=True, allocation_elapsed=0.0, allocation_seconds=7200)

    def test_launcher_prints_status_only_and_admits_once(self):
        root = self.root

        def proc(*a, **kw):
            P.write_json(P.status_path(root, D.FIRST.name),
                         {"rc": 0, "seconds": 0.3, "peak_rss_kib": 120, "unpublished_G": 0.6})
            return type("Proc", (), {"returncode": 0})()

        with patch.object(P.subprocess, "run", side_effect=proc), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(P.launch(root, D.FIRST.name, 10, False)[0], 0)
        status = json.loads(output.getvalue())
        self.assertEqual(set(status), {"rc", "peak_rss_kib", "run", "seconds"})
        self.assertEqual(status["peak_rss_kib"], 120)
        self.assertEqual(json.loads((root / "job.log").read_text()), status)
        with self.assertRaises(FileExistsError):
            P.launch(root, D.FIRST.name, 10, False)

    def test_worker_memory_is_allocated_by_slurm_and_reported(self):
        manifest = {"queue": list(D.QUEUE), "code_sha256": P.own_code(), "inputs": str(self.root)}
        P.write_json(self.root / "manifest.json", manifest)
        peak = 12 * 1024**2
        loop = SimpleNamespace(P=SimpleNamespace(check_pins=lambda *a: None), CODE_PINS={}, REPO=self.root)

        def proc(cmd, **kwargs):
            self.assertIn("--mem=100G", cmd)
            self.assertIn("--exclusive", cmd)
            self.assertIn(f"--cpus-per-task={len(cpus)}", cmd)
            self.assertEqual(kwargs["env"]["OMP_NUM_THREADS"], "32")
            return SimpleNamespace(returncode=P.worker(self.root, D.TOY))

        cpus = set(range(64))
        with (patch.object(P, "loop_environment", return_value=loop), patch.object(P.os, "sched_getaffinity", return_value=cpus),
              patch.object(P, "input_stage", return_value=(None, {"of_inputs_5d": self.root})),
              patch.object(P, "load_knots"), patch.object(P, "made_up", return_value=dict.fromkeys(D.FITS, .001)),
              patch.object(P.resource, "setrlimit", side_effect=AssertionError("worker changed a process limit")),
              patch.object(P.resource, "getrusage", return_value=SimpleNamespace(ru_maxrss=peak)),
              patch.object(P.subprocess, "run", side_effect=proc), redirect_stdout(io.StringIO()) as output):
            self.assertEqual(P.launch(self.root, D.TOY, 10, True)[0], 0)
        self.assertEqual(P.read_json(P.status_path(self.root, D.TOY))["peak_rss_kib"], peak)
        self.assertEqual(json.loads(output.getvalue().splitlines()[-1])["peak_rss_kib"], peak)
        with (patch.object(P.subprocess, "run", return_value=SimpleNamespace(returncode=137)),
              redirect_stdout(io.StringIO())):
            self.assertEqual(P.launch(self.root, D.FIRST.name, 10, True)[0], 137)
        self.assertEqual(P.read_json(P.status_path(self.root, D.FIRST.name).with_suffix(".failed.json"))["rc"], 137)

    def test_sbatch_gates_and_checksums_with_fake_slurm(self):
        deploy = self.root / "deploy"
        bindir = self.root / "bin"
        deploy.mkdir()
        bindir.mkdir()
        script = deploy / "sbatch_sf.sh"
        shutil.copyfile(D.HERE / script.name, script)
        source = deploy / "setup_salloc_env.sh"
        source.write_text("export SF_TEST_ENV=ready\n")
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=Fixture", "-c",
                                                    "user.email=sf@example.invalid", "commit", "-qm", "fixture"]):
            subprocess.run(["git", "-C", str(deploy), *args], check=True, capture_output=True)
        pin = subprocess.check_output(["git", "-C", str(deploy), "rev-parse", "HEAD"], text=True).strip()
        for directive in ("--account=m5425", "--qos=regular", "--export=ALL,HOME=/global/homes/j/josephrb",
                          "--job-name=smooth_first", "--time=02:00:00"):
            self.assertIn(f"#SBATCH {directive}", script.read_text())

        def executable(name, body):
            path = bindir / name
            path.write_text("#!/bin/bash\nset -eu\n" + body)
            path.chmod(0o755)

        executable("squeue", """
case "${@: -1}" in
    %l) echo "$SF_TEST_LIMIT" ;;
    %S) date -d "-$SF_TEST_AGE seconds" +%FT%T ;;
    '%j|%T|%i') printf '%s\n' 'smooth_first|RUNNING|17' "$SF_TEST_OTHER" ;;
    *) exit 1 ;;
esac
""")
        executable("python3", """
[[ $SF_TEST_ENV = ready && $1 = -B ]]
if [[ $2 = - ]]; then exec "$SF_TEST_PYTHON" "$@"; fi
if [[ $2 = "$PWD/nd-unfolding/smooth_gradient/gradient_control.py" ]]; then
    [[ $3 = --run && $5 = --out && $6 = "$4/gradients.json" && $# = 6 && -s $4/log-smooth_first/DONE && $OMP_NUM_THREADS = 32 ]]
    echo "made-up gradients"; touch "$6"
    exit "$SF_TEST_GRADIENT"
fi
[[ $2 = "$PWD/nd-unfolding/smooth_fits/sf_probe.py" && $3 = queue && $4 = --slurm ]]
[[ $5 = --run-dir && $7 = --inputs && "${9}" = --allocation-seconds && "${10}" = 5400 ]]
[[ "${11}" = --allocation-elapsed && "${12}" =~ ^[0-9]+$ && $# = 12 ]]
mkdir "$6/products" "$6/status"
printf 'status\n' > "$6/status/fit.json"
touch "$6/status/fit.started" "$6/knots.json"
printf 'fit\n' > "$6/products/fit.npz"
printf 'audit\n' > "$6/products/fit.audit.npz"
printf 'toy\n' > "$6/made-up.json"
exit "$SF_TEST_RC"
""")
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "SLURM_JOB_ID": "17",
               "SLURM_JOB_NAME": "smooth_first", "SF_TEST_LIMIT": "1:30:00",
               "SF_TEST_OTHER": "", "SF_TEST_PYTHON": sys.executable, "SF_TEST_RC": "0",
               "SF_TEST_AGE": "0", "SF_TEST_GRADIENT": "0"}

        def submit(out, *, use_pin=pin, extra=(), **updates):
            out.mkdir(exist_ok=True)
            return subprocess.run(["bash", str(script), str(deploy), use_pin, str(out), str(self.root / "D"), *extra],
                                  cwd=self.root, env={**env, **updates}, text=True, capture_output=True)

        out = self.root / "out"
        self.assertIn("fence.txt", submit(out).stderr)
        (out / "fence.txt").write_text("loop_\n")
        for why, options in (
            ("pinned", {"use_pin": "0" * 40}),
            ("job name", {"SLURM_JOB_NAME": "other"}),
            ("time limit", {"SF_TEST_LIMIT": "2:00:01"}),
            ("fenced jobs", {"SF_TEST_OTHER": "loop_trees|PENDING|18"}),
            ("another smooth_first", {"SF_TEST_OTHER": "smooth_first|PENDING|18"}),
            ("expected deploy", {"extra": ("repeat",)}),
        ):
            with self.subTest(why=why):
                result = submit(out, **options)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(why, result.stderr)
                self.assertEqual({p.name for p in out.iterdir()}, {"fence.txt"})
        source.write_text("export SF_TEST_ENV=changed\n")
        self.assertIn("clean", submit(out).stderr)
        subprocess.run(["git", "-C", str(deploy), "restore", source.name], check=True)
        done = "made-up gradients\ngradient control rc={}\n"  # whatever becomes of the gradients, the job has its DONE
        for case, rc, marker, options, said in (
            ("good", 0, "DONE", {}, done.format(0)),
            ("gradients failed", 0, "DONE", {"SF_TEST_GRADIENT": "3"}, done.format(3)),
            ("no time left", 0, "DONE", {"SF_TEST_AGE": "5300"}, "not started: "),
            ("stopped", 137, "STOP", {}, None),
        ):
            with self.subTest(case=case):
                folder = self.root / case
                folder.mkdir()
                (folder / "fence.txt").write_text("loop_\n")
                result = submit(folder, SF_TEST_RC=str(rc), **options)
                self.assertEqual(result.returncode, rc, result.stderr)
                log = folder / "log-smooth_first"
                self.assertEqual({p.name for p in log.iterdir()}, {marker, "SHA256SUMS", *(["gradients.log"] if said else [])})
                if said:
                    self.assertTrue((log / "gradients.log").read_text().startswith(said))
                    self.assertEqual((folder / "gradients.json").exists(), said.startswith("made-up"))
                sums = log / "SHA256SUMS"
                self.assertEqual({line.split("  ")[1] for line in sums.read_text().splitlines()},
                                 {"products/fit.npz", "products/fit.audit.npz", "made-up.json", "status/fit.json", "knots.json"})
                subprocess.run(["sha256sum", "--check", "--strict", str(sums)], cwd=folder,
                               check=True, capture_output=True)
                self.assertIn("already started", submit(folder).stderr)


if __name__ == "__main__":
    unittest.main()
