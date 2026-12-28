#!/usr/bin/env python3
"""DECLARATION JOINT205-139: how often the joint region of the 205 muon bins contains the truth at 139.57 MeV, with 2,000 statistical replicas per tune.

    joint205_139.py prepare <files> --out NEW_DIR
    joint205_139.py read    <files> --prepared DIR/prepare.json --expect-prepared-sha256 H --first-readout F --own-readout F --first-table F (each with
                            its --expect-...-sha256 H) --out NEW_DIR

<files>: --producer-repo M' --expect-pins-sha256 H --root DIR --assembly F --data-files LIST.json, and three groups of members, each with its folders
--G-unfolds and --G-unions and its verdict --G-class (LIST.json and the verdicts with --expect-...-sha256 H):
    first   the main run's 1,060 members, with the stand-in weights of the missed events (class139.py)
    own     the same with the 334 repeated variations (class_own139.py). THIS ONE DECIDES (section 1)
    new     the 3,900 new statistical replicas (class_stat139.py)

prepare   the covariance at each tune in four forms (own or first weights, 205 or 198 bins), the conditions for a joint count, the targets, and the
          estimation-noise contents for the one that decides. It opens no pseudo-experiment but to compare its sha256. Its record is written before any error
          of a pseudo-experiment is formed (section 5, point 5)
read      builds the same covariances again, compares them with the stored ones (1e-12 of each pair of sigmas), and then forms the errors: the counts, the rule,
          and what is printed beside

The arithmetic is V2-COVCMP's (v2_covcmp.py), V2-F2D's (v2_f2d_grade.py) and the muon step's (muon139.py), unchanged. Controls of section 8, each a stop with
nothing written: 1 and 3 in the readers; 2 and 5 from the new replicas' verdict and headers; 4 on the sixteen cells, in ``read``; 6 on made-up numbers, in both.

Standard output has checksums only; the numbers are in the files. MEASURES, when run: a joint count per tune. CANNOT AUTHORIZE: a change to an error bar, a
central value, a factor or which result leads, or a sentence in the note. Exit: 0 written, 3 STOP.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import class139 as c139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import muon139  # noqa: E402
import read139  # noqa: E402
from hadronic139 import stop_line  # noqa: E402
from read139 import need  # noqa: E402

SCHEMA = "ll5d139-joint205/1"
DECLARATION_SHA256 = "0bb1f357185b1023174090a7a974bfca2f218a4f1ce985a5434a2c87e0738f50"
RC_STOP = 3
#: section 3: the seeds of the targets. Both weightings use the same
SEEDS = {("g18", 205): 4_851_110, ("g18", 198): 4_851_120, ("ar23", 205): 4_851_210, ("ar23", 198): 4_851_220}
N_VECTORS = 2_000_000
N_OLD, N_ALL, N_CONTROLS = 50, 2000, 8
ALPHA = 0.025                                                       # section 4, per tune
WEIGHTS = ("own", "first")                                          # own decides
N_MATRICES, N_ERRORS = 1000, 20_000                                 # section 5, point 5
MATRICES = "covariances.npz"
SCHEMA_NEW = "ll5d139-stat-class/1"                                 # class_stat139.SCHEMA


def programs() -> SimpleNamespace:
    v, run = muon139.covcmp()
    import v2_f2d_grade
    need(v2_f2d_grade.fn is v.null, "v2_f2d_grade uses another copy of LL5D's modules")
    return SimpleNamespace(v=v, run=run, f2d=v2_f2d_grade)


# ------------------------------------------------------------------------------------------------------------ the files

def group(a, g: str) -> SimpleNamespace:
    """The arguments that muon139.listed takes, for one of the two groups of 1,060."""
    return SimpleNamespace(unfolds=getattr(a, f"{g}_unfolds"), unions=getattr(a, f"{g}_unions"), class_verdict=getattr(a, f"{g}_class"),
                           expect_class_verdict_sha256=getattr(a, f"expect_{g}_class_sha256"), data_files=a.data_files, expect_data_files_sha256=a.expect_data_files_sha256, root=a.root)


def new_replicas(a, b) -> dict[str, dict]:
    """Controls 2 and 5: the class verdict of the new replicas is a PASS beside this main run, with the eight old ones equal, and it holds 51 to 2,000 once each."""
    d = json.loads(read139.pinned(a.new_class, a.expect_new_class_sha256))
    need((d.get("schema"), d.get("definition"), d.get("verdict"), d.get("failed"), d.get("main_class_sha256")) == (SCHEMA_NEW, "139", "PASS", [], a.expect_first_class_sha256),
         "the new replicas' class verdict is not a PASS beside this main run")
    need(d.get("controls_equal") == N_CONTROLS, "control 2: not all existing replicas came back equal")
    ids = {b.product_name(t, "stat", str(i)): (t, i) for t in b.TRUTHS for i in range(N_OLD + 1, N_ALL + 1)}
    need(all(sorted(d.get(k, {})) == sorted(ids) for k in ("products", "unions")), f"control 5: the new replicas are not {N_OLD + 1} to {N_ALL} of each tune")
    return {n.removesuffix(".npz"): {"product": (a.new_unfolds / n, d["products"][n]), "union": (a.new_unions / n.replace(".npz", ".union.npz"), d["unions"][n]),
                                     "says": c139.expected_meta({"truth": t, "role": "stat", "item": str(i)})} for n, (t, i) in ids.items()}


def members(a, m: dict) -> dict[str, dict]:
    """Every file with its sha256. The first group's variations stand beside the own ones under ``first:``; everything else has to be the same in both groups."""
    own, first, b = muon139.listed(group(a, "own"), m), muon139.listed(group(a, "first"), m), m["ll5d_b"]
    d = json.loads(read139.pinned(a.own_class, a.expect_own_class_sha256)).get("own_weights") or {}
    need(d.get("old_class_sha256") == a.expect_first_class_sha256, "the class verdict with the missed events' own weights was not made from this main run")
    need("own_weights" not in json.loads(read139.pinned(a.first_class, a.expect_first_class_sha256)), "the first group is not the main run's")
    sums = lambda e: [e[k][1] for k in ("product", "union")]  # noqa: E731
    differ = {n for n in own if sums(own[n]) != sums(first[n])}
    need(differ and all(own[n]["says"].get("role") == "block" for n in differ), "the two groups differ in something else than the variations, or don't differ")
    out = {**own, **{f"first:{n}": first[n] for n in differ}, **new_replicas(a, b)}
    for t in b.TRUTHS:                                               # the seeds of the old ones too
        for i in b.STAT_REPLICAS:
            out[f"ll5d_{t}_stat_{i}"]["says"] = c139.expected_meta({"truth": t, "role": "stat", "item": str(i)})
    return out


def is_toy(e: dict) -> bool:
    return e["says"].get("role") == "toy"


def load(a, m: dict, p, toys: bool) -> dict:
    """Every member in the bins, after controls 1 and 3 and those of the muon step that need no covariance. Without ``toys`` no pseudo-experiment is opened here."""
    v, run, sa = p.v, p.run, m["sa"]
    ms = {n: e for n, e in members(a, m).items() if toys or not is_toy(e)}
    files = run.Files()
    cells = run.reported(files)
    files.repo("h2_definition")
    files.repo("flux_constraint")
    place, w_flux = run.Place(cells, v.REPO / run.PINS["h2_definition"][0]), sa.flux_weights(v.REPO / run.PINS["flux_constraint"][0])
    scale, flux = run.minos_scales(files)
    scale = {k.removesuffix(".union.npz"): x for k, x in scale.items()}
    got = {n: muon139.read_member(n, e, files, place, v, scale.get(n)) for n, e in ms.items()}
    need(all(g["input"] == sa.INPUT_NPZ_SHA256 for n, g in got.items() if not n.startswith("lat_")), "a member was not made from the 139 input")
    need(len({g["input"] for n, g in got.items() if n.startswith("lat_")} | {sa.INPUT_NPZ_SHA256}) == 11, "two lateral endpoints share an input, or use the central's")
    need(all(got[n]["flux"] == flux for n in scale), "the MINOS factors were made for another flux")
    z = files.npz(a.assembly, m["fs"].S1_NPZ_SHA256, "assembly")
    need(np.array_equal(place.U.astype(np.float32), np.asarray(z["U"]).astype(np.float32)), "the assembly has other cells")
    ends = {b: got[f"lat_{b}_1_b-_j-"]["X"]["cells"] - got[f"lat_{b}_0_b-_j-"]["X"]["cells"] for b in sa.LATERAL_BANDS}
    signs = v.lateral_signs(v.s1_lateral_vectors({b: z[f"C_lat_{b}"] for b in sa.LATERAL_BANDS}), ends)
    return {"got": got, "cells": cells, "w_flux": w_flux, "signs": signs, "seen": files.seen, "resum": max(g["resum"] for g in got.values())}


# ------------------------------------------------------------------------------------------------------ the covariances

def covariance(t: str, weights: str, replicas, where: str, keep, w: dict, m: dict, v) -> dict:
    """v2_covcmp.rebuild at one tune, as muon139.one_tune calls it, for either weighting, any replicas, and the bins ``keep``."""
    got, sa = w["got"], m["sa"]
    x = lambda n: got[n]["X"][where][keep]  # noqa: E731
    lateral = {}
    for band in sa.LATERAL_BANDS:
        d = x(f"lat_{band}_1_b-_j-") - x(f"lat_{band}_0_b-_j-")
        lateral[band] = np.zeros_like(d) if w["signs"][band] is None else w["signs"][band] * d / 2
    fraction = v.model_fraction(x("L-5D-PV_e_tune_v1"), {k: x(f"L-5D-PV_e_{k}") for k in muon139.VERTICES})

    def block(n):
        old = f"first:{n}"
        return x(old if weights == "first" and old in got else n)
    return v.rebuild(x(f"ll5d_{t}_central_T"), x(f"ll5d_{t}_seed_T"), {k: np.array([block(f"ll5d_{t}_block_{k}_{i}") for i in range(n)]) for k, n in sa.EXPECT.items()},
                     w["w_flux"], np.array([x(f"ll5d_{t}_stat_{i}") for i in replicas]), x("data_b-_j-"), lateral, fraction, len(replicas))


def the_four(t: str, w: dict, m: dict, v) -> dict:
    """(weights, number of bins) -> (the bins, the rebuilt covariance with 2,000 replicas)."""
    every = np.ones(len(w["cells"]), bool)
    return {(g, int(k.sum())): (k, covariance(t, g, range(1, N_ALL + 1), "own", k, w, m, v)) for g in WEIGHTS for k in (every, v.judged(w["cells"]))}


def same_matrix(A, B) -> bool:
    """Equal within 1e-12 of the two bins' sigmas. The last bits of a sum can depend on the machine's threads, so checksums could stop a good run."""
    A, B = np.asarray(A, float), np.asarray(B, float)
    if A.shape != B.shape or not np.isfinite(B).all():
        return False
    s = np.sqrt(np.diag(A))
    return bool((np.abs(A - B) <= 1e-12 * np.outer(s, s)).all())


def noise(at: dict, seed: int, p) -> dict:
    """V2-F2D section 4.3's estimation-noise contents, by its own function: child 1 of the root draws the matrices, child 2 the error vectors."""
    _, matrices, vectors = p.f2d.streams(np.random.SeedSequence(entropy=[seed, 0, 1]))
    rest = at["blocks"]["normalization"] + at["blocks"]["model"]
    p.v.null.check_matched(at["laws"], rest + at["blocks"]["stat"], at["C"])      # the parts make up the covariance that is tested
    return p.f2d.noise_diagnostic(at["laws"], rest, at["blocks"]["stat"], at["n_stat"], matrices, vectors, joint=True, n_mat=N_MATRICES, n_vec=N_ERRORS, gradable=np.zeros(len(rest), bool))


# ---------------------------------------------------------------------------------------------------- the counts and the rule

def joint_count(E, C, v, n_stat: int) -> dict:
    """The count inside the 68.27% region, the mean chi2 per bin, and the same count with the Hartlap-scaled chi2."""
    chi2, k, cut = (E * np.linalg.solve(C, E.T).T).sum(axis=1), len(C), v.null.chi2_ppf(v.null.P0, len(C))
    n = int((chi2 <= cut).sum())
    need(n == v.counts(E, C, joint=True)["joint"], "the joint count is not v2_covcmp's")
    h = (n_stat - k - 2) / (n_stat - 1)
    return {"covered": n, "of": len(E), "mean_chi2_per_bin": float(chi2.mean() / k), "hartlap": {"factor": h, "covered": int((h * chi2 <= cut).sum()), "chi2": h * chi2}}


def is_low(count: int, target: float, v) -> bool:
    return bool(v.low_probability(count, target) < ALPHA)


def low_at(x: dict, v) -> bool | None:
    """One tune's answer, from its deciding count. None without a count."""
    return None if x["covered"] is None else is_low(x["covered"], x["target_used"], v)


def noise_tail(frozen: dict, x: dict, p) -> dict:
    """V2-F2D's mean binomial tail of the count over the matrices, from the contents written down before."""
    q = np.array([np.nan if y is None else y for y in frozen["q"]])
    need(hashlib.sha256(q.tobytes()).hexdigest() == frozen["sha256_of_the_1000_values"], "the noise contents are not the frozen ones")
    y = p.f2d.noise_tails({"pi": np.full((len(q), 1), np.nan), "q": q}, np.zeros(1), x["covered"], n=x["of"])
    return {"tail": y["joint_tail"], "se": y["joint_se"], "matrices": y["joint_divisor"], "of": len(q)}


def outcome(per_tune: dict) -> str:
    """Section 4: low if it is low at either tune. A tune without a count can't make the outcome "not low"."""
    if any(x is True for x in per_tune.values()):
        return "low"
    return "not evaluated" if None in per_tune.values() else "not low"


def control6(v) -> dict:
    """205 made-up bins with a known covariance: about 68.27% of 300 vectors are inside, and with a shift of one sigma in each bin the count is low."""
    rng, k = np.random.default_rng(v.CONTROL5_SEED), v.N_REPORTED
    A = rng.normal(size=(k, 2 * k))
    C = A @ A.T / (2 * k)
    E = rng.multivariate_normal(np.zeros(k), C, size=v.N_PSEUDO, method="cholesky")
    n, shifted = (joint_count(x, C, v, N_ALL)["covered"] for x in (E, E + np.sqrt(np.diag(C))))
    p = v.null.P0
    need(abs(n - v.N_PSEUDO * p) <= 4 * np.sqrt(v.N_PSEUDO * p * (1 - p)) and not is_low(n, p, v) and is_low(shifted, p, v), "control 6: the made-up counts are not as expected")
    need(is_low(188, p, v) and not is_low(189, p, v), "control 6: the rule's limit at 68.27% is not 188 of 300")
    return {"covered": n, "covered_with_a_shift": shifted}


# ------------------------------------------------------------------------------------------------------------ the two steps

def prepare(a, m: dict, p) -> tuple[dict, dict, dict]:
    v, tunes = p.v, m["ll5d_b"].TRUTHS
    controls = {"6": control6(v)}
    w = load(a, m, p, toys=False)
    out, frozen, matrices = {}, {}, {}
    for t in tunes:
        out[t] = {}
        for (g, k), (_, at) in the_four(t, w, m, v).items():
            cond = v.conditioning(at["C"], at["n_stat"])
            target = v.targets(at, SEEDS[t, k], True, N_VECTORS) if cond["holds"] else None
            matrices[f"{t}/{g}-{k}"] = at["C"]
            out[t][f"{g}-{k}"] = {"conditioning": cond,
                                  "target": target and {x: target[x] for x in ("seed", "vectors", "joint", "joint_used")}}
            if (g, k) == ("own", v.N_REPORTED) and cond["holds"]:
                d = noise(at, SEEDS[t, k], p)
                q = np.asarray(d["q"], float)
                frozen[t] = {"q": [float(x) if np.isfinite(x) else None for x in q], "sha256_of_the_1000_values": hashlib.sha256(q.tobytes()).hexdigest(),
                             "matrices": d["n_mat"], "passed_the_conditions": int(np.isfinite(q).sum()), "vectors_per_matrix": d["n_vec"], "replicas": d["N"]}
    controls |= {"3_resum_max_rel": w["resum"], "2_existing_replicas_equal": N_CONTROLS, "lateral_signs": w["signs"]}
    return {"tunes": out, "noise": frozen, "controls": controls}, w["seen"], matrices


def prepared(a, m: dict) -> tuple[dict, dict]:
    """The record, and the covariances that lie beside it."""
    d = json.loads(read139.pinned(a.prepared, a.expect_prepared_sha256))
    need((d.get("schema"), d.get("step"), d.get("declaration_sha256"), d.get("classes_sha256")) == (SCHEMA, "prepare", DECLARATION_SHA256, classes(a)), "the prepared record is another one's")
    need(sorted(d["tunes"]) == sorted(m["ll5d_b"].TRUTHS), "the prepared record has other tunes")
    raw = read139.pinned(a.prepared.with_name(MATRICES), d.get("covariances_sha256"))
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return d, {k: z[k] for k in z.files}


def classes(a) -> dict:
    return {g: getattr(a, f"expect_{g}_class_sha256") for g in ("first", "own", "new")}


def sixteen(a, w: dict, m: dict, v, errors) -> dict:
    """Control 4: on the sixteen cells, with the 50 old replicas, these functions give back the counts of both gradings."""
    out, b, every = {}, m["ll5d_b"], np.ones(16, bool)
    for g in WEIGHTS:
        A = json.loads(read139.pinned(getattr(a, f"{g}_readout"), getattr(a, f"expect_{g}_readout_sha256")))
        need((A.get("schema"), A.get("step"), A.get("verdict"), A.get("class_verdict_sha256")) == (read139.SCHEMA, "readout", "DONE", getattr(a, f"expect_{g}_class_sha256")),
             f"control 4: the {g} readout is not the finished one of its class")
        for t in b.TRUTHS:
            at = covariance(t, g, b.STAT_REPLICAS, "cells", every, w, m, v)
            e, want = errors(t, "cells", every, at), A["A"][t]["grade"]
            n = v.counts(e["after"] - e["T"], at["C"], joint=True)
            need(n["bins"].tolist() == want["counts"] and n["joint"] == want["joint_count"], f"control 4: {t}: these functions don't give the {g} readout's counts on the sixteen cells")
            out[f"{t}_{g}"] = "equal to the readout"
    return out


def first_table(a, run) -> list[dict]:
    """The single bins as they were read on 27 December 2026 (muon-own.tsv)."""
    return run.rows_of(read139.pinned(a.first_table, a.expect_first_table_sha256))


COLUMNS = ("bias", "bias_se", "spread", "sigma", "covered", "sigma_27_december", "covered_27_december")


def single_bins(bins: dict, cells, v, tunes) -> str:
    lines = ["\t".join(["cell", "pt_row", "pz_col", "pt_low", "pt_high", "pz_low", "pz_high", *(f"{t}_{k}" for t in tunes for k in (*COLUMNS, "of"))])]
    pt, pz = v.PT["own"], v.FINE[1]
    for i, c in enumerate(cells):
        r, q = divmod(int(c), v.MUON[1])
        row = [int(c), r, q, *(repr(float(x)) for x in (pt[r], pt[r + 1], pz[q], pz[q + 1]))]
        for t in tunes:
            row += [int(bins[t][k][i]) if k.startswith("covered") else repr(float(bins[t][k][i])) for k in COLUMNS] + [bins[t]["of"]]
        lines.append("\t".join(map(str, row)))
    return "\n".join(lines) + "\n"


def read(a, m: dict, p) -> tuple[dict, dict, str]:
    v, run, st, b = p.v, p.run, p.v.shared_stats(), m["ll5d_b"]
    d, matrices = prepared(a, m)
    controls = {"6": control6(v)}
    w = load(a, m, p, toys=True)
    four = {t: the_four(t, w, m, v) for t in b.TRUTHS}
    for t in b.TRUTHS:                                               # before any error is formed
        names = {f"{g}-{k}": at["C"] for (g, k), (_, at) in four[t].items()}
        need(sorted(names) == sorted(d["tunes"][t]) and all(f"{t}/{n}" in matrices and same_matrix(C, matrices[f"{t}/{n}"]) for n, C in names.items()),
             f"{t}: a covariance is not the prepared one")

    def errors(t, where, keep, at):
        names = [f"ll5d_{t}_toy_all_{s}" for s in m["ll5d"].TOY_SEEDS[t]]
        raw, T = (np.array([w["got"][n][k][where][keep] for n in names]) for k in ("X", "T"))
        return {"raw": raw, "T": T, "after": v.after_the_steps(raw, [w["got"][n]["draw"] for n in names], at["shifts"])}
    controls["4"] = sixteen(a, w, m, v, errors)
    old, cells, every = first_table(a, run), w["cells"], np.ones(len(w["cells"]), bool)
    need([int(r["cell"]) for r in old] == cells.tolist(), "the table of 27 December has other bins")
    counts, low, tail, bins = {}, {}, {}, {}
    for t in b.TRUTHS:
        counts[t] = {}
        for (g, k), (keep, at) in four[t].items():
            name, e = f"{g}-{k}", errors(t, "own", keep, at)
            before = d["tunes"][t][name]
            need(v.conditioning(at["C"], at["n_stat"])["holds"] == before["conditioning"]["holds"], f"{t}: {name} has other conditions than before")
            if not before["conditioning"]["holds"]:
                counts[t][name] = {"covered": None, "not_evaluated_because": "a condition on the matrix fails"}
                continue
            n, q = joint_count(e["after"] - e["T"], at["C"], v, at["n_stat"]), before["target"]
            counts[t][name] = {**n, "target": q["joint"], "target_used": q["joint_used"]}
        x = counts[t]["own-205"]
        low[t] = low_at(x, v)
        if t in d["noise"]:
            tail[t] = noise_tail(d["noise"][t], x, p)
        # the single bins, with no rule: with the new covariance, and as on 27 December
        at, was = four[t]["own", 205][1], covariance(t, "first", b.STAT_REPLICAS, "own", every, w, m, v)
        e, f = errors(t, "own", every, at), errors(t, "own", every, was)
        (bias, se), mean = st.bias(e["raw"], e["T"]), e["T"].mean(axis=0)
        bins[t] = {"bias": bias, "bias_se": se, "spread": st.spread(e["after"], e["T"]), "sigma": np.sqrt(np.diag(at["C"])) / mean, "of": len(e["raw"]),
                   "covered": v.counts(e["after"] - e["T"], at["C"], joint=False)["bins"], "sigma_27_december": np.sqrt(np.diag(was["C"])) / mean,
                   "covered_27_december": v.counts(f["after"] - f["T"], was["C"], joint=False)["bins"]}
        need(bins[t]["covered_27_december"].tolist() == [int(r[f"{t}_covered"]) for r in old] and
             np.allclose(bins[t]["sigma_27_december"], [float(r[f"{t}_sigma"]) for r in old], rtol=1e-9, atol=0), f"{t}: the single bins of 27 December don't come back")
    doc = {"outcome": outcome(low), "low": low, "rule": f"low at a tune if P(Binomial({v.N_PSEUDO}, target_used) <= covered) < {ALPHA}", "decides": "own-205", "counts": counts,
           "beside_no_verdict": {"noise_tail": tail, "names": {"own": "each missed event with its own weight", "first": "the stand-in weights of the first grading",
                                                               "198": "without the seven bins of section 5, point 2"}},
           "conditioning": {t: {k: x["conditioning"] for k, x in d["tunes"][t].items()} for t in b.TRUTHS}, "prepared_sha256": a.expect_prepared_sha256,
           "tested_covariance": "2,000 statistical replicas, without the added fluctuation, detector-response and run-period terms; not the printed one", "controls": controls}
    return doc, w["seen"], single_bins(bins, cells, v, b.TRUTHS)


# --------------------------------------------------------------------------------------------------------------- main

SHARED = ("data-files", "first-class", "own-class", "new-class")
ONLY_READ = ("prepared", "first-readout", "own-readout", "first-table")


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("step", choices=("prepare", "read"))
    for k in ("producer-repo", "root", "assembly", "out", *(f"{g}-{d}" for g in ("first", "own", "new") for d in ("unfolds", "unions"))):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--expect-pins-sha256", required=True)
    reads = argv[:1] == ["read"]
    for k in (*SHARED, *(ONLY_READ if reads else ())):
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def run(a) -> dict[str, str]:
    """One step, then its output: all files or none."""
    need(not a.out.exists() and a.out.parent.is_dir(), f"{a.out.name} exists, or its folder does not")
    pins = bind139.read_pins(a.pins)
    need(pins["sha256"] == a.expect_pins_sha256, f"{a.pins.name} is not the pins file given")
    bind139.require(pins, bind139.NEEDS["muon"])                    # before any producer import
    proof = e139.class_proof(a.producer_repo)
    mods, before = e139.load(a.producer_repo)
    p = programs()
    code = p.run.code_record()                                      # from a clean checkout, and before a value is read
    texts = {}
    with bind139.bound("muon", pins) as binding:
        if a.step == "prepare":
            doc, seen, matrices = prepare(a, bind139.modules(), p)
            buffer = io.BytesIO()
            np.savez(buffer, **matrices)
            texts[MATRICES] = buffer.getvalue()
            doc["covariances_sha256"] = p.run.sha(texts[MATRICES])
        else:
            doc, seen, texts["single-bins.tsv"] = read(a, bind139.modules(), p)
    after = e139.loaded(mods)
    need(before["pass"] and after["pass"], "a loaded module is not the producer checkout's own")
    dump = lambda d: json.dumps(p.run.plain(d), indent=1, sort_keys=True, allow_nan=False) + "\n"  # noqa: E731
    texts = {k: x if isinstance(x, bytes) else x.encode() for k, x in texts.items()}
    texts[f"{a.step}.json"] = dump({"schema": SCHEMA, "step": a.step, "definition": "139", "declaration_sha256": DECLARATION_SHA256, "classes_sha256": classes(a), **doc}).encode()
    texts["record.json"] = dump({"schema": f"{SCHEMA}-record", "step": a.step, "inputs_sha256": seen, "binding": binding, "proof": proof, "loaded_before": before, "loaded_after": after,
                                 **code, "numpy": np.__version__, "outputs_sha256": {k: p.run.sha(x) for k, x in texts.items()}}).encode()
    a.out.mkdir(mode=0o700)
    try:
        for name, text in texts.items():
            with open(a.out / name, "xb") as fh:
                fh.write(text)
    except BaseException:                                           # half an output is none: this run made the folder and everything in it
        for name in texts:
            (a.out / name).unlink(missing_ok=True)
        a.out.rmdir()
        raise
    return {k: p.run.sha(x) for k, x in texts.items()}


def main(argv=None) -> int:
    a = parse(list(sys.argv[1:] if argv is None else argv))
    try:
        out = run(a)
    except (Exception, SystemExit) as x:
        print(stop_line(x), flush=True)
        return RC_STOP
    for k, x in out.items():
        print(f"{x}  {k}")
    print(f"JOINT205-139 {a.step} written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
