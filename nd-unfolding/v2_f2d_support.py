#!/usr/bin/env python3
"""V2-F2D's support step (DECLARATION.md rev 16, sections 2.3 and 4.6 step 1; section 6's order, step 2; section 7.2's
"separate support script"): the tested bins of every binning, from the 5D simulation file alone.

It reads ``of_inputs_5d.npz`` (pinned by sha256 and size) and the committed ``stage1_inspect.json`` (pinned by
sha256, and parsed from the bytes that were hashed), and nothing else: no pseudo-experiment file, no product, no data.
In order:

1. the npz's and stage1_inspect.json's sha256s against their pins (and the npz's byte count);
2. control 2's maps, before anything is reproduced: the 16-cell fine map's digest against ``s1_assemble``'s pin, and
   every binning a partition of its grid's Omega (``v2_f2d_grade.maps_check``);
3. the indexer control: ``v2_f2d_grade.grid_index`` with the fine edges equals ``s5p_stage1_inspect.fine_index`` row by
   row, on every row of ``MCreco`` and ``MCgen``;
4. control 3, the reproduction: the unmasked 32-box H2 map reproduces ``stage1_inspect.json``'s ``mc.H2``
   ``expected_reco_signal`` and ``truth_selected`` to a relative 1e-12, every box finite;
5. per binning, the two sums per bin and the support rule (both at least 1000), the tested bins and K_B;
6. the family ledger from K_B, n and N alone (``v2_f2d_grade.family_list``), with its counts and union bounds;
7. the stream roots of section 4.3, recorded by key and indices with a digest of each root's state (the
   ``ll5d.NULL_SEED`` values are not written out: they are LL5D toy-range tokens, which the seeds census refuses in
   docs).

A failure at any step writes nothing and exits 2. On success it writes one JSON receipt (refusing an existing path)
and prints its sha256. The receipt is committed before any pseudo-experiment array is decoded (section 7.3, step 1).

    python3 v2_f2d_support.py --npz of_inputs_5d.npz --out support-receipt.json

MEASURES: simulation support sums and the ledger they fix. CANNOT AUTHORIZE: a grade, or any change to the binnings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import ll5d  # noqa: E402
import s1_assemble as sa  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402
import v2_f2d_grade as g  # noqa: E402

SCHEMA = "v2-f2d-support/1"
NPZ_SHA256 = sa.INPUT_NPZ_SHA256                      # V2-F2D section 2.3; s1_assemble.py:47
NPZ_BYTES = 1_548_438_020                             # V2-F2D section 2.3
STAGE1_JSON = _ND.parent / "docs" / "orchestration" / "state" / "s5p" / "stage1" / "stage1_inspect.json"
STAGE1_SHA256 = "def4c67cfb59f5ae917f86d2745416b172be6aca3764eba11f3d116db4621d9d"   # the committed file's
ROW_KEYS = ("MCreco", "MCgen", "w_reco", "w_truth", "pass_reco", "pass_truth")
N_BY_BRANCH = {"50": 50, "N": 2000}                   # section 4.3's two branches
CHUNK = 1 << 24
# The LL5D seeds census (tests/test_ll5d.py, SEED_PATTERN; a test holds the two equal): an integer token in this form,
# in a tracked .json, is a collision unless it is a float literal. The receipt is refused before it is written if it
# holds one, so committing it can never fail the census.
SEED_PATTERN = r"(?<![0-9A-Za-z.,])(47[5-7][0-9]{4}|4,7[5-7][0-9],[0-9]{3}|4_7[5-7][0-9]_[0-9]{3})(?![0-9A-Za-z]|,[0-9])"


def sha256_file(path: Path) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def load_rows(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as z:
        missing = [k for k in ROW_KEYS if k not in z.files]
        if missing:
            raise g.Refusal(f"the npz lacks {missing}")
        rows = {k: np.asarray(z[k]) for k in ROW_KEYS}
    n = rows["MCreco"].shape[0]
    if rows["MCreco"].shape != (n, len(g.AXES)) or rows["MCgen"].shape != (n, len(g.AXES)):
        raise g.Refusal(f"MCreco/MCgen are not (n, {len(g.AXES)})")
    if any(rows[k].shape != (n,) for k in ROW_KEYS[2:]):
        raise g.Refusal("a weight or pass array is not one entry per row")
    return rows


def indexer_control(rows: dict) -> dict:
    """Section 2.3: the edge-parameter indexer with the fine edges equals fine_index on every row."""
    out = {}
    for key in ("MCreco", "MCgen"):
        c = np.asarray(rows[key]).astype(float)
        a, b = g.grid_index(c, g.FINE), s1.fine_index(c)
        if a.shape != b.shape or not np.array_equal(a, b):
            raise g.Refusal(f"indexer control: grid_index != fine_index on {int(np.sum(a != b))} rows of {key}")
        out[key] = {"rows": int(c.shape[0]), "equal": True}
    return out


def binning_support(rows: dict, bs: dict) -> dict:
    out = {}
    for name in g.BINNINGS:
        reco, truth = g.support_sums(rows, bs[name])
        kept = g.support(reco, truth)
        if not (np.all(np.isfinite(reco)) and np.all(np.isfinite(truth))):
            raise g.Refusal(f"{name}: a support sum is not finite")
        out[name] = {"grid": bs[name].grid, "n_bins": int(bs[name].n_bins), "K": int(kept.sum()),
                     "tested": [int(i) for i in np.flatnonzero(kept)],
                     "excluded": [{"bin": int(i), "reco": float(reco[i]), "truth": float(truth[i])}
                                  for i in np.flatnonzero(~kept)],
                     "reco": [float(x) for x in reco], "truth": [float(x) for x in truth]}
    return out


def ledger(K: dict) -> dict:
    """Section 4.6 step 1: the families from K, n and N alone, their counts, and the union bounds (capped at 1)."""
    fams = g.family_list(K, N_BY_BRANCH)
    alpha = g.level(len(g.BINNINGS))
    rows = [{"binning": f.binning, "kind": f.kind, "set": f.set, "branch": f.branch, "primary": f.primary}
            for f in fams]

    def count(primary_only: bool, with_n: bool) -> int:
        return sum(1 for f in fams if (f.primary or not primary_only) and (with_n or f.branch != "N"))

    bounds = {}
    for label, prim, wn in (("primary, branch 50", True, False), ("primary, with branch N", True, True),
                            ("both readings, branch 50", False, False), ("both readings, with branch N", False, True)):
        n = count(prim, wn)
        bounds[label] = {"families": n, "union_bound": min(1.0, n * alpha)}
    return {"alpha_per_family": alpha, "n_binnings": len(g.BINNINGS), "N_by_branch": N_BY_BRANCH,
            "families": rows, "counts_and_bounds": bounds}


def stream_roots() -> list[dict]:
    """Section 4.3's roots, by key and indices. Each root's state digest pins it without printing the entropy."""
    out = []
    for key in sorted(ll5d.NULL_SEED):
        for i, _ in enumerate(g.BINNINGS):
            for j in (0, 1):
                root = g.stream_root(ll5d.NULL_SEED[key], i, j)
                state = root.generate_state(8, np.uint32).tobytes()
                out.append({"key": key, "binning_index": i, "branch_index": j,
                            "entropy": "[ll5d.NULL_SEED[key], binning_index, branch_index]",
                            "state_sha256": hashlib.sha256(state).hexdigest()})
    return out


def code_digests() -> dict:
    return {Path(m.__file__).name: sha256_file(Path(m.__file__))[0]
            for m in (sys.modules[__name__], g, s1, sa, ll5d)}


def seed_tokens(text: str) -> list[str]:
    """The census's integer hits: SEED_PATTERN matches not followed by a decimal point and digit."""
    return [m.group(1) for m in re.finditer(SEED_PATTERN + r"(\.[0-9])?", text) if m.group(2) is None]


def run(npz: Path, out: Path, stage1_json: Path = STAGE1_JSON, npz_sha256: str = NPZ_SHA256,
        npz_bytes: int = NPZ_BYTES, stage1_sha256: str = STAGE1_SHA256) -> dict:
    if out.exists():
        raise g.Refusal(f"refusing to overwrite {out}")
    t0 = time.time()
    sha, size = sha256_file(npz)
    if sha != npz_sha256 or size != npz_bytes:
        raise g.Refusal(f"the npz is {sha} with {size} B, not the pinned {npz_sha256} with {npz_bytes} B")
    ref_raw = stage1_json.read_bytes()
    ref_sha = hashlib.sha256(ref_raw).hexdigest()
    if ref_sha != stage1_sha256:
        raise g.Refusal(f"stage1_inspect.json is {ref_sha}, not the pinned {stage1_sha256}")
    ref = json.loads(ref_raw)
    if ref.get("inputs", {}).get("npz_sha256") != npz_sha256:
        raise g.Refusal("stage1_inspect.json was not made from the pinned npz")
    fm = sa.fine_map(g.H2_DEFINITION)
    bs = g.binnings(fm)
    maps = g.maps_check(fm, bs, sa.FINE_MAP_SHA256)
    rows = load_rows(npz)
    idx = indexer_control(rows)
    worst = g.support_reproduction(rows, ref["mc"]["H2"])
    sup = binning_support(rows, bs)
    K = {name: sup[name]["K"] for name in g.BINNINGS}
    receipt = {"schema": SCHEMA,
               "inputs": {"npz": str(npz), "npz_sha256": sha, "npz_bytes": size,
                          "stage1_inspect_json": str(stage1_json.relative_to(_ND.parent))
                          if stage1_json.is_relative_to(_ND.parent) else str(stage1_json),
                          "stage1_inspect_sha256": ref_sha},
               "code_sha256": code_digests(),
               "controls": {"maps": maps, "indexer": idx,
                            "reproduction": {"worst_relative": worst, "tolerance": 1e-12}},
               "support_min": g.SUPPORT_MIN, "K": K, "binnings": sup, "ledger": ledger(K),
               "stream_roots": stream_roots(), "seconds": round(time.time() - t0, 1)}
    text = json.dumps(receipt, indent=1, sort_keys=False) + "\n"
    ints = seed_tokens(text)
    if ints:
        raise g.Refusal(f"the receipt holds {len(ints)} integer token(s) in the LL5D seed range, e.g. {ints[:2]}")
    tmp = out.with_name(out.name + ".partial")
    tmp.write_text(text)
    os.replace(tmp, out)
    return receipt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        run(a.npz, a.out)
    except g.Refusal as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 2
    print(f"{a.out} sha256 {sha256_file(a.out)[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
