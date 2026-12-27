#!/usr/bin/env python3
"""The covariance steps on made-up results: assembly, conversion to version 1's layout, and the response term C_resp.

    python3 covariance.py ROOT NEW_DIR

The made-up members (replicas, seeds, variations, periods; no unfolding is run for them) come from the programs' own tests in
ROOT/nd-unfolding/tests. Writes NEW_DIR/covariance.npz with the two matrices; the made-up members (350 MB) are deleted at the end.
run_case.py starts it and compares the numbers.
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np


def main(root: Path, out: Path) -> int:
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=out) as members:
        matrices = steps(root, Path(members))
    if matrices is None:
        return 1
    np.savez(out / "covariance.npz", xsec_flat=np.concatenate([m.ravel() for m in matrices]))
    return 0


def steps(root: Path, work: Path):
    """The matrices C_total and C_resp, or None if a step failed."""
    nd = root / "nd-unfolding"
    sys.path[:0] = [str(nd), str(nd / "tests")]
    import test_v2_cresp as response
    import test_v2_s1_assemble as members
    import v2_to_s1_layout

    flat, volume = members.base_union, members.uc.common.volume(members.uc.UNION_EDGES)
    members.base_union = lambda: flat() / volume               # cells of similar size: build_cresp.py wants a matrix of full rank
    ensemble = members.Ensemble(work, definition="139")
    if ensemble.run(ensemble.doc) != 0:
        return None
    assembly, readout, layout = work / "out.npz", work / "out.json", work / "s1_assembly.npz"
    v2_to_s1_layout.main(["convert", "--assembly", str(assembly), "--assembly-sha256", response.sha(assembly), "--readout", str(readout),
                          "--readout-sha256", response.sha(readout), "--inputs", str(work / "INPUTS.json"), "--definition-label", "139",
                          "--definition", str(nd / "pv-ladder/readouts/h2_definition.json"), "--out", str(layout)])
    with np.load(next(work.rglob("data_b-_j-.npz"))) as z:
        central = np.asarray(z["xsec_flat"], float)
    response.tb.base_x = lambda rng: central                   # C_resp's made-up members get this ensemble's central value
    response.World.setUpClass()
    world = response.World("test_it_is_version_1s_result")
    world.setUp()
    world.go(assembly=layout, source_assembly_sha256=response.sha(assembly))
    with np.load(assembly) as a, np.load(layout) as b, np.load(world.d / "out/cresp.npz") as c:
        total, extra = np.asarray(a["C_total"], float), np.asarray(c["C_resp"], float)
        if not np.array_equal(total, b["C_total"]) or not np.array_equal(np.asarray(c["C_total_resp"]), total + extra):
            print("the conversion or C_resp changed the matrix")
            return None
    response.World.doClassCleanups()
    print(json.dumps({"cells": total.shape[0]}))
    return total, extra


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sys.exit(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
