#!/usr/bin/env python3
"""LL5D-139: the chance that a right uncertainty gives a low or a high count, when the starting-shape term is one fixed offset per tune.

    offset139.py <files> --out NEW_DIR

The coverage tests' expected counts draw this term (C_model) anew for every made-up error. In the 300 pseudo-experiments of a tune it is one offset, the same in all.
This program builds the laws, the Gaussian block, C_model's three vectors and the covariances again, by the readings' own functions, and hands them to offset_chance.py
(by tier3-design), unchanged. It chooses nothing: sets, seeds and limits stand below.

<files> are those of reported139.py's and sums139.py's readings and what they wrote, each with its --expect-...-sha256 H (``FILES``).

Sets, at both tunes:
    spectra    the five spectra in the three readings, 2,000 replicas, with the joint region where the reading has one
    all        the 96 bins of the five spectra as one set, in the three readings, for the number of low or high bins
    regions    the sixteen regions, second grading, 50 replicas, with the joint region
    muon       the 205 muon bins, second grading, 50 replicas                             \\  in a file of their own,
    sums       the 86 sums and shares in the three readings, 2,000 replicas               /   offset-closed.json

Limits: ``bound``, the tests' own (the spectra in reading ``tested``, and the regions), and ``2.5%`` everywhere: the largest count whose printed chance of being this low, and the
smallest whose printed chance of being this high, is 2.5% or less. The muon bins have no printed chance: there both come from the calculation's own average.

Controls, each a STOP with nothing written: 1, every covariance is the prepared one; 2, the three vectors make up C_model; 3, the parts make up the covariance that the errors are drawn
from; 4, with the term drawn anew the committed shares come back within five standard errors, and the printed chances follow from them; 5, the regions' and the muon bins' counts, and the
muon bins' uncertainties, are the second grading's; 6, no seed was used before.

Standard output has checksums only; a stop names the control, never a value. MEASURES, when run: chances beside counts that are known. CANNOT AUTHORIZE: a change to a count, a limit or a
verdict, or a sentence in the note. Exit: 0 written, 3 STOP.
"""
from __future__ import annotations

import argparse
import csv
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
import ens_ll5d_139 as e139  # noqa: E402
import hadronic139 as had  # noqa: E402
import joint205_139 as j205  # noqa: E402
import offset_chance as oc  # noqa: E402
import pairs139  # noqa: E402
import read139  # noqa: E402
import reported139 as rep  # noqa: E402
import sums139 as sums  # noqa: E402
from read139 import need  # noqa: E402

SCHEMA = "ll5d139-offset/1"
TAIL = 0.025
SIZES = {"n_errors": oc.N_ERRORS, "n_offsets": oc.N_OFFSETS, "n_sets": oc.N_SETS, "n_joint": 40_000}
FIRST_SEED = 4_853_001                                              # one per set, tune and reading, in the order of ``seeds_of``
FILES = (*j205.SHARED, "added-files", "rule", "seeds", "sums-rule", "sums-seeds", "entries", "reported-prepared", "reported-readout", "reported-bins", "pairs-readout",
         "sums-prepared", "sums-table", "regions-readout", "regions-null-g18", "regions-null-ar23", "muon-table")


def seeds_of(tunes, spectra) -> dict:
    keys = [(s, t, r) for s in (*spectra, "all", sums.TABLE) for t in tunes for r in rep.READINGS] + [(s, t, "tested") for s in ("regions", "muon") for t in tunes]
    return {k: FIRST_SEED + i for i, k in enumerate(keys)}


# ------------------------------------------------------------------------------------------------------------ the files

def pinned(a, name: str) -> bytes:
    k = name.replace("-", "_")
    return read139.pinned(getattr(a, k), getattr(a, f"expect_{k}_sha256"))


def table(raw: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))


def ready(a, name: str, schema: str) -> tuple[dict, dict]:
    """A prepared record and the covariances beside it."""
    d = json.loads(pinned(a, name))
    need((d.get("schema"), d.get("step"), d.get("classes_sha256")) == (schema, "prepare", j205.classes(a)), f"{name}: not the prepared record of these members")
    with np.load(io.BytesIO(read139.pinned(getattr(a, name.replace("-", "_")).with_name(rep.MATRICES), d["covariances_sha256"])), allow_pickle=False) as z:
        return d, {k: z[k] for k in z.files}


# --------------------------------------------------------------------------------------------------- what is handed over

def model_rows(got: dict, where: str, use, at: dict, v) -> np.ndarray:
    """C_model as three rows, (generator / Tune v1 - 1) times the tune's result. Control 2: their outer products add up to it."""
    x = lambda n: got[f"L-5D-PV_e_{n}"]["X"][where][use]  # noqa: E731
    d = np.array([x(k) / x("tune_v1") - 1 for k in j205.muon139.VERTICES]) * at["X_T"]
    s = np.sqrt(np.diag(at["C"]))
    need(bool((np.abs(d.T @ d - at["blocks"]["model"]) <= 1e-12 * np.outer(s, s)).all()), "control 2: the three vectors don't make up C_model")
    return d


def handed(unit: dict, rows, C: dict, terms: dict, r: str, null) -> dict:
    """One reading in units of the tested sigmas: the laws and the Gaussian block that its errors are drawn from (with the scaling in readings 2 and 3), the rows, and its covariance."""
    ss, add = np.outer(unit["sigma"], unit["sigma"]), rep.DRAWS[rep.MAIN[r]]
    D = {k: x / ss for k, x in terms.items()}
    gauss = rep.with_terms(unit["gauss"], D, add)
    null.check_matched(unit["laws"], gauss, rep.with_terms(unit["C"], D, add))      # control 3
    return {"laws": unit["laws"], "gauss": gauss, "vectors": rows / unit["sigma"], "C": C[r] / ss}


def tail_limits(less, more, null) -> tuple[list[int], list[int]]:
    """Per bin the largest count that is this low, and the smallest that is this high, with a chance of 2.5% or less."""
    n = oc.N_PSEUDO
    high = lambda q: next(k for k in range(n + 2) if 1 - null.binom_cdf(k - 1, n, float(q)) <= TAIL)  # noqa: E731
    return [null.flag_count(float(q), n, TAIL) for q in less], [high(q) for q in more]


def control4(shares, committed, n_errors: float) -> None:
    """offset_chance.py's own control. Its message holds how far off a share is, so only the control's name goes on."""
    try:
        oc.control_anew(shares, committed, n_errors, rep.N_VECTORS)
    except SystemExit:
        need(False, "control 4: with the term drawn anew, a committed share doesn't come back")


def chance(x: dict, seed: int, counts, limits: dict, null, committed=None, joint=None) -> dict:
    """offset_chance.py for one set, once for each kind of limit, always with the same draws; then control 4.

    ``limits``: kind -> (low, high, the joint low count or None). ``committed``: the shares expected with the term drawn anew. ``joint``: {"covered", "share"} or None."""
    more = {} if joint is None else {"joint_cut": null.chi2_ppf(null.P0, len(x["C"])), "joint_count": joint["covered"]}
    out = {}
    for kind, (low, high, low_joint) in limits.items():
        y = oc.offset_chance(**x, simulate=null.simulate, seed=seed, low=low, high=high, counts=counts, **more, **({} if joint is None else {"low_joint": low_joint}), **SIZES)
        out[kind] = {"limits": {"low": low, "high": high, "low_joint": low_joint}, **y}
    y = next(iter(out.values()))
    if committed is not None:
        control4(y["covered_on_average"], committed, SIZES["n_errors"])
    if joint is not None:
        # the joint average also has the scatter of the weighted offsets: their weights are at most 3, so they count as a third of their number or more
        few = 1 / (1 / SIZES["n_joint"] + len(oc.WIDTHS) / SIZES["n_offsets"])
        control4(y["joint"]["covered_on_average"], joint["share"], few)
    return {"counts": [int(n) for n in counts], "joint_count": joint and joint["covered"], "by_limit": out}


def printed(rows: list[dict], shares: dict, null) -> dict:
    """The printed counts and shares of one table, tune and reading. Control 4, second half: they are the prepared ones, and the printed chances follow from them."""
    f = lambda k: np.array([float(x[k]) for x in rows])  # noqa: E731
    n = [int(x["covered"]) for x in rows]
    need(all(int(x["of"]) == oc.N_PSEUDO for x in rows) and np.array_equal(f("share"), np.asarray(shares["share"], float)), "control 4: a printed share is not the prepared one")
    for k, less, more, low, high in zip(n, f("share_for_low"), f("share_for_high"), f("chance_this_low"), f("chance_this_high"), strict=True):
        need(np.allclose(rep.chances(k, oc.N_PSEUDO, less, more, null), (low, high), rtol=0, atol=1e-12), "control 4: a printed chance doesn't follow from its share")
    return {"covered": n, "share": f("share"), "less": f("share_for_low"), "more": f("share_for_high")}


# ------------------------------------------------------------------------------------------------------------ the sets

def spectra(a, m: dict, p, seeds: dict) -> tuple[dict, dict, dict, dict]:
    """The five spectra, and all their bins as one set. Returns the members too, for the regions and the muon bins."""
    v, null = p.v, p.v.null
    d, matrices = ready(a, "reported-prepared", rep.SCHEMA)
    told, rows = json.loads(pinned(a, "reported-readout")), table(pinned(a, "reported-bins"))
    bound = json.loads(pinned(a, "pairs-readout"))
    need(told.get("schema") == rep.SCHEMA and told.get("prepared_sha256") == a.expect_reported_prepared_sha256 and
         told["bound_reading_sha256"]["readout"] == a.expect_pairs_readout_sha256, "the three files are not one reading's")
    bound, lim = {**bound["pairs"], **bound["beside_no_verdict"]}, pairs139.limits(p)["pairs"]["bins"]
    w, bins, every, _, seen = rep.common(a, m, p, toys=True)
    out, one = {s: {t: {} for t in v.TUNES} for s in every}, {t: {} for t in v.TUNES}
    whole = together(a, m, p, w, bins, every)
    for t in v.TUNES:
        parts = {r: {"counts": [], "share": [], "limits": {}} for r in rep.READINGS}
        for s, tunes in every.items():
            y = tunes[t]
            x_rows = model_rows(w["got"], s, bins[s]["use"], y["at"], v)
            for r in rep.READINGS:
                need(j205.same_matrix(y["C"][r], matrices[f"{t}/{s}/{r}"]), "control 1: a covariance is not the prepared one")
                e = d["tables"][s][t]["expected"][rep.MAIN[r]][r]
                q = printed([x for x in rows if (x["table"], x["tune"], x["reading"]) == (s, t, r)], e["bins"], null)
                j = told["tables"][s][t][r]["joint"]
                j = None if j["covered"] is None else j
                low, high = tail_limits(q["less"], q["more"], null)
                limits = {"2.5%": (low, high, j and tail_limits([j["share_for_low"]], [j["share_for_high"]], null)[0][0])}
                if r == "tested":
                    limits["bound"] = ([p.h.low_count(z, lim[s]) for z in q["less"]], high, j and bound[s]["tunes"][t]["joint"]["largest_low_count"])
                out[s][t][r] = chance(handed(y["unit"], x_rows, y["C"], y["terms"], r, null), seeds[s, t, r], q["covered"], limits, null, q["share"], j)
                parts[r]["counts"] += q["covered"]
                parts[r]["share"] += list(q["share"])
                for kind, z in limits.items():
                    old = parts[r]["limits"].setdefault(kind, ([], [], None))
                    parts[r]["limits"][kind] = (old[0] + z[0], old[1] + z[1], None)
        for r, z in parts.items():
            y = whole[t]
            one[t][r] = chance(handed(y["unit"], y["rows"], y["C"], y["terms"], r, null), seeds["all", t, r], z["counts"], z["limits"], null, np.array(z["share"]))
    return {"spectra": out, "all": one}, w, bins, seen


def together(a, m: dict, p, w: dict, bins: dict, every: dict) -> dict:
    """The tested bins of the five spectra as one table, so that all of them share each made-up error.

    Only the sigmas of a reading matter here (no joint region). So its covariance is the one that the errors are drawn from, with that reading's sigmas on the diagonal."""
    v, got, files = p.v, w["got"], p.run.Files()
    files.repo("h2_definition")
    tables, trig, ms = rep.Tables(v.REPO / p.run.PINS["h2_definition"][0], {}, m, p), rep.factors(files, p), j205.members(a, m)
    for g in got.values():
        for k in ("X", "T"):
            if k in g:
                g[k]["all"] = np.concatenate([g[k][s][b["use"]] for s, b in bins.items()])
    out = {}
    for t in v.TUNES:
        everyone = np.ones(sum(int(b["use"].sum()) for b in bins.values()), bool)
        at = j205.covariance(t, "own", range(1, j205.N_ALL + 1), "all", everyone, w, m, v)
        u = files.npz(*ms[f"ll5d_{t}_central_T"]["union"], f"again/{t}")["union_xsec"]
        W = np.concatenate([tables.overlap(s, u)[0][b["use"]] for s, b in bins.items()])
        S = W @ rep.scaling16(j205.covariance(t, "own", range(1, j205.N_ALL + 1), "cells", np.ones(16, bool), w, m, v), trig, p)[0] @ W.T
        i, C = 0, {r: at["C"] + (S if rep.DRAWS[rep.MAIN[r]] else 0) for r in rep.READINGS}
        for s, tunes in every.items():
            y, n = tunes[t], len(tunes[t]["sigma"])
            here = slice(i, i + n)
            need(j205.same_matrix(y["C"]["tested"], at["C"][here, here]) and j205.same_matrix(y["C"]["scaled"], C["scaled"][here, here]), "control 1: the bins together are not those of one spectrum")
            for r in rep.READINGS:
                C[r][range(i, i + n), range(i, i + n)] = np.diag(y["C"][r])
            i += n
        out[t] = {"unit": p.units.in_sigma(at), "rows": model_rows(got, "all", everyone, at, v), "C": C, "terms": {"scaling": S}}
    return out


def second_grading(t: str, where: str, w: dict, m: dict, p) -> tuple[dict, dict]:
    """The regions or the muon bins with the second grading's covariance (50 replicas), and the 300 pseudo-experiments' counts and truths."""
    v, use = p.v, np.ones(len(w["got"][rep.CENTRAL]["X"][where]), bool)
    at = j205.covariance(t, "own", m["ll5d_b"].STAT_REPLICAS, where, use, w, m, v)
    e = pairs139.experiments(t, where, use, at, w, m, v)
    unit = p.units.in_sigma(at)
    n = v.counts((e["after"] - e["T"]) / unit["sigma"], unit["C"], joint=where == "cells")
    x = handed(unit, model_rows(w["got"], where, use, at, v), {"tested": at["C"]}, {}, "tested", v.null)
    return x, {**n, "sigma": unit["sigma"] / e["T"].mean(axis=0)}


def regions(a, w: dict, m: dict, p, seeds: dict) -> dict:
    v, null, out = p.v, p.v.null, {}
    d = json.loads(pinned(a, "regions-readout"))
    need((d.get("schema"), d.get("step"), d.get("verdict"), d.get("class_verdict_sha256")) == (read139.SCHEMA, "readout", "DONE", a.expect_own_class_sha256) and
         d.get("null_sha256") == {t: getattr(a, f"expect_regions_null_{t}_sha256") for t in v.TUNES}, "the regions' files are not the second grading's")
    for t in v.TUNES:
        nl, g = json.loads(pinned(a, f"regions-null-{t}"))["nulls"]["C_T"], d["A"][t]["grade"]
        x, n = second_grading(t, "cells", w, m, p)
        need(n["bins"].tolist() == g["counts"] and n["joint"] == g["joint_count"], "control 5: the regions' counts are not the second grading's")
        need(nl["n_mc"] == rep.N_VECTORS and nl["thresholds"]["k_cell"] == g["k_cell"] and nl["thresholds"]["k_joint"] == g["k_joint"], "the regions' limits are not the null's")
        share, joint = np.array(nl["p_cell"]), rep.band(nl["q_joint"], null)
        b = rep.band(share, null)
        low, high = tail_limits(b["less"], b["more"], null)
        limits = {"bound": (g["k_cell"], high, g["k_joint"]), "2.5%": (low, high, tail_limits([joint["less"]], [joint["more"]], null)[0][0])}
        out[t] = {"tested": chance(x, seeds["regions", t, "tested"], g["counts"], limits, null, share, {"covered": g["joint_count"], "share": nl["q_joint"]})}
    return out


def muon(a, w: dict, m: dict, p, seeds: dict) -> dict:
    v, null, out, rows = p.v, p.v.null, {}, table(pinned(a, "muon-table"))
    need([int(r["cell"]) for r in rows] == w["cells"].tolist(), "the muon table has other bins")
    for t in v.TUNES:
        x, n = second_grading(t, "own", w, m, p)
        counts = [int(r[f"{t}_covered"]) for r in rows]
        need(n["bins"].tolist() == counts and np.allclose(n["sigma"], [float(r[f"{t}_sigma"]) for r in rows], rtol=1e-9, atol=0), "control 5: the muon bins are not the second grading's")
        any_limit = ([0] * len(counts), [oc.N_PSEUDO] * len(counts), None)
        mean = chance(x, seeds["muon", t, "tested"], counts, {"any": any_limit}, null)["by_limit"]["any"]["covered_on_average"]
        out[t] = {"tested": chance(x, seeds["muon", t, "tested"], counts, {"2.5%": (*tail_limits(mean, mean, null), None)}, null)}
    return out


def entries(a, m: dict, p, seeds: dict) -> tuple[dict, dict]:
    v, null, out = p.v, p.v.null, {}
    d, matrices = ready(a, "sums-prepared", sums.SCHEMA)
    rows = table(pinned(a, "sums-table"))
    # sums139.common's arguments: its own rule and seeds, and the spectra's seeds beside them
    b = SimpleNamespace(**{**vars(a), "rule": a.sums_rule, "expect_rule_sha256": a.expect_sums_rule_sha256, "seeds": a.sums_seeds, "expect_seeds_sha256": a.expect_sums_seeds_sha256,
                           "spectra_seeds": a.seeds, "expect_spectra_seeds_sha256": a.expect_seeds_sha256})
    need(all(d.get(k) == x for k, x in sums.identity(b).items()), "the sums' prepared record is another one's")
    c = sums.common(b, m, p, toys=False)
    names = [e["name"] for e in c["entries"]]
    for t, y in c["tunes"].items():
        at, out[t] = y["at"], {}
        J = sums.slopes(at["X_T"], c["place"])
        x_rows = model_rows(c["w"]["got"], sums.TABLE, np.ones(len(at["X_T"]), bool), at, v) @ J.T
        for r in rep.READINGS:
            need(j205.same_matrix(y["C"][r], matrices[f"{t}/{r}"]), "control 1: a covariance is not the prepared one")
            mine = [x for x in rows if (x["tune"], x["reading"]) == (t, r)]
            need([x["entry"] for x in mine] == names, "the table of the sums has other entries")
            q = printed(mine, d["tunes"][t]["expected"][rep.MAIN[r]][r]["bins"], null)
            out[t][r] = chance(handed(y["unit"], x_rows, y["C"], y["terms"], r, null), seeds[sums.TABLE, t, r], q["covered"], {"2.5%": (*tail_limits(q["less"], q["more"], null), None)},
                               null, q["share"])
    return {"names": names, "tunes": out}, c["seen"]


def compute(a, m: dict) -> tuple[dict, dict, dict]:
    """What may be read, what stays closed, and the inputs."""
    p = rep.programs()
    names = list(p.h.SPECTRA)
    seeds = seeds_of(p.v.TUNES, names)
    numbers = lambda k: {n for x in rep.table_of(pinned(a, k), rep.SCHEMA_SEEDS, "seeds").values() for y in x.values() for n in y.values()}  # noqa: E731
    before = numbers("seeds") | numbers("sums-seeds") | {n for x in (*had.SEEDS.values(), *had.NOISE_SEEDS.values()) for n in x} | set(j205.SEEDS.values()) | set(p.v.SEEDS.values())
    need(not before & set(seeds.values()), "control 6: a seed was used before")
    first, w, bins, seen = spectra(a, m, p, seeds)
    first["regions"] = regions(a, w, m, p, seeds)
    first["bins"] = {s: np.flatnonzero(b["use"]) for s, b in bins.items()}
    closed = {"muon": {"cells": w["cells"], "tunes": muon(a, w, m, p, seeds)}}
    del w
    closed["sums"], more = entries(a, m, rep.programs(), seeds)
    says = {"sizes": SIZES, "tail": TAIL, "seeds": {"/".join(k): n for k, n in seeds.items()}, "controls": "1 to 6 passed"}
    return {**says, **first}, {**says, **closed}, {**seen, **more}


# --------------------------------------------------------------------------------------------------------------- main

def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="offset139.py", allow_abbrev=False)
    for k in ("producer-repo", "root", "added-root", "assembly", "out", *(f"{g}-{d}" for g in ("first", "own", "new") for d in ("unfolds", "unions"))):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--expect-pins-sha256", required=True)
    for k in FILES:
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def run(a) -> dict[str, str]:
    """Everything, then the output: all files or none. The frame is reported139.run's."""
    need(not a.out.exists() and a.out.parent.is_dir(), f"{a.out.name} exists, or its folder does not")
    pins = bind139.read_pins(a.pins)
    need(pins["sha256"] == a.expect_pins_sha256, f"{a.pins.name} is not the pins file given")
    bind139.require(pins, bind139.NEEDS["muon"])                    # before any producer import
    proof = e139.class_proof(a.producer_repo)
    mods, before = e139.load(a.producer_repo)
    p = rep.programs()
    code = p.run.code_record()                                      # from a clean checkout, and before a value is read
    code["code_sha256"]["nd-unfolding/fd_ct_5b_audit.py"] = p.run.sha((rep.ND / "fd_ct_5b_audit.py").read_bytes())
    with bind139.bound("muon", pins) as binding:
        first, closed, seen = compute(a, bind139.modules())
    after = e139.loaded(mods)
    need(before["pass"] and after["pass"], "a loaded module is not the producer checkout's own")
    dump = lambda d: (json.dumps(rep.listed(d), indent=1, sort_keys=True, allow_nan=False) + "\n").encode()  # noqa: E731
    given = {k: getattr(a, f"expect_{k.replace('-', '_')}_sha256") for k in FILES}
    same = {"schema": SCHEMA, "definition": "139", "verdict": None, "bound_verdicts": "unchanged by this calculation, whatever it shows", "code_sha256": code["code_sha256"], "files_sha256": given}
    texts = {"offset.json": dump({**same, **first}), "offset-closed.json": dump({**same, **closed})}
    texts["record.json"] = dump({"schema": f"{SCHEMA}-record", "files_sha256": given, "inputs_sha256": seen, "binding": binding, "proof": proof, "loaded_before": before, "loaded_after": after,
                                 **code, "numpy": np.__version__, "outputs_sha256": {k: p.run.sha(x) for k, x in texts.items()}})
    return rep.write(a.out, texts)


def main(argv=None) -> int:
    a = parse(list(sys.argv[1:] if argv is None else argv))
    try:
        out = run(a)
    except (Exception, SystemExit) as x:
        print(had.stop_line(x), flush=True)
        return rep.RC_STOP
    for k, x in out.items():
        print(f"{x}  {k}")
    print("LL5D139-OFFSET written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
