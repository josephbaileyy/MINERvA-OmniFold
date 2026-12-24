#!/usr/bin/env python3
"""The simulated events in every reported bin of every declared view, and the bins that a figure must hatch.

    python3 count_events.py ND_UNFOLDING TABLE.npz EMPTY.json OUT.json

The drawing rule (tier3-design, 2026-12-22, before any projected value of version 2 existed): a filled bin with fewer than
100 simulated events is drawn hatched in every projected figure that shows our result by bin. It changes no number.

Counts come from the central's kinematics table, on the projection program's own bins. No weight and no unfolded value is
used. It stops unless the bins with no event are exactly EMPTY.json's."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

nd, table, empty, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
sys.path.insert(0, str(nd))
import v2_projection as pj  # noqa: E402
import v2_union_cells as uc  # noqa: E402

LIMIT = 100
t = pj.read_table(table)
said = json.loads(empty.read_text())["binnings"]
views = {}
for name, b in uc.v2_proj_binnings().items():
    edges = b["edges"]
    cell = pj.grid_cell(t, edges)
    if b["restrict"] is not None:
        r = pj.grid_cell(t, b["restrict"]["edges"])
        cell[~(np.isin(r, b["restrict"]["keep"]) if "keep" in b["restrict"] else r >= 0)] = -1
    shape = [len(e) - 1 for e in edges.values()]
    n = np.bincount(cell[cell >= 0], minlength=int(np.prod(shape)))
    kept = list(range(n.size)) if b["reported"] is None else list(b["reported"])
    if [c for c in kept if n[c] == 0] != said[name]["empty"]:
        raise SystemExit(f"STOP {name}: the bins with no event are not {empty}'s")

    def where(c):
        return {a: [float(e[i]), float(e[i + 1])] for (a, e), i in zip(edges.items(), np.unravel_index(c, shape))}

    filled = sorted((c for c in kept if n[c]), key=lambda c: (n[c], c))
    views[name] = {"edges": {a: [float(x) for x in e] for a, e in edges.items()}, "events": {str(c): int(n[c]) for c in kept},
                   "events_in_no_bin": int(t["entry"].size - sum(int(n[c]) for c in kept)), "bins": len(kept), "empty": len(kept) - len(filled),
                   "hatched": [{"bin": int(c), "events": int(n[c]), **where(c)} for c in filled if n[c] < LIMIT],
                   "smallest_not_hatched": next({"bin": int(c), "events": int(n[c]), **where(c)} for c in filled if n[c] >= LIMIT)}
rec = {"schema": "v2-projection-bin-counts/1", "rule": f"hatched: a filled bin with fewer than {LIMIT} simulated events",
       "views": views, "table_sha256": pj.PINS["table"], "empty_sha256": hashlib.sha256(empty.read_bytes()).hexdigest(),
       "code_sha256": {f: hashlib.sha256((nd / f).read_bytes()).hexdigest() for f in ("v2_projection.py", "v2_union_cells.py")}}
with open(out, "x") as f:
    f.write(json.dumps(rec, indent=1) + "\n")
for name, v in views.items():
    print(name, v["bins"], "bins,", v["events_in_no_bin"], "events in none;", v["empty"], "empty, hatched", [h["events"] for h in v["hatched"]], "next", v["smallest_not_hatched"])
