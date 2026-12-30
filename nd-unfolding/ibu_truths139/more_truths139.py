#!/usr/bin/env python3
"""Binned IBU at the other five known truths, sixteen cells, 139.57 MeV. Rules: docs/orchestration/state/ibu-truths139-20261225/AMENDMENT-3.md

    python3 -B ibu_truths139/more_truths139.py check135 --npz of_inputs_5d.npz    --bkg bkg_dump.npz --out NEW.json
    python3 -B ibu_truths139/more_truths139.py unfold   --npz of_inputs_5d_v2.npz --bkg bkg_dump.npz --ratio-dir DIR --out NEW.npz
    python3 -B ibu_truths139/more_truths139.py truths   --mine NEW.npz --run-dir DIR --closure-dir DIR
    python3 -B ibu_truths139/more_truths139.py read     --mine NEW.npz --run-dir DIR --closure-dir DIR --grades result.json --without F --with F --shifts F
                                                        --bound BOUND-3.md --out NEW.json

It uses ibu_truths139.py unchanged, at its bound sha256: the same IBU, bins, iterations, limits and grading functions.
W1, W2, W3 and stage0c_gibuu: noise-free, one half of the simulation as data and the other for the unfolding, at the first split of OmniFold's runs.
closure_nuwro: noise-free, all of the simulation on both sides and no background, as OmniFold's one file for this truth.

SIMULATION ONLY. MEASURES: the bias of binned IBU on simulated data. CANNOT AUTHORIZE: a job, opening a file, or a sentence of the note.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu_truths139 as M  # noqa: E402

G, R, ne, Stop, STATE = M.G, M.R, M.ne, M.Stop, M.STATE
GUARD = STATE / "v2-20261130/eavail139/binding-f0-ratios"
for _p in (M.ND / "pv-ladder", GUARD):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import pvl_lib  # noqa: E402
import ratio_guard139  # noqa: E402
import s5e_deform  # noqa: E402

CODE = {
    "nd-unfolding/ibu_truths139/ibu_truths139.py": "aef302ff6b8b3f57b384298444b82cef65d95c5b12934a226e2ac5dbe90b9f4f",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    "nd-unfolding/pv-ladder/pvl_lib.py": "f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481",
    "docs/orchestration/state/v2-20261130/eavail139/binding-f0-ratios/ratio_guard139.py": "e64d8b2abdf60411950e5e7f28c71350f465e154b828f67bcc80bca9bf6f76f4",
}
SHAPES_LIST = (STATE / "v2-20261130/closure139-20261222/shapes-81.sha256", "8ed77ee4f6eedea695c2041ea501ce3c7c8945cd5dac1dcb00828e8a89ec3071")
FULL = G.CLOSURE                                                                 # closure_nuwro
TRUTHS = (*G.SHAPES, FULL)
SEED = {t: first for t, (_, first, _, _) in G.SHAPES.items()}                    # the first of OmniFold's 20 splits
RATIO = {t: (name, sha) for t, (_, _, name, sha) in G.SHAPES.items()} | {FULL: G.CLOSURE_RATIO}
RATIO135 = {                                                                     # the files of November's test, at fd_f0_regrade.py's sums
    "stage0c_gibuu": (STATE / "measurement-paper/5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json",
                      "c001dce873f2a758b0f62c1a8abc5c39a7bafdab4025429e350dbadd1bd8638b"),
    "W1": (STATE / "s5n/eavail-ratio-nuwro-over-genie.json", "2a208df97fcd63937587d67098feb542c5e7e6759693bcc0609f0eb5fa0ff767"),
    "W2": (STATE / "s5e/w2-genie-mec-over-cv-eavailW.json", "80e16f95702266d0e61b7529c8b5d36a5e4b140cfcde04640606b408c2b1e19b"),
    "W3": (STATE / "s5e/w3-nuwro-over-genie-pt-pz-eavail.json", "3455daf3ab5321a33314ca9ab51644c34134443cc49168c3be5c06a41d0e87bb"),
    FULL: (STATE / "measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/ratios/L-5D-PV/nuwro.json",
           "38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e"),
}
# Our sum: the field of OmniFold's file that must equal it. Its data have Poisson fluctuations, so its expected numbers of events are the ones to compare.
SAME_AS = {"n_half_a": "n_half_a", "n_half_b": "n_half_b", "n_bkg_source_c": "n_bkg_source_c", "n_bkg_template_d": "n_bkg_template_d",
           "pseudo_signal_events": "expected_signal", "pseudo_background_events": "expected_background_source", "template_weight_in_window": "template_weight_in_window"}
# November's test with all of the simulation on both sides: the median over the sixteen cells of |bias| after five iterations (REF-G1, R2)
FULL135 = (STATE / "measurement-paper/5d-community-20261024/fd/receipts-ref-g1/a1-read/readout.json", "4db170d36cffa0be2aeb53926e94158ef4e5e2e1d88fa50dd29baeace8ed6fd7")
READ_LINE = r"IBU-TRUTHS139-MORE READ [0-9]{4}-[0-9]{2}-[0-9]{2} mine ([0-9a-f]{64}) grades ([0-9a-f]{64})"
RUNG = pvl_lib.RUNGS["L-5D-PV"]


def code() -> dict:
    for rel, sha in CODE.items():
        M.pinned(M.REPO / rel, sha)
    return M.code() | CODE | {str(Path(__file__).resolve().relative_to(M.REPO)): M.file_sha(Path(__file__).resolve())}


# ---- the simulation

def ratio(name: str, folder: Path | None) -> dict:
    """The truth's ratio file at its sha256: 139.57 MeV from ``folder``, or November's 135 MeV file if there is none."""
    path, sha = RATIO135[name] if folder is None else (folder / RATIO[name][0], RATIO[name][1])
    d = json.loads(M.pinned(path, sha).read_text())
    return d if name == FULL else ratio_guard139.check_ratio_definition(d, "135" if folder is None else "139")


def weights(d: dict, name: str, rat: dict) -> np.ndarray:
    """The truth weight of every event, by the function that OmniFold's run of this truth used."""
    if name == FULL:
        if tuple(rat["axes"]) != RUNG[1]:
            raise Stop("the ratio isn't on the five axes of this truth")
        return pvl_lib.row_weight(d["MCgen"], RUNG[0], rat, d["pass_truth"])
    if G.SHAPES[name][0] == "eavail_shape":
        return ne.s5n_pseudo.eavail_ratio_weight(d["MCgen"], d["edges"], d["w_truth"], rat, 1.0)
    return s5e_deform.ratio_weight(d["MCgen"], d["edges"], d["w_truth"], rat, 1.0)


def full_experiment(bench, r: np.ndarray) -> dict:
    """The noise-free experiment with all of the simulation on both sides (pvl_lib.closure_inputs), unfolded."""
    d, world = bench.d, bench.world
    exp, x_true = pvl_lib.closure_inputs(d, r)
    arrays, _ = R.unfold_experiment(world, R.full_half(len(d["w_truth"]), d["w_truth"], d["w_reco"]), exp, list(M.KS))
    prior = pvl_lib.closure_inputs(d, np.ones(len(r)))[1]
    out = {"F_fold": arrays["F_fold"], "F_sub": arrays["F_sub"], "xtrue_flat": np.asarray(x_true).ravel(order="C"), "sums": np.array([len(exp["obs"])], float)}
    out |= {"X_true": world.functionals(out["xtrue_flat"]), "P": world.functionals(np.asarray(prior).ravel(order="C"))}
    if not all(np.isfinite(x).all() for x in out.values()) or not (out["X_true"] > 0).all():
        raise Stop("a value is not finite, or a true cell is not positive")
    return out


def half_experiment(bench, r: np.ndarray, seed: int) -> dict:
    return bench.experiment(r, seed) | {"P": bench.world.functionals(bench.truth(np.ones(len(r)), seed))}


def unfold(npz: Path, bkg: Path, folder: Path) -> dict:
    ratios = {t: ratio(t, folder) for t in TRUTHS}                               # every file is there before the first event is read
    bench, out = M.Bench(R.load_config(R.CONFIGS["v2"]), M.sample(npz, M.EVENTS["v2"]), M.background(bkg)), {}
    for t in TRUTHS:
        r = weights(bench.d, t, ratios[t])
        res = full_experiment(bench, r) if t == FULL else half_experiment(bench, r, SEED[t])
        out |= {f"{t}__{k}": v for k, v in res.items()}
    return out


def check135(npz: Path, bkg: Path) -> dict:
    """The five truths at 135 MeV against November's readouts: split in halves at 991000, for every number of iterations, and closure_nuwro with all of the simulation."""
    want = json.loads(M.pinned(*M.READOUT135).read_text())["ibu"]
    bench, apart = M.Bench(R.load_config(R.CONFIGS["replay135"]), M.sample(npz, M.EVENTS["135"]), M.background(bkg)), {}
    for t in TRUTHS:
        res = half_experiment(bench, weights(bench.d, t, ratio(t, None)), M.SEED135)
        for i, k in enumerate(M.KS):
            q, w = M.quantities(res["F_fold"][i], res["X_true"], res["P"]), want[f"K{k}/{t}/s{M.SEED135}"]
            if (q["rho"] is None) != (w["rho"] is None) or q["cells_in_rho"] != w["n_S"]:
                raise Stop(f"135 MeV, {t}, {k} iterations: the missing fraction isn't defined in the same way")
            apart[f"{t}, {k}"] = max(abs(a / b - 1) for a, b in [(q["rms_b"], w["rms_b"])] + ([] if q["rho"] is None else [(q["rho"], w["rho"])]))
    res = full_experiment(bench, weights(bench.d, FULL, ratio(FULL, None)))
    median = float(np.median(np.abs(res["F_fold"][M.KS.index(M.PRIMARY)] / res["X_true"] - 1)))
    apart["all of the simulation"] = abs(median / json.loads(M.pinned(*FULL135).read_text())["R2"]["nuwro"]["median_abs_residual_ibu"] - 1)
    return {"largest_relative_difference": max(apart.values()), "apart": apart, "tolerance": M.TOLERANCE135, "pass": max(apart.values()) <= M.TOLERANCE135}


# ---- OmniFold's files

def load_mine(path: Path, sha: str | None = None) -> dict:
    with np.load(path if sha is None else M.pinned(path, sha), allow_pickle=False) as z:
        meta, arrays = json.loads(str(z["meta"])), {k: z[k] for k in z.files if k != "meta"}
    if meta.get("what") != "unfold" or meta.get("code_sha256") != code() or meta.get("truths") != list(TRUTHS):
        raise Stop(f"{path}: not made by this program for these truths")
    return arrays


def truths(mine: dict, run_dir: Path, closure_dir: Path) -> dict:
    """Our simulated data against OmniFold's file for each truth: the true cross section and the sums. No unfolded value is read."""
    listed = {p: s for s, p in (x.split("  ", 1) for x in M.pinned(*SHAPES_LIST).read_text().splitlines())}
    out = {}
    for t in TRUTHS:
        path = G.CLOSURE_FILE[0] if t == FULL else f"out/shapes/{t}/{G.SHAPES[t][0]}_a1_s{SEED[t]}.npz"
        with np.load(M.pinned((closure_dir if t == FULL else run_dir) / path, listed[path]), allow_pickle=False) as z:
            true, meta = z["xtrue_flat"], json.loads(str(z["meta"]))
        said = (meta.get("closure"), meta.get("ratio_sha256")) if t == FULL else (meta.get("pseudo_seed"), meta.get("eavail_ratio_sha256"))
        if said != (True if t == FULL else SEED[t], RATIO[t][1]) or meta.get("input_npz_sha256") != M.EVENTS["v2"]:
            raise Stop(f"{path}: isn't OmniFold's file for this truth")
        info, sums = meta["experiment"], mine[f"{t}__sums"]
        theirs, ours = ([info["n_pseudo_rows"]], sums) if t == FULL else ([info[k] for k in SAME_AS.values()], sums[[M.SUMS.index(k) for k in SAME_AS]])
        out |= {f"{t}, truth": M.agree(mine[f"{t}__xtrue_flat"], true), f"{t}, data": M.agree(ours, np.array(theirs, float))}
    return out


# ---- the reading

def stands_out(grade: dict) -> bool:
    return grade["verdict"] == "exceeds"


def committed(path: Path, sha: str, bound: dict) -> dict:
    """{truth: {matrix: whether OmniFold's result exceeds the limits}} from the committed grades, made with the same covariance."""
    d = json.loads(M.pinned(path, sha).read_text())
    if d.get("read") != "shapes" or {x["name"]: x["sha256"] for x in d["inputs_sha256"]["covariance"]} != {k: bound[k] for k in ("without", "with", "shifts")}:
        raise Stop(f"{path}: not OmniFold's grades of these truths with this covariance")
    out = {x["name"]: {g["matrix"]: stands_out(g) for g in x["grades"] if "verdict" in g} for x in d["truths"]}
    if set(out) != set(TRUTHS) or any(set(v) != {"without", "with"} for v in out.values()):
        raise Stop(f"{path}: not one grade with each matrix for each of the five truths")
    return out


def readings(mine: dict, omnifold: dict, cov: dict, fd) -> dict:
    out, table = {}, {}
    for t in TRUTHS:
        a = {k: mine[f"{t}__{k}"] for k in ("F_fold", "F_sub", "X_true", "P")}
        rows = {f"IBU, {k}": M.quantities(a["F_fold"][i], a["X_true"], a["P"]) for i, k in enumerate(M.KS)}
        rows[f"IBU, {M.PRIMARY}, background subtracted"] = M.quantities(a["F_sub"][M.KS.index(M.PRIMARY)], a["X_true"], a["P"])
        for row in rows.values():
            row["grades"] = M.grades(fd, row["bias"], cov, t)
        table[t] = rows
        ibu = {g["matrix"]: stands_out(g) for g in rows[f"IBU, {M.PRIMARY}"]["grades"] if "verdict" in g}
        out[t] = {("with the scaling" if m == "with" else "without it"): {"IBU": ibu[m], "OmniFold": omnifold[t][m]} for m in ("with", "without")}
    lists = {word: {f"IBU {i}, OmniFold {o}": [t for t in TRUTHS if (out[t][word]["IBU"], out[t][word]["OmniFold"]) == (i, o)] for i in (True, False) for o in (True, False)}
             for word in ("with the scaling", "without it")}
    return {"stands_out": out, "truths_by_outcome": lists, "table": table}


def bound_line(path: Path) -> tuple[str, str]:
    lines = [x for x in path.read_text().splitlines() if x.startswith("IBU-TRUTHS139-MORE READ")]
    found = re.fullmatch(READ_LINE, lines[0]) if len(lines) == 1 else None
    if not found:
        raise Stop(f"{path}: not exactly one line of the right form that allows the reading")
    return found[1], found[2]


def read(a) -> dict:
    mine_sha, grades_sha = bound_line(a.bound)
    mine = load_mine(a.mine, mine_sha)
    if "not equal" in (same := truths(mine, a.run_dir, a.closure_dir)).values():
        raise Stop(f"not OmniFold's simulated data: {'; '.join(k for k, v in same.items() if v == 'not equal')}")
    line, sums, _ = G.permission("shapes")
    omnifold = committed(a.grades, grades_sha, sums)
    cov = G.covariance({k: (str(p), G.read_bound(p, k, sums[k])) for k, p in (("without", a.without), ("with", a.with_), ("shifts", a.shifts))})
    fd = G.load("fd_f0_regrade", M.ND / "fd_f0_regrade.py", G.FD_SHA)
    return {"same_simulated_data": same, "covariance_line": line, "unfold": mine_sha, "omnifold_grades": grades_sha} | readings(mine, omnifold, cov, fd)


NEED = {"check135": ("npz", "bkg", "out"), "unfold": ("npz", "bkg", "ratio_dir", "out"), "truths": ("mine", "run_dir", "closure_dir"),
        "read": ("mine", "run_dir", "closure_dir", "grades", "without", "with_", "shifts", "bound", "out")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=NEED)
    for name in sorted({n for names in NEED.values() for n in names}):
        ap.add_argument("--" + name.strip("_").replace("_", "-"), dest=name, type=Path)
    a = ap.parse_args(argv)
    if missing := [n for n in NEED[a.what] if getattr(a, n) is None]:
        ap.error(f"{a.what} needs --{missing[0].strip('_').replace('_', '-')}")
    try:
        if a.out is not None and a.out.exists():
            raise Stop(f"{a.out} exists; a run is never repeated over its own output")
        head = {"schema": "ibu-truths-139-more/1", "what": a.what, "code_sha256": code()}
        if a.what == "unfold":
            M.write_npz(a.out, unfold(a.npz, a.bkg, a.ratio_dir), head | {"events": M.EVENTS["v2"], "background": M.BKG, "truths": TRUTHS, "splits": SEED, "ratios": RATIO, "iterations": M.KS})
            ok, said = True, f"{len(TRUTHS)} truths"                              # no result on the screen
        elif a.what == "check135":
            res = check135(a.npz, a.bkg)
            M.write_json(a.out, head | res)
            ok, said = res["pass"], f"largest relative difference from November {res['largest_relative_difference']:.1e}"
        elif a.what == "truths":
            same = truths(load_mine(a.mine), a.run_dir, a.closure_dir)
            ok, said = "not equal" not in same.values(), "; ".join(f"{k}: {v}" for k, v in same.items())
        else:
            M.write_json(a.out, head | read(a))
            ok, said = True, f"written to {a.out}"
    except (Stop, R.GateFailure, G.Refusal, SystemExit, OSError, KeyError, ValueError, TypeError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"{a.what}: {'PASS' if ok else 'STOP'}, {said}")
    return 0 if ok else 3


if __name__ == "__main__":
    M.noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
