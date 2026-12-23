#!/usr/bin/env python3
"""Tests of the step (iv) T0 pairing manifest (fs4_manifest.py, W4) and readout (fs4_readout.py, W5).

STEP4-T0-INTERFACE-SPEC.md §4 tests 5-7 and the manifest/readout halves of tests 1-2; §9 P5, Q1-Q4, Q7; erratum 1 as
corrected (22 functionals). The products are stand-ins written with the three bound writers' meta layouts
(s5p_numerics, s5p_nullexp, s5n_pseudo) plus the wrapper block agreed with W1/W2; no unfold runs here. Tests that
read a committed record (the worst-cell receipts, the pins, the bound modules' refinement parameters) read the real
file.

    python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_readout.py
"""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
if str(ND) not in sys.path:
    sys.path.insert(0, str(ND))
import estimator_stability_analyze as esa  # noqa: E402
import fs4_manifest as M  # noqa: E402
import fs4_readout as R  # noqa: E402

probe = esa.probe
NCELL = 24
NPZ_SHA, BKG_SHA = "a" * 64, "b" * 64
BANK, DET = "/stage/bank", "/stage/bank_detector"
PINNED = [f"{BANK}/cv.npz", f"{BANK}/Flux_0_wr.npy", f"{DET}/muon_0.npy"]
UNPINNED = f"{BANK}/GEANT_Neutron_0_bkgw.npy"
RELOC = {"bank": ["/orig/bank", BANK], "detector_dir": ["/orig/det", DET],
         "files": {p.replace("/stage/", "/orig/"): p for p in PINNED}, "staged_unpinned": {"/orig/bank/g": UNPINNED}}
PINS = {"bank": BANK, "detector_dir": DET, "files": {p: {"sha256": "c" * 64, "size": 1, "mtime_ns": 1} for p in PINNED}}
RATIOS = "/stage/ratios"  # the T0 fix: the staged fine ratios' root (ratio-relocation.json), a third recorded root
RATIO_RELOC = {"schema": "fs4-ratio-relocation/1", "stage_root": RATIOS,
               "files": [{"staged": f"{RATIOS}/rho-x-F.npz", "sha256": "d" * 64}]}
CLOSURES = {c[0]: c for c in probe.CLOSURES}
REFINE = {"B0": {"n_estimators": 100, "num_leaves": 8}, "R": {"n_estimators": 400, "num_leaves": 31}}
WITNESSES = (("S", "j1"), ("S", "j4"), ("B", "nominal"), ("C3", "s800000"), ("C3", "s800004"))  # the smoke's five
NOT_S = tuple(w for w in WITNESSES if w[0] != "S")
K = np.arange(NCELL)
X0 = 1.0 + 0.1 * np.sin(K)
G = np.cos(0.2 * K) + 1.5
_RNG = np.random.default_rng(7)
U_SMALL = _RNG.uniform(0.5, 1.5, (153, NCELL))
M16_SMALL = _RNG.uniform(0.5, 1.5, (16, NCELL))
NAMES = list(json.loads((REPO / R.SIGMA_RECEIPT).read_text())["functional_names"])
SIGMA_RECEIPT = {"functional_names": NAMES, "sigma_rel_pct": [1.0] * 153}


def h(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# ------------------------------------------------------------------------------------------ stand-in products
def s_array(B, jitter, amp=0.05):
    x = X0 * (1.03 if B == "B0" else 1.0)
    return x if jitter is None else x * (1.0 + amp * np.cos((jitter + 1) * K * 0.37))


def closure_array(B, name):
    if name in M.DETERMINISM_PAIR:  # one closure under two names; it is also E_bkg
        return X0 * (1.0 + (0.01 if B == "B0" else 0.001) * G)
    return X0 * (1.0 + 0.01 * (1 + sorted(CLOSURES).index(name)) * (2.0 if B == "B0" else 1.0))


def c3_array(B, seed):
    return X0 * (1.0 + 0.01 * ((seed % 7) - 3)) * (1.03 if B == "B0" else 1.0)


def refinement(B, ran=True):
    if not ran:
        return {"ran": False, "reason": "no negative weights (signal-only reference)", "n_observed_rows": 5000,
                "n_template_rows": 0}
    return {"ran": True, "n_positive": 5000, "refined_sum": 4000.5, "seconds": 1.25, "n_observed_rows": 5000,
            "n_template_rows": 900, "classifier_params": {**REFINE[B], "n_jobs": 32, "random_state": 45}}


def digests(B, *files):
    return {**{f: h(f) for f in ("s5n_pseudo.py", "s5c_unfold.py", "s5e_candidate.py") + files}, "candidate": B,
            "candidate_refine_override": {} if B == "B0" else dict(REFINE["R"])}


def probe_block():
    return {"schema": probe.SCHEMA, "candidate": "control", "override": {}, "fold_key": None,
            "fits": [{"role": "clf1", "folds": 1, "min_leaf_count": [40]}], "code_sha256": h("probe")}


def info(background=300.0):
    return {"n_half_a": 1000, "n_half_b": 1001, "expected_signal": 5000.5, "pseudo_signal_events": 5000.5,
            "pseudo_background_events": background, "template_weight_in_window": 3.0 * background}


RUN = {"slurm_job": "60837713", "slurm_step": "3", "seconds_load": 12.5, "seconds_unfold": 401.25}


def s_meta(B, jitter):
    return {"schema": "s5p-numerics/1", "config": "R", "capacity": None, "iters": 5, "construction": "pseudo",
            "truth": probe.STABILITY_TRUTH["truth"], "amplitude": 1.0, "pseudo_seed": probe.STABILITY_PSEUDO_SEED,
            "split_key": 77001, "fixed_split_seed": None, "bootstrap_seed": None, "jitter_seed": jitter,
            "jitter_mode": "edge_safe", "coords": "float32" if jitter is None else "float64", "estimator_seed": 42,
            "threads": 32, "input_npz_sha256": NPZ_SHA, "bkg_dump_sha256": BKG_SHA,
            "eavail_ratio_sha256": probe.STABILITY_TRUTH["ratio_sha256"], "experiment": info(),
            "refinement": refinement(B), "estimator_params": {"n_estimators": 100, "num_threads": 32},
            "code_sha256": digests(B, "s5e_trace.py", "s5p_numerics.py"), "stability_probe": probe_block(), **RUN}


def closure_meta(B, name, signal_only=False):
    _, hyp, alt, kind, amp = CLOSURES[name]
    return {"schema": "s5p-null-experiment/1", "hypothesis": {"path": hyp, "label": "h", "sha256": h(hyp)},
            "alternative": None if alt is None else {"path": alt, "truth": kind, "amplitude": amp, "sha256": h(alt)},
            "nuisance_draw": None, "detector_bands": [], "model_bands": ["2p2h"], "pseudo_seed": probe.CLOSURE_SEED,
            "split_key": 77002, "config": "R", "capacity": None, "iters": 5,
            "experiment": info(0.0 if signal_only else 300.0), "refinement": refinement(B, ran=not signal_only),
            "estimator_params": {"n_estimators": 100, "num_threads": 32},
            "development": {"expectation": True, "mc_fraction": "half"}, "input_npz_sha256": NPZ_SHA,
            "bkg_dump_sha256": BKG_SHA, "code_sha256": digests(B, "s5p_nullexp.py"), "stability_probe": probe_block(),
            "slurm_job": RUN["slurm_job"], "seconds_unfold": RUN["seconds_unfold"]}


def c3_meta(B, seed):
    return {"schema": "s5n-unfold/1", "bkg_mode": "negweight-refined", "config": "deterministic", "estimator_seed": 42,
            "threads": 32, "iters": 5, "input_npz_sha256": NPZ_SHA, "bkg_dump_sha256": BKG_SHA,
            "eavail_ratio_sha256": None, "code_sha256": digests(B), "truth": "nominal", "amplitude": 0.0,
            "no_background": False, "prior_matches_truth": False, "permute_seed": None, "pseudo_seed": seed,
            "split_key": 5 * seed + 1, "experiment": info(), "refinement": refinement(B),
            "estimator_params": {"n_estimators": 100, "num_threads": 32}, **RUN}


def fs4_block(B, family, signal_only=False):
    entry = {"S": "probe-stability", "B": "probe-closure", "E": "probe-closure", "C3": "s5e-candidate"}[family]
    return {"schema": M.PRODUCT_SCHEMA, "install": B, "install_calls": 1, "entry": entry, "signal_only": signal_only,
            "refine_fits": [] if signal_only else [{**REFINE[B], "random_state": 45, "learning_rate": 0.1}],
            "opened": [PINNED[0], PINNED[1]] if family in ("B", "E") else [],
            "opened_roots": {"bank": BANK, "detector_dir": DET, "ratios": RATIOS},
            "code_sha256": {"fs4_t0_entry.py": h("entry")}}


def as_new(meta, B, family, signal_only=False, new_code=False):
    """A product written by the step (iv) wrapper at today's code: other run fields, and the fs4 block."""
    meta = json.loads(json.dumps(meta))
    meta.update(slurm_job="62999999", seconds_unfold=388.5, fs4=fs4_block(B, family, signal_only))
    if "seconds_load" in meta:
        meta.update(slurm_step="0", seconds_load=9.75)
    if meta["refinement"].get("ran"):
        meta["refinement"]["seconds"] = 1.5
    if new_code:  # the bound code moved since the reused product was written
        meta["code_sha256"]["s5n_pseudo.py"] = h("s5n_pseudo.py at today's main")
    return meta


def save(path: Path, arrays: dict, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        np.savez_compressed(f, **arrays, meta=json.dumps(meta, default=str))


def load(path: Path):
    z = np.load(path, allow_pickle=False)
    return {n: z[n] for n in z.files if n != "meta"}, json.loads(str(z["meta"]))


def s_file(tag, jitter):
    return f"{tag}_b-_j{'-' if jitter is None else jitter}.npz"


def s_name(jitter):
    return "base" if jitter is None else f"j{jitter}"


JITS = (None,) + M.JITTERS


def reused_path(base: Path, family, name) -> Path:
    if family == "S":
        j = None if name == "base" else int(name[1:])
        return base / "fd/runs/control/stability" / s_file("stab_control", j)
    if family == "B":
        return base / "fd/runs/control/closure" / name / f"stab_control_{name}_s{probe.CLOSURE_SEED}.npz"
    return base / "c3" / f"nominal_a0_{name}.npz"


def new_rel(cell, family, name, witness=False) -> str:
    if witness:
        leaf = {"S": s_file("fs4_T0R_w_S", None if name == "base" else int(name[1:]) if family == "S" else None),
                "B": f"fs4_T0R_w_B_s{probe.CLOSURE_SEED}.npz", "C3": f"nominal_a0_{name}.npz"}[family]
        return f"runs/T0R/witness/{family}/{leaf}"
    if family == "S":
        return f"runs/{cell}/stability/" + s_file(f"fs4_{cell}", None if name == "base" else int(name[1:]))
    if family == "B":
        return f"runs/{cell}/closure/{name}/fs4_{cell}_{name}_s{probe.CLOSURE_SEED}.npz"
    if family == "C3":
        return f"runs/{cell}/c3/nominal_a0_{name}.npz"
    return f"runs/{cell}/esig/fs4_{cell}_E_sig_s{probe.CLOSURE_SEED}.npz"


def build_template(base: Path) -> None:
    """The whole T0 package as stand-ins: 110 reused, 111 (T0,B0), E_sig of (T0,R), and 5 witness reruns: 117 new."""
    xtrue = {"xtrue_flat": X0.copy()}
    for j in JITS:
        save(reused_path(base, "S", s_name(j)), {"xsec_flat": s_array("R", j), "shape": np.array([NCELL]), **xtrue},
             s_meta("R", j))
        save(base / "root" / new_rel("T0B0", "S", s_name(j)),
             {"xsec_flat": s_array("B0", j, 0.08), "shape": np.array([NCELL]), **xtrue}, as_new(s_meta("B0", j), "B0", "S"))
    for name in CLOSURES:
        save(reused_path(base, "B", name), {"xsec_flat": closure_array("R", name), **xtrue}, closure_meta("R", name))
        save(base / "root" / new_rel("T0B0", "B", name), {"xsec_flat": closure_array("B0", name), **xtrue},
             as_new(closure_meta("B0", name), "B0", "B"))
    for seed in M.C3_SEEDS:
        save(reused_path(base, "C3", f"s{seed}"), {"xsec_flat": c3_array("R", seed), "shape": np.array([NCELL]), **xtrue},
             c3_meta("R", seed))
        save(base / "root" / new_rel("T0B0", "C3", f"s{seed}"),
             {"xsec_flat": c3_array("B0", seed), "shape": np.array([NCELL]), **xtrue}, as_new(c3_meta("B0", seed), "B0", "C3"))
    for cell, B in (("T0R", "R"), ("T0B0", "B0")):
        save(base / "root" / new_rel(cell, "E", "E_sig"), {"xsec_flat": X0.copy(), **xtrue},
             as_new(closure_meta(B, "nominal", signal_only=True), B, "E", signal_only=True))
    for family, name in WITNESSES:
        arrays, meta = load(reused_path(base, family, name))
        save(base / "root" / new_rel("T0R", family, name, witness=True), arrays,
             as_new(meta, "R", family, new_code=(family == "C3")))
    write_records(base)


def write_records(base: Path) -> None:
    """The committed pins, in a stand-in repository: FD-STAB's SHA256SUMS, s5e's INVENTORY and the HPSS manifest."""
    fd = base / "fd"
    lines = [f"{M.sha256_bytes(p.read_bytes())}  {p.relative_to(fd).as_posix()}" for p in sorted(fd.rglob("*.npz"))]
    lines.append(f"{'0' * 64}  runs/B2/stability/stab_B2_b-_j1.npz")  # another candidate's product: not ours
    c3 = [f"{M.sha256_bytes(p.read_bytes())}  {M.C3_DIR}/{p.name}" for p in sorted((base / "c3").glob("*.npz"))]
    for rel, text in ((M.FD_SUMS, lines), (M.C3_INVENTORY, c3 + [f"{'1' * 64}  /elsewhere/x.npz"]), (M.C3_F0B, c3)):
        (base / "repo" / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / "repo" / rel).write_text("\n".join(text) + "\n")


_TEMPLATE = None


_TEMPLATE_DIGEST = None


def tree_digest(base: Path) -> str:
    d = hashlib.sha256()
    for p in sorted(base.rglob("*")):
        if p.is_file():
            d.update(p.relative_to(base).as_posix().encode() + b"\0" + p.read_bytes())
    return d.hexdigest()


def link_products(src, dst):
    """A test's copy shares the template's product files (hard links); every other file is copied. ``Fx.change``
    unlinks before it writes, and tearDownModule checks that no test wrote through a link."""
    if src.endswith(".npz"):
        os.link(src, dst)
    else:
        shutil.copy2(src, dst)


def setUpModule():
    global _TEMPLATE, _TEMPLATE_DIGEST
    _TEMPLATE = tempfile.TemporaryDirectory(prefix="fs4t")
    build_template(Path(_TEMPLATE.name))
    _TEMPLATE_DIGEST = tree_digest(Path(_TEMPLATE.name))


def tearDownModule():
    changed = tree_digest(Path(_TEMPLATE.name)) != _TEMPLATE_DIGEST
    _TEMPLATE.cleanup()
    if changed:
        raise RuntimeError("a test changed the shared template: its results cannot be trusted")


class Fx:
    """A private copy of the template, with helpers to change one product and to build the manifest."""

    def __init__(self, case: unittest.TestCase):
        tmp = tempfile.TemporaryDirectory(prefix="fs4c")
        case.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "fx"
        shutil.copytree(_TEMPLATE.name, self.base, copy_function=link_products)
        self.root, self.repo, self.fd, self.c3 = (self.base / d for d in ("root", "repo", "fd", "c3"))

    def reused(self, family, name) -> Path:
        return reused_path(self.base, family, name)

    def new(self, cell, family, name, witness=False) -> Path:
        return self.root / new_rel(cell, family, name, witness)

    def change(self, path: Path, meta=None, arrays=None) -> None:
        a, m = load(path)
        if meta:
            meta(m)
        if arrays:
            arrays(a)
        path.unlink()
        save(path, a, m)

    def resum(self) -> None:
        write_records(self.base)

    def lines(self, smoke=False, witnesses=WITNESSES, extra=(), flag_e_bkg=True) -> list:
        out = []

        def add(cell, family, name, role="", witness=False):
            rel = new_rel(cell, family, name, witness)
            reuses = str(self.reused(family, name)) if witness else ""
            out.append("\t".join([cell, family, name, role, "fs4_" + rel.rsplit("/", 1)[1][:-4] + ("_w" if witness else ""),
                                  rel, reuses]))

        for family, name in witnesses:
            add("T0R", family, name, "witness;E_bkg" if family == "B" and flag_e_bkg else "witness", witness=True)
        add("T0R", "E", "E_sig", "E_sig")
        add("T0B0", "E", "E_sig", "E_sig")
        if smoke:
            add("T0B0", "S", "j1")
        else:
            for j in JITS:
                add("T0B0", "S", s_name(j))
            for name in CLOSURES:
                add("T0B0", "B", name, "E_bkg" if name == "nominal" and flag_e_bkg else "")
            for seed in M.C3_SEEDS:
                add("T0B0", "C3", f"s{seed}")
        return out + list(extra)

    def products_file(self, **kw) -> Path:
        p = self.root / "products.tsv"
        p.write_text("# cell\tfamily\tname\trole\ttask_id\trelpath\treuses\n" + "\n".join(self.lines(**kw)) + "\n")
        return p

    def manifest(self, mode="full", **kw) -> dict:
        products = M.read_products(self.products_file(smoke=(mode == "smoke"), **kw))
        return M.build(self.root, products, mode, self.repo, fd_root=str(self.fd), c3_dir=str(self.c3))


def staged():
    return R.add_ratios(R.staged_map(RELOC, PINS), RATIO_RELOC)


def row(man, cell, family, name):
    return next(r for r in man["rows"] if r["key"] == [cell, family, name])


def witness(man, family):
    return next(w for w in man["witnesses"] if w["family"] == family)


class Base(unittest.TestCase):
    maxDiff = None

    def fx(self) -> Fx:
        return Fx(self)


# ------------------------------------------------------------------------------------------------ W4: the rows
class T1Rows(Base):
    def test_the_full_manifest_has_one_row_per_product_and_credits_the_three_families(self):
        man = self.fx().manifest()
        self.assertEqual((man["verdict"], man["refusals"], man["missing"]), ("BUILT", [], []))
        want = {"S": 52, "B": 18, "C3": 40, "E": 1}
        self.assertEqual(man["counts"], {"T0R": want, "T0B0": want})
        self.assertEqual(len(man["rows"]), 222)
        self.assertEqual(sorted((w["family"], w["name"], w["equal"]) for w in man["witnesses"]),
                         [("B", "nominal", True), ("C3", "s800000", True), ("C3", "s800004", True), ("S", "j1", True),
                          ("S", "j4", True)])
        self.assertEqual([w["name"] for w in man["witnesses"] if w["e_bkg"]], ["nominal"])
        self.assertEqual(len(man["rows"]) - 110 + len(man["witnesses"]), 117)  # the new products
        self.assertEqual({f: (v["source"], v["credited"], v["fallback_required"], v["rows"]) for f, v in man["families"].items()},
                         {"S": ("reused", True, False, 52), "B": ("reused", True, False, 18), "C3": ("reused", True, False, 40)})
        self.assertEqual(sum(p["match"] for p in man["pairs"]), 111)
        self.assertEqual({r["origin"] for r in man["rows"] if r["cell"] == "T0R" and r["family"] != "E"}, {"reused"})
        self.assertEqual(row(man, "T0B0", "B", "nominal")["role"], "E_bkg")

    def test_the_b_factor_is_code_sha256_candidate_and_never_config(self):
        f = self.fx()
        man = f.manifest()
        _, meta = load(f.new("T0B0", "S", "j3"))
        self.assertEqual(meta["config"], "R")  # the trap: argparse accepts nothing else, B0 products included
        self.assertEqual({r["B"] for r in man["rows"] if r["cell"] == "T0B0"}, {"B0"})
        self.assertEqual({r["B"] for r in man["rows"] if r["cell"] == "T0R"}, {"R"})
        self.assertEqual(row(man, "T0B0", "S", "j3")["T"], "T0")

    def test_a_product_whose_candidate_is_not_its_cells_refuses(self):
        f = self.fx()
        f.change(f.new("T0B0", "S", "j3"), meta=lambda m: m["code_sha256"].update(candidate="R"))
        man = f.manifest()
        self.assertEqual(man["verdict"], "STOP")
        self.assertTrue(any(r.startswith("T0B0/S/j3: code_sha256.candidate is 'R'") for r in man["refusals"]), man["refusals"])

    def test_a_row_carries_its_products_meta_fields(self):
        f = self.fx()
        r = row(f.manifest(), "T0B0", "B", "W2")
        _, meta = load(f.new("T0B0", "B", "W2"))
        self.assertEqual(r["sha256"], M.sha256_bytes(f.new("T0B0", "B", "W2").read_bytes()))
        self.assertEqual(r["inputs"], {"input_npz_sha256": NPZ_SHA, "bkg_dump_sha256": BKG_SHA})
        self.assertEqual(r["truth"], {"hypothesis_sha256": meta["hypothesis"]["sha256"],
                                      "alternative": {"sha256": meta["alternative"]["sha256"], "truth": "ratio_nd", "amplitude": 1.0}})
        self.assertEqual((r["split"], r["pseudo_seed"], r["jitter_seed"]),
                         ({"split_key": 77002, "fixed_split_seed": None}, probe.CLOSURE_SEED, None))
        self.assertEqual((r["writer_schema"], r["entry"], r["code_sha256"]),
                         ("s5p-null-experiment/1", "probe-closure", meta["code_sha256"]))
        self.assertEqual(r["writer"], ["s5c_unfold.py", "s5e_candidate.py", "s5n_pseudo.py", "s5p_nullexp.py"])
        s = row(f.manifest(), "T0R", "S", "j9")
        self.assertEqual((s["jitter_seed"], s["pseudo_seed"], s["truth"]["eavail_ratio_sha256"], s["origin"], s["fs4"]),
                         (9, probe.STABILITY_PSEUDO_SEED, probe.STABILITY_TRUTH["ratio_sha256"], "reused", None))

    def test_a_name_that_disagrees_with_the_seeds_refuses(self):
        f = self.fx()
        f.change(f.new("T0B0", "C3", "s800007"), meta=lambda m: m.update(pseudo_seed=800008))
        man = f.manifest()
        self.assertTrue(any("T0B0/C3/s800007: named 's800007', but its seeds say 's800008'" in r for r in man["refusals"]),
                        man["refusals"])

    def test_a_product_of_another_writer_refuses(self):
        f = self.fx()
        f.change(f.new("T0B0", "C3", "s800007"), meta=lambda m: m.update(schema="s5p-numerics/1"))
        self.assertTrue(any("T0B0/C3/s800007: writer schema" in r for r in f.manifest()["refusals"]))

    def test_a_new_product_needs_the_wrappers_block(self):
        cases = {
            "no block": (lambda m: m.pop("fs4"), "no meta['fs4'] block"),
            "install": (lambda m: m["fs4"].update(install="R"), "the wrapper installed 'R', not this cell's B0"),
            "install twice": (lambda m: m["fs4"].update(install_calls=2), "install ran 2 times, not once"),
            "install never": (lambda m: m["fs4"].update(install_calls=0), "install ran 0 times, not once"),
            "install count a bool": (lambda m: m["fs4"].update(install_calls=True), "install ran True times, not once"),
            "another schema": (lambda m: m["fs4"].update(schema="fs4-t0-product/0"), "no meta['fs4'] block of schema"),
            "not an object": (lambda m: m.update(fs4=["fs4-t0-product/1"]), "no meta['fs4'] block of schema"),
            "entry": (lambda m: m["fs4"].update(entry="by-hand"), "entry 'by-hand' is not family S's 'probe-stability'"),
            "another family's entry": (lambda m: m["fs4"].update(entry="probe-closure"),
                                       "entry 'probe-closure' is not family S's 'probe-stability'"),
            "refine_fits": (lambda m: m["fs4"].update(refine_fits=None), "the fs4 block's refine_fits is not a list"),
            "opened a string": (lambda m: m["fs4"].update(opened="/stage/bank/cv.npz"), "the fs4 block's opened is not a list"),
            "opened_roots": (lambda m: m["fs4"].update(opened_roots=[BANK, DET]), "the fs4 block's opened_roots is not a dict"),
            "code_sha256": (lambda m: m["fs4"].pop("code_sha256"), "the fs4 block's code_sha256 is not a dict"),
            "signal_only": (lambda m: m["fs4"].update(signal_only=True), "signal_only is True on a row of role ''"),
            "signal_only absent": (lambda m: m["fs4"].pop("signal_only"), "signal_only is None on a row of role ''"),
            "opened": (lambda m: m["fs4"].pop("opened"), "the fs4 block's opened is not a list"),
        }
        for label, (edit, want) in cases.items():
            with self.subTest(label):
                f = self.fx()
                f.change(f.new("T0B0", "S", "j3"), meta=edit)
                man = f.manifest()
                self.assertEqual(man["verdict"], "STOP")
                self.assertTrue(any(r.startswith("T0B0/S/j3: ") and want in r for r in man["refusals"]), man["refusals"])

    def test_a_reused_product_with_the_wrappers_block_refuses(self):
        f = self.fx()
        f.change(f.reused("S", "j9"), meta=lambda m: m.update(fs4=fs4_block("R", "S")))
        f.resum()
        man = f.manifest()
        self.assertTrue(any("T0R/S/j9: a reused product carries the step (iv) wrapper's block" in r for r in man["refusals"]))
        self.assertEqual((man["families"]["S"]["rows"], man["families"]["S"]["credited"]), (51, False))  # incomplete: no credit
        self.assertEqual(man["families"]["C3"]["credited"], True)

    def test_a_missing_product_is_incomplete_not_a_refusal(self):
        f = self.fx()
        f.new("T0B0", "C3", "s800011").unlink()
        man = f.manifest()
        self.assertEqual((man["verdict"], man["refusals"]), ("INCOMPLETE", []))
        self.assertEqual(man["missing"], [str(f.new("T0B0", "C3", "s800011"))])

    def test_a_refusal_reads_stop_even_while_a_product_is_missing(self):
        f = self.fx()
        f.new("T0B0", "C3", "s800011").unlink()
        f.change(f.new("T0B0", "S", "j7"), meta=lambda m: m.update(iters=4))
        man = f.manifest()
        self.assertEqual((man["verdict"], man["missing"]), ("STOP", [str(f.new("T0B0", "C3", "s800011"))]))
        self.assertEqual(man["refusals"], ["pair S/j7: the cells' rows differ in ['settings']"])

    def test_a_truncated_product_refuses(self):
        f = self.fx()
        p = f.new("T0B0", "C3", "s800011")
        data = p.read_bytes()[:100]
        p.unlink()
        p.write_bytes(data)
        man = f.manifest()
        self.assertTrue(any("T0B0/C3/s800011" in r and "not a product" in r for r in man["refusals"]), man["refusals"])

    def test_a_file_that_is_not_a_product_refuses(self):
        cases = {
            "no xsec_flat": (lambda a: a.pop("xsec_flat"), None, "not a product (ValueError: arrays"),
            "meta is a list": (None, [1, 2], "meta is not an object"),
            "no code_sha256": (None, {"schema": "s5n-unfold/1"}, "no code_sha256 in meta"),
        }
        for label, (arrays, meta, want) in cases.items():
            with self.subTest(label):
                f = self.fx()
                p = f.new("T0B0", "C3", "s800011")
                a, m = load(p)
                if arrays:
                    arrays(a)
                p.unlink()
                save(p, a, m if meta is None else meta)
                man = f.manifest()
                self.assertEqual(man["verdict"], "STOP")
                self.assertTrue(any(r.startswith("T0B0/C3/s800011: ") and want in r for r in man["refusals"]), man["refusals"])

    def test_a_reused_product_that_cannot_be_read_refuses_and_a_missing_witness_is_incomplete(self):
        f = self.fx()
        p = f.reused("S", "j9")
        data = p.read_bytes()[:64]
        p.unlink()
        p.write_bytes(data)
        man = f.manifest()
        self.assertEqual(man["verdict"], "STOP")
        self.assertTrue(any(r.startswith("T0R/S: ") and "not a product" in r for r in man["refusals"]), man["refusals"])
        f = self.fx()
        f.new("T0R", "C3", "s800004", witness=True).unlink()
        man = f.manifest()
        self.assertEqual((man["verdict"], man["missing"]), ("INCOMPLETE", [str(f.new("T0R", "C3", "s800004", witness=True))]))
        with self.assertRaises(ValueError):
            M.build(f.root, [], "dry", f.repo)

    def test_a_full_cell_with_a_row_missing_from_the_list_refuses(self):
        f = self.fx()
        lines = [x for x in f.lines() if "\tC3\ts800011\t" not in x]
        (f.root / "p.tsv").write_text("\n".join(lines) + "\n")
        man = M.build(f.root, M.read_products(f.root / "p.tsv"), "full", f.repo, fd_root=str(f.fd), c3_dir=str(f.c3))
        self.assertIn("T0B0/C3: 39 rows, not the declared 40", man["refusals"])

    def test_the_full_list_must_give_t0b0s_nominal_row_the_e_bkg_role(self):
        man = self.fx().manifest(flag_e_bkg=False)
        self.assertEqual(man["refusals"], ["T0B0/B/nominal: the list does not give it the E_bkg role (Q1)"])
        self.assertEqual(man["verdict"], "STOP")


# -------------------------------------------------------------------------------------------- W4: the identity
class T2Identity(Base):
    def test_the_identity_ignores_cell_factors_and_run_fields(self):
        r, b0 = s_meta("R", 5), as_new(s_meta("B0", 5), "B0", "S", new_code=True)
        self.assertNotEqual(r["code_sha256"], b0["code_sha256"])
        self.assertNotEqual(r["refinement"], b0["refinement"])
        self.assertEqual(M.row_identity(r), M.row_identity(b0))
        self.assertEqual(M.row_identity(c3_meta("R", 800001)), M.row_identity(c3_meta("B0", 800001)))

    def test_the_identity_moves_with_each_of_q3s_fields(self):
        edits = {
            "experiment": lambda m: m["experiment"].update(expected_signal=5000.25),
            "split_key": lambda m: m.update(split_key=77003),
            "pseudo_seed": lambda m: m.update(pseudo_seed=991001),
            "jitter_seed": lambda m: m.update(jitter_seed=3),
            "input npz digest": lambda m: m.update(input_npz_sha256="d" * 64),
            "bkg digest": lambda m: m.update(bkg_dump_sha256="d" * 64),
            "hypothesis sha256": lambda m: m["hypothesis"].update(sha256="d" * 64),
            "alternative sha256": lambda m: m["alternative"].update(sha256="d" * 64),
            "alternative truth": lambda m: m["alternative"].update(truth="cond_ratio"),
            "alternative amplitude": lambda m: m["alternative"].update(amplitude=0.5),
        }
        base = M.row_identity(closure_meta("R", "W2"))
        for label, edit in edits.items():
            with self.subTest(label):
                m = closure_meta("R", "W2")
                edit(m)
                self.assertNotEqual(M.row_identity(m), base)
        s = s_meta("R", 5)
        for label, edit in {"truth": lambda m: m.update(truth="nominal"), "amplitude": lambda m: m.update(amplitude=0.5),
                            "eavail ratio sha256": lambda m: m.update(eavail_ratio_sha256="d" * 64)}.items():
            with self.subTest(label):
                m = s_meta("R", 5)
                edit(m)
                self.assertNotEqual(M.row_identity(m), M.row_identity(s))

    def test_identities_are_unique_in_a_cell_except_the_determinism_pair_which_is_equal(self):
        man = self.fx().manifest()
        for cell in M.CELLS:
            ids = {}
            for r in man["rows"]:
                if r["cell"] == cell:
                    ids.setdefault(r["row_identity"], []).append((r["family"], r["name"]))
            shared = sorted(sorted(v) for v in ids.values() if len(v) > 1)
            self.assertEqual(shared, [[("B", "A7_mnvtune"), ("B", "nominal")]])
            self.assertEqual(len(ids), 110)
        self.assertEqual(M.identity_clashes(man["rows"]), [])

    def test_two_rows_with_one_identity_refuse(self):
        f = self.fx()
        _, w2 = load(f.new("T0B0", "B", "W2"))

        def as_w2(m):
            m["alternative"] = w2["alternative"]

        f.change(f.new("T0B0", "B", "W3"), meta=as_w2)
        man = f.manifest()
        self.assertIn("T0B0: one row identity on [('B', 'W2'), ('B', 'W3')]", man["refusals"])

    def test_a_determinism_pair_with_two_identities_refuses(self):
        f = self.fx()
        for cell, path in (("T0B0", f.new("T0B0", "B", "A7_mnvtune")), ("T0R", f.reused("B", "A7_mnvtune"))):
            f.change(path, meta=lambda m: m["experiment"].update(expected_signal=1.0))
        f.resum()
        man = f.manifest()
        for cell in M.CELLS:
            self.assertIn(f"{cell}: the determinism pair ('nominal', 'A7_mnvtune') has two row identities", man["refusals"])

    def test_a_non_finite_identity_field_refuses(self):
        m = s_meta("R", 5)
        m["experiment"]["expected_signal"] = float("nan")
        with self.assertRaisesRegex(M.Refusal, "non-finite"):
            M.row_identity(m)


# --------------------------------------------------------------------------------------------- W4: the pairing
class T3Pairing(Base):
    EDITS = {
        "inputs": (lambda m: m.update(bkg_dump_sha256="d" * 64), ["row_identity", "inputs"]),
        "truth": (lambda m: m.update(amplitude=0.5), ["row_identity", "truth"]),
        "split_key": (lambda m: m.update(split_key=1), ["row_identity", "split"]),
        "fixed_split_seed": (lambda m: m.update(fixed_split_seed=990001), ["split"]),
        "experiment": (lambda m: m["experiment"].update(n_half_a=999), ["row_identity"]),
        "iters": (lambda m: m.update(iters=4), ["settings"]),
        "estimator_seed": (lambda m: m.update(estimator_seed=43), ["settings"]),
        "bootstrap_seed": (lambda m: m.update(bootstrap_seed=1), ["settings"]),
        "construction": (lambda m: m.update(construction="data"), ["settings"]),
    }

    def test_a_partner_that_differs_outside_the_cell_factors_refuses(self):
        for label, (edit, differ) in self.EDITS.items():
            with self.subTest(label):
                f = self.fx()
                f.change(f.new("T0B0", "S", "j7"), meta=edit)
                man = f.manifest()
                self.assertEqual(man["verdict"], "STOP")
                self.assertIn(f"pair S/j7: the cells' rows differ in {differ}", man["refusals"])
                self.assertEqual((man["families"]["S"]["credited"], man["families"]["S"]["fallback_required"]), (False, True))
                self.assertEqual(man["families"]["S"]["why"], ["rows that do not match the new cell's: ['j7']"])
                self.assertEqual(man["families"]["C3"]["credited"], True)

    def test_pair_mismatch_names_each_paired_field(self):
        a = row(self.fx().manifest(), "T0R", "S", "j7")
        fields = ("row_identity", "inputs", "truth", "split", "pseudo_seed", "jitter_seed", "writer_schema", "settings")
        for field in fields:
            with self.subTest(field):
                b = dict(a, **{field: "something else"})
                self.assertEqual(M.pair_mismatch(a, b), [field])
        self.assertEqual(M.PAIRED_FIELDS, fields)

    def test_every_setting_of_each_writer_is_held_equal_across_the_cells(self):
        settings = {
            "S": ("iters", "estimator_seed", "bootstrap_seed", "construction", "capacity", "jitter_mode", "coords"),
            "B": ("iters", "estimator_seed", "capacity", "development", "nuisance_draw", "detector_bands", "model_bands"),
            "C3": ("iters", "estimator_seed", "bootstrap_seed", "bkg_mode", "no_background", "prior_matches_truth",
                   "permute_seed", "data"),
        }
        metas = {"S": lambda B: s_meta(B, 5), "B": lambda B: closure_meta(B, "W2"), "C3": lambda B: c3_meta(B, 800001)}
        names = {"S": "j5", "B": "W2", "C3": "s800001"}

        def as_row(cell, family, meta):
            product = {"path": "/x.npz", "sha256": "0" * 64, "arrays": {}, "finite": True, "meta": meta}
            return M.make_row(cell, family, names[family], "", product, "reused")

        for family, keys in settings.items():
            a = as_row("T0R", family, metas[family]("R"))
            self.assertEqual(M.pair_mismatch(a, as_row("T0B0", family, metas[family]("B0"))), [])
            for key in keys:
                with self.subTest(family=family, key=key):
                    meta = metas[family]("B0")
                    meta[key] = "something else"
                    self.assertEqual(M.pair_mismatch(a, as_row("T0B0", family, meta)), ["settings"])
            with self.subTest(family=family, iters="5.0"):  # the int 5 and the float 5.0 are two settings
                meta = dict(metas[family]("B0"), iters=5.0)
                self.assertEqual(meta["iters"], metas[family]("R")["iters"])  # equal, to Python
                self.assertEqual(M.pair_mismatch(a, as_row("T0B0", family, meta)), ["settings"])
        c3 = dict(c3_meta("B0", 800001), no_background=0)  # False and 0 likewise
        self.assertEqual(M.pair_mismatch(as_row("T0R", "C3", c3_meta("R", 800001)), as_row("T0B0", "C3", c3)), ["settings"])
        self.assertEqual((M.same(1, 1.0), M.same(1, True), M.same(0, False), M.same(1.0, 1.0), M.same([1], [1])),
                         (False, False, False, True, True))

    def test_a_writer_schema_difference_is_a_pair_mismatch(self):
        f = self.fx()
        a, b = row(f.manifest(), "T0R", "S", "j7"), row(f.manifest(), "T0B0", "S", "j7")
        self.assertEqual(M.pair_mismatch(a, dict(b, writer_schema="s5n-unfold/1")), ["writer_schema"])

    def test_cell_factor_and_code_differences_pair(self):
        man = self.fx().manifest()
        a, b = row(man, "T0R", "S", "j7"), row(man, "T0B0", "S", "j7")
        self.assertNotEqual((a["B"], a["code_sha256"], a["refinement"]), (b["B"], b["code_sha256"], b["refinement"]))
        self.assertEqual(M.pair_mismatch(a, b), [])
        p = next(p for p in man["pairs"] if (p["family"], p["name"]) == ("S", "j7"))
        self.assertEqual((p["match"], p["code_sha256_equal"], p["partner_origin"]), (True, False, "reused"))

    def test_a_row_without_a_partner_refuses_in_full(self):
        f = self.fx()
        f.reused("C3", "s800020").unlink()
        man = f.manifest()
        self.assertEqual(man["verdict"], "INCOMPLETE")  # the reused product is missing: nothing is credited on it
        f2 = self.fx()
        lines = [x for x in f2.lines() if not x.startswith("T0R\tE\t")]
        (f2.root / "p.tsv").write_text("\n".join(lines) + "\n")
        man = M.build(f2.root, M.read_products(f2.root / "p.tsv"), "full", f2.repo, fd_root=str(f2.fd), c3_dir=str(f2.c3))
        self.assertIn("T0B0/E/E_sig: no (T0,R) partner", man["refusals"])
        self.assertIn("T0R/E: 0 rows, not the declared 1", man["refusals"])  # each cell's completeness is its own
        self.assertEqual(len(man["refusals"]), 2)


# ---------------------------------------------------------------------------------------------- W4: the credit
class T4Credit(Base):
    def test_a_reused_product_whose_sha256_is_not_its_pin_is_not_credited(self):
        f = self.fx()
        f.change(f.reused("S", "j9"), meta=lambda m: m.update(seconds_unfold=1.0))  # other bytes, the same row
        man = f.manifest()
        self.assertEqual((man["verdict"], man["refusals"]), ("BUILT", []))
        r = row(man, "T0R", "S", "j9")
        self.assertEqual((r["sha256_is_pinned"], r["sha256"] == r["pin"]["sha256"]), (False, False))
        self.assertEqual(man["families"]["S"], {**man["families"]["S"], "credited": False, "fallback_required": True,
                                                "why": ["sha256 not the committed pin: ['j9']"]})
        self.assertEqual((man["families"]["B"]["credited"], man["families"]["C3"]["credited"]), (True, True))
        self.assertEqual(row(man, "T0R", "S", "j10")["sha256_is_pinned"], True)

    def test_a_c3_product_needs_both_committed_records(self):
        for record in (M.C3_INVENTORY, M.C3_F0B):
            with self.subTest(record=record.rsplit("/", 1)[1]):
                f = self.fx()
                p = f.repo / record
                key = f"{M.C3_DIR}/nominal_a0_s800003.npz"
                lines = [(("f" * 64) + "  " + key) if x.endswith(key) else x for x in p.read_text().splitlines()]
                p.write_text("\n".join(lines) + "\n")
                man = f.manifest()
                r = row(man, "T0R", "C3", "s800003")
                self.assertEqual((r["sha256_is_pinned"], r["pin"]["sha256"]), (False, None))
                self.assertEqual((man["families"]["C3"]["credited"], man["families"]["C3"]["why"]),
                                 (False, ["sha256 not the committed pin: ['s800003']"]))
        f = self.fx()
        p = f.repo / M.C3_F0B
        p.write_text("\n".join(x for x in p.read_text().splitlines() if "s800003" not in x) + "\n")
        self.assertEqual(f.manifest()["families"]["C3"]["credited"], False)

    def test_an_unequal_witness_sends_its_family_to_the_fallback(self):
        f = self.fx()
        f.change(f.new("T0R", "C3", "s800000", witness=True), arrays=lambda a: a["xsec_flat"].__setitem__(3, a["xsec_flat"][3] * 1.5))
        man = f.manifest()
        self.assertEqual((man["verdict"], man["refusals"]), ("BUILT", []))
        self.assertEqual({k: man["families"]["C3"][k] for k in ("credited", "fallback_required", "witness_equal", "why")},
                         {"credited": False, "fallback_required": True, "witness_equal": False, "why": ["witness unequal: ['s800000']"]})
        self.assertEqual(witness(man, "C3")["arrays_differ"], ["xsec_flat"])
        self.assertEqual((man["families"]["S"]["credited"], man["families"]["B"]["credited"]), (True, True))

    def test_a_family_with_no_witness_is_not_credited(self):
        man = self.fx().manifest(witnesses=(("S", "j1"), ("C3", "s800000")))
        self.assertEqual((man["families"]["B"]["credited"], man["families"]["B"]["why"]), (False, ["no witness rerun"]))
        self.assertEqual(man["families"]["S"]["credited"], True)

    def test_every_witness_of_a_family_must_be_equal(self):
        f = self.fx()
        f.change(f.new("T0R", "S", "j4", witness=True), arrays=lambda a: a["xsec_flat"].__setitem__(0, 9.0))
        man = f.manifest()
        self.assertEqual((man["families"]["S"]["credited"], man["families"]["S"]["why"]), (False, ["witness unequal: ['j4']"]))
        self.assertEqual((man["families"]["C3"]["credited"], man["families"]["C3"]["witnesses"]), (True, ["s800000", "s800004"]))
        self.assertEqual(man["families"]["S"]["witnesses"], ["j1", "j4"])

    def test_a_witness_must_name_a_committed_reused_product_of_its_family_and_name(self):
        f = self.fx()
        bad = "\t".join(["T0R", "S", "j1", "witness", "w", new_rel("T0R", "S", "j1", True), str(f.reused("C3", "s800000"))])
        man = f.manifest(witnesses=NOT_S, extra=[bad])
        self.assertTrue(any(r.startswith("witness S/j1: ") and "is not a committed reused S product" in r for r in man["refusals"]))
        f = self.fx()
        bad = "\t".join(["T0R", "S", "j1", "witness", "w", new_rel("T0R", "S", "j1", True), str(f.reused("S", "j2"))])
        man = f.manifest(witnesses=NOT_S, extra=[bad])
        self.assertIn("witness S/j1: named 'j1', but it reruns the reused product 'j2'", man["refusals"])

    def test_fallback_rows_replace_the_reused_family_which_is_then_not_read(self):
        f = self.fx()
        extra = []
        for j in JITS:
            a, m = load(f.reused("S", s_name(j)))
            rel = new_rel("T0R", "S", s_name(j))
            save(f.root / rel, a, as_new(m, "R", "S"))
            extra.append("\t".join(["T0R", "S", s_name(j), "", "fs4_fb_" + s_name(j), rel, ""]))
        shutil.rmtree(f.fd / "runs/control/stability")  # were it read, the manifest would be INCOMPLETE
        man = f.manifest(witnesses=NOT_S, extra=extra)
        self.assertEqual((man["verdict"], man["refusals"]), ("BUILT", []))
        self.assertEqual(man["families"]["S"], {"source": "rerun", "credited": None, "rows": 52})
        self.assertEqual({r["origin"] for r in man["rows"] if r["cell"] == "T0R" and r["family"] == "S"}, {"new"})
        self.assertEqual(sum(p["match"] for p in man["pairs"]), 111)

    def test_the_smoke_manifest_reads_only_the_witnessed_reused_products_and_credits_nothing(self):
        f = self.fx()
        for name in ("j2", "j30", "base"):
            f.reused("S", name).unlink()  # the smoke does not read them
        man = f.manifest("smoke")
        self.assertEqual((man["verdict"], man["refusals"], man["missing"]), ("BUILT", [], []))
        self.assertEqual(man["counts"], {"T0R": {"S": 2, "B": 1, "C3": 2, "E": 1}, "T0B0": {"S": 1, "B": 0, "C3": 0, "E": 1}})
        self.assertEqual(len(man["witnesses"]) + sum(r["origin"] == "new" for r in man["rows"]), 8)
        self.assertEqual({f_: (v["credited"], v["witness_equal"]) for f_, v in man["families"].items()},
                         {"S": (None, True), "B": (None, True), "C3": (None, True)})
        self.assertEqual(sorted((p["family"], p["name"], p["match"]) for p in man["pairs"]),
                         [("E", "E_sig", True), ("S", "j1", True)])

    def test_the_committed_records_must_name_the_declared_counts(self):
        f = self.fx()
        p = f.repo / M.FD_SUMS
        p.write_text("\n".join(x for x in p.read_text().splitlines() if "_j17.npz" not in x) + "\n")
        with self.assertRaisesRegex(M.Refusal, "name 51 reused S products, not 52"):
            f.manifest()
        f = self.fx()
        p = f.repo / M.FD_SUMS
        p.write_text(p.read_text() + "\n\n")  # blank lines are not entries
        self.assertEqual(f.manifest()["verdict"], "BUILT")
        p.write_text(p.read_text() + "not a sum line\n")
        with self.assertRaisesRegex(M.Refusal, "not a sha256sum line"):
            f.manifest()
        f = self.fx()
        p = f.repo / M.FD_SUMS
        p.write_text(p.read_text() + p.read_text().splitlines()[0] + "\n")
        with self.assertRaisesRegex(M.Refusal, "is listed twice"):
            f.manifest()

    def test_the_fd_stab_root_is_the_committed_fd_stab_queues_own(self):
        queue = REPO / M.STATE / "5d-community-20261024/fd/receipts-stab-a1r/connect/queue.tsv"
        outs = set()
        for line in queue.read_text().splitlines():
            cols = line.split("\t")
            if "--out" in cols and "control" in cols[cols.index("--out") + 1].split("/"):
                outs.add(cols[cols.index("--out") + 1])
        self.assertEqual(len(outs), 19)  # stability, and the 18 closures
        self.assertEqual({o.split("/runs/control/")[0] for o in outs}, {M.FD_ROOT})
        pins = M.reused_pins(REPO)
        self.assertEqual({str(Path(p).parent) for fam in "SB" for p in pins[fam]}, outs)

    def test_the_real_committed_records_name_52_18_and_40(self):
        pins = M.reused_pins(REPO)
        self.assertEqual({f: len(v) for f, v in pins.items()}, {"S": 52, "B": 18, "C3": 40})
        self.assertTrue(all(M._HEX.match(v["sha256"]) for fam in pins.values() for v in fam.values()))
        self.assertEqual(sorted({Path(p).parent.name for p in pins["B"]}), sorted(CLOSURES))
        self.assertEqual(M.expected_names(pins)["B"], sorted(CLOSURES))
        self.assertTrue(all(p.startswith(M.FD_ROOT + "/runs/control/") for fam in "SB" for p in pins[fam]))
        self.assertEqual(sorted(pins["C3"])[0], f"{M.C3_DIR}/nominal_a0_s800000.npz")
        self.assertEqual(pins["C3"][f"{M.C3_DIR}/nominal_a0_s800000.npz"]["sha256"][:8], "f4f236b7")  # spec §1


# ------------------------------------------------------------------------------------------ W4: the witness (Q2)
class T5Witness(Base):
    def pair(self, family="S", name="j1"):
        f = self.fx()
        return f, f.new("T0R", family, name, witness=True), f.reused(family, name)

    def compare(self, new, old):
        return M.compare_witness(M.read_product(new), M.read_product(old))

    def test_an_array_that_differs_in_one_element_fails(self):
        for array in ("xsec_flat", "xtrue_flat", "shape"):
            with self.subTest(array):
                f, new, old = self.pair()

                def bump(a, array=array):
                    a[array] = a[array].copy()
                    a[array][-1] = a[array][-1] + 1
                f.change(new, arrays=bump)
                c = self.compare(new, old)
                self.assertEqual((c["equal"], c["arrays_differ"], c["meta_differ"]), (False, [array], []))
                self.assertEqual(c["arrays_compared"], ["shape", "xsec_flat", "xtrue_flat"])

    def test_dtype_shape_sign_of_zero_and_a_missing_array_fail(self):
        edits = {
            "dtype": lambda a: a.update(xsec_flat=a["xsec_flat"].view(np.int64)),  # the same bytes
            "shape": lambda a: a.update(xsec_flat=a["xsec_flat"].reshape(2, -1)),
            "missing": lambda a: a.pop("xtrue_flat"),
            "extra": lambda a: a.update(more=np.zeros(2)),
        }
        for label, edit in edits.items():
            with self.subTest(label):
                f, new, old = self.pair()
                f.change(new, arrays=edit)
                self.assertFalse(self.compare(new, old)["equal"])
        f, new, old = self.pair()
        f.change(old, arrays=lambda a: a["xsec_flat"].__setitem__(0, 0.0))
        f.change(new, arrays=lambda a: a["xsec_flat"].__setitem__(0, -0.0))
        a, b = load(new)[0]["xsec_flat"], load(old)[0]["xsec_flat"]
        self.assertTrue(np.array_equal(a, b))  # value-equal; the witness is bitwise
        self.assertEqual(self.compare(new, old)["arrays_differ"], ["xsec_flat"])

    def test_run_only_fields_and_the_wrappers_block_do_not_fail_it(self):
        f, new, old = self.pair()
        n, o = load(new)[1], load(old)[1]
        differing = sorted(k for k in set(n) | set(o) if n.get(k) != o.get(k))
        self.assertEqual(differing, ["fs4", "refinement", "seconds_load", "seconds_unfold", "slurm_job", "slurm_step"])
        self.assertEqual({k for k in n["refinement"] if n["refinement"][k] != o["refinement"][k]}, {"seconds"})
        c = self.compare(new, old)
        self.assertEqual((c["equal"], c["arrays_differ"], c["meta_differ"]), (True, [], []))
        self.assertEqual(c["excluded"], ["slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "refinement.seconds",
                                         "code_sha256", "stability_probe.code_sha256", "fs4"])
        self.assertEqual(c["named_but_absent"], ["output paths", "host names"])

    def test_a_code_digest_difference_with_equal_arrays_passes_and_is_recorded(self):
        f, new, old = self.pair("C3", "s800000")  # s5e's products predate today's s5n_pseudo.py
        c = self.compare(new, old)
        self.assertEqual((c["equal"], c["code_sha256"]["equal"]), (True, False))
        self.assertNotEqual(c["code_sha256"]["new"]["s5n_pseudo.py"], c["code_sha256"]["reused"]["s5n_pseudo.py"])
        f, new, old = self.pair()
        f.change(new, meta=lambda m: m["stability_probe"].update(code_sha256=h("the probe today")))
        c = self.compare(new, old)
        self.assertEqual((c["equal"], c["code_sha256"]["equal"]), (True, False))
        self.assertEqual((c["code_sha256"]["probe_new"], c["code_sha256"]["probe_reused"]), (h("the probe today"), h("probe")))
        f, new, old = self.pair("B", "nominal")
        self.assertEqual(self.compare(new, old)["code_sha256"]["equal"], True)

    def test_the_cell_factors_inside_code_sha256_are_compared(self):
        for key, value in (("candidate", "B0"), ("candidate_refine_override", {})):
            with self.subTest(key):
                f, new, old = self.pair()
                f.change(new, meta=lambda m, key=key, value=value: m["code_sha256"].update({key: value}))
                c = self.compare(new, old)
                self.assertEqual(c["equal"], False)
                self.assertEqual(len(c["meta_differ"]) > 0 and all(d.startswith(f"code_sha256.{key}") for d in c["meta_differ"]), True)

    def test_any_other_meta_difference_fails(self):
        edits = {
            "threads": lambda m: m.update(threads=16),
            "estimator_params.num_threads": lambda m: m["estimator_params"].update(num_threads=16),
            "refinement.refined_sum": lambda m: m["refinement"].update(refined_sum=4000.75),
            "refinement.classifier_params.n_jobs": lambda m: m["refinement"]["classifier_params"].update(n_jobs=16),
            "stability_probe.fits": lambda m: m["stability_probe"].update(fits=[]),
            "experiment.expected_signal": lambda m: m["experiment"].update(expected_signal=1.0),
            "input_npz_sha256": lambda m: m.update(input_npz_sha256="d" * 64),
            "hostname": lambda m: m.update(hostname="nid001"),  # a key on one side only, not on the closed list
            "seconds_total": lambda m: m.update(seconds_total=3.0),
        }
        for path, edit in edits.items():
            with self.subTest(path):
                f, new, old = self.pair()
                f.change(new, meta=edit)
                c = self.compare(new, old)
                self.assertEqual((c["equal"], c["meta_differ"], c["arrays_differ"]), (False, [path], []))
        f, new, old = self.pair()
        f.change(new, meta=lambda m: m.pop("jitter_mode"))
        self.assertEqual(self.compare(new, old)["meta_differ"], ["jitter_mode"])

    def test_a_meta_value_of_another_type_fails(self):
        """Q2: every meta field equal. 32 and 32.0, or True and 1, compare equal in Python and are not equal here."""
        cases = {
            ("S", "j1"): (lambda m: m.update(threads=32.0), "threads"),
            ("B", "nominal"): (lambda m: m["development"].update(expectation=1), "development.expectation"),
            ("C3", "s800000"): (lambda m: m.update(no_background=0), "no_background"),
        }
        for (family, name), (edit, path) in cases.items():
            with self.subTest(path):
                f, new, old = self.pair(family, name)
                a = load(new)[1]
                f.change(new, meta=edit)
                changed = load(new)[1]
                self.assertEqual({k for k in changed if changed[k] != a[k]}, set())  # equal by ==, to Python
                self.assertEqual(self.compare(new, old)["meta_differ"], [path])

    def test_the_manifest_records_each_witness_compare(self):
        f = self.fx()
        f.change(f.new("T0R", "B", "nominal", witness=True), meta=lambda m: m.update(iters=4))
        man = f.manifest(witnesses=(("S", "j1"), ("B", "nominal"), ("C3", "s800000")))
        w = witness(man, "B")
        self.assertEqual((w["equal"], w["meta_differ"], w["reuses"], w["reused_sha256"]),
                         (False, ["iters"], str(f.reused("B", "nominal")), M.sha256_bytes(f.reused("B", "nominal").read_bytes())))
        self.assertEqual(man["families"]["B"]["credited"], False)
        self.assertEqual(witness(man, "S")["equal"], True)


# --------------------------------------------------------------------------------------------- W4: the reading
class T6Reading(Base):
    def test_without_o_noatime_nothing_under_pscratch_or_global_is_opened(self):
        with mock.patch.object(M.os, "O_NOATIME", None, create=True), \
                mock.patch.object(M.os, "open", side_effect=AssertionError("opened")) as op:
            for p in ("/pscratch/sd/j/x/runs/a.npz", "/global/cfs/cdirs/x/a.npz"):
                with self.assertRaisesRegex(M.Refusal, "no O_NOATIME"):
                    M.read_bytes(p)
            self.assertEqual(op.call_count, 0)

    def test_the_open_carries_o_noatime_and_o_nofollow_where_the_platform_has_them(self):
        f = self.fx()
        p = f.reused("S", "j1")
        real, seen = os.open, []

        def spy(path, flags, *a):
            seen.append((path, flags))
            return real(path, flags & ~0x40000, *a)

        with mock.patch.object(M.os, "O_NOATIME", 0x40000, create=True), mock.patch.object(M.os, "open", spy):
            data = M.read_bytes(p)
        self.assertEqual(data, p.read_bytes())
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][1] & 0x40000, 0x40000)
        self.assertEqual(seen[0][1] & os.O_NOFOLLOW, os.O_NOFOLLOW)
        self.assertEqual(seen[0][1] & (os.O_WRONLY | os.O_RDWR), 0)

    def test_a_refused_open_is_not_retried_plainly(self):
        f = self.fx()
        with mock.patch.object(M.os, "O_NOATIME", 0x40000, create=True), \
                mock.patch.object(M.os, "open", side_effect=PermissionError(1, "Operation not permitted")) as op:
            with self.assertRaisesRegex(M.Refusal, "cannot be opened O_NOATIME .*no plain retry"):
                M.read_bytes(f.reused("S", "j1"))
            self.assertEqual(op.call_count, 1)

    def test_a_symlinked_product_is_not_followed(self):
        f = self.fx()
        p = f.new("T0B0", "C3", "s800011")
        target = p.with_name("elsewhere.npz")
        p.rename(target)
        p.symlink_to(target)
        man = f.manifest()
        self.assertTrue(any("T0B0/C3/s800011" in r and "cannot be opened" in r for r in man["refusals"]), man["refusals"])

    def test_read_product_hashes_the_bytes_it_parsed(self):
        f = self.fx()
        p = f.reused("B", "W1")
        got = M.read_product(p)
        self.assertEqual(got["sha256"], hashlib.sha256(p.read_bytes()).hexdigest())
        a, m = load(p)
        self.assertEqual((got["meta"], got["finite"], sorted(got["arrays"])), (m, True, ["xsec_flat", "xtrue_flat"]))
        self.assertEqual(got["arrays"]["xsec_flat"], {"dtype": "float64", "shape": [NCELL],
                                                      "sha256": hashlib.sha256(a["xsec_flat"].tobytes()).hexdigest()})
        f.change(p, arrays=lambda a: a["xtrue_flat"].__setitem__(2, np.inf))
        self.assertEqual(M.read_product(p)["finite"], False)
        other = f.reused("B", "W2")
        f.change(other, arrays=lambda a: a.update(more=np.array([1.0, np.nan]), label=np.array(["x"])))
        self.assertEqual(M.read_product(other)["finite"], False)  # every numeric array, not two named ones
        f.change(other, arrays=lambda a: a.update(more=np.array([1, 2])))
        self.assertEqual(M.read_product(other)["finite"], True)


# ------------------------------------------------------------------------------------------- W4: the list, CLI
class T7ListAndCli(Base):
    GOOD = "T0B0\tS\tj1\t\tt1\truns/T0B0/stability/a.npz\t"

    def read(self, *lines):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "products.tsv"
        p.write_text("\n".join(lines) + "\n")
        return M.read_products(p)

    def test_a_good_list_parses(self):
        rows = self.read("# header", self.GOOD, "T0R\tS\tj1\twitness\tt2\truns/T0R/witness/S/a.npz\t/x/y.npz",
                         "T0B0\tB\tnominal\tE_bkg\tt3\truns/T0B0/closure/nominal/a.npz\t", "T0R\tE\tE_sig\tE_sig\tt4\truns/T0R/esig/a.npz\t",
                         "T0R\tB\tnominal\twitness;E_bkg\tt5\truns/T0R/witness/B/a.npz\t/x/z.npz",
                         "T0B0\tS\tj2\t\tt6\truns/T0B0/stability/b.npz\t")
        self.assertEqual([(r["cell"], r["family"], r["name"], r["role"], r["witness"], r["reuses"]) for r in rows],
                         [("T0B0", "S", "j1", "", False, None), ("T0R", "S", "j1", "", True, "/x/y.npz"),
                          ("T0B0", "B", "nominal", "E_bkg", False, None), ("T0R", "E", "E_sig", "E_sig", False, None),
                          ("T0R", "B", "nominal", "E_bkg", True, "/x/z.npz"), ("T0B0", "S", "j2", "", False, None)])

    def test_a_malformed_list_refuses(self):
        bad = {
            "six columns": "T0B0\tS\tj1\t\tt1\truns/a.npz",
            "an unknown cell": "T1R\tS\tj1\t\tt1\truns/a.npz\t",
            "an unknown family": "T0B0\tC2\tj1\t\tt1\truns/a.npz\t",
            "an unknown role": "T0B0\tS\tj1\tspare\tt1\truns/a.npz\t",
            "no task id": "T0B0\tS\tj1\t\t\truns/a.npz\t",
            "no name": "T0B0\tS\t\t\tt1\truns/a.npz\t",
            "an absolute path": "T0B0\tS\tj1\t\tt1\t/runs/a.npz\t",
            "a path that climbs": "T0B0\tS\tj1\t\tt1\truns/../../a.npz\t",
            "not an npz": "T0B0\tS\tj1\t\tt1\truns/a.json\t",
            "a witness with nothing to rerun": "T0R\tS\tj1\twitness\tt1\truns/a.npz\t",
            "a non-witness that names a reused product": "T0B0\tS\tj1\t\tt1\truns/a.npz\t/x/y.npz",
            "a witness in (T0,B0)": "T0B0\tS\tj1\twitness\tt1\truns/a.npz\t/x/y.npz",
            "a witness of family E": "T0R\tE\tE_sig\twitness\tt1\truns/a.npz\t/x/y.npz",
            "E without its role": "T0R\tE\tE_sig\t\tt1\truns/a.npz\t",
            "E_sig role on a B row": "T0R\tB\tnominal\tE_sig\tt1\truns/a.npz\t",
            "E under another name": "T0R\tE\tnominal\tE_sig\tt1\truns/a.npz\t",
            "E_bkg on (T0,R)'s own row": "T0R\tB\tnominal\tE_bkg\tt1\truns/a.npz\t",
            "E_bkg on an S witness": "T0R\tS\tj1\twitness;E_bkg\tt1\truns/a.npz\t/x/y.npz",
            "E_bkg on the witness of another closure": "T0R\tB\tW1\twitness;E_bkg\tt1\truns/a.npz\t/x/y.npz",
            "two roles beside witness": "T0R\tB\tnominal\twitness;E_bkg;E_sig\tt1\truns/a.npz\t/x/y.npz",
            "witness twice": "T0R\tS\tj1\twitness;witness\tt1\truns/a.npz\t/x/y.npz",
            "E_sig as a witness": "T0R\tE\tE_sig\twitness;E_sig\tt1\truns/a.npz\t/x/y.npz",
            "E_bkg on another closure": "T0B0\tB\tW1\tE_bkg\tt1\truns/a.npz\t",
        }
        for label, line in bad.items():
            with self.subTest(label):
                with self.assertRaises(M.Refusal):
                    self.read(line)
        twice = {
            "the row": self.GOOD.replace("a.npz", "b.npz").replace("t1", "t2"),
            "the path": self.GOOD.replace("j1", "j2").replace("t1", "t2"),
            "the task id": self.GOOD.replace("j1", "j2").replace("a.npz", "b.npz"),
        }
        for label, line in twice.items():
            with self.subTest(twice=label):
                with self.assertRaisesRegex(M.Refusal, "listed twice"):
                    self.read(self.GOOD, line)
        self.assertEqual(len(self.read(self.GOOD, self.GOOD.replace("j1", "j2").replace("a.npz", "b.npz").replace("t1", "t2"))), 2)

    def cli(self, f, mode, *more, smoke_lines=None):
        out = f.root / "read" / f"fs4-manifest-{mode}.json"
        argv = ["build", "--root", str(f.root), "--products", str(f.products_file(smoke=False)), "--mode", mode,
                "--repo", str(f.repo), "--out", str(out), *more]
        buf = io.StringIO()
        with mock.patch.object(M, "FD_ROOT", str(f.fd)), mock.patch.object(M, "C3_DIR", str(f.c3)), \
                redirect_stdout(buf), redirect_stderr(buf):
            rc = M.main(argv)
        return rc, out, buf.getvalue()

    def test_the_cli_builds_the_full_manifest_and_will_not_overwrite_it(self):
        f = self.fx()
        rc, out, said = self.cli(f, "full")
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"], len(doc["rows"])), (0, "BUILT", 222))
        self.assertEqual(json.loads(said.splitlines()[-1])["families"], {"S": True, "B": True, "C3": True})
        self.assertEqual(doc["code_sha256"], {"fs4_manifest.py": M.sha256_bytes((ND / "fs4_manifest.py").read_bytes())})
        self.assertEqual(doc["products_list_sha256"], M.sha256_bytes((f.root / "products.tsv").read_bytes()))
        before = out.read_bytes()
        rc, _, said = self.cli(f, "full")
        self.assertEqual((rc, out.read_bytes() == before), (M.RC_STOP, True))
        self.assertIn("refusing to overwrite", said)

    def test_the_cli_takes_the_smokes_rows_from_the_smoke_queue(self):
        f = self.fx()
        ids = [x.split("\t")[4] for x in f.lines(smoke=True)]
        q = f.root / "smoke.tsv"
        q.write_text("# the smoke queue\n" + "\n".join(f"{i}\t1\tfs4_t0_entry.py\t--candidate\tcontrol" for i in ids) + "\n")
        rc, out, _ = self.cli(f, "smoke", "--queue", str(q))
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"], doc["mode"]), (0, "BUILT", "smoke"))
        self.assertEqual(sorted(r["task_id"] for r in doc["rows"] if r["origin"] == "new")
                         + sorted(w["task_id"] for w in doc["witnesses"]), sorted(ids[5:]) + sorted(ids[:5]))
        self.assertEqual(len(ids), 8)

    def test_the_cli_needs_the_queue_in_smoke_mode_and_refuses_it_in_full_mode(self):
        f = self.fx()
        rc, out, _ = self.cli(f, "smoke")
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"], doc["rows"]), (4, "STOP", []))
        self.assertIn("required in smoke mode and refused in full mode", doc["refusals"][0])
        f = self.fx()
        q = f.root / "smoke.tsv"
        q.write_text("\n".join(x.split("\t")[4] + "\t1\tx" for x in f.lines(smoke=True)) + "\n")
        rc, out, _ = self.cli(f, "full", "--queue", str(q))
        self.assertEqual((rc, json.loads(out.read_text())["verdict"]), (4, "STOP"))

    def test_the_cli_refuses_a_queue_task_with_no_product_line_and_an_empty_queue(self):
        for body, label in (("fs4_unknown\t1\tx\n", "unknown"), ("# nothing\n", "empty")):
            with self.subTest(label):
                f = self.fx()
                q = f.root / "smoke.tsv"
                q.write_text(body)
                rc, out, _ = self.cli(f, "smoke", "--queue", str(q))
                doc = json.loads(out.read_text())
                self.assertEqual((rc, doc["verdict"], doc["rows"]), (M.RC_STOP, "STOP", []))
                self.assertIn("empty, or tasks with no product line", doc["refusals"][0])

    def test_the_cli_exit_codes_are_3_incomplete_and_4_stop(self):
        f = self.fx()
        f.new("T0B0", "C3", "s800011").unlink()
        rc, out, _ = self.cli(f, "full")
        self.assertEqual((rc, json.loads(out.read_text())["verdict"]), (3, "INCOMPLETE"))
        f = self.fx()
        f.change(f.new("T0B0", "S", "j7"), meta=lambda m: m.update(iters=4))
        rc, out, _ = self.cli(f, "full")
        self.assertEqual((rc, json.loads(out.read_text())["verdict"]), (4, "STOP"))
        self.assertEqual((M.RC_INCOMPLETE, M.RC_STOP), (3, 4))


# -------------------------------------------------------------------------------------------- W5: the smoke
class T8Smoke(Base):
    def smoke(self, f, **kw):
        return R.smoke(f.manifest("smoke", **kw), staged())

    def test_the_smoke_passes_on_its_eight_rows_and_on_six(self):
        out = self.smoke(self.fx())
        self.assertEqual((out["verdict"], out["rc"], out["n_new_products"]), ("PASS", 0, 8))
        self.assertEqual({k: v["pass"] for k, v in out["checks"].items()},
                         {k: True for k in ("witnesses", "esig_equal", "esig_fields", "finite", "refinement_identity", "opened_files")})
        self.assertEqual(sorted(out["witness_code_sha256"]), ["B/nominal", "C3/s800000", "C3/s800004", "S/j1", "S/j4"])
        self.assertEqual(out["witness_code_sha256"]["C3/s800000"]["equal"], False)  # recorded, not compared
        out = self.smoke(self.fx(), witnesses=(("S", "j1"), ("B", "nominal"), ("C3", "s800000")))
        self.assertEqual((out["verdict"], out["n_new_products"]), ("PASS", 6))

    def stops(self, check, want, edit=None, **kw):
        f = self.fx()
        if edit:
            edit(f)
        out = self.smoke(f, **kw)
        self.assertEqual((out["verdict"], out["rc"]), ("STOP", 4))
        failed = {k: v["problems"] for k, v in out["checks"].items() if not v["pass"]}
        self.assertEqual(sorted(failed), [check], failed)
        self.assertEqual(len(failed[check]), 1, failed)
        self.assertIn(want, failed[check][0])

    def test_an_unequal_witness_stops_the_smoke(self):
        for family, name in WITNESSES:
            with self.subTest(family=family, name=name):
                self.stops("witnesses", f"witness {family}/{name} is not equal", lambda f: f.change(
                    f.new("T0R", family, name, witness=True), arrays=lambda a: a["xsec_flat"].__setitem__(1, 7.0)))

    def test_a_witness_equal_to_a_file_that_is_not_the_committed_product_stops_the_smoke(self):
        def edit(f):  # the reused file and its rerun change together: equal to each other, not the pinned bytes
            for p in (f.reused("C3", "s800004"), f.new("T0R", "C3", "s800004", witness=True)):
                f.change(p, arrays=lambda a: a["xsec_flat"].__setitem__(2, 1.25))
        self.stops("witnesses", "witness C3/s800004 was compared with", edit)
        f = self.fx()
        edit(f)
        w = next(w for w in f.manifest("smoke")["witnesses"] if w["name"] == "s800004")
        self.assertEqual((w["equal"], w["reused_is_pinned"], w["reused_pin"] == w["reused_sha256"]), (True, False, False))
        ok = witness(self.fx().manifest("smoke"), "B")
        self.assertEqual((ok["equal"], ok["reused_is_pinned"], ok["reused_pin"]), (True, True, ok["reused_sha256"]))

    def test_a_fallback_row_in_the_smoke_does_not_stand_in_for_a_witness(self):
        """LR's read of a8ac2331, item 1. One listed (T0,R) row of a reused family that is not a witness made that
        family a rerun; its reused products and its missing witness then went unchecked, and the smoke passed."""
        for family, name in (("S", "j1"), ("B", "nominal"), ("C3", "s800000")):
            with self.subTest(family):
                f = self.fx()
                arrays, meta = load(f.reused(family, name))
                rel = f"runs/T0R/fallback/{family}/{name}.npz"
                save(f.root / rel, arrays, as_new(meta, "R", family))
                row_ = "\t".join(["T0R", family, name, "", f"fs4_fb_{family}", rel, ""])
                man = f.manifest("smoke", witnesses=tuple(w for w in WITNESSES if w[0] != family), extra=[row_])
                out = R.smoke(man, staged())
                self.assertEqual((out["verdict"], out["rc"]), ("STOP", 4))
                self.assertEqual(man["verdict"], "STOP")
                self.assertEqual(man["refusals"], [f"T0R/{family}/{name}: a (T0,R) row of a reused family that is not a "
                                                   "witness is a fallback row; the smoke takes none"])

    def test_a_family_with_no_witness_stops_the_smoke(self):
        for family in M.REUSED_FAMILIES:
            with self.subTest(family):
                self.stops("witnesses", f"no witness rerun for family {family}",
                           witnesses=tuple(w for w in WITNESSES if w[0] != family))

    def test_two_e_sig_that_differ_stop_the_smoke(self):
        self.stops("esig_equal", "E_sig of (T0,B0) differs from E_sig of (T0,R) (P4)", lambda f: f.change(
            f.new("T0B0", "E", "E_sig"), arrays=lambda a: a["xsec_flat"].__setitem__(5, a["xsec_flat"][5] * (1 + 1e-15))))

    def test_an_e_sig_that_is_not_signal_only_stops_the_smoke(self):
        cases = {
            "pseudo_background_events is 300.0, not 0.0": lambda m: m["experiment"].update(pseudo_background_events=300.0),
            "pseudo_background_events is 0, not 0.0": lambda m: m["experiment"].update(pseudo_background_events=0),
            "refinement.n_template_rows is 900, not 0": lambda m: m["refinement"].update(n_template_rows=900),
            "refinement.n_template_rows is None, not 0": lambda m: m["refinement"].pop("n_template_rows"),
        }
        for want, edit in cases.items():
            with self.subTest(want):
                def both(f, edit=edit):
                    for cell in M.CELLS:  # both, so the pair still matches and only this check fails
                        f.change(f.new(cell, "E", "E_sig"), meta=edit)
                f = self.fx()
                both(f)
                out = self.smoke(f)
                failed = {k: v["problems"] for k, v in out["checks"].items() if not v["pass"]}
                self.assertEqual((out["verdict"], sorted(failed)), ("STOP", ["esig_fields"]))
                self.assertEqual(failed["esig_fields"], [f"{c}/E/E_sig: {want}" for c in ("T0R", "T0B0")])

    def test_the_readout_checks_signal_only_itself(self):
        man = self.fx().manifest("smoke")
        u = next(u for u in R.new_units(man) if u["role"] == "E_sig" and u["cell"] == "T0B0")
        self.assertEqual(R.esig_problems(u), [])
        for value in (False, None, 1):
            u["fs4"]["signal_only"] = value
            self.assertEqual(R.esig_problems(u), [f"T0B0/E/E_sig: signal_only is {value!r}, not True"])

    def test_an_e_sig_whose_refinement_ran_stops_the_smoke(self):
        def ran(f):
            for cell, B in (("T0R", "R"), ("T0B0", "B0")):
                f.change(f.new(cell, "E", "E_sig"), meta=lambda m, B=B: (m.update(refinement={**refinement(B), "n_template_rows": 0}),
                                                                         m["fs4"].update(refine_fits=[dict(REFINE[B])])))
        f = self.fx()
        ran(f)
        out = self.smoke(f)
        failed = {k: v["problems"] for k, v in out["checks"].items() if not v["pass"]}
        self.assertEqual(failed, {"esig_fields": [f"{c}/E/E_sig: refinement.ran is True, not False" for c in ("T0R", "T0B0")]})

    def test_an_e_sig_missing_from_one_cell_stops_the_smoke(self):
        f = self.fx()
        lines = [x for x in f.lines(smoke=True) if not x.startswith("T0R\tE\t")]
        (f.root / "p.tsv").write_text("\n".join(lines) + "\n")
        man = M.build(f.root, M.read_products(f.root / "p.tsv"), "smoke", f.repo, fd_root=str(f.fd), c3_dir=str(f.c3))
        out = R.smoke(man, staged())
        self.assertEqual((out["verdict"], out["checks"]["esig_equal"]["problems"]),
                         ("STOP", ["E_sig is present in ['T0B0'], not both cells"]))

    def test_a_witness_that_was_never_read_is_not_a_unit(self):
        man = self.fx().manifest("smoke")
        n = len(R.new_units(man))
        man["witnesses"].append({"family": "S", "name": "j9", "equal": False, "reuses": "/x", "path": "/y"})
        self.assertEqual((n, len(R.new_units(man))), (8, 8))

    def test_a_non_finite_b0_unfold_stops_the_smoke(self):
        self.stops("finite", "T0B0/S/j1: a non-finite value", lambda f: f.change(
            f.new("T0B0", "S", "j1"), arrays=lambda a: a["xsec_flat"].__setitem__(4, np.nan)))

    def test_a_smoke_without_a_b0_unfold_stops(self):
        f = self.fx()
        lines = [x for x in f.lines(smoke=True) if not x.startswith("T0B0\tS\t")]
        (f.root / "p.tsv").write_text("\n".join(lines) + "\n")
        man = M.build(f.root, M.read_products(f.root / "p.tsv"), "smoke", f.repo, fd_root=str(f.fd), c3_dir=str(f.c3))
        out = R.smoke(man, staged())
        self.assertEqual((out["verdict"], out["checks"]["finite"]["problems"]), ("STOP", ["no (T0,B0) S product: P3 has no unfold"]))

    def test_the_refinement_parameters_are_checked_on_every_fit_of_every_new_product(self):
        r_fit, b0_fit = dict(REFINE["R"]), dict(REFINE["B0"])
        cases = {
            "a B0 fit with R's parameters": (("T0B0", "S", "j1", False), lambda m: m["fs4"].update(refine_fits=[b0_fit, r_fit]),
                                             "T0B0/S/j1: refinement fit 1 has {'n_estimators': 400, 'num_leaves': 31}, not B0's"),
            "a B0 fit with only the leaves wrong": (("T0B0", "S", "j1", False), lambda m: m["fs4"].update(refine_fits=[{"n_estimators": 100, "num_leaves": 31}]),
                                                    "T0B0/S/j1: refinement fit 0 has {'n_estimators': 100, 'num_leaves': 31}, not B0's"),
            "an R witness fit with B0's parameters": (("T0R", "S", "j1", True), lambda m: m["fs4"].update(refine_fits=[b0_fit]),
                                                      "T0R/S/j1(witness): refinement fit 0 has {'n_estimators': 100, 'num_leaves': 8}, not R's"),
            "a refinement that ran with no fit recorded": (("T0B0", "S", "j1", False), lambda m: m["fs4"].update(refine_fits=[]),
                                                           "T0B0/S/j1: refinement.ran is True but 0 refinement fits were recorded"),
            "a float where the bound value is an int": (("T0B0", "S", "j1", False), lambda m: m["fs4"].update(refine_fits=[{"n_estimators": 100.0, "num_leaves": 8}]),
                                                        "T0B0/S/j1: refinement fit 0 has {'n_estimators': 100.0, 'num_leaves': 8}, not B0's"),
            "a C3 witness fit": (("T0R", "C3", "s800000", True), lambda m: m["fs4"].update(refine_fits=[{"n_estimators": 400}]),
                                 "T0R/C3/s800000(witness): refinement fit 0 has {'n_estimators': 400, 'num_leaves': None}, not R's"),
        }
        for label, ((cell, family, name, wit), edit, want) in cases.items():
            with self.subTest(label):
                self.stops("refinement_identity", want, lambda f: f.change(f.new(cell, family, name, witness=wit), meta=edit))

    def test_the_writers_own_classifier_record_is_checked_too(self):
        def edit(f):
            f.change(f.new("T0B0", "S", "j1"), meta=lambda m: m["refinement"]["classifier_params"].update(num_leaves=31))
        self.stops("refinement_identity", "T0B0/S/j1: refinement.classifier_params has {'n_estimators': 100, 'num_leaves': 31}, not B0's", edit)

    def test_a_background_inclusive_product_with_no_refinement_stops(self):
        def edit(f):
            f.change(f.new("T0B0", "S", "j1"), meta=lambda m: (m.update(refinement=refinement("B0", ran=False)),
                                                               m["fs4"].update(refine_fits=[])))
        self.stops("refinement_identity", "T0B0/S/j1: no refinement ran on a background-inclusive product", edit)

    def test_the_refinement_constants_are_the_bound_modules(self):
        import s5e_candidate
        import s5n_pseudo
        self.assertEqual(s5e_candidate.CANDIDATES, {"B0": {}, "R": R.REFINE["R"]})
        self.assertEqual({k: s5n_pseudo.DRIVER_CLASSIFIER_DEFAULTS[k] for k in R.REFINE["B0"]}, R.REFINE["B0"])
        self.assertEqual(R.REFINE, {"B0": {"n_estimators": 100, "num_leaves": 8}, "R": {"n_estimators": 400, "num_leaves": 31}})
        self.assertNotIn("n_estimators", s5n_pseudo.s5c_unfold.config_params("deterministic", 32))  # so B0 is the driver's default

    def test_the_manifests_own_verdict_stops_or_holds_the_smoke(self):
        f = self.fx()
        f.new("T0B0", "S", "j1").unlink()
        out = self.smoke(f)
        self.assertEqual((out["verdict"], out["rc"], out["why"]), ("INCOMPLETE", 3, [str(f.new("T0B0", "S", "j1"))]))
        f = self.fx()
        f.change(f.new("T0B0", "S", "j1"), meta=lambda m: m.update(iters=4))
        out = self.smoke(f)
        self.assertEqual((out["verdict"], out["rc"]), ("STOP", 4))
        self.assertIn("pair S/j1", out["why"][0])
        out = R.smoke(self.fx().manifest("full"), staged())
        self.assertEqual((out["verdict"], out["rc"]), ("STOP", 4))
        out = R.smoke({**self.fx().manifest("smoke"), "schema": "another/1"}, staged())
        self.assertEqual((out["verdict"], out["rc"]), ("STOP", 4))


# ---------------------------------------------------------------------------------- W5: the opened-file witness
class T9Opened(Base):
    def problems(self, edit, where=("T0R", "B", "nominal", True), mode="smoke"):
        f = self.fx()
        f.change(f.new(*where[:3], witness=where[3]), meta=edit)
        out = R.smoke(f.manifest(mode), staged())
        failed = {k: v["problems"] for k, v in out["checks"].items() if not v["pass"]}
        self.assertEqual((out["verdict"], sorted(failed)), ("STOP", ["opened_files"]))
        return failed["opened_files"]

    def test_a_file_opened_outside_the_map_fails(self):
        got = self.problems(lambda m: m["fs4"]["opened"].append(f"{BANK}/extra_bkgw.npy"))
        self.assertEqual(got, [f"T0R/B/nominal(witness): {BANK}/extra_bkgw.npy has no pinned digest (not a relocation.json or ratio-relocation.json entry)"])

    def test_a_staged_but_unpinned_file_fails(self):
        got = self.problems(lambda m: m["fs4"]["opened"].append(UNPINNED))
        self.assertEqual(got, [f"T0R/B/nominal(witness): {UNPINNED} has no pinned digest (staged but unpinned)"])

    def test_a_relocation_entry_without_a_digest_fails(self):
        f = self.fx()
        pins = json.loads(json.dumps(PINS))
        del pins["files"][PINNED[1]]
        out = R.smoke(f.manifest("smoke"), R.add_ratios(R.staged_map(RELOC, pins), RATIO_RELOC))
        self.assertEqual(len(out["checks"]["opened_files"]["problems"]), 3)  # the three closures that opened it
        reloc = json.loads(json.dumps(RELOC))
        del reloc["files"]["/orig/bank/Flux_0_wr.npy"]
        out = R.smoke(f.manifest("smoke"), R.add_ratios(R.staged_map(reloc, PINS), RATIO_RELOC))  # pinned, not staged
        self.assertEqual(len(out["checks"]["opened_files"]["problems"]), 3)

    def test_a_recorded_path_under_neither_root_fails(self):
        got = self.problems(lambda m: m["fs4"]["opened"].append("/stage/bank_other/cv.npz"))
        self.assertEqual(got, ["T0R/B/nominal(witness): /stage/bank_other/cv.npz is recorded but is under neither staged root"])

    def test_a_closure_that_recorded_nothing_fails(self):
        got = self.problems(lambda m: m["fs4"].update(opened=[]), where=("T0B0", "E", "E_sig", False))
        self.assertEqual(got, ["T0B0/E/E_sig: a closure recorded no opened file: the hook did not run"])

    def test_an_s_or_c3_row_that_opened_a_staged_file_fails(self):
        got = self.problems(lambda m: m["fs4"].update(opened=[PINNED[0]]), where=("T0B0", "S", "j1", False))
        self.assertEqual(got, ["T0B0/S/j1: a S row opened 1 files under the staged roots"])
        got = self.problems(lambda m: m["fs4"].update(opened=[PINNED[0]]), where=("T0R", "C3", "s800000", True))
        self.assertEqual(got, ["T0R/C3/s800000(witness): a C3 row opened 1 files under the staged roots"])

    def test_other_roots_than_the_staged_ones_fail(self):
        got = self.problems(lambda m: m["fs4"]["opened_roots"].update(bank="/orig/bank"))
        self.assertEqual(len(got), 1)
        self.assertIn("T0R/B/nominal(witness): opened_roots", got[0])
        self.assertIn("are not the staged roots", got[0])

    def test_the_staged_map_is_built_from_the_three_committed_files(self):
        s = R.staged_map(RELOC, PINS)
        self.assertEqual(s["roots"], {"bank": BANK, "detector_dir": DET})
        self.assertEqual((sorted(s["digest"]), s["unpinned"]), (sorted(PINNED), [UNPINNED]))
        with self.assertRaisesRegex(R.Stop, "different staged roots"):
            R.staged_map(RELOC, {**PINS, "bank": "/stage/other"})
        s = staged()  # the T0 fix: ratio-relocation.json adds the staged fine ratios' root and their digests
        self.assertEqual(s["roots"], {"bank": BANK, "detector_dir": DET, "ratios": RATIOS})
        self.assertEqual(sorted(s["digest"]), sorted(PINNED + [f"{RATIOS}/rho-x-F.npz"]))
        for bad in ({"staged": "/stage/other/rho-x-F.npz", "sha256": "d" * 64}, {"staged": f"{RATIOS}/rho-x-F.npz"}):
            with self.subTest(bad=bad), self.assertRaisesRegex(R.Stop, "is not a file of"):
                R.add_ratios(R.staged_map(RELOC, PINS), {**RATIO_RELOC, "files": [bad]})

    def test_the_real_ratio_relocation_is_the_entrys_and_adds_its_four_files(self):
        import fs4_t0_entry as E
        self.assertEqual((R.RATIO_RELOCATION, R.RATIO_RELOCATION_SHA256), (E.RATIO_RELOCATION, E.RATIO_RELOCATION_SHA256))
        s = R.readout_staged(REPO)
        doc = R.read_pinned(REPO, R.RATIO_RELOCATION, R.RATIO_RELOCATION_SHA256)
        self.assertEqual(s["roots"]["ratios"], doc["stage_root"])
        self.assertEqual({p: s["digest"][p] for p in s["digest"] if p.startswith(doc["stage_root"] + "/")},
                         {f["staged"]: f["sha256"] for f in doc["files"]})
        self.assertEqual(len(doc["files"]), 4)

    def test_the_real_relocation_and_pins_are_the_pinned_files_and_agree(self):
        reloc = R.read_pinned(REPO, R.RELOCATION, R.RELOCATION_SHA256)
        pins = R.read_pinned(REPO, R.PINS, R.PINS_SHA256)
        s = R.staged_map(reloc, pins)
        self.assertEqual((len(s["digest"]), len(s["unpinned"]), reloc["n_files"], reloc["n_staged_unpinned"]), (701, 32, 701, 32))
        self.assertEqual(reloc["new_pins_sha256"], R.PINS_SHA256)
        self.assertTrue(all(M._HEX.match(d) for d in s["digest"].values()))
        self.assertEqual(set(s["digest"]) & set(s["unpinned"]), set())
        self.assertTrue(all(p.startswith((s["roots"]["bank"] + "/", s["roots"]["detector_dir"] + "/")) for p in s["digest"]))
        with self.assertRaisesRegex(R.Stop, "is not the pinned file"):
            R.read_pinned(REPO, R.RELOCATION, R.PINS_SHA256)


# ----------------------------------------------------------------------------------------------- W5: the T0
class T10T0(Base):
    def t0(self, f, man=None):
        man = man or f.manifest()
        diag = json.loads((REPO / R.DIAG_RECEIPT).read_text())
        fd = json.loads((REPO / R.FD_READOUT).read_text())
        with mock.patch.object(esa, "functionals", lambda contract: (U_SMALL, list(NAMES))), \
                mock.patch.object(esa, "cell_matrix", lambda h2: M16_SMALL):
            return R.t0(man, staged(), REPO, esa, {}, SIGMA_RECEIPT, "h2", diag, fd)

    @staticmethod
    def expected_stability(B, amp):
        base = s_array(B, None)
        rel = np.array([(U_SMALL @ s_array(B, j, amp)) / (U_SMALL @ base) - 1.0 for j in M.JITTERS])
        return esa.stability_stats(rel, np.full(153, 0.01))

    def test_t0_reads_g3b_on_the_credited_control_products(self):
        out = self.t0(self.fx())
        self.assertEqual((out["verdict"], out["rc"]), ("T0-READ", 0))
        self.assertEqual({k: v["pass"] for k, v in out["checks"].items()}, {k: True for k in out["checks"]})
        want = self.expected_stability("R", 0.05)
        self.assertEqual(out["g3b"]["stability"], {**want, "functionals_used": 153})
        self.assertEqual((want["passes"], out["g3b"]["informative"], out["g3b"]["source"], out["g3b"]["control_cell"]),
                         (False, True, "reused", "(T0,R)"))
        self.assertEqual(out["g3b"]["bounds"], {"mean_median": 0.3, "mean_max": 1.0})
        self.assertEqual(out["g3b"]["committed_fd_stab_control"]["values"]["mean_median"], 0.7590659388438921)
        self.assertEqual(out["g3b"]["committed_fd_stab_control"]["values"]["mean_max"], 6.827531337314785)
        b0 = self.expected_stability("B0", 0.08)
        self.assertEqual(out["t0b0_informativeness"]["stability"], {**b0, "functionals_used": 153})
        self.assertEqual(out["t0b0_informativeness"]["fails_the_bars"], True)
        self.assertNotEqual(want["mean_max"], b0["mean_max"])
        self.assertEqual(out["families"], {f: {"source": "reused", "credited": True, "rows": n} for f, n in M.N_REUSED.items()})

    def test_a_control_that_passes_the_bars_reads_uninformative(self):
        f = self.fx()
        for j in M.JITTERS:
            x = s_array("R", j, 1e-6)
            f.change(f.reused("S", f"j{j}"), arrays=lambda a, x=x: a.update(xsec_flat=x))
        for j in (1, 4):  # the witness reruns reproduce the reused products, as the smoke requires
            f.change(f.new("T0R", "S", f"j{j}", witness=True), arrays=lambda a, j=j: a.update(xsec_flat=s_array("R", j, 1e-6)))
        f.resum()
        out = self.t0(f)
        self.assertEqual((out["verdict"], out["rc"], out["g3b"]["informative"], out["g3b"]["stability"]["passes"]),
                         ("UNINFORMATIVE", 4, False, True))
        self.assertEqual(out["g3b"]["stability"]["mean_max"], self.expected_stability("R", 1e-6)["mean_max"])
        self.assertEqual(out["t0b0_informativeness"]["fails_the_bars"], True)  # reported; it does not rescue the verdict

    def test_b_bkg_is_e_bkg_over_e_sig_minus_one_on_all_153_for_both_cells(self):
        out = self.t0(self.fx())
        self.assertEqual(out["functional_names"], NAMES)
        for cell, B in (("T0R", "R"), ("T0B0", "B0")):
            want = (U_SMALL @ closure_array(B, "nominal")) / (U_SMALL @ X0) - 1.0
            self.assertEqual(len(out["b_bkg"][cell]), 153)
            np.testing.assert_array_equal(np.array(out["b_bkg"][cell]), want)
            self.assertTrue(np.all(want > 0))
        self.assertGreater(min(out["b_bkg"]["T0B0"]), 5 * max(out["b_bkg"]["T0R"]))

    def test_e_bkg_of_t0r_is_the_b_witness_rerun_and_of_t0b0_its_nominal_row(self):
        f = self.fx()
        got = self.t0(f)["b_bkg"]["E_bkg_products"]
        for cell, p in (("T0R", f.new("T0R", "B", "nominal", witness=True)), ("T0B0", f.new("T0B0", "B", "nominal"))):
            self.assertEqual(got[cell], {"path": str(p), "sha256": M.sha256_bytes(p.read_bytes())})
        man = f.manifest()
        for w in man["witnesses"]:
            w["e_bkg"] = False  # a list that flags no witness: the cell's own nominal row is read
        p = f.reused("B", "nominal")
        self.assertEqual(self.t0(f, man)["b_bkg"]["E_bkg_products"]["T0R"], {"path": str(p), "sha256": M.sha256_bytes(p.read_bytes())})

    def test_b_bkg_refuses_a_zero_or_non_finite_functional(self):
        u = np.eye(3)
        np.testing.assert_array_equal(R.b_bkg(u, np.array([2.0, 3.0, 5.0]), np.array([1.0, 2.0, 4.0])), [1.0, 0.5, 0.25])
        for bkg, sig in (([2.0, 3.0, 5.0], [1.0, 0.0, 4.0]), ([2.0, np.nan, 5.0], [1.0, 2.0, 4.0]), ([2.0, 3.0, 5.0], [1.0, np.inf, 4.0])):
            with self.assertRaises(R.Stop):
                R.b_bkg(u, np.array(bkg), np.array(sig))

    def test_the_repair_is_a_contrast_on_the_erratums_22_with_no_criterion(self):
        out = self.t0(self.fx())
        rep = out["repair_at_T0"]
        b_r = (U_SMALL @ closure_array("R", "nominal")) / (U_SMALL @ X0) - 1.0
        b_b0 = (U_SMALL @ closure_array("B0", "nominal")) / (U_SMALL @ X0) - 1.0
        want = dict(zip(NAMES, (np.abs(b_r) / np.abs(b_b0)).tolist()))
        self.assertIsNone(rep["criterion"])
        self.assertEqual(rep["all_153"]["ratio"], [want[n] for n in NAMES])
        j11 = ["J85", "J88", "J89", "J90", "J91", "J93", "J94", "J97", "J98", "J106", "J107"]
        s12 = ["total_integrated", "EW33", "EW40", "J161", "EW15", "EW9", "J80", "EW21", "EW22", "J93", "EW16", "EW10"]
        self.assertEqual(rep["J85_J107_supported_11"]["names"], j11)
        self.assertEqual(rep["s5e_worst_12"]["names"], s12)
        self.assertEqual(rep["union_22"]["names"], j11 + [n for n in s12 if n != "J93"])
        self.assertEqual((rep["union_22"]["n"], rep["J85_J107_supported_11"]["n"], rep["s5e_worst_12"]["n"], rep["all_153"]["n"]),
                         (22, 11, 12, 153))
        self.assertEqual(rep["cells_in_85_107_with_no_functional"],
                         ["J86", "J87", "J92", "J95", "J96", "J99", "J100", "J101", "J102", "J103", "J104", "J105"])
        for key in ("union_22", "J85_J107_supported_11", "s5e_worst_12"):
            v = rep[key]
            self.assertEqual(v["ratio"], [want[n] for n in v["names"]])
            self.assertEqual((v["max"], v["median"], v["zero_denominator"]),
                             (max(v["ratio"]), float(np.median(v["ratio"])), []))
        self.assertAlmostEqual(rep["union_22"]["max"], 0.1, delta=0.01)  # the fixture's R bias is a tenth of B0's
        self.assertEqual(sorted(set(out) & {"g4c", "repair_pass", "passes"}), [])

    def test_a_zero_denominator_reads_none_and_is_named(self):
        sets = {"union": ["a", "b"], "J85_J107_supported": ["a"], "s5e_worst": ["b"], "no_functional": []}
        rep = R.repair_contrast(["a", "b", "c"], np.array([0.25, -0.01, 0.5]), np.array([-1.0, 0.0, 1.0]), sets)
        self.assertEqual(rep["all_153"]["ratio"], [0.25, None, 0.5])
        self.assertEqual((rep["all_153"]["max"], rep["all_153"]["median"], rep["all_153"]["zero_denominator"]), (0.5, 0.375, ["b"]))
        self.assertEqual((rep["union_22"]["zero_denominator"], rep["union_22"]["max"], rep["union_22"]["median"]), (["b"], 0.25, 0.25))
        self.assertEqual((rep["s5e_worst_12"]["ratio"], rep["s5e_worst_12"]["max"]), ([None], None))

    def test_s_control_is_fd_stabs_cell_sd_of_the_t0r_products(self):
        out = self.t0(self.fx())
        for cell, B, amp, key in (("T0R", "R", 0.05, "T0R"), ("T0B0", "B0", 0.08, "T0B0_reported_only")):
            want = esa.cell_sd(M16_SMALL @ s_array(B, None), [M16_SMALL @ s_array(B, j, amp) for j in M.JITTERS])
            np.testing.assert_array_equal(np.array(out["s_control"][key]), want)
            self.assertEqual(len(out["s_control"][key]), 16)
        self.assertNotEqual(out["s_control"]["T0R"], out["s_control"]["T0B0_reported_only"])

    def test_the_closures_for_t1_are_each_cells_own_residuals(self):
        out = self.t0(self.fx())
        for cell, B in (("T0R", "R"), ("T0B0", "B0")):
            self.assertEqual(sorted(out["closures_for_T1"][cell]), sorted(CLOSURES))
            for name in ("W2", "nominal", "P3g"):
                rms, mx, _ = esa.bias_metrics((M16_SMALL @ closure_array(B, name)) / (M16_SMALL @ X0) - 1.0)
                self.assertEqual(out["closures_for_T1"][cell][name], {"rms": rms, "max": mx})
        self.assertNotEqual(out["closures_for_T1"]["T0R"]["W2"], out["closures_for_T1"]["T0B0"]["W2"])

    def test_a_family_that_is_not_credited_reads_fallback_required_and_nothing_else(self):
        f = self.fx()
        f.change(f.new("T0R", "C3", "s800000", witness=True), arrays=lambda a: a["xsec_flat"].__setitem__(3, 2.0))
        out = self.t0(f)
        self.assertEqual((out["verdict"], out["rc"], sorted(out["families_not_credited"])), ("FALLBACK-REQUIRED", 4, ["C3"]))
        self.assertEqual(out["checks"]["witnesses"]["pass"], False)
        self.assertEqual(sorted(set(out) & {"g3b", "b_bkg", "repair_at_T0", "s_control"}), [])

    def test_g3b_reads_the_rerun_family_when_s_fell_back(self):
        f = self.fx()
        extra = []
        for j in JITS:
            a, m = load(f.reused("S", s_name(j)))
            a["xsec_flat"] = s_array("R", j, 0.02)  # the rerun's own values, not the reused ones
            rel = new_rel("T0R", "S", s_name(j))
            save(f.root / rel, a, as_new(m, "R", "S"))
            extra.append("\t".join(["T0R", "S", s_name(j), "", "fs4_fb_" + s_name(j), rel, ""]))
        out = self.t0(f, f.manifest(witnesses=NOT_S, extra=extra))
        self.assertEqual((out["verdict"], out["g3b"]["source"]), ("T0-READ", "rerun"))
        self.assertEqual(out["g3b"]["stability"]["mean_max"], self.expected_stability("R", 0.02)["mean_max"])
        self.assertNotEqual(out["g3b"]["stability"]["mean_max"], self.expected_stability("R", 0.05)["mean_max"])

    def test_validity_failures_read_invalid(self):
        cases = {
            "finite": lambda f: f.change(f.new("T0B0", "C3", "s800009"), arrays=lambda a: a["xsec_flat"].__setitem__(0, np.inf)),
            "refinement_identity": lambda f: f.change(f.new("T0B0", "B", "W2"), meta=lambda m: m["fs4"].update(refine_fits=[dict(REFINE["R"])])),
            "opened_files": lambda f: f.change(f.new("T0B0", "B", "W2"), meta=lambda m: m["fs4"]["opened"].append(UNPINNED)),
            "determinism_pair": lambda f: f.change(f.new("T0B0", "B", "A7_mnvtune"), arrays=lambda a: a["xsec_flat"].__setitem__(0, 1.5)),
        }
        for check, edit in cases.items():
            with self.subTest(check):
                f = self.fx()
                edit(f)
                out = self.t0(f)
                failed = sorted(k for k, v in out["checks"].items() if not v["pass"])
                self.assertEqual((out["verdict"], out["rc"], failed), ("INVALID", 4, [check]))
                self.assertEqual(out["g3b"]["informative"], True)  # still printed; the verdict is INVALID

    def test_the_determinism_pair_is_held_in_the_control_cell_too(self):
        f = self.fx()
        f.change(f.reused("B", "A7_mnvtune"), arrays=lambda a: a["xsec_flat"].__setitem__(0, 1.5))
        f.resum()
        out = self.t0(f)
        failed = {k: v["problems"] for k, v in out["checks"].items() if not v["pass"]}
        self.assertEqual((out["verdict"], out["rc"]), ("INVALID", 4))
        self.assertEqual(failed, {"determinism_pair": ["T0R: the closures ('nominal', 'A7_mnvtune') are not bitwise equal"]})

    def test_a_failed_check_reads_invalid_even_when_the_control_is_uninformative(self):
        f = self.fx()
        for j in M.JITTERS:
            x = s_array("R", j, 1e-6)
            f.change(f.reused("S", f"j{j}"), arrays=lambda a, x=x: a.update(xsec_flat=x))
        for j in (1, 4):
            f.change(f.new("T0R", "S", f"j{j}", witness=True), arrays=lambda a, j=j: a.update(xsec_flat=s_array("R", j, 1e-6)))
        f.change(f.new("T0B0", "C3", "s800009"), arrays=lambda a: a["xsec_flat"].__setitem__(0, np.inf))
        f.resum()
        out = self.t0(f)
        self.assertEqual((out["verdict"], out["rc"], out["g3b"]["informative"]), ("INVALID", 4, False))
        self.assertEqual(sorted(k for k, v in out["checks"].items() if not v["pass"]), ["finite"])

    def test_a_fallback_with_another_failed_check_reads_invalid(self):
        f = self.fx()
        f.change(f.new("T0R", "C3", "s800000", witness=True), arrays=lambda a: a["xsec_flat"].__setitem__(3, 2.0))
        f.change(f.new("T0B0", "S", "j3"), arrays=lambda a: a["xsec_flat"].__setitem__(0, np.nan))
        out = self.t0(f)
        self.assertEqual((out["verdict"], out["rc"], sorted(out["families_not_credited"])), ("INVALID", 4, ["C3"]))
        self.assertEqual(sorted(k for k, v in out["checks"].items() if not v["pass"]), ["finite", "witnesses"])
        self.assertIn("and these checks failed: ['finite']", out["why"])
        self.assertEqual(sorted(set(out) & {"g3b", "b_bkg", "repair_at_T0", "s_control"}), [])

    def test_a_reused_product_is_held_to_validity_too(self):
        f = self.fx()
        f.change(f.reused("C3", "s800009"), arrays=lambda a: a["xsec_flat"].__setitem__(0, np.nan))
        f.change(f.reused("C3", "s800010"), meta=lambda m: m["refinement"]["classifier_params"].update(n_estimators=100))
        f.resum()
        out = self.t0(f)
        failed = {k: v["problems"] for k, v in out["checks"].items() if not v["pass"]}
        self.assertEqual(out["verdict"], "INVALID")
        self.assertEqual(failed["reused_finite"], ["T0R/C3/s800009: a non-finite value"])
        self.assertEqual(failed["reused_refinement_identity"],
                         ["T0R/C3/s800010: refinement.classifier_params has {'n_estimators': 100, 'num_leaves': 31}, not R's "
                          "{'n_estimators': 400, 'num_leaves': 31}"])

    def test_the_bound_reader_sees_only_the_manifests_files_at_their_digests(self):
        f = self.fx()
        man = f.manifest()
        stray = f.fd / "runs/control/stability/stab_control_b-_j99.npz"
        shutil.copy(f.reused("S", "j9"), stray)
        with self.assertRaisesRegex(R.Stop, "which the manifest does not name"):
            self.t0(f, man)
        stray.unlink()
        f.change(f.reused("S", "j9"), arrays=lambda a: a["xsec_flat"].__setitem__(0, 1.5))
        with self.assertRaisesRegex(R.Stop, "changed after the manifest was built"):
            self.t0(f, man)
        self.assertIs(np.load, _NP_LOAD)  # the rebinding is undone on the way out

    def test_no_product_is_opened_plainly_by_the_manifest_or_by_t0(self):
        import builtins
        f = self.fx()
        f.products_file()
        real, plain = builtins.open, []

        def spy(file, *a, **k):
            if str(file).endswith(".npz"):
                plain.append(str(file))
            return real(file, *a, **k)

        through = []
        real_read = M.read_bytes

        def read_spy(path):
            through.append(M.norm(path))
            return real_read(path)

        with mock.patch.object(builtins, "open", spy), mock.patch.object(io, "open", spy), \
                mock.patch.object(M, "read_bytes", read_spy):
            man = M.build(f.root, M.read_products(f.root / "products.tsv"), "full", f.repo, fd_root=str(f.fd), c3_dir=str(f.c3))
            n_build = len(through)
            out = self.t0(f, man)
        self.assertEqual((out["verdict"], plain), ("T0-READ", []))
        self.assertEqual(n_build, 227)  # 110 reused, 112 new cell rows, 5 witness reruns: each read once
        self.assertEqual(set(through[n_build:]) <= set(through[:n_build]), True)
        self.assertEqual(len(through) - n_build, 2 * 52 + 2 * 2 + 2 * 18)  # S by the bound reader; E_bkg, E_sig; closures

    def test_a_closure_changed_after_the_manifest_stops(self):
        f = self.fx()
        man = f.manifest()
        f.change(f.new("T0B0", "E", "E_sig"), arrays=lambda a: a["xsec_flat"].__setitem__(0, 1.5))
        with self.assertRaisesRegex(R.Stop, "changed after the manifest was built"):
            self.t0(f, man)

    def test_the_bound_analyzers_own_refusal_stops(self):
        f = self.fx()
        f.change(f.reused("S", "j9"), meta=lambda m: m.update(pseudo_seed=990001))
        f.change(f.new("T0B0", "S", "j9"), meta=lambda m: m.update(pseudo_seed=990001))
        f.resum()
        with self.assertRaisesRegex(R.Stop, "the bound analyzer refused the S products .*not the declared stability input"):
            self.t0(f)

    def test_the_manifest_gate_holds_t0(self):
        f = self.fx()
        f.new("T0B0", "C3", "s800011").unlink()
        out = self.t0(f)
        self.assertEqual((out["verdict"], out["rc"]), ("INCOMPLETE", 3))
        out = self.t0(self.fx(), self.fx().manifest("smoke"))
        self.assertEqual((out["verdict"], out["rc"]), ("STOP", 4))

    def test_an_unusable_functional_or_a_closure_without_truth_stops(self):
        f = self.fx()
        diag = json.loads((REPO / R.DIAG_RECEIPT).read_text())
        bad = {"functional_names": NAMES, "sigma_rel_pct": [0.0] + [1.0] * 152}
        with mock.patch.object(esa, "functionals", lambda c: (U_SMALL, list(NAMES))), \
                mock.patch.object(esa, "cell_matrix", lambda h2: M16_SMALL):
            with self.assertRaisesRegex(R.Stop, "152 usable functionals, not s5e's 153"):
                R.t0(f.manifest(), staged(), REPO, esa, {}, bad, "h2", diag, {})
        f.change(f.new("T0B0", "B", "W2"), arrays=lambda a: a.pop("xtrue_flat"))
        with self.assertRaisesRegex(R.Stop, "a closure with no truth array"):
            self.t0(f)

    def test_the_sigma_receipt_must_name_the_analyzers_functionals(self):
        f = self.fx()
        diag = json.loads((REPO / R.DIAG_RECEIPT).read_text())
        with mock.patch.object(esa, "functionals", lambda c: (U_SMALL, list(reversed(NAMES)))), \
                mock.patch.object(esa, "cell_matrix", lambda h2: M16_SMALL):
            with self.assertRaisesRegex(R.Stop, "not s5c's reported functionals"):
                R.t0(f.manifest(), staged(), REPO, esa, {}, SIGMA_RECEIPT, "h2", diag, {})


_NP_LOAD = np.load


# -------------------------------------------------------------------------------- W5: the set, on the real files
class T11WorstSet(Base):
    def test_the_set_is_22_and_every_member_resolves_in_the_bound_analyzers_functionals(self):
        _, names = esa.functionals(json.loads((REPO / R.S5C_CONTRACT).read_text()))
        self.assertEqual((len(names), list(names)), (153, NAMES))
        sets = R.worst_sets(list(names), R.read_pinned(REPO, R.DIAG_RECEIPT, R.DIAG_RECEIPT_SHA256))
        self.assertEqual({k: len(v) for k, v in sets.items()}, {"J85_J107_supported": 11, "s5e_worst": 12, "union": 22, "no_functional": 12})
        self.assertTrue(all(n in names for n in sets["union"]))
        self.assertEqual(len(set(sets["union"])), 22)
        self.assertEqual(sorted(set(sets["J85_J107_supported"]) & set(sets["s5e_worst"])), ["J93"])
        self.assertEqual(tuple(sets["J85_J107_supported"]), R.J_SUPPORTED)
        self.assertEqual(tuple(sets["no_functional"]), R.J_UNSUPPORTED)
        self.assertTrue(all(n not in names for n in R.J_UNSUPPORTED))
        self.assertEqual(sorted(int(n[1:]) for n in R.J_SUPPORTED + R.J_UNSUPPORTED), list(range(85, 108)))
        self.assertEqual((R.N_S5E, R.N_UNION, R.J_RANGE), (12, 22, (85, 107)))

    def test_the_sigma_receipt_pin_is_the_bound_analyzers(self):
        receipt = R.read_pinned(REPO, R.SIGMA_RECEIPT, esa.SIGMA_RECEIPT_SHA256)
        self.assertEqual(list(receipt["functional_names"]), NAMES)
        fd = R.read_pinned(REPO, R.FD_READOUT, R.FD_READOUT_SHA256)
        self.assertIsInstance(R.read_pinned(REPO, R.S5C_CONTRACT, R.S5C_CONTRACT_SHA256), dict)
        self.assertIsInstance(R.read_pinned(REPO, R.H2_DEFINITION, R.H2_DEFINITION_SHA256), dict)
        self.assertEqual((fd["stability"]["control"]["passes"], fd["g0_informative"]), (False, True))

    def test_a_set_that_is_not_the_erratums_stops(self):
        diag = json.loads((REPO / R.DIAG_RECEIPT).read_text())
        s5e = diag["D7"]["refcap_effect_on_b0_worst_cells"]
        self.assertEqual([r["name"] for r in s5e][0], "total_integrated")

        def with_s5e(rows):
            return {"D7": {"refcap_effect_on_b0_worst_cells": rows}}

        with self.assertRaisesRegex(R.Stop, "12 supported J in 85..107"):
            R.worst_sets(NAMES + ["J86"], diag)
        with self.assertRaisesRegex(R.Stop, "10 supported J in 85..107"):
            R.worst_sets([n for n in NAMES if n != "J90"], diag)
        with self.assertRaisesRegex(R.Stop, "11 from s5e"):
            R.worst_sets(NAMES, with_s5e(s5e[:11]))
        # Each case below breaks ONE condition and leaves every other count at the erratum's.
        cases = {
            "other supported cells, still 11 and a union of 22": ([n for n in NAMES if n != "J90"] + ["J86"], s5e),
            "13 from s5e, the extra one a supported J": (NAMES, s5e + [{"name": "J85"}]),
            "12 from s5e with one twice, 11 distinct and none supported": (
                NAMES, [{"name": "EW33"} if r["name"] == "J93" else r for r in s5e]),
            "an s5e name that is no functional": (NAMES, [{"name": "J999"}] + s5e[1:]),
            "a union of 21": (NAMES, [{"name": "J85"}] + s5e[1:]),
        }
        for label, (names, rows) in cases.items():
            with self.subTest(label):
                with self.assertRaisesRegex(R.Stop, "the worst-cell set is not the erratum's"):
                    R.worst_sets(names, with_s5e(rows))

    def test_the_real_functionals_at_full_size_give_the_same_b_bkg_and_stability(self):
        U, names = esa.functionals(json.loads((REPO / R.S5C_CONTRACT).read_text()))
        M16 = esa.cell_matrix(str(REPO / R.H2_DEFINITION))
        n = U.shape[1]
        self.assertEqual((U.shape, M16.shape), ((153, 65856), (16, 65856)))
        k = np.arange(n)
        x0 = 1.0 + 0.1 * np.sin(k)
        e_bkg = x0 * (1.0 + 0.004 * (np.cos(0.001 * k) + 1.5))
        b = R.b_bkg(U, e_bkg, x0)
        np.testing.assert_array_equal(b, (U @ e_bkg) / (U @ x0) - 1.0)
        self.assertEqual(b.shape, (153,))
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        rows, arrays = [], {}
        for j in JITS:
            x = x0 if j is None else x0 * (1.0 + 0.03 * np.cos((j + 1) * k * 0.37))
            p = Path(d.name) / "stability" / s_file("stab_control", j)
            save(p, {"xsec_flat": x, "shape": np.array([n])}, s_meta("R", j))
            rows.append({"path": M.norm(p), "sha256": M.sha256_bytes(p.read_bytes())})
            arrays[j] = x
        sigma = np.asarray(json.loads((REPO / R.SIGMA_RECEIPT).read_text())["sigma_rel_pct"], float) / 100.0
        got = R.stability_of(esa, rows, {r["path"]: r["sha256"] for r in rows}, U, sigma, M16)
        rel = np.array([(U @ arrays[j]) / (U @ x0) - 1.0 for j in M.JITTERS])
        self.assertEqual(got["stability"], {**esa.stability_stats(rel, sigma), "functionals_used": 153})
        np.testing.assert_array_equal(got["cell_sd"], esa.cell_sd(M16 @ x0, [M16 @ arrays[j] for j in M.JITTERS]))
        rows[0]["path"] = M.norm(Path(d.name) / "other" / "x.npz")
        with self.assertRaisesRegex(R.Stop, "in 2 directories"):
            R.stability_of(esa, rows, {}, U, sigma, M16)


# ----------------------------------------------------------------------------------------------- W5: the CLI
class T13Paths(Base):
    def test_no_w4_or_w5_file_names_an_original(self):
        """Spec §4 test 3. The forbidden strings are built from the committed files' own lines, with no literal copy:
        the two input originals and their directories from FD-STAB's committed queue, the original bank and detector
        roots and the detector's parent from relocation.json."""
        rel = json.loads((REPO / R.RELOCATION).read_text())
        forbidden = {rel["bank"][0], rel["detector_dir"][0], os.path.dirname(rel["detector_dir"][0])}
        queue = REPO / M.STATE / "5d-community-20261024/fd/receipts-stab-a1r/connect/queue.tsv"
        for line in queue.read_text().splitlines():
            cols = line.split("\t")
            for opt in ("--npz", "--bkg", "--bank", "--detector-dir"):
                if opt in cols:
                    v = cols[cols.index(opt) + 1]
                    forbidden |= {v, os.path.dirname(v)}
        self.assertGreaterEqual(len(forbidden), 6)
        self.assertTrue(all(s.startswith("/pscratch/") and len(s) > 30 for s in forbidden), "full paths, none a bare prefix")
        files = sorted(p for pat in ("fs4_manifest.py", "fs4_readout.py", "tests/*fs4_readout*") for p in ND.glob(pat) if p.is_file())
        self.assertEqual([p.name for p in files], ["fs4_manifest.py", "fs4_readout.py", "fs4_readout_mutation.py", "test_fs4_readout.py"])
        self.assertEqual([(p.name, i) for p in files for i, s in enumerate(sorted(forbidden)) if s in p.read_text()], [])
        # the two roots the manifest does name are the reused products' own, which cov2d cleared (spec §5, P6)
        for mine in (M.FD_ROOT, M.C3_DIR):
            self.assertFalse(any(mine == s or mine.startswith(s + "/") or s.startswith(mine + "/") for s in forbidden))


class T12ReadoutCli(Base):
    def repo(self, f) -> Path:
        """The stand-in repository, completed: the stand-in relocation and pins, and links to the real committed files."""
        for rel, doc in ((R.RELOCATION, RELOC), (R.PINS, PINS), (R.RATIO_RELOCATION, RATIO_RELOC)):
            (f.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (f.repo / rel).write_text(json.dumps(doc))
        for rel in (R.S5C_CONTRACT, R.SIGMA_RECEIPT, R.H2_DEFINITION, R.DIAG_RECEIPT, R.FD_READOUT):
            (f.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (f.repo / rel).symlink_to(REPO / rel)
        return f.repo

    def cli(self, f, mode, man, pins_ok=True, tamper=None):
        repo = self.repo(f)
        mpath = f.root / "read" / f"fs4-manifest-{mode}.json"
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(man))
        out = f.root / "read" / f"fs4-readout-{mode}.json"
        sha = {rel: M.sha256_bytes((repo / rel).read_bytes()) for rel in (R.RELOCATION, R.PINS, R.RATIO_RELOCATION)}
        buf = io.StringIO()
        sigma = {**json.loads((REPO / R.SIGMA_RECEIPT).read_text()), "sigma_rel_pct": [1.0] * 153}
        (repo / R.SIGMA_RECEIPT).unlink()
        (repo / R.SIGMA_RECEIPT).write_text(json.dumps(sigma))
        sigma_sha = M.sha256_bytes((repo / R.SIGMA_RECEIPT).read_bytes())
        if tamper:  # other bytes, the same JSON: only the sha256 the file is held to can refuse it
            p = repo / tamper
            data = p.read_bytes()
            p.unlink()
            p.write_bytes(data + b"\n")
        with mock.patch.object(R, "RELOCATION_SHA256", sha[R.RELOCATION]), \
                mock.patch.object(R, "PINS_SHA256", sha[R.PINS] if pins_ok else "0" * 64), \
                mock.patch.object(R, "RATIO_RELOCATION_SHA256", sha[R.RATIO_RELOCATION]), \
                mock.patch.object(esa, "SIGMA_RECEIPT_SHA256", sigma_sha), \
                mock.patch.object(esa, "functionals", lambda contract: (U_SMALL, list(NAMES))), \
                mock.patch.object(esa, "cell_matrix", lambda h2: M16_SMALL), redirect_stdout(buf), redirect_stderr(buf):
            rc = R.main([mode, "--manifest", str(mpath), "--repo", str(repo), "--out", str(out)])
        return rc, out, buf.getvalue(), mpath

    def test_the_smoke_cli_passes_and_records_what_it_read(self):
        f = self.fx()
        rc, out, said, mpath = self.cli(f, "smoke", f.manifest("smoke"))
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"], doc["mode"], doc["schema"]), (0, "PASS", "smoke", "fs4-t0-readout/1"))
        self.assertNotIn("rc", doc)
        self.assertEqual(sorted(doc["pins"]), sorted([R.RELOCATION, R.PINS, R.RATIO_RELOCATION]))  # the smoke reads these three only
        self.assertEqual(doc["manifest"], {"path": str(mpath), "sha256": M.sha256_bytes(mpath.read_bytes())})
        self.assertEqual(doc["code_sha256"], {n: M.sha256_bytes((ND / n).read_bytes()) for n in ("fs4_readout.py", "fs4_manifest.py")})
        self.assertEqual(json.loads(said.splitlines()[-1]), {"mode": "smoke", "verdict": "PASS", "failed_checks": [], "why": None})
        before = out.read_bytes()
        buf = io.StringIO()
        with redirect_stderr(buf):
            rc = R.main(["smoke", "--manifest", str(mpath), "--repo", str(f.repo), "--out", str(out)])
        self.assertEqual((rc, out.read_bytes() == before), (4, True))
        self.assertIn("refusing to overwrite", buf.getvalue())

    def test_the_smoke_cli_stops_with_exit_4_and_names_the_failed_check(self):
        f = self.fx()
        f.change(f.new("T0R", "S", "j1", witness=True), arrays=lambda a: a["xsec_flat"].__setitem__(1, 7.0))
        rc, out, said, _ = self.cli(f, "smoke", f.manifest("smoke"))
        self.assertEqual((rc, json.loads(out.read_text())["verdict"]), (4, "STOP"))
        self.assertEqual(json.loads(said.splitlines()[-1])["failed_checks"], ["witnesses"])

    def test_the_smoke_cli_holds_at_exit_3_on_an_incomplete_manifest(self):
        f = self.fx()
        f.new("T0B0", "S", "j1").unlink()
        rc, out, _, _ = self.cli(f, "smoke", f.manifest("smoke"))
        self.assertEqual((rc, json.loads(out.read_text())["verdict"]), (3, "INCOMPLETE"))

    def test_the_cli_stops_when_a_pinned_file_is_not_the_pinned_one(self):
        f = self.fx()
        rc, out, _, _ = self.cli(f, "smoke", f.manifest("smoke"), pins_ok=False)
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"]), (4, "STOP"))
        self.assertIn("pins.json is not the pinned file", doc["why"])
        self.assertNotIn("checks", doc)

    def test_each_pinned_file_is_refused_when_its_bytes_change(self):
        cases = [("smoke", R.RELOCATION), ("smoke", R.PINS), ("smoke", R.RATIO_RELOCATION), ("t0", R.RELOCATION),
                 ("t0", R.PINS), ("t0", R.RATIO_RELOCATION), ("t0", R.S5C_CONTRACT),
                 ("t0", R.H2_DEFINITION), ("t0", R.SIGMA_RECEIPT), ("t0", R.DIAG_RECEIPT), ("t0", R.FD_READOUT)]
        for mode, rel in cases:
            with self.subTest(mode=mode, file=rel.rsplit("/", 1)[1]):
                f = self.fx()
                rc, out, _, _ = self.cli(f, mode, f.manifest("smoke" if mode == "smoke" else "full"), tamper=rel)
                doc = json.loads(out.read_text())
                self.assertEqual((rc, doc["verdict"]), (4, "STOP"))
                self.assertEqual(doc["why"], f"Stop: {rel} is not the pinned file ({doc['pins'][rel][:8]}…)")

    def test_the_t0_cli_reads_t0_end_to_end(self):
        f = self.fx()
        rc, out, said, _ = self.cli(f, "t0", f.manifest())
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"], doc["mode"]), (0, "T0-READ", "t0"))
        self.assertEqual((doc["g3b"]["informative"], len(doc["b_bkg"]["T0R"]), doc["repair_at_T0"]["union_22"]["n"]), (True, 153, 22))
        self.assertEqual(sorted(doc["pins"]), sorted([R.RELOCATION, R.PINS, R.RATIO_RELOCATION, R.S5C_CONTRACT, R.H2_DEFINITION, R.SIGMA_RECEIPT,
                                                      R.DIAG_RECEIPT, R.FD_READOUT]))
        self.assertEqual((doc["pins"][R.S5C_CONTRACT], doc["pins"][R.H2_DEFINITION]), (R.S5C_CONTRACT_SHA256, R.H2_DEFINITION_SHA256))
        self.assertEqual(json.loads(said.splitlines()[-1])["verdict"], "T0-READ")

    def test_the_t0_cli_stops_at_exit_4_when_the_control_is_uninformative_or_a_file_moved(self):
        f = self.fx()
        man = f.manifest()
        f.change(f.reused("S", "j9"), arrays=lambda a: a["xsec_flat"].__setitem__(0, 1.5))
        rc, out, _, _ = self.cli(f, "t0", man)
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"]), (4, "STOP"))
        self.assertIn("Stop: ", doc["why"])
        self.assertIn("changed after the manifest was built", doc["why"])


if __name__ == "__main__":
    unittest.main()
