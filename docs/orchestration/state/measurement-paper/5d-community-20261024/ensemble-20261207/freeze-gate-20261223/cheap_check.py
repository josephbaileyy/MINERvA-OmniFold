#!/usr/bin/env python3
"""The freeze gate's cheap check, before any run: python3 -I -B cheap_check.py PW

1. Every file of INPUTS-GATE.sha256 (the staged inputs, the bank's cv.npz, the four staged fine ratios) is at its sha256.
2. Each configuration under PW/config is at its sha256 and loads, and its template statistics, computed again here from the staged
   inputs with this job's numpy, are the same bit for bit.
Of the npz it reads only the bin edges (gate_configs.template). It prints names, never a number from a file. Exit 0: all of it holds.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np

CANDIDATE = {"c2.json": "C2", "c3p.json": "C3P", "c4.json": "C4"}


def listed(path: Path) -> list:
    rows = [line.split("  ", 1) for line in path.read_text().splitlines()]
    if not rows or not all(len(r) == 2 and len(r[0]) == 64 for r in rows):
        raise SystemExit(f"STOP {path.name} is not a sha256 list")
    return rows


def main(argv=None) -> int:
    (pw,) = argv if argv is not None else sys.argv[1:]
    pw = Path(pw)
    sys.path[:0] = [str(pw / "gate"), str(pw / "repo/nd-unfolding")]
    import gate_configs
    import smooth_candidate as smooth

    bad = 0
    paths = {}
    for want, name in listed(pw / "INPUTS-GATE.sha256"):
        with open(name, "rb") as fh:
            ok = hashlib.file_digest(fh, "sha256").hexdigest() == want
        bad += not ok
        paths[Path(name).name] = Path(name)
        print("input", name, "OK" if ok else "DIFFERS")
    if bad:
        return 1
    feat = gate_configs.template(paths["of_inputs_5d.npz"], paths["bkg_dump.npz"], smooth)
    for sha, name in listed(pw / "GATE-CONFIGS.sha256"):
        if not (pw / "config" / name).exists():
            print("configuration", name, "not in this gate")
            continue
        doc = smooth.load_manifest(pw / "config" / name, sha)
        spec = smooth._SPECS[CANDIDATE[name]]
        ok = doc["schema"] == spec.schema and all(
            a.tobytes() == np.asarray(doc[k], dtype=np.float64).tobytes() for k, a in spec.template_arrays(feat).items())
        bad += not ok
        print("configuration", name, "OK" if ok else "DIFFERS from the staged inputs")
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main())
