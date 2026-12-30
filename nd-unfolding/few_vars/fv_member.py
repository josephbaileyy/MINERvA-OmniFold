#!/usr/bin/env python3
"""One unfolding in a chosen set of variables, made by version 2's own programs, with its weight per event.

    fv_member.py run   --variables pt,pz --writer WRITER --record NEW.json --released FILE.w.npz --expect-released-sha256 H
                       [--run NAME] [--weights-dir FOLDER] [--must-equal-released] [--expect-xsec-sha256 H] [--completeness-limit X]
                       -- <the writer's own arguments>
    fv_member.py equal A.json B.json [...]

``run`` starts the writer that made version 2's member of the same kind (``s5p_numerics``,
``s5p_universe``, or ``pvl_unfold`` for the other generators) with its own arguments. One thing is
put in: right before ``s5n_pseudo.build_data``, ``one_program/chosen_variables.select_variables`` keeps only the chosen variables. A variation's weights and a replica's
shift of the coordinates are in place by then; the replica is drawn afterwards. With all five variables nothing changes.
With fewer variables, from a file with all five, ``one_program/paired_replica.py`` draws the replica in place of ``s5n_pseudo.bootstrap_replica``: each data,
background and simulated event that version 2's replica of the same number uses gets the same Poisson number, and the events that only the smaller result
uses get a stream of their own. The record and the weight file say so under ``replica``, with the seeds, the numbers of events and the sha256 of all numbers.
A file with pT and p-parallel only can't tell those events apart: its replica is ``bootstrap_replica``'s and isn't paired, and ``replica`` says that.

The weight per event is the driver's histogram weight, push weight times truth weight, as float32, over the truth-passing rows of the input file: the same
rows in the same order as version 2's 5D weights. ``--released`` is version 2's central weight file. Its header says which event table those rows
belong to, and ``--must-equal-released`` asks for its weights bit for bit (the five-variable check).
``--rows N`` instead of ``--released``: an event file made again with pT and p-parallel only and with every simulated event (one_program/two_variable_inputs.py).
Version 2 has no weights with these rows. The file's sha256 fixes them, and N is their number in that program's record.

``--weights-dir`` is a folder outside scratch. The file is written there under a temporary name, flushed, read back and compared bit for bit, and only
then gets its final name, which must be new. Without it the weights are compared by checksum only and not kept.

``--vary data --shift none`` or ``--vary simulation,background --shift none`` (all five variables, a replica of ``s5p_numerics``): ``one_program/part_replica.py``
draws the replica, and only the named streams vary. ``--vary none --shift 103``: no replica, only the shift of all coordinates with that seed. The writer gets its
replica and its shift from ``--pairs`` as always; these two options say what it must have been. After the unfolding the input files are read again, and what the
unfolding received is compared with the central arrays, number by number: the weights of the named streams must differ, all others must be equal, and the coordinates
of the data, the simulation and the background must differ if a seed is named and be equal if not (control ``streams``). ``replica`` in the record names the streams
and the shift. Such a run keeps no weights, so ``--weights-dir`` is refused with it.

With pT and p-parallel alone there is also a fine histogram, stored beside the weights in the same way: the sum of push weight times truth weight, in
double precision, in 900 steps of 0.005 GeV/c in pT times the grid's p-parallel bins. Our pT edges and MINERvA's lie on its steps. Added up to our bins it
must equal the sums that the program itself unfolded. It and the grid with MINERvA's edges use the coordinates as they stand in the input file, without
a replica's shift, so they can be made again from the stored weights and version 2's event table.

With all five variables nothing is put in at all, and two files are stored beside the record:
  RECORD.union.npz  version 2's side file (ensemble-union/1): the cross section on the grid with our pT edges and MINERvA's, from the stored weights;
  RECORD.added.npz  the events without a true q3 or W, which have no place in a five-variable bin: the sum of push weight times truth weight, float64, in
                  17 pT x 16 p-parallel bins, with their number and the flux, nucleons and exposure that this run divided by. The same sums from the weights as
                    they are stored, and from the ones in --released: two runs with the same stored weights agree there exactly. It names what it belongs to:
                    ``run`` (from --run), ``product_sha256``, ``weights_sha256`` (the stored weight file; empty if none was stored), ``own_wt_sha256`` (the file of
                    truth weights that the run read; empty for a run without one) and ``flux_universe`` (its number in the product's header, or -1).
Beside the weights, PRODUCT.push.txt is the last iteration's second classifier as text, if the text read back gives every event's push weight bit for bit;
the record says so. If not, the run still counts and the text isn't stored.
``--expect-xsec-sha256`` asks for a known cross section bit for bit. ``--completeness-limit`` is the largest |c - 1| allowed, c being the factor that the
program itself divided a fine cell by: the sum of its truth weights over the truth denominator. In the pair of cells PAIR, where one event lies on the shared
p-parallel edge (COMPLETENESS-1222), the limit holds for both cells together. Without the option c is recorded only.

It prints names, checksums, times and controls, and no cross section. Exit 0: every control passed. 1: a control failed or an input was refused.
``equal`` exits 0 only if all records have the same weights and the same cross section, bit for bit."""
import argparse
import contextlib
import hashlib
import importlib
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ensemble"), str(HERE.parent / "pv-ladder"), str(HERE.parent / "one_program")]
import ensemble_common as common  # noqa: E402

SCHEMA = "few-vars/1"
WRITERS = ("s5p_numerics", "s5p_universe", "pvl_unfold")
DTYPE = "float32"
FINE_PT = np.arange(901) * 5 / 1000          # whole steps, each divided once: exactly the doubles 0.07, 0.075, ..., and never a sum of 0.005
FINE_RTOL = 1e-12
MUON = ("pt", "pz")
FIVE = ("pt", "pz", "eavail", "q3", "W")
UNDEFINED = -9999.0                           # a true q3 or W that does not exist
PAIR = ((1, 3, 2, 1, 1), (1, 4, 2, 1, 1))


class Stop(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Stop(why)


def sha(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def same_bits(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def one_option(argv, name):
    """The value of a writer option that must be given exactly once, as two words."""
    at = [i for i, x in enumerate(argv) if x == name]
    need(len(at) == 1 and at[0] + 1 < len(argv), f"the writer's arguments need {name} exactly once")
    return argv[at[0] + 1]


def received_streams(measured, simulated, central, vary, shift):
    """What the unfolding received against the central arrays: which weights and which coordinates differ, and whether these are the ones asked for."""
    pairs = lambda keys: {s: [(have[k], central[k]) for have, k in v] for s, v in keys.items()}  # noqa: E731
    weights = pairs({"data": [(measured, "obs_counts")], "simulation": [(simulated, "w_truth"), (simulated, "w_reco")], "background": [(measured, "tmpl_w")]})
    coords = pairs({"data": [(measured, "obs")], "simulation": [(simulated, "MCgen"), (simulated, "MCreco")], "background": [(measured, "tmpl")]})
    differ = {what: {s: [not np.array_equal(a, b) for a, b in v] for s, v in d.items()} for what, d in (("weights", weights), ("coordinates", coords))}
    ok = all(x == (s in vary) for s, v in differ["weights"].items() for x in v) and all(x == (shift is not None) for v in differ["coordinates"].values() for x in v)
    return {"differ_from_central": differ, "pass": bool(ok)}


def unfold_once(writer, variables, argv, vary=None, shift=None):
    """Runs the writer's main with the selection in place. Returns the file's variables and truth coordinates, what its one unfolding received and
    gave, the push weights, the unfolded sums and the correction factors per bin, before flux and normalization, and the last second classifier; what the
    replica drew, or None without one; and, for another generator in pT and p-parallel only, the counts of one_program/generator_ratio.py, else None. That rule gives the events without a true q3 or W
    the average ratio of the others in their bin. With all five variables it is never used. ``vary`` (a list, empty for a shift alone) and ``shift``: see above."""
    driver, pseudo = importlib.import_module("s5c_unfold"), importlib.import_module("s5n_pseudo")
    main, onc = importlib.import_module(writer), driver.onc
    own = main if writer == "pvl_unfold" else driver           # pvl_unfold has an unfold of its own, and its own name for the extraction
    need(main.onc is onc if own is main else True, "pvl_unfold has another omnifold_nn_core")
    rule = importlib.import_module("generator_ratio").filled(main.L, variables) if own is main and variables == MUON else contextlib.nullcontext([None])
    chosen = None if variables == FIVE else importlib.import_module("chosen_variables")
    names = FIVE if chosen is None else chosen.file_variables(Path(one_option(argv, "--npz")))
    paired = importlib.import_module("paired_replica") if chosen is not None and names == FIVE else None
    build, loop, unfold, load, extract = pseudo.build_data, onc.omnifold_loop, own.unfold, driver.load_inputs, own.extract_cross_section_nd
    part = importlib.import_module("part_replica") if vary is not None else None
    trace = importlib.import_module("s5e_trace")
    measured_side, measured = trace.measured_side, []
    bootstrap, used, drawn = pseudo.bootstrap_replica, [], []
    built, loops, unfolds, stored, sums, comps, models = [], [], [], [], [], [], []
    make = onc.make_estimators

    def keep_coords(*a, **k):
        value = load(*a, **k)
        stored.append(value["MCgen"])
        return value

    def keep_sums(unf, *a, **k):
        sums.append(np.array(unf))
        comps.append(np.array(a[0] if a else k["completeness"]))
        return extract(unf, *a, **k)

    def keep_models(*a, **k):                                  # s5c_unfold.estimator_config calls this one and sets its parameters on the same objects
        value = make(*a, **k)
        models.append(value[1])
        return value

    def build_selected(inputs, bkg):
        if paired is not None:
            used.append(paired.used_rows(inputs, bkg, [names.index(v) for v in variables]))
        # select_variables refuses unless the file's truth-passing rows give its own truth denominator in every 5D cell
        out = build(inputs, bkg) if chosen is None else build(*chosen.select_variables(inputs, bkg, variables, names))
        built.append(len(out["edges"]))
        return out

    def keep_measured(exp, *a, **k):
        measured.append(exp)
        return measured_side(exp, *a, **k)

    def draw(exp, b):
        if paired is not None:
            rep, facts = paired.replica(exp, b, used[-1])
        elif part is not None:
            need(vary, "--vary names no stream, and this run draws a replica")
            rep, facts = part.part_replica(exp, b, vary), {"replica": b}
        else:
            rep, facts = bootstrap(exp, b), {"replica": b}
        drawn.append({"paired_with_five_variables": variables == FIVE or paired is not None, **facts})
        return rep

    def keep_push(*a, **k):
        value = loop(*a, **k)
        loops.append(np.asarray(value[1]))
        return value

    def keep_unfold(*a, **k):
        value = unfold(*a, **k)
        unfolds.append((a[0] if a else k["inputs"], np.asarray(value[0])))
        return value

    pseudo.build_data, pseudo.bootstrap_replica, onc.omnifold_loop, own.unfold = build_selected, draw, keep_push, keep_unfold
    driver.load_inputs, own.extract_cross_section_nd, onc.make_estimators = keep_coords, keep_sums, keep_models
    if part is not None:
        trace.measured_side = keep_measured
    try:
        with driver.completeness_forwarding(), rule as facts:  # a replica's efficiency comes from the undrawn weights (KNOWN_ISSUES 113)
            rc = main.main(argv)
    finally:
        pseudo.build_data, onc.omnifold_loop, own.unfold, driver.load_inputs, own.extract_cross_section_nd = build, loop, unfold, load, extract
        onc.make_estimators, pseudo.bootstrap_replica, trace.measured_side = make, bootstrap, measured_side
    need(rc == 0, f"{writer} returned {rc}")
    counts = [len(x) for x in (built, loops, unfolds, stored, sums)]
    need(counts == [1] * 5, f"{counts} data sets, loops, unfoldings, input files and extractions, not one of each")
    need(len(models) == 1, f"{len(models)} sets of estimators, not one")
    need(len(drawn) <= 1, f"{len(drawn)} replicas in one run")
    streams = None
    if part is not None:
        need(drawn or not vary, f"--vary names {vary}, and this run drew no replica")
        need(len(measured) == 1, f"{len(measured)} measured sides, not one")
        with np.load(one_option(argv, "--bkg"), allow_pickle=True) as z:
            central = build(load(Path(one_option(argv, "--npz"))), {k: z[k] for k in ("bkg_reco", "bkg_w", "bkg_nd")})      # both files again, as in the central run
        streams = received_streams(measured[0], unfolds[0][0], central, vary, shift)
        drawn = [{"paired_with_five_variables": True, "replica": None, **(drawn[0] if drawn else {}), "varied": part.names(vary) if vary else [], "shift": "none" if shift is None else shift}]
    need(built[0] == len(variables), f"the data have {built[0]} variables, not {len(variables)}")
    return names, stored[0][:, [names.index(v) for v in variables]], *unfolds[0], loops[0], sums[0], comps[0], models[0], drawn[0] if drawn else None, facts[0], streams


def product_of(argv):
    """The one file the writer made, read back. --out is its folder, or for pvl_unfold the file itself, alone in its folder."""
    out = Path(one_option(argv, "--out"))
    files = sorted((out if out.is_dir() else out.parent).iterdir())
    need(len(files) == 1 and files[0].suffix == ".npz", f"the writer left {[f.name for f in files]}, not one product")
    digest, arrays = common.read_npz_hashed(files[0])
    return files[0], digest, arrays


def released_header(path, expected):
    digest, arrays = common.read_npz_hashed(path)
    need(digest == expected, f"the released weights have sha256 {digest}")
    need(set(arrays) == {"w", "meta"}, "the released weight file has other members")
    return json.loads(str(arrays["meta"])), arrays["w"]


def fine_index(coords, edges):
    return importlib.import_module("s5e_trace").flat_index(coords, edges)


def side_grid(coords, weights, fi, xsec_flat, edges):
    """The muon cross section on the grid of all our pT edges and MINERvA's together, 17 x 16 bins, from the STORED weights: each event carries its
    own fine bin's factor for efficiency, flux and normalization, as in version 2's 5D side files (ENSEMBLE-DECLARATION.md, section 3.3)."""
    need(len(edges) == 2 and np.array_equal(edges[0], np.asarray(common.OUR_PT)), "the fine grid isn't version 2's muon grid")
    ue = [np.asarray(common.UNION_PT, float), np.asarray(edges[1], float)]
    volume = common.volume(edges)
    phi = common.cell_factors(weights, fi, xsec_flat, volume.ravel(order="C"))
    ui = fine_index(coords, ue)
    rows = fi >= 0
    need(bool(np.all(ui[rows] >= 0)), "an event in a fine bin has no bin on the side grid")
    shape = tuple(len(e) - 1 for e in ue)
    integral = np.bincount(ui[rows], weights=np.asarray(weights, np.float64)[rows] * phi[fi[rows]], minlength=int(np.prod(shape))).reshape(shape)
    back = np.zeros(volume.shape)
    np.add.at(back, common.union_to_fine_pt(ue, edges), integral)
    fine = np.asarray(xsec_flat, float).reshape(volume.shape) * volume
    nz = fine != 0
    rel = float(np.max(np.abs(back[nz] / fine[nz] - 1))) if nz.any() else 0.0
    ok = rel <= common.UNION_RTOL and bool(np.all(back[~nz] == 0))
    return integral / common.volume(ue), ue, {"max_rel": rel, "limit": common.UNION_RTOL, "pass": bool(ok)}


def fine_histogram(coords, exact, own_sums, edges):
    """The fine histogram and its check against the program's own sums in our bins."""
    need(bool(np.all(np.isin(common.UNION_PT, FINE_PT))), "a pT edge isn't on the fine steps")
    shape = (FINE_PT.size - 1, len(edges[1]) - 1)
    i = fine_index(coords, [FINE_PT, np.asarray(edges[1], float)])
    fine = np.bincount(i[i >= 0], weights=exact[i >= 0], minlength=shape[0] * shape[1]).reshape(shape)
    ours = np.add.reduceat(fine, np.searchsorted(FINE_PT, edges[0][:-1]), axis=0)
    nz = own_sums != 0
    rel = float(np.max(np.abs(ours[nz] / own_sums[nz] - 1))) if nz.any() else 0.0
    return fine, {"max_rel": rel, "limit": FINE_RTOL, "pass": bool(ours.shape == own_sums.shape and rel <= FINE_RTOL and np.all(ours[~nz] == 0))}


def completeness(comp, denominator, limit):
    """The largest |c - 1| over the fine cells with a truth denominator, the pair of cells taken together, and whether that is within the limit."""
    has = denominator > 0
    off = np.where(has, np.abs(comp - 1), 0.0)
    pair = [p for p in PAIR if all(i < n for i, n in zip(p, comp.shape))]
    singles = [float(off[p]) for p in pair]
    if len(pair) == 2 and all(has[p] for p in pair):
        both = abs(sum(comp[p] * denominator[p] for p in pair) / sum(denominator[p] for p in pair) - 1)
        for p in pair:
            off[p] = both
    worst = np.unravel_index(int(np.argmax(off)), off.shape)
    return {"max_off_one": float(off[worst]), "cell": [int(i) for i in worst], "pair_single": singles, "cells_above_1e-3": int(np.count_nonzero(off > 1e-3)),
            "filled_without_denominator": int(np.count_nonzero(comp[~has])), "limit": limit, "pass": bool(limit is None or off[worst] <= limit)}


def union_side(coords, w, fi, saved, edges, d, meta0, npz_sha):
    """Version 2's five-variable side file and its checks (ensemble_data.union_controls), from the weights as they are stored."""
    H, ue = common.union_histogram(coords, np.asarray(w, np.float64), fi, saved["xsec_flat"], edges, fine_index)
    meta = {"schema": common.SCHEMA_UNION, "definition": meta0["definition"], "product_identity_sha256": common.product_identity_sha256(saved), "input_npz_sha256": npz_sha,
            "table_sha256": meta0["table_sha256"], "fine_edges_sha256": common.edges_sha256(edges), "union_edges_sha256": common.edges_sha256(ue),
            "code_sha256": {p.name: common.sha256_file(p) for p in (Path(__file__).resolve(), Path(common.__file__).resolve())},
            "normalization": common.normalization_of(d, npz_sha)}
    inside = fi >= 0
    count = np.histogramdd(coords, bins=edges)[0].ravel(order="C").astype(np.int64)
    ok = {"union": common.check_union(H, ue, saved["xsec_flat"], edges),
          "index": {"n_inside": int(inside.sum()), "pass": bool(np.array_equal(np.bincount(fi[inside], minlength=count.size), count))}}
    return {**{f"union_edges_{i}": e for i, e in enumerate(ue)}, "union_xsec": H, "meta": np.array(json.dumps(meta, sort_keys=True))}, ok


def added_events(coords, exact, stored, released, edges, d):
    """The events without a true q3 or W, per bin of pT and p-parallel, with what turns their sums into a cross section."""
    none = np.any(coords[:, 3:5] == np.float32(UNDEFINED), axis=1)
    grid = [np.asarray(common.UNION_PT, float), np.asarray(edges[1], float)]
    i, shape = fine_index(coords[:, :2], grid), (len(grid[0]) - 1, len(grid[1]) - 1)
    use, size = none & (i >= 0), shape[0] * shape[1]
    sums = [np.bincount(i[use], weights=np.asarray(x, np.float64)[use], minlength=size).reshape(shape) for x in (exact, stored, released)]
    return {"sum": sums[0], "sum_stored": sums[1], "sum_released": sums[2], "events": np.bincount(i[use], minlength=size).reshape(shape),
            "edges_pt": grid[0], "edges_pz": grid[1], "flux": np.asarray(d["flux"], float), "flux_edges_pt": edges[0], "n_nucleons": np.array(float(d["n_nucleons"])),
            "data_pot": np.array(float(d["data_pot"])), "without": np.array(int(none.sum()))}


def classifier_text(model, d, push):
    """The classifier as text, or None if the text doesn't give every push weight back. The same expression as omnifold_nn_core._reweight."""
    import lightgbm
    text = model.booster_.model_to_string()
    p = lightgbm.Booster(model_str=text).predict(d["MCgen"][np.asarray(d["pass_truth"], bool)], num_threads=model.get_params().get("n_jobs") or model.get_params().get("num_threads") or 0)
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return text if same_bits(np.nan_to_num(p / (1.0 - p)), np.asarray(push)) else None


def write_checked(folder, name, arrays):
    """Writes a file into ``folder`` and returns its final path, size and sha256. An existing file is never replaced."""
    final = folder / name
    part = folder / f"{name}.part-{os.environ.get('SLURM_JOB_ID', 'local')}-{os.getpid()}"
    need(folder.is_dir() and not folder.is_symlink(), f"no folder {folder}")
    need(not os.path.lexists(final), f"{final} exists")
    common.write_npz_x(part, arrays)
    fd = os.open(part, os.O_RDONLY)
    try:
        os.fsync(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)     # a hint: read it back from the disks, not from this node's memory
    finally:
        os.close(fd)
    digest, back = common.read_npz_hashed(part)
    need(set(back) == set(arrays) and all(same_bits(back[k], np.asarray(v)) for k, v in arrays.items()), f"{part} is not what was written; it stays")
    os.link(part, final)                                       # fails if the name exists by now
    part.unlink()
    st = final.stat()
    need(common.sha256_file(final) == digest, f"{final} changed after its check")
    return {"path": str(final), "bytes": st.st_size, "sha256": digest}


def run(a, argv):
    t0 = time.monotonic()
    variables = tuple(a.variables.split(","))
    need(not a.record.exists(), f"{a.record} exists")
    need((a.released is None) != (a.rows is None) and (a.rows is None or variables == MUON and not a.must_equal_released), "give --released, or --rows for a file in pT and p-parallel")
    need((a.vary is None) == (a.shift is None), "--vary and --shift go together")
    vary, shift = None if a.vary is None else [] if a.vary == "none" else a.vary.split(","), None if a.shift in (None, "none") else int(a.shift)
    need(vary is None or (variables == FIVE and a.writer == "s5p_numerics" and a.weights_dir is None), "--vary is for a replica in all five variables that keeps no weights")
    need(vary != [] or shift is not None, "without a varied stream and without a shift this is the central run")
    meta0, w0 = released_header(a.released, a.expect_released_sha256) if a.rows is None else ({"definition": "139", "table_sha256": None}, None)
    names, stored, d, xs, push, own_sums, comp, model, drawn, ratio_rule, streams = unfold_once(a.writer, variables, argv, vary, shift)
    product, product_sha, saved = product_of(argv)
    controls = {"product": {"pass": same_bits(np.ravel(xs, order="C"), saved["xsec_flat"])}}

    m = np.asarray(d["pass_truth"], bool)
    entry, coords, used = np.flatnonzero(m).astype(np.uint32), stored[m], d["MCgen"][m]
    exact = push * d["w_truth"][m]                             # s5c_unfold.unfold's histogram weight, the same expression
    w = common.make_column(entry, entry, exact, DTYPE)
    npz_sha = json.loads(str(saved["meta"]))["input_npz_sha256"]
    rows = {"n_rows": int(entry.size), "entry_sha256": common.entry_sha256(entry), "input_npz_sha256": npz_sha}
    controls["rows"] = {"pass": all(meta0[k] == v for k, v in rows.items())} if a.rows is None else {"n": len(stored), "pass": len(stored) == a.rows and names == MUON}

    edges = [np.asarray(e, float) for e in d["edges"]]
    fi, size = fine_index(coords, edges), int(np.prod([len(e) - 1 for e in edges]))
    controls["coordinates"] = {"pass": bool(np.array_equal(fi, fine_index(used, edges)))}       # a shift moves no event into another bin
    inside = fi >= 0
    sums = [np.bincount(fi[inside], weights=np.asarray(x, np.float64)[inside], minlength=size) for x in (exact, w)]
    nz = sums[0] != 0
    rel = float(np.max(np.abs(sums[1][nz] / sums[0][nz] - 1))) if nz.any() else 0.0
    controls["float32"] = {"max_rel": rel, "limit": common.F_RTOL[DTYPE], "pass": bool(rel <= common.F_RTOL[DTYPE] and np.all(sums[1][~nz] == 0))}
    if a.must_equal_released:
        controls["released"] = {"different": int(np.count_nonzero(w != w0)) if w.shape == w0.shape else -1, "pass": same_bits(w, w0)}

    record = {"schema": SCHEMA, "variables": variables, "file_variables": names, "writer": a.writer, "writer_argv": argv, **rows,
              "w_sha256": sha(w), "xsec_sha256": sha(saved["xsec_flat"]), "product": {"path": str(product), "sha256": product_sha}, "weights": None}
    if drawn is not None:
        record["replica"] = drawn
    if ratio_rule is not None:
        record["ratio_rule"] = ratio_rule
    if a.expect_xsec_sha256 is not None:
        controls["xsec"] = {"pass": record["xsec_sha256"] == a.expect_xsec_sha256}
    header = json.loads(str(saved["meta"]))
    if streams is not None:
        controls["streams"] = streams
        controls["seeds"] = {"bootstrap": header["bootstrap_seed"], "shift": header["jitter_seed"], "pass": header["jitter_seed"] == shift and (header["bootstrap_seed"] is None) == (not vary)}
    record["bank_weight_sha256"] = header.get("bank_weight_sha256")      # in any choice of variables: fv_batch.py compares it with the weights that it made
    if variables == FIVE:
        controls["completeness"] = completeness(comp, np.asarray(d["denom_nd"], float), a.completeness_limit)
        side, ok = union_side(coords, w, fi, saved, edges, d, meta0, npz_sha)
        controls.update(ok)
        path = a.record.with_name(f"{a.record.stem}.union.npz")
        record["union"] = {"path": str(path), "sha256": common.write_npz_x(path, side)}
        text = classifier_text(model, d, push)
        record["push_text"] = {"gives_every_push_weight": text is not None}
    if variables != names or variables == MUON:
        side, ue, controls["side"] = side_grid(coords, w, fi, saved["xsec_flat"], edges)
        path = a.record.with_name(a.record.stem + ".side.npz")
        record["side"] = {"path": str(path), "sha256": common.write_npz_x(path, {
            "xsec": side, "edges_pt": ue[0], "edges_pz": ue[1], "meta": np.array(json.dumps({"schema": SCHEMA, "w_sha256": sha(w), "product_sha256": product_sha}))})}
    if variables == MUON:
        fine, controls["fine"] = fine_histogram(coords, exact, own_sums, edges)
        record["fine_sha256"] = sha(fine)
    if a.weights_dir is not None and all(c["pass"] for c in controls.values()):
        meta = common.column_meta(entry, entry, DTYPE, definition=meta0["definition"], input_npz_sha256=npz_sha, table_sha256=meta0["table_sha256"],
                                  variables=list(variables), product_sha256=product_sha, product_identity_sha256=common.product_identity_sha256(saved), **({"replica": drawn} if drawn is not None else {}))
        record["weights"] = write_checked(a.weights_dir, f"{product.stem}.w.npz", {"w": w, "meta": np.array(json.dumps(meta, sort_keys=True))})
        if variables == FIVE and text is not None:
            path = a.weights_dir / f"{product.stem}.push.txt"
            with open(path, "x") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            record["push_text"].update(path=str(path), sha256=common.sha256_file(path))
        if "fine_sha256" in record:
            record["fine"] = write_checked(a.weights_dir, f"{product.stem}.fine.npz", {"sum": fine, "edges_pt": FINE_PT, "edges_pz": edges[1], "meta": np.array(json.dumps(
                {"schema": SCHEMA, "w_sha256": sha(w), "product_sha256": product_sha, "content": "sum of push weight times truth weight, float64"}))})
    if variables == FIVE:                                       # last, because it names the stored weight file
        band, _, number = header.get("universe", "").partition(":")
        path = a.record.with_name(f"{a.record.stem}.added.npz")
        record["added"] = {"path": str(path), "sha256": common.write_npz_x(path, {
            "run": np.array(a.run or ""), "product_sha256": np.array(product_sha), "weights_sha256": np.array((record["weights"] or {}).get("sha256", "")),
            "own_wt_sha256": np.array((record["bank_weight_sha256"] or {}).get("wt", "")), "flux_universe": np.array(int(number) if band == "Flux" else -1),
            **added_events(coords, exact, w, w0 if w0.shape == w.shape else np.zeros(w.shape), edges, d)})}
    ok = all(c["pass"] for c in controls.values())
    record.update(controls=controls, verdict="PASS" if ok else "FAIL", seconds=round(time.monotonic() - t0, 1),
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, slurm_job=os.environ.get("SLURM_JOB_ID"),
                  code_sha256={p.name: common.sha256_file(p) for p in (Path(__file__).resolve(), Path(common.__file__).resolve(), HERE.parent / "one_program/generator_ratio.py",
                                                                    HERE.parent / "one_program/chosen_variables.py", HERE.parent / "one_program/paired_replica.py",
                                                                    HERE.parent / "one_program/part_replica.py")})
    common.write_json_atomic(a.record, record)
    print(json.dumps({k: record[k] for k in ("verdict", "variables", "n_rows", "w_sha256", "xsec_sha256", "weights", "controls", "seconds", "peak_rss_kib")}))
    return 0 if ok else 1


def equal(paths):
    need(len(paths) >= 2, "equal needs two records or more")
    rec = [json.loads(Path(p).read_text()) for p in paths]
    bad = [f"{p}: {k}" for p, r in zip(paths, rec) for k in ("variables", "n_rows", "w_sha256", "xsec_sha256", "fine_sha256") if r.get(k) != rec[0].get(k)]
    bad += [f"{p}: {r['verdict']}" for p, r in zip(paths, rec) if r["verdict"] != "PASS"]
    print("EQUAL" if not bad else "DIFFERENT " + "; ".join(bad), *paths)
    return 0 if not bad else 1


def main(argv):
    if argv[:1] == ["equal"]:
        return equal(argv[1:])
    need(argv[:1] == ["run"] and "--" in argv, "usage: run <options> -- <the writer's arguments>, or equal A.json B.json")
    cut = argv.index("--")
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--variables", required=True)
    ap.add_argument("--writer", choices=WRITERS, required=True)
    ap.add_argument("--record", type=Path, required=True)
    ap.add_argument("--run")
    ap.add_argument("--released", type=Path)
    ap.add_argument("--expect-released-sha256")
    ap.add_argument("--rows", type=int)
    ap.add_argument("--weights-dir", type=Path)
    ap.add_argument("--vary")
    ap.add_argument("--shift")
    ap.add_argument("--must-equal-released", action="store_true")
    ap.add_argument("--expect-xsec-sha256")
    ap.add_argument("--completeness-limit", type=float)
    return run(ap.parse_args(argv[1:cut]), argv[cut + 1:])


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Stop, common.Refused) as exc:
        print(f"STOP {exc}")
        sys.exit(1)
