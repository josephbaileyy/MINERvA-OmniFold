#!/usr/bin/env python3
"""Input files for the 2D run: event files with only pT and p_parallel, so that no simulated event is left out.

2,801 of 32.8 million simulated events have no true q3 or W. The five-variable dumper (s5p_input_dumps.py) drops them
from the shifted, detector-response and run-period files, and gives them the central weight in the detector
variations. In 2D they count.

    two_variable_inputs.py events   --root R --old-npz O --old-bkg B --cv-npz C [--part] --out X --out-bkg Y
    two_variable_inputs.py detector --root R --cv-npz C --old-dir D --bank K --out DIR
    two_variable_inputs.py weights  --cv-npz C --old-dir D --bank K --universes a_0,b_1,... --out J

``events``    makes one event file again from its merged event-loop file, with the driver's own collectors
              (unfold_nd_omnifold_unbinned) and no third variable. It writes only if TODAY'S FILE IS CONTAINED in the
              new one: every simulated and every background row, in order, with the same pT, p_parallel, weights and
              flags; the data rows all the same. The rows on top are the ones the dumper dropped; their number is
              limited. ``--part``: the file is one run period, so there may be fewer of them, and its data are not
              the central file's. The central file itself (--old-npz = --cv-npz) must come out with none on top.
``detector``  reads the 8 detector variations' event weights for every row. On the rows that today's files
              (``--old-dir``, s5p_input_dumps.py detector) took from the event file they must be the same bytes. On the
              others the new ones hold the variation's own weight. Where the older set (``--bank``) has the
              variation, it says whether that set already had it.
``weights``   the weights of these rows in the weight variations' files: how many are not finite, negative or zero, and
              how their ratio to the central weight compares with that of the other events in the same bin. It judges
              nothing but finiteness and sign.

Each call writes one result and a ``.done`` record with the sums; it refuses to overwrite. A call that finds its
``.done`` record and the files it names, with their sums, does nothing (a stopped job can go on).
Exit: 0 done, 2 usage, 3 a file exists without its record, 4 a check failed (nothing written).

MEASURES: nothing; it re-expresses event-loop outputs. CANNOT AUTHORIZE: any uncertainty, choice or adoption.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
for p in (str(_ND.parent / "2d-unfolding"), str(_ND)):
    if p not in sys.path:
        sys.path.insert(0, p)
from s5p_input_dumps import DETECTOR_BANDS, sha256  # noqa: E402

NONE = -9999.0            # the central file's value for "no true value"
MISSING = 2801            # rows without a true q3 or W in the central file
ON_TOP = (2700, 2900)     # a whole-exposure file: how many rows may come on top. A shift moves a few over the edges
TREES = {"mc_signal_reco": ("MC", "MC_pz", "sim", "sim_pz", "sim_pass", "w_truth", "w_reco"),
         "mc_truth_denom": ("MC", "MC_pz", "w_truth"),
         "mc_background": ("sim_background", "sim_background_pz", "sim_background_pass", "w_bkg"),
         "data": ("measured", "measured_pz", "measured_pass")}


class Refused(RuntimeError):
    """A check failed; nothing is written."""


def need(ok, message: str) -> None:
    if not ok:
        raise Refused(message)


def on_top(new: list, old: list, limit: int, what: str, chunk: int = 1 << 16) -> np.ndarray:
    """The rows of ``new`` that ``old`` lacks. ``old`` must be ``new`` without them, in the same order, exactly equal
    in every column. Refused if a row of ``old`` is not found or more than ``limit`` rows are on top."""
    n_new, n_old = len(new[0]), len(old[0])
    need(all(len(c) == n_new for c in new) and all(len(c) == n_old for c in old) and len(new) == len(old), f"{what}: columns")
    need(0 <= n_new - n_old <= limit, f"{what}: {n_new} rows, today's file {n_old}: not within {limit} on top")
    i = j = 0
    top = []
    while j < n_old:
        m = min(chunk, n_old - j)
        need(n_new - i >= m, f"{what}: row {j} of today's file or a later one is missing")
        same = np.ones(m, bool)
        for a, b in zip(new, old):
            same &= a[i:i + m] == b[j:j + m]
        k = m if same.all() else int(np.argmin(same))
        i, j = i + k, j + k
        if k < m:
            top.append(i)
            i += 1
            need(len(top) <= n_new - n_old, f"{what}: row {j} of today's file is missing or changed")
    return np.asarray(top + list(range(i, n_new)), dtype=np.int64)


def light(tree, more=()):
    """Reads of ``tree`` touch only the branches used here. A name forgotten here would come back as a constant, and
    the comparison with today's file would refuse it."""
    need(bool(tree), "a tree is missing")
    tree.SetBranchStatus("*", 0)
    for b in (*TREES[tree.GetName()], *more):
        need(bool(tree.GetBranch(b)), f"{tree.GetName()} has no branch {b}")
        tree.SetBranchStatus(b, 1)
    return tree


def drivers():
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    return u2d, und


def open_root(path: Path):
    import ROOT
    f = ROOT.TFile.Open(str(path), "READ")
    need(bool(f) and not f.IsZombie(), f"cannot open {path}")
    return f


def finished(record: Path, files: list) -> bool:
    if record.exists():
        r = json.loads(record.read_text())
        need(set(r["files"]) == {p.name for p in files} and all(p.exists() and sha256(p) == r["files"][p.name] for p in files),
             f"{record} does not describe the files beside it")
        print(json.dumps({"already done": record.name}))
        return True
    left = [str(p) for p in files if p.exists()]
    if left:
        print(f"REFUSED: exists without its record: {left}")
        raise SystemExit(3)
    record.parent.mkdir(parents=True, exist_ok=True)
    return False


def finish(record: Path, files: list, facts: dict, t0: float) -> int:
    out = {"schema": "two-variable-inputs/1", **facts, "files": {p.name: sha256(p) for p in files},
           "program_sha256": sha256(Path(__file__).resolve()), "seconds": round(time.time() - t0, 1)}
    part = record.with_suffix(".part")
    part.write_text(json.dumps(out, indent=1) + "\n")
    part.rename(record)
    print(json.dumps(out))
    return 0


def missing_rows(z) -> np.ndarray:
    rows = np.flatnonzero(np.any(np.asarray(z["MCgen"]) < -9000, axis=1))
    need(rows.size == MISSING, f"the central file has {rows.size} rows without a true value, not {MISSING}")
    return rows


def events(a) -> int:
    t0 = time.time()
    files, record = [a.out, a.out_bkg], a.out.with_suffix(".done")
    if finished(record, files):
        return 0
    u2d, und = drivers()
    edges = [np.asarray(u2d.PT_EDGES, float), np.asarray(u2d.PZ_EDGES, float)]
    box = (edges[0][0], edges[0][-1], edges[1][0], edges[1][-1])
    f = open_root(a.root)
    data_pot, _, scale = u2d.get_pot_scales(f)
    sig = und.collect_signal_nd(light(f.Get("mc_signal_reco")), [], *box, scale, use_weights=True)
    td = und.collect_truth_denom_nd(light(f.Get("mc_truth_denom")), [], *box, scale, use_weights=True)
    b_pt, b_pz, _, b_w = und.collect_bkg_nd(light(f.Get("mc_background")), [], scale, *box)
    m_pt, m_pz, _ = und.collect_data_nd(light(f.Get("data")), [], *box)
    f.Close()
    gen = np.column_stack([sig["truth_pt"], sig["truth_pz"]]).astype(np.float32)
    reco = np.column_stack([sig["reco_pt"], sig["reco_pz"]]).astype(np.float32)
    measured = np.column_stack([m_pt, m_pz]).astype(np.float32)

    old, cv, ob = (np.load(p, allow_pickle=True) for p in (a.old_npz, a.cv_npz, a.old_bkg))
    central = sha256(a.old_npz) == sha256(a.cv_npz)
    og, om = np.asarray(old["MCgen"]), np.asarray(old["MCreco"])
    for k in (0, 1):
        need(np.array_equal(np.asarray(old[f"edges_{k}"], float), edges[k]), f"edges of axis {k} differ")
    need(float(old["data_pot"]) == data_pot, "the data exposure differs from today's file")
    top = on_top([gen[:, 0], gen[:, 1], reco[:, 0], reco[:, 1], sig["pass_reco"], sig["pass_truth"], sig["w_truth"], sig["w_reco"]],
                 [og[:, 0], og[:, 1], om[:, 0], om[:, 1], np.asarray(old["pass_reco"], bool), np.asarray(old["pass_truth"], bool),
                  np.asarray(old["w_truth"], float), np.asarray(old["w_reco"], float)], 0 if central else ON_TOP[1], "simulated events")
    need(central or a.part or top.size >= ON_TOP[0], f"only {top.size} events on top of today's file, at least {ON_TOP[0]} expected")
    need(np.array_equal(measured, np.asarray(old["measured"])[:, :2]), "the data differ from today's file")
    need(a.part or np.array_equal(measured, np.asarray(cv["measured"])[:, :2]), "the data differ from the central file")
    bkg = np.column_stack([b_pt, b_pz]).astype(np.asarray(ob["bkg_reco"]).dtype)
    o_bkg = np.asarray(ob["bkg_reco"])
    b_top = on_top([bkg[:, 0], bkg[:, 1], b_w], [o_bkg[:, 0], o_bkg[:, 1], np.asarray(ob["bkg_w"], float)], 0 if central else 100, "background")

    # how the events on top compare with the central file's events without a true value; a record, not a condition:
    # a shift may move true or measured values
    lost = missing_rows(cv)
    c = np.asarray(cv["MCgen"])[lost][:, :2]
    known = {tuple(x) for x in c.tolist()}
    same_truth = sum(tuple(x) in known for x in gen[top].tolist())
    pt = sig["pass_truth"]
    denom, _ = und.histnd([td["pt"], td["pz"]], td["w"], edges)
    rows, _ = und.histnd([sig["truth_pt"][pt], sig["truth_pz"][pt]], sig["w_truth"][pt], edges)
    need(np.allclose(rows, denom, rtol=1e-3, atol=0.0), "the truth-passing rows and the truth denominator differ by more than 0.1% in a bin")
    data_nd, _ = und.histnd([m_pt, m_pz], np.ones(m_pt.size), edges)
    bkg_nd, _ = und.histnd([b_pt, b_pz], b_w, edges)
    m_w = und.build_measured_training_nd([m_pt, m_pz], data_nd, bkg_nd, edges)

    np.savez_compressed(a.out, axes=np.array([], dtype=object), MCgen=gen, MCreco=reco, measured=measured, pass_reco=sig["pass_reco"],
                        pass_truth=pt, w_truth=sig["w_truth"], w_reco=sig["w_reco"], measured_weights=m_w, denom_nd=denom,
                        flux=np.asarray(old["flux"], float), data_pot=data_pot, n_nucleons=np.asarray(old["n_nucleons"]),
                        edges_0=edges[0], edges_1=edges[1], nedges=2)
    meta = {"schema": "two-variable-bkg/1", "omnifile": str(a.root), "npz": str(a.out), "npz_sha256": sha256(a.out), "axes": []}
    np.savez_compressed(a.out_bkg, bkg_reco=bkg, bkg_w=b_w, bkg_nd=bkg_nd, meta=json.dumps(meta))
    back = np.load(a.out, allow_pickle=True)
    need(np.array_equal(back["MCgen"], gen) and np.array_equal(back["w_reco"], sig["w_reco"]), "the written file reads back differently")
    return finish(record, files, {
        "kind": "events", "root": str(a.root), "root_bytes": a.root.stat().st_size, "old_npz_sha256": sha256(a.old_npz),
        "old_bkg_sha256": sha256(a.old_bkg), "central": central, "part": a.part, "simulated": len(gen), "data": len(measured), "background": len(bkg),
        "on_top": int(top.size), "on_top_selected": int(sig["pass_reco"][top].sum()), "on_top_true": int(pt[top].sum()),
        "on_top_with_a_central_event's_truth": int(same_truth), "background_on_top": int(b_top.size),
        "rows_over_denominator_largest_difference": float(np.max(np.abs(rows / np.where(denom > 0, denom, 1) - (denom > 0))))}, t0)


def detector(a) -> int:
    t0 = time.time()
    unis = [u.replace(":", "_") for u in DETECTOR_BANDS]
    files, record = [a.out / f"{u}_{k}.npy" for u in unis for k in ("wt", "wr")], a.out / "detector.done"
    if finished(record, files):
        return 0
    u2d, und = drivers()
    box = (u2d.PT_EDGES[0], u2d.PT_EDGES[-1], u2d.PZ_EDGES[0], u2d.PZ_EDGES[-1])
    f = open_root(a.root)
    _, _, scale = u2d.get_pot_scales(f)
    pairs = []
    for u in DETECTOR_BANDS:
        band, _, i = u.partition(":")
        s = f"{u2d._sanitize_band_for_branch(band)}_{int(i)}"
        pairs.append((f"w_truth_{s}", f"w_reco_{s}"))
    sig = und.collect_signal_nd(light(f.Get("mc_signal_reco"), [b for p in pairs for b in p]), [], *box, scale, use_weights=True, extra_wbranches=pairs)
    f.Close()
    z = np.load(a.cv_npz, allow_pickle=True)
    lost = missing_rows(z)
    g, r = np.asarray(z["MCgen"]), np.asarray(z["MCreco"])
    on_top([np.asarray(c, np.float32) for c in (sig["truth_pt"], sig["truth_pz"], sig["reco_pt"], sig["reco_pz"])] + [sig["w_truth"], sig["w_reco"]],
           [g[:, 0], g[:, 1], r[:, 0], r[:, 1], np.asarray(z["w_truth"], float), np.asarray(z["w_reco"], float)], 0, "simulated events")
    rest = np.ones(len(g), bool)
    rest[lost] = False
    facts = {}
    new = {}
    for k, u in enumerate(unis):
        for key, col in (("wt", sig["extra_wt"][k]), ("wr", sig["extra_wr"][k])):
            w = np.asarray(col).astype(np.float32)
            old = np.load(a.old_dir / f"{u}_{key}.npy")
            need(old.dtype == np.float32 and old.shape == w.shape and np.array_equal(w[rest], old[rest], equal_nan=True),
                 f"{u}_{key}: differs from today's file outside the events without a true value")
            need(np.isfinite(w[lost]).all() and (w[lost] >= 0).all(), f"{u}_{key}: a weight of these events is not finite or negative")
            facts[f"{u}_{key}"] = {"changed": int((w[lost] != old[lost]).sum())}
            bank = a.bank / f"{u}_{key}.npy"
            if bank.exists():
                b = np.load(bank)
                facts[f"{u}_{key}"]["older set equals the new"] = bool(b.dtype == w.dtype and np.array_equal(b, w, equal_nan=True))
            new[f"{u}_{key}"] = w
    a.out.mkdir(parents=True, exist_ok=True)
    for name, w in new.items():
        np.save(a.out / f"{name}.npy", w)
    return finish(record, files, {"kind": "detector", "root": str(a.root), "root_bytes": a.root.stat().st_size,
                                  "cv_npz_sha256": sha256(a.cv_npz), "events": MISSING, "variations": facts}, t0)


def weights(a) -> int:
    t0 = time.time()
    unis, record = a.universes.split(","), a.out.with_suffix(".done")
    if finished(record, [a.out]):
        return 0
    u2d, und = drivers()
    z = np.load(a.cv_npz, allow_pickle=True)
    lost = missing_rows(z)
    g, passed = np.asarray(z["MCgen"])[:, :2], {"wt": np.asarray(z["pass_truth"], bool), "wr": np.asarray(z["pass_reco"], bool)}
    e0, e1 = np.asarray(u2d.PT_EDGES, float), np.asarray(u2d.PZ_EDGES, float)
    cell = (np.clip(np.searchsorted(e0, g[:, 0], "right") - 1, 0, len(e0) - 2) * (len(e1) - 1)
            + np.clip(np.searchsorted(e1, g[:, 1], "right") - 1, 0, len(e1) - 2))
    is_lost = np.zeros(len(g), bool)
    is_lost[lost] = True
    n = (len(e0) - 1) * (len(e1) - 1)
    out, bad = {}, []
    for u in unis:
        for key, cv_key in (("wt", "w_truth"), ("wr", "w_reco")):
            first, second = a.bank / f"{u}_{key}.npy", a.old_dir / f"{u}_{key}.npy"
            w = np.asarray(np.load(first if first.exists() else second), float)
            cw = np.asarray(z[cv_key], float)
            need(w.shape == cw.shape, f"{u}_{key}: {w.shape} weights for {cw.shape} rows")
            l, c = w[lost], cw[lost]
            row = {"not_finite": int((~np.isfinite(l)).sum()), "negative": int((l < 0).sum()), "zero": int(((l == 0) & (c != 0)).sum()),
                   "equal_to_central": int((l.astype(np.float32) == c.astype(np.float32)).sum())}
            w = np.nan_to_num(w, nan=0.0, posinf=0.0, neginf=0.0)       # as the unfolding does (s5p_universe.weights)
            ok = passed[key]
            s = {}
            for name, m in (("these", ok & is_lost), ("others", ok & ~is_lost)):
                s[name] = np.bincount(cell[m], w[m], n), np.bincount(cell[m], cw[m], n)
            use = (s["these"][1] > 0) & (s["others"][1] > 0)
            these, others = (s[k][0][use] / s[k][1][use] for k in ("these", "others"))
            weight = s["these"][1][use]
            row["mean_ratio"] = float(np.average(these, weights=weight))
            row["mean_ratio_of_the_others_in_the_same_bins"] = float(np.average(others, weights=weight))
            out[f"{u}_{key}"] = row
            if row["not_finite"] or row["negative"]:
                bad.append(f"{u}_{key}")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({"rows": out, "not_finite_or_negative": bad}, indent=1) + "\n")
    return finish(record, [a.out], {"kind": "weights", "universes": len(unis), "not_finite_or_negative": bad}, t0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e, d, w = (sub.add_parser(n) for n in ("events", "detector", "weights"))
    for p, names in ((e, "root old-npz old-bkg cv-npz out out-bkg"), (d, "root cv-npz old-dir bank out"), (w, "cv-npz old-dir bank out")):
        for n in names.split():
            p.add_argument(f"--{n}", type=Path, required=True)
    e.add_argument("--part", action="store_true")
    w.add_argument("--universes", required=True)
    a = ap.parse_args(argv)
    try:
        return {"events": events, "detector": detector, "weights": weights}[a.cmd](a)
    except Refused as err:
        print(f"REFUSED: {err}")
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
