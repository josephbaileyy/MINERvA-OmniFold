#!/usr/bin/env python3
"""List every uncommented reference to the tables' labels in the note and records build closures.
Usage: sites.py <docs/analysis-note dir>.  Output TSV: file, line, label, form, context."""
import re, sys, pathlib
d = pathlib.Path(sys.argv[1])
LABELS = ["tab:estimators", "tab:estimators-matrix", "tab:config-key", "tab:validity", "tab:result-status"]
def closure(main):
    out, todo = [], [main]
    while todo:
        f = todo.pop(0)
        p = d / (f + ".tex")
        if not p.exists() or f in out:
            continue
        out.append(f)
        for line in p.read_text().splitlines():
            code = re.split(r'(?<!\\)%', line, 1)[0]
            todo += re.findall(r'\\(?:input|include)\{([^}]+)\}', code)
    return out
files = []
for m in ("main_note", "main_records"):
    for f in closure(m):
        if f not in files:
            files.append(f)
lab = "|".join(re.escape(l) for l in LABELS)
pat = re.compile(r'(\\label|\\ref|\\autoref|\\cref|\\Cref|\\pageref|\\hyperref\[)\{?(' + lab + r')[}\]]')
n = 0
for f in files:
    for i, line in enumerate((d / (f + ".tex")).read_text().splitlines(), 1):
        code = re.split(r'(?<!\\)%', line, 1)[0]
        for m in pat.finditer(code):
            s = max(0, m.start() - 60); e = min(len(code), m.end() + 40)
            print(f"{f}.tex\t{i}\t{m.group(2)}\t{m.group(1).rstrip('[')}\t{code[s:e]!r}")
            n += 1
print(f"SITES :: {n} sites in {len(files)} closure files", file=sys.stderr)
