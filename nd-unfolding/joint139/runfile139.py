#!/usr/bin/env python3
"""Writes the setup file that setupjobs139.py runs from (JOINT-139). Run it in the checkout of the frozen commit.

    python3 -B joint139/runfile139.py setup --repo DIR --root DIR --out setup.json

--repo is the frozen checkout on the cluster and --root the folder for the results there. Nothing on the cluster is read here: the sums of the inputs
come from the committed list of the 139.57 inputs (INPUTS), those of the grids from order 3's receipt. The first job compares every file with them.

``for_r`` names the generators whose fits are repeated with the changed ratio files (amendment 2). It is worked out from the committed ratio files, and
only if the second program's committed lists (SECOND) are the same.

MEASURES: nothing. CANNOT AUTHORIZE: a submission.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import cells139  # noqa: E402
import ratios139  # noqa: E402
import rfiles139  # noqa: E402
import setup139  # noqa: E402
import setupjobs139 as S  # noqa: E402

INPUTS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/inputs-139.json"
FROZEN = "docs/orchestration/state/v2-20261130/joint139-20261223/inputs"
SECOND = "second-program-lists.json"                                         # beside cells139.json; written by nd-unfolding/joint139_lists_check.py remake
FLUX = "docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt"
PSCRATCH = "/pscratch/sd/j/josephrb"
RUN2, GRIDS = f"{PSCRATCH}/eav139-b1-run2/out", f"{PSCRATCH}/eav139-order3-20261215"
NPZ, BKG = "eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz"
FOLDERS = ("bank_v2", "bank_detector_v2")
# Slurm's records call the queue "regular" regular_1. The factor is 1 for CPU nodes (NERSC, "Queues and Charges")
QUEUE, FACTOR = {"account": "m5425", "qos": "regular", "limit": "8:00:00", "short": "2:00:00"}, {"regular": 1.0, "regular_1": 1.0}
STEP_GB = 56                                                                # eight steps on a node, as in small139-20261222/job.sh
ENVIRONMENT = "python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"                  # what version 2's central ran with (small139-20261222/README.md)


def pinned(doc: dict) -> dict:
    """{path on the cluster: sha256} of the event file, the background file, the universe bank and the detector universes."""
    if (doc["schema"], doc["definition"]) != ("ensemble-inputs/1", "139"):
        raise ratios139.Stop(f"not the list of the 139.57 inputs: {doc['schema']}, {doc['definition']}")
    sums, out = {}, {}
    for r in doc["inputs"]:
        if sums.setdefault(r["name"], r["sha256"]) != r["sha256"]:
            raise ratios139.Stop(f"two sums for {r['name']}")
    for name, digest in sums.items():
        if name.split("/")[0] in FOLDERS:
            out[f"{RUN2}/{name}"] = digest
    for name in (NPZ, BKG):
        out[f"{PSCRATCH}/{name}"] = sums[name]
    if out[f"{PSCRATCH}/{NPZ}"] != ratios139.EVENTS_SHA:
        raise ratios139.Stop("the list has another event file than ratios139.py")
    return out


def setup(repo: str, root: str, checkout: Path = REPO) -> dict:
    git = lambda *a: subprocess.run(["git", "-C", str(checkout), *a], capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    if git("status", "--porcelain"):
        raise ratios139.Stop("the checkout has changes")
    here, there = checkout / FROZEN, f"{repo}/{FROZEN}"
    files = pinned(json.loads((checkout / INPUTS).read_text()))
    products = ratios139.receipt_products()
    files |= {f"{GRIDS}/{rel}": products[rel] for rel in sorted({p for f in ratios139.FILES.values() for p in f[1:3]})}
    cells = here / "cells139.json"
    rfiles139.same_lists(here / SECOND, here / "ratios", cells)
    need = {g: rfiles139.affected(g, here / "ratios", cells) for g in setup139.GENERATORS[1:]}
    ours = [cells, here / SECOND, checkout / FLUX, *sorted((here / "ratios").iterdir())]
    for_r = [g for g, n in need.items() if n["affected"] and not n["no_claim"]]
    if for_r:
        ours += sorted((here / "ratios-for-r").iterdir())
    files |= {f"{repo}/{p.relative_to(checkout)}": cells139.file_sha(p) for p in ours}
    return {"schema": S.SCHEMA, "repo": repo, "commit": git("rev-parse", "HEAD"), "root": root, "cells": f"{there}/cells139.json", "ratios": f"{there}/ratios",
            "ratios_for_r": f"{there}/ratios-for-r", "for_r": for_r, "second_lists": f"{there}/{SECOND}", "grids": GRIDS, "step_memory_gb": STEP_GB, "environment": ENVIRONMENT, "queue": QUEUE, "queue_factor": FACTOR,
            "inputs": {"npz": f"{PSCRATCH}/{NPZ}", "bkg": f"{PSCRATCH}/{BKG}", "bkg_sha256": files[f"{PSCRATCH}/{BKG}"], "bank": f"{RUN2}/bank_v2",
                       "detector_dir": f"{RUN2}/bank_detector_v2", "flux_weights": f"{repo}/{FLUX}"},
            "folders": [f"{RUN2}/{f}" for f in FOLDERS], "pinned": files}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("setup",))
    ap.add_argument("--repo", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        body = json.dumps(setup(a.repo, a.root), indent=1) + "\n"
        with open(a.out, "x") as f:
            f.write(body)
    except (ratios139.Stop, OSError, KeyError, ValueError, subprocess.CalledProcessError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"OK {a.out} {cells139.file_sha(a.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
