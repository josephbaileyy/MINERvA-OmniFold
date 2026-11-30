"""Tests for fdbias_dcheck.py: synthetic operands only (no capture, no F1 row, no F0b row is read here).

Run: python3 -I -B -m pytest -q test_fdbias_dcheck.py
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import fdbias_dcheck as dc  # noqa: E402


def spd(rng, k=16, cond=30.0):
    Q, _ = np.linalg.qr(rng.standard_normal((k, k)))
    return (Q * np.geomspace(1.0, 1.0 / cond, k)) @ Q.T


def samples(rng, C, mean, n):
    return mean + rng.standard_normal((n, C.shape[0])) @ np.linalg.cholesky(C).T


# ------------------------------------------------------------------------------------------------ the statistic
def test_chi2_full_matches_direct_formula_and_diag_form():
    rng = np.random.default_rng(1)
    X = rng.uniform(1, 3, 16)
    E = samples(rng, spd(rng), np.zeros(16), 300)
    R = samples(rng, 0.01 * spd(rng), np.full(16, 0.02), 20)
    c = dc.chi2_full(E, R, X)
    S = np.cov(E, rowvar=False, ddof=1) / 300
    N = np.cov(R, rowvar=False, ddof=1) / 20 * np.outer(X, X)
    d = E.mean(0) - R.mean(0) * X
    assert c["chi2"] == pytest.approx(float(d @ np.linalg.solve(S + N, d)), rel=1e-12)
    assert c["chi2_diag"] == pytest.approx(float(d @ np.linalg.solve(S + np.diag(np.diag(N)), d)), rel=1e-12)
    assert 0 < c["trace_share_N"] < 1 and c["ndf"] == 16


def test_diag_form_equals_step0_consistency():
    rng = np.random.default_rng(2)
    X = rng.uniform(1, 3, 16)
    E = samples(rng, spd(rng), np.zeros(16), 300)
    R = samples(rng, 0.01 * spd(rng), np.full(16, 0.02), 20)
    ns = np.sqrt(np.diag(np.cov(R, rowvar=False, ddof=1)) / 20)
    S = np.cov(E, rowvar=False, ddof=1) / 300
    d = E.mean(0) - R.mean(0) * X
    want = float(d @ np.linalg.solve(S + np.diag((ns * X) ** 2), d))   # step 0's consistency() formula
    assert dc.chi2_full(E, R, X)["chi2_diag"] == pytest.approx(want, rel=1e-12)


def test_chi2_batch_matches_chi2_full():
    rng = np.random.default_rng(3)
    X = rng.uniform(1, 3, 16)
    Eb = np.stack([samples(rng, spd(rng), np.zeros(16), 300) for _ in range(3)])
    Rb = np.stack([samples(rng, 0.01 * spd(rng), np.zeros(16), 20) for _ in range(3)])
    got = dc.chi2_batch(Eb, Rb, X)
    for k in range(3):
        assert got[k] == pytest.approx(dc.chi2_full(Eb[k], Rb[k], X)["chi2"], rel=1e-10)


def test_boot_p_null_is_not_small_and_a_shift_is():
    rng = np.random.default_rng(4)
    X = rng.uniform(1, 3, 16)
    C_E, C_R = spd(rng), 0.02 * spd(rng)
    E = samples(rng, C_E, np.zeros(16), 300)
    R = samples(rng, C_R, np.zeros(16), 20)
    c0 = dc.chi2_full(E, R, X)["chi2"]
    p0 = dc.boot_p(E, R, X, c0, seed=11, n_boot=2000)["p_boot"]
    assert p0 > 0.01
    E2 = E + 3.0 * np.sqrt(np.diag(C_E))                                  # a large mean shift
    c2 = dc.chi2_full(E2, R, X)["chi2"]
    b2 = dc.boot_p(E2, R, X, c2, seed=11, n_boot=2000)
    assert b2["p_boot"] == pytest.approx(1 / 2001)                        # nothing in the null reaches it
    assert b2["null_max"] < c2


def test_boot_p_is_centred_on_each_sample():
    rng = np.random.default_rng(5)
    X = np.ones(16)
    E = samples(rng, spd(rng), np.full(16, 5.0), 300)                     # both offset: the null must remove it
    R = samples(rng, 0.02 * spd(rng), np.full(16, -5.0), 20)
    r = dc.boot_p(E, R, X, chi2=1e9, seed=1, n_boot=500)
    assert r["null_q99"] < 1e4


def test_chi2_sf_even():
    assert dc.chi2_sf_even(26.29623, 16) == pytest.approx(0.05, abs=1e-6)
    assert dc.chi2_sf_even(0.0, 16) == 1.0


# ------------------------------------------------------------------------------------------------ the decision
def prim(ps):
    return {e: {"p_boot": p} for e, p in zip(dc.EVALS, ps)}


def test_decide():
    assert dc.decide(prim([0.5, 0.5, 0.5, 0.5]))["decision"] == "DISSOLVES"
    assert dc.decide(prim([0.01, 0.5, 0.5, 0.5]))["decision"] == "DISSOLVES"          # exactly 0.01 is not below
    d = dc.decide(prim([0.5, 0.5, 0.0099, 0.5]))
    assert d["decision"] == "PERSISTS" and d["below_threshold"] == ["ar23/minus2"]
    assert dc.decide(prim([0.5, 0.5, 0.5]))["decision"] == "INVALID"
    assert dc.decide({})["decision"] == "INVALID"
    assert dc.decide(prim([0.5, float("nan"), 0.5, 0.5]))["decision"] == "INVALID"


# ------------------------------------------------------------------------------------------------ inputs
def test_f1_rows_reads_only_the_held_out_key(tmp_path):
    t = tmp_path / "t.npz"
    a = np.arange(320.0).reshape(20, 16)
    np.savez(t, r_F1_genie_v3_g18=a, r_F1_genie_v3_ar23=a + 1)            # no build-truth key at all
    assert np.array_equal(dc.f1_rows(t, "g18"), a)
    assert np.array_equal(dc.f1_rows(t, "ar23"), a + 1)


def test_check_f1_reproduces_and_refuses():
    rng = np.random.default_rng(6)
    R = rng.normal(0.02, 0.01, (20, 16))
    rec = {"n_experiments": 20, "bias": R.mean(0).tolist(),
           "noise_sigma": np.sqrt(np.diag(np.cov(R, rowvar=False, ddof=1)) / 20).tolist()}
    assert max(dc.check_f1(R, rec).values()) <= 1e-12
    bad = dict(rec, bias=(R.mean(0) + 1e-6).tolist())
    with pytest.raises(dc.Stop, match="C-F1"):
        dc.check_f1(R, bad)
    with pytest.raises(dc.Stop, match="C-F1"):
        dc.check_f1(R[:19], rec)


def test_pinned_refuses_a_changed_input(tmp_path, monkeypatch):
    f = tmp_path / "x"
    f.write_text("x")
    monkeypatch.setitem(dc.PINS, "f1_table", (f, "0" * 64))
    with pytest.raises(dc.Stop, match="C-PIN"):
        dc.pinned("f1_table")


def fake_repo(tmp_path, decl: bytes, rv: bytes, s1: bytes) -> Path:
    fd = tmp_path / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
    (fd / "fdbias-v2-20261130").mkdir(parents=True)
    (fd / "regrade-vf-20261127").mkdir(parents=True)
    (tmp_path / "nd-unfolding").mkdir()
    (fd / "fdbias-v2-20261130/FDBIAS-DECLARATION.md").write_bytes(decl)
    (fd / "regrade-vf-20261127/regrade_vf.py").write_bytes(rv)
    (tmp_path / "nd-unfolding/s1_assemble.py").write_bytes(s1)
    return tmp_path


def run_module(repo: Path, out: Path):
    env = {"PATH": os.environ.get("PATH", ""), "FDBIAS_REPO": str(repo), "OPENBLAS_NUM_THREADS": "1"}
    return subprocess.run([sys.executable, "-I", "-B", str(HERE / "fdbias_dcheck.py"), "--out", str(out)],
                          env=env, capture_output=True, text=True, timeout=120)


def originals():
    return (dc.DECL.read_bytes(), dc.CODE_PINS["regrade_vf.py"][0].read_bytes(),
            dc.CODE_PINS["s1_assemble.py"][0].read_bytes())


def test_c_blind_refuses(tmp_path):
    d, r, s = originals()
    p = run_module(fake_repo(tmp_path, d + b"\n", r, s), tmp_path / "o.json")
    assert p.returncode != 0 and f"is not the bound declaration {dc.DECL_SHA256}" in p.stderr
    assert not (tmp_path / "o.json").exists()


@pytest.mark.parametrize("which", ["regrade_vf.py", "s1_assemble.py"])
def test_c_pin_refuses_changed_code(tmp_path, which):
    d, r, s = originals()
    if which == "regrade_vf.py":
        r += b"# x\n"
    else:
        s += b"# x\n"
    p = run_module(fake_repo(tmp_path, d, r, s), tmp_path / "o.json")
    assert p.returncode != 0 and f"is not {dc.CODE_PINS[which][1]}; refusing to import it" in p.stderr
    assert not (tmp_path / "o.json").exists()


def test_main_refuses_an_existing_out(tmp_path):
    o = tmp_path / "o.json"
    o.write_text("x")
    assert dc.main(["--out", str(o)]) == 2 and o.read_text() == "x"


def test_constants():
    assert dc.P_DECIDE == 0.01 and dc.N_BOOT == 20000 and dc.NDF == 16
    assert dc.EVALS == ("g18/minus2", "g18/all", "ar23/minus2", "ar23/all")
    assert set(dc.F1_KEY.values()) == {"r_F1_genie_v3_g18", "r_F1_genie_v3_ar23"}
