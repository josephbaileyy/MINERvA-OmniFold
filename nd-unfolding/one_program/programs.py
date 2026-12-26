#!/usr/bin/env python3
"""Runs the three unfolding programs on the simulated files, one output per run; a run that is there is kept.

D  2d-unfolding/re2/re2_driver.py                      October's 2D driver
G  nd-unfolding/unfold_nd_omnifold_unbinned.py         the general program, no extra variable
F  nd-unfolding/s5c_unfold.py, s5p_numerics.unfold_one  version 2's 5D program: five-variable files, two variables
D and G run as they are, on ROOT files of the same events. Each output is one JSON file with the cross section in the
14 x 16 bins."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PT_EDGES = [0, 0.07, 0.15, 0.25, 0.33, 0.40, 0.47, 0.55, 0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50]
PZ_EDGES = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def thread_env(n: str) -> dict:
    """D and G leave LightGBM's thread number open: it then takes every physical core, unless LOKY_MAX_CPU_COUNT says less.
    Passive waiting keeps the threads from blocking each other on a busy computer."""
    return {"OMP_NUM_THREADS": n, "LOKY_MAX_CPU_COUNT": n, "OMP_WAIT_POLICY": "passive", "KMP_BLOCKTIME": "0",
            "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}


def sim_problem(sim: Path, settings: Path) -> str | None:
    """Why these simulated files may not be used, or None."""
    info = json.loads((sim / "sim.json").read_text())
    if info["settings_sha256"] != sha256(settings):
        return "the simulated files were made with other settings"
    for n, s in info["sha256"].items():
        if sha256(sim / n) != s:
            return f"{n} has changed"
    return None


def command(run: dict, st: dict, repo: Path, sim: Path, out: Path) -> list[str]:
    """The command of a D or G run."""
    u, v = st["unfold"], st["sim"]["weight_variation"]
    vary = run.get("vary")
    omni = sim / ("momentum.root" if vary == "momentum" else "cv.root")
    cmd = [str(repo / st["code"][run["prog"]]["path"]), "--omnifile", str(omni), "--mcfile", str(sim / "flux.root"),
           "--iters", str(u["iters"]), "--use-weights", "--estimator", "lgbm", "--seed", str(run["seed"]),
           "--bkg-mode", "negweight-refined", "--out", str(out)]
    if run["prog"] == "D":
        n, leaves = run["refine"]
        cmd += ["--branch-select", "all", "--refine-n-estimators", str(n), "--refine-num-leaves", str(leaves)]
        if "boot" in run:
            cmd += ["--bootstrap-seed", str(run["boot"]), "--bootstrap-streams", "three"]
    elif run["prog"] == "G":
        if "boot" in run or "refine" in run:
            raise ValueError("the general program has no third stream and no refinement size")
        cmd += ["--axes", ""]
    else:
        raise ValueError(run["prog"])
    if vary == "weight":
        cmd += ["--universe", f"{v['band']}:{v['idx']}"]
    return cmd


def read_root(path: Path, prog: str) -> list[float]:
    import ROOT
    f = ROOT.TFile.Open(str(path), "READ")
    h = f.Get({"D": "hXSec2D", "G": "hXSecND"}[prog])
    if not h or (h.GetNbinsX(), h.GetNbinsY()) != (14, 16):
        raise RuntimeError(f"{path}: no 14 x 16 cross section")
    for axis, edges in ((h.GetXaxis(), PT_EDGES), (h.GetYaxis(), PZ_EDGES)):
        if [axis.GetBinLowEdge(i + 1) for i in range(len(edges))] != [float(e) for e in edges]:
            raise RuntimeError(f"{path}: other bin edges")
    x = [h.GetBinContent(i + 1, j + 1) for i in range(14) for j in range(16)]
    f.Close()
    return x


def experiment(run: dict, st: dict, repo: Path, sim: Path, variables) -> dict:
    """The 5D program's experiment for one run: stored files, then a variation, a shift of the coordinates,
    the variables, and last a replica."""
    import numpy as np
    for p in (str(repo / "2d-unfolding"), str(repo / "nd-unfolding")):
        if p not in sys.path:
            sys.path.insert(0, p)
    import s5c_unfold
    import s5e_candidate
    import s5n_pseudo
    import s5p_numerics
    import s5p_universe
    if "R" != getattr(s5n_pseudo, "one_program_candidate", None):
        s5e_candidate.install("R")
        s5n_pseudo.one_program_candidate = "R"
    stem, v = ("momentum" if run.get("vary") == "momentum" else "cv"), st["sim"]["weight_variation"]
    inputs = s5c_unfold.load_inputs(sim / f"{stem}-events.npz")
    with np.load(sim / f"{stem}-background.npz") as z:
        bkg = {k: z[k] for k in z.files}
    if run.get("vary") == "weight":
        with np.load(sim / "weight.npz") as z:
            inputs, bkg, _ = s5p_universe.universe_inputs(inputs, bkg, None, {k: z[k] for k in z.files}, v["band"],
                                                          str(v["idx"]), None)
    if "shift" in run:                                    # version 2's replicas: less than half a single-precision step
        cells = s5p_numerics.cell_membership(inputs, bkg["bkg_reco"])
        inputs, bkg = s5p_numerics.jittered(inputs, bkg, run["shift"])
        if any((v != cells[k]).any() for k, v in s5p_numerics.cell_membership(inputs, bkg["bkg_reco"]).items()):
            raise RuntimeError("the shift moved an event to another bin")
    if variables is not None:
        names = s5c_unfold.file_variables(sim / f"{stem}-events.npz")
        inputs, bkg = s5c_unfold.select_variables(inputs, bkg, variables, names)
    exp = s5n_pseudo.build_data(inputs, bkg)
    return s5n_pseudo.bootstrap_replica(exp, run["boot"]) if "boot" in run else exp


def precision(run: dict):
    import numpy as np
    return np.float64 if "shift" in run else np.float32          # as s5p_numerics.main


def five_d(run: dict, st: dict, repo: Path, sim: Path) -> tuple[list[float], dict]:
    exp = experiment(run, st, repo, sim, tuple(st["unfold"]["variables"]))
    import s5c_unfold
    import s5p_numerics
    with s5c_unfold.completeness_forwarding():
        xs, ev = s5p_numerics.unfold_one(exp, precision(run), run["seed"], st["unfold"]["threads"], st["unfold"]["iters"])
    if xs.shape != (14, 16):
        raise RuntimeError(f"5D program gave shape {xs.shape}")
    ev["rows"] = {"observed": int(exp["obs"].shape[0]), "template": int(exp["tmpl"].shape[0]),
                  "simulated": int(exp["MCgen"].shape[0])}
    return [float(v) for v in xs.ravel(order="C")], ev


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--settings", type=Path, default=HERE / "settings.json")
    ap.add_argument("--sim", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", default=None, help="comma list of run names; default: all, in the order of the settings")
    ap.add_argument("--stop-after", type=float, default=None, help="start no new run after this many seconds")
    a = ap.parse_args(argv)
    st = json.loads(a.settings.read_text())
    repo = HERE.parents[1]
    for k, c in st["code"].items():
        if sha256(repo / c["path"]) != c["sha256"]:
            print(f"STOP: {c['path']} is not the declared version", file=sys.stderr)
            return 4
    why = sim_problem(a.sim, a.settings)
    if why:
        print(f"STOP: {why}", file=sys.stderr)
        return 4
    a.out.mkdir(parents=True, exist_ok=True)
    names = list(st["runs"]) if a.only is None else a.only.split(",")
    n_thr = str(st["unfold"]["threads"])
    os.environ.update(thread_env(n_thr))                  # before F loads numpy
    env = dict(os.environ)
    t_start, left = time.time(), 0
    for name in names:
        run, target = st["runs"][name], a.out / f"{name}.json"
        if target.exists():
            continue
        if a.stop_after is not None and time.time() - t_start > a.stop_after:
            left += 1
            continue
        t0 = time.time()
        if run["prog"] == "F":
            x, ev = five_d(run, st, repo, a.sim)
        else:
            root = a.out / f"{name}.partial.root"
            with open(a.out / f"{name}.log", "w") as log:
                rc = subprocess.run([sys.executable, *command(run, st, repo, a.sim, root)], env=env, stdout=log,
                                    stderr=subprocess.STDOUT).returncode
            if rc != 0:
                print(f"STOP: {name} ended with {rc}; see its log", file=sys.stderr)
                return 5
            x, ev = read_root(root, run["prog"]), {}
            root.rename(a.out / f"{name}.root")
        rec = {"schema": "one-program-run/1", "name": name, "run": run, "xsec": x, "evidence": ev,
               "settings_sha256": sha256(a.settings), "seconds": round(time.time() - t0, 1)}
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, default=str) + "\n")
        tmp.rename(target)
        print(f"{name} done, {rec['seconds']} s", flush=True)
    print(f"{left} runs left" if left else "all runs there")
    return 0


if __name__ == "__main__":
    sys.exit(main())
