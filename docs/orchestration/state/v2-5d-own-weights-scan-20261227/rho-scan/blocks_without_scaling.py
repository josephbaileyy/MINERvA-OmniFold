"""The scan's blocks for the second set of uncertainties, without the scaling: the first set's blocks with the block "inflation" at zero.

    blocks_without_scaling.py BLOCKS.npz PINS-WITHOUT-SCALING.json OUT.npz          (digests.json, beside BLOCKS.npz, is read from HEAD)

The blocks must be the committed ones, and their sum must be the covariance of the second set's own projection: over sqrt(C_ii C_jj), to 1e-10, as in write_blocks.py's
check 3. The statistical block, too. Nothing is written if a check fails. It prints checks and sha256."""
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[5]


def committed(p):
    p = Path(p).resolve()
    return subprocess.run(["git", "-C", str(p.parent), "show", f"HEAD:./{p.name}"], capture_output=True, check=True).stdout


def main(blocks, pins, out):
    out, raw = Path(out), Path(blocks).read_bytes()
    if out.exists():
        sys.exit(f"STOP: {out} exists")
    said, pins = json.loads(committed(Path(blocks).with_name("digests.json"))), json.loads(committed(pins))
    if hashlib.sha256(raw).hexdigest() != said["file"]:
        sys.exit("STOP: the blocks are not the committed ones")
    text = (REPO / pins["folder"] / "projection/projection.npz").read_bytes()
    if hashlib.sha256(text).hexdigest() != pins["sha256"]["projection/projection.npz"]:
        sys.exit("STOP: the second set's projection is not the declared one")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        made = {k: z[k] for k in z.files}
    if not made["inflation"].any():
        sys.exit("STOP: the first set's added term is zero")
    made["inflation"] = np.zeros_like(made["inflation"])
    with np.load(io.BytesIO(text), allow_pickle=False) as z:
        V, V_stat = z["M205/V"], z["M205/V_stat"]
    off = lambda p, q: float(np.max(np.abs(p - q) / np.sqrt(np.outer(np.diag(q), np.diag(q)))))
    total, stat = off(sum(made.values()), V), off(made["C_stat"], V_stat)
    if not max(total, stat) <= 1e-10:
        sys.exit(f"STOP: the sum misses the second set's total by {total:.1e}, the statistical block by {stat:.1e}")
    print(f"check: the {len(made)} blocks miss the second set's total by {total:.1e}, the statistical block misses its own by {stat:.1e} (limit 1e-10)")
    np.savez_compressed(out, **made)
    digests = json.dumps({"file": hashlib.sha256(out.read_bytes()).hexdigest(), "bands_in_syst": said["bands_in_syst"],
                          "arrays": {k: hashlib.sha256(np.ascontiguousarray(v, "<f8").tobytes()).hexdigest() for k, v in made.items()}}, indent=1)
    out.with_name("digests.json").write_text(digests + "\n")
    print(digests)


if __name__ == "__main__":
    main(*sys.argv[1:])
