import json, sys, hashlib
import numpy as np
S = sys.argv[1]
B, SEED = 2000, 20261128
def cellstats(E, xt):
    n = E.shape[0]
    b = E.mean(0); s2 = E.var(0, ddof=1); mse = (E**2).mean(0)
    return dict(b_rel=100*b/np.abs(xt), sd_rel=100*np.sqrt(s2)/np.abs(xt), rmse_rel=100*np.sqrt(mse)/np.abs(xt),
                b2_unb_rel2=(b**2 - s2/n)/xt**2*1e4, s2_rel2=s2/xt**2*1e4, mse_rel2=mse/xt**2*1e4,
                se_b_rel=100*np.sqrt(s2/n)/np.abs(xt),
                se_s2_rel2=np.sqrt(((E-b)**4).mean(0) - s2**2*(n-3)/(n-1))/np.sqrt(n)/xt**2*1e4,
                se_mse_rel2=(E**2).std(0, ddof=1)/np.sqrt(n)/xt**2*1e4)
def headline(Es, xt):
    st = {k: cellstats(E, xt) for k, E in Es.items()}
    h = {}
    for k, s in st.items():
        h[k] = dict(med_abs_bias_pct=np.median(np.abs(s["b_rel"])), med_sd_pct=np.median(s["sd_rel"]),
                    med_rmse_pct=np.median(s["rmse_rel"]),
                    med_bias2_share_of_mse=np.median(np.clip(s["b2_unb_rel2"], 0, None)/s["mse_rel2"]))
    for k in ("IBU5", "IBU10"):
        h[k+"/OF"] = dict(med_sd_ratio=np.median(st[k]["sd_rel"]/st["OF"]["sd_rel"]),
                          med_mse_ratio=np.median(st[k]["mse_rel2"]/st["OF"]["mse_rel2"]),
                          cells_mse_smaller=int(np.sum(st[k]["mse_rel2"] < st["OF"]["mse_rel2"])),
                          cells_sd_smaller=int(np.sum(st[k]["sd_rel"] < st["OF"]["sd_rel"])),
                          cells_absbias_smaller=int(np.sum(np.abs(st[k]["b_rel"]) < np.abs(st["OF"]["b_rel"]))))
    return st, h
out = {}
for t in ("G18", "AR23"):
    f = f"{S}/ibub_{t}_errors.npz"
    z = np.load(f, allow_pickle=False)
    Es = {"OF": z["E_of"], "IBU5": z["E_ibu5"], "IBU10": z["E_ibu10"]}
    xt = z["x_true"].mean(0)
    assert np.allclose(z["x_of"] - z["x_true"], z["E_of"], rtol=0, atol=0), "E_of != x_of - x_true"
    st, h = headline(Es, xt)
    rd = json.load(open(f"{S}/ibub_{t}.json"))
    ctrl = {}
    for K, k in (("K5", "IBU5"), ("K10", "IBU10")):
        sm = rd["readings"][K]["summary"]
        ctrl[K] = dict(IBU=(h[k]["med_abs_bias_pct"], sm["IBU"]["median_abs_rel_pct"]),
                       OF=(h["OF"]["med_abs_bias_pct"], sm["OF"]["median_abs_rel_pct"]),
                       ncells=(h[k+"/OF"]["cells_absbias_smaller"], sm["cells_ibu_smaller_abs_bias"]))
    rng = np.random.default_rng(SEED); n = xt.size and Es["OF"].shape[0]
    boots = []
    for _ in range(B):
        idx = rng.integers(0, n, n)
        _, hb = headline({k: E[idx] for k, E in Es.items()}, z["x_true"][idx].mean(0))
        boots.append(hb)
    se = {g: {q: float(np.std([bb[g][q] for bb in boots], ddof=1)) for q in h[g]} for g in h}
    out[t] = dict(npz_sha256=hashlib.sha256(open(f, "rb").read()).hexdigest(), n_toys=int(n), n_cells=int(xt.size),
                  headline={g: {q: float(v) for q, v in d.items()} for g, d in h.items()}, boot_se=se,
                  control_vs_readout={K: {q: [float(a), float(b)] for q, (a, b) in d.items()} for K, d in ctrl.items()},
                  per_cell_se_median={k: {q: float(np.median(s[q])) for q in ("se_b_rel", "se_s2_rel2", "se_mse_rel2")}
                                      for k, s in st.items()})
json.dump(out, sys.stdout, indent=1)
