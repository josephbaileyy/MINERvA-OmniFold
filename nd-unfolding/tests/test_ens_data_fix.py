"""ens_data_fix: ensemble_data, byte-identical, at a KNOWN_ISSUES 113 fixed producer through six recorded runtime swaps
(the director's rulings, 2026-12-12). The end-to-end tests run ensemble_data.main on test_ensemble_data's synthetic
world, with a stand-in of the fix's s5c_unfold API (COMP_KEY, completeness_weights, completeness_forwarding) where
this tree has none."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_T = Path(__file__).resolve().parent
_ND = _T.parent
for _p in (_ND / "ensemble" / "fixval", _ND / "ensemble", _ND, _T):
    sys.path.insert(0, str(_p))
import ens_data_fix as edf  # noqa: E402
import ensemble_data as ed  # noqa: E402
import fixval_core as fv  # noqa: E402
import test_ensemble_data as ted  # noqa: E402

s5c_unfold, s5e_trace, s5p_numerics, xsec_nd = ted.s5c_unfold, ted.s5e_trace, ted.s5p_numerics, ted.xsec_nd
import s5n_pseudo  # noqa: E402

KEY = "w_truth_comp"
EVENTS = []          # the stand-in completeness_forwarding's entries and exits
FIXED = hasattr(s5c_unfold, "completeness_forwarding")
H = lambda s: hashlib.sha256(s.encode()).hexdigest()      # noqa: E731


@contextlib.contextmanager
def fix_api():
    """The fix's s5c_unfold API on this tree's module (the real one where the fix is in the tree)."""
    if FIXED:
        yield
        return

    @contextlib.contextmanager
    def completeness_forwarding():
        original = s5e_trace.unf_inputs
        s5e_trace.unf_inputs = lambda exp, *a: dict(original(exp, *a), **({KEY: exp[KEY]} if KEY in exp else {}))
        EVENTS.append("enter")
        try:
            yield
        finally:
            s5e_trace.unf_inputs = original
            EVENTS.append("exit")

    with mock.patch.object(s5c_unfold, "COMP_KEY", KEY, create=True), \
            mock.patch.object(s5c_unfold, "completeness_weights", lambda d: d[KEY] if KEY in d else d["w_truth"],
                              create=True), \
            mock.patch.object(s5c_unfold, "completeness_forwarding", completeness_forwarding, create=True):
        yield


@contextlib.contextmanager
def installed(names, sw):
    try:
        for n in names:
            setattr(ed, n, getattr(sw, n))
        yield
    finally:
        sw.restore()


def swapper(kind=fv.MODE, fix=None, **a):
    return edf.Swapper(kind, fix or {"files": {}}, types.SimpleNamespace(**a))


class Frozen(unittest.TestCase):
    def test_the_pinned_file_and_its_own_functions(self):
        got = edf.check_frozen()
        self.assertEqual(set(got), set(edf.TARGETS))
        self.assertEqual(hashlib.sha256(Path(ed.__file__).read_bytes()).hexdigest(), edf.ED_SHA256)

    def test_other_bytes_refuse(self):
        with mock.patch.object(edf, "ED_SHA256", "0" * 64), self.assertRaisesRegex(ed.common.Refused, "not the pinned"):
            edf.check_frozen()

    def test_a_target_already_replaced_refuses(self):
        for name in edf.TARGETS:
            with self.subTest(name), mock.patch.object(ed, name, lambda *a, **k: None), \
                    self.assertRaisesRegex(ed.common.Refused, f"ensemble_data.{name} is not the pinned"):
                edf.check_frozen()
        with mock.patch.dict(edf.TARGETS, {"row_operands": 1}), \
                self.assertRaisesRegex(ed.common.Refused, "row_operands is not"):
            edf.check_frozen()


class Gating(unittest.TestCase):
    """The director's (a): code_pins and check_binding are swapped only under --fix-validation, validation_code only
    for a reference-free member; restore puts every original back."""

    def test_each_mode_installs_its_own_swaps_only(self):
        originals = {n: getattr(ed, n) for n in edf.TARGETS}
        for kind, want in (("fix-validation", {"row_operands", "capture_unfold", "wrapper_code_digests", "code_pins",
                                               "check_binding"}),
                           ("reference-free", {"row_operands", "capture_unfold", "wrapper_code_digests",
                                               "validation_code"})):
            with self.subTest(kind):
                sw = swapper(kind)
                sw.install()
                try:
                    swapped = {n for n in edf.TARGETS if getattr(ed, n) is not originals[n]}
                    self.assertEqual(swapped, want)
                finally:
                    sw.restore()
                self.assertEqual({n for n in edf.TARGETS if getattr(ed, n) is not originals[n]}, set())


def operands_world(n=40, seed=3, key=False):
    g = np.random.default_rng(seed)
    edges = [np.array([0., 1., 2.]), np.array([0., 1., 2.])]
    mc = g.uniform(0, 2, (n, 2))
    mask = g.random(n) < .7
    m = int(mask.sum())
    table = {"entry": np.flatnonzero(mask), "fine_index": np.asarray(s5e_trace.flat_index(mc[mask], edges)),
             "reco_partner": mask[mask], **{c: mc[mask][:, i] for i, c in enumerate(ed.evw.TRUTH_COLS[:2])}}
    inputs = {"pass_truth": mask, "pass_reco": mask.copy(), "MCgen": mc, "w_truth": g.uniform(.5, 2, n),
              "edges": edges}
    if key:
        inputs[KEY] = g.uniform(.5, 2, n)
    return inputs, g.uniform(.5, 1.5, m), table, mask, edges


class RowOperands(unittest.TestCase):
    def run_both(self, key):
        inputs, pushes, table, mask, edges = operands_world(key=key)
        cols = ed.evw.TRUTH_COLS[:2]
        with mock.patch.object(ed.evw, "TRUTH_COLS", cols), fix_api():
            orig = ed.row_operands(inputs, pushes, table, mask, edges, None, s5e_trace.flat_index)
            got = swapper().row_operands(inputs, pushes, table, mask, edges, None, s5e_trace.flat_index)
        return inputs, mask, orig, got

    def test_without_comp_key_the_original_result_bit_for_bit(self):
        """The director's Test 1."""
        _, _, orig, got = self.run_both(False)
        self.assertEqual(len(orig), len(got))
        for a, b in zip(orig, got):
            self.assertEqual((a.dtype, a.shape, a.tobytes()), (b.dtype, b.shape, b.tobytes()))

    def test_with_comp_key_the_prior_is_the_completeness_weights(self):
        inputs, mask, orig, got = self.run_both(True)
        np.testing.assert_array_equal(got[2], inputs[KEY][mask])
        np.testing.assert_array_equal(orig[2], inputs["w_truth"][mask])
        self.assertFalse(np.array_equal(got[2], orig[2]))
        for k in (0, 1, 3):                                       # coords, sample, and pushes * w_truth: unchanged
            self.assertEqual(got[k].tobytes(), orig[k].tobytes())


class FixedWorld(ted.World):
    """test_ensemble_data's synthetic attempt, with the captured unfold input a FIXED replica: w_truth resampled, the
    central weights under COMP_KEY, and the product's xs the extraction with the central completeness."""

    def fixed_attempt(self, out, swaps=()):
        # C-FRESH compares the product's mtime with time.time_ns() at the run's start; the kernel stamps files from a
        # coarser clock, so a stand-in writer that finishes inside one tick can look older than the start (seen on the
        # hub VM). These tests are not about C-FRESH: the run's start is read 50 ms early.
        clock = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("_")})
        clock.time_ns = lambda: time.time_ns() - 50_000_000
        with mock.patch.object(ed, "time", clock):
            return self._fixed_attempt(out, swaps)

    def _fixed_attempt(self, out, swaps=()):
        real = ed.evw.driver_maps
        calls = []
        central = np.array([2.0, 0., 1.5])

        def first_central(inputs, w_unfolded, w_prior, samp, extract):
            calls.append(1)
            if len(calls) == 1:                         # the world's product: the extraction with the central comp
                return real(inputs, w_unfolded, central[np.asarray(inputs["pass_truth"], bool)], samp, extract)
            return real(inputs, w_unfolded, w_prior, samp, extract)

        with mock.patch.object(ed.evw, "driver_maps", first_central), contextlib.redirect_stdout(io.StringIO()):
            self.synthetic_attempt(self.root / "build", "float64")      # builds the world; its own attempt is unused
        self.world.inputs = dict(self.world.inputs, **{KEY: central})
        cli = self.cli(out)
        cli[cli.index("--expect-reference-sha256") + 1] = ed.common.sha256_file(self.root / "reference.npz")
        roster = self.root / "roster.tsv"
        cli.extend(["--roster", str(roster), "--expect-roster-sha256", ed.common.sha256_file(roster)])
        sw = swapper("reference-free")
        del EVENTS[:]
        with fix_api(), installed(swaps, sw), contextlib.redirect_stdout(io.StringIO()):
            return self.run_world(cli, "float64"), sw


class RedGreen(FixedWorld, unittest.TestCase):
    """The director's Test 3: on a COMP_KEY member C-GRID, C-SELF and C-FLOW pass through the module's swaps, and plain
    ensemble_data refuses it at C-GRID (loud, not silent)."""

    def test_plain_ensemble_data_refuses_a_fixed_member_at_c_grid(self):
        out = self.root / "plain"
        rc, _ = self.fixed_attempt(out)
        run = json.loads((out / "run.json").read_text())
        self.assertEqual((rc, run["verdict"]), (ed.RC_FAIL, "FAIL"))
        self.assertIn("C-GRID: driver maps do not reproduce the captured extraction", run["validation_error"])
        self.assertFalse((out / "product" / "ensemble-columns").exists())

    def test_through_the_swaps_the_column_controls_pass(self):
        out = self.root / "fixed"
        rc, sw = self.fixed_attempt(out, ("row_operands", "capture_unfold", "wrapper_code_digests"))
        run = json.loads((out / "run.json").read_text())
        self.assertEqual((rc, run["verdict"]), (0, "PASS"), run.get("validation_error"))
        for c in ("C-GRID", "C-SELF", "C-FLOW", "C-KEY", "C-F"):
            self.assertTrue(run["controls"][c]["pass"], c)
        self.assertEqual(run["wrapper_code_sha256"],
                         {**{n: ed.common.sha256_file(Path(ed.__file__).parent / n)
                             for n in ("ensemble_data.py", "ensemble_common.py")},
                          **{f"fixval/{k}": v for k, v in fv.fixval_code_digests().items()}})
        self.assertIn("fixval/ens_data_fix.py", run["wrapper_code_sha256"])
        self.assertIs(sw.capture[0], self.world.inputs)


class Forwarding(FixedWorld, unittest.TestCase):
    def test_the_writer_runs_inside_the_fix_swap(self):
        trace_before = s5e_trace.unf_inputs
        rc, sw = self.fixed_attempt(self.root / "fw", ("row_operands", "capture_unfold"))
        self.assertEqual(rc, 0)
        self.assertIs(s5e_trace.unf_inputs, trace_before)
        if not FIXED:
            self.assertEqual(EVENTS, ["enter", "exit"])
        self.root = Path(tempfile.mkdtemp(dir=self.root))
        rc, _ = self.fixed_attempt(self.root / "fw2", ("row_operands",))
        if not FIXED:
            self.assertEqual(EVENTS, [])

    def test_a_producer_without_the_fix_refuses(self):
        sw = swapper("reference-free")
        drv = types.SimpleNamespace()
        with mock.patch.dict(sys.modules, {"s5e_trace": s5e_trace}), \
                self.assertRaisesRegex(ed.common.Refused, "has no completeness_forwarding"):
            sw.capture_unfold(None, drv, [])
        self.assertIsNone(sw.capture)


REQUIRED = ("s5p_numerics.py", "s5c_unfold.py", "s5e_trace.py", "omnifold_nn_core.py", "xsec_nd.py",
            "unfold_2d_omnifold_unbinned.py", "s5n_pseudo.py")
V1 = {n: f"{n} v1\n" for n in REQUIRED}
FIXED_SRC = dict(V1, **{"s5c_unfold.py": "s5c fixed\n", "s5n_pseudo.py": "s5n fixed\n"})
DECLARED = {"s5c_unfold.py": H("s5c fixed\n"), "s5n_pseudo.py": H("s5n fixed\n"), "fd_xcov.py": H("fd fixed\n")}


def rel(name):
    return f"2d-unfolding/{name}" if name == "unfold_2d_omnifold_unbinned.py" else f"nd-unfolding/{name}"


def git_deploy(root: Path, src: dict) -> Path:
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for name, text in {**src, "fd_xcov.py": "fd fixed\n"}.items():
        f = root / rel(name)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        subprocess.run(["git", "-C", str(root), "add", rel(name)], check=True)
    return root


def fixrec(files=None):
    return {"path": "/f.json", "sha256": "f" * 64, "pr": 2116, "head": "c" * 40, "files": dict(files or DECLARED)}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)


class CodePins(Base):
    """Swap 4 (the director's (b)): the declared files exactly, at their declared digests, one real delta, every
    undeclared recorded file equal to the reference."""

    def setup(self, deploy_src=FIXED_SRC, files=None):
        self.repo = git_deploy(self.root / "deploy", deploy_src)
        self.ref = self.root / "reference.npz"
        self.meta = {"code_sha256": {n: H(t) for n, t in V1.items()}}
        np.savez(self.ref, xsec_flat=np.ones(2), shape=np.array([2]), meta=np.array(json.dumps(self.meta)))
        return swapper(fv.MODE, fixrec(files), reference=self.ref)

    def test_the_pins_are_the_m_prime_set(self):
        sw = self.setup()
        pins = sw.code_pins(self.meta, self.repo, "s5p_numerics")
        got = {p.name: d for p, d in pins.items()}
        self.assertEqual(got["s5c_unfold.py"], DECLARED["s5c_unfold.py"])
        self.assertEqual(got["s5e_trace.py"], H(V1["s5e_trace.py"]))
        self.assertEqual(got, {p.name: d for p, d in sw.orig["code_pins"](
            {"code_sha256": dict(self.meta["code_sha256"], **{k: DECLARED[k] for k in ("s5c_unfold.py",
                                                                                        "s5n_pseudo.py")})},
            self.repo, "s5p_numerics").items()})
        self.assertEqual(sw.guard["rows"][0]["declared_unrecorded"], ["fd_xcov.py"])

    def test_refusals(self):
        cases = {
            "outside the fix's declared list": dict(files={k: v for k, v in DECLARED.items() if k != "s5n_pseudo.py"}),
            "not the fix's declared": dict(files=dict(DECLARED, **{"s5c_unfold.py": H("other\n")})),
            "this is a reproduction": dict(deploy_src=V1, files={"fd_xcov.py": DECLARED["fd_xcov.py"],
                                                                 "s5c_unfold.py": H(V1["s5c_unfold.py"])}),
        }
        for needle, kw in cases.items():
            with self.subTest(needle):
                self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
                sw = self.setup(**kw)
                with self.assertRaisesRegex(ed.common.Refused, needle):
                    sw.code_pins(self.meta, self.repo, "s5p_numerics")
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
        sw = self.setup()
        other = {"code_sha256": dict(self.meta["code_sha256"], **{"s5e_trace.py": H("x")})}
        with self.assertRaisesRegex(ed.common.Refused, "not the reference ensemble_data read"):
            sw.code_pins(other, self.repo, "s5p_numerics")


def member_world():
    import test_ens_ll5d_fix as tl
    return tl.world()


def central_only_rows(d):
    """d with the MCgen of every passing row the replica resampled away (w_truth == 0) and the central keeps
    (COMP_KEY > 0) moved off the grid: the central's completeness c changes, the replica's c_b (those rows weigh 0)
    does not, and COMP_KEY stays the unresampled w_truth."""
    w_b, w_c = np.asarray(d["w_truth"], float), np.asarray(d[KEY], float)
    rows = np.asarray(d["pass_truth"], bool) & (w_b == 0) & (w_c > 0)
    assert rows.any(), "the fixture has no passing row the replica resampled away"
    gen = np.array(d["MCgen"], float, copy=True)
    gen[rows] = [float(np.max(e)) + 1.0 for e in d["edges"]]
    d["MCgen"] = gen


def key_only_rows(d):
    """d with COMP_KEY moved on the rows the mask drops: c (which weighs passing rows only) and c_b are unchanged, and
    COMP_KEY is no longer the unresampled w_truth (edf-r5 survivor EDF-5-key-resampled-ok)."""
    mask = np.asarray(d["pass_truth"], bool)
    assert (~mask).any(), "the fixture has no row the mask drops"
    key = np.array(d[KEY], float, copy=True)
    key[~mask] += 1.0
    d[KEY] = key


def mask_only_rows(d):
    """d with one dropped row marked passing and its MCgen moved off the grid: c and c_b are unchanged (the row lands
    in no bin), and the mask is no longer the member's own (edf-r5 survivor EDF-5-mask-unchecked)."""
    mask = np.array(d["pass_truth"], bool, copy=True)
    row = int(np.flatnonzero(~mask)[0])
    mask[row] = True
    gen = np.array(d["MCgen"], float, copy=True)
    gen[row] = [float(np.max(e)) + 1.0 for e in d["edges"]]
    d["pass_truth"], d["MCgen"] = mask, gen


class MemberC(Base):
    """Swap 5's completeness (the director's (d)): c and c_b from the captured unfold input, and again on CPU from the
    member's own MC (load_inputs, jittered at j; the MC stream at b); they must agree exactly."""
    B, J = 3, 103

    def setup(self, pairs=None, d_edit=None):
        inputs, bkg = member_world()
        bz = self.root / "bkg.npz"
        np.savez(bz, **bkg)
        argv = self.root / "argv.json"
        argv.write_text(json.dumps(["--npz", str(self.root / "in.npz"), "--bkg", str(bz), "--expect-npz-sha256",
                                    "1" * 64, "--expect-bkg-sha256", "2" * 64, "--construction", "data",
                                    f"--pairs={pairs or f'{self.B}:{self.J}'}", "--tag", "data", "--out", "/o"]))
        ji, _ = s5p_numerics.jittered(inputs, bkg, self.J)
        w = np.asarray(ji["w_truth"], float)
        pm = np.random.default_rng(self.B + 10_000_000).poisson(1.0, w.shape[0]).astype(float)
        d = {"MCgen": ji["MCgen"], "pass_truth": ji["pass_truth"], "w_truth": w * pm, KEY: w,
             "denom_nd": ji["denom_nd"], "edges": ji["edges"]}
        if d_edit:
            d_edit(d)
        mods = {"s5c_unfold": types.SimpleNamespace(COMP_KEY=KEY, load_inputs=lambda p: inputs),
                "s5p_numerics": types.SimpleNamespace(parse_pairs=s5p_numerics.parse_pairs,
                                                      jittered=s5p_numerics.jittered),
                "s5n_pseudo": s5n_pseudo}
        return swapper(fv.MODE, fixrec(), argv_json=argv, reference=self.root / "S1seed_b3_j103.npz"), d, mods

    def test_the_captured_completeness_is_the_cpu_one(self):
        sw, d, mods = self.setup()
        with mock.patch.dict(sys.modules, mods):
            c, c_b, check = sw.member_c(d)
        self.assertTrue(check["pass"])
        self.assertEqual((check["b"], check["j"]), (self.B, self.J))
        self.assertFalse(np.array_equal(c, c_b))

    def test_refusals(self):
        cases = {
            "not the CPU recomputation": [dict(d_edit=lambda d: d.update(**{KEY: d[KEY] * (1 + 1e-15)})),
                                          dict(d_edit=lambda d: d.update(w_truth=d["w_truth"] * 0 + d[KEY])),
                                          dict(d_edit=lambda d: d.update(pass_truth=~np.asarray(d["pass_truth"])))],
            "has no w_truth_comp": [dict(d_edit=lambda d: d.pop(KEY))],
            # c alone disagrees: rows only the central weighs moved off the grid
            "not the CPU recomputation ": [dict(d_edit=central_only_rows)],
            # c and c_b agree; one input alone is not the member's
            "not the CPU recomputation  ": [dict(d_edit=key_only_rows)],
            "not the CPU recomputation   ": [dict(d_edit=mask_only_rows)],
            "no bootstrap seed": [dict(pairs=f"-:{self.J}")],
        }
        for needle, kws in cases.items():
            for kw in kws:
                with self.subTest(needle):
                    sw, d, mods = self.setup(**kw)
                    with mock.patch.dict(sys.modules, mods), \
                            self.assertRaisesRegex(ed.common.Refused, needle.strip()) as cm:
                        sw.member_c(d)
                    flags = {1: dict(comp_key_is_unresampled_w_truth=True, mask_equal=True, c_equal=False,
                                     c_b_equal=True),
                             2: dict(comp_key_is_unresampled_w_truth=False, mask_equal=True, c_equal=True,
                                     c_b_equal=True),
                             3: dict(comp_key_is_unresampled_w_truth=True, mask_equal=False, c_equal=True,
                                     c_b_equal=True)}.get(len(needle) - len(needle.rstrip()), {})
                    for k, v in flags.items():          # which single check disagrees
                        self.assertIn(f"'{k}': {v}", str(cm.exception))


class CheckBinding(MemberC):
    def binding(self, fixed=True, captured=None, failing_check=False, **kw):
        sw, d, mods = self.setup()
        sw.capture, sw.guard = (d, None, None), {"pass": True, "rows": []}
        with mock.patch.dict(sys.modules, mods):
            c, c_b, _ = sw.member_c(d)
        if failing_check:                       # a completeness check that fails without raising
            sw.member_c = lambda d_: (c, c_b, {"pass": False})
        unf = np.where(c_b > 0, np.random.default_rng(2).exponential(30, c.size), 0.0)
        xs_ref = np.divide(unf, c_b, out=np.zeros_like(unf), where=c_b > 0)
        xs_new = np.divide(unf, c, out=np.zeros_like(unf), where=c > 0) if fixed else xs_ref.copy()
        ref_code = {n: H(t) for n, t in V1.items()}
        new_code = dict(ref_code, **{k: DECLARED[k] for k in ("s5c_unfold.py", "s5n_pseudo.py")})
        saved = {"xsec_flat": xs_ref, "shape": np.array([xs_ref.size]),
                 "meta": np.array(json.dumps({"code_sha256": ref_code, "slurm_job": "1"}))}
        remade = {"xsec_flat": xs_new, "shape": np.array([xs_new.size]),
                  "meta": np.array(json.dumps({"code_sha256": new_code, "slurm_job": "2"}))}
        args = dict(dict(writer="s5p_numerics", relocation={}, lateral=False), **kw)
        with mock.patch.dict(sys.modules, mods), contextlib.redirect_stdout(io.StringIO()):
            return sw.check_binding(args["writer"], remade, saved, xs_new if captured is None else captured,
                                    args["relocation"], args["lateral"])

    def test_a_fixed_member_binds_to_its_v1_reference(self):
        r = self.binding()
        self.assertTrue(r["pass"], json.dumps(r["row"], default=str)[:500])
        self.assertEqual(r["kind"], fv.MODE)
        self.assertTrue(r["completeness_check"]["pass"])
        self.assertTrue(r["row"]["power"]["pass"])
        self.assertEqual(r["row"]["product"], "S1seed_b3_j103.npz")

    def test_an_unfixed_member_or_another_capture_fails(self):
        self.assertFalse(self.binding(fixed=False)["pass"])
        self.assertFalse(self.binding(captured=np.zeros(12))["pass"])
        # the binding's pass needs the completeness check's own, not only member_c's raise (edf-r5/r6 survivor
        # EDF-5-cpu-not-required)
        r = self.binding(failing_check=True)
        self.assertTrue(r["row"]["pass"] and r["captured_equals_remade"])
        self.assertFalse(r["pass"])

    def test_refusals(self):
        for kw in (dict(writer="s5p_universe"), dict(relocation={"bank": {"a": "b"}}), dict(lateral=True)):
            with self.subTest(kw), self.assertRaisesRegex(ed.common.Refused, "only s5p_numerics bootstrap members"):
                self.binding(**kw)


class ValidationCode(Base):
    """Swap 6 (the director's (c)): a fix validation of THIS fix, and the code set it executed EQUAL to the M' set
    computed from committed records (the v1 reference's digests with the declared files), never "whatever ran"."""

    def val(self, executed=None, **edit):
        ref = {n: H(t) for n, t in V1.items()}
        self.sw = swapper("reference-free", fixrec(), producer_repo=self.root)
        mprime = {k: DECLARED.get(k, v) for k, v in ref.items()}
        code = executed if executed is not None else mprime
        pins = self.sw.orig["code_pins"]({"code_sha256": code}, self.root, "s5p_numerics")
        v = {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics",
             "wrapper_code_sha256": self.sw.wrapper_code_digests(),
             "controls": {"C-BIND": {"pass": True, "kind": fv.MODE,
                                     "fix": {k: fixrec()[k] for k in ("path", "sha256", "pr", "head", "files")}}},
             "reference_code_sha256": ref, "code": {str(p): d for p, d in pins.items()}}
        for k, f in edit.items():
            f(v)
        return v, mprime

    def call(self, v):
        with installed(("wrapper_code_digests", "validation_code"), self.sw):
            return ed.validation_code(v, "s5p_numerics")

    def test_the_m_prime_set_is_returned(self):
        v, mprime = self.val()
        self.assertEqual(self.call(v), mprime)

    def test_refusals(self):
        ref = {n: H(t) for n, t in V1.items()}
        cases = {
            "executed is not the M' set": [dict(executed=ref),                                 # the v1 code ran
                                           dict(executed=dict(ref, **{"s5c_unfold.py": H("anything\n"),
                                                                     "s5n_pseudo.py": DECLARED["s5n_pseudo.py"]}))],
            "not a fix validation of this fix": [
                dict(kind=lambda v: v["controls"]["C-BIND"].pop("kind")),
                dict(fix=lambda v: v["controls"]["C-BIND"]["fix"].update(sha256="0" * 64)),
                dict(files=lambda v: v["controls"]["C-BIND"]["fix"].update(files={"s5c_unfold.py": "1" * 64}))],
            "wrapper sha256": [dict(w=lambda v: v.update(wrapper_code_sha256=edf.check_frozen()[
                "wrapper_code_digests"]()))],
        }
        for needle, kws in cases.items():
            for kw in kws:
                with self.subTest(needle):
                    executed = kw.pop("executed", None)
                    v, _ = self.val(executed, **kw)
                    with self.assertRaisesRegex(Exception, needle.replace("executed is", "executed is")
                                                if needle != "executed is not the M' set" else
                                                "the code set the validation executed is not the M' set"):
                        self.call(v)


class Main(Base):
    def argv(self, kind="--fix-validation", out=None, extra=()):
        fp = self.root / "fix.json"
        fp.write_text(json.dumps({"schema": fv.SCHEMA_FIX_FILES, "pr": 2116, "head": "c" * 40, "files": DECLARED}))
        rest = ["--writer", "s5p_numerics", "--argv-json", str(self.root / "argv.json"), "--table",
                str(self.root / "t.npz"), "--out", str(out or self.root / "out"), "--out-root", str(self.root)]
        if kind == "--fix-validation":
            rest += ["--reference", str(self.root / "r.npz"), "--expect-reference-sha256", "a" * 64,
                     "--roster", str(self.root / "ro.tsv"), "--expect-roster-sha256", "b" * 64]
        else:
            rest += ["--reference-free", "--definition", "139", "--input-manifest", str(self.root / "m.json"),
                     "--expect-input-manifest-sha256", "c" * 64, "--validation", str(self.root / "v.done"),
                     "--expect-validation-sha256", "d" * 64, "--roster", str(self.root / "ro.tsv"),
                     "--expect-roster-sha256", "b" * 64, "--producer-repo", str(self.root)]
        return [kind, "--fix-files", str(fp), "--expect-fix-files-sha256", ed.common.sha256_file(fp), *extra,
                "--", *rest]

    def run_main(self, argv):
        seen = []
        originals = {n: getattr(ed, n) for n in edf.TARGETS}

        def fake_main(rest):
            seen.append({n for n in edf.TARGETS if getattr(ed, n) is not originals[n]})
            return 0
        with mock.patch.object(ed, "main", fake_main), contextlib.redirect_stdout(io.StringIO()) as buf, \
                contextlib.redirect_stderr(io.StringIO()):
            rc = edf.main(argv)
        self.assertEqual({n for n in edf.TARGETS if getattr(ed, n) is not originals[n]}, set())
        return rc, seen, buf.getvalue()

    def test_each_mode_runs_ensemble_data_with_its_swaps(self):
        for kind, n in (("--fix-validation", 5), ("--reference-free", 4)):
            with self.subTest(kind):
                rc, seen, _ = self.run_main(self.argv(kind))
                self.assertEqual((rc, [len(x) for x in seen]), (0, [n]))
                self.assertEqual(seen[0] >= {"code_pins", "check_binding"}, kind == "--fix-validation")

    def test_a_reused_destination_refuses_before_ensemble_data(self):
        out = self.root / "reused"
        out.mkdir()
        (out / "data_b3_j103.npz").write_bytes(b"a pre-fix product")
        rc, seen, text = self.run_main(self.argv(out=out))
        self.assertEqual((rc, seen), (edf.RC_STOP, []))
        self.assertIn("already exists", text)

    def test_refusals(self):
        argv = self.argv()
        cases = {
            "only s5p_numerics": argv[:argv.index("--writer") + 1] + ["s5p_universe"] + argv[argv.index("--writer") + 2:],
            "needs ensemble_data's reproduction": ["--fix-validation"] + self.argv("--reference-free")[1:],
            "needs ensemble_data's --reference-free": ["--reference-free"] + argv[1:],
            "not the pinned bytes": [x if x != argv[4] else "0" * 64 for x in argv],
        }
        for needle, a in cases.items():
            with self.subTest(needle):
                rc, seen, text = self.run_main(a)
                self.assertEqual((rc, seen), (edf.RC_STOP, []), text)
                self.assertIn(needle, text)
        for bad in (argv[argv.index("--"):], ["--fix-validation", "--reference-free", *argv[1:]],
                    [x for x in argv if x != "--"], argv[:1] + argv[3:]):
            with self.subTest(bad=bad[:3]):
                rc, seen, _ = self.run_main(bad)
                self.assertEqual((rc, seen), (2, []))


if __name__ == "__main__":
    unittest.main()
