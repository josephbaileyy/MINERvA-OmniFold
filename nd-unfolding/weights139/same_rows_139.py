#!/usr/bin/env python3
"""Are version 2's sixteen-cell weights on the same rows, in the same order, as the released two-dimensional weights?

    python3 -B nd-unfolding/weights139/same_rows_139.py --v1 weights.npz --v2 of_inputs_5d_v2.table.npz --out NEW.json

App. D says so of version 1's sixteen-cell weights. Two steps, each row by row:
1. measured on 2026-11-27 and committed (same_events.out, read here at its pinned sha256): the two-dimensional weights and version 1's sixteen-cell weights have
   the same number of rows, and in every row the same true pT and p_parallel in single precision;
2. measured here: the same comparison between version 1's sixteen-cell weights and the table that version 2's weights go with (C-ROW ties each column of weights
   to this table's sha256).
If both hold, the true pT and p_parallel of the two-dimensional weights equal version 2's in every row. The two-dimensional weights themselves aren't read.
``distinct_pairs`` says how much the comparison can see: the number of different (pT, p_parallel) pairs, and how many neighboring rows have the same pair.

MEASURES: equality of true pT and p_parallel by position. CANNOT AUTHORIZE: a statement that two rows are the same physical event (no file has event numbers),
or the release of any weights, which is Joseph's decision.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
ROWS = 32849103
RECORD = "docs/orchestration/state/release-zenodo-20261127/same-events/same_events.out"
RECORD_SHA = "837e459d2e0ed49e931cb75127eee3c95007d24505b3bfbf3a002c2325453be2"
V1_SHA = "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6"      # version 1's sixteen-cell weights
V2_SHA = "a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e"      # the table of version 2's weights
EVENTS_SHA = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"  # the 139.57 MeV event file
COLUMNS = ("truth_pt", "truth_pz")


class Stop(SystemExit):
    pass


def digest(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def first_step(path: Path) -> dict:
    """The committed comparison of the two-dimensional weights with version 1's. It must name V1_SHA."""
    if digest(path) != RECORD_SHA:
        raise Stop(f"STOP {path.name}: another sha256")
    lines = path.read_text().splitlines()
    r = json.loads(next(x for x in lines if x.startswith("JSON "))[5:])
    if r["verdict"] != "SAME-ROWS-SAME-ORDER" or r["T4"]["all_rows_exact_float32"] is not True or r["files"]["evw5d_weights"]["sha256"] != V1_SHA \
            or any(r["T4"][c]["exact_equal_float32"] != ROWS or r["T4"][c]["rows"] != ROWS for c in COLUMNS):
        raise Stop("STOP the committed comparison isn't exact on every row of version 1's weights")
    return {"record": RECORD, "sha256": RECORD_SHA, "two_dimensional_weights_sha256": r["files"]["evw2d_weights"]["sha256"], "rows": ROWS, "rows_equal": ROWS}


def columns(path: Path, want: str) -> tuple[dict, dict]:
    if digest(path) != want:
        raise Stop(f"STOP {path.name}: another sha256")
    with np.load(path, allow_pickle=False) as z:
        out = {c: z[c] for c in COLUMNS}
        meta = json.loads(str(z["meta"])) if "meta" in z.files else {}
    for c, a in out.items():
        if a.dtype != np.float32 or a.ndim != 1 or not np.isfinite(a).all():
            raise Stop(f"STOP {path.name}: {c} is not one finite single-precision column")
    return out, meta


def compare(v1: dict, v2: dict) -> dict:
    n = [len(x[c]) for x in (v1, v2) for c in COLUMNS]
    if n != [ROWS] * 4:
        raise Stop(f"STOP {n} rows, not {ROWS}")
    pair = np.stack([v2[c] for c in COLUMNS], axis=1).copy().view(np.uint64).ravel()
    return {"rows": ROWS, "rows_equal": {c: int((v1[c] == v2[c]).sum()) for c in COLUMNS},
            "rows_equal_in_both": int(((v1[COLUMNS[0]] == v2[COLUMNS[0]]) & (v1[COLUMNS[1]] == v2[COLUMNS[1]])).sum()),
            "distinct_pairs": int(np.unique(pair).size), "neighboring_rows_with_the_same_pair": int((pair[1:] == pair[:-1]).sum())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    for name in ("v1", "v2", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise Stop(f"STOP refusing to overwrite {a.out}")
    first = first_step(REPO / RECORD)
    (v1, _), (v2, meta) = columns(a.v1, V1_SHA), columns(a.v2, V2_SHA)
    if meta.get("input_npz_sha256") != EVENTS_SHA or meta.get("definition") != "139":
        raise Stop("STOP the table isn't the 139.57 MeV event file's")
    second = compare(v1, v2)
    same = second["rows_equal_in_both"] == ROWS
    res = {"schema": "same-rows-139/1", "status": "PRELIMINARY", "verdict": "SAME-ROWS-SAME-ORDER" if same else "NOT-EXACT",
           "step_1_two_dimensional_to_version_1": first, "step_2_version_1_to_version_2": {"version_1_weights_sha256": V1_SHA, "version_2_table_sha256": V2_SHA} | second,
           "columns": list(COLUMNS), "precision": "float32", "code_sha256": digest(Path(__file__).resolve())}
    with open(a.out, "x") as fh:
        fh.write(json.dumps(res, indent=1) + "\n")
    print(f"{res['verdict']}: {second}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
