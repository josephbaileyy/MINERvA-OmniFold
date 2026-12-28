"""Planted faults in generator_ratio.py: each must make its tests fail. python3 -B mutants_ratio.py <empty scratch folder>, where pytest is.
Tracked files stay as they are."""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = "generator_ratio.py"
MUTS = {
    "1 the plain average": ("(w * r)[others], n), total", "r[others], n), np.bincount(bin_[others], minlength=n)"),
    "2 the selected weight": ('np.asarray(inputs["w_truth"], float)', 'np.asarray(inputs["w_reco"], float) ** 2'),
    "3 the events themselves are in the average": ("inside & grid, inside & without", "inside & (grid | without), inside & without"),
    "4 events that fail the true cuts count": ("covered[1] & passed", "covered[1]"),
    "5 pT and p_parallel swapped in the bin number": ("at[0] * (len(edges[1]) - 1) + at[1]", "at[1] * (len(edges[1]) - 1) + at[0]"),
    "6 the upper edge is outside": ("at[k][gen[:, k] == e[-1]] = len(e) - 2", "pass"),
    "7 an empty bin gives 0": ("out=np.ones(n)", "out=np.zeros(n)"),
    "8 empty bins aren't counted": ("int((total[bin_[these]] <= 0).sum())", "0"),
    "9 the given ratios are changed in place": ("out = r.copy()", "out = r"),
    "10 a ratio that is there already passes": ("if np.any(r[without] != 1):", "if False:"),
    "11 a ratio of zero passes": ("(r > 0).all()", "(r >= 0).all()"),
    "12 a ratio that isn't a number passes": ("np.isfinite(r).all() and (r > 0).all()", "not (r <= 0).any()"),
    "13 any set of variables": ("if tuple(variables) != MUON:", "if False:"),
    "14 the rule stays in place afterwards": ("        lib.prior_inputs = own\n", "        pass\n"),
    "15 unused or used twice passes": ("if len(facts) != 1:", "if False:"),
    "16 the filled ratios aren't used": ("r, f = fill(inputs, r)", "_, f = fill(inputs, r)"),
    "17 only q3 is looked at": ("gen[:, 2:] < -9000", "gen[:, 2:4] < -9000"),
    "18 a file with two variables passes": ("gen.shape[1] < 3 or not", "not"),
    "19 events outside the grid are in the average": ("inside & grid, inside & without", "inside & ~without, inside & without"),
    "20 only one more variable is looked at": ("covered[2:])", "covered[2:3])"),
    "21 a ratio outside the grid passes": ("if np.any(r[inside & ~grid] != 1):", "if False:"),
    "22 events outside the grid aren't counted": ("int(beyond.sum())", "0"),
    "23 their share is of all events": ("w[beyond].sum() / w[inside].sum()", "w[beyond].sum() / w.sum()"),
    "24 a missing list of edges passes": ("if len(edges) != gen.shape[1]:", "if False:"),
}


def one(name, change):
    repo = Path(sys.argv[1]).resolve() / name.split()[0]
    shutil.copytree(HERE, repo / "nd-unfolding/one_program", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(HERE.parent / "pv-ladder", repo / "nd-unfolding/pv-ladder", ignore=lambda d, n: [x for x in n if not x.endswith(".py")])
    for f in HERE.parent.glob("*.py"):
        shutil.copy(f, repo / "nd-unfolding")
    f = repo / "nd-unfolding/one_program" / P
    text = f.read_text()
    if change:
        assert text.count(change[0]) == 1, f"{name}: found {text.count(change[0])} times"
        f.write_text(text.replace(*change))
    r = subprocess.run([sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q", "-x", "test_generator_ratio.py"], cwd=f.parent, capture_output=True, text=True)
    shutil.rmtree(repo)
    return r.returncode, (r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]


def main():
    assert not any(Path(sys.argv[1]).iterdir()), "the scratch folder must be empty"
    rc, last = one("0", None)
    print(f"BASELINE rc {rc}: {last}", flush=True)
    if rc:
        return 1
    killed = 0
    for name, change in MUTS.items():
        rc, last = one(name, change)
        killed += rc == 1
        print(f"{'KILLED' if rc == 1 else 'MISSED'} {name}: {last}", flush=True)
    print(f"killed {killed} of {len(MUTS)}")
    return int(killed != len(MUTS))


if __name__ == "__main__":
    sys.exit(main())
