#!/usr/bin/env python3
"""The run-period block of the version-2 result, on the 16 reporting cells, in version 1's 5B readout form.

    python3 v2_run_periods.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW.json

Version 1's reader (``fd_ct_periods.run_periods``) reads a cluster directory of its own deploy. This program reads the
version-2 class instead: its verified manifest, its table, and the pinned MC truths. The arithmetic is the same:

    r_X = x_X / T_X,   mbar = sum_X e_X r_X,   g_X = r_X / mbar - 1,   V2 = sum_X e_X^2,   k = V2 / (1 - V2)
    C_rel = k sum_X e_X g_X g_X^T

with x_X and T_X the cell integrals of period X's data unfold and of its own MC truth, and e_X its share of the exposure.
C_rel is relative to each cell; the block in absolute units is C_rel times f f^T.

INPUTS.json (``v2-run-periods-inputs/1``): ``definition``; the pinned files ``h2_definition``, ``assembly`` (version 1's
layout), ``cresp``, ``members_table``, ``manifest``, ``report`` and ``readout_5a`` ({path, sha256}; ``readout_5a`` may be null);
``source_assembly_sha256``, the version-2 file that ``assembly`` was converted from; ``rosters``, a list of pinned rosters; ``root``, where the manifest's paths start; ``truths``, {PA, PB, PC: pinned file}; and ``exposure``, {path, sha256} of the
committed 5B readout whose exposure shares are used. Pot times flux is the same data at either definition.

A missing truth, or one made for other events than the period's members, is refused. No value is printed.

MEASURES: arithmetic on the declared products. CANNOT AUTHORIZE: a release, the cause of a period difference, any claim.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fd_ct_periods as cp  # noqa: E402
import v2_cresp as vc  # noqa: E402
import v2_s1_assemble as va  # noqa: E402
from v2_union_cells import exact_keys, pinned_bytes, refuse, strict_json  # noqa: E402
import fd_ct_5b_audit as au  # noqa: E402  (p_block, kfac: the block's formula, as version 1's audit rebuilt it)

ct, sa, PER = cp.ct, cp.sa, cp.PER
SCHEMA = "v2-run-periods-inputs/1"
KEYS = ("schema", "definition", "h2_definition", "assembly", "source_assembly_sha256", "cresp", "members_table", "rosters", "manifest",
        "report", "root", "truths", "exposure", "readout_5a")
STATUS = "PRELIMINARY"


def stem(P: str, b: int | None) -> str:
    return cp.unf_path(Path(), P, b).name.removesuffix(".npz")


def npz(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: np.asarray(z[k]) for k in z.files}


def fine(a: dict, what: str) -> np.ndarray:
    x = np.asarray(a["xsec_flat"], float)
    if x.shape != (int(np.prod(sa.s1.fine_shape())),) or not np.all(np.isfinite(x)):
        refuse(f"{what}: xsec_flat has shape {x.shape} or a non-finite value")
    return x


def load_members(d: dict, base: Path) -> tuple[dict, dict, dict]:
    """The 33 period unfolds, each checked: {P: {b: fine values}}, {P: {b: sha256}}, {P: its input npz}."""
    pins = vc.table_pins(pinned_bytes(d["members_table"], base, "the members' table"), "periods139")
    manifest = {**d["manifest"], "root": d["root"], "report": d["report"]}
    members, stems = va.load_class("periods", {"manifests": [manifest], "rosters": d["rosters"]}, base, d["definition"])
    want = {stem(P, b): (P, b) for P in PER for b in (None, *cp.BOOT[P])}
    if not set(members) == stems == set(pins) == set(want):
        refuse(f"the manifest, the roster and the table are not the {len(want)} period members")
    if len({m["product_sha256"] for m in members.values()}) != len(want):
        refuse("two period members have the same product")
    xs, used, source = {P: {} for P in PER}, {P: {} for P in PER}, {}
    for name, (P, b) in want.items():
        m = members[name]
        raw = pinned_bytes({"path": str(m["product"]), "sha256": m["product_sha256"]}, base, name)
        if source.setdefault(P, pins[name][0]) != pins[name][0]:
            refuse(f"{name}: {P}'s members were made from two input files")
        sa.check_meta(m["product"], "s5p-numerics/1", 42, False,
                      {"construction": "data", "truth": "nominal", "bootstrap_seed": b, "jitter_seed": None, "coords": "float32",
                       "input_npz_sha256": pins[name][0], "bkg_dump_sha256": pins[name][1]})
        xs[P][b], used[P][str(b)] = fine(npz(raw), name), m["product_sha256"]
    if len(set(source.values())) != len(PER):
        refuse("two periods were made from the same input file")
    return xs, used, source


def load_truths(d: dict, base: Path, source: dict) -> tuple[dict, dict]:
    """Each period's MC truth on the fine grid, made by this checkout's tool from that period's own input npz."""
    exact_keys(d["truths"], PER, "inputs: truths")
    out, used = {}, {}
    for P in PER:
        a = npz(pinned_bytes(d["truths"][P], base, f"{P}'s MC truth"))
        m = strict_json(str(a["meta_json"]).encode(), f"{P}'s MC truth: meta_json")
        if (m.get("schema"), m.get("npz_sha256")) != ("s5p-mc-truth-pred/1", source[P]):
            refuse(f"{P}'s MC truth was not made from the input of {P}'s members")
        if m.get("code_sha256") != sa.sha256(_ND / "s5p_mc_truth_pred.py"):
            refuse(f"{P}'s MC truth was not made by this checkout's s5p_mc_truth_pred.py")
        out[P], used[P] = fine(a, f"{P}'s MC truth"), d["truths"][P]["sha256"]
    return out, used


def exposure_shares(raw: bytes) -> dict:
    r = strict_json(raw, "the exposure readout")
    e = (r.get("constants") or {}).get("exposure_share")
    if r.get("schema") != "fd-ct-5b-periods/1" or not isinstance(e, dict) or set(e) != set(PER) \
            or not all(type(v) is float and 0 < v < 1 for v in e.values()) or abs(sum(e.values()) - 1) > 1e-12:
        refuse("the exposure readout does not hold three shares that sum to 1")
    return {P: e[P] for P in PER}


def block(x: dict, T: dict, e: dict, D: dict, M: np.ndarray, g5a: dict | None) -> dict:
    """Version 1's comparisons, C_PL,5D, its noise floor and the offsets, from the cell integrals. M is relative."""
    Mi, r, one = np.linalg.inv(M), {P: x[P] / T[P] for P in PER}, np.ones(cp.N_CELLS)
    comps = {}
    pairs = (("PB", "PA"), ("PC", "PA"), ("PC", "PB"))
    for n, d in pairs:
        comps[f"raw_{n}/{d}"] = cp.assess(x[n] / x[d] - 1.0, x[n], x[d], None, None, {n: one, d: -one}, D, Mi)
    for n, d in pairs:
        comps[f"dr_{n}/{d}"] = cp.assess(r[n] / r[d] - 1.0, x[n], x[d], T[n], T[d], {n: one, d: -one}, D, Mi)
    for n, d in pairs:
        comps[f"mc_{n}/{d}"] = cp.assess(T[n] / T[d] - 1.0, T[n], T[d], None, None, None, D, Mi)
    C, g = au.p_block(r, e)
    k = au.kfac(e)
    gn = [{P: D[P][i] - sum(e[Y] * D[Y][i] for Y in PER) for P in PER} for i in range(cp.N_BOOT)]
    Cn = np.mean([k * sum(e[P] * np.outer(h[P], h[P]) for P in PER) for h in gn], axis=0)
    lam = np.linalg.eigvalsh(C)
    floor = max(cp.TOL * lam.max(), cp.EIG_FLOOR)
    rank, ident = int(np.sum(lam > floor)), float(np.max(np.abs(sum(e[P] * g[P] for P in PER))))
    if rank > 2 or lam.min() < -floor or ident > 1e-9:
        refuse(f"the run-period block has rank {rank}, smallest eigenvalue {lam.min():.3e}, sum e g {ident:.3e}")
    sig_m, sig_c, sig_n = np.sqrt(np.diag(M)), np.sqrt(np.diag(C)), np.sqrt(np.diag(Cn))
    off = {}
    for P in PER:
        s = np.sqrt(np.mean([h[P] ** 2 for h in gn], axis=0))
        off[P] = {"g_5b": g[P].tolist(), "g_5b_noise_sigma": s.tolist()}
        if g5a is not None:
            dlt = g[P] - np.asarray(g5a[P], float)
            off[P].update(g_5a=list(g5a[P]), difference=dlt.tolist(), abs_difference_over_noise=(np.abs(dlt) / s).tolist(),
                          abs_difference_over_noise_summary=ct.summary(np.abs(dlt) / s), difference_chi2_M=float(dlt @ Mi @ dlt))
    return {"k": k, "comparisons": comps, "g_vs_5A": {"label": cp.LABELS["vs_5a"], "periods": off}, "sigma_rel_M": sig_m.tolist(),
            "C_PL5D": {"label": cp.LABELS["cpl"], "C_PL5D_rel": C.tolist(), "rank": rank, "sigma_rel": sig_c.tolist(),
                       "sigma_rel_summary": ct.summary(sig_c), "sigma_ratio_to_M": (sig_c / sig_m).tolist(),
                       "sigma_ratio_to_M_summary": ct.summary(sig_c / sig_m), "trace_share": float(np.trace(C) / np.trace(M + C)),
                       "noise_floor_sigma_rel": sig_n.tolist(), "sigma_ratio_to_noise_floor": (sig_c / sig_n).tolist()}}


def run(inputs: Path, expect_sha256: str, out: Path) -> dict:
    d = strict_json(pinned_bytes({"path": str(inputs.resolve()), "sha256": expect_sha256}, Path("/"), "the inputs file"),
                    "the inputs file")
    exact_keys(d, KEYS, "the inputs file")
    if d["schema"] != SCHEMA or d["definition"] != "139":
        refuse(f"inputs: schema {d['schema']!r}, definition {d['definition']!r}")
    if out.exists() or out.is_symlink():
        refuse(f"{out} exists")
    base = inputs.resolve().parent
    for k in ("h2_definition", "assembly", "cresp", "members_table", "manifest", "report", "exposure"):
        exact_keys(d[k], ("path", "sha256"), f"inputs: {k}")
    if not isinstance(d["rosters"], list) or not d["rosters"]:
        refuse("inputs: rosters is not a list of pinned files")

    def full(pin):
        return base / pin["path"]                              # an absolute path stays as it is
    if d["h2_definition"]["sha256"] != sa.DEFINITION_SHA256:
        refuse("inputs: h2_definition is not the definition of the 16 cells")
    vc.check_assembly(d, base)
    U = sa.functional_matrix(sa.fine_map(full(d["h2_definition"])))
    with mock.patch.dict(ct.PINS, {"s1_npz": d["assembly"]["sha256"], "cresp": d["cresp"]["sha256"]}), \
            contextlib.redirect_stdout(io.StringIO()):
        S = ct.common(SimpleNamespace(s1_npz=full(d["assembly"]), cresp=full(d["cresp"])), U)
    xs, used, source = load_members(d, base)
    truths, truth_sha = load_truths(d, base, source)
    e = exposure_shares(pinned_bytes(d["exposure"], base, "the exposure readout"))
    g5a = None
    if d["readout_5a"] is not None:
        g5a = strict_json(pinned_bytes(d["readout_5a"], base, "the 5A readout"), "the 5A readout")["variants"]["central"]["g"]
    x, T = {P: U @ xs[P][None] for P in PER}, {P: U @ truths[P] for P in PER}
    if not all(np.all(U @ v > 0) for P in PER for v in xs[P].values()) or not all(np.all(T[P] > 0) for P in PER):
        refuse("a cell integral of an unfold or a truth is not positive")
    D = {P: [U @ xs[P][b] / x[P] - 1.0 for b in cp.BOOT[P]] for P in PER}
    b = block(x, T, e, D, S["M"] / S["ff"], g5a)
    doc = {"schema": "fd-ct-5b-periods/1", "status": STATUS, "definition": d["definition"],
           "labels": {"what": cp.LABELS["periods"], **{k: cp.LABELS[k] for k in ("cpl", "vs_5a", "contrast", "no_threshold",
                                                                                "not_citable_for")}},
           "cells": ct.cells(), "cell_sets": {"pz_lo": ct.cells(cp.PZ_LO), "pz_hi": ct.cells(cp.PZ_HI)},
           "constants": {"periods": {"PA": "1A-1F", "PB": "1G 1L 1M", "PC": "1N-1P"}, "exposure_share": e, "k": b.pop("k"),
                         "n_boot": cp.N_BOOT, "bootstrap_seeds": {P: list(cp.BOOT[P]) for P in PER},
                         "metric": "M = (C_total + C_resp) / (f f^T)"},
           **b,
           "inputs_sha256": {"inputs_file": expect_sha256, "s1_npz": d["assembly"]["sha256"],
                             "source_assembly": d["source_assembly_sha256"], "cresp": d["cresp"]["sha256"],
                             "definition": sa.DEFINITION_SHA256, "unfolds": used, "input_npz": source, "truths": truth_sha,
                             "manifest": d["manifest"]["sha256"], "report": d["report"]["sha256"],
                             "rosters": [p["sha256"] for p in d["rosters"]], "members_table": d["members_table"]["sha256"],
                             "exposure": d["exposure"]["sha256"],
                             "readout_5a": d["readout_5a"] and d["readout_5a"]["sha256"]},
           "code_sha256": {Path(m).name: sa.sha256(Path(m).resolve())
                           for m in (__file__, cp.__file__, ct.__file__, au.__file__, sa.__file__, va.__file__, vc.__file__)}}
    raw = (json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n").encode()
    va.write_new(out, raw)
    return {"wrote": str(out), "sha256": hashlib.sha256(raw).hexdigest()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--expect-inputs-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    print(json.dumps(run(a.inputs, a.expect_inputs_sha256, a.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
