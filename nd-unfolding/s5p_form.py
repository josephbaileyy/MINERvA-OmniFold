#!/usr/bin/env python3
"""The form check of the joint tests: is every simulated experiment of a batch there, once, and made as declared?

``check(files, form)`` returns nothing or stops. It looks at each product's record and at whether its numbers are finite. It computes no statistic and
prints no value of a result. ``form`` holds:

* ``seed_base`` and ``count``: the products must be exactly the seeds seed_base to seed_base + count - 1, each once, each in a file named for its seed;
* ``equal``: the values that must stand in every record, by dotted path, for example {"hypothesis.sha256": "...", "iters": 5};
* ``code_sha256``: the complete table of the code that made it, without a name more or less (``joint139.code_sha256`` included, if the record has one);
* ``nuisance``: the names of the drawn model bands, detector bands and lateral bands, or null for a run without a draw.

MEASURES: the form of products. CANNOT AUTHORIZE: a batch, a p-value.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

KEYS = {"seed_base", "count", "equal", "code_sha256", "nuisance"}
N_FINE = 65856
MISSING = object()


def at(record: dict, path: str):
    for key in path.split("."):
        if not isinstance(record, dict) or key not in record:
            return MISSING
        record = record[key]
    return record


def draw_problem(d, want) -> str | None:
    if want is None:
        return None if d is None else "a nuisance draw where none is declared"
    if not isinstance(d, dict):
        return "no nuisance draw"
    got = {k: sorted(d.get(k) or {}) for k in ("model", "detector", "lateral_z")}
    if got != {"model": sorted(want["model"]), "detector": sorted(want["detector"]), "lateral_z": sorted(want["lateral"])}:
        return "other nuisance bands than declared"
    z = [*d["lateral_z"].values(), d.get("normalization_z")]
    if not all(type(v) in (int, float) and math.isfinite(v) for v in z):
        return "a drawn size that is not finite"
    return None if type(d.get("flux")) is int and 0 <= d["flux"] < want["flux_versions"] else "no declared flux version"


def problem(path, form: dict, size: int) -> tuple[int | None, str | None]:
    """(the product's seed, what is wrong with it or None)"""
    try:
        with open(path, "rb") as fh, np.load(fh, allow_pickle=False) as z:
            x, m = np.asarray(z["xsec_flat"], float), json.loads(str(z["meta"]))
    except Exception as e:  # a truncated or foreign file
        return None, f"unreadable ({type(e).__name__})"
    seed = m.get("pseudo_seed")
    named = re.search(r"_s(\d+)\.npz$", Path(path).name)
    if type(seed) is not int or named is None or int(named.group(1)) != seed:
        return None, "its name and its recorded seed differ"
    if x.shape != (size,) or not np.all(np.isfinite(x)):
        return seed, "a number that is not finite, or another size"
    for key, want in form["equal"].items():
        if at(m, key) is MISSING or at(m, key) != want:
            return seed, f"{key} is not the declared one"
    if {**m.get("code_sha256", {}), **(at(m, "joint139.code_sha256") if at(m, "joint139.code_sha256") is not MISSING else {})} != form["code_sha256"]:
        return seed, "made by other code"
    return seed, draw_problem(m.get("nuisance_draw"), form["nuisance"])


def check(files: list, form: dict, size: int = N_FINE) -> None:
    if set(form) != KEYS or not form["equal"] or not form["code_sha256"] or type(form["seed_base"]) is not int or type(form["count"]) is not int:
        raise SystemExit("FORM: the declaration is not complete")
    bad, seeds = [], []
    for f in files:
        seed, why = problem(f, form, size)
        seeds.append(seed)
        if why:
            bad.append(f"{Path(f).name}: {why}")
    if bad:
        raise SystemExit(f"FORM: {len(bad)} of {len(files)} products refused; first: {bad[0]}")
    if sorted(seeds) != list(range(form["seed_base"], form["seed_base"] + form["count"])):
        raise SystemExit(f"FORM: {len(files)} products with {len(set(seeds))} seeds are not the {form['count']} seeds from {form['seed_base']}, each once")
