"""Item (4) under DIR-RULING-KI113-ITEM4-RULE-1221 and DIR-RULING-KI113-ITEM4-FLOOR-1221: the ruled metrics of the
fixed V_EW against the shipped one, and the verdict against the reproduction floor (note-exec, 2026-12-21).

item4_cz.py computes dV = M (C_stat_fixed - C_stat_produced) M^T from the 100 bootstrap_nd replicas and writes per-cell
sigma changes. This driver recomputes dV the same way, on the same inputs, and cross-checks its per-cell
sigma_EW_fixed against item4_cz.py's out JSON (rtol 1e-12). It writes:
  max_rel_dsigma    max over cells of |sigma_fixed - sigma_shipped| / sigma_shipped
  frobenius_ratio   ||V_fixed - V_shipped||_F / ||V_shipped||_F  (= ||dV||_F / ||V||_F)
  min_eig, trace    of V_fixed; psd = min_eig >= -1e-12 * trace
  floor_rel         the per-cell reproduction floor on sigma_EW, propagated from the per-replica floor below
  verdict           UNDECIDED-FLOOR if max_rel_dsigma < 1e-8 (the director's guard); else "unchanged" if every cell's
                    relative sigma change is within its floor, otherwise "material"

Per-replica floor (option (b)): OI-160's measured seed-1 reproduction of this unfixed path. eps =
describe.A1_vs_A2.max_rel_diff_union_nonzero of docs/orchestration/state/oi160-reproduction-20261029/run/out/readout.json
(read here, sha-pinned; job 60484242, input 07fccc1a). CAVEAT, carried into the output: the floor is measured at seed 1
only (OI-160's REPORT is not citable for other seeds).

Propagation, a bound rather than an estimate. Suppose each replica cell moves by |dx_bi| <= eps |x_bi|. With M >= 0, the
projected cell j moves by |dy_bj| <= eps a_bj, where a_bj = (M|x_b|)_j. Its deviation from the replica mean moves by at
most 2 eps max_b a_bj. The ddof-1 standard deviation is an l2 norm / sqrt(N-1), so it moves by at most
2 eps max_b a_bj sqrt(N/(N-1)). sigma_EW = sqrt(s^2 + rest) moves by no more than s does. So
floor_rel_j = 2 eps sqrt(N/(N-1)) max_b a_bj / sigma_shipped_j, taken on the produced (unfixed) replicas.

usage: item4_rule.py <repo> <boot_dir> <input_npz> <input_sha256> <item4_json> <out_json>
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402

AXES = ("pt", "pz", "eavail", "q3", "W")
PSD_REL = 1e-12
GUARD = 1e-8
OI160 = "docs/orchestration/state/oi160-reproduction-20261029/run/out/readout.json"
OI160_SHA = "edd559c35fcc1d1f9ab1393f8a2ab6178c48b70a1342e772f0c74acd5d17681f"
CAVEAT = "floor measured at seed 1 only (OI-160 REPORT not citable for other seeds)"


def oi160_eps(repo: Path) -> float:
    p = repo / OI160
    if L.sha256(p) != OI160_SHA:
        raise L.Refused(f"{OI160} is not at its pin")
    d = json.loads(p.read_text())
    if d.get("K1_A1_equals_A2") is not False:
        raise L.Refused("OI-160 K1 is not false: the path would be bitwise, and the floor rule's bitwise branch applies")
    return float(d["describe"]["A1_vs_A2"]["max_rel_diff_union_nonzero"])


def floor_rel(X0: np.ndarray, M: np.ndarray, sigma: np.ndarray, eps: float) -> np.ndarray:
    n = X0.shape[0]
    a = np.abs(X0) @ M.T                       # (N, cells): M|x_b|
    return 2 * eps * np.sqrt(n / (n - 1)) * a.max(axis=0) / sigma


def verdict(rd: np.ndarray, fl: np.ndarray) -> str:
    if rd.max() < GUARD:
        return "UNDECIDED-FLOOR"
    return "unchanged" if np.all(rd <= fl) else "material"


def metrics(V: np.ndarray, dV: np.ndarray) -> dict:
    Vf = V + dV
    sig, dvf = np.sqrt(np.diag(V)), np.diag(Vf)
    sigf = np.sqrt(np.where(dvf > 0, dvf, 0.0))
    rd = np.where(dvf > 0, np.abs(sigf / sig - 1), np.inf)     # a non-positive fixed variance is never "unchanged"
    eig = np.linalg.eigvalsh(Vf)
    tr = float(np.trace(Vf))
    return {"sigma": sig, "sigma_fixed": sigf, "rd": rd,
            "frobenius_ratio": float(np.linalg.norm(dV) / np.linalg.norm(V)),
            "min_eig": float(eig[0]), "trace": tr, "psd_threshold": -PSD_REL * tr, "psd": bool(eig[0] >= -PSD_REL * tr)}


def main(argv: list[str]) -> int:
    repo, bdir, inp_path, inp_sha, j4, out = Path(argv[0]), Path(argv[1]), argv[2], argv[3], Path(argv[4]), argv[5]
    sys.path.insert(0, str(repo / "nd-unfolding"))
    import project_cov_nd as P  # noqa: E402
    eps = oi160_eps(repo)
    o4 = json.loads(j4.read_text())
    found: dict = {}
    for q in sorted(bdir.rglob("res_boot_*.npz")):        # a duplicate basename is refused, never silently chosen
        if q.name in found:
            raise L.Refused(f"{q.name} occurs twice: {found[q.name]} and {q}")
        found[q.name] = q
    want = [f"res_boot_{k}.npz" for k in range(1, 101)]
    if [n for n in want if n not in found]:
        raise L.Refused("replicas missing")
    for n in want:
        if L.sha256(found[n]) != o4["replica_sha256"][n]:
            raise L.Refused(f"{n} is not the file item4_cz.py read")
    inp = L.Input(inp_path, inp_sha)
    X0, X1 = [], []
    for n in want:
        with np.load(found[n], allow_pickle=True) as z:
            y, b = np.asarray(z["xsec_flat"], float), int(z["seed"])
        X0.append(y)
        X1.append(y * inp.ratio(b))
    X0, X1 = np.array(X0), np.array(X1)
    rel = np.load(repo / "docs/analysis-note/release-package-20260922/covariance_eavailW.npz", allow_pickle=False)
    V = np.asarray(rel["C_eavailW"], float)
    row_index = np.asarray(rel["row_index"], np.int64)
    dst_shape = (len(P.AXIS_EDGES["eavail"]) - 1, len(P.AXIS_EDGES["W"]) - 1)
    dst_index_of = -np.ones(int(np.prod(dst_shape)), np.int64)
    dst_index_of[row_index] = np.arange(row_index.size)
    M, dropped = P.build_projection(list(AXES), ["eavail", "W"], np.arange(inp.ncell), inp.shape, dst_shape,
                                    dst_index_of)
    if dropped:
        raise L.Refused(f"projection dropped {dropped} source cells")
    M = np.asarray(M.todense() if hasattr(M, "todense") else M, float)
    if np.any(M < 0):
        raise L.Refused("the projection has a negative entry: the floor bound assumes M >= 0")
    dV = np.cov(X1 @ M.T, rowvar=False, ddof=1) - np.cov(X0 @ M.T, rowvar=False, ddof=1)
    m = metrics(V, dV)
    if not np.allclose(m["sigma_fixed"], np.asarray(o4["readings"]["sigma_EW_fixed"], float), rtol=1e-12, atol=0):
        raise L.Refused("sigma_EW_fixed differs from item4_cz.py's: not the same computation")
    fl = floor_rel(X0, M, m["sigma"], eps)
    rec = {
        "rules": ["DIR-RULING-KI113-ITEM4-RULE-1221", "DIR-RULING-KI113-ITEM4-FLOOR-1221"],
        "cross_check": "sigma_EW_fixed = item4_cz.py's, rtol 1e-12",
        "max_rel_dsigma": float(m["rd"].max()), "argmax_row": int(np.argmax(m["rd"])),
        "rel_dsigma": m["rd"].tolist(),
        "frobenius_ratio": m["frobenius_ratio"],
        "min_eig": m["min_eig"], "trace": m["trace"], "psd_threshold": m["psd_threshold"], "psd": m["psd"],
        "shipped_min_eig": float(np.linalg.eigvalsh(V)[0]),
        "floor": {"eps_per_replica": eps, "source": f"{OI160} describe.A1_vs_A2.max_rel_diff_union_nonzero",
                  "source_sha256": OI160_SHA, "floor_rel": fl.tolist(), "floor_rel_max": float(fl.max()),
                  "caveat": CAVEAT},
        "guard": {"undecided_below": GUARD},
        "verdict": verdict(m["rd"], fl),
        "verdict_caveat": CAVEAT,
        "code_sha256": {"item4_rule.py": L.sha256(Path(__file__)), "rebuild_lib.py": L.sha256(HERE / "rebuild_lib.py")},
        "argv": ["item4_rule.py", *argv],
    }
    json.dump(rec, open(out, "w"), indent=1)
    print(json.dumps({k: rec[k] for k in ("max_rel_dsigma", "frobenius_ratio", "psd", "verdict")}, indent=1))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 7:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
