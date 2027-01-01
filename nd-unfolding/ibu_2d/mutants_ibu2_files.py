#!/usr/bin/env python3
"""Plants one fault at a time in a copy of ibu2_files.py and runs test_ibu2_files.py; every fault must be noticed.   python3 -B mutants_ibu2_files.py [-j N] [FIRST LAST]
0 is the untouched copy, which must pass."""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FAULTS = [("the paths stay relative", 'return {"path": str((base / d["path"]).resolve()), "sha256": d["sha256"]}', "return d"),
          ("OmniFold's central value", '"central": {"record": pin(out / "record.json", central[0]["record.json"]), "side": pin(out / "record.side.npz", central[0]["record.side.npz"])},', ""),
          ("OmniFold's archives", 'd |= {"parts": parts, ', 'd |= {'),
          ("OmniFold's archives as well", 'd |= {"parts": parts, ', 'd |= {"parts": d["parts"] + parts, '),
          ("OmniFold's scale factors", '"kind": "none", "matrix": None}}', '"kind": "none", "matrix": None}} if False else {"parts": parts, "central": {"record": pin(out / "record.json", central[0]["record.json"]), "side": pin(out / "record.side.npz", central[0]["record.side.npz"])}}'),
          ("the plan isn't named", '"rule": {"path": str(plan), "sha256": a.plan[1]}', '"rule": d["scale"]["rule"]'),
          ("a table without its archive", 'if not tables or {t.stem for t in tables} != {t.stem for t in folder.glob("part-*.tar")}:', "if not tables:"),
          ("an empty folder", "if not tables or {t.stem", "if {t.stem"),
          ("no central value, or two", "if len(central) != 1:", "if False:"),
          ("two central values", "if len(central) != 1:", "if not central:"),
          ("the folder is open", "mode=0o700", "mode=0o755"),
          ("other bins accepted", 'if not np.array_equal(bins, x["cells"]) or f.shape != x["central"].shape:', "if False:"),
          ("the list of bins not looked at", 'if not np.array_equal(bins, x["cells"]) or f.shape != x["central"].shape:', 'if f.shape != x["central"].shape:'),
          ("another central value accepted", "if not off <= SAME:", "if False:"),
          ("a central value that is no number accepted", "if not off <= SAME:", "if off > SAME:"),
          ("equal to the last bit only", "if not off <= SAME:", "if not off <= 0:"),
          ("the limit ten times wider", "if not off <= SAME:", "if not off <= 10 * SAME:"),
          ("only in one direction", 'np.max(np.abs(f / x["central"] - 1))', 'np.max(f / x["central"] - 1)'),
          ("a large difference is named", "if off < 1e-6 else", "if off < 1 else"),
          ("the covariance isn't made again", "if not off <= v.TOL:", "if False:"),
          ("run periods may be missing", 'if "periods" not in x:', "if False:"),
          ("the two covariances exchanged", "return x | both,", 'return x | {"V_without": both["V_with"], "V_with": both["V_without"]},'),
          ("always REAL", '"REAL" if d["status"] == "REAL" else "MADE UP"', '"REAL"'),
          ("a file twice", "if len(set(sums.values())) != 4:", "if False:"),
          ("the sides aren't compared", "v.together(A, B, a.replicas)", "pass"),
          ("REAL beside made up", "if status != other:", "if False:"),
          ("IBU with scale factors", 'if not np.array_equal(B["V_with"], B["V_without"]):', "if False:"),
          ("the two results exchanged", '(("A.npz", A, "muon only"), ("B.npz", B, "binned IBU"))', '(("A.npz", B, "muon only"), ("B.npz", A, "binned IBU"))'),
          ("the two names exchanged", '(("A.npz", A, "muon only"), ("B.npz", B, "binned IBU"))', '(("A.npz", A, "binned IBU"), ("B.npz", B, "muon only"))')]

FAULTS = [("ibu2_files.py", *f) for f in FAULTS]


def one(base, i):
    here = base / f"r{i}"
    shutil.copytree(base / "repo", here, copy_function=os.link)
    folder = here / HERE.relative_to(REPO)
    name = "the untouched programs"
    if i:
        program, name, old, new = FAULTS[i - 1]
        text = (HERE / program).read_text()
        if text.count(old) != 1:
            return i, f"its place is there {text.count(old)} times", name
        (folder / program).unlink()                                  # a link to the copy's file: replace it, don't write into it
        (folder / program).write_text(text.replace(old, new))
    r = subprocess.run([sys.executable, "-B", str(folder / "test_ibu2_files.py")], capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}, timeout=300)
    shutil.rmtree(here)
    good = (r.returncode != 0) == bool(i)
    return i, ("noticed" if i else "passes") if good else ("NOT NOTICED" if i else "FAILS"), name


def main(argv):
    n = int(argv.pop(argv.index("-j") + 1)) if "-j" in argv else 1
    span = [int(x) for x in argv if x != "-j"] or [0, len(FAULTS)]
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor(n) as pool:
        shutil.copytree(REPO, Path(t) / "repo", ignore=shutil.ignore_patterns(".git", "__pycache__", "receipts"))
        bad = []
        for i, state, name in pool.map(lambda i: one(Path(t), i), range(span[0], span[-1] + 1)):
            print(f"{i:3d} {state}  {name}", flush=True)
            if state not in ("noticed", "passes"):
                bad.append(name)
    print(f"{span[-1] - span[0] + 1} run, {len(bad)} not as they should be: {bad}")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
