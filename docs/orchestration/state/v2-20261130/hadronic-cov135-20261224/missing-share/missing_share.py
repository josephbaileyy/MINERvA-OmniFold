#!/usr/bin/env python3
"""The share of the cross section that is in none of the five hadronic spectra, because an event's true q3 or W is undefined.

    python3 -I -B missing_share.py TABLE139 WEIGHTS135 MINOS_X01 > missing-share.json

Reading D of LL5D-139 (section 5) and HADRONIC-COV-135 (section 5) want it at each tune. It needs no tune's ratio file. A tune changes only the events
inside the five-observable grid, and rescales them so that their summed weight stays what it was (s5e_deform.ratio_weight: rows outside the grid keep weight 1).
So the share of the summed weight is the same number at both tunes and in the prior. As a cross section, each event also counts with 1 / flux of its
pT bin. A tune can move weight between pT bins, so that share has bounds: all inside weight at the pT bin with the largest flux, or at the one with the smallest.

Reads true coordinates and prior weights only: no unfolded value and no pseudo-experiment."""
import hashlib, json, sys
import numpy as np

PINS = ("a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e", "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6",
        "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d")
PT = np.array([0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5])
ROWS = 32_849_103


def columns(path, want, names):
    with open(path, "rb") as fh:
        if hashlib.file_digest(fh, "sha256").hexdigest() != want:
            raise SystemExit(f"STOP: {path.rsplit('/', 1)[-1]} is not at its sha256")
        fh.seek(0)
        with np.load(fh, allow_pickle=False) as z:
            return [z[n] for n in names]


def main(table, weights, minos):
    cell, pt, q3, w_had, w = columns(table, PINS[0], ("fine_index", "truth_pt", "truth_q3", "truth_W", "w_prior"))
    (cell135,), (phi,) = columns(weights, PINS[1], ("fine_index",)), columns(minos, PINS[2], ("phi_cv",))
    undefined, out = (q3 == -9999) | (w_had == -9999), cell < 0
    if not (cell.size == cell135.size == ROWS and np.array_equal(undefined, out) and np.array_equal(out, cell135 < 0)):
        raise SystemExit("STOP: the rows outside the grid are not exactly those with an undefined q3 or W, at both masses")
    if not (phi.shape == (PT.size - 1,) and (phi > 0).all() and np.isfinite(w).all() and (w >= 0).all() and pt.min() >= 0 and pt.max() <= PT[-1]):
        raise SystemExit("STOP: a weight, a flux or a pT is not usable")
    f = 1 / phi[np.clip(np.searchsorted(PT, pt, side="right") - 1, 0, phi.size - 1)]
    a, b = float((w * f)[out].sum()), float(w[~out].sum())
    return {"schema": "hadronic-missing-share/1", "events": int(out.sum()), "of": ROWS, "q3_undefined": int((q3 == -9999).sum()), "W_undefined": int((w_had == -9999).sum()),
            "share_of_summed_weight_both_tunes_and_prior": float(w[out].sum() / w.sum()),
            "share_of_cross_section_prior": a / float((w * f).sum()), "share_of_cross_section_bounds_any_tune": [a / (a + b / phi.min()), a / (a + b / phi.max())],
            "same_events_at_135_MeV": True, "completeness": "taken as 1", "inputs_sha256": PINS, "numpy": np.__version__}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:]), indent=1))
