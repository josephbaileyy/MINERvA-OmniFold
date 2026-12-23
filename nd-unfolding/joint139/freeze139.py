#!/usr/bin/env python3
"""FREEZE.json of JOINT-139 (declaration, section 6) and the two design files that it names.

    python3 -B joint139/freeze139.py gather --repeats products.sha256 --root DIR [--root DIR ...] --out DIR
    python3 -B joint139/freeze139.py pilot  --setup DIR --out pilot-design.json
    python3 -B s5p_joint.py build-v --design pilot-design.json --out V.npz                      (the spread pilot's V)
    python3 -B joint139/setup139.py shifts G ...                                                (for each generator, after the director's line)
    python3 -B joint139/freeze139.py design --setup DIR --v V.npz --shifts DIR --out design.json
    python3 -B joint139/freeze139.py freeze --setup DIR --half DIR --design design.json --v V.npz --shifts DIR --run run.in.json --setup-charge H --out FREEZE.json

Every command runs in the root of a checkout that lies beside two folders: ``../inputs`` (what ``gather`` made) and ``../run`` (the products of the power and
calibration run, not there yet). The design names all files relative to that root. So its sha256 doesn't depend on the folder of the run, and the
evaluation can use the same design file wherever these three folders lie side by side. The jobs work in that root too (job139.sh).

``gather`` copies the 31 results made from the data and the 5 generator grids, each compared with the sha256 of its committed record, and writes inputs.tsv.
``pilot`` needs flux.json to say PASS, all 200 experiments, and the repeated pilot job to agree bit for bit.
``design`` takes S, d1 and the factor from the shifts files, and every number that the declaration fixes from design139.RULES. Its last step is
design139.check, which the submission and every stopping program make again.
``freeze`` reads every file again, compares the files with one another, works out the condition number of each W a second time, and lists every job with its
seeds and its command.

MEASURES: properties of the simulation and of the method. It compares nothing with the data. It prints no value of a result.
CANNOT AUTHORIZE: a frozen number (the director binds FREEZE.json), a job.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (HERE, ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import cells139  # noqa: E402
import design139  # noqa: E402
import noatime139  # noqa: E402
import nullexp139  # noqa: E402
import ratios139 as R  # noqa: E402
import rfiles139  # noqa: E402
import rounds139 as Q  # noqa: E402
import runfile139  # noqa: E402
import s5p_inference  # noqa: E402
import s5p_joint as sj  # noqa: E402
import setup139 as T  # noqa: E402
import setupjobs139 as S  # noqa: E402

G5, Stop, sha = T.GENERATORS, R.Stop, cells139.file_sha
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
TEXTS = "docs/orchestration/state/v2-20261130/joint139-20261223"
CELLS, RATIOS, FOR_R, SECOND = f"{runfile139.FROZEN}/cells139.json", f"{runfile139.FROZEN}/ratios", f"{runfile139.FROZEN}/ratios-for-r", f"{runfile139.FROZEN}/{runfile139.SECOND}"
# The committed records of the results made from the data: their class manifests, and the list of small139's products by its own sha256 (rounding-139.json)
CENTRAL = f"{ENS}/central139-20261222/class-verify-20261222T111355Z/class-manifest.tsv", "ensemble-refree-leg-20261211"
LATERALS = f"{ENS}/arrays-a-run-20261211/class-reports-139-20261222/laterals139/class-manifest.tsv", "ensemble-arraysa-laterals139-20261218T142603Z"
REPEATS = "996f7a4aafaa9ba11d6beacb25cadba94fc106597a217a3d7fd466211fbc1f0f", "small139-20261223T021656Z"
GRIDS = {"mnvtune_v1": R.MNVTUNE} | R.FULL
INPUTS, RUN = "../inputs", "../run"
OPEN_TO = ("our NERSC account josephrb, which all lanes share", "nobody else: the folder has mode 0700")
FORGET = ("The programs log each opening of a status file by themselves. NERSC gives no record of who else opened one, so for everyone else "
          "\"nobody reads a status file\" is a rule and not a lock (amendment 1, part 5)")


# ------------------------------------------------------------------------------------------------------------------------ the inputs

def manifest(path: str, place: str) -> dict:
    """{product's file name: (its place on scratch, its sha256)} from a class manifest."""
    with open(REPO / path, newline="") as f:
        rows = list(csv.DictReader((ln for ln in f if not ln.startswith("#")), delimiter="\t"))
    return {r["member"]: (f"{place}/{r['product']}", r["product_sha256"]) for r in rows}


def grid_sha(name: str) -> str:
    """The sha256 of a generator grid, from order 3's receipt."""
    return R.receipt_products()[name]


def sources(repeats: Path) -> dict:
    """{name under ../inputs: (place on scratch, sha256)}: the central result, the ten lateral versions, the 20 rounding repeats, the five grids and GiBUU's
    grid before the flux fix, which vouches for the pion mass of the fixed one."""
    if sha(repeats) != REPEATS[0]:
        raise Stop(f"{repeats} is not the committed run's list")
    central, lateral = manifest(*CENTRAL), manifest(*LATERALS)
    out = {"central/data_b-_j-.npz": central["data_b-_j-.npz"]}
    want = [f"lat_{b}_{k}_b-_j-.npz" for b in design139.DATA["lateral_endpoints"] for k in (0, 1)]
    if sorted(want) != sorted(lateral) or len(central) != 1:
        raise Stop("the class manifests don't hold one central result and the ten lateral versions")
    out |= {f"laterals/{n}": lateral[n] for n in want}
    listed = {p: h for h, p in (ln.split("  ") for ln in Path(repeats).read_text().splitlines())}
    out |= {f"repeats/data_b-_j{k}.npz": (f"{REPEATS[1]}/out/num/data_b-_j{k}.npz", listed[f"out/num/data_b-_j{k}.npz"]) for k in range(1, design139.DATA["data_jitters"] + 1)}
    out |= {f"grids/{p}": (f"{Path(runfile139.GRIDS).name}/{p}", grid_sha(p)) for p in (*GRIDS.values(), R.GIBUU_BEFORE)}
    if len({h for _, h in out.values()}) != len(out):
        raise Stop("two of the inputs have the same sha256")
    return out


def gather(repeats: Path, roots: list, out: Path) -> int:
    """Copy each file from the first root that has its place. A copy is hashed after it was written."""
    todo = sources(repeats)
    where = {n: next((Path(r) / p for r in roots if (Path(r) / p).is_file()), None) for n, (p, _) in todo.items()}
    gone = [todo[n][0] for n, p in where.items() if p is None]
    if gone:
        raise Stop(f"{len(gone)} files are in none of the roots: {gone[0]}")
    Path(out).mkdir()
    for n, src in where.items():
        to = Path(out) / n
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, to)
        if sha(to) != todo[n][1]:
            raise Stop(f"{src} is not the committed product")
        to.chmod(0o400)
    with open(Path(out) / "inputs.tsv", "x") as f:
        f.writelines(f"{h}\t{n}\t{p}\n" for n, (p, h) in todo.items())
    return len(todo)


def table() -> dict:
    """{name: (place on scratch, sha256)} from ../inputs/inputs.tsv, after every file was hashed again and compared with its committed record where that is a
    file of this repository. (The 20 repeats' record is a list outside it, whose sha256 ``gather`` compared.)"""
    rows = [ln.split("\t") for ln in Path(INPUTS, "inputs.tsv").read_text().splitlines()]
    got = {n: (p, h) for h, n, p in rows}
    want = {"central/data_b-_j-.npz": manifest(*CENTRAL)["data_b-_j-.npz"][1]} | {f"laterals/{n}": h for n, (_, h) in manifest(*LATERALS).items()} \
        | {f"grids/{p}": grid_sha(p) for p in (*GRIDS.values(), R.GIBUU_BEFORE)}
    repeats = {f"repeats/data_b-_j{k}.npz" for k in range(1, design139.DATA["data_jitters"] + 1)}
    if len(rows) != len(got) or set(got) != set(want) | repeats or any(got[n][1] != h for n, h in want.items()):
        raise Stop("inputs.tsv is not the list of the committed products")
    bad = [n for n, (_, h) in got.items() if sha(Path(INPUTS, n)) != h]
    if bad:
        raise Stop(f"{len(bad)} files in {INPUTS} are not the committed ones: {bad[0]}")
    return got


# ------------------------------------------------------------------------------------------------------------------------- the designs

def pin(path) -> dict:
    return {"path": str(path), "sha256": sha(path)}


def ratio(name: str) -> str:
    return f"{RATIOS}/{name}-139.json"


def hypothesis(g: str) -> str:
    return ratio(S.ratio_name(g))


def inputs_doc() -> dict:
    return json.loads((REPO / runfile139.INPUTS).read_text())


def model_bands() -> list:
    """The bands that every experiment draws, from the committed list of the bank's files (s5p_nullexp.py takes them from the folder)."""
    names = {Path(p) for p in runfile139.pinned(inputs_doc()) if Path(p).parent.name == "bank_v2"}
    bank = type("Bank", (), {"glob": staticmethod(lambda pattern: [p for p in names if p.match(pattern)])})
    return sorted(nullexp139.ne.model_groups(nullexp139.ne.model_bands(bank)))


def bkg_sha() -> str:
    return runfile139.pinned(inputs_doc())[f"{runfile139.PSCRATCH}/{runfile139.BKG}"]


def data_side(files: dict) -> dict:
    """What every design says about the results made from the data, and the sha256 of each input that it names."""
    at = lambda n: f"{INPUTS}/{n}"  # noqa: E731
    return {"cells": pin(CELLS), "data_central": at("central/data_b-_j-.npz"),
            "lateral_endpoints": {b: [at(f"laterals/lat_{b}_{k}_b-_j-.npz") for k in (0, 1)] for b in design139.DATA["lateral_endpoints"]},
            "data_jitters": [at(f"repeats/data_b-_j{k}.npz") for k in range(1, design139.DATA["data_jitters"] + 1)],
            "inputs_sha256": {at(n): h for n, (_, h) in files.items() if n != f"grids/{R.GIBUU_BEFORE}"}}


def flux_passed(setup: Path) -> dict:
    d = json.loads((setup / "run/flux.json").read_text())
    if d["schema"] != "joint139-flux/1" or d["pass"] is not True or d["cells"]["sha256"] != sha(CELLS) or d["limit"] != T.FLUX_LIMIT or not d["largest_offset"] <= T.FLUX_LIMIT:
        raise Stop("control 2, the flux check, has not passed for this cell list")
    return d


def pilot_code(setup: Path) -> dict:
    files = sj.product_files(str(setup / "run/pilot/*.npz"))
    if len(files) != S.PILOT_N:
        raise Stop(f"{len(files)} pilot experiments, {S.PILOT_N} declared")
    return T.own_code([T.code_of(sj.meta(f)) for f in files], "the pilot")


def pilot(setup: Path) -> dict:
    """The design from which s5p_joint.py builds V. Its form check runs there."""
    flux_passed(setup)
    first = list(range(S.PILOT_SEED, S.PILOT_SEED + Q.PER_JOB))
    differ = T.repeat(setup / "run/pilot", setup / "run/pilot-copy", "pilot", first)
    if differ:
        raise Stop(f"the repeated pilot job differs in {len(differ)} of {len(first)} experiments")
    d = {"schema": "joint139-pilot-design/1", **data_side(table()), "product_form": T.product_form(bkg_sha(), pilot_code(setup), model_bands()),
         "v_ensemble_glob": str(setup / "run/pilot/*.npz"), "v_ensemble_n": S.PILOT_N, "v_ensemble_form": T.own_form(S.PILOT_SEED, sha(hypothesis("mnvtune_v1")))}
    design139.check_pilot(d)
    return d


def the_shifts(folder: Path, v: Path) -> dict:
    """{generator: its record}, each for this V, cell list, hypothesis and grid, with the array file that it names."""
    out = {}
    for g in G5:
        r = json.loads((Path(folder) / f"shifts-{g}.json").read_text())
        want = {"schema": "joint139-shifts/1", "generator": g, "eavail_definition": R.MASS, "v_sha256": sha(v), "hypothesis_sha256": sha(hypothesis(g)),
                "file": {"path": f"shifts-{g}.npz", "sha256": sha(Path(folder) / f"shifts-{g}.npz")}}
        bad = [k for k, x in want.items() if r.get(k) != x] + ["cells"] * (r["cells"]["sha256"] != sha(CELLS)) + ["prediction"] * (r["prediction"]["sha256"] != grid_sha(GRIDS[g]))
        tables = [t for k, t in r["code_sha256"].items() if k != "this"]
        for t in tables:
            T.own_code([t], f"shifts-{g}")
        if bad:
            raise Stop(f"shifts-{g}.json: another {', '.join(bad)}")
        F = r["factor"]
        if g == "mnvtune_v1":
            good = F is None and r["outcome"].startswith("no step")
        elif r["outcome"] == "no claim":
            good = F is None
        else:
            good = r["outcome"] == "a factor" and T.factor(r["r"], 1.0) == (r["r"], F)     # F again from r, by the declared formula
        if not good:
            raise Stop(f"shifts-{g}.json: outcome {r['outcome']!r} and factor {F} don't belong together")
        out[g] = r
    return out


def why_not(r: dict) -> str:
    return r.get("why") or ("the second step is zero" if r["r"] is None else "r is 1 or more")


def design(setup: Path, v: Path, shifts: Path) -> dict:
    """The design of the power and calibration run and of the evaluation."""
    flux_passed(setup)
    files, found = table(), the_shifts(shifts, v)
    form = json.loads(json.dumps(T.product_form(bkg_sha(), pilot_code(setup), model_bands())))
    file = lambda g: pin(Path(shifts) / f"shifts-{g}.npz")  # noqa: E731
    without = {g: why_not(r) for g, r in found.items() if r["outcome"] == "no claim"}
    nulls = {}
    for g, n in design139.RULES["nulls"].items():
        nulls[g] = {"prediction": f"{INPUTS}/grids/{GRIDS[g]}", "calibration_glob": f"{RUN}/cal/{g}/*.npz", "surrogate_seed0": n["surrogate_seed0"], "form": T.own_form(n["seed_base"], sha(hypothesis(g))),
                    "calibration_n": {"min": n["min"], "max": n["max"], "sequential_status": f"{RUN}/status/{g}-final.json"}}
        nulls[g] |= ({"domain": n["domain"]} if n["domain"] else {}) | ({"no_claim": without[g]} if g in without else {})
    power = {k: {"glob": f"{RUN}/pow/{k}/*.npz", "surrogate_seed0": p["surrogate_seed0"], "n": p["n"], "null": p["null"],
                 "form": T.own_form(p["seed_base"], sha(hypothesis(p["null"])), sha(ratio(k.split("-")[0])))} for k, p in design139.RULES["power"].items()}
    m1 = {g: {"none": "the hypothesis is the simulation itself"} if g == "mnvtune_v1" else {"none": f"no claim: {without[g]}"} if g in without else file(g) | {"factor": found[g]["factor"]} for g in G5}
    d = {"schema": "joint139-design/1", **{k: design139.RULES[k] for k in ("alpha_family", "versions", "factor_report", "looks")}, **data_side(files), "product_form": form, "v_sha256": sha(v),
         "process_shift": {g: file(g) for g in G5}, "m1_shift": m1, "nulls": nulls, "power": power}
    design139.check(d)
    return d


# ------------------------------------------------------------------------------------------------------------------------- FREEZE.json

def remainder_cells(name: str) -> tuple[list, list]:
    """Clarification 2 of amendment 2, for one ratio file: (the cells that the rule kept from being set back, the further cells in which it changed a value).
    Both come from s5p_truths' own function without the rule."""
    r = R.read_ratio(ratio(name))
    (x, edges), (y, _) = (R.s5p_truths.load_pred(Path(INPUTS, "grids", p)) for p in R.FILES[name][1:3])
    counts = [R.s5p_truths.load_counts(Path(INPUTS, "grids", p)) for p in R.FILES[name][1:3]]
    only = np.zeros(243, bool)
    only[R.load_cells(CELLS)[0]] = True
    args, merge = (x, y, *counts, edges, R.CEDGES, only), R.FILES[name][3]
    before = (R.s5p_truths.fine_ratio(*args) if merge == 1 else R.s5p_truths.mid_ratio(*args, merge))[0]
    where = R.s5p_truths.fine_cell_of_fine_grid(edges, R.CEDGES)
    changed = set(where[before != R.s5p_truths.load_fine_rho(r)].tolist())
    kept, nothing = set(r["stats"]["changed_by_the_remainder_rule"]), set(r["stats"]["remainder_counted_as_0"])
    if not kept <= changed <= nothing:
        raise Stop(f"{name}: the rule for the remainder changed other cells than the file lists")
    return sorted(kept), sorted(changed - kept)


def ratio_files() -> dict:
    out = {}
    for name, (kind, *_) in R.FILES.items():
        r = R.read_ratio(ratio(name))
        out[name] = pin(ratio(name)) | ({"array": pin(r["rho_npz"]["path"]) | {"path": f"{RATIOS}/{Path(r['rho_npz']['path']).name}"}} if kind == "fine" else {})
        if kind == "fine":
            kept, more = remainder_cells(name)
            out[name] |= {"cells_set_back_to_the_coarse_ratio": r["stats"]["coarse_cells_reverted_to_coarse"], "cells_with_one_value": r["one_value_cells"],
                          "numbers": {way: len(v) for way, v in r["one_value_cells"].items()}, "not_set_back_by_clarification_2": kept, "shared_ratio_made_0_by_clarification_2": more}
    return out


def condition(g: str, V: np.ndarray, U: np.ndarray, pz: np.ndarray) -> tuple[int, float]:
    dom = pz <= 1 if g == "gibuu_cv" else np.ones(len(pz), bool)
    W = V[np.ix_(dom, dom)] + np.diag(sj.prediction(f"{INPUTS}/grids/{GRIDS[g]}", U)[1][dom])
    s5p_inference.positive_definite(W, "W")
    return int(dom.sum()), float(np.linalg.cond(W))


def jobs(run: dict) -> list:
    """Every job with what it waits for, its seeds and the command that makes them. The commands are those of rounds139.py itself."""
    r = object.__new__(Q.Run)
    r.c, r.root, r.status = run, Path(run["root"]), Path(run["status"])
    r.command_of = lambda g, s: ["python3" if x == sys.executable else x.replace(str(REPO), run["repo"]) for x in Q.Run.command(r, g, s)]
    mine = {f"{ph}-{g['key']}-{k + 1}": (g, seeds) for ph in Q.PHASES for g in Q.groups(ph, run["no_claim"]) for k, seeds in enumerate(Q.parts(g))}
    out = []
    for name, before in Q.slots(run["no_claim"]):
        g, seeds = mine.get(name, (None, None))
        out.append({"name": name, "slurm_name": Q.slurm_name("j139", name), "after": before} | ({"seeds": [seeds[0], seeds[-1]], "command": r.command_of(g, seeds)} if g else {}))
    return out


def freeze(setup: Path, half: Path, design_file: Path, v: Path, shifts: Path, run_file: Path, charge: float) -> dict:
    d, run, files, found, flux = json.loads(design_file.read_text()), json.loads(run_file.read_text()), table(), the_shifts(shifts, v), flux_passed(setup)
    if d != design(setup, v, shifts):
        raise Stop("the design is not what these files give")
    without = [g for g in G5 if d["nulls"][g].get("no_claim")]
    named = {"design": str(design_file), "v": str(v)}
    if run["schema"] != Q.SCHEMA or run["no_claim"] != without or any(run[k] != f"{run['repo']}/{p}" for k, p in named.items()):
        raise Stop("the run file is for another design, V or list of generators")
    wrong = [p for p in named.values() if run["pinned"][f"{run['repo']}/{p}"]["sha256"] != sha(p)]
    if wrong:
        raise Stop(f"the run file has another sha256 for {wrong[0]}")
    U, names, pz = sj.j_matrix({}, R.load_cells(CELLS)[0])
    with np.load(v, allow_pickle=False) as z:
        V, shrinkage, n = np.asarray(z["V"], float), float(z["shrinkage"]), int(z["n"])
        if [str(x) for x in z["names"]] != names or n != S.PILOT_N or not np.all(np.isfinite(V)):
            raise Stop("V is for other cells or another pilot")
    gens, affected = {}, {}
    for g, r in found.items():
        cells, cond = condition(g, V, U, pz)
        if cells != r["test_cells"] or abs(cond / r["condition_number_W"] - 1) > 1e-6:
            raise Stop(f"{g}: the condition number of W is not the recorded one")
        gone = [p for p, h in r["inputs_sha256"].items() if sha(next(q for q in (half / f"run/pairs/{g}-half" / p, setup / f"run/pairs/{g}-quarter" / p, setup / "run/fits" / p, setup / "run/fits-for-r" / p) if q.exists())) != h]
        if gone:
            raise Stop(f"{g}: {gone[0]} is not the file that the shifts were made from")
        keep = ("S", "test_cells", "condition_number_W", "d1_size_W", "d2_size_W", "d1_size_W_for_r", "d2_size_W_for_r", "r", "factor", "outcome", "why", "not_used", "r_allowed", "half_allowed", "ratios_for_r_sha256")
        gens[g] = {k: r[k] for k in keep if k in r} | {"record": pin(shifts / f"shifts-{g}.json"), "arrays": pin(shifts / f"shifts-{g}.npz")}
        if g != "mnvtune_v1":
            a = affected[g] = rfiles139.affected(g, Path(RATIOS), Path(CELLS))
            if a["no_claim"] and r["outcome"] != "no claim" or r["one_value"]["affected"] != a["affected"]:
                raise Stop(f"{g}: the affected cells are not those of the ratio files")
    rfiles139.same_lists(Path(SECOND), Path(RATIOS), Path(CELLS))
    made = ratio_files()
    pinned = {p: h for p, h in runfile139.pinned(inputs_doc()).items()}
    weights = nullexp139.flux_weights(runfile139.FLUX)
    texts = sorted(p for p in Path(TEXTS).glob("*.md") if p.name.startswith(("DECLARATION", "AMENDMENT")))
    return {"schema": "joint139-freeze/1", "status": "PRELIMINARY; frozen only when the director has bound this file by its sha256", "texts": [pin(p) for p in texts],
            "inputs": {"events_background_and_universes": pinned, "generator_grids": {g: {"path": p, "sha256": files[f"grids/{p}"][1]} for g, p in GRIDS.items()},
                       "flux_constraint": pin(runfile139.FLUX) | {"weights_by_universe_number": {str(u): float(w) for u, w in enumerate(weights)}}},
            "from_simulation": {"cells": pin(CELLS) | {"number": len(names), "gibuu_cv": int((pz <= 1).sum())}, "ratio_files": made,
                                "clarification_2_of_amendment_2": {"entries_not_set_back": sum(len(m.get("not_set_back_by_clarification_2", ())) for m in made.values()),
                                                                   "further_entries_whose_shared_ratio_became_0": sum(len(m.get("shared_ratio_made_0_by_clarification_2", ())) for m in made.values())},
                                "affected_cells": affected, "second_program": pin(SECOND), "changed_files_for_r": {p.name: sha(p) for p in sorted(Path(FOR_R).iterdir())} if Path(FOR_R).is_dir() else {},
                                "flux_check": pin(setup / "run/flux.json") | {k: flux[k] for k in ("largest_offset", "limit", "pass", "effective_versions")},
                                "V": pin(v) | {"experiments": n, "shrinkage": shrinkage}, "generators": gens},
            "from_data": {n: {"on_scratch": p, "sha256": h} for n, (p, h) in files.items() if not n.startswith("grids/")},
            "run": {"code_commit": run["commit"], "run_file": pin(run_file), "design": pin(design_file), "without_a_claim": without, "limits_node_hours": {"setup": S.LIMIT, "power_and_calibration": Q.LIMIT},
                    "setup_charge_node_hours": charge, "status_folder": {"path": run["status"], "can_open": list(OPEN_TO), "log": FORGET}, "queue": run["queue"], "jobs": jobs(run)}}


def write(path: Path, value: dict) -> None:
    body = json.dumps(value, indent=1, allow_nan=False) + "\n"
    with open(path, "x") as f:
        f.write(body)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    need = {"gather": ("--repeats",), "pilot": ("--setup",), "design": ("--setup", "--v", "--shifts"), "freeze": ("--setup", "--half", "--design", "--v", "--shifts", "--run")}
    for cmd, names in need.items():
        p = sub.add_parser(cmd, allow_abbrev=False)
        for n in (*names, "--out"):
            p.add_argument(n, type=Path, required=True)
        if cmd == "gather":
            p.add_argument("--root", type=Path, action="append", required=True)
        if cmd == "freeze":
            p.add_argument("--setup-charge", type=float, required=True)
    a = ap.parse_args(argv)
    if a.cmd != "gather" and Path.cwd() != REPO:
        raise SystemExit(f"run it in {REPO}: the design names its files relative to there")
    try:
        if a.cmd == "gather":
            print(f"OK {gather(a.repeats, a.root, a.out)} files in {a.out}, each at its committed sha256")
            return 0
        if any(p.is_absolute() for k, p in vars(a).items() if k in ("v", "shifts", "design")):
            raise Stop("--v, --shifts and --design are given relative to the checkout, because the design names them so")
        write(a.out, pilot(a.setup) if a.cmd == "pilot" else design(a.setup, a.v, a.shifts) if a.cmd == "design" else freeze(a.setup, a.half, a.design, a.v, a.shifts, a.run, a.setup_charge))
    except (Stop, ValueError, KeyError, OSError, np.linalg.LinAlgError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"OK {a.out} {sha(a.out)}")
    return 0


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
