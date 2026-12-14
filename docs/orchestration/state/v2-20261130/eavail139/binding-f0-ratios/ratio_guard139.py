#!/usr/bin/env python3
"""EAVAIL139 hazard (a), the director's ruling (D) of 2026-12-13: the one reader of the DEF 139 truth ratios.

f0_ratio139.py writes a DEF 139 ratio as ``s5n-eavail-ratio/2`` / ``s5e-shape-ratio/2``, its values under
``shape_ratio_def139``. The unmodified legacy loaders cannot read it: ``s5e_deform``'s ``ratio_nd`` dispatch refuses any
schema but ``s5e-shape-ratio/1``, and ``s5n_pseudo.eavail_ratio_weight`` reads ``ratio["shape_ratio"]``. This module
checks a ratio against the run's E_avail definition and, at 139 only, translates it into the ``/1``-shaped dict those
consumers take. ``install`` puts the check in front of ``s5n_pseudo.truth_weight``, and refuses to unless
``s5e_deform.install_ratio_truth`` is already in place (installed first, the dispatch would wrap the guard and serve a
``ratio_nd`` file around it), so every truth that gets a ratio is checked. No pinned file is edited: this file
and ``s5e_candidate139.py`` live beside the builder, outside every nd-unfolding glob.

check_ratio_definition(ratio, definition):
  "135": a ``/1`` file (``s5n-eavail-ratio/1`` or ``s5e-shape-ratio/1``, without ``shape_ratio_def139``) that
         declares no definition other than 135 passes unchanged; any other schema, or any file this module
         translated, is refused;
  "139": the file must be ``/2`` with ``shape_ratio_def139`` and no ``shape_ratio``, declare 139 at 0.13957 GeV, carry
         both inputs' E_avail labels naming exactly that mass (``label_masses``, shared with the builder), and carry
         a receipt sha256 string (64 hex). A ``/1`` file is refused, as is a dict this module already translated;
  anything else (including None) is refused.

The receipt digest is checked for form only: this module cannot know order 3's receipt before it exists. Which
receipt, and which four ratio files, a 139 run may use is pinned by the F0 producer binding (README, condition 4).
"""
from __future__ import annotations

import re

SCHEMA2 = {"s5n-eavail-ratio/2": "s5n-eavail-ratio/1", "s5e-shape-ratio/2": "s5e-shape-ratio/1"}
SCHEMA1 = frozenset(SCHEMA2.values())
KEY2 = "shape_ratio_def139"
MARK = "eavail139_guard"
MASS_PI_PM = {"135": 0.135, "139": 0.13957}
MASS_TEXT = {d: repr(m) for d, m in MASS_PI_PM.items()}       # how g3d formats it in the label: "0.135", "0.13957"
_CLAUSE = re.compile(r"(?<![A-Za-z0-9_])pi\+-")
_LABEL_MASS = re.compile(r"(?<![A-Za-z0-9_])pi\+- \+E-([0-9.]+),")


def label_masses(label) -> list:
    """The pion masses an E_avail label names, as written; [] if any charged-pion clause is malformed."""
    if not isinstance(label, str):
        return []
    found = _LABEL_MASS.findall(label)
    return found if len(found) == len(_CLAUSE.findall(label)) else []


def check_ratio_definition(ratio: dict, definition: str) -> dict:
    """The dict the consumers should read, or ValueError."""
    if not isinstance(definition, str) or definition not in MASS_PI_PM:
        raise ValueError(f"unknown E_avail definition {definition!r}")
    if not isinstance(ratio, dict):
        raise ValueError("a ratio must be a JSON object")
    if MARK in ratio:
        raise ValueError("this ratio was already translated by the guard; read the file, not a translation")
    want = {"name": definition, "mass_pi_pm_gev": MASS_PI_PM[definition]}
    decl, schema = ratio.get("eavail_definition"), ratio.get("schema")
    if definition == "135":
        if schema in SCHEMA2 or KEY2 in ratio:
            raise ValueError(f"a DEF 139 ratio ({schema}) in a DEF 135 run")
        if schema not in SCHEMA1:
            raise ValueError(f"schema {schema!r} is not a DEF 135 ratio ({', '.join(sorted(SCHEMA1))})")
        if decl is not None and decl != want:
            raise ValueError(f"the ratio declares E_avail definition {decl!r}; this run is DEF 135")
        return ratio
    if schema not in SCHEMA2:
        raise ValueError(f"schema {schema!r} is not a DEF 139 ratio ({', '.join(SCHEMA2)})")
    if KEY2 not in ratio or "shape_ratio" in ratio:
        raise ValueError(f"a DEF 139 ratio stores its values under {KEY2} only")
    if decl != want:
        raise ValueError(f"the ratio declares E_avail definition {decl!r}, not {want!r}")
    for side in ("numerator", "denominator"):
        masses = label_masses((ratio.get(side) or {}).get("eavail_label"))
        if masses != [MASS_TEXT[definition]]:
            raise ValueError(f"the ratio's {side} label names pion masses {masses}, not [{MASS_PI_PM[definition]!r}]")
    rec = ratio.get("order3_receipt")
    digest = rec.get("sha256") if isinstance(rec, dict) else None
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("a DEF 139 ratio must carry order 3's receipt sha256 (a 64-hex string)")
    out = {k: v for k, v in ratio.items() if k != KEY2}
    out["schema"] = SCHEMA2[schema]
    out["shape_ratio"] = ratio[KEY2]
    out[MARK] = {"definition": definition, "schema": schema}
    return out


def install(s5n_pseudo, definition: str) -> None:
    """Check every ratio ``s5n_pseudo.truth_weight`` receives (only after ``s5e_deform.install_ratio_truth``)."""
    if not isinstance(definition, str) or definition not in MASS_PI_PM:
        raise ValueError(f"unknown E_avail definition {definition!r}")
    inner = s5n_pseudo.truth_weight
    have = getattr(inner, "_eavail139_guard", None)
    if have is not None:
        if have != definition:
            raise ValueError(f"the guard is installed for DEF {have}, not {definition}")
        return
    if not getattr(inner, "_s5e_ratio_nd", False):
        raise ValueError("install s5e_deform.install_ratio_truth first: a dispatch installed after the guard would "
                         "serve ratio_nd around it")

    def guarded(name, inputs, amplitude, r):
        if r is not None:
            r = check_ratio_definition(r, definition)
        return inner(name, inputs, amplitude, r)

    guarded._eavail139_guard = definition
    guarded._s5e_ratio_nd = True                    # so a later install_ratio_truth leaves the guard outermost
    s5n_pseudo.truth_weight = guarded
