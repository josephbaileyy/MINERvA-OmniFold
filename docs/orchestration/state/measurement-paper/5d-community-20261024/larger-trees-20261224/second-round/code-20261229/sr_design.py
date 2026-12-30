#!/usr/bin/env python3
"""The runs of the second round's first tests of methods 1, 3 and 1 + 3 (rules b1b7b75b, section 4, with ADDENDUM-1).

``CASES`` are the three lists that the rules allow; the director says which one runs. A task is (kind, truth, split); every kind is
today's method without background, except for what ``KINDS`` names. MEASURES: nothing. CANNOT AUTHORIZE: a run.
"""
from __future__ import annotations

from typing import NamedTuple

RULES_SHA256 = "b1b7b75b68ed4ac46df8426feab917205c98a33cf5db9b24e4a4bdb6ee5a0f5e"
ADDENDUM_SHA256 = "bf0245e701378e3b88bf387ad034f08ba8d4e2374b0ba995e920abe089b55a77"
SPLITS = (997000, 997001)
NOMINAL = "nominal"
COMMON = ("q3", "gibuu", "nuwro", "protons")  # G is taken over these four
TRUTHS = (*COMMON, "neutrons", NOMINAL)
ITERS = 5

# first: the first fit's extra columns; true: those of the last fit and of the fit for missed events
KINDS = {"plain": {"first": None, "true": None}, "m1": {"first": "fifteen", "true": None}, "m3": {"first": None, "true": "four"},
         "m13": {"first": "fifteen", "true": "four"}, "m1x": {"first": "shuffled", "true": None}, "m13x": {"first": "shuffled", "true": "four"},
         "m3c": {"first": None, "true": "constant"}}
METHODS = {"1": "m1", "3": "m3", "1 + 3": "m13"}
SHUFFLED = {"1": "m1x", "1 + 3": "m13x"}  # printed beside method 1, or beside 1 + 3 if 1 doesn't run
COLUMNS = {None: 0, "fifteen": 15, "shuffled": 15, "four": 4, "constant": 4}
CASES = {"all": ("1", "3", "1 + 3"), "3 alone": ("3",), "3 and 1 + 3": ("3", "1 + 3")}
N_RUNS = {"all": 43, "3 alone": 15, "3 and 1 + 3": 32}
CAP_H = {"all": 1.5, "3 alone": 0.8, "3 and 1 + 3": 1.2}


class Task(NamedTuple):
    kind: str
    truth: str
    seed: int

    @property
    def tid(self) -> str:
        return f"sr_{self.kind}_{self.truth}_s{self.seed}"


SAME = Task("plain", "gibuu", SPLITS[0])  # must equal test D's stored run bit for bit
CONSTANT = Task("m3c", "gibuu", SPLITS[0])  # must equal SAME bit for bit


def tasks(case: str) -> list[Task]:
    """The runs of one case, controls first. Refuses any other number than the rules'."""
    ms = CASES[case]
    out = [SAME, CONSTANT, *(Task("plain", "neutrons", s) for s in SPLITS)]
    for m in ms:
        out += [Task(METHODS[m], t, s) for t in (*COMMON, "neutrons") for s in SPLITS] + [Task(METHODS[m], NOMINAL, SPLITS[0])]
    shuffled = next((SHUFFLED[m] for m in ms if m in SHUFFLED), None)
    if shuffled:
        out += [Task(shuffled, t, s) for t in ("q3", "gibuu", "protons") for s in SPLITS]
    if len(set(out)) != len(out) or len(out) != N_RUNS[case]:
        raise ValueError(f"{len(out)} runs, not {N_RUNS[case]}")
    return out


def needs(t: Task) -> set[str]:
    """What a task reads from the columns' file."""
    k = KINDS[t.kind]
    return ({"fifteen"} if k["first"] else set()) | ({"four"} if k["true"] == "four" else set()) | \
        ({"n_protons"} if t.truth == "protons" else {"neutron_energy"} if t.truth == "neutrons" else set())
