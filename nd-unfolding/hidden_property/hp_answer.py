#!/usr/bin/env python3
"""Step 3 of HIDDEN-PLAN.md with its addenda: from the counted tables to the costs, the outcomes and the report's numbers.
Opens only the tables that hp_sim.py and hp_gen.py wrote, each by its sha256. Runs at home.

MEASURES: what the selection's dependence on protons and pions costs at each generator, in percent of each cell's cross section.
CANNOT AUTHORIZE: a change of a number, a method or an uncertainty."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hp_cost as C  # noqa: E402
import hp_count as H  # noqa: E402

GENERATORS = ("genie_cv", "genie_mec", "nuwro", "gibuu")
GRIDS = ("base", *H.AXES)
WITHOUT_HYDROGEN = ("nuwro", "gibuu")            # these two are on carbon; GENIE without MEC gives the hydrogen's part
OWN_COST = 1e-12                                 # percent: the simulation's own shares must cost nothing
need = C.need


def load(path: Path, sha: str, schema: str) -> tuple[dict, dict]:
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == sha, f"{path.name} isn't the named file")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        rec = json.loads(str(z["record"]))
        need(rec.get("schema") == schema, f"{path.name} has another form")
        return rec, {k: z[k] for k in z.files if k != "record"}


def pick(t: dict, prefix: str) -> dict:
    return {k: t[f"{prefix}/{k}"] for k in ("n", "w", "w2")}


def main_cost(sim: dict, gen: dict, grid: str, name: str = "main") -> dict:
    return C.costs(pick(sim, f"main/{grid}/det"), pick(sim, f"main/{grid}/miss"), pick(gen, f"{name}/{grid}"), sim[f"main/{grid}/unmatched"], sim[f"unit/{grid}"], sim[f"cell/{grid}"])


def single_cost(sim: dict, gen: dict, prop: str) -> dict:
    """A single property's cost in each cell, without joining (ADDENDUM-1.md, point 5), and the weight of what is left out."""
    k = H.PROPERTIES[prop]
    wide = lambda t: {x: np.pad(v, ((0, 0), (0, C.N_CLASS - k))) for x, v in t.items()}  # noqa: E731
    det, miss, g = (wide(pick(t, p)) for t, p in ((sim, f"{prop}/base/det"), (sim, f"{prop}/base/miss"), (gen, f"{prop}/base")))
    cell, unit, loose = sim["cell/base"], sim["unit/base"], sim[f"{prop}/base/unmatched"].sum(1)
    n, S = det["n"] + miss["n"], det["w"] + miss["w"]
    whole = S.sum(1) + loose
    total = np.bincount(cell[cell >= 0], (unit * whole)[cell >= 0], 16)
    out = {x: np.zeros(16) for x in ("cost", "var", "not_used_simulated", "not_used_generator", "fine_cells_not_used")}
    for f in np.flatnonzero((cell >= 0) & (whole > 0)):
        c, u, group = cell[f], unit[f], np.where(n[f] >= C.MIN_EVENTS, np.arange(C.N_CLASS), -1)
        r = None
        if det["n"][f].sum() >= C.MIN_EVENTS and g["n"][f].sum() >= C.MIN_EVENTS and (group >= 0).any():
            r = C.fine_cost(det, miss, g, f, group)
        if r is None:
            out["fine_cells_not_used"][c] += u * whole[f]
            continue
        out["cost"][c] += u * r[0]
        out["var"][c] += u * u * r[1]
        out["not_used_simulated"][c] += u * S[f][group < 0].sum()
        out["not_used_generator"][c] += u * whole[f] * g["w"][f][group < 0].sum() / g["w"][f].sum()
    pc = 100 / total
    return {"cost": out["cost"] * pc, "half": C.Z * np.sqrt(out["var"]) * pc, **{x: out[x] * pc for x in out if x not in ("cost", "var")}}


def charm_share(sim: dict, gen: dict) -> np.ndarray:
    """For the report: events with a charmed hadron in the list, in percent of this generator's cross section in each cell."""
    cell, unit = sim["cell/base"], sim["unit/base"]
    on = cell >= 0
    part, whole = (np.bincount(cell[on], (unit * w)[on], 16) for w in (gen["charm/base/w"], gen["main/base/w"].sum(1)))
    return 100 * part / whole


def answer(sim: dict, gens: dict[str, dict]) -> dict:
    own = {x: sim[f"main/base/det/{x}"] + sim[f"main/base/miss/{x}"] for x in ("n", "w", "w2")}
    c = C.costs(pick(sim, "main/base/det"), pick(sim, "main/base/miss"), own, sim["main/base/unmatched"], sim["unit/base"], sim["cell/base"])["cost"]
    need(np.abs(c).max() <= OWN_COST, "the simulation's own shares have a cost")
    out, change = {}, None
    if "genie_cv" in gens and "main-without-hydrogen/base/w" in gens["genie_cv"]:
        change = {g: main_cost(sim, gens["genie_cv"], g, "main-without-hydrogen")["cost"] - main_cost(sim, gens["genie_cv"], g)["cost"] for g in GRIDS}
    for name in GENERATORS:
        if name not in gens:
            out[name] = {"outcome": "not counted: its events are gone"}
            continue
        r = {g: main_cost(sim, gens[name], g) for g in GRIDS}
        best = C.finest(r["base"], {g: r[g] for g in H.AXES})
        word, cells = C.outcome(best)
        out[name] = {"outcome": word, "cells": cells, **best, "base_cost": r["base"]["cost"], "used_up": H.used_up({k: v for k, v in best.items() if k != "from"}),
                     "charm_share": charm_share(sim, gens[name]),
                     "single": {p: single_cost(sim, gens[name], p) for p in H.PROPERTIES if p != "main"}}
        if name in WITHOUT_HYDROGEN and change is not None:
            x = np.array([change[g][i] for i, g in enumerate(best["from"])])
            out[name] |= {"hydrogen_change": x, "can_be_the_missing_hydrogen": C.hydrogen(best, x)}
    return {"generators": out, "detection": C.detection(pick(sim, "main/base/det"), pick(sim, "main/base/miss"), sim["cell/base"])}


def plain(x):
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [plain(v) for v in x]
    return x.item() if isinstance(x, np.generic) else x


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="hp_answer.py", allow_abbrev=False)
    ap.add_argument("--sim", nargs=2, metavar=("FILE", "SHA256"), required=True)
    ap.add_argument("--gen", nargs=3, action="append", metavar=("NAME", "FILE", "SHA256"), required=True)
    ap.add_argument("--gone", nargs="*", default=[], help="generators whose events no longer exist")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        need(not a.out.exists(), f"{a.out} exists: the answer is written once")
        names = [g[0] for g in a.gen]
        need(sorted(names + a.gone) == sorted(GENERATORS), "every generator is either counted or named as gone, once")
        rec, sim = load(Path(a.sim[0]), a.sim[1], "hidden-property-simulation/1")
        need(rec["controls"]["pass"] is True, "a control of the simulation's tables failed: nothing is read")
        gens, records = {}, {}
        for n, f, sha in a.gen:
            records[n], gens[n] = load(Path(f), sha, "hidden-property-generator/1")
            need(records[n]["generator"] == n, f"{f} is another generator's")
        res = {"schema": "hidden-property-answer/1", "input_sha256": {"simulation": a.sim[1], **{n: sha for n, _, sha in a.gen}},
               "code_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in ("hp_answer.py", "hp_count.py", "hp_cost.py")},
               "simulation": rec, "generator_records": records, **answer(sim, gens)}
        with open(a.out, "x") as f:
            f.write(json.dumps(plain(res), indent=1) + "\n")
    except (C.Refused, ValueError, OSError, KeyError) as e:
        print(f"refusing: {e if isinstance(e, C.Refused) else type(e).__name__}", file=sys.stderr)
        return 2
    print(f"written: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
