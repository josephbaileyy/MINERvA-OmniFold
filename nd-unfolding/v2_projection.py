#!/usr/bin/env python3
"""The 2D, 3D, 4D and (E_avail, W) views of the version-2 five-observable result: DECLARATION V2-PROJ (rev 2), sections 1-4.

Three steps, in the declaration's order. Each writes a new directory. ``measure`` names and checks both earlier files; ``empty``
does not name the replay's:

    python3 v2_projection.py replay  --files DIR --out NEW_DIR       control 6, on version 1's per-event weights only
    python3 v2_projection.py empty   --table FILE --declaration FILE --out NEW_DIR
                                                                    the empty bins and the ten binning files, from the
                                                                    kinematics table alone, before any unfolded value
    python3 v2_projection.py measure --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW_DIR
                                                                    f_B, g_B, V_B and controls 1-5 and 7

``measure`` refuses to start without the director's committed line "V2-PROJ FIRST NUMBER GO", and unless its own inputs file
and the assembly's are committed too. Every member is read, checked and
projected by the sixteen-cell assembler's own functions (``v2_s1_assemble.read_all`` and ``assemble``), from the same inputs
file at the same sha256, onto the sixteen cells and the ten binnings at once. If control 2 (f, a block or the total), 3, 4, 5
or 7 fails, or the seed block is not zero, it writes ``controls.json`` alone, with no projected value, and exits 3. Control 1,
the period truths' part of control 2 and control 6 refuse instead: exit 1 with a message, and nothing is written. The
comparisons are ``v2_projection_compare.py``'s; they need ``controls.json`` committed first.

INPUTS.json (``v2-projection-inputs/1``), paths from its own directory; a pin is {path, sha256}:
  first_number_go, replay, empty   pins: the GO (committed at HEAD of its checkout), ``replay.json`` and ``empty.json``
  assembly      {inputs, npz}: the sixteen-cell assembly's inputs file and its output
  central       {weights, table}: paths; their digests are the declaration's
  cresp         {inputs, run, npz}: v2_cresp.py's inputs file, run.json and cresp.npz
  run_periods   {inputs, readout}: v2_run_periods.py's inputs file and its readout
  truths        {report, histograms, PA, PB, PC, ALL}: the union-grid period truths, the report of the program that made
                them, and the fetched histograms that the report names, from which control 4 is recomputed
  models        {tune_v1, genie_mec, nuwro, gibuu}: {product, side} paths; their digests are the declaration's
  model_label   pin: the C_model readout, for its positive control's verdict
  inflation     pin: fd_vf_addition's vf_block.npz
  completeness_ruling  pin: the director's RULING-COMPLETENESS-1222.md

MEASURES: sums of declared products. CANNOT AUTHORIZE: coverage at these binnings, a release, any claim.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_cresp as vc  # noqa: E402
import v2_own_weights as ow  # noqa: E402
import v2_run_periods as vp  # noqa: E402
import v2_s1_assemble as va  # noqa: E402
import v2_union_cells as uc  # noqa: E402
from v2_union_cells import exact_keys, pinned_bytes, refuse, strict_json  # noqa: E402
import fd_vf_addition as fv  # noqa: E402  (the inflation file's key names)

sa, common, au = va.sa, uc.common, vp.au
STATUS = "PRELIMINARY"                                          # what the program writes; no option changes it
MADE_UP = "MADE-UP NUMBERS"                                     # the status that tests and examples set: any number of replicas
DECLARATION = "b73eef13fe91a705cc7223468fce8b555b72e6390974afe913ab1738634d89ae"
GO_LINE = "V2-PROJ FIRST NUMBER GO"
N_STAT = 2000                                                   # the statistical replicas that the declaration names
NORMALIZATION = 0.014                                           # the declared 1.4 %
# the declaration's pin table (section 3)
PINS = {
    "weights": "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5",
    "table": "a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e",
    "input_npz": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f",
    "input_npz_periods_all": "68635d041220c3e910f5ff191f85467d2a3fefe584aac170686ff369a2400aad",   # the period inputs' own file of all periods
    "central_union": "72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16"}
V1 = {"weights.npz": "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6",
      "constants.npz": "d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01",
      "constants.json": "8f009d828163161418e94997428c80a8c723fa3a015fcb63165861aa3312c3aa"}
_R2 = "docs/orchestration/state/proj5d-published-r2-20261210/"
V1_RECORDS = {"values": (_R2 + "proj5d-out.json", "e380ea7efe7cc4c66190141a09ffc2dd07fe863da0a161c6b0c09cc1df69c2d1"),
              "dropped": (_R2 + "sentinel-out.json", "939f5fa564d0220792500e44042f5061fd0c237d4aa57a96ffbed9179bafcc80")}
# the four data-prior model unfolds: (product, side file); cmodel139-20261222/files.tsv, copyhome-20261222/files.tsv
MODELS = {
    "tune_v1": ("548a9201d6c4a0d12f51a5c9a99b5128db2fe7dc418c3aaf0141be0e3876d9bc",
                "f1e9b09cc092d4aeb6a72ac717ca7b6fcaed7bf03fc73275382d69e2b83d1419"),
    "genie_mec": ("f1a37e758ee5e344fe45a3e02d3b78f4d2e853ef0f102590aa6f534a00fa5a1c",
                  "904b2e814929ba3590d968ff8be817987fc5488448c358fc3547ae0fc3802bf4"),
    "nuwro": ("045ce75294fc3fbcb190e2dc3ce28378f5d512b61a226f8e2d0a72ba2caabdcc",
              "2c8c2ad0c4eeea4b8b626471b0dbb72562a0964a9665eaf5cdd65de53b993b5c"),
    "gibuu": ("2f54c77aeae0f7679b333be095fd406f05a620981ad4549ac90c5fa228a56801",
              "2a0445f9b58edd6fcf3a5827e2c6c1e88af2951e7dd794d4b8c4e935fdd4d275")}
VERTICES = ("genie_mec", "nuwro", "gibuu")                      # build_cmodel5d.VERTICES; tune_v1 is the reference
KEYS = ("schema", "definition", "first_number_go", "replay", "empty", "assembly", "central", "cresp", "run_periods", "truths",
        "models", "model_label", "inflation", "completeness_ruling")
MUON = ("M205", "P-pT", "P-pz", "TOT")                          # f_B from the per-event weights
HADRON = ("P-Eav", "P-q3", "P-W", "J-Eav-q3", "J-Eav-W")
COLUMN = dict(zip(uc.AXES, ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W")))
PT, PZ = np.array(uc.PUBLISHED_PT), np.asarray(uc.FINE_EDGES[1])
AREA = np.outer(np.diff(PT), np.diff(PZ)).ravel()               # the 224 muon bins, pT x p-parallel, C order
CM2 = 1.0e4                                                     # xsec_nd: cm^2 per m^2
UNDEFINED = -9999                                               # a true q3 or W that does not exist
# RULING-COMPLETENESS-1222.md: the limit stays 1e-3, except two cells of PB's truth at this input, at no larger a value, and
# the weight-only universes ("bank"), whose c has no limit because only their union histograms may be used
RULING = "a852a26b65659390b87cd2f9a510194435df49abe7d2d494babdde1308801b75"
C_LIMIT = 1e-3
PB_INPUT = "30577b0c42cc862406f53806c9428642fb9767070e93edadbf2899fb10f622b9"
PB_CELLS = {(1, 3, 2, 1, 1): 1.3931532331556973e-3, (1, 4, 2, 1, 1): 1.2875266103689054e-3}
CLASSES_C = ("period_PA", "period_PB", "period_PC", "period_ALL", "detector", "bank", "lateral", "cresp")


# --------------------------------------------------------------------------------------------- sums over events

def bin_of(x, edges) -> np.ndarray:
    """np.histogram's bin (last edge inclusive), -1 outside."""
    x, e = np.asarray(x, np.float64), np.asarray(edges, np.float64)
    i = np.searchsorted(e, x, side="right") - 1
    i[x == e[-1]] = e.size - 2
    i[i > e.size - 2] = -1
    return i


def muon_cell(pt, pz) -> np.ndarray:
    """Each event's bin among the 224 on MINERvA's edges, -1 outside."""
    i, j = bin_of(pt, PT), bin_of(pz, PZ)
    return np.where((i >= 0) & (j >= 0), 16 * i + j, -1)


def per_weight(pt, phi: np.ndarray, nucleons: float, pot: float) -> np.ndarray:
    """1 / (flux x nucleons x exposure), cm^2 per nucleon, with the flux of the event's parent fine pT bin."""
    i = bin_of(pt, uc.FINE_EDGES[0])
    return CM2 / (np.asarray(phi, np.float64)[i] * nucleons * pot)


def event_sums(cell, w, factor, select=None, completeness=1.0) -> np.ndarray:
    """The 224 sums of w x factor / completeness over the selected events. ``completeness`` and ``select`` are arguments, so
    version 1's replay and version 2's f_B are one function."""
    use = cell >= 0 if select is None else (cell >= 0) & select
    c = np.asarray(w, np.float64) * factor / completeness
    return np.bincount(cell[use], weights=c[use], minlength=PT.size * PZ.size - PT.size - PZ.size + 1)


def muon_views(full: np.ndarray, cells: dict) -> dict:
    """M205 and its three sums, from values on the 224 bins; ``cells`` gives each binning's grid cells."""
    m = np.zeros(full.size)
    inside = uc.v2_proj_binnings()["M205"]["reported"]
    m[inside] = full[inside]
    m = m.reshape(PT.size - 1, PZ.size - 1)
    whole = {"M205": m.ravel(), "P-pT": m.sum(axis=1), "P-pz": m.sum(axis=0), "TOT": m.sum(keepdims=True).ravel()}
    return {k: whole[k][cells[k]] for k in MUON}


# ------------------------------------------------------------------------------------------------------- files

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def dump(doc) -> bytes:
    return (json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n").encode()


def finite(x):
    """The same document with "infinite" or "not a number" for such a value, which JSON cannot hold."""
    if isinstance(x, dict):
        return {k: finite(v) for k, v in x.items()}
    if isinstance(x, list):
        return [finite(v) for v in x]
    return x if not isinstance(x, float) or np.isfinite(x) else "not a number" if np.isnan(x) else "infinite"


def within(limit: float, *values) -> bool:
    """Every value is at most the limit. max() would pass over a value that is not a number."""
    return all(v <= limit for v in values)


def code_digests() -> dict:
    return {**va.code_digests(), **{Path(m).name: sa.sha256(Path(m).resolve()) for m in (__file__, vc.__file__, vp.__file__,
                                                                                         au.__file__, vc.bc.__file__)}}


def write_dir(out: Path, files: dict[str, bytes]) -> dict:
    """All the files, or no directory."""
    if os.path.lexists(out):
        refuse(f"{out} exists")
    tmp = Path(tempfile.mkdtemp(prefix=".v2-proj-", dir=Path(out).resolve().parent))
    try:
        for name, raw in files.items():
            va.write_new(tmp / name, raw)
        tmp.chmod(0o755)
        tmp.rename(out)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return {n: sha(raw) for n, raw in files.items()}


def arrays_of(path, digest: str, what: str) -> dict:
    return uc._npz(Path(path), digest, what)


def meta_of(a: dict, what: str, key: str = "meta") -> dict:
    if key not in a:
        refuse(f"{what} has no {key}")
    return strict_json(str(a[key]).encode(), f"{what}: {key}")


# ------------------------------------------------------------------------------------------ control 6: the replay

def rel_max(a, b) -> float:
    """The largest relative difference; where b is zero, a must be zero too."""
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    nz = b != 0
    if a.shape != b.shape or not np.all(np.isfinite(a)) or np.any(a[~nz]):
        return float("inf")
    return float(np.max(np.abs(a[nz] / b[nz] - 1))) if nz.any() else 0.0


def check_replay(r: dict) -> None:
    """Control 6's record: made by this code from the pinned files, on the 205 bins, with both differences within the limit."""
    if (r.get("schema"), r.get("pass"), r.get("code_sha256")) != ("v2-projection-replay/1", True, code_digests()):
        refuse("control 6 has not passed with this code")
    if (r.get("bins"), r.get("inputs_sha256")) != (205, {**V1, **{p: s for p, s in V1_RECORDS.values()}}):
        refuse("the replay is not of the 205 bins and version 1's pinned files")
    for k in ("values_max_rel", "dropped_share_max_abs"):
        if type(r.get(k)) is not float or not 0 <= r[k] <= 1e-9:
            refuse(f"the replay's {k} is {r.get(k)!r}, not a number within 1e-9")


def replay(files: Path, out: Path) -> dict:
    """Version 1's 205 values and its shares of left-out events, by version 1's own definitions (control 6)."""
    c = arrays_of(files / "constants.npz", V1["constants.npz"], "constants.npz")
    cj = strict_json(pinned_bytes({"path": "constants.json", "sha256": V1["constants.json"]}, files, "constants.json"), "constants.json")
    w = arrays_of(files / "weights.npz", V1["weights.npz"], "weights.npz")
    rec = {k: {b["bin"]: b for b in strict_json(pinned_bytes({"path": p, "sha256": s}, _ND.parent, k), k)["bins"]}
           for k, (p, s) in V1_RECORDS.items()}
    fine, wu = w["fine_index"].astype(np.int64), w["w_unfolded"].astype(np.float64)
    inside = fine >= 0
    good = np.zeros(fine.size, bool)
    good[inside] = c["good"].ravel()[fine[inside]]
    comp = np.ones(fine.size)                                   # an event outside ``good`` is not selected
    comp[good] = c["completeness"].ravel()[fine[good]].astype(np.float64)
    cell = muon_cell(w["truth_pt"], w["truth_pz"])
    factor = per_weight(w["truth_pt"], c["flux"], float(cj["n_nucleons"]), float(cj["data_pot"]))
    ours = event_sums(cell, wu, factor, good, comp) / AREA
    total, left = event_sums(cell, wu, 1.0), event_sums(cell, wu, 1.0, ~inside)
    order = sorted(rec["values"].values(), key=lambda b: (b["ip"], b["iz"]))
    cells = [16 * (b["ip"] - 1) + b["iz"] - 1 for b in order]
    if cells != uc.v2_proj_binnings()["M205"]["reported"] or set(rec["dropped"]) != set(rec["values"]):
        refuse("version 1's record is not on the 205 reported bins")
    share = np.divide(left, total, out=np.zeros(total.size), where=total != 0)[cells]
    a = rel_max(ours[cells], [b["ours"] for b in order])
    b = float(np.max(np.abs(share - [rec["dropped"][b["bin"]]["dropped_share"] for b in order])))
    doc = {"schema": "v2-projection-replay/1", "control": "6", "bins": len(cells), "values_max_rel": a, "values_rtol": 1e-9,
           "dropped_share_max_abs": b, "dropped_share_atol": 1e-9, "events": int(fine.size), "left_out_events": int((~inside).sum()),
           "pass": bool(a <= 1e-9 and b <= 1e-9), "inputs_sha256": {**V1, **{p: s for p, s in V1_RECORDS.values()}},
           "code_sha256": code_digests()}
    if not np.isfinite(a) or not np.isfinite(b):
        refuse("the replay is not finite, or fills a bin that version 1 left at zero")
    write_dir(out, {"replay.json": dump(doc)})
    return doc


# -------------------------------------------------------------------------------------------------- the empty bins

def read_table(path) -> dict:
    t = arrays_of(path, PINS["table"], "the kinematics table")
    m = meta_of(t, "the kinematics table")
    if m.get("definition") != "139" or m.get("input_npz_sha256") != PINS["input_npz"]:
        refuse("the kinematics table is not definition 139's central one")
    common.check_entry(m, t["entry"])
    for k in (*COLUMN.values(), "fine_index", "w_prior"):
        if k not in t or t[k].shape != t["entry"].shape:
            refuse(f"the kinematics table's {k} is missing or has another length")
    for k in ("truth_pt", "truth_pz", "w_prior"):
        if not np.all(np.isfinite(t[k])):
            refuse(f"the kinematics table's {k} has a value that is not finite")
    return t


def grid_cell(t: dict, edges: dict) -> np.ndarray:
    """Each event's cell on the product grid of the named axes (v2_union_cells.product_cells' order), -1 outside."""
    n = t["entry"].size
    cell, ok = np.zeros(n, np.int64), np.ones(n, bool)
    for a in (a for a in uc.AXES if a in edges):
        i = bin_of(t[COLUMN[a]], edges[a])
        ok &= i >= 0
        cell = cell * (len(edges[a]) - 1) + i
    return np.where(ok, cell, -1)


def empty_bins(t: dict) -> dict[str, list[int]]:
    """Each binning's reported cells in which no event of the table falls."""
    out = {}
    for name, b in uc.v2_proj_binnings().items():
        cell = grid_cell(t, b["edges"])
        if b["restrict"] is not None:
            r = grid_cell(t, b["restrict"]["edges"])
            cell[~(np.isin(r, b["restrict"]["keep"]) if "keep" in b["restrict"] else r >= 0)] = -1
        n = int(np.prod([len(e) - 1 for e in b["edges"].values()], dtype=np.int64))
        count = np.bincount(cell[cell >= 0], minlength=n)
        out[name] = [c for c in (range(n) if b["reported"] is None else b["reported"]) if count[c] == 0]
    return out


def empty(table: Path, declaration: Path, out: Path) -> dict:
    raw = pinned_bytes({"path": str(Path(declaration).resolve()), "sha256": DECLARATION}, Path("/"), "the declaration")
    rel = os.path.relpath(Path(declaration).resolve(), Path(out).resolve())
    lists, files, rows = empty_bins(read_table(table)), {}, {}
    for name, b in uc.v2_proj_binnings().items():
        n = int(np.prod([len(e) - 1 for e in b["edges"].values()], dtype=np.int64))
        d = {"schema": uc.SCHEMA_BINNING, "name": name, "kind": "grid", "edges": b["edges"], "value": b["value"],
             "declaration": {"path": rel, "sha256": sha(raw)}}
        if b["restrict"] is not None:
            d["restrict"] = b["restrict"]
        keep = [c for c in (range(n) if b["reported"] is None else b["reported"]) if c not in set(lists[name])]
        if lists[name]:
            d["empty"] = lists[name]
        if len(keep) != n:
            d["keep"] = keep
        files[f"binning-{name}.json"] = dump(d)
        rows[name] = {"path": f"binning-{name}.json", "sha256": sha(files[f"binning-{name}.json"]), "empty": lists[name],
                      "empty_sha256": sha(json.dumps(lists[name]).encode())}
    doc = {"schema": "v2-projection-empty/1", "rule": "no event of the central member's kinematics table falls in the bin",
           "declaration_sha256": DECLARATION, "table_sha256": PINS["table"], "binnings": rows, "code_sha256": code_digests()}
    write_dir(out, {**files, "empty.json": dump(doc)})
    return {n: len(v) for n, v in lists.items()}


# ---------------------------------------------------------------------------------------- the binnings, read at once

class Stack:
    """The sixteen cells and the ten binnings as one vector, for ``v2_s1_assemble.read_all``."""

    def __init__(self, binnings: list[uc.Binning]):
        self.binnings, self.name = binnings, "stack"
        self.start = np.cumsum([0] + [b.n for b in binnings])
        self.n = int(self.start[-1])

    def project(self, u) -> np.ndarray:
        return np.concatenate([b.project(u) for b in self.binnings])

    def slices(self, filled: np.ndarray) -> dict:
        """Each binning's place in the vector of filled bins."""
        at = np.concatenate([[0], np.cumsum(filled)])
        return {b.name: slice(int(at[i]), int(at[j])) for b, i, j in zip(self.binnings, self.start, self.start[1:])}


def overlap(stack: Stack, cells16: uc.Binning, content: np.ndarray) -> np.ndarray:
    """W: W[b, R] = g(b and R) / g(R), from the central's union-cell contents."""
    out = np.zeros((stack.n, cells16.n))
    r = cells16.cell_of_union
    for b, i in zip(stack.binnings, stack.start):
        both = (b.cell_of_union >= 0) & (r >= 0)
        np.add.at(out, (i + b.cell_of_union[both], r[both]), content[both])
    return out / np.bincount(r[r >= 0], weights=content[r >= 0], minlength=cells16.n)


def neighbours(cells: np.ndarray, shape: tuple, V: np.ndarray) -> dict:
    """The correlation of every two filled bins that share an edge, and the median. ``cells``: the bins' numbers, C order."""
    at, pairs = {int(c): i for i, c in enumerate(cells)}, []
    for c in at:
        k = np.unravel_index(c, shape)
        for a in range(len(shape)):
            if k[a] + 1 < shape[a]:
                other = c + int(np.prod(shape[a + 1:], dtype=int))
                if other in at:
                    pairs.append((c, other))
    s = np.sqrt(np.diag(V))
    rho = [float(V[at[a], at[b]] / (s[at[a]] * s[at[b]])) for a, b in sorted(pairs)]
    return {"pairs": [list(p) for p in sorted(pairs)], "correlation": rho, "median": float(np.median(rho)) if rho else None}


def binning_files(pin: dict, base: Path, d_asm: dict, definition_raw: bytes) -> tuple[list, dict]:
    raw = pinned_bytes(pin, base, "empty.json")
    e, at = strict_json(raw, "empty.json"), (base / pin["path"]).parent
    names = tuple(uc.v2_proj_binnings())
    if (e.get("schema"), e.get("declaration_sha256"), e.get("table_sha256")) != (
            "v2-projection-empty/1", DECLARATION, PINS["table"]) or sorted(e["binnings"]) != sorted(names):
        refuse("empty.json is not this declaration's list for the central member's table")
    fine_map = d_asm["h2_definition"]["fine_map_sha256"]
    out, cells = [], {}
    for name in names:
        row = e["binnings"][name]
        b = uc.load_binning({k: row[k] for k in ("path", "sha256")}, at, definition_raw, fine_map)
        d = strict_json(pinned_bytes({k: row[k] for k in ("path", "sha256")}, at, name), name)
        if b.name != name or d.get("empty", []) != row["empty"] or sha(json.dumps(row["empty"]).encode()) != row["empty_sha256"]:
            refuse(f"binning {name}: its file and empty.json's list differ")
        out.append(b)
        cells[name] = np.array(d.get("keep", range(b.n)))
    return out, {"cells": cells, "empty": {k: e["binnings"][k]["empty"] for k in names}}


# ---------------------------------------------------------------------------------------- the classes beyond the assembly's

def member_vectors(rows: dict, stack: Stack, what: str) -> tuple[dict, dict]:
    """{name: (product, its sha256, side file, its sha256)} -> each member's vector, and what was read."""
    x, used, worst = {}, {}, 0.0
    for name, (p, ps, s, ss) in rows.items():
        r = uc.read_member(f"{what} {name}", Path(p), ps, Path(s), ss, "139")
        x[name], used[name] = stack.project(r["union_xsec"]), {"product": ps, "side": ss}
        worst = max(worst, r["union_max_rel"])
    return x, {"members": used, "union_max_rel": worst}


def cresp_rows(d: dict, base: Path, asm_sha: str) -> tuple[dict, np.ndarray]:
    """The accepted C_resp class's members, from the inputs file that C_resp itself was built from."""
    exact_keys(d, ("inputs", "run", "npz"), "inputs: cresp")
    run = strict_json(pinned_bytes(d["run"], base, "C_resp's run.json"), "C_resp's run.json")
    said = (run.get("schema"), run.get("definition"), run.get("inputs_file_sha256"), run.get("source_assembly_sha256"),
            (run.get("outputs_sha256") or {}).get("cresp.npz"))
    if said != ("v2-cresp-run/1", "139", d["inputs"]["sha256"], asm_sha, d["npz"]["sha256"]):
        refuse("C_resp's run.json is not for this inputs file, assembly and matrix")
    i = strict_json(pinned_bytes(d["inputs"], base, "C_resp's inputs file"), "C_resp's inputs file")
    at = (base / d["inputs"]["path"]).parent
    _, rows = vc.certified_manifest(pinned_bytes(i["record"], at, "C_resp's record"), "cresp139")
    by, root = {r["member"].removesuffix(".npz"): r for r in rows}, at / i["root"]
    want = [f"{s}_{e}" for s in vc.bc.PRIMARY for e in ("m1", "p1")]
    if not {vc.stem(v) for v in want} <= set(by):
        refuse("the certified manifest lacks a response member")
    ref = arrays_of(base / d["npz"]["path"], d["npz"]["sha256"], "C_resp's matrix")["C_resp"]
    return {v: (va.below(root, by[vc.stem(v)]["product"], v), by[vc.stem(v)]["product_sha256"],
                va.below(root, by[vc.stem(v)]["side"], v), by[vc.stem(v)]["side_sha256"]) for v in want}, ref


def period_rows(d: dict, base: Path, asm_sha: str, cresp_sha: str) -> tuple[dict, dict, dict, Path]:
    """The three period centrals, from the inputs file of the committed run-period readout."""
    exact_keys(d, ("inputs", "readout"), "inputs: run_periods")
    r = strict_json(pinned_bytes(d["readout"], base, "the run-period readout"), "the run-period readout")
    i = strict_json(pinned_bytes(d["inputs"], base, "the run periods' inputs file"), "the run periods' inputs file")
    at, said = (base / d["inputs"]["path"]).parent, r.get("inputs_sha256") or {}
    if (r.get("schema"), r.get("definition")) != ("fd-ct-5b-periods/1", "139") or (said.get("inputs_file"), said.get(
            "source_assembly"), said.get("cresp")) != (d["inputs"]["sha256"], asm_sha, cresp_sha):
        refuse("the run-period readout is not for this inputs file, assembly and C_resp")
    p = i["parts"]["centrals"]
    got, _ = va.load_class("periods", {"manifests": [{**p["manifest"], "root": p["root"], "report": None}], "rosters": i["rosters"]},
                           at, "139")
    rows = {}
    for P in vp.PER:
        m = got.get(vp.stem(P, None))
        if m is None or m["product_sha256"] != said["unfolds"][P]["None"]:
            refuse(f"{P}'s central is not the one the readout used")
        rows[P] = (m["product"], m["product_sha256"], m["side"], m["side_sha256"])
    return rows, r, i, at


def truth_vectors(d: dict, base: Path, stack: Stack, readout: dict, i: dict, at: Path) -> tuple[dict, dict]:
    """T_X on the union grid, each re-summed to the fine-grid truth that the readout used; and control 4."""
    exact_keys(d, ("report", "histograms", *vp.PER, "ALL"), "inputs: truths")
    rep = strict_json(pinned_bytes(d["report"], base, "the truths' report"), "the truths' report")
    said, x, worst = readout["inputs_sha256"], {}, 0.0
    if rep.get("tar_sha256") != d["histograms"]["sha256"]:
        refuse("the histograms are not the ones the truths' report was made from")
    for P in (*vp.PER, "ALL"):
        if (rep.get("truths") or {}).get(P, {}).get("union_sha256") != d[P]["sha256"]:
            refuse(f"{P}'s union truth is not the report's")
        a = arrays_of(base / d[P]["path"], d[P]["sha256"], f"{P}'s union truth")
        m, npz = meta_of(a, f"{P}'s union truth"), PINS["input_npz_periods_all"] if P == "ALL" else said["input_npz"][P]
        if (m.get("schema"), m.get("definition"), m.get("period"), m.get("input_npz_sha256")) != (common.SCHEMA_UNION, "139", P, npz):
            refuse(f"{P}'s union truth is of another period, definition or input")
        if not all(np.array_equal(a[f"union_edges_{k}"], e) for k, e in enumerate(uc.UNION_EDGES)):
            refuse(f"{P}'s union truth is not on the union grid")
        if P == "ALL":
            continue
        if m.get("product_sha256") != said["truths"][P] or i["truths"][P]["sha256"] != said["truths"][P]:
            refuse(f"{P}'s union truth was not split from the truth that the readout used")
        fine = vp.fine(vp.npz(pinned_bytes(i["truths"][P], at, f"{P}'s fine truth")), f"{P}'s fine truth")
        c = common.check_union(a["union_xsec"], uc.UNION_EDGES, fine, uc.FINE_EDGES)
        if not c["pass"]:
            refuse(f"control 2: {P}'s union truth does not re-sum to its fine one: {c['max_rel']:.3e}")
        x[P], worst = stack.project(a["union_xsec"]), max(worst, c["max_rel"])
    four = completeness_control(pinned_bytes(d["histograms"], base, "the fetched histograms"), said["input_npz"]["PB"])
    return x, {"union_max_rel": worst, "completeness": four}


def central_sums(d: dict, side_meta: dict, phi: np.ndarray) -> dict:
    """The 224 per-event sums of the central member: with every event, without the added ones, and of the prior."""
    t = read_table(d["table"])
    a = arrays_of(d["weights"], PINS["weights"], "the central weights")
    m, tm = meta_of(a, "the central weights"), meta_of(t, "the kinematics table")
    try:
        common.check_row(m, tm, PINS["table"], t["entry"])
    except common.Refused as exc:
        refuse(f"the central weights: {exc}")
    if m.get("product_identity_sha256") != side_meta["product_identity_sha256"]:
        refuse("the weights are not the central member's: only its own per-event weights may be summed")
    w = a["w"]
    if w.shape != t["entry"].shape or not np.all(np.isfinite(w)) or np.any(w < 0):
        refuse("the central weights have another length, or a value that is negative or not finite")
    n = side_meta["normalization"]
    cell = muon_cell(t["truth_pt"], t["truth_pz"])
    factor = per_weight(t["truth_pt"], phi, float(n["n_nucleons"]), float(n["data_pot"]))
    on_grid = t["fine_index"] >= 0
    undefined = (t["truth_q3"] == UNDEFINED) | (t["truth_W"] == UNDEFINED)
    other = int(np.sum((cell >= 0) & ~on_grid & ~undefined))
    if other or np.any(on_grid & undefined):
        refuse(f"{other} events outside the fine grid have both a true q3 and a true W: the declaration does not cover them")
    use = (cell >= 0) & on_grid                                 # the hadronic binnings: all 224 muon bins, no added events
    prior = (np.asarray(t["w_prior"], np.float64) * factor)[use]
    hadron = {}
    for k in HADRON:
        edges = uc.v2_proj_binnings()[k]["edges"]
        hadron[k] = np.bincount(grid_cell(t, edges)[use], weights=prior, minlength=int(np.prod([len(e) - 1 for e in edges.values()])))
    return {"hadron_prior": hadron, "all": event_sums(cell, w, factor), "on_grid": event_sums(cell, w, factor, on_grid),
            "added": event_sums(cell, w, factor, ~on_grid), "prior": event_sums(cell, t["w_prior"], factor), "added_events": int(np.sum((cell >= 0) & ~on_grid))}


# ----------------------------------------------------------------------------------------------------- the controls

def completeness_control(tar: bytes, pb_input: str) -> dict:
    """Control 4, recomputed from the fetched histograms: c = a fine cell's summed weights over its truth denominator, for one
    member of each class. A class that is not in them has none, and that is a failure."""
    out = {"what": "completeness c per class: the largest |c - 1| over fine cells", "limit": C_LIMIT, "largest": {}, "failed": {},
           "ruling_sha256": RULING, "bank": "no limit: read only through union histograms, which control 1 re-sums to xsec_flat"}
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        raw = {m.name: t.extractfile(m).read() for m in t if m.isreg()}
    for k in CLASSES_C:
        if k + ".npz" not in raw:
            out["failed"][k] = "not measured"
            continue
        a = vp.npz(raw[k + ".npz"])
        w, d = np.asarray(a["fine_sumw"], float), np.asarray(a["denom_nd"], float)
        if w.shape != uc.FINE_SHAPE or d.shape != w.shape or not np.all(np.isfinite(w)) or not np.all(np.isfinite(d)):
            refuse(f"control 4: {k}'s histograms have the wrong form")
        off = np.abs(np.divide(w, d, out=np.ones(w.shape), where=d > 0) - 1)
        out["largest"][k] = float(off.max())
        if np.any((d <= 0) & (w != 0)):
            out["failed"][k] = "weight in a cell without a denominator"
        elif k != "bank":
            allowed = PB_CELLS if k == "period_PB" and pb_input == PB_INPUT else {}
            bad = [c for c in map(tuple, np.argwhere(off > C_LIMIT).tolist()) if off[c] > allowed.get(c, 0) * (1 + 1e-12)]
            if bad:
                out["failed"][k] = f"{len(bad)} cells over the limit, e.g. {bad[0]}"
    return out


def matrix_problem(C: np.ndarray) -> str | None:
    """Control 7."""
    if not np.all(np.isfinite(C)):
        return "not finite"
    if np.abs(C - C.T).max() > 1e-12 * np.abs(C).max():
        return "not symmetric"
    e = np.linalg.eigvalsh((C + C.T) / 2)
    if e.min() < -1e-12 * e.max():                              # only their ratio: an eigenvalue is a covariance value
        return f"smallest eigenvalue {e.min() / e.max():.1e} of the largest" if e.max() > 0 else "no positive eigenvalue"
    return None


def scaled_max(C, ref, total) -> float:
    """The largest |dC_ij| / sqrt(C_ii C_jj); infinite where the shapes differ or a value is not a number."""
    s = np.sqrt(np.diag(total))
    C, ref = np.asarray(C, float), np.asarray(ref, float)
    if C.shape != ref.shape or not np.all(np.isfinite(C)) or not np.all(np.isfinite(ref)):
        return float("inf")
    return float(np.max(np.abs(C - ref) / np.outer(s, s)))


def group_of(name: str) -> str:
    return name if not name.startswith("C_") or name in ("C_model", "C_resp", "C_PL5D") else va.group_of(name)


def build(d: dict, base: Path) -> tuple[dict, dict, dict]:
    """The controls, the arrays and the readout."""
    # --- the assembly, its inputs file and the binnings
    exact_keys(d["assembly"], ("inputs", "npz"), "inputs: assembly")
    d_asm = va.check_inputs(strict_json(committed_pin(d["assembly"]["inputs"], base, "the assembly's inputs"), "the assembly's inputs"))
    if (d_asm["mode"], d_asm["definition"], d_asm["input_npz_sha256"]) != ("assembly", "139", PINS["input_npz"]):
        refuse("the assembly's inputs file is not definition 139's assembly of the declared central")
    if d_asm["n_stat"] != N_STAT and STATUS != MADE_UP:
        refuse(f"the assembly has {d_asm['n_stat']} statistical replicas; the declaration says {N_STAT}")
    if d_asm["normalization_fraction"] != NORMALIZATION:        # control 2 would pass: the assembly has the same value
        refuse(f"the assembly's normalization uncertainty is {d_asm['normalization_fraction']}; the declaration says {NORMALIZATION}")
    at = (base / d["assembly"]["inputs"]["path"]).parent
    asm_sha = d["assembly"]["npz"]["sha256"]
    asm = arrays_of(base / d["assembly"]["npz"]["path"], asm_sha, "the sixteen-cell assembly")
    asm_meta = meta_of(asm, "the sixteen-cell assembly")
    if (asm_meta.get("schema"), asm_meta.get("inputs_file_sha256")) != ("v2-s1-assembly/1", d["assembly"]["inputs"]["sha256"]):
        refuse("the assembly was not made from this inputs file")
    definition_raw = pinned_bytes(d_asm["h2_definition"], at, "the H2 definition")
    cells16 = uc.cells16("cells16", definition_raw, d_asm["h2_definition"]["fine_map_sha256"])
    ten, lists = binning_files(d["empty"], base, d_asm, definition_raw)
    if empty_bins(read_table(base / d["central"]["table"])) != lists["empty"]:
        refuse("empty.json's lists are not the bins in which the table has no event")
    stack = Stack([cells16, *ten])

    # --- every member, by the assembler's reader
    pins = va.pins_of(d_asm["input_manifests"], at, "139")
    have = {k: va.load_class(k, d_asm["classes"][k], at, "139") for k in va.CLASSES}
    va.check_members(d_asm, have)
    central = have["central"][0][va.CENTRAL]
    if central["side_sha256"] != PINS["central_union"]:
        refuse("the central's union histogram is not the declared one")
    flux_w = va.flux_weights(pinned_bytes(d_asm["flux_constraint"], at, "the flux constraint file"))
    x, used, worst = va.read_all(d_asm, at, stack, have, pins)
    if used != asm_meta["members_sha256"]:
        refuse("the members read are not the ones the assembly read")
    cresp_x, cresp_ref = cresp_rows(d["cresp"], base, asm_sha)
    cresp_x, cresp_used = member_vectors(cresp_x, stack, "C_resp")
    rows, readout, i_per, at_per = period_rows(d["run_periods"], base, asm_sha, d["cresp"]["npz"]["sha256"])
    per_x, per_used = member_vectors(rows, stack, "run period")
    truth_x, truth = truth_vectors(d["truths"], base, stack, readout, i_per, at_per)
    exact_keys(d["models"], MODELS, "inputs: models")
    model_x, model_used = member_vectors({v: (base / d["models"][v]["product"], p, base / d["models"][v]["side"], s)
                                          for v, (p, s) in MODELS.items()}, stack, "model")
    label = strict_json(pinned_bytes(d["model_label"], base, "the C_model readout"), "the C_model readout")
    verdict = (label.get("positive_control") or {}).get("verdict")
    made = {v: (label.get("inputs") or {}).get("products_sha256", {}).get(f"L-5D-PV_e_{v}") for v in MODELS}
    if verdict not in ("PASS", "FAIL", "NOT_POWERED") or made != {v: p for v, (p, _) in MODELS.items()}:
        refuse("the C_model readout has no verdict, or is not of these four unfolds")

    # --- the filled bins; a bin of the empty list must hold nothing
    c = uc.read_member(va.CENTRAL, central["product"], central["product_sha256"], central["side"], central["side_sha256"], "139")
    phi, _ = va.x01_factors(pinned_bytes(d_asm["x01"], at, "X01"))
    va.check_flux(c["side_meta"], phi, va.CENTRAL)
    content = c["union_xsec"].ravel(order="C") * uc.union_volume()
    declared = uc.v2_proj_binnings()
    for name, cells in lists["empty"].items():
        whole = uc.grid(name, declared[name]["edges"], "integral", None, declared[name]["restrict"]).project(c["union_xsec"])
        if np.any(whole[cells] != 0):
            refuse(f"binning {name}: a bin with no event in the table holds a value")
    g_all = x[va.CENTRAL]
    filled = g_all > 0
    if not np.all(filled[:16]):
        refuse("a reporting cell is not positive")
    at_of, g = stack.slices(filled), g_all[filled]
    own = {b.name: filled[i:j] for b, i, j in zip(stack.binnings, stack.start, stack.start[1:])}
    x = {k: v[filled] for k, v in x.items()}
    cresp_x, per_x, truth_x, model_x = ({k: v[filled] for k, v in s.items()} for s in (cresp_x, per_x, truth_x, model_x))
    if not all(np.all(v > 0) for v in (*truth_x.values(), model_x["tune_v1"])):
        refuse("a period truth or the Tune v1 unfold is zero in a filled bin")

    # --- the blocks on the whole vector
    blocks, X_stat, seed_means = va.assemble(d_asm, x, flux_w)
    S = np.array([model_x[v] / model_x["tune_v1"] - 1.0 for v in VERTICES])
    gg = np.outer(g, g)
    blocks["C_model"] = S.T @ S * gg
    blocks["C_resp"] = sum(sa.mat_cov(np.array([cresp_x[f"{s}_m1"], cresp_x[f"{s}_p1"]])) for s in vc.bc.PRIMARY)
    e = vp.exposure_shares(pinned_bytes(i_per["exposure"], at_per, "the exposure readout"))
    C_rel, _ = au.p_block({P: per_x[P] / truth_x[P] for P in vp.PER}, e)
    blocks["C_PL5D"] = C_rel * gg
    infl = arrays_of(base / d["inflation"]["path"], d["inflation"]["sha256"], "the inflation block")
    if not {"C_e", "C_e_infl", "DeltaC_e", fv.REPORTED_F} <= set(infl):
        refuse("the inflation block lacks a matrix")
    W = overlap(stack, cells16, content)[filled]
    dC = np.asarray(infl["C_e_infl"], float) - np.asarray(infl["C_e"], float)
    blocks["inflation"] = W @ dC @ W.T
    total = sum(blocks.values())

    # --- the per-event route
    ev = central_sums({k: base / p for k, p in d["central"].items()}, c["side_meta"], phi)
    m224 = uc.grid("M224", {"pt": uc.PUBLISHED_PT, "pz": PZ.tolist()}, "integral").project(c["union_xsec"])
    cells = {k: lists["cells"][k][own[k]] for k in lists["cells"]}
    f = {k: g[at_of[k]] for k in cells}
    f.update(muon_views(ev["all"], cells))
    on_grid, prior = muon_views(ev["on_grid"], cells), muon_views(ev["prior"], cells)
    added = muon_views(ev["added"], cells)                      # summed, not subtracted: 1 - on_grid / all loses digits in a share this small
    prior.update({k: ev["hadron_prior"][k][cells[k]] for k in HADRON})
    if not all(np.all(v > 0) for v in prior.values()):
        refuse("the prior is zero in a filled bin")

    # --- controls
    tot16, s16 = total[:16, :16], slice(0, 16)
    ref = {k: asm[k] for k in asm_meta["blocks"]}
    ff16 = np.outer(asm["f"], asm["f"])
    ref.update(C_model=asm["C_model_abs"], C_resp=cresp_ref, C_PL5D=np.array(readout["C_PL5D"]["C_PL5D_rel"], float) * ff16,
               inflation=np.asarray(infl["DeltaC_e"], float))
    two = {k: scaled_max(blocks[k][s16, s16], v, tot16) for k, v in ref.items()} if set(ref) == set(blocks) else {"blocks": float("inf")}
    two["total"] = scaled_max(tot16, infl[fv.REPORTED_F], tot16)
    two["C_e of the inflation file"] = scaled_max(infl["C_e"], asm["C_e"], tot16)
    f16 = rel_max(g[s16], asm["f"])
    route = {k: g[at_of[k]] for k in MUON}
    big = route["M205"] > 1e-5 * route["TOT"][0]
    three = rel_max(on_grid["M205"][big], route["M205"][big])
    four = truth["completeness"]
    full = np.zeros(m224.size)
    full[cells["M205"]] = route["M205"]
    sums = muon_views(full, cells)
    five = {k: rel_max(sums[k], route[k]) for k in ("P-pT", "P-pz", "TOT")}
    outside = np.setdiff1d(np.arange(m224.size), declared["M205"]["reported"])
    corner = float(m224[outside].sum() / m224.sum())
    five_h = {k: float(abs(f[k].sum() / route["TOT"][0] - 1)) for k in HADRON}
    scale = {k: f[k] / route[k] for k in MUON}
    V = {}
    for k in cells:
        s = scale.get(k, np.ones(f[k].size))
        V[k] = total[at_of[k], at_of[k]] * np.outer(s, s)
    # with the missed events' own weights: in the muon bins, the 34 blocks of the weight-only variations come from the variations' own values with every
    # event, those without a true q3 or W included, instead of from the others' relative uncertainty
    spec, direct, assumed = d_asm["classes"]["universe"].get("own_weights"), {}, {}
    if spec:
        vectors, central_part, n_none = ow.muon_vectors(spec, at, have["universe"][0], "139", uc.grid("M224", {"pt": uc.PUBLISHED_PT, "pz": PZ.tolist()}, "integral"))
        eight = float(np.max(np.abs(central_part - ev["added"])) / ev["added"].max())
        bands = [b for b in blocks if ow.made_again(b)]
        for k in MUON:
            s, rest = scale[k], total[at_of[k], at_of[k]] - sum(blocks[b][at_of[k], at_of[k]] for b in bands)
            for b in bands:
                band = b.removeprefix("C_band_")
                rows = np.array([muon_views(vectors[f"S1_{band}_{i}"], cells)[k] for i in range(sa.EXPECT[band])])
                direct[k, b] = va.mirrored(np.atleast_2d(sa.mat_cov(rows, flux_w if band == sa.FLUX else None)))
            assumed[k], V[k] = V[k], rest * np.outer(s, s) + sum(direct[k, b] for b in bands)
    seven = {k: matrix_problem(v) for k, v in {**V, "DeltaC_e": dC}.items()}
    same_seed = bool(np.all(seed_means == seed_means[0]))      # the block of equal means is zero up to the mean's own rounding
    controls = {
        "1": {"what": "each member's union histogram re-sums to its fine one", "rtol": common.UNION_RTOL,
              "max_rel": {**{k: v["union_max_rel"] for k, v in worst.items()}, "cresp": cresp_used["union_max_rel"],
                          "periods": per_used["union_max_rel"], "models": model_used["union_max_rel"]}},
        "2": {"what": "the sixteen cells: f, every block and the total; the period truths re-sum", "f_max_rel": f16,
              "blocks_max_over_sigma": two, "truths_max_rel": truth["union_max_rel"], "tol": 1e-10},
        "3": {"what": "M205, per-event sums without the added events against g_B, bins above 1e-5 of the total",
              "max_rel": three, "bins": int(big.sum()), "tol": 1e-3},
        "4": four,
        "5": {"what": "the sums agree in g_B", "from_M205_max_rel": five, "outside_205_share": corner, "against_TOT": five_h},
        "7": {"what": "each V_B and DeltaC_e: finite, symmetric, no eigenvalue below -1e-12 of the largest",
              "problems": {k: v for k, v in seven.items() if v}},
        "seed": {"what": "the seed block is zero: every seed's mean is the same, bit for bit", "same": same_seed}}
    ok = {"1": within(1e-12, *controls["1"]["max_rel"].values()),
          "2": within(1e-10, f16, *two.values()) and within(1e-12, truth["union_max_rel"]),
          "3": three <= 1e-3 and bool(big.any()), "4": not four["failed"],
          "5": within(1e-12, *five.values()) and within(1e-9, abs(corner), *five_h.values()),
          "7": not controls["7"]["problems"], "seed": same_seed}
    if spec:
        controls["8"] = {"what": "the runs' sums of the events without a true q3 or W, with version 2's central weights, are the central's own; their number too",
                         "max_over_largest": eight, "events": [n_none, ev["added_events"]], "tol": 1e-9}
        ok["8"] = within(1e-9, eight) and n_none == ev["added_events"]
    for k, v in ok.items():
        controls[k]["pass"] = bool(v)

    # --- the result
    arrays, views = {"C16_total": tot16, "f16": g[s16]}, {}
    labels = {b.name: np.array(b.labels)[own[b.name]].tolist() for b in ten}
    groups: dict[str, list] = {}
    for k in blocks:
        groups.setdefault(group_of(k), []).append(k)
    for k in cells:
        s, a = scale.get(k, np.ones(f[k].size)), at_of[k]
        sig = np.sqrt(np.diag(V[k]))
        var = {b: np.diag(direct[k, b]) if (k, b) in direct else s ** 2 * np.diag(m)[a] for b, m in blocks.items()} if spec else None
        arrays.update({f"{k}/f": f[k], f"{k}/V": V[k], f"{k}/cells": cells[k], f"{k}/g": g[a]})
        views[k] = {"cells": cells[k].tolist(), "labels": labels[k], "f_B": f[k].tolist(), "sigma": sig.tolist(),
                    "sigma_by_block": {n: (s * np.sqrt(sum(np.diag(blocks[b])[a] for b in names))).tolist() for n, names in groups.items()},
                    "sigma_of_each_block": {b: (s * np.sqrt(np.diag(m)[a])).tolist() for b, m in blocks.items()},
                    "correlation": (V[k] / np.outer(sig, sig)).tolist(), "empty_bins": lists["empty"][k],
                    "blank_bins_g_zero": lists["cells"][k][~own[k]].tolist()}
        if spec:
            views[k].update(sigma_by_block={n: np.sqrt(sum(var[b] for b in names)).tolist() for n, names in groups.items()},
                            sigma_of_each_block={b: np.sqrt(v).tolist() for b, v in var.items()})
        if k in MUON:
            views[k].update(g_B=g[a].tolist(), added_share=(added[k] / f[k]).tolist())
        if k in prior:
            views[k].update(prior_tune_v1=prior[k].tolist(), ratio_to_prior=(f[k] / prior[k]).tolist(),
                            ratio_to_prior_sigma=(sig / prior[k]).tolist())
            arrays[f"{k}/prior"] = prior[k]
        if k in HADRON:
            views[k]["neighbours"] = neighbours(cells[k], tuple(len(e) - 1 for e in declared[k]["edges"].values()), V[k])
    a205 = at_of["M205"]
    arrays["M205/V_stat"] = blocks["C_stat"][a205, a205] * np.outer(scale["M205"], scale["M205"])
    arrays["M205/X_stat"] = X_stat[:, a205] * scale["M205"]
    left = float(ev["added"].sum() / ev["all"].sum())
    doc = {"schema": "v2-projection/1", "status": STATUS, "definition": "139", "n_stat": d_asm["n_stat"], "unit": "cm^2 per nucleon, integrated over each bin",
           "views": views, "added_events": ev["added_events"], "left_out_share_other_binnings": left,
           "notes": {"added": "the events with no true q3 or W are given the fractional uncertainty of the others in their bin: an assumption",
                     "ratio_to_prior": "ours over Tune v1, with our uncertainty alone; no chi2 and no significance",
                     "C_model": f"positive control: {verdict}", "coverage": "DECLARATION V2-PROJ rev 2: coverage has not been tested at these binnings",
                     "inflation": "the content of the four unreported boxes gets none"},
           "members": {"cresp": cresp_used["members"], "periods": per_used["members"], "models": model_used["members"]}}
    if spec:
        doc["notes"]["added"] = ("in the 34 blocks of the weight-only variations, the events with no true q3 or W carry their own values; in every other block they are "
                                 "given the fractional uncertainty of the others in their bin: an assumption")
        doc["muon_blocks"] = {f"{k}/{b}": C for (k, b), C in direct.items()} | {f"assumed/{k}/V": C for k, C in assumed.items()}
    return controls, arrays, doc


def committed(path: Path) -> bytes:
    """The file's bytes, refused unless HEAD of its checkout holds the same ones."""
    path = Path(path).resolve()
    try:
        head = subprocess.run(["git", "-C", str(path.parent), "show", f"HEAD:./{path.name}"], capture_output=True, check=True).stdout
        raw = path.read_bytes()
    except (OSError, subprocess.CalledProcessError):
        refuse(f"{path.name} is not committed")
    if head != raw:
        refuse(f"{path.name} differs from the committed one")
    return raw


def committed_pin(pin: dict, base: Path, what: str) -> bytes:
    """The bytes of a pinned file that is also committed."""
    raw = pinned_bytes(pin, base, what)
    if committed(base / pin["path"]) != raw:
        refuse(f"{what} changed while it was read")
    return raw


def check_go(pin: dict, base: Path) -> None:
    """The director's line, in a committed file at its pinned sha256."""
    raw = committed_pin(pin, base, "the first-number GO")
    if GO_LINE not in [ln.strip() for ln in raw.decode("utf-8", "replace").splitlines()]:
        refuse(f'the GO file has no line "{GO_LINE}"')


def measure(inputs: Path, expect_sha256: str, out: Path) -> tuple[int, dict]:
    inputs = Path(inputs).resolve()
    if os.path.lexists(out):
        refuse(f"{out} exists")
    d = strict_json(committed_pin({"path": str(inputs), "sha256": expect_sha256}, Path("/"), "the inputs file"), "the inputs file")
    exact_keys(d, KEYS, "the inputs file")
    if (d["schema"], d["definition"]) != ("v2-projection-inputs/1", "139"):
        refuse(f"inputs: schema {d['schema']!r}, definition {d['definition']!r}")
    base = inputs.parent
    exact_keys(d["central"], ("weights", "table"), "inputs: central")
    check_go(d["first_number_go"], base)
    if d["completeness_ruling"]["sha256"] != RULING:
        refuse("the completeness ruling is not the director's")
    pinned_bytes(d["completeness_ruling"], base, "the completeness ruling")
    check_replay(strict_json(pinned_bytes(d["replay"], base, "the replay"), "the replay"))
    controls, arrays, doc = build(d, base)
    failed = [k for k, v in controls.items() if not v["pass"]]
    head = {"inputs_file_sha256": expect_sha256, "code_sha256": code_digests()}
    out_controls = {"schema": "v2-projection-controls/1", "status": STATUS, **head, "controls": finite(controls), "failed": failed,
                    "pass": not failed, "replay_sha256": d["replay"]["sha256"], "outputs_sha256": {}}
    files = {}
    if not failed:
        def packed(a: dict) -> bytes:
            buf = io.BytesIO()
            np.savez_compressed(buf, **a)
            return buf.getvalue()
        single = doc.pop("muon_blocks", None)
        files = {"projection.npz": packed(arrays), "projection.json": dump({**doc, **head}), **({"muon_blocks.npz": packed(single)} if single else {})}
        out_controls["outputs_sha256"] = {k: sha(v) for k, v in files.items()}
    done = write_dir(out, {**files, "controls.json": dump(out_controls)})
    return (3 if failed else 0), {"failed": failed, "wrote": done}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    p = sub.add_parser("replay", allow_abbrev=False)
    p.add_argument("--files", type=Path, required=True)
    q = sub.add_parser("empty", allow_abbrev=False)
    q.add_argument("--table", type=Path, required=True)
    q.add_argument("--declaration", type=Path, required=True)
    m = sub.add_parser("measure", allow_abbrev=False)
    m.add_argument("--inputs", type=Path, required=True)
    m.add_argument("--expect-inputs-sha256", required=True)
    for s in (p, q, m):
        s.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.step == "replay":
        r = replay(a.files, a.out)
        print(json.dumps({k: r[k] for k in ("pass", "bins", "values_max_rel", "dropped_share_max_abs")}))
        return 0 if r["pass"] else 3
    if a.step == "empty":
        print(json.dumps({"empty_bins": empty(a.table, a.declaration, a.out)}))
        return 0
    rc, said = measure(a.inputs, a.expect_inputs_sha256, a.out)
    print(json.dumps(said))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
