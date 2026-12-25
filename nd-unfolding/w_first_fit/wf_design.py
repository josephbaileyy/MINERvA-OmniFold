#!/usr/bin/env python3
"""The sixteen runs of the test without W (NOTE_SHA256 below, section 2): what each one is, and their number.

The four kinds have the settings of the loop tests' "today" (``lp_design``). They are added to ``lp_design.KINDS``, so that
``lp_probe`` runs and checks them as it does its own; what differs from today is in ``CHANGES`` alone.
MEASURES: nothing. CANNOT AUTHORIZE: a run.
"""
from __future__ import annotations

import sys
from pathlib import Path

_LOOP = Path(__file__).resolve().parents[1] / "loop_tests"
if str(_LOOP) not in sys.path:
    sys.path.insert(0, str(_LOOP))
import lp_design as D  # noqa: E402

NOTE_SHA256 = "bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579"
Task, SPLITS = D.Task, D.SPLITS
TRUTHS = ("q3", "gibuu", "nuwro")
AXES = ("pt", "pz", "eavail", "q3", "W")  # the measured columns, in the file's order
NO_W = AXES[:4]
CHANGES = {  # kind -> what the first fit sees, and the seed of the rounding repeat
    "wless": {"first_fit": NO_W, "jitter": None},
    "round1": {"first_fit": AXES, "jitter": 1},
    "round2": {"first_fit": AXES, "jitter": 2},
    "again": {"first_fit": AXES, "jitter": None},  # control 2
}
D.KINDS.update({k: D._kind() for k in CHANGES})
SECONDS = 674.0  # the slowest of FD-PRR's runs without W, eight at once
D.SECONDS.update(dict.fromkeys(CHANGES, SECONDS))
LANES, JOB, JOB_NAME = D.LANES, "w", "loop_w"
LIMIT_MIN = 36  # the cap, 0.6 node-hours
CONTROL = Task("again", "gibuu", SPLITS[0])


def tasks() -> list[Task]:
    out = [Task("wless", t, s) for s in SPLITS for t in TRUTHS] + [CONTROL]
    out += [Task("round1", t, s) for s in SPLITS for t in TRUTHS] + [Task("round2", t, SPLITS[0]) for t in TRUTHS]
    if len(set(out)) != 16:
        raise ValueError("not the note's sixteen runs")
    return out


def reference(t: Task) -> Task:
    """Today's run at the same truth and split, made by the loop tests' own jobs."""
    return Task("today", t.truth, t.seed)


def references() -> dict[Task, str]:
    """The six runs of today's method -> the job that makes them."""
    out = {Task("today", t, s): None for s in SPLITS for t in TRUTHS}
    for job in ("first", "trees"):
        out.update({t: job for t in D.tasks_of(job) if t in out})
    if None in out.values():
        raise ValueError("a reference run belongs to no job")
    return out
