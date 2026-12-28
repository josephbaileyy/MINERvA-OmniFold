"""review's own closure grades at 139.57 MeV with version 2's NEW covariance. Only the uncertainty may change.

    recalc-newcov.py <kind> <new cpl_block> <its sha256> <new vf_block> <its sha256> <folder with the four old files> <output folder> <the kind's own files ...>
      first   <result.json of the first reading> <folder that holds out/closure>                      no change and the q3 tilt
      five    <root of the 80 files> <list of 80>                                                     the five generators
      shapes  <ADDED-LINES.md> <files list> <ratios list> <folder that holds out/shapes> <closure_nuwro file>
      truew   <unpacked PW folder> <three sums of the lists> <event file>
      ibu     <BOUND.md> <unfold's file> <root of run/pairs> <list of 80> <tilt file or none> <event file> <old output> <its sha256>       after first and five

The four old files: cpl_block.npz vf_block.npz cmodel_5d_139.json h2_definition.json.
Each kind is graded twice in one run by the unchanged programs recalc-five.py, recalc-repeats.py and recalc-ibu-truths.py; `first` has its own code here.
  1. With the OLD covariance. The old result must come back, or there is no new one.
  2. With the NEW covariance. Everything that doesn't depend on the uncertainty must stay the same.
Prints no value: it writes new-<kind>.json and changes-<kind>.json (old and new side by side) and prints their sums.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import math
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE / "recalc-ibu-truths.py"
if hashlib.sha256(BASE.read_bytes()).hexdigest() != "fde7ccc5be05feb213e37ee22c13b18210d8e96895d17fcb1aee1dda311b2ebb":
    raise SystemExit("STOP before any grade: recalc-ibu-truths.py has another sum")
_s = importlib.util.spec_from_file_location("ibu", BASE)       # it checks recalc-repeats.py, which checks recalc-five.py
I = importlib.util.module_from_spec(_s)
_s.loader.exec_module(I)
R, F, stop, read = I.R, I.F, I.stop, I.read

OLD = {"five": ("/tmp/claude-1000/review-five-20261225/grades.json", "3e59908da47805eb3b5965c116d1b4ee9e01f0166100fbe7c3c748c9bf75f9a3"),
       "shapes": ("/tmp/claude-1000/review-repeats-20261229/shapes.json", "fb5916234d0b33ea95efc4f8a60deaf9f02784f748c43aee700b5b32a4cf74a6"),
       "truew": ("/tmp/claude-1000/review-repeats-20261229/truew.json", "1e13141586869f6e8c9ed88341b129f510fce2fd84b0023c4ae1aa86f64ebb69")}
RESULT = "264cc3f75df900711d9de6c0de8a3a5b7e6462d116e4faaff384dfe87ebbfdc8"       # tier3-design's result.json of the first reading
FILES = ("cpl_block.npz", "vf_block.npz", "cmodel_5d_139.json", "h2_definition.json")
KINDS = {"first": 2, "five": 2, "shapes": 5, "truew": 5, "ibu": 8}
FIRST = {"nominal": ("out/closure/nominal/nominal_a0_s%d.npz", 816000, 40, "nominal", 0.0), "tilt": ("out/closure/q3/q3_given_eavail_w_a0.3_s%d.npz", 817000, 20, "q3_given_eavail_w", 0.3)}
# what a new uncertainty may change; everything else must stay as it was
GRADE = {"z", "chi2", "p", "largest_abs_z", "its_cell", "cells_beyond_2", "exceeds"}
MAY = GRADE | {"exceed", "fault_larger_with_the_added_term", "flags", "clears_at_these_truths", "OmniFold_committed_flags", "OmniFold_flag_differs_from_committed", "only_IBU", "only_OmniFold", "both", "sentences"}
TOTAL = {"without": "C_total_plus_C_resp_plus_C_PL5D", "with": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"}


def arrays(path, want):
    with np.load(io.BytesIO(read(path, want)), allow_pickle=False) as z:
        return {k: np.array(z[k], float) for k in z.files if z[k].dtype.kind == "f"}, sorted(z.files)


def same_but_the_events(old, new):
    """The two new block files against the two old ones: only the event covariance and the added term may differ."""
    (c0, k0), (v0, l0) = (arrays(p, s) for p, s in old)
    (c1, k1), (v1, l1) = (arrays(p, s) for p, s in new)
    stop(k0 == k1 and l0 == l1, "the new block files have other keys")
    for name, a, b in [("cpl", c0, c1), ("vf", v0, v1)]:
        stop(all(a[k].shape == b[k].shape and np.isfinite(b[k]).all() for k in a), f"{name}: another shape, or a value that isn't finite")
        fixed = [k for k in ("f", "P_rel", "C_PL5D", "C_resp", "C_resp_plus_C_PL5D") if k in a]
        stop("f" in fixed and all(np.array_equal(a[k], b[k]) for k in fixed), f"{name}: something besides the event covariance changed")
    stop(not np.array_equal(c0[TOTAL["without"]], c1[TOTAL["without"]]), "cpl: exactly the old uncertainty, so this isn't the new file")
    stop(not np.array_equal(v0[TOTAL["with"]], v1[TOTAL["with"]]) and not np.array_equal(v0["C_e"], v1["C_e"]), "vf: exactly the old uncertainty, so this isn't the new file")

    def near(x, y, what):
        stop(np.abs(x - y).max() <= 1e-9 * np.abs(y).max(), what)
    for age, c, v in (("old", c0, v0), ("new", c1, v1)):
        near(v[TOTAL["with"]] - v["DeltaC_e"], c[TOTAL["without"]], f"the two {age} files don't belong together: with minus the added term isn't without")
    model = [c[TOTAL["without"]] - c["C_resp"] - c["C_PL5D"] - v["C_e"] for c, v in ((c0, v0), (c1, v1))]
    stop(np.abs(model[0] - model[1]).max() <= 1e-9 * np.abs(c0[TOTAL["without"]]).max(), "the model spread changed")


def first(argv, cov_files, committed=None):
    """No change (40) and the q3 tilt (20): DECLARATION.md sections 3 and 4. The 60 files and their sums from the committed result."""
    res = json.loads(read(argv[0], RESULT))
    have = res["inputs_sha256"]["products"]
    m, vol, cov, s = R.covariance(cov_files)
    to, out, names, truths = R.cells(m, vol), {}, set(), set()
    for t, (form, s0, n, kind, size) in FIRST.items():
        r = np.zeros((n, 16))
        for i in range(n):
            name = form % (s0 + i)
            stop(name in have, f"the committed result has no {name}")
            names.add(name)
            _, x, y, meta = R.product(Path(argv[1]) / name, have[name], vol.size)
            stop((meta["truth"], float(meta["amplitude"]), meta["pseudo_seed"], meta["iters"], meta["estimator_seed"]) == (kind, size, s0 + i, 5, 42), f"{name}: its record names another run")
            X, Y = to(x), to(y)
            stop((Y > 0).all(), f"{name}: an empty truth cell")
            truths.add(X.tobytes())
            r[i] = X / Y - 1
        b = r.mean(axis=0)
        d = r - b
        N = d.T @ d / (n - 1) / n
        se = np.sqrt(np.diag(N))
        g, f1 = R.both(b, N, cov, 0.0)
        out[t] = {"pseudo_experiments": n, "b": b.tolist(), "standard_error": se.tolist(), "t": (b / se).tolist(), "leaves_out": None, "grade": g}
        if t == "tilt":
            out[t]["beside_NuWro_left_out"], f2 = R.both(b, N, cov, np.outer(s["nuwro"], s["nuwro"]))
            f1 = f1 or f2
        else:
            out[t]["meets_3.6"] = bool((np.abs(b / se) <= 3.6).all())
        out[t]["fault_larger_with_the_added_term"] = f1
    stop(names == set(have) and len(truths) == 60, "the committed result isn't the 60 declared files, or two are the same")
    return {"truths": out}


def agrees_with_the_first_reading(mine, res):
    """My grades with the old covariance against tier3-design's committed ones."""
    close = lambda a, b: bool(np.allclose(a, b, rtol=1e-6, atol=1e-12))  # noqa: E731
    for row in res["truths"]:
        t = mine["truths"][row["name"]]
        for k, w in (("b", "mean"), ("standard_error", "standard_error"), ("t", "t")):
            stop(close(t[k], [c[w] for c in row["cells"]]), f"{row['name']}: my {k} with the old covariance isn't the committed one")
        test = [g for g in row["grades"] if g["left_out"] is None]
        stop(sorted(g["matrix"] for g in test) == ["with", "without"], f"{row['name']}: the committed grades")
        for g in row["grades"]:
            me = (t["grade"] if g["left_out"] is None else t["beside_NuWro_left_out"])[g["matrix"]]
            stop(g["left_out"] in (None, "nuwro") and close(me["z"], g["z"]) and close(me["chi2"], g["chi2"]) and close(me["p"], g["probability"])
                 and me["exceeds"] == (g["verdict"] == "exceeds"), f"{row['name']}, {g['matrix']}, {g['left_out']}: my old grade isn't the committed one")


def differs(a, b, path=(), may=MAY, rel=0.0):
    """The first place where two results differ outside the keys in `may`, or None."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return path + ("other keys",)
        return next((d for k in a if k not in may for d in [differs(a[k], b[k], path + (k,), may, rel)] if d), None)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return path + ("other length",)
        return next((d for i, (x, y) in enumerate(zip(a, b)) for d in [differs(x, y, path + (str(i),), may, rel)] if d), None)
    if type(a) is float and type(b) is float and rel:
        return None if math.isclose(a, b, rel_tol=rel, abs_tol=1e-300) else path
    return None if type(a) is type(b) and a == b else path


def grades(x, path=()):
    """{place: grade} for every grade in a result."""
    if isinstance(x, dict):
        if "chi2" in x:
            return {" / ".join(path): x}
        return {k: v for n, y in x.items() for k, v in grades(y, path + (str(n),)).items()}
    return {}


def main(argv):
    stop(len(argv) >= 7 and argv[0] in KINDS and len(argv) == 7 + KINDS[argv[0]], "usage: see the top of this file")
    kind, cpl, cpl_sha, vf, vf_sha, oldf, outf, *own = argv
    old_files = [str(Path(oldf) / n) for n in FILES]
    new_files = [cpl, vf, *old_files[2:]]
    stop(all(re.fullmatch("[0-9a-f]{64}", s) for s in (cpl_sha, vf_sha)), "a sum isn't a sha256")
    outf = Path(outf)
    stop(str(outf.resolve()).startswith("/tmp/claude-1000/") and outf.is_dir(), "the output folder must exist below /tmp/claude-1000")
    targets = outf / f"new-{kind}.json", outf / f"changes-{kind}.json"
    stop(not any(t.exists() for t in targets), "an output file exists")
    old_pin, new_pin = {k: R.PIN[k] for k in ("without", "with")}, {"without": cpl_sha, "with": vf_sha}
    same_but_the_events(list(zip(old_files, old_pin.values())), list(zip((cpl, vf), new_pin.values())))
    if kind == "ibu":                                            # the committed OmniFold flags are the new ones in the second pass
        nf, n1 = (json.loads((outf / f"new-{k}.json").read_bytes()) for k in ("five", "first"))
        stop(nf["new_covariance"] == n1["new_covariance"] == new_pin, "new-five.json or new-first.json was made with another covariance")
        tilt_new = {n: n1["truths"]["tilt"]["grade"][n]["exceeds"] for n in ("without", "with")}
    memo, priors = {}, R.priors

    def once(path, m, vol, splits):                              # the event file is read once for both passes
        key = (str(path), tuple(splits))
        if key not in memo:
            memo[key] = priors(path, m, vol, splits)
        return memo[key]

    def go(pin, files, new, tmp):
        o, quiet = Path(tmp) / f"{kind}-{'new' if new else 'old'}.json", io.StringIO()
        R.PIN.update(pin)
        with contextlib.redirect_stdout(quiet):
            if kind == "first":
                return first(own, files), None
            if kind == "five":
                F.main([*own, *files, str(o)], F.SUMS | pin)
            elif kind == "shapes":
                row = [ln for ln in Path(own[0]).read_text().splitlines() if ln.lstrip().startswith("GRADE-SHAPES")]
                stop(len(row) == 1 and all(row[0].count(v) == 1 for v in old_pin.values()), "there isn't exactly one bound line with the old matrices")
                for k in old_pin:                                # the bound line with the two new sums; files and ratios stay bound
                    row[0] = row[0].replace(old_pin[k], pin[k])
                (Path(tmp) / "line").write_text(row[0] + "\n")
                R.main(["shapes", str(Path(tmp) / "line"), *own[1:], *files, str(o)])
            elif kind == "truew":
                R.main(["truew", *own, *files, str(o)])
            else:
                bound, mine, root, lst, tilt, events = own[:6]
                five = OLD["five"]
                if new:
                    five = Path(tmp) / "five", hashlib.sha256((Path(tmp) / "five").read_bytes()).hexdigest()
                I.PIN["grades"], I.TILT_COMMITTED = five[1], tilt_new if new else keep_tilt
                I.main([bound, mine, root, lst, tilt, str(five[0]), *files, events, str(o)])
        raw = o.read_bytes()
        return json.loads(raw), hashlib.sha256(raw).hexdigest()

    keep_grades, keep_tilt = I.PIN["grades"], I.TILT_COMMITTED
    with tempfile.TemporaryDirectory(dir=outf) as tmp:
        try:
            R.priors = once
            if kind == "ibu":
                (Path(tmp) / "five").write_text(json.dumps(nf))
            before, sha = go(old_pin, old_files, False, tmp)
            exact = True
            if kind == "first":
                agrees_with_the_first_reading(before, json.loads(read(own[0], RESULT)))
            else:
                path, want = own[6:8] if kind == "ibu" else OLD[kind]
                raw = read(path, want)
                exact = sha == want
                d = None if exact else differs(json.loads(raw), before, may=set(), rel=1e-9)
                stop(d is None, f"with the old covariance the old result doesn't come back: {d}")
            after, _ = go(new_pin, new_files, True, tmp)
        finally:
            R.priors = priors
            R.PIN.update(old_pin)
            I.PIN["grades"], I.TILT_COMMITTED = keep_grades, keep_tilt
    d = differs(before, after)
    if kind == "ibu":                                            # sentences 0 to 2 are about the missing fractions, not about flags
        d = d or differs(*({k: v for k, v in x["sentences"].items() if k in "012"} for x in (before, after)))
    stop(d is None, f"something that doesn't depend on the uncertainty changed: {d}")
    g0, g1 = grades(before), grades(after)
    stop(g0 and set(g0) == set(g1) and all(g0[k]["chi2"] != g1[k]["chi2"] for k in g0), "a grade is missing, or is exactly the old one")
    short = lambda g: {k: g[k] for k in ("chi2", "p", "largest_abs_z", "cells_beyond_2")} | {"exceeds": bool(g["cells_beyond_2"] or g["p"] < 0.01)}  # noqa: E731
    table = {k: {"old": short(g0[k]), "new": short(g1[k])} for k in g0}
    me = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    other = {k: {"old": before[k], "new": after[k]} for k in before if k in MAY and before[k] != after[k]}
    change = {"program_sha256": me, "kind": kind, "old_covariance": old_pin, "new_covariance": new_pin, "old_result_came_back": "bit for bit" if exact and kind != "first" else "within 1e-6 of tier3-design's" if kind == "first" else "within 1e-9",
              "verdict_changes": [k for k in table if table[k]["old"]["exceeds"] != table[k]["new"]["exceeds"]], "grades": table, "other_changes": other}
    for path, body in zip(targets, ({"wrapper_sha256": me, "new_covariance": new_pin} | after, change)):
        raw = (json.dumps(body, indent=1, allow_nan=False) + "\n").encode()
        with open(path, "xb") as fh:
            fh.write(raw)
        print("written:", path, hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
