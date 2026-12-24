#!/usr/bin/env python3
"""One file with everything that turns version 2's (139.57 MeV) released sixteen-cell weights into cross sections.

    env -u PYTHONPATH python nd-unfolding/weights139/grid_139.py --weights-dir DIR --out NEW.npz

constants.npz has the edges, the flux and the like, but also version 1's cross section and completeness. So the arrays that both versions share (COPIED) are
copied from it bit for bit, after a check that they are version 2's too, and version 2's completeness is added. Nothing else of version 1 is in the file.

- ``completeness``: (14, 16, 7, 7, 6), float64, axes (pT, p_parallel, E_avail, q3, W); 0 where a fine cell has no event. Worked out from the events, as
  measure_weights.py does it: the prior weight in a fine cell over the prior weight after moving the 17 events whose true variable equals a cell edge in single
  precision. It isn't a copy of the run's own array.
- ``edges_0`` to ``edges_4``, ``flux``, ``data_pot``, ``n_nucleons``, ``cm2_per_m2``, ``volume``, ``fine_to_cell``: as in constants.npz.
- ``meta``: a JSON text with the units, the event file's sha256, and the sha256 of all inputs and programs.

The whole measurement of measure_weights.py is repeated, and its result must be the committed weights139.json, or nothing is written.

MEASURES: nothing new. CANNOT AUTHORIZE: the release of the weights or of this file, which is Joseph's decision.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure_weights as M  # noqa: E402

COMMITTED = (M.REPO / "docs/orchestration/state/v2-20261130/weights139-20261223/weights139.json", "abda789013e5f32421e764e1a413d387460629b3952ff85118459c3190248101")
SAME = ("events", "completeness", "sixteen_cells", "flux", "inputs_sha256", "program_sha256")
COPIED = (*(f"edges_{i}" for i in range(5)), "flux", "data_pot", "n_nucleons", "cm2_per_m2", "volume", "fine_to_cell")


def completeness(weights_dir: Path) -> tuple[np.ndarray, dict]:
    """(the array, the measurement's record). measure_weights.py does everything; only the arrays that its ``pairs`` gets and gives are kept."""
    kept, real = {}, M.pairs

    def pairs(c, prior, table, fine, edges):
        found, second = real(c, prior, table, fine, edges)
        kept.update(c=np.where(prior > 0, second, 0.0), shape=tuple(len(e) - 1 for e in edges))
        return found, second

    with tempfile.TemporaryDirectory() as td, mock.patch.object(M, "pairs", pairs):
        M.main(["--weights-dir", str(weights_dir), "--out", f"{td}/record.json"])
        return kept["c"].reshape(kept["shape"]), json.loads(Path(td, "record.json").read_text())


def shared(weights_dir: Path) -> tuple[dict, str]:
    """(the arrays that both versions share, the sha256 of version 2's event file). The edges and the flux are checked by measure_weights.py, the others here."""
    metas = {}
    for name, (path, _) in M.WEIGHTS.items():                                 # their sha256 was checked by the measurement
        with np.load(weights_dir / path, allow_pickle=False) as z:
            metas[name] = json.loads(str(z["meta"]))
    n = metas["histogram"]["normalization"]
    events = n["input_npz_sha256"]
    with np.load(M.REPO / M.RECORDS["constants"][0], allow_pickle=False) as z:
        k = {name: z[name] for name in COPIED}
    volume = np.einsum("i,j,k,l,m->ijklm", *(np.diff(k[f"edges_{i}"]) for i in range(5))).ravel()
    for what, good in (("event file", all(m["input_npz_sha256"] == events for m in metas.values())), ("number of nucleons", float(k["n_nucleons"]) == n["n_nucleons"]), ("exposure", float(k["data_pot"]) == n["data_pot"]),
                       ("unit", float(k["cm2_per_m2"]) == 1e4), ("volumes", np.array_equal(k["volume"], volume)),
                       ("sixteen cells", np.array_equal(k["fine_to_cell"], M.s1_assemble.fine_map(M.REPO / M.RECORDS["cells"][0])))):
        if not good:
            raise M.Stop(f"STOP the {what}: not the same in constants.npz and in version 2's files")
    return k, events


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--weights-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.suffix != ".npz" or a.out.exists():
        raise M.Stop("STOP --out must be a new .npz file")
    want = json.loads(M.pinned(*COMMITTED).read_text())
    c, got = completeness(a.weights_dir)
    differ = [k for k in SAME if got[k] != want[k]]
    if differ:
        raise M.Stop(f"STOP the repeated measurement differs from the committed one in {', '.join(differ)}")
    filled, other = int((c > 0).sum()), int(((c > 0) & (np.abs(c - 1) > M.SEEN)).sum())
    if (filled, other) != (want["completeness"]["fine_cells_with_events"], want["completeness"]["fine_cells_that_differ_from_1"]):
        raise M.Stop("STOP the array and the record don't belong together")
    constants, events = shared(a.weights_dir)
    meta = {"schema": "grid139/1", "status": "PRELIMINARY until it is published", "definition": "139.57 MeV", "axes": ["pT", "p_parallel", "E_avail", "q3", "W"],
            "event_file_sha256": events, "event_key": "(event_file_sha256, entry): entry is the row's index in that file; it is not a physical event number",
            "units": {"edges": "GeV or GeV/c", "flux": "neutrinos per m^2 per POT, one value for each pT bin", "volume": "product of the five bin widths", "cm2_per_m2": "cm^2 per m^2", "data_pot": "POT"},
            "fine_index": "position in completeness, volume and fine_to_cell with the last axis fastest; -1 means that q3 or W is undefined and the event is in no cell",
            "fine_to_cell": "0 to 15 for R00 to R15, -1 for a fine cell outside the sixteen",
            "completeness": {"empty_fine_cells": 0, "fine_cells_with_events": filled, "fine_cells_that_differ_from_1": other,
                             "made_from": "the events' prior weights and true variables, not from the run's own array",
                             "largest_relative_difference_in_a_fine_cell": want["sixteen_cells"]["largest_relative_difference_in_a_fine_cell"]},
            "copied_bit_for_bit_from_constants_npz": list(COPIED), "inputs_sha256": want["inputs_sha256"], "measurement_sha256": COMMITTED[1],
            "program_sha256": {p.name: M.digest(p) for p in (Path(__file__), Path(M.__file__))}}
    with open(a.out, "xb") as f:
        np.savez_compressed(f, completeness=c, **constants, meta=np.array(json.dumps(meta)))
    print(json.dumps({"file": a.out.name, "sha256": M.digest(a.out), "event_file_sha256": events, "fine_cells_with_events": filled, "that_differ_from_1": other}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
