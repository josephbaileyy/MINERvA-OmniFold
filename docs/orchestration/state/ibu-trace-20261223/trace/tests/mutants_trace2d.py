"""Plants one fault at a time in a copy of trace2d.py and runs the tests on it. Every fault must fail a test (an assertion or
an error the fault causes); the unchanged copy must pass. python3 -B mutants_trace2d.py [name ...]"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE.parent / "trace2d.py").read_text()
M = [
    ("carries-any-drop", 'bool(frac >= 0.5 and frac > limit)', 'bool(frac > limit)'),
    ("carries-no-ruler", 'bool(frac >= 0.5 and frac > limit)', 'bool(frac >= 0.5)'),
    ("block-uses-single", 'limit = rule["block" if name == "block" else "single"]', 'limit = rule["single"]'),
    ("keep-the-region", 'keep = ~np.isin(self.cells, region)', 'keep = np.isin(self.cells, region)'),
    ("cut-the-inverse", 'np.linalg.pinv(self.V[np.ix_(keep, keep)])', 'self.P[np.ix_(keep, keep)]'),
    ("column-row-swapped", 'f"pz{j}": g[:, j] for j in range(NPZ)', 'f"pz{j}": g[min(j, 13)] for j in range(NPZ)'),
    ("block-wrong-column", 'np.union1d(g[:, NPZ - 1], g[0])', 'np.union1d(g[:, NPZ - 2], g[0])'),
    ("ruler-95", 'np.quantile(best, 0.99)', 'np.quantile(best, 0.95)'),
    ("ruler-block-95", 'np.quantile(block, 0.99)', 'np.quantile(block, 0.95)'),
    ("ruler-uncorrelated", 'np.linalg.cholesky(m.V / np.outer(*[np.sqrt(np.diag(m.V))] * 2)).T', 'np.eye(m.n)'),
    ("ruler-mean", 'best = np.maximum(best, f)', 'best = f'),
    ("removes-06", '"REMOVES IT" if f <= 0.5', '"REMOVES IT" if f <= 0.6'),
    ("part-095", '"PART" if f <= 0.9', '"PART" if f <= 0.95'),
    ("worse-10", '"WORSE" if f > 1.1', '"WORSE" if f > 1.0'),
    ("eff-upside-down", 'ours * eff / np.where(fig > 0, fig, np.nan)', 'ours * np.where(fig > 0, fig, np.nan) / eff'),
    ("e-ignores-random", 'stands = same >= FIG5_AGREE and', 'stands ='),
    ("e-ignores-shifts", 'same >= FIG5_AGREE and reading(up, old) == base and reading(down, old) == base', 'same >= FIG5_AGREE'),
    ("e-one-error-for-all", 'rng.uniform(-FIG5_ERR, FIG5_ERR, fig.size)', 'rng.uniform(-FIG5_ERR, FIG5_ERR)'),
    ("e-gaussian", 'rng.uniform(-FIG5_ERR, FIG5_ERR, fig.size)', 'rng.normal(0, FIG5_ERR, fig.size)'),
    ("e-no-seed", 'rng = np.random.default_rng(seed)\n    vals', 'rng = np.random.default_rng()\n    vals'),
    ("e-down-is-up", 'one(fig - FIG5_ERR)', 'one(fig + FIG5_ERR)'),
    ("e-no-blank-stop", 'if not (fig[m.mask] > 2 * FIG5_ERR).all():', 'if False:'),
    ("s-no-area", 'a = float((area * pub)[m.mask].sum() / (area * ours)[m.mask].sum())', 'a = float(pub[m.mask].sum() / ours[m.mask].sum())'),
    ("s-free-factor", 'best = float(u @ m.P @ p / (u @ m.P @ u))', 'best = a'),
    ("no-pin", 'if sha(raw[k]) != want:', 'if False:'),
    ("controls-ignored", 'if ok and not a.controls:', 'if not a.controls:'),
    ("controls-flag-ignored", 'if ok and not a.controls:', 'if ok:'),
    ("control-loose", 'abs(v / KNOWN[a] - 1) <= 1e-9', 'abs(v / KNOWN[a] - 1) <= 1e-6'),
    ("main-is-off", '"RN": d["R"]["xsec_N"][i]', '"RN": d["off"]["xsec_N"][i]'),
    ("eff-in-for-anywhere", 'd[c]["out"] if w == "anywhere" else 0', 'd[c]["out"] if w == "in" else 0'),
    ("b19-wrong-column", 'col = np.arange(NPT) * NPZ + NPZ - 1', 'col = np.arange(NPT) * NPZ + NPZ - 2'),
    ("answer-from-R", 'out["where"]["RN"]["carries"], "E": e', 'out["where"]["R"]["terms"], "E": e'),
]


def run(text):
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        p = Path(t) / "trace2d.py"
        p.write_text(text.replace("HERE = Path(__file__).resolve().parent", f"HERE = Path({str(HERE.parent)!r})", 1))
        try:
            r = subprocess.run([sys.executable, "-B", str(HERE / "test_trace2d.py"), "-f"], capture_output=True, text=True,
                               env={**os.environ, "TRACE2D": str(p)}, timeout=600)
        except subprocess.TimeoutExpired:
            return "NOT RUN (timeout)", ""
    m = re.search(r"^(FAIL|ERROR): (\S+)", r.stderr, re.M)
    last = r.stderr.strip().split("\n")
    if r.returncode == 0 and last[-1].startswith("OK") and "skipped" not in last[-1]:
        return "SURVIVED", ""
    return ("KILLED", f"{m[1]} {m[2]}") if m and "Ran " in r.stderr else ("NOT RUN", last[-1])


bad = 0
v, _ = run(SRC)
print("control", "PASSES" if v == "SURVIVED" else f"BROKEN {v}", flush=True)
bad += v != "SURVIVED"
for name, a, b in [x for x in M if not sys.argv[1:] or x[0] in sys.argv[1:]]:
    if SRC.count(a) != 1:
        print(f"{name} NOT PLANTED ({SRC.count(a)} matches)", flush=True)
        bad += 1
        continue
    v, why = run(SRC.replace(a, b))
    bad += v != "KILLED"
    print(name, v, why, flush=True)
print(f"{len(sys.argv[1:]) or len(M)} faults, {bad} problems")
sys.exit(1 if bad else 0)
