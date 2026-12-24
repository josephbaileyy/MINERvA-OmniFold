"""Rebuild cov2d's two 2D tables (stage A, set 2) from main's bins-own.tsv and compare their sha256. Opens neither table; writes nothing.
    git show origin/main:docs/orchestration/state/v2-20261130/v2-covcmp-20261222/projection/run-20261223/bins-own.tsv | python3 -I rebuild_bins.py
"""
import csv, hashlib, sys
WANT = {"g18": "b33b5ed5f178cffc49e558cb36e5c878c41d370f8e6f18ec1d2b808243cf1a16",
        "ar23": "a72e970ff1df000021be4bf702049f56209e1eff9920be3683e8a90dcd00e918"}
rows = list(csv.DictReader(sys.stdin.read().splitlines(), delimiter="\t"))
bad = 0
for t, want in WANT.items():
    lines = ["cell\tpt_row\tpz_col\tbias\tbias_se\tspread"]
    lines += ["\t".join([r["cell"], r["pt_row"], r["pz_col"], *(r[f"{t}_2d_{k}"] for k in ("bias", "bias_se", "spread"))]) for r in rows]
    raw = ("\n".join(lines) + "\n").encode()
    same = hashlib.sha256(raw).hexdigest() == want
    bad += not same
    print(t, len(rows), "rows", len(raw), "bytes", "SAME" if same else "DIFFERENT")
sys.exit(1 if bad else 0)
