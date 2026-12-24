"""sigma_stat of the W study's 109 J cells and 39 EW cells (readout 4 of W-ABLATION-DECLARATION.md; amendment of 2026-12-23).

sigma_stat = standard deviation (ddof 1) over the 100 data-bootstrap replicas of the cell-integrated cross section. The
replicas are the note's own (App. A, rounding): s5e candidate R on of_inputs_5d.npz 07fccc1a, with the completeness fix
of KNOWN_ISSUES 113 applied by the committed rebuild_lib.fixed_product. Cells and their integral: pvl_lib.readout_space.

Controls, before anything is written:
  C-PIN    all 103 files equal their sha256 and size in a3_rounding_shifts.json "inputs";
  C-CELLS  the J and EW cells of L-5D-PV.json are exactly the ones used, and the record's names agree with them;
  C-REPRO  without the fix, the committed rounding shifts of all these cells come out again (rtol 1e-9);
  C-R16    with the fix, the committed sigma_data_fixed of the sixteen regions comes out again (rtol 1e-9).

usage: sigma_stat_j.py <repo checkout or archive> <a3_dir> <of_inputs_5d.npz> <out.json>
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

repo, a3dir, inp_path, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
RB = repo / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
             "setA-completeness-20261212/rebuild")
A3 = repo / "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster"
PV = repo / "nd-unfolding/pv-ladder"
sys.path[:0] = [str(RB), str(PV), str(repo / "nd-unfolding")]
import pvl_lib as P  # noqa: E402
import rebuild_lib as L  # noqa: E402
import s1_assemble  # noqa: E402

INPUT_SHA = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"


def need(ok, what):
    if not ok:
        raise SystemExit("[FAIL] " + what)


pins = json.loads((A3 / "a3_rounding_shifts.json").read_text())["inputs"]
found = L.index_unique(a3dir)
files = {}
for path, v in pins.items():
    q = found.get(Path(path).name)
    need(q is not None and q.stat().st_size == v["bytes"] and L.sha256(q) == v["sha256"], "C-PIN " + path)
    files[q.name] = q
need(len(files) == 103, "C-PIN: %d files" % len(files))

cells = {s: json.loads((PV / "cells/L-5D-PV.json").read_text())["spaces"][s]["cells"] for s in ("J", "EW")}
need((len(cells["J"]), len(cells["EW"])) == (109, 39), "C-CELLS sizes")
shift = {r["name"]: float(r["shift_over_data_sigma"]) for r in csv.DictReader(open(A3 / "a3_rounding_shifts.csv"))}
names = [f"{s}{c}" for s in ("J", "EW") for c in cells[s]]
need(sorted(n for n in shift if n[0] == "J") == sorted(n for n in names if n[0] == "J"), "C-CELLS names")


def project(x):
    xi = P.integrated(x, P.AXES5)
    return np.concatenate([P.readout_space(xi, P.AXES5, s)[cells[s]] for s in ("J", "EW")])


raw = lambda n: np.asarray(np.load(files[n], allow_pickle=True)["xsec_flat"], float)  # noqa: E731
boots = [f"boot_b{b}.npz" for b in range(1, 101)]
up = project(raw("data_R_upcast.npz"))
sig0 = np.array([project(raw(n)) for n in boots]).std(axis=0, ddof=1)
got = np.max([np.abs(project(raw(f"data_R_jitteredge{j}.npz")) - up) / sig0 for j in (1, 2)], axis=0)
want = np.array([shift[n] for n in names])
repro = float(np.max(np.abs(got / want - 1)))
need(repro < 1e-9, "C-REPRO %r" % repro)

inp = L.Input(inp_path, INPUT_SHA)
M16 = s1_assemble.functional_matrix(s1_assemble.fine_map(PV / "readouts/h2_definition.json"))
fixed, r16 = [], []
for n in boots:
    y, _ = L.fixed_product(files[n], inp)
    fixed.append(project(y))
    r16.append(M16 @ y)
item1 = json.loads((RB / "out-20261212/item1_a3.json").read_text())["readings"]["sigma_data_fixed"]
c16 = float(np.max(np.abs(np.array(r16).std(axis=0, ddof=1) / np.array(item1) - 1)))
need(c16 < 1e-9, "C-R16 %r" % c16)
sig = np.array(fixed).std(axis=0, ddof=1)
need(np.all(np.isfinite(sig) & (sig > 0)), "a sigma is not positive")

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731
rec = {"schema": "w-study-sigma-stat/1",
       "what": "sigma_stat for readout 4: SD (ddof 1) over 100 data-bootstrap replicas of the cell-integrated cross section "
               "(cm^2 per nucleon), s5e candidate R, 135 MeV input, completeness fixed (KNOWN_ISSUES 113)",
       "input_npz_sha256": INPUT_SHA, "replicas": "a3_rounding_shifts.json inputs, boot_b1 to boot_b100",
       "controls": {"C-PIN files": len(files), "C-REPRO max_rel_diff": repro, "C-R16 max_rel_diff": c16},
       "fixed_over_unfixed": {"min": float((sig / sig0).min()), "median": float(np.median(sig / sig0)), "max": float((sig / sig0).max())},
       "code_sha256": {p.name: sha(p) for p in (Path(__file__), RB / "rebuild_lib.py", PV / "pvl_lib.py", PV / "cells/L-5D-PV.json",
                                                A3 / "a3_rounding_shifts.json", A3 / "a3_rounding_shifts.csv")},
       "numpy": np.__version__}
k = len(cells["J"])
rec["J"] = {"cells": cells["J"], "sigma_stat": sig[:k].tolist()}
rec["EW"] = {"cells": cells["EW"], "sigma_stat": sig[k:].tolist()}
with open(out, "x", encoding="utf-8") as fh:
    json.dump(rec, fh, indent=1)
    fh.write("\n")
print(json.dumps({"controls": rec["controls"], "fixed_over_unfixed": rec["fixed_over_unfixed"], "sha256": sha(out)}))
