#!/usr/bin/env python3
"""Seven known truths in the 205 muon bins: binned IBU in five observables beside OmniFold. Section 4 of the rules (Task L). SIMULATION ONLY.

    python3 -B ibu_5d/ibu5_truths.py unfold --npz EVENTS --bkg BKG --ratio-dir DIR --bound BOUND.md --choice CHOICE.json --out NEW.npz
    python3 -B ibu_5d/ibu5_truths.py read   --mine NEW.npz --half-dir DIR --tilt FILE --closure-dir DIR --bound BOUND.md --choice CHOICE.json --out NEW.json

unfold  IBU in the chosen grid, on simulated data without fluctuations: Tune v1, GENIE, GENIE with MEC, NuWro, GiBUU and the q3 tilt with one half of the simulation as data and
        the other for the unfolding, at the first split of OmniFold's runs; closure_nuwro with all of the simulation on both sides and no background. It opens no file of OmniFold's.
read    first compares the true cross sections and the sums of the data with those in OmniFold's seven files; only if all agree it takes OmniFold's results. For each truth,
        in each of the 205 bins and for their total: ln(OmniFold / IBU), ln(OmniFold / truth), ln(IBU / truth); and the range of ln(OmniFold / IBU) over the seven.
        That range later stands beside the difference on data. It is no test and has no probability.

Both need the director's line. It names these rules, this program, the event file, the choice of the grid and the tilt's file; the sums of the other six are in the repository.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "ibu_truths139")]
import ibu5_grid as M  # noqa: E402
import more_truths139 as F  # noqa: E402

T, G, R, Stop, ibu1 = M.T, M.T.G, M.T.R, M.T.Stop, M.ibu1
LINE = r"IBU-5D TRUTHS [0-9]{4}-[0-9]{2}-[0-9]{2} rules (\w{64}) program (\w{64}) events (\w{64}) choice (\w{64}) tilt (\w{64})"
GRID_PROGRAM = "d373e2e8db839d7cb7d8bdfcf9ee52cdc1cd827f44b55c3d3095831944205abb"
CODE = {"nd-unfolding/ibu_5d/ibu5_grid.py": GRID_PROGRAM, "nd-unfolding/ibu_truths139/more_truths139.py": "747079ed969b413c215149cfb775a83c22174a7005018f1340569e88257c0ab4"}
HALVES = dict(T.FIRST)                                                                  # the five generators and the tilt, at their first split
NAMES = (*HALVES, F.FULL)


def code() -> dict:
    for rel, sha in CODE.items():
        T.pinned(T.REPO / rel, sha)
    return M.code() | F.code() | {str(Path(__file__).resolve().relative_to(T.REPO)): T.file_sha(Path(__file__).resolve())}


def allowed(line: Path, choice: Path) -> tuple[str, str]:
    """(the chosen grid, the sha256 of the tilt's file), if the director's line is there for exactly these files."""
    found = [m.groups() for m in (re.fullmatch(LINE, x) for x in line.read_text().splitlines()) if m]
    if len(found) != 1 or found[0][:3] != (M.RULES, T.file_sha(Path(__file__).resolve()), T.EVENTS["v2"]):
        raise Stop(f"{line}: not exactly one line of the director's for these rules, this program and this event file")
    rec = json.loads(T.pinned(choice, found[0][3]).read_text())
    if (rec.get("schema"), rec.get("rules"), (rec.get("code_sha256") or {}).get("nd-unfolding/ibu_5d/ibu5_grid.py")) != ("ibu5-grid-choose/1", M.RULES, GRID_PROGRAM):
        raise Stop(f"{choice}: not a choice of the grid program under these rules")
    if rec["chosen"] not in M.GRIDS:
        raise Stop("no grid was chosen, so there is nothing to compare")
    return rec["chosen"], found[0][4]


# ---- IBU

class Bench(M.Bench):
    def __init__(self, d: dict, b: dict, cells: np.ndarray, chosen: str):
        super().__init__(d, b, cells)
        self.bins, self.grid = cells.size, self.grids[chosen]

    def unfolded(self, half, exp: dict, x_true: np.ndarray, sums: list) -> dict:
        w = self.world
        s, x_true = M.Sums(w, half), np.asarray(x_true).ravel(order="C")
        y, template = ibu1.n_variants(w, exp)["fold"]
        out = {"ibu": M.unfold(w, s, self.grid, self.grid, y, template)[:self.bins], "truth": w.functionals(x_true)[:self.bins], "xtrue_flat": x_true, "sums": np.array(sums, float),
               "closes": np.array(self.closes(s)), "empty": np.array(int(np.sum(np.bincount(self.grid[0], weights=s.u_fine, minlength=self.grid[1]) <= 0)))}
        if not all(np.isfinite(x).all() for x in out.values()) or not (out["truth"] > 0).all() or not (out["ibu"] > 0).all():
            raise Stop("a value is not finite, or a bin is not positive")
        if not out["closes"] <= M.CLOSES:
            raise Stop("CONTROL FAILED: the simulation doesn't give itself back")
        return out

    def half(self, r: np.ndarray, seed: int) -> dict:
        exp, x_true, info = self.build(r, seed, True, "half")
        return self.unfolded(ibu1.half_from_experiment(self.world, exp, self.is_b(seed)), exp, x_true, [info[k] for k in T.SUMS])

    def full(self, r: np.ndarray) -> dict:
        exp, x_true = F.pvl_lib.closure_inputs(self.d, r)
        return self.unfolded(R.full_half(len(self.d["w_truth"]), self.d["w_truth"], self.d["w_reco"]), exp, x_true, [len(exp["obs"])])


def unfold(a, chosen: str) -> dict:
    ratio = F.ratio(F.FULL, a.ratio_dir)                                                 # every file is there before the first event is read
    given = {n: T.hypothesis(T.PRIOR if n == T.TILT else n) for n in HALVES}
    bench, out = Bench(T.sample(a.npz, T.EVENTS["v2"]), T.background(a.bkg), M.our_result()["cells"], chosen), {}
    for n in NAMES:
        res = bench.full(F.weights(bench.d, n, ratio)) if n == F.FULL else bench.half(T.weights(bench.d, given[n], n == T.TILT), HALVES[n])
        out |= {f"{n}__{k}": v for k, v in res.items()}
    return out


# ---- beside OmniFold

def omnifold(name: str, a, tilt_sha: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """OmniFold's result and truth on the fine grid, and the sums of its data."""
    if name != F.FULL:
        return T.omnifold(name, HALVES[name], a.half_dir, (a.tilt, tilt_sha))
    path, sha = G.CLOSURE_FILE
    got, true, _, meta = G.rn.read_product(a.closure_dir, path, sha)
    if (meta.get("closure"), meta.get("ratio_sha256"), meta.get("iters"), meta.get("input_npz_sha256")) != (True, G.CLOSURE_RATIO[1], T.PRIMARY, T.EVENTS["v2"]):
        raise Stop(f"{path}: isn't OmniFold's file for this truth")
    return np.asarray(got), np.asarray(true), np.array([meta["experiment"]["n_pseudo_rows"]], float)


def table(ibu: dict, theirs: dict, truth: dict) -> dict:
    """{truth's name: ln ratios per bin and for the total}, and the range of ln(OmniFold / IBU) over all of them."""
    both = lambda x: np.append(x, x.sum())  # noqa: E731
    rows = {n: {"omnifold_over_ibu": np.log(both(theirs[n]) / both(ibu[n])), "omnifold_over_truth": np.log(both(theirs[n]) / both(truth[n])),
                "ibu_over_truth": np.log(both(ibu[n]) / both(truth[n]))} for n in ibu}
    every = np.array([r["omnifold_over_ibu"] for r in rows.values()])
    if not all(np.isfinite(v).all() for r in rows.values() for v in r.values()):
        raise Stop("a logarithm is not finite")
    split = lambda v: {"bins": v[:-1].tolist(), "total": float(v[-1])}  # noqa: E731
    size = lambda v: {"total": float(v[-1]), "rms_over_bins": float(np.sqrt(np.mean(v[:-1] ** 2))), "largest": float(np.max(np.abs(v[:-1])))}  # noqa: E731
    return {"truths": {n: {k: split(v) for k, v in r.items()} for n, r in rows.items()}, "sizes": {n: {k: size(v) for k, v in r.items()} for n, r in rows.items()},
            "range": {"lowest": split(every.min(0)), "highest": split(every.max(0))}}


def inside(delta: np.ndarray, total: float, rec: dict) -> dict:
    """How many of the differences ln(our result / IBU) on data lie within the range of the known truths, limits included. It is no test."""
    low, high = rec["range"]["lowest"], rec["range"]["highest"]
    ok = (np.asarray(low["bins"]) <= delta) & (delta <= np.asarray(high["bins"]))
    return {"bins": int(ok.sum()), "of": int(ok.size), "total": bool(low["total"] <= total <= high["total"])}


def read(a, chosen: str, tilt_sha: str) -> dict:
    with np.load(a.mine, allow_pickle=False) as z:
        meta, mine = json.loads(str(z["meta"])), {k: z[k] for k in z.files if k != "meta"}
    if (meta.get("schema"), meta.get("rules"), meta.get("code_sha256"), meta.get("grid"), meta.get("choice")) != ("ibu5-truths/1", M.RULES, code(), chosen, T.file_sha(a.choice)):
        raise Stop(f"{a.mine}: not made by this program in the chosen grid")
    files = {n: omnifold(n, a, tilt_sha) for n in NAMES}
    same = {}
    for n, (_, true, sums) in files.items():
        same |= {f"{n}, truth": T.agree(mine[f"{n}__xtrue_flat"], np.asarray(true, float).ravel()), f"{n}, data": T.agree(mine[f"{n}__sums"], sums)}
    if bad := [k for k, v in same.items() if v == "not equal"]:
        raise Stop(f"CONTROL FAILED: not OmniFold's simulated data: {'; '.join(bad)}")
    fine = R.Lib(R.load_config(R.CONFIGS["v2"])).s1.FINE
    U = M.bin_sums([fine[k] for k in ("pt", "pz", "eavail", "q3", "W")], M.our_result()["cells"])
    return {"same_simulated_data": same, "true_bins_without_simulated_events": {n: int(mine[f"{n}__empty"]) for n in NAMES}} | table(
        {n: mine[f"{n}__ibu"] for n in NAMES}, {n: U @ np.asarray(files[n][0], float).ravel() for n in NAMES}, {n: mine[f"{n}__truth"] for n in NAMES})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("unfold", "read"))
    for name in ("--npz", "--bkg", "--ratio-dir", "--bound", "--choice", "--mine", "--half-dir", "--tilt", "--closure-dir", "--out"):
        ap.add_argument(name, type=Path)
    a = ap.parse_args(argv)
    need = {"unfold": ("npz", "bkg", "ratio_dir"), "read": ("mine", "half_dir", "tilt", "closure_dir")}[a.what]
    if missing := [n for n in (*need, "bound", "choice", "out") if getattr(a, n) is None]:
        ap.error(f"{a.what} needs --{missing[0].replace('_', '-')}")
    try:
        if a.out.exists():
            raise Stop(f"{a.out} exists; a run is never repeated over its own output")
        chosen, tilt_sha = allowed(a.bound, a.choice)
        head = {"schema": f"ibu5-truths{'-read' if a.what == 'read' else ''}/1", "rules": M.RULES, "code_sha256": code(), "grid": chosen, "choice": T.file_sha(a.choice)}
        if a.what == "unfold":
            T.write_npz(a.out, unfold(a, chosen), head | {"events": T.EVENTS["v2"], "background": T.BKG, "splits": HALVES})
        else:
            T.write_json(a.out, head | {"mine": T.file_sha(a.mine), "tilt": tilt_sha} | read(a, chosen, tilt_sha))
    except (Stop, R.GateFailure, G.Refusal, SystemExit, OSError, KeyError, ValueError, TypeError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"{a.what}: PASS, {len(NAMES)} truths; {a.out.name} {T.file_sha(a.out)}")
    return 0


if __name__ == "__main__":
    T.noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
