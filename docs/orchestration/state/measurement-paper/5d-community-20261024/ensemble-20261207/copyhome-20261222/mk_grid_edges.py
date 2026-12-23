#!/usr/bin/env python3
"""Write the analysis grid's bin edges as the small npz that the ratio builder reads (copyhome-20261222; writing needs numpy).

    python3 -B mk_grid_edges.py <new file>

f0_ratio139.py takes the analysis event file as --grid-npz and reads only nedges and edges_0 .. edges_4 from it. This file has those
and nothing else. The edges are the constants of order 3's converter (gen_to_xsec5d.py), and it stops unless they equal two committed records:
  - version 1's release README, all five axes;
  - W3 (pT, p_par, E_avail) and W2 (E_avail, W), the 135 MeV ratios whose edges s5e_deform.py copied from the event file itself. No such
    record was found for q3.
v2's event file has the same edges as the 135 one: its patcher replaced only MCgen and denom_nd (central139-20261222/README.md)."""
import ast
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[7]
AXES = ("pt", "pz", "eavail", "q3", "W")
SHAPE = (14, 16, 7, 7, 6)


def converter():
    """EDGES of gen_to_xsec5d.py, read without running it."""
    tree = ast.parse((REPO / "3d-unfolding/genie/gen_to_xsec5d.py").read_text())
    node, = [n.value for n in tree.body if isinstance(n, ast.Assign) and [getattr(t, "id", None) for t in n.targets] == ["EDGES"]]
    return {k.value: [float(x) for x in ast.literal_eval(v.args[0])] for k, v in zip(node.keys, node.values, strict=True)}


def release():
    rows = re.findall(r"^\| `(\w+)` \| [^|]+ \| ([-0-9., ]+) \| (\d+) \|$", (REPO / "docs/analysis-note/release-package-20260922/README.md").read_text(), re.M)
    out = {a: [float(x) for x in e.split(",")] for a, e, _ in rows}
    if len(out) != len(rows) or any(len(out[a]) != int(n) + 1 for a, _, n in rows):
        raise SystemExit("STOP the release README's grid table is not as expected")
    return out


def from_event_file():
    out = []
    for name in ("w3-nuwro-over-genie-pt-pz-eavail.json", "w2-genie-mec-over-cv-eavailW.json"):
        d = json.loads((REPO / "docs/orchestration/state/s5e" / name).read_text())
        out += [(AXES[a], e) for a, e in zip(d["axes"], d["edges"], strict=True)]
    return out


def edges():
    mine, rel, ev = converter(), release(), from_event_file()
    if tuple(mine) != AXES or tuple(len(mine[a]) - 1 for a in AXES) != SHAPE:
        raise SystemExit("STOP the converter's grid is not the 14 x 16 x 7 x 7 x 6 one")
    if {a for a, _ in ev} != set(AXES) - {"q3"}:
        raise SystemExit("STOP the ratio files don't cover the four axes")
    for what, a, e in [("the release README", a, rel.get(a)) for a in AXES] + [("a 135 ratio file", a, e) for a, e in ev]:
        if e != mine[a]:
            raise SystemExit(f"STOP {what} has other {a} edges")
    return [mine[a] for a in AXES]


def main(argv):
    if len(argv) != 1 or not argv[0].endswith(".npz"):
        print(__doc__)
        return 2
    e = edges()
    import numpy as np
    with open(argv[0], "xb") as f:
        np.savez(f, nedges=np.int64(5), **{f"edges_{i}": np.asarray(x, float) for i, x in enumerate(e)})
    raw = Path(argv[0]).read_bytes()
    print(f"wrote {argv[0]}: {len(raw)} bytes, sha256 {hashlib.sha256(raw).hexdigest()}; the edges equal both records")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
