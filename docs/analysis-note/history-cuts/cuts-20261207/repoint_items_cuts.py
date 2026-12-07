"""#3: items.tsv literal_sites whose file is a renamed former note appendix take the new name (git mv, 100% similarity,
so every anchor is unchanged). Only the file prefix of those sites changes; refuses on any other column hit.
usage: repoint_items_cuts.py <items.tsv> <out.tsv>"""
import sys
MAP = {"appA_methods.tex": "records_noteapp_statmethods.tex", "appC_supplementary.tex": "records_noteapp_supplementary.tex"}
src, dst = sys.argv[1:3]
raw = open(src, encoding="utf-8", newline="").read()
assert raw.endswith("\n") and "\r" not in raw
rows = [l.split("\t") for l in raw[:-1].split("\n")]  # plain tab split: no quoting, every other byte kept
h = rows[0]; li = h.index("literal_sites"); n_sites = n_rows = 0
for row in rows[1:]:
    for k, v in enumerate(row):
        if k != li and any(o[:-4] in v for o in MAP):
            sys.exit(f"REFUSED: {row[0]} names an old file in column {h[k]}")
    if row[li] in ("", "-"):
        continue
    sites = row[li].split(";"); changed = False
    for i, s in enumerate(sites):
        f, _, a = s.partition("|")
        if f in MAP:
            sites[i] = MAP[f] + "|" + a; n_sites += 1; changed = True
        elif any(o[:-4] in f for o in MAP):
            sys.exit(f"REFUSED: {row[0]} site file {f!r}")
    if changed:
        row[li] = ";".join(sites); n_rows += 1
open(dst, "w", encoding="utf-8", newline="").write("\n".join("\t".join(r) for r in rows) + "\n")
print(f"ITEMS-CUTS :: {n_sites} sites re-pointed in {n_rows} rows; 0 refused")
