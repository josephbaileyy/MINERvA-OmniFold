#!/usr/bin/env python3
"""Selected simulated events outside the window of the reconstructed observables: their share per reported bin. Rules: RULES.md.

    python -I window.py --events FILE --sha SHA --bins TABLE --bins-sha SHA

Reads from the event file only the simulated arrays named in KEYS and the edges, never "measured". Prints only.
TABLE (tab separated, header HEAD): spectrum, bin, lower and upper edge for each of the five columns of MCgen (both empty: no cut), and sigma,
the relative total uncertainty (empty: none)."""
import argparse, csv, hashlib, sys
import numpy as np

KEYS, FEW, LIMIT = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_reco", "w_truth", "nedges"), 10, .1
HEAD = ["spectrum", "bin"] + [f"{q}{k}" for k in range(5) for q in ("lo", "hi")] + ["sigma"]


def need(ok, text):
    if not ok:
        sys.exit("STOP " + text)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def few(n):
    n = int(n)
    return n if n == 0 or n >= FEW else f"fewer than {FEW}"


def inside(x, edges):
    """The programs' own window: first edge <= value < last edge, for every observable. A value that isn't a number is outside."""
    m = np.ones(len(x), bool)
    for k, e in enumerate(edges):
        m &= (x[:, k] >= e[0]) & (x[:, k] < e[-1])
    return m


def sides(x, edges):
    """How many of these events lie below the first or at or above the last edge, per observable. An event can count more than once."""
    return {f"observable {k} {q}": few(m.sum()) for k, e in enumerate(edges) for q, m in (("below", x[:, k] < e[0]), ("above", x[:, k] >= e[-1]))}


def read_table(path):
    with open(path, newline="") as f:
        r = csv.reader(f, delimiter="\t")
        need(next(r) == HEAD, "table: another header")
        out = []
        for q in r:
            need(len(q) == len(HEAD), f"table: {len(q)} columns")
            need(all((q[2 + 2 * k] == "") == (q[3 + 2 * k] == "") for k in range(5)), f"table: half a cut, {q[:2]}")
            ax = [(k, float(q[2 + 2 * k]), float(q[3 + 2 * k])) for k in range(5) if q[2 + 2 * k]]
            sig = float(q[12]) if q[12] else None
            need(all(a < b for _, a, b in ax) and (sig is None or 0 < sig < np.inf), f"table: {q[:2]}")
            out.append((q[0], q[1], ax, sig))
    need(out and len({(s, b) for s, b, _, _ in out}) == len(out), "table: empty, or a bin twice")
    return out


class Sums:
    """Weights summed on a grid that has every edge of the unfolding's grid and of the table; a printed bin is a block of its cells.
    Along each observable index 0 is "below the first edge" and the last index "at or above the last edge, or not a number"."""

    def __init__(self, gen, edges, table):
        self.e = [np.unique(np.concatenate([edges[k]] + [[a, b] for _, _, ax, _ in table for j, a, b in ax if j == k])) for k in range(len(edges))]
        self.n = [len(e) + 1 for e in self.e]
        self.i = np.ravel_multi_index([np.searchsorted(e, gen[:, k], side="right") for k, e in enumerate(self.e)], self.n)

    def add(self, w, rows):
        return np.bincount(self.i[rows], w[rows], int(np.prod(self.n))).reshape(self.n)

    def block(self, sums, ax):
        s = [slice(None)] * len(self.n)
        for k, a, b in ax:
            s[k] = slice(int(np.searchsorted(self.e[k], a)) + 1, int(np.searchsorted(self.e[k], b)) + 1)
        return float(sums[tuple(s)].sum())


def part(a, b):
    return a / b if b > 0 else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    for k in ("events", "sha", "bins", "bins-sha"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args(argv)
    need(sha(a.events) == a.sha, "event file: another sha256")
    need(sha(a.bins) == a.bins_sha, "table: another sha256")
    table = read_table(a.bins)
    with np.load(a.events, allow_pickle=False) as z:
        ev = {k: z[k] for k in KEYS}
        n = int(ev["nedges"])
        edges = [np.asarray(z[f"edges_{i}"], float) for i in range(n)]
    gen, reco, wr, wt = (np.asarray(ev[k], float) for k in ("MCgen", "MCreco", "w_reco", "w_truth"))
    truth, sel = ev["pass_truth"].astype(bool), ev["pass_reco"].astype(bool)
    need(gen.shape[1] == n == reco.shape[1], "observables and edges don't match")
    need(np.isfinite(wr[sel]).all() and wr[sel].min() >= 0 and np.isfinite(wt[truth]).all() and wt[truth].min() >= 0, "weights")
    need(all(k < n for _, _, ax, _ in table for k, _, _ in ax), "table: an axis the file doesn't have")
    lost, sel = few((sel & ~truth).sum()), sel & truth
    away = sel.copy()
    away[sel] = ~inside(reco[sel], edges)
    grid = truth & inside(gen, edges)
    x = reco[away]
    print(f"selected simulated events {few(sel.sum())} (and {lost} without a true signal, left out); outside the window {few(away.sum())}; share of their weight {wr[away].sum() / wr[sel].sum():.3e}")
    print("values that aren't numbers:", few((~np.isfinite(x)).any(1).sum()), "| sides:", sides(x, edges))
    print(f"with a true value outside the grid: {few((sel & ~grid).sum())} selected events, {few((away & ~grid).sum())} of them outside the window; share of the selected weight {wr[sel & ~grid].sum() / wr[sel].sum():.3e}")

    cell = np.zeros(len(gen), np.int64)                                 # the unfolding's own fine cells, only for events inside the grid
    size = [len(e) - 1 for e in edges]
    cell[grid] = np.ravel_multi_index([np.searchsorted(e, gen[grid, k], side="right") - 1 for k, e in enumerate(edges)], size)
    m = int(np.prod(size))
    s_all, s_out = (np.bincount(cell[q], wr[q], m) for q in (sel & grid, away & grid))
    loss = wt * np.divide(s_out, s_all, out=np.zeros(m), where=s_all > 0)[cell]         # a missed event loses what the selected events of its cell lose
    print(f"share of the true weight in cells without selected weight: {wt[grid & (s_all[cell] <= 0)].sum() / wt[grid].sum():.3e}")
    g = Sums(gen, edges, table)
    sel_g, away_g, sel_a, away_a = g.add(wr, sel & grid), g.add(wr, away & grid), g.add(wr, sel), g.add(wr, away)
    true_g, loss_g = g.add(wt, grid), g.add(loss, grid)
    bad, bad2, empty, unread = [], [], [], []
    print("spectrum\tbin\td\tsigma\td/sigma\twith missed events/sigma")
    for s, b, ax, sig in table:
        d = part(g.block(away_g, ax), g.block(sel_g, ax))
        if not any(k > 1 for k, _, _ in ax):                            # muon spectra also hold events without a true q3 or W: the larger of both ways
            d2 = part(g.block(away_a, ax), g.block(sel_a, ax))
            d = max((v for v in (d, d2) if v is not None), default=None)
        e = part(g.block(loss_g, ax), g.block(true_g, ax))
        if d is None:
            empty.append(f"{s} {b}")
        elif sig is None:
            unread.append(f"{s} {b}")
        else:
            bad += [f"{s} {b}"] * (d >= LIMIT * sig)
            bad2 += [f"{s} {b}"] * (e >= LIMIT * sig)
        show = lambda v, q=1.0: "none" if v is None or q is None else f"{v / q:.2e}"
        print(s, b, show(d), "none" if sig is None else f"{sig:.4f}", show(d, sig), show(e, sig), sep="\t")
    read = len(table) - len(empty) - len(unread)
    print("bins", len(table), "| without selected weight, no reading:", empty, "| without an uncertainty, no reading:", unread)
    print("READING way 1:", f"d >= {LIMIT} sigma in {len(bad)} bins: {bad}" if bad else f"d < {LIMIT} sigma in all {read} bins read")
    print("beside it, missed events included:", f">= {LIMIT} sigma in {len(bad2)} bins: {bad2}" if bad2 else f"< {LIMIT} sigma in all {read} bins read")


if __name__ == "__main__":
    main()
