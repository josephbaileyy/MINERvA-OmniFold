#!/usr/bin/env python3
"""Do two results in MINERvA's 205 reported muon bins agree? The bound rule of 29 December 2026 (RULE.md, sha256 72ed213f...), and nothing beyond it.

    python3 -I -B diff205.py prepare --first A.npz --second B.npz --out NEW_FOLDER [--use second --without TERM ...]
    python3 -I -B diff205.py read    --prepared FOLDER --expect-sha256 SHA --first A.npz --second B.npz --out NEW_FOLDER

A.npz and B.npz come from ens-build's step, one for each result. All values are integrals over the 205 bins, in cm^2 per nucleon:
  cells (205: numbers among the 14 x 16 bins), central (205), runs (names as in runs.tsv), variations (runs x 205), replicas (N x 205), seeds (N x 2: b, 100 + b),
  periods and period_truths (3 x 205, PA PB PC), exposure (3), flux_weights (100), and, needed
  in the first file only, V_without and V_with (205 x 205, without and with the scale factors) and added_share (205: events without a true q3 or W), meta (JSON: result, status, inputs)

prepare  makes V, the covariance of delta = ln(A / B), and everything that can be known without delta: the size expected by chance, the shift that the test
         would find, how much of each term is left. It never compares the two central values. Its folder is committed or its checksum sent before ``read``.
read     forms delta once, makes both tests and says which of the rule's four outcomes holds. It refuses files other than those that ``prepare`` had.

Both print checksums and checks, and no result. Every formula of a term is version 2's own, applied to delta variation by variation:
statistics cov with N - 1; bands s1_assemble.mat_cov (flux with the constraint's weights); generators the sum of s s^T around Tune v1; response mat_cov of the two runs
of each of version 2's four sources; the run periods (never in V, always beside it) fd_ct_5b_audit.p_block, with exp(delta) of each period, each result over its own
truth, as the ratio. The normalization cancels, and a control shows it."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_cresp  # noqa: E402
import fd_ct_5b_audit as au  # noqa: E402
import s1_assemble as sa  # noqa: E402

RULE = "72ed213fcea54bd6c7d935152752b1a9e952adcefc4232275a52d07b6b8073c6"
BINS = 205
P_LIMIT, SMALL, SINGLE, MIN_REPLICAS = 0.025, 0.32, 3.67, 1000          # section 3
DRAWS, SEED = 10_000, 20261229
P_PARALLEL, FIRST_TOO_SMALL = 16, 12                                    # bins in p-parallel; from the 13th, above 10 GeV/c, GiBUU has no effect
GENERATORS, TUNE, PERIODS = ("genie_mec", "nuwro", "gibuu"), "tune_v1", tuple(au.PER)
TERMS = ("statistics", "flux", "interaction", "detector weights", "shifted muon variables", "energy response", "starting shape")
SHAPE = "starting shape"


class Refused(SystemExit):
    pass


def refuse(why: str):
    raise Refused(f"STOP: {why}")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def mirrored(C: np.ndarray) -> np.ndarray:
    return np.tril(C) + np.tril(C, -1).T


# ------------------------------------------------------------------------------------------------------------------ the files

KEYS = {"cells", "central", "runs", "variations", "replicas", "seeds", "periods", "period_truths", "exposure", "flux_weights", "meta"}
FULL, OPTIONAL = {"V_without", "V_with"}, {"V_without", "V_with", "added_share"}


def expected() -> dict[str, str]:
    """Version 2's variations -> the rule's term."""
    out = {f"S1_{b}_{i}": "flux" if b == sa.FLUX else "detector weights" if b in sa.DETECTOR_BANDS else "interaction" for b, n in sa.EXPECT.items() for i in range(n)}
    out |= {f"lat_{b}_{i}": "shifted muon variables" for b in sa.LATERAL_BANDS for i in (0, 1)}
    out |= {f"mp1s1_{s}_{e}": "energy response" for s in build_cresp.PRIMARY for e in ("m1", "p1")}
    return out | {f"ms139_{g}": SHAPE for g in (TUNE, *GENERATORS)}


def ignored(name: str) -> bool:
    """Runs of runs.tsv that are no part of V: the response's zero run and variant, the periods (they have their own key), replicas and checks."""
    return name.startswith(("5b_", "five_", "data_")) or name.startswith("mp1s1_") and name.split("_")[1] in ("zero", *build_cresp.VARIANT)


def load(path, what: str) -> dict:
    """One result's file, with its form checked. Afterwards d["row"] gives each variation's row, d["term"] its term."""
    raw = Path(path).read_bytes()
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        d = {k: z[k] for k in z.files}
    if not KEYS <= set(d) <= KEYS | OPTIONAL or len(FULL & set(d)) == 1:
        refuse(f"{what}: these keys are missing or unknown: {sorted(set(d) ^ (KEYS | OPTIONAL))}")
    d["meta"], d["sha256"] = json.loads(str(d["meta"])), sha(raw)
    if d["meta"].get("status") not in ("REAL", "MADE UP"):
        refuse(f"{what}: neither REAL nor MADE UP")
    names, m = [re.sub(r"_b-_j-$", "", str(x)) for x in d["runs"]], d["replicas"].shape[0]
    shapes = {**{k: (BINS,) for k in ("cells", "central", "added_share")}, "variations": (len(names), BINS), "replicas": (m, BINS), "seeds": (m, 2), "periods": (3, BINS),
              "period_truths": (3, BINS), "exposure": (3,), "flux_weights": (sa.EXPECT[sa.FLUX],), "V_without": (BINS, BINS), "V_with": (BINS, BINS)}
    for k, s in shapes.items():
        if k in d and (d[k].shape != s or not np.isfinite(d[k]).all()):
            refuse(f"{what}: {k} has the shape {d[k].shape}, not {s}, or isn't finite")
    for k in ("central", "variations", "replicas", "periods", "period_truths", "exposure"):
        if not (d[k] > 0).all():
            refuse(f"{what}: {k} has a value that isn't above zero")
    if (d["flux_weights"] < 0).any() or d["flux_weights"].sum() <= 0 or abs(d["exposure"].sum() - 1) > 1e-9 or (d.get("added_share", np.zeros(1)) < 0).any():
        refuse(f"{what}: a flux weight or a share of events is below zero, or the exposure shares don't add up to 1")
    if (np.diff(d["cells"]) <= 0).any():
        refuse(f"{what}: the bins aren't in their order")
    want = expected()
    known = [n for n in names if n in want]
    other = [n for n in names if n not in want and not ignored(n)]
    if other or len(set(names)) != len(names):
        refuse(f"{what}: a run is there twice, or isn't version 2's: {other[:3]}")
    d["row"], d["term"] = {n: names.index(n) for n in known}, {n: want[n] for n in known}
    for k in FULL & set(d):
        if problem(d[k]):
            refuse(f"{what}: {k} is {problem(d[k])}")
    return d


def problem(C: np.ndarray) -> str | None:
    """Control 4, version 2's limits."""
    if not np.isfinite(C).all() or np.abs(C - C.T).max() > 1e-12 * np.abs(C).max():
        return "not finite and symmetric"
    e = np.linalg.eigvalsh((C + C.T) / 2)
    return "with a negative eigenvalue" if e.min() < -1e-12 * e.max() else None


def same_runs(a: dict, b: dict, without: tuple) -> None:
    """Control 2. A term in ``without`` is left out on both sides, so its runs may be missing."""
    need = {n for n, t in expected().items() if t not in without}
    for d, who in ((a, "first"), (b, "second")):
        if need - set(d["row"]):
            refuse(f"the {who} result lacks {len(need - set(d['row']))} variations, e.g. {min(need - set(d['row']))}")
    if not np.array_equal(a["seeds"], b["seeds"]):
        refuse("the replicas' seeds or their order differ between the two results")
    if len({tuple(s) for s in a["seeds"].tolist()}) != len(a["seeds"]) or not np.array_equal(a["seeds"][:, 1], a["seeds"][:, 0] + 100):
        refuse("a replica is there twice, or its second seed isn't 100 + b")
    if not np.array_equal(a["cells"], b["cells"]):
        refuse("the two results have different bins")
    if np.abs(a["exposure"] - b["exposure"]).max() > 1e-6 or not np.array_equal(a["flux_weights"], b["flux_weights"]):
        refuse("the exposure shares or the flux weights differ")


# ------------------------------------------------------------------------------------------------------------------ V

def with_total(X: np.ndarray) -> np.ndarray:
    """The 205 integrals and, as the 206th number, their sum."""
    X = np.atleast_2d(X)
    return np.concatenate([X, X.sum(1, keepdims=True)], 1)


def logs(a: np.ndarray, b: np.ndarray | None) -> np.ndarray:
    return np.log(with_total(a)) - (0 if b is None else np.log(with_total(b)))


def terms_of(a: dict, b: dict | None, without: tuple = ()) -> dict[str, np.ndarray]:
    """Each term's covariance of ln(a / b), or of ln(a) alone: 206 x 206, the last row is the total's."""
    def rows(names):
        return logs(a["variations"][[a["row"][n] for n in names]], None if b is None else b["variations"][[b["row"][n] for n in names]])

    out = {"statistics": np.cov(logs(a["replicas"], None if b is None else b["replicas"]), rowvar=False, ddof=1)}
    bands: dict = {}
    for n, t in expected().items():
        bands.setdefault((t, n.rpartition("_")[0]), []).append(n)
    for (t, band), names in bands.items():
        if t not in without and t != SHAPE:
            out[t] = out.get(t, 0) + sa.mat_cov(rows(names), a["flux_weights"] if t == "flux" else None)
    r = rows([f"ms139_{g}" for g in (TUNE, *GENERATORS)])
    s = r[1:] - r[0]
    return {t: mirrored(C) for t, C in {**out, SHAPE: s.T @ s}.items()}


def period_term(a: dict, b: dict) -> np.ndarray:
    """Version 2's p_block with exp(delta) of each period as the ratio: (A_P / its truth) / (B_P / its truth)."""
    r = np.exp(logs(a["periods"], a["period_truths"]) - logs(b["periods"], b["period_truths"]))
    return mirrored(au.p_block(dict(zip(PERIODS, r)), dict(zip(PERIODS, map(float, a["exposure"]))))[0])


def k_of(e: np.ndarray) -> float:
    return float(au.kfac(dict(zip(PERIODS, map(float, e)))))


def relative(d: dict, V: np.ndarray) -> np.ndarray:
    """u: the relative uncertainty of the 205 bins and of their sum."""
    return np.append(np.sqrt(np.diag(V)) / d["central"], np.sqrt(V.sum()) / d["central"].sum())


# ------------------------------------------------------------------------------------------------------------------ the tests

def hotelling(T2: float, n: int, p: int = BINS) -> float:
    return float(stats.f.sf(T2 * (n - p) / (p * (n - 1)), p, n - p))


def chi2(x: np.ndarray, C: np.ndarray) -> float:
    return float((np.linalg.solve(np.linalg.cholesky(C), x) ** 2).sum())


def tests(delta: np.ndarray, V: np.ndarray, n: int) -> dict:
    """Both tests of section 3. With fewer than 1,000 replicas there is no joint one."""
    sd = float(np.sqrt(V[-1, -1]))
    out = {"total": {"sigma": float(delta[-1] / sd), "p": float(2 * stats.norm.sf(abs(delta[-1]) / sd))}, "joint": None}
    if n >= MIN_REPLICAS:
        T2 = chi2(delta[:-1], V[:-1, :-1])
        out["joint"] = {"T2": T2, "p": hotelling(T2, n)}
    for t in out.values():
        if t:
            t["found"] = t["p"] < P_LIMIT
    return out


def sizes(delta: np.ndarray, u: np.ndarray) -> dict:
    """Section 3: |delta| / u for the total, and the rms of delta_b / u_b."""
    return {"total": float(abs(delta[-1]) / u[-1]), "bins": float(np.sqrt(np.mean((delta[:-1] / u[:-1]) ** 2)))}


def outcome(t: dict, size: dict) -> dict:
    """Section 4: each test with its own size. Without a joint test only the total counts."""
    kinds = {"total": "total"} | ({"joint": "bins"} if t["joint"] else {})
    found = [k for k in kinds if t[k]["found"]]
    small = {k: size[s] <= SMALL for k, s in kinds.items()}
    out = {"found": found, "small": small}
    if not found:
        n = 1 if all(small.values()) else 2
    else:
        n = 3 if all(small[k] for k in found) else 4
    out["too_weak_for"] = [k for k in kinds if n == 3 and k not in found and not small[k]]
    return {"outcome": n, **out}


SAY = {1: "The two results agree within the uncertainties that they don't share.",
       2: "The test finds no difference, but is too weak to call this agreement.",
       3: "The results differ by more than their separate uncertainties explain, but by little compared with the uncertainty we quote.",
       4: "The results disagree."}
NAMES = {"total": "the total cross section", "joint": "the 205 bins together"}


def words(o: dict, interval: tuple, shape: dict, period: dict) -> list[str]:
    """The rule's sentences, in the rule's order. ``shape``, ``period``: the outcomes without the starting-shape term and with the run-period term."""
    out = [SAY[o["outcome"]]]
    if o["outcome"] >= 3:
        out[0] += f" Found in: {' and '.join(NAMES[k] for k in o['found'])}."
    if o["outcome"] == 4:
        big = [k for k in o["found"] if not o["small"][k]]
        out[0] += f" Not small in: {' and '.join(NAMES[k] for k in big)}. The note says so wherever it names one result as a check of the other."
    out += [f"For {NAMES[k]} the test finds nothing, but is too weak to call this agreement." for k in o["too_weak_for"]]
    if period["outcome"] != o["outcome"] or period["found"] != o["found"]:
        said = SAY[period["outcome"]] + (f" Found in: {' and '.join(NAMES[k] for k in period['found'])}." if period["found"] else "")
        out.append(f"With the run-period term, which counts part of the statistics twice, the outcome would be {period['outcome']}: {said}")
    if o["outcome"] == 1:
        out.append(f"95% interval for the total, in units of our uncertainty: {interval[0]:+.2f} to {interval[1]:+.2f}.")
        if max(abs(x) for x in interval) > SMALL:
            out.append(f"A difference larger than {SMALL} of our uncertainty isn't excluded.")
    if set(shape["found"]) - set(o["found"]):
        out.append("They agree only because the choice of starting simulation counts as an uncertainty." if not o["found"] else
                   f"In {' and '.join(NAMES[k] for k in shape['found'] if k not in o['found'])} they agree only because the choice of starting simulation counts as an uncertainty.")
    return out


# ------------------------------------------------------------------------------------------------------------------ prepare

def normalization_cancels(a: dict, b: dict) -> float:
    """Control 3: the largest change of delta when both results are 1.4% higher. Only the change is looked at."""
    return float(np.abs((logs(1.014 * a["central"], a["central"]) - logs(1.014 * b["central"], b["central"]))).max())


def prepare(a: dict, b: dict, use: str, without: tuple) -> tuple[dict, dict]:
    if use == "main" and without:
        refuse("the main comparison needs every term; only the second use may leave one out")
    if SHAPE in without or "statistics" in without:
        refuse("the statistics and the starting shape can't be left out: the rule's tests are defined with them")
    if len({a["meta"]["status"], b["meta"]["status"]}) != 1:
        refuse("one file holds made-up numbers and the other doesn't")
    want = ("five variables", "muon only") if use == "main" else ("muon only", "binned IBU")
    if (a["meta"].get("result"), b["meta"].get("result")) != want:
        refuse(f"the files are {a['meta'].get('result')!r} and {b['meta'].get('result')!r}, not {want}")
    if not FULL <= set(a) or use == "main" and "added_share" not in a:
        refuse("the first file lacks its full covariance or its share of events without a true q3 or W")
    same_runs(a, b, without)
    parts, own = terms_of(a, b, without), terms_of(a, None, without)
    V, per, n = mirrored(sum(parts.values())), period_term(a, b), a["replicas"].shape[0]
    for name, C in {**parts, "V": V[:-1, :-1], "V without the starting shape": (V - parts[SHAPE])[:-1, :-1], "V with the run periods": (V + per)[:-1, :-1]}.items():
        if problem(C):
            refuse(f"{name} is {problem(C)}")
    off = normalization_cancels(a, b)
    if off > 1e-12:
        refuse(f"the normalization doesn't cancel: {off:.1e}")
    u, us = relative(a, a["V_without"]), relative(a, a["V_with"])
    if (us < u * (1 - 1e-9)).any():
        refuse("the scale factors make an uncertainty smaller")
    sd = np.sqrt(np.diag(V))
    rng = np.random.default_rng(SEED)
    e, E = np.linalg.eigh(V[:-1, :-1])                                  # and not Cholesky: with few replicas V has no inverse
    z = rng.standard_normal((DRAWS, BINS)) @ (E * np.sqrt(np.clip(e, 0, None))).T
    beyond = (np.abs(z) > 2 * sd[:-1]).sum(1)
    chance = {}
    for name, x in (("without", u), ("with", us)):
        rms = np.sqrt(np.mean((z / x[:-1]) ** 2, 1))
        chance[name] = {"total": float(np.sqrt(2 / np.pi) * sd[-1] / x[-1]), "bins": float(rms.mean()), "total_95": float(1.959963984540054 * sd[-1] / x[-1]), "bins_95": float(np.quantile(rms, .95))}
    see = float((stats.norm.isf(P_LIMIT / 2) + stats.norm.ppf(.8)) * sd[-1])
    left = {}
    for t, C in parts.items():
        s, o = np.sqrt(np.diag(C)), np.sqrt(np.diag(own[t]))
        q = np.divide(s, o, out=np.zeros_like(s), where=o > 0)
        left[t] = {"percent_of_the_cross_section": {"median_bin": float(100 * np.median(s[:-1])), "total": float(100 * s[-1])},
                   "left_of_the_first_results_own": {"median_bin": float(np.median(q[:-1])), "total": float(q[-1])},
                   "share_of_V": {"mean_over_bins": float(np.mean(np.diag(C)[:-1] / np.diag(V)[:-1])), "total": float(C[-1, -1] / V[-1, -1])}}
    stat = np.diag(parts["statistics"])
    doc = {"schema": "diff205-prepared/1", "rule_sha256": RULE, "status": a["meta"]["status"], "use": use, "first": a["sha256"], "second": b["sha256"], "replicas": n,
           "joint_test": n >= MIN_REPLICAS, "left_out": {t: "left out on both sides: that can only make a difference easier to find" for t in without},
           "size_expected_by_chance": chance, "small_can_hardly_be_reached": [k for k in (("total", "bins") if n >= MIN_REPLICAS else ("total",)) if chance["without"][k] > SMALL],
           "shift_of_the_total_found_in_80_percent": {"percent": 100 * float(np.expm1(see)), "of_our_uncertainty": see / float(u[-1])},
           "terms": left,
           "run_periods": {"term_over_statistics_mean_over_bins": float(np.mean(np.diag(per)[:-1] / stat[:-1])), "total": float(per[-1, -1] / stat[-1]), "expected_if_the_periods_dont_differ": 2 * k_of(a["exposure"])},
           "beyond_2_sigma_by_chance": {"mean": float(beyond.mean()), "central_90_percent": [int(x) for x in np.quantile(beyond, [.05, .95])]},
           "starting_shape_too_small": {"bins": int((a["cells"] % P_PARALLEL >= FIRST_TOO_SMALL).sum()), "why": "GiBUU has no effect above p-parallel = 10 GeV/c"},
           "events_without_a_true_q3_or_W": {"share_median": float(np.median(a["added_share"])), "share_largest": float(a["added_share"].max())} if "added_share" in a else None,
           "controls": {"same variations and seeds": True, "normalization_max_change_of_delta": off, "V symmetric, no negative eigenvalue": True}}
    arrays = {"V": V, "V_periods": per, "u": u, "u_with": us, **{f"term/{t}": C for t, C in parts.items()}, "bins": a["cells"], **({"added_share": a["added_share"]} if "added_share" in a else {}), "too_small": a["cells"] % P_PARALLEL >= FIRST_TOO_SMALL}
    return doc, arrays


# ------------------------------------------------------------------------------------------------------------------ read

def read(a: dict, b: dict, doc: dict, z: dict) -> tuple[dict, np.ndarray]:
    delta, V, n = logs(a["central"], b["central"])[0], z["V"], doc["replicas"]
    main, noshape, period = (tests(delta, C, n) for C in (V, V - z[f"term/{SHAPE}"], V + z["V_periods"]))
    size, size_with = sizes(delta, z["u"]), sizes(delta, z["u_with"])
    o, os_, op = (outcome(t, size) for t in (main, noshape, period))
    sd = np.sqrt(np.diag(V))
    pull, half = delta[:-1] / sd[:-1], 1.959963984540054 * sd[-1]
    interval = tuple(float((delta[-1] + s * half) / z["u"][-1]) for s in (-1, 1))
    single = [{"bin": int(z["bins"][i]), "sigma": float(pull[i]), "starting_shape_too_small": bool(z["too_small"][i])} for i in np.flatnonzero(np.abs(pull) > SINGLE)]
    return {"schema": "diff205/1", "rule_sha256": RULE, "status": doc["status"], "use": doc["use"], "outcome": o, "what_we_say": words(o, interval, os_, op),
            "tests": main, "without_the_starting_shape": {"tests": noshape, "outcome": os_}, "with_the_run_period_term": {"tests": period, "outcome": op},
            "size": size, "size_with_the_scale_factors": size_with, "outcome_with_the_scale_factors_in_the_size": outcome(main, size_with)["outcome"],
            "total": {"delta_percent": 100 * float(np.expm1(delta[-1])), "interval_95_of_our_uncertainty": interval},
            "bins_beyond_2_sigma": {"number": int((np.abs(pull) > 2).sum()), "by_chance": doc["beyond_2_sigma_by_chance"], "note": "decides nothing"},
            "single_bins_beyond_3.67_sigma": single, "prepared": doc}, delta


def summary(r: dict) -> str:
    p, t = r["prepared"], r["tests"]
    f = lambda x: f"{x:.3g}"  # noqa: E731
    lines = [f"# Outcome {r['outcome']['outcome']} of the rule for the 205 muon bins ({r['status']})", "", *(f"- {s}" for s in r["what_we_say"]), "",
             "| | total | 205 bins together |", "|---|---|---|"]
    for name, x in (("p (limit 0.025)", t), ("p without the starting shape", r["without_the_starting_shape"]["tests"]), ("p with the run periods", r["with_the_run_period_term"]["tests"])):
        lines.append(f"| {name} | {f(x['total']['p'])} | {f(x['joint']['p']) if x['joint'] else 'no joint test'} |")
    c = p["size_expected_by_chance"]
    lines += [f"| size (small: at most 0.32) | {r['size']['total']:.2f} | {r['size']['bins']:.2f} |", f"| size expected by chance | {c['without']['total']:.2f} | {c['without']['bins']:.2f} |",
              f"| size with the scale factors | {r['size_with_the_scale_factors']['total']:.2f} | {r['size_with_the_scale_factors']['bins']:.2f} |", ""]
    if p["small_can_hardly_be_reached"]:
        lines += [f"**\"Small\" could hardly be reached** for: {', '.join(p['small_can_hardly_be_reached'])}. The size expected by chance is already above 0.32.", ""]
    q, s, n = p["run_periods"], p["shift_of_the_total_found_in_80_percent"], r["bins_beyond_2_sigma"]
    lines += [f"- A shift of the total by {s['percent']:.2f}% ({s['of_our_uncertainty']:.2f} of our uncertainty) would be found in 80% of cases.",
              f"- Run periods: the term is {q['term_over_statistics_mean_over_bins']:.2f} times the statistical variance; {q['expected_if_the_periods_dont_differ']:.2f} is expected if the periods don't differ.",
              f"- {n['number']} bins beyond 2 sigma; by chance {n['by_chance']['central_90_percent'][0]} to {n['by_chance']['central_90_percent'][1]}. It decides nothing.",
              f"- Single bins beyond 3.67 sigma: {', '.join(str(x['bin']) + (' (starting shape too small)' if x['starting_shape_too_small'] else '') for x in r['single_bins_beyond_3.67_sigma']) or 'none'}.", ""]
    lines += ["| term | left of the first result's own, median bin | total | share of V, bins |", "|---|---|---|---|"]
    lines += [f"| {k} | {v['left_of_the_first_results_own']['median_bin']:.2f} | {v['left_of_the_first_results_own']['total']:.2f} | {v['share_of_V']['mean_over_bins']:.2f} |" for k, v in p["terms"].items()]
    lines += [f"\nLeft out: {k}. {v}." for k, v in p["left_out"].items()]
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------------------------------------ the command

def packed(a: dict) -> bytes:
    buf = io.BytesIO()
    np.savez(buf, **a)
    return buf.getvalue()


def dump(doc) -> bytes:
    return (json.dumps(doc, indent=1, allow_nan=False) + "\n").encode()


def write(out: Path, files: dict[str, bytes]) -> None:
    os.umask(0o077)
    out.mkdir()
    for name, raw in files.items():
        with open(out / name, "xb") as f:
            f.write(raw)
        print(sha(raw), out / name)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    for name in ("prepare", "read"):
        p = sub.add_parser(name, allow_abbrev=False)
        for k in ("--first", "--second", "--out"):
            p.add_argument(k, type=Path, required=True)
        if name == "prepare":
            p.add_argument("--use", choices=("main", "second"), default="main")
            p.add_argument("--without", action="append", default=[], choices=TERMS)
        else:
            p.add_argument("--prepared", type=Path, required=True)
            p.add_argument("--expect-sha256", required=True, help="of the folder's prepared.json")
    c = ap.parse_args(argv)
    if os.path.lexists(c.out):
        refuse(f"{c.out} exists")
    a, b = load(c.first, "the first result"), load(c.second, "the second result")
    code = {Path(m).name: sha(Path(m).read_bytes()) for m in (__file__, sa.__file__, au.__file__, build_cresp.__file__)}
    if c.step == "prepare":
        doc, arrays = prepare(a, b, c.use, tuple(c.without))
        raw = packed(arrays)
        write(c.out, {"V.npz": raw, "prepared.json": dump({**doc, "V_npz": sha(raw), "program_sha256": code})})
        print(f"PREPARED ({doc['status']}): {doc['replicas']} replicas, joint test {'yes' if doc['joint_test'] else 'no'}. The central values weren't compared")
        return 0
    raw = (c.prepared / "prepared.json").read_bytes()
    doc, vraw = json.loads(raw), (c.prepared / "V.npz").read_bytes()
    if sha(raw) != c.expect_sha256 or doc.get("schema") != "diff205-prepared/1":
        refuse("this isn't the prepared file whose checksum was given")
    if (doc["rule_sha256"], doc["first"], doc["second"], doc["V_npz"], doc["program_sha256"]) != (RULE, a["sha256"], b["sha256"], sha(vraw), code):
        refuse("the rule, a file or the program isn't the one that was prepared")
    with np.load(io.BytesIO(vraw), allow_pickle=False) as z:
        z = {k: z[k] for k in z.files}
    again, arrays = prepare(a, b, doc["use"], tuple(doc["left_out"]))
    if np.abs(arrays["V"] - z["V"]).max() > 1e-12 * np.abs(z["V"]).max():
        refuse("V can't be made again from the files")
    r, delta = read(a, b, doc, z)
    r |= {"prepared_sha256": c.expect_sha256}
    write(c.out, {"readout.json": dump(r), "SUMMARY.md": summary(r).encode(), "delta.npz": packed({"delta": delta, "sigma": np.sqrt(np.diag(z["V"])), "bins": z["bins"]})})
    print(f"READ ({doc['status']}): the outcome is in {c.out}/SUMMARY.md. All controls passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
