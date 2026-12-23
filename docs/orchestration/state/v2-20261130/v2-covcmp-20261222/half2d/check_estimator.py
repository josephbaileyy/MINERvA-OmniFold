"""V2-COVCMP, 2D half: shows from committed records that all 300 pseudo-experiments at each tune were unfolded with the
refined estimator. Opens no error, truth or covariance array and prints no result.

    python3 -I -B check_estimator.py REPO

1. cov2d_readout.section_9_9 refused a grade unless every product's recorded command line equalled its row of the runs
   table. score_<T>.json records that check: 300 products, no problem. The tables are pinned there by sha256 (RUNS_SHA).
2. Those tables are rebuilt here by the committed cov2d_jobs.py and must have the pinned sha256. For G18, five rows
   were rerun from a completion table (one of them pseudo-experiment 5720000); it is rebuilt from G18's rows and the
   layout in the committed connect-complete.sh, and must have its pinned sha256 too.
3. All 300 pseudo-experiment rows per tune, and the completion row, must carry the refined settings (cov2d_jobs.REFINE).
"""
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(REPO / "2d-unfolding/cov2d/jobs"))
import cov2d_jobs as j  # noqa: E402

R = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d"
SCORE = {"G18": "849766942b3ecd9e6e72fd5db9d1a59815796b3f917875f8d0122b0c639088ec",
         "AR23": "fe5263e904f65892ce26b75fb279441230713c38675c2a3615c59d561c4f5ce1"}
src = (REPO / "2d-unfolding/cov2d/cov2d_readout.py").read_text()
RUNS = dict(re.findall(r'"(G18C?|AR23)": "([0-9a-f]{64})"', src[src.index("RUNS_SHA = {"):].split("}")[0]))
LAYOUT = re.search(r'^LAYOUT="([^"]+)"', (R / "a2/bulk/complete/connect-complete.sh").read_text(), re.M).group(1)
WANT = " ".join(j.REFINE)
bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print(("OK    " if ok else "FAILED"), name)


def sha(b):
    return hashlib.sha256(b).hexdigest()


check("three pinned tables", set(RUNS) == {"G18", "AR23", "G18C"})
check(f"the refined settings are: {WANT}", j.REFINE[:2] == ["--bkg-mode", "negweight-refined"])
with tempfile.TemporaryDirectory() as td:
    for t in ("G18", "AR23"):
        raw = (R / f"readout/{t}/score_{t}.json").read_bytes()
        s = json.loads(raw)["section_9_9"]
        check(f"{t}: score_{t}.json is the pinned one; section_9_9 has 300 products and no problem",
              sha(raw) == SCORE[t] and s["products"] == 300 and s["problems"] == [])
        j.tables(t, Path(td))
        b = (Path(td) / f"runs_{t}.tsv").read_bytes()
        check(f"{t}: the rebuilt runs table is the pinned one, {RUNS[t][:16]}", sha(b) == RUNS[t])
        lines = b.decode().splitlines()
        rows = {ln.split("\t")[2]: ln.split("\t") for ln in lines[1:]}
        toys = [rows[f"T_{t}_{x}"] for x in j.c.TOY_SEEDS[t]]
        check(f"{t}: {len(toys)} pseudo-experiment rows, all with the refined settings",
              len(toys) == 300 and all(f" {WANT} " in f" {r[5]} " for r in toys))
        if t == "G18":
            out = [lines[0]]
            for lab, lane, cpus in (x.split(":") for x in LAYOUT.split()):
                r = list(rows[lab])
                r[0], r[1], r[3] = "G18_C", f"G18_C.{lane}", cpus
                out.append("\t".join(r))
            check(f"G18: the rebuilt completion table is the pinned one, {RUNS['G18C'][:16]}",
                  sha(("\n".join(out) + "\n").encode()) == RUNS["G18C"])
            again = [ln for ln in out if "\tT_G18_" in ln]
            check("G18: its one pseudo-experiment row has the refined settings", len(again) == 1 and WANT in again[0])
print("RESULT:", "REFINED ESTIMATOR, 300 OF 300 AT BOTH TUNES" if not bad else f"STOP, {bad} failed")
sys.exit(1 if bad else 0)
