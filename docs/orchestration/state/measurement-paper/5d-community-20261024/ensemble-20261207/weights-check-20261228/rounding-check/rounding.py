"""Can rounding to single precision explain D and F of check_strict.py in the 205 muon bins? By review, 29 December 2026.
  rounding.py sim  INPUTS OUT.json [tries]     simulated tries; reads no comparison between the two results
  rounding.py seen INPUTS OUT.json             only once OUT.json is there: the seen D and F, and the director's rule
Model. A fine cell c has the cross section Q_c, kept in double precision; the packed factor is Q_c / sum of the packed weights. A bin i gets Q_c S_ci / S_c.
With errors e on the weights, dX_i = sum_c phi_c (E_ci - S_ci/S_c E_c): zero in a bin that cuts no cell. Flux and interaction also hold the events outside the
fine grid, each with weight x factor of its pt row, so there every bin gets phi E directly. e: uniform within half a step of single precision of the packed central
weight, independent for each event and unfolding. Other unfoldings: the central one's RELATIVE error of the bin, times their own X (main), or the absolute one (variant)."""
import json, sys, time, hashlib
from pathlib import Path
import h5py, numpy as np
mode, R, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]); T0 = time.time()
k = json.loads((R / "constants.json").read_text()); z = dict(np.load(R / "results/theirs/pt_pz.npz")); ours = dict(np.load(R / "comparison/pt_pz.npz")); b = ours["bins"]; n = z["f"].size
row = {str(x): i for i, x in enumerate(z["names"])}; X = z["X"][:, b]; f = ours["f"]; tot = np.sqrt(np.diag(ours["V_total"])); o = np.outer(tot, tot)
g = k["groups"]; fw = np.array(k["flux_weights"]); fw = fw / fw.sum()
def band(x, w=None):
    w = np.full(len(x), 1 / len(x)) if w is None else w; d = x - w @ x; return (d.T * w) @ d
I = {q: [row[m] for m in ms] for q, ms in g["interaction"].items()}; F = [row[m] for m in g["flux"]["Flux"]]; ref = row[g["shape_reference"]]; S = [row[m] for m in g["starting_shape"]]
def shape(x, xr): s = x / xr - 1; return s.T @ s * np.outer(f, f)
if mode == "sim":
    tries = int(sys.argv[4]) if len(sys.argv) > 4 else 400; assert not OUT.exists()
    with h5py.File(R / "events.h5") as h: cell, pt, pz = h["cell"][:], h["pt"][:].astype(float), h["pz"][:].astype(float)
    with h5py.File(R / "central.h5") as h: w32 = h["central"][:]
    def bin_of(x, e): i = np.searchsorted(e, x, side="right") - 1; i[x == e[-1]] = e.size - 2; i[i > e.size - 2] = -1; return i
    ip, iz = bin_of(pt, z["edges_pt"]), bin_of(pz, z["edges_pz"]); num = np.where((ip >= 0) & (iz >= 0), ip * (z["edges_pz"].size - 1) + iz, -1)
    fine = bin_of(pt, np.array(k["pt_edges_fine"])); phi = np.array(k["factor_by_pt"])[fine]; half = np.spacing(np.abs(w32)).astype(float) / 2; w = w32.astype(float); on = cell >= 0
    xc = np.bincount(num[on & (num >= 0)], (w * phi)[on & (num >= 0)], minlength=n)[b]; fc = np.bincount(num[num >= 0], (w * phi)[num >= 0], minlength=n)[b]
    print("setup: my f against the packed result's f", float(np.abs(fc / z["f"][b] - 1).max()), "| my fine-grid central against its X", float(np.abs(xc / X[row["central"]] - 1).max()))
    # which cells are cut
    order = np.argsort(cell, kind="stable"); lo = np.full(65856, 10**6); hi = np.full(65856, -10**6); np.minimum.at(lo, cell[on], num[on]); np.maximum.at(hi, cell[on], num[on]); cut = lo < hi
    ev = np.flatnonzero(on & np.where(on, cut[cell], False)); key = cell[ev].astype(np.int64) * (n + 1) + num[ev] + 1; pairs, pi = np.unique(key, return_inverse=True)
    pc, pb = pairs // (n + 1), pairs % (n + 1) - 1; uc, ci = np.unique(pc, return_inverse=True); sw = np.bincount(pi, w[ev]); share = sw / np.bincount(ci, sw)[ci]; cnt = np.bincount(pi)
    pf = np.zeros(pairs.size); pf[pi] = phi[ev]; var = np.bincount(pi, half[ev] ** 2 / 3); pos = np.full(n + 1, -1); pos[b] = np.arange(b.size)
    cutbins = np.unique(pos[pb[pb >= 0]]); cutbins = cutbins[cutbins >= 0]; iscut = np.zeros(b.size, bool); iscut[cutbins] = True
    print("cut cells", uc.size, "| pairs", pairs.size, "| events in them", ev.size, "| of", b.size, "bins", iscut.sum(), "cut a cell,", (~iscut).sum(), "don't", "| the package's own share_cut agrees", bool(np.array_equal(iscut, z["share_cut_cells"][b] > 0)))
    use = (pb >= 0) & (pos[pb] >= 0)
    import scipy.sparse as sp
    P = pairs.size; A = sp.csr_matrix((pf[use], (pos[pb[use]], np.flatnonzero(use))), (b.size, P)); C = sp.csr_matrix((np.ones(P), (ci, np.arange(P))), (uc.size, P))
    B = sp.csr_matrix((pf[use] * share[use], (pos[pb[use]], ci[use])), (b.size, uc.size)); M = (A - B @ C).tocsr()       # bins x pairs
    offe = np.flatnonzero(~on & (num >= 0)); offe = offe[pos[num[offe]] >= 0]; ob = pos[num[offe]]; oa = phi[offe] * half[offe]
    print("events outside the fine grid", offe.size, "| their largest share", float((1 - xc / fc).max()))
    few = cnt < 12; fe = np.flatnonzero(few[pi]); fp, fh = pi[fe], half[ev][fe]; sd = np.sqrt(var) * ~few
    Few = sp.csr_matrix((fh, (fp, np.arange(fe.size))), (P, fe.size)); osd = np.sqrt(np.bincount(ob, oa ** 2 / 3, b.size)); on_few = np.bincount(ob, minlength=b.size) < 12
    oe = np.flatnonzero(on_few[ob]); Off = sp.csr_matrix((oa[oe], (ob[oe], np.arange(oe.size))), (b.size, oe.size))
    print("pairs with fewer than 12 events", int(few.sum()), "| of", P, "(their events are drawn one by one)", f"[{time.time()-T0:.0f} s]", flush=True)
    rng = np.random.default_rng(20261229)
    def cut_err(m): return M @ (rng.standard_normal((P, m)) * sd[:, None] + Few @ rng.uniform(-1, 1, (fe.size, m)))
    def off_err(m): return rng.standard_normal((b.size, m)) * (osd * ~on_few)[:, None] + Off @ rng.uniform(-1, 1, (oe.size, m))
    # check of the sums against 12 direct draws of every event
    d = np.zeros((100, b.size)); ph = phi[ev]; un = pb[pi]; ok = (un >= 0) & (pos[un] >= 0)
    for i in range(100):
        e = half[ev] * rng.uniform(-1, 1, ev.size); E = np.bincount(pi, e); d[i] = np.bincount(pos[pb[use]], pf[use] * (E - share * np.bincount(ci, E)[ci])[use], b.size)
    th = np.sqrt(np.asarray(M.power(2) @ var)); print("100 direct draws of every event: mean square over the variance of the short way", float(np.mean((d[:, iscut] / th[iscut]) ** 2)), "should be 1 +-", round(float(np.std(np.mean((d[:, iscut] / th[iscut]) ** 2, axis=1)) / 10), 3))
    allu = sorted({*S, ref, *F, *(i for v in I.values() for i in v)}); at = {u: j for j, u in enumerate(allu)}; own = np.array([u in set(F) | {i for v in I.values() for i in v} for u in allu])
    X0 = X[allu]; V0 = {q: band(X[v]) for q, v in I.items()}; VF0 = band(X[F], fw); SH0 = shape(X[S], X[ref]); res = {v: [] for v in ("main", "absolute", "no events outside the grid")}; un109 = {v: [] for v in res}
    for t in range(tries):
        c, of = cut_err(len(allu)).T, off_err(len(allu)).T
        for v in res:
            e = c + (of * own[:, None] if v != "no events outside the grid" else 0); base = np.where(own[:, None], fc, xc)
            Y = X0 + (e if v == "absolute" else e / base * X0); y = lambda us: Y[[at[u] for u in us]]
            di = {q: (band(y(us)) - V0[q]) for q, us in I.items()}; df = band(y(F), fw) - VF0; ds = shape(y(S), y([ref])[0]) - SH0; si = sum(di.values()); tt = si + df + ds
            m = lambda a: float(np.abs(a / o).max()); dg = lambda a: float((np.abs(np.diag(a)) / tot ** 2).max())
            res[v].append((dg(ds), max(dg(si), *(m(a) for a in di.values())), max(dg(df), m(df)), m(tt)))
            u = np.ix_(~iscut, ~iscut); un109[v].append(max(float(np.abs((a / o)[u]).max()) for a in (ds, df, tt, si, *di.values())))
        if t == 0: print(f"one try [{time.time()-T0:.0f} s]", flush=True)
    names = ("starting_shape", "interaction", "flux", "F"); rec = {"tries": tries, "program": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "iscut": iscut.tolist()}
    for v in res:
        a = np.array(res[v]); rec[v] = {q: {"p1": float(np.percentile(a[:, j], 1)), "p50": float(np.median(a[:, j])), "p99": float(np.percentile(a[:, j], 99))} for j, q in enumerate(names)}
        rec[v]["bins without a cut, largest of all tries"] = max(un109[v]); print(v, json.dumps(rec[v]))
    OUT.write_text(json.dumps(rec, indent=1)); print(f"written before any comparison [{time.time()-T0:.0f} s]")
else:
    rec = json.loads(OUT.read_text()); iscut = np.array(rec["iscut"]); mb = np.load(R / "refs/muon_blocks.npz"); at = np.ix_(b, b); m = lambda a: float(np.abs(a).max())
    D = {}; sg = lambda s: (np.diag(z["V_" + s])[b] - ours["sigma_" + s] ** 2) / tot ** 2
    di = {q: (band(X[v]) - mb["M205/C_band_" + q]) / o for q, v in I.items()}; df = (band(X[F], fw) - mb["M205/C_band_Flux"]) / o
    T1, T2 = (z["V_total"][at] - ours["V_total"]) / o, (z["V_without_scaling"][at] - ours["V_without_scaling"]) / o
    own = m((sum(band(X[v]) for v in I.values()) - z["V_interaction"][at]) / o)
    D = {"starting_shape": m(sg("starting_shape")), "interaction": max(m(sg("interaction")), own, *(m(a) for a in di.values())), "flux": max(m(sg("flux")), m(df)), "F total": m(T1), "F without the scaling": m(T2)}
    u = np.ix_(~iscut, ~iscut); flat = {s[6:]: m(sg(s[6:])[~iscut]) for s in ours if s.startswith("sigma_")}; hold = {"bands": max(m(a[u]) for a in [*di.values(), df]), "totals": max(m(T1[u]), m(T2[u])), "diagonals": max(flat.values())}
    allok = True
    for q, s in D.items():
        p = rec["main"][q.split()[0]]; good = p["p1"] / 2 <= s <= 2 * p["p99"]; allok &= good or q == "flux"; print(f"{q}: seen {s:.2e}; allowed {p['p1']/2:.2e} to {2*p['p99']:.2e}; median {p['p50']:.2e}:", "in" if good else "OUT", "(flux isn't in the rule)" if q == "flux" else "")
    print("bins that cut no cell:", int((~iscut).sum()), {a: f"{x:.1e}" for a, x in hold.items()}, "all under 1e-9:", max(hold.values()) <= 1e-9); w = np.unravel_index(np.abs(T1).argmax(), T1.shape); print("largest F stands in bins that", ["don't cut", "cut"][int(iscut[w[0]])], ["don't cut", "cut"][int(iscut[w[1]])])
    print("RULE:", "rounding explains it" if allok and max(hold.values()) <= 1e-9 else "NOT explained")
