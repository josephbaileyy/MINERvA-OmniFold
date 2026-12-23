#!/usr/bin/env python3
"""Broken copies of nd-unfolding/v2_cr.py, each run against its tests in a scratch folder; the working tree isn't changed.
    python3 -B mutants_v2_cr.py        exit 0 when the tests pass and every broken copy fails them"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ND = ROOT / "nd-unfolding"
M = [
    ("a pin isn't checked", "if hashlib.sha256(data).hexdigest() != want:", "if False:"),
    ("the matrices are swapped", 'MATRICES = {"reported": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "without_C_PL5D": "C_total_plus_C_resp_plus_DeltaC_e"}',
     'MATRICES = {"without_C_PL5D": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "reported": "C_total_plus_C_resp_plus_DeltaC_e"}'),
    ("the matrix without V_F", "_plus_C_PL5D_plus_DeltaC_e", "_plus_C_PL5D"),
    ("the cells' order isn't checked", '[c["cell"] for c in d["cells"]] != CELLS', "False"),
    ("a negative value passes", " and (f > 0).all()", ""),
    ("an asymmetric matrix passes", " or not np.allclose(m, m.T, rtol=0, atol=1e-12 * np.abs(np.diag(m)).max())", ""),
    ("an indefinite matrix passes", "np.linalg.eigvalsh((m + m.T) / 2)[0] <= 0", "False"),
    ("a negative C_PL5D passes", "< -1e-9 * np.abs(np.diag(R[\"reported\"])).max()", "< -np.inf"),
    ("a short fine grid passes", "x.shape != (G.N_FINE,) or ", ""),
    ("a NaN in the fine grid passes", " or not np.isfinite(x).all()", ""),
    ("version 1's difference is used", '"2D": {**d2, "d": s - d2["S"]', '"2D": {**d2, "d": d2["sigma"]'),
    ("the unreported boxes are left out of the sum", "s = float(a @ f) + add", "s = float(a @ f)"),
    ("the boxes' uncertainty is left out", "np.sqrt(a @ m @ a + box2)", "np.sqrt(a @ m @ a)"),
    ("the boxes are added linearly", "sum(v ** 2 for v in boxes.values())", "sum(boxes.values()) ** 2"),
    ("correlations between cells are ignored", "a @ m @ a", "a @ np.diag(m)"),
    ("the difference has the other sign", '"d": s - d2["S"]', '"d": d2["S"] - s'),
    ("the percentage is of the 5D sum", '100 * (s / d2["S"] - 1)', '100 * (1 - d2["S"] / s)'),
    ("the share is of the cells only", '"unreported_share_central": add / s', '"unreported_share_central": add / (s - add)'),
    ("the label is always complete", 'if boxes else "complete"', 'if False else "complete"'),
    ("C0 isn't checked", "if not np.allclose(G.cell_matrix() @ x, f, rtol=G.TOL, atol=0):", "if False:"),
    ("C0 is loose", "rtol=G.TOL, atol=0", "rtol=1e-6, atol=0"),
    ("the central's boxes come from the simulation", '(("central", x), ("tune", tune))', '(("central", tune), ("tune", tune))'),
    ("the simulation's share comes from the central", '(("central", x), ("tune", tune))', '(("central", x), ("tune", x))'),
    ("no bin volume", "(v * vol)[cmap == b]", "v[cmap == b]"),
    ("an existing file is replaced", "if a.out.exists():", "if False:"),
    ("a number is printed", 'print("PASS v2_cr: four quadrants written,"', 'print(rows["QA"]["S16"], "PASS v2_cr: four quadrants written,"'),
    ("an outcome is written", '"d_pct": 100', '"outcome": "agree", "d_pct": 100'),
    ("the record isn't marked preliminary", 'LABEL = "PRELIMINARY (not released): ', 'LABEL = "'),
    ("only half of a matrix is looked at", "np.linalg.eigvalsh((m + m.T) / 2)[0] <= 0", "np.linalg.eigvalsh(m)[0] <= 0"),
    ("a matrix of another shape passes", "m.shape != (G.N_CELLS,) * 2 or ", ""),
    ("an infinite entry in a matrix passes", "not np.isfinite(m).all() or ", ""),
    ("a central without its array is an error, not a stop", 'if "xsec_flat" not in z.files:', "if False:"),
    ("the definition isn't checked", "json.loads(pinned(G.DEFINITION, G.sa.DEFINITION_SHA256))", "json.loads(G.DEFINITION.read_bytes())"),
    ("the definition's quadrants aren't compared", "if any(qc[q]", "if False and any(qc[q]"),
    ("a share is formed where everything is reported", 'for b in qc[q]["boxes"]) if open_ else 0.0', 'for b in qc[q]["boxes"])'),
    ("the simulation's share is another", "}, share, d2[q])", "}, share * 1.001, d2[q])"),
    ("another field of the 2D record is needed", 'return {k: {"S": q[k]["2D"]["S"]', 'return {k: {"S": q[k]["2D"]["d"] * 0 + q[k]["2D"]["S"]'),
    ("the record holds an outcome", '"status": LABEL, "quadrants": rows', '"status": LABEL, "outcome": "agree", "quadrants": rows'),
    ("a number is printed to stderr", 'print("PASS v2_cr: four quadrants written,"', 'print(rows["QA"]["S16"], file=sys.stderr); print("PASS v2_cr: four quadrants written,"'),
    ("a file made meanwhile is replaced", "os.link(part, a.out)", "os.link(part, str(part) + '2'); os.rename(str(part) + '2', a.out)"),
    ("the record names another core", '("version", "core", "threads")', '("core", "version", "threads")'),
]


def run(text):
    with tempfile.TemporaryDirectory(prefix="v2cr-") as t:
        t = Path(t)
        for p in ROOT.iterdir():
            if p.name not in ("nd-unfolding", ".git"):
                (t / p.name).symlink_to(p)
        (t / "nd-unfolding").mkdir()
        for p in ND.iterdir():
            if p.suffix == ".py":                                    # copies: a linked module would put the real folder on the path
                shutil.copy(p, t / "nd-unfolding")
            elif p.name not in ("tests", "__pycache__"):
                (t / "nd-unfolding" / p.name).symlink_to(p)
        (t / "nd-unfolding/tests").mkdir()
        shutil.copy(ND / "tests/test_v2_cr.py", t / "nd-unfolding/tests")
        (t / "nd-unfolding/v2_cr.py").write_text(text)
        where = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path[:0] = ['tests']; import test_v2_cr as T; print(T.C.__file__)"],
                               cwd=t / "nd-unfolding", capture_output=True, text=True)
        if where.stdout.strip() != str(t / "nd-unfolding/v2_cr.py"):
            sys.exit(f"STOP: the tests import {where.stdout.strip() or where.stderr[-600:]}, not the broken copy")
        r = subprocess.run([sys.executable, "-B", "tests/test_v2_cr.py"], cwd=t / "nd-unfolding", capture_output=True, text=True, timeout=120,
                           env={**os.environ, "OPENBLAS_NUM_THREADS": "1"})
        return r.returncode, [ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:", "Ran"))]


src = (ND / "v2_cr.py").read_text()
rc, said = run(src)
print("unbroken:", rc, said)
bad = rc
for name, a, b in M:
    if src.count(a) != 1:
        sys.exit(f"STOP: {name}: its text is there {src.count(a)} times")
    rc, said = run(src.replace(a, b))
    ok = rc != 0 and said and said[-1].startswith("Ran")
    bad += not ok
    print("CAUGHT  " if ok else "MISSED  ", name, "|", said[0][:110] if said else "")
print("all caught" if not bad else "NOT all caught", f"({len(M)} broken copies)")
sys.exit(bool(bad))
