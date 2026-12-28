#!/usr/bin/env python3
"""The one reading of Tier 3's test with true weights at 139.57 MeV (TRUE-WEIGHTS-139.md and its clarification 1).

    t3p139_read.py --runs RUNS --list LIST --list-sha256 SUM --pairs HALF --events EVENTS.npz --out DIR
    t3p139_read.py --only-135

With another covariance, six more: --without FILE --without-sha256 SUM --with FILE --with-sha256 SUM --shifts FILE --shifts-sha256 SUM. Without them, the
files of ``COVARIANCE`` are read. The cells' values f must be those of ``COVARIANCE``, bit for bit: only the uncertainty may change.

RUNS holds the 36 products as <variant>/<truth>/t3p_<variant>_<truth>_s<split>.npz. LIST has a line "<sha256>  <variant>/<truth>/<file>" for each; its own
sum is in the director's start. HALF holds the five half-simulation files of section 3, EVENTS is version 2's event file.

THE RULE IS TIER 3'S. Its quantities, limits, classes, labels and per-product checks are ``t3p_read``'s own functions, called unchanged. This program
replaces only what section 2 of the rules changes:

* the splits, the pinned files and the GiBUU truth's file: those of ``t3p139_probe.at_139``;
* C-PAIR and C-X against the five half-simulation files; the six truths of the tilt against each other; bit by bit;
* C-P: the prior's cross section on each split, computed from the event file twice: by the project's own functions, and by ``prior_again``, which uses
  numpy only. They must agree to 1e-12, relative;
* the chi2: version 2's covariance without the added fluctuation term, and beside it with the term. The GiBUU truth leaves GiBUU out of the model-spread
  term, the tilt leaves nothing out. C-CT is ``read_grades.py``'s own check against the 135 MeV values;
* C-ZERO, as each product has recorded it: sixteen changes, none negative, none above 1e-5.

BEFORE A PRODUCT IS OPENED it must give the committed 135 MeV readings again. Those products are not here, so the readings (Tier 3's section 5) are made again
from the quantities in the committed 135 MeV readout, and compared with the readings in it. ``--only-135`` does this and stops.

``for_the_note`` has the values and the outcome for each row of the table in section 4 of the rules. A refusal exits 2 with one line, writes nothing and
prints no number of the result.

MEASURES: the readings the rules name. CANNOT AUTHORIZE: an estimator change, a cause beyond "consistent with", a ranking of methods, or any wording.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND, ND / "pv-ladder", ND / "prior_retention", ND / "joint139", ND / "closure139"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import read_grades as G  # noqa: E402  (the covariance, its checks and the 135 MeV check)
import t3p139_probe as N  # noqa: E402  (the program that made the products)
import t3p_read as R  # noqa: E402  (Tier 3's reader)

T, A, RD, rn = N.T, N.A, R.RD, G.rn
SCHEMA = "t3-readout-139/1"
RULES = f"{N.STATE}/v2-20261130/true-weights-139-20261225/"
COVARIANCE = {  # version 2's, the files of the tilt's and the generators' grades
    "without": (f"{N.STATE}/v2-5d-20261222/fd/with-cpl/block/cpl_block.npz", "49d031a700552e3b613b30cf21100a9076beb0693a64d547866374066608d22b"),
    "with": (f"{N.STATE}/v2-5d-20261222/fd/with-vf/block/vf_block.npz", "c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b"),
    "shifts": (f"{N.STATE}/measurement-paper/5d-community-20261024/ensemble-20261207/cmodel139-20261222/readout/cmodel_5d_139.json",
               "473206c8a67e2b579dd37c794bd978e8961ab0d9b8e96f60a3f120e51c03bffc"),
}
READOUT_135 = (f"{N.STATE}/measurement-paper/5d-community-20261024/fd/tier3-20261110/run-20261121/cluster/read/readout.json",
               "b0362c387ec3d8fd48616abe5dcf589407fd007b62214d6297b47418d1a9ecce")
TIER3_READERS = {"nd-unfolding/tier3/t3p_read.py": "f4c221dda95fbbdf2318f7fcdde57b9e1b7fb265e85b13e1dea15341cf069295",
                 "nd-unfolding/prior_retention/prr_read.py": "d7c7c2c0d6cbe4a13d445a779335699de3d5275c4bcd3efc9f4e84a166868fbe"}
LEFT_OUT = {N.GIBUU: "gibuu", N.TILT: None}
PRIOR_TOL = 1e-12
CHI2_KEYS = ("chi2", "p", "max_abs_z", "flagged")
Refusal = G.Refusal


def pinned(rel: str, sha: str) -> bytes:
    data = rn.read_bytes(REPO / rel, rel)
    if rn.digest(data) != sha:
        raise Refusal(f"not at its pinned sha256: {rel}")
    return data


# ------------------------------------------------------------------------------------------- the committed 135 MeV readings
def comparable(x):
    """Through JSON, as the committed file went: tuples become lists, numpy numbers become Python's."""
    return json.loads(json.dumps(x))


def check_135(data: bytes, prr: dict) -> dict:
    """Tier 3's readings, made again from the quantities in its committed readout, with this program's own row for the note beside them."""
    old = json.loads(data)
    q = {}
    for name, value in old["table"].items():
        arm, truth, split = name.split("/")
        q[(arm, truth, int(split.removeprefix("s")))] = value
    if old["verdict"] != "COMPLETE" or set(q) != set(T.all_tasks()):
        raise Refusal("135 MeV check: the committed readout does not have Tier 3's 36 unfoldings")
    if comparable(R.readings(q, prr)) != old["readings"]:
        raise Refusal("135 MeV check: the readings are not the committed ones")
    return for_the_note(q, old["readings"], T.PRIMARY_SEED)


# ------------------------------------------------------------------------------------------- the products and their controls
def read_list(path: Path, sha: str) -> tuple[dict, bytes]:
    data = rn.read_bytes(path, f"--list {path}")
    if rn.digest(data) != sha:
        raise Refusal(f"sha256 is not the one in the director's start: --list {path}")
    want = {f"{arm}/{t}/{T.task_id(arm, t, s)}.npz" for arm, t, s in T.all_tasks()}
    listed = {}
    for line in data.decode(errors="replace").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not m or m[2] in listed:
            raise Refusal(f"a line is not '<sha256>  <path>', or a file is named twice: --list {path}")
        listed[m[2]] = m[1]
    if set(listed) != want:
        raise Refusal(f"does not list exactly the 36 products: --list {path}")
    return listed, data


def load(path: Path, sha: str, name: str) -> tuple[dict, dict]:
    """Hashed and read from the same bytes."""
    if path.is_symlink() or not path.is_file():
        raise Refusal(f"missing, or a symbolic link: {name}")
    data = rn.read_bytes(path, name)
    if rn.digest(data) != sha:
        raise Refusal(f"sha256 is not the listed one: {name}")
    try:
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            arrays = {k: np.asarray(z[k]) for k in z.files if k != "meta"}
            return arrays, json.loads(str(z["meta"]))
    except Exception as e:
        raise Refusal(f"arrays or meta cannot be read ({type(e).__name__}): {name}")


def new_entries(meta: dict, truth: str) -> list[str]:
    """What t3p139_probe.py adds to a product's record, and the two input files. C-ZERO is here."""
    bad = []
    t3 = meta.get("tier3") if isinstance(meta.get("tier3"), dict) else {}
    code = t3.get("code_sha256") if isinstance(t3.get("code_sha256"), dict) else {}
    if code.get("t3p139_probe.py") != T.sha256_path(Path(N.__file__).resolve()):
        bad.append("the product's t3p139_probe.py is not the one here")
    for key, want in (("rules_sha256", N.RULES_SHA256), ("eavail_definition", N.ratios139.MASS), ("bank_cv_sha256", N.BANK_CV[1])):
        if t3.get(key) != want:
            bad.append(f"tier3 {key}")
    for key, want in (("input_npz_sha256", N.EVENTS[1]), ("bkg_dump_sha256", N.BACKGROUND[1])):
        if meta.get(key) != want:
            bad.append(key)
    n, change = t3.get("zero_weight_events"), t3.get("zero_weight_change")
    if type(n) is not int or n < 0 or not isinstance(change, list) or len(change) != 16 \
            or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0 for x in change):
        bad.append("C-ZERO: not a number of events and sixteen changes")
    elif (n == 0 and any(change)) or (n and truth != N.GIBUU):
        bad.append("C-ZERO: the number of events does not fit the changes or the truth")
    elif max(change) > N.ZERO_LIMIT:
        bad.append("C-ZERO: a change is above the limit")
    return bad


def as_tier3(meta: dict) -> dict:
    """The record as Tier 3's own check expects it: without the third program's sum, which ``new_entries`` has checked."""
    t3 = dict(meta["tier3"], code_sha256={k: v for k, v in meta["tier3"]["code_sha256"].items() if k != "t3p139_probe.py"})
    return dict(meta, tier3=t3)


def products(runs: Path, listed: dict) -> dict:
    out = {}
    for arm, t, s in T.all_tasks():
        name = f"{arm}/{t}/{T.task_id(arm, t, s)}.npz"
        arrays, meta = load(runs / name, listed[name], name)
        try:
            bad = new_entries(meta, t) or R.meta_problems(as_tier3(meta), arrays, arm, t, s, REPO)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:
            bad = [f"the record has another form ({type(e).__name__})"]
        if bad:
            words = [re.split(r" \[|\{| shape|/", b)[0] for b in bad]  # never a value out of the record
            raise Refusal(f"product {name}: {'; '.join(words)}")
        out[(arm, t, s)] = (arrays, meta)
    zero = {s: {out[k][1]["tier3"]["zero_weight_events"] for k in out if k[1:] == (N.GIBUU, s)} for s in N.SPLITS}
    if any(len(n) != 1 for n in zero.values()):
        raise Refusal("C-ZERO: variants on one split count different numbers of events")
    return out


def check_truths(prods: dict, pairs: Path) -> dict:
    """C-PAIR and C-X. Only names and "equal" may leave this function."""
    done = {"C-PAIR": [], "C-X": []}
    for s in N.SPLITS:
        name = f"pair_gibuu_cv_half_s{s}.npz"
        half, _ = load(pairs / name, N.PAIRS[s], name)
        if not T.same(prods[("B0", N.GIBUU, s)][0][f"xs_k{N.PAIR_K}"], half["xsec_flat"])["pass"]:
            raise Refusal(f"C-PAIR: not equal, the study stops: {name}")
        done["C-PAIR"].append(name)
        for arm in A.ARMS:
            if not T.same(prods[(arm, N.GIBUU, s)][0]["xtrue_flat"], half["xtrue_flat"])["pass"]:
                raise Refusal(f"C-X: the truth is not equal, the study stops: {arm}, {name}")
            done["C-X"].append(T.task_id(arm, N.GIBUU, s))
    for arm in A.ARMS:
        if not T.same(prods[(arm, N.TILT, N.SPLITS[0])][0]["xtrue_flat"], prods[("B0", N.TILT, N.SPLITS[0])][0]["xtrue_flat"])["pass"]:
            raise Refusal(f"C-X: the tilt's truths are not equal, the study stops: {arm}")
        done["C-X"].append(T.task_id(arm, N.TILT, N.SPLITS[0]))
    return {k: {"pass": True, "equal": v} for k, v in done.items()}


# ------------------------------------------------------------------------------------------- C-P: the prior, twice
def prior_by_project(inputs: dict, split: int) -> np.ndarray:
    """The prior's cross section on the half that makes the pseudo-data, by the functions that made every product's truth."""
    import s5c_pseudo
    import s5n_pseudo
    n = len(inputs["w_truth"])
    return np.asarray(s5n_pseudo.true_xsec(inputs, s5c_pseudo.half_mask(n, s5c_pseudo.split_key_for(split)), np.ones(n)), float).ravel()


def other_half(n: int, split: int) -> np.ndarray:
    """The rows of that half: the lowest bit of splitmix64(row XOR key), written from its definition."""
    key = (split * 0x9E3779B1 + 0x5C5C) % (2**61 - 1)
    z = np.bitwise_xor(np.arange(n, dtype=np.uint64), np.uint64(key))
    with np.errstate(over="ignore"):
        for shift, factor in ((0, 0), (30, 0xBF58476D1CE4E5B9), (27, 0x94D049BB133111EB), (31, 1)):
            z = z + np.uint64(0x9E3779B97F4A7C15) if not shift else (z ^ (z >> np.uint64(shift))) * np.uint64(factor)
    return z % np.uint64(2) == 1


def prior_again(e: dict, split: int) -> np.ndarray:
    """The same cross section, from the arrays of the event file with numpy only: events per fine bin, divided by completeness, flux, targets, exposure
    and the bin's volume. The completeness is the events of this half divided by the file's ``denom_nd``, so in a bin with events they cancel."""
    edges = [np.asarray(e[f"edges_{i}"], float) for i in range(5)]
    shape = tuple(len(x) - 1 for x in edges)
    use = other_half(len(e["w_truth"]), split) & np.asarray(e["pass_truth"], bool)
    gen, weight = np.asarray(e["MCgen"])[use].astype(float), 2.0 * np.asarray(e["w_truth"], float)[use]
    index, inside = np.zeros(len(gen), np.int64), np.ones(len(gen), bool)
    for i, x in enumerate(edges):
        at = np.searchsorted(x, gen[:, i], side="right") - 1
        at[gen[:, i] == x[-1]] = shape[i] - 1  # the upper end belongs to the last bin
        inside &= (at >= 0) & (at < shape[i])
        index = index * shape[i] + np.clip(at, 0, shape[i] - 1)
    events = np.bincount(index[inside], weight[inside], math.prod(shape)).reshape(shape)
    volume = np.ones(shape)
    for i, x in enumerate(edges):
        volume = volume * np.diff(x).reshape([-1 if j == i else 1 for j in range(5)])
    flux = np.asarray(e["flux"], float).reshape(-1, 1, 1, 1, 1)
    selected = np.asarray(e["denom_nd"], float)
    exposure = flux * float(e["n_nucleons"]) * float(e["data_pot"]) * volume
    return np.where((events > 0) & (selected > 0) & (exposure > 0), 1e4 * selected / np.where(exposure > 0, exposure, 1), 0.0).ravel()


def priors(events: Path, M16: np.ndarray) -> dict:
    if events.is_symlink() or not events.is_file():
        raise Refusal("missing, or a symbolic link: --events")
    if T.sha256_path(events) != N.EVENTS[1]:
        raise Refusal("sha256 is not version 2's event file: --events")
    import s5c_unfold
    try:
        inputs = s5c_unfold.load_inputs(events)
        with np.load(events, allow_pickle=False) as z:
            e = {k: z[k] for k in ("MCgen", "pass_truth", "w_truth", "denom_nd", "flux", "data_pot", "n_nucleons", *(f"edges_{i}" for i in range(5)))}
    except Exception as x:
        raise Refusal(f"arrays cannot be read ({type(x).__name__}): --events")
    out = {}
    for s in N.SPLITS:
        first, second = M16 @ prior_by_project(inputs, s), M16 @ prior_again(e, s)
        if not (np.isfinite(first).all() and (first > 0).all()):
            raise Refusal(f"C-FIN: a prior cell value is not positive: split {s}")
        if not (np.abs(second / first - 1) <= PRIOR_TOL).all():
            raise Refusal(f"C-P: the two computations of the prior differ: split {s}")
        out[s] = first
    return out


# ------------------------------------------------------------------------------------------- the covariance
def matrices(files: dict | None = None) -> tuple[dict, np.ndarray, dict]:
    """{truth: {"without", "with"}} relative to the cells' values, the values f for the leak guard, and C-CT. ``files`` replaces COVARIANCE."""
    files = files or COVARIANCE
    try:
        fd = G.load("fd_f0_regrade", rn.ND / "fd_f0_regrade.py", G.FD_SHA)
    except (OSError, ValueError):
        raise Refusal("missing, or not at its pinned sha256: fd_f0_regrade.py")
    data = {k: pinned(*v) for k, v in files.items()}
    name, sha = rn.PINNED["fd_f0_readout.json"]
    check = G.check_135(fd, pinned(name, sha), G.read_pins(G.PINNED_135))
    cov = G.covariance({k: (Path(files[k][0]).name, d) for k, d in data.items()})
    f, _ = G.read_matrices(data["without"], G.KEYS["without"], Path(files["without"][0]).name)
    if files is not COVARIANCE:
        today, _ = G.read_matrices(pinned(*COVARIANCE["without"]), G.KEYS["without"], Path(COVARIANCE["without"][0]).name)
        if f.tobytes() != today.tobytes():
            raise Refusal(f"f isn't that of version 2's present file: {Path(files['without'][0]).name}")
    out = {}
    for truth, left in LEFT_OUT.items():
        s = np.zeros(16) if left is None else cov["S"][G.VERTICES.index(left)]
        out[truth] = {m: cov[m] - np.outer(s, s) for m in ("without", "with")}
        if any(np.linalg.eigvalsh(C).min() <= 0 for C in out[truth].values()):
            raise Refusal(f"C-FIN: the matrix is not positive definite: {truth}")
    return out, f, check


# ------------------------------------------------------------------------------------------- the table in section 4 of the rules
def for_the_note(q: dict, readings: dict, split: int) -> dict:
    """The value and the outcome of each row. The outcomes are the table's own, in its order."""
    def at(arm, truth, k, key="rho"):
        return q[(arm, truth, split)]["per_k"][k - 1][key]
    fractions = {t: at("B0", t, 5) for t in T.TRUTHS}
    if any(x is None for x in fractions.values()):
        raise Refusal("a missing fraction is not defined")
    mo, op = readings["TR-1"][N.GIBUU]["MO"], readings["TR-2"][N.TILT]
    rho_op, bars = readings["rho_OP"][N.TILT], readings["floor"]["bars"]
    if mo == "undefined" or op == "undefined":
        raise Refusal("a reading for the note is undefined")
    removed = {}
    for t in T.TRUTHS:
        rms = [at("B0", t, k, "rms_b") for k in range(1, 51)]
        k = min(range(6, 51), key=lambda i: rms[i - 1])
        removed[t] = {"rms_b_5": rms[4], "smallest_rms_b_6_to_50": rms[k - 1], "at": k, "share_removed": 1 - rms[k - 1] / rms[4]}
    most = max(removed, key=lambda t: removed[t]["share_removed"])
    carries = op == "step 2 carries the truth"
    return {
        "sec_4_1_missing_fractions": {t: {"rho": x, "print_as_less_than_0.05": abs(x) < 0.05} for t, x in fractions.items()},
        "sec_4_4_gibuu_missed_events": {
            "MO": mo, "Delta": readings["resolution"][N.GIBUU]["MO"]["Delta"], "limit": bars["MO"],
            "outcome": mo if mo in ("lowers the limit", "raises the limit") else "no effect"},
        "sec_4_4_tilt_second_classifier": {
            "OP": op, "rho_OP": rho_op, "limit": bars["OP"],
            "outcome": "carries the truth" if carries else f"does not carry the truth, with rho {'above' if rho_op > 0 else 'below'} 0"},
        "sec_3_1_five_to_fifty": {**removed, "outcome": (
            "less than a tenth for both truths" if all(x["share_removed"] < 0.1 for x in removed.values())
            else f"a tenth or more: {most}, {removed[most]['at']} iterations")},
    }


# ------------------------------------------------------------------------------------------- the reading
def read(a) -> tuple[dict, str]:
    if os.path.lexists(a.out):
        raise Refusal(f"exists: --out {a.out}")
    prr, old = start()
    import fd_f0_regrade as F  # the pinned one, which matrices() loads again from its checked bytes
    with N.at_139():
        listed, list_data = read_list(a.list, a.list_sha256)
        files = given_covariance(a) or COVARIANCE
        mats, f, ct = matrices(files)
        M16 = T._cell_matrix()
        prods = products(a.runs, listed)
        controls = check_truths(prods, a.pairs)
        for (arm, t, s), (arrays, _) in prods.items():
            bad = R.trace_controls(arrays, M16, A.ITERS[arm])
            if bad:
                raise Refusal(f"{T.task_id(arm, t, s)}: {'; '.join(bad)}")
        prior = priors(a.events, M16)
        q, integrals = {}, []
        for (arm, t, s), (arrays, _) in prods.items():
            X = M16 @ arrays["xtrue_flat"].astype(float)
            if not (np.isfinite(X).all() and (X > 0).all()):
                raise Refusal(f"C-FIN: a true cell value is not positive: {T.task_id(arm, t, s)}")
            both = {m: R.quantities(arrays, X, prior[s], C, A.ITERS[arm]) for m, C in mats[t].items()}
            for one, two in zip(both["without"]["per_k"], both["with"]["per_k"]):
                if two["chi2"] > one["chi2"] * (1 + 1e-9):
                    raise Refusal(f"fault, goes to the director: larger with the added term than without it: {T.task_id(arm, t, s)}")
                one["with_the_added_term"] = {k: two[k] for k in CHI2_KEYS}
            q[(arm, t, s)] = both["without"]
            integrals += [X, prior[s], *arrays["X16_push"], *arrays["X16_pull"]]
        rd = R.readings(q, prr)
        rd["floor"]["transfer"] += "; delta_t is carried over from 135 MeV"
        zero = {str(s): {"events": prods[("B0", N.GIBUU, s)][1]["tier3"]["zero_weight_events"],
                         "largest_change": max(max(prods[(arm, N.GIBUU, s)][1]["tier3"]["zero_weight_change"]) for arm in A.ARMS)} for s in N.SPLITS}
        out = {"schema": SCHEMA, "labels": R.LABELS, "verdict": "COMPLETE", "rules_sha256": N.RULES_SHA256,
               "controls": {**controls, "C-CT": ct, "C-P": {"pass": True, "limit": PRIOR_TOL}, "C-TRACE": {"pass": True}, "C-RECO": {"pass": True},
                            "C-ZERO": {"pass": True, "half": "the one that is unfolded", "splits": zero}, "products": {"pass": True},
                            "readings_at_135": {"pass": True, "from": READOUT_135[0]}},
               "readings": rd, "for_the_note": for_the_note(q, rd, N.SPLITS[0]), "for_the_note_at_135": old,
               "table": {f"{arm}/{t}/s{s}": v for (arm, t, s), v in q.items()}}
    F.LeakGuard(f, integrals).check("readout", out)
    out["inputs_sha256"] = {"list": rn.digest(list_data), "products": listed, "pairs": {str(s): h for s, h in N.PAIRS.items()}, "events": N.EVENTS[1],
                            "covariance": {k: v[1] for k, v in files.items()}, "readout_135": READOUT_135[1]}
    out["code_sha256"] = code_used()
    words = text(out)
    rn.write(a.out, {"readout.json": json.dumps(out, indent=1, allow_nan=False) + "\n", "readout.txt": words})
    return out, words


def given_covariance(a) -> dict | None:
    """The three files of the command line with their sums, as in COVARIANCE, or None. main() has seen to it that it is all or none."""
    if a.without is None:
        return None
    return {k: (str(getattr(a, k)), getattr(a, f"{k}_sha256")) for k in COVARIANCE}


def start() -> tuple[dict, dict]:
    """The rules, Tier 3's two readers and the readings at 135 MeV, before anything else is opened."""
    for name, sha in N.RULES_SHA256.items():
        pinned(RULES + name, sha)
    for rel, sha in {**TIER3_READERS, **{k: v for k, v in N.CODE_PINS.items()}}.items():
        pinned(rel, sha)
    try:
        prr = R.check_inputs(REPO)
    except R.Stop:
        raise Refusal("not at its pinned sha256: FD-PRR's readout")
    return prr, check_135(pinned(*READOUT_135), prr)


def code_used() -> dict:
    """Every file of this repository's code that is loaded now."""
    out = {}
    for m in list(sys.modules.values()):
        p = Path(getattr(m, "__file__", None) or "/").resolve()
        if p.suffix == ".py" and p.is_relative_to(REPO):
            out[str(p.relative_to(REPO))] = T.sha256_path(p)
    return dict(sorted(out.items()))


def note_text(x: dict) -> list[str]:
    a, b, c, d = (x[k] for k in ("sec_4_1_missing_fractions", "sec_4_4_gibuu_missed_events", "sec_4_4_tilt_second_classifier", "sec_3_1_five_to_fifty"))
    out = [f"Sec. 4.1, missing fraction, {t}: {v['rho']:.4f}{', printed as less than 0.05' if v['print_as_less_than_0.05'] else ''}" for t, v in a.items()]
    out.append(f"Sec. 4.4, GiBUU, missed events: {b['outcome']} (MO: {b['MO']}, Delta {b['Delta']:.4f}, limit {b['limit']:.4f})")
    out.append(f"Sec. 4.4, tilt, second classifier: {c['outcome']} (rho {c['rho_OP']:.4f}, limit {c['limit']:.4f})")
    out += [f"Sec. 3.1, {t}: RMS bias {d[t]['rms_b_5']:.5f} at 5 iterations, smallest after that {d[t]['smallest_rms_b_6_to_50']:.5f} at {d[t]['at']}, "
            f"share removed {d[t]['share_removed']:.4f}" for t in T.TRUTHS]
    return out + [f"Sec. 3.1: {d['outcome']}"]


def text(out: dict) -> str:
    lines = ["TRUE-WEIGHTS-139, reading, 139.57 MeV", "", "Rows of section 4:"] + note_text(out["for_the_note"])
    lines += ["", "The same rows from the committed 135 MeV readout:"] + note_text(out["for_the_note_at_135"])
    lines += ["", "Tier 3's readings, with version 2's files:", R.text(out).rstrip("\n"), "", "B0 and every variant, first split, chi2 without | with the added term:"]
    for (name, v) in out["table"].items():
        if name.endswith(f"/s{N.SPLITS[0]}"):
            for k in sorted({min(k, len(v["per_k"])) for k in (5, 50)}):
                r = v["per_k"][k - 1]
                w = r["with_the_added_term"]
                lines.append(f"{name}, {k} iterations: rho {r['rho']:.4f}, RMS bias {r['rms_b']:.5f}, chi2 {r['chi2']:.2f} (p {r['p']:.2g}) | "
                             f"{w['chi2']:.2f} (p {w['p']:.2g}), largest |z| {r['max_abs_z']:.2f} | {w['max_abs_z']:.2f}")
    zero = out["controls"]["C-ZERO"]["splits"]
    lines += ["", "C-ZERO, in the half that is unfolded: " + ", ".join(f"split {s}: {v['events']} events, largest change {v['largest_change']:.2g}"
                                                                       for s, v in zero.items())]
    lines += ["C-PAIR: five files equal. C-X, C-P, C-CT, C-TRACE, C-RECO: passed. The 135 MeV readings came out again.", "", "sha256 of the inputs:"]
    given = out["inputs_sha256"]
    lines += [f"{given['list']}  the list of the 36 products", f"{given['events']}  the event file", f"{given['readout_135']}  the 135 MeV readout"]
    lines += [f"{h}  {n}" for part in ("covariance", "pairs", "products") for n, h in given[part].items()]
    lines += ["sha256 of the code:"] + [f"{h}  {n}" for n, h in out["code_sha256"].items()]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--only-135", action="store_true")
    for name in ("--runs", "--list", "--pairs", "--events", "--out"):
        ap.add_argument(name, type=Path, action=G.Once)
    ap.add_argument("--list-sha256", action=G.Once)
    for k in COVARIANCE:
        ap.add_argument(f"--{k}", type=Path, action=G.Once)
        ap.add_argument(f"--{k}-sha256", action=G.Once)
    a = ap.parse_args(argv)
    cov = [getattr(a, n) for k in COVARIANCE for n in (k, f"{k}_sha256")]
    if any(x is not None for x in cov) and (a.only_135 or None in cov or not all(x.is_absolute() for x in cov[::2])):
        ap.error("another covariance: give all three files, as full paths, and their three sums, and not with --only-135")
    given = [getattr(a, k) is not None for k in ("runs", "list", "list_sha256", "pairs", "events", "out")]
    if any(given) if a.only_135 else not all(given):
        ap.error("give either --only-135 alone or all six of the others")
    try:
        with np.errstate(all="ignore"):  # what is not finite is refused, not printed as a warning
            words = "\n".join(note_text(start()[1])) + "\n" if a.only_135 else read(a)[1]
    except Refusal as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except R.Stop as e:
        print(f"REFUSED: Tier 3's control {e.control}", file=sys.stderr)
        return 2
    except Exception as e:  # never a traceback: its text could hold a number of the result
        print(f"REFUSED: unexpected {type(e).__name__}: t3p139_read.py", file=sys.stderr)
        return 2
    print(words, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
