#!/usr/bin/env python3
"""CLOSURE-139, the 3.6 test: read the 40 nominal pseudo-experiments once and apply section 3 of the declaration.

    read_nominal.py --run-dir RUN --passed LIST [--rerun RUN2 LIST2 ...] --out DIR

A seed that crashed and left no file is repeated in a folder of its own, with its own list, given with --rerun.
A refusal exits 2 with one line, writes nothing and prints no result. This program opens no covariance.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
ROOT = ND.parent
if str(ND) not in sys.path:
    sys.path.insert(0, str(ND))

STATE = "docs/orchestration/state/"
SMALL139 = STATE + "measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222/"
PINNED = {  # name: (path in the repository, sha256)
    "DECLARATION.md": (STATE + "v2-20261130/closure139-20261222/DECLARATION.md",
                       "534643a6ecf5b1cfacd25fcf76712473ce7ea18cb01b0ef17f06174b0717ea04"),
    "tasks-139.tsv": (SMALL139 + "tasks-139.tsv", "853f0a1f32964063f6f316923b7d40da86fb60ba434d79e8b4806910807f168e"),
    "code.sha256": (SMALL139 + "code.sha256", "cac9a8e9a5c9a3e9614b329cfaa7d0817a509db21a168a31043ec571e46689f7"),
    "h2_definition.json": ("nd-unfolding/pv-ladder/readouts/h2_definition.json",
                           "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
    "fd_f0_readout.json": (STATE + "measurement-paper/5d-community-20261024/fd/readout/fd_f0_readout.json",
                           "6e7d718bd393dd0600e974d0ce9b5c389486890cb7112550b22289008d6d312b"),
}
MODULES = {  # in the order of loading: s1_assemble imports the first
    "s5p_stage1_inspect": "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71",
    "s1_assemble": "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7",
    "s5c_pseudo": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
}
LIMIT = 3.6
N = 40
SEEDS = range(816000, 816040)
CELLS = [f"R{c:02d}" for c in range(16)]
SHAPE = [14, 16, 7, 7, 6]
META = {"schema": "s5n-unfold/1", "bkg_mode": "negweight-refined", "config": "deterministic", "estimator_seed": 42,
        "threads": 32, "iters": 5, "truth": "nominal", "amplitude": 0.0, "no_background": False,
        "prior_matches_truth": False, "permute_seed": None, "eavail_ratio_sha256": None}


class Refusal(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path, name):
    try:
        return Path(path).read_bytes()
    except OSError as e:
        raise Refusal(f"cannot be read ({type(e).__name__}): {name}")


def read_pinned(run, reruns):
    out = {}
    for name, (path, sha) in PINNED.items():
        out[name] = read_bytes(ROOT / path, name)
        if digest(out[name]) != sha:
            # The director may add lines to the declaration later. Which sha256 is then recorded is not settled.
            what = "not settled: the declaration has changed" if name == "DECLARATION.md" else "not at its pinned sha256"
            raise Refusal(f"{what}: {name}")
    # The job kept its own copies: they may not differ. A repeat has its own job list, which is not compared.
    for folder, name in [(run, "tasks-139.tsv"), (run, "code.sha256")] + [(f, "code.sha256") for f in reruns]:
        if os.path.lexists(folder / name) and digest(read_bytes(folder / name, name)) != PINNED[name][1]:
            raise Refusal(f"not at its pinned sha256: {name} in the {'run' if folder == run else 'rerun'} folder {folder}")
    return out


def load_modules():
    """The pinned project modules. Each is checked before its code runs."""
    out = {}
    for name, sha in MODULES.items():
        try:
            spec = importlib.util.find_spec(name)
        except ValueError:  # already loaded, from no known file
            spec = None
        if spec is None or Path(spec.origin or "").resolve() != ND / f"{name}.py":
            raise Refusal(f"missing, or would be loaded from another folder: {name}.py")
        if digest(read_bytes(ND / f"{name}.py", f"{name}.py")) != sha:
            raise Refusal(f"not at its pinned sha256: {name}.py")
        try:
            out[name] = importlib.import_module(name)
        except (Exception, SystemExit) as e:
            missing = f", {e.name}" if isinstance(e, ModuleNotFoundError) else ""
            raise Refusal(f"cannot be imported ({type(e).__name__}{missing}): {name}.py")
    return out


def verdict(t):
    """("meets" or "misses", the indices of the cells beyond the limit)."""
    if len(t) != len(CELLS) or not all(math.isfinite(x) for x in t):
        raise Refusal("t is not sixteen finite numbers: verdict")
    miss = [c for c, x in enumerate(t) if abs(x) > LIMIT]
    return ("misses" if miss else "meets"), miss


def check_135(data):
    name = "fd_f0_readout.json"
    try:
        d = json.loads(data)
        entry, = [x for x in d["truths"] if x["name"] == "nominal"]
        bias, sigma = (np.array(entry[k], float) for k in ("bias", "noise_sigma"))
        good = d["cells"] == CELLS and entry["n_experiments"] == N and bias.shape == sigma.shape == (16,)
        good = good and bool(np.isfinite(bias).all() and np.isfinite(sigma).all() and (sigma > 0).all())
    except (KeyError, TypeError, ValueError):
        good = False
    if not good:
        raise Refusal(f"135 MeV check, form of the entry: {name}")
    t = (bias / sigma).tolist()
    values = {"largest_abs_t": max(abs(x) for x in t), "smallest_standard_error_percent": 100 * float(sigma.min()),
              "largest_standard_error_percent": 100 * float(sigma.max())}
    if [f"{v:.{d}f}" for v, d in zip(values.values(), (2, 3, 3))] != ["2.10", "0.019", "0.036"]:
        raise Refusal(f"135 MeV check, the three values: {name}")
    if verdict(t)[0] != "meets":
        raise Refusal(f"135 MeV check, the verdict: {name}")
    return values


def option(args, name):
    return args[args.index(name) + 1]


def expected_files(tasks, split_key_for):
    """{path under the run folder: what its meta must say}, from lines 5 to 12 of the job list."""
    out = {}
    for line in tasks.decode().splitlines()[4:12]:
        a = line.split("\t")
        first, last = map(int, option(a, "--pseudo-seeds").split(":"))
        folder = option(a, "--out").removeprefix("@PW@/")
        for s in range(first, last + 1):
            path = f"{folder}/{option(a, '--truth')}_a{float(option(a, '--amplitude')):g}_s{s}.npz"
            out[path] = dict(META, pseudo_seed=s, split_key=split_key_for(s),
                             input_npz_sha256=option(a, "--expect-npz-sha256"),
                             bkg_dump_sha256=option(a, "--expect-bkg-sha256"))
    if list(out) != [f"out/closure/nominal/nominal_a0_s{s}.npz" for s in SEEDS]:
        raise Refusal("does not name the 40 files: tasks-139.tsv")
    return out


def read_lists(paths):
    """({path: sha256}, {path: the numbers of the lists that name it}, the lists with their sha256s)."""
    listed, lists_of, used = {}, {}, []
    for i, p in enumerate(paths):
        data = read_bytes(p, p)
        used.append({"path": str(p), "sha256": digest(data)})
        for line in data.decode(errors="replace").splitlines():
            m = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
            if not m:
                raise Refusal(f"a line is not '<sha256>  <path>': {p}")
            if listed.setdefault(m[2], m[1]) != m[1]:
                raise Refusal(f"listed with two different sha256s: {m[2]}")
            lists_of.setdefault(m[2], set()).add(i)
    return listed, lists_of, used


def find_sources(want, folders, lists_of):
    """{path: the number of the one folder it is read from}. A file may exist in that folder only."""
    out = {}
    for path, record in want.items():
        named = lists_of.get(path, set())
        if len(named) != 1:
            raise Refusal(f"{'in more than one list' if named else 'not in any list'}: {path}")
        out[path], = named
        for i, folder in enumerate(folders):
            if i != out[path] and os.path.lexists(folder / path):
                raise Refusal(f"seed {record['pseudo_seed']} was repeated, but another folder has a file for it: {folder / path}")
    return out


def read_product(folder, path, sha):
    p = folder / path
    if p.is_symlink():
        raise Refusal(f"is a symbolic link: {path}")
    if not p.is_file():
        raise Refusal(f"missing: {path}")
    data = read_bytes(p, path)  # hashed and parsed from the same bytes
    if digest(data) != sha:
        raise Refusal(f"sha256 is not the listed one: {path}")
    try:
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            return z["xsec_flat"], z["xtrue_flat"], z["shape"].tolist(), json.loads(str(z["meta"]))
    except Exception as e:
        raise Refusal(f"arrays or meta cannot be read ({type(e).__name__}): {path}")


def check_arrays(arrays, shape, path):
    if shape != SHAPE:
        raise Refusal(f"shape: {path}")
    for name, x in zip(("xsec_flat", "xtrue_flat"), arrays):
        if x.shape != (math.prod(SHAPE),) or x.dtype.kind not in "fiu":
            raise Refusal(f"{name} is not 65,856 numbers: {path}")
        if not np.isfinite(x).all():
            raise Refusal(f"{name} has a number that is not finite: {path}")


def check_meta(meta, want, code, path):
    if not isinstance(meta, dict):
        raise Refusal(f"meta is not a record: {path}")
    for k, v in want.items():  # the type too, because False == 0 in Python
        if k not in meta or type(meta[k]) is not type(v) or meta[k] != v:
            raise Refusal(f"meta {k}: {path}")
    got = meta.get("code_sha256")
    if not isinstance(got, dict) or got.get("candidate") != "R":
        raise Refusal(f"meta candidate is not R: {path}")
    files = {k: v for k, v in got.items() if k not in ("candidate", "candidate_refine_override")}
    if not files or any(k not in code or code[k] != v for k, v in files.items()):
        raise Refusal(f"meta code_sha256 is not as in code.sha256: {path}")


def cell_values(folder_of, want, listed, code, U):
    """The sixteen unfolded and true cell values of every file, after all checks on the files."""
    unfolded, true, first = [], [], None
    for path, record in want.items():
        xsec, xtrue, shape, meta = read_product(folder_of[path], path, listed[path])
        check_arrays((xsec, xtrue), shape, path)
        check_meta(meta, record, code, path)
        first = first or meta["code_sha256"]
        if meta["code_sha256"] != first:
            raise Refusal(f"meta code_sha256 differs from the first file's: {path}")
        with np.errstate(all="ignore"):
            u, t = U @ xsec.astype(float), U @ xtrue.astype(float)
        if not (np.isfinite(u).all() and np.isfinite(t).all()):
            raise Refusal(f"a cell value is not finite: {path}")
        if not (t > 0).all():
            raise Refusal(f"a true cell value is not positive: {path}")
        unfolded.append(u)
        true.append(t)
    return np.array(unfolded), np.array(true)


def statistics(unfolded, true):
    with np.errstate(all="ignore"):  # an overflow is refused below, not printed as a warning
        r = unfolded / true - 1.0
        mean, spread = r.mean(axis=0), r.std(axis=0, ddof=1)
    for c, name in enumerate(CELLS):
        if not (math.isfinite(mean[c]) and math.isfinite(spread[c])):
            raise Refusal(f"the numbers are too large to compute with: cell {name}")
        # rounding in the mean can give equal numbers a tiny spread
        if spread[c] == 0 or r[:, c].min() == r[:, c].max():
            raise Refusal(f"zero spread over the 40 files: cell {name}")
    error = spread / math.sqrt(N)
    return mean.tolist(), error.tolist(), (mean / error).tolist()


def build_result(mean, error, t):
    word, miss = verdict(t)
    top = max(miss, key=lambda c: abs(mean[c]), default=None)
    return {
        "schema": "closure139-nominal/1", "declaration_sha256": PINNED["DECLARATION.md"][1], "n": N, "limit": LIMIT,
        "verdict": word,
        "cells": [{"name": CELLS[c], "mean": mean[c], "standard_error": error[c], "t": t[c]} for c in range(16)],
        "cells_that_miss": {"number": len(miss), "names": [CELLS[c] for c in miss]},
        "largest_mean_among_misses": None if top is None else
        {"name": CELLS[top], "mean_percent": 100 * mean[top], "t": t[top]},
        "between_3_and_limit": {"label": "named only, no rule",
                                "names": [CELLS[c] for c in range(16) if 3 < abs(t[c]) <= LIMIT]},
    }


def t_text(t):
    digits = 2
    while abs(t) > LIMIT >= abs(float(f"{t:.{digits}f}")):
        digits += 1
    return f"{t:.{digits}f}"


def as_text(res):
    miss, top, near = res["cells_that_miss"], res["largest_mean_among_misses"], res["between_3_and_limit"]
    old, inputs = res["check_135"], res["inputs_sha256"]
    repeated = ", ".join(f"{x['seed']} (from {x['list']})" for x in res["repeated_seeds"])
    lines = [f"CLOSURE-139, nominal truth, 139.57 MeV, n = {N}, limit |t| = {LIMIT}", f"verdict: {res['verdict']}", "",
             "cell   mean (%)   std. error (%)        t"]
    lines += [f"{c['name']}  {100 * c['mean']:9.4f}  {100 * c['standard_error']:15.4f}  {t_text(c['t']):>7}" for c in res["cells"]]
    lines += ["", f"cells that miss: {miss['number']}" + "".join(f" {x}" for x in miss["names"])]
    if top:
        lines.append(f"largest absolute mean among them: {top['name']}, {top['mean_percent']:.4f} %, t = {t_text(top['t'])}")
    lines += [f"3 < |t| <= {LIMIT} ({near['label']}): {' '.join(near['names']) or 'none'}",
              f"135 MeV check: largest |t| {old['largest_abs_t']:.2f}, standard errors "
              f"{old['smallest_standard_error_percent']:.3f} % to {old['largest_standard_error_percent']:.3f} %, verdict meets",
              f"repeated seeds: {repeated or 'none'}",
              "", f"sha256 of the declaration: {res['declaration_sha256']}", "sha256 of the inputs:"]
    lines += [f"{sha}  {name}" for part in ("files", "products") for name, sha in inputs[part].items()]
    lines += [f"{x['sha256']}  {x['path']}" for x in inputs["passed_lists"]]
    lines += ["sha256 of the code:"] + [f"{sha}  {name}" for name, sha in res["code_sha256"].items()]
    return "\n".join(lines) + "\n"


def code_used():
    """This program and every module loaded from the repository."""
    files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    files = {f for f in files if f.is_relative_to(ROOT)} | {Path(__file__).resolve()}
    return {str(f.relative_to(ROOT)): digest(f.read_bytes()) for f in sorted(files)}


def write(out, texts):
    """All or nothing: the folder gets its name only when both files are in it."""
    part = out.with_name(f".{out.name}.partial-{os.getpid()}")
    try:
        part.mkdir()
        for name, text in texts.items():
            (part / name).write_text(text)
        if os.path.lexists(out):
            raise Refusal(f"exists: --out {out}")
        part.rename(out)
    except OSError as e:
        raise Refusal(f"cannot be written ({type(e).__name__}): --out {out}")
    finally:
        shutil.rmtree(part, ignore_errors=True)


def read_test(run, passed, reruns, out):
    if len(run) != 1 or len(passed) != 1:
        raise Refusal("give it exactly once: --run-dir, --passed")
    if os.path.lexists(out):
        raise Refusal(f"exists: --out {out}")
    folders, paths = run + [Path(f) for f, _ in reruns], passed + [Path(p) for _, p in reruns]
    if len({f.resolve() for f in folders}) != len(folders):
        raise Refusal("the same folder is given twice: --run-dir, --rerun")
    data = read_pinned(folders[0], folders[1:])
    old = check_135(data["fd_f0_readout.json"])
    modules = load_modules()
    s1_assemble, split_key_for = modules["s1_assemble"], modules["s5c_pseudo"].split_key_for
    try:
        U = s1_assemble.functional_matrix(s1_assemble.fine_map(ROOT / PINNED["h2_definition.json"][0]))
    except SystemExit:
        raise Refusal("s1_assemble refuses the cells: h2_definition.json")
    want = expected_files(data["tasks-139.tsv"], split_key_for)
    listed, lists_of, lists = read_lists(paths)
    source = find_sources(want, folders, lists_of)
    folder_of = {p: folders[i] for p, i in source.items()}
    code = {Path(f).name: h for h, f in (x.split("  ", 1) for x in data["code.sha256"].decode().splitlines())}
    res = build_result(*statistics(*cell_values(folder_of, want, listed, code, U)))
    res["repeated_seeds"] = [{"seed": want[p]["pseudo_seed"], "list": str(paths[i])} for p, i in source.items() if i > 0]
    res["check_135"] = old
    res["inputs_sha256"] = {"products": {p: listed[p] for p in want}, "passed_lists": lists,
                            "files": {k: PINNED[k][1] for k in PINNED if k != "DECLARATION.md"}}
    res["code_sha256"] = code_used()
    text = as_text(res)
    write(out, {"result.json": json.dumps(res, indent=1, allow_nan=False) + "\n", "result.txt": text})
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--run-dir", type=Path, action="append", required=True)
    ap.add_argument("--passed", type=Path, action="append", required=True)
    ap.add_argument("--rerun", nargs=2, metavar=("RUN2", "LIST2"), action="append", default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        text = read_test(a.run_dir, a.passed, a.rerun, a.out)
    except Refusal as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # never a traceback: its text could hold a number of the result
        print(f"REFUSED: unexpected {type(e).__name__}: read_nominal.py", file=sys.stderr)
        return 2
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
