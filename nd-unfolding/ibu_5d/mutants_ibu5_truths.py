#!/usr/bin/env python3
"""Plants one fault at a time in ibu5_truths.py and runs its tests; every fault must be noticed.   python3 -B mutants_ibu5_truths.py [FIRST LAST]"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAULTS = [
    ("the finest grid whatever was chosen", "self.grids[chosen]", 'self.grids["fine"]'),
    ("another grid for the measured values", "self.grid, self.grid, y, template)", 'self.grid, self.grids["fine"], y, template)'),
    ("the background isn't subtracted", "self.grid, y, template)", "self.grid, y, 0 * template)"),
    ("the sixteen regions among the bins", "[:self.bins], \"xtrue_flat\"", ", \"xtrue_flat\""),
    ("the empty bins of the fine grid", "np.bincount(self.grid[0], weights=s.u_fine, minlength=self.grid[1]) <= 0", "s.u_fine <= 0"),
    ("a failed closure accepted", "if not out[\"closes\"] <= M.CLOSES:", "if False:"),
    ("zero bins accepted", " or not (out[\"ibu\"] > 0).all()", ""),
    ("with fluctuations", "self.build(r, seed, True, \"half\")", "self.build(r, seed, False, \"half\")"),
    ("a quarter of the simulation", "self.build(r, seed, True, \"half\")", "self.build(r, seed, True, \"quarter\")"),
    ("the wrong half unfolds", "exp, self.is_b(seed))", "exp, ~self.is_b(seed))"),
    ("the full truth from half of the events", "R.full_half(len(self.d[\"w_truth\"]), self.d[\"w_truth\"], self.d[\"w_reco\"])", "R.full_half(len(self.d[\"w_truth\"]), self.d[\"w_truth\"], 0.5 * self.d[\"w_reco\"])"),
    ("the tilt from its own file", "T.PRIOR if n == T.TILT else n", "\"gibuu_cv\" if n == T.TILT else n"),
    ("no tilt", "given[n], n == T.TILT)", "given[n], False)"),
    ("one split for all", "n == T.TILT), HALVES[n])", "n == T.TILT), 2170000)"),
    ("other rules accepted", "found[0][:3] != (M.RULES,", "found[0][:3] != (found[0][0],"),
    ("another program accepted", "T.file_sha(Path(__file__).resolve()), T.EVENTS[\"v2\"]):", "found[0][1], T.EVENTS[\"v2\"]):"),
    ("another event file accepted", "T.file_sha(Path(__file__).resolve()), T.EVENTS[\"v2\"]):", "T.file_sha(Path(__file__).resolve()), found[0][2]):"),
    ("two lines accepted", "if len(found) != 1 or found", "if not found or found"),
    ("another choice accepted", "T.pinned(choice, found[0][3])", "choice"),
    ("a choice of another program", "(rec.get(\"code_sha256\") or {}).get(\"nd-unfolding/ibu_5d/ibu5_grid.py\")) !=", "GRID_PROGRAM) !="),
    ("a choice under other rules", "rec.get(\"rules\"), (rec", "M.RULES, (rec"),
    ("another kind of file as the choice", "(rec.get(\"schema\"), rec", "(\"ibu5-grid-choose/1\", rec"),
    ("no grid is a grid", "if rec[\"chosen\"] not in M.GRIDS:", "if False:"),
    ("the programs' sums aren't checked", "        T.pinned(T.REPO / rel, sha)\n", "        pass\n"),
    ("an older closure file accepted", "(meta.get(\"closure\"), meta", "(True, meta"),
    ("another ratio file accepted", "meta.get(\"ratio_sha256\"), meta", "G.CLOSURE_RATIO[1], meta"),
    ("other iterations accepted", "meta.get(\"iters\"), meta", "T.PRIMARY, meta"),
    ("another event file in OmniFold's record", "meta.get(\"input_npz_sha256\")) !=", "T.EVENTS[\"v2\"]) !="),
    ("OmniFold's result and truth swapped", "return np.asarray(got), np.asarray(true)", "return np.asarray(true), np.asarray(got)"),
    ("upside down", "np.log(both(theirs[n]) / both(ibu[n]))", "np.log(both(ibu[n]) / both(theirs[n]))"),
    ("a difference for the logarithm", "np.log(both(theirs[n]) / both(truth[n]))", "(both(theirs[n]) / both(truth[n]) - 1)"),
    ("IBU over OmniFold's truth", "np.log(both(ibu[n]) / both(truth[n]))", "np.log(both(ibu[n]) / both(theirs[n]))"),
    ("the last bin missing in the total", "np.append(x, x.sum())", "np.append(x, x[:-1].sum())"),
    ("the total in the size over the bins", "np.mean(v[:-1] ** 2)", "np.mean(v ** 2)"),
    ("the largest without the sign's absolute value", "np.max(np.abs(v[:-1]))", "np.max(v[:-1])"),
    ("the range without the last truth", "np.array([r[\"omnifold_over_ibu\"] for r in rows.values()])", "np.array([r[\"omnifold_over_ibu\"] for r in rows.values()][:-1])"),
    ("the range of another ratio", "np.array([r[\"omnifold_over_ibu\"] for", "np.array([r[\"omnifold_over_truth\"] for"),
    ("the range's ends swapped", "\"lowest\": split(every.min(0))", "\"lowest\": split(every.max(0))"),
    ("the lower end doesn't count", "np.asarray(low[\"bins\"]) <= delta", "np.asarray(low[\"bins\"]) < delta"),
    ("the upper end isn't looked at", " & (delta <= np.asarray(high[\"bins\"]))", ""),
    ("the total only from above", "low[\"total\"] <= total <= high", "total <= high"),
    ("our file of another program", "meta.get(\"code_sha256\"), meta.get(\"grid\")", "code(), meta.get(\"grid\")"),
    ("our file in another grid", "meta.get(\"grid\"), meta.get(\"choice\")) !=", "chosen, meta.get(\"choice\")) !="),
    ("other simulated data accepted", "if v == \"not equal\"]:", "if False]:"),
    ("the data's sums aren't compared", ", f\"{n}, data\": T.agree(mine[f\"{n}__sums\"], sums)}", "}"),
    ("OmniFold's truth for its result", "np.asarray(files[n][0], float)", "np.asarray(files[n][1], float)"),
    ("a run over its own output", "if a.out.exists():", "if False:"),
]


def main(argv):
    program, first, last = (HERE / "ibu5_truths.py").read_text(), *(int(x) for x in (argv or (1, len(FAULTS))))
    missed, n = [], 0
    for i, (name, old, new) in enumerate(FAULTS, 1):
        if program.count(old) != 1:
            raise SystemExit(f"{i} {name}: its place is there {program.count(old)} times")
        if not first <= i <= last:
            continue
        n += 1
        # the changed text runs under the program's own name and path; the files on disk stay as they are
        start = ("import sys, types, unittest; from pathlib import Path; here = Path(sys.argv[1]); sys.path.insert(0, str(here)); m = types.ModuleType('ibu5_truths'); "
                 "m.__file__ = str(here / 'ibu5_truths.py'); sys.modules['ibu5_truths'] = m; exec(compile(sys.stdin.read(), m.__file__, 'exec'), m.__dict__); "
                 "import test_ibu5_truths; unittest.main(module=test_ibu5_truths, argv=['x', '-f'])")
        r = subprocess.run([sys.executable, "-B", "-c", start, str(HERE)], input=program.replace(old, new), capture_output=True, text=True, timeout=300)
        failed = [x.split()[1] for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))]
        print(f"{i:3d} {'noticed' if failed else 'NOT NOTICED'}  {name}: {' '.join(failed)}{'' if failed or not r.returncode else r.stderr[-300:]}", flush=True)
        if not failed:
            missed.append(name)
    print(f"{n} planted, {len(missed)} not noticed: {missed}")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
