#!/usr/bin/env python3
"""Our result against binned IBU in five observables, in MINERvA's 205 muon bins: from the runs that came home to the paragraph for the note (Task L, sections 5 to 8 of the rules).

    ibu5_read.py factors --five F SHA --projection F SHA --projection-json F SHA --without F SHA --ours A.npz SHA --out FACTORS.npz     (ens-build: it reads version 2's own files)
    ibu5_read.py vectors --inputs INPUTS.json SHA --out NEW_FOLDER
    ibu5_read.py prepare --ours A.npz SHA --ibu IBU.npz SHA --choice F SHA --truths F SHA --out NEW_FOLDER
    ibu5_read.py read    --ours A.npz SHA --ibu IBU.npz SHA --choice F SHA --truths F SHA --prepared FOLDER SHA --out NEW_FOLDER

factors  how much the events without a true q3 or W add to each run of our result, bin by bin: its value with them over its value without. IBU leaves these events out, too, and gets the
         same factor for the same run, so that it cancels in the difference, as the rules say.
vectors  every run of ibu5_data.py, checked against its row of the run list, as one file in the form of vectors_205.py. The runs with a shifted MINOS energy get version 2's flux factor X01.
         Controls: the central value in REF-G1-139's own grid equals that test's result bit for bit; Tune v1 equals the central value bit for bit; the grid and its choice are the same in all runs.
prepare  rule205/diff205.py's own ``prepare``, unchanged: V and all that can be known without the difference. With it, the chosen grid's pull. Its checksum is sent before ``read``.
read     diff205.py's own ``read``, once: both tests, sizes and the outcome. Then the count inside the range of the seven known truths, and director-note's bound words, filled in, with the half sentence on the pT rows that the director added on 31 December.

INPUTS.json (``ibu5-inputs/1``); a pin is {path, sha256}, paths from the file's own folder: runs (variations.tsv), pattern (runs.tsv with the replicas' row), ours (A.npz), factors, x01,
ref_g1 (REF-G1-139's central.npz), choice, parts [{tsv, tar, results}], replica_parts [{tsv, tar}].
It prints names, checks and sha256, and no result. Every output is closed until the director opens it."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
E = ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
sys.path[:0] = [str(ND / "rule205"), str(E / "unfold2d-20261226/covariance"), str(E / "unfold2d-20261226/vectors205")]
import cov_2d as c  # noqa: E402
import diff205 as D  # noqa: E402
import vectors_205 as v  # noqa: E402

RULES = "88951abc7d99b161c1e02772c5bba12921c152abf1525a02a7b71b285282ab15"
WORDS = "ae8ad7fc915f1fd9674fc14643e57130a5bf354c4fc715b174c583ad60851c19"
DIFF205 = "c45133e7bb209486e4ef41f45638048d22b478e377a9323a960695567b41466f"
KEYS = ("schema", "runs", "pattern", "ours", "factors", "x01", "ref_g1", "choice", "parts", "replica_parts")
RESULT, CENTRAL = "binned IBU in five observables", "central"
SIDE, OWN = c.SIDE_PT, c.own_parent()
PUBLISHED = np.searchsorted(c.PT, SIDE[:-1], side="right") - 1
N_BINS = {"fine": 65856, "3x3x3": 6048, "2x2x2": 1792}
refuse, sha = c.refuse, c.sha


def arrays(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def npz(a: dict) -> bytes:
    buf = io.BytesIO()
    np.savez(buf, **a)
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------------------------- the factors

def factors(inputs: dict, base: Path, projection: dict, view: dict, without: dict, ours: dict) -> dict:
    """{runs, factors, scale}: each run of our result over the same run without the events that have no true q3 or W."""
    kept, read_all = {}, v.va.read_all

    def keep(d, *a, **k):
        got = read_all(d, *a, **k)
        kept.update(tag=d["universe_tag"], x=got[0])
        return got
    with mock.patch.object(v.va, "read_all", keep):
        a, _ = v.five(inputs, base, projection, view, without)
    for k in ("runs", "variations", "central", "replicas", "periods", "cells"):
        if not np.array_equal(a[k], ours[k]):
            refuse(f"these files don't give our result's {k} again")
    scale = projection["M205/f"] / projection["M205/g"]
    rows = [value / kept["x"][kept["tag"] + name[2:]] if name.startswith("S1_") else scale for name, value in zip(a["runs"].tolist(), a["variations"])]
    out = {"runs": a["runs"], "factors": np.array(rows), "scale": scale, "cells": a["cells"]}
    if not all(np.isfinite(out[k]).all() and (out[k] >= 1 - 1e-12).all() for k in ("factors", "scale")):
        refuse("a factor is below 1: these events can only add")
    return out


# ---------------------------------------------------------------------------------------------------------------- the runs

def reported(side: np.ndarray, cells: np.ndarray, up: np.ndarray | None = None) -> np.ndarray:
    """The 205 integrals from the 17 x 16 parts. ``up``: a factor for each of our own pT rows."""
    side = np.asarray(side, np.float64).reshape(SIDE.size - 1, -1)
    if up is not None:
        side = side * up[OWN][:, None]
    out = np.zeros((c.PT.size - 1, side.shape[1]))
    np.add.at(out, PUBLISHED, side)
    return out.ravel()[cells]


def table(raw: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))


def one(name: str, rec: dict, raw: bytes, row: dict, want: dict, b: int | None, grid: tuple) -> dict:
    """One run's arrays, once its record is the listed run's, passed, in the chosen grid, and the file is the record's."""
    c.check_run(name, rec, row, want, b)
    if (rec["schema"], rec["run"], rec["grid"], rec["choice_sha256"], rec["iterations"]) != ("ibu-5d/1", name, *grid, 5):
        refuse(f"{name}: another program, grid or number of iterations")
    if b is not None and rec["replica"].get("paired_with_five_variables") is not True:
        refuse(f"{name}: not paired with our result's replica")
    if sha(raw) != rec["weights"]["sha256"]:
        refuse(f"{name}: the file isn't the record's")
    x = arrays(raw)
    meta = json.loads(str(x["meta"]))
    if (meta["run"], meta["values_sha256"]) != (name, rec["w_sha256"]) or hashlib.sha256(np.ascontiguousarray(x["values"]).tobytes()).hexdigest() != rec["w_sha256"]:
        refuse(f"{name}: the values aren't the record's")
    return x


def files_of(raw: bytes, what: str) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        members = [m for m in t.getmembers() if m.isfile()]
        out = {m.name.removeprefix("./"): t.extractfile(m).read() for m in members}
    if len(out) != len(members):
        refuse(f"{what} holds a file twice")
    return out


def runs_of(doc: dict, base: Path, grid: tuple) -> tuple[dict, dict, dict]:
    """(central, {variation: arrays}, {replica: 205 values}). A replica that failed is left out; a variation that failed stops everything."""
    get = lambda pin, what: c.pinned_bytes(pin, base, what)  # noqa: E731
    want = {r["run"]: r for r in table(get(doc["runs"], "the run list"))}
    pattern, = (r for r in table(get(doc["pattern"], "the replicas' list")) if r["class"] == "replica")
    x, reps, central = {}, {}, None
    for k, part in enumerate(doc["parts"]):
        c.exact_keys(part, ("tsv", "tar", "results"), f"part {k}")
        records, stored = files_of(get(part["tar"], f"records {k}"), f"records {k}"), files_of(get(part["results"], f"results {k}"), f"results {k}")
        for row in table(get(part["tsv"], f"table {k}")):
            name = row["run"]
            if name in x or name not in want:
                refuse(f"{name} is there twice or isn't in the list")
            if row["state"] != "PASS":
                refuse(f"{name}: {row['state']}")
            try:
                x[name] = one(name, c.strict_json(records[f"{name}/record.json"], name), stored[f"{want[name]['class']}/{name}.w.npz"], row, want[name], None, grid)
            except KeyError as e:
                refuse(f"{name}: missing: {e}")
    if set(x) != set(want):
        refuse(f"missing: {sorted(set(want) - set(x))[:5]}")
    for k, part in enumerate(doc["replica_parts"]):
        c.exact_keys(part, ("tsv", "tar"), f"replicas, part {k}")
        files = files_of(get(part["tar"], f"replicas {k}"), f"replicas {k}")
        for row in table(get(part["tsv"], f"replicas' table {k}")):
            name, m = row["run"], re.fullmatch(r"data_b([1-9]\d*)_j([1-9]\d*)", row["run"])
            b = int(m[1]) if m else None
            if m and int(m[2]) != 100 + b or not m and name != CENTRAL or b in reps or not m and central is not None:
                refuse(f"{name} is no replica of the list, or is there twice")
            if row["state"] != "PASS" and m:
                continue
            row_want = pattern if m else pattern | {"class": CENTRAL, "argv": pattern["argv"].replace("{B}:{J}", "-:-")}
            try:
                got = one(name, c.strict_json(files[f"{name}/record.json"], name), files[f"{name}/{name}.w.npz"], row, row_want, b, grid)
            except KeyError as e:
                refuse(f"{name}: missing: {e}")
            if m:
                reps[b] = got["values"]
            else:
                central = got
    if central is None or not reps:
        refuse("no central value or no replica")
    return central, x, reps


def vectors(doc: dict, base: Path) -> tuple[dict, dict]:
    c.exact_keys(doc, KEYS, "INPUTS.json")
    get = lambda k: c.pinned_bytes(doc[k], base, k)  # noqa: E731
    if doc["schema"] != "ibu5-inputs/1":
        refuse("INPUTS.json has another schema")
    ours, f, choice = arrays(get("ours")), arrays(get("factors")), json.loads(get("choice"))
    if json.loads(str(f["meta"]))["ours"] != doc["ours"]["sha256"] or not np.array_equal(f["runs"], ours["runs"]) or not np.array_equal(f["cells"], ours["cells"]):
        refuse("the factors don't belong to our result's file")
    grid, cells = (choice["chosen"], doc["choice"]["sha256"]), ours["cells"]
    central, x, reps = runs_of(doc, base, grid)
    for name, got in [(CENTRAL, central), *x.items()]:                       # the 205 values have to be the parts' sums, in this program's own bins
        if np.max(np.abs(reported(got["side"], cells) / got["values"] - 1)) > 1e-12:
            refuse(f"{name}: its 205 values aren't the sums of its parts")
    theirs = arrays(get("ref_g1"))
    meta = json.loads(str(theirs["meta"]))
    if meta["unit"] != CENTRAL or not np.array_equal(theirs["F_fold"][meta["ks"].index(5)], central["own_grid_regions"]):
        refuse("CONTROL FAILED: the central value in REF-G1-139's own grid isn't that test's: not equal")
    if not np.array_equal(x["ms139_tune_v1"]["values"], central["values"]):
        refuse("CONTROL FAILED: Tune v1 isn't the central value, bit for bit")
    scale, up = f["scale"], c.va.x01_factors(get("x01"))[1]
    rows, listed = [], {re.sub(r"_b-_j-$", "", k): k for k in x}
    if set(listed) != set(ours["runs"].tolist()) | {f"5b_{P}" for P in D.PERIODS}:
        refuse(f"other variations than our result's: {sorted(set(listed) ^ set(ours['runs'].tolist()))[:5]}")
    for name, factor in zip(ours["runs"].tolist(), f["factors"]):
        got = x[listed[name]]
        value = reported(got["side"], cells, up[int(name[-1])]) if name.startswith(f"lat_{c.sa.MINOS}_") else got["values"]
        rows.append(value * factor)
    numbers = sorted(reps)
    out = {"cells": cells, "runs": ours["runs"], "variations": np.array(rows), "central": central["values"] * scale, "replicas": np.array([reps[b] for b in numbers]) * scale,
           "seeds": np.array([[b, 100 + b] for b in numbers], np.int64), "periods": np.array([x[listed[f"5b_{P}"]]["values"] for P in D.PERIODS]),
           **{k: ours[k] for k in ("period_truths", "exposure", "flux_weights")}}
    if len(np.unique(out["replicas"], axis=0)) != len(numbers):
        refuse("two replicas are equal")
    said = {"variations": len(x), "replicas": len(numbers), "REF-G1-139's central value again, bit for bit": "equal", "Tune v1 is the central value, bit for bit": "equal", "grid": grid[0], "status": json.loads(str(ours["meta"]))["status"],
            "inputs_sha256": {k: doc[k]["sha256"] for k in KEYS[1:8]}}
    return out, said


# ---------------------------------------------------------------------------------------------------------------- before the difference, and the difference

def both(a) -> tuple[dict, dict, dict, dict]:
    """Our result, IBU, the choice and the known truths. Only replicas that both have stay."""
    raw = {k: c.pinned_bytes({"path": str(Path(getattr(a, k)[0]).resolve()), "sha256": getattr(a, k)[1]}, Path("/"), k) for k in ("ours", "ibu", "choice", "truths")}
    one_, two_ = D.load(a.ours[0], "our result"), D.load(a.ibu[0], "binned IBU")
    if (one_["sha256"], two_["sha256"]) != (a.ours[1], a.ibu[1]) or two_["meta"].get("result") != RESULT:
        refuse("these aren't the two results")
    choice, truths = json.loads(raw["choice"]), json.loads(raw["truths"])
    if (choice.get("rules"), truths.get("schema"), truths.get("rules"), truths.get("choice"), truths.get("grid")) != (RULES, "ibu5-truths-read/1", RULES, a.choice[1], choice.get("chosen")) \
            or two_["meta"].get("choice") != a.choice[1]:
        refuse("the choice, the known truths and IBU's result aren't of one grid under these rules")
    keep = np.isin(one_["seeds"][:, 0], two_["seeds"][:, 0])
    one_ |= {k: one_[k][keep] for k in ("replicas", "seeds")}
    return one_, two_ | {"meta": two_["meta"] | {"result": "muon only"}}, choice, truths   # the name that diff205's first use expects


def pull_of(choice: dict) -> dict:
    """The chosen grid's pull in units of our uncertainty: the larger of the two simulated truths', and both."""
    n = choice["grids"][choice["chosen"]]["numbers"]
    truths = sorted({k.rpartition(", ")[0] for k in n})
    each = {t: {w: n[f"{t}, {w}"]["rms_pull_over_u"] for w in ("total", "bins")} for t in truths}
    return {"total": max(e["total"] for e in each.values()), "bins": max(e["bins"] for e in each.values()), "each": each}


def prepared(a, ours: dict, ibu: dict, choice: dict) -> tuple[dict, dict]:
    if sha(Path(D.__file__).read_bytes()) != DIFF205:
        refuse("rule205/diff205.py isn't the program of the bound rule")
    doc, z = D.prepare(ours, ibu, "main", ())
    return doc | {"schema": "ibu5-prepared/1", "use": RESULT, "rules": RULES, "words": WORDS, "grid": choice["chosen"], "grid_bins": N_BINS[choice["chosen"]], "pull_over_our_uncertainty": pull_of(choice),
                  "inputs_sha256": {k: getattr(a, k)[1] for k in ("ours", "ibu", "choice", "truths")}, "ibu_inputs": ibu["meta"]["inputs"],
                  "dont_hold_here": "the bound rule's remarks that the energy response hardly cancels, and that our result leaves out events that the other one has"}, z


def edges_of(cell: int) -> str:
    i, k = divmod(cell, c.PZ.size - 1)
    return f"pT {c.PT[i]:g} to {c.PT[i + 1]:g} and p∥ {c.PZ[k]:g} to {c.PZ[k + 1]:g} GeV/c"


ROWS = "in six of the 14 pT rows, {} to rows whose edges differ by 0.005 GeV/c"      # the director's rule 2 of 31 December 2026 (BOUND.md), beside the range and the pull
TOTAL, JOINT = "the total cross section", "the 205 bins taken together"
PER_BIN = "typically {:.2f} times {} (root mean square) for a single bin"


def quantities(found: list) -> str:
    return f"both {TOTAL} and {JOINT}" if len(found) == 2 else {"total": TOTAL, "joint": JOINT}[found[0]]


def said(o: dict, size: dict, r: dict, joint: bool) -> str:
    """One outcome in director-note's words."""
    n, d, s = o["outcome"], r["total"]["delta_percent"], size
    if n == 1:
        lo, hi = r["total"]["interval_95_of_our_uncertainty"]
        where = "both in the total cross section and over the 205 bins together" if joint else "in the total cross section"
        text = f"The two results agree within the uncertainties that they do not share, {where}. Our total is {abs(d):.1f}% {'larger' if d > 0 else 'smaller'}, and the 95% interval for the " \
               f"difference runs from {lo:+.2f} to {hi:+.2f} times our uncertainty."
        return text + (" So a difference larger than 0.32 of our uncertainty is not excluded." if max(abs(lo), abs(hi)) > D.SMALL else "")
    bins = f" and {PER_BIN.format(s['bins'], 'our uncertainty')}" if joint else ""
    if n == 2:
        return f"The test finds no difference between the two results, but it is too weak to call this agreement. The difference is {s['total']:.2f} times our uncertainty for the total{bins}, " \
               "and we had set 0.32 as the largest value that we call small."
    name = o["found"] if n == 3 else [k for k in o["found"] if not o["small"][k]]
    parts = [{"total": f"{s['total']:.2f} times it for the total", "joint": PER_BIN.format(s["bins"], "it")}[k] for k in name]
    if n == 3:
        text = f"The two results differ by more than the uncertainties that they do not share can explain, in {quantities(name)}. The difference is small compared with the uncertainty we quote: " \
               f"{' and '.join(parts)}. Our reported uncertainty does not include this difference."
    else:
        parts = [{"total": f"{s['total']:.2f} times our uncertainty in the total", "joint": f"typically {s['bins']:.2f} times our uncertainty (root mean square) in a single bin"}[k] for k in name]
        text = f"The two results disagree in {quantities(name)}. They differ by {' and '.join(parts)}, more than the uncertainties that they do not share can explain. " \
               "Our reported uncertainty does not include this difference."
    if joint and len(name) == 1:
        other = "joint" if name[0] == "total" else "total"
        where = {"total": TOTAL, "joint": JOINT}[other]
        if other in o["found"]:
            text += f" In {where}, they differ too, but by little compared with our uncertainty ({s['total' if other == 'total' else 'bins']:.2f} times it)."
        else:
            text += f" In {where}, the test finds no difference" + ("." if o["small"][other] else ", but it is too weak to call this agreement.")
    return text


def paragraph(r: dict, inside: dict) -> list[str]:
    """A, the outcome, the additions that apply, B: the bound words with their brackets filled. Percent, sizes and counts only; nobody rounds them again."""
    p, o, joint = r["prepared"], r["outcome"], r["tests"]["joint"] is not None
    out = [f"To compare two ways of unfolding the same five observables, we also unfolded the measured data with binned IBU in {p['grid_bins']:,} bins of all five, and summed the result to the "
           "205 muon bins. We chose the binning on simulation, and we fixed the test and its limits before we saw the difference.", said(o, r["size"], r, joint)]
    if o["outcome"] >= 3:
        name = o["found"] if o["outcome"] == 3 else [k for k in o["found"] if not o["small"][k]]
        m = p["pull_over_our_uncertainty"]
        parts = [f"{m['total' if k == 'total' else 'bins']:.2f} times our uncertainty in {TOTAL if k == 'total' else JOINT + ' (root mean square)'}" for k in name]
        out.append(f"In simulation, the sparsely filled bins of this binning alone shift the IBU result by about {' and '.join(parts)}; {ROWS.format('these numbers belong')}.")
    per = r["with_the_run_period_term"]["outcome"]
    if (per["outcome"], per["found"]) != (o["outcome"], o["found"]):
        out.append(f"With the run-period term, which counts part of the statistics twice, the outcome would be: {said(per, r['size'], r, joint)}")
    only = [k for k in r["without_the_starting_shape"]["outcome"]["found"] if k not in o["found"]]
    if only:
        out.append(f"This holds only because the choice of the starting simulation counts as an uncertainty. Without that term, the test finds a difference in {quantities(only)}.")
    single = r["single_bins_beyond_3.67_sigma"]
    if single:
        where = "; ".join(edges_of(s["bin"]) for s in single)
        out.append(f"{len(single)} single bin{'s differ' if len(single) > 1 else ' differs'} by more than 3.67 times the uncertainty of the difference, our limit for naming one"
                   + (f": {where}." if len(single) <= 3 else f". [appendix: {where}]"))
    chance = p["size_expected_by_chance"]["without"]
    for k in p["small_can_hardly_be_reached"]:
        out.append(f"Chance alone would give about {chance[k]:.2f} in {TOTAL if k == 'total' else JOINT}, so a small difference could hardly be found there.")
    if not joint:
        out.append(f"Only {p['replicas']} replicas were usable, too few to test the 205 bins together, so we judge the total alone.")
    out.append(f"On the measured data, {inside['bins']} of the 205 differences lie within the range that the two methods show in simulation for seven known truths; {ROWS.format('this range belongs')}. Several of these truths are related, so we "
               "give no probability. The uncertainty of this IBU result has no scaling, and we have not tested its coverage in the muon bins; the test of the difference uses no scaling for either "
               "result. The two methods also treat the background, the bins, and the events without a true $q_3$ or $W$ differently. The comparison therefore does not show which result is closer to "
               "the truth, or what causes a difference.")
    return out


def within(delta: np.ndarray, truths: dict, cells: np.ndarray) -> dict:
    """How many of the 205 differences, and whether the total's, lie in the range of the seven known truths, its limits included. No test."""
    lo, hi = truths["range"]["lowest"], truths["range"]["highest"]
    ok = (np.asarray(lo["bins"]) <= delta[:-1]) & (delta[:-1] <= np.asarray(hi["bins"]))
    own = np.isin(np.asarray(cells) // (c.PZ.size - 1), OTHER_EDGES)
    return {"bins": int(ok.sum()), "of": int(ok.size), "total": bool(lo["total"] <= delta[-1] <= hi["total"]),
            "bins_whose_range_is_for_our_own_pT_edges": int(own.sum()), "of_these_inside": int((ok & own).sum())}


OTHER_EDGES = [i for i in range(c.PT.size - 1) if (c.PT[i], c.PT[i + 1]) != (c.OWN_PT[i], c.OWN_PT[i + 1])]     # rows whose edges differ: 0.07 and 0.075, 0.33 and 0.325, 0.47 and 0.475


# ---------------------------------------------------------------------------------------------------------------- the command

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    needs = {"factors": ("five", "projection", "projection-json", "without", "ours"), "vectors": ("inputs",), "prepare": ("ours", "ibu", "choice", "truths"),
             "read": ("ours", "ibu", "choice", "truths", "prepared")}
    for step, names in needs.items():
        s = sub.add_parser(step, allow_abbrev=False)
        for n in names:
            s.add_argument("--" + n, nargs=2, required=True, metavar=("FILE", "SHA"))
        s.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if os.path.lexists(a.out):
        refuse(f"{a.out} exists")
    raw = lambda k: c.pinned_bytes({"path": str(Path(getattr(a, k)[0]).resolve()), "sha256": getattr(a, k)[1]}, Path("/"), k)  # noqa: E731
    code = {Path(m).name: sha(Path(m).read_bytes()) for m in (__file__, D.__file__, c.__file__, v.__file__)}
    if a.step == "factors":
        ours = arrays(raw("ours"))
        f = factors(c.strict_json(raw("five"), "five"), Path(a.five[0]).resolve().parent, arrays(raw("projection")), c.strict_json(raw("projection_json"), "projection.json")["views"]["M205"],
                    arrays(raw("without")), ours)
        D.write(a.out, {"factors.npz": npz(f | {"meta": np.array(json.dumps({"schema": "ibu5-factors/1", "ours": a.ours[1], "code_sha256": code}))})})
        print(f"factors: {len(f['runs'])} runs; our result's values come out again bit for bit")
    elif a.step == "vectors":
        got, checks = vectors(c.strict_json(raw("inputs"), "INPUTS.json"), Path(a.inputs[0]).resolve().parent)
        meta = {"schema": "vectors-205/1", "result": RESULT, "status": checks["status"], "rules": RULES, "choice": checks["inputs_sha256"]["choice"], "inputs": a.inputs[1]}
        D.write(a.out, {"IBU.npz": npz(got | {"meta": np.array(json.dumps(meta))}), "vectors.json": D.dump({"schema": "ibu5-vectors/1", "controls": checks, "code_sha256": code})})
        print(f"vectors: {checks['variations']} variations and {checks['replicas']} replicas; both bit-for-bit controls are equal")
    else:
        ours, ibu, choice, truths = both(a)
        doc, z = prepared(a, ours, ibu, choice)
        if a.step == "prepare":
            V = D.packed(z)
            D.write(a.out, {"V.npz": V, "prepared.json": D.dump(doc | {"V_npz": sha(V), "code_sha256": code})})
            print(f"PREPARED: {doc['replicas']} replicas, joint test {'yes' if doc['joint_test'] else 'no'}. The central values weren't compared")
            return 0
        folder, digest = Path(a.prepared[0]), a.prepared[1]
        old = json.loads(c.pinned_bytes({"path": str((folder / "prepared.json").resolve()), "sha256": digest}, Path("/"), "prepared.json"))
        stored = arrays(c.pinned_bytes({"path": str((folder / "V.npz").resolve()), "sha256": old["V_npz"]}, Path("/"), "V.npz"))
        if old["code_sha256"] != code or old["inputs_sha256"] != doc["inputs_sha256"] or np.abs(z["V"] - stored["V"]).max() > 1e-12 * np.abs(stored["V"]).max():
            refuse("a program, a file or V isn't the one that was prepared")
        r, delta = D.read(ours, ibu, old, stored)
        inside = within(delta, truths, stored["bins"])
        text = paragraph(r, inside)
        r |= {"schema": "ibu5-read/1", "rules": RULES, "inside_the_range_of_the_known_truths": inside, "for_the_note": text, "prepared_sha256": digest}
        D.write(a.out, {"readout.json": D.dump(r), "SUMMARY.md": (D.summary(r) + "\n## For the note, in the bound words\n\n" + "\n\n".join(text) + "\n").encode(),
                        "delta.npz": D.packed({"delta": delta, "sigma": np.sqrt(np.diag(stored["V"])), "bins": stored["bins"]})})
        print(f"READ: the outcome is in {a.out}/SUMMARY.md. All controls passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
