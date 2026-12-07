#!/usr/bin/env python3
"""absent_homes.py: for each (old file, withdrawn phrase) row the rebind refused, find the commit (at or before BASE)
that removed the phrase from the old file, take the '+' lines of the hunk(s) that removed it, and report which new
file holds those replacement lines verbatim. One file for every found line = a proposal; anything else = no proposal."""
import ast, re, subprocess, sys
from pathlib import Path
NOTE = Path("/srv/omnifold/wt/moves/docs/analysis-note"); BASE = "faf760cb0573640aae469be1f1445d6d277572fc"
OLD = ("sec2_method.tex", "sec3_twod.tex", "sec4_higherdim.tex", "sec5_multidim.tex", "appB_negweight.tex")
NEW = ("sec2_datasets.tex", "sec3_strategy.tex", "sec4_closure.tex", "sec5_xsec.tex")
ws = lambda s: re.sub(r"\s+", " ", s).strip()
git = lambda *a: subprocess.run(["git", "-C", str(NOTE), *a], capture_output=True, text=True).stdout
new = {f: [ws(l) for l in (NOTE / f).read_text().splitlines()] for f in NEW}
newtext = {f: ws(re.sub(r"(?<!\\)%[^\n]*", "", (NOTE / f).read_text())) for f in NEW}
tree = ast.parse((NOTE / "check_sec4_receipts.py").read_text())
want = {int(x) for x in sys.argv[1:]}
rows = []
for n in ast.walk(tree):
    if isinstance(n, ast.Tuple) and n.lineno in want or (isinstance(n, ast.Tuple) and any(
            isinstance(e, ast.Constant) and e.lineno in want and e.value in OLD for e in n.elts)):
        vals = [e.value for e in n.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        files = [v for v in vals if v in OLD]
        if len(files) != 1:
            continue
        f = files[0]
        phrase = [v for v in vals if v not in OLD and not v.startswith(("audit", "B3-", "B4-", "B5-"))][-1]
        rows.append((min(e.lineno for e in n.elts if isinstance(e, ast.Constant) and e.value == f), f, phrase))
for ln, f, phrase in sorted(set(rows)):
    commits = git("log", "--format=%H", "-S", phrase, BASE, "--", f).split()
    verdict, detail = "NONE", "phrase never in the file's history (by -S)"
    for c in commits:  # newest first: the first commit after which the file no longer holds the phrase
        if phrase in git("show", f"{c}:./{f}"):
            continue
        diff = git("show", "--format=", "-U0", c, "--", f)
        hunks = re.split(r"\n(?=@@)", diff)
        plus = []
        for h in hunks:
            minus = ws(" ".join(l[1:] for l in h.splitlines() if l.startswith("-") and not l.startswith("---")))
            if phrase in minus or ws(phrase) in minus:
                plus += [ws(l[1:]) for l in h.splitlines() if l.startswith("+") and not l.startswith("+++")]
        plus = [p for p in plus if len(p) >= 25 and not p.startswith("%")]
        where, rule = {}, "verbatim line"
        for p in plus:
            hit = [g for g in NEW if p in new[g]]
            if len(hit) == 1:
                where.setdefault(hit[0], 0); where[hit[0]] += 1
        if not where:  # looser: any 40-character window of a '+' line, outside comments, found in one new file only
            rule = "40-char window"
            for p in plus:
                wins = {p[i:i + 40] for i in range(0, max(1, len(p) - 39), 5)}
                hit = {g for g in NEW for w in wins if w in newtext[g]}
                if len(hit) == 1:
                    g = hit.pop(); where[g] = where.get(g, 0) + 1
        if len(where) == 1:
            verdict, detail = list(where)[0], f"removed in {c[:8]}; {list(where.values())[0]} of {len(plus)} '+' lines found there ({rule})"
        else:
            verdict, detail = "NONE", f"removed in {c[:8]}; '+' lines found in {where} of {len(plus)}"
        break
    print(f"{ln}\t{f}\t{verdict}\t{detail}\t{phrase[:60]}")
