#!/usr/bin/env python3
"""The KNOWN_ISSUES 113 fix-validation mode (ensemble/fixval/): fixval_core and ens_ll5d_fix.

The producer's own ``s5n_pseudo.bootstrap_replica`` and ``s5p_numerics.jittered`` are imported from this checkout
(cheap, numpy only). The products the checks compare are built here the way the extraction builds them, with an
independent per-row implementation of the completeness, never with fixval_core's functions.
Run: python3 -B test_ens_ll5d_fix.py (its own process: other suites leave producer modules loaded)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_T = Path(__file__).resolve().parent
_ND = _T.parent
sys.path.insert(0, str(_T))
sys.path.insert(0, str(_ND / "ensemble" / "fixval"))
sys.path.insert(0, str(_ND / "ensemble"))
sys.path.insert(0, str(_ND))
import ens_capture as cap  # noqa: E402
import ens_identity  # noqa: E402
import ens_ll5d_b as eb  # noqa: E402
import ens_ll5d_fix as lf  # noqa: E402
import ensemble_common as ec  # noqa: E402
import fixval_core as fv  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402

KLASS = "LL5D toys"
H = lambda s: hashlib.sha256(s.encode()).hexdigest()      # noqa: E731
OLD = {"ll5d_b.py": "ll5d_b v1\n", "s5n_pseudo.py": "s5n v1\n", "s5c_unfold.py": "s5c v1\n", "fd_1b_mc.py": "mc\n"}
NEW = dict(OLD, **{"s5n_pseudo.py": "s5n fixed\n", "s5c_unfold.py": "s5c fixed\n"})
REF_CODE = {k: H(v) for k, v in OLD.items()}
DECLARED = {"s5n_pseudo.py": H(NEW["s5n_pseudo.py"]), "s5c_unfold.py": H(NEW["s5c_unfold.py"]),
            "s5e_trace.py": H("s5e fixed\n")}
PINS_OLD, PINS_NEW = "a" * 64, "b" * 64
#: the toy member's seed, from its product name only (test_ll5d's Seeds census allows LL5D's seed range inside a product
#: name, never as a bare token)
TOY_NAME = "ll5d_ar23_toy_all_4761060.npz"
TOY_ITEM = TOY_NAME[len("ll5d_ar23_toy_"):-len(".npz")]
TOY_B = int(TOY_ITEM.split("_")[1])


def git_repo(root: Path, files: dict) -> Path:
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
        subprocess.run(["git", "-C", str(root), "add", rel], check=True)
    return root


def fix_doc(files=None, **kw) -> dict:
    return {"schema": fv.SCHEMA_FIX_FILES, "pr": 2111, "head": "c" * 40, "files": dict(files or DECLARED), **kw}


def write_json(path: Path, obj) -> str:
    path.write_bytes(json.dumps(obj).encode())
    return ec.sha256_file(path)


# --------------------------------------------------------------------------------- a world and its products

EDGES = [np.array([0.0, 1.0, 2.3, 3.0]), np.array([0.0, 0.5, 1.1, 2.0, 4.0])]   # 2.3 and 1.1: not float32 values
NCELL = 3 * 4


def world(n=3000, seed=11) -> tuple[dict, dict]:
    """Inputs with the keys the producer's functions read: coordinates in and out of the grid, a few rows exactly ON a
    grid edge (jitter leaves those), a truth mask, weights, a denominator with an empty cell."""
    g = np.random.default_rng(seed)
    mcgen = np.column_stack([g.uniform(-0.2, 3.2, n), g.uniform(-0.2, 4.2, n)])
    mcgen[:40, 0] = 1.0                                   # on an edge: jitter leaves it
    mcgen[40:80, 1] = 1.1 - 1e-12                         # float32(1.1) > 1.1: the jitter's cast moves these up a cell
    pt = g.random(n) < 0.8
    w = g.uniform(0.2, 2.0, n)
    dn = g.uniform(800.0, 1200.0, (3, 4))
    dn[2, 3] = 0.0                                        # c == 0 there however many rows fall in it
    inputs = {"MCgen": mcgen, "MCreco": mcgen + 0.01, "measured": g.uniform(0, 3, (500, 2)), "pass_truth": pt,
              "pass_reco": g.random(n) < 0.7, "w_truth": w, "w_reco": w.copy(), "denom_nd": dn, "edges": EDGES,
              "flux": np.ones(3), "data_pot": 1.0, "n_nucleons": 1.0}
    bkg = {"bkg_reco": g.uniform(0, 3, (200, 2)), "bkg_w": np.ones(200), "bkg_nd": np.zeros((3, 4))}
    return inputs, bkg


def per_row_completeness(mcgen, pt, w, dn) -> np.ndarray:
    """An independent completeness: each truth row's cell by searchsorted (right edge closed, as histogramdd), its
    weight added row by row; c = ofin / dn where dn > 0."""
    ofin = np.zeros((3, 4))
    for x, y, keep, wt in zip(mcgen[:, 0], mcgen[:, 1], pt, w):
        if not keep:
            continue
        ix = [int(np.searchsorted(e, v, side="right") - 1) if v != e[-1] else len(e) - 2
              for e, v in zip(EDGES, (x, y))]
        if all(0 <= i < len(e) - 1 for i, e in zip(ix, EDGES)):
            ofin[ix[0], ix[1]] += wt
    c = np.zeros((3, 4))
    c[dn > 0] = ofin[dn > 0] / dn[dn > 0]
    return c.ravel()


def member_c(inputs, bkg, role, b):
    """c, c_b by the member's own MC, through the producer's real jittered and bootstrap_replica on the experiment."""
    mc = inputs if role == "toy" else s5p_numerics.jittered(inputs, bkg, 100 + b)[0]
    exp = {"obs_counts": np.ones(3), "w_truth": mc["w_truth"], "w_reco": mc["w_reco"], "tmpl_w": np.ones(4)}
    rep = s5n_pseudo.bootstrap_replica(exp, b)
    return (per_row_completeness(mc["MCgen"], mc["pass_truth"], mc["w_truth"], mc["denom_nd"]),
            per_row_completeness(mc["MCgen"], mc["pass_truth"], rep["w_truth"], mc["denom_nd"]))


def products(c, c_b, seed=5, fixed=True):
    """(xs_ref, xs_new): one numerator unf, divided by c_b (the v1 producer) and by c (the fix); empty cells 0."""
    unf = np.random.default_rng(seed).exponential(40.0, c.size)
    unf[c_b == 0] = 0.0
    k = 1e4 / 7.3
    xs_ref = np.zeros(c.size)
    np.divide(unf * k, c_b, out=xs_ref, where=c_b > 0)
    xs_new = np.zeros(c.size)
    np.divide(unf * k, c, out=xs_new, where=c > 0)
    return xs_ref, (xs_new if fixed else xs_ref.copy())


def save_product(path: Path, xs, meta: dict, extra=None) -> str:
    np.savez(path, xsec_flat=np.asarray(xs, np.float64), xtrue_flat=np.arange(xs.size, dtype=np.float64),
             meta=np.array(json.dumps(meta)), **(extra or {}))
    return ec.sha256_file(path)


def meta_of(name, code, pins, **kw):
    truth, role, item = lf.PRODUCT.fullmatch(name).groups()
    return {"truth": truth, "role": role, "item": item, "code_sha256": dict(code), "pins_sha256": pins,
            "slurm_job": "1", **kw}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def fix(self, doc=None):
        p = self.root / f"fix-{len(list(self.root.glob('fix-*')))}.json"
        return fv.read_fix_files(p, write_json(p, doc or fix_doc()))


# --------------------------------------------------------------------------------------------- the fix's files

class FixFiles(Base):
    def test_a_well_formed_record_reads(self):
        f = self.fix()
        self.assertEqual(f["files"], DECLARED)
        self.assertEqual((f["pr"], f["head"]), (2111, "c" * 40))

    def test_refusals(self):
        p = self.root / "f.json"
        sha = write_json(p, fix_doc())
        with self.assertRaisesRegex(ec.Refused, "not the pinned bytes"):
            fv.read_fix_files(p, "0" * 64)
        with self.assertRaisesRegex(ec.Refused, "not a sha256"):
            fv.read_fix_files(p, sha[:63])
        cases = {"exactly an": [fix_doc(extra=1), dict(fix_doc(), schema="x")],
                 "positive integer": [fix_doc(pr=0) | {}, dict(fix_doc(), pr=True), dict(fix_doc(), pr="1"),
                                      dict(fix_doc(), head="c" * 39)],
                 "name no file": [dict(fix_doc(), files={})],
                 "basename and a sha256": [fix_doc({"a/s5n.py": "0" * 64}), fix_doc({"s5n.txt": "0" * 64}),
                                           fix_doc({"s5n.py": "0" * 63})]}
        for needle, docs in cases.items():
            for d in docs:
                q = self.root / "g.json"
                with self.subTest(needle=needle, doc=d), self.assertRaisesRegex(ec.Refused, needle):
                    fv.read_fix_files(q, write_json(q, d))
        q = self.root / "h.json"
        q.write_bytes(b"{not json")
        with self.assertRaisesRegex(ec.Refused, "declared files"):
            fv.read_fix_files(q, ec.sha256_file(q))


# --------------------------------------------------------------------------------------------- the code guard

class CodeGuard(Base):
    def deploy(self, files=None, extra=None):
        files = dict(NEW if files is None else files)
        files["s5e_trace.py"] = "s5e fixed\n"
        files.update(extra or {})
        return git_repo(self.root / f"deploy-{len(list(self.root.glob('deploy-*')))}", files)

    def ref(self, code=None, name="ll5d_ar23_toy_all_4761060.npz"):
        p = self.root / name
        np.savez(p, meta=np.array(json.dumps({"code_sha256": dict(REF_CODE if code is None else code),
                                              "versions": {"numpy": "2"}})))
        return p

    def test_the_declared_files_may_differ_and_the_set_is_m_prime(self):
        g = fv.fix_code_guard([self.ref()], self.deploy(), self.fix())
        row = g["rows"][0]
        self.assertTrue(g["pass"])
        self.assertEqual(g["mode"], fv.MODE)
        self.assertEqual(row["files"], dict(REF_CODE, **{k: DECLARED[k] for k in ("s5n_pseudo.py", "s5c_unfold.py")}))
        self.assertEqual(sorted(row["fix_delta"]), ["s5c_unfold.py", "s5n_pseudo.py"])
        self.assertEqual(row["declared_unrecorded"], ["s5e_trace.py"])
        self.assertEqual(row["reference_files"], REF_CODE)

    def test_a_prefixed_key_names_its_file(self):
        code = {f"ll5d:{k}": v for k, v in REF_CODE.items()}
        g = fv.fix_code_guard([self.ref(code)], self.deploy(), self.fix())
        self.assertEqual(g["rows"][0]["files"]["ll5d:s5n_pseudo.py"], DECLARED["s5n_pseudo.py"])

    def test_refusals(self):
        fix = self.fix()
        cases = [
            ("outside the fix's declared list", self.deploy(dict(NEW, **{"fd_1b_mc.py": "mc edited\n"}))),
            ("not the fix's declared", self.deploy(dict(NEW, **{"s5c_unfold.py": "s5c other\n"}))),
            ("tracked 2 times", self.deploy(extra={"sub/s5n_pseudo.py": "s5n fixed\n"})),
            ("tracked 0 times", git_repo(self.root / "deploy-none", NEW)),
            ("outside the fix's declared list", self.deploy(extra={"sub/ll5d_b.py": "dup\n"})),
        ]
        for needle, deploy in cases:
            with self.subTest(needle=needle), self.assertRaisesRegex(ec.Refused, needle):
                fv.fix_code_guard([self.ref()], deploy, fix)
        d = self.deploy()
        with self.assertRaisesRegex(ec.Refused, "this is a reproduction"):
            fv.fix_code_guard([self.ref(dict(REF_CODE, **{k: DECLARED[k] for k in ("s5n_pseudo.py",
                                                                                  "s5c_unfold.py")}))], d, fix)
        with self.assertRaisesRegex(ec.Refused, "records no code digest"):
            fv.fix_code_guard([self.ref({})], d, fix)
        with self.assertRaisesRegex(ec.Refused, "no --code-reference"):
            fv.fix_code_guard([], d, fix)
        with self.assertRaisesRegex(ec.Refused, "no producer checkout"):
            fv.fix_code_guard([self.ref()], None, fix)


# --------------------------------------------------------------------------------------------- c, c_b and power

class Completeness(Base):
    def test_completeness_is_the_per_row_sum_over_the_denominator(self):
        inputs, _ = world()
        got = fv.completeness(inputs["MCgen"], inputs["pass_truth"], inputs["w_truth"], inputs["denom_nd"], EDGES)
        want = per_row_completeness(inputs["MCgen"], inputs["pass_truth"], inputs["w_truth"], inputs["denom_nd"])
        np.testing.assert_allclose(got, want, rtol=1e-13, atol=0)
        self.assertEqual(got[-1], 0.0)                     # dn == 0
        self.assertTrue(np.all(got[:-1] > 0))

    def test_replica_weights_are_the_producers_stream(self):
        inputs, _ = world()
        for b in (1, 7, TOY_B):
            exp = {"obs_counts": np.ones(5), "w_truth": inputs["w_truth"], "w_reco": inputs["w_reco"],
                   "tmpl_w": np.ones(9)}
            want = s5n_pseudo.bootstrap_replica(exp, b)["w_truth"]
            got = fv.replica_weights(s5n_pseudo.bootstrap_replica, inputs["w_truth"], b)
            self.assertTrue(np.array_equal(got, want), b)

    def test_replica_weights_refuse_a_bootstrap_that_is_not_poisson_counts(self):
        for bad in (lambda e, b: {"w_truth": e["w_truth"][:-1]}, lambda e, b: {"w_truth": e["w_truth"] * 0.5},
                    lambda e, b: {"w_truth": -e["w_truth"]}, lambda e, b: {"w_truth": e["w_truth"] * np.nan}):
            with self.assertRaisesRegex(ec.Refused, "one Poisson count per MC row"):
                fv.replica_weights(bad, np.ones(10), 1)

    def test_power_fails_on_a_trivial_ratio_and_passes_on_the_real_one(self):
        inputs, bkg = world()
        c, c_b = member_c(inputs, bkg, "toy", TOY_B)
        xs_ref, _ = products(c, c_b)
        p = fv.power(xs_ref, c_b, c)
        self.assertTrue(p["pass"], p)
        self.assertGreater(p["median_abs_ratio_minus_1"], 0.0)
        triv = fv.power(xs_ref, c, c)                      # pm dropped: c_b computed equal to c
        self.assertFalse(triv["pass"])
        self.assertEqual(triv["fail_a_unfixed"], 0)
        half = c.copy()
        a = np.flatnonzero((c_b > 0) & (c > 0))
        half[a[: a.size // 2 + 1]] = c_b[a[: a.size // 2 + 1]]     # c_b == c on just over half the class-(a) cells
        self.assertFalse(fv.power(xs_ref, c_b, half)["pass"])
        none = fv.power(np.zeros(4), np.zeros(4), np.array([0.0, 1.0, 0.0, 2.0]))   # no class-(a) cell at all
        self.assertEqual(none["n_a"], 0)
        self.assertFalse(none["pass"])


# --------------------------------------------------------------------------------------------- one product

class Row(Base):
    NAME = "ll5d_ar23_toy_all_4761060.npz"

    def pair(self, fixed=True, r_edit=None, s_extra=None, r_extra=None, r_code=None, s_code=None):
        inputs, bkg = world()
        c, c_b = member_c(inputs, bkg, "toy", TOY_B)
        xs_ref, xs_new = products(c, c_b, fixed=fixed)
        (self.root / "saved").mkdir(exist_ok=True)
        (self.root / "remade").mkdir(exist_ok=True)
        s_meta = meta_of(self.NAME, REF_CODE if s_code is None else s_code, PINS_OLD)
        r_meta = meta_of(self.NAME, dict(REF_CODE, **{k: DECLARED[k] for k in ("s5n_pseudo.py", "s5c_unfold.py")})
                         if r_code is None else r_code, PINS_NEW, slurm_job="2")
        if r_edit:
            r_edit(r_meta)
        saved_sha = save_product(self.root / "saved" / self.NAME, xs_ref, s_meta, s_extra)
        save_product(self.root / "remade" / self.NAME, xs_new, r_meta, r_extra)
        return c, c_b, saved_sha

    def row(self, *, pins=(PINS_OLD, PINS_NEW), verdict="PASS", **kw):
        c, c_b, sha = self.pair(**kw)
        return fv.fixval_row(self.root / "remade" / self.NAME, self.root / "saved" / self.NAME, sha, self.fix(), c,
                             c_b, pins_pair=pins, relocation_verdict=verdict, log=lambda *a, **k: None)

    def test_a_fixed_product_passes_with_its_records(self):
        r = self.row()
        self.assertTrue(r["pass"], json.dumps({k: r[k] for k in ("identity", "power", "code_delta")}, default=str))
        self.assertGreater(r["identity"]["n_a"], 0)
        self.assertLessEqual(r["identity"]["max_rel_a"], 1e-12)
        self.assertTrue(r["power"]["pass"])
        self.assertEqual(sorted(r["code_delta"]["files"]), ["s5c_unfold.py", "s5n_pseudo.py"])
        self.assertTrue(r["a3"]["pins_pair"]["pass"])

    def test_the_dtypes_are_printed_before_the_comparison(self):
        c, c_b, sha = self.pair()
        lines = []
        fv.fixval_row(self.root / "remade" / self.NAME, self.root / "saved" / self.NAME, sha, self.fix(), c, c_b,
                      pins_pair=(PINS_OLD, PINS_NEW), relocation_verdict="PASS", log=lambda s, **k: lines.append(s))
        self.assertEqual(json.loads(lines[0])["xsec_flat_dtype"], {"remade": "float64", "reference": "float64"})

    def test_an_unfixed_product_fails(self):
        r = self.row(fixed=False)
        self.assertFalse(r["pass"])
        self.assertGreater(r["identity"]["fail_a"], 0)

    def test_the_trivial_ratio_cannot_pass_an_unfixed_product(self):
        """ens-build's counterexample: c_b computed equal to c and the fix not applied: the identity alone passes."""
        c, c_b, sha = self.pair(fixed=False)
        r = fv.fixval_row(self.root / "remade" / self.NAME, self.root / "saved" / self.NAME, sha, self.fix(), c, c,
                          pins_pair=(PINS_OLD, PINS_NEW), relocation_verdict="PASS", log=lambda *a, **k: None)
        self.assertTrue(r["identity"]["passes"])
        self.assertFalse(r["power"]["pass"])
        self.assertFalse(r["pass"])

    def test_every_other_part_must_be_unchanged(self):
        cases = {
            "another array": dict(r_extra={"more": np.ones(2)}, s_extra={"more": np.zeros(2)}),
            "an extra array": dict(r_extra={"more": np.ones(2)}),
            "another meta field": dict(r_edit=lambda m: m.update(role="stat")),
            "an undeclared code file": dict(r_code=dict(REF_CODE, **{"s5n_pseudo.py": DECLARED["s5n_pseudo.py"],
                                                                     "s5c_unfold.py": DECLARED["s5c_unfold.py"],
                                                                     "fd_1b_mc.py": H("x")})),
            "a declared file not at its declared digest": dict(r_code=dict(REF_CODE, **{
                "s5n_pseudo.py": DECLARED["s5n_pseudo.py"], "s5c_unfold.py": H("s5c other\n")})),
            "a declared file recorded on one side only": dict(s_code={k: v for k, v in REF_CODE.items()
                                                                      if k != "s5c_unfold.py"}),
            "a one-sided per-run key": dict(r_edit=lambda m: m.update(peak_rss_kib=5)),
        }
        for what, kw in cases.items():
            with self.subTest(what):
                r = self.row(**kw)
                self.assertFalse(r["pass"], what)
        r = self.row(**cases["a one-sided per-run key"])        # named by its own control, not only by check_rerun's
        self.assertEqual(r["a3"]["per_run_symmetric"], {"one_sided": ["peak_rss_kib"], "pass": False})

    def test_no_declared_file_recorded_fails(self):
        r = self.row(s_code={"fd_1b_mc.py": REF_CODE["fd_1b_mc.py"]}, r_code={"fd_1b_mc.py": REF_CODE["fd_1b_mc.py"]})
        self.assertFalse(r["code_delta"]["pass"])
        self.assertFalse(r["pass"])

    def test_pins_and_the_manifest(self):
        self.assertFalse(self.row(verdict="FAIL")["pass"])
        self.assertFalse(self.row(pins=(PINS_NEW, PINS_OLD))["pass"])
        r = self.row(pins=(H("another saved pins\n"), PINS_NEW))   # the remade side right, the saved side not
        self.assertFalse(r["a3"]["pins_pair"]["pass"])
        self.assertFalse(r["pass"])
        with self.assertRaisesRegex(ec.Refused, "two distinct"):
            self.row(pins=(PINS_OLD, PINS_OLD))
        r = self.row(pins=None)                            # the pins differ: the strict meta comparison fails
        self.assertFalse(r["pass"])
        c, c_b, _ = self.pair()
        with self.assertRaisesRegex(ec.Refused, "not the manifest's"):
            fv.fixval_row(self.root / "remade" / self.NAME, self.root / "saved" / self.NAME, "0" * 64, self.fix(), c,
                          c_b, log=lambda *a, **k: None)

    def test_an_identity_refusal_is_a_refusal(self):
        c, c_b, sha = self.pair()
        with self.assertRaisesRegex(ec.Refused, "identity refused"):
            fv.fixval_row(self.root / "remade" / self.NAME, self.root / "saved" / self.NAME, sha, self.fix(), c[:-1],
                          c_b[:-1], log=lambda *a, **k: None)


# --------------------------------------------------------------------------------------------- fixval-check

def stand_in_mods():
    ll5d_b = types.SimpleNamespace(
        parse_toy=lambda item, truth: (item.partition("_")[0], int(item.partition("_")[2])) if
        item.partition("_")[2].isdigit() and item.partition("_")[2] in (str(TOY_B), "3620000")
        else (_ for _ in ()).throw(ValueError("not a declared seed")))
    return {"ll5d_b": ll5d_b, "mc": types.SimpleNamespace(JITTER_OFFSET=100), "s5p_numerics": s5p_numerics,
            "s5n_pseudo": s5n_pseudo}


class Check(Base):
    MEMBERS = ("ll5d_ar23_toy_all_4761060.npz", "ll5d_ar23_stat_1.npz", "ll5d_data_control_setA_b1.npz")

    def build(self, fixed=None, wrong_mc=(), stat_meta=None, members=MEMBERS):
        self.inputs, self.bkg = world()
        for d in ("saved", "remade"):
            (self.root / d).mkdir(exist_ok=True)
        lines = []
        for name in members:
            truth, role, item = lf.PRODUCT.fullmatch(name).groups()
            b = {"toy": TOY_B, "stat": int(item) if item.isdigit() else 0, "control": 1}[role]
            use = ("stat" if role == "toy" else "toy") if name in wrong_mc else role
            c, c_b = member_c(self.inputs, self.bkg, use, b)
            xs_ref, xs_new = products(c, c_b, fixed=(fixed is None or name not in fixed))
            extra = {"bootstrap_seed": b, "jitter_seed": 100 + b} if role == "stat" else {}
            extra.update((stat_meta or {}).get(name, {}))
            sha = save_product(self.root / "saved" / name, xs_ref, meta_of(name, REF_CODE, PINS_OLD, **extra))
            save_product(self.root / "remade" / name, xs_new, meta_of(name, dict(REF_CODE, **{
                k: DECLARED[k] for k in ("s5n_pseudo.py", "s5c_unfold.py")}), PINS_NEW, slurm_job="9", **extra))
            lines.append(f"{name}\t{sha}\n")
        (self.root / "manifest.tsv").write_text("".join(lines))

    def check(self, relocation=None):
        return lf.fixval_check_dir(self.root / "remade", self.root / "saved", self.root / "manifest.tsv",
                                   (PINS_OLD, PINS_NEW), relocation or {"verdict": "PASS"}, self.fix(), stand_in_mods(),
                                   self.inputs, self.bkg)

    def test_the_relocation_record_is_kept_and_its_verdict_is_the_rows(self):
        self.build()
        with contextlib.redirect_stdout(io.StringIO()):
            doc = self.check({"verdict": "FAIL", "pins_pair": [PINS_OLD, PINS_NEW]})
        self.assertEqual(doc["relocation"], {"verdict": "FAIL", "pins_pair": [PINS_OLD, PINS_NEW]})
        self.assertFalse(doc["pass"])
        self.assertEqual({r["a3"]["pins_pair"]["relocation_verdict"] for r in doc["rows"]}, {"FAIL"})

    def test_the_three_members_pass_each_on_its_own_mc(self):
        self.build()
        with contextlib.redirect_stdout(io.StringIO()):
            doc = self.check()
        self.assertTrue(doc["pass"], json.dumps([{k: r[k] for k in ("product", "identity", "power")}
                                                 for r in doc["rows"]], default=str))
        self.assertEqual(doc["schema"], fv.SCHEMA_FIXVAL)
        self.assertEqual(doc["n_checked"], 3)
        mc = {r["member"]["role"]: r["member"]["mc"] for r in doc["rows"]}
        self.assertEqual(mc, {"toy": "nominal", "stat": "jittered at 101", "control": "jittered at 101"})
        self.assertEqual(doc["fix"]["files"], DECLARED)
        self.assertEqual(doc["fixval_code_sha256"], fv.fixval_code_digests())

    def test_an_unfixed_member_fails_the_check(self):
        for name in self.MEMBERS:
            with self.subTest(name):
                self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
                self.build(fixed={name})
                with contextlib.redirect_stdout(io.StringIO()):
                    doc = self.check()
                self.assertFalse(doc["pass"])
                self.assertEqual([r["product"] for r in doc["rows"] if not r["pass"]], [name])

    def test_the_wrong_mc_for_a_role_fails(self):
        """A toy checked on jittered MC, or a stat replica on the nominal MC, is not its own completeness: with the
        grid's interior rows moved, the identity fails (and here the check recomputes each role's own)."""
        for name in self.MEMBERS[:2]:
            with self.subTest(name):
                self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
                self.inputs, self.bkg = world()
                moved = s5p_numerics.jittered(self.inputs, self.bkg, 101)[0]
                self.assertFalse(np.array_equal(
                    fv.completeness(moved["MCgen"], moved["pass_truth"], moved["w_truth"], moved["denom_nd"], EDGES),
                    fv.completeness(self.inputs["MCgen"], self.inputs["pass_truth"], self.inputs["w_truth"],
                                    self.inputs["denom_nd"], EDGES)))          # the fixture moves rows
                self.build(wrong_mc=(name,))
                with contextlib.redirect_stdout(io.StringIO()):
                    doc = self.check()
                self.assertFalse([r for r in doc["rows"] if r["product"] == name][0]["pass"])

    def test_member_set_and_names(self):
        self.build()
        (self.root / "remade" / "ll5d_ar23_stat_2.npz").write_bytes((self.root / "remade" / self.MEMBERS[1])
                                                                    .read_bytes())
        with contextlib.redirect_stdout(io.StringIO()):
            doc = self.check()
        self.assertFalse(doc["pass"])
        self.assertEqual(doc["member_set"]["extra"], ["ll5d_ar23_stat_2.npz"])
        (self.root / "remade" / "ll5d_ar23_stat_2.npz").unlink()
        (self.root / "remade" / self.MEMBERS[0]).unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            doc = self.check()
        self.assertFalse(doc["pass"])
        self.assertEqual(doc["member_set"]["missing"], [self.MEMBERS[0]])

    def test_refusals(self):
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
        self.build(stat_meta={self.MEMBERS[1]: {"jitter_seed": 102}})
        with self.assertRaisesRegex(ec.Refused, "jitter_seed"), contextlib.redirect_stdout(io.StringIO()):
            self.check()
        for name, needle in (("ll5d_ar23_block_S1_Flux_0.npz", "not a product of a role the fix reaches"),
                             ("ll5d_ar23_toy_all_999.npz", "toy item"),
                             ("ll5d_data_control_MaRES_0.npz", "not a member the fix reaches"),
                             ("ll5d_ar23_stat_01.npz", "not an id")):
            self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
            for d in ("saved", "remade"):
                (self.root / d).mkdir()
            self.inputs, self.bkg = world()
            np.savez(self.root / "remade" / name, xsec_flat=np.zeros(NCELL), meta=np.array("{}"))
            (self.root / "manifest.tsv").write_text(f"{name}\t{'0' * 64}\n")
            with self.subTest(name), self.assertRaisesRegex(ec.Refused, needle):
                self.check()
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
        self.build()
        (self.root / "manifest.tsv").write_text((self.root / "manifest.tsv").read_text() * 2)
        with self.assertRaisesRegex(ec.Refused, "twice"):
            self.check()

    def test_member_b(self):
        mods = stand_in_mods()
        self.assertEqual(lf.member_b(mods, "ar23", "toy", TOY_ITEM), TOY_B)
        self.assertEqual(lf.member_b(mods, "ar23", "stat", "1733"), 1733)
        self.assertEqual(lf.member_b(mods, "data", "control", "setA_b1"), 1)
        for role, item in (("stat", "x"), ("stat", "0"), ("control", "setA_b0"), ("control", "setA_b1x"),
                           ("central", "T")):
            with self.subTest(role=role, item=item), self.assertRaises(ec.Refused):
                lf.member_b(mods, "ar23", role, item)

    def test_the_jitter_move_is_recorded(self):
        inputs, bkg = world()
        _, _, info = lf.member_completeness(stand_in_mods(), inputs, bkg, "stat", 1)
        self.assertGreater(info["cells_moved_by_jitter"], 0)
        self.assertEqual(info["mc"], "jittered at 101")
        _, _, info = lf.member_completeness(stand_in_mods(), inputs, bkg, "toy", TOY_B)
        self.assertNotIn("cells_moved_by_jitter", info)

    def test_the_jitter_seed_is_the_producers(self):
        """The seed cannot be seen in c: the edge-safe jitter moves no row across an edge (only the float32 cast does,
        whatever the seed), so the seed handed to ``jittered`` is checked directly."""
        inputs, bkg = world()
        c101 = lf.member_completeness(stand_in_mods(), inputs, bkg, "stat", 1)[0]
        mods = stand_in_mods()
        mods["mc"] = types.SimpleNamespace(JITTER_OFFSET=101)
        self.assertTrue(np.array_equal(lf.member_completeness(mods, inputs, bkg, "stat", 1)[0], c101))
        for role, item, b in (("stat", "1733", 1733), ("control", "setA_b1", 1)):
            seeds = []
            mods = stand_in_mods()
            mods["s5p_numerics"] = types.SimpleNamespace(
                jittered=lambda i, k, seed: (seeds.append(seed), s5p_numerics.jittered(i, k, seed))[1])
            lf.member_completeness(mods, inputs, bkg, role, lf.member_b(mods, "ar23", role, item))
            self.assertEqual(seeds, [100 + b], role)


class LoadWorld(Base):
    def test_each_input_is_hashed_against_its_pin_first(self):
        npz, bkg = self.root / "in.npz", self.root / "bkg.npz"
        npz.write_bytes(b"npz")
        bkg.write_bytes(b"bkg")
        inv = types.SimpleNamespace(sha256_noatime=ec.sha256_file,
                                    load_inputs=lambda p: {"loaded": str(p)},
                                    load_npz=lambda p, allow_pickle: {"bkg_reco": 1, "bkg_w": 2, "bkg_nd": 3, "x": 4})
        mods = {"mc": types.SimpleNamespace(inv=inv)}
        i, b = lf.load_world_inputs(mods, npz, ec.sha256_file(npz), bkg, ec.sha256_file(bkg))
        self.assertEqual((i, b), ({"loaded": str(npz)}, {"bkg_reco": 1, "bkg_w": 2, "bkg_nd": 3}))
        for args, needle in (((npz, "0" * 64, bkg, ec.sha256_file(bkg)), "--npz"),
                             ((npz, ec.sha256_file(npz), bkg, "0" * 64), "--bkg")):
            with self.assertRaisesRegex(ec.Refused, needle):
                lf.load_world_inputs(mods, *args)


# --------------------------------------------------------------------------------------------- C-SAMECODE

def release_with(test, saved: dict, klass: str = KLASS) -> None:
    rel = test.root / f"release-{len(list(test.root.glob('release-*')))}.tsv"
    rel.write_text("ensemble\tset\treplica_id\tcontent\tfile_name\tsha256\n"
                   + "".join(f"{klass}\tA\t0\tfine-grid unfold\t{n}\t{h}\n" for n, h in saved.items()))
    for name, value in (("RELEASE", rel), ("RELEASE_SHA", ec.sha256_file(rel))):
        p = mock.patch.object(cap, name, value)
        p.start()
        test.addCleanup(p.stop)


class Samecode(Base):
    NAME = "ll5d_ar23_toy_all_4761060.npz"
    WRAPPER = {"ens_capture.py": "1" * 64, "ens_ll5d_b.py": "2" * 64}

    def setUp(self):
        super().setUp()
        self.fixrec = self.fix()
        self.files = dict(REF_CODE, **{k: DECLARED[k] for k in ("s5n_pseudo.py", "s5c_unfold.py")})
        self.deploy = git_repo(self.root / "deploy", dict(NEW, **{"s5e_trace.py": "s5e fixed\n"}))
        self.saved_sha = "d" * 64
        self.product_sha = "e" * 64
        release_with(self, {self.NAME: self.saved_sha})

    def validation(self, edit_run=None, edit_doc=None):
        """A fix validation's done chain (finish_run) and its fixval-check record."""
        out = Path(tempfile.mkdtemp(dir=self.tmp.name))
        (out / self.NAME).write_bytes(b"product")
        fix = {k: self.fixrec[k] for k in ("path", "sha256", "pr", "head", "files")}
        run = {"schema": "ensemble-run/1", "writer": "ll5d_b", "definition": "135", "mode": fv.MODE, "role": "toy",
               "class": KLASS, "code_sha256": dict(self.WRAPPER), "fixval_code_sha256": fv.fixval_code_digests(),
               "fix": fix,
               "code_guard": {"pass": True, "mode": fv.MODE, "fix": fix,
                              "rows": [{"reference": self.NAME, "pass": True, "files": dict(self.files)}]},
               "side_files": [{"product": self.NAME, "product_sha256": self.product_sha,
                               "side": self.NAME + ".union.npz", "side_sha256": "f" * 64}],
               "complete": {"pass": True, "rows": [{"product": self.NAME, "pass": True}]}}
        if edit_run:
            edit_run(run)
        cap.finish_run(out, "RUN-ar23-toy-local-1.json", run, True, [self.NAME])
        done = out / "RUN-ar23-toy-local-1.done"
        row = {"product": self.NAME, "pass": True, "identity": {"passes": True}, "power": {"pass": True},
               "a3": {"per_run_symmetric": {"pass": True}}, "remade_sha256": self.product_sha,
               "saved_sha256": self.saved_sha}
        doc = {"schema": fv.SCHEMA_FIXVAL, "pass": True, "member_set": {"missing": [], "extra": []}, "rows": [row],
               "fix": {k: fix[k] for k in ("sha256", "pr", "head", "files")}}
        if edit_doc:
            edit_doc(doc)
        rerun = out / "fixval.json"
        return done, ec.sha256_file(done), rerun, write_json(rerun, doc)

    def guard(self, done, dsha, rerun, rsha, *, code=None, role="toy", klass=KLASS, deploy=None):
        return fv.fix_samecode_guard(done, dsha, deploy or self.deploy, code or dict(self.WRAPPER), writer="ll5d_b",
                                     role=role, klass=klass, rerun=(rerun, rsha))

    def test_a_fix_validation_binds_a_reference_free_member(self):
        g = self.guard(*self.validation())
        self.assertTrue(g["pass"])
        self.assertEqual(g["files"], self.files)
        self.assertEqual(g["kind"], fv.MODE)

    def test_the_run_side_refusals(self):
        cases = {
            "mode": lambda r: r.update(mode="reproduction"),
            "definition": lambda r: r.update(definition="139"),
            "writer": lambda r: r.update(writer="s5n_pseudo"),
            "class": lambda r: r.update(**{"class": "LL5D extras"}),
            "fix-validation code": lambda r: r.update(fixval_code_sha256={"x.py": "0" * 64}),
            "code guard": lambda r: r["code_guard"].update(mode="reproduction"),
            "declared files": lambda r: r["code_guard"].update(fix=dict(r["fix"], pr=1)),
            "producer file sets": lambda r: r["code_guard"]["rows"].append(
                {"reference": "other.npz", "files": {"x.py": "0" * 64}}),
            "other references": lambda r: r["code_guard"]["rows"][0].update(reference="other.npz"),
        }
        for needle, edit in cases.items():
            with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                self.guard(*self.validation(edit_run=edit))
        with self.assertRaisesRegex(ec.Refused, "role"):
            self.guard(*self.validation(), role="stat")
        with self.assertRaisesRegex(ec.Refused, "wrapper code"):
            self.guard(*self.validation(), code={"ens_capture.py": "9" * 64})
        with self.assertRaisesRegex(ec.Refused, "verdict"):
            self.guard(*self.validation(edit_run=lambda r: r["complete"].update(**{"pass": False})))
        # done_chain refuses a FAIL marker first; the guard's own verdict check, on a run whose marker says PASS
        args = self.validation()
        marker, run = ec.done_chain(args[0], args[1], cap.SCHEMA_DONE)
        with mock.patch.object(ec, "done_chain", return_value=(marker, dict(run, verdict="FAIL"))), \
                self.assertRaisesRegex(ec.Refused, "C-SAMECODE: the validation's verdict is not"):
            self.guard(*args)

    def test_the_deploy_must_be_the_m_prime_set(self):
        for files in (NEW, dict(NEW, **{"s5n_pseudo.py": "s5n v1\n"})):       # the v1 code: not the validation's
            d = git_repo(Path(tempfile.mkdtemp(dir=self.tmp.name)) / "d", dict(files, **{"s5e_trace.py": "s"}))
            if files is NEW:
                self.assertTrue(self.guard(*self.validation(), deploy=d)["pass"])
                continue
            with self.assertRaisesRegex(ec.Refused, "not the validation's M' code set"):
                self.guard(*self.validation(), deploy=d)

    def test_the_fixval_record_refusals(self):
        cases = {
            "not a PASS": [lambda d: d.update(**{"pass": False}), lambda d: d.update(schema="ensemble-rerun/1")],
            "missing or extra": [lambda d: d["member_set"].update(extra=["x.npz"])],
            "other declared files": [lambda d: d["fix"].update(pr=7)],
            "no rows": [lambda d: d.update(rows=[])],
            "not exactly the validation's products": [lambda d: d["rows"].append(dict(d["rows"][0]))],
            "is not a PASS of the validation's": [lambda d: d["rows"][0].update(**{"pass": False}),
                                                  lambda d: d["rows"][0]["identity"].update(passes=False),
                                                  lambda d: d["rows"][0]["power"].update(**{"pass": False}),
                                                  lambda d: d["rows"][0].update(remade_sha256="0" * 64),
                                                  lambda d: d["rows"][0].update(saved_sha256="0" * 64)],
            "binds no relocation verdict": [lambda d: d["rows"][0]["a3"].update(pins_pair={"pass": True})],
        }
        for needle, edits in cases.items():
            for edit in edits:
                with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                    self.guard(*self.validation(edit_doc=edit))
        done, dsha, rerun, rsha = self.validation()
        with self.assertRaisesRegex(ec.Refused, "not the pinned bytes"):
            self.guard(done, dsha, rerun, "0" * 64)
        with self.assertRaisesRegex(ec.Refused, "not a 'LL5D toys' product"):
            release_with(self, {self.NAME: self.saved_sha}, klass="LL5D extras")
            self.guard(done, dsha, rerun, rsha)

    def test_a_reproduction_validation_is_not_a_fix_validation(self):
        """ens_capture.samecode_guard refuses a fix validation, and fix_samecode_guard a reproduction one: each pair
        (mode, record schema) binds only in its own guard."""
        done, dsha, rerun, rsha = self.validation()
        with self.assertRaisesRegex(ec.Refused, "mode"):
            cap.samecode_guard(done, dsha, self.deploy, dict(self.WRAPPER), writer="ll5d_b", role="toy", klass=KLASS,
                               rerun=(rerun, rsha))


# --------------------------------------------------------------------------------------------- the modes

class Modes(Base):
    def test_the_free_branch_is_ens_captures_but_for_the_samecode_call(self):
        """FixFreeMode._guard is RunMode._guard's reference-free branch with the one call swapped: compared as text,
        so a later change to the base branch shows here."""
        import inspect
        base = inspect.getsource(cap.RunMode._guard)
        mine = inspect.getsource(lf.FixFreeMode._guard)
        b0 = base[base.index("        raw = _pinned("):base.index("        self.samecode = samecode_guard(")]
        m0 = mine[mine.index("        raw = cap._pinned("):mine.index("        self.samecode = fv.fix_samecode_guard(")]
        norm = lambda s: s.replace("cap.", "").replace("ec.", "")       # noqa: E731
        self.assertEqual(norm(m0), norm(b0).replace("ec.", ""))
        self.assertIn("check_product_names(expected)", mine)

    def test_split_args(self):
        base = ["--definition", "135", "--producer-repo", "/p"]
        refs, wargv, opts, kind = lf.split_args(["--fix-validation", *base, "--class", KLASS, "--code-reference",
                                                 "/r.npz", "--fix-files", "/f", "--expect-fix-files-sha256", "a" * 64,
                                                 "--", "unfold", "--x"])
        self.assertEqual((kind, refs, wargv, opts["fix_files"], opts["class"]),
                         (fv.MODE, [Path("/r.npz")], ["unfold", "--x"], "/f", KLASS))
        bad = {"exactly one": [[*base, "--", "unfold"], ["--fix-validation", "--reference-free", *base, "--",
                                                          "unfold"]],
               "twice": [["--fix-validation", "--fix-validation", *base, "--", "unfold"]],
               "requires --fix-files": [["--fix-validation", *base, "--fix-files", "/f", "--", "unfold"]],
               "belong to --fix-validation": [["--reference-free", *base, "--fix-files", "/f", "--input-manifest",
                                               "m", "--expect-input-manifest-sha256", "h", "--validation", "v",
                                               "--expect-validation-sha256", "h", "--validation-rerun", "r",
                                               "--expect-validation-rerun-sha256", "h", "--roster", "r",
                                               "--expect-roster-sha256", "h", "--", "unfold"]]}
        for needle, cases in bad.items():
            for argv in cases:
                with self.subTest(argv=argv), self.assertRaisesRegex(ValueError, needle):
                    lf.split_args(argv)

    def mode(self, role="toy", klass=KLASS, refs=None, definition="135"):
        p = self.root / "f.json"
        fix = fv.read_fix_files(p, write_json(p, fix_doc()))
        return lf.FixValidationMode({"definition": definition, "producer_repo": Path("/p"),
                                     **({"class": klass} if klass else {})},
                                    refs if refs is not None else [Path("/x/ll5d_ar23_toy_all_4761060.npz")],
                                    writer="ll5d_b", role=role, fix=fix)

    def test_the_fix_validation_guard_refuses_before_the_code_guard(self):
        name = ["ll5d_ar23_toy_all_4761060.npz"]
        release_with(self, {name[0]: "d" * 64})
        called = []
        with mock.patch.object(fv, "fix_code_guard", lambda *a: called.append(a) or {"pass": True, "rows": []}):
            cases = [("on 139", dict(definition="139"), name),
                     ("role 'central'", dict(role="central"), name),
                     ("ONE item", {}, name * 2),
                     ("ONE item", dict(refs=[Path("/a/" + name[0])] * 2), name),
                     ("not the member's own", dict(refs=[Path("/a/ll5d_ar23_toy_all_3620000.npz")]), name),
                     ("needs --class", dict(klass=None), name),
                     ("not a 'LL5D extras' product", dict(klass="LL5D extras"), name)]
            for needle, kw, expected in cases:
                with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                    self.mode(**kw).guard(Path("/p"), {}, ["unfold"], expected)
            self.assertEqual(called, [])
            self.mode().guard(Path("/p"), {}, ["unfold"], name)
            self.assertEqual(len(called), 1)

    def test_the_record_says_fix_validation(self):
        rec = self.mode().record()
        self.assertEqual(rec["mode"], fv.MODE)
        self.assertEqual(rec["fix"]["files"], DECLARED)
        self.assertEqual(rec["fixval_code_sha256"], fv.fixval_code_digests())

    def test_run_main_stops_before_any_producer_import(self):
        p = self.root / "f.json"
        sha = write_json(p, fix_doc())
        out = self.root / "out"
        argv = ["--fix-validation", "--definition", "135", "--producer-repo", str(self.root), "--class", KLASS,
                "--code-reference", str(self.root / "ll5d_ar23_toy_all_4761060.npz"), "--fix-files", str(p),
                "--expect-fix-files-sha256", "0" * 64, "--", "unfold", "--truth", "ar23", "--role", "toy",
                "--items", TOY_ITEM, "--out", str(out)]
        loaded = []
        with mock.patch.object(eb, "load_modules", lambda *a, **k: loaded.append(a)), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = lf.main(["run", *argv])
        self.assertEqual(rc, lf.RC_STOP)
        self.assertIn("not the pinned bytes", buf.getvalue())
        self.assertEqual(loaded, [])
        self.assertTrue(sha)

    def test_a_destination_holding_a_product_refuses_before_any_producer_import(self):
        """A pre-fix product left in a reused --out would be skipped by the writer and survive beside the fixed ones."""
        for kind in ("--fix-validation", "--reference-free"):
            with self.subTest(kind):
                out = self.root / f"reused{kind}"
                out.mkdir()
                (out / "ll5d_ar23_stat_1.npz").write_bytes(b"a pre-fix product")
                argv = ["run", kind, "--definition", "135", "--producer-repo", str(self.root), "--", "unfold",
                        "--truth", "ar23", "--role", "stat", "--items", "1", "--out", str(out)]
                loaded = []
                with mock.patch.object(lf, "split_args", lambda rest: (
                        [], rest[rest.index("--") + 1:], {"producer_repo": self.root, "definition": "135"},
                        fv.MODE if kind == "--fix-validation" else "reference-free")), \
                        mock.patch.object(fv, "read_fix_files", lambda *a: loaded.append("fix") or self.fail("read")), \
                        mock.patch.object(eb, "load_modules", lambda *a, **k: loaded.append(a)), \
                        contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(lf.main(argv), lf.RC_STOP)
                self.assertIn("exists and is not an empty directory", buf.getvalue())
                self.assertEqual(loaded, [])
                self.assertEqual(sorted(q.name for q in out.iterdir()), ["ll5d_ar23_stat_1.npz"])

    def test_main_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lf.main([]), 2)
            self.assertEqual(lf.main(["run", "--fix-validation"]), 2)
            self.assertEqual(lf.main(["run", "--definition", "135", "--producer-repo", "/p", "--", "unfold"]), 2)


def forwarding_mods(swap=True, restore=True, has_cm=True):
    """A stand-in producer pair with the fix's shape (KNOWN_ISSUES 113 b2): unf_inputs copies a fixed key list (so a
    replica's COMP_KEY is dropped), unfold refuses a registered replica w_truth that arrives without COMP_KEY, and
    completeness_forwarding swaps unf_inputs for a forwarding one."""
    key, registered = "w_truth_comp", set()
    trace = types.SimpleNamespace(unf_inputs=lambda exp: {k: exp[k] for k in ("w_truth",)})

    def unfold(d):
        if id(d["w_truth"]) in registered and key not in d:
            raise RuntimeError("KNOWN_ISSUES 113: a replica's w_truth without its completeness weights")
        return d.get(key, d["w_truth"])

    @contextlib.contextmanager
    def completeness_forwarding():
        original = trace.unf_inputs
        if swap:
            trace.unf_inputs = lambda exp: dict(original(exp), **({key: exp[key]} if key in exp else {}))
        try:
            yield
        finally:
            if restore:
                trace.unf_inputs = original

    s5c = types.SimpleNamespace(unfold=unfold, registered=registered, COMP_KEY=key)
    if has_cm:
        s5c.completeness_forwarding = completeness_forwarding
    return {"s5c_unfold": s5c, "s5e_trace": trace}


class Forwarding(Base):
    def writer(self, mods):
        """An affected role's path: a replica through unf_inputs, then unfold."""
        w = np.ones(3)
        rep = {"w_truth": w * 2, "w_truth_comp": w}
        mods["s5c_unfold"].registered.add(id(rep["w_truth"]))
        return mods["s5c_unfold"].unfold(mods["s5e_trace"].unf_inputs(rep))

    def test_an_affected_role_refuses_without_the_swap_and_runs_inside_it(self):
        mods = forwarding_mods()
        with self.assertRaisesRegex(RuntimeError, "KNOWN_ISSUES 113"):
            self.writer(mods)
        before = mods["s5e_trace"].unf_inputs
        with lf.forwarding(mods):
            self.assertTrue(np.array_equal(self.writer(mods), np.ones(3)))
        self.assertIs(mods["s5e_trace"].unf_inputs, before)

    def test_refusals(self):
        for what, kw in (("has no completeness_forwarding", dict(has_cm=False)),
                         ("no forwarding installed", dict(swap=False)), ("did not restore", dict(restore=False))):
            with self.subTest(what), self.assertRaisesRegex(ec.Refused, what):
                with lf.forwarding(forwarding_mods(**kw)):
                    pass

    def test_run_main_runs_the_writer_inside_the_swap_in_both_modes(self):
        for kind in ("--fix-validation", "--reference-free"):
            with self.subTest(kind):
                mods, seen = forwarding_mods(), []
                before = mods["s5e_trace"].unf_inputs
                argv = [kind, "--definition", "135", "--producer-repo", str(self.root), "--class", KLASS,
                        "--code-reference", str(self.root / "ll5d_ar23_stat_1.npz")]
                argv += (["--fix-files", "f", "--expect-fix-files-sha256", "0" * 64] if kind == "--fix-validation"
                         else ["--validation", "v", "--expect-validation-sha256", "0" * 64])
                argv += ["--", "unfold", "--truth", "ar23", "--role", "stat", "--items", "1", "--out",
                         str(self.root / f"out{kind}")]
                fix = self.fix()
                with mock.patch.object(fv, "read_fix_files", lambda *a: fix), \
                        mock.patch.object(lf, "split_args", lambda rest: (
                            [], rest[rest.index("--") + 1:], {"producer_repo": self.root, "definition": "135",
                                                              "fix_files": "f", "expect_fix_files_sha256": "0" * 64},
                            fv.MODE if kind == "--fix-validation" else "reference-free")), \
                        mock.patch.object(lf, "FixFreeMode", lambda *a, **k: types.SimpleNamespace(
                            pinned_code=lambda: None)), \
                        mock.patch.object(lf, "FixValidationMode", lambda *a, **k: types.SimpleNamespace(
                            pinned_code=lambda: None)), \
                        mock.patch.object(eb, "preflight", lambda *a: None), \
                        mock.patch.object(eb, "load_modules", lambda *a, **k: mods), \
                        mock.patch.object(eb, "run", lambda *a, **k: seen.append(
                            mods["s5e_trace"].unf_inputs is not before) or 0):
                    self.assertEqual(lf.main(["run", *argv]), 0)
                self.assertEqual(seen, [True])
                self.assertIs(mods["s5e_trace"].unf_inputs, before)

    def test_both_records_name_the_swap(self):
        self.assertEqual(Modes.mode(self).record()["completeness_forwarding"], lf.FORWARDING)
        self.assertIn("completeness_forwarding=FORWARDING", Path(lf.__file__).read_text().split("class FixFreeMode")[1])


import s5c_unfold  # noqa: E402
import s5e_trace  # noqa: E402

FIXED = hasattr(s5c_unfold, "completeness_forwarding")


@unittest.skipUnless(FIXED, "the KNOWN_ISSUES 113 fix (s5c_unfold.completeness_forwarding) is not in this tree")
class RealForwarding(unittest.TestCase):
    """forwarding() with the fix's REAL s5c_unfold and s5e_trace: LL5D's stat / setA_b1 replica through
    fd_1b_mc._unfold_one64 (s5p_numerics.unfold_one -> s5e_trace.unf_inputs -> s5c_unfold.unfold) refuses without the
    swap and runs inside it (ibu-chi's cheap entry: the training replaced by a fixed push, the measured side stubbed)."""

    def test_an_affected_role_refuses_without_the_swap_and_runs_inside_forwarding(self):
        import fd_1b_mc
        from test_fd_1b import World
        with tempfile.TemporaryDirectory(prefix="fxw-") as tmp:
            w = World(Path(tmp))
            inputs = s5c_unfold.load_inputs(w.inputs)
            bz = np.load(w.bkg, allow_pickle=True)
            bkg = {"bkg_reco": bz["bkg_reco"], "bkg_w": bz["bkg_w"], "bkg_nd": bz["bkg_nd"]}
            rep = fd_1b_mc.stat_experiment(inputs, bkg, None, None, 1)
            push = np.random.default_rng(6).uniform(0.7, 1.3, int(np.count_nonzero(rep["pass_truth"])))

            class NoFactory:                                              # test_ki113_completeness._no_factory
                def __init__(self, extra, record):
                    self.record = record

                def __enter__(self):
                    self.record.append([])
                    return None

                def __exit__(self, *a):
                    return False

            seen = []

            def fake(unf_in, *a, **k):
                seen.append(unf_in)
                with mock.patch.object(s5c_unfold.onc, "omnifold_loop", lambda *a, **k: (None, push)), \
                        mock.patch.object(s5c_unfold, "estimator_config", NoFactory):
                    return s5c_unfold.unfold(unf_in, "deterministic", 42, 1, 5)[0], []

            feat = inputs["measured"]
            mods = {"s5c_unfold": s5c_unfold, "s5e_trace": s5e_trace}
            before = s5e_trace.unf_inputs
            with mock.patch.object(s5e_trace, "measured_side", lambda *a, **k: (feat, np.ones(len(feat)), {})):
                with self.assertRaisesRegex(RuntimeError, "KNOWN_ISSUES 113"):
                    fd_1b_mc._unfold_one64(rep, 1, fake)
                with lf.forwarding(mods):
                    xs, _ = fd_1b_mc._unfold_one64(rep, 1, fake)
            self.assertIs(s5e_trace.unf_inputs, before)
            from xsec_nd import extract_cross_section_nd
            d = seen[-1]                                                  # the unfold's own input, inside the swap
            m = np.asarray(d["pass_truth"], bool)
            samp = np.column_stack([d["MCgen"][m, i] for i in range(d["MCgen"].shape[1])])
            unf = np.histogramdd(samp, bins=d["edges"], weights=push * np.asarray(d["w_truth"])[m])[0]

            def xs_with(w_comp):
                c = fv.completeness(d["MCgen"], m, np.asarray(w_comp, float), d["denom_nd"], d["edges"])
                return extract_cross_section_nd(unf, c.reshape(unf.shape), d["flux"], float(d["data_pot"]),
                                                float(d["n_nucleons"]), d["edges"])[0]
            np.testing.assert_array_equal(np.asarray(xs, float), xs_with(rep[s5c_unfold.COMP_KEY]))
            self.assertFalse(np.array_equal(np.asarray(xs, float), xs_with(rep["w_truth"])))   # not its own c_b


A3_PAIR = json.loads((fv.WRAPPER_ROOT / fv.A3_VERDICT).read_text())["pins_pair"]


def bound_relocation():
    return fv.verify_relocation(fv.WRAPPER_ROOT / fv.A3_CHECKER, fv.A3_CHECKER_SHA256, fv.WRAPPER_ROOT / fv.A3_VERDICT,
                                fv.A3_VERDICT_SHA256, *A3_PAIR)


class Relocation(Samecode):
    """LR's ruling R: a fixval row that compared a pins pair is citable only under the bound A3 verdict, verified by
    the bound checker's verify-verdict, at fixval-check time and again in the guard."""

    def test_verify_relocation_is_the_checkers_word(self):
        rel = bound_relocation()
        self.assertEqual((rel["verdict"], rel["rc"], rel["pins_pair"]), ("PASS", 0, A3_PAIR))
        self.assertEqual(fv.verify_relocation(fv.WRAPPER_ROOT / fv.A3_CHECKER, fv.A3_CHECKER_SHA256,
                                              fv.WRAPPER_ROOT / fv.A3_VERDICT, fv.A3_VERDICT_SHA256,
                                              A3_PAIR[1], A3_PAIR[0])["verdict"], "FAIL")
        with self.assertRaisesRegex(ec.Refused, "not the pinned"):
            fv.verify_relocation(fv.WRAPPER_ROOT / fv.A3_CHECKER, "0" * 64, fv.WRAPPER_ROOT / fv.A3_VERDICT,
                                 fv.A3_VERDICT_SHA256, *A3_PAIR)
        with self.assertRaisesRegex(ec.Refused, "not a full sha256"):
            fv.verify_relocation(fv.WRAPPER_ROOT / fv.A3_CHECKER, fv.A3_CHECKER_SHA256,
                                 fv.WRAPPER_ROOT / fv.A3_VERDICT, fv.A3_VERDICT_SHA256, "PASS", A3_PAIR[1])

    def pinned_rows(self, rel, saved=None, remade=None, ok=True):
        def edit(d):
            d["rows"][0]["a3"]["pins_pair"] = {"saved": saved or A3_PAIR[0], "remade": remade or A3_PAIR[1],
                                               "relocation_verdict": "PASS", "pass": ok}
            if rel is not None:
                d["relocation"] = rel
        return edit

    def test_a_row_under_the_bound_verdict_is_citable(self):
        g = self.guard(*self.validation(edit_doc=self.pinned_rows(bound_relocation())))
        self.assertTrue(g["pass"])

    def test_a_self_written_pass_verdict_refuses(self):
        forged = self.root / "verdict.json"
        sha = write_json(forged, {"schema": "a3-relocation-check/1", "verdict": "PASS", "problems": [],
                                  "pins_pair": A3_PAIR})
        rel = fv.verify_relocation(fv.WRAPPER_ROOT / fv.A3_CHECKER, fv.A3_CHECKER_SHA256, forged, sha, *A3_PAIR)
        self.assertEqual(rel["verdict"], "PASS")                     # the checker passes it: only the binding refuses
        with self.assertRaisesRegex(ec.Refused, "not the bound A3 verdict"):
            self.guard(*self.validation(edit_doc=self.pinned_rows(rel)))

    def test_the_guard_refusals(self):
        rel = bound_relocation()
        cases = {
            "binds no relocation verdict": self.pinned_rows(None),
            "not the bound A3 verdict": self.pinned_rows(dict(rel, verdict="FAIL")),
            "with a PASS from the bound checker": self.pinned_rows(dict(rel, checker=dict(rel["checker"],
                                                                                         sha256="0" * 64))),
            "does not pass for the pair": self.pinned_rows(dict(rel, pins_pair=[A3_PAIR[1], A3_PAIR[0]])),
            "caller's word": self.pinned_rows(rel, saved=PINS_OLD),
            "its pins pair is not": self.pinned_rows(rel, ok=False),
        }
        for needle, edit in cases.items():
            with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                self.guard(*self.validation(edit_doc=edit))


class MPrime(Base):
    """LR's read F1: fixval-check pins every producer module it loads to the validation's M' set."""
    NAMES = ("ll5d_ar23_toy_all_4761060.npz", "ll5d_ar23_stat_1.npz")

    def refs(self, codes):
        (self.root / "saved").mkdir()
        want = {}
        for name, code in zip(self.NAMES, codes):
            want[name] = save_product(self.root / "saved" / name, np.ones(3), meta_of(name, code, PINS_OLD))
        return want

    def test_the_set_is_the_references_with_the_declared_files(self):
        want = self.refs([REF_CODE, REF_CODE])
        pinned = lf.mprime_pins(self.root / "saved", want, self.fix())
        self.assertEqual(pinned, dict(REF_CODE, **DECLARED))
        self.assertEqual(pinned["fd_1b_mc.py"], REF_CODE["fd_1b_mc.py"])

    def test_refusals(self):
        for what, codes, edit in (("2 producer code sets", [REF_CODE, dict(REF_CODE, **{"fd_1b_mc.py": H("x")})], None),
                                  ("records no code digests", [REF_CODE, {}], None),
                                  ("not the manifest's", [REF_CODE, REF_CODE], lambda w: w.update(
                                      {self.NAMES[0]: "0" * 64}))):
            with self.subTest(what):
                self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
                want = self.refs(codes)
                if edit:
                    edit(want)
                with self.assertRaisesRegex(ec.Refused, what):
                    lf.mprime_pins(self.root / "saved", want, self.fix())

    def test_a_non_declared_module_off_the_m_prime_set_refuses(self):
        """ens_capture's own pin check, with the set mprime_pins computes: fd_1b_mc at other bytes than the references
        recorded is refused; at the recorded bytes it passes."""
        pinned = lf.mprime_pins(self.root / "saved", self.refs([REF_CODE, REF_CODE]), self.fix())
        for text, ok in ((OLD["fd_1b_mc.py"], True), ("mc changed\n", False)):
            with self.subTest(ok=ok):
                repo = git_repo(Path(tempfile.mkdtemp(dir=self.tmp.name)) / "deploy", {"nd-unfolding/fd_1b_mc.py": text})
                f = repo / "nd-unfolding/fd_1b_mc.py"
                got = cap.tracked_origins([repo / "nd-unfolding"], {"origins": {"fd_1b_mc": str(f)}}, pinned,
                                          root=repo)
                self.assertEqual(got["pass"], ok, got)

    def test_fixval_main_loads_the_producer_under_the_m_prime_set(self):
        want = self.refs([REF_CODE, REF_CODE])
        (self.root / "manifest.tsv").write_text("".join(f"{n}\t{h}\n" for n, h in want.items()))
        fp = self.root / "fix.json"
        fsha = write_json(fp, fix_doc())
        seen = []

        def load(repo, pinned=None):
            seen.append(pinned)
            raise ec.Refused("stop after load_modules")
        argv = ["fixval-check", "--remade", str(self.root), "--saved", str(self.root / "saved"),
                "--manifest", str(self.root / "manifest.tsv"), "--out", str(self.root / "o.json"),
                "--fix-files", str(fp), "--expect-fix-files-sha256", fsha, "--producer-repo", str(self.root),
                "--npz", "/x.npz", "--bkg", "/b.npz", "--expect-npz-sha256", "1" * 64, "--expect-bkg-sha256", "2" * 64,
                "--pins-old", A3_PAIR[0], "--pins-new", A3_PAIR[1],
                "--relocation-checker", str(fv.WRAPPER_ROOT / fv.A3_CHECKER),
                "--expect-relocation-checker-sha256", fv.A3_CHECKER_SHA256,
                "--relocation-verdict", str(fv.WRAPPER_ROOT / fv.A3_VERDICT),
                "--expect-relocation-verdict-sha256", fv.A3_VERDICT_SHA256]
        with mock.patch.object(eb, "load_modules", load), contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(lf.main(argv), lf.RC_STOP)
        self.assertEqual(seen, [dict(REF_CODE, **DECLARED)])
        self.assertIn("stop after load_modules", buf.getvalue())
        for flag in ("--expect-relocation-verdict-sha256", "--expect-relocation-checker-sha256"):
            with self.subTest(flag), mock.patch.object(eb, "load_modules", load), \
                    contextlib.redirect_stdout(io.StringIO()) as buf:
                bad = list(argv)
                bad[bad.index(flag) + 1] = "e" * 64
                self.assertEqual(lf.main(bad), lf.RC_STOP)
            self.assertIn("not the bound A3 one", buf.getvalue())
        self.assertEqual(len(seen), 1)
        (self.root / "manifest.tsv").write_text("no tab here\n")                 # LR NIT2: a STOP, not a traceback
        with mock.patch.object(eb, "load_modules", load), contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(lf.main(argv), lf.RC_STOP)
        self.assertIn("is not a name and a sha256", buf.getvalue())
        self.assertEqual(len(seen), 1)
        (self.root / "manifest.tsv").write_text("".join(f"{n}\t{h}\n" for n, h in want.items()))
        mods = dict(stand_in_mods(), _producer_dirs=[self.root], _producer_root=self.root, _module_origins={"pass": True})
        for after_ok in (True, False):
            with self.subTest(after_ok=after_ok):
                out = self.root / f"o{after_ok}.json"
                args = [a if a != str(self.root / "o.json") else str(out) for a in argv]
                with mock.patch.object(eb, "load_modules", lambda *a, **k: mods), \
                        mock.patch.object(lf, "load_world_inputs", lambda *a: (None, None)), \
                        mock.patch.object(lf, "fixval_check_dir", lambda *a: {
                            "pass": True, "n_checked": 0, "rows": []}), \
                        mock.patch.object(cap, "origins_after", lambda *a, **k: {"pass": after_ok}), \
                        contextlib.redirect_stdout(io.StringIO()):
                    rc = lf.main(args)
                doc = json.loads(out.read_text())
                self.assertEqual((rc, doc["pass"]), (0, True) if after_ok else (lf.RC_STOP, False))
                self.assertEqual(doc["pinned_code"], dict(REF_CODE, **DECLARED))
                self.assertEqual(doc["module_origins"], {"pass": True})


class EndToEnd(Base):
    """ens_ll5d_b.run, unchanged, under FixValidationMode with test_ens_ll5d_b's stand-in writer: the run record and
    done marker a reference-free member then cites."""

    def test_a_fix_validation_run_writes_the_record_samecode_reads(self):
        import test_ens_ll5d_b as tl
        import test_ens_capture as tc
        name = "ll5d_ar23_toy_all_4761060.npz"
        release_with(self, {name: "d" * 64})
        deploy = git_repo(self.root / "deploy", dict(NEW, **{"s5e_trace.py": "s5e fixed\n"}))
        ref = self.root / "refs" / name
        ref.parent.mkdir()
        np.savez(ref, meta=np.array(json.dumps({"code_sha256": REF_CODE})))
        mode = Modes.mode(self, refs=[ref])
        mods, _ = tl.make_mods()
        out = self.root / "out"
        argv = ["unfold", "--npz", "/x/of_inputs_5d.npz", "--truth", "ar23", "--role", "toy", "--items",
                TOY_ITEM, "--out", str(out), "--threads", "32"]
        with mock.patch.object(cap, "normalization", lambda npz, m: tc.NORM), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = eb.run(argv, None, mods, [ref], deploy, definition="135", mode=mode)
        self.assertEqual(rc, 0)
        marker, run = ec.done_chain(next(out.glob("RUN-*.done")), ec.sha256_file(next(out.glob("RUN-*.done"))),
                                    cap.SCHEMA_DONE)
        self.assertEqual((run["mode"], run["class"], run["role"], run["verdict"]), (fv.MODE, KLASS, "toy", "PASS"))
        self.assertEqual(run["code_guard"]["rows"][0]["files"]["s5n_pseudo.py"], DECLARED["s5n_pseudo.py"])
        self.assertEqual(run["fix"]["files"], DECLARED)
        self.assertEqual(run["fixval_code_sha256"], fv.fixval_code_digests())
        self.assertIn(name, marker["products"])


if __name__ == "__main__":
    unittest.main()
