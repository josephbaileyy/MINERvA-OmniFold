"""Per-row limitations-export status at two note dirs (read-only)."""
import importlib.util, sys
from pathlib import Path
def status(d):
    d = Path(d)
    s = importlib.util.spec_from_file_location("le_" + d.parts[-3], d / "limitations_export.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    lines = (d / "limitations-export.tsv").read_text().rstrip("\n").split("\n")
    note, mv, rec = m.closure(d), m.manifest_moves(d), m.closure(d, "main_records")
    out = {}
    for l in lines[1:]:
        r = l.split("\t")
        _, c = m.locate([r], note, mv, rec)
        out[r[0]] = (next(k for k, v in c.items() if v), r[1])
    return out
a, b = status(sys.argv[1]), status(sys.argv[2])
for k in a:
    if a[k][0] != b[k][0]:
        print(f"{k}\t{a[k][1]}\t{a[k][0]} -> {b[k][0]}")
