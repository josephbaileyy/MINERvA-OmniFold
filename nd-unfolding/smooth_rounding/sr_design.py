#!/usr/bin/env python3
"""The rounding test for candidate 10, the smooth fits: its runs, inputs and limits, as the plan lists them (PLAN_SHA256).

The simulated experiment, the shifts, the limits, the 153 quantities and their uncertainties are those of the network rounding test
(net_rounding/nr_design.py), which took them from the stability gate. This file adds only what is new.
MEASURES: nothing. CANNOT AUTHORIZE: a run.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ND = HERE.parent
for _p in (HERE, ND, ND / "net_rounding", ND / "smooth_fits"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import nr_design as N  # noqa: E402
import sf_design as S  # noqa: E402

PLAN_SHA256 = "e2d278365ab070012204ed5a8f6ff53153579f672cfd2779644aeebf7a1e6ec1"
# The manifest of candidate 10's first test. It names the knots' file, the event file and the program, each by checksum.
# None until that test has run: then nothing here starts.
FIRST_MANIFEST_SHA256: str | None = None
NR_DESIGN_SHA256 = "9b53e5b2d8137a56221ca832f1a589ba7b127a87b6524b40f24e9d68d4ec6c33"  # fixes seed and truth of runs taken over

SEEDS = {"one": 990000, "two": 990001}  # "two" only if today's method stays within the limits in "one"
SHIFTS = tuple(range(1, 51))
SHORT = tuple(range(1, 11))  # today's method in the first experiment
THREADS = S.THREADS
REVERSE_RTOL = S.REVERSE_RTOL
LANES = 4  # runs side by side on one CPU node, each on 32 cores
LIMIT_S = 6 * 3600  # the plan's cap: 6 node-hours on one node
RESERVE_S = 240  # kept free at the job's end for the check
SLOWER = 1.3  # [E] a run beside three others, against one alone
TREES_S = 240  # [E] one run of today's method
CONTROL_STEP = 10  # the control "same program" takes every tenth event


class Run(NamedTuple):
    method: str  # "smooth" or "trees"
    shift: int | None
    reverse: bool = False

    @property
    def rid(self) -> str:
        return f"sr_{self.method}_j{'-' if self.shift is None else self.shift}{'_rev' if self.reverse else ''}"


FIRST = Run("smooth", None)  # first and alone
REVERSE = Run("smooth", None, True)


def smooth() -> list[Run]:
    return [FIRST, REVERSE, *(Run("smooth", j) for j in SHIFTS)]


def trees(shifts=SHORT) -> list[Run]:
    """Today's method, its background fit repeated each time."""
    return [Run("trees", j) for j in (None, *shifts)]


def runs(experiment: str, package: int = 1) -> list[Run]:
    """What has to be there. Package 2 also completes today's method to all shifts, in both experiments."""
    if experiment not in SEEDS or package not in (1, 2) or (experiment == "two" and package == 1):
        raise ValueError(f"no such part: experiment {experiment}, package {package}")
    return smooth() + trees(SHIFTS if package == 2 else SHORT)


if len(smooth()) != 52 or len(trees()) != 11:
    raise ValueError("not the plan's numbers of runs")
