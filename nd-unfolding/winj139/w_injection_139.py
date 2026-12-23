#!/usr/bin/env python3
"""Does the version 2 unfolding recover a smooth bump in W at the Delta peak? (docs/orchestration/state/v2-20261130/w-injection-139-20261223/DECLARATION.md)

    python3 -B winj139/w_injection_139.py --npz135 of_inputs_5d.npz --npz139 of_inputs_5d_v2.npz --out NEW_DIR

First the control at 135 MeV: four numbers without training, then one unfolding that must repeat the ratio of the old job (59719296) within 0.010. If anything
fails, the program stops; until then it has read the 139.57 MeV file only for its sha256. Then five unfoldings at 139.57 MeV, one per seed. The rule is for seed 42
only. Every ratio and the control's difference are printed, whatever they are.

Pseudo-data: the simulated signal with a reconstructed event, weight w_reco x f, f = 1 + 0.3 exp(-((W_true - 1.23)/0.15)^2). Reference: w_truth x f. Nominal: w_truth.
No background, no completeness correction.

The old driver compared cross sections. The W spectrum here is a sum of weights over the same five-dimensional bins: the bin widths, the flux (one number for all p_T
bins) and the other constants cancel in every ratio that is used. If they didn't, the control's injected feature would differ in its six digits.

The old job gave its three fits the seeds s, s + 1 and s + 2. It had 52 CPUs; its number of threads isn't recorded. ``omnifold_loop`` gives all three the
same seed, so ``three_seeds`` sets them.

Other jobs watch the access times of the event files, so they are opened with O_NOATIME (joint139/noatime139.py). If that fails, the program stops.

SIMULATION ONLY: six arrays are opened, by name. MEASURES: a property of the method. CANNOT AUTHORIZE: a job, or a sentence of the note.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import sys
import time
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (ND / "joint139", ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import noatime139  # noqa: E402
import omnifold_nn_core as core  # noqa: E402

SCORE = REPO / "2d-unfolding/uq/bottom_line_test.py"
CODE = (Path(__file__).resolve(), Path(core.__file__).resolve(), Path(noatime139.__file__).resolve(), SCORE)
DECLARATION = "b83a50beefa678d1f57ad8d936ecdd1c8a33e869e5a7c2120c850d635d26dc49"
SHA = {"135": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f", "139.57": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"}
ARRAYS = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_reco", "w_truth")
EDGES = ([0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5],                                      # p_T
         [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0],                                # p_parallel
         [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0], [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0], [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0])   # E_avail, q3, W
NO_VALUE = -9999.0
AMPLITUDE, CENTER, WIDTH = 0.3, 1.23, 0.15
ITERATIONS, THREADS, SEEDS = 5, 52, (42, 52, 62, 72, 82)
SETTINGS = {"n_estimators": 100, "num_leaves": 8, "learning_rate": 0.1}
CONTROL = {"rows": 32_846_302, "pseudo_data_rows": 20_402_537, "mean_factor": 1.0529, "feature": 0.231024, "feature_bins": [1], "ratio": 0.1799, "within": 0.010}
MEAN_FACTOR_MIN, LIMIT = 1.01, 0.20


class Stop(Exception):
    pass


def file_sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 24):
            h.update(block)
    return h.hexdigest()


def score():
    """bottom_line_ratio, unchanged. Its file imports ROOT at the top, which the function doesn't use, so ROOT is replaced while the file is read."""
    before = sys.modules.get("ROOT")
    sys.modules["ROOT"] = types.SimpleNamespace(gROOT=types.SimpleNamespace(SetBatch=lambda *_: None), TH1=types.SimpleNamespace(AddDirectory=lambda *_: None))
    try:
        spec = importlib.util.spec_from_file_location("bottom_line_test", SCORE)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        if before is None:
            del sys.modules["ROOT"]
        else:
            sys.modules["ROOT"] = before
    return m.bottom_line_ratio


@contextlib.contextmanager
def three_seeds():
    """omnifold_loop's three fits (step 1, step 2, regression) get the seeds s, s + 1 and s + 2 and the declared number of threads."""
    real = core.make_estimators

    def make(kind, nvars, seed=None):
        fits = real(kind, nvars, seed=seed)
        for k, fit in enumerate(fits):
            fit.set_params(random_state=seed + k, n_jobs=THREADS)
            want, got = SETTINGS | {"random_state": seed + k, "n_jobs": THREADS}, fit.get_params()
            if len(fits) != 3 or {n: got.get(n) for n in want} != want:
                raise Stop("the fits don't have the declared settings")
        return fits

    core.make_estimators = make
    try:
        yield
    finally:
        core.make_estimators = real


class Sample:
    """The simulated events of one file, without the rows that have no true q3 or W."""

    def __init__(self, path):
        with np.load(path, allow_pickle=False) as z:
            a = {k: z[k] for k in ARRAYS}
        gone = np.any(a["MCgen"][:, 3:5] == NO_VALUE, axis=1)                  # before the fit: LightGBM takes its bin edges from a sample of row numbers
        self.dropped = int(gone.sum())
        self.gen, self.reco, self.pass_reco, self.pass_truth, self.w_reco, self.w_truth = (a.pop(k)[~gone] for k in ARRAYS)
        self.pass_reco, self.pass_truth = self.pass_reco.astype(bool), self.pass_truth.astype(bool)
        self.w_reco, self.w_truth = self.w_reco.astype(float), self.w_truth.astype(float)
        self.f = 1.0 + AMPLITUDE * np.exp(-((self.gen[:, 4].astype(float) - CENTER) / WIDTH) ** 2)
        self.pseudo = self.pass_reco & self.pass_truth
        cell, inside = np.zeros(len(self.gen), int), self.pass_truth.copy()
        for k, e in enumerate(EDGES):                                          # as numpy.histogramdd: the last bin holds its upper edge
            x = self.gen[:, k].astype(float)
            i = np.searchsorted(e, x, side="right") - 1
            i[x == e[-1]] = len(e) - 2
            inside &= (i >= 0) & (i < len(e) - 1)
            if k in (2, 4):
                cell = cell * (len(e) - 1) + i
        self.inside, self.cell = inside, cell[inside]

    def spectrum(self, w) -> np.ndarray:
        """The sum of ``w`` in the 7 x 6 cells of E_avail and W, over the events inside the five-dimensional bins."""
        return np.bincount(self.cell, weights=w[self.inside], minlength=42).reshape(7, 6)

    def untrained(self) -> dict:
        nominal, reference = self.spectrum(self.w_truth).sum(0), self.spectrum(self.w_truth * self.f).sum(0)
        r = score()(reference, reference, nominal, LIMIT)
        return {"rows": len(self.gen), "rows_with_truth": int(self.pass_truth.sum()), "rows_dropped": self.dropped, "pseudo_data_rows": int(self.pseudo.sum()),
                "mean_factor": float(self.f[self.pass_truth].mean()), "feature": r["injected"], "feature_bins": np.flatnonzero(r["feature_mask"]).tolist(),
                "injected_minus_1_W": (reference / nominal - 1).tolist()}

    def unfold(self, seed: int) -> dict:
        t = time.time()
        with three_seeds():
            _, push = core.omnifold_loop(self.gen, self.reco, self.reco[self.pseudo], self.pass_reco, self.pass_truth, np.ones(int(self.pseudo.sum()), bool), ITERATIONS, "lgbm",
                                         MCgen_weights=self.w_truth, MCreco_weights=self.w_reco, measured_weights=(self.w_reco * self.f)[self.pseudo], seed=seed, verbose=False)
        if push.shape != (int(self.pass_truth.sum()),) or not np.all(np.isfinite(push)):
            raise Stop(f"seed {seed}: the unfolding gave a number that is not finite, or not one per event")
        w = np.zeros(len(self.gen))
        w[self.pass_truth] = push * self.w_truth[self.pass_truth]
        unfolded, reference, nominal = self.spectrum(w), self.spectrum(self.w_truth * self.f), self.spectrum(self.w_truth)
        r = score()(unfolded.sum(0), reference.sum(0), nominal.sum(0), LIMIT)
        cells = np.divide(unfolded, reference, out=np.full((7, 6), np.nan), where=reference > 0)
        return {"seed": seed, "ratio": r["ratio"], "injected": r["injected"], "residual": r["residual"], "feature_bins": np.flatnonzero(r["feature_mask"]).tolist(),
                "unfolded_over_reference_W": (unfolded.sum(0) / reference.sum(0)).tolist(),
                "unfolded_over_reference_eavail_W": [[float(v) if np.isfinite(v) else None for v in row] for row in cells], "seconds": round(time.time() - t)}


def untrained_wrong(u: dict) -> list:
    """The control's numbers without training that aren't the old job's."""
    got = {k: u[k] for k in ("rows", "pseudo_data_rows", "feature_bins")} | {"mean_factor": round(u["mean_factor"], 4), "feature": round(u["feature"], 6)}
    return [f"{k}: {v}, not {CONTROL[k]}" for k, v in got.items() if v != CONTROL[k]] + ([] if u["rows_with_truth"] == u["rows"] else ["rows without a true event"])


def write(path: Path, res: dict) -> None:
    with open(path, "x") as f:
        f.write(json.dumps(res, indent=1, allow_nan=False) + "\n")


def run(npz135: Path, npz139: Path, out: Path) -> int:
    import lightgbm
    if len(os.sched_getaffinity(0)) < THREADS:
        raise Stop(f"{len(os.sched_getaffinity(0))} CPUs, fewer than the {THREADS} threads")
    for mass, path in (("135", npz135), ("139.57", npz139)):
        if (got := file_sha(path)) != SHA[mass]:
            raise Stop(f"{path}: sha256 {got}, not the {mass} MeV file's")
    out.mkdir()                                                                # new, so nothing is overwritten and no fit is repeated
    head = {"schema": "w-injection-139/1", "status": "PRELIMINARY", "declaration_sha256": DECLARATION, "events_sha256": SHA, "code_sha256": {str(p.relative_to(REPO)): file_sha(p) for p in CODE},
            "versions": {"python": sys.version.split()[0], "numpy": np.__version__, "lightgbm": lightgbm.__version__}, "threads": THREADS}

    s = Sample(npz135)
    c = {"expected": CONTROL, "untrained": s.untrained()}
    wrong = untrained_wrong(c["untrained"])
    if not wrong:
        c["fit"] = s.unfold(SEEDS[0])
        c["difference"] = c["fit"]["ratio"] - CONTROL["ratio"]
        print(f"control at 135 MeV: ratio {c['fit']['ratio']:.4f}, difference {c['difference']:+.4f} from {CONTROL['ratio']}, limit {CONTROL['within']}", flush=True)
        if not abs(c["difference"]) <= CONTROL["within"]:
            wrong = [f"the ratio differs by {c['difference']:+.4f}"]
    write(out / "control_135.json", head | c | {"wrong": wrong, "pass": not wrong})
    if wrong:
        raise Stop(f"the control failed, so nothing runs at 139.57 MeV; to the director: {'; '.join(wrong)}")
    del s

    s = Sample(npz139)
    u, fits = s.untrained(), []
    print(f"139.57 MeV: {u['rows']} rows, mean factor {u['mean_factor']:.4f}, injected feature {u['feature']:.6f} in W bins {u['feature_bins']}", flush=True)
    if not u["mean_factor"] >= MEAN_FACTOR_MIN:
        write(out / "result_139.json", head | {"untrained": u, "outcome": "invalid: nothing was injected"})
        raise Stop("the injection is not real, so the test is invalid")
    for seed in SEEDS:
        fits.append(s.unfold(seed))
        write(out / f"fit_139_s{seed}.json", head | fits[-1])
        print(f"seed {seed}: ratio {fits[-1]['ratio']:.4f}", flush=True)
    ratios = [f["ratio"] for f in fits]
    outcome = "meets its criterion" if ratios[0] < LIMIT else "misses its criterion"
    write(out / "result_139.json", head | {"untrained": u, "fits": fits, "rule": f"the ratio of seed {SEEDS[0]} is below {LIMIT}", "outcome": outcome, "smallest_ratio": min(ratios), "largest_ratio": max(ratios)})
    print(f"W {outcome}: residual {ratios[0]:.4f} of the injected feature, limit {LIMIT}; {min(ratios):.4f} to {max(ratios):.4f} for five seeds")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("--npz135", "--npz139", "--out"):
        ap.add_argument(name, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        return run(a.npz135, a.npz139, a.out)
    except (Stop, OSError, KeyError, ValueError, ImportError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
