#!/usr/bin/env python3
"""Plants one fault at a time in ibu5_grid.py and runs its tests; every fault must be noticed.   python3 -B mutants_ibu5_grid.py [FIRST LAST]"""
import subprocess
import sys
from pathlib import Path
from unittest import mock  # noqa: F401  (the tests need it, too)

HERE = Path(__file__).resolve().parent
FAULTS = [
    ("measured values keep the fine bins", "did.Pairs(rmap[s.reco], s.fine,", "did.Pairs(s.reco, s.fine,"),
    ("events outside the grid forgotten", "seen(s.known) + seen(background)", "seen(background)"),
    ("background forgotten", "seen(s.known) + seen(background)", "seen(s.known)"),
    ("four iterations", "N, K, LIMIT, CLOSES = 20, 5,", "N, K, LIMIT, CLOSES = 20, 4,"),
    ("background subtracted", '["fold"]', '["sub"]'),
    ("the quarter's unfolding with the half's sums", "s = Sums(w, self.quarter(exp, seed))", "self.quarter(exp, seed)"),
    ("another quarter", "+ 7777)]", "+ 7778)]"),
    ("the quarter's weights unchecked and wrong", 'return ibu1.Half(rows, exp["w_truth"], exp["w_reco"])', 'return ibu1.Half(rows, exp["w_truth"], exp["w_truth"])'),
    ("fluctuations in all", 'seed, kind != "with",', "seed, False,"),
    ("fluctuations in none", 'seed, kind != "with",', "seed, True,"),
    ("a bin's volume left out", "out[np.arange(cells.size), cells] = volume[cells]", "out[np.arange(cells.size), cells] = 1"),
    ("the next muon bin", "out[np.arange(cells.size), cells] =", "out[np.arange(cells.size), np.roll(cells, 1)] ="),
    ("the 3x3x3 grid has the other edges", '"3x3x3": s1.coarse_map({**s1.J_EDGES', '"3x3x3": s1.coarse_map({**s1.H2_EDGES'),
    ("pT x p-parallel in the regions' edges", '"q3", "W")}\n    return', '"q3", "W")}\n    muon = {}\n    one = s1.H2_EDGES\n    return'),
    ("the closure isn't asked", 'if not out["closes"] <= CLOSES or', "if"),
    ("the closure is measured in one grid only", "for g in self.grids.values()))", "for g in ()) if False else 0)"),
    ("the comparison with ibu1 isn't asked", ' or not out.get("same_ibu", True)', ""),
    ("REF-G1's grid with this grid's measured bins", "unfold(w, s, self.own, fine, y, template)", "unfold(w, s, self.own, self.own, y, template)"),
    ("without the shift from the simulation's size", ' + get(f"{name}__quarter") - get(f"{name}__without")', ""),
    ("quarter minus half upside down", 'get(f"{name}__quarter") - get(f"{name}__without")', 'get(f"{name}__without") - get(f"{name}__quarter")'),
    ("the pull keeps its statistical part", " - np.mean(shift.var(0, ddof=1) / n / u ** 2)", ""),
    ("the statistical part not over 20", "shift.var(0, ddof=1) / n / u", "shift.var(0, ddof=1) / u"),
    ("the muon grid's scatter stays in", " - muon.var(0, ddof=1)", ""),
    ("the scatter with 20 in place of 19", "full.var(0, ddof=1)", "full.var(0)"),
    ("the scatter counted without its square", "np.sqrt(max(pull, 0) + max(scatter, 0))", "np.sqrt(max(pull, 0)) + np.sqrt(max(scatter, 0))"),
    ("a negative part helps the other", "max(pull, 0) + max(scatter, 0)", "max(pull + scatter, 0)"),
    ("a wider limit", "LIMIT, CLOSES = 20, 5, 0.32", "LIMIT, CLOSES = 20, 5, 0.33"),
    ("a narrower limit", "LIMIT, CLOSES = 20, 5, 0.32", "LIMIT, CLOSES = 20, 5, 0.31"),
    ("one truth is enough", 'all(v["value"] <= LIMIT for v in row.values())', 'all(v["value"] <= LIMIT for k, v in row.items() if "gibuu" in k)'),
    ("the total isn't judged", 'all(v["value"] <= LIMIT for v in row.values())', 'all(v["value"] <= LIMIT for k, v in row.items() if "total" not in k)'),
    ("the coarsest that passes", "next((g for g in GRIDS if", "next((g for g in GRIDS[::-1] if"),
    ("the total's uncertainty like independent bins", 's @ np.array(view["correlation"], float) @ s', "s @ s"),
    ("absolute uncertainties", '"u": s / f,', '"u": s,'),
    ("divided by the result without the added events", 'np.array(view[k], float) for k in ("f_B", "sigma")', 'np.array(view[k], float) for k in ("g_B", "sigma")'),
    ("the regions in the total", 'lambda v: v[:n].sum(keepdims=True)', 'lambda v: v.sum(keepdims=True)'),
    ("other programs' sums aren't checked", "return T.code() |", "return T.CODE |"),
    ("not over the truth", 'sums(e[key]) / sums(e["truth"])', "sums(e[key])"),
    ("no line needed", "    allowed(a.bound)\n", ""),
    ("a line for another program", ", T.file_sha(Path(__file__).resolve()), T.EVENTS", ", found[0].groups()[1], T.EVENTS"),
    ("two lines accepted", "if len(found) != 1 or", "if not found or"),
    ("an experiment made again", "if there := [p.name for p in names.values() if p.exists()]:", "if there := []:"),
    ("the seeds of the other truth", "seed = TRUTHS[a.truth] + e - 1", "seed = TRUTHS['gibuu_cv'] + e - 1"),
    ("files of another experiment accepted", 'meta.get("experiment"), meta.get("seed"),', "e, base + e - 1,"),
    ("files of another program accepted", 'meta.get("code_sha256")) !=', "want) !="),
    ("describe without the choice's sum", "T.pinned(a.choice, a.choice_sha256).read_text()", "a.choice.read_text()"),
    ("a choice from other files", 'choice.get("files") != sums or', ""),
    ("the choice also prints the distance from the truth", "rec = judge(runs, ours)\n", 'rec = judge(runs, ours) | {"d": describe(runs, ours, None)}\n'),
]


def main(argv):
    program, first, last = (HERE / "ibu5_grid.py").read_text(), *(int(x) for x in (argv or (1, len(FAULTS))))
    missed, n = [], 0
    for i, (name, old, new) in enumerate(FAULTS, 1):
        if program.count(old) != 1:
            raise SystemExit(f"{i} {name}: its place is there {program.count(old)} times")
        if not first <= i <= last:
            continue
        n += 1
        # the changed text runs under the program's own name and path; the files on disk stay as they are
        start = ("import sys, types, unittest; from pathlib import Path; here = Path(sys.argv[1]); sys.path.insert(0, str(here)); m = types.ModuleType('ibu5_grid'); "
                 "m.__file__ = str(here / 'ibu5_grid.py'); sys.modules['ibu5_grid'] = m; exec(compile(sys.stdin.read(), m.__file__, 'exec'), m.__dict__); "
                 "import test_ibu5_grid; unittest.main(module=test_ibu5_grid, argv=['x', '-f'])")
        r = subprocess.run([sys.executable, "-B", "-c", start, str(HERE)], input=program.replace(old, new), capture_output=True, text=True, timeout=300)
        failed = [x.split()[1] for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))]
        print(f"{i:3d} {'noticed' if failed else 'NOT NOTICED'}  {name}: {' '.join(failed)}{'' if failed or not r.returncode else r.stderr[-300:]}", flush=True)
        if not failed:
            missed.append(name)
    print(f"{n} planted, {len(missed)} not noticed: {missed}")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
