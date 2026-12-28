"""why_read.py on made-up fine cells where the answer is known. No real product is opened."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import why_read as W  # noqa: E402

N = int(np.prod(W.SHAPE))
AX = np.indices(W.SHAPE).reshape(5, -1)
CELL = (AX[2] // 2) * 4 + np.minimum(AX[3] // 2, 3)
SEEDS = W.SEEDS[:3]


def product(truth, learnt, blur, seed=1, noise=0.0):
    """One made-up product. ``truth``: mean true weight per fine cell; ``learnt``: the detected events' weight at every
    iteration; ``blur``: 0 = the regressor copies it, 1 = it gives the neighbours' mean."""
    rng = np.random.default_rng(seed)
    n = np.full(N, 500)
    n[::11] = 5  # too few
    frac = 0.05 + 0.9 * AX[1] / 15
    w_d, w_m = n.astype(float), n * (1 - frac) / frac
    on = n >= 20
    near, _ = W.neighbours(learnt, w_d, on)
    pred = (1 - blur) * learnt + blur * near + noise * rng.normal(size=N)
    return {"n_det": n, "n_miss": n, "wt_det": w_d, "wt_miss": w_m, "wtr_det": w_d * truth, "wtr_miss": w_m * truth,
            "wtpull_det": np.tile(w_d * learnt, (5, 1)), "wtpull_miss": np.tile(w_m * pred, (5, 1)),
            "completeness": np.full(N, 0.9), "flux": np.linspace(1, 2, 14), "cell_of_fine": CELL}


SMOOTH = 1 + 0.02 * AX[2]
SHARP = SMOOTH + 0.3 * ((AX.sum(0) % 2) - 0.5) + 0.2 * (AX[2] == 3)


def table(b0, od):
    return {(a, t, s): W.one({"B0": b0, "OD": od}[a](s)) for a in W.ARMS for t in W.TRUTHS for s in SEEDS}


def read(b0, od):
    return W.read(table(b0, od), seeds=SEEDS)


def test_flattened_sharp_targets_are_recognized():
    r = read(lambda s: product(SHARP, SMOOTH, 0.4, s, 1e-3), lambda s: product(SHARP, SHARP, 0.4, s, 1e-3))
    assert r["1_says"] == "yes" and r["2_says"] == "yes" and r["3_says"] == "no" and r["explanation"] == "holds"
    assert all(abs(v["mean"] + 0.4) < 0.01 for v in r["2_slope"]["OD"].values())


def test_a_regressor_that_copies_has_slope_zero():
    r = read(lambda s: product(SHARP, SMOOTH, 0.0, s, 1e-3), lambda s: product(SHARP, SHARP, 0.0, s, 1e-3))
    assert r["2_says"] == "not shown" and r["explanation"] == "open"


def test_equal_errors_that_cancel_are_recognized():
    r = read(lambda s: product(SHARP, SHARP, 0.4, s), lambda s: product(SHARP, SHARP, 0.4, s))
    assert r["1_says"] == "no" and r["3_says"].startswith("the errors only cancel") and r["explanation"] == "open"


def test_shares_add_up_and_cells_are_counted():
    r = read(lambda s: product(SHARP, SMOOTH, 0.4, s), lambda s: product(SHARP, SHARP, 0.4, s))
    for w in r["5_where"].values():
        assert abs(sum(w["by_fraction_detected"]["missed_weight"]) - 1) < 1e-3
        assert abs(sum(w["by_number_detected"]["sizes"]) - 1) < 1e-3
        assert 0 < w["fine_cells_for_half_of_the_sizes"] < w["fine_cells"]


def test_transfer_error_by_hand():
    z = W.one(product(SHARP, SHARP, 0.4))
    c, p = 5, product(SHARP, SHARP, 0.4)
    unit = 1 / (0.9 * np.repeat(p["flux"], N // 14))
    on = (CELL == c) & (p["n_det"] >= 20)
    want = 100 * np.sum(((p["wtpull_miss"][0] - p["wtr_miss"]) * unit)[on]) / np.sum(
        ((p["wtr_det"] + p["wtr_miss"]) * unit)[CELL == c])
    assert abs(z["cells"][0][c] - want) < 1e-9


def dim(p, to, keep):
    """The regressor keeps only ``keep`` of the missed events' change in the fine cells with a detected fraction < to."""
    low = p["wt_det"] / (p["wt_det"] + p["wt_miss"]) < to
    p["wtpull_miss"] = np.where(low, p["wt_miss"] + keep * (p["wtr_miss"] - p["wt_miss"]), p["wtr_miss"] * np.ones((5, 1)))
    return p


def test_a_perfect_regressor_extrapolates_well():
    r = read(lambda s: product(SHARP, SMOOTH, 0.4, s), lambda s: dim(product(SHARP, SHARP, 0.0, s), 0.0, 1.0))["6_by_efficiency"]
    assert r["says"] == "well" and r["worse_than_rest"] == "not shown"
    assert r["OD"]["q3"]["iteration_5"]["low"]["relative_error"]["mean"] < 1e-9


def test_a_regressor_that_fails_at_low_efficiency_is_recognized():
    r = read(lambda s: product(SHARP, SMOOTH, 0.4, s),
             lambda s: dim(product(SHARP, SHARP, 0.0, s), 0.1, 0.1 + 0.01 * W.SEEDS.index(s) if s in W.SEEDS else 0.1))
    r = r["6_by_efficiency"]
    x = r["OD"]["q3"]["iteration_1"]
    assert abs(x["low"]["rms_error"]["mean"] / x["low"]["rms_true_change"]["mean"] - 0.89) < 1e-6
    assert r["says"] == "poorly" and r["worse_than_rest"] == "yes"
    assert abs(x["low"]["recovered"]["mean"] - 0.11) < 1e-6 and abs(x["low"]["relative_error"]["mean"] - 0.89) < 1e-6
    assert x["rest"]["relative_error"]["mean"] < 1e-9
    assert abs(sum(c["missed_weight"] for c in x["classes"] if c) - 1) < 1e-3
    whole = np.sum([c["net_percent"] for c in x["classes"] if c], axis=0)
    assert np.allclose(whole, x["low"]["net_percent"], atol=1e-3)


def test_a_class_where_the_truth_changes_nothing_still_counts_in_the_net_error():
    p = product(np.ones(N), SMOOTH, 0.0)
    x = W.by_efficiency(W.one(p), 0, 0.0, 1.01)
    want = np.bincount(CELL, W.one(p)["percent"] * (SMOOTH - 1), minlength=16)
    assert x["relative_error"] is None and np.allclose(x["net_percent"], want)


def test_the_first_iteration_is_the_one_judged():
    def later(s):
        p = dim(product(SHARP, SHARP, 0.0, s), 0.0, 1.0)
        p["wtpull_miss"][1:] = p["wt_miss"]  # from the second iteration on nothing is recovered
        return p
    r = read(lambda s: product(SHARP, SMOOTH, 0.4, s), later)["6_by_efficiency"]
    assert r["says"] == "well" and r["OD"]["q3"]["iteration_5"]["low"]["relative_error"]["mean"] > 0.99


def test_fine_cells_without_a_detected_event_count_in_the_first_class():
    def empty(s):
        p = product(SHARP, SHARP, 0.0, s)
        gone = (AX[1] == 0) & (AX[4] == 0)
        for k in ("n_det", "wt_det", "wtr_det"):
            p[k] = np.where(gone, 0, p[k])
        p["wtpull_det"] = np.where(gone, 0.0, p["wtpull_det"])
        return p
    r = read(lambda s: product(SHARP, SMOOTH, 0.4, s), empty)["6_by_efficiency"]
    first = r["OD"]["gibuu"]["iteration_1"]["classes"][0]
    assert first["fine_cells"] == int(((AX[1] == 0) & (AX[4] == 0)).sum())


def files(tmp, change=None):
    """A whole made-up run with its readout; ``change`` may spoil the readout."""
    q, listed = {}, {}
    for a in W.ARMS:
        for t in W.TRUTHS:
            for s in W.SEEDS:
                name = f"runs/{a}/{t}/met_{a}_{t}_s{s}.npz"
                (tmp / name).parent.mkdir(parents=True, exist_ok=True)
                p = product(SHARP, SHARP if a == "OD" else SMOOTH, 0.4, s, 1e-3)
                np.savez_compressed(tmp / name, **p)
                listed[name] = hashlib.sha256((tmp / name).read_bytes()).hexdigest()
                q[a, t, s] = W.one(p)
    def whole(z, i):
        return np.bincount(z["c"], z["percent"] * (z["pred"][i] - z["true"]), minlength=16)
    rows = [{"arm": a, "truth": t, "quantity": k, "iteration": i + 1,
             "mean": np.mean([f(q[a, t, s], i) for s in W.SEEDS], axis=0).tolist()}
            for a in W.ARMS for t in W.TRUTHS for i in range(5)
            for k, f in (("transfer", lambda z, i: z["cells"][i]), ("whole", whole))]
    d = {"provenance": {"product_sha256": listed}, "part_a": {"by_iteration": rows}}
    if change:
        change(d)
    (tmp / "readout.json").write_text(json.dumps(d))
    return ["--run", str(tmp), "--readout", str(tmp / "readout.json"), "--out", str(tmp / "out")]


def test_the_whole_read_and_its_refusals(tmp_path, capsys):
    args = files(tmp_path)
    assert W.main(args) == 0 and (tmp_path / "out/why.json.txt").exists()
    assert W.main(args) == 3  # the output folder exists: no second read into it
    d = json.loads((tmp_path / "readout.json").read_text())
    rows = d["part_a"]["by_iteration"]
    q = {(a, t, s): W.one(W.load(tmp_path / f"runs/{a}/{t}/met_{a}_{t}_s{s}.npz",
                                 d["provenance"]["product_sha256"][f"runs/{a}/{t}/met_{a}_{t}_s{s}.npz"]))
         for a in W.ARMS for t in W.TRUTHS for s in W.SEEDS}

    def says(rows):
        try:
            return W.check_against(q, {"by_iteration": rows})
        except W.Refused as e:
            return str(e)
    assert says(rows) < W.TOL
    assert "0 rows" in says([]) and "79 rows" in says(rows[1:]) and "81 rows" in says(rows + rows[:1])
    assert "40 rows" in says([{**r, "quantity": r["quantity"].replace("whole", "other")} for r in rows])
    assert "finite" in says([{**rows[0], "mean": [float("nan")] * 16}, *rows[1:]])
    assert "sixteen" in says([{**rows[0], "mean": [0.0]}, *rows[1:]])
    for k in (2, 3):  # a transfer row and a whole row
        r = json.loads(json.dumps(rows))
        r[k]["mean"][7] += 1e-3
        assert says(r) > 9e-4
    d["part_a"]["by_iteration"][3]["mean"][7] += 1e-3
    (tmp_path / "bad.json").write_text(json.dumps(d))
    capsys.readouterr()
    assert W.main([*args[:3], str(tmp_path / "bad.json"), "--out", str(tmp_path / "out2")]) == 3
    assert "differ from the readout" in capsys.readouterr().out
    d["provenance"]["product_sha256"]["runs/OD/q3/met_OD_q3_s991000.npz"] = "0" * 64
    (tmp_path / "bad2.json").write_text(json.dumps(d))
    assert W.main([*args[:3], str(tmp_path / "bad2.json"), "--out", str(tmp_path / "out3")]) == 3
    assert "not the listed file" in capsys.readouterr().out


def test_a_value_that_is_not_finite_is_refused(tmp_path):
    p = product(SHARP, SHARP, 0.4)
    p["wtpull_miss"][4, 0] = np.nan  # a fine cell with too few detected events
    np.savez(tmp_path / "p.npz", **p)
    try:
        W.load(tmp_path / "p.npz", hashlib.sha256((tmp_path / "p.npz").read_bytes()).hexdigest())
    except W.Refused as e:
        assert "finite" in str(e)
    else:
        raise AssertionError("not refused")
