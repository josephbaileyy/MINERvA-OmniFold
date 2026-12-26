"""select_variables: the list of variables as a setting of s5c_unfold."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import s5c_unfold as S  # noqa: E402

EDGES = [[0.0, 0.5, 1.0, 4.5], [1.5, 5.0, 60.0], [0.0, 0.4, 100.0], [0.0, 0.6, 100.0], [0.0, 1.4, 100.0]]


def make(n=4000, seed=1):
    r = np.random.default_rng(seed)
    gen = np.column_stack([r.uniform(0, 4.5, n), r.uniform(1.5, 60, n), r.exponential(0.5, n), r.exponential(0.8, n),
                           r.exponential(1.5, n)]).astype(np.float32)
    gen[:7, 4] = -9999.0                     # events without a true W
    reco = (gen * r.normal(1, 0.05, gen.shape)).astype(np.float32)
    pt, pr = np.ones(n, bool), r.random(n) < 0.6
    pt[-20:] = False
    pr[-20:] = True
    w = r.uniform(0.1, 0.3, n)
    e = [np.asarray(x) for x in EDGES]
    dn = np.histogramdd(gen[pt], bins=e, weights=w[pt])[0]
    inp = {"MCgen": gen, "MCreco": reco, "measured": reco[pr][:900], "measured_weights": np.ones(900),
           "pass_reco": pr, "pass_truth": pt, "w_truth": w, "w_reco": w * 1.01, "denom_nd": dn,
           "flux": np.ones(3), "data_pot": 1.0, "n_nucleons": 1.0, "nedges": 5, "edges": e}
    bkg = {"bkg_reco": reco[pr][900:1100], "bkg_w": np.full(200, 0.2), "bkg_nd": np.zeros(dn.shape)}
    return inp, bkg


def test_all_variables_change_nothing():
    inp, bkg = make()
    a, b = S.select_variables(inp, bkg, S.VARIABLES)
    assert a is inp and b is bkg


def test_two_variables_keep_rows_flags_and_weights():
    inp, bkg = make()
    a, b = S.select_variables(inp, bkg, ("pt", "pz"))
    for k in ("MCgen", "MCreco", "measured"):
        assert np.array_equal(a[k], inp[k][:, :2])
    for k in ("pass_reco", "pass_truth", "w_truth", "w_reco", "flux", "data_pot", "n_nucleons"):
        assert a[k] is inp[k]
    assert np.array_equal(b["bkg_reco"], bkg["bkg_reco"][:, :2]) and b["bkg_w"] is bkg["bkg_w"]
    assert [list(x) for x in a["edges"]] == EDGES[:2]
    assert "measured_weights" not in a and "bkg_nd" not in b
    assert "measured_weights" in inp and "bkg_nd" in bkg and inp["MCgen"].shape[1] == 5   # the originals stay


def test_denominator_holds_the_events_without_a_true_w():
    inp, bkg = make()
    a, _ = S.select_variables(inp, bkg, ("pt", "pz"))
    m = inp["pass_truth"]
    assert a["denom_nd"].sum() == pytest.approx(inp["w_truth"][m].sum(), rel=1e-12)
    assert inp["denom_nd"].sum() < inp["w_truth"][m].sum() * (1 - 1e-6)
    of = np.histogramdd(a["MCgen"][m].astype(float), bins=a["edges"], weights=a["w_truth"][m])[0]
    assert np.allclose(of, a["denom_nd"], rtol=1e-12)


def test_a_middle_variable_can_be_left_out():
    inp, bkg = make()
    a, b = S.select_variables(inp, bkg, ("pt", "pz", "q3"))
    assert np.array_equal(a["MCreco"], inp["MCreco"][:, [0, 1, 3]]) and a["denom_nd"].shape == (3, 2, 2)
    assert np.array_equal(b["bkg_reco"], bkg["bkg_reco"][:, [0, 1, 3]])
    assert list(a["edges"][2]) == EDGES[3]


@pytest.mark.parametrize("bad", [("pz", "pt"), ("pt",), ("pt", "eavail"), ("pt", "pz", "W", "q3"), ("pt", "pz", "x"),
                                 ("pt", "pz", "pz"), ()])
def test_wrong_lists_are_refused(bad):
    inp, bkg = make()
    with pytest.raises(ValueError):
        S.select_variables(inp, bkg, bad)


def test_names_must_fit_the_file():
    inp, bkg = make()
    with pytest.raises(ValueError):
        S.select_variables(inp, bkg, ("pt", "pz"), names=("pt", "pz", "eavail"))
    with pytest.raises(ValueError):
        S.select_variables(inp, bkg, ("pt", "pz"), names=("pt", "pz", "W", "W", "q3"))


@pytest.mark.parametrize("change", ["scaled", "one cell", "extra event"])
def test_a_denominator_that_is_not_the_rows_is_refused(change):
    inp, bkg = make()
    dn = inp["denom_nd"].copy()
    if change == "scaled":
        dn *= 1.00001
    elif change == "one cell":
        dn[tuple(np.argwhere(dn > 0)[0])] = 0.0
    else:
        dn[tuple(np.argwhere(dn > 0)[-1])] += 0.2
    with pytest.raises(RuntimeError):
        S.select_variables(dict(inp, denom_nd=dn), bkg, ("pt", "pz"))


def test_a_detector_universe_is_accepted():
    """s5p_input_dumps stores a universe's event weights in single precision and sums its denominator from doubles."""
    inp, bkg = make()
    w = inp["w_truth"] * np.random.default_rng(6).uniform(0.8, 1.2, inp["w_truth"].size)
    m, e = inp["pass_truth"], [np.asarray(x) for x in EDGES]
    dn = np.histogramdd(inp["MCgen"][m], bins=e, weights=w[m])[0]
    uni = dict(inp, w_truth=w.astype(np.float32), denom_nd=dn)
    from_rows = np.histogramdd(inp["MCgen"][m], bins=e, weights=uni["w_truth"][m].astype(float))[0]
    assert not np.allclose(from_rows, dn, rtol=1e-9, atol=0.0)                  # the difference is really there
    a, _ = S.select_variables(uni, bkg, ("pt", "pz"))
    assert a["denom_nd"].sum() == pytest.approx(w[m].sum(), rel=1e-7)
    dn[tuple(np.argwhere(dn > 0)[3])] *= 1 + 3e-6
    with pytest.raises(RuntimeError):
        S.select_variables(uni, bkg, ("pt", "pz"))


def test_a_replica_uses_its_unresampled_weights():
    inp, bkg = make()
    rep = dict(inp, w_truth=inp["w_truth"] * np.random.default_rng(5).poisson(1.0, inp["w_truth"].size))
    S.mark_replica(rep, inp)
    a, _ = S.select_variables(rep, bkg, ("pt", "pz"))
    b, _ = S.select_variables(inp, bkg, ("pt", "pz"))
    assert np.array_equal(a["denom_nd"], b["denom_nd"])
    assert S.is_marked_replica_truth(a["w_truth"]) and S.COMP_KEY in a
    lost = {k: v for k, v in rep.items() if k != S.COMP_KEY}
    with pytest.raises(RuntimeError, match="113"):
        S.select_variables(lost, bkg, ("pt", "pz"))


def test_file_variables(tmp_path):
    np.savez(tmp_path / "x.npz", axes=np.array(["eavail", "q3", "W"], dtype=object))
    assert S.file_variables(tmp_path / "x.npz") == S.VARIABLES
    np.savez(tmp_path / "y.npz", axes=np.array([], dtype=object))
    assert S.file_variables(tmp_path / "y.npz") == S.MUON
