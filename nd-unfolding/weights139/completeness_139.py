#!/usr/bin/env python3
"""Version 2's (139.57 MeV) completeness array, as a file to go with the released sixteen-cell weights.

    env -u PYTHONPATH python nd-unfolding/weights139/completeness_139.py --weights-dir DIR --out NEW.npz

The array in constants.npz is version 1's. This one is worked out from the events, as measure_weights.py does it: the prior weight in a fine cell over the
prior weight after moving the 17 events whose true variable equals a cell edge in single precision. It isn't a copy of the run's own array. The whole
measurement is repeated here, and its result must be the committed weights139.json, or nothing is written.

The file holds ``completeness``, (14, 16, 7, 7, 6) in float64, axes (pT, p_parallel, E_avail, q3, W) with the edges of constants.npz, and 0 where a fine cell has
no event, as in constants.npz; and ``meta``, a JSON text with the inputs' and programs' sha256.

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
    other = int(((c > 0) & (np.abs(c - 1) > M.SEEN)).sum())
    if int((c > 0).sum()) != want["completeness"]["fine_cells_with_events"] or other != want["completeness"]["fine_cells_that_differ_from_1"]:
        raise M.Stop("STOP the array and the record don't belong together")
    meta = {"schema": "completeness139/1", "status": "PRELIMINARY", "definition": "139.57 MeV", "axes": ["pT", "p_parallel", "E_avail", "q3", "W"], "edges": "edges_0 to edges_4 of constants.npz",
            "empty_fine_cells": 0, "fine_cells_with_events": int((c > 0).sum()), "fine_cells_that_differ_from_1": other,
            "made_from": "the events' prior weights and true variables, not from the run's own array; agrees with the reported fine cells to the single precision of the weights",
            "largest_relative_difference_in_a_fine_cell": want["sixteen_cells"]["largest_relative_difference_in_a_fine_cell"],
            "inputs_sha256": want["inputs_sha256"], "measurement_sha256": COMMITTED[1], "program_sha256": {p.name: M.digest(p) for p in (Path(__file__), Path(M.__file__))}}
    with open(a.out, "xb") as f:
        np.savez_compressed(f, completeness=c, meta=np.array(json.dumps(meta)))
    print(json.dumps({"file": a.out.name, "sha256": M.digest(a.out), "fine_cells_with_events": meta["fine_cells_with_events"], "that_differ_from_1": other, "smallest": float(c[c > 0].min()), "largest": float(c.max())}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
