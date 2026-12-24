"""Made-up data only. How much bias does the ridge penalty alone leave in C2's and C3''s fits, as a function of c?
Every point x carries its expected weights: +d(x) (signal and background) and -b(x) (template), so there is no noise.
Bias = refined / true signal - 1 in 7 x 6 cells of axes 3 and 5, as in the EW cells. lambda = c * N_rows, as declared."""
import sys, time
import numpy as np
from scipy.optimize import minimize
import spl_refine as S, srff_refine as R
rng = np.random.default_rng(int(sys.argv[2]) if len(sys.argv) > 2 else 7)
steep = float(sys.argv[1]); n = 100000
# five correlated, skewed coordinates
z = rng.standard_normal((n, 5)) @ np.linalg.cholesky(0.35 * np.ones((5, 5)) + 0.65 * np.eye(5)).T
x = np.column_stack([np.exp(0.5 * z[:, 0]), 4 + 2 * np.exp(0.5 * z[:, 1]), np.exp(0.9 * z[:, 2] - 1), np.exp(0.5 * z[:, 3]), 0.9 + np.exp(0.5 * z[:, 4])])
# background share: 3% to 60%, smooth, with a rise at one end of axes 3 and 5 and a product term
u = steep * (0.8 * z[:, 2] + 0.6 * z[:, 4] - 0.5 * z[:, 0] + 0.35 * z[:, 2] * z[:, 4] + 0.5 * np.tanh(2 * z[:, 3]))
share = 0.03 + 0.57 / (1 + np.exp(-(u - 1.6)))
d, b = np.ones(n), share          # d = signal + background = 1, b = share
true = d - b
q = lambda k, m: np.searchsorted(np.quantile(x[:, k], np.linspace(0, 1, m + 1))[1:-1], x[:, k])
cell = q(2, 7) * 6 + q(4, 6)
m = (d.sum() + b.sum()) / (2 * n); vd, vb = d / m, b / m; N = 2 * n
def objective(p, A, lam, ic):
    f = A @ p; s = np.delete(p, ic)
    e = 1 / (1 + np.exp(-f))
    loss = vd @ np.logaddexp(0, -f) + vb @ np.logaddexp(0, f) + lam / 2 * (s @ s)
    g = A.T @ (-vd * (1 - e) + vb * e); t = lam * p; t[ic] = 0
    return loss, g + t
def newton(A, lam, ic, p):
    P = lam * np.ones(A.shape[1]); P[ic] = 0
    for _ in range(60):
        l, g = objective(p, A, lam, ic); e = 1 / (1 + np.exp(-(A @ p)))
        H = (A * ((vd + vb) * e * (1 - e))[:, None]).T @ A; H[np.diag_indices_from(H)] += P
        step = np.linalg.solve(H, g); t = 1.0
        while objective(p - t * step, A, lam, ic)[0] > l and t > 1e-8: t /= 2
        p = p - t * step
        if step @ g < 1e-9: break
    return p
def bias(p, A):
    g = np.clip(1 / (1 + np.exp(-(A @ p))), 1e-6, 1 - 1e-6)
    w = (d + b) * np.maximum(0, 2 * g - 1)
    r = np.abs(np.bincount(cell, w, 42) / np.bincount(cell, true, 42) - 1) * 100
    return np.median(r), r.max()
print(f"steep {steep}: background share {share.min():.3f} to {share.max():.3f}, mean {share.mean():.3f}")
A3 = S._design_matrix(x, S.template_knots(x, 8), S.template_knots(x, 4))
mean, sd = np.average(x, axis=0), x.std(0)
designs = {"C3'": (A3, 0)}
for D in (64, 256):
    f, ph = R.draw_frequencies(5, D, 1042)
    designs[f"C2 D{D}"] = (np.column_stack([np.sqrt(2 / D) * np.cos((x - mean) / sd @ f.T + ph), np.ones(n)]), D)
for name, (A, ic) in designs.items():
    p = np.zeros(A.shape[1])
    for c in (1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8):
        lam = c * N; p = newton(A, lam, ic, p); t = time.time()
        r = minimize(objective, np.zeros(A.shape[1]), args=(A, lam, ic), method="L-BFGS-B", jac=True, options={"ftol": 1e-10, "gtol": 1e-10, "maxiter": 3000})
        a, l = bias(p, A), bias(r.x, A)
        print(f"{name:8s} c {c:.0e}: exact minimum median {a[0]:7.3f}% largest {a[1]:7.3f}% | L-BFGS as pinned {l[0]:7.3f}% {l[1]:7.3f}%, {r.nit} iterations, {'ok' if r.success else 'NO'}", flush=True)
