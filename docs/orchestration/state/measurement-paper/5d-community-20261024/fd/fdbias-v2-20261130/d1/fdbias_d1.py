"""FDBIAS D1: split the (d') disagreement into its draws and construction parts (the director's ruling, 2026-11-30).

(d') PERSISTS: LL5D's nuisance-drawn mean error and F1's Poisson-only bias disagree at both tunes. D1 asks which part
carries it. All inputs are committed and sha256-pinned; no NERSC connect.
  - LL5D's noise-free central unfold at the truth comes from LL5D's own readout field
    readouts.realization_check.per_cell_sigma = (x_hat_T - U T) / sigma_c, with sigma_c = sqrt(diag C_T)
    (ll5d_b.py readout_reading). C-SIGMA checks that sigma_c is the capture's: the readout's bias_over_sigma equals
    mean(E) / sqrt(diag C_T) to 1e-10.
  - F1's noise-free closure is its table row r_F1_closure_genie_v3_<T> (one row; F1's own truth).

In relative units (each lane's error over its own truth), per tune T and LL5D reading:
  b_L = mean(E) / X_T              LL5D nuisance-drawn mean error
  c_L = per_cell_sigma * sigma / X_T   LL5D noise-free (central) bias
  c_F = r_F1_closure               F1 noise-free (closure) bias
  b_F = mean(r_F1)                 F1 Poisson-only mean bias
and, carried by X_T (the (d') "LL5D_X_T" conversion), d = T_draw + T_cons + T_pois exactly, with
  T_draw = (b_L - c_L) X_T   the draws (and LL5D's Poisson noise), within LL5D;
  T_cons = (c_L - c_F) X_T   construction: truth and estimator conventions, across lanes at the noise-free point;
  T_pois = (c_F - b_F) X_T   F1's Poisson noise, within F1.
Each term's chi2 is taken under the (d') covariance V = cov(E)/300 + (cov(r_F1)/20) X_T X_T^T. C-SUM checks the
identity, and that d is (d')'s, to 1e-12.

The decision (fixed here, before any run), per evaluation DRAWS if chi2(T_draw) > chi2(T_cons), else CONSTRUCTION;
overall A (draws: build M_f from nuisance-drawn residuals) if DRAWS at all four, C (construction: re-derive the build
residuals under LL5D's conventions) if CONSTRUCTION at all four, MIXED otherwise.

  python3 -I -B fdbias_d1.py --out <record.json>   (refused if it exists; prints only statuses and the decision)

MEASURES: the split and its decision. CANNOT AUTHORIZE: an amendment, a cause beyond this split, a bias term.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ["FDBIAS_REPO"]) if os.environ.get("FDBIAS_REPO") else HERE.parents[7]
FD = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
SEL = REPO / "docs/orchestration/state/ben-b-20261124/selection-20261124/record/selection"
DECL = FD / "fdbias-v2-20261130/FDBIAS-DECLARATION.md"
DECL_SHA256 = "1c59e3cafb9b84ddc6e6d10b658978fe9aa20e35ecf957c5984bcffaf0a7a70a"
RV = FD / "regrade-vf-20261127/regrade_vf.py"
RV_SHA256 = "01fa8ceb08b9e2abe5ded0456e4d9e392060c83e708119e3248602e99322b9a0"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if _sha(DECL) != DECL_SHA256:                                     # C-BLIND before anything else
    raise SystemExit(f"C-BLIND: {DECL} is not the bound declaration {DECL_SHA256}; refusing to run")
if _sha(RV) != RV_SHA256:                                         # C-PIN before the import
    raise SystemExit(f"C-PIN: {RV} is not {RV_SHA256}; refusing to import it")
if str(RV.parent) not in sys.path:
    sys.path.insert(0, str(RV.parent))
import regrade_vf as rv  # noqa: E402

Stop = rv.Stop
PINS = {
    "f1_table": (SEL / "fd_f1_experiments.npz", "997c7dae34ef9703291baece51eed05f3dd7d38a043630cac9667efaad2775bc"),
    "readout_g18": (FD / "receipts-ll5d/readout/node/readout-g18.json",
                    "7bd6d3901fa9d5b017f7c5c2335ef70a4a41be58510d31cbcae3734556d0b12d"),
    "readout_ar23": (FD / "receipts-ll5d/readout/node/readout-ar23.json",
                     "5b3fbbf5ed6fcf0b2da9cf9a3024910c27c55bbb4f84373ff453fcba88feba10"),
    "dcheck_record": (FD / "fdbias-v2-20261130/o4/run/fdbias_dcheck.json",
                      "3f63027799279c2214ea1652760934d9ea4087eb12f3b35d380ad0426461b759"),
}
EVALS = ("g18/minus2", "g18/all", "ar23/minus2", "ar23/all")
NDF = 16
SIGMA_REL = 1e-10
SUM_REL = 1e-12
DCHECK_REL = 1e-10


def pinned(key: str) -> Path:
    path, want = PINS[key]
    got = _sha(path)
    if got != want:
        raise Stop(f"C-PIN: {path.name} is {got}, pinned {want}")
    return path


def split_terms(E, X_T, C_T, per_cell_sigma, R, r_closure) -> dict:
    """The three terms in absolute units (carried by X_T), the (d') d and covariance V, and each term's chi2."""
    E, X_T, C_T, pcs, R, rc = (np.asarray(a, np.float64) for a in (E, X_T, C_T, per_cell_sigma, R, r_closure))
    sigma = np.sqrt(np.diag(C_T))
    b_L = E.mean(axis=0) / X_T
    c_L = pcs * sigma / X_T
    c_F = rc.reshape(-1)
    b_F = R.mean(axis=0)
    T = {"draw": (b_L - c_L) * X_T, "cons": (c_L - c_F) * X_T, "pois": (c_F - b_F) * X_T}
    d = E.mean(axis=0) - b_F * X_T
    V = np.cov(E, rowvar=False, ddof=1) / E.shape[0] + np.cov(R, rowvar=False, ddof=1) / R.shape[0] * np.outer(X_T, X_T)
    q = {k: float(v @ np.linalg.solve(V, v)) for k, v in T.items()}
    chi2_d = float(d @ np.linalg.solve(V, d))
    resid = float(np.max(np.abs(T["draw"] + T["cons"] + T["pois"] - d)) / np.max(np.abs(d)))
    return {"chi2": q, "chi2_d": chi2_d, "sum_rel": resid,
            "rel": {"b_L": b_L.tolist(), "c_L": c_L.tolist(), "c_F": c_F.tolist(), "b_F": b_F.tolist()},
            "z": {k: (v / np.sqrt(np.diag(V))).tolist() for k, v in T.items()}}


def classify(chi2: dict) -> str:
    return "DRAWS" if chi2["draw"] > chi2["cons"] else "CONSTRUCTION"


def decide(per_eval: dict) -> dict:
    cls = {e: r for e, r in per_eval.items()}
    if set(cls) != set(EVALS) or not all(v in ("DRAWS", "CONSTRUCTION") for v in cls.values()):
        return {"decision": "INVALID", "per_evaluation": cls}
    vals = set(cls.values())
    dec = "A" if vals == {"DRAWS"} else "C" if vals == {"CONSTRUCTION"} else "MIXED"
    return {"decision": dec, "per_evaluation": cls,
            "rule": "per evaluation DRAWS if chi2(T_draw) > chi2(T_cons) else CONSTRUCTION; A if DRAWS at all four, "
                    "C if CONSTRUCTION at all four, MIXED otherwise"}


def run() -> dict:
    out = {"schema": "fdbias-d1/1", "declaration_sha256": DECL_SHA256, "code_sha256": _sha(Path(__file__).resolve()),
           "pins": {k: v[1] for k, v in PINS.items()} | {"regrade_vf.py": RV_SHA256}, "evaluations": {}}
    try:
        for k in PINS:
            pinned(k)
        dck = json.loads(PINS["dcheck_record"][0].read_text())["evaluations"]
        ro = {t: json.loads(PINS[f"readout_{t}"][0].read_text())["evaluations"] for t in ("g18", "ar23")}
        with np.load(PINS["f1_table"][0], allow_pickle=False) as z:
            R = {t: np.asarray(z[f"r_F1_genie_v3_{t}"], np.float64) for t in ("g18", "ar23")}
            RC = {t: np.asarray(z[f"r_F1_closure_genie_v3_{t}"], np.float64) for t in ("g18", "ar23")}
        for t in ("g18", "ar23"):
            if RC[t].shape != (1, NDF):
                raise Stop(f"C-F1: the closure row of {t} has shape {RC[t].shape}")
    except (Stop, OSError, ValueError, KeyError) as ex:
        msg = str(ex)
        out["controls_stop"] = msg
        out["evaluations"] = {e: {"status": "STOP", "stop": msg} for e in EVALS}
        out["decision"] = decide({})
        return out
    cls = {}
    for e in EVALS:
        t, reading = e.split("/")
        try:
            cap = rv.load_capture(rv.PINS[f"capture_{t}_{reading}"][0])
            E, X_T, C_T = cap["E"], cap["X_T"], cap["C_T"]
            r_ro = ro[t][e]["readouts"]
            sig = np.sqrt(np.diag(C_T))
            c_sigma = float(np.max(np.abs(E.mean(axis=0) / sig - np.asarray(r_ro["bias_over_sigma"], float)))
                            / np.max(np.abs(np.asarray(r_ro["bias_over_sigma"], float))))
            if not rv.within(c_sigma, SIGMA_REL):
                raise Stop(f"C-SIGMA: the readout's sigma is not the capture's ({c_sigma:.2e})")
            s = split_terms(E, X_T, C_T, r_ro["realization_check"]["per_cell_sigma"], R[t], RC[t])
            if not rv.within(s["sum_rel"], SUM_REL):
                raise Stop(f"C-SUM: the terms do not add to d ({s['sum_rel']:.2e})")
            c_d = abs(s["chi2_d"] - dck[e]["LL5D_X_T"]["chi2"]) / dck[e]["LL5D_X_T"]["chi2"]
            if not rv.within(c_d, DCHECK_REL):
                raise Stop(f"C-DCHECK: chi2(d) {s['chi2_d']!r} vs (d')'s {dck[e]['LL5D_X_T']['chi2']!r}")
            s.update({"C_SIGMA": c_sigma, "C_DCHECK": c_d, "class": classify(s["chi2"]), "status": "done"})
            out["evaluations"][e] = s
            cls[e] = s["class"]
        except (Stop, OSError, ValueError, KeyError, np.linalg.LinAlgError) as ex:
            out["evaluations"][e] = {"status": "STOP", "stop": str(ex) if isinstance(ex, Stop)
                                     else f"{type(ex).__name__}: {ex}"}
    out["decision"] = decide(cls)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() or a.out.is_symlink():
        print(f"refused: {a.out} exists", file=sys.stderr)
        return 2
    out = run()
    a.out.write_text(json.dumps(out, indent=1, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"evaluations": {e: v["status"] for e, v in out["evaluations"].items()},
                      "decision": out["decision"]["decision"]}))
    return 0 if all(v["status"] == "done" for v in out["evaluations"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
