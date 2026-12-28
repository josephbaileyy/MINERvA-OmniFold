#!/usr/bin/env python3
"""Write regions.npz from the constants of the packed weights: python3 mk_regions.py CONSTANTS.json regions.npz

region: the region (0 to 15, or -1) of each fine cell; pt_edges and factor_by_pt: per fine row of p_T, what turns the simulation's weights into a cross section."""
import hashlib
import json
import sys

import numpy as np

CONSTANTS = "3fcde11480f70e4d6e4e322cb00ebbced76f49e70b78ff6bba3f1133f38ea714"


def main(argv):
    with open(argv[0], "rb") as f:
        raw = f.read()
    if hashlib.sha256(raw).hexdigest() != CONSTANTS:
        raise SystemExit("STOP other constants")
    k = json.loads(raw)
    np.savez_compressed(argv[1], region=np.array(k["region_of_fine_cell"], np.int8), pt_edges=np.array(k["pt_edges_fine"], float), factor_by_pt=np.array(k["factor_by_pt"], float))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
