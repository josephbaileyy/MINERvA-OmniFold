"""Tests of v2_regional_shares.py on invented numbers only. No test opens the committed record."""
import copy
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v2_regional_shares as r  # noqa: E402


def invented(seed=1):
    """Two views of one invented 3D spectrum, with a covariance from random shifts, and the JSON that belongs to them."""
    rng = np.random.default_rng(seed)
    cube = rng.uniform(1, 5, (7, 7, 6)) * 1e-40
    prior = cube * rng.uniform(0.8, 1.0, cube.shape)
    shifts = rng.normal(0, 0.05, (400,) + cube.shape) * cube
    added = 1e-4

    def view(axis):
        g, p, s = cube.sum(axis).ravel(), prior.sum(axis).ravel(), shifts.sum(axis + 1).reshape(400, -1)
        return {"f": g.copy(), "g": g, "prior": p, "V": s.T @ s / 400, "cells": np.arange(g.size)}
    s = shifts.reshape(400, -1).sum(1)
    g = cube.sum()
    arrays = {"J-Eav-q3": view(2), "J-Eav-W": view(1),
              "TOT": {"f": np.array([g / (1 - added)]), "g": np.array([g]), "prior": np.array([prior.sum()]), "V": np.array([[s @ s / 400]]), "cells": np.array([0])}}
    return arrays, describe(arrays, added)


def describe(arrays, added=1e-4):
    views = {}
    for v, a in arrays.items():
        axis = r.VIEWS[v][0] if v in r.VIEWS else None
        n = len(r.VIEWS[v][1]) - 1 if axis else 1
        views[v] = {"labels": [f"eavail{c // n}/{axis}{c % n}" for c in a["cells"]] if axis else ["all"], "f_B": a["f"].tolist(), "g_B": a["g"].tolist(),
                    "prior_tune_v1": a["prior"].tolist(), "sigma": np.sqrt(np.diag(a["V"])).tolist()}
        if axis:
            del views[v]["g_B"]  # as in the record: only the views of the muon momenta and TOT have it
    t = arrays["TOT"]
    views["TOT"].update(added_share=[added], ratio_to_prior=[float(t["f"][0] / t["prior"][0])], ratio_to_prior_sigma=[float(np.sqrt(t["V"][0, 0]) / t["prior"][0])])
    return {"schema": "v2-projection/1", "definition": "139", "unit": r.UNIT, "views": views}


def test_the_regions_are_the_committed_definitions():
    import json
    d = json.loads((Path(r.__file__).resolve().parents[1] / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/regcov-20261205"
                    / "regions-2/regions.json").read_text())["regions"]["regions"]
    for k, (view, e, o) in r.REGIONS.items():
        assert d[k]["definition"] == {"eavail": list(e), r.VIEWS[view][0]: list(o)}


def test_bins_of_each_region_by_hand():
    q = [f"eavail{i}/q3{j}" for i in range(7) for j in range(7)]
    w = [f"eavail{i}/W{j}" for i in range(7) for j in range(6)]
    pick = lambda k, lab: [x for x, m in zip(lab, r.mask(k, lab)) if m]
    assert pick("a1", q) == ["eavail0/q32", "eavail1/q32", "eavail2/q32"]
    assert pick("a2", q) == [f"eavail{i}/q3{j}" for i in (0, 1, 2) for j in (3, 4)]
    assert sorted(pick("a", q)) == sorted(pick("a1", q) + pick("a2", q))
    assert pick("b", w) == [f"eavail{i}/W{j}" for i in (5, 6) for j in (3, 4, 5)]


def test_two_independent_parts_in_closed_form():
    x, m = np.array([3.0, 7.0]), np.array([True, False])
    V = np.diag([0.09, 0.49])
    assert r.share(x, m) == pytest.approx(0.3)
    assert r.sigma(x, V, m) == pytest.approx(np.sqrt((0.7 * 0.3) ** 2 + (0.3 * 0.7) ** 2) / 10)


def test_a_normalization_uncertainty_cancels():
    x = np.array([3.0, 7.0, 2.0])
    d = r.gradient(x, np.array([True, False, False]))
    assert abs(d @ (0.05 ** 2 * np.outer(x, x)) @ d) < 1e-15


def test_against_direct_shifts():
    """The first-order sigma equals the spread of the share over small random shifts, computed without the program's formula."""
    rng = np.random.default_rng(3)
    x, m = rng.uniform(1, 5, 12), np.arange(12) < 4
    L = rng.normal(0, 1e-4, (12, 12))
    y = x + rng.normal(size=(200000, 12)) @ L.T
    assert (y[:, m].sum(1) / y.sum(1)).std() == pytest.approx(r.sigma(x, L @ L.T, m), rel=0.01)


def test_the_whole_calculation_on_invented_views():
    arrays, js = invented()
    out = r.compute(arrays, js)
    g, p = arrays["J-Eav-W"]["g"].reshape(7, 6), arrays["J-Eav-W"]["prior"].reshape(7, 6)
    assert out["regions"]["b"]["share"] == pytest.approx(g[5:, 3:].sum() / g.sum())
    assert out["regions"]["b"]["share_tune_v1"] == pytest.approx(p[5:, 3:].sum() / p.sum())
    q = arrays["J-Eav-q3"]["g"].reshape(7, 7)
    assert out["regions"]["a"]["share"] == pytest.approx(q[:3, 2:5].sum() / q.sum())
    for x in out["regions"].values():
        assert x["z"] == pytest.approx((x["share"] - x["share_tune_v1"]) / x["sigma"])
        assert x["at_or_beyond_threshold"] == (abs(x["z"]) >= 2)


def test_bins_left_out_of_a_view_do_not_shift_the_labels():
    arrays, js = invented()
    a = arrays["J-Eav-q3"]
    a["g"][21] = a["f"][21] = a["prior"][21] = 0
    a["V"][21, :] = a["V"][:, 21] = 0
    keep = np.arange(49) != 21
    lost = invented()[0]["J-Eav-q3"]["g"][21]
    a["g"][0] += lost
    a["f"][0] += lost
    a["prior"][0] += invented()[0]["J-Eav-q3"]["prior"][21]
    cut = {k: (v[keep][:, keep] if k == "V" else v[keep]) for k, v in a.items()}
    full = r.compute(arrays, describe(arrays))["regions"]
    assert r.compute({**arrays, "J-Eav-q3": cut}, describe({**arrays, "J-Eav-q3": cut}))["regions"]["a2"]["share"] == pytest.approx(full["a2"]["share"])


def spoil(what):
    arrays, js = invented()
    q = arrays["J-Eav-q3"]
    if what == "densities":
        widths = np.outer(np.diff(r.EAV), np.diff(r.Q3)).ravel()
        for k in ("f", "g", "prior"):
            q[k] = q[k] / widths
        q["V"] = q["V"] / np.outer(widths, widths)
        js = describe(arrays)
    elif what == "added events in a view":
        q["f"] = q["f"] * 1.0001
        js = describe(arrays)
    elif what == "a bin missing":
        for k in ("f", "g", "prior", "cells"):
            q[k] = q[k][:-1]
        q["V"] = q["V"][:-1, :-1]
        js = describe(arrays)
    elif what == "labels swapped":
        lab = js["views"]["J-Eav-q3"]["labels"]
        lab[2], lab[3] = lab[3], lab[2]
    elif what == "arrays not the JSON's":
        q["g"] = q["g"] * (1 + 1e-6)
    elif what == "another covariance":
        q["V"] = q["V"] * 1.1
    elif what == "a covariance that is not symmetric":
        q["V"][0, 1] *= 1.5
    elif what == "a negative bin":
        q["g"][0] *= -1
        q["f"][0] *= -1
        js = describe(arrays)
    elif what == "Tune v1 of another sample":
        q["prior"] = q["prior"] * 1.001
        js = describe(arrays)
    elif what == "the 135 MeV definition":
        js["definition"] = "135"
    elif what == "another unit":
        js["unit"] = "cm^2 per nucleon per GeV^2"
    elif what == "half of the added events":
        js["views"]["TOT"]["added_share"] = [0.5e-4]
    elif what == "added events off by one per cent":
        js["views"]["TOT"]["added_share"] = [1.01e-4]
    elif what == "another total":
        js["views"]["TOT"]["ratio_to_prior"] = [1.0]
    return arrays, js


@pytest.mark.parametrize("what", ["densities", "added events in a view", "a bin missing", "labels swapped", "arrays not the JSON's", "another covariance",
                                  "a covariance that is not symmetric", "a negative bin", "Tune v1 of another sample", "the 135 MeV definition", "another unit",
                                  "another total", "half of the added events", "added events off by one per cent"])
def test_a_faulty_input_is_refused(what):
    with pytest.raises(r.Refused):
        r.compute(*spoil(what))


@pytest.mark.parametrize("name,wrong", [("gradient", lambda x, m: m / x.sum()), ("share", lambda x, m: float(x[m].sum())),
                                        ("sigma", lambda x, V, m: 1.01 * float(np.sqrt(m @ V @ m)) / x.sum())])
def test_a_faulty_formula_is_refused(monkeypatch, name, wrong):
    arrays, js = invented()
    monkeypatch.setattr(r, name, wrong)
    with pytest.raises(r.Refused):
        r.compute(arrays, js)


def test_wrong_regions_are_refused(monkeypatch):
    monkeypatch.setitem(r.REGIONS, "a2", ("J-Eav-q3", (0, 0.4), (0.8, 1.2)))
    with pytest.raises(r.Refused):
        r.compute(*invented())


def test_files_that_are_not_the_committed_ones_are_refused_and_nothing_is_written(tmp_path):
    folder = tmp_path / r.RECORD
    folder.mkdir(parents=True)
    for n in r.PINS:
        (folder / n).write_bytes(b"other")
    with pytest.raises(r.Refused):
        r.main([str(tmp_path), str(tmp_path / "out.json")])
    assert not (tmp_path / "out.json").exists()


def test_the_output_file_is_never_replaced(tmp_path):
    (tmp_path / "out.json").write_text("kept")
    with pytest.raises(r.Refused):
        r.main([str(tmp_path), str(tmp_path / "out.json")])
    assert (tmp_path / "out.json").read_text() == "kept"
