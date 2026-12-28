"""The reader's new checks on version 2's own 180 products, before any new run is home: which header fields they need are really there?

    python3 trial_headers.py <nd-unfolding of a checkout> <version 2's inputs.json.txt> <known.tsv of the new runs' package>

Reads no closed file: it stops at one. Prints names, counts, and pass or FAIL, never a value.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import v2_newcov_check_read as Q  # noqa: E402
P, need = Q.P, Q.need
INPUTS = "999441db8acc5aac75c6f8cdd77c572404b7ce6844c0043952a4d64258e1705d"
OPEN = {"b9434f1a0c42c5abdfe0419046085194d5d02f4b69d80e72b5529e2bc658b6b5": "/home/agent/ens-build-data/v2-assembly/real-2/inputs.json.txt"}


class Files(Q.Files):
    def raw(self, path, sha):
        real = Path(self.places.get(sha, path)).resolve()
        need(not any("closed" in p for p in real.parent.parts), f"a closed file: {real}")
        return super().raw(path, sha)


files = Files(OPEN)
d = P.parse(files.raw(sys.argv[2], INPUTS), "the inputs file")
old, want = Q.old_products(files, Path(sys.argv[2]), d), Q.wanted()
known = {r.split("\t")[0]: r.split("\t")[1:3] for r in Path(sys.argv[3]).read_text().splitlines()[1:]}
products, sums, same, wt, ratios = 0, 0, 0, {}, []
for run, (kind, what, i) in want.items():
    p = files.npz(*old[run])
    head = P.parse(str(p["meta"]), run)
    products += 1
    if kind != Q.OWN:                                               # my reading of version 2's products against ens-build's list of the 13
        same += P.digest(Q.xsec(p)) == known[run.removeprefix("old_")][0]
        sums += old[run][1] == known[run.removeprefix("old_")][1]
    if i is not None:
        wt[run] = Q.same_settings(head, head, run)
        need(head["universe"] == f"{what}:{i}", f"{run}: another universe")
        if kind == Q.OWN and what == "Flux":
            ratios.append(head["universe_info"]["flux_ratio_mean"])
print(products, "products read; known answers, cross section as in ens-build's list:", same, "of 13; the same product file:", sums, "of 13")
gap = min(b / a - 1 for a, b in zip(sorted(ratios), sorted(ratios)[1:]))
print("mean flux ratios:", len(ratios), "of which different:", len(set(ratios)), "| smallest relative step between two of them is", "over" if gap > 1000 * Q.N.LIMIT_VALUE else "NOT over", "1000 times the limit")
print("files read:", len(files.seen))
ok = same == 13 and len(set(ratios)) == 100 and gap > 1000 * Q.N.LIMIT_VALUE
print("pass" if ok else "FAIL")
sys.exit(not ok)
