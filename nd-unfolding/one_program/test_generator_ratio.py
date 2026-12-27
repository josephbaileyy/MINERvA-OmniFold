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


def test_an_event_outside_the_grid_is_no_other():
    """q3 above the grid, or E_avail below it: ratio 1, kept, counted, and not in the average. The upper edge is still inside."""
    inputs, r = small()
    more = np.array([[0.5, 2, .5, 150, .5], [0.6, 3, -1, .5, .5], [0.7, 3, 100, 100, 100]], np.float32)
    inputs = {**inputs, "MCgen": np.vstack([inputs["MCgen"], more]), "pass_truth": np.append(inputs["pass_truth"], [True] * 3),
              "w_truth": np.append(inputs["w_truth"], [6.0, 2.0, 4.0])}
    out, facts = gr.fill(inputs, np.append(r, [1.0, 1.0, 1.5]))
    assert out[2] == (1 * 2.0 + 3 * 0.5 + 4 * 1.5) / 8 and out[7:].tolist() == [1.0, 1.0, 1.5]
    assert facts["outside the grid in another variable, ratio 1, not in the average"] == 2
    assert facts["their share of the bins' truth weight"] == 8 / 34 and facts["given the average"] == 2
    with pytest.raises(ValueError, match="outside the grid"):
        gr.fill(inputs, np.append(r, [1.2, 1.0, 1.5]))


def test_the_grid_is_the_one_of_version_2s_ratio():
    """row_weight itself, on version 2's own edges, gives a ratio other than 1 to exactly the rows that fill() averages."""
    names, e = ("pt", "pz", "eavail", "q3", "W"), [np.asarray(pvl_lib.FINE[a], float) for a in ("pt", "pz", "eavail", "q3", "W")]
    rng = np.random.default_rng(5)
    gen = np.column_stack([rng.uniform(x[0] - 0.1 * (x[-1] - x[0]), x[-1] + 0.1 * (x[-1] - x[0]), 5000) for x in e])
    for k, x in enumerate(e):
        gen[k, :], gen[k + 5, :] = [y[0] for y in e], [y[-1] for y in e]
        gen[k + 10, :] = [y[0] for y in e]
        gen[k + 10, k] = x[-1]
    gen = gen.astype(np.float32)
    ratio = {"schema": pvl_lib.RATIO_SCHEMA, "axes": names, "r": np.full(int(np.prod([len(x) - 1 for x in e])), 2.0)}
    r = pvl_lib.row_weight(gen, names, ratio, np.ones(5000, bool))
    lost = gen[0].copy()
    lost[4] = -9999
    lost[0], lost[1] = (e[0][0] + e[0][1]) / 2, (e[1][0] + e[1][1]) / 2
    inputs = {"MCgen": np.vstack([gen, lost]), "pass_truth": np.ones(5001, bool), "w_truth": np.ones(5001), "edges": e}
    out, facts = gr.fill(inputs, np.append(r, 1.0))
    muon = np.logical_and.reduce([(gen[:, k] >= np.float32(e[k][0])) & (gen[:, k] <= np.float32(e[k][-1])) for k in (0, 1)])
    assert out[-1] == 2.0 and facts["outside the grid in another variable, ratio 1, not in the average"] == (muon & (r == 1)).sum() > 100


def test_refusals():
    inputs, r = small()
    for i, v, why in ((2, 1.5, "without a true value"), (0, 0.0, "positive"), (0, np.nan, "positive")):
        x = r.copy()
        x[i] = v
        with pytest.raises(ValueError, match=why):
            gr.fill(inputs, x)
    with pytest.raises(ValueError):
        gr.fill(inputs, r[:-1])
    with pytest.raises(ValueError, match="all its variables"):
        gr.fill({**inputs, "MCgen": inputs["MCgen"][:, :2], "edges": EDGES[:2]}, np.ones(7))
    with pytest.raises(ValueError, match="edges"):
        gr.fill({**inputs, "edges": EDGES[:4]}, r)


def test_with_version_2s_own_code():
    """The rule goes in before prior_inputs: the others keep their weights bit for bit, the bin's total grows by one
    common factor for both kinds, and the denominator that the selection makes in 2D holds the filled weights."""
    import chosen_variables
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
    two, _ = chosen_variables.select_variables(ui, {"bkg_reco": np.zeros((1, 5)), "bkg_w": np.ones(1)}, ("pt", "pz"), ("pt", "pz", "eavail", "q3", "W"))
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
