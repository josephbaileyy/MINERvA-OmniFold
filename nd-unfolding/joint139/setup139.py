#!/usr/bin/env python3
"""The setup numbers of JOINT-139 that come from simulation: flux check, shifts and factor, and the repeated pilot job.

    python3 -B joint139/setup139.py flux --npz F --bank D --cells C --flux-weights W --out O.json
    python3 -B joint139/setup139.py shifts G --setup-file setup.json --cells C --v V.npz --v-sha256 H --grids D --ratios D --half D --quarter D --fits D
        [--ratios-for-r D --fits-for-r D] --expect-bkg-sha256 H --out-dir D
    python3 -B joint139/setup139.py repeat --a D --b D --tag T --seeds FIRST:LAST

``flux`` (control 2, amendment 1 part 3). For each of the 100 flux versions: the expected reconstructed signal and the true weight of every test cell,
counted as in the cell rule. The weighted mean of each over the versions must be within 1% of the central value, or the program says STOP. The central
counts must equal those in the cell list exactly.

``shifts G`` (section 3), for G one of GENERATORS. From the generator's 16 noise-free half/quarter pairs, its prediction and the frozen V:
b, a, se and S. For the four outside generators, from the three noise-free fits: d1 = fine - merged x2, d2 = merged x2 - merged x4,
r = |d1|_W / |d2|_W and F = max(2, r / (1 - r)); r of 1 or more, or |d2| = 0, gives "no claim". Every product passes the form check first.
Amendment 2 (rfiles139.py): if more than one fifth of the generator's test cells are affected, the outcome is "no claim" and NO fit is opened. If fewer
are, r comes from three more fits, made with the changed files, and the r of the declared fits is recorded as "not used". d1 always comes from the
declared fits.
r is NOT computed before the director allows it: R_ALLOWED below names the committed file with the director's line; while it is empty, or the file or the
line is another, ``shifts`` refuses the four outside generators. The line names the frozen V by its sha256, so it allows r with that V only.
The half pairs also serve the closure tests (CLOSURE-139), so ``shifts`` opens none of them, for any of the five generators, before the line that
CLOSURE-139 gets for this use is bound and on main: HALF_ALLOWED names that committed file, its sha256 and the line. While it is empty, all stay closed.
The line names the setup file by its sha256, so --setup-file, the setup.json that came back with the products, must be that file (with its run folder filled in).
Outside the generator's own test cells every shift is zero.

``repeat``: the pilot job that is run twice, on two nodes. Every array must agree bit for bit, and every record field except MAY_DIFFER.

MEASURES: properties of the simulation and of the method. It reads no data. CANNOT AUTHORIZE: a job, a frozen number, a statement about a generator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (HERE, ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import cells139  # noqa: E402
import fit139  # noqa: E402
import nullexp139  # noqa: E402
import noatime139  # noqa: E402
import rfiles139  # noqa: E402
import ratios139  # noqa: E402
import s5c_partition  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5e_candidate  # noqa: E402
import s5p_form  # noqa: E402
import s5p_inference  # noqa: E402
import s5p_joint as sj  # noqa: E402

Stop = ratios139.Stop
GENERATORS = ("mnvtune_v1", "genie_cv", "genie_mec", "nuwro_cv", "gibuu_cv")       # i = 0 to 4 of the declaration
PAIRS, PAIR_SEED = 16, 2170000
FLUX_LIMIT = 0.01
# The committed file with the director's line, its sha256, the line. Empty: refused
R_ALLOWED = ("docs/orchestration/state/v2-20261130/joint139-20261223/frozen/GO-JOINT139-R.txt", "877df75031cb684cbf568bc45c7a5ce3646412c70324b088d96924a2d13e7560",
             "GO-JOINT139-R 2026-12-24T23:05Z V d6e25bb9642d2f5355275deda8b68d9a4eca240b28d40d1fb5bf7ff3ada9164b director; r and its factors from simulation only, "
             "by the programs of the bound declaration, once V and this line are on main; no p-value of the data")
# The same three for CLOSURE-139's line about this use of the half pairs. Empty: refused. This one is for the second submission's setup file. The first
# line (FIVE-TRUTHS.md) names the setup file of the submission that stopped on 2026-12-23.
HALF_ALLOWED = ("docs/orchestration/state/v2-20261130/closure139-20261222/FIVE-TRUTHS-AMENDMENT-1.md", "61d7ec303e72985e80467b8b4f1a563173a3112236d9ac28f10e1e4a4bc7b7b9",
                "TRUTHS-FIVE BOUND setup.in.json 9a7ca524335bb4749149ac67c1370fd06ea93d3a185fbf5c0509a73a13592948 opens the 80 half-simulation files to setup139.py shifts only")
HALF_LINE = r"TRUTHS-FIVE BOUND setup\.in\.json ([0-9a-f]{64}) opens the 80 half-simulation files to setup139\.py shifts only"
R_LINE = r"GO-JOINT139-R \d{4}-\d\d-\d\dT\d\d:\d\dZ V ([0-9a-f]{64})( .*)?"   # the sha256 is the frozen V's
# The fields in which two runs of one job may differ: which job it was, and how long things took. All others must agree.
MAY_DIFFER = ("slurm_job", "seconds_unfold", "refinement.seconds")


# ------------------------------------------------------------------------------------------------------------------ flux check

def flux_counts(npz: Path, bank: Path, cells: list) -> tuple[np.ndarray, np.ndarray]:
    """(central, versions): reconstructed signal and true weight, shapes (2, cells) and (100, 2, cells)."""
    sim = cells139.Simulation(npz)
    gen, reco, passed = sim["MCgen"], sim["MCreco"], np.asarray(sim["pass_reco"], bool)
    with np.load(bank / "cv.npz", allow_pickle=False) as cv:
        g = cv["MCgen"]
        same = g.shape == gen.shape and np.array_equal(cv["MCreco"], reco) and np.array_equal(cv["pass_reco"], passed)
        # the rows without a true value are NaN in the bank and -9999 in the event file
        if not same or np.any(np.any(g != gen, axis=1) & ~(np.any(np.isnan(g), axis=1) & np.any(gen < -9000, axis=1))):
            raise Stop(f"{bank}: its rows are not those of the event file")
        del g
    e = [np.asarray(cells139.J_EDGES[a], float) for a in cells139.AXES]
    at = (np.where(passed, s5c_partition.cell_index(reco, e), -1), s5c_partition.cell_index(gen, e))
    rows = [np.flatnonzero(c >= 0) for c in at]
    at = [c[r] for c, r in zip(at, rows)]

    def count(k, w):
        w = np.asarray(w, float)[rows[k]]
        if not np.all(np.isfinite(w)):
            raise Stop("a weight that is not finite, in a cell")
        return np.bincount(at[k], weights=w, minlength=243)[cells]

    central = np.array([count(0, sim["w_reco"]), count(1, sim["w_truth"])])
    out = np.empty((nullexp139.N_FLUX, 2, len(cells)))
    for u in range(nullexp139.N_FLUX):
        for k, key in enumerate(("wr", "wt")):
            w = np.load(bank / f"Flux_{u}_{key}.npy", mmap_mode="r")
            if w.shape != passed.shape:
                raise Stop(f"Flux_{u}_{key}: another number of rows")
            out[u, k] = count(k, w)
    return central, out


def flux(npz: Path, bank: Path, cells_file: Path, weights: Path, out: Path) -> dict:
    if out.exists():
        raise Stop(f"refusing to overwrite {out}")
    cells, rec = ratios139.load_cells(cells_file)
    w = nullexp139.flux_weights(weights)
    names = sorted(p.name for p in Path(bank).glob("Flux_*_wt.npy"))
    if names != sorted(f"Flux_{u}_wt.npy" for u in range(nullexp139.N_FLUX)):
        raise Stop(f"{bank}: not the flux versions 0 to {nullexp139.N_FLUX - 1}")
    if cells139.file_sha(npz) != ratios139.EVENTS_SHA:
        raise Stop(f"{npz} is not the 139.57 event file")
    central, version = flux_counts(npz, Path(bank), cells)
    listed = json.loads(Path(cells_file).read_text())["per_cell"]
    if not np.array_equal(central, np.array([listed["expected_reco_signal"], listed["truth"]])[:, cells]):
        raise Stop("the central counts differ from the cell list's")
    mean = np.tensordot(w, version, 1)
    spread = np.sqrt(np.tensordot(w, (version - mean) ** 2, 1))
    off, within = mean / central - 1, np.abs(mean - central) <= FLUX_LIMIT * central
    res = {"schema": "joint139-flux/1", "eavail_definition": ratios139.MASS, "cells": rec, "events_sha256": ratios139.EVENTS_SHA,
           "flux_weights_sha256": cells139.file_sha(weights), "effective_versions": float(1 / np.sum(w ** 2)), "limit": FLUX_LIMIT,
           "largest_offset": float(np.max(np.abs(off))), "pass": bool(np.all(within)), "code_sha256": nullexp139.loaded_code(),
           "per_cell": {q: {"cell": cells, "central": central[k].tolist(), "mean_over_central_minus_1": off[k].tolist(),
                            "spread_over_central": (spread[k] / central[k]).tolist()} for k, q in enumerate(("expected_reco_signal", "true_weight"))}}
    with open(out, "x") as f:
        f.write(json.dumps(res, indent=1) + "\n")
    return res


# ----------------------------------------------------------------------------------------------------------- shifts and factor

REFINEMENT = {"candidate": "R", "candidate_refine_override": s5e_candidate.CANDIDATES["R"]}       # s5e_candidate.install puts these two into the code table


def own_code(tables: list, what: str) -> dict:
    """The products' code table, after two checks: all products have the same one, and each file in it is the one in this checkout. Its two entries that are
    no files must be the declared refinement."""
    if not tables or any(t != tables[0] for t in tables) or not tables[0]:
        raise Stop(f"{what}: made by more than one version of the code")
    for name, want in tables[0].items():
        if name in REFINEMENT:
            if want != REFINEMENT[name]:
                raise Stop(f"{what}: made with another refinement")
            continue
        places = [REPO / name] if "/" in name else [ND / name, REPO / "2d-unfolding" / name]
        if not any(p.is_file() and cells139.file_sha(p) == want for p in places):
            raise Stop(f"{what}: {name} is not the file in this checkout")
    return tables[0]


def code_of(m: dict) -> dict:
    return {**m.get("code_sha256", {}), **(m.get("joint139") or {}).get("code_sha256", {})}


def settings(bkg_sha: str) -> dict:
    """What the record of every product of nullexp139.py says, by the names that the writer gives (test_setup139.py runs the real one)."""
    return {"schema": "s5p-null-experiment/1", "config": "R", "iters": 5, "capacity": None, "input_npz_sha256": ratios139.EVENTS_SHA, "bkg_dump_sha256": bkg_sha,
            "joint139.eavail_definition": ratios139.MASS, "estimator_params.random_state": fit139.SETTINGS["estimator_seed"], **{f"code_sha256.{k}": v for k, v in REFINEMENT.items()}}


def product_form(bkg_sha: str, code: dict, model_bands: list) -> dict:
    """The design's ``product_form``: what every pilot, calibration and power product must say. ``code``: the table of one of them (``code_of``)."""
    return {"equal": settings(bkg_sha) | {"development": {"expectation": False, "mc_fraction": "half"},
                                          "joint139.flux_draw": {"rule": "constraint weights", "sha256": nullexp139.s1_assemble.CONSTRAINT_SHA256}},
            "code_sha256": code, "nuisance": {"model": sorted(model_bands), "detector": list(nullexp139.ne.DETECTOR_BANDS), "lateral": list(nullexp139.ne.LATERAL_BANDS), "flux_versions": 100}}


def own_form(seed_base: int, hypothesis: str, alternative: str | None = None) -> dict:
    """One ensemble's "form": its first seed and its ratio files, by sha256."""
    more = {"alternative": None} if alternative is None else {"alternative.sha256": alternative, "alternative.amplitude": 1.0}
    return {"seed_base": seed_base, "equal": {"hypothesis.sha256": hypothesis} | more}


def pairs(folder: Path, G: str, size: str, ratio_sha: str, bkg_sha: str) -> tuple[list, dict]:
    """The 16 products of one size in seed order, after the form check."""
    first = PAIR_SEED + 100 * GENERATORS.index(G)
    files = sj.product_files(str(Path(folder) / "*.npz"))
    code = own_code([code_of(sj.meta(f)) for f in files], f"{G}, {size}")
    equal = settings(bkg_sha) | {"hypothesis.sha256": ratio_sha, "alternative": None, "development": {"expectation": True, "mc_fraction": size}}
    s5p_form.check(files, {"seed_base": first, "count": PAIRS, "equal": equal, "code_sha256": code, "nuisance": None})
    for f in files:
        m = sj.meta(f)
        if m["split_key"] != s5c_pseudo.split_key_for(m["pseudo_seed"]):
            raise Stop(f"{f}: its split does not belong to its seed")
    return sorted(files, key=lambda f: sj.meta(f)["pseudo_seed"]), code


def fit(path: Path, name: str, ratio_sha: str, bkg_sha: str, for_r: bool = False) -> tuple[np.ndarray, dict]:
    with np.load(path, allow_pickle=False) as z:
        x, m = np.asarray(z["xsec_flat"], float), json.loads(str(z["meta"]))
    want = fit139.SETTINGS | {"schema": "s5e-trace/1", "pseudo_seed": None, "no_background": False, "capacity": None, "missed": "regress",
                              "seed_per_estimator": False, "coords": "float32", "jitter_f32": None, "sentinel_rows_dropped": 0, "refine_override": None,
                              "expectation_template": False, "eavail_ratio_sha256": ratio_sha, "input_npz_sha256": ratios139.EVENTS_SHA,
                              "bkg_dump_sha256": bkg_sha, "joint139.eavail_definition": ratios139.MASS, "joint139.ratio": name, "joint139.for_r": for_r}
    bad = [k for k, v in want.items() if s5p_form.at(m, k) is s5p_form.MISSING or s5p_form.at(m, k) != v]
    if bad or x.shape != (s5p_form.N_FINE,) or not np.all(np.isfinite(x)):
        raise Stop(f"{path}: not the declared fit ({', '.join(bad) or 'a number that is not finite, or another size'})")
    return x, own_code([code_of(m)], str(path))


def factor(n1: float, n2: float) -> tuple[float | None, float | None]:
    """(r, F). F is None for "no claim". r is None if the second size is zero."""
    if not (np.isfinite(n1) and np.isfinite(n2)):
        raise Stop("a step whose size is not finite")
    if n2 == 0:
        return None, None
    r = n1 / n2
    return r, (max(2.0, r / (1 - r)) if r < 1 else None)


def permission(constant: str, form: str, no: str) -> dict:
    """The committed file, its sha256 and the line that this constant names, or Stop."""
    given = globals()[constant]
    if not isinstance(given, tuple) or len(given) != 3:
        raise Stop(f"{no}{constant} is not filled in")
    name, digest, line = given
    path = REPO / name
    if not path.is_file() or cells139.file_sha(path) != digest or not re.fullmatch(form, line) or line not in path.read_text().splitlines():
        raise Stop(f"{no}{name} is not that file, or has no such line")
    return {"path": name, "sha256": digest, "line": line}


def r_allowed(v_sha256: str) -> dict:
    no = "r is not computed before the director allows it: "
    given = permission("R_ALLOWED", R_LINE, no)
    if re.fullmatch(R_LINE, given["line"])[1] != v_sha256:
        raise Stop(f"{no}the line is for another V")
    return given


def half_allowed(setup_file) -> dict:
    """The line, if it names the setup file that the products were made with. The submission wrote setup.json from the committed setup.in.json by putting
    the run folder in place of @PW@; here the folder is taken out again and the sha256 compared."""
    no = "the half pairs stay closed until CLOSURE-139's line for this use is on main: "
    given = permission("HALF_ALLOWED", HALF_LINE, no)
    text = Path(setup_file).read_text()
    root = json.loads(text).get("root")
    folder = root.removesuffix("/run") if isinstance(root, str) else ""
    if not folder.startswith("/") or hashlib.sha256(text.replace(folder, "@PW@").encode()).hexdigest() != re.fullmatch(HALF_LINE, given["line"])[1]:
        raise Stop(f"{no}the line is for another setup file than {setup_file}")
    return given | {"setup_file_sha256": cells139.file_sha(setup_file)}


def shifts(G: str, a) -> dict:
    opened = half_allowed(a.setup_file)
    allowed = None if G == "mnvtune_v1" else r_allowed(a.v_sha256)
    out, js = Path(a.out_dir) / f"shifts-{G}.npz", Path(a.out_dir) / f"shifts-{G}.json"
    if out.exists() or js.exists():
        raise Stop(f"refusing to overwrite {out} or {js}")
    cells, rec = ratios139.load_cells(a.cells)
    U, names, pz = sj.j_matrix({}, cells)
    dom = pz <= 1 if G == "gibuu_cv" else np.ones(len(cells), bool)
    if cells139.file_sha(a.v) != a.v_sha256:
        raise Stop(f"{a.v} is not the frozen V")
    with np.load(a.v, allow_pickle=False) as z:
        V, vnames = np.asarray(z["V"], float), [str(n) for n in z["names"]]
    if vnames != names or V.shape != (len(cells),) * 2 or not np.all(np.isfinite(V)):
        raise Stop("V is for other cells, or has a number that is not finite")

    def ratio(name):
        path = Path(a.ratios) / f"{name}-139.json"
        r = ratios139.read_ratio(path)
        if r["name"] != name or r["cells"]["sha256"] != rec["sha256"]:
            raise Stop(f"{path}: another ratio, or made with another cell list")
        return cells139.file_sha(path)

    fits = {} if G == "mnvtune_v1" else {t: f"{t}-{G}" for t in ("F", "M2", "M4")}
    hyp = ratio("J-mnvtune_v1" if G == "mnvtune_v1" else fits["F"])
    grid = ratios139.check_grid(a.grids, ratios139.MNVTUNE if G == "mnvtune_v1" else ratios139.FULL[G])
    mu, var = sj.prediction(grid["path"], U)
    W = V[np.ix_(dom, dom)] + np.diag(var[dom])
    s5p_inference.positive_definite(W, "W")
    Winv = np.linalg.inv(W)
    size = lambda x: float(np.sqrt(x[dom] @ Winv @ x[dom]))  # noqa: E731
    half, c1 = pairs(a.half, G, "half", hyp, a.expect_bkg_sha256)
    quarter, c2 = pairs(a.quarter, G, "quarter", hyp, a.expect_bkg_sha256)
    if c1 != c2:
        raise Stop(f"{G}: the two halves of the pairs were made by other code")
    fh, fq = (np.array([U @ sj.xs(f) for f in files]) for files in (half, quarter))
    S, info = sj.shift_vector({"mode": "bias_aligned_upper"}, np.zeros(len(cells)), fh - fq, fh, mu, var, V, dom)
    arrays = {"S_J": S, "b_J": np.where(dom, fh.mean(0) - mu, 0.0), "pairs_J": fh - fq}
    res = {"schema": "joint139-shifts/1", "generator": G, "eavail_definition": ratios139.MASS, "cells": rec, "test_cells": int(dom.sum()),
           "v_sha256": a.v_sha256, "prediction": grid | {"path": Path(grid["path"]).name}, "hypothesis_sha256": hyp,
           "S": {k: info[k] for k in ("bias_norm_W", "a", "se", "n_pairs", "magnitude")}, "condition_number_W": float(np.linalg.cond(W)),
           "inputs_sha256": {Path(f).name: cells139.file_sha(f) for f in half + quarter}, "code_sha256": {"pairs": c1}, "half_allowed": opened}
    if fits:
        count = rfiles139.affected(G, a.ratios, a.cells)
        res |= {"r_allowed": allowed, "one_value": count}
    if fits and count["no_claim"]:                                             # decided before any fit is opened
        res |= {"r": None, "factor": None, "outcome": "no claim", "why": f"{count['count']} of {count['tested_cells']} test cells are affected, more than one fifth"}
    elif fits:
        def steps(folder, name_of, digest_of, for_r):
            x, tables = {}, []
            for t, name in fits.items():
                path = Path(folder) / f"{name_of(name)}.npz"
                xsec, table = fit(path, name, digest_of(name), a.expect_bkg_sha256, for_r)
                x[t] = U @ xsec
                tables.append(table)
                res["inputs_sha256"][path.name] = cells139.file_sha(path)
            code = own_code(tables, f"{G}, fits")
            return np.where(dom, x["F"] - x["M2"], 0.0), np.where(dom, x["M2"] - x["M4"], 0.0), code

        d1, d2, code = steps(a.fits, str, ratio, False)
        r, F = factor(size(d1), size(d2))
        arrays |= {"D_J": d1, "D2_J": d2}
        res["code_sha256"]["fits"] = code
        res |= {"d1_size_W": size(d1), "d2_size_W": size(d2)}
        if count["affected"]:
            if a.ratios_for_r is None or a.fits_for_r is None:
                raise Stop(f"{G}: {count['count']} cells are affected, so r needs --ratios-for-r and --fits-for-r")
            res["not_used"] = {"r": r, "why": "r of the unchanged files; amendment 2 forms r from the changed ones"}
            changed = {name: rfiles139.check(Path(a.ratios_for_r) / f"{name}-for-r-139.json", Path(a.ratios) / f"{name}-139.json", a.grids, count["affected"], a.cells) for name in fits.values()}
            e1, e2, code2 = steps(a.fits_for_r, lambda n: f"{n}-for-r", changed.get, True)
            if code2 != code:
                raise Stop(f"{G}: the fits for r were made by other code than the declared fits")
            r, F = factor(size(e1), size(e2))
            arrays |= {"D_J_for_r": e1, "D2_J_for_r": e2}
            res |= {"ratios_for_r_sha256": changed, "d1_size_W_for_r": size(e1), "d2_size_W_for_r": size(e2)}
        res |= {"r": r, "factor": F, "outcome": "no claim" if F is None else "a factor"}
    else:
        res |= {"factor": None, "outcome": "no step: the hypothesis is the simulation itself"}
    if not all(np.all(np.isfinite(v)) for v in arrays.values()) or not all(np.isfinite(v) for v in res["S"].values()):
        raise Stop("a shift that is not finite")
    with open(out, "xb") as f:
        np.savez(f, **arrays, names=np.array(names))
    res["file"] = {"path": out.name, "sha256": cells139.file_sha(out)}
    res["code_sha256"]["this"] = nullexp139.loaded_code()
    with open(js, "x") as f:
        f.write(json.dumps(res, indent=1) + "\n")
    return res


# -------------------------------------------------------------------------------------------------------- the repeated pilot job

def flat(record, prefix="") -> dict:
    if not isinstance(record, dict) or not record:
        return {prefix[:-1]: record}
    return {k: v for key, x in record.items() for k, v in flat(x, f"{prefix}{key}.").items()}


def node(folder: Path, tag: str, seed: int, job) -> str:
    """The node where this seed ran in this job, from its start marker."""
    found = {p.read_text().split()[0] for p in (Path(folder) / "started").glob(f"{tag}_s{seed}.{job}.*")}
    if len(found) != 1:
        raise Stop(f"{folder}: no single start marker for seed {seed} in job {job}")
    return found.pop()


def repeat(A: Path, B: Path, tag: str, seeds: list) -> dict:
    """What differs between the two runs, by name. It never returns a value of a result."""
    diff, nodes = {}, []
    for s in seeds:
        z = [np.load(Path(d) / f"{tag}_s{s}.npz", allow_pickle=False) for d in (A, B)]
        m = [flat(json.loads(str(x["meta"]))) for x in z]
        names = sorted((set(z[0].files) | set(z[1].files)) - {"meta"})
        what = [f"array {n}" for n in names if not all(n in x.files for x in z) or z[0][n].dtype != z[1][n].dtype or z[0][n].shape != z[1][n].shape
                or z[0][n].tobytes() != z[1][n].tobytes()]
        gone = object()
        what += [f"field {k}" for k in sorted(set(m[0]) | set(m[1])) if k not in MAY_DIFFER and json.dumps(m[0].get(k), sort_keys=True) != json.dumps(m[1].get(k), sort_keys=True)
                 or m[0].get(k, gone) is gone or m[1].get(k, gone) is gone]
        nodes.append([node(d, tag, s, r.get("slurm_job")) for d, r in zip((A, B), m)])
        if what:
            diff[s] = what
    if any(a == b for a, b in nodes):
        raise Stop("a seed ran on the same node both times, so this is no test of two nodes")
    return diff


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("flux", allow_abbrev=False)
    for name in ("--npz", "--bank", "--cells", "--flux-weights", "--out"):
        f.add_argument(name, type=Path, required=True)
    s = sub.add_parser("shifts", allow_abbrev=False)
    s.add_argument("generator", choices=GENERATORS)
    for name in ("--setup-file", "--cells", "--v", "--grids", "--ratios", "--half", "--quarter", "--out-dir"):
        s.add_argument(name, type=Path, required=True)
    for name in ("--fits", "--ratios-for-r", "--fits-for-r"):
        s.add_argument(name, type=Path, default=None)
    s.add_argument("--v-sha256", required=True)
    s.add_argument("--expect-bkg-sha256", required=True)
    r = sub.add_parser("repeat", allow_abbrev=False)
    r.add_argument("--a", type=Path, required=True)
    r.add_argument("--b", type=Path, required=True)
    r.add_argument("--tag", required=True)
    r.add_argument("--seeds", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "flux":
            res = flux(a.npz, a.bank, a.cells, a.flux_weights, a.out)
            print(f"{'PASS' if res['pass'] else 'STOP'}: the weighted flux mean is within {res['largest_offset']:.4%} of the central one in {res['cells']['cells']} cells")
            return 0 if res["pass"] else 3
        if a.cmd == "shifts":
            if (a.fits is None) != (a.generator == "mnvtune_v1"):
                raise Stop("--fits goes with the four outside generators, and only with them")
            res = shifts(a.generator, a)
            print(json.dumps({k: res.get(k) for k in ("generator", "test_cells", "S", "d1_size_W", "d2_size_W", "d1_size_W_for_r", "d2_size_W_for_r", "r", "factor", "outcome", "why", "not_used")}))
            return 0
        first, last = map(int, a.seeds.split(":"))
        diff = repeat(a.a, a.b, a.tag, list(range(first, last + 1)))
        if diff:
            seed = min(diff)
            print(f"STOP: {len(diff)} of {last - first + 1} experiments differ; seed {seed}: {', '.join(diff[seed][:6])}")
            return 3
        print(f"PASS: {last - first + 1} experiments agree bit for bit; fields left out: {', '.join(MAY_DIFFER)}")
        return 0
    except (Stop, ValueError, OSError, np.linalg.LinAlgError) as e:
        print(f"STOP {e}")
        return 3


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
