#!/usr/bin/env python3
"""C1's seven G5 rows on test_fs4_t1_entry's made-up input, through the real runners.

With LightGBM 4.6.0 every fit and every gate is real (the driver's refinement module, which imports ROOT, has a
stand-in). Without it, the estimators and G3 are stand-ins too, and the tests that need real fits are skipped.
Run: python3 -B nd-unfolding/tests/test_c1_g5_row.py
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import traceback
import unittest
import unittest.mock as um
from hashlib import sha256
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
import c1_g5_row as R  # noqa: E402
import g5_readout  # noqa: E402
import test_fs4_t0 as T  # noqa: E402
import test_fs4_t1_entry as TE  # noqa: E402

REAL = TE.HAVE_LGB
DATA, PROBES = list(R.ROLES)[:3], list(R.ROLES)[3:]


@contextlib.contextmanager
def fits(staged):
    """T1's stand-ins, or with LightGBM its own small estimators (as TE.RealLightGBM builds them)."""
    with contextlib.ExitStack() as x:
        if REAL:
            import lightgbm as lgb

            def loop(kind, nvars, seed=None):
                p = {"n_estimators": 5, "num_leaves": 8, "verbose": -1, "random_state": seed}
                return lgb.LGBMClassifier(**p), lgb.LGBMClassifier(**p), lgb.LGBMRegressor(**p)

            u2d = type("U2D", (), {"refine_stay_positive": staticmethod(T.refine_stay_positive), "_make_bkg_classifier":
                                   staticmethod(lambda est, params, dev: lgb.LGBMClassifier(
                                       **{**T.s5n_pseudo.DRIVER_CLASSIFIER_DEFAULTS, **params, "verbose": -1}))})
            x.enter_context(um.patch.object(T, "U2D", u2d))
            x.enter_context(um.patch.object(T.trm, "standin_estimators", loop))
        x.enter_context(TE.stubs(staged, REAL))
        yield


def quiet(call):
    """(exit code, stdout, stderr); an escaped exception reads "raised"."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = call()
        except SystemExit as exc:
            rc = exc.code
        except Exception:
            traceback.print_exc()
            rc = "raised"
    return rc, out.getvalue(), err.getvalue()


class Rows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.d = d = Path(tmp.name)
        cls.st = st = TE.write_t1_fixture(d)
        cls.config1 = {"schema": "c1-config/1", "npz_sha256": st["sha"][0], "bkg_sha256": st["sha"][1],
                       "eavail_ratio_sha256": None, "iters": 5, "threads": 1, "estimator_seed": 42, "capacity": None,
                       "refine_config": "R", "edge_set": "E1", "max_bin": 255, "offset": 0.0, "lightgbm": TE.LGB}
        cls.inputs = ["--npz", st["npz"], "--bkg", st["bkg"]]
        cls.edges = {"data": d / "edges-data", "probe800000": d / "edges-probe"}
        spec = cls.spec("config-1.json", cls.config1)
        runner = [*T.inputs_args(st), "--construction", "data", "--pairs=-:-", "--iters", "5", "--threads=1", "--tag", "prep"]
        cls.preps = [
            cls.quiet(lambda: R.C1.main(["prep", "--config", spec, "--edges-out", str(cls.edges["data"]), "--", *runner])),
            cls.quiet(lambda: R.main(["prep-probe", "--config", spec, *cls.inputs, "--edges-out",
                                      str(cls.edges["probe800000"])], TE.LGB))]
        if any(rc != 0 for rc, _, _ in cls.preps):
            raise AssertionError(cls.preps)
        cls.config2 = cls.config1 | {"schema": "c1-config/2", "edges_index_sha256": {
            k: sha256((v / "INDEX.json").read_bytes()).hexdigest() for k, v in cls.edges.items()}}
        cls.spec2 = cls.spec("config-2.json", cls.config2)
        cls.done = {role: cls.row(role) for role in R.ROLES}

    @classmethod
    def quiet(cls, call):
        with fits(cls.st), um.patch.object(R.S, "o3_check", lambda version=None: {"lightgbm": version or TE.LGB}):
            return quiet(call)

    @classmethod
    def spec(cls, name, document):
        path = cls.d / name
        path.write_text(json.dumps(document))
        return f"{path}:{sha256(path.read_bytes()).hexdigest()}"

    @classmethod
    def row(cls, role, out=None, edges=None, spec=None, extra=()):
        """((exit code, stdout, stderr), output folder)"""
        out = cls.d / "runs" / (out or role)
        argv = ["run", "--role", role, "--config", spec or cls.spec2, "--edges", str(edges or cls.edges[R.ROLES[role][0]]),
                *cls.inputs, "--out", str(out), *extra]
        return cls.quiet(lambda: R.main(argv, TE.LGB)), out

    def product(self, out):
        files = sorted(out.glob("*.npz"))
        self.assertEqual(len(files), 1)
        with np.load(files[0], allow_pickle=False) as z:
            return z["xsec_flat"], json.loads(str(z["meta"]))

    def refused(self, result, text):
        (rc, _, err), out = result
        self.assertEqual(rc, 5, err)
        self.assertIn(text, err)
        self.assertEqual(list(out.glob("*")) if out.exists() else [], [])

    def test_every_row_holds_and_records_what_ran(self):
        for role, ((rc, _, err), out) in self.done.items():
            with self.subTest(role=role):
                self.assertEqual(rc, 0, err)
                source, jitter, seed, permutation = R.ROLES[role]
                xs, meta = self.product(out)
                self.assertTrue(np.isfinite(xs).all() and xs.any())
                g5 = meta["g5"]
                self.assertEqual(g5["witnesses"], {"outcome": "HOLDS", "gates": dict.fromkeys(
                    R.GATES | ({"order"} if permutation else set()), True)})
                self.assertEqual((g5["role"], g5["candidate"], g5["config_sha256"], g5["edges_index_sha256"]),
                                 (role, "C1", self.spec2.rsplit(":", 1)[1], self.config2["edges_index_sha256"][source]))
                self.assertEqual((meta["estimator_seed"], meta["iters"], meta.get("jitter_seed"), meta.get("permute_seed")),
                                 (seed, 5, jitter, permutation))
                self.assertEqual((meta.get("construction"), meta["pseudo_seed"]),
                                 ("data", None) if source == "data" else (None, 800000))
                self.assertEqual({k: meta["refinement"]["classifier_params"][k] for k in T.R}, T.R)
                self.assertEqual(meta["refinement"]["classifier_params"]["random_state"], seed + 3)
                side = json.loads(next(out.glob("*.pfb.json")).read_text())
                self.assertEqual(side["product_sha256"], sha256(next(out.glob("*.npz")).read_bytes()).hexdigest())

    def test_the_probe_base_is_t1s_own_row(self):
        """T1's entry unfolds the same experiment in the same cell: the same edges and the same bits."""
        root, argv = self.d / "t1", lambda out: TE.t0row("R", T.c3_argv(self.st, "R", out))
        (self.d / "rows.json").write_text('{"C3": "C3"}')
        for step in (["prep", "--root", str(root), "--key", "C3", "--", *argv(self.d / "unused")],
                     ["members", "--root", str(root), "--rows", str(self.d / "rows.json")],
                     ["run", "--root", str(root), "--task-id", "C3", "--", *argv(self.d / "runs/t1")]):
            rc, _, err = self.quiet(lambda: TE.T1.main(step, lightgbm_version=TE.LGB))
            self.assertEqual(rc, 0, err)
        mine, theirs = (json.loads((p / "INDEX.json").read_text())["sets"]
                        for p in (self.edges["probe800000"], root / "sets/C3"))
        self.assertEqual(mine, theirs)
        self.assertEqual(self.product(self.done["probe_base"][1])[0].tobytes(), self.product(self.d / "runs/t1")[0].tobytes())

    @unittest.skipUnless(REAL, "needs LightGBM")
    def test_fixed_edges_remove_the_jitter_and_a_permutation_changes_last_digits_only(self):
        flat = {role: self.product(out)[0] for role, (_, out) in self.done.items()}
        self.assertNotEqual(flat["data_base"].tobytes(), flat["probe_base"].tobytes())
        for role in ("probe_perm1", "probe_perm2"):
            self.assertNotEqual(flat[role].tobytes(), flat["probe_base"].tobytes())
            np.testing.assert_allclose(flat[role], flat["probe_base"], rtol=1e-12)
        for role in ("data_jit1", "data_jit2"):
            self.assertEqual(flat[role].tobytes(), flat["data_base"].tobytes())

    def test_the_readout_accepts_these_products_and_not_swapped_ones(self):
        self.assertEqual(list(R.ROLES), list(g5_readout.DATA + g5_readout.PROBES))
        products = {role: next(out.glob("*.npz")).read_bytes() for role, (_, out) in self.done.items()}
        report = {}
        self.assertEqual(g5_readout.check_witnesses(products, report), "HOLDS")
        g5_readout.check_identity(products, "C1", report)
        digest = self.spec2.rsplit(":", 1)[1]
        self.assertEqual(report["shared"]["config_sha256"], digest)
        g5_readout.check_config(products, self.config2, report | {"inputs": {"config": {"sha256": digest}}})
        for a, b in (("data_jit1", "data_jit2"), ("data_base", "data_jit1"), ("probe_base", "probe_seed43"),
                     ("probe_perm1", "probe_perm2")):
            with self.subTest(swapped=(a, b)), self.assertRaises(g5_readout.Refusal):
                g5_readout.check_identity(products | {a: products[b], b: products[a]}, "C1", {})

    def test_data_rows_print_no_cross_section(self):
        for role in DATA:
            lines = [json.loads(line) for line in self.done[role][0][1].splitlines()]
            self.assertEqual([sorted(line) for line in lines], [["out", "rc", "seconds_unfold"]], role)

    def test_a_jitter_that_moves_nothing_is_not_applied(self):
        with um.patch.object(R.s5p_numerics.s5e_trace, "jitter_coords", lambda x, seed, edges: np.asarray(x, np.float64)):
            (rc, _, err), out = self.row("data_jit1", "still")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.product(out)[1]["g5"]["witnesses"]["outcome"], "JITTER NOT APPLIED")

    def test_each_part_of_j_sees_a_jitter_that_is_not_the_declared_one(self):
        """The runner gets seed 6's rows in place of seed 1's; the outcome alone doesn't show which part of J saw it."""
        real, calls, seen, data_unfold = R.s5p_numerics.jittered, [], {}, R.Row.data_unfold

        def jittered(inputs, bkg, seed):  # the runner calls it first, the witness second
            calls.append(seed)
            return real(inputs, bkg, seed + 5 if len(calls) == 1 else seed)

        def spy(row, st):
            unfold0 = row.unfold0

            def unfold(exp, dtype, *args, **kw):
                seen.update(st, run=R.P.role_matrices(exp, dtype))
                return unfold0(exp, dtype, *args, **kw)
            row.unfold0 = unfold
            return data_unfold(row, st)
        with um.patch.object(R.s5p_numerics, "jittered", jittered), um.patch.object(R.Row, "data_unfold", spy):
            (rc, _, err), out = self.row("data_jit1", "seed6")
        self.assertEqual((rc, calls), (0, [1, 1]), err)
        self.assertEqual(self.product(out)[1]["g5"]["witnesses"]["outcome"], "JITTER NOT APPLIED")
        sources = [*R.P.SOURCES, "bkg_reco"]
        self.assertEqual([text.split(":")[0] for text in seen["j"]["j1"]], sources)
        self.assertEqual(list(seen["j"]["j3"]), sources)
        self.assertTrue(all(moved["moved_off_edge"] > 0 for moved in seen["j"]["j3"].values()))
        inputs, bkg = seen["inputs"], seen["bkg"]
        for name, want in (("base_roles", R.s5n_pseudo.build_data(inputs, bkg)),
                           ("rebuilt_roles", R.s5n_pseudo.build_data(*real(inputs, bkg, 1)))):
            want = R.P.role_matrices(want, seen["run"]["ref"][0].dtype)
            for role in want:
                with self.subTest(rows=name, role=role):
                    got = seen[name][role][0]
                    np.testing.assert_array_equal(got, want[role][0])
                    self.assertFalse(np.array_equal(got, seen["run"][role][0]))

    def test_j_sees_a_background_that_is_not_jittered(self):
        real = R.s5p_numerics.jittered
        with um.patch.object(R.s5p_numerics, "jittered", lambda inputs, bkg, seed: (real(inputs, bkg, seed)[0], bkg)):
            (rc, _, err), out = self.row("data_jit2", "still-background")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.product(out)[1]["g5"]["witnesses"]["outcome"], "JITTER NOT APPLIED")

    def test_j_sees_a_permutation_that_did_not_run_as_declared(self):
        def other(exp, base, sim_fit, seed, real=R.permuted_roles):
            return real(exp, base, sim_fit, seed + 5)
        with um.patch.object(R, "permuted_roles", other):
            (rc, _, err), out = self.row("probe_perm1", "other-order")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.product(out)[1]["g5"]["witnesses"]["outcome"], "INVALID")

    def test_a_permutation_that_moves_nothing_is_invalid(self):
        real = R.permuted_roles
        with um.patch.object(R, "permuted_roles", lambda *args: (*real(*args)[:2], False)):
            (rc, _, err), out = self.row("probe_perm2", "unmoved")
        self.assertEqual(rc, 0, err)
        witnesses = self.product(out)[1]["g5"]["witnesses"]
        self.assertEqual((witnesses["outcome"], witnesses["gates"]["order"]), ("INVALID", False))

    def test_another_input_or_other_edges_refuse_before_any_fit(self):
        data, probe = self.edges["data"], self.edges["probe800000"]
        self.refused(self.row("probe_base", "r1", edges=data), "edges are unreadable")
        moved = self.d / "edges-moved"
        shutil.copytree(probe, moved)
        receipt = moved / R.RECEIPTS["probe800000"]
        receipt.write_text(json.dumps(json.loads(receipt.read_text()) | {"member": "0" * 64}))
        self.refused(self.row("probe_base", "r2", edges=moved), "not the input its edges were built from")
        receipt.write_text(json.dumps(json.loads(receipt.read_text()) | {"index_sha256": "0" * 64}))
        self.refused(self.row("probe_base", "r9", edges=moved), "not the config's probe800000 set")
        other = self.config2["edges_index_sha256"] | {"probe800000": "0" * 64}
        self.refused(self.row("probe_base", "r8", spec=self.spec("other.json", self.config2 | {"edges_index_sha256": other})),
                     "not the config's probe800000 set")
        (moved / "INDEX.json").write_text((moved / "INDEX.json").read_text() + " ")
        self.refused(self.row("probe_base", "r3", edges=moved), "not the config's probe800000 set")

    def test_each_step_takes_its_own_config_version_only(self):
        self.refused(self.row("data_base", "r4", spec=self.spec("one.json", self.config1)), "c1-config/2")
        for key, value in (("edges_index_sha256", {"data": "a" * 64}), ("edges_index_sha256", "a" * 64),
                           ("estimator_seed", 43), ("capacity", "100,8"), ("eavail_ratio_sha256", "a" * 64),
                           ("extra", 1)):
            with self.subTest(key=key, value=value):
                self.refused(self.row("data_base", "r5", spec=self.spec("bad.json", self.config2 | {key: value})), "refusing")
        out = self.d / "edges-other"
        rc, _, err = self.quiet(lambda: R.main(["prep-probe", "--config", self.spec2, *self.inputs, "--edges-out", str(out)], TE.LGB))
        self.assertEqual(rc, 5, err)
        self.assertFalse(out.exists())

    def test_existing_output_and_runner_options_refuse(self):
        (rc, _, err), _ = self.row("data_base")
        self.assertEqual(rc, 5, err)
        self.assertIn("exists", err)
        for extra in (["--iters=4"], ["--estimator-seed=43"], ["--pairs=-:3"]):
            (rc, _, _), out = self.row("data_base", "r6", extra=extra)
            self.assertEqual(rc, 2)
            self.assertFalse(out.exists())

    def test_another_lightgbm_refuses(self):
        spec = self.spec("lgb.json", self.config2 | {"lightgbm": "4.5.0"})
        self.refused(self.row("data_base", "r10", spec=spec), "refusing")

    def test_a_row_names_every_repository_file_it_loaded(self):
        code = self.product(self.done["probe_base"][1])[1]["g5"]["code_sha256"]
        self.assertLessEqual(g5_readout.CODE, code.keys())
        for name in ("nd-unfolding/xsec_nd.py", "nd-unfolding/s5n_pseudo.py"):
            self.assertEqual(code[name], sha256((ND.parent / name).read_bytes()).hexdigest())

    def test_the_parsed_arguments_are_checked_against_the_role(self):
        real = R.runner_args

        def other(role, *args):  # the runner gets one row's command line, the check another's values
            return real({"data_base": "data_jit1", "probe_base": "probe_seed43"}[role], *args)[0], real(role, *args)[1]
        for role, name in (("data_base", "pairs"), ("probe_base", "estimator_seed")):
            with self.subTest(role=role), um.patch.object(R, "runner_args", other):
                (rc, _, err), out = self.row(role, f"r7-{role}")
                self.assertIn(rc, (2, 5), err)
                self.assertIn(name, err)
                self.assertEqual(list(out.glob("*")), [])


    def test_what_the_runner_applied_is_checked_too(self):
        """Command line and check agree with each other, but on another row's jitter or permutation."""
        real = R.runner_args
        for role, other, text in (("data_base", "data_jit1", "applied jitter 1, not None"),
                                  ("probe_base", "probe_perm1", "applied permutation 1, not None")):
            with self.subTest(role=role), um.patch.object(R, "runner_args", lambda _, *args: real(other, *args)):
                self.refused(self.row(role, f"r11-{role}"), text)
        row = R.Row("data_base", {"threads": 1}, {})
        self.assertIsNone(row.problems(um.Mock(spec=["threads"], threads=1)))
        self.assertIn("threads", row.problems(um.Mock(spec=["threads"], threads=True)))

    def test_a_runner_that_does_nothing_refuses(self):
        with um.patch.object(R.Row, "call", lambda *args: 0):
            self.refused(self.row("data_base", "r12"), "writes one product; this one wrote 0")
        with um.patch.object(R.s5e_candidate, "main", lambda argv: 0):
            rc, _, err = self.quiet(lambda: R.main(["prep-probe", "--config", self.spec("config-1.json", self.config1),
                                                    *self.inputs, "--edges-out", str(self.d / "edges-none")], TE.LGB))
        self.assertEqual(rc, 5, err)
        self.assertIn("ended with 0 before its unfold", err)


class Permutation(unittest.TestCase):
    def test_the_masks_follow_the_reordered_rows(self):
        def numbered(start, n):
            return np.arange(start, start + n, dtype=float)[:, None] * np.ones(5)
        exp = {"MCgen": numbered(0, 6), "MCreco": numbered(10, 6), "pass_truth": np.array([1, 1, 1, 1, 1, 0], bool),
               "pass_reco": np.array([1, 0, 1, 1, 1, 1], bool), "w_truth": np.ones(6), "w_reco": np.ones(6)}
        feat = np.concatenate([numbered(20, 8), numbered(40, 5)])  # observed rows, then template rows
        masks = {"ref": np.arange(13) >= 8, "clf1": np.arange(4 + 13) < 4}
        for seed in (1, 2):
            mats, got, moved = R.permuted_roles(exp, {"ref": (feat, None)}, masks, seed)
            for role, simulated in (("ref", range(40, 45)), ("clf1", (10, 12, 13, 14))):
                rows = mats[role][0]
                self.assertEqual(sorted(rows[got[role]][:, 0]), list(simulated), (seed, role))
            self.assertEqual(sorted(mats["reg"][0][:, 0]), [0, 2, 3, 4])
            self.assertEqual(sorted(mats["reg"][1][:, 0]), [1])
            self.assertFalse(np.array_equal(mats["ref"][0], feat))
            self.assertIs(moved, True)
        with um.patch.object(R.s5c_unfold, "permute", lambda rows, seed: rows):
            self.assertIs(R.permuted_roles(exp, {"ref": (feat, None)}, masks, 1)[2], False)
        for still in ("MCgen", "MCreco", "measured"):  # one of the three stays in place
            def permute(rows, seed, real=R.s5c_unfold.permute):
                return real(rows, seed) | {still: rows[still]}
            with self.subTest(still=still), um.patch.object(R.s5c_unfold, "permute", permute):
                self.assertIs(R.permuted_roles(exp, {"ref": (feat, None)}, masks, 1)[2], False)
        same, rng = um.Mock(permutation=lambda n: np.arange(n)), np.random.default_rng
        with um.patch.object(R.np.random, "default_rng", lambda seed: same if seed == 1 else rng(seed)):
            self.assertIs(R.permuted_roles(exp, {"ref": (feat, None)}, masks, 1)[2], False)


class Outcome(unittest.TestCase):
    @staticmethod
    def meta(role, bad=None, missing=()):
        seed = R.ROLES[role][2]
        params = [{"random_state": seed} for _ in range(3)]
        return {"pilot_fb": {"gates_pass": {g: g != bad for g in ("J", "G2", "G3", "identity")}},
                "pfb_s": {"z": {"pass": bad != "z", "missing_roles": list(missing)}},
                "estimator_params": [params], "refinement": {"classifier_params": {"random_state": seed + 3}}}

    def test_every_failed_gate_has_its_word(self):
        for role in R.ROLES:
            jitter, permuted = R.ROLES[role][1], R.ROLES[role][3]
            order = True if permuted else None
            for bad, want in ((None, "HOLDS"), ("J", "JITTER NOT APPLIED" if jitter else "INVALID"),
                              ("G2", "PREMISE FAILED"), ("G3", "PREMISE FAILED"), ("identity", "PREMISE FAILED"),
                              ("z", "PREMISE FAILED")):
                with self.subTest(role=role, bad=bad):
                    self.assertEqual(R.outcome(self.meta(role, bad), role, order)[0], want)
            self.assertEqual(R.outcome(self.meta(role, missing=["ref"]), role, order)[0], "INVALID")
            if permuted:
                for reordered in (False, None):
                    self.assertEqual(R.outcome(self.meta(role), role, reordered)[0], "INVALID")
            absent = self.meta(role)
            del absent["pilot_fb"]["gates_pass"]["G2"]
            self.assertEqual(R.outcome(absent, role, order)[0], "INVALID")

    def test_a_seed_that_did_not_reach_every_estimator_is_invalid(self):
        for which in range(4):
            meta = self.meta("probe_seed43")
            if which < 3:
                meta["estimator_params"][0][which]["random_state"] = 42
            else:
                meta["refinement"]["classifier_params"]["random_state"] = 43
            with self.subTest(which=which):
                self.assertEqual(R.outcome(meta, "probe_seed43")[0], "INVALID")
        meta = self.meta("probe_seed43")
        meta["estimator_params"][0].pop()
        self.assertEqual(R.outcome(meta, "probe_seed43")[0], "INVALID")


if __name__ == "__main__":
    unittest.main()
