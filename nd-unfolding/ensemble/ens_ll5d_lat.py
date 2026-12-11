#!/usr/bin/env python3
"""ENSEMBLE (B), ``ll5d_b``'s lateral pieces on the union grid: the Δ_b^∪ builder and C-LAT, per
ENSEMBLE-DECLARATION.md §3.3 (C-LAT, :488-491) and §5 (:592), at revision 4.6 (6fa3a6b2). A binding candidate for the
LL5D pilot part; the compute-director binds its sha256 into that package's bound code list.

Revision 4.6 changed §3.3's SIGN (ε_b frozen per band, k the first argmax of diag B) and C-SURR's sum check, not C-LAT
(the change log, :861). The sign stays the grader's, below; this module builds the endpoint-ordered Δ_b^∪ only.

The split with tier3-design (2026-12-08): C-SURR itself (the frozen sign ε_b, the surrogate with transfer AFTER
projection, the 1e-12 gate) is the grader's, ``v2_f2d_grade.lateral_signs`` / ``surrogate_union`` /
``surrogate_c16_check``. This module only builds what the grader is handed and checks it against LL5D's own Δ_b:

* ``lateral_delta_union``: Δ_b^∪ = x^∪(endpoint 1) − x^∪(endpoint 0), each the endpoint unfold's own ``union_xsec``.
  For MINOS EACH endpoint is rescaled BEFORE the difference, endpoint i by ``scale[i, p]`` with p the union cell's
  PARENT fine pT bin (``s1_assemble.x01_scale``, ``fd_1b_score.py:174``). Scaling the difference instead is wrong:
  equal endpoints with scales 1.1 and 0.9 give a shift, not zero (read 5). A band other than MINOS takes no scale.
* ``check_lat`` (C-LAT): Δ_b^∪ × volume, summed into its parent fine cell (C-UNION (a)'s parent conservation), then
  the 16-cell functional matrix U₁₆, reproduces ``fd_1b_score.lateral_deltas``' Δ_b. C-LAT is on the endpoint-ordered
  difference, so it cannot see LL5D's sign ε_b: that is C-SURR's job (§3.3).

"Relative" (§3.3 does not define it for C-LAT) is the grader's convention for C-SURR, adopted here as C-LAT's definition:
max |ours − reference| over the 16 cells, divided by max |reference|. So a cell far below the largest is held only to
1e-12 of the largest, not of itself. A reference that is exactly zero (a vanished band) requires an exactly zero result.
C-LAT re-sums into parent fine cells, so it does not constrain how Δ_b^∪ splits within a parent: C-UNION (b) does.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import ensemble_common as ec  # noqa: E402

MINOS = "Muon_Energy_MINOS"        # s1_assemble.MINOS (the test asserts it equals the producer's)
LAT_RTOL = 1e-12                   # §3.3: C-LAT to <= 1e-12 relative
N_CELLS = 16                       # LL5D's reporting cells (U₁₆'s rows)
SIDE_KEYS = ("meta", "union_xsec")


def side_union(side_path: Path, fine_edges) -> tuple[np.ndarray, list]:
    """An endpoint's (or any product's) side file: its ``union_xsec`` as a union-grid density, and the union edges.
    Refuses a side file whose union or fine edges are not those of ``fine_edges`` (the recorded digests, then the
    arrays themselves)."""
    _, side = ec.read_npz_hashed(Path(side_path))
    fe = [np.asarray(e, float) for e in fine_edges]
    ue = ec.union_edges(fe)
    missing = [k for k in (*SIDE_KEYS, *(f"union_edges_{k}" for k in range(len(ue)))) if k not in side]
    if missing:
        raise ec.Refused(f"{Path(side_path).name}: no {', '.join(missing)}")
    meta = json.loads(str(side["meta"]))
    if meta.get("fine_edges_sha256") != ec.edges_sha256(fe):
        raise ec.Refused(f"{Path(side_path).name}: its fine edges are not this grid's")
    if meta.get("union_edges_sha256") != ec.edges_sha256(ue):
        raise ec.Refused(f"{Path(side_path).name}: its union edges are not this grid's")
    for k, e in enumerate(ue):
        if not np.array_equal(np.asarray(side[f"union_edges_{k}"], float), e):
            raise ec.Refused(f"{Path(side_path).name}: union_edges_{k} differs from the grid's")
    x = np.asarray(side["union_xsec"], np.float64)
    shape = tuple(len(e) - 1 for e in ue)
    if x.shape != shape:
        raise ec.Refused(f"{Path(side_path).name}: union_xsec has shape {x.shape}, the grid {shape}")
    return x, ue


def lateral_delta_union(band: str, x0, x1, ue, fine_edges, scale=None) -> np.ndarray:
    """Δ_b^∪ on the union grid (shape of ``ue``). ``scale`` is the (2, n_fine_pT) X01 rescale, required for MINOS
    and refused for any other band."""
    shape = tuple(len(e) - 1 for e in ue)
    x0, x1 = np.asarray(x0, np.float64).reshape(shape), np.asarray(x1, np.float64).reshape(shape)
    if band == MINOS:
        if scale is None:
            raise ec.Refused("MINOS: the X01 rescale is required")
        s = np.asarray(scale, np.float64)
        n_pt = len(np.asarray(fine_edges[0])) - 1
        if s.shape != (2, n_pt):
            raise ec.Refused(f"MINOS: the X01 rescale has shape {s.shape}, not (2, {n_pt})")
        parent = ec.union_to_fine_pt(ue, fine_edges)                 # each union pT bin's parent fine pT bin
        lift = (slice(None),) + (None,) * (len(shape) - 1)
        x0 = x0 * s[0][parent][lift]
        x1 = x1 * s[1][parent][lift]
    elif scale is not None:
        raise ec.Refused(f"{band}: only MINOS takes the X01 rescale")
    return x1 - x0


def union_to_fine(xu, ue, fine_edges) -> np.ndarray:
    """A union-grid density as the fine-grid density that conserves each parent's integral (C-UNION (a)): flat, C order,
    the fine grid's cells (the order ``s1_assemble.functional_matrix`` multiplies)."""
    fe = [np.asarray(e, float) for e in fine_edges]
    fshape = tuple(len(e) - 1 for e in fe)
    m = ec.union_to_fine_pt(ue, fe)
    agg = np.zeros(fshape)
    np.add.at(agg, m, np.asarray(xu, np.float64).reshape(tuple(len(e) - 1 for e in ue)) * ec.volume(ue))
    return (agg / ec.volume(fe)).ravel(order="C")


def check_lat(band: str, delta_u, ue, fine_edges, U16, delta_ref) -> dict:
    """C-LAT for one lateral pair: U₁₆ (Δ_b^∪ carried to the fine grid) against LL5D's 16-cell Δ_b. Returns a record
    with ``pass``; it never raises on a miss (the caller decides; the class is then not accepted)."""
    ours = np.asarray(U16, np.float64) @ union_to_fine(delta_u, ue, fine_edges)
    ref = np.asarray(delta_ref, np.float64)
    if ours.shape != (N_CELLS,) or ref.shape != (N_CELLS,):     # an empty pair would pass vacuously, a (1,) broadcast
        raise ec.Refused(f"C-LAT {band}: shapes {ours.shape} and {ref.shape}, not ({N_CELLS},)")
    scale = float(np.max(np.abs(ref)))
    miss = float(np.max(np.abs(ours - ref)))
    if scale == 0.0:
        rel, ok = (0.0 if miss == 0.0 else float("inf")), miss == 0.0
    else:
        rel = miss / scale
        ok = rel <= LAT_RTOL
    return {"band": band, "max_rel": rel, "rtol": LAT_RTOL, "vanished": scale == 0.0, "pass": bool(ok)}
