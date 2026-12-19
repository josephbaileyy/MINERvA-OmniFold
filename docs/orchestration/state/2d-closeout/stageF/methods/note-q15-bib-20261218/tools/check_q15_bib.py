#!/usr/bin/env python3
"""Q15 bib state check: check_q15_bib.py <worktree>. Asserts the approved change list (q15-change-list.md) holds in
docs/analysis-note/{technote,publication}.bib and that every source file matches sources/SHA256SUMS. Prints
Q15-BIB :: PASS or exits 1."""
import hashlib, pathlib, re, sys
wt = pathlib.Path(sys.argv[1]); note = wt / "docs/analysis-note"; here = pathlib.Path(__file__).resolve().parents[1]
fails = []
def entries(f):
    return {m.group(2): (m.group(1).lower(), m.group(3))
            for m in re.finditer(r'@(\w+)\s*\{([^,\s]+),(.*?)\n\}', (note / f).read_text(), re.S)}
tn, pb = entries("technote.bib"), entries("publication.bib")
for k in ("Butter:2025genfold", "DUNE:2020jqi", "Dey:2026kes", "Electron-PositronAlliance:2025hze", "H1:2024mox",
          "HyperK:2018design", "Song:2023sxb"):
    if tn.get(k, ("",))[0] != "misc": fails.append(f"A {k} is not @misc in technote.bib")
    if k in tn and re.search(r'\bjournal\s*=', tn[k][1]): fails.append(f"A {k} has a journal field")
if "doi = {10.2172/1599307}" not in tn.get("DUNE:2020jqi", ("", ""))[1]: fails.append("A DUNE:2020jqi lost its doi")
if "H1:2024mox" in pb: fails.append("B H1:2024mox still in publication.bib")
for k, n in (("Schmitt:2012kp", "10"), ("Zazueta:2023flux", "1")):
    if not re.search(r'\bnumber\s*=\s*\{' + n + r'\}', tn.get(k, ("", ""))[1]): fails.append(f"C/D {k} lacks number = {{{n}}}")
if re.search(r'\bnumber\s*=', tn.get("Falcao:2025backgrounds", ("", ""))[1]): fails.append("C Falcao:2025backgrounds gained a number")
dup = set(tn) & set(pb)
if dup: fails.append(f"duplicate keys across bib files: {sorted(dup)}")
src = here / "sources"
for line in (src / "SHA256SUMS").read_text().splitlines():
    h, name = line.split(None, 1)
    if hashlib.sha256((src / name.strip()).read_bytes()).hexdigest() != h: fails.append(f"source {name} sha256 mismatch")
for f in fails: print("FAIL", f)
print("Q15-BIB ::", "FAIL" if fails else "PASS"); sys.exit(1 if fails else 0)
