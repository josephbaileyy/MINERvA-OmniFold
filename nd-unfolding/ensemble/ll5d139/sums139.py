#!/usr/bin/env python3
"""The additional reading of LL5D-139 for sums of bins and for shares: reported139.py's three readings, for a table of named entries.

    sums139.py prepare <files> --out NEW_DIR
    sums139.py read    <files> --prepared DIR/prepare.json --expect-prepared-sha256 H --out NEW_DIR

<files> are reported139.py's, but for the seeds and the bins (each with its --expect-...-sha256 H):
    --entries F         ``ll5d139-sums/1``: {"entries": [{"name", "boxes": [{AXIS: [LOW, HIGH]}], "divide_by": [boxes]}]}, reported139.py's boxes
    --seeds F           ``ll5d139-reported-seeds/1``: {"seeds": {TUNE: {"entries": {"tested": N, "scaling": N}}}}
    --spectra-seeds F   the seeds of the five spectra: none of them may come back here

An entry without ``divide_by`` is a sum S. With it, it is the share R = S / N, and N varies too:
    covariance        every term is formed for the sums S and N themselves, each as one bin; then J C J^T, with J = (1/N, -S/N^2) at the tune's noise-free result
    errors            S/N after the scoring steps less S/N of the truth: the real ratio, not the first order
    expected counts   the made-up errors of S and N times J, against that sigma
Single counts only: no joint count, and no bound reading to compare with. The ``tested`` reading has this program's own expected count.

``read`` runs with the first step's code only. It also records, by yes or no, whether the muon bins that aren't reported are empty in the pseudo-experiments and in their truths.

Everything else is reported139.py's: its functions, controls 2 to 4, two steps, and what it says beside each number. Standard output has checksums only.
MEASURES, when run: counts beside the numbers expected. CANNOT AUTHORIZE: a verdict, or a sentence in the note. Exit: 0 written, 3 STOP.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import hadronic139 as had  # noqa: E402
import joint205_139 as j205  # noqa: E402
import pairs139  # noqa: E402
import read139  # noqa: E402
import reported139 as rep  # noqa: E402
from read139 import need  # noqa: E402

SCHEMA, SCHEMA_ENTRIES = "ll5d139-sums-reading/1", "ll5d139-sums/1"
TABLE = "entries"
GROUP, N_GROUP = ("A3 ", "A4 ", "A5 "), 20                          # every bin of E_avail, q3 and W: the entries whose lowest count is named
NO_JOINT = dict.fromkeys(rep.READINGS, False)


# --------------------------------------------------------------------------------------------------------- the entries

def read_entries(a) -> list[dict]:
    d = json.loads(read139.pinned(a.entries, a.expect_entries_sha256))
    need(d.get("schema") == SCHEMA_ENTRIES and isinstance(d.get("entries"), list) and d["entries"], f"not {SCHEMA_ENTRIES}")
    names = [e.get("name") for e in d["entries"]]
    need(all(set(e) in ({"name", "boxes"}, {"name", "boxes", "divide_by"}) for e in d["entries"]), "an entry has other fields than name, boxes and divide_by")
    need(all(isinstance(n, str) and n and "\t" not in n and "\n" not in n for n in names) and len(set(names)) == len(names), "two entries have one name, or a name is missing")
    need(sum(n.startswith(GROUP) for n in names) == N_GROUP, f"not {N_GROUP} entries A3 to A5")
    return d["entries"]


def as_bins(entries: list[dict]) -> tuple[list[dict], np.ndarray]:
    """The sums S, then the totals N, as reported139's bins; and for each entry the place of its N, or -1."""
    totals = [i for i, e in enumerate(entries) if "divide_by" in e]
    place = np.full(len(entries), -1)
    place[totals] = len(entries) + np.arange(len(totals))
    return ([{"name": e["name"], "boxes": e["boxes"]} for e in entries] +
            [{"name": f"total of {entries[i]['name']}", "boxes": entries[i]["divide_by"]} for i in totals]), place


def values(x, place) -> np.ndarray:
    """Each entry's value from the sums (the last axis): S, or S / N."""
    x = np.asarray(x, float)
    S = x[..., :place.size]
    return np.where(place >= 0, S / np.where(place >= 0, x[..., place], 1), S)


def slopes(X, place) -> np.ndarray:
    """J: how each entry changes with each sum, at X."""
    n = place.size
    J = np.zeros((n, X.size))
    for i, k in enumerate(place):
        J[i, i] = 1 if k < 0 else 1 / X[k]
        if k >= 0:
            J[i, k] -= X[i] / X[k] ** 2
    return J


def first_order(y: dict, J, p) -> dict:
    """reported139.covariances' result for the sums, carried over to the entries: every matrix as J C J^T, every law's values times J."""
    turn = lambda C: J @ C @ J.T  # noqa: E731
    at = {"C": turn(y["at"]["C"]), "blocks": {"stat": turn(y["at"]["blocks"]["stat"])}, "gauss": turn(y["at"]["gauss"]), "n_stat": y["at"]["n_stat"],
          "laws": [p.v.null.Discrete(law.values @ J.T, law.probs) for law in y["at"]["laws"]]}
    out = {"C": {r: turn(C) for r, C in y["C"].items()}, "terms": {k: turn(C) for k, C in y["terms"].items()}}
    need(all((np.diag(C) > 0).all() for C in out["C"].values()), "an entry has no uncertainty")
    unit = p.units.in_sigma(at)
    return {**out, "unit": unit, "sigma": unit["sigma"]}


# ------------------------------------------------------------------------------------------------------------ the steps

def common(a, m: dict, p, toys: bool) -> dict:
    """The members in the sums, the covariances of the entries at both tunes, and controls 2 to 4: reported139.common's steps, for one table."""
    v, files, every16 = p.v, p.run.Files(), np.ones(16, bool)
    read139.pinned(a.rule, a.expect_rule_sha256)
    entries = read_entries(a)
    bins, place = as_bins(entries)
    seeds = rep.read_seeds(a, [TABLE], p)
    others = rep.table_of(read139.pinned(a.spectra_seeds, a.expect_spectra_seeds_sha256), rep.SCHEMA_SEEDS, "seeds")
    need(not {n for x in seeds.values() for y in x.values() for n in y.values()} & {n for x in others.values() for y in x.values() for n in y.values()},
         "a seed of the five spectra comes back")
    files.repo("h2_definition")
    tables = rep.Tables(v.REPO / p.run.PINS["h2_definition"][0], {TABLE: bins}, m, p)
    p.reader.run.Place = lambda cells, definition: rep.Place(cells, definition, p, tables)
    x = {"tables": tables, "exposure": rep.exposure(files, p), "added": rep.read_added(a, files, tables, v), "scaling": {}}
    trig = rep.factors(files, p)
    w = j205.load(a, m, p.reader, toys=toys)
    got, ms = w["got"], j205.members(a, m)
    x["central"] = {t: files.npz(*ms[n]["union"], f"again/{n}")["union_xsec"] for t, n in ((None, rep.CENTRAL), *((t, f"ll5d_{t}_central_T") for t in v.TUNES))}
    rep.control4(x, got, p)
    controls = {"3": "version 1's C_e gives version 1's V_F", "3_resum_max_rel": w["resum"], "lateral_signs": w["signs"], "4": "equal to 1e-12",
                "projection_max_rel": had.committed_centrals(got[rep.CENTRAL]["X"], files, p), "2": rep.control2(x, got[rep.CENTRAL]["X"], files, m, p)}
    use, out, edges = np.ones(len(bins), bool), {}, {}
    need(all((got[n]["X"][TABLE] > 0).all() for n in (rep.CENTRAL, *(f"ll5d_{t}_central_T" for t in v.TUNES))), "a sum is not positive on data or at a tune")
    for t in v.TUNES:
        x["scaling"][t], edges[t] = rep.scaling16(j205.covariance(t, "own", range(1, j205.N_ALL + 1), "cells", every16, w, m, v), trig, p)
        y = rep.covariances(t, TABLE, use, x, w, m, p)
        X = y["at"]["X_T"]
        need(not (values(X, place)[place >= 0] == 1).any(), "a share divides a sum by itself")
        out[t] = {**first_order(y, slopes(X, place), p), "at": y["at"], "value": values(X, place),
                  **{k: y[k][:len(entries)] for k in ("inside", "ratio")}, **{f"{k}_total": [float(y[k][i]) if i >= 0 else None for i in place] for k in ("inside", "ratio")}}
    return {"w": w, "members": ms, "entries": entries, "place": place, "tunes": out, "seeds": seeds, "edges": edges, "controls": controls, "seen": {**w["seen"], **files.seen}}


def prepare(a, m: dict, p) -> tuple[dict, dict, dict]:
    c = common(a, m, p, toys=False)
    need(not any("_toy_" in n for n in c["w"]["got"]), "a pseudo-experiment was opened")
    out = {t: {"expected": rep.expected(y, c["seeds"][t][TABLE], NO_JOINT, p.v), "inside_the_sixteen_regions": y["inside"],
               "total_inside_the_sixteen_regions": y["inside_total"], "tune_over_data": y["ratio"], "total_tune_over_data": y["ratio_total"], "seeds": c["seeds"][t][TABLE]} for t, y in c["tunes"].items()}
    return ({"tunes": out, "names": [e["name"] for e in c["entries"]], "vectors": rep.N_VECTORS, "eigenvalue_ratio_at_the_group_edges": c["edges"], "controls": c["controls"]},
            c["seen"], {f"{t}/{r}": C for t, y in c["tunes"].items() for r, C in y["C"].items()})


def identity(a) -> dict:
    return {**{f"{k}_sha256": getattr(a, f"expect_{k}_sha256") for k in ("rule", "seeds", "spectra_seeds", "entries", "added_files")}, "classes_sha256": j205.classes(a)}


def prepared(a, code: dict) -> tuple[dict, dict]:
    d = json.loads(read139.pinned(a.prepared, a.expect_prepared_sha256))
    need((d.get("schema"), d.get("step")) == (SCHEMA, "prepare") and all(d.get(k) == x for k, x in identity(a).items()), "the prepared record is another one's")
    rep.same_code(d.get("code_sha256"), code)
    with np.load(io.BytesIO(read139.pinned(a.prepared.with_name(rep.MATRICES), d.get("covariances_sha256"))), allow_pickle=False) as z:
        return d, {k: z[k] for k in z.files}


def not_reported(names: list[str], ms: dict, cells, files, v) -> dict[str, str]:
    """Whether the muon bins that aren't reported are empty: every cell of the grid there is zero, in every one of the pseudo-experiments."""
    outside = np.ones(v.MUON, bool)
    outside.ravel()[np.asarray(cells)] = False
    outside, says = outside[v.common.union_to_fine_pt(v.UNION, v.FINE)], {}
    for what, key in (("unfolded", "union_xsec"), ("truth", "union_xtrue")):
        says[what] = "yes" if not any(files.npz(*ms[n]["union"], f"again/{n}")[key][outside].any() for n in names) else "no"
    return says


COLUMNS = ("covered", "of", "sigma", "expected", "expected_with_the_other_draws", "share", "share_for_low", "share_for_high", "chance_this_low", "chance_this_high")


def read(a, m: dict, p, code: dict) -> tuple[dict, dict, str]:
    v = p.v
    d, matrices = prepared(a, code)                                 # before a member is opened
    c = common(a, m, p, toys=True)
    now = {f"{t}/{r}": C for t, y in c["tunes"].items() for r, C in y["C"].items()}
    need(sorted(now) == sorted(matrices) and all(j205.same_matrix(C, matrices[k]) for k, C in now.items()), "a covariance is not the prepared one")     # before any error is formed
    files, empty, low, w = p.run.Files(), {}, {}, c["w"]
    text = lambda q: "" if q is None else repr(float(q))  # noqa: E731
    beside = ("inside", "inside_total", "ratio", "ratio_total")
    lines = ["\t".join(("entry", "kind", "tune", "reading", "inside_the_sixteen_regions", "total_inside_the_sixteen_regions", "tune_over_data", "total_tune_over_data", *COLUMNS, "says"))]
    for t, y in c["tunes"].items():
        low[t] = {}
        x = pairs139.experiments(t, TABLE, np.ones(len(as_bins(c["entries"])[0]), bool), y["at"], w, m, v)
        T = values(x["T"], c["place"])
        E, mean, e = values(x["after"], c["place"]) - T, T.mean(axis=0), d["tunes"][t]["expected"]
        empty[t] = not_reported([f"ll5d_{t}_toy_all_{s}" for s in m["ll5d"].TOY_SEEDS[t]], c["members"], w["cells"], files, v)
        for r, C in y["C"].items():
            sigma = np.sqrt(np.diag(C))
            n, group = (np.abs(E) <= sigma).sum(axis=0), []
            for i, entry in enumerate(c["entries"]):
                one = rep.one_count(int(n[i]), len(E), r, {k: {q: z["bins"] for q, z in b.items()} for k, b in e.items()}, lambda q, i=i: float(q[i]), None, v.null)
                one["sigma"] = float(sigma[i] / mean[i])
                lines.append("\t".join((entry["name"], "share" if "divide_by" in entry else "sum", t, r, *(text(y[k][i]) for k in beside),
                                        *(repr(one[k]) for k in COLUMNS), rep.SAYS[r])))
                if entry["name"].startswith(GROUP):
                    group.append(({"name": entry["name"]}, one))
            low[t][r] = rep.lowest(group)
    doc = {"verdict": None, "bound_verdicts": "unchanged by this reading, whatever it shows", "joint_count": "none", "replicas": j205.N_ALL, "vectors": d["vectors"],
           "lowest_of_A3_to_A5": low, "muon_bins_not_reported_are_empty": empty, "eigenvalue_ratio_at_the_group_edges": c["edges"], "prepared_sha256": a.expect_prepared_sha256,
           "entries": c["entries"], "controls": {**c["controls"], "2_existing_replicas_equal": j205.N_CONTROLS}}
    return doc, {**c["seen"], **files.seen}, "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------------------------------- main

SHARED = (*j205.SHARED, "rule", "seeds", "spectra-seeds", "added-files", "entries")


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="sums139.py", allow_abbrev=False)
    p.add_argument("step", choices=("prepare", "read"))
    for k in ("producer-repo", "root", "assembly", "added-root", "out", *(f"{g}-{d}" for g in ("first", "own", "new") for d in ("unfolds", "unions"))):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--expect-pins-sha256", required=True)
    for k in (*SHARED, *(("prepared",) if argv[:1] == ["read"] else ())):
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def run(a) -> dict[str, str]:
    """One step, then its output: all files or none. The frame is reported139.run's."""
    need(not a.out.exists() and a.out.parent.is_dir(), f"{a.out.name} exists, or its folder does not")
    pins = bind139.read_pins(a.pins)
    need(pins["sha256"] == a.expect_pins_sha256, f"{a.pins.name} is not the pins file given")
    bind139.require(pins, bind139.NEEDS["muon"])                    # before any producer import
    proof = e139.class_proof(a.producer_repo)
    mods, before = e139.load(a.producer_repo)
    p = rep.programs()
    code = p.run.code_record()                                      # from a clean checkout, and before a value is read
    code["code_sha256"]["nd-unfolding/fd_ct_5b_audit.py"] = p.run.sha((rep.ND / "fd_ct_5b_audit.py").read_bytes())
    dump = lambda d: (json.dumps(rep.listed(d), indent=1, sort_keys=True, allow_nan=False) + "\n").encode()  # noqa: E731
    texts: dict[str, bytes] = {}
    with bind139.bound("muon", pins) as binding:
        if a.step == "prepare":
            doc, seen, matrices = prepare(a, bind139.modules(), p)
            buffer = io.BytesIO()
            np.savez(buffer, **matrices)
            texts[rep.MATRICES] = buffer.getvalue()
            doc["covariances_sha256"] = p.run.sha(texts[rep.MATRICES])
        else:
            doc, seen, table = read(a, bind139.modules(), p, code["code_sha256"])
            texts["entries.tsv"] = table.encode()
    after = e139.loaded(mods)
    need(before["pass"] and after["pass"], "a loaded module is not the producer checkout's own")
    texts[f"{a.step}.json"] = dump({"schema": SCHEMA, "step": a.step, "definition": "139", **identity(a), "code_sha256": code["code_sha256"], **doc})
    texts["record.json"] = dump({"schema": f"{SCHEMA}-record", "step": a.step, "inputs_sha256": seen, "binding": binding, "proof": proof, "loaded_before": before, "loaded_after": after,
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
    print(f"LL5D139-SUMS {a.step} written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
