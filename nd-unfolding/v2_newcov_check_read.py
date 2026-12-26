#!/usr/bin/env python3
"""Version 2's new covariance, the second calculation on the real files: reads the members, calls v2_newcov_check, compares.

    python3 v2_newcov_check_read.py members --inputs I.json --expect-inputs-sha256 SHA --places P.json --expect-places-sha256 SHA \
        --new LIST.tsv --expect-new-sha256 SHA --root DIR
    python3 v2_newcov_check_read.py make    (the same) --out NEW_DIR
    python3 v2_newcov_check_read.py compare --mine DIR --expect-mine-sha256 SHA --theirs T.json --expect-theirs-sha256 SHA --out NEW.json

``members`` reads version 2's members and the 180 new runs and checks them: the 13 known answers against version 2's own files, and the
167. ``make`` then writes this program's matrices into a new folder of mode 700. ``compare`` holds them against the other program's files
at the limits of RULES.md section 4 and exits 3 if one is over. All print names, counts, sums, and pass or fail, never a value.

I.json is the inputs file of version 2's accepted projection run. P.json maps a sha256 to the place where that file lies now, for files
whose old path is gone or closed; the bytes are still held to the sum. T.json names the other program's files:
{"cells16": {"path", "sha256"}, "matrices16": ..., "bins": ..., "v2_cells16": ...}.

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
import v2_newcov_check as N  # noqa: E402
import v2_projection_check_read as P  # noqa: E402

V, R, need, Stop = N.V, N.R, N.need, N.V.Stop
OWN, KNOWN = "own-weights", "known-answer"
SHAPES = ("tune_v1", *V.VERTICES)
LOST = 2801
RULE_KEYS = {"cells16", "matrices16", "bins", "v2_cells16"}


class Files(P.Files):
    """Pinned files; one whose sum is in ``places`` is read from there."""

    def __init__(self, places=None):
        super().__init__()
        self.places = dict(places or {})

    def raw(self, path, sha):
        return super().raw(self.places.get(sha, path), sha)


def wanted() -> dict[str, tuple[str, str, int | None]]:
    """run name -> (class, what, index): 167 with their own weights, 13 whose answer is known."""
    out = {f"{b}_{i}": (OWN, b, i) for b, n in N.AGAIN.items() for i in range(n)}
    out |= {f"{b}_{i}": (KNOWN, b, i) for b in R.DETECTOR for i in (0, 1)}
    out |= {"Flux_0_old": (KNOWN, "Flux", 0)}
    out |= {k: (KNOWN, k, None) for k in SHAPES}
    need(len(out) == 180, f"{len(out)} runs are expected, not 180")
    return out


def rows(raw: bytes) -> dict[str, dict]:
    """The list of the new runs. THE ONLY PLACE that knows its columns."""
    line = raw.decode().split("\n")
    need(line[-1] == "" and len(line) == 182, f"the list has {len(line) - 2} rows, not 180")
    head = line[0].split("\t")
    need({"run", "class", *(f"{k}{s}" for k in ("product", "side", "added") for s in ("", "_sha256"))} <= set(head), f"the list's columns are {head}")
    out = {}
    for ln in line[1:-1]:
        cell = ln.split("\t")
        need(len(cell) == len(head) and all(cell), "a malformed row")
        r = dict(zip(head, cell))
        need(r["run"] not in out, f"{r['run']} is listed twice")
        need(not any(Path(r[k]).is_absolute() or ".." in Path(r[k]).parts for k in ("product", "side", "added")), f"{r['run']}: a path leaves the root")
        out[r["run"]] = r
    want = wanted()
    need(set(out) == set(want), f"the list isn't the 180 runs: {sorted(set(out) ^ set(want))[:4]}")
    for k, r in out.items():
        need(r["class"] == want[k][0], f"{k} is in class {r['class']}")
    shas = [r[f"{k}_sha256"] for r in out.values() for k in ("product", "side", "added") if r["class"] == OWN]
    need(len(set(shas)) == len(shas), "two of the 167 share a file")
    return out


def added(d: dict, run: str, flux, n_nucleons: float, data_pot: float, own_flux: bool) -> np.ndarray:
    """One run's bin integrals for the events without a true q3 or W."""
    need(np.array_equal(d["edges_pt"], V.UNION[0]) and np.array_equal(d["edges_pz"], V.UNION[1]) and np.array_equal(d["flux_edges_pt"], V.FINE[0]),
         f"{run}: the sums are on other edges")
    need(float(d["n_nucleons"]) == n_nucleons and float(d["data_pot"]) == data_pot, f"{run}: other nucleons or exposure")
    need(np.array_equal(np.asarray(d["flux"], float), flux) != own_flux, f"{run}: its flux is {'the central one' if own_flux else 'not the central one'}")
    n = np.asarray(d["events"])
    need(n.shape == V.SHAPE[:2] and np.issubdtype(n.dtype, np.integer) and (n >= 0).all() and n.sum() <= LOST and int(d["without"]) == LOST,
         f"{run}: the events aren't the {LOST}")
    need(not np.asarray(d["sum"])[n == 0].any(), f"{run}: a sum without events")
    return N.added_integrals(d["sum"], d["flux"], n_nucleons, data_pot)


def new_members(files: Files, raw: bytes, root: Path, z: dict) -> tuple[dict, dict]:
    """The arrays that v2_newcov_check wants, and what was checked. Any of the 13 known answers that differs is a STOP."""
    listed, want = rows(raw), wanted()
    flux, nn, pot = np.asarray(z["flux"], float), float(z["n_nucleons"]), float(z["data_pot"])
    new = {f"universe/{b}": np.zeros((n, *V.SHAPE)) for b, n in N.AGAIN.items()} | {f"added/{b}": np.zeros((n, *V.SHAPE[:2])) for b, n in N.AGAIN.items()}
    xyz = z["event_xyz"]
    lost = ~V.has_hadronic(xyz)
    cell = V.s5e_trace.flat_index(xyz[:, :2].astype(float), V.UNION[:2])
    ok = lost & (cell >= 0)
    c = np.asarray(z["event_w"], float) * V.event_factor(xyz[:, 0], flux, nn, pot)
    central = np.bincount(cell[ok], weights=c[ok], minlength=V.SHAPE[0] * V.SHAPE[1]).reshape(V.SHAPE[:2])
    count, same, changed = None, 0, 0
    for run, (kind, what, i) in want.items():
        r = listed[run]
        says = {"schema": "s5p-universe/1", "universe": f"{what}:{i}", "estimator_seed": P.STAT_SEED, "input_npz_sha256": P.INPUT_NPZ} if i is not None else {}
        x, _, _ = P.member(files, {k: (root / r[k], r[f"{k}_sha256"]) for k in ("product", "side")}, run, says)
        d = files.npz(root / r["added"], r["added_sha256"])
        a = added(d, run, flux, nn, pot, own_flux=what == "Flux")
        count = d["events"] if count is None else count
        need(np.array_equal(count, d["events"]), f"{run}: its {LOST} events lie in other bins")
        if kind == KNOWN:
            old = z[f"model/{what}"] if i is None else z[f"universe/{what}"][i]
            need(x.tobytes() == np.asarray(old, float).tobytes(), f"known answer {run}: the cross section isn't version 2's")
            same += 1
            if what == "tune_v1":
                need(np.array_equal(a > 0, central > 0) and np.all(np.abs(a - central) <= 1e-12 * central), "Tune v1's sums aren't the central's")
        else:
            changed += int(x.tobytes() != np.asarray(z[f"universe/{what}"][i], float).tobytes())
            new[f"universe/{what}"][i], new[f"added/{what}"][i] = x, a
    N.check_new(new)
    need(changed > 0, "none of the 167 differs from version 2's")
    return new, {"runs": len(listed), "known answers that hold": same, "with their own weights": len(want) - same,
                 "events without q3 or W inside the muon bins": int(count.sum())}


def load(a) -> tuple[dict, dict, dict, Files]:
    files = Files(P.parse(P.Files().raw(a.places, a.expect_places_sha256), "the places"))
    z, counts = P.load(a.inputs, a.expect_inputs_sha256, files)
    new, seen = new_members(files, files.raw(a.new, a.expect_new_sha256), a.root, z)
    return z, new, counts | seen, files


def make(a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    z, new, counts, files = load(a)
    print(json.dumps(counts, indent=1))
    d = P.parse(files.raw(a.inputs, a.expect_inputs_sha256), "the inputs file")
    v2 = files.npz(a.inputs.resolve().parent / d["assembly"]["npz"]["path"], d["assembly"]["npz"]["sha256"])
    cells = N.sixteen(z, new)
    cells = N.taken_over(cells, v2 | {k: cells[k] for k in ("C_resp", "C_PL5D")})      # these two are not in the assembly's file
    bins = N.projections(z, new, cells["C_e"], cells["C_e_infl"])
    os.mkdir(a.out, 0o700)
    np.savez(a.out / "cells16.npz", **cells)
    np.savez(a.out / "bins.npz", **bins)
    doc = {"schema": "v2-newcov-check/1", "status": "PRELIMINARY, CLOSED", "rules_sha256": N.RULES_SHA256, "inputs_file_sha256": a.expect_inputs_sha256,
           "new_list_sha256": a.expect_new_sha256, "counts": counts, "files_read": len(files.seen),
           "outputs_sha256": {k: P.digest((a.out / k).read_bytes()) for k in ("cells16.npz", "bins.npz")},
           "code_sha256": {Path(m).name: P.digest(Path(m).read_bytes()) for m in (__file__, N.__file__, P.__file__, V.__file__, R.__file__)}}
    with open(a.out / "check.json", "x") as fh:
        fh.write(json.dumps(doc, indent=1, allow_nan=False) + "\n")
    print("written:", *(f"{k} {s}" for k, s in doc["outputs_sha256"].items()))
    print("check.json", P.digest((a.out / "check.json").read_bytes()))
    return 0


def differences(mine16: dict, mine: dict, their16: dict, their: dict, v2: dict) -> dict[str, float]:
    """Everything the rules compare -> its worst difference over its limit (above 1: over; infinite: not the same bits or shape)."""
    out, f, C = {}, np.asarray(v2["f"]), mine16["C_rep"]
    blocks = [k for k in mine16 if k.startswith("C_") and k not in ("C_e_infl", "C_rep")]
    need(set(blocks) | {"f", "C_e_infl", "C_rep"} <= set(their16), f"missing there: {sorted((set(blocks) | {'C_e_infl', 'C_rep'}) - set(their16))[:4]}")
    for k in blocks:
        out[f"cells/{k}"] = N.over_block(mine16[k], their16[k], f)
        if k in v2 and k.removeprefix("C_band_") not in N.AGAIN and k not in ("C_e", "C_total"):
            out[f"taken over/{k}"] = 0.0 if np.asarray(their16[k]).tobytes() == np.asarray(v2[k]).tobytes() else float("inf")
    out["taken over/f"] = 0.0 if np.asarray(their16["f"]).tobytes() == f.tobytes() else float("inf")
    for k in ("C_e_infl", "C_rep"):
        out[f"cells/{k}"] = N.over_matrix(mine16[k], their16[k], C)
    for name in V.BINNINGS:
        key = R.OUT_NAME.get(name, name)
        C = mine[f"{key}/V"]
        out[f"{key}/cells"] = 0.0 if np.array_equal(mine[f"{key}/cells"], their[f"{key}/cells"]) else float("inf")
        if out[f"{key}/cells"]:
            continue
        for k in ("f", "g"):
            out[f"{key}/{k}"] = N.over_value(mine[f"{key}/{k}"], their[f"{key}/{k}"])
        for k in ["V", *(f"again/{b}" for b in N.AGAIN if f"{key}/again/{b}" in their)]:
            out[f"{key}/{k}"] = N.over_matrix(mine[f"{key}/{k}"], their[f"{key}/{k}"], C)
    return out


def compare(a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    files = Files()
    m = P.parse(files.raw(a.mine / "check.json", a.expect_mine_sha256), "check.json")
    need(m.get("schema") == "v2-newcov-check/1" and m.get("rules_sha256") == N.RULES_SHA256, "not this program's output under these rules")
    mine16, mine = (files.npz(a.mine / k, m["outputs_sha256"][k]) for k in ("cells16.npz", "bins.npz"))
    t = P.parse(files.raw(a.theirs, a.expect_theirs_sha256), "the other program's files")
    need(set(t) == RULE_KEYS, f"the other program's files are {sorted(t)}")
    got = {k: files.npz(a.theirs.resolve().parent / p["path"], p["sha256"]) for k, p in t.items()}
    worst = differences(mine16, mine, got["cells16"] | got["matrices16"], got["bins"], got["v2_cells16"])
    over = {k: v if np.isfinite(v) else "infinite" for k, v in worst.items() if not v <= 1}
    with open(a.out, "x") as fh:
        json.dump({"schema": "v2-newcov-comparison/1", "rules_sha256": N.RULES_SHA256, "mine_sha256": a.expect_mine_sha256, "theirs": t, "compared": len(worst),
                   "largest_over_limit": max((v for v in worst.values() if np.isfinite(v)), default=0.0), "over_a_limit": over, "agree": not over}, fh, indent=1, allow_nan=False)
    print(f"{len(worst)} arrays compared, {len(over)} over a limit: {'pass' if not over else 'FAIL'}")
    for k in list(over)[:20]:
        print("over:", k)
    return 3 if over else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    s = {k: sub.add_parser(k, allow_abbrev=False) for k in ("members", "make", "compare")}
    for k in ("members", "make"):
        for n in ("inputs", "places", "new"):
            s[k].add_argument(f"--{n}", type=Path, required=True)
            s[k].add_argument(f"--expect-{n}-sha256", required=True)
        s[k].add_argument("--root", type=Path, required=True)
    for n in ("mine", "theirs"):
        s["compare"].add_argument(f"--{n}", type=Path, required=True)
        s["compare"].add_argument(f"--expect-{n}-sha256", required=True)
    for k in ("make", "compare"):
        s[k].add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    os.umask(0o077)
    try:
        if a.step == "members":
            print(json.dumps(load(a)[2], indent=1))
            return 0
        return make(a) if a.step == "make" else compare(a)
    except Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
