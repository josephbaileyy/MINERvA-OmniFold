#!/usr/bin/env python3
"""Plants one fault at a time in ibu5_read.py and runs its tests; every fault must be noticed.   python3 -B mutants_ibu5_read.py [FIRST LAST]"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAULTS = [
    ('another flux row for the shifted MINOS energy', 'side = side * up[OWN][:, None]', 'side = side * up[PUBLISHED][:, None]'),
    ('no flux factor', 'if up is not None:', 'if False:'),
    ('the flux factor for every shifted run', 'if name.startswith(f"lat_{c.sa.MINOS}_")', 'if name.startswith("lat_")'),
    ("the other direction's flux factor", 'up[int(name[-1])]', 'up[1 - int(name[-1])]'),
    ('our own rows', 'np.add.at(out, PUBLISHED, side)', 'np.add.at(out, OWN, side)'),
    ('the common factor for every run', 'rows.append(value * factor)', 'rows.append(value * f["scale"])'),
    ('no factor for the variations', 'rows.append(value * factor)', 'rows.append(value)'),
    ('no factor for the central value', 'central["values"] * scale', 'central["values"]'),
    ('no factor for the replicas', 'np.array([reps[b] for b in numbers]) * scale', 'np.array([reps[b] for b in numbers])'),
    ('the periods with the factor', 'np.array([x[listed[f"5b_{P}"]]["values"] for P in D.PERIODS])', 'np.array([x[listed[f"5b_{P}"]]["values"] for P in D.PERIODS]) * scale'),
    ("the replicas in the archives' order", 'numbers = sorted(reps)', 'numbers = sorted(reps, key=str)'),
    ('the detector weights with their own factor', 'if name.startswith("S1_") else scale', 'if name.startswith("S1_") else scale ** 2'),
    ("the common factor from our result's file only", 'kept["x"][kept["tag"] + name[2:]]', '(ours["central"] / scale)'),
    ("other files than our result's", 'if not np.array_equal(a[k], ours[k]):', 'if False:'),
    ("a run's checks aren't made", '    c.check_run(name, rec, row, want, b)\n', '    pass\n'),
    ('any grid', 'rec["grid"], rec["choice_sha256"], rec', 'grid[0], rec["choice_sha256"], rec'),
    ('any choice', 'rec["grid"], rec["choice_sha256"], rec', 'rec["grid"], grid[1], rec'),
    ('any number of iterations', 'rec["iterations"]) != (', '5) != ('),
    ('any program', 'if (rec["schema"], rec["run"]', 'if ("ibu-5d/1", rec["run"]'),
    ('any name in the record', 'if (rec["schema"], rec["run"]', 'if (rec["schema"], name'),
    ('an unpaired replica', 'if b is not None and rec["replica"].get("paired_with_five_variables") is not True:', 'if False:'),
    ("another file than the record's", 'if sha(raw) != rec["weights"]["sha256"]:', 'if False:'),
    ("values that aren't the record's", 'if (meta["run"], meta["values_sha256"]) != (name, rec["w_sha256"]) or', 'if False and'),
    ('a failed variation', '            if row["state"] != "PASS":\n', '            if False:\n'),
    ('a missing variation', '    if set(x) != set(want):', '    if False:'),
    ("a run that isn't listed", 'if name in x or name not in want:', 'if name in x:'),
    ('a replica with another rounding number', 'if m and int(m[2]) != 100 + b or', 'if False or'),
    ('a failed replica stops everything', 'if row["state"] != "PASS" and m:', 'if False:'),
    ('no central value', '    if central is None or not reps:', '    if False:'),
    ('factors of another file', 'if json.loads(str(f["meta"]))["ours"] != doc["ours"]["sha256"] or', 'if'),
    ('another schema', '    if doc["schema"] != "ibu5-inputs/1":', '    if False:'),
    ("the parts aren't compared with the values", 'if np.max(np.abs(reported(got["side"], cells) / got["values"] - 1)) > 1e-12:', 'if False:'),
    ("REF-G1-139's control nearly equal", 'not np.array_equal(theirs["F_fold"][meta["ks"].index(5)], central["own_grid_regions"])', 'not np.allclose(theirs["F_fold"][meta["ks"].index(5)], central["own_grid_regions"])'),
    ("REF-G1-139's control with four iterations", 'meta["ks"].index(5)', 'meta["ks"].index(4)'),
    ("REF-G1-139's control with another of its files", 'if meta["unit"] != CENTRAL or not', 'if not'),
    ('Tune v1 nearly equal', 'if not np.array_equal(x["ms139_tune_v1"]["values"], central["values"]):', 'if not np.allclose(x["ms139_tune_v1"]["values"], central["values"], atol=0):'),
    ('equal replicas', '    if len(np.unique(out["replicas"], axis=0)) != len(numbers):', '    if False:'),
    ('made-up numbers called real', '"status": json.loads(str(ours["meta"]))["status"],', '"status": "REAL",'),
    ("any file as IBU's", 'or two_["meta"].get("result") != RESULT:', 'or False:'),
    ("IBU in another grid's choice", '            or two_["meta"].get("choice") != a.choice[1]:', '            or False:'),
    ('known truths in another grid', 'truths.get("grid")) != (RULES', 'choice.get("chosen")) != (RULES'),
    ('other rules', 'if (choice.get("rules"), truths', 'if (RULES, truths'),
    ('replicas that only one side has', 'one_ |= {k: one_[k][keep] for k in ("replicas", "seeds")}', 'pass'),
    ('the smaller pull', '"bins": max(', '"bins": min('),
    ('the smaller pull of the total', '{"total": max(', '{"total": min('),
    ('another reading program accepted', '!= DIFF205:', '!= DIFF205 and False:'),
    ('the number of bins of another grid', '"3x3x3": 6048', '"3x3x3": 1792'),
    ("the prepared file isn't compared", 'if old["code_sha256"] != code or old["inputs_sha256"] != doc["inputs_sha256"] or', 'if'),
    ('larger for smaller', "'larger' if d > 0 else 'smaller'", "'larger' if d < 0 else 'smaller'"),
    ("the interval's lower end isn't looked at", 'if max(abs(lo), abs(hi)) > D.SMALL else', 'if max(-lo, 0) > D.SMALL else'),
    ('outcome 4 names what is small, too', 'name = o["found"] if n == 3 else [k for k in o["found"] if not o["small"][k]]', 'name = o["found"]'),
    ('nothing on the other quantity', '    if joint and len(name) == 1:', '    if False:'),
    ("too weak isn't said", '." if o["small"][other] else', '." if True else'),
    ('the pull of the wrong quantity', "m['total' if k == 'total' else 'bins']:.2f} times our uncertainty in", "m['bins' if k == 'total' else 'total']:.2f} times our uncertainty in"),
    ('no pull', '    if o["outcome"] >= 3:\n        name', '    if o["outcome"] >= 5:\n        name'),
    ('nothing on the run periods', '    if (per["outcome"], per["found"]) != (o["outcome"], o["found"]):', '    if False:'),
    ('nothing on the starting shape', '    if only:\n', '    if False:\n'),
    ('any number of bins in the text', 'if len(single) <= 3 else', 'if True else'),
    ('nothing on chance', 'for k in p["small_can_hardly_be_reached"]:', 'for k in ():'),
    ('nothing on few replicas', '    if not joint:\n        out.append', '    if False:\n        out.append'),
    ("the limits of the range don't count", '<= delta[:-1]) & (delta[:-1] <=', '< delta[:-1]) & (delta[:-1] <'),
    ("the total's range is the bins'", 'lo["total"] <= delta[-1] <= hi["total"]', 'lo["bins"][0] <= delta[-1] <= hi["bins"][0]'),
    ('the rows with other edges', '!= (c.OWN_PT[i], c.OWN_PT[i + 1])]', '== (c.OWN_PT[i], c.OWN_PT[i + 1])]'),
    ("a bin's place", 'i, k = divmod(cell, c.PZ.size - 1)', 'i, k = divmod(cell, c.PZ.size)'),
    ('the result on the screen', 'print(f"READ: the outcome is in', 'print(f"READ: {delta[-1]:.3f} the outcome is in'),
]


def main(argv):
    program, first, last = (HERE / "ibu5_read.py").read_text(), *(int(x) for x in (argv or (1, len(FAULTS))))
    missed, n = [], 0
    for i, (name, old, new) in enumerate(FAULTS, 1):
        if program.count(old) != 1:
            raise SystemExit(f"{i} {name}: its place is there {program.count(old)} times")
        if not first <= i <= last:
            continue
        n += 1
        # the changed text runs under the program's own name and path; the files on disk stay as they are
        start = ("import sys, types, unittest; from pathlib import Path; here = Path(sys.argv[1]); sys.path.insert(0, str(here)); m = types.ModuleType('ibu5_read'); "
                 "m.__file__ = str(here / 'ibu5_read.py'); sys.modules['ibu5_read'] = m; exec(compile(sys.stdin.read(), m.__file__, 'exec'), m.__dict__); "
                 "import test_ibu5_read; unittest.main(module=test_ibu5_read, argv=['x', '-f'])")
        r = subprocess.run([sys.executable, "-B", "-c", start, str(HERE)], input=program.replace(old, new), capture_output=True, text=True, timeout=300)
        failed = [x.split()[1] for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))]
        print(f"{i:3d} {'noticed' if failed else 'NOT NOTICED'}  {name}: {' '.join(failed)}{'' if failed or not r.returncode else r.stderr[-300:]}", flush=True)
        if not failed:
            missed.append(name)
    print(f"{n} planted, {len(missed)} not noticed: {missed}")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
