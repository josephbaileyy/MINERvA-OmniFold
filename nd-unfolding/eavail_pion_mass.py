"""Truth E_avail's charged-pion constant: v1's 135 MeV, v2's 139.57 MeV, and the exact shift between them.

EAVAIL139 (docs/orchestration/state/v2-20261130/eavail139/), Route A; design EAVAIL139-CODE-DESIGN.md D1, D2,
D5 and D6.

``CVUniverse::GetEAvailableTrue`` sums (E - m) over final-state charged pions. Every event loop written before
the v2 switch used m = 135 MeV. ``MC_npip`` counts the charged pions with E - 139.57 MeV > 0, so

    E_avail(139.57) = E_avail(135) - (139.57 - 135) / 1000 * MC_npip          [GeV]

holds for every event, except one holding a charged pion stored with E <= 139.57 MeV. The declaration's
C-EXACT measured none in MP-2's join (0 of 34,858,834).

Which constant built a file:
- An event loop built after site 1's change writes a ``TNamed`` named ``LOOP_MARKER`` whose title is the
  constant in MeV.
- A file without the marker is a 135 file, but only if its mtime is before ``MARKER_REQUIRED_SINCE_UTC``.
  That cutoff is earlier than any possible merge of site 1, so the rule can only refuse more files, never
  fewer. A copy that reset its mtime refuses as well, so the check fails closed.
- Every dump records its target constant under ``DUMP_KEY``. A dump without the key is a 135 dump.

MEASURES: nothing. CANNOT AUTHORIZE: any run, dump or change to a v1 product.
"""
from __future__ import annotations

import calendar
import math
import time

import numpy as np

LOOP_MPI_MEV_V1 = 135.0
MPI_PM_MEV = 139.57
ALLOWED_MEV = (LOOP_MPI_MEV_V1, MPI_PM_MEV)

LOOP_MARKER = "eavail_mass_pion_MeV"
DUMP_KEY = "eavail_pion_mass_mev"
MARKER_REQUIRED_SINCE_UTC = "2026-11-30T00:00:00Z"
MARKER_REQUIRED_SINCE_EPOCH = calendar.timegm(time.strptime(MARKER_REQUIRED_SINCE_UTC, "%Y-%m-%dT%H:%M:%SZ"))

SENTINEL_BELOW = -9000.0


class EavailMassError(RuntimeError):
    """A refusal: the constant of a file or dump is unknown, mixed, or not the one required."""


def check_mass(mev) -> float:
    """Return ``mev`` as a float if it is exactly one of ``ALLOWED_MEV``; refuse anything else."""
    try:
        m = float(mev)
    except (TypeError, ValueError):
        raise EavailMassError(f"charged-pion constant {mev!r} is not a number") from None
    if m not in ALLOWED_MEV:
        raise EavailMassError(f"charged-pion constant {m!r} MeV is not one of {ALLOWED_MEV}")
    return m


def per_pion_shift_gev(loop_mev, target_mev) -> float:
    """GeV to subtract per counted charged pion: 0 when the two agree; refuses an un-shift."""
    loop, target = check_mass(loop_mev), check_mass(target_mev)
    if loop == target:
        return 0.0
    if (loop, target) == (LOOP_MPI_MEV_V1, MPI_PM_MEV):
        return (MPI_PM_MEV - LOOP_MPI_MEV_V1) / 1000.0
    raise EavailMassError(f"refusing to move truth E_avail from {loop} MeV to {target} MeV: only "
                          f"{LOOP_MPI_MEV_V1} -> {MPI_PM_MEV} is exact (MC_npip counts pions above 139.57)")


def shift_eavail_gev(eavail, npip, loop_mev, target_mev):
    """Truth E_avail [GeV] built with ``loop_mev``, re-expressed with ``target_mev``.

    Returns ``(values, n_sentinel)``. ``values`` is float64 and has ``eavail``'s shape. Rows that are
    non-finite or at or below ``SENTINEL_BELOW`` pass through unchanged, and ``n_sentinel`` counts them.
    ``npip`` must be non-negative whole numbers of the same shape."""
    ea = np.asarray(eavail, dtype=np.float64)
    n = np.asarray(npip)
    if ea.shape != n.shape:
        raise EavailMassError(f"eavail shape {ea.shape} != npip shape {n.shape}")
    nf = n.astype(np.float64)
    if n.size and (not np.all(np.isfinite(nf)) or np.any(nf < 0) or np.any(nf != np.round(nf))):
        raise EavailMassError("MC_npip must be non-negative whole numbers")
    d = per_pion_shift_gev(loop_mev, target_mev)
    sentinel = ~np.isfinite(ea) | (ea <= SENTINEL_BELOW)
    out = ea.copy()
    if d != 0.0:
        live = ~sentinel
        out[live] = ea[live] - d * nf[live]
    return out, int(sentinel.sum())


def loop_mass_from_tfile(tfile, mtime_epoch) -> float:
    """The constant that built an omnifile (an open ``ROOT.TFile``), from its marker or its age.

    ``mtime_epoch`` is the file's mtime (``os.stat``), which the caller reads."""
    obj = tfile.Get(LOOP_MARKER)
    if obj:
        return check_mass(obj.GetTitle())
    if not (isinstance(mtime_epoch, (int, float)) and math.isfinite(mtime_epoch)):
        raise EavailMassError(f"no {LOOP_MARKER} marker and no usable mtime ({mtime_epoch!r})")
    if mtime_epoch >= MARKER_REQUIRED_SINCE_EPOCH:
        raise EavailMassError(
            f"omnifile has no {LOOP_MARKER} marker but was written at or after "
            f"{MARKER_REQUIRED_SINCE_UTC}; a missing marker cannot be read as 135 MeV on a new file")
    return LOOP_MPI_MEV_V1


def resolve_loop_mass(tfile, mtime_epoch, target_mev) -> float:
    """The loop constant a dump or unfold must assume, given its target (D2, D4).

    A v2 target (139.57) applies ``loop_mass_from_tfile``'s full rule, including the mtime cutoff. A v1
    target (135) reads only the marker: a 139.57 marker returns 139.57 (so ``per_pion_shift_gev`` refuses
    the un-shift), and an unmarked file is 135 exactly as before this package. v1 commands therefore keep
    their behaviour on unmarked files, while v2 commands are strict."""
    target = check_mass(target_mev)
    if target == MPI_PM_MEV:
        return loop_mass_from_tfile(tfile, mtime_epoch)
    obj = tfile.Get(LOOP_MARKER)
    return check_mass(obj.GetTitle()) if obj else LOOP_MPI_MEV_V1


def eavail_pion_for(tfile, mtime_epoch, target_mev, axis_names):
    """``(loop, target)`` for the collectors' ``eavail_pion``, or ``None`` when nothing moves.

    Refuses a 139.57 -> 135 request, and a v2 target on an unmarked file written after the cutoff."""
    loop = resolve_loop_mass(tfile, mtime_epoch, target_mev)
    if per_pion_shift_gev(loop, target_mev) == 0.0 or "eavail" not in list(axis_names):
        return None
    return (loop, check_mass(target_mev))


def dump_mass(dump) -> float:
    """The target constant a dump (an npz mapping) records; 135 when it records none."""
    if DUMP_KEY in dump:
        return check_mass(np.asarray(dump[DUMP_KEY]).item())
    return LOOP_MPI_MEV_V1


def require_dump_mass(dump, target_mev, name="dump") -> None:
    """D5's preflight: refuse a dump whose constant is not ``target_mev``."""
    want = check_mass(target_mev)
    got = dump_mass(dump)
    if got != want:
        raise EavailMassError(f"{name} carries truth E_avail at {got} MeV; {want} MeV is required")
