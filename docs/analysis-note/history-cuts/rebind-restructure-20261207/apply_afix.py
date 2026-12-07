"""Moves-PR A1-A3 (director-note 2026-12-07): re-point six \\ref labels the move left on text that moved away.
Only the label inside \\ref{...} changes. Each row is anchored by the text just before the \\ref on its line; refuses
unless '<context>\\ref{<old>}' occurs exactly once on that line. usage: apply_afix.py <table.tsv> <note-dir> [--write]"""
import csv, sys
from pathlib import Path
tab, nd, write = sys.argv[1], Path(sys.argv[2]), "--write" in sys.argv
rows = list(csv.DictReader(open(tab, encoding="utf-8"), delimiter="\t"))
files = {}
for r in rows:
    files.setdefault(r["file"], (nd / r["file"]).read_text(encoding="utf-8").split("\n"))
for r in rows:
    lines = files[r["file"]]; k = int(r["line"]) - 1
    old = r["context_before_ref"] + "\\ref{" + r["old_label"] + "}"
    new = r["context_before_ref"] + "\\ref{" + r["new_label"] + "}"
    n = lines[k].count(old)
    if n != 1:
        sys.exit(f"AFIX :: REFUSED {r['file']}:{r['line']}: '{old}' occurs {n} times on the line")
    lines[k] = lines[k].replace(old, new)
    print(f"{r['file']}:{r['line']}\t\\ref{{{r['old_label']}}} -> \\ref{{{r['new_label']}}}")
if write:
    for f, lines in files.items():
        (nd / f).write_text("\n".join(lines), encoding="utf-8")
print(f"AFIX :: {'WROTE' if write else 'DRY-RUN'} {len(rows)} re-points in {len(files)} files, 0 refused")
