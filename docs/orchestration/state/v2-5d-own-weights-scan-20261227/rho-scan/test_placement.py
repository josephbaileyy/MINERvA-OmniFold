"""placement.py on made-up numbers. The 50-digit part is tested on small matrices, and replaced by double precision in the end-to-end run (the size 205
would take minutes)."""
import io
import sys
from contextlib import redirect_stdout
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import placement as P  # noqa: E402

S, L = P.S, P.L
rng = np.random.default_rng(5)


def cov(n, rank, size):
    a = rng.standard_normal((n, rank)) * size / np.sqrt(rank)
    return a @ a.T


# --- 50 digits: eigenvalues over 30 orders of magnitude, a cluster at zero included
n = 12
with localcontext() as ctx:
    ctx.prec = 50
    o = P.eigh50(P.dec(cov(n, 30, 1.0)))[1]                    # an orthogonal matrix in 50 digits
    true = [Decimal(10) ** -k for k in (0, 1, 3, 6, 9, 12, 16, 16, 20, 25, 30)] + [Decimal(0)]
    m = (o * np.array(true, dtype=object)).dot(o.T)
    lam, u = P.eigh50((m + m.T) / 2)
    assert max(abs(p - q) for p, q in zip(sorted(lam), sorted(true))) < Decimal("1e-44")
    assert max(abs(v) for v in (u.T.dot(u) - P.dec(np.eye(n))).ravel()) < Decimal("1e-44")
# --- factors and the shape distance against the double-precision library, well conditioned; then truncation
n = 14
qs, qy, vs, vy = cov(n, 60, .04), cov(n, 5, .1), cov(n, 60, .05), cov(n, 5, .1)
q, v = qs + qy + cov(n, 40, .02), vs + vy
x, w = rng.uniform(1, 3, n), rng.uniform(.5, 2, n)
e = x * (1 + .05 * rng.standard_normal(n))
F = P.Fifty(q, v, vs, vy, qs, qy, e, x, w)
assert (F.zeros["Q_syst"], F.zeros["V_syst"], F.zeros["Q"]) == (n - 5, n - 5, 0), F.zeros
B, y = L.complement_basis(w), None
y = B.T @ (L.shape(e, w) - L.shape(x, w))
J = {"JE": L.jac(e, w), "JP": L.jac(x, w)}
for fam, k0 in (("B", L.k0_B(q, v)), ("C", L.k0_C(qs, qy, vs, vy))):
    assert np.allclose(F.k0[fam].astype(float), k0, rtol=0, atol=1e-13)
    for place, js in P.PLACES.items():
        for k in (0, 3, 10):
            _, _, o = L.quad(B.T @ L.assemble_shape(*(J[j] for j in js), q, v, k0, k / 10) @ B, y, (1e-15,), n - 1)
            T, r, forms = F.shape(place, fam, Decimal(k) / 10, 1e-15)
            assert r == o[0][1] == n - 1 and abs(T / o[0][0] - 1) < 1e-8 and forms < 1e-30, (fam, place, k, T, o, forms)
M = B.T @ L.assemble_shape(J["JE"], J["JP"], q, v, L.k0_B(q, v), .3) @ B
cut = float(np.sqrt(np.prod(np.linalg.eigvalsh(M)[[2, 3]]))) / np.linalg.eigvalsh(M).max()             # a cutoff that removes three modes
(T, r, _), o = F.shape("declared", "B", Decimal(3) / 10, cut), L.quad(M, y, (cut,), n - 1)[2][0]
assert r == o[1] == n - 4 and abs(T / o[0] - 1) < 1e-8, (T, r, o)
# --- the points
S.RHOS = np.arange(11) / 10
row = lambda *k: np.isin(np.arange(11), k)
assert P.edges([row(*range(11)), row()]) == [0, 1, 9, 10]
assert P.edges([row(5, 6, 7, 8, 9, 10), row(0, 1, 2)]) == [0, 1, 2, 3, 4, 5, 9, 10]

# --- end to end, in the made-up world of test_rho_scan_139.py: the scan's main(), then this one on its output
src = (HERE / "test_rho_scan_139.py").read_text()
world = {"__file__": str(HERE / "test_rho_scan_139.py"), "__name__": "world"}
exec(src[:src.index("rc, text, rows = run()")], world)
scan_main, seen = S.main, {}


class Double:                                                  # stands in for Fifty
    zeros = {"Q": 0}

    def __init__(self, q, v, vs, vsy, qs, qy, e, x, a):
        self.k0, self.q, self.v = {"B": L.k0_B(q, v), "C": L.k0_C(qs, qy, vs, vsy)}, q, v
        self.J, self.B = {"JE": L.jac(e, a), "JP": L.jac(x, a)}, L.complement_basis(a)
        self.y = self.B.T @ (L.shape(e, a) - L.shape(x, a))

    def shape(self, place, fam, rho, cut):
        seen.setdefault("points", []).append((place, fam, float(rho)))
        o = L.quad(self.B.T @ L.assemble_shape(*(self.J[k] for k in P.PLACES[place]), self.q, self.v, self.k0[fam], float(rho)) @ self.B, self.y, (cut,), 204)[2][0]
        return o[0] * seen.get("off", 1.0), o[1], 0.0


def chained(spoil=None):
    def both():
        args, buf = list(sys.argv), io.StringIO()
        with redirect_stdout(buf):
            try:
                scan_main()
            except SystemExit as e:
                assert e.code == 0, buf.getvalue()[-2000:]
        t = Path(args[-1]).parent
        text = {"run": buf.getvalue(), "scan": Path(args[-1]).read_text()}
        if spoil:
            text = spoil(text)
        for k, s in text.items():
            (t / k).write_text(s)
        inner = S.from_head
        S.from_head = lambda p: (b"other" if spoil and spoil.__name__ == "pin" else text[Path(p).name].encode()) if Path(p).name in text else inner(p)
        S.shared_fail.clear(), S.gates_C.clear()
        seen["points"], seen["tsv"] = [], None
        sys.argv = ["placement.py", *args[1:7], "--run", str(t / "run"), "--scan", str(t / "scan"), "--out-tsv", str(t / "p.tsv")]
        try:
            P.main()
        finally:
            seen["tsv"] = [r.split("\t") for r in (t / "p.tsv").read_text().splitlines()[1:]] if (t / "p.tsv").exists() else None
        sys.exit(0)
    return both


P.Fifty = Double
weak = S.weak
S.weak = lambda ratio, k: True                                 # the made-up matrices are too well conditioned to have weak rows
S.main = chained()
rc, text, _ = world["run"]()
assert rc == 0 and "0 differ" in text and text.count("  as printed") == 4 and "RESULT: every edge is confirmed" in text, (rc, text[-3000:])
assert len(seen["tsv"]) == 3 * 2 * 2 * 11 and "EXPLORATORY" in text
at = {(r[0], r[1], r[2], r[3]): float(r[6]) for r in seen["tsv"]}
g = world                                                      # one value by explicit algebra: C, both Jacobians at X_pub, rho = 0.5
A, xx, ff = g["area"][g["idx"]], g["x"], g["f"]
K = L.factor_trunc(g["dens"]["C_stat"], L.tau(205))[0] @ L.factor_trunc(g["vs"], L.tau(205))[0].T
Qd, Vd = sum(g["dens"].values()), g["tot"][np.ix_(g["idx"], g["idx"])]
K = K + L.factor_trunc(g["dens"]["syst"], L.tau(205))[0] @ L.factor_trunc(Vd - g["vs"], L.tau(205))[0].T
jx = (np.diag(A) - np.outer(A * xx, A) / (A @ xx)) / (A @ xx)
dd = (ff * A / (ff @ A) - xx * A / (xx @ A))[1:]
want = float(dd @ np.linalg.solve((jx @ (Qd + Vd - .5 * (K + K.T)) @ jx.T)[1:, 1:], dd))
assert abs(at["both at X_pub", "C", "1e-15", "0.500"] / want - 1) < 1e-8, (at["both at X_pub", "C", "1e-15", "0.500"], want)
assert {p for p in seen["points"] if p[0] == "declared"} >= {("declared", f, r) for f in "BC" for r in (0.0, 1.0)}
seen["off"] = 1e-6                                             # a 50-digit value on the other side of the bar
rc, text, _ = world["run"]()
assert "NOT CONFIRMED" in text and "RESULT: every" not in text
seen["off"] = 1.0


def digit(t):
    lines = t["scan"].splitlines()
    k = next(i for i, r in enumerate(lines) if r.startswith("C\t") and "\t0.500\t" in r)
    w = lines[k].split("\t")
    w[9] = w[9][:-1] + str((int(w[9][-1]) + 1) % 10)
    lines[k] = "\t".join(w)
    return {**t, "scan": "\n".join(lines) + "\n"}


def printed(t):
    k = t["run"].index("both at X_pub ", t["run"].index("placement sensitivity"))
    return {**t, "run": t["run"][:k] + "both at X_pub 1" + t["run"][k + 14:]}


def pin(t):
    return t


for spoil, says in ((digit, "not reproduced"), (printed, "not reproduced"), (pin, "is not the committed output")):
    S.main = chained(spoil)
    rc, text, _ = world["run"]()
    assert isinstance(rc, str) and says in rc and seen["tsv"] is None and "=== 2." not in text, (spoil.__name__, rc, text[-1500:])
print("PASS: 50-digit roots, factors, K0 and distances; edges; the made-up scan reproduced; the alternative placements agree with explicit algebra; "
      "a changed digit, a changed printed value or a wrong file stops it before any new value; a point on the other side is reported")
