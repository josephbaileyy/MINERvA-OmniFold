#!/usr/bin/env python3
"""How many single muon bins fall short with the scaled uncertainty? V2-COVCMP's rule (b), word for word, with a larger covariance (135 MeV).

    python3 v2_muon_single.py --reruns DIR --s1-assembly FILE --inputs139 FILE --central139 FILE --out NEW_DIR [--jobs 4]

The arguments are those of v2_muon_joint_run.py, and so are the files, the covariance and the three added terms (the scaling, the detector response
and the run periods). The rule is the bound one of RULE_SHA256. Only the covariance changes: the uncertainty in each bin, and in the coverage
target the three terms are part of the additive model's Gaussian. The pseudo-experiments, the 198 judged bins, the limit and the seeds stay.

Order: the control on made-up numbers; the class verdicts; every rerun at its sha256; V2-COVCMP's printed bias, uncertainty and joint count; its
printed count, target and verdict in every bin; the two terms of the 139.57 MeV version, held to the uncertainties that version 2 published; the
shares; then the new count. A failure of any kind is one STOP line and exit 3, with nothing written, and the line has no result in it.

Standard output has counts of files and hashes only. The values are in the new directory: ``readout.json``, ``bins.tsv`` and ``controls.json``.

MEASURES, when run: rule (b) at 135 MeV with the larger covariance. CANNOT AUTHORIZE: a change to an error bar, a factor or a rule, or a sentence in
the paper. The scaling was derived from these same pseudo-experiments, so this is no independent test of it.
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_covcmp as v  # noqa: E402
import v2_covcmp_run as R  # noqa: E402
import v2_hadronic_cov_run as H  # noqa: E402
import v2_muon_joint as J  # noqa: E402
import v2_muon_joint_run as N  # noqa: E402
import v2_projection_check as V  # noqa: E402
from v2_covcmp import Stop, need, s1  # noqa: E402

STATUS = "PRELIMINARY: a test of the method at 135 MeV"
RULE_SHA256 = "299b5b4b70381187cc922ccbf60ad156a63c372f838ca10a5eb7eb10cbabffd6"
SAME_PSEUDO = "the scaling was derived from these same pseudo-experiments, so this is no independent test of it"
CONTROL_SEED, CONTROL_VECTORS = 20261229, 200_000      # 20261228 also names bin 79 by chance; 100 other seeds name the planted bins alone
TARGET_ERRORS = 5.0           # the old target must come back within this many Monte Carlo standard errors of the difference of two estimates


# ------------------------------------------------------------------------------------------------------ the arithmetic

def larger(at: dict, terms: dict) -> dict:
    """The rebuilt covariance with the added terms. They have no draw law of their own, so they join the additive model's Gaussian part."""
    C = at["C"]
    for k, T in terms.items():
        need(T.shape == C.shape and np.isfinite(T).all() and (np.diag(T) >= 0).all(), f"the {k} term is not a finite covariance")
    more = sum(J.symmetric(T) for T in terms.values())
    return {**at, "C": C + more, "gauss": at["gauss"] + more}


def count(E: dict, at: dict, may, n_vectors: int) -> dict:
    """Rule (b) on all 205 bins. ``E`` and ``at`` are per tune. The bins that the declaration doesn't judge are counted, but can't be low."""
    covered = {t: v.counts(E[t], at[t]["C"], False)["bins"] for t in v.TUNES}
    target = {t: v.targets(at[t], v.SEEDS[t, "own"], False, n_vectors) for t in v.TUNES}
    used = {t: target[t]["bins_used"] for t in v.TUNES}
    chance = {t: np.array([v.low_probability(c, p) for c, p in zip(covered[t], used[t])]) for t in v.TUNES}
    sigma = {t: np.sqrt(np.diag(at[t]["C"])) / at[t]["X_T"] for t in v.TUNES}
    return {"sigma": sigma, "covered": covered, "target": {t: target[t]["bins"] for t in v.TUNES}, "target_used": used, "chance": chance, "low": v.rule_b(covered, used, may)}


def says(new: dict, old: dict, cells, may) -> dict:
    """What the note's sentence needs."""
    low, was = (np.flatnonzero(x["low"]) for x in (new, old))
    name = lambda i: [int(cells[k]) for k in i]  # noqa: E731
    fraction = lambda x, i: min(float(x["covered"][t][i].min()) for t in v.TUNES) / v.N_PSEUDO if i.size else None  # noqa: E731
    return {"short": int(low.size), "judged": int(np.sum(may)), "which": name(low), "lowest_fraction": fraction(new, low),
            "without_the_scaling_and_these_terms": {"short": int(was.size), "which": name(was), "lowest_fraction": fraction(old, was)},
            "same_list": bool(np.array_equal(low, was))}


def comes_back(old: dict, rows: list[dict], n_vectors: int) -> float:
    """V2-COVCMP's printed count, target and verdict in every bin. The target is a Monte Carlo estimate, so it may differ by its own noise."""
    worst = 0.0
    for t in v.TUNES:
        need([int(r[f"{t}_covered"]) for r in rows] == old["covered"][t].tolist(), f"another covered count at {t}")
        was = np.array([float(r[f"{t}_target"]) for r in rows])
        noise = np.sqrt(np.maximum(was * (1 - was), 1 / n_vectors) * 2 / n_vectors)
        worst = max(worst, float((np.abs(old["target"][t] - was) / noise).max()))
        need(worst <= TARGET_ERRORS, f"another coverage target at {t}")
    need([r["coverage"] == "low" for r in rows] == old["low"].tolist(), "another list of bins that fall short")
    return worst


def control() -> dict:
    """Made-up numbers. Two judged bins scatter twice as much as their uncertainty, and so does one that isn't judged. The added term gives one of the
    two its missing variance, and widens a third bin that needs nothing. Without the term both must be named, with it only the other one."""
    rng, k = np.random.default_rng(CONTROL_SEED), v.N_REPORTED
    A = rng.normal(size=(k, 6)) * 0.3
    C = A @ A.T + np.diag(np.geomspace(0.5, 2, k))
    may = np.ones(k, bool)
    may[:7] = False
    helped, short, wide, outside = 40, 120, 160, 3
    s = np.sqrt(np.diag(C))
    law = v.null.Discrete.two_point(2 * 0.2 * s)
    at = {"X_T": np.ones(k), "C": C + law.cov(), "gauss": C, "laws": [law]}
    more = np.zeros((k, k))
    for i in (helped, wide):
        more[i, i] = 3 * at["C"][i, i]
    E = {}
    for t in v.TUNES:
        E[t] = v.null.simulate(at["laws"], C, v.N_PSEUDO, rng)
        E[t][:, [helped, short, outside]] *= 2
    both = {t: at for t in v.TUNES}
    old = count(E, both, may, CONTROL_VECTORS)
    new = count(E, {t: larger(at, {"made up": more}) for t in v.TUNES}, may, CONTROL_VECTORS)
    need(np.flatnonzero(old["low"]).tolist() == [helped, short], "control on made-up numbers: not exactly the two planted bins without the term")
    need(np.flatnonzero(new["low"]).tolist() == [short], "control on made-up numbers: not exactly the one planted bin with the term")
    return {"pass": True, "planted": [helped, short], "helped_by_the_term": helped, "not_judged": outside}


# ------------------------------------------------------------------------------------------------------------ the run

def table(new: dict, old: dict, cells, may) -> str:
    columns = ("sigma", "covered", "target_used", "chance")
    head = ["cell", "pt_row", "pz_col", "judged", "short", "short_without"]
    lines = ["\t".join(head + [f"{t}_{c}{w}" for t in v.TUNES for w in ("", "_without") for c in columns])]
    word = lambda x, i: "-" if not may[i] else "yes" if x["low"][i] else "no"  # noqa: E731
    for i, c in enumerate(cells):
        row = [int(c), *divmod(int(c), v.MUON[1]), "yes" if may[i] else "no", word(new, i), word(old, i)]
        for t in v.TUNES:
            for x in (new, old):
                row += [repr(float(x["sigma"][t][i])), int(x["covered"][t][i]), repr(float(x["target_used"][t][i])), repr(float(x["chance"][t][i]))]
        lines.append("\t".join(map(str, row)))
    return "\n".join(lines) + "\n"


def run(a) -> dict:
    H.new_folder(a.out)
    for p, there in ((a.reruns, Path.is_dir), *((q, Path.is_file) for q in (a.s1_assembly, a.inputs139, a.central139))):
        need(there(p), f"{p.name} is not there, so it cannot be read")
    code, files = R.code_record(), R.Files()                   # before anything is read, so that a problem with git cannot end the run late
    controls: dict = {"made_up_numbers": control()}
    for k in ("declaration", "file_list", "h2_definition", "flux_constraint"):
        files.repo(k)
    controls["classes"], cells = R.check_verdicts(files), R.reported(files)
    may = v.judged(cells)

    # the same reading as v2_muon_joint_run.run
    place, w_flux = N.Place(cells, v.REPO / R.PINS["h2_definition"][0]), s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
    scale, flux = R.minos_scales(files)
    signs = v.lateral_signs(R.s1_blocks(files, a.s1_assembly, place)["v"], R.saved_differences(files, place, scale))
    ms = R.members(files, a.reruns)
    got = R.read_all(ms, place, scale, a.jobs)
    for n in ms:
        need(n.startswith("lat_") or got[n]["input"] == s1.INPUT_NPZ_SHA256, f"{n}: it was not made from the 135 MeV analysis's input")
    lateral = {got[f"lat_{b}_{i}_b-_j-.union.npz"]["input"] for b in s1.LATERAL_BANDS for i in (0, 1)}
    need(len(lateral | {s1.INPUT_NPZ_SHA256}) == 11, "two lateral endpoints share an input, or use the central's")
    need(all(got[n]["flux"] == flux for n in scale), "the MINOS factors were made for another flux")
    controls["files"] = {"pass": True, "members": len(got), "files": 2 * len(got), "max_rel_union_against_fine": max(g["resum"] for g in got.values())}
    ran = {t: {w: R.one_tune(t, w, got, w_flux, signs) for w in ("own", "cells")} for t in v.TUNES}
    controls["v2_covcmp"] = N.control2(files, ran, cells)

    at, E = {t: ran[t]["own"]["at"] for t in v.TUNES}, {t: ran[t]["own"]["after"] - ran[t]["own"]["T"] for t in v.TUNES}
    old = count(E, at, may, R.N_VECTORS)
    controls["old_count"] = {"pass": True, "target_max_standard_errors": comes_back(old, R.rows_of(N.pinned(files, "bins")), R.N_VECTORS)}

    more = N.Files139()
    z = N.members139(more, a.inputs139, a.central139)
    controls["terms"] = {"pass": True, "max_rel": N.held_to_version2(files, N.fractions(z, "published", cells), cells)}
    fractions, wide, worst = N.fractions(z, "own", cells), {}, 0.0
    for t in v.TUNES:
        fine = files.npz(*ms[f"ll5d_{t}_central_T"]["product"][:2], f"again/ll5d_{t}_central_T")["xsec_flat"]
        whole = got[f"ll5d_{t}_central_T"]["X"]["cells"]
        W = {k: J.shares(place.inside(fine, k), whole) for k in place.size}
        D = J.added(sum(c for k, c in ran[t]["cells"]["at"]["blocks"].items() if k != "model"))
        worst = max(worst, J.control4(D, W["cells"], {k: w for k, w in W.items() if k != "cells"}))
        w, x = W["muon"][cells], np.outer(at[t]["X_T"], at[t]["X_T"])
        wide[t] = larger(at[t], {"scaling": w @ D @ w.T, "response": fractions["response"] * x, "run-period": fractions["periods"] * x})
    controls["shares"] = {"pass": True, "max_rel": worst}
    new = count(E, wide, may, R.N_VECTORS)

    readout = {"schema": "v2-muon-single/1", "status": STATUS, "rule_sha256": RULE_SHA256, "bins_are": "cell = 16 x pT row + p-parallel column, on our own pT edges", "terms_from": N.TERMS_FROM,
               "note": SAME_PSEUDO, "of": v.N_PSEUDO, "limit_per_bin": v.ALPHA_BINS, "vectors": R.N_VECTORS, "seeds": {t: v.SEEDS[t, "own"] for t in v.TUNES}, **says(new, old, cells, may)}
    texts = {"readout.json": json.dumps(N.plain(readout), indent=1, allow_nan=False) + "\n", "bins.tsv": table(new, old, cells, may)}
    used = dict(files.seen)
    for name in ms:
        need(not set(used) & set(got[name]["seen"]), f"{name}: two files under one label")
        used |= got[name]["seen"]
    used |= {f"139/{k}": x for k, x in more.seen.items()}
    texts["controls.json"] = json.dumps(N.plain({"schema": "v2-muon-single-controls/1", "status": STATUS, "controls": controls, **code, "numpy": np.__version__, "lateral_signs": signs,
                                                 "outputs_sha256": {k: R.sha(x.encode()) for k, x in texts.items()}, "inputs_sha256": used}), indent=1, allow_nan=False) + "\n"
    return {"says": f"every control passed; files read at their sha256: {len(used)}", "outputs": H.write(a.out, texts)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    for k in ("--reruns", "--s1-assembly", "--inputs139", "--central139", "--out"):
        p.add_argument(k, type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args(argv)
    try:
        out = run(a)
    except (Stop, V.Stop) as x:
        print(f"STOP {x}")
        return 3
    except (Exception, SystemExit) as x:                       # a helper's own refusal, or an error nobody expected: no text of it, only where
        at = traceback.extract_tb(x.__traceback__)[-1]
        print(f"STOP {type(x).__name__} at {Path(at.filename).name}:{at.lineno}")
        return 3
    print(out["says"])
    for k, x in out["outputs"].items():
        print(f"{x}  {k}")
    print("WRITTEN: values only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
