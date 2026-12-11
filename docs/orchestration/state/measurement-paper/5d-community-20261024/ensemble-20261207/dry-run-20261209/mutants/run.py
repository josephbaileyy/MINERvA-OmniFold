"""Run mutants.py on copies: a frozen snapshot of the worktree's HEAD (git archive of the tracked nd-unfolding and
2d-unfolding *.py), one fresh copy per mutant, the dry-run test file run in it. Usage: run.py WORKTREE SCRATCH OUT."""
import os, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutants import MUTANTS, T
W, M, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
PY = "/Users/josephbailey/miniconda3/bin/python3"
src = M / "src"
if src.exists():
    sys.exit(f"{src} exists")
src.mkdir(parents=True)
files = subprocess.run(["git", "-C", str(W), "ls-files", "-z", "nd-unfolding/*.py", "2d-unfolding/*.py",
                        # fd_1b_c2 imports clip_probe2 from here (run 2 failed its baseline without it)
                        "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/clip/*.py"],
                       capture_output=True, check=True).stdout
arch = subprocess.run(["git", "-C", str(W), "archive", "HEAD", "--", *files.decode().split("\0")[:-1]],
                      capture_output=True, check=True).stdout
subprocess.run(["tar", "xf", "-"], input=arch, cwd=src, check=True)
head = subprocess.run(["git", "-C", str(W), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
with open(OUT, "x") as out:
    out.write(f"HEAD {head}\n")
    for name, f, edits in MUTANTS:
        d = M / "w" / name
        shutil.copytree(src, d)
        p = d / f
        s = p.read_text()
        bad = [old for old, _ in edits if s.count(old) != 1]
        if bad:
            out.write(f"UNAPPLIED {name}: {bad[0][:60]!r}\n"); out.flush(); shutil.rmtree(d); continue
        for old, new in edits:
            s = s.replace(old, new)
        p.write_text(s)
        env = dict(os.environ, LR_REPO=str(d))      # the suites' REPO is the copy (run 1 failed its baseline without it)
        r = subprocess.run([PY, "-B", Path(T).name], cwd=d / Path(T).parent, capture_output=True, text=True, timeout=900,
                           env=env)
        lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAIL:", "ERROR:", "OK", "FAILED", "Ran"))]
        ok = r.returncode == 0
        v = ("BASELINE-PASS" if ok else "BASELINE-FAIL") if not edits else ("SURVIVED" if ok else "KILLED")
        out.write(f"{v} {name}: {' '.join(lines)}\n"); out.flush()
        shutil.rmtree(d)
        if v == "BASELINE-FAIL":                     # fail closed: no verdict means anything without a passing baseline
            out.write("ABORTED: the baseline fails\n")
            sys.exit(1)
    out.write("DONE\n")
