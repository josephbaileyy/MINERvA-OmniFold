"""Synthetic tests of the one reader. Run from any folder with python3 -B."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_sf_probe import D, P, loop_fixture, stub_if_missing
import numpy as np

import sf_read as Q


def fit(label):
    return {"fit": label, "coefficients": [0.0] * 681, "gradient": [0.0] * 681, "steps": 3, "halvings": 2,
            "seconds": .5, "sampled_peak_rss_kib": 321, "min_factor": 0.8, "max_factor": 1.2}


def sections(x):
    return {key: np.broadcast_to(x, bins).astype(float).copy() for key, bins in Q.R.BINS.items()}


def errors(new, old, *, missing=None, bad_ref=None):
    candidate, reference = sections(np.exp(new)), sections(np.exp(old))
    if missing:
        candidate[missing][0] = np.nan
    if bad_ref:
        reference[bad_ref][0] = 0
    return Q.R.errors(candidate, reference, sections(1), sections(1))


def table(new=.81, ref=.9):
    return {s: {truth: errors(new, ref) for truth in D.TRUTHS} for s in D.SPLITS}


def pins(run):
    return {"schema": P.SCHEMA, "name": run.name, "code_sha256": {"sf": "abc"}, "knots_file_sha256": "k"}


class Read(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.root / "new"

    def test_G_threshold_print_threshold_and_two_splits(self):
        for ratio, verdict, printed in ((.899, Q.R.IN, True), (.901, Q.R.IN, False), (1., Q.R.IN, False),
                                        (1.001, Q.R.OUT, False)):
            with self.subTest(ratio=ratio):
                result = Q.judge(table(.9 * ratio))
                self.assertEqual(result["verdict"], verdict)
                self.assertEqual(result["G_at_most_0.90"], printed)
                self.assertAlmostEqual(result["G"]["ratio"], ratio)
        data = table()
        data[D.SPLITS[1]] = table(.63)[D.SPLITS[1]]
        result = Q.judge(data)
        self.assertAlmostEqual(result["G"]["ratio"], np.sqrt(.9 * .7))
        self.assertAlmostEqual(result["G"]["splits"][997000], .9)
        self.assertAlmostEqual(result["G"]["splits"][997001], .7)
        self.assertEqual(Q.judge(table(.01, .19))["G"]["ratio"], 1)
        self.assertIn("rounding", result["why"][0])

    def test_more_protons_any_set_geometric_splits_and_floor(self):
        data = table(.6, 1)
        test_set = "E_avail,q3"
        for seed, ratio in zip(D.SPLITS, (1.19, 1.02)):
            data[seed]["protons"][test_set] = errors(ratio, 1)[test_set]
        result = Q.judge(data)
        self.assertLess(result["G"]["ratio"], 1)
        self.assertEqual(result["verdict"], Q.R.OUT)
        self.assertIn(test_set, result["why"][0])
        data[D.SPLITS[1]]["protons"][test_set] = errors(.98, 1)[test_set]
        self.assertEqual(Q.judge(data)["verdict"], Q.R.IN)
        for seed in D.SPLITS:
            data[seed]["protons"][test_set] = errors(.19, .01)[test_set]
        self.assertEqual(Q.judge(data)["more_protons"]["sets"][test_set], 1)

    def test_bad_bin_and_reference_substitution(self):
        data = table()
        seed = D.SPLITS[1]
        test_set = "E_avail,W"
        data[seed]["gibuu"] = errors(.5, 1, bad_ref=test_set)
        self.assertAlmostEqual(data[seed]["gibuu"][test_set]["ref"], np.sqrt((41 + .25) / 42))
        self.assertEqual(Q.judge(data)["verdict"], Q.R.IN)
        data[seed]["gibuu"] = errors(.5, 1, missing=test_set)
        result = Q.judge(data)
        self.assertEqual(result["verdict"], Q.R.OUT)
        self.assertIsNone(result["G"])
        self.assertIn("gibuu/997001/E_avail,W", result["why"][0])

    def test_gradients_exact_set_binding_and_limit(self):
        digests = dict.fromkeys(set(D.QUEUE) - {D.TREES.name, D.TOY}, "product hash")
        values = dict.fromkeys(D.gradient_ids(), 1e-11)
        file = self.root / "gradient.json"
        obj = {"schema": "smooth-gradient/1", "product_sha256": digests.copy(), "max_abs_gradient": values}

        def get():
            file.write_text(json.dumps(obj))
            return Q.gradients(file, digests)

        self.assertEqual(get(), values)
        name = "sf_true_last_gibuu"
        values.pop(name)
        with self.assertRaisesRegex(P.Refused, name):
            get()
        values[name] = 1e-11
        some_run = D.FIRST.name
        obj["product_sha256"][some_run] = "changed product"
        with self.assertRaisesRegex(P.Refused, "exact 12 products"):
            get()
        obj["product_sha256"][some_run] = digests[some_run]
        values[name] = True
        with self.assertRaisesRegex(P.Refused, name):
            get()
        values[name] = 1e-10
        with (patch.object(Q, "check_copy"), patch.object(Q, "inspect_queue", return_value=[]),
              patch.object(Q, "prepare_read", return_value=({}, digests, {})),
              patch.object(Q, "loop_reader", return_value=SimpleNamespace(
                  LT=SimpleNamespace(read_spectra_sigma=lambda: {}, read_uncertainty=lambda _: {}))),
              patch.object(Q, "error_reader", return_value=SimpleNamespace(sets=None)),
              patch.object(Q, "local_controls", return_value={"inputs": []})):
            get()
            result = Q.read(self.root, self.root, self.root, None, file)
        self.assertEqual(result["verdict"], Q.R.NONE)
        self.assertEqual(result["controls"]["right loss"], [name])

    def test_new_product_receipts_keep_all_fits_and_check_audit(self):
        certificate = {"code_sha256": {"sf": "abc"}, "knots_file_sha256": "k"}
        self.root.joinpath("products").mkdir()
        for run in D.RUNS:
            path = P.path_of(self.root, run.name)
            sf = pins(run)
            if run != D.TREES:
                audit = path.with_suffix(".audit.npz")
                np.savez(audit, MCgen=np.zeros((3, 5)), r=np.ones(3))
                sf.update(fits=[fit(label) for label in D.FIT_LABELS], audit_sha256=P.sha256(audit))
            np.savez(path, meta=json.dumps({"sf": sf}), xsec_flat=np.ones(3))
        def write_extra(name, source):
            source_audit = P.path_of(self.root, source.name).with_suffix(".audit.npz")
            sf = {**certificate, "name": name, "source": source.name, "fit": fit(name),
                  "audit_sha256": P.sha256(source_audit)}
            path = P.path_of(self.root, name)
            np.savez(path, meta=json.dumps(sf), factor=np.ones(3))

        for name in D.EXTRAS:
            write_extra(name, D.extra_source(name))
        P.write_json(self.root / "made-up.json", dict.fromkeys(D.FITS, .001))
        for name in D.QUEUE:
            path = self.root / "made-up.json" if name == D.TOY else P.path_of(self.root, name)
            P.write_json(P.status_path(self.root, name), {"rc": 0, "peak_rss_kib": 12 * 1024**2, "name": name,
                                                        "product_sha256": P.sha256(path)})
        products, digests = Q.load_new(self.root, certificate)
        self.assertEqual(len(digests), 14)
        self.assertEqual(len(products[D.FIRST.name][1]["sf"]["fits"]), 15)
        self.assertNotIn("fits", products[D.TREES.name][1]["sf"])
        self.check_reading_elsewhere(certificate, digests)
        name = "sf_true_last_q3"
        source = D.extra_source(name)
        write_extra(name, source._replace(seed=997001))
        receipt_path = P.status_path(self.root, name)
        receipt = P.read_json(receipt_path)
        receipt_path.write_text(json.dumps({**receipt, "product_sha256": P.sha256(P.path_of(self.root, name))}))
        with self.assertRaisesRegex(P.Refused, "extra fit used a different source"):
            Q.load_new(self.root, certificate)
        write_extra(name, source)
        receipt_path.write_text(json.dumps({**receipt, "product_sha256": P.sha256(P.path_of(self.root, name))}))
        with P.path_of(self.root, source.name).with_suffix(".audit.npz").open("ab") as f:
            f.write(b"replaced")
        with self.assertRaisesRegex(P.Refused, "audit inputs"):
            Q.load_new(self.root, certificate)

    def check_reading_elsewhere(self, certificate, digests):
        """The job's folder without its audit files, on a machine without D's inputs."""
        log = self.root / "log-smooth_first"
        log.mkdir()
        P.write_json(self.root / "knots.json", {})
        P.write_json(self.root / "controls.json", {})
        P.write_json(self.root / "manifest.json", {**certificate, "schema": P.SCHEMA, "queue": list(D.QUEUE),
                                                   "inputs": "/nowhere/run", "events_sha256": "event pin"})
        listed = [*sorted(self.root.glob("products/*.npz")), *sorted(self.root.glob("status/*.json")),
                  *(self.root / f for f in ("made-up.json", "manifest.json", "knots.json", "controls.json"))]
        text = "".join(f"{P.sha256(f)}  {f.relative_to(self.root)}\n" for f in listed)
        (log / "SHA256SUMS").write_text(text)
        (log / "DONE").touch()
        aside = self.root / "aside"
        aside.mkdir()
        for f in self.root.glob("products/*.audit.npz"):
            f.rename(aside / f.name)
        pin = ["event pin"]
        loop = SimpleNamespace(M=SimpleNamespace(pin_of=lambda role: pin[0]))
        with (patch.object(P, "loop_environment", return_value=loop), patch.object(P, "load_knots") as knots,
              patch.object(P, "own_code", return_value=certificate["code_sha256"]),
              patch.object(P, "check_inputs", side_effect=FileNotFoundError("no inputs here")) as inputs):
            self.assertEqual(Q.prepare_products(self.root)[1], digests)
            inputs.assert_not_called()
            self.assertIsNone(knots.call_args.args[1])
            with self.assertRaisesRegex(FileNotFoundError, "no inputs here"):
                Q.prepare_products(self.root, in_job=True)
            pin[0] = "another"
            with self.assertRaisesRegex(P.Refused, "another event file"):
                Q.prepare_products(self.root)
            pin[0] = "event pin"
            audit = P.sha256(aside / f"{D.FIRST.name}.audit.npz")
            for changed, why in ((text.replace(digests[D.FIRST.name], "0" * 64), "not the file the job listed"),
                                 (text.replace(audit, "1" * 64), "audit inputs"),
                                 ("".join(text.splitlines(keepends=True)[1:]), "differs from the queue")):
                (log / "SHA256SUMS").write_text(changed)
                with self.assertRaisesRegex(P.Refused, why):
                    Q.prepare_products(self.root)
            (log / "SHA256SUMS").write_text(text)
            # A slip in the command must not use up the one reading.
            args = [x for name in ("reference", "reference-read", "uncertainty", "gradients")
                    for x in (f"--{name}", str(self.root / "absent"))]

            def refused(why, root=self.root):
                with redirect_stderr(io.StringIO()) as said:
                    self.assertEqual(Q.main(["--run-dir", str(root), "--out", str(self.out), *args]), 2)
                self.assertRegex(said.getvalue(), f"refusing: .*{why}")
                self.assertFalse(self.out.exists() or (root / "reading.json").exists())

            refused("absent")
            refused("not the folder of an ended job", self.root / "mistyped")
            self.assertFalse((self.root / "mistyped").exists())
            for f in (P.path_of(self.root, D.TREES.name), P.status_path(self.root, D.TOY), self.root / "made-up.json",
                      log / "DONE", log / "SHA256SUMS"):
                with self.subTest(lacks=f.name):
                    f.rename(aside / "one")
                    refused("copy lacks|ended job")
                    (aside / "one").rename(f)
            (log / "STOP").touch()
            refused("ended job")
            # A job that stopped: what it lacked itself gives "no result", what only the copy lacks still refuses.
            (log / "DONE").unlink()
            last, status = P.path_of(self.root, "sf_true_last_gibuu"), P.status_path(self.root, "sf_true_last_gibuu")
            for f in (last, status):
                f.rename(aside / f"kept-{f.name}")
            refused("copy lacks")
            (log / "SHA256SUMS").write_text("".join(x for x in text.splitlines(keepends=True) if "sf_true_last_gibuu" not in x))
            self.assertEqual(Q.read(self.root, None, None, None, None)["verdict"], Q.R.NONE)
            for f in (last, status):
                (aside / f"kept-{f.name}").rename(f)
        for f in aside.glob("*.audit.npz"):
            f.rename(self.root / "products" / f.name)

    def test_fit_records_and_memory_validation(self):
        records = [fit(label) for label in D.FIT_LABELS]
        self.assertIsNone(Q.fit_problem(records, D.FIT_LABELS))
        self.assertIn("missing", Q.fit_problem(records[:-1], D.FIT_LABELS))
        records[2]["gradient"][0] = 1e-12
        self.assertIn("1/last: fit stopped", Q.fit_problem(records, D.FIT_LABELS))
        records[2]["gradient"][0] = 0.0
        records[2].pop("sampled_peak_rss_kib")
        self.assertIn("memory", Q.fit_problem(records, D.FIT_LABELS))

    def test_missing_stopped_failed_controls_and_no_early_publication(self):
        P.write_json(P.status_path(self.root, D.FIRST.name), {"rc": 3, "why": "1/missed: stopped"})
        make = self.root / "made-up.json"
        P.write_json(make, dict.fromkeys(D.FITS, .005))
        with patch.object(Q, "check_copy"):
            res = Q.read(self.root, None, None, None, None)
        self.assertEqual(res["verdict"], Q.R.NONE)
        with self.assertRaises(ValueError):
            Q.publish(self.root, self.out, {**res, "G": np.nan})
        self.assertFalse((self.root / "reading.json").exists())
        self.assertTrue(any("stopped fit" in x and "1/missed" in x for x in res["why"]))
        self.assertTrue(any(f"{D.TREES.name}: missing" in x for x in res["why"]))
        self.assertFalse(self.out.exists())
        Q.publish(self.root, self.out, res)
        self.assertIn("NO RESULT", (self.out / "result.txt").read_text())
        with self.assertRaises(FileExistsError):
            Q.publish(self.root, self.root / "another", res)
        self.assertFalse((self.root / "another").exists())

    def test_reverse_bin_tolerance_and_nonfinite(self):
        a = {"cells": np.array([1.0, 0.0, np.nan]), "E_avail,W": np.array([2.0])}
        b = {"cells": np.array([1.0 + 0.99e-6, 0.0, np.nan]), "E_avail,W": np.array([2.0])}
        self.assertIsNone(P.reversal_problem(a, b))
        b["cells"][0] = 1.0 + 1.01e-6
        self.assertEqual(P.reversal_problem(a, b), "cells")
        b["cells"][0] = 1
        b["cells"][1] = 1e-30
        self.assertEqual(P.reversal_problem(a, b), "cells")
        b["cells"][1] = 0
        b["cells"][2] = 1
        self.assertEqual(P.reversal_problem(a, b), "cells")

    def test_reference_requires_d_read_and_exact_checksums(self):
        reference = self.root / "reference"
        receipt_dir = self.root / "D-reading"
        receipt_file = receipt_dir / "result.json"
        tasks = [run.plain for run in (*D.COMMON, D.STARTING)]
        sums = {}
        for run in (*D.COMMON, D.STARTING):
            p = reference / "runs" / f"{run.plain.tid}.npz"
            p.parent.mkdir(exist_ok=True, parents=True)
            np.savez(p, meta=json.dumps({"lp": {"input_sha256": {"event": "e"}, "code_sha256": {"loop": "l"}}}),
                     xsec_flat=np.ones(3))
            sums[str(p.relative_to(reference))] = P.sha256(p)
        state = SimpleNamespace(no_d=None, voided=lambda _: [], sums=sums)
        loop = SimpleNamespace(todo=lambda root, job: tasks if job == "trees" else [],
                               product_path=lambda root, task: root / f"{task.tid}.npz",
                               M=SimpleNamespace(load_product=P.load_product), product_problem=lambda *a: None)
        reader = SimpleNamespace(L=loop, SCHEMA="loop-tests-read/1", Products=lambda *a: state)
        obj = {"schema": reader.SCHEMA, "declaration_sha256": D.LP.DECLARATION_SHA256,
               "tests": {"D": {"verdict": Q.R.OUT}}, "product_sha256": dict(sums)}
        P.write_json(receipt_file, obj)
        with patch.object(Q, "loop_reader", return_value=reader):
            self.assertEqual(len(Q.reference_products(reference, receipt_dir)), 9)
            state.voided = lambda _: ["truth"]
            with self.assertRaisesRegex(P.Refused, "truth"):
                Q.reference_products(reference, receipt_dir)
            state.voided = lambda _: []
            obj["tests"]["D"]["verdict"] = Q.R.NONE
            receipt_file.write_text(json.dumps(obj))
            with self.assertRaisesRegex(P.Refused, "no completed reading"):
                Q.reference_products(reference, receipt_dir)
            obj["tests"]["D"]["verdict"] = Q.R.IN
            receipt_file.write_text(json.dumps(obj))
            with (reference / sorted(sums)[0]).open("ab") as f:
                f.write(b"changed")
            with self.assertRaisesRegex(P.Refused, "checksum"):
                Q.reference_products(reference, receipt_dir)

    def test_job_checks_d_products_controls_and_sums_without_the_reading(self):
        reference = self.root / "reference"
        tasks = [run.plain for run in (*D.COMMON, D.STARTING)]
        with ExitStack() as stack:
            loop = loop_fixture(stack)
            shape = (14, 16, 7, 7, 6)
            stub_if_missing(stack, "s5p_stage1_inspect", fine_shape=lambda: shape,
                            fine_volume=lambda: np.ones(np.prod(shape)))
            lp_reader = Q.loop_reader()
            stack.enter_context(patch.object(loop, "todo", side_effect=lambda root, job: tasks if job == "trees" else []))
            problem = stack.enter_context(patch.object(loop, "product_problem", return_value=None))
            state = {"controls": {"truth": {"failed": [], "voids": []}}}
            controls = stack.enter_context(patch.object(loop, "controls", return_value=state))
            stack.enter_context(patch.object(lp_reader.LT, "read_spectra_sigma", return_value={}))
            stack.enter_context(patch.object(Q, "prepare_products", return_value=({}, {})))
            local = stack.enter_context(patch.object(Q, "local_controls", return_value={"same loop": []}))
            sums = []
            for task in tasks:
                path = loop.product_path(reference / "runs", task)
                path.parent.mkdir(parents=True, exist_ok=True)
                np.savez(path, meta=json.dumps({"lp": {}}), xsec_flat=np.ones(3))
                sums.append(f"{P.sha256(path)}  {path.relative_to(reference)}\n")
            P.write_json(reference / "manifest.json", {"readers": {n: P.sha256(loop.HERE / n) for n in loop.READERS}})
            for job in D.LP.JOBS:
                folder = reference / f"log-{job}"
                folder.mkdir()
                (folder / "DONE").touch()
                (folder / "SHA256SUMS").write_text("".join(sums) if job == "trees" else "")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(Q.job_controls(self.root, reference), 0)
            self.assertEqual(set(local.call_args.args[2]), set((*D.COMMON, D.STARTING)))
            controls.assert_called_once_with(reference, D.LP.JOBS)
            self.assertEqual([call.args[2] for call in problem.call_args_list], tasks)
            state["controls"]["truth"] = {"failed": [tasks[0].tid], "voids": ["D"]}
            with self.assertRaisesRegex(P.Refused, "truth"):
                Q.checked_reference(reference)
            state["controls"]["truth"] = {"failed": [], "voids": []}
            task = tasks[0]
            path = loop.product_path(reference / "runs", task)
            with path.open("ab") as f:
                f.write(b"changed")
            with self.assertRaisesRegex(P.Refused, "checksum"):
                Q.checked_reference(reference)
            path.unlink()
            with self.assertRaisesRegex(loop.Refused, "list has a line"):
                Q.checked_reference(reference)

    def test_local_controls_use_new_pins_and_same_bits(self):
        keys = ("xtrue_flat", "completeness", "flux", "data_pot", "n_nucleons", "cell_of_fine",
                "R16_D", "R16_true", "R16_prior", "reco_in_cells")
        arrays = {k: np.ones(3) for k in keys} | {"xsec_flat": np.ones(3)}
        lp = {"input_sha256": {"event": "a"}, "code_sha256": {"loop": "b"}, "extras_sha256": "c"}
        stored = {run: (arrays, {"lp": lp}) for run in (*D.COMMON, D.STARTING)}
        products = {r.name: (dict(arrays), {"lp": dict(lp), "sf": pins(r)}) for r in D.RUNS}
        products[D.REVERSE.name][1]["sf"].update(
            order="reverse", starts={f"{i + 1}/{fit}": v.tolist() for (i, fit), v in P.starts_for(D.REVERSE).items()})
        P.write_json(self.root / "made-up.json", dict.fromkeys(D.FITS, .001))
        with patch.object(P, "loop_environment", return_value=SimpleNamespace(TRUTH_KEYS=())):
            self.assertFalse(any(Q.local_controls(self.root, products, stored, lambda x: sections(x[0])).values()))
            products[D.FIRST.name][1]["lp"]["code_sha256"] = {"loop": "other"}
            products[D.TREES.name][0]["xsec_flat"] = np.ones(3) * (1 + 1e-15)
            failed = Q.local_controls(self.root, products, stored, lambda x: sections(x[0]))
        self.assertTrue(failed["inputs"])
        self.assertIn("code_sha256", failed["inputs"][0])
        self.assertTrue(failed["same loop"])

    def test_reader_projects_scores_and_prints_every_diagnostic(self):
        with ExitStack() as stack:
            loop = loop_fixture(stack)
            shape = (14, 16, 7, 7, 6)
            flat = np.ones(np.prod(shape))
            stub_if_missing(stack, "s5p_stage1_inspect", fine_volume=lambda: np.ones_like(flat), fine_shape=lambda: shape)
            reader = Q.loop_reader()
            cell_map = np.tile(flat / len(flat), (16, 1))
            stack.enter_context(patch.object(loop.T, "_cell_matrix", return_value=cell_map))
            spectra = {s: {"cells": list(range(Q.R.BINS[s])), "rel_sigma": np.ones(Q.R.BINS[s])}
                       for s in Q.R.SETS if s != "cells"}
            cells = {key: np.ones(16) for key in ("C_total", "minus_gibuu", "minus_nuwro")}
            stack.enter_context(patch.object(reader.LT, "read_uncertainty", return_value=cells))
            stack.enter_context(patch.object(reader.LT, "read_spectra_sigma", return_value=spectra))
            products = {run.name: ({"xsec_flat": flat * np.exp(.8)}, {"sf": {"fits": [fit(label) for label in D.FIT_LABELS]}})
                        for run in D.RUNS}
            ref = {run: ({"xsec_flat": flat * np.e, "xtrue_flat": flat}, {}) for run in (*D.COMMON, D.STARTING)}
            for name, truth in D.EXTRAS.items():
                products[name] = {"xsec_flat": flat, "xtrue_flat": flat}, {
                    "fit": fit(name), "source": f"sf_smooth_{truth}_s997000", "rms_log_factor_error": .2}
            gradient_file = self.root / "gradient.json"
            gradient_file.write_text("{}")
            stack.enter_context(patch.object(Q, "check_copy"))
            stack.enter_context(patch.object(Q, "inspect_queue", return_value=[]))
            stack.enter_context(patch.object(Q, "prepare_read", return_value=(products, {}, ref)))
            stack.enter_context(patch.object(Q, "local_controls", return_value={"inputs": []}))
            stack.enter_context(patch.object(Q, "gradients", return_value=dict.fromkeys(D.gradient_ids(), 1e-11)))
            e_fn = stack.enter_context(patch.object(Q.R, "errors", wraps=Q.R.errors))
            g_fn = stack.enter_context(patch.object(Q.R, "gain", wraps=Q.R.gain))
            result = Q.read(self.root, self.root, self.root, self.root, gradient_file)
        self.assertEqual(e_fn.call_count, 9)
        self.assertEqual(g_fn.call_count, 2)
        self.assertAlmostEqual(result["G"]["ratio"], .8)
        self.assertEqual(set(result["errors"]), set(D.SPLITS))
        self.assertEqual(set(result["errors"][997001]), set(D.TRUTHS))
        self.assertEqual(result["missed_event_factors"][D.FIRST.name], {"min": .8, "max": 1.2})
        self.assertEqual(sum(map(len, result["fits"].values())), 150)
        self.assertEqual(len(result["true_weight_last_fits"]), 2)
        page = Q.page(result)
        self.assertEqual(page.count("unfolded half of split 997000"), 2)
        for fit_result in result["true_weight_last_fits"].values():
            self.assertEqual(fit_result["sample"], "unfolded half of split 997000")
        self.assertIn("The fake data have zero background", page)
        self.assertIn("The reversal checks the program", page)
        for word in ("starting_simulation", "missed_event_factors", "true_weight_last_fits",
                     "nuwro", "997001", "E_avail,W", "steps", "halvings", "last_gradient", "sampled_peak_rss_kib"):
            self.assertIn(word, page)


if __name__ == "__main__":
    unittest.main()
