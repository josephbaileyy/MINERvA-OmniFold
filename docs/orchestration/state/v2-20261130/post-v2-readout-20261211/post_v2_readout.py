#!/usr/bin/env python3
"""The post-v2 readout package: a DRAFT skeleton (POST-V2-READOUT-DECLARATION.md, 2026-12-11).

Two readouts that the director's 2026-12-11 rulings created, run on v2 ensemble members only after each class read
has a class verdict:
1. Fig. 8's band: each member summed to the 7 fine E_avail bins, and the spread taken with v2's covariance recipe
   (declaration §2). It is drawn grey and labelled "five-observable result, projected". The red refined-3D points stay
   central-only, with no chi2.
2. Per-period readouts on the run-period class (PA, PB, PC and ALL): Fig. 10's cell integrals against flux-matched
   generator predictions, and Fig. 8's projection per group (declaration §3).

This draft holds the gates and the arithmetic, tested on synthetic fixtures only. It has no real-data entry point:
`main` refuses (exit 2, nothing on stdout). Where the recipe has a function, it is called, not restated:
- `s1_assemble.mat_cov` (s1_assemble.py:125-130);
- `s1_assemble.seed_block` (:246-248);
- `s1_assemble.model_abs` (:251-252);
- `build_cresp.species_block` (build_cresp.py:108-114).

Two pieces of the recipe are inline code, so they are restated here, each with its line cited:
- C_PL,5D (fd_ct_periods.py:421-426);
- the fractional C_model,5D (build_cmodel5d.py:7).
Declaration D4 binds each restatement to a bitwise control against its source on the 16 cells before any real run.

MEASURES: nothing yet. CANNOT AUTHORIZE: a figure, a caption, note text, an adoption (the director's D7 call), or a
real-data run.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[5]
_ND = REPO / "nd-unfolding"
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import build_cresp as cr  # noqa: E402
import s1_assemble as sa  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402

RC_REFUSED = 2
EAVAIL_AXIS = 2
EAVAIL_EDGES = tuple(s1.FINE["eavail"])          # {0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100} GeV: 7 bins
BAND_LABEL = "five-observable result, projected"
INFLATION_OMITTED = "omit"
# D3 (a): a requirement on the caption, whose wording is director-note's.
CAPTION_REQUIREMENTS = ("M1-M4", "says plainly that the band leaves out the variance inflation applied to the 5D result, "
                        "and so understates the uncertainty (D3)")
GROUPS = ("PA", "PB", "PC", "ALL")
PERIODS = ("PA", "PB", "PC")
# The classes each readout reads (declaration §1). The band's covariance needs every one of them.
BAND_CLASSES = ("central", "stat set A", "seeds", "universes", "laterals", "C_resp", "run periods", "model spread")
PERIOD_CLASSES = ("run periods",)
VERDICT_FIELDS = ("class", "c_complete_file", "c_complete_sha256", "c_complete_line",
                  "c_union_file", "c_union_sha256", "c_union_line")


class Refused(Exception):
    pass


# ---------------------------------------------------------------- the class-verdict gate (declaration §1)
def _pinned_text(root: Path, rel: str, want: str) -> str:
    p = root / rel
    if p.is_symlink() or not p.is_file():
        raise Refused(f"{rel}: not a regular file")
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != want:
        raise Refused(f"{rel}: sha256 is not the pinned {want}")
    return data.decode("utf-8")


def load_verdicts(root: Path, table: dict) -> dict:
    """The committed class-verdict table: per class, its C-COMPLETE and C-UNION verdict lines, each verbatim in a
    sha256-pinned committed file. A row that does not check is refused, not skipped."""
    if table.get("schema") != "post-v2-class-verdicts/1" or not isinstance(table.get("classes"), list):
        raise Refused("class-verdict table: schema")
    out = {}
    for row in table["classes"]:
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) or not row[k] for k in VERDICT_FIELDS):
            raise Refused(f"class-verdict row lacks a field: {row!r}")
        name = row["class"]
        if name in out:
            raise Refused(f"class {name}: two rows")
        if not row["c_complete_line"].startswith(f"C-COMPLETE PASS: {name} "):
            raise Refused(f"class {name}: its C-COMPLETE line is not a PASS for this class")
        if "PASS" not in row["c_union_line"] or "FAIL" in row["c_union_line"]:
            raise Refused(f"class {name}: its C-UNION line is not a PASS")
        for f, s, line in (("c_complete_file", "c_complete_sha256", "c_complete_line"),
                           ("c_union_file", "c_union_sha256", "c_union_line")):
            text = _pinned_text(root, row[f], row[s])
            if row[line] not in text.splitlines() and f"  {row[line]}" not in text.splitlines():
                raise Refused(f"class {name}: {line} is not a line of {row[f]}")
        out[name] = row
    return out


def require_classes(verdicts: dict, needed: tuple[str, ...]) -> None:
    missing = [c for c in needed if c not in verdicts]
    if missing:
        raise Refused(f"no class verdict for: {', '.join(missing)}")


# ---------------------------------------------------------------- the E_avail projection (declaration §2.1)
def eavail_integrals(x: np.ndarray, edges: list) -> np.ndarray:
    """Cell integrals sum_f x_f vol_f over the 7 E_avail bins, summing every other axis. The grid is the file's own
    (the fine grid for xsec_flat, the union grid for union_xsec); its E_avail edges must be the fine ones."""
    if len(edges) != len(s1.AXES):
        raise Refused(f"{len(edges)} axes, not {len(s1.AXES)}")
    e = [np.asarray(v, float) for v in edges]
    if e[EAVAIL_AXIS].shape != (len(EAVAIL_EDGES),) or not np.array_equal(e[EAVAIL_AXIS], EAVAIL_EDGES):
        raise Refused("the E_avail edges are not the fine ones")
    shape = tuple(len(v) - 1 for v in e)
    x = np.asarray(x, float)
    if x.shape != (int(np.prod(shape)),) or not np.all(np.isfinite(x)):
        raise Refused(f"values of shape {x.shape} on a grid of {int(np.prod(shape))} cells, or not finite")
    vol = np.ones(shape)
    for k, v in enumerate(e):
        w = np.diff(v)
        if np.any(w <= 0):
            raise Refused(f"axis {s1.AXES[k]}: edges not increasing")
        vol = vol * w.reshape([-1 if i == k else 1 for i in range(len(shape))])
    return (x.reshape(shape) * vol).sum(axis=tuple(i for i in range(len(shape)) if i != EAVAIL_AXIS))


def eavail_density(integrals: np.ndarray) -> np.ndarray:
    """Per GeV of E_avail. Which form Fig. 8 draws is declaration D2."""
    return np.asarray(integrals, float) / np.diff(EAVAIL_EDGES)


# ---------------------------------------------------------------- the covariance blocks (declaration §2.2)
def stat_block(R: np.ndarray) -> np.ndarray:
    """s1_assemble.py:321."""
    return np.cov(np.asarray(R, float), rowvar=False, ddof=1)


def band_block(X: np.ndarray, w: np.ndarray | None = None) -> np.ndarray:
    """s1_assemble.py:329, through s1_assemble.mat_cov (:125-130)."""
    return sa.mat_cov(np.asarray(X, float), w)


def lateral_block(lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """s1_assemble.py:341: the two endpoints, mean-centred."""
    return sa.mat_cov(np.array([lo, hi], float))


def norm_block(f: np.ndarray) -> np.ndarray:
    """s1_assemble.py:343."""
    return np.outer(sa.NORM_FRACTION * f, sa.NORM_FRACTION * f)


def seed_block(means: np.ndarray) -> np.ndarray:
    """s1_assemble.py:352, through s1_assemble.seed_block (:246-248)."""
    return sa.seed_block(np.asarray(means, float))


def cresp_block(endpoints: dict) -> np.ndarray:
    """build_cresp.py:183-187: the four primary species' two-endpoint blocks, through build_cresp.species_block."""
    if set(endpoints) != set(cr.PRIMARY):
        raise Refused(f"C_resp species {sorted(endpoints)} are not {sorted(cr.PRIMARY)}")
    return sum(cr.species_block(*endpoints[s]) for s in cr.PRIMARY)


def cpl_block(x: dict, truth: dict, share: dict) -> np.ndarray:
    """RESTATED from fd_ct_periods.py:421-426 (declaration D4 binds it to a control on the 16 cells): r_P = x_P / T_P,
    g_P = r_P / sum_Y e_Y r_Y - 1, C = k sum_P e_P g_P g_P^T, k = V2 / (1 - V2), V2 = sum_P e_P^2. Absolute
    (diag(f) C diag(f)) at fd_cpl_addition.py:8."""
    if set(x) != set(PERIODS) or set(truth) != set(PERIODS) or set(share) != set(PERIODS):
        raise Refused("C_PL,5D needs PA, PB and PC")
    if abs(sum(share.values()) - 1.0) > 1e-9:
        raise Refused("exposure shares do not sum to 1")
    r = {P: np.asarray(x[P], float) / np.asarray(truth[P], float) for P in PERIODS}
    mbar = sum(share[P] * r[P] for P in PERIODS)
    g = {P: r[P] / mbar - 1.0 for P in PERIODS}
    V2 = sum(v * v for v in share.values())
    k = V2 / (1.0 - V2)
    return k * sum(share[P] * np.outer(g[P], g[P]) for P in PERIODS)


def cmodel_fractional(X: dict, X0: np.ndarray) -> np.ndarray:
    """RESTATED from build_cmodel5d.py:7 (declaration D4): s_k = X_k / X_0 - 1, C_model = sum_k s_k s_k^T."""
    X0 = np.asarray(X0, float)
    return sum(np.outer(np.asarray(v, float) / X0 - 1.0, np.asarray(v, float) / X0 - 1.0) for v in X.values())


def model_abs(f: np.ndarray, C_model: np.ndarray) -> np.ndarray:
    """s1_assemble.py:251-252."""
    return sa.model_abs(np.asarray(f, float), np.asarray(C_model, float))


def reported(blocks: dict, inflation: str | None) -> np.ndarray:
    """C_rep = C_e^infl + C_model_abs + C_resp + C_PL,5D (adopted: DECISION-20261125-joseph-v1-scope-option-i-weights-
    hydrogen.md:38; named: DECISION-20261125b-joseph-5d-unbinned-release-cinfl-naming-wording.md:24; fd_vf_addition.py:2-6).
    C_e = stat + bands + laterals + norm + seed (s1_assemble.py:353). C_e^infl = L C_e L^T (b5d_build.py:233) is
    defined on the 16 cells' eigenvalue ranks, so it has no 7-bin form. The director's D3 ruling (2026-12-11) is
    option (a): omit it ("omit"), and the caption must say that the band understates the uncertainty. Any other
    mode is refused."""
    need = ("C_e", "C_model_abs", "C_resp", "C_PL5D_abs")
    if any(k not in blocks for k in need):
        raise Refused(f"blocks missing: {[k for k in need if k not in blocks]}")
    if inflation != INFLATION_OMITTED:
        raise Refused(f"inflation mode {inflation!r}: only {INFLATION_OMITTED!r} is ruled (D3 (a))")
    return sum(np.asarray(blocks[k], float) for k in need)


# ---------------------------------------------------------------- the figure's contract (declaration §2.3)
def band_spec(f: np.ndarray, C: np.ndarray, refined3d_central: np.ndarray) -> dict:
    """What Fig. 8's v2 band draws: grey f +- sqrt(diag C), its label, and the red refined-3D points as central
    values only. It carries no chi2, p-value or significance."""
    f, C, red = (np.asarray(v, float) for v in (f, C, refined3d_central))
    n = len(EAVAIL_EDGES) - 1
    if f.shape != (n,) or C.shape != (n, n) or red.shape != (n,):
        raise Refused("band inputs are not on the 7 E_avail bins")
    if not np.allclose(C, C.T, rtol=0, atol=0) or np.any(np.diag(C) < 0):
        raise Refused("the band covariance is not symmetric with a non-negative diagonal")
    s = np.sqrt(np.diag(C))
    return {"edges_GeV": list(EAVAIL_EDGES), "band": {"lo": (f - s).tolist(), "hi": (f + s).tolist(),
            "colour": "grey", "label": BAND_LABEL}, "red_points": {"central": red.tolist(), "errors": None},
            "caption_requirements": list(CAPTION_REQUIREMENTS)}


# ---------------------------------------------------------------- per-period readouts (declaration §3)
def period_residuals(cells: dict, predictions: dict) -> dict:
    """Fig. 10 per group: r_X,i = (g_X,i - f_X,i) / f_X,i for each hydrocarbon generator, against ITS group's
    flux-matched prediction. A missing group or generator is refused, naming every gap."""
    if set(cells) != set(GROUPS):
        raise Refused(f"groups {sorted(cells)} are not {list(GROUPS)}")
    gaps = [f"{gen}:{X}" for gen, by in sorted(predictions.items()) for X in GROUPS if X not in by]
    if not predictions or gaps:
        raise Refused(f"no flux-matched prediction for: {', '.join(gaps) if gaps else 'any generator'}")
    out = {}
    for gen, by in predictions.items():
        out[gen] = {}
        for X in GROUPS:
            fX, gX = np.asarray(cells[X], float), np.asarray(by[X], float)
            if fX.shape != gX.shape or np.any(fX <= 0):
                raise Refused(f"{gen} {X}: shapes differ or a cell integral is not positive")
            out[gen][X] = ((gX - fX) / fX).tolist()
    return out


def main(argv=None) -> int:
    print("post_v2_readout: DRAFT: no real-data run until the director reads the declaration and every class read "
          "has a class verdict (POST-V2-READOUT-DECLARATION.md)", file=sys.stderr)
    return RC_REFUSED


if __name__ == "__main__":
    sys.exit(main())
