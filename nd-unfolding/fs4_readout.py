#!/usr/bin/env python3
"""Fix study step (iv), the T0 cells: the smoke readout and the T0 readout (W5).

Spec: docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/
STEP4-T0-INTERFACE-SPEC.md (§3 W5, §4 test 7, §5, §9 Q4/Q7); declaration FIX-STUDY-DECLARATION.md §1.3 (G3, G4),
§4.3, and its erratum 1 as corrected on 2026-12-10 (the worst-cell set has 22 functionals).

    fs4_readout.py smoke --manifest <fs4-manifest-smoke.json> --repo . --out <json>
    fs4_readout.py t0    --manifest <fs4-manifest-full.json>  --repo . --out <json>

Both read the manifest fs4_manifest.py built and never a product list of their own.

SMOKE (§5). PASS only if: every witness rerun equals its reused product, with at least one for each of S, B and C3;
E_sig of (T0,B0) equals E_sig of (T0,R) array for array, and each is a signal-only closure (signal_only true, zero
pseudo background events, no refinement, zero template rows); every (T0,B0) product is finite and every refinement
fit of every new product carries its cell's parameters (B0 100/8, R 400/31); and every file a closure opened under
the staged bank and detector roots is an entry of relocation.json with a digest in pins.json, while S and C3 rows
opened none. Otherwise STOP: the compute-director rules, and the 111 are not submitted.

T0 (§4.3's T0 part). The same validity checks on all the products, then:
- G3(b): the control (T0,R) must FAIL FD-STAB's bars on this input. The products are the credited ones (Q4), or the
  rerun family's. They are read by the bound ``estimator_stability_analyze.stability_products`` and graded by its
  ``stability_stats`` and ``g0_informative``. The committed FD-STAB readout's control figures are printed beside the
  result, as a comparison only.
- (T0,B0)'s own informativeness: reported only.
- b_bkg = X(E_bkg) / X(E_sig) - 1 on each of the bound analyzer's 153 functionals (Q7), for both cells.
- R's repair at T0, |b_bkg(T0,R)| / |b_bkg(T0,B0)|: a contrast. NO CRITERION is applied at T0. It is listed on all
  153, and on the erratum's set: the 11 supported functionals J<c> with 85 <= c <= 107, s5e's 12 worst cells, and
  their union of 22. The 12 cell indices in 85..107 that have no functional are named.
- s_control, FD-STAB §5.2's per-cell rounding SD of (T0,R): the floor input for T1's G4(a). Each closure's RMS and
  MAX residual is listed for both cells as an input for T1; nothing here grades them.

VERDICTS: smoke PASS / STOP; t0 T0-READ / UNINFORMATIVE / INVALID / FALLBACK-REQUIRED; either INCOMPLETE or STOP if
the manifest is. EXIT: 0 PASS or T0-READ; 3 INCOMPLETE; 4 anything else.

READS: products only through fs4_manifest.read_bytes (O_NOATIME), each checked against the manifest's sha256. While
the bound ``stability_products`` runs, ``numpy.load`` is rebound to that reader, and a file the manifest does not
name refuses.

MEASURES: the smoke's premises, G3(b), and T0's contrasts. CANNOT AUTHORIZE: the 111's submission (the
compute-director's GO), any T1 reading, or the adoption of any estimator.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fs4_manifest as M  # noqa: E402

SCHEMA = "fs4-t0-readout/1"
RC_INCOMPLETE, RC_STOP = 3, 4
# §4.1: the refinement classifier of each B factor. A test holds these equal to the bound modules' values.
REFINE = {"B0": {"n_estimators": 100, "num_leaves": 8}, "R": {"n_estimators": 400, "num_leaves": 31}}
CLOSURE_FAMILIES = ("B", "E")

STATE = "docs/orchestration/state"
_PINS_DIR = f"{STATE}/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/newpins-20261208"
RELOCATION = f"{_PINS_DIR}/relocation.json"
RELOCATION_SHA256 = "b66bc9c208d0be22cb4b8b96067d83ffad450ad4fecd31659b56f19aab23435e"
PINS = f"{_PINS_DIR}/pins.json"
PINS_SHA256 = "0eff51c02a8c9aa62b512d28483b859b2f47c114d562c166f33803746cbf499a"
# The T0 fix (2026-12-10): the staged copies of the generator F nulls' fine ratios, as fs4_t0_entry reads them
RATIO_RELOCATION = (f"{STATE}/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-fix/"
                    "ratio-relocation.json")
RATIO_RELOCATION_SHA256 = "827679e265e38c70d75ee2a6e2bfcca6f833225000a90f59cbd9aadbcf155212"
S5C_CONTRACT = f"{STATE}/s5c/contract.json"
S5C_CONTRACT_SHA256 = "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93"
SIGMA_RECEIPT = f"{STATE}/s5e/cand/assess_receipt.json"  # its sha256 is the bound analyzer's SIGMA_RECEIPT_SHA256
H2_DEFINITION = "nd-unfolding/pv-ladder/readouts/h2_definition.json"
H2_DEFINITION_SHA256 = "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"
FD_READOUT = f"{STATE}/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/readout/readout-2/fd_stab.json"
FD_READOUT_SHA256 = "653356ae56087ea74621e61a60c829d63be9a9f15b0b35941e641b22f0be8ea3"

# Erratum 1 (corrected 2026-12-10): G4(c)'s set. A functional J<c> exists only for a supported cell of partition_J.
DIAG_RECEIPT = f"{STATE}/s5e/diag/diag_receipt.json"
DIAG_RECEIPT_SHA256 = "f08807257df15b440fc1b4737296cda07eeead4dcf1bbee0b10de0a24d8d490c"
DIAG_KEY = ("D7", "refcap_effect_on_b0_worst_cells")
J_RANGE = (85, 107)
J_SUPPORTED = ("J85", "J88", "J89", "J90", "J91", "J93", "J94", "J97", "J98", "J106", "J107")
J_UNSUPPORTED = ("J86", "J87", "J92", "J95", "J96", "J99", "J100", "J101", "J102", "J103", "J104", "J105")
N_S5E, N_UNION = 12, 22


class Stop(Exception):
    """A premise of the readout failed: nothing further is computed."""


# ------------------------------------------------------------------------------------------------ the committed
def read_pinned(repo: Path, rel: str, sha256: str) -> dict:
    data = (Path(repo) / rel).read_bytes()
    if M.sha256_bytes(data) != sha256:
        raise Stop(f"{rel} is not the pinned file ({sha256[:8]}…)")
    return json.loads(data)


def staged_map(relocation: dict, pins: dict) -> dict:
    """The staged roots and, per staged file the stage copied, its pinned digest (cov2d's (i))."""
    roots = {"bank": relocation["bank"][1], "detector_dir": relocation["detector_dir"][1]}
    if roots != {"bank": pins["bank"], "detector_dir": pins["detector_dir"]}:
        raise Stop("relocation.json and pins.json name different staged roots")
    staged = set(relocation["files"].values())
    digest = {p: v.get("sha256") for p, v in pins["files"].items() if p in staged}
    return {"roots": roots, "digest": digest, "unpinned": sorted(relocation.get("staged_unpinned", {}).values())}


def add_ratios(staged: dict, ratio_relocation: dict) -> dict:
    """The staged map with the staged fine ratios: their root as a third root, each staged file's pinned digest."""
    root = str(ratio_relocation["stage_root"]).rstrip("/")
    digest = dict(staged["digest"])
    for f in ratio_relocation["files"]:
        if os.path.dirname(f["staged"]) != root or not M._HEX.match(str(f.get("sha256"))):
            raise Stop(f"ratio-relocation.json: {f.get('staged')} is not a file of {root} with a sha256")
        digest[f["staged"]] = f["sha256"]
    return {**staged, "roots": {**staged["roots"], "ratios": root}, "digest": digest}


def readout_staged(repo: Path, pinned=None) -> dict:
    """The staged map the readout checks opened files against: relocation.json and pins.json (staged_map), plus
    ratio-relocation.json (add_ratios), each read at its pin. ``pinned(rel, sha256)`` reads a pinned file (default:
    read_pinned on ``repo``)."""
    pinned = pinned or (lambda rel, sha256: read_pinned(repo, rel, sha256))
    return add_ratios(staged_map(pinned(RELOCATION, RELOCATION_SHA256), pinned(PINS, PINS_SHA256)),
                      pinned(RATIO_RELOCATION, RATIO_RELOCATION_SHA256))


def worst_sets(names: list, diag: dict) -> dict:
    """The erratum's set over the analyzer's functional names; every count is checked, none assumed."""
    lo, hi = J_RANGE
    in_range = [f"J{c}" for c in range(lo, hi + 1)]
    supported = [n for n in in_range if n in names]
    unsupported = [n for n in in_range if n not in names]
    node = diag
    for k in DIAG_KEY:
        node = node[k]
    s5e = [r["name"] for r in node]
    union = supported + [n for n in s5e if n not in supported]
    if tuple(supported) != J_SUPPORTED or tuple(unsupported) != J_UNSUPPORTED or len(s5e) != N_S5E \
            or len(set(s5e)) != N_S5E or any(n not in names for n in s5e) or len(union) != N_UNION:
        raise Stop(f"the worst-cell set is not the erratum's: {len(supported)} supported J in {lo}..{hi}, "
                   f"{len(s5e)} from s5e, union {len(union)}")
    return {"J85_J107_supported": supported, "s5e_worst": s5e, "union": union, "no_functional": unsupported}


# ---------------------------------------------------------------------------------------------------- the units
def new_units(man: dict) -> list:
    """Every NEW product of the manifest, cell rows and witness reruns alike, in one shape."""
    out = [dict(r, B=r["B"]) for r in man["rows"] if r["origin"] == "new"]
    for w in man["witnesses"]:
        if "fs4" in w:  # a witness that was read
            out.append({"cell": "T0R", "B": w["code_candidate"], "family": w["family"], "name": w["name"],
                        "role": "witness", "origin": "new", "finite": w["finite"], "fs4": w["fs4"],
                        "refinement": w["refinement"], "experiment": w["experiment"], "arrays": w["arrays"]})
    return out


def _label(u: dict) -> str:
    return f"{u['cell']}/{u['family']}/{u['name']}" + ("(witness)" if u["role"] == "witness" else "")


def identity_problems(u: dict) -> list:
    """The refinement-identity witness of one product: its cell's parameters on every refinement fit."""
    want, ref = REFINE[u["B"]], u.get("refinement") or {}
    out = []
    if u["origin"] == "new":
        fits = u["fs4"]["refine_fits"]
        if bool(ref.get("ran")) != bool(fits):
            out.append(f"refinement.ran is {ref.get('ran')!r} but {len(fits)} refinement fits were recorded")
        for i, fit in enumerate(fits):
            got = {k: fit.get(k) for k in want}
            if not M.same(got, want):
                out.append(f"refinement fit {i} has {got}, not {u['B']}'s {want}")
    if ref.get("ran"):
        got = {k: (ref.get("classifier_params") or {}).get(k) for k in want}
        if not M.same(got, want):
            out.append(f"refinement.classifier_params has {got}, not {u['B']}'s {want}")
    elif u["role"] != "E_sig":
        out.append("no refinement ran on a background-inclusive product")
    return [f"{_label(u)}: {p}" for p in out]


def esig_problems(u: dict) -> list:
    """§3 W2: the four fields of a signal-only closure."""
    ref, exp = u.get("refinement") or {}, u.get("experiment") or {}
    got = {"signal_only": u["fs4"].get("signal_only"), "pseudo_background_events": exp.get("pseudo_background_events"),
           "refinement.ran": ref.get("ran"), "refinement.n_template_rows": ref.get("n_template_rows")}
    want = {"signal_only": True, "pseudo_background_events": 0.0, "refinement.ran": False, "refinement.n_template_rows": 0}
    bad = [k for k in want if got[k] != want[k] or type(got[k]) is not type(want[k])]
    return [f"{_label(u)}: {k} is {got[k]!r}, not {want[k]!r}" for k in bad]


def opened_problems(u: dict, staged: dict) -> list:
    """cov2d's (i): every file opened under the staged roots is a relocation entry with a pinned digest."""
    block, out = u["fs4"], []
    if block.get("opened_roots") != staged["roots"]:
        return [f"{_label(u)}: opened_roots {block.get('opened_roots')} are not the staged roots"]
    opened = block["opened"]
    closure = u["family"] in CLOSURE_FAMILIES
    if closure and not opened:
        out.append("a closure recorded no opened file: the hook did not run")
    if not closure and opened:
        out.append(f"a {u['family']} row opened {len(opened)} files under the staged roots")
    for p in opened:
        if not any(p.startswith(r.rstrip("/") + "/") for r in staged["roots"].values()):
            out.append(f"{p} is recorded but is under neither staged root")
        elif not M._HEX.match(str(staged["digest"].get(p))):
            why = "staged but unpinned" if p in staged["unpinned"] else "not a relocation.json or ratio-relocation.json entry"
            out.append(f"{p} has no pinned digest ({why})")
    return [f"{_label(u)}: {p}" for p in out]


def esig_pair(man: dict) -> dict:
    rows = {r["cell"]: r for r in man["rows"] if r["family"] == "E" and r["name"] == "E_sig"}
    if sorted(rows) != sorted(M.CELLS):
        return {"present": sorted(rows), "equal": False, "problems": [f"E_sig is present in {sorted(rows)}, not both cells"]}
    equal = rows["T0R"]["arrays"] == rows["T0B0"]["arrays"]
    return {"present": sorted(rows), "equal": equal,
            "problems": [] if equal else ["E_sig of (T0,B0) differs from E_sig of (T0,R) (P4)"]}


def common_checks(man: dict, staged: dict) -> dict:
    """The checks the smoke and T0 share. Each entry: {"pass": bool, "problems": [...]}."""
    units = new_units(man)
    wit = man["witnesses"]
    fams = {f: [w for w in wit if w["family"] == f] for f in M.REUSED_FAMILIES}
    rerun = {f for f, v in man["families"].items() if v.get("source") == "rerun"}
    w_problems = [f"no witness rerun for family {f}" for f in fams if not fams[f] and f not in rerun]
    w_problems += [f"witness {w['family']}/{w['name']} is not equal to {w['reuses']}: arrays {w.get('arrays_differ')}, "
                   f"meta {w.get('meta_differ')}" for w in wit if not w.get("equal")]
    w_problems += [f"witness {w['family']}/{w['name']} was compared with {w['reuses']}, whose sha256 {str(w.get('reused_sha256'))[:8]}… "
                   f"is not the committed pin {str(w.get('reused_pin'))[:8]}…" for w in wit if w.get("equal") and not w.get("reused_is_pinned")]
    b0 = [u for u in units if u["cell"] == "T0B0"]
    finite = [f"{_label(u)}: a non-finite value" for u in units if not u["finite"]]
    esig = esig_pair(man)
    checks = {
        "witnesses": w_problems,
        "esig_equal": esig["problems"],
        "esig_fields": [p for u in units if u["role"] == "E_sig" for p in esig_problems(u)],
        "finite": finite + ([] if any(u["family"] == "S" for u in b0) else ["no (T0,B0) S product: P3 has no unfold"]),
        "refinement_identity": [p for u in units for p in identity_problems(u)],
        "opened_files": [p for u in units for p in opened_problems(u, staged)],
    }
    return {k: {"pass": not v, "problems": v} for k, v in checks.items()}


def manifest_gate(man: dict, mode: str):
    """(verdict, rc) if the manifest itself stops the readout, else None."""
    if man.get("schema") != M.SCHEMA or man.get("mode") != mode:
        return "STOP", RC_STOP
    if man.get("verdict") == "INCOMPLETE":
        return "INCOMPLETE", RC_INCOMPLETE
    if man.get("verdict") != "BUILT":
        return "STOP", RC_STOP
    return None


def smoke(man: dict, staged: dict) -> dict:
    gate = manifest_gate(man, "smoke")
    if gate:
        return {"verdict": gate[0], "rc": gate[1], "why": man.get("refusals") or man.get("missing") or "not a smoke manifest"}
    checks = common_checks(man, staged)
    ok = all(c["pass"] for c in checks.values())
    return {"verdict": "PASS" if ok else "STOP", "rc": 0 if ok else RC_STOP, "checks": checks,
            "witness_code_sha256": {f"{w['family']}/{w['name']}": w.get("code_sha256") for w in man["witnesses"]},
            "n_new_products": len(new_units(man))}


# ------------------------------------------------------------------------------------------------------- T0
@contextmanager
def manifest_load(allowed: dict):
    """Rebind numpy.load for the bound analyzer's reads: O_NOATIME, and only the manifest's files at its digests."""
    orig = np.load

    def load(file, *args, **kwargs):
        p = M.norm(file)
        if p not in allowed:
            raise Stop(f"the bound analyzer opened {p}, which the manifest does not name")
        data = M.read_bytes(p)
        if M.sha256_bytes(data) != allowed[p]:
            raise Stop(f"{p} changed after the manifest was built")
        return orig(io.BytesIO(data), *args, **kwargs)

    np.load = load
    try:
        yield
    finally:
        np.load = orig


def arrays_of(row: dict) -> dict:
    data = M.read_bytes(row["path"])
    if M.sha256_bytes(data) != row["sha256"]:
        raise Stop(f"{row['path']} changed after the manifest was built")
    z = np.load(io.BytesIO(data), allow_pickle=False)
    return {n: np.asarray(z[n], float) for n in z.files if n != "meta"}


def stability_of(esa, rows: list, allowed: dict, U: np.ndarray, sigma: np.ndarray, M16: np.ndarray) -> dict:
    """One cell's stability statistic, by the bound analyzer's own reader and criteria (its ``run``, lines 292-299)."""
    dirs = sorted({os.path.dirname(r["path"]) for r in rows})
    if len(dirs) != 1:
        raise Stop(f"a cell's S products are in {len(dirs)} directories, not one")
    with manifest_load(allowed):
        try:
            base, jits = esa.stability_products(Path(dirs[0]), "control")
        except SystemExit as exc:
            raise Stop(f"the bound analyzer refused the S products in {dirs[0]}: {exc}") from None
    Fb = U @ base
    ok = (Fb != 0) & np.isfinite(sigma) & (sigma > 0)
    if int(ok.sum()) != esa.N_FUNCTIONALS:
        raise Stop(f"{int(ok.sum())} usable functionals, not s5e's {esa.N_FUNCTIONALS}")
    rel = np.array([(U @ x)[ok] / Fb[ok] - 1.0 for x in jits])
    stats = {**esa.stability_stats(rel, sigma[ok]), "functionals_used": int(ok.sum())}
    return {"stability": stats, "directory": dirs[0], "cell_sd": esa.cell_sd(M16 @ base, [M16 @ x for x in jits]).tolist()}


def b_bkg(U: np.ndarray, e_bkg: np.ndarray, e_sig: np.ndarray) -> np.ndarray:
    """§4.3: X(background-inclusive) / X(signal-only) - 1, per functional."""
    fb, fs = U @ e_bkg, U @ e_sig
    if not (np.all(np.isfinite(fb)) and np.all(np.isfinite(fs)) and np.all(fs != 0)):
        raise Stop("a functional of an expectation closure is non-finite, or zero in the signal-only one")
    return fb / fs - 1.0


def repair_contrast(names: list, b_r: np.ndarray, b_b0: np.ndarray, sets: dict) -> dict:
    """|b_bkg(T0,R)| / |b_bkg(T0,B0)| per functional. A zero denominator reads None. No criterion is applied."""
    num, den = np.abs(b_r), np.abs(b_b0)
    ratio = [None if d == 0 else float(n / d) for n, d in zip(num, den)]
    by_name = dict(zip(names, ratio))

    def view(subset):
        vals = [by_name[n] for n in subset]
        good = [v for v in vals if v is not None]
        return {"names": list(subset), "ratio": vals, "n": len(subset),
                "zero_denominator": [n for n in subset if by_name[n] is None],
                "max": max(good) if good else None, "median": float(np.median(good)) if good else None}

    return {"criterion": None, "note": "a contrast at T0; G4(c)'s bound is read at T1 only",
            "all_153": view(names), "union_22": view(sets["union"]),
            "J85_J107_supported_11": view(sets["J85_J107_supported"]), "s5e_worst_12": view(sets["s5e_worst"]),
            "cells_in_85_107_with_no_functional": sets["no_functional"]}


def t0(man: dict, staged: dict, repo: Path, esa, contract: dict, sigma_receipt: dict, h2_definition: str,
       diag: dict, fd_readout: dict) -> dict:
    gate = manifest_gate(man, "full")
    if gate:
        return {"verdict": gate[0], "rc": gate[1], "why": man.get("refusals") or man.get("missing") or "not a full manifest"}
    need = sorted(f for f, v in man["families"].items() if v.get("source") == "reused" and not v.get("credited"))
    checks = common_checks(man, staged)
    if need:
        # An unequal witness IS the fallback's own cause; any other failed check is a validity failure and is not hidden.
        other = sorted(k for k, c in checks.items() if not c["pass"] and k != "witnesses")
        return {"verdict": "INVALID" if other else "FALLBACK-REQUIRED", "rc": RC_STOP,
                "families_not_credited": {f: man["families"][f] for f in need}, "checks": checks,
                "why": "a reused family failed §4.2's checks; its fallback rows must run before T0 is read"
                       + (f"; and these checks failed: {other}" if other else "")}
    rows = man["rows"]
    reused = [r for r in rows if r["origin"] == "reused"]
    checks["reused_refinement_identity"] = (lambda v: {"pass": not v, "problems": v})(
        [p for r in reused for p in identity_problems(r)])
    checks["reused_finite"] = (lambda v: {"pass": not v, "problems": v})(
        [f"{_label(r)}: a non-finite value" for r in reused if not r["finite"]])

    def cell_rows(cell, family):
        return [r for r in rows if r["cell"] == cell and r["family"] == family]

    det = {}
    for cell in M.CELLS:
        pair = {r["name"]: r["arrays"] for r in cell_rows(cell, "B") if r["name"] in M.DETERMINISM_PAIR}
        det[cell] = len(pair) == 2 and pair[M.DETERMINISM_PAIR[0]] == pair[M.DETERMINISM_PAIR[1]]
    checks["determinism_pair"] = {"pass": all(det.values()), "problems": [
        f"{c}: the closures {M.DETERMINISM_PAIR} are not bitwise equal" for c, ok in det.items() if not ok]}

    U, names = esa.functionals(contract)
    names = list(names)
    if list(sigma_receipt["functional_names"]) != names:
        raise Stop("the sigma receipt's functionals are not s5c's reported functionals")
    sigma = np.asarray(sigma_receipt["sigma_rel_pct"], float) / 100.0
    M16 = esa.cell_matrix(h2_definition)
    sets = worst_sets(names, diag)
    allowed = {r["path"]: r["sha256"] for r in rows}
    stab = {cell: stability_of(esa, cell_rows(cell, "S"), allowed, U, sigma, M16) for cell in M.CELLS}
    control = stab["T0R"]["stability"]
    informative = bool(esa.g0_informative(control))
    committed = fd_readout["stability"]["control"]
    keys = ("mean_median", "mean_max", "se_median", "se_max", "worst_pair_max")
    g3b = {"control_cell": "(T0,R)", "source": man["families"]["S"]["source"], "stability": control,
           "informative": informative, "bounds": {"mean_median": esa.BOUND_MEDIAN, "mean_max": esa.BOUND_MAX},
           "committed_fd_stab_control": {"file": FD_READOUT, "values": {k: committed[k] for k in keys},
                                         "max_abs_difference": max(abs(control[k] - committed[k]) for k in keys),
                                         "note": "a comparison only; no verdict reads it"}}

    xs, closures, e_bkg = {}, {}, {}
    for cell in M.CELLS:
        by = {(r["family"], r["name"]): r for r in rows if r["cell"] == cell}
        e_bkg[cell] = by[("B", M.DETERMINISM_PAIR[0])]
        if cell == "T0R":  # Q1: E_bkg of (T0,R) IS the B witness rerun, where the list names one
            e_bkg[cell] = next((w for w in man["witnesses"] if w.get("e_bkg")), e_bkg[cell])
        xs[cell] = {"E_bkg": arrays_of(e_bkg[cell])["xsec_flat"], "E_sig": arrays_of(by[("E", "E_sig")])["xsec_flat"]}
        closures[cell] = {}
        for r in cell_rows(cell, "B"):
            a = arrays_of(r)
            if "xtrue_flat" not in a:
                raise Stop(f"{r['path']}: a closure with no truth array")
            rms, mx, _ = esa.bias_metrics((M16 @ a["xsec_flat"]) / (M16 @ a["xtrue_flat"]) - 1.0)
            closures[cell][r["name"]] = {"rms": rms, "max": mx}
    b = {cell: b_bkg(U, xs[cell]["E_bkg"], xs[cell]["E_sig"]) for cell in M.CELLS}
    ok = all(c["pass"] for c in checks.values())
    verdict = "INVALID" if not ok else "T0-READ" if informative else "UNINFORMATIVE"
    return {"verdict": verdict, "rc": 0 if verdict == "T0-READ" else RC_STOP, "checks": checks, "g3b": g3b,
            "t0b0_informativeness": {"stability": stab["T0B0"]["stability"],
                                     "fails_the_bars": bool(esa.g0_informative(stab["T0B0"]["stability"])),
                                     "note": "reported only; no adoption reads it (§1.3 G3)"},
            "functional_names": names,
            "b_bkg": {"definition": "X(E_bkg) / X(E_sig) - 1 on the two noise-free expectation closures (§4.3)",
                      "T0R": b["T0R"].tolist(), "T0B0": b["T0B0"].tolist(),
                      "E_bkg_products": {cell: {"path": e_bkg[cell]["path"], "sha256": e_bkg[cell]["sha256"]} for cell in M.CELLS}},
            "repair_at_T0": repair_contrast(names, b["T0R"], b["T0B0"], sets),
            "s_control": {"definition": "FD-STAB §5.2 cell_sd of (T0,R): the floor input for T1's G4(a)",
                          "T0R": stab["T0R"]["cell_sd"], "T0B0_reported_only": stab["T0B0"]["cell_sd"]},
            "closures_for_T1": {"note": "RMS and MAX of X/Xtrue - 1 on the 16 reporting cells; nothing here grades them",
                                **closures},
            "families": {f: {k: v.get(k) for k in ("source", "credited", "rows")} for f, v in man["families"].items()}}


# ------------------------------------------------------------------------------------------------------ the CLI
def run(a) -> int:
    if a.out.exists():
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return RC_STOP
    repo = Path(a.repo)
    doc = {"schema": SCHEMA, "mode": a.cmd}
    pins = {}

    def pinned(rel: str, sha256: str) -> dict:
        pins[rel] = sha256
        return read_pinned(repo, rel, sha256)

    try:
        raw = Path(a.manifest).read_bytes()
        man = json.loads(raw)
        doc["manifest"] = {"path": M.norm(a.manifest), "sha256": M.sha256_bytes(raw)}
        staged = readout_staged(repo, pinned)
        if a.cmd == "smoke":
            doc.update(smoke(man, staged))
        else:
            import estimator_stability_analyze as esa
            contract = pinned(S5C_CONTRACT, S5C_CONTRACT_SHA256)
            pinned(H2_DEFINITION, H2_DEFINITION_SHA256)  # the bound cell_matrix reads it by its path
            sigma = pinned(SIGMA_RECEIPT, esa.SIGMA_RECEIPT_SHA256)
            diag = pinned(DIAG_RECEIPT, DIAG_RECEIPT_SHA256)
            fd_readout = pinned(FD_READOUT, FD_READOUT_SHA256)
            doc.update(t0(man, staged, repo, esa, contract, sigma, str(repo / H2_DEFINITION), diag, fd_readout))
    except (Stop, M.Refusal, M.Missing) as exc:
        doc.update(verdict="STOP", rc=RC_STOP, why=f"{type(exc).__name__}: {exc}")
    doc["pins"] = pins  # each committed file this run read, with the sha256 it was held to
    doc["code_sha256"] = {f.name: M.sha256_bytes(f.read_bytes()) for f in (Path(__file__).resolve(), Path(M.__file__).resolve())}
    doc["label"] = "step (iv) T0; relative quantities on pseudo-data only; no data read; no estimator adopted"
    rc = doc.pop("rc")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    failed = sorted(k for k, c in doc.get("checks", {}).items() if not c["pass"])
    print(json.dumps({"mode": a.cmd, "verdict": doc["verdict"], "failed_checks": failed, "why": doc.get("why")}))
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("smoke", "t0"):
        s = sub.add_parser(name)
        s.add_argument("--manifest", required=True)
        s.add_argument("--repo", default=".")
        s.add_argument("--out", required=True, type=Path)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
