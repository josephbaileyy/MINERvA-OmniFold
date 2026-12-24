"""Comparisons 0, I and II of DECLARATION.md section 4, step 1. Each prints what differs and PASS or FAIL, and exits 0 or 1.

    compare_old.py 0  FIRST SECOND        two runs of the old script here: folders holding run.txt and scan.tsv
    compare_old.py I  OLD NEW             the old script's folder, the new script's folder (same machine)
    compare_old.py II HERE COMMITTED NEW  the old script here, the committed folder, and the new script's folder for the weak-row ratios"""
import re
import sys
from pathlib import Path

import numpy as np
from scipy import stats

COLS = "family grid cutoff rho full_valid r T_over_205 shape_valid r_s T_s T_s_over_r_s resid p_s v z rate_valid".split()
EPS = np.finfo(float).eps
TAU = lambda n: 10 * n * EPS
NUM = re.compile(r"(?<![\w.])[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?(?![\w])")
EXEMPT = re.compile(r"^  wrote \d+ rows to ")                                      # a path


def text(folder, name):
    return (Path(folder) / name).read_text()


def table(folder):
    head, *rows = [ln.split("\t") for ln in text(folder, "scan.tsv").splitlines()]
    if head[:16] != COLS:
        sys.exit(f"STOP: columns {head}")
    return rows


def zero(a, b):
    return [n for n in ("run.txt", "scan.tsv") if text(a, n) != text(b, n)]


def one(old, new):
    bad = []
    p, q = table(old), table(new)
    if len(p) != len(q):
        bad.append(f"scan.tsv: {len(p)} rows and {len(q)}")
    bad += [f"scan.tsv row {i + 1}: {x[:4]}" for i, (x, y) in enumerate(zip(p, q)) if x != y[:16]]
    rest = iter(ln for ln in text(new, "run.txt").splitlines() if not EXEMPT.match(ln))
    extra = []
    for ln in (x for x in text(old, "run.txt").splitlines() if not EXEMPT.match(x)):       # every old line, in order; the new file may have more lines
        skipped = []
        for y in rest:
            if y == ln:
                break
            skipped.append(y)
        else:
            return bad + [f"run.txt: this line of the old script isn't in the new one's output, or not in this place: {ln!r}"], extra
        extra += skipped
    return bad, extra + list(rest)


def last_digit(s):
    """One unit of the last printed digit."""
    m, _, e = s.lower().partition("e")
    return 10.0 ** (int(e or 0) - len(m.partition(".")[2]))


def two(here, committed, new):
    bad, notes = [], []
    p, q, w = table(here), table(committed), table(new)
    if not len(p) == len(q) == len(w) or any(x[:4] != y[:4] or x[:4] != z[:4] for x, y, z in zip(p, q, w)):
        return ["scan.tsv: the rows are not the same ones"], notes
    v0 = {tuple(x[:3]): float(x[13]) for x in q if float(x[3]) == 0}
    worst, resid = {}, 0.0
    near_bar = {}
    for x, y, z in zip(p, q, w):
        at, c = " ".join(x[:4]), float(x[2])
        if (x[4], x[7], x[15]) != (y[4], y[7], y[15]):
            bad.append(f"flag: {at}")
        for rank, cols, near, ratio, n in ((5, (6,), 17, 16, 205), (8, (9, 10), 19, 18, 204)):
            tol = 1e-2 if float(z[ratio]) < 100 * TAU(n) else 1e-3
            if x[rank] != y[rank]:
                if float(z[near]) <= TAU(n):
                    notes.append(f"rank differs, an eigenvalue is within tau of the cutoff: {at}")
                    continue
                bad.append(f"rank: {at}: {x[rank]} and {y[rank]}")
            for k in cols:
                a, b = float(x[k]), float(y[k])
                d = 0.0 if a == b else abs(a / b - 1) if b else float("inf")
                worst[COLS[k], tol] = max(worst.get((COLS[k], tol), 0.0), d)
                if not d <= tol:
                    bad.append(f"{COLS[k]}: {at}: {a} and {b}, relative {d:.1e}, limit {tol:g}")
            if n == 204:
                bar = stats.chi2.isf(0.05, int(y[8]))
                near_bar["shape", y[0], y[1], c, y[3]] = abs(float(y[9]) / bar - 1) <= tol or abs(float(x[9]) / bar - 1) <= tol
                if (float(x[12]) < 0.05) != (float(y[12]) < 0.05) and not near_bar["shape", y[0], y[1], c, y[3]]:
                    bad.append(f"side of 0.05: {at}")
                if x[rank] == y[rank]:
                    resid = max(resid, abs(float(x[11]) - float(y[11])))
        a, b, v = float(x[13]), float(y[13]), v0[tuple(y[:3])]
        worst["v over v(0)", 1e-8] = max(worst.get(("v over v(0)", 1e-8), 0.0), abs(a - b) / v)
        if not abs(a - b) <= 1e-8 * v:
            bad.append(f"v: {at}")
        a, b = float(x[14]), float(y[14])
        same = a == b or (np.isnan(a) and np.isnan(b))
        tol = 1e-8 * v / abs(float(y[13])) if float(y[13]) else 0.0
        if not same and not (np.isfinite(a) and np.isfinite(b) and abs(a / b - 1) <= tol):
            bad.append(f"z: {at}: {a} and {b}")
        near_bar["rate", y[0], y[1], c, y[3]] = np.isfinite(b) and abs(b / 2 - 1) <= tol
    notes += [f"largest relative difference of {k} (limit {t:g}): {d:.1e}" for (k, t), d in sorted(worst.items())] + [f"largest difference of the residual: {resid:.1e}"]

    P, Q = ([ln for ln in text(f, "run.txt").splitlines() if not EXEMPT.match(ln)] for f in (here, committed))
    if len(P) != len(Q):
        return bad + [f"run.txt: {len(P)} lines and {len(Q)}"], notes
    weak = {}                                                                       # the tables' weak entries, as the new script lists them
    for m in re.finditer(r"^  weak (\S+)\s+(\S+)\s+rho (\S+): (.*)$", text(new, "run.txt"), re.M):
        weak[m[1], m[2], m[3]] = m[4].split(", ")
    part = ""
    for a, b in zip(P, Q):
        part = b if b.startswith("===") else part
        if a == b:
            continue
        sa, sb = NUM.sub("#", a), NUM.sub("#", b)
        na, nb = NUM.findall(a), NUM.findall(b)
        if part.startswith("=== sets"):
            if not sets_agree(a, b, near_bar):
                bad.append(f"set: {a.strip()} | committed: {b.strip()}")
            else:
                notes.append(f"a set's edge moved by one step, at the bar: {a.strip()}")
        elif sa != sb or len(na) != len(nb):
            bad.append(f"run.txt: {a.strip()} | committed: {b.strip()}")
        elif part.startswith(("=== placement", "=== rcond")):
            bad += table_line(a, b, weak, part)
        elif part.startswith(("=== implied", "=== grid-invariant", "=== scan")):
            if any(abs(float(x) - float(y)) > 1.0001 * last_digit(y) for x, y in zip(na, nb)):
                bad.append(f"run.txt: {a.strip()} | committed: {b.strip()}")
        # elsewhere the numbers are achieved errors, roundoff eigenvalues or anchors: their PASS is in the text compared above
    return bad, notes


def sets_agree(a, b, near_bar):
    """The same runs, except that an edge may move by one grid step where the statistic is at the bar."""
    m = re.match(r"\s+(\S+)\s+c=(\S+)\s+\S+\s+(shape|rate)\s+(\S+)", b)
    edge = re.compile(r"\d\.\d{3}")
    if edge.sub("#", a) != edge.sub("#", b):
        return False
    fams = [m[4]] if m[4] != "JOINT" else ["B", "C"]
    for x, y in zip(edge.findall(a), edge.findall(b)):
        if x != y and not (abs(float(x) - float(y)) < 0.0015 and any(near_bar.get((m[3], f, m[1], float(m[2]), e)) for f in fams for e in (x, y))):
            return False
    return True


def table_line(a, b, weak, part):
    m = re.match(r"\s+(\S+)\s+(\S+)\s+rho (\S+):", b)
    names, bad = weak.get((m[1], m[2], m[3]), []), []
    if part.startswith("=== placement"):
        pat = r"(declared|both at X_pub|both at E_R) (\S+) \(r (\d+)\)"
        items = [("placement " + n, v, r) for n, v, r in re.findall(pat, a)], [("placement " + n, v, r) for n, v, r in re.findall(pat, b)]
    else:
        pat = r"c=(\S+): T/205 (\S+) \(r (\d+)\), T_s (\S+) \(r_s (\d+)\)"
        items = [[t for c, u, r, s, k in re.findall(pat, ln) for t in (("T c=" + c, u, r), ("T_s c=" + c, s, k))] for ln in (a, b)]
    for (n, x, r), (_, y, k) in zip(*items):
        tol = max((1e-2 if n in names else 1e-3) * abs(float(y)), 1.0001 * last_digit(y))
        if r != k or abs(float(x) - float(y)) > tol:
            bad.append(f"run.txt, {m[1]} {m[2]} rho {m[3]}, {n}: {x} (rank {r}) | committed: {y} (rank {k})")
    return bad


def main(which, *folders):
    if which == "0":
        bad, notes = zero(*folders), []
    elif which == "I":
        bad, extra = one(*folders)
        notes = [f"lines that only the new script prints: {len(extra)}"]
    else:
        bad, notes = two(*folders)
    for x in notes:
        print(x)
    for x in bad[:200]:
        print("DIFFERS", x)
    print(f"comparison {which}: " + ("PASS" if not bad else f"FAIL, {len(bad)} differences"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
