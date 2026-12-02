"""Scan origin/main for job scripts/builders that call root_6_28's python without the conda hook/activate before it.
usage: python3 -I scan_root628.py <repo> <rev>   (reads blobs with git show; prints one row per code file)"""
import re, subprocess, sys
repo, rev = sys.argv[1], sys.argv[2]
files = subprocess.run(["git", "-C", repo, "grep", "-l", "-E", r"root_6_28/bin/python", rev, "--", "."],
                       capture_output=True, text=True, check=True).stdout.split()
files = sorted(f.split(":", 1)[1] for f in files)
CODE = (".sbatch", ".sh", ".bash", ".py", ".slurm")
PY = re.compile(r"root_6_28/bin/python")
HOOK = re.compile(r"conda shell\.bash hook|conda activate|PATH=[^ ]*root_6_28/bin|source [^ ]*root_6_28/bin/activate")
JOB = re.compile(r"#SBATCH|\bsrun\b|\bsbatch\b")
n_code = n_job = 0
rows = []
for f in files:
    if not f.endswith(CODE):
        continue
    n_code += 1
    text = subprocess.run(["git", "-C", repo, "show", f"{rev}:{f}"], capture_output=True, text=True, errors="replace").stdout
    lines = text.splitlines()
    py = [i + 1 for i, l in enumerate(lines) if PY.search(l)]
    hk = [i + 1 for i, l in enumerate(lines) if HOOK.search(l)]
    job = bool(JOB.search(text))
    n_job += job
    status = "HOOK-BEFORE" if hk and hk[0] < py[0] else ("HOOK-AFTER" if hk else "NO-HOOK")
    imp = "ROOT" if re.search(r"import ROOT|from ROOT|ROOT\.", text) else "-"
    rows.append((status, "job" if job else "nojob", imp, f, py[0], hk[0] if hk else "-"))
print(f"rev {rev}; files naming root_6_28/bin/python: {len(files)}; code files {n_code}; with #SBATCH/srun/sbatch {n_job}")
for r in sorted(rows):
    print("\t".join(str(x) for x in r))
