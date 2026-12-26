"""Tests of the comparison programs on made-up events. No ROOT and no training: those run in the trial (madeup.py)."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import compare  # noqa: E402
import madeup  # noqa: E402
import make_sim  # noqa: E402
import programs  # noqa: E402
import same_output  # noqa: E402

ST = json.loads((HERE / "settings.json").read_text())
CELLS = np.arange(205)


@pytest.fixture(scope="module")
def sim():
    ev, bk = madeup.events(60000)
    ev["pass_truth"][:500] = False                       # rows outside the true phase space
    ev["pass_reco"][:500] = False
    ev["MCreco"][np.flatnonzero(ev["pass_reco"])[:300], 1] = 59.8        # a shift of 1% carries these out of the window
    cfg = dict(ST["sim"], n_mc=20000)
    return ev, bk, cfg, *make_sim.build(ev, bk, cfg)


# ------------------------------------------------------------------ the simulated files

def test_real_data_cannot_be_read(tmp_path):
    p = tmp_path / "e.npz"
    np.savez(p, MCgen=np.ones(3), measured=np.ones(3), extra=np.ones(3))
    z = make_sim.Named(p, ["MCgen"])
    assert z["MCgen"].sum() == 3
    for k in ("measured", "extra"):
        with pytest.raises(KeyError):
            z[k]
    with pytest.raises(ValueError):
        make_sim.Named(p, ["MCgen", "measured"])
    for f in ST["inputs"].values():
        assert not set(f["read"]) & set(make_sim.FORBIDDEN)


def test_the_two_samples_never_share_an_event():
    a, b = make_sim.two_samples(1000, 480, np.random.default_rng(1))
    assert a.size == b.size == 480 and not set(a) & set(b)
    with pytest.raises(ValueError):
        make_sim.two_samples(1000, 501, np.random.default_rng(1))


def test_shifted_coordinates_round_back():
    x = madeup.kinematics(5000, np.random.default_rng(2))
    d = make_sim.as_doubles(x, np.random.default_rng(3))
    assert np.array_equal(d.astype(np.float32), x) and np.mean(d != x) > 0.9


def test_trees_and_files_hold_the_same_events(sim):
    ev, bk, cfg, trees, files, pot, info = sim
    for name in ("cv", "momentum"):
        t, (f, b) = trees[name], files[name]
        s = t["mc_signal_reco"]
        assert np.array_equal(np.column_stack([s["MC"], s["MC_pz"]]).astype(np.float32), f["MCgen"][:, :2])
        assert np.array_equal(np.column_stack([s["sim"], s["sim_pz"]]).astype(np.float32), f["MCreco"][:, :2])
        assert np.array_equal(s["sim_pass"].astype(bool), f["pass_reco"])
        assert np.allclose(s["w_truth"] * cfg["pot_scale"], f["w_truth"], rtol=1e-14)
        assert np.allclose(s["w_reco"] * cfg["pot_scale"], f["w_reco"], rtol=1e-14)
        d = t["data"]
        assert np.array_equal(np.column_stack([d["measured"], d["measured_pz"]]).astype(np.float32),
                              f["measured"][:, :2])
        k = t["mc_background"]
        assert np.array_equal(np.column_stack([k["sim_background"], k["sim_background_pz"]]).astype(np.float32),
                              b["bkg_reco"][:, :2])
        assert np.allclose(k["w_bkg"] * cfg["pot_scale"], b["bkg_w"], rtol=1e-14)
        assert f["pass_truth"].all() and np.isnan(f["measured_weights"]).all()
    assert info["mc_rows"] <= 20000 and abs(info["share"] - 20000 / 59500) < 1e-12


def test_the_pseudo_data_carry_the_changed_truth(sim):
    ev, bk, cfg, trees, files, pot, info = sim
    f = files["cv"][0]
    expected = f["w_reco"][f["pass_reco"]].sum()
    change = make_sim.truth_factor(f["MCgen"][:, 0].astype(float), f["MCgen"][:, 1].astype(float), cfg["truth_change"])
    drawn = info["pseudo_data_events"] - info["drawn_background"]
    want = (f["w_reco"] * change)[f["pass_reco"]].sum()
    assert abs(drawn - want) < 5 * np.sqrt(want) and abs(want / expected - 1) > 0.05
    source = {tuple(v) for v in bk["bkg_reco"].tolist()}
    found = sum(tuple(v) in source for v in f["measured"].tolist())
    assert info["drawn_background"] > 50 and found == info["drawn_background"]


def test_momentum_variation_moves_reco_only(sim):
    *_, trees, files, pot, info = sim
    a, b = files["cv"][0], files["momentum"][0]
    both = a["pass_reco"] & b["pass_reco"]
    assert np.allclose(b["MCreco"][both, :2] / a["MCreco"][both, :2], 1.01, rtol=1e-6)
    assert np.array_equal(a["MCreco"][both, 2:], b["MCreco"][both, 2:])
    assert np.array_equal(a["MCgen"], b["MCgen"]) and np.array_equal(a["measured"], b["measured"])
    assert (a["pass_reco"] & ~b["pass_reco"]).any()
    stored = {tuple(v[2:]): v[:2] for v in files["cv"][1]["bkg_reco"].tolist()}
    moved = files["momentum"][1]["bkg_reco"].tolist()
    assert len(moved) > 100
    for v in moved:
        assert np.allclose(np.array(v[:2]) / stored[tuple(v[2:])], 1.01, rtol=1e-6)


def test_weight_variation_is_the_same_in_both_forms(sim):
    ev, bk, cfg, trees, files, pot, info = sim
    s, w, f = trees["cv"]["mc_signal_reco"], files["weight"], files["cv"][0]
    assert np.allclose(s["w_truth_TOYV_0"] * cfg["pot_scale"], w["wt"], rtol=6e-8)
    assert np.allclose(s["w_reco_TOYV_0"] * cfg["pot_scale"], w["wr"], rtol=6e-8)
    assert np.allclose(trees["cv"]["mc_background"]["w_bkg_TOYV_0"] * cfg["pot_scale"], w["bkgw"], rtol=6e-8)
    assert {w[k].dtype for k in ("wt", "wr", "bkgw")} == {np.dtype(np.float32)}      # as s5p_input_dumps stores them
    assert np.abs(w["wt"] / f["w_truth"] - 1).max() > 0.1
    e = [f[f"edges_{i}"] for i in range(5)]
    assert np.allclose(np.histogramdd(f["MCgen"], bins=e, weights=s["w_truth_TOYV_0"] * cfg["pot_scale"])[0],
                       w["denom_nd"], rtol=1e-12)


def test_events_without_a_true_value_are_counted_in_their_bins():
    gen = np.array([[0.05, 1.7, 1, 1, 1], [0.05, 1.8, 1, 1, -9999], [0.05, 1.9, -9999, 1, 1], [0.1, 1.7, 1, 1, 1],
                    [0.1, 1.8, 1, 1, -9999]], np.float32)
    edges = [np.asarray(e, float) for e in madeup.EDGES]
    p_t, p_r, w = np.array([1, 1, 1, 1, 0], bool), np.array([1, 0, 1, 1, 1], bool), np.array([5.0, 2.0, 1.0, 4.0, 9.0])
    o = make_sim.without_a_true_value(gen, p_t, p_r, w, edges)
    assert (o["events"], o["selected"], o["share_of_all"]) == (2, 1, 0.25)
    assert o["share_per_bin"][0] == 3 / 8 and sum(o["share_per_bin"]) == 3 / 8 and len(o["share_per_bin"]) == 224


def test_the_whole_file_is_counted_not_the_sample(sim):
    ev, *_, info = sim
    lost = (ev["MCgen"][:, 4] < -9000) & ev["pass_truth"]
    assert info["without_a_true_value"]["events"] == lost.sum() > 0


def test_events_outside_the_true_phase_space_are_left_out_and_counted():
    ev, bk = madeup.events(3000)
    out = np.flatnonzero(ev["pass_reco"])[:40]
    ev["pass_truth"][out] = False
    marks = {tuple(v) for v in ev["MCgen"][out].tolist()}
    *_, files, pot, info = make_sim.build(ev, bk, dict(ST["sim"], n_mc=1480))
    assert info["left_out_selected_but_outside_the_true_phase_space"] == 40
    assert not marks & {tuple(v) for v in files["cv"][0]["MCgen"].tolist()}


@pytest.mark.parametrize("what", ["events", "nucleons", "edges", "exists"])
def test_wrong_inputs_stop_before_anything_is_written(tmp_path, what, capsys):
    ev, bk = madeup.events(3000)
    if what == "nucleons":
        ev["n_nucleons"] = 3.2e30
    if what == "edges":
        ev["edges_0"] = np.array([0, 0.075, *ev["edges_0"][2:]])
    np.savez(tmp_path / "e.npz", **ev)
    np.savez(tmp_path / "b.npz", **bk)
    st = copy.deepcopy(ST)
    st["inputs"]["events"]["sha256"] = "0" * 64 if what == "events" else make_sim.sha256(tmp_path / "e.npz")
    st["inputs"]["background"]["sha256"] = make_sim.sha256(tmp_path / "b.npz")
    (tmp_path / "s.json").write_text(json.dumps(st))
    out = tmp_path / "sim"
    if what == "exists":
        out.mkdir()
    rc = make_sim.main(["--settings", str(tmp_path / "s.json"), "--events", str(tmp_path / "e.npz"),
                        "--background", str(tmp_path / "b.npz"), "--out", str(out)])
    assert rc == (3 if what == "exists" else 4)
    assert (list(out.iterdir()) == []) if what == "exists" else not out.exists()
    word = {"events": "declared file", "nucleons": "nucleons", "edges": "bins", "exists": "exists"}[what]
    assert word in capsys.readouterr().err


# ------------------------------------------------------------------ the runs

def test_settings_name_the_files_of_this_checkout():
    for c in ST["code"].values():
        assert programs.sha256(HERE.parents[1] / c["path"]) == c["sha256"]


def test_commands_are_octobers():
    d = programs.command(ST["runs"]["D_boot1"], ST, Path("/r"), Path("/s"), Path("/o"))
    j = " ".join(d)
    for part in ("--omnifile /s/cv.root", "--iters 5 --use-weights --estimator lgbm --seed 42", "--branch-select all",
                 "--bkg-mode negweight-refined", "--refine-n-estimators 400 --refine-num-leaves 31",
                 "--bootstrap-seed 1 --bootstrap-streams three"):
        assert part in j
    g = programs.command(ST["runs"]["G_weight"], ST, Path("/r"), Path("/s"), Path("/o"))
    assert g[g.index("--axes") + 1] == "" and g[g.index("--universe") + 1] == "TOYV:0"
    m = programs.command(ST["runs"]["D_momentum"], ST, Path("/r"), Path("/s"), Path("/o"))
    assert "/s/momentum.root" in m
    with pytest.raises(ValueError):
        programs.command({"prog": "G", "seed": 42, "boot": 1}, ST, Path("/r"), Path("/s"), Path("/o"))


def test_the_list_of_runs():
    r = ST["runs"]
    assert len(r) == 26
    assert all(v["refine"] == [100, 8] for k, v in r.items() if k.startswith("D_small"))
    assert all(v["refine"] == [400, 31] for k, v in r.items() if v["prog"] == "D" and not k.startswith("D_small"))
    assert all(v["shift"] == 100 + v["boot"] for v in r.values() if v["prog"] == "F" and "boot" in v)
    assert ST["unfold"]["variables"] == ["pt", "pz"] and ST["unfold"]["iters"] == 5
    assert ST["limits"]["exact"] == 1e-8 and ST["limits"]["seed_factor"] == 1.5
    assert ST["limits"]["shift_factor"] == 3 and ST["limits"]["lost_events"] == 0.01


def test_every_thread_limit_is_set():
    e = programs.thread_env("3")
    assert e["OMP_NUM_THREADS"] == e["LOKY_MAX_CPU_COUNT"] == "3" and e["OMP_WAIT_POLICY"] == "passive"


def test_changed_simulated_files_are_refused(tmp_path):
    (tmp_path / "s.json").write_text("{}")
    (tmp_path / "x.npz").write_bytes(b"abc")
    info = {"settings_sha256": programs.sha256(tmp_path / "s.json"), "sha256": {"x.npz": programs.sha256(tmp_path / "x.npz")}}
    (tmp_path / "sim.json").write_text(json.dumps(info))
    assert programs.sim_problem(tmp_path, tmp_path / "s.json") is None
    (tmp_path / "x.npz").write_bytes(b"abd")
    assert programs.sim_problem(tmp_path, tmp_path / "s.json") == "x.npz has changed"
    (tmp_path / "s.json").write_text("{ }")
    assert "other settings" in programs.sim_problem(tmp_path, tmp_path / "s.json")


# ------------------------------------------------------------------ the comparison

def outputs(shift_f=0.0, spread=0.01, general=0.0):
    r, base = np.random.default_rng(5), np.linspace(1, 9, 224)
    x, noise = {}, {}
    for n, run in ST["runs"].items():
        small = n.startswith("D_small") or run["prog"] == "G"
        kind = (run.get("vary"), run.get("boot"))
        if small:
            key = ("small", kind, run["seed"])
        else:
            key = (n,)
        z = noise.setdefault(key, r.normal(0, spread, 224))
        v = base * (1 + z)
        if run["prog"] == "G":
            v = v * (1 + general)
        if run["prog"] == "F":
            v = v * (1 + shift_f)
        x[n] = v.tolist()
    return x


BIG = 0.2 * np.linspace(1, 9, 224)[CELLS]                 # a fifth of the cross section: training is small against it


def test_same_programs_give_same():
    out = compare.compare_all(outputs(), ST, CELLS, BIG)
    assert out["controls"]["ok"] and out["statement"]["general"] == "same"
    assert set(out["statement"]["five_d"].values()) == {"same within the limits"}
    c = out["five_d"]["central"]
    assert c["pairs"] == 16 and c["limit"] == pytest.approx(1.5 * out["seed_scale"]["mean_abs"])
    r = out["seed_scale"]["common_shift"]
    assert [out["five_d"][k]["common_limit"] / r for k in ("central", "weight", "momentum")] == pytest.approx([1.5, 3, 3])
    b = out["seed_scale"]["bootstrap"]
    assert b["mean_abs"] / out["seed_scale"]["mean_abs"] == pytest.approx(b["common_shift"] / r)
    assert out["five_d"]["bootstrap"]["common_limit"] == pytest.approx(3 / 2 ** 0.5 * b["common_shift"])
    assert out["five_d"]["bootstrap"]["limit"] == pytest.approx(1.5 * b["mean_abs"]) != c["limit"]
    assert len(out["seed_scale"]["pairs"]) == 6 and "over_stat" in out["seed_scale"]["pairs"][0]


def test_a_common_shift_is_found():
    """0.8% in every bin hides in the mean absolute difference of seeds that scatter by 1% per bin."""
    for sign in (1, -1):
        out = compare.compare_all(outputs(shift_f=0.008 * sign), ST, CELLS, BIG)
        for c in out["five_d"].values():
            assert c["mean_abs_of_pairs"] <= c["limit"] and abs(c["common_shift"]) > c["common_limit"] and not c["ok"]
            assert c["verdict"].startswith("not the same, but small")


def test_scatter_without_a_common_shift_is_found():
    x, wiggle = outputs(), 1 + 0.04 * np.where(np.arange(224) % 2, 1, -1)
    for n, run in ST["runs"].items():
        if run["prog"] == "F":
            x[n] = (np.array(x[n]) * wiggle).tolist()
    c = compare.compare_all(x, ST, CELLS, BIG)["five_d"]["central"]
    assert c["mean_abs_of_pairs"] > c["limit"] and abs(c["common_shift"]) <= c["common_limit"] and not c["ok"]


def test_a_bin_without_events_in_a_replica():
    x = outputs()
    x["D_boot1"][17] = x["F_boot1"][17] = x["D_boot1_s43"][17] = 0.0
    r = compare.compare_all(x, ST, CELLS, BIG)["five_d"]
    assert r["bootstrap"]["left out, no event drawn"] == ["pT bin 2, p_par bin 2"] and r["bootstrap"]["ok"]
    y = {k: [v for i, v in enumerate(z) if i != 17] + [1.0] for k, z in x.items()}
    want = compare.compare_all(y, ST, CELLS[:204], np.delete(BIG, 17))["five_d"]["bootstrap"]
    assert r["bootstrap"]["mean_abs_of_pairs"] == pytest.approx(want["mean_abs_of_pairs"])
    assert r["bootstrap"]["mean_over_pairs"]["over_stat"]["mean"] == pytest.approx(want["mean_over_pairs"]["over_stat"]["mean"])
    y = outputs()
    y["F_boot1"][17] = 0.0                                                   # zero in the 5D program alone is a difference
    assert compare.compare_all(y, ST, CELLS, BIG)["five_d"]["bootstrap"]["mean_over_pairs"]["largest"] < -0.4
    y["F_boot1"][17], y["D_boot1"][17] = 1.0, 0.0
    with pytest.raises(RuntimeError, match="zero"):
        compare.compare_all(y, ST, CELLS, BIG)
    for i in range(20, 25):
        x["D_boot2"][i] = x["F_boot2"][i] = x["D_boot2_s43"][i] = 0.0
    with pytest.raises(RuntimeError, match="6 reported bins"):
        compare.compare_all(x, ST, CELLS, BIG)


def test_the_common_shift_of_seeds():
    a = np.linspace(1, 9, 224)
    assert compare.shift_scale([a, a * 1.02], CELLS) == pytest.approx(0.02)
    wiggle = a * (1 + 0.02 * np.where(np.arange(224) % 2, 1, -1))
    assert compare.shift_scale([a, wiggle], np.arange(224)) == pytest.approx(0, abs=1e-12)     # scatter is no common shift
    assert compare.shift_scale([a, a, a * 1.02], CELLS) == pytest.approx(0.02 * (2 / 3) ** 0.5)


def test_the_exact_limit_is_per_bin():
    x = outputs()
    x["G_s42"][17] *= 1 + 3e-8
    out = compare.compare_all(x, ST, CELLS)
    g = out["general"]["central"]
    assert not g["ok"] and g["largest_in"] == "pT bin 2, p_par bin 2" and out["statement"]["general"].startswith("not")
    x = outputs()
    x["G_s42"][17] *= 1 + 3e-9
    assert compare.compare_all(x, ST, CELLS)["general"]["central"]["ok"]


def test_the_outcomes_for_the_5d_program():
    x = outputs(shift_f=0.03)
    base = np.mean([np.array(x[f"D_s{s}"])[CELLS] for s in (42, 43, 44, 45)], axis=0)
    word = lambda s: compare.compare_all(x, ST, CELLS, None if s is None else s * base)["statement"]["five_d"]["central"]  # noqa: E731
    assert word(np.full(205, 0.5)).startswith("not the same, but small")
    assert word(np.full(205, 0.05)) == "different"
    s = np.full(205, 0.5)
    s[9] = 0.01                                                              # one bin alone is large
    assert word(s) == "different"
    x = outputs()                                                            # like another seed: both sizes must be small too
    assert word(np.full(205, 0.5)) == "same within the limits"
    s[9] = 0.001
    assert word(s).startswith("like another seed, but not small")
    assert word(np.full(205, 0.02)).startswith("like another seed, but not small")
    assert word(None) == "not judged: statistical uncertainty not given"


def test_lost_events_against_the_statistical_uncertainty():
    x = {f"D_s{s}": np.full(224, 2.0).tolist() for s in (42, 43, 44, 45)}
    share = np.zeros(224)
    share[17] = 4e-4
    info = {"events": 7, "selected": 3, "share_of_all": 1e-5, "share_per_bin": share.tolist()}
    a = compare.lost_events(info, x, CELLS, np.full(205, 0.1), 0.01)          # 0.05 of the cross section
    assert a["ok"] and a["per_bin"]["over_stat"]["largest"] == pytest.approx(0.008) and a["events"] == 7
    assert a["per_bin"]["over_stat"]["largest_in"] == "pT bin 2, p_par bin 2"
    assert not compare.lost_events(info, x, CELLS, np.full(205, 0.07), 0.01)["ok"]
    with pytest.raises(RuntimeError):
        compare.lost_events(dict(info, share_per_bin=[0.0]), x, CELLS, np.full(205, 0.1), 0.01)


def test_failed_controls_void_everything():
    x = outputs()
    x["D_small_s43"] = x["D_small_s42"]
    assert compare.compare_all(x, ST, CELLS)["statement"] == "the controls failed: no comparison counts"
    x = outputs()
    x["D_small_s42_again"][3] *= 1.001
    assert compare.compare_all(x, ST, CELLS)["statement"] == "the controls failed: no comparison counts"


def test_bad_outputs_stop():
    ok = list(np.ones(224))
    for bad in (ok[:-1], [float("nan")] + ok[1:], [0.0] + ok[1:]):
        with pytest.raises(RuntimeError):
            compare.rel(bad, ok, CELLS)


def test_other_settings_are_refused(tmp_path):
    p = tmp_path / "a.json"
    p.write_text(json.dumps({"schema": "one-program-run/1", "settings_sha256": "x", "xsec": [1.0]}))
    assert compare.load(p, "x") == [1.0]
    with pytest.raises(RuntimeError):
        compare.load(p, "y")


def test_reported_bins_without_events_are_left_out_and_named():
    n = np.full(224, 9)
    n[[17, 220]] = 0
    used, empty = compare.with_events(CELLS, n, 5)
    assert used.size == 204 and 17 not in used and empty == ["pT bin 2, p_par bin 2"]
    n[:6] = 0
    with pytest.raises(RuntimeError, match="7 reported bins"):
        compare.with_events(CELLS, n, 5)


def test_compare_all_from_files(tmp_path, capsys):
    (tmp_path / "runs").mkdir()
    cells = compare.reported(ST)
    x = outputs()
    err = np.linspace(0.01, 0.2, 205)
    names = [int(c) for c in cells]
    text = "\n".join([",".join(map(str, ["cell_id", *names]))]
                     + [",".join(map(str, [c, *row])) for c, row in zip(names, np.diag(err ** 2).tolist())]) + "\n"
    (tmp_path / "stat.csv").write_text(text)
    st = dict(ST, stat={"content_sha256": programs.sha256(tmp_path / "stat.csv")})
    (tmp_path / "s.json").write_text(json.dumps(st))
    sha = programs.sha256(tmp_path / "s.json")
    for n, v in x.items():
        v[int(cells[4])] = 0.0                                   # no simulated event there
        (tmp_path / f"runs/{n}.json").write_text(json.dumps({"schema": "one-program-run/1", "settings_sha256": sha, "xsec": v}))
    n = [5] * 224
    n[int(cells[4])] = 0
    (tmp_path / "sim.json").write_text(json.dumps({
        "settings_sha256": sha, "events_per_bin": n,
        "without_a_true_value": {"events": 1, "selected": 1, "share_of_all": 0.1, "share_per_bin": [0.1] * 224}}))
    args = ["--settings", str(tmp_path / "s.json"), "all", "--runs", str(tmp_path / "runs"), "--sim", str(tmp_path), "--stat", str(tmp_path / "stat.csv"),
            "--out", str(tmp_path / "out.json")]
    assert compare.main(args) == 0
    out = json.loads((tmp_path / "out.json").read_text())
    assert len(out["reported bins without a simulated event, left out"]) == 1
    q = np.abs(np.delete(compare.rel(np.array(x["D_weight"]) + (np.array(x["D_weight"]) == 0), x["F_weight"], cells), 4))
    got = out["five_d"]["weight"]["mean_over_pairs"]["over_stat"]
    d = np.mean([np.array(x[f"D_s{s}"])[cells] for s in (42, 43, 44, 45)], axis=0)
    assert got["mean"] == pytest.approx(np.mean(q / np.delete(err, 4) * np.delete(d, 4)))
    assert out["statement"]["general"] == "same"
    assert out["events without a true value"]["ok"] is False
    assert compare.main(args) == 3                                # never overwrites a result


def test_the_statistical_covariance_is_checked(tmp_path):
    p = tmp_path / "v.csv"
    good = "cell_id,0,5\n0,4.0,1.0\n5,1.0,9.0\n"
    for text, cells, why in ((good, [0, 5], None), (good, [0, 6], "other bins"), (good, [5, 0], "other bins"),
                             (good.replace("9.0", "-9.0"), [0, 5], "not positive"), (good.replace("\n5,", "\n6,"), [0, 5], "other bins")):
        p.write_text(text)
        sha = programs.sha256(p)
        if why is None:
            assert compare.stat_errors(p, sha, cells).tolist() == [2.0, 3.0]
            with pytest.raises(RuntimeError, match="declared"):
                compare.stat_errors(p, "0" * 64, cells)
        else:
            with pytest.raises(RuntimeError, match=why):
                compare.stat_errors(p, sha, cells)


def test_pair_ends_with_0_only_for_pass(tmp_path, capsys):
    base = np.linspace(1, 9, 224)

    def write(name, x, schema="one-program-run/1"):
        (tmp_path / name).write_text(json.dumps({"schema": schema, "settings_sha256": "s", "xsec": x}))
        return str(tmp_path / name)

    a = write("a", base.tolist())
    c = int(compare.reported(ST)[7])
    off = base.copy()
    off[c] *= 1 + 1e-6
    nan = base.copy()
    nan[c] = np.nan
    cases = [(write("same", base.tolist()), 0), (write("off", off.tolist()), 1), (write("nan", nan.tolist()), 1),
             (write("short", base[:-1].tolist()), 1), (write("schema", base.tolist(), "x"), 1), (str(tmp_path / "none"), 1)]
    for b, rc in cases:
        assert compare.main(["pair", a, b]) == rc
        assert capsys.readouterr().out.strip().endswith("PASS" if rc == 0 else "FAIL")
    zero = base.copy()
    zero[c] = 0
    z = write("zero", zero.tolist())
    n = np.full(224, 4)
    n[c] = 0
    (tmp_path / "sim.json").write_text(json.dumps({"events_per_bin": n.tolist()}))
    assert compare.main(["pair", z, z]) == 1
    assert compare.main(["pair", z, z, "--sim", str(tmp_path)]) == 0
    assert f"204 bins compared; without a simulated event: {compare.bin_name(c)}" in capsys.readouterr().out
    assert compare.main(["pair", z, z, "--sim", str(tmp_path), "--most-empty", "0"]) == 1
    capsys.readouterr()
    assert compare.main(["pair", a, cases[1][0], "--limit", "1e-5"]) == 0
    assert compare.bin_name(c) in capsys.readouterr().out


def test_madeup_files_go_through_the_maker(tmp_path):
    assert madeup.main(["--out", str(tmp_path / "m"), "--n-mc", "2000", "--seed", "8"]) == 0
    st = json.loads((tmp_path / "m/settings.json").read_text())
    assert st["sim"]["n_mc"] == 2000 and st["what"].startswith("MADE-UP")
    for k, f in st["inputs"].items():
        assert programs.sha256(tmp_path / f"m/{k}.npz") == f["sha256"]
        z = make_sim.Named(tmp_path / f"m/{k}.npz", f["read"])
        assert all(z[n] is not None for n in f["read"])


def test_events_per_bin_are_counted(sim):
    *_, files, pot, info = sim
    f = files["cv"][0]
    want = np.histogram2d(f["MCgen"][:, 0].astype(float), f["MCgen"][:, 1].astype(float),
                          bins=[f["edges_0"], f["edges_1"]])[0].ravel()
    assert np.abs(np.array(info["events_per_bin"]) - want).sum() <= 4 and sum(info["events_per_bin"]) == info["mc_rows"]


def test_the_reported_bins():
    c = compare.reported(ST)
    assert c.size == 205 and c.max() < 224


# ------------------------------------------------------------------ the bit-for-bit test

def record():
    one = lambda s: {n: {"sha256": s + n} for n in ("cross section", "event weights")}  # noqa: E731
    b = {"central": one("c"), "replica": one("r"), "weight": one("w"), "another shift": one("s"), "another seed": one("c")}
    return {"before": b, "after": {k: one(k[0]) for k in ("central", "replica", "weight")},
            "before_again": {"central": one("c")}}


def judge(rec):
    so = ST["same_output"]
    return same_output.check(rec, so["cases"], so["must_differ"], so["must_agree"])


def test_same_bytes_pass():
    ok, lines = judge(record())
    assert ok and "replica: the same bytes" in lines


@pytest.mark.parametrize("where", [("after", "replica", "event weights"), ("after", "central", "cross section"),
                                   ("before_again", "central", "event weights")])
def test_any_other_byte_fails(where):
    r = record()
    r[where[0]][where[1]][where[2]] = {"sha256": "other"}
    assert not judge(r)[0]


def test_a_blind_control_fails():
    r = record()
    r["before"]["another shift"]["event weights"] = r["before"]["central"]["event weights"]
    assert not judge(r)[0]


def test_a_missing_case_is_an_error():
    r = record()
    del r["after"]["weight"]
    with pytest.raises(KeyError):
        judge(r)
