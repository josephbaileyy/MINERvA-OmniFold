#!/usr/bin/env python3
"""Say where each source of constants.json lies. python3 name_sources.py CONSTANTS.json REPO

mk_constants.py (../weights-pack-20261228) writes three sources by their bare names. This gives the full path of a file that the repository holds, after
comparing its sum there, and says in words where the others lie. No number changes. Running it again changes nothing."""
import hashlib
import json
import sys
from pathlib import Path

BLOCK = "docs/orchestration/state/v2-5d-own-weights-20261227/fd/with-vf/block/vf_block.npz"
ORIGIN = ("MINERvA's: the weights of its 100 flux variations from the constraint by neutrino-electron scattering and inverse muon decay, "
          "file data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt of its package MParamFiles")
OUTSIDE = {      # in words, without a file name: the records check takes any file name for a file of this folder
    "exposure_and_nucleons": "not in the repository: the central unfolding's result on the union grid. It lies on scratch at NERSC in the folder ensemble-union, beside the "
                             "result that the list of ../weights-pack-20261228 names in its row central",
    "own_weights": "not in the repository: the list of the 167 runs of ../missed-weights-20261226 with own weights for flux and interaction, written by their owner, "
                   "the lane ens-build"}


def main(path, repo):
    k = json.loads(Path(path).read_text())
    before = json.dumps({a: v for a, v in k.items() if a != "sources"})
    s = k["sources"]
    s["scaling"] = {"path": BLOCK, "sha256": s["scaling"]["sha256"]}
    s["flux"] = {"path": s["flux"]["path"], "sha256": s["flux"]["sha256"], "origin": ORIGIN}
    for name, where in OUTSIDE.items():
        s[name] = {"where": where, "sha256": s[name]["sha256"]}
    for name, v in s.items():
        if "path" in v and hashlib.sha256((Path(repo) / v["path"]).read_bytes()).hexdigest() != v["sha256"]:
            raise SystemExit(f"{name}: {v['path']} has another sum")
    assert before == json.dumps({a: v for a, v in k.items() if a != "sources"})
    Path(path).write_text(json.dumps(k))


if __name__ == "__main__":
    main(*sys.argv[1:])
