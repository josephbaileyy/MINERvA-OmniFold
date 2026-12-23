"""The shape chi2 with one covariance alone, in 50-digit arithmetic, by two forms (DECLARATION.md section 4, step 2).

The inputs are the double-precision densities, areas and covariance, taken as exact numbers. In exact arithmetic the forms are equal.
dropped: bin integrals over their sum, the covariance carried through that division, one bin left out (the committed comparison's form).
complement: densities, J(x; a), projected on an orthonormal basis of the complement of a (the scan's form; the basis is a Householder reflection)."""
from decimal import Decimal, localcontext


def solve_quad(M, y):
    """y' M^-1 y by Cholesky."""
    n, L, z, total = len(y), [], [], Decimal(0)
    for i in range(n):
        row = []
        for j in range(i):
            row.append((M[i][j] - sum(p * q for p, q in zip(row, L[j]))) / L[j][j])
        p = M[i][i] - sum(q * q for q in row)
        if p <= 0:
            raise ValueError("not positive definite in 50 digits")
        row.append(p.sqrt())
        L.append(row)
        z.append((y[i] - sum(p * q for p, q in zip(row, z))) / row[i])
        total += z[i] ** 2
    return total


def carry(C, s, a, t):
    """J C J' with J = (I - s a')/t: C - s u' - u s' + s s' (a'u), over t^2, with u = C a."""
    n = len(s)
    u = [sum(C[i][k] * a[k] for k in range(n)) for i in range(n)]
    aa = sum(a[k] * u[k] for k in range(n))
    return [[(C[i][j] - s[i] * u[j] - u[i] * s[j] + s[i] * s[j] * aa) / (t * t) for j in range(n)] for i in range(n)]


def both(C, at, e, x, a):
    """(dropped, complement) for the covariance C of the densities `at`, and the difference of the shapes of e and x."""
    with localcontext() as ctx:
        ctx.prec = 50
        n, D = len(a), lambda v: [Decimal(float(q)) for q in v]
        C, at, e, x, a = [D(r) for r in C], D(at), D(e), D(x), D(a)
        dot = lambda p, q: sum(i * j for i, j in zip(p, q))
        t, te, tx = dot(a, at), dot(a, e), dot(a, x)
        d = [p / te - q / tx for p, q in zip(e, x)]
        S = carry(C, [p / t for p in at], a, t)
        # the dropped form: integrals are a_i times the densities, and the last bin is left out
        one = solve_quad([[S[i][j] * a[i] * a[j] for j in range(n - 1)] for i in range(n - 1)], [d[i] * a[i] for i in range(n - 1)])
        # the complement form: H = I - 2 v v'/(v'v) maps a to a multiple of the last unit vector; the other rows of H span the complement
        v = a[:]
        v[-1] += dot(a, a).sqrt()
        vv = dot(v, v)
        Sv = [dot(r, v) for r in S]
        vSv, dv = dot(v, Sv), dot(d, v)
        A = [[S[i][j] - 2 * (v[i] * Sv[j] + Sv[i] * v[j]) / vv + 4 * v[i] * v[j] * vSv / (vv * vv) for j in range(n - 1)] for i in range(n - 1)]
        two = solve_quad(A, [d[i] - 2 * v[i] * dv / vv for i in range(n - 1)])
        return one, two
