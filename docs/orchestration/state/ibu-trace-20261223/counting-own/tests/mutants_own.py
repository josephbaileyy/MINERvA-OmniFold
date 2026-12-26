"""Planted faults for own_change.py: each goes into a temporary copy beside it, and the tests must fail. Prints no number per bin."""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, COPY = HERE.parent / "own_change.py", HERE.parent / "own_change_fault.py"
FAULTS = [
    ('"er_R")', '"er_off")'),
    ('("ibu_off", "ibu_RN")}', '("ibu_R", "ibu_RN")}'),
    ('x = {"ibu_off": a["off"], "ibu_R": a["R"]', 'x = {"ibu_off": a["N"], "ibu_R": a["R"]'),
    ("== T.NPZ - 1)", "== T.NPZ - 2)"),
    ("abs(a / chi2 - 1) <= 1e-9 and ", ""),
    (" and abs(b / column - 1) <= 1e-9", ""),
    ("if ok and not a.controls:", "if not a.controls:"),
    ("return 0 if ok else 8", "return 0"),
    ("    k = m.cells\n", "    k = np.arange(len(old))\n"),
    ("    if not (old[k] > 0).all():\n", "    if False:\n"),
    ("np.sqrt(np.diag(m.V))", "np.diag(m.V)"),
    ("int(np.argmax(np.abs(rel)))", "int(np.argmax(rel))"),
    ("int(np.argmax(np.abs(sig)))", "int(np.argmax(np.abs(rel)))"),
    ("float(np.median(np.abs(rel)))", "float(np.abs(np.median(rel)))"),
    ("(np.abs(rel) > p)", "(rel > p)"),
    ("(area * new)[k].sum() / (area * old)[k].sum()", "new[k].sum() / old[k].sum()"),
    ("(area * new)[c].sum() / (area * old)[c].sum()", "new[c].mean() / old[c].mean()"),
    ("m.chi2(d) / m.n", "m.chi2(d)"),
    ("SIGMA, TOTAL = 0.5, 0.01", "SIGMA, TOTAL = 1.0, 0.01"),
    ("SIGMA, TOTAL = 0.5, 0.01", "SIGMA, TOTAL = 0.5, 0.02"),
    ("or abs(total) > TOTAL", "or total > TOTAL"),
    ('(np.abs(sig) > 1).sum()', '(sig > 1.5).sum()'),
]

missed, src = [], SRC.read_text()
for n, (a, b) in enumerate(FAULTS, 1):
    assert src.count(a) == 1 and a != b, (n, src.count(a), a)
    try:
        COPY.write_text(src.replace(a, b))
        r = subprocess.run([sys.executable, "-B", str(HERE / "test_own_change.py"), "-f"], capture_output=True, text=True, env=os.environ | {"OWN": str(COPY)})
    finally:
        COPY.unlink()
    found = r.returncode == 1 and "FAILED (" in r.stderr
    print(n, "FOUND" if found else f"NOT FOUND rc={r.returncode}", repr(a[:70]))
    if not found:
        missed.append(n)
print(f"{len(FAULTS)} faults; not found: {missed}")
sys.exit(bool(missed))
