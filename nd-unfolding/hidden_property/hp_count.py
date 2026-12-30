"""Steps 1 and 2 of HIDDEN-PLAN.md (e49b6296...) with its addenda: count the events of each class in each fine cell.
Simulated and generated events only.

This file holds what is the same for every source: the particle list, the classes, the match of two files, the fine cells with
one axis halved, and the tables that hp_cost.py reads. It opens no file. The readers of the event files are separate.

A list P has shape (events, 12, 5): total energy, px, py, pz in MeV and the PDG code, sorted by energy, zeros where empty.
MEASURES: nothing by itself. CANNOT AUTHORIZE: a count, or a change of a number, a method or an uncertainty.
"""
from __future__ import annotations

import numpy as np

import hp_cost as C

SLOTS = 12
M_P, M_N, M_PI, M_PI0 = 938.27, 939.565, 139.57, 134.977    # MeV; M_P and M_PI are the event loop's (CVUniverse.h)
LOOP_PI = 135.0            # the pion mass in the particle file's available energy
PROTON_KE, NEUTRON_KE, PION_KE = 100.0, 50.0, 200.0         # MeV, the plan's thresholds
ANGLES = (30.0, 60.0)      # degrees
PI0_WINDOW = 5.0           # MeV: two photons this close to the neutral pion's mass count as one neutral pion
LEFT_OUT = (12, 13, 14, 16)                                 # the event loop's list leaves out the muon and the neutrinos
NOT_STRANGE = (331, 333)   # eta' and phi: a strange quark and its antiparticle
PROPERTIES = {"main": 13, "protons": 4, "pions": 3, "pion_energy": 3, "neutral_pions": 2, "neutrons": 3, "proton_angle": 4}
AXES = ("pt", "pz", "eavail", "q3", "W")
OPEN_SPLIT = {"eavail": 6.0, "q3": 4.0, "W": 4.0}           # ADDENDUM-1.md, point 2
EAVAIL_TOL, CHECK_LIMIT = 0.01, 1e-6                        # MeV; the share of events that may fail a check
F32 = float(np.finfo(np.float32).eps)

need = C.need


# ------------------------------------------------------------------------------------------- the list
def listed(event, pdg, p4, n_events: int) -> tuple[np.ndarray, np.ndarray]:
    """The 12 particles with the most energy of each event, as our file keeps them, and each event's number before the cut.

    ``event``: each particle's event (0 to n_events - 1), ``p4``: (particles, 4) in MeV."""
    event, pdg, p4 = np.asarray(event, np.int64), np.asarray(pdg, np.int64), np.asarray(p4, float)
    need(event.shape == pdg.shape and p4.shape == (len(event), 4), "the particle columns differ in length")
    need(np.all(np.isfinite(p4)) and np.all((event >= 0) & (event < n_events)), "a particle has no event or isn't finite")
    on = ~np.isin(np.abs(pdg), LEFT_OUT)
    event, pdg, p4 = event[on], pdg[on], p4[on]
    order = np.lexsort((-p4[:, 0].astype(np.float32), event))       # stable, like the file's own order
    event, pdg, p4 = event[order], pdg[order], p4[order]
    n = np.bincount(event, minlength=n_events)
    place = np.arange(len(event)) - (np.cumsum(n) - n)[event]
    keep = place < SLOTS
    P = np.zeros((n_events, SLOTS, 5), np.float32)
    P[event[keep], place[keep], :4] = p4[keep]
    P[event[keep], place[keep], 4] = pdg[keep]
    return P, n


def strange(code: np.ndarray) -> np.ndarray:
    """Kaons and every other hadron with net strangeness, from the quark digits of the PDG code."""
    a = np.abs(code)
    digits = (a // 10 % 10 == 3) | (a // 100 % 10 == 3) | (a // 1000 % 10 == 3)
    hadron = (a > 100) & (a < 100000)
    return hadron & (digits | (a == 130)) & ~np.isin(a % 1000 + 1000 * (a // 1000 % 10), NOT_STRANGE)


def neutral_pion(P: np.ndarray, code: np.ndarray) -> np.ndarray:
    """Whether an event has a neutral pion, stored as such or as two photons."""
    has = np.any(code == 111, 1)
    some = np.flatnonzero(~has & ((code == 22).sum(1) >= 2))
    a, b = np.triu_indices(SLOTS, 1)
    for part in np.array_split(some, len(some) // 50_000 + 1):
        g, on = P[part, :, :4].astype(float), code[part] == 22
        s = g[:, a] + g[:, b]
        m = np.sqrt(np.maximum(s[..., 0] ** 2 - (s[..., 1:] ** 2).sum(-1), 0))
        has[part] = np.any(on[:, a] & on[:, b] & (np.abs(m - M_PI0) <= PI0_WINDOW), 1)
    return has


def beam_direction(P: np.ndarray, weight: np.ndarray) -> np.ndarray:
    """The neutrino's direction in P's frame, measured: over all azimuths of the muon, the hadrons' summed momentum points along it."""
    p = (np.asarray(weight, float)[:, None] * P[..., 1:4].astype(float).sum(1)).sum(0)
    need(np.linalg.norm(p) > 0, "the hadrons have no momentum")
    return p / np.linalg.norm(p)


def classes(P: np.ndarray, beam=(0.0, 0.0, 1.0)) -> dict[str, np.ndarray]:
    """Each event's class for the main property and for the six single ones. ``beam``: the neutrino's direction in P's frame."""
    need(P.ndim == 3 and P.shape[1:] == (SLOTS, 5), "not a list of particles")
    beam = np.asarray(beam, float)
    need(abs(np.linalg.norm(beam) - 1) < 1e-9, "the beam's direction isn't a unit vector")
    E, code = P[..., 0].astype(float), np.rint(P[..., 4]).astype(np.int64)
    need(np.all((code != 0) | (E == 0)), "a particle has no code")
    proton = (code == 2212) & (E - M_P > PROTON_KE)
    pion = np.abs(code) == 211
    n_p, n_pi = np.minimum(proton.sum(1), 3), np.minimum(pion.sum(1), 2)
    fastest = np.where(pion, E - M_PI, -np.inf).max(1)
    neutrons = ((code == 2112) & (E - M_N > NEUTRON_KE)).sum(1)
    best = np.where(proton, E, -np.inf).argmax(1)
    p = P[np.arange(len(P)), best, 1:4].astype(float)
    size = np.linalg.norm(p, axis=1)
    cos = np.divide(p @ beam, size, out=np.ones(len(P)), where=size > 0)
    angle = np.degrees(np.arccos(np.clip(cos, -1, 1)))
    return {"main": np.where(strange(code).any(1), C.STRANGE, n_pi * C.N_PROTON + n_p), "protons": n_p, "pions": n_pi,
            "pion_energy": np.where(n_pi == 0, 0, np.where(fastest < PION_KE, 1, 2)),
            "neutral_pions": neutral_pion(P, code).astype(int), "neutrons": np.minimum(neutrons, 2),
            "proton_angle": np.where(n_p == 0, 0, 1 + np.searchsorted(ANGLES, angle, side="right"))}


def available_energy(P: np.ndarray, pion_mass: float) -> np.ndarray:
    """The event loop's available energy (CVUniverse::GetEAvailableTrue), in MeV, from the listed particles."""
    E, code = P[..., 0].astype(float), np.rint(P[..., 4]).astype(np.int64)
    mass = np.where(np.abs(code) == 211, pion_mass, np.where(code == 2212, M_P, 0))
    return np.where(np.isin(np.abs(code), (22, 111, 211)) | (code == 2212), E - mass, 0).sum(1)


# ------------------------------------------------------------------------------------------- the match (ADDENDUM-2.md)
def keys(pt, pz, q3) -> np.ndarray:
    """One key for each event: the three 32-bit numbers, bit for bit."""
    cols = [np.asarray(x) for x in (pt, pz, q3)]
    need(all(x.dtype == np.float32 for x in cols), "the match needs the numbers as stored, in 32 bits")
    out = np.empty(len(cols[0]), [("a", "<u4"), ("b", "<u4"), ("c", "<u4")])
    for name, x in zip("abc", cols):
        out[name] = x.view(np.uint32)
    return out


def match(mine: np.ndarray, other: np.ndarray) -> np.ndarray:
    """For each key of ``mine`` its row in ``other``, or -1. A key that occurs twice in either file has no match."""
    both = np.concatenate([mine, other])
    ab, c = both["a"].astype(np.uint64) << np.uint64(32) | both["b"], both["c"]
    order = np.lexsort((c, ab))
    ab, c = ab[order], c[order]
    first = np.ones(len(order), bool)
    first[1:] = (ab[1:] != ab[:-1]) | (c[1:] != c[:-1])
    number = np.empty(len(order), np.int64)
    number[order] = np.cumsum(first) - 1
    n, a, b = int(first.sum()), number[:len(mine)], number[len(mine):]
    in_mine, in_other = np.bincount(a, minlength=n), np.bincount(b, minlength=n)
    row = np.full(n, -1, np.int64)
    row[b] = np.arange(len(other))
    row[(in_mine != 1) | (in_other != 1)] = -1
    return row[a]


def check_match(P: np.ndarray, stored_135: np.ndarray, december: np.ndarray) -> dict:
    """The two controls of ADDENDUM-2.md, point 4, on the matched events with fewer than 12 listed particles. ``stored_135``
    and ``december``: the available energy in the particle file (135 MeV) and in December's file (139.57 MeV), in GeV."""
    E, code = P[..., 0].astype(float), np.rint(P[..., 4]).astype(np.int64)
    short = (code != 0).sum(1) < SLOTS         # by the code: a listed particle could have no energy
    s, d = 1000 * np.asarray(stored_135, float)[short], 1000 * np.asarray(december, float)[short]
    pions = ((np.abs(code) == 211) & (E > M_PI)).sum(1)[short]
    tol = EAVAIL_TOL + F32 * (np.abs(s) + np.abs(d) + SLOTS * E[short].sum(1))
    bad = {"match": ~(np.abs(s - (M_PI - LOOP_PI) * pions - d) <= tol),
           "list": ~(np.abs(s - available_energy(P[short], LOOP_PI)) <= tol)}
    out = {k: {"events": int(short.sum()), "failed": int(v.sum())} for k, v in bad.items()}
    # Printed only: with a full list, what is left must come from charged pions that the list lost, so it is 0, 4.57, 9.14 ... MeV.
    s, d = 1000 * np.asarray(stored_135, float)[~short], 1000 * np.asarray(december, float)[~short]
    left = s - (M_PI - LOOP_PI) * ((np.abs(code) == 211) & (E > M_PI)).sum(1)[~short] - d
    k = np.maximum(np.rint(left / (M_PI - LOOP_PI)), 0)
    odd = ~(np.abs(left - k * (M_PI - LOOP_PI)) <= EAVAIL_TOL + F32 * (np.abs(s) + np.abs(d)))
    return {**out, "full_list": {"events": int((~short).sum()), "failed": int(odd.sum())}}


def controls(parts: list[dict]) -> dict:
    """The parts' counts added up, and the verdict: a control needs events, and at most CHECK_LIMIT of them may fail."""
    out = {k: {x: sum(p[k][x] for p in parts) for x in ("events", "failed")} for k in ("match", "list", "full_list")}
    ok = {k: out[k]["events"] > 0 and out[k]["failed"] <= CHECK_LIMIT * out[k]["events"] for k in ("match", "list")}
    return {**out, "pass": all(ok.values())}


# ------------------------------------------------------------------------------------------- fine cells
def halved(edges: list[np.ndarray], axis: str | None) -> tuple[list[np.ndarray], np.ndarray]:
    """The five axes' edges with one axis halved, and for each new fine cell the old one."""
    out, k = [np.asarray(e, float) for e in edges], None
    shape = [len(e) - 1 for e in out]
    if axis is not None:
        k = AXES.index(axis)
        e = out[k]
        mid = (e[1:] + e[:-1]) / 2
        if axis in OPEN_SPLIT:
            mid[-1] = OPEN_SPLIT[axis]
        need(np.all((mid > e[:-1]) & (mid < e[1:])), "a bin's splitting point lies outside it")
        out[k] = np.sort(np.concatenate([e, mid]))
    old = np.indices([len(e) - 1 for e in out]).reshape(5, -1)
    if k is not None:
        old[k] //= 2
    return out, np.ravel_multi_index(old, shape)


def fine(coords: np.ndarray, edges: list[np.ndarray]) -> np.ndarray:
    """Each event's fine cell in C order, -1 outside; the last edge belongs to the last bin (s5e_trace.flat_index)."""
    shape, ok, part = [len(e) - 1 for e in edges], np.ones(len(coords), bool), []
    for k, e in enumerate(edges):
        x = np.asarray(coords[:, k], float)
        i = np.searchsorted(e, x, side="right") - 1
        i[x == e[-1]] = len(e) - 2
        ok &= (i >= 0) & (i < len(e) - 1)
        part.append(np.clip(i, 0, len(e) - 2))
    return np.where(ok, np.ravel_multi_index(part, shape), -1)


def cells_and_units(old: np.ndarray, cell: np.ndarray, flux: np.ndarray, completeness: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A finer grid's reporting cells and units from the old grid's."""
    unit = np.repeat(1 / np.asarray(flux, float), len(cell) // len(flux))
    unit = np.divide(unit, completeness, out=np.zeros(len(cell)), where=np.asarray(completeness) > 0)
    return cell[old], unit[old]


# ------------------------------------------------------------------------------------------- the tables
class Simulation:
    """Adds up our simulation's events, part by part."""

    def __init__(self, n_fine: int, n_class: int):
        z = lambda: {k: np.zeros((n_fine, n_class)) for k in ("n", "w", "w2")}  # noqa: E731
        self.n_fine, self.n_class, self.det, self.miss = n_fine, n_class, z(), z()
        self.unmatched = np.zeros((n_fine, 2))      # detected, missed

    def add(self, cell, klass, weight, detected, matched) -> None:
        """``klass`` counts only where ``matched``; an unmatched event's weight goes to ``unmatched``."""
        cell, klass, weight = np.asarray(cell), np.asarray(klass), np.asarray(weight, float)
        detected, matched, on = np.asarray(detected, bool), np.asarray(matched, bool), np.asarray(cell) >= 0
        for t, which in ((self.det, detected), (self.miss, ~detected)):
            pick = on & matched & which
            for k, x in C.table(cell[pick], klass[pick], weight[pick], self.n_fine, self.n_class).items():
                t[k] += x
        for i, which in enumerate((detected, ~detected)):
            pick = on & ~matched & which
            self.unmatched[:, i] += np.bincount(cell[pick], weight[pick], self.n_fine)


def generator_table(cell, klass, weight, n_fine: int, n_class: int) -> dict:
    on = np.asarray(cell) >= 0
    return C.table(np.asarray(cell)[on], np.asarray(klass)[on], np.asarray(weight, float)[on], n_fine, n_class)


# ------------------------------------------------------------------------------------------- what the report adds
def nothing_detected(det: dict, miss: dict, unmatched: np.ndarray, unit: np.ndarray, cell: np.ndarray) -> np.ndarray:
    """The weight of the fine cells without any detected event, in percent of each cell's cross section (ADDENDUM-1.md)."""
    w = unit * ((det["w"] + miss["w"]).sum(1) + unmatched.sum(1))
    on = cell >= 0
    none = on & (det["w"].sum(1) + unmatched[:, 0] == 0)
    return 100 * np.bincount(cell[none], w[none], 16) / np.bincount(cell[on], w[on], 16)


def used_up(result: dict) -> dict:
    """For the report: in each cell that can't be told because more than the limit isn't used, the line that holds the most, and
    how many cells each line leads (the director, 28 December 2026)."""
    lines = [k for k in result if k.startswith("lost_")]
    states = C.outcome(result)[1]
    lead = [lines[int(np.argmax([result[k][c] for k in lines]))] if s == "can't tell" and result["lost"][c] > C.LIMIT else None
            for c, s in enumerate(states)]
    return {"by_cell": lead, "cells": {k: lead.count(k) for k in lines},
            "error_bar_alone": sum(s == "can't tell" and result["lost"][c] <= C.LIMIT for c, s in enumerate(states))}
