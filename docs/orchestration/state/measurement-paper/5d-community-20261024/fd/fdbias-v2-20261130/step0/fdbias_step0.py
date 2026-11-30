"""FDBIAS step 0 (FDBIAS-DECLARATION.md rev 1 sec. 1): the bias and scatter split of the held-out-tune excess under
C_rep(T), by eigendirection, and the go/stop for a bias term.

Glue on REGRADE-VF. ``regrade_vf`` (and through it ``regrade_crep`` and ``fd_1b_null``) is imported unchanged after a
sha256 pin. Per evaluation e = (T, reading), with C = C_T + dF_rule_i(T) + C_add(T), REGRADE-VF's rule (i) C_rep(T):
  (a) control: regrade_vf.split reproduces the committed REGRADE-VF rule (i) B, F, tau and M_full to 1e-12 relative;
  (b) in C's eigenbasis (u_k, lambda_k), b = mean(E) (E holds the draws' error vectors), S = cov(E, ddof 1), n draws:
        beta_k = ((u_k.b)^2 - u_k.S.u_k / n) / lambda_k,   phi_k = u_k.S.u_k / lambda_k,
      so sum(beta)/16 = B and sum(phi)/16 = F (control C-SUM). D50 and D80 are the fewest directions, in decreasing
      beta_k, carrying 50% and 80% of sum(beta). Reading: ratio = sum(beta) / sum((phi - 1)+): bias-dominated if
      >= 2, scatter-dominated if <= 0.5, mixed otherwise; for all directions and for D50;
  (c) oracle: the smallest c >= 0 with M_full(C + c b b^T) = 1, M_full as REGRADE-VF defines it (mean chi2/ndf of the
      draws plus tau = tr(C^-1 C_add)/ndf). Both terms are affine in t = c q / (1 + c q), q = b.C^-1.b (Sherman-
      Morrison), so t is closed-form; the result is checked by a direct inverse;
  (d) consistency: chi2 of b - b_F1 under S/n + N_F1, with F1's relative bias and noise_sigma (the noise of the mean)
      carried to absolute units by X_T; ndf 16; the even-ndf chi2 tail is exact.
The STOP rule (sec. 1): GO only if sum(beta) > 0 and the D50 reading is bias-dominated or mixed at all four
evaluations; otherwise STOP and no C_bias is proposed.

  python3 -I -B fdbias_step0.py --out <record.json>    (refused if it exists; prints only statuses and GO/STOP)

MEASURES: the declaration's sec. 1 quantities and the go/stop. CANNOT AUTHORIZE: a bias term, any change to a reported
covariance, any wording, a coverage statement, or a cause.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ["FDBIAS_REPO"]) if os.environ.get("FDBIAS_REPO") else HERE.parents[7]
FD = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
DECL = FD / "fdbias-v2-20261130/FDBIAS-DECLARATION.md"
DECL_SHA256 = "1c59e3cafb9b84ddc6e6d10b658978fe9aa20e35ecf957c5984bcffaf0a7a70a"   # merged at #1546 (main 622d3825)
RV_DIR = FD / "regrade-vf-20261127"
RV_SHA256 = "01fa8ceb08b9e2abe5ded0456e4d9e392060c83e708119e3248602e99322b9a0"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if _sha(DECL) != DECL_SHA256:                                     # C-BLIND before anything else
    raise SystemExit(f"C-BLIND: {DECL} is not the bound declaration {DECL_SHA256}; refusing to run")
if _sha(RV_DIR / "regrade_vf.py") != RV_SHA256:                   # C-PIN before the import
    raise SystemExit(f"C-PIN: {RV_DIR / 'regrade_vf.py'} is not {RV_SHA256}; refusing to import it")
if str(RV_DIR) not in sys.path:
    sys.path.insert(0, str(RV_DIR))
import regrade_vf as rv  # noqa: E402

Stop = rv.Stop
PINS = {
    "regrade_vf_json": (RV_DIR / "run/regrade_vf.json",
                        "9f0e46e7a8d1149c00dd4b7b00dd12bc3d4af2b1b8c8f36f086a1b621c6b3541"),
    "f1_readout": (FD / "readout/fd_f1_readout.json",
                   "cbe411a926a7392e4aa085c7beba6e1bda45aff55d937998c53e49f27e3516c7"),
}
EVALS = rv.EVALS                                  # g18/minus2, g18/all, ar23/minus2, ar23/all
F1_TRUTH = {"g18": "F1_genie_v3_g18", "ar23": "F1_genie_v3_ar23"}
CELLS = [f"R{i:02d}" for i in range(16)]
NDF = 16
A_REL = 1e-12                                     # control (a)
SUM_REL = 1e-10                                   # C-SUM, against M_full
ORACLE_REL = 1e-9                                 # direct check of the oracle
BIAS_RATIO = 2.0
SCATTER_RATIO = 0.5
A_FIELDS = ("B", "F", "tau", "M_full")


def pinned(key: str) -> Path:
    path, want = PINS[key]
    got = _sha(path)
    if got != want:
        raise Stop(f"C-PIN: {path.name} is {got}, pinned {want}")
    return path


# ------------------------------------------------------------------------------------------------ (b) the split
def direction_split(E: np.ndarray, C: np.ndarray) -> dict:
    """beta_k and phi_k in C's eigenbasis, ranked by descending eigenvalue (regrade_vf.ranked_eig)."""
    E = np.asarray(E, np.float64)
    rv.finite("E", E)
    rv.symmetric(C, "C for the split")
    n = E.shape[0]
    if E.ndim != 2 or E.shape[1] != NDF or n < 2:
        raise Stop(f"C-FINITE: E has shape {E.shape}")
    lam, U = rv.ranked_eig(C)
    if not (lam.shape == (NDF,) and np.all(lam > 0)):
        raise Stop(f"C-RANK: C has a non-positive eigenvalue: {lam.min()!r}")
    b = E.mean(axis=0)
    S = np.cov(E, rowvar=False, ddof=1)
    p = U.T @ b
    s = np.einsum("ik,ij,jk->k", U, S, U)
    beta = (p ** 2 - s / n) / lam
    phi = s / lam
    return {"lam": lam, "beta": beta, "phi": phi, "n": n}


def dset(beta: np.ndarray, frac: float) -> list[int] | None:
    """The fewest directions, in decreasing beta (stable), whose beta sum reaches frac of the total; None if total <= 0."""
    beta = np.asarray(beta, np.float64)
    total = float(beta.sum())
    if not (math.isfinite(total) and total > 0):
        return None
    order = np.argsort(-beta, kind="stable")
    cum = np.cumsum(beta[order])
    k = int(np.argmax(cum >= frac * total)) + 1
    return sorted(int(i) for i in order[:k])


def reading(beta: np.ndarray, phi: np.ndarray) -> dict:
    """ratio = sum(beta) / sum((phi - 1)+) and the declared class. A zero denominator with a positive numerator is
    bias-dominated (ratio recorded as null with denominator_zero true)."""
    num = float(np.sum(beta))
    den = float(np.sum(np.clip(np.asarray(phi, np.float64) - 1.0, 0.0, None)))
    if not (math.isfinite(num) and math.isfinite(den)):
        raise Stop(f"C-FINITE: reading num {num!r} den {den!r}")
    if den == 0.0:
        cls = "bias-dominated" if num > 0 else "scatter-dominated"
        return {"num": num, "den": den, "ratio": None, "denominator_zero": True, "class": cls}
    ratio = num / den
    cls = ("bias-dominated" if ratio >= BIAS_RATIO else "scatter-dominated" if ratio <= SCATTER_RATIO else "mixed")
    return {"num": num, "den": den, "ratio": ratio, "denominator_zero": False, "class": cls}


# ------------------------------------------------------------------------------------------------ (c) the oracle
def m_full(E: np.ndarray, C: np.ndarray, C_add: np.ndarray) -> float:
    """Mean chi2/ndf of the draws under C plus tau = tr(C^-1 C_add)/ndf, by a direct solve."""
    Ci_E = np.linalg.solve(C, E.T)
    return float((np.einsum("ij,ji->i", E, Ci_E).mean() + np.trace(np.linalg.solve(C, C_add))) / NDF)


def solve_t(M0: float, D: float, q: float) -> dict:
    """M_full(t) = M0 - t D on t in [0, 1): t = (M0 - 1)/D, c = t / (q (1 - t)); unreachable if t >= 1."""
    if M0 <= 1.0:
        return {"reachable": True, "t": 0.0, "c": 0.0, "cq": 0.0}
    t = (M0 - 1.0) / D if D > 0 else math.inf
    if not t < 1.0:
        return {"reachable": False, "t": t, "c": None, "cq": None}
    c = t / (q * (1.0 - t))
    return {"reachable": True, "t": t, "c": c, "cq": c * q}


def oracle(E: np.ndarray, C: np.ndarray, C_add: np.ndarray) -> dict:
    E = np.asarray(E, np.float64)
    b = E.mean(axis=0)
    w = np.linalg.solve(C, b)
    q = float(b @ w)
    M0 = m_full(E, C, C_add)
    if not (math.isfinite(q) and q > 0 and math.isfinite(M0)):
        raise Stop(f"C-FINITE: oracle q {q!r} M0 {M0!r}")
    D = float((np.mean((E @ w) ** 2) + w @ C_add @ w) / (q * NDF))
    out = {"M_full_0": M0, "q": q, "D": D, "M_full_limit": M0 - D}
    out.update(solve_t(M0, D, q))
    if not out["reachable"]:
        return out
    C2 = C + out["c"] * np.outer(b, b)
    out["M_full_at_c_direct"] = m_full(E, C2, C_add)
    out["trace_share"] = float(out["c"] * (b @ b) / np.trace(C2))
    if out["c"] > 0 and not rv.within(abs(out["M_full_at_c_direct"] - 1.0), ORACLE_REL):
        raise Stop(f"C-ORACLE: M_full at c is {out['M_full_at_c_direct']!r}, not 1")
    return out


# ------------------------------------------------------------------------------------------------ (d) consistency
def chi2_sf_even(x: float, k: int) -> float:
    """Upper tail of chi2 with even k: exp(-x/2) sum_{i < k/2} (x/2)^i / i!."""
    if k % 2 or k <= 0 or not (math.isfinite(x) and x >= 0):
        raise Stop(f"C-FINITE: chi2_sf_even({x!r}, {k})")
    h, term, s = x / 2.0, 1.0, 1.0
    for i in range(1, k // 2):
        term *= h / i
        s += term
    return math.exp(-h) * s


def consistency(E: np.ndarray, X_T: np.ndarray, bias_rel, noise_sigma_rel) -> dict:
    E = np.asarray(E, np.float64)
    X_T = np.asarray(X_T, np.float64)
    b = E.mean(axis=0)
    S_mean = np.cov(E, rowvar=False, ddof=1) / E.shape[0]
    b1 = np.asarray(bias_rel, np.float64) * X_T
    N1 = np.diag((np.asarray(noise_sigma_rel, np.float64) * X_T) ** 2)
    rv.finite("consistency operands", b, S_mean, b1, N1)
    d = b - b1
    V = S_mean + N1
    chi2 = float(d @ np.linalg.solve(V, d))
    return {"chi2": chi2, "ndf": NDF, "p": chi2_sf_even(chi2, NDF),
            "z": (d / np.sqrt(np.diag(V))).tolist(),
            "what": "LL5D's nuisance-drawn mean error against F1's Poisson-only bias at the same tune; F1's mean "
                    "covariance is diagonal (noise_sigma); F1's relative values carried to absolute by X_T"}


# ------------------------------------------------------------------------------------------------ the go/stop
def go_stop(evals: dict) -> dict:
    why = []
    for e, r in evals.items():
        if r.get("status") != "done":
            why.append(f"{e}: not done")
            continue
        if not r["split_all"]["num"] > 0:
            why.append(f"{e}: sum(beta) <= 0")
        if r["D50"] is None or r["reading_D50"]["class"] not in ("bias-dominated", "mixed"):
            why.append(f"{e}: D50 reading {r['reading_D50']['class'] if r['D50'] is not None else 'none'}")
    if set(evals) != set(EVALS):
        why.append(f"evaluations {sorted(evals)} are not {sorted(EVALS)}")
    return {"verdict": "GO" if not why else "STOP", "reasons": why,
            "rule": "GO only if sum(beta) > 0 and the D50 reading is bias-dominated or mixed at all four evaluations"}


# ------------------------------------------------------------------------------------------------ the run
def evaluate(e: str, cap: dict, ops: dict, committed16: dict, committed_vf: dict, f1: dict) -> dict:
    truth, _ = e.split("/")
    rec: dict = {}
    ctl, C_add, dF = rv.evaluation_controls(e, cap, ops, committed16)
    rec["regrade_vf_controls"] = ctl
    E, C_T = cap["E"], cap["C_T"]
    C_base = C_T + dF["rule_i"]
    C = C_base + C_add
    idx = np.random.default_rng(rv.BOOT_SEED[e]).integers(0, E.shape[0], size=(rv.N_BOOT, E.shape[0]))
    s = rv.split(E, C_base, C_add, idx)
    a = {k: abs(s[k] - committed_vf[k]) / abs(committed_vf[k]) for k in A_FIELDS}
    if not all(rv.within(x, A_REL) for x in a.values()):
        raise Stop(f"C-A0 (control a): {a}")
    rec["control_a"] = {"rel": a, "B": s["B"], "F": s["F"], "tau": s["tau"], "M_full": s["M_full"]}
    ds = direction_split(E, C)
    sb, sf = float(ds["beta"].sum()) / NDF, float(ds["phi"].sum()) / NDF
    c_sum = {"B": abs(sb - s["B"]) / s["M_full"], "F": abs(sf - s["F"]) / s["M_full"]}
    if not all(rv.within(x, SUM_REL) for x in c_sum.values()):
        raise Stop(f"C-SUM: {c_sum}")
    rec["C_SUM"] = c_sum
    rec["directions"] = {"lambda": ds["lam"].tolist(), "beta": ds["beta"].tolist(), "phi": ds["phi"].tolist()}
    rec["D50"], rec["D80"] = dset(ds["beta"], 0.5), dset(ds["beta"], 0.8)
    rec["n_D50"] = None if rec["D50"] is None else len(rec["D50"])
    rec["n_D80"] = None if rec["D80"] is None else len(rec["D80"])
    rec["split_all"] = reading(ds["beta"], ds["phi"])
    if rec["D50"] is not None:
        rec["reading_D50"] = reading(ds["beta"][rec["D50"]], ds["phi"][rec["D50"]])
    else:
        rec["reading_D50"] = {"class": "none: sum(beta) <= 0"}
    o = oracle(E, C, C_add)
    if not rv.within(abs(o["M_full_0"] - s["M_full"]) / s["M_full"], SUM_REL):
        raise Stop(f"C-ORACLE: M_full by direct solve {o['M_full_0']!r} vs REGRADE-VF {s['M_full']!r}")
    rec["oracle"] = o
    t1 = [r for r in f1["truths"] if r["name"] == F1_TRUTH[truth]]
    if len(t1) != 1:
        raise Stop(f"C-F1: {F1_TRUTH[truth]} found {len(t1)} times")
    rec["consistency_F1"] = consistency(E, cap["X_T"], t1[0]["bias"], t1[0]["noise_sigma"])
    rec["consistency_F1"]["f1_truth"] = F1_TRUTH[truth]
    rec["status"] = "done"
    return rec


def run() -> dict:
    out = {"schema": "fdbias-step0/1", "declaration": "FDBIAS-DECLARATION.md rev 1", "declaration_sha256": DECL_SHA256,
           "code_sha256": _sha(Path(__file__).resolve()), "regrade_vf_sha256": RV_SHA256,
           "pins": {k: v[1] for k, v in PINS.items()} | {f"regrade_vf:{k}": v[1] for k, v in rv.PINS.items()},
           "thresholds": {"bias": BIAS_RATIO, "scatter": SCATTER_RATIO, "A_REL": A_REL, "SUM_REL": SUM_REL},
           "evaluations": {}}
    try:
        committed_vf = json.loads(pinned("regrade_vf_json").read_text())["evaluations"]
        f1 = json.loads(pinned("f1_readout").read_text())
        if f1["cells"] != CELLS:
            raise Stop(f"C-MAP: F1 cells {f1['cells']}")
        ops, out["regrade_vf_global_controls"] = rv.global_controls()
        r16 = json.loads(rv.PINS["regrade16"][0].read_text())
        if r16["C_MAP16"]["cells_json"] != CELLS:
            raise Stop("C-MAP: regrade16 C_MAP16 cells are not R00-R15")
    except (Stop, OSError, ValueError, KeyError) as ex:
        msg = str(ex) if isinstance(ex, Stop) else f"{type(ex).__name__}: {ex}"
        out["controls_stop"] = msg
        out["evaluations"] = {e: {"status": "STOP", "stop": msg} for e in EVALS}
        out["go_stop"] = go_stop(out["evaluations"])
        return out
    for e in EVALS:
        truth, reading_ = e.split("/")
        try:
            cap = rv.load_capture(rv.PINS[f"capture_{truth}_{reading_}"][0])
            out["evaluations"][e] = evaluate(e, cap, ops, r16["evaluations"][e]["R_chi2"],
                                             committed_vf[e]["rule_i"], f1)
        except (Stop, OSError, ValueError, KeyError, np.linalg.LinAlgError) as ex:
            out["evaluations"][e] = {"status": "STOP", "stop": str(ex) if isinstance(ex, Stop)
                                     else f"{type(ex).__name__}: {ex}"}
    out["go_stop"] = go_stop(out["evaluations"])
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
                      "go_stop": out["go_stop"]["verdict"]}))
    return 0 if all(v["status"] == "done" for v in out["evaluations"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
