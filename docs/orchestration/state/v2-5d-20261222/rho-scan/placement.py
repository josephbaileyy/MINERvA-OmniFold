"""EXPLORATORY, decided by the director after the scan's result was known. It changes no declared set.

  placement.py --blocks blocks/blocks.npz --rho0 rho0.json --run scan/out/run.txt --scan scan/out/scan.tsv --out-tsv placement.tsv

1. Control: with the scan's own functions, every shape column of B and C in the committed scan.tsv, and the printed values of all three placements of the
   Jacobians at rho = 0 and 1, come out character for character. Otherwise STOP, before any new value.
2. The shape distance over the same rho with both Jacobians at Ref. [7]'s values, and with both at ours, for B and C at both cutoffs.
   Sets by the declared bar, for each placement and for the three together.
3. 50 digits at the cutoff 1e-15: each edge of a joint run that lies on a weak row, ends of the grid included, and its neighbour. For the declared placement
   that is rho = 0, 0.001, 0.999 and 1. The inputs are the scan's double-precision arrays, taken as exact numbers; the matrix roots, K0, the Jacobians and
   the solution are computed with 50 digits. A point is confirmed if the rank and the side of the bar are the scan's."""
import argparse
import hashlib
import os
import sys
from decimal import Decimal, localcontext

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rho_scan_139 as S  # noqa: E402
from fifty_digits import solve_quad  # noqa: E402

L = S.L
PIN = {"run": "2d01d5dac7564d4511c47c9c6bd525fca1e8888c55d9980b697470bdbd3c6153", "scan": "26f3a181970ed9256b52e3f0811a65d443c2d9ce69f9deed09d9f01f19acdb01"}
PLACES = {"declared": ("JE", "JP"), "both at X_pub": ("JP", "JP"), "both at E_R": ("JE", "JE")}
HEADS = ("B", "C")


# ---------------- 50 digits, on object arrays of Decimal
def dec(m):
    m = np.asarray(m, float)
    return np.array([Decimal(float(v)) for v in m.ravel()], dtype=object).reshape(m.shape)


def eigh50(m):
    """All eigenvalues and eigenvectors of the symmetric m: the double-precision eigenvectors, made orthogonal, then Jacobi rotations."""
    n = len(m)
    u = dec(np.linalg.eigh(m.astype(float))[1])
    one = dec(np.eye(n))
    for _ in range(4):
        u = u.dot(3 * one - u.T.dot(u)) / 2
    a = u.T.dot(m).dot(u)
    a = (a + a.T) / 2
    small = max(abs(v) for v in a.diagonal()) * Decimal("1e-46")
    for _ in range(40):
        turned = 0
        for p in range(n - 1):
            for q in range(p + 1, n):
                if abs(a[p, q]) <= small:
                    continue
                turned += 1
                th = (a[q, q] - a[p, p]) / (2 * a[p, q])
                t = (1 if th >= 0 else -1) / (abs(th) + (th * th + 1).sqrt())
                c = 1 / (t * t + 1).sqrt()
                s, app, aqq, apq = t * c, a[p, p], a[q, q], a[p, q]
                rp, rq = c * a[p] - s * a[q], s * a[p] + c * a[q]
                a[p], a[:, p], a[q], a[:, q] = rp, rp, rq, rq
                a[p, p], a[q, q], a[p, q], a[q, p] = app - t * apq, aqq + t * apq, Decimal(0), Decimal(0)
                u[:, p], u[:, q] = c * u[:, p] - s * u[:, q], s * u[:, p] + c * u[:, q]
        if not turned:
            return a.diagonal().copy(), u
    raise ArithmeticError("the Jacobi rotations did not converge")


def factor50(x, thr=None):
    """rho_lib's factor(x), or factor_trunc(x, thr), in 50 digits. Returns the factor and the number of eigenvalues set to 0."""
    x = dec(x)
    s = np.array([v.sqrt() for v in x.diagonal()], dtype=object)
    r = x / np.outer(s, s)
    lam, u = eigh50((r + r.T) / 2)
    top = max(lam)
    if min(lam) < -Decimal(L.tau(len(lam)) if thr is None else thr) * top:
        raise L.NotPSD("in 50 digits")
    keep = np.array([v > (0 if thr is None else Decimal(thr) * top) for v in lam])
    w = u[:, keep] * np.array([v.sqrt() for v in lam[keep]], dtype=object)
    return s[:, None] * w.dot(u[:, keep].T), int((~keep).sum())


class Fifty:
    def __init__(self, q, v, vs, vsy, q_stat, q_syst, e, x, a):
        with localcontext() as ctx:
            ctx.prec = 50
            f, self.zeros = {}, {}
            for k, m, thr in (("Q", q, None), ("V", v, None), ("Q_stat", q_stat, L.tau(205)), ("Q_syst", q_syst, L.tau(205)),
                              ("V_stat", vs, L.tau(205)), ("V_syst", vsy, L.tau(205))):
                f[k], self.zeros[k] = factor50(m, thr)
            self.k0 = {"B": f["Q"].dot(f["V"].T), "C": f["Q_stat"].dot(f["V_stat"].T) + f["Q_syst"].dot(f["V_syst"].T)}
            self.q, self.v, self.a, e, x = dec(q), dec(v), dec(a), dec(e), dec(x)
            jac = lambda at: (dec(np.eye(len(a))) - np.outer(at / self.a.dot(at), self.a)) / self.a.dot(at)
            self.J = {"JE": jac(e), "JP": jac(x)}
            self.d = e / self.a.dot(e) - x / self.a.dot(x)
            h = self.a.copy()                                  # Householder: all rows but the last span the complement of a
            h[-1] += self.a.dot(self.a).sqrt()
            self.basis = (dec(np.eye(len(a))) - 2 * np.outer(h, h) / h.dot(h))[:-1]
            self.parts = {}

    def shape(self, place, fam, rho, cut):
        """(T_s, rank, relative difference of two forms). Both forms invert the whole matrix; if an eigenvalue is below the cutoff, only the first one counts."""
        with localcontext() as ctx:
            ctx.prec = 50
            if (place, fam) not in self.parts:
                j1, j2 = (self.J[k] for k in PLACES[place])
                c = j1.dot(self.k0[fam]).dot(j2.T)
                self.parts[place, fam] = j1.dot(self.q).dot(j1.T) + j2.dot(self.v).dot(j2.T), c + c.T
            s0, s1 = self.parts[place, fam]
            s = s0 - rho * s1
            m, y = self.basis.dot(s).dot(self.basis.T), self.basis.dot(self.d)
            m = (m + m.T) / 2
            edge = Decimal(cut) * Decimal(float(np.linalg.eigvalsh(m.astype(float)).max()))
            try:
                solve_quad((m - edge * dec(np.eye(len(m)))).tolist(), y.tolist())           # every eigenvalue is above the cutoff
            except ValueError:
                lam, u = eigh50(m)
                w, keep = u.T.dot(y), [v > edge for v in lam]
                return float(sum(p * p / v for p, v, k in zip(w, lam, keep) if k)), sum(keep), float("nan")
            one = solve_quad(m.tolist(), y.tolist())
            b = self.a[:-1]
            two = solve_quad((s[:-1, :-1] * np.outer(b, b)).tolist(), (self.d[:-1] * b).tolist())
            return float(one), len(y), float(abs(two / one - 1))


# ---------------- the program
def edges(masks):
    """Each edge of the runs in masks with its neighbour across it, or, at an end of the grid, the one inside."""
    last, out = len(S.RHOS) - 1, set()
    for m in masks:
        for a, b in S.runs(m):
            out |= {a, a - 1 if a else 1, b, b + 1 if b < last else last - 1}
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    for k in ("blocks", "rho0", "run", "scan", "out-tsv"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--release", default=os.path.join(S.REPO, S.RELEASE))
    a = ap.parse_args()
    a.without_blocks = False
    import uproot
    from scipy import stats as sst
    said = {}
    for k in ("run", "scan"):
        b = open(getattr(a, k), "rb").read()
        if hashlib.sha256(b).hexdigest() != PIN[k]:
            sys.exit("STOP: --%s is not the committed output of the scan" % k)
        said[k] = b.decode().splitlines()
    print("EXPLORATORY: decided after the scan's result was known. It changes no declared set. PRELIMINARY.\n")
    I = S.new_inputs(a, uproot)
    if S.shared_fail or S.gates_C:
        sys.exit("STOP: %s" % (S.shared_fail + S.gates_C))
    Q, V, Vs, X, sources = (I[k] for k in ("Q", "V", "Vs", "X", "sources"))
    Vsy, (q_stat, q_syst) = V - Vs, list(sources.values())[:2]
    G = I["grids"][I["head"]]
    J = {"JE": L.jac(G["E"], G["a"]), "JP": L.jac(X, G["a"])}
    B = L.complement_basis(G["a"])
    y = B.T @ (L.shape(G["E"], G["a"]) - L.shape(X, G["a"]))
    ahat = G["a"] / np.linalg.norm(G["a"])
    K0 = {"B": L.k0_B(Q, V), "C": L.k0_C(q_stat, q_syst, Vs, Vsy, L.tau(205)), "C10": L.k0_C(q_stat, q_syst, Vs, Vsy, 10 * L.tau(205)),
          "Csvd": L.k0_C(q_stat, q_syst, Vs, Vsy, L.tau(205), L.trunc_root_svd)}
    n = len(S.RHOS)
    table = {}                                                 # (placement, family, cutoff) -> per rho (T_s, rank, above, weak, the tsv columns)

    def curve(place, fam):
        S0, S1 = L.assemble_shape_parts(*(J[k] for k in PLACES[place]), Q, V, K0[fam])
        A0, A1 = B.T @ S0 @ B, B.T @ S1 @ B
        for c in S.CUTS:
            table[place, fam, c] = []
        for rho in S.RHOS:
            ok, low, out = L.quad(A0 - rho * A1, y, S.CUTS, 204)
            Ms = S0 - rho * S1
            if not ok or np.linalg.norm(Ms @ ahat) / np.linalg.norm(Ms, 2) > 1e-12:
                sys.exit("STOP: %s, %s, rho %.3f: K5 or K8 fails (%.2e)" % (place, fam, rho, low))
            near = dict(zip(S.SCAN, S.kept(A0 - rho * A1)))
            for c, (T, r, resid) in zip(S.CUTS, out):
                ps = float(sst.chi2.sf(T, r))
                table[place, fam, c].append((T, r, ps < 0.05, S.weak(near[c][0], 204),
                                             ("1", "%d" % r, "%.10g" % T, "%.10g" % (T / r), "%.6e" % resid, "%.6e" % ps, "%.4e" % near[c][0], "%.4e" % near[c][1])))

    print("\n=== 1. the committed scan, reproduced ===")
    old = {}
    for line in said["scan"][1:]:
        w = line.split("\t")
        old.setdefault((w[0], float(w[2])), []).append((*w[7:13], *w[18:20]))
    bad = 0
    for f in HEADS:
        curve("declared", f)
        for c in S.CUTS:
            new = [t[4] for t in table["declared", f, c]]
            bad += len(new) != len(old[f, c]) or sum(p != q for p, q in zip(new, old[f, c]))
    print("  scan.tsv, the eight shape columns of %d rows: %d differ" % (4 * n, bad))
    for f in HEADS:
        for rho in (0.0, 1.0):
            vals = []
            for p in PLACES.values():
                ok, _, o = L.quad(B.T @ L.assemble_shape(*(J[k] for k in p), Q, V, K0[f], rho) @ B, y, (S.CUTS[0],), 204)
                vals.append("%.2f (r %d)%s" % (o[0][0], o[0][1], "" if ok else " tau-fail"))
            line = "  %-4s %-2s rho %.3f: declared %s | both at X_pub %s | both at E_R %s" % (I["head"], f, rho, *vals)
            bad += line not in said["run"]
            print(line + ("  as printed" if line in said["run"] else "  NOT as printed"))
    if bad:
        sys.exit("STOP: the committed scan is not reproduced; no new value is computed")

    print("\n=== 2. the two alternative placements over rho = k/%d ===" % (n - 1))
    for p in list(PLACES)[1:]:
        for f in ("B", "C", "C10", "Csvd"):
            curve(p, f)
        worst = max(abs(s[0] / t[0] - 1) if s[1] == t[1] else float("inf") for c in S.CUTS for s, t in zip(table[p, "Csvd", c], table[p, "C", c]))
        same = all([t[2] for t in table[p, "C10", c]] == [t[2] for t in table[p, "C", c]] for c in S.CUTS)
        print("  %-13s C's output check %.2e (limit 1e-6) %s; C at 10 tau_205: sets %s" % (p, worst, "PASS" if worst <= 1e-6 else "FAIL", "the same" if same else "DIFFERENT"))
    rows = ["placement\tfamily\tcutoff\trho\tshape_valid\tr_s\tT_s\tT_s_over_r_s\tresid\tp_s\tkept_A\tnearest_A"]
    for (p, f, c), t in table.items():
        if f in HEADS:
            rows += ["%s\t%s\t%g\t%.3f\t%s" % (p, f, c, rho, "\t".join(q[4])) for rho, q in zip(S.RHOS, t)]
    with open(a.out_tsv, "w") as fh:
        fh.write("\n".join(rows) + "\n")
    joint = {}
    for c in S.CUTS:
        print("  cutoff %g" % c)
        for p in PLACES:
            up = [np.array([t[2] for t in table[p, f, c]]) for f in HEADS]
            joint[p, c] = up[0] & up[1], ~up[0] & ~up[1]
            for f, m in zip(HEADS, up):
                T = [t[0] for t in table[p, f, c]]
                print("    %-13s %s      above %s | not above %s | lowest T_s %.2f at rho %.3f | weak rows %d of %d"
                      % (p, f, S.fmt_runs(S.runs(m)), S.fmt_runs(S.runs(~m)), min(T), S.RHOS[int(np.argmin(T))], sum(t[3] for t in table[p, f, c]), n))
            print("    %-13s JOINT  D %s | N %s | rho* %s" % (p, *(S.fmt_runs(S.runs(m)) for m in joint[p, c]), S.fmt_term(S.terminal(joint[p, c][0]))))
        D, N = (np.logical_and.reduce([joint[p, c][i] for p in PLACES]) for i in (0, 1))
        print("    ALL THREE PLACEMENTS, B and C: above the bar on %s | not above on %s | from which rho on: %s" % (S.fmt_runs(S.runs(D)), S.fmt_runs(S.runs(N)), S.fmt_term(S.terminal(D))))

    print("\n=== 3. 50 digits at the edges of the joint runs, cutoff 1e-15 ===")
    c, F, fails = S.CUTS[0], Fifty(Q, V, Vs, Vsy, q_stat, q_syst, G["E"], X, G["a"]), 0
    print("  eigenvalues set to 0 before the roots: %s" % ", ".join("%s %d" % z for z in F.zeros.items()))
    for p in PLACES:
        for k in edges(joint[p, c]):
            for f in HEADS:
                T, r, up, wk, _ = table[p, f, c][k]
                if not wk:
                    print("  %-13s %s rho %.3f: not a weak row" % (p, f, S.RHOS[k]))
                    continue
                T50, r50, forms = F.shape(p, f, Decimal(k) / (n - 1), c)
                ok = r50 == r and (float(sst.chi2.sf(T50, r50)) < 0.05) == up
                fails += not ok
                print("  %-13s %s rho %.3f: 50 digits %.6f (r %d), the scan %.6f (r %d), relative %.1e, two forms %.0e; %s the bar  %s"
                      % (p, f, S.RHOS[k], T50, r50, T, r, T / T50 - 1, forms, "above" if up else "not above", "CONFIRMED" if ok else "NOT CONFIRMED"))
    print("\nRESULT: %s" % ("every edge is confirmed" if not fails else "%d point(s) NOT CONFIRMED" % fails))


if __name__ == "__main__":
    main()
