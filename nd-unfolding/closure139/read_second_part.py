#!/usr/bin/env python3
"""CLOSURE-139, the second part of the nominal criterion: |mean pull| > 0.5 and |t| > 3, from the 40 nominal files and the 100 resamplings of boot139-20261226. One read.

    read_second_part.py --run-dir RUN --boot-dir BOOT --list-sha256 SUM --out DIR

RUN is the folder that read_nominal.py was given. BOOT is what unpack139.py wrote: products.sha256 and the 100 files. SUM is the sha256 of that products.sha256,
from the fetch's committed log. The terms, the rule and the order are those of SECOND-PART.md. Everything that read_nominal.py and read_nominal_153.py check is checked
here by their own functions. The mean residuals and t are worked out again first, and both sets have to be those of the two committed result.json; if not, this stops, and
the 100 files are not opened. A refusal exits 2 with one line, writes nothing and prints no result. No covariance is opened.
"""
import argparse
import importlib
import json
import math
import os
import sys
from decimal import ROUND_CEILING, Decimal
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import read_nominal as rn  # noqa: E402
import read_nominal_153 as rq  # noqa: E402

Refusal = rn.Refusal
BOOT139 = rn.STATE + "measurement-paper/5d-community-20261024/ensemble-20261207/boot139-20261226/"
PINNED = {  # name: (path in the repository, sha256)
    "SECOND-PART.md": (rq.CLOSURE + "SECOND-PART.md", "04f4da35054551039923f99a1764878a29d12a7146030e225a4155beb8484688"),
    "OUTCOMES-20261226b.md": (rq.CLOSURE + "OUTCOMES-20261226b.md", "b1a8d3a06b5ee1a752bbb69608b04563fdfa81f333d11a5168073d039943ac50"),
    "result-153.json": (rq.CLOSURE + "nominal-153-result-20261223/result.json", "1517766faaea34ffe52ca658579f130f3704ffe375b7a59a6290c9f35bee1117"),
    "boot139 tasks-139.tsv": (BOOT139 + "tasks-139.tsv", "637adfdc563d295cc7e45ea14b7f3677c0dc04b16783d5d87366f7aad8e26329"),
}
MODULES = {"nd-unfolding/closure139/read_nominal_153.py": "bbd24ee781a38760e9c8bf6ee05632bbcc05c60f7b769a2097c924ed25d38d95"}      # it checks the others
PULL, T = 0.5, 3.0                     # a miss: |mean pull| above the one and |t| above the other
NEAR_MET, NEAR_MISSED = 0.43, 0.57     # sentence N
N_BOOT, PSEUDO = 100, 819000
SEEDS = range(819001, 819101)
SETS = {"153": "the 153 quantities", "sixteen": "the sixteen cells"}
OUTCOMES = {(False, False): "A", (True, False): "B", (False, True): "C", (True, True): "D"}      # (the 153 miss, the sixteen miss)


def read_pinned():
    out = {}
    for name, (path, sha) in PINNED.items():
        out[name] = rn.read_bytes(rn.ROOT / path, name)
        if rn.digest(out[name]) != sha:
            raise Refusal(f"not at its pinned sha256: {name}")
    for path, sha in MODULES.items():
        if rn.digest(rn.read_bytes(rn.ROOT / path, path)) != sha:
            raise Refusal(f"not at its pinned sha256: {path}")
    return out


def option(args, name):
    if args.count(name) != 1:
        raise Refusal("not one of each argument in a line: boot139 tasks-139.tsv")
    return args[args.index(name) + 1]


def expected_files(tasks, split_key_for):
    """{path under the folder: what its record must say}, from the job's 20 lines."""
    out = {}
    for line in tasks.decode().splitlines():
        a = line.split("\t")
        first, last = map(int, option(a, "--bootstrap-seeds").split(":"))
        seed, folder = int(option(a, "--pseudo-seed")), option(a, "--out").removeprefix("@PW@/")
        if (a[1], option(a, "--candidate"), option(a, "--truth"), float(option(a, "--amplitude")), option(a, "--bkg-mode")) != ("entry139.py", "R", "nominal", 0.0, "negweight-refined"):
            raise Refusal("a line is not a nominal resampling with candidate R: boot139 tasks-139.tsv")
        for b in range(first, last + 1):
            out[f"{folder}/boot_b{b}.npz"] = dict(rn.META, pseudo_seed=seed, split_key=split_key_for(seed), bootstrap_seed=b,
                                                  input_npz_sha256=option(a, "--expect-npz-sha256"), bkg_dump_sha256=option(a, "--expect-bkg-sha256"))
    if list(out) != [f"out/boot/boot_b{b}.npz" for b in SEEDS] or {w["pseudo_seed"] for w in out.values()} != {PSEUDO}:
        raise Refusal("does not name the 100 files: boot139 tasks-139.tsv")
    return out


def boot_list(folder, sha, want):
    """{path: sha256} from products.sha256, which must be the one that the fetch printed and name the 100 files only."""
    listed, _, used = rn.read_lists([folder / "products.sha256"])
    if used[0]["sha256"] != sha:
        raise Refusal("not at the given --list-sha256: products.sha256 of the 100 files")
    if set(listed) != set(want):
        raise Refusal("does not name exactly the 100 files: products.sha256")
    return listed


def boot_values(folder, want, listed, code, like, matrices):
    """[unfolded values of the 100 files for each matrix], after all checks on the files. ``like`` is the code record of the 40."""
    values, seen, first = [[] for _ in matrices], {}, None
    for path, record in want.items():
        xsec, xtrue, shape, meta = rn.read_product(folder, path, listed[path])
        rn.check_arrays((xsec, xtrue), shape, path)
        rn.check_meta(meta, record, code, path)
        if meta["code_sha256"] != like:
            raise Refusal(f"meta code_sha256 is not that of the 40 nominal files: {path}")
        one = (rn.digest(xtrue.astype(float).tobytes()), json.dumps(meta.get("experiment"), sort_keys=True))
        first = first or one
        if one != first:
            raise Refusal(f"not the same pseudo-experiment as in the first file: {path}")
        key = rn.digest(xsec.astype(float).tobytes())
        if key in seen:
            raise Refusal(f"the same unfolded result as {seen[key]}: {path}")
        seen[key] = path
        for v, U in zip(values, matrices, strict=True):
            with np.errstate(all="ignore"):
                u = U @ xsec.astype(float)
            if not np.isfinite(u).all():
                raise Refusal(f"a value is not finite: {path}")
            v.append(u)
    return [np.array(v) for v in values]


def sigma_of(values, names):
    """The standard deviation (n - 1) of each quantity over the resamplings."""
    with np.errstate(all="ignore"):
        s = values.std(axis=0, ddof=1)
    for c, name in enumerate(names):
        if not math.isfinite(s[c]):
            raise Refusal(f"the numbers are too large to compute with: {name}")
        if s[c] == 0 or values[:, c].min() == values[:, c].max():
            raise Refusal(f"zero spread over the 100 resamplings: {name}")
    return s


def same_numbers(names, mean, error, committed):
    """The committed rows, within the limits that read_nominal_153.py uses for the sixteen cells."""
    near = {"mean": 1e-12, "standard_error": 1e-12, "t": 1e-7}
    rows = [{"mean": m, "standard_error": e, "t": m / e} for m, e in zip(mean, error, strict=True)]
    return [c["name"] for c in committed] == list(names) and all(abs(r[k] - c[k]) <= d for r, c in zip(rows, committed) for k, d in near.items())


def up2(x):
    """Two decimals, rounded up, so the printed number is never below the real one."""
    return str(Decimal(x).quantize(Decimal("0.01"), ROUND_CEILING))


def judge(rows):
    """One set: the rule, sentence N and the largest ratios."""
    if not rows or not all(math.isfinite(r[k]) for r in rows for k in ("ratio", "t")):
        raise Refusal("not all ratios and t are finite")
    can = [r for r in rows if abs(r["t"]) > T]
    miss = [r for r in can if r["ratio"] > PULL]
    size = lambda r: r["ratio"]  # noqa: E731
    largest = max(can, key=size, default=None)
    near = all(r["ratio"] <= NEAR_MISSED for r in miss) if miss else largest is not None and largest["ratio"] >= NEAR_MET
    pick = lambda r: None if r is None else {k: r[k] for k in ("name", "ratio", "t")}  # noqa: E731
    return {"verdict": "misses" if miss else "meets", "misses": [pick(r) for r in miss], "number_with_t_above_3": len(can), "names_with_t_above_3": [r["name"] for r in can],
            "largest_ratio_with_t_above_3": pick(largest), "sentence_N": near, "largest_ratio_whatever_t": pick(max(rows, key=size))}


def rows_of(names, mean, error, unfolded, true, sigma):
    pull = ((unfolded - true) / sigma).mean(axis=0)
    return [{"name": n, "ratio": float(abs(p)), "mean_pull": float(p), "t": float(m / e), "sigma": float(s)}
            for n, p, m, e, s in zip(names, pull, mean, error, sigma, strict=True)]


def check_135(receipt):
    """The committed 135 MeV mean pulls and t through the same rule: the receipt found no miss."""
    name = "assess_receipt.json"
    try:
        p = receipt["points"]["nominal"]["per_functional"]
        mean, error, pull = (np.array(p[k], float) for k in ("mean_rel", "se_rel", "mean_pull"))
        good = mean.shape == error.shape == pull.shape == (153,) and bool((error > 0).all()) and receipt["A1"]["n_pull_and_t"] == 0
    except (KeyError, TypeError, ValueError):
        good = False
    if not good:
        raise Refusal(f"135 MeV check, form of the entry: {name}")
    got = judge([{"name": n, "ratio": float(abs(x)), "t": float(m / e)} for n, x, m, e in zip(receipt["functional_names"], pull, mean, error, strict=True)])
    if got["verdict"] != "meets" or got["number_with_t_above_3"] != 0:
        raise Refusal(f"135 MeV check, the verdict: {name}")
    return {"verdict": got["verdict"], "number_with_t_above_3": 0, "largest_ratio_whatever_t": got["largest_ratio_whatever_t"]["ratio"]}


def build_result(rows153, rows16):
    if len(rows153) != 153 or len(rows16) != 16:
        raise Refusal("not 153 and sixteen rows")
    sets = {"153": judge(rows153), "sixteen": judge(rows16)}
    largest = {"153": sets["153"]["largest_ratio_whatever_t"], "sixteen": sets["sixteen"]["largest_ratio_whatever_t"], "42": judge(rows153[:rq.N_EW])["largest_ratio_whatever_t"]}
    return {"schema": "closure139-second-part/1", "n": rn.N, "resamplings": N_BOOT, "pseudo_experiment": PSEUDO, "limits": {"ratio": PULL, "t": T},
            "outcome": OUTCOMES[tuple(sets[k]["verdict"] == "misses" for k in SETS)], "sets": sets,
            "for_the_text": {k: dict(v, rounded_up=up2(v["ratio"])) for k, v in largest.items()}, "quantities": rows153, "cells": rows16}


def as_text(res):
    say = lambda r: f"{r['name']}, ratio {r['ratio']:.4f}, t = {r['t']:.4f}"  # noqa: E731
    lines = [f"CLOSURE-139, nominal truth, 139.57 MeV, second part: a miss is |mean pull| > {PULL} and |t| > {T:g}, both strictly. n = {rn.N}, {N_BOOT} resamplings. PRELIMINARY",
             f"outcome: {res['outcome']}", ""]
    for k, words in SETS.items():
        s = res["sets"][k]
        lines += [f"{words}: {s['verdict']}", *(f"  misses: {say(r)}" for r in s["misses"])]
        lines += [f"  largest ratio with |t| > 3: {say(s['largest_ratio_with_t_above_3'])} ({s['number_with_t_above_3']} have |t| > 3)" if s["number_with_t_above_3"] else "  no quantity with |t| > 3",
                  f"  sentence N: {'yes' if s['sentence_N'] else 'no'}"]
    lines += ["", "largest ratio whatever t, for the text only, rounded up:"]
    lines += [f"  {words}: {res['for_the_text'][k]['rounded_up']} ({res['for_the_text'][k]['name']})" for k, words in (*SETS.items(), ("42", "the 42 (E_avail, W) cells"))]
    lines += [f"135 MeV check: the committed receipt through the same rule, {res['check_135']['verdict']}, none with |t| > 3",
              "mean residuals and t: as in the two committed result.json", "", f"{'quantity':16}  mean pull         t        sigma"]
    lines += [f"{r['name']:16}  {r['mean_pull']:9.4f}  {r['t']:8.4f}  {r['sigma']:11.4e}" for r in (*res["quantities"], *res["cells"])]
    for part in ("inputs", "code"):
        lines += ["", f"sha256 of the {part}:"] + [f"{sha}  {name}" for name, sha in res[f"{part}_sha256"].items()]
    return "\n".join(lines) + "\n"


def read_test(run, boot, list_sha, out):
    if os.path.lexists(out):
        raise Refusal(f"exists: --out {out}")
    mine, data = read_pinned(), rq.read_pinned()
    coverage = rq.load_coverage()
    receipt, committed16, committed153 = json.loads(data["assess_receipt.json"]), json.loads(data["result.json"]), json.loads(mine["result-153.json"])
    old = check_135(receipt)
    U, names = rq.the_quantities(coverage, data["contract.json"], receipt)
    first = rn.read_pinned(run, [])
    modules = rn.load_modules()
    s1, split_key_for = modules["s1_assemble"], modules["s5c_pseudo"].split_key_for
    try:
        U16 = s1.functional_matrix(s1.fine_map(rn.ROOT / rn.PINNED["h2_definition.json"][0]))
    except SystemExit:
        raise Refusal("s1_assemble refuses the cells: h2_definition.json")
    code = {Path(f).name: h for h, f in (x.split("  ", 1) for x in first["code.sha256"].decode().splitlines())}

    # 1. the 40 files: the mean residuals and t again, both as committed
    want = rn.expected_files(first["tasks-139.tsv"], split_key_for)
    listed = rq.listed_files(data["result.txt"], committed16, want)
    if {k: v for k, v in committed153["inputs_sha256"].items() if k.startswith("out/")} != listed:
        raise Refusal("does not list the 40 files: result-153.json")
    part = {}
    for key, matrix, labels, rows in (("153", U, names, committed153["quantities"]), ("sixteen", U16, rn.CELLS, committed16["cells"])):
        unfolded, true = rn.cell_values(dict.fromkeys(want, run), want, listed, code, matrix)
        mean, error = rq.statistics(unfolded, true, labels)
        if not same_numbers(labels, mean, error, rows):
            raise Refusal(f"the mean residuals or t are not as in the committed result.json: {SETS[key]}")
        part[key] = (labels, mean, error, unfolded, true)
    path = next(iter(want))
    like = rn.read_product(run, path, listed[path])[3]["code_sha256"]          # cell_values found it equal in all 40

    # 2. the 100 files
    want_b = expected_files(mine["boot139 tasks-139.tsv"], split_key_for)
    listed_b = boot_list(boot, list_sha, want_b)
    values = boot_values(boot, want_b, listed_b, code, like, (U, U16))

    # 3. to 6.
    res = build_result(*(rows_of(*part[k], sigma_of(v, part[k][0])) for k, v in zip(SETS, values, strict=True)))
    res["check_135"] = old
    res["inputs_sha256"] = {**{k: v[1] for k, v in {**rn.PINNED, **rq.PINNED, **PINNED}.items()}, **listed, "products.sha256 of the 100 files": list_sha, **listed_b}
    res["code_sha256"] = rn.code_used() | {str(Path(__file__).resolve().relative_to(rn.ROOT)): rn.digest(Path(__file__).read_bytes())}
    text = as_text(res)
    rn.write(out, {"result.json": json.dumps(res, indent=1, allow_nan=False) + "\n", "result.txt": text})
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--boot-dir", type=Path, required=True)
    ap.add_argument("--list-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        text = read_test(a.run_dir, a.boot_dir, a.list_sha256, a.out)
    except Refusal as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # never a traceback: its text could hold a number of the result
        print(f"REFUSED: unexpected {type(e).__name__}: read_second_part.py", file=sys.stderr)
        return 2
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
