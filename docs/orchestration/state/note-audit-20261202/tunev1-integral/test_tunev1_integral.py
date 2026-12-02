"""Tests for tunev1_integral.py: the area weighting, the rounding extremes, and the committed output."""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tunev1_integral as t  # noqa: E402

REPO = HERE.parents[4]


def test_uniform_widths_weighted_equals_unweighted():
    data = {(1, 1): "2.00e-39", (1, 2): "5.00e-39", (2, 1): "1.00e-39", (2, 2): "3.00e-39"}
    tune = {(1, 1): "1.00e-39", (1, 2): "4.00e-39", (2, 1): "2.00e-39", (2, 2): "2.00e-39"}
    r = t.ratios(data, tune, sorted(data), [0.0, 0.5, 1.0], [0.0, 0.2, 0.4])
    assert r["area_weighted"] == pytest.approx(r["unweighted"], rel=1e-14)
    assert r["unweighted"] == pytest.approx(9.0 / 11.0, rel=1e-14)


def test_two_cells_of_different_area_differ():
    # cell (1,1) has area 1 x 1 = 1, cell (1,2) has area 1 x 9 = 9
    data = {(1, 1): "1.00e-39", (1, 2): "1.00e-39"}
    tune = {(1, 1): "2.00e-39", (1, 2): "5.00e-40"}
    r = t.ratios(data, tune, sorted(data), [0.0, 1.0], [0.0, 1.0, 10.0])
    assert r["unweighted"] == pytest.approx(2.5 / 2.0, rel=1e-14)
    assert r["area_weighted"] == pytest.approx((2.0 + 0.5 * 9) / (1.0 + 9), rel=1e-14)
    assert r["area_weighted"] < 1.0 < r["unweighted"]


def test_half_unit_of_the_last_printed_digit():
    assert t.half_unit("9.83e-41") == pytest.approx(0.005e-41, rel=1e-12)
    assert t.half_unit("1.37e-39") == pytest.approx(0.005e-39, rel=1e-12)


def test_rounding_extremes_bracket_the_central_value():
    data = {(1, 1): "1.00e-39", (1, 2): "3.00e-39"}
    tune = {(1, 1): "9.00e-40", (1, 2): "2.70e-39"}
    r = t.ratios(data, tune, sorted(data), [0.0, 1.0], [0.0, 1.0, 2.0])
    assert r["area_weighted_rounding_low"] < r["area_weighted"] < r["area_weighted_rounding_high"]
    # half units: tune 5e-43 + 5e-42, data 5e-42 + 5e-42
    assert r["area_weighted_rounding_high"] == pytest.approx((3.6e-39 + 5.5e-42) / (4.0e-39 - 1.0e-41), rel=1e-12)


def test_committed_output_is_reproduced():
    out, ok = t.compute(REPO)
    assert ok
    assert json.loads(json.dumps(out)) == json.loads((HERE / "out" / "tunev1_integral.json").read_text())


def test_a_changed_input_fails_closed(monkeypatch):
    path, sha = t.INPUTS["tune"]
    monkeypatch.setitem(t.INPUTS, "tune", (path, "0" * 64))
    out, ok = t.compute(REPO)
    assert not ok and out["reading"] == "FAIL" and not out["controls"]["inputs_pinned"]
