"""check_strict.py on results made backwards from the references themselves: they pass, and each planted fault is noticed.
python3 test_strict.py CONSTANTS.json COMPARISON REFS"""
import json, sys
from pathlib import Path
import numpy as np
import check_strict as c

K, COMP, REFS = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3])
R = {n: np.load(REFS / n) for n in c.PINS}
rng = np.random.default_rng(1)


def members(C, n, w=None):
    """n rows of deviations whose weighted, mean-centred covariance is C."""
    w = np.full(n, 1 / n) if w is None else np.asarray(w, float) / np.sum(w)
    v, U = np.linalg.eigh(C / np.outer(d := np.sqrt(np.diag(C)) + (np.diag(C) == 0), d))
    r = min(n - 1, len(C))
    v, U = np.clip(v[-r:], 0, None), U[:, -r:]
    Q = np.linalg.qr(np.column_stack([np.sqrt(w), rng.normal(size=(n, r))]))[0][:, 1:]
    return (Q / np.sqrt(w)[:, None]) @ (np.sqrt(v)[:, None] * U.T) * d


def theirs(name):
    o = dict(np.load(COMP / f"{name}.npz")); b, f, n = o["bins"], o["f"], o["bins"].size
    muon = name in c.MUON
    g = R["p.npz"][f"{c.MUON[name]}/g"] if muon else f
    s = f / g
    X, V = {"central": g}, {}
    a, r = R["hm_assembly.npz"], R["hm_cresp.npz"]
    for t in ("flux", "interaction", "detector", "shifted_kinematics", "response"):
        own = t in ("flux", "interaction")
        for i, (q, ms) in enumerate(K["groups"][t].items()):
            if name == "sixteen": C = r["C_resp_" + q] if t == "response" else a[("C_lat_" if t == "shifted_kinematics" else "C_band_") + q]
            elif muon and own: C = R["muon_blocks.npz"][f"{c.MUON[name]}/C_band_{q}"]
            else: C = np.outer(x := o["sigma_" + t] * (i == 0), x)
            D = members(C, len(ms), K["flux_weights"] if t == "flux" else None) / (1 if own else s)
            for m, d in zip(ms, D): X[m] = g + d
            V[t] = V.get(t, 0) + C
    st = R["p.npz"]["M205/X_stat"] / s if name == "pt_pz" else a["X_stat"] if name == "sixteen" else None
    for i, m in enumerate(K["groups"]["statistics"]): X[m] = g if st is None else st[i]
    V["statistics"] = np.outer(o["sigma_statistics"], o["sigma_statistics"]) if st is None else np.cov(st * s, rowvar=False, ddof=1)
    V["normalization"] = .014 ** 2 * np.outer(f, f)
    V["starting_shape"] = a["C_model_abs"] if name == "sixteen" else np.outer(o["sigma_starting_shape"], o["sigma_starting_shape"])
    V["run_periods"] = o["V_without_scaling"] - sum(V.values())
    V["scaling"] = o["V_total"] - o["V_without_scaling"]
    for m in (K["groups"]["shape_reference"], *K["groups"]["starting_shape"], *(f"{p}_{q}" for p in ("period", "truth") for q in K["period_exposure"])): X[m] = g
    N = b.max() + 2
    big = lambda M: (lambda Z: (Z.__setitem__(np.ix_(b, b), M), Z)[1])(np.full((N, N), np.nan))
    wide = lambda x: (lambda Z: (Z.__setitem__((..., b), x), Z)[1])(np.full((*np.shape(x)[:-1], N), np.nan))
    names = sorted(X)
    return {"f": wide(f), "V_total": big(o["V_total"]), "V_without_scaling": big(o["V_without_scaling"]), **{f"V_{t}": big(M) for t, M in V.items()},
            "names": np.array(names), "X": wide(np.array([X[m] for m in names]))}, o


def judged(name, z, o):
    k = c.Check(); c.one(name, z, K, o, R, k); return k


def planted(name, z, o):
    i = {n: j for j, n in enumerate(z["names"])}; b = o["bins"]
    def copy(**new): return {**z, **new}
    def x(change): X = z["X"].copy(); change(X); return copy(X=X)
    swap = lambda p, q: x(lambda X: X.__setitem__([i[p], i[q]], X[[i[q], i[p]]]))
    up = lambda key, d: copy(**{key: z[key] * (1 + d)})
    yield "central value 1e-9 higher", up("f", 1e-9)
    yield "total 1e-7 higher", up("V_total", 1e-7)
    yield "scaling left out", copy(V_total=z["V_without_scaling"])
    for t in ("statistics", "flux", "interaction", "detector", "shifted_kinematics", "response", "normalization", "starting_shape", "run_periods", "scaling"):
        yield f"{t} left out", up(f"V_{t}", -1)
    yield "flux and one interaction unfolding swapped", swap("Flux_3", K["groups"]["interaction"]["MaRES"][0])
    if name in ("pt_pz", "sixteen"):
        yield "two replicas swapped", swap("stat_5", "stat_6")
        yield "one replica 1e-9 higher", x(lambda X: X.__setitem__(i["stat_7"], X[i["stat_7"]] * (1 + 1e-9)))
    if name in c.MUON and np.abs(o["f"] / z["X"][i["central"]][b] - 1).max() > 1e-6:
        yield "the 2,801 events left out", copy(f=z["X"][i["central"]])
    yield "an uncertainty that isn't a number", copy(V_response=np.full_like(z["V_response"], np.nan))


missed = 0
whole = c.Check()
for name in c.NAMES:
    z, o = theirs(name)
    k = judged(name, z, o)
    c.one(name, z, K, o, R, whole)
    n = 0
    for what, y in planted(name, z, o):
        n += 1
        if not judged(name, y, o).bad:
            missed += 1; print("MISSED", name, what)
    print(name, "passes" if not k.bad else k.bad[:6], f"{n} faults", flush=True)
c.report(whole)
print("missed:", missed)
sys.exit(bool(missed or whole.bad))
