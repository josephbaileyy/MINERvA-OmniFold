#!/usr/bin/env python3
"""where.py STRING...: count each string in the base old files and the new files (text()-stripped, and raw)."""
import re, subprocess, sys
from pathlib import Path
NOTE = Path("/srv/omnifold/wt/moves/docs/analysis-note"); BASE = "faf760cb0573640aae469be1f1445d6d277572fc"
OLD = ("sec2_method.tex", "sec3_twod.tex", "sec4_higherdim.tex", "sec5_multidim.tex", "appB_negweight.tex")
NEW = ("sec2_datasets.tex", "sec3_strategy.tex", "sec4_closure.tex", "sec5_xsec.tex")
st = lambda s: re.sub(r"\s+", " ", re.sub(r"(?<!\\)%[^\n]*", "", s))
old = {f: subprocess.run(["git", "-C", str(NOTE), "show", f"{BASE}:./{f}"], capture_output=True, text=True, check=True).stdout for f in OLD}
new = {f: (NOTE / f).read_text() for f in NEW}
for a in sys.argv[1:]:
    print(repr(a[:90]))
    print("  old text:", {f: st(t).count(a) for f, t in old.items() if st(t).count(a)}, " raw:", {f: t.count(a) for f, t in old.items() if t.count(a)})
    print("  new text:", {f: st(t).count(a) for f, t in new.items() if st(t).count(a)}, " raw:", {f: t.count(a) for f, t in new.items() if t.count(a)})
