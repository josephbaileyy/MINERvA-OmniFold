"""Tests for fdbias_d1.py: synthetic operands only. Run: python3 -I -B -m pytest -q test_fdbias_d1.py"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import fdbias_d1 as d1  # noqa: E402


def spd(rng, k=16, cond=30.0, scale=1.0):
    Q, _ = np.linalg.qr(rng.standard_normal((k, k)))
    return scale * (Q * np.geomspace(1.0, 1.0 / cond, k)) @ Q.T


def world(rng, b_L, c_L, c_F, b_F):
    """Synthetic operands with exactly these relative means (E and R recentred)."""
    X = rng.uniform(1, 3, 16)
    C_T = spd(rng, scale=0.01)
    E = rng.multivariate_normal(np.zeros(16), 0.5 * C_T, 300)
    E = E - E.mean(0) + b_L * X
    R = rng.normal(0, 0.005, (20, 16))
    R = R - R.mean(0) + b_F
    pcs = c_L * X / np.sqrt(np.diag(C_T))
    return E, X, C_T, pcs, R, c_F.reshape(1, 16)


def test_identity_and_relative_terms():
    rng = np.random.default_rng(1)
    b_L, c_L, c_F, b_F = (rng.normal(0, 0.02, 16) for _ in range(4))
    s = d1.split_terms(*world(rng, b_L, c_L, c_F, b_F))
    assert s["sum_rel"] <= 1e-12
    for k, v in (("b_L", b_L), ("c_L", c_L), ("c_F", c_F), ("b_F", b_F)):
        assert np.allclose(s["rel"][k], v, rtol=0, atol=1e-12)


def test_chi2_d_matches_direct_and_terms_use_V():
    rng = np.random.default_rng(2)
    b_L, c_L, c_F, b_F = (rng.normal(0, 0.02, 16) for _ in range(4))
    E, X, C_T, pcs, R, rc = world(rng, b_L, c_L, c_F, b_F)
    s = d1.split_terms(E, X, C_T, pcs, R, rc)
    V = np.cov(E, rowvar=False, ddof=1) / 300 + np.cov(R, rowvar=False, ddof=1) / 20 * np.outer(X, X)
    d = E.mean(0) - R.mean(0) * X
    assert s["chi2_d"] == pytest.approx(float(d @ np.linalg.solve(V, d)), rel=1e-12)
    td = (b_L - c_L) * X
    assert s["chi2"]["draw"] == pytest.approx(float(td @ np.linalg.solve(V, td)), rel=1e-10)


def test_draws_dominated_world_classifies_draws():
    rng = np.random.default_rng(3)
    c = rng.normal(0, 0.01, 16)
    s = d1.split_terms(*world(rng, c + 0.05, c, c, c))            # only LL5D's drawn mean moves
    assert s["chi2"]["draw"] > 10 * s["chi2"]["cons"] and d1.classify(s["chi2"]) == "DRAWS"


def test_construction_dominated_world_classifies_construction():
    rng = np.random.default_rng(4)
    c = rng.normal(0, 0.01, 16)
    s = d1.split_terms(*world(rng, c + 0.05, c + 0.05, c, c))     # LL5D's noise-free bias moves with its drawn mean
    assert s["chi2"]["cons"] > 10 * s["chi2"]["draw"] and d1.classify(s["chi2"]) == "CONSTRUCTION"


def test_classify_tie_goes_to_construction():
    assert d1.classify({"draw": 1.0, "cons": 1.0, "pois": 0.0}) == "CONSTRUCTION"
    assert d1.classify({"draw": 1.0000001, "cons": 1.0, "pois": 0.0}) == "DRAWS"


def test_decide():
    D, C = "DRAWS", "CONSTRUCTION"
    assert d1.decide(dict(zip(d1.EVALS, [D] * 4)))["decision"] == "A"
    assert d1.decide(dict(zip(d1.EVALS, [C] * 4)))["decision"] == "C"
    assert d1.decide(dict(zip(d1.EVALS, [D, D, D, C])))["decision"] == "MIXED"
    assert d1.decide(dict(zip(d1.EVALS[:3], [D] * 3)))["decision"] == "INVALID"
    assert d1.decide({})["decision"] == "INVALID"
    assert d1.decide(dict(zip(d1.EVALS, [D, D, D, "x"])))["decision"] == "INVALID"


def test_pinned_refuses(tmp_path, monkeypatch):
    f = tmp_path / "x"
    f.write_text("x")
    monkeypatch.setitem(d1.PINS, "f1_table", (f, "0" * 64))
    with pytest.raises(d1.Stop, match="C-PIN"):
        d1.pinned("f1_table")


def fake_repo(tmp_path, decl: bytes, rv: bytes) -> Path:
    fd = tmp_path / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
    (fd / "fdbias-v2-20261130").mkdir(parents=True)
    (fd / "regrade-vf-20261127").mkdir(parents=True)
    (fd / "fdbias-v2-20261130/FDBIAS-DECLARATION.md").write_bytes(decl)
    (fd / "regrade-vf-20261127/regrade_vf.py").write_bytes(rv)
    return tmp_path


def run_module(repo: Path, out: Path):
    env = {"PATH": os.environ.get("PATH", ""), "FDBIAS_REPO": str(repo), "OPENBLAS_NUM_THREADS": "1"}
    return subprocess.run([sys.executable, "-I", "-B", str(HERE / "fdbias_d1.py"), "--out", str(out)],
                          env=env, capture_output=True, text=True, timeout=120)


def test_c_blind_refuses(tmp_path):
    p = run_module(fake_repo(tmp_path, d1.DECL.read_bytes() + b"\n", d1.RV.read_bytes()), tmp_path / "o.json")
    assert p.returncode != 0 and f"is not the bound declaration {d1.DECL_SHA256}" in p.stderr
    assert not (tmp_path / "o.json").exists()


def test_c_pin_refuses(tmp_path):
    p = run_module(fake_repo(tmp_path, d1.DECL.read_bytes(), d1.RV.read_bytes() + b"# x\n"), tmp_path / "o.json")
    assert p.returncode != 0 and f"is not {d1.RV_SHA256}; refusing to import it" in p.stderr
    assert not (tmp_path / "o.json").exists()


def test_main_refuses_existing_out(tmp_path):
    o = tmp_path / "o.json"
    o.write_text("x")
    assert d1.main(["--out", str(o)]) == 2 and o.read_text() == "x"


def test_constants():
    assert d1.EVALS == ("g18/minus2", "g18/all", "ar23/minus2", "ar23/all")
    assert d1.SUM_REL == 1e-12 and d1.SIGMA_REL == 1e-10 and d1.DCHECK_REL == 1e-10
