#!/usr/bin/env python3
"""The freeze gate's cheap check, before any run: python3 -I -B cheap_check.py PW

1. Every file of INPUTS-GATE.sha256 (the staged inputs, the bank's cv.npz, the four staged fine ratios) is at its sha256, and the list names every
   input of runs.tsv at the sha256 that the run expects, the bank's cv.npz and the fine ratio that G5 must open.
2. PW/config holds the configurations of configs.tsv and no other file. Each is at its sha256 in both lists and loads, and its template statistics, computed again here from the staged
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


def needed(pw: Path, null: str) -> dict:
    """{path: its sha256, or None where runs.tsv gives none} of the inputs that the runs of runs.tsv read."""
    out = {null: None}
    for line in (pw / "runs.tsv").read_text().splitlines():
        row = line.split("\t")
        for k in ("--npz", "--bkg"):
            out[row[row.index(k) + 1]] = row[row.index(f"--expect-{k[2:]}-sha256") + 1]
        if "--bank" in row:
            out[f"{row[row.index('--bank') + 1]}/cv.npz"] = None
    return out


def main(argv=None) -> int:
    (pw,) = argv if argv is not None else sys.argv[1:]
    pw = Path(pw)
    sys.path[:0] = [str(pw / "gate"), str(pw / "repo/nd-unfolding")]
    import freeze_gate_check
    import gate_configs
    import smooth_candidate as smooth

    inputs = {name: want for want, name in listed(pw / "INPUTS-GATE.sha256")}
    configs = {name: want for want, name in listed(pw / "GATE-CONFIGS.sha256")}
    words = (pw / "configs.tsv").read_text().rstrip("\n").split("\t")                       # --config, candidate, path, sha256 for each
    asked = {Path(path).name: (cand, want) for cand, path, want in zip(words[1::4], words[2::4], words[3::4])}
    for name, want in needed(pw, freeze_gate_check.F_NULL).items():
        if name not in inputs or want not in (None, inputs[name]):
            raise SystemExit(f"STOP INPUTS-GATE.sha256 does not name {name} at the sha256 that the runs expect")
    if len(words) != 4 * len(asked) or {p.name for p in (pw / "config").iterdir()} != set(asked) \
            or any(CANDIDATE.get(name) != cand or configs.get(name) != want for name, (cand, want) in asked.items()):
        raise SystemExit("STOP the configurations are not those of configs.tsv and GATE-CONFIGS.sha256")
    bad = 0
    paths = {}
    for name, want in inputs.items():
        with open(name, "rb") as fh:
            ok = hashlib.file_digest(fh, "sha256").hexdigest() == want
        bad += not ok
        paths[Path(name).name] = Path(name)
        print("input", name, "OK" if ok else "DIFFERS")
    if bad:
        return 1
    feat = gate_configs.template(paths["of_inputs_5d.npz"], paths["bkg_dump.npz"], smooth)
    for name, sha in configs.items():
        if name not in asked:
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
