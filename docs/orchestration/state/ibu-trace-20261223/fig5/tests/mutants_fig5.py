"""Plants one fault at a time in a copy of fig5_compare.py and runs the tests on it. Every fault must fail a test; the
unchanged copy must pass. python3 -B mutants_fig5.py"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE.parent / "fig5_compare.py").read_text()
M = [
    ("R-is-neither", '"R": eff("R", False)', '"R": eff("off", False)'),
    ("N-is-both", '"N": eff("off", True)', '"N": eff("R", True)'),
    ("both-without-N", '"both": eff("R", True)', '"both": eff("R", False)'),
    ("wrong-denominator", 'u["den"], out=', 'd["R"]["in"], out='),
    ("limit-strict", 'np.abs(gap) <= x + EPS', 'np.abs(gap) <= x / 2'),
    ("share-signed", 'np.mean(np.abs(gap) <= x + EPS)', 'np.mean(gap <= x + EPS)'),
    ("mean-unweighted", 'np.average(gap, weights=area[bins])', 'np.average(gap)'),
    ("mean-absolute", 'np.average(gap, weights', 'np.average(np.abs(gap), weights'),
    ("mean-reversed", 'gap = (ours - fig)[bins]', 'gap = (fig - ours)[bins]'),
    ("mean-ignored", ' and abs(c["mean"]) <= MEAN + EPS', ''),
    ("share-80", 'SHARE = 0.0075, (0.005, 0.0075, 0.010), 0.005, 0.90', 'SHARE = 0.0075, (0.005, 0.0075, 0.010), 0.005, 0.80'),
    ("mean-limit-010", '0.010), 0.005, 0.90', '0.010), 0.010, 0.90'),
    ("other-limits-ignored", 'if len({at(x) for x in LIMITS}) > 1:', 'if False:'),
    ("verdict-with-40-60", 'other, seen = bins[bins % NPZ != SEEN]', 'other, seen = bins'),
    ("wrong-seen-column", 'NPZ, SEEN = 16, 15', 'NPZ, SEEN = 16, 14'),
    ("telling-from-the-figure", 'np.abs(both - without)[bins] > LIMIT', 'np.abs(both - fig)[bins] > LIMIT'),
    ("telling-all", 'np.abs(both - without)[bins] > LIMIT + EPS', 'np.abs(both - without)[bins] >= 0'),
    ("closer-reversed", 'np.abs(both - fig)[t] < np.abs(without - fig)[t]', 'np.abs(both - fig)[t] > np.abs(without - fig)[t]'),
    ("ten-not-needed", 'if n < MIN_TELLING else', 'if n < 1 else'),
    ("eleven-needed", 'if n < MIN_TELLING else', 'if n <= MIN_TELLING else'),
    ("supported-80", 'if k >= SHARE * n - EPS', 'if k >= 0.8 * n'),
    ("against-under-half", 'if k <= n / 2', 'if k < n / 2'),
    ("partners-swapped", 'telling(e["both"], e["R"], fig, other)', 'telling(e["both"], e["N"], fig, other)'),
    ("change-004", 'MIN_TELLING, CHANGE = 10, 0.05', 'MIN_TELLING, CHANGE = 10, 0.04'),
    ("change-against-figure", 'abs(e[k][b] - e["neither"][b]) > CHANGE', 'abs(e[k][b] - fig[b]) > CHANGE'),
    ("unpublished-bins", 'bins = np.flatnonzero(reported)', 'bins = np.arange(len(reported))'),
    ("blank-allowed", 'if not (fig[bins] > 0).all():', 'if False:'),
    ("controls-ignored", 'if out["controls_pass"] and not a.check:', 'if not a.check:'),
    ("check-ignored", 'if out["controls_pass"] and not a.check:', 'if out["controls_pass"]:'),
    ("denominator-not-compared", 'bool(np.array_equal(d["off"]["den"], d["R"]["den"]))', 'True'),
    ("trace-not-pinned", '!= TRACE_SHA:', '== "x":'),
]


def run(text):
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        p = Path(t) / "fig5_compare.py"
        p.write_text(text.replace("HERE = Path(__file__).resolve().parent", f"HERE = Path({str(HERE.parent)!r})", 1))
        r = subprocess.run([sys.executable, "-B", str(HERE / "test_fig5_compare.py"), "-f"], capture_output=True, text=True,
                           env={**os.environ, "FIG5": str(p)}, timeout=300)
    m = re.search(r"^(FAIL|ERROR): (\S+)", r.stderr, re.M)
    if r.returncode == 0 and r.stderr.strip().endswith("OK"):
        return "SURVIVED", ""
    return ("KILLED", f"{m[1]} {m[2]}") if m and "Ran " in r.stderr else ("NOT RUN", r.stderr[-200:])


v, _ = run(SRC)
print("control", "PASSES" if v == "SURVIVED" else f"BROKEN {v}")
bad = v != "SURVIVED"
for name, a, b in M:
    v, why = run(SRC.replace(a, b)) if SRC.count(a) == 1 else (f"NOT PLANTED ({SRC.count(a)} matches)", "")
    bad += v != "KILLED"
    print(name, v, why)
print(f"{len(M)} faults, {bad} problems")
sys.exit(1 if bad else 0)
