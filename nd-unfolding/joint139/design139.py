#!/usr/bin/env python3
"""The numbers of JOINT-139 that a design file may not choose, and the check of the files that it names.

``check(design)`` stops unless the design has the declaration's versions, factor for the report, looks, family, generators, seeds, minimum and
maximum counts and power sets, and unless every prediction, every shift and every file made from the data has the sha256 that the design records. s5p_joint.py and
s5p_seqstop.py call it before they open a result, for every design with ``versions`` or ``product_form``. ``check_pilot`` is the same for the design from which V is built.

MEASURES: nothing. CANNOT AUTHORIZE: a design.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

GENERATORS = ("mnvtune_v1", "genie_cv", "genie_mec", "nuwro_cv", "gibuu_cv")
NEED = {"mnvtune_v1": 1200, "genie_cv": 1200}                                # the power statements use these two
RULES = {
    "alpha_family": 0.05, "factor_report": 3, "versions": {"c": [0.0, 0.5, 1.0], "k": [-1.0, -0.5, 0.0, 0.5, 1.0]}, "looks": [*range(200, 1801, 200), 1999],
    "nulls": {g: {"seed_base": 2200000 + 20000 * i, "surrogate_seed0": 2700000 + 20000 * i, "domain": "pz_lt_6" if g == "gibuu_cv" else None, "min": NEED.get(g, 0), "max": 1999,
                  "fine_step": g != "mnvtune_v1"} for i, g in enumerate(GENERATORS)},
    "power": {f"{p}-{g}": {"seed_base": 2451000 + 10000 * (3 * i + n), "surrogate_seed0": 2951000 + 10000 * (3 * i + n), "n": 200, "null": g}
              for i, g in enumerate(GENERATORS[:2]) for n, p in enumerate(("P1", "P2", "P3"))}}
DATA = {"lateral_endpoints": ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS"), "data_jitters": 20}
PILOT = {"seed_base": 2150000, "n": 200}


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def declared(design: dict) -> dict:
    """What the design says about everything in RULES, in the same form. A generator without a claim counts as one with a fine-bin step: MnvTune can't be one."""
    out = {k: design.get(k) for k in ("alpha_family", "factor_report", "versions", "looks")}
    out["nulls"] = {g: {"seed_base": (s.get("form") or {}).get("seed_base"), "surrogate_seed0": s.get("surrogate_seed0"), "domain": s.get("domain"), "min": (s.get("calibration_n") or {}).get("min"),
                        "max": (s.get("calibration_n") or {}).get("max"), "fine_step": "none" not in (design.get("m1_shift") or {}).get(g, {"none": 0}) or bool(s.get("no_claim"))} for g, s in design["nulls"].items()}
    out["power"] = {k: {"seed_base": (s.get("form") or {}).get("seed_base"), "surrogate_seed0": s.get("surrogate_seed0"), "n": s.get("n"), "null": s.get("null")} for k, s in design["power"].items()}
    return out


def differences(want, got, at="") -> list:
    if isinstance(want, dict) and isinstance(got, dict):
        return [d for k in sorted({*want, *got}, key=str) for d in differences(want.get(k, "nothing"), got.get(k, "nothing"), f"{at}{k}.")]
    return [] if want == got else [f"{at[:-1]} is {got}, declared {want}"]


def check_files(design: dict) -> None:
    ends = design["lateral_endpoints"]
    if tuple(sorted(ends)) != tuple(DATA["lateral_endpoints"]) or any(len(p) != 2 for p in ends.values()) or len(design["data_jitters"]) != DATA["data_jitters"]:
        raise SystemExit("the design has other lateral versions or another number of rounding repeats than declared")
    used = [design["data_central"], *design["data_jitters"], *(p for pair in ends.values() for p in pair), *(s["prediction"] for s in design.get("nulls", {}).values())]
    sums = design.get("inputs_sha256") or {}
    for p in used:
        if p not in sums or sha256(p) != sums[p]:
            raise SystemExit(f"{p}: not at the sha256 of the design, or without one")


def check(design: dict) -> None:
    wrong = differences(RULES, declared(design))
    if wrong:
        raise SystemExit(f"the design differs from the declaration in {len(wrong)} places; first: {wrong[0]}")
    check_files(design)
    for table in ("process_shift", "m1_shift"):
        for g, s in design[table].items():
            if "none" not in s and sha256(s["path"]) != s["sha256"]:
                raise SystemExit(f"{g}, {table}: not the frozen file")


def check_pilot(design: dict) -> None:
    if {"seed_base": (design.get("v_ensemble_form") or {}).get("seed_base"), "n": design.get("v_ensemble_n")} != PILOT:
        raise SystemExit("the pilot is not the declared 200 experiments")
    check_files(design)
