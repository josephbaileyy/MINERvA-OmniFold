"""FDBIAS check (d'): LL5D's nuisance-drawn mean error against F1's Poisson-only bias, with F1's FULL noise covariance.

The director's ruling of 2026-11-30 makes this REQUIRED before step 1's estimator runs on F0b. Step 0 (d) compared the
two with F1's diagonal noise only (noise_sigma) and found chi2 188-321 on 16 dof at both tunes.

Inputs, all committed and sha256-pinned (no NERSC connect): F1's per-experiment table `fd_f1_experiments.npz` (B-SEL's
retention copy, the same bytes as /pscratch/.../fd-f1-20261027/grade/), of which ONLY the keys r_F1_genie_v3_g18 and
r_F1_genie_v3_ar23 are read; F1's readout; F1's two closure products (the truths' fine-grid integrals); LL5D's four
captures through regrade_vf's pins; s1_assemble's cell map. No F0b build truth's rows are read.

Per tune T (g18, ar23) and LL5D reading (minus2, all), with E the 300 error vectors, R the 20 F1 relative residual
rows, X the truth's cell integrals:
  b_LL5D = mean(E), S = cov(E, ddof 1) / 300;   b_F1 = mean(R) * X,  N = (cov(R, ddof 1) / 20) * X X^T;
  chi2 = d^T (S + N)^-1 d, d = b_LL5D - b_F1, ndf 16.
  - X: primary F1's own truth (M16 . xtrue_flat of f1_closure_genie_v3_T.npz); beside it LL5D's X_T (step 0's rule).
  - p: a null bootstrap: both samples centred on their own means and resampled with replacement (300 and 20 rows),
    S and N re-estimated each time, N_BOOT replicates, p = (1 + #{chi2* >= chi2}) / (1 + N_BOOT). The chi2_16 tail is
    printed beside it.
  - Also printed: the diagonal-N chi2 (step 0's form), which must reproduce step 0's recorded value (control C-STEP0).
Controls: C-BLIND (declaration 1c59e3ca), C-PIN on every input, C-F1 (mean(R) and sqrt(diag cov(R)/20) reproduce F1's
readout bias and noise_sigma to 1e-12), C-STEP0.

The decision (fixed here, before any run): PERSISTS if p_boot < 0.01 for the primary X at any of the four
(T, reading); otherwise DISSOLVES. PERSISTS stops step 1 (the director's ruling); DISSOLVES lets it proceed.

  python3 -I -B fdbias_dcheck.py --out <record.json>   (refused if it exists; prints only statuses and the decision)

MEASURES: the (d') comparison and its decision. CANNOT AUTHORIZE: a bias term, a cause, a coverage statement.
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
SEL = REPO / "docs/orchestration/state/ben-b-20261124/selection-20261124/record/selection"
DECL = FD / "fdbias-v2-20261130/FDBIAS-DECLARATION.md"
DECL_SHA256 = "1c59e3cafb9b84ddc6e6d10b658978fe9aa20e35ecf957c5984bcffaf0a7a70a"
CODE_PINS = {   # checked before any import
    "regrade_vf.py": (FD / "regrade-vf-20261127/regrade_vf.py",
                      "01fa8ceb08b9e2abe5ded0456e4d9e392060c83e708119e3248602e99322b9a0"),
    "s1_assemble.py": (REPO / "nd-unfolding/s1_assemble.py",
                       "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7"),
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if _sha(DECL) != DECL_SHA256:                                     # C-BLIND before anything else
    raise SystemExit(f"C-BLIND: {DECL} is not the bound declaration {DECL_SHA256}; refusing to run")
for _name, (_path, _want) in CODE_PINS.items():                   # C-PIN before the imports
    if _sha(_path) != _want:
        raise SystemExit(f"C-PIN: {_path} is not {_want}; refusing to import it")
for _d in (str(FD / "regrade-vf-20261127"), str(REPO / "nd-unfolding")):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import regrade_vf as rv  # noqa: E402

Stop = rv.Stop
PINS = {
    "f1_table": (SEL / "fd_f1_experiments.npz", "997c7dae34ef9703291baece51eed05f3dd7d38a043630cac9667efaad2775bc"),
    "f1_readout": (FD / "readout/fd_f1_readout.json",
                   "cbe411a926a7392e4aa085c7beba6e1bda45aff55d937998c53e49f27e3516c7"),
    "closure_g18": (SEL / "f1_closure_genie_v3_g18.npz",
                    "198205b6466a4b7ab65555c15c3248b379830a4d6a376b1599fe51923aeb4c94"),
    "closure_ar23": (SEL / "f1_closure_genie_v3_ar23.npz",
                     "532a6ac014274e54f2c1fa82b46a3411ff0a62c803e108cf85fa6bcfe070e208"),
    "h2_definition": (REPO / "nd-unfolding/pv-ladder/readouts/h2_definition.json",
                      "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
    "step0_record": (FD / "fdbias-v2-20261130/step0/run/fdbias_step0.json",
                     "f404016321929cbf19b224c56087cfa945b80fd89deae9e211e1b819cfd39389"),
}
F1_KEY = {"g18": "r_F1_genie_v3_g18", "ar23": "r_F1_genie_v3_ar23"}
F1_NAME = {"g18": "F1_genie_v3_g18", "ar23": "F1_genie_v3_ar23"}
EVALS = ("g18/minus2", "g18/all", "ar23/minus2", "ar23/all")
NDF = 16
N_BOOT = 20000
BOOT_SEED = {"g18/minus2": 7_301_101, "g18/all": 7_301_102, "ar23/minus2": 7_301_103, "ar23/all": 7_301_104}
CHUNK = 500
F1_REL = 1e-12
STEP0_REL = 1e-10
P_DECIDE = 0.01


def pinned(key: str) -> Path:
    path, want = PINS[key]
    got = _sha(path)
    if got != want:
        raise Stop(f"C-PIN: {path.name} is {got}, pinned {want}")
    return path


# ------------------------------------------------------------------------------------------------ the statistic
def chi2_full(E: np.ndarray, R: np.ndarray, X: np.ndarray) -> dict:
    """chi2 of mean(E) - mean(R) X under cov(E)/n + (cov(R)/m) X X^T; also the diagonal-N form (step 0's)."""
    E, R, X = (np.asarray(a, np.float64) for a in (E, R, X))
    n, m = E.shape[0], R.shape[0]
    S = np.cov(E, rowvar=False, ddof=1) / n
    N = np.cov(R, rowvar=False, ddof=1) / m * np.outer(X, X)
    d = E.mean(axis=0) - R.mean(axis=0) * X
    V = S + N
    Vd = S + np.diag(np.diag(N))
    chi2 = float(d @ np.linalg.solve(V, d))
    chi2_diag = float(d @ np.linalg.solve(Vd, d))
    lam = np.linalg.eigvalsh(V)
    return {"chi2": chi2, "chi2_diag": chi2_diag, "ndf": NDF, "z": (d / np.sqrt(np.diag(V))).tolist(),
            "cond_V": float(lam.max() / lam.min()), "trace_share_N": float(np.trace(N) / np.trace(V))}


def chi2_batch(Eb: np.ndarray, Rb: np.ndarray, X: np.ndarray) -> np.ndarray:
    """chi2_full's chi2 for a batch (k, n, 16) and (k, m, 16)."""
    n, m = Eb.shape[1], Rb.shape[1]
    me, mr = Eb.mean(axis=1), Rb.mean(axis=1)
    Ec, Rc = Eb - me[:, None, :], Rb - mr[:, None, :]
    S = np.einsum("kni,knj->kij", Ec, Ec) / (n - 1) / n
    N = np.einsum("kmi,kmj->kij", Rc, Rc) / (m - 1) / m * np.outer(X, X)[None]
    d = me - mr * X[None]
    sol = np.linalg.solve(S + N, d[..., None])[..., 0]
    return np.einsum("ki,ki->k", d, sol)


def boot_p(E: np.ndarray, R: np.ndarray, X: np.ndarray, chi2: float, seed: int, n_boot: int = N_BOOT) -> dict:
    """Null bootstrap: each sample centred on its own mean, rows resampled with replacement."""
    E0 = np.asarray(E, np.float64) - np.mean(E, axis=0)
    R0 = np.asarray(R, np.float64) - np.mean(R, axis=0)
    rng = np.random.default_rng(seed)
    exceed, done, stats = 0, 0, []
    while done < n_boot:
        k = min(CHUNK, n_boot - done)
        ie = rng.integers(0, E0.shape[0], size=(k, E0.shape[0]))
        ir = rng.integers(0, R0.shape[0], size=(k, R0.shape[0]))
        c = chi2_batch(E0[ie], R0[ir], X)
        if not np.all(np.isfinite(c)):
            raise Stop("C-FINITE: a bootstrap chi2 is not finite")
        exceed += int(np.sum(c >= chi2))
        stats.append(c)
        done += k
    allc = np.concatenate(stats)
    return {"p_boot": (1 + exceed) / (1 + n_boot), "n_boot": n_boot, "seed": seed,
            "null_q50": float(np.quantile(allc, 0.5)), "null_q99": float(np.quantile(allc, 0.99)),
            "null_max": float(allc.max())}


def chi2_sf_even(x: float, k: int) -> float:
    if k % 2 or k <= 0 or not (math.isfinite(x) and x >= 0):
        raise Stop(f"C-FINITE: chi2_sf_even({x!r}, {k})")
    h, term, s = x / 2.0, 1.0, 1.0
    for i in range(1, k // 2):
        term *= h / i
        s += term
    return math.exp(-h) * s


def decide(primary: dict) -> dict:
    ps = {e: r["p_boot"] for e, r in primary.items()}
    if set(ps) != set(EVALS) or not all(isinstance(p, float) and math.isfinite(p) for p in ps.values()):
        return {"decision": "INVALID", "p_boot": ps}
    hit = sorted(e for e, p in ps.items() if p < P_DECIDE)
    return {"decision": "PERSISTS" if hit else "DISSOLVES", "below_threshold": hit, "threshold": P_DECIDE,
            "p_boot": ps, "rule": "PERSISTS if p_boot < 0.01 for the primary X at any of the four (T, reading)"}


# ------------------------------------------------------------------------------------------------ inputs
def f1_rows(table: Path, truth: str) -> np.ndarray:
    """Only F1's held-out rows: r_F1_genie_v3_<truth>."""
    with np.load(table, allow_pickle=False) as z:
        return np.asarray(z[F1_KEY[truth]], np.float64)


def check_f1(R: np.ndarray, rec: dict) -> dict:
    b = R.mean(axis=0)
    ns = np.sqrt(np.diag(np.cov(R, rowvar=False, ddof=1)) / R.shape[0])
    rb = np.asarray(rec["bias"], np.float64)
    rn = np.asarray(rec["noise_sigma"], np.float64)
    out = {"bias": float(np.max(np.abs(b - rb)) / np.max(np.abs(rb))),
           "noise_sigma": float(np.max(np.abs(ns / rn - 1.0)))}
    if R.shape != (int(rec["n_experiments"]), NDF) or not all(rv.within(v, F1_REL) for v in out.values()):
        raise Stop(f"C-F1: the table does not reproduce F1's readout: {out}, shape {R.shape}")
    return out


def truth_X(closure: Path, M16: np.ndarray) -> np.ndarray:
    with np.load(closure, allow_pickle=False) as z:
        return M16 @ np.asarray(z["xtrue_flat"], np.float64)


def run() -> dict:
    out = {"schema": "fdbias-dcheck/1", "declaration_sha256": DECL_SHA256, "code_sha256": _sha(Path(__file__).resolve()),
           "pins": {k: v[1] for k, v in PINS.items()} | {k: v[1] for k, v in CODE_PINS.items()},
           "evaluations": {}}
    try:
        for k in PINS:
            pinned(k)
        import s1_assemble as sa
        M16 = sa.functional_matrix(sa.fine_map(PINS["h2_definition"][0]))
        f1 = json.loads(PINS["f1_readout"][0].read_text())
        step0 = json.loads(PINS["step0_record"][0].read_text())["evaluations"]
        rows, X1, ctl = {}, {}, {}
        for t in ("g18", "ar23"):
            rows[t] = f1_rows(PINS["f1_table"][0], t)
            rec = [r for r in f1["truths"] if r["name"] == F1_NAME[t]]
            if len(rec) != 1:
                raise Stop(f"C-F1: {F1_NAME[t]} found {len(rec)} times")
            ctl[t] = check_f1(rows[t], rec[0])
            X1[t] = truth_X(PINS[f"closure_{t}"][0], M16)
            if not np.all(X1[t] > 0):
                raise Stop(f"C-X: a cell of {t}'s truth integral is not positive")
        out["C_F1"] = ctl
    except (Stop, OSError, ValueError, KeyError, SystemExit) as ex:
        msg = str(ex)
        out["controls_stop"] = msg
        out["evaluations"] = {e: {"status": "STOP", "stop": msg} for e in EVALS}
        out["decision"] = decide({})
        return out
    primary = {}
    for e in EVALS:
        t, reading = e.split("/")
        try:
            cap = rv.load_capture(rv.PINS[f"capture_{t}_{reading}"][0])
            E, X_T = cap["E"], cap["X_T"]
            r: dict = {"X_F1_vs_X_T_max_rel": float(np.max(np.abs(X1[t] / X_T - 1.0)))}
            for conv, X in (("F1_truth", X1[t]), ("LL5D_X_T", X_T)):
                c = chi2_full(E, rows[t], X)
                c["p_chi2_16"] = chi2_sf_even(c["chi2"], NDF)
                c.update(boot_p(E, rows[t], X, c["chi2"], BOOT_SEED[e] + (0 if conv == "F1_truth" else 50)))
                r[conv] = c
            s0 = step0[e]["consistency_F1"]["chi2"]
            r["C_STEP0"] = abs(r["LL5D_X_T"]["chi2_diag"] - s0) / s0
            if not rv.within(r["C_STEP0"], STEP0_REL):
                raise Stop(f"C-STEP0: diagonal chi2 {r['LL5D_X_T']['chi2_diag']!r} vs step 0's {s0!r}")
            r["step0_chi2_diag"] = s0
            r["status"] = "done"
            out["evaluations"][e] = r
            primary[e] = r["F1_truth"]
        except (Stop, OSError, ValueError, KeyError, np.linalg.LinAlgError) as ex:
            out["evaluations"][e] = {"status": "STOP", "stop": str(ex) if isinstance(ex, Stop)
                                     else f"{type(ex).__name__}: {ex}"}
    out["decision"] = decide(primary)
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
