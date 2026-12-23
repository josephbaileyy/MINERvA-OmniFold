"""Are two runs of ``measure`` the same, but for the shares that were computed another way?      compare_measures.py OLD NEW     (their projection/ folders)

Only the shares may differ (``added_share`` of each muon binning, ``left_out_share_other_binnings``), and the sha256 of the code, the inputs file, the replay
and the outputs. Every other array must be the same bit for bit, and every other entry of projection.json and controls.json the same.
It prints names and PASS or FAIL, and no value. Exit 0: PASS; 3: FAIL."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

FREE = {"inputs_file_sha256", "code_sha256/v2_projection.py", "replay_sha256", "outputs_sha256/projection.npz", "outputs_sha256/projection.json"}


def flat(x, at="") -> dict:
    """Every entry by its path; a list of numbers is one entry."""
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            out |= flat(v, f"{at}/{k}" if at else k)
        return out
    return {at: json.dumps(x)}


def share(k: str) -> bool:
    return k == "left_out_share_other_binnings" or (k.startswith("views/") and k.endswith("/added_share"))


def main(old: Path, new: Path) -> int:
    bad, shares, n = [], [], 0
    for d in (old, new):
        c = json.loads((d / "controls.json").read_text())
        for name, want in c["outputs_sha256"].items():
            if hashlib.sha256((d / name).read_bytes()).hexdigest() != want:
                bad.append(f"{name} is not the file its controls.json names")
    with np.load(old / "projection.npz") as a, np.load(new / "projection.npz") as b:
        bad += [f"projection.npz {k}: only in one" for k in sorted(set(a.files) ^ set(b.files))]
        for k in sorted(set(a.files) & set(b.files)):
            n += 1
            if (a[k].dtype, a[k].shape, a[k].tobytes()) != (b[k].dtype, b[k].shape, b[k].tobytes()):
                bad.append(f"projection.npz {k}: not the same bits")
    for name in ("projection.json", "controls.json"):
        a, b = (flat(json.loads((d / name).read_text())) for d in (old, new))
        bad += [f"{name} {k}: only in one" for k in sorted(set(a) ^ set(b))]
        for k in sorted(set(a) & set(b)):
            n += 1
            if a[k] != b[k] and k not in FREE:
                (shares if name == "projection.json" and share(k) else bad).append(f"{name} {k}: differs")
    for k in shares:
        print("allowed:", k)
    for k in bad:
        print("NOT ALLOWED:", k)
    print(f"{'FAIL' if bad else 'PASS'}: {n} arrays and entries, {len(shares)} shares differ, {len(bad)} others")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
