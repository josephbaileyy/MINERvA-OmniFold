"""Control A3 of version 1's audit (``fd_ct_5b_audit.noise_5a``), unchanged, on version 1's own files, with the 36 2D per-period
unfolds read by ``v2_period_audit.load_2d`` (uproot) from copies on this machine. Prints agreement only, no result.
    python3 -B v1_2d_check.py ND_DIR UNFOLDS_2D_HERE S1 CRESP CENTRAL PLAYLIST_NPZ PLAYLIST_JSON ANALYSIS_2D READOUT_5A"""
import csv, json, sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
nd = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(nd))
import numpy as np
import v2_period_audit as pa
au, ct, cp, sa, f0 = pa.au, pa.ct, pa.cp, pa.sa, pa.f0
here, s1, cresp, central, pn, pj, an, r5a = map(Path, sys.argv[2:])
a = SimpleNamespace(definition=nd / "pv-ladder/readouts/h2_definition.json", s1_npz=s1, cresp=cresp, central=central,
                    playlist_npz=pn, playlist_json=pj, analysis_2d=an, readout_5a=r5a)
A = json.loads(an.read_text())
paths = [p for X in pa.PER for p in (A["_roles"][X]["s42"], A["_roles"][X]["s43"], *A["_roles"][X]["boot"])]
recorded = str(Path(paths[0]).parents[1])
to = pa.moved({"recorded": recorded, "here": str(here)})
good = sum(to(p) != Path(p) and sa.sha256(to(p)) == A["_runs"][p]["sha256"] for p in paths)
print(f"files at their recorded digests: {good} of {len(set(paths))}")
z = np.load(pn); cells = z["cells"].astype(int); worst = 0.0
for X in pa.PER:
    h = pa.load_2d(to(A["_roles"][X]["s42"]), cells)
    worst = max(worst, float(np.max(np.abs(h["x"] / h["t"] / z[f"r_{X}"] - 1.0))))
print(f"data/MC ratios against playlist_term.npz: {len(pa.PER)} periods x {cells.size} cells, largest relative difference {worst:.3g}")
f0.require("A3", r5a, cp.READOUT_5A_SHA256, "5A readout")
fm = sa.fine_map(a.definition); U = sa.functional_matrix(fm); S = ct.common(a, U)
g5a = {X: np.asarray(json.loads(r5a.read_text())["variants"]["central"]["g"][X], float) for X in pa.PER}
sha = sa.sha256
with mock.patch.object(sa, "sha256", lambda p: sha(to(p))), mock.patch.object(au, "load_2d", lambda p, c: pa.load_2d(to(p), c)):
    n = au.noise_5a(a, U, fm, S, g5a)
print("control A3 of version 1's audit: passed" if set(n["sigma"]) == set(pa.PER) else "?")
