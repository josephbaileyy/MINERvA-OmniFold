#!/usr/bin/env python3
"""The rounding test for networks: its runs, inputs and limits, as the plan lists them (PLAN_SHA256).

A run is (method, background, training seed, shift, repeat). The method says who makes the three fits of the loop; the background
treatment is a separate choice, so that a later method can bring its own.
MEASURES: nothing. CANNOT AUTHORIZE: a run.
"""
from __future__ import annotations

from typing import NamedTuple

PLAN_SHA256 = "37549b1395b45f18504f73e4b07f92d38ede8e3f1ad1436cea86698712d5ce88"
NETS = ("net1", "net2")  # their settings are loop_tests/lp_design.NETS and NET_COMMON, unchanged
METHODS = (*NETS, "trees")  # place kept free: "smooth", the fit with one best solution
BACKGROUNDS = ("fixed", "refit")  # place kept free: the simulated background on the simulated side of the first fit
NET_SEEDS = (1, 2, 3, 4, 5)
TREE_SEED = 42  # today's
SHIFTS = tuple(range(1, 11))
MORE_SHIFTS = tuple(range(11, 21))  # once, for a method whose value lies too close to its limit
ITERS = 5
TREE_THREADS = 32
NET_THREADS = 8

# the stability gate's experiment
PSEUDO_SEED = 990000
TRUTH, AMPLITUDE = "eavail_shape", 1.0
RATIO = "docs/orchestration/state/s5n/eavail-ratio-gibuu-over-genie.json"
RATIO_SHA256 = "45cc3e0abfe0dfae985113137e54b1d3f3961e86f4d29c454e08a0aa9f1f08a2"
EVENTS_SHA256 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"  # of_inputs_5d_v2.npz, 139.57 MeV
BKG_SHA256 = "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"  # its bkg_dump.npz

# the gate's limits (estimator_stability_analyze.py) and its uncertainties
LIMIT_MEDIAN, LIMIT_MAX = 0.3, 1.0
N_QUANTITIES = 153
SIGMA = "docs/orchestration/state/s5e/cand/assess_receipt.json"
SIGMA_SHA256 = "84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c"
CONTRACT = "docs/orchestration/state/s5c/contract.json"
CONTRACT_SHA256 = "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93"


# time limits of the three jobs in seconds; first and main together at most 6.5 node-hours
# (director, 2026-12-28; the plan said 6), with added shifts 10
LIMITS_S = {"first": 3600, "main": 19800, "more": 12600}
MEMORY_GB = 200  # what four workers with networks and one with trees may use together on a GPU node (256 GB)
RESERVE_S = 240  # kept free at a job's end for the control


class Run(NamedTuple):
    method: str
    background: str
    seed: int
    shift: int | None
    repeat: bool = False

    @property
    def rid(self) -> str:
        return f"nr_{self.method}_{self.background}_s{self.seed}_j{'-' if self.shift is None else self.shift}{'_r' if self.repeat else ''}"


def runs(method: str, more: bool = False) -> list[Run]:
    """A method's runs on the fixed background: each seed without a shift and with every shift, and one repeat. Today's method is
    repeated by the unchanged program, background fit included, so its repeat is also the control "same program"."""
    seeds = NET_SEEDS if method in NETS else (TREE_SEED,)
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}")
    if more:
        return [Run(method, "fixed", s, j) for j in MORE_SHIFTS for s in seeds]
    return [Run(method, "fixed", s, j) for j in (None, *SHIFTS) for s in seeds] + [Run(method, "refit" if method == "trees" else "fixed", seeds[0], None, True)]


def printed_only() -> list[Run]:
    """Today's method as the gate ran it: its background fit is made again for every shift."""
    return [Run("trees", "refit", TREE_SEED, j) for j in SHIFTS]


def jobs() -> dict[str, list[Run]]:
    """first: one run of each kind and the repeats. main: everything else. The two groups run side by side on one node type,
    networks on its GPUs and trees on its processors."""
    first = [r for m in METHODS for r in runs(m) if r.shift is None and r.seed in (NET_SEEDS[0], TREE_SEED)]
    everything = [r for m in METHODS for r in runs(m)] + printed_only()
    if len(everything) != N_RUNS or len(set(everything)) != N_RUNS:
        raise ValueError("not the plan's numbers of runs")
    main = [r for r in everything if r not in first]
    return {"first": first, "main": sorted(main, key=lambda r: (r.shift or 0, r.method, r.seed))}


N_RUNS = 2 * 56 + 12 + 10


def by_id(rid: str) -> Run:
    for r in [x for g in jobs().values() for x in g] + [x for m in METHODS for x in runs(m, more=True)]:
        if r.rid == rid:
            return r
    raise ValueError(f"not a run of the plan: {rid!r}")
