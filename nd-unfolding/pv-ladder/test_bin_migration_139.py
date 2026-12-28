"""Made-up events only: hand-computed numbers, a direct count with a loop, the control, and the refusals."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bin_migration_139 as b  # noqa: E402

READOUT = json.loads(b.counts.READOUT.read_text())


def test_by_hand():
    # two bins; event: (true bin, reconstructed bin, passes reconstruction, passes truth, weight)
    e = [(0, 0, 1, 1, 3.0), (0, 1, 1, 1, 1.0), (1, 1, 1, 1, 2.0), (1, 1, 1, 0, 2.0), (0, 0, 0, 1, 50.0), (-1, 1, 1, 1, 1.0), (1, -1, 1, 1, 6.0)]
    ft, fr, pr, pt, w = (np.array(x) for x in zip(*e))
    f, v = b.measure(ft, fr, pr.astype(bool), pt.astype(bool), w, np.arange(2), 2)
    assert v["stability"].tolist() == [3 / 4, 2 / 8] and v["purity"].tolist() == [1.0, 2 / 6]
    assert f["filling"]["signal"] == 9 and f["filling"]["below_10"] == {"bins": 2, "share_of_signal": 1.0}    # reconstructed bins, truth or not
    assert f["stability"]["overall"] == 5 / 12 and f["purity"]["overall"] == 5 / 9


def test_spread():
    v, w = np.array([0.9, 0.1, 0.5]), np.array([1.0, 1.0, 8.0])
    assert b.spread(v, w, np.ones(3, bool)) == {"bins": 3, "share_of_signal": 1.0, "q16": 0.5, "q50": 0.5, "q84": 0.5}
    assert b.spread(v, w, np.array([True, True, False])) == {"bins": 2, "share_of_signal": 0.2, "q16": 0.1, "q50": 0.1, "q84": 0.9}
    f, _ = b.figures(np.array([5.0, 9.0]), np.array([10.0, 9.0]), np.array([10.0, 9.0]))   # 10 events and 9: the rule keeps only the first
    assert f["at_least_10"]["bins"] == 1 and f["at_least_10"]["q50"] == 0.5 and f["every_bin_with_signal"]["bins"] == 2 and f["overall"] == 14 / 19


def test_filling():
    f = b.filling(np.array([0.0, 9.9, 10.0, 19.9, 20.0, 40.2]))
    assert f["filled_bins"] == 5 and np.isclose(f["mean_per_filled_bin"], 20) and f["median_per_filled_bin"] == 19.9
    assert f["below_10"]["bins"] == 1 and np.isclose(f["below_10"]["share_of_signal"], 0.099)
    assert f["below_20"]["bins"] == 3 and np.isclose(f["below_20"]["share_of_signal"], 0.398)


def test_grids():
    g = b.grids(READOUT)
    assert {k: n for k, (_, n) in g.items()} == {"fine": 65856, "muon_3x3x3": 6048, "muon_2x2x2": 1792, "regions": 16}
    assert all(np.unique(m[m >= 0]).size == n for m, n in g.values())
    assert b.counts.hashlib.sha256(g["regions"][0].astype("<i4").tobytes()).hexdigest() == READOUT["fine_map_sha256_int32le"]


def events(n=4000, seed=1):
    r = np.random.default_rng(seed)
    gen = np.column_stack([r.uniform(e[0], min(e[-1], 3 * e[-2]) * 1.02, n) for e in (b.s1.FINE[a] for a in b.s1.AXES)])
    return {"MCgen": gen, "MCreco": gen * r.normal(1, 0.05, gen.shape), "pass_reco": r.random(n) < 0.8, "pass_truth": r.random(n) < 0.95,
            "w_truth": r.uniform(0.5, 1.5, n), "w_reco": r.uniform(0.5, 1.5, n)}


def regions_known(d):
    s = b.h2.stats_from_rows(d)
    return {"cells": [{f"{k}_139": s.of(c["h2_cells"])[k] for k in ("purity", "stability")} for c in READOUT["reporting_cells"]]}


def test_against_a_loop_and_the_control():
    d = events()
    known = regions_known(d)                       # h2_definition.py's own code
    out = b.everything(d, READOUT, known)
    cmap = b.grids(READOUT)["muon_2x2x2"][0]
    ft, fr = b.s1.fine_index(d["MCgen"]), b.s1.fine_index(d["MCreco"])
    same = orig = reco = 0.0
    for i in range(len(ft)):
        t, r = (cmap[x] if x >= 0 else -1 for x in (ft[i], fr[i]))
        w = d["w_reco"][i]
        orig += w * (d["pass_reco"][i] and d["pass_truth"][i] and t >= 0)
        reco += w * (d["pass_reco"][i] and r >= 0)
        same += w * (d["pass_reco"][i] and d["pass_truth"][i] and t >= 0 and t == r)
    g = out["muon_2x2x2"]["whole_range"]
    assert 0 < same < orig and np.allclose([g["stability"]["overall"], g["purity"]["overall"]], [same / orig, same / reco], rtol=1e-12)
    st = [out[k]["in_regions"]["stability"] for k in ("fine", "muon_3x3x3", "muon_2x2x2", "regions")]
    assert np.allclose([x["signal"] for x in st], st[-1]["signal"], rtol=1e-12) and st[0]["overall"] <= min(st[1]["overall"], st[2]["overall"])
    known["cells"][7]["purity_139"] *= 1 + 1e-6
    with pytest.raises(b.counts.Stop, match="purity"):
        b.everything(d, READOUT, known)


def test_refusals(tmp_path, monkeypatch, capsys):
    npz, out = tmp_path / "e.npz", tmp_path / "o.json"
    d = events()
    np.savez(npz, measured=np.zeros(3), **d)
    assert b.main(["--npz", str(npz), "--out", str(out)]) == 1 and not out.exists()                 # not version 2's file
    monkeypatch.setattr(b.counts, "EVENTS_SHA", b.counts.file_sha(npz))
    assert b.main(["--npz", str(npz), "--out", str(out)]) == 1 and not out.exists()                 # the control fails on made-up events
    assert "CONTROL FAILED" in capsys.readouterr().out
    known = tmp_path / "k.json"
    known.write_text(json.dumps(regions_known(d)))
    monkeypatch.setattr(b, "REGIONS", known)
    assert b.main(["--npz", str(npz), "--out", str(out)]) == 1                                       # not the committed regions
    monkeypatch.setattr(b, "REGIONS_SHA", b.counts.file_sha(known))
    assert b.main(["--npz", str(npz), "--out", str(out)]) == 0
    assert sorted(json.loads(out.read_text())["arrays_read"]) == ["MCgen", "MCreco", "pass_reco", "pass_truth", "w_reco"]
    assert b.main(["--npz", str(npz), "--out", str(out)]) == 1                                       # never overwrites
    with pytest.raises(PermissionError):
        b.counts.Simulation(npz)["measured"]
