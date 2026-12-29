#!/usr/bin/env python3
"""The new arm on made-up events where the answer is known, with the real trees (RULES.md, section 5).

    python3 -B missed_event_2/mt2_selftest.py [--events N] [--threads T] [--without-sklearn]

It makes its own events and opens no file of the analysis. The dry job runs it on its node before any real unfolding.

THE EVENTS. Two of the five observables matter, E_avail and pT. Below 1 GeV of E_avail 90% of the events are detected, above
it 5%. The true weight has fine structure where nearly everything is detected, and a sharp step (1 to 2) at 1.5 GeV, where
little is. The detected events that decide a fit without weights lie in the structure, the missed ones at the step.

THE CHECKS, each printed as one line with pass or fail:
  step        where few events are detected (above 1 GeV), OW's missed events lie closer to their true weights than OD's: the
              rms of w_pull - r after the last iteration is at least 10% smaller. Below 1 GeV OW may be worse, because it spends
              the regressor's trees elsewhere; both numbers are printed
  constant    with one true weight for all, OD and OW are both exact: every missed event within 1e-6 of it
  unit        OW with every weight in the regressor's fit set to 1 is OD, bit for bit: unfolded result and every iteration's sums
  odds        two truths on the same events give the same odds, bit for bit
  near-one    sum of w_truth x odds of the detected events over the missed events' w_truth is within 10% of 1, below and above
              1 GeV: the classifier knows who is missed
  zero        events with true weight 0 end with w_pull = 0 where detected, in OD and OW
Exit: 0 if all pass, 1 if not.

--without-sklearn puts two thin classes around LightGBM's own train() where scikit-learn is missing. For tests only: a job
never passes it.

MEASURES: the new arm on made-up events. CANNOT AUTHORIZE: anything about the analysis.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent, HERE.parent / "tier3", HERE.parent / "missed_event", HERE.parent / "pv-ladder",
           HERE.parent / "prior_retention"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

MARGIN, EXACT, NEAR = 0.9, 1e-6, 0.10


def without_sklearn() -> None:
    """LightGBM's classes need scikit-learn. These two hand the same settings to ``lightgbm.train``."""
    import lightgbm as lgb

    class Trees:
        def __init__(self, **params):
            self.params = dict(params)

        def get_params(self, deep=True):
            return dict(self.params)

        def set_params(self, **params):
            self.params.update(params)
            return self

        def fit(self, X, y, sample_weight=None):
            p = {"seed" if k == "random_state" else k: v for k, v in self.params.items() if k != "n_estimators"}
            self.model = lgb.train({**p, "objective": self.objective}, lgb.Dataset(np.asarray(X), np.asarray(y, float), weight=sample_weight),
                                   self.params["n_estimators"])
            return self

    class Classifier(Trees):
        objective = "binary"

        def predict_proba(self, X):
            p = self.model.predict(np.asarray(X))
            return np.column_stack([1.0 - p, p])

    class Regressor(Trees):
        objective = "regression"

        def predict(self, X):
            return self.model.predict(np.asarray(X))

    lgb.LGBMClassifier, lgb.LGBMRegressor = Classifier, Regressor


def events(n: int) -> dict:
    """Made-up events on the analysis grid, as the unfold takes them (its measured side is set by ``with_truth``)."""
    import pvl_lib
    rng = np.random.default_rng(20261225)
    edges = [np.asarray(pvl_lib.FINE[a], float) for a in ("pt", "pz", "eavail", "q3", "W")]
    gen = np.column_stack([rng.uniform(0.1, 1.5, n), rng.uniform(2.0, 15.0, n), np.where(rng.random(n) < 0.75, rng.uniform(0, 1, n), rng.uniform(1, 2, n)),
                           rng.uniform(0.1, 1.2, n), rng.uniform(1.0, 2.0, n)]).astype(np.float32)
    detected = rng.random(n) < np.where(gen[:, 2] < 1.0, 0.90, 0.05)
    wt = rng.uniform(0.5, 1.5, n)
    ofin, _ = np.histogramdd(gen, bins=edges, weights=wt)
    return {"MCgen": gen, "MCreco": (gen * rng.normal(1.0, 0.03, gen.shape)).astype(np.float32), "pass_reco": detected,
            "pass_truth": np.ones(n, bool), "w_truth": wt, "w_reco": wt, "denom_nd": ofin * 1.4, "flux": np.full(14, 1e-4),
            "data_pot": 1e21, "n_nucleons": 1e30, "edges": edges}


def step(gen: np.ndarray) -> np.ndarray:
    pt, e = gen[:, 0].astype(float), gen[:, 2].astype(float)
    return np.where(e < 1.0, 1.0 + 0.5 * np.sin(25 * pt) * np.sin(25 * e), np.where(e < 1.5, 1.0, 2.0))


def with_truth(ev: dict, r: np.ndarray) -> dict:
    d = ev["pass_reco"]
    return {**ev, "measured": ev["MCreco"][d], "measured_weights": (ev["w_reco"] * r)[d]}


def unfold(ev: dict, r: np.ndarray, arm: str, threads: int, unit: bool = False):
    """The unfolded result, the product's arrays, the tracer, and the last iteration's w_pull for every event."""
    import mt2_arms as MA2
    import t3p_probe as T
    unf = with_truth(ev, r)
    rec, last = MA2.Recorder(unf, r, T._cell_matrix(), T._fine_map(), 5), {}
    keep = rec.on_iteration

    def on_iteration(k, w_pull, w_push, new_w):
        last["pull"] = np.array(w_pull, copy=True)
        keep(k, w_pull, w_push, new_w)
    rec.on_iteration = on_iteration
    xs, _, tr = MA2.traced_unfold(unf, rec, 42, threads, 5, arm, r, unit)
    return xs, rec.arrays(tr), tr, last["pull"]


def checks(n: int, threads: int) -> dict:
    ev = events(n)
    miss, r, one = ~ev["pass_reco"], step(ev["MCgen"]), np.full(n, 1.3)
    low = ev["MCgen"][:, 2] < 1.0
    rms = lambda pull, side: float(np.sqrt(np.mean((pull - r)[miss & side] ** 2)))
    od, ow, unit = (unfold(ev, r, *a) for a in (("OD", threads), ("OW", threads), ("OW", threads, True)))
    flat_od, flat_ow = (unfold(ev, one, a, threads) for a in ("OD", "OW"))
    out = {"step": rms(ow[3], ~low) < MARGIN * rms(od[3], ~low),
           "constant": all(np.max(np.abs(x[3][miss] - 1.3)) <= EXACT for x in (flat_od, flat_ow)),
           "unit": unit[0].tobytes() == od[0].tobytes() and all(unit[1][k].tobytes() == od[1][k].tobytes() for k in od[1]),
           "odds": ow[2].evidence["odds"]["sha256"] == flat_ow[2].evidence["odds"]["sha256"]}
    w, o = ev["w_truth"], np.zeros(n)
    o[~miss] = ow[2].odds
    ratios = [float((w * o)[side & ~miss].sum() / w[side & miss].sum()) for side in (low, ~low)]
    out["near-one"] = all(abs(x - 1) <= NEAR for x in ratios)
    empty = np.where((ev["MCgen"][:, 2] > 0.3) & (ev["MCgen"][:, 2] < 0.4), 0.0, r)
    pulls = [unfold(ev, empty, a, threads)[3] for a in ("OD", "OW")]
    out["zero"] = bool(np.sum((empty == 0) & ~miss) > 0) and all(np.all(p[(empty == 0) & ~miss] == 0) for p in pulls)
    numbers = {"rms above 1 GeV, OD and OW": [rms(x[3], ~low) for x in (od, ow)], "below": [rms(x[3], low) for x in (od, ow)],
               "near one, below and above": ratios}
    return {"checks": {k: bool(v) for k, v in out.items()}, "numbers": numbers}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--events", type=int, default=400_000)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--without-sklearn", action="store_true")
    a = ap.parse_args(argv)
    if a.without_sklearn:
        without_sklearn()
    res = checks(a.events, a.threads)
    for name, ok in res["checks"].items():
        print(f"[mt2] made-up events: {name} {'pass' if ok else 'FAIL'}", flush=True)
    print("[mt2] made-up events: " + ", ".join(f"{k} {np.round(v, 4).tolist()}" for k, v in res["numbers"].items()))
    return 0 if all(res["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
