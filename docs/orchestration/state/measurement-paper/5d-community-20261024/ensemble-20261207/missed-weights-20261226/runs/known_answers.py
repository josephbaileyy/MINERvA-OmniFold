#!/usr/bin/env python3
"""Write known.tsv, the checksums of version 2's cross sections for the 13 runs whose result is known, or check it. Runs on omni-fleet only.

    python3 -I -B known_answers.py --copies <the folder with the copies at home> [--check]

It opens version 2's own products, compares each with the sha256 in copyhome-20261222/files.tsv, and prints checksums only. For a starting shape the copy
at home is the product of its repeat run; version 2's side file names the identity of the product it belongs to, and that must be this product's.
Columns: run, sha256 of the array xsec_flat, sha256 of the product, path of the copy."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ENS = HERE.parents[1]                                   # .../ensemble-20261207
sys.path.insert(0, str(HERE.parents[7] / "nd-unfolding/ensemble"))
import ensemble_common as common  # noqa: E402

FOLDERS = {"v2members": "v2members-20261222T115224Z/unpacked", "ms139": "ms139-20261222T045637Z/unpacked"}
SHAPES = ("tune_v1", "genie_mec", "nuwro", "gibuu")
DETECTOR = ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency")


def one(copies, group, end):
    """The copy at home whose path ends so, checked: its sha256, its path, its arrays."""
    rows = [x.split("\t") for x in (ENS / "copyhome-20261222/files.tsv").read_text().splitlines()]
    (_, sha, _, path), = [r for r in rows if r[0] == group and r[3].endswith(end)]
    digest, arrays = common.read_npz_hashed(copies / FOLDERS[group] / path)
    if digest != sha:
        raise SystemExit(f"{path} has sha256 {digest}")
    return sha, path, arrays


def product(copies, run):
    """The arrays of version 2's product of a variation."""
    return one(copies, "v2members", f"/{run}/product/{run}.npz")[2]


def side_file(copies, run):
    """The arrays of version 2's side file of a run."""
    if run.startswith("ms139_"):
        return one(copies, "ms139", f"/main/{run}/ensemble-union/L-5D-PV_e_{run.removeprefix('ms139_')}.union.npz")[2]
    return one(copies, "v2members", f"/{run}/product/ensemble-union/{run}.union.npz")[2]


def table(copies):
    out = []
    for run in ["S1_Flux_0", *(f"S1_{d}_{i}" for d in DETECTOR for i in (0, 1))]:
        out.append((run, *one(copies, "v2members", f"/{run}/product/{run}.npz")))
    for s in SHAPES:
        got = one(copies, "ms139", f"/repeat/ms139_{s}/L-5D-PV_e_{s}.npz")
        if json.loads(str(side_file(copies, f"ms139_{s}")["meta"]))["product_identity_sha256"] != common.product_identity_sha256(got[2]):
            raise SystemExit(f"{s}: the repeat isn't the product that version 2's side file belongs to")
        out.append((f"ms139_{s}", *got))
    return "run\txsec_sha256\tproduct_sha256\tcopy\n" + "".join(
        f"{run}\t{hashlib.sha256(np.ascontiguousarray(a['xsec_flat']).tobytes()).hexdigest()}\t{sha}\t{path}\n" for run, sha, path, a in out)


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--copies" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: known_answers.py --copies <folder> [--check]")
    p, text = HERE / "known.tsv", table(Path(argv[1]))
    same = p.is_file() and p.read_text() == text
    if not argv[2:]:
        p.write_text(text)
    print("wrote" if not argv[2:] else "OK" if same else "DIFFERS", p.name, text.count("\n") - 1, "runs", hashlib.sha256(text.encode()).hexdigest())
    return int(bool(argv[2:]) and not same)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
