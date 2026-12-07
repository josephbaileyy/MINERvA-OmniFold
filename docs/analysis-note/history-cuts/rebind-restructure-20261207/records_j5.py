#!/usr/bin/env python3
"""Records J5 (PR #2): in main_records' input closure, every `App.~\\ref{L}` whose label prints a section number
(records aux first, else the note's aux, which the records resolve through) becomes `Sec.~\\ref{L}`. The word only.
Refuses unless the set of such sites is exactly EXPECTED. Usage: records_j5.py NOTE_DIR [--apply]"""
import re, sys
from pathlib import Path
note = Path(sys.argv[1]); apply = "--apply" in sys.argv
sys.path.insert(0, str(note))
import check_frozen_numbers as cfn
EXPECTED = {("app_history.tex", 203), ("app_history.tex", 209), ("records_r08_negweight.tex", 23),
            ("records_r08_negweight.tex", 69), ("records_r04_higherdim.tex", 471), ("sec_fps.tex", 9),
            ("records_r02_method.tex", 128), ("records_r02_method.tex", 135), ("records_r02_method.tex", 243),
            ("records_r02_method.tex", 284)}
def aux(p):
    return {m.group(1): m.group(2) for m in re.finditer(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}", (note / p).read_text())}
ra, na = aux("main_records.aux"), aux("main_note.aux")
pat = re.compile(r"App\.~\\ref\{([^}]+)\}")
found, edits = set(), {}
for p in cfn.input_closure(note, "main_records", []):
    lines = p.read_text().split("\n")
    for i, l in enumerate(lines, 1):
        code = re.sub(r"(?<!\\)%.*", "", l)
        for m in pat.finditer(code):
            num = ra.get(m.group(1), na.get(m.group(1), "??"))
            if num[:1].isdigit():
                found.add((p.name, i)); edits.setdefault(p, []).append((i, m.start(), m.group(1), num))
if found != EXPECTED:
    print(f"RECORDS-J5 :: REFUSED: sites {sorted(found ^ EXPECTED)} differ from the expected 10"); sys.exit(1)
for p, es in edits.items():
    lines = p.read_text().split("\n")
    for i, start, lab, num in sorted(es, reverse=True):
        s = lines[i - 1]; assert s[start:start + 5] == "App.~"
        lines[i - 1] = s[:start] + "Sec.~" + s[start + 5:]
        print(f"{p.name}:{i}\tApp.~\\ref{{{lab}}} (prints {num}) -> Sec.~\\ref{{{lab}}}")
    if apply:
        p.write_text("\n".join(lines))
print(f"RECORDS-J5 :: {len(found)} sites {'edited' if apply else 'found (dry run)'}")
