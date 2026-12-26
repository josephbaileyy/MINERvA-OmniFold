#!/usr/bin/env python3
"""CLOSURE-139, the grades: compare mean biases with version 2's covariance, by sections 4 and 7 of the declaration.

    read_grades.py prior-tilt --run-dir RUN --passed LIST [--rerun RUN2 LIST2 ...] --without F1 --with F2 --shifts F3 --out DIR
    read_grades.py generators --half-dir HALF --files LIST --without F1 --with F2 --shifts F3 --out DIR
    read_grades.py shapes --run-dir RUN --closure-dir DIR2 --files LIST --ratios LIST2 --without F1 --with F2 --shifts F3 --out DIR

Each read needs its line in ADDED-LINES.md. A refusal exits 2 with one line, writes nothing and prints no result.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def load(name, path, sha):
    """Import one pinned project file from the bytes that were checked."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"not at its pinned sha256: {path.name}")
    module = importlib.util.module_from_spec(importlib.util.spec_from_file_location(name, path))
    sys.modules[name] = module
    exec(compile(data, str(path), "exec"), module.__dict__)
    return module


try:
    rn = load("read_nominal", HERE / "read_nominal.py", "26f0937c0951e24c0e295ec6ad8dcfc8fc8580fc98e8f4e3c5d75b4c0d91c07c")
except (OSError, ValueError) as e:
    print(f"REFUSED: {e if isinstance(e, ValueError) else 'cannot be read: read_nominal.py'}", file=sys.stderr)
    sys.exit(2)
Refusal, CELLS = rn.Refusal, rn.CELLS

FD_SHA = "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2"
FD = rn.STATE + "measurement-paper/5d-community-20261024/fd/"
PINNED_135 = {  # with fd_f0_readout.json, which read_nominal.py pins: the only 135 MeV files
    "cpl_block.npz": (FD + "with-cpl/block/cpl_block.npz", "d9aa32fdb64357760348c9ccbc32fbea81d517f0f0786eedf17ab4946eaca59f"),
    "vf_block.npz": (FD + "with-vf/block/vf_block.npz", "cef8460a1dcc0db64f536af0099db1e1523ed2601d5c8ecc682afc0f9440c99b"),
    "cmodel_5d.json": ("nd-unfolding/pv-ladder/readouts/cmodel_5d.json",
                       "3cfdc6a5b8c6cea5f99b4678e27f6ca5f7973ee57a79b9d139798f0751cfcd60"),
}
SHAPES_135 = {  # the committed 135 MeV readout for each matrix, for the check of the read "shapes"
    "without": (FD + "with-cpl/readout/fd_f0b_readout.json",
                "5f542830561731b567f2b97d78e5e9677a9802a35ef9c21855828bf184e6f3d6"),
    "with": (FD + "with-vf/readout/vf-with-S/fd_f0b_readout.json",
             "432243e15469bc4e120ab2bddd0ab37ae687764b76832d5d9fa6a7f28eaf90bc"),
}
ADDED_LINES = (rn.ROOT / rn.PINNED["DECLARATION.md"][0]).with_name("ADDED-LINES.md")
WORDS = {"prior-tilt": "GRADE-PRIOR-TILT", "generators": "GRADE-GENERATORS", "shapes": "GRADE-SHAPES"}
VERTICES = ["genie_mec", "nuwro", "gibuu"]
TOTAL = "C_total_plus_C_resp_plus_C_PL5D"
KEYS = {"without": (TOTAL, "C_resp", "C_PL5D"), "with": ("C_e", "DeltaC_e", TOTAL + "_plus_DeltaC_e")}
Z_LIMIT, P_LIMIT = 2.0, 0.01
LEFT_OUT = {  # truth: the generator left out in the test and beside it, then the one printed with no trigger
    "nominal": (None,), "tilt": (None, "nuwro"),
    "mnvtune_v1": (None,), "genie_cv": (None, "genie_mec"),
    "genie_mec": ("genie_mec", None), "nuwro_cv": ("nuwro", None), "gibuu_cv": ("gibuu", None),
    "stage0c_gibuu": ("gibuu", None), "W1": ("nuwro", None), "W2": ("genie_mec", None), "W3": ("nuwro", None),
    "closure_nuwro": ("nuwro", None),
}
GENERATORS = {  # name: (first of 16 seeds, sha256 of the truth's ratio file)
    "mnvtune_v1": (2170000, "17b443bd47da7fd952a80e00b83cf084b6b280440fcd5203aa50e39241faf747"),
    "genie_cv": (2170100, "b4de0fe12c5dbf3c49a366f777ec0ff9635035a5919af6c6991efddbc9bf8cc7"),
    "genie_mec": (2170200, "2da75e88cf34bed93771404bb6e4e02c71ec107fd40d75875e4a76725c3e54a9"),
    "nuwro_cv": (2170300, "b9071fcb9fde46c55debd2aec0a568ab83cd741885a877719e601004268f354d"),
    "gibuu_cv": (2170400, "b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee"),
}
SHAPES = {  # name: (kind of truth, first of 20 seeds, name and sha256 of the ratio file). Of W1, W2 and W3: made on 25 December
    "stage0c_gibuu": ("eavail_shape", 818000, "eavail-ratio-gibuu-over-genie-def139.json",
                      "216ec78db1feecc704982f804af6991dd6e3e41202743f5616b3a3fbe647ce7c"),
    "W1": ("eavail_shape", 818100, "w1-nuwro-over-genie-eavail-def139.json",
           "ff55827429afbcd30f84e7c1c3f6c156098a83f166cdd49fdd2d922aca70b7db"),
    "W2": ("ratio_nd", 818200, "w2-genie-mec-over-cv-eavailW-def139.json",
           "3d210c75c157d19f67c021a3da52a95a80aaa8e8ecd21b6896687e26bd49794e"),
    "W3": ("ratio_nd", 818300, "w3-nuwro-over-genie-pt-pz-eavail-def139.json",
           "09ba8e3f131658ec5cbbacbd2f0aafdcdc6292688867aa75ac7159443fe6ebb2"),
}
CLOSURE = "closure_nuwro"  # one file without fluctuations: N = 0
CLOSURE_FILE = ("L-5D-PV_e_closure_nuwro.npz", "7a687298c847dbef67f0bd99a9f04614a720e8b6dba2d93e0075411e7dc59a26")
CLOSURE_RATIO = ("nuwro.json", "87c87d6919d7687aec1ccc52c24be5368000a0bacfc91347000105919debe6b0")
CODE_139 = {  # what s5e_candidate139.py adds to the record of s5e_candidate.py
    "s5e_candidate139.py": "ed48bd95723bd2908e9af40dc388f9e5a61e455d986e6cfe9110abd52990438b",
    "ratio_guard139.py": "e64d8b2abdf60411950e5e7f28c71350f465e154b828f67bcc80bca9bf6f76f4", "eavail_definition": "139"}


# ---- permission and pinned files

def read_pins(pins):
    out = {}
    for name, (path, sha) in pins.items():
        out[name] = rn.read_bytes(rn.ROOT / path, name)
        if rn.digest(out[name]) != sha:
            raise Refusal(f"not at its pinned sha256: {name}")
    return out


def permission(which):
    """The director's line for this read: (the line, the sha256s it names, the sha256 of the file)."""
    data = rn.read_bytes(ADDED_LINES, "ADDED-LINES.md")
    lines = [x for x in data.decode(errors="replace").split("\n") if x.startswith(WORDS[which])]
    if len(lines) != 1:
        raise Refusal(f"{'more than one line' if lines else 'no line'} for {WORDS[which]}: ADDED-LINES.md")
    names = ["without", "with", "shifts"] + {"prior-tilt": [], "generators": ["files"], "shapes": ["files", "ratios"]}[which]
    form = WORDS[which] + r" BOUND ([0-9]{4}-[0-9]{2}-[0-9]{2})" + "".join(f" {n} ([0-9a-f]{{64}})" for n in names)
    found = re.fullmatch(form, lines[0])
    try:
        date.fromisoformat(found[1])
    except (TypeError, ValueError):
        raise Refusal(f"form of the line for {WORDS[which]}: ADDED-LINES.md")
    return lines[0], dict(zip(names, found.groups()[1:])), rn.digest(data)


def read_bound(path, name, sha):
    data = rn.read_bytes(path, f"--{name} {path}")
    if rn.digest(data) != sha:
        raise Refusal(f"sha256 is not the one in ADDED-LINES.md: --{name} {path}")
    return data


# ---- the products

def prior_tilt_files(tasks, split_key_for):
    """{truth: {path: what its meta must say}}, from lines 5 to 16 of the job list."""
    out = {"nominal": {}, "tilt": {}}
    for i, line in enumerate(tasks.decode().splitlines()[4:16]):
        a = line.split("\t")
        truth, amplitude = rn.option(a, "--truth"), float(rn.option(a, "--amplitude"))
        first, last = map(int, rn.option(a, "--pseudo-seeds").split(":"))
        for s in range(first, last + 1):
            path = f"{rn.option(a, '--out').removeprefix('@PW@/')}/{truth}_a{amplitude:g}_s{s}.npz"
            out["nominal" if i < 8 else "tilt"][path] = dict(
                rn.META, truth=truth, amplitude=amplitude, pseudo_seed=s, split_key=split_key_for(s),
                input_npz_sha256=rn.option(a, "--expect-npz-sha256"), bkg_dump_sha256=rn.option(a, "--expect-bkg-sha256"))
    if [list(x) for x in out.values()] != [
            [f"out/closure/nominal/nominal_a0_s{s}.npz" for s in range(816000, 816040)],
            [f"out/closure/q3/q3_given_eavail_w_a0.3_s{s}.npz" for s in range(817000, 817020)]]:
        raise Refusal("does not name the 60 files: tasks-139.tsv")
    return out


def generator_files(tasks, split_key_for):
    a = tasks.decode().splitlines()[4].split("\t")
    fixed = {"schema": "s5p-null-experiment/1", "alternative": None, "nuisance_draw": None, "config": "R", "capacity": None,
             "iters": 5, "input_npz_sha256": rn.option(a, "--expect-npz-sha256"),
             "bkg_dump_sha256": rn.option(a, "--expect-bkg-sha256")}
    return {g: {f"run/pairs/{g}-half/pair_{g}_half_s{s}.npz": dict(fixed, pseudo_seed=s, split_key=split_key_for(s))
                for s in range(first, first + 16)} for g, (first, _) in GENERATORS.items()}


def shape_files(tasks, split_key_for):
    """{truth: {path: what its meta must say}}, and the same for the one closure file. The inputs are the tilt's."""
    a = tasks.decode().splitlines()[12].split("\t")
    inputs = {"input_npz_sha256": rn.option(a, "--expect-npz-sha256"), "bkg_dump_sha256": rn.option(a, "--expect-bkg-sha256")}
    out = {t: {f"out/shapes/{t}/{kind}_a1_s{s}.npz": dict(
        rn.META, **inputs, truth=kind, amplitude=1.0, eavail_ratio_sha256=ratio, pseudo_seed=s, split_key=split_key_for(s))
        for s in range(first, first + 20)} for t, (kind, first, _, ratio) in SHAPES.items()}
    return out, {CLOSURE_FILE[0]: dict(
        inputs, schema="pvl-unfold/1", rung="L-5D-PV", arm="e", closure=True, features=["pt", "pz", "eavail", "q3", "W"],
        ratio_sha256=CLOSURE_RATIO[1], estimator_seed=42, iters=5)}


def read_pair_product(folder, path, sha):
    """As read_nominal.read_product, but s5p_nullexp.py writes no "shape". If there is one, it must be right."""
    if (folder / path).is_symlink() or not (folder / path).is_file():
        raise Refusal(f"missing, or a symbolic link: {path}")
    data = rn.read_bytes(folder / path, path)
    if rn.digest(data) != sha:
        raise Refusal(f"sha256 is not the listed one: {path}")
    try:
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            shape = z["shape"].tolist() if "shape" in z.files else rn.SHAPE
            return z["xsec_flat"], z["xtrue_flat"], shape, json.loads(str(z["meta"]))
    except Exception as e:
        raise Refusal(f"arrays or meta cannot be read ({type(e).__name__}): {path}")


def exactly(got, want):
    """Equal in value and in type at every depth: in Python True == 1 == 1.0."""
    return json.dumps(got, sort_keys=True) == json.dumps(want, sort_keys=True)


def check_pair_meta(meta, record, ratio_sha, path):
    code = meta.get("code_sha256") if isinstance(meta, dict) else None
    rn.check_meta(meta, record, code, path)  # there is no code list for these files: compared with itself
    if not exactly(code.get("candidate_refine_override"), {"n_estimators": 400, "num_leaves": 31}):
        raise Refusal(f"meta candidate_refine_override: {path}")
    if not exactly(meta.get("development"), {"expectation": True, "mc_fraction": "half"}):
        raise Refusal(f"meta development: {path}")
    if not isinstance(meta.get("hypothesis"), dict) or meta["hypothesis"].get("sha256") != ratio_sha:
        raise Refusal(f"meta hypothesis sha256: {path}")
    if meta.get("estimator_params") is None:
        raise Refusal(f"meta estimator_params is missing: {path}")
    return {"code_sha256": code, "estimator_params": meta["estimator_params"]}


def pair_cell_values(half, want, listed, U):
    """({generator: (unfolded, true)}, the one code_sha256), after all checks on all files."""
    out, first = {}, None
    for g, records in want.items():
        rows = []
        for path, record in records.items():
            xsec, xtrue, shape, meta = read_pair_product(half, path, listed[path])
            rn.check_arrays((xsec, xtrue), shape, path)
            same = check_pair_meta(meta, record, GENERATORS[g][1], path)
            first = first or same
            for key in same:
                if same[key] != first[key]:
                    raise Refusal(f"meta {key} differs from the first file's: {path}")
            u, t = U @ xsec.astype(float), U @ xtrue.astype(float)
            if not (np.isfinite(u).all() and np.isfinite(t).all()):
                raise Refusal(f"a cell value is not finite: {path}")
            if not (t > 0).all():
                raise Refusal(f"a true cell value is not positive: {path}")
            rows.append((u, t))
        out[g] = tuple(np.array(x) for x in zip(*rows))
    return out, first["code_sha256"]


def prior_tilt_values(a, data, split_key_for, U):
    folders, paths = [a.run_dir] + [Path(f) for f, _ in a.rerun], [a.passed] + [Path(p) for _, p in a.rerun]
    if len({f.resolve() for f in folders}) != len(folders):
        raise Refusal("the same folder is given twice: --run-dir, --rerun")
    rn.read_pinned(folders[0], folders[1:])  # for the copies that the job kept
    want = prior_tilt_files(data["tasks-139.tsv"], split_key_for)
    both = want["nominal"] | want["tilt"]
    listed, lists_of, lists = rn.read_lists(paths)
    source = rn.find_sources(both, folders, lists_of)
    code = {Path(f).name: h for h, f in (x.split("  ", 1) for x in data["code.sha256"].decode().splitlines())}
    unfolded, true = rn.cell_values({p: folders[i] for p, i in source.items()}, both, listed, code, U)
    n, first = len(want["nominal"]), next(iter(both))
    used = rn.read_product(folders[source[first]], first, listed[first])[3]["code_sha256"]  # the same in all files
    more = {"lists": lists, "products": {p: listed[p] for p in both},
            "repeated_seeds": [{"seed": both[p]["pseudo_seed"], "list": str(paths[i])} for p, i in source.items() if i]}
    return {"nominal": (unfolded[:n], true[:n]), "tilt": (unfolded[n:], true[n:])}, used, more


def read_whole_list(path, name, data, want):
    """({path: sha256}, the list with its sha256), if it has exactly the wanted lines."""
    listed, _, lists = rn.read_lists([path])
    if lists[0]["sha256"] != rn.digest(data):
        raise Refusal(f"changed while it was read: --{name} {path}")
    if set(listed) != set(want) or len(data.splitlines()) != len(want):
        raise Refusal(f"does not list exactly the {len(want)} files: --{name} {path}")
    return listed, lists


def shape_values(a, data, split_key_for, U, list_data, ratio_data, fd):
    want, closure = shape_files(data["tasks-139.tsv"], split_key_for)
    ratios = {name: sha for _, _, name, sha in SHAPES.values()} | {CLOSURE_RATIO[0]: CLOSURE_RATIO[1]}
    listed_ratios, ratio_lists = read_whole_list(a.ratios, "ratios", ratio_data, ratios)
    for name, sha in ratios.items():
        if listed_ratios[name] != sha:
            raise Refusal(f"not the ratio file that this read expects: {name}, --ratios {a.ratios}")
    both = {p: record for records in want.values() for p, record in records.items()}
    listed, lists = read_whole_list(a.files, "files", list_data, [*both, *closure])
    if listed[CLOSURE_FILE[0]] != CLOSURE_FILE[1]:
        raise Refusal(f"not the file of FIVE-SHAPES.md: {CLOSURE_FILE[0]}, --files {a.files}")
    code = {Path(f).name: h for h, f in (x.split("  ", 1) for x in data["code.sha256"].decode().splitlines())}
    unfolded, true = rn.cell_values({p: a.run_dir for p in both}, both, listed, code | CODE_139, U)
    first = next(iter(both))
    used = rn.read_product(a.run_dir, first, listed[first])[3]["code_sha256"]  # the same in all files
    for key, value in dict(CODE_139, candidate_refine_override={"n_estimators": 400, "num_leaves": 31}).items():
        if not exactly(used.get(key), value):
            raise Refusal(f"meta code_sha256, {key}: {first}")
    (path, record), = closure.items()
    meta = rn.read_product(a.closure_dir, path, listed[path])[3]
    own = meta.get("code_sha256") if isinstance(meta, dict) else None  # an older program: compared with itself
    one = rn.cell_values({path: a.closure_dir}, closure, listed, own, U)
    old_inputs = {"input_npz_sha256": fd.INPUT_NPZ_SHA256, "bkg_dump_sha256": fd.BKG_SHA256}  # the real ones were compared above
    if fd.estimator_problems(meta | old_inputs, refined=False):  # the check of its counterpart at 135 MeV
        raise Refusal(f"meta, the estimator's settings: {path}")
    values = {t: (unfolded[20 * i:20 * i + 20], true[20 * i:20 * i + 20]) for i, t in enumerate(want)}
    return values | {CLOSURE: one}, used, {
        "lists": lists + ratio_lists, "products": {p: listed[p] for p in [*both, path]}, "repeated_seeds": []}


def generator_values(a, data, split_key_for, U, list_data):
    want = generator_files(data["tasks-139.tsv"], split_key_for)
    every = [p for records in want.values() for p in records]
    listed, lists = read_whole_list(a.files, "files", list_data, every)
    values, used = pair_cell_values(a.half_dir, want, listed, U)
    return values, used, {"lists": lists, "products": {p: listed[p] for p in every}, "repeated_seeds": []}


# ---- the covariance

def read_matrices(data, keys, name):
    try:
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            f, *matrices = [z[k] for k in ("f", *keys)]
    except Exception as e:
        raise Refusal(f"covariance, a key is missing or cannot be read ({type(e).__name__}): {name}")
    if [x.shape for x in (f, *matrices)] != [(16,)] + [(16, 16)] * len(keys) or any(x.dtype.kind != "f" for x in (f, *matrices)):
        raise Refusal(f"covariance, shape or type of an array: {name}")
    if not (np.isfinite(f).all() and (f > 0).all()):
        raise Refusal(f"covariance check 1, f is not finite and positive: {name}")
    matrices = {k: m / np.outer(f, f) for k, m in zip(keys, matrices)}
    for k, m in matrices.items():
        if not (np.isfinite(m).all() and np.abs(m - m.T).max() <= 1e-12 * m.diagonal().max()):
            raise Refusal(f"covariance check 2, {k} is not finite and symmetric: {name}")
    return f, matrices


def read_shifts(data, name):
    try:
        d = json.loads(data)
        S, good = np.array(d["S"], float), d["vertices"] == VERTICES
    except (KeyError, TypeError, ValueError):
        good = False
    if not (good and S.shape == (3, 16) and np.isfinite(S).all()):
        raise Refusal(f"covariance, form of the shifts: {name}")
    return S


def covariance(files):
    """{"without": matrix, "with": matrix, "S": shifts} from {"without", "with", "shifts": (name, bytes)}."""
    (f1, A), (f2, B) = (read_matrices(files[k][1], KEYS[k], files[k][0]) for k in ("without", "with"))
    S = read_shifts(files["shifts"][1], files["shifts"][0])
    if not np.array_equal(f1, f2):
        raise Refusal(f"covariance check 1, f is not the same in both files: {files['with'][0]}")
    without, with_, delta = A[TOTAL], B[TOTAL + "_plus_DeltaC_e"], B["DeltaC_e"]
    if not np.abs(with_ - without - delta).max() <= 1e-12 * with_.diagonal().max():
        raise Refusal(f"covariance check 3, the difference is not DeltaC_e: {files['with'][0]}")
    model = S.T @ S
    rest = without - A["C_resp"] - A["C_PL5D"] - B["C_e"]
    if not np.abs(rest - model).max() <= 1e-10 * model.diagonal().max():
        raise Refusal(f"covariance check 4, the shifts are of another covariance: {files['shifts'][0]}")
    values = np.linalg.eigvalsh((delta + delta.T) / 2)
    if not values.min() >= -1e-12 * values.max():  # rounding can make a zero eigenvalue slightly negative
        raise Refusal(f"covariance check 5, DeltaC_e has a negative eigenvalue: {files['with'][0]}")
    return {"without": without, "with": with_, "S": S}


# ---- the grade

def decide(z, p):
    """("exceeds" or "within", the cells with |z| > 2, whether the probability is < 0.01), on unrounded numbers."""
    if len(z) != 16 or not all(math.isfinite(x) for x in (*z, p)):
        raise Refusal("z and the probability are not seventeen finite numbers: decide")
    cells = [name for name, x in zip(CELLS, z) if abs(x) > Z_LIMIT]
    return ("exceeds" if cells or p < P_LIMIT else "within"), cells, bool(p < P_LIMIT)


def grade_one(fd, b, N, cov, matrix, left, trigger, truth):
    C = cov[matrix]
    if left is not None:
        s = cov["S"][VERTICES.index(left)]
        C = C - np.outer(s, s)
    try:
        g = fd.grade(b, N, C)
    except np.linalg.LinAlgError:
        raise Refusal(f"the matrix has no Cholesky factor: {truth}, {matrix}")
    p = fd.chi2_sf_even(g["chi2"], 16)  # grade() sets a very small probability to 0
    word, cells, small = decide(g["z"], p)
    out = {"matrix": matrix, "left_out": left, "z": g["z"], "chi2": g["chi2"], "ndf": 16, "probability": p,
           "cells_abs_z_above_2": cells, "probability_below_0.01": small,
           "kind": {"without": "test", "with": "beside"}[matrix] if trigger else "no trigger"}
    return dict(out, verdict=word) if trigger else out


def compare(without, with_, truth):
    """The term only widens the covariance, so no number may be larger with it."""
    pairs = [(without["chi2"], with_["chi2"])] + [(abs(x), abs(y)) for x, y in zip(without["z"], with_["z"])]
    if any(y > x * (1 + 1e-9) for x, y in pairs):
        raise Refusal(f"fault, goes to the director: larger with the added term than without it: {truth}")


def grade_truth(fd, b, N, cov, lefts, truth):
    out = []
    for i, left in enumerate(lefts):
        pair = [grade_one(fd, b, N, cov, m, left, i == 0, truth) for m in ("without", "with")]
        compare(*pair, truth)
        out += pair
    return out


def grade_closure(fd, r, cov):
    """One file without fluctuations: no spread, so N = 0 and there is no standard error."""
    if r.shape != (1, 16) or not np.isfinite(r).all():
        raise Refusal(f"not one row of sixteen finite numbers: {CLOSURE}")
    return {"name": CLOSURE, "B": 1, "cells": [
        {"name": name, "mean": float(x), "standard_error": None, "t": None} for name, x in zip(CELLS, r[0])],
        "grades": grade_truth(fd, r[0], np.zeros((16, 16)), cov, LEFT_OUT[CLOSURE], CLOSURE)}


def grade_products(fd, values, cov):
    out = []
    for truth, (unfolded, true) in values.items():
        r = unfolded / true - 1.0
        if truth == CLOSURE:
            out.append(grade_closure(fd, r, cov))
            continue
        b, N, _ = fd.unweighted(r)
        error = np.sqrt(N.diagonal())
        if not (np.isfinite(b).all() and np.isfinite(N).all()):
            raise Refusal(f"the numbers are too large to compute with: {truth}")
        for c, name in enumerate(CELLS):  # rounding in the mean can give equal numbers a tiny spread
            if error[c] == 0 or r[:, c].min() == r[:, c].max():
                raise Refusal(f"zero spread over the files: {truth}, cell {name}")
        out.append({"name": truth, "B": len(r), "cells": [
            {"name": CELLS[c], "mean": float(b[c]), "standard_error": float(error[c]), "t": float(b[c] / error[c])}
            for c in range(16)], "grades": grade_truth(fd, b, N, cov, LEFT_OUT[truth], truth)})
    return out


def check_135(fd, readout, files):
    """Grade three committed 135 MeV truths against the committed 135 MeV matrices, with the same functions."""
    cov = covariance({k: (n, files[n]) for k, n in zip(("without", "with", "shifts"), PINNED_135)})
    values = {}
    for truth, left in (("q3", None), ("nominal", None), ("A7_gibuu", "gibuu")):
        try:
            d = json.loads(readout)
            entry, = [x for x in d["truths"] if x["name"] == truth]
            b, sigma = (np.array(entry[k], float) for k in ("bias", "noise_sigma"))
            good = d["cells"] == CELLS and b.shape == sigma.shape == (16,) and np.isfinite(b).all() and (sigma > 0).all()
        except (KeyError, TypeError, ValueError):
            good = False
        if not good:
            raise Refusal(f"135 MeV check, form of the entry {truth}: fd_f0_readout.json")
        for g in grade_truth(fd, b, np.diag(sigma ** 2), cov, (left,), truth):
            values[f"{truth}, {g['matrix']}"] = {
                "left_out": left, "largest_abs_z": max(map(abs, g["z"])), "probability": g["probability"],
                "cells_abs_z_above_2": g["cells_abs_z_above_2"], "verdict": g["verdict"]}

    def z(name, digits):
        return f"{values[name]['largest_abs_z']:.{digits}f}"
    p = {name: v["probability"] for name, v in values.items()}
    good = {"q3": z("q3, without", 3) == "1.553" and p["q3, without"] < P_LIMIT < p["q3, with"] and z("q3, with", 3) == "1.484",
            "nominal": all(z(f"nominal, {m}", 2) == "0.01" and values[f"nominal, {m}"]["verdict"] == "within" for m in KEYS),
            "A7_gibuu": all(values[f"A7_gibuu, {m}"]["cells_abs_z_above_2"] == ["R02", "R06"] and p[f"A7_gibuu, {m}"] < P_LIMIT
                            for m in KEYS)}
    for truth, ok in good.items():
        if not ok:
            raise Refusal(f"135 MeV check, the values of {truth}: fd_f0_readout.json")
    return values


def check_135_shapes(fd, readout, files, committed):
    """The five truths of the read "shapes" at 135 MeV: verdict and largest |z| as in the committed readout for each matrix."""
    cov = covariance({k: (n, files[n]) for k, n in zip(("without", "with", "shifts"), PINNED_135)})
    values = {}
    for truth in (*SHAPES, CLOSURE):
        left = LEFT_OUT[truth][0]
        try:
            d = json.loads(readout)
            entry, = [x for x in d["truths"] if x["name"] == truth]
            b, sigma = (np.array(entry[k], float) for k in ("bias", "noise_sigma"))
            old = {}
            for m, data in committed.items():
                o = json.loads(data)
                old[m], = [x for x in o["truths"] if x["name"] == truth]
                name = f"C_total minus {left} + C_resp + C_PL5D" + (" + DeltaC_e" if m == "with" else "")
                z = old[m]["grade"]["z"]
                same = old[m]["grade_matrix"] == name and len(z) == 16 and o["cells"] == CELLS and old[m]["listed"] is False
                old[m] = max(map(abs, z)) if same else math.nan
            good = d["cells"] == CELLS and entry["own_vertex"] == left and b.shape == sigma.shape == (16,) and np.isfinite(b).all()
            good = good and (not sigma.any() if truth == CLOSURE else (sigma > 0).all()) and all(map(math.isfinite, old.values()))
        except (KeyError, TypeError, ValueError):
            good = False
        if not good:
            raise Refusal(f"135 MeV check, form of the entry {truth}: fd_f0_readout.json or fd_f0b_readout.json")
        for g in grade_truth(fd, b, np.diag(sigma ** 2), cov, (left,), truth):
            top = max(map(abs, g["z"]))
            if g["verdict"] != "within" or f"{top:.3f}" != f"{old[g['matrix']]:.3f}":
                raise Refusal(f"135 MeV check, the values of {truth}, {g['matrix']}: fd_f0b_readout.json")
            values[f"{truth}, {g['matrix']}"] = {
                "left_out": left, "largest_abs_z": top, "probability": g["probability"],
                "cells_abs_z_above_2": g["cells_abs_z_above_2"], "verdict": g["verdict"]}
    return values


# ---- what is written

def z_text(z):
    digits = 2
    while (abs(float(f"{z:.{digits}f}")) > Z_LIMIT) != (abs(z) > Z_LIMIT):
        digits += 1
    return f"{z:.{digits}f}"


def p_text(p):
    digits = 2
    while (float(f"{p:#.{digits}g}") < P_LIMIT) != (p < P_LIMIT):
        digits += 1
    return f"{p:#.{digits}g}"


def as_text(res):
    lines = [f"CLOSURE-139, grades, read {res['read']}, 139.57 MeV",
             'The test is the matrix "without" (without the added fluctuation term). "with" stands beside it.',
             "Limits: |z| > 2 in a cell, or probability < 0.01 (16 degrees of freedom)."]
    for truth in res["truths"]:
        lines += ["", f"{truth['name']}, B = {truth['B']}", "", "cell   mean (%)  std. error (%)       t" + "".join(
            f"   z({i})" for i in range(1, len(truth["grades"]) + 1))]
        for c, cell in enumerate(truth["cells"]):
            error = [f"{'-':>14}", f"{'-':>6}"]
            if cell["t"] is not None:
                error = [f"{100 * cell['standard_error']:14.4f}", f"{cell['t']:6.2f}"]
            lines.append(f"{cell['name']}  {100 * cell['mean']:9.4f}  {error[0]}  {error[1]}"
                         + "".join(f"  {z_text(g['z'][c]):>5}" for g in truth["grades"]))
        for i, g in enumerate(truth["grades"], 1):
            lines.append(f"({i}) {g['matrix']}, left out: {g['left_out'] or 'nothing'}, {g['kind']}: chi2 = {g['chi2']:.2f}, "
                         f"probability = {p_text(g['probability'])}, cells with |z| > 2: "
                         f"{' '.join(g['cells_abs_z_above_2']) or 'none'}" + (f": {g['verdict']}" if "verdict" in g else ""))
    lines += [""] + [f"{m}: {n['graded']} truths graded, {n['exceed']} exceed" for m, n in res["counts"].items()]
    lines += ["", "135 MeV check:"] + [
        f"{name}, left out: {v['left_out'] or 'nothing'}: largest |z| {v['largest_abs_z']:.3f}, probability "
        f"{p_text(v['probability'])}, cells with |z| > 2: {' '.join(v['cells_abs_z_above_2']) or 'none'}"
        for name, v in res["check_135"].items()]
    inputs = res["inputs_sha256"]
    lines += ["", "repeated seeds: " + (", ".join(f"{x['seed']} (from {x['list']})" for x in res["repeated_seeds"]) or "none"),
              f"permission: {res['permission']['line']}", f"sha256 of ADDED-LINES.md: {res['permission']['sha256']}",
              f"sha256 of the declaration: {res['declaration_sha256']}", "sha256 of the inputs:"]
    lines += [f"{sha}  {name}" for part in ("files", "products") for name, sha in inputs[part].items()]
    lines += [f"{x['sha256']}  {x['path']}" for part in ("covariance", "lists") for x in inputs[part]]
    lines += ["code_sha256 of the products:"] + [f"{v if isinstance(v, str) else json.dumps(v)}  {k}"
                                                 for k, v in res["products_code_sha256"].items()]
    lines += ["sha256 of the code:"] + [f"{sha}  {name}" for name, sha in res["code_sha256"].items()]
    return "\n".join(lines) + "\n"


def read_grades(a):
    if os.path.lexists(a.out):
        raise Refusal(f"exists: --out {a.out}")
    line, bound, added_sha = permission(a.read)
    data = read_pins(rn.PINNED)
    if a.read != "prior-tilt":
        list_data = read_bound(a.files, "files", bound["files"])
    if a.read == "shapes":
        ratio_data = read_bound(a.ratios, "ratios", bound["ratios"])
    modules = rn.load_modules()
    try:
        fd = load("fd_f0_regrade", rn.ND / "fd_f0_regrade.py", FD_SHA)
    except (OSError, ValueError):
        raise Refusal("missing, or not at its pinned sha256: fd_f0_regrade.py")
    s1_assemble, split_key_for = modules["s1_assemble"], modules["s5c_pseudo"].split_key_for
    try:
        U = s1_assemble.functional_matrix(s1_assemble.fine_map(rn.ROOT / rn.PINNED["h2_definition.json"][0]))
    except SystemExit:
        raise Refusal("s1_assemble refuses the cells: h2_definition.json")
    old = check_135(fd, data["fd_f0_readout.json"], pinned_135 := read_pins(PINNED_135))
    if a.read == "shapes":
        old |= check_135_shapes(fd, data["fd_f0_readout.json"], pinned_135, read_pins(SHAPES_135))
    for name in ("without", "with"):
        if bound[name] in [sha for _, sha in PINNED_135.values()]:
            raise Refusal(f"a 135 MeV matrix may not grade a 139.57 MeV result: --{name}")
    paths = {"without": a.without, "with": a.with_, "shifts": a.shifts}
    pins = rn.PINNED | PINNED_135 | ({Path(p).parent.name + "/" + Path(p).name: (p, sha) for p, sha in SHAPES_135.values()}
                                     if a.read == "shapes" else {})
    files = {k: (f"--{k} {p}", read_bound(p, k, bound[k])) for k, p in paths.items()}
    cov = covariance(files)
    if a.read == "generators":
        values, used, more = generator_values(a, data, split_key_for, U, list_data)
    elif a.read == "shapes":
        values, used, more = shape_values(a, data, split_key_for, U, list_data, ratio_data, fd)
    else:
        values, used, more = prior_tilt_values(a, data, split_key_for, U)
    truths = grade_products(fd, values, cov)
    words = {m: [g["verdict"] for x in truths for g in x["grades"] if g["matrix"] == m and "verdict" in g] for m in KEYS}
    res = {"schema": "closure139-grades/1", "read": a.read, "declaration_sha256": rn.PINNED["DECLARATION.md"][1],
           "permission": {"line": line, "sha256": added_sha}, "truths": truths,
           "counts": {m: {"graded": len(w), "exceed": w.count("exceeds")} for m, w in words.items()},
           "check_135": old, "repeated_seeds": more["repeated_seeds"], "products_code_sha256": used,
           "inputs_sha256": {
               "files": {k: sha for k, (_, sha) in pins.items() if k != "DECLARATION.md"},
               "covariance": [{"name": k, "path": str(p), "sha256": bound[k]} for k, p in paths.items()],
               "lists": more["lists"], "products": more["products"]},
           "code_sha256": rn.code_used()}
    text = as_text(res)
    rn.write(a.out, {"result.json": json.dumps(res, indent=1, allow_nan=False) + "\n", "result.txt": text})
    return text


class Once(argparse.Action):
    def __call__(self, parser, namespace, value, option=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"give it exactly once: {option}")
        setattr(namespace, self.dest, value)


def arguments(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    reads = ap.add_subparsers(dest="read", required=True)
    for read, own in (("prior-tilt", ("--run-dir", "--passed")), ("generators", ("--half-dir", "--files")),
                      ("shapes", ("--run-dir", "--closure-dir", "--files", "--ratios"))):
        p = reads.add_parser(read, allow_abbrev=False)
        for name in (*own, "--without", "--shifts", "--out"):
            p.add_argument(name, type=Path, action=Once, required=True)
        p.add_argument("--with", dest="with_", type=Path, action=Once, required=True)
        if read == "prior-tilt":
            p.add_argument("--rerun", nargs=2, metavar=("RUN2", "LIST2"), action="append", default=[])
    return ap.parse_args(argv)


def main(argv=None):
    a = arguments(argv)
    try:
        with np.errstate(all="ignore"):  # what is not finite is refused, not printed as a warning
            text = read_grades(a)
    except Refusal as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # never a traceback: its text could hold a number of the result
        print(f"REFUSED: unexpected {type(e).__name__}: read_grades.py", file=sys.stderr)
        return 2
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
