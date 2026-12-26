"""Tests of two_variable_inputs.py on made-up event-loop files. The driver's own collectors read them; where ROOT is
missing (GitHub) a small stand-in for its trees serves the same events. The five-variable files come from the
unchanged dumper's collectors, so "today's file" here has today's gaps."""
import json
import sys
from pathlib import Path
from unittest import mock

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "2d-unfolding")]
try:
    import ROOT  # noqa: F401
    HAVE_ROOT = True
except ImportError:
    sys.modules["ROOT"] = mock.MagicMock()
    HAVE_ROOT = False
import two_variable_inputs as tvi  # noqa: E402

N, N_LOST, SCALE = 6000, 40, 0.25
AX = (("eavail", "Eavail"), ("q3", "q3"), ("W", "W"))
UNIS = [u.replace(":", "_") for u in tvi.DETECTOR_BANDS]


class Tree:
    """What the collectors use of a TTree. A branch that is switched off leaves its buffer alone, as in ROOT."""
    def __init__(self, name, cols):
        self.name, self.cols, self.buf, self.on = name, cols, {}, set(cols)

    def GetName(self): return self.name
    def GetBranch(self, b): return b in self.cols
    def GetEntries(self): return len(next(iter(self.cols.values())))

    def SetBranchAddress(self, b, a):
        self.buf[b] = a
        return 0

    def SetBranchStatus(self, b, s):
        for k in (list(self.cols) if b == "*" else [b]):
            (self.on.add if s else self.on.discard)(k)

    def GetEntry(self, i):
        for b, a in self.buf.items():
            if b in self.on:
                a[0] = self.cols[b][i].item()


class File:
    def __init__(self, trees): self.trees = {k: Tree(k, v) for k, v in trees.items()}
    def Get(self, n): return self.trees.get(n)
    def Close(self): pass


def trees(shift=1.0, seed=1):
    """One event-loop file. ``shift`` moves the measured muon, as a shifted version does."""
    u2d, und = tvi.drivers()
    r = np.random.default_rng(seed)
    pt, pz = r.uniform(0.01, 3.0, N), r.uniform(1.6, 50, N)
    ok = pt / pz < 0.36
    pt[~ok] = 0.2
    sim_pt, sim_pz = pt * r.normal(1, 0.05, N) * shift, pz * r.normal(1, 0.05, N) * shift
    sig = {"MC": pt, "MC_pz": pz, "sim": sim_pt, "sim_pz": sim_pz, "sim_pass": (r.random(N) < 0.6).astype(np.uint8),
           "w_truth": r.uniform(0.5, 1.5, N), "MC_npip": np.zeros(N, np.int32)}
    sig["w_reco"] = sig["w_truth"] * r.uniform(0.9, 1.1, N)
    n_b, n_d = 500, 900
    bkg = {"sim_background": r.uniform(0.01, 3, n_b), "sim_background_pz": r.uniform(1.6, 50, n_b),
           "sim_background_pass": np.ones(n_b, np.uint8), "w_bkg": r.uniform(0, 1, n_b)}
    data = {"measured": r.uniform(0.01, 3, n_d), "measured_pz": r.uniform(1.6, 50, n_d), "measured_pass": np.ones(n_d, np.uint8)}
    lost = np.sort(np.random.default_rng(9).choice(N, N_LOST, replace=False))
    for k, (a, _) in enumerate(AX):
        ax = und.EXTRA_AXES[a]
        t = r.uniform(ax["edges"][0], ax["edges"][-1], N)
        if k:
            t[lost[::2] if k == 1 else lost[1::2]] = np.nan
        sig[ax["truth"]], sig[ax["reco"]] = t, r.uniform(ax["edges"][0], ax["edges"][-1], N)
        bkg[ax["bkg"]], data[ax["data"]] = r.uniform(0.1, 1, n_b), r.uniform(0.1, 1, n_d)
    for b in tvi.DETECTOR_BANDS:
        band, _, i = b.partition(":")
        s = f"{u2d._sanitize_band_for_branch(band)}_{i}"
        f = 1 + 0.1 * (2 * int(i) - 1) * r.random(N)
        sig[f"w_truth_{s}"], sig[f"w_reco_{s}"] = sig["w_truth"], sig["w_reco"] * f
    den = {k: v for k, v in sig.items() if k.startswith(("MC", "w_truth"))}
    return {"mc_signal_reco": sig, "mc_truth_denom": den, "mc_background": bkg, "data": data}


def five(t, npz, bkg, sentinels):
    """Today's files: the five-variable collectors; the central file also keeps the lost rows, with -9999."""
    u2d, und = tvi.drivers()
    ex = [dict(und.EXTRA_AXES[a], name=a) for a, _ in AX]
    e = [u2d.PT_EDGES, u2d.PZ_EDGES] + [x["edges"] for x in ex]
    box = (e[0][0], e[0][-1], e[1][0], e[1][-1])
    if sentinels:
        s = {k: np.where(np.isnan(v), -9999.0, v) if v.dtype.kind == "f" else v for k, v in t["mc_signal_reco"].items()}
        t = dict(t, mc_signal_reco=s)
    f = File(t)
    s = und.collect_signal_nd(f.Get("mc_signal_reco"), ex, *box, SCALE, use_weights=True)
    b = und.collect_bkg_nd(f.Get("mc_background"), ex, SCALE, *box)
    m = und.collect_data_nd(f.Get("data"), ex, *box)
    np.savez(npz, MCgen=np.column_stack([s["truth_pt"], s["truth_pz"], *s["truth_extras"]]).astype(np.float32),
             MCreco=np.column_stack([s["reco_pt"], s["reco_pz"], *s["reco_extras"]]).astype(np.float32),
             measured=np.column_stack([m[0], m[1], *m[2]]).astype(np.float32), pass_reco=s["pass_reco"], pass_truth=s["pass_truth"],
             w_truth=s["w_truth"], w_reco=s["w_reco"], flux=np.ones(14), data_pot=1.0, n_nucleons=3.0, nedges=5,
             **{f"edges_{k}": np.asarray(x, float) for k, x in enumerate(e)})
    np.savez(bkg, bkg_reco=np.column_stack([b[0], b[1], *b[2]]), bkg_w=b[3])
    return s


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Central and shifted event-loop files, today's five-variable files of both, the detector weights in both sets."""
    monkeypatch.setattr(tvi, "MISSING", N_LOST)
    monkeypatch.setattr(tvi, "ON_TOP", (N_LOST - 2, N_LOST + 2))
    t = {"cv": trees(), "up": trees(1.02)}
    for k, v in t.items():
        (tmp_path / f"{k}.root").write_text(k)
        five(v, tmp_path / f"{k}.npz", tmp_path / f"{k}_bkg.npz", k == "cv")
    monkeypatch.setattr(tvi, "open_root", lambda p: File(t[Path(p).stem]))
    monkeypatch.setattr(tvi.drivers()[0], "get_pot_scales", lambda f: (1.0, 4.0, SCALE))
    z = np.load(tmp_path / "cv.npz")
    lost = np.any(z["MCgen"] < -9000, axis=1)
    assert lost.sum() == N_LOST
    u2d, und = tvi.drivers()
    box = (u2d.PT_EDGES[0], u2d.PT_EDGES[-1], u2d.PZ_EDGES[0], u2d.PZ_EDGES[-1])
    pairs = [(f"w_truth_{u2d._sanitize_band_for_branch(b.split(':')[0])}_{b.split(':')[1]}",
              f"w_reco_{u2d._sanitize_band_for_branch(b.split(':')[0])}_{b.split(':')[1]}") for b in tvi.DETECTOR_BANDS]
    s = und.collect_signal_nd(File(t["cv"]).Get("mc_signal_reco"), [], *box, SCALE, use_weights=True, extra_wbranches=pairs)
    for d in ("old", "bank"):
        (tmp_path / d).mkdir()
    for k, u in enumerate(UNIS):
        for key, col, c in (("wt", s["extra_wt"][k], "w_truth"), ("wr", s["extra_wr"][k], "w_reco")):
            w = col.astype(np.float32)
            np.save(tmp_path / "old" / f"{u}_{key}.npy", np.where(lost, z[c], col).astype(np.float32))
            if u.startswith("GEANT"):
                np.save(tmp_path / "bank" / f"{u}_{key}.npy", w)
    return tmp_path, t, lost


def run(d, which="up", out="new", *more):
    return tvi.main(["events", "--root", str(d / f"{which}.root"), "--old-npz", str(d / f"{which}.npz"), "--old-bkg", str(d / f"{which}_bkg.npz"),
                     "--cv-npz", str(d / "cv.npz"), "--out", str(d / f"{out}.npz"), "--out-bkg", str(d / f"{out}_bkg.npz"), *more])


def spoil(path, **change):
    z = dict(np.load(path, allow_pickle=True))
    for k, f in change.items():
        z[k] = f(z[k].copy())
    np.savez(path, **z)


# ------------------------------------------------------------------ one event file

def test_the_lost_events_come_back_and_nothing_else_changes(world):
    d, t, _ = world
    assert run(d) == 0
    new, old = np.load(d / "new.npz", allow_pickle=True), np.load(d / "up.npz")
    rec = json.loads((d / "new.done").read_text())
    assert len(new["MCgen"]) - len(old["MCgen"]) == rec["on_top"] == N_LOST
    assert rec["on_top_with_a_central_event's_truth"] == N_LOST and rec["on_top_true"] == N_LOST
    assert 0 < rec["on_top_selected"] == new["pass_reco"].sum() - old["pass_reco"].sum()
    s = t["up"]["mc_signal_reco"]
    lost = np.isnan(s["MC_q3"] if "MC_q3" in s else np.zeros(N)) | np.any([np.isnan(v) for v in s.values() if v.dtype.kind == "f"], axis=0)
    assert np.array_equal(np.sort(new["MCgen"][:, 0]), np.sort(s["MC"].astype(np.float32)))     # every event of the loop is there
    assert np.isclose(new["w_truth"].sum() - old["w_truth"].sum(), SCALE * s["w_truth"][lost].sum())
    assert new["MCgen"].shape[1] == new["MCreco"].shape[1] == new["measured"].shape[1] == 2 and int(new["nedges"]) == 2
    assert np.isclose(new["denom_nd"].sum(), new["w_truth"].sum())
    assert json.loads(str(np.load(d / "new_bkg.npz")["meta"]))["npz_sha256"] == tvi.sha256(d / "new.npz")
    assert np.array_equal(np.load(d / "new_bkg.npz")["bkg_reco"], np.load(d / "up_bkg.npz")["bkg_reco"][:, :2])


def test_the_unfolding_program_reads_the_new_file(world):
    import s5c_unfold
    d, *_ = world
    assert run(d) == 0
    z, b = s5c_unfold.load_inputs(d / "new.npz"), dict(np.load(d / "new_bkg.npz"))
    assert len(z["edges"]) == 2 and z["MCgen"].shape[1] == 2
    if not hasattr(s5c_unfold, "select_variables"):       # not on main before REF-G1-139 has been read
        return
    names = s5c_unfold.file_variables(d / "new.npz")
    assert names == ("pt", "pz")
    assert s5c_unfold.select_variables(z, b, names, names)[0] is z


def test_the_central_file_comes_out_as_it_is(world):
    d, *_ = world
    assert run(d, "cv", "same") == 0
    rec, new, old = json.loads((d / "same.done").read_text()), np.load(d / "same.npz", allow_pickle=True), np.load(d / "cv.npz")
    assert rec["central"] and rec["on_top"] == 0 and rec["background_on_top"] == 0
    for k in ("MCgen", "MCreco", "measured"):
        assert np.array_equal(new[k], old[k][:, :2])
    for k in ("pass_reco", "pass_truth", "w_truth", "w_reco"):
        assert np.array_equal(new[k], old[k])


@pytest.mark.parametrize("change", [
    dict(w_reco=lambda x: np.concatenate([x[:7], [np.nextafter(x[7], 9)], x[8:]])),
    dict(w_truth=lambda x: np.concatenate([x[:-1], [x[-1] * 2]])),
    dict(pass_reco=lambda x: ~x), dict(pass_truth=lambda x: ~x),
    dict(MCgen=lambda x: x[::-1]), dict(MCreco=lambda x: np.nextafter(x, np.float32(9))),
    dict(measured=lambda x: x + 1), dict(data_pot=lambda x: x + 1), dict(edges_1=lambda x: x + 1)],
    ids=["one weight, last digit", "last weight", "selected", "true", "order", "measured muon", "data", "exposure", "edges"])
def test_a_file_that_isnt_contained_is_refused_and_nothing_written(world, change):
    d, *_ = world
    spoil(d / "up.npz", **change)
    assert run(d) == 4
    assert not list(d.glob("new*"))


def test_changed_background_or_other_data_is_refused(world):
    d, *_ = world
    spoil(d / "up_bkg.npz", bkg_w=lambda x: x[::-1])
    assert run(d) == 4
    spoil(d / "up_bkg.npz", bkg_w=lambda x: x[::-1])
    spoil(d / "cv.npz", measured=lambda x: x[::-1])
    assert run(d) == 4 and run(d, "up", "period", "--part") == 0        # a run period has its own data


def test_too_few_or_too_many_events_on_top_are_refused(world, monkeypatch):
    d, *_ = world
    monkeypatch.setattr(tvi, "ON_TOP", (N_LOST + 1, N_LOST + 9))
    assert run(d) == 4 and run(d, "up", "period", "--part") == 0
    monkeypatch.setattr(tvi, "ON_TOP", (0, N_LOST - 1))
    assert run(d, "up", "b") == 4 and run(d, "up", "c", "--part") == 4


def test_a_central_file_that_lacks_an_event_is_refused(world):
    d, *_ = world
    k = np.flatnonzero(~world[2])[3]
    spoil(d / "cv.npz", **{c: lambda x: np.delete(x, k, axis=0) for c in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco")})
    assert run(d, "cv", "same") == 4


def test_another_number_of_events_without_a_true_value_is_refused(world, monkeypatch):
    d, *_ = world
    monkeypatch.setattr(tvi, "MISSING", N_LOST - 1)
    assert run(d) == 4 and det(d) == 4


def test_a_denominator_that_lacks_the_lost_events_is_refused(world):
    d, t, _ = world
    den = t["up"]["mc_truth_denom"]
    t["up"]["mc_truth_denom"] = {k: v[:-300] for k, v in den.items()}
    assert run(d) == 4


def test_a_branch_left_out_is_noticed(world, monkeypatch):
    d, *_ = world
    for tree, names in tvi.TREES.items():
        for b in names:
            with monkeypatch.context() as m:
                m.setitem(tvi.TREES, tree, tuple(x for x in names if x != b))
                assert run(d) == 4, (tree, b)


def test_a_missing_branch_is_refused(world):
    d, t, _ = world
    del t["up"]["mc_signal_reco"]["sim_pz"]
    assert run(d) == 4


def test_going_on_after_a_stop(world):
    d, *_ = world
    assert run(d) == 0
    before = (d / "new.npz").stat().st_mtime_ns
    assert run(d) == 0 and (d / "new.npz").stat().st_mtime_ns == before
    (d / "new.done").rename(d / "x")
    with pytest.raises(SystemExit) as e:
        run(d)
    assert e.value.code == 3
    (d / "x").rename(d / "new.done")
    with open(d / "new_bkg.npz", "ab") as f:
        f.write(b"x")
    assert run(d) == 4


# ------------------------------------------------------------------ rows on top

def test_on_top_finds_exactly_the_added_rows():
    r = np.random.default_rng(3)
    old = [r.integers(0, 3, 5000), r.random(5000)]
    at = np.sort(r.choice(5000, 30, replace=False))
    at[:2], at[-1] = (0, 0), 5000
    new = [np.insert(old[0], at, 1), np.insert(old[1], at, 2 + r.random(30))]
    want = np.flatnonzero(new[1] >= 2)
    for chunk in (1, 7, 1 << 16):
        assert np.array_equal(tvi.on_top(new, old, 30, "x", chunk), want)
    with pytest.raises(tvi.Refused):
        tvi.on_top(new, old, 29, "x")
    gone = [np.delete(c, 100) for c in new]
    with pytest.raises(tvi.Refused):
        tvi.on_top(gone, old, 30, "x")


# ------------------------------------------------------------------ detector weights

def det(d, out="det"):
    return tvi.main(["detector", "--root", str(d / "cv.root"), "--cv-npz", str(d / "cv.npz"), "--old-dir", str(d / "old"), "--bank", str(d / "bank"), "--out", str(d / out)])


def test_detector_weights_change_only_for_the_lost_events(world):
    d, t, lost = world
    assert det(d) == 0
    rec = json.loads((d / "det/detector.done").read_text())["variations"]
    for u in UNIS:
        for key in ("wt", "wr"):
            new, old = np.load(d / f"det/{u}_{key}.npy"), np.load(d / f"old/{u}_{key}.npy")
            assert np.array_equal(new[~lost], old[~lost]) and new.dtype == np.float32
            assert rec[f"{u}_{key}"]["changed"] == (new[lost] != old[lost]).sum()
            assert ("older set equals the new" in rec[f"{u}_{key}"]) == u.startswith("GEANT")
            if u.startswith("GEANT"):
                assert rec[f"{u}_{key}"]["older set equals the new"] is True and np.array_equal(new, np.load(d / f"bank/{u}_{key}.npy"))
        assert rec[f"{u}_wr"]["changed"] == N_LOST and rec[f"{u}_wt"]["changed"] == 0
    band = t["cv"]["mc_signal_reco"]
    row = np.flatnonzero(np.isnan(band["MC_W"]) if "MC_W" in band else np.any([np.isnan(v) for v in band.values() if v.dtype.kind == "f"], axis=0))[0]
    name = next(k for k in band if k.startswith("w_reco_Minos") and k.endswith("_0"))
    assert np.float32(band[name][row] * SCALE) in np.load(d / "det/MinosEfficiency_0_wr.npy")[lost]


def test_an_older_set_that_differs_is_reported(world):
    d, *_ = world
    p = d / "bank/GEANT_Pion_1_wr.npy"
    np.save(p, np.load(p)[::-1])
    assert det(d) == 0
    rec = json.loads((d / "det/detector.done").read_text())["variations"]
    assert [k for k, v in rec.items() if v.get("older set equals the new") is False] == ["GEANT_Pion_1_wr"]


def test_detector_weights_that_differ_elsewhere_or_arent_numbers_are_refused(world):
    d, t, lost = world
    p = d / "old/GEANT_Proton_0_wr.npy"
    w = np.load(p)
    w[np.flatnonzero(~lost)[5]] *= 2
    np.save(p, w)
    assert det(d) == 4 and not list((d / "det").glob("*"))
    w[np.flatnonzero(~lost)[5]] /= 2
    np.save(p, w)
    s = t["cv"]["mc_signal_reco"]
    row = np.flatnonzero(np.any([np.isnan(v) for v in s.values() if v.dtype.kind == "f"], axis=0))[0]
    s[next(k for k in s if k.startswith("w_reco_Minos"))][row] = np.nan
    assert det(d, "det2") == 4


def test_detector_weights_from_another_event_file_are_refused(world):
    d, *_ = world
    spoil(d / "cv.npz", w_reco=lambda x: x * 1.01)
    assert det(d) == 4


# ------------------------------------------------------------------ the check of the weights

def test_the_check_of_the_weights(world):
    d, _, lost = world
    z = np.load(d / "cv.npz")
    base = {"wt": z["w_truth"].astype(np.float32), "wr": z["w_reco"].astype(np.float32)}
    rows = np.flatnonzero(lost)
    for u, f, g in (("good_0", 1.3, 1.3), ("kept_0", 1.3, 1.0)):
        for key, w in base.items():
            np.save(d / f"bank/{u}_{key}.npy", np.where(lost, w * g, w * f).astype(np.float32))
    for key, w in base.items():
        x = (w * 1.3).astype(np.float32)
        x[rows[:3]], x[rows[3]], x[rows[4:6]] = np.nan, -1, 0
        x[np.flatnonzero(~lost)[0]] = np.nan                      # elsewhere: not counted
        np.save(d / f"bank/bad_0_{key}.npy", x)
    a = ["weights", "--cv-npz", str(d / "cv.npz"), "--old-dir", str(d / "old"), "--bank", str(d / "bank"), "--universes", "good_0,kept_0,bad_0,MinosEfficiency_1", "--out", str(d / "w.json")]
    assert tvi.main(a) == 0
    r = json.loads((d / "w.json").read_text())
    assert r["not_finite_or_negative"] == ["bad_0_wt", "bad_0_wr"]
    r = r["rows"]
    assert np.isclose(r["good_0_wt"]["mean_ratio"], 1.3) and np.isclose(r["good_0_wr"]["mean_ratio_of_the_others_in_the_same_bins"], 1.3)
    assert np.isclose(r["kept_0_wr"]["mean_ratio"], 1.0) and np.isclose(r["kept_0_wr"]["mean_ratio_of_the_others_in_the_same_bins"], 1.3)
    assert r["kept_0_wt"]["equal_to_central"] == N_LOST and r["good_0_wt"]["equal_to_central"] == 0
    assert (r["bad_0_wt"]["not_finite"], r["bad_0_wt"]["negative"], r["bad_0_wt"]["zero"]) == (3, 1, 2)
    assert r["MinosEfficiency_1_wr"]["equal_to_central"] == N_LOST        # only today's set has it, with the central weight


# ------------------------------------------------------------------ real ROOT files

@pytest.mark.skipif(not HAVE_ROOT, reason="needs ROOT")
def test_with_real_root_files_and_the_unchanged_dumper(tmp_path):
    """The five-variable files by s5p_input_dumps.py itself, then the new program, each as its own process."""
    import subprocess
    t = trees(1.02)
    name = tmp_path / "loop.root"
    f = ROOT.TFile(str(name), "RECREATE")
    from array import array
    for tree, cols in t.items():
        tt = ROOT.TTree(tree, tree)
        buf = {k: array({"f": "d", "u": "B", "i": "i"}[v.dtype.kind], [0]) for k, v in cols.items()}
        for k, b in buf.items():
            tt.Branch(k, b, f"{k}/{ {'d': 'D', 'B': 'b', 'i': 'I'}[b.typecode] }")
        for i in range(len(next(iter(cols.values())))):
            for k, b in buf.items():
                b[0] = cols[k][i].item()
            tt.Fill()
        tt.Write()
    ROOT.TParameter("double")("dataPOTUsed", 1.0).Write()
    ROOT.TParameter("double")("mcPOTUsed", 4.0).Write()
    u2d, _ = tvi.drivers()
    h = ROOT.TH1D("pTmu_reweightedflux_integrated", "", 14, array("d", u2d.PT_EDGES))
    for k in range(1, 15):
        h.SetBinContent(k, 1.0)
    h.Write()
    f.Close()
    five(t, tmp_path / "cv.npz", tmp_path / "cv_bkg.npz", True)
    ref = dict(np.load(tmp_path / "cv.npz"))
    ref["flux"] = u2d.load_flux_bins(str(name), "pTmu_reweightedflux_integrated", u2d.PT_EDGES)[0]
    np.savez(tmp_path / "cv.npz", **ref)
    go = lambda *a: subprocess.run([sys.executable, "-B", *map(str, a)], capture_output=True, text=True)     # noqa: E731
    r = go(HERE.parent / "s5p_input_dumps.py", "lateral", "--omnifile", name, "--cv-npz", tmp_path / "cv.npz", "--mcfile", name,
           "--out", tmp_path / "old.npz", "--out-bkg", tmp_path / "old_bkg.npz")
    assert r.returncode == 0, r.stderr[-800:]
    code = f"import two_variable_inputs as t, sys; t.MISSING={N_LOST}; t.ON_TOP=({N_LOST},{N_LOST}); sys.exit(t.main(sys.argv[1:]))"
    r = subprocess.run([sys.executable, "-B", "-c", code, "events", *map(str, (
        "--root", name, "--old-npz", tmp_path / "old.npz", "--old-bkg", tmp_path / "old_bkg.npz", "--cv-npz", tmp_path / "cv.npz",
        "--out", tmp_path / "new.npz", "--out-bkg", tmp_path / "new_bkg.npz"))], capture_output=True, text=True, cwd=HERE)
    assert r.returncode == 0, r.stdout[-400:] + r.stderr[-800:]
    assert json.loads((tmp_path / "new.done").read_text())["on_top"] == N_LOST
