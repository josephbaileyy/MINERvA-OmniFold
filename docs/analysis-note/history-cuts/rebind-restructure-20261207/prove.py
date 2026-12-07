"""Proof: before/after rows have the same count, order, flags, info; labels differ exactly per table.tsv."""
import sys, csv
b = [l.rstrip("\n").split("\t", 2) for l in open(sys.argv[1], encoding="utf-8")]
a = [l.rstrip("\n").split("\t", 2) for l in open(sys.argv[2], encoding="utf-8")]
tab = {r["old_label"]: r["new_label"] for r in csv.DictReader(open(sys.argv[3], encoding="utf-8"), delimiter="\t")}
assert len(a) == len(b), (len(b), len(a))
used = set(); diff = 0
for (gb, lb, ib), (ga, la, ia) in zip(b, a):
    assert gb == ga and ib == ia, (lb, la)
    if lb != la:
        assert tab.get(lb) == la, (lb, la); used.add(lb); diff += 1
assert used == set(tab), set(tab) - used
assert len(set(la for _, la, _ in a)) == len(set(lb for _, lb, _ in b))
print(f"LABEL-RENAME-PROOF :: PASS ({len(a)} rows, same order/flags/info; {diff} label texts differ, all per table; "
      f"distinct labels {len(set(la for _, la, _ in a))} before and after)")
