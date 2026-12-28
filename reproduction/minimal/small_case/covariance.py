#!/usr/bin/env python3
"""The covariance steps on made-up results: assembly, conversion to version 1's layout, and the response term C_resp.
Then the assembly once more with the missed events' own weights in the 167 weight variations.

    python3 covariance.py ROOT NEW_DIR

The made-up members (replicas, seeds, variations, periods; no unfolding is run for them) come from the programs' own tests in
ROOT/nd-unfolding/tests. Writes NEW_DIR/covariance.npz with the matrices; the made-up members (350 MB) are deleted at the end.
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
    np.savez(out / "covariance.npz", xsec_flat=np.concatenate([m.ravel() for m in matrices[:2]]), own_flat=matrices[2].ravel())
    return 0


def steps(root: Path, work: Path):
    """The matrices C_total and C_resp, and C_total with the missed events' own weights, or None if a step failed."""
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
    own = own_weights(members, ensemble, work)
    if own is None:
        return None
    print(json.dumps({"cells": total.shape[0]}))
    return total, extra, own


def own_weights(members, ensemble, work: Path):
    """C_total with new members for the 167 weight variations, in the form that their runs leave. In the first of them the made-up
    match changes no weight, so its new member must be the old one."""
    import v2_own_weights as ow

    uc, rng, rows, zero = members.uc, np.random.default_rng(31), [], np.zeros([len(e) - 1 for e in members.uc.UNION_EDGES[:2]])
    same = ow.RUNS[0]
    for run in ow.RUNS:
        band, _, i = run.removeprefix("S1_").rpartition("_")
        extra = members.universe_extra(band, int(i))
        if run != same:
            extra["bank_weight_sha256"]["wt"] = members.fake(run + " own")
        value = ensemble.u[run] if run == same else ensemble.u[run] * members.multiplier(rng, 0.03)
        meta = members.product_meta("universe", npz=ensemble.npz, bkg=ensemble.bkg, **extra)
        folder, used = work / "own" / run, members.fake(run + " all weights")
        made = members.write_member(folder / "product", run, value, meta, "139")
        made["side"].rename(folder / "record.union.npz")
        row = {"run": run, "class": "own-weights", "weights_sha256": used, "own_wt_sha256": extra["bank_weight_sha256"]["wt"],
               "product_sha256": made["product_sha256"], "side_sha256": made["side_sha256"]}
        # the sums of the events without a true q3 or W: named and checked here, used only for the projections
        np.savez(folder / "record.added.npz", **{k: np.array(row[k]) for k in ("run", "product_sha256", "weights_sha256", "own_wt_sha256")},
                 flux_universe=np.array(int(i) if band == "Flux" else -1), sum=zero, sum_released=zero, events=zero.astype(int), without=np.array(0),
                 edges_pt=uc.UNION_EDGES[0], edges_pz=uc.UNION_EDGES[1], flux=members.FLUX_CV, flux_edges_pt=uc.FINE_EDGES[0],
                 n_nucleons=np.array(1.5e30), data_pot=np.array(3.0e20))
        rows.append({**row, "added_sha256": members.sha(folder / "record.added.npz")})
    (work / "own.tsv").write_text("".join("\t".join(r) + "\n" for r in [list(rows[0]), *(list(r.values()) for r in rows)]))
    (work / "own-check.json").write_text(json.dumps({"pass": True, "runs": len(rows), "members_sha256": members.sha(work / "own.tsv")}))
    counts = {r.removeprefix("S1_"): {"missed_weights_changed": 0 if r == same else 5} for r in ow.RUNS}
    (work / "match.json").write_text(json.dumps({"passed": True, "variations": counts}))
    doc = json.loads(json.dumps(ensemble.doc))
    doc["classes"]["universe"]["own_weights"] = {"match": ensemble.pin("match.json"), "before": ensemble.pin("out.npz"),
                                                 "steps": [{"members": ensemble.pin("own.tsv"), "check": ensemble.pin("own-check.json"), "root": "own"}]}
    if ensemble.run(doc, "own.npz") != 0:
        return None
    return np.asarray(ensemble.load("own.npz")["C_total"], float)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sys.exit(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
