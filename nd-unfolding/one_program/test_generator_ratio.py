"""Tests of generator_ratio.py with version 2's own ratio code (pv-ladder/pvl_lib.py) and the program's own selection."""
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "pv-ladder")]
import generator_ratio as gr  # noqa: E402
import pvl_lib  # noqa: E402

EDGES = [np.array([0.0, 1.0, 2.0]), np.array([1.5, 5.0, 60.0]), np.array([0.0, 1.0, 100.0]), np.array([0.0, 1.0, 100.0]), np.array([0.0, 1.0, 100.0])]


def small():
    """Bin (0, 0): two others and one without W. Bin (1, 1), upper edges included: one other and one without q3.
    Bin (0, 1): only one event without W. Last: one without W that doesn't pass the true cuts."""
    gen = np.array([[0.5, 2, .5, .5, .5], [0.5, 3, .5, .5, 2], [0.6, 4, .5, .5, -9999],
                    [1.5, 9, 2, 2, 2], [2.0, 60, 2, -9999, 2], [0.5, 20, 2, 2, -9999], [0.5, 2, .5, .5, -9999]], np.float32)
    w = np.array([1.0, 3.0, 7.0, 2.0, 5.0, 4.0, 1.0])
    passed = np.array([1, 1, 1, 1, 1, 1, 0], bool)
    inputs = {"MCgen": gen, "pass_truth": passed, "w_truth": w, "w_reco": 2 * w, "edges": EDGES}
    inputs["denom_nd"] = np.histogramdd(gen[passed], bins=EDGES, weights=w[passed])[0]
    return inputs, np.array([2.0, 0.5, 1.0, 3.0, 1.0, 1.0, 1.0])


def test_the_average_by_hand():
    inputs, r = small()
    before = r.copy()
    out, facts = gr.fill(inputs, r)
    assert out.tolist() == [2.0, 0.5, (1 * 2.0 + 3 * 0.5) / 4, 3.0, 3.0, 1.0, 1.0]
    assert np.array_equal(r, before)
    assert (facts["events without a true value"], facts["given the average"], facts["no other event in the bin, ratio 1"],
            facts["outside the bins or not truth-passing, ratio 1"]) == (4, 2, 1, 1)


def test_an_event_that_fails_the_true_cuts_is_no_other():
    inputs, r = small()
    inputs["pass_truth"][1] = False
    assert gr.fill(inputs, r)[0][2] == 2.0


def test_outside_the_bins():
    inputs, r = small()
    inputs["MCgen"][2, 0] = 2.5
    out, facts = gr.fill(inputs, r)
    assert out[2] == 1 and facts["outside the bins or not truth-passing, ratio 1"] == 2


def test_refusals():
    inputs, r = small()
    for i, v in ((2, 1.5), (0, 0.0), (0, np.nan)):
        x = r.copy()
        x[i] = v
        with pytest.raises(ValueError):
            gr.fill(inputs, x)
    with pytest.raises(ValueError):
        gr.fill(inputs, r[:-1])
    with pytest.raises(ValueError):
        gr.fill({**inputs, "MCgen": inputs["MCgen"][:, :2]}, r)


def test_with_version_2s_own_code():
    """The rule goes in before prior_inputs: the others keep their weights bit for bit, the bin's total grows by one
    common factor for both kinds, and the denominator that the selection makes in 2D holds the filled weights."""
    import s5c_unfold
    inputs, r = small()
    plain, _ = pvl_lib.prior_inputs(inputs, r)
    own = pvl_lib.prior_inputs
    with gr.filled(pvl_lib, ("pt", "pz")) as facts:
        ui, _ = pvl_lib.prior_inputs(inputs, r)
    assert pvl_lib.prior_inputs is own and len(facts) == 1
    others = np.array([0, 1, 3])
    assert np.array_equal(ui["w_truth"][others], plain["w_truth"][others]) and np.array_equal(ui["denom_nd"], plain["denom_nd"])
    assert ui["w_truth"][2] == 7 * 0.875 and ui["w_reco"][2] == 14 * 0.875
    ui = {**ui, "MCreco": inputs["MCgen"], "measured": inputs["MCgen"], "measured_weights": None}
    two, _ = s5c_unfold.select_variables(ui, {"bkg_reco": np.zeros((1, 5)), "bkg_w": np.ones(1)}, ("pt", "pz"), ("pt", "pz", "eavail", "q3", "W"))
    assert np.allclose(two["denom_nd"], [[2 + 1.5 + 7 * 0.875, 4], [0, 6 + 15]], rtol=1e-14)


def test_only_in_two_variables_and_exactly_once():
    inputs, r = small()
    own = pvl_lib.prior_inputs
    for v in (("pt", "pz", "eavail"), ("pt", "pz", "eavail", "q3", "W"), ("pt",)):
        with pytest.raises(ValueError), gr.filled(pvl_lib, v):
            pass
    with pytest.raises(RuntimeError), gr.filled(pvl_lib, ("pt", "pz")):
        pass
    with pytest.raises(RuntimeError), gr.filled(pvl_lib, ("pt", "pz")):
        pvl_lib.prior_inputs(inputs, r), pvl_lib.prior_inputs(inputs, r)
    with pytest.raises(KeyError), gr.filled(pvl_lib, ("pt", "pz")):
        raise KeyError
    assert pvl_lib.prior_inputs is own


def test_against_numpys_histograms_on_an_oblong_grid():
    rng = np.random.default_rng(3)
    n, edges = 4000, [np.linspace(0, 2, 4), np.linspace(1.5, 60, 8), *EDGES[2:]]
    gen = np.column_stack([rng.uniform(0, 2, n), rng.uniform(1.5, 60, n), *rng.uniform(0, 50, (3, n))]).astype(np.float32)
    lost = rng.random(n) < 0.1
    gen[lost, 3 + rng.integers(0, 2, lost.sum())] = -9999
    w, r = rng.uniform(0.5, 2, n), np.where(lost, 1.0, rng.uniform(0.3, 3, n))
    out, facts = gr.fill({"MCgen": gen, "pass_truth": np.ones(n, bool), "w_truth": w, "edges": edges}, r)

    def h(rows, weights):
        return np.histogram2d(gen[rows, 0], gen[rows, 1], bins=edges[:2], weights=weights[rows])[0]
    assert np.allclose(h(lost, w * out) / h(lost, w), h(~lost, w * r) / h(~lost, w), rtol=1e-12)
    assert np.array_equal(out[~lost], r[~lost]) and facts["given the average"] == lost.sum()
