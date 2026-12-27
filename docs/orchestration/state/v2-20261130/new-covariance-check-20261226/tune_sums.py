"""Tune v1's sums for the 2,801 events against the central ones (director, 27 December 2026). Read only. Per muon bin, limits fixed before:
(1) the same bins are filled; (2) sum_stored and sum_released each equal the central sums to 1e-12; (3) sum equals sum_stored to 6.0e-8 (2^-24).
Prints numbers of bins and largest relative differences, no sum. From the new runs it opens ms139_tune_v1/record.added.npz only."""
import io
import sys
import tarfile
from pathlib import Path

import numpy as np

sys.path.insert(0, "/tmp/claude-1000/s/213295055587/scratchpad/rnc/nd-unfolding")
import v2_newcov_check_read as Q  # noqa: E402

N, P, V, need = Q.N, Q.P, Q.V, Q.need
R = Path("/home/agent/lr-data/newcov-real")
RUN, EXACT, ROUND = "ms139_tune_v1", 1e-12, 6.0e-8


def versus(a, b):
    """(filled in only one of the two, bins that differ at all, largest |a - b| / b over b's filled bins)"""
    f = b > 0
    return int(((a > 0) != f).sum()), int((a != b).sum()), float(np.max(np.abs(a[f] - b[f]) / b[f]))


def judge(d, central, flux, nn, pot):
    s = {k: N.added_integrals(d[k], d["flux"], nn, pot) for k in ("sum", "sum_stored", "sum_released")}
    s["events"], ok = np.asarray(d["events"]), True
    for what, a, b, limit in (("sum_stored and central", s["sum_stored"], central, EXACT), ("sum_released and central", s["sum_released"], central, EXACT),
                              ("sum and sum_stored", s["sum"], s["sum_stored"], ROUND), ("for the record: sum and central", s["sum"], central, None)):
        only, n, big = versus(a, b)
        good = limit is None or (only == 0 and big <= limit)
        ok &= good
        print(f"{what}: {only} bins filled in one only, {n} of {int((b > 0).sum())} filled bins differ, largest relative difference {big:.3e}"
              + ("" if limit is None else f", limit {limit:.1e}: {'pass' if good else 'FAIL'}"))
    same = np.array_equal(s["events"] > 0, central > 0)
    print("bins with events and bins with a central sum:", "the same" if same else "NOT the same (an event of weight 0?)")
    print("ALL THREE HOLD" if ok else "ONE FAILS")
    return ok


def main():
    files = Q.Files(P.parse(P.Files().raw(R / "public/places.json", "e8f46f3d3b75f48181e7b15a309572e18b9c970e4f5116b9c9ac1263a1a744b2"), "the places"))
    z, _ = P.load(Path("/home/agent/lr-data/newcov-work/trial2/inputs.json.txt"), "999441db8acc5aac75c6f8cdd77c572404b7ce6844c0043952a4d64258e1705d", files)
    step = P.parse(files.raw(R / "runs.json", "a4f42f16f56dc7bf1c7fe724031ee47e965a8da6519cdbc8e8c2c792e063b453"), "the runs file")["steps"]["trial"]
    r = Q.rows(files.pin(R, step["members"]), Q.HEAD, "the trial's list")[RUN]
    tar = tarfile.open(fileobj=io.BytesIO(files.pin(R, step["parts"][0]["archive"])))
    raw = tar.extractfile(f"{RUN}/record.added.npz").read()
    need(P.digest(raw) == r["added_sha256"], "not the listed file")
    with np.load(io.BytesIO(raw), allow_pickle=False) as f:
        d = {k: f[k] for k in f.files}
    Q.belongs(d, RUN, r, -1)
    flux, nn, pot = np.asarray(z["flux"], float), float(z["n_nucleons"]), float(z["data_pot"])
    Q.added(d, RUN, flux, nn, pot, own_flux=False)
    # the central sums, exactly as in new_members
    xyz = z["event_xyz"]
    cell = V.s5e_trace.flat_index(xyz[:, :2].astype(float), V.UNION[:2])
    ok = ~V.has_hadronic(xyz) & (cell >= 0)
    c = np.asarray(z["event_w"], float) * V.event_factor(xyz[:, 0], flux, nn, pot)
    central = np.bincount(cell[ok], weights=c[ok], minlength=V.SHAPE[0] * V.SHAPE[1]).reshape(V.SHAPE[:2])
    return 0 if judge(d, central, flux, nn, pot) else 1


if __name__ == "__main__":
    sys.exit(main())
