"""cov2d: none of cov2d's six planned sources (nor stage/, g2r_map.npz or the root) was removed by tier3-design's run-2
removal, phase 1, read from its OUT commit 991e9ded (remove.tsv, committed unread; SHA256SUMS line checked)."""
import hashlib, subprocess, sys
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
C = "991e9dedb75e874256f8326fc7e53088c8d76383"
O = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/receipts/"
     "connects-20261207/run2-remove-20261207T173824Z/")
show = lambda p: subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (C, O + p)], capture_output=True, check=True).stdout
tsv, sums = show("remove.tsv"), show("SHA256SUMS").decode()
want = [l.split()[0] for l in sums.splitlines() if l.split()[1:] == ["remove.tsv"]]
ok_sum = want == [hashlib.sha256(tsv).hexdigest()]
rows = [l.split("\t") for l in tsv.decode().splitlines()]
paths = {r[2] for r in rows if r[0] != "END"}
MINE = ["stage/runEventLoopOmniFold_MEFHC_universes_full.root", "stage/data_5721000.root", "stage/data_5731000.root",
        "stage/libRooUnfold.so", "stage/flux_integral_universes_MEFHC.root", "stage/g2r_map_uni-staged.npz"]
extra = ["stage/g2r_map.npz", "stage", "."]
under = [(m, p) for m in MINE + extra for p in paths if m == p or m.startswith(p + "/")]
print("OUT commit:", C)
print("remove.tsv sha256 equals its SHA256SUMS line:", ok_sum)
print("rows (not END):", len(paths), "| END:", [r for r in rows if r[0] == "END"])
print("cov2d's six sources, stage/g2r_map.npz, stage/ or '.' removed, or under a removed path:", under or "none")
ok = ok_sum and not under
print("OUT CHECK", "CLEAR" if ok else "NOT CLEAR")
sys.exit(0 if ok else 3)
