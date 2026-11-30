"""Tests for fdbias_step0.py (FDBIAS-DECLARATION.md rev 1 sec. 1 and sec. 6: C-SUM, C-ORACLE, C-STOP, C-BLIND, C-PIN).

Synthetic operands only; nothing here reads a capture, F0b or F1. Run: python3 -I -B -m pytest -q test_fdbias_step0.py
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import fdbias_step0 as s0  # noqa: E402


def spd(rng, k=16, scale=1.0, cond=50.0):
    Q, _ = np.linalg.qr(rng.standard_normal((k, k)))
    lam = scale * np.geomspace(1.0, 1.0 / cond, k)
    return (Q * lam) @ Q.T


def draws(rng, C, bias, n=300):
    L = np.linalg.cholesky(C)
    return bias + rng.standard_normal((n, C.shape[0])) @ L.T


# ------------------------------------------------------------------------------------------------ C-SUM
def test_sums_equal_regrade_vf_split():
    rng = np.random.default_rng(1)
    C_base, C_add = spd(rng), 0.2 * spd(rng)
    C = C_base + C_add
    E = draws(rng, 1.3 * C_base, 0.4 * np.sqrt(np.diag(C)))
    idx = rng.integers(0, E.shape[0], size=(50, E.shape[0]))
    sp = s0.rv.split(E, C_base, C_add, idx)
    ds = s0.direction_split(E, C)
    assert abs(ds["beta"].sum() / 16 - sp["B"]) <= 1e-10 * sp["M_full"]
    assert abs(ds["phi"].sum() / 16 - sp["F"]) <= 1e-10 * sp["M_full"]
    assert np.all(np.diff(ds["lam"]) <= 0)                      # ranked descending


def test_beta_uses_the_mean_noise_and_ddof1():
    rng = np.random.default_rng(2)
    C = spd(rng)
    E = draws(rng, C, np.zeros(16), n=40)
    ds = s0.direction_split(E, C)
    lam, U = s0.rv.ranked_eig(C)
    b, S = E.mean(0), np.cov(E, rowvar=False, ddof=1)
    k = 3
    want = ((U[:, k] @ b) ** 2 - U[:, k] @ S @ U[:, k] / 40) / lam[k]
    assert ds["beta"][k] == pytest.approx(want, rel=1e-12)
    assert ds["phi"][k] == pytest.approx(U[:, k] @ S @ U[:, k] / lam[k], rel=1e-12)


def test_direction_split_refuses_bad_shapes():
    rng = np.random.default_rng(3)
    with pytest.raises(s0.Stop):
        s0.direction_split(rng.standard_normal((300, 15)), np.eye(15))
    with pytest.raises(s0.Stop):
        s0.direction_split(rng.standard_normal((1, 16)), np.eye(16))
    bad = np.eye(16)
    bad[0, 0] = -1.0
    with pytest.raises(s0.Stop):
        s0.direction_split(rng.standard_normal((300, 16)), bad)


# ------------------------------------------------------------------------------------------------ D50 / readings
def test_dset():
    beta = np.array([1.0, 5.0, -1.0, 4.0] + [0.0] * 12)          # total 9
    assert s0.dset(beta, 0.5) == [1]                              # 5 >= 4.5
    assert s0.dset(beta, 0.8) == [1, 3]                           # 9 >= 7.2
    assert s0.dset(np.array([2.0, 2.0] + [0.0] * 14), 0.5) == [0]  # exactly half reaches it
    assert s0.dset(np.array([-1.0] + [0.0] * 15), 0.5) is None
    assert s0.dset(np.zeros(16), 0.5) is None


def test_reading_classes_and_boundaries():
    phi = np.array([2.0, 1.0])                                    # den = 1
    assert s0.reading(np.array([2.0, 0.0]), phi)["class"] == "bias-dominated"        # ratio exactly 2
    assert s0.reading(np.array([1.99, 0.0]), phi)["class"] == "mixed"
    assert s0.reading(np.array([0.5, 0.0]), phi)["class"] == "scatter-dominated"     # ratio exactly 0.5
    assert s0.reading(np.array([0.51, 0.0]), phi)["class"] == "mixed"
    assert s0.reading(np.array([-1.0, 0.0]), phi)["class"] == "scatter-dominated"
    z = s0.reading(np.array([1.0]), np.array([0.7]))               # den 0
    assert z["denominator_zero"] and z["ratio"] is None and z["class"] == "bias-dominated"
    assert s0.reading(np.array([-1.0]), np.array([0.7]))["class"] == "scatter-dominated"
    r = s0.reading(np.array([1.0, 1.0]), np.array([3.0, 0.5]))      # (phi-1)+ = 2 + 0
    assert r["den"] == 2.0 and r["ratio"] == 1.0


# ------------------------------------------------------------------------------------------------ C-ORACLE
def bisect_c(E, C, C_add):
    b = E.mean(0)
    lo, hi = 0.0, 1.0
    while s0.m_full(E, C + hi * np.outer(b, b), C_add) > 1.0:
        hi *= 2.0
        assert hi < 1e30
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if s0.m_full(E, C + mid * np.outer(b, b), C_add) > 1.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def test_oracle_closed_form_matches_bisection():
    rng = np.random.default_rng(4)
    C = spd(rng)
    C_add = 0.1 * C
    E = draws(rng, 0.7 * C, 1.5 * np.sqrt(np.diag(C)))            # bias-driven excess
    o = s0.oracle(E, C, C_add)
    assert o["reachable"] and o["c"] > 0
    assert o["c"] == pytest.approx(bisect_c(E, C, C_add), rel=1e-8)
    assert o["M_full_at_c_direct"] == pytest.approx(1.0, abs=1e-9)
    assert o["M_full_0"] == pytest.approx(s0.m_full(E, C, C_add), rel=1e-14)


def test_solve_t_boundaries():
    assert s0.solve_t(2.0, 1.0, 1.0)["reachable"] is False          # t exactly 1: unreachable
    r = s0.solve_t(1.5, 1.0, 2.0)                                    # t = 0.5
    assert r["reachable"] and r["t"] == 0.5 and r["c"] == pytest.approx(0.5) and r["cq"] == pytest.approx(1.0)
    assert s0.solve_t(1.0, 1.0, 1.0) == {"reachable": True, "t": 0.0, "c": 0.0, "cq": 0.0}
    assert s0.solve_t(1.2, 0.0, 1.0)["reachable"] is False


def test_oracle_zero_when_already_at_or_below_one():
    rng = np.random.default_rng(5)
    C = spd(rng)
    E = draws(rng, 0.3 * C, np.zeros(16))
    o = s0.oracle(E, C, np.zeros((16, 16)))
    assert o["M_full_0"] < 1.0 and o["c"] == 0.0 and o["reachable"]


def test_oracle_unreachable_when_scatter_drives_the_excess():
    rng = np.random.default_rng(6)
    C = spd(rng)
    E = draws(rng, 3.0 * C, 0.05 * np.sqrt(np.diag(C)))
    o = s0.oracle(E, C, np.zeros((16, 16)))
    assert o["M_full_0"] > 1.0 and not o["reachable"] and o["c"] is None
    assert o["M_full_limit"] > 1.0


# ------------------------------------------------------------------------------------------------ (d)
def test_chi2_sf_even():
    assert s0.chi2_sf_even(0.0, 16) == 1.0
    assert s0.chi2_sf_even(26.29623, 16) == pytest.approx(0.05, abs=1e-6)       # chi2_0.95(16)
    assert s0.chi2_sf_even(2.0, 2) == pytest.approx(math.exp(-1.0), rel=1e-15)
    with pytest.raises(s0.Stop):
        s0.chi2_sf_even(1.0, 15)


def test_consistency_carries_relative_values_by_X_T():
    rng = np.random.default_rng(7)
    X_T = rng.uniform(1.0, 5.0, 16)
    b_rel = rng.normal(0, 0.05, 16)
    E = rng.standard_normal((300, 16)) * 0.01
    E = E - E.mean(0) + b_rel * X_T                               # mean error exactly b_rel * X_T
    r = s0.consistency(E, X_T, b_rel, np.full(16, 0.01))
    assert r["chi2"] == pytest.approx(0.0, abs=1e-20) and r["p"] == pytest.approx(1.0)
    r2 = s0.consistency(E, X_T, b_rel + 0.01, np.full(16, 0.01))
    assert r2["chi2"] > 0 and r2["ndf"] == 16
    E3 = rng.standard_normal((50, 16)) * 3.0 + 1.0                  # a spread comparable to N, so S/n matters
    ns = np.full(16, 0.2)
    r3 = s0.consistency(E3, X_T, b_rel, ns)
    d = E3.mean(0) - b_rel * X_T
    V = np.cov(E3, rowvar=False, ddof=1) / 50 + np.diag((ns * X_T) ** 2)
    assert r3["chi2"] == pytest.approx(float(d @ np.linalg.solve(V, d)), rel=1e-12)


# ------------------------------------------------------------------------------------------------ C-STOP
def rec(cls_d50, num=1.0, status="done"):
    return {"status": status, "split_all": {"num": num}, "D50": [0], "reading_D50": {"class": cls_d50}}


def test_go_stop_rule():
    allb = {e: rec("bias-dominated") for e in s0.EVALS}
    assert s0.go_stop(allb)["verdict"] == "GO"
    mixed = {e: rec("mixed") for e in s0.EVALS}
    assert s0.go_stop(mixed)["verdict"] == "GO"
    one = dict(allb, **{"ar23/all": rec("scatter-dominated")})
    assert s0.go_stop(one)["verdict"] == "STOP"
    neg = dict(allb, **{"g18/minus2": rec("bias-dominated", num=0.0)})
    assert s0.go_stop(neg)["verdict"] == "STOP"
    nod50 = dict(allb, **{"g18/all": {"status": "done", "split_all": {"num": 1.0}, "D50": None,
                                      "reading_D50": {"class": "none"}}})
    assert s0.go_stop(nod50)["verdict"] == "STOP"
    stopped = dict(allb, **{"g18/all": {"status": "STOP"}})
    assert s0.go_stop(stopped)["verdict"] == "STOP"
    missing = {e: rec("bias-dominated") for e in s0.EVALS[:3]}
    assert s0.go_stop(missing)["verdict"] == "STOP"


def test_scatter_dominated_input_stops_end_to_end():
    rng = np.random.default_rng(8)
    C = spd(rng)
    evals = {}
    for e in s0.EVALS:
        E = draws(rng, 2.5 * C, 0.02 * np.sqrt(np.diag(C)))
        ds = s0.direction_split(E, C)
        d50 = s0.dset(ds["beta"], 0.5)
        r = {"status": "done", "split_all": s0.reading(ds["beta"], ds["phi"]), "D50": d50}
        r["reading_D50"] = s0.reading(ds["beta"][d50], ds["phi"][d50]) if d50 else {"class": "none"}
        evals[e] = r
    assert s0.go_stop(evals)["verdict"] == "STOP"


def test_bias_dominated_input_goes_end_to_end():
    rng = np.random.default_rng(9)
    C = spd(rng)
    evals = {}
    for e in s0.EVALS:
        E = draws(rng, C, 2.0 * np.sqrt(np.diag(C)))
        ds = s0.direction_split(E, C)
        d50 = s0.dset(ds["beta"], 0.5)
        r = {"status": "done", "split_all": s0.reading(ds["beta"], ds["phi"]), "D50": d50,
             "reading_D50": s0.reading(ds["beta"][d50], ds["phi"][d50])}
        evals[e] = r
    assert all(r["reading_D50"]["class"] == "bias-dominated" for r in evals.values())
    assert s0.go_stop(evals)["verdict"] == "GO"


# ------------------------------------------------------------------------------------------------ C-BLIND / C-PIN
def fake_repo(tmp_path, decl_bytes: bytes, rv_bytes: bytes) -> Path:
    fd = tmp_path / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
    (fd / "fdbias-v2-20261130").mkdir(parents=True)
    (fd / "regrade-vf-20261127").mkdir(parents=True)
    (fd / "fdbias-v2-20261130/FDBIAS-DECLARATION.md").write_bytes(decl_bytes)
    (fd / "regrade-vf-20261127/regrade_vf.py").write_bytes(rv_bytes)
    return tmp_path


def run_module(repo: Path, out: Path):
    env = {"PATH": os.environ.get("PATH", ""), "FDBIAS_REPO": str(repo), "OPENBLAS_NUM_THREADS": "1"}
    return subprocess.run([sys.executable, "-I", "-B", str(HERE / "fdbias_step0.py"), "--out", str(out)],
                          env=env, capture_output=True, text=True, timeout=120)


def test_c_blind_refuses_another_declaration(tmp_path):
    repo = fake_repo(tmp_path, s0.DECL.read_bytes() + b"\n", (s0.RV_DIR / "regrade_vf.py").read_bytes())
    out = tmp_path / "o.json"
    p = run_module(repo, out)
    assert p.returncode != 0 and f"is not the bound declaration {s0.DECL_SHA256}" in p.stderr and not out.exists()


def test_c_pin_refuses_another_regrade_vf(tmp_path):
    repo = fake_repo(tmp_path, s0.DECL.read_bytes(), (s0.RV_DIR / "regrade_vf.py").read_bytes() + b"# x\n")
    out = tmp_path / "o.json"
    p = run_module(repo, out)
    assert p.returncode != 0 and f"is not {s0.RV_SHA256}; refusing to import it" in p.stderr
    assert "C-BLIND" not in p.stderr and not out.exists()


def test_pinned_refuses_a_changed_input(tmp_path, monkeypatch):
    f = tmp_path / "x.json"
    f.write_text("{}")
    monkeypatch.setitem(s0.PINS, "f1_readout", (f, "0" * 64))
    with pytest.raises(s0.Stop, match="C-PIN"):
        s0.pinned("f1_readout")


def test_main_refuses_an_existing_out(tmp_path):
    out = tmp_path / "o.json"
    out.write_text("x")
    assert s0.main(["--out", str(out)]) == 2
    assert out.read_text() == "x"


def test_bound_shas_are_the_merged_ones():
    assert s0._sha(s0.DECL) == s0.DECL_SHA256
    assert s0._sha(s0.RV_DIR / "regrade_vf.py") == s0.RV_SHA256
    assert s0.CELLS == [f"R{i:02d}" for i in range(16)]
    assert s0.EVALS == ("g18/minus2", "g18/all", "ar23/minus2", "ar23/all")
