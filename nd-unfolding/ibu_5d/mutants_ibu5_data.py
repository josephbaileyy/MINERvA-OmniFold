#!/usr/bin/env python3
"""Plants one fault at a time in ibu5_data.py and runs its tests; every fault must be noticed.   python3 -B mutants_ibu5_data.py [FIRST LAST]"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAULTS = [
    ("the grid program's sum isn't checked", 'need(T.file_sha(HERE / "ibu5_grid.py") == GRID_PROGRAM, "ibu5_grid.py isn\'t the one that chose the grid")', 'pass'),
    ('a choice under other rules', 'rec.get("rules"), (rec', 'M.RULES, (rec'),
    ('a choice by another program', '(rec.get("code_sha256") or {}).get("nd-unfolding/ibu_5d/ibu5_grid.py")) ==', 'GRID_PROGRAM) =='),
    ('any schema of the choice', 'need((rec.get("schema"),', 'need(("ibu5-grid-choose/1",'),
    ('every reconstructed event counted as known', 'int(w.known_rows.size)', 'int(np.sum(w.rflat >= 0))'),
    ("the background's number for the data's", '"data": int(len(exp["obs"]))', '"data": int(len(exp["tmpl"]))'),
    ('zero values accepted', 'np.isfinite(values).all() and np.all(values > 0)', 'np.isfinite(values).all() or True'),
    ('the completeness of the draw', '(events, real(b.every, events, complete))', '(events, real(b.every, events, _))'),
    ('the unfolded events are the start', '(events, real(b.every, events, complete))', '(s.u_fine, real(b.every, events, complete))'),
    ("our own pT rows instead of MINERvA's", 'np.add.at(out, PUBLISHED, side', 'np.add.at(out, OWN, side'),
    ('the parts shared by width, not by events', 'share = np.divide(parts, have, out=np.zeros_like(parts), where=have > 0)', 'share = np.repeat(np.diff(SIDE) / np.diff(np.asarray(common.OUR_PT, float))[OWN], self.per_row)'),
    ('the events shared by their number, not their weight', 'weights=np.asarray(w_truth, float)[self.used], minlength=self.fine_of_part.size)', 'weights=None, minlength=self.fine_of_part.size) * (u_fine.sum() / self.used.size)'),
    ('densities instead of integrals', '((x * self.volume)[self.fine_of_part]', '(x[self.fine_of_part]'),
    ('lost parts accepted', '"pass": lost <= SAME}', '"pass": True}'),
    ('an event outside its own row accepted', 'np.array_equal(OWN[np.maximum(row, 0)], fine // self.per_row)', 'True'),
    ('the regions of the start', '"regions": w.U @ x}', '"regions": w.U @ ibu1.extract(b.every, s.u_fine, complete)}'),
    ("the parts aren't kept", '"values": values, "side": side, "regions"', '"values": values, "regions"'),
    ("the reported bins from the parts' start", 'values = b.reported(side)', 'values = b.reported(np.roll(side, 1))'),
    ('the closure without the shares', 'off = float(np.max(np.abs(start(solve(', 'off = 0 * float(np.max(np.abs(start(solve('),
    ('no grid chosen, and it goes on', 'need(rec.get("chosen") in M.GRIDS, "no grid passed, so nothing runs on the measured data")', 'pass'),
    ('always the finest grid', 'M.grids(lib.s1)[grid], M', 'M.grids(lib.s1)["fine"], M'),
    ('completeness from the drawn weights', 'R.completeness_truth(w, half, exp)', 'M.Sums(w, half).u_fine'),
    ('the background subtracted', 'ibu1.n_variants(w, exp)["fold"]', 'ibu1.n_variants(w, exp)["sub"]'),
    ('no background', 'b.grid, b.grid, y, background, complete)', 'b.grid, b.grid, y, 0 * background, complete)'),
    ('the closure without the known part', 'minlength=w.n_fine) + s.known\n', 'minlength=w.n_fine)\n'),
    ('a failed closure accepted', '"pass": off <= M.CLOSES}', '"pass": True}'),
    ('empty bins counted in the fine grid', '"true bins without simulated events": int(np.sum(prior <= 0))', '"true bins without simulated events": int(np.sum(s.u_fine <= 0))'),
    ('the arrays with every run', '    if everything:\n', '    if True:\n'),
    ('the unfolded events are the simulated ones', 'unfolded = into(events)', 'unfolded = into(s.u_fine)'),
    ('the prediction from the start', 'weights=s.w * ratio[at[s.fine]]', 'weights=s.w'),
    ('the prediction without the known part', 'minlength=n) + into(s.known) + into(background)', 'minlength=n) + into(background)'),
    ('the prediction without the background', 'into(s.known) + into(background)\n', 'into(s.known)\n'),
    ('the known part is the background', '"known": into(s.known), "predicted"', '"known": into(background), "predicted"'),
    ('the background array is the data', '"background": into(background), "known"', '"background": into(y), "known"'),
    ("the start isn't the simulated truth", '"simulated": prior, "unfolded"', '"simulated": 2 * prior, "unfolded"'),
    ('the empty bins are the filled ones', '"empty": np.flatnonzero(prior <= 0)', '"empty": np.flatnonzero(prior > 0)'),
    ('the own grid for the measured values too', 'solve(b, s, b.own, b.fine, y', 'solve(b, s, b.own, b.own, y'),
    ('the control in the chosen grid', 'solve(b, s, b.own, b.fine, y', 'solve(b, s, b.grid, b.grid, y'),
    ("the axes' edges in another order", 'zip(fv.FIVE, w.edges)', 'zip(fv.FIVE[::-1], w.edges)'),
    ('a failed run stored', 'if not all(c["pass"] for c in record["controls"].values()):', 'if False:'),
    ('no arrays with the central value', 'name == CENTRAL)', 'False)'),
    ("the choice isn't recorded", '"choice_sha256": grid[1]', '"choice_sha256": None'),
    ("the replica isn't recorded", 'r | {"replica": replica}', 'r'),
    ('fewer observables accepted', 'need(importlib.import_module("chosen_variables").file_variables(Path(fv.one_option(argv, "--npz"))) == fv.FIVE, "the event file hasn\'t all five observables")', 'pass'),
    ('a rounding step accepted', 'all(x.rpartition("=")[2] == "-:-" for x in argv if x.startswith("--pairs"))', 'True'),
    ("only the replica's number checked", 'x.rpartition("=")[2] == "-:-"', 'x.rpartition("=")[2].startswith("-:")'),
    ('a joined --universes accepted', 'need("--universes" in argv or not any(x.startswith("--universes") for x in argv)', 'need(True'),
    ('other variables named', 'need(tuple(a.variables.split(",")) == fv.FIVE, "only all five observables")', 'pass'),
    ('a wrong number of events accepted', '{"n": n, "pass": n == a.rows}', '{"n": n, "pass": True}'),
    ("the bank's sums aren't recorded", 'grid, ibu2.bank_sums(argv))', 'grid, None)'),
    ('the rounding seed in the name', 'f"data_b{b}_j{100 + b}"', 'f"data_b{b}_j{b}"'),
    ('the central value for every replica', 's["paired"].replica(s["exp"], b, s["rows"]) if b', 's["paired"].replica(s["exp"], b, s["rows"])[::1] and (s["exp"], {}) if b'),
    ('replica b + 1', 's["paired"].replica(s["exp"], b, s["rows"])', 's["paired"].replica(s["exp"], b + 1, s["rows"])'),
    ("the replica's number isn't in the arguments", '.replace("{B}:{J}", f"{b}:{100 + b}" if b else "-:-")', ''),
    ('the draws for two observables', 'range(5))', 'range(2))'),
    ('replica 0 allowed', 'need(1 <= first <= last', 'need(0 <= first <= last'),
    ('no central value', '([0] if first == 1 else [])', '[]'),
    ('the central value in every part', '([0] if first == 1 else [])', '[0]'),
    ('a failed replica gives exit 0', 'return int(good != len(todo))', 'return 0'),
    ('the memory folder stays', '        shutil.rmtree(base)\n', '        pass\n'),
    ('the central value is called a replica', '"replica" if name != CENTRAL else CENTRAL, state', '"replica", state'),
]


def main(argv):
    program, first, last = (HERE / "ibu5_data.py").read_text(), *(int(x) for x in (argv or (1, len(FAULTS))))
    missed, n = [], 0
    for i, (name, old, new) in enumerate(FAULTS, 1):
        if program.count(old) != 1:
            raise SystemExit(f"{i} {name}: its place is there {program.count(old)} times")
        if not first <= i <= last:
            continue
        n += 1
        # the changed text runs under the program's own name and path; the files on disk stay as they are
        start = ("import sys, types, unittest; from pathlib import Path; here = Path(sys.argv[1]); sys.path.insert(0, str(here)); m = types.ModuleType('ibu5_data'); "
                 "m.__file__ = str(here / 'ibu5_data.py'); sys.modules['ibu5_data'] = m; exec(compile(sys.stdin.read(), m.__file__, 'exec'), m.__dict__); "
                 "import test_ibu5_data; unittest.main(module=test_ibu5_data, argv=['x', '-f'])")
        r = subprocess.run([sys.executable, "-B", "-c", start, str(HERE)], input=program.replace(old, new), capture_output=True, text=True, timeout=300)
        failed = [x.split()[1] for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))]
        print(f"{i:3d} {'noticed' if failed else 'NOT NOTICED'}  {name}: {' '.join(failed)}{'' if failed or not r.returncode else r.stderr[-300:]}", flush=True)
        if not failed:
            missed.append(name)
    print(f"{n} planted, {len(missed)} not noticed: {missed}")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
