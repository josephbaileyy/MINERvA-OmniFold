#!/usr/bin/env python3
"""CLOSURE-139, the addition for the nominal test: the 153 quantities of the 135 MeV test, read once from the 40 files that read_nominal.py has read.

    read_nominal_153.py --run-dir RUN --out DIR

RUN is the folder that read_nominal.py was given. The files are the 40 of the committed result.txt, at the sha256s written there, and no others.
Everything that read_nominal.py checks on a file is checked here by its own functions. Before anything is printed or written, the sixteen cells are worked
out again and compared with the committed result.json. A refusal exits 2 with one line, writes nothing and prints no result. No covariance is opened.
"""
import argparse
import importlib
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import read_nominal as rn  # noqa: E402

Refusal, N, LIMIT = rn.Refusal, rn.N, rn.LIMIT
CLOSURE = rn.STATE + "v2-20261130/closure139-20261222/"
PINNED = {  # name: (path in the repository, sha256)
    "ADDITION-NOMINAL-153.md": (CLOSURE + "ADDITION-NOMINAL-153.md", "508654cf889d0381de29090691af30fcc4417c7c2151ac8ece113e8d74141595"),
    "result.json": (CLOSURE + "nominal-result-20261223/result.json", "f6cda105cb19147c0739cb9e0f4194cb4b6db51580b915c7a94d45f051adf07f"),
    "result.txt": (CLOSURE + "nominal-result-20261223/result.txt", "681d4b70bff9137ef5e316088f8cf8147f69134b94b75f8713c917b779576b33"),
    "assess_receipt.json": (rn.STATE + "s5e/cand/assess_receipt.json", "84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c"),
    "contract.json": (rn.STATE + "s5c/contract.json", "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93"),
}
MODULES = {  # path in the repository: sha256, in the order of loading
    "nd-unfolding/closure139/read_nominal.py": "26f0937c0951e24c0e295ec6ad8dcfc8fc8580fc98e8f4e3c5d75b4c0d91c07c",
    "nd-unfolding/uq_math.py": "dde84d0a36b9bb7b2b747b27f3d6b3aa86e9bc004003d20a9f3ac0c0d6bb4977",
    "nd-unfolding/project_cov_nd.py": "c70319c06907d2e099cca908b012025b6343b5d52cf380444a2fcacb594ab976",
    "nd-unfolding/s5c_samplesize.py": "3e0b3975c0893f1e7506359b1ea956d2beadc0025bc494afca4b4ba8d4c0b6df",
    "nd-unfolding/s5c_coverage.py": "e47f0d8f5677f53fe80f8d9d44b461788e0677992574877922b462d0e25ce37c",
}
N_EW = 42
CASES = ("none beyond 3.6", "some beyond 3.6, none of them among the 42 cells", "any of the 42 cells beyond 3.6")   # the rows of section 4


def read_pinned():
    out = {}
    for name, (path, sha) in PINNED.items():
        out[name] = rn.read_bytes(rn.ROOT / path, name)
        if rn.digest(out[name]) != sha:
            raise Refusal(f"not at its pinned sha256: {name}")
    return out


def load_coverage():
    """s5c_coverage with the modules it uses. Each file is checked before its code runs (read_nominal.py: before one of its functions is called)."""
    for path, sha in MODULES.items():
        if rn.digest(rn.read_bytes(rn.ROOT / path, path)) != sha:
            raise Refusal(f"not at its pinned sha256: {path}")
    for path in MODULES:
        name = Path(path).stem
        try:
            m = importlib.import_module(name)
        except (Exception, SystemExit) as e:
            raise Refusal(f"cannot be imported ({type(e).__name__}): {name}.py")
        if Path(m.__file__).resolve() != rn.ROOT / path:
            raise Refusal(f"loaded from another folder: {name}.py")
    return m


def the_quantities(coverage, contract, receipt):
    """(matrix of 153 rows, names), the names in the order of the 135 MeV receipt."""
    U, names = coverage.reported_functionals(json.loads(contract))
    if names != receipt["functional_names"] or U.shape != (153, math.prod(rn.SHAPE)) or names[N_EW - 1:N_EW + 1] != ["EW41", "EW_all_ones"]:
        raise Refusal("not the 153 quantities of the receipt: s5c_coverage.reported_functionals")
    return U, names


def statistics(unfolded, true, names):
    """read_nominal.statistics for any number of quantities."""
    with np.errstate(all="ignore"):
        r = unfolded / true - 1.0
        mean, spread = r.mean(axis=0), r.std(axis=0, ddof=1)
    for c, name in enumerate(names):
        if not (math.isfinite(mean[c]) and math.isfinite(spread[c])):
            raise Refusal(f"the numbers are too large to compute with: {name}")
        if spread[c] == 0 or r[:, c].min() == r[:, c].max():
            raise Refusal(f"zero spread over the 40 files: {name}")
    return mean, spread / math.sqrt(N)


def build_result(names, mean, error):
    """The rule of section 3 and the row of section 4."""
    rows = [{"name": n, "mean": float(m), "standard_error": float(e), "t": float(m / e)} for n, m, e in zip(names, mean, error, strict=True)]
    if len(rows) != 153 or not all(math.isfinite(x) for r in rows for x in (r["mean"], r["standard_error"], r["t"])):
        raise Refusal("not 153 finite rows")
    miss = [r for r in rows if abs(r["t"]) > LIMIT]
    plane = [r["name"] for r in miss if r in rows[:N_EW]]
    by_mean, by_t = (lambda r: abs(r["mean"])), (lambda r: abs(r["t"]))
    return {
        "schema": "closure139-nominal-153/1", "n": N, "limit": LIMIT, "case": CASES[2 if plane else 1 if miss else 0], "director_first": bool(plane),
        "misses": {"number": len(miss), "names": [r["name"] for r in miss], "among_the_42": plane,
                   "largest_mean": max(miss, key=by_mean, default=None), "largest_t": max(miss, key=by_t, default=None)},
        "largest_mean_in_the_42": max(rows[:N_EW], key=by_mean), "largest_mean_in_all": max(rows, key=by_mean), "largest_t_in_all": max(rows, key=by_t),
        "between_3_and_limit": {"label": "named only, no rule", "names": [r["name"] for r in rows if 3 < abs(r["t"]) <= LIMIT]},
        "quantities": rows,
    }


def check_135(receipt):
    """Section 5: the 135 MeV values of the addition from the committed means and standard errors, through the same rule."""
    name = "assess_receipt.json"
    try:
        p = receipt["points"]["nominal"]
        mean, error = (np.array(p["per_functional"][k], float) for k in ("mean_rel", "se_rel"))
        good = p["n"] == N and mean.shape == error.shape == (153,) and bool((error > 0).all())
    except (KeyError, TypeError, ValueError):
        good = False
    if not good:
        raise Refusal(f"135 MeV check, form of the entry: {name}")
    res = build_result(receipt["functional_names"], mean, error)
    values = {"largest_abs_t": abs(res["largest_t_in_all"]["t"]), "largest_mean_percent_in_the_42": 100 * abs(res["largest_mean_in_the_42"]["mean"]),
              "largest_mean_percent_in_all": 100 * abs(res["largest_mean_in_all"]["mean"])}
    if [f"{v:.2f}" for v in values.values()] != ["2.69", "0.09", "0.10"] or res["case"] != CASES[0]:
        raise Refusal(f"135 MeV check, the values: {name}")
    return values


def listed_files(text, result, want):
    """{path: sha256} of the 40 files, from result.txt; result.json has to say the same."""
    listed = {m[2]: m[1] for m in re.finditer(r"(?m)^([0-9a-f]{64})  (out/\S+)$", text.decode())}
    if list(listed) != list(want) or listed != result["inputs_sha256"]["products"] or result["repeated_seeds"]:
        raise Refusal("does not list the 40 files: result.txt")
    return listed


def same_sixteen(got, committed):
    """Rounding may differ between two computers in the last digits, so not bit for bit."""
    near = {"mean": 1e-12, "standard_error": 1e-12, "t": 1e-7}
    if got["verdict"] != committed["verdict"] or len(committed["cells"]) != 16:
        return False
    return all(a["name"] == b["name"] and all(abs(a[k] - b[k]) <= d for k, d in near.items()) for a, b in zip(got["cells"], committed["cells"]))


def as_text(res):
    miss, old = res["misses"], res["check_135"]
    say = lambda r: f"{r['name']}, {100 * r['mean']:.4f} %, t = {rn.t_text(r['t'])}"  # noqa: E731
    lines = [f"CLOSURE-139, nominal truth, 139.57 MeV, 153 quantities, n = {N}, limit |t| = {LIMIT}. PRELIMINARY", f"case: {res['case']}",
             f"the director hears first: {'yes' if res['director_first'] else 'no'}", "",
             f"quantities that miss: {miss['number']}" + "".join(f" {x}" for x in miss["names"])]
    if miss["number"]:
        lines += [f"among the 42 cells: {len(miss['among_the_42'])}" + "".join(f" {x}" for x in miss["among_the_42"]),
                  f"largest miss in percent: {say(miss['largest_mean'])}", f"largest miss in standard errors: {say(miss['largest_t'])}"]
    lines += [f"largest mean in the 42 cells: {say(res['largest_mean_in_the_42'])}", f"largest mean in all: {say(res['largest_mean_in_all'])}",
              f"largest |t| in all: {say(res['largest_t_in_all'])}",
              f"3 < |t| <= {LIMIT} ({res['between_3_and_limit']['label']}): {' '.join(res['between_3_and_limit']['names']) or 'none'}",
              f"135 MeV check: largest |t| {old['largest_abs_t']:.2f}, largest mean {old['largest_mean_percent_in_the_42']:.2f} % in the 42 cells and "
              f"{old['largest_mean_percent_in_all']:.2f} % in all, none beyond {LIMIT}",
              "the sixteen cells: as in the committed result.json", "", f"{'quantity':16}   mean (%)   std. error (%)        t"]
    lines += [f"{r['name']:16}  {100 * r['mean']:9.4f}  {100 * r['standard_error']:15.4f}  {rn.t_text(r['t']):>7}" for r in res["quantities"]]
    for part, sums in (("inputs", res["inputs_sha256"]), ("code", res["code_sha256"])):
        lines += ["", f"sha256 of the {part}:"] + [f"{sha}  {name}" for name, sha in sums.items()]
    return "\n".join(lines) + "\n"


def read_test(run, out):
    if os.path.lexists(out):
        raise Refusal(f"exists: --out {out}")
    data = read_pinned()
    coverage = load_coverage()
    receipt, committed = json.loads(data["assess_receipt.json"]), json.loads(data["result.json"])
    old = check_135(receipt)
    U, names = the_quantities(coverage, data["contract.json"], receipt)
    first = rn.read_pinned(run, [])
    modules = rn.load_modules()
    try:
        U16 = modules["s1_assemble"].functional_matrix(modules["s1_assemble"].fine_map(rn.ROOT / rn.PINNED["h2_definition.json"][0]))
    except SystemExit:
        raise Refusal("s1_assemble refuses the cells: h2_definition.json")
    want = rn.expected_files(first["tasks-139.tsv"], modules["s5c_pseudo"].split_key_for)
    listed = listed_files(data["result.txt"], committed, want)
    code = {Path(f).name: h for h, f in (x.split("  ", 1) for x in first["code.sha256"].decode().splitlines())}
    folder_of = dict.fromkeys(want, run)
    if not same_sixteen(rn.build_result(*rn.statistics(*rn.cell_values(folder_of, want, listed, code, U16))), committed):
        raise Refusal("the sixteen cells are not as in the committed result.json")
    res = build_result(names, *statistics(*rn.cell_values(folder_of, want, listed, code, U), names))
    res["check_135"] = old
    res["inputs_sha256"] = {**{k: v[1] for k, v in {**rn.PINNED, **PINNED}.items()}, **listed}
    res["code_sha256"] = rn.code_used() | {str(Path(__file__).resolve().relative_to(rn.ROOT)): rn.digest(Path(__file__).read_bytes())}
    text = as_text(res)
    rn.write(out, {"result.json": json.dumps(res, indent=1, allow_nan=False) + "\n", "result.txt": text})
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        text = read_test(a.run_dir, a.out)
    except Refusal as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # never a traceback: its text could hold a number of the result
        print(f"REFUSED: unexpected {type(e).__name__}: read_nominal_153.py", file=sys.stderr)
        return 2
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
