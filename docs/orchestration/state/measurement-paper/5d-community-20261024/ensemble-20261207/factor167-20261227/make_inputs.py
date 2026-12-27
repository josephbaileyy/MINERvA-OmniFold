#!/usr/bin/env python3
"""Write INPUTS.json for read_factor167.py. Opens no product: the sums come from products.sha256 and from science's list of version 2's rounding repeats.

    python3 -I -B make_inputs.py UNPACKED LIST_SHA OUT.json [NAME PATH SHA]...

UNPACKED: the folder that unpack167.py made; LIST_SHA: the sum of its products.sha256, from the fetch's log. Each NAME PATH SHA is a table of relative total uncertainties;
the first one decides the case. Without any, the printed uncertainties are used, and they always stand beside the others.
"""
import hashlib
import json
import sys
from pathlib import Path

WINDOW = Path("/home/agent/director-tools/hub/science/window")
PROGRAM = "58d510ab92e552ed82a642af98f29c91c57fc461a729c62b80d81cb6071ad1d5"      # read_repeats.py
REPEATS = "5d1ab109fabea84528694cc846103de7763a513430b9fe7d3d3760add2f5c582"      # inputs-repeats.json


def body(p, sha):
    b = Path(p).read_bytes()
    if hashlib.sha256(b).hexdigest() != sha:
        raise SystemExit(f"STOP {p}: another sha256")
    return b


def main(argv, window=WINDOW, repeats=REPEATS):
    if len(argv) < 3 or len(argv) % 3:
        raise SystemExit(__doc__)
    folder, out = Path(argv[0]).resolve(), Path(argv[2])
    rows = [ln.split("  ", 1) for ln in body(folder / "products.sha256", argv[1]).decode().splitlines()]
    old = json.loads(body(window / "inputs-repeats.json", repeats))
    more = [{"name": argv[i], "file": {"path": argv[i + 1], "sha256": argv[i + 2]}} for i in range(3, len(argv), 3)]
    d = {"read_repeats": {"path": str(window / "read_repeats.py"), "sha256": PROGRAM}, "products": {n.split("/")[1]: {"path": str(folder / n), "sha256": h} for h, n in rows},
         **{k: old[k] for k in ("repeats", "control", "central")}, "errors": [*more, {"name": "printed total uncertainties", "file": None}]}
    if len(d["products"]) != len(rows) or len(rows) != 8:
        raise SystemExit("STOP not 8 products")
    with open(out, "x") as f:
        f.write(json.dumps(d, indent=1) + "\n")
    print(out, hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1:])
