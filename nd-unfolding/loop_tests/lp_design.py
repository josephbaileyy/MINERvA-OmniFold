#!/usr/bin/env python3
"""The runs of the four loop tests, as the bound declaration lists them (section 8): what each one is, and their numbers.

A task is (kind, truth, split). ``KINDS`` says what a kind does; everything a kind doesn't name is today's method.
MEASURES: nothing. CANNOT AUTHORIZE: a run.
"""
from __future__ import annotations

from typing import NamedTuple

DECLARATION_SHA256 = "89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2"
SPLITS = (997000, 997001)
NET_SEEDS = (1, 2, 3)
NOMINAL = "nominal"
TRUTHS = ("q3", "gibuu", "gibuu_old", "nuwro", "protons", NOMINAL)
JUDGED = {"A": ("q3", "gibuu", "gibuu_old"), "C": ("q3", "gibuu", "nuwro"), "D": ("q3", "gibuu", "nuwro", "protons"),
          "N": ("q3", "gibuu")}

# the networks of section 3; everything the declaration doesn't fix is listed here too, so that it is fixed before the first run
NETS = {"net1": {"layers": (64, 128, 64), "epochs": 20, "learning_rate": 1e-3, "final_learning_rate": None, "patience": 8},
        "net2": {"layers": (128, 128, 128, 128), "epochs": 20, "learning_rate": 1e-3, "final_learning_rate": 1e-5, "patience": 20}}
NET_COMMON = {"activation": "gelu", "batch_size": 10000, "validation_share": 0.2}
NET_THREADS = 16  # eight fits side by side on a node's 128 cores

LANES = 8
JOB_LIMIT_H = {"first": 1.0, "trees": 1.5, "nets": 2.0}  # together the cap, 4.5 node-hours
SECONDS = {"untraced": 527.0, "today": 527.0, "startG": 527.0, "startW": 527.0, "cont": 1149.0, "plain": 527.0, "clusters": 527.0,
           "shuffled": 527.0, "truecols": 527.0, "opS": 230.0, "opL": 581.0, "opR": 581.0, "opC": 575.0, "net1": 780.0,
           "net2": 2200.0, "netR": 1150.0}  # section 8's estimates, eight at once; the first job replaces them

_TODAY = {"iters": 5, "background": True, "start": None, "extra": None, "true_weights": False, "continued": False,
          "last": "small", "net": None, "traced": True}


def _kind(**what) -> dict:
    if not set(what) <= set(_TODAY):
        raise ValueError(sorted(set(what) - set(_TODAY)))
    return {**_TODAY, **what}


KINDS = {
    "today": _kind(),
    "untraced": _kind(traced=False),  # control 2: the unchanged runner
    "startG": _kind(start="genie_mec"),  # test A; its first start is "today"
    "startW": _kind(start="nuwro"),
    "cont": _kind(continued=True, iters=10),  # test C
    "plain": _kind(background=False),  # test D's reference
    "clusters": _kind(background=False, extra="clusters"),
    "shuffled": _kind(background=False, extra="shuffled"),
    "truecols": _kind(background=False, extra="true"),
    "opS": _kind(true_weights=True, iters=2),  # test N, from here on
    "opL": _kind(true_weights=True, iters=2, last="large"),
    "opR": _kind(true_weights=True, iters=2, last="large_regression"),
    "opC": _kind(true_weights=True, iters=5, continued=True),
    **{f"{n}s{s}": _kind(true_weights=True, iters=1, last="net", net=(n, s)) for n in NETS for s in NET_SEEDS},
    **{f"netRs{s}": _kind(true_weights=True, iters=1, last="net_regression", net=("net2", s)) for s in NET_SEEDS},
}


class Task(NamedTuple):
    kind: str
    truth: str
    seed: int

    @property
    def tid(self) -> str:
        return f"lp_{self.kind}_{self.truth}_s{self.seed}"


def _tasks(kinds, truths, seed) -> list[Task]:
    return [Task(k, t, seed) for k in kinds for t in truths]


def declared() -> dict[str, list[Task]]:
    """The declaration's four groups. Refuses any other number of runs."""
    one, two = SPLITS
    out = {
        "first split": _tasks(("today", "startG", "startW"), (*JUDGED["A"], NOMINAL), one) + [Task("today", "nuwro", one)]
        + _tasks(("cont",), (*JUDGED["C"], NOMINAL), one) + _tasks(("plain", "clusters"), (*JUDGED["D"], NOMINAL), one)
        + _tasks(("shuffled",), ("q3", "gibuu", "protons"), one) + _tasks(("truecols",), ("q3", "gibuu"), one)
        + [Task("untraced", "gibuu", one)],
        "second split": _tasks(("today", "startG", "startW"), JUDGED["A"], two) + [Task("today", "nuwro", two)]
        + _tasks(("cont",), JUDGED["C"], two) + _tasks(("plain", "clusters"), JUDGED["D"], two)
        + [Task("shuffled", "protons", two)],
        "N, trees": _tasks(("opS", "opL", "opR", "opC"), (*JUDGED["N"], NOMINAL), one),
        "N, networks": _tasks([k for k in KINDS if k.startswith("net")], JUDGED["N"], one) + [Task("net2s1", NOMINAL, one)],
    }
    counts = {k: len(set(v)) for k, v in out.items()}
    everything = [t for v in out.values() for t in v]
    if counts != N_RUNS or len(set(everything)) != len(everything) or sum(counts.values()) != 86:
        raise ValueError(f"not the declared numbers of runs: {counts}")
    return out


N_RUNS = {"first split": 33, "second split": 22, "N, trees": 12, "N, networks": 19}
# the first job: one run of each kind that costs a different time, all at GiBUU and the first split
FIRST = tuple(Task(k, "gibuu", SPLITS[0]) for k in ("untraced", "today", "cont", "clusters", "opS", "opL", "net1s1", "net2s1", "netRs1"))
JOBS = ("first", "trees", "nets")


def rate_of(kind: str) -> str:
    """The name under which a kind's time is kept: the training seeds of one network cost the same."""
    return kind.rsplit("s", 1)[0] if KINDS[kind]["net"] else kind


def tasks_of(job: str, net_seeds: int = 3) -> list[Task]:
    """A job's runs, longest first. With ``net_seeds`` = 2 every network goes without its third seed (section 8)."""
    if net_seeds not in (2, 3):
        raise ValueError("a network has two or three training seeds")
    return sorted((t for t in _tasks_of(job) if KINDS[t.kind]["net"] is None or KINDS[t.kind]["net"][1] <= net_seeds),
                  key=lambda t: (-SECONDS[rate_of(t.kind)], t.tid))


def _tasks_of(job: str) -> list[Task]:
    everything = [t for v in declared().values() for t in v]
    if job == "first":
        return list(FIRST)
    if job not in JOBS:
        raise ValueError(f"unknown job {job!r}")
    return [t for t in everything if t not in FIRST and t.kind.startswith("net") == (job == "nets")]


def parts_of(t: Task) -> set[str]:
    """The tests that a run belongs to: what its loss or failed control voids."""
    if t.kind == "untraced":
        return set("ACDN")
    if KINDS[t.kind]["true_weights"]:
        return {"N"}
    if not KINDS[t.kind]["background"]:
        return {"D"}
    if t.kind == "cont":
        return {"C"}
    if t.kind == "today":
        return {x for x in "AC" if t.truth in (*JUDGED[x], NOMINAL)}
    return {"A"}
