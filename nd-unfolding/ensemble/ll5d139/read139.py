"""LL5D-139's null, final reading and muon bins (DECLARATION LL5D-139 sections 3 to 6), for the one reading ``all``. Run through
``run139.py`` only, which installs the 139 constants and proves the code.

    run139.py ... null    -- --truth T --unfolds DIR --class-verdict F --expect-class-verdict-sha256 H <world> --out F
    run139.py ... readout -- --unfolds DIR --class-verdict ... <world> --null-g18 F --expect-null-g18-sha256 H (and ar23)
                             --clipcheck F --expect-... --gate-g18 F --expect-... --gate-ar23 F --expect-... --out F
    <world>: --staged DIR (s1/s1_assembly.npz) --definition F --cmodel-json F --flux-constraint F

Nothing here opens a pseudo-experiment before the class verdict passes: it must be a PASS of all 1,060 members, and every product in
``--unfolds`` must be one of them, at its sha256, with none missing. The readout is one record for both tunes, written once.

A, the test: LL5D's own grading (``ll5d_b.readout_reading``) with the tune's rebuilt covariance, without the fluctuation term.
B, beside it: the same counts with the term. Its scaling matrix L is ``b5d_build.fluctuation_block``'s, at version 2's three factors, of the
   tune's own rebuilt statistical and systematic matrix. Its expected probabilities come from A's own laws, each multiplied by L, with C_model
   added unchanged; ``fd_1b_null.check_matched`` holds the result to B's matrix at 1e-12. No threshold, flag or verdict is written for B.
C, the factors: ``b5d_build``'s functions on the new pseudo-experiments, and the declaration's rule.

MEASURES, when run: coverage of the additive model's covariance at two tunes at 139.57 MeV. CANNOT AUTHORIZE: a change to an error bar, a factor or
a central value, or a sentence in the paper.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
ND = _HERE.parents[1]
REPO = ND.parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402

SCHEMA, SCHEMA_CLASS = "ll5d139-read/1", "ll5d139-class/1"
READING = "all"
B5D = (ND / "b5d" / "b5d_build.py", "60745a0e28f2c06c8f2d1b06385076e1ed8251cb21c0fb3fe18f9229d6e54fab")
#: declaration section 4: version 2's three factors, for eigen-ranks 1-4, 5-8 and 9-16
CARRIED = (1.0912, 1.2924, 2.9774)
#: section 4, printed beside with no rule: B5D's values in the reading ``all`` at 135 MeV
AT_135 = {"g18": (1.102, 1.363, 3.097), "ar23": (1.070, 1.181, 2.790)}
RANKS = ("ranks 1-4", "ranks 5-8", "ranks 9-16")
N_SE = 3.0
N_TASKS, N_CELLS = 265, 16
#: section 6, word for word
NOTE_135 = "The draws and the completeness fix differ, so a difference between them is not only the effect of the mass."
CIRCULAR = "partly circular: the factors were measured at these tunes"
_FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d/readout/node/"
#: LL5D's committed counts at 135 MeV
READOUT_135 = {"g18": (_FD + "readout-g18.json", "7bd6d3901fa9d5b017f7c5c2335ef70a4a41be58510d31cbcae3734556d0b12d"),
               "ar23": (_FD + "readout-ar23.json", "5b3fbbf5ed6fcf0b2da9cf9a3024910c27c55bbb4f84373ff453fcba88feba10")}
#: section 5's first column, word for word (a test compares them with the declaration)
ROWS = ("A: joint low at either tune", "A: joint not low at either tune", "A: one or more cells low", "A: no cell low",
        "C: a factor too small", "C: no factor too small")
RC_INVALID = 5


class Refusal(bind139.Refusal):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Refusal(why)


def pinned(path: Path, want: str) -> bytes:
    raw = Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == want, f"{path} is not at the sha256 given")
    return raw


def load_b5d():
    """B5D's own functions, from the bytes that measured the carried factors."""
    pinned(*B5D)
    spec = importlib.util.spec_from_file_location("b5d_build", B5D[0])
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ------------------------------------------------------------------------------------------------ the class verdict


def members(b) -> list[str]:
    """The 1,060 products of the declaration, by name."""
    out = [b.product_name(t, r, i) for t in b.TRUTHS for r, i in b.items(t)]
    return out + [b.product_name("data", "control", c) for c in b.CONTROLS]


def class_checked(unfolds: Path, path: Path, want: str, b) -> dict:
    """The class verdict is a PASS of exactly the declared members, and ``unfolds`` holds exactly those files at its digests."""
    v = json.loads(pinned(path, want))
    names = members(b)
    need(v.get("schema") == SCHEMA_CLASS and v.get("definition") == "139" and v.get("verdict") == "PASS" and v.get("failed") == [],
         f"{path}: not a PASS of {SCHEMA_CLASS} at 139")
    need((v.get("n_members"), v.get("n_repeats")) == (len(names), N_TASKS), f"{path}: not {len(names)} members and one repeat of each of the {N_TASKS} tasks")
    for k in ("products", "unions"):
        need(isinstance(v.get(k), dict) and sorted(v[k]) == sorted(names), f"{path}: its {k} are not the {len(names)} declared members")
    have = sorted(p.name for p in Path(unfolds).iterdir() if p.name.startswith(b.TAG + "_"))
    need(have == sorted(names), f"{unfolds}: {len(set(names) - set(have))} members are missing, {len(set(have) - set(names))} files are extra")
    bad = [n for n in names if hashlib.sha256((Path(unfolds) / n).read_bytes()).hexdigest() != v["products"][n]]
    need(not bad, f"{len(bad)} products are not at the class verdict's sha256: {bad[:3]}")
    return v


# -------------------------------------------------------------------------------------------------------- the nulls


def scaled(rm: dict, b5d, sa) -> tuple[np.ndarray, np.ndarray]:
    """B's matrix and L: version 2's factors on the tune's own C_e, in absolute units, plus C_model unchanged. Fewer than sixteen directions to scale is a
    STOP (the director, COV139-16DIR-1223): the matrix should have sixteen clearly non-zero ones, so its build would be at fault, and A's with it. The null step
    meets this first, before a pseudo-experiment is read."""
    n = modes_scaled(rm["C_e"], b5d)
    need(n == N_CELLS, f"STOP for the director: only {n} of the {N_CELLS} eigen-directions can be scaled")
    trig = {r: {"active": True, "phi": f} for r, f in enumerate(CARRIED)}
    V, L = b5d.fluctuation_block(rm["C_e"], trig)
    C = V + rm["C_model_abs"]
    return (C + C.T) / 2, L


def modes_scaled(C_e: np.ndarray, b5d) -> int:
    """How many of the sixteen eigen-directions B scales. Version 2's own function leaves one at or below 1e-12 of the largest as it is."""
    w, _ = b5d.eig_sorted(C_e)
    return int((w > b5d.KEEP_REL * w[0]).sum())


def scaled_laws(rm: dict, L: np.ndarray, fn) -> tuple[list, np.ndarray]:
    """A's statistical and systematic errors times L (each law, and the Gaussian of the statistical and normalization parts), with C_model's Gaussian
    added unchanged."""
    laws = [fn.Discrete(law.values @ L.T, law.probs) for _, law, _ in rm["laws"]]
    g = L @ (rm["blocks"]["stat"] + rm["blocks"]["normalization"]) @ L.T + rm["C_model_abs"]
    return laws, (g + g.T) / 2


def _plain(null: dict) -> dict:
    return {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in null.items()}


def null_step(a, m: dict) -> dict:
    b, mc, sa, ll5d = m["ll5d_b"], m["mc"], m["sa"], m["ll5d"]
    fn = b.fn
    e = f"{a.truth}/{READING}"
    s1, U, frac, minus, w = b.setup(a)
    rm = b.remade(a.unfolds, a.truth, s1, U, w, frac, READING)
    b5d = load_b5d()
    out = {}
    laws = [law for _, law, _ in rm["laws"]]
    for name, C_mabs in (("C_T", rm["C_model_abs"]), ("C_T_minus_mec", sa.model_abs(rm["X_T"], minus))):
        nl = fn.null_contents(laws, rm["blocks"]["stat"] + rm["blocks"]["normalization"] + C_mabs, rm["C_e"] + C_mabs,
                              seed=ll5d.NULL_SEED[e])
        thr = fn.thresholds(nl)
        out[name] = {**_plain(nl), "thresholds": thr, "size": fn.size(nl, thr)}
    C_B, L = scaled(rm, b5d, sa)
    laws_B, gauss_B = scaled_laws(rm, L, fn)
    out["B"] = {**_plain(fn.null_contents(laws_B, gauss_B, C_B, seed=bind139.NULL_SEED_B[e])), "status": CIRCULAR}
    return {"truth": a.truth, "evaluation": e, "nulls": out, "products_sha256": b.products_digest(a.unfolds, a.truth, b.BLOCK_ROLES),
            "made_from": mc.made_from(a, U), "factors": list(CARRIED), "verdict": "PASS"}


# ------------------------------------------------------------------------------------------------------- C, the factors


def drawn(unfolds: Path, U: np.ndarray, t: str, w_flux: np.ndarray, b5d, m: dict) -> tuple:
    """(E, w, V) of B5D section 4 at one tune, with its checks of the drawn block."""
    D = b5d.drawn_block(unfolds, U, t, READING, w_flux, m["sa"], m["ll5d_b"])
    need(np.all(np.isfinite(D)), f"{t}: the drawn block is not finite")
    w, V = b5d.eig_sorted(D)
    need(w[0] > 0 and w.min() >= -b5d.KEEP_REL * w[0], f"{t}: the drawn block is not positive semidefinite")
    return b5d.toy_errors(unfolds, U, t, READING, m["ll5d"], m["ll5d_b"]), w, V


def factors(ens: dict, b5d) -> dict:
    """The three factors, their bootstrap errors and the declaration's rule. ``ens[t] = (E, w, V)``."""
    kept = {t: b5d.bands_kept(e[1])[0] for t, e in ens.items()}
    f, se = b5d.fhat(ens, kept), b5d.bootstrap_se(ens, kept)
    rows = []
    for r, label in enumerate(RANKS):
        own = {}
        for t, (E, w, V) in ens.items():
            idx = {a: i for a, _, i in kept[t]}.get(b5d.BANDS[r][0])
            own[t] = None if idx is None else b5d.band_factor(b5d.mode_spreads(E, w, V), idx, E.shape[0])
        tunes = [t for t, x in own.items() if x is not None]
        row = {"ranks": label, "carried": CARRIED[r], "per_tune": own, "at_135_all_no_rule": {t: AT_135[t][r] for t in ens}, "measured_at": tunes}
        if not tunes:
            row.update(status="not measured", new=None, se=None, too_small=None)
        else:
            need(np.isfinite(f[r]) and se[r] is not None and np.isfinite(se[r]), f"{label}: the factor or its error is not finite")
            row.update(status="measured" if len(tunes) == len(ens) else f"measured at {tunes[0]} only", new=float(f[r]), se=float(se[r]),
                       too_small=bool(f[r] - CARRIED[r] > N_SE * se[r]))
        rows.append(row)
    return {"rule": f"too small if new - carried > {N_SE:g} x the new one's standard error", "bootstrap": {"n": b5d.BOOT_N, "seed": b5d.BOOT_SEED},
            "rows": rows}


# ------------------------------------------------------------------------------------------------------------ the reading


def gate_of_this_test(path: Path, want: str, t: str, pins: dict) -> tuple[str, str]:
    """The gate record is this tune's at 139: its inputs are the pinned ones, its seeds this test's, its one reading ``all``. Returns the digests of its
    calibration and of the clip file that it sealed."""
    g = json.loads(pinned(path, want))
    have, n = g.get("inputs") or {}, (g.get("gate_sample") or {}).get("n")
    need((have.get("npz_sha256"), have.get("bkg_sha256")) == (pins["input_npz"], pins["bkg_dump"]), f"{t}: the gate record was made from other inputs")
    first = bind139.TOY_SEEDS[t][0]
    need(isinstance(n, int) and g["gate_sample"].get("seeds") == [first, first + n - 1], f"{t}: the gate sample has other seeds")
    need(sorted(g["record"]["b"]) == [f"{t}/{READING}"], f"{t}: the gate record's readings are not this test's")
    need(isinstance(g.get("calibration_sha256"), str), f"{t}: the gate record names no calibration")
    return g["calibration_sha256"], (g.get("clip_prep") or {}).get("sha256")


def clip_of_this_run(path: Path, want: str, verdict: dict, b, sealed: dict) -> dict:
    """clipcheck's record, made from these very products and from the clip files that the two gates sealed. TO_JOSEPH is a finding and not a fault: the final record names it."""
    cc = json.loads(pinned(path, want))
    need(sorted(cc.get("evaluations", {})) == sorted(b.EVALUATIONS), "clipcheck's evaluations are not the two of this test")
    need(cc.get("step") == "clipcheck" and cc.get("definition") == "139" and cc.get("verdict") in ("PROCEED", "TO_JOSEPH"), "clipcheck's record has no verdict of its own at 139")
    need(cc.get("products_sha256") == {t: {r: verdict["products"][b.product_name(t, r, i)] for r, i in (("central", "T"), ("clipmean", "all"))} for t in b.TRUTHS},
         "clipcheck's record was made from other products")
    need(None not in sealed.values() and cc.get("clip_prep_sha256") == sealed, "the clip files are not the ones that the two gates sealed")
    return cc


def grade_b(E: np.ndarray, C_B: np.ndarray, nl: dict, m: dict) -> dict:
    """B's counts and expected probabilities, under no rule."""
    g, chk, rule = m["ll5d_b"].graded(E, C_B, m["mc"]._null_dict(nl))
    out = {"status": CIRCULAR, "rule": None, "cholesky_check": chk, "of": int(E.shape[0]), "expected_cell": nl["p_cell"], "expected_joint": nl["q_joint"]}
    if not rule["passes"]:
        return {**out, "counts": None, "joint_count": None, "not_computed": rule["why"]}
    return {**out, "counts": g["counts"], "joint_count": g["joint_count"]}


#: Hotelling's T2 for 300 Gaussian errors in 16 cells with no offset: its mean 16 x 299 / 282, and its 95% point (a test recomputes both)
T2_MEAN, T2_95 = 16.96, 28.3


def mean_offset(E: np.ndarray, C_T: np.ndarray, predicted) -> dict:
    """The mean error per cell and its two joint numbers, with no verdict. The declaration names no covariance for "its joint chi2"; the director
    chose both (COV139-16DIR-1223), before any pseudo-experiment existed."""
    n, k = E.shape
    mean, S = E.mean(axis=0), np.cov(E, rowvar=False, ddof=1)
    need(k == 16 and n == 300, "the printed reference is for 300 errors in 16 cells")
    sd = np.sqrt(np.diag(S))
    lam = np.linalg.eigvalsh(S / np.outer(sd, sd)) if sd.min() > 0 else np.zeros(k)
    t2 = float(n * mean @ np.linalg.solve(S, mean)) if lam[0] > 1e-12 * lam[-1] else None       # a number beside the test never stops the test
    return {"per_cell": mean.tolist(), "se": np.sqrt(np.diag(S) / n).tolist(), "per_cell_over_sigma_C_T": (mean / np.sqrt(np.diag(C_T))).tolist(),
            "predicted_per_cell": list(predicted),
            "predicted_is": "LL5D section 7: the drawn universes don't average to the central one, so a mean that isn't zero is not all bias of the unfolding",
            "different_from_zero": {"label": "Is the mean offset different from zero? (Hotelling T2, 300 pseudo-experiments)",
                                    "value": t2, **({"not_computed": "the errors' own covariance is singular"} if t2 is None else {}), "mean_if_no_offset": T2_MEAN, "point_95_if_no_offset": T2_95},
            "size": {"label": "Size of the mean offset in units of the graded covariance, without the fluctuation term",
                     "value": float(mean @ np.linalg.solve(C_T, mean)), "from_the_noise_of_the_mean_alone": float(np.trace(np.linalg.solve(C_T, S)) / n)}}


def counts_135(t: str) -> dict:
    path, want = READOUT_135[t]
    g = json.loads(pinned(REPO / path, want))["evaluations"][f"{t}/{READING}"]["grade"]
    return {"counts": g["counts"], "joint_count": g["joint_count"], "k_cell": g["k_cell"], "k_joint": g["k_joint"], "sha256": want}


def rows_of_section_5(A: dict, C: dict) -> list[dict]:
    """Which rows of section 5's table apply. The words are the declaration's; this writes no sentence."""
    joint = [t for t, x in A.items() if x["grade"]["joint_flag"]]
    cells = {t: [f"R{c:02d}" for c, fl in enumerate(x["grade"]["cell_flag"]) if fl] for t, x in A.items()}
    small = [r["ranks"] for r in C["rows"] if r["too_small"]]
    measured = [r["ranks"] for r in C["rows"] if r["too_small"] is not None]
    lowest = {t: min(x["grade"]["counts"]) / N_TOYS for t, x in A.items()}
    partial = {r["ranks"]: r["status"] for r in C["rows"] if r["status"] != "measured"}
    holds = (bool(joint), not joint, any(cells.values()), not any(cells.values()), bool(small), bool(measured) and not small)
    says = ({"tunes": joint}, {}, {"cells": cells, "lowest_fraction": lowest}, {"lowest_fraction": lowest}, {"factors": small, "not_at_both": partial},
            {"not_at_both": partial})
    return [{"row": r, "holds": h, **(s if h else {})} for r, h, s in zip(ROWS, holds, says)]


N_TOYS = 300


def readout(a, m: dict, verdict: dict, pins: dict) -> dict:
    b, mc, fs, sa = m["ll5d_b"], m["mc"], m["fs"], m["sa"]
    tunes = b.TRUTHS
    nulls, gates, calibrations, sealed = {}, {}, set(), {}
    s1, U, frac, minus, w = b.setup(a)
    for t in tunes:
        nl = json.loads(pinned(getattr(a, f"null_{t}"), getattr(a, f"expect_null_{t}_sha256")))
        need(nl.get("schema") == SCHEMA and nl.get("step") == "null" and nl.get("verdict") == "PASS" and nl.get("truth") == t,
             f"{t}: not a passing null of this tune")
        need(nl["class_verdict_sha256"] == a.expect_class_verdict_sha256 and nl["products_sha256"] == b.products_digest(a.unfolds, t, b.BLOCK_ROLES)
             and nl["made_from"] == mc.made_from(a, U) and nl["factors"] == list(CARRIED), f"{t}: the null was made from other files")
        need(nl["nulls"]["C_T"]["seed"] == m["ll5d"].NULL_SEED[f"{t}/{READING}"] and nl["nulls"]["B"]["seed"] == bind139.NULL_SEED_B[f"{t}/{READING}"],
             f"{t}: the null has another seed")
        nulls[t] = nl["nulls"]
        cal, sealed[t] = gate_of_this_test(getattr(a, f"gate_{t}"), getattr(a, f"expect_gate_{t}_sha256"), t, pins)
        calibrations.add(cal)
        gates[t] = b.gate_ratios(getattr(a, f"gate_{t}"), getattr(a, f"expect_gate_{t}_sha256"), t)[f"{t}/{READING}"]
    need(len(calibrations) == 1, "the two gates were not made with one calibration")
    cc = clip_of_this_run(a.clipcheck, a.expect_clipcheck_sha256, verdict, b, sealed)
    b5d = load_b5d()
    A, B, beside, ens = {}, {}, {}, {}
    for t in tunes:
        rm = b.remade(a.unfolds, t, s1, U, w, frac, READING)
        E, _, X_true, nat = b.toy_errors(a.unfolds, t, READING, U, rm, s1["f"])
        need(E.shape == (N_TOYS, sa.N_CELLS), f"{t}: not {N_TOYS} pseudo-experiments")
        rec = b.readout_reading(E, rm, mc._null_dict(nulls[t]["C_T"]), mc._null_dict(nulls[t]["C_T_minus_mec"]), minus, gates[t],
                                cc["evaluations"][f"{t}/{READING}"], X_true, nat, U @ b._x(a.unfolds, t, "central", "T"),
                                U @ b._x(a.unfolds, t, "central", "T", "xtrue_flat"), w)
        if rec["verdict"] == "INVALID":
            return {"verdict": "INVALID", "why": f"{t}: the graded covariance fails LL5D's Cholesky rule", "A": {t: rec}}
        A[t] = rec
        C_B, _ = scaled(rm, b5d, sa)
        B[t] = {**grade_b(E, C_B, nulls[t]["B"], m), "modes_scaled": modes_scaled(rm["C_e"], b5d)}
        beside[t] = {"mean_offset": mean_offset(E, rm["C_T"], rec["readouts"]["predicted_offset_uncentred_draws"]), "spread_against_the_covariance_without_C_model": rec["readouts"]["spread_alone_vs_C_e"],
                     "at_135": counts_135(t), "at_135_note": NOTE_135}
        ens[t] = drawn(a.unfolds, U, t, w, b5d, m)
    C = factors(ens, b5d)
    return {"verdict": "DONE", "A": A, "B": B, "C": C, "section_5": rows_of_section_5(A, C), "beside_no_verdict": beside,
            "null_sha256": {t: getattr(a, f"expect_null_{t}_sha256") for t in tunes}, "clipcheck_sha256": a.expect_clipcheck_sha256, "clipcheck_verdict": cc["verdict"],
            "gate_sha256": {t: getattr(a, f"expect_gate_{t}_sha256") for t in tunes}}


# ---------------------------------------------------------------------------------------------------------------- main


def parse(step: str, argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog=f"run139.py {step} --", allow_abbrev=False)
    for k in ("unfolds", "staged", "definition", "cmodel-json", "flux-constraint", "out"):
        p.add_argument(f"--{k}", type=Path, required=True)
    pairs = ["class-verdict"]
    if step == "null":
        p.add_argument("--truth", choices=("g18", "ar23"), required=True)
    else:
        pairs += ["clipcheck", *(f"{k}-{t}" for k in ("null", "gate") for t in ("g18", "ar23"))]
    for k in pairs:
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def write_once(out: Path, rec: dict) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(rec, indent=1, sort_keys=True, allow_nan=False) + "\n"
    with open(out, "x") as fh:
        fh.write(text)


def main(step: str, argv: list[str], pins: dict) -> int:
    """Inside ``bind139.bound(step)``. ``pins`` is the binding's own digests."""
    a = parse(step, argv)
    m = bind139.modules()
    need(m["sa"].sha256(a.cmodel_json) == pins["cmodel_json"], "the C_model file is not the pinned one")
    verdict = class_checked(a.unfolds, a.class_verdict, a.expect_class_verdict_sha256, m["ll5d_b"])
    rec = {"schema": SCHEMA, "step": step, "definition": "139", "class_verdict_sha256": a.expect_class_verdict_sha256,
           **(null_step(a, m) if step == "null" else readout(a, m, verdict, pins))}
    write_once(a.out, rec)
    print(f"LL5D139-{step.upper()} verdict={rec['verdict']}")        # no number: the values are in the record only
    return RC_INVALID if rec["verdict"] == "INVALID" else 0
