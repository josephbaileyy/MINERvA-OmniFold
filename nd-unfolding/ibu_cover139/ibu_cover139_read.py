#!/usr/bin/env python3
"""The reading of binned IBU's coverage test at 139.57 MeV (S296; declaration ibu_cover139.DECLARATION, sections 3 to 8). Four steps, each once, each from files at given sums:

    ibu_cover139_read.py controls --root R --units U --pseudo F --unit-check F --detector F --again F --again-own F --out controls.json
    ibu_cover139_read.py limits   --root R --units U --controls F:SHA --flux-constraint F --clip-g18 F:SHA --clip-ar23 F:SHA --out limits.json
    ibu_cover139_read.py grade    --root R --units U --controls F:SHA --limits F:SHA --flux-constraint F --gate-g18 F:SHA --gate-ar23 F:SHA [--decision F:SHA] --out grade.json
    ibu_cover139_read.py offset   --root R --units U --controls F:SHA --limits F:SHA --grade F:SHA --flux-constraint F --truth T --weights own|stand-in --out offset-T-W.json

R holds main/ (600 pseudo-experiments, central values, 175 variations and 50 replicas per tune, the clipping runs), own/ (the 175 variations per tune on the own-weights road), again/ and again-own/
(repeats), control/ (the five on data) and shifted/ (ten). U: REF-G1-139's units.

controls  control 8: the 1,431 files are there and no other, each with its tune, role and item, made by one program from one set of inputs; and the five comparison records are passes of these files.
limits    per tune, with own and with stand-in weights: the covariance (LL5D's construction, ``ll5d_b.remade``, unchanged; the model spread and the shifted muons are binned IBU's own), control 7, the
          expected probabilities and limits (``fd_1b_null``, unchanged) at the declared seeds. Then the clipping check in units of the own-weights sigma. No pseudo-experiment is opened.
grade     both gradings in one run: the counts of the 300 against the limits, and what section 7 lists beside them. The own-weights one decides. It opens the pseudo-experiments only if everything before
          has passed; if the clipping check went to the director and Joseph, only with their decision (a file that names the sum of the limits).
offset    beside a grading: the chance of "low" with the model spread as one fixed offset (``offset_chance.py``, unchanged), with its two controls.

It prints a step's verdict and no value. MEASURES: how often the interval of an additive covariance covers a known truth, at two tunes. CANNOT AUTHORIZE: a change to a value or an uncertainty, or a sentence."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ibu_cover139 as C  # noqa: E402
import offset_chance as OC  # noqa: E402
import read139  # noqa: E402
import ref_g1_139_read as RR  # noqa: E402
from ibu_cover139 import Stop, need, same  # noqa: E402

ND, REPO, B139 = C.ND, C.REPO, C.bind139
SCHEMA, ROADS, N, TOL = "ibu-cover139-read/1", ("own", "stand-in"), 300, 1e-12
#: declaration section 5: the seeds of the expected probabilities, and of the chances with a fixed offset (the first one is printed, the eight others serve its control)
SEED = {("own", "g18"): 4_852_110, ("own", "ar23"): 4_852_210, ("stand-in", "g18"): 4_852_120, ("stand-in", "ar23"): 4_852_220}
OFFSET_SEED = {k: v + 200 for k, v in SEED.items()}
#: version 2's factor for the MINOS energy shifts (``s1_assemble.x01_scale``; its sum is pinned there)
X01 = REPO / "docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz"
COMPARED = {"pseudo": ("pseudo", 602), "unit_check": ("units", 5), "detector": ("detector", 16), "again": ("again", 10), "again_own": ("again", 2)}
ONE_KIND = ("ibu_code_sha256", "declaration_sha256", "estimator", "iterations_graded", "background")
ONE_WRITER = ("schema", "config", "iters", "input_npz_sha256", "bkg_dump_sha256", "pins_sha256", "flux_table_sha256", "tdw_ref_sha256", "code_sha256", "numpy_version")


def raw_at(spec: tuple[Path, str]) -> bytes:
    path, want = spec
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb") as fh:
        raw = fh.read()
    need(hashlib.sha256(raw).hexdigest() == want, f"{path} isn't at the sha256 given")
    return raw


def functional() -> np.ndarray:
    """The sixteen cells over the fine bins."""
    m = B139.modules()
    return m["sa"].functional_matrix(m["sa"].fine_map(REPO / R_CFG()["definition"]["path"]))


def R_CFG() -> dict:
    return C.R.load_config(C.CONFIG)


# ------------------------------------------------------------------------------------------------- control 8

def members() -> dict[str, list[tuple[str, str, str]]]:
    """folder -> (tune, role, item) of every file of the test: 1,431."""
    b = B139.modules()["ll5d_b"]
    each = {t: [x for x in b.items(t) if x[0] != "seed"] for t in b.TRUTHS}
    toys = [(t, "toy", f"all_{s}") for t in b.TRUTHS for s in list(B139.TOY_SEEDS[t])[:2]]
    return {"main": [(t, r, i) for t in b.TRUTHS for r, i in each[t]], "own": [(t, r, i) for t in b.TRUTHS for r, i in each[t] if r == "block"],
            "again": toys + [(t, r, i) for t in b.TRUTHS for r, i in (("block", "MaRES_0"), ("block", "GEANT_Pion_0"), ("stat", "1"))],
            "again-own": [(t, "block", "MaRES_0") for t in b.TRUTHS], "control": [("data", "control", i) for i in C.CONTROLS], "shifted": [("data", "shifted", i) for i in C.SHIFTED]}


def file_name(folder: str, truth: str, role: str, item: str) -> str:
    return f"ibu_shifted_{item}.npz" if folder == "shifted" else B139.modules()["ll5d_b"].product_name(truth, role, item)


def header_checked(folder: str, who: tuple[str, str, str], m: dict, pins: dict, shifted: dict) -> dict:
    """One file says that it is what its place in the test says. Returns what all files must have in common."""
    truth, role, item = who
    at = f"{folder}/{file_name(folder, *who)}"
    need((m["truth"], m["role"], m["item"]) == who and (m["estimator"], m["iterations_graded"], m["background"], m["declaration_sha256"]) == ("binned IBU", C.K, "folded in", C.DECLARATION), f"{at}: another unfolding")
    common = {k: m[k] for k in ONE_KIND}
    if folder == "shifted":
        need([m["input_npz_sha256"], m["bkg_dump_sha256"]] == shifted[item], f"{at}: made from other files")
        return common
    need((m["input_npz_sha256"], m["bkg_dump_sha256"]) == (pins["input_npz"]["sha256"], pins["bkg_dump"]["sha256"]), f"{at}: made from other events")
    own = folder in ("own", "again-own") or (folder == "control" and item in ("MaRES_0", "Flux_0"))
    need(m["missed_events"] == ("own weights" if own else "central weights"), f"{at}: the missed events carry other weights")
    if own:
        need(m["own_weights"]["universe"] == item, f"{at}: another variation's weights")
        common |= {k: m["own_weights"][k] for k in ("list_sha256", "map_sha256")}
    if role == "central":
        need(m["no_draws"]["inputs"] == "equal bit by bit", f"{at}: control 4 isn't in the file")
    if role == "toy":
        need(f"{m['reading']}_{item.rpartition('_')[2]}" == item, f"{at}: another reading")
    return common | {k: m[k] for k in ONE_WRITER}


def shifted_list() -> dict:
    rows = [r.split("\t") for r in (HERE / "shifted-muons.tsv").read_text().splitlines()[1:]]
    return {r[0]: [r[2], r[4]] for r in rows}


def controls(a) -> dict:
    pins, shifted, sums, common = B139.read_pins()["pins"], shifted_list(), {}, {}
    for folder, who in members().items():
        names = {file_name(folder, *w): w for w in who}
        have = {p.name for p in (a.root / folder).iterdir() if p.suffix == ".npz" or ".partial" in p.name}
        need(have == set(names) and len(names) == len(who), f"{folder}: {len(set(names) - have)} files are missing, {len(have - set(names))} are extra")
        for name, w in names.items():
            _, m = C.fields(a.root / folder / name, ())
            for k, v in header_checked(folder, w, m, pins, shifted).items():
                need(common.setdefault(k, v) == v, f"{folder}/{name}: not made like the others ({k})")
            sums[f"{folder}/{name}"] = C.file_sha(a.root / folder / name)
    folder_of = {"pseudo": ("main", None), "unit_check": ("control", None), "detector": ("main", "own"), "again": ("main", "again"), "again_own": ("own", "again-own")}
    records = {}
    for key, (what, n) in COMPARED.items():
        raw = getattr(a, key).read_bytes()
        rec, (ours, theirs) = json.loads(raw), folder_of[key]
        need((rec["schema"], rec["compare"], rec["declaration_sha256"], rec["verdict"], rec["not_equal"], rec["files"]) == (C.SCHEMA, what, C.DECLARATION, "PASS", {}, n), f"the comparison {key} isn't a pass of {n} files")
        need(rec["code_sha256"] == common["ibu_code_sha256"], f"the comparison {key} was made with another program")
        for side, folder in (("ours", ours), ("theirs", theirs)):
            need(len(rec["sha256"][side]) == n, f"the comparison {key} lacks sums")
            need(folder is None or all(sums.get(f"{folder}/{f}") == s for f, s in rec["sha256"][side].items()), f"the comparison {key} was made with other files")
        records[key] = {"sha256": hashlib.sha256(raw).hexdigest(), "theirs_sha256": rec["sha256"]["theirs"]}
    units = {u: C.file_sha(a.units / f"{u}.npz") for u in ["central", *(f"vertex_{v}" for v in R_CFG()["vertices"])]}
    need(units["central"] == records["unit_check"]["theirs_sha256"]["central.npz"], "REF-G1-139's central unit isn't the compared one")
    return {"verdict": "PASS", "files": len(sums), "sha256": sums, "made_with": common, "comparisons": records, "units_sha256": units}


# ------------------------------------------------------------------------------------------------- the covariance

class Files:
    """The test's files at the sums of the passed controls."""

    def __init__(self, root: Path, units: Path, controls: tuple[Path, str]):
        self.root, self.units, self.rec = root, units, json.loads(raw_at(controls))
        need((self.rec["schema"], self.rec["step"], self.rec["verdict"]) == (SCHEMA, "controls", "PASS"), "the controls haven't passed")
        need(self.rec["made_with"]["ibu_code_sha256"] == C.code(), "the unfoldings were made with another program")

    def npz(self, folder: str, name: str):
        return np.load(io.BytesIO(raw_at((self.root / folder / name, self.rec["sha256"][f"{folder}/{name}"]))), allow_pickle=False)

    def x(self, road: str):
        """``ll5d_b._x`` for these files. The method has no random seed: LL5D's second seed is the central value itself."""
        def read(_folder, truth, role, item, key="xsec_flat"):
            role = "central" if role == "seed" else role
            own = road == "own" and role == "block" and item.rpartition("_")[0] not in B139.modules()["sa"].DETECTOR_BANDS
            return np.asarray(self.npz("own" if own else "main", file_name("main", truth, role, item))[key], float)
        return read

    def model(self) -> tuple[np.ndarray, np.ndarray]:
        """(the central cells on data, one row per generator: its ratio to the central simulation, less one), from REF-G1-139's units."""
        cfg, got = R_CFG(), {}
        for u, want in self.rec["units_sha256"].items():
            need(C.file_sha(self.units / f"{u}.npz") == want, f"the unit {u} is another file")
            got[u] = RR.ibu_cells(self.units, u, cfg)[0]
        return got["central"], np.array([got[f"vertex_{v}"] / got["central"] - 1.0 for v in cfg["vertices"]])

    def shifted(self, U: np.ndarray) -> dict:
        """The five blocks of version 2's recipe from the ten unfoldings of data."""
        sa, out = B139.modules()["sa"], {}
        for band in sa.LATERAL_BANDS:
            X = []
            for i in (0, 1):
                z = self.npz("shifted", f"ibu_shifted_{band}_{i}.npz")
                x = np.asarray(z["xsec_flat"], float)
                X.append(U @ (x * sa.x01_scale(X01, z["flux"])[i][sa.pt_index()] if band == sa.MINOS else x))
            out[f"lat:{band}"] = sa.mat_cov(np.array(X))
        return out


def covariance(files: Files, U: np.ndarray, w: np.ndarray, truth: str, road: str) -> tuple[dict, np.ndarray, dict]:
    """(LL5D's rebuilt covariance at one tune with binned IBU's parts, the three rows of its model spread there, what ``remade`` had of the data)."""
    b = B139.modules()["ll5d_b"]
    f, S = files.model()
    need(np.all(f > 0), "a cell of the data's central value isn't positive")
    data = {"f": f, "blocks": files.shifted(U)}
    with mock.patch.object(b, "_x", files.x(road)):
        rm = b.remade(None, truth, data, U, w, S.T @ S, "all")
    return rm, S * rm["X_T"], data


def control_7(rm: dict, rows: np.ndarray, truth_cells: np.ndarray) -> dict:
    out = {}
    for k in ("C_e", "C_T"):
        M = rm[k]
        lam = np.linalg.eigvalsh((M + M.T) / 2)
        off = float(np.max(np.abs(M - M.T)) / np.max(np.abs(M)))
        need(np.all(np.isfinite(M)) and off <= TOL and lam[0] >= -TOL * lam[-1], f"control 7: {k} isn't symmetric and positive semi-definite")
        out[k] = {"asymmetry": off, "lowest_over_highest_eigenvalue": float(lam[0] / lam[-1])}
    off = float(np.max(np.abs(rows.T @ rows - rm["C_model_abs"])) / np.max(np.abs(rm["C_model_abs"])))
    need(off <= TOL, "control 7: the three rows don't give the model spread back")
    need(np.all(truth_cells > 0) and np.all(rm["X_T"] > 0), "control 7: a cell has a true or central value of zero or below")
    return {**out, "model_rows": off}


def digest(*arrays) -> str:
    h = hashlib.sha256()
    for x in arrays:
        h.update(np.ascontiguousarray(np.asarray(x, "<f8")).tobytes())
    return h.hexdigest()


def constraint(path: Path) -> np.ndarray:
    m = B139.modules()
    return m["mc"].via_noatime(m["sa"].flux_weights, path)


def limits(a) -> dict:
    m = B139.modules()
    b, fn = m["ll5d_b"], m["ll5d_b"].fn
    files, U, w, out, clip = Files(a.root, a.units, a.controls), functional(), constraint(a.flux_constraint), {}, {}
    for t in b.TRUTHS:
        true = U @ files.x("own")(None, t, "central", "T", "xtrue_flat")
        for road in ROADS:
            rm, rows, _ = covariance(files, U, w, t, road)
            seven = control_7(rm, rows, true)
            nl = fn.null_contents([law for _, law, _ in rm["laws"]], rm["gauss"], rm["C_T"], seed=SEED[road, t])          # stops if the parts don't add up to 1e-12
            thr = fn.thresholds(nl)
            out.setdefault(t, {})[road] = {"control_7": seven, "covariance_sha256": digest(rm["C_T"], rm["C_e"], rm["gauss"], rows), "X_T": rm["X_T"].tolist(), "sigma": np.sqrt(np.diag(rm["C_T"])).tolist(),
                                           "null": read139._plain(nl), "thresholds": thr, "size": fn.size(nl, thr)}
        cp, z = b.read_clip_prep(*getattr(a, f"clip_{t}")), files.npz("main", b.product_name(t, "clipmean", "all"))
        need(json.loads(str(z["meta"]))["clip_prep_sha256"] == getattr(a, f"clip_{t}")[1], f"{t}: the clipping run used another list")
        clip[t] = b.clip_offset(U, np.asarray(z["xsec_flat"], float), files.x("own")(None, t, "central", "T"), np.array(out[t]["own"]["sigma"]), cp, "all")
    hit = [f"{t}:{c}" for t in clip for c in clip[t]["cells_at_or_above_delta_star"]]
    return {"verdict": "TO_THE_DIRECTOR_AND_JOSEPH" if hit else "PASS", "tunes": out, "clipping": {"limit": b.CLIP_DELTA_STAR, "at_or_above": hit, "tunes": clip}, "controls_sha256": a.controls[1]}


# ------------------------------------------------------------------------------------------------- the two gradings

def passed_limits(a) -> dict:
    lim = json.loads(raw_at(a.limits))
    need((lim["schema"], lim["step"], lim["controls_sha256"]) == (SCHEMA, "limits", a.controls[1]), "the limits were made from other files")
    need(lim["code_sha256"] == code(), "the limits were made with another program")
    need(all(lim["tunes"][t][road]["null"]["seed"] == s for (road, t), s in SEED.items()), "the limits have another seed")
    return lim


def rebuilt(files: Files, U, w, t: str, road: str, lim: dict) -> tuple[dict, np.ndarray, dict, dict]:
    rm, rows, data = covariance(files, U, w, t, road)
    x = lim["tunes"][t][road]
    need(digest(rm["C_T"], rm["C_e"], rm["gauss"], rows) == x["covariance_sha256"], f"{t}, {road}: this isn't the covariance of the limits")
    return rm, rows, data, x


def grade(a) -> dict:
    m = B139.modules()
    b, mc = m["ll5d_b"], m["mc"]
    lim, files, U, w = passed_limits(a), Files(a.root, a.units, a.controls), functional(), constraint(a.flux_constraint)
    if lim["verdict"] != "PASS":
        need(a.decision is not None and a.limits[1] in raw_at(a.decision).decode(), "the clipping reaches the limit in a cell: the director and Joseph decide first, in a file that names the sum of the limits")
    ratio = {t: b.gate_ratios(*getattr(a, f"gate_{t}"), t)[f"{t}/all"] for t in b.TRUTHS}
    made = {(t, road): rebuilt(files, U, w, t, road, lim) for t in b.TRUTHS for road in ROADS}
    out, arrays = {}, {}
    for t in b.TRUTHS:                                                                               # every pseudo-experiment at the sum of the controls, before the first one counts
        for s in B139.TOY_SEEDS[t]:
            name = b.product_name(t, "toy", f"all_{s}")
            need(C.file_sha(a.root / "main" / name) == files.rec["sha256"][f"main/{name}"], f"{name} is another file than the controls'")
    for (t, road), (rm, rows, data, x) in made.items():
        E, _, X_true, _ = b.toy_errors(a.root / "main", t, "all", U, rm, data["f"])
        need(E.shape == (N, 16) and np.all(np.isfinite(E)), f"{t}: not {N} finite errors")
        need(np.all(X_true > 0), f"{t}: control 7: a pseudo-experiment has a cell with a true value of zero or below")
        g, chk, rule = b.graded(E, rm["C_T"], mc._null_dict(x["null"]))
        need(rule["passes"], f"{t}, {road}: control 7: LL5D's Cholesky rule fails: {rule['why']}")
        sig_e = np.sqrt(np.diag(rm["C_e"]))
        predicted = -sum(law.probs @ X - rm["X_T"] for _, law, X in rm["laws"] if X is not None)
        flagged = [i for i, low in enumerate(g["cell_flag"]) if low]
        out.setdefault(t, {})[road] = {
            "decides": road == "own", "grade": g, "expected_cell": x["null"]["p_cell"], "expected_joint": x["null"]["q_joint"], "limits": x["thresholds"], "cholesky": chk,
            "weakened": b.weakened(g["cell_flag"], ratio[t]), "clipping_in_low_cells": {f"R{i:02d}": lim["clipping"]["tunes"][t]["o_c"][i] for i in flagged},
            "beside": {"mean_offset": read139.mean_offset(E, rm["C_T"], np.asarray(predicted, float).tolist()),
                       "against_the_covariance_without_the_model_spread": {"counts": np.sum(np.abs(E) <= sig_e, axis=0).tolist(), "pull_sd": (E / sig_e).std(axis=0, ddof=1).tolist()}}}
        arrays |= {f"E_{t}_{road}": E, f"C_T_{t}_{road}": rm["C_T"], f"C_e_{t}_{road}": rm["C_e"]}
    for t in b.TRUTHS:
        out[t]["sigma_own_over_stand_in"] = (np.sqrt(np.diag(arrays[f"C_T_{t}_own"])) / np.sqrt(np.diag(arrays[f"C_T_{t}_stand-in"]))).tolist()
    npz = a.out.with_suffix(".npz")
    with open(npz, "xb") as fh:
        np.savez(fh, **arrays)
    own = {t: out[t]["own"]["grade"] for t in out}
    return {"verdict": "DONE", "tunes": out, "low_with_own_weights": {"joint": [t for t in own if own[t]["joint_flag"]], "cells": {t: [f"R{i:02d}" for i, low in enumerate(own[t]["cell_flag"]) if low] for t in own}},
            "limits_sha256": a.limits[1], "controls_sha256": a.controls[1], "arrays_sha256": C.file_sha(npz)}


# ------------------------------------------------------------------------------------------------- a fixed offset, beside

def offset(a) -> dict:
    m = B139.modules()
    lim, files, U, w = passed_limits(a), Files(a.root, a.units, a.controls), functional(), constraint(a.flux_constraint)
    g = json.loads(raw_at(a.grade))
    need((g["schema"], g["step"], g["verdict"], g["limits_sha256"]) == (SCHEMA, "grade", "DONE", a.limits[1]), "the grading was made with other limits")
    rm, rows, _, x = rebuilt(files, U, w, a.truth, a.weights, lim)
    got, nl, thr = g["tunes"][a.truth][a.weights]["grade"], x["null"], x["thresholds"]
    laws, first = [law for _, law, _ in rm["laws"]], OFFSET_SEED[a.weights, a.truth]
    run = lambda seed: OC.offset_chance(laws, rm["gauss"], rows, rm["C_T"], m["ll5d_b"].fn.simulate, seed, thr["k_cell"], counts=got["counts"], joint_cut=nl["chi2_cut"], low_joint=thr["k_joint"], joint_count=got["joint_count"])  # noqa: E731
    one = run(first)
    shares = [run(first + i)["joint"]["covered_on_average"] for i in range(1, 9)]
    try:
        cells = OC.control_anew(one["covered_on_average"], nl["p_cell"], one["errors"], nl["n_mc"])
        sd = float(np.std(shares, ddof=1))
        away = abs(one["joint"]["covered_on_average"] - nl["q_joint"]) / sd
        need(away <= 5, f"control: with the term drawn anew, the joint share is missed by {away:.1f} standard errors")
    except (SystemExit, Stop) as e:
        return {"verdict": "NOT PRINTED", "why": str(e), "goes_to": "the director; the gradings don't depend on it"}
    return {"verdict": "DONE", "truth": a.truth, "weights": a.weights, "chances": one, "controls": {"cells_worst_in_standard_errors": cells, "joint_in_standard_errors": away, "one_run_standard_error": sd}, "grade_sha256": a.grade[1]}


# ------------------------------------------------------------------------------------------------- main

def code() -> dict:
    own = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__).resolve(), HERE / "shifted-muons.tsv")}
    return {**C.code(), **own, **{rel: hashlib.sha256((ND / rel).read_bytes()).hexdigest() for rel in ("fd_1b_null.py", "fd_1b_mc.py", "fd_1b_score.py", "ll5d_b.py", "s1_assemble.py", "ensemble/ll5d139/offset_chance.py")}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    tunes = ("g18", "ar23")
    pinned = {"controls": (), "limits": ("controls", *(f"clip-{t}" for t in tunes)), "grade": ("controls", "limits", *(f"gate-{t}" for t in tunes)), "offset": ("controls", "limits", "grade")}
    for step, files in pinned.items():
        p = sub.add_parser(step, allow_abbrev=False)
        for k in ("root", "units", "out", *(("pseudo", "unit-check", "detector", "again", "again-own") if step == "controls" else ("flux-constraint",))):
            p.add_argument(f"--{k}", type=Path, required=True)
        for k in files:
            p.add_argument(f"--{k}", type=C.named, required=True)
        if step == "grade":
            p.add_argument("--decision", type=C.named)
        if step == "offset":
            p.add_argument("--truth", choices=tunes, required=True)
            p.add_argument("--weights", choices=ROADS, required=True)
    a = ap.parse_args(argv)
    m = B139.modules()
    try:
        need(not a.out.exists() and not a.out.with_suffix(".npz").exists(), f"{a.out} exists")
        with B139.bound("unfold"):
            rec = {"schema": SCHEMA, "step": a.cmd, "declaration_sha256": C.DECLARATION, "code_sha256": code(), **{"controls": controls, "limits": limits, "grade": grade, "offset": offset}[a.cmd](a)}
        text = json.dumps(rec, indent=1, sort_keys=True, allow_nan=False) + "\n"
        with open(a.out, "x") as fh:
            fh.write(text)
    except (Stop, B139.Refusal, read139.Refusal, RR.Refused, C.R.GateFailure, m["ll5d_b"].Refusal, m["ll5d"].Refusal, m["mc"].Refusal, m["ll5d_b"].fn.Refusal, OSError, KeyError, ValueError) as e:
        print(f"STOP {type(e).__name__}: {e}"[:1500], flush=True)
        return C.RC_STOP
    print(f"{a.cmd}: {rec['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
