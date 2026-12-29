"""Synthetic probe tests. Run from any directory with python3 -B."""
import os

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"

from contextlib import ExitStack, nullcontext, redirect_stdout
from importlib.util import find_spec
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch

import numpy as np

import sf_design as D
import sf_probe as P
import smooth_fits as SF


def event_file(path):
    """A small event file with the production field names and grid dimensions."""
    rng = np.random.default_rng(6)
    rows = rng.uniform(0.08, 0.92, (384, 5)).astype(np.float32)
    reco = (rows * 0.97 + 0.01).astype(np.float32)
    det = np.arange(len(rows)) % 5 != 0
    truth = np.arange(len(rows)) % 11 != 0
    rows[0, 3:] = -9999
    rows[1, 4] = -9999
    shape = (14, 16, 7, 7, 6)
    edges = {f"edges_{i}": np.linspace(0, 1, dim + 1) for i, dim in enumerate(shape)}
    np.savez(path, MCgen=rows, MCreco=reco, measured=reco[:4], pass_reco=det, pass_truth=truth,
             w_reco=rng.uniform(0.8, 1.2, len(rows)), w_truth=rng.uniform(0.8, 1.2, len(rows)),
             measured_weights=np.ones(4), denom_nd=np.ones(shape), flux=np.ones(shape[0]),
             n_nucleons=1.0, data_pot=1.0, nedges=5, **edges)
    with np.load(path) as z:
        return {k: z[k] for k in z.files}


def knots_fixture(root):
    event = root / "events.npz"
    arrays = event_file(event)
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
    stack.enter_context(patch.object(loop.T, "_set", set_flag))
    stack.enter_context(patch.object(loop.T, "_cell_matrix", lambda: np.zeros((16, loop.M.N_FINE))))
    stack.enter_context(patch.object(loop.T, "_fine_map", lambda: np.zeros(loop.M.N_FINE, dtype=np.int64)))
    return loop


class Probe(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.root = Path(tmp)

    def test_design_and_extra_split_refusal(self):
        self.assertEqual(len(D.RUNS), 11)
        self.assertEqual(len(set(D.RUNS)), 11)
        self.assertEqual([(r.truth, r.seed) for r in D.RUNS if r.kind == "smooth"],
                         [("gibuu", 997000), ("q3", 997000), ("nuwro", 997000), ("protons", 997000),
                          ("q3", 997001), ("gibuu", 997001), ("nuwro", 997001), ("protons", 997001), ("nominal", 997000)])
        self.assertEqual(len(D.gradient_ids()), 152)
        self.assertEqual((D.LANES, D.THREADS, D.RUN_BYTES, D.NODE_SECONDS), (4, 32, 8_000_000_000, 7200))
        for name in D.EXTRAS:
            with self.assertRaisesRegex(NotImplementedError, "997000.*997001.*whole"):
                D.extra_source(name)

    def test_knots_full_file_frozen_both_digests(self):
        event, arrays, knots, manifest = knots_fixture(self.root)
        expected = SF.compute_knots(P.converted_truth(arrays["MCgen"]), arrays["MCreco"], arrays["pass_reco"],
                                    arrays["pass_truth"], arrays["w_reco"], arrays["w_truth"], q3_w_columns=(3, 4))
        np.testing.assert_array_equal(knots.truth, expected.truth)
        np.testing.assert_array_equal(knots.reco, expected.reco)
        with self.assertRaisesRegex(P.Refused, "already exist"):
            P.make_knots(event, self.root / "knots.json", P.sha256(event))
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
        _, arr, _, _ = knots_fixture(self.root)
        self.assertEqual(P.check_events(arr), 2)
        self.assertTrue(np.isnan(P.converted_truth(arr["MCgen"])[0, 3:]).all())
        self.assertEqual(arr["MCgen"][0, 3], -9999)
        for name, row, col, value, why in [
            ("MCgen", 0, 0, -9999, "undefined truth"),
            ("MCreco", 1, 4, -9999, "undefined detected"),
            ("MCgen", 0, 3, -9000, "remaining value"),
            ("MCreco", 0, 0, -9001, "remaining value"),
        ]:
            with self.subTest(name=name, row=row, col=col):
                altered = {**arr, name: arr[name].copy()}
                altered[name][row, col] = value
                with self.assertRaisesRegex(P.Refused, why):
                    P.check_events(altered)

    def test_actual_loop_fit_records_and_reverse_file_order(self):
        _, unf, knots, _ = knots_fixture(self.root)
        unf = {**unf, "measured": unf["MCreco"][::2], "measured_weights": unf["w_reco"][::2] * 2}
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
            self.assertTrue(np.isnan(truth[0, 3]))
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

    def test_audit_inputs_and_true_weight_fit(self):
        _, unf, knots, manifest = knots_fixture(self.root)
        path = P.path_of(self.root, D.FIRST.name)
        path.parent.mkdir()
        r = np.linspace(0.8, 1.2, len(unf["MCgen"]))
        truth = P.converted_truth(unf["MCgen"])
        unf["edges"] = [unf[f"edges_{i}"] for i in range(5)]
        digest = P.save_audit(path.with_suffix(".audit.npz"), truth, unf, r)
        np.savez(path, meta=json.dumps({"sf": {"audit_sha256": digest}}))
        with np.load(path.with_suffix(".audit.npz")) as z:
            self.assertEqual(set(z.files), {"MCgen", "MCreco", "measured", "r", "pass_truth", "pass_reco",
                                            "w_reco", "w_truth", "measured_weights", "denom_nd", "flux", "data_pot",
                                            "n_nucleons", "edges_0", "edges_1", "edges_2", "edges_3", "edges_4"})
            np.testing.assert_array_equal(z["MCgen"], truth)
        with ExitStack() as stack:
            loop_fixture(stack)
            stack.enter_context(patch.object(D, "THREADS", 2))
            fit = stack.enter_context(patch.object(SF, "fit_last", wraps=SF.fit_last))
            result = P.extra_fit(self.root, "sf_true_last_gibuu", D.FIRST, knots, manifest)
        selected = unf["pass_truth"]
        np.testing.assert_array_equal(fit.call_args.args[3], (unf["w_truth"] * r)[selected])
        data, meta = P.load_product(result)
        self.assertEqual(meta["source"], D.FIRST.name)
        self.assertEqual(data["factor"].shape, (selected.sum(),))
        self.assertEqual(data["xsec_flat"].shape, data["xtrue_flat"].shape)

    def test_made_up_control(self):
        _, _, knots, _ = knots_fixture(self.root)
        scores = P.made_up(knots, 2)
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

        def queue(out, duration, rc=0):
            events = []
            clock = [0.0]

            def launch(root, name, limit, slurm):
                events.append(name)
                if name == D.FIRST.name:
                    clock[0] += duration
                    return rc, duration
                return 0, duration

            with ExitStack() as stack, redirect_stdout(io.StringIO()) as output:
                stack.enter_context(patch.object(D, "extra_source", return_value=D.FIRST))
                stack.enter_context(patch.object(P, "check_inputs", return_value=event))
                stack.enter_context(patch.object(P, "loop_environment", return_value=type("Loop", (), {
                    "M": type("Mass", (), {"pin_of": lambda role: P.sha256(event)})})()))
                stack.enter_context(patch.object(P, "launch", side_effect=launch))
                stack.enter_context(patch.object(P, "monotonic", side_effect=lambda: clock[0]))
                stack.enter_context(patch("sf_read.job_controls", return_value=0))
                stack.enter_context(patch("sf_read.reference_products", return_value={}))
                ret = P.queue(out, self.root, self.root, slurm=False)
            return ret, events, output.getvalue()

        rc, events, log = queue(self.root / "over-cap", 1500)
        self.assertEqual(rc, 2)
        self.assertEqual(events, [D.FIRST.name])
        self.assertIn('"pass": false', log)
        rc, events, _ = queue(self.root / "failed", 50, rc=3)
        self.assertEqual((rc, events), (3, [D.FIRST.name]))
        rc, events, _ = queue(self.root / "good", 30)
        self.assertEqual((rc, events[0], set(events)), (0, D.FIRST.name, set(D.QUEUE)))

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


if __name__ == "__main__":
    unittest.main()
