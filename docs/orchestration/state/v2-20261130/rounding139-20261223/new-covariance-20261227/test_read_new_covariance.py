"""Made-up new covariances only: the program must give the right number for each, and stop where it should."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

import read_new_covariance as r

REPO = Path(os.environ.get("NOTE_REPO") or Path(__file__).resolve().parents[6])
RECORD = json.loads((REPO / r.RECORD[0]).read_bytes())
WAS = np.array(RECORD["readings"]["over_reported_sd"]["per_cell"])


def old():
    with np.load(REPO / r.BLOCK[0]) as z:
        return z["f"].copy(), z[r.TOTAL].copy()


def go(tmp, f, C, key=r.TOTAL, sha=None, extra=()):
    p = tmp / "new.npz"
    np.savez(p, **{"f": f, key: C})
    r.main(["--covariance", str(p), "--sha256", sha or r.digest(p.read_bytes()), "--out", str(tmp / "o.json"), "--repo", str(REPO), *extra])
    return json.loads((tmp / "o.json").read_text())["over_reported_sd"]


def test_same_covariance_gives_the_record(tmp_path):
    o = go(tmp_path, *old())
    for k in o:
        assert np.allclose(o[k]["per_cell"], WAS, rtol=1e-12) and o[k]["cell"] == "R08" and abs(o[k]["max"] - 0.03936599710003606) < 1e-15


def test_each_cell_uses_its_own_new_variance(tmp_path):
    f, C = old()
    s = 1 + np.arange(16) / 10
    o = go(tmp_path, f, C * np.outer(s, s))
    assert np.allclose(o["new_covariance"]["per_cell"], WAS / s, rtol=1e-12) and np.allclose(o["version_2_before"]["per_cell"], WAS, rtol=1e-12)
    assert o["new_covariance"]["max"] == max(o["new_covariance"]["per_cell"]) and o["new_covariance"]["cell"] == f"R{int((WAS / s).argmax()):02d}"
    assert np.isclose(o["new_covariance"]["median"], np.median(WAS / s))


def test_another_key(tmp_path):
    f, C = old()
    assert np.allclose(go(tmp_path, f, 4 * C, "C_new", extra=("--key", "C_new"))["new_covariance"]["per_cell"], WAS / 2)


@pytest.mark.parametrize("what,why", [("f", "other cross sections"), ("sha", "another sha256"), ("key", "has no C_total"), ("nan", "not finite"),
                                      ("negative", "not positive"), ("asymmetric", "not symmetric"), ("shape", "another shape")])
def test_stops(tmp_path, what, why):
    f, C = old()
    key, sha = r.TOTAL, None
    if what == "f": f[3] *= 1 + 1e-9
    if what == "sha": sha = "0" * 64
    if what == "key": key = "C_other"
    if what == "nan": C[2, 5] = C[5, 2] = np.nan
    if what == "negative": C[4, 4] *= -1
    if what == "asymmetric": C[1, 2] *= 1.01
    if what == "shape": C = C[:15, :15]
    with pytest.raises(SystemExit, match=f"STOP.*{why}"):
        go(tmp_path, f, C, key, sha)
    assert not (tmp_path / "o.json").exists()
