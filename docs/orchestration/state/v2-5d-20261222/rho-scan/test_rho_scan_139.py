"""rho_scan_139.py from end to end on made-up numbers: random matrices, no measured value. It runs the script's own main() with 11 values of rho."""
import hashlib
import io
import json
import sys
import tempfile
import types
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rho_scan_139 as S  # noqa: E402
import uproot  # noqa: E402

L, N = S.L, 224
rng = np.random.default_rng(1)
idx = np.sort(rng.permutation(N)[:205])
area = S.areas(S.PUB_PT, S.PZ)


def cov(rank, size):
    a = rng.standard_normal((205, rank)) * size / np.sqrt(rank)
    return a @ a.T


x = rng.uniform(1.0, 3.0, 205)                       # densities
f = x * (1 + 0.03 * rng.standard_normal(205))
stat, tot = np.zeros((N, N)), np.zeros((N, N))
vs, vy = cov(400, 0.05), cov(60, 0.1)
stat[np.ix_(idx, idx)], tot[np.ix_(idx, idx)] = vs, vs + vy
dens = {"C_stat": cov(400, 0.04), "syst": cov(60, 0.1), "C_seed": np.zeros((205, 205)), "C_PL5D": cov(2, 0.05), "C_model": cov(4, 0.05),
        "C_resp": cov(4, 0.02), "inflation": cov(16, 0.03)}
to_int = np.outer(area[idx], area[idx])
blocks = {k: v * to_int for k, v in dens.items()}


class Hist:
    axes = [types.SimpleNamespace(edges=lambda: np.array(S.PZ)), types.SimpleNamespace(edges=lambda: np.array(S.PUB_PT))]

    def values(self, flow):
        v = np.zeros(N)
        v[idx] = x
        return v.reshape(14, 16).T


FILE = {"pt_pl_cross_section": Hist(), "TotalCovariance": types.SimpleNamespace(member=lambda _: tot.ravel()),
        "StatOnlyCovariance": types.SimpleNamespace(member=lambda _: stat.ravel())}


def alone(M, at):
    """The shape chi2 with one covariance, by explicit algebra: drop a bin, no function of the script's."""
    a = area[idx]
    t = a @ at
    J = (np.diag(a) - np.outer(a * at, a) / t) / t
    d = f * a / (f @ a) - x * a / (x @ a)
    return float(d[1:] @ np.linalg.solve((J @ M @ J.T)[1:, 1:], d[1:]))


def run(change=None, rho0=1.0):
    b, Q = {k: v.copy() for k, v in blocks.items()}, sum(blocks.values())
    if change:
        change(b)
    buf = io.BytesIO()
    np.savez(buf, **{"M205/cells": idx, "M205/V": Q, "M205/f": f * area[idx]})
    comparison = json.dumps({"shape_only": {"primary": {"chi2": alone(tot[np.ix_(idx, idx)], x)}, "secondary": {"chi2_plain": alone(sum(dens.values()), f)}}}).encode()
    S.read_verified = lambda path, digest: {"projection.npz": buf.getvalue(), "comparison.json": comparison}.get(Path(path).name, b"")
    d = f - x
    k3 = {"full_distance": rho0 * float(d @ np.linalg.solve(sum(dens.values()) + tot[np.ix_(idx, idx)], d))}
    S.subprocess = types.SimpleNamespace(run=lambda *a, **k: types.SimpleNamespace(stdout=json.dumps(k3).encode()))
    S.BLOCKS = {k: hashlib.sha256(np.ascontiguousarray(v, "<f8").tobytes()).hexdigest() for k, v in b.items()}
    S.shared_fail.clear(), S.gates_C.clear()
    S.RHOS = np.arange(11) / 10.0
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        np.savez(t / "b.npz", **b)
        (t / "rho0.json").write_text(json.dumps(k3))
        sys.argv = ["x", "--blocks", str(t / "b.npz"), "--rho0", str(t / "rho0.json"), "--out-tsv", str(t / "o.tsv")]
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                S.main()
            except SystemExit as e:
                rc = e.code
        rows = [r.split("\t") for r in (t / "o.tsv").read_text().splitlines()[1:]] if (t / "o.tsv").exists() else []
    return rc, out.getvalue(), rows


uproot.open = lambda _: FILE
rc, text, rows = run()
assert rc == 0, text[-3000:]
assert {r[0] for r in rows} == {"B", "C", "C10", "Bp", "Cp"} and {r[1] for r in rows} == {"pub"} and len(rows) == 5 * 2 * 11, len(rows)
# the headline number of C at rho = 0.5, by explicit algebra
half = lambda m: (lambda s, w, u: (s[:, None] * u * np.sqrt(np.where(w > L.tau(205) * w.max(), w, 0))) @ u.T)(
    np.sqrt(np.diag(m)), *np.linalg.eigh(m / np.sqrt(np.outer(np.diag(m), np.diag(m)))))
a, V205, Q205 = area[idx], tot[np.ix_(idx, idx)], sum(dens.values())
jac = lambda at: (np.diag(a) - np.outer(a * at, a) / (a @ at)) / (a @ at)
d = (f * a / (f @ a) - x * a / (x @ a))[1:]


def shape_at(rho, syst):
    K = half(dens["C_stat"]) @ half(vs).T + half(syst) @ half(V205 - vs).T
    M = jac(f) @ Q205 @ jac(f).T + jac(x) @ V205 @ jac(x).T - rho * (jac(f) @ K @ jac(x).T + jac(x) @ K.T @ jac(f).T)
    return float(d @ np.linalg.solve(M[1:, 1:], d))


for fam, syst in (("C", dens["syst"]), ("Cp", dens["syst"] + dens["C_model"] + dens["C_resp"] + dens["inflation"])):
    got = next(float(r[9]) for r in rows if r[0] == fam and float(r[2]) == 1e-15 and r[3] == "0.500")
    assert abs(got / shape_at(0.5, syst) - 1) < 1e-7, (fam, got, shape_at(0.5, syst))
rc, text, rows = run(rho0=1.01)
assert rc == 2 and not rows and "K3" in text                       # a wrong bound value stops the scan before any rho > 0


def swap(b):
    b["C_model"] = b["C_model"] * 1.001


rc, text, rows = run(change=swap)
assert rc == 0 and {r[0] for r in rows} == {"B", "Bp"} and "under family B only" in text      # blocks that miss the total: C is out, B goes on
print("PASS: end to end on made-up numbers; C and C' at rho = 0.5 agree with explicit algebra; a wrong rho = 0 value stops; wrong blocks remove C")
