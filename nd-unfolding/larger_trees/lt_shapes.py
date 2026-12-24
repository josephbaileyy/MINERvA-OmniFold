#!/usr/bin/env python3
"""The six shape changes of the larger-tree test (step 1 of the bias plan), their strengths and the draw.

Declaration: DECLARATION-step1.md, section 2. Every shape is a weight r on the simulated true events that depends only
on the five true observables. Only signal events inside the grid are reweighted; their total weight stays the same.

* ``tilt_W``, ``tilt_eavail``: r = 1 + a z, z = (x - mean) / sd, cut at +-2, then shifted to mean zero.
* ``prod_pt_eavail``, ``prod_pz_w``: r = 1 + a s, s = the product of two uncut z, cut at +-2, then shifted to mean zero.
* ``tilt_q3_neg``: the known tilt, ``s5c_pseudo.truth_weight("q3_given_eavail_w")``, at a = -0.3 (see ``known_tilt``).
* ``bump_low_q3``: r = (1 + A g) / (its mean), g = exp(-((q3 - 0.6) / 0.2)^2 / 2 - ((E_avail - 0.25) / 0.15)^2 / 2), GeV.

``measure`` finds the constants and the strengths from true values and weights alone; nothing is unfolded. Its record
is committed, and ``weight`` uses the committed constants, never new ones. ``draw`` orders the shapes by the sha256 of
``<merge commit>:<name>``: the first two are held back, the other four are D1 to D4.

MEASURES: how far each shape moves the sixteen cells. CANNOT AUTHORIZE: an unfold, or a change of the shapes.
"""
from __future__ import annotations

import hashlib
import math
import re
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
for _p in (_ND, _ND / "tier3", _ND / "missed_event"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import met_arms as MA  # noqa: E402  (to_cells: a sum per fine cell as the sixteen cells' cross sections)
import s5c_pseudo  # noqa: E402  (the known tilt)
import s5e_trace  # noqa: E402  (the fine cell of an event)
import s5n_pseudo  # noqa: E402

SCHEMA = "larger-trees-shapes/1"
AXIS = s5c_pseudo.AXIS
SHAPES = {  # name -> (kind, observables)
    "tilt_W": ("tilt", ("W",)),
    "prod_pt_eavail": ("product", ("pt", "eavail")),
    "prod_pz_w": ("product", ("pz", "W")),
    "tilt_eavail": ("tilt", ("eavail",)),
    "tilt_q3_neg": ("known", ("q3",)),
    "bump_low_q3": ("bump", ("q3", "eavail")),
}
KNOWN = "q3_given_eavail_w"
KNOWN_A = 0.3  # the known tilt's strength: its size is the size every shape aims at
CUT = 2.0
MAX_A = 0.45
MIN_WEIGHT = 0.1  # in a tilt or product, a <= (1 - MIN_WEIGHT) / m, with -m the lowest shifted value
MAX_BUMP = 2.0
BUMP = ((0.6, 0.2), (0.25, 0.15))  # centre and width in q3 and in available energy, GeV
TOTAL_RTOL = 1e-9
N_HELD = 2
WEAK = 0.5  # a development truth below this part of the intended size counts as weak
MAX_WEAK = 1  # with more weak ones among the four, nothing is unfolded
TRUTH_PREFIX = "lt_shape:"


class ShapeError(RuntimeError):
    pass


def signal_in_grid(inputs: dict) -> tuple[np.ndarray, np.ndarray]:
    """(the rows a shape may change: signal events inside the grid; every row's fine cell, -1 outside)."""
    flat = s5e_trace.flat_index(np.asarray(inputs["MCgen"]), inputs["edges"])
    return (flat >= 0) & np.asarray(inputs["pass_truth"], bool), flat


def _mean(w: np.ndarray, x: np.ndarray) -> float:
    return float(np.sum(w * x) / np.sum(w))


def known_tilt(inputs: dict, on: np.ndarray, a: float) -> np.ndarray:
    """The known tilt on the signal events inside the grid. The project's function takes its means over every row inside
    the grid, signal or not, so it gets the signal rows alone; without other rows in the grid the two agree."""
    return s5c_pseudo.truth_weight(KNOWN, np.asarray(inputs["MCgen"])[on], inputs["edges"], a,
                                   w_truth=np.asarray(inputs["w_truth"], float)[on])


def raw_shape(name: str, gen: np.ndarray, c: dict) -> np.ndarray:
    """A shape before its shift and strength: the cut z or product, or the bump. ``gen``: rows inside the grid."""
    kind, axes = SHAPES[name]
    x = [np.asarray(gen[:, AXIS[a]], float) for a in axes]
    if kind == "bump":
        return np.exp(-0.5 * sum(((v - mid) / width) ** 2 for v, (mid, width) in zip(x, BUMP)))
    z = [(v - m) / s for v, m, s in zip(x, c["mean"], c["sd"])]
    return np.clip(math.prod(z), -CUT, CUT)


def weight(name: str, inputs: dict, c: dict) -> np.ndarray:
    """r on every simulated row, from the committed constants ``c``. Refuses a weight that isn't positive, or a change
    of the total weight in the grid."""
    if name not in SHAPES or c.get("name") != name:
        raise ShapeError(f"the constants are not {name}'s")
    a = c["strength"]
    on, _ = signal_in_grid(inputs)
    r = np.ones(len(on))
    if SHAPES[name][0] == "known":
        r[on] = known_tilt(inputs, on, a)
    else:
        g = raw_shape(name, np.asarray(inputs["MCgen"])[on], c)
        r[on] = (1.0 + a * g) / (1.0 + a * c["shift"]) if SHAPES[name][0] == "bump" else 1.0 + a * (g - c["shift"])
    w = np.asarray(inputs["w_truth"], float)[on]
    if not (np.all(np.isfinite(r)) and np.all(r > 0)):
        raise ShapeError(f"{name}: a weight is not positive")
    if not abs(float(np.sum(w * r[on]) / np.sum(w)) - 1.0) <= TOTAL_RTOL:
        raise ShapeError(f"{name}: the total weight in the grid changed")
    return r


# ------------------------------------------------------------------------------------------- the sizes
def _cells(inputs: dict, fm: np.ndarray):
    """A function: weights on every row -> the sixteen cells' cross sections of the whole simulation."""
    on, flat = signal_in_grid(inputs)
    n, w = len(fm), np.asarray(inputs["w_truth"], float)[on]
    dn = np.asarray(inputs["denom_nd"], float).ravel(order="C")
    ofin = MA.cell_sums(flat[on], w, n)
    p = {"completeness": np.divide(ofin, dn, out=np.zeros(n), where=dn > 0), "cell_of_fine": fm,
         "flux": inputs["flux"], "n_nucleons": inputs["n_nucleons"], "data_pot": inputs["data_pot"]}
    return lambda r: MA.to_cells(p, MA.cell_sums(flat[on], w * np.asarray(r)[on], n))


def rms(x) -> float:
    return float(np.sqrt(np.mean(np.asarray(x, float) ** 2)))


def _round_down(x: float) -> float:
    return math.floor(x * 1000 + 1e-9) / 1000


def measure(inputs: dict, fm: np.ndarray) -> dict:
    """The constants, strengths and sizes of the six shapes. Sizes are rms changes of the sixteen cells."""
    gen, w_all = np.asarray(inputs["MCgen"]), np.asarray(inputs["w_truth"], float)
    on, flat = signal_in_grid(inputs)
    g_on, w = gen[on], w_all[on]
    cells = _cells(inputs, fm)
    base = cells(np.ones(len(on)))
    if not np.all(base > 0):
        raise ShapeError("a reported cell is empty")

    def size(r):
        return rms(cells(r) / base - 1.0)

    known = np.ones(len(on))
    known[on] = known_tilt(inputs, on, KNOWN_A)
    target = size(known)
    out = {}
    for name, (kind, axes) in SHAPES.items():
        c = {"name": name, "kind": kind, "axes": list(axes)}
        if kind == "known":
            c.update(strength=-KNOWN_A, limit=None)
        else:
            if kind != "bump":
                x = [np.asarray(g_on[:, AXIS[a]], float) for a in axes]
                c["mean"] = [_mean(w, v) for v in x]
                c["sd"] = [math.sqrt(_mean(w, (v - m) ** 2)) for v, m in zip(x, c["mean"])]
            g = raw_shape(name, g_on, c)
            c["shift"] = _mean(w, g)
            full = np.zeros(len(on))
            full[on] = g - c["shift"]
            unit = rms(cells(full) / base)  # the size per unit of a; for the bump, per unit of A / (1 + A shift)
            if kind == "bump":
                left = unit - target * c["shift"]
                want, c["limit"] = (target / left if left > 0 else math.inf), MAX_BUMP
            else:
                want = target / unit if unit > 0 else math.inf
                c["limit"] = min(MAX_A, _round_down((1.0 - MIN_WEIGHT) / -float(np.min(full[on]))))
            c["strength"] = min(round(want, 3), c["limit"]) if math.isfinite(want) else c["limit"]
            if not c["strength"] > 0:
                raise ShapeError(f"{name}: no positive strength")
            c["at_limit"] = c["strength"] == c["limit"]
        r = weight(name, inputs, c)
        c.update(size=size(r), lowest_weight=float(np.min(r[on])), highest_weight=float(np.max(r[on])))
        out[name] = c
    return {"schema": SCHEMA, "target_size": target, "shapes": out, "events_in_grid": int(on.sum()),
            "in_grid_not_signal": int(np.sum((flat >= 0) & ~on))}


def check_record(rec: dict) -> dict:
    """The committed record's shapes by name; refuses one that isn't exactly the six declared shapes in their limits."""
    s = rec.get("shapes", {})
    if rec.get("schema") != SCHEMA or list(s) != list(SHAPES) or not rec.get("target_size", 0) > 0:
        raise ShapeError("not the record of the six shapes")
    for name, (kind, axes) in SHAPES.items():
        c = s[name]
        a, lim = c["strength"], c["limit"]
        ok = (c["name"], c["kind"], tuple(c["axes"])) == (name, kind, axes) and c["size"] > 0
        if kind == "known":
            ok = ok and a == -KNOWN_A
        else:
            ok = ok and 0 < a <= lim <= (MAX_BUMP if kind == "bump" else MAX_A) and round(a, 3) == a
        if not ok:
            raise ShapeError(f"{name}: not its declared shape or limits")
    return s


# ------------------------------------------------------------------------------------------- the draw
def draw(commit: str) -> dict:
    """The declared draw from the full merge commit of the pull request that holds the strengths."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ShapeError("the draw needs the full merge commit: 40 lowercase characters")
    order = sorted(SHAPES, key=lambda n: hashlib.sha256(f"{commit}:{n}".encode("ascii")).hexdigest())
    return {"commit": commit, "held_back": order[:N_HELD],
            "development": {f"D{i + 1}": n for i, n in enumerate(order[N_HELD:])}}


def weak_truths(rec: dict, d: dict) -> list[str]:
    """The development truths below half of the intended size."""
    s = check_record(rec)
    return [n for n in d["development"].values() if s[n]["size"] < WEAK * rec["target_size"]]


def check_strong(rec: dict, d: dict) -> None:
    weak = weak_truths(rec, d)
    if len(weak) > MAX_WEAK:
        raise ShapeError(f"{len(weak)} of the four development truths are below half of the intended size: nothing is "
                         "unfolded; ask the director")


# ------------------------------------------------------------------------------------------- one unfold's truth
@contextmanager
def shape_truth(commit: str):
    """Adds the truths ``lt_shape:<name>`` to ``s5n_pseudo.truth_weight`` for one run; the ratio argument is the
    committed record and the amplitude must be the committed strength. A held-back shape is refused by name."""
    d = draw(commit)
    orig = s5n_pseudo.truth_weight

    def dispatch(name, inputs, amplitude, rec):
        if not str(name).startswith(TRUTH_PREFIX):
            return orig(name, inputs, amplitude, rec)
        shape = name[len(TRUTH_PREFIX):]
        if shape in d["held_back"]:
            raise ShapeError(f"{shape} is held back for step 4")
        if shape not in d["development"].values():
            raise ShapeError(f"{shape} is not a development truth")
        c = check_record(rec or {})[shape]
        if amplitude != c["strength"]:
            raise ShapeError(f"{shape}: strength {amplitude} is not the committed {c['strength']}")
        return weight(shape, inputs, c)

    s5n_pseudo.truth_weight = dispatch
    try:
        yield d
    finally:
        s5n_pseudo.truth_weight = orig
