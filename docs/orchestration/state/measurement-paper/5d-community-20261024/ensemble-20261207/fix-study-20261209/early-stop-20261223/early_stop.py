"""Does the L-BFGS stop at tol 1e-10 matter? Each fit as the study sets it, then Newton steps to the minimum of the same objective.
early_stop.py REPO N C,..  : synthetic rows of smooth_timing.py in its ratio, lam = c N."""
import sys, time
from pathlib import Path
import numpy as np
from scipy.special import expit
R = Path(sys.argv[1]); sys.path[:0] = [str(R / "nd-unfolding"), str(R / "2d-unfolding")]
import smooth_timing as st, spl_refine as sp, srff_refine as sr
N = int(sys.argv[2]); no = round(N * st.N_OBS / (st.N_OBS + st.N_TMPL)); feat, s, tm = st.synthetic(no, N - no, 7)
if len(sys.argv) > 4:      # hard: half the rows are template, wide weights, a sharp oscillating boundary, long tails
    r = np.random.default_rng(11); k = N // 2; o = r.standard_t(4, (N - k, 5)); tm = r.standard_t(4, (k, 5)) * 0.8 + 0.5
    feat = np.concatenate([o, tm]); s = np.concatenate([np.ones(N - k), -r.lognormal(-0.7, 1.0, k)]); s = np.where((np.sin(3 * feat[:, 0] * feat[:, 1]) > 0.6) & (s > 0), 0.2 * s, s)
sp._require_overlap = lambda *a, **k: None; sr._check_overlap = lambda *a, **k: None
v = np.abs(s) / np.abs(s).mean(); y = np.where(s > 0, 1.0, -1.0)
got = {}
def cap(mod):
    o = mod.minimize
    def f(*a, **k):
        r = o(*a, **k); got["r"] = r; return r
    mod.minimize = f
cap(sp); cap(sr)
def newton(X, b, pen):
    for it in range(30):
        e = X @ b; p = expit(-y * e); g = X.T @ (-y * v * p) + pen * b
        q = v * p * (1 - p); H = (X * q[:, None]).T @ X; H[np.diag_indices_from(H)] += pen
        d = np.linalg.solve(H, g); b = b - d
        if np.abs(X @ d).max() < 1e-11: break
    return b, it
print("model       c      N       nit  max|grad|/N  excess/N    max|dlogit|  max|dg|   sum|dw|/sum|w|  net shift/net  message")
for c in map(float, sys.argv[3].split(",")):
    for D in (0, 64, 256):
        lam = c * N; t = time.time()
        if D == 0:
            ak, pk = sp.template_knots(tm, 8), sp.template_knots(tm, 4)
            w, g, _ = sp.refine_stay_positive_spl(feat, s, axis_knots=ak, pair_knots=pk, lam=lam, threads=1, tol=st.TOL, max_iter=st.MAX_ITER)
            X = sp._design_matrix(feat, ak, pk); pen = np.full(X.shape[1], lam); pen[0] = 0
        else:
            fr, ph = sr.draw_frequencies(5, D, st.SEED); m, sd = tm.mean(0), tm.std(0)
            w, g, _ = sr.refine_stay_positive_srff(feat, s, mean=m, sd=sd, freq=fr, phase=ph, lam=lam, threads=1, tol=st.TOL, max_iter=st.MAX_ITER)
            X = np.column_stack([np.sqrt(2 / D) * np.cos((feat - m) / sd @ fr.T + ph), np.ones(N)]); pen = np.full(D + 1, lam); pen[-1] = 0
        r = got["r"]; b, it = newton(X, r.x.copy(), pen)
        f = lambda b: (v @ np.logaddexp(0, -y * (X @ b)) + 0.5 * (pen * b) @ b)
        e = X @ b; g2 = np.clip(expit(e), 1e-6, 1 - 1e-6); w2 = np.abs(s) * np.maximum(0, 2 * g2 - 1)
        print(f"{'SPL' if D == 0 else 'RFF%d' % D:7s} {c:7.0e} {N:8d} {r.nit:5d}  {np.abs(r.jac).max()/N:9.2e}  {(f(r.x)-f(b))/N:9.2e}  {np.abs(X @ (r.x-b)).max():9.2e}  {np.abs(g-g2).max():9.2e}  {np.abs(w-w2).sum()/np.abs(w2).sum():9.2e}  {abs(w.sum()-w2.sum())/w2.sum():9.2e}  {str(r.message)[:45]}  {time.time()-t:.0f}s", flush=True)
