"""The §7 (A) arrays' cap gate: the node-h a submit HOLDS, at full time limits, against the plan's reservation and the
director's cap. One GPU node per job: the first (table) job, n_tasks main elements, n_tasks repeat elements.

    held = TL_first + n_tasks x TL_main + n_tasks x TL_repeat      (node-h; %C throttling does not lower it)

``cap_gate`` refuses (``run_pilot.Refused``) unless every limit is HH:MM:SS, n_tasks is a positive integer, the
reservation and the cap are bound positive numbers, held <= reservation and held <= cap, and, given an iris balance,
held <= half of it (ll5d_login.sh step 7's rule). It returns held, rounded to 1e-3.
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parent.parent / "pilot-20261208"
if str(_PILOT) not in sys.path:
    sys.path.insert(0, str(_PILOT))
from run_pilot import Refused  # noqa: E402

TL = re.compile(r"(\d{1,2}):([0-5]\d):([0-5]\d)")


def tl_hours(s) -> float:
    m = TL.fullmatch(str(s))
    if not m:
        raise Refused(f"time limit {s!r} is not HH:MM:SS")
    h = int(m.group(1)) + int(m.group(2)) / 60 + int(m.group(3)) / 3600
    if h <= 0:
        raise Refused(f"time limit {s!r} is zero")
    return h


def _positive(x, what) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0:
        raise Refused(f"UNBOUND or invalid {what}: {x!r}")
    return float(x)


def cap_gate(n_tasks, tl_main, tl_repeat, tl_first, reservation_node_h, cap_node_h, iris_balance=None) -> float:
    if isinstance(n_tasks, bool) or not isinstance(n_tasks, int) or n_tasks < 1:
        raise Refused(f"n_tasks {n_tasks!r} is not a positive integer")
    held = tl_hours(tl_first) + n_tasks * (tl_hours(tl_main) + tl_hours(tl_repeat))
    res = _positive(reservation_node_h, "reservation_node_h")
    cap = _positive(cap_node_h, "cap_node_h")
    if held > res + 1e-9:
        raise Refused(f"held {held:.3f} node-h is over the reservation {res}")
    if held > cap + 1e-9:
        raise Refused(f"held {held:.3f} node-h is over the director's cap {cap}")
    if iris_balance is not None and held > _positive(iris_balance, "iris balance") / 2 + 1e-9:
        raise Refused(f"held {held:.3f} node-h is over half the m3246_g balance {iris_balance}")
    return round(held, 3)
