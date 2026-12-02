"""Sentence-level move check for B3-9..B3-11: old (git rev) vs new (working tree), across sec3_twod.tex and
sec5_multidim.tex together. A verbatim move leaves a sentence's multiset count unchanged across the two files, so it
appears in neither list. Everything printed is either a named pointer edit, a NEW item, or a deletion of a duplicate.
Also prints where each moved unit sits, old and new."""
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

tree, rev = Path(sys.argv[1]), sys.argv[2]
files = ["docs/analysis-note/sec3_twod.tex", "docs/analysis-note/sec5_multidim.tex"]


def sents(text):
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        out += [s for s in re.split(r"(?<=[.?!}])\s+(?=[A-Z\\$(])", line.strip()) if s]
    return out


old = {f: subprocess.run(["git", "-C", str(tree), "show", f"{rev}:{f}"], capture_output=True, text=True, check=True).stdout
       for f in files}
new = {f: (tree / f).read_text() for f in files}
co, cn = Counter(s for f in files for s in sents(old[f])), Counter(s for f in files for s in sents(new[f]))
removed, added = co - cn, cn - co
print(f"sentences: old {sum(co.values())}, new {sum(cn.values())}")
print(f"\nREMOVED ({sum(removed.values())}):")
for s in removed:
    print("  -", s[:220])
print(f"\nADDED ({sum(added.values())}):")
for s in added:
    print("  +", s[:220])

moved = {
    "S13 (t2a offset)": "Under the covariance rebuilt at each tune, the mean offset from the truth alone",
    "run-period step": "In separate five-observable unfoldings, the middle-to-early double ratio",
    "run-period covariance": "The run-period covariance represents the spread of the three groups",
    "label sec:fived16-pl": "\\label{sec:fived16-pl}",
    "run-period search comment": "% Search: run-period covariance validation;",
}
print("\nMOVED UNITS (file:line old -> new; byte-identical line check):")
for name, key in moved.items():
    def where(d):
        return [(f.split('/')[-1], i + 1, ln) for f in files for i, ln in enumerate(d[f].splitlines()) if key in ln]
    o, n = where(old), where(new)
    if name.startswith("S13"):
        # a sentence inside a longer line: check the sentence itself
        so = [s for f in files for s in sents(old[f]) if s.startswith(key)]
        sn = [s for f in files for s in sents(new[f]) if s.startswith(key)]
        same = len(so) == len(sn) == 1 and so[0] == sn[0]
    else:
        same = len(o) == len(n) == 1 and o[0][2] == n[0][2]
    print(f"  {name}: {[(a, b) for a, b, _ in o]} -> {[(a, b) for a, b, _ in n]}  identical={same}")
