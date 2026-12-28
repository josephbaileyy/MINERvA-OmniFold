#!/usr/bin/env python3
"""The 1.17 check on version 2's event file (2026-12-24): eavail_k_check.py's declared readout, unchanged, with another reading part.

    python3 -I k_check_v2_events.py --events FILE --out NEWDIR

READS: eight simulated columns of FILE, version 2's event file (the dump of nd-unfolding/sbatch_nn_dump_5d.sh, axes eavail, q3, W, with true E_avail
changed to 139.57 MeV by nd-unfolding/eavail139_patch.py --rows legacy): true pT, true p_parallel and true E_avail (columns 0, 1, 2 of
MCgen), reconstructed E_avail (column 2 of MCreco), pass_reco, pass_truth, w_truth, w_reco. MCgen and MCreco hold q3 and W in the same member; these pass
through the unzipping buffer and are not kept. Every other member is refused by name. The whole file is read once as bytes, for its sha256.

MEASURES: k = true E_avail over (reconstructed E_avail / 1.17) in the simulation; descriptive, no limit. CANNOT AUTHORIZE: a change of the factor.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ANALYSIS_SHA = "386419d6b37681c42a117215920c41efc59484a8fe92b32c9871d250610ec1a1"   # eavail_k_check.py, on main since 2026-12-14
if hashlib.sha256((HERE / "eavail_k_check.py").read_bytes()).hexdigest() != ANALYSIS_SHA:
    raise SystemExit("[STOP] eavail_k_check.py is not the committed file")
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True                               # python -I ignores the environment's switch
import eavail_k_check as K  # noqa: E402

EVENTS_SHA = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"   # version 2's event file, true E_avail at 139.57 MeV
# the name in eavail_k_check.py -> (member, column of a two-dimensional member, dtype); axis order pT, p_parallel, E_avail, q3, W
COLUMNS = {"MC": ("MCgen", 0, "<f4"), "MC_pz": ("MCgen", 1, "<f4"), "MC_eavail": ("MCgen", 2, "<f4"), "sim_eavail": ("MCreco", 2, "<f4"),
           "sim_pass": ("pass_reco", None, "|b1"), "pass_truth": ("pass_truth", None, "|b1"),
           "w_truth": ("w_truth", None, "<f8"), "w_reco": ("w_reco", None, "<f8")}
WIDTH = 5
CHUNK = 1 << 20
ROWS = ("The rows are not the same as the README's. pass_reco also asks for finite reconstructed pT and p_parallel inside the reported ranges, so "
        "reconstructed events outside the ranges are missing here. The file holds only events inside the true or the reconstructed ranges. Values that "
        "are not finite are stored as -9999: a reconstructed E_avail like that is counted under sim_eavail_sentinel, a true one under truth_negative, and "
        "a true pT or p_parallel under outside_truth_box; none is used. Both weights carry one common exposure factor, which cancels in every ratio. "
        "pT, p_parallel and E_avail are stored in single precision. True E_avail uses a charged-pion mass of 139.57 MeV.")


def member_columns(z, member, wanted):
    """{name: float64 array} for the wanted columns of one member, read in pieces. wanted: {name: (column or None, dtype)}."""
    if (member, {(c, d) for c, d in wanted.values()}) not in [(m, {(c, d) for mm, c, d in COLUMNS.values() if mm == m}) for m, _, _ in COLUMNS.values()]:
        raise K.Stop(3, f"{member}: not one of the eight simulated columns")
    dtype = next(iter(wanted.values()))[1]
    flat = next(iter(wanted.values()))[0] is None
    try:
        fh = z.open(member + ".npy")
    except KeyError:
        raise K.Stop(3, f"the file has no {member}") from None
    with fh:
        major = np.lib.format.read_magic(fh)[0]
        if major != 1:
            raise K.Stop(3, f"{member}: npy version {major}")
        shape, fortran, got = np.lib.format.read_array_header_1_0(fh)
        if fortran or got != np.dtype(dtype) or (len(shape) != 1 if flat else (len(shape) != 2 or shape[1] != WIDTH)):
            raise K.Stop(3, f"{member}: {shape} {got} is not the expected layout")
        n, width = shape[0], 1 if flat else WIDTH
        out = {k: np.empty(n) for k in wanted}
        for i in range(0, n, CHUNK):
            m = min(CHUNK, n - i)
            size = m * width * np.dtype(dtype).itemsize
            raw = fh.read(size)
            if len(raw) != size:
                raise K.Stop(3, f"{member}: ends early")
            block = np.frombuffer(raw, dtype).reshape(m, width)
            for k, (c, _) in wanted.items():
                out[k][i:i + m] = block[:, c or 0]
        if fh.read(1):
            raise K.Stop(3, f"{member}: longer than its header says")
    return out


def read_events(path, want_sha):
    fd = os.open(path, os.O_RDONLY | os.O_NOATIME)
    with os.fdopen(fd, "rb") as fh:
        before = K.st(fh.fileno())
        h = hashlib.sha256()
        while b := fh.read(1 << 24):
            h.update(b)
        if h.hexdigest() != want_sha:
            raise K.Stop(3, f"{path}: sha256 {h.hexdigest()} != {want_sha}")
        fh.seek(0)
        a = {}
        with zipfile.ZipFile(fh) as z:
            for member in dict.fromkeys(m for m, _, _ in COLUMNS.values()):
                a.update(member_columns(z, member, {k: (c, d) for k, (m, c, d) in COLUMNS.items() if m == member}))
        if K.st(fh.fileno()) != before:
            raise K.Stop(4, f"{path}: changed, or its access time moved, during the read")
    if len({v.size for v in a.values()}) != 1:
        raise K.Stop(3, f"{path}: the columns differ in length")
    return a, {"path": str(path), "sha256": want_sha, "stat": before}


def box_check(a):
    """The readout's own true box against the file's pass_truth, over the rows that pass the reconstruction."""
    box = ((a["MC"] >= K.PT_BOX[0]) & (a["MC"] <= K.PT_BOX[1]) & (a["MC_pz"] >= K.PZ_BOX[0]) & (a["MC_pz"] <= K.PZ_BOX[1])
           & (np.arctan2(a["MC"], a["MC_pz"]) < K.MAX_THETA))
    reco = a["sim_pass"] > 0.5
    return {"rows_reconstructed": int(reco.sum()), "in_the_box_only_here": int((reco & box & (a["pass_truth"] < 0.5)).sum()),
            "in_the_box_only_in_the_file": int((reco & ~box & (a["pass_truth"] > 0.5)).sum())}


def main(argv=None, events_sha=EVENTS_SHA):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--events", required=True)
    ap.add_argument("--out", required=True)
    o = ap.parse_args(argv)
    try:
        if os.path.lexists(o.out):
            raise K.Stop(2, f"{o.out} exists; give a new directory")
        t0 = time.time()
        a, src = read_events(o.events, events_sha)
        res = K.analyze(a, "w_truth")
        res["other_weight"] = {"weight": "w_reco", "global": K.analyze(a, "w_reco")["global"]}
        res.update(input=src, columns={k: list(v) for k, v in COLUMNS.items()}, rows_note=ROWS, box_check=box_check(a), analysis_sha256=ANALYSIS_SHA,
                   code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), wall_s=round(time.time() - t0, 2))
        os.makedirs(o.out, mode=0o700)
        with open(os.path.join(o.out, "k-check-v2.json"), "x") as fh:
            json.dump(res, fh, indent=1)
            fh.write("\n")
        print(f"[k] done: {res['rows_used']} of {res['rows_total']} rows used; the numbers are in {o.out}/k-check-v2.json")
        return 0
    except K.Stop as e:
        print(f"[STOP] {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
