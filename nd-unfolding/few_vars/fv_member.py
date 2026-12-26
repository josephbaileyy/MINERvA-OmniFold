#!/usr/bin/env python3
"""One unfolding in a chosen set of variables, made by version 2's own programs, with its weight per event.

    fv_member.py run   --variables pt,pz --writer WRITER --record NEW.json --released FILE.w.npz --expect-released-sha256 H
                       [--weights-dir FOLDER] [--must-equal-released] -- <the writer's own arguments>
    fv_member.py equal A.json B.json [...]

``run`` starts the writer that made version 2's member of the same kind (``s5p_numerics``,
``s5p_universe``, or ``pvl_unfold`` for the other generators) with its own arguments. One thing is
put in: right before ``s5n_pseudo.build_data``, ``s5c_unfold.select_variables`` keeps only the chosen variables. A variation's weights and a replica's
shift of the coordinates are in place by then; the replica is drawn afterwards. With all five variables nothing changes.

The weight per event is the driver's histogram weight, push weight times truth weight, as float32, over the truth-passing rows of the input file: the same
rows in the same order as version 2's 5D weights. ``--released`` is version 2's central weight file. Its header says which event table those rows
belong to, and ``--must-equal-released`` asks for its weights bit for bit (the five-variable check).

``--weights-dir`` is a folder outside scratch. The file is written there under a temporary name, flushed, read back and compared bit for bit, and only
then gets its final name, which must be new. Without it the weights are compared by checksum only and not kept.

With pT and p-parallel alone there is also a fine histogram, stored beside the weights in the same way: the sum of push weight times truth weight, in
double precision, in 900 steps of 0.005 GeV/c in pT times the grid's p-parallel bins. Our pT edges and MINERvA's lie on its steps. Added up to our bins it
must equal the sums that the program itself unfolded. It and the grid with MINERvA's edges use the coordinates as they stand in the input file, without
a replica's shift, so they can be made again from the stored weights and version 2's event table.

It prints names, checksums, times and controls, and no cross section. Exit 0: every control passed. 1: a control failed or an input was refused.
``equal`` exits 0 only if all records have the same weights and the same cross section, bit for bit."""
import argparse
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
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ensemble"), str(HERE.parent / "pv-ladder")]
import ensemble_common as common  # noqa: E402

SCHEMA = "few-vars/1"
WRITERS = ("s5p_numerics", "s5p_universe", "pvl_unfold")
DTYPE = "float32"
FINE_PT = np.arange(901) * 5 / 1000          # whole steps, each divided once: exactly the doubles 0.07, 0.075, ..., and never a sum of 0.005
FINE_RTOL = 1e-12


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


def unfold_once(writer, variables, argv):
    """Runs the writer's main with the selection in place. Returns the file's variables and truth coordinates, what its one unfolding received and
    gave, the push weights and the unfolded sums per bin, before efficiency, flux and normalization."""
    driver, pseudo = importlib.import_module("s5c_unfold"), importlib.import_module("s5n_pseudo")
    main, onc = importlib.import_module(writer), driver.onc
    own = main if writer == "pvl_unfold" else driver           # pvl_unfold has an unfold of its own, and its own name for the extraction
    need(main.onc is onc if own is main else True, "pvl_unfold has another omnifold_nn_core")
    names = driver.file_variables(Path(one_option(argv, "--npz")))
    build, loop, unfold, load, extract = pseudo.build_data, onc.omnifold_loop, own.unfold, driver.load_inputs, own.extract_cross_section_nd
    built, loops, unfolds, stored, sums = [], [], [], [], []

    def keep_coords(*a, **k):
        value = load(*a, **k)
        stored.append(value["MCgen"])
        return value

    def keep_sums(unf, *a, **k):
        sums.append(np.array(unf))
        return extract(unf, *a, **k)

    def build_selected(inputs, bkg):
        # select_variables refuses unless the file's truth-passing rows give its own truth denominator in every 5D cell
        out = build(*driver.select_variables(inputs, bkg, variables, names))
        built.append(len(out["edges"]))
        return out

    def keep_push(*a, **k):
        value = loop(*a, **k)
        loops.append(np.asarray(value[1]))
        return value

    def keep_unfold(*a, **k):
        value = unfold(*a, **k)
        unfolds.append((a[0] if a else k["inputs"], np.asarray(value[0])))
        return value

    pseudo.build_data, onc.omnifold_loop, own.unfold = build_selected, keep_push, keep_unfold
    driver.load_inputs, own.extract_cross_section_nd = keep_coords, keep_sums
    try:
        with driver.completeness_forwarding():                 # a replica's efficiency comes from the undrawn weights (KNOWN_ISSUES 113)
            rc = main.main(argv)
    finally:
        pseudo.build_data, onc.omnifold_loop, own.unfold, driver.load_inputs, own.extract_cross_section_nd = build, loop, unfold, load, extract
    need(rc == 0, f"{writer} returned {rc}")
    counts = [len(x) for x in (built, loops, unfolds, stored, sums)]
    need(counts == [1] * 5, f"{counts} data sets, loops, unfoldings, input files and extractions, not one of each")
    need(built[0] == len(variables), f"the data have {built[0]} variables, not {len(variables)}")
    return names, stored[0][:, [names.index(v) for v in variables]], *unfolds[0], loops[0], sums[0]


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
    meta0, w0 = released_header(a.released, a.expect_released_sha256)
    names, stored, d, xs, push, own_sums = unfold_once(a.writer, variables, argv)
    product, product_sha, saved = product_of(argv)
    controls = {"product": {"pass": same_bits(np.ravel(xs, order="C"), saved["xsec_flat"])}}

    m = np.asarray(d["pass_truth"], bool)
    entry, coords, used = np.flatnonzero(m).astype(np.uint32), stored[m], d["MCgen"][m]
    exact = push * d["w_truth"][m]                             # s5c_unfold.unfold's histogram weight, the same expression
    w = common.make_column(entry, entry, exact, DTYPE)
    npz_sha = json.loads(str(saved["meta"]))["input_npz_sha256"]
    rows = {"n_rows": int(entry.size), "entry_sha256": common.entry_sha256(entry), "input_npz_sha256": npz_sha}
    controls["rows"] = {"pass": all(meta0[k] == v for k, v in rows.items())}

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
    if variables != names:
        side, ue, controls["side"] = side_grid(coords, w, fi, saved["xsec_flat"], edges)
        path = a.record.with_name(a.record.stem + ".side.npz")
        record["side"] = {"path": str(path), "sha256": common.write_npz_x(path, {
            "xsec": side, "edges_pt": ue[0], "edges_pz": ue[1], "meta": np.array(json.dumps({"schema": SCHEMA, "w_sha256": sha(w), "product_sha256": product_sha}))})}
    if variables == ("pt", "pz"):
        fine, controls["fine"] = fine_histogram(coords, exact, own_sums, edges)
        record["fine_sha256"] = sha(fine)
    if a.weights_dir is not None and all(c["pass"] for c in controls.values()):
        meta = common.column_meta(entry, entry, DTYPE, definition=meta0["definition"], input_npz_sha256=npz_sha, table_sha256=meta0["table_sha256"],
                                  variables=list(variables), product_sha256=product_sha, product_identity_sha256=common.product_identity_sha256(saved))
        record["weights"] = write_checked(a.weights_dir, f"{product.stem}.w.npz", {"w": w, "meta": np.array(json.dumps(meta, sort_keys=True))})
        if "fine_sha256" in record:
            record["fine"] = write_checked(a.weights_dir, f"{product.stem}.fine.npz", {"sum": fine, "edges_pt": FINE_PT, "edges_pz": edges[1], "meta": np.array(json.dumps(
                {"schema": SCHEMA, "w_sha256": sha(w), "product_sha256": product_sha, "content": "sum of push weight times truth weight, float64"}))})
    ok = all(c["pass"] for c in controls.values())
    record.update(controls=controls, verdict="PASS" if ok else "FAIL", seconds=round(time.monotonic() - t0, 1),
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, slurm_job=os.environ.get("SLURM_JOB_ID"),
                  code_sha256={p.name: common.sha256_file(p) for p in (Path(__file__).resolve(), Path(common.__file__).resolve())})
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
    ap.add_argument("--released", type=Path, required=True)
    ap.add_argument("--expect-released-sha256", required=True)
    ap.add_argument("--weights-dir", type=Path)
    ap.add_argument("--must-equal-released", action="store_true")
    return run(ap.parse_args(argv[1:cut]), argv[cut + 1:])


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Stop, common.Refused) as exc:
        print(f"STOP {exc}")
        sys.exit(1)
