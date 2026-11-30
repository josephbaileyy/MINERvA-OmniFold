#!/usr/bin/env python3
"""checks_q3.py: every check of note-q3units-20261128 (README.md, "Checks"), rerun from the two arms' scratch directories.

usage: python3 checks_q3.py <arm 0 dir> <arm 1 dir> <worktree W> <base commit> > runs/CHECKS.txt

Arms are run_q3.sh's outputs: arm 0 with the base producers, arm 1 with the q3 label edits. The installed files are read
from <base commit> with git show. Needs numpy (capture npz) and poppler (pdffonts, pdftotext). Ends CHECKS :: PASS or
FAIL; exit 1 on FAIL.
"""
import collections
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "note-figfonts-20261128" / "tools"   # equal_mod_date.py, compare_captures.py, pdf_text_overlaps.py
A0, A1, W, BASE = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
FIGS = {"control_plots": "control", "q3_excess_projection": "q3", "control_corner": "corner",
        "migration_resolution": "migr"}
OLD, NEW = "$q_3$ (GeV)", "$q_3$ (GeV/$c$)"
# Named exception (the director, 2026-11-28): installed in figures/ but included by no .tex of any printed document.
EXCEPT = {"pet_vs_gbdt_uncertainty_overlay.pdf": "included by no .tex (git grep at the base commit finds no \\includegraphics of it)"}
FAIL = []
PY = sys.executable


def run(*a):
    p = subprocess.run([str(x) for x in a], capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")
    if not ok:
        FAIL.append(name)


def tool(t, *a):
    return run(PY, "-I", TOOLS / t, *a)


def git(*a):
    return subprocess.run(["git", "-C", str(W), *a], capture_output=True, check=True).stdout


def q3_units(pdf):
    """Every q3 axis title in the file's text, with its unit."""
    t = re.sub(r"\s+", " ", run("pdftotext", "-raw", pdf, "-")[1])
    return [m.group(0) for m in re.finditer(r"q\s?_?\s?3[^()]{0,12}\((?:GeV|MeV)[^)]{0,6}\)", t)]


base = git("rev-parse", BASE).decode().strip()
print(f"# base {BASE} ({base})")
B = Path(tempfile.mkdtemp(prefix="q3-base-"))
for n in FIGS:
    (B / f"{n}.pdf").write_bytes(git("show", f"{BASE}:docs/analysis-note/figures/{n}.pdf"))

print("== arm 0 (base producers) against the installed file")
for n in FIGS:
    rc, out = run("cmp", A0 / "stripped" / f"{n}.pdf", B / f"{n}.pdf")
    if rc == 0:
        check(f"arm0 {n}", True, "byte-equal")
    else:
        rc, out = tool("equal_mod_date.py", A0 / "stripped" / f"{n}.pdf", B / f"{n}.pdf")
        check(f"arm0 {n}", rc == 0, out)

print("== arm 1 against arm 0: arrays and artist index equal; the only text change is the q3 unit, at the same size")
for n, d in FIGS.items():
    rc, out = tool("compare_captures.py", A0 / "cap" / d, A1 / "cap" / d, f"{n}.pdf")
    check(f"arm1 {n} arrays and index", out.startswith(("EQUAL", "DIFFER (drawn strings)")), out)
    ta = json.loads((A0 / "cap" / d / f"{n}.pdf.texts").read_text())["texts"]
    tb = json.loads((A1 / "cap" / d / f"{n}.pdf.texts").read_text())["texts"]
    a, b = collections.Counter(map(tuple, ta)), collections.Counter(map(tuple, tb))
    gone, new = sorted((a - b).elements()), sorted((b - a).elements())
    ok = bool(gone) and len(gone) == len(new) and all(
        sg == sn and tg.replace(OLD, NEW) == tn and OLD in tg for (sg, tg), (sn, tn) in zip(gone, new))
    check(f"arm1 {n} text changes", ok, f"removed {gone} added {new}")

print("== arm 1's files: fonts, overlaps (no new pair), units")
for n in FIGS:
    f1 = A1 / "stripped" / f"{n}.pdf"
    fonts = run("pdffonts", f1)[1].splitlines()[2:]
    ft = [(l.split()[0].split("+")[-1], " ".join(l.split()[1:3])) for l in fonts if l.strip()]
    check(f"{n} fonts: CID TrueType only, no sans", bool(ft) and all(t == "CID TrueType" and "Sans" not in f for f, t in ft),
          ", ".join(f"{f} {t}" for f, t in ft))
    o0, o1 = tool("pdf_text_overlaps.py", A0 / "stripped" / f"{n}.pdf")[1], tool("pdf_text_overlaps.py", f1)[1]
    strip = lambda s: s.split(": ", 1)[1]  # noqa: E731
    check(f"{n} overlaps equal to arm 0's", strip(o0) == strip(o1), strip(o1)[:200])
    u = q3_units(f1)
    check(f"{n} q3 units", bool(u) and all(re.search(r"GeV\s?/\s?c", x) for x in u), str(sorted(set(u))))

print("== every installed figure, with arm 1's four in place: no q3 axis in GeV, except the named exception")
figdir = W / "docs" / "analysis-note" / "figures"
bad, seen = [], 0
for f in sorted(figdir.glob("*.pdf")):
    p = A1 / "stripped" / f.name if f.stem in FIGS else f
    u = q3_units(p)
    seen += bool(u)
    wrong = [x for x in u if not re.search(r"GeV\s?/\s?c", x)]
    if wrong and f.name not in EXCEPT:
        bad.append((f.name, sorted(set(wrong))))
    elif wrong:
        print(f"  (named exception) {f.name}: {sorted(set(wrong))}; {EXCEPT[f.name]}")
for name in EXCEPT:
    inc = subprocess.run(["git", "-C", str(W), "grep", "-l", Path(name).stem, BASE, "--", "*.tex"],
                         capture_output=True, text=True).stdout.strip()
    check(f"exception {name} is included by no .tex", inc == "", inc or "no .tex names it")
check("no other figure prints q3 in GeV", not bad, f"{seen} figures print a q3 unit; offenders {bad}")

print(f"CHECKS :: {'PASS' if not FAIL else 'FAIL'}" + (f" ({len(FAIL)}: {FAIL})" if FAIL else ""))
sys.exit(1 if FAIL else 0)
