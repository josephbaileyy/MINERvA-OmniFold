"""From counted tables to costs: step 3 of HIDDEN-PLAN.md (e49b6296...) with ADDENDUM-1.md and ADDENDUM-2.md. Simulated and generated events only.

A table holds, for each fine cell and class, the number of events, their summed weights and their summed squared weights.
Nothing here opens a file. MEASURES: what the selection's dependence on a hidden property costs, in percent of a cell's cross
section. CANNOT AUTHORIZE: a change of a number, a method or an uncertainty.

Classes: 3 pion groups (0, 1, 2 or more charged pions) x 4 proton groups (0, 1, 2, 3 or more), then the strange class:
class = 4 * pions + protons, strange = 12.
"""
from __future__ import annotations

from statistics import NormalDist

import numpy as np

N_PROTON, N_PION, STRANGE, N_CLASS = 4, 3, 12, 13
MIN_EVENTS = 20       # detected events per fine cell, generator events per fine cell, simulated events per class
LIMIT = 1.0           # percent of a cell's cross section
MOVE = 0.25           # percent: a finer result counts if it moves a cell by more
READINGS = 64         # 16 cells x 4 generators
Z = NormalDist().inv_cdf(1 - 0.05 / (2 * READINGS))


class Refused(RuntimeError):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Refused(why)


def table(fine, klass, weight, n_fine: int, n_class: int = N_CLASS) -> dict:
    """{"n", "w", "w2"}, each (fine cells, classes)."""
    fine, klass, weight = np.asarray(fine), np.asarray(klass), np.asarray(weight, float)
    need(fine.shape == klass.shape == weight.shape, "the columns differ in length")
    need(fine.size == 0 or (fine.min() >= 0 and fine.max() < n_fine and klass.min() >= 0 and klass.max() < n_class), "a cell or class is out of range")
    need(np.all(np.isfinite(weight)) and np.all(weight >= 0), "a weight is negative or isn't finite")
    k = fine.astype(np.int64) * n_class + klass
    return {name: np.bincount(k, w, n_fine * n_class).reshape(n_fine, n_class) for name, w in (("n", None), ("w", weight), ("w2", weight**2))}


def groups(n_sim: np.ndarray) -> np.ndarray:
    """The group of each class (named after its first class), -1 if it can't be used, for one fine cell.

    A class with fewer than MIN_EVENTS simulated events is joined with the one with as many pions and one proton fewer (none:
    one more), and the group with the next class in the same way until it has MIN_EVENTS. If the whole pion group has fewer, it
    is left out. A class without any simulated event can't get a weight: it is passed over (its share is counted elsewhere).
    The strange class is used alone or left out."""
    g = np.full(N_CLASS, -1)
    for q in range(N_PION):
        have = [k for k in range(q * N_PROTON, (q + 1) * N_PROTON) if n_sim[k] > 0]
        if not have or sum(n_sim[k] for k in have) < MIN_EVENTS:
            continue
        own = [[k] for k in have]
        while True:
            size = [sum(n_sim[k] for k in x) for x in own]
            thin = [i for i, s in enumerate(size) if s < MIN_EVENTS]
            if not thin:
                break
            i = max(thin[-1], 1)        # the group with the most protons first
            own[i - 1:i + 1] = [own[i - 1] + own[i]]
        for x in own:
            g[x] = x[0]
    if n_sim[STRANGE] >= MIN_EVENTS:
        g[STRANGE] = STRANGE
    return g


def hidden(s: np.ndarray, g: np.ndarray, group: np.ndarray, n_sim: np.ndarray) -> tuple[float, float]:
    """The most that joining and leaving out can hide in one fine cell, and what the simulation lacks, as shares of
    ``whole``.

    ``s``, ``g``: each class's share in the simulation and in the generator. In a joined group every class but the largest one
    counts, with the larger of its generator's share and the share it has in the group's place. A class that is left out counts
    with the sum of its two shares: both the used classes' shares and their part of the total change without it. A share x that
    is put in the wrong place changes the cost by at most x times (whole weight) / (detected fraction): from a class that is
    always detected to one that never is."""
    joined = 0.0
    for k in np.unique(group[group >= 0]):
        x = np.flatnonzero(group == k)
        if len(x) > 1:
            rest = np.delete(x, np.argmax(s[x]))
            joined += np.maximum(g[rest], s[rest] * g[x].sum() / s[x].sum()).sum()
    out = (group < 0) & (n_sim > 0)
    return float(joined + (s + g)[out].sum()), float(g[n_sim == 0].sum())


def whole(S: np.ndarray, detected: float, group: np.ndarray, cost: float) -> float:
    """The unit of ``hidden``: the fine cell's whole weight over its detected fraction; more if the used classes have a cost above
    zero, because the shares that aren't used are then measured against a larger detected mean weight."""
    return S.sum() ** 2 / detected * max(1.0, 1 + cost / S[group >= 0].sum())


def without_class(S: np.ndarray, G: np.ndarray, whole_weight: float, group: np.ndarray, cost: float) -> float:
    """What an unmatched event can hide, in units of its share times (whole weight) / (detected fraction): ADDENDUM-2.md, point 3.
    It is missing from its class, so the error grows with the largest weight a used class gets; and the used classes are measured
    against a wrong detected mean weight. Both weights are taken with the unmatched events in the whole."""
    used = np.unique(group[group >= 0])
    ratio = max(G[group == k].sum() / G.sum() / (S[group == k].sum() / whole_weight) for k in used)
    return max(1.0, ratio) + max(1.0, 1 + cost / S[group >= 0].sum())


def one_event(n, w, w2):
    """The variance of each summed weight. An empty class gets that of one event with the fine cell's mean weight."""
    return np.where(n > 0, w2, (w.sum() / max(n.sum(), 1)) ** 2)


def fine_cost(d: dict, m: dict, g: dict, f: int, group: np.ndarray) -> tuple[float, float] | None:
    """(detected minus missed mean weight, times the missed weight; its variance) in fine cell f, over the used classes.
    None if these have no detected or no generator event."""
    names = [k for k in np.unique(group) if k >= 0]
    pick = [group == k for k in names]
    add = lambda t: np.array([[t[x][f][p].sum() for p in pick] for x in ("n", "w", "w2")])  # noqa: E731
    (nd, a, a2), (nm, b, b2), (ng, s, s2) = add(d), add(m), add(g)
    A, B, G, S = a.sum(), b.sum(), s.sum(), a + b
    if not (A > 0 and G > 0 and np.all(S > 0)):
        return None
    T, r = A + B, B / A
    h, q = r * a - b, s / S
    k = T / G
    cost = k * float(q @ h)
    da = cost / T + k * (-q * h / S + q * r - r / A * float(q @ a))
    db = cost / T + k * (-q * h / S - q + float(q @ a) / A)
    dg = k * h / S - cost / G
    var = da**2 @ one_event(nd, a, a2) + db**2 @ one_event(nm, b, b2) + dg**2 @ one_event(ng, s, s2)
    return cost, float(var)


def costs(det: dict, miss: dict, gen: dict, unmatched: np.ndarray, unit: np.ndarray, cell: np.ndarray) -> dict:
    """The sixteen costs, error bars, and what couldn't be used, in percent of each cell's cross section.

    ``unmatched``: per fine cell, the detected and the missed weight of the events without a class (ADDENDUM-2.md). The tables don't
    hold them, but the cross section and each fine cell's whole weight do.
    ``unit``: one over (completeness x flux) of each fine cell. ``cell``: its reporting cell, -1 outside."""
    F = len(cell)
    need(all(t[k].shape == (F, N_CLASS) for t in (det, miss, gen) for k in ("n", "w", "w2")) and unmatched.shape == (F, 2) and unit.shape == (F,), "the tables don't fit")
    need(np.all(np.isfinite(unmatched)) and np.all(unmatched >= 0), "an unmatched weight is negative or isn't finite")
    everything = (det["w"] + miss["w"]).sum(1) + unmatched.sum(1)
    total = np.bincount(cell[cell >= 0], (unit * everything)[cell >= 0], 16)
    need(np.all(total > 0), "a cell has no cross section")
    cost, var = np.zeros(16), np.zeros(16)
    lost = {k: np.zeros(16) for k in ("fine_cells", "classes", "unmatched", "not_simulated")}
    n_sim = det["n"] + miss["n"]
    for f in np.flatnonzero((cell >= 0) & (everything > 0)):
        c, u, w = cell[f], unit[f], miss["w"][f]
        S, G, D = det["w"][f] + w, gen["w"][f], det["w"][f].sum()
        W, seen = everything[f], D + unmatched[f, 0]       # with the unmatched events: the whole weight and its detected part
        if det["n"][f].sum() < MIN_EVENTS or gen["n"][f].sum() < MIN_EVENTS:
            lost["fine_cells"][c] += u * (W**2 / seen if seen > 0 else W)   # nothing detected: the cost isn't defined
            continue
        group = groups(n_sim[f])
        need(np.all(S[n_sim[f] > 0] > 0) and G.sum() > 0 and D > 0, "a class or a fine cell with events has no weight")
        r = fine_cost(det, miss, gen, f, group)
        if r is None:
            lost["fine_cells"][c] += u * W**2 / seen
            continue
        most = u * max(whole(S, D, group, r[0]), W**2 / seen * max(1.0, 1 + r[0] / S[group >= 0].sum()))
        cost[c] += u * r[0]
        var[c] += u * u * r[1]
        a, b = hidden(S / S.sum(), G / G.sum(), group, n_sim[f])
        lost["classes"][c] += most * a
        lost["not_simulated"][c] += most * b
        lost["unmatched"][c] += u * unmatched[f].sum() * W / seen * without_class(S, G, W, group, r[0])
    pc = 100 / total
    return {"cost": cost * pc, "half": Z * np.sqrt(var) * pc, **{"lost_" + k: x * pc for k, x in lost.items()}, "lost": sum(lost.values()) * pc}


def finest(base: dict, finer: dict[str, dict]) -> dict:
    """For each cell the base result, or the finer one that moves it most, if that is more than MOVE."""
    out = {k: v.copy() for k, v in base.items()}
    out["from"] = np.array(["base"] * 16, dtype=object)
    far = np.full(16, MOVE)
    for name, r in finer.items():
        d = np.abs(r["cost"] - base["cost"])
        on = d > far
        far = np.where(on, d, far)
        out["from"][on] = name
        for k in base:
            out[k] = np.where(on, r[k], out[k])
    return out


def reading(cost: float, half: float, lost: float) -> str:
    if abs(cost) - half > LIMIT:
        return "beyond"
    return "within" if abs(cost) + half <= LIMIT and lost <= LIMIT else "can't tell"


def outcome(r: dict) -> tuple[str, list[str]]:
    """A generator's outcome from its sixteen cells, by the plan's table."""
    s = [reading(*x) for x in zip(r["cost"], r["half"], r["lost"])]
    return ("fails" if "beyond" in s else "holds" if s == ["within"] * 16 else "can't tell"), s


def hydrogen(r: dict, change: np.ndarray) -> list[bool]:
    """For NuWro and GiBUU: the cells beyond the limit that would lie within it without the hydrogen's part, whose size and
    sign GENIE without MEC gives (cost without its events on hydrogen minus cost with them)."""
    s = outcome(r)[1]
    return [a == "beyond" and abs(c - x) + h <= LIMIT for a, c, h, x in zip(s, r["cost"], r["half"], change)]


def detection(det: dict, miss: dict, cell: np.ndarray) -> dict:
    """How strongly detection depends on the class at equal five observables. For each fine cell with enough detected events:
    the largest minus the smallest detected fraction of the classes with enough simulated events, averaged with the fine
    cell's summed weight; and for each class, its fraction minus the fine cell's, averaged with the class's own weight."""
    n, S = det["n"] + miss["n"], det["w"] + miss["w"]
    on = (cell >= 0) & (det["n"].sum(1) >= MIN_EVENTS)
    use = (n >= MIN_EVENTS) & on[:, None] & (S > 0)
    e = np.divide(det["w"], S, out=np.zeros_like(S), where=use)
    two = use.sum(1) >= 2
    span = np.where(use, e, -np.inf).max(1) - np.where(use, e, np.inf).min(1)
    w = S.sum(1)
    mean = np.divide(det["w"].sum(1), w, out=np.zeros(len(w)), where=w > 0)[:, None]
    off = [float((S[:, k] * (e[:, k] - mean[:, 0]))[use[:, k]].sum() / S[use[:, k], k].sum()) if use[:, k].any() else None for k in range(S.shape[1])]
    return {"mean_range": float((w * np.where(two, span, 0)).sum() / w[two].sum()) if two.any() else None, "class_minus_mean": off}
