#!/usr/bin/env python3
"""Version 2's new covariance WITHOUT the added fluctuation term (the scaling), the second calculation: the full sum in the sixteen cells, and
every other binning. The other program's second set is held against it once.

    python3 v2_newcov_check_plain.py make    --inputs I.json --expect-inputs-sha256 SHA --places P.json --expect-places-sha256 SHA \
        --new RUNS.json --expect-new-sha256 SHA --first DIR --expect-first-sha256 SHA --out NEW_DIR
    python3 v2_newcov_check_plain.py compare --mine DIR --expect-mine-sha256 SHA --theirs FILE.npz --expect-theirs-sha256 SHA --out NEW.json

``make`` reads and checks the members as v2_newcov_check_read.py does. DIR is what that program's ``make`` wrote (the set with the scaling):
all that the scaling doesn't touch must have the same bits here, and with the scaling taken away no uncertainty may grow. ``compare`` uses the
limits of RULES.md section 4, with the total covariance of this set. FILE.npz has the keys of the projection's file. Both print names, counts,
sums, and pass or fail, never a value. ``compare`` exits 3 if an array is over its limit.

Written by limitation-resolver from RULES.md and ADDITION-2-main-uncertainty.md, not from ens-build's programs.
MEASURES: arithmetic on named files. CANNOT AUTHORIZE: opening a value, a covariance, a release.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_newcov_check_read as Q  # noqa: E402

N, P, V, R, need = Q.N, Q.P, Q.V, Q.R, Q.need
SCHEMA = "v2-newcov-plain/1"
KEYS = tuple(R.OUT_NAME.get(n, n) for n in V.BINNINGS)


def second_set(z, new: dict, cells: dict) -> tuple[dict, dict]:
    """(sixteen cells, the other binnings) without the scaling. ``cells`` are the first set's own, version 2's bits in what is taken over."""
    total = N.mirror(cells["C_e"] + cells["C_model_abs"] + cells["C_resp"] + cells["C_PL5D"])
    return {"f": cells["f"], "C_e": cells["C_e"], "C_plain": total}, N.projections(z, new, cells["C_e"], cells["C_e"])


def beside_first(cells: dict, bins: dict, cells1: dict, bins1: dict) -> int:
    """The number of arrays that have the first set's bits. All that the scaling doesn't touch must; the rest may not grow."""
    need(set(bins) == set(bins1), "the two sets have other arrays")
    touched = {f"{k}/{x}" for k in KEYS for x in ("V", "sigma/inflation")}
    need(touched <= set(bins), f"no such array: {sorted(touched - set(bins))[:3]}")
    same = [("cells/f", cells["f"], cells1["f"]), ("cells/C_e", cells["C_e"], cells1["C_e"]), *((k, bins[k], bins1[k]) for k in sorted(set(bins) - touched))]
    for k, a, b in same:
        need(Q.bits(a, b) == 0, f"{k}: not the first set's, although the scaling doesn't touch it")
    for k, a, b in [("cells", cells["C_plain"], cells1["C_rep"]), *((k, bins[f"{k}/V"], bins1[f"{k}/V"]) for k in KEYS)]:
        need(np.all(np.diag(a) <= np.diag(b) * (1 + N.LIMIT_MATRIX)) and np.trace(a) < np.trace(b), f"{k}: an uncertainty grows without the scaling, or none shrinks")
    for k in KEYS:
        need(not bins[f"{k}/sigma/inflation"].any(), f"{k}: a scaling is left")
    return len(same)


def differences(cells: dict, bins: dict, t: dict) -> dict[str, float]:
    """Each array -> its worst difference over its limit (above 1: over; infinite: other bits or another shape)."""
    want = {"C16_total", "f16", *(f"{k}/{x}" for k in KEYS for x in ("cells", "f", "g", "V"))}
    need(want <= set(t), f"missing there: {sorted(want - set(t))[:4]}")
    out = {"cells/f": Q.bits(cells["f"], t["f16"]), "cells/C": N.over_matrix(cells["C_plain"], t["C16_total"], cells["C_plain"])}
    for k in KEYS:
        if not np.array_equal(bins[f"{k}/cells"], t[f"{k}/cells"]):
            out[f"{k}/cells"] = float("inf")
            continue
        out |= {f"{k}/cells": 0.0, **{f"{k}/{x}": N.over_value(bins[f"{k}/{x}"], t[f"{k}/{x}"]) for x in ("f", "g")}}
        out[f"{k}/V"] = N.over_matrix(bins[f"{k}/V"], t[f"{k}/V"], bins[f"{k}/V"])
    return out


def write(path: Path, doc: dict) -> str:
    with open(path, "x") as fh:
        fh.write(json.dumps(doc, indent=1, allow_nan=False) + "\n")
    return P.digest(path.read_bytes())


def own(files, folder: Path, sha: str, schema: str, names: tuple) -> list[dict]:
    m = P.parse(files.raw(folder / "check.json", sha), "check.json")
    need(m.get("schema") == schema and m.get("rules_sha256") == N.RULES_SHA256, f"not a {schema} output under these rules")
    return [files.npz(folder / k, m["outputs_sha256"][k]) for k in names]


def make(a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    cells1, bins1 = own(Q.Files(), a.first, a.expect_first_sha256, "v2-newcov-check/1", ("cells16.npz", "bins.npz"))
    z, new, counts, files, d = Q.load(a)
    first = N.taken_over(N.sixteen(z, new), Q.version2(files, a.inputs.resolve().parent, d))
    cells, bins = second_set(z, new, first)
    counts["arrays with the first set's bits"] = beside_first(cells, bins, cells1, bins1)
    os.mkdir(a.out, 0o700)
    np.savez(a.out / "cells16.npz", **cells)
    np.savez(a.out / "bins.npz", **bins)
    sums = {k: P.digest((a.out / k).read_bytes()) for k in ("cells16.npz", "bins.npz")}
    code = {Path(m).name: P.digest(Path(m).read_bytes()) for m in (__file__, Q.__file__, N.__file__, P.__file__, V.__file__, R.__file__)}
    s = write(a.out / "check.json", {"schema": SCHEMA, "status": "PRELIMINARY, CLOSED", "rules_sha256": N.RULES_SHA256, "inputs_file_sha256": a.expect_inputs_sha256,
                                     "new_list_sha256": a.expect_new_sha256, "first_set_sha256": a.expect_first_sha256, "counts": counts, "outputs_sha256": sums, "code_sha256": code})
    print("arrays with the first set's bits:", counts["arrays with the first set's bits"])
    print("written:", *(f"{k} {v}" for k, v in sums.items()))
    print("check.json", s)
    return 0


def compare(a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    files = Q.Files()
    cells, bins = own(files, a.mine, a.expect_mine_sha256, SCHEMA, ("cells16.npz", "bins.npz"))
    worst = differences(cells, bins, files.npz(a.theirs, a.expect_theirs_sha256))
    over = {k: v if np.isfinite(v) else "infinite" for k, v in worst.items() if not v <= 1}
    write(a.out, {"schema": "v2-newcov-plain-comparison/1", "rules_sha256": N.RULES_SHA256, "mine_sha256": a.expect_mine_sha256, "theirs_sha256": a.expect_theirs_sha256,
                  "compared": len(worst), "largest_over_limit": max((v for v in worst.values() if np.isfinite(v)), default=0.0), "over_a_limit": over, "agree": not over})
    print(f"without the scaling: {len(worst)} arrays compared, {len(over)} over a limit: {'pass' if not over else 'FAIL'}")
    for k in list(over)[:20]:
        print("over:", k)
    return 3 if over else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    for step, names in (("make", ("inputs", "places", "new", "first")), ("compare", ("mine", "theirs"))):
        s = sub.add_parser(step, allow_abbrev=False)
        for n in names:
            s.add_argument(f"--{n}", type=Path, required=True)
            s.add_argument(f"--expect-{n}-sha256", required=True)
        s.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    os.umask(0o077)
    try:
        return make(a) if a.step == "make" else compare(a)
    except Q.Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
