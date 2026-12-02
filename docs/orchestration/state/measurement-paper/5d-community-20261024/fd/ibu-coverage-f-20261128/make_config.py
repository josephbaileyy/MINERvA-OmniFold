#!/usr/bin/env python3
"""IBUCOV-F: build config.json for the cluster units from committed records only (IBUCOV-F-DECLARATION.md sections 2, 8).

Every digest is taken from a committed record and cross-checked where two records name it; nothing is typed from
memory except the record paths and the declared names. Refuses (rc 2) on any disagreement.

    python3 -I -B make_config.py --repo REPO --namespace /pscratch/sd/j/josephrb/ibucov-f-run2 --out config.json
The config names no commit: it is committed in the binding commit, and the units take their deploy from the deploy's
own `git rev-parse HEAD` (with IBUCOVF_DEPLOY required to equal it and the tree clean).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import numpy as np

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
HERE_REL = FD + "/ibu-coverage-f-20261128"
PARTB_STAT = "docs/orchestration/state/2d-closeout/stageF/methods/re2/run/partb_readout/preflight/inputs.stat"
RE2_ENV = "docs/orchestration/state/2d-closeout/stageF/methods/re2/run/launch/re2_env.sh"
IBUB_CFG = "2d-unfolding/ibub/config.json"
PREPARE = FD + "/receipts-cov2d/g2r/prepare/g2r_prepare.json"
PSEUDO_B = {"G18": FD + "/receipts-cov2d/pseudo/G18/pseudo_b.json", "AR23": FD + "/receipts-cov2d/pseudo/AR23/pseudo_b.json"}
BLOCKS = FD + "/receipts-cov2d/readout/AR23/blocks_AR23.npz"
BLOCKS_SHA = "abaebaeae6c9cb075dcb974a420dbf148809d01b2cabc8deda31f318bf6715ee"
REALIZATION = {"G18": 5_721_000, "AR23": 5_731_000}
UNI = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root"
FLUXU = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root"
MAP = "/pscratch/sd/j/josephrb/cov2d-g2r-20261112/prepare/g2r_map.npz"
SCALE = ("/pscratch/sd/j/josephrb/2d-closeout-c04repair-20261012/build/minos_rescaled.npz",
         "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d")
LATERAL_CFS = "/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged"
CODE = ["2d-unfolding/re2/re2_driver.py", "2d-unfolding/ref_c2c1/ref_c2c1.py", "unbinned_unfolding/python/omnifold.py",
        "2d-unfolding/cov2d/jobs/cov2d_jobs.py", "2d-unfolding/cov2d/cov2d.py", HERE_REL + "/ibucov_f_unit.py"]
LATERAL_BANDS = ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS")


class Refusal(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build(repo: Path, namespace: str) -> dict:
    if not re.fullmatch(r"/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+", namespace):
        raise Refusal(f"namespace {namespace} is not /pscratch/sd/j/josephrb/ibucov-f-<name>")
    stat = {}
    for ln in (repo / PARTB_STAT).read_text().splitlines():
        d, size, _mtime, _ino, path = ln.split()
        stat[path] = (d, int(size))
    cv = next((v for p, v in stat.items() if p.endswith("/runEventLoopOmniFold_MEFHC.root")), None)
    if cv is None or stat.get(UNI) is None:
        raise Refusal("part B's inputs.stat lacks the CV omnifile or $UNI")
    ibub = json.loads((repo / IBUB_CFG).read_text())
    if ibub["inputs"]["CV_sha256"] != cv[0]:
        raise Refusal("IBUB's CV digest and part B's differ")
    env = (repo / RE2_ENV).read_text()
    mc = re.search(r"^MC_SHA=([0-9a-f]{64})$", env, re.M)[1]
    fluxu = re.search(r"^FLUXU_SHA=([0-9a-f]{64})$", env, re.M)[1]
    if ibub["inputs"]["MC_sha256"] != mc:
        raise Refusal("IBUB's MC digest and RE-2's differ")
    map_sha = json.loads((repo / PREPARE).read_text())["map_npz_sha256"]
    data = {}
    for T, rel in PSEUDO_B.items():
        files = json.loads((repo / rel).read_text())["files"]
        row = [f for f in files if f.get("role") == "realization" and f.get("seed") == REALIZATION[T]]
        if len(row) != 1:
            raise Refusal(f"{rel}: not exactly one realization row at seed {REALIZATION[T]}")
        data[T] = {"source": row[0]["path"], "sha256": row[0]["sha256"]}
    laterals = {}
    for b in LATERAL_BANDS:
        for u in (0, 1):
            name = f"runEventLoopOmniFold_5D_MEFHC_active_{b}_{u}.root"
            hit = [v for p, v in stat.items() if p.endswith("/laterals/" + name)]
            if len(hit) != 1:
                raise Refusal(f"part B's inputs.stat lacks {name}")
            laterals[name] = {"source": f"{LATERAL_CFS}/{name}", "sha256": hit[0][0], "size": hit[0][1]}
    blob = (repo / BLOCKS).read_bytes()
    if sha(blob) != BLOCKS_SHA:
        raise Refusal(f"{BLOCKS} is not {BLOCKS_SHA[:12]}...")
    with np.load(io.BytesIO(blob), allow_pickle=False) as z:
        rep = [bool(x) for x in z["rep"]]
    if len(rep) != 224 or sum(rep) != 205:
        raise Refusal("rep is not 205 of 224 cells")
    stage = f"{namespace}/stage"
    return {
        "schema": "ibucov-f-config/1",
        "declaration": HERE_REL + "/IBUCOV-F-DECLARATION.md",
        "namespace": namespace,
        "staging": {"root": stage, "laterals_dir": f"{stage}/laterals", "CV": "runEventLoopOmniFold_MEFHC.root",
                    "MC": "runEventLoopMC_MEFHC.root", "FLUXU": "flux_integral_universes_MEFHC.root",
                    "map": "g2r_map.npz", "map_uni": f"{stage}/g2r_map_uni-staged.npz", "lib": "libRooUnfold.so",
                    "UNI": "runEventLoopOmniFold_MEFHC_universes_full.root",
                    "data": {T: f"data_{REALIZATION[T]}.root" for T in data}},
        "inputs": {"UNI": {"path": UNI, "sha256": stat[UNI][0], "size": stat[UNI][1]},
                   "CV": {"source": ibub["inputs"]["CV_source"], "sha256": cv[0], "size": cv[1]},
                   "MC": {"source": ibub["inputs"]["MC_source"], "sha256": mc},
                   "FLUXU": {"source": FLUXU, "sha256": fluxu},
                   "MAP": {"source": MAP, "sha256": map_sha},
                   "lib": {"source": ibub["inputs"]["lib_source"], "sha256": ibub["inputs"]["lib_sha256"]},
                   "scale": {"source": SCALE[0], "sha256": SCALE[1]},
                   "data": data, "laterals": laterals},
        "code_sha256": {rel: sha((repo / rel).read_bytes()) for rel in CODE},
        "e_r": {"cpus": ibub["e_r"]["cpus"], "thread_env": ibub["e_r"]["thread_env"]},
        "c2": {k: ibub["c2"][k] for k in ("scan", "primary", "second", "c_fill_rtol", "c_roo_rtol", "c_sim_rtol")},
        "rep": rep,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--namespace", required=True)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        cfg = build(a.repo, a.namespace)
    except (Refusal, KeyError, ValueError, TypeError, OSError) as e:
        print(f"REFUSED: {type(e).__name__}: {e}")
        return 2
    text = json.dumps(cfg, indent=1, sort_keys=True) + "\n"
    a.out.write_text(text)
    print(f"config {a.out} sha256 {sha(text.encode())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
