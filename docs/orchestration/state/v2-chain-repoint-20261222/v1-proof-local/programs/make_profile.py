#!/usr/bin/env python3
"""The proof's profile: every value version 1's own ("$carry"), four steps left out with their reasons, and both machines.
argv: LAYOUT OUT.json. Run with the python that will run the chain."""
import json, sys
from pathlib import Path
lay, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(lay / "nd-unfolding"))
import fd_chain_profile as P
base = json.loads(P.BASE.read_bytes())
here = P.this_machine()
f0 = ("needs 8,591 files that are only at NERSC and accepts them only at their original paths; V1-PROOF-LOCAL-1222 leaves it out, "
      "and V2-GROUPD-1222 carries its 135 MeV record into version 2")
reader = "belongs to phase 2, which this proof doesn't run; the driver wants it named because it reads a readout that is left out"
# version 1's V_F run: login02, receipts env.txt (python, numpy) and host.txt; its CPU, scipy and BLAS were not recorded
v1 = {"system": "Linux", "machine": "x86_64", "cpu": "not recorded (NERSC login02)", "python": "3.11.14", "numpy": "1.26.4",
      "scipy": "not recorded", "blas": "not recorded"}
prof = {"schema": P.SCHEMA, "name": "v1-local-proof", "base_sha256": P.BASE_SHA256,
        "machine": {"vf-chain": {"runs_on": here, "upstream_made_on": v1}}, "split": {},
        "omit": {"f0": f0, "f0b": f0, "f1": f0, "vatlas": reader, "prr": reader, "rsn": reader,
                 "figures": "at version 1's commit fd_g_figures.py can't draw without F0b's readout; the figures' code was "
                            "compared on version 1's files in #2654 (proof-figures.txt)"},
        "modules": {m: {k: "$carry" for k in d} for m, d in base["modules"].items()},
        "paths": {k: "$carry" for k in base["paths"]}, "flags": {k: "$carry" for k in base["flags"]},
        "inline": {f: {x: "$carry" for x in d} for f, d in base["inline"].items()}}
with open(out, "x") as fh:
    fh.write(json.dumps(prof, indent=1) + "\n")
print(P.load(out)["_sha256"], out.name)
